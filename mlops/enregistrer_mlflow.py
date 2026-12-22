"""Enregistre dans MLflow chaque version listée dans mlops/versions.yaml.

Pour chaque version : ses réglages, ses scores (recopiés des rapports, jamais recalculés),
la version des données (empreinte du découpage, dvc.lock, commit) et le fichier du modèle.

    pip install -r requirements-mlops.txt
    python -m mlops.enregistrer_mlflow --modeles "G:\\Mon Drive\\xray-projet"   # lus directement sur le Drive
    mlflow ui --backend-store-uri sqlite:///mlflow.db
"""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import yaml

from mlops.rapports import lire_metriques_routeur, lire_rapport

CONFIG = Path("mlops/versions.yaml")


def chemin_modele(entree: dict, modeles=None) -> Path:
    """Où lire le fichier du modèle : `modeles` (ou la variable XRAY_MODELES) = le dossier xray-projet
    du Drive, qui contient models/, models_v2/ et seuils_cv/.
    Obligatoire : dans le dépôt, models/dents/model.pt est la copie du modèle retenu (seuils_cv),
    pas la v1 ; lire le dépôt mélangerait donc les versions."""
    modeles = modeles or os.environ.get("XRAY_MODELES")
    if not modeles:
        raise SystemExit("Indiquez le dossier xray-projet du Drive : --modeles \"G:\\Mon Drive\\xray-projet\" "
                         "(ou la variable XRAY_MODELES).")
    return Path(modeles) / entree["fichier"]


def version_donnees() -> dict:
    infos = {}
    if Path("dvc.lock").exists():
        infos["dvc_lock_sha256"] = hashlib.sha256(Path("dvc.lock").read_bytes()).hexdigest()[:12]
    try:
        infos["git_commit"] = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        infos["git_commit"] = "inconnu"
    return infos


def lire_version(entree: dict) -> dict:
    """Réglages + scores d'une version, sans MLflow (testé dans tests/test_enregistrer_mlflow.py)."""
    if "rapport" in entree:
        lu = lire_rapport(entree["rapport"])
    else:
        lu = lire_metriques_routeur(entree["metriques"])
    reglages = {"type": entree["modele"], "version": entree["version"],
                "taille_image": entree["taille_image"], **lu["reglages"]}
    if "epoques" in entree:
        reglages["epoques"] = entree["epoques"]
    for cle in ("empreinte_decoupage", "origine_seuils", "empreinte_modele"):
        if cle in entree:
            reglages[cle] = entree[cle]
    return {"reglages": reglages, "scores": lu["scores"]}


def version_api(entree: dict, reglages: dict) -> str:
    """La version que l'API affiche pour ce fichier (docs/format-modeles.md), calculée sans PyTorch :
    les 8 premiers caractères du SHA-256 du fichier sont aussi le début de l'empreinte du rapport."""
    court = reglages["empreinte_modele"][:8]
    if entree["modele"] == "routeur":
        return f"routeur-{court}"
    return f"{entree['modele']}-epoque{reglages['meilleure_epoque']}-{court}"


def empreinte_fichier(fichier: Path) -> str:
    return hashlib.sha256(fichier.read_bytes()).hexdigest()


def enregistrer(config=CONFIG, uri="sqlite:///mlflow.db", exiger_fichiers=False, modeles=None):
    import mlflow  # importé ici : les tests de lecture n'en ont pas besoin
    from mlflow import MlflowClient

    mlflow.set_tracking_uri(uri)
    client = MlflowClient()
    donnees = version_donnees()
    entrees = yaml.safe_load(Path(config).read_text(encoding="utf-8"))["versions"]

    manquants = [str(chemin_modele(e, modeles)) for e in entrees if not chemin_modele(e, modeles).exists()]
    if manquants and exiger_fichiers:
        raise SystemExit("Fichiers absents (à prendre sur le Drive) :\n  " + "\n  ".join(manquants))

    # Le fichier du Drive doit être celui qui a été évalué : sinon les scores ne sont pas les siens.
    differents = []
    for e in entrees:
        fichier = chemin_modele(e, modeles)
        attendue = lire_version(e)["reglages"]["empreinte_modele"]
        if fichier.exists() and not empreinte_fichier(fichier).startswith(attendue):
            differents.append(f"{fichier} : empreinte {empreinte_fichier(fichier)[:12]}, rapport {attendue}")
    if differents:
        message = "Fichier différent de celui du rapport :\n  " + "\n  ".join(differents)
        if exiger_fichiers:
            raise SystemExit(message)
        print("attention : " + message)

    resultats = []
    for entree in entrees:
        nom = f"xray-{entree['modele']}"
        lu = lire_version(entree)
        try:
            client.create_registered_model(nom)
        except mlflow.exceptions.MlflowException:
            pass  # déjà créé
        deja = [v for v in client.search_model_versions(f"name='{nom}'")
                if v.tags.get("version") == entree["version"]]
        if deja:
            print(f"{nom} {entree['version']} : déjà enregistrée (version MLflow {deja[0].version}), ignorée")
            resultats.append((nom, entree["version"], deja[0].version))
            continue
        mlflow.set_experiment(nom)
        with mlflow.start_run(run_name=entree["version"]) as run:
            mlflow.log_params(lu["reglages"])
            mlflow.log_metrics(lu["scores"])
            mlflow.set_tags({"version": entree["version"], "version_api": version_api(entree, lu["reglages"]),
                             **donnees})
            if "limites" in entree:
                mlflow.set_tag("limites", entree["limites"])
                mlflow.log_text(entree["limites"], "limites.txt")
            source_rapport = entree.get("rapport") or entree.get("metriques")
            mlflow.log_artifact(source_rapport, "rapport")
            fichier = chemin_modele(entree, modeles)
            if fichier.exists():
                mlflow.log_artifact(str(fichier), "modele")
                source = f"{run.info.artifact_uri}/modele"
            else:
                print(f"  attention : {fichier} absent, seul le rapport est joint")
                source = f"{run.info.artifact_uri}/rapport"
            mv = client.create_model_version(nom, source=source, run_id=run.info.run_id,
                                             tags={"version": entree["version"],
                                                   "version_api": version_api(entree, lu["reglages"])},
                                             description=entree.get("limites", ""))
        if entree.get("alias"):
            client.set_registered_model_alias(nom, entree["alias"], mv.version)
        print(f"{nom} {entree['version']} ({version_api(entree, lu['reglages'])}) -> version MLflow {mv.version}"
              f"{' (' + entree['alias'] + ')' if entree.get('alias') else ''}, "
              f"F1 test = {lu['scores'].get('f1_macro_test')}")
        resultats.append((nom, entree["version"], mv.version))
    return resultats


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(CONFIG))
    parser.add_argument("--uri", default="sqlite:///mlflow.db")
    parser.add_argument("--modeles", help="dossier xray-projet du Drive (contient models/, models_v2/, seuils_cv/)")
    parser.add_argument("--exiger-fichiers", action="store_true",
                        help="refuser si un model.pt manque (à utiliser pour l'enregistrement final)")
    args = parser.parse_args(argv)
    enregistrer(args.config, args.uri, args.exiger_fichiers, args.modeles)


if __name__ == "__main__":
    main()
