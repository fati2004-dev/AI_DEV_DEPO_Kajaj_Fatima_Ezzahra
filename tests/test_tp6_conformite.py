"""Tests de conformité du TP6 (Docker et Compose) : lecture des fichiers, sans lancer Docker.

Le test de bout en bout, qui démarre réellement la pile, est scripts/smoke_test.py.
"""

import re
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]


def lire(nom: str) -> str:
    chemin = RACINE / nom
    assert chemin.exists(), f"{nom} absent"
    return chemin.read_text(encoding="utf-8")


def instructions(nom: str) -> list[str]:
    """Instructions du Dockerfile, lignes de continuation recollées, sans commentaires."""
    texte = re.sub(r"\\\r?\n", " ", lire(nom))
    return [ligne.strip() for ligne in texte.splitlines()
            if ligne.strip() and not ligne.strip().startswith("#")]


def etape_finale(nom: str) -> list[str]:
    lignes = instructions(nom)
    debut = max(i for i, ligne in enumerate(lignes) if ligne.upper().startswith("FROM "))
    return lignes[debut:]


# --- T2 : configuration ---------------------------------------------------------------------

def test_chemin_modele_lu_dans_l_environnement():
    source = lire("api/model.py")
    assert 'os.getenv("MODEL_PATH"' in source
    assert "Modèle chargé depuis" in source


def test_model_path_change_le_modele_charge(monkeypatch, tmp_path):
    from sentiment_app import predict

    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "ailleurs.joblib"))
    assert predict.chemin_modele() == tmp_path / "ailleurs.joblib"


def test_gitignore_ignore_env():
    resultat = subprocess.run(["git", "check-ignore", "-q", "--no-index", ".env"], cwd=RACINE)
    assert resultat.returncode == 0, ".env doit être ignoré par Git"


def test_env_example_complet():
    contenu = lire(".env.example")
    for cle in ["API_PORT=", "UI_PORT=", "UVICORN_LOG_LEVEL=", "MLFLOW_PORT="]:
        assert cle in contenu


# --- T3 : .dockerignore ---------------------------------------------------------------------

@pytest.mark.parametrize("motif", [".env", ".venv", ".git", "models/"])
def test_dockerignore_exclut(motif):
    lignes = {ligne.strip() for ligne in lire(".dockerignore").splitlines()}
    assert motif in lignes, f".dockerignore doit exclure {motif}"


# --- T5 : Dockerfile v2 et suivantes --------------------------------------------------------

def test_cache_dependances_avant_code():
    lignes = etape_finale("etapes/Dockerfile.v2")
    copie_req = next(i for i, ligne in enumerate(lignes) if re.match(r"COPY requirements", ligne))
    pip = next(i for i, ligne in enumerate(lignes) if "pip install" in ligne)
    copie_code = next(i for i, ligne in enumerate(lignes) if ligne.startswith("COPY api"))
    assert copie_req < pip < copie_code


@pytest.mark.parametrize("fichier", ["etapes/Dockerfile.v2", "Dockerfile"])
def test_pip_sans_cache(fichier):
    assert "PIP_NO_CACHE_DIR=1" in lire(fichier)


@pytest.mark.parametrize("fichier", ["etapes/Dockerfile.v2", "Dockerfile", "ui/Dockerfile"])
def test_utilisateur_non_root(fichier):
    utilisateurs = [ligne.split()[1] for ligne in etape_finale(fichier)
                    if ligne.upper().startswith("USER ")]
    assert utilisateurs and utilisateurs[-1] not in {"root", "0"}


@pytest.mark.parametrize("fichier", ["etapes/Dockerfile.v2", "Dockerfile"])
def test_healthcheck_present(fichier):
    assert any(ligne.startswith("HEALTHCHECK") and "/health" in ligne
               for ligne in etape_finale(fichier))


def test_commande_forme_exec():
    cmd = [ligne for ligne in etape_finale("Dockerfile") if ligne.startswith("CMD")][-1]
    assert cmd.startswith('CMD ["uvicorn"') and '"0.0.0.0"' in cmd


def test_image_de_base_epinglee():
    for ligne in instructions("Dockerfile"):
        if ligne.upper().startswith("FROM "):
            assert ":" in ligne.split()[1] and ":latest" not in ligne


# --- T7 : deux étapes -----------------------------------------------------------------------

def test_construction_en_deux_etapes():
    source = lire("Dockerfile")
    assert len(re.findall(r"^FROM ", source, flags=re.M)) == 2
    assert "AS builder" in source and "COPY --from=builder" in source


def test_versions_intermediaires_conservees():
    assert "COPY . ." in lire("etapes/Dockerfile.v1")
    assert "USER appuser" in lire("etapes/Dockerfile.v2")


# --- T8 à T11 : Compose ---------------------------------------------------------------------

def test_compose_service_api():
    compose = lire("docker-compose.yml")
    for attendu in ["env_file: .env", "MODEL_PATH: /models/sentiment.joblib",
                    "${API_PORT:-8000}:8000", "./models:/models:ro", "restart: unless-stopped"]:
        assert attendu in compose, attendu


def test_compose_ui_attend_api_healthy():
    compose = lire("docker-compose.yml")
    assert "API_URL: http://api:8000" in compose
    assert re.search(r"depends_on:\s*\n\s*api:\s*\n\s*condition: service_healthy", compose)


def test_compose_mlflow_dans_un_profil():
    compose = lire("docker-compose.yml")
    assert 'profiles: ["tracking"]' in compose
    assert "mlflow-data:/mlflow" in compose


def test_secret_absent_des_dockerfiles():
    for fichier in ["etapes/Dockerfile.v1", "etapes/Dockerfile.v2", "Dockerfile", "ui/Dockerfile"]:
        assert "API_KEY" not in lire(fichier), f"secret écrit dans {fichier}"


def test_smoke_test_present():
    assert "9 vérifications" in lire("scripts/smoke_test.py") or "/9" in lire("scripts/smoke_test.py")
