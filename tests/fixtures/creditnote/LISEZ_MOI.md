# Fixtures CreditNote EN 16931 (R13) — données fictives

Tous les fichiers `cn_*.xml` de ce dossier sont **synthétiques** (sociétés, numéros et montants fictifs), générés pour les tests de R13
(support technique `EN16931_CORE_UBL_CREDITNOTE` : détection, politique `UBLVersionID`, XSD OASIS UBL 2.1, lecture, niveau PARSED).
Catalogue : `CATALOGUE_FIXTURES_CREDITNOTE.csv` (profil visé, erreurs introduites, résultat et messages attendus ; la colonne
`xsd_oasis_hors_pipeline` est le résultat du XSD exécuté seul, à titre d'observation).

R13 n'exécute **aucune règle métier** : les fixtures « erreur métier », « plusieurs erreurs métier » et « erreurs combinées XSD + métier »
relèvent de R14 et ne sont pas présentes ici. `cn_en16931_erreurs_xsd_multiples.xml` montre que plusieurs erreurs de structure sont
listées et qu'aucune règle n'est évaluée après un échec XSD. Les résultats observés sont vérifiés par `tests/test_ubl_creditnote.py`.

## R14, lot 1 — fixtures `cn_r14_*.xml` (données fictives)

Dix fixtures **dérivées** de `cn_en16931_valide.xml` par une mutation ciblée (origine `DERIVED`, données fictives), pour les règles
BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09 et BR-10 du ruleset `EN16931_CORE_CREDITNOTE` : une violation isolée par règle, un
document à cinq violations indépendantes, et un cas limite sans violation (adresse de l'acheteur présente sans code pays). Toutes
passent le XSD OASIS UBL 2.1 ; la colonne `regles_violees` du catalogue donne les règles attendues, vérifiées par
`tests/test_ubl_creditnote.py` (catalogue) et `tests/test_creditnote_rules.py` (pipeline réel).

BR-01 et BR-03 n'ont pas de fixture « erreur métier » : sans le marqueur exact `cbc:CustomizationID`, le profil n'est pas reconnu
(fixtures `cn_marqueur_*.xml`) ; un `cbc:IssueDate` absent ou vide est rejeté par le XSD.
