"""Démarrage tout-en-un pour essayer l'application sur un ordinateur neuf, avec les vrais modèles.

Utilisé par docker-compose.demo.yml :
    docker compose -f docker-compose.demo.yml up --build

1. télécharge les six modèles depuis la page « Releases » du dépôt et vérifie leur empreinte SHA-256 ;
2. installe les radiographies du site (licences libres, crédits dans la page « À propos ») ;
3. crée deux comptes de démonstration, avec un mot de passe tiré au hasard sur cet ordinateur ;
4. lance l'API, attend qu'elle réponde, puis affiche l'adresse, les matricules et le mot de passe.

Le mot de passe change à chaque démarrage et n'est écrit dans aucun fichier : seul son hachage est gardé.
Réservé à un essai sur son propre ordinateur : le site n'écoute que sur localhost. Pour un serveur, voir
docs/deploiement.md.
"""
import hashlib
import io
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

from . import auth

ADRESSE = os.environ.get("MODELES_URL", "https://github.com/Mani26368/xray-assistant/releases/download/modeles-v1").rstrip("/")
DOSSIER_MODELES = Path("models")
DOSSIER_RADIOS = Path("radios")
ESSAIS = 4

# Nom dans la release -> (fichier attendu par modules.torch.yaml, empreinte SHA-256)
MODELES = {
    "router_v2.pt": ("router_v2.pt", "0dde6280e9d79e7f526cfb2c2ea53d781efecc047c64a58365d4c8705ee0501d"),
    "thorax.pt": ("thorax/model.pt", "cd1e770fb2ee629d634c33139daac5629002e801291cb222524b34a0f33e6d37"),
    "os.pt": ("os/model.pt", "4557eaac2eaa4f201c97127d418eb6454e0a4151778d8414dbfb1c86ee7d1416"),
    "genou.pt": ("genou/model.pt", "c63c456c9acc6025f15a1bad58b485c8744ab564f8a247423eacf3d5cdb9c3e5"),
    "colonne.pt": ("colonne/model.pt", "bcde4c9e300203b1b0ca4b5339ed4cb5b40c7597168fb1a9b91494c1510284c2"),
    "dents.pt": ("dents/model.pt", "05b9d2320a5a1c518736303219d83d7bdce51857ac68a6b6474205d05196818f"),
}
RADIOS = ("radios-exemples.zip", "6028dbf1265656bbdd0977d6a0142f088944a9e5460ddaf0139fe828881e68bb")
COMPTES = {"medecin": "Radiologue de démonstration", "administrateur": "Administrateur de démonstration"}


def dire(texte: str) -> None:
    print(texte, flush=True)


def empreinte(chemin: Path) -> str:
    calcul = hashlib.sha256()
    with chemin.open("rb") as fichier:
        while bloc := fichier.read(1 << 20):
            calcul.update(bloc)
    return calcul.hexdigest()


def telecharger(nom: str, destination: Path, attendue: str) -> None:
    """Télécharge un fichier si besoin. Il n'est mis en place qu'une fois son empreinte vérifiée."""
    if destination.is_file() and empreinte(destination) == attendue:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    provisoire = destination.with_name(destination.name + ".partiel")
    for essai in range(1, ESSAIS + 1):
        try:
            with urllib.request.urlopen(f"{ADRESSE}/{nom}", timeout=60) as reponse, provisoire.open("wb") as sortie:
                while bloc := reponse.read(1 << 20):
                    sortie.write(bloc)
            if empreinte(provisoire) != attendue:
                raise OSError("fichier incomplet ou modifié")
            provisoire.replace(destination)
            return
        except OSError as erreur:  # URLError, coupure, délai dépassé
            provisoire.unlink(missing_ok=True)
            if essai == ESSAIS:
                raise
            dire(f"   Essai {essai} raté ({erreur}). Nouvel essai...")
            time.sleep(3 * essai)


def installer_modeles() -> None:
    for numero, (nom, (chemin, attendue)) in enumerate(MODELES.items(), 1):
        dire(f"[{numero}/{len(MODELES)}] Modèle {nom}")
        telecharger(nom, DOSSIER_MODELES / chemin, attendue)


def installer_radios() -> None:
    """Les images du site. Sans elles, l'application marche : le site affiche des cadres vides."""
    nom, attendue = RADIOS
    archive = DOSSIER_RADIOS / nom
    try:
        telecharger(nom, archive, attendue)
        with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as contenu:
            for membre in contenu.namelist():
                if membre.startswith("site/") and not membre.endswith("/"):
                    (DOSSIER_RADIOS / Path(membre).name).write_bytes(contenu.read(membre))
    except (OSError, zipfile.BadZipFile) as erreur:
        dire(f"Images du site non installées ({erreur}). L'application fonctionne quand même.")


def preparer_comptes() -> tuple[dict[str, str], str]:
    """Un radiologue et un administrateur, avec un nouveau mot de passe à chaque démarrage."""
    mot_de_passe = "-".join(secrets.token_hex(2) for _ in range(3))
    comptes = auth.lire_comptes()
    matricules = {}
    for role, nom in COMPTES.items():
        existant = next((m for m, c in comptes.items() if c["nom"] == nom and c["role"] == role), None)
        matricule = existant or auth.prochain_matricule(comptes, role)
        comptes[matricule] = {"nom": nom, "role": role, "mot_de_passe": auth.hacher(mot_de_passe), "actif": True}
        matricules[role] = matricule
    auth.ecrire_comptes(comptes)
    return matricules, mot_de_passe


def attendre_api(api: subprocess.Popen) -> bool:
    while api.poll() is None:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2):
                return True
        except OSError:
            time.sleep(1)
    return False


def main() -> int:
    dire("Préparation de l'application (le premier lancement télécharge environ 270 Mo de modèles).")
    try:
        installer_modeles()
    except OSError as erreur:
        dire(f"ERREUR : modèle impossible à télécharger ({erreur}).\n"
             "Vérifier la connexion Internet, puis relancer la même commande : ce qui est déjà téléchargé est gardé.")
        return 1
    installer_radios()
    matricules, mot_de_passe = preparer_comptes()

    dire("Chargement des modèles...")
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000",
                            "--no-access-log"])
    for numero in (signal.SIGTERM, signal.SIGINT):
        signal.signal(numero, lambda *_: api.terminate())
    if attendre_api(api):
        time.sleep(float(os.environ.get("DELAI_SITE", "10")))  # le site démarre juste après l'API
        port = os.environ.get("WEB_PORT", "8080")
        trait = "=" * 64
        dire(f"\n{trait}\n  L'APPLICATION EST PRÊTE\n\n"
             f"  Adresse        : http://localhost:{port}\n"
             f"  Radiologue     : {matricules['medecin']}\n"
             f"  Administrateur : {matricules['administrateur']}\n"
             f"  Mot de passe   : {mot_de_passe}   (le même pour les deux)\n\n"
             f"  Pour arrêter : Ctrl + C\n{trait}")
    return api.wait()


if __name__ == "__main__":
    sys.exit(main())
