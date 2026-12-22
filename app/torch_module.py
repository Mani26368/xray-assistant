"""Le vrai modèle d'un type de radio, lu dans models/<type>/model.pt.

Fichier séparé : PyTorch n'est chargé que si un module utilise `backend: torch`.
"""
import hashlib
from pathlib import Path

import torch
from PIL import Image

from app.gradcam import grad_cam, normaliser
from app.modele import construire_modele, preparer_image, reponse_dents
from app.predictors import Module
from app.pretraitement import TAILLE, lire_taille, vers_gris_8_bits, zone_utile


class TorchModule(Module):
    def __init__(self, type_radio: str, chemin):
        chemin = Path(chemin)
        if not chemin.is_file():
            raise FileNotFoundError(f"Modèle du type {type_radio} absent : {chemin}")
        fichier = torch.load(chemin, map_location="cpu", weights_only=True)
        if fichier["type"] != type_radio:
            raise ValueError(f"{chemin} est un modèle « {fichier['type']} », pas « {type_radio} ».")
        # Les images sont préparées à la taille apprise. Modèles sans indication : carré de 224.
        self.taille = lire_taille(fichier.get("taille", TAILLE))

        self.labels = fichier["classes"]
        self.seuils = fichier["seuils"]  # un seuil par problème, ou None s'il n'y a qu'une réponse
        self.plusieurs = self.seuils is not None
        self.version = f"{type_radio}-epoque{fichier['epoque']}-{hashlib.sha256(chemin.read_bytes()).hexdigest()[:8]}"
        self.modele = construire_modele(len(self.labels))
        self.modele.load_state_dict(fichier["modele"])
        self.modele.eval()

    def analyse(self, image: Image.Image):
        """(réponse, confiance, carte, informations en plus)."""
        entree = preparer_image(image, taille=self.taille).unsqueeze(0)
        with torch.no_grad():
            sorties = self.modele(entree)[0]

        if self.plusieurs:
            probas = sorties.sigmoid().tolist()
            reponse, classe = reponse_dents(probas, self.labels, self.seuils)
            # « saine » : confiance = à quel point le problème le plus probable est peu probable.
            confiance = 1 - probas[classe] if reponse == "saine" else probas[classe]
        else:
            probas = sorties.softmax(dim=0).tolist()
            classe = max(range(len(probas)), key=probas.__getitem__)
            reponse, confiance = self.labels[classe], probas[classe]

        carte = grad_cam(self.modele, entree, classe)
        # On retire les bandes noires ajoutées autour de la radio, pour que la carte se superpose juste.
        gauche, haut, droite, bas = zone_utile(vers_gris_8_bits(image).size, self.taille)
        carte = normaliser(carte[haut:bas, gauche:droite])
        # Probabilité de chaque classe (pour les dents : de chaque problème, indépendamment des autres).
        probabilites = {c: round(float(p), 4) for c, p in zip(self.labels, probas)}
        return reponse, float(confiance), carte, {"heatmap_label": self.labels[classe],
                                                  "probabilities": probabilites, "multi_label": self.plusieurs}

    def predict(self, image):
        return self.analyse(image)[:3]
