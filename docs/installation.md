[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Limites](limites.md)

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

Les 6 tests doivent passer. Ils n'ont pas besoin des données : ils utilisent les faux modèles.

## Lancer l'application

**Avec Docker** (le plus simple) :

```bash
docker compose up --build
```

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

Chaque prédiction est notée dans `logs/predictions.jsonl` (date, type, résultat, confiance,
temps de réponse).
