"""Découpage train / val / test par patient : data/inventaire.csv -> data/splits.csv.

Genou : découpage Kaggle conservé (déjà fait par patient).
Autres jeux : 70 / 15 / 15, tiré au sort par patient et par étiquette (graine fixe).
Lancement depuis la racine du dépôt : python scripts/decoupage.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ENTREE = Path("data/inventaire.csv")
SORTIE = Path("data/splits.csv")
GRAINE = 42
PART_VAL = 0.15
PART_TEST = 0.15


def decouper(df, graine=GRAINE, part_val=PART_VAL, part_test=PART_TEST):
    patients = df.groupby("patient_id")["label"].first().reset_index()
    rng = np.random.default_rng(graine)
    split_du_patient = {}

    for label, groupe in patients.groupby("label"):
        ids = groupe["patient_id"].to_numpy().copy()
        rng.shuffle(ids)
        n_test = round(len(ids) * part_test)
        n_val = round(len(ids) * part_val)
        for i, pid in enumerate(ids):
            if i < n_test:
                split_du_patient[pid] = "test"
            elif i < n_test + n_val:
                split_du_patient[pid] = "val"
            else:
                split_du_patient[pid] = "train"

    return df["patient_id"].map(split_du_patient)


def main():
    inventaire = pd.read_csv(ENTREE, keep_default_na=False)
    inventaire["split"] = ""

    for jeu in ["thorax", "os", "colonne", "dents"]:
        masque = inventaire["jeu"] == jeu
        inventaire.loc[masque, "split"] = decouper(inventaire[masque])

    masque_genou = inventaire["jeu"] == "genou"
    inventaire.loc[masque_genou, "split"] = inventaire.loc[masque_genou, "split_source"]

    # Garde-fous : toutes les images ont un groupe, et aucun patient n'est dans deux groupes
    assert (inventaire["split"] != "").all(), "Des images n'ont pas de groupe"
    groupes = inventaire.groupby(["jeu", "patient_id"])["split"].nunique()
    assert (groupes == 1).all(), "Fuite : un patient est dans plusieurs groupes"

    inventaire.to_csv(SORTIE, index=False)

    print(pd.crosstab(inventaire["jeu"], inventaire["split"]).to_string())
    print(f"\n{SORTIE} : {len(inventaire)} lignes, aucune fuite")


if __name__ == "__main__":
    main()
