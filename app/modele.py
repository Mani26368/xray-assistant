"""Ce que l'entraînement et l'API doivent faire exactement pareil.

Si l'API préparait les images autrement que l'entraînement, le modèle se tromperait.
Ces fonctions sont donc écrites une seule fois, ici (dans app/, qui est copié dans Docker).
"""
from PIL import Image
from torch import nn
from torchvision import models, transforms

from app.pretraitement import TAILLE, mettre_au_carre, mettre_au_format  # noqa: F401

# Couleurs moyennes d'ImageNet : ResNet18 a appris avec des images normalisées ainsi.
MOYENNE = [0.485, 0.456, 0.406]
ECART = [0.229, 0.224, 0.225]


_EN_TENSEUR = transforms.Compose([
    transforms.Grayscale(num_output_channels=3),  # ResNet18 attend 3 canaux
    transforms.ToTensor(),
    transforms.Normalize(MOYENNE, ECART),
])

# Seulement pour l'entraînement : petites variations pour éviter l'apprentissage par cœur.
_VARIATIONS = transforms.Compose([
    transforms.RandomAffine(degrees=7, translate=(0.05, 0.05), scale=(0.95, 1.05)),
    transforms.ColorJitter(brightness=0.15, contrast=0.15),
])

# Dents v2 : très peu de radios, donc un peu plus de lumière et de contraste. Jamais de retournement.
VARIATIONS_DENTS_V2 = transforms.Compose([
    transforms.RandomAffine(degrees=7, translate=(0.05, 0.05), scale=(0.95, 1.05)),
    transforms.ColorJitter(brightness=0.25, contrast=0.25),
])


def preparer_image(image: Image.Image, avec_variations: bool = False, taille=(TAILLE, TAILLE),
                   variations=_VARIATIONS):
    """Image PIL -> tableau de nombres (3, hauteur, largeur) que le modèle sait lire."""
    image = mettre_au_format(image, taille)
    if avec_variations:
        image = variations(image)
    return _EN_TENSEUR(image)


def construire_modele(nombre_de_classes: int, pre_entraine: bool = False) -> nn.Module:
    """ResNet18 dont on remplace la dernière couche (1000 objets) par nos classes."""
    poids = models.ResNet18_Weights.IMAGENET1K_V1 if pre_entraine else None
    modele = models.resnet18(weights=poids)
    modele.fc = nn.Linear(modele.fc.in_features, nombre_de_classes)
    return modele


def reponse_dents(probabilites, classes, seuils):
    """Transforme les 5 probabilités en réponse affichée.

    Renvoie (texte, numéro du problème à montrer sur la carte de chaleur).
    Un problème est détecté si sa probabilité atteint SON seuil. La carte montre le plus
    probable des problèmes détectés ; si la radio est « saine », le plus probable de tous.
    """
    detectes = [i for i, p in enumerate(probabilites) if p >= seuils[i]]
    texte = " + ".join(classes[i] for i in detectes) or "saine"
    candidats = detectes or range(len(classes))
    return texte, max(candidats, key=lambda i: probabilites[i])
