# Statistiques des données et baselines

Produit par `scripts/statistiques.py` (étape DVC `statistiques`) à partir de `data/splits.csv`.

**Baseline** : le score d'un modèle qui ne regarde pas l'image. Un modèle spécialisé doit faire nettement mieux sur le même test pour montrer qu'il a appris quelque chose.

**Groupes** : radios uniques (copies d'une même radio réunies) ; pour le genou, patients (2 images par patient). Le découpage se fait par groupe.

## Thorax

| Partie | Images | Groupes | Exemples (images) | normal | tuberculose |
| --- | --- | --- | --- | --- | --- |
| train | 464 | 462 | 464 | 228 | 236 |
| val | 99 | 99 | 99 | 49 | 50 |
| test | 99 | 99 | 99 | 49 | 50 |

**Baseline sur le test** : répondre toujours « tuberculose » (la classe la plus fréquente en train). F1 macro **0.336**, exactitude 0.505.

## Os

| Partie | Images | Groupes | Exemples (images) | pas_de_fracture | fracture |
| --- | --- | --- | --- | --- | --- |
| train | 2817 | 2615 | 2817 | 2318 | 499 |
| val | 598 | 561 | 598 | 488 | 110 |
| test | 600 | 561 | 600 | 494 | 106 |

**Baseline sur le test** : répondre toujours « pas_de_fracture » (la classe la plus fréquente en train). F1 macro **0.452**, exactitude 0.823.

## Genou

| Partie | Images | Groupes | Exemples (images) | kl_0_1 | kl_2 | kl_3_4 |
| --- | --- | --- | --- | --- | --- | --- |
| train | 5778 | 2889 | 5778 | 3332 | 1516 | 930 |
| val | 826 | 413 | 826 | 481 | 212 | 133 |
| test | 1656 | 828 | 1656 | 935 | 447 | 274 |

**Baseline sur le test** : répondre toujours « kl_0_1 » (la classe la plus fréquente en train). F1 macro **0.241**, exactitude 0.565.

## Colonne

| Partie | Images | Groupes | Exemples (images) | normal | spondylolisthesis | scoliose |
| --- | --- | --- | --- | --- | --- | --- |
| train | 236 | 236 | 236 | 49 | 55 | 132 |
| val | 51 | 51 | 51 | 11 | 12 | 28 |
| test | 51 | 51 | 51 | 11 | 12 | 28 |

**Baseline sur le test** : répondre toujours « scoliose » (la classe la plus fréquente en train). F1 macro **0.236**, exactitude 0.549.

## Dents

Une radio peut avoir plusieurs problèmes : la somme des exemples par classe peut dépasser le nombre de radios. Une radio sans problème est « saine ».

| Partie | Images | Groupes | Exemples (radios) | carie | incluse | infection | fracturee | couronne_racine_detruite | sans problème |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 365 | 160 | 160 | 81 | 61 | 17 | 12 | 36 | 32 |
| val | 74 | 34 | 34 | 20 | 11 | 2 | 0 | 8 | 8 |
| test | 78 | 34 | 34 | 18 | 14 | 4 | 1 | 8 | 7 |

**Baseline sur le test** : répondre toujours « oui » pour chaque problème. F1 macro **0.385**.
F1 par classe : carie 0.692, incluse 0.583, infection 0.211, fracturee 0.057, couronne_racine_detruite 0.381.
Moins de 10 exemples en test (scores peu fiables) : infection, fracturee, couronne_racine_detruite.
