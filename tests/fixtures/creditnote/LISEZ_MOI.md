# Fixtures CreditNote EN 16931 (R13) — données fictives

Tous les fichiers `cn_*.xml` de ce dossier sont **synthétiques** (sociétés, numéros et montants fictifs), générés pour les tests de R13
(support technique `EN16931_CORE_UBL_CREDITNOTE` : détection, politique `UBLVersionID`, XSD OASIS UBL 2.1, lecture, niveau PARSED).
Catalogue : `CATALOGUE_FIXTURES_CREDITNOTE.csv` (profil visé, erreurs introduites, résultat et messages attendus ; la colonne
`xsd_oasis_hors_pipeline` est le résultat du XSD exécuté seul, à titre d'observation).

R13 n'exécute **aucune règle métier** : les fixtures « erreur métier », « plusieurs erreurs métier » et « erreurs combinées XSD + métier »
relèvent de R14 et ne sont pas présentes ici. `cn_en16931_erreurs_xsd_multiples.xml` montre que plusieurs erreurs de structure sont
listées et qu'aucune règle n'est évaluée après un échec XSD. Les résultats observés sont vérifiés par `tests/test_ubl_creditnote.py`.
