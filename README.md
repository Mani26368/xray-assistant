# Assistant IA multi-radiographies

Un assistant qui aide le médecin à lire une radiographie. Il reconnaît le type de radio
(thorax, os, genou, colonne ou dents), l'envoie au modèle spécialisé de ce type, puis affiche
le résultat avec un score de confiance et une carte de chaleur.

> **Démonstration technique, non clinique.** Le système ne pose pas de diagnostic.
> Le médecin garde toujours la décision.

Projet de groupe du cours « Déploiement de modèles IA » (M2 IAMD, Université de Djibouti), équipe de 4.

## Comment ça marche

```
Image ──> API ──> Routeur ──┬──> Modèle thorax ──┐
                            ├──> Modèle os ──────┤
                            ├──> Modèle genou ───┼──> Résultat + confiance + carte de chaleur
                            ├──> Modèle colonne ─┤
                            └──> Modèle dents ───┘
                            │
                            └──> « type inconnu » si le routeur n'est pas sûr (confiance < 60 %)
```

| Type | Réponse du modèle |
| --- | --- |
| Thorax | Normal ou tuberculose |
| Os | Fracture ou pas de fracture |
| Genou | Gravité de l'arthrose, en 3 niveaux |
| Colonne | Normale, spondylolisthésis (vertèbre qui a glissé) ou scoliose (colonne tordue) |
| Dents | Oui ou non pour chacun des 5 problèmes : carie, dent incluse, infection, dent fracturée, couronne ou racine détruite (« saine » si aucun) |

Un modèle par type plutôt qu'un seul modèle pour tout : on peut ajouter ou remplacer un
modèle sans toucher aux autres.

## Démarrage rapide

```bash
git clone https://github.com/Mani26368/xray-assistant.git
cd xray-assistant
```

**Mode factice** (faux modèles, pour essayer l'application sans rien télécharger) :

```bash
docker compose up --build
```

**Mode vrais modèles** :

```bash
docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build
```

Les vrais modèles sont sur le Drive de l'équipe : il faut les copier dans le dossier `models/` avant de
lancer cette commande (liste des fichiers dans [Installation](docs/installation.md#utiliser-les-vrais-modèles)).
Les fichiers `.pt` ne sont jamais dans Git.

Puis ouvrir http://localhost:8080 (application web interne : connexion, analyse, diagnostic et rapport PDF),
http://localhost:8501 (interface Streamlit) ou http://localhost:8000/docs (API).
Il faut un compte pour se connecter : pour créer le premier, voir [Application web](docs/application.md#lancer).
Installation sans Docker et tests : voir [Installation](docs/installation.md).

## Documentation

| Page | Ce qu'on y trouve |
| --- | --- |
| [Installation](docs/installation.md) | Installer, tester et lancer l'application ; les routes de l'API |
| [Application web](docs/application.md) | Connexion, accueil du service, espace de lecture, diagnostic et rapport PDF, données gardées ou non |
| [Guide de démonstration](docs/demonstration.md) | Préparer, lancer, dérouler et nettoyer une démonstration avec les vrais modèles |
| [Déployer sur un serveur](docs/deploiement.md) | Images publiées sur ghcr.io : modèles à part, premier compte, HTTPS, limites ; démonstration par tunnel public |
| [Publier sur Hugging Face](docs/deploiement-huggingface.md) | Guide d'un Space Docker prêt mais **non utilisé** (les Spaces Docker sont payants) et jamais exécuté de bout en bout |
| [État du projet](docs/etat-du-projet.md) | Ce qui était prévu, ce qui est fait, ce qui reste, partie par partie |
| [Les données](docs/donnees.md) | Les cinq jeux, leurs étiquettes, les corrections et les citations |
| [Reproduire les données](docs/reproduire-donnees.md) | Télécharger et ranger chaque jeu, pas à pas |
| [Le pipeline](docs/pipeline.md) | DVC : inventaire, découpage sans fuite, jeu du routeur |
| [Le routeur](docs/routeur.md) | Le modèle qui reconnaît le type de radio : méthode, résultats, limites |
| [Les modèles spécialisés](docs/modeles.md) | Préparer les images, entraîner et évaluer un modèle par type |
| [L'API](docs/api.md) | Les routes, des exemples de réponses, les images refusées et le journal |
| [Le format des modèles](docs/format-modeles.md) | Ce que contient un fichier `model.pt`, et comment la version est calculée |
| [Changer de version](docs/retour-en-arriere.md) | Passer d'une version de modèle à l'autre, ou revenir en arrière, sans reconstruire |
| [Limites](docs/limites.md) | Ce que le projet ne garantit pas |
| [Contribuer](CONTRIBUTING.md) | Règles de travail, organisation du dépôt, vérifications automatiques |

## État d'avancement

| Brique | État |
| --- | --- |
| API, interface, Docker, tests, CI | Fonctionnent avec des faux modèles |
| Données : téléchargement, inventaire, découpage sans fuite (DVC) | Terminé |
| Routeur | Entraîné (F1 macro 0,9974 sur le test) et branché dans l'API |
| Modèles spécialisés | Scripts de préparation, d'entraînement et d'évaluation en place ; entraînement en cours |

## Licence

Code : tous droits réservés, voir [LICENSE](LICENSE).
Les jeux de données ont leurs propres licences : voir [Les données](docs/donnees.md#citations).
