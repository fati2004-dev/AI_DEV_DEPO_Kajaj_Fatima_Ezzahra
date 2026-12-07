# Rapport TP6 : conteneuriser l'API et la déployer avec Docker Compose

Binôme : ____________________ / ____________________ · Date : 07/12/2026

Poste : Windows 11 Pro, PowerShell 5.1, Docker 29.5.3 (client), Docker Compose v5.1.4, Docker Desktop 4.78.0.

Documents du TP : [docs/tp6-docker/](tp6-docker/) (énoncé, prérequis, marche à suivre Windows, aide-mémoire).

> **État au 07/12/2026.** Tous les fichiers sont écrits et vérifiés sans Docker : `docker compose config`
> valide, 25 tests de conformité verts, image simulée en local (voir « Vérifications faites sans Docker »).
> Docker Desktop ne démarrait pas sur ce poste (difficulté n° 1) : les mesures marquées **à mesurer** sont
> à relever avec `scripts\mesures_tp6.ps1` et `python scripts\smoke_test.py`, puis à recopier ici.

## 1. Fichiers rendus

| Fichier | Contenu |
| --- | --- |
| `Dockerfile` | Version finale (v3), deux étapes : `builder` (venv dans `/opt/venv`), `runtime` (non root, `HEALTHCHECK`) |
| `etapes/Dockerfile.v1`, `etapes/Dockerfile.v2` | Versions intermédiaires (naïve, puis cache + non root + `HEALTHCHECK`) |
| `.dockerignore` | `.git`, `.dvc`, `.venv*`, caches, `.env`, `models/`, `data/`, `tests/`, docs, artefacts du paquet |
| `docker-compose.yml` | Services `api`, `ui`, `mlflow` (profil `tracking`), réseau `backend`, volume `mlflow-data` |
| `ui/Dockerfile` | Image Streamlit, non root, `HEALTHCHECK` sur `/_stcore/health` |
| `requirements-api.txt`, `requirements-ui.txt` | Dépendances de chaque image, versions figées |
| `api/model.py`, `sentiment_app/predict.py` | Chemin du modèle lu dans `MODEL_PATH` |
| `.env.example`, `.gitignore` | Configuration type ; `.env` ignoré par Git |
| `scripts/smoke_test.py` | Test de réception, 9 vérifications |
| `scripts/mesures_tp6.ps1` | Relève automatique des mesures T3 à T7 |
| `tests/test_tp6_conformite.py` | 25 tests de conformité (fichiers, sans lancer Docker) |
| `Dockerfile.autonome` | Extension : image qui embarque le modèle |

### Adaptations au dépôt (écarts volontaires avec la marche à suivre)

| Marche à suivre | Ce dépôt | Raison |
| --- | --- | --- |
| `models/model.joblib` | `models/sentiment.joblib`, `MODEL_PATH=/models/sentiment.joblib` | Nom du modèle depuis le TP2 ; c'est la sortie de l'étape `train` de DVC (TP5) et tous les tests l'utilisent. |
| `COPY requirements.txt` | `COPY requirements-api.txt` | `requirements.txt` contient MLflow, DVC, Streamlit, pytest, sentence-transformers (donc PyTorch) : plusieurs Go inutiles à l'API. |
| `COPY api ./api` | `COPY sentiment_app ./sentiment_app` puis `COPY api ./api` | Depuis le paquetage, `api/model.py` importe `sentiment_app.predict`. Le `.dockerignore` exclut `sentiment_app/models/*.joblib`. |
| `{"status":"ok","model_loaded":true}` | `{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}` | Contrat de `/health` fixé au TP3 et testé depuis. |
| Labels `positif`/`négatif` | `POSITIVE` / `NEGATIVE` / `INDETERMINE` | Contrat de `/predict` du TP3-TP4 (abstention sous 0,60). |
| `pytest -q` : 25 passed | `pytest -q` : 160 passed, 6 xfailed | Le dépôt contient aussi les tests des TP1 à TP5. |

## 2. Mesures

À relever avec `powershell -ExecutionPolicy Bypass -File scripts\mesures_tp6.ps1` (journal dans
`etapes\mesures.log`).

| Mesure | Valeur | Ordre de grandeur de l'énoncé |
| --- | --- | --- |
| T3 contexte sans `.dockerignore` | **à mesurer** | 557 Mo (dépend de `.venv`) |
| T3 contexte avec `.dockerignore` | **à mesurer** | 1,35 ko |
| T3 `.env` et `.venv` visibles dans `/app` (v1 sans `.dockerignore`) | **à constater** | oui |
| T4 taille v1 | **à mesurer** | 700 Mo |
| T4 couche `RUN pip install` (v1) | **à mesurer** | 370 Mo |
| T4 v1 rebuild sans changement | **à mesurer** | < 1 s |
| T4 v1 rebuild après modification de `api/main.py` | **à mesurer** | 30 s |
| T5 v2 à froid | **à mesurer** | 20 à 30 s |
| T5 v2 après modification de `api/main.py` (`pip install` CACHED ?) | **à mesurer** | < 2 s, CACHED |
| T5 v2 après modification de `requirements-api.txt` | **à mesurer** | 20 s |
| T5 taille v2 | **à mesurer** | 557 Mo |
| T7 taille v3 | **à mesurer** | 574 Mo |

Remarque : notre v1 installe déjà `requirements-api.txt`. Sans cette adaptation, `COPY . .` puis
`pip install -r requirements.txt` aurait installé PyTorch et MLflow, et la v1 aurait pesé plusieurs Go.

## 3. Contrôles T6 à T11 (à recopier depuis le terminal)

```text
T6  curl.exe -s http://localhost:8000/health      -> à recopier
T6  POST /predict "Excellent produit..."          -> à recopier
T6  docker exec api-tp6 id                         -> attendu : uid=10001(appuser) gid=10001(appuser)
T6  docker inspect ... Health.Status               -> attendu : healthy
T6  panne 1 (sans volume)                          -> attendu : FileNotFoundError: Modèle introuvable : /models/sentiment.joblib ... Application startup failed
T6  panne 2 (--host 127.0.0.1, port 8001)          -> attendu : connexion refusée ou réponse vide
T8  docker compose ps                              -> à recopier
T9  prédiction avant l'expérience : ________________________________
T9  après MODEL_PATH=/models/absent.joblib         -> à recopier (ui « Created », jamais démarrée)
T10 UVICORN_LOG_LEVEL=warning                      -> plus de lignes « GET /health 200 » dans les logs
T11 code HTTP MLflow                               -> à recopier (attendu 200) ; volume sentiment-app_mlflow-data
```

## 4. Test de réception et tests de conformité

```text
> python scripts\smoke_test.py
à recopier (attendu : Résultat : 9/9 vérifications réussies)
```

```text
> python -m pytest -q
160 passed, 6 xfailed
> python -m pytest -q tests\test_tp6_conformite.py
25 passed
```

### Vérifications faites sans Docker (07/12/2026)

- `docker compose config --quiet` : code de retour 0, `MODEL_PATH`, ports et volume bien résolus depuis `.env`.
- Simulation du conteneur : un dossier ne contenant que `api/` et `sentiment_app/` (sans `.joblib`), comme
  l'image, lancé avec `MODEL_PATH` vers un modèle externe :
  `INFO: Modèle chargé depuis ...\sim\models\sentiment.joblib`, `/health` → `{"status":"OK",...}`,
  `/predict` → `{"label":"POSITIVE","score":0.777,...}`.
- Même simulation avec `MODEL_PATH` vers un fichier absent : `FileNotFoundError: Modèle introuvable ...`
  puis `ERROR: Application startup failed. Exiting.` (l'API échoue vite, comme attendu au T6).

## 5. Questions de compréhension

**Q1. Cache.** Docker construit une couche par instruction et réutilise une couche si l'instruction et
ses entrées sont identiques à celles du build précédent ; pour un `COPY`, l'entrée est l'empreinte des
fichiers copiés. Dès qu'une couche change, **toutes les suivantes** sont reconstruites. En v1, `COPY . .`
précède `RUN pip install` : modifier un commentaire de `api/main.py` change l'empreinte du `COPY`, donc
`pip install` est rejoué (mesure T4 : ____ s). En v2, `COPY requirements-api.txt .` puis `RUN pip install`
viennent avant `COPY api ./api` : seul le dernier `COPY` change, l'installation reste `CACHED` (T5 :
____ s). Si l'on modifie `requirements-api.txt` en v2, l'empreinte de la première copie change : l'installation
et tout ce qui suit sont refaits (T5 : ____ s). C'est voulu, puisque les dépendances ont changé.

**Q2. Réseau.** (a) Dans un conteneur, `127.0.0.1` désigne l'interface de boucle locale **du conteneur**.
Le port publié (`-p 8000:8000`) fait arriver les requêtes de l'hôte sur l'interface réseau du conteneur,
pas sur sa boucle locale : un serveur lié à `127.0.0.1` ne les reçoit jamais (panne 2 du T6). `0.0.0.0`
écoute sur toutes les interfaces. Sur le poste, `127.0.0.1` suffit (et protège) parce que client et
serveur sont sur la même machine. (b) Dans le conteneur `ui`, `localhost` est le conteneur `ui` lui-même,
où rien n'écoute sur 8000. Compose place `api` et `ui` sur le réseau `backend` avec un DNS interne qui
résout le **nom du service** `api` vers l'adresse du conteneur de l'API : d'où `http://api:8000` (port
interne, pas le port publié).

**Q3. Multi-étapes.** Mesures : v2 ____ Mo, v3 ____ Mo. Attendu : la v3 n'est **pas** plus petite (elle
peut même être un peu plus grosse). L'essentiel de l'image est l'image de base `python:3.12-slim` (environ
120 Mo décompressée) et surtout les bibliothèques scientifiques installées (scikit-learn, SciPy, NumPy :
plus de 200 Mo, voir `docker history`). Or la v2 n'installe déjà rien d'inutile : pas de compilateur
(les roues sont précompilées), pas de cache pip (`PIP_NO_CACHE_DIR=1`). L'étape `builder` n'a donc rien
à « laisser derrière elle » ; la v3 ajoute même un environnement virtuel complet (pip, setuptools) copié
d'un bloc. Une construction en deux étapes réduit fortement la taille quand il faut des **outils de
construction** absents à l'exécution : compiler des paquets depuis les sources (`gcc`, `build-essential`,
en-têtes `-dev`), ou produire un artefact (binaire Go, application front-end construite avec Node) dont
seul le résultat est copié dans une image minimale.

**Q4. Modèle en volume.** Avantages : (1) on change de modèle (réentraînement, version DVC, alias MLflow)
sans reconstruire ni republier l'image ; (2) l'image reste légère, générique et sans donnée
d'entraînement, et le même artefact sert en test et en production. Inconvénients : (1) le déploiement
dépend d'un fichier externe : si `./models` est absent, Docker crée un dossier **vide** et l'API plante
(piège du T8) ; (2) l'image seule n'est plus reproductible : la version servie dépend de ce qui est
monté, et il faut garantir la compatibilité du `.joblib` avec la version de scikit-learn de l'image
(figée à 1.5.2). On préfère embarquer le modèle (extension `sentiment-api:autonome`) quand le couple
code + modèle doit être un artefact unique, signé et immuable : déploiement sur une plateforme sans
volume partagé (Kubernetes à plusieurs répliques, serverless), retour arrière par simple changement de
tag, audit réglementaire de « ce qui tournait ».

**Q5. Hygiène et secrets.** Risques observés en T3 sans `.dockerignore` : (1) `.env` est copié dans
`/app` : toute personne qui récupère l'image (registre, `docker save`) lit la configuration et ses
secrets, même si on supprime le fichier dans une couche suivante (il reste dans l'historique des
couches) ; (2) `.venv`/`.venv311` (des centaines de Mo, binaires Windows inutilisables sous Linux), `.git`
(tout l'historique, y compris des fichiers supprimés) et les caches partent dans le contexte puis dans
l'image : build lent, image énorme, cache invalidé à chaque modification de n'importe quel fichier. Une
clé secrète se fournit **à l'exécution** : dans `.env` (ignoré par Git) chargé par `env_file`, ou mieux
avec les secrets Compose (`secrets:` monté en fichier dans `/run/secrets/`, lu par l'application), ou le
gestionnaire de secrets de la plateforme (GitHub Actions secrets, Vault, Kubernetes Secret). Jamais dans
`ENV` ni `ARG` du Dockerfile (visibles dans `docker history`), jamais dans Git.

## 6. Extension : image autonome

`Dockerfile.autonome` part de `sentiment-api:tp6` et copie le modèle avec `--chown=appuser:appuser`.

Première tentative (`COPY models/sentiment.joblib /app/modele/`) : échec attendu
`failed to compute cache key: "/models/sentiment.joblib": not found`, parce que `.dockerignore` exclut
`models/` du contexte. Solution sans toucher au `.dockerignore` : un **contexte de construction nommé**,
qui n'est pas filtré par le `.dockerignore` de la racine :

```powershell
docker compose build api
docker build -f Dockerfile.autonome --build-context modele=./models -t sentiment-api:autonome .
docker run -d --rm --name autonome -p 8002:8000 sentiment-api:autonome
curl.exe -s http://localhost:8002/health
docker exec autonome ls -l /app/modele
docker stop autonome
```

Sorties : **à recopier** (attendu : `/health` répond sans `-v`, fichier appartenant à `appuser`).

## 7. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
| --- | --- | --- |
| `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified.` | Docker Desktop arrêté | Lancer Docker Desktop |
| Docker Desktop se ferme au démarrage. Journal `com.docker.backend.exe.log` : `backend crashed ... initializing Inference manager: listening on unix://C:/Users/hp/AppData/Local/Docker/run/dockerInference: remove ...: The file cannot be accessed by the system.` | Fichier de socket Unix laissé par une session précédente (17/11), impossible à supprimer (`del` : *Error 1920*) | Dossier `%LOCALAPPDATA%\Docker\run` renommé en `run.ancien-...` ; même chose pour `%LOCALAPPDATA%\docker-secrets-engine` (`engine.sock`) |
| Puis, sur un socket tout neuf : `... (listener: The filename, directory name, or volume label syntax is incorrect.)` | Windows n'arrive plus à créer de socket Unix (AF_UNIX) : problème du système, pas du projet | **Redémarrer Windows**, puis relancer Docker Desktop ; si l'erreur persiste : *Troubleshoot > Reset to factory defaults* ou réinstallation. À compléter : ____ |
| `pip freeze` : `FileNotFoundError: [WinError 3] ... Ecole Marocaine des Sciences de l'Ingénieur\Desktop\sentiment-app` | Accent dans le chemin OneDrive, mal géré par pip pour les paquets installés en mode éditable | `importlib.metadata` pour lire les versions. Recommandation de l'énoncé : déplacer le dépôt hors de OneDrive (`C:\Users\<vous>\sentiment-app`) |
| `pip install` : `ReadTimeoutError: HTTPSConnectionPool(host='files.pythonhosted.org', port=443): Read timed out.` | Réseau lent | `pip install --default-timeout=120 --retries 10 ...` |

## 8. Répartition du travail

____________________
