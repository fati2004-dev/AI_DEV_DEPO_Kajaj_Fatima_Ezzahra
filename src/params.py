"""Lecture de params.yaml, partagée par prepare.py, train.py et promote.py (TP5)."""

from pathlib import Path
from typing import Any

RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "params.yaml"

DEFAUTS: dict[str, dict[str, Any]] = {
    "prepare": {"test_size": 0.2, "seed": 42, "dedoublonner": False},
    "train": {"ngram_max": 2, "min_df": 2, "C": 1.0, "seed": 42},
    "promote": {"min_f1": 0.80, "model_name": "sentiment"},
}


def lire_params(section: str) -> dict[str, Any]:
    """Renvoie une section de params.yaml, complétée par les valeurs par défaut.

    PyYAML est installé avec DVC et MLflow. Sans lui (CI minimale), on garde les défauts.
    """
    valeurs = dict(DEFAUTS[section])
    if FICHIER.exists():
        try:
            import yaml
        except ImportError:
            return valeurs
        contenu = yaml.safe_load(FICHIER.read_text(encoding="utf-8")) or {}
        valeurs.update(contenu.get(section) or {})
    return valeurs
