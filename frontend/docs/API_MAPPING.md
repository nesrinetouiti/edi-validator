# Correspondances envisagées avec l'API (aucun raccordement dans ce prototype)

Base contractuelle relevée : branche `feature/security-hardening`, commit `4177c593`, fichiers `api/routes.py` et
`api/schemas.py`, et rapports réels produits par le service sur `tests/manual_validation/`. Le prototype n'appelle
jamais l'API : toutes les données passent par l'interface `EdiApi` (`src/api/contracts.ts`), implémentée ici par
`src/demo/demoApi.ts`. L'intégration R32 ajoutera une implémentation réelle sans modifier les écrans.

## Méthodes de l'interface et routes réelles

| Méthode `EdiApi` | Route réelle | Écrans | Remarques pour l'intégration |
|---|---|---|---|
| `health()` | `GET /health` | Nouvelle validation (contrôles inclus), panneau de simulation | `checks.corrections.*` et `checks.ai` disent quelles fonctions avancées sont actives. La validation XSD avancée n'y figure pas : son état se déduit des champs présents dans les erreurs, ou devra être exposé par le service. |
| `session()` | `GET /session` | Puce de session, fenêtre de session | `mode`, `session_required`, `session.created_at / idle_expires_at / absolute_expires_at`. Le jeton CSRF reçu reste en mémoire, jamais dans le stockage du navigateur. |
| `startSession()` | `POST /session` | Écran « session expirée » | Avec en-tête `Origin` autorisé ; crée un historique vide. |
| `renewSession()` | `POST /session` + `X-CSRF-Token` | Fenêtre de session | Rotation du jeton, historique conservé. |
| `endSession()` | `DELETE /session` + `X-CSRF-Token` | Fenêtre de session | Révocation immédiate ; le service renvoie `Clear-Site-Data`. |
| `validate(file, target)` | `POST /validate` (multipart `file`, `target_profile_id` facultatif) + `X-CSRF-Token` en mode public | Nouvelle validation | Une seule réponse, sans progression mesurable : afficher l'étape « en cours » sans pourcentage. Erreurs attendues : 413 `FILE_TOO_LARGE`, 415 `PDF_NOT_ACCEPTED` / `UNSUPPORTED_MEDIA_TYPE`, 422 `TARGET_PROFILE_INVALID`, 429 `RATE_LIMITED` / `SESSION_QUOTA_EXCEEDED`, 503 `SERVICE_BUSY` (`Retry-After`), 507, 401 `SESSION_REQUIRED`. Le paramètre `scenario` est propre à la démonstration et disparaît. |
| `report(id)` | `GET /reports/{id}` | Résultat | Rapport canonique ; 404 `REPORT_NOT_FOUND` aussi pour un rapport d'une autre session. |
| `invoices({page, size})` | `GET /invoices?page&size&profile_id&document_type&compliance_status` | Tableau de bord, historique, comparaison | Filtres profil, type et conformité côté serveur. Pas de recherche textuelle ni de priorité d'examen dans la liste (voir « hors contrat »). |
| `compare(a, b)` | `POST /reports/compare` | Comparaison | Différences par chemin et par catégorie, calculées par le service ; l'écran lit aussi les deux rapports par `GET /reports/{id}`. |
| `corrections(id)` | `GET /reports/{id}/corrections` | Onglet « Correction assistée » | `source_sha256`, `capability`, `corrections_proposees`, `runs`. 403 `CORRECTION_DISABLED`. |
| `applyCorrections(id, body)` | `POST /reports/{id}/corrections/apply` + `X-CSRF-Token` | Onglet « Correction assistée » | Corps `correction_ids`, `source_sha256`, `confirm_destructive`, `apply_all_safe`. Erreurs : 409 `SOURCE_CHANGED`, `SOURCE_UNAVAILABLE`, `NO_PROPOSAL`, `CORRECTION_STALE`, `CORRECTION_CONFLICT`, `CORRECTION_ALREADY_APPLIED` ; 422 `DESTRUCTIVE_CONFIRMATION_REQUIRED` ; 403 `CORRECTION_APPLY_DISABLED`, `CORRECTION_BULK_DISABLED`. |
| `download('json', id)` | `GET /reports/{id}/json` | Résultat, historique | Fichier identique au rapport du service. |
| `download('pdf', id)` | `GET /reports/{id}/pdf` | Résultat, historique | Le prototype télécharge un fichier texte de démonstration à la place du PDF. |
| `download('xml', run)` | `GET /corrections/{run_id}/xml` | Correction assistée | XML corrigé, distinct de l'original. |

## Les cinq actions de correction imposées par le Guide (R32-D)

| Action | Où | Condition dans le prototype | Contrat |
|---|---|---|---|
| Voir extrait XML | Chaque proposition et chaque erreur XSD enrichie | Présente si `extrait_xml` existe | Lecture seule, note « extrait indicatif » conservée |
| Appliquer cette correction | Propositions `auto_applicable` | Absente pour une correction manuelle ; désactivée si l'application n'est pas active ; suppression (`destructive`) : fenêtre de confirmation et case à cocher obligatoires | `apply` avec un seul identifiant, `confirm_destructive` seulement après confirmation |
| Appliquer toutes les corrections sûres | En-tête de l'onglet | Seulement les propositions `auto_applicable` et non destructives ; désactivée si l'application groupée n'est pas active ou s'il n'y en a aucune | `apply_all_safe: true` |
| Télécharger XML corrigé | Résultat de la revalidation, rapport d'une version corrigée | Après revalidation | `GET /corrections/{run_id}/xml` |
| Ignorer les corrections | En-tête de l'onglet | Masque les propositions ; l'original reste la référence ; réversible | Aucun appel : il n'existe pas de route « ignorer » (choix d'interface, à confirmer) |

Aucun document corrigé n'est présenté comme valide avant la fin de sa revalidation ; l'original est toujours
identifié par son empreinte.

## Données « hors contrat » (marquées à l'écran)

| Donnée affichée | Pourquoi hors contrat | Options pour l'intégration |
|---|---|---|
| Priorité d'examen dans le tableau de bord et l'historique | `GET /invoices` ne renvoie pas `analyse_ia.severite_finale` | Lire chaque rapport (coûteux) ou ajouter ce champ à la liste côté service (décision à prendre) |
| Recherche par numéro de document | `GET /invoices` n'a pas de paramètre de recherche | Filtrer la page chargée (limité) ou ajouter un filtre au service |
| Nom du fichier transmis | Le rapport ne contient pas le nom du fichier | Affiché seulement juste après l'envoi, depuis le navigateur |
| Profil demandé (cible) | Le rapport contient le profil appliqué, pas la cible demandée | Affichée seulement au moment de l'envoi |
| Montants et TVA dans la comparaison | Présents seulement dans `analyse_ia.features` | Mention « valeurs lues par l'analyse » ; « non comparables » sans analyse |
| État « explication des résultats indisponible » simulé | `GET /health` indique `checks.ai.shap`, il n'existe pas de réglage dédié | Le panneau de simulation reproduit l'absence de l'artefact |

## Sessions et sécurité (à faire côté intégration, pas dans le prototype)

Le prototype ne simule aucune sécurité côté interface. L'intégration devra : envoyer les requêtes avec les cookies
(`credentials: 'include'`), ajouter `X-CSRF-Token` à toute écriture en mode public, traiter 401 `SESSION_REQUIRED` par
l'écran de session, 403 `CSRF_TOKEN_INVALID` par une nouvelle lecture de `GET /session`, respecter `Retry-After`, et ne
jamais placer de jeton ni de facture dans `localStorage`.
