[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Le pipeline de données

Tout ce qui transforme les données brutes en fichiers utilisables par les modèles passe par un
**pipeline DVC**. Une seule commande refait toute la chaîne, et produit toujours les mêmes fichiers
à partir des mêmes données.

## Lancer le pipeline

Depuis la racine du dépôt, une fois les [données brutes](reproduire-donnees.md) en place :

```bash
pip install dvc imagehash scipy pandas
dvc repro
dvc status        # doit répondre : Data and pipelines are up to date.
```

## Les étapes

```
data/raw/ ──> inventaire ──> data/inventaire.csv ──> decoupage ──> data/splits.csv ──> preparer_routeur ──> data/routeur/

data/autre/medmnist/ ──> preparer_autre ──> data/routeur_autre/

data/splits.csv ──> statistiques ──> metrics/statistiques.json et .md
data/splits.csv ──> plis ──> data/plis.csv
```

La seconde chaîne est indépendante : la classe « autre » du routeur v2 ne change ni l'inventaire,
ni le découpage, ni les images des 5 types.

| Étape | Script | Produit |
| --- | --- | --- |
| `inventaire` | `scripts/inventaire.py` | `data/inventaire.csv` : une ligne par image (jeu, chemin, étiquette, patient, radio unique) |
| `decoupage` | `scripts/decoupage.py` | `data/splits.csv` : la même chose, avec le groupe train, val ou test |
| `preparer_routeur` | `scripts/preparer_routeur.py` | `data/routeur/` : le jeu réduit du routeur (images 224×224 et manifeste) |
| `preparer_autre` | `scripts/preparer_autre.py` | `data/routeur_autre/` : 900 images « autre » pour le routeur v2 (224×224 en gris et manifeste) |
| `statistiques` | `scripts/statistiques.py` | `metrics/statistiques.json` et `.md` (dans Git) : exemples par type, partie et classe, et baseline de chaque type |
| `plis` | `scripts/plis.py` | `data/plis.csv` : 5 plis de validation croisée sur train et val, par radio unique |

Les étapes sont décrites dans `dvc.yaml`. Le fichier `dvc.lock` (dans Git) garde l'empreinte des
données brutes, des scripts et des fichiers produits : il prouve quel fichier vient de quelles
données et de quel code. Si un script ou une donnée change, `dvc status` le signale, et `dvc repro`
relance seulement les étapes concernées.

## Le découpage entraînement, validation et test

Les images sont réparties en trois groupes : entraînement (le modèle apprend), validation
(on règle le modèle) et test (on mesure le résultat final).

**Règle : un même patient, et une même radio, ne se trouvent jamais dans deux groupes.** Sinon,
le modèle reconnaît le patient ou la radio au lieu d'apprendre, et le score de test est faussé.

- **Genou :** on garde le découpage Kaggle, déjà fait par patient (environ 70 / 10 / 20).
- **Thorax, os, colonne, dents :** 70 % train, 15 % val, 15 % test, tiré au sort **par radio
  unique** (colonne `groupe`) et **par étiquette** (chaque groupe garde les mêmes proportions de
  chaque classe). La graine est fixée (42) : le découpage est toujours le même.

| Type | Train | Val | Test |
| --- | --- | --- | --- |
| Thorax | 464 | 99 | 99 |
| Os | 2 817 | 598 | 600 |
| Genou | 5 778 | 826 | 1 656 |
| Colonne | 236 | 51 | 51 |
| Dents | 365 | 74 | 78 |

Contrôle automatique : `scripts/decoupage.py` s'arrête si un patient ou une radio se retrouve
dans deux groupes.

**Le routeur et les modules utilisent tous `data/splits.csv`.** Une image de test reste une
image de test partout. Ne refaites pas de découpage de votre côté.

## Les baselines

`metrics/statistiques.md` donne, pour chaque type, le score d'un modèle qui **ne regarde pas
l'image** : répondre toujours la classe la plus fréquente en train, ou, pour les dents, répondre
toujours « oui » pour chaque problème. C'est la référence minimale : un modèle spécialisé doit
faire nettement mieux sur le même test.

| Type | Baseline sur le test (F1 macro) |
| --- | --- |
| Thorax | 0,336 |
| Os | 0,452 |
| Genou | 0,241 |
| Colonne | 0,236 |
| Dents | 0,385 |

Le rapport signale aussi les classes avec moins de 10 exemples en test, dont les scores sont peu
fiables. Il compte les exemples comme l'évaluation des modèles : par image, sauf pour les dents,
où les images d'une même radio sont réunies.

## Les plis de validation croisée

Les petits jeux ont très peu d'images en validation : pour les dents, 34 radios, dont **aucune**
dent fracturée et seulement 2 infections. Un seuil choisi sur cette seule validation n'est pas
fiable. `data/plis.csv` répartit train et val en **5 plis**, sans toucher au test :

- **par radio unique** : une radio ou un patient est dans un seul pli ;
- **par étiquette** : chaque radio est rangée selon sa classe la plus rare, puis chaque classe est
  répartie entre les 5 plis (2 ou 3 dents fracturées par pli) ;
- **graine 42** : toujours les mêmes plis.

Usage : choisir les seuils et comparer les versions d'un modèle en validation croisée sur ces plis,
puis évaluer **une seule fois** la version retenue sur le test. Le test reste ainsi une mesure
indépendante (voir [Limites](limites.md)).

Pour les dents, `training/seuils_cv.py` le fait : 5 entraînements (un par pli tenu à l'écart),
des prédictions « hors pli » sur toutes les radios de train et val, le choix des seuils sur elles,
puis une copie du modèle final avec ces seuils.

```bash
python -m training.seuils_cv --modele models_v2/dents/model.pt --sortie seuils_cv
python -m training.evaluate --type dents --modele seuils_cv/dents/model.pt --rapports reports_cv
```

## Scripts et notebooks

| | Notebooks (`notebooks/`) | Scripts (`scripts/`) |
| --- | --- | --- |
| Rôle | Expliquer comment les données ont été explorées et pourquoi chaque choix a été fait | Produire les fichiers |
| Qui les lance | Une personne qui veut comprendre | DVC, avec `dvc repro` |

En cas de changement, c'est le script qu'on modifie : **les scripts font foi.**

| Notebook | Contenu |
| --- | --- |
| `01_inventaire.ipynb` | Inventaire des cinq jeux, correction des images de l'os mal rangées |
| `02_decoupage.ipynb` | Découpage par patient et contrôle de fuite |
| `03_controle_images.ipynb` | Images abîmées, doublons, choix des seuils de l'empreinte visuelle |
| `04_routeur.ipynb` | Entraînement et évaluation du routeur v1 (sur Colab) |
| `05_routeur_v2.ipynb` | Routeur v2 avec la classe « autre », comparé à la v1 (sur Colab) |
