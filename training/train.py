"""Entraîne un modèle par type de radio (ResNet18).

    python -m training.train --type thorax
    python -m training.train --type tous --sortie <dossier> --reprise <dossier>
    python -m training.train --type dents --v2     # dents seulement : data_v2 -> models_v2

Lit les images préparées : data/<type>/{train,val}. Le groupe test n'est jamais lu ici.
Après chaque époque, un point de reprise est écrit. Relancer la même commande reprend
là où l'entraînement s'est arrêté.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset

from app.modele import VARIATIONS_DENTS_V2, construire_modele, preparer_image
from app.pretraitement import TAILLE
from training.prepare_data import CLASSES

GRAINE = 42
MULTI_ETIQUETTES = {"dents"}  # plusieurs réponses « oui » possibles sur une même radio
POIDS_MAX = 10.0

# Réglages habituels (version 1, tous les types).
REGLAGES_V1 = {"epoques": 10, "lot": 32, "vitesse": 1e-4}
# Dents v2 : image rectangulaire et apprentissage plus doux, car il y a très peu de radios.
DENTS_V2 = {"epoques": 40, "lot": 16, "vitesse": 3e-5}
TAILLE_DENTS_V2 = (448, 224)            # largeur, hauteur
VITESSE_TETE_V2 = 3e-4                  # la dernière couche part de zéro : elle apprend plus vite
DECROISSANCE_V2 = 1e-2                  # empêche les poids de grossir (moins d'apprentissage par cœur)
PATIENCE_V2 = 10                        # arrêt après 10 époques sans progrès en validation
GELEES_V2 = ["conv1", "bn1", "layer1", "layer2"]  # début du réseau : on garde ce qu'ImageNet a appris


class ErreurEntrainement(Exception):
    pass


# ---------------------------------------------------------------- données

def lister(donnees, type_radio, partie):
    """Renvoie [(chemin de l'image, étiquette)] pour un groupe (train ou val).

    Étiquette : le numéro de la classe, ou pour les dents une liste de 0 et de 1.
    """
    dossier = Path(donnees) / type_radio / partie
    classes = CLASSES[type_radio]
    exemples = []
    if type_radio in MULTI_ETIQUETTES:
        fichier_csv = dossier / "labels.csv"
        if fichier_csv.is_file():
            with fichier_csv.open(encoding="utf-8") as f:
                for ligne in csv.DictReader(f):
                    exemples.append((dossier / ligne["fichier"], [float(ligne[c]) for c in classes]))
    else:
        for numero, classe in enumerate(classes):
            exemples += [(chemin, numero) for chemin in sorted((dossier / classe).glob("*.png"))]
    if not exemples:
        raise ErreurEntrainement(f"Aucune image dans {dossier}. La préparation des données est-elle faite ?")
    return exemples


class Radios(Dataset):
    def __init__(self, exemples, avec_variations=False, taille=(TAILLE, TAILLE), **options):
        self.exemples = exemples
        self.options = {"avec_variations": avec_variations, "taille": taille, **options}

    def __len__(self):
        return len(self.exemples)

    def __getitem__(self, i):
        chemin, etiquette = self.exemples[i]
        with Image.open(chemin) as image:
            return preparer_image(image, **self.options), torch.tensor(etiquette)


# ---------------------------------------------------------------- erreur à minimiser

def fonction_erreur(type_radio, exemples, appareil):
    """Les classes rares comptent plus, sinon le modèle répond toujours la classe fréquente."""
    etiquettes = np.array([e for _, e in exemples])
    if type_radio in MULTI_ETIQUETTES:
        positifs = etiquettes.sum(axis=0)
        negatifs = len(etiquettes) - positifs
        poids = np.clip(negatifs / np.maximum(positifs, 1), 1.0, POIDS_MAX)
        return nn.BCEWithLogitsLoss(pos_weight=torch.tensor(poids, dtype=torch.float32, device=appareil))
    comptes = np.bincount(etiquettes, minlength=len(CLASSES[type_radio]))
    if (comptes == 0).any():
        absentes = [c for c, n in zip(CLASSES[type_radio], comptes) if n == 0]
        raise ErreurEntrainement(f"{type_radio} : aucune image d'entraînement pour {', '.join(absentes)}.")
    poids = np.minimum(len(etiquettes) / (len(comptes) * comptes), POIDS_MAX)
    return nn.CrossEntropyLoss(weight=torch.tensor(poids, dtype=torch.float32, device=appareil))


# ---------------------------------------------------------------- mesures sur la validation

def precision_moyenne(vrais, probas):
    """Qualité du classement, sans choisir de seuil : les radios malades sont-elles en tête ?"""
    ordre = np.argsort(-probas, kind="stable")
    vrais = vrais[ordre]
    rangs = np.arange(1, len(vrais) + 1)
    return float((np.cumsum(vrais) / rangs)[vrais == 1].mean())


def score_validation(type_radio, vrais, probas):
    """Un nombre entre 0 et 1 qui sert à choisir la meilleure époque."""
    if type_radio in MULTI_ETIQUETTES:
        valeurs = [precision_moyenne(vrais[:, i], probas[:, i])
                   for i in range(vrais.shape[1]) if vrais[:, i].any()]
        return float(np.mean(valeurs))
    # Exactitude équilibrée : part de bonnes réponses dans chaque classe, puis moyenne.
    reponses = probas.argmax(axis=1)
    return float(np.mean([(reponses[vrais == c] == c).mean() for c in np.unique(vrais)]))


def regler_seuils(vrais, probas):
    """Pour chaque problème dentaire, le seuil qui donne le meilleur F1 sur la validation."""
    grille = np.round(np.arange(0.05, 0.96, 0.01), 2)
    seuils = []
    for i in range(vrais.shape[1]):
        reel = vrais[:, i] == 1
        if not reel.any():  # aucun cas en validation : rien à régler
            seuils.append(0.5)
            continue
        f1 = []
        for seuil in grille:
            dit = probas[:, i] >= seuil
            f1.append(2 * (dit & reel).sum() / (dit.sum() + reel.sum()))
        meilleurs = grille[np.flatnonzero(np.array(f1) == max(f1))]
        seuils.append(float(meilleurs[np.argmin(np.abs(meilleurs - 0.5))]))  # à égalité, près de 0,5
    return seuils


def predire(modele, chargeur, type_radio, appareil):
    modele.eval()
    vrais, probas = [], []
    with torch.no_grad():
        for images, etiquettes in chargeur:
            sorties = modele(images.to(appareil))
            sorties = sorties.sigmoid() if type_radio in MULTI_ETIQUETTES else sorties.softmax(dim=1)
            vrais.append(etiquettes.numpy())
            probas.append(sorties.cpu().numpy())
    return np.concatenate(vrais), np.concatenate(probas)


# ---------------------------------------------------------------- sauvegarde

def sauver(objet, chemin):
    """Écrit d'abord à côté puis renomme : une coupure ne laisse pas un fichier à moitié écrit."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.name + ".tmp")
    torch.save(objet, provisoire)
    os.replace(provisoire, chemin)


# ---------------------------------------------------------------- entraînement

def verifier_v2(type_radio, exemples, fichier_modele, fichier_reprise):
    """La v2 ne doit ni apprendre sur les images carrées, ni écraser un fichier de la v1."""
    if type_radio != "dents":
        raise ErreurEntrainement("La version 2 existe seulement pour les dents.")
    with Image.open(exemples[0][0]) as image:
        if image.size != TAILLE_DENTS_V2:
            raise ErreurEntrainement(
                f"Les images font {image.size[0]} x {image.size[1]} au lieu de {TAILLE_DENTS_V2[0]} x "
                f"{TAILLE_DENTS_V2[1]}. Lancez : python -m training.prepare_data --dents-v2"
            )
    for fichier, cle in [(fichier_modele, None), (fichier_reprise, "reglages")]:
        if fichier.is_file():
            contenu = torch.load(fichier, map_location="cpu", weights_only=True)
            if (contenu[cle] if cle else contenu).get("profil") != "dents-v2":
                raise ErreurEntrainement(f"{fichier} est un fichier de la v1 : choisissez un autre dossier.")


def entrainer(type_radio, donnees="data", sortie="models", reprise=None, epoques=None, lot=None,
              vitesse=None, pre_entraine=True, recommencer=False, ouvriers=0, appareil=None,
              graine=GRAINE, v2=False):
    defauts = DENTS_V2 if v2 else REGLAGES_V1
    epoques = defauts["epoques"] if epoques is None else epoques
    lot = lot or defauts["lot"]
    vitesse = vitesse or defauts["vitesse"]
    taille = TAILLE_DENTS_V2 if v2 else (TAILLE, TAILLE)
    appareil = appareil or ("cuda" if torch.cuda.is_available() else "cpu")
    sortie = Path(sortie)
    fichier_reprise = Path(reprise or sortie) / f"{type_radio}_reprise.pt"
    fichier_modele = sortie / type_radio / "model.pt"
    classes = CLASSES[type_radio]

    exemples_train = lister(donnees, type_radio, "train")
    exemples_val = lister(donnees, type_radio, "val")
    if v2:
        verifier_v2(type_radio, exemples_train, fichier_modele, fichier_reprise)
    critere = fonction_erreur(type_radio, exemples_train, appareil)
    chargeur_val = DataLoader(Radios(exemples_val, taille=taille), batch_size=lot, num_workers=ouvriers)

    # Réglages qui doivent rester les mêmes pour qu'une reprise ait un sens.
    reglages = {"classes": classes, "lot": lot, "vitesse": vitesse, "graine": graine,
                "images_train": len(exemples_train), "images_val": len(exemples_val)}
    if v2:
        reglages.update(profil="dents-v2", taille=list(taille))

    etat = None
    if fichier_reprise.is_file() and not recommencer:
        etat = torch.load(fichier_reprise, map_location="cpu", weights_only=True)
        if etat["reglages"] != reglages:
            raise ErreurEntrainement(
                f"{fichier_reprise} vient d'un entraînement avec d'autres réglages ou d'autres données. "
                "Ajoutez --recommencer pour repartir de zéro."
            )

    torch.manual_seed(graine)
    modele = construire_modele(len(classes), pre_entraine=pre_entraine and etat is None).to(appareil)
    gelees = [getattr(modele, nom) for nom in GELEES_V2] if v2 else []
    if v2:
        for couche in gelees:
            couche.requires_grad_(False)
        tete = list(modele.fc.parameters())
        milieu = [*modele.layer3.parameters(), *modele.layer4.parameters()]
        optimiseur = torch.optim.AdamW(
            [{"params": milieu, "lr": vitesse}, {"params": tete, "lr": VITESSE_TETE_V2}],
            weight_decay=DECROISSANCE_V2)
    else:
        optimiseur = torch.optim.AdamW(modele.parameters(), lr=vitesse, weight_decay=1e-4)
    faites, meilleur, historique = 0, None, []
    if etat:
        modele.load_state_dict(etat["modele"])
        optimiseur.load_state_dict(etat["optimiseur"])
        faites, meilleur, historique = etat["epoque"], etat["meilleur"], etat["historique"]
        print(f"{type_radio} : reprise après l'époque {faites}.", flush=True)

    for epoque in range(faites + 1, epoques + 1):
        # Vérifié au début de l'époque : une reprise après l'arrêt ne relance pas l'entraînement.
        if v2 and meilleur and epoque - 1 - meilleur["epoque"] >= PATIENCE_V2:
            print(f"{type_radio} : arrêt, pas de progrès depuis {PATIENCE_V2} époques.", flush=True)
            break
        # Même hasard pour l'époque N, que l'entraînement ait été interrompu ou non.
        torch.manual_seed(graine + epoque)
        chargeur = DataLoader(
            Radios(exemples_train, avec_variations=True, taille=taille,
                   **({"variations": VARIATIONS_DENTS_V2} if v2 else {})),
            batch_size=lot, shuffle=True,
            num_workers=ouvriers, generator=torch.Generator().manual_seed(graine + epoque),
            # Un dernier paquet d'une seule image ferait planter la normalisation de ResNet.
            drop_last=len(exemples_train) % lot == 1,
        )
        modele.train()
        for couche in gelees:
            couche.eval()  # sinon les moyennes internes des couches gelées changeraient quand même
        somme, vues = 0.0, 0
        for images, etiquettes in chargeur:
            images, etiquettes = images.to(appareil), etiquettes.to(appareil)
            optimiseur.zero_grad()
            erreur = critere(modele(images), etiquettes)
            erreur.backward()      # calcule dans quel sens corriger chaque poids
            optimiseur.step()      # corrige les poids
            somme += erreur.item() * len(images)
            vues += len(images)

        vrais, probas = predire(modele, chargeur_val, type_radio, appareil)
        score = score_validation(type_radio, vrais, probas)
        historique.append({"epoque": epoque, "erreur_train": somme / vues, "score_val": score})
        print(f"{type_radio} époque {epoque}/{epoques} : erreur {somme / vues:.4f}, "
              f"score validation {score:.4f}", flush=True)

        if meilleur is None or score > meilleur["score_val"]:
            meilleur = {
                "type": type_radio, "classes": classes, "epoque": epoque, "score_val": score,
                "taille": list(taille) if v2 else TAILLE, "mode": "plusieurs" if type_radio in MULTI_ETIQUETTES else "une",
                "seuils": regler_seuils(vrais, probas) if type_radio in MULTI_ETIQUETTES else None,
                "modele": {nom: v.detach().cpu().clone() for nom, v in modele.state_dict().items()},
            }
            if v2:
                meilleur["profil"] = "dents-v2"
        sauver({"reglages": reglages, "epoque": epoque, "modele": modele.state_dict(),
                "optimiseur": optimiseur.state_dict(), "meilleur": meilleur,
                "historique": historique}, fichier_reprise)

    if meilleur is None:
        raise ErreurEntrainement("Aucune époque à faire : demandez au moins 1 époque.")
    sauver(meilleur, fichier_modele)
    with (sortie / f"{type_radio}_historique.csv").open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=["epoque", "erreur_train", "score_val"])
        ecrivain.writeheader()
        ecrivain.writerows(historique)
    print(f"{type_radio} : meilleur modèle = époque {meilleur['epoque']}, écrit dans {fichier_modele}")
    return meilleur, historique


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--type", required=True, choices=[*CLASSES, "tous"])
    parser.add_argument("--v2", action="store_true", help="version 2 des dents (rectangle, plus doux)")
    parser.add_argument("--donnees", help="dossier des images préparées (défaut : data, v2 : data_v2)")
    parser.add_argument("--sortie", help="où écrire les modèles (défaut : models, v2 : models_v2)")
    parser.add_argument("--reprise", help="où écrire les points de reprise (défaut : --sortie)")
    parser.add_argument("--epoques", type=int, help="défaut : 10, v2 : 40 au maximum")
    parser.add_argument("--lot", type=int, help="images traitées à la fois (défaut : 32, v2 : 16)")
    parser.add_argument("--vitesse", type=float, help="taux d'apprentissage (défaut : 1e-4, v2 : 3e-5)")
    parser.add_argument("--ouvriers", type=int, default=0, help="processus qui chargent les images")
    parser.add_argument("--sans-pre-entrainement", action="store_true", help="pour les essais sans Internet")
    parser.add_argument("--recommencer", action="store_true", help="ignorer le point de reprise")
    args = parser.parse_args(argv)

    if args.v2 and args.type != "dents":
        parser.error("--v2 s'utilise seulement avec --type dents")
    suffixe = "_v2" if args.v2 else ""
    donnees = args.donnees or f"data{suffixe}"
    sortie = args.sortie or f"models{suffixe}"
    reprise = args.reprise or ("reprise_v2" if args.v2 else None)
    types = list(CLASSES) if args.type == "tous" else [args.type]
    try:
        for type_radio in types:
            entrainer(type_radio, donnees, sortie, reprise, args.epoques, args.lot, args.vitesse,
                      not args.sans_pre_entrainement, args.recommencer, args.ouvriers, v2=args.v2)
    except ErreurEntrainement as erreur:
        print(f"ARRÊT. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
