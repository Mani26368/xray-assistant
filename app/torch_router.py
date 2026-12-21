"""Le vrai routeur, lu dans models/router.pt.

Fichier séparé : PyTorch n'est chargé que si le routeur utilise `backend: torch`.
Le prétraitement est celui de l'entraînement du routeur (notebooks/04_routeur.ipynb) :
niveaux de gris, redimensionnement direct en carré, 3 canaux, normalisation ImageNet.
"""
import hashlib
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision import models

from app.predictors import Router
from app.pretraitement import vers_gris_8_bits


class TorchRouter(Router):
    def __init__(self, chemin, types: list[str]):
        chemin = Path(chemin)
        if not chemin.is_file():
            raise FileNotFoundError(f"Routeur absent : {chemin}")
        fichier = torch.load(chemin, map_location="cpu", weights_only=True)

        self.classes = fichier["classes"]
        inconnus = set(self.classes) - set(types)
        if inconnus:
            raise ValueError(f"Le routeur connaît des types absents de modules.yaml : {sorted(inconnus)}")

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

    def predict(self, image: Image.Image) -> tuple[str, float]:
        with torch.no_grad():
            probas = self.modele(self.preparer(image))[0].softmax(dim=0)
        k = int(probas.argmax())
        return self.classes[k], float(probas[k])
