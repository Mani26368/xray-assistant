[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md) · [API](api.md) · [Format des modèles](format-modeles.md) · [Retour en arrière](retour-en-arriere.md)

---

# L'API : routes, réponses, images refusées et journal

Démonstration technique, non clinique.

L'API (FastAPI, `app/main.py`) a quatre routes. Un modèle qui change se lit dans `modules.yaml` (faux modèles)
ou `modules.torch.yaml` (vrais modèles) : voir [Installation](installation.md).

| Route | Rôle |
| --- | --- |
| `GET /health` | Vérifie que l'API répond |
| `GET /modules` | Liste les modules : classes, seuil et version de chacun, et le routeur |
| `POST /reload` | Relit le fichier de configuration et recharge tous les modèles, sans redémarrer |
| `POST /predict` | Reçoit une image, renvoie le type de radio, la réponse, la confiance et la carte de chaleur |

**Connexion.** Sauf `GET /health`, toutes les routes demandent une session (sinon 401), et `POST /reload` est
réservé aux administrateurs (403 pour un médecin). Les exemples `curl` ci-dessous supposent une session déjà
ouverte, gardée dans le fichier `session.txt` (`-b session.txt`) : voir
[Application web, partie « La connexion »](application.md#la-connexion) pour la créer. Les réponses montrées
sont celles d'une session valide.

**D'où viennent les exemples.** Les réponses ci-dessous sont de **vraies réponses** du code de l'API, obtenues
avec des **modèles factices** (poids tirés au hasard) et une image générée par le code. Les valeurs
(confiances, réponses) ne veulent donc rien dire sur le plan médical : seule la **forme** compte.
La documentation interactive de FastAPI est sur `http://localhost:8000/docs` (avec une session : se connecter d'abord sur http://localhost:8080).

## `GET /health`

Aucun paramètre. Réponse (200) :

```json
{
  "status": "ok"
}
```

## `GET /modules`

Aucun paramètre. Réponse (200), raccourcie ici à deux modules (les trois autres ont la même forme) :

```json
{
  "router": {
    "version": "routeur-4cc557ba",
    "threshold": 0.6
  },
  "modules": {
    "os": {
      "labels": [
        "pas_de_fracture",
        "fracture"
      ],
      "threshold": 0.6,
      "version": "os-epoque4-cad540ec"
    },
    "dents": {
      "labels": [
        "carie",
        "incluse",
        "infection",
        "fracturee",
        "couronne_racine_detruite"
      ],
      "threshold": 0.6,
      "version": "dents-epoque4-aa6f544c"
    }
  }
}
```

- `labels` : les classes du module. Avec un vrai modèle, elles sont **lues dans le fichier `model.pt`**.
- `threshold` : sous cette confiance, une réponse est marquée « incertaine » (voir `uncertain` plus bas).
- `version` : la version affichée. Avec un vrai modèle, elle est calculée à partir du fichier
  (voir [Format des modèles](format-modeles.md#la-version-affichée)). Avec les faux modèles (`modules.yaml`),
  c'est la valeur écrite dans le fichier, `v0-mock`.
- `router.threshold` : sous cette confiance du routeur, l'API refuse de répondre (« type inconnu »).

## `POST /reload`

Aucun paramètre. Relit le fichier de configuration (variable `MODULES_CONFIG`, par défaut `modules.yaml`)
et recharge le routeur et les modèles. Réponse (200) :

```json
{
  "status": "reloaded",
  "modules": [
    "colonne",
    "dents",
    "genou",
    "os",
    "thorax"
  ]
}
```

**Si le rechargement échoue** (par exemple un fichier de modèle absent), l'API répond **500**
(`Internal Server Error`) et **garde l'ancienne configuration** : `GET /modules` répond toujours avec les
anciennes versions. Cela a été vérifié en renommant un fichier de modèle. Pour changer de version sans
reconstruire l'image, voir [Retour en arrière](retour-en-arriere.md).

## `POST /predict`

**Requête.** Un formulaire `multipart/form-data` avec un champ `file` : une image (png ou jpg), de 15 Mo au
maximum. Exemple :

```bash
curl -b session.txt -X POST http://localhost:8000/predict -F "file=@radio.png"
```

**Réponse quand l'API répond (200, `"status": "ok"`).** Exemple avec un module à une seule réponse (os) :

```json
{
  "status": "ok",
  "radio_type": "os",
  "router_confidence": 0.9161849021911621,
  "label": "fracture",
  "confidence": 0.9525102376937866,
  "uncertain": false,
  "heatmap_png_base64": "<PNG en base64, 194248 caractères>",
  "model_version": "os-epoque4-cad540ec",
  "heatmap_label": "fracture",
  "disclaimer": "Démonstration technique, non clinique. Le médecin garde la décision.",
  "latency_ms": 822.7
}
```

Exemple avec le module **dents**, qui répond oui ou non pour chacun des 5 problèmes :

```json
{
  "status": "ok",
  "radio_type": "dents",
  "router_confidence": 0.9161432385444641,
  "label": "carie + incluse",
  "confidence": 0.9525822401046753,
  "uncertain": false,
  "heatmap_png_base64": "<PNG en base64, 194248 caractères>",
  "model_version": "dents-epoque4-aa6f544c",
  "heatmap_label": "incluse",
  "disclaimer": "Démonstration technique, non clinique. Le médecin garde la décision.",
  "latency_ms": 1114.6
}
```

| Champ | Sens |
| --- | --- |
| `status` | `ok`, ou `unknown_type` (voir plus bas) |
| `radio_type` | Le type choisi par le routeur : thorax, os, genou, colonne ou dents |
| `router_confidence` | La confiance du routeur dans ce type, de 0 à 1 |
| `label` | La réponse du module. Dents : les problèmes détectés séparés par « + » (`carie + incluse`), ou `saine` |
| `confidence` | La confiance dans la réponse, de 0 à 1. Dents : celle du problème montré sur la carte ; pour `saine`, un moins la probabilité du problème le plus probable |
| `uncertain` | `true` si `confidence` est sous le seuil du module (0,60) : le résultat est à vérifier |
| `heatmap_png_base64` | La carte de chaleur, une image PNG encodée en base64 |
| `heatmap_label` | La classe pour laquelle la carte est faite (vrais modèles seulement) |
| `model_version` | La version du modèle qui a répondu |
| `disclaimer` | Le rappel : démonstration technique, non clinique |
| `latency_ms` | Le temps de traitement de la requête, en millisecondes |

### La carte de chaleur

C'est la méthode **Grad-CAM** : elle montre les zones de l'image qui ont le plus pesé dans le score de la
classe `heatmap_label`. Elle est superposée à la radio (même proportions, 384 pixels au plus de côté) :
les zones les plus fortes sont en jaune, les moyennes en rouge, les autres restent transparentes.
`heatmap_png_base64` est le PNG seul, **sans** le préfixe `data:image/png;base64,`.

**Elle ne prouve pas la cause d'un diagnostic** : elle montre où le modèle a regardé.

- Module à une seule réponse : `heatmap_label` est égal à `label`.
- Dents : la carte est faite pour le problème détecté le plus probable (`incluse` dans l'exemple ci-dessus).
  Si la radio est `saine`, c'est le problème le plus probable même s'il est sous son seuil.
- Avec les faux modèles (`modules.yaml`), la carte est une tache tirée au hasard et la réponse n'a pas de
  `heatmap_label`.

### Quand l'API refuse de répondre : « type inconnu »

Si la confiance du routeur est **sous 0,60** (le seuil `router.threshold` de la configuration), l'API ne
choisit pas de module. Réponse (200, `"status": "unknown_type"`) :

```json
{
  "status": "unknown_type",
  "message": "Type de radio non reconnu : le système refuse de répondre.",
  "router_confidence": 0.01678517833352089,
  "latency_ms": 218.7
}
```

Avec le routeur version 2, une image qui n'est pas une radio est reconnue comme « autre » : la
probabilité des cinq types de radio devient alors faible, donc la confiance retenue est sous 0,60. Le
routeur ne renvoie jamais « autre » lui-même : c'est la confiance basse qui déclenche le refus. L'exemple
ci-dessus vient d'un routeur factice qui répond « autre ».

Le seuil de 0,60 est lu dans la configuration, pas dans le fichier du routeur
(voir [Format des modèles](format-modeles.md#le-routeur)).

### Les erreurs

| Cas | Code | Réponse |
| --- | --- | --- |
| Fichier qui n'est pas une image | **400** | `{
  "detail": "Fichier illisible : envoyer une image (png, jpg)."
}` |
| Image uniforme (noire, blanche, d'un seul gris) | **400** | `{
  "detail": "Image uniforme ou vide : envoyer une radiographie."
}` |
| Image de plus de 15 Mo | **413** | `{
  "detail": "Image trop lourde (max 15 Mo)."
}` |
| Champ `file` absent | **422** | Réponse standard de FastAPI : `detail` est une liste dont le premier élément a `"msg": "Field required"` |

Un « type inconnu » n'est pas une erreur : c'est une réponse 200.

## Les images refusées avant le diagnostic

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
- `POST /retours` : avis du médecin connecté sur **une de ses** prédictions, `{"prediction_id", "accord", "correction"}`.
  Si `accord` est faux, `correction` doit être une des réponses du modèle (ou `saine` pour les dents).
  Pas de texte libre (il pourrait contenir le nom d'un patient). Écrit dans `logs/retours.jsonl` (variable `RETOURS_LOG`).
  `GET /retours` donne le dernier avis de chaque prédiction : les siens pour un médecin, tous pour un administrateur.
- `GET /journal` : le journal des prédictions en texte (une ligne JSON par analyse) ; les siennes pour un médecin,
  tout pour un administrateur.
- `/docs` et `/openapi.json` demandent une session.
- `GET /versions` : les versions en service et l'historique des configurations (démarrage, rechargement, retour arrière),
  noté dans `logs/versions.jsonl` (variable `VERSIONS_LOG`) avec le texte exact de `modules.yaml`.
- `POST /versions/{id}/restaurer` (administrateurs) : réécrit ce `modules.yaml` et recharge. Si le chargement échoue
  (un fichier de modèle a disparu), la configuration actuelle est remise et l'API répond 409.
- `GET /auth/comptes`, `POST /auth/comptes`, `POST /auth/comptes/{id}/desactiver`, `/activer`, `/mot-de-passe`
  (administrateurs) : gestion des comptes depuis l'interface. Un administrateur ne peut pas se désactiver lui-même.
  Le matricule n'est pas choisi : `POST /auth/comptes` reçoit `{"nom", "role", "mot_de_passe"}` et renvoie le matricule
  donné selon le rôle (`RAD-0001`… pour un radiologue, `ADM-0001`… pour un administrateur). On se connecte avec
  `{"identifiant": "<matricule>", "mot_de_passe": "..."}` ; le matricule est accepté en minuscules.

