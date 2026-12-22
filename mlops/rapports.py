"""Lecture des rapports d'évaluation. Ne recalcule rien : recopie les chiffres écrits dans
reports/<type>/resume.md et metrics/router_metrics.json. N'a pas besoin de MLflow."""
import json
import re
from pathlib import Path


def nombre(texte: str):
    try:
        return float(texte)
    except ValueError:
        return None  # par exemple « non calculable »


def lire_rapport(chemin) -> dict:
    """-> {"reglages": {...}, "scores": {...}} à partir d'un resume.md."""
    texte = Path(chemin).read_text(encoding="utf-8")
    reglages, scores = {}, {}
    if m := re.search(r"Images de test : (\d+)", texte):
        reglages["images_test"] = int(m.group(1))
    if m := re.search(r"Modèle : époque (\d+), empreinte (\w+)", texte):
        reglages["meilleure_epoque"] = int(m.group(1))
        reglages["empreinte_modele"] = m.group(2)
    if m := re.search(r"Découpage : empreinte (\w+)", texte):
        reglages["empreinte_decoupage"] = m.group(1)
    if m := re.search(r"F1 moyen \(macro\) : ([0-9.]+)", texte):
        scores["f1_macro_test"] = float(m.group(1))
    if m := re.search(r"Exactitude : ([0-9.]+)", texte):
        scores["exactitude_test"] = float(m.group(1))

    # Tableau par classe : | classe | exemples | précision | rappel | F1 | (seuil) |
    for ligne in texte.splitlines():
        cases = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if len(cases) < 5 or not cases[1].isdigit():
            continue
        classe = cases[0]
        for nom, valeur in zip(["precision", "rappel", "f1"], cases[2:5]):
            if (v := nombre(valeur)) is not None:
                scores[f"{nom}_{classe}"] = v
        if len(cases) >= 6 and (v := nombre(cases[5])) is not None:
            reglages[f"seuil_{classe}"] = v
    return {"reglages": reglages, "scores": scores}


REGLAGES_ROUTEUR = ("epoques", "graine", "images_train", "seuil")


def lire_metriques_routeur(chemin) -> dict:
    """-> {"reglages": {...}, "scores": {...}} à partir de metrics/router_metrics.json."""
    mesures = json.loads(Path(chemin).read_text(encoding="utf-8"))
    reglages = {k: v for k, v in mesures.items() if k in REGLAGES_ROUTEUR}
    scores = {k: float(v) for k, v in mesures.items()
              if k not in REGLAGES_ROUTEUR and isinstance(v, (int, float)) and not isinstance(v, bool)}
    return {"reglages": reglages, "scores": scores}
