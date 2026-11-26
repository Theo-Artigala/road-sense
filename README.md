# RoadSense : classification de panneaux routiers pour l'ADAS

Projet de groupe EFREI, cours **Numérique Durable (TI516B, 2026-2027)**, phase 1 : création d'une start-up d'IA fictive.
Un autre groupe auditera ce projet en phase 2 (CodeCarbon pour le modèle, EcoIndex pour le site, consommation électrique de l'infrastructure).

---

## 1. Présentation de RoadSense

| | |
|---|---|
| **Activité** | Fournisseur B2B d'un **module de classification de panneaux routiers** pour l'aide à la conduite (ADAS) et la voiture autonome. |
| **Clients** | Constructeurs automobiles, équipementiers, start-ups du véhicule autonome, opérateurs de navettes et de robotaxis. |
| **Offre** | 1) **Licence du modèle embarqué**, facturée par véhicule équipé. 2) **API de classification** pour les phases de test et de validation. 3) **Fine-tuning sur mesure** (panneaux d'autres pays, caméras spécifiques). |
| **Équipe** | 8 personnes : 1 CEO, 1 responsable commercial, 3 ingénieurs ML, 2 développeurs, 1 ingénieur DevOps/validation. |

**Place dans la chaîne de perception.** Un véhicule détecte d'abord les panneaux dans l'image de la caméra (détection), puis identifie chaque panneau (classification).
RoadSense fournit **la brique de classification**, qui vient **après la détection**. C'est une limite assumée : le dataset GTSRB ne contient que des panneaux déjà recadrés, donc notre modèle ne localise pas les panneaux dans une image complète.

## 2. Hypothèses

- **Volume (imposé par l'énoncé) : 10 000 000 de clients par an, avec 1 prédiction chacun.**
  Nous l'interprétons comme **10 millions de véhicules équipés par an, avec 1 prédiction comptée par véhicule**, soit 10 M de prédictions par an.
  C'est la base de l'extrapolation de l'énergie et des émissions dans `results/metrics.json`.
- Les mesures d'énergie sont faites sur **le PC de développement** (voir section 6), pas sur le matériel embarqué d'un véhicule.
- Mix électrique de CodeCarbon : **France** (`country_iso_code: FRA` dans `config.yaml`).
- Infrastructure : bureau unique de 8 personnes, 220 jours ouvrés par an. Le détail est dans `infrastructure/parc_informatique.xlsx`, onglet « Hypothèses ».

## 3. Données

- **Dataset** : GTSRB, *German Traffic Sign Recognition Benchmark* (43 classes, 26 640 images d'entraînement et 12 630 de test officielles).
- **Source** : Institut für Neuroinformatik, Ruhr-Universität Bochum : <https://benchmark.ini.rub.de/gtsrb_dataset.html>.
  Le téléchargement est automatique via `torchvision.datasets.GTSRB` (miroir officiel `sid.erda.dk`) dans le dossier `data/`, ignoré par git, environ 300 Mo.
- **Licence** : le dataset est mis à disposition librement par ses auteurs pour la recherche. Aucune licence formelle n'est publiée sur la page officielle ; il faut citer l'article de référence :
  J. Stallkamp, M. Schlipsing, J. Salmen, C. Igel, *Man vs. computer: Benchmarking machine learning algorithms for traffic sign recognition*, Neural Networks, 2012.
- **Découpage** : 85 % du train officiel sert à l'entraînement et 15 % à la validation (tirage aléatoire, graine 42). Le test officiel n'est utilisé que pour l'évaluation finale.
- **Correspondance des classes** : `src/classes_fr.json` associe chaque classe de 0 à 42 à son nom en français.

## 4. Structure du projet

```
road sense/
├── config.yaml              # TOUS les hyperparamètres (époques, batch, lr, taille d'image, graine...)
├── requirements.txt         # dépendances aux versions figées
├── src/
│   ├── classes_fr.json      # 43 classes -> nom en français
│   ├── utils.py             # config, graine, device (CUDA sinon CPU)
│   ├── dataset.py           # chargement GTSRB, prétraitement, augmentation, split validation
│   ├── model.py             # architecture du CNN
│   ├── train.py             # entraînement + mesure CodeCarbon
│   ├── evaluate.py          # évaluation sur le test + mesure CodeCarbon + metrics.json
│   └── predict.py           # prédiction sur une image
├── models/roadsense_cnn.pt  # modèle entraîné (state_dict + config)
├── results/                 # métriques, courbes, matrice de confusion, CSV CodeCarbon
├── web/                     # site : app.py (FastAPI) + static/ (HTML/CSS/JS pur)
├── infrastructure/          # parc_informatique.xlsx, schema.md, schema.png
├── scripts/                 # génération du tableur et des images d'exemple du site
└── data/                    # GTSRB (téléchargé automatiquement, ignoré par git)
```

## 5. Installation

Prérequis : Python 3.14 (testé), ou 3.11 et plus. Un GPU n'est pas nécessaire.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\activate
```
```powershell
pip install -r requirements.txt
```

Sous Linux ou macOS, on active l'environnement avec `source .venv/bin/activate`.
Sur une machine avec GPU NVIDIA, on installe d'abord la variante CUDA de torch et torchvision (même version) depuis <https://pytorch.org>. Le code utilise automatiquement CUDA s'il est disponible, sinon le CPU.

## 6. Utilisation

Toutes les commandes se lancent **depuis la racine du projet**.

| Étape | Commande | Sorties |
|---|---|---|
| Entraîner | `python -m src.train` | `models/roadsense_cnn.pt`, `results/emissions_train.csv`, `results/train_summary.json`, courbes PNG |
| Évaluer | `python -m src.evaluate` | `results/emissions_inference.csv`, `results/metrics.json`, `results/rapport_classes.txt`, `results/matrice_confusion.png` |
| Prédire une image | `python -m src.predict web/static/img/exemples/classe_14.png` | classe, nom FR, confiance, latence |
| Lancer le site | `python -m web.app` puis ouvrir <http://127.0.0.1:8000> | pages Présentation et Démo client |

Au premier lancement, `src.train` télécharge GTSRB.

## 7. Modèle

**Prétraitement** : redimensionnement en 32×32, puis normalisation par canal (moyenne et écart-type du train, dans `config.yaml`).
**Augmentation** (entraînement uniquement) : rotations de ±10°, variations de luminosité et de contraste de ±30 %.
L'augmentation n'utilise **aucun retournement horizontal**, car un panneau « tourner à gauche » retourné deviendrait « tourner à droite ».

**Architecture** : un CNN volontairement léger.

```
Entrée 3×32×32
→ [Conv 3×3 (32)  + BatchNorm + ReLU + MaxPool] → 32×16×16
→ [Conv 3×3 (64)  + BatchNorm + ReLU + MaxPool] → 64×8×8
→ [Conv 3×3 (128) + BatchNorm + ReLU + MaxPool] → 128×4×4
→ Flatten → Dropout(0.5) → Dense 256 + ReLU → Dropout(0.5) → Dense 43
```

**Entraînement** : Adam (lr 0,001, weight decay 1e-4), entropie croisée, batch de 128, 15 époques. Le learning rate est divisé par 10 après l'époque 10 (StepLR). Le modèle conservé est celui qui a la meilleure accuracy de validation. La graine est fixée à 42.

## 8. Résultats

RESULTATS_A_COMPLETER

## 9. Site web

- **Backend** : `web/app.py` (FastAPI). Le modèle est chargé **une seule fois** au démarrage.
  Routes : `/` (présentation), `/demo` (démo client), `POST /api/predict` (image en multipart → JSON), `/api/health`.
- **Frontend** : HTML, CSS et JavaScript pur, sans framework, sans librairie externe, sans police web (polices système) et sans vidéo.
- **Démo** : on envoie une image ou on clique sur l'une des 8 images de test GTSRB fournies (`web/static/img/exemples/`, PNG 64×64). Le site affiche la classe, le nom en français, la confiance, la latence du modèle et le temps d'aller-retour.

## 10. Infrastructure

- `infrastructure/parc_informatique.xlsx` contient trois onglets :
  - **Parc** : catégorie, équipement, modèle réel, quantité, CPU, RAM, stockage, puissance moyenne (W), prix unitaire et total, source, horaires d'utilisation.
  - **Équipe**.
  - **Hypothèses**.
- `infrastructure/schema.md` est le schéma Mermaid ; `schema.png` en est l'export image.
- Le tableur est régénérable avec `python -m scripts.build_parc`.

Les prix ont été relevés le 26/11/2026 chez le revendeur indiqué en source. Ils sont à reconfirmer, car ils varient selon la date.
Une cellule « À VÉRIFIER » signifie que l'information n'a pas pu être vérifiée. **Les puissances moyennes sont des estimations d'usage, pas des mesures** : l'auditeur doit les confirmer sur les fiches constructeur.

## 11. Pour le groupe auditeur

### Rejouer l'entraînement et les mesures

1. Installer l'environnement (section 5).
2. `python -m src.train` : réentraîne le modèle avec les paramètres de `config.yaml` et mesure l'entraînement avec CodeCarbon dans `results/emissions_train.csv`.
3. `python -m src.evaluate` : prédit les 12 630 images de test, mesure cette inférence avec CodeCarbon dans `results/emissions_inference.csv`, puis calcule `results/metrics.json`.

À chaque lancement, les deux CSV CodeCarbon sont **remplacés**, pour correspondre uniquement au dernier run. On peut en garder une copie avant de relancer.

### Ce qui est mesuré

- **Entraînement** : la mesure couvre toutes les époques, y compris l'évaluation sur la validation après chaque époque. Le téléchargement du dataset et la construction des DataLoader se font **avant** le démarrage du tracker.
- **Inférence** : la mesure couvre la lecture des images sur le disque, le prétraitement et le passage dans le modèle, sur tout le jeu de test, par lots de 256 images.
- **Par prédiction** : énergie (et CO2e) de l'inférence ÷ 12 630.
- **Extrapolation** : la valeur par prédiction × 10 000 000. Une variante ajoute un entraînement complet.
- CodeCarbon est utilisé en mode **hors ligne** (`OfflineEmissionsTracker`), avec le mix électrique français.

### Limites connues de nos mesures

- **Pas de GPU NVIDIA** sur notre machine : le modèle a été entraîné sur le CPU.
- **Sous Windows, CodeCarbon ne lit pas la consommation réelle du CPU** (pas d'accès RAPL ni Intel Power Gadget). Il **estime** la puissance à partir du TDP du processeur et de sa charge. La RAM est estimée de la même façon. Les valeurs sont donc des ordres de grandeur. Une mesure sous Linux (RAPL) ou avec un wattmètre serait plus fiable.
- Le tracker mesure la **machine entière** : les autres programmes ouverts pendant la mesure faussent légèrement le résultat.
- L'inférence est mesurée **par lots sur PC**. Dans un véhicule, une prédiction se fait image par image sur un calculateur embarqué, avec une consommation différente.
- Le découpage train/validation est aléatoire. Or GTSRB contient des séquences de 30 images du même panneau physique : la validation est donc un peu optimiste. Le test officiel, lui, est indépendant.
