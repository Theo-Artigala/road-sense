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
- **Extension par miroirs** : les 22 644 images d'entraînement sont complétées par 9 070 images retournées, soit **31 714 images**. Le détail est en section 7.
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
L'augmentation n'utilise **aucun retournement horizontal aléatoire**, car un panneau « tourner à gauche » retourné deviendrait « tourner à droite ».

**Extension par miroirs contrôlés** (`flip_extension: true`, voir `src/dataset.py`) : on ajoute une copie retournée de l'image, mais seulement quand on connaît la classe du panneau retourné.
- **Panneaux symétriques**, qui gardent leur classe : 11, 12, 13, 15, 17, 18, 22, 26, 30 et 35.
- **Paires gauche/droite**, qui changent de classe : 19↔20, 33↔34, 36↔37 et 38↔39. Par exemple, « Tourner à droite » retourné devient « Tourner à gauche ».

Le jeu de validation, lui, garde uniquement les images d'origine.
Le code permet aussi une augmentation géométrique plus forte (décalage, zoom, perspective, flou), désactivée dans `config.yaml` car elle dégradait le modèle (voir la section 8).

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

Run de référence : le 26/11/2026 sur un PC portable Windows 11 avec un Intel Core Ultra 7 155H et 32 Go de RAM, **sans GPU (CPU)**. Toutes les valeurs viennent de `results/metrics.json`.

### Performances

| Indicateur | Valeur |
|---|---|
| **Accuracy test** (12 630 images) | **97,04 %** |
| F1 macro (43 classes) | 95,41 % |
| Meilleure accuracy de validation | 99,65 % (époque 15) |
| Nombre de paramètres | 629 291 (taille du fichier : 2,5 Mo) |
| Durée d'entraînement | 1 132 s (18 min 52 s, 15 époques sur 31 714 images) |
| Durée d'inférence sur le test | 14,2 s, soit environ 1,13 ms par image en lots de 256 |
| Latence d'une prédiction isolée (`predict.py`, site) | environ 3 à 7 ms sur CPU |

- **Classes les plus difficiles** (F1 le plus bas) : Passage piétons (0,67), Risque de neige ou de verglas (0,81), Fin d'interdiction de dépasser (0,81), Succession de virages (0,82).
- **Confusions les plus fréquentes** :
  - 100 km/h prédit 80 km/h (28 cas) ;
  - « Danger » prédit « Passage piétons » (27 cas) ;
  - « Priorité à l'intersection suivante » prédit « Risque de neige ou de verglas » (23 cas) ;
  - « Fin d'interdiction de dépasser » prédit « Interdiction de dépasser » (19 cas).

  Les erreurs portent surtout sur des panneaux de même forme qui ne diffèrent que par un petit pictogramme ou un chiffre, ce qui est difficile à distinguer en 32×32.
- L'écart entre la validation (99,7 %) et le test (97,0 %) s'explique surtout par le découpage de la validation (voir la section 11, « Limites connues »).
- **Historique des essais** (même architecture, même graine) :

  | Essai | Images d'entraînement | Accuracy test | Énergie d'entraînement |
  |---|---|---|---|
  | 10 époques, sans StepLR | 22 644 | 95,00 % | 0,0075 kWh |
  | 15 époques + StepLR | 22 644 | 96,83 % | 0,0101 kWh |
  | + miroirs + augmentation géométrique forte | 31 714 | 95,26 % | 0,0183 kWh |
  | **+ miroirs seuls (référence actuelle)** | **31 714** | **97,04 %** | **0,0136 kWh** |

  Les miroirs apportent un gain modeste, +0,21 point, soit environ 27 images de test en plus bien classées, pour **+34 % d'énergie d'entraînement**. C'est un compromis à discuter.
  L'augmentation géométrique forte faisait sous-apprendre le modèle en 15 époques : 93 % d'accuracy sur le train. Les chiffres de vitesse, déjà peu lisibles en 32×32, devenaient encore plus durs à reconnaître.

Figures disponibles :
- `results/courbes_loss.png` et `results/courbes_accuracy.png` ;
- `results/matrice_confusion.png` ;
- `results/rapport_classes.txt`, qui donne la precision, le recall et le F1 par classe.

### Énergie et émissions (CodeCarbon, mix électrique français)

| Phase | Énergie | Émissions |
|---|---|---|
| Entraînement (15 époques) | 0,01359 kWh | 0,563 g CO2e |
| Inférence sur tout le test (12 630 prédictions) | 0,000153 kWh | 0,0063 g CO2e |
| **Par prédiction** | 1,21 × 10⁻⁵ Wh | 5,0 × 10⁻⁷ g CO2e |
| **Extrapolation à 10 M de prédictions par an** | **0,121 kWh** | **5,0 g CO2e** |
| 10 M de prédictions + 1 entraînement | 0,134 kWh | 5,6 g CO2e |

Le facteur d'émission appliqué par CodeCarbon pour la France est d'environ 41 g CO2e/kWh. CodeCarbon a estimé la puissance du CPU à environ 23 W, d'après le TDP et la charge, et la RAM à 20 W.
Ces chiffres ne couvrent que le calcul. Ils excluent les postes de travail, les serveurs allumés en continu, le réseau et la fabrication du matériel, qui pèsent beaucoup plus lourd (voir le tableur d'infrastructure).
Ce sont aussi des **estimations** : voir les limites de mesure en section 11.

## 9. Site web

- **Backend** : `web/app.py` (FastAPI). Le modèle est chargé **une seule fois** au démarrage.
  Pages : `/` (accueil), `/fonctionnement`, `/impact`, `/demo`, `/inscription`.
  API : `POST /api/predict`, `POST /api/inscription`, `GET /api/cle`, `GET /api/health`.
- **Frontend** : HTML, CSS et JavaScript pur, sans framework, sans librairie externe, sans police web (polices système) et sans vidéo.
  Les animations (route en 3D, sections épinglées, changements de couleur au scroll, compteurs) sont en CSS et JavaScript maison ;
  elles s'arrêtent hors de l'écran et se réduisent à des fondus si le système demande moins de mouvement.
- **Démo** : on envoie une image (fichier, glisser-déposer ou Ctrl+V) ou on clique sur l'une des 8 images de test GTSRB fournies (`web/static/img/exemples/`, PNG 64×64). Le site affiche la classe, le nom en français, la confiance, la latence du modèle, le temps d'aller-retour et les 5 classes les plus probables.
  Les 8 exemples sont bien classés par le modèle actuel. L'exemple `classe_28.png` (« Endroit fréquenté par les enfants ») reste le moins sûr, avec 83,7 % de confiance. L'ancien modèle à 96,83 % le prenait pour « Débouché de cyclistes ».
- **Inscription** : le formulaire crée une clé API de test (`rs_test_…`). Les inscriptions sont enregistrées dans `web/inscriptions.json` (ignoré par git) ; seule l'empreinte SHA-256 de la clé est conservée, la clé n'est affichée qu'une fois.
- Le serveur met environ 30 s à démarrer, le temps de charger PyTorch et le modèle. Il répond ensuite sur <http://127.0.0.1:8000>.

### Pour travailler sur l'interface du site

Il n'est **pas nécessaire de réentraîner le modèle** : `models/roadsense_cnn.pt` est dans le dépôt. Il suffit d'installer l'environnement (section 5) puis de lancer `python -m web.app`. Le dataset `data/` n'est pas nécessaire pour le site.

Fichiers du front, tous dans `web/static/` :
- `index.html` + `accueil.js` : l'accueil (route en 3D, roue des 43 classes) ;
- `fonctionnement.html` + `fonctionnement.js` : le trajet d'une image, le mode d'emploi du site et l'API ;
- `impact.html` : l'hypothèse des 10 M, l'énergie et les émissions ;
- `demo.html`, `demo.js` et `lecteur.js` : la démo (image → vue 32 × 32 du modèle → résultat) ;
- `inscription.html` + `inscription.js` : le formulaire et la clé API ;
- `mouvement.js` : le moteur commun (défilement amorti, progression au scroll, thèmes de couleur, apparitions, compteurs, menu mobile) ;
- `style.css` : la feuille de style commune ;
- `img/exemples/` : les images d'exemple.

Les routes HTML sont déclarées dans le dictionnaire `PAGES` de `web/app.py`. Une nouvelle page s'y ajoute en une ligne. Tout fichier placé dans `web/static/` est servi sous `/static/...`.
Le design (couleurs, composants, animations) est décrit dans `DESIGN.md`.

**Contrat de l'API** (les champs historiques sont conservés ; `top5` et l'en-tête `X-API-Key` sont des ajouts compatibles) :

```
POST /api/predict        corps : multipart/form-data, champ « image » (png, jpg, ppm..., 5 Mo max)
                         en-tête facultatif X-API-Key (s'il est fourni, il doit être valide)
200 → {"classe": 14, "nom": "Stop", "confiance": 0.9999, "latence_ms": 4.2, "top5": [{"classe": 14, "nom": "Stop", "confiance": 0.9999}, ...]}
400 → {"detail": "Fichier non reconnu comme une image."}
401 → {"detail": "Clé API inconnue."}
413 → {"detail": "Image trop lourde (5 Mo maximum)."}

POST /api/inscription    corps JSON : nom, entreprise, email, profil, offre, consentement
201 → {"cle": "rs_test_...", "entreprise": "...", "offre": "api"}
409 → {"detail": "Une clé existe déjà pour cette adresse e-mail."}

GET /api/cle             en-tête X-API-Key → 200 {"valide": true, ...} ou 401
GET /api/health          200 → {"status": "ok", "modele_charge": true}
```

**Contraintes à respecter** : le site sera mesuré avec EcoIndex. Il faut donc rester en HTML, CSS et JS pur, sans framework, sans librairie ou CDN externe, sans police web, sans vidéo, avec des images légères. Le contenu imposé par le projet doit rester sur le site :
- présentation, clients, offre et équipe ;
- l'**hypothèse des 10 M de prédictions par an** ;
- une démo où l'on fournit une image et où l'on obtient la classe, le nom en français, la confiance et la latence.

## 10. Infrastructure

- `infrastructure/parc_informatique.xlsx` contient trois onglets :
  - **Parc** : catégorie, équipement, modèle réel, quantité, CPU, RAM, stockage, puissance moyenne (W), prix unitaire et total, source, horaires d'utilisation.
  - **Équipe**.
  - **Hypothèses**.
- `infrastructure/schema.md` contient le schéma Mermaid. GitHub et VS Code l'affichent directement.
- `infrastructure/schema.png` est la version image, avec le même contenu. Elle est dessinée par `python -m scripts.draw_schema`.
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
