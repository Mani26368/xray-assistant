"""Avis des médecins, historique des versions avec retour arrière, comptes gérés par un administrateur."""
import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import auth, main, retours, versions

MOT_DE_PASSE = "radio-test-2026"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "AUTH_REQUISE", True)
    monkeypatch.setattr(auth, "COMPTES_PATH", tmp_path / "comptes.json")
    monkeypatch.setattr(auth, "_sessions", {})
    monkeypatch.setattr(auth, "_echecs", {})
    monkeypatch.setattr(main, "LOG_PATH", tmp_path / "predictions.jsonl")
    monkeypatch.setattr(retours, "RETOURS_PATH", tmp_path / "retours.jsonl")
    monkeypatch.setattr(versions, "VERSIONS_PATH", tmp_path / "versions.jsonl")
    config = tmp_path / "modules.yaml"
    config.write_text(main.CONFIG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(main, "CONFIG_PATH", config)
    auth.ecrire_comptes({
        "dr.test": {"nom": "Dr Test", "role": "medecin", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
        "admin.test": {"nom": "Admin", "role": "administrateur", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
    })
    yield TestClient(main.app)
    main.cfg, main.router, main.modules = main.load_state()  # remet la configuration du dépôt


def connecter(client, identifiant="dr.test"):
    assert client.post("/auth/connexion", json={"identifiant": identifiant, "mot_de_passe": MOT_DE_PASSE}).status_code == 200


def analyser(client):
    """Analyse des images jusqu'à obtenir une vraie prédiction (le faux routeur refuse parfois)."""
    for graine in range(40):
        tampon = io.BytesIO()
        Image.effect_noise((64, 64), 20 + graine).save(tampon, format="PNG")
        r = client.post("/predict", files={"file": ("x.png", tampon.getvalue(), "image/png")})
        if r.json().get("status") == "ok":
            return r.json()
    raise AssertionError("aucune prédiction obtenue")


# ---------- probabilités ----------

def test_la_reponse_donne_un_identifiant_et_les_probabilites(client):
    connecter(client)
    res = analyser(client)
    assert len(res["prediction_id"]) == 12
    probas = res["probabilities"]
    assert max(probas, key=probas.get) == res["label"]
    assert sum(probas.values()) == pytest.approx(1, abs=0.01)
    ligne = json.loads(main.LOG_PATH.read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["prediction_id"] == res["prediction_id"]


# ---------- avis des médecins ----------

def test_avis_d_accord_puis_correction(client):
    connecter(client)
    res = analyser(client)
    r = client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": True})
    assert r.status_code == 200 and r.json()["utilisateur"] == "dr.test" and r.json()["label_predit"] == res["label"]
    autre = next(c for c in res["probabilities"] if c != res["label"])
    r = client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": False, "correction": autre})
    assert r.status_code == 200 and r.json()["correction"] == autre
    avis = client.get("/retours").json()
    assert len(avis) == 1 and avis[0]["accord"] is False  # le dernier avis compte


def test_avis_refuses(client):
    assert client.post("/retours", json={"prediction_id": "abcdef", "accord": True}).status_code == 401
    connecter(client)
    assert client.post("/retours", json={"prediction_id": "inconnu123", "accord": True}).status_code == 404
    res = analyser(client)
    r = client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": False, "correction": "girafe"})
    assert r.status_code == 400
    r = client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": False})
    assert r.status_code == 400


# ---------- versions et retour arrière ----------

def test_historique_et_retour_arriere(client):
    connecter(client, "admin.test")
    texte_v0 = main.CONFIG_PATH.read_text(encoding="utf-8")
    client.post("/reload")
    main.CONFIG_PATH.write_text(texte_v0.replace("version: v0-mock\n\nmodules", "version: v1-essai\n\nmodules", 1), encoding="utf-8")
    assert client.post("/reload").status_code == 200
    donnees = client.get("/versions").json()
    assert donnees["en_service"]["router"] == "v1-essai"
    assert [e["versions"]["router"] for e in donnees["historique"]] == ["v1-essai", "v0-mock"]
    assert "config" not in donnees["historique"][0]

    ancienne = donnees["historique"][1]["id"]
    r = client.post(f"/versions/{ancienne}/restaurer")
    assert r.status_code == 200 and r.json()["versions"]["router"] == "v0-mock"
    assert main.CONFIG_PATH.read_text(encoding="utf-8") == texte_v0  # commentaires compris
    assert client.get("/versions").json()["historique"][0]["action"] == "retour"


def test_retour_reserve_aux_administrateurs_et_version_inconnue(client):
    connecter(client)
    assert client.post("/versions/abcd/restaurer").status_code == 403
    assert client.get("/versions").status_code == 200
    connecter(client, "admin.test")
    assert client.post("/versions/abcd/restaurer").status_code == 404


def test_retour_impossible_garde_la_configuration(client):
    connecter(client, "admin.test")
    texte = main.CONFIG_PATH.read_text(encoding="utf-8")
    entree = versions.noter("router: [pas une configuration", {"router": "casse", "modules": {}}, "rechargement")
    assert client.post(f"/versions/{entree['id']}/restaurer").status_code == 409
    assert main.CONFIG_PATH.read_text(encoding="utf-8") == texte


# ---------- comptes ----------

def test_comptes_geres_par_l_administrateur(client):
    connecter(client)
    assert client.get("/auth/comptes").status_code == 403
    connecter(client, "admin.test")
    comptes = client.get("/auth/comptes").json()
    assert {c["identifiant"] for c in comptes} == {"dr.test", "admin.test"}
    assert all("mot_de_passe" not in c for c in comptes)

    r = client.post("/auth/comptes", json={"identifiant": "Dr.Nouveau", "nom": "Dr Nouveau", "role": "medecin", "mot_de_passe": "nouveau-mot-2026"})
    assert r.status_code == 201 and r.json()["identifiant"] == "dr.nouveau"
    assert client.post("/auth/comptes", json={"identifiant": "dr.nouveau", "nom": "X", "mot_de_passe": "nouveau-mot-2026"}).status_code == 409
    assert client.post("/auth/comptes", json={"identifiant": "dr.court", "nom": "X", "mot_de_passe": "court"}).status_code == 400
    assert "nouveau-mot-2026" not in auth.COMPTES_PATH.read_text(encoding="utf-8")

    assert client.post("/auth/comptes/admin.test/desactiver").status_code == 400  # pas soi-même
    assert client.post("/auth/comptes/dr.nouveau/desactiver").status_code == 200
    assert auth.lire_comptes()["dr.nouveau"]["actif"] is False
    assert client.post("/auth/comptes/dr.nouveau/activer").status_code == 200
    assert client.post("/auth/comptes/dr.nouveau/mot-de-passe", json={"mot_de_passe": "autre-mot-2026"}).status_code == 200
    assert auth.mot_de_passe_valide("autre-mot-2026", auth.lire_comptes()["dr.nouveau"]["mot_de_passe"])


def test_desactiver_ferme_les_sessions(client):
    medecin = TestClient(main.app)
    connecter(medecin)
    assert medecin.get("/modules").status_code == 200
    connecter(client, "admin.test")
    client.post("/auth/comptes/dr.test/desactiver")
    assert medecin.get("/modules").status_code == 401
