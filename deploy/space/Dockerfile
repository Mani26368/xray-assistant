# Dockerfile du Space Hugging Face (le seul que Hugging Face construit).
# Il clone le dépôt public GitHub à une étiquette de version, puis fait la même installation que
# Dockerfile.space (même script : deploy/space/installer.sh, même démarrage : deploy/space/demarrer.sh).
# VERSION : étiquette (tag) Git à déployer ; la changer pour mettre à jour le Space.
FROM python:3.11-slim

ARG VERSION=v0.1.0
ARG REQUIREMENTS=requirements-api-torch.txt
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    COOKIE_SECURE=1 \
    AUTH_REQUISE=1 \
    MODULES_CONFIG=modules.torch.yaml \
    HF_HOME=/home/user/.cache/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "${VERSION}" https://github.com/Mani26368/xray-assistant.git /home/user/app

WORKDIR /home/user/app
RUN REQUIREMENTS="${REQUIREMENTS}" bash deploy/space/installer.sh

USER 1000
EXPOSE 7860
CMD ["bash", "deploy/space/demarrer.sh"]
