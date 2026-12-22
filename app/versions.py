"""Historique des configurations en service, pour revenir à une version précédente.

À chaque démarrage et à chaque rechargement, l'API note les versions en service (routeur et modules)
et le texte exact de modules.yaml, commentaires compris, dans logs/versions.jsonl. Revenir en arrière
consiste à réécrire ce texte dans modules.yaml puis à recharger : les modèles en service redeviennent
ceux de ce moment-là. Une entrée identique à la précédente n'est pas ajoutée.

Ce registre local ne remplace pas MLflow : il garde la trace de ce qui a été en service, et permet le
retour arrière depuis l'interface. Les fichiers model.pt eux-mêmes ne sont pas copiés : il faut qu'ils
soient encore présents pour qu'un retour arrière réussisse.
"""
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

VERSIONS_PATH = Path(os.environ.get("VERSIONS_LOG", "logs/versions.jsonl"))


def lire() -> list[dict]:
    if not VERSIONS_PATH.is_file():
        return []
    entrees = []
    for ligne in VERSIONS_PATH.read_text(encoding="utf-8").splitlines():
        try:
            entrees.append(json.loads(ligne))
        except json.JSONDecodeError:
            continue
    return entrees


def noter(texte_config: str, versions: dict, action: str, utilisateur: str | None = None) -> dict | None:
    """Ajoute une entrée si la configuration ou les versions ont changé depuis la dernière."""
    entrees = lire()
    if entrees and entrees[-1]["config"] == texte_config and entrees[-1]["versions"] == versions:
        return None
    entree = {
        "id": secrets.token_hex(4),
        "time": datetime.now(timezone.utc).isoformat(),
        "action": action,                # demarrage, rechargement ou retour
        "utilisateur": utilisateur,
        "versions": versions,            # {"router": ..., "modules": {type: version}}
        "config": texte_config,          # texte exact de modules.yaml
    }
    VERSIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with VERSIONS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entree, ensure_ascii=False) + "\n")
    return entree


def trouver(identifiant: str) -> dict | None:
    return next((e for e in lire() if e["id"] == identifiant), None)
