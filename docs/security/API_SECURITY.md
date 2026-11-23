# Sécurité de l'API EDI Validator

Document technique de référence de la mission sécurité du 2026-11-22 (branche `feature/security-hardening`).
Références figées : **OWASP ASVS 5.0.0** (tag `v5.0.0`), **OWASP API Security Top 10 – édition 2023**,
OWASP Cheat Sheet Series (Session Management, Authorization, CSRF Prevention, XML Security, XXE Prevention,
File Upload, FastAPI Security), documentation FastAPI « HTTPS ». Niveau cible : **ASVS L1 complet sur le périmètre
retenu, L2 sélectif** (sessions, cookies, en-têtes, limites, journaux). Cette sélection ne vaut pas conformité ASVS
complète.

> Une validation locale de la sécurité n'est pas une autorisation de déploiement public. Le mode public est
> implémenté et testé localement ; son exposition sur Internet exige les prérequis du §9, non vérifiés ici.

## 1. Modèle de menace

| Élément | Contenu |
|---|---|
| Actifs | Factures XML déposées (données commerciales, identifiants d'entreprises), rapports JSON/PDF, historique SQLite, propositions et fichiers corrigés X2, résultats IA, modèle RF7 et ses artefacts. |
| Acteurs | Utilisateur anonyme légitime ; autre utilisateur anonyme curieux ; site tiers malveillant ouvert dans le même navigateur (CSRF, DNS rebinding) ; client automatisé abusif ; attaquant réseau sur le trajet. |
| Frontières | Navigateur ↔ API (HTTPS en public) ; proxy éventuel ↔ API ; API ↔ stockage privé et SQLite ; API ↔ moteur de validation et IA (même processus). |
| Menaces principales | Lecture ou correction des documents d'une autre session (API1:2023), session volée ou fixée (API2), requête forgée par un site tiers (CSRF), XXE, bombe XML, schémas distants (API7 SSRF), épuisement de ressources par upload, calcul ou disque (API4), fuite par erreurs, journaux ou documentation exposée (API8/API9), dépendances vulnérables. |
| Hors périmètre | Authentification de personnes (aucun compte, par décision produit), React, hébergement réel, WAF, chiffrement au repos du disque (relève de l'hébergeur), Streamlit public (prototype local uniquement). |

## 2. Deux modes explicites

| | `local` (défaut) | `public` (`EDI_API_MODE=public`) |
|---|---|---|
| Usage | Démonstration V1 sur le poste, un seul utilisateur | Préparation d'une exposition sans compte |
| Sessions | Aucune ; historique complet visible | Sessions anonymes obligatoires pour toute donnée |
| Écoute (`python -m api.serve`) | Boucle locale imposée (127.0.0.1/::1) | HTTPS obligatoire (certificat Uvicorn ou proxy TLS déclaré) |
| Host | Liste `127.0.0.1, localhost, ::1, testserver` | Liste explicite obligatoire, sans joker |
| Écritures | Refusées si l'en-tête `Origin` est présent et étranger | `Origin` autorisée **et** jeton CSRF de la session exigés |
| Documentation `/docs` | Exposée | Désactivée sauf `EDI_API_DOCS=1` |
| Limites | Taille du corps avant lecture, file de traitement | + débit par IP/session, quotas, disque, taille 10 Mio |
| Démarrage | Toujours | Refusé (`SecurityConfigError`) si une protection obligatoire manque |

Le mode local **n'est pas** un mode public sécurisé : il ne contrôle pas l'accès à l'historique.

## 3. Configuration (variables d'environnement)

| Variable | Rôle | Défaut |
|---|---|---|
| `EDI_API_MODE` | `local` ou `public` | `local` |
| `EDI_API_ALLOWED_HOSTS` | Hôtes acceptés (séparés par des virgules) | local : boucle locale ; public : **obligatoire** |
| `EDI_API_ALLOWED_ORIGINS` | Origines navigateur autorisées (CORS et écritures) ; `https://` obligatoire en public | local : `http://localhost:5173, http://127.0.0.1:5173` |
| `EDI_API_TRUSTED_PROXIES` | Adresses/réseaux des proxies dont `X-Forwarded-For/Proto` sont lus | aucun |
| `EDI_API_SESSION_IDLE_SECONDS` / `_ABSOLUTE_SECONDS` | Expiration par inactivité / absolue | 1800 / 28800 |
| `EDI_API_MAX_UPLOAD_BYTES` | Taille maximale d'un fichier en public (≤ `max_upload_bytes`) | 10 485 760 |
| `EDI_API_HEAVY_CONCURRENCY` | Traitements coûteux simultanés | 2 |
| `EDI_API_WORKERS` | Doit valoir 1 en public (limiteurs en mémoire) | 1 |
| `EDI_API_DOCS` | `1` pour exposer `/docs` en public | 0 en public |
| `EDI_API_HOST`, `EDI_API_PORT`, `EDI_API_TLS_CERT`, `EDI_API_TLS_KEY`, `EDI_API_TLS_PROXY` | Lanceur `api.serve` | `127.0.0.1`, `8000` |
| `EDI_API_DATA_DIR` | Stockage privé et base | `reports/api_storage` (hors Git) |

Les indicateurs fonctionnels (`config/defaults.yaml` : X1, X2, IA) ne sont pas modifiés par cette mission.

## 4. Sessions anonymes (ASVS 7.x, 3.3.x)

- `POST /session` crée une session ou, avec le jeton CSRF courant, **renouvelle le jeton** (même historique, ancien
  jeton immédiatement invalide). `GET /session` renvoie l'état et le jeton CSRF. `DELETE /session` révoque côté
  serveur, efface le cookie et envoie `Clear-Site-Data: "cookies"`.
- Jeton : `secrets.token_urlsafe(32)` (256 bits, CSPRNG). La base ne stocke que **son empreinte SHA-256** ; le jeton
  CSRF (256 bits) est stocké côté serveur et comparé en temps constant.
- Cookie : `__Host-edi_session=…; Path=/; Max-Age=28800; Secure; HttpOnly; SameSite=Strict`, sans `Domain`. Aucune
  donnée de facturation ni identité dans le cookie, aucun jeton dans l'URL, les journaux ou `localStorage`.
- Fixation : un jeton inconnu, mal formé, expiré ou révoqué n'est **jamais adopté** ; la réponse 401 efface le cookie.
- Expiration : inactivité 30 min (activité enregistrée au plus toutes les 60 s), durée absolue 8 h (justification :
  outil de contrôle de factures utilisé en séance de travail, données commerciales sensibles, aucun compte ; aligné
  sur les ordres de grandeur de l'OWASP Session Management Cheat Sheet pour une application à risque modéré).
- Une session anonyme **n'est pas une preuve d'identité** et **ne garantit aucune récupération** : la perte du cookie
  rend l'historique de la session définitivement inaccessible ; il est ensuite supprimé par la purge (§6).

## 5. Autorisation par ressource (ASVS 8.2.1, 8.2.2, 8.3.1 ; API1/API5:2023)

Chaque validation porte `owner_session_id` (migration 002). En mode public, toutes les lectures et écritures sont
filtrées côté serveur par la session : rapport, JSON, PDF, liste et application des corrections, fichier corrigé
(contrôlé par le stockage de la session **et** par le propriétaire en base de l'exécution), historique, et **chacun
des deux rapports** d'une comparaison. Une ressource d'une autre session répond 404 (pas de divulgation d'existence).
Les originaux, propositions, PDF et exécutions X2 sont rangés dans un espace privé par session
(`sessions/<id interne>/`), si bien que deux sessions déposant le même document restent séparées. Un dérivé X2 hérite
du propriétaire de son parent (contrôlé en base). Les validations antérieures sans propriétaire ne sont **jamais**
exposées en mode public, ni attribuées, ni supprimées par la purge.

## 6. Conservation et suppression (ASVS 14.2.7)

| Donnée | Accès | Suppression effective |
|---|---|---|
| Données d'une session (base + espace privé) | Fin immédiate à l'expiration ou à la révocation | Purge au plus tôt 1 h après la fin (délai de grâce), passage toutes les 10 min ; donc au plus ≈ 9 h 10 après la création |
| Copie JSON de travail du moteur | Jamais exposée | Supprimée à la fin de chaque requête, succès ou échec |
| Dossiers de travail abandonnés (arrêt brutal) | — | Purgés après 1 h |
| Historique sans propriétaire (mode local, données antérieures) | Mode local uniquement | Jamais automatiquement ; décision humaine |
| Candidats X2 | Comme leur session | Avec la session (et `xml_correction_retention_days` existant) |

Purge manuelle : `python -m api.maintenance --data-dir <dossier> [--dry-run]`.

## 7. Frontière HTTP, navigateur et ressources

- **Host** validé (DNS rebinding, CVE Starlette d'URL reconstruite) ; **HTTPS** exigé en public (pas de redirection
  d'API, ASVS 4.1.2) ; HSTS `max-age=31536000; includeSubDomains` en public.
- **En-têtes** sur toute réponse : `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`,
  `Content-Security-Policy` (`default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'` pour
  l'API ; politique dédiée à Swagger UI), `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy` et
  `Cross-Origin-Resource-Policy: same-origin`, `Cache-Control: no-store`.
- **CORS** : liste blanche stricte ; identifiants (cookies) seulement en public, jamais avec `*`. CORS n'est pas un
  mécanisme d'autorisation : les droits sont imposés par le serveur (§5).
- **CSRF** : contrôle d'`Origin` + jeton synchronisé (`X-CSRF-Token`) sur toute écriture en public ; `SameSite=Strict`
  n'est qu'une défense supplémentaire.
- **Méthodes** : GET, HEAD, POST, DELETE, OPTIONS ; TRACE et autres refusés (405).
- **Corps** : `Content-Length` contrôlé avant lecture ; corps sans longueur coupé à la limite (413) ; formulaires
  urlencodés refusés (aucune route ne les utilise) ; en-têtes `Range` ignorés (aucune réponse partielle).
- **Débit et quotas (public)** : 300 requêtes/min/IP ; 20 créations de session/h/IP ; 30 validations/10 min/session et
  60/10 min/IP ; 20 corrections/10 min/session ; 120 téléchargements/10 min/session ; 200 validations conservées par
  session ; refus 429 avec `Retry-After`. Traitements coûteux (validation, correction, PDF) : 2 simultanés ; la place
  est attendue dans la boucle d'événements avant toute remise à un fil (ordre d'arrivée), 30 s au plus, 64 demandes
  en attente au plus, puis 503 `SERVICE_BUSY` avec `Retry-After: 5`. Mesures (IA active, commit f09065b6) : 0,38 s à
  chaud, 4,4 s pour le premier envoi à froid, 60 envois simultanés à froid servis en 22 s au plus (38 refus sur 60
  avec 5 s), 200 envois : 66 acceptés en 26,5 s au plus, 134 refus en 11 s au plus, aucune erreur 500
  (`mesures_file_attente.json`).
  Disque : refus 507 sous 512 Mio libres. Ces seuils supposent un processus unique (imposé en public).
- **Adresse client** : `X-Forwarded-*` lus seulement depuis un proxy déclaré (ASVS 4.1.3, 15.3.4) ; Uvicorn est lancé
  sans ses propres en-têtes de proxy.

- **Répertoire courant** : les schémas et artefacts sont résolus depuis la racine du projet ; le service, la ligne
  de commande et les tests donnent les mêmes résultats quel que soit le dossier de lancement
  (`test_results_do_not_depend_on_the_working_directory`).

## 8. XML, fichiers, IA, journaux

- Tous les analyseurs lxml : `resolve_entities=False`, `no_network=True` ; DOCTYPE refusé avant XSD ; profondeur
  bornée par libxml2 (sans `huge_tree`) ; aucune XInclude, aucun XSLT, aucun indice `xsi:schemaLocation`
  (`use_location_hints=False`) ; schémas officiels locaux uniquement. Un XML hostile reçoit un rapport de rejet
  contrôlé (HTTP 200, code 251), sans accès externe.
- Uploads : extension `.xml`, type `application/xml`/`text/xml`, PDF refusé par signature, nom client jamais utilisé
  comme chemin, noms de fichiers stockés dérivés d'empreintes ou d'identifiants validés, `Content-Disposition:
  attachment` avec noms contrôlés.
- X2 : garde « correction en cours » par (espace de stockage, original) ; journal des corrections lu et réécrit sous
  verrou (une correction ne peut plus être appliquée deux fois) ; exécution retirée si son enregistrement échoue.
- IA : verdict déterministe jamais modifié ; modèle vérifié par empreinte SHA-256 avant chargement, aucun modèle
  fourni par l'utilisateur ; calculs SHAP par document dans la file bornée.
- Journaux : événements `security_event` (session créée/renouvelée/révoquée/invalide/purgée, origine ou CSRF refusé,
  limite atteinte, hôte refusé, HTTPS exigé, stockage bas) avec identifiant de corrélation, sans jeton, cookie,
  contenu de facture ni chemin privé ; référence de session = 12 caractères d'empreinte de l'identifiant interne.

## 9. Conditions obligatoires avant toute exposition sur Internet (non vérifiées)

1. Hébergement choisi ; reverse proxy TLS 1.2+ avec certificat public, HTTP/1.1 conforme, limites de délai de
   requête (lecture du corps ≤ 60 s, traitement ≤ 120 s) et de taille alignées sur §7.
2. FastAPI 0.140.13, Starlette 1.10.0, anyio 4.14.2 et lxml 6.1.0 sont qualifiés sur cette branche (aucun avis
   connu au 22/11/2026) ; refaire `pip-audit` avant la mise en ligne et mettre à jour les autres paquets signalés
   (prototype Streamlit et bibliothèques non exposées) avec leur propre campagne de non-régression.
3. Compte de service sans privilège, stockage `EDI_API_DATA_DIR` hors de toute arborescence servie, permissions
   restreintes au compte, sauvegardes chiffrées par l'hébergeur et restauration testée (`database/db.py`).
4. Centralisation et rotation des journaux, alertes sur `security_event`, supervision CPU/mémoire/disque.
5. Client React respectant le contrat du §10 ; Streamlit jamais exposé (prototype local, dépendances vulnérables).
6. Examen de confidentialité avant tout traitement de données réelles : information des utilisateurs, base légale,
   durée de conservation, sous-traitance d'hébergement, droits des personnes (aucune conclusion juridique ici).

## 10. Contrat pour le futur client React (sans développement React)

`fetch(..., {credentials: "include"})` depuis une origine déclarée ; `POST /session` au démarrage, jeton CSRF conservé
en mémoire (jamais `localStorage`) et envoyé en `X-CSRF-Token` sur POST/DELETE ; sur 401 `SESSION_REQUIRED`,
recréer une session et prévenir que l'historique précédent est perdu ; afficher les messages d'erreur comme texte.

## 11. Swagger UI et dépendance au CDN

`/docs` charge Swagger UI depuis `cdn.jsdelivr.net`. Sans réseau, la page ne s'affiche pas mais l'API fonctionne.
Procédure de démonstration hors ligne : (1) ouvrir `/docs` une fois en ligne avant la séance (cache du navigateur) ;
(2) sinon utiliser les commandes `curl` du README de validation ou un client HTTP local ; (3) une copie locale des
fichiers `swagger-ui-dist` (licence Apache-2.0) servie par l'application reste une amélioration facultative, non
livrée et donc non testée.
