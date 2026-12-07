#!/usr/bin/env python
"""Test de réception du TP6 : démarre la pile Compose et vérifie 9 points.

Usage (racine du dépôt, Docker démarré) :
  python scripts/smoke_test.py             # construit, vérifie, puis arrête la pile
  python scripts/smoke_test.py --keep      # laisse la pile démarrée
  python scripts/smoke_test.py --no-build  # réutilise les images existantes

Bibliothèque standard uniquement : le script tourne avant tout pip install.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def lire_env() -> dict[str, str]:
    """Ports définis dans .env (comme le fait Compose), sinon valeurs par défaut."""
    valeurs = {"API_PORT": "8000", "UI_PORT": "8501"}
    fichier = RACINE / ".env"
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8-sig").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                valeurs[cle.strip()] = valeur.strip()
    return valeurs


def compose(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], cwd=RACINE, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def http(methode: str, url: str, corps: dict | None = None) -> tuple[int, str]:
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    requete = urllib.request.Request(url, data=donnees, method=methode,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            return reponse.status, reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read().decode("utf-8", "replace")
    except OSError as erreur:
        return 0, str(erreur)


def attendre(url: str, essais: int = 30) -> tuple[int, str]:
    for _ in range(essais):
        code, texte = http("GET", url)
        if code == 200:
            return code, texte
        time.sleep(1)
    return code, texte


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", action="store_true", help="laisser la pile démarrée")
    parser.add_argument("--no-build", action="store_true", help="ne pas reconstruire les images")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    env = lire_env()
    api = f"http://localhost:{env['API_PORT']}"
    ui = f"http://localhost:{env['UI_PORT']}"
    resultats: list[tuple[str, bool, str]] = []

    def verifier(nom: str, ok: bool, detail: str = "") -> None:
        resultats.append((nom, ok, detail))
        print(f"[{'OK ' if ok else 'ÉCHEC'}] {nom}" + (f" : {detail}" if detail else ""))

    if not (RACINE / ".env").exists():
        print("ATTENTION : .env absent, Compose refusera env_file. Copiez .env.example en .env.")

    debut = time.time()
    commande = ["up", "-d", "--wait", "--wait-timeout", "180"]
    if not args.no_build:
        commande.insert(2, "--build")
    up = compose(*commande, timeout=1200)
    verifier("1. docker compose up --wait (api et ui healthy)", up.returncode == 0,
             f"{time.time() - debut:.0f} s" if up.returncode == 0 else up.stderr.strip()[-300:])

    try:
        code, texte = attendre(f"{api}/health")
        verifier("2. GET /health répond 200", code == 200, f"{code} {texte[:80]}")

        try:
            sante = json.loads(texte)
        except ValueError:
            sante = {}
        verifier("3. Modèle chargé", str(sante.get("status", "")).upper() == "OK"
                 and bool(sante.get("model")), str(sante.get("model", "")))

        code, texte = http("POST", f"{api}/predict",
                           {"text": "Livraison rapide, produit conforme, très satisfait"})
        verifier("4. /predict sur un avis positif", code == 200 and '"POSITIVE"' in texte,
                 texte[:90])

        code, texte = http("POST", f"{api}/predict",
                           {"text": "Produit cassé à l'arrivée et service client injoignable"})
        verifier("5. /predict sur un avis négatif", code == 200 and '"NEGATIVE"' in texte,
                 texte[:90])

        code, _ = http("POST", f"{api}/predict", {"text": "   "})
        verifier("6. Texte vide refusé (422)", code == 422, str(code))

        code, texte = attendre(f"{ui}/_stcore/health")
        verifier("7. Interface Streamlit répond", code == 200, f"{code} {texte[:20]}")

        uid = compose("exec", "-T", "api", "id", "-u", timeout=60)
        verifier("8. API lancée par un utilisateur non root",
                 uid.returncode == 0 and uid.stdout.strip() not in {"", "0"},
                 f"uid={uid.stdout.strip() or uid.stderr.strip()[:80]}")

        env_image = compose("exec", "-T", "api", "sh", "-c",
                            "test ! -e /app/.env && test ! -e /app/.venv && echo absent", timeout=60)
        verifier("9. Ni .env ni .venv dans l'image", env_image.stdout.strip() == "absent",
                 env_image.stdout.strip() or "présent")
    finally:
        if args.keep:
            print("Pile laissée démarrée (--keep) : docker compose down pour l'arrêter.")
        else:
            down = compose("down", timeout=300)
            print("docker compose down :", "OK" if down.returncode == 0 else down.stderr.strip())

    reussies = sum(ok for _, ok, _ in resultats)
    print(f"\nRésultat : {reussies}/9 vérifications réussies")
    return 0 if reussies == 9 else 1


if __name__ == "__main__":
    os.chdir(RACINE)
    raise SystemExit(main())
