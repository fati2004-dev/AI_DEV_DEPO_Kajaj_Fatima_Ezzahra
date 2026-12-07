"""Compatibility wrapper; the implementation lives in sentiment_app.predict.

Ligne de commande (TP5) :
  python src/predict.py "avis 1" "avis 2"              # modèle local models/sentiment.joblib
  python src/predict.py --registre "avis 1" "avis 2"   # modèle models:/sentiment@champion
"""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
from sentiment_app import predict as _module  # noqa: E402

ETIQUETTES = {"positive": "positif", "negative": "négatif"}


def _charger_local():
    import joblib

    return joblib.load(RACINE / "models" / "sentiment.joblib")


def _charger_registre():
    import mlflow.sklearn

    sys.path.insert(0, str(RACINE / "src"))
    from train import uri_suivi

    mlflow.set_tracking_uri(uri_suivi())
    return mlflow.sklearn.load_model("models:/sentiment@champion")


def ligne_de_commande(argv: list[str]) -> int:
    """Une ligne « étiquette<TAB>texte » par avis."""
    registre = "--registre" in argv
    textes = [a for a in argv if a != "--registre"]
    if not textes:
        print(__doc__)
        return 2
    modele = _charger_registre() if registre else _charger_local()
    for texte, label in zip(textes, modele.predict(textes), strict=True):
        print(f"{ETIQUETTES.get(label, label)}\t{texte}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(ligne_de_commande(sys.argv[1:]))
sys.modules[__name__] = _module
