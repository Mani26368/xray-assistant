# Assistant IA multi-radiographies

Démonstration technique (non clinique) d'un assistant qui aide le médecin à lire une radiographie.
Un routeur reconnaît le type de radio, l'envoie au bon modèle spécialisé, puis le résultat est
affiché avec sa confiance et une carte de chaleur. Le médecin garde toujours la décision.

Projet de groupe du cours « Déploiement de modèles IA » (M2 IAMD), équipe de 4 sur 5 jours.

## Lancer le projet

Avec Docker (API sur le port 8000, interface sur le port 8501) :

```bash
docker compose up --build
```

Sans Docker :

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # API sur http://localhost:8000/docs
API_URL=http://localhost:8000 streamlit run ui/streamlit_app.py
```

Lancer les tests :

```bash
pytest
```

## Structure

| Dossier ou fichier | Rôle |
| --- | --- |
| `app/` | API FastAPI (routeur, modules, carte de chaleur, journal des prédictions) |
| `modules.yaml` | Liste des modules. Ajouter un type de radio = ajouter un bloc ici |
| `models/` | Les modèles entraînés (non versionnés dans Git) |
| `ui/` | Interface Streamlit |
| `tests/` | Tests de l'API |
| `logs/` | Journal des prédictions (non versionné) |

Pour l'instant, tous les modèles sont des faux modèles (`backend: mock`) afin de développer l'API et
l'interface sans attendre l'entraînement.

## Règles du dépôt

- **Aucune image de radio dans Git.** Les licences l'interdisent (surtout le thorax NLM). Le dossier `data/` est ignoré.
- On travaille sur des branches (`feature/...`) et on fusionne dans `main` par pull request, tests verts.
- Un message de commit court et clair, au présent (par exemple « Ajoute le module genou »).

## Données et licences

Chaque jeu de données doit être cité et sa licence respectée. Le détail est dans le document du projet.

| Type | Jeu de données |
| --- | --- |
| Thorax | NLM Montgomery et Shenzhen (conditions du ReadMe) |
| Os | FracAtlas (CC BY 4.0) |
| Genou | Knee Osteoarthritis Severity Grading (CC BY 4.0) |
| Colonne | Jeu de la colonne vertébrale, Mendeley (CC BY 4.0) |
| Dents | Dental OPG XRAY Dataset (CC BY 4.0) |

Licence : tous droits réservés, voir LICENSE
