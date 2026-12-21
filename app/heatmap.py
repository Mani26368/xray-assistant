import base64
import io

import numpy as np
from PIL import Image, ImageOps

from .pretraitement import vers_gris_8_bits


def overlay_png_b64(image: Image.Image, heat: np.ndarray, alpha: float = 0.45) -> str:
    """Superpose la carte de chaleur (0 à 1) sur l'image et renvoie un PNG en base64."""
    # Même lecture que pour le modèle, et mêmes proportions que la radio (pas d'étirement).
    base = ImageOps.contain(vers_gris_8_bits(image), (384, 384)).convert("RGB")
    heat = np.clip(heat, 0.0, 1.0)
    heat_img = Image.fromarray((heat * 255).astype("uint8")).resize(base.size, Image.BILINEAR)
    h = np.asarray(heat_img, dtype=np.float32) / 255.0
    red = np.zeros((*h.shape, 3), dtype=np.float32)
    red[..., 0] = 255 * h
    red[..., 1] = 255 * np.clip(h * 1.5 - 0.5, 0, 1)
    out = np.asarray(base, dtype=np.float32) * (1 - alpha * h[..., None]) + red * (alpha * h[..., None])
    buf = io.BytesIO()
    Image.fromarray(out.astype("uint8")).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()
