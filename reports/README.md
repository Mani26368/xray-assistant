# Résultats sur le groupe test

**Démonstration technique, non clinique.** Ces chiffres ne permettent pas de soigner qui que ce soit.
Le médecin garde la décision.

Les modèles et les seuils ont été choisis sur la validation, et le test n'a été regardé qu'à la fin : une
fois par modèle. Pour les dents, le même test a servi **deux fois** (version 1 puis version 2).
Les chiffres ci-dessous sont recopiés des rapports. La ligne « Dents » du premier tableau est la version 1.

## Les 5 types

| Type | Images de test | F1 moyen (macro) | Exactitude | Classes avec moins de 10 exemples dans le test | Détail |
| --- | --- | --- | --- | --- | --- |
| Thorax | 99 | 0.858 | 0.859 | aucune | [rapport](thorax/resume.md) |
| Os | 600 | 0.717 | 0.782 | aucune | [rapport](os/resume.md) |
| Genou | 1656 | 0.755 | 0.752 | aucune | [rapport](genou/resume.md) |
| Colonne | 51 | 0.901 | 0.922 | aucune | [rapport](colonne/resume.md) |
| Dents | 34 | **0.330** | non donnée (5 réponses oui/non) | infection (4), fracturée (1), couronne ou racine détruite (8) | [rapport](dents/resume.md) |

## Dents : version 1 et version 2

La version 2 garde la forme rectangulaire des radios (448 x 224) et apprend plus doucement.
Les deux sont mesurées sur les mêmes 34 radios de test.

| Classe | Exemples dans le test | F1 version 1 | F1 version 2 |
| --- | --- | --- | --- |
| Carie | 18 | 0.727 | 0.694 |
| Incluse | 14 | 0.385 | 0.727 |
| Infection | 4 | 0.000 | 0.250 |
| Fracturée | 1 | 0.095 | 0.667 |
| Couronne ou racine détruite | 8 | 0.444 | 0.286 |
| **F1 moyen (macro)** | 34 | **0.330** | **0.525** |

| Choix sur la validation | Version 1 | Version 2 |
| --- | --- | --- |
| Meilleur score de validation | 0.526 (époque 1) | 0.507 (époque 27 sur 37) |

Détails : [version 1](dents/resume.md), [version 2](dents_v2/resume.md).

**Ce qu'il faut comprendre :**

- La règle fixée à l'avance était de **choisir sur la validation**. Elle ne montre **aucun gain** pour la
  version 2.
- Le test avait **déjà été vu** pour la version 1 : ce n'est plus une mesure toute neuve.
- Le F1 moyen monte surtout grâce à deux classes. D'abord « fracturée », qui n'a qu'**un seul exemple** :
  ce gain ne veut rien dire. Ensuite « incluse » (14 exemples), qui passe de 0.385 à 0.727.
- La carie et la couronne ou racine détruite baissent.
- **On ne peut donc pas affirmer que la version 2 est meilleure.**
- Les deux versions sont gardées : la **version 1 reste le modèle par défaut**, la version 2 est
  **candidate**. Cela permet de suivre les versions et de revenir en arrière.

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

- **Les dents sont un point faible** : F1 moyen de 0.330 en version 1, qui ne trouve aucune des 4 infections
  du test. La version 2 n'est pas démontrée meilleure.
- **Trop peu d'exemples** pour certaines classes : avec une seule dent fracturée dans le test, son rappel
  ne pouvait valoir que 0 ou 1. Il ne permet aucune conclusion.
- **Os** : la précision sur la classe « fracture » est de 0.440, donc plus d'une alerte sur deux est fausse.
- **Petits jeux** (colonne : 51 images de test) : les scores pourraient beaucoup changer avec d'autres images.
- Chaque type vient d'**une seule source** : rien ne montre que les modèles marchent sur les radios d'un
  autre hôpital.

Les matrices de confusion sont des images : elles ne sont pas dans Git. Elles sont produites par
`python -m training.evaluate --type <type>`, à côté de chaque `resume.md`.
