[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Le routeur

Le routeur est le premier modèle du système : il dit de quel type de radio il s'agit (thorax, os,
genou, colonne ou dents), pour envoyer l'image au bon modèle spécialisé. Quand l'image n'est pas
une de ces radios, le système refuse de répondre (« type inconnu »).

Deux versions existent. **La v2 est la version recommandée** ; la v1 reste disponible pour comparer
et pour revenir en arrière.

## En bref

| | v1 | v2 |
| --- | --- | --- |
| **Classes** | 5 types de radio | 5 types de radio + **« autre »** (images médicales qui ne sont pas une de nos radios) |
| **Modèle** | ResNet18 pré-entraîné sur ImageNet, transfert d'apprentissage | Le même, avec 6 sorties |
| **Données** | 3 026 images (étape `preparer_routeur`) | Les mêmes + 900 images « autre » (étape `preparer_autre`) |
| **Entraînement** | Colab, GPU T4, 8 époques, graine 42 | Identique |
| **Seuil de refus** | 0,60 | 0,60 |
| **Notebook** | `notebooks/04_routeur.ipynb` | `notebooks/05_routeur_v2.ipynb` |
| **Fichiers** | `models/router.pt`, `metrics/router_metrics.json` | `models/router_v2.pt`, `metrics/router_v2_metrics.json` |

## Pourquoi une v2

Testée dans l'API complète, la v1 a classé une image de bruit coloré comme un **genou**, avec
0,967 de confiance : le système aurait donné un diagnostic de genou sur une image qui n'est pas
une radio. Un réseau entraîné sur 5 classes répartit toujours 100 % entre ces 5 classes, même
pour une image qui n'en est aucune. Le seuil de confiance ne suffit donc pas.

**Piste écartée : un contrôle par la couleur.** Une radio est en gris, donc on pensait refuser les
images en couleur. La mesure sur nos données l'a contredit : 69 radios de colonne sur 338 sont des
photos de films radiographiques, teintées sur toute l'image. Ce contrôle aurait refusé de vraies
radios. Il n'a pas été adopté.

**Solution retenue : une classe « autre »**, qui apprend au routeur ce qui **n'est pas** une de
nos radios. Les images viennent de MedMNIST+ (voir [Les données](donnees.md#classe-autre-du-routeur-medmnist)) :
uniquement de l'imagerie médicale, pour que le routeur apprenne les cas les plus proches d'une radio.

## Les données du routeur

- **Une image par radio unique** : une même radio n'est pas vue plusieurs fois.
- **Au plus 600 / 150 / 150 images par type** (train / val / test) : le genou (8 260 images)
  ne domine plus les autres types.
- **Niveaux de gris, 224 × 224 pixels** : la taille attendue par le modèle pré-entraîné. Les images
  « autre » passent par le même traitement, y compris le fond de l'œil qui est en couleur à
  l'origine : le routeur ne peut pas les reconnaître à leur format, seulement à leur contenu.

| Classe | Train | Val | Test |
| --- | --- | --- | --- |
| Colonne | 236 | 51 | 51 |
| Dents | 160 | 34 | 34 |
| Genou | 600 | 150 | 150 |
| Os | 600 | 150 | 150 |
| Thorax | 462 | 99 | 99 |
| Autre (v2 seulement) | 600 | 150 | 150 |

Les 5 types gardent exactement les mêmes images dans les deux versions. Les images « autre » sont
tirées au sort (graine 42) : 200 / 50 / 50 dans chacun des trois fichiers MedMNIST, en gardant le
découpage de MedMNIST.

## Les choix d'entraînement

- **Transfert d'apprentissage** : ResNet18 sait déjà reconnaître des formes et des textures.
  On remplace sa dernière couche et on le réentraîne sur nos images.
- **Pondération des classes** : chaque classe pèse dans la perte à l'inverse de son nombre
  d'images. Sans cela, le routeur favoriserait les classes fréquentes.
- **Augmentation**, en entraînement seulement : recadrage, rotation, luminosité et contraste.
  Le routeur doit reconnaître la partie du corps, quels que soient les réglages de l'appareil.
- **Choix sur la validation** : on garde la meilleure époque selon le F1 macro en validation.
  Le test ne sert jamais à faire un choix.
- **Même protocole pour la v1 et la v2** (mêmes images des 5 types, mêmes réglages, même graine) :
  seule la classe « autre » change, donc l'écart entre les deux versions vient d'elle.

## Les résultats

Les deux versions sont mesurées comme l'API les utilise : le type de radio le plus probable et sa
confiance, avec un refus sous 0,60.

| Mesure | v1 | v2 |
| --- | --- | --- |
| F1 macro en validation | 1,0 (5 classes) | 1,0 (6 classes) |
| F1 macro sur le test, 6 classes | – | 0,9978 |
| F1 macro sur les 5 types de radio (484 images de test) | 0,9974 | 1,0 |
| Vraies radios de test refusées à tort | 0 sur 484 | 0 sur 484 |
| Images « autre » du test refusées | – | 149 sur 150 |
| Images de bruit du notebook refusées | 23 sur 32 | 4 sur 32 |
| **Image de bruit envoyée à l'API** | **acceptée : « genou », confiance 0,967** | **refusée : confiance 0,022** |
| Radio du thorax envoyée à l'API | thorax, confiance 0,999 | thorax, confiance 0,99998 |

**Comment lire ces résultats :**

- **Pas de régression** : la v2 classe les 5 types aussi bien que la v1, et ne refuse aucune vraie radio.
- **Le gain** : les images médicales qui ne sont pas une de nos radios sont refusées (149 sur 150),
  et l'image de bruit qui avait trompé la v1 dans l'API est maintenant refusée.
- **Le bruit du notebook (4 sur 32) semble dire l'inverse.** Ce bruit a des valeurs différentes sur
  les 3 canaux de couleur. Or l'API passe toujours l'image en gris avant le routeur : ce test ne
  représente pas ce que reçoit le routeur en vrai. Le test de bout en bout dans l'API est celui
  qui compte. Il ne porte cependant que sur **une** image de bruit.

## Test sur des images hors sujet

`scripts/tester_hors_sujet.py` passe les deux versions sur des images qui ne sont pas des radios :
5 images fabriquées, 2 captures d'écran et 2 photos de téléphone. Ces images servent uniquement au
test, jamais à l'entraînement, et ne sont pas dans le dépôt. Décision de l'API : réponse si la
confiance atteint 0,60, sinon « type inconnu ».

| Image | v1 : type (confiance) | v1 : décision | v2 : type (confiance) | v2 : décision | v2 : probabilité « autre » |
| --- | --- | --- | --- | --- | --- |
| Toute noire | os (0,998) | réponse | os (0,987) | **réponse** | 0,002 |
| Toute blanche | genou (0,950) | réponse | genou (0,988) | **réponse** | 0,003 |
| Grise unie | genou (0,871) | réponse | genou (0,763) | **réponse** | 0,112 |
| Bruit en gris | genou (0,994) | réponse | os (0,015) | refus | 0,972 |
| Bruit en couleur | genou (0,998) | réponse | os (0,026) | refus | 0,954 |
| Capture d'écran 1 | genou (0,723) | réponse | os (0,363) | refus | 0,346 |
| Capture d'écran 2 | genou (0,691) | réponse | colonne (0,227) | refus | 0,499 |
| Photo 1 | os (0,827) | réponse | genou (0,849) | **réponse** | 0,046 |
| Photo 2 | genou (0,549) | refus | os (0,400) | refus | 0,242 |

**Ce que montre ce test :**

- **La v2 refuse 5 images hors sujet sur 9, la v1 une seule.** Le bruit et les captures d'écran,
  qui trompaient la v1, sont refusés.
- **Les images unies (noire, blanche, grise) passent encore**, avec une forte confiance. Elles ne
  ressemblent à aucune image « autre », et le routeur les rapproche d'une radio presque vide.
  Mani ajoute dans l'API un refus des images presque uniformes : les deux protections se complètent.
- **Une photo sur deux passe** (« genou », 0,849). Le routeur n'a jamais vu de photo ordinaire :
  la classe « autre » ne contient que de l'imagerie médicale. C'est une limite connue
  (voir [Limites](limites.md)).
- **Neuf images ne suffisent pas à mesurer un taux.** Ce test montre des cas, pas une fiabilité.

## Ce que montrent les graphiques

Aucune radio n'y est affichée.

| Graphique | Notebook | Ce qu'il montre |
| --- | --- | --- |
| Images d'entraînement par type | 04 | Le déséquilibre, et le poids donné à chaque type |
| Courbes d'apprentissage | 04 et 05 | La perte chute dès la première époque ; le F1 en validation reste élevé, sans surajustement visible |
| Matrice de confusion | 04 et 05 | Le routeur ne confond presque jamais les classes ; en v2, la ligne et la colonne « autre » montrent les refus à tort et les images qui passent à tort |
| Confiance et seuil | 04 et 05 | Les vraies radios sont au-dessus du seuil ; en v2, les images « autre » tombent en dessous |

## Le routeur dans l'API

La classe `TorchRouter` (`app/torch_router.py`) charge le fichier indiqué dans `modules.yaml` et
respecte le contrat du dépôt : `predict(image)` renvoie `(type de radio, confiance)`. Le refus
« type inconnu » sous 0,60 reste géré par l'API (`app/main.py`), qui n'a pas été modifiée.

- **La classe « autre » n'est jamais renvoyée à l'API.** Le routeur v2 renvoie le type de radio
  le plus probable, avec sa probabilité. Quand l'image ressemble à « autre », cette probabilité est
  faible, et l'API refuse de répondre. Le même code fonctionne donc avec la v1 et la v2.
- **Même prétraitement qu'à l'entraînement** : la fonction commune `vers_gris_8_bits`
  (`app/pretraitement.py`, qui gère les radios 16 bits et l'orientation EXIF), puis le
  redimensionnement direct en 224 × 224, les 3 canaux et la normalisation enregistrés dans le
  fichier du routeur. Le routeur n'utilise pas les bandes noires des modules, car il n'a pas été
  entraîné avec.
- **Chargement sûr** : `torch.load(..., weights_only=True)` ne lit que des poids et des valeurs
  simples.
- **Contrôle au démarrage** : si le routeur connaît un type absent de `modules.yaml` (en dehors de
  « autre »), l'API refuse de démarrer avec un message clair.
- **Version** : `TorchRouter` calcule une empreinte du fichier (par exemple `routeur-bf90afe0`).
  Aujourd'hui, `/modules` affiche la version écrite dans `modules.yaml` (`v1` ou `v2`), et le
  journal des prédictions ne note pas la version du routeur. Ajouter l'empreinte au journal est
  une amélioration prévue dans `app/main.py`.

Pour activer la v2, dans `modules.yaml` (ou dans une configuration locale, voir ci-dessous) :

```yaml
router:
  backend: torch
  path: models/router_v2.pt
  threshold: 0.60
  version: v2
```

**Revenir à la v1** : remettre `path: models/router.pt` et `version: v1`, puis relancer l'API ou
appeler `POST /reload`.

**Tester sans toucher à `modules.yaml`** : sur `main`, `modules.yaml` reste en `mock` pour la CI
et Docker. Pour tester le vrai routeur chez soi, on copie `modules.yaml` dans
`modules.local.yaml` (ignoré par Git), on y met le bloc ci-dessus, puis :

```bash
MODULES_CONFIG=modules.local.yaml uvicorn app.main:app --port 8000
```

## Les tests

`tests/test_torch_router.py` vérifie le contrat, le fait que « autre » n'est jamais renvoyé, la
somme des probabilités, le prétraitement, la stabilité des réponses, les radios 16 bits, le refus
de types incohérents, l'absence du fichier et le branchement dans `build_router()`. Chaque test
tourne sur **chaque routeur présent** dans `models/` (v1 et v2) : 16 tests passés avec les deux.

Ces tests sont ignorés automatiquement dans la CI, qui n'a ni PyTorch ni les modèles (ils ne sont
pas dans Git), et tournent en local avec `pytest`.

## Les fichiers

| Fichier | Où | Sur Git ? |
| --- | --- | --- |
| `router.pt` (v1) et `router_v2.pt` (v2), 43 Mo chacun : poids, ordre des classes, taille, normalisation, seuil | `models/`, partagés sur Drive | Non |
| `router_metrics.json` et `router_v2_metrics.json` : les scores | `metrics/` | Oui |
| Test hors sujet | `scripts/tester_hors_sujet.py` | Oui (les images testées, non) |
| Notebooks d'entraînement | `notebooks/04_routeur.ipynb`, `notebooks/05_routeur_v2.ipynb` | Oui |
| Le routeur dans l'API | `app/torch_router.py` | Oui |
| Ses tests | `tests/test_torch_router.py` | Oui |

## Reproduire l'entraînement

1. Produire les jeux réduits : `dvc repro` (étapes `preparer_routeur` et `preparer_autre`), puis
   les compresser :

   ```bash
   cd data
   python -m zipfile -c routeur_224.zip routeur
   python -m zipfile -c routeur_autre_224.zip routeur_autre
   cd ..
   ```

2. Déposer les deux zips dans Drive, dans le dossier `xray-projet`.
3. Ouvrir `notebooks/05_routeur_v2.ipynb` (ou `04_routeur.ipynb` pour la v1) dans Google Colab,
   activer le GPU T4, puis **Exécution > Tout exécuter**.
4. Récupérer `router_v2.pt` dans `models/` et `router_v2_metrics.json` dans `metrics/`.
