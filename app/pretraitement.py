"""Mise en forme d'une radio, identique à la préparation, à l'entraînement et dans l'API.

Sans PyTorch, pour que la préparation des données et ses tests restent légers.
"""
import numpy as np
from PIL import Image, ImageOps

TAILLE = 224  # côté du carré des images, sauf si le modèle en demande une autre (dents v2)


def lire_taille(valeur) -> tuple[int, int]:
    """Taille écrite dans model.pt -> (largeur, hauteur). Un seul nombre veut dire un carré."""
    taille = (valeur, valeur) if isinstance(valeur, int) else tuple(valeur)
    if len(taille) != 2 or not all(isinstance(c, int) and c >= 32 for c in taille):
        raise ValueError(f"Taille d'image incompréhensible : {valeur!r}")
    return taille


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


def mettre_au_format(image: Image.Image, taille=(TAILLE, TAILLE)) -> Image.Image:
    """Gris 8 bits, puis (largeur, hauteur) avec des bandes noires : la radio n'est pas déformée."""
    return ImageOps.pad(vers_gris_8_bits(image), taille, color=0)


def mettre_au_carre(image: Image.Image) -> Image.Image:
    """Le format habituel : un carré de 224 pixels."""
    return mettre_au_format(image)


def zone_utile(taille_image, taille=(TAILLE, TAILLE)) -> tuple[int, int, int, int]:
    """(gauche, haut, droite, bas) : où se trouve la radio dans le cadre, hors bandes noires."""
    largeur, hauteur = ImageOps.contain(Image.new("1", taille_image), taille).size
    gauche, haut = round((taille[0] - largeur) * 0.5), round((taille[1] - hauteur) * 0.5)
    return gauche, haut, gauche + largeur, haut + hauteur
