"""Inventaire des radiographies : une ligne par image dans data/inventaire.csv.

Colonnes : jeu, chemin, label, patient_id, split_source.
Lancement depuis la racine du dépôt : python scripts/inventaire.py
"""
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
SORTIE = Path("data/inventaire.csv")
EXTENSIONS = {".png", ".jpg", ".jpeg"}

CLASSES_DENTS = {
    "Healthy Teeth": "saine",
    "Caries": "carie",
    "Impacted teeth": "incluse",
    "Infection": "infection",
    "Fractured Teeth": "fracturee",
    "BDC-BDR": "couronne_racine_detruite",
}


def est_une_image(chemin):
    return chemin.is_file() and chemin.suffix.lower() in EXTENSIONS


def ligne(jeu, chemin, label, patient_id, split_source=""):
    return {"jeu": jeu, "chemin": str(chemin), "label": label,
            "patient_id": patient_id, "split_source": split_source}


def inventaire_thorax():
    lignes = []
    for chemin in sorted((RAW / "thorax" / "shenzhen").iterdir()):
        if not est_une_image(chemin):
            continue
        morceaux = chemin.stem.split("_")          # CHNCXR_0137_0
        label = "normal" if morceaux[2] == "0" else "tuberculose"
        lignes.append(ligne("thorax", chemin, label, f"thorax_{morceaux[1]}"))
    return lignes


def inventaire_os():
    # dataset.csv donne l'étiquette officielle : on écarte les images rangées dans le mauvais dossier
    reference = pd.read_csv(RAW / "os" / "FracAtlas" / "dataset.csv")
    officiel = dict(zip(reference["image_id"], reference["fractured"]))

    lignes = []
    base = RAW / "os" / "FracAtlas" / "images"
    for dossier, label, code in [("Fractured", "fracture", 1),
                                 ("Non_fractured", "pas_de_fracture", 0)]:
        for chemin in sorted((base / dossier).iterdir()):
            if est_une_image(chemin) and officiel.get(chemin.name) == code:
                lignes.append(ligne("os", chemin, label, f"os_{chemin.stem}"))
    return lignes


def inventaire_genou():
    lignes = []
    for split in ["train", "val", "test"]:
        for dossier_grade in sorted((RAW / "genou" / split).iterdir()):
            for chemin in sorted(dossier_grade.iterdir()):
                if not est_une_image(chemin):
                    continue
                nom = chemin.stem[:-1] if chemin.stem[-1] in "LR" else chemin.stem
                lignes.append(ligne("genou", chemin, f"kl_{dossier_grade.name}",
                                    f"genou_{nom}", split))
    return lignes


def inventaire_colonne():
    lignes = []
    base = RAW / "colonne" / "xkt857dsxk-1" / "ImagesOriginalSize"
    for dossier, label in [("NormalFinal", "normal"), ("SpondFinal", "spondylolisthesis"),
                           ("ScolFinal", "scoliose")]:
        for chemin in sorted((base / dossier).rglob("*")):
            if est_une_image(chemin):
                lignes.append(ligne("colonne", chemin, label,
                                    f"colonne_{dossier}_{chemin.stem}"))
    return lignes


def inventaire_dents():
    lignes = []
    base = RAW / "dents" / "Dental OPG XRAY Dataset" / "Dental OPG (Classification)"
    for dossier in sorted(base.iterdir()):
        if not dossier.is_dir():
            continue
        label = CLASSES_DENTS[dossier.name]
        for chemin in sorted(dossier.iterdir()):
            if est_une_image(chemin):
                lignes.append(ligne("dents", chemin, label, f"dents_{chemin.stem}"))
    return lignes


def main():
    lignes = (inventaire_thorax() + inventaire_os() + inventaire_genou()
              + inventaire_colonne() + inventaire_dents())
    inventaire = pd.DataFrame(lignes)

    assert not inventaire["chemin"].duplicated().any(), "Chemins en double"

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    inventaire.to_csv(SORTIE, index=False)

    print(inventaire["jeu"].value_counts().to_string())
    print(f"\n{SORTIE} : {len(inventaire)} lignes")


if __name__ == "__main__":
    main()
