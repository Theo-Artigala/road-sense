"""Évaluation du modèle sur tout le jeu de test GTSRB, mesurée par CodeCarbon.

Lancement :  python -m src.evaluate   (après python -m src.train)
Produit dans results/ :
  - emissions_inference.csv          (mesure CodeCarbon des 12 630 prédictions de test)
  - rapport_classes.txt / .json      (precision, recall, F1 par classe)
  - matrice_confusion.png            (avec les noms de classes)
  - metrics.json                     (résumé : accuracy, durées, énergie, CO2e, extrapolation 10 M)
"""

import json
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from codecarbon import OfflineEmissionsTracker
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from src.dataset import get_loaders
from src.model import count_parameters, load_trained_model
from src.utils import get_device, load_class_names, load_config, project_path, set_seed


def predict_all(model, loader, device):
    """Prédit toutes les images du loader. Renvoie (vraies étiquettes, prédictions)."""
    y_true, y_pred = [], []
    with torch.no_grad():
        for images, labels in loader:
            outputs = model(images.to(device))
            y_pred.append(outputs.argmax(1).cpu())
            y_true.append(labels)
    return torch.cat(y_true).numpy(), torch.cat(y_pred).numpy()


def save_confusion_matrix(cm, class_names, path):
    """Matrice de confusion normalisée par ligne (= recall par classe sur la diagonale)."""
    cm_norm = cm / cm.sum(axis=1, keepdims=True)
    labels = [f"{i} - {name}" for i, name in enumerate(class_names)]
    fig, ax = plt.subplots(figsize=(20, 18))
    im = ax.imshow(cm_norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=90, fontsize=8)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Vraie classe")
    ax.set_title("Matrice de confusion GTSRB (test, normalisée par vraie classe)")
    # On écrit le nombre d'images mal classées dans les cases hors diagonale non nulles
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if i != j and cm[i, j] > 0:
                ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=6, color="darkred")
    fig.colorbar(im, fraction=0.03)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    cfg = load_config()
    set_seed(cfg["seed"])
    device = get_device()
    results_dir = project_path(cfg["paths"]["results_dir"])
    results_dir.mkdir(exist_ok=True)
    class_names = load_class_names()

    model, _ = load_trained_model(project_path(cfg["paths"]["model_file"]), device)
    _, _, test_loader = get_loaders(cfg)
    n_test = len(test_loader.dataset)
    print(f"Device : {device} | images de test : {n_test}")

    # --- Mesure CodeCarbon des prédictions sur tout le jeu de test ---
    # La mesure inclut la lecture des images, le prétraitement et le passage dans le modèle.
    emissions_file = results_dir / "emissions_inference.csv"
    emissions_file.unlink(missing_ok=True)
    tracker = OfflineEmissionsTracker(
        project_name="roadsense_inference",
        country_iso_code=cfg["codecarbon"]["country_iso_code"],
        output_dir=str(results_dir),
        output_file="emissions_inference.csv",
        measure_power_secs=cfg["codecarbon"]["measure_power_secs"],
        log_level="warning",
    )
    tracker.start()
    t0 = time.perf_counter()
    y_true, y_pred = predict_all(model, test_loader, device)
    inference_duration = time.perf_counter() - t0
    inf_emissions_kg = tracker.stop()
    inf_energy_kwh = tracker.final_emissions_data.energy_consumed

    # --- Métriques de classification ---
    acc = accuracy_score(y_true, y_pred)
    labels = list(range(len(class_names)))
    report_txt = classification_report(y_true, y_pred, labels=labels, target_names=class_names, digits=4)
    report_dict = classification_report(y_true, y_pred, labels=labels, target_names=class_names,
                                        digits=4, output_dict=True)
    (results_dir / "rapport_classes.txt").write_text(report_txt, encoding="utf-8")
    with open(results_dir / "rapport_classes.json", "w", encoding="utf-8") as f:
        json.dump(report_dict, f, indent=2, ensure_ascii=False)

    cm = confusion_matrix(y_true, y_pred, labels=labels)
    save_confusion_matrix(cm, class_names, results_dir / "matrice_confusion.png")

    # Les 5 confusions les plus fréquentes (utile pour l'analyse des erreurs)
    off_diag = cm.copy()
    np.fill_diagonal(off_diag, 0)
    top = np.dstack(np.unravel_index(np.argsort(off_diag.ravel())[::-1], cm.shape))[0][:5]
    top_confusions = [{"vraie": class_names[i], "predite": class_names[j], "nombre": int(cm[i, j])}
                      for i, j in top if cm[i, j] > 0]

    # --- Énergie et CO2e par prédiction, puis extrapolation ---
    n_year = cfg["extrapolation"]["predictions_per_year"]
    energy_per_pred = inf_energy_kwh / n_test
    co2_per_pred = inf_emissions_kg / n_test

    # On reprend les infos de l'entraînement si elles existent
    train_file = results_dir / "train_summary.json"
    train = json.loads(train_file.read_text(encoding="utf-8")) if train_file.exists() else {}

    metrics = {
        "dataset": "GTSRB (German Traffic Sign Recognition Benchmark)",
        "device": str(device),
        "n_parameters": count_parameters(model),
        "test_images": n_test,
        "test_accuracy": round(float(acc), 4),
        "macro_f1": round(report_dict["macro avg"]["f1-score"], 4),
        "best_val_accuracy": train.get("best_val_accuracy"),
        "epochs": train.get("epochs"),
        "train_duration_s": train.get("train_duration_s"),
        "train_energy_kwh": train.get("train_energy_kwh"),
        "train_emissions_kg_co2e": train.get("train_emissions_kg_co2e"),
        "inference_duration_s": round(inference_duration, 2),
        "inference_energy_kwh": inf_energy_kwh,
        "inference_emissions_kg_co2e": inf_emissions_kg,
        "per_prediction": {
            "latency_ms_batch": round(inference_duration / n_test * 1000, 4),
            "energy_kwh": energy_per_pred,
            "energy_wh": energy_per_pred * 1000,
            "emissions_kg_co2e": co2_per_pred,
            "emissions_g_co2e": co2_per_pred * 1000,
        },
        "extrapolation_10M": {
            "hypothese": "10 000 000 véhicules équipés par an x 1 prédiction par véhicule",
            "predictions": n_year,
            "inference_energy_kwh": energy_per_pred * n_year,
            "inference_emissions_kg_co2e": co2_per_pred * n_year,
            "total_with_one_training_kwh": energy_per_pred * n_year + (train.get("train_energy_kwh") or 0),
            "total_with_one_training_kg_co2e": co2_per_pred * n_year + (train.get("train_emissions_kg_co2e") or 0),
        },
        "top_confusions": top_confusions,
        "codecarbon_country": cfg["codecarbon"]["country_iso_code"],
    }
    with open(results_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    print(f"Accuracy test : {acc:.4f}")
    print(f"Inférence : {inference_duration:.1f}s, {inf_energy_kwh:.6f} kWh, {inf_emissions_kg:.6f} kg CO2e")
    print(f"Par prédiction : {energy_per_pred * 1000:.6f} Wh, {co2_per_pred * 1000:.6f} g CO2e")
    print(f"Extrapolation 10 M : {energy_per_pred * n_year:.3f} kWh, {co2_per_pred * n_year:.3f} kg CO2e")


if __name__ == "__main__":
    main()
