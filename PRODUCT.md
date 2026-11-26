# Product

<!-- impeccable:product-schema 1 -->

> Rédigé à partir du README et de la demande (« je te laisse ») : les faits marqués *(déduit)* n'ont pas été confirmés par l'équipe.

## Platform

web

## Users

- **Acheteurs et ingénieurs ADAS** *(déduit)* chez des constructeurs, équipementiers, start-ups du véhicule autonome et opérateurs de navettes. Ils évaluent un fournisseur de brique de perception : précision, latence, poids du modèle, intégration.
- **Jury du cours Numérique Durable (EFREI 2026-2027)** et **groupe auditeur de phase 2**, qui mesure le site avec EcoIndex et le modèle avec CodeCarbon.

## Product Purpose

RoadSense (start-up fictive B2B) fournit la seconde brique de la chaîne de perception : un classifieur CNN qui reconnaît 43 types de panneaux routiers à partir d'une image déjà recadrée par un détecteur. Le site présente l'entreprise et propose une démo où l'on envoie une image pour obtenir la classe, le nom en français, la confiance et la latence.

## Positioning

Un modèle minuscule et sobre : 629 291 paramètres (2,5 Mo), 97,04 % d'accuracy sur le test GTSRB, quelques millisecondes par prédiction sur CPU, environ 5 g CO2e pour 10 millions de prédictions par an (mix français). La limite est assumée : il ne localise pas les panneaux dans une image complète.

## Operating Context

- Entrée du modèle : image 32×32 en RGB, recadrée sur le panneau (format GTSRB).
- Démo locale servie par FastAPI (`python -m web.app`, port 8000), contrat d'API décrit dans le README.
- Hypothèse imposée : 10 000 000 de véhicules équipés par an × 1 prédiction chacun.

## Capabilities and Constraints

- Front en HTML, CSS et JS pur : pas de framework, pas de librairie ni de CDN externe, **pas de police web** (polices système), pas de vidéo, images légères. Le site est mesuré avec EcoIndex (poids, requêtes, taille du DOM).
- Contenu obligatoire : présentation, clients, offre, équipe, hypothèse des 10 M de prédictions, démo (image → classe, nom FR, confiance, latence).
- Le contrat `POST /api/predict` et `GET /api/health` ne doit pas changer.

## Brand Commitments

- Nom : RoadSense. Langue : français.
- Le projet est fictif et doit le rester affiché (pied de page).

## Evidence on Hand

- `results/metrics.json` : accuracy, F1 macro, énergie et émissions mesurées par CodeCarbon, extrapolation 10 M.
- `web/static/img/exemples/` : 8 images de test GTSRB (PNG 64×64). `classe_28.png` est l'exemple le moins sûr (83,7 % de confiance avec le modèle actuel).
- Aucun client réel, aucun témoignage, aucun prix : ne rien inventer de ce type.

## Product Principles

1. Montrer le modèle au travail plutôt que le décrire.
2. Chiffres réels uniquement, avec leurs limites.
3. La sobriété du site fait partie du produit : chaque octet se justifie.

## Accessibility & Inclusion

Contraste WCAG AA, navigation clavier, `prefers-reduced-motion` respecté.
