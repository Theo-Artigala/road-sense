"""Fonctions communes : configuration, graine, device, noms de classes."""

import json
import os
import random
from pathlib import Path

import numpy as np
import torch
import yaml

# Racine du projet (le dossier qui contient config.yaml)
ROOT = Path(__file__).resolve().parent.parent


def load_config(path=ROOT / "config.yaml"):
    """Lit le fichier config.yaml et renvoie un dictionnaire."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def set_seed(seed):
    """Fixe toutes les graines aléatoires pour pouvoir reproduire l'entraînement."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def get_device():
    """Utilise le GPU NVIDIA (CUDA) s'il existe, sinon le CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_class_names():
    """Renvoie la liste des 43 noms de panneaux en français (index = numéro de classe)."""
    with open(ROOT / "src" / "classes_fr.json", encoding="utf-8") as f:
        names = json.load(f)
    return [names[str(i)] for i in range(len(names))]


def project_path(relative):
    """Transforme un chemin relatif du config.yaml en chemin absolu dans le projet."""
    return ROOT / relative
