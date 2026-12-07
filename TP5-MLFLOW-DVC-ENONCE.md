# TP5 : MLflow et DVC

Module « Développement et déploiement d'applications intelligentes » · Projet fil rouge `sentiment-app` (Windows, PowerShell)

> Version Markdown du sujet `TP5_sujet_et_compte_rendu.tex`, **adaptée à ce dépôt**. Le compte rendu
> (parties II et III du sujet) est rédigé dans [docs/RAPPORT_TP5.md](docs/RAPPORT_TP5.md).

## Adaptations par rapport au sujet

| Sujet | Ce dépôt | Raison |
| --- | --- | --- |
| Python 3.13 | Python 3.11 (`.venv311`) | Le dépôt et la CI sont en 3.11 depuis le TP1 ; scikit-learn est figé en 1.5.2. |
| Découpage 217 / 73 avis | 232 / 58 avis (`test_size: 0.2`) | Même découpage qu'au TP2 : `tests/test_model.py` exige un F1 ≥ 0,85, que le découpage 0,25 ne garantit pas. |
| F1 attendus 0,8368 / 0,8445 / 0,7693 | 0,879 / 0,8098 / 0,879 (voir le rapport) | Les F1 du sujet viennent du corrigé de l'enseignant ; ce dépôt a son propre jeu et ses propres réglages. |
| Seuil de refus testé : 0,85 | 0,90 | Le meilleur run (0,879) dépasse 0,85 : il faut un seuil plus haut pour provoquer le refus. |
| Dépôt Git à la racine du projet | Dépôt Git dans le dossier parent | Le projet vit dans `sentiment-app/` du dépôt : `dvc init --subdir`. |

## Fichiers ajoutés

| Fichier | Rôle |
| --- | --- |
| `params.yaml` | Paramètres des étapes `prepare`, `train` et `promote` |
| `src/params.py` | Lecture de `params.yaml` (valeurs par défaut si PyYAML est absent) |
| `src/prepare.py` | Étape `prepare` : nettoyage et découpage stratifié, vers `data/prepared/` |
| `src/train.py` | Étape `train` : entraîne, écrit `models/sentiment.joblib` et `models/metrics.json`, trace le run dans MLflow |
| `src/promote.py` | Promeut le meilleur run vers le registre (`sentiment@champion`) si F1 ≥ `promote.min_f1`, code de retour 1 sinon |
| `src/predict.py` | `--registre` charge `models:/sentiment@champion` au lieu du fichier local |
| `dvc.yaml`, `dvc.lock` | Pipeline `prepare → train`, empreintes figées |
| `data/demo_reviews.csv.dvc` | Empreinte DVC du jeu de données (le CSV n'est pas dans Git) |
| `MLproject`, `python_env.yaml` | Projet MLflow : points d'entrée `prepare`, `train`, `promote` |
| `tests/test_mlops.py` | Tests du TP5, dont l'exercice `ngram_max < 1` |

## Étapes (commandes adaptées)

Toujours depuis `sentiment-app\` (le dossier qui contient `src`, `data`, `tests`, `dvc.yaml`).

### 1. Environnement

```powershell
.venv311\Scripts\Activate.ps1
pip install "mlflow==2.17.*" "dvc==3.55.*"
python -c "import numpy, pandas, sklearn, mlflow, dvc, pyarrow; print('ok')"
$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"
```

Sans `MLFLOW_TRACKING_URI`, `src/train.py` utilise quand même `mlflow.db` à la racine du projet.

### 2. Git et DVC

```powershell
dvc init --subdir
git add .dvc .dvcignore
git commit -m "Initialisation de DVC"
git ls-files .dvc
```

### 3. Données suivies par DVC

```powershell
python src/make_demo.py
git check-ignore --no-index data/demo_reviews.csv
dvc add data/demo_reviews.csv
git add data/demo_reviews.csv.dvc data/.gitignore .gitignore
git commit -m "Données versionnées avec DVC"
New-Item -ItemType Directory -Force -Path C:\dvc-remote | Out-Null
dvc remote add -d monstockage C:\dvc-remote
dvc push
dvc status -c
```

### 4. Pipeline

```powershell
dvc repro
dvc dag
dvc metrics show
git add dvc.yaml dvc.lock params.yaml models/metrics.json
git commit -m "Pipeline DVC"
```

### 5. Expériences

```powershell
dvc exp run --set-param train.ngram_max=1
dvc exp run --set-param train.ngram_max=3
dvc exp show --only-changed
git checkout params.yaml
dvc repro
```

### 6. Promotion et refus

```powershell
python src/promote.py
echo "code de retour : $LASTEXITCODE"
# params.yaml : promote.min_f1 = 0.90
python src/promote.py
echo "code de retour : $LASTEXITCODE"
git checkout params.yaml
```

### 7. Prédire

```powershell
python src/predict.py "Le film est excellent, je recommande." "Le service est décevant."
python src/predict.py --registre "Le film est excellent, je recommande." "Le service est décevant."
```

### 8. Rejouer le pipeline

`train.min_df` de 2 à 3 dans `params.yaml`, puis `dvc repro` (seul `train` repart), `dvc repro`
(« Data and pipelines are up to date »), `git checkout params.yaml`, `dvc repro`.

### 9. Tester

```powershell
python -m pytest -q
```

### 10. MLflow Projects (bonus)

```powershell
mlflow run . -e train -P ngram_max=3 --experiment-name sentiment-app --env-manager local
```

### 11. Interface MLflow

```powershell
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Ouvrir `http://127.0.0.1:5000`, expérience `sentiment-app`, trier sur `f1_macro`, onglet *Models* : `sentiment`, alias `champion`.
