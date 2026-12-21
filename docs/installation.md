[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Installation et lancement

Comment récupérer le code, l'installer, le tester et lancer l'application.

## Ce qu'il faut sur la machine

- Git
- Python 3.11
- Docker et Docker Compose (seulement pour lancer avec Docker)

## Récupérer le code

```bash
git clone https://github.com/Mani26368/xray-assistant.git
cd xray-assistant
```

## Installer les dépendances

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Vérifier que tout marche

```bash
pytest
```

Aucun test n'a besoin des données : ils utilisent de fausses images. Le résultat dépend de ce qui est
installé :

| Ce qui est présent | Résultat |
| --- | --- |
| `requirements-dev.txt` seul (comme le premier job de la CI) | 18 tests passent, 5 fichiers de tests sont ignorés |
| avec PyTorch, sans `models/router.pt` | 52 tests passent, 7 sont ignorés |
| avec PyTorch et `models/router.pt` | 59 tests passent |

## Lancer l'application

**Avec Docker** (le plus simple), avec les faux modèles :

```bash
docker compose up --build
```

L'image contient PyTorch en version CPU (`requirements-api-torch.txt`) : la première construction
est donc longue. Pour les vrais modèles, voir [plus bas](#utiliser-les-vrais-modèles).

**Sans Docker**, dans deux terminaux :

```bash
# Terminal 1 : l'API
uvicorn app.main:app --reload

# Terminal 2 : l'interface
API_URL=http://localhost:8000 streamlit run ui/streamlit_app.py
```

Puis ouvrir :

| Adresse | Ce qu'on y trouve |
| --- | --- |
| http://localhost:8501 | L'interface : on charge une radio et on clique sur « Analyser » |
| http://localhost:8000/docs | La documentation de l'API, pour la tester directement |

## Ce que fait l'API

| Route | Rôle |
| --- | --- |
| `GET /health` | Vérifie que l'API répond |
| `GET /modules` | Liste les modèles, leurs étiquettes, seuils et versions |
| `POST /predict` | Reçoit une image, renvoie le type de radio, le résultat, la confiance et la carte de chaleur |
| `POST /reload` | Relit `modules.yaml` sans redémarrer (utile pour changer de version de modèle) |

**La carte de chaleur** (Grad-CAM) montre où le modèle a regardé. Elle ne prouve pas la cause du
diagnostic. Démonstration technique, non clinique.

Pour les dents, la réponse est par exemple `carie + incluse`, ou `saine`, et le champ
`heatmap_label` dit pour quel problème la carte est faite.

Chaque prédiction est notée dans `logs/predictions.jsonl` (date, type, résultat, confiance,
temps de réponse).

## Utiliser les vrais modèles

Les modèles ne sont pas dans Git. Les récupérer sur le Drive de l'équipe et les copier ainsi :

```
models/router.pt
models/thorax/model.pt
models/os/model.pt
models/genou/model.pt
models/colonne/model.pt
models/dents/model.pt
```

`modules.yaml` garde les faux modèles (développement et CI). `modules.torch.yaml` utilise les six vrais
modèles. Si un fichier manque, l'API ne démarre pas et le message dit lequel.

**Avec Docker :**

```bash
docker compose -f docker-compose.yml -f docker-compose.torch.yml up --build
```

Puis vérifier sur http://localhost:8000/modules que les versions sont celles des fichiers
(par exemple `colonne-epoque5-...`) et non `v0-mock`.

**Sans Docker**, après `pip install -r requirements-api-torch.txt` (Linux ou Windows) :

```bash
MODULES_CONFIG=modules.torch.yaml uvicorn app.main:app
```

Sous PowerShell : `$env:MODULES_CONFIG="modules.torch.yaml"; uvicorn app.main:app`.

**Changer de version** (par exemple la version 2 des dents) : copier le fichier dans
`models_v2/dents/model.pt`, mettre ce chemin pour `dents` dans `modules.torch.yaml`, puis appeler
`POST /reload`. Pour revenir en arrière, remettre `models/dents/model.pt` et rappeler `POST /reload`.

Les modèles répondent à toute image, même si ce n'est pas une radio : le refus « type inconnu » du
routeur ne suffit pas à l'empêcher.

**Vérifier le code comme la CI :**

```bash
pytest -v
ruff check --select E9,F app ui tests training
```

Les tests qui ont besoin de PyTorch ou d'un fichier de modèle sont ignorés s'ils ne les trouvent pas.
