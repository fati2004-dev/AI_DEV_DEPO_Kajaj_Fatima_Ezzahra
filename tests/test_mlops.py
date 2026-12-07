"""Tests du TP5 (MLflow et DVC) : paramètres, découpage, pipeline et fichiers déclaratifs."""

import sys
from pathlib import Path

import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

from params import DEFAUTS, lire_params  # noqa: E402
from prepare import decouper, nettoyer  # noqa: E402
from train import construire_pipeline  # noqa: E402

yaml = pytest.importorskip("yaml")


def test_params_yaml_contient_les_trois_sections():
    contenu = yaml.safe_load((RACINE / "params.yaml").read_text(encoding="utf-8"))
    assert set(DEFAUTS) <= set(contenu)
    assert contenu["train"]["ngram_max"] >= 1
    assert 0 < contenu["promote"]["min_f1"] < 1


def test_lire_params_complete_avec_les_defauts():
    params = lire_params("train")
    assert {"ngram_max", "min_df", "C", "seed"} <= set(params)


def test_nettoyer_retire_doublons_et_classes_inconnues():
    brut = pd.DataFrame({
        "review": ["Très bien", "Très bien", "  ", "Nul", "Bof"],
        "label": ["positive", "positive", "negative", " NEGATIVE ", "neutral"],
    })
    propre = nettoyer(brut)
    assert propre["review"].tolist() == ["Très bien", "Nul"]
    assert propre["label"].tolist() == ["positive", "negative"]


def test_decoupage_stratifie_et_reproductible():
    df = pd.DataFrame({"review": [f"avis {i}" for i in range(40)],
                       "label": ["positive"] * 20 + ["negative"] * 20})
    train1, test1 = decouper(df, 0.25, 42)
    train2, test2 = decouper(df, 0.25, 42)
    assert len(test1) == 10 and (test1["label"] == "negative").sum() == 5
    assert test1.index.tolist() == test2.index.tolist()
    assert set(train1.index).isdisjoint(test1.index)


def test_pipeline_respecte_ngram_max():
    pipeline = construire_pipeline(min_df=1, ngram_max=3, seed=42)
    assert pipeline.named_steps["tfidf"].ngram_range == (1, 3)


@pytest.mark.parametrize("ngram_max", [0, -1])
def test_pipeline_refuse_ngram_max_inferieur_a_1(ngram_max):
    """Exercice de l'étape 9 : avant la validation, ngram_max=0 ne levait aucune erreur."""
    with pytest.raises(ValueError, match="ngram_max"):
        construire_pipeline(2, ngram_max, 42)


def test_pipeline_refuse_min_df_nul():
    with pytest.raises(ValueError, match="min_df"):
        construire_pipeline(0, 2, 42)


def test_dvc_yaml_decrit_prepare_puis_train():
    etapes = yaml.safe_load((RACINE / "dvc.yaml").read_text(encoding="utf-8"))["stages"]
    assert list(etapes) == ["prepare", "train"]
    assert "data/prepared" in etapes["prepare"]["outs"]
    assert "data/prepared" in etapes["train"]["deps"]
    assert etapes["train"]["params"] == ["train"]
    metrique = etapes["train"]["metrics"][0]["models/metrics.json"]
    assert metrique == {"cache": False}


def test_mlproject_declare_le_point_d_entree_train():
    projet = yaml.safe_load((RACINE / "MLproject").read_text(encoding="utf-8"))
    train = projet["entry_points"]["train"]
    assert "ngram_max" in train["parameters"]
    assert "{ngram_max}" in train["command"]


def test_gitignore_reinclut_les_empreintes_dvc():
    contenu = (RACINE / ".gitignore").read_text(encoding="utf-8")
    assert "data/*" in contenu and "!data/*.dvc" in contenu
    assert "!models/metrics.json" in contenu
