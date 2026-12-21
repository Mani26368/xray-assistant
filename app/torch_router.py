"""Le vrai routeur, lu dans un fichier .pt (models/router.pt ou models/router_v2.pt).

Fichier séparé : PyTorch n'est chargé que si le routeur utilise `backend: torch`.
Le prétraitement est celui de l'entraînement du routeur (notebooks 04 et 05) :
niveaux de gris, redimensionnement direct en carré, 3 canaux, normalisation ImageNet.

Routeur v2 : il connaît une classe de plus, « autre » (images médicales qui ne sont pas
une de nos radios). Il ne la renvoie jamais à l'API : il renvoie le type de radio le plus
probable, avec sa probabilité. Quand l'image ressemble à « autre », cette probabilité est
faible, et l'API refuse de répondre (seuil de modules.yaml). Le contrat
predict(image) -> (type_de_radio, confiance) ne change donc pas.
"""
import hashlib
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision import models

from app.predictors import Router
from app.pretraitement import vers_gris_8_bits

CLASSE_AUTRE = "autre"


class TorchRouter(Router):
    def __init__(self, chemin, types: list[str]):
        chemin = Path(chemin)
        if not chemin.is_file():
            raise FileNotFoundError(f"Routeur absent : {chemin}")
        fichier = torch.load(chemin, map_location="cpu", weights_only=True)

        self.classes = fichier["classes"]
        inconnus = set(self.classes) - set(types) - {CLASSE_AUTRE}
        if inconnus:
            raise ValueError(f"Le routeur connaît des types absents de modules.yaml : {sorted(inconnus)}")
        # indices des vrais types de radio (tout sauf « autre »)
        self.indices_radios = [i for i, c in enumerate(self.classes) if c != CLASSE_AUTRE]

        self.taille = fichier["taille"]
        self.moyenne = torch.tensor(fichier["moyenne"]).view(3, 1, 1)
        self.ecart_type = torch.tensor(fichier["ecart_type"]).view(3, 1, 1)

        self.modele = models.resnet18(weights=None)
        self.modele.fc = torch.nn.Linear(self.modele.fc.in_features, len(self.classes))
        self.modele.load_state_dict(fichier["etat"])
        self.modele.eval()
        self.version = f"routeur-{hashlib.sha256(chemin.read_bytes()).hexdigest()[:8]}"

    def preparer(self, image: Image.Image) -> torch.Tensor:
        """Même traitement qu'à l'entraînement : gris, carré, 3 canaux, normalisation."""
        gris = vers_gris_8_bits(image).resize((self.taille, self.taille))
        x = torch.from_numpy(np.asarray(gris, dtype=np.float32) / 255.0)
        x = x.unsqueeze(0).repeat(3, 1, 1)
        return ((x - self.moyenne) / self.ecart_type).unsqueeze(0)

    def probabilites(self, image: Image.Image) -> dict[str, float]:
        """Probabilité de chaque classe connue du routeur, « autre » comprise."""
        with torch.no_grad():
            probas = self.modele(self.preparer(image))[0].softmax(dim=0)
        return {c: float(p) for c, p in zip(self.classes, probas)}

    def predict(self, image: Image.Image) -> tuple[str, float]:
        probas = self.probabilites(image)
        # le type de radio le plus probable, jamais « autre »
        meilleur = max((self.classes[i] for i in self.indices_radios), key=probas.get)
        return meilleur, probas[meilleur]
