# sentiment-app

Application de classification de sentiment des avis clients, développée pour le cours
*Développement et déploiement d'applications intelligentes*.

## Utiliser l'application

La version Windows est distribuée sous forme d'installateur autonome :
`installateur/Output/sentiment-app-1.0.0-setup.exe`. Elle installe son propre Python et le
modèle, sans nécessiter Python sur le poste client. Après installation, ouvrez un nouveau
terminal :

```powershell
sentiment --version
sentiment predict "Livraison rapide, produit conforme, très satisfait"
```

Le paquet fournit aussi une API FastAPI (`sentiment serve`). L'interface Streamlit est
optionnelle et s'installe avec `pip install ".[ui]"`.

## Développer et tester

Avec Python 3.11 :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python src\train.py
python -m pytest -q
```

Le jeu d'or conserve six cas connus en `xfail`; ils signalent les limites actuelles du modèle.

## Construire la roue

Le modèle doit être placé dans `sentiment_app/models/sentiment.joblib` avant la construction :

```powershell
New-Item -ItemType Directory -Force sentiment_app\models
Copy-Item models\sentiment.joblib sentiment_app\models\sentiment.joblib
python -m build --wheel
```

## Construire l'installateur Windows

Activez l'environnement Python 3.11 ayant servi à produire le modèle, installez Inno Setup 6,
puis lancez depuis la racine :

```powershell
powershell -ExecutionPolicy Bypass -File installateur\build_installateur.ps1 -PythonVersion 3.11.9
```

Voir [installateur/README.md](installateur/README.md) pour les options. L'installateur final
est un artefact de publication; ne l'ajoutez pas au dépôt Git.

## Suivre les expériences : MLflow et DVC (TP5)

Le pipeline `prepare → train` est décrit dans `dvc.yaml`, ses paramètres dans `params.yaml`.
Chaque entraînement est tracé dans MLflow (`mlflow.db`), le meilleur run est promu sous l'alias
`sentiment@champion` s'il atteint `promote.min_f1`.

```powershell
pip install "mlflow==2.17.*" "dvc==3.55.*" "pathspec==0.12.1" "sqlalchemy>=2.0,<2.1"
dvc pull                    # ou : python src/make_demo.py
dvc repro                   # prepare puis train, seulement si nécessaire
python src/promote.py       # code de retour 0 si promu, 1 si refusé
python src/predict.py --registre "Livraison rapide, très satisfait"
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Sur un dépôt placé dans OneDrive (chemins longs), mettez le cache DVC hors du dépôt :
`dvc config --local cache.dir C:\dvc-cache`. Sujet adapté : [TP5-MLFLOW-DVC-ENONCE.md](TP5-MLFLOW-DVC-ENONCE.md),
compte rendu : [docs/RAPPORT_TP5.md](docs/RAPPORT_TP5.md).

## Déployer avec Docker Compose (TP6)

```powershell
Copy-Item .env.example .env          # ports, niveau de log ; jamais versionné
docker compose up -d --build --wait  # api (port 8000) puis ui (port 8501) quand api est healthy
python scripts\smoke_test.py         # test de réception : 9/9
docker compose --profile tracking up -d mlflow   # serveur MLflow facultatif (port 5000)
docker compose down
```

L'image de l'API (`Dockerfile`, deux étapes, utilisateur non root, `HEALTHCHECK`) n'embarque pas le
modèle : `./models` est monté en lecture seule sur `/models` et `MODEL_PATH` indique le fichier.
Documents : [docs/tp6-docker/](docs/tp6-docker/), rapport : [docs/RAPPORT_TP6.md](docs/RAPPORT_TP6.md).
