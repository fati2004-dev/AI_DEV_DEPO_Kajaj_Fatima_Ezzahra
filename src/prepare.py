#!/usr/bin/env python
"""Étape « prepare » du pipeline DVC : nettoie et découpe le jeu de démonstration.

Usage : python src/prepare.py
Entrée : data/demo_reviews.csv (suivi par DVC)
Sortie : data/prepared/train.csv et data/prepared/test.csv
"""

import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params import lire_params  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
SOURCE = RACINE / "data" / "demo_reviews.csv"
SORTIE = RACINE / "data" / "prepared"
CLASSES = {"positive", "negative"}


def nettoyer(df: pd.DataFrame, dedoublonner: bool = True) -> pd.DataFrame:
    """Garde les colonnes utiles, normalise le texte et l'étiquette, retire les doublons.

    Le jeu de démonstration contient 98 avis en double : les garder (dedoublonner=False,
    comportement du TP2) laisse des avis identiques des deux côtés du découpage.
    """
    df = df[["review", "label"]].dropna().copy()
    df["review"] = df["review"].astype(str).str.strip()
    df["label"] = df["label"].astype(str).str.strip().str.lower()
    df = df[(df["review"] != "") & df["label"].isin(CLASSES)]
    if dedoublonner:
        df = df.drop_duplicates(subset=["review", "label"])
    return df.reset_index(drop=True)


def decouper(df: pd.DataFrame, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Découpage stratifié : les deux classes gardent la même proportion des deux côtés."""
    train, test = train_test_split(df, test_size=test_size, random_state=seed, stratify=df["label"])
    return train, test


def main() -> int:
    if not SOURCE.exists():
        print("data/demo_reviews.csv absent : lancez python src/make_demo.py ou dvc pull")
        return 1
    params = lire_params("prepare")
    train, test = decouper(nettoyer(pd.read_csv(SOURCE), params["dedoublonner"]),
                           params["test_size"], params["seed"])
    SORTIE.mkdir(parents=True, exist_ok=True)
    train.to_csv(SORTIE / "train.csv", index=False)
    test.to_csv(SORTIE / "test.csv", index=False)
    print(f"train : {len(train)} avis, test : {len(test)} avis -> {SORTIE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
