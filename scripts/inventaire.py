"""Inventaire des radiographies : une ligne par image dans data/inventaire.csv.

Colonnes : jeu, chemin, label, patient_id, split_source, groupe.
- Les images abîmées (fichier coupé, illisible) sont retirées.
- groupe = radio unique : les images d'un même patient et les copies d'une même radio
  (empreinte visuelle proche) ont le même groupe. Le découpage se fait sur ce groupe.
- Os : une même radio rangée à la fois en « fracture » et « pas de fracture » est retirée.
Lancement depuis la racine du dépôt : python scripts/inventaire.py
"""
from pathlib import Path

import imagehash
import numpy as np
import pandas as pd
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

RAW = Path("data/raw")
SORTIE = Path("data/inventaire.csv")
EXTENSIONS = {".png", ".jpg", ".jpeg"}

# Distance maximale entre deux empreintes visuelles pour dire « même radio ».
# Choisie à l'œil dans notebooks/03_controle_images.ipynb.
SEUILS = {"os": 4, "thorax": 2, "dents": 6}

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


def est_intacte(chemin):
    try:
        with Image.open(chemin) as img:
            img.load()
        return True
    except Exception:
        return False


def empreinte_visuelle(chemin):
    with Image.open(chemin) as img:
        return imagehash.phash(img.convert("L")).hash.flatten()


def paires_proches(empreintes, seuil):
    H = np.stack(empreintes)
    paires = []
    for i in range(len(H) - 1):
        distances = (H[i] != H[i + 1:]).sum(axis=1)
        for j in np.where(distances <= seuil)[0]:
            paires.append((i, i + 1 + j, int(distances[j])))
    return paires


def ajouter_groupes(df):
    """Colonne groupe = radio unique. Renvoie aussi les lignes d'os à retirer (étiquettes contraires)."""
    df["groupe"] = df["patient_id"]
    a_retirer = set()

    for jeu, seuil in SEUILS.items():
        lignes_jeu = df.index[df["jeu"] == jeu].to_numpy()
        n = len(lignes_jeu)
        empreintes = [empreinte_visuelle(df.at[i, "chemin"]) for i in lignes_jeu]
        paires = paires_proches(empreintes, seuil)

        # liens : radios proches + images du même patient
        a = [p[0] for p in paires]
        b = [p[1] for p in paires]
        codes_patient = pd.factorize(df.loc[lignes_jeu, "patient_id"])[0]
        premier = {}
        for k, code in enumerate(codes_patient):
            premier.setdefault(code, k)
            a.append(k)
            b.append(premier[code])

        graphe = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
        _, composantes = connected_components(graphe, directed=False)
        df.loc[lignes_jeu, "groupe"] = [f"{jeu}_g{c}" for c in composantes]

        # Os : même radio (distance 0) avec des étiquettes contraires -> on ne sait pas laquelle croire
        if jeu == "os":
            for i, j, d in paires:
                if d == 0 and df.at[lignes_jeu[i], "label"] != df.at[lignes_jeu[j], "label"]:
                    a_retirer.update([lignes_jeu[i], lignes_jeu[j]])

    return df, a_retirer


def main():
    lignes = (inventaire_thorax() + inventaire_os() + inventaire_genou()
              + inventaire_colonne() + inventaire_dents())
    inventaire = pd.DataFrame(lignes)

    intactes = inventaire["chemin"].apply(lambda c: est_intacte(Path(c)))
    abimees = inventaire[~intactes]
    inventaire = inventaire[intactes].reset_index(drop=True)

    inventaire, a_retirer = ajouter_groupes(inventaire)
    inventaire = inventaire.drop(index=list(a_retirer)).reset_index(drop=True)

    assert not inventaire["chemin"].duplicated().any(), "Chemins en double"

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    inventaire.to_csv(SORTIE, index=False)

    print("Images abîmées retirées :", abimees["jeu"].value_counts().to_dict())
    print("Os retirés (même radio, étiquettes contraires) :", len(a_retirer))
    print()
    resume = inventaire.groupby("jeu").agg(images=("chemin", "size"),
                                           patients=("patient_id", "nunique"),
                                           radios_uniques=("groupe", "nunique"))
    print(resume.to_string())
    print(f"\n{SORTIE} : {len(inventaire)} lignes")


if __name__ == "__main__":
    main()
