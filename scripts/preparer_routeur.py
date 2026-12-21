"""Jeu réduit pour le routeur : data/splits.csv -> data/routeur/ (images 224x224 + manifeste).

Une image par radio unique, au plus N images par type et par groupe, en niveaux de gris.
Lancement depuis la racine du dépôt : python scripts/preparer_routeur.py
"""
from pathlib import Path

import pandas as pd
from PIL import Image

ENTREE = Path("data/splits.csv")
SORTIE = Path("data/routeur")
TAILLE = 224
GRAINE = 42
MAX_PAR_TYPE = {"train": 600, "val": 150, "test": 150}


def main():
    splits = pd.read_csv(ENTREE, keep_default_na=False)

    # une seule image par radio unique
    uniques = splits.drop_duplicates(subset=["jeu", "groupe"])

    echantillons = []
    for (jeu, split), sous in uniques.groupby(["jeu", "split"]):
        n = min(MAX_PAR_TYPE[split], len(sous))
        echantillons.append(sous.sample(n=n, random_state=GRAINE))
    choisies = pd.concat(echantillons).reset_index(drop=True)

    lignes = []
    for i, ligne in choisies.iterrows():
        dossier = SORTIE / "images" / ligne["split"] / ligne["jeu"]
        dossier.mkdir(parents=True, exist_ok=True)
        destination = dossier / f"{ligne['jeu']}_{i:05d}.png"
        with Image.open(ligne["chemin"]) as img:
            img.convert("L").resize((TAILLE, TAILLE)).save(destination)
        lignes.append({"image": str(destination.relative_to(SORTIE)), "type": ligne["jeu"],
                       "split": ligne["split"], "source": ligne["chemin"]})

    manifeste = pd.DataFrame(lignes)
    manifeste.to_csv(SORTIE / "manifeste.csv", index=False)

    print(pd.crosstab(manifeste["type"], manifeste["split"]).to_string())
    print(f"\n{SORTIE} : {len(manifeste)} images {TAILLE}x{TAILLE}")


if __name__ == "__main__":
    main()
