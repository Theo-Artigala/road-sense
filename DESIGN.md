# Design — RoadSense

Le site est une **route**. Chaque page est une chaussée que l'on parcourt en défilant : la couleur change selon la section (asphalte, jaune chantier, bleu signalisation, blanc, rouge), le marquage au sol porte la structure et les titres sont peints comme les mots tracés sur la route. Tout est dans `web/static/style.css` et `web/static/mouvement.js` (polices système, aucune ressource externe).

## Thèmes de couleur

Chaque section porte `data-theme`. Quand elle passe au milieu de l'écran, `mouvement.js` recopie ce thème sur le `<body>`, et les quatre couleurs de base glissent en 800 ms (variables `@property` animables).

| Thème | `--fond` | `--encre` | `--accent` | Usage |
|---|---|---|---|---|
| `nuit` (défaut) | `#1e1f22` asphalte | `#f2f0e9` peinture | `#f2c21b` jaune | sections courantes |
| `chantier` | `#f2c21b` | `#17171a` | `#17171a` | manifeste, appels finaux, limite |
| `bleu` | `#1b4b96` | `#ffffff` | `#f2c21b` | roue des 43 classes, bilan énergie |
| `blanc` | `#f2f0e9` | `#17171a` | `#c8102e` | clients, équipe, mode d'emploi |
| `rouge` | `#b80f2a` | `#ffffff` | `#ffffff` | offre |

Les teintes dérivées (`--encre-2`, `--encre-3`, `--trait`, `--surface`) sont calculées avec `color-mix()` et suivent automatiquement.

## Lettrage

- Texte : pile système (`system-ui`, Segoe UI, Roboto…).
- Titres : classe `.peint`, capitales grasses **étirées en hauteur** (`--etire`, 1,4 à 1,7). Une ligne = un bloc sans retour à la ligne ; plusieurs lignes dans `.lignes` (ajouter `.en-ligne` pour les aligner sur grand écran).

## Composants

- `.surtitre-ligne` : ligne d'arrêt qui se trace en ouvrant une section.
- `.ruban` : bandes de panneaux qui défilent, accélérées et inversées par le scroll.
- `.horizontal` + `.piste` : section épinglée qui défile à l'horizontale (clients, trajet d'une image).
- `.chiffre` : compteur animé (`data-compte`, `data-decimales`).
- `.offre[data-tilt]` : carte qui s'incline et suit la souris avec une lumière.
- `.limite` : zone hachurée jaune animée.
- `.bouton` : plaque peinte ; le remplissage monte au survol, `scale(0.97)` à l'appui, `data-aimant` l'attire vers la souris.
- `.lecteur` (démo) : vue 32 × 32 du modèle, balayage, résultat peint, top 5.
- `.pied` : passage piéton et nom géant.

## Mouvement

Courbes : `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`, `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`, `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)`.

`mouvement.js` fournit :
- le **défilement amorti** à la molette (souris uniquement) ;
- `--p` (0 → 1) sur tout élément `data-progress` (traversée de l'écran) ou `data-epingle` (section collante) ;
- `data-rotation` (rotation liée au scroll), `data-parallaxe`, `data-reveal` (apparition : défaut, `gauche`, `echelle`, `masque`, `peindre`), `data-mots` (texte qui s'éclaire mot à mot) ;
- la barre de progression, l'en-tête qui se range en descendant, le curseur, le menu mobile, les boutons « Copier ».

Moments propres à chaque page :
- **Accueil** : route en 3D CSS, les 8 panneaux de test défilent et sont « lus » au passage (résultats réels) ; la roue des 43 classes tourne avec le scroll.
- **Fonctionnement** : le trajet d'une image en 8 étapes, chacune animée selon sa position (`--q`), avec une vraie pixellisation de 128 à 32 pixels.
- **Impact** : barres d'énergie qui se remplissent au scroll.
- **Inscription** : jalons qui se remplissent pendant la saisie, clé qui « se décode ».

## Sobriété

Pas de police web, pas de librairie, pas de vidéo. Textures et icônes en SVG intégré. Les boucles (route, rubans) s'arrêtent hors de l'écran ou onglet caché. `prefers-reduced-motion` : plus de déplacements, sections épinglées dépliées, seulement des fondus.
