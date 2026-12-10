"""Figures du rapport d'audit (à lancer une fois toutes les mesures terminées)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from common import ASTRO_LARGE, OUT

FIG = OUT / "figures"
ORDER = ["model_128_large", "model_128", "model_64", "model_32"]
NAME = {"model_128_large": "Grand modèle", "model_128": "Modèle 128 px", "model_64": "Modèle 64 px",
        "model_32": "Petit modèle", "model_32_opt": "Petit modèle\noptimisé",
        "model_32_bn": "Petit modèle\n+ normalisation"}
BLUE, ORANGE, GREY, GREEN = "#2563eb", "#f59e0b", "#94a3b8", "#16a34a"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def first_rows(df):
    return df.drop_duplicates("model").set_index("model")


def accuracy_chart(orig):
    theirs = pd.read_csv(ASTRO_LARGE / "results" / "training_results.csv").set_index("model")
    x = np.arange(len(ORDER))
    w = 0.2
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    series = [
        ("Annoncé par AstroSort (validation)", theirs.loc[ORDER, "validation_accuracy"], GREY),
        ("Test avec leur outil d'évaluation", orig.loc[ORDER, "test_accuracy_eval_script"], ORANGE),
        ("Test, images préparées comme à l'entraînement", orig.loc[ORDER, "test_accuracy"], BLUE),
        ("Test indépendant (nouvelles zones du ciel)", orig.loc[ORDER, "indep_accuracy"], GREEN),
    ]
    for i, (label, values, color) in enumerate(series):
        bars = ax.bar(x + (i - 1.5) * w, values * 100, w, label=label, color=color)
        ax.bar_label(bars, fmt="%.1f", fontsize=6.5, padding=1)
    ax.set_xticks(x, [NAME[m] for m in ORDER])
    ax.set_ylim(80, 101.5)
    ax.set_ylabel("Taux de réussite (%)")
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, frameon=False)
    ax.set_title("Taux de réussite des modèles selon les images utilisées", fontsize=10)
    fig.set_size_inches(7.5, 3.9)
    fig.tight_layout()
    fig.savefig(FIG / "report_accuracy.png", dpi=170)
    plt.close(fig)


def confusion_grid(orig):
    fig, axes = plt.subplots(1, 4, figsize=(9, 2.6))
    for ax, name in zip(axes, ORDER):
        r = orig.loc[name]
        m = np.array([[750 - r["indep_galaxy_as_star"], r["indep_galaxy_as_star"]],
                      [r["indep_star_as_galaxy"], 750 - r["indep_star_as_galaxy"]]])
        ax.imshow(m, cmap="Blues", vmin=0, vmax=750)
        for (i, j), v in np.ndenumerate(m):
            ax.text(j, i, int(v), ha="center", va="center",
                    color="white" if v > 375 else "#0f172a", fontsize=10, fontweight="bold")
        ax.set_xticks([0, 1], ["Galaxie", "Étoile"])
        ax.set_yticks([0, 1], ["Galaxie", "Étoile"])
        ax.set_title(f"{NAME[name]}\nréussite {r['indep_accuracy']:.1%}".replace(".", ","), fontsize=8.5)
        ax.set_xlabel("Réponse du modèle", fontsize=8)
    axes[0].set_ylabel("Vraie catégorie", fontsize=8)
    fig.suptitle("Matrices de confusion sur le test indépendant (750 galaxies, 750 étoiles)",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "report_confusion_independent.png", dpi=170)
    plt.close(fig)


def magnitude_chart(orig):
    cols = [c for c in orig.columns if c.startswith("indep_acc_r_")]
    labels = ["14-17\n(très brillants)", "17-18", "18-19", "19-20\n(peu brillants)"]
    fig, ax = plt.subplots(figsize=(6.5, 3))
    for name, color in zip(ORDER, [BLUE, GREY, ORANGE, GREEN]):
        ax.plot(labels, orig.loc[name, cols] * 100, marker="o", label=NAME[name], color=color)
    ax.set_ylabel("Taux de réussite (%)")
    ax.set_xlabel("Luminosité de l'objet (magnitude)")
    ax.legend(fontsize=7, frameon=False)
    ax.set_title("Taux de réussite selon la luminosité (test indépendant)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "report_magnitude.png", dpi=170)
    plt.close(fig)


def errors_grid(tag):
    df = pd.read_csv(FIG / f"{tag}_independent_predictions.csv", dtype={"objID": "string"})
    wrong = df[~df["correct"]].sort_values("r").head(8)
    fig, axes = plt.subplots(2, 4, figsize=(7.5, 4.4))
    for ax in axes.ravel():
        ax.axis("off")
    names = {0: "galaxie", 1: "étoile"}
    for ax, (_, row) in zip(axes.ravel(), wrong.iterrows()):
        ax.imshow(Image.open(row["path"]))
        ax.set_title(f"vraie : {names[row['label']]}\nrépondu : {names[row['pred']]}",
                     fontsize=7.5)
    fig.suptitle("Grand modèle : erreurs sur les objets les plus brillants (test indépendant)", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(FIG / "report_errors.png", dpi=170)
    plt.close(fig)


def energy_chart(theirs, retrained, opt):
    rows = []
    for name in ORDER:
        rows.append((name, "AstroSort", theirs.loc[name, "energy_kwh"], theirs.loc[name, "validation_accuracy"]))
        if retrained is not None and name in retrained.index:
            rows.append((name, "refait par l'audit", retrained.loc[name, "energy_kwh"],
                         retrained.loc[name, "validation_accuracy"]))
    if opt is not None:
        for name in opt.index:
            rows.append((name, "audit", opt.loc[name, "energy_kwh"], opt.loc[name, "validation_accuracy"]))
    df = pd.DataFrame(rows, columns=["model", "source", "kwh", "val"])
    df.to_csv(OUT / "training_energy_comparison.csv", index=False)
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    labels = [f"{NAME[m]}\n({s})" for m, s in zip(df["model"], df["source"])]
    colors = [GREY if s == "AstroSort" else (GREEN if s.startswith("optim") else BLUE) for s in df["source"]]
    bars = ax.bar(range(len(df)), df["kwh"] * 1000, color=colors)
    ax.bar_label(bars, labels=[f"{v * 1000:.1f} Wh" for v in df["kwh"]], fontsize=6.5, padding=1)
    ax.set_yscale("log")
    ax.set_xticks(range(len(df)), labels, fontsize=6.5, rotation=0)
    ax.set_ylabel("Énergie d'entraînement (Wh, échelle log)")
    ax.set_title("Énergie d'un entraînement complet (CodeCarbon)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "report_training_energy.png", dpi=170)
    plt.close(fig)


def ecoindex_chart():
    df = pd.read_csv(OUT / "ecoindex.csv")
    df = df[~df["page"].str.contains("après une prédiction")]
    labels = ["V1", "V2", "V2 + schéma\nà la demande", "+ compression", "+ vignettes\nregroupées"]
    fig, ax = plt.subplots(figsize=(7, 2.8))
    colors = [GREY, ORANGE, GREEN, GREEN, GREEN]
    bars = ax.bar(labels, df["score"], color=colors)
    ax.bar_label(bars, labels=[f"{s:.0f} ({g})\n{c:.2f} gCO2e" for s, g, c in
                               zip(df["score"], df["grade"], df["ges_g"])], fontsize=7, padding=1)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Score EcoIndex")
    ax.set_title("EcoIndex du site AstroSort : mesuré, puis estimé après améliorations", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "report_ecoindex.png", dpi=170)
    plt.close(fig)


def main():
    orig = first_rows(pd.read_csv(OUT / "evaluation_original.csv"))
    theirs = pd.read_csv(ASTRO_LARGE / "results" / "training_results.csv").set_index("model")
    replay = OUT / "replay" / "training_results.csv"
    retrained = pd.read_csv(replay).set_index("model") if replay.exists() else None
    opt_file = OUT / "optimized_training_results.csv"
    opt = pd.read_csv(opt_file).set_index("model") if opt_file.exists() else None
    accuracy_chart(orig)
    confusion_grid(orig)
    magnitude_chart(orig)
    errors_grid("original_model_128_large")
    energy_chart(theirs, retrained, opt)
    ecoindex_chart()
    print("figures OK")


if __name__ == "__main__":
    main()
