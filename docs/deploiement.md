[← Accueil](../README.md) · [Installation](installation.md) · [Application web](application.md) · [Guide de démonstration](demonstration.md) · [Publier sur Hugging Face](deploiement-huggingface.md) · [État du projet](etat-du-projet.md)

---

# Déployer sur un serveur avec les images publiées

Démonstration technique, non clinique. **Jamais de vraies radiographies ni de vrais patients sur ce serveur.**

Cette page est pour la personne qui installe l'application sur un serveur. On n'y construit rien : on utilise les
**images publiées** sur ghcr.io. Pour une démonstration publique gratuite, voir plutôt
[Publier sur Hugging Face](deploiement-huggingface.md).

## Ce qui est publié

Une image est publiée pour chaque **version** (une étiquette Git `v1.2.3`), avec l'étiquette de version et `latest` :

| Image | Contenu |
| --- | --- |
| `ghcr.io/mani26368/xray-assistant-api` | L'API et PyTorch (CPU). **Aucun modèle**, aucune donnée |
| `ghcr.io/mani26368/xray-assistant-web` | Le site (nginx). **Aucune radio** |

Elles sont construites par le workflow `.github/workflows/publier-images.yml`, seulement quand on pose une étiquette
`v*.*.*` ou à la demande depuis une étiquette. Avant de publier, le workflow contrôle que le dépôt ne contient ni
radio, ni modèle, ni donnée, puis que chaque image n'en contient pas non plus. L'étiquette se crée à la main, après la
fusion.

L'interface Streamlit n'a pas d'image publiée : le site la remplace.

## Les étapes

**1. Préparer le serveur.** Docker et Docker Compose installés. Créer un dossier de déploiement et y mettre :

- `docker-compose.deploiement.yml` (copié du dépôt) ;
- `modules.torch.yaml` (copié du dépôt, à la même version que les images) : il décrit les modèles en service et
  permet de changer de version sans reconstruire (voir [Retour en arrière](retour-en-arriere.md)).

**2. Copier les modèles à part.** Les modèles ne sont ni dans les images ni dans Git. Les prendre sur le Drive de
l'équipe et les copier dans un dossier `models/` à côté du fichier compose, avec l'arborescence décrite dans
[Installation](installation.md#utiliser-les-vrais-modèles) : `models/router_v2.pt`, `models/thorax/model.pt`,
`models/os/model.pt`, `models/genou/model.pt`, `models/colonne/model.pt`, `models/dents/model.pt` (celui de
`seuils_cv/dents/` sur le Drive). Si un fichier manque, l'API ne démarre pas et le message dit lequel.

**3. Démarrer.**

```bash
VERSION=v1.0.0 docker compose -f docker-compose.deploiement.yml up -d
docker compose -f docker-compose.deploiement.yml ps
```

Sans `VERSION`, c'est `latest`. Attendre `(healthy)` pour `api` (le chargement des modèles prend du temps : 60 secondes
de délai au démarrage) et pour `web`. Le site attend que l'API soit saine. Si les images ne se téléchargent pas, vérifier
sur GitHub (page *Packages* du dépôt) que les paquets sont visibles par le serveur ; sinon, se connecter avec
`docker login ghcr.io` et un jeton GitHub en lecture sur les paquets.

**4. Créer le premier compte administrateur** (une seule fois). Le mot de passe est demandé au clavier, 10 caractères au
moins ; la commande affiche le matricule (`ADM-0001`). Détails : [Application web](application.md#lancer).

```bash
docker compose -f docker-compose.deploiement.yml exec api python -m app.auth ajouter --nom "Administrateur du service" --role administrateur
```

Les comptes sont écrits dans `comptes/comptes.json` sur le serveur, jamais dans Git. L'administrateur crée ensuite les
comptes des radiologues depuis l'onglet **Comptes**.

**5. Mettre HTTPS devant le site.** Le site écoute en HTTP sur le port `WEB_PORT` (8080 par défaut) ; l'API n'est pas
publiée sur le serveur, seul le site lui parle. Mettre un proxy HTTPS (par exemple nginx ou Caddy, avec un
certificat) devant ce port. Le fichier compose met `COOKIE_SECURE=1` par défaut : le cookie de connexion n'est alors
envoyé qu'en HTTPS. Sans HTTPS, **la connexion ne marchera pas** : pour un simple essai en HTTP, lancer avec
`COOKIE_SECURE=0`, et jamais sur un serveur ouvert.

**6. Mettre à jour.** Changer `VERSION` puis `docker compose -f docker-compose.deploiement.yml up -d` : les images de
cette version sont téléchargées. `models/`, `logs/` et `comptes/` restent sur le serveur.

## Démonstration par tunnel public

Les hébergeurs gratuits (Render, Koyeb) n'offrent que 512 Mo de mémoire et 0,1 processeur : c'est trop peu pour
PyTorch et six modèles. Et le Space Hugging Face de type Docker est payant. Pour une démonstration, l'application
tourne donc **sur le PC**, avec les vrais modèles, et un tunnel Cloudflare gratuit la rend accessible sur internet.
Ce n'est **pas une mise en ligne permanente**.

1. **Préparer.** Docker Desktop ouvert, les modèles dans `models/` (voir
   [Guide de démonstration](demonstration.md)), `cloudflared` installé.
2. **Installer les radios de décor**, avant de construire le site (elles sont copiées dans l'image du site) :

   ```bash
   python scripts/images_site.py --source commons
   ```

3. **Lancer l'application avec les vrais modèles**, puis attendre `(healthy)` :

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build -d
   docker compose -f docker-compose.yml -f docker-compose.torch.yml ps
   ```

   Si les radios ont été installées après la construction, reconstruire le site :
   `docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build -d web`.
4. **Ouvrir le tunnel** dans une fenêtre à part :

   ```bash
   cloudflared tunnel --protocol http2 --url http://localhost:8080
   ```

   Le protocole `http2` est nécessaire quand le réseau bloque QUIC (le protocole par défaut). La commande affiche
   une adresse en `https://….trycloudflare.com` : c'est l'adresse à donner.
5. **Créer le premier compte** comme dans le [Guide de démonstration](demonstration.md), partie 3.

À savoir :

- L'adresse `trycloudflare.com` **change à chaque lancement** du tunnel.
- Elle ne marche **que tant que le PC et la fenêtre du tunnel restent ouverts**.
- **Patients fictifs et radios publiques seulement** : les images envoyées passent par les serveurs de Cloudflare.
- Les radios de décor ne sont jamais dans Git et ne doivent jamais être publiées.

**À la fin :** arrêter le tunnel (Ctrl+C dans sa fenêtre), puis `docker compose down` (avec les mêmes fichiers `-f`
qu'au lancement) et supprimer le dossier `web/assets/radios`. Le guide de démonstration détaille le nettoyage
complet (image du site, cache de construction).

## Ce qu'on garde sur le serveur

| Dossier | Contenu | Sauvegarde |
| --- | --- | --- |
| `models/` | Les modèles `.pt` | À refaire depuis le Drive |
| `logs/` | Journal des prédictions, avis des médecins, historique des versions | À sauvegarder à la main |
| `comptes/` | Comptes (mots de passe hachés) | À sauvegarder à la main, et à protéger |

Les journaux notent le matricule du médecin, une empreinte de l'image et les résultats, jamais le nom de fichier.

## Ce qui n'est pas fait

- **Pas de mise en ligne permanente** : la démonstration par tunnel s'arrête avec le PC.
- **Pas de HTTPS fourni** : il faut le proxy et le certificat (étape 5).
- **Pas de sauvegarde automatique** de `logs/` et de `comptes/`.
- **Pas de déploiement automatique** : le workflow publie les images, il ne les installe pas sur un serveur.
- **Rien d'essayé sur un vrai serveur ni avec les vrais modèles** : le fichier `docker-compose.deploiement.yml` a été
  essayé en local avec des images de même nom construites à la main, en mode factice (santé, site, API cachée,
  création du premier compte). Les images de la version v1.0.0 sont publiées sur ghcr.io ; l'installation sur un serveur
  n'a pas été essayée.
- **Pas de mise à l'échelle** : une seule API, des sessions gardées en mémoire (un redémarrage déconnecte tout le monde).
- **Pas de vraies radios ni de vrais patients** : l'application est une démonstration, non clinique.
