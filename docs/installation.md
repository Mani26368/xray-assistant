[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Installation et lancement

Comment récupérer le code, l'installer, le tester et lancer l'application.

**Pour seulement essayer l'application**, une commande suffit : voir [Essayer l'application](essayer.md).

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
| `requirements-dev.txt` seul (comme le premier job de la CI) | les fichiers de tests qui demandent PyTorch sont ignorés |
| avec PyTorch, sans modèle dans `models/` | 179 tests : 168 passent, 11 sont ignorés (routeur absent, MLflow non installé) |
| avec PyTorch et les fichiers du routeur | quelques tests de plus, un par fichier de routeur présent |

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
| http://localhost:8000/docs | La documentation de l'API, pour la tester directement (se connecter d'abord sur http://localhost:8080) |

## Ce que fait l'API

| Route | Rôle |
| --- | --- |
| `GET /health` | Vérifie que l'API répond |
| `GET /modules` | Liste les modèles, leurs étiquettes, seuils et versions |
| `POST /predict` | Reçoit une image, renvoie le type de radio, le résultat, la confiance et la carte de chaleur |
| `POST /reload` | Relit `modules.yaml` sans redémarrer (utile pour changer de version de modèle) |
| `POST /auth/connexion`, `POST /auth/deconnexion`, `GET /auth/moi` | Connexion du personnel médical (voir [Application web](application.md)) |

Sauf `/health`, les routes demandent une connexion ; `/reload` est réservé aux administrateurs.
Créer un compte d'abord : `python -m app.auth ajouter --nom "Dr Ahmed Ali"` (la commande affiche son matricule, par exemple `RAD-0001`).

**La carte de chaleur** (Grad-CAM) montre où le modèle a regardé. Elle ne prouve pas la cause du
diagnostic. Démonstration technique, non clinique.

Pour les dents, la réponse est par exemple `carie + incluse`, ou `saine`, et le champ
`heatmap_label` dit pour quel problème la carte est faite.

Chaque prédiction est notée dans `logs/predictions.jsonl` (date, type, résultat, confiance,
temps de réponse).

## Utiliser les vrais modèles

Les modèles ne sont pas dans l'historique Git. `docker-compose.demo.yml` les télécharge tout seul
([Essayer l'application](essayer.md)). Pour les installer à la main, les récupérer sur le Drive de l'équipe et
les copier ainsi :

```
models/router_v2.pt            Drive : xray-projet/models/router_v2.pt
models/thorax/model.pt
models/os/model.pt
models/genou/model.pt
models/colonne/model.pt
models/dents/model.pt          Drive : xray-projet/seuils_cv/dents/model.pt
```

Ce sont les versions retenues (voir [Le routeur](routeur.md) et `reports/README.md`). Les versions précédentes
restent sur le Drive pour revenir en arrière : `models/router.pt` (routeur v1), `models_v2/dents/model.pt`
(dents v2, seuils de la validation) et `models/dents/model.pt` (dents v1). Attention : pour les dents, le
fichier à copier dans `models/dents/` vient du dossier `seuils_cv/dents/` du Drive, pas de `models/dents/`.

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

**Changer de version** : copier le fichier voulu, mettre son chemin dans `modules.torch.yaml`, puis
appeler `POST /reload`. Pour revenir en arrière, remettre l'ancien chemin et rappeler `POST /reload`.

Le routeur v2 refuse les images médicales qui ne sont pas une de nos radios, le bruit et les captures
d'écran testées. Les images unies et certaines photos peuvent encore passer (voir [Limites](limites.md)).

**Vérifier le code comme la CI :**

```bash
pytest -v
ruff check --select E9,F app ui tests training
```

Les tests qui ont besoin de PyTorch ou d'un fichier de modèle sont ignorés s'ils ne les trouvent pas.
