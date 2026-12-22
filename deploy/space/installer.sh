#!/usr/bin/env bash
# Installe l'application dans l'image du Space. Exécuté en root pendant la construction, depuis le dépôt
# déjà présent dans /home/user/app (copié par Dockerfile.space, ou cloné par le Dockerfile du Space).
#
# Variable : REQUIREMENTS = liste de dépendances Python (par défaut avec PyTorch CPU ; un essai local
# peut passer requirements.txt pour une image légère, avec de faux modèles).
set -euo pipefail

APP=/home/user/app
HTML=/usr/share/nginx/html
cd "$APP"

echo "[installation] nginx et utilisateur 1000"
apt-get update
apt-get install -y --no-install-recommends nginx ca-certificates
rm -rf /var/lib/apt/lists/*
id -u user >/dev/null 2>&1 || useradd -m -u 1000 user

echo "[installation] dépendances Python"
pip install --no-cache-dir --timeout 120 --retries 5 -r "${REQUIREMENTS:-requirements-api-torch.txt}"
pip install --no-cache-dir huggingface_hub

# Radiographies décoratives du site : le script vérifie les licences (domaine public, CC0, CC BY, CC BY-SA) et
# écrit credits.json, affiché par la page « À propos ». Si Wikimedia Commons est injoignable, la construction
# continue : sans image, le site garde ses cadres « Radiographie non installée ». Jamais dans Git.
echo "[installation] radiographies décoratives (Wikimedia Commons)"
if timeout 600 python scripts/images_site.py --source commons \
        && [ "$(find web/assets/radios -maxdepth 1 -name '*.jpg' | wc -l)" -gt 0 ]; then
    echo "installees" > radios.statut
else
    echo "ATTENTION : aucune radiographie décorative installée (Commons injoignable ?). La construction continue."
    rm -rf web/assets/radios
    echo "absentes" > radios.statut
fi

echo "[installation] site"
mkdir -p "$HTML"
rm -rf "${HTML:?}"/*
cp web/*.html "$HTML"/
cp -r web/assets "$HTML"/
cp deploy/space/bandeau.css "$HTML/assets/css/bandeau-space.css"
chmod -R a+rX "$HTML"

echo "[installation] nginx"
# Le bloc « server » vient de web/nginx.conf : seuls le port et l'adresse de l'API changent.
sed -e 's/listen 80;/listen 7860;/' \
    -e 's#proxy_pass http://api:8000/;#proxy_pass http://127.0.0.1:8000/;#' \
    web/nginx.conf > /etc/nginx/xray-site.conf
grep -q 'listen 7860;' /etc/nginx/xray-site.conf || { echo "ERREUR : le port n'a pas été remplacé dans web/nginx.conf" >&2; exit 1; }
grep -q 'proxy_pass http://127.0.0.1:8000/;' /etc/nginx/xray-site.conf || { echo "ERREUR : l'adresse de l'API n'a pas été remplacée dans web/nginx.conf" >&2; exit 1; }
if grep -v '^[[:space:]]*#' /etc/nginx/xray-site.conf | grep -q 'api:8000'; then echo "ERREUR : il reste une adresse « api:8000 » hors commentaire" >&2; exit 1; fi
cp deploy/space/nginx.conf /etc/nginx/nginx.conf
nginx -t -e /dev/stderr
rm -rf /tmp/nginx-* /tmp/nginx.pid     # le test les crée en root ; nginx doit pouvoir les créer en utilisateur 1000

echo "[installation] dossiers inscriptibles et modèles"
mkdir -p logs comptes models_v2
chown -R 1000:1000 logs comptes models_v2
ln -sfn models_v2 models               # modules.torch.yaml lit models/... : les modèles téléchargés vont dans models_v2/
chmod +x deploy/space/demarrer.sh
echo "[installation] terminé"
