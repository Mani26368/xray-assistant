# Assistant IA multi-radiographies

Démonstration technique, non clinique. Un routeur reconnaît le type de radio, l'envoie au modèle
spécialisé correspondant, puis affiche le résultat avec sa confiance et une carte de chaleur Grad-CAM.
Le médecin garde toujours la décision.

Projet de groupe du cours « Déploiement de modèles IA » (M2 IAMD), équipe de 4, sur 5 jours.

## Lancer le projet

Avec Docker (API sur le port 8000, interface sur le port 8501) :

```bash
docker compose up --build
```

Sans Docker :

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
API_URL=http://localhost:8000 streamlit run ui/streamlit_app.py
```

Tests :

```bash
pytest
```

## Architecture

Un routeur reçoit chaque radiographie et choisit le module correspondant au type de radio.
Chaque module est un modèle spécialisé. Si le routeur n'est pas assez sûr, le système renvoie
« type inconnu » au lieu de répondre.

```
Image ──> API FastAPI ──> Routeur ──┬──> Module thorax ──┐
                                    ├──> Module os ──────┤──> Résultat
                                    ├──> Module genou ───┤    (type, diagnostic,
                                    ├──> Module colonne ─┤     confiance, Grad-CAM)
                                    └──> Module dents ───┘
                                    │
                                    └──> « type inconnu » si confiance < seuil
```

| Composant | Rôle | Fichier |
| --- | --- | --- |
| API | Reçoit l'image, renvoie le résultat | `app/main.py` |
| Routeur | Identifie le type de radio | `app/predictors.py`, `modules.yaml` |
| Modules | Un modèle par type, avec son seuil de confiance | `app/predictors.py`, `modules.yaml` |
| Carte de chaleur | Grad-CAM, zone qui a pesé dans la décision | `app/heatmap.py` |
| Interface | Affichage pour le médecin | `ui/streamlit_app.py` |
| Journal | Prédictions, confiances, temps de réponse | `logs/` |
| Données | Images et découpages, non versionnés | `data/` |
| Modèles | Fichiers entraînés, non versionnés | `models/` |

Ajouter un type de radio consiste à ajouter un bloc dans `modules.yaml` et à fournir son modèle.

Les modèles sont actuellement des faux modèles (`backend: mock`), pour développer l'API et
l'interface sans attendre l'entraînement.

## Règles du dépôt

- Aucune image de radio dans Git. Le dossier `data/` est ignoré.
- Travail sur des branches `feature/...`, fusion dans `main` par pull request, tests verts.
- Message de commit court, au présent (par exemple « Ajoute le module genou »).

## Données

### Vue d'ensemble

| Type | Jeu | Source | Licence | Contenu téléchargé |
| --- | --- | --- | --- | --- |
| Thorax | NLM Shenzhen, dossier `CXR_png` | Lister Hill / NLM, data.lhncbc.nlm.nih.gov | Conditions du ReadMe NLM | 662 fichiers PNG |
| Os | FracAtlas | Figshare, doi:10.6084/m9.figshare.22363012 | CC BY 4.0 | 12 261 fichiers |
| Genou | Knee Osteoarthritis Dataset with Severity Grading, Kaggle `shashwatwork` | Dérivé de Chen 2018, doi:10.17632/56rmx5bjcr.1 | CC BY 4.0 | 9 787 fichiers |
| Colonne | Spine X-ray dataset (scoliose, spondylolisthésis, normal) | Mendeley, doi:10.17632/xkt857dsxk.1 | CC BY 4.0 | 7 fichiers |
| Dents | Dental OPG XRAY Dataset | Mendeley, doi:10.17632/c4hhrkxytw | CC BY 4.0 | 2 188 fichiers |

Les comptes sont les fichiers présents dans chaque dossier, tels que relevés par `find`. Ils incluent
annotations, métadonnées et images augmentées.

### Thorax

- Jeu : NLM Shenzhen, dossier `CXR_png`, téléchargé depuis
  https://data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/Shenzhen-Hospital-CXR-Set/CXR_png/
- Rangement : `data/raw/thorax/shenzhen/`
- Montgomery n'est pas utilisé.
- Conditions d'utilisation : `NLM-ChinaCXRSet-ReadMe.docx`, disponible dans le dossier source.

### Os

- Jeu : FracAtlas, téléchargé depuis Figshare (archive `FracAtlas.zip`).
- Rangement : `data/raw/os/`, décompressé sur place.
- Contenu : images radiographiques, annotations de fractures (masques et boîtes), fichier `dataset.csv`.

### Genou

- Jeu : version Kaggle de `shashwatwork`, archive `KneeOsteoarthritis.zip` (212 Mo).
- Rangement : `data/raw/genou/`, décompressé sur place.
- Contenu : radiographies recadrées en 224×224 pixels, répartition en `train/`, `val/`, `test/`
  et `auto_test/`, dossiers par grade KL de 0 à 4.
- Ce jeu est une version dérivée du jeu complet de Chen (Mendeley, 6,68 Go), qui contient les mêmes
  grades KL 0 à 4, issus de l'OAI.

### Colonne

- Jeu : archive `xkt857dsxk-1.zip` téléchargée depuis Mendeley.
- Rangement : `data/raw/colonne/`, décompressé sur place.
- Classes : normal (71 sujets), spondylolisthésis (79), scoliose (188).

### Dents

- Jeu : archive `Dental OPG XRAY Dataset.zip` téléchargée depuis Mendeley.
- Rangement : `data/raw/dents/`, décompressé sur place.
- Contenu : 232 radiographies panoramiques originales et 604 images augmentées, avec étiquettes au format JSON.
- Usage : les images originales uniquement.

### Procédure de reconstitution

1. Télécharger chaque jeu depuis la source indiquée dans le tableau.
2. Décompresser dans `data/raw/<type>/` :
   ```bash
   cd data/raw/os && unzip -q FracAtlas.zip
   ```
3. Vérifier le contenu :
   ```bash
   for d in data/raw/*/; do echo "$d : $(find "$d" -type f | wc -l) fichiers"; done
   ```
4. Les découpages train, validation et test sont à produire par patient, puis versionnés avec DVC.

### Citations

- Jaeger et al., 2014, *Two public chest X-ray datasets for computer-aided screening of pulmonary diseases*,
  doi:10.3978/j.issn.2223-4292.2014.11.20
- Abedeen et al., 2023, *FracAtlas*, Scientific Data, doi:10.1038/s41597-023-02432-4
- Chen, 2018, *Knee Osteoarthritis Severity Grading Dataset*, doi:10.17632/56rmx5bjcr.1 (données issues de l'OAI)
- Fraiwan et al., 2022, *Using deep transfer learning to detect scoliosis and spondylolisthesis from x-ray images*,
  doi:10.1371/journal.pone.0267851
- Rahman et al., 2024, *Dental OPG XRAY Dataset*, doi:10.17632/c4hhrkxytw

## Licence

Tous droits réservés, voir `LICENSE`.
