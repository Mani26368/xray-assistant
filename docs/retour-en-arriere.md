[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md) · [API](api.md) · [Format des modèles](format-modeles.md) · [Retour en arrière](retour-en-arriere.md)

---

# Changer de version, ou revenir en arrière

Démonstration technique, non clinique.

Passer d'une version d'un modèle à l'autre **ne demande pas de reconstruire l'image Docker** : les modèles
et le fichier de configuration sont montés dans le conteneur (`docker-compose.torch.yml`), et l'API relit la
configuration quand on appelle `POST /reload`.

## Avant de commencer

Les deux versions doivent être **sur le disque**, dans `models/` (ignoré par Git). Garder l'ancienne version
avant de la remplacer.

## La procédure

**Se connecter d'abord, avec un compte administrateur.** `/reload` est réservé aux administrateurs, et
`/modules` demande une session : sans connexion, ils répondent 401, et 403 pour un médecin. Le premier
compte se crée comme dans [Application web](application.md#lancer) ; la connexion est décrite dans
[Application web, partie « La connexion »](application.md#la-connexion). En ligne de commande, la session
est gardée dans un fichier de cookie. Le champ envoyé s'appelle `identifiant` mais il contient le
**matricule** du compte administrateur (`ADM-0001`, en majuscules ou en minuscules) ; remplacer `...` par son
mot de passe, qui ne doit jamais être écrit dans un fichier du dépôt :

```bash
curl -c session.txt -X POST http://localhost:8000/auth/connexion \
     -H "Content-Type: application/json" -d '{"identifiant": "ADM-0001", "mot_de_passe": "..."}'
```

Les commandes ci-dessous utilisent ce cookie (`-b session.txt`). Supprimer ce fichier à la fin : `rm session.txt`.
Une session dure 8 heures, et redémarrer l'API déconnecte tout le monde.

1. **Changer le chemin** (`path:`) du modèle concerné dans `modules.torch.yaml`.
2. **Recharger** : `curl -b session.txt -X POST http://localhost:8000/reload` doit répondre
   `"status": "reloaded"`.
3. **Vérifier** : `curl -b session.txt http://localhost:8000/modules` doit afficher la version attendue (voir
   [Format des modèles](format-modeles.md#la-version-affichée)). Chaque ligne du journal
   (`logs/predictions.jsonl`) note ensuite `router_version` et `model_version` : on sait quelle version a
   répondu.

**Ne pas commiter un changement d'essai** : `modules.torch.yaml` est suivi par Git. Pour annuler :
`git checkout -- modules.torch.yaml`, puis `POST /reload`.

## Exemple 1 : le routeur, de la version 2 à la version 1

Dans `modules.torch.yaml`, bloc `router` :

```yaml
router:
  backend: torch
  path: models/router.pt        # était : models/router_v2.pt
  threshold: 0.60
```

Résultat **mesuré** (vrais modèles, dans Docker) :

| Étape | Version du routeur dans `/modules` |
| --- | --- |
| Départ (`models/router_v2.pt`) | `routeur-0dde6280` |
| Après `models/router.pt` et `POST /reload` | `routeur-bf90afe0` |
| Après retour à `models/router_v2.pt` et `POST /reload` | `routeur-0dde6280` |

La version 1 n'a pas la classe « autre » : elle ne refuse une image que si sa confiance est sous 0,60. Le
filtre « image uniforme » de l'API fonctionne avec les deux versions
(voir [L'API](api.md#les-images-refusées-avant-le-diagnostic)).

## Exemple 2 : les dents, vers l'ancienne version

Le remplacement de `models/dents/model.pt` écrase l'ancien fichier. **Avant** de le remplacer, copier
l'ancienne version dans un dossier à part (ignoré par Git comme tout `models/`) :

```powershell
New-Item -ItemType Directory models\dents_v1
Copy-Item models\dents\model.pt models\dents_v1\model.pt
```

Pour revenir ensuite à l'ancienne version, dans `modules.torch.yaml` :

```yaml
  dents:
    backend: torch
    path: models/dents_v1/model.pt    # était : models/dents/model.pt
    threshold: 0.60
```

puis `POST /reload` et `GET /modules`.

**Ce qui a été vérifié :** le changement de chemin est accepté et le rechargement réussit. Dans notre essai,
`models/dents_v1/model.pt` était une copie du modèle déjà en place : la version affichée
(`dents-epoque1-323fa4e8`) ne pouvait donc pas changer. Le changement de version est visible quand les deux
fichiers sont différents, comme pour le routeur dans l'exemple 1.

## Si le rechargement échoue

Si un chemin est faux ou un fichier absent, `POST /reload` répond **500** et l'API **garde l'ancienne
configuration** : `GET /modules` montre toujours les anciennes versions et `POST /predict` continue de
répondre. Corriger le chemin, puis rappeler `POST /reload`. La cause est dans les journaux du conteneur :
`docker compose -f docker-compose.yml -f docker-compose.torch.yml logs api`.

## Bon à savoir

- **Modifier le fichier de configuration** : sur notre installation (Docker Desktop sous Windows), une
  modification faite sur place et un fichier remplacé (par exemple par `sed -i`) ont tous deux été vus par
  l'API après `POST /reload`. Si, sur une autre installation, `GET /modules` ne change pas après le
  rechargement, redémarrer le conteneur (sans reconstruire) :
  `docker compose -f docker-compose.yml -f docker-compose.torch.yml restart api`.
- **Sans Docker** : la procédure est la même (modifier le chemin, `POST /reload`, vérifier `/modules`).
- **`POST /reload` ne recharge que la configuration et les modèles**, pas le code de l'API : un changement
  de code demande de redémarrer l'API.
- **Une version 2 des dents** peut aussi se placer dans `models_v2/dents/model.pt` (dossier déjà monté
  par `docker-compose.torch.yml`) ; le principe est le même.
