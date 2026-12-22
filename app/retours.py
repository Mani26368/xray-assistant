"""Avis du médecin sur une prédiction : d'accord, ou pas d'accord avec la bonne réponse.

Ces avis sont les seules étiquettes disponibles en production. Ils permettent de suivre la
justesse réelle des modèles dans le temps (et pas seulement la confiance qu'ils s'accordent).
Ils sont écrits dans logs/retours.jsonl, à côté du journal des prédictions, sans image ni nom de fichier.

Pas de texte libre : un commentaire pourrait contenir le nom d'un patient. L'avis se limite à des choix
(d'accord, ou la bonne réponse parmi celles du modèle) ; un champ « commentaire » envoyé est ignoré.
Un médecin ne donne un avis que sur ses propres analyses et ne voit que ses avis ; un administrateur voit tout.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import exiger_connexion

RETOURS_PATH = Path(os.environ.get("RETOURS_LOG", "logs/retours.jsonl"))


class Avis(BaseModel):
    prediction_id: str = Field(min_length=6, max_length=40)
    accord: bool
    correction: str | None = Field(default=None, max_length=80)  # la bonne réponse, si pas d'accord


def lire_jsonl(chemin: Path) -> list[dict]:
    if not chemin.is_file():
        return []
    lignes = []
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        try:
            lignes.append(json.loads(ligne))
        except json.JSONDecodeError:
            continue  # une ligne coupée ne bloque pas la lecture
    return lignes


def voit_tout(utilisateur: dict | None) -> bool:
    """Connexion coupée (tests) ou administrateur : toutes les lignes. Sinon, seulement les siennes."""
    return utilisateur is None or utilisateur.get("role") == "administrateur"


def lignes_visibles(lignes: list[dict], utilisateur: dict | None) -> list[dict]:
    if voit_tout(utilisateur):
        return lignes
    return [ligne for ligne in lignes if ligne.get("utilisateur") == utilisateur["identifiant"]]


def creer_routeur(journal_predictions, etiquettes_du_type) -> APIRouter:
    """journal_predictions() -> chemin du journal ; etiquettes_du_type(type) -> réponses possibles."""
    routeur = APIRouter(prefix="/retours", tags=["avis des médecins"])

    @routeur.post("")
    def donner_avis(avis: Avis, utilisateur: dict | None = Depends(exiger_connexion)):
        prediction = next((p for p in reversed(lire_jsonl(journal_predictions()))
                           if p.get("prediction_id") == avis.prediction_id), None)
        if prediction is None:
            raise HTTPException(404, "Prédiction inconnue : l'avis ne peut pas être enregistré.")
        if not voit_tout(utilisateur) and prediction.get("utilisateur") != utilisateur["identifiant"]:
            raise HTTPException(403, "Seul le médecin qui a demandé l'analyse peut donner son avis.")
        if prediction.get("status") != "ok":
            raise HTTPException(400, "Aucune prédiction n'a été donnée pour cette analyse : rien à valider.")
        if not avis.accord:
            possibles = etiquettes_du_type(prediction["radio_type"]) + (["saine"] if prediction["radio_type"] == "dents" else [])
            if avis.correction not in possibles:
                raise HTTPException(400, "Choisir la bonne réponse parmi celles du modèle.")
        retour = {
            "time": datetime.now(timezone.utc).isoformat(),
            "prediction_id": avis.prediction_id,
            "utilisateur": utilisateur["identifiant"] if utilisateur else None,
            "radio_type": prediction["radio_type"],
            "label_predit": prediction.get("label"),
            "model_version": prediction.get("model_version"),
            "accord": avis.accord,
            "correction": None if avis.accord else avis.correction,
        }
        RETOURS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with RETOURS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(retour, ensure_ascii=False) + "\n")
        return retour

    @routeur.get("")
    def lister_avis(utilisateur: dict | None = Depends(exiger_connexion)):
        """Le dernier avis de chaque prédiction (un médecin peut changer d'avis) ; ses avis seulement pour un médecin."""
        derniers = {}
        for r in lignes_visibles(lire_jsonl(RETOURS_PATH), utilisateur):
            derniers[r["prediction_id"]] = r
        return list(derniers.values())

    return routeur
