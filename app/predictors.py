"""Routeur et modèles spécialisés.

Pour l'instant ce sont de FAUX modèles (mock) : ils donnent une réponse
stable pour une même image, ce qui permet de développer l'API, l'interface,
Docker et les tests sans attendre les vrais modèles.

Pour brancher un vrai modèle, ajouter un backend dans build_router() ou
build_module() et mettre `backend: <nom>` dans modules.yaml.
Le contrat à respecter est décrit par les deux classes ci-dessous.
"""
import hashlib

import numpy as np
from PIL import Image


class Router:
    """predict(image) -> (type_de_radio, confiance)"""

    def predict(self, image: Image.Image) -> tuple[str, float]:
        raise NotImplementedError


class Module:
    """predict(image) -> (label, confiance, heatmap)
    heatmap : tableau numpy 2D de valeurs entre 0 et 1 (Grad-CAM)."""

    def predict(self, image: Image.Image) -> tuple[str, float, np.ndarray]:
        raise NotImplementedError

    def analyse(self, image: Image.Image) -> tuple[str, float, np.ndarray, dict]:
        """predict, plus des champs ajoutés tels quels à la réponse de l'API."""
        return (*self.predict(image), {})


def _seed(image: Image.Image) -> int:
    small = image.convert("L").resize((32, 32))
    return int(hashlib.sha256(small.tobytes()).hexdigest()[:8], 16)


class MockRouter(Router):
    def __init__(self, types: list[str]):
        self.types = types

    def predict(self, image):
        rng = np.random.default_rng(_seed(image))
        if rng.random() < 0.12:  # de temps en temps : image qu'il ne reconnaît pas
            return self.types[0], float(rng.uniform(0.20, 0.50))
        return self.types[int(rng.integers(len(self.types)))], float(rng.uniform(0.70, 0.99))


class MockModule(Module):
    def __init__(self, labels: list[str]):
        self.labels = labels

    def predict(self, image):
        rng = np.random.default_rng(_seed(image) + 1)
        label = self.labels[int(rng.integers(len(self.labels)))]
        confidence = float(rng.uniform(0.50, 0.97))
        h, w = 64, 64
        cy, cx = rng.uniform(0.25, 0.75) * h, rng.uniform(0.25, 0.75) * w
        yy, xx = np.mgrid[0:h, 0:w]
        heat = np.exp(-(((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * 10.0**2)))
        return label, confidence, heat

    def analyse(self, image):
        """Comme un vrai modèle : la probabilité de chaque classe, la plus haute étant la réponse."""
        label, confidence, heat = self.predict(image)
        autres = [c for c in self.labels if c != label]
        parts = np.random.default_rng(_seed(image) + 2).dirichlet(np.ones(len(autres))) if autres else []
        probabilites = {label: round(confidence, 4)}
        probabilites.update({c: round(float(p) * (1 - confidence), 4) for c, p in zip(autres, parts)})
        return label, confidence, heat, {"probabilities": probabilites, "multi_label": False}


def build_router(cfg: dict, types: list[str]) -> Router:
    backend = cfg.get("backend", "mock")
    if backend == "mock":
        return MockRouter(types)
    if backend == "torch":
        from app.torch_router import TorchRouter  # PyTorch n'est chargé que si on en a besoin

        return TorchRouter(cfg.get("path", "models/router.pt"), types)
    raise ValueError(f"Backend de routeur inconnu : {backend}")


def build_module(name: str, cfg: dict) -> Module:
    backend = cfg.get("backend", "mock")
    if backend == "mock":
        return MockModule(cfg["labels"])
    if backend == "torch":
        from app.torch_module import TorchModule  # PyTorch n'est chargé que si on en a besoin

        return TorchModule(name, cfg.get("path", f"models/{name}/model.pt"))
    raise ValueError(f"Backend inconnu pour le module {name} : {backend}")
