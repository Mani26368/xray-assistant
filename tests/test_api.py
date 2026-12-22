import io
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import main

client = TestClient(main.app)


def make_png(seed=128):
    """Une image avec du contraste (bruit tiré avec la graine) : une image unie est refusée."""
    pixels = np.random.default_rng(seed).integers(0, 256, (128, 128), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(pixels).save(buf, format="PNG")
    return buf.getvalue()


def png(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_modules_listed():
    body = client.get("/modules").json()
    assert {"thorax", "os", "genou", "colonne", "dents"} <= set(body["modules"])


def test_predict_contract(monkeypatch):
    class R:
        def predict(self, image):
            return "os", 0.9

    monkeypatch.setattr(main, "router", R())
    res = client.post("/predict", files={"file": ("x.png", make_png(), "image/png")}).json()
    assert res["status"] == "ok"
    for key in ["radio_type", "label", "confidence", "uncertain", "heatmap_png_base64", "model_version"]:
        assert key in res
    assert res["radio_type"] == "os"


def test_unknown_type_is_refused(monkeypatch):
    class R:
        def predict(self, image):
            return "os", 0.2

    monkeypatch.setattr(main, "router", R())
    res = client.post("/predict", files={"file": ("x.png", make_png(), "image/png")}).json()
    assert res["status"] == "unknown_type"
    assert "label" not in res


def test_bad_file_is_rejected():
    r = client.post("/predict", files={"file": ("x.txt", b"pas une image", "text/plain")})
    assert r.status_code == 400


def test_same_image_same_answer():
    f = {"file": ("x.png", make_png(77), "image/png")}
    a = client.post("/predict", files=f).json()
    b = client.post("/predict", files={"file": ("x.png", make_png(77), "image/png")}).json()
    assert a.get("label") == b.get("label") and a.get("radio_type") == b.get("radio_type")


def test_journal_avec_version_du_routeur_et_sans_nom_de_fichier(tmp_path, monkeypatch):
    class Routeur:
        version = "routeur-abcd1234"

        def __init__(self, confiance):
            self.confiance = confiance

        def predict(self, image):
            return "os", self.confiance

    journal = tmp_path / "journal.jsonl"
    monkeypatch.setattr(main, "LOG_PATH", journal)
    for confiance in [0.99, 0.10]:  # une réponse, puis un refus
        monkeypatch.setattr(main, "router", Routeur(confiance))
        client.post("/predict", files={"file": ("Nom_Du_Patient.png", make_png(5), "image/png")})

    texte = journal.read_text(encoding="utf-8")
    lignes = [json.loads(ligne) for ligne in texte.splitlines()]
    assert [ligne["status"] for ligne in lignes] == ["ok", "unknown_type"]
    assert all(ligne["router_version"] == "routeur-abcd1234" for ligne in lignes)
    assert "Nom_Du_Patient" not in texte
    assert len(lignes[0]["image_hash"]) == 12 and lignes[0]["image_hash"] == lignes[1]["image_hash"]


def contraste(ecart):
    """Image 64 x 64 faite de deux gris, de part et d'autre de 128 : écart-type = ecart."""
    pixels = np.full((64, 64), 128 - ecart, dtype=np.uint8)
    pixels[:, 32:] = 128 + ecart
    return Image.fromarray(pixels)


@pytest.mark.parametrize("image", [
    Image.new("L", (200, 100), 0),                                   # toute noire
    Image.new("L", (200, 100), 255),                                 # toute blanche
    Image.new("RGB", (200, 100), (128, 128, 128)),                   # grise unie, en couleur
    Image.fromarray(np.full((50, 50), 40000, dtype=np.uint16)),      # 16 bits uniforme
    contraste(1),                                                    # presque unie (écart-type 1)
])
def test_image_uniforme_refusee_sans_appeler_le_routeur(tmp_path, monkeypatch, image):
    class Routeur:
        version = "routeur-abcd1234"

        def predict(self, image):
            raise AssertionError("le routeur ne doit pas être appelé")

    journal = tmp_path / "journal.jsonl"
    monkeypatch.setattr(main, "router", Routeur())
    monkeypatch.setattr(main, "LOG_PATH", journal)

    r = client.post("/predict", files={"file": ("Nom_Du_Patient.png", png(image), "image/png")})

    assert r.status_code == 400 and r.json()["detail"].startswith("Image uniforme ou vide")
    ligne = json.loads(journal.read_text(encoding="utf-8"))
    assert ligne["status"] == "uniform_image" and ligne["router_version"] == "routeur-abcd1234"
    assert "Nom_Du_Patient" not in journal.read_text(encoding="utf-8")


@pytest.mark.parametrize("ecart", [3, 10, 60])
def test_image_peu_contrastee_mais_pas_unie_acceptee(ecart):
    assert not main.est_uniforme(contraste(ecart))


def test_le_seuil_est_sur_l_ecart_type():
    assert main.est_uniforme(contraste(1)) and main.est_uniforme(contraste(1.9))
    assert not main.est_uniforme(contraste(2.1))


# ---- cas limites du refus des images uniformes (images factices)

def en_16_bits(valeurs):
    return Image.fromarray(np.asarray(valeurs, dtype=np.uint16))


def texte_sur_fond_uni():
    image = Image.new("L", (300, 150), 255)
    ImageDraw.Draw(image).text((20, 60), "RADIO", fill=0)
    return image


def jpeg(image, qualite):
    tampon = io.BytesIO()
    image.save(tampon, format="JPEG", quality=qualite)
    tampon.seek(0)
    return Image.open(tampon)


def bruit(forme, mode="L", graine=0):
    pixels = np.random.default_rng(graine).integers(0, 256, forme, dtype=np.uint8)
    return Image.fromarray(pixels).convert(mode)


def test_fond_uni_16_bits_un_peu_bruite_n_est_pas_etire():
    # Valeurs 40000 ou 40001 : étiré de 0 à 255, ce serait du bruit pur ; mesuré tel quel, c'est un fond uni.
    fond = 40000 + np.random.default_rng(0).integers(0, 2, (80, 80))
    assert main.est_uniforme(en_16_bits(fond))
    assert main.est_uniforme(en_16_bits(np.zeros((80, 80))))  # tout à zéro : pas de division par zéro


def test_radio_16_bits_sur_12_bits_acceptee():
    valeurs = np.random.default_rng(1).integers(0, 4096, (80, 80))  # un contraste normal, sur 12 bits
    assert not main.est_uniforme(en_16_bits(valeurs))
    assert not main.est_uniforme(en_16_bits(valeurs * 16))      # le même, sur 16 bits


@pytest.mark.parametrize("image, uniforme", [
    (Image.new("RGBA", (100, 100), (0, 0, 0, 0)), True),         # transparente
    (Image.new("RGBA", (100, 100), (200, 200, 200, 255)), True),  # grise unie, opaque
    (bruit((100, 100, 4), "RGBA"), False),
    (Image.new("L", (1, 1), 77), True),                          # un seul pixel
    (Image.new("L", (3, 3), 0), True),
    (bruit((4, 4)), False),                                      # très petite mais avec du contraste
    (jpeg(Image.new("L", (200, 200), 128), 1), True),            # fond uni, JPEG très compressé
    (jpeg(bruit((200, 200)), 1), False),                         # texturée, JPEG très compressé
    (texte_sur_fond_uni(), False),                               # le routeur décidera
])
def test_cas_limites_du_refus(image, uniforme):
    assert main.est_uniforme(image) is uniforme


def test_api_ne_plante_pas_sur_les_cas_limites(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "LOG_PATH", tmp_path / "journal.jsonl")
    fond = en_16_bits(40000 + np.random.default_rng(0).integers(0, 2, (80, 80)))
    r = client.post("/predict", files={"file": ("a.png", png(fond), "image/png")})
    assert r.status_code == 400
    r = client.post("/predict", files={"file": ("b.png", png(Image.new("L", (1, 1), 5)), "image/png")})
    assert r.status_code == 400
