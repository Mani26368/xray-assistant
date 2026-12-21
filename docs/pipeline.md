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
```

| Étape | Script | Produit |
| --- | --- | --- |
| `inventaire` | `scripts/inventaire.py` | `data/inventaire.csv` : une ligne par image (jeu, chemin, étiquette, patient, radio unique) |
| `decoupage` | `scripts/decoupage.py` | `data/splits.csv` : la même chose, avec le groupe train, val ou test |
| `preparer_routeur` | `scripts/preparer_routeur.py` | `data/routeur/` : le jeu réduit du routeur (images 224×224 et manifeste) |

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
| `04_routeur.ipynb` | Entraînement et évaluation du routeur (sur Colab) |
