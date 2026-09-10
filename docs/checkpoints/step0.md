# Checkpoint R2 — Socle V3 post-vérification de la baseline messages

**Étape :** R2 — Checkpoint post-vérification de la baseline messages
**Date :** 2026-09-10
**Statut :** R2 FERMÉE — CHECKPOINT VERSIONNÉ, BRANCHE FONDATION CRÉÉE

---

## 1. Environnement observé

* **Dépôt :** `C:\Users\GIGABYTE\Desktop\edi-validator`
* **OS :** Windows
* **Terminal :** PowerShell intégré à VS Code
* **Python :** `3.12.10`
* **Branche de départ :** `v3-xsd-improvements`
* **HEAD de départ :** `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`
* **Working tree au démarrage de R2 :** propre

Le dépôt contient plusieurs branches historiques et de travail.
Le présent checkpoint décrit uniquement l’état réellement observé sur la branche checkoutée pendant R2.

Aucune autre branche ni aucun tag n’a été modifié pendant les vérifications R1/R2.

---

## 2. Continuité R0

**Statut R0 :**

`R0 FERMÉE ET SAUVEGARDÉE SUR GITHUB`

**Verdict conservé :**

`PASS AVEC RÉSERVE DOCUMENTAIRE R0-SNAPSHOT-01`

**Checkpoint R0 :**

`docs/checkpoints/preflight_v4.md`

**SHA-256 observé :**

`67de2d715be148256c7c80c30d3cfebda8c46b93c41296337c18ae29c812c388`

---

## 3. Baseline fonctionnelle V3

**Baseline fonctionnelle :**

`727c36406c2ede71a9e90c5c7aaa77d8793d3df2`

**HEAD post-R0 observé :**

`2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`

### Comparaison de `rules/business_rules.py`

Commande exécutée :

```text
git diff --exit-code 727c36406c2ede71a9e90c5c7aaa77d8793d3df2 -- rules/business_rules.py
```

Résultat observé :

```text
EXIT_CODE=0
```

Conclusion :

`rules/business_rules.py` est identique entre la baseline fonctionnelle V3 et le HEAD post-R0 observé.

### Comparaison globale baseline → HEAD post-R0

Commande exécutée :

```text
git diff --name-status 727c36406c2ede71a9e90c5c7aaa77d8793d3df2..HEAD
```

Résultat observé :

```text
A       docs/checkpoints/preflight_v4.md
```

Le seul changement versionné observé entre la baseline fonctionnelle et le HEAD post-R0 est donc le checkpoint documentaire R0.

Aucun changement fonctionnel post-baseline n’a été identifié.

---

## 4. Clôture de R1

**Verdict R1 :**

`R1 FERMÉE — NO-OP, BASELINE MESSAGES CONFIRMÉE`

R1 n’a introduit :

* aucun changement fonctionnel ;
* aucune modification de règle ;
* aucune modification de message ou recommandation ;
* aucune adaptation de test ;
* aucune modification de snapshot ;
* aucun commit fonctionnel ;
* aucun travail Multiprofils.

### 4.1 BR-S-9

Le message observé conserve notamment :

* `BT-117` ;
* `BG-23` ;
* la valeur déclarée ;
* la valeur calculée ;
* `BT-116` ;
* `BT-119`.

La recommandation conserve la formule :

```text
BT-117 = BT-116 × BT-119 / 100
```

ainsi que le calcul détaillé utilisant la base taxable, le taux et le montant calculé.

Un affichage incorrect de certains caractères Unicode a été observé avec PowerShell `Get-Content`.

Une relecture directe avec Python en UTF-8 a confirmé que le fichier contient correctement les caractères attendus, notamment :

* `Valeur déclarée`
* `€`
* `×`
* `Calcul détaillé`

Aucune corruption du fichier n’a été constatée.

### 4.2 G1.01

Le message observé indique que le type de facture n’appartient pas à la liste officielle autorisée par l’AIFE.

La recommandation conserve notamment :

* `AIFE v3.1`
* `380`
* `381`
* `384`
* `386`
* le renvoi vers la liste complète des spécifications AIFE v3.1.

---

## 5. Tests exécutés pendant R1

| Contrôle                         | Résultat observé      | Code de sortie |
| -------------------------------- | --------------------- | -------------: |
| Tests directs BR-S-9 / G1.01     | `2 passed in 1.62s`   |              0 |
| `tests/test_message_baseline.py` | `8 passed in 0.97s`   |              0 |
| `tests/test_rules_validator.py`  | `52 passed in 0.12s`  |              0 |
| `tests/test_report_generator.py` | `19 passed in 0.47s`  |              0 |
| `tests/test_main_cli.py`         | `7 passed in 4.14s`   |              0 |
| Suite complète                   | `195 passed in 6.91s` |              0 |
| `git diff --check`               | aucune erreur         |              0 |

État Git final R1 :

* `git status --short` : aucune sortie ;
* diff non indexé : aucune sortie ;
* diff indexé : aucune sortie ;
* HEAD final : `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`.

Le HEAD final R1 est identique au HEAD initial.

---

## 6. Vérifications propres à R2

### 6.1 État initial

Avant toute écriture R2 :

* branche : `v3-xsd-improvements`
* HEAD : `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`
* working tree : propre
* `docs/checkpoints/step0.md` : absent
* `feature/multiprofile-foundation` : absente

### 6.2 Tests rejoués pendant R2

| Contrôle                         | Résultat observé      | Code de sortie |
| -------------------------------- | --------------------- | -------------: |
| `tests/test_message_baseline.py` | `8 passed in 0.89s`   |              0 |
| `tests/test_report_generator.py` | `19 passed in 0.36s`  |              0 |
| Suite complète                   | `195 passed in 5.88s` |              0 |
| `git diff --check`               | aucune erreur         |              0 |

### 6.3 État Git après les tests R2

* `git status --short` : aucune sortie ;
* `git diff --name-status` : aucune sortie ;
* `git diff --cached --name-status` : aucune sortie ;
* HEAD : `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`.

Aucun changement fonctionnel n’a été produit par les vérifications R2.

---

## 7. Empreintes SHA-256 du socle protégé

| Fichier                            | SHA-256 observé                                                    |
| ---------------------------------- | ------------------------------------------------------------------ |
| `rules/business_rules.py`          | `d9a84cb10c2bd0d13414a1feeb0d2e2b2690e8de745d857cfdeb424b29711133` |
| `tests/test_message_baseline.py`   | `5d605134e7bf5700a06e5f7f9c01784cf38c11072f069f413b64e598d073a4e8` |
| `pipeline/report_generator.py`     | `406d787095c6724fa4867a1f2926eb732cf0fb4183c8dd3a64ac23b7b23390ad` |
| `docs/message_guidelines.md`       | `514f51b71003e43fc3f92c6f884b0a600f5eda0faa74afc7c29700d280978d59` |
| `docs/checkpoints/preflight_v4.md` | `67de2d715be148256c7c80c30d3cfebda8c46b93c41296337c18ae29c812c388` |

Ces empreintes identifient les versions exactes des fichiers vérifiés au moment du checkpoint R2.

Elles complètent les tests et les comparaisons Git ; elles ne constituent pas seules une preuve de correction fonctionnelle.

---

## 8. Continuité Git

### Baseline fonctionnelle dans l’ascendance du HEAD

Commande :

```text
git merge-base --is-ancestor 727c36406c2ede71a9e90c5c7aaa77d8793d3df2 HEAD
```

Résultat :

```text
BASELINE_IS_ANCESTOR_EXIT_CODE=0
```

La baseline fonctionnelle V3 est donc bien un ancêtre du HEAD courant.

### Tag historique V3

Tag contrôlé :

```text
v0.3.0-v3-core-messages
```

Résolution observée :

```text
1967d3d3548bf9e1d0fdc7dd83480dcceac9d6d7
```

Code de sortie :

```text
TAG_RESOLVE_EXIT_CODE=0
```

Le tag n’a pas été déplacé pendant R2.

### Historique immédiat observé

```text
2dd37ae (HEAD -> v3-xsd-improvements, origin/v3-xsd-improvements) docs: add R0 preflight checkpoint
727c364 (fix/pre-multiprofile-stabilization) Fix Windows CLI Unicode output
481c577 Fix XSD source reporting on parser failure
```

Les commandes utilisées pour ces contrôles étaient en lecture seule.

Aucun merge Git n’a été effectué.

---

## 9. Socle figé avant la fondation Multiprofils

Le socle confirmé conserve :

* les 19 règles historiques ;
* les messages historiques ;
* les recommandations historiques ;
* la baseline qualitative V3 ;
* le contrat de rapport legacy ;
* les tests historiques ;
* l’ordre et le comportement fonctionnel existants.

État vérifié avant création du checkpoint :

* suite complète Windows : `195 passed`
* HEAD : `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c`
* working tree : propre
* aucun diff fonctionnel R1
* aucun diff fonctionnel produit par les contrôles R2

La fondation Multiprofils n’est pas commencée.

---

## 10. Interdictions R2

Pendant R2 :

* ne pas modifier les 19 règles historiques ;
* ne pas modifier leurs messages ou recommandations ;
* ne pas modifier les tests ou snapshots pour masquer une divergence ;
* ne pas déplacer le tag V3 historique ;
* ne pas inventer un commit fonctionnel R1 ;
* ne pas créer de fonctionnalité Multiprofils ;
* ne pas créer les modèles, registries, resolvers ou dispatcher ;
* ne pas commencer R3 ;
* ne pas commencer l’intégration documentaire générale prévue après R2.

Le seul changement prévu dans R2 est le checkpoint documentaire :

```text
docs/checkpoints/step0.md
```

---

## 11. Clôture Git réalisée

Les opérations de clôture R2 ont été exécutées et vérifiées :

1. `docs/checkpoints/step0.md` a été relu et contrôlé ;
2. le diff indexé contenait uniquement `docs/checkpoints/step0.md` ;
3. `git diff --cached --check` a retourné un code de sortie `0` ;
4. le commit documentaire initial du checkpoint R2 a été créé :
   `ae4ec436b4d9835398f435f3cbe8829bc54f3ea1` ;
5. le parent de ce commit est :
   `2dd37aed4a91e04f6ca7758bb59a4dab9a45366c` ;
6. le commit R2 contient uniquement :
   `A docs/checkpoints/step0.md` ;
7. la branche `feature/multiprofile-foundation` a été créée depuis le commit R2 ;
8. après création de la branche, le working tree observé était propre.

Aucun fichier fonctionnel n’a été modifié par R2.

Aucun travail R3 n’a été commencé.

---

## 12. État actuel

**R1 :**

`R1 FERMÉE — NO-OP, BASELINE MESSAGES CONFIRMÉE`

**R2 :**

`R2 FERMÉE — CHECKPOINT VERSIONNÉ, BRANCHE FONDATION CRÉÉE`

**R3 :**

`NON COMMENCÉE`

**Multiprofils :**

`NON COMMENCÉ`
