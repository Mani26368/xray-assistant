# Évaluation : dents

Démonstration technique, non clinique.

- Images de test : 34
- Modèle : époque 1, empreinte 323fa4e89b40
- Découpage : empreinte 5947341ff4dc
- **F1 moyen (macro) : 0.330**

| Classe | Exemples dans le test | Précision | Rappel | F1 | Seuil |
| --- | --- | --- | --- | --- | --- |
| carie | 18 | 0.615 | 0.889 | 0.727 | 0.35 |
| incluse | 14 | 0.417 | 0.357 | 0.385 | 0.70 |
| infection | 4 | 0.000 | 0.000 | 0.000 | 0.29 |
| fracturee | 1 | 0.050 | 1.000 | 0.095 | 0.50 |
| couronne_racine_detruite | 8 | 0.400 | 0.500 | 0.444 | 0.65 |

Précision « non calculable » : le modèle n'a jamais donné cette réponse.
Les seuils ont été choisis sur la validation, pas sur le test.

## Trop peu d'exemples

- **infection** : seulement 4 exemples dans le test. Un seul cas change le rappel de 25 points : ce score ne permet pas de conclure.
- **fracturee** : seulement 1 exemple dans le test. Un seul cas change le rappel de 100 points : ce score ne permet pas de conclure.
- **couronne_racine_detruite** : seulement 8 exemples dans le test. Un seul cas change le rappel de 12 points : ce score ne permet pas de conclure.

![Matrice de confusion](matrice_confusion.png)
