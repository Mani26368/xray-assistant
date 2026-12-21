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
| **Résultat** | F1 macro supérieur à 0,99 sur le test (valeurs exactes : `metrics/router_metrics.json`) |
| **Seuil de refus** | 0,60 : en dessous, le système répond « type inconnu » |
| **Notebook** | `notebooks/04_routeur.ipynb`, avec les graphiques |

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
- **Refus du hors-sujet limité** : sur des images de bruit, une partie seulement est refusée.
  Le softmax répartit toujours 100 % entre les 5 types, donc un seuil sur la confiance ne
  détecte pas toutes les images qui ne sont pas des radios.

## Les fichiers

| Fichier | Où | Sur Git ? |
| --- | --- | --- |
| `router.pt` (43 Mo) : poids, ordre des classes, taille, normalisation, seuil | `models/`, partagé sur Drive | Non |
| `router_metrics.json` : les scores | `metrics/` | Oui |
| Notebook d'entraînement | `notebooks/04_routeur.ipynb` | Oui |

## Reproduire l'entraînement

1. Produire le jeu réduit : `dvc repro` (étape `preparer_routeur`), puis le compresser :
   `cd data && python -m zipfile -c ../../routeur_224.zip routeur` (le zip est créé hors du dépôt).
2. Déposer `routeur_224.zip` dans Drive, dans `xray-projet`.
3. Ouvrir `notebooks/04_routeur.ipynb` dans Google Colab, activer le GPU T4, puis
   **Exécution > Tout exécuter**.
4. Récupérer `router.pt` dans `models/` et `router_metrics.json` dans `metrics/`.
