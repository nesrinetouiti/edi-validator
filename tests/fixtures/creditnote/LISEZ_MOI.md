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

## R14, corrections du lot 1 et lots 2 à 5 (données fictives)

Toutes les fixtures `cn_r14_*.xml` et `cn_frontiere_*.xml` sont **dérivées** d'une fixture valide (`cn_en16931_valide.xml` ou
`cn_en16931_multi_taux_remises_devises.xml`) par une mutation ciblée ; aucune donnée réelle. Le catalogue donne, pour chacune, les
règles attendues (colonne `regles_violees`), vérifiées dans le vrai pipeline par `tests/test_ubl_creditnote.py` et
`tests/test_creditnote_rules.py`.

- **Corrections du lot 1** : espaces au sens XML et espace insécable (`cn_r14_br02_numero_espace*.xml`), plusieurs
  `cac:PartyLegalEntity` (`cn_r14_br06_deux_*.xml`).
- **Frontières** (`cn_frontiere_*.xml`, `REGISTRE_REGLES_INTERCEPTEES.csv`) : une fixture par règle arrêtée par le XSD avant toute
  règle métier (BR-03, BR-15, BR-16, BR-31, BR-36, BR-41, BR-46, BR-49, BR-55) ; BR-01 est arrêtée par la détection
  (`cn_marqueur_absent.xml`). Ces règles ne sont jamais exécutées ni émises : le rejet structurel n'est pas une évaluation métier.
- **Lot 2** (totaux, ventilations de TVA), **lot 3** (lignes d'avoir), **lot 4** (période, devise de TVA, paiement, listes de codes),
  **lot 5** (calculs, exonération) : une violation isolée par règle, des cas limites sans violation et, par lot, un document à
  plusieurs violations indépendantes (`cn_r14_lot2_…`, `cn_r14_lot3_…`, `cn_r14_lot4_…`, `cn_r14_lot5_erreurs_multiples.xml`).
- Depuis le lot 5, un opérande absent viole à la fois la règle de présence et la règle de calcul qui l'utilise (par exemple
  `cn_r14_br13_total_ht_absent.xml` : BR-13, BR-CO-13 et BR-CO-15), comme dans les assertions officielles.

- **R14-FINAL — occurrences répétables** (`cn_r14_occ_*.xml`, cinq fixtures) : totaux de TVA placés dans une ligne, deux périodes
  de niveau document, deux catégories de TVA sur un article. Chaque occurrence est lue et contrôlée, pas seulement la première.
  La période d'une ligne relève d'une règle non livrée (BR-30) : `cn_r14_br29_periode_ligne_incoherente.xml` n'émet donc aucune
  violation.
- **Messages** : depuis R14-FINAL, message et recommandation sont des phrases en français courant, sans code de règle ni chemin
  XML ; ces éléments restent dans les champs techniques du rapport. Les phrases exactes sont fixées par
  `tests/test_creditnote_messages.py`.
- **Validation manuelle** : `tests/manual_validation/EN16931_CORE_UBL_CREDITNOTE/` contient des copies identiques de 83 de ces
  92 fixtures, classées pour un essai à la main dans Streamlit (mode d'emploi et catalogue sur place). Ce dossier-ci reste la
  source ; aucune fixture n'y est déplacée ni renommée.
- **Affichage** (`cn_r14_affichage_texte_balise.xml`) : le code de catégorie de TVA de l'article contient du texte qui ressemble
  à du balisage (inoffensif), une esperluette, des guillemets et des apostrophes. Le moteur publie la valeur telle quelle
  (BR-CL-18) ; l'interface doit l'afficher comme du texte (`tests/test_a10_prototype.py`).
- **Nom du fichier de rapport** (`cn_r14_numero_caracteres_speciaux.xml`) : le numéro de l'avoir contient deux-points, chevrons,
  guillemets, barres obliques et points de remontée. L'avoir reste sans anomalie ; le rapport est enregistré dans le dossier de
  sortie sous un nom assaini et garde le numéro d'origine (`tests/test_report_filename.py`).

Exemple officiel CEN `ubl-tc434-creditnote1.xml` (artefacts de validation 1.3.16, EUPL 1.2) : rejoué hors de ce dossier, depuis
`docs/sources_normatives`, sans être recopié ici.
