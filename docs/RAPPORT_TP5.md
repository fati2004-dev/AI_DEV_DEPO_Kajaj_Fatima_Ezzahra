# Compte rendu TP5 : MLflow et DVC

Projet `sentiment-app` · Windows 11, PowerShell · Python 3.11.9 (`.venv311`) · MLflow 2.17.2 · DVC 3.55.2

Nom : ____________________ Prénom : ____________________ Groupe : ________ Date : 07/12/2026

Dépôt GitHub : ____________________

> Toutes les sorties ci-dessous sont celles de ce poste (07/12/2026). Les F1 diffèrent de ceux du sujet :
> ce dépôt garde le découpage du TP2 (232 / 58 avis) et ses propres réglages (voir
> [TP5-MLFLOW-DVC-ENONCE.md](../TP5-MLFLOW-DVC-ENONCE.md), « Adaptations »).

---

## Partie I : sorties du TP

### Étape 1 : environnement

```
> python -c "import numpy, pandas, sklearn, mlflow, dvc, pyarrow; print('ok')"
ok
> $env:MLFLOW_TRACKING_URI
sqlite:///mlflow.db
```

### Étape 2 : Git et DVC

```
> dvc init --subdir
> git status --short .dvc .dvcignore
A  .dvc/.gitignore
A  .dvc/config
A  .dvcignore
```

`--subdir` : le dépôt Git est le dossier parent, le projet DVC vit dans `sentiment-app/`.

### Étape 3 : données suivies par DVC

```
> python src/make_demo.py
290 avis écrits dans data\demo_reviews.csv
  145 positifs, 145 négatifs
  dont 100 avis mitigés et 30 neutres, volontairement difficiles
> git check-ignore --no-index -v data/demo_reviews.csv
sentiment-app/.gitignore:17:data/*	data/demo_reviews.csv
> dvc add data/demo_reviews.csv          # -> data/demo_reviews.csv.dvc (md5 02c2fbc7…, 24 721 octets)
> dvc remote add -d monstockage C:\dvc-remote
Setting 'monstockage' as a default remote.
> dvc push
4 files pushed
> dvc status -c
Cache and remote 'monstockage' are in sync.
```

### Étape 4 : pipeline

```
> dvc repro
Running stage 'prepare':
> python src/prepare.py
train : 232 avis, test : 58 avis -> ...\data\prepared
Running stage 'train':
> python src/train.py
Source : demo, 232 avis d'entraînement, 58 de test
Vocabulaire : 316 termes
F1 macro (test) : 0.8790 | run MLflow : 256b8cfe6c004f29beb1cbc8ce0a6a8a

> dvc dag
+---------+
| prepare |
+---------+
      *
      *
      *
 +-------+
 | train |
 +-------+

> dvc metrics show
Path                 accuracy    f1_macro    min_df    n_test    n_train    ngram_max    recall_negative
models\metrics.json  0.8793      0.879       2         58        232        2            0.931
```

### Étape 5 : trois essais sur `ngram_max`

`dvc exp run --set-param train.ngram_max=1` a échoué sur ce poste (voir « Difficultés »). Les deux essais
ont été faits avec la même commande que l'étape `train`, paramètre surchargé, ce qui crée le même run MLflow :

```
> python src/train.py --ngram-max 1
Vocabulaire : 112 termes
F1 macro (test) : 0.8098 | run MLflow : eaad1e9e056548379ec8ef6ccca0eec6
> mlflow run . -e train -P ngram_max=3 --experiment-name sentiment-app --env-manager local
Vocabulaire : 577 termes
F1 macro (test) : 0.8790 | run MLflow : fed91b8fa1bd40dab3aedeff7cce4c32
> dvc repro                                  # retour à la référence
Stage 'train' is cached - skipping run, checking out outputs
```

### Étape 6 : promotion, puis refus

```
> python src/promote.py
Successfully registered model 'sentiment'.
Created version '1' of model 'sentiment'.
Promu : version 1 (F1 0.8790, run 256b8cfe6c004f29beb1cbc8ce0a6a8a)
code de retour : 0

# params.yaml : promote.min_f1 = 0.90 (0.85 ne suffit pas : le meilleur run fait 0.879)
> python src/promote.py
Refusé : F1 0.8790 < seuil 0.9 (run 256b8cfe6c004f29beb1cbc8ce0a6a8a)
code de retour : 1
```

### Étape 7 : prédire

```
> python src/predict.py "Le film est excellent, je recommande." "Le service est décevant." "Pas mal mais livraison lente" "Rien à redire"
positif	Le film est excellent, je recommande.
positif	Le service est décevant.
positif	Pas mal mais livraison lente
positif	Rien à redire
> python src/predict.py --registre (mêmes phrases)
positif	Le film est excellent, je recommande.
positif	Le service est décevant.
positif	Pas mal mais livraison lente
positif	Rien à redire
```

### Étape 8 : rejouer le pipeline (`train.min_df` 2 → 3)

```
> dvc repro
Stage 'prepare' didn't change, skipping
Running stage 'train':
Vocabulaire : 263 termes
F1 macro (test) : 0.8437 | run MLflow : 13812ebfd1994c02a6fd262dce3b0c4b
> dvc repro
Stage 'prepare' didn't change, skipping
Stage 'train' didn't change, skipping
Data and pipelines are up to date.
> (params.yaml restauré) dvc repro
Stage 'train' is cached - skipping run, checking out outputs
```

### Étape 9 : tests

```
> python -m pytest -q
160 passed, 6 xfailed
```

Les 6 `xfailed` sont les limites connues du jeu d'or (TP4). `tests/test_mlops.py` ajoute 11 tests du TP5.

### Étape 10 : MLflow Projects

Voir l'étape 5 : `mlflow run . -e train -P ngram_max=3 ...` → `F1 macro (test) : 0.8790`, run `fed91b8f…`,
« Run succeeded ».

### Étape 11 : interface MLflow

`mlflow ui --backend-store-uri sqlite:///mlflow.db`, puis `http://127.0.0.1:5000`. Runs de l'expérience
`sentiment-app` (extrait de `mlflow.search_runs`) :

| Run | `ngram_max` | `min_df` | F1 macro | Source |
| --- | --- | --- | --- | --- |
| `87e13410…` | 2 | 2 | 0.8790 | `src/train.py` (premier `dvc repro`) |
| `256b8cfe…` | 2 | 2 | 0.8790 | `src/train.py` (`dvc repro` de référence) **← champion, version 1** |
| `13812ebf…` | 2 | 3 | 0.8437 | `src/train.py` (étape 8) |
| `fed91b8f…` | 3 | 2 | 0.8790 | projet MLflow (`file://…#\sentiment-app`) |
| `eaad1e9e…` | 1 | 2 | 0.8098 | `src/train.py --ngram-max 1` |

---

## Partie II : compte rendu

### 1. Les trois essais

| `ngram_max` | F1 macro | Identifiant du run |
| --- | --- | --- |
| 1 | 0.8098 | `eaad1e9e056548379ec8ef6ccca0eec6` |
| 2 (référence) | 0.8790 | `256b8cfe6c004f29beb1cbc8ce0a6a8a` |
| 3 | 0.8790 | `fed91b8fa1bd40dab3aedeff7cce4c32` |

**Question 1. Quel run est promu ?** `promote.py` cherche, parmi **tous** les runs terminés de
l'expérience, celui qui a le plus grand `f1_macro` (tri `metrics.f1_macro DESC`, puis le plus récent en
cas d'égalité), et le compare au seuil `promote.min_f1`. Au moment de la promotion, le meilleur run était
la référence `ngram_max = 2` (0.879, run `256b8cfe`) : c'est elle qui est devenue la version 1. Sur ce
dépôt, contrairement au sujet, `ngram_max = 1` ne gagne pas (0.8098). La règle ne favorise pas la
référence : elle prend le meilleur score, d'où qu'il vienne. Conséquence observée : le run `ngram_max = 3`
fait aussi 0.879 et il est plus récent ; relancer `promote.py` aujourd'hui le promouvrait en version 2.
Une égalité devrait être tranchée par une règle explicite (modèle le plus simple, par exemple).

**Question 2. Pourquoi `ngram_max = 3` ne progresse-t-il pas ?** Le vocabulaire passe de 112 termes
(mots seuls) à 316 (bigrammes) puis 577 (trigrammes), pour seulement 232 avis d'entraînement. Chaque
trigramme n'apparaît que dans très peu d'avis : il y a presque autant de colonnes que d'exemples, et la
plupart de ces colonnes ne disent rien de nouveau par rapport aux bigrammes. Le modèle a plus de
paramètres à estimer sans plus d'information : le F1 stagne (0.879) au lieu de monter. Avec un jeu plus
petit ou plus varié, il baisserait par surapprentissage (c'est le 0.7693 du sujet).

**Question 3. Pourquoi un vocabulaire plus long ne gagne-t-il pas toujours ?** Les n-grammes longs
captent des tournures (« pas du tout », « je ne recommande pas ») mais ils sont rares : il faut beaucoup
d'avis pour que leur poids soit fiable. Sinon ils ajoutent du bruit, diluent les termes utiles et
favorisent le surapprentissage. Le gain dépend donc du rapport entre la taille du vocabulaire et le
nombre d'exemples ; `min_df` sert justement à écarter les termes trop rares (`min_df = 3` : 263 termes,
F1 0.8437, trop de termes utiles perdus).

### 2. Sortie de la promotion et du refus

Voir l'étape 6 ci-dessus : promotion avec code de retour 0, refus avec code de retour 1. Le code de retour
est la seule information qu'un script reçoit sans lire le texte : 0 signifie « promu », 1 « refusé ».

**Question 4. À quoi sert le code 1 ?** Dans une chaîne d'intégration (GitHub Actions, script de
déploiement), une commande qui renvoie 1 arrête la suite : un modèle sous le seuil n'est ni enregistré ni
déployé, sans intervention humaine. Il sert à l'automate (la CI) et à l'équipe, prévenue par l'échec du
job.

### 3. Le registre et les prédictions

**Question 5. Alias déplacé vers une version 2.** `predict.py --registre` charge
`models:/sentiment@champion` : il servira automatiquement la version 2 au prochain lancement. Le code
client ne change pas ; c'est tout l'intérêt de l'alias.

**Question 6. Fichier local et registre.** Sur ce poste, les deux chemins donnent les mêmes étiquettes,
y compris sur « Pas mal mais livraison lente » et « Rien à redire » : le champion (version 1) est le run
de référence, entraîné avec `ngram_max = 2` comme `models/sentiment.joblib`. Les deux modèles sont donc
identiques. Ils divergeraient dès que le champion serait un autre run (le run `ngram_max = 1`, par
exemple, n'a que 112 termes et ne voit pas les bigrammes). Point instructif : « Le service est décevant »
est classé **positif** par les deux chemins. Le mot « décevant » n'apparaît pas dans le jeu de
démonstration ; seuls « le » et « service » sont dans le vocabulaire, et « service » apparaît un peu plus
souvent dans des avis positifs (23 contre 18, « Service impeccable… »). Le modèle ne connaît que le vocabulaire de son jeu d'entraînement.

**Question 7. `python src/train.py` contre `dvc exp run`.** Un run créé par `train.py` porte un nom
aléatoire MLflow (`loud-calf-889`), les paramètres de `params.yaml` et la source `src/train.py`. Un run
créé par `dvc exp run` passe par la même commande (`dvc.yaml`) : mêmes paramètres et même source dans
MLflow, mais DVC garde en plus une référence Git (`refs/exps/...`) avec le `params.yaml` modifié et un nom
d'expérience DVC (`b37f9f7 [...]`), consultable avec `dvc exp show`. Le run du projet MLflow
(`mlflow run`) a, lui, une source `file://…#\sentiment-app` et le point d'entrée `train`.

### 4. Tests et pipeline

**Question 8.** `160 passed, 6 xfailed`. Les tests vérifient : l'environnement et le `.gitignore`, les
fiches de cadrage, le modèle et ses métriques (F1 ≥ 0.85), l'API (contrats, erreurs 422/503/500),
l'interface Streamlit, le paquet installable, et pour le TP5 : `params.yaml`, le nettoyage, le découpage
stratifié et reproductible, `construire_pipeline`, la structure de `dvc.yaml` et de `MLproject`.

**Question 9. `min_df` passe à 3.** Seule l'étape `train` est relancée : `min_df` est déclaré dans
`params: [train]`, et DVC compare chaque étape à `dvc.lock`. L'étape `prepare` dépend de
`src/prepare.py`, de `data/demo_reviews.csv` et de la section `prepare` de `params.yaml`, qui n'ont pas
changé : « Stage 'prepare' didn't change, skipping ». Au retour à `min_df = 2`, DVC retrouve le résultat
dans son cache (« is cached - skipping run, checking out outputs ») sans réentraîner.

**Question bonus. `dvc.yaml` contre `MLproject`.** `dvc.yaml` décrit un **graphe** d'étapes avec leurs
entrées, leurs sorties et leurs paramètres : DVC sait ce qui est à jour et ne relance que le nécessaire.
`MLproject` décrit des **points d'entrée** et leur environnement : `mlflow run` lance une commande et trace
le run, mais ne connaît ni les dépendances entre étapes ni les fichiers produits. Il relancerait tout, sans
savoir si `data/prepared` est périmé : il ne peut donc pas reproduire le pipeline complet.

**Exercice pytest.** Avant la modification, `construire_pipeline(2, 0, 42)` construisait un
`TfidfVectorizer(ngram_range=(1, 0))` sans erreur : l'échec n'arrivait qu'au `fit`, loin de la cause.
`construire_pipeline` lève maintenant `ValueError("ngram_max doit valoir au moins 1")` (et de même pour
`min_df < 1`). Tests ajoutés dans `tests/test_mlops.py` : `test_pipeline_refuse_ngram_max_inferieur_a_1`
(paramétré sur 0 et −1) et `test_pipeline_refuse_min_df_nul` → 3 passed.

### 5. Justification et ouverture

**Question 10. Le seuil 0.80.** Il se situe sous le F1 de référence (0.879) mais au-dessus de ce qu'on
obtient avec un réglage dégradé (`ngram_max = 1` : 0.81, juste au-dessus ; un modèle naïf ferait 0.5).
Il garantit qu'aucun modèle nettement moins bon ne remplace le champion. Sans seuil, le « meilleur » run
serait promu même s'il était mauvais (par exemple si tous les runs d'une journée échouaient à 0.6), et
l'application servirait ce modèle sans que personne ne le remarque.

**Question 11. Une API qui sert `models:/sentiment@champion`.** Au démarrage, l'API charge le modèle par
son alias (`mlflow.sklearn.load_model("models:/sentiment@champion")`). Git versionne le code, `dvc.yaml`,
`dvc.lock` et `params.yaml` ; DVC versionne les données et les sorties volumineuses et permet de rejouer
exactement l'entraînement (`dvc pull`, `dvc repro`) ; MLflow garde l'historique des runs et le registre,
et l'alias permet de changer de modèle servi (ou de revenir en arrière) sans toucher à l'API. Au TP6,
le modèle est fourni au conteneur par un volume et la variable `MODEL_PATH`.

### 6. Contrôle avant rendu

- [ ] Commits par étape (initialisation, données, pipeline, expériences, tests) : **à faire par le binôme**.
- [x] `dvc.yaml`, `dvc.lock`, `params.yaml`, `data/demo_reviews.csv.dvc` et `.gitignore` (avec
      `!models/metrics.json` et `!data/*.dvc`) sont prêts à être versionnés.
- [ ] `dvc exp show --only-changed` : les expériences n'ont pas pu être lancées par `dvc exp run` (voir
      ci-dessous) ; à relancer une fois le dépôt commité.
- [x] Ce document est complété.

### Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
| --- | --- | --- |
| `dvc init` : `cannot import name '_DIR_MARK' from 'pathspec.patterns.gitwildmatch'` | pip a installé `pathspec` 1.1.1, incompatible avec DVC 3.55 | `pip install "pathspec==0.12.1"` |
| `dvc repro` : `[Errno 2] No such file or directory: '...\.dvc\cache\runs\63\6333…\23ff….tmp'` | Chemin de plus de 260 caractères (dossier OneDrive au nom long) | Cache hors du dépôt : `dvc config --local cache.dir C:\dvc-cache` |
| `train.py` : `cannot import name 'FallbackAsyncAdaptedQueuePool' from 'sqlalchemy.pool'` | SQLAlchemy 2.1 trop récent pour MLflow 2.17 | `pip install "sqlalchemy>=2.0,<2.1"` |
| Run MLflow absent alors que `train.py` réussit | Dans Git Bash, `source .venv311/Scripts/activate` donne un `PATH` incorrect : `dvc` lançait un autre Python | Lancer les commandes depuis PowerShell (`.venv311\Scripts\Activate.ps1`) |
| `dvc exp run` : `could not rmdir '.../sentiment-app/': The process cannot access the file because it is being used by another process`, puis `Stash apply resulted in merge conflicts` | Le dépôt n'était pas commité (fichiers indexés par `dvc init`), et OneDrive verrouille le dossier | DVC a laissé un `git stash` et vidé `.dvc/config` : contenu restauré depuis le stash. À refaire après commit, idéalement hors OneDrive |
| Le jeu de démonstration n'a que 192 avis distincts sur 290 | `make_demo.py` tire des avis avec remise | Constat : des avis identiques sont des deux côtés du découpage, ce qui gonfle le F1. Avec `prepare.dedoublonner: true` : F1 0.7947 (`ngram_max = 2`) au lieu de 0.879. Laissé à `false` pour rester comparable au TP2 |

Répartition du travail du binôme : ____________________
