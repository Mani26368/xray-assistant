"""Mesure un modèle sur le groupe test de data/splits.csv.

    python -m training.evaluate --type colonne
    python -m training.evaluate --type colonne --modele <dossier>/colonne/model.pt --rapports <dossier>

Écrit reports/<type>/resume.md et reports/<type>/matrice_confusion.png.
Les images brutes passent par la même préparation que dans l'API (app/pretraitement.py).
Le groupe test sert à la mesure finale : on ne règle rien avec lui.
"""
import argparse
import hashlib
import pickle
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from torch.utils.data import DataLoader

from app.modele import construire_modele
from app.pretraitement import TAILLE, lire_taille
from training import prepare_data as prep
from training.train import MULTI_ETIQUETTES, Radios, predire

# En dessous de ce nombre d'exemples dans le test, un score ne permet pas de conclure.
PEU_D_EXEMPLES = 10


class ErreurEvaluation(Exception):
    pass


# ---------------------------------------------------------------- données et modèle

def exemples_test(splits, racine, type_radio):
    """[(chemin de la radio brute, étiquette)] pour le groupe test, au format de l'entraînement."""
    classes = prep.CLASSES[type_radio]
    exemples = []
    for jeu, partie, chemin, _, etiquettes in prep.images_a_ecrire(prep.lire_splits(splits)):
        if jeu != type_radio or partie != "test":
            continue
        if jeu in MULTI_ETIQUETTES:
            etiquette = [float(c in etiquettes) for c in classes]
        else:
            etiquette = classes.index(etiquettes[0])
        exemples.append((Path(racine) / chemin, etiquette))
    if not exemples:
        raise ErreurEvaluation(f"Aucune image de test pour {type_radio} dans {splits}.")
    absentes = [c for c, _ in exemples if not c.is_file()]
    if absentes:
        raise ErreurEvaluation(f"{len(absentes)} images de test introuvables, par exemple {absentes[0]}.")
    return exemples


def charger_modele(fichier, type_radio, appareil):
    if not Path(fichier).is_file():
        raise ErreurEvaluation(f"Modèle absent : {fichier}. Entraînez-le d'abord.")
    try:
        contenu = torch.load(fichier, map_location="cpu", weights_only=True)
    except (RuntimeError, pickle.UnpicklingError, EOFError) as erreur:
        raise ErreurEvaluation(f"{fichier} est illisible : {erreur}") from None
    if contenu.get("type") != type_radio or contenu.get("classes") != prep.CLASSES[type_radio]:
        raise ErreurEvaluation(f"{fichier} n'est pas un modèle « {type_radio} » avec les classes attendues.")
    modele = construire_modele(len(contenu["classes"]))
    modele.load_state_dict(contenu["modele"])
    return modele.to(appareil), contenu


# ---------------------------------------------------------------- mesures

def mesures(vrai, dit):
    """vrai et dit : tableaux de True/False pour UNE classe. None = score impossible à calculer."""
    bons = int((vrai & dit).sum())
    reels, annonces = int(vrai.sum()), int(dit.sum())
    return {
        "exemples": reels,
        "precision": bons / annonces if annonces else None,  # quand le modèle le dit, a-t-il raison ?
        "rappel": bons / reels if reels else None,           # parmi les vrais cas, combien trouvés ?
        "f1": 2 * bons / (reels + annonces) if reels else None,
    }


def matrice_confusion(vrais, reponses, n):
    """Ligne = vraie classe, colonne = réponse du modèle."""
    matrice = np.zeros((n, n), dtype=int)
    np.add.at(matrice, (vrais, reponses), 1)
    return matrice


def f1_macro(lignes):
    """Moyenne des F1, chaque classe comptant autant. Les classes sans exemple sont laissées de côté."""
    valeurs = [m["f1"] for m in lignes if m["f1"] is not None]
    return float(np.mean(valeurs)) if valeurs else None


# ---------------------------------------------------------------- image de la matrice

def dessiner_matrices(matrices, fichier):
    """matrices : liste de (titre, noms des classes, matrice). Une case foncée = beaucoup de cas."""
    police = ImageFont.load_default(size=15)  # sans accents : cette police ne les dessine pas
    case, marge = 90, 230
    largeur = marge + case * max(len(noms) for _, noms, _ in matrices) + 120
    hauteurs = [case * len(noms) + 90 for _, noms, _ in matrices]
    image = Image.new("RGB", (largeur, sum(hauteurs) + 30), "white")
    dessin = ImageDraw.Draw(image)
    dessin.text((10, 8), "Lignes : vraie classe. Colonnes : classe choisie par le modele.", fill="black", font=police)
    haut = 30
    for (titre, noms, matrice), hauteur in zip(matrices, hauteurs):
        dessin.text((10, haut + 12), titre, fill="black", font=police)
        for j, nom in enumerate(noms):
            texte = nom if len(nom) <= 11 else nom[:10] + "."
            dessin.text((marge + j * case + case / 2, haut + 50), texte, fill="black", font=police, anchor="mm")
        for i, nom in enumerate(noms):
            y = haut + 70 + i * case
            dessin.text((marge - 10, y + case / 2), nom, fill="black", font=police, anchor="rm")
            total = matrice[i].sum()
            for j in range(len(noms)):
                part = matrice[i, j] / total if total else 0.0
                x = marge + j * case
                fond = tuple(int(255 + (c - 255) * part) for c in (8, 48, 107))
                dessin.rectangle([x, y, x + case, y + case], fill=fond, outline="gray")
                dessin.text((x + case / 2, y + case / 2), str(matrice[i, j]),
                            fill="white" if part > 0.5 else "black", font=police, anchor="mm")
        haut += hauteur
    image.save(fichier)


# ---------------------------------------------------------------- rapport

def score(valeur):
    return "non calculable" if valeur is None else f"{valeur:.3f}"


def avertissement(nom, exemples):
    if exemples == 0:
        return f"- **{nom}** : aucun exemple dans le test, rien ne peut être dit."
    if exemples < PEU_D_EXEMPLES:
        pluriel = "s" if exemples > 1 else ""
        return (f"- **{nom}** : seulement {exemples} exemple{pluriel} dans le test. "
                f"Un seul cas change le rappel de {100 / exemples:.0f} points : ce score ne permet pas de conclure.")
    return None


def evaluer(type_radio, splits="data/splits.csv", racine=".", modele=None, rapports=None,
            lot=32, ouvriers=0, appareil=None):
    appareil = appareil or ("cuda" if torch.cuda.is_available() else "cpu")
    modele = Path(modele or f"models/{type_radio}/model.pt")
    classes = prep.CLASSES[type_radio]
    reseau, contenu = charger_modele(modele, type_radio, appareil)
    exemples = exemples_test(splits, racine, type_radio)
    taille = lire_taille(contenu.get("taille", TAILLE))
    v2 = contenu.get("profil") == "dents-v2"
    chargeur = DataLoader(Radios(exemples, taille=taille), batch_size=lot, num_workers=ouvriers)
    vrais, probas = predire(reseau, chargeur, type_radio, appareil)

    lignes_table, matrices = [], []
    if type_radio in MULTI_ETIQUETTES:
        seuils = contenu["seuils"]
        for i, classe in enumerate(classes):
            vrai, dit = vrais[:, i] == 1, probas[:, i] >= seuils[i]
            lignes_table.append({"classe": classe, "seuil": seuils[i], **mesures(vrai, dit)})
            matrices.append((classe, ["non", "oui"], matrice_confusion(vrai.astype(int), dit.astype(int), 2)))
    else:
        reponses = probas.argmax(axis=1)
        matrice = matrice_confusion(vrais, reponses, len(classes))
        for i, classe in enumerate(classes):
            lignes_table.append({"classe": classe, **mesures(vrais == i, reponses == i)})
        matrices.append((type_radio, classes, matrice))

    dossier = Path(rapports or ("reports_v2" if v2 else "reports")) / type_radio
    dossier.mkdir(parents=True, exist_ok=True)
    dessiner_matrices(matrices, dossier / "matrice_confusion.png")

    multi = type_radio in MULTI_ETIQUETTES
    exclues = [m["classe"] for m in lignes_table if m["f1"] is None]
    texte = [
        f"# Évaluation : {type_radio}", "",
        "Démonstration technique, non clinique.", "",
        f"- Images de test : {len(exemples)}",
        f"- Modèle : époque {contenu['epoque']}, empreinte {empreinte(modele)}",
        f"- Découpage : empreinte {empreinte(splits)}",
        f"- **F1 moyen (macro) : {score(f1_macro(lignes_table))}**"
        + (f" (sans {', '.join(exclues)}, absent du test)" if exclues else ""),
    ]
    # Seuils choisis autrement que sur la validation (par exemple training/seuils_cv.py).
    origine_seuils = contenu.get("seuils_origine")
    if v2:
        texte.append(f"- Version 2 : images de {taille[0]} x {taille[1]} pixels.")
        if origine_seuils:
            texte.append("- Attention : ce test avait déjà été vu deux fois, pour la version 1 puis pour la "
                         "version 2 avec les seuils de la validation.")
        else:
            texte.append("- Attention : ce test avait déjà été vu une fois pour la version 1.")
    if not multi:
        texte.append(f"- Exactitude : {(probas.argmax(axis=1) == vrais).mean():.3f}")
    texte += ["", "| Classe | Exemples dans le test | Précision | Rappel | F1 |" + (" Seuil |" if multi else ""),
              "| --- | --- | --- | --- | --- |" + (" --- |" if multi else "")]
    for m in lignes_table:
        ligne = (f"| {m['classe']} | {m['exemples']} | {score(m['precision'])} | "
                 f"{score(m['rappel'])} | {score(m['f1'])} |")
        texte.append(ligne + (f" {m['seuil']:.2f} |" if multi else ""))
    texte.append("")
    if any(m["precision"] is None for m in lignes_table):
        texte.append("Précision « non calculable » : le modèle n'a jamais donné cette réponse.")
    if multi:
        texte.append("Une radio peut avoir plusieurs problèmes : la somme des exemples par classe peut "
                     "dépasser le nombre de radios. Une radio sans problème est « saine ».")
        if origine_seuils:
            texte.append(f"Origine des seuils : {origine_seuils}. Le test n'a pas servi à les choisir.")
        else:
            texte.append("Les seuils ont été choisis sur la validation, pas sur le test.")
    alertes = [a for m in lignes_table if (a := avertissement(m["classe"], m["exemples"]))]
    if alertes:
        texte += ["", "## Trop peu d'exemples", "", *alertes]
    texte += ["", "![Matrice de confusion](matrice_confusion.png)", ""]
    (dossier / "resume.md").write_text("\n".join(texte), encoding="utf-8")
    print("\n".join(texte))
    return lignes_table


def empreinte(fichier):
    return hashlib.sha256(Path(fichier).read_bytes()).hexdigest()[:12]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--type", required=True, choices=list(prep.CLASSES))
    parser.add_argument("--modele", help="défaut : models/<type>/model.pt")
    parser.add_argument("--splits", default="data/splits.csv")
    parser.add_argument("--racine", default=".", help="dossier d'où partent les chemins de splits.csv")
    parser.add_argument("--rapports", help="défaut : reports, ou reports_v2 pour un modèle v2")
    parser.add_argument("--ouvriers", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        evaluer(args.type, args.splits, args.racine, args.modele, args.rapports, ouvriers=args.ouvriers)
    except (ErreurEvaluation, prep.ErreurPreparation) as erreur:
        print(f"ARRÊT. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
