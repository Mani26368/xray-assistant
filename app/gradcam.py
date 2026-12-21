"""Grad-CAM pour ResNet18 : où le modèle a-t-il regardé pour sa réponse ?

La carte de chaleur montre les zones qui ont le plus pesé dans le score d'une classe.
Elle ne prouve pas la cause d'un diagnostic. Démonstration technique, non clinique.
"""
import numpy as np
import torch
from torch.nn import functional as F


def grad_cam(modele, entree: torch.Tensor, classe: int) -> np.ndarray:
    """entree : (1, 3, H, L), modèle en mode eval. Renvoie une carte (H, L) entre 0 et 1.

    1. layer4 (dernière couche de convolution) produit 512 « cartes de motifs » de 7 x 7.
    2. Le gradient dit combien chaque carte fait monter le score de la classe choisie.
    3. On additionne les cartes avec ces poids, on garde ce qui est positif, on agrandit.
    """
    motifs = []
    crochet = modele.layer4.register_forward_hook(lambda couche, entrees, sortie: motifs.append(sortie))
    try:
        with torch.enable_grad():
            score = modele(entree)[0, classe]
            gradient, = torch.autograd.grad(score, motifs[0])
    finally:
        crochet.remove()
    poids = gradient.mean(dim=(2, 3), keepdim=True)
    carte = F.relu((poids * motifs[0]).sum(dim=1, keepdim=True))
    carte = F.interpolate(carte, size=entree.shape[-2:], mode="bilinear", align_corners=False)
    return normaliser(carte[0, 0].detach().cpu().numpy())


def normaliser(carte: np.ndarray) -> np.ndarray:
    """Ramène la zone la plus forte à 1. Une carte entièrement nulle reste nulle."""
    maximum = carte.max()
    return carte / maximum if maximum > 0 else np.zeros_like(carte)
