# Assistant IA multi-radiographies

Un assistant qui aide le médecin à lire une radiographie. Il reconnaît le type de radio (thorax, os,
genou, colonne ou dents), l'envoie au modèle spécialisé de ce type, puis affiche un résultat, un score
de confiance et une carte qui montre la zone regardée par le modèle.

Projet du cours « Déploiement de modèles IA », Master 2 Intelligence Artificielle et Modélisation des
Données, Université de Djibouti, 2026-2027. Encadrant : Pr Engelbert MEPHU.

> **Démonstration technique, non clinique.** Le système ne pose pas de diagnostic et ne doit servir à
> soigner personne. Le médecin garde toujours la décision.

**À lire en premier :** [le rapport](rapport/rapport.pdf) et [la présentation](rapport/presentation.pptx).

## Le projet en bref

Un modèle entraîné dans un notebook ne suffit pas : un médecin ne peut pas s'en servir. Ce projet va des
données jusqu'à une application utilisable, capable d'expliquer ses réponses, de refuser une image
qu'elle ne connaît pas et de changer de modèle sans s'arrêter.

```mermaid
flowchart LR
    A[Radiographie] --> B["Contrôle de l'image"]
    B --> C{Routeur}
    C --> D[Modèle thorax]
    C --> E[Modèle os]
    C --> F[Modèle genou]
    C --> G[Modèle colonne]
    C --> H[Modèle dents]
    D & E & F & G & H --> I["Résultat, confiance, carte Grad-CAM"]
    C -->|"confiance sous 60 %"| J["Type inconnu : refus de répondre"]
    I --> K[Le médecin décide]
```

Chaque type de radio a son propre modèle. On peut donc en améliorer un, ou en ajouter un, sans toucher
aux autres.

## Les résultats

Tous les modèles sont des ResNet18 pré-entraînés, adaptés à 13 792 radiographies issues de cinq jeux publics.
La baseline est le score d'un modèle qui ne regarde pas l'image.

| Modèle | Ce qu'il répond | Images de test | F1 macro | Baseline |
| --- | --- | --- | --- | --- |
| Routeur | Le type de radio, ou « autre » | 634 | 0,998 | – |
| Colonne | Normale, spondylolisthésis ou scoliose | 51 | 0,901 | 0,236 |
| Thorax | Normal ou tuberculose | 99 | 0,858 | 0,336 |
| Genou | Gravité de l'arthrose, en 3 niveaux | 1 656 | 0,755 | 0,241 |
| Os | Fracture ou pas de fracture | 600 | 0,717 | 0,452 |
| Dents | Oui ou non pour 5 problèmes | 34 | 0,560 | 0,385 |

Les groupes de test sont petits et chaque type vient d'une seule source : ces scores ne disent pas ce que
le système vaudrait dans un autre hôpital. Voir [les résultats détaillés](reports/README.md) et
[les limites](docs/limites.md).

## La chaîne MLOps

| Besoin | Réponse du projet |
| --- | --- |
| Versionner | Git pour le code, DVC pour les données, MLflow pour les 9 versions des modèles |
| Tester | Plus de 170 tests et trois contrôles GitHub Actions à chaque pull request |
| Déployer | API FastAPI et application web dans Docker, images publiées sur ghcr.io |
| Surveiller | Journal de chaque analyse, tableau de bord et avis des médecins |
| Revenir en arrière | Changement de version depuis l'application, sans redémarrage |

## Essayer l'application

Il faut Git et Docker. Une seule commande lance l'application complète, avec les vrais modèles :

```bash
git clone https://github.com/Mani26368/xray-assistant.git
cd xray-assistant
docker compose -f docker-compose.demo.yml up --build
```

Le premier lancement est long : il installe PyTorch et télécharge les modèles. À la fin, le terminal affiche
l'adresse, les matricules et un mot de passe créé sur votre ordinateur.

[Le guide pas à pas](docs/essayer.md) donne aussi des radiographies d'exemple et les solutions aux problèmes
courants. Pour développer, avec ou sans Docker, voir [Installation](docs/installation.md).

## Le dépôt

| Dossier | Contenu |
| --- | --- |
| `rapport/` | Le rapport et la présentation |
| `app/` | L'API : contrôle de l'image, routeur, modèles, Grad-CAM, connexion |
| `web/` | L'application web du médecin et de l'administrateur |
| `ui/` | Une interface Streamlit, pour le développement |
| `scripts/`, `dvc.yaml` | La préparation des données |
| `training/`, `notebooks/` | L'entraînement et l'évaluation des modèles |
| `mlops/` | L'enregistrement des versions dans MLflow |
| `reports/`, `metrics/` | Les scores des modèles |
| `tests/` | Les tests automatiques |
| `docs/` | La documentation |

## La documentation

- **Utiliser :** [Essayer](docs/essayer.md) · [Installation](docs/installation.md) · [Application web](docs/application.md) ·
  [Guide de démonstration](docs/demonstration.md) · [API](docs/api.md)
- **Données et modèles :** [Les données](docs/donnees.md) ·
  [Reproduire les données](docs/reproduire-donnees.md) · [Pipeline](docs/pipeline.md) ·
  [Routeur](docs/routeur.md) · [Modèles spécialisés](docs/modeles.md)
- **Versions et déploiement :** [Versions](docs/versions.md) ·
  [Format des modèles](docs/format-modeles.md) · [Retour en arrière](docs/retour-en-arriere.md) ·
  [Déployer sur un serveur](docs/deploiement.md) · [Hugging Face](docs/deploiement-huggingface.md)
- **Suivi :** [État du projet](docs/etat-du-projet.md) · [Limites](docs/limites.md) ·
  [Plan de départ](docs/presentation_architecture.md) · [Contribuer](CONTRIBUTING.md)

## L'équipe

| Membre | Partie |
| --- | --- |
| Fatouma Soubere Mahamoud | Données et routeur |
| Kadiga Ali Ahmed | Modèles spécialisés, Grad-CAM |
| Mako Mohamed Aden | Architecture, API, Docker, application web |
| Madina Ali Banoita | Versions, tests, rapport |

## Licences

- **Le code :** tous droits réservés, consultation uniquement. Voir [LICENSE](LICENSE).
- **Les données :** chaque jeu garde la licence de ses auteurs. Voir [LICENCES-DONNEES.md](LICENCES-DONNEES.md).
