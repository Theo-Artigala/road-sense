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
NAME = {
    "model_128_large": "Grand modèle",
    "model_128": "Modèle 128 px",
    "model_64": "Modèle 64 px",
    "model_32": "Petit modèle",
    "model_32_opt": "Petit modèle optimisé",
    "model_32_bn": "Petit modèle + normalisation",
}
PARAM_RATIO = theirs.loc[L, "parameters"] / theirs.loc[S, "parameters"]
TRAIN_RATIO = theirs.loc[L, "energy_kwh"] / theirs.loc[S, "energy_kwh"]


def dur(s):
    if s < 120:
        return f"{num(s)} s"
    if s < 3600:
        return f"{num(s / 60)} min"
    hours = int(s // 3600)
    return f"{hours} h {round((s - hours * 3600) / 60):02d}"


def clean_action(text):
    for old, new in [(" (Wake-on-LAN / iDRAC)", ""), ("serveur GPU R760xa", "serveur GPU"),
                     ("le R760xa", "le serveur GPU"), ("model_32", "le petit modèle"),
                     ("sur CPU", "sans carte graphique"), ("postes ML", "stations de calcul"),
                     ("inférence", "prédiction"), ("->", "→")]:
        text = text.replace(old, new)
    return text


def eco_label(text):
    text = text.lstrip("/ ").strip()
    for old, new in [("+ compression gzip (HTML 32->9 Ko, JSON)", "+ compression des fichiers"),
                     ("+ 10 vignettes regroupées en 1 sprite, tableaux infra/modèles chargés à la demande",
                      "+ vignettes regroupées, tableaux chargés à la demande"),
                     ("chargement initial", "première visite")]:
        text = text.replace(old, new)
    return text


def cover():
    for _ in range(5):
        doc.add_paragraph()
    t = doc.add_paragraph(style="Title")
    t.add_run("Audit croisé — AstroSort AI")
    p("Numérique Durable (TI516B) · Projet 2026-2027 · Phase 2", size=13, color=BLUE)
    p("Constats, mesures et recommandations pour réduire l'impact environnemental", size=12, color=MUTED)
    doc.add_paragraph()
    table(None, [
        ["Projet audité", "AstroSort AI : une IA qui dit si une image du ciel montre une galaxie ou une étoile"],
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
    p("AstroSort AI vend un service qui dit, à partir d'une image du ciel, s'il s'agit d'une galaxie ou "
      "d'une étoile. Le projet est complet et bien documenté. Nous avons refait leurs mesures : elles sont "
      "fiables. En revanche, plusieurs choix consomment de l'énergie sans améliorer le service.")
    callout(f"**En bref :** un modèle {num(PARAM_RATIO)} fois plus petit que celui mis en avant donne de "
            "meilleurs résultats, et le serveur le plus gourmand du parc n'est pas nécessaire.")
    h("Constats principaux", 2)
    bullets([
        f"**Le modèle mis en avant n'est pas le meilleur.** Leur grand modèle annonce "
        f"{pct(theirs.loc[L, 'validation_accuracy'], 1)} de réussite, mais obtient {pct(o_l['indep_accuracy'])} "
        f"sur des images qu'il n'a jamais vues. Leur petit modèle, {num(PARAM_RATIO)} fois plus léger, fait mieux "
        f"({pct(o_s['indep_accuracy'])}) et son entraînement consomme {num(TRAIN_RATIO)} fois moins d'énergie.",
        f"**Le score affiché est trop optimiste.** Il est mesuré sur les images qui servent à régler le modèle "
        f"pendant l'entraînement, pas sur des images nouvelles. Leur propre outil d'évaluation donne même "
        f"{pct(o_s['test_accuracy_eval_script'])} pour le petit modèle, car il ne prépare pas les images comme "
        "pendant l'entraînement.",
        f"**Les étoiles très brillantes piègent le grand modèle.** Sur ces objets, son taux de réussite tombe à "
        f"{pct(o_l['indep_acc_r_13.999_17'])} : une étoile brillante apparaît comme une tache étalée et "
        "ressemble à une galaxie.",
        f"**Une prédiction coûte surtout à cause du code du site, pas de l'IA.** Le site traite chaque image "
        f"avec une fonction prévue pour de gros volumes, ce qui prend {num(o_l['ms_per_prediction'])} ms par "
        f"image. En appelant le modèle directement, ou en traitant les images par paquets, on consomme "
        f"{RATIO_RANGE} fois moins d'énergie.",
        f"**Le matériel est surdimensionné.** Le parc consomme environ **{num(INFRA_TOTAL)} kWh par an** "
        f"({num(INFRA_TOTAL * PRICE_HT)} € HT, {num(INFRA_TOTAL * ADEME)} kgCO2e). Les serveurs en représentent "
        f"{pct(infra_cat.loc['Serveurs locaux', 'part'], 0)}, alors que le service reçoit en moyenne une requête "
        "toutes les 3 secondes et que les modèles s'entraînent en quelques minutes sur un ordinateur portable.",
        f"**Le site est léger, mais la V2 l'a alourdi.** Score EcoIndex {num(eco_v2['score'])}/100 "
        f"({eco_v2['grade']}), contre {num(eco_v1['score'])} ({eco_v1['grade']}) pour la V1. Le schéma de "
        "l'infrastructure (198 Ko) est téléchargé à chaque visite, même si personne ne l'ouvre.",
    ])
    h("Recommandations prioritaires", 2)
    a1 = actions.iloc[0]
    table(["#", "Recommandation", "Axe", "Gain attendu (mesuré ou calculé)"], [
        ["1", "Mettre le petit modèle en production et retirer le grand", "IA",
         f"Entraînement {num(TRAIN_RATIO)} fois moins coûteux, fichier de 14 Mo → 250 Ko, meilleur résultat sur "
         f"des images nouvelles ({pct(o_s['indep_accuracy'])} contre {pct(o_l['indep_accuracy'])})"],
        ["2", "Supprimer le serveur GPU : l'entraînement tient sur les postes existants", "Infra",
         f"{num(a1['kwh_economises'])} kWh, {num(a1['eur_ht'])} € HT et {num(a1['kgco2e'])} kgCO2e par an, "
         "sans compter la fabrication d'un serveur à 14 900 €"],
        ["3", "Appeler le modèle directement et traiter les images par paquets", "IA / site",
         f"Énergie par prédiction divisée par {RATIO_RANGE} (mesuré)"],
        ["4", "Préparer les images de la même façon partout (entraînement, évaluation, site)", "IA",
         f"Score annoncé = score réel ({pct(o_s['test_accuracy'])} au lieu de "
         f"{pct(o_s['test_accuracy_eval_script'])} pour le petit modèle)"],
        ["5", "Arrêter l'entraînement dès qu'il ne progresse plus", "IA",
         f"−{pct(1 - opt.loc['model_32_opt', 'energy_kwh'] / replay.loc[S, 'energy_kwh'], 0)} d'énergie "
         f"d'entraînement, {pct(ev_opt.loc['model_32_opt', 'indep_accuracy'])} sur des images nouvelles (mesuré)"],
        ["6", "Ne charger le schéma et les tableaux du site que lorsqu'on ouvre leur onglet, compresser les fichiers",
         "Site", f"EcoIndex {num(eco_v2['score'])} → {num(eco_best['score'])} ({eco_best['grade']})"],
    ], [0.7, 7.2, 1.6, 7.1])
    page_break()


def method():
    h("1. Périmètre et méthode", 1)
    h("Vocabulaire", 2)
    bullets([
        "**Taux de réussite** (en anglais : accuracy) : part des images correctement classées.",
        "**Validation et test** : les images de validation servent à régler le modèle pendant l'entraînement ; "
        "les images de test ne sont jamais utilisées avant l'évaluation finale. Seul le test mesure la vraie "
        "qualité du modèle.",
        "**Test indépendant** : 1 500 images que nous avons téléchargées dans d'autres zones du ciel (voir plus bas).",
        "**kWh et gCO2e** : énergie consommée, et émissions de gaz à effet de serre exprimées en équivalent CO2.",
        "**CodeCarbon** : outil qui estime l'énergie consommée par un programme. **EcoIndex** : note de 0 à 100 "
        "de l'impact environnemental d'une page web.",
    ])
    h("Ce que nous avons reçu", 2)
    p("AstroSort nous a envoyé trois archives. La dernière, « ProjetNV2 », est celle que nous avons auditée. "
      "Elle contient le code, les 4 modèles entraînés, leurs mesures CodeCarbon, le site web V2, un tableur "
      "d'inventaire du matériel et un schéma de l'infrastructure. Les images d'entraînement ne sont pas "
      "fournies, seulement l'outil qui les télécharge depuis la base publique SDSS (Sloan Digital Sky Survey). "
      "Nous l'avons utilisé sans le modifier pour récupérer les mêmes 10 000 images (5 000 étoiles, "
      "5 000 galaxies).")
    h("Les 4 modèles d'AstroSort", 2)
    p("Ce sont des réseaux de neurones convolutifs (CNN), le type de modèle habituel pour reconnaître des "
      "images. Chaque modèle commence par réduire l'image à une certaine taille. Plus il a de paramètres, plus "
      "il est coûteux à entraîner et à utiliser.")
    table(["Nom dans ce rapport", "Nom chez AstroSort", "Taille d'image", "Paramètres", "Fichier"], [
        [NAME[m], m, f"{int(theirs.loc[m, 'resolution'])} × {int(theirs.loc[m, 'resolution'])} px",
         num(theirs.loc[m, "parameters"]),
         f"{num(theirs.loc[m, 'model_size_bytes'] / 1e6, 1)} Mo" if theirs.loc[m, "model_size_bytes"] > 1e6
         else f"{num(theirs.loc[m, 'model_size_bytes'] / 1e3)} Ko"]
        for m in ORDER], [4.2, 3.8, 2.8, 2.8, 3], align="llrrr")
    h("Nos mesures", 2)
    p("Nous avons mesuré l'énergie avec CodeCarbon, comme AstroSort, sur un ordinateur portable "
      "(AMD Ryzen AI 7, 32 Go de mémoire). AstroSort a utilisé un PC fixe (Intel Core i5, carte graphique "
      "RTX 5070). Dans les deux cas, les calculs ont tourné sur le processeur : la carte graphique n'était "
      f"presque pas utilisée. CodeCarbon compte {num(CC_FACTOR * 1000)} gCO2e par kWh, la valeur moyenne de "
      "l'électricité française.")
    h("Jeu de test indépendant", 2)
    p("Pour juger un modèle, il faut le tester sur des images qu'il n'a jamais vues. Nous ne pouvions pas être "
      "sûrs que nos images de test étaient bien les leurs : leur outil ne télécharge pas toujours exactement "
      "les mêmes images (2 de leurs 10 images d'exemple ne figurent pas dans notre téléchargement).")
    p("Nous avons donc téléchargé **1 500 nouvelles images** (750 galaxies, 750 étoiles) avec les mêmes "
      "critères de sélection, mais prises à l'autre bout du catalogue SDSS, donc dans d'autres zones du ciel. "
      "Aucun de leurs modèles n'a pu les voir pendant l'entraînement.")
    h("Limites des mesures", 2)
    bullets([
        "CodeCarbon **estime** la consommation à partir de l'activité du processeur : ce n'est pas un compteur "
        "électrique. Il compte aussi la mémoire et la carte graphique, même au repos.",
        "Les prédictions sont mesurées sur notre portable, pas sur les serveurs prévus par AstroSort. Les "
        "valeurs exactes changeraient, mais pas les ordres de grandeur ni les écarts entre méthodes.",
        "Nous n'avons pas refait l'entraînement du grand modèle (environ 2 h). Nos trois autres entraînements "
        "retrouvent leurs mesures, nous reprenons donc leur valeur pour celui-ci (section 3.3).",
        "Chaque entraînement n'a été fait qu'une fois : un écart de moins de 10 % n'est pas significatif.",
    ])


def identity():
    o_l = ev_o.loc[L]
    h("2. Identité et service : cohérence d'ensemble", 1)
    p("Nous avons vérifié que le service annoncé (site, présentation, tableur) correspond à ce que le "
      "modèle et l'infrastructure font réellement.")
    table(["Constat", "Gravité", "Détail et preuve"], [
        ["Le service ne marche que sur des images SDSS", "Majeur",
         "Le modèle a appris sur de petites images de la base SDSS, centrées sur l'objet. Les observatoires et "
         "astronomes amateurs visés utilisent d'autres instruments, qui donnent d'autres images. Le site accepte "
         "pourtant n'importe quelle image : une image de bruit aléatoire est classée **« Étoile » à 94,5 %**."],
        ["Le service n'apporte rien de nouveau sur SDSS", "Majeur",
         "Les réponses que le modèle apprend à reproduire sont les classifications déjà publiées gratuitement par "
         "SDSS pour chaque objet. Sur des images SDSS, le service refait ce qui existe ; sur d'autres images, son "
         "intérêt n'est pas démontré."],
        ["Le chiffre phare est trop optimiste", "Majeur",
         "« 99,13 % » est le score de validation, pas de test. Aucun test sur des images nouvelles n'a été fait. "
         f"Sur notre test indépendant, le même modèle obtient {pct(o_l['indep_accuracy'])}."],
        ["Le modèle par défaut n'est pas le plus adapté", "Majeur",
         "Le grand modèle (14 Mo) est utilisé par défaut sur le site et sert à justifier un serveur GPU. Le "
         "petit modèle (250 Ko) fait mieux sur des images nouvelles (section 3)."],
        ["Rapidité annoncée", "Mineur",
         f"Le site promet un résultat « en quelques millisecondes ». Nous mesurons {num(o_l['ms_per_prediction'])} ms "
         "par prédiction, et le site lui-même affiche 60 à 240 ms."],
        ["L'infrastructure ne correspond pas au besoin", "Majeur",
         "10 millions de prédictions par an, c'est en moyenne une requête toutes les 3 secondes. Le parc prévoit "
         "pourtant 2 serveurs de prédiction et un serveur GPU allumés jour et nuit, ce dernier pour 6 h "
         "d'entraînement par semaine. Et les modèles ont en réalité été entraînés sur un PC qui n'est pas dans "
         "l'inventaire."],
        ["Résultats difficiles à reproduire", "Moyen",
         "Les images et leur répartition entre entraînement et test ne sont pas fournies, et l'outil de "
         "téléchargement ne renvoie pas toujours les mêmes images."],
        ["Effectif et écrans", "Mineur",
         "10 employés pour 14 écrans. Leur schéma n'en justifie que 13 : 7 postes avec un écran, 3 stations de "
         "calcul avec deux écrans."],
        ["Lancement du site", "Mineur",
         "Le script de lancement ferme de force tout autre programme qui utilise le même port réseau (8000). "
         "Il faut aussi décompresser les images d'exemple à la main pour que la galerie s'affiche."],
    ], [4.2, 1.5, 10.9])


def model_section():
    o_s, o_l = ev_o.loc[S], ev_o.loc[L]
    h("3. Modèle d'IA", 1)
    # 3.1
    h("3.1 Taux de réussite des modèles", 2)
    rows = []
    for m in ORDER:
        o = ev_o.loc[m]
        rows.append([NAME[m], pct(theirs.loc[m, "validation_accuracy"], 2), pct(o["test_accuracy_eval_script"]),
                     pct(o["test_accuracy"]), f"**{pct(o['indep_accuracy'])}**"])
    table(["Modèle", "Annoncé (validation)", "Test avec leur outil d'évaluation",
           "Test, images préparées comme à l'entraînement", "Test indépendant"], rows,
          [3.6, 2.8, 3.4, 4, 2.8], align="lrrrr")
    figure(FIG / "report_accuracy.png", 15.5, "Figure 1. Taux de réussite des 4 modèles selon les images utilisées.")
    bullets([
        "**Leur outil d'évaluation pénalise le petit modèle.** Avant d'entrer dans le modèle, chaque image est "
        "réduite (de 128 à 32 pixels pour le petit modèle). L'entraînement fait cette réduction en lissant "
        "l'image, l'outil d'évaluation sans lissage. Le petit modèle reçoit alors des images différentes de celles "
        f"qu'il a apprises, et tombe de {pct(o_s['test_accuracy'])} à {pct(o_s['test_accuracy_eval_script'])}. "
        "Le site, lui, utilise encore une troisième méthode.",
        "La colonne « Test » est un peu optimiste pour leurs modèles : certaines de nos images de test ont pu "
        "servir à leur entraînement (section 1). C'est pour cela que nous avons construit le test indépendant.",
        f"**Sur des images nouvelles, le classement s'inverse.** Le petit modèle ({pct(o_s['indep_accuracy'])}) "
        f"passe devant le grand ({pct(o_l['indep_accuracy'])}), avec {num(PARAM_RATIO)} fois moins de paramètres. "
        "Le modèle 128 px reste loin derrière : il est trop simple pour des images de cette taille.",
    ])
    # 3.2
    h("3.2 Analyse des erreurs", 2)
    p("Une matrice de confusion compte, pour chaque vraie catégorie, combien d'images ont été classées galaxie "
      "ou étoile. Les cases foncées sur la diagonale sont les bonnes réponses.")
    figure(FIG / "report_confusion_independent.png", 16.5,
           "Figure 2. Matrices de confusion sur le test indépendant (lignes : vraie catégorie).")
    p(f"Le grand modèle se trompe surtout en prenant des **étoiles pour des galaxies** "
      f"({int(o_l['indep_star_as_galaxy'])} cas, contre {int(o_l['indep_galaxy_as_star'])} dans l'autre sens). "
      f"Le petit modèle fait l'erreur inverse ({int(o_s['indep_galaxy_as_star'])} galaxies prises pour des "
      f"étoiles, {int(o_s['indep_star_as_galaxy'])} étoiles prises pour des galaxies) : à 32 pixels, une galaxie "
      "très compacte ressemble à un simple point.")
    figure(FIG / "report_magnitude.png", 12.5,
           "Figure 3. Taux de réussite selon la luminosité de l'objet (magnitude : plus elle est petite, plus "
           "l'objet est brillant).")
    p(f"Les erreurs du grand modèle se concentrent sur les **objets très brillants**, où son taux de réussite "
      f"tombe à {pct(o_l['indep_acc_r_13.999_17'])}. Une étoile très brillante sature le capteur : elle apparaît "
      "étalée, avec un halo et des rayons lumineux, et ressemble donc à une galaxie (figure 4). Ces objets sont "
      "rares dans les images d'entraînement. Le grand modèle, excellent sur les zones du ciel qu'il connaît, "
      "s'adapte moins bien à des zones nouvelles. Le petit modèle, plus simple, reste stable quelle que soit la "
      "luminosité.")
    figure(FIG / "report_errors.png", 14, "Figure 4. Erreurs du grand modèle sur les objets les plus brillants.")
    p("Pistes : vérifier les résultats par niveau de luminosité, mettre assez d'objets brillants dans les "
      "images d'entraînement, et contrôler les classifications douteuses de SDSS, qui ne sont pas parfaites "
      "non plus.")
    # 3.3
    h("3.3 Énergie de l'entraînement", 2)
    p("Nous avons relancé leur programme d'entraînement sans rien modifier (mêmes réglages, même découpage "
      "des images), en mesurant l'énergie avec CodeCarbon.")
    rows = []
    for m in ORDER:
        t = theirs.loc[m]
        if m not in replay.index:
            rows.append([NAME[m], dur(t["training_time_seconds"]), num(t["energy_kwh"] * 1000, 1),
                         "non refait", "-", "-", "-"])
            continue
        r = replay.loc[m]
        rows.append([NAME[m], dur(t["training_time_seconds"]), num(t["energy_kwh"] * 1000, 1),
                     dur(r["training_time_seconds"]), num(r["energy_kwh"] * 1000, 1),
                     num(r["emissions_kg_co2"] * 1000, 2), pct(r["validation_accuracy"], 1)])
    table(["Modèle", "Durée AstroSort", "Énergie AstroSort (Wh)", "Durée audit", "Énergie audit (Wh)",
           "Émissions audit (gCO2e)", "Réussite (validation)"], rows,
          [3.0, 2.0, 2.4, 2.0, 2.3, 2.4, 2.5], align="lrrrrrr")
    done = [m for m in ORDER if m in replay.index]
    dev = replay.loc[done, "energy_kwh"] / theirs.loc[done, "energy_kwh"] - 1
    if L not in replay.index:
        p(f"Nous avons arrêté l'entraînement du grand modèle en cours ({dur(theirs.loc[L, 'training_time_seconds'])} "
          f"chez AstroSort). Nos trois autres mesures retrouvent les leurs, à {pct(dev.min(), 0)} / "
          f"+{pct(dev.max(), 0)} près, sur une machine différente : nous reprenons donc leur valeur pour le grand "
          f"modèle ({num(theirs.loc[L, 'energy_kwh'] * 1000, 1)} Wh, {num(theirs.loc[L, 'emissions_g_co2'], 1)} gCO2e). "
          "Les sections 3.1 et 3.2 évaluent le fichier qu'ils nous ont livré.")
    if ev_r is not None:
        p("Les modèles que nous avons réentraînés obtiennent les mêmes résultats que les leurs sur le test "
          "indépendant : " + " ; ".join(f"{NAME[m].lower()} {pct(ev_r.loc[m, 'indep_accuracy'])}"
                                         for m in ORDER if m in ev_r.index) + ".")
    p(f"D'après leurs mesures, le grand modèle représente à lui seul "
      f"{pct(theirs.loc[L, 'energy_kwh'] / theirs['energy_kwh'].sum(), 0)} de l'énergie des 4 entraînements, pour "
      f"{num((theirs.loc[L, 'validation_accuracy'] - theirs.loc[S, 'validation_accuracy']) * 100, 1)} point de "
      "réussite en plus en validation, et moins bien sur des images nouvelles. Environ un quart de l'énergie "
      "mesurée vient de la carte graphique, allumée mais inutilisée.")
    weekly = theirs.loc[L, "energy_kwh"] * 52
    p(f"Leur tableur prévoit de **réentraîner chaque semaine**. Avec le grand modèle, cela fait {num(weekly, 1)} kWh "
      f"par an ; avec le petit, {num(replay.loc[S, 'energy_kwh'] * 52, 2)} kWh. Or les images SDSS ne changent "
      "pas d'une semaine à l'autre : il suffit de réentraîner quand de nouvelles données arrivent.")
    # 3.4
    h("3.4 Énergie et émissions des prédictions", 2)
    p("Nous avons fait tourner des prédictions pendant au moins 90 secondes en mesurant l'énergie, de trois "
      "façons :")
    bullets([
        "**comme le site aujourd'hui** : une image à la fois, avec la fonction de prédiction générique de la "
        "bibliothèque d'IA, prévue pour de gros volumes ;",
        "**appel direct** : une image à la fois, mais en appelant le modèle directement, sans cette surcouche ;",
        "**par paquets de 64 images** : le cas d'un client qui envoie beaucoup d'images d'un coup, comme un "
        "observatoire.",
    ])
    rows = []
    for m in [L, S]:
        modes = [("comme le site", ev_o.loc[m])]
        if direct is not None and m in direct.index:
            modes.append(("appel direct", direct.loc[m]))
        modes.append(("par paquets", ev_o_batch.loc[m]))
        for mode, r in modes:
            rows.append([NAME[m], mode, num(r["ms_per_prediction"], 2), sci(r["kwh_per_prediction"]),
                         sci(r["kg_per_prediction"]), num(r["kwh_10M"], 2),
                         num(r["kg_10M"], 3) if r["kg_10M"] >= 0.01 else sci(r["kg_10M"])])
    table(["Modèle", "Méthode", "Temps par image (ms)", "kWh par prédiction", "kgCO2e par prédiction",
           "kWh pour 10 M", "kgCO2e pour 10 M"],
          rows, [2.6, 2.4, 1.9, 2.6, 2.6, 2.1, 2.4], align="llrrrrr")
    s_l = ev_o.loc[L]
    p(f"**Pour 10 millions de clients par an.** Avec le site actuel et le grand modèle, les prédictions "
      f"consomment {num(s_l['kwh_10M'], 1)} kWh et émettent {num(s_l['kg_10M'], 2)} kgCO2e par an. L'option "
      "« Comparer les 4 modèles » multiplie ce coût par 4.")
    p(f"Avec la méthode du site, le temps par image est presque le même pour tous les modèles "
      f"({num(ev_o['ms_per_prediction'].min())} à {num(ev_o['ms_per_prediction'].max())} ms), alors que leur "
      f"taille varie d'un facteur {num(PARAM_RATIO)} : c'est la surcouche de la fonction de prédiction qui coûte, "
      "pas le modèle."
      + ("" if direct is None else
         f" L'appel direct divise l'énergie par {num(ev_o.loc[L, 'kwh_per_prediction'] / direct.loc[L, 'kwh_per_prediction'])} "
         f"pour le grand modèle et par {num(ev_o.loc[S, 'kwh_per_prediction'] / direct.loc[S, 'kwh_per_prediction'])} "
         f"pour le petit ; les paquets, par {num(ev_o.loc[L, 'kwh_per_prediction'] / ev_o_batch.loc[L, 'kwh_per_prediction'])} "
         f"et {num(ev_o.loc[S, 'kwh_per_prediction'] / ev_o_batch.loc[S, 'kwh_per_prediction'])}."))
    inf_kwh = infra.loc[infra["equipement"].str.startswith("Dell PowerEdge R660xs"), "kwh_an"].item()
    p(f"**Ordre de grandeur.** Même sans optimisation, les prédictions pèsent peu à côté des deux serveurs de "
      f"prédiction allumés en permanence : environ {num(inf_kwh)} kWh par an (section 5). Le premier levier est "
      "donc le nombre de serveurs, plus que le modèle.")
    p(f"**Bilan du modèle sur un an** : un entraînement du grand modèle ({num(theirs.loc[L, 'energy_kwh'], 2)} kWh) "
      f"plus 10 millions de prédictions ({num(s_l['kwh_10M'], 1)} kWh), soit "
      f"{num(theirs.loc[L, 'energy_kwh'] + s_l['kwh_10M'], 1)} kWh. Avec le petit modèle appelé directement, on "
      f"descend à {num(replay.loc[S, 'energy_kwh'] + (direct.loc[S, 'kwh_10M'] if direct is not None else ev_o_batch.loc[S, 'kwh_10M']), 2)} kWh.")
    # 3.5
    h("3.5 Améliorations testées", 2)
    p("Nous avons entraîné deux versions améliorées du petit modèle, avec les mêmes images et les mêmes "
      "réglages de départ. Un « tour » (ou époque) est un passage complet sur toutes les images "
      "d'entraînement.")
    rows = [[f"{NAME[S]} (leur version)", int(replay.loc[S, "epochs"]), dur(replay.loc[S, "training_time_seconds"]),
             num(replay.loc[S, "energy_kwh"] * 1000, 2), pct(replay.loc[S, "validation_accuracy"], 1),
             pct(ev_r.loc[S, "test_accuracy"]) if ev_r is not None and S in ev_r.index else "-",
             pct(ev_r.loc[S, "indep_accuracy"]) if ev_r is not None and S in ev_r.index else "-"]]
    for m in opt.index:
        e = ev_opt.loc[m] if ev_opt is not None and m in ev_opt.index else None
        rows.append([NAME[m], int(opt.loc[m, "epochs"]), dur(opt.loc[m, "training_time_seconds"]),
                     num(opt.loc[m, "energy_kwh"] * 1000, 2), pct(opt.loc[m, "validation_accuracy"], 1),
                     pct(e["test_accuracy"]) if e is not None else "-",
                     f"**{pct(e['indep_accuracy'])}**" if e is not None else "-"])
    table(["Version", "Tours", "Durée", "Énergie (Wh)", "Validation", "Test", "Test indépendant"], rows,
          [5, 1.3, 1.7, 2, 2, 1.9, 2.7], align="lrrrrrr")
    bullets([
        "**Petit modèle optimisé** : le même modèle, mais les images sont réduites une seule fois au début, au "
        "lieu d'être relues et réduites à chaque tour. Surtout, l'entraînement s'arrête dès qu'il ne progresse "
        "plus depuis 10 tours, au lieu de 25.",
        "**Petit modèle + normalisation** : le même, avec une couche de normalisation en plus, une technique "
        "courante pour stabiliser l'apprentissage. Il a fallu l'adapter aux images SDSS, presque noires. Elle "
        "n'apporte rien ici.",
        "Un premier réglage plus agressif arrêtait l'entraînement trop tôt (89,9 % en validation) : nous "
        "l'avons écarté.",
    ])
    if ev_opt is not None and "model_32_opt" in ev_opt.index:
        o = ev_opt.loc["model_32_opt"]
        p(f"**Résultat.** Le petit modèle optimisé consomme "
          f"{pct(1 - opt.loc['model_32_opt', 'energy_kwh'] / replay.loc[S, 'energy_kwh'], 0)} d'énergie en moins "
          f"que leur version, et {num(theirs.loc[L, 'energy_kwh'] / opt.loc['model_32_opt', 'energy_kwh'])} fois "
          f"moins que le grand modèle. Il obtient **{pct(o['indep_accuracy'])} sur le test indépendant** : c'est le "
          "meilleur score mesuré dans cet audit. Le gain vient surtout de l'arrêt plus précoce ; réduire les "
          "images une seule fois fait gagner peu, car à 32 pixels le calcul est déjà très léger.")
    figure(FIG / "report_training_energy.png", 16, "Figure 5. Énergie d'un entraînement complet (échelle logarithmique).")
    h("Recommandations pour le modèle", 3)
    table(["Action", "Effet attendu et justification"], [
        ["Passer au petit modèle", f"Entraînement {num(TRAIN_RATIO)} fois moins coûteux, fichier de 14 Mo → 250 Ko, "
         "aucun serveur GPU nécessaire. Meilleur résultat sur des images nouvelles."],
        ["Arrêter l'entraînement plus tôt", "Leur petit modèle s'entraîne pendant 99 tours alors que le meilleur "
         "résultat est atteint au tour 74 : un quart du calcul ne sert à rien. Même constat pour les autres modèles."],
        ["Préparer les images une seule fois", "Elles sont aujourd'hui relues et réduites à chaque tour, soit "
         "environ 100 fois. On peut aussi les stocker directement à la bonne taille."],
        ["Une seule façon de préparer les images", "La même pour l'entraînement, l'évaluation et le site, pour "
         "que le score annoncé soit celui du service (écart mesuré sur le petit modèle : "
         f"{num((ev_o.loc[S, 'test_accuracy'] - ev_o.loc[S, 'test_accuracy_eval_script']) * 100, 1)} points)."],
        ["Appeler le modèle directement, par paquets", f"Mesuré : {RATIO_TXT}. Compresser le modèle (calculs "
         "moins précis mais plus légers) réduirait encore la taille et le calcul, à condition de revérifier le "
         "taux de réussite."],
        ["Utiliser vraiment la carte graphique, ou s'en passer", "Une carte graphique allumée mais inutilisée "
         "représente environ un quart de l'énergie mesurée."],
        ["Refuser les images hors sujet", "Vérifier la taille de l'image et ne pas répondre quand le modèle "
         "n'est pas sûr. Aujourd'hui, du bruit aléatoire est classé étoile à 94,5 %."],
        ["Réentraîner seulement s'il y a de nouvelles données", "Le réentraînement chaque semaine n'apporte "
         "rien sur un catalogue qui ne change pas."],
    ], [4.6, 12])


def website():
    h("4. Site web", 1)
    h("4.1 Vérification du fonctionnement", 2)
    p("Nous avons lancé le site V2 sur notre machine et l'avons testé dans un navigateur et par son API "
      "(l'accès automatisé prévu pour les clients).")
    table(["Test", "Résultat"], [
        ["Ouverture du site, 5 onglets, tableaux, schéma", "OK"],
        ["Prédiction sur les 10 images d'exemple, avec chaque modèle", "OK. Grand modèle : 8/10 (2 étoiles "
         "classées galaxies). Petit modèle : 8/10. Modèle 64 px : 8/10. Modèle 128 px : 7/10."],
        ["Envoi d'un fichier qui n'est pas une image", "OK : message d'erreur clair"],
        ["Nom de modèle inconnu", "**Plantage du serveur (erreur 500)** : le nom est vérifié trop tard dans le code."],
        ["Image de 46 Mo (bruit aléatoire)", "Acceptée sans limite de taille, et classée « Étoile » à 94,5 %"],
        ["Tentative de lire un fichier du serveur hors du dossier prévu", "OK : refusé"],
        ["Galerie d'exemples", "Vide tant que les images d'exemple ne sont pas décompressées à la main"],
    ], [6.5, 10.1])
    h("4.2 EcoIndex", 2)
    p("L'EcoIndex note une page de 0 à 100 selon trois critères : le nombre d'éléments qui composent la page, le "
      "nombre de fichiers téléchargés (requêtes) et le poids total. Le site ecoindex.fr ne peut analyser que des "
      "sites en ligne. Nous avons donc relevé ces trois valeurs dans le navigateur et calculé le score avec la "
      "bibliothèque officielle de l'EcoIndex. Les 5 onglets du site sont dans une seule page : tout est chargé "
      "dès la première visite.")
    rows = [[r["version"], eco_label(r["page"]), num(r["dom"]), num(r["requests"]), num(r["size_kb"], 1),
             f"**{num(r['score'])} ({r['grade']})**", num(r["ges_g"], 2), num(r["water_cl"], 2)]
            for _, r in eco.iterrows()]
    table(["Version", "Situation", "Éléments", "Requêtes", "Poids (Ko)", "Score", "gCO2e", "cl d'eau"], rows,
          [2.5, 4.4, 1.6, 1.7, 1.4, 1.6, 1.3, 1.5], size=8, align="llrrrrrr")
    figure(FIG / "report_ecoindex.png", 14.5, "Figure 6. Score EcoIndex mesuré, puis estimé après les améliorations proposées.")
    p(f"La V2 passe de {num(eco_v1['score'])} ({eco_v1['grade']}) à {num(eco_v2['score'])} ({eco_v2['grade']}). "
      f"Son poids passe de 35 à {num(eco_v2['size_kb'])} Ko, dont 198 Ko pour le schéma de l'infrastructure, "
      "chargé même si l'onglet n'est jamais ouvert. Le nombre d'éléments passe de 135 à 431.")
    h("4.3 Améliorations proposées", 2)
    table(["Action", "Gain attendu"], [
        ["Ne charger le schéma qu'à l'ouverture de l'onglet Infrastructure",
         "−198 Ko (−77 % du poids) pour chaque visite qui ne l'ouvre pas"],
        ["Compresser les fichiers envoyés par le serveur", "Page 32 → 9 Ko, schéma 198 → 31 Ko"],
        ["Regrouper les 10 vignettes d'exemple en une seule image, charger les tableaux à la demande",
         "15 → 4 requêtes, 431 → environ 330 éléments"],
        ["Faire une page par onglet", "Chaque page ne porte que son contenu : la page d'accueil devient bien plus légère"],
        ["Envoyer l'image telle quelle (et non convertie en texte) et la réduire à 128 px dans le navigateur",
         "La conversion en texte ajoute 33 % au poids. Une photo de 4 Mo devient environ 15 Ko une fois réduite."],
        ["Désactiver « Comparer les 4 modèles » par défaut", "4 fois moins de calcul sur le serveur par requête"],
        ["Laisser le navigateur garder les images et le schéma en mémoire (cache)",
         "Les visites suivantes ne retéléchargent rien"],
    ], [9.6, 7])
    h("4.4 Extrapolation et limites", 2)
    visits = CLIENTS_PER_YEAR
    p(f"Hypothèse : chacun des 10 millions de clients ouvre la page une fois et fait une prédiction, soit "
      f"10 millions de pages vues par an. Avec l'EcoIndex mesuré ({num(eco_v2_pred['ges_g'], 2)} gCO2e et "
      f"{num(eco_v2_pred['water_cl'], 2)} cl d'eau par page après une prédiction), cela donne "
      f"**{num(visits * eco_v2_pred['ges_g'] / 1e6, 1)} tCO2e** et **{num(visits * eco_v2_pred['water_cl'] / 1e5, 0)} m³ "
      f"d'eau par an**. Après les améliorations ({num(eco_best['ges_g'], 2)} g par page) : "
      f"{num(visits * eco_best['ges_g'] / 1e6, 1)} tCO2e, soit "
      f"{num(visits * (eco_v2_pred['ges_g'] - eco_best['ges_g']) / 1e6, 1)} t de moins.")
    p("Limites de cette estimation :")
    bullets([
        "L'EcoIndex est un **modèle statistique**, construit à partir de nombreux sites publics. Il transforme "
        "trois mesures en impact moyen (appareil du visiteur, réseau, serveurs, fabrication comprise). Il ne "
        "mesure rien de propre à ce site et ne tient pas compte de l'électricité française, peu carbonée.",
        "Il **ignore le calcul côté serveur** : les prédictions de l'IA et l'option « 4 modèles ».",
        "Il ignore l'**envoi** de l'image par le visiteur : une photo de plusieurs Mo pèse plus que toute la page.",
        "La mesure est faite sur notre machine, sans compression ni cache : un visiteur qui revient ne "
        "retélécharge pas tout.",
        "Les clients API (observatoires, laboratoires) n'ouvrent jamais la page. Le nombre réel de pages vues est "
        "sans doute bien inférieur à 10 millions, et le nombre de prédictions par client bien supérieur à 1.",
        "Le nombre d'éléments compte beaucoup dans le score : regrouper 5 onglets dans une page le pénalise, même "
        "si chaque onglet est léger.",
    ])


def infrastructure():
    h("5. Infrastructure", 1)
    h("5.1 Données et hypothèses", 2)
    p("Les quantités et les horaires viennent de leur tableur (onglets « Inventaire Parc IT » et « Horaires "
      "d'utilisation »). **Le tableur ne donne aucune puissance.** Nous avons donc cherché, pour chaque "
      "équipement, des valeurs publiées : étiquette énergie européenne (EPREL), base ENERGY STAR, fiches "
      "constructeur et tests de consommation. La puissance maximale d'une alimentation n'est pas sa "
      "consommation réelle : nous ne l'avons jamais utilisée comme telle.")
    p("Consommation annuelle = quantité × puissance × heures d'utilisation, en distinguant les heures "
      "d'activité, de veille et d'arrêt.")
    rows = [[r["equipement"], int(r["quantite"]), r["profil"].replace(" + ", "\n+ "), r["source"], r["confiance"]]
            for _, r in infra.iterrows()]
    table(["Équipement", "Qté", "Profil annuel (W × h)", "Source de la puissance", "Confiance"], rows,
          [3.6, 0.9, 3.4, 7.2, 1.5], size=7.5)
    p(f"Prix de l'électricité : **{num(PRICE_HT, 2)} €/kWh HT**, soit {num(PRICE_TTC, 2)} €/kWh TTC. C'est le prix "
      "moyen tout compris du tarif réglementé professionnel au 1er août 2026 (CRE, délibération 2026-147). Une "
      "entreprise récupère la TVA : le prix HT est son coût réel.")
    p(f"Facteur d'émission : **{num(ADEME * 1000)} gCO2e/kWh** (ADEME Base Empreinte, électricité 2024, mix moyen, "
      "consommation). Pour comparaison, RTE donne 20 gCO2e/kWh en ne comptant que les émissions des centrales "
      "en 2025.")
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
      f"Le serveur GPU consomme à lui seul {num(srv.loc[gpu_name, 'kwh_an'])} kWh par an "
      f"({pct(srv.loc[gpu_name, 'part'], 0)}) : il reste allumé toute l'année (8 760 h) pour 312 h "
      f"d'entraînement, et consomme environ 210 W même au repos. Les deux serveurs de prédiction consomment "
      f"{num(srv.loc[inf_name, 'kwh_an'])} kWh par an pour une requête toutes les 3 secondes en moyenne. Les "
      f"écrans viennent ensuite ({pct(infra_cat.loc['Écrans', 'part'], 0)}) : 14 écrans de classe F à 23,9 W.")
    p("Ce calcul ne compte **pas la climatisation** de la salle serveur, absente du tableur. Pour 1 kWh "
      "consommé par les serveurs, un centre de données moyen en consomme 0,56 de plus pour le refroidissement "
      "et les pertes (Uptime Institute 2024). Il faudrait donc ajouter environ "
      f"{num(infra_cat.loc[['Serveurs locaux', 'Stockage local', 'Alimentation secourue'], 'kwh_an'].sum() * 0.56)} "
      "kWh par an, et sans doute plus : une petite salle serveur est en général moins efficace qu'un centre de "
      "données.")
    h("5.3 Actions proposées", 2)
    rows = [[clean_action(r["action"]), num(r["kwh_economises"]), num(r["eur_ht"]), num(r["eur_ttc"]),
             num(r["kgco2e"], 1), pct(r["part_du_total"], 0)] for _, r in actions.iterrows()]
    table(["Action", "kWh / an", "€ HT", "€ TTC", "kgCO2e", "Part du total"], rows,
          [8.4, 1.6, 1.4, 1.5, 1.7, 2], align="lrrrrr")
    a1 = actions.iloc[0]
    h("Détail de l'action A1 : supprimer le serveur GPU", 3)
    p(f"Le serveur GPU consomme {num(srv.loc[gpu_name, 'kwh_an'])} kWh par an : 6 h par semaine à environ "
      "650 W pendant l'entraînement, et 162 h par semaine au repos à environ 210 W. On évite aussi environ 3 % "
      f"de pertes dans l'onduleur. Économie : **{num(a1['kwh_economises'])} kWh par an**, soit "
      f"{num(a1['eur_ht'])} € HT ({num(a1['eur_ttc'])} € TTC) et **{num(a1['kgco2e'], 1)} kgCO2e par an**. "
      f"C'est {pct(a1['part_du_total'], 0)} de la consommation du parc.")
    p(f"Ce serveur n'est pas nécessaire. Nous avons entraîné le petit modèle en "
      f"{dur(replay.loc[S, 'training_time_seconds'])} sur un ordinateur portable, sans carte graphique. AstroSort "
      f"a entraîné le grand modèle en {dur(theirs.loc[L, 'training_time_seconds'])} sur un PC de bureau, sans "
      "vraiment utiliser sa carte graphique non plus. Les 3 stations de calcul déjà prévues suffisent. Le plus "
      "gros gain n'apparaît d'ailleurs pas dans ce calcul : ne pas acheter un serveur à 14 900 € et sa carte "
      "graphique, c'est éviter leur fabrication, dont l'impact dépasse largement leur consommation annuelle.")
    p("Si le serveur est conservé (action A1 bis), il faut l'éteindre en dehors des entraînements et le "
      f"rallumer à distance quand on en a besoin. Cela économise déjà {num(actions.iloc[1]['kwh_economises'])} "
      "kWh par an.")
    h("5.4 Remarques sur le tableur", 2)
    bullets([
        "Il manque la colonne puissance (W), pourtant indispensable pour estimer la consommation.",
        "Il manque la climatisation de la salle serveur, et le PC sur lequel les modèles ont réellement été entraînés.",
        "Les horaires « 9 h-18 h » donnent 1 760 h par an pour les postes (8 h × 220 jours) mais 1 980 h pour "
        "l'imprimante (9 h × 220 jours) : la règle de calcul n'est pas la même partout.",
        "Les sources citées sont des pages produit (prix, caractéristiques) : il faudrait aussi y mettre les "
        "fiches de consommation (EPREL, ENERGY STAR).",
    ])


def recommendations():
    h("6. Synthèse des recommandations", 1)
    table(["Priorité", "Recommandation", "Axe", "Effort"], [
        ["1", "Mettre le petit modèle en production ; retirer le grand du site et de l'offre", "IA", "faible"],
        ["1", "Supprimer le serveur GPU et entraîner sur les stations de calcul existantes", "Infra", "faible"],
        ["1", "Afficher un taux de réussite mesuré sur des images nouvelles, et non le score de validation",
         "Service", "faible"],
        ["2", "Préparer les images de la même façon pour l'entraînement, l'évaluation et le site", "IA", "faible"],
        ["2", "Appeler le modèle directement, traiter les images par paquets pour l'API, compresser le modèle",
         "IA", "moyen"],
        ["2", "Un seul serveur de prédiction allumé, le second en secours éteint", "Infra", "faible"],
        ["2", "Site : schéma chargé à la demande, fichiers compressés, vignettes regroupées, image réduite avant envoi",
         "Site", "faible"],
        ["3", "Arrêter l'entraînement plus tôt, préparer les images une seule fois, réentraîner seulement sur "
         "données nouvelles", "IA", "faible"],
        ["3", "Refuser les images hors sujet, limiter la taille des fichiers, corriger le plantage (erreur 500)",
         "Site", "faible"],
        ["3", "Compléter le tableur : puissances, climatisation, horaires cohérents", "Infra", "faible"],
    ], [1.6, 10.6, 1.9, 2.5])


def annex():
    h("Annexe A. Reproduire l'audit", 1)
    p("Toutes les mesures de ce rapport sont produites par des scripts fournis dans le dossier « audit », qui "
      "réutilisent le code d'AstroSort sans le modifier. Les résultats bruts (tableaux de chiffres, mesures "
      "CodeCarbon) y sont aussi. Les étapes, dans l'ordre :")
    bullets([
        "retélécharger les images d'entraînement avec leur outil ;",
        "construire le test indépendant (1 500 images d'autres zones du ciel) ;",
        "refaire leurs entraînements en mesurant l'énergie ;",
        "évaluer les modèles et mesurer l'énergie des prédictions des trois façons ;",
        "entraîner les versions améliorées du petit modèle ;",
        "calculer l'EcoIndex du site ;",
        "calculer la consommation, la facture et les émissions de l'infrastructure ;",
        "produire les figures et ce rapport.",
    ], style="List Number")
    p("Les mesures sont lancées une par une, jamais deux en même temps, pour ne pas fausser CodeCarbon.")
    h("Annexe B. Sources", 1)
    bullets([
        "Énoncé du projet : TI516B Numérique Durable, Projet 2026-2027 (M. S. Benhelal).",
        "SDSS SkyServer DR17 (recherche) et DR18 (images) : skyserver.sdss.org.",
        "CodeCarbon 3.3.3 : codecarbon.io ; EcoIndex : ecoindex.fr, bibliothèque officielle ecoindex-compute 5.9.0.",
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
