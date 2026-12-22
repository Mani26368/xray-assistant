"""Les tests de l'API existants envoient des requêtes sans se connecter : on coupe la connexion pour eux.

tests/test_auth.py la remet en marche pour vérifier qu'elle protège bien l'API.
Cette variable ne sert qu'aux tests (voir app/auth.py).
"""
import os

os.environ.setdefault("AUTH_REQUISE", "0")
