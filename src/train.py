#!/usr/bin/env python
"""Entraîne et sauvegarde le modèle de sentiment, et trace le run dans MLflow (TP5).

Usage :
  python src/train.py                    # paramètres de params.yaml
  python src/train.py --ngram-max 3      # surcharge ponctuelle (MLproject)
  python src/train.py --allocine         # jeu public Allociné
  python src/train.py --sans-mlflow      # sans traçage (CI minimale)

Entrées : data/prepared/{train,test}.csv (étape prepare de DVC), à défaut
          data/demo_reviews.csv découpé ici avec les mêmes paramètres.
Produit : models/sentiment.joblib et models/metrics.json
"""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import lire_params  # noqa: E402
from prepare import decouper, nettoyer  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "demo_reviews.csv"
PREPARE = RACINE / "data" / "prepared"
URL_ALLOCINE = (
    "https://huggingface.co/datasets/tblard/allocine/resolve/main/"
    "allocine/validation-00000-of-00001.parquet"
)
MODELE = RACINE / "models" / "sentiment.joblib"
METRIQUES = RACINE / "models" / "metrics.json"
SEUIL_F1 = 0.85
GRAINE = 42
EXPERIENCE = "sentiment-app"


def charger(allocine: bool) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Renvoie (train, test, source)."""
    params = lire_params("prepare")
    if allocine:
        df = pd.read_parquet(URL_ALLOCINE)
        df["label"] = df["label"].map({0: "negative", 1: "positive"})
        train, test = decouper(nettoyer(df, params["dedoublonner"]), params["test_size"],
                               params["seed"])
        return train, test, "allocine"

    if (PREPARE / "train.csv").exists() and (PREPARE / "test.csv").exists():
        return pd.read_csv(PREPARE / "train.csv"), pd.read_csv(PREPARE / "test.csv"), "demo"

    if not DEMO.exists():
        raise SystemExit("data/demo_reviews.csv absent : lancez python src/make_demo.py ou dvc pull")
    train, test = decouper(nettoyer(pd.read_csv(DEMO), params["dedoublonner"]),
                           params["test_size"], params["seed"])
    return train, test, "demo"


def construire_pipeline(min_df: int = 2, ngram_max: int = 2, seed: int = GRAINE,
                        C: float = 1.0) -> Pipeline:
    """Regroupe la vectorisation TF-IDF et la classification."""
    if ngram_max < 1:
        raise ValueError(f"ngram_max doit valoir au moins 1 (reçu : {ngram_max})")
    if min_df < 1:
        raise ValueError(f"min_df doit valoir au moins 1 (reçu : {min_df})")
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, ngram_max), min_df=min_df, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", C=C,
                                       random_state=seed)),
        ]
    )


def uri_suivi() -> str:
    """Base MLflow : MLFLOW_TRACKING_URI si définie, sinon mlflow.db à la racine du dépôt."""
    return os.environ.get("MLFLOW_TRACKING_URI") or f"sqlite:///{(RACINE / 'mlflow.db').as_posix()}"


def tracer(params: dict[str, Any], metriques: dict[str, Any], pipeline: Pipeline) -> str:
    """Enregistre paramètres, métriques et modèle dans MLflow ; renvoie l'identifiant du run."""
    import mlflow
    import mlflow.sklearn

    mlflow.set_tracking_uri(uri_suivi())
    if mlflow.get_experiment_by_name(EXPERIENCE) is None:
        mlflow.create_experiment(EXPERIENCE, artifact_location=(RACINE / "mlruns").as_uri())
    mlflow.set_experiment(EXPERIENCE)
    actif = mlflow.active_run()  # « mlflow run » ouvre déjà un run : on le réutilise
    with mlflow.start_run(run_id=actif.info.run_id if actif else None) as run:
        mlflow.log_params(params)
        mlflow.log_metrics({k: metriques[k] for k in ("f1_macro", "accuracy", "recall_negative")})
        mlflow.log_dict(metriques, "metrics.json")
        mlflow.sklearn.log_model(pipeline, artifact_path="model")
        return run.info.run_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--allocine", action="store_true", help="utiliser le jeu public Allociné")
    parser.add_argument("--ngram-max", type=int, help="surcharge train.ngram_max")
    parser.add_argument("--min-df", type=int, help="surcharge train.min_df")
    parser.add_argument("--sans-mlflow", action="store_true", help="ne pas tracer le run")
    args = parser.parse_args(argv)

    params = lire_params("train")
    if args.ngram_max is not None:
        params["ngram_max"] = args.ngram_max
    if args.min_df is not None:
        params["min_df"] = args.min_df

    train, test, source = charger(args.allocine)
    print(f"Source : {source}, {len(train)} avis d'entraînement, {len(test)} de test")

    pipeline = construire_pipeline(params["min_df"], params["ngram_max"], params["seed"],
                                   params["C"])
    pipeline.fit(train["review"], train["label"])
    print(f"Vocabulaire : {len(pipeline.named_steps['tfidf'].vocabulary_)} termes")

    rapport: dict[str, Any] = classification_report(  # type: ignore[assignment]
        test["label"], pipeline.predict(test["review"]), output_dict=True, zero_division=0
    )
    f1 = rapport["macro avg"]["f1-score"]

    MODELE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODELE)
    metriques = {
        "source": source,
        "date": date.today().isoformat(),
        "n_train": len(train),
        "n_test": len(test),
        "ngram_max": params["ngram_max"],
        "min_df": params["min_df"],
        "f1_macro": round(f1, 4),
        "accuracy": round(rapport["accuracy"], 4),
        "recall_negative": round(rapport["negative"]["recall"], 4),
        "seuil_f1": SEUIL_F1,
    }
    METRIQUES.write_text(json.dumps(metriques, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")

    run_id = "désactivé"
    if not args.sans_mlflow:
        try:
            run_id = tracer(params, metriques, pipeline)
        except ModuleNotFoundError as erreur:
            if erreur.name is None or not erreur.name.startswith("mlflow"):
                raise
            run_id = "mlflow non installé"
    print(f"F1 macro (test) : {f1:.4f} | run MLflow : {run_id}")
    print(f"Modèle : {MODELE.relative_to(RACINE)} ; métriques : {METRIQUES.relative_to(RACINE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
