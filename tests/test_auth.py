"""La connexion protège l'API : sans session, pas d'analyse ni de journal ; mots de passe jamais en clair."""
import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import auth, main

MOT_DE_PASSE = "radio-test-2026"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "AUTH_REQUISE", True)
    monkeypatch.setattr(auth, "COMPTES_PATH", tmp_path / "comptes.json")
    monkeypatch.setattr(auth, "_sessions", {})
    monkeypatch.setattr(auth, "_echecs", {})
    auth.ecrire_comptes({
        "dr.test": {"nom": "Dr Test", "role": "medecin", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
        "admin.test": {"nom": "Admin", "role": "administrateur", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
    })
    return TestClient(main.app)


def connecter(client, identifiant="dr.test", mot_de_passe=MOT_DE_PASSE):
    return client.post("/auth/connexion", json={"identifiant": identifiant, "mot_de_passe": mot_de_passe})


def image_png():
    tampon = io.BytesIO()
    Image.effect_noise((64, 64), 40).save(tampon, format="PNG")
    return {"file": ("x.png", tampon.getvalue(), "image/png")}


def test_sans_connexion_tout_est_refuse(client):
    assert client.get("/health").status_code == 200  # reste public, pour Docker
    assert client.get("/modules").status_code == 401
    assert client.post("/predict", files=image_png()).status_code == 401
    assert client.post("/reload").status_code == 401
    assert client.get("/auth/verifier").status_code == 401


def test_connexion_puis_analyse(client):
    r = connecter(client)
    assert r.status_code == 200 and r.json() == {"identifiant": "dr.test", "nom": "Dr Test", "role": "medecin"}
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/auth/verifier").status_code == 204
    assert client.get("/modules").status_code == 200
    assert client.post("/predict", files=image_png()).status_code == 200


def test_le_journal_note_qui_a_analyse(client, tmp_path, monkeypatch):
    journal = tmp_path / "predictions.jsonl"
    monkeypatch.setattr(main, "LOG_PATH", journal)
    connecter(client)
    client.post("/predict", files=image_png())
    assert json.loads(journal.read_text(encoding="utf-8").splitlines()[-1])["utilisateur"] == "dr.test"


def test_mauvais_mot_de_passe_et_compte_inconnu(client):
    for identifiant in ["dr.test", "personne"]:
        r = connecter(client, identifiant, "faux-mot-de-passe")
        assert r.status_code == 401 and r.json()["detail"] == "Identifiant ou mot de passe incorrect."
    assert client.get("/modules").status_code == 401


def test_blocage_apres_cinq_echecs(client):
    for _ in range(auth.MAX_ECHECS):
        assert connecter(client, mot_de_passe="faux-mot-de-passe").status_code == 401
    assert connecter(client).status_code == 429  # même le bon mot de passe est bloqué


def test_deconnexion(client):
    connecter(client)
    assert client.post("/auth/deconnexion").status_code == 200
    assert client.get("/modules").status_code == 401


def test_compte_desactive_perd_l_acces(client):
    connecter(client)
    comptes = auth.lire_comptes()
    comptes["dr.test"]["actif"] = False
    auth.ecrire_comptes(comptes)
    assert client.get("/modules").status_code == 401
    assert connecter(client).status_code == 401


def test_reload_reserve_aux_administrateurs(client):
    connecter(client)
    assert client.post("/reload").status_code == 403
    connecter(client, "admin.test")
    assert client.post("/reload").status_code == 200


def test_mot_de_passe_jamais_en_clair(client):
    contenu = auth.COMPTES_PATH.read_text(encoding="utf-8")
    assert MOT_DE_PASSE not in contenu and "scrypt$" in contenu
    assert auth.mot_de_passe_valide(MOT_DE_PASSE, auth.lire_comptes()["dr.test"]["mot_de_passe"])
    assert not auth.mot_de_passe_valide("autre", auth.lire_comptes()["dr.test"]["mot_de_passe"])


def test_ligne_de_commande(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(auth, "COMPTES_PATH", tmp_path / "comptes.json")
    monkeypatch.setattr(auth.getpass, "getpass", lambda invite="": MOT_DE_PASSE)
    assert auth.main(["ajouter", "Dr.Nouveau", "--nom", "Dr Nouveau"]) == 0
    assert auth.main(["ajouter", "dr.nouveau", "--nom", "Doublon"]) == 1
    assert auth.main(["ajouter", "x", "--nom", "Trop court"]) == 1
    assert auth.lire_comptes()["dr.nouveau"]["role"] == "medecin"
    assert auth.main(["desactiver", "dr.nouveau"]) == 0
    assert auth.lire_comptes()["dr.nouveau"]["actif"] is False


def test_image_uniforme_refusee_et_notee_au_nom_du_medecin(client, tmp_path, monkeypatch):
    journal = tmp_path / "predictions.jsonl"
    monkeypatch.setattr(main, "LOG_PATH", journal)
    tampon = io.BytesIO()
    Image.new("L", (64, 64), 0).save(tampon, format="PNG")
    fichier = {"file": ("x.png", tampon.getvalue(), "image/png")}
    assert client.post("/predict", files=fichier).status_code == 401  # pas de connexion : rien n'est noté
    assert not journal.exists()
    connecter(client)
    assert client.post("/predict", files=fichier).status_code == 400
    ligne = json.loads(journal.read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["status"] == "uniform_image" and ligne["utilisateur"] == "dr.test"
