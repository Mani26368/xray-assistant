"""API de l'assistant multi-radiographies (démonstration technique, non clinique)."""
import hashlib
import io
import json
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import PlainTextResponse
from PIL import Image, UnidentifiedImageError

from . import versions as historique
from . import auth
from .auth import exiger_administrateur, exiger_connexion, routeur_auth
from .heatmap import overlay_png_b64
from .predictors import build_module, build_router
from .retours import creer_routeur as routeur_retours
from .retours import lignes_visibles, lire_jsonl

CONFIG_PATH = Path(os.environ.get("MODULES_CONFIG", "modules.yaml"))
LOG_PATH = Path(os.environ.get("PREDICTION_LOG", "logs/predictions.jsonl"))
MAX_BYTES = 15 * 1024 * 1024
# Écart-type des pixels, sur une échelle de 0 à 255, en dessous duquel une image est refusée comme
# « uniforme ou vide ». Ce seuil est VOLONTAIREMENT TRÈS BAS : il ne doit jamais refuser une vraie radio,
# seulement les images sans aucun contraste.
# Mesuré sur nos 13 792 images : minimum 7,5 ; une image unie vaut 0 ; mesure limitée à nos jeux de données.
SEUIL_UNIFORME = 2.0

@asynccontextmanager
async def demarrage(_app):
    """La configuration en service au démarrage entre dans l'historique des versions."""
    if not auth.AUTH_REQUISE:
        logging.getLogger("uvicorn.error").warning(
            "AUTH_REQUISE=0 : la connexion est COUPÉE, toutes les routes sont ouvertes. "
            "Réservé aux tests automatiques, jamais en démonstration.")
    historique.noter(CONFIG_PATH.read_text(encoding="utf-8"), versions_en_service(), "demarrage")
    yield


# /docs et /openapi.json ne sont pas publics : ils demandent une session (voir plus bas).
app = FastAPI(title="Assistant IA multi-radiographies", version="0.1.0", lifespan=demarrage,
              docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(routeur_auth)  # /auth/connexion, /auth/deconnexion, /auth/moi, /auth/verifier


def load_state():
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    mods_cfg = cfg["modules"]
    router = build_router(cfg["router"], list(mods_cfg.keys()))
    modules = {name: build_module(name, c) for name, c in mods_cfg.items()}
    return cfg, router, modules


cfg, router, modules = load_state()


def versions_en_service() -> dict:
    return {"router": router_version(),
            "modules": {n: getattr(modules[n], "version", c.get("version")) for n, c in cfg["modules"].items()}}


def etiquettes_du_type(type_radio: str) -> list[str]:
    return list(getattr(modules[type_radio], "labels", cfg["modules"][type_radio].get("labels")) or [])


# Avis des médecins (/retours) : ils ont besoin du journal et des réponses possibles de chaque type.
app.include_router(routeur_retours(lambda: LOG_PATH, etiquettes_du_type))


@app.get("/openapi.json", include_in_schema=False, dependencies=[Depends(exiger_connexion)])
def schema_openapi():
    return app.openapi()


@app.get("/docs", include_in_schema=False, dependencies=[Depends(exiger_connexion)])
def documentation():
    return get_swagger_ui_html(openapi_url="/openapi.json", title=f"{app.title} - documentation")


@app.get("/journal", response_class=PlainTextResponse)
def journal(utilisateur: dict | None = Depends(exiger_connexion)):
    """Le journal des prédictions (une ligne JSON par analyse). Un médecin ne reçoit que ses analyses ;
    un administrateur reçoit tout le journal."""
    lignes = lignes_visibles(lire_jsonl(LOG_PATH), utilisateur)
    return "".join(json.dumps(ligne, ensure_ascii=False) + "\n" for ligne in lignes)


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


@app.get("/modules", dependencies=[Depends(exiger_connexion)])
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
def reload_config(utilisateur: dict | None = Depends(exiger_administrateur)):
    """Recharge modules.yaml (utile après un changement de version ou un retour en arrière)."""
    global cfg, router, modules
    cfg, router, modules = load_state()
    historique.noter(CONFIG_PATH.read_text(encoding="utf-8"), versions_en_service(), "rechargement",
                     utilisateur["identifiant"] if utilisateur else None)
    return {"status": "reloaded", "modules": list(modules.keys())}


@app.get("/versions", dependencies=[Depends(exiger_connexion)])
def lister_versions():
    """Les configurations qui ont été en service, la plus récente d'abord (sans le texte complet)."""
    entrees = [{k: v for k, v in e.items() if k != "config"} for e in reversed(historique.lire())]
    return {"en_service": versions_en_service(), "historique": entrees}


@app.post("/versions/{identifiant}/restaurer")
def restaurer_version(identifiant: str, utilisateur: dict | None = Depends(exiger_administrateur)):
    """Retour arrière : remet le modules.yaml de ce moment-là, puis recharge. Si le chargement
    échoue (un fichier de modèle a disparu), l'ancienne configuration est remise telle quelle."""
    global cfg, router, modules
    entree = historique.trouver(identifiant)
    if entree is None:
        raise HTTPException(404, "Version inconnue.")
    avant = CONFIG_PATH.read_text(encoding="utf-8")
    CONFIG_PATH.write_text(entree["config"], encoding="utf-8")
    try:
        cfg, router, modules = load_state()
    except Exception as erreur:  # modèle absent, configuration illisible...
        CONFIG_PATH.write_text(avant, encoding="utf-8")
        try:
            cfg, router, modules = load_state()
        except Exception as erreur_retour:
            # Même l'ancienne configuration ne se charge plus (un fichier a disparu entre-temps) : les modèles
            # déjà en mémoire restent en service, sans être remplacés. Il faut réparer puis appeler /reload.
            raise HTTPException(500, "Retour impossible et la configuration actuelle ne se recharge plus : les modèles "
                                     f"en mémoire restent en service ; réparer puis recharger ({erreur_retour}).") from erreur
        raise HTTPException(409, f"Retour impossible, la configuration actuelle est gardée : {erreur}")
    historique.noter(entree["config"], versions_en_service(), "retour",
                     utilisateur["identifiant"] if utilisateur else None)
    return {"status": "restored", "versions": versions_en_service()}


@app.post("/predict")
async def predict(file: UploadFile = File(...), utilisateur: dict | None = Depends(exiger_connexion)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Image trop lourde (max 15 Mo).")
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "Fichier illisible : envoyer une image (png, jpg).")

    record = {
        "prediction_id": secrets.token_hex(6),  # pour que le médecin puisse donner son avis (/retours)
        "time": datetime.now(timezone.utc).isoformat(),
        # Jamais le nom du fichier : il peut contenir le nom d'un patient. Une empreinte du contenu
        # suffit pour reconnaître une image envoyée deux fois.
        "image_hash": hashlib.sha256(data).hexdigest()[:12],
        "router_version": router_version(),
        "utilisateur": utilisateur["identifiant"] if utilisateur else None,  # qui a demandé l'analyse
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

    result["prediction_id"] = record["prediction_id"]
    result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    record["latency_ms"] = result["latency_ms"]
    log_prediction(record)
    return result
