[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md) · [API](api.md) · [Format des modèles](format-modeles.md) · [Retour en arrière](retour-en-arriere.md)

---

# Le format des modèles

Démonstration technique, non clinique.

Cette page décrit les fichiers de modèle que l'API sait lire : où les ranger, ce qu'ils contiennent et
comment la version affichée est calculée. Elle est écrite d'après `app/torch_module.py`,
`app/torch_router.py` et `training/train.py`.

## Où ranger les modèles

Les modèles ne sont **jamais dans Git** (`models/*` et `*.pt` sont ignorés). On les récupère sur le Drive de
l'équipe.

| Fichier | Rôle |
| --- | --- |
| `models/<type>/model.pt` | Le modèle de chaque type : `thorax`, `os`, `genou`, `colonne`, `dents` |
| `models/router.pt` | Le routeur, version 1 (5 types) |
| `models/router_v2.pt` | Le routeur, version 2 (avec la classe « autre ») |
| `models_v2/dents/model.pt` | Sortie de l'entraînement de la version 2 des dents |

L'API lit les chemins dans `modules.torch.yaml` (`path:` de chaque bloc). Le fichier doit exister, sinon
l'API ne démarre pas, ou, au rechargement, répond 500 et garde l'ancienne configuration.

## Un modèle spécialisé (`models/<type>/model.pt`)

C'est un fichier PyTorch qui contient un dictionnaire.

| Clé | Contenu | Lue par l'API ? |
| --- | --- | --- |
| `type` | Le type de radio, par exemple `thorax` | Oui : refus si le type ne correspond pas au bloc du fichier de configuration |
| `classes` | Les noms des classes, dans l'ordre des sorties du modèle | Oui |
| `seuils` | Dents : un seuil par problème. Autres types : `None` | Oui |
| `epoque` | L'époque d'entraînement du meilleur modèle | Oui (dans la version affichée) |
| `taille` | La taille des images : `224` (un carré de 224 pixels) ou `[448, 224]` (largeur, hauteur) | Oui. Absente : 224 |
| `modele` | Les poids du réseau (ResNet18 dont la dernière couche est remplacée par nos classes) | Oui |
| `score_val` | Le score sur la validation à cette époque | Non |
| `mode` | `une` (une seule réponse) ou `plusieurs` (dents) | Non : l'API le déduit de `seuils` |
| `profil` | `dents-v2` pour la version 2 des dents | Non (utilisée par l'entraînement) |
| `seuils_origine` | Présente si les seuils ont été recalculés par validation croisée | Non |

**Les fichiers entraînés avant l'ajout de `taille` et `mode` n'ont pas ces deux clés.** C'est le cas de
`models/thorax/model.pt` (époque 6) et du modèle des dents version 1 (époque 1). L'API prend alors une taille de
224 : ce sont bien des modèles appris sur des carrés de 224 pixels.

Exemple, lu dans le modèle des dents version 1 (les poids sont remplacés par leur nombre) :

```
type: dents
classes: [carie, incluse, infection, fracturee, couronne_racine_detruite]
epoque: 1
score_val: 0.5257
seuils: [0.35, 0.7, 0.29, 0.5, 0.65]
modele: <122 tenseurs>
```

**Chargement sûr.** Le fichier est lu avec `weights_only=True` : il ne peut contenir que des nombres, des
listes, du texte et des tenseurs, jamais du code.

### Une réponse, ou plusieurs

- **Thorax, os, genou, colonne** : le réseau donne un score par classe ; on garde la classe la plus
  probable (softmax). `seuils` vaut `None`.
- **Dents** : le réseau répond **oui ou non pour chacun des 5 problèmes**, indépendamment (sigmoïde).
  Un problème est détecté si sa probabilité atteint **son** seuil (`seuils[i]`). `label` est la liste des
  problèmes détectés (`carie + incluse`), ou `saine` si aucun ne l'est. Les seuils sont choisis à
  l'entraînement, sur la validation (ou par validation croisée : clé `seuils_origine`), jamais sur le test.

### La taille des images

L'API prépare l'image comme à l'entraînement : niveaux de gris, puis mise à la taille du fichier **sans
déformer** (des bandes noires comblent le reste). Un modèle `[448, 224]` reçoit donc des images deux fois plus
larges que hautes ; un modèle sans `taille` reçoit des carrés de 224. Le changement de taille ne touche
que le fichier concerné.

## Le routeur

Le routeur est un autre type de fichier (`router.pt`, `router_v2.pt`) :

| Clé | Contenu |
| --- | --- |
| `architecture` | `resnet18` |
| `classes` | Les classes du routeur. Version 1 : les 5 types. Version 2 : les 5 types et `autre` |
| `taille` | `224` |
| `moyenne`, `ecart_type` | La normalisation des couleurs, enregistrée avec le modèle |
| `seuil` | Le seuil de refus noté à l'entraînement (0,6) |
| `etat` | Les poids du réseau |

- Le routeur **redimensionne** l'image directement en carré, sans bandes noires, comme à son entraînement.
- **L'API n'utilise pas la clé `seuil`** : le seuil de refus est `router.threshold` dans le fichier de
  configuration (0,60).
- Chaque nom de classe du routeur (sauf `autre`) doit exister dans la configuration, sinon l'API refuse de
  démarrer.
- Le routeur ne renvoie jamais `autre` : il renvoie le type de radio le plus probable et sa probabilité.
  Si `autre` domine, cette probabilité est basse, et l'API refuse sous 0,60.

## La version affichée

La version que l'API affiche (`GET /modules`, qui demande une connexion : voir
[Retour en arrière](retour-en-arriere.md#la-procédure) ; `model_version` dans `/predict`, journal) est calculée au
chargement du fichier :

| Fichier | Version | Exemple |
| --- | --- | --- |
| Modèle spécialisé | `<type>-epoque<époque>-<8 premiers caractères du SHA-256 du fichier>` | `thorax-epoque6-cd1e770f` |
| Routeur | `routeur-<8 premiers caractères du SHA-256 du fichier>` | `routeur-0dde6280` |

- La partie finale est **l'empreinte du fichier** : deux fichiers qui diffèrent d'un seul octet ont des
  versions différentes, et un même fichier copié ou renommé garde la même version.
- Pour la retrouver à la main (PowerShell, en minuscules) :
  `(Get-FileHash models\router_v2.pt -Algorithm SHA256).Hash.Substring(0,8).ToLower()` donne `0dde6280`.
- Avec les faux modèles (`modules.yaml`), la version est celle écrite dans le fichier de configuration
  (`v0-mock`).
