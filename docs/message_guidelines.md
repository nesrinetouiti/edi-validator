# Message Guidelines — EDI Validator

## Objectif

Ce document fixe le style et la structure des messages visibles dans le rapport JSON produit par le validateur EDI. Il s'applique à tous les profils actuels et futurs (AIFE BASE, AIFE FULL, PEPPOL, EN16931, OASIS, CII, Factur-X, CreditNote).

Tout nouveau profil ou toute nouvelle règle ajoutée doit respecter ces contraintes. Ce document est le contrat de qualité à lire avant de toucher `report_generator.py`, `business_rules.py` ou `xsd_validator.py`.

---

## Principes généraux

- **Orienté correction** : chaque message doit dire à l'utilisateur *quoi corriger*, pas seulement *ce qui s'est passé*.
- **Non technique** : aucun terme interne (nom de classe Python, chemin de fichier local, nom de méthode) ne doit apparaître dans les messages visibles.
- **Fidèle et fiable** : ne jamais inventer une valeur, une balise ou un champ. Si l'information n'est pas disponible de manière fiable, ne pas l'inclure.
- **Stable** : les messages doivent rester lisibles si le moteur de validation change de bibliothèque ou de version.

---

## Template — Erreur XSD (IRR_SYNTAX)

Décrit une non-conformité structurelle détectée par la validation de schéma.

| Champ JSON         | Contenu attendu |
|--------------------|-----------------|
| `code`             | `IRR_SYNTAX` (toujours) |
| `niveau`           | `"SYNTAXIQUE XSD"` |
| `message`          | Description lisible de l'écart structurel. Peut mentionner la balise attendue et/ou la balise trouvée si fiable. Ne doit pas contenir `xsd:sequence`, `XMLSchemaChildrenValidationError`, de chemin local ou de terme Python. |
| `recommandation`   | Action corrective concrète. Doit être non vide si la zone ou la balise est identifiable. Ne doit contenir aucun terme technique interne. |
| `chemin`           | Chemin XPath dans le document (ex. `/Invoice/cac:TaxTotal`). |
| `ligne`            | Numéro de ligne XML si disponible, sinon `null`. |
| `occurrences`      | Nombre d'erreurs identiques dédupliquées. |

**Règles de formulation :**
- Si la balise attendue est identifiable avec certitude : la mentionner dans le message et la recommandation.
- Si la balise attendue est ambiguë : ne pas inventer — formuler de manière générique.
- Si une zone métier est identifiable : la mentionner dans le message (ex. « Bloc vendeur », « Informations fiscales »).

---

## Template — Erreur métier (REJ_SEMAN)

Décrit une violation d'une règle de gestion validée après le parsing.

| Champ JSON         | Contenu attendu |
|--------------------|-----------------|
| `code`             | `REJ_SEMAN` (toujours) |
| `niveau`           | `"REGLE METIER"` |
| `regle`            | Identifiant de la règle (ex. `BR-S-9`, `G1.01`). |
| `champ_bt`         | Business Term concerné (ex. `BT-117`), si disponible. |
| `nom_champ`        | Libellé lisible du champ (ex. `"Montant de TVA (ventilation)"`). |
| `balise_xml`       | Balise XML source (ex. `cbc:TaxAmount`), si disponible. |
| `valeur_recue`     | Valeur effectivement trouvée dans la facture, si disponible. |
| `valeur_attendue`  | Valeur ou plage attendue, si disponible et calculable de manière fiable. |
| `message`          | Description claire du problème. Doit mentionner le champ BT, la valeur reçue et la valeur attendue quand disponibles. |
| `recommandation`   | Action corrective concrète. Doit mentionner la règle, la référence normative et le calcul si applicable. |
| `ligne`            | Numéro de ligne XML source, si disponible. |

**Exemple de style conforme (BR-S-9) :**
> *Message* : « Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 205,00 €. Valeur calculée : 200,00 €. Base taxable (BT-116) : 1 000,00 €. Taux de TVA (BT-119) : 20 %. »
>
> *Recommandation* : « Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. »

**Exemple de style conforme (G1.01) :**
> *Recommandation* : « Utiliser un code de document autorisé par l'AIFE v3.1 (règle G1.01). La liste complète est disponible dans les spécifications AIFE v3.1. »

---

## Template — Erreur de fichier entrant (IRR_*)

Décrit un problème détecté avant la validation XSD.

| Champ JSON         | Contenu attendu |
|--------------------|-----------------|
| `code`             | `IRR_EMPTY_FILE`, `IRR_NOT_XML`, `IRR_XML_MALFORMED`, `IRR_XML_INVALID_CHAR`, `IRR_TYPE`, etc. |
| `message`          | Description lisible de l'obstacle (fichier vide, format non reconnu, encoding invalide). |
| `recommandation`   | Action corrective orientée utilisateur (vérifier le format, l'encodage, l'extension, le profil). |

Les messages `IRR_*` ne doivent pas mentionner le profil courant par défaut s'ils seront utilisés dans un contexte multiprofils. Préférer : « Le document soumis n'est pas un fichier XML valide. » plutôt que « Le profil AIFE BASE exige un fichier XML. »

---

## Règles de confiance des recommandations XSD

Le champ `confiance_recommandation` est interne (non exposé en JSON). Il guide la formulation :

| Niveau   | Condition                                    | Comportement                            |
|----------|----------------------------------------------|-----------------------------------------|
| `haute`  | Balise attendue identifiée avec certitude    | Mentionner la balise dans la recommandation |
| `moyenne`| Zone métier identifiable, balise ambiguë     | Mentionner la zone, formuler génériquement |
| `faible` | Aucun contexte fiable                        | Recommandation générique sans invention |

---

## Éléments interdits dans les messages utilisateur

Ne doivent **jamais** apparaître dans `message` ou `recommandation` :

- `xsd:sequence`
- `XMLSchemaChildrenValidationError`
- Tout chemin local (`C:\`, `file:/`, `\Temp`, `/tmp/`)
- Noms de classes ou modules Python internes
- Noms de fonctions internes
- Traces d'erreur Python
- Valeurs inventées (balises non confirmées, valeurs calculées approximatives présentées comme certaines)

---

## Notes de compatibilité multiprofils

- Les templates ci-dessus sont indépendants du profil. Le contenu des champs `message` et `recommandation` varie selon le profil, mais la structure JSON reste identique.
- Le champ `profil` dans le rapport identifie le profil courant (`BASE`, `PEPPOL`, `EN16931`, etc.). Les messages ne doivent pas hardcoder le nom du profil sauf via ce champ.
- Les références normatives dans les recommandations (`AIFE v3.1`, `EN16931`, `Annexe 7`) doivent correspondre au profil effectivement validé.

---

## Checklist avant commit

- [ ] Aucun message visible ne contient `xsd:sequence`
- [ ] Aucun message visible ne contient `XMLSchemaChildrenValidationError`
- [ ] Aucun message visible ne contient de chemin local (`C:`, `file:/`, `\Temp`, `/tmp/`)
- [ ] Les recommandations XSD sont non vides quand la zone est identifiable
- [ ] BR-S-9 mentionne BT-116, BT-117, BT-119, valeur déclarée, valeur calculée
- [ ] G1.01 (et règles similaires à liste de référence) renvoie vers la spécification complète
- [ ] Une erreur XSD ne déclenche pas REJ_SEMAN
- [ ] Une facture valide produit `erreurs: []`, `nb_erreurs: 0`, `code_statut: 250`
- [ ] `pytest tests/ -q` passe intégralement
