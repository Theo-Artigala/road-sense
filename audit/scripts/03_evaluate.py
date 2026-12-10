"""Évalue les modèles sur le jeu de test et mesure l'énergie des prédictions.

Pour chaque modèle :
1. accuracy, précision, rappel, F1 et matrice de confusion sur le test (1 500
   images), avec le prétraitement de l'entraînement (resize antialias=True) ;
2. accuracy avec le prétraitement de leur evaluate_models.py (antialias=False)
   pour mesurer l'écart dû à cette incohérence ;
3. énergie des prédictions sous CodeCarbon, en reproduisant le chemin du site
   (PIL -> resize LANCZOS -> model.predict sur 1 image), puis en mode lot
   (64 images par appel) pour chiffrer l'optimisation.

Usage : python 03_evaluate.py original|retrained|opt [modèles...]
"""
import json
import sys
import time
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tensorflow as tf
from codecarbon import EmissionsTracker
from PIL import Image
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
)

from common import (
    CLIENTS_PER_YEAR,
    MODEL_SIZES,
    ORIGINAL_MODELS,
    OUT,
    RETRAINED_MODELS,
    SPLIT_FILE,
)

CLASSES = ["galaxy", "star"]
MIN_MEASURE_SECONDS = 90  # CodeCarbon échantillonne toutes les 10-15 s

SOURCES = {
    "original": ORIGINAL_MODELS,
    "retrained": RETRAINED_MODELS,
    "opt": RETRAINED_MODELS,
}


def load_test(size, antialias):
    splits = pd.read_csv(SPLIT_FILE, dtype={"objID": "string"})
    test = splits[splits["split"] == "test"].reset_index(drop=True)
    images = []
    for path in test["path"]:
        image = tf.io.decode_jpeg(tf.io.read_file(path), channels=3)
        image = tf.image.resize(image, [size, size], antialias=antialias)
        images.append(tf.cast(image, tf.float32).numpy() / 255.0)
    return test, np.stack(images), test["label"].to_numpy()


def evaluate_independent(model, size, tag):
    """Jeu indépendant (fin de catalogue SDSS) : accuracy + erreurs par magnitude r."""
    path = SPLIT_FILE.parent / "independent.csv"
    if not path.exists():
        return {}
    df = pd.read_csv(path, dtype={"objID": "string"})
    images = []
    for p in df["path"]:
        image = tf.io.decode_jpeg(tf.io.read_file(p), channels=3)
        image = tf.image.resize(image, [size, size], antialias=True)
        images.append(tf.cast(image, tf.float32).numpy() / 255.0)
    probs = model.predict(np.stack(images), batch_size=256, verbose=0)
    df["pred"] = probs.argmax(axis=1)
    df["correct"] = df["pred"] == df["label"]
    matrix = confusion_matrix(df["label"], df["pred"])
    ConfusionMatrixDisplay(matrix, display_labels=["Galaxie", "Étoile"]).plot(
        cmap="Greens", colorbar=False)
    plt.title(f"{tag} (test indépendant, n={len(df)})")
    plt.savefig(OUT / "figures" / f"{tag}_confusion_independent.png",
                bbox_inches="tight", dpi=130)
    plt.close()
    bins = pd.cut(df["r"], [14, 17, 18, 19, 20], include_lowest=True)
    by_mag = df.groupby(bins, observed=True)["correct"].mean()
    df.assign(model=tag).to_csv(OUT / "figures" / f"{tag}_independent_predictions.csv",
                                index=False)
    out = {
        "indep_accuracy": float(df["correct"].mean()),
        "indep_recall_galaxy": float(df.loc[df["label"] == 0, "correct"].mean()),
        "indep_recall_star": float(df.loc[df["label"] == 1, "correct"].mean()),
        "indep_galaxy_as_star": int(matrix[0, 1]),
        "indep_star_as_galaxy": int(matrix[1, 0]),
    }
    for interval, acc in by_mag.items():
        out[f"indep_acc_r_{interval.left:g}_{interval.right:g}"] = float(acc)
    return out


def tracker(name):
    return EmissionsTracker(
        project_name=name,
        output_dir=str(OUT / "codecarbon"),
        output_file="inference_emissions.csv",
        measure_power_secs=10,
        log_level="error",
    )


def measure_site_like(model, paths, size, label):
    """Chemin du site : PIL, resize LANCZOS, model.predict sur 1 image."""
    model.predict(np.zeros((1, size, size, 3), np.float32), verbose=0)
    t = tracker(label)
    count = 0
    t.start()
    start = time.perf_counter()
    try:
        while time.perf_counter() - start < MIN_MEASURE_SECONDS:
            for path in paths:
                image = Image.open(path).convert("RGB")
                resized = image.resize((size, size), Image.Resampling.LANCZOS)
                array = np.asarray(resized, dtype=np.float32)[None] / 255.0
                model.predict(array, verbose=0)
                count += 1
    finally:
        emissions = t.stop()
    duration = time.perf_counter() - start
    energy = t.final_emissions_data.energy_consumed
    return {"mode": "site (1 image, model.predict)", "predictions": count,
            "duration_s": duration, "energy_kwh": energy, "emissions_kg": emissions}


def measure_batched(model, x, label):
    """Optimisation : lots de 64 images, appel direct du modèle."""
    infer = tf.function(lambda batch: model(batch, training=False))
    infer(x[:64])
    t = tracker(label)
    count = 0
    t.start()
    start = time.perf_counter()
    try:
        while time.perf_counter() - start < MIN_MEASURE_SECONDS:
            for i in range(0, len(x), 64):
                infer(x[i:i + 64]).numpy()
            count += len(x)
    finally:
        emissions = t.stop()
    duration = time.perf_counter() - start
    energy = t.final_emissions_data.energy_consumed
    return {"mode": "lots de 64 (tf.function)", "predictions": count,
            "duration_s": duration, "energy_kwh": energy, "emissions_kg": emissions}


def save_errors_figure(test, y_true, y_pred, probs, name):
    wrong = np.flatnonzero(y_true != y_pred)
    if len(wrong) == 0:
        return
    order = wrong[np.argsort(-probs[wrong].max(axis=1))][:12]
    cols = 6
    rows = int(np.ceil(len(order) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(cols * 1.9, rows * 2.2))
    for ax in np.ravel(axes):
        ax.axis("off")
    for ax, i in zip(np.ravel(axes), order):
        ax.imshow(Image.open(test.loc[i, "path"]))
        ax.set_title(
            f"vrai {CLASSES[y_true[i]][:3]} / prédit {CLASSES[y_pred[i]][:3]}\n"
            f"confiance {probs[i].max():.0%}", fontsize=7)
    fig.suptitle(f"{name} : erreurs les plus confiantes", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "figures" / f"{name}_errors.png", dpi=130)
    plt.close(fig)


def evaluate(source, name, size):
    model_path = SOURCES[source] / f"{name}.keras"
    if not model_path.exists():
        print(f"Absent : {model_path}")
        return None
    tag = f"{source}_{name}"
    print(f"\n=== {tag}")
    model = keras.models.load_model(model_path, compile=False)

    test, x, y = load_test(size, antialias=True)
    probs = model.predict(x, batch_size=256, verbose=0)
    y_pred = probs.argmax(axis=1)
    report = classification_report(y, y_pred, target_names=CLASSES, output_dict=True)
    matrix = confusion_matrix(y, y_pred)

    _, x_alias, _ = load_test(size, antialias=False)
    acc_alias = accuracy_score(y, model.predict(x_alias, batch_size=256, verbose=0).argmax(1))

    ConfusionMatrixDisplay(matrix, display_labels=["Galaxie", "Étoile"]).plot(
        cmap="Blues", colorbar=False)
    plt.title(f"{tag} (test, n={len(y)})")
    plt.savefig(OUT / "figures" / f"{tag}_confusion.png", bbox_inches="tight", dpi=130)
    plt.close()
    save_errors_figure(test, y, y_pred, probs, tag)
    independent = evaluate_independent(model, size, tag)

    site = measure_site_like(model, test["path"].tolist(), size, f"{tag}_site")
    batched = measure_batched(model, x, f"{tag}_batch")

    rows = []
    for m in (site, batched):
        per_pred_kwh = m["energy_kwh"] / m["predictions"]
        per_pred_kg = m["emissions_kg"] / m["predictions"]
        rows.append({
            "source": source, "model": name, "resolution": size,
            "parameters": model.count_params(),
            "test_accuracy": report["accuracy"],
            "test_accuracy_eval_script": acc_alias,
            "precision_macro": report["macro avg"]["precision"],
            "recall_macro": report["macro avg"]["recall"],
            "f1_macro": report["macro avg"]["f1-score"],
            "recall_galaxy": report["galaxy"]["recall"],
            "recall_star": report["star"]["recall"],
            "tn_galaxy_ok": int(matrix[0, 0]), "fp_galaxy_as_star": int(matrix[0, 1]),
            "fn_star_as_galaxy": int(matrix[1, 0]), "tp_star_ok": int(matrix[1, 1]),
            **independent,
            **m,
            "ms_per_prediction": m["duration_s"] / m["predictions"] * 1000,
            "kwh_per_prediction": per_pred_kwh,
            "kg_per_prediction": per_pred_kg,
            "kwh_10M": per_pred_kwh * CLIENTS_PER_YEAR,
            "kg_10M": per_pred_kg * CLIENTS_PER_YEAR,
        })
    print(json.dumps(rows, indent=1, default=float))
    return rows


def main():
    source = sys.argv[1]
    names = sys.argv[2:] or list(MODEL_SIZES)
    out_file = OUT / f"evaluation_{source}.csv"
    previous = pd.read_csv(out_file) if out_file.exists() else pd.DataFrame()
    for name in names:
        size = MODEL_SIZES.get(name) or int(name.split("_")[1])
        rows = evaluate(source, name, size)
        if rows is None:
            continue
        if not previous.empty:
            previous = previous[previous["model"] != name]
        previous = pd.concat([previous, pd.DataFrame(rows)], ignore_index=True)
        previous.to_csv(out_file, index=False)


if __name__ == "__main__":
    main()
