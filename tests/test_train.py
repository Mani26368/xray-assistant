"""Tests de l'entraînement, avec de fausses petites images (sans Internet, sans carte graphique)."""
import csv

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")  # le job léger de la CI n'a pas PyTorch

import torch  # noqa: E402

from app import modele as commun  # noqa: E402
from training import train  # noqa: E402
from training.prepare_data import CLASSES  # noqa: E402


def image(chemin, valeur):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", (64, 48), valeur).save(chemin)


@pytest.fixture
def donnees(tmp_path):
    """Thorax : images sombres = normal, claires = tuberculose. Dents : 8 radios par groupe."""
    for partie in ["train", "val"]:
        for i in range(4):
            image(tmp_path / "thorax" / partie / "normal" / f"{i}.png", 20 + i)
            image(tmp_path / "thorax" / partie / "tuberculose" / f"{i}.png", 220 + i)
        dossier = tmp_path / "dents" / partie
        with_header = [["fichier", *CLASSES["dents"]]]
        for i in range(8):
            image(dossier / f"{i}.png", 30 * i)
            with_header.append([f"{i}.png", i % 2, int(i < 3), int(i == 0), 0, int(i > 5)])
        with (dossier / "labels.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(with_header)
    return tmp_path


def lancer(type_radio, donnees, sortie, **options):
    options.setdefault("epoques", 2)
    return train.entrainer(type_radio, donnees, sortie, lot=4, pre_entraine=False,
                           appareil="cpu", **options)


@pytest.mark.parametrize("type_radio", ["thorax", "dents"])
def test_entrainement_ecrit_un_modele_utilisable(type_radio, donnees, tmp_path):
    lancer(type_radio, donnees, tmp_path / "models", epoques=1)

    fichier = torch.load(tmp_path / "models" / type_radio / "model.pt", weights_only=True)
    assert fichier["classes"] == CLASSES[type_radio]
    modele = commun.construire_modele(len(fichier["classes"]))
    modele.load_state_dict(fichier["modele"])
    assert (tmp_path / "models" / f"{type_radio}_reprise.pt").is_file()
    assert (tmp_path / "models" / f"{type_radio}_historique.csv").is_file()
    if type_radio == "dents":
        assert len(fichier["seuils"]) == 5 and all(0 < s < 1 for s in fichier["seuils"])
    else:
        assert fichier["seuils"] is None


def test_reprise_donne_le_meme_resultat_que_sans_interruption(donnees, tmp_path):
    lancer("thorax", donnees, tmp_path / "direct", epoques=2)
    lancer("thorax", donnees, tmp_path / "coupe", epoques=1)
    _, historique = lancer("thorax", donnees, tmp_path / "coupe", epoques=2)

    assert [h["epoque"] for h in historique] == [1, 2]
    direct = torch.load(tmp_path / "direct/thorax_reprise.pt", weights_only=True)["modele"]
    repris = torch.load(tmp_path / "coupe/thorax_reprise.pt", weights_only=True)["modele"]
    for nom in direct:
        assert torch.allclose(direct[nom], repris[nom]), nom


def test_reprise_refusee_si_les_reglages_changent(donnees, tmp_path):
    lancer("thorax", donnees, tmp_path / "models", epoques=1)
    with pytest.raises(train.ErreurEntrainement, match="--recommencer"):
        lancer("thorax", donnees, tmp_path / "models", epoques=2, vitesse=0.5)
    lancer("thorax", donnees, tmp_path / "models", epoques=1, vitesse=0.5, recommencer=True)


def test_points_de_reprise_dans_un_autre_dossier(donnees, tmp_path):
    lancer("thorax", donnees, tmp_path / "models", reprise=tmp_path / "drive", epoques=1)
    assert (tmp_path / "drive/thorax_reprise.pt").is_file()


def test_donnees_absentes(tmp_path):
    with pytest.raises(train.ErreurEntrainement, match="Aucune image"):
        lancer("genou", tmp_path, tmp_path / "models")


def test_seuils_regles_sur_la_validation():
    vrais = np.array([[0, 0], [0, 0], [1, 0], [1, 0]])
    probas = np.array([[0.1, 0.2], [0.2, 0.9], [0.3, 0.1], [0.4, 0.3]])
    premier, sans_cas = train.regler_seuils(vrais, probas)
    assert 0.2 < premier <= 0.3  # sépare parfaitement, alors que 0,5 ne détecterait rien
    assert sans_cas == 0.5


def test_scores_de_validation():
    vrais = np.array([0, 0, 0, 1])
    toujours_0 = np.array([[0.9, 0.1]] * 4)
    assert train.score_validation("thorax", vrais, toujours_0) == 0.5  # et non 0,75
    assert train.precision_moyenne(np.array([1, 0]), np.array([0.9, 0.1])) == 1.0
    assert train.precision_moyenne(np.array([0, 1]), np.array([0.9, 0.1])) == 0.5


def test_reponse_dents():
    classes = CLASSES["dents"]
    seuils = [0.5, 0.3, 0.5, 0.5, 0.5]
    assert commun.reponse_dents([0.7, 0.9, 0.1, 0.1, 0.1], classes, seuils) == ("carie + incluse", 1)
    assert commun.reponse_dents([0.1, 0.2, 0.4, 0.1, 0.1], classes, seuils) == ("saine", 2)
    # La carte ne montre pas un problème non détecté, même plus probable.
    assert commun.reponse_dents([0.45, 0.35, 0.1, 0.1, 0.1], classes, seuils) == ("incluse", 1)


def test_image_mise_au_carre_sans_deformation():
    carre = commun.mettre_au_carre(Image.new("L", (400, 200), 255))
    assert carre.size == (224, 224)
    assert carre.getpixel((112, 112)) == 255 and carre.getpixel((112, 10)) == 0
    assert commun.preparer_image(Image.new("L", (400, 200))).shape == (3, 224, 224)
