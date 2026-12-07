"""Raccord entre l'API et le modèle entraîné au TP2.

TP6 : le chemin du modèle vient de l'environnement (MODEL_PATH), pour que la même image
Docker serve un modèle monté en volume (/models/sentiment.joblib) sans être reconstruite.
"""

import logging
import os
from pathlib import Path
from typing import TypedDict

from api.schemas import SentimentLabel
from sentiment_app import predict as _predict_module
from sentiment_app.predict import ModelSentiment, PredictionResult, charger_modele
from sentiment_app.predict import predict as _predict

logger = logging.getLogger("uvicorn.error")

# Valeur affichée et journalisée ; la lecture effective se fait dans sentiment_app.predict,
# qui consulte la même variable d'environnement.
MODEL_PATH = Path(os.getenv("MODEL_PATH", str(_predict_module.chemin_modele())))

SEUIL_ABSTENTION = 0.60
ETIQUETTES: dict[ModelSentiment, SentimentLabel] = {
    "positive": "POSITIVE",
    "negative": "NEGATIVE",
}


class ApiPrediction(TypedDict):
    label: SentimentLabel
    score: float
    text: str


class SentimentClassifier:
    """Enveloppe du modèle TP2 avec seuil d'abstention."""

    model_name: str = "tfidf-logreg (TP2, models/sentiment.joblib)"

    def __init__(self) -> None:
        model = charger_modele()
        classes = set(model.classes_)
        if classes != set(ETIQUETTES):
            raise RuntimeError(f"Classes de sentiment inattendues : {sorted(classes)!r}")

    def predict(self, text: str) -> ApiPrediction:
        """Renvoie le sentiment, ou INDETERMINE si le score est sous le seuil."""
        resultat: PredictionResult = _predict(text)
        label = ETIQUETTES.get(resultat["label"])
        if label is None:
            raise ValueError("Étiquette inconnue renvoyée par le modèle")
        if resultat["score"] < SEUIL_ABSTENTION:
            label = "INDETERMINE"
        return {"label": label, "score": resultat["score"], "text": text[:100]}


def load_model() -> SentimentClassifier:
    """Construit le classifier utilisé par l'API ; échoue vite si le modèle est absent."""
    classifier = SentimentClassifier()
    logger.info("Modèle chargé depuis %s", _predict_module.MODELE)
    return classifier
