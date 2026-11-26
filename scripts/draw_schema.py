"""Dessine infrastructure/schema.png (même contenu que le Mermaid de schema.md).

Lancement : python -m scripts.draw_schema
On utilise matplotlib pour ne dépendre d'aucun outil externe (mermaid-cli, navigateur...).
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from src.utils import project_path

BLEU, ROUGE, GRIS, VERT = "#12355b", "#c8102e", "#9ca3af", "#2e7d32"

# Boîtes : nom -> (x centre, y centre, largeur, hauteur, lignes de texte, couleur de bord)
BOITES = {
    "clients": (2.2, 11.2, 3.6, 1.0, ["Clients B2B", "(constructeurs, équipementiers)", "appels API de test"], GRIS),
    "internet": (7.0, 11.2, 2.6, 1.0, ["Internet", "fibre Orange Pro"], GRIS),
    "box": (7.0, 9.3, 3.2, 0.9, ["Box Orange Livebox Pro", "routeur + pare-feu"], BLEU),
    "switch": (7.0, 7.6, 3.6, 0.9, ["Switch Ubiquiti USW-Lite-16-PoE", "16 ports Gigabit, 8 PoE"], BLEU),
    "wifi": (2.6, 7.6, 3.0, 0.9, ["Borne Wi-Fi Ubiquiti U7 Pro", "(alimentée en PoE)"], BLEU),
    "imprimante": (11.4, 7.6, 2.8, 0.9, ["Imprimante HP Color LaserJet", "Pro MFP 4302fdw"], BLEU),
    "ml": (1.5, 4.3, 2.6, 1.1, ["3 x ThinkPad P14s Gen 5", "ingénieurs ML", "+ 6 écrans Dell P2725H"], VERT),
    "dev": (4.3, 4.3, 2.6, 1.1, ["3 x ThinkPad T14 Gen 5", "dév. + DevOps", "+ 3 écrans Dell P2725H"], VERT),
    "dir": (2.9, 2.6, 2.6, 1.1, ["2 x MacBook Air M4", "direction + commercial", "+ 2 écrans Dell P2725H"], VERT),
    "gpu": (8.0, 4.3, 2.8, 1.1, ["Serveur GPU d'entraînement", "Lenovo ThinkStation P5", "RTX 4000 Ada"], ROUGE),
    "api": (11.6, 4.3, 2.6, 1.1, ["Serveur API + site", "Dell PowerEdge R660xs", "(FastAPI + modèle)"], ROUGE),
    "nas": (8.0, 2.6, 2.8, 1.0, ["NAS Synology DS923+", "4 x 8 To"], ROUGE),
    "onduleur": (11.6, 2.6, 2.6, 1.0, ["Onduleur APC Smart-UPS 1500", "(secourt aussi box + switch)"], ROUGE),
}

# Points d'entrée des deux zones (haut du cadre) pour les liens réseau
ZONES = {"postes": (2.85, 5.9), "baie": (9.7, 5.9)}

# Liens : (départ, arrivée, style de trait, étiquette)
LIENS = [
    ("clients", "internet", "--", "HTTPS"),
    ("internet", "box", "-", ""),
    ("box", "switch", "-", ""),
    ("switch", "wifi", "-", "PoE"),
    ("switch", "imprimante", "-", ""),
    ("switch", "baie", "-", "Ethernet 1 Gb/s"),
    ("wifi", "postes", ":", "Wi-Fi"),
    ("gpu", "api", "-", "modèles"),
    ("nas", "gpu", "-", "datasets"),
    ("onduleur", "api", "-", "secours"),
    ("onduleur", "nas", "-", "secours"),
]


def centre(nom):
    """Coordonnées du centre d'une boîte ou du point d'entrée d'une zone."""
    return ZONES[nom] if nom in ZONES else BOITES[nom][:2]


def main():
    fig, ax = plt.subplots(figsize=(14, 12))
    ax.set_xlim(-0.3, 13.4)
    ax.set_ylim(1.5, 12)
    ax.axis("off")

    # Cadres : bureau, postes de travail, baie serveurs
    for (x, y, w, h, label, color) in [
        (-0.2, 1.7, 13.4, 8.5, "Bureau RoadSense (8 personnes)", BLEU),
        (0.0, 1.9, 5.9, 4.0, "Postes de travail", VERT),
        (6.4, 1.9, 6.6, 4.0, "Baie serveurs (24 h/24, 365 j/an)", ROUGE),
    ]:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02", fill=False,
                                    edgecolor=color, linestyle="--", linewidth=1.2))
        ax.text(x + 0.15, y + h - 0.3, label, color=color, fontsize=10, fontweight="bold")

    # Liens (dessinés d'abord pour passer sous les boîtes)
    for a, b, style, label in LIENS:
        xa, ya = centre(a)
        xb, yb = centre(b)
        ax.plot([xa, xb], [ya, yb], linestyle=style, color="#555", linewidth=1.3, zorder=1)
        if label:
            ax.text((xa + xb) / 2, (ya + yb) / 2, label, fontsize=8, ha="center", va="center",
                    bbox=dict(facecolor="white", edgecolor="none", pad=1), zorder=2)

    # Boîtes
    for x, y, w, h, lignes, color in BOITES.values():
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.05",
                                    facecolor="white", edgecolor=color, linewidth=2, zorder=3))
        ax.text(x, y, "\n".join(lignes), ha="center", va="center", fontsize=8.5, zorder=4)

    ax.set_title("Schéma de l'installation RoadSense", fontsize=15, fontweight="bold", color=BLEU)
    out = project_path("infrastructure/schema.png")
    fig.savefig(out, dpi=110, bbox_inches="tight", facecolor="white")
    print("écrit", out)


if __name__ == "__main__":
    main()
