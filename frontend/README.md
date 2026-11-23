# EDI Validator — interface web (page unique visiteur, branchée sur l'API)

**Branche `feature/ui-api-integration`** (depuis `feature/ui-ux-prototype` @ `6f9c9534`) : la conception du prototype
(nuit, ivoire, teal ; Manrope) est conservée et l'interface est raccordée au service FastAPI réel
(`feature/security-hardening` @ `4177c593`).

- **Par défaut : service réel**, une seule page organisée en sections : Valider, Résultat, Correction assistée
  (avec comparaison avant / après), Analyse des anomalies, Sources. Client : `src/api/realApi.ts`.
- **Démonstration** (prototype multipage d'origine, données synthétiques, aucun appel réseau) : `VITE_USE_DEMO=true`.
- En développement, Vite relaie `/api/*` vers `http://127.0.0.1:8000` (variable `EDI_API_TARGET` pour un autre
  hôte) : même origine, donc cookie de session et contrôle d'origine sans CORS. En production, `VITE_API_BASE_URL`.
- Les fonctions avancées affichées (correction, application groupée, analyse, explication) sont lues dans
  `GET /health`, jamais supposées. Mode public : le jeton CSRF de `GET /session` reste en mémoire et accompagne
  chaque écriture.
- Exemples proposés au visiteur : `public/samples/`, factures synthétiques reprises de `tests/manual_validation/`
  (et une variante à structure inversée qui déclenche une correction `REORDER_BLOCK`).

```bash
python -m api.serve                 # service, depuis la racine du dépôt (mode local)
npm run dev                         # interface, http://localhost:5173
npm test                            # 17 tests (prototype en démonstration + client API réel, fetch simulé)
```

---

# EDI Validator — prototype d'interface (R32, conception)

Prototype interactif **isolé**, sur **données de démonstration**, pour valider la conception de l'interface principale
avant son raccordement à l'API. Il n'appelle jamais le service, ne stocke aucune facture et ne remplace ni l'étape R32
d'intégration, ni ses qualifications.

- Branche : `feature/ui-ux-prototype` (depuis `feature/security-hardening` @ `4177c593`), dossier `frontend/`.
- Pile : Vite 6, React 19, TypeScript 5.8, Tailwind CSS 3, Radix UI (onglets, fenêtres, infobulles), TanStack Query,
  icônes Lucide, polices auto-hébergées Manrope et JetBrains Mono. Reprise du projet préparé hors dépôt
  (`Desktop\edi-validator-frontend`, conservé intact) : même pile et même architecture de données, interface
  entièrement redessinée.

## Lancer

```bash
npm install          # ou copier node_modules d'une installation identique (package-lock.json)
npm run dev          # http://localhost:5173
npm test             # 12 tests : terminologie visible, fidélité des statuts, additivité des explications
npm run build        # contrôle TypeScript + build de production
```

Le serveur peut aussi être lancé depuis un autre dossier : les chemins Vite, PostCSS et Tailwind sont ancrés sur
`frontend/`.

## Parcours à essayer

| Parcours | Où | Ce qu'il montre |
|---|---|---|
| Tableau de bord | `/` | Introduction, dernier contrôle avec sa piste, conformité en partition exacte (conformes, non conformes, non évaluées), activité sur 7 jours (graphique ou tableau), priorités d'examen séparées, validations récentes, aide de lecture |
| Nouvelle validation | `/valider` | Dépôt XML (glisser ou choisir), refus contrôlé du PDF et des fichiers trop lourds, dix fichiers d'exemple, choix du profil au premier niveau (AIFE à désigner explicitement), contrôles inclus selon la configuration du service, suivi des étapes |
| Résultat conforme, à examiner | exemple « Facture Peppol conforme, montants atypiques » | Conformité déterministe et priorité d'examen côte à côte, sans confusion ; couverture partielle explicite |
| Résultat non conforme | « Facture EN 16931 avec ventilation de TVA incomplète » | Quatre violations, emplacement, valeur lue, recommandation ; analyse indisponible expliquée |
| Échec de structure et correction | « Facture EN 16931, totaux dans le désordre » puis onglet *Correction assistée* | Correction sûre, création d'un XML séparé, revalidation, nouveau rapport lié, téléchargement |
| Trois propositions | « … trois problèmes de structure » | Correction sûre, suppression avec confirmation obligatoire, ajout manuel sans bouton d'application ; « Ignorer les corrections » |
| Non évalué | « Profil de facturation non reconnu », « Facture déclarant UBL 2.0 » | Jamais présenté comme conforme ; piste arrêtée en pointillés |
| Analyse des anomalies | onglet *Analyse des anomalies* | Signal du modèle face à son seuil, écarts à la référence (z-score), explication des résultats (contributions), limites |
| Historique et comparaison | `/historique`, `/comparer` | Filtres, pagination, sélection de deux rapports, comparaison côte à côte, différences signalées |
| Sources | `/sources` | Organismes et référentiels, liens officiels vérifiés, « contrôlé » distinct de « consulté » |
| Système de conception | `/design-system` (lien du pied de page) | Logo et variantes, couleurs, typographie, composants et états |

## Simulation

Le bouton **Prototype · Démo** de la barre supérieure ouvre le panneau de simulation : mode local ou public, session
active, expirée ou terminée, capacités du service (validation XSD avancée, correction assistée, application,
application groupée, analyse des anomalies, explication des résultats), incidents (service occupé, limite de débit,
quota, fichier trop lourd, réseau coupé) et historique rempli ou vide. Tout est en mémoire : un rechargement de la page
revient à l'état initial. Seule la préférence de thème (Clair / Sombre / Système) est gardée dans le navigateur.

Les étapes du traitement et les délais sont simulés et signalés comme tels : le service actuel renvoie le résultat en
une seule réponse. Pour un fichier personnel, le prototype ne lit pas son contenu : il demande quel résultat de
démonstration afficher.

## Organisation

| Dossier | Rôle |
|---|---|
| `src/api/contracts.ts` | Types du contrat réel (rapport canonique, historique, comparaison, corrections, session, erreurs) et interface `EdiApi` |
| `src/api/provider.ts` | Point d'accès unique ; aujourd'hui la démonstration seulement |
| `src/demo/` | Scénarios construits sur la forme exacte de rapports réels, état de la simulation, implémentation `demoApi` |
| `src/lib/` | Libellés (aucun calcul de conformité), formats, thème, requêtes |
| `src/components/` | Interface : marque, coque, statuts et piste de contrôle, graphiques, rapport, états |
| `src/pages/` | Tableau de bord, nouvelle validation, résultat, historique, comparaison, sources, système de conception |
| `docs/API_MAPPING.md` | Correspondances avec les routes réelles, les cinq actions de correction, les données hors contrat |
| `docs/DIRECTION.md`, `DESIGN.md`, `PRODUCT.md` | Direction de conception, système de conception, fiche produit |

## Composants principaux

`Shell` (navigation latérale bleu nuit, barre supérieure, navigation basse mobile, pied de page des sources),
`SessionChip` et `SessionGate`, `DemoPanel`, `ControlTrace` (piste de contrôle, grande et compacte),
`ComplianceBadge`, `PriorityBadge` et `SignalBars`, `ErrorCard`, `ScopePanel`, `ZScoreChart`, `ContributionChart`,
`SignalGauge`, `CorrectionsTab` (propositions, confirmation, revalidation), `ActivityChart`, `Tabs`, `Dialog`, `Sheet`,
`Segmented`, `Switch`, `Disclosure`, `OffContract`, `EmptyState`, `ErrorState`.

## Limites connues

- Aucune donnée réelle, aucun appel au service, aucune sécurité simulée côté interface.
- Le PDF téléchargé est un fichier texte de démonstration ; le XML corrigé aussi.
- Une seule archive JavaScript de 615 Ko (185 Ko compressés) : découpage par page à prévoir à l'intégration.
- Accessibilité visée WCAG 2.2 AA sur les éléments réalisés ; aucun audit complet ni test avec lecteur d'écran n'a été
  mené.
