---
name: EDI Validator
description: Validation de factures électroniques XML qui montre ce qui a réellement été contrôlé.
colors:
  brand-night: "#0e1a2b"
  brand-edge: "#2a3d58"
  brand-ivory: "#f5f3ee"
  brand-teal: "#3cc0b1"
  ground: "#f4f2ec"
  surface: "#fffefb"
  surface-2: "#efede7"
  surface-3: "#e6e3db"
  line: "#dedacf"
  line-strong: "#c3beb1"
  field-line: "#8a8e97"
  ink: "#121c2b"
  ink-2: "#354154"
  muted: "#545f71"
  night: "#0e1a2b"
  night-2: "#15243a"
  night-3: "#1d3049"
  night-line: "#263a55"
  night-ink: "#edf0f5"
  night-muted: "#a7b2c4"
  night-accent: "#3cc0b1"
  night-accent-hover: "#5acdc0"
  night-on-accent: "#03201d"
  teal: "#0b7a72"
  teal-hover: "#096760"
  teal-press: "#07544e"
  teal-soft: "#dcefeb"
  teal-ink: "#075049"
  on-teal: "#ffffff"
  ok: "#2c7a2c"
  ok-soft: "#e5f1df"
  ok-ink: "#215f21"
  ok-line: "#b6d6ab"
  err: "#b42318"
  err-soft: "#fce9e6"
  err-ink: "#8e1c13"
  err-line: "#efbab2"
  neutral: "#596273"
  neutral-soft: "#eaecef"
  neutral-ink: "#3e4655"
  neutral-line: "#c7ccd4"
  warn: "#9c5800"
  warn-soft: "#fbefd8"
  warn-ink: "#774300"
  warn-line: "#e8c98d"
  prio: "#6a3f9f"
  prio-soft: "#efe8f7"
  prio-ink: "#512d7c"
  prio-line: "#d2c2e9"
  chart-grid: "#e4e0d6"
  chart-axis: "#8a8f99"
  chart-pos: "#b8541d"
  chart-neg: "#2a6f97"
  chart-neutral: "#a9adb5"
  focus: "#0b7a72"
  selection: "#c9e7e1"
typography:
  display:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 800
    lineHeight: 1.08
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    lineHeight: "2.15rem"
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: "1.6rem"
    letterSpacing: "-0.015em"
  title-section:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: "1.55rem"
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: "1.5rem"
    fontFeature: "'cv11', 'ss01'"
  body-sm:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: "1.25rem"
  caption:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: "1.1rem"
  label:
    fontFamily: "Manrope Variable, Manrope, system-ui, sans-serif"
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
  xs: "4px"
  sm: "6px"
  md: "8px"
  lg: "12px"
  xl: "16px"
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
    backgroundColor: "{colors.teal}"
    textColor: "{colors.on-teal}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.teal-hover}"
  button-primary-active:
    backgroundColor: "{colors.teal-press}"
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
    textColor: "{colors.teal-ink}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-quiet-hover:
    backgroundColor: "{colors.teal-soft}"
  button-danger:
    backgroundColor: "{colors.err}"
    textColor: "{colors.on-teal}"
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
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "28px"
  badge-err:
    backgroundColor: "{colors.err-soft}"
    textColor: "{colors.err-ink}"
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "28px"
  badge-neutral:
    backgroundColor: "{colors.neutral-soft}"
    textColor: "{colors.neutral-ink}"
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "28px"
  badge-prio:
    backgroundColor: "{colors.prio-soft}"
    textColor: "{colors.prio-ink}"
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "28px"
  badge-warn:
    backgroundColor: "{colors.warn-soft}"
    textColor: "{colors.warn-ink}"
    rounded: "{rounded.full}"
    padding: "0 10px"
    height: "28px"
  badge-teal:
    backgroundColor: "{colors.teal-soft}"
    textColor: "{colors.teal-ink}"
    rounded: "{rounded.full}"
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
    width: "15.5rem"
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
    backgroundColor: "{colors.teal}"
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

Le monde est celui d'un bureau d'expertise calme : bleu nuit pour l'identité et la navigation, ivoire et gris très clair pour les surfaces de travail, teal réservé aux actions principales. Les filets sont fins, les ombres basses, les rayons de 8 à 12 px. La densité est celle d'une application métier : texte courant à 15 px, beaucoup de petits textes de 13 px, chiffres tabulaires partout où des valeurs se comparent. Deux thèmes complets existent (clair ivoire, sombre bleu nuit), choisis par l'attribut `data-theme` sur `<html>` depuis la préférence Clair / Sombre / Système.

Deux familles de couleur sémantique ne se croisent jamais : la conformité déterministe (vert, rouge, gris hachuré) et la priorité d'examen statistique (prune, lue par des barres de signal). C'est la traduction visuelle du principe produit « la conformité et la priorité d'examen ne se mélangent jamais ».

**Key Characteristics:**
- Une seule signature, la piste de contrôle, déclinée en grand (rapport), moyen (dernier contrôle) et compact (listes).
- Bleu nuit structurant, surfaces ivoire, teal rare et toujours actionnable.
- Conformité : icône + libellé + teinte ; « Non évalué » est gris, pointillé ou hachuré, jamais vert.
- Priorité d'examen : prune + barres de signal, jamais une couleur de conformité.
- Manrope pour toute l'interface, JetBrains Mono uniquement pour les chemins XML, codes de règle et empreintes.
- Profondeur par filets et tons, ombres basses ; seules les fenêtres flottantes portent une ombre marquée.

## Colors

Une palette froide et posée : un bleu nuit profond, des neutres ivoire légèrement chauds, un teal sourd pour agir, et des teintes sémantiques assourdies déclinées chacune en quatre rôles (plein, fond doux, encre, filet). Les valeurs du frontmatter sont celles du thème clair ; les valeurs sombres (citées ci-dessous) sont définies dans `src/styles/tokens.css` sous `:root[data-theme='dark']`. Les composants n'utilisent que ces variables, jamais une couleur en dur.

### Primary
- **Teal d'action** (clair `teal`, sombre #3cc0b1) : fond des boutons principaux, interrupteur activé, soulignement de l'onglet actif, barre indéterminée de progression, couleur du focus. Survol (`teal-hover`, sombre #5acdc0) et pression (`teal-press`, sombre #2aa597) assombrissent en clair, éclaircissent en sombre. Texte sur teal : `on-teal` (blanc en clair, #03201d en sombre), contraste mesuré 5,2:1 en clair et 7,6:1 en sombre.
- **Teal doux et encre de teal** (`teal-soft` / `teal-ink`, sombre #0f2e2c / #84ddd2) : pastille « Version corrigée », compteur de l'onglet actif, survol du bouton discret, liens (`teal-ink` souligné, 9,2:1 sur la surface claire).

### Secondary
- **Bleu nuit d'identité** (`night`, `night-2`, `night-3`, `night-line` ; sombre #060c16 / #0d1726 / #142238 / #1b2a40) : barre latérale, barre de navigation mobile, infobulles, pastille du logo. `night-3` marque l'élément de navigation actif, `night-2` son survol.
- **Encres sur bleu nuit** (`night-ink`, `night-muted`) : libellés actif et inactif de la navigation (15,3:1 et 8,2:1 sur `night`).
- **Teal de nuit** (`night-accent`, identique dans les deux thèmes, survol `night-accent-hover`, texte `night-on-accent`) : seul teal posé sur le bleu nuit (bouton « Valider un document » de la barre latérale, indicateur vertical de l'élément actif, icône active de la barre mobile). Le teal d'action, trop sombre, n'y est jamais posé.

### Tertiary
- **Prune de priorité** (`prio`, `prio-soft`, `prio-ink`, `prio-line` ; sombre #b897e8 / #221936 / #d4bff4 / #4a366f) : exclusivement la priorité d'examen issue de l'analyse statistique (pastille de priorité, étape « Analyse des anomalies » de la piste). Encre sur fond doux : 8,7:1 en clair, 10,0:1 en sombre.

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
- **Fond ivoire** (`ground`, sombre #0a121e) : fond de page et du `body`.
- **Surface** (`surface`, sombre #0f1928) : panneaux, champs, fenêtres.
- **Surfaces 2 et 3** (`surface-2`, `surface-3` ; sombre #142032 / #1a283c) : panneaux discrets, pieds de fenêtre, code en ligne, piste des jauges, squelettes, états survolés et pressés.
- **Filets** (`line`, `line-strong` ; sombre #233349 / #33465f) : bordures de panneaux et séparateurs ; `line-strong` pour les bordures de bouton secondaire, le trait plein de la piste et la barre de défilement.
- **Contour de champ** (`field-line`, sombre #627391) : seul contour des champs de saisie, 3,3:1 sur la surface claire, 3,7:1 en sombre.
- **Encres** (`ink`, `ink-2`, `muted` ; sombre #e8edf3 / #c3ccd8 / #98a4b6) : titres et texte principal (17,0:1), texte secondaire (10,2:1), notes et légendes (6,4:1 sur surface, 5,8:1 sur le fond ivoire).

### Brand
- **Couleurs fixes du logo** (`brand-night`, `brand-edge`, `brand-ivory`, `brand-teal`) : identiques dans les deux thèmes, réservées à la marque.

### Named Rules
**The Two Families Rule.** Vert, rouge et gris hachuré appartiennent à la seule conformité déterministe ; la prune appartient à la seule priorité d'examen. Une priorité ne prend jamais une teinte de conformité, une conformité ne prend jamais la prune.

**The Never-Green-Unless-Passed Rule.** « Non évalué », « non exécuté » et « désactivé » sont gris, pointillés ou hachurés. Le vert n'apparaît que pour une étape réellement réussie ou un statut `COMPLIANT` renvoyé par le serveur.

**The Teal Acts Rule.** Le teal signale ce qu'on peut faire (bouton principal, interrupteur, onglet actif, focus, lien). Il ne décrit jamais un résultat.

**The Night Accent Rule.** Sur le bleu nuit, seul `night-accent` est utilisé ; le teal d'action n'est jamais posé sur `night`.

## Typography

**Display Font:** Manrope Variable (repli Manrope, system-ui, sans-serif), chargé localement via Fontsource.
**Body Font:** Manrope Variable, mêmes réglages.
**Label/Mono Font:** JetBrains Mono 400 et 500 (repli ui-monospace, Consolas, monospace).

**Character:** Une grotesque géométrique ouverte et chaleureuse, serrée dans les grands titres, qui porte toute l'interface ; une mono technique, petite et sans ligatures, qui ne sert qu'aux objets du XML. Les variantes `cv11` et `ss01` de Manrope sont actives partout.

### Hierarchy
- **Display** (800, 36 px, interligne 1,08, -0,03 em ; jusqu'à 2,6 rem au-delà de 640 px) : la promesse du tableau de bord et les grands chiffres de synthèse ; limité à 18 caractères de large pour la promesse.
- **Headline** (800, 28 px, -0,025 em) : titre de page (Historique, Comparer) et identifiant de facture en tête du rapport.
- **Title** (700, 18 px) : titre de la barre supérieure, titres de fenêtre et de panneau latéral, phrase de verdict du rapport. Variante 22 px (700) pour les écrans d'état (session expirée, validation en cours).
- **Section title** (700, 16 px) : en-tête des panneaux `Section`.
- **Body** (400, 15 px / 24 px) : texte courant ; paragraphes explicatifs limités à 42 rem (`max-w-prose`).
- **Body small** (13 px / 20 px) : la taille la plus fréquente de l'interface, boutons, onglets, descriptions, tableaux.
- **Caption** (12 px) : notes sous les étapes de la piste, infobulles, pied de page.
- **Label** (600, 11 px, capitales, +0,06 em, couleur `muted`) : uniquement les légendes de groupes de réglages (`fieldset` du panneau de démonstration, menu de thème). Jamais au-dessus d'un titre.
- **Mono** (400, 12 px, interligne 1,6) : extraits XML, chemins, codes de règle, noms de fichier, empreintes.

Graisses en usage : 800 pour les grands titres, 700 pour les titres et chiffres clés, 600 pour les boutons, onglets et pastilles, 500 rarement. Les titres `h1`–`h4` sont équilibrés (`text-wrap: balance`) et resserrés à -0,015 em ; les paragraphes utilisent `text-wrap: pretty`.

### Named Rules
**The Tabular Figures Rule.** Toute valeur qui se compare (cellules de tableau, montants, compteurs, dates) utilise des chiffres tabulaires et alignés (`font-variant-numeric: tabular-nums lining-nums`).

**The Mono Is Evidence Rule.** JetBrains Mono est réservé aux objets techniques du document (chemin XML, code de règle, balise, empreinte, nom de fichier). Le code technique est secondaire : il accompagne une phrase en langage du visiteur, il ne la remplace jamais.

## Layout

Application à navigation latérale. À partir de 1024 px, une grille à deux colonnes : barre latérale bleu nuit de 15,5 rem, puis la zone de travail. En dessous, la barre latérale disparaît au profit d'une barre de navigation fixe en bas d'écran (cinq destinations, 64 px de haut, marge de zone sûre) et d'un logo dans la barre supérieure.

La zone de travail est centrée sur 76 rem maximum (`max-w-page`), avec des gouttières de 16 px (mobile), 24 px (640 px et plus) et 32 px (1024 px et plus). La barre supérieure mesure 64 px. Les blocs d'une page s'empilent à 24 px d'intervalle ; les panneaux ont 20 px de marge interne (24 px pour la synthèse du rapport au-delà de 640 px), leur en-tête 20 px × 16 px sous un filet. Le rythme suit la grille de 4 px (4, 8, 12, 16, 20, 24, 32).

La piste de contrôle grande taille passe de 2 colonnes (mobile) à 3 (640 px) puis 6 (1024 px) ; le trait de liaison entre nœuds n'apparaît qu'en 6 colonnes. La synthèse du rapport passe en deux colonnes 1,5 fr / 1 fr à 1024 px (verdict à gauche, priorité et prochaine action à droite).

Points de rupture : ceux de Tailwind par défaut (640, 768, 1024 px), principalement 640 et 1024.

## Elevation & Depth

Système à plat, structuré par filets et paliers de ton (`ground` → `surface` → `surface-2` → `surface-3`). Les panneaux portent une ombre ambiante à peine perceptible qui les décolle du fond ivoire sans effet de carte flottante. Seuls les éléments réellement au-dessus de la page (fenêtre de dialogue, panneau latéral, infobulle) reçoivent une ombre marquée, accompagnée d'un voile (`--overlay`). En thème sombre, les ombres deviennent noires et plus denses, la profondeur reposant surtout sur les paliers de surface.

### Shadow Vocabulary
- **Repos** (`--shadow-1`, clair `0 1px 2px rgba(14,26,43,.06), 0 1px 1px rgba(14,26,43,.03)`) : panneaux, bouton principal, option sélectionnée du sélecteur segmenté, pouce de l'interrupteur.
- **Flottant** (`--shadow-pop`, clair `0 2px 6px rgba(14,26,43,.08), 0 18px 40px -12px rgba(14,26,43,.3)`) : fenêtres, panneau latéral, infobulles.

### Named Rules
**The Low Shadow Rule.** Une surface posée sur la page n'a que l'ombre de repos ; l'ombre flottante est réservée à ce qui recouvre la page et s'accompagne toujours du voile. Aucune ombre décalée dure, aucun relief au survol.

## Shapes

Rayons doux et réguliers : 8 px pour les boutons, champs, sélecteurs et blocs XML ; 12 px pour les panneaux et les grands boutons ; 16 px pour les fenêtres de dialogue ; 4 px pour le code en ligne, les touches et le contour de focus ; pilule complète pour les pastilles, compteurs, interrupteurs, jauges et nœuds de la piste. Les bordures sont d'un pixel (`line`) ; seuls les nœuds de la piste ont un anneau de 2 px.

Le langage des traits porte du sens : **plein** pour ce qui a été exécuté, **pointillé** (`dashed`) pour ce qui ne l'a pas été ou relève de la démonstration, **pointillé fin** (`dotted`) pour une capacité désactivée, **hachures** à 135° (traits de 2 px tous les 6 px, gris à 26 %) pour « non évalué », lisibles sans couleur à l'impression et en couleurs forcées.

Le logo est un « E » de trois rails arrondis (trait de 2,6 sur une grille de 32) dont le rail inférieur se prolonge en coche de validation teal, contenu dans une pastille bleu nuit de rayon 8 sur 32 à filet `brand-edge`.

## Components

### Piste de contrôle (signature)
Six étapes fixes, dans l'ordre du service : Fichier, Identification, Structure XSD, Règles métier, Analyse des anomalies, Rapport. Chaque état recopie un champ du rapport serveur, aucune décision n'est prise dans l'interface.
- **Nœuds** (24 px, anneau 2 px, glyphe SVG 12 px) : réussi = plein vert avec coche ; en échec = plein rouge avec croix ; non exécuté = anneau gris pointillé sur surface avec tiret ; désactivé = anneau `line-strong` en pointillé fin avec tiret muet ; signal disponible = anneau prune sur fond prune doux avec barres de signal ; indisponible = anneau prune clair pointillé.
- **Liaisons** : trait de 2 px `line-strong` entre étapes exécutées ; à partir de la première étape non exécutée, trait pointillé `neutral-line`.
- **Textes** : libellé d'étape 13 px gras en `ink`, note 12 px en `muted`, état énoncé en clair pour les lecteurs d'écran.
- **Compacte** (listes) : points de 8 px reliés par des traits de 8 px, l'ensemble exposé comme une image avec un résumé textuel complet.

### Buttons
- **Shape :** rayon 8 px (12 px en grande taille) ; hauteurs 32 / 40 / 48 px, marges 12 / 16 / 20 px, texte 13 px (16 px en grande taille), graisse 600.
- **Primary :** fond teal, texte `on-teal`, ombre de repos ; survol `teal-hover`, pression `teal-press`.
- **Secondary (par défaut) :** fond surface, filet `line-strong` ; au survol le filet passe à `ink-2` et le fond à `surface-2`.
- **Ghost :** texte `ink-2`, fond `surface-2` au survol.
- **Quiet :** texte `teal-ink` (teal en sombre), fond `teal-soft` au survol ; actions secondaires liées à une correction.
- **Danger :** fond `err`, texte blanc (texte `ground` en sombre), assombri au survol.
- **Transitions :** fond, filet, couleur, ombre et filtre en 120 ms, courbe `ease-out`. Désactivé : opacité 45 %, sans ombre. Chargement : icône de rotation à la place de l'icône, `aria-busy`.
- **Focus :** contour 2 px `focus` décalé de 2 px, sur tout élément focalisable.

### Badges (pastilles)
- **Style :** pilule à filet de la teinte, fond doux, encre de la teinte, graisse 600 ; tailles 24 / 28 / 36 px (la grande taille autorise deux lignes).
- **Tons :** `ok`, `err`, `neutral` (conformité), `prio` (priorité), `warn` (vigilance), `teal` (état de version, sans filet), `plain` (surface 2).
- **Statut de conformité :** toujours icône (cercle coché, cercle barré, cercle pointillé) + libellé. **Priorité :** toujours barres de signal (une à quatre sur quatre, les autres à 25 % d'opacité) + libellé.

### Cards / Containers
- **Panel :** surface, filet `line`, rayon 12 px, ombre de repos ; en-tête titre + description sous un filet, corps à 20 px.
- **Panel discret :** `surface-2`, filet, rayon 12 px, sans ombre.
- **Filet de verdict :** bande de 4 px en tête de la synthèse du rapport, verte, rouge, ou hachurée sur gris doux pour « non évalué ».
- **Bloc XML :** mono 12 px, `surface-2`, filet, rayon 8 px, défilement horizontal, sans retour à la ligne.

### Inputs / Fields
- **Style :** 40 px de haut, marge 12 px, fond surface, filet `field-line`, rayon 8 px, curseur teal.
- **Survol :** filet `ink-2`. **Focus :** filet `focus` et halo de 3 px `focus-halo`.

### Segmented control
Groupe radio sur fond `surface-2` à filet, marge 2 px ; option sélectionnée en surface avec ombre de repos et texte `ink`, autres en `muted`. Navigation par flèches. Hauteurs 28 / 32 px.

### Switch
Piste de 40 × 24 px, teal activée, `line-strong` désactivée ; pouce blanc de 20 px avec ombre de repos, glissement en 180 ms `ease-out`. Libellé et description à gauche.

### Tabs
Onglets de 44 px de haut en 13 px gras, `muted` au repos, `ink` actifs, soulignés par une barre teal de 2 px arrondie ; compteur en pilule `surface-2` qui passe en `teal-soft` sur l'onglet actif. Contenu révélé avec l'animation d'entrée.

### Dialog et Sheet
- **Dialog :** centré, rayon 16 px, filet, ombre flottante, voile ; en-tête titre 18 px + bouton de fermeture 36 px, pied sur `surface-2` avec actions alignées à droite. Largeur 32 rem (42 rem en version large).
- **Sheet :** panneau latéral droit de 28 rem pleine hauteur, filet gauche, ombre flottante ; entre en glissant de 24 px en 260 ms `ease-out`.

### Tooltip
Fond bleu nuit, texte `night-ink` 12 px, rayon 8 px, ombre flottante, délai 250 ms, flèche bleu nuit.

### Navigation
Barre latérale bleu nuit : logo, bouton « Valider un document » en `night-accent`, liens en `night-muted`, survol `night-2`, actif en `night-3` avec un indicateur vertical teal de nuit de 3 px. Mobile : barre fixe en bas, icône dans une pilule `night-3` à l'état actif, icône active en `night-accent`.

### Logo
Marque « E à coche » en quatre variantes (`LogoMark`) : **contenue** (pastille bleu nuit, rails ivoire, coche teal de marque), **inversée** (rails ivoire et coche teal de marque, sans pastille, pour un fond sombre), **glyphe** (rails `ink`, coche `teal`, sur fond clair), **monochrome** (`currentColor`). Mot-symbole « **EDI** Validator » en Manrope, EDI en 800, Validator en 600, -0,02 em. Fichiers livrés : `public/brand/edi-mark.svg`, `edi-mark-glyph.svg`, `edi-mark-mono.svg`.

### Mouvement
Durées 120 ms (états), 180 ms (interrupteur, divulgation, voile), 260 ms (entrée de contenu, panneau latéral, changement de thème) ; courbe `ease-out` (0.16, 1, 0.3, 1), `ease-in-out` pour la barre indéterminée. Entrée de contenu : fondu et montée de 4 px. Avec `prefers-reduced-motion`, les durées `--dur-*` (utilisées aussi par les utilitaires `duration-1/2/3`) passent à zéro, l'animation d'entrée ainsi que celles des fenêtres et du panneau latéral sont supprimées, et la barre indéterminée est ralentie à 4 s.

## Do's and Don'ts

### Do:
- **Do** afficher chaque statut de conformité avec son icône et son libellé, jamais par la seule couleur.
- **Do** montrer la piste de contrôle partout où un résultat est présenté : grande dans le rapport, moyenne pour le dernier contrôle, compacte dans les listes.
- **Do** passer le trait de la piste en pointillé dès la première étape non exécutée.
- **Do** utiliser les hachures pour tout volume ou état « non évalué ».
- **Do** réserver JetBrains Mono aux objets du XML et l'accompagner d'une phrase en langage du visiteur.
- **Do** utiliser les jetons de `tokens.css` pour toute couleur, y compris dans les graphiques (`chart-pos`, `chart-neg`).
- **Do** encadrer d'un filet pointillé ambre tout ce qui relève de la démonstration ou d'une donnée hors contrat.

### Don't:
- **Don't** colorer en vert un document « non évalué » ou une étape non exécutée.
- **Don't** utiliser la prune pour une conformité, ni le vert, le rouge ou le gris pour une priorité d'examen.
- **Don't** poser le teal d'action sur le bleu nuit ; utiliser `night-accent`.
- **Don't** utiliser le teal pour décrire un résultat ; il désigne une action.
- **Don't** ajouter de badge évoquant une certification officielle ni de logo institutionnel.
- **Don't** placer de surtitre en capitales au-dessus d'un titre ; les capitales espacées ne servent qu'aux légendes de groupes de réglages.
- **Don't** donner une ombre flottante à un panneau posé sur la page, ni une ombre décalée dure.
