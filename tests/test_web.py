"""Application web : le serveur de développement (web/serve.py), la configuration nginx et les pages.

Une fausse API remplace la vraie : ces tests n'ont besoin ni de PyTorch ni de modèle.
"""
import importlib.util
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
WEB = RACINE / "web"
PAGES = ["index.html", "accueil.html", "a-propos.html", "connexion.html", "espace.html", "404.html"]


def charger_serve():
    spec = importlib.util.spec_from_file_location("serve_web", WEB / "serve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FausseApi(BaseHTTPRequestHandler):
    """Session valide si le cookie session_xray vaut « bon » ; /predict renvoie ce qu'il reçoit."""

    def log_message(self, *args):
        pass

    def envoyer(self, statut, donnees=None, en_tetes=()):
        contenu = json.dumps(donnees).encode() if donnees is not None else b""
        self.send_response(statut)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(contenu)))
        for nom, valeur in en_tetes:
            self.send_header(nom, valeur)
        self.end_headers()
        self.wfile.write(contenu)

    def connecte(self):
        return "session_xray=bon" in (self.headers.get("Cookie") or "")

    def do_GET(self):
        if self.path == "/health":
            return self.envoyer(200, {"status": "ok"})
        if self.path == "/auth/verifier":
            return self.envoyer(204) if self.connecte() else self.envoyer(401, {"detail": "Connexion requise."})
        self.envoyer(404, {"detail": "Not Found"})

    def do_POST(self):
        taille = int(self.headers.get("Content-Length") or 0)
        corps = self.rfile.read(taille)
        if self.path == "/auth/connexion":
            return self.envoyer(200, {"identifiant": "dr.test"}, [("Set-Cookie", "session_xray=bon; HttpOnly; Path=/; SameSite=strict")])
        if not self.connecte():
            return self.envoyer(401, {"detail": "Connexion requise."})
        if self.path == "/predict" and b"radio.png" in corps:
            return self.envoyer(200, {"status": "ok", "recu": taille, "type": self.headers["Content-Type"]})
        self.envoyer(400, {"detail": "Fichier illisible : envoyer une image (png, jpg)."})


def demarrer(serveur):
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{serveur.server_address[1]}"


@pytest.fixture
def application(tmp_path):
    serve = charger_serve()
    api = ThreadingHTTPServer(("127.0.0.1", 0), FausseApi)
    serve.Gestionnaire.api = demarrer(api)
    serve.Gestionnaire.journal = tmp_path / "predictions.jsonl"
    web = ThreadingHTTPServer(("127.0.0.1", 0), serve.Gestionnaire)
    adresse = demarrer(web)
    yield adresse, serve.Gestionnaire.journal
    web.shutdown()
    api.shutdown()


def lire(url, cookie=None, **options):
    requete = urllib.request.Request(url, **options)
    if cookie:
        requete.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(requete, timeout=10) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read(), erreur.headers


def test_pages_et_fichiers_servis(application):
    adresse, _ = application
    for page in PAGES:
        statut, contenu, en_tetes = lire(f"{adresse}/{page}")
        assert statut == 200, page
        assert "script-src 'self'" in en_tetes["Content-Security-Policy"]
    for fichier in ["assets/css/site.css", "assets/js/commun.js", "assets/js/espace.js", "assets/js/accueil.js", "assets/js/rapport-pdf.js", "assets/js/connexion.js", "assets/polices/inter-400.woff2", "assets/polices/manrope-800.woff2", "assets/img/logo.svg", "assets/polices/jetbrains-mono-400.woff2"]:
        assert lire(f"{adresse}/{fichier}")[0] == 200, fichier


def test_adresse_inconnue_et_dossiers(application):
    adresse, _ = application
    for chemin in ["/nexiste-pas.html", "/assets/", "/serve.py"]:
        statut, contenu, _ = lire(adresse + chemin)
        assert statut == 404 and b"Cette page n'existe pas" in contenu, chemin


def test_connexion_transmet_le_cookie(application):
    adresse, _ = application
    statut, _, en_tetes = lire(f"{adresse}/api/auth/connexion", data=b"{}", method="POST",
                               headers={"Content-Type": "application/json"})
    assert statut == 200 and "session_xray=bon" in en_tetes["Set-Cookie"]


def test_image_envoyee_avec_la_session(application):
    adresse, _ = application
    bord = "----limite"
    corps = (f"--{bord}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"radio.png\"\r\n"
             f"Content-Type: image/png\r\n\r\n").encode() + b"\x89PNG..." + f"\r\n--{bord}--\r\n".encode()
    options = {"data": corps, "method": "POST", "headers": {"Content-Type": f"multipart/form-data; boundary={bord}"}}
    assert lire(f"{adresse}/api/predict", **options)[0] == 401  # sans session
    statut, contenu, _ = lire(f"{adresse}/api/predict", cookie="session_xray=bon", **options)
    reponse = json.loads(contenu)
    assert statut == 200 and reponse["recu"] == len(corps) and bord in reponse["type"]


def test_journal_reserve_aux_sessions(application):
    adresse, journal = application
    journal.write_bytes(b'{"status": "ok"}\n')  # en binaire : write_text écrirait \r\n sous Windows
    assert lire(f"{adresse}/journal/predictions.jsonl")[0] == 401
    assert lire(f"{adresse}/journal/predictions.jsonl", cookie="session_xray=mauvais")[0] == 401
    statut, contenu, _ = lire(f"{adresse}/journal/predictions.jsonl", cookie="session_xray=bon")
    assert (statut, contenu) == (200, b'{"status": "ok"}\n')


def test_api_absente(tmp_path):
    serve = charger_serve()
    serve.Gestionnaire.api = "http://127.0.0.1:9"   # port fermé
    serve.Gestionnaire.journal = tmp_path / "absent.jsonl"
    web = ThreadingHTTPServer(("127.0.0.1", 0), serve.Gestionnaire)
    adresse = demarrer(web)
    statut, contenu, _ = lire(adresse + "/api/health")
    web.shutdown()
    assert statut == 502 and "injoignable" in json.loads(contenu)["detail"]


def test_pages_sans_script_ni_style_en_ligne():
    """La politique de sécurité interdit le code en ligne : tout doit être dans assets/."""
    for page in PAGES:
        html = (WEB / page).read_text(encoding="utf-8")
        assert "style=" not in html, page
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), page
        assert not re.search(r"\son[a-z]+=", html), page
        assert '<html lang="fr">' in html, page


def test_configuration_nginx_et_docker():
    nginx = (WEB / "nginx.conf").read_text(encoding="utf-8")
    assert "proxy_pass http://api:8000/;" in nginx
    assert "auth_request /_verifier_session;" in nginx
    assert "proxy_pass http://api:8000/auth/verifier;" in nginx
    assert "alias /srv/logs/predictions.jsonl;" in nginx
    assert "client_max_body_size 16m;" in nginx
    assert "Content-Security-Policy" in nginx
    compose = (RACINE / "docker-compose.yml").read_text(encoding="utf-8")
    assert "./web" in compose and "./logs:/srv/logs:ro" in compose and "./comptes:/srv/comptes" in compose
