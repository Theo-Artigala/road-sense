# Design — RoadSense

Le site est une **chaussée** : la page est l'enrobé que lit la caméra, et le marquage au sol porte la structure. Tout est dans `web/static/style.css` (polices système, aucune ressource externe).

## Couleurs

| Rôle | Variable | Valeur | Usage |
|---|---|---|---|
| Enrobé | `--enrobe` | `#1e1f22` | fond de page, avec un grain SVG inline |
| Reprise d'enrobé | `--enrobe-reprise` | `#27282c` | zones posées sur la chaussée (étapes, bandeau 10 M) |
| Peinture | `--peinture` | `#f2f0e9` | texte principal, boutons, marquages |
| Peinture usée | `--peinture-2` / `--peinture-3` | `#b3b1aa` / `#8d8b85` | texte secondaire, légendes |
| Jaune chantier | `--jaune` | `#f2c21b` | accent unique : focus, page courante, RoadSense dans la chaîne, confiance faible |
| Rouge / vert | `--rouge` / `--vert` | `#ff6b6b` / `#7ed99a` | erreur et état du serveur uniquement |

## Lettrage

- Texte : pile système (`system-ui`, Segoe UI, Roboto…).
- Titres : classe `.peint`, lettres capitales grasses **étirées en hauteur** (`--etire`, 1,35 à 1,7) comme les mots peints au sol. Une ligne = un bloc sans retour à la ligne ; pour deux lignes sur mobile et une sur desktop, envelopper deux `.peint` dans un conteneur qui passe en `flex` (voir `.accueil h1 .suite` et `.arrivee p`).

## Marquages (composants)

- `.ligne-arret` : gros trait blanc qui ouvre chaque tronçon.
- Lignes discontinues : séparateurs (`.voies`, `.offres`) et ligne médiane `.axe` qui défile avec la page.
- `.limite` : zone hachurée jaune pour une mise en garde.
- `.pied` : passage piéton.
- Flèches de marquage en SVG (`#f-droit`, `#f-droite`, `#f-gauche`, `#f-droit-droite`) à la place d'icônes génériques.
- `.bouton` : plaque peinte blanche, jaune au survol, `scale(0.97)` à l'appui.
- `.depot` (démo) : place de stationnement à trois côtés.

## Mouvement

Courbes : `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` et `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`.

- **Moment signature, le lecteur** (`lecteur.js`) : l'image se réduit en 32 × 32 comme le prétraitement du modèle, un balayage jaune la révèle (`clip-path`, 700 ms), puis le résultat est « peint » de gauche à droite (`clip-path`, 520 ms, décalage de 70 ms) et la jauge se remplit.
- Accueil : le titre se peint une fois au chargement ; le chiffre 10 000 000 se peint au défilement (`animation-timeline: view()`). La lecture automatique s'arrête hors écran, onglet caché, ou avec le bouton Pause.
- Démo : la vignette d'exemple vole jusqu'au cadre (View Transitions) ; le journal des lectures entre avec `@starting-style`.
- Navigation entre pages : fondu court via `@view-transition`.
- `prefers-reduced-motion` : plus de déplacements ni de balayage, seulement des fondus ; pas de lecture automatique.

## Sobriété

Pas de police web, pas de librairie, pas de vidéo. Texture et icônes en SVG inline. Les résultats de l'accueil sont figés dans `lecteur.js` (aucun appel API à la visite). Favicon en `data:` pour éviter une requête.
