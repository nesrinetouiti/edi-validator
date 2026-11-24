---
name: EDI Validator
description: Validation de factures électroniques XML qui montre ce qui a réellement été contrôlé.
colors:
  brand-night: "#15283f"
  brand-edge: "#2b4566"
  brand-ivory: "#f5f7fa"
  brand-teal: "#5eb5ff"
  ground: "#f5f7fa"
  surface: "#ffffff"
  surface-2: "#f8fafc"
  surface-3: "#eef2f6"
  line: "#e2e8f0"
  line-strong: "#cbd5e1"
  field-line: "#8391a7"
  ink: "#0f172a"
  ink-2: "#334155"
  muted: "#64748b"
  night: "#15283f"
  night-2: "#1b3150"
  night-3: "#233c5e"
  night-line: "#26405f"
  night-ink: "#f1f5f9"
  night-muted: "#a9b8cb"
  night-accent: "#7cb7ff"
  night-accent-hover: "#a3cbff"
  night-on-accent: "#0b1a2c"
  primary: "#2563eb"
  primary-hover: "#1d4ed8"
  primary-press: "#1e40af"
  primary-soft: "#eaf1fe"
  primary-ink: "#1d4ed8"
  on-primary: "#ffffff"
  ok: "#15803d"
  ok-soft: "#ecf7ef"
  ok-ink: "#166534"
  ok-line: "#b5dec2"
  err: "#c0262d"
  err-soft: "#fdeeee"
  err-ink: "#9b1c22"
  err-line: "#f2bfc1"
  neutral: "#64748b"
  neutral-soft: "#f1f5f9"
  neutral-ink: "#475569"
  neutral-line: "#cbd5e1"
  warn: "#b45309"
  warn-soft: "#fdf4e3"
  warn-ink: "#92400e"
  warn-line: "#f0cf95"
  prio: "#0f766e"
  prio-soft: "#e8f5f3"
  prio-ink: "#0b5e57"
  prio-line: "#a9d9d2"
  chart-grid: "#e2e8f0"
  chart-axis: "#8391a7"
  chart-pos: "#c2570c"
  chart-neg: "#2563eb"
  chart-neutral: "#a8b3c2"
  focus: "#2563eb"
  selection: "#cfe0fd"
typography:
  display:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.011em"
  headline:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: "1.6rem"
    letterSpacing: "-0.011em"
  title:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: "1.6rem"
    letterSpacing: "-0.015em"
  title-section:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: "1.55rem"
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: "1.5rem"
    fontFeature: "'cv11'"
  body-sm:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: "1.25rem"
  caption:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: "1.1rem"
  label:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 600
    lineHeight: "1rem"
    letterSpacing: "0.06em"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  xs: "3px"
  sm: "4px"
  md: "6px"
  lg: "8px"
  xl: "8px"
  full: "9999px"
spacing:
  "1": "4px"
  "2": "8px"
  "3": "12px"
  "4": "16px"
  "5": "20px"
  "6": "24px"
  "8": "32px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
  button-primary-active:
    backgroundColor: "{colors.primary-press}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-secondary-hover:
    backgroundColor: "{colors.surface-2}"
  button-ghost:
    textColor: "{colors.ink-2}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-ghost-hover:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink}"
  button-quiet:
    textColor: "{colors.primary-ink}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-quiet-hover:
    backgroundColor: "{colors.primary-soft}"
  button-danger:
    backgroundColor: "{colors.err}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-nav-primary:
    backgroundColor: "{colors.night-accent}"
    textColor: "{colors.night-on-accent}"
    rounded: "{rounded.md}"
    height: "40px"
  button-nav-primary-hover:
    backgroundColor: "{colors.night-accent-hover}"
  badge-ok:
    backgroundColor: "{colors.ok-soft}"
    textColor: "{colors.ok-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  badge-err:
    backgroundColor: "{colors.err-soft}"
    textColor: "{colors.err-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  badge-neutral:
    backgroundColor: "{colors.neutral-soft}"
    textColor: "{colors.neutral-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  badge-prio:
    backgroundColor: "{colors.prio-soft}"
    textColor: "{colors.prio-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  badge-warn:
    backgroundColor: "{colors.warn-soft}"
    textColor: "{colors.warn-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  badge-primary:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.primary-ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "28px"
  field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0 12px"
    height: "40px"
  panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    padding: "20px"
  panel-quiet:
    backgroundColor: "{colors.surface-2}"
    rounded: "{rounded.lg}"
  nav-sidebar:
    backgroundColor: "{colors.night}"
    textColor: "{colors.night-muted}"
    width: "16rem"
  nav-item-active:
    backgroundColor: "{colors.night-3}"
    textColor: "{colors.night-ink}"
  segmented:
    backgroundColor: "{colors.surface-2}"
    rounded: "{rounded.md}"
    padding: "2px"
  segmented-selected:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
  switch-on:
    backgroundColor: "{colors.primary}"
    rounded: "{rounded.full}"
    width: "40px"
    height: "24px"
  switch-off:
    backgroundColor: "{colors.line-strong}"
    rounded: "{rounded.full}"
    width: "40px"
    height: "24px"
  tooltip:
    backgroundColor: "{colors.night}"
    textColor: "{colors.night-ink}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  dialog:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.xl}"
    padding: "20px 24px"
  code-inline:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink-2}"
    typography: "{typography.mono}"
    rounded: "{rounded.xs}"
    padding: "2px 6px"
---

# Design System: EDI Validator

## Overview

**Creative North Star: "La piste de contrôle"**

EDI Validator est un outil de vérification, pas une vitrine. Son système visuel tient en une idée : chaque écran montre ce qui a réellement été exécuté, dans l'ordre où cela a été exécuté, et dit franchement ce qui ne l'a pas été. La signature est la piste de contrôle (fichier, identification, structure XSD, règles métier, analyse des anomalies, rapport), un fil de six étapes où le trait reste plein tant que le contrôle avance et devient pointillé dès qu'une étape n'a pas été exécutée. Tout le reste de l'interface est sobre pour lui laisser la parole.

Le monde est celui d'une application européenne de conformité B2B, sobre et mûre : barre latérale bleu nuit (#15283F) pour l'identité et la navigation, barre supérieure blanche, zone de travail gris très clair (#F5F7FA) et surfaces blanches, bleu primaire (#2563EB) réservé aux actions, teal analytique (#0F766E) réservé à l'analyse statistique des montants. Les filets sont fins (#E2E8F0), les ombres minimales, les cartes à coins de 8 px. La densité est celle d'une application métier : texte courant à 15 px, beaucoup de petits textes de 13 px, chiffres tabulaires partout où des valeurs se comparent. Aucun dégradé décoratif, aucun verre dépoli, aucune couleur néon. Deux thèmes complets existent (clair, sombre bleu nuit), choisis par l'attribut `data-theme` sur `<html>` depuis la préférence Clair / Sombre / Système.

Deux familles de couleur sémantique ne se croisent jamais : la conformité déterministe (vert, rouge, gris hachuré) et l'analyse statistique des montants (teal analytique). C'est la traduction visuelle du principe produit « la conformité et la priorité d'examen ne se mélangent jamais ».

**Key Characteristics:**
- Une seule signature, la piste de contrôle, déclinée en grand (rapport), moyen (dernier contrôle) et compact (listes).
- Bleu nuit structurant, surfaces blanches sur fond gris très clair, bleu primaire rare et toujours actionnable.
- Conformité : icône + libellé + teinte ; « Non évalué » est gris, pointillé ou hachuré, jamais vert.
- Analyse des montants : teal analytique, toujours présentée comme indépendante de la conformité.
- Inter pour toute l'interface, JetBrains Mono uniquement pour le XML, les chemins XPath et les identifiants techniques.
- Profondeur par filets et tons, ombres basses ; seules les fenêtres flottantes portent une ombre marquée.

## Colors

Une palette froide et posée : un bleu nuit profond, des neutres ardoise, un bleu primaire pour agir, un teal analytique pour l'analyse des montants, et des teintes sémantiques assourdies déclinées chacune en quatre rôles (plein, fond doux, encre, filet). Les valeurs du frontmatter sont celles du thème clair ; les valeurs sombres (citées ci-dessous) sont définies dans `src/styles/tokens.css` sous `:root[data-theme='dark']`. Les composants n'utilisent que ces variables, jamais une couleur en dur.

### Primary
- **Bleu primaire d'action** (`primary`, sombre #6ea2ff) : fond des boutons principaux, interrupteur activé, filtre sélectionné, liens, curseur et focus. Survol (`primary-hover`) et pression (`primary-press`). Texte sur bleu : `on-primary` (blanc en clair, #0a1630 en sombre).
- **Bleu doux et encre de bleu** (`primary-soft` / `primary-ink`) : recommandation d'une erreur, élément actif du menu mobile, filtre actif du tableau des erreurs, pastille « version corrigée », clés du JSON.

### Secondary
- **Bleu nuit d'identité** (`night`, `night-2`, `night-3`, `night-line` ; sombre #060c16 / #0d1726 / #142238 / #1b2a40) : barre latérale, barre de navigation mobile, infobulles, pastille du logo. `night-3` marque l'élément de navigation actif, `night-2` son survol.
- **Encres sur bleu nuit** (`night-ink`, `night-muted`) : libellés actif et inactif de la navigation (15,3:1 et 8,2:1 sur `night`).
- **Bleu de nuit** (`night-accent`, survol `night-accent-hover`, texte `night-on-accent`) : seul bleu posé sur le bleu nuit (icône de l'élément actif de la barre latérale, sélection du thème). Le bleu primaire, trop sombre, n'y est jamais posé.

### Tertiary
- **Teal analytique** (`prio`, `prio-soft`, `prio-ink`, `prio-line` ; sombre #3cc4b4 / #0e2a2a / #86dccf / #1f5550) : exclusivement l'analyse statistique des montants (pastille « Analyse statistique, indépendante de la conformité », niveaux Normal / Inhabituel, étape « Analyse des anomalies » de la piste). Le nom de jeton `prio` est historique.

### Semantic (conformité déterministe)
- **Vert conforme** (`ok` / `-soft` / `-ink` / `-line` ; sombre #7cc46b / #13271a / #a8db9a / #2c5233) : « Conforme sur le périmètre contrôlé », étapes réussies de la piste, filet supérieur du rapport conforme.
- **Rouge non conforme** (`err` / `-soft` / `-ink` / `-line` ; sombre #f27f71 / #2e1614 / #f8aba1 / #692b25) : « Non conforme », étapes en échec, bouton destructif.
- **Gris non évalué** (`neutral` / `-soft` / `-ink` / `-line` ; sombre #9aa4b3 / #192131 / #c6cdd7 / #364153) : « Non évalué », étapes non exécutées (anneau pointillé), hachures du filet de rapport et du segment « Non évaluées » du tableau de bord.
- **Ambre d'avertissement** (`warn` / `-soft` / `-ink` / `-line` ; sombre #e6a63b / #2a1f0c / #f1c477 / #5b4319) : ni conformité ni priorité ; il signale ce qui demande la vigilance du visiteur ou relève de la démonstration (bandeau et bouton du mode démonstration, marque « hors contrat », confirmation requise, lignes différentes dans la comparaison). Toujours encadré d'un filet pointillé quand il signale la démonstration.

Contrastes mesurés encre sur fond doux, thème clair puis sombre : vert 6,6 / 9,9 ; rouge 7,7 / 9,1 ; gris 8,0 / 10,1 ; ambre 7,1 / 9,9.

### Graphiques
- **Écart positif** (`chart-pos`, sombre #f0975c) : barres au-dessus de la référence, contribution qui pousse vers « anomalie ».
- **Écart négatif** (`chart-neg`, sombre #6fb4dc) : barres au-dessous de la référence, contribution qui pousse vers « normal ».
- **Grille, axes, neutre** (`chart-grid`, `chart-axis`, `chart-neutral`) : structure des graphiques, toujours en retrait.

### Neutral
- **Fond de l'application** (`ground`, #F5F7FA, sombre #0b1220) : fond de page et du `body`.
- **Surface** (`surface`, sombre #0f1928) : panneaux, champs, fenêtres.
- **Surfaces 2 et 3** (`surface-2`, `surface-3` ; sombre #142032 / #1a283c) : panneaux discrets, pieds de fenêtre, code en ligne, piste des jauges, squelettes, états survolés et pressés.
- **Filets** (`line`, `line-strong` ; sombre #233349 / #33465f) : bordures de panneaux et séparateurs ; `line-strong` pour les bordures de bouton secondaire, le trait plein de la piste et la barre de défilement.
- **Contour de champ** (`field-line`, sombre #627391) : seul contour des champs de saisie, 3,3:1 sur la surface claire, 3,7:1 en sombre.
- **Encres** (`ink`, `ink-2`, `muted` ; sombre #e8edf3 / #c3ccd8 / #98a4b6) : titres et texte principal (17,0:1), texte secondaire (10,2:1), notes et légendes (6,4:1 sur surface, 5,8:1 sur le fond de l'application).

### Brand
- **Couleurs fixes du logo** (`brand-night`, `brand-edge`, `brand-ivory`, `brand-teal`) : identiques dans les deux thèmes, réservées à la marque.

### Named Rules
**The Two Families Rule.** Vert, rouge et gris hachuré appartiennent à la seule conformité déterministe ; le teal analytique appartient à la seule analyse statistique. Une anomalie statistique ne prend jamais une teinte de conformité et n'est jamais présentée comme une erreur réglementaire.

**The Never-Green-Unless-Passed Rule.** « Non évalué », « non exécuté » et « désactivé » sont gris, pointillés ou hachurés. Le vert n'apparaît que pour une étape réellement réussie ou un statut `COMPLIANT` renvoyé par le serveur.

**The Blue Acts Rule.** Le bleu primaire signale ce qu'on peut faire (bouton principal, interrupteur, filtre, focus, lien). Il ne décrit jamais un résultat.

**The Night Accent Rule.** Sur le bleu nuit, seul `night-accent` est utilisé ; le bleu primaire n'est jamais posé sur `night`.

## Typography

**Display Font:** Inter 400, 500, 600 et 700 (repli system-ui, sans-serif), chargée localement via Fontsource.
**Body Font:** Inter, mêmes réglages.
**Label/Mono Font:** JetBrains Mono 400 et 500 (repli ui-monospace, Consolas, monospace).

**Character:** Une grotesque neutre et très lisible, choisie par le cahier des charges pour une application financière ; une mono technique, petite et sans ligatures, réservée au XML, aux chemins XPath et aux identifiants. La variante `cv11` d'Inter est active partout. Titres sobres : jamais de grand titre surdimensionné.

### Hierarchy
- **Display** (600, 22 px) : identifiant de facture en tête du résultat.
- **Headline** (600, 18 px) : titres de section de la page.
- **Title** (600, 16 px) : verdict, titres de sous-section, titres de fenêtre.
- **Body** (400, 15 px / 24 px) : texte courant ; paragraphes limités à 42 rem (`max-w-prose`).
- **Body small** (13 px / 20 px) : la taille la plus fréquente : boutons, navigation, descriptions, tableau des erreurs.
- **Caption** (12 px) : groupes de la barre latérale, notes de la piste, en-têtes de colonnes, pied de page.
- **Mono** (400, 12 px, interligne 1,6) : extraits XML, chemins, identifiants, noms de fichier.

Graisses en usage : 700 pour les chiffres clés, 600 pour les titres, boutons et pastilles, 500 pour la navigation. Les titres `h1`–`h4` sont équilibrés (`text-wrap: balance`) et resserrés à -0,011 em ; les paragraphes utilisent `text-wrap: pretty`.

### Named Rules
**The Tabular Figures Rule.** Toute valeur qui se compare (cellules de tableau, montants, compteurs, dates) utilise des chiffres tabulaires et alignés (`font-variant-numeric: tabular-nums lining-nums`).

**The Mono Is Evidence Rule.** JetBrains Mono est réservé aux objets techniques du document (chemin XML, code de règle, balise, empreinte, nom de fichier). Le code technique est secondaire : il accompagne une phrase en langage du visiteur, il ne la remplace jamais.

## Layout

Application à navigation latérale, page unique organisée en sections. À partir de 1024 px : barre latérale bleu nuit fixe de 16 rem (logo, navigation groupée Conformité / Analyse / Référence, état du service, choix du thème), puis une barre supérieure blanche de 56 px (fil d'Ariane de la section, nom du fichier affiché, bouton « Valider un document ») et la zone de travail. En dessous de 1024 px, la barre latérale est remplacée par un bouton de menu qui ouvre la même navigation dans un panneau latéral.

La zone de travail est centrée sur 72 rem maximum, avec des gouttières de 16 px (mobile), 24 px (640 px et plus) et 32 px (1024 px et plus). Les sections s'empilent à 48 px d'intervalle ; les panneaux ont 20 px de marge interne. Le rythme suit la grille de 4 px (4, 8, 12, 16, 20, 24, 32).

Les erreurs sont présentées dans un tableau recherchable : recherche plein texte, filtre par nature (Format, Contenu, Lecture du fichier) avec compteurs, ligne dépliable pour l'emplacement, les valeurs, la recommandation, l'extrait XML et les références techniques. En dessous de 768 px, chaque ligne s'empile (message, puis nature).

Points de rupture : ceux de Tailwind par défaut (640, 768, 1024, 1280 px).

## Elevation & Depth

Système à plat, structuré par filets et paliers de ton (`ground` → `surface` → `surface-2` → `surface-3`). Les panneaux portent une ombre ambiante à peine perceptible qui les décolle du fond gris très clair sans effet de carte flottante. Seuls les éléments réellement au-dessus de la page (fenêtre de dialogue, panneau latéral, infobulle) reçoivent une ombre marquée, accompagnée d'un voile (`--overlay`). En thème sombre, les ombres deviennent noires et plus denses, la profondeur reposant surtout sur les paliers de surface.

### Shadow Vocabulary
- **Repos** (`--shadow-1`, clair `0 1px 2px rgba(15,23,42,.04)`) : panneaux, bouton principal, option sélectionnée du sélecteur segmenté, pouce de l'interrupteur.
- **Flottant** (`--shadow-pop`, clair `0 4px 12px rgba(15,23,42,.08), 0 16px 32px -12px rgba(15,23,42,.18)`) : fenêtres, panneau latéral, infobulles.

### Named Rules
**The Low Shadow Rule.** Une surface posée sur la page n'a que l'ombre de repos ; l'ombre flottante est réservée à ce qui recouvre la page et s'accompagne toujours du voile. Aucune ombre décalée dure, aucun relief au survol.

## Shapes

Rayons retenus : 8 px pour les cartes, panneaux, fenêtres et grands boutons ; 6 px pour les boutons, champs, sélecteurs et blocs XML ; 4 px pour les pastilles ; 3 px pour le code en ligne et le contour de focus ; cercle complet seulement pour les interrupteurs, jauges, points d'état et nœuds de la piste. Les bordures sont d'un pixel (`line`) ; seuls les nœuds de la piste ont un anneau de 2 px.

Le langage des traits porte du sens : **plein** pour ce qui a été exécuté, **pointillé** (`dashed`) pour ce qui ne l'a pas été ou relève de la démonstration, **pointillé fin** (`dotted`) pour une capacité désactivée, **hachures** à 135° (traits de 2 px tous les 6 px, gris à 26 %) pour « non évalué », lisibles sans couleur à l'impression et en couleurs forcées.

Le logo est un « E » de trois rails arrondis (trait de 2,6 sur une grille de 32) dont le rail inférieur se prolonge en coche de validation bleu clair (`brand-teal`, nom historique), contenu dans une pastille bleu nuit de rayon 8 sur 32 à filet `brand-edge`.

## Components

### Piste de contrôle (signature)
Six étapes fixes, dans l'ordre du service : Fichier, Identification, Structure XSD, Règles métier, Analyse des anomalies, Rapport. Chaque état recopie un champ du rapport serveur, aucune décision n'est prise dans l'interface.
- **Nœuds** (24 px, anneau 2 px, glyphe SVG 12 px) : réussi = plein vert avec coche ; en échec = plein rouge avec croix ; non exécuté = anneau gris pointillé sur surface avec tiret ; désactivé = anneau `line-strong` en pointillé fin avec tiret muet ; signal disponible = anneau teal analytique sur fond teal doux ; indisponible = anneau teal clair pointillé.
- **Liaisons** : trait de 2 px `line-strong` entre étapes exécutées ; à partir de la première étape non exécutée, trait pointillé `neutral-line`.
- **Textes** : libellé d'étape 13 px gras en `ink`, note 12 px en `muted`, état énoncé en clair pour les lecteurs d'écran.
- **Compacte** (listes) : points de 8 px reliés par des traits de 8 px, l'ensemble exposé comme une image avec un résumé textuel complet.

### Buttons
- **Shape :** rayon 6 px (8 px en grande taille) ; hauteurs 32 / 40 / 48 px, marges 12 / 16 / 20 px, texte 13 px (16 px en grande taille), graisse 600.
- **Primary :** fond bleu primaire, texte `on-primary`, ombre de repos ; survol `primary-hover`, pression `primary-press`.
- **Secondary (par défaut) :** fond surface, filet `line-strong` ; au survol le filet passe à `ink-2` et le fond à `surface-2`.
- **Ghost :** texte `ink-2`, fond `surface-2` au survol.
- **Quiet :** texte `primary-ink`, fond `primary-soft` au survol ; actions secondaires liées à une correction.
- **Danger :** fond `err`, texte blanc (texte `ground` en sombre), assombri au survol.
- **Transitions :** fond, filet, couleur, ombre et filtre en 120 ms, courbe `ease-out`. Désactivé : opacité 45 %, sans ombre. Chargement : icône de rotation à la place de l'icône, `aria-busy`.
- **Focus :** contour 2 px `focus` décalé de 2 px, sur tout élément focalisable.

### Badges (pastilles)
- **Style :** étiquette à coins de 4 px, filet de la teinte, fond doux, encre de la teinte, graisse 600 ; tailles 24 / 28 / 36 px (la grande taille autorise deux lignes).
- **Tons :** `ok`, `err`, `neutral` (conformité), `prio` (analyse statistique), `warn` (vigilance), `primary` (état de version, sans filet), `plain` (surface 2).
- **Statut de conformité :** toujours icône (cercle coché, cercle barré, cercle pointillé) + libellé. **Priorité :** toujours barres de signal (une à quatre sur quatre, les autres à 25 % d'opacité) + libellé.

### Cards / Containers
- **Panel :** surface, filet `line`, rayon 8 px, ombre de repos ; en-tête titre + description sous un filet, corps à 20 px.
- **Panel discret :** `surface-2`, filet, rayon 8 px, sans ombre.
- **Filet de verdict :** bande de 4 px en tête de la synthèse du rapport, verte, rouge, ou hachurée sur gris doux pour « non évalué ».
- **Bloc XML :** mono 12 px, `surface-2`, filet, rayon 6 px, défilement horizontal, sans retour à la ligne.

### Inputs / Fields
- **Style :** 40 px de haut, marge 12 px, fond surface, filet `field-line`, rayon 6 px, curseur bleu.
- **Survol :** filet `ink-2`. **Focus :** filet `focus` et halo de 3 px `focus-halo`.

### Segmented control
Groupe radio sur fond `surface-2` à filet, marge 2 px ; option sélectionnée en surface avec ombre de repos et texte `ink`, autres en `muted`. Navigation par flèches. Hauteurs 28 / 32 px.

### Switch
Piste de 40 × 24 px, bleue activée, `line-strong` désactivée ; pouce blanc de 20 px avec ombre de repos, glissement en 180 ms `ease-out`. Libellé et description à gauche.

### Tabs
Onglets de 44 px de haut en 13 px gras, `muted` au repos, `ink` actifs, soulignés par une barre bleue de 2 px ; compteur `surface-2` qui passe en `primary-soft` sur l'onglet actif. Contenu révélé avec l'animation d'entrée.

### Dialog et Sheet
- **Dialog :** centré, rayon 8 px, filet, ombre flottante, voile ; en-tête titre 18 px + bouton de fermeture 36 px, pied sur `surface-2` avec actions alignées à droite. Largeur 32 rem (42 rem en version large, 64 rem pour l'affichage des rapports PDF et JSON).
- **Sheet :** panneau latéral droit de 28 rem pleine hauteur, filet gauche, ombre flottante ; entre en glissant de 24 px en 260 ms `ease-out`.

### Tooltip
Fond bleu nuit, texte `night-ink` 12 px, rayon 6 px, ombre flottante, délai 250 ms, flèche bleu nuit.

### Navigation
Barre latérale bleu nuit : logo, groupes Conformité / Analyse / Référence en légende 12 px `night-muted`, liens de 36 px avec icône Lucide en `night-muted`, survol `night-2`, actif en `night-3` avec icône `night-accent` (aucun indicateur de bord coloré). Pied : état du service (point vert, ambre ou rouge selon `GET /health`) et sélecteur de thème. Mobile : même navigation dans un panneau latéral sur fond clair, élément actif en `primary-soft`.

### Logo
Marque « E à coche » en quatre variantes (`LogoMark`) : **contenue** (pastille bleu nuit, rails clairs, coche bleu clair de marque), **inversée** (rails clairs et coche bleu clair de marque, sans pastille, pour un fond sombre), **glyphe** (rails `ink`, coche `primary`, sur fond clair), **monochrome** (`currentColor`). Mot-symbole « **EDI** Validator » en Inter, EDI en 700, Validator en 600, -0,02 em. Fichiers livrés : `public/brand/edi-mark.svg`, `edi-mark-glyph.svg`, `edi-mark-mono.svg`.

### Mouvement
Durées 120 ms (états), 180 ms (interrupteur, divulgation, voile), 240 ms (entrée de contenu, panneau latéral, changement de thème) ; courbe `ease-out` (0.16, 1, 0.3, 1), `ease-in-out` pour la barre indéterminée. Entrée de contenu : fondu et montée de 4 px. Avec `prefers-reduced-motion`, les durées `--dur-*` (utilisées aussi par les utilitaires `duration-1/2/3`) passent à zéro, l'animation d'entrée ainsi que celles des fenêtres et du panneau latéral sont supprimées, et la barre indéterminée est ralentie à 4 s.

## Do's and Don'ts

### Do:
- **Do** afficher chaque statut de conformité avec son icône et son libellé, jamais par la seule couleur.
- **Do** montrer la piste de contrôle partout où un résultat est présenté : grande dans le rapport, moyenne pour le dernier contrôle, compacte dans les listes.
- **Do** passer le trait de la piste en pointillé dès la première étape non exécutée.
- **Do** utiliser les hachures pour tout volume ou état « non évalué ».
- **Do** réserver JetBrains Mono aux objets du XML et l'accompagner d'une phrase en langage du visiteur.
- **Do** utiliser les jetons de `tokens.css` pour toute couleur, y compris dans les graphiques (`chart-pos`, `chart-neg`).
- **Do** afficher uniquement des données renvoyées par le service : aucune statistique, aucun score ni aucun profil inventé.

### Don't:
- **Don't** colorer en vert un document « non évalué » ou une étape non exécutée.
- **Don't** utiliser le teal analytique pour une conformité, ni présenter une anomalie statistique comme une erreur réglementaire.
- **Don't** poser le bleu primaire sur le bleu nuit ; utiliser `night-accent`.
- **Don't** utiliser le bleu primaire pour décrire un résultat ; il désigne une action.
- **Don't** utiliser de dégradé décoratif, de verre dépoli, de couleur néon, d'emoji ni de titre surdimensionné.
- **Don't** ajouter de badge évoquant une certification officielle ni de logo institutionnel.
- **Don't** placer de surtitre en capitales au-dessus d'un titre ; les capitales espacées ne servent qu'aux légendes de groupes de réglages.
- **Don't** donner une ombre flottante à un panneau posé sur la page, ni une ombre décalée dure.
