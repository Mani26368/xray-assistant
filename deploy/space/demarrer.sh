#!/usr/bin/env bash
# Démarrage du Space : modèles, comptes de démonstration, API (127.0.0.1:8000) puis nginx (port 7860).
# Aucun secret n'est affiché ni écrit dans un fichier : seuls les NOMS des variables manquantes sont cités.
#
# Secrets du Space : HF_TOKEN, MODELES_REPO, MOT_DE_PASSE_ADMIN, MOT_DE_PASSE_RADIOLOGUE.
# Essai local seulement : MODELES_FACTICES=1 saute le téléchargement et utilise modules.yaml (faux modèles).
set -uo pipefail
cd "$(dirname "$0")/../.."          # racine du dépôt

info() { echo "[space] $*"; }
erreur() { echo "ERREUR : $*" >&2; exit 1; }

# ---- 1. Réglages ----
export AUTH_REQUISE="${AUTH_REQUISE:-1}"
[ "$AUTH_REQUISE" = "1" ] || erreur "AUTH_REQUISE doit valoir 1 : la connexion ne se coupe jamais sur un Space."
export COOKIE_SECURE="${COOKIE_SECURE:-1}"
FACTICES="${MODELES_FACTICES:-0}"
# Hugging Face définit SPACE_ID dans un Space : de faux modèles n'y ont rien à faire.
if [ "$FACTICES" = "1" ] && [ -n "${SPACE_ID:-}" ]; then
    erreur "MODELES_FACTICES=1 est refusé sur un Space (SPACE_ID est défini) : retirer cette variable des réglages du Space."
fi
if [ "$FACTICES" = "1" ]; then
    export MODULES_CONFIG=modules.yaml
    info "MODE FACTICE : aucun vrai modèle (essai local seulement)."
else
    export MODULES_CONFIG="${MODULES_CONFIG:-modules.torch.yaml}"
fi
[ -f "$MODULES_CONFIG" ] || erreur "fichier de configuration introuvable : $MODULES_CONFIG"

# ---- 2. Secrets : on vérifie qu'ils existent, sans jamais les afficher ----
requis="MOT_DE_PASSE_ADMIN MOT_DE_PASSE_RADIOLOGUE"
[ "$FACTICES" = "1" ] || requis="HF_TOKEN MODELES_REPO $requis"
absents=""
for nom in $requis; do
    [ -n "${!nom:-}" ] || absents="$absents $nom"
done
[ -z "$absents" ] || erreur "secret(s) absent(s) :$absents. À ajouter dans les réglages du Space (Settings, Variables and secrets)."

# ---- 3. Modèles ----
if [ "$FACTICES" != "1" ]; then
    chemins=$(grep -E '^[[:space:]]+path:' "$MODULES_CONFIG" | sed -E 's/^[[:space:]]*path:[[:space:]]*([^[:space:]#]+).*/\1/')
    manquants=""
    for chemin in $chemins; do [ -f "$chemin" ] || manquants="$manquants $chemin"; done
    if [ -n "$manquants" ]; then
        info "Téléchargement des modèles depuis le dépôt privé ${MODELES_REPO}"
        python deploy/space/telecharger_modeles.py || exit 1
        manquants=""
        for chemin in $chemins; do [ -f "$chemin" ] || manquants="$manquants $chemin"; done
        [ -z "$manquants" ] || erreur "modèle(s) manquant(s) dans le dépôt ${MODELES_REPO} :$manquants (il doit contenir la même arborescence que le dossier models/)."
    fi
    info "Modèles présents : $(echo "$chemins" | wc -w) fichier(s)."
fi

# ---- 4. Comptes de démonstration (au premier démarrage : le disque est effacé à chaque redémarrage) ----
if [ ! -s comptes/comptes.json ]; then
    python -m app.auth ajouter --nom "Administrateur de la démonstration" --role administrateur \
        --mot-de-passe-env MOT_DE_PASSE_ADMIN || erreur "création du compte administrateur impossible (voir le message ci-dessus)."
    python -m app.auth ajouter --nom "Radiologue de la démonstration" --role medecin \
        --mot-de-passe-env MOT_DE_PASSE_RADIOLOGUE || erreur "création du compte radiologue impossible (voir le message ci-dessus)."
else
    info "Comptes déjà présents."
fi

# ---- 5. Radiographies décoratives ----
if [ "$(cat radios.statut 2>/dev/null || echo absentes)" = "installees" ]; then
    info "Radiographies décoratives installées (crédits : web/assets/radios/credits.json, page « À propos »)."
else
    info "ATTENTION : radiographies décoratives non installées (Wikimedia Commons était injoignable à la construction). Le site affiche « Radiographie non installée »."
fi

# ---- 6. API puis nginx ----
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
api=$!
info "Attente de l'API (chargement des modèles)..."
pret=0
for _ in $(seq 1 300); do
    kill -0 "$api" 2>/dev/null || erreur "l'API s'est arrêtée au démarrage (voir les messages ci-dessus : un modèle illisible ?)."
    if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" 2>/dev/null; then
        pret=1; break
    fi
    sleep 2
done
[ "$pret" = "1" ] || { kill "$api" 2>/dev/null; erreur "l'API ne répond pas sur /health après 10 minutes."; }
info "API prête. Lancement du site sur le port 7860."

nginx -e /dev/stderr -g 'daemon off;' &
nginx_pid=$!
trap 'kill "$api" "$nginx_pid" 2>/dev/null' TERM INT
wait -n
code=$?
echo "ERREUR : l'API ou nginx s'est arrêté (code $code)." >&2
kill "$api" "$nginx_pid" 2>/dev/null
exit "$code"
