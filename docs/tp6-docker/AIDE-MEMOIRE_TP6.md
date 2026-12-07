# TP6 : aide-mémoire des commandes et réglages

Commandes en PowerShell, variante bash quand elle diffère. Seules les versions Linux ont été exécutées ; les commandes PowerShell et les réglages de Docker Desktop n'ont pas été testés.

## 1. Réglages avant de commencer

| Réglage | Valeur |
|---|---|
| Docker Desktop (Windows) | moteur **WSL 2** activé, état « Engine running » |
| Virtualisation (BIOS) | activée |
| Ressources conseillées | 8 Go de RAM, 10 Go de disque libres |
| Python du dépôt | 3.10 ou plus (le kit le vérifie) |
| Versions épinglées dans `requirements.txt` | fastapi 0.165.0, uvicorn 0.55.0, scikit-learn 1.9.1, numpy 2.5.5, pydantic 2.14.4 |
| Fichier `.env` | copié depuis `.env.example`, listé dans `.gitignore` |
| Modèle | `models/model.joblib` présent (`dvc pull` ou `python -m src.train`) |
| Colab | inutilisable (pas de Docker), utiliser Codespaces |

## 2. Commandes par étape

### Préparation (J-7)
```powershell
docker --version
docker compose version
docker run --rm hello-world
docker pull python:3.12-slim
docker pull ghcr.io/mlflow/mlflow:v3.4.0      # facultatif, 1,25 Go
```

### T1 : kit et état de départ
```powershell
.venv\Scripts\Activate.ps1                     # bash : source .venv/bin/activate
python appliquer_tp6.py --check
python appliquer_tp6.py
Copy-Item .env.example .env                    # bash : cp .env.example .env
pytest -q tests\test_api.py                    # 5 passed
pytest -q tests\test_tp6_conformite.py         # 19 failed, 1 passed
```

### T3 à T5 : construire et mesurer
```powershell
docker build -f Dockerfile -t sentiment-api:v1 . --progress=plain
docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"
New-Item -ItemType Directory -Force etapes | Out-Null
Copy-Item Dockerfile etapes\Dockerfile.v1
docker image prune -f
docker image ls sentiment-api
docker history sentiment-api:v1
Measure-Command { docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . | Out-Null }   # bash : time docker build ...
Add-Content api\main.py "# test du cache"       # bash : echo "# test du cache" >> api/main.py
docker build -f Dockerfile -t sentiment-api:v2 . --progress=plain
```

### T6 : conteneur à la main
```powershell
docker run -d --name api-tp6 -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:v2
docker ps
curl.exe http://localhost:8000/health
Invoke-RestMethod -Uri http://localhost:8000/predict -Method Post -ContentType "application/json" -Body '{"text":"Excellent produit je recommande vivement"}'
docker logs api-tp6
docker exec api-tp6 id
docker inspect api-tp6 --format "{{.State.Health.Status}}"
docker stop api-tp6; docker rm api-tp6
```
Variante bash pour le volume : `-v "$PWD/models:/models:ro"`.

### T7 : deux étapes
```powershell
docker build -t sentiment-api:v3 .
docker image ls sentiment-api
```

### T8 à T11 : Compose
```powershell
docker compose config
docker compose up -d --build --wait api
docker compose up -d --build --wait
docker compose ps
docker compose logs api --since 1m
docker compose exec api env
docker compose --profile tracking up -d mlflow
docker compose --profile tracking down
docker volume ls
docker compose down                             # down -v supprime aussi les volumes
```

### T12 à T13 : validation et Git
```powershell
python scripts\smoke_test.py                    # 9/9 ; options : --keep, --no-build
pytest -q                                       # 25 passed
git status                                      # .env ne doit pas apparaître
git add Dockerfile .dockerignore docker-compose.yml .env.example .gitignore api ui scripts tests docs
git commit -m "TP6 : conteneurisation et Compose"
git tag tp6
git push --follow-tags
```

### Nettoyage
```powershell
docker compose --profile tracking down
docker image prune -f
docker system df
```

## 3. Réglages dans les fichiers

**`api/model.py`** : `MODEL_PATH = Path(os.getenv("MODEL_PATH", "models/model.joblib"))`

**`.dockerignore`** : `.git`, `.dvc`, `.venv`, `venv`, `__pycache__`, `*.pyc`, `.pytest_cache`, `.env`, `models/`, `data/`, `tests/`, `*.md`, `docs/`, `etapes/`, `docker-compose*.yml`, `Dockerfile*`

**`Dockerfile` (version finale)**

| Instruction | Réglage |
|---|---|
| `FROM` | `python:3.12-slim`, version épinglée, deux étapes (`AS builder`, `AS runtime`) |
| `ENV` | `PIP_NO_CACHE_DIR=1`, `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1`, `MODEL_PATH=/models/model.joblib` |
| Ordre des couches | `COPY requirements.txt`, puis `RUN pip install`, puis `COPY api ./api` |
| Utilisateur | `RUN useradd --create-home --uid 10001 appuser` puis `USER appuser` |
| `HEALTHCHECK` | `--interval=10s --timeout=3s --start-period=10s --retries=5`, appel de `/health` avec Python (pas de `curl` dans l'image slim) |
| `CMD` | forme exec : `["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]` |

**`docker-compose.yml`**

| Service | Réglages |
|---|---|
| `api` | `build`, `env_file: .env`, `MODEL_PATH: /models/model.joblib`, `ports: "${API_PORT:-8000}:8000"`, `volumes: ./models:/models:ro`, `restart: unless-stopped`, `healthcheck` |
| `ui` | `build` avec `ui/Dockerfile`, `API_URL: http://api:8000`, `ports: "${UI_PORT:-8501}:8501"`, `depends_on: api: condition: service_healthy` |
| `mlflow` | `profiles: ["tracking"]`, image `ghcr.io/mlflow/mlflow:v3.4.0`, volume nommé `mlflow-data`, port `${MLFLOW_PORT:-5000}` |
| Global | `name: sentiment-app`, réseau `backend`, volume `mlflow-data` |

**`.env`** : `API_PORT=8000`, `UI_PORT=8501`, `UVICORN_LOG_LEVEL=info` (mettre `warning` pour masquer les journaux d'accès), `MLFLOW_PORT=5000`. Ne jamais le versionner.

## 4. Les trois pièges à retenir

- Si `./models` n'existe pas, Docker le crée vide sans erreur, puis l'API plante.
- Dans le conteneur, `uvicorn` doit écouter sur `0.0.0.0`, sinon l'API est injoignable depuis l'hôte.
- Dans Compose, l'interface joint l'API par `http://api:8000`, jamais par `localhost`.
