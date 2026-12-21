"""Tests de l'évaluation, avec de faux modèles et de fausses images."""
import csv

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")  # le job léger de la CI n'a pas PyTorch

import torch  # noqa: E402

from app.modele import construire_modele  # noqa: E402
from training import evaluate  # noqa: E402
from training.prepare_data import CLASSES  # noqa: E402


def faux_modele(chemin, type_radio, sorties, seuils=None):
    """Modèle qui répond toujours la même chose : poids à zéro, seul le biais compte."""
    modele = construire_modele(len(CLASSES[type_radio]))
    with torch.no_grad():
        modele.fc.weight.zero_()
        modele.fc.bias.copy_(torch.tensor(sorties, dtype=torch.float32))
    torch.save({"type": type_radio, "classes": CLASSES[type_radio], "epoque": 1, "score_val": 0.0,
                "seuils": seuils, "modele": modele.state_dict()}, chemin)
    return chemin


def faux_splits(racine, jeu, lignes):
    """lignes : (fichier, label, groupe, split)."""
    splits = racine / "splits.csv"
    with splits.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(["jeu", "chemin", "label", "groupe", "split"])
        for fichier, label, groupe, split in lignes:
            Image.new("L", (64, 48), 100).save(racine / fichier)
            ecrivain.writerow([jeu, fichier, label, groupe, split])
    return splits


def test_colonne_seul_le_test_est_mesure(tmp_path):
    lignes = [(f"n{i}.png", "normal", f"n{i}", "test") for i in range(12)]
    lignes += [(f"s{i}.png", "scoliose", f"s{i}", "test") for i in range(4)]
    lignes += [("autre.png", "spondylolisthesis", "a", "train")]  # ne doit pas compter
    splits = faux_splits(tmp_path, "colonne", lignes)
    modele = faux_modele(tmp_path / "colonne.pt", "colonne", [5, 0, 0])  # répond toujours « normal »

    normal, spondy, scoliose = evaluate.evaluer("colonne", splits, tmp_path, modele, tmp_path / "reports",
                                                appareil="cpu")

    assert (normal["exemples"], normal["precision"], normal["rappel"]) == (12, 0.75, 1.0)
    assert (spondy["exemples"], spondy["f1"]) == (0, None)
    assert (scoliose["precision"], scoliose["rappel"], scoliose["f1"]) == (None, 0.0, 0.0)
    resume = (tmp_path / "reports/colonne/resume.md").read_text(encoding="utf-8")
    assert "F1 moyen (macro) : 0.429" in resume and "sans spondylolisthesis" in resume
    assert "**scoliose** : seulement 4 exemples" in resume and "**normal** : seulement" not in resume
    with Image.open(tmp_path / "reports/colonne/matrice_confusion.png") as image:
        assert image.width > 300


def test_dents_cinq_reponses_avec_les_seuils_du_modele(tmp_path):
    lignes = [("a.png", "carie", "g0", "test"), ("b.png", "incluse", "g0", "test"),
              ("c.png", "fracturee", "g1", "test"), ("d.png", "saine", "g2", "test")]
    splits = faux_splits(tmp_path, "dents", lignes)
    # Probabilité 0,5 partout : seuls les seuils décident.
    seuils = [0.4, 0.6, 0.6, 0.4, 0.6]
    modele = faux_modele(tmp_path / "dents.pt", "dents", [0] * 5, seuils)

    resultat = {m["classe"]: m for m in evaluate.evaluer("dents", splits, tmp_path, modele,
                                                         tmp_path / "reports", appareil="cpu")}

    assert resultat["carie"]["rappel"] == 1.0 and resultat["carie"]["precision"] == pytest.approx(1 / 3)
    assert resultat["incluse"]["rappel"] == 0.0
    assert resultat["fracturee"]["exemples"] == 1
    resume = (tmp_path / "reports/dents/resume.md").read_text(encoding="utf-8")
    assert "- Images de test : 3" in resume
    assert "**fracturee** : seulement 1 exemple dans le test" in resume
    assert "**infection** : aucun exemple" in resume


def test_matrice_de_confusion():
    matrice = evaluate.matrice_confusion(np.array([0, 0, 1]), np.array([0, 1, 1]), 2)
    assert matrice.tolist() == [[1, 1], [0, 1]]


def test_modele_absent_ou_d_un_autre_type(tmp_path):
    splits = faux_splits(tmp_path, "colonne", [("a.png", "normal", "a", "test")])
    with pytest.raises(evaluate.ErreurEvaluation, match="absent"):
        evaluate.evaluer("colonne", splits, tmp_path, tmp_path / "rien.pt", tmp_path, appareil="cpu")
    autre = faux_modele(tmp_path / "os.pt", "os", [0, 0])
    with pytest.raises(evaluate.ErreurEvaluation, match="colonne"):
        evaluate.evaluer("colonne", splits, tmp_path, autre, tmp_path, appareil="cpu")
    assert not (tmp_path / "colonne").exists()  # aucun rapport inventé
