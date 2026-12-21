[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Les modèles spécialisés

Un modèle par type de radio donne le résultat final (par exemple fracture ou pas de fracture).
Le code se trouve dans `training/`.

## Préparer les images

```bash
pip install -r requirements-train.txt
dvc repro                          # produit data/splits.csv
python -m training.prepare_data    # prépare les images
```

`prepare_data.py` ne découpe rien : il suit la colonne `split` de `data/splits.csv`. Les images
abîmées ou retirées n'y figurent pas, elles ne sont donc jamais lues. Il écrit des PNG gris 8 bits
de 224 × 224 (bandes noires pour ne pas déformer) dans `data/<type>/{train,val,test}/<classe>/`.

- Les 5 grades du genou sont regroupés en 3 classes.
- Pour les dents, les lignes d'une même radio unique sont réunies en une image, avec 5 réponses
  oui ou non dans `labels.csv`.
- Les comptes sont dans `data/rapport_preparation.md`.

## Entraîner les modèles

```bash
python -m training.train --type thorax      # ou os, genou, colonne, dents, tous
```

Un ResNet18 pré-entraîné par type, écrit dans `models/<type>/model.pt`. Un point de reprise est
sauvé à chaque époque : relancer la même commande reprend l'entraînement. L'entraînement réel se
fait sur Colab avec `notebooks/03_entrainement_colab.ipynb`.

## Évaluer un modèle

```bash
python -m training.evaluate --type colonne      # ou os, genou, thorax, dents
```

Mesure `models/<type>/model.pt` sur le groupe test de `data/splits.csv` et écrit dans
`reports/<type>/` la précision et le rappel par classe, le F1 moyen (macro) et la matrice de
confusion. Le rapport signale les classes qui ont moins de 10 exemples dans le test.

## Entraîner et évaluer

L'entraînement se fait sur Google Colab avec `notebooks/03_entrainement_colab.ipynb`.

### Les étapes, dans l'ordre

1. Choisir un GPU (menu **Exécution**) et déposer `xray-data.zip` dans le dossier `xray-projet` du Drive.
2. Monter le Drive, copier l'archive, vérifier son empreinte et la décompresser (sections 1 à 3).
3. Récupérer le code et installer les outils (section 4).
4. Produire le découpage train, validation, test avec `dvc repro` (section 5).
5. Préparer les images (section 6).
6. Entraîner un type, puis l'évaluer sur le test (sections 7 et 8, en commençant par la colonne).
   La section 10 fait dents, thorax, os et genou à la suite et s'arrête à la première erreur.
7. Pour la version 2 des dents (section 9) : préparer, entraîner, comparer avec la version 1 **sur la
   validation**, puis seulement ensuite évaluer sur le test.

On n'évalue qu'une fois l'entraînement terminé, et on ne change plus le modèle après avoir vu le test.

### Où sont les fichiers

Tout est écrit sur le Drive, dans `MonDrive/xray-projet/` :

| Dossier | Contenu |
| --- | --- |
| `models` | Modèles de la version 1 (`<type>/model.pt`) et leur historique |
| `models_v2` | Modèle de la version 2 des dents |
| `reports` | Rapports de la version 1 |
| `reports_v2` | Rapport de la version 2 des dents |
| `reprise`, `reprise_v2` | Points de reprise |

Les modèles et les images ne vont jamais dans Git. Les rapports texte sont recopiés dans
[`reports/`](../reports/README.md).

### Reprendre après une coupure de Colab

Un point de reprise est écrit sur le Drive à la fin de chaque époque (un passage sur toutes les images
d'entraînement). Après une coupure :

1. Choisir de nouveau un GPU.
2. Relancer les cellules dans l'ordre : Colab a effacé ses fichiers, mais pas ceux du Drive.
3. Relancer l'entraînement : il repart après la dernière époque finie. L'époque coupée est refaite.

La section 10 saute les types qui ont déjà un rapport.

### Limites

- **Le test des dents a été vu deux fois** (version 1 puis version 2). Le F1 moyen passe de 0.330 à
  0.525, mais la validation, qui sert à choisir, ne montre pas de gain : on ne peut pas affirmer que la
  version 2 est meilleure.
- **Classes rares.** Pour les dents, le test ne contient que 4 infections, 1 dent fracturée et
  8 couronnes ou racines détruites. Ces scores ne permettent pas de conclure.
- **Petits tests.** Colonne : 51 images (F1 moyen 0.901). Dents : 34. Thorax : 99 (0.858). Os : 600
  (0.717). Genou : 1656 (0.755). Avec peu d'images, un score peut beaucoup changer.
- **Une seule source par type.** Rien ne montre que les modèles marchent sur les radios d'un autre
  hôpital ou d'un autre appareil.

Démonstration technique, non clinique.

## Réponses des modèles

| Type | Réponse |
| --- | --- |
| Thorax | Normal ou tuberculose |
| Os | Fracture ou pas de fracture |
| Genou | Gravité de l'arthrose, en 3 niveaux |
| Colonne | Normale, spondylolisthésis ou scoliose |
| Dents | Oui ou non pour chacun des 5 problèmes ; « saine » si aucun |
