# Résultats sur le groupe test

**Démonstration technique, non clinique.** Ces chiffres ne permettent pas de soigner qui que ce soit.
Le médecin garde la décision.

Les modèles et les seuils ont été choisis sans regarder le test, qui n'a servi qu'à la fin. Pour les dents,
le même test a servi **trois fois** (version 1, version 2, puis version 2 avec les seuils de la validation
croisée). Les chiffres ci-dessous sont recopiés des rapports.

**Baseline** : le score d'un modèle qui ne regarde pas l'image (toujours la classe la plus fréquente, ou
pour les dents toujours « oui »), calculé sur le même test par `scripts/statistiques.py`
(`metrics/statistiques.md`). Un modèle doit faire nettement mieux pour montrer qu'il a appris quelque chose.

## Les 5 types

| Type | Images de test | F1 moyen (macro) | Baseline | Exactitude | Classes avec moins de 10 exemples dans le test | Détail |
| --- | --- | --- | --- | --- | --- | --- |
| Thorax | 99 | 0.858 | 0.336 | 0.859 | aucune | [rapport](thorax/resume.md) |
| Os | 600 | 0.717 | 0.452 | 0.782 | aucune | [rapport](os/resume.md) |
| Genou | 1656 | 0.755 | 0.241 | 0.752 | aucune | [rapport](genou/resume.md) |
| Colonne | 51 | 0.901 | 0.236 | 0.922 | aucune | [rapport](colonne/resume.md) |
| Dents (modèle retenu : v2, seuils en validation croisée) | 34 radios | **0.560** | 0.385 | non donnée (5 réponses oui/non) | infection (4), fracturée (1), couronne ou racine détruite (8) | [rapport](dents_cv/resume.md) |

Les quatre premiers modèles dépassent nettement leur baseline. Pour les dents, voir ci-dessous.

## Dents : trois versions

| Version | F1 sur le test (34 radios) | F1 hors pli (194 radios) | Comparé à la baseline |
| --- | --- | --- | --- |
| Baseline : toujours « oui » | 0.385 | 0.378 | – |
| Version 1 (images carrées) | 0.330 | non mesuré | **en dessous** sur le test |
| Version 2, seuils de la validation | 0.525 | 0.379 | égale hors pli |
| **Version 2, seuils en validation croisée** | **0.560** | **0.466** | **au-dessus sur les deux** |

**Le modèle retenu est la version 2 avec les seuils de la validation croisée** : c'est la seule version au-dessus
de la baseline sur le test et sur les prédictions hors pli. La version 1 est en dessous de la baseline sur le test :
elle ne reste qu'en secours. Les trois fichiers sont gardés pour comparer et revenir en arrière.

**La validation croisée** (`training/seuils_cv.py`, plis de `data/plis.csv`) : la validation ne contient que
34 radios, dont aucune dent fracturée et 2 infections. Les seuils sont donc choisis sur les prédictions
« hors pli » des 194 radios de train et val : 5 modèles, chacun entraîné sans le pli qu'il prédit.

| Classe | Seuil de la validation | F1 hors pli | Seuil de la validation croisée | F1 hors pli | F1 sur le test |
| --- | --- | --- | --- | --- | --- |
| Carie | 0.19 | 0.681 | 0.07 | 0.687 | 0.706 |
| Incluse | 0.17 | 0.635 | 0.48 | 0.696 | 0.692 |
| Infection | 0.24 | 0.179 | 0.32 | 0.255 | 0.400 |
| Fracturée | 0.50 | 0.000 | 0.15 | 0.226 | 0.500 |
| Couronne ou racine détruite | 0.09 | 0.398 | 0.31 | 0.465 | 0.500 |

Les nouveaux seuils donnent beaucoup moins de fausses alertes : pour « couronne ou racine détruite »,
4 faux « oui » sur le test au lieu de 16. Le F1 hors pli avec les nouveaux seuils est mesuré sur les radios qui
ont servi à les choisir : il est un peu optimiste. Le test le confirme, mais avec très peu de cas.

### Version 1 et version 2 (avant la validation croisée)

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

- **Les dents sont un point faible.** La version 1 fait moins bien que la baseline (0.330 contre 0.385). Le modèle
  retenu la dépasse (0.560 sur le test, 0.466 hors pli contre 0.378), mais reste faible.
- **La carie n'est pas apprise** : son meilleur seuil est 0.07, ce qui revient à répondre « oui » presque toujours,
  et son F1 est égal à celui de la baseline. Le modèle ne sait pas repérer une carie sur une radio de toute la
  mâchoire.
- **Le test des dents a servi trois fois** : ce n'est plus une mesure neuve. Les seuils et le choix du modèle n'ont
  pas utilisé le test, mais les écarts entre versions sur 34 radios ne prouvent rien seuls.
- **Trop peu d'exemples** pour certaines classes : avec une seule dent fracturée dans le test, son rappel
  ne pouvait valoir que 0 ou 1. Il ne permet aucune conclusion.
- **Os** : la précision sur la classe « fracture » est de 0.440, donc plus d'une alerte sur deux est fausse.
- **Petits jeux** (colonne : 51 images de test) : les scores pourraient beaucoup changer avec d'autres images.
- Chaque type vient d'**une seule source** : rien ne montre que les modèles marchent sur les radios d'un
  autre hôpital.

Les matrices de confusion sont des images : elles ne sont pas dans Git. Elles sont produites par
`python -m training.evaluate --type <type>`, à côté de chaque `resume.md`.
