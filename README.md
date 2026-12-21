# Assistant IA multi-radiographies

Un assistant qui aide le médecin à lire une radiographie. Il reconnaît d'abord le type de radio
(thorax, os, genou, colonne ou dents), puis l'envoie au modèle spécialisé de ce type. Le résultat
est affiché avec un score de confiance et une carte de chaleur qui montre la zone regardée par le modèle.

> **Démonstration technique, non clinique.** Le système ne pose pas de diagnostic.
> Le médecin garde toujours la décision.

Projet de groupe du cours « Déploiement de modèles IA » (M2 IAMD, Université de Djibouti),
équipe de 4.

---

## Sommaire

1. [Comment ça marche](#1-comment-ça-marche)
2. [Reproduire le dépôt](#2-reproduire-le-dépôt)
3. [Les données](#3-les-données)
4. [Reproduire les données](#4-reproduire-les-données)
5. [Limites](#5-limites)
6. [Organisation du dépôt](#6-organisation-du-dépôt)
7. [Règles de travail](#7-règles-de-travail)
8. [Citations et licence](#8-citations-et-licence)

---

## 1. Comment ça marche

Le système fonctionne en deux temps.

1. **Le routeur** regarde l'image et dit de quel type de radio il s'agit.
2. **Le modèle spécialisé** de ce type donne le résultat.

Si le routeur n'est pas assez sûr de lui (confiance sous 60 %), le système répond
« type de radio non reconnu » au lieu de risquer une erreur.

```
Image ──> API ──> Routeur ──┬──> Modèle thorax ──┐
                            ├──> Modèle os ──────┤
                            ├──> Modèle genou ───┼──> Résultat + confiance + carte de chaleur
                            ├──> Modèle colonne ─┤
                            └──> Modèle dents ───┘
                            │
                            └──> « type inconnu » si le routeur n'est pas sûr
```

Ce que chaque modèle répond :

| Type | Réponse du modèle |
| --- | --- |
| Thorax | Normal ou tuberculose |
| Os | Fracture ou pas de fracture |
| Genou | Gravité de l'arthrose, en 3 niveaux |
| Colonne | Normale, spondylolisthésis (vertèbre qui a glissé) ou scoliose (colonne tordue) |
| Dents | Saine, carie, dent incluse, infection, dent fracturée, couronne ou racine détruite |

Pourquoi un routeur et plusieurs modèles ? Un seul modèle qui fait tout est difficile à
améliorer. Avec un modèle par type, on peut ajouter ou remplacer un modèle sans toucher aux autres.

**État actuel :** l'API, l'interface, Docker, les tests et la CI fonctionnent avec des
**faux modèles** (`backend: mock` dans `modules.yaml`). Ils donnent une réponse fixe pour une
même image, ce qui permet de tout tester avant que les vrais modèles soient entraînés.

---

## 2. Reproduire le dépôt

### Ce qu'il faut sur la machine

- Git
- Python 3.11
- Docker et Docker Compose (seulement pour lancer avec Docker)

### Récupérer le code

```bash
git clone https://github.com/Mani26368/xray-assistant.git
cd xray-assistant
```

### Installer les dépendances

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Vérifier que tout marche

```bash
pytest
```

Les 6 tests doivent passer. Ils n'ont pas besoin des données : ils utilisent les faux modèles.

### Lancer l'application

**Avec Docker** (le plus simple) :

```bash
docker compose up --build
```

**Sans Docker**, dans deux terminaux :

```bash
# Terminal 1 : l'API
uvicorn app.main:app --reload

# Terminal 2 : l'interface
API_URL=http://localhost:8000 streamlit run ui/streamlit_app.py
```

Puis ouvrir :

| Adresse | Ce qu'on y trouve |
| --- | --- |
| http://localhost:8501 | L'interface : on charge une radio et on clique sur « Analyser » |
| http://localhost:8000/docs | La documentation de l'API, pour la tester directement |

### Ce que fait l'API

| Route | Rôle |
| --- | --- |
| `GET /health` | Vérifie que l'API répond |
| `GET /modules` | Liste les modèles, leurs étiquettes, seuils et versions |
| `POST /predict` | Reçoit une image, renvoie le type de radio, le résultat, la confiance et la carte de chaleur |
| `POST /reload` | Relit `modules.yaml` sans redémarrer (utile pour changer de version de modèle) |

**La carte de chaleur** (Grad-CAM) montre où le modèle a regardé. Elle ne prouve pas la cause du
diagnostic. Démonstration technique, non clinique.

Pour les dents, la réponse est par exemple `carie + incluse`, ou `saine`, et le champ
`heatmap_label` dit pour quel problème la carte est faite.

**Utiliser un vrai modèle :** copier `model.pt` dans `models/<type>/`, mettre `backend: torch` pour ce
type dans `modules.yaml`, et installer PyTorch (`pip install -r requirements-train.txt`). L'image
Docker ne contient pas encore PyTorch, et le routeur est encore un faux modèle.

Chaque prédiction est notée dans `logs/predictions.jsonl` (date, type, résultat, confiance,
temps de réponse).

---

## 3. Les données

Les radiographies **ne sont pas dans le dépôt** : leurs licences interdisent de les republier,
et elles sont trop lourdes pour Git. Chacun les télécharge depuis la source (voir partie 4).

Nous avons choisi **un petit jeu public par type de radio**. Le but est de montrer que le
système fonctionne de bout en bout, pas d'atteindre une qualité médicale.

### Vue d'ensemble

| Type | Jeu | Images | Radios uniques | Licence |
| --- | --- | --- | --- | --- |
| Thorax | NLM Shenzhen | 662 | 660 | Conditions du ReadMe NLM |
| Os | FracAtlas | 4 015 | 3 737 | CC BY 4.0 |
| Genou | Knee Osteoarthritis Severity Grading (version Kaggle) | 8 260 | 4 130 patients | CC BY 4.0 |
| Colonne | Spine X-ray dataset (Fraiwan et al.) | 338 | 338 | CC BY 4.0 |
| Dents | Dental OPG XRAY Dataset, partie classification | 517 | 228 | CC BY 4.0 |
| **Total** | | **13 792** | | |

**Radios uniques** : le nombre de groupes après regroupement des copies d'une même radio et
des images d'un même patient. C'est sur ces groupes que se fait le découpage.

Ces chiffres viennent de l'inventaire (`scripts/inventaire.py`), qui produit
`data/inventaire.csv` : une ligne par image, avec le jeu, le chemin, l'étiquette et le patient.

### Répartition des étiquettes

| Type | Étiquettes et nombre d'images |
| --- | --- |
| Thorax | normal 326 · tuberculose 336 |
| Os | fracture et pas de fracture, environ 1 fracture pour 5 images sans fracture |
| Genou | KL 0 : 3 253 · KL 1 : 1 495 · KL 2 : 2 175 · KL 3 : 1 086 · KL 4 : 251 |
| Colonne | normal 71 · spondylolisthésis 79 · scoliose 188 |
| Dents | saine 223 · carie 119 · incluse 87 · couronne ou racine détruite 52 · infection 23 · fracturée 13 |

### Thorax : NLM Shenzhen

- **Ce que c'est :** radiographies du thorax de l'hôpital de Shenzhen (Chine), publiées par la
  National Library of Medicine (États-Unis).
- **Étiquette :** dans le nom du fichier. `CHNCXR_0137_0.png` se termine par `0` (normal),
  `CHNCXR_0508_1.png` par `1` (tuberculose).
- **Patient :** le numéro du fichier (`0137`) correspond à un patient.
- **Pourquoi Shenzhen seul :** le jeu prévu au départ réunissait Montgomery et Shenzhen.
  Shenzhen à lui seul apporte 662 images, ce qui suffit pour une démonstration. Montgomery
  (138 images) n'apportait pas assez pour justifier un second téléchargement image par image.

### Os : FracAtlas

- **Ce que c'est :** radiographies de mains, jambes, hanches et épaules, avec et sans fracture.
- **Étiquette :** le dossier de l'image, `images/Fractured` ou `images/Non_fractured`.
- **Ce qu'on n'utilise pas :** les dossiers `Annotations` (contours et boîtes des fractures)
  et `Utilities`. Ils servent à la détection, pas à la classification.
- **Images rangées dans les deux dossiers :** le dossier téléchargé contient 4 085 fichiers.
  Deux images, `IMG0003375.jpg` et `IMG0003376.jpg`, sont présentes à la fois dans `Fractured`
  et dans `Non_fractured`. Les deux copies sont exactement le même fichier (même empreinte MD5).
- **Correction :** FracAtlas fournit un fichier officiel, `dataset.csv`, qui donne l'étiquette de
  chaque image (colonne `fractured`). Il classe ces deux images comme fracturées. L'inventaire
  compare toutes les images de l'os avec ce fichier et retire les copies rangées dans le mauvais
  dossier.
- **Pourquoi c'est important :** une même radio avec deux étiquettes contraires apprend au modèle
  une chose et son contraire. Si une copie tombait en entraînement et l'autre en test, le modèle
  serait en plus évalué sur une image qu'il a déjà vue.

### Genou : Knee Osteoarthritis Severity Grading

- **Ce que c'est :** radiographies du genou classées selon la gravité de l'arthrose
  (grade KL, de 0 = sain à 4 = sévère). Les images viennent de l'étude américaine OAI.
- **Étiquette :** le dossier de l'image, `0` à `4`, dans `train/`, `val/` et `test/`.
- **Patient :** le nom du fichier, par exemple `9964731L.png`. Le numéro identifie le patient,
  la lettre le côté (L = gauche, R = droit). Chacun des 4 130 patients a exactement deux images.
- **Découpage :** le découpage train / val / test fourni par Kaggle est conservé. L'inventaire
  a vérifié qu'aucun patient n'est réparti dans deux groupes.
- **Pourquoi la version Kaggle :** le jeu complet publié par Chen pèse 6,68 Go. La version
  Kaggle pèse 212 Mo, contient les mêmes grades, et les images sont déjà recadrées sur le genou
  en 224 × 224 pixels. Pour une démonstration, cet échantillon suffit.
- **Pourquoi 3 classes dans le modèle :** le grade 4 est très rare. Les 5 grades sont regroupés
  en 3 niveaux (`kl_0_1`, `kl_2`, `kl_3_4`) pour que chaque classe ait assez d'images.
- **Ce qu'on n'utilise pas :** le dossier `auto_test/`, qui reprend des images déjà présentes ailleurs.

### Colonne : Spine X-ray dataset

- **Ce que c'est :** radiographies de la colonne vertébrale de 338 personnes.
- **Étiquette :** le dossier de l'image, `NormalFinal`, `SpondFinal` ou `ScolFinal`.
- **Particularité :** l'archive contient d'autres archives. Seule `ImagesOriginalSize.zip`
  est utilisée. Les autres (`227.zip`, `256.zip`, `299.zip`) sont les mêmes images
  redimensionnées.
- **Attention :** les extensions sont mélangées (`.jpg`, `.JPG`, `.png`). Le code doit les lire
  sans tenir compte des majuscules.

### Dents : Dental OPG XRAY Dataset

- **Ce que c'est :** radiographies panoramiques des dents (toute la mâchoire sur une image).
- **Étiquette :** le dossier de l'image dans `Dental OPG (Classification)`, un dossier par classe.
- **Pourquoi la partie classification :** le jeu existe aussi en version « détection »
  (des boîtes autour des dents malades). Nos modèles classent une image entière, donc nous
  utilisons la version classification.
- **Une radio, plusieurs classes :** les 517 images viennent de 231 radios panoramiques
  (la source en annonce 232 : le numéro 120 existe en deux versions presque identiques, comptées ici
  comme une seule radio). Une radio de toute la mâchoire peut montrer plusieurs problèmes,
  donc 178 radios sur 231 apparaissent dans plusieurs classes. Toutes les images d'une même radio
  partagent le même identifiant et restent dans le même groupe au découpage.
- **Ce qu'on n'utilise pas :** le dossier `Dental OPG (Object Detection)`, et en particulier
  ses images augmentées (des copies retournées ou tournées des originales).

### Contrôle des images : abîmées et doublons

Le notebook `notebooks/03_controle_images.ipynb` a vérifié le contenu de chaque image, et
`scripts/inventaire.py` applique ses conclusions :

- **Images abîmées :** 59 images de l'os sont coupées (fichier incomplet) dans l'archive
  FracAtlas d'origine. Elles sont retirées.
- **Même radio sous plusieurs noms :** certaines radios existent sous des noms différents
  (copies exactes ou presque identiques). On les repère avec une **empreinte visuelle**
  (*perceptual hash*) : deux radios dont les empreintes diffèrent de très peu sont la même radio.
  Toutes les images d'une même radio ou d'un même patient reçoivent le même **`groupe`**.
- **Seuils choisis à l'œil** (distance maximale entre deux empreintes) : os 4, thorax 2, dents 6.
  Au-delà, les paires examinées étaient des radios différentes.
- **Os, même radio avec deux étiquettes contraires :** on ne peut pas savoir laquelle est juste,
  donc ces images sont retirées (9 images).
- **Résultat pour l'os :** 4 085 fichiers téléchargés, moins 2 copies mal rangées, 59 images
  abîmées et 9 images aux étiquettes contraires, soit **4 015 images**, regroupées en 3 737 radios.

### Découpage entraînement, validation et test

Les images sont réparties en trois groupes : entraînement (le modèle apprend), validation
(on règle le modèle) et test (on mesure le résultat final).

**Règle : un même patient ne doit jamais se trouver dans deux groupes.** Sinon, le modèle
reconnaît le patient au lieu d'apprendre la maladie, et le score de test est faussé.

- **Genou :** on garde le découpage Kaggle, déjà fait par patient (environ 70 / 10 / 20).
- **Thorax, os, colonne, dents :** notre propre découpage, 70 % train, 15 % val, 15 % test.
  Le tirage se fait **par radio unique** (colonne `groupe` : toutes les images d'un patient
  et toutes les copies d'une radio vont dans le même groupe)
  et **par étiquette** (chaque groupe garde les mêmes proportions de chaque classe). La graine
  du tirage est fixée (42), donc le découpage est toujours le même.

Le script `scripts/decoupage.py` produit `data/splits.csv` : l'inventaire avec une colonne
`split` en plus (voir la partie 4 pour le lancer). Le routeur et les modules utilisent ce même fichier, donc une image de
test reste une image de test partout.

| Type | Train | Val | Test |
| --- | --- | --- | --- |
| Thorax | 464 | 99 | 99 |
| Os | 2 817 | 598 | 600 |
| Genou | 5 778 | 826 | 1 656 |
| Colonne | 236 | 51 | 51 |
| Dents | 365 | 74 | 78 |

Contrôle automatique (le script s'arrête sinon) : aucun patient et aucune radio n'ont d'images
dans deux groupes.
Le découpage est enregistré dans `data/splits.csv` et suivi par DVC (`dvc.lock`), pour que tout le
monde entraîne sur les mêmes groupes.

### Préparer les données pour l'entraînement

```bash
pip install -r requirements-train.txt
dvc repro                          # produit data/splits.csv
python -m training.prepare_data    # prépare les images
```

`prepare_data.py` ne découpe rien : il suit la colonne `split` de `data/splits.csv`. Les images
abîmées ou retirées n'y figurent pas, elles ne sont donc jamais lues. Il écrit des PNG gris 8 bits
de 224 x 224 (bandes noires pour ne pas déformer) dans `data/<type>/{train,val,test}/<classe>/`.
Les 5 grades du genou sont regroupés en 3 classes. Pour les dents, les lignes d'une même radio
unique sont réunies en une image, avec 5 réponses oui ou non dans `labels.csv`. Les comptes sont
dans `data/rapport_preparation.md`.

### Entraîner les modèles

```bash
python -m training.train --type thorax      # ou os, genou, colonne, dents, tous
```

Un ResNet18 pré-entraîné par type, écrit dans `models/<type>/model.pt`. Un point de reprise est sauvé à
chaque époque : relancer la même commande reprend l'entraînement. L'entraînement réel se fait sur
Colab avec `notebooks/03_entrainement_colab.ipynb`.

### Évaluer un modèle

```bash
python -m training.evaluate --type colonne      # ou os, genou, thorax, dents
```

Mesure `models/<type>/model.pt` sur le groupe test de `data/splits.csv` et écrit dans `reports/<type>/` la
précision et le rappel par classe, le F1 moyen (macro) et la matrice de confusion. Le rapport signale
les classes qui ont moins de 10 exemples dans le test.

---

## 4. Reproduire les données

À faire depuis la racine du dépôt. Tous les fichiers vont dans `data/raw/<type>/`.

### Préparer les dossiers

```bash
mkdir -p data/raw/{thorax/shenzhen,os,genou,colonne,dents}
```

### Thorax

1. Ouvrir dans le navigateur :
   https://data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/Shenzhen-Hospital-CXR-Set/CXR_png/
2. Le serveur bloque les téléchargements par script (`wget` et `curl` reçoivent une erreur 403).
   Il faut passer par le navigateur. Une extension qui télécharge tous les liens d'une page,
   comme DownThemAll, évite de cliquer 662 fois.
3. Enregistrer les 662 fichiers `.png` dans `data/raw/thorax/shenzhen/`.
4. Lire les conditions d'utilisation dans `NLM-ChinaCXRSet-ReadMe.docx`, dans le dossier parent
   de la même page.

### Os

1. Télécharger `FracAtlas.zip` depuis https://doi.org/10.6084/m9.figshare.22363012
2. Décompresser :

```bash
mv ~/Downloads/FracAtlas.zip data/raw/os/
cd data/raw/os && unzip -q FracAtlas.zip && cd -
```

### Genou

1. Créer un compte Kaggle (gratuit).
2. Télécharger le jeu depuis
   https://www.kaggle.com/datasets/shashwatwork/knee-osteoarthritis-dataset-with-severity
3. Décompresser :

```bash
mv ~/Downloads/KneeOsteoarthritis.zip data/raw/genou/
cd data/raw/genou && unzip -q KneeOsteoarthritis.zip && cd -
```

### Colonne

1. Télécharger l'archive depuis https://data.mendeley.com/datasets/xkt857dsxk/1
   (bouton « Download All »).
2. Décompresser les deux niveaux d'archives :

```bash
mv ~/Downloads/xkt857dsxk-1.zip data/raw/colonne/
cd data/raw/colonne && unzip -q xkt857dsxk-1.zip
cd xkt857dsxk-1 && unzip -q ImagesOriginalSize.zip -d ImagesOriginalSize && cd ../../../..
```

### Dents

1. Télécharger l'archive depuis https://data.mendeley.com/datasets/c4hhrkxytw
   (bouton « Download All »).
2. Décompresser :

```bash
mv ~/Downloads/"Dental OPG XRAY Dataset.zip" data/raw/dents/
cd data/raw/dents && unzip -q "Dental OPG XRAY Dataset.zip" && cd -
```

### Vérifier

```bash
cd data/raw
echo "thorax  : $(find thorax/shenzhen -iname '*.png' | wc -l)   (attendu : 662)"
echo "os      : $(find os/FracAtlas/images -type f | wc -l)   (attendu : 4085, dont 2 copies retirées par l'inventaire)"
echo "genou   : $(find genou/train genou/val genou/test -iname '*.png' | wc -l)   (attendu : 8260)"
echo "colonne : $(find colonne/xkt857dsxk-1/ImagesOriginalSize -type f | wc -l)   (attendu : 338)"
echo "dents   : $(find 'dents/Dental OPG XRAY Dataset/Dental OPG (Classification)' -type f | wc -l)   (attendu : 517)"
cd -
```

Une fois les dossiers vérifiés, les archives `.zip` peuvent être supprimées pour gagner de la place.

### Produire l'inventaire et le découpage

Une seule commande, depuis la racine du dépôt :

```bash
pip install dvc imagehash scipy pandas
dvc repro
```

DVC lance le pipeline décrit dans `dvc.yaml` :

```
data/raw/ ──> inventaire ──> data/inventaire.csv ──> decoupage ──> data/splits.csv
```

| Étape | Script | Produit |
| --- | --- | --- |
| `inventaire` | `scripts/inventaire.py` | `data/inventaire.csv` : une ligne par image (jeu, chemin, étiquette, patient) |
| `decoupage` | `scripts/decoupage.py` | `data/splits.csv` : la même chose, avec le groupe train, val ou test |

Le fichier `dvc.lock` (dans Git) garde l'empreinte des données brutes, des scripts et des fichiers
produits. Il prouve quel `splits.csv` vient de quelles données et de quel code. Avec les mêmes
données brutes, `dvc repro` redonne exactement le même découpage.

Pour vérifier que tout est à jour :

```bash
dvc status        # doit répondre : Data and pipelines are up to date.
```

Si un script ou une donnée brute change, `dvc status` le signale, et `dvc repro` relance
seulement les étapes concernées.

**Scripts et notebooks :** les notebooks (`notebooks/`) expliquent comment les données ont été
explorées et pourquoi chaque choix a été fait. Les scripts (`scripts/`) produisent les fichiers.
En cas de changement, c'est le script qu'on modifie : **les scripts font foi.**

### Arborescence obtenue

```
data/raw/
├── thorax/shenzhen/                         CHNCXR_xxxx_0.png, CHNCXR_xxxx_1.png
├── os/FracAtlas/images/                     Fractured/, Non_fractured/
├── genou/                                   train/, val/, test/  (dossiers 0 à 4)
├── colonne/xkt857dsxk-1/ImagesOriginalSize/ NormalFinal/, SpondFinal/, ScolFinal/
└── dents/Dental OPG XRAY Dataset/Dental OPG (Classification)/   un dossier par classe
```

---

## 5. Limites

- **Ce n'est pas un outil médical.** Les résultats ne doivent pas servir à soigner qui que ce soit.
- **Les jeux sont petits.** Avec quelques centaines d'images de test par type, les scores
  peuvent varier beaucoup d'un essai à l'autre. Ils montrent que le système marche, pas qu'il
  est fiable.
- **Le thorax ne couvre que la tuberculose**, sur des images d'un seul hôpital.
- **Le genou utilise une version recadrée**, pas les radiographies d'origine.
- **Pas d'identifiant patient pour l'os, la colonne et les dents.** Le découpage se fait par
  image. On ne peut donc pas garantir qu'un même patient n'est pas dans deux groupes.
- **Les dents** : 517 fichiers, 231 numéros de radio (228 radios uniques), et 178 radios ont plusieurs étiquettes.
  Le module dents répond donc **oui ou non pour chacun des 5 problèmes** (carie, dent incluse,
  infection, dent fracturée, couronne ou racine détruite). « Saine » veut dire qu'aucun problème
  n'est détecté.
- **Classes déséquilibrées dans les jeux** : 1 fracture pour environ 5 os sains, très peu de
  genoux en grade 4, seulement 13 dents fracturées. Ces petites classes n'ont que quelques
  images en validation et en test (1 seule dent fracturée en test), donc leurs scores ne veulent
  presque rien dire.
- **Les doublons ne sont pas tous détectés.** L'empreinte visuelle repère les copies identiques
  ou presque. Une copie retournée, tournée ou fortement recadrée peut lui échapper.
- **Le routeur peut tricher.** Chaque type de radio vient d'une seule source (un hôpital, un
  appareil, un format). Le routeur risque d'apprendre à reconnaître la source plutôt que la
  partie du corps. Pour le limiter, toutes les images passent en niveaux de gris et à la même
  taille avant l'entraînement.
- **Les jeux sont déséquilibrés.** Le genou compte des milliers d'images, la colonne 338.
  Sans précaution, le routeur répondrait « genou » trop souvent.
- **Cinq types seulement.** Le système couvre les principales familles de radios, pas toutes.
  L'architecture permet d'en ajouter d'autres.

---

## 6. Organisation du dépôt

| Dossier ou fichier | Rôle |
| --- | --- |
| `app/main.py` | L'API : reçoit l'image, appelle le routeur puis le bon modèle, renvoie le résultat |
| `app/predictors.py` | Les modèles : le routeur, les modèles spécialisés et les faux modèles |
| `app/heatmap.py` | Dessine la carte de chaleur sur la radio |
| `modules.yaml` | La liste des modèles, avec leurs étiquettes, seuils et versions |
| `ui/` | L'interface Streamlit |
| `tests/` | Les tests automatiques |
| `.github/workflows/` | Les vérifications lancées à chaque pull request |
| `docs/` | La présentation du projet et de l'architecture |
| `notebooks/` | L'exploration des données : inventaire (`01_inventaire.ipynb`) et découpage (`02_decoupage.ipynb`) |
| `scripts/` | Les scripts du pipeline de données : `inventaire.py` et `decoupage.py` |
| `dvc.yaml`, `dvc.lock` | Le pipeline DVC et l'empreinte de ses entrées et sorties |
| `data/` | Les images et les découpages (pas dans Git) |
| `models/` | Les modèles entraînés (pas dans Git) |
| `logs/` | Le journal des prédictions (pas dans Git) |

**Ajouter un type de radio** = ajouter un bloc dans `modules.yaml` et fournir son modèle.
Rien d'autre ne change.

---

## 7. Règles de travail

- **Aucune radio dans Git.** Le dossier `data/` est ignoré, et la CI bloque toute image ajoutée
  par erreur.
- On travaille sur une branche, puis on fusionne dans `main` par pull request, une fois les
  vérifications vertes.
- Messages de commit courts, au présent (par exemple « Ajoute le module genou »).

À chaque pull request, GitHub vérifie automatiquement :

1. qu'il n'y a pas d'erreur dans le code (ruff),
2. que les tests passent (pytest),
3. qu'aucune radio n'est dans le dépôt,
4. que la licence est présente.

---

## 8. Citations et licence

### Jeux de données

- Jaeger S. et al., 2014. *Two public chest X-ray datasets for computer-aided screening of
  pulmonary diseases.* Quantitative Imaging in Medicine and Surgery.
  doi:10.3978/j.issn.2223-4292.2014.11.20
- Abedeen I. et al., 2023. *FracAtlas: A Dataset for Fracture Classification, Localization and
  Segmentation of Musculoskeletal Radiographs.* Scientific Data. doi:10.1038/s41597-023-02432-4
- Chen P., 2018. *Knee Osteoarthritis Severity Grading Dataset.* Mendeley Data.
  doi:10.17632/56rmx5bjcr.1. Images issues de l'Osteoarthritis Initiative (OAI).
- Fraiwan M. et al., 2022. *Using deep transfer learning to detect scoliosis and
  spondylolisthesis from x-ray images.* PLoS One. doi:10.1371/journal.pone.0267851
- *Dental OPG XRAY Dataset*, Mendeley Data. doi:10.17632/c4hhrkxytw

### Point de départ

Le sujet s'inspire du projet *X-Ray Diagnosis AI Assistant* du cours Full Stack Deep Learning 2022,
étendu à plusieurs types de radios.

### Licence du code

Tous droits réservés, voir `LICENSE`.
