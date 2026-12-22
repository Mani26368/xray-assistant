"""Connexion du personnel médical : comptes, mots de passe hachés et sessions.

- Les comptes sont dans un fichier JSON hors de Git (COMPTES_PATH, par défaut comptes/comptes.json).
  Seul le hachage scrypt du mot de passe y est écrit, avec un sel propre à chaque compte.
- Une connexion réussie donne un jeton aléatoire, envoyé dans un cookie HttpOnly (illisible par le
  JavaScript de la page) et SameSite=Strict (jamais envoyé depuis un autre site). Il expire après 8 heures.
- Les sessions sont gardées en mémoire : redémarrer l'API déconnecte tout le monde.
- Après 5 échecs en 15 minutes, un identifiant est bloqué 15 minutes.

Créer un compte (le mot de passe est demandé au clavier, jamais en argument) :
    python -m app.auth ajouter dr.ahmed --nom "Dr Ahmed Ali" --role medecin
    python -m app.auth liste
    python -m app.auth mot-de-passe dr.ahmed
    python -m app.auth desactiver dr.ahmed

Un administrateur peut aussi le faire depuis l'espace médecin (routes /auth/comptes).

AUTH_REQUISE=0 coupe la connexion. Il ne sert qu'aux tests : ne jamais le mettre en démonstration.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel

COMPTES_PATH = Path(os.environ.get("COMPTES_PATH", "comptes/comptes.json"))
AUTH_REQUISE = os.environ.get("AUTH_REQUISE", "1") != "0"
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"  # à mettre à 1 derrière HTTPS

NOM_COOKIE = "session_xray"
DUREE_SESSION = 8 * 3600
MAX_ECHECS = 5
FENETRE_ECHECS = 15 * 60
LONGUEUR_MIN = 10
ROLES = ("medecin", "administrateur")
SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
FORMAT_IDENTIFIANT = re.compile(r"^[a-z0-9][a-z0-9._-]{2,39}$")

_sessions: dict[str, dict] = {}
_echecs: dict[str, list[float]] = {}
_verrou = Lock()


# ---------- mots de passe et comptes ----------

def hacher(mot_de_passe: str) -> str:
    sel = secrets.token_bytes(16)
    empreinte = hashlib.scrypt(mot_de_passe.encode("utf-8"), salt=sel, **SCRYPT)
    return f"scrypt${sel.hex()}${empreinte.hex()}"


def mot_de_passe_valide(mot_de_passe: str, stocke: str) -> bool:
    try:
        _, sel, empreinte = stocke.split("$")
        calcul = hashlib.scrypt(mot_de_passe.encode("utf-8"), salt=bytes.fromhex(sel), **SCRYPT)
    except ValueError:
        return False
    return hmac.compare_digest(calcul.hex(), empreinte)


# Hachage de référence : un identifiant inconnu prend le même temps qu'un mauvais mot de passe.
_HACHAGE_FICTIF = hacher(secrets.token_urlsafe(16))


def lire_comptes() -> dict:
    if not COMPTES_PATH.is_file():
        return {}
    return json.loads(COMPTES_PATH.read_text(encoding="utf-8"))


def ecrire_comptes(comptes: dict) -> None:
    COMPTES_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporaire = COMPTES_PATH.with_suffix(".tmp")
    temporaire.write_text(json.dumps(comptes, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(temporaire, 0o600)  # lisible seulement par son propriétaire
    temporaire.replace(COMPTES_PATH)


def profil(identifiant: str, compte: dict) -> dict:
    return {"identifiant": identifiant, "nom": compte["nom"], "role": compte["role"]}


# ---------- sessions ----------

def _trop_d_echecs(identifiant: str, maintenant: float) -> bool:
    recents = [t for t in _echecs.get(identifiant, []) if maintenant - t < FENETRE_ECHECS]
    _echecs[identifiant] = recents
    return len(recents) >= MAX_ECHECS


def ouvrir_session(identifiant: str, mot_de_passe: str) -> tuple[str, dict]:
    """Vérifie l'identifiant et le mot de passe ; renvoie (jeton, profil) ou lève HTTPException."""
    identifiant = identifiant.strip().lower()
    maintenant = time.time()
    with _verrou:
        if _trop_d_echecs(identifiant, maintenant):
            raise HTTPException(429, "Trop d'essais pour cet identifiant : réessayer dans 15 minutes.")
    compte = lire_comptes().get(identifiant)
    correct = mot_de_passe_valide(mot_de_passe, compte["mot_de_passe"] if compte else _HACHAGE_FICTIF)
    if not (compte and correct and compte.get("actif", True)):
        with _verrou:
            _echecs.setdefault(identifiant, []).append(maintenant)
        raise HTTPException(401, "Identifiant ou mot de passe incorrect.")
    jeton = secrets.token_urlsafe(32)
    utilisateur = profil(identifiant, compte)
    with _verrou:
        _echecs.pop(identifiant, None)
        _sessions[jeton] = {**utilisateur, "expire": maintenant + DUREE_SESSION}
    return jeton, utilisateur


def session(jeton: str | None) -> dict | None:
    if not jeton:
        return None
    with _verrou:
        donnees = _sessions.get(jeton)
        if donnees and donnees["expire"] < time.time():
            del _sessions[jeton]
            donnees = None
    if donnees is None:
        return None
    # Un compte désactivé perd l'accès tout de suite, même avec une session ouverte.
    compte = lire_comptes().get(donnees["identifiant"])
    if not compte or not compte.get("actif", True):
        return None
    return {k: v for k, v in donnees.items() if k != "expire"}


# ---------- dépendances FastAPI ----------

def exiger_connexion(session_xray: str | None = Cookie(default=None)) -> dict | None:
    """Refuse la requête (401) sans session valide. Renvoie None quand la connexion est coupée."""
    if not AUTH_REQUISE:
        return None
    utilisateur = session(session_xray)
    if utilisateur is None:
        raise HTTPException(401, "Connexion requise.")
    return utilisateur


def exiger_administrateur(utilisateur: dict | None = Depends(exiger_connexion)) -> dict | None:
    if AUTH_REQUISE and utilisateur["role"] != "administrateur":
        raise HTTPException(403, "Réservé aux administrateurs.")
    return utilisateur


# ---------- routes ----------

class Identifiants(BaseModel):
    identifiant: str
    mot_de_passe: str


routeur_auth = APIRouter(prefix="/auth", tags=["connexion"])


@routeur_auth.post("/connexion")
def connexion(identifiants: Identifiants, response: Response):
    jeton, utilisateur = ouvrir_session(identifiants.identifiant, identifiants.mot_de_passe)
    response.set_cookie(NOM_COOKIE, jeton, max_age=DUREE_SESSION, httponly=True,
                        samesite="strict", secure=COOKIE_SECURE, path="/")
    return utilisateur


@routeur_auth.post("/deconnexion")
def deconnexion(response: Response, session_xray: str | None = Cookie(default=None)):
    if session_xray:
        with _verrou:
            _sessions.pop(session_xray, None)
    response.delete_cookie(NOM_COOKIE, path="/")
    return {"status": "deconnecte"}


@routeur_auth.get("/moi")
def moi(utilisateur: dict | None = Depends(exiger_connexion)):
    if utilisateur is None:
        return {"identifiant": None, "nom": "Mode test (connexion coupée)", "role": "administrateur"}
    return utilisateur


@routeur_auth.get("/verifier", status_code=204, dependencies=[Depends(exiger_connexion)])
def verifier():
    """Pour nginx (auth_request) : 204 si la session est valide, 401 sinon."""
    return Response(status_code=204)


# ---------- gestion des comptes depuis l'interface (administrateurs) ----------

class NouveauCompte(BaseModel):
    identifiant: str
    nom: str
    role: str = "medecin"
    mot_de_passe: str


class NouveauMotDePasse(BaseModel):
    mot_de_passe: str


def _verifier_mot_de_passe(mot_de_passe: str) -> None:
    if len(mot_de_passe) < LONGUEUR_MIN:
        raise HTTPException(400, f"Mot de passe trop court : {LONGUEUR_MIN} caractères au moins.")


def _compte_existant(comptes: dict, identifiant: str) -> dict:
    if identifiant not in comptes:
        raise HTTPException(404, f"Aucun compte {identifiant}.")
    return comptes[identifiant]


@routeur_auth.get("/comptes", dependencies=[Depends(exiger_administrateur)])
def lister_comptes():
    """Les comptes, sans les hachages des mots de passe."""
    return [{"identifiant": i, "nom": c["nom"], "role": c["role"], "actif": c.get("actif", True)}
            for i, c in sorted(lire_comptes().items())]


@routeur_auth.post("/comptes", status_code=201, dependencies=[Depends(exiger_administrateur)])
def creer_compte(nouveau: NouveauCompte):
    identifiant = nouveau.identifiant.strip().lower()
    if not FORMAT_IDENTIFIANT.match(identifiant):
        raise HTTPException(400, "Identifiant : 3 à 40 caractères, lettres minuscules, chiffres, point, tiret ou tiret bas.")
    if nouveau.role not in ROLES:
        raise HTTPException(400, "Rôle inconnu : medecin ou administrateur.")
    if not nouveau.nom.strip():
        raise HTTPException(400, "Le nom affiché est obligatoire.")
    _verifier_mot_de_passe(nouveau.mot_de_passe)
    comptes = lire_comptes()
    if identifiant in comptes:
        raise HTTPException(409, f"Le compte {identifiant} existe déjà.")
    comptes[identifiant] = {"nom": nouveau.nom.strip(), "role": nouveau.role,
                            "mot_de_passe": hacher(nouveau.mot_de_passe), "actif": True}
    ecrire_comptes(comptes)
    return {"identifiant": identifiant, "nom": nouveau.nom.strip(), "role": nouveau.role, "actif": True}


@routeur_auth.post("/comptes/{identifiant}/desactiver")
def desactiver_compte(identifiant: str, administrateur: dict | None = Depends(exiger_administrateur)):
    if administrateur and administrateur["identifiant"] == identifiant:
        raise HTTPException(400, "Impossible de désactiver son propre compte.")
    comptes = lire_comptes()
    _compte_existant(comptes, identifiant)["actif"] = False
    ecrire_comptes(comptes)
    with _verrou:  # ses sessions ouvertes sont fermées tout de suite
        for jeton in [j for j, d in _sessions.items() if d["identifiant"] == identifiant]:
            del _sessions[jeton]
    return {"identifiant": identifiant, "actif": False}


@routeur_auth.post("/comptes/{identifiant}/activer", dependencies=[Depends(exiger_administrateur)])
def activer_compte(identifiant: str):
    comptes = lire_comptes()
    _compte_existant(comptes, identifiant)["actif"] = True
    ecrire_comptes(comptes)
    with _verrou:
        _echecs.pop(identifiant, None)
    return {"identifiant": identifiant, "actif": True}


@routeur_auth.post("/comptes/{identifiant}/mot-de-passe", dependencies=[Depends(exiger_administrateur)])
def changer_mot_de_passe(identifiant: str, nouveau: NouveauMotDePasse):
    """Mot de passe provisoire donné par l'administrateur, à transmettre en personne."""
    _verifier_mot_de_passe(nouveau.mot_de_passe)
    comptes = lire_comptes()
    _compte_existant(comptes, identifiant)["mot_de_passe"] = hacher(nouveau.mot_de_passe)
    ecrire_comptes(comptes)
    with _verrou:
        _echecs.pop(identifiant, None)
    return {"identifiant": identifiant, "status": "mot de passe changé"}


# ---------- gestion des comptes en ligne de commande ----------

def _demander_mot_de_passe() -> str:
    while True:
        premier = getpass.getpass(f"Mot de passe ({LONGUEUR_MIN} caractères au moins) : ")
        if len(premier) < LONGUEUR_MIN:
            print(f"Trop court : {LONGUEUR_MIN} caractères au moins.")
            continue
        if premier != getpass.getpass("Le retaper : "):
            print("Les deux mots de passe sont différents.")
            continue
        return premier


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.auth", description="Gérer les comptes du personnel médical.")
    actions = parser.add_subparsers(dest="action", required=True)
    ajouter = actions.add_parser("ajouter", help="créer un compte")
    ajouter.add_argument("identifiant")
    ajouter.add_argument("--nom", required=True, help='nom affiché, par exemple "Dr Ahmed Ali"')
    ajouter.add_argument("--role", choices=ROLES, default="medecin")
    actions.add_parser("liste", help="lister les comptes")
    changer = actions.add_parser("mot-de-passe", help="changer un mot de passe")
    changer.add_argument("identifiant")
    desactiver = actions.add_parser("desactiver", help="retirer l'accès sans effacer le compte")
    desactiver.add_argument("identifiant")
    args = parser.parse_args(argv)

    comptes = lire_comptes()
    identifiant = getattr(args, "identifiant", "").strip().lower()
    if args.action == "liste":
        for ident, c in sorted(comptes.items()):
            print(f"{ident:20} {c['role']:15} {'actif' if c.get('actif', True) else 'désactivé':10} {c['nom']}")
        return 0
    if args.action == "ajouter":
        if not FORMAT_IDENTIFIANT.match(identifiant):
            print("Identifiant : 3 à 40 caractères, lettres minuscules, chiffres, point, tiret ou tiret bas.")
            return 1
        if identifiant in comptes:
            print(f"Le compte {identifiant} existe déjà.")
            return 1
        comptes[identifiant] = {"nom": args.nom.strip(), "role": args.role,
                                "mot_de_passe": hacher(_demander_mot_de_passe()), "actif": True}
    elif identifiant not in comptes:
        print(f"Aucun compte {identifiant}.")
        return 1
    elif args.action == "mot-de-passe":
        comptes[identifiant]["mot_de_passe"] = hacher(_demander_mot_de_passe())
        comptes[identifiant]["actif"] = True
    elif args.action == "desactiver":
        comptes[identifiant]["actif"] = False
    ecrire_comptes(comptes)
    print(f"Fait. Comptes enregistrés dans {COMPTES_PATH}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
