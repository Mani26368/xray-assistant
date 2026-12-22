# Application web

Le site de l'assistant et l'espace médecin, en HTML, CSS et JavaScript sans framework, servis par
nginx sur le port 8080. L'interface Streamlit (port 8501) reste disponible pour le développement.

Démonstration technique, non clinique. Le médecin garde la décision.

## Lancer

**1. Créer le premier compte administrateur** (une seule fois). Sans compte, personne ne peut se
connecter : ce premier compte se crée en ligne de commande, sur la machine qui fait tourner l'API.
Le mot de passe est demandé au clavier, jamais écrit dans une commande ; 10 caractères au moins.

```bash
# Avec Docker (lancer d'abord docker compose up -d, l'API doit tourner) :
docker compose exec api python -m app.auth ajouter --nom "Administrateur du service" --role administrateur

# Sans Docker, depuis la racine du dépôt :
python -m app.auth ajouter --nom "Administrateur du service" --role administrateur
```

La commande affiche le **matricule** du compte : on se connecte avec ce matricule et le mot de passe.
Les matricules sont donnés automatiquement selon le rôle : `ADM-0001`, `ADM-0002`… pour les
administrateurs, `RAD-0001`, `RAD-0002`… pour les radiologues. Ensuite, l'administrateur se connecte sur
http://localhost:8080 et crée les comptes des radiologues depuis l'onglet **Comptes** (ou en ligne de
commande, avec `--role medecin`).

Anciens comptes à identifiant libre (avant les matricules) : `python -m app.auth migrer` leur donne un
matricule et affiche la correspondance, à communiquer à chaque personne.
Les comptes sont écrits dans `comptes/comptes.json`, qui n'est jamais mis dans Git.
Vérifier : `python -m app.auth liste` (ou `docker compose exec api python -m app.auth liste`).

**2. Démarrer.** Avec Docker :

```bash
docker compose up --build
```

Sans Docker, avec deux terminaux depuis la racine du dépôt :

```bash
uvicorn app.main:app --port 8000      # terminal 1 : l'API
python web/serve.py                   # terminal 2 : l'application web
```

Puis ouvrir http://localhost:8080.

## Vraies radiographies du site

Les radiographies affichées par le site (accueil, connexion) sont de vraies radiographies, jamais dans Git
(règle du projet, vérifiée par la CI). Pour les préparer, une fois :

```bash
python scripts/images_site.py
```

- **D'abord nos données** (`data/`, après `dvc repro`) : une image du test par type, la plus contrastée parmi
  40, avec sa citation et sa licence (docs/donnees.md). Os, genou, colonne et dents sont sous CC BY 4.0 ;
  le thorax (NLM Shenzhen) suit les conditions du ReadMe NLM : usage de recherche, citation demandée.
- **Sinon Wikimedia Commons** (`--source commons`) : le script lit la licence de chaque image et n'accepte que
  le domaine public, CC0, CC BY et CC BY-SA.

Les images vont dans `web/assets/radios/` (ignoré par Git) avec `credits.json`, affiché dans la page À propos.
Sans elles, les cadres affichent « Radiographie non installée » : le site ne montre jamais de dessin à la place.
Elles servent à la démonstration locale ; elles ne sont jamais publiées. Avec Docker, lancer le script avant
`docker compose up --build`.

## Les pages

C'est une application interne au service de radiologie : la connexion est la porte d'entrée, toutes les
autres pages demandent une session valide (sinon retour à la connexion).

| Page | Accès | Contenu |
| --- | --- | --- |
| `index.html` (adresse `/`) | Public | Connexion : formulaire sur une radiographie en fond, sans en-tête |
| `accueil.html` | Connecté | Accueil du service : bonjour, l'examen en quatre temps, activité du jour, mes dernières analyses, modèles en service, bonnes pratiques. On entre dans l'espace de lecture par « Nouvelle analyse » ou « Historique » |
| `espace.html` | Connecté | Espace de lecture, sans en-tête (bouton « Retour à l'accueil »). Pour tous : analyser une radio, diagnostic, analyse par lot (CSV), historique, suivi de qualité. Groupe « Administration », pour les administrateurs seulement : surveillance technique, modèles et versions (retour arrière), comptes |
| `a-propos.html` | Connecté | Le projet, l'équipe, les outils, les données et la confidentialité, les crédits des images |
| `connexion.html` | Public | Ancienne adresse : renvoie vers `/` |
| `404.html` | Public | Adresse inconnue |

Le **suivi de qualité** est fait pour le médecin, en mots simples, sur ses propres analyses des 30 derniers
jours : son taux d'accord avec l'IA (en tout et par type de radio), ses radios à vérifier (sous le seuil ou
refusées) avec son avis, son activité des 14 derniers jours, et des alertes en clair (moins de 80 % d'accord
sur au moins 5 avis ; plus de 30 % de radios à vérifier sur la semaine). Les chiffres techniques (temps de
réponse, confiance du routeur, comparaison 7 jours / 30 jours) restent dans la surveillance technique.

Le parcours d'un examen, dans l'espace de lecture, en cinq étapes (un repère en haut de page les montre) :

1. **Déposer l'image** : le médecin choisit la radio ; un aperçu montre le fichier, sa taille et ses dimensions.
2. **Analyser** : il clique sur « Analyser la radiographie » ; l'image part à l'API.
3. **Lire l'image** : il travaille sur l'image (zoom, contraste, luminosité, inversion, carte Grad-CAM et
   son opacité, comparaison), avec la lecture de l'IA à côté, puis clique sur « Passer au diagnostic ».
4. **Diagnostic** : la page reprend l'image telle qu'il l'a réglée. Il saisit le n° de la radio (le n° d'analyse
   est proposé), le nom du patient, son ID et son n° de sécurité sociale ; il relit le résultat de l'IA (type,
   résultat, confiance et seuil, probabilités, version) ; il confirme ou corrige, écrit sa conclusion, puis
   clique sur « Valider et passer au rapport ».
5. **Rapport** : un résumé à relire, puis « Télécharger le rapport (PDF) ». Le PDF est fabriqué dans le
   navigateur (`assets/js/rapport-pdf.js`, sans bibliothèque) avec l'image réglée, l'identité, le résultat
   de l'IA, la décision et la conclusion. « Modifier le diagnostic » ramène à l'étape 4.

L'identité du patient et le commentaire ne sont jamais envoyés au serveur ni écrits dans le journal : ils
restent dans la page et dans le PDF. Seul l'avis (d'accord, ou la bonne réponse) peut être transmis à
`/retours`, avec le n° d'analyse, pour mesurer la justesse des modèles. Pour une démonstration, utiliser
des patients fictifs. Chaque page rappelle que ce sont des prédictions, pas des diagnostics.
- **Historique** montre les 500 analyses les plus récentes, filtrables par décision, type et médecin.
- **Surveillance** donne le nombre d'analyses, la part de refus et de réponses incertaines, la
  confiance moyenne du routeur et le temps de réponse médian, avec deux graphiques et leur tableau.
  Ces chiffres ne mesurent pas la justesse : ils servent à repérer un changement.
- **Modèles** lit les versions et seuils dans l'API. Un administrateur peut aussi recharger la
  configuration (`POST /reload`).

## Ce que l'espace médecin ajoute à l'analyse

| Fonction | Comment l'utiliser | À quoi elle sert |
| --- | --- | --- |
| Visionneuse | Molette ou boutons pour zoomer, glisser pour déplacer, double-clic pour revenir à l'image entière | Regarder un détail de la radio |
| Comparaison | Curseur « Comparer radio et carte » : la radio à gauche du trait, la carte Grad-CAM à droite | Voir ce qui se trouve sous la zone colorée |
| Réglages d'image | Opacité de la carte, contraste, luminosité | Lire une radio sombre ou peu contrastée (rien n'est envoyé au serveur) |
| Probabilités | Une barre par réponse possible | Voir si le modèle hésitait entre deux réponses |
| Avis du médecin | Page Diagnostic : « Je confirme » ou « Je corrige » avec la bonne réponse | Donner les étiquettes de production (voir plus bas) |
| Rapport du patient | Page Diagnostic : « Télécharger le rapport (PDF) » | Garder le rapport : identité, image réglée, résultat de l'IA, décision et conclusion du médecin |

## Surveiller la justesse et les dérives

- **Avis des médecins** : ce sont les seules vraies étiquettes en production. La page Surveillance
  montre la part d'avis « d'accord », en tout et par type de radio.
- **Alertes** : les 7 derniers jours sont comparés aux 30 jours d'avant. Une alerte s'affiche si les refus
  montent de 10 points ou plus, si la confiance moyenne du routeur baisse de 5 points ou plus, si les
  prédictions incertaines montent de 10 points ou plus, si le temps de réponse médian est multiplié par
  1,5, ou si moins de 80 % des avis des 30 derniers jours sont « d'accord » (10 avis au moins). Il faut
  20 analyses dans chaque période pour comparer. Ces seuils sont dans `web/assets/js/espace.js`
  (`calculerAlertes`) : ce sont des signaux à vérifier, pas des preuves.
- **Courbes par jour** : part de refus et confiance moyenne du routeur, avec leur tableau.

## Versions et retour arrière

L'onglet Versions montre les modèles en service et l'historique des configurations. Un administrateur
peut revenir à une version précédente : l'API remet le `modules.yaml` de ce moment-là et recharge les
modèles. Les fichiers `model.pt` ne sont pas copiés : ils doivent être encore là. Ce registre local ne
remplace pas MLflow ; il garde la trace de ce qui a été en service et permet le retour arrière depuis
l'interface.

## Confort

- **Mode sombre** par défaut dans l'espace médecin, comme un poste de lecture ; le mode clair reste disponible et le choix est gardé dans le navigateur.
- **Raccourcis clavier** : N nouvelle analyse, A accueil du service, H historique, S surveillance,
  D mode sombre, P imprimer, + − 0 zoom, ? aide.
- **Comptes** : un administrateur crée les comptes, les désactive ou donne un mot de passe provisoire
  depuis l'onglet Comptes. Désactiver un compte ferme ses sessions tout de suite.

## La connexion

| Élément | Choix |
| --- | --- |
| Mots de passe | Jamais enregistrés : seul le hachage scrypt, avec un sel propre à chaque compte |
| Session | Jeton aléatoire dans un cookie `HttpOnly` (illisible par les scripts) et `SameSite=Strict`, 8 heures |
| Essais manqués | 5 en 15 minutes bloquent l'identifiant pendant 15 minutes |
| Compte désactivé | Perd l'accès tout de suite, même avec une session ouverte |
| Rôles | `medecin` (analyser, consulter) et `administrateur` (en plus : recharger la configuration) |
| Ce qui reste public | `GET /health`, pour la surveillance de Docker |

Routes ajoutées à l'API : `POST /auth/connexion`, `POST /auth/deconnexion`, `GET /auth/moi`,
`GET /auth/verifier`. Sans session valide, `/predict` et `/modules` répondent 401 et `/reload` 401 ou 403.

Qui voit quoi :

- **Journal** (`GET /journal`, une ligne JSON par analyse) : un médecin ne reçoit que **ses** analyses,
  un administrateur reçoit tout. Le fichier `logs/predictions.jsonl` n'est plus servi en direct par le site.
- **Avis** (`GET /retours`) : un médecin ne voit que ses avis, et ne peut donner un avis que sur ses
  propres analyses (sinon 403). Un administrateur voit tout.
- **Documentation de l'API** (`/docs`, `/openapi.json`) : seulement avec une session. Se connecter
  d'abord sur http://localhost:8080 : le cookie vaut aussi pour http://localhost:8000/docs.
- **Pas de texte libre dans les avis** : un commentaire pourrait contenir le nom d'un patient. L'avis se
  limite à « d'accord » ou à la bonne réponse ; un champ `commentaire` envoyé est ignoré.

Gérer les comptes :

```bash
python -m app.auth liste
python -m app.auth mot-de-passe RAD-0001
python -m app.auth desactiver RAD-0001
```

Appeler l'API en ligne de commande (par exemple pour la démonstration du retour en arrière) :

```bash
curl -c session.txt -X POST http://localhost:8000/auth/connexion \
     -H "Content-Type: application/json" -d '{"identifiant": "ADM-0001", "mot_de_passe": "..."}'
curl -b session.txt -X POST http://localhost:8000/reload
rm session.txt
```

Limites de cette connexion :

- Les sessions sont en mémoire : redémarrer l'API déconnecte tout le monde.
- En local, le site est en HTTP. Derrière HTTPS, mettre `COOKIE_SECURE=1` pour l'API.
- `AUTH_REQUISE=0` coupe la connexion. Cette variable ne sert qu'aux tests (`tests/conftest.py`) :
  ne jamais la mettre en démonstration. Si elle est mise, l'API l'écrit en avertissement au démarrage.
- Le blocage après 5 échecs est compté par matricule, pas par adresse : suffisant pour la démonstration.
- `POST /retours` relit tout le journal pour retrouver la prédiction : à revoir si le journal devient très gros.

## Comment c'est branché

```
Navigateur ──> nginx (port 8080)
                 ├── /*.html, /assets/   pages, styles, scripts, polices (Inter et Manrope, licence OFL)
                 └── /api/...            transmis à l'API : http://api:8000/..., cookies compris
                                         (le journal aussi : /api/journal, filtré par médecin)
```

- Le site et l'API sont vus à la même adresse : pas de réglage CORS.
- En-têtes de sécurité : les scripts, styles, polices et appels ne viennent que du site
  (`Content-Security-Policy`). Aucune page ne contient de script ou de style en ligne ; un test le vérifie.
- `web/serve.py` fait la même chose que nginx, pour travailler sans Docker. Il n'utilise que la
  bibliothèque standard.

## Données

- Aucune radio n'est gardée : l'image reste dans le navigateur le temps de l'envoi.
- Le journal ne contient jamais le nom du fichier (il peut contenir le nom d'un patient) : l'historique
  montre une empreinte de l'image. Les images uniformes refusées par l'API y figurent comme des refus.
- Le CSV de l'analyse par lot est créé dans le navigateur. Il contient les noms des fichiers :
  ne pas le mettre dans le dépôt.
- Le texte venant de l'API ou du journal est affiché comme du texte, jamais comme du HTML.

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `web/*.html` | Les cinq pages |
| `web/assets/css/site.css` | Styles du site et de l'espace médecin |
| `web/assets/js/commun.js` | En-tête, pied de page, session, outils communs |
| `web/assets/js/connexion.js` | Formulaire de connexion |
| `web/assets/js/espace.js` | Espace médecin : analyses, historique, surveillance (graphiques SVG), modèles |
| `web/assets/polices/` | Inter (texte) et Manrope (titres), servies par le site (licences `OFL-*.txt`) |
| `web/assets/img/` | Logo et icône du site |
| `scripts/images_site.py` | Télécharge les vraies radiographies du site depuis Wikimedia Commons et vérifie leur licence |
| `web/nginx.conf`, `web/Dockerfile` | Serveur nginx de l'application |
| `web/serve.py` | Serveur de développement sans Docker |
| `app/auth.py` | Comptes, mots de passe, sessions, routes `/auth/...` |
| `app/retours.py` | Avis des médecins (`/retours`) |
| `app/versions.py` | Historique des configurations en service, pour le retour arrière |
| `tests/test_auth.py`, `tests/test_suivi.py`, `tests/test_web.py` | Tests de la connexion, des avis, des versions, des comptes et de l'application |
