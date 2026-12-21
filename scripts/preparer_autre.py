"""Classe « autre » du routeur : data/autre/medmnist/*.npz -> data/routeur_autre/.

Des images médicales qui ne sont pas des radios (MedMNIST+, licence CC BY 4.0) :
scanner de l'abdomen, échographie du sein, fond de l'œil. Le routeur apprend ainsi à
dire « ce n'est pas une de nos 5 radios ».

- On garde le découpage de MedMNIST (train, val, test). Pour OrganCMNIST, il est fait par
  scanner : un même patient reste dans une seule partie, comme pour nos radios.
- Même format que data/routeur/ : PNG en niveaux de gris, 224 x 224, et un manifeste.csv
  avec les mêmes colonnes.

Lancement depuis la racine du dépôt : python scripts/preparer_autre.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ENTREE = Path("data/autre/medmnist")
SORTIE = Path("data/routeur_autre")
TAILLE = 224
GRAINE = 42
FICHIERS = ["organcmnist_224", "breastmnist_224", "retinamnist_224"]
PAR_FICHIER = {"train": 200, "val": 50, "test": 50}


def main():
    rng = np.random.default_rng(GRAINE)
    lignes = []

    for nom in FICHIERS:
        archive = np.load(ENTREE / f"{nom}.npz")
        for split, n in PAR_FICHIER.items():
            images = archive[f"{split}_images"]
            choix = np.sort(rng.choice(len(images), size=n, replace=False))

            dossier = SORTIE / "images" / split / "autre"
            dossier.mkdir(parents=True, exist_ok=True)
            for k in choix:
                # le fond de l'œil est en couleur : passage en gris, comme les radios
                image = Image.fromarray(images[k]).convert("L")
                if image.size != (TAILLE, TAILLE):
                    image = image.resize((TAILLE, TAILLE))
                destination = dossier / f"{nom}_{split}_{k:05d}.png"
                image.save(destination)
                lignes.append({"image": str(destination.relative_to(SORTIE)), "type": "autre",
                               "split": split, "source": f"medmnist/{nom}.npz:{split}_images[{k}]"})

    manifeste = pd.DataFrame(lignes)
    manifeste.to_csv(SORTIE / "manifeste.csv", index=False)

    manifeste["fichier"] = manifeste["source"].str.extract(r"medmnist/(\w+)\.npz")
    print(pd.crosstab(manifeste["fichier"], manifeste["split"]).to_string())
    print(f"\n{SORTIE} : {len(manifeste)} images {TAILLE}x{TAILLE}")


if __name__ == "__main__":
    main()
