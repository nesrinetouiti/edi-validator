# R0 — Préflight V4

## 1. Statut du checkpoint

- Date du contrôle : `2026-08-06`
- Dépôt contrôlé : `C:\Users\GIGABYTE\Desktop\edi-validator`
- Étape : `R0 — Préflight stable et sauvegarde`
- Objectif : vérifier la baseline pré-Multiprofils sans modification fonctionnelle.
- Contrôles techniques : `PASS`
- Verdict documentaire proposé : `PASS AVEC RÉSERVE DOCUMENTAIRE R0-SNAPSHOT-01`
- R1, R2 et la fondation Multiprofils n’ont pas été commencés.

La réserve `R0-SNAPSHOT-01` concerne uniquement l’absence d’un snapshot JSON canonique préexistant. Aucun rapport timestampé n’a été arbitrairement promu en oracle. Le snapshot déterministe JSON/messages sera créé, vérifié et hashé à R2 conformément au guide.

## 2. Périmètre et allowlist

### Fichier autorisé dans R0

- `docs/checkpoints/preflight_v4.md`

### Fichiers et composants interdits pendant R0

- code Python fonctionnel ;
- `pipeline/` ;
- `parsers/` ;
- `rules/` ;
- schémas XSD ;
- tests existants ;
- rapport JSON et interface ;
- environnement virtuel et dépendances ;
- branche, HEAD et tag historique.

Aucun fichier fonctionnel n’a été modifié.

## 3. Référence Git

### 3.1 Branche

Commande :

`git rev-parse --abbrev-ref HEAD`

Sortie observée :

`v3-xsd-improvements`

Verdict : `PASS`

### 3.2 HEAD

Commande :

`git rev-parse HEAD`

Sortie observée :

`727c36406c2ede71a9e90c5c7aaa77d8793d3df2`

Verdict : `PASS`

### 3.3 Tag historique

Commande :

`git rev-list -n 1 v0.3.0-v3-core-messages`

Sortie observée :

`1967d3d3548bf9e1d0fdc7dd83480dcceac9d6d7`

Le tag historique pointe exactement vers le commit attendu.

Verdict : `PASS`

Le tag n’a pas été déplacé, remplacé ou modifié.

## 4. Working tree avant le checkpoint

Commande :

`git status --short`

Sortie observée avant la création de `docs/checkpoints/` :

`<sortie vide>`

Interprétation : le working tree fonctionnel était propre avant la création du checkpoint documentaire.

Verdict : `PASS`

## 5. Différence sémantique et fins de ligne

Commandes :

`git diff --ignore-cr-at-eol --quiet`

`$LASTEXITCODE`

Sorties observées :

- sortie de `git diff --ignore-cr-at-eol --quiet` : `<aucune sortie>`
- code retour : `0`

Interprétation : aucune différence sémantique n’est détectée après neutralisation des seules fins de ligne CRLF/LF.

Verdict : `PASS`

## 6. Interpréteur Python explicitement sélectionné

La commande PowerShell `python` est un alias global.

Commande :

`Get-Command python | Format-List CommandType,Name,Source,Path,Definition`

Résultat pertinent :

- `CommandType : Alias`
- `Name : python`
- `Definition : C:\Users\GIGABYTE\AppData\Local\Programs\Python\Python313\python.exe`

Cet alias global n’a pas été modifié.

Les exécutables disponibles ont été inspectés avec :

`Get-Command python.exe -All | Format-Table CommandType,Name,Source,Path -AutoSize`

Exécutables observés :

- `C:\Users\GIGABYTE\Desktop\edi-validator\venv\Scripts\python.exe`
- `C:\Users\GIGABYTE\AppData\Local\Programs\Python\Python312\python.exe`

Interpréteur explicitement sélectionné pour R0 :

`C:\Users\GIGABYTE\Desktop\edi-validator\venv\Scripts\python.exe`

Commande de vérification :

`& ".\venv\Scripts\python.exe" -c "import sys; print(f'python_executable={sys.executable}'); print(f'python_version={sys.version.split()[0]}'); print(f'venv_active={sys.prefix != sys.base_prefix}')"`

Sortie observée :

- `python_executable=C:\Users\GIGABYTE\Desktop\edi-validator\venv\Scripts\python.exe`
- `python_version=3.12.10`
- `venv_active=True`

Verdict : `PASS`

Toutes les commandes Python et pytest de R0 ont utilisé explicitement `.\venv\Scripts\python.exe`.

## 7. Versions de l’environnement Windows

Commande :

`& ".\venv\Scripts\python.exe" -c "import lxml, xmlschema, elementpath, pytest; print(f'lxml={lxml.__version__}'); print(f'xmlschema={xmlschema.__version__}'); print(f'elementpath={elementpath.__version__}'); print(f'pytest={pytest.__version__}')"`

Sortie observée :

| Composant | Version |
|---|---|
| Python | `3.12.10` |
| lxml | `5.3.0` |
| xmlschema | `3.4.3` |
| elementpath | `4.8.0` |
| pytest | `8.3.4` |
| Venv actif | `True` |

Aucune dépendance n’a été installée, supprimée ou mise à jour pendant R0.

Verdict : `PASS`

## 8. Artefacts ZIP

Deux ZIP distincts ont été trouvés dans `C:\Users\GIGABYTE\Downloads`.

### 8.1 ZIP documentaire récent

Chemin :

`C:\Users\GIGABYTE\Downloads\edi-validator-stabilise (1).zip`

Taille observée :

`322182` octets

SHA-256 :

`DB4216B535815FE0BEF321EEF2465F464565D357A1C5D8DE6FA14B7E2FCCA7EA`

Classification :

`EXISTANT_PROUVÉ — artefact historique de stabilisation antérieur au HEAD courant`

Verdict du hash : `PASS`

### 8.2 ZIP historique précédent

Chemin :

`C:\Users\GIGABYTE\Downloads\edi-validator-stabilise.zip`

Taille observée :

`321260` octets

SHA-256 :

`5B8AA378F168560DA9EE8686206A55339916B6FEBA3EFF7BB26FBC04B21C5B72`

Classification :

`EXISTANT_PROUVÉ — artefact historique précédent conservé sans modification`

Verdict du hash : `PASS`

### 8.3 Source de vérité courante

Les ZIP sont des artefacts historiques intègres. Ils ne sont pas présentés comme des copies exactes du HEAD courant.

La source de vérité de la baseline courante est :

- le dépôt Git local ;
- la branche `v3-xsd-improvements` ;
- le HEAD `727c36406c2ede71a9e90c5c7aaa77d8793d3df2` ;
- les résultats Windows observés et consignés dans ce checkpoint.

Aucun ZIP n’a été extrait, renommé, déplacé, supprimé ou modifié pendant R0.

## 9. Contrat JSON legacy documenté

Selon le guide de référence, le contrat JSON legacy courant contient les clés sérialisées suivantes :

- `facture_id`
- `date_validation`
- `document_type`
- `format_detecte`
- `xsd_used`
- `profil`
- `statut`
- `code_statut`
- `nb_erreurs`
- `erreurs`
- `score_anomalie`
- `interpretation_anomalie`
- `sources_validation`

`_filepath` reste un champ interne ajouté au dictionnaire en mémoire après l’écriture du rapport. Il n’est pas présenté comme une clé sérialisée canonique.

Aucune clé JSON n’a été ajoutée, supprimée, renommée ou modifiée pendant R0.

Aucun champ Multiprofils n’a été créé pendant R0.

## 10. Baseline comportementale des messages

### 10.1 Recherche des snapshots et fichiers JSON suivis

Commande :

`git ls-files "*.json" "*snapshot*" "*baseline*"`

Sortie observée :

`tests/test_message_baseline.py`

Conclusion :

- aucun fichier JSON suivi par Git n’a été trouvé ;
- aucun fichier suivi dont le nom contient `snapshot` n’a été trouvé ;
- la baseline suivie identifiée est `tests/test_message_baseline.py`.

### 10.2 Référence au dossier de sortie

Commande :

`git grep -n -I -E "reports/json/baseline|rapport_FAC-"`

Sortie observée :

`tests/test_message_baseline.py:20:OUTPUT_DIR   = "reports/json/baseline"`

Le dossier `reports/json/baseline` est donc un répertoire de sortie utilisé par les tests. Aucun fichier suivi ne désigne un rapport timestampé précis comme snapshot canonique.

### 10.3 Nature de la baseline existante

`tests/test_message_baseline.py` protège notamment :

- l’absence de chaînes techniques interdites dans les messages XSD ;
- la présence d’une recommandation XSD non vide ;
- `erreurs == []` pour une facture valide ;
- la séparation entre `IRR_SYNTAX` et `REJ_SEMAN` ;
- les références BT attendues dans le message BR-S-9 ;
- le contenu attendu de la recommandation G1.01.

### 10.4 SHA-256 de la baseline comportementale

Commande :

`Get-FileHash -Algorithm SHA256 -LiteralPath ".\tests\test_message_baseline.py" | Select-Object Path,Hash`

SHA-256 observé :

`5D605134E7BF5700A06E5F7F9C01784CF38C11072F069F413B64E598D073A4E8`

Verdict : `PASS`

### 10.5 Comparaison du blob Git

Commandes utilisées :

- `git rev-parse HEAD:tests/test_message_baseline.py`
- `git hash-object --path=tests/test_message_baseline.py tests/test_message_baseline.py`

Résultats observés :

- blob dans HEAD : `dd1c739f5586d174cdb4b0ce143f656d7547488a`
- blob du fichier de travail : `dd1c739f5586d174cdb4b0ce143f656d7547488a`

Les deux identifiants sont identiques.

Interprétation : `tests/test_message_baseline.py` correspond exactement au blob présent dans le HEAD.

Verdict : `PASS`

## 11. Réserve contrôlée R0-SNAPSHOT-01

Identifiant :

`R0-SNAPSHOT-01`

Nature :

`Réserve documentaire contrôlée`

Constat :

Aucun snapshot JSON canonique préexistant n’a été identifié parmi les fichiers suivis par Git.

Le dossier `reports/json/baseline` contient plusieurs rapports historiques timestampés, non suivis par Git. Plusieurs versions existent pour certains cas et certains fichiers ont des tailles différentes selon leur date d’exécution.

Décision :

- ne sélectionner aucun rapport historique arbitrairement ;
- ne pas transformer le rapport le plus récent en faux oracle ;
- conserver la baseline comportementale existante ;
- créer, normaliser, vérifier et hasher le snapshot déterministe JSON/messages à R2.

Impact :

Cette réserve ne remet pas en cause les résultats techniques de la baseline R0. Elle interdit seulement d’affirmer qu’un snapshot JSON canonique existait déjà.

## 12. Collecte des tests

Commande :

`& ".\venv\Scripts\python.exe" -m pytest --collect-only -q`

Première sortie observée :

`195 tests collected in 1.29s`

Capture finale avec code retour :

- sortie : `195 tests collected in 1.22s`
- code retour : `0`

Résultat attendu : `195 tests`

Résultat observé : `195 tests`

Écart : `0`

Verdict : `PASS`

## 13. Tests ciblés

### 13.1 Tests CLI

Commande :

`& ".\venv\Scripts\python.exe" -m pytest tests/test_main_cli.py -q`

Première exécution observée :

`7 passed in 5.67s`

Capture finale :

- sortie : `7 passed in 5.54s`
- code retour : `0`

Verdict : `PASS`

### 13.2 Baseline des messages

Commande :

`& ".\venv\Scripts\python.exe" -m pytest tests/test_message_baseline.py -q`

Première exécution observée :

`8 passed in 0.88s`

Capture finale :

- sortie : `8 passed in 0.98s`
- code retour : `0`

Verdict : `PASS`

## 14. Suite complète

Commande :

`& ".\venv\Scripts\python.exe" -m pytest -q`

Première exécution observée :

`195 passed in 7.07s`

Capture finale :

- sortie : `195 passed in 7.53s`
- code retour : `0`

Résultats :

- tests collectés : `195`
- tests réussis : `195`
- échecs : `0`
- erreurs signalées : `0`
- skips affichés : `0`

Verdict : `PASS`

## 15. Contrôles Git finaux capturés

### 15.1 git diff --check

Commande :

`git diff --check`

Sortie observée :

`<sortie vide>`

Code retour :

`0`

Verdict : `PASS`

### 15.2 Diff sémantique CRLF-neutral

Commande :

`git diff --ignore-cr-at-eol --quiet`

Sortie observée :

`<sortie vide>`

Code retour :

`0`

Verdict : `PASS`

### 15.3 Git status après création du checkpoint vide

Commande :

`git status --short`

Sortie observée :

`?? docs/checkpoints/`

Code retour :

`0`

Cette sortie correspond au seul changement documentaire attendu et autorisé de R0.

Aucun fichier fonctionnel n’est modifié.

Verdict : `CONFORME`

## 16. Risques contrôlés

### 16.1 Confusion CRLF/LF

- Risque : traiter un changement de fins de ligne comme une modification fonctionnelle.
- Protection : `git diff --ignore-cr-at-eol --quiet`.
- Résultat : code retour `0`.

### 16.2 Mauvais interpréteur Python

- Risque : utiliser l’alias global Python 3.13 malgré l’indicateur `(venv)`.
- Protection : utilisation explicite de `.\venv\Scripts\python.exe`.
- Résultat : Python `3.12.10`, `venv_active=True`.

### 16.3 Faux snapshot JSON

- Risque : promouvoir un ancien rapport timestampé comme oracle.
- Protection : recherche des fichiers suivis et des références Git.
- Résultat : aucun rapport historique promu en snapshot canonique.

### 16.4 Modification fonctionnelle pendant R0

- Risque : commencer R1 ou la fondation avant la clôture du préflight.
- Protection : allowlist limitée à `docs/checkpoints/preflight_v4.md`.
- Résultat : aucun code fonctionnel modifié.

## 17. Interdictions respectées

- aucun `reset` ;
- aucun `rebase` ;
- aucun `amend` ;
- aucun `force-push` ;
- aucun déplacement de tag ;
- aucune suppression de branche ;
- aucun changement de branche fonctionnelle ;
- aucun fichier Python modifié ;
- aucun test supprimé, modifié ou affaibli ;
- aucun changement dans le pipeline, les parsers, les règles ou les XSD ;
- aucune dépendance installée ou mise à jour ;
- aucun téléchargement réseau ;
- aucun snapshot JSON inventé ;
- aucun démarrage de R1 ;
- aucun démarrage de R2 ;
- aucun démarrage de la fondation Multiprofils ;
- aucun `CLAUDE.md`, workpack, Skill ou fichier `.claude` créé.

## 18. Matrice d’acceptation

| Critère | Preuve | Verdict |
|---|---|---|
| Branche attendue | `v3-xsd-improvements` | PASS |
| HEAD attendu | `727c36406c2ede71a9e90c5c7aaa77d8793d3df2` | PASS |
| Tag historique | `1967d3d3548bf9e1d0fdc7dd83480dcceac9d6d7` | PASS |
| Python explicite | Python 3.12.10 du venv | PASS |
| Versions enregistrées | Python/lxml/xmlschema/elementpath/pytest | PASS |
| ZIP récent | SHA-256 `DB4216...FCCA7EA` | PASS |
| ZIP historique | SHA-256 `5B8AA3...C5B72` | PASS |
| Baseline messages | SHA-256 `5D6051...A4E8` | PASS |
| Blob baseline | HEAD = working tree | PASS |
| Snapshot JSON préexistant | absent | RÉSERVE DOCUMENTÉE |
| Collecte | 195, exit 0 | PASS |
| CLI | 7, exit 0 | PASS |
| Messages | 8, exit 0 | PASS |
| Suite complète | 195, exit 0 | PASS |
| Diff sémantique | exit 0 | PASS |
| `git diff --check` | exit 0 | PASS |
| Modification fonctionnelle | aucune | PASS |
| Changement documentaire | `docs/checkpoints/preflight_v4.md` seulement | CONFORME |

## 19. Verdict R0

- Référence Git : `PASS`
- Environnement : `PASS`
- Artefacts ZIP : `PASS`
- Baseline comportementale : `PASS`
- Collecte : `PASS`
- Tests ciblés : `PASS`
- Suite complète : `PASS`
- Intégrité Git : `PASS`
- Modification fonctionnelle : `AUCUNE`
- Snapshot JSON canonique préexistant : `ABSENT — RÉSERVE R0-SNAPSHOT-01`

**Verdict R0 : `PASS AVEC RÉSERVE DOCUMENTAIRE R0-SNAPSHOT-01`.**

La réserve ne porte pas sur le code, les tests ou l’intégrité de la baseline. Elle porte uniquement sur l’absence d’un snapshot JSON canonique préexistant. Sa résolution est planifiée à R2 par la création et le hash d’un snapshot déterministe JSON/messages.

## 20. Conditions post-écriture

Avant de déclarer formellement R0 fermée, les contrôles post-écriture suivants doivent être exécutés :

1. vérifier que `docs/checkpoints/preflight_v4.md` existe et possède une taille non nulle ;
2. relire le fichier ;
3. calculer son SHA-256 ;
4. exécuter `git diff --check` ;
5. exécuter `git status --short` ;
6. vérifier que le seul changement reste `docs/checkpoints/preflight_v4.md`.

Aucun passage à R1 n’est autorisé avant validation de ces contrôles.
