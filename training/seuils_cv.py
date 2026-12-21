"""Seuils des dents choisis en validation croisée, sur les 5 plis de data/plis.csv.

    python -m training.seuils_cv --modele models_v2/dents/model.pt --sortie seuils_cv
    python -m training.seuils_cv --v1 --modele models/dents/model.pt --sortie seuils_cv_v1

Pourquoi : la validation des dents ne contient que 34 radios, dont aucune dent fracturée et
2 infections. Un seuil choisi sur si peu de cas n'est pas fiable.

Comment :
1. Les radios de train et de val sont réunies, puis réparties selon data/plis.csv (étape DVC
   `plis` : 5 plis, par radio unique et par étiquette). Le test n'est jamais lu.
2. Pour chaque pli k : un modèle est entraîné sur les 4 autres plis (même méthode que
   training/train.py), puis il prédit les radios du pli k, qu'il n'a jamais apprises.
3. Ces prédictions « hors pli » couvrent toutes les radios de train et val (environ 194 au lieu
   de 34) : le seuil de chaque problème est choisi sur elles, avec regler_seuils de train.py.
4. Les nouveaux seuils sont écrits dans une copie du modèle final (--modele), qu'on évalue
   ensuite UNE seule fois sur le test avec training/evaluate.py.

Chaque pli a son propre point de reprise : après une coupure, relancer la même commande.
Le code d'entraînement de training/train.py n'est pas modifié : il est seulement réutilisé.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from app.pretraitement import TAILLE
from training.evaluate import ErreurEvaluation, charger_modele, f1_macro, mesures
from training.prepare_data import CLASSES
from training.train import (TAILLE_DENTS_V2, ErreurEntrainement, Radios, entrainer, lister, predire,
                            regler_seuils, sauver)

TYPE = "dents"
N_PLIS = 5


class ErreurSeuils(Exception):
    pass


def lire_plis(fichier):
    """{groupe: pli} pour les dents."""
    fichier = Path(fichier)
    if not fichier.is_file():
        raise ErreurSeuils(f"{fichier} est absent. Lancez d'abord : dvc repro plis")
    with fichier.open(encoding="utf-8") as f:
        return {ligne["groupe"]: int(ligne["pli"]) for ligne in csv.DictReader(f) if ligne["jeu"] == TYPE}


def repartir(exemples, pli_du_groupe):
    """[(chemin, étiquettes, pli)]. Une image préparée de dent s'appelle <groupe>.png."""
    sans_pli = [chemin.name for chemin, _ in exemples if chemin.stem not in pli_du_groupe]
    if sans_pli:
        raise ErreurSeuils(f"{len(sans_pli)} radios sans pli, par exemple {sans_pli[0]}. "
                           "data/plis.csv et les images préparées viennent-ils du même découpage ?")
    return [(chemin, etiquettes, pli_du_groupe[chemin.stem]) for chemin, etiquettes in exemples]


def ecrire_labels(dossier, exemples):
    """labels.csv au format de prepare_data, avec des chemins absolus : aucune image n'est copiée."""
    dossier.mkdir(parents=True, exist_ok=True)
    with (dossier / "labels.csv").open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(["fichier", *CLASSES[TYPE]])
        for chemin, etiquettes in exemples:
            ecrivain.writerow([str(Path(chemin).resolve()), *[int(e) for e in etiquettes]])


def scores(vrais, probas, seuils):
    lignes = [{"classe": c, **mesures(vrais[:, i] == 1, probas[:, i] >= seuils[i])}
              for i, c in enumerate(CLASSES[TYPE])]
    return {"par_classe": {m["classe"]: {k: m[k] for k in ("exemples", "precision", "rappel", "f1")}
                           for m in lignes},
            "f1_macro": f1_macro(lignes)}


def seuils_par_validation_croisee(donnees, plis, sortie, modele_final, v2=True, epoques=None,
                                  ouvriers=0, appareil=None, pre_entraine=True):
    appareil = appareil or ("cuda" if torch.cuda.is_available() else "cpu")
    sortie = Path(sortie)
    taille = TAILLE_DENTS_V2 if v2 else (TAILLE, TAILLE)

    exemples = lister(donnees, TYPE, "train") + lister(donnees, TYPE, "val")
    exemples = repartir(exemples, lire_plis(plis))

    for k in range(N_PLIS):
        fichier_pred = sortie / f"pli_{k}" / "predictions.npz"
        if fichier_pred.is_file():
            print(f"pli {k} : déjà fait.", flush=True)
            continue
        dossier = sortie / f"pli_{k}"
        apprendre = [(c, e) for c, e, p in exemples if p != k]
        tenus = [(c, e) for c, e, p in exemples if p == k]
        ecrire_labels(dossier / "donnees" / TYPE / "train", apprendre)
        ecrire_labels(dossier / "donnees" / TYPE / "val", tenus)
        print(f"pli {k} : entraînement sur {len(apprendre)} radios, prédiction de {len(tenus)}", flush=True)
        entrainer(TYPE, donnees=dossier / "donnees", sortie=dossier / "modeles", reprise=dossier / "reprise",
                  epoques=epoques, ouvriers=ouvriers, appareil=appareil, pre_entraine=pre_entraine, v2=v2)
        reseau, _ = charger_modele(dossier / "modeles" / TYPE / "model.pt", TYPE, appareil)
        chargeur = DataLoader(Radios(lister(dossier / "donnees", TYPE, "val"), taille=taille),
                              batch_size=16, num_workers=ouvriers)
        vrais, probas = predire(reseau, chargeur, TYPE, appareil)
        np.savez(fichier_pred, vrais=vrais, probas=probas)

    morceaux = [np.load(sortie / f"pli_{k}" / "predictions.npz") for k in range(N_PLIS)]
    vrais = np.concatenate([m["vrais"] for m in morceaux])
    probas = np.concatenate([m["probas"] for m in morceaux])
    nouveaux = regler_seuils(vrais, probas)

    final = torch.load(modele_final, map_location="cpu", weights_only=True)
    if final.get("type") != TYPE:
        raise ErreurSeuils(f"{modele_final} n'est pas un modèle dents.")
    anciens = final["seuils"]
    rapport = {
        "radios_hors_pli": int(len(vrais)),
        "plis": N_PLIS,
        "seuils_validation": dict(zip(CLASSES[TYPE], anciens)),
        "seuils_validation_croisee": dict(zip(CLASSES[TYPE], nouveaux)),
        "hors_pli_avec_seuils_validation": scores(vrais, probas, anciens),
        "hors_pli_avec_seuils_validation_croisee": scores(vrais, probas, nouveaux),
    }
    final = {**final, "seuils": nouveaux, "seuils_origine": f"validation croisée, {N_PLIS} plis de data/plis.csv"}
    sauver(final, sortie / TYPE / "model.pt")
    (sortie / "seuils_cv.json").write_text(json.dumps(rapport, indent=2, ensure_ascii=False) + "\n",
                                          encoding="utf-8")
    return rapport


def afficher(rapport):
    a, b = rapport["hors_pli_avec_seuils_validation"], rapport["hors_pli_avec_seuils_validation_croisee"]
    print(f"\nPrédictions hors pli : {rapport['radios_hors_pli']} radios de train et val (test jamais lu)\n")
    print(f"{'classe':26s} {'cas':>4s} {'seuil val':>10s} {'F1':>6s} {'seuil CV':>9s} {'F1':>6s}")
    for c in CLASSES[TYPE]:
        f1_a, f1_b = a["par_classe"][c]["f1"], b["par_classe"][c]["f1"]
        print(f"{c:26s} {a['par_classe'][c]['exemples']:4d} {rapport['seuils_validation'][c]:10.2f} "
              f"{f1_a if f1_a is not None else float('nan'):6.3f} "
              f"{rapport['seuils_validation_croisee'][c]:9.2f} {f1_b if f1_b is not None else float('nan'):6.3f}")
    print(f"{'F1 macro':26s} {'':4s} {'':10s} {a['f1_macro']:6.3f} {'':9s} {b['f1_macro']:6.3f}")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--modele", required=True, help="modèle final dont on remplace les seuils")
    parser.add_argument("--sortie", required=True, help="dossier de travail et du nouveau modèle")
    parser.add_argument("--v1", action="store_true", help="dents version 1 (images carrées, dossier data)")
    parser.add_argument("--donnees", help="images préparées (défaut : data_v2, ou data avec --v1)")
    parser.add_argument("--plis", default="data/plis.csv")
    parser.add_argument("--epoques", type=int, help="défaut : celui de train.py")
    parser.add_argument("--ouvriers", type=int, default=0)
    parser.add_argument("--sans-pre-entrainement", action="store_true", help="pour les essais sans Internet")
    args = parser.parse_args(argv)
    donnees = args.donnees or ("data" if args.v1 else "data_v2")
    try:
        rapport = seuils_par_validation_croisee(donnees, args.plis, args.sortie, args.modele, v2=not args.v1,
                                                epoques=args.epoques, ouvriers=args.ouvriers,
                                                pre_entraine=not args.sans_pre_entrainement)
    except (ErreurSeuils, ErreurEntrainement, ErreurEvaluation) as erreur:
        print(f"ARRÊT. {erreur}", file=sys.stderr)
        return 1
    afficher(rapport)
    print(f"\nNouveau modèle : {Path(args.sortie) / TYPE / 'model.pt'} | rapport : {Path(args.sortie) / 'seuils_cv.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
