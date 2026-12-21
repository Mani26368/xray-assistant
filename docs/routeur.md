[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Le routeur

Le routeur est le premier modèle du système : il dit de quel type de radio il s'agit (thorax, os,
genou, colonne ou dents), pour envoyer l'image au bon modèle spécialisé.

## En bref

| | |
| --- | --- |
| **Modèle** | ResNet18 pré-entraîné sur ImageNet, dernière couche à 5 sorties (transfert d'apprentissage) |
| **Données** | Jeu réduit de 3 026 images (étape `preparer_routeur`), qui respecte `data/splits.csv` |
| **Entraînement** | Google Colab, GPU T4, 8 époques, graine 42 |
| **Résultat** | F1 macro de 1,0 en validation et de 0,9974 sur le test (`metrics/router_metrics.json`) |
| **Seuil de refus** | 0,60 : en dessous, le système répond « type inconnu » |
| **Notebook** | `notebooks/04_routeur.ipynb`, avec les graphiques |
| **Dans l'API** | `app/torch_router.py`, activé par `backend: torch` dans `modules.yaml` |

## Les données du routeur

- **Une image par radio unique** : une même radio n'est pas vue plusieurs fois.
- **Au plus 600 / 150 / 150 images par type** (train / val / test) : le genou (8 260 images)
  ne domine plus les autres types.
- **Niveaux de gris, 224 × 224 pixels** : la taille attendue par le modèle pré-entraîné.

| Type | Train | Val | Test |
| --- | --- | --- | --- |
| Colonne | 236 | 51 | 51 |
| Dents | 160 | 34 | 34 |
| Genou | 600 | 150 | 150 |
| Os | 600 | 150 | 150 |
| Thorax | 462 | 99 | 99 |

Les dents et la colonne restent minoritaires : ce sont de petits jeux.

## Les choix d'entraînement

- **Transfert d'apprentissage** : ResNet18 sait déjà reconnaître des formes et des textures.
  On remplace sa dernière couche et on le réentraîne sur nos radios.
- **Pondération des types** : chaque type pèse dans la perte à l'inverse de son nombre
  d'images (dents 2,57, genou 0,69). Sans cela, le routeur favoriserait les types fréquents.
- **Augmentation**, en entraînement seulement : recadrage, rotation, luminosité et contraste.
  Le routeur doit reconnaître la partie du corps, quels que soient les réglages de l'appareil.
- **Choix sur la validation** : on garde la meilleure époque selon le F1 macro en validation.
  Le test ne sert jamais à faire un choix.

## Ce que montrent les graphiques

Les quatre graphiques sont dans `notebooks/04_routeur.ipynb`. Aucune radio n'y est affichée.

| Graphique | Ce qu'il montre |
| --- | --- |
| Images d'entraînement par type | Le déséquilibre, et le poids donné à chaque type |
| Courbes d'apprentissage | La perte chute dès la première époque ; le F1 en validation reste élevé, sans surajustement visible |
| Matrice de confusion | Le routeur ne confond presque jamais les types |
| Confiance contre bruit | Les vraies radios sont toutes au-dessus du seuil ; les images de bruit tombent des deux côtés |

## Limites

- **Risque de raccourci** : chaque type vient d'une seule source (un hôpital, un format, un
  cadrage). Le routeur reconnaît peut-être en partie la source plutôt que la partie du corps.
  Le test, issu des mêmes sources, ne peut pas le révéler : il faudrait des radios d'autres
  hôpitaux. Les cartes Grad-CAM aideront à voir quelles zones le modèle regarde.
- **Refus du hors-sujet limité** : sur 32 images de bruit, 23 sont refusées et 9 passent le seuil.
  Le softmax répartit toujours 100 % entre les 5 types, donc un seuil sur la confiance ne
  détecte pas toutes les images qui ne sont pas des radios.

## Les résultats

| Mesure | Valeur |
| --- | --- |
| F1 macro en validation | 1,0 |
| F1 macro sur le test (484 images) | 0,9974 |
| Vraies radios de test refusées (sous 0,60) | 0 |
| Images de bruit refusées | 23 sur 32 |

## Le routeur dans l'API

La classe `TorchRouter` (`app/torch_router.py`) charge `models/router.pt` et respecte le contrat
du dépôt : `predict(image)` renvoie `(type de radio, confiance)`. Le refus « type inconnu » sous
0,60 reste géré par l'API.

- **Même prétraitement qu'à l'entraînement** : la fonction commune `vers_gris_8_bits`
  (`app/pretraitement.py`, qui gère les radios 16 bits et l'orientation EXIF), puis le
  redimensionnement direct en 224 × 224, les 3 canaux et la normalisation enregistrés dans
  `router.pt`. Le routeur n'utilise pas les bandes noires des modules, car il n'a pas été entraîné
  avec.
- **Chargement sûr** : `torch.load(..., weights_only=True)` ne lit que des poids et des valeurs
  simples.
- **Contrôle au démarrage** : si le routeur connaît un type absent de `modules.yaml`, l'API refuse
  de démarrer avec un message clair.
- **Version** : une empreinte du fichier (par exemple `routeur-bf90afe0`), notée dans le journal
  des prédictions.

Pour l'activer, dans `modules.yaml` :

```yaml
router:
  backend: torch
  path: models/router.pt
  threshold: 0.60
```

## Les tests

`tests/test_torch_router.py` vérifie le contrat, le prétraitement, la stabilité des réponses,
les radios 16 bits, le refus de types incohérents, l'absence du fichier et le branchement dans
`build_router()`. Ces tests sont ignorés automatiquement dans la CI, qui n'a ni PyTorch ni le
modèle (il n'est pas dans Git), et tournent en local avec `pytest`.

## Les fichiers

| Fichier | Où | Sur Git ? |
| --- | --- | --- |
| `router.pt` (43 Mo) : poids, ordre des classes, taille, normalisation, seuil | `models/`, partagé sur Drive | Non |
| `router_metrics.json` : les scores | `metrics/` | Oui |
| Notebook d'entraînement | `notebooks/04_routeur.ipynb` | Oui |
| Le routeur dans l'API | `app/torch_router.py` | Oui |
| Ses tests | `tests/test_torch_router.py` | Oui |

## Reproduire l'entraînement

1. Produire le jeu réduit : `dvc repro` (étape `preparer_routeur`), puis le compresser :
   `cd data && python -m zipfile -c ../../routeur_224.zip routeur` (le zip est créé hors du dépôt).
2. Déposer `routeur_224.zip` dans Drive, dans `xray-projet`.
3. Ouvrir `notebooks/04_routeur.ipynb` dans Google Colab, activer le GPU T4, puis
   **Exécution > Tout exécuter**.
4. Récupérer `router.pt` dans `models/` et `router_metrics.json` dans `metrics/`.
