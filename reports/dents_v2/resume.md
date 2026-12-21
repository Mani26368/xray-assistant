# Évaluation : dents

Démonstration technique, non clinique.

- Images de test : 34
- Modèle : époque 27, empreinte 82d3740c9acb
- Découpage : empreinte 5947341ff4dc
- **F1 moyen (macro) : 0.525**
- Version 2 : images de 448 x 224 pixels.
- Attention : ce test avait déjà été vu une fois pour la version 1.

| Classe | Exemples dans le test | Précision | Rappel | F1 | Seuil |
| --- | --- | --- | --- | --- | --- |
| carie | 18 | 0.548 | 0.944 | 0.694 | 0.19 |
| incluse | 14 | 0.632 | 0.857 | 0.727 | 0.17 |
| infection | 4 | 0.250 | 0.250 | 0.250 | 0.24 |
| fracturee | 1 | 0.500 | 1.000 | 0.667 | 0.50 |
| couronne_racine_detruite | 8 | 0.200 | 0.500 | 0.286 | 0.09 |

Précision « non calculable » : le modèle n'a jamais donné cette réponse.
Les seuils ont été choisis sur la validation, pas sur le test.

## Trop peu d'exemples

- **infection** : seulement 4 exemples dans le test. Un seul cas change le rappel de 25 points : ce score ne permet pas de conclure.
- **fracturee** : seulement 1 exemple dans le test. Un seul cas change le rappel de 100 points : ce score ne permet pas de conclure.
- **couronne_racine_detruite** : seulement 8 exemples dans le test. Un seul cas change le rappel de 12 points : ce score ne permet pas de conclure.

![Matrice de confusion](matrice_confusion.png)
