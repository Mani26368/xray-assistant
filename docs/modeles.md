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

## Réponses des modèles

| Type | Réponse |
| --- | --- |
| Thorax | Normal ou tuberculose |
| Os | Fracture ou pas de fracture |
| Genou | Gravité de l'arthrose, en 3 niveaux |
| Colonne | Normale, spondylolisthésis ou scoliose |
| Dents | Oui ou non pour chacun des 5 problèmes ; « saine » si aucun |
