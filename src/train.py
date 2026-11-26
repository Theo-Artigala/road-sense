"""Entraînement du CNN RoadSense, mesuré par CodeCarbon.

Lancement :  python -m src.train
Produit :
  - models/roadsense_cnn.pt          (state_dict + config du meilleur modèle sur la validation)
  - results/emissions_train.csv      (mesure CodeCarbon de l'entraînement)
  - results/train_summary.json       (historique, durée, nombre de paramètres)
  - results/courbes_loss.png, results/courbes_accuracy.png
"""

import json
import time

import matplotlib

matplotlib.use("Agg")  # pas de fenêtre graphique : on enregistre directement en PNG
import matplotlib.pyplot as plt
import torch
from codecarbon import OfflineEmissionsTracker
from torch import nn

from src.dataset import get_loaders
from src.model import build_model, count_parameters
from src.utils import get_device, load_config, project_path, set_seed


def run_epoch(model, loader, criterion, device, optimizer=None):
    """Parcourt une fois le loader. Si un optimizer est donné, on entraîne, sinon on évalue.

    Renvoie (loss moyenne, accuracy).
    """
    training = optimizer is not None
    model.train(training)
    total_loss, correct, total = 0.0, 0, 0
    with torch.set_grad_enabled(training):
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            loss = criterion(outputs, labels)
            if training:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
            total_loss += loss.item() * labels.size(0)
            correct += (outputs.argmax(1) == labels).sum().item()
            total += labels.size(0)
    return total_loss / total, correct / total


def save_curves(history, results_dir):
    """Trace les courbes de loss et d'accuracy (train vs validation)."""
    epochs = range(1, len(history["train_loss"]) + 1)
    for key, title, filename in [("loss", "Loss", "courbes_loss.png"),
                                 ("acc", "Accuracy", "courbes_accuracy.png")]:
        plt.figure(figsize=(6, 4))
        plt.plot(epochs, history[f"train_{key}"], marker="o", label="Entraînement")
        plt.plot(epochs, history[f"val_{key}"], marker="o", label="Validation")
        plt.xlabel("Époque")
        plt.ylabel(title)
        plt.title(f"{title} par époque")
        plt.grid(alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.savefig(results_dir / filename, dpi=120)
        plt.close()


def main():
    cfg = load_config()
    set_seed(cfg["seed"])
    device = get_device()
    results_dir = project_path(cfg["paths"]["results_dir"])
    models_dir = project_path(cfg["paths"]["models_dir"])
    results_dir.mkdir(exist_ok=True)
    models_dir.mkdir(exist_ok=True)
    print(f"Device utilisé : {device}")

    # Les données sont téléchargées AVANT la mesure, pour ne pas compter le téléchargement
    train_loader, val_loader, _ = get_loaders(cfg)
    print(f"Train : {len(train_loader.dataset)} images | Validation : {len(val_loader.dataset)} images")

    model = build_model(cfg).to(device)
    n_params = count_parameters(model)
    print(f"Paramètres entraînables : {n_params:,}")

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(),
                                 lr=cfg["training"]["learning_rate"],
                                 weight_decay=cfg["training"]["weight_decay"])
    # Baisse du learning rate en fin d'entraînement pour affiner les poids
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer,
                                                step_size=cfg["training"]["lr_step_epochs"],
                                                gamma=cfg["training"]["lr_gamma"])

    # On repart d'un CSV vide pour que le fichier corresponde à ce run uniquement
    emissions_file = results_dir / "emissions_train.csv"
    emissions_file.unlink(missing_ok=True)
    tracker = OfflineEmissionsTracker(
        project_name="roadsense_train",
        country_iso_code=cfg["codecarbon"]["country_iso_code"],
        output_dir=str(results_dir),
        output_file="emissions_train.csv",
        measure_power_secs=cfg["codecarbon"]["measure_power_secs"],
        log_level="warning",
    )

    history = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": []}
    best_val_acc = 0.0
    tracker.start()
    start = time.perf_counter()
    for epoch in range(1, cfg["training"]["epochs"] + 1):
        t0 = time.perf_counter()
        tr_loss, tr_acc = run_epoch(model, train_loader, criterion, device, optimizer)
        va_loss, va_acc = run_epoch(model, val_loader, criterion, device)
        scheduler.step()
        for k, v in zip(history, (tr_loss, tr_acc, va_loss, va_acc)):
            history[k].append(v)
        print(f"Époque {epoch:2d} | loss {tr_loss:.4f} acc {tr_acc:.4f} | "
              f"val_loss {va_loss:.4f} val_acc {va_acc:.4f} | {time.perf_counter() - t0:.1f}s")

        # On garde le meilleur modèle selon la validation
        if va_acc > best_val_acc:
            best_val_acc = va_acc
            torch.save({"state_dict": model.state_dict(), "config": cfg, "epoch": epoch},
                       project_path(cfg["paths"]["model_file"]))
    duration = time.perf_counter() - start
    emissions_kg = tracker.stop()
    energy_kwh = tracker.final_emissions_data.energy_consumed

    save_curves(history, results_dir)
    summary = {
        "device": str(device),
        "epochs": cfg["training"]["epochs"],
        "n_parameters": n_params,
        "train_duration_s": round(duration, 1),
        "best_val_accuracy": best_val_acc,
        "train_energy_kwh": energy_kwh,
        "train_emissions_kg_co2e": emissions_kg,
        "history": history,
    }
    with open(results_dir / "train_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(f"\nEntraînement terminé en {duration:.0f}s — meilleure val_acc : {best_val_acc:.4f}")
    print(f"CodeCarbon : {energy_kwh:.6f} kWh, {emissions_kg:.6f} kg CO2e")


if __name__ == "__main__":
    main()
