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
        "RAD-0001": {"nom": "Dr Test", "role": "medecin", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
        "ADM-0001": {"nom": "Admin", "role": "administrateur", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True},
    })
    yield TestClient(main.app)
    main.cfg, main.router, main.modules = main.load_state()  # remet la configuration du dépôt


def connecter(client, identifiant="RAD-0001"):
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
    assert r.status_code == 200 and r.json()["utilisateur"] == "RAD-0001" and r.json()["label_predit"] == res["label"]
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
    connecter(client, "ADM-0001")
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
    connecter(client, "ADM-0001")
    assert client.post("/versions/abcd/restaurer").status_code == 404


def test_retour_impossible_garde_la_configuration(client):
    connecter(client, "ADM-0001")
    texte = main.CONFIG_PATH.read_text(encoding="utf-8")
    entree = versions.noter("router: [pas une configuration", {"router": "casse", "modules": {}}, "rechargement")
    assert client.post(f"/versions/{entree['id']}/restaurer").status_code == 409
    assert main.CONFIG_PATH.read_text(encoding="utf-8") == texte


# ---------- comptes ----------

def test_comptes_geres_par_l_administrateur(client):
    connecter(client)
    assert client.get("/auth/comptes").status_code == 403
    connecter(client, "ADM-0001")
    comptes = client.get("/auth/comptes").json()
    assert {c["identifiant"] for c in comptes} == {"RAD-0001", "ADM-0001"}
    assert all("mot_de_passe" not in c for c in comptes)

    r = client.post("/auth/comptes", json={"nom": "Dr Nouveau", "role": "medecin", "mot_de_passe": "nouveau-mot-2026"})
    assert r.status_code == 201 and r.json()["identifiant"] == "RAD-0002"   # matricule donné selon le rôle
    r = client.post("/auth/comptes", json={"nom": "Admin 2", "role": "administrateur", "mot_de_passe": "nouveau-mot-2026"})
    assert r.status_code == 201 and r.json()["identifiant"] == "ADM-0002"
    assert client.post("/auth/comptes", json={"nom": "X", "mot_de_passe": "court"}).status_code == 400
    assert client.post("/auth/comptes", json={"nom": " ", "mot_de_passe": "nouveau-mot-2026"}).status_code == 400
    assert "nouveau-mot-2026" not in auth.COMPTES_PATH.read_text(encoding="utf-8")

    assert client.post("/auth/comptes/ADM-0001/desactiver").status_code == 400  # pas soi-même
    assert client.post("/auth/comptes/rad-0002/desactiver").status_code == 200  # minuscules acceptées
    assert auth.lire_comptes()["RAD-0002"]["actif"] is False
    assert client.post("/auth/comptes/RAD-0002/activer").status_code == 200
    assert client.post("/auth/comptes/RAD-0002/mot-de-passe", json={"mot_de_passe": "autre-mot-2026"}).status_code == 200
    assert auth.mot_de_passe_valide("autre-mot-2026", auth.lire_comptes()["RAD-0002"]["mot_de_passe"])
    # on se connecte avec le matricule, en minuscules ou majuscules
    assert client.post("/auth/connexion", json={"identifiant": "rad-0002", "mot_de_passe": "autre-mot-2026"}).status_code == 200


def test_desactiver_ferme_les_sessions(client):
    medecin = TestClient(main.app)
    connecter(medecin)
    assert medecin.get("/modules").status_code == 200
    connecter(client, "ADM-0001")
    client.post("/auth/comptes/RAD-0001/desactiver")
    assert medecin.get("/modules").status_code == 401


# ---------- confidentialité : chacun ses analyses, pas de texte libre, documentation protégée ----------

def ajouter_medecin(identifiant):
    comptes = auth.lire_comptes()
    comptes[identifiant] = {"nom": identifiant, "role": "medecin", "mot_de_passe": auth.hacher(MOT_DE_PASSE), "actif": True}
    auth.ecrire_comptes(comptes)


def test_journal_et_avis_limites_au_medecin(client):
    ajouter_medecin("RAD-0002")
    connecter(client)
    res = analyser(client)
    assert client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": True}).status_code == 200
    client.post("/auth/deconnexion")

    connecter(client, "RAD-0002")
    lignes = [json.loads(x) for x in client.get("/journal").text.splitlines()]
    assert all(ligne["utilisateur"] == "RAD-0002" for ligne in lignes)
    assert client.get("/retours").json() == []
    # pas d'avis sur l'analyse d'un autre médecin
    assert client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": True}).status_code == 403
    client.post("/auth/deconnexion")

    connecter(client, "ADM-0001")
    lignes = [json.loads(x) for x in client.get("/journal").text.splitlines()]
    assert any(ligne["prediction_id"] == res["prediction_id"] for ligne in lignes)
    assert len(client.get("/retours").json()) == 1


def test_pas_de_commentaire_libre(client):
    connecter(client)
    res = analyser(client)
    r = client.post("/retours", json={"prediction_id": res["prediction_id"], "accord": True, "commentaire": "Patient X"})
    assert r.status_code == 200 and "commentaire" not in r.json()
    assert "Patient X" not in retours.RETOURS_PATH.read_text(encoding="utf-8")


def test_documentation_et_journal_demandent_une_session(client):
    for chemin in ["/docs", "/openapi.json", "/journal", "/redoc"]:
        assert client.get(chemin).status_code in (401, 404), chemin
    connecter(client)
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200


def test_retour_impossible_meme_pour_l_ancienne_configuration(client, monkeypatch):
    connecter(client, "ADM-0001")
    entree = versions.noter(main.CONFIG_PATH.read_text(encoding="utf-8"), main.versions_en_service(), "rechargement")
    modules_avant, chargement_normal = main.modules, main.load_state
    def chargement_casse():
        raise FileNotFoundError("model.pt introuvable")
    monkeypatch.setattr(main, "load_state", chargement_casse)
    r = client.post(f"/versions/{entree['id']}/restaurer")
    assert r.status_code == 500 and "en mémoire" in r.json()["detail"]
    assert main.modules is modules_avant  # les modèles en service ne sont pas remplacés
    monkeypatch.setattr(main, "load_state", chargement_normal)
