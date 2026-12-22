"""Tests des seuils des dents en validation croisée (fausses petites images, sans Internet ni GPU)."""
import csv
import json
import shutil

import pytest
from PIL import Image

pytest.importorskip("torch")  # le job léger de la CI n'a pas PyTorch

import torch  # noqa: E402

from training import seuils_cv  # noqa: E402
from training.prepare_data import CLASSES  # noqa: E402
from training.train import sauver  # noqa: E402


def creer_projet(racine):
    """10 radios de dents (2 par pli) en train et val, data/plis.csv et un faux modèle final."""
    plis = [["jeu", "chemin", "groupe", "pli"]]
    for partie, numeros in [("train", range(8)), ("val", range(8, 10))]:
        dossier = racine / "donnees" / "dents" / partie
        dossier.mkdir(parents=True)
        lignes = [["fichier", *CLASSES["dents"]]]
        for i in numeros:
            groupe = f"dents_g{i}"
            Image.new("L", (64, 48), 20 * i).save(dossier / f"{groupe}.png")
            lignes.append([f"{groupe}.png", i % 2, int(i < 5), int(i in (1, 6)), int(i in (2, 7)), int(i > 6)])
            plis.append(["dents", f"data/raw/dents/{i}.jpg", groupe, i % 5])
        with (dossier / "labels.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(lignes)
    with (racine / "plis.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(plis)
    sauver({"type": "dents", "classes": CLASSES["dents"], "seuils": [0.5] * 5, "epoque": 3,
            "modele": {}}, racine / "final.pt")
    return racine


def lancer(projet):
    return seuils_cv.seuils_par_validation_croisee(
        projet / "donnees", projet / "plis.csv", projet / "sortie", projet / "final.pt",
        v2=False, epoques=1, appareil="cpu", pre_entraine=False)


@pytest.fixture(scope="module")
def resultat(tmp_path_factory):
    """Les 5 entraînements une seule fois pour tous les tests : chaque modèle pèse environ 45 Mo."""
    projet = creer_projet(tmp_path_factory.mktemp("seuils_cv"))
    rapport = lancer(projet)
    # Les modèles des plis ne servent plus : on libère la place (les prédictions restent).
    for k in range(5):
        for dossier in ("modeles", "reprise"):
            shutil.rmtree(projet / "sortie" / f"pli_{k}" / dossier)
    return projet, rapport


@pytest.fixture
def projet(tmp_path):
    return creer_projet(tmp_path)


def test_chaque_radio_est_predite_une_fois_hors_pli(resultat):
    projet, rapport = resultat
    assert rapport["radios_hors_pli"] == 10
    for k in range(5):
        with (projet / "sortie" / f"pli_{k}" / "donnees" / "dents" / "val" / "labels.csv").open() as f:
            tenus = {ligne["fichier"].rsplit("/", 1)[-1] for ligne in csv.DictReader(f)}
        with (projet / "sortie" / f"pli_{k}" / "donnees" / "dents" / "train" / "labels.csv").open() as f:
            appris = {ligne["fichier"].rsplit("/", 1)[-1] for ligne in csv.DictReader(f)}
        assert len(tenus) == 2 and not tenus & appris  # une radio n'est jamais apprise ET prédite


def test_nouveau_modele_avec_les_seuils_de_la_validation_croisee(resultat):
    projet, rapport = resultat
    final = torch.load(projet / "sortie" / "dents" / "model.pt", weights_only=True)
    assert final["seuils"] == list(rapport["seuils_validation_croisee"].values())
    assert "validation croisée" in final["seuils_origine"]
    assert all(0.05 <= s <= 0.95 for s in final["seuils"])
    assert json.loads((projet / "sortie" / "seuils_cv.json").read_text(encoding="utf-8"))["plis"] == 5


def test_reprise_ne_refait_pas_les_plis_finis(resultat, capsys):
    projet, _ = resultat
    lancer(projet)
    assert capsys.readouterr().out.count("déjà fait") == 5


def test_radio_sans_pli(projet):
    (projet / "plis.csv").write_text("jeu,chemin,groupe,pli\n", encoding="utf-8")
    with pytest.raises(seuils_cv.ErreurSeuils):
        lancer(projet)


def test_rapport_indique_l_origine_des_seuils(tmp_path):
    from tests.test_dents_v2 import entrainer as entrainer_v2
    from tests.test_dents_v2 import fausses_dents
    from training import evaluate
    from training.prepare_data import preparer

    splits = fausses_dents(tmp_path)
    preparer(splits, tmp_path / "data_v2", tmp_path, dents_v2=True)
    entrainer_v2(tmp_path / "data_v2", tmp_path / "models_v2")
    modele = torch.load(tmp_path / "models_v2/dents/model.pt", weights_only=True)
    sauver({**modele, "seuils_origine": "validation croisée, 5 plis de data/plis.csv"}, tmp_path / "cv.pt")

    evaluate.evaluer("dents", splits, tmp_path, tmp_path / "cv.pt", tmp_path / "rapports", appareil="cpu")
    resume = (tmp_path / "rapports/dents/resume.md").read_text(encoding="utf-8")
    assert "Origine des seuils : validation croisée" in resume
    assert "choisis sur la validation" not in resume
    assert "déjà été vu deux fois" in resume
    assert "plusieurs problèmes" in resume
