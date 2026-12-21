"""Tests de la version 2 des dents (image rectangulaire), avec de fausses images."""
import csv

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")  # le job léger de la CI n'a pas PyTorch

import torch  # noqa: E402

from app.modele import preparer_image  # noqa: E402
from app.predictors import build_module  # noqa: E402
from app.pretraitement import lire_taille, mettre_au_format, zone_utile  # noqa: E402
from training import evaluate, train  # noqa: E402
from training import prepare_data as prep  # noqa: E402

CLASSES = prep.CLASSES["dents"]


def fausses_dents(racine):
    """Faux splits.csv et radios deux fois plus larges que hautes."""
    lignes = []
    for partie, nombre in [("train", 6), ("val", 4), ("test", 2)]:
        for i in range(nombre):
            nom = f"{partie}{i}.png"
            Image.new("L", (400, 200), 40 + 30 * i).save(racine / nom)
            label = ["carie", "incluse", "saine"][i % 3]
            lignes.append(["dents", nom, label, f"dents_{nom}", partie])
    splits = racine / "splits.csv"
    with splits.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(["jeu", "chemin", "label", "groupe", "split"])
        ecrivain.writerows(lignes)
    return splits


@pytest.fixture
def donnees(tmp_path):
    prep.preparer(fausses_dents(tmp_path), tmp_path / "data_v2", tmp_path, dents_v2=True)
    return tmp_path / "data_v2"


def entrainer(donnees, sortie, **options):
    options.setdefault("epoques", 1)
    return train.entrainer("dents", donnees, sortie, lot=4, pre_entraine=False,
                           appareil="cpu", v2=True, **options)


def test_preparation_rectangulaire_des_dents_seules(donnees):
    with Image.open(next((donnees / "dents/train").glob("*.png"))) as image:
        assert image.size == (448, 224)
    assert not (donnees / "thorax").exists()


def test_format_rectangulaire():
    radio = Image.new("L", (400, 200), 255)
    assert preparer_image(radio, taille=(448, 224)).shape == (3, 224, 448)
    assert np.asarray(mettre_au_format(radio, (448, 224))).min() == 255  # aucune bande noire
    assert zone_utile((400, 400), (448, 224)) == (112, 0, 336, 224)
    assert lire_taille(224) == (224, 224) and lire_taille([448, 224]) == (448, 224)
    with pytest.raises(ValueError, match="Taille"):
        lire_taille([448])


def test_entrainement_puis_api_et_evaluation(donnees, tmp_path):
    entrainer(donnees, tmp_path / "models_v2")
    chemin = tmp_path / "models_v2/dents/model.pt"
    fichier = torch.load(chemin, weights_only=True)
    assert fichier["taille"] == [448, 224] and fichier["profil"] == "dents-v2"

    module = build_module("dents", {"backend": "torch", "path": str(chemin)})
    assert module.taille == (448, 224)
    _, _, carte, _ = module.analyse(Image.new("L", (300, 300), 90))
    assert carte.shape == (224, 224)  # radio carrée : les bandes noires de côté sont retirées

    evaluate.evaluer("dents", tmp_path / "splits.csv", tmp_path, chemin, tmp_path / "reports_v2",
                     appareil="cpu")
    resume = (tmp_path / "reports_v2/dents/resume.md").read_text(encoding="utf-8")
    assert "448 x 224" in resume and "déjà été vu une fois" in resume


def test_debut_du_reseau_gele_et_arret_sans_progres(donnees, tmp_path, monkeypatch):
    monkeypatch.setattr(train, "PATIENCE_V2", 2)
    monkeypatch.setattr(train, "score_validation", lambda *args: 0.5)  # aucun progrès

    entrainer(donnees, tmp_path / "un", epoques=1)
    debut = torch.load(tmp_path / "un/dents_reprise.pt", weights_only=True)["modele"]
    _, historique = entrainer(donnees, tmp_path / "un", epoques=20)
    fin = torch.load(tmp_path / "un/dents_reprise.pt", weights_only=True)["modele"]

    assert [h["epoque"] for h in historique] == [1, 2, 3]
    for nom in ["conv1.weight", "bn1.running_mean", "layer2.0.conv1.weight"]:
        assert torch.equal(debut[nom], fin[nom]), nom
    assert not torch.equal(debut["layer4.0.conv1.weight"], fin["layer4.0.conv1.weight"])
    # Relancer après l'arrêt ne recommence pas.
    assert len(entrainer(donnees, tmp_path / "un", epoques=20)[1]) == 3


def test_la_v2_n_ecrase_pas_la_v1(donnees, tmp_path):
    train.entrainer("dents", donnees, tmp_path / "models", epoques=1, lot=4, pre_entraine=False,
                    appareil="cpu")
    avant = (tmp_path / "models/dents/model.pt").read_bytes()
    with pytest.raises(train.ErreurEntrainement, match="v1"):
        entrainer(donnees, tmp_path / "models", recommencer=True)
    assert (tmp_path / "models/dents/model.pt").read_bytes() == avant


def test_la_v2_refuse_les_images_carrees_et_les_autres_types(tmp_path):
    splits = fausses_dents(tmp_path)
    prep.preparer(splits, tmp_path / "data", tmp_path)
    with pytest.raises(train.ErreurEntrainement, match="--dents-v2"):
        entrainer(tmp_path / "data", tmp_path / "models_v2")
    with pytest.raises(SystemExit):
        train.main(["--type", "thorax", "--v2"])
