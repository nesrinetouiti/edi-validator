# Sécurité d'EDI Validator — présentation pour le rapport PFE

Ce document explique, en français simple puis en détail technique, ce qui a été réellement fait pour sécuriser
EDI Validator lors de la mission du 22–23 novembre 2026 (branche `feature/security-hardening`). Les campagnes
réelles (HTTP, HTTPS, navigateurs, mesures) ont été exécutées sur le commit `f09065b6`, dernier commit modifiant
le code ; la suite complète a été rejouée en clone propre sur le commit qui contient la version finale de ce
document (seule la documentation diffère). La référence
technique complète (configuration, seuils, modèle de menace) est [API_SECURITY.md](API_SECURITY.md).

> **À retenir.** Les protections décrites ici sont implémentées et testées **localement** (poste Windows, serveurs
> sur 127.0.0.1, certificat TLS de test). Elles ne constituent ni une conformité complète à l'OWASP ASVS, ni une
> garantie absolue : les tests montrent que les scénarios testés se comportent comme prévu, pas l'absence de toute
> faille. Une exposition sur Internet reste **non autorisée** et exige les prérequis du §8.

Légende des états : **Implémenté et testé** (code livré, tests automatisés et essai HTTP réel réussis) ·
**Partiel** (une partie seulement du besoin est couverte) · **Prévu** (conception et critères écrits, non livré).

---

## 1. En bref (pour le rapport et la soutenance)

EDI Validator reçoit des factures électroniques XML, produit des rapports et conserve un historique. Avant cette
mission, l'API ne connaissait aucun utilisateur : quiconque connaissait l'identifiant d'un rapport pouvait le lire.
C'était acceptable pour une démonstration sur un seul poste, pas pour un service ouvert.

Sans créer de compte ni de connexion, l'application dispose désormais de **deux modes** :

- **mode local** (par défaut) : la V1 de démonstration, inchangée pour l'utilisateur, protégée contre les sites
  web malveillants ouverts dans le même navigateur ;
- **mode public** (à activer explicitement) : chaque navigateur reçoit une **session anonyme** ; il ne voit que
  ses propres factures, rapports, corrections et historique ; les données disparaissent automatiquement après la
  session. L'application **refuse de démarrer** si une protection obligatoire manque (HTTPS, hôtes autorisés…).

En parallèle, la mission a corrigé sept défauts réels, découverts en reproduisant les scénarios : fichiers de
travail laissés sur le disque, boucle du serveur bloquée pendant une validation, correction X2 appliquée deux fois
en cas de concurrence, attente non bornée sous forte charge, erreurs 500 sous charge, résultats X2 dépendant du
dossier de lancement, blocage inutile entre sessions (§3).

## 2. Petit glossaire

| Terme | Signification simple |
|---|---|
| Session anonyme | « Badge » temporaire remis au navigateur, sans nom ni mot de passe, qui lui permet de retrouver ses propres résultats. |
| Cookie `HttpOnly`, `Secure`, `SameSite` | Le badge est stocké dans un cookie illisible par JavaScript (`HttpOnly`), envoyé seulement en HTTPS (`Secure`) et jamais lors d'une navigation venant d'un autre site (`SameSite=Strict`). |
| CSRF | Attaque où un site piégé fait envoyer, par votre navigateur, une requête à votre place. Parade : un **jeton CSRF** que seul le vrai site connaît. |
| CORS | Règle du navigateur qui décide quels sites peuvent **lire** les réponses de l'API. Ce n'est pas un contrôle d'accès. |
| XXE / bombe XML | XML piégé qui tente de lire un fichier du serveur ou de saturer la mémoire par des entités imbriquées. |
| HSTS | En-tête qui oblige le navigateur à n'utiliser que HTTPS pour ce site. |
| Limitation de débit | Nombre maximal de requêtes par minute ou par session ; au-delà, refus 429. |
| File de traitement | Nombre maximal de validations calculées en même temps ; les autres attendent un temps borné, puis reçoivent un refus 503. |
| Purge de rétention | Suppression automatique des données des sessions terminées. |

## 3. Risques identifiés et défauts corrigés

| # | Défaut constaté (avant) | Correction (après) | Preuve |
|---|---|---|---|
| D1 | Un échec d'écriture SQLite laissait une copie JSON de la facture dans `reports/` ; même en cas de succès, chaque validation laissait une copie (accumulation sans fin). | Dossier de travail propre à chaque requête, supprimé à la fin ; en cas d'échec, seuls les fichiers créés par la requête sont retirés ; aucun identifiant renvoyé. | `test_database_lock_gives_no_false_success_and_no_residue`, `test_successful_validation_leaves_no_working_json` ; essai réel : 9 JSON laissés sur l'ancien code, 0 sur le nouveau. |
| D2 | Pendant une validation, le serveur ne répondait plus à rien (calcul exécuté dans la boucle d'événements). | Calcul exécuté hors de la boucle, dans une file bornée. | Mesure `/health` sous charge : bloqué 1,1 s avant, médiane 0,3 s après. |
| D3 | Deux corrections X2 simultanées sur des documents différents effaçaient l'entrée l'une de l'autre dans le journal : une même correction pouvait être appliquée deux fois. | Journal lu et réécrit sous verrou. | `test_concurrent_corrections_on_different_sources_keep_the_shared_journal` (1 entrée sur 6 avant, 6/6 après) ; campagne X2 concurrente 9/9 sur trois passages. |
| D4 | Sous une rafale de 200 envois, l'attente « bornée à 30 s » atteignait 45 s (attente cachée avant la file). | Place réservée avant la remise au fil de calcul, file limitée à 64 demandes. | Mesure : 26,5 s au plus pour les acceptés, refus 503 en 11 s au plus. |
| D5 | Sous cette même rafale, 14 à 19 réponses 500 (écriture de l'activité de session sur une base occupée). | Activité enregistrée à la création ; base occupée : écriture sautée sans échec de la requête. | `test_busy_database_on_activity_update_does_not_fail_the_request` ; mesure : 0 erreur 500 après. |
| D6 | Lancé hors du dossier du projet, le service ne proposait plus de correction X2 automatique (chemin de schéma relatif au dossier courant). | Schémas résolus depuis la racine du projet. | `test_results_do_not_depend_on_the_working_directory` (six profils, X1, X2). |
| D7 | Deux sessions corrigeant au même instant un contenu identique se bloquaient (garde global par empreinte). | Garde par (espace de stockage, document). | `test_same_content_corrected_at_the_same_time_in_two_storages_and_refused_in_one`. |

Risques d'un déploiement public sans protection (avant mission) : lecture des rapports d'autrui (OWASP API1:2023),
absence de session (API2), saturation par envois massifs (API4), configuration exposant la documentation et
acceptant n'importe quel hôte (API8), dépendances vulnérables (§6).

## 4. Protections ajoutées

Chaque fiche répond à quatre questions : quel problème elle évite, son rôle, comment elle fonctionne dans EDI
Validator, comment elle a été vérifiée. Tests : [tests/test_api_security.py](../../tests/test_api_security.py) ;
preuves d'exécution et captures : [docs/screenshots/pfe_validation/securite/](../screenshots/pfe_validation/securite/).

### 4.1 Sessions anonymes sans compte — Implémenté et testé (mode public)

- **Problème évité** : sans identité, impossible de savoir à qui appartient un rapport.
- **Rôle** : relier chaque navigateur à ses propres données, sans compte, sans e-mail, sans Google.
- **Fonctionnement** : `POST /session` crée une session ; le serveur tire un jeton aléatoire de 256 bits
  (`secrets.token_urlsafe`), le place dans le cookie `__Host-edi_session` (`Secure; HttpOnly; SameSite=Strict;
  Path=/`, sans `Domain`) et n'en conserve en base que l'**empreinte SHA-256** : une copie de la base ne permet pas
  de se faire passer pour quelqu'un. Inactivité maximale 30 min, durée totale 8 h. `POST /session` avec le jeton
  CSRF **renouvelle** le jeton (l'ancien cesse aussitôt de valoir) ; `DELETE /session` **révoque**. Un jeton
  inconnu, falsifié ou expiré n'est jamais adopté (pas de fixation de session) et la réponse efface le cookie.
- **Avant / après** : avant, `GET /reports/<id>` répondait à tout le monde ; après, sans session → 401
  `SESSION_REQUIRED`.
- **Limite** : la session n'est pas une identité ; perdre le cookie, c'est perdre l'accès à son historique.
- **Fichiers** : [api/security.py](../../api/security.py) (`SessionManager`), [database/sessions.py](../../database/sessions.py),
  [database/migrations/002_anonymous_sessions.sql](../../database/migrations/002_anonymous_sessions.sql).
- **Vérification** : tests `test_session_cookie_attributes_and_server_side_storage`, `test_forged_or_unknown_cookie_is_never_adopted`,
  `test_rotation_renews_the_token_and_keeps_the_history`, `test_revocation_ends_access_immediately`,
  `test_idle_and_absolute_expiry` ; essais HTTPS réels P03–P06, P11, P12, P20, P22 (persistance après arrêt
  brutal), P23 (expiration réelle après 65 s d'inactivité, seuil de test 60 s).

### 4.2 Isolation des rapports et autorisations — Implémenté et testé (mode public)

- **Problème évité** : lire, télécharger, comparer ou corriger la facture d'un autre en devinant ou en
  récupérant son identifiant (OWASP API1:2023, ASVS 8.2.2).
- **Fonctionnement** : chaque validation enregistre la session propriétaire (`owner_session_id`) ; **toutes** les
  lectures et écritures sont filtrées côté serveur : rapport, JSON, PDF, liste et application des corrections,
  fichier corrigé, historique et **chacun des deux rapports** d'une comparaison. Les fichiers (originaux,
  propositions, PDF, corrections) sont rangés dans un espace privé par session. Une ressource d'autrui répond 404,
  comme si elle n'existait pas. Un rapport dérivé d'une correction garde le propriétaire de son parent.
- **Données anciennes sans propriétaire** : jamais exposées en mode public, ni attribuées, ni supprimées.
- **Vérification** : `test_cross_session_access_is_refused_on_every_resource`, `test_same_document_in_two_sessions_stays_separate`,
  `test_legacy_rows_without_owner_are_never_exposed_in_public_mode` ; essais P09–P10 avec deux contextes A et B
  (9 accès croisés, tous 404) ; captures `securite_08` à `securite_12`.

### 4.3 HTTPS, cookies et en-têtes — Implémenté et testé localement ; hébergement non vérifié

- **Fonctionnement** : en mode public, toute requête non HTTPS est refusée (400 `HTTPS_REQUIRED`, sans
  redirection) ; HSTS d'un an ; `Content-Security-Policy` stricte, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: no-referrer`, `Cache-Control: no-store` sur toutes les réponses (aussi en mode local). Le
  lanceur [api/serve.py](../../api/serve.py) refuse le mode public sans certificat ou proxy TLS déclaré.
- **Vérification** : essais P01, P21 (TLS 1.2 et 1.3 acceptés, 1.1 refusé), P26 (démarrages refusés), capture
  `securite_01`. **Limite** : certificat de test local ; le certificat public et le proxy de l'hébergeur restent à
  vérifier.

### 4.4 CSRF, origine et CORS — Implémenté et testé

- **Problème évité** : un site piégé qui ferait valider, corriger ou supprimer à votre insu.
- **Fonctionnement** : en mode public, toute écriture exige l'en-tête `Origin` d'une origine autorisée **et** le
  jeton CSRF de la session (`X-CSRF-Token`, comparé en temps constant). `SameSite=Strict` n'est qu'une défense
  supplémentaire. CORS : liste blanche stricte, jamais `*`. En mode local, une écriture venant d'une origine de
  navigateur étrangère est refusée, et l'en-tête `Host` est vérifié (protection contre le *DNS rebinding*).
- **Vérification** : `test_writes_require_the_session_csrf_token`, `test_session_creation_requires_an_allowed_origin`,
  `test_local_writes_from_a_foreign_browser_origin_are_refused`, `test_host_header_is_validated_against_dns_rebinding` ;
  essais P04, P07, P16, L01 ; capture `securite_04`.

### 4.5 XML et fichiers déposés — Implémenté et testé (protections XML antérieures conservées et vérifiées)

- **Fonctionnement** : analyseurs lxml sans résolution d'entités ni réseau, DOCTYPE refusé avant le XSD,
  profondeur bornée, aucun XInclude ni indice `xsi:schemaLocation`, schémas officiels locaux ; extension `.xml` et
  type `application/xml`/`text/xml` exigés, PDF refusé par signature, nom de fichier client jamais utilisé comme
  chemin ; taille contrôlée **avant** lecture (`Content-Length`) et coupée en cours de lecture ; 10 Mio en public.
- **Avant / après** : un XML avec `<!ENTITY e SYSTEM "file:///c:/windows/win.ini">` → rapport de rejet 251, aucun
  contenu du fichier, aucune connexion sortante (écouteur de contrôle : 0 connexion).
- **Vérification** : `test_dangerous_xml_is_refused_without_external_access_in_public_mode`, tests historiques
  XXE ; essais P14–P15 (XXE fichier et réseau, DTD externe, bombe d'entités, XInclude, schéma distant,
  profondeur 3000, XML mal formé) ; captures `securite_13` à `securite_15`.

### 4.6 Limites de ressources — Implémenté et testé (seuils à recalibrer chez l'hébergeur)

- **Fonctionnement (mode public)** : débit 300 requêtes/min/IP, 20 créations de session/h/IP, 30 validations/
  10 min/session et 60/IP, 20 corrections, 120 téléchargements ; 200 validations conservées par session ; file de
  2 calculs simultanés, attente bornée à 30 s, 64 demandes en attente au plus, puis 503 `SERVICE_BUSY` avec
  `Retry-After` ; refus 507 sous 512 Mio d'espace libre. Les adresses `X-Forwarded-For` ne sont lues que d'un
  proxy déclaré.
- **Pourquoi 30 s** (mesures sur la version finale, poste de développement, IA active) : validation à chaud
  0,38 s ; premier envoi à froid 4,4 s ; rafales de 4 à 16 envois à froid servies en 7,4 à 11 s ; 60 envois
  simultanés à froid tous acceptés en 22 s au plus avec 30 s (contre 38 refus sur 60 avec l'ancienne valeur de
  5 s) ; au-delà de la capacité (200 envois simultanés), 66 acceptés en 26,5 s au plus et 134 refus contrôlés en
  11 s au plus, sans aucune erreur 500. 30 s reste inférieur au délai de proxy recommandé (60–120 s).
- **Vérification** : `test_rate_limit_and_quota`, `test_session_creation_is_rate_limited_per_client`,
  `test_async_gate_bounds_waiting_time_and_queue_length`, `test_low_disk_space_refuses_new_writes` ; essais P13,
  P17, mesures `mesures_file_attente.json` ; capture `securite_19`. **Limite** : compteurs en mémoire, valables pour
  un seul processus (imposé en mode public) ; durée maximale d'un calcul non interrompable (délai du proxy requis).

### 4.7 SQLite, persistance et sauvegardes — Implémenté et testé

- **Fonctionnement** : requêtes paramétrées ; chaque enregistrement est une transaction unique ; un échec n'expose
  aucun identifiant ; migration 002 additive avec script de retour arrière ; sauvegarde et restauration contrôlées
  (`database/db.py`, existantes).
- **Vérification** : campagne SQLite 17/17 (relecture fidèle, redémarrage brutal, 12 validations concurrentes,
  verrou et base en lecture seule) ; essais P19 et L02 ; captures `securite_20`, `securite_21`.

### 4.8 Nettoyage et conservation — Implémenté et testé

- **Deux notions** : l'**accès** cesse immédiatement à l'expiration ou à la révocation ; la **suppression** des
  données intervient au plus tôt 1 h après (purge toutes les 10 min, ou `python -m api.maintenance`). Les données
  sans propriétaire ne sont jamais supprimées automatiquement.
- **Vérification** : `test_purge_deletes_ended_sessions_only`, `test_purge_respects_the_grace_period` ; essais P24
  (simulation puis suppression) et P25 (purge pendant 4 validations d'une session active, toutes réussies).

### 4.9 Artefacts ML et IA — protections existantes, vérifiées

Le modèle RF7 est chargé seulement si son empreinte SHA-256 correspond au manifeste ; aucun modèle fourni par un
utilisateur n'est désérialisé ; l'IA ne modifie jamais le verdict déterministe (essai P08 : même code, même score
qu'en mode local) ; elle passe par la file bornée. Aucun modèle, seuil ni feature n'a été modifié.

### 4.10 Correction assistée X2 — Implémenté et testé

Consentement explicite conservé (aucune application sans demande), original jamais modifié, fichier corrigé
soumis aux mêmes droits que son original, journal protégé (D3), annulation propre d'une correction dont
l'enregistrement échoue (`rollback_run`), sessions isolées (D7).

### 4.11 Journaux de sécurité — Implémenté (centralisation prévue)

Événements `security_event` (session créée, renouvelée, révoquée, invalide, purgée ; origine ou CSRF refusés ;
limite atteinte ; hôte refusé ; stockage bas) avec identifiant de corrélation, sans jeton, cookie, contenu de
facture ni chemin privé. Centralisation, rotation et alertes : **prévues** (hébergement).

## 5. Parcours sécurisé (mode public)

```mermaid
sequenceDiagram
    participant N as Navigateur
    participant F as Frontière HTTP
    participant S as Session et droits
    participant V as File puis moteur de validation
    participant B as SQLite et espace privé
    N->>F: POST /session (HTTPS, Origin autorisée)
    F->>S: hôte, HTTPS, débit vérifiés
    S-->>N: 201 + cookie __Host- (HttpOnly) + jeton CSRF
    N->>F: POST /validate (cookie + X-CSRF-Token + facture XML)
    F->>F: taille avant lecture, formulaire, Range
    F->>S: session valide ? jeton CSRF ? origine ?
    S->>V: place dans la file (30 s max) ou 503
    V->>V: XML durci, XSD local, règles, IA indicative
    V->>B: enregistrement atomique (propriétaire = session)
    B-->>N: rapport (aucune autre session ne peut le lire)
```

## 6. Dépendances et vulnérabilités

Analyse `pip-audit` du 22/11/2026 sur les 101 paquets du projet : 121 avis dans 11 paquets. Dix touchent
l'exécution de l'API et ont été traités :

| Paquet (installé → retenu) | Avis (CVE / GHSA) | Exposition dans EDI Validator | Traitement et preuve |
|---|---|---|---|
| Starlette 0.41.3 → 1.10.0 | CVE-2025-62727 / GHSA-7f5h-v6xp-fcq8 (plages `Range` quadratiques, corrigé 0.49.1) | téléchargements PDF et XML corrigé | mise à jour + `Range` ignoré en frontière (`test_starlette_advisories_are_mitigated_at_the_edge`) |
| | CVE-2025-54121 / GHSA-2c2j-9gv5-cj73 (envoi volumineux bloquant, 0.47.2) | `POST /validate` | mise à jour + taille bornée avant lecture |
| | CVE-2026-48710 / GHSA-86qp-5c8j-p5mr (Host non validé, 1.0.1) | toutes les routes | mise à jour + validation de `Host` (P02) |
| | CVE-2026-54282 / GHSA-jp82-jpqv-5vv3 (chemin sans « / », 1.3.0) | toutes les routes | mise à jour + chemin refusé en frontière |
| | CVE-2026-54283 / GHSA-82w8-qh3p-5jfq (formulaire urlencodé non borné, 1.3.1) | routes POST | mise à jour + formulaire urlencodé refusé (422) |
| | CVE-2026-48817 / GHSA-x746-7m8f-x49c ; CVE-2026-48818 / GHSA-wqp7-x3pw-xc5r (1.1.0) | `HTTPEndpoint`, `StaticFiles` : non utilisés | mise à jour |
| lxml 5.3.0 → 6.1.0 | CVE-2026-41066 / GHSA-vfmq-68hx-4jfw (lecture de fichiers avec la configuration par défaut) | analyse XML | tous les analyseurs déjà configurés `resolve_entities=False` (tests XXE) + mise à jour |
| anyio 4.13.0 → 4.14.2 | CVE-2026-63374 / GHSA-82r6-8w77-94w6 ; CVE-2026-64847 / GHSA-5p39-cfhj-2xmp | fonctions concernées (TLS sortant, processus) non utilisées | mise à jour |

FastAPI passe de 0.115.6 à **0.140.13** (dernière version compatible sans nouvelle dépendance de télémétrie),
avec deux petites dépendances pures (`annotated-doc`, `typing-inspection`). Les 111 autres avis concernent des
bibliothèques sans exposition dans l'API (clients HTTP sortants non utilisés, images internes) ou le prototype
Streamlit local (`streamlit`, `tornado`), qui ne doit jamais être exposé ; leur mise à jour reste à planifier.
Détail complet : `preuves/dependances_vulnerabilites.json` du dossier de captures.

## 7. Mode local et mode public

| | Mode local (V1 de démonstration) | Mode public (préparation sans compte) |
|---|---|---|
| Activation | par défaut | `EDI_API_MODE=public` + hôtes, origines, TLS |
| Utilisateurs | un seul, sur le poste | sessions anonymes isolées |
| Historique | complet | celui de la session uniquement, supprimé après la session |
| Écoute | 127.0.0.1 imposé par `api.serve` | HTTPS obligatoire |
| Documentation `/docs` | visible | masquée par défaut |
| Limites | taille, file d'attente | + débit, quotas, disque, 10 Mio |

Le mode local **n'est pas** un mode public sécurisé.

## 8. Avant toute exposition sur Internet (non réalisé)

Hébergement et proxy TLS avec certificat public et délais de requête ; compte de service sans privilège et
stockage hors arborescence servie ; sauvegardes chiffrées et restauration testée ; centralisation des journaux et
alertes ; client React respectant le contrat de session ; Streamlit jamais exposé ; examen de confidentialité et
de conservation des données réelles (aucune conclusion juridique ici). Détail : [API_SECURITY.md §9](API_SECURITY.md).

## 9. Tableau de synthèse : risque → protection → vérification → limite

| Risque | Protection | Vérification | Limite résiduelle |
|---|---|---|---|
| Lecture des rapports d'autrui | propriétaire contrôlé sur chaque ressource, 404 | 9 accès croisés A/B refusés (P10), tests | mode local mono-utilisateur sans contrôle d'accès |
| Vol ou fixation de session | jeton 256 bits, empreinte en base, `__Host-`, `HttpOnly`, rotation, révocation | P05–P06, P11–P12, P20 | un cookie volé sur le poste reste utilisable jusqu'à expiration |
| Requête forgée (CSRF) | `Origin` + jeton CSRF + `SameSite=Strict` | P07, tests | dépend du respect du contrat par le futur client React |
| Interception réseau | HTTPS exigé, HSTS, TLS ≥ 1.2 | P01, P21, P26 | certificat de test ; hébergement non vérifié |
| XML piégé (XXE, bombe) | analyseurs durcis, DOCTYPE refusé, schémas locaux | P15, tests XXE | dépend de la configuration conservée des analyseurs |
| Saturation | débit, quotas, file bornée, taille, disque | P13–P14, P17, mesures | compteurs par processus ; calcul non interrompable |
| Données conservées trop longtemps | expiration immédiate, purge sous 1 h | P23–P25, tests | sauvegardes de l'hébergeur à aligner |
| Faux succès / résidus | transaction unique, nettoyage ciblé, compensation X2 | P19, L02, SQLite 17/17 | — |
| Dépendances vulnérables | mise à jour ciblée + atténuations | pip-audit, suite complète | Streamlit et bibliothèques non exposées à mettre à jour |

## 10. Captures

Les captures de sécurité (57 : 22 dans Swagger en HTTPS local et en mode local avec deux navigateurs A et B,
35 dans Streamlit) et leurs légendes sont livrées hors dépôt, dans le dossier local
`docs/screenshots/pfe_validation/securite/` (README détaillé, preuves JSON) et dans l'archive de transfert de la
mission. Principales captures pour le rapport :

| Capture | Légende |
|---|---|
| `securite_01_entetes_https` | En-têtes de sécurité renvoyés en HTTPS (HSTS, CSP, nosniff, Referrer-Policy, no-store) |
| `securite_03_creation_session_anonyme` | Création d'une session anonyme sans compte (jeton CSRF masqué) |
| `securite_04_validation_sans_jeton_csrf` | Écriture sans jeton CSRF refusée (403) |
| `securite_08_intersession_rapport` | La session B ne peut pas lire le rapport de A, même avec son identifiant (404) |
| `securite_10_intersession_comparaison` | Comparaison refusée : chacun des deux rapports est contrôlé |
| `securite_13_xml_dangereux_xxe` | XML avec entité externe refusé avant toute lecture du fichier local (251) |
| `securite_14_fichier_trop_volumineux` | Fichier de 11 Mio refusé avant analyse (413) |
| `securite_19_limite_de_debit` | Limite de débit atteinte : 429 avec Retry-After (seuil abaissé pour la démonstration) |
| `securite_20_echec_sqlite_controle` | Base verrouillée : erreur contrôlée sans identifiant, aucun faux succès |
| `securite_21_historique_apres_echec` | Historique inchangé après l'échec, aucun fichier JSON orphelin |

Les jetons CSRF sont masqués dans la page avant chaque capture ; aucun cookie n'est lisible par la page. Swagger
est l'outil de démonstration de l'API, pas l'interface React finale.

## 11. Sources officielles

- OWASP Application Security Verification Standard **5.0.0** (tag `v5.0.0`) — https://github.com/OWASP/ASVS/tree/v5.0.0
- OWASP API Security Top 10 — **édition 2023** — https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP Cheat Sheet Series : Session Management, Authorization, CSRF Prevention, XML Security, XML External Entity
  Prevention, File Upload, FastAPI Security — https://cheatsheetseries.owasp.org/
- FastAPI, « About HTTPS » — https://fastapi.tiangolo.com/deployment/https/
- Avis de sécurité cités : GitHub Advisory Database (identifiants GHSA) et base OSV/PyPI interrogée par pip-audit.
