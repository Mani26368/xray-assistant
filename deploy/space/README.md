---
title: Assistant IA multi-radiographies
sdk: docker
app_port: 7860
pinned: false
short_description: Démonstration technique, non clinique. Patients fictifs uniquement.
---

# Assistant IA multi-radiographies (Space de démonstration)

**Démonstration technique, non clinique. Patients fictifs uniquement.** Ne jamais envoyer une vraie radiographie
de patient : les images passent par les serveurs d'un tiers.

Cette application reconnaît le type d'une radiographie (thorax, os, genou, colonne, dents) et envoie l'image au
modèle spécialisé. Le médecin garde la décision.

- Code, documentation et licence : https://github.com/Mani26368/xray-assistant
- Ouvrir l'adresse directe de l'application (`https://<nom-du-space>.hf.space`) et non la page intégrée de
  huggingface.co : sinon les cookies de connexion ne fonctionnent pas.
- Ce Space contient seulement ce fichier et un `Dockerfile` qui récupère le code à une version donnée. Aucun
  modèle ni aucune radio n'est dans ce dépôt. Les étapes de déploiement :
  `docs/deploiement-huggingface.md` dans le dépôt GitHub.
