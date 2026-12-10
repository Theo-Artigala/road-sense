"""Énergie d'une prédiction « 1 image par requête » avec un appel direct du modèle.

Même chemin que le site (PIL -> resize LANCZOS -> 1 image), mais le modèle est
appelé via une tf.function au lieu de model.predict(). model.predict() crée un
pipeline de données complet à chaque appel : sur une seule image, c'est ce
surcoût qui domine le temps et l'énergie mesurés en mode « site ».

Usage : python 03b_direct_call.py original model_32 model_128_large
"""
import os
import sys
import time

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import numpy as np
import pandas as pd
import tensorflow as tf
from PIL import Image

from common import CLIENTS_PER_YEAR, MODEL_SIZES, OUT, SPLIT_FILE
from importlib import import_module

evaluate = import_module("03_evaluate")


def main():
    source = sys.argv[1]
    names = sys.argv[2:]
    splits = pd.read_csv(SPLIT_FILE)
    paths = splits.loc[splits["split"] == "test", "path"].tolist()
    rows = []
    for name in names:
        size = MODEL_SIZES.get(name) or int(name.split("_")[1])
        model = keras.models.load_model(evaluate.SOURCES[source] / f"{name}.keras", compile=False)
        infer = tf.function(lambda x: model(x, training=False))
        infer(np.zeros((1, size, size, 3), np.float32))
        t = evaluate.tracker(f"{source}_{name}_direct")
        count = 0
        t.start()
        start = time.perf_counter()
        try:
            while time.perf_counter() - start < evaluate.MIN_MEASURE_SECONDS:
                for path in paths:
                    image = Image.open(path).convert("RGB")
                    resized = image.resize((size, size), Image.Resampling.LANCZOS)
                    array = np.asarray(resized, dtype=np.float32)[None] / 255.0
                    infer(array).numpy()
                    count += 1
        finally:
            emissions = t.stop()
        duration = time.perf_counter() - start
        energy = t.final_emissions_data.energy_consumed
        rows.append({
            "source": source, "model": name, "mode": "1 image, appel direct (tf.function)",
            "predictions": count, "duration_s": duration, "energy_kwh": energy,
            "emissions_kg": emissions, "ms_per_prediction": duration / count * 1000,
            "kwh_per_prediction": energy / count, "kg_per_prediction": emissions / count,
            "kwh_10M": energy / count * CLIENTS_PER_YEAR, "kg_10M": emissions / count * CLIENTS_PER_YEAR,
        })
        print(rows[-1])
    pd.DataFrame(rows).to_csv(OUT / f"direct_call_{source}.csv", index=False)


if __name__ == "__main__":
    main()
