"""Chemins et utilitaires partagés par les scripts d'audit d'AstroSort AI.

Le projet audité est copié dans ASTRO_ROOT (hors OneDrive : 10 000 images).
Les scripts d'origine sont importés tels quels ; seuls les dossiers de sortie
sont redirigés pour ne pas écraser les modèles livrés par le groupe.
"""
import importlib.util
import os
from pathlib import Path

ASTRO_ROOT = Path(os.environ.get("ASTRO_ROOT", r"C:\Users\gaspa\astro_audit\Projet"))
ASTRO_LARGE = ASTRO_ROOT / "models" / "large"
ASTRO_SCRIPTS = ASTRO_LARGE / "scripts"
ORIGINAL_MODELS = ASTRO_LARGE / "models"
DATA_DIR = ASTRO_LARGE / "data" / "raw"
SPLIT_FILE = ASTRO_LARGE / "data" / "splits.csv"

AUDIT_DIR = Path(__file__).resolve().parents[1]
OUT = AUDIT_DIR / "results"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "codecarbon").mkdir(exist_ok=True)
(OUT / "figures").mkdir(exist_ok=True)

# Lourd (modèles réentraînés) : hors OneDrive, à côté du projet audité.
RETRAINED_MODELS = ASTRO_ROOT.parent / "retrained_models"
RETRAINED_MODELS.mkdir(parents=True, exist_ok=True)

MODEL_SIZES = {
    "model_128_large": 128,
    "model_128": 128,
    "model_64": 64,
    "model_32": 32,
}

CLIENTS_PER_YEAR = 10_000_000


def load_astro_module(name):
    """Importe un script d'AstroSort (download_dataset, train_models...)."""
    path = ASTRO_SCRIPTS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"astro_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
