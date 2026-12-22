[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md) · [API](api.md)

---

# L'API : images refusées et journal

Démonstration technique, non clinique.

## Ce que l'API fait d'une image

Une image passe par deux contrôles avant de recevoir un diagnostic :

1. **Le filtre « image uniforme »** (dans l'API) : refuse les images sans aucun contraste.
2. **Le routeur** : choisit le type de radio, ou refuse (« type inconnu ») s'il n'est pas sûr.

Comportement **mesuré** avec des images factices générées par le code (aucune vraie radio), avec le
routeur version 2 :

| Image envoyée | Résultat |
| --- | --- |
| Noire, blanche, grise unie | **Refusée par le filtre : code 400**, « Image uniforme ou vide » |
| 16 bits d'un fond uni à peine bruité, RGBA transparente, 1 pixel, JPEG très compressé d'un fond uni | **Refusée par le filtre : code 400** |
| Bruit, ovale texturé, très petite image bruitée, JPEG très compressé d'un ovale | Passe le filtre, **refusée par le routeur** : réponse 200 avec « type inconnu » |
| **Image blanche avec un petit texte** | Passe le filtre, **et le routeur répond** : un type de radio (« genou » à 98 %) et un diagnostic |

**La dernière ligne est une limite du routeur version 2.** Une image qui n'est pas une radio peut
recevoir un diagnostic si elle ressemble assez à un type de radio. Le filtre ne peut pas l'empêcher : son
écart-type (environ 5) est trop grand pour la refuser sans risquer de refuser de vraies radios.
Ces essais ne disent rien de la qualité du routeur sur de vraies images.

## Le filtre « image uniforme »

L'API passe l'image en niveaux de gris (de 0 à 255, la transparence est ignorée) et calcule l'**écart-type**
de ses pixels : il vaut 0 pour une image d'un seul gris, et monte quand l'image contient des zones
claires et sombres.

- **Écart-type sous 2** : l'image est refusée, code **400**, message « Image uniforme ou vide ».
- Au-dessus, l'image passe au routeur.

La mesure est faite **avant tout prétraitement**, sans étirer le contraste. Sinon un fond uni à peine
bruité, enregistré en 16 bits, serait étiré jusqu'à ressembler à du bruit. Une image 16 bits est ramenée
à l'échelle 0-255 selon sa profondeur (8, 12 ou 16 bits), et une image d'un seul gris ne provoque aucune
division par zéro.

**Pourquoi 2 sur 255 ?** C'est un seuil prudent : il ne doit jamais refuser une vraie radio.
- Une image réellement unie vaut 0. La compression JPEG ou un bruit de capteur ajoutent moins de 2.
- Une radio a de l'anatomie, donc des zones claires et sombres : sur nos images, son écart-type est
  d'au moins 7,5, bien au-dessus de 2.
- Ce seuil est **volontairement très bas**. Mesuré sur nos 13 792 images : minimum 7,5 ; une image unie
  vaut 0 ; mesure limitée à nos jeux de données. Il garde donc une marge de 3,7 fois sous la radio la
  moins contrastée. C'est la constante `SEUIL_UNIFORME` dans `app/main.py`.

| Type | Plus petit écart-type mesuré |
| --- | --- |
| Genou | **7,5** |
| Os | 13,5 |
| Colonne | 21,3 |
| Dents | 36,1 |
| Thorax | 43,1 |

Ces minimums ont été calculés sur Colab, sur les images de nos jeux de données. Rien ne montre que des
radios d'un autre hôpital ou d'un autre appareil resteraient aussi contrastées : voir les limites dans
[Limites](limites.md).

## Le journal des prédictions

Chaque requête est notée dans `logs/predictions.jsonl`, une ligne par requête.

| Champ | Contenu |
| --- | --- |
| `prediction_id` | Identifiant de l'analyse (12 caractères), aussi renvoyé par `/predict` ; il sert à l'avis du médecin |
| `time` | Date et heure (UTC) |
| `image_hash` | Empreinte courte (12 caractères) du contenu de l'image |
| `router_version` | Version du routeur, lue dans son fichier (par exemple `routeur-bf90afe0`) |
| `utilisateur` | Identifiant du médecin connecté qui a demandé l'analyse (voir [Application web](application.md)) |
| `status` | `ok`, `unknown_type` (refus du routeur) ou `uniform_image` (refus du filtre) |
| `router_confidence`, `radio_type`, `label`, `confidence`, `uncertain`, `model_version`, `latency_ms` | Résultat, quand il y en a un |

**Le nom du fichier envoyé n'est plus noté** : il peut contenir le nom d'un patient. L'empreinte permet
seulement de reconnaître une même image envoyée deux fois, sans la retrouver. Les anciennes lignes du
journal, écrites avant ce changement, peuvent encore contenir `filename`.

## Probabilités, avis des médecins, versions

- `/predict` renvoie aussi `probabilities` (la probabilité de chaque réponse du modèle ; pour les dents,
  de chaque problème, indépendamment) et `multi_label` (vrai pour les dents).
- `POST /retours` : avis du médecin connecté sur une prédiction, `{"prediction_id", "accord", "correction", "commentaire"}`.
  Si `accord` est faux, `correction` doit être une des réponses du modèle (ou `saine` pour les dents).
  Écrit dans `logs/retours.jsonl` (variable `RETOURS_LOG`). `GET /retours` donne le dernier avis de chaque prédiction.
- `GET /versions` : les versions en service et l'historique des configurations (démarrage, rechargement, retour arrière),
  noté dans `logs/versions.jsonl` (variable `VERSIONS_LOG`) avec le texte exact de `modules.yaml`.
- `POST /versions/{id}/restaurer` (administrateurs) : réécrit ce `modules.yaml` et recharge. Si le chargement échoue
  (un fichier de modèle a disparu), la configuration actuelle est remise et l'API répond 409.
- `GET /auth/comptes`, `POST /auth/comptes`, `POST /auth/comptes/{id}/desactiver`, `/activer`, `/mot-de-passe`
  (administrateurs) : gestion des comptes depuis l'interface. Un administrateur ne peut pas se désactiver lui-même.

