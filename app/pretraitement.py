"""Mise en forme d'une radio, identique à la préparation, à l'entraînement et dans l'API.

Sans PyTorch, pour que la préparation des données et ses tests restent légers.
"""
import numpy as np
from PIL import Image, ImageOps

TAILLE = 224


def vers_gris_8_bits(image: Image.Image) -> Image.Image:
    """Image quelconque -> niveaux de gris 8 bits.

    Une image 16 bits va de 0 à 65535 : la convertir directement la rendrait blanche.
    On étire d'abord ses valeurs entre 0 et 255.
    """
    image = ImageOps.exif_transpose(image)
    if image.mode.startswith("I") or image.mode == "F":
        valeurs = np.asarray(image, dtype=np.float64)
        bas, haut = valeurs.min(), valeurs.max()
        echelle = 255.0 / (haut - bas) if haut > bas else 0.0
        image = Image.fromarray(np.round((valeurs - bas) * echelle).astype(np.uint8))
    return image.convert("L")


def mettre_au_carre(image: Image.Image) -> Image.Image:
    """Gris 8 bits, puis carré de 224 pixels avec des bandes noires : la radio n'est pas déformée."""
    return ImageOps.pad(vers_gris_8_bits(image), (TAILLE, TAILLE), color=0)


def zone_utile(taille_image) -> tuple[int, int, int, int]:
    """(gauche, haut, droite, bas) : où se trouve la radio dans le carré, hors bandes noires."""
    largeur, hauteur = ImageOps.contain(Image.new("1", taille_image), (TAILLE, TAILLE)).size
    gauche, haut = round((TAILLE - largeur) * 0.5), round((TAILLE - hauteur) * 0.5)
    return gauche, haut, gauche + largeur, haut + hauteur
