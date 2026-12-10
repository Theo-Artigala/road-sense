"""Rejoue l'entraînement d'AstroSort sous CodeCarbon, avec leur code d'origine.

Hyperparamètres, graine (67), découpage 70/15/15, architectures et tracker
CodeCarbon : tout vient de train_models.py. Seuls les dossiers de sortie
changent (les modèles livrés par le groupe restent intacts).

Usage : python 02_replay_training.py [model_32 model_64 ...]
"""
import sys

import pandas as pd

from common import OUT, RETRAINED_MODELS, load_astro_module

train = load_astro_module("train_models")

REPLAY = OUT / "replay"
REPLAY.mkdir(exist_ok=True)
train.MODEL_DIR = RETRAINED_MODELS
train.RESULT_DIR = REPLAY
train.CODECARBON_DIR = OUT / "codecarbon"


def main():
    names = sys.argv[1:] or list(train.MODELS)
    splits = train.create_splits()
    print(splits.groupby(["split", "class"]).size())

    results_file = REPLAY / "training_results.csv"
    previous = pd.read_csv(results_file) if results_file.exists() else pd.DataFrame()

    for name in names:
        metrics = train.train_one_model(name, train.MODELS[name], splits)
        row = pd.DataFrame([metrics])
        if not previous.empty:
            previous = previous[previous["model"] != name]
        previous = pd.concat([previous, row], ignore_index=True)
        previous.to_csv(results_file, index=False)

    print(previous.to_string(index=False))


if __name__ == "__main__":
    main()
