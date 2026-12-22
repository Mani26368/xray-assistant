[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Limites

Ce que le projet ne garantit pas, et pourquoi.

## Le système

- **Ce n'est pas un outil médical.** Les résultats ne doivent pas servir à soigner qui que ce soit.
- **Cinq types seulement.** Le système couvre les principales familles de radios, pas toutes.
  L'architecture permet d'en ajouter d'autres.

## Les données

- **Les jeux sont petits.** Avec quelques centaines d'images de test par type, les scores
  peuvent varier beaucoup d'un essai à l'autre. Ils montrent que le système marche, pas qu'il
  est fiable.
- **Le thorax ne couvre que la tuberculose**, sur des images d'un seul hôpital.
- **Le genou utilise une version recadrée**, pas les radiographies d'origine.
- **Une partie de la colonne est photographiée.** 69 radios de colonne sur 338 sont des photos de
  films radiographiques, teintées sur toute l'image (bleu, jaune). Elles sont passées en gris avant
  d'être utilisées, mais leur qualité est plus faible que celle d'un fichier de radio d'origine.
- **Pas d'identifiant patient pour l'os, la colonne et les dents.** Le découpage se fait par
  image. On ne peut donc pas garantir qu'un même patient n'est pas dans deux groupes.
- **Les dents** : 517 fichiers, 231 numéros de radio (228 radios uniques), et 178 radios ont plusieurs
  étiquettes. Le module dents répond donc **oui ou non pour chacun des 5 problèmes** (carie, dent
  incluse, infection, dent fracturée, couronne ou racine détruite). « Saine » veut dire qu'aucun
  problème n'est détecté.
- **Classes déséquilibrées dans les jeux** : 1 fracture pour environ 5 os sains, très peu de
  genoux en grade 4, seulement 13 dents fracturées. Ces petites classes n'ont que quelques
  images en validation et en test (1 seule dent fracturée en test), donc leurs scores ne veulent
  presque rien dire.
- **Les jeux sont déséquilibrés.** Le genou compte des milliers d'images, la colonne 338.
  Sans précaution, le routeur répondrait « genou » trop souvent.
- **Les doublons ne sont pas tous détectés.** L'empreinte visuelle repère les copies identiques
  ou presque. Une copie retournée, tournée ou fortement recadrée peut lui échapper.

## Le routeur

- **Le routeur peut tricher.** Chaque type de radio vient d'une seule source (un hôpital, un
  appareil, un format). Le routeur risque d'apprendre à reconnaître la source plutôt que la
  partie du corps. Pour le limiter, toutes les images passent en niveaux de gris et à la même
  taille avant l'entraînement. Le test, issu des mêmes sources, ne peut pas le révéler.
- **Le F1 de 1,0 du routeur est donc à prendre avec prudence.** Chaque type de radio vient d'une seule
  source, et le test vient des mêmes sources : un routeur qui reconnaîtrait l'hôpital ou l'appareil
  plutôt que la partie du corps obtiendrait aussi 1,0. Seul un test sur des radios d'autres sources
  (un autre hôpital, un autre appareil) pourrait montrer s'il reconnaît vraiment la partie du corps.
- **Le refus des images hors sujet est partiel.** Le routeur v2 refuse 149 images médicales
  « autre » sur 150 (scanner, échographie, fond de l'œil), le bruit et les captures d'écran testés.
  Mais les images unies (toute noire, toute blanche, grise) passent encore, et une photo de
  téléphone sur deux a été classée « genou » à 0,849 : le routeur n'a jamais vu de photo ordinaire.
  Ce test porte sur 9 images seulement (voir [Le routeur](routeur.md#test-sur-des-images-hors-sujet)).
- **Une partie du corps jamais vue ne peut pas être reconnue.** Une radio du crâne, du bassin ou
  du rachis cervical ressemble à une radio : le routeur la classera probablement dans l'un des
  5 types, avec une confiance qui peut dépasser le seuil, puis le module de ce type répondra.
  Seul l'ajout de ces parties du corps (comme nouveaux types ou dans « autre ») corrigerait ce cas.
- **La classe « autre » ne contient que d'autres modalités médicales** (scanner, échographie,
  fond de l'œil). Elle n'apprend pas au routeur à refuser une radio d'une partie du corps non prévue.
- **Un contrôle par la couleur a été écarté.** Refuser les images en couleur aurait aussi refusé
  les radios de colonne photographiées. La classe « autre » a été préférée.
- **Les images « autre » de scanner viennent de peu de patients.** MedMNIST ne donne pas
  l'identifiant du patient de chaque coupe : les 200 coupes d'entraînement peuvent venir de
  quelques scanners seulement. Le découpage de MedMNIST, fait par scanner, évite au moins qu'un
  même patient soit en entraînement et en test.
