"""Tests du vrai routeur (app/torch_router.py).

Ignorés automatiquement si PyTorch ou models/router.pt manquent, par exemple dans la CI :
le modèle n'est pas dans Git.
"""
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

torch = pytest.importorskip("torch")

from app.predictors import build_router  # noqa: E402
from app.torch_router import TorchRouter  # noqa: E402

CHEMIN = Path("models/router.pt")
TYPES = ["thorax", "os", "genou", "colonne", "dents"]

pytestmark = pytest.mark.skipif(not CHEMIN.is_file(), reason="models/router.pt absent")


@pytest.fixture(scope="module")
def routeur():
    return TorchRouter(CHEMIN, TYPES)


def image_au_hasard(graine=0, taille=(500, 300)):
    rng = np.random.default_rng(graine)
    return Image.fromarray(rng.integers(0, 256, (taille[1], taille[0], 3), dtype=np.uint8))


def test_respecte_le_contrat(routeur):
    type_radio, confiance = routeur.predict(image_au_hasard())
    assert type_radio in TYPES
    assert isinstance(confiance, float)
    assert 0.0 <= confiance <= 1.0


def test_pretraitement_comme_a_l_entrainement(routeur):
    x = routeur.preparer(image_au_hasard())
    assert x.shape == (1, 3, 224, 224)
    # les 3 canaux contiennent le même gris, une fois la normalisation retirée
    gris = x[0] * routeur.ecart_type + routeur.moyenne
    assert torch.allclose(gris[0], gris[1], atol=1e-5)
    assert torch.allclose(gris[0], gris[2], atol=1e-5)


def test_meme_image_meme_reponse(routeur):
    image = image_au_hasard(graine=1)
    assert routeur.predict(image) == routeur.predict(image)


def test_accepte_une_radio_16_bits(routeur):
    valeurs = np.linspace(0, 65535, 256 * 256).reshape(256, 256).astype(np.uint16)
    type_radio, confiance = routeur.predict(Image.fromarray(valeurs))
    assert type_radio in TYPES
    assert 0.0 <= confiance <= 1.0


def test_refuse_des_types_absents_de_modules_yaml():
    with pytest.raises(ValueError):
        TorchRouter(CHEMIN, ["thorax"])


def test_fichier_absent():
    with pytest.raises(FileNotFoundError):
        TorchRouter("models/nexiste_pas.pt", TYPES)


def test_build_router_branche_le_backend_torch():
    routeur = build_router({"backend": "torch", "path": str(CHEMIN)}, TYPES)
    assert isinstance(routeur, TorchRouter)
