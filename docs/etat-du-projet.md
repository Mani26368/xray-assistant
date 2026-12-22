[← Accueil](../README.md) · [Installation](installation.md) · [Application web](application.md) · [L'API](api.md) · [Limites](limites.md)

---

# État du projet

Démonstration technique, non clinique.

Cette page compare ce qui était **prévu** au départ (le plan de [Présentation de l'architecture](presentation_architecture.md),
daté du 19 décembre 2026) à ce qui est **fait** dans le dépôt, et dit ce qui **reste**. Elle a quatre parties,
une par partie du projet. Chaque partie a un tableau « prévu / fait / reste » et un paragraphe de limites.

**Où en est chaque partie**

| Partie | État de cette page |
| --- | --- |
| 1. Données et routeur | à compléter |
| 2. Modèles par type | à compléter |
| 3. API, Docker et interface | rempli (état du dépôt au 22 décembre 2026) |
| 4. Versions, tests et rapport | à compléter |

## 1. Données et routeur

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| à compléter | à compléter | à compléter | à compléter |

**Limites.** À compléter.

## 2. Modèles par type

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| à compléter | à compléter | à compléter | à compléter |

**Limites.** À compléter.

## 3. API, Docker et interface

Tout ce qui suit a été relevé dans le code, les fichiers de configuration et les pages de `docs/`. « Prévu »
reprend le plan de départ ; « non prévu » veut dire que le plan n'en parlait pas.

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| **API FastAPI : routes** | Routes `/predict` et `/reload`, configuration lue dans `modules.yaml` (un nouveau type = un nouveau bloc) | `GET /health`, `GET /modules`, `POST /predict`, `POST /reload`, `GET /versions`, `POST /versions/{id}/restaurer`, `POST /retours` et `GET /retours`, `GET /journal`, `/auth/*` (connexion, comptes), `/docs` et `/openapi.json` ([L'API](api.md)) | Rien d'ouvert sur les routes elles-mêmes |
| **Réponse de l'API** | Type, résultat, confiance, carte de chaleur, avertissement | Type, résultat, confiance, `uncertain`, carte de chaleur, probabilités de chaque classe, version du modèle, identifiant d'analyse, avertissement « non clinique » | Rien |
| **Refus de répondre** | « Type inconnu » quand le routeur n'est pas sûr | Routeur sous 0,60 : réponse 200 `unknown_type`. Filtre des images uniformes avant le routeur : écart-type sous 2, code 400 (plus petit écart-type mesuré sur nos 13 792 images : 7,5) | Une image blanche avec un petit texte peut recevoir un diagnostic : limite du routeur v2, que le filtre ne peut pas corriger ([L'API](api.md#les-images-refusées-avant-le-diagnostic)) |
| **Connexion et rôles** | Non prévu | Matricules `ADM-…` et `RAD-…`, mots de passe hachés (scrypt), cookie `HttpOnly` et `SameSite=Strict` de 8 heures, blocage après 5 échecs en 15 minutes, rôles `medecin` et `administrateur`. Hors la connexion elle-même, seul `/health` est public. `/reload`, `/versions/{id}/restaurer` et la gestion des comptes sont réservés aux administrateurs ([Application web](application.md#la-connexion)) | Sessions gardées en mémoire (un redémarrage déconnecte tout le monde). Blocage compté par matricule, pas par adresse. HTTPS non fourni : `COOKIE_SECURE=1` à régler derrière HTTPS |
| **Journal des prédictions** | Prévu : confiance, temps de réponse, types inconnus | `logs/predictions.jsonl` : `prediction_id`, `time`, `image_hash`, `router_version`, `utilisateur`, `status`, résultat et `latency_ms`. **Jamais le nom du fichier.** Un médecin ne lit que ses analyses, un administrateur lit tout (`GET /journal`) | Les anciennes lignes, écrites avant ce changement, peuvent contenir `filename`. `POST /retours` relit tout le journal à chaque avis : à revoir s'il devient gros |
| **Interface** | Interface Streamlit : dépôt de la radio, résultat, confiance, carte de chaleur | Streamlit, avec connexion par matricule, **et** une application web servie par nginx (port 8080) : connexion, analyse, diagnostic et rapport PDF, analyse par lot, historique, surveillance, modèles, versions, comptes. Les avis des médecins se limitent à « d'accord » ou à la bonne réponse, sans texte libre | Deux interfaces coexistent (Streamlit « reste disponible pour le développement »). Aucun test automatique ne pilote un vrai navigateur : `tests/test_web.py` vérifie le serveur, les pages et leurs en-têtes |
| **Docker avec les vrais modèles** | Jour 3 : « API branchée aux vrais modèles, image Docker qui marche » | `docker-compose.torch.yml` et `modules.torch.yaml` : routeur v2 (`routeur-0dde6280`) et 5 modules, vérifiés dans Docker. Un `.dockerignore` garde modèles, données, journaux et comptes hors du contexte de construction | L'image tourne en `root` (pas d'instruction `USER`). Les modèles ne sont pas dans l'image : à copier du Drive dans `models/` avant le lancement |
| **Déploiement public (Hugging Face Spaces)** | « Stratégie de déploiement : modèle comme service » ; pas de lieu de déploiement précisé | Un seul conteneur (API + nginx, port 7860, utilisateur 1000) : `Dockerfile.space`, `deploy/space/` et [le guide de déploiement](deploiement-huggingface.md). Modèles téléchargés au démarrage depuis un dépôt privé, comptes créés à partir de secrets (option `--mot-de-passe-env` de `app.auth`), radios décoratives installées à la construction depuis Wikimedia Commons (jamais dans Git), `COOKIE_SECURE=1`, bandeau « Patients fictifs uniquement ». Construit et lancé en local en mode factice | Aucun Space créé ni construit sur Hugging Face. Dockerfile du Space non construit (l'étiquette de version n'existe pas encore). Téléchargement réel des modèles et vrais modèles dans cette image non essayés. Disque effacé à chaque redémarrage, Space endormi après environ 48 h, radios envoyées chez un tiers : patients fictifs seulement |
| **Contrôle de santé et redémarrage** | Non prévu | `healthcheck` de l'API (`/health` avec Python, 60 s de délai de démarrage) et du site (`wget`). `restart: unless-stopped` pour l'API, l'interface et le site. L'interface et le site attendent que l'API soit `healthy` | L'interface Streamlit n'a pas de `healthcheck` |
| **Retour en arrière** | Versions v1 et v2, retour à la v1 si la v2 est moins bonne | `POST /reload` (administrateur), historique dans `logs/versions.jsonl`, `GET /versions`, `POST /versions/{id}/restaurer` (409 et configuration gardée si le chargement échoue). Routeur v2 vers v1 et retour mesurés dans Docker ([Retour en arrière](retour-en-arriere.md)). Un `/reload` en échec répond 500 et garde l'ancien état (testé) | Les fichiers `model.pt` ne sont pas copiés par le registre : ils doivent rester sur le disque. Ce registre local ne remplace pas MLflow |
| **Documents** | README, rapport, slides (jour 5) | README et pages de `docs/` : installation, API, application web, format des modèles, versions, retour en arrière, limites, guide de démonstration | Le guide de démonstration et la page du retour en arrière montrent encore la création d'un compte avec un identifiant libre (`ajouter admin …`, `"identifiant": "admin"`), alors que la commande actuelle donne un matricule. Le rapport et les slides : voir la partie 4 |
| **CI (GitHub Actions)** | Analyse du code, tests, aucune radio dans Git ; « construit l'image Docker » | Trois jobs : `verifications` (ruff, tests, aucune radio ni fichier `.pt` dans Git, licence), `modele` (PyTorch CPU, tests du modèle) et `docker` (construit l'image sans PyTorch, lance l'API, vérifie `/health`) | Pas de déploiement automatique (CD). La CI n'utilise pas les vrais modèles : le mode vrais modèles est vérifié à la main. Deux fichiers de tests qui demandent PyTorch (`test_seuils_cv.py`, `test_torch_router.py`) ne sont pas dans la liste du job `modele` |
| **Tests** | Tests de l'API, du routeur, du cas « type inconnu » et de chaque module | 157 tests (15 fichiers dans `tests/`) : API, connexion et rôles, avis et versions, `/reload` et restauration, site web, entraînement, évaluation, Grad-CAM, routeur, dents | Sans PyTorch, plusieurs fichiers de tests sont ignorés (mesuré : 6 fichiers). Sans les vrais fichiers de modèles, d'autres le sont aussi |

**Comparaison avec le plan de départ.**

- **Fait comme prévu :** l'API dans Docker avec le refus « type inconnu », la configuration par `modules.yaml`,
  l'interface Streamlit, la CI qui lance les tests et construit l'image, le journal des prédictions, le retour
  en arrière entre versions.
- **Fait en plus, non prévu :** la connexion par matricule et les rôles, l'application web (nginx), le filtre
  des images uniformes, les avis des médecins, l'historique des versions dans l'API, le contrôle de santé et
  le redémarrage, le `.dockerignore`, le guide de démonstration, la préparation d'un Space Hugging Face.
- **Prévu et pas encore fait :** le déploiement automatique (le plan parle de « CI/CD », seule la CI existe ; le
  Space Hugging Face se déploie à la main) et l'exécution des vrais modèles dans la CI.
- **Dans le plan, hors de cette partie :** les données et DVC, l'entraînement, MLflow, le rapport et les slides
  (parties 1, 2 et 4).

**Limites.** Cette partie est une démonstration technique, non clinique : le médecin garde la décision.
L'application est faite pour un usage interne et local : la connexion protège l'API, mais elle ne remplace pas
un déploiement sécurisé (pas de HTTPS fourni, sessions en mémoire, blocage des essais par matricule seulement,
image qui tourne en `root`). Le refus des images qui ne sont pas des radios repose sur deux filtres, un seuil
d'écart-type très bas et la confiance du routeur : une image qui ressemble assez à une radio peut recevoir un
diagnostic. Les mesures de latence et d'écart-type viennent de nos essais et de nos jeux de données, pas d'un
autre hôpital ni d'un autre appareil. Les tests et la CI utilisent surtout de faux modèles : ils vérifient le
contrat de l'API, pas la qualité médicale des modèles.

## 4. Versions, tests et rapport

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| à compléter | à compléter | à compléter | à compléter |

**Limites.** À compléter.
