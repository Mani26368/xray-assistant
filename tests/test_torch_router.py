"""Tests du vrai routeur (app/torch_router.py), version 1 et version 2.

Chaque test tourne sur chaque routeur présent dans models/ (router.pt, router_v2.pt).
Ignorés automatiquement si PyTorch ou les modèles manquent, par exemple dans la CI :
les modèles ne sont pas dans Git.
"""
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

torch = pytest.importorskip("torch")

from app.predictors import build_router  # noqa: E402
from app.torch_router import CLASSE_AUTRE, TorchRouter  # noqa: E402

CHEMINS = [p for p in (Path("models/router.pt"), Path("models/router_v2.pt")) if p.is_file()]
TYPES = ["thorax", "os", "genou", "colonne", "dents"]

pytestmark = pytest.mark.skipif(not CHEMINS, reason="aucun routeur dans models/")


@pytest.fixture(scope="module", params=CHEMINS, ids=lambda chemin: chemin.name)
def routeur(request):
    return TorchRouter(request.param, TYPES)


def image_au_hasard(graine=0, taille=(500, 300)):
    rng = np.random.default_rng(graine)
    return Image.fromarray(rng.integers(0, 256, (taille[1], taille[0], 3), dtype=np.uint8))


def test_respecte_le_contrat(routeur):
    type_radio, confiance = routeur.predict(image_au_hasard())
    assert type_radio in TYPES
    assert isinstance(confiance, float)
    assert 0.0 <= confiance <= 1.0


def test_ne_renvoie_jamais_autre(routeur):
    for graine in range(5):
        type_radio, _ = routeur.predict(image_au_hasard(graine))
        assert type_radio != CLASSE_AUTRE


def test_probabilites_somment_a_1(routeur):
    probas = routeur.probabilites(image_au_hasard())
    assert set(probas) == set(routeur.classes)
    assert abs(sum(probas.values()) - 1.0) < 1e-4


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


@pytest.mark.skipif(not Path("models/router_v2.pt").is_file(), reason="models/router_v2.pt absent")
def test_v2_connait_la_classe_autre():
    assert CLASSE_AUTRE in TorchRouter("models/router_v2.pt", TYPES).classes


def test_refuse_des_types_absents_de_modules_yaml():
    with pytest.raises(ValueError):
        TorchRouter(CHEMINS[0], ["thorax"])


def test_fichier_absent():
    with pytest.raises(FileNotFoundError):
        TorchRouter("models/nexiste_pas.pt", TYPES)


def test_build_router_branche_le_backend_torch():
    routeur = build_router({"backend": "torch", "path": str(CHEMINS[0])}, TYPES)
    assert isinstance(routeur, TorchRouter)
