"""Variantes optimisées proposées par l'audit, mesurées sous CodeCarbon.

Même découpage (splits.csv, graine 67), même augmentation (flips + rotation),
même optimiseur (Adam, lr 1e-3), mêmes lots de 64. Changements :

model_32_opt (architecture de model_32 inchangée) :
  - images décodées et réduites à 32x32 UNE fois, puis gardées en mémoire
    (leur pipeline relit et redimensionne chaque JPEG 128x128 à chaque époque) ;
  - EarlyStopping patience 10 au lieu de 25 (leur model_32 s'arrête à
    l'époque 99 pour un meilleur modèle à l'époque 74 : 25 % des époques
    ne servent à rien).

model_32_bn : model_32_opt + BatchNormalization (momentum 0,9) après chaque
  convolution. Le momentum par défaut (0,99) ne marche pas ici : les images
  SDSS sont presque noires (pixel moyen 0,019), la variance réelle des
  activations est ~1e-4 et la moyenne mobile reste dominée par sa valeur
  initiale (1,0) pendant des centaines de pas ; le modèle prédit alors une
  seule classe en inférence (essai mesuré : 50 % en validation).

Premier essai écarté (log conservé dans results/logs/train_opt_essai1.log) :
lots de 128, patience 8 et ReduceLROnPlateau arrêtaient l'apprentissage à
l'époque 22 (89,9 % en validation) : la perte de validation est bruitée et
model_32 ne converge que vers l'époque 70.
"""
import sys
import time
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import numpy as np
import pandas as pd
import tensorflow as tf
from codecarbon import EmissionsTracker

from common import OUT, RETRAINED_MODELS, SPLIT_FILE

SEED = 67
SIZE = 32
BATCH_SIZE = 64
EPOCHS = 200
PATIENCE = 10
BLOCKS = [[16, 16], [16, 16], [16, 32]]

keras.utils.set_random_seed(SEED)

VARIANTS = {"model_32_opt": False, "model_32_bn": True}


def load_split(splits, name):
    part = splits[splits["split"] == name]
    images = []
    for path in part["path"]:
        image = tf.io.decode_jpeg(tf.io.read_file(path), channels=3)
        image = tf.image.resize(image, [SIZE, SIZE], antialias=True)
        images.append(image.numpy() / 255.0)
    return np.stack(images).astype(np.float32), part["label"].to_numpy()


def build(batch_norm):
    inputs = keras.Input((SIZE, SIZE, 3), name="image")
    x = keras.layers.RandomFlip("horizontal_and_vertical")(inputs)
    x = keras.layers.RandomRotation(0.25, fill_mode="constant")(x)
    for block in BLOCKS:
        for filters in block:
            if batch_norm:
                x = keras.layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
                x = keras.layers.BatchNormalization(momentum=0.9)(x)
                x = keras.layers.Activation("relu")(x)
            else:
                x = keras.layers.Conv2D(filters, 3, padding="same", activation="relu")(x)
        x = keras.layers.MaxPooling2D(2)(x)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dense(32, activation="relu")(x)
    outputs = keras.layers.Dense(2, activation="softmax", name="predictions")(x)
    model = keras.Model(inputs, outputs)
    model.compile(keras.optimizers.Adam(1e-3),
                  loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def main():
    names = sys.argv[1:] or list(VARIANTS)
    splits = pd.read_csv(SPLIT_FILE, dtype={"objID": "string"})
    results_file = OUT / "optimized_training_results.csv"
    previous = pd.read_csv(results_file) if results_file.exists() else pd.DataFrame()

    for name in names:
        tracker = EmissionsTracker(
            project_name=name, output_dir=str(OUT / "codecarbon"),
            output_file=f"{name}_emissions.csv", measure_power_secs=10,
            log_level="error")
        start = time.perf_counter()
        tracker.start()  # le prétraitement unique est inclus dans la mesure
        try:
            x_train, y_train = load_split(splits, "train")
            x_val, y_val = load_split(splits, "validation")
            train_ds = (tf.data.Dataset.from_tensor_slices((x_train, y_train))
                        .shuffle(len(x_train), seed=SEED).batch(BATCH_SIZE)
                        .prefetch(tf.data.AUTOTUNE))
            val_ds = tf.data.Dataset.from_tensor_slices((x_val, y_val)).batch(BATCH_SIZE)
            model = build(VARIANTS[name])
            history = model.fit(
                train_ds, validation_data=val_ds, epochs=EPOCHS, verbose=2,
                callbacks=[
                    keras.callbacks.EarlyStopping("val_loss", patience=PATIENCE,
                                                  restore_best_weights=True),
                    keras.callbacks.CSVLogger(OUT / f"{name}_history.csv"),
                ])
        finally:
            emissions = tracker.stop()
        duration = time.perf_counter() - start
        val = model.evaluate(val_ds, verbose=0, return_dict=True)
        path = RETRAINED_MODELS / f"{name}.keras"
        model.save(path)
        row = {
            "model": name, "resolution": SIZE, "parameters": model.count_params(),
            "epochs": len(history.history["loss"]),
            "best_epoch": int(np.argmin(history.history["val_loss"]) + 1),
            "training_time_seconds": round(duration, 2),
            "model_size_bytes": path.stat().st_size,
            "validation_accuracy": round(float(val["accuracy"]), 4),
            "validation_loss": round(float(val["loss"]), 4),
            "energy_kwh": tracker.final_emissions_data.energy_consumed,
            "emissions_kg_co2": emissions,
        }
        print(row)
        if not previous.empty:
            previous = previous[previous["model"] != name]
        previous = pd.concat([previous, pd.DataFrame([row])], ignore_index=True)
        previous.to_csv(results_file, index=False)


if __name__ == "__main__":
    main()
