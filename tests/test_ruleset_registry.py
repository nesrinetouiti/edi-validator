# tests/test_ruleset_registry.py
# Tests du registry rulesets (R4) : unicité, réutilisation des types canoniques,
# cohérence de la baseline AIFE_BASE_INVOICE_V3_19 (19 règles).

import profiles.models as models
import rules.ruleset_registry as ruleset_registry
from rules.ruleset_registry import (
    get_ruleset,
    list_rulesets,
    validate_ruleset_registry,
)


def test_ruleset_registry_ids_are_unique():
    rulesets = list_rulesets()
    ids = [r.ruleset_id for r in rulesets]
    assert len(ids) == len(set(ids))


def test_ruleset_registry_contains_exactly_fourteen_rulesets():
    assert len(list_rulesets()) == 14


def test_ruleset_registry_reuses_canonical_profile_types():
    # profiles.models reste l'unique source des enums partagés (guide §9.2).
    assert ruleset_registry.DocumentType is models.DocumentType
    assert ruleset_registry.SyntaxType is models.SyntaxType


def test_ruleset_registry_reuses_canonical_ruleset_definition():
    ruleset = get_ruleset("AIFE_BASE_INVOICE_V3_19")
    assert isinstance(ruleset, models.RulesetDefinition)


def test_get_ruleset_unknown_raises_key_error():
    try:
        get_ruleset("NOT_A_REAL_RULESET")
    except KeyError as exc:
        assert "RULESET_NOT_REGISTERED" in str(exc)
    else:
        raise AssertionError("Expected KeyError for unknown ruleset_id")


def test_aife_base_invoice_v3_19_has_exactly_nineteen_rules():
    ruleset = get_ruleset("AIFE_BASE_INVOICE_V3_19")
    assert ruleset.enabled is True
    assert len(ruleset.implementation_ids) == 19
    assert len(set(ruleset.implementation_ids)) == 19


def test_only_baseline_ruleset_is_enabled_during_foundation():
    # R14 lot 1 : EN16931_CORE_CREDITNOTE est le seul autre ruleset activé,
    # avec exactement les 8 implémentations du lot ; les 12 autres restent
    # désactivés et vides.
    for ruleset in list_rulesets():
        if ruleset.ruleset_id == "AIFE_BASE_INVOICE_V3_19":
            continue
        if ruleset.ruleset_id == "EN16931_CORE_CREDITNOTE":
            assert ruleset.enabled is True
            assert ruleset.implementation_ids == (
                "EN16931-CN.BR-02", "EN16931-CN.BR-04", "EN16931-CN.BR-05", "EN16931-CN.BR-06",
                "EN16931-CN.BR-07", "EN16931-CN.BR-08", "EN16931-CN.BR-09", "EN16931-CN.BR-10",
                # lot 2
                "EN16931-CN.BR-12", "EN16931-CN.BR-13", "EN16931-CN.BR-14",
                "EN16931-CN.BR-45", "EN16931-CN.BR-47", "EN16931-CN.BR-48",
                # lot 3
                "EN16931-CN.BR-21", "EN16931-CN.BR-22", "EN16931-CN.BR-24",
                "EN16931-CN.BR-25", "EN16931-CN.BR-26",
                # lot 4
                "EN16931-CN.BR-29", "EN16931-CN.BR-53", "EN16931-CN.BR-50",
                "EN16931-CN.UBL-SR-44", "EN16931-CN.UBL-SR-47",
                "EN16931-CN.BR-CL-16", "EN16931-CN.BR-CL-18",
                # lot 5
                "EN16931-CN.BR-CO-13", "EN16931-CN.BR-CO-15", "EN16931-CN.BR-S-09", "EN16931-CN.BR-E-01",
            )
            assert ruleset.document_types == (models.DocumentType.CREDIT_NOTE,)
            assert ruleset.required_model_types == ("CreditNote",)
            assert ruleset.code_list_refs == (
                "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305")
            continue
        if ruleset.ruleset_id == "EN16931_CORE_INVOICE":
            # R16-a lot 1 : ruleset de la facture EN 16931 activé (avant : désactivé, vide).
            assert ruleset.enabled is True
            assert ruleset.implementation_ids == (
                "EN16931-INV.BR-02", "EN16931-INV.BR-04", "EN16931-INV.BR-05", "EN16931-INV.BR-06",
                "EN16931-INV.BR-07", "EN16931-INV.BR-08", "EN16931-INV.BR-09", "EN16931-INV.BR-10",
                "EN16931-INV.BR-11",
                # lot 2
                "EN16931-INV.BR-12", "EN16931-INV.BR-13", "EN16931-INV.BR-14",
                "EN16931-INV.BR-CO-10", "EN16931-INV.BR-CO-13", "EN16931-INV.BR-CO-15", "EN16931-INV.BR-CO-16",
                # lot 3
                "EN16931-INV.BR-45", "EN16931-INV.BR-47", "EN16931-INV.BR-48", "EN16931-INV.BR-CO-18",
                "EN16931-INV.BR-CO-14", "EN16931-INV.BR-CO-17",
                "EN16931-INV.BR-S-01", "EN16931-INV.BR-S-02", "EN16931-INV.BR-S-08", "EN16931-INV.BR-S-09",
                # lot 4
                "EN16931-INV.BR-21", "EN16931-INV.BR-22", "EN16931-INV.BR-23", "EN16931-INV.BR-25",
                "EN16931-INV.BR-26", "EN16931-INV.BR-CO-11", "EN16931-INV.BR-CO-12",
                # lot 5
                "EN16931-INV.BR-32", "EN16931-INV.BR-33", "EN16931-INV.BR-37", "EN16931-INV.BR-38",
                "EN16931-INV.BR-50",
            )
            assert len(ruleset.implementation_ids) == 38
            assert ruleset.document_types == (models.DocumentType.INVOICE,)
            assert ruleset.required_parser_ids == ("ubl_invoice_en16931",)
            assert ruleset.required_model_types == ("UblInvoice",)
            assert ruleset.code_list_refs == ()
            assert ruleset.normative_source_refs == ("SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",)
            # R16-b : le ruleset sert aussi la facture Peppol (composition du profil) ; liste inchangée.
            assert ruleset.compatible_profile_ids == (
                "AIFE_BASE_UBL_INVOICE", "AIFE_FULL_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE")
            continue
        if ruleset.ruleset_id == "PEPPOL_BIS_INVOICE":
            # R16-b lot 1 — attendu actualisé (avant : désactivé, vide, parser « ubl_invoice », modèle
            # « Invoice ») : ruleset des règles Peppol de la facture activé avec les huit implémentations du
            # lot, pour la facture lue par le parser des profils EN 16931 (modèle UblInvoice). R007 et R004
            # sont en tête (dix implémentations).
            assert ruleset.enabled is True and ruleset.kind == "SPECIFIC" and ruleset.order == 20
            assert ruleset.implementation_ids == (
                "PEPPOL-INV.PEPPOL-EN16931-R007", "PEPPOL-INV.PEPPOL-EN16931-R004",
                "PEPPOL-INV.PEPPOL-EN16931-R003", "PEPPOL-INV.PEPPOL-EN16931-R010", "PEPPOL-INV.PEPPOL-EN16931-R020",
                "PEPPOL-INV.PEPPOL-EN16931-R051", "PEPPOL-INV.PEPPOL-EN16931-R053", "PEPPOL-INV.PEPPOL-EN16931-R054",
                "PEPPOL-INV.PEPPOL-EN16931-R055", "PEPPOL-INV.PEPPOL-EN16931-R005",
                # R16-b, lot 2 — attendu actualisé (avant : la liste s'arrêtait à R005, dix
                # implémentations) : les sept règles des remises, des charges et des lignes suivent.
                "PEPPOL-INV.PEPPOL-EN16931-R040", "PEPPOL-INV.PEPPOL-EN16931-R041",
                "PEPPOL-INV.PEPPOL-EN16931-R042", "PEPPOL-INV.PEPPOL-EN16931-R043",
                "PEPPOL-INV.PEPPOL-EN16931-R120", "PEPPOL-INV.PEPPOL-EN16931-R121",
                "PEPPOL-INV.PEPPOL-EN16931-R130",
                # R16-b, lot 3 — attendu actualisé (avant : la liste s'arrêtait à R130, dix-sept
                # implémentations) : les neuf compléments syntaxiques suivent — cinq règles Peppol, puis
                # quatre règles du noyau CEN que Peppol applique.
                "PEPPOL-INV.PEPPOL-EN16931-F001", "PEPPOL-INV.PEPPOL-EN16931-R008",
                "PEPPOL-INV.PEPPOL-EN16931-R002", "PEPPOL-INV.PEPPOL-EN16931-R100",
                "PEPPOL-INV.PEPPOL-EN16931-R101", "PEPPOL-INV.UBL-DT-01", "PEPPOL-INV.UBL-SR-12",
                "PEPPOL-INV.UBL-SR-18", "PEPPOL-INV.UBL-SR-48",
                # R16-b, lot 4 — attendu actualisé (avant : la liste s'arrêtait à UBL-SR-48, vingt-six
                # implémentations) : les cinq règles de listes de codes suivent.
                "PEPPOL-INV.PEPPOL-EN16931-CL002", "PEPPOL-INV.PEPPOL-EN16931-CL003",
                "PEPPOL-INV.PEPPOL-EN16931-CL006", "PEPPOL-INV.PEPPOL-EN16931-P0112",
                "PEPPOL-INV.PEPPOL-EN16931-CL001",
                # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à CL001, trente et une
                # implémentations) : les neuf règles de listes de codes du noyau CEN suivent.
                "PEPPOL-INV.BR-CL-01", "PEPPOL-INV.BR-CL-03", "PEPPOL-INV.BR-CL-04", "PEPPOL-INV.BR-CL-14",
                "PEPPOL-INV.BR-CL-16", "PEPPOL-INV.BR-CL-17", "PEPPOL-INV.BR-CL-18", "PEPPOL-INV.BR-CL-22",
                "PEPPOL-INV.BR-CL-23",
            )
            assert len(ruleset.implementation_ids) == 40                       # lot 5 — avant : 31 (lot 4 : 26)
            assert ruleset.syntaxes == (models.SyntaxType.UBL,)
            assert ruleset.document_types == (models.DocumentType.INVOICE,)
            assert ruleset.compatible_profile_ids == ("PEPPOL_BIS_UBL_INVOICE",)
            assert ruleset.required_parser_ids == ("ubl_invoice_en16931",)
            assert ruleset.required_model_types == ("UblInvoice",)
            # R16-b, lot 4 — attendu actualisé (avant : « ruleset.code_list_refs == () ») : les quatre listes des
            # assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24, exécutées par les règles de listes de
            # codes (aucune liste ne vient de l'artefact Peppol).
            # R16-b, lot 5 — attendu actualisé (avant : les quatre premières listes seulement) : les listes des neuf
            # assertions CEN du lot 5 suivent, dans l'ordre des règles (celles de BR-CL-16 et de BR-CL-18 sont les
            # listes de l'avoir, sous le même identifiant).
            assert ruleset.code_list_refs == (
                "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
                "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
                "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
                "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
                "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_17_UNCL5305",
                "EN16931_1_3_16_BR_CL_18_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
                "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21")
            # R16-b, lot 3 — attendu actualisé (avant : la seule source Peppol) : s'y ajoute la source CEN des
            # quatre règles « UBL-… ».
            assert ruleset.normative_source_refs == (
                "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH", "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED")
            continue
        if ruleset.ruleset_id == "PEPPOL_BIS_CREDITNOTE":
            # R20, lot 1 — attendu actualisé (avant : désactivé et vide) : ruleset des règles Peppol de l'avoir activé avec
            # les dix implémentations du lot, pour l'avoir lu par le parser de l'avoir (modèle CreditNote). Aucune liste
            # de codes ; source : le fichier de validation Peppol 3.0.21.
            assert ruleset.enabled is True and ruleset.kind == "SPECIFIC" and ruleset.order == 20
            # R20, lot 2 — attendu actualisé (avant : les dix implémentations du lot 1) : les sept du lot 2 à la suite.
            assert ruleset.implementation_ids == tuple("PEPPOL-CN.PEPPOL-EN16931-" + rule for rule in (
                "R007", "R004", "R003", "R010", "R020", "R051", "R053", "R054", "R055", "R005",
                "R040", "R041", "R042", "R043", "R120", "R121", "R130",
                # R20, lot 3 — attendu actualisé (avant : les dix-sept implémentations des lots 1 et 2) : les dix
                # du lot 3 à la suite.
                "F001", "R008", "R002", "R100", "R101", "R080", "CL002", "CL003", "CL006", "CL001"))
            assert ruleset.compatible_profile_ids == ("PEPPOL_BIS_UBL_CREDITNOTE",)
            assert ruleset.required_parser_ids == ("ubl_creditnote",)
            assert ruleset.required_model_types == ("CreditNote",)
            # R20, lot 3 — attendus actualisés (avant : aucune liste de codes ; source Peppol seule) : les quatre
            # listes CEN des règles CL002, CL003, CL006 et CL001 (celles de la facture Peppol) et la source CEN.
            assert ruleset.code_list_refs == (
                "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
                "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME")
            assert ruleset.normative_source_refs == (
                "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH", "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED")
            continue
        if ruleset.ruleset_id == "EN16931_CORE_CII_INVOICE":
            # R18, lot 1 — attendu actualisé (avant : désactivé, vide, modèle « Invoice ») : ruleset des règles
            # EN 16931 de la facture CII D16B activé avec les sept implémentations du lot (compléments
            # syntaxiques, puis règles métier), pour la facture lue par le parser CII (modèle CiiInvoice).
            assert ruleset.enabled is True and ruleset.kind == "COMMON" and ruleset.order == 10
            assert ruleset.implementation_ids == (
                "EN16931-CII.CII-SR-014", "EN16931-CII.CII-DT-097", "EN16931-CII.CII-DT-037",
                "EN16931-CII.BR-02", "EN16931-CII.BR-03", "EN16931-CII.BR-04", "EN16931-CII.BR-05",
                # R18, lot 2 — attendu actualisé (avant : la liste s'arrêtait à BR-05, sept implémentations) :
                # les neuf gardes de cardinalité du bloc de totaux suivent.
                "EN16931-CII.CII-SR-477", "EN16931-CII.CII-SR-478", "EN16931-CII.CII-SR-479",
                "EN16931-CII.CII-SR-480", "EN16931-CII.CII-SR-481", "EN16931-CII.CII-SR-482",
                "EN16931-CII.CII-SR-483", "EN16931-CII.CII-SR-484", "EN16931-CII.CII-SR-485",
                # R18, lot 3 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-485, seize implémentations) :
                # les neuf gardes de cardinalité suivantes du même bloc de totaux.
                "EN16931-CII.CII-SR-486", "EN16931-CII.CII-SR-487", "EN16931-CII.CII-SR-488",
                "EN16931-CII.CII-SR-489", "EN16931-CII.CII-SR-490", "EN16931-CII.CII-SR-491",
                "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494",
                # R18, lot 4 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-494, vingt-cinq implémentations) :
                # les dix règles de totaux (présence, puis calculs) suivent les gardes.
                "EN16931-CII.BR-12", "EN16931-CII.BR-13", "EN16931-CII.BR-14", "EN16931-CII.BR-15",
                "EN16931-CII.BR-CO-10", "EN16931-CII.BR-CO-11", "EN16931-CII.BR-CO-12",
                "EN16931-CII.BR-CO-13", "EN16931-CII.BR-CO-14", "EN16931-CII.BR-CO-15",
                # R18, lot 5 — attendu actualisé (avant : la liste s'arrêtait à BR-CO-15, trente-cinq implémentations) :
                # montant à payer, TVA des ventilations, puis sept règles de listes de codes.
                "EN16931-CII.BR-CO-16", "EN16931-CII.BR-CO-17", "EN16931-CII.BR-S-09",
                "EN16931-CII.BR-CL-01", "EN16931-CII.BR-CL-03", "EN16931-CII.BR-CL-04", "EN16931-CII.BR-CL-14",
                "EN16931-CII.BR-CL-16", "EN16931-CII.BR-CL-17", "EN16931-CII.BR-CL-18",
                # R18, lot 6 — attendu actualisé (avant : la liste s'arrêtait à BR-CL-18, quarante-cinq implémentations) :
                # parties de la facture, puis données des ventilations de TVA.
                "EN16931-CII.BR-06", "EN16931-CII.BR-07", "EN16931-CII.BR-08", "EN16931-CII.BR-09",
                "EN16931-CII.BR-10", "EN16931-CII.BR-11",
                "EN16931-CII.BR-45", "EN16931-CII.BR-46", "EN16931-CII.BR-47", "EN16931-CII.BR-48",
                # R18, lot 7 — attendu actualisé (avant : la liste s'arrêtait à BR-48, cinquante-cinq implémentations) :
                # lignes de la facture, existence d'une ventilation de TVA, puis TVA au taux normal.
                "EN16931-CII.BR-16", "EN16931-CII.BR-21", "EN16931-CII.BR-22", "EN16931-CII.BR-23",
                "EN16931-CII.BR-24", "EN16931-CII.BR-25", "EN16931-CII.BR-26", "EN16931-CII.BR-CO-18",
                "EN16931-CII.BR-S-01", "EN16931-CII.BR-S-02",
                # R18, lot 8 — attendu actualisé (avant : la liste s'arrêtait à BR-S-02, soixante-cinq implémentations) : remises,
                # puis charges de niveau document, moyens de paiement, puis base imposable au taux normal.
                "EN16931-CII.BR-31", "EN16931-CII.BR-32", "EN16931-CII.BR-33", "EN16931-CII.BR-36",
                "EN16931-CII.BR-37", "EN16931-CII.BR-38", "EN16931-CII.BR-49", "EN16931-CII.BR-50",
                "EN16931-CII.BR-S-08",
            )
            assert len(ruleset.implementation_ids) == 74                       # R18, lot 8 — avant : 65 (lot 7 — avant : 55 ; lot 6 — avant : 45 ; lot 5 — avant : 35 ; lot 4 — avant : 25 ; lot 3 — avant : 16)
            assert ruleset.syntaxes == (models.SyntaxType.CII,)
            assert ruleset.document_types == (models.DocumentType.INVOICE,)
            assert ruleset.compatible_profile_ids == ("CII_D16B_INVOICE", "FACTURX_CII")
            assert ruleset.required_parser_ids == ("cii_invoice",)
            assert ruleset.required_model_types == ("CiiInvoice",)
            # R18, lot 5 — attendu actualisé (avant : « code_list_refs == () ») : les sept listes de codes des règles
            # BR-CL-01, 03, 04, 14, 16, 17 et 18 de la facture CII (constantes propres au module CII).
            assert ruleset.code_list_refs == (
                "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
                "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
                "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
                "EN16931_CII_1_3_16_BR_CL_18_UNCL5305")
            assert ruleset.normative_source_refs == ("SRC_EN16931_CII_1.3.16_SCH_PREPROCESSED_D16B",)
            continue
        assert ruleset.enabled is False
        assert ruleset.implementation_ids == ()
    # R18, lot 1 — attendu actualisé (avant : quatre rulesets activés, dix désactivés et vides ; 19 + 38 + 30 + 40
    # identifiants) : cinq rulesets activés, neuf désactivés et vides ; aucun identifiant d'implémentation partagé.
    enabled = [r.ruleset_id for r in list_rulesets() if r.enabled]
    # R20, lot 1 — attendu actualisé (avant : cinq rulesets activés, PEPPOL_BIS_CREDITNOTE désactivé et vide) : le ruleset
    # des règles Peppol de l'avoir est activé à son tour (dix identifiants), à sa place dans le registre.
    assert enabled == ["AIFE_BASE_INVOICE_V3_19", "EN16931_CORE_INVOICE", "EN16931_CORE_CREDITNOTE",
                       "EN16931_CORE_CII_INVOICE", "PEPPOL_BIS_INVOICE", "PEPPOL_BIS_CREDITNOTE"]
    all_ids = [i for r in list_rulesets() for i in r.implementation_ids]
    # R18, lot 2 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 7 identifiants) : seize identifiants de la facture CII.
    # R18, lot 3 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 16 identifiants) : vingt-cinq identifiants de la facture CII.
    # R18, lot 4 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 25 identifiants) : trente-cinq identifiants de la facture CII.
    # R18, lot 5 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 35 identifiants) : quarante-cinq identifiants de la facture CII.
    # R18, lot 6 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 45 identifiants) : cinquante-cinq identifiants de la facture CII.
    # R18, lot 7 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 55 identifiants) : soixante-cinq identifiants de la facture CII.
    # R18, lot 8 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 65 identifiants) : soixante-quatorze identifiants de la facture CII.
    # R20, lot 1 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 74 identifiants) : dix identifiants des règles Peppol de
    # l'avoir.
    # R20, lot 2 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 74 + 10) : dix-sept identifiants des règles Peppol de l'avoir.
    # R20, lot 3 — attendu actualisé (avant : 19 + 38 + 30 + 40 + 74 + 17) : vingt-sept identifiants des règles Peppol de l'avoir.
    assert len(all_ids) == len(set(all_ids)) == 19 + 38 + 30 + 40 + 74 + 27  # R16-b, lot 5 — attendu actualisé (avant : 19 + 38 + 30 + 31)


def test_all_rulesets_declare_syntax_document_type_and_compatible_profiles():
    for ruleset in list_rulesets():
        assert ruleset.syntaxes
        assert ruleset.document_types
        assert ruleset.compatible_profile_ids


def test_validate_ruleset_registry_passes():
    validate_ruleset_registry()  # ne doit lever aucune exception


def test_ruleset_registry_has_no_yaml_dependency():
    # Registry Python unique : aucune source YAML ne peut jamais l'emporter.
    assert "yaml" not in dir(ruleset_registry)
    first_call = get_ruleset("AIFE_BASE_INVOICE_V3_19")
    second_call = get_ruleset("AIFE_BASE_INVOICE_V3_19")
    assert first_call == second_call
