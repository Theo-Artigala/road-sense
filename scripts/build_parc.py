"""Génère infrastructure/parc_informatique.xlsx (parc informatique de RoadSense).

Lancement : python -m scripts.build_parc

Les prix ont été relevés le 26/11/2026 via des recherches web (revendeur indiqué dans
la colonne « source »). Quand un prix n'a pas pu être vérifié, la cellule vaut « À VÉRIFIER ».
Les puissances moyennes sont des ESTIMATIONS d'usage réel (pas la puissance maximale),
signalées comme telles : elles sont à confirmer par l'auditeur sur les fiches constructeur.
"""

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.utils import project_path

AV = "À VÉRIFIER"

COLONNES = [
    "Catégorie", "Équipement", "Modèle réel", "Quantité", "CPU", "RAM", "Stockage",
    "Puissance moyenne (W)", "Prix unitaire (€ TTC)", "Prix total (€ TTC)", "Source (lien)",
    "Utilisation (h/jour)", "Utilisation (jours/an)", "Affectation / remarques",
]

# Une ligne = un type d'équipement.
# (catégorie, équipement, modèle, quantité, CPU, RAM, stockage, W, prix, source, h/j, j/an, remarques)
PARC = [
    ("Postes de travail", "PC portable ingénieur ML",
     "Lenovo ThinkPad P14s Gen 5 Intel (21G2) + GPU NVIDIA RTX 500 Ada 4 Go", 3,
     "Intel Core Ultra 7 155H (16 cœurs)", "32 Go DDR5", "SSD 1 To", 30, 2010.99,
     "https://www.bechtle.com/fr/shop/lenovo-tp-p14s-g5-u7-rtx500ada-32go-1to--4825907-05--p",
     8, 220, "3 ingénieurs ML. Puissance : estimation (bloc secteur 100 W max)."),
    ("Postes de travail", "PC portable développeur / DevOps",
     "Lenovo ThinkPad T14 Gen 5 Intel (21ML0023EN)", 3,
     "Intel Core Ultra 5 125U (12 cœurs)", "16 Go DDR5", "SSD 512 Go", 15, 1359.95,
     "https://www.ldlc.com/en/product/PB00663194.html",
     8, 220, "2 développeurs + 1 DevOps/validation. Prix : « dernier prix affiché » LDLC. Puissance : estimation."),
    ("Postes de travail", "PC portable direction / commercial",
     "Apple MacBook Air 13 pouces M4 (2025) 16 Go / 256 Go (MW123FN/A)", 2,
     "Apple M4 (10 cœurs CPU, 10 cœurs GPU)", "16 Go unifiée", "SSD 256 Go", 8, 1149.00,
     "https://www.ldlc.pro/fr-lu/fiche/PB00671588.html",
     8, 220, "CEO + responsable commercial. Puissance : estimation."),
    ("Écrans", "Écran 27 pouces Full HD",
     "Dell Pro 27 Plus P2725H", 11,
     "-", "-", "-", 15, 196.95,
     "https://www.dell.com/fr-fr/shop/moniteurs/ar/7824",
     8, 220, "1 écran par employé + 1 écran supplémentaire par ingénieur ML (3). Prix dell.com à confirmer sur la fiche. Puissance : estimation."),
    ("Réseau", "Box internet fibre (routeur)",
     "Orange Livebox Pro Fibre", 1,
     "-", "-", "-", 15, 660.00,
     "https://entreprises.selectra.info/telecom/fournisseurs/orange/pro/box-internet",
     24, 365, "Pas d'achat : abonnement 50 € HT/mois + location du modem 5 € HT/mois = 660 € HT/an (coût annuel, HT). Puissance : estimation."),
    ("Réseau", "Switch PoE 16 ports",
     "Ubiquiti UniFi Switch Lite 16 PoE (USW-Lite-16-PoE)", 1,
     "-", "-", "-", 10, 179.00,
     "https://eu.store.ui.com/products/usw-lite-16-poe",
     24, 365, "Alimente la borne Wi-Fi en PoE (budget PoE 45 W). Puissance hors PoE : estimation."),
    ("Réseau", "Borne Wi-Fi",
     "Ubiquiti UniFi U7 Pro (Wi-Fi 7)", 1,
     "-", "-", "-", 13, 160.00,
     "https://eu.store.ui.com/eu/en/products/u7-pro",
     24, 365, "Alimentée par le switch (PoE). Puissance : estimation (max constructeur 21 W)."),
    ("Impression", "Imprimante multifonction laser couleur",
     "HP Color LaserJet Pro MFP 4302fdw (5HH64F)", 1,
     "-", "512 Mo", "-", 12, 529.95,
     "https://www.ldlc.com/fiche/PB00563838.html",
     9, 220, "Moyenne veille / impression sur la journée : estimation."),
    ("Stockage", "NAS (sauvegardes, datasets)",
     "Synology DiskStation DS923+ (4 baies)", 1,
     "AMD Ryzen R1600 (2 cœurs)", "4 Go DDR4 ECC", "voir ligne disques", 35, 749.95,
     "https://www.materiel.net/produit/202211160011.html",
     24, 365, "Prix : dernier prix Materiel.net, produit plus vendu là-bas. Puissance avec 4 disques actifs : estimation."),
    ("Stockage", "Disques durs du NAS",
     "Seagate IronWolf Pro 8 To (ST8000NT001)", 4,
     "-", "-", "HDD 8 To 7200 tr/min (RAID 5 : ~24 To utiles)", 0, 419.90,
     "https://www.grosbill.com/index.php/seagate-8to-ironwolf-pro-sata-iii-256mo-128543",
     24, 365, "Consommation incluse dans la ligne NAS."),
    ("Serveurs locaux", "Serveur GPU d'entraînement",
     "Lenovo ThinkStation P5 (Intel Xeon W5) + NVIDIA RTX 4000 Ada 20 Go", 1,
     "Intel Xeon W5 (série W-2400)", "64 Go DDR5 ECC", "SSD NVMe 1 To", 250, 5272.89,
     "https://www.bechtle.com/at-en/shop/lenovo-ts-p5-tower-w5-rtx4000-64gb-1tb--4868221--p",
     24, 365, "Entraînements et fine-tuning clients. Allumé en continu. Prix relevé chez Bechtle (page AT/DE), à confirmer. Puissance : estimation (ralenti ~100 W, charge ~350 W)."),
    ("Serveurs locaux", "Serveur API de classification",
     "Dell PowerEdge R660xs (Smart Selection Rack Server Plus)", 1,
     "Intel Xeon Scalable 4e/5e gén. (selon config.)", "Selon configuration", "Selon configuration", 200, 5650.62,
     "https://www.dell.com/en-ie/shop/servers-storage-and-networking/smart-selection-poweredge-r660xs-rack-server-plus/spd/poweredge-r660xs/per660xs4a",
     24, 365, "Héberge l'API de test/validation et le site. Prix dell.com Irlande (TTC). Détail CPU/RAM à confirmer sur la configuration. Puissance : estimation."),
    ("Serveurs locaux", "Onduleur des serveurs",
     "APC Smart-UPS 1500VA LCD RM 2U (SMT1500RMI2UC)", 1,
     "-", "-", "-", 20, AV, AV,
     24, 365, "Protège les serveurs, le NAS et le réseau. Puissance = pertes de l'onduleur (estimation)."),
]

EQUIPE = [
    ("Direction générale (CEO)", 1, "MacBook Air M4 + 1 écran"),
    ("Responsable commercial", 1, "MacBook Air M4 + 1 écran"),
    ("Ingénieur Machine Learning", 3, "ThinkPad P14s Gen 5 + 2 écrans"),
    ("Développeur logiciel", 2, "ThinkPad T14 Gen 5 + 1 écran"),
    ("Ingénieur DevOps / validation", 1, "ThinkPad T14 Gen 5 + 1 écran"),
]


def style_entete(ws, ncols):
    """Met en forme la première ligne (en-têtes)."""
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="12355B")
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def main():
    wb = Workbook()

    # --- Feuille 1 : le parc ---
    ws = wb.active
    ws.title = "Parc"
    ws.append(COLONNES)
    for i, (cat, eq, mod, qte, cpu, ram, sto, watt, prix, src, h, j, rem) in enumerate(PARC, start=2):
        # Prix total = quantité x prix unitaire (formule Excel), sauf si le prix est à vérifier
        total = f"=D{i}*I{i}" if isinstance(prix, (int, float)) else AV
        ws.append([cat, eq, mod, qte, cpu, ram, sto, watt, prix, total, src, h, j, rem])
        if isinstance(prix, (int, float)):
            ws.cell(row=i, column=9).number_format = '#,##0.00 "€"'
            ws.cell(row=i, column=10).number_format = '#,##0.00 "€"'
        if src.startswith("http"):
            ws.cell(row=i, column=11).hyperlink = src
            ws.cell(row=i, column=11).style = "Hyperlink"
        for col in (9, 10, 11):
            if ws.cell(row=i, column=col).value == AV:
                ws.cell(row=i, column=col).fill = PatternFill("solid", fgColor="FFE699")

    last = len(PARC) + 1
    ws.append([])
    ws.append(["TOTAL", "", "", f"=SUM(D2:D{last})", "", "", "", "", "",
               f"=SUM(J2:J{last})", "", "", "", "Total hors lignes « À VÉRIFIER »"])
    ws.cell(row=last + 2, column=1).font = Font(bold=True)
    ws.cell(row=last + 2, column=10).number_format = '#,##0.00 "€"'
    ws.cell(row=last + 2, column=10).font = Font(bold=True)

    largeurs = [18, 32, 48, 9, 30, 18, 26, 12, 14, 14, 40, 11, 11, 70]
    for col, w in enumerate(largeurs, start=1):
        ws.column_dimensions[get_column_letter(col)].width = w
    style_entete(ws, len(COLONNES))
    ws.freeze_panes = "C2"

    # --- Feuille 2 : l'équipe ---
    ws2 = wb.create_sheet("Équipe")
    ws2.append(["Rôle", "Effectif", "Équipement"])
    for ligne in EQUIPE:
        ws2.append(ligne)
    ws2.append(["TOTAL", f"=SUM(B2:B{len(EQUIPE) + 1})", ""])
    for col, w in enumerate([32, 10, 36], start=1):
        ws2.column_dimensions[get_column_letter(col)].width = w
    style_entete(ws2, 3)

    # --- Feuille 3 : hypothèses ---
    ws3 = wb.create_sheet("Hypothèses")
    notes = [
        "Hypothèses du parc informatique RoadSense",
        "Équipe de 8 personnes dans un bureau unique (Île-de-France).",
        "Jours ouvrés : 220 jours/an ; postes, écrans et imprimante utilisés 8 à 9 h/jour.",
        "Réseau, NAS et serveurs : allumés 24 h/24, 365 jours/an.",
        "Prix : TTC, relevés le 26/11/2026 via recherche web chez le revendeur indiqué ; à confirmer (prix variables).",
        "Exception : la box Orange est un abonnement (prix = coût annuel HT), pas un achat.",
        "Puissances moyennes : estimations d'usage réel, PAS des valeurs mesurées. À confirmer sur les fiches constructeur.",
        "« À VÉRIFIER » : information qui n'a pas pu être vérifiée ; elle n'est pas inventée.",
        "Formule de consommation annuelle (pour l'audit) : quantité x puissance (W) x h/jour x jours/an / 1000 = kWh/an.",
    ]
    for n in notes:
        ws3.append([n])
    ws3["A1"].font = Font(bold=True, size=13)
    ws3.column_dimensions["A"].width = 120

    out = project_path("infrastructure/parc_informatique.xlsx")
    out.parent.mkdir(exist_ok=True)
    wb.save(out)
    print("écrit", out)


if __name__ == "__main__":
    main()
