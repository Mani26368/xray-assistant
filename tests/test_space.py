"""Le Space Hugging Face : fichiers de déploiement cohérents, aucun secret écrit, aucune radio dans Git.

Sans réseau, sans Docker, sans PyTorch : ce sont des vérifications de texte et de script.
"""
import importlib.util
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
ESPACE = RACINE / "deploy" / "space"


def lire(chemin):
    return Path(chemin).read_text(encoding="utf-8")


def test_les_deux_dockerfiles_font_la_meme_installation():
    for fichier in [RACINE / "Dockerfile.space", ESPACE / "Dockerfile"]:
        texte = lire(fichier)
        assert "deploy/space/installer.sh" in texte, fichier
        assert "deploy/space/demarrer.sh" in texte, fichier
        assert "USER 1000" in texte and "EXPOSE 7860" in texte, fichier
        for reglage in ["COOKIE_SECURE=1", "AUTH_REQUISE=1", "MODULES_CONFIG=modules.torch.yaml"]:
            assert reglage in texte, (fichier, reglage)


def test_le_dockerfile_du_space_clone_une_etiquette_du_depot_public():
    texte = lire(ESPACE / "Dockerfile")
    assert "git clone --depth 1 --branch" in texte and "${VERSION}" in texte
    assert "https://github.com/Mani26368/xray-assistant.git" in texte


def test_readme_du_space_est_un_space_docker_sur_le_port_7860():
    texte = lire(ESPACE / "README.md")
    entete = texte.split("---")[1]
    assert re.search(r"^sdk: docker$", entete, re.M) and re.search(r"^app_port: 7860$", entete, re.M)


def test_le_bloc_server_vient_de_web_nginx_conf():
    """installer.sh change seulement le port et l'adresse de l'API : ces deux textes doivent exister une fois."""
    site = lire(RACINE / "web" / "nginx.conf")
    assert site.count("listen 80;") == 1
    assert site.count("proxy_pass http://api:8000/;") == 1
    installateur = lire(ESPACE / "installer.sh")
    assert "listen 7860;" in installateur and "proxy_pass http://127.0.0.1:8000/;" in installateur
    principal = lire(ESPACE / "nginx.conf")
    assert "include /etc/nginx/xray-site.conf;" in principal
    assert "pid /tmp/nginx.pid;" in principal            # nginx tourne sans root : il n'écrit que dans /tmp
    assert "Patients fictifs uniquement" in principal    # le bandeau
    assert "<style" not in principal and "style=" not in principal  # la politique de sécurité interdit le style en ligne


def test_les_scripts_n_affichent_jamais_un_secret():
    for fichier in [ESPACE / "demarrer.sh", ESPACE / "installer.sh", ESPACE / "telecharger_modeles.py"]:
        texte = lire(fichier)
        assert "set -x" not in texte, fichier
        for ligne in texte.splitlines():
            if re.search(r"\becho\b|\bprint\(|\binfo\b|\berreur\b", ligne):
                assert not re.search(r"\$\{?(HF_TOKEN|MOT_DE_PASSE_ADMIN|MOT_DE_PASSE_RADIOLOGUE)\b", ligne), (fichier, ligne)
                assert not re.search(r"\bjeton\b\s*[,)}]|\{jeton\}", ligne), (fichier, ligne)


def test_aucune_radio_ni_modele_dans_les_fichiers_du_space():
    for fichier in ESPACE.iterdir():
        assert fichier.suffix not in {".pt", ".pth", ".onnx", ".jpg", ".jpeg", ".png", ".dcm", ".zip"}, fichier
    assert "web/assets/radios/" in lire(RACINE / ".gitignore").splitlines()
    assert "models_v2/" in lire(RACINE / ".gitignore").splitlines()


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash absent")
@pytest.mark.parametrize("script", ["demarrer.sh", "installer.sh"])
def test_syntaxe_des_scripts_shell(script):
    resultat = subprocess.run(["bash", "-n", str(ESPACE / script)], capture_output=True, text=True)
    assert resultat.returncode == 0, resultat.stderr


def charger_telechargement():
    spec = importlib.util.spec_from_file_location("telecharger_modeles", ESPACE / "telecharger_modeles.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_telechargement_sans_variables(monkeypatch, capsys):
    monkeypatch.delenv("MODELES_REPO", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert charger_telechargement().main() == 1
    erreur = capsys.readouterr().err
    assert "MODELES_REPO" in erreur and "HF_TOKEN" in erreur


def test_telechargement_ne_montre_pas_le_jeton(monkeypatch, capsys):
    appels = []

    def faux_snapshot(**arguments):
        appels.append(arguments)
        raise RuntimeError("echec avec hf_secret_de_test dans le message")

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=faux_snapshot))
    monkeypatch.setenv("MODELES_REPO", "organisation/modeles")
    monkeypatch.setenv("HF_TOKEN", "hf_secret_de_test")
    assert charger_telechargement().main() == 1
    sortie = capsys.readouterr()
    assert "hf_secret_de_test" not in sortie.out + sortie.err
    assert "RuntimeError" in sortie.err and "organisation/modeles" in sortie.err
    assert appels[0]["repo_type"] == "model" and appels[0]["local_dir"] == "models_v2"
    assert appels[0]["allow_patterns"] == ["*.pt"]  # seulement les modèles


def test_telechargement_reussi(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=lambda **a: "ok"))
    monkeypatch.setenv("MODELES_REPO", "organisation/modeles")
    monkeypatch.setenv("HF_TOKEN", "hf_secret_de_test")
    assert charger_telechargement().main() == 0
    assert "hf_secret_de_test" not in capsys.readouterr().out


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash absent")
def test_les_faux_modeles_sont_refuses_sur_un_space():
    """Hugging Face définit SPACE_ID : MODELES_FACTICES=1 doit y arrêter le démarrage avec un message clair."""
    env = {"PATH": __import__("os").environ["PATH"], "MODELES_FACTICES": "1", "SPACE_ID": "organisation/mon-space",
           "MOT_DE_PASSE_ADMIN": "x" * 12, "MOT_DE_PASSE_RADIOLOGUE": "y" * 12}
    resultat = subprocess.run(["bash", str(ESPACE / "demarrer.sh")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    assert resultat.returncode == 1
    assert "MODELES_FACTICES=1 est refusé sur un Space" in resultat.stderr
    assert "[space] MODE FACTICE" not in resultat.stdout   # arrêté avant de passer en mode factice
    assert "x" * 12 not in resultat.stdout + resultat.stderr
