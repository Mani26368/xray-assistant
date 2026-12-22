"""Télécharge les modèles depuis un dépôt Hugging Face PRIVÉ vers models_v2/.

Variables : MODELES_REPO (par exemple « organisation/xray-modeles ») et HF_TOKEN (jeton en lecture, secret).
Ne télécharge que les fichiers .pt. Le jeton n'est jamais affiché.
"""
import os
import sys

DOSSIER = "models_v2"


def main() -> int:
    depot = os.environ.get("MODELES_REPO", "")
    jeton = os.environ.get("HF_TOKEN", "")
    manquantes = [nom for nom, valeur in (("MODELES_REPO", depot), ("HF_TOKEN", jeton)) if not valeur]
    if manquantes:
        print("ERREUR : variable(s) absente(s) : " + ", ".join(manquantes), file=sys.stderr)
        return 1
    try:
        from huggingface_hub import snapshot_download

        snapshot_download(repo_id=depot, repo_type="model", token=jeton, local_dir=DOSSIER, allow_patterns=["*.pt"])
    except Exception as erreur:  # on ne répète pas le message de l'erreur : il peut citer une adresse, jamais le jeton
        print(f"ERREUR : téléchargement impossible depuis {depot} ({type(erreur).__name__}). "
              "Vérifier MODELES_REPO et que HF_TOKEN a le droit de lire ce dépôt privé.", file=sys.stderr)
        return 1
    print(f"Modèles téléchargés dans {DOSSIER}/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
