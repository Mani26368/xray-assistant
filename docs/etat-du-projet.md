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
| 1. Données et routeur | rempli (état du dépôt au 23 décembre 2026) |
| 2. Modèles par type | rempli (état du dépôt au 23 décembre 2026) |
| 3. API, Docker et interface | rempli (état du dépôt au 22 décembre 2026) |
| 4. Versions, tests et rapport | rempli (état du dépôt au 22 décembre 2026) |

## 1. Données et routeur

Tout ce qui suit a été relevé dans `scripts/`, `dvc.yaml`, `metrics/`, `notebooks/` et les pages de `docs/`.
« Prévu » reprend le plan de départ ; « non prévu » veut dire que le plan n'en parlait pas.

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| **Jeux de données** | Un jeu public par type de radio, licences lues | 5 jeux, 13 792 images : thorax 662, os 4 015, genou 8 260, colonne 338, dents 517. Sources, licences et choix expliqués ([Les données](donnees.md)). Pour le thorax, Shenzhen seul au lieu de Montgomery et Shenzhen | Une seconde source par type, pour tester sur des radios d'un autre hôpital |
| **Contrôle des images** | Non prévu | Empreinte visuelle pour repérer les copies, 59 images abîmées de FracAtlas retirées, étiquettes contraires de l'os corrigées ou retirées, contraste mesuré par type | Une copie retournée, tournée ou fortement recadrée peut échapper au contrôle |
| **Découpage** | Séparer par patient pour éviter les fuites | Découpage par patient ou par radio unique, 70 / 15 / 15 %, graine 42, empreinte `5947341ff4dc`. Le découpage fourni avec le genou est conservé. Le script s'arrête si un groupe se trouve dans deux parties | Pas d'identifiant patient pour l'os, la colonne et les dents : on ne peut pas garantir qu'un même patient n'est que dans un groupe |
| **Pipeline** | DVC pour versionner les images | `dvc repro` refait toute la chaîne : inventaire, découpage, images du routeur, images « autre », statistiques et plis ([Pipeline](pipeline.md)). `dvc.lock` garde les empreintes | Pas de stockage distant DVC : les archives sont partagées sur le Drive de l'équipe |
| **Baselines et plis** | Non prévu | La baseline de chaque type (`metrics/statistiques.md`) et cinq plis de validation croisée (`data/plis.csv`), utilisés pour les seuils des dents | Rien |
| **Routeur** | Reconnaître 5 types et refuser quand il n'est pas sûr (« type inconnu ») | ResNet18, deux versions entraînées avec le même protocole. La v2 ajoute la classe « autre » (900 images MedMNIST+). Test : F1 de 0,9978 sur 6 classes, 0 vraie radio refusée sur 484, 149 images « autre » refusées sur 150 ([Le routeur](routeur.md)) | Une partie du corps jamais vue (crâne, bassin) ou une photo ordinaire peut encore passer |
| **Routeur dans l'API** | Prévu : le routeur choisit le bon modèle | `app/torch_router.py`, seuil de 0,60, v2 en service et v1 en secours | Rien |

**Limites.** Chaque type de radio vient d'une seule source : le routeur peut avoir appris à reconnaître l'hôpital ou
l'appareil plutôt que la partie du corps, et le test, issu des mêmes sources, ne peut pas le montrer. Son F1 proche
de 1 est donc à prendre avec prudence. Les jeux sont petits et déséquilibrés (13 dents fracturées, 251 genoux de grade 4).

## 2. Modèles par type

Tout ce qui suit a été relevé dans `training/`, `app/gradcam.py`, `reports/` et la page
[Les modèles spécialisés](modeles.md). « Prévu » reprend le plan de départ.

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| **Préparation des images** | Non détaillé dans le plan | `training/prepare_data.py` suit `data/splits.csv` : niveaux de gris, 224 × 224 avec bandes noires, 5 grades du genou regroupés en 3 niveaux, une seule image par radio pour les dents | Rien |
| **Entraînement** | Un script commun, un modèle par type, transfert d'apprentissage | `training/train.py` : ResNet18 pré-entraîné pour les 5 types, classes pondérées, point de reprise à chaque époque. Entraînement sur Google Colab (GPU T4) | Lancé à la main, comme prévu dans le plan |
| **Évaluation** | Évaluation par module | `training/evaluate.py` : précision, rappel et F1 par classe. F1 moyen sur le test : colonne 0,901, thorax 0,858, genou 0,755, os 0,717, dents 0,560. Tous sont au-dessus de leur baseline ([Résultats](../reports/README.md)) | Un test sur des radios d'une autre source |
| **Version 2 des modèles faibles** | v2 des modèles les plus faibles | Dents : images de 448 × 224, début du réseau gelé, puis seuils choisis en validation croisée. La version retenue passe de 0,330 à 0,560 sur le test, contre 0,385 pour la baseline | L'os, deuxième modèle le plus faible, n'a pas de version 2 |
| **Grad-CAM** | Une carte de chaleur pour chaque réponse | `app/gradcam.py` : la carte de la classe annoncée est renvoyée par l'API et affichée dans l'application | Rien |
| **Région de l'os** | Bonus : main, jambe, hanche ou épaule | Non fait | Facultatif dans le plan |

**Limites.** Les groupes de test sont petits (colonne : 51 images, dents : 34 radios). Pour l'os, plus d'une alerte de
fracture sur deux est fausse (précision de 0,440), mais 86 % des fractures sont retrouvées. Le modèle des dents reste
faible : il n'a presque pas appris la carie, et son test a servi trois fois. Aucun modèle n'a été essayé sur les radios
d'un autre hôpital.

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
| **Déploiement public** | « Stratégie de déploiement : modèle comme service » ; pas de lieu de déploiement précisé | **Niveau 1 fait :** l'application tourne en local avec `docker compose` et les vrais modèles. **Niveau 2 fait :** images de l'API et du site publiées sur ghcr.io avec la release v1.0.0 ([Déployer sur un serveur](deploiement.md)). **Niveau 3 :** un Space Hugging Face est prêt (`Dockerfile.space`, `deploy/space/`, [le guide](deploiement-huggingface.md)) mais **non utilisé**, car les Spaces Docker sont devenus payants. À la place, la démonstration se fait par un tunnel Cloudflare gratuit ([Démonstration par tunnel public](deploiement.md#démonstration-par-tunnel-public)) | **Pas de mise en ligne permanente** : l'adresse du tunnel change à chaque lancement et ne marche que tant que le PC et le tunnel restent ouverts. Aucun Space créé ; le guide Hugging Face n'a jamais été exécuté de bout en bout (construction du Space et téléchargement des modèles depuis le dépôt privé non testés). Les hébergeurs gratuits (512 Mo, 0,1 processeur) sont trop petits pour PyTorch et six modèles. Patients fictifs et radios publiques seulement |
| **Contrôle de santé et redémarrage** | Non prévu | `healthcheck` de l'API (`/health` avec Python, 60 s de délai de démarrage) et du site (`wget`). `restart: unless-stopped` pour l'API, l'interface et le site. L'interface et le site attendent que l'API soit `healthy` | L'interface Streamlit n'a pas de `healthcheck` |
| **Retour en arrière** | Versions v1 et v2, retour à la v1 si la v2 est moins bonne | `POST /reload` (administrateur), historique dans `logs/versions.jsonl`, `GET /versions`, `POST /versions/{id}/restaurer` (409 et configuration gardée si le chargement échoue). Routeur v2 vers v1 et retour mesurés dans Docker ([Retour en arrière](retour-en-arriere.md)). Un `/reload` en échec répond 500 et garde l'ancien état (testé) | Les fichiers `model.pt` ne sont pas copiés par le registre : ils doivent rester sur le disque. Ce registre local ne remplace pas MLflow |
| **Documents** | README, rapport, slides (jour 5) | README et pages de `docs/` : installation, API, application web, format des modèles, versions, retour en arrière, limites, guide de démonstration. Les commandes de création de compte et de connexion y donnent le matricule (`ADM-0001`), comme `app/auth.py`. Le rapport et la présentation sont dans [`rapport/`](../rapport/) | Les commandes `curl` et de compte sont recopiées dans plusieurs pages : à revérifier si la connexion change |
| **CI/CD (GitHub Actions)** | Analyse du code, tests, aucune radio dans Git ; « construit l'image Docker » ; « CI/CD » | Trois jobs à chaque pull request : `verifications` (ruff, tests, aucune radio ni fichier `.pt` dans Git, licence), `modele` (PyTorch CPU, tests du modèle) et `docker` (construit l'image sans PyTorch, lance l'API, vérifie `/health`). Un second workflow, `publier-images.yml`, publie sur ghcr.io l'image de l'API et celle du site, avec l'étiquette de version et `latest`, seulement pour une étiquette `v*.*.*` ou à la demande ; il contrôle d'abord que ni le dépôt ni les images ne contiennent de radio, de modèle ou de donnée. `docker-compose.deploiement.yml` et [le guide de déploiement](deploiement.md) installent ces images sur un serveur | Le déploiement sur un serveur reste manuel (pas de CD) : le workflow publie les images, il ne les installe pas. Il n'a pas encore tourné : aucune étiquette n'est posée, aucune image publiée. Pas de HTTPS ni de sauvegarde automatique fournis. La CI n'utilise pas les vrais modèles : le mode vrais modèles est vérifié à la main. Deux fichiers de tests qui demandent PyTorch (`test_seuils_cv.py`, `test_torch_router.py`) ne sont pas dans la liste du job `modele` |
| **Tests** | Tests de l'API, du routeur, du cas « type inconnu » et de chaque module | 179 tests (19 fichiers dans `tests/`) : API, connexion et rôles, avis et versions, `/reload` et restauration, site web, entraînement, évaluation, Grad-CAM, routeur, dents | Sans PyTorch, plusieurs fichiers de tests sont ignorés (mesuré : 6 fichiers). Sans les vrais fichiers de modèles, d'autres le sont aussi |

**Comparaison avec le plan de départ.**

- **Fait comme prévu :** l'API dans Docker avec le refus « type inconnu », la configuration par `modules.yaml`,
  l'interface Streamlit, la CI qui lance les tests et construit l'image, le journal des prédictions, le retour
  en arrière entre versions.
- **Fait en plus, non prévu :** la connexion par matricule et les rôles, l'application web (nginx), le filtre
  des images uniformes, les avis des médecins, l'historique des versions dans l'API, le contrôle de santé et
  le redémarrage, le `.dockerignore`, le guide de démonstration, la préparation d'un Space Hugging Face (non utilisé, payant) et la démonstration par tunnel.
- **Prévu et pas encore fait :** le déploiement automatique sur un serveur (le plan parle de « CI/CD » : la CI et la
  publication des images existent, l'installation sur un serveur se fait à la main ; aucune mise en ligne permanente) et l'exécution des vrais modèles dans la CI.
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

Tout ce qui suit a été relevé dans le dépôt (`mlops/`, `tests/`, `.github/workflows/`, `reports/`) et dans
l'historique MLflow enregistré le 22 décembre 2026. « Prévu » reprend le plan de départ.

| Élément | Prévu | Fait | Reste |
| --- | --- | --- | --- |
| **Historique des modèles (MLflow)** | « MLflow pour les modèles. On sait quel modèle vient de quelles données. » | `mlops/enregistrer_mlflow.py` enregistre les 9 versions de `mlops/versions.yaml` (6 modèles) : réglages (type, taille d'image, époques, meilleure époque, seuils), scores recopiés de `reports/` et `metrics/` sans recalcul, empreinte du découpage (`5947341ff4dc`), empreinte de `dvc.lock`, commit, fichier `model.pt`, rapport, note sur les limites et version affichée par l'API. Le script refuse un fichier du Drive dont l'empreinte n'est pas celle du rapport : les 9 fichiers ont été vérifiés ([Versions](versions.md)) | La base MLflow (`mlflow.db`) est locale, sur un seul poste : elle n'est pas partagée. Les versions sont enregistrées après coup, à partir des rapports : les courbes d'entraînement époque par époque ne sont pas dans MLflow |
| **Versions v1 et v2** | « Versions v1 et v2 des modèles, comparaison sur les mêmes images » | Dents : v1, v2, et v2 avec seuils en validation croisée, mesurées sur les mêmes 34 radios de test et comparées dans MLflow. Routeur : v1 et v2 (classe « autre »). Alias `prod` (en service) et `secours` (pour revenir en arrière) | Thorax, os, genou et colonne n'ont qu'une version. L'API ne lit pas MLflow mais `modules.torch.yaml` : l'alias `prod` et ce fichier doivent être tenus d'accord à la main (un test vérifie le routeur et la liste des modèles servis, pas chaque chemin) |
| **Choix de la version en service** | « Retour à la v1 si la v2 est moins bonne » | Le choix se fait sur la validation, ou sur les prédictions hors pli pour les dents, jamais sur le test. Dents : la v2 avec seuils en validation croisée est retenue (0,560 sur le test, 0,466 hors pli, contre 0,385 et 0,378 pour la baseline) ; la v1 reste en secours | Le test des dents a servi trois fois et ne contient qu'une dent fracturée : les écarts entre versions ne prouvent rien seuls |
| **Retour en arrière** | Montrer le passage d'une version à l'autre | Fait dans l'API (partie 3 et [Retour en arrière](retour-en-arriere.md)), mesuré dans Docker pour le routeur | La démonstration à deux, avec les vrais modèles, le jour de la présentation |
| **Tests de cette partie** | Tests du système entier ; tests du script qui enregistre les versions (ticket #34) | `tests/test_enregistrer_mlflow.py` : les 6 modèles ont une v1, une seule version en service par modèle, chiffres identiques aux rapports, versions identiques à celles de l'API (`routeur-0dde6280`, `thorax-epoque6-cd1e770f`…), dossier du Drive obligatoire, enregistrement complet dans un MLflow temporaire, sans doublon quand on relance | L'enregistrement complet est sauté dans la CI (MLflow n'y est pas installé) : il ne tourne que sur un poste où MLflow est installé |
| **Ce que la vérification automatique contrôle** | « Analyse du code, tests, aucune radio dans Git » | À chaque pull request : ruff sur `app`, `ui`, `tests`, `training` et `mlops` ; tous les tests sans PyTorch ; aucune radio, archive ni fichier de modèle dans Git ; licence présente ; tests du modèle avec PyTorch CPU ; construction de l'image et `/health` (détail : partie 3) | Ce qui n'est pas vérifié automatiquement : les vrais modèles (vérifiés à la main), la qualité médicale sur de vraies radios, un vrai navigateur, l'enregistrement MLflow complet |
| **Surveillance** | « Journal des prédictions, des confiances et des temps de réponse » | Journal `logs/predictions.jsonl` et page Surveillance technique de l'application web : part de refus et de réponses incertaines, confiance du routeur, temps de réponse, avis des médecins, alertes 7 jours contre 30 jours ([Application web](application.md)) | Les seuils d'alerte n'ont pas été réglés sur un usage réel : ce sont des signaux à vérifier |

**Limites.** Cette partie est une démonstration technique, non clinique : le médecin garde la décision. MLflow
garde ici un historique fidèle des versions et de leurs scores, mais il n'est pas branché sur l'API, et sa base
n'existe que sur le poste qui l'a remplie. Les scores sont ceux de petits jeux de test, venus chacun d'une seule
source : ils servent à comparer des versions entre elles, pas à promettre un résultat sur les radios d'un autre
hôpital. Les tests vérifient que les chiffres sont recopiés sans erreur et que les versions correspondent à
celles de l'API ; ils ne mesurent pas la qualité des modèles.
