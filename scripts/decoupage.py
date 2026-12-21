"""Découpage train / val / test par radio unique : data/inventaire.csv -> data/splits.csv.

Genou : découpage Kaggle conservé (déjà fait par patient).
Autres jeux : 70 / 15 / 15, tiré au sort par groupe (radio unique) et par étiquette (graine fixe).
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
    groupes = df.groupby("groupe")["label"].first().reset_index()
    rng = np.random.default_rng(graine)
    split_du_groupe = {}

    for label, sous in groupes.groupby("label"):
        ids = sous["groupe"].to_numpy().copy()
        rng.shuffle(ids)
        n_test = round(len(ids) * part_test)
        n_val = round(len(ids) * part_val)
        for i, gid in enumerate(ids):
            if i < n_test:
                split_du_groupe[gid] = "test"
            elif i < n_test + n_val:
                split_du_groupe[gid] = "val"
            else:
                split_du_groupe[gid] = "train"

    return df["groupe"].map(split_du_groupe)


def main():
    inventaire = pd.read_csv(ENTREE, keep_default_na=False)
    inventaire["split"] = ""

    for jeu in ["thorax", "os", "colonne", "dents"]:
        masque = inventaire["jeu"] == jeu
        inventaire.loc[masque, "split"] = decouper(inventaire[masque])

    masque_genou = inventaire["jeu"] == "genou"
    inventaire.loc[masque_genou, "split"] = inventaire.loc[masque_genou, "split_source"]

    # Garde-fous : toutes les images ont un groupe, aucun patient ni aucune radio dans deux groupes
    assert (inventaire["split"] != "").all(), "Des images n'ont pas de groupe"
    for col in ["patient_id", "groupe"]:
        n = inventaire.groupby(["jeu", col])["split"].nunique()
        assert (n == 1).all(), f"Fuite : un même {col} est dans plusieurs groupes"

    inventaire.to_csv(SORTIE, index=False)

    print(pd.crosstab(inventaire["jeu"], inventaire["split"]).to_string())
    print(f"\n{SORTIE} : {len(inventaire)} lignes, aucune fuite (patient ni radio)")


if __name__ == "__main__":
    main()
