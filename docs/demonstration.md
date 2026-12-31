[← Accueil](../README.md) · [Installation](installation.md) · [Application web](application.md) · [L'API](api.md) · [Retour en arrière](retour-en-arriere.md)

---

# Guide de démonstration

**Le plus simple, sur un ordinateur neuf :** [une seule commande](essayer.md), sans modèle à copier ni compte à
créer. La page ci-dessous est le guide complet, étape par étape.

Démonstration technique, non clinique. Le médecin garde la décision.

Ce guide dit quoi préparer, quoi lancer, quoi montrer et quoi nettoyer après. Il ne répète pas les autres
pages : quand elles disent déjà comment faire, il y renvoie.

**Règle de la démonstration : patients fictifs seulement.** Les radios d'exemple ne vont jamais dans Git, et
elles sont effacées après (partie 6).

## 1. Avant de commencer

- **Docker Desktop**, ouvert (le moteur doit tourner).
- **Les modèles** dans `models/`, copiés depuis le Drive de l'équipe : le routeur `models/router_v2.pt` et un
  `model.pt` par type (thorax, os, genou, colonne, dents). Pour les dents, le fichier vient du dossier
  `seuils_cv/dents/` du Drive. La liste complète est dans
  [Installation](installation.md#utiliser-les-vrais-modèles). Les fichiers `.pt` ne sont jamais dans Git.
- **Pour le retour en arrière** (partie 5, étape 6) : le routeur de la version 1, `models/router.pt`, doit
  aussi être sur le disque.
- Se placer à la racine du dépôt, sur `main` à jour (`git pull`).

## 2. Lancer en mode vrais modèles

```bash
docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build -d
docker compose -f docker-compose.yml -f docker-compose.torch.yml ps
```

La première construction est longue (l'image contient PyTorch). Le chargement des modèles prend ensuite
quelques dizaines de secondes. Rappeler `ps` jusqu'à voir **`(healthy)`** à côté de `api` et de `web` : les
deux services contrôlent leur santé, et le site et l'interface attendent que l'API le soit. Si un
modèle manque, l'API ne démarre pas (voir la partie 7).

Ouvrir ensuite http://localhost:8080 (le site).

## 3. Créer le premier compte administrateur

Une seule fois. Sans compte, personne ne peut se connecter. La procédure est dans
[Application web, partie « Lancer »](application.md#lancer) ; en résumé, une commande dans le conteneur de
l'API (le mot de passe est demandé au clavier, 10 caractères au moins) :

```bash
docker compose exec api python -m app.auth ajouter --nom "Administrateur du service" --role administrateur
```

La commande affiche le **matricule** du compte, donné automatiquement selon le rôle (`ADM-0001` pour le premier
administrateur). **Le noter** : on se connecte avec ce matricule et le mot de passe.

Puis se connecter sur http://localhost:8080. Le compte est écrit dans `comptes/comptes.json`, jamais dans
Git. Cet administrateur peut ensuite créer des comptes de médecins (onglet **Comptes**).

## 4. Les radios d'exemple (le jour de la démonstration seulement)

Le site montre de vraies radiographies sur l'accueil et la connexion. Elles ne sont **jamais dans Git** : on
les prépare le jour de la démonstration, avec le script, puis on les efface (partie 6).

```bash
python scripts/images_site.py --source commons
```

Par défaut, les images viennent de **Wikimedia Commons** (il faut internet) : le script lit la licence de
chaque image et ne garde que le domaine public, CC0, CC BY et CC BY-SA. Il n'a besoin ni de `data/` ni du Drive.
Les détails, les licences et les crédits sont dans
[Application web, partie « Vraies radiographies du site »](application.md#vraies-radiographies-du-site).

*Option :* si les données de l'équipe sont sur la machine (`data/splits.csv`, produit par `dvc repro` : voir
[Reproduire les données](reproduire-donnees.md)), `python scripts/images_site.py` sans option prend d'abord une
image de test de nos données et complète avec Commons pour les types qui manquent.

- Les images sont écrites dans `web/assets/radios/` (ignoré par Git), avec `credits.json`.
- **Lancer le script avant la construction de l'image** : le site les copie dans son image Docker. Si le site
  tourne déjà, le reconstruire :
  `docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build -d web`.
- Ces mêmes fichiers servent d'images à analyser pendant la démonstration.

## 5. Le déroulé

À faire dans l'ordre. Les commandes `curl` utilisent le port 8000 de l'API ; chaque étape peut aussi se
montrer dans le site (onglets **Modèles** et **Versions** de l'espace de lecture).

**1. L'API est vivante** (`/health` reste public) :

```bash
curl http://localhost:8000/health
```

Réponse attendue : `{"status":"ok"}`.

**2. Se connecter, puis voir les versions des modèles.** Les autres routes demandent une session. Avec
`curl`, garder le cookie dans un fichier. Le champ envoyé s'appelle `identifiant` mais il contient le
**matricule** du compte (`ADM-0001`, en majuscules ou en minuscules) ; remplacer `...` par le mot de passe :

```bash
curl -c session.txt -X POST http://localhost:8000/auth/connexion \
     -H "Content-Type: application/json" -d '{"identifiant": "ADM-0001", "mot_de_passe": "..."}'
curl -b session.txt http://localhost:8000/modules
```

Le routeur est en `routeur-0dde6280` (version 2). Les modules ont des versions lues dans leurs fichiers
(par exemple `colonne-epoque5-...`), jamais `v0-mock`. Si on voit `v0-mock`, ce sont les faux modèles :
l'application n'a pas été lancée avec `docker-compose.torch.yml`.

**3. Une analyse.** Dans l'espace de lecture, **Nouvelle analyse**, déposer une radio d'exemple de
`web/assets/radios/`. Montrer le type reconnu, le résultat, la confiance, les probabilités, la version et la
carte de chaleur (Grad-CAM : elle montre où le modèle a regardé, elle ne prouve pas la cause du diagnostic).
Pour le diagnostic et le rapport PDF, utiliser un patient fictif : voir
[Application web](application.md#les-pages).

**4. Une image qui n'est pas une radio : « type inconnu ».** Déposer une image bruitée, qui n'est pas une
radiographie. À créer sur place, par exemple :

```bash
python -c "from PIL import Image; Image.effect_noise((256, 256), 40).save('bruit.png')"
```

L'API répond 200 avec `"status": "unknown_type"` et « Type de radio non reconnu : le système refuse de
répondre » : la confiance du routeur est sous 0,60. Ce n'est pas une erreur, c'est un refus voulu
(voir [L'API](api.md), partie « Quand l'API refuse de répondre : type inconnu »).

**Attention, limite connue :** une image blanche avec un petit texte peut recevoir un diagnostic. Ne pas la
choisir pour cette étape (voir [L'API](api.md#les-images-refusées-avant-le-diagnostic)).

**5. Une image noire : refus avant le routeur.**

```bash
python -c "from PIL import Image; Image.new('L', (256, 256), 0).save('noire.png')"
```

L'API refuse avec le code **400** et le message « Image uniforme ou vide : envoyer une radiographie. » :
l'image n'a aucun contraste, elle ne va même pas jusqu'au routeur.

**6. Le retour en arrière du routeur, de la version 2 à la version 1.** La procédure complète est dans
[Retour en arrière](retour-en-arriere.md#exemple-1--le-routeur-de-la-version-2-à-la-version-1). En résumé :

1. Dans `modules.torch.yaml`, bloc `router`, remplacer `path: models/router_v2.pt` par
   `path: models/router.pt`.
2. Recharger. **`/reload` est réservé aux administrateurs** : il faut la session de l'étape 2.

   ```bash
   curl -b session.txt -X POST http://localhost:8000/reload
   curl -b session.txt http://localhost:8000/modules
   ```

   La réponse de `/reload` contient `"status": "reloaded"`, et `/modules` montre le routeur
   `routeur-bf90afe0` (version 1).
3. Revenir : remettre `models/router_v2.pt`, rappeler `/reload` : le routeur redevient `routeur-0dde6280`.

**Ne pas commiter ce changement d'essai** : `modules.torch.yaml` est suivi par Git. Après la démonstration,
`git checkout -- modules.torch.yaml`, puis `/reload`. Si le chemin est faux, `/reload` répond 500 et l'API
garde l'ancienne configuration.

Puis supprimer le fichier de cookie : `rm session.txt` (et les fichiers `bruit.png` et `noire.png`).

## 6. Après la démonstration

À faire dès la fin, dans cet ordre :

1. **Arrêter et supprimer les conteneurs** du projet :

   ```bash
   docker compose -f docker-compose.yml -f docker-compose.torch.yml down
   ```

2. **Supprimer les radios d'exemple** et leurs crédits : le dossier `web/assets/radios/` en entier
   (PowerShell : `Remove-Item -Recurse -Force web\assets\radios`), ainsi que les images téléchargées ou
   créées pour la démonstration (`bruit.png`, `noire.png`, tout fichier de radio copié ailleurs).
3. **Supprimer l'image Docker du site : elle contient les radios.** Le nom est celui du dossier du projet
   suivi de `-web` (vérifier avec `docker image ls`) :

   ```bash
   docker rmi xray-assistant-web
   ```

   Les couches de construction de cette image gardent aussi les radios dans le cache de Docker : pour les
   effacer, `docker builder prune` (il vide le cache de toutes les constructions de la machine).
4. **Vider la corbeille** du système, pour les fichiers supprimés à la main.
5. **Ne jamais publier cette image** (pas de `docker push`, pas d'export) : elle contient des radios qui ne
   sont pas à nous.
6. Annuler le changement d'essai : `git checkout -- modules.torch.yaml`. Vérifier avec `git status` : rien
   ne doit apparaître (le dossier `web/assets/radios/`, `comptes/` et `logs/*.jsonl` sont ignorés par Git).

Ne pas supprimer les conteneurs ni les images d'autres projets sur la même machine.

## 7. En cas de problème

| Problème | Ce qu'on voit | Que faire |
| --- | --- | --- |
| **Port déjà pris** | `docker compose up` s'arrête avec « port is already allocated » (ports 8000, 8080 ou 8501) | Voir qui l'utilise avec `docker ps`. Arrêter son propre conteneur, ou, pour un essai, changer le premier nombre de `ports:` dans `docker-compose.yml` (par exemple `"8010:8000"`), sans commiter ce changement. |
| **Docker Desktop fermé** | Toute commande `docker` échoue avec une erreur de connexion au moteur | Ouvrir Docker Desktop, attendre qu'il indique qu'il tourne, relancer la commande. |
| **Modèle manquant** | `ps` ne montre jamais `healthy` ; l'API s'arrête au démarrage | Lire le message : `docker compose -f docker-compose.yml -f docker-compose.torch.yml logs api`. Il nomme le fichier manquant. Le copier depuis le Drive dans `models/` (liste dans [Installation](installation.md#utiliser-les-vrais-modèles)), puis relancer. |
| **API pas « healthy »** | `(health: starting)` ou `(unhealthy)` | Attendre : le service a 60 secondes de délai au démarrage pour charger les modèles. Au-delà, lire les journaux de l'API (même commande que ci-dessus). Tant qu'elle n'est pas saine, le site et l'interface ne démarrent pas. |
| **Mauvais mot de passe, puis refus** | 401, puis 429 | Après 5 échecs en 15 minutes, le matricule est bloqué 15 minutes. Un administrateur peut donner un mot de passe provisoire : `docker compose exec api python -m app.auth mot-de-passe <matricule>`. |
| **`/modules` ou `/predict` répondent 401** | « Connexion requise. » | Se connecter d'abord (partie 5, étape 2). Un redémarrage de l'API déconnecte tout le monde. |
| **`/reload` répond 403** | « Réservé aux administrateurs. » | Se connecter avec le compte administrateur, pas avec un compte de médecin. |
| **`/modules` ne change pas après `/reload`** | Même version qu'avant | Voir [Retour en arrière, « Bon à savoir »](retour-en-arriere.md#bon-à-savoir) : redémarrer le conteneur de l'API, sans reconstruire. |
| **Cadres « Radiographie non installée »** | Le site n'affiche pas les radios | Le script de la partie 4 n'a pas été lancé avant la construction du site, ou le site n'a pas été reconstruit. |
