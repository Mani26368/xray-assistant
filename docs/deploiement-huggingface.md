[← Accueil](../README.md) · [Installation](installation.md) · [Application web](application.md) · [Guide de démonstration](demonstration.md) · [État du projet](etat-du-projet.md)

---

# Publier l'application sur Hugging Face Spaces

> **À lire d'abord : ce guide n'a pas été utilisé.** Hugging Face demande maintenant un abonnement payant pour les
> Spaces de type Docker (le bouton « Docker » est grisé avec la mention « Paid » pour un compte gratuit). Le Space
> n'a donc **jamais été créé**. Ce guide est prêt mais **n'a jamais été exécuté de bout en bout** : la construction
> du Space et le téléchargement des modèles depuis le dépôt privé n'ont pas été testés. Pour la démonstration, on
> utilise plutôt l'application en local, rendue accessible par un tunnel :
> [Démonstration par tunnel public](deploiement.md#démonstration-par-tunnel-public).

Démonstration technique, non clinique. **Patients fictifs uniquement.**

Cette page est pour la personne qui déploie. Elle explique comment faire tourner toute l'application (l'API et le
site) dans **un seul conteneur**, gratuitement, sur un Space Hugging Face de type Docker. Les modèles et les
radiographies ne sont **jamais dans Git**.

## Ce que fait le Space

```
Navigateur ──> https://<nom>.hf.space  (port 7860)
                  │
                  nginx (utilisateur 1000, sans root)
                  ├── pages et fichiers du site
                  └── /api/...  ──>  API (uvicorn, 127.0.0.1:8000)
```

- **Un seul conteneur**, construit par Hugging Face à partir de `deploy/space/Dockerfile`, qui clone le dépôt
  public GitHub à une étiquette de version donnée.
- **Les modèles** sont téléchargés au démarrage depuis un **dépôt de modèles privé** Hugging Face, avec un jeton en
  lecture. Ils ne sont pas dans l'image.
- **Les comptes** (un administrateur et un radiologue) sont créés au démarrage à partir de deux secrets. Les mots de
  passe ne sont jamais écrits dans le dépôt, ni affichés dans les journaux.
- **Les radiographies décoratives** du site sont téléchargées pendant la construction avec
  `scripts/images_site.py --source commons`, tel quel : il ne garde que les licences libres (domaine public, CC0,
  CC BY, CC BY-SA) et écrit `web/assets/radios/credits.json`, que la page « À propos » affiche déjà. Si Wikimedia
  Commons est injoignable, la construction continue : le site garde ses cadres « Radiographie non installée » et le
  démarrage l'écrit dans les journaux. Ces images restent dans l'image construite par Hugging Face : elles ne vont
  jamais dans Git (`web/assets/radios/` reste dans `.gitignore`) ni sur un registre d'images public.
- **Un bandeau** « Démonstration technique, non clinique. Patients fictifs uniquement. » est ajouté en bas de
  chaque page par nginx.
- **Réglages** posés par l'image : `COOKIE_SECURE=1`, `AUTH_REQUISE=1`, `MODULES_CONFIG=modules.torch.yaml`.
  Le démarrage refuse de continuer si `AUTH_REQUISE` n'est pas à 1.

## Les fichiers

| Fichier | Rôle |
| --- | --- |
| `Dockerfile.space` | L'image complète, pour la construire chez soi (essai local) |
| `deploy/space/Dockerfile` | Le Dockerfile du Space : clone le dépôt GitHub à une version, puis fait la même installation |
| `deploy/space/installer.sh` | L'installation commune aux deux Dockerfile (nginx, dépendances, radios décoratives, site) |
| `deploy/space/demarrer.sh` | Le démarrage : modèles, comptes, API, puis nginx |
| `deploy/space/telecharger_modeles.py` | Le téléchargement des modèles (`.pt` seulement) |
| `deploy/space/nginx.conf`, `bandeau.css` | nginx sans root et le bandeau. Le bloc `server` vient de `web/nginx.conf` : seuls le port et l'adresse de l'API changent |
| `deploy/space/README.md` | L'en-tête YAML du Space (`sdk: docker`, `app_port: 7860`) |

Hugging Face ne construit que le Dockerfile du Space : il ne peut pas construire `Dockerfile.space` lui-même. Les deux
fichiers appellent donc le même script, `installer.sh`, pour qu'ils restent identiques.

## Les étapes

**1. Créer le dépôt de modèles privé.** Sur Hugging Face, créer un dépôt de type *Model*, **privé**. Y mettre la
même arborescence que le dossier `models/` décrit dans [Installation](installation.md#utiliser-les-vrais-modèles) :

```
router_v2.pt
thorax/model.pt
os/model.pt
genou/model.pt
colonne/model.pt
dents/model.pt        (celui de seuils_cv/dents/ sur le Drive, pas celui de models/dents/)
```

Le démarrage télécharge ce dépôt dans `models_v2/`, et `models/` pointe dessus : `modules.torch.yaml` n'a pas à
changer. Seuls les fichiers `.pt` sont téléchargés. Les modèles ne sont pas dans Git : ils viennent du Drive de
l'équipe.

**2. Créer un jeton.** Dans les réglages du compte Hugging Face, créer un jeton **en lecture seule**, limité à ce
dépôt de modèles si possible. C'est le secret `HF_TOKEN`.

**3. Poser l'étiquette de la version publiée** sur le dépôt GitHub, par exemple `v1.0.0`. L'étiquette écrite dans
le Dockerfile du Space (`ARG VERSION`) **doit être celle de la version publiée**, et elle se crée **après la
fusion** de la pull request : avant, le Space ne pourrait pas cloner cette version. Le Dockerfile du dépôt porte
une valeur d'exemple (`v0.1.0`) à remplacer par cette étiquette. Le Space construit exactement cette version. Pour
déployer une autre version, créer une autre étiquette et changer la variable `VERSION` (ou l'`ARG VERSION`).

**4. Créer le Space.** Sur Hugging Face, *New Space*, SDK **Docker**, modèle *Blank*. Public ou privé, au choix : le
code est déjà public, et la connexion reste obligatoire.

**5. Ajouter les secrets** (Space, *Settings*, *Variables and secrets*) :

| Nom | Type | Contenu |
| --- | --- | --- |
| `HF_TOKEN` | Secret | Le jeton en lecture de l'étape 2 |
| `MODELES_REPO` | Variable | Le nom du dépôt de modèles, par exemple `organisation/xray-modeles` |
| `MOT_DE_PASSE_ADMIN` | Secret | Mot de passe du compte administrateur, 10 caractères au moins |
| `MOT_DE_PASSE_RADIOLOGUE` | Secret | Mot de passe du compte radiologue, 10 caractères au moins |

**6. Pousser le contenu de `deploy/space/`** (seulement `README.md` et `Dockerfile`) à la racine du dépôt du Space :

```bash
git clone https://huggingface.co/spaces/<organisation>/<nom-du-space>
cp deploy/space/README.md deploy/space/Dockerfile <nom-du-space>/
cd <nom-du-space> && git add README.md Dockerfile && git commit -m "Space de démonstration" && git push
```

Ne rien d'autre ajouter : pas de modèle, pas de radio, pas de mot de passe.

**7. Attendre la construction**, puis l'état *Running*. La première construction est longue (PyTorch, radios
décoratives). Au démarrage, les journaux du Space montrent les matricules créés (`ADM-0001`, `RAD-0001`), jamais
les mots de passe.

**8. Ouvrir l'adresse directe**, `https://<organisation>-<nom-du-space>.hf.space`, et se connecter avec un matricule
(`ADM-0001` pour l'administrateur, `RAD-0001` pour le radiologue) et le mot de passe du secret.

## Essai local avant de déployer

Avec de faux modèles et une image sans PyTorch (aucun secret Hugging Face nécessaire). Remplacer les `...` par des
mots de passe d'au moins 10 caractères, à ne pas enregistrer dans un fichier :

```bash
docker build -f Dockerfile.space --build-arg REQUIREMENTS=requirements.txt -t xray-space .
docker run --rm -p 7860:7860 -e MODELES_FACTICES=1 -e COOKIE_SECURE=0 \
    -e MOT_DE_PASSE_ADMIN=... -e MOT_DE_PASSE_RADIOLOGUE=... xray-space
```

Puis ouvrir http://localhost:7860. `MODELES_FACTICES=1` ne sert qu'à cet essai (il saute le téléchargement et lit
`modules.yaml`) ; le démarrage le refuse sur un Space (variable `SPACE_ID`). `COOKIE_SECURE=0` parce que l'essai est en HTTP. **Cette image contient des radiographies
décoratives : la supprimer après l'essai (`docker rmi xray-space`) et ne jamais la publier.**

## Limites

- **Le Space s'endort** après environ 48 heures sans visite (réglage de Hugging Face). Le premier visiteur le
  réveille, ce qui prend du temps : l'API recharge les modèles.
- **Le disque est effacé à chaque redémarrage.** Les comptes et le journal des prédictions sont recréés : le journal
  repart vide, et les avis des médecins et l'historique des versions sont perdus. Les sessions sont de toute façon
  gardées en mémoire.
- **Les radios envoyées passent par les serveurs d'un tiers** (Hugging Face). Y envoyer seulement des **radios
  publiques et des patients fictifs**, jamais une vraie radio de patient. Le bandeau le rappelle sur chaque page.
- **Ouvrir l'adresse directe `.hf.space`**, pas la page intégrée de huggingface.co : dans la page intégrée, le site
  est dans un cadre d'un autre site, et le cookie de connexion (`SameSite=Strict`) n'est pas envoyé : la connexion
  échoue.
- **Les deux comptes sont des comptes de démonstration** partagés. Les mots de passe se changent en remplaçant les
  secrets puis en redémarrant le Space.
- **Matériel gratuit et partagé** : les temps de réponse n'ont pas été mesurés sur un Space.

## Ce qui n'est pas fait

- **Aucun Space n'a été créé ni construit sur Hugging Face** dans ce travail. Seul `Dockerfile.space` a été construit
  et lancé en local, en mode factice et avec une image sans PyTorch.
- **Le Dockerfile du Space n'a pas été construit** : il clone une étiquette de version qui n'existe qu'une fois
  créée sur GitHub. Il est vérifié par des tests de cohérence avec `Dockerfile.space`, pas par une construction.
- **Le téléchargement réel depuis un dépôt privé n'a pas été essayé** (pas de jeton ni de dépôt de modèles). Ont été
  essayés : les secrets absents, un mot de passe trop court, un dépôt inaccessible (message sans le jeton) et des
  modèles manquants dans le dépôt (message qui nomme les fichiers).
- **Les vrais modèles n'ont pas été lancés dans cette image** : la construction avec PyTorch n'a pas été faite en
  local.
- **Pas de sauvegarde** des comptes ni du journal, pas de déploiement automatique, et pas de contrôle de la
  construction du Space dans la vérification automatique du dépôt.
