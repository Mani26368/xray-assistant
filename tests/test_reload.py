"""/reload et /versions/{id}/restaurer : qui peut les appeler, ce qu'ils font, et ce qui se passe quand ça échoue.

Faux modèles seulement. Les comptes, les journaux et modules.yaml sont dans un dossier temporaire
(fixture `client` de test_suivi.py) : ni la configuration du dépôt ni les vrais journaux ne sont touchés.
"""
from fastapi.testclient import TestClient

from app import main, versions

from .test_suivi import client, connecter  # noqa: F401  (client est une fixture pytest)

MODULES = ["thorax", "os", "genou", "colonne", "dents"]


def client_sans_exception(client, identifiant):  # noqa: F811
    """Comme `client`, mais une erreur du serveur devient une réponse 500 au lieu d'une exception du test."""
    c = TestClient(main.app, raise_server_exceptions=False)
    connecter(c, identifiant)
    return c


def test_reload_sans_connexion_refuse(client):  # noqa: F811
    assert client.post("/reload").status_code == 401


def test_reload_medecin_refuse(client):  # noqa: F811
    connecter(client, "dr.test")
    r = client.post("/reload")
    assert r.status_code == 403
    assert r.json()["detail"] == "Réservé aux administrateurs."


def test_reload_administrateur_recharge(client):  # noqa: F811
    connecter(client, "admin.test")
    r = client.post("/reload")
    assert r.status_code == 200
    assert r.json() == {"status": "reloaded", "modules": MODULES}


def test_reload_prend_en_compte_le_nouveau_fichier(client):  # noqa: F811
    connecter(client, "admin.test")
    texte = main.CONFIG_PATH.read_text(encoding="utf-8")
    main.CONFIG_PATH.write_text(texte.replace("version: v0-mock\n\nmodules", "version: v1-essai\n\nmodules", 1),
                                encoding="utf-8")
    assert client.get("/modules").json()["router"]["version"] == "v0-mock"  # pas encore rechargé
    assert client.post("/reload").status_code == 200
    assert client.get("/modules").json()["router"]["version"] == "v1-essai"


def test_reload_configuration_cassee_donne_500_et_garde_l_ancien_etat(client):  # noqa: F811
    c = client_sans_exception(client, "admin.test")
    avant = c.get("/modules").json()
    bon = main.CONFIG_PATH.read_text(encoding="utf-8")
    main.CONFIG_PATH.write_text("router: [pas une configuration", encoding="utf-8")
    assert c.post("/reload").status_code == 500
    assert c.get("/modules").json() == avant  # les modèles en service n'ont pas changé
    assert c.post("/predict", files={"file": ("x.png", b"pas une image", "image/png")}).status_code == 400  # l'API répond encore
    main.CONFIG_PATH.write_text(bon, encoding="utf-8")  # la fixture relit ce fichier en fin de test


def test_reload_modele_absent_donne_500_et_garde_l_ancien_etat(client):  # noqa: F811
    c = client_sans_exception(client, "admin.test")
    avant = c.get("/modules").json()
    texte = main.CONFIG_PATH.read_text(encoding="utf-8")
    main.CONFIG_PATH.write_text(texte.replace("backend: mock", "backend: inconnu", 1), encoding="utf-8")
    assert c.post("/reload").status_code == 500
    assert c.get("/modules").json() == avant
    main.CONFIG_PATH.write_text(texte, encoding="utf-8")  # la fixture relit ce fichier en fin de test


def test_restaurer_succes(client):  # noqa: F811
    connecter(client, "admin.test")
    texte_v0 = main.CONFIG_PATH.read_text(encoding="utf-8")
    assert client.post("/reload").status_code == 200  # la version de départ entre dans l'historique
    main.CONFIG_PATH.write_text(texte_v0.replace("version: v0-mock\n\nmodules", "version: v1-essai\n\nmodules", 1),
                                encoding="utf-8")
    assert client.post("/reload").status_code == 200
    assert client.get("/modules").json()["router"]["version"] == "v1-essai"

    ancienne = client.get("/versions").json()["historique"][-1]["id"]
    r = client.post(f"/versions/{ancienne}/restaurer")
    assert r.status_code == 200
    assert r.json()["status"] == "restored" and r.json()["versions"]["router"] == "v0-mock"
    assert client.get("/modules").json()["router"]["version"] == "v0-mock"
    assert main.CONFIG_PATH.read_text(encoding="utf-8") == texte_v0


def test_restaurer_echec_donne_409_et_garde_l_etat(client):  # noqa: F811
    connecter(client, "admin.test")
    avant = client.get("/modules").json()
    texte = main.CONFIG_PATH.read_text(encoding="utf-8")
    entree = versions.noter("router: [pas une configuration", {"router": "casse", "modules": {}}, "rechargement")
    r = client.post(f"/versions/{entree['id']}/restaurer")
    assert r.status_code == 409
    assert "configuration actuelle est gardée" in r.json()["detail"]
    assert main.CONFIG_PATH.read_text(encoding="utf-8") == texte
    assert client.get("/modules").json() == avant


def test_restaurer_medecin_refuse(client):  # noqa: F811
    connecter(client, "dr.test")
    assert client.post("/versions/abcd/restaurer").status_code == 403
