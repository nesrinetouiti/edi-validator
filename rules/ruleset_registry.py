# rules/ruleset_registry.py
# Registry canonique des rulesets (R4) : source runtime unique, sans double YAML manuel.
#
# Réutilise DocumentType/SyntaxType/RulesetDefinition depuis profiles.models
# sans jamais les redéfinir localement (guide §9.2 / WP01 §7.9).

from __future__ import annotations

from profiles.models import DocumentType, RulesetDefinition, SyntaxType

# Les 19 rule_id ACTUELLEMENT implémentés du bundle historique baseline
# (guide §9.11 — rules/business_rules.py, inchangés pendant la fondation).
_AIFE_BASE_INVOICE_V3_19_RULE_IDS: tuple[str, ...] = (
    "BR-1", "BR-2", "BR-3", "BR-5", "BR-S-9",
    "G1.01", "G1.05", "G1.07", "G1.09", "G1.10",
    "G1.14", "G1.24", "G1.36", "G2.01", "G2.31",
    "G1.12", "G1.15", "G1.16", "G6.25",
)

# R14, lot 1 — implémentations du ruleset EN16931_CORE_CREDITNOTE, dans l'ordre
# d'exécution (fonctions : rules/common/en16931_creditnote.py ; liaison fermée :
# rules/dispatcher.py). Identifiants distincts des 19 identifiants historiques.
_EN16931_CORE_CREDITNOTE_IMPLEMENTATION_IDS: tuple[str, ...] = (
    "EN16931-CN.BR-02", "EN16931-CN.BR-04", "EN16931-CN.BR-05",
    "EN16931-CN.BR-06", "EN16931-CN.BR-07", "EN16931-CN.BR-08",
    "EN16931-CN.BR-09", "EN16931-CN.BR-10",
    # Lot 2
    "EN16931-CN.BR-12", "EN16931-CN.BR-13", "EN16931-CN.BR-14",
    "EN16931-CN.BR-45", "EN16931-CN.BR-47", "EN16931-CN.BR-48",
    # Lot 3
    "EN16931-CN.BR-21", "EN16931-CN.BR-22", "EN16931-CN.BR-24",
    "EN16931-CN.BR-25", "EN16931-CN.BR-26",
    # Lot 4
    "EN16931-CN.BR-29", "EN16931-CN.BR-53", "EN16931-CN.BR-50",
    "EN16931-CN.UBL-SR-44", "EN16931-CN.UBL-SR-47",
    "EN16931-CN.BR-CL-16", "EN16931-CN.BR-CL-18",
    # Lot 5
    "EN16931-CN.BR-CO-13", "EN16931-CN.BR-CO-15", "EN16931-CN.BR-S-09", "EN16931-CN.BR-E-01",
)

# R16-a — implémentations du ruleset EN16931_CORE_INVOICE (facture UBL),
# dans l'ordre d'exécution (composition : rules/common/en16931_invoice.py ;
# fonctions communes à l'avoir : rules/common/en16931_creditnote.py ; liaison
# fermée : rules/dispatcher.py). Identifiants distincts de ceux de l'avoir et
# des 19 identifiants historiques.
_EN16931_CORE_INVOICE_IMPLEMENTATION_IDS: tuple[str, ...] = (
    "EN16931-INV.BR-02", "EN16931-INV.BR-04", "EN16931-INV.BR-05",
    "EN16931-INV.BR-06", "EN16931-INV.BR-07", "EN16931-INV.BR-08",
    "EN16931-INV.BR-09", "EN16931-INV.BR-10", "EN16931-INV.BR-11",
    # Lot 2
    "EN16931-INV.BR-12", "EN16931-INV.BR-13", "EN16931-INV.BR-14",
    "EN16931-INV.BR-CO-10", "EN16931-INV.BR-CO-13", "EN16931-INV.BR-CO-15", "EN16931-INV.BR-CO-16",
    # Lot 3
    "EN16931-INV.BR-45", "EN16931-INV.BR-47", "EN16931-INV.BR-48", "EN16931-INV.BR-CO-18",
    "EN16931-INV.BR-CO-14", "EN16931-INV.BR-CO-17",
    "EN16931-INV.BR-S-01", "EN16931-INV.BR-S-02", "EN16931-INV.BR-S-08", "EN16931-INV.BR-S-09",
    # Lot 4
    "EN16931-INV.BR-21", "EN16931-INV.BR-22", "EN16931-INV.BR-23", "EN16931-INV.BR-25",
    "EN16931-INV.BR-26", "EN16931-INV.BR-CO-11", "EN16931-INV.BR-CO-12",
    # Lot 5
    "EN16931-INV.BR-32", "EN16931-INV.BR-33", "EN16931-INV.BR-37", "EN16931-INV.BR-38", "EN16931-INV.BR-50",
)

# R16-b, lot 1 — implémentations du ruleset PEPPOL_BIS_INVOICE (facture UBL
# Peppol BIS Billing 3.0), dans l'ordre d'exécution (fonctions :
# rules/profiles/peppol_bis_invoice.py ; liaison fermée : rules/dispatcher.py).
# Identifiants distincts de tous les autres. La règle PEPPOL-EN16931-R001 n'y
# figure pas : son défaut est arrêté en amont, par la reconnaissance du profil
# (un document reconnu a toujours un cbc:ProfileID). R007 et R004 sont livrées,
# en tête : un document reconnu peut encore violer la première ou rendre la
# seconde non évaluable (identifiant coupé par un commentaire).
_PEPPOL_BIS_INVOICE_IMPLEMENTATION_IDS: tuple[str, ...] = (
    "PEPPOL-INV.PEPPOL-EN16931-R007", "PEPPOL-INV.PEPPOL-EN16931-R004",
    "PEPPOL-INV.PEPPOL-EN16931-R003", "PEPPOL-INV.PEPPOL-EN16931-R010", "PEPPOL-INV.PEPPOL-EN16931-R020",
    "PEPPOL-INV.PEPPOL-EN16931-R051", "PEPPOL-INV.PEPPOL-EN16931-R053", "PEPPOL-INV.PEPPOL-EN16931-R054",
    "PEPPOL-INV.PEPPOL-EN16931-R055", "PEPPOL-INV.PEPPOL-EN16931-R005",
    # R16-b, lot 2 — remises, charges et lignes (à la suite).
    "PEPPOL-INV.PEPPOL-EN16931-R040", "PEPPOL-INV.PEPPOL-EN16931-R041", "PEPPOL-INV.PEPPOL-EN16931-R042",
    "PEPPOL-INV.PEPPOL-EN16931-R043", "PEPPOL-INV.PEPPOL-EN16931-R120", "PEPPOL-INV.PEPPOL-EN16931-R121",
    "PEPPOL-INV.PEPPOL-EN16931-R130",
    # R16-b, lot 3 — compléments syntaxiques (à la suite) : cinq règles du
    # fichier de validation Peppol, puis quatre règles du noyau CEN que Peppol
    # applique (identifiant officiel « UBL-… », source CEN).
    "PEPPOL-INV.PEPPOL-EN16931-F001", "PEPPOL-INV.PEPPOL-EN16931-R008", "PEPPOL-INV.PEPPOL-EN16931-R002",
    "PEPPOL-INV.PEPPOL-EN16931-R100", "PEPPOL-INV.PEPPOL-EN16931-R101",
    "PEPPOL-INV.UBL-DT-01", "PEPPOL-INV.UBL-SR-12", "PEPPOL-INV.UBL-SR-18", "PEPPOL-INV.UBL-SR-48",
    # R16-b, lot 4 — listes de codes (à la suite) : cinq règles du fichier de
    # validation Peppol. Les quatre listes qu'elles lisent sont celles,
    # identiques, des assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24
    # (voir `code_list_refs` plus bas) ; aucune liste n'est recopiée depuis
    # l'artefact Peppol. PEPPOL-EN16931-CL007, CL008 et P0100, dont la liste
    # n'existe que dans cet artefact, n'y figurent pas.
    "PEPPOL-INV.PEPPOL-EN16931-CL002", "PEPPOL-INV.PEPPOL-EN16931-CL003", "PEPPOL-INV.PEPPOL-EN16931-CL006",
    "PEPPOL-INV.PEPPOL-EN16931-P0112", "PEPPOL-INV.PEPPOL-EN16931-CL001",
    # R16-b, lot 5 — listes de codes du noyau CEN que Peppol applique (à la
    # suite) : neuf règles « BR-CL-… » du fichier de validation CEN, pattern
    # « Codesmodel ». Elles ne figurent pas dans EN16931_CORE_INVOICE et n'y
    # entrent pas. Leurs listes sont celles de leurs assertions (voir
    # `code_list_refs` plus bas) ; celles de BR-CL-16 et de BR-CL-18 sont les
    # listes déjà déclarées pour l'avoir, sous le même identifiant.
    "PEPPOL-INV.BR-CL-01", "PEPPOL-INV.BR-CL-03", "PEPPOL-INV.BR-CL-04", "PEPPOL-INV.BR-CL-14",
    "PEPPOL-INV.BR-CL-16", "PEPPOL-INV.BR-CL-17", "PEPPOL-INV.BR-CL-18", "PEPPOL-INV.BR-CL-22",
    "PEPPOL-INV.BR-CL-23",
)

# R20, lot 1 — implémentations du ruleset PEPPOL_BIS_CREDITNOTE (avoir UBL
# Peppol BIS Billing 3.0), dans l'ordre d'exécution (fonctions :
# rules/profiles/peppol_bis_creditnote.py ; liaison fermée : rules/dispatcher.py).
# Identifiants distincts de tous les autres, en particulier de ceux des règles
# Peppol de la facture (« PEPPOL-INV.… ») : mêmes assertions officielles,
# fonctions propres au modèle de l'avoir. La règle PEPPOL-EN16931-R001 n'y
# figure pas : son défaut est arrêté en amont, par la reconnaissance du profil.
# Les règles EN 16931 de l'avoir que le profil réutilise s'exécutent dans
# EN16931_CORE_CREDITNOTE, une seule fois : elles ne figurent pas ici.
_PEPPOL_BIS_CREDITNOTE_IMPLEMENTATION_IDS: tuple[str, ...] = (
    "PEPPOL-CN.PEPPOL-EN16931-R007", "PEPPOL-CN.PEPPOL-EN16931-R004",
    "PEPPOL-CN.PEPPOL-EN16931-R003", "PEPPOL-CN.PEPPOL-EN16931-R010", "PEPPOL-CN.PEPPOL-EN16931-R020",
    "PEPPOL-CN.PEPPOL-EN16931-R051", "PEPPOL-CN.PEPPOL-EN16931-R053", "PEPPOL-CN.PEPPOL-EN16931-R054",
    "PEPPOL-CN.PEPPOL-EN16931-R055", "PEPPOL-CN.PEPPOL-EN16931-R005",
    # R20, lot 2 — remises, charges et lignes (mêmes assertions que la facture
    # Peppol, R16-b lot 2 ; fonctions propres au modèle de l'avoir).
    "PEPPOL-CN.PEPPOL-EN16931-R040", "PEPPOL-CN.PEPPOL-EN16931-R041",
    "PEPPOL-CN.PEPPOL-EN16931-R042", "PEPPOL-CN.PEPPOL-EN16931-R043",
    "PEPPOL-CN.PEPPOL-EN16931-R120", "PEPPOL-CN.PEPPOL-EN16931-R121", "PEPPOL-CN.PEPPOL-EN16931-R130",
    # R20, lot 3 — compléments syntaxiques (F001, R008, R002, R100, R101 :
    # assertions de la facture Peppol, R16-b lot 3 ; R080 : propre à l'avoir),
    # puis listes de codes (CL002, CL003, CL006, CL001 : assertions de la facture
    # Peppol, R16-b lot 4). Leurs quatre listes sont celles, identiques, des
    # assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24 (voir
    # `code_list_refs` plus bas). PEPPOL-EN16931-CL007, CL008 et P0101, dont la
    # liste n'existe que dans l'artefact Peppol (réserve A3), n'y figurent pas.
    "PEPPOL-CN.PEPPOL-EN16931-F001", "PEPPOL-CN.PEPPOL-EN16931-R008", "PEPPOL-CN.PEPPOL-EN16931-R002",
    "PEPPOL-CN.PEPPOL-EN16931-R100", "PEPPOL-CN.PEPPOL-EN16931-R101", "PEPPOL-CN.PEPPOL-EN16931-R080",
    "PEPPOL-CN.PEPPOL-EN16931-CL002", "PEPPOL-CN.PEPPOL-EN16931-CL003", "PEPPOL-CN.PEPPOL-EN16931-CL006",
    "PEPPOL-CN.PEPPOL-EN16931-CL001",
)

# R18, lot 1 — implémentations du ruleset EN16931_CORE_CII_INVOICE (facture CII
# D16B), dans l'ordre d'exécution (fonctions : rules/common/
# en16931_cii_invoice.py ; liaison fermée : rules/dispatcher.py). Identifiants
# distincts de tous les autres. Source unique : le fichier de validation CEN de
# EN 16931 pour CII (1.3.16). Les compléments syntaxiques (« CII-SR-… »,
# « CII-DT-… ») sont en tête : ce sont les préconditions des règles métier.
# BR-01, CII-SR-009 et CII-SR-010 n'y figurent pas : leur défaut est arrêté en
# amont, par la sélection du profil (spécification exacte et unique).
_EN16931_CORE_CII_INVOICE_IMPLEMENTATION_IDS: tuple[str, ...] = (
    "EN16931-CII.CII-SR-014", "EN16931-CII.CII-DT-097", "EN16931-CII.CII-DT-037",
    "EN16931-CII.BR-02", "EN16931-CII.BR-03", "EN16931-CII.BR-04", "EN16931-CII.BR-05",
    # R18, lot 2 — gardes de cardinalité du bloc de totaux (à la suite, avant tout
    # calcul monétaire des lots suivants) : ni couverture métier, ni complément.
    "EN16931-CII.CII-SR-477", "EN16931-CII.CII-SR-478", "EN16931-CII.CII-SR-479",
    "EN16931-CII.CII-SR-480", "EN16931-CII.CII-SR-481", "EN16931-CII.CII-SR-482",
    "EN16931-CII.CII-SR-483", "EN16931-CII.CII-SR-484", "EN16931-CII.CII-SR-485",
    # R18, lot 3 — gardes de cardinalité, suite (mêmes bloc et place : avant tout calcul).
    "EN16931-CII.CII-SR-486", "EN16931-CII.CII-SR-487", "EN16931-CII.CII-SR-488",
    "EN16931-CII.CII-SR-489", "EN16931-CII.CII-SR-490", "EN16931-CII.CII-SR-491",
    "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494",
    # R18, lot 4 — totaux de la facture, après les gardes : présence, puis calculs.
    "EN16931-CII.BR-12", "EN16931-CII.BR-13", "EN16931-CII.BR-14", "EN16931-CII.BR-15",
    "EN16931-CII.BR-CO-10", "EN16931-CII.BR-CO-11", "EN16931-CII.BR-CO-12",
    "EN16931-CII.BR-CO-13", "EN16931-CII.BR-CO-14", "EN16931-CII.BR-CO-15",
    # R18, lot 5 — montant à payer, TVA des ventilations, puis listes de codes.
    "EN16931-CII.BR-CO-16", "EN16931-CII.BR-CO-17", "EN16931-CII.BR-S-09",
    "EN16931-CII.BR-CL-01", "EN16931-CII.BR-CL-03", "EN16931-CII.BR-CL-04", "EN16931-CII.BR-CL-14",
    "EN16931-CII.BR-CL-16", "EN16931-CII.BR-CL-17", "EN16931-CII.BR-CL-18",
    # R18, lot 6 — parties de la facture, puis présence des données des ventilations de TVA.
    "EN16931-CII.BR-06", "EN16931-CII.BR-07", "EN16931-CII.BR-08", "EN16931-CII.BR-09",
    "EN16931-CII.BR-10", "EN16931-CII.BR-11",
    "EN16931-CII.BR-45", "EN16931-CII.BR-46", "EN16931-CII.BR-47", "EN16931-CII.BR-48",
    # R18, lot 7 — lignes de la facture, existence d'une ventilation de TVA, puis TVA au taux normal.
    "EN16931-CII.BR-16", "EN16931-CII.BR-21", "EN16931-CII.BR-22", "EN16931-CII.BR-23",
    "EN16931-CII.BR-24", "EN16931-CII.BR-25", "EN16931-CII.BR-26", "EN16931-CII.BR-CO-18",
    "EN16931-CII.BR-S-01", "EN16931-CII.BR-S-02",
    # R18, lot 8 — remises, puis charges de niveau document, moyens de paiement, puis base imposable au taux normal.
    "EN16931-CII.BR-31", "EN16931-CII.BR-32", "EN16931-CII.BR-33",
    "EN16931-CII.BR-36", "EN16931-CII.BR-37", "EN16931-CII.BR-38",
    "EN16931-CII.BR-49", "EN16931-CII.BR-50", "EN16931-CII.BR-S-08",
)

# 14 ruleset_id canoniques — guide §9.10 / WP01 §7.9.
_RULESETS: tuple[RulesetDefinition, ...] = (
    RulesetDefinition(
        ruleset_id="AIFE_BASE_INVOICE_V3_19",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("AIFE_BASE_UBL_INVOICE",),
        required_parser_ids=("ubl_invoice",),
        required_model_types=("Invoice",),
        implementation_ids=_AIFE_BASE_INVOICE_V3_19_RULE_IDS,
        code_list_refs=("ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES"),
        normative_source_refs=(),
        order=1,
        enabled=True,
    ),
    RulesetDefinition(
        ruleset_id="EN16931_CORE_INVOICE",
        kind="COMMON",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=(
            "AIFE_BASE_UBL_INVOICE",
            "AIFE_FULL_UBL_INVOICE",
            "PEPPOL_BIS_UBL_INVOICE",
            "EN16931_CORE_UBL_INVOICE",
        ),
        # R16-a : exécutable pour la facture lue par le parser des profils
        # EN 16931 (modèle UblInvoice) ; jamais pour le modèle du service
        # historique AIFE. Composition partielle et déclarée comme telle (lot
        # livré ci-dessus) : ce n'est pas une couverture exhaustive de la norme
        # EN 16931.
        required_parser_ids=("ubl_invoice_en16931",),
        required_model_types=("UblInvoice",),
        implementation_ids=_EN16931_CORE_INVOICE_IMPLEMENTATION_IDS,
        code_list_refs=(),
        normative_source_refs=("SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",),
        order=10,
        enabled=True,
    ),
    RulesetDefinition(
        ruleset_id="EN16931_CORE_CREDITNOTE",
        kind="COMMON",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.CREDIT_NOTE,),
        compatible_profile_ids=(
            "AIFE_BASE_UBL_CREDITNOTE",
            "AIFE_FULL_UBL_CREDITNOTE",
            "PEPPOL_BIS_UBL_CREDITNOTE",
            "EN16931_CORE_UBL_CREDITNOTE",
        ),
        required_parser_ids=("ubl_creditnote",),
        required_model_types=("CreditNote",),
        # R14 : composition partielle et déclarée comme telle (lots livrés
        # ci-dessus). Ce n'est pas une couverture exhaustive de la norme
        # EN 16931.
        implementation_ids=_EN16931_CORE_CREDITNOTE_IMPLEMENTATION_IDS,
        # Listes de codes des assertions BR-CL-16 et BR-CL-18 (artefacts CEN
        # 1.3.16), exécutées par rules/common/en16931_creditnote.py.
        code_list_refs=("EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305"),
        normative_source_refs=("SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",),
        order=10,
        enabled=True,
    ),
    RulesetDefinition(
        ruleset_id="EN16931_CORE_CII_INVOICE",
        kind="COMMON",
        syntaxes=(SyntaxType.CII,),
        document_types=(DocumentType.INVOICE,),
        # R17 : `CII_D16B_INVOICE` remplace `CII_D22B_INVOICE` (profil archivé).
        compatible_profile_ids=("CII_D16B_INVOICE", "FACTURX_CII"),
        # R18, lot 1 : exécutable pour la facture lue par le parser CII (modèle
        # CiiInvoice — avant : « Invoice », modèle du service historique, qu'aucun
        # parser CII ne produit). Composition partielle et déclarée comme telle
        # (lot livré ci-dessus) : ce n'est pas une couverture exhaustive de la
        # norme EN 16931. Factur-X reste reporté : rien ne s'exécute pour lui.
        required_parser_ids=("cii_invoice",),
        required_model_types=("CiiInvoice",),
        implementation_ids=_EN16931_CORE_CII_INVOICE_IMPLEMENTATION_IDS,
        # R18, lot 5 — listes des sept assertions BR-CL-01, 03, 04, 14, 16, 17 et 18
        # du fichier de validation CEN pour CII (artefacts 1.3.16), recopiées et
        # exécutées par rules/common/en16931_cii_invoice.py ; identifiants propres
        # à la facture CII (aucune liste partagée avec un autre profil).
        code_list_refs=(
            "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
            "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
            "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
            "EN16931_CII_1_3_16_BR_CL_18_UNCL5305",
        ),
        normative_source_refs=("SRC_EN16931_CII_1.3.16_SCH_PREPROCESSED_D16B",),
        order=10,
        enabled=True,
    ),
    RulesetDefinition(
        ruleset_id="UBL_BASIC_STRUCTURE",
        kind="STRUCTURAL",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE, DocumentType.CREDIT_NOTE),
        compatible_profile_ids=(
            "OASIS_UBL_INVOICE",
            "OASIS_UBL_CREDITNOTE",
            "UBL_GENERIC_INVOICE",
            "UBL_GENERIC_CREDITNOTE",
        ),
        required_parser_ids=("ubl_invoice", "ubl_creditnote"),
        required_model_types=("Invoice", "CreditNote"),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=5,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="CII_BASIC_STRUCTURE",
        kind="STRUCTURAL",
        syntaxes=(SyntaxType.CII,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("CII_D16B_INVOICE",),
        required_parser_ids=("cii_invoice",),
        # R18, lot 1 : modèle du parser CII (avant : « Invoice »). Ruleset vide
        # et désactivé : le profil ne le déclare pas.
        required_model_types=("CiiInvoice",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=5,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="AIFE_BASE_INVOICE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("AIFE_BASE_UBL_INVOICE",),
        required_parser_ids=("ubl_invoice",),
        required_model_types=("Invoice",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="AIFE_BASE_CREDITNOTE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.CREDIT_NOTE,),
        compatible_profile_ids=("AIFE_BASE_UBL_CREDITNOTE",),
        required_parser_ids=("ubl_creditnote",),
        required_model_types=("CreditNote",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="AIFE_FULL_INVOICE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("AIFE_FULL_UBL_INVOICE",),
        required_parser_ids=("ubl_invoice",),
        required_model_types=("Invoice",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="AIFE_FULL_CREDITNOTE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.CREDIT_NOTE,),
        compatible_profile_ids=("AIFE_FULL_UBL_CREDITNOTE",),
        required_parser_ids=("ubl_creditnote",),
        required_model_types=("CreditNote",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="PEPPOL_BIS_INVOICE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("PEPPOL_BIS_UBL_INVOICE",),
        # R16-b, lot 1 : exécutable pour la facture lue par le parser des
        # profils EN 16931 (modèle UblInvoice), après EN16931_CORE_INVOICE dans
        # la composition du profil ; jamais pour le modèle du service historique
        # AIFE. Composition partielle et déclarée comme telle (lots livrés
        # ci-dessus : lot 1, puis lot 2 — remises, charges et lignes —, puis
        # lot 3 — compléments syntaxiques —, puis lot 4 — listes de codes —,
        # puis lot 5 — listes de codes du noyau CEN) : ce n'est pas une
        # couverture exhaustive de Peppol BIS Billing 3.0.
        # Seconde source (lot 3) : le fichier de validation CEN, pour les
        # quatre règles « UBL-… », (lot 4) pour les listes de codes et (lot 5)
        # pour les neuf règles « BR-CL-… » et leurs listes.
        required_parser_ids=("ubl_invoice_en16931",),
        required_model_types=("UblInvoice",),
        implementation_ids=_PEPPOL_BIS_INVOICE_IMPLEMENTATION_IDS,
        # R16-b, lot 4 — listes de codes des assertions CEN BR-CL-19, BR-CL-20,
        # BR-CL-06 et BR-CL-24 (artefacts CEN 1.3.16), exécutées par
        # rules/profiles/peppol_bis_invoice.py pour PEPPOL-EN16931-CL002, CL003,
        # CL006 et CL001.
        # R16-b, lot 5 — s'y ajoutent les listes des neuf assertions CEN
        # BR-CL-01, 03, 04, 14, 16, 17, 18, 22 et 23, exécutées par le même
        # module (les listes de BR-CL-16 et de BR-CL-18 sont celles de l'avoir).
        code_list_refs=(
            "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
            "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
            "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
            "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
            "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_17_UNCL5305",
            "EN16931_1_3_16_BR_CL_18_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
            "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21",
        ),
        normative_source_refs=(
            "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH",
            "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",
        ),
        order=20,
        enabled=True,
    ),
    RulesetDefinition(
        ruleset_id="PEPPOL_BIS_CREDITNOTE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.UBL,),
        document_types=(DocumentType.CREDIT_NOTE,),
        compatible_profile_ids=("PEPPOL_BIS_UBL_CREDITNOTE",),
        # R20, lot 1 : exécutable pour l'avoir lu par le parser de l'avoir
        # (modèle CreditNote), après EN16931_CORE_CREDITNOTE dans la composition
        # du profil. Composition partielle et déclarée comme telle (lot livré
        # ci-dessus) : ce n'est pas une couverture exhaustive de Peppol BIS
        # Billing 3.0. Aucune liste de codes à ce lot. Avant R20 : vide et
        # désactivé. R20, lot 2 : sept règles ajoutées à la suite (remises,
        # charges et lignes) ; toujours aucune liste de codes. R20, lot 3 : six
        # compléments syntaxiques et quatre règles de listes de codes ajoutés à
        # la suite.
        required_parser_ids=("ubl_creditnote",),
        required_model_types=("CreditNote",),
        implementation_ids=_PEPPOL_BIS_CREDITNOTE_IMPLEMENTATION_IDS,
        # R20, lot 3 — listes de codes des assertions CEN BR-CL-19, BR-CL-20,
        # BR-CL-06 et BR-CL-24 (artefacts CEN 1.3.16, EUPL 1.2), exécutées par
        # rules/profiles/peppol_bis_creditnote.py pour PEPPOL-EN16931-CL002,
        # CL003, CL006 et CL001 : les mêmes identifiants et les mêmes objets que
        # pour la facture Peppol (R16-b, lot 4), jamais une seconde copie.
        code_list_refs=(
            "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
            "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
        ),
        # R20, lot 3 — seconde source : le fichier de validation CEN, d'où
        # viennent les quatre listes (provenance identique à la facture Peppol).
        normative_source_refs=(
            "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH",
            "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",
        ),
        order=20,
        enabled=True,
    ),
    RulesetDefinition(
        # R17 : ruleset spécifique du profil CII D16B (avant : `CII_D22B_INVOICE`).
        # R18, lot 1 : il reste vide et désactivé. Toutes les règles de la liste
        # fermée du profil viennent du fichier de validation CEN de EN 16931 pour
        # CII et s'exécutent dans EN16931_CORE_CII_INVOICE, où l'ordre imposé
        # (gardes de cardinalité avant tout calcul) peut être tenu. Modèle du
        # parser CII (avant : « Invoice »).
        ruleset_id="CII_D16B_INVOICE",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.CII,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("CII_D16B_INVOICE",),
        required_parser_ids=("cii_invoice",),
        required_model_types=("CiiInvoice",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
    RulesetDefinition(
        ruleset_id="FACTURX_CII",
        kind="SPECIFIC",
        syntaxes=(SyntaxType.CII,),
        document_types=(DocumentType.INVOICE,),
        compatible_profile_ids=("FACTURX_CII",),
        required_parser_ids=("facturx_extractor", "cii_invoice"),
        required_model_types=("Invoice",),
        implementation_ids=(),
        code_list_refs=(),
        normative_source_refs=(),
        order=20,
        enabled=False,
    ),
)

_RULESETS_BY_ID: dict[str, RulesetDefinition] = {r.ruleset_id: r for r in _RULESETS}


def get_ruleset(ruleset_id: str) -> RulesetDefinition:
    ruleset = _RULESETS_BY_ID.get(ruleset_id)
    if ruleset is None:
        raise KeyError("RULESET_NOT_REGISTERED")
    return ruleset


def list_rulesets() -> tuple[RulesetDefinition, ...]:
    return _RULESETS


def validate_ruleset_registry() -> None:
    """Vérifie unicité/cohérence des rulesets déclarés. Lève ValueError au premier défaut."""
    if len(_RULESETS) != 14:
        raise ValueError("RULESET_REGISTRY_COUNT_INVALID")

    seen_ids: set[str] = set()
    for ruleset in _RULESETS:
        if ruleset.ruleset_id in seen_ids:
            raise ValueError("RULESET_ID_DUPLICATE")
        seen_ids.add(ruleset.ruleset_id)

        if not ruleset.syntaxes:
            raise ValueError("RULESET_SYNTAXES_REQUIRED")
        if not ruleset.document_types:
            raise ValueError("RULESET_DOCUMENT_TYPES_REQUIRED")
        if not ruleset.compatible_profile_ids:
            raise ValueError("RULESET_COMPATIBLE_PROFILES_REQUIRED")

        if ruleset.ruleset_id == "AIFE_BASE_INVOICE_V3_19":
            if not ruleset.enabled or len(ruleset.implementation_ids) != 19:
                raise ValueError("AIFE_BASE_INVOICE_V3_19_MUST_HAVE_19_RULES")
        else:
            if ruleset.enabled and not ruleset.implementation_ids:
                raise ValueError("ENABLED_RULESET_WITHOUT_IMPLEMENTATION")
