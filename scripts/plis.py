"""Plis de validation croisée par radio : data/splits.csv -> data/plis.csv

Les images de train et de val de chaque type sont réparties en 5 plis, pour choisir les seuils
et comparer les versions d'un modèle sans jamais regarder le test (qui reste gelé).

- Par radio unique (colonne `groupe`) : toutes les images d'une même radio ou d'un même patient
  sont dans le même pli. Sinon, le modèle serait évalué sur une radio qu'il a déjà vue.
- Par étiquette : chaque radio est rangée selon sa classe la plus rare, et chaque classe est
  répartie à tour de rôle entre les 5 plis. Chaque pli garde ainsi à peu près les mêmes
  proportions, y compris pour les petites classes.
- Graine fixée (42) : toujours les mêmes plis.

Le fichier contient les colonnes jeu, chemin, groupe et pli (0 à 4). Le test n'y figure pas.
Lancement depuis la racine du dépôt : python scripts/plis.py
"""
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ENTREE = Path("data/splits.csv")
SORTIE = Path("data/plis.csv")
N_PLIS = 5
GRAINE = 42


def strate_par_groupe(lignes):
    """Pour chaque groupe : son étiquette la plus rare (dents : « saine » ignorée)."""
    etiquettes = lignes.groupby("groupe")["label"].agg(lambda e: set(e) - {"saine"} or {"saine"})
    frequence = Counter(e for ens in etiquettes for e in ens)
    return etiquettes.map(lambda ens: min(sorted(ens), key=frequence.get))


def main():
    splits = pd.read_csv(ENTREE, keep_default_na=False)
    dev = splits[splits["split"].isin(["train", "val"])]
    rng = np.random.default_rng(GRAINE)

    parties = []
    for jeu, lignes in dev.groupby("jeu"):
        strates = strate_par_groupe(lignes)
        pli_du_groupe = {}
        for _, groupes in strates.groupby(strates):
            ordre = rng.permutation(sorted(groupes.index))
            depart = len(pli_du_groupe) % N_PLIS  # les petites strates ne tombent pas toutes dans le pli 0
            for k, groupe in enumerate(ordre):
                pli_du_groupe[groupe] = (depart + k) % N_PLIS
        lignes = lignes[["jeu", "chemin", "groupe"]].copy()
        lignes["pli"] = lignes["groupe"].map(pli_du_groupe)
        parties.append(lignes)
    plis = pd.concat(parties, ignore_index=True)

    # Contrôles : chaque radio dans un seul pli, aucune image de test
    assert plis.groupby(["jeu", "groupe"])["pli"].nunique().max() == 1, "une radio est dans deux plis"
    test = set(splits.loc[splits["split"] == "test", "chemin"])
    assert not test & set(plis["chemin"]), "une image de test est dans un pli"

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    plis.to_csv(SORTIE, index=False)

    print("Radios uniques par pli :")
    print(plis.drop_duplicates(["jeu", "groupe"]).pivot_table(
        index="jeu", columns="pli", values="groupe", aggfunc="count").to_string())
    print(f"\n{SORTIE} : {len(plis)} images de train et val, test exclu")


if __name__ == "__main__":
    main()
