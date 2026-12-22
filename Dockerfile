FROM python:3.11-slim

WORKDIR /srv
# Par défaut : l'API avec PyTorch (CPU). La vérification automatique passe
# REQUIREMENTS=requirements.txt pour une image légère, sans PyTorch.
ARG REQUIREMENTS=requirements-api-torch.txt
COPY requirements.txt requirements-api-torch.txt ./
RUN pip install --no-cache-dir --timeout 120 --retries 5 -r ${REQUIREMENTS}

COPY app ./app
COPY modules.yaml modules.torch.yaml ./

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
