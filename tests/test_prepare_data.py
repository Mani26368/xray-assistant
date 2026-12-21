"""Tests de la préparation des données, avec un faux splits.csv et de fausses images."""
import csv

import numpy as np
import pytest
from PIL import Image

from app.pretraitement import mettre_au_carre, vers_gris_8_bits
from training import prepare_data as prep

ENTETE = ["jeu", "chemin", "label", "patient_id", "split_source", "groupe", "split"]
# (jeu, fichier, label, groupe, split)
LIGNES = [
    ("thorax", "thorax/a.png", "normal", "thorax_g0", "train"),
    ("thorax", "thorax/b.png", "tuberculose", "thorax_g1", "test"),
    ("os", "os/Fractured/x.jpg", "fracture", "os_g0", "val"),
    ("os", "os/Non_fractured/x.jpg", "pas_de_fracture", "os_g1", "val"),  # même nom de fichier
    ("genou", "genou/1L.png", "kl_0", "genou_1", "train"),
    ("genou", "genou/1R.png", "kl_4", "genou_1", "train"),
    ("colonne", "colonne/c.JPG", "scoliose", "colonne_c", "test"),
    ("dents", "dents/Caries/65.jpg", "carie", "dents_g0", "train"),
    ("dents", "dents/Healthy Teeth/65.jpg", "saine", "dents_g0", "train"),
    ("dents", "dents/Impacted teeth/128.jpg", "incluse", "dents_g0", "train"),
    ("dents", "dents/Healthy Teeth/7.jpg", "saine", "dents_g1", "val"),
]


def creer(racine, lignes=LIGNES, antislash=False):
    """Écrit les fausses images et le faux data/splits.csv."""
    splits = racine / "data" / "splits.csv"
    splits.parent.mkdir(parents=True, exist_ok=True)
    with splits.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(ENTETE)
        for jeu, fichier, label, groupe, split in lignes:
            chemin = racine / "data" / "raw" / fichier
            chemin.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (400, 200), (200, 200, 200)).save(chemin)
            relatif = f"data/raw/{fichier}"
            if antislash:
                relatif = relatif.replace("/", "\\")
            ecrivain.writerow([jeu, relatif, label, groupe, "", groupe, split])
    return splits


def preparer(racine, **options):
    return prep.preparer(racine / "data/splits.csv", racine / "data", racine, **options)


def pngs(dossier):
    return sorted(dossier.glob("*.png"))


@pytest.mark.parametrize("antislash", [False, True])
def test_images_rangees_selon_la_colonne_split(tmp_path, antislash):
    creer(tmp_path, antislash=antislash)
    preparer(tmp_path)
    data = tmp_path / "data"

    assert len(pngs(data / "thorax/train/normal")) == 1
    assert len(pngs(data / "thorax/test/tuberculose")) == 1
    assert len(pngs(data / "os/val/fracture")) == 1
    assert len(pngs(data / "os/val/pas_de_fracture")) == 1
    assert len(pngs(data / "genou/train/kl_0_1")) == 1  # kl_0 -> kl_0_1
    assert len(pngs(data / "genou/train/kl_3_4")) == 1  # kl_4 -> kl_3_4
    assert len(pngs(data / "colonne/test/scoliose")) == 1
    with Image.open(pngs(data / "thorax/train/normal")[0]) as image:
        assert image.mode == "L" and image.size == (224, 224)


def test_dents_une_image_par_radio_avec_cinq_reponses(tmp_path):
    creer(tmp_path)
    preparer(tmp_path)

    def lire(partie):
        with (tmp_path / "data/dents" / partie / "labels.csv").open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    (train,), (val,) = lire("train"), lire("val")
    assert [train[c] for c in prep.CLASSES["dents"]] == ["1", "1", "0", "0", "0"]  # carie + incluse
    assert [val[c] for c in prep.CLASSES["dents"]] == ["0"] * 5  # saine
    assert len(pngs(tmp_path / "data/dents/train")) == 1


def test_les_images_non_listees_ne_sont_pas_lues(tmp_path):
    creer(tmp_path)
    (tmp_path / "data/raw/os/abimee.jpg").write_bytes(b"pas une image")
    comptes = preparer(tmp_path)
    assert sum(c["images"] for (jeu, _), c in comptes.items() if jeu == "os") == 2


def test_image_listee_absente(tmp_path):
    creer(tmp_path)
    (tmp_path / "data/raw/thorax/a.png").unlink()
    with pytest.raises(prep.ErreurPreparation, match="introuvables"):
        preparer(tmp_path)
    assert not (tmp_path / "data/thorax").exists()


def test_splits_absent(tmp_path):
    with pytest.raises(prep.ErreurPreparation, match="dvc repro"):
        preparer(tmp_path)


@pytest.mark.parametrize("ligne, message", [
    (("thorax", "thorax/z.png", "rhume", "g9", "train"), "Ligne inconnue"),
    (("thorax", "thorax/z.png", "normal", "thorax_g0", "test"), "deux splits"),
])
def test_ligne_incoherente_refusee(tmp_path, ligne, message):
    creer(tmp_path, LIGNES + [ligne])
    with pytest.raises(prep.ErreurPreparation, match=message):
        preparer(tmp_path)


def test_preparation_existante_non_ecrasee_et_radios_brutes_protegees(tmp_path):
    splits = creer(tmp_path)
    preparer(tmp_path)
    with pytest.raises(prep.ErreurPreparation, match="existe déjà"):
        preparer(tmp_path)
    preparer(tmp_path, ecraser=True)

    # Sortie mal choisie : data/raw/genou/train contiendrait les originaux.
    creer(tmp_path, [("genou", "genou/train/1L.png", "kl_2", "genou_1", "train")])
    with pytest.raises(prep.ErreurPreparation, match="radios brutes"):
        prep.preparer(splits, tmp_path / "data/raw", tmp_path, ecraser=True)
    assert (tmp_path / "data/raw/genou/train/1L.png").is_file()


def test_image_16_bits_pas_blanche():
    valeurs = np.linspace(1000, 40000, 64 * 64).reshape(64, 64).astype(np.uint16)
    sortie = np.asarray(vers_gris_8_bits(Image.fromarray(valeurs)))
    assert sortie.dtype == np.uint8
    assert sortie.min() == 0 and sortie.max() == 255
    assert 100 < sortie.mean() < 155
    assert 100 < np.asarray(mettre_au_carre(Image.fromarray(valeurs))).mean() < 155
