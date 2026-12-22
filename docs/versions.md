[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md) · [API](api.md) · [Format des modèles](format-modeles.md) · [Retour en arrière](retour-en-arriere.md) · [Versions](versions.md)

---

# Les versions des modèles

Démonstration technique, non clinique.

Chaque version de modèle est listée ci-dessous avec son empreinte et ses scores, et enregistrée dans MLflow.
La colonne « Version dans l'API » est celle que montrent `GET /modules`, `model_version` et le journal
(calcul : [Format des modèles](format-modeles.md#la-version-affichée)). Pour passer d'une version à l'autre :
[Retour en arrière](retour-en-arriere.md).

## Les versions

| Modèle | Version | Fichier sur le Drive `xray-projet` | Version dans l'API | F1 moyen (test) | Rôle |
| --- | --- | --- | --- | --- | --- |
| Routeur | v2 (classe « autre ») | `models/router_v2.pt` | `routeur-0dde6280` | 0.9978 (6 classes) | **En service** |
| Routeur | v1 | `models/router.pt` | `routeur-bf90afe0` | 0.9974 | Secours |
| Thorax | v1 | `models/thorax/model.pt` | `thorax-epoque6-cd1e770f` | 0.858 | **En service** |
| Os | v1 | `models/os/model.pt` | `os-epoque4-4557eaac` | 0.717 | **En service** |
| Genou | v1 | `models/genou/model.pt` | `genou-epoque5-c63c456c` | 0.755 | **En service** |
| Colonne | v1 | `models/colonne/model.pt` | `colonne-epoque5-bcde4c9e` | 0.901 | **En service** |
| Dents | v2, seuils en validation croisée | `seuils_cv/dents/model.pt` | `dents-epoque27-05b9d232` | 0.560 | **En service** |
| Dents | v2, seuils de la validation | `models_v2/dents/model.pt` | `dents-epoque27-82d3740c` | 0.525 | Gardée pour comparer |
| Dents | v1 | `models/dents/model.pt` | `dents-epoque1-323fa4e8` | 0.330 | Secours |

Les scores sont recopiés de `reports/README.md`, des `reports/*/resume.md` et de `metrics/router*_metrics.json`.
Toutes les versions viennent du même découpage des données (empreinte `5947341ff4dc`). Le choix des versions
en service vient de `reports/README.md` et de [Le routeur](routeur.md) ; le test sert à mesurer, jamais à choisir.

**Attention aux dents :** dans le dépôt, `models/dents/model.pt` est la copie de la version en service
(`seuils_cv/dents/model.pt` du Drive), alors que sur le Drive, `models/dents/model.pt` est la v1.

## L'historique dans MLflow

Chaque ligne du tableau est une version MLflow (modèles `xray-routeur`, `xray-thorax`, …). La version en
service porte l'alias `prod`, la version de secours l'alias `secours`. Pour chaque version, MLflow garde :

- **réglages** : type, taille d'image, nombre d'époques, meilleure époque, seuils et leur origine (dents) ;
- **scores** : F1 moyen, exactitude, précision, rappel et F1 par classe (routeur : scores et refus) ;
- **données** : empreinte du découpage, empreinte de `dvc.lock`, commit ;
- **fichiers** : le fichier du modèle, le rapport d'évaluation et une note sur ses limites ;
- **version dans l'API** : l'étiquette `version_api`.

La liste est dans `mlops/versions.yaml`. Rien n'est recalculé : les scores sont lus dans les rapports.

```bash
pip install -r requirements-mlops.txt
python -m mlops.enregistrer_mlflow --modeles "C:\chemin\vers\xray-projet" --exiger-fichiers
mlflow ui --backend-store-uri sqlite:///mlflow.db     # puis http://localhost:5000
```

- `--modeles` est le dossier `xray-projet` du Drive (téléchargé, ou monté par Google Drive pour ordinateur).
  Il est obligatoire : le dossier `models/` du dépôt ne contient pas les mêmes fichiers (voir ci-dessus).
- `--exiger-fichiers` refuse d'enregistrer si un fichier manque, ou s'il n'est **pas celui qui a été évalué**
  (son empreinte ne correspond pas à celle du rapport).
- Relancer le script ne crée pas de doublon. `mlflow.db`, `mlruns/` et `mlartifacts/` restent hors de Git.
- **Ajouter une version** : ajouter un bloc dans `mlops/versions.yaml`, puis relancer le script.
