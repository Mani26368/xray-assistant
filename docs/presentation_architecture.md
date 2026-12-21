> Transcription fidèle de `docs/Presentation_architecture.pdf` (19 déc. 2026, Mako), sans modification
> du contenu. Les deux schémas sont retranscrits en texte. Ce document est le **plan de départ** du projet :
> l'état actuel est décrit dans les autres pages de `docs/`.

# Assistant IA multi-radiographies : comprendre le projet

19 déc. 2026 · Mako

## Le projet en une phrase

Un assistant qui aide le médecin à lire une radiographie : il reconnaît le type de radio, l'envoie au bon modèle spécialisé, puis affiche le résultat avec sa confiance et une carte de chaleur. Le médecin garde toujours la décision. C'est une démonstration technique, pas un outil clinique.

## Le problème et l'idée

Une radio peut venir de plusieurs parties du corps, et un seul modèle qui fait tout est difficile à améliorer et à maintenir. Notre idée est de séparer le travail en deux étapes.

1. Un routeur regarde l'image et dit de quel type de radio il s'agit.
2. Un modèle spécialisé pour ce type donne le résultat.

Ajouter un nouveau type de radio revient alors à ajouter un module, sans toucher aux autres. C'est ce côté modulaire qui rend le projet intéressant pour un cours de déploiement.

Ce projet part du sujet X-Ray Diagnosis AI Assistant de la page des projets du cours Full Stack Deep Learning 2022, que nous avons reformulé pour couvrir plusieurs types de radios.

## Comment ça marche

**Un routeur envoie chaque radio vers le bon modèle spécialisé**

```
                                              ┌──> Modèle thorax ──┐
                                              ├──> Modèle os ──────┤      ┌─────────────────────┐
┌──────────────────┐     ┌─────────────────┐  │                    │      │ Résultat            │
│ Le médecin       │ ──> │ Routeur         │ ─┼──> Modèle genou ───┼────> │ type et diagnostic  │
│ charge une radio │     │ reconnaît le    │  │                    │      │ confiance           │
└──────────────────┘     │ type            │  ├──> Modèle colonne ─┤      │ carte de chaleur    │
                         └─────────────────┘  └──> Modèle dents ───┘      └─────────────────────┘
                                  │                                                  │
                            pas assez sûr                                            v
                                  v                                       ┌─────────────────────┐
                         ┌─────────────────┐                              │ Le médecin décide   │
                         │ Type inconnu    │                              └─────────────────────┘
                         │ le système      │
                         │ refuse          │
                         └─────────────────┘
```

*architecture · 1 routeur, 5 modèles*

Le routeur décide du type de radio. S'il n'est pas assez sûr, le système refuse de répondre au lieu de se tromper. Sinon, le modèle du bon type renvoie son résultat, et le médecin décide.

## Architecture complète du projet

**Assistant IA multi-radiographies : de la donnée au médecin**

Légende : **[en place]** = déjà en place · **[prévu]** = prévu dans les 5 jours

```
1 · Données publiques, versionnées avec DVC                                        [prévu]
    Thorax : NLM (2 jeux) | Os : FracAtlas | Genou : Knee OA Severity | Colonne : Mendeley | Dents : Dental OPG
                                         │
                                         v
2 · Entraînement avec un script commun                                             [prévu]
    Routeur : type de radio | 5 modèles spécialisés | MLflow : suivi | Évaluation par type
                                         │
                                         v
3 · Registre de versions                                                           [prévu]
    models/<type>/model.pt, modules.yaml, versions v1 puis v2, retour arrière possible
                                         │
                                         v
4 · Service : API FastAPI dans Docker                                              [en place]
    Prétraitement      -> Routeur           -> Modèle du type        -> Grad-CAM          -> Réponse JSON
    (image lisible)       (type + confiance)   (étiquette + confiance)  (carte de chaleur)   (+ avertissement)
    Type inconnu ou confiance trop basse : le système refuse de répondre.
    Routes /predict et /reload. Configuration lue dans modules.yaml : un nouveau type = un nouveau bloc.
                                         │
                                         v
5 · Interface Streamlit                                       [en place]    Le médecin                  [prévu]
    dépôt de la radio, résultat, confiance, carte de chaleur                garde la décision finale

CI/CD : GitHub Actions                                        [en place]    6 · Suivi : journal des prédictions  [prévu]
    analyse du code, tests, aucune radio dans Git                           confiance, temps de réponse, types inconnus
```

*architecture complète · 5 étapes, suivi et CI/CD*

Le flux va de gauche à droite : les données servent à entraîner six modèles (le routeur et cinq modules), leurs versions sont rangées dans le registre, l'API les sert dans Docker, et l'interface affiche le résultat au médecin, qui décide. Le suivi en production alimente le registre : si les résultats se dégradent, on revient à la version précédente. La CI/CD contrôle chaque changement avant qu'il arrive sur `main`.

## Ce que fait le modèle de chaque type

Le routeur ne diagnostique rien : il répond seulement « thorax », « os », « genou », « colonne », « dents » ou « type inconnu ». Ensuite, le modèle du type répond avec une étiquette, une confiance et une carte de chaleur Grad-CAM. Le médecin décide.

| Type | Ce que le modèle répond |
| --- | --- |
| Thorax | Normal ou tuberculose |
| Os | Fracture ou pas de fracture |
| Genou | Gravité de l'arthrose, en 3 classes |
| Colonne | Normale, scoliose ou spondylolisthésis |
| Dents | Saine, carie, dent incluse, infection, dent fracturée, couronne ou racine détruite |

## Ce que veulent dire ces mots

- **Tuberculose** : une maladie des poumons qui se voit sur la radio du thorax.
- **Fracture** : un os cassé.
- **Arthrose** : l'usure du genou. Plus elle est grave, plus le genou fait mal et se raidit.
- **Scoliose** : une colonne tordue sur le côté.
- **Spondylolisthésis** : une vertèbre qui a glissé vers l'avant par rapport à celle du dessous.
- **Carie** : un trou dans la dent, causé par la pourriture.
- **Dent incluse** : une dent qui n'a pas poussé et reste cachée dans la gencive ou l'os.
- **Infection** : des microbes qui abiment la dent ou la gencive.
- **Dent fracturée** : une dent cassée.
- **Couronne ou racine détruite** : la partie visible de la dent ou sa racine est très abîmée.

Le bonus « région de l'os » dit quelle partie de l'os est concernée. Il ne fait pas partie de la réponse de base.

## Ce que le projet du cours propose, et ce qu'on améliore

Le sujet de départ est X-Ray Diagnosis AI Assistant, projet n°5 de la page des projets du cours. Sa description est une interface pour aider les praticiens à diagnostiquer et interpréter des radios. Le tableau compare avec son dépôt GitHub, lu le 20 décembre 2026. Une case « non mentionné » veut dire que le README n'en parle pas, pas que la chose n'existe pas.

| Sujet | Projet du cours (d'après son README) | Notre projet |
| --- | --- | --- |
| Types de radio | Jeu NIH ChestX-ray8 cité, donc le thorax. Les autres types ne sont pas mentionnés. | 5 types, avec un routeur qui choisit le bon modèle. Le thorax est un module parmi d'autres. |
| Modèles | Modèles préentraînés de TorchXRayVision. | Un modèle spécialisé par type, entraîné par transfert d'apprentissage sur un petit jeu public. |
| Explication du résultat | « gifsplanation », des explications par contre-exemple. | Carte de chaleur Grad-CAM, confiance affichée, et refus de répondre quand le système n'est pas sûr. |
| Déploiement | Non mentionné. L'installation passe par `setup.py` puis `demo.py`. | API FastAPI, Docker et interface Streamlit. |
| Tests et CI | Non mentionnés. | Tests du contrat de l'API et vérification automatique à chaque pull request. |
| Versions et suivi | Non mentionnés. | Versions v1 et v2 avec retour en arrière, et journal des prédictions. |
| Licence | Aucune licence affichée. | Tous droits réservés, avec les jeux de données cités et leurs licences respectées. |

## Pourquoi c'est du ML et du MLOps

Le ML, c'est ce que font les modèles : le routeur (avec un refus « type inconnu » quand il n'est pas sûr), un modèle spécialisé par type entraîné par transfert d'apprentissage, la carte de chaleur Grad-CAM et l'évaluation de chaque module.

Le MLOps, c'est ce qui permet de les faire tourner de façon fiable. Le cours le définit comme des pratiques pour développer, déployer et maintenir des modèles en production. Voici le lien avec les principes du cours.

| Principe du cours | Ce qu'on fait dans le projet |
| --- | --- |
| Versionner tout (données, code, modèles) | DVC pour les images, Git pour le code, MLflow pour les modèles. On sait quel modèle vient de quelles données. |
| Tester le système entier | Tests de l'API, du routeur, du cas « type inconnu » et de chaque module. |
| Réutilisabilité et modularité | Un script d'entraînement commun. Un nouveau type de radio = une ligne dans le fichier de configuration. |
| Automatiser | Une seule commande qui entraîne, évalue et enregistre le modèle. |
| CI/CD | GitHub Actions lance les tests et construit l'image Docker. |
| Monitoring continu | Journal des prédictions, des confiances et des temps de réponse. |
| Stratégie de déploiement | Modèle comme service : une API FastAPI. Plusieurs modèles indépendants se mettent à jour séparément, au prix d'un peu plus de latence et d'infrastructure. |
| Mise en production et retour en arrière | Versions v1 et v2 des modèles, comparaison sur les mêmes images, retour à la v1 si la v2 est moins bonne. |

Nous ne faisons pas de feature store, car il sert aux données tabulaires et pas aux images. Le réentraînement automatique reste un script lancé à la main.

## Les données

Un petit jeu public par type de radio suffit, car le but est de montrer que le système fonctionne, pas d'avoir une qualité clinique. Les licences ont été lues sur les pages officielles.

| Type | Jeu de données | Licence | À savoir |
| --- | --- | --- | --- |
| Thorax | Montgomery et Shenzhen (NLM) | Conditions du ReadMe | Normal contre tuberculose. Ne pas publier les images (pas d'images sur GitHub public), citer Jaeger et Candemir 2014. |
| Os | FracAtlas | CC BY 4.0 | Environ 4 000 images, à citer (Abedeen et al., Scientific Data 2023). |
| Genou | Knee Osteoarthritis Severity Grading | CC BY 4.0 | Lourd (6,68 Go) et très déséquilibré, donc 3 classes. Citer aussi l'OAI. |
| Colonne | Jeu de la colonne vertébrale | CC BY 4.0 | 338 sujets : normal, spondylolisthésis, scoliose. |
| Dents | Dental OPG XRAY | CC BY 4.0 | Utiliser les 232 images d'origine, pas les images augmentées, et faire notre propre découpage. |
| Sein (optionnel) | mini-MIAS | CC BY 2.0 UK | 322 images. Domaine très sensible, donc seulement si le temps le permet. |

**Points d'attention** : séparer train et test par patient pour éviter les fuites, ne pas laisser le routeur apprendre le style du jeu de données au lieu de la partie du corps, et rappeler que de petits jeux de test ne donnent pas des résultats statistiquement fiables.

**Règle de décision** : on part si au moins 3 types (os, genou, thorax) se téléchargent correctement. Sinon, plan B.

## Répartition à 4 et plan des 5 jours

Deux binômes avancent en parallèle. Le binôme MLOps travaille dès le jour 1 avec de faux modèles, pour ne pas attendre le binôme ML.

| Binôme | Personne | Prénom | Tâches |
| --- | --- | --- | --- |
| A : ML | 1 | | Télécharger les jeux, lire les licences, découper par patient, versionner avec DVC, construire le routeur. |
| A : ML | 2 | | Script d'entraînement commun, un modèle par type, Grad-CAM, évaluation par module. Bonus en fin de J3 : le modèle os indique aussi la région (main, jambe, hanche, épaule). |
| B : MLOps | 3 | | API FastAPI, fichier de configuration des modules, Docker, interface simple. |
| B : MLOps | 4 | | MLflow et versions v1 et v2, tests et CI, journal des prédictions, rapport et slides. |

Le jour 1, tout le monde se met d'accord sur trois choses : le format de réponse de l'API (type de radio, résultat, confiance, carte de chaleur), les dossiers `models/` et le fichier de configuration des modules.

| Jour | Binôme A : ML | Binôme B : MLOps |
| --- | --- | --- |
| J1 | Téléchargements et règle de décision (au moins 3 types). | Dépôt Git, structure, API avec de faux modèles. |
| J2 | Données prêtes, découpage, DVC. Routeur v0 et premier modèle (os). | MLflow, Dockerfile, interface qui appelle l'API. |
| J3 | Tous les modèles v1 entraînés et enregistrés. Bonus si le temps le permet : région de l'os. | API branchée aux vrais modèles, image Docker qui marche. |
| J4 | Grad-CAM, v2 des modèles les plus faibles, évaluation. | Tests, CI, retour en arrière v1 et v2, journal des prédictions. |
| J5 | Chiffres finaux et limites. | README, rapport, slides. Gel du code le matin, puis répétition de la démo. |

Deux habitudes à garder : un point de 10 minutes chaque soir pour que chacun comprenne tout le projet, et une démo qui marche en permanence, même avec 3 types de radio seulement.

## Limites et phrases clés

Nos limites, à dire franchement :

- C'est une démonstration technique, non clinique. Le médecin garde la décision.
- Les jeux sont petits, donc les chiffres ne sont pas statistiquement fiables.
- Nous couvrons les principales familles de radios, avec une architecture extensible, et non « tous les types ».
- Le jeu de thorax est surtout sur la tuberculose, et les images ne sont pas partagées publiquement.

**Phrase clé** : « Ce n'est pas un modèle isolé, c'est un système de plusieurs modèles. Le MLOps sert à les versionner, les tester, les déployer et les surveiller, pour qu'on puisse en ajouter ou en remplacer un sans casser les autres. »

La dernière slide du cours parle des usages d'IA à haut risque, dont la santé fait partie. Notre règle « le médecin décide » répond directement à ce point, à mettre dans la conclusion.

## Petit glossaire

| Mot | En mots simples |
| --- | --- |
| Routeur | Le premier modèle, qui reconnaît le type de radio et choisit le bon modèle. |
| Modèle spécialisé | Un modèle entraîné pour un seul type de radio. |
| Transfert d'apprentissage | On part d'un modèle déjà entraîné et on l'adapte à nos images, avec peu de données. |
| Grad-CAM | Une carte de chaleur qui montre la zone de l'image qui a le plus pesé dans la décision. |
| Seuil de confiance | En dessous de ce niveau, le système dit qu'il n'est pas sûr au lieu de répondre. |
| API (FastAPI) | Le service qui reçoit l'image et renvoie le résultat. |
| Docker | Une boîte qui contient le service et tout ce dont il a besoin, pour qu'il tourne partout pareil. |
| MLflow | L'outil qui garde l'historique des entraînements et des versions de modèles. |
| DVC | Git pour les données : il versionne les images. |
| CI/CD | Des tests et un déploiement lancés automatiquement à chaque changement de code. |
| Retour en arrière (rollback) | Revenir à la version précédente d'un modèle s'il y a un problème. |
| Dérive (drift) | Les images reçues changent avec le temps et le modèle devient moins bon. |
