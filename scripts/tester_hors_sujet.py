"""Test du routeur sur des images qui ne sont pas des radios (v1 et v2 côte à côte).

Images fabriquées : toute noire, toute blanche, grise unie, bruit en gris, bruit en couleur.
On peut ajouter ses propres images (photos ordinaires...) en arguments.
Ces images servent uniquement au test, jamais à l'entraînement.

Pour chaque image et chaque routeur : le type renvoyé, sa confiance, la probabilité de « autre »
(v2), et la décision de l'API (réponse si confiance >= 0,60, sinon « type inconnu »).

Lancement depuis la racine du dépôt :
    python scripts/tester_hors_sujet.py ~/Pictures/photo1.jpg ~/Pictures/photo2.jpg
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.torch_router import CLASSE_AUTRE, TorchRouter  # noqa: E402

ROUTEURS = {"v1": Path("models/router.pt"), "v2": Path("models/router_v2.pt")}
TYPES = ["thorax", "os", "genou", "colonne", "dents"]
SEUIL = 0.60


def images_fabriquees():
    rng = np.random.default_rng(0)
    return {
        "toute noire": Image.new("L", (512, 512), 0),
        "toute blanche": Image.new("L", (512, 512), 255),
        "grise unie": Image.new("L", (512, 512), 128),
        "bruit en gris": Image.fromarray(rng.integers(0, 256, (512, 512), dtype=np.uint8)),
        "bruit en couleur": Image.fromarray(rng.integers(0, 256, (512, 512, 3), dtype=np.uint8)),
    }


def main(chemins):
    images = images_fabriquees()
    for chemin in chemins:
        with Image.open(chemin) as image:
            image.load()
            images[Path(chemin).name] = image.copy()

    routeurs = {nom: TorchRouter(chemin, TYPES) for nom, chemin in ROUTEURS.items() if chemin.is_file()}
    print("| Image | " + " | ".join(f"{v} : type (confiance) | {v} : décision" for v in routeurs)
          + " | v2 : proba « autre » |")
    print("| --- |" + " --- | --- |" * len(routeurs) + " --- |")
    for nom, image in images.items():
        cases = []
        for routeur in routeurs.values():
            type_radio, confiance = routeur.predict(image)
            decision = "réponse" if confiance >= SEUIL else "refus"
            cases += [f"{type_radio} ({confiance:.3f})", decision]
        autre = "-"
        if "v2" in routeurs:
            autre = f"{routeurs['v2'].probabilites(image).get(CLASSE_AUTRE, 0.0):.3f}"
        print(f"| {nom} | " + " | ".join(cases) + f" | {autre} |")


if __name__ == "__main__":
    main(sys.argv[1:])
