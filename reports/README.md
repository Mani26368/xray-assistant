# Résultats sur le groupe test

**Démonstration technique, non clinique.** Ces chiffres ne permettent pas de soigner qui que ce soit.
Le médecin garde la décision.

Le groupe test n'a été regardé qu'**une fois**, à la fin. Les modèles et les seuils ont été choisis sur
la validation. Les chiffres ci-dessous sont recopiés des rapports de chaque type.

## Les 5 types

| Type | Images de test | F1 moyen (macro) | Exactitude | Classes avec moins de 10 exemples dans le test | Détail |
| --- | --- | --- | --- | --- | --- |
| Thorax | 99 | 0.858 | 0.859 | aucune | [rapport](thorax/resume.md) |
| Os | 600 | 0.717 | 0.782 | aucune | [rapport](os/resume.md) |
| Genou | 1656 | 0.755 | 0.752 | aucune | [rapport](genou/resume.md) |
| Colonne | 51 | 0.901 | 0.922 | aucune | [rapport](colonne/resume.md) |
| Dents | 34 | **0.330** | non donnée (5 réponses oui/non) | infection (4), fracturée (1), couronne ou racine détruite (8) | [rapport](dents/resume.md) |

## Ce que veut dire chaque mesure

| Mesure | En mots simples |
| --- | --- |
| Précision | Quand le modèle annonce une classe, à quelle fréquence a-t-il raison ? |
| Rappel | Parmi les vrais cas d'une classe, combien le modèle en trouve-t-il ? |
| F1 | Un seul nombre qui combine précision et rappel. 1 = parfait, 0 = aucun vrai cas trouvé. |
| F1 moyen (macro) | La moyenne des F1 des classes. Une classe rare compte autant qu'une classe fréquente. |
| Exactitude | La part de toutes les réponses qui sont justes. Elle peut sembler bonne même si une classe rare est mal reconnue. |
| Matrice de confusion | Le tableau qui montre quelle classe est confondue avec quelle autre. |
| Seuil (dents) | La probabilité à partir de laquelle un problème est annoncé. |

## Limites

- **Les dents sont un point faible** : F1 moyen de 0.330. Aucune des 4 infections du test n'est trouvée.
- **Trop peu d'exemples** pour certaines classes : avec une seule dent fracturée dans le test, son rappel
  ne pouvait valoir que 0 ou 1. Il ne permet aucune conclusion.
- **Os** : la précision sur la classe « fracture » est de 0.440, donc plus d'une alerte sur deux est fausse.
- **Petits jeux** (colonne : 51 images de test) : les scores pourraient beaucoup changer avec d'autres images.
- Chaque type vient d'**une seule source** : rien ne montre que les modèles marchent sur les radios d'un
  autre hôpital.

Les matrices de confusion sont des images : elles ne sont pas dans Git. Elles sont produites par
`python -m training.evaluate --type <type>`, à côté de chaque `resume.md`.
