import io

from fastapi.testclient import TestClient
from PIL import Image

from app import main

client = TestClient(main.app)


def make_png(color=128):
    buf = io.BytesIO()
    Image.new("L", (128, 128), color).save(buf, format="PNG")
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
