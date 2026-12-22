"""Connexion du personnel médical : comptes, mots de passe hachés et sessions.

- Les comptes sont dans un fichier JSON hors de Git (COMPTES_PATH, par défaut comptes/comptes.json).
  Seul le hachage scrypt du mot de passe y est écrit, avec un sel propre à chaque compte.
- Une connexion réussie donne un jeton aléatoire, envoyé dans un cookie HttpOnly (illisible par le
  JavaScript de la page) et SameSite=Strict (jamais envoyé depuis un autre site). Il expire après 8 heures.
- Les sessions sont gardées en mémoire : redémarrer l'API déconnecte tout le monde.
- Après 5 échecs en 15 minutes, un matricule est bloqué 15 minutes.

Chaque compte a un matricule, donné automatiquement à sa création : RAD-0001, RAD-0002… pour les
radiologues, ADM-0001… pour les administrateurs. On se connecte avec ce matricule et le mot de passe.

Créer un compte (le mot de passe est demandé au clavier, jamais en argument) :
    python -m app.auth ajouter --nom "Dr Ahmed Ali" --role medecin          -> RAD-0001
    python -m app.auth ajouter --nom "Administrateur" --role administrateur  -> ADM-0001
    MOT_DE_PASSE_ADMIN=... python -m app.auth ajouter --nom "Administrateur" --role administrateur --mot-de-passe-env MOT_DE_PASSE_ADMIN
                       (sans terminal, pour un service : le mot de passe vient d'une variable d'environnement)
    python -m app.auth liste
    python -m app.auth mot-de-passe RAD-0001
    python -m app.auth desactiver RAD-0001
    python -m app.auth migrer        (anciens comptes à identifiant libre -> matricules)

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
PREFIXES = {"medecin": "RAD", "administrateur": "ADM"}   # radiologue / administrateur
FORMAT_MATRICULE = re.compile(r"^(RAD|ADM)-\d{4}$")


def normaliser(matricule: str) -> str:
    return (matricule or "").strip().upper()


def prochain_matricule(comptes: dict, role: str) -> str:
    """Le matricule suivant pour ce rôle : RAD-0001, RAD-0002… ou ADM-0001…"""
    prefixe = PREFIXES[role]
    numeros = [int(m[4:]) for m in comptes if FORMAT_MATRICULE.match(m) and m.startswith(prefixe)]
    return f"{prefixe}-{max(numeros, default=0) + 1:04d}"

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
    """Vérifie le matricule et le mot de passe ; renvoie (jeton, profil) ou lève HTTPException."""
    identifiant = normaliser(identifiant)
    maintenant = time.time()
    with _verrou:
        if _trop_d_echecs(identifiant, maintenant):
            raise HTTPException(429, "Trop d'essais pour ce matricule : réessayer dans 15 minutes.")
    compte = lire_comptes().get(identifiant)
    correct = mot_de_passe_valide(mot_de_passe, compte["mot_de_passe"] if compte else _HACHAGE_FICTIF)
    if not (compte and correct and compte.get("actif", True)):
        with _verrou:
            _echecs.setdefault(identifiant, []).append(maintenant)
        raise HTTPException(401, "Matricule ou mot de passe incorrect.")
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
    """Le matricule n'est pas choisi : il est donné selon le rôle (RAD-… ou ADM-…)."""
    nom: str
    role: str = "medecin"
    mot_de_passe: str


class NouveauMotDePasse(BaseModel):
    mot_de_passe: str


def _verifier_mot_de_passe(mot_de_passe: str) -> None:
    if len(mot_de_passe) < LONGUEUR_MIN:
        raise HTTPException(400, f"Mot de passe trop court : {LONGUEUR_MIN} caractères au moins.")


def _compte_existant(comptes: dict, identifiant: str) -> dict:
    identifiant = normaliser(identifiant)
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
    if nouveau.role not in ROLES:
        raise HTTPException(400, "Rôle inconnu : medecin ou administrateur.")
    if not nouveau.nom.strip():
        raise HTTPException(400, "Le nom affiché est obligatoire.")
    _verifier_mot_de_passe(nouveau.mot_de_passe)
    with _verrou:  # deux créations en même temps n'obtiennent pas le même matricule
        comptes = lire_comptes()
        identifiant = prochain_matricule(comptes, nouveau.role)
        comptes[identifiant] = {"nom": nouveau.nom.strip(), "role": nouveau.role,
                                "mot_de_passe": hacher(nouveau.mot_de_passe), "actif": True}
        ecrire_comptes(comptes)
    return {"identifiant": identifiant, "nom": nouveau.nom.strip(), "role": nouveau.role, "actif": True}


@routeur_auth.post("/comptes/{identifiant}/desactiver")
def desactiver_compte(identifiant: str, administrateur: dict | None = Depends(exiger_administrateur)):
    identifiant = normaliser(identifiant)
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
    identifiant = normaliser(identifiant)
    comptes = lire_comptes()
    _compte_existant(comptes, identifiant)["actif"] = True
    ecrire_comptes(comptes)
    with _verrou:
        _echecs.pop(identifiant, None)
    return {"identifiant": identifiant, "actif": True}


@routeur_auth.post("/comptes/{identifiant}/mot-de-passe", dependencies=[Depends(exiger_administrateur)])
def changer_mot_de_passe(identifiant: str, nouveau: NouveauMotDePasse):
    """Mot de passe provisoire donné par l'administrateur, à transmettre en personne."""
    identifiant = normaliser(identifiant)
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


def _mot_de_passe_depuis_variable(nom_variable: str) -> str | None:
    """Mot de passe lu dans une variable d'environnement (secret d'un service), jamais affiché.

    Renvoie None, après avoir écrit un message qui ne contient pas le mot de passe, s'il manque ou s'il est trop court.
    """
    valeur = os.environ.get(nom_variable, "")
    if not valeur:
        print(f"Variable {nom_variable} absente ou vide : le mot de passe doit être donné par cette variable.")
        return None
    if len(valeur) < LONGUEUR_MIN:
        print(f"Le mot de passe de la variable {nom_variable} est trop court : {LONGUEUR_MIN} caractères au moins.")
        return None
    return valeur


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.auth", description="Gérer les comptes du personnel médical.")
    actions = parser.add_subparsers(dest="action", required=True)
    ajouter = actions.add_parser("ajouter", help="créer un compte (le matricule est donné selon le rôle)")
    ajouter.add_argument("--nom", required=True, help='nom affiché, par exemple "Dr Ahmed Ali"')
    ajouter.add_argument("--role", choices=ROLES, default="medecin")
    ajouter.add_argument("--mot-de-passe-env", metavar="VARIABLE",
                         help="lire le mot de passe dans cette variable d'environnement, sans le demander au clavier "
                              "(pour un service sans terminal ; jamais en argument de la commande)")
    actions.add_parser("migrer", help="donner un matricule aux anciens comptes à identifiant libre")
    actions.add_parser("liste", help="lister les comptes")
    changer = actions.add_parser("mot-de-passe", help="changer un mot de passe")
    changer.add_argument("identifiant", metavar="matricule")
    desactiver = actions.add_parser("desactiver", help="retirer l'accès sans effacer le compte")
    desactiver.add_argument("identifiant", metavar="matricule")
    args = parser.parse_args(argv)

    comptes = lire_comptes()
    identifiant = normaliser(getattr(args, "identifiant", ""))
    if args.action == "liste":
        for ident, c in sorted(comptes.items()):
            print(f"{ident:20} {c['role']:15} {'actif' if c.get('actif', True) else 'désactivé':10} {c['nom']}")
        return 0
    if args.action == "migrer":
        anciens = [i for i in sorted(comptes) if not FORMAT_MATRICULE.match(i)]
        for ancien in anciens:
            compte = comptes.pop(ancien)
            nouveau = prochain_matricule(comptes, compte["role"])
            comptes[nouveau] = compte
            print(f"{ancien:20} -> {nouveau}   {compte['nom']}")
        if not anciens:
            print("Rien à migrer : tous les comptes ont déjà un matricule.")
            return 0
        print("Donner son matricule à chaque personne : il remplace l'ancien identifiant pour se connecter.")
    elif args.action == "ajouter":
        if args.mot_de_passe_env:
            mot_de_passe = _mot_de_passe_depuis_variable(args.mot_de_passe_env)
            if mot_de_passe is None:
                return 1
        else:
            mot_de_passe = _demander_mot_de_passe()
        identifiant = prochain_matricule(comptes, args.role)
        comptes[identifiant] = {"nom": args.nom.strip(), "role": args.role,
                                "mot_de_passe": hacher(mot_de_passe), "actif": True}
        print(f"Compte créé. Matricule : {identifiant} (à donner à {args.nom.strip()}).")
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
