[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Les données

Les radiographies **ne sont pas dans le dépôt** : leurs licences interdisent de les republier,
et elles sont trop lourdes pour Git. Chacun les télécharge depuis la source (voir [Reproduire les données](reproduire-donnees.md)).

Nous avons choisi **un petit jeu public par type de radio**. Le but est de montrer que le
système fonctionne de bout en bout, pas d'atteindre une qualité médicale.

## Vue d'ensemble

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

## Répartition des étiquettes

| Type | Étiquettes et nombre d'images |
| --- | --- |
| Thorax | normal 326 · tuberculose 336 |
| Os | fracture et pas de fracture, environ 1 fracture pour 5 images sans fracture |
| Genou | KL 0 : 3 253 · KL 1 : 1 495 · KL 2 : 2 175 · KL 3 : 1 086 · KL 4 : 251 |
| Colonne | normal 71 · spondylolisthésis 79 · scoliose 188 |
| Dents | saine 223 · carie 119 · incluse 87 · couronne ou racine détruite 52 · infection 23 · fracturée 13 |

## Thorax : NLM Shenzhen

- **Ce que c'est :** radiographies du thorax de l'hôpital de Shenzhen (Chine), publiées par la
  National Library of Medicine (États-Unis).
- **Étiquette :** dans le nom du fichier. `CHNCXR_0137_0.png` se termine par `0` (normal),
  `CHNCXR_0508_1.png` par `1` (tuberculose).
- **Patient :** le numéro du fichier (`0137`) correspond à un patient.
- **Pourquoi Shenzhen seul :** le jeu prévu au départ réunissait Montgomery et Shenzhen.
  Shenzhen à lui seul apporte 662 images, ce qui suffit pour une démonstration. Montgomery
  (138 images) n'apportait pas assez pour justifier un second téléchargement image par image.

## Os : FracAtlas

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

## Genou : Knee Osteoarthritis Severity Grading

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

## Colonne : Spine X-ray dataset

- **Ce que c'est :** radiographies de la colonne vertébrale de 338 personnes.
- **Étiquette :** le dossier de l'image, `NormalFinal`, `SpondFinal` ou `ScolFinal`.
- **Particularité :** l'archive contient d'autres archives. Seule `ImagesOriginalSize.zip`
  est utilisée. Les autres (`227.zip`, `256.zip`, `299.zip`) sont les mêmes images
  redimensionnées.
- **Attention :** les extensions sont mélangées (`.jpg`, `.JPG`, `.png`). Le code doit les lire
  sans tenir compte des majuscules.

## Dents : Dental OPG XRAY Dataset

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

## Classe autre du routeur (MedMNIST+)

- **Ce que c'est :** des images médicales qui ne sont pas une de nos radios. Trois fichiers de
  MedMNIST+ en 224 × 224 : `organcmnist` (scanner), `breastmnist` (échographie) et `retinamnist`
  (fond de l'œil).
- **Combien :** 900 images, tirées au sort (graine 42) : 200 pour l'entraînement, 50 pour la validation
  et 50 pour le test dans chaque fichier. Elles s'ajoutent aux 13 792 radiographies.
- **À quoi elles servent :** apprendre au routeur v2 à refuser ce qui n'est pas une de nos radios
  ([Le routeur](routeur.md)).

## Contrôle des images : abîmées et doublons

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

## Citations

Les licences et les sources sont dans [LICENCES-DONNEES.md](../LICENCES-DONNEES.md).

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
- Yang J. et al., 2023. *MedMNIST v2: A large-scale lightweight benchmark for 2D and 3D biomedical image
  classification.* Scientific Data. doi:10.1038/s41597-022-01721-8
