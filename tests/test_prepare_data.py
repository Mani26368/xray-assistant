"""Tests de la préparation des données, avec de fausses petites images."""
import csv
import io
import zipfile

import numpy as np
import pytest
from PIL import Image

from training import prepare_data as prep

DENTS = "data/raw/dents/Dental OPG XRAY Dataset/Dental OPG (Classification)"


def png(valeur, taille=(40, 30)):
    tampon = io.BytesIO()
    Image.new("L", taille, valeur).save(tampon, format="PNG")
    return tampon.getvalue()


def fichiers_factices():
    fichiers = {f"data/raw/thorax/shenzhen/CHNCXR_{i:04d}_{i % 2}.png": png(i) for i in range(1, 21)}
    # 10 radios dentaires, chacune copiée dans "Healthy Teeth" et "Caries".
    for i in range(10):
        fichiers[f"{DENTS}/Healthy Teeth/{i}.jpg"] = png(100 + i)
        fichiers[f"{DENTS}/Caries/{i}.jpg"] = png(100 + i)
    # Genou : découpage imposé, deux genoux par patient.
    for n, partie in enumerate(["train", "val", "test"]):
        for cote in "LR":
            fichiers[f"data/raw/genou/{partie}/4/900{n}{cote}.png"] = png(200 + n)
    return fichiers


ATTENDU = {"thorax": 20, "dents": 20, "genou": 6}


def faire_zip(chemin, fichiers):
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, contenu in fichiers.items():
            z.writestr(nom, contenu)
    return chemin


def lire_csv(chemin):
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_preparation_complete(tmp_path):
    source = faire_zip(tmp_path / "data.zip", fichiers_factices())
    comptes, manques = prep.preparer(source, tmp_path / "data", attendu=ATTENDU)

    assert manques == []
    assert sum(comptes["thorax"][p]["images"] for p in prep.PARTS) == 20
    assert len(list((tmp_path / "data/thorax/train/tuberculose").glob("*.png"))) == 7
    assert (tmp_path / "data/genou/val/kl_3_4").is_dir()
    assert not (tmp_path / "data/_en_cours").exists()


def test_une_radio_dentaire_reste_dans_un_seul_groupe(tmp_path):
    source = faire_zip(tmp_path / "data.zip", fichiers_factices())
    prep.preparer(source, tmp_path / "data", attendu=ATTENDU)

    lignes = lire_csv(tmp_path / "data/splits/dents.csv")
    assert len(lignes) == 10  # 20 fichiers, mais 10 radios
    for partie in prep.PARTS:
        for ligne in lire_csv(tmp_path / "data/dents" / partie / "labels.csv"):
            assert ligne["carie"] == "1" and ligne["incluse"] == "0"


def test_deux_versions_d_une_radio_sont_regroupees():
    images = [
        {"personne": "120", "empreinte": "a", "imposé": None},
        {"personne": "120", "empreinte": "b", "imposé": None},  # même nom, retouchée
        {"personne": "7", "empreinte": "b", "imposé": None},    # autre nom, même contenu
        {"personne": "8", "empreinte": "c", "imposé": None},
    ]
    assert sorted(len(g) for g in prep.regrouper(images)) == [1, 3]


def test_etiquettes_rares_presentes_partout():
    parties = prep.decouper([["rare"]] * 13 + [["courant"]] * 200)
    rares = parties[:13]
    assert set(rares) == set(prep.PARTS)
    assert parties == prep.decouper([["rare"]] * 13 + [["courant"]] * 200)  # graine fixe


def test_image_16_bits_pas_blanche():
    valeurs = np.linspace(1000, 40000, 64 * 64).reshape(64, 64).astype(np.uint16)
    sortie = np.asarray(prep.vers_gris_8_bits(Image.fromarray(valeurs)))
    assert sortie.dtype == np.uint8
    assert sortie.min() == 0 and sortie.max() == 255
    assert 100 < sortie.mean() < 155


def test_grande_image_reduite():
    assert prep.vers_gris_8_bits(Image.new("RGB", (3000, 1500))).size == (512, 256)


def test_dossier_incomplet_refuse(tmp_path):
    fichiers = fichiers_factices()
    del fichiers["data/raw/thorax/shenzhen/CHNCXR_0001_1.png"]
    source = faire_zip(tmp_path / "data.zip", fichiers)

    with pytest.raises(prep.SourceIncomplete, match="thorax : 19 images lisibles sur 20"):
        prep.preparer(source, tmp_path / "data", attendu=ATTENDU)
    assert not (tmp_path / "data/thorax").exists()


def test_zip_coupe_refuse_puis_recupere(tmp_path):
    complet = faire_zip(tmp_path / "data.zip", fichiers_factices()).read_bytes()
    dernier = complet.rfind(b"PK\x03\x04", 0, complet.find(b"PK\x01\x02"))
    coupe = tmp_path / "coupe.zip"
    coupe.write_bytes(complet[: dernier + 90] + bytes(500))  # fin remplacée par des zéros

    with pytest.raises(prep.SourceIncomplete, match="incomplet"):
        prep.preparer(coupe, tmp_path / "data", attendu=ATTENDU)

    comptes, manques = prep.preparer(coupe, tmp_path / "data", accepter_incomplet=True, attendu=ATTENDU)
    assert any("abîmé" in m for m in manques)
    assert sum(comptes["thorax"][p]["images"] for p in prep.PARTS) == 20


def test_preparation_existante_non_ecrasee(tmp_path):
    source = faire_zip(tmp_path / "data.zip", fichiers_factices())
    prep.preparer(source, tmp_path / "data", attendu=ATTENDU)
    with pytest.raises(prep.SourceIncomplete, match="existe déjà"):
        prep.preparer(source, tmp_path / "data", attendu=ATTENDU)
    prep.preparer(source, tmp_path / "data", ecraser=True, attendu=ATTENDU)
