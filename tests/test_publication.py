"""La publication des images : déclencheurs, droits, étiquettes, et un compose qui utilise les images publiées."""
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]


def charger(chemin):
    return yaml.safe_load((RACINE / chemin).read_text(encoding="utf-8"))


def workflow():
    return charger(".github/workflows/publier-images.yml")


def test_declenche_seulement_par_une_etiquette_de_version_ou_a_la_demande():
    declencheurs = workflow()[True]          # PyYAML lit la clé « on » comme le booléen True
    assert set(declencheurs) == {"push", "workflow_dispatch"}
    assert declencheurs["push"] == {"tags": ["v*.*.*"]}   # aucune branche : main ne publie rien


def test_droits_minimaux_et_seulement_le_jeton_du_depot():
    w = workflow()
    assert w["permissions"] == {"contents": "read"}
    assert w["jobs"]["publier"]["permissions"] == {"contents": "read", "packages": "write"}
    texte = (RACINE / ".github/workflows/publier-images.yml").read_text(encoding="utf-8")
    assert "secrets.GITHUB_TOKEN" in texte
    assert texte.count("secrets.") == 1                    # aucun autre secret
    assert "HF_TOKEN" not in texte


def test_deux_images_aux_bons_noms_avec_version_et_latest():
    texte = (RACINE / ".github/workflows/publier-images.yml").read_text(encoding="utf-8")
    matrice = workflow()["jobs"]["publier"]["strategy"]["matrix"]["include"]
    assert {m["image"] for m in matrice} == {"ghcr.io/mani26368/xray-assistant-api", "ghcr.io/mani26368/xray-assistant-web"}
    api = next(m for m in matrice if m["nom"] == "api")
    web = next(m for m in matrice if m["nom"] == "web")
    assert api["contexte"] == "." and api["arguments"] == "REQUIREMENTS=requirements-api-torch.txt"
    assert web["contexte"] == "web" and web["fichier"] == "web/Dockerfile"
    assert "${{ matrix.image }}:${{ github.ref_name }}" in texte and "${{ matrix.image }}:latest" in texte
    assert "org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}" in texte


def test_controles_avant_publication():
    texte = (RACINE / ".github/workflows/publier-images.yml").read_text(encoding="utf-8")
    assert "GITHUB_REF_TYPE" in texte and "^v[0-9]+" in texte      # une vraie étiquette v1.2.3, pas une branche
    assert "test ! -e web/assets/radios" in texte and "git check-ignore -q web/assets/radios" in texte
    assert texte.index("push: false") < texte.index("push: true")   # on contrôle l'image avant de la publier
    assert texte.index("docker/login-action") > texte.index("Contrôler le contenu de l'image du site")


def test_compose_de_deploiement_utilise_les_images_publiees():
    compose = charger("docker-compose.deploiement.yml")
    services = compose["services"]
    assert set(services) == {"api", "web"}
    for nom, service in services.items():
        assert "build" not in service and service["image"].startswith(f"ghcr.io/mani26368/xray-assistant-{nom}:")
        assert service["restart"] == "unless-stopped"
        assert service["healthcheck"]["start_period"]
    assert services["api"]["healthcheck"] == charger("docker-compose.yml")["services"]["api"]["healthcheck"]
    assert services["web"]["healthcheck"] == charger("docker-compose.yml")["services"]["web"]["healthcheck"]
    assert services["web"]["depends_on"] == {"api": {"condition": "service_healthy"}}
    volumes = " ".join(services["api"]["volumes"])
    for dossier in ["./models:/srv/models", "./logs:/srv/logs", "./comptes:/srv/comptes"]:
        assert dossier in volumes
    assert "ports" not in services["api"]                          # seul le site est publié
    environnement = " ".join(services["api"]["environment"])
    assert "AUTH_REQUISE=1" in environnement and "COOKIE_SECURE=${COOKIE_SECURE:-1}" in environnement


def test_radios_ignorees_par_git():
    lignes = (RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "web/assets/radios/" in lignes and "models/*" in lignes
