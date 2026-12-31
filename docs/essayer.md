[← Accueil](../README.md) · [Installation](installation.md) · [Application web](application.md) · [Guide de démonstration](demonstration.md)

---

# Essayer l'application sur un ordinateur neuf

Une seule commande lance l'application complète, avec les vrais modèles. Il n'y a ni modèle à copier, ni
compte à créer.

## Ce qu'il faut

- **Docker Desktop** (Windows ou Mac) ou Docker avec Compose (Linux), ouvert :
  [docker.com](https://www.docker.com/products/docker-desktop/).
- **Git**, ou le bouton vert **Code**, puis **Download ZIP**, sur la page du projet.
- Une connexion Internet et quelques gigaoctets libres.

## Lancer

```bash
git clone https://github.com/Mani26368/xray-assistant.git
cd xray-assistant
docker compose -f docker-compose.demo.yml up --build
```

Le premier lancement est long : il installe PyTorch et télécharge environ 270 Mo de modèles. Les suivants
sont rapides. Quand tout est prêt, le terminal affiche :

```
  L'APPLICATION EST PRÊTE

  Adresse        : http://localhost:8080
  Radiologue     : RAD-0001
  Administrateur : ADM-0001
  Mot de passe   : ....-....-....   (le même pour les deux)
```

**Le mot de passe est créé sur votre ordinateur** et change à chaque démarrage : il n'est écrit nulle part
dans le dépôt. L'application n'est visible que depuis votre ordinateur.

## Quoi essayer

1. Télécharger les [radiographies d'exemple](https://github.com/Mani26368/xray-assistant/releases/download/modeles-v1/radios-exemples.zip)
   et ouvrir l'archive. Le fichier `LISEZMOI.txt` dit ce que montre chaque image. Les scores et les limites
   des modèles sont dans [le rapport](../rapport/rapport.pdf).
2. Se connecter comme **radiologue**, ouvrir une nouvelle analyse et déposer une image. Utiliser seulement
   des patients fictifs.
3. Se connecter comme **administrateur** pour voir le suivi, les versions des modèles et les comptes.

## Arrêter

`Ctrl + C` dans le terminal. Pour tout effacer, modèles et comptes compris :

```bash
docker compose -f docker-compose.demo.yml down -v
```

## En cas de problème

| Ce qu'on voit | Que faire |
| --- | --- |
| « Cannot connect to the Docker daemon » | Ouvrir Docker Desktop, attendre qu'il soit prêt, relancer. |
| « port is already allocated » | Changer de port. Linux ou Mac : `WEB_PORT=8090 docker compose -f docker-compose.demo.yml up --build`. PowerShell : `$env:WEB_PORT=8090`, puis la commande habituelle. |
| « modèle impossible à télécharger » | Vérifier la connexion et relancer la même commande : ce qui est déjà téléchargé est gardé. |
| Mot de passe perdu | Le lire avec `docker compose -f docker-compose.demo.yml logs api`, ou redémarrer. |

Les modèles sont publiés dans la version [modeles-v1](https://github.com/Mani26368/xray-assistant/releases/tag/modeles-v1)
du dépôt, pas dans l'historique Git. Leur empreinte SHA-256 est vérifiée après le téléchargement.
