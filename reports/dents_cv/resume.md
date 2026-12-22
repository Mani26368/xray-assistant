# Évaluation : dents

Démonstration technique, non clinique.

- Images de test : 34
- Modèle : époque 27, empreinte 05b9d2320a5a
- Découpage : empreinte 5947341ff4dc
- **F1 moyen (macro) : 0.560**
- Version 2 : images de 448 x 224 pixels.
- Attention : ce test avait déjà été vu deux fois, pour la version 1 puis pour la version 2 avec les seuils de la validation.

| Classe | Exemples dans le test | Précision | Rappel | F1 | Seuil |
| --- | --- | --- | --- | --- | --- |
| carie | 18 | 0.545 | 1.000 | 0.706 | 0.07 |
| incluse | 14 | 0.750 | 0.643 | 0.692 | 0.48 |
| infection | 4 | 1.000 | 0.250 | 0.400 | 0.32 |
| fracturee | 1 | 0.333 | 1.000 | 0.500 | 0.15 |
| couronne_racine_detruite | 8 | 0.500 | 0.500 | 0.500 | 0.31 |

Une radio peut avoir plusieurs problèmes : la somme des exemples par classe peut dépasser le nombre de radios. Une radio sans problème est « saine ».
Origine des seuils : validation croisée, 5 plis de data/plis.csv. Le test n'a pas servi à les choisir.

## Trop peu d'exemples

- **infection** : seulement 4 exemples dans le test. Un seul cas change le rappel de 25 points : ce score ne permet pas de conclure.
- **fracturee** : seulement 1 exemple dans le test. Un seul cas change le rappel de 100 points : ce score ne permet pas de conclure.
- **couronne_racine_detruite** : seulement 8 exemples dans le test. Un seul cas change le rappel de 12 points : ce score ne permet pas de conclure.

![Matrice de confusion](matrice_confusion.png)
