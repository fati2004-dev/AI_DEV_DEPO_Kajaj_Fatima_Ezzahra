#!/usr/bin/env python
"""Promeut le meilleur run MLflow vers le registre, alias « champion » (TP5).

Règle : parmi tous les runs terminés de l'expérience sentiment-app, on prend celui
qui a le meilleur f1_macro. S'il atteint promote.min_f1 (params.yaml), on enregistre
son modèle sous le nom promote.model_name et on lui pose l'alias champion.

Usage : python src/promote.py
Code de retour : 0 si promu, 1 si refusé (sous le seuil) ou aucun run.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import lire_params  # noqa: E402
from train import EXPERIENCE, uri_suivi  # noqa: E402

ALIAS = "champion"


def main() -> int:
    import mlflow
    from mlflow.tracking import MlflowClient

    params = lire_params("promote")
    seuil = float(params["min_f1"])
    nom = str(params["model_name"])

    mlflow.set_tracking_uri(uri_suivi())
    client = MlflowClient()
    experience = client.get_experiment_by_name(EXPERIENCE)
    if experience is None:
        print(f"Aucune expérience {EXPERIENCE!r} : lancez d'abord dvc repro ou python src/train.py")
        return 1

    runs = client.search_runs(
        [experience.experiment_id],
        filter_string="attributes.status = 'FINISHED' and metrics.f1_macro > 0",
        order_by=["metrics.f1_macro DESC", "attributes.start_time DESC"],
        max_results=1,
    )
    if not runs:
        print("Aucun run terminé avec une métrique f1_macro")
        return 1

    meilleur = runs[0]
    f1 = meilleur.data.metrics["f1_macro"]
    run_id = meilleur.info.run_id
    if f1 < seuil:
        print(f"Refusé : F1 {f1:.4f} < seuil {seuil} (run {run_id})")
        return 1

    try:
        actuel = client.get_model_version_by_alias(nom, ALIAS)
    except mlflow.exceptions.MlflowException:
        actuel = None
    if actuel is not None and actuel.run_id == run_id:
        print(f"Déjà champion : version {actuel.version} (F1 {f1:.4f}, run {run_id})")
        return 0

    version = mlflow.register_model(f"runs:/{run_id}/model", nom)
    client.set_registered_model_alias(nom, ALIAS, version.version)
    print(f"Promu : version {version.version} (F1 {f1:.4f}, run {run_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
