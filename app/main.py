"""API de l'assistant multi-radiographies (démonstration technique, non clinique)."""
import hashlib
import io
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from .heatmap import overlay_png_b64
from .predictors import build_module, build_router

CONFIG_PATH = Path(os.environ.get("MODULES_CONFIG", "modules.yaml"))
LOG_PATH = Path(os.environ.get("PREDICTION_LOG", "logs/predictions.jsonl"))
MAX_BYTES = 15 * 1024 * 1024
# Écart-type des pixels, sur une échelle de 0 à 255, en dessous duquel une image est refusée comme
# « uniforme ou vide ». Ce seuil est VOLONTAIREMENT TRÈS BAS : il ne doit jamais refuser une vraie radio,
# seulement les images sans aucun contraste.
# Mesuré sur nos 13 792 images : minimum 7,5 ; une image unie vaut 0 ; mesure limitée à nos jeux de données.
SEUIL_UNIFORME = 2.0

app = FastAPI(title="Assistant IA multi-radiographies", version="0.1.0")


def load_state():
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    mods_cfg = cfg["modules"]
    router = build_router(cfg["router"], list(mods_cfg.keys()))
    modules = {name: build_module(name, c) for name, c in mods_cfg.items()}
    return cfg, router, modules


cfg, router, modules = load_state()


def log_prediction(record: dict) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def ecart_type_gris(image: Image.Image) -> float:
    """Écart-type des pixels en niveaux de gris, de 0 à 255, mesuré AVANT tout prétraitement.

    Pas d'étirement du contraste : un fond uni à peine bruité, enregistré en 16 bits, serait sinon
    étiré jusqu'à ressembler à du bruit. Une image 16 bits est ramenée à 0-255 selon sa profondeur
    (255 si elle tient sur 8 bits, 4095 sur 12 bits, 65535 sur 16 bits), sans diviser par son contraste.
    L'éventuelle transparence est ignorée, comme dans le prétraitement des modèles.
    """
    if image.mode.startswith("I") or image.mode == "F":
        valeurs = np.asarray(image, dtype=np.float64)
        maximum = max(float(valeurs.max()), 0.0)
        echelle = 1.0 if image.mode == "F" and maximum <= 1.0 else max(255.0, 2.0 ** np.ceil(np.log2(maximum + 1)) - 1)
        return float(valeurs.std() / echelle * 255)
    return float(np.asarray(image.convert("L"), dtype=np.float32).std())


def est_uniforme(image: Image.Image) -> bool:
    """Image noire, blanche, d'un seul gris, ou presque : rien à analyser, le routeur répondrait au hasard."""
    return ecart_type_gris(image) < SEUIL_UNIFORME


def router_version():
    """Un vrai routeur donne sa version (lue dans son fichier), sinon celle de la configuration."""
    return getattr(router, "version", cfg["router"].get("version"))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/modules")
def list_modules():
    return {
        # Un vrai modèle donne lui-même ses classes et sa version (lues dans son fichier .pt).
        "router": {"version": router_version(),
                   "threshold": cfg["router"]["threshold"]},
        "modules": {
            n: {"labels": getattr(modules[n], "labels", c.get("labels")), "threshold": c["threshold"],
                "version": getattr(modules[n], "version", c.get("version"))}
            for n, c in cfg["modules"].items()
        },
    }


@app.post("/reload")
def reload_config():
    """Recharge modules.yaml (utile après un changement de version ou un retour en arrière)."""
    global cfg, router, modules
    cfg, router, modules = load_state()
    return {"status": "reloaded", "modules": list(modules.keys())}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image trop lourde (max 15 Mo).")
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "Fichier illisible : envoyer une image (png, jpg).")

    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        # Jamais le nom du fichier : il peut contenir le nom d'un patient. Une empreinte du contenu
        # suffit pour reconnaître une image envoyée deux fois.
        "image_hash": hashlib.sha256(data).hexdigest()[:12],
        "router_version": router_version(),
    }
    if est_uniforme(image):
        log_prediction({**record, "status": "uniform_image"})
        raise HTTPException(400, "Image uniforme ou vide : envoyer une radiographie.")

    t0 = time.perf_counter()
    radio_type, router_conf = router.predict(image)
    record["router_confidence"] = round(router_conf, 4)

    # Le routeur n'est pas sûr : on refuse de répondre plutôt que de se tromper.
    if router_conf < cfg["router"]["threshold"]:
        result = {
            "status": "unknown_type",
            "message": "Type de radio non reconnu : le système refuse de répondre.",
            "router_confidence": router_conf,
        }
        record.update(status="unknown_type")
    else:
        mod_cfg = cfg["modules"][radio_type]
        module = modules[radio_type]
        label, conf, heat, extra = module.analyse(image)
        version = getattr(module, "version", mod_cfg.get("version"))
        result = {
            "status": "ok",
            "radio_type": radio_type,
            "router_confidence": router_conf,
            "label": label,
            "confidence": conf,
            "uncertain": conf < mod_cfg["threshold"],
            "heatmap_png_base64": overlay_png_b64(image, heat),
            "model_version": version,
            **extra,
            "disclaimer": "Démonstration technique, non clinique. Le médecin garde la décision.",
        }
        record.update(status="ok", radio_type=radio_type, label=label, confidence=round(conf, 4),
                      uncertain=result["uncertain"], model_version=version)

    result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    record["latency_ms"] = result["latency_ms"]
    log_prediction(record)
    return result
