# Livraison au groupe auditeur — RoadSense

Projet EFREI, cours Numérique Durable (TI516B, 2026-2027), phase 1. Start-up **fictive**.
Ce document est le point d'entrée : chaque élément demandé est rattaché au fichier qui le contient.
Le détail complet est dans [README.md](README.md).

## Contenu de la livraison

| Élément demandé | Où le trouver |
|---|---|
| **Présentation de la start-up** | [README.md](README.md) section 1 (activité, clients, offre, équipe) et section 2 (hypothèses) ; [PRODUCT.md](PRODUCT.md) ; le site lui-même (page d'accueil) |
| **Site** | `web/app.py` (FastAPI) + `web/static/` (HTML, CSS, JS pur, sans framework ni CDN) ; pages `/`, `/fonctionnement`, `/impact`, `/demo`, `/inscription` |
| **Données** | GTSRB (43 classes, 26 640 images d'entraînement, 12 630 de test). Archive séparée `roadsense_donnees_gtsrb.zip` à décompresser dans `data/gtsrb/` ; sinon téléchargement automatique au premier `python -m src.train`. Source, licence et découpage : README section 3 |
| **Code** | `src/` (dataset, modèle, entraînement, évaluation, prédiction), `scripts/` (tableur, schéma, images d'exemple), `config.yaml` (tous les hyperparamètres), `requirements.txt` (versions figées) |
| **Modèle sauvegardé** | `models/roadsense_cnn.pt` (2,5 Mo, 629 291 paramètres, state_dict + config) |
| **Résultats des essais** | `results/metrics.json` (accuracy, F1, énergie, CO2e, extrapolation 10 M), `results/emissions_train.csv` et `results/emissions_inference.csv` (CodeCarbon), `results/train_summary.json`, `results/rapport_classes.txt`, courbes et matrice de confusion PNG ; historique des 4 essais : README section 8 |
| **Instructions de lancement** | Ci-dessous, et README sections 5, 6 et 11 |
| **Tableur** | `infrastructure/parc_informatique.xlsx` (onglets Parc, Équipe, Hypothèses) |
| **Schéma d'infrastructure** | `infrastructure/schema.png` (image) et `infrastructure/schema.md` (Mermaid + description des flux) |

## Chiffres clés (run de référence du 26/11/2026, CPU Intel Core Ultra 7 155H)

| Indicateur | Valeur |
|---|---|
| Accuracy test (12 630 images) | 97,04 % |
| F1 macro | 95,41 % |
| Entraînement (15 époques) | 1 132 s, 0,01359 kWh, 0,563 g CO2e |
| Inférence (12 630 images) | 14,2 s, 0,000153 kWh, 0,0063 g CO2e |
| Par prédiction | 1,21 × 10⁻⁵ Wh, 5,0 × 10⁻⁷ g CO2e |
| **10 M de prédictions par an** | **0,121 kWh, 5,0 g CO2e** |

Mix électrique français (CodeCarbon, environ 41 g CO2e/kWh). Valeurs estimées : voir les limites de mesure, README section 11.

## Lancement rapide

Prérequis : Python 3.11 ou plus (testé en 3.14), pas de GPU nécessaire. Commandes depuis la racine du projet.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

| Objectif | Commande | Remarque |
|---|---|---|
| Lancer le site (mesure EcoIndex) | `python -m web.app` puis <http://127.0.0.1:8000> | ~30 s de démarrage ; le dataset n'est pas nécessaire |
| Rejouer l'entraînement (CodeCarbon) | `python -m src.train` | ~19 min sur CPU ; écrase `models/roadsense_cnn.pt` et `results/emissions_train.csv` |
| Rejouer l'inférence (CodeCarbon) | `python -m src.evaluate` | écrase `results/emissions_inference.csv` et `results/metrics.json` |
| Prédire une image | `python -m src.predict web/static/img/exemples/classe_14.png` | |

**Conseil** : copier le dossier `results/` (et `models/`) avant de relancer, pour garder nos mesures de référence et les comparer aux vôtres.

## Points d'attention pour l'audit

- Les mesures CodeCarbon ont été faites **sous Windows, sans GPU** : la puissance CPU et RAM est **estimée** (TDP × charge), pas lue par RAPL. Une mesure sous Linux ou au wattmètre sera plus fiable.
- L'extrapolation à 10 M repose sur une inférence **par lots sur PC**, pas sur un calculateur embarqué.
- Les puissances du tableur sont des **estimations d'usage** et les prix ont été relevés le 26/11/2026 : à confirmer sur les fiches constructeur.
- Les inscriptions du site sont stockées localement dans `web/inscriptions.json` (non livré) ; seule l'empreinte SHA-256 des clés est conservée.
