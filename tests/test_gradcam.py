"""Tests du Grad-CAM et de TorchModule, avec de faux modèles et de fausses images."""
import base64
import io

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")  # le job léger de la CI n'a pas PyTorch

import torch  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.gradcam import grad_cam  # noqa: E402
from app.modele import construire_modele  # noqa: E402
from app.predictors import build_module  # noqa: E402
from app.pretraitement import mettre_au_carre, zone_utile  # noqa: E402

CLASSES_DENTS = ["carie", "incluse", "infection", "fracturee", "couronne_racine_detruite"]


def faux_modele(chemin, type_radio, classes, seuils=None, biais=None):
    """Modèle aux poids tirés au hasard (graine fixe). `biais` force les réponses."""
    torch.manual_seed(0)
    modele = construire_modele(len(classes))
    if biais is not None:
        with torch.no_grad():
            modele.fc.weight.mul_(0.001)
            modele.fc.bias.copy_(torch.tensor(biais, dtype=torch.float32))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"type": type_radio, "classes": classes, "epoque": 3, "seuils": seuils,
                "modele": modele.state_dict()}, chemin)
    return chemin


def charger(tmp_path, type_radio, classes, **options):
    chemin = faux_modele(tmp_path / type_radio / "model.pt", type_radio, classes, **options)
    return build_module(type_radio, {"backend": "torch", "path": str(chemin)})


def fausse_radio(mode="L", taille=(300, 150)):
    valeurs = np.random.default_rng(1).integers(0, 255, (taille[1], taille[0]))
    if mode == "I;16":
        return Image.fromarray((valeurs * 200).astype(np.uint16))
    return Image.fromarray(valeurs.astype(np.uint8)).convert(mode)


def test_carte_de_la_taille_de_l_entree_entre_0_et_1():
    torch.manual_seed(0)
    modele = construire_modele(3).eval()
    carte = grad_cam(modele, torch.randn(1, 3, 224, 224), 1)
    assert carte.shape == (224, 224)
    assert carte.min() >= 0 and carte.max() == pytest.approx(1)
    assert not modele.layer4._forward_hooks  # le crochet est retiré


@pytest.mark.parametrize("mode", ["L", "RGB", "RGBA", "I;16"])
def test_une_reponse_sur_tous_les_formats_d_image(tmp_path, mode):
    module = charger(tmp_path, "colonne", ["normal", "spondylolisthesis", "scoliose"], biais=[0, 0, 4])
    reponse, confiance, carte, infos = module.analyse(fausse_radio(mode))

    assert reponse == infos["heatmap_label"] == "scoliose" and 0.9 < confiance <= 1
    assert carte.shape == (112, 224)  # radio deux fois plus large que haute, bandes noires retirées
    assert carte.min() >= 0 and carte.max() <= 1
    assert module.version.startswith("colonne-epoque3-")


@pytest.mark.parametrize("biais, attendu, carte_de, confiance", [
    ([2, 3, -5, -5, -5], "carie + incluse", "incluse", 0.95),
    ([-5, -3, -5, -5, -5], "saine", "incluse", 0.95),
    # Le plus fort score (infection) reste sous son seuil : la carte suit les problèmes détectés.
    ([0, -5, 1, -5, -5], "carie", "carie", 0.5),
])
def test_dents(tmp_path, biais, attendu, carte_de, confiance):
    module = charger(tmp_path, "dents", CLASSES_DENTS, seuils=[0.5, 0.5, 0.9, 0.5, 0.5], biais=biais)
    reponse, obtenue, carte, infos = module.analyse(fausse_radio())
    assert (reponse, infos["heatmap_label"]) == (attendu, carte_de)
    assert obtenue == pytest.approx(confiance, abs=0.02)
    assert len(module.predict(fausse_radio())) == 3  # contrat de Module inchangé


@pytest.mark.parametrize("taille", [(300, 150), (101, 357), (224, 224), (1000, 3)])
def test_zone_utile_correspond_aux_bandes_noires(taille):
    carre = np.asarray(mettre_au_carre(Image.new("L", taille, 255)))
    lignes, colonnes = np.nonzero(carre)
    assert zone_utile(taille) == (colonnes.min(), lignes.min(), colonnes.max() + 1, lignes.max() + 1)


def test_fichier_absent_ou_d_un_autre_type(tmp_path):
    with pytest.raises(FileNotFoundError, match="os"):
        build_module("os", {"backend": "torch", "path": str(tmp_path / "rien.pt")})
    chemin = faux_modele(tmp_path / "model.pt", "os", ["pas_de_fracture", "fracture"])
    with pytest.raises(ValueError, match="thorax"):
        build_module("thorax", {"backend": "torch", "path": str(chemin)})


def test_api_avec_un_vrai_module(tmp_path, monkeypatch):
    module = charger(tmp_path, "dents", CLASSES_DENTS, seuils=[0.5] * 5, biais=[2, 3, -5, -5, -5])

    class Routeur:
        def predict(self, image):
            return "dents", 0.99

    monkeypatch.setattr(main, "router", Routeur())
    monkeypatch.setitem(main.modules, "dents", module)
    monkeypatch.setattr(main, "LOG_PATH", tmp_path / "journal.jsonl")
    client = TestClient(main.app)
    tampon = io.BytesIO()
    fausse_radio().save(tampon, format="PNG")

    res = client.post("/predict", files={"file": ("x.png", tampon.getvalue(), "image/png")}).json()

    assert res["label"] == "carie + incluse" and res["heatmap_label"] == "incluse"
    assert res["model_version"].startswith("dents-epoque3-")
    carte = Image.open(io.BytesIO(base64.b64decode(res["heatmap_png_base64"])))
    assert carte.size == (384, 192)  # mêmes proportions que la radio
    assert client.get("/modules").json()["modules"]["dents"]["labels"] == CLASSES_DENTS
