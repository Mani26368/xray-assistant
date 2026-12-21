"""La configuration des vrais modèles doit suivre modules.yaml. Sans PyTorch."""
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app import main

RACINE = Path(__file__).resolve().parents[1]


def lire(nom):
    return yaml.safe_load((RACINE / nom).read_text(encoding="utf-8"))


def test_config_torch_suit_la_config_mock():
    mock, vrai = lire("modules.yaml"), lire("modules.torch.yaml")
    assert vrai["router"]["backend"] == "torch"
    assert vrai["router"]["threshold"] == mock["router"]["threshold"]
    assert vrai["modules"].keys() == mock["modules"].keys()
    for nom, module in vrai["modules"].items():
        assert module["backend"] == "torch"
        assert module["path"] == f"models/{nom}/model.pt"
        assert module["threshold"] == mock["modules"][nom]["threshold"]


def test_modules_donne_la_version_lue_par_le_routeur(monkeypatch):
    class Routeur:
        version = "routeur-abcd1234"

    monkeypatch.setattr(main, "router", Routeur())
    res = TestClient(main.app).get("/modules").json()
    assert res["router"]["version"] == "routeur-abcd1234"
