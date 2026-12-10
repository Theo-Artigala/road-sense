"""Axe 4 : consommation annuelle, facture et émissions du parc d'AstroSort AI.

Quantités et horaires : leur tableur (parc_informatique_astrosort.xlsx, onglets
« Inventaire Parc IT » et « Horaires d'utilisation »). Le tableur ne donne
aucune puissance : chaque puissance ci-dessous est sourcée (voir SOURCES).

Énergie annuelle d'une ligne = quantité x somme(puissance du mode x heures du mode).
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from common import OUT

DAYS_OFFICE = 220            # leur tableur
HOURS_YEAR = 8760
PRICE_HT = 0.20              # €/kWh HT, prix moyen tout compris Tarif Bleu pro (CRE 2026-147)
PRICE_TTC = 0.24             # €/kWh TTC (même source)
FACTOR = 0.052               # kgCO2e/kWh, ADEME Base Empreinte, électricité 2024 mix moyen consommation
FACTOR_RTE = 0.020           # kgCO2e/kWh, RTE bilan 2025, émissions directes, vue consommation (comparaison)


def office(active_w, veille_w, off_w, active_h=8, veille_h=1):
    """Profil bureau : 220 j/an, heures actives + veille, éteint le reste."""
    a = active_h * DAYS_OFFICE
    v = veille_h * DAYS_OFFICE
    return [(active_w, a), (veille_w, v), (off_w, HOURS_YEAR - a - v)]


EQUIPMENT = [
    # catégorie, équipement, quantité, profil [(W, h/an)], source courte, confiance
    ("Postes de travail", "Lenovo ThinkPad T14 Gen 5 (Intel)", 7,
     office(10, 1.2, 0.4), "Notebookcheck (idle 5,1 W, charge 37,5 W) ; ENERGY STAR L14 Gen 5 (veille/arrêt) ; "
     "contrôle : TEC Lenovo 21,4 kWh/an", "moyenne"),
    ("Postes de travail", "Dell Precision 3591", 3,
     office(30, 1.1, 0.5), "TouchIT (bureautique 25-45 W) ; ENERGY STAR ID 4431326 (veille 1,1 W, arrêt 0,5 W)", "moyenne"),
    ("Écrans", "Dell UltraSharp U2724D 27\"", 14,
     office(23.9, 0.5, 0.3), "Étiquette énergie UE, EPREL fiche 1591641 (marche SDR 23,9 W, veille 0,5 W, arrêt 0,3 W)", "haute"),
    ("Serveurs locaux", "Dell PowerEdge R660xs (inférence, 24/7)", 2,
     [(90, HOURS_YEAR)], "ENERGY STAR serveurs pd_id 2561331 (R660xs, idle SERT 84,9 W) + faible charge "
     "(0,3 requête/s)", "moyenne"),
    ("Serveurs locaux", "Dell PowerEdge R760xa + NVIDIA L40S (entraînement)", 1,
     [(650, 6 * 52), (210, HOURS_YEAR - 6 * 52)],
     "ENERGY STAR pd_id 2740459 (R760xa idle 153,8 W) ; NVIDIA L40S TDP 350 W, idle ~66 W ; "
     "6 h/semaine d'entraînement (leur tableur)", "moyenne"),
    ("Stockage local", "Synology RS1221+ (6 x 8 To)", 1,
     [(40, HOURS_YEAR)], "Synology (accès 49,9 W / hibernation 22,6 W, 8 disques) ajusté à 6 disques ; "
     "WD Red Plus 8 To (idle 3,4 W)", "moyenne"),
    ("Réseau", "Fortinet FortiGate 60F", 1,
     [(10.17, HOURS_YEAR)], "Fiche Fortinet FG-60F (moyenne 10,17 W)", "haute"),
    ("Réseau", "UniFi Switch Pro 24 PoE", 1,
     [(29.5, HOURS_YEAR)], "Ubiquiti techspecs (max 50 W hors PoE) ; estimation 27,5 W + 2 W de pertes PoE",
     "faible"),
    ("Réseau", "UniFi U6 Pro (alimentées en PoE)", 2,
     [(9, HOURS_YEAR)], "Ubiquiti techspecs (max 13 W) ; typique estimé 9 W", "faible"),
    ("Alimentation secourue", "APC Smart-UPS SMT3000RMI2UC (pertes)", 1,
     [(15, HOURS_YEAR)], "Datasheet APC (348 BTU/h à pleine charge) ; ENERGY STAR SMT3000RM2UC "
     "(98,9 % à 25 % de charge) ; ~0,5 kW de charge", "moyenne"),
    ("Imprimante", "Brother MFC-L3760CDW", 1,
     office(119, 0.6, 0.04, active_h=1, veille_h=8),
     "Brother (impression 560 W, prêt 70 W, veille profonde 0,6 W) : heure active = 10 % impression + "
     "90 % prêt ; contrôle : TEC ENERGY STAR 21,3 kWh/an", "haute"),
]


def main():
    rows = []
    for cat, name, qty, profile, source, conf in EQUIPMENT:
        unit_kwh = sum(w * h for w, h in profile) / 1000
        hours_on = sum(h for w, h in profile if w > 2)
        avg_w = unit_kwh * 1000 / HOURS_YEAR
        rows.append({
            "categorie": cat, "equipement": name, "quantite": qty,
            "profil": " + ".join(f"{w:g} W x {h:g} h" for w, h in profile),
            "puissance_moyenne_annuelle_w": round(avg_w, 1),
            "heures_allumees_an": hours_on,
            "kwh_unitaire_an": round(unit_kwh, 1),
            "kwh_an": round(unit_kwh * qty, 1),
            "source": source, "confiance": conf,
        })
    df = pd.DataFrame(rows)
    total = df["kwh_an"].sum()
    df["part"] = df["kwh_an"] / total
    df["eur_ht_an"] = (df["kwh_an"] * PRICE_HT).round(0)
    df["eur_ttc_an"] = (df["kwh_an"] * PRICE_TTC).round(0)
    df["kgco2e_an"] = (df["kwh_an"] * FACTOR).round(1)
    df.to_csv(OUT / "infra_consommation.csv", index=False, encoding="utf-8-sig")

    by_cat = df.groupby("categorie", sort=False)[["quantite", "kwh_an", "eur_ht_an", "eur_ttc_an",
                                                  "kgco2e_an"]].sum()
    by_cat["part"] = by_cat["kwh_an"] / total
    by_cat = by_cat.sort_values("kwh_an", ascending=False)
    by_cat.to_csv(OUT / "infra_par_categorie.csv", encoding="utf-8-sig")

    # Actions chiffrées
    gpu = df.loc[df["equipement"].str.startswith("Dell PowerEdge R760xa"), "kwh_an"].item()
    gpu_scheduled = (650 * 6 * 52 + 12 * (HOURS_YEAR - 6 * 52)) / 1000  # éteint hors entraînement, iDRAC ~12 W
    inference_one = df.loc[df["equipement"].str.startswith("Dell PowerEdge R660xs"), "kwh_unitaire_an"].item()
    nas_hib = (40 * (8760 - 14 * 365) + 22.6 * 14 * 365) / 1000
    screens = 23.9 * 8 * DAYS_OFFICE / 1000 + 0.5 * DAYS_OFFICE / 1000 + 0.3 * (HOURS_YEAR - 9 * DAYS_OFFICE) / 1000
    actions = pd.DataFrame([
        {"action": "A1. Supprimer le serveur GPU R760xa (entraînement sur les postes ML : model_32 s'entraîne "
                   "en quelques minutes sur CPU)",
         "kwh_economises": gpu + 0.03 * gpu},  # + pertes onduleur évitées (~3 %)
        {"action": "A1 bis. À défaut, éteindre le R760xa hors des 6 h/semaine d'entraînement (Wake-on-LAN / iDRAC)",
         "kwh_economises": gpu - gpu_scheduled},
        {"action": "A2. Un seul serveur d'inférence actif (le second en secours à froid) : la charge moyenne est "
                   "de 0,3 requête/s",
         "kwh_economises": inference_one},
        {"action": "A3. Hibernation des disques du NAS la nuit (14 h/j)", "kwh_economises": 40 * 8760 / 1000 - nas_hib},
        {"action": "A4. Un écran externe par personne (14 -> 10) ; leur schéma n'en justifie que 13",
         "kwh_economises": 4 * screens},
    ])
    actions["kwh_economises"] = actions["kwh_economises"].round(0)
    actions["eur_ht"] = (actions["kwh_economises"] * PRICE_HT).round(0)
    actions["eur_ttc"] = (actions["kwh_economises"] * PRICE_TTC).round(0)
    actions["kgco2e"] = (actions["kwh_economises"] * FACTOR).round(1)
    actions["part_du_total"] = (actions["kwh_economises"] / total).round(3)
    actions.to_csv(OUT / "infra_actions.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    plot = by_cat.sort_values("kwh_an")
    bars = ax.barh(plot.index, plot["kwh_an"], color="#2563eb")
    ax.bar_label(bars, labels=[f"{v:,.0f} kWh ({p:.0%})".replace(",", " ")
                               for v, p in zip(plot["kwh_an"], plot["part"])], padding=3, fontsize=8)
    ax.set_xlabel("kWh / an")
    ax.set_xlim(0, plot["kwh_an"].max() * 1.35)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"Consommation annuelle du parc AstroSort : {total:,.0f} kWh".replace(",", " "), fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "infra_par_categorie.png", dpi=150)

    print(df[["equipement", "quantite", "puissance_moyenne_annuelle_w", "kwh_an", "part"]].to_string(index=False))
    print(by_cat.to_string())
    print(f"TOTAL {total:.0f} kWh/an | {total * PRICE_HT:.0f} € HT | {total * PRICE_TTC:.0f} € TTC | "
          f"{total * FACTOR:.0f} kgCO2e (ADEME) | {total * FACTOR_RTE:.0f} kgCO2e (RTE direct)")
    print(f"Sensibilité climatisation salle serveur (PUE 1,56, Uptime Institute 2024) : "
          f"+{df[df['categorie'].isin(['Serveurs locaux', 'Stockage local', 'Alimentation secourue'])]['kwh_an'].sum() * 0.56:.0f} kWh")
    print(actions.to_string(index=False))


if __name__ == "__main__":
    main()
