# Contribuer au projet

[← Retour à l'accueil](README.md)

## Règles de travail

- **Aucune radio dans Git.** Le dossier `data/` est ignoré, et la CI bloque toute image ajoutée
  par erreur. Les données circulent par Drive, vérifiées par leur empreinte SHA256. Seule exception : le
  rapport et la présentation (`rapport/`) contiennent quelques radios d'illustration sous licence libre,
  créditées dans [LICENCES-DONNEES.md](LICENCES-DONNEES.md).
- **Pas de modèle dans Git.** Le dossier `models/` est ignoré. Les modèles passent par Drive et
  le registre MLflow ; seules leurs métriques vont dans `metrics/`.
- On travaille sur une branche, puis on fusionne dans `main` par pull request, une fois les
  vérifications vertes.
- Messages de commit courts, au présent (par exemple « Ajoute le module genou »).
- Pour entraîner un modèle, on utilise `data/splits.csv` : jamais de découpage maison.

## Vérifications automatiques

À chaque pull request, GitHub vérifie :

1. qu'il n'y a pas d'erreur dans le code (ruff),
2. que les tests passent (pytest),
3. qu'aucune radio n'est dans le dépôt,
4. que la licence est présente.

## Organisation du dépôt

| Dossier ou fichier | Rôle |
| --- | --- |
| `app/main.py` | L'API : reçoit l'image, appelle le routeur puis le bon modèle, renvoie le résultat |
| `app/predictors.py` | Les modèles : le routeur, les modèles spécialisés et les faux modèles |
| `app/heatmap.py` | Dessine la carte de chaleur sur la radio |
| `modules.yaml` | La liste des modèles, avec leurs étiquettes, seuils et versions |
| `ui/` | L'interface Streamlit |
| `tests/` | Les tests automatiques |
| `.github/workflows/` | Les vérifications lancées à chaque pull request |
| `rapport/` | Le rapport et la présentation |
| `docs/` | La documentation et la présentation de l'architecture |
| `notebooks/` | L'exploration des données et l'entraînement du routeur |
| `scripts/` | Les scripts du pipeline de données |
| `training/` | Préparation des images, entraînement et évaluation des modèles spécialisés |
| `requirements-train.txt` | Les dépendances de l'entraînement (PyTorch) |
| `reports/` | Les rapports d'évaluation par type (pas dans Git si produits localement) |
| `dvc.yaml`, `dvc.lock` | Le pipeline DVC et l'empreinte de ses entrées et sorties |
| `metrics/` | Les scores des modèles entraînés |
| `data/` | Les images et les découpages (pas dans Git) |
| `models/` | Les modèles entraînés (pas dans Git) |
| `logs/` | Le journal des prédictions (pas dans Git) |

**Ajouter un type de radio** = ajouter un bloc dans `modules.yaml` et fournir son modèle.
Rien d'autre ne change.
