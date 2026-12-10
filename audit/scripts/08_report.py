"""Génère le rapport d'audit Word (audit/Rapport_audit_AstroSort.docx).

Tous les chiffres sont lus dans audit/results/ : relancer ce script après
une nouvelle mesure suffit à mettre le rapport à jour.
"""
import re

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from common import ASTRO_LARGE, AUDIT_DIR, CLIENTS_PER_YEAR, OUT

FIG = OUT / "figures"
NAVY = RGBColor(0x0F, 0x2A, 0x4A)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
MUTED = RGBColor(0x47, 0x55, 0x69)
HEAD_FILL = "1E3A5F"
ZEBRA = "F1F5F9"
ORDER = ["model_128_large", "model_128", "model_64", "model_32"]


# --------------------------------------------------------------------------- format
def num(x, nd=0):
    s = f"{x:,.{nd}f}".replace(",", " ").replace(".", ",")
    return s.replace(" ", " ")


def pct(x, nd=1):
    return num(x * 100, nd) + " %"


def sci(x, nd=2):
    """Notation scientifique à la française : 1,55 × 10⁻⁶."""
    if x == 0:
        return "0"
    mant, exp = f"{x:.{nd}e}".split("e")
    sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
    return f"{mant.replace('.', ',')} × 10{str(int(exp)).translate(sup)}"


# --------------------------------------------------------------------------- docx
doc = Document()


def setup():
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.12
    for name, size, color, before, after in [("Title", 26, NAVY, 0, 6), ("Heading 1", 16, NAVY, 18, 6),
                                             ("Heading 2", 12.5, BLUE, 12, 4), ("Heading 3", 11, NAVY, 8, 3)]:
        st = styles[name]
        st.font.name = "Calibri"
        rfonts = st.element.rPr.rFonts if st.element.rPr is not None else None
        if rfonts is not None:
            for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                rfonts.attrib.pop(qn(attr), None)
            rfonts.set(qn("w:ascii"), "Calibri")
            rfonts.set(qn("w:hAnsi"), "Calibri")
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = color
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        styles[name].font.name = "Calibri"
        styles[name].font.size = Pt(10.5)
        styles[name].paragraph_format.space_after = Pt(2)
    # pied de page : numéro de page
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run("Audit AstroSort AI · groupe RoadSense · page ")
    r.font.size = Pt(8)
    r.font.color.rgb = MUTED
    field(footer, "PAGE", size=8)


def field(paragraph, instr, size=None):
    run = paragraph.add_run()
    if size:
        run.font.size = Pt(size)
        run.font.color.rgb = MUTED
    for tag, attrs, text in [("w:fldChar", {"w:fldCharType": "begin"}, None),
                             ("w:instrText", {"xml:space": "preserve"}, f" {instr} "),
                             ("w:fldChar", {"w:fldCharType": "separate"}, None),
                             ("w:t", {}, "1"),
                             ("w:fldChar", {"w:fldCharType": "end"}, None)]:
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        if text:
            el.text = text
        run._r.append(el)


def rich(paragraph, text, size=None, color=None):
    """Texte avec **gras** et `code`."""
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not part:
            continue
        if part.startswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
        else:
            run = paragraph.add_run(part)
        if size:
            run.font.size = Pt(size)
        if color:
            run.font.color.rgb = color
    return paragraph


def p(text, **kw):
    return rich(doc.add_paragraph(), text, **kw)


def h(text, level):
    return doc.add_heading(text, level)


def bullets(items, style="List Bullet"):
    for it in items:
        rich(doc.add_paragraph(style=style), it)


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def table(headers, rows, widths, size=8.5, bold_last=False, align=None):
    """headers=None : tableau sans ligne d'en-tête (première colonne en gras)."""
    t = doc.add_table(rows=1 if headers else 0, cols=len(widths))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, text in enumerate(headers or []):
        c = t.rows[0].cells[i]
        shade(c, HEAD_FILL)
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        r = c.paragraphs[0].add_run(text)
        r.bold = True
        r.font.size = Pt(size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, text in enumerate(row):
            par = cells[i].paragraphs[0]
            par.paragraph_format.space_after = Pt(0)
            rich(par, str(text), size=size)
            if align and align[i] == "r":
                par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            if (bold_last and ri == len(rows) - 1) or (headers is None and i == 0):
                for run in par.runs:
                    run.bold = True
            if ri % 2 == 1:
                shade(cells[i], ZEBRA)
    keep_together = len(t.rows) <= 14
    for ri, row in enumerate(t.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        cant.set(qn("w:val"), "true")
        tr_pr.append(cant)
        if keep_together and ri < len(t.rows) - 1:
            for c in row.cells:
                for par in c.paragraphs:
                    par.paragraph_format.keep_with_next = True
    for row in t.rows:
        # répète l'en-tête si le tableau passe sur deux pages
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    if headers:
        tr_pr = t.rows[0]._tr.get_or_add_trPr()
        hdr = OxmlElement("w:tblHeader")
        hdr.set(qn("w:val"), "true")
        tr_pr.append(hdr)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(path, width_cm, caption):
    doc.add_picture(str(path), width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(8.5)
    r.font.color.rgb = MUTED


def callout(text, fill="EFF6FF"):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    c.width = Cm(16.6)
    shade(c, fill)
    c.paragraphs[0].paragraph_format.space_after = Pt(0)
    for i, line in enumerate(text.split("\n")):
        par = c.paragraphs[0] if i == 0 else c.add_paragraph()
        par.paragraph_format.space_after = Pt(2)
        rich(par, line, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# --------------------------------------------------------------------------- data
theirs = pd.read_csv(ASTRO_LARGE / "results" / "training_results.csv").set_index("model")
replay = pd.read_csv(OUT / "replay" / "training_results.csv").set_index("model")
opt = pd.read_csv(OUT / "optimized_training_results.csv").set_index("model")


def split_modes(path):
    if not path.exists():
        return None, None
    df = pd.read_csv(path)
    site = df[df["mode"].str.startswith("site")].set_index("model")
    batch = df[df["mode"].str.startswith("lots")].set_index("model")
    return site, batch


ev_o, ev_o_batch = split_modes(OUT / "evaluation_original.csv")
ev_r, ev_r_batch = split_modes(OUT / "evaluation_retrained.csv")
ev_opt, ev_opt_batch = split_modes(OUT / "evaluation_opt.csv")
direct = pd.read_csv(OUT / "direct_call_original.csv").set_index("model") \
    if (OUT / "direct_call_original.csv").exists() else None
_gains = [ev_o.loc[m, "kwh_per_prediction"] / ev_o_batch.loc[m, "kwh_per_prediction"]
          for m in ("model_128_large", "model_32")]
if direct is not None:
    _gains += [ev_o.loc[m, "kwh_per_prediction"] / direct.loc[m, "kwh_per_prediction"]
               for m in ("model_128_large", "model_32")]
RATIO_RANGE = f"{num(min(_gains))} à {num(max(_gains))}"
RATIO_TXT = f"{RATIO_RANGE} fois moins d'énergie par prédiction"
eco = pd.read_csv(OUT / "ecoindex.csv")
infra = pd.read_csv(OUT / "infra_consommation.csv")
infra_cat = pd.read_csv(OUT / "infra_par_categorie.csv").set_index("categorie")
actions = pd.read_csv(OUT / "infra_actions.csv")

CC_FACTOR = replay["emissions_kg_co2"].sum() / replay["energy_kwh"].sum()  # facteur CodeCarbon (kg/kWh)
INFRA_TOTAL = infra["kwh_an"].sum()
PRICE_HT, PRICE_TTC, ADEME = 0.20, 0.24, 0.052
eco_v1 = eco[eco["version"].str.startswith("V1")].iloc[0]
eco_v2 = eco[eco["version"].str.startswith("V2 (")].iloc[0]
eco_v2_pred = eco[eco["version"].str.startswith("V2 (")].iloc[1]
eco_best = eco[eco["version"].str.startswith("V2 opt")].iloc[-1]
L, S = "model_128_large", "model_32"


# --------------------------------------------------------------------------- pages
def cover():
    for _ in range(5):
        doc.add_paragraph()
    t = doc.add_paragraph(style="Title")
    t.add_run("Audit croisé — AstroSort AI")
    p("Numérique Durable (TI516B) · Projet 2026-2027 · Phase 2", size=13, color=BLUE)
    p("Constats, mesures et recommandations d'optimisation", size=12, color=MUTED)
    doc.add_paragraph()
    table(None, [
        ["Projet audité", "AstroSort AI : classification galaxie / étoile par CNN (images SDSS)"],
        ["Groupe auditeur", "RoadSense"],
        ["Version auditée", "ProjetNV2 (second envoi, avec tableur et schéma d'infrastructure)"],
        ["Date", "3 décembre 2026"],
        ["Hypothèse de volume", "10 000 000 de clients par an, 1 prédiction par client (énoncé)"],
    ], [4.5, 12.1], size=10)
    page_break()


def toc():
    h("Sommaire", 1)
    par = doc.add_paragraph()
    field(par, 'TOC \\o "1-2" \\h \\z \\u')
    page_break()


def summary():
    o_l, o_s = ev_o.loc[L], ev_o.loc[S]
    h("Synthèse", 1)
    p("AstroSort AI propose une API et un site de classification galaxie / étoile. Le projet est complet "
      "et bien documenté : code, modèles, résultats CodeCarbon, site fonctionnel, tableur et schéma "
      "d'infrastructure. Nous avons tout rejoué. Les mesures d'énergie d'AstroSort se reproduisent "
      "presque à l'identique. En revanche, plusieurs choix de conception coûtent cher en énergie "
      "sans gain de qualité.")
    h("Constats principaux", 2)
    bullets([
        f"**Le modèle mis en avant n'est pas le meilleur.** `{L}` (1,18 M paramètres, annoncé à "
        f"{pct(theirs.loc[L, 'validation_accuracy'], 2)}) obtient {pct(o_l['indep_accuracy'])} sur un jeu de test "
        f"indépendant que nous avons constitué. `{S}` (15 490 paramètres) obtient {pct(o_s['indep_accuracy'])}, "
        f"pour une énergie d'entraînement {num(theirs.loc[L, 'energy_kwh'] / theirs.loc[S, 'energy_kwh'])} fois plus faible.",
        f"**Les 99,13 % affichés sont une accuracy de validation, pas de test.** L'accuracy de test n'a jamais "
        f"été calculée. Leur propre script d'évaluation donne {pct(o_s['test_accuracy_eval_script'])} pour "
        f"`{S}`, à cause d'un redimensionnement différent de celui de l'entraînement.",
        f"**Les erreurs se concentrent sur les étoiles brillantes.** Sur les objets de magnitude r < 17, "
        f"`{L}` tombe à {pct(o_l['indep_acc_r_13.999_17'])} : les étoiles saturées, avec aigrettes, sont prises "
        "pour des galaxies.",
        f"**Une prédiction coûte surtout à cause du code du site, pas du modèle.** L'appel `model.predict()` "
        f"sur une seule image prend {num(o_l['ms_per_prediction'])} ms. Par lots, la même prédiction coûte "
        f"{num(o_l['kwh_per_prediction'] / ev_o_batch.loc[L, 'kwh_per_prediction'])} fois moins d'énergie avec "
        f"`{L}`, et {num(o_s['kwh_per_prediction'] / ev_o_batch.loc[S, 'kwh_per_prediction'])} fois moins avec `{S}`.",
        f"**L'infrastructure est surdimensionnée.** Le parc consomme environ **{num(INFRA_TOTAL)} kWh/an** "
        f"({num(INFRA_TOTAL * PRICE_HT)} € HT, {num(INFRA_TOTAL * ADEME)} kgCO2e). Les serveurs en "
        f"représentent {pct(infra_cat.loc['Serveurs locaux', 'part'], 0)}, alors que la charge moyenne est de "
        "0,3 requête par seconde et que les modèles s'entraînent en quelques minutes sur un ordinateur portable.",
        f"**Le site est léger, mais la V2 l'a alourdi.** EcoIndex {num(eco_v2['score'])}/100 ({eco_v2['grade']}), "
        f"contre {num(eco_v1['score'])} ({eco_v1['grade']}) pour la V1. Le schéma d'infrastructure (198 Ko) est "
        "téléchargé à chaque visite, même quand l'onglet Infrastructure n'est jamais ouvert.",
    ])
    h("Recommandations prioritaires", 2)
    a = actions.set_index("action")
    a1 = a.iloc[0]
    table(["#", "Recommandation", "Axe", "Gain attendu (mesuré ou calculé)"], [
        ["1", f"Passer `{S}` en modèle de production et abandonner `{L}`", "IA",
         f"Entraînement ÷ {num(theirs.loc[L, 'energy_kwh'] / theirs.loc[S, 'energy_kwh'])}, "
         f"modèle 14 Mo → 250 Ko, accuracy indépendante {pct(o_s['indep_accuracy'])} vs {pct(o_l['indep_accuracy'])}"],
        ["2", "Supprimer le serveur GPU (R760xa + L40S) : l'entraînement tient sur les postes ML", "Infra",
         f"{num(a1['kwh_economises'])} kWh/an, {num(a1['eur_ht'])} € HT/an, {num(a1['kgco2e'])} kgCO2e/an, "
         "plus l'empreinte de fabrication d'un serveur à 14 900 €"],
        ["3", "Remplacer `model.predict()` par un appel direct et traiter les lots des clients API", "IA / site",
         f"énergie par prédiction divisée par {RATIO_RANGE} (mesuré)"],
        ["4", "Corriger le prétraitement : une seule fonction pour l'entraînement, l'évaluation et le site", "IA",
         f"évaluation juste ({pct(o_s['test_accuracy'])} au lieu de {pct(o_s['test_accuracy_eval_script'])} pour `{S}`)"],
        ["5", "Arrêter l'entraînement plus tôt (patience 10 au lieu de 25) et garder les images en mémoire", "IA",
         f"−{pct(1 - opt.loc['model_32_opt', 'energy_kwh'] / replay.loc[S, 'energy_kwh'], 0)} d'énergie "
         f"d'entraînement pour `{S}` ; accuracy indépendante "
         f"{pct(ev_opt.loc['model_32_opt', 'indep_accuracy']) if ev_opt is not None else '-'} (mesuré)"],
        ["6", "Charger le schéma et les tableaux seulement à l'ouverture de leur onglet, compresser les réponses",
         "Site", f"EcoIndex {num(eco_v2['score'])} → {num(eco_best['score'])} ({eco_best['grade']})"],
    ], [0.7, 7.2, 1.6, 7.1])
    page_break()


def method():
    h("1. Périmètre et méthode", 1)
    h("Livrables reçus", 2)
    table(["Envoi", "Contenu", "Remarque"], [
        ["1. `nDpartie_2.zip`", "code, 4 modèles `.keras`, résultats et logs CodeCarbon, site V1, 10 images "
         "d'exemple", "pas de tableur, de schéma ni de présentation"],
        ["2. `samples.zip`", "les 10 mêmes images d'exemple", "identiques au premier envoi"],
        ["3. `ProjetNV2.zip`", "ajout du dossier `infrastructure/` (tableur 3 onglets, schéma PNG/SVG), "
         "`presentation_startup.md`, site V2 (5 onglets)", "**version auditée**"],
    ], [3.6, 8.5, 4.5])
    p("Le jeu de données n'est pas livré, seulement le script qui le télécharge. Nous l'avons retéléchargé "
      "avec leur script `download_dataset.py`, sans modification, sauf le nombre de connexions "
      "simultanées vers SkyServer (20 au lieu de 100). Nous avons obtenu 5 000 étoiles et 5 000 galaxies, "
      "soit 17,6 Mo.")
    h("Environnement de mesure", 2)
    table(["", "AstroSort (leurs mesures)", "Audit (nos mesures)"], [
        ["Machine", "PC fixe, Intel Core i5-13400F, RTX 5070", "PC portable, AMD Ryzen AI 7 350 (8 cœurs), 32 Go, RTX 5060 Laptop"],
        ["Logiciel", "Python 3.11, CodeCarbon 3.3.3", "Python 3.13, TensorFlow 2.22, Keras 3.15, CodeCarbon 3.3.3"],
        ["Calcul", "CPU (GPU utilisé à 2-4 %)", "CPU (TensorFlow n'utilise pas le GPU sous Windows)"],
        ["Mix électrique", "France (CodeCarbon)", f"France (CodeCarbon : {num(CC_FACTOR * 1000)} gCO2e/kWh)"],
    ], [3, 6.3, 7.3])
    h("Jeu de test indépendant", 2)
    p("Le découpage train/validation/test dépend de la liste exacte des images téléchargées. Or le "
      "téléchargement n'est pas déterministe : 2 de leurs 10 images d'exemple (`star_2`, `star_5`) ne font pas "
      "partie de nos 5 000 étoiles. Notre jeu de test contient donc des images qui ont servi à entraîner "
      "leurs modèles, et l'accuracy de leurs modèles sur ce test est surestimée.")
    p("Pour évaluer leurs modèles proprement, nous avons construit un **jeu de test indépendant** de "
      "750 galaxies et 750 étoiles. Il reprend la même requête SQL et les mêmes filtres "
      "(`PhotoPrimary`, `clean = 1`, 14 ≤ r ≤ 20), mais avec les objets de **fin** de catalogue "
      "(`ORDER BY objID DESC`). Ces objets ne peuvent pas être dans leur jeu d'entraînement, qui est pris en "
      "début de catalogue, et ils viennent d'autres zones du ciel. Les images sont récupérées avec leur "
      "fonction `download_image`.")
    h("Limites des mesures", 2)
    bullets([
        "Sans compteur matériel (pas de RAPL sous Windows), CodeCarbon **estime** la puissance du CPU à partir "
        "de sa charge. Il compte aussi la RAM à puissance fixe (20 W) et le GPU au repos (environ 20 W chez nous), "
        "même quand TensorFlow ne l'utilise pas.",
        "Une prédiction est mesurée sur un portable. Sur les serveurs Xeon prévus par AstroSort, l'énergie "
        "par prédiction serait différente, mais l'ordre de grandeur et les écarts entre méthodes restent valables.",
        f"Le rejeu de `{L}` (environ 2 h) a été arrêté : les 3 autres modèles reproduisant déjà leurs mesures, "
        "nous reprenons leur valeur CodeCarbon pour celui-ci (section 3.3).",
        "Chaque entraînement n'a été fait qu'une fois (graine 67). La meilleure époque varie d'une exécution "
        "à l'autre : les gains inférieurs à environ 10 % ne sont pas significatifs.",
    ])


def identity():
    o_l = ev_o.loc[L]
    h("2. Identité et service : cohérence d'ensemble", 1)
    p("Nous avons vérifié que le service annoncé (site, présentation, tableur) correspond à ce que le "
      "modèle et l'infrastructure font réellement.")
    table(["Constat", "Gravité", "Détail et preuve"], [
        ["Le modèle ne sait classer que des vignettes SDSS", "Majeur",
         "Il est entraîné sur des vignettes 128×128 px à 0,396″/px, centrées sur l'objet, en couleurs gri. Les "
         "observatoires et astronomes amateurs ciblés utilisent d'autres instruments. Aucune entrée hors domaine "
         "n'est rejetée : une image de bruit aléatoire de 3000×3000 px est classée **« Étoile » à 94,5 %**."],
        ["Les étiquettes viennent du catalogue SDSS lui-même", "Majeur",
         "La classe apprise est le champ `type` de `PhotoPrimary`, c'est-à-dire la classification photométrique "
         "déjà publiée gratuitement par SDSS pour chaque objet. Sur des données SDSS, le service n'apporte rien "
         "de nouveau. Sur d'autres relevés, sa valeur n'est pas démontrée."],
        ["Le chiffre phare est une accuracy de validation", "Majeur",
         f"« 99,13 % » (affiché comme « précision ») est l'accuracy de validation, qui sert aussi à choisir "
         f"l'époque. La colonne `test_accuracy` de `comparison_results.csv` est vide et "
         f"`evaluation_results.csv` n'existe pas. Sur notre test indépendant : {pct(o_l['indep_accuracy'])}."],
        ["Le modèle de production n'est pas le plus adapté", "Majeur",
         f"`{L}` (14 Mo) est le modèle par défaut du site et justifie un serveur GPU. `{S}` (250 Ko) fait mieux "
         "sur des zones du ciel nouvelles (section 3.2)."],
        ["Latence annoncée", "Mineur",
         f"Le site promet un résultat « en quelques millisecondes ». Nous mesurons {num(o_l['ms_per_prediction'])} ms "
         "par prédiction, et le site lui-même affiche 60 à 240 ms."],
        ["L'infrastructure ne correspond pas à la charge", "Majeur",
         "10 M prédictions/an représentent 0,3 requête/s en moyenne. Le parc prévoit pourtant 2 serveurs "
         "d'inférence et un serveur GPU (L40S 48 Go) allumés 24 h/24, ce dernier pour 6 h d'entraînement par "
         "semaine. Leurs modèles ont en fait été entraînés sur un PC fixe (i5-13400F + RTX 5070) qui ne figure "
         "pas dans l'inventaire."],
        ["Reproductibilité incomplète", "Moyen",
         "Le dataset n'est pas livré, ni le fichier `splits.csv`. Le téléchargement dépend des échecs réseau : "
         "2 de leurs images d'exemple n'apparaissent pas dans notre retéléchargement, pourtant sans échec. Les "
         "découpages ne peuvent donc pas être reproduits à l'identique."],
        ["Effectif et écrans", "Mineur",
         "10 employés pour 14 écrans. Leur schéma n'en justifie que 13 : 7 postes avec un écran, 3 stations ML "
         "avec deux écrans."],
        ["Lanceur intrusif", "Mineur",
         "`lancer_site.bat` arrête de force tout processus qui écoute sur le port 8000, y compris un autre service "
         "sans rapport. Il faut aussi extraire `samples.zip` à la main pour que la galerie du site fonctionne."],
    ], [4.2, 1.5, 10.9])


def model_section():
    h("3. Modèle d'IA", 1)
    # 3.1 accuracy
    h("3.1 Accuracy sur le jeu de test", 2)
    rows = []
    for m in ORDER:
        o = ev_o.loc[m]
        rows.append([f"`{m}`", num(theirs.loc[m, "parameters"]), pct(theirs.loc[m, "validation_accuracy"], 2),
                     pct(o["test_accuracy_eval_script"]), pct(o["test_accuracy"]), f"**{pct(o['indep_accuracy'])}**"])
    table(["Modèle livré", "Paramètres", "Validation (annoncée)", "Test : leur script",
           "Test : prétraitement d'entraînement", "Test indépendant"], rows,
          [3.3, 2, 2.6, 2.6, 3.2, 2.9], align="lrrrrr")
    figure(FIG / "report_accuracy.png", 15.5, "Figure 1. Accuracy des 4 modèles livrés selon le jeu d'évaluation.")
    o_s, o_l = ev_o.loc[S], ev_o.loc[L]
    bullets([
        f"**Leur script d'évaluation fausse le résultat.** `evaluate_models.py` redimensionne sans antialiasing "
        f"(`tf.image.resize`), alors que `train_models.py` utilise `antialias=True`. Pour `{S}`, qui réduit les "
        f"images de 128 à 32 px, l'accuracy passe ainsi de {pct(o_s['test_accuracy'])} à "
        f"{pct(o_s['test_accuracy_eval_script'])}. Le site utilise une troisième méthode (PIL Lanczos).",
        "La colonne « test, prétraitement d'entraînement » est surestimée pour leurs modèles : notre découpage "
        "n'est pas le leur (section 1). Les modèles que nous avons réentraînés n'ont pas ce biais (section 3.3).",
        f"**Sur le test indépendant, le classement s'inverse.** `{S}` ({pct(o_s['indep_accuracy'])}) passe devant "
        f"`{L}` ({pct(o_l['indep_accuracy'])}), avec 76 fois moins de paramètres. `model_128` reste nettement "
        "en dessous : 2 convolutions seulement sur des images de 128 px.",
    ])
    # 3.2 confusion
    h("3.2 Matrices de confusion et analyse des erreurs", 2)
    figure(FIG / "report_confusion_independent.png", 16.5,
           "Figure 2. Matrices de confusion sur le jeu de test indépendant (lignes : classe réelle).")
    p(f"`{L}` confond surtout des **étoiles prises pour des galaxies** ({int(o_l['indep_star_as_galaxy'])} cas, "
      f"contre {int(o_l['indep_galaxy_as_star'])} dans l'autre sens). `{S}` fait l'erreur inverse "
      f"({int(o_s['indep_galaxy_as_star'])} galaxies prises pour des étoiles, {int(o_s['indep_star_as_galaxy'])} "
      "étoiles prises pour des galaxies) : il manque probablement des galaxies compactes, que 32 px ne "
      "suffisent pas à distinguer d'un point.")
    figure(FIG / "report_magnitude.png", 12.5, "Figure 3. Accuracy selon la magnitude r (plus r est petit, plus l'objet est brillant).")
    p(f"Les erreurs de `{L}` se concentrent sur les **objets brillants** (r < 17), où son accuracy tombe à "
      f"{pct(o_l['indep_acc_r_13.999_17'])}. Une étoile brillante sature le capteur : elle apparaît étalée, avec "
      "un halo et des aigrettes de diffraction, donc ressemble à un objet étendu (figure 4). Ces objets sont "
      "minoritaires dans un tirage limité à 14 ≤ r ≤ 20, et rien dans leur pipeline n'équilibre les "
      "magnitudes. Le grand modèle, excellent sur les zones du ciel qu'il connaît, généralise moins bien sur "
      f"des zones nouvelles. `{S}`, plus simple, reste stable sur toutes les magnitudes.")
    figure(FIG / "report_errors.png", 14, f"Figure 4. Erreurs de {L} sur les objets les plus brillants du test indépendant.")
    p("Pistes : évaluer par tranche de magnitude, équilibrer les magnitudes à l'entraînement, et vérifier les "
      "étiquettes douteuses. La classification photométrique de SDSS est elle-même imparfaite près des "
      "limites de magnitude.")
    # 3.3 replay training
    h("3.3 Rejeu de l'entraînement sous CodeCarbon", 2)
    p("Nous avons relancé `train_models.py` sans changer une ligne : mêmes hyperparamètres, graine 67, "
      "découpage 70/15/15, tracker CodeCarbon autour de `model.fit()`. Seul le dossier de sortie change.")
    rows = []
    for m in ORDER:
        t = theirs.loc[m]
        if m not in replay.index:
            rows.append([f"`{m}`", f"{num(t['training_time_seconds'])} s", num(t["energy_kwh"], 4),
                         "non rejoué", "-", "-", "-"])
            continue
        r = replay.loc[m]
        rows.append([f"`{m}`", f"{num(t['training_time_seconds'])} s", num(t["energy_kwh"], 4),
                     f"{num(r['training_time_seconds'])} s ({int(r['epochs'])} ép.)", num(r["energy_kwh"], 4),
                     sci(r["emissions_kg_co2"]), pct(r["validation_accuracy"], 2)])
    done = [m for m in ORDER if m in replay.index]
    tot = replay.loc[done, "energy_kwh"].sum()
    rows.append([f"**Total des {len(done)} modèles rejoués**", f"{num(theirs.loc[done, 'training_time_seconds'].sum())} s",
                 num(theirs.loc[done, "energy_kwh"].sum(), 4), f"{num(replay.loc[done, 'training_time_seconds'].sum())} s",
                 num(tot, 4), sci(replay.loc[done, "emissions_kg_co2"].sum()), ""])
    table(["Modèle", "Durée AstroSort", "kWh AstroSort", "Durée audit", "kWh audit", "kgCO2e audit",
           "Validation audit"], rows, [3.6, 2.1, 2.1, 2.6, 1.9, 2.3, 2], bold_last=True, align="lrrrrrr")
    dev = (replay.loc[done, "energy_kwh"] / theirs.loc[done, "energy_kwh"] - 1)
    if L not in replay.index:
        p(f"Le rejeu de `{L}` (2 h 08 chez AstroSort) a été arrêté en cours de route. Les trois autres "
          f"modèles reproduisent leurs mesures entre {pct(dev.min(), 0)} et {pct(dev.max(), 0)}, sur une autre "
          f"machine. Pour `{L}`, nous reprenons donc leur valeur CodeCarbon ({num(theirs.loc[L, 'energy_kwh'], 3)} kWh, "
          f"{num(theirs.loc[L, 'emissions_g_co2'], 1)} gCO2e). L'évaluation de ce modèle (sections 3.1 et 3.2) "
          "porte sur leur fichier `.keras` livré.")
    if ev_r is not None:
        p("Accuracy des modèles réentraînés (leur test et notre test indépendant ne recoupent pas leur "
          "entraînement) : " + " ; ".join(
              f"`{m}` {pct(ev_r.loc[m, 'test_accuracy'])} en test, {pct(ev_r.loc[m, 'indep_accuracy'])} en test "
              "indépendant" for m in ORDER if m in ev_r.index) + ".")
    p(f"D'après leurs mesures, `{L}` représente à lui seul "
      f"{pct(theirs.loc[L, 'energy_kwh'] / theirs['energy_kwh'].sum(), 0)} de l'énergie des 4 entraînements, "
      f"pour {num((theirs.loc[L, 'validation_accuracy'] - theirs.loc[S, 'validation_accuracy']) * 100, 1)} point "
      f"de validation de plus que `{S}`. Environ un quart de l'énergie mesurée vient du GPU au repos, que "
      "TensorFlow n'utilise pas sous Windows (même chose chez AstroSort : 2-4 % d'utilisation).")
    weekly = replay.loc[L, "energy_kwh"] * 52 if L in replay.index else theirs.loc[L, "energy_kwh"] * 52
    p(f"Leur tableur prévoit un **réentraînement hebdomadaire**. Avec `{L}`, cela fait {num(weekly, 1)} kWh/an "
      f"sur un PC de bureau. Avec `{S}`, {num(replay.loc[S, 'energy_kwh'] * 52, 2)} kWh/an. Les données SDSS "
      "d'une release ne changent pas : il suffit de réentraîner quand de nouvelles données arrivent.")
    # 3.4 predictions
    h("3.4 Énergie et émissions des prédictions", 2)
    p("Nous mesurons sous CodeCarbon au moins 90 s de prédictions sur les 1 500 images de test, de trois façons :")
    bullets([
        "**comme le site** : ouverture PIL, redimensionnement Lanczos, `model.predict()` sur 1 image ;",
        "**appel direct** : même chemin, mais le modèle est appelé via une `tf.function` ;",
        "**par lots de 64** : le cas d'un client API qui envoie beaucoup d'images (observatoire).",
    ])
    rows = []
    for m in [L, S]:
        modes = [("site", ev_o.loc[m])]
        if direct is not None and m in direct.index:
            modes.append(("appel direct", direct.loc[m]))
        modes.append(("lots de 64", ev_o_batch.loc[m]))
        for mode, r in modes:
            rows.append([f"`{m}`", mode, num(r["ms_per_prediction"], 2), sci(r["kwh_per_prediction"]),
                         sci(r["kg_per_prediction"]), num(r["kwh_10M"], 3),
                         num(r["kg_10M"], 3) if r["kg_10M"] >= 0.01 else sci(r["kg_10M"])])
    table(["Modèle", "Mode", "ms / préd.", "kWh / préd.", "kgCO2e / préd.", "kWh pour 10 M", "kgCO2e pour 10 M"],
          rows, [3, 2.3, 1.7, 2.6, 2.6, 2.1, 2.3], align="llrrrrr")
    s_l = ev_o.loc[L]
    p(f"**Extrapolation à 10 M clients.** Avec le site tel quel et le modèle par défaut, les prédictions "
      f"consomment {num(s_l['kwh_10M'], 1)} kWh et émettent {num(s_l['kg_10M'], 2)} kgCO2e par an. L'option "
      f"« Comparer les 4 modèles » multiplie ce coût par 4 à chaque requête. Dans le mode « site », le temps "
      f"varie peu d'un modèle à l'autre ({num(ev_o['ms_per_prediction'].min())} à "
      f"{num(ev_o['ms_per_prediction'].max())} ms) alors que leur taille varie d'un facteur 76 : c'est la "
      "surcharge de `model.predict()` (création d'un pipeline de données à chaque appel) qui domine, pas le "
      "calcul du réseau."
      + ("" if direct is None else
         f" Le simple appel direct, sans rien changer d'autre, divise l'énergie par prédiction par "
         f"{num(ev_o.loc[L, 'kwh_per_prediction'] / direct.loc[L, 'kwh_per_prediction'])} pour `{L}` et par "
         f"{num(ev_o.loc[S, 'kwh_per_prediction'] / direct.loc[S, 'kwh_per_prediction'])} pour `{S}` ; "
         f"le traitement par lots, par {num(ev_o.loc[L, 'kwh_per_prediction'] / ev_o_batch.loc[L, 'kwh_per_prediction'])} "
         f"et {num(ev_o.loc[S, 'kwh_per_prediction'] / ev_o_batch.loc[S, 'kwh_per_prediction'])}."))
    p(f"**Ordre de grandeur.** Même non optimisées, les prédictions pèsent peu face au fonctionnement "
      f"permanent des deux serveurs d'inférence : environ {num(infra.loc[infra['equipement'].str.startswith('Dell PowerEdge R660xs'), 'kwh_an'].item())} kWh/an "
      "à vide (section 5). Le levier principal est donc le dimensionnement des serveurs, plus que le modèle.")
    p(f"Bilan modèle pour un an (CodeCarbon, {num(CC_FACTOR * 1000)} gCO2e/kWh) : un entraînement de `{L}` "
      f"({num(replay.loc[L, 'energy_kwh'] if L in replay.index else theirs.loc[L, 'energy_kwh'], 3)} kWh"
      f"{'' if L in replay.index else ', valeur AstroSort'}) "
      f"plus 10 M prédictions ({num(s_l['kwh_10M'], 1)} kWh), soit "
      f"{num((replay.loc[L, 'energy_kwh'] if L in replay.index else theirs.loc[L, 'energy_kwh']) + s_l['kwh_10M'], 1)} kWh. "
      f"Avec `{S}` en appel direct, on descend à "
      f"{num(replay.loc[S, 'energy_kwh'] + (direct.loc[S, 'kwh_10M'] if direct is not None else ev_o_batch.loc[S, 'kwh_10M']), 2)} kWh.")
    # 3.5 improvements
    h("3.5 Améliorations proposées et mesurées", 2)
    p("Nous avons entraîné deux variantes de `model_32` sur le même découpage, la même graine et la même "
      "augmentation (`04_train_optimized.py`) :")
    rows = [[f"`{S}` (leur code, rejeu)", int(replay.loc[S, "epochs"]), f"{num(replay.loc[S, 'training_time_seconds'])} s",
             num(replay.loc[S, "energy_kwh"] * 1000, 2), pct(replay.loc[S, "validation_accuracy"], 2),
             pct(ev_r.loc[S, "test_accuracy"]) if ev_r is not None and S in ev_r.index else "-",
             pct(ev_r.loc[S, "indep_accuracy"]) if ev_r is not None and S in ev_r.index else "-"]]
    for m in opt.index:
        e = ev_opt.loc[m] if ev_opt is not None and m in ev_opt.index else None
        rows.append([f"`{m}`", int(opt.loc[m, "epochs"]), f"{num(opt.loc[m, 'training_time_seconds'])} s",
                     num(opt.loc[m, "energy_kwh"] * 1000, 2), pct(opt.loc[m, "validation_accuracy"], 2),
                     pct(e["test_accuracy"]) if e is not None else "-", pct(e["indep_accuracy"]) if e is not None else "-"])
    table(["Variante", "Époques", "Durée", "Wh", "Validation", "Test", "Test indép."], rows,
          [4.6, 1.6, 1.8, 1.6, 2.2, 2.2, 2.4], align="lrrrrrr")
    bullets([
        "`model_32_opt` : images réduites à 32 px **une seule fois** et gardées en mémoire. Leur pipeline relit "
        "et redimensionne chaque JPEG 128 px à chaque époque. L'EarlyStopping passe aussi à une patience de "
        "10 au lieu de 25.",
        "`model_32_bn` : `model_32_opt` + BatchNormalization avec un momentum de 0,9. Avec le momentum par défaut "
        "(0,99), notre premier essai restait à 50 % en validation : les images SDSS sont presque noires (pixel "
        "moyen 0,019), donc la variance des activations est minuscule, et la moyenne mobile met des centaines "
        "de pas à quitter sa valeur initiale.",
        "Un premier réglage plus agressif (lots de 128, patience 8, baisse du taux d'apprentissage) arrêtait "
        "l'entraînement trop tôt : 89,9 % en validation. Nous l'avons écarté (log conservé).",
    ])
    if ev_opt is not None and "model_32_opt" in ev_opt.index:
        o = ev_opt.loc["model_32_opt"]
        p(f"**Résultat.** `model_32_opt` consomme {pct(1 - opt.loc['model_32_opt', 'energy_kwh'] / replay.loc[S, 'energy_kwh'], 0)} "
          f"d'énergie en moins que le rejeu de `{S}`, et "
          f"{num(theirs.loc[L, 'energy_kwh'] / opt.loc['model_32_opt', 'energy_kwh'])} fois moins que `{L}`. Il "
          f"obtient {pct(o['test_accuracy'])} en test et **{pct(o['indep_accuracy'])} sur le test indépendant** : "
          "c'est le meilleur score mesuré dans cet audit. Le gain vient surtout de l'arrêt plus précoce. Le cache "
          "des images ne réduit la durée d'une époque que d'environ "
          f"{pct(1 - (opt.loc['model_32_opt', 'training_time_seconds'] / opt.loc['model_32_opt', 'epochs']) / (replay.loc[S, 'training_time_seconds'] / replay.loc[S, 'epochs']), 0)}"
          ", car à 32 px le calcul est déjà très léger.")
    figure(FIG / "report_training_energy.png", 16, "Figure 5. Énergie d'un entraînement complet, échelle logarithmique.")
    h("Recommandations pour le modèle", 3)
    table(["Action", "Effet attendu et justification"], [
        [f"Production sur `{S}`", f"Entraînement ÷ {num(theirs.loc[L, 'energy_kwh'] / theirs.loc[S, 'energy_kwh'])}, "
         "fichier 14 Mo → 250 Ko, aucun GPU nécessaire. Meilleure généralisation mesurée sur le test indépendant."],
        ["Patience 10 au lieu de 25", f"Leur `{S}` s'arrête à l'époque 99 pour un meilleur modèle à l'époque 74 : "
         "un quart des époques ne sert à rien. Même constat pour les autres modèles."],
        ["Prétraitement en cache", "Le décodage JPEG et le redimensionnement sont faits une fois au lieu de 100. "
         "On peut aussi stocker directement le dataset en 32 px."],
        ["Une seule fonction de prétraitement", "Elle doit être partagée par l'entraînement, l'évaluation et le "
         "site, pour que l'accuracy annoncée soit celle qui est servie (écart mesuré sur `model_32` : "
         f"{num((ev_o.loc[S, 'test_accuracy'] - ev_o.loc[S, 'test_accuracy_eval_script']) * 100, 1)} points)."],
        ["Appel direct et lots en inférence", "Supprime la surcharge de `model.predict()` (mesuré : "
         f"{RATIO_TXT}). Quantifier en int8 (TFLite) réduirait encore taille et calcul, au prix d'une "
         "vérification de l'accuracy."],
        ["Utiliser vraiment le GPU, ou pas de GPU", "Un GPU allumé mais inutilisé représente environ 24 % de "
         "l'énergie mesurée. Il faut soit entraîner sur GPU (TensorFlow via WSL2), soit sur une machine sans GPU dédié."],
        ["Rejeter les entrées hors domaine", "Vérifier la taille et l'échelle de l'image, et fixer un seuil de "
         "confiance. Aujourd'hui, du bruit aléatoire est classé étoile à 94,5 %."],
        ["Réentraîner seulement sur données nouvelles", "Le réentraînement hebdomadaire prévu n'apporte rien sur "
         "un catalogue figé."],
    ], [4.4, 12.2])


def website():
    h("4. Site web", 1)
    h("4.1 Vérification du fonctionnement", 2)
    p("Le site V2 a été lancé en local (`web/app.py`, FastAPI) et testé dans un navigateur et par l'API.")
    table(["Test", "Résultat"], [
        ["Lancement, 5 onglets, tableau des modèles, inventaire, schéma", "OK"],
        ["Prédiction sur les 10 images d'exemple, 4 modèles", f"OK. `{L}` : 8/10 (2 étoiles classées galaxies, "
         "à 89 % et 95 %). `model_32` : 8/10. `model_64` : 8/10. `model_128` : 7/10."],
        ["Image invalide (texte encodé en base64)", "OK : erreur 400 avec un message clair"],
        ["Nom de modèle inconnu", "**Erreur 500** : `KeyError` dans `run_prediction` (ligne 60). La vérification "
         "existe dans `get_model`, mais elle est faite trop tard."],
        ["Fichier de 46 Mo (PNG 3000×3000 de bruit)", "Accepté sans limite de taille, et classé « Étoile » à 94,5 %"],
        ["Accès à un fichier hors du dossier `samples/`", "OK : refusé (404)"],
        ["Galerie d'exemples", "Vide tant que `samples.zip` n'est pas extrait à la main"],
    ], [6.5, 10.1])
    h("4.2 EcoIndex", 2)
    p("ecoindex.fr n'analyse que des URL publiques, et le site tourne en local. Nous avons donc mesuré dans le "
      "navigateur les trois grandeurs de l'EcoIndex : éléments du DOM, requêtes et poids transféré. Le score "
      "est calculé avec la bibliothèque officielle `ecoindex-compute` 5.9.0 (GreenIT.fr / CNUMR). Les 5 onglets "
      "sont des sections d'une **seule page** : tout est chargé à la première visite.")
    rows = [[r["version"], r["page"], num(r["dom"]), num(r["requests"]), num(r["size_kb"], 1),
             f"**{num(r['score'])} ({r['grade']})**", num(r["ges_g"], 2), num(r["water_cl"], 2)]
            for _, r in eco.iterrows()]
    table(["Version", "État mesuré", "DOM", "Req.", "Ko", "Score", "gCO2e", "cl d'eau"], rows,
          [2.7, 5.5, 1.1, 1, 1.3, 1.8, 1.4, 1.8], size=8, align="llrrrrrr")
    figure(FIG / "report_ecoindex.png", 14.5, "Figure 6. Score EcoIndex mesuré, puis estimé après les optimisations proposées.")
    p(f"La V2 passe de {num(eco_v1['score'])} ({eco_v1['grade']}) à {num(eco_v2['score'])} ({eco_v2['grade']}). "
      f"Le poids passe de 35 à {num(eco_v2['size_kb'])} Ko, dont 198 Ko pour le schéma SVG "
      "d'infrastructure, chargé même si l'onglet n'est jamais ouvert. Le DOM passe de 135 à 431 éléments.")
    h("4.3 Améliorations proposées", 2)
    table(["Action", "Gain attendu"], [
        ["Charger le schéma seulement à l'ouverture de l'onglet Infrastructure (`loading=\"lazy\"` ou insertion en JS)",
         "−198 Ko (−77 % du poids) sur chaque visite qui ne l'ouvre pas"],
        ["Compresser les réponses (gzip ou brotli, `GZipMiddleware` de FastAPI)", "HTML 32 → 9 Ko, SVG 198 → 31 Ko"],
        ["Une vignette unique (sprite) pour les 10 exemples, tableaux chargés à la demande",
         "15 → 4 requêtes, DOM 431 → environ 330"],
        ["Séparer les onglets en pages distinctes", "Chaque page ne porte que son contenu : DOM et poids de la page d'accueil divisés"],
        ["Envoyer l'image en binaire (`multipart/form-data`) et la réduire côté navigateur à 128 px",
         "Le base64 ajoute 33 % au poids envoyé. Une photo de 4 Mo devient environ 15 Ko après réduction."],
        ["Désactiver « Comparer les 4 modèles » par défaut", "4 fois moins de calcul serveur par requête"],
        ["En-têtes de cache sur les images et le schéma", "Les visites suivantes ne retéléchargent rien"],
    ], [9.6, 7])
    h("4.4 Extrapolation et limites", 2)
    visits = CLIENTS_PER_YEAR
    p(f"Hypothèse : chacun des 10 M clients charge la page une fois et fait une prédiction, soit 10 M pages vues par "
      f"an. Avec l'EcoIndex mesuré ({num(eco_v2_pred['ges_g'], 2)} gCO2e et {num(eco_v2_pred['water_cl'], 2)} cl "
      f"d'eau par page après une prédiction), cela donne **{num(visits * eco_v2_pred['ges_g'] / 1e6, 1)} tCO2e** et "
      f"**{num(visits * eco_v2_pred['water_cl'] / 1e5, 0)} m³ d'eau par an**. Après les optimisations "
      f"({num(eco_best['ges_g'], 2)} g par page) : {num(visits * eco_best['ges_g'] / 1e6, 1)} tCO2e, soit "
      f"{num(visits * (eco_v2_pred['ges_g'] - eco_best['ges_g']) / 1e6, 1)} t de moins.")
    p("Limites de cette estimation :")
    bullets([
        "L'EcoIndex est un **modèle statistique** construit sur des sites publics. Il convertit trois grandeurs "
        "en impact moyen de cycle de vie : terminal, réseau, centre de données, fabrication comprise. Il ne mesure "
        "rien de spécifique à ce site, et son facteur ne dépend pas du mix électrique français.",
        "Il **ignore le calcul côté serveur** : l'inférence du CNN, le chargement des modèles et l'option 4 modèles.",
        "Il ignore l'**envoi** de l'image : une photo de plusieurs Mo pèse plus que toute la page.",
        "La mesure est faite en local, sans compression, réseau, CDN ni cache. Un visiteur qui revient ne "
        "retélécharge pas tout.",
        "Les clients API (observatoires, laboratoires) n'affichent jamais la page. Le nombre réel de pages vues "
        "est sans doute bien inférieur à 10 M, et les prédictions par client bien supérieures à 1.",
        "Le score dépend fortement du DOM (pondération ×3) : regrouper 5 onglets dans une page pénalise le "
        "score même si chaque onglet est léger.",
    ])


def infrastructure():
    h("5. Infrastructure", 1)
    h("5.1 Données et hypothèses", 2)
    p("Les quantités et les horaires viennent de leur tableur (onglets « Inventaire Parc IT » et « Horaires "
      "d'utilisation »). **Le tableur ne donne aucune puissance.** Nous avons donc recherché pour chaque "
      "équipement des valeurs publiées : fiche énergie UE (EPREL), base ENERGY STAR, résultats SPECpower, "
      "fiches constructeur et tests de consommation. Une puissance d'alimentation (PSU, adaptateur, onduleur) "
      "est une capacité, pas une consommation : nous ne l'avons jamais utilisée comme telle.")
    rows = [[r["equipement"], int(r["quantite"]), r["profil"].replace(" + ", "\n+ "), r["source"], r["confiance"]]
            for _, r in infra.iterrows()]
    table(["Équipement", "Qté", "Profil annuel (W × h)", "Source de la puissance", "Confiance"], rows,
          [3.6, 0.9, 3.4, 7.2, 1.5], size=7.5)
    p(f"Prix de l'électricité : **{num(PRICE_HT, 2)} €/kWh HT**, et {num(PRICE_TTC, 2)} €/kWh TTC. C'est le prix moyen "
      "tout compris du Tarif Bleu professionnel au 1er août 2026 (CRE, délibération 2026-147). Une entreprise "
      "récupère la TVA, donc le HT est le coût réel.")
    p(f"Facteur d'émission : **{num(ADEME * 1000)} gCO2e/kWh** (ADEME Base Empreinte, électricité 2024, mix moyen, "
      "consommation, ID 43642). Pour comparaison, RTE donne 20 gCO2e/kWh pour les seules émissions directes de "
      "2025.")
    h("5.2 Consommation, facture et émissions", 2)
    rows = []
    for cat, r in infra_cat.iterrows():
        rows.append([cat, int(r["quantite"]), num(r["kwh_an"]), pct(r["part"]), num(r["eur_ht_an"]),
                     num(r["eur_ttc_an"]), num(r["kgco2e_an"], 1)])
    rows.append(["**Total**", int(infra_cat["quantite"].sum()), num(INFRA_TOTAL), "100 %",
                 num(INFRA_TOTAL * PRICE_HT), num(INFRA_TOTAL * PRICE_TTC), num(INFRA_TOTAL * ADEME, 1)])
    table(["Catégorie", "Nb", "kWh / an", "Part", "€ HT / an", "€ TTC / an", "kgCO2e / an"], rows,
          [4.2, 1, 2.2, 1.8, 2.3, 2.3, 2.5], bold_last=True, align="lrrrrrr")
    figure(FIG / "infra_par_categorie.png", 14, "Figure 7. Consommation annuelle par catégorie d'équipement.")
    srv = infra.set_index("equipement")
    gpu_name = [e for e in srv.index if e.startswith("Dell PowerEdge R760xa")][0]
    inf_name = [e for e in srv.index if e.startswith("Dell PowerEdge R660xs")][0]
    p(f"Les **serveurs** représentent {pct(infra_cat.loc['Serveurs locaux', 'part'], 0)} de la consommation. "
      f"Le serveur GPU à lui seul consomme {num(srv.loc[gpu_name, 'kwh_an'])} kWh/an "
      f"({pct(srv.loc[gpu_name, 'part'], 0)}) : il est allumé 8 760 h pour 312 h d'entraînement, avec environ "
      f"210 W au repos (L40S comprise). Les deux serveurs d'inférence consomment {num(srv.loc[inf_name, 'kwh_an'])} kWh/an "
      "pour une charge moyenne de 0,3 requête par seconde. Les écrans viennent ensuite "
      f"({pct(infra_cat.loc['Écrans', 'part'], 0)}) : 14 écrans de classe F à 23,9 W.")
    p(f"Ce calcul ne compte **pas la climatisation** de la salle serveur, absente du tableur. Une baie qui "
      f"dégage en continu 0,5 kW doit être refroidie. Avec le PUE moyen des centres de données (1,56, Uptime "
      f"Institute 2024), il faudrait ajouter environ "
      f"{num(infra_cat.loc[['Serveurs locaux', 'Stockage local', 'Alimentation secourue'], 'kwh_an'].sum() * 0.56)} "
      "kWh/an. Une petite salle serveur est en général moins efficace qu'un centre de données.")
    h("5.3 Actions proposées", 2)
    rows = [[r["action"], num(r["kwh_economises"]), num(r["eur_ht"]), num(r["eur_ttc"]), num(r["kgco2e"], 1),
             pct(r["part_du_total"], 0)] for _, r in actions.iterrows()]
    table(["Action", "kWh / an", "€ HT", "€ TTC", "kgCO2e", "Part du total"], rows,
          [8.4, 1.6, 1.4, 1.5, 1.7, 2], align="lrrrrr")
    a1 = actions.iloc[0]
    h("Détail de l'action A1 : supprimer le serveur GPU", 3)
    p(f"Le R760xa consomme {num(srv.loc[gpu_name, 'kwh_an'])} kWh/an : 6 h/semaine à environ 650 W, plus "
      f"162 h/semaine au repos à environ 210 W. On évite aussi environ 3 % de pertes dans l'onduleur. "
      f"Économie : **{num(a1['kwh_economises'])} kWh/an**, soit {num(a1['eur_ht'])} € HT "
      f"({num(a1['eur_ttc'])} € TTC) et **{num(a1['kgco2e'], 1)} kgCO2e par an**. "
      f"C'est {pct(a1['part_du_total'], 0)} de la consommation du parc.")
    p(f"Ce serveur n'est pas nécessaire. Nous avons entraîné `{S}` en {num(replay.loc[S, 'training_time_seconds'])} s "
      f"sur un ordinateur portable, sans GPU. AstroSort a entraîné `{L}` en "
      f"{num(theirs.loc[L, 'training_time_seconds'] / 60)} min sur un PC de bureau, lui aussi sans réellement "
      "utiliser son GPU. Les 3 stations Dell Precision suffisent. Le plus gros gain n'apparaît d'ailleurs pas dans ce calcul : "
      "ne pas acheter un serveur à 14 900 € et une carte L40S, c'est éviter leur empreinte de fabrication, "
      "qui dépasse largement leur consommation annuelle.")
    p("Si le serveur est conservé (action A1 bis), il faut l'éteindre hors des fenêtres d'entraînement, par "
      "Wake-on-LAN ou par l'iDRAC. Cela économise déjà "
      f"{num(actions.iloc[1]['kwh_economises'])} kWh/an.")
    h("5.4 Remarques sur le tableur", 2)
    bullets([
        "Il manque la colonne puissance (W), pourtant nécessaire à toute estimation de consommation.",
        "Il manque la climatisation de la salle serveur, et le PC sur lequel les modèles ont vraiment été entraînés.",
        "Horaires : « 9 h-18 h » comptés 1 760 h/an pour les postes (8 h × 220 j) mais 1 980 h pour l'imprimante "
        "(9 h × 220 j). La règle de calcul n'est pas la même partout.",
        "Les sources sont des pages produit (prix, caractéristiques) : il faudrait aussi y mettre les fiches de "
        "consommation (EPREL, ENERGY STAR).",
    ])


def recommendations():
    h("6. Synthèse des recommandations", 1)
    table(["Priorité", "Recommandation", "Axe", "Effort"], [
        ["1", f"Production sur `{S}` ; retirer `{L}` du site et de l'offre", "IA", "faible"],
        ["1", "Supprimer le serveur GPU, entraîner sur les stations ML", "Infra", "faible"],
        ["1", "Afficher une accuracy de test, mesurée sur un jeu indépendant, et non la validation", "Service", "faible"],
        ["2", "Prétraitement unique partagé par l'entraînement, l'évaluation et le site", "IA", "faible"],
        ["2", "Appel direct du modèle, lots pour l'API, quantification int8", "IA", "moyen"],
        ["2", "Un seul serveur d'inférence actif, le second en secours à froid", "Infra", "faible"],
        ["2", "Schéma chargé à la demande, compression, sprite, image envoyée en binaire et réduite", "Site", "faible"],
        ["3", "Patience 10, données prétraitées en cache, réentraînement seulement sur données nouvelles", "IA", "faible"],
        ["3", "Rejet des images hors domaine, limite de taille, correction de l'erreur 500", "Site", "faible"],
        ["3", "Compléter le tableur : puissances, climatisation, horaires cohérents", "Infra", "faible"],
    ], [1.6, 10.6, 1.9, 2.5])


def annex():
    h("Annexe A. Reproduire l'audit", 1)
    p("Les scripts sont dans `audit/scripts/`. Ils importent le code d'AstroSort tel quel et écrivent dans "
      "`audit/results/`.")
    table(["Script", "Rôle"], [
        ["`01_download.py`", "retélécharge le dataset avec `download_dataset.py` (20 connexions)"],
        ["`01b_independent_test.py`", "construit le jeu de test indépendant (fin de catalogue)"],
        ["`02_replay_training.py`", "rejoue `train_models.py` sous CodeCarbon"],
        ["`03_evaluate.py`", "test, test indépendant, matrices de confusion, énergie des prédictions"],
        ["`03b_direct_call.py`", "énergie d'une prédiction avec appel direct du modèle"],
        ["`04_train_optimized.py`", "variantes optimisées de `model_32`"],
        ["`05_ecoindex.py`", "EcoIndex (bibliothèque officielle) à partir des mesures navigateur"],
        ["`06_infrastructure.py`", "consommation, facture, émissions et actions de l'infrastructure"],
        ["`07_figures.py`, `08_report.py`", "figures et ce rapport"],
        ["`run_all.sh`", "enchaîne les mesures une par une (jamais deux mesures CodeCarbon en parallèle)"],
    ], [5, 11.6])
    h("Annexe B. Sources", 1)
    bullets([
        "Énoncé du projet : TI516B Numérique Durable, Projet 2026-2027 (M. S. Benhelal).",
        "SDSS SkyServer DR17 (SQL Search) et DR18 (ImgCutout) : skyserver.sdss.org.",
        "CodeCarbon 3.3.3 : codecarbon.io ; EcoIndex : ecoindex.fr, bibliothèque `ecoindex-compute` 5.9.0.",
        "Prix de l'électricité : CRE, délibération 2026-147 du 15/07/2026, TRVE au 1er août 2026 "
        "(cre.fr/fileadmin/Documents/Deliberations/2026/260715_2026-147_TRVE.pdf).",
        "Facteur d'émission : ADEME Base Empreinte, « Électricité 2024, mix moyen, consommation », ID 43642 "
        "(data.ademe.fr) ; RTE, Bilan électrique 2025, émissions de GES.",
        "Écran Dell U2724D : EPREL, fiche 1591641 ; ENERGY STAR (pd_id 2508287).",
        "ThinkPad T14 Gen 5 : fiche Lenovo (TEC 21,4 kWh), Notebookcheck (test T14 Gen 5), ENERGY STAR (L14 Gen 5).",
        "Dell Precision 3591 : ENERGY STAR ID 4431326 ; test TouchIT (consommation mesurée).",
        "Dell PowerEdge R660xs et R760xa : base ENERGY STAR serveurs (pd_id 2561331 et 2740459) ; SPECpower "
        "(Dell HS5610, 2024) ; NVIDIA L40S, fiche technique (TDP 350 W).",
        "Synology RS1221+ : spécifications constructeur (49,89 W en accès, 22,64 W en hibernation).",
        "Fortinet FortiGate 60F : fiche technique FG-60F (10,17 W en moyenne).",
        "Ubiquiti USW-Pro-24-PoE et U6 Pro : techspecs.ui.com.",
        "APC SMT3000RMI2UC : datasheet (dissipation 348 BTU/h) ; ENERGY STAR SMT3000RM2UC (rendement).",
        "Brother MFC-L3760CDW : guide utilisateur Brother, spécifications de consommation ; ENERGY STAR "
        "MFC-L3765CDW (TEC 21,3 kWh/an).",
        "Uptime Institute, Global Data Center Survey 2024 (PUE moyen 1,56).",
    ])


def main():
    setup()
    cover()
    toc()
    summary()
    method()
    identity()
    model_section()
    website()
    infrastructure()
    recommendations()
    annex()
    out = AUDIT_DIR / "Rapport_audit_AstroSort.docx"
    doc.save(out)
    print(out)


if __name__ == "__main__":
    main()
