"""Serveur de développement de l'application web, sans Docker.

    uvicorn app.main:app --port 8000      (dans un premier terminal)
    python web/serve.py                   (dans un second terminal, depuis la racine du dépôt)

Puis ouvrir http://localhost:8080. Il fait la même chose que nginx dans Docker :
- il sert les pages de web/ (404.html pour une adresse inconnue) ;
- il transmet /api/... à l'API, avec les cookies de session dans les deux sens ;
- il donne /journal/predictions.jsonl (logs/predictions.jsonl) seulement à une session valide,
  vérifiée par l'API (GET /auth/verifier) ;
- il envoie les mêmes en-têtes de sécurité que nginx.
Il n'utilise que la bibliothèque standard de Python.
"""
import argparse
import http.server
import urllib.error
import urllib.request
from pathlib import Path

DOSSIER_WEB = Path(__file__).resolve().parent
TAILLE_MAX = 16 * 1024 * 1024
EN_TETES_SECURITE = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; script-src 'self'; style-src 'self'; "
                               "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


class Gestionnaire(http.server.SimpleHTTPRequestHandler):
    api = "http://localhost:8000"
    journal = Path("logs/predictions.jsonl")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DOSSIER_WEB), **kwargs)

    def log_message(self, format, *args):
        pass  # pas de journal des requêtes dans le terminal

    def end_headers(self):
        for nom, valeur in EN_TETES_SECURITE.items():
            self.send_header(nom, valeur)
        super().end_headers()

    def do_GET(self):
        chemin = self.path.split("?")[0]
        if chemin.startswith("/api/"):
            return self.transmettre()
        if chemin == "/journal/predictions.jsonl":
            return self.envoyer_journal()
        if chemin.endswith(".py") or "__pycache__" in chemin:
            return self.page_introuvable()
        cible = Path(self.translate_path(chemin))
        if chemin != "/" and (not cible.exists() or cible.is_dir()):  # pas de liste de dossier
            return self.page_introuvable()
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self.transmettre()
        self.page_introuvable()

    def repondre(self, statut, contenu, type_contenu, en_tetes=()):
        self.send_response(statut)
        self.send_header("Content-Type", type_contenu)
        self.send_header("Content-Length", str(len(contenu)))
        self.send_header("Cache-Control", "no-store")
        for nom, valeur in en_tetes:
            self.send_header(nom, valeur)
        self.end_headers()
        self.wfile.write(contenu)

    def page_introuvable(self):
        self.repondre(404, (DOSSIER_WEB / "404.html").read_bytes(), "text/html; charset=utf-8")

    def requete_api(self, chemin, methode="GET", corps=None):
        requete = urllib.request.Request(self.api + chemin, data=corps, method=methode)
        for nom in ("Content-Type", "Cookie"):
            if self.headers.get(nom):
                requete.add_header(nom, self.headers[nom])
        try:
            with urllib.request.urlopen(requete, timeout=120) as reponse:
                return reponse.status, reponse.read(), reponse.headers
        except urllib.error.HTTPError as erreur:
            return erreur.code, erreur.read(), erreur.headers

    def transmettre(self):
        """Transmet la requête à l'API telle quelle (image en multipart, cookies compris)."""
        taille = int(self.headers.get("Content-Length") or 0)
        if taille > TAILLE_MAX:
            return self.repondre(413, b'{"detail": "Image trop lourde (max 15 Mo)."}', "application/json")
        corps = self.rfile.read(taille) if taille else None
        try:
            statut, contenu, en_tetes = self.requete_api(self.path[len("/api"):], self.command, corps)
        except urllib.error.URLError:
            return self.repondre(502, b'{"detail": "API injoignable."}', "application/json")
        cookies = [("Set-Cookie", v) for v in en_tetes.get_all("Set-Cookie") or []]
        self.repondre(statut, contenu, en_tetes.get("Content-Type") or "application/json", cookies)

    def envoyer_journal(self):
        try:
            statut, _, _ = self.requete_api("/auth/verifier")
        except urllib.error.URLError:
            return self.repondre(502, b"API injoignable.", "text/plain; charset=utf-8")
        if statut != 204:
            return self.repondre(401, b"Connexion requise.", "text/plain; charset=utf-8")
        if not self.journal.is_file():
            return self.repondre(404, b"Aucune prediction pour l'instant.", "text/plain; charset=utf-8")
        self.repondre(200, self.journal.read_bytes(), "text/plain; charset=utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--api", default="http://localhost:8000", help="adresse de l'API FastAPI")
    parser.add_argument("--journal", default="logs/predictions.jsonl")
    args = parser.parse_args(argv)
    Gestionnaire.api = args.api.rstrip("/")
    Gestionnaire.journal = Path(args.journal)
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Gestionnaire)
    print(f"Application web : http://localhost:{args.port}  (API : {Gestionnaire.api})")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
