[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Limites](limites.md)

---

# Limites

Ce que le projet ne garantit pas, et pourquoi.

- **Ce n'est pas un outil médical.** Les résultats ne doivent pas servir à soigner qui que ce soit.
- **Les jeux sont petits.** Avec quelques centaines d'images de test par type, les scores
  peuvent varier beaucoup d'un essai à l'autre. Ils montrent que le système marche, pas qu'il
  est fiable.
- **Le thorax ne couvre que la tuberculose**, sur des images d'un seul hôpital.
- **Le genou utilise une version recadrée**, pas les radiographies d'origine.
- **Pas d'identifiant patient pour l'os, la colonne et les dents.** Le découpage se fait par
  image. On ne peut donc pas garantir qu'un même patient n'est pas dans deux groupes.
- **Les dents** : 517 images pour seulement 231 radios, et 178 radios ont plusieurs étiquettes.
  Le module dents doit choisir : garder une seule étiquette par radio, ou en prédire plusieurs.
- **Classes déséquilibrées dans les jeux** : 1 fracture pour environ 5 os sains, très peu de
  genoux en grade 4, seulement 13 dents fracturées. Ces petites classes n'ont que quelques
  images en validation et en test (1 seule dent fracturée en test), donc leurs scores ne veulent
  presque rien dire.
- **Les doublons ne sont pas tous détectés.** L'empreinte visuelle repère les copies identiques
  ou presque. Une copie retournée, tournée ou fortement recadrée peut lui échapper.
- **Le routeur peut tricher.** Chaque type de radio vient d'une seule source (un hôpital, un
  appareil, un format). Le routeur risque d'apprendre à reconnaître la source plutôt que la
  partie du corps. Pour le limiter, toutes les images passent en niveaux de gris et à la même
  taille avant l'entraînement.
- **Les jeux sont déséquilibrés.** Le genou compte des milliers d'images, la colonne 338.
  Sans précaution, le routeur répondrait « genou » trop souvent.
- **Cinq types seulement.** Le système couvre les principales familles de radios, pas toutes.
  L'architecture permet d'en ajouter d'autres.
