# -*- coding: utf-8 -*-
"""R20, lot 1 — règles Peppol BIS Billing 3.0 de l'avoir UBL (profil PEPPOL_BIS_UBL_CREDITNOTE).

Le profil exécute sa composition déclarée : les 30 règles de EN16931_CORE_CREDITNOTE (celles de l'avoir EN 16931
de R14, mêmes fonctions, mêmes identifiants, exécutées une seule fois), puis les dix règles du lot 1 du ruleset
PEPPOL_BIS_CREDITNOTE (rules/profiles/peppol_bis_creditnote.py) : PEPPOL-EN16931-R007, R004, R003, R010, R020,
R051, R053, R054, R055 et R005, dans cet ordre. R20, lot 2 : sept règles s'y ajoutent, à la suite (remises, charges
et lignes) : PEPPOL-EN16931-R040, R041, R042, R043, R120, R121 et R130.

Source des assertions : PEPPOL-EN16931-UBL.sch, release 3.0.21 (lue, jamais exécutée). Les contextes des
assertions désignent indifféremment l'avoir et la facture (« ubl-creditnote:CreditNote | ubl-invoice:Invoice »,
chemins relatifs) : les attendus de ce fichier sont écrits à la main d'après leur texte, puis confrontés au vrai
pipeline ; ils ne sont jamais régénérés.

Contrat : WP07, R20 ; préflight R19 du 21/11/2026 (§5 compteurs, §6 découpage de R20). Liste fermée du profil :
les 66 lignes de MATRICE_Q9_FINALE.csv (62 PROMUE, 4 EXCLUE — Tier B), `VERIFIED` documentaire par la procédure
interne Q9_INTERNE / Q10_INTERNE, non indépendante.

Fixtures : tests/fixtures/creditnote_peppol/cnp_r20_*.xml (synthétiques, dérivées de l'avoir Peppol de référence
cnp_valide_billing_01.xml). Exemple d'origine OpenPeppol : data/real_cases/peppol/unsupported/ (octets protégés,
lu seulement). Aucun contrôle ne dépend des fins de ligne du checkout.
"""
from __future__ import annotations

import copy
import csv
import dataclasses
import json
from pathlib import Path

import pytest

import pipeline.validator as validator
from models.credit_note import CreditNote, CreditNoteLineContext, CreditNotePriceBaseQuantity, XmlLocation
from models.ubl_invoice import (
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblDocumentContext,
    UblPartyOccurrence,
    UblQuantityOccurrence,
    UblTaxCurrencyCodeOccurrence,
    UblTaxTotalOccurrence,
)
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from parsers.ubl_parser import parse_ubl
from pipeline import report_generator
from pipeline.validator import validate_document, validate_invoice
from profiles import registry
from profiles.detector import detect_document
from profiles.models import ProfileStatus, ResolutionReason, RulesetResolution, ValidationLevel
from profiles.registry import get_profile, list_profiles
from profiles.resolution_context import ValidationTargetContext
from rules import dispatcher
from rules.common import en16931_creditnote as cn_rules
from rules.profiles import peppol_bis_creditnote as peppol_cn
from rules.profiles import peppol_bis_invoice as peppol_inv
from rules.ruleset_registry import get_ruleset, list_rulesets, validate_ruleset_registry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_peppol"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
PEP_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol" / "unsupported" / "base-creditnote-correction.xml"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
REFERENCE = "cnp_valide_billing_01.xml"

PROFILE_ID = "PEPPOL_BIS_UBL_CREDITNOTE"
RULESET = "PEPPOL_BIS_CREDITNOTE"
EN_RULESET = "EN16931_CORE_CREDITNOTE"
COMPOSITION = [EN_RULESET, RULESET]
P = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
P01 = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"

R007, R004, R003 = "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004", "PEPPOL-EN16931-R003"
R010, R020, R051 = "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R020", "PEPPOL-EN16931-R051"
R053, R054, R055, R005 = "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054", "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005"

# Liste fermée des règles livrées au lot 1, dans l'ordre d'exécution (écrite à la main ; préflight R19, §6).
LOT1_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005)
R040, R041, R042, R043 = "PEPPOL-EN16931-R040", "PEPPOL-EN16931-R041", "PEPPOL-EN16931-R042", "PEPPOL-EN16931-R043"
R120, R121, R130 = "PEPPOL-EN16931-R120", "PEPPOL-EN16931-R121", "PEPPOL-EN16931-R130"
# R20, lot 2 : liste fermée du lot 2, à la suite du lot 1 (préflight R19, §6.5 ; ordre de la facture Peppol).
LOT2_RULE_IDS = (R040, R041, R042, R043, R120, R121, R130)
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS
# R20, lot 2 — attendu actualisé (avant : les dix implémentations du lot 1) : dix-sept implémentations.
LOT_IMPLEMENTATION_IDS = tuple("PEPPOL-CN." + rule_id for rule_id in LOT_RULE_IDS)
# Couvertures de la liste fermée du profil (MATRICE_Q9_FINALE.csv, lignes PEPPOL_BIS_UBL_CREDITNOTE).
LOT_COVERAGE = {
    R007: "COV-PEP-13", R004: "COV-PEP-14", R003: "COV-PEP-15", R010: "COV-PEP-16", R020: "COV-PEP-16",
    R051: "COV-PEP-18", R053: "COV-PEP-17", R054: "COV-PEP-17", R055: "COV-PEP-17", R005: "COV-PEP-17",
    # R20, lot 2
    R040: "COV-PEP-19", R041: "COV-PEP-19", R042: "COV-PEP-19", R043: "COV-PEP-19",
    R120: "COV-PEP-20", R121: "COV-PEP-20", R130: "COV-PEP-20",
}
INTERCEPTED_UPSTREAM = ("PEPPOL-EN16931-R001",)
EN_CN_COUNT = 30

CHECKS = {rule_id: function for _impl, rule_id, _cov, function in peppol_cn.IMPLEMENTATIONS}
EVALUATED = (peppol_cn.SCOPE_EVALUATED, None)
NOT_APPLICABLE = (peppol_cn.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
MULTIPLE_VALUES = (peppol_cn.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)
FRAGMENTED = (peppol_cn.SCOPE_NOT_EVALUABLE, peppol_cn.MOTIF_FRAGMENTED_TEXT)
UNREADABLE = (peppol_cn.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_UNREADABLE_VALUE)

# ============================================================
# Liste fermée du profil (préflight R19, §5 ; MATRICE_Q9_FINALE.csv) — écrite à la main
# ============================================================
# Règles métier : 27 du noyau EN 16931 de l'avoir (12 couvertures COV-CN) + 18 Peppol (8 couvertures COV-PEP-13..20),
# plus 2 EXCLUE (Tier B). Compléments syntaxiques : 8 PROMUE + 1 EXCLUE. Listes de codes : 9 PROMUE + 1 EXCLUE.
CLOSED_CORE_BUSINESS = {
    "BR-01": "COV-CN-01", "BR-02": "COV-CN-02", "BR-03": "COV-CN-02", "BR-04": "COV-CN-03", "BR-05": "COV-CN-04",
    "BR-06": "COV-CN-05", "BR-08": "COV-CN-05", "BR-09": "COV-CN-05", "BR-07": "COV-CN-06", "BR-10": "COV-CN-06",
    "BR-12": "COV-CN-07", "BR-13": "COV-CN-07", "BR-14": "COV-CN-07", "BR-15": "COV-CN-07", "BR-CO-13": "COV-CN-10",
    "BR-CO-15": "COV-CN-12", "BR-S-09": "COV-CN-14", "BR-45": "COV-CN-15", "BR-46": "COV-CN-15", "BR-47": "COV-CN-15",
    "BR-48": "COV-CN-15", "BR-16": "COV-CN-16", "BR-21": "COV-CN-16", "BR-22": "COV-CN-16", "BR-24": "COV-CN-16",
    "BR-25": "COV-CN-16", "BR-26": "COV-CN-16",
}
CLOSED_PEPPOL_BUSINESS = {
    "PEPPOL-EN16931-R001": "COV-PEP-13", R007: "COV-PEP-13", R004: "COV-PEP-14", R003: "COV-PEP-15",
    R020: "COV-PEP-16", R010: "COV-PEP-16", R053: "COV-PEP-17", R054: "COV-PEP-17", R055: "COV-PEP-17",
    R005: "COV-PEP-17", R051: "COV-PEP-18", "PEPPOL-EN16931-R040": "COV-PEP-19", "PEPPOL-EN16931-R041": "COV-PEP-19",
    "PEPPOL-EN16931-R042": "COV-PEP-19", "PEPPOL-EN16931-R043": "COV-PEP-19", "PEPPOL-EN16931-R120": "COV-PEP-20",
    "PEPPOL-EN16931-R121": "COV-PEP-20", "PEPPOL-EN16931-R130": "COV-PEP-20",
}
CLOSED_COMPLEMENTS = ("PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002", "PEPPOL-EN16931-R100",
                      "PEPPOL-EN16931-R101", "PEPPOL-EN16931-R080", "UBL-SR-44", "UBL-SR-47")
CLOSED_CODE_LISTS = ("PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL006",
                     "PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0101", "BR-CL-16", "BR-CL-18")
EXCLUDED_TIER_B = ("BR-CO-17", "BR-CO-18", "UBL-DT-01", "BR-CL-01")
# Règles de la liste interceptées en amont : jamais comptées évaluées (R14 : reconnaissance et schéma ; R001 :
# reconnaissance du profil).
INTERCEPTED_CORE = ("BR-01", "BR-03", "BR-15", "BR-16", "BR-46")
# Listes propres à l'artefact Peppol, licence de redistribution non établie (réserve A3) : non livrées.
WITHHELD = ("PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0101")


# ============================================================
# Outils
# ============================================================

def _run(name, tmp_path, **kwargs):
    path = name if isinstance(name, Path) else FIX / name
    return validate_document(str(path), output_dir=str(tmp_path), **kwargs)


def _rules(report):
    return [e["regle"] for e in report["erreurs"]]


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


def _reference():
    return parse_ubl_creditnote(str(FIX / REFERENCE))


class RuleSpies:
    """Compte et ordonne les appels réels des implémentations liées au dispatcher."""

    def __init__(self, monkeypatch):
        self.calls = []
        bindings = {key: self._spy(key, function) for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()}
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

    def _spy(self, key, function):
        def spy(model):
            self.calls.append(key)
            return function(model)
        return spy

    def peppol_cn_calls(self):
        return [key for key in self.calls if key.startswith("PEPPOL-CN.")]


# ============================================================
# Composition : fermée, ordonnée, traçable
# ============================================================

def test_lot_composition_is_closed_ordered_and_traceable():
    assert peppol_cn.RULESET_ID == RULESET
    # R20, lot 2 — attendus actualisés (avant : 10 implémentations, celles du lot 1) : 17, lot 1 puis lot 2.
    assert peppol_cn.IMPLEMENTATION_IDS == LOT_IMPLEMENTATION_IDS and len(LOT_IMPLEMENTATION_IDS) == 17
    assert [(impl, rule, coverage) for impl, rule, coverage, _function in peppol_cn.IMPLEMENTATIONS] == [
        ("PEPPOL-CN." + rule, rule, LOT_COVERAGE[rule]) for rule in LOT_RULE_IDS]
    assert peppol_cn.RULE_ID_BY_IMPLEMENTATION == dict(zip(LOT_IMPLEMENTATION_IDS, LOT_RULE_IDS))
    for implementation_id, _rule_id, _coverage, function in peppol_cn.IMPLEMENTATIONS:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__module__ == "rules.profiles.peppol_bis_creditnote"
    # Identifiants d'implémentation distincts de tous les autres rulesets ; fonctions distinctes de celles de la
    # facture Peppol (mêmes identifiants officiels, autre modèle).
    others = {i for ruleset in list_rulesets() if ruleset.ruleset_id != RULESET for i in ruleset.implementation_ids}
    assert not others & set(LOT_IMPLEMENTATION_IDS)
    invoice_functions = {function for _i, _r, _c, function in peppol_inv.IMPLEMENTATIONS}
    assert not invoice_functions & set(CHECKS.values())
    assert set(peppol_inv.RULE_ID_BY_IMPLEMENTATION.values()) >= set(LOT_RULE_IDS)        # R20, lot 2 : lots 1 et 2
    # Aucune règle de l'avoir EN 16931 ne porte un identifiant officiel des lots.
    assert not set(cn_rules.RULE_ID_BY_IMPLEMENTATION.values()) & set(LOT_RULE_IDS)
    assert dispatcher._SCOPED_COMPOSITIONS[-1] is peppol_cn
    assert peppol_cn.SOURCE_REF == peppol_inv.SOURCE_REF == "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH"
    assert set(peppol_cn.SOURCE_REF_BY_IMPLEMENTATION.values()) == {peppol_cn.SOURCE_REF}


def test_ruleset_definition_is_partial_peppol_creditnote_only_and_sourced():
    validate_ruleset_registry()
    definition = get_ruleset(RULESET)
    assert definition.enabled and definition.kind == "SPECIFIC"
    assert definition.implementation_ids == LOT_IMPLEMENTATION_IDS
    assert definition.compatible_profile_ids == (PROFILE_ID,)
    assert definition.required_parser_ids == ("ubl_creditnote",) and definition.required_model_types == ("CreditNote",)
    assert definition.code_list_refs == ()                                    # aucune liste de codes au lot 1
    assert definition.normative_source_refs == (peppol_cn.SOURCE_REF,)
    en = get_ruleset(EN_RULESET)
    assert en.implementation_ids == cn_rules.IMPLEMENTATION_IDS and len(en.implementation_ids) == EN_CN_COUNT
    assert PROFILE_ID in en.compatible_profile_ids


def test_profile_ceiling_is_semantic_rules_and_never_supported():
    profile = get_profile(PROFILE_ID)
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.declared_rulesets == (EN_RULESET, RULESET)
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    assert [p.profile_id for p in list_profiles() if RULESET in p.declared_rulesets] == [PROFILE_ID]


def test_peppol_creditnote_common_implementation_once(monkeypatch, tmp_path):
    """Pour un avoir Peppol, chaque règle EN 16931 de l'avoir est appelée une seule fois (mêmes fonctions, mêmes
    identifiants que pour l'avoir EN 16931), puis chaque règle Peppol une seule fois, dans l'ordre déclaré."""
    spies = RuleSpies(monkeypatch)
    result = _run(REFERENCE, tmp_path)
    assert spies.calls == list(cn_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert len(spies.calls) == EN_CN_COUNT + 17 == len(set(spies.calls))      # R20, lot 2 — attendu actualisé (avant : + 10)
    trace = result.trace
    assert trace.ruleset_resolution.declared_rulesets == (EN_RULESET, RULESET)
    assert trace.ruleset_resolution.executable_rulesets == (EN_RULESET, RULESET)
    assert trace.rule_result.executed_rulesets == (EN_RULESET, RULESET) == trace.ruleset_used
    assert trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS
    assert trace.parser_used == "ubl_creditnote" and trace.model_type == "CreditNote"
    monkeypatch.undo()
    for implementation_id, _rule_id, _coverage, function in cn_rules.IMPLEMENTATIONS:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
    # Même document sous le seul ruleset EN 16931 de l'avoir : mêmes violations EN 16931, même texte.
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_multi_erreurs.xml"))
    expected = [(e.rule_id, e.message, e.recommendation)
                for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS for e in function(model)]
    report = _run("cnp_r20_multi_erreurs.xml", tmp_path / "multi").report
    assert expected and [(e["regle"], e["message"], e["recommandation"]) for e in report["erreurs"]
                         if not e["regle"].startswith("PEPPOL-")] == expected


def test_peppol_creditnote_business_syntax_counts(tmp_path):
    """Six compteurs du profil, cumulés après le lot 2 (préflight R19, §5 et §6.5), rapprochés de la trace réelle.
    R20, lot 2 — attendus actualisés (avant, après le lot 1 : 16 couvertures, 40 fonctions, 36 activables)."""
    closed = (list(CLOSED_CORE_BUSINESS) + list(CLOSED_PEPPOL_BUSINESS) + list(CLOSED_COMPLEMENTS)
              + list(CLOSED_CODE_LISTS))
    assert len(closed) == len(set(closed)) == 62 and not set(closed) & set(EXCLUDED_TIER_B)
    assert len(closed) + len(EXCLUDED_TIER_B) == 66
    assert (len(CLOSED_CORE_BUSINESS), len(CLOSED_PEPPOL_BUSINESS)) == (27, 18)
    assert len(set(CLOSED_CORE_BUSINESS.values())) == 12 and len(set(CLOSED_PEPPOL_BUSINESS.values())) == 8
    # Couvertures des règles réutilisées de R14 : celles de la liste (identifiants du module de l'avoir).
    cn_coverage = {rule: coverage for _i, rule, coverage, _f in cn_rules.IMPLEMENTATIONS}
    reused = [rule for rule in CLOSED_CORE_BUSINESS if rule in cn_coverage]
    assert all(cn_coverage[rule] == CLOSED_CORE_BUSINESS[rule] for rule in reused)
    assert sorted(set(CLOSED_CORE_BUSINESS) - set(reused)) == sorted(INTERCEPTED_CORE)
    assert len(reused) == 22
    # Trace réelle de l'avoir de référence : règles appelées, de la liste, et couvertures réellement atteintes.
    scope = _run(REFERENCE, tmp_path).trace.rule_scope
    called = set(scope.called)
    executed_closed = [rule for rule in closed if rule in called]
    assert sorted(executed_closed) == sorted(reused + ["UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18"]
                                             + [rule for rule in LOT_RULE_IDS])
    covered = {CLOSED_CORE_BUSINESS[rule] for rule in reused} | {
        LOT_COVERAGE[rule] for rule in LOT_RULE_IDS if rule != R004}
    # Compteurs (CLAUDE.md, qualification V1.3, point 3) :
    counters = {
        "identifiants_retenus": len(closed),                                                  # 62 (66 lignes)
        "couvertures_livrees": len(covered),                                                  # 11 + 7
        "complements_syntaxiques": len([r for r in CLOSED_COMPLEMENTS if r in called]),       # UBL-SR-44, 47 (R14)
        "fonctions_uniques_executees": len(scope.called),                                     # 30 + 17
        "verified_documentaires": len(closed),                                                # Q10_INTERNE
        "implementees_testees_activables": len(executed_closed),                              # 22 + 2 + 2 + 17
    }
    assert counters == {"identifiants_retenus": 62, "couvertures_livrees": 18, "complements_syntaxiques": 2,
                        "fonctions_uniques_executees": 47, "verified_documentaires": 62,
                        "implementees_testees_activables": 43}
    # R20, lot 2 : les couvertures COV-PEP-19 (remises et charges) et COV-PEP-20 (lignes) sont livrées.
    assert {"COV-PEP-19", "COV-PEP-20"} <= covered
    # COV-PEP-14 (R004) est déclarée à part : la règle s'exécute comme garde, mais ne peut signaler aucune anomalie
    # sur un avoir reconnu. COV-CN-01 (BR-01 seule) est interceptée par la reconnaissance du profil.
    assert "COV-PEP-14" not in covered and "COV-CN-01" not in covered
    # Quatre règles EN 16931 de l'avoir s'exécutent hors de la liste du profil : jamais comptées.
    assert sorted(called - set(closed)) == ["BR-29", "BR-50", "BR-53", "BR-E-01"]
    # Listes propres à l'artefact Peppol : retenues sans livraison, jamais appelées.
    assert not set(WITHHELD) & called


def test_no_peppol_creditnote_rule_runs_for_another_profile(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    en = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report
    assert en["ruleset_used"] == [EN_RULESET] and en["portee_validation"]["regles_appelees"] == EN_CN_COUNT
    assert en["portee_validation"]["referentiel"] == "EN 16931"
    invoice = validate_document(str(PEP_FIX / "pep_valide_processus_01.xml"), output_dir=str(tmp_path / "inv")).report
    assert invoice["ruleset_used"] == ["EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"]
    aife = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert aife["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"] and "portee_validation" not in aife
    assert spies.peppol_cn_calls() == []


def test_peppol_creditnote_no_invoice_only_rule(monkeypatch, tmp_path):
    """Un avoir Peppol n'exécute aucune règle de facture (EN 16931 ou Peppol), aucune règle AIFE ni CII."""
    spies = RuleSpies(monkeypatch)
    for name in (REFERENCE, "cnp_r20_multi_erreurs.xml", "cnp_r20_r003_facture_dans_extension.xml"):
        _run(name, tmp_path / name)
    assert spies.calls and all(key.startswith(("EN16931-CN.", "PEPPOL-CN.")) for key in spies.calls)


def test_peppol_creditnote_rules_accept_the_credit_note_model_only():
    others = (parse_ubl_invoice(str(PEP_FIX / "pep_valide_processus_01.xml")), parse_ubl(str(AIFE_INVOICE)),
              object(), None)
    for implementation_id, _rule_id, _coverage, function in peppol_cn.IMPLEMENTATIONS:
        for other in others:
            with pytest.raises(TypeError) as error:
                function(other)
            assert str(error.value) == "UBL_CREDIT_NOTE_MODEL_REQUIRED"
            with pytest.raises(TypeError):
                peppol_cn.evaluation_scope(implementation_id, other)
    # Et inversement : les règles Peppol de la facture refusent le modèle de l'avoir.
    for _i, _r, _c, function in peppol_inv.IMPLEMENTATIONS[:17]:        # R20, lot 2 — avant : [:10] (lot 1 seul)
        with pytest.raises(TypeError):
            function(_reference())
    with pytest.raises(KeyError) as error:
        peppol_cn.evaluation_scope("PEPPOL-INV.PEPPOL-EN16931-R003", _reference())
    assert str(error.value) == "'IMPLEMENTATION_NOT_IN_MODULE'"


def test_explicit_target_runs_the_same_composition(tmp_path):
    result = _run(REFERENCE, tmp_path, service_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert result.trace.target_provenance == validator.TARGET_PROVENANCE_EXPLICIT_CONFIRMED
    assert result.report["ruleset_used"] == COMPOSITION and result.report["compliance_status"] == "COMPLIANT"
    refused = _run(REFERENCE, tmp_path / "en", service_context=ValidationTargetContext(
        profile_id="EN16931_CORE_UBL_CREDITNOTE"))
    assert refused.report["ruleset_used"] == [] and refused.report["compliance_status"] == "NOT_EVALUATED"


def test_peppol_creditnote_rules_after_parse_only(monkeypatch, tmp_path):
    """Les règles ne s'exécutent qu'après une validation XSD réussie et une lecture réussie ; une version UBL 2.0
    déclarée refuse l'exécution des règles (politique de R13), sans faux échec de structure."""
    spies = RuleSpies(monkeypatch)
    for name, count in (("cnp_structure_une_erreur.xml", 1), ("cnp_structure_plusieurs_erreurs.xml", 2)):
        report = _run(name, tmp_path / name).report
        assert report["xsd_status"] == "FAILED" and report["ruleset_used"] == [] and _rules(report) == ["IRR_SYNTAX"] * count
    version = _run("cnp_version_ubl_2_0.xml", tmp_path / "v20")
    assert version.report["xsd_status"] == "PASSED" and version.trace.parser_used == "ubl_creditnote"
    assert [e["code"] for e in version.report["erreurs"]] == ["RULESET_INCOMPATIBLE"]
    assert version.trace.ruleset_resolution.reason is ResolutionReason.RULESET_INCOMPATIBLE
    assert spies.calls == []
    steps = _run(REFERENCE, tmp_path / "ok").trace.executed_steps
    assert steps.index(validator.STEP_XSD) < steps.index(validator.STEP_PARSE) < steps.index("dispatch_rules")


def test_peppol_creditnote_composition_incomplete_refused():
    """Composition incomplète : une implémentation du lot non liée, ou un modèle d'un autre type, fait refuser
    tout le plan avant le moindre appel (aucune exécution partielle) ; la composition réelle est complète."""
    resolution = RulesetResolution(declared_rulesets=(EN_RULESET, RULESET), executable_rulesets=(EN_RULESET, RULESET),
                                   supported=True, reason=ResolutionReason.OK)
    called = []
    bindings = {key: (lambda model, key=key: called.append(key) or []) for key in dispatcher.IMPLEMENTATION_BINDINGS}
    incomplete = dict(bindings)
    del incomplete["PEPPOL-CN.PEPPOL-EN16931-R055"]
    with pytest.raises(ValueError) as error:
        dispatcher._dispatch_rules(_reference(), resolution, ruleset_registry=dispatcher._real_registry(),
                                   implementation_bindings=incomplete)
    assert str(error.value) == "IMPLEMENTATION_NOT_BOUND" and called == []
    with pytest.raises(ValueError) as error:
        dispatcher._dispatch_rules(parse_ubl_invoice(str(PEP_FIX / "pep_valide_processus_01.xml")), resolution,
                                   ruleset_registry=dispatcher._real_registry(), implementation_bindings=bindings)
    assert str(error.value) == "MODEL_TYPE_INCOMPATIBLE" and called == []
    result = dispatcher._dispatch_rules(_reference(), resolution, ruleset_registry=dispatcher._real_registry(),
                                        implementation_bindings=bindings)
    assert result.executed_rulesets == (EN_RULESET, RULESET) and called == list(cn_rules.IMPLEMENTATION_IDS) + list(
        LOT_IMPLEMENTATION_IDS)


# ============================================================
# Règle interceptée en amont ; R007 et R004 livrées
# ============================================================

def test_upstream_intercepted_rule_is_a_closed_list_and_is_never_delivered():
    assert peppol_cn.INTERCEPTED_UPSTREAM == INTERCEPTED_UPSTREAM
    for rule_id in INTERCEPTED_UPSTREAM:
        assert rule_id not in LOT1_RULE_IDS and "PEPPOL-CN." + rule_id not in dispatcher.IMPLEMENTATION_BINDINGS
        assert "PEPPOL-CN." + rule_id not in get_ruleset(RULESET).implementation_ids


@pytest.mark.parametrize("name", ["cnp_processus_absent.xml", "cnp_processus_inconnu.xml", "cnp_processus_vide.xml",
                                  "cnp_marqueur_double_deux_points.xml", "cnp_marqueur_prefixe_tronque.xml",
                                  "cnp_marqueur_customization_absent.xml"])
def test_a_document_violating_an_upstream_condition_is_not_recognised_and_receives_no_rule(monkeypatch, tmp_path, name):
    """Un défaut visé par R001, R007 ou R004 et visible dès le premier nœud texte est arrêté par la reconnaissance
    du profil : aucune règle ne s'exécute, et aucune de ces règles n'est comptée comme évaluée."""
    assert detect_document(FIX / name).resolved_profile_id is None
    spies = RuleSpies(monkeypatch)
    report = _run(name, tmp_path).report
    assert spies.calls == [] and report["ruleset_used"] == [] and report["profile_id"] is None
    assert report["validation_level"] == "DETECTION_ONLY" and "portee_validation" not in report


def test_r007_and_r004_read_the_values_declared_in_the_profile_registry():
    assert peppol_cn.PEPPOL_BIS_PROCESS_IDS is registry.PEPPOL_BIS_PROCESS_IDS
    assert peppol_cn.PEPPOL_BIS_CUSTOMIZATION_PREFIX is registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX
    source = Path(peppol_cn.__file__).read_text(encoding="utf-8")
    for value in registry.PEPPOL_BIS_PROCESS_IDS + (registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX,):
        assert value not in source


def _root_context(**values):
    defaults = dict(is_root=True, profile_ids=[P01], customization_id_text_nodes=[[P]], buyer_references=["REF"],
                    document_currency_codes=["EUR"], location=XmlLocation(path="/cn:CreditNote", line=5))
    defaults.update(values)
    return UblDocumentContext(**defaults)


def _with_contexts(*contexts):
    model = _reference()
    model.document_contexts = list(contexts)
    return model


@pytest.mark.parametrize("values, violated", [
    ([P01], False), ([" \n" + P01 + "\t"], False),
    (["urn:peppol:france:billing:regulated"], False),             # approuvé par $profile (hors support local)
    (["urn:peppol:bis:billing_with_response"], False),
    ([P01 + "x"], True), ([P01.upper()], True), ([""], True), ([], True),
    ([P01 + " "], True),                                       # espace insécable : pas un espace XML
])
def test_r007_compares_the_whole_normalised_value_to_the_approved_identifiers(values, violated):
    errors = CHECKS[R007](_with_contexts(_root_context(profile_ids=values)))
    assert bool(errors) is violated


def test_r007_reads_the_root_only_and_is_reported_once():
    nested = _root_context(is_root=False, profile_ids=["inconnu"])
    assert CHECKS[R007](_with_contexts(_root_context(), nested)) == []
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R007, _with_contexts(_root_context(profile_ids=[P01, P01]))) == (
        MULTIPLE_VALUES)
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R007, _with_contexts(nested)) == NOT_APPLICABLE


@pytest.mark.parametrize("name, nodes", [
    ("cnp_r20_r004_commentaire_puis_deux_points.xml", [P, "::x"]),
    ("cnp_r20_r004_commentaire_au_milieu.xml", [P, "#suite"]),
])
def test_specification_identifier_split_by_a_comment_makes_r004_not_evaluable(tmp_path, name, nodes):
    model = parse_ubl_creditnote(str(FIX / name))
    (root,) = [c for c in model.document_contexts if c.is_root]
    assert root.customization_id_text_nodes == [nodes]
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R004, model) == FRAGMENTED and CHECKS[R004](model) == []
    result = _run(name, tmp_path)
    assert result.trace.rule_scope.not_evaluable == ((R004, "TEXTE_FRAGMENTE"),)
    scope = result.report["portee_validation"]
    detail = scope["detail_non_evaluees"][-1]
    assert (detail["regle"], detail["statut"], detail["motif"]) == (R004, "NON_EVALUABLE", "TEXTE_FRAGMENTE")
    assert "coupé en plusieurs morceaux" in detail["explication"]
    assert result.report["compliance_status"] == "COMPLIANT"                    # règle non évaluée : jamais une violation


def test_r004_never_emits_a_violation_and_fails_closed():
    assert CHECKS[R004](_reference()) == []
    for nodes in ([[P + "#x"]], [[" " + P]], [[]]):
        model = _with_contexts(_root_context(customization_id_text_nodes=nodes))
        if nodes == [[]]:
            with pytest.raises(ValueError):                                     # élément vide : jamais reconnu
                CHECKS[R004](model)
        else:
            assert CHECKS[R004](model) == []
    with pytest.raises(ValueError) as error:
        CHECKS[R004](_with_contexts(_root_context(customization_id_text_nodes=[[P + "::x"]])))
    assert str(error.value) == "SPECIFICATION_IDENTIFIER_NOT_RECOGNISED"
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R004, _with_contexts(
        _root_context(customization_id_text_nodes=[[P], [P]]))) == MULTIPLE_VALUES


# ============================================================
# Fixtures du lot : règles violées, par le vrai pipeline
# ============================================================

R20_FIXTURES = sorted(p.name for p in FIX.glob("cnp_r20_*.xml"))
EXPECTED_R20_FIXTURE_COUNT = 75          # R20, lot 2 — attendu actualisé (avant : 37, lot 1 seul) : 37 + 38

# Fixture -> règles en violation, dans l'ordre du rapport (écrit à la main d'après le texte des assertions).
# Les règles EN 16931 qui apparaissent sont la conséquence inévitable du défaut introduit (elles précèdent toujours
# les règles Peppol : ordre de la composition).
FIXTURE_VIOLATIONS = {
    "cnp_r20_r007_texte_apres_commentaire.xml": [R007],               # valeur entière : « …1.0x »
    "cnp_r20_r007_commentaire_en_fin.xml": [],
    "cnp_r20_r004_commentaire_puis_deux_points.xml": [],              # R004 non évaluable
    "cnp_r20_r004_commentaire_au_milieu.xml": [],                     # R004 non évaluable
    "cnp_r20_r003_reference_absente.xml": [R003],
    "cnp_r20_r003_commande_seule.xml": [],
    "cnp_r20_r003_reference_vide.xml": [],                            # un élément vide existe (R008 non livrée)
    "cnp_r20_r003_document_dans_extension.xml": [R003, R053],         # second élément CreditNote
    "cnp_r20_r003_facture_dans_extension.xml": [R003, R053],          # élément Invoice dans l'avoir
    "cnp_r20_r010_acheteur_sans_adresse.xml": [R010],
    "cnp_r20_r010_adresse_vide.xml": [],
    "cnp_r20_r010_acheteur_sans_partie.xml": ["BR-07", "BR-10"],      # R010 non applicable
    "cnp_r20_r010_partie_dans_extension.xml": [R010],
    "cnp_r20_r020_vendeur_sans_adresse.xml": [R020],
    "cnp_r20_r051_devise_total_differente.xml": [R051],
    "cnp_r20_r051_devise_imbriquee_differente.xml": [R051],
    "cnp_r20_r051_base_imposable_devise_differente.xml": [R051],
    "cnp_r20_r051_remise_de_prix_devise_differente.xml": [R051],
    "cnp_r20_r051_code_devise_espace.xml": [R051],
    "cnp_r20_r051_devise_montant_vide.xml": [R051],
    "cnp_r20_r051_devise_document_absente.xml": ["BR-05"] + [R051] * 9,
    "cnp_r20_r051_total_comptabilisation_non_vise.xml": [],
    "cnp_r20_r053_aucun_total_ventile.xml": ["BR-CO-15", R053],
    "cnp_r20_r053_deux_totaux_ventiles.xml": ["BR-CO-15", R053],
    "cnp_r20_r054_devise_sans_second_total.xml": ["BR-53", R054, R055],
    "cnp_r20_r054_second_total_sans_devise.xml": [R054],
    "cnp_r20_r054_deux_totaux_sans_ventilation.xml": [R054],
    "cnp_r20_r054_deux_totaux_sans_devise.xml": [R054],
    "cnp_r20_r055_signes_opposes.xml": [R055],
    "cnp_r20_r055_montant_nul.xml": [],
    "cnp_r20_r055_avoir_montants_negatifs.xml": [],                   # mêmes signes, aucune inversion
    "cnp_r20_r055_total_dans_autre_devise.xml": ["BR-53", R055],
    "cnp_r20_r005_devise_identique.xml": [R054, R005],
    "cnp_r20_r005_devise_espaces.xml": ["BR-53", R054, R005],         # BR-53 : comparaison au caractère près
    "cnp_r20_r005_commentaire_dans_code.xml": [],                     # R005 non évaluable
    "cnp_r20_r005_devises_vides.xml": ["BR-05", "BR-53", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005],
    "cnp_r20_multi_erreurs.xml": ["BR-10", R003, R010, R020, R051, R054, R005],
}
LOT1_FIXTURES = frozenset(FIXTURE_VIOLATIONS)
# R20, lot 2 — fixture -> règles en violation, dans l'ordre du rapport (écrit à la main d'après le texte des
# assertions, puis confronté au vrai pipeline). Les fixtures du lot 1 ne violent aucune règle du lot 2.
FIXTURE_VIOLATIONS.update({
    "cnp_r20_r040_document_montant_errone.xml": [R040],               # 20.00 pour 5 % de 200.00 (attendu 10.00)
    "cnp_r20_r040_document_conforme.xml": [],
    "cnp_r20_r040_ligne_ecart_limite.xml": [],                        # écart égal à la marge : bornes incluses
    "cnp_r20_r040_ligne_hors_marge.xml": [R040],
    "cnp_r20_r040_signe_inverse.xml": [R040],                         # -20.00 n'est pas 20.00 : aucune inversion
    "cnp_r20_r040_charge_negative_conforme.xml": [],                  # -20.00 = 10 % de -200.00
    "cnp_r20_r041_pourcentage_sans_base.xml": [R041],
    "cnp_r20_r041_capte_avant_r043.xml": [R041],                      # indicateur « 0 » : R043 ne reçoit pas l'élément
    "cnp_r20_r041_document_dans_extension.xml": [R003, R053, R041],   # avoir placé dans une extension
    "cnp_r20_r042_base_sans_pourcentage.xml": [R042],
    "cnp_r20_r042_document_charge.xml": [R042],
    "cnp_r20_r043_indicateur_zero.xml": [R043],
    "cnp_r20_r043_indicateur_un_et_montant_net.xml": [R043, R120],    # « 1 » : charge exclue du calcul de R120
    "cnp_r20_r043_indicateur_espaces.xml": [],
    "cnp_r20_r043_commentaire_dans_indicateur.xml": [],               # R043 non évaluable ; R120 lit la valeur entière
    "cnp_r20_r043_remise_de_prix_hors_contexte.xml": [],              # remise de prix : hors des contextes
    "cnp_r20_r120_montant_net_errone.xml": [R120],
    "cnp_r20_r120_ecart_limite.xml": [],
    "cnp_r20_r120_ecart_hors_marge.xml": [R120],
    "cnp_r20_r120_quantite_absente.xml": ["BR-22", R120],             # quantité comptée pour 1
    "cnp_r20_r120_prix_absent.xml": ["BR-26", R120],                  # prix compté pour 0
    "cnp_r20_r120_montant_net_absent.xml": ["BR-24", R120],           # montant net compté pour 0
    "cnp_r20_r120_quantite_de_base.xml": [],
    "cnp_r20_r120_division_non_decimale.xml": [],                     # R120 non évaluable (précision de la division)
    "cnp_r20_r120_arrondi_remises.xml": [],                           # 0.245 arrondi à 0.25
    "cnp_r20_r120_arrondi_charge_negative.xml": [],                   # -0.245 arrondi à -0.24
    "cnp_r20_r120_signe_inverse.xml": [R120],
    "cnp_r20_r120_deuxieme_ligne.xml": [R120],
    "cnp_r20_r120_ligne_de_facture_dans_extension.xml": [R003, R053, R120],   # quantité facturée non lue
    "cnp_r20_r121_quantite_de_base_nulle.xml": [R121],
    "cnp_r20_r121_quantite_de_base_negative.xml": [R121],
    "cnp_r20_r130_unite_differente.xml": [R130],
    "cnp_r20_r130_unite_espaces.xml": [R130],
    "cnp_r20_r130_quantite_sans_unite.xml": [R130],
    "cnp_r20_r130_quantite_de_base_sans_unite.xml": [],               # sans unitCode : hors contexte
    "cnp_r20_r130_sans_quantite_creditee.xml": ["BR-22"],             # not($hasQuantity)
    "cnp_r20_r130_sous_ligne.xml": [R130],
    "cnp_r20_lot2_multi_erreurs.xml": [R042, R043, R120, R121, R130],
})

NOT_EVALUABLE = {
    "cnp_r20_r004_commentaire_puis_deux_points.xml": ((R004, "TEXTE_FRAGMENTE"),),
    "cnp_r20_r004_commentaire_au_milieu.xml": ((R004, "TEXTE_FRAGMENTE"),),
    "cnp_r20_r005_commentaire_dans_code.xml": ((R005, "TEXTE_FRAGMENTE"),),
    # R20, lot 2
    "cnp_r20_r043_commentaire_dans_indicateur.xml": ((R043, "TEXTE_FRAGMENTE"),),
    "cnp_r20_r120_division_non_decimale.xml": ((R120, "PRECISION_DE_DIVISION"),),
}


def test_fixture_table_covers_every_fixture_of_the_lot():
    assert sorted(FIXTURE_VIOLATIONS) == R20_FIXTURES and len(R20_FIXTURES) == EXPECTED_R20_FIXTURE_COUNT
    for rule_id in LOT_RULE_IDS:                                   # R20, lot 2 — avant : LOT1_RULE_IDS
        if rule_id == R004:
            assert not any(rule_id in rules for rules in FIXTURE_VIOLATIONS.values())
            continue
        assert any(rule_id in rules for rules in FIXTURE_VIOLATIONS.values()), rule_id
        assert any(rule_id not in rules for rules in FIXTURE_VIOLATIONS.values()), rule_id
    # R20, lot 2 — attendu actualisé (avant : 10) : 10 du lot 1 + 12 du lot 2.
    assert sum(1 for rules in FIXTURE_VIOLATIONS.values() if not rules) == 22       # cas valides, limites, non evaluables


@pytest.mark.parametrize("name", R20_FIXTURES)
def test_fixture_violations_are_exact(tmp_path, name):
    expected = FIXTURE_VIOLATIONS[name]
    result = _run(name, tmp_path)
    report = result.report
    assert report["xsd_status"] == "PASSED" and report["xsd_used"] == "UBL-CreditNote-2.1.xsd"
    assert report["profile_id"] == PROFILE_ID and report["validation_level"] == "SEMANTIC_RULES"
    assert report["processing_status"] == "COMPLETED" and report["ruleset_used"] == COMPOSITION
    assert _rules(report) == expected and report["nb_erreurs"] == len(expected)
    assert all(e["niveau"] == "REGLE METIER" and e["code"] == "REJ_SEMAN" for e in report["erreurs"])
    assert report["compliance_status"] == ("NON_COMPLIANT" if expected else "COMPLIANT")
    assert (report["code_statut"], report["statut"]) == ((251, "REJETEE") if expected else (250, "ACCEPTEE"))
    scope = report["portee_validation"]
    assert scope["referentiel"] == "Peppol BIS Billing 3.0" and scope["couverture"] == "PARTIELLE"
    # R20, lot 2 — attendus actualisés (avant : EN_CN_COUNT + 10, règles du lot 1) : 30 + 17 règles appelées.
    assert scope["regles_appelees"] == EN_CN_COUNT + 17 and scope["violations"] == len(expected)
    assert scope["regles_en_violation"] == len(set(expected))
    assert scope["regles_evaluees"] + scope["regles_non_evaluees"] == EN_CN_COUNT + 17
    lot_not_evaluable = tuple(e for e in result.trace.rule_scope.not_evaluable if e[0] in LOT_RULE_IDS)
    assert lot_not_evaluable == NOT_EVALUABLE.get(name, ())
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_catalogue_rows_of_the_lot_match_the_table():
    with (FIX / "CATALOGUE_FIXTURES_CREDITNOTE_PEPPOL.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["fixture"]: row for row in csv.DictReader(stream)}
    for name, rules in FIXTURE_VIOLATIONS.items():
        row = rows[name]
        assert row["regles_violees"] == "+".join(dict.fromkeys(rules)), name
        assert row["origine"] == "synthetique, derivee de tests/fixtures/creditnote_peppol/cnp_valide_billing_01.xml"
        # R20, lot 2 : les lignes des fixtures du lot 2 nomment les règles du lot 2.
        prefix = ("R007 R004 R003 R010 R020 R051 R053 R054 R055 R005 (lot 1 R20)" if name in LOT1_FIXTURES
                  else "R040 R041 R042 R043 R120 R121 R130 (lot 2 R20)")
        assert row["regles_concernees"].startswith(prefix), name


def test_each_delivered_rule_is_violated_by_a_schema_valid_document(tmp_path):
    proofs = {R007: "cnp_r20_r007_texte_apres_commentaire.xml", R003: "cnp_r20_r003_reference_absente.xml",
              R010: "cnp_r20_r010_acheteur_sans_adresse.xml", R020: "cnp_r20_r020_vendeur_sans_adresse.xml",
              R051: "cnp_r20_r051_devise_total_differente.xml", R053: "cnp_r20_r053_deux_totaux_ventiles.xml",
              R054: "cnp_r20_r054_second_total_sans_devise.xml", R055: "cnp_r20_r055_signes_opposes.xml",
              R005: "cnp_r20_r005_devise_identique.xml",
              # R20, lot 2
              R040: "cnp_r20_r040_document_montant_errone.xml", R041: "cnp_r20_r041_pourcentage_sans_base.xml",
              R042: "cnp_r20_r042_base_sans_pourcentage.xml", R043: "cnp_r20_r043_indicateur_zero.xml",
              R120: "cnp_r20_r120_montant_net_errone.xml", R121: "cnp_r20_r121_quantite_de_base_nulle.xml",
              R130: "cnp_r20_r130_unite_differente.xml"}
    assert sorted(proofs) == sorted(rule for rule in LOT_RULE_IDS if rule != R004)
    for rule_id, name in proofs.items():
        report = _run(name, tmp_path / rule_id).report
        assert report["xsd_status"] == "PASSED" and rule_id in _rules(report), name


# (fixture, règle) -> (emplacement XML, ligne, BT, nom du champ, valeur reçue, valeur attendue) — lignes relevées
# à la main dans les fixtures ; pour un élément absent, celle de l'élément qui le porterait (pour la racine, la fin
# de sa balise ouvrante).
CUSTOMER = "/cn:CreditNote/cac:AccountingCustomerParty/cac:Party/cbc:EndpointID"
SUPPLIER = "/cn:CreditNote/cac:AccountingSupplierParty/cac:Party/cbc:EndpointID"
EXT = "/cn:CreditNote/UBLExtensions/UBLExtension/ExtensionContent"
PAYABLE = "/cn:CreditNote/cac:LegalMonetaryTotal/cbc:PayableAmount"
FIELD_R003 = "Référence de l'acheteur ou du bon de commande"
FIELD_R053 = "Total de TVA détaillé par ventilations"
FIELD_R054 = "Total de TVA dans la devise de comptabilisation"
FIELD_R055 = "Montant total de TVA dans la devise de comptabilisation"
FIELD_R005 = "Devise de comptabilisation de la TVA"
FIELD_R130 = "Unité de mesure de la quantité de base du prix unitaire"
VIOLATION_DETAILS = {
    ("cnp_r20_r007_texte_apres_commentaire.xml", R007): (
        "/cn:CreditNote/cbc:ProfileID", 7, "BT-23", "Identifiant du processus de facturation", P01 + "x", None),
    ("cnp_r20_r003_reference_absente.xml", R003): ("/cn:CreditNote/cbc:BuyerReference", 5, "BT-10", FIELD_R003, None, None),
    ("cnp_r20_r003_document_dans_extension.xml", R003): (
        EXT + "/cn:CreditNote/cbc:BuyerReference", 10, "BT-10", FIELD_R003, None, None),
    ("cnp_r20_r003_document_dans_extension.xml", R053): (
        EXT + "/cn:CreditNote/cac:TaxTotal", 10, "BT-110", FIELD_R053, "0", "1"),
    ("cnp_r20_r003_facture_dans_extension.xml", R003): (
        EXT + "/Invoice/cbc:BuyerReference", 10, "BT-10", FIELD_R003, None, None),
    ("cnp_r20_r003_facture_dans_extension.xml", R053): (EXT + "/Invoice/cac:TaxTotal", 10, "BT-110", FIELD_R053, "0", "1"),
    ("cnp_r20_r010_acheteur_sans_adresse.xml", R010): (CUSTOMER, 47, "BT-49", "Adresse électronique de l'acheteur",
                                                        None, None),
    ("cnp_r20_r010_partie_dans_extension.xml", R010): (
        EXT + "/cac:AccountingCustomerParty/cac:Party/cbc:EndpointID", 11, "BT-49", "Adresse électronique de l'acheteur",
        None, None),
    ("cnp_r20_r020_vendeur_sans_adresse.xml", R020): (SUPPLIER, 21, "BT-34", "Adresse électronique du vendeur", None,
                                                       None),
    ("cnp_r20_r051_devise_total_differente.xml", R051): (PAYABLE, 90, "BT-5", "Montant à payer", "USD", "EUR"),
    ("cnp_r20_r051_devise_imbriquee_differente.xml", R051): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:PriceAmount", 107, "BT-5", "Prix unitaire", "USD", "EUR"),
    ("cnp_r20_r051_base_imposable_devise_differente.xml", R051): (
        "/cn:CreditNote/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount", 75, "BT-5",
        "Base imposable d'une ventilation de TVA", "USD", "EUR"),
    ("cnp_r20_r051_remise_de_prix_devise_differente.xml", R051): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cac:AllowanceCharge/cbc:Amount", 110, "BT-5",
        "Montant de la remise ou de la charge", "USD", "EUR"),
    ("cnp_r20_r051_code_devise_espace.xml", R051): (PAYABLE, 90, "BT-5", "Montant à payer", "EUR ", "EUR"),
    ("cnp_r20_r051_devise_montant_vide.xml", R051): (PAYABLE, 90, "BT-5", "Montant à payer", "", "EUR"),
    ("cnp_r20_r053_aucun_total_ventile.xml", R053): ("/cn:CreditNote/cac:TaxTotal", 5, "BT-110", FIELD_R053, "0", "1"),
    ("cnp_r20_r053_deux_totaux_ventiles.xml", R053): ("/cn:CreditNote/cac:TaxTotal", 72, "BT-110", FIELD_R053, "2", "1"),
    ("cnp_r20_r054_second_total_sans_devise.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 86, "BT-111", FIELD_R054,
                                                           "1", "0"),
    ("cnp_r20_r054_deux_totaux_sans_ventilation.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 87, "BT-111", FIELD_R054,
                                                               "2", "1"),
    ("cnp_r20_r054_deux_totaux_sans_devise.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 86, "BT-111", FIELD_R054,
                                                          "2", "0"),
    ("cnp_r20_r054_devise_sans_second_total.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 5, "BT-111", FIELD_R054,
                                                           "0", "1"),
    ("cnp_r20_r054_devise_sans_second_total.xml", R055): (
        "/cn:CreditNote/cac:TaxTotal/cbc:TaxAmount", 73, "BT-111", FIELD_R055, None, None),
    ("cnp_r20_r055_signes_opposes.xml", R055): (
        "/cn:CreditNote/cac:TaxTotal[2]/cbc:TaxAmount", 88, "BT-111", FIELD_R055, "-38.50 USD", None),
    ("cnp_r20_r055_total_dans_autre_devise.xml", R055): (
        "/cn:CreditNote/cac:TaxTotal/cbc:TaxAmount", 73, "BT-111", FIELD_R055, None, None),
    ("cnp_r20_r005_devise_identique.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 5, "BT-111", FIELD_R054, "0", "1"),
    ("cnp_r20_r005_devise_espaces.xml", R054): ("/cn:CreditNote/cac:TaxTotal", 5, "BT-111", FIELD_R054, "0", "1"),
    ("cnp_r20_r005_devise_identique.xml", R005): ("/cn:CreditNote/cbc:TaxCurrencyCode", 13, "BT-6", FIELD_R005, "EUR",
                                                   None),
    ("cnp_r20_r005_devise_espaces.xml", R005): ("/cn:CreditNote/cbc:TaxCurrencyCode", 13, "BT-6", FIELD_R005, "EUR",
                                                 None),
    ("cnp_r20_r005_devises_vides.xml", R005): ("/cn:CreditNote/cbc:TaxCurrencyCode", 13, "BT-6", FIELD_R005, None,
                                                None),
    # R20, lot 2
    ("cnp_r20_r040_document_montant_errone.xml", R040): (
        "/cn:CreditNote/cac:AllowanceCharge/cbc:Amount", 76, "BT-92", "Montant de la remise", "20.00", "10.00"),
    ("cnp_r20_r040_ligne_hors_marge.xml", R040): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:Amount", 100, "BT-136", "Montant de la remise",
        "20.03", "20.00"),
    ("cnp_r20_r040_signe_inverse.xml", R040): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:Amount", 100, "BT-136", "Montant de la remise",
        "-20.00", "20.00"),
    ("cnp_r20_r041_pourcentage_sans_base.xml", R041): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:BaseAmount", 96, "BT-137",
        "Montant de base de la remise", None, None),
    ("cnp_r20_r041_capte_avant_r043.xml", R041): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:BaseAmount", 96, "BT-137",
        "Montant de base de la remise", None, None),
    ("cnp_r20_r041_document_dans_extension.xml", R003): (
        EXT + "/cn:CreditNote/cbc:BuyerReference", 10, "BT-10", FIELD_R003, None, None),
    ("cnp_r20_r041_document_dans_extension.xml", R053): (
        EXT + "/cn:CreditNote/cac:TaxTotal", 10, "BT-110", FIELD_R053, "0", "1"),
    ("cnp_r20_r041_document_dans_extension.xml", R041): (
        EXT + "/cn:CreditNote/cac:AllowanceCharge/cbc:BaseAmount", 15, "BT-93", "Montant de base de la remise", None,
        None),
    ("cnp_r20_r042_base_sans_pourcentage.xml", R042): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:MultiplierFactorNumeric", 96, "BT-138",
        "Pourcentage de la remise", None, None),
    ("cnp_r20_r042_document_charge.xml", R042): (
        "/cn:CreditNote/cac:AllowanceCharge/cbc:MultiplierFactorNumeric", 72, "BT-101", "Pourcentage de la charge",
        None, None),
    ("cnp_r20_r043_indicateur_zero.xml", R043): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:ChargeIndicator", 96, "BG-27",
        "Indicateur de remise ou de charge", "0", None),
    ("cnp_r20_r043_indicateur_un_et_montant_net.xml", R043): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge/cbc:ChargeIndicator", 96, "BG-28",
        "Indicateur de remise ou de charge", "1", None),
    ("cnp_r20_r043_indicateur_un_et_montant_net.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 95, "BT-131", "Montant net de ligne", "200.00",
        "220.00"),
    ("cnp_r20_r120_montant_net_errone.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 95, "BT-131", "Montant net de ligne", "210.00",
        "200.00"),
    ("cnp_r20_r120_ecart_hors_marge.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 95, "BT-131", "Montant net de ligne", "200.03",
        "200.00"),
    ("cnp_r20_r120_quantite_absente.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 94, "BT-131", "Montant net de ligne", "200.00",
        "100.00"),
    ("cnp_r20_r120_prix_absent.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 95, "BT-131", "Montant net de ligne", "200.00",
        "0.00"),
    ("cnp_r20_r120_montant_net_absent.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 92, "BT-131", "Montant net de ligne", None,
        "200.00"),
    ("cnp_r20_r120_signe_inverse.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", 95, "BT-131", "Montant net de ligne", "-200.00",
        "200.00"),
    ("cnp_r20_r120_deuxieme_ligne.xml", R120): (
        "/cn:CreditNote/cac:CreditNoteLine[2]/cbc:LineExtensionAmount", 113, "BT-131", "Montant net de ligne", "60.00",
        "50.00"),
    ("cnp_r20_r120_ligne_de_facture_dans_extension.xml", R003): (
        EXT + "/Invoice/cbc:BuyerReference", 10, "BT-10", FIELD_R003, None, None),
    ("cnp_r20_r120_ligne_de_facture_dans_extension.xml", R053): (
        EXT + "/Invoice/cac:TaxTotal", 10, "BT-110", FIELD_R053, "0", "1"),
    ("cnp_r20_r120_ligne_de_facture_dans_extension.xml", R120): (
        EXT + "/Invoice/cac:InvoiceLine/cbc:LineExtensionAmount", 21, "BT-131", "Montant net de ligne", "20.00",
        "10.00"),
    ("cnp_r20_r121_quantite_de_base_nulle.xml", R121): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity", 108, "BT-149",
        "Quantité de base du prix unitaire", "0", None),
    ("cnp_r20_r121_quantite_de_base_negative.xml", R121): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity", 108, "BT-149",
        "Quantité de base du prix unitaire", "-1", None),
    ("cnp_r20_r130_unite_differente.xml", R130): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity/@unitCode", 108, "BT-150", FIELD_R130, "HUR",
        "C62"),
    ("cnp_r20_r130_unite_espaces.xml", R130): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity/@unitCode", 108, "BT-150", FIELD_R130, "C62 ",
        "C62"),
    ("cnp_r20_r130_quantite_sans_unite.xml", R130): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity/@unitCode", 108, "BT-150", FIELD_R130, "C62",
        None),
    ("cnp_r20_r130_sous_ligne.xml", R130): (
        "/cn:CreditNote/cac:CreditNoteLine/cac:SubCreditNoteLine/cac:Price/cbc:BaseQuantity/@unitCode", 117, "BT-150",
        FIELD_R130, "KGM", "C62"),
}


@pytest.mark.parametrize("name, rule_id", sorted(VIOLATION_DETAILS))
def test_violation_technical_fields_are_exact(tmp_path, name, rule_id):
    path, line, bt, field_name, received, expected = VIOLATION_DETAILS[(name, rule_id)]
    report = _run(name, tmp_path).report
    entry = [e for e in report["erreurs"] if e["regle"] == rule_id][0]
    assert entry["balise_xml"] == path and entry["ligne"] == line
    assert entry["champ_bt"] == bt and entry["nom_champ"] == field_name
    assert entry.get("valeur_recue") == received and entry.get("valeur_attendue") == expected
    source = (FIX / name).read_bytes().replace(b"\r\n", b"\n").decode("utf-8").split("\n")[line - 1]
    anchor = path.rsplit("/", 1)[1].split("[")[0]
    if "<" + anchor not in source:
        parent = path.rsplit("/", 2)[-2].split("[")[0].replace("cn:", "")
        assert "<" + parent in source or source.endswith(('CommonBasicComponents-2">', 'CommonExtensionComponents-2">')), (
            source, path)


def test_every_violating_fixture_of_a_peppol_rule_has_its_technical_fields_frozen():
    for name, rules in FIXTURE_VIOLATIONS.items():
        if name in ("cnp_r20_r051_devise_document_absente.xml", "cnp_r20_multi_erreurs.xml",
                    "cnp_r20_lot2_multi_erreurs.xml"):
            continue                                                            # mêmes règles, figées une à une
        for rule_id in set(rules) & set(LOT_RULE_IDS):                  # R20, lot 2 — avant : LOT1_RULE_IDS
            if name == "cnp_r20_r005_devises_vides.xml" and rule_id != R005:
                continue
            assert (name, rule_id) in VIOLATION_DETAILS, (name, rule_id)


def test_nine_amounts_are_reported_one_by_one_in_document_order(tmp_path):
    report = _run("cnp_r20_r051_devise_document_absente.xml", tmp_path).report
    entries = [e for e in report["erreurs"] if e["regle"] == R051]
    assert [(e["nom_champ"], e["ligne"]) for e in entries] == [
        ("Montant total de TVA", 72), ("Base imposable d'une ventilation de TVA", 74),
        ("Montant de TVA d'une ventilation", 75), ("Total des lignes", 86), ("Montant total hors TVA", 87),
        ("Montant total TTC", 88), ("Montant à payer", 89), ("Montant net", 94), ("Prix unitaire", 106)]
    assert all(e["valeur_recue"] == "EUR" and e.get("valeur_attendue") is None for e in entries)


# ============================================================
# Avoir de référence, fixtures reconnues de R19, exemple d'origine OpenPeppol
# ============================================================

def test_reference_credit_note_runs_both_rulesets_without_any_violation(tmp_path):
    result = _run(REFERENCE, tmp_path)
    trace, report = result.trace, result.report
    assert trace.executed_steps == ["check_file", "detect_document", "load_resource_inventory", "resolve_schema",
                                    "validate_xsd", "resolve_parser", "parse", "resolve_rulesets", "dispatch_rules",
                                    "generate_report"]
    assert trace.stop_reason is None and report["erreurs"] == [] and report["code_statut"] == 250
    assert report["validation_level"] == "SEMANTIC_RULES" and report["compliance_status"] == "COMPLIANT"
    assert report["sources_validation"] == {
        "xsd": "UBL-CreditNote-2.1.xsd",
        "regles_metier": "Rulesets exécutés : EN16931_CORE_CREDITNOTE, PEPPOL_BIS_CREDITNOTE"}
    scope = report["portee_validation"]
    assert (scope["couverture"], scope["referentiel"]) == ("PARTIELLE", "Peppol BIS Billing 3.0")
    assert scope["regles_appelees"] == 47 and scope["violations"] == 0       # R20, lot 2 — attendu actualisé (avant : 40)
    assert scope["mention"].endswith("La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
    assert "extension_non_evaluee" not in scope
    text = json.dumps(_written(report), ensure_ascii=False)
    for rule_id in INTERCEPTED_UPSTREAM + WITHHELD:
        assert rule_id not in text


@pytest.mark.parametrize("name", ["cnp_valide_billing_01.xml", "cnp_donnees_multi_taux_remises_devises.xml",
                                  "cnp_marqueur_suffixe_extension.xml", "cnp_marqueur_espaces_xml.xml",
                                  "cnp_version_ubl_2_1.xml"])
def test_recognised_valid_fixtures_of_r19_have_no_violation(tmp_path, name):
    report = _run(name, tmp_path).report
    assert report["ruleset_used"] == COMPOSITION and report["erreurs"] == []
    assert report["compliance_status"] == "COMPLIANT"


def test_official_origin_example_passes_the_40_rules_without_any_violation(monkeypatch, tmp_path):
    """Exemple d'origine OpenPeppol (octets protégés ; provenance de release non établie, il n'est pas présenté
    comme l'exemple de la release 3.0.21) : reconnu, aucune violation des 40 règles appelées."""
    spies = RuleSpies(monkeypatch)
    report = _run(REAL, tmp_path).report
    assert report["profile_id"] == PROFILE_ID and report["facture_id"] == "Snippet1"
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT"
    # R20, lot 2 — attendu actualisé (avant : 40 règles ; nom du test conservé) : 30 + 17 règles appelées.
    assert len(spies.calls) == 47 and len(set(spies.calls)) == 47


def test_evaluation_scope_of_the_reference_credit_note():
    model = _reference()
    scopes = {rule: peppol_cn.evaluation_scope("PEPPOL-CN." + rule, model) for rule in LOT_RULE_IDS}
    # R20, lot 2 — attendu actualisé (avant : dix règles) : l'avoir de référence ne porte ni remise ni charge (R040 à
    # R043 non applicables) ni quantité de base (R130 non applicable) ; sa ligne est évaluée par R120 et R121.
    assert scopes == {R007: EVALUATED, R004: EVALUATED, R003: EVALUATED, R010: EVALUATED, R020: EVALUATED,
                      R051: EVALUATED, R053: EVALUATED, R054: EVALUATED, R055: EVALUATED, R005: NOT_APPLICABLE,
                      R040: NOT_APPLICABLE, R041: NOT_APPLICABLE, R042: NOT_APPLICABLE, R043: NOT_APPLICABLE,
                      R120: EVALUATED, R121: EVALUATED, R130: NOT_APPLICABLE}


@pytest.mark.parametrize("rule_id, attribute, code", [
    (R003, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R010, "customer_parties", "CUSTOMER_PARTIES_UNDETERMINED"),
    (R020, "supplier_parties", "SUPPLIER_PARTIES_UNDETERMINED"),
    (R051, "amount_occurrences", "AMOUNT_OCCURRENCES_UNDETERMINED"),
    (R005, "tax_currency_code_occurrences", "TAX_CURRENCY_CODES_UNDETERMINED"),
    # R20, lot 2
    (R041, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R040, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R120, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (R121, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (R130, "price_base_quantities", "PRICE_BASE_QUANTITIES_UNDETERMINED"),
])
def test_absent_context_is_not_applicable_and_an_unfilled_model_is_a_technical_failure(rule_id, attribute, code):
    model = _reference()
    setattr(model, attribute, [])
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + rule_id, model) == NOT_APPLICABLE
    assert CHECKS[rule_id](model) == []
    setattr(model, attribute, None)
    with pytest.raises(ValueError) as error:
        CHECKS[rule_id](model)
    assert str(error.value) == code
    # Un modèle d'avoir construit sans parser : données « non déterminées », jamais « aucune ».
    assert getattr(CreditNote(), attribute) is None


def test_unfilled_model_is_reported_as_a_technical_failure_never_as_a_violation(monkeypatch, tmp_path):
    real = validator.PARSER_BINDINGS["ubl_creditnote"]

    def unfilled(path):
        model = real(path)
        model.amount_occurrences = None
        return model

    monkeypatch.setitem(validator.PARSER_BINDINGS, "ubl_creditnote", unfilled)
    report = _run(REFERENCE, tmp_path).report
    assert report["processing_status"] == "TECHNICAL_FAILURE" and report["compliance_status"] == "NOT_EVALUATED"
    assert [e["code"] for e in report["erreurs"]] == ["TECHNICAL_FAILURE"]


def test_a_not_evaluated_rule_is_never_counted_as_satisfied(tmp_path):
    report = _run("cnp_r20_r005_commentaire_dans_code.xml", tmp_path).report
    scope = report["portee_validation"]
    assert {"regle": R005, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE",
            "explication": report_generator._SCOPE_MOTIF_LABELS["TEXTE_FRAGMENTE"]} in scope["detail_non_evaluees"]
    assert scope["regles_evaluees"] + scope["regles_non_evaluees"] == scope["regles_appelees"]
    assert R005 not in [e["regle"] for e in report["erreurs"]]
    assert scope["mention"].startswith("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge")


# ============================================================
# Sémantique de chaque assertion (modèle lu puis modifié)
# ============================================================

@pytest.mark.parametrize("buyer, order, violated", [
    ([], [], True), (["REF"], [], False), ([], ["BC"], False), ([""], [], False), ([], [""], False),
])
def test_r003_is_an_existence_test(buyer, order, violated):
    model = _with_contexts(_root_context(buyer_references=buyer, order_reference_ids=order))
    assert bool(CHECKS[R003](model)) is violated


def test_r003_reads_each_document_element_and_names_a_nested_one_by_its_place():
    nested = _root_context(is_root=False, buyer_references=[], location=XmlLocation(path="/cn:CreditNote/x", line=9))
    (error,) = CHECKS[R003](_with_contexts(_root_context(), nested))
    assert error.message.startswith("Un document placé à l'intérieur de l'avoir n'indique ni")
    assert error.xml_tag == "/cn:CreditNote/x/cbc:BuyerReference" and error.line == 9


@pytest.mark.parametrize("rule_id, attribute", [(R010, "customer_parties"), (R020, "supplier_parties")])
def test_endpoint_rules_are_existence_tests_on_each_party(rule_id, attribute):
    model = _reference()
    parties = [UblPartyOccurrence(endpoint_ids=["X"], location=XmlLocation(path="/a", line=1)),
               UblPartyOccurrence(endpoint_ids=[""], location=XmlLocation(path="/b", line=2)),
               UblPartyOccurrence(endpoint_ids=[], location=XmlLocation(path="/c", line=3))]
    setattr(model, attribute, parties)
    (error,) = CHECKS[rule_id](model)
    assert error.xml_tag == "/c/cbc:EndpointID" and error.line == 3


def test_parties_and_tax_currency_codes_are_read_wherever_they_are():
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r010_partie_dans_extension.xml"))
    assert [p.location.path for p in model.customer_parties] == [
        EXT + "/cac:AccountingCustomerParty/cac:Party", "/cn:CreditNote/cac:AccountingCustomerParty/cac:Party"]
    assert [p.endpoint_ids for p in model.customer_parties] == [[], ["98765432400019"]]
    assert [p.endpoint_ids for p in model.supplier_parties] == [["12345678200077"]]
    codes = parse_ubl_creditnote(str(FIX / "cnp_r20_r005_commentaire_dans_code.xml")).tax_currency_code_occurrences
    (code,) = codes
    assert code.text_nodes == ["US", "D"] and code.sibling_document_currency_text_nodes == ["EUR"]
    assert code.sibling_document_currency_count == 1 and code.location.document_level


R051_ELEMENTS = ("cbc:Amount", "cbc:BaseAmount", "cbc:PriceAmount", "cbc:TaxableAmount", "cbc:LineExtensionAmount",
                 "cbc:TaxExclusiveAmount", "cbc:TaxInclusiveAmount", "cbc:AllowanceTotalAmount",
                 "cbc:ChargeTotalAmount", "cbc:PrepaidAmount", "cbc:PayableRoundingAmount", "cbc:PayableAmount")


def _amount(element, parent=None, currency="USD", has_subtotal=None, line_position=None):
    return UblAmountOccurrence(element=element, parent=parent, parent_has_tax_subtotal=has_subtotal, raw_text="1.00",
                               currency_id=currency,
                               location=XmlLocation(path="/cn:CreditNote/x/" + element, line=4,
                                                    credit_note_line=line_position))


def test_r051_context_is_the_fourteen_alternatives_of_the_official_rule():
    model = _reference()
    amounts = [_amount(element) for element in R051_ELEMENTS] + [
        _amount("cbc:TaxAmount", "cac:TaxSubtotal"), _amount("cbc:TaxAmount", "cac:TaxTotal", has_subtotal=True),
        _amount("cbc:TaxAmount", "cac:TaxTotal", has_subtotal=False)]           # BT-111 : non visé
    model.amount_occurrences = amounts
    assert len(CHECKS[R051](model)) == len(R051_ELEMENTS) + 2


@pytest.mark.parametrize("currency, document, violated", [
    ("EUR", ["EUR"], False), ("EUR ", ["EUR"], True), ("eur", ["EUR"], True), (None, ["EUR"], True),
    ("", ["EUR"], True), ("EUR", [], True), ("EUR", [" EUR"], True), ("USD", ["EUR", "USD"], False),
])
def test_r051_compares_the_attribute_to_the_document_currency_character_by_character(currency, document, violated):
    model = _with_contexts(_root_context(document_currency_codes=document))
    model.amount_occurrences = [_amount("cbc:PayableAmount", "cac:LegalMonetaryTotal", currency)]
    assert bool(CHECKS[R051](model)) is violated


def test_r051_uses_the_document_currency_of_the_root_only_and_names_the_credit_note_line():
    nested = _root_context(is_root=False, document_currency_codes=["USD"])
    model = _with_contexts(_root_context(document_currency_codes=["EUR"]), nested)
    model.amount_occurrences = [_amount("cbc:PriceAmount", "cac:Price", "USD", line_position=2)]
    (error,) = CHECKS[R051](model)
    assert error.message.startswith("Le prix unitaire de la ligne d'avoir n° 2 (1.00) est exprimé en USD")
    assert "facture" not in error.message and "facture" not in error.recommendation


def test_amount_occurrences_are_read_wherever_they_are_in_document_order():
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r051_remise_de_prix_devise_differente.xml"))
    assert [(a.element, a.parent, a.currency_id, a.location.credit_note_line) for a in model.amount_occurrences] == [
        ("cbc:TaxAmount", "cac:TaxTotal", "EUR", None), ("cbc:TaxableAmount", "cac:TaxSubtotal", "EUR", None),
        ("cbc:TaxAmount", "cac:TaxSubtotal", "EUR", None), ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal", "EUR", None),
        ("cbc:TaxExclusiveAmount", "cac:LegalMonetaryTotal", "EUR", None),
        ("cbc:TaxInclusiveAmount", "cac:LegalMonetaryTotal", "EUR", None),
        ("cbc:PayableAmount", "cac:LegalMonetaryTotal", "EUR", None),
        ("cbc:LineExtensionAmount", "cac:CreditNoteLine", "EUR", 1), ("cbc:PriceAmount", "cac:Price", "EUR", 1),
        ("cbc:Amount", "cac:AllowanceCharge", "USD", 1)]
    assert model.amount_occurrences[0].parent_has_tax_subtotal is True


def _total(*amounts, subtotals=False):
    return UblTaxTotalOccurrence(has_subtotals=subtotals, tax_amounts=list(amounts),
                                 location=XmlLocation(path="/cn:CreditNote/cac:TaxTotal", line=8))


def _tax(text, currency):
    return UblAmountOccurrence(element="cbc:TaxAmount", parent="cac:TaxTotal", raw_text=text, currency_id=currency,
                               location=XmlLocation(path="/cn:CreditNote/cac:TaxTotal/cbc:TaxAmount", line=9))


@pytest.mark.parametrize("with_subtotals, without, tax, r053, r054", [
    (1, 0, [], False, False), (0, 0, [], True, False), (2, 0, [], True, False),
    (1, 1, ["USD"], False, False), (1, 0, ["USD"], False, True), (1, 2, ["USD"], False, True),
    (1, 1, [], False, True), (1, 1, [""], False, False),
])
def test_r053_and_r054_count_the_tax_totals(with_subtotals, without, tax, r053, r054):
    totals = [_total(subtotals=True) for _ in range(with_subtotals)] + [_total() for _ in range(without)]
    model = _with_contexts(_root_context(tax_currency_codes=tax, tax_totals=totals))
    assert bool(CHECKS[R053](model)) is r053 and bool(CHECKS[R054](model)) is r054


@pytest.mark.parametrize("document_amounts, tax_amounts, violated", [
    (["40.00"], ["38.50"], False), (["-40.00"], ["-38.50"], False), (["0"], ["-1"], False), (["40"], ["0"], False),
    (["40.00"], ["-38.50"], True), (["-40.00"], ["38.50"], True), ([], ["38.50"], True), (["40.00"], [], True),
    (["40.00", "-1"], ["-38.50"], False),                                    # comparaison générale : un élément suffit
])
def test_r055_general_comparisons_keep_the_signs_as_written(document_amounts, tax_amounts, violated):
    totals = [_total(*[_tax(v, "EUR") for v in document_amounts], subtotals=True),
              _total(*[_tax(v, "USD") for v in tax_amounts])]
    model = _with_contexts(_root_context(tax_currency_codes=["USD"], tax_totals=totals))
    assert bool(CHECKS[R055](model)) is violated


def test_r055_is_satisfied_without_a_tax_currency_and_not_evaluable_states():
    totals = [_total(_tax("40", "EUR"), subtotals=True), _total(_tax("-5", "USD"))]
    assert CHECKS[R055](_with_contexts(_root_context(tax_totals=totals))) == []
    multiple = _with_contexts(_root_context(tax_currency_codes=["USD", "GBP"], tax_totals=totals))
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R055, multiple) == MULTIPLE_VALUES and CHECKS[R055](multiple) == []
    unreadable = _with_contexts(_root_context(tax_currency_codes=["USD"], tax_totals=[
        _total(_tax("40", "EUR"), subtotals=True), _total(_tax("abc", "USD"))]))
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R055, unreadable) == UNREADABLE
    assert CHECKS[R055](unreadable) == []


@pytest.mark.parametrize("tax_nodes, document_nodes, count, violated, scope", [
    (["USD"], ["EUR"], 1, False, EVALUATED), (["EUR"], ["EUR"], 1, True, EVALUATED),
    ([" EUR\n"], ["EUR"], 1, True, EVALUATED), ([], [], 0, True, EVALUATED), (["eur"], ["EUR"], 1, False, EVALUATED),
    (["US", "D"], ["EUR"], 1, False, FRAGMENTED), (["USD"], ["E", "UR"], 1, False, FRAGMENTED),
    (["USD"], ["EUR", "GBP"], 2, False, MULTIPLE_VALUES),
])
def test_r005_compares_the_normalised_texts(tax_nodes, document_nodes, count, violated, scope):
    model = _reference()
    model.tax_currency_code_occurrences = [UblTaxCurrencyCodeOccurrence(
        text_nodes=tax_nodes, sibling_document_currency_text_nodes=document_nodes,
        sibling_document_currency_count=count, location=XmlLocation(path="/cn:CreditNote/cbc:TaxCurrencyCode", line=13,
                                                                      document_level=True))]
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R005, model) == scope
    assert bool(CHECKS[R005](model)) is violated


# ============================================================
# Extension additive du parser et du modèle de l'avoir
# ============================================================

NEW_FIELDS = {"document_contexts", "supplier_parties", "customer_parties", "tax_currency_code_occurrences",
              "amount_occurrences",
              # R20, lot 2 — attendu actualisé (avant : les cinq champs du lot 1) : trois champs ajoutés.
              "allowance_charge_contexts", "line_contexts", "price_base_quantities"}


def test_model_extension_is_additive_and_leaves_the_en16931_rules_untouched():
    """Cinq champs ajoutés au modèle de l'avoir (valeur « non déterminée » par défaut) ; aucune règle EN 16931 de
    l'avoir ne les lit : ses résultats sont identiques avec ou sans eux, sur toutes les fixtures d'avoir lisibles."""
    fields = {field.name: field for field in dataclasses.fields(CreditNote)}
    assert NEW_FIELDS <= set(fields) and all(fields[name].default is None for name in NEW_FIELDS)
    source = Path(cn_rules.__file__).read_text(encoding="utf-8")
    assert not any(name in source for name in NEW_FIELDS)
    checked = 0
    for path in sorted(CN_FIX.glob("cn_*.xml")) + sorted(FIX.glob("cnp_*.xml")):
        try:
            model = parse_ubl_creditnote(str(path))
        except Exception:
            continue
        stripped = copy.deepcopy(model)
        for name in NEW_FIELDS:
            setattr(stripped, name, None)
        for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS:
            assert function(model) == function(stripped), (path.name, _r)
        checked += 1
    assert checked > 100


def test_rules_do_not_mutate_the_model():
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r005_devises_vides.xml"))
    before = dataclasses.asdict(model)
    for function in CHECKS.values():
        function(model)
    assert dataclasses.asdict(model) == before


# ============================================================
# Rapport : portée partielle, extension déclarée, trace
# ============================================================

def test_scope_tables_name_the_peppol_referential_and_the_official_prefix():
    assert report_generator.PARTIAL_SCOPE_PROFILES[PROFILE_ID] == "Peppol BIS Billing 3.0"
    assert report_generator.SPECIFICATION_PREFIXES[PROFILE_ID] == registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX == P


def test_declared_extension_is_carried_by_the_scope_block(tmp_path):
    report = _run("cnp_marqueur_suffixe_extension.xml", tmp_path).report
    scope = report["portee_validation"]
    assert scope["extension_non_evaluee"] == {"identifiant_declare": P + "#conformant#urn:exemple:extension:1.0",
                                              "suffixe": "#conformant#urn:exemple:extension:1.0"}
    assert scope["mention"].endswith(
        "Le document déclare une extension de la spécification Peppol (« #conformant#urn:exemple:extension:1.0 ») : "
        "ses règles ne sont pas contrôlées.")
    plain = _run("cnp_marqueur_espaces_xml.xml", tmp_path / "espaces").report
    assert "extension_non_evaluee" not in plain["portee_validation"]


@pytest.mark.parametrize("name", ["cnp_r20_multi_erreurs.xml", "cnp_r20_r004_commentaire_au_milieu.xml",
                                  "cnp_r20_r010_acheteur_sans_partie.xml"])
def test_peppol_creditnote_report_written_matches_trace(tmp_path, name):
    result = _run(name, tmp_path)
    report, trace = result.report, result.trace
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}
    scope, summary = report["portee_validation"], trace.rule_scope
    assert scope["regles_appelees"] == len(summary.called) == 47       # R20, lot 2 — attendu actualisé (avant : 40)
    assert scope["regles_evaluees"] == len(summary.evaluated)
    assert scope["regles_non_evaluees"] == len(summary.not_applicable) + len(summary.not_evaluable)
    assert scope["violations"] == summary.violation_count == len(report["erreurs"])
    assert sorted((d["regle"], d["motif"]) for d in scope["detail_non_evaluees"]) == sorted(
        summary.not_applicable + summary.not_evaluable)
    assert report["ruleset_used"] == list(trace.ruleset_used) == COMPOSITION


def test_no_schematron_runtime():
    for module in (peppol_cn, dispatcher):
        source = Path(module.__file__).read_text(encoding="utf-8")
        for forbidden in ("import saxon", "lxml.isoschematron", "etree.XSLT", "Schematron(", "subprocess"):
            assert forbidden not in source


@pytest.mark.parametrize("name", R20_FIXTURES)
def test_fixture_is_synthetic_and_well_formed_text(name):
    data = (FIX / name).read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    lines = data.replace(b"\r\n", b"\n").decode("utf-8").split("\n")
    assert lines[0] == '<?xml version="1.0" encoding="UTF-8"?>'
    assert lines[1].startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R20 - ")
    assert lines[1].endswith(" -->") and "--" not in lines[1][4:-3]
    assert lines[-1] == "" and not any(line != line.rstrip(" \t") for line in lines)
    assert "\r" not in "\n".join(lines)


@pytest.mark.parametrize("name", ["cnp_r20_r003_document_dans_extension.xml", "cnp_r20_r003_facture_dans_extension.xml"])
def test_r004_and_r001_are_controlled_for_the_root_only_declared_limit(tmp_path, name):
    """Limite déclarée, même choix que pour la facture Peppol (R16-b) : R004 et R001 ne sont contrôlées que pour la
    racine, document reconnu. Un élément CreditNote ou Invoice placé dans une extension est aussi un contexte de
    l'assertion officielle ; il ne porte ni identifiant de spécification ni identifiant de processus, et ce défaut
    n'est signalé par aucune des deux règles (contre-épreuve XPath : assertion R004 fausse pour ce contexte)."""
    model = parse_ubl_creditnote(str(FIX / name))
    (nested,) = [context for context in model.document_contexts if not context.is_root]
    assert nested.customization_id_text_nodes == [] and nested.profile_ids == []
    assert peppol_cn.evaluation_scope("PEPPOL-CN." + R004, model) == EVALUATED and CHECKS[R004](model) == []
    report = _run(name, tmp_path).report
    assert R004 not in _rules(report) and "PEPPOL-EN16931-R001" not in _rules(report)


# ============================================================
# R20, lot 2 — remises, charges et lignes (R040, R041, R042, R043, R120, R121, R130)
# ============================================================
# Attendus écrits à la main d'après le texte des assertions (PEPPOL-EN16931-UBL.sch 3.0.21, pattern des lignes 262
# à 437) : modèle de l'avoir lu par le parser puis modifié, aucune exécution du fichier source.

AC_PATH = "/cn:CreditNote/cac:AllowanceCharge"
LINE_PATH = "/cn:CreditNote/cac:CreditNoteLine"


def _money_occurrence(element, raw, path, line=30, currency="EUR"):
    return UblAmountOccurrence(element=element, parent=path.rsplit("/", 1)[-1], raw_text=raw, currency_id=currency,
                               location=XmlLocation(path=path + "/" + element, line=line))


def _ac(indicator="false", amount="20.00", factor=None, base=None, line_level=False, nodes=None):
    """Remise ou charge telle que la lit le parser : valeur entière et nœuds texte de l'indicateur, pourcentage,
    montant, montant de base, situation (niveau document de l'avoir, ou ligne d'avoir n° 1)."""
    path = (LINE_PATH + "/cac:AllowanceCharge") if line_level else AC_PATH
    return UblAllowanceChargeValues(
        charge_indicators=[] if indicator is None else [indicator],
        charge_indicator_text_nodes=[] if indicator is None else [nodes if nodes is not None else (
            [indicator] if indicator else [])],
        multiplier_factors=[] if factor is None else [factor],
        amounts=[] if amount is None else [_money_occurrence("cbc:Amount", amount, path)],
        base_amounts=[] if base is None else [_money_occurrence("cbc:BaseAmount", base, path, line=31)],
        document_is_root=True,
        line_location=XmlLocation(path=LINE_PATH, line=92, document_level=True) if line_level else None,
        line_element="cac:CreditNoteLine" if line_level else None,
        location=XmlLocation(path=path, line=29, document_level=not line_level, credit_note_line=1 if line_level else None),
    )


def _with_items(*items):
    model = _reference()
    model.allowance_charge_contexts = list(items)
    return model


def _scope(rule_id, model):
    return peppol_cn.evaluation_scope("PEPPOL-CN." + rule_id, model)


def test_lot2_rules_follow_the_first_rule_of_the_pattern():
    """Règles des lignes 286, 289 et 292 : un nœud n'est traité que par la première dont le contexte lui
    correspond. Pourcentage sans base → R041 seule ; base sans pourcentage → R042 seule ; les deux, ou aucun des
    deux → R040 et R043 (règle 292). Un indicateur « 0 » porté par un élément capté n'est pas signalé par R043."""
    percent_only = _ac("0", "20.00", factor="10")
    base_only = _ac("1", "20.00", base="200.00")
    both = _ac("true", "20.00", factor="10", base="200.00")
    neither = _ac("false", "5.00")
    model = _with_items(percent_only, base_only, both, neither)
    assert [e.rule_id for e in CHECKS[R041](model)] == [R041]
    assert [e.rule_id for e in CHECKS[R042](model)] == [R042]
    assert CHECKS[R040](model) == [] and CHECKS[R043](model) == []                # « 0 » et « 1 » captés en amont
    assert _scope(R041, _with_items(both, neither)) == NOT_APPLICABLE
    assert _scope(R042, _with_items(both, percent_only)) == NOT_APPLICABLE
    assert _scope(R040, _with_items(percent_only, base_only)) == NOT_APPLICABLE
    assert _scope(R043, _with_items(percent_only, base_only)) == NOT_APPLICABLE
    assert _scope(R040, _with_items(neither)) == EVALUATED and CHECKS[R040](_with_items(neither)) == []
    (error,) = CHECKS[R043](_with_items(_ac("0", "20.00", factor="10", base="200.00")))
    assert error.message.startswith("L'indicateur qui distingue une remise d'une charge est écrit « 0 » pour la remise")


@pytest.mark.parametrize("amount, base, factor, violated", [
    ("20.00", "200.00", "10", False), ("20.02", "200.00", "10", False), ("19.98", "200.00", "10", False),
    ("20.03", "200.00", "10", True), ("19.97", "200.00", "10", True),
    ("-20.00", "200.00", "10", True),                                       # aucun signe n'est inversé
    ("-20.00", "-200.00", "10", False), ("0.00", "0", "10", False),
    (None, "200.00", "10", True),                                            # montant absent : compté pour 0
    ("0.333", "3.33", "10", False),                                         # aucun arrondi : |0.333 − 0.333| = 0
    (" 20.00\n", "200", "10.0", False),
])
def test_r040_compares_the_amount_to_the_computed_value_within_the_slack(amount, base, factor, violated):
    model = _with_items(_ac("false", amount, factor=factor, base=base))
    assert _scope(R040, model) == EVALUATED
    assert bool(CHECKS[R040](model)) is violated


def test_r040_cannot_be_evaluated_on_values_the_assertion_refuses():
    model = _with_items(_ac("false", "1E1", factor="10", base="100"))
    assert _scope(R040, model) == UNREADABLE and CHECKS[R040](model) == []
    twice = _ac("false", "10.00", factor="10", base="100")
    twice.amounts = twice.amounts * 2
    assert _scope(R040, _with_items(twice)) == MULTIPLE_VALUES and CHECKS[R040](_with_items(twice)) == []


@pytest.mark.parametrize("indicator, nodes, violated, scope", [
    ("true", None, False, EVALUATED), ("false", None, False, EVALUATED), (" true\n", None, False, EVALUATED),
    ("1", None, True, EVALUATED), ("0", None, True, EVALUATED), ("", None, True, EVALUATED),
    ("TRUE", None, True, EVALUATED),
    ("false", ["fa", "lse"], False, FRAGMENTED),
    (None, None, True, EVALUATED),                                          # indicateur absent : '' (violation)
])
def test_r043_compares_the_written_indicator_as_a_string(indicator, nodes, violated, scope):
    model = _with_items(_ac(indicator, "5.00", nodes=nodes))
    assert _scope(R043, model) == scope
    assert bool(CHECKS[R043](model)) is violated


def test_r043_with_two_indicators_is_not_evaluable():
    item = _ac("true", "5.00")
    item.charge_indicators, item.charge_indicator_text_nodes = ["true", "false"], [["true"], ["false"]]
    assert _scope(R043, _with_items(item)) == MULTIPLE_VALUES and CHECKS[R043](_with_items(item)) == []


def _quantity(raw, unit="C62", line=94):
    return UblQuantityOccurrence(raw_text=raw, unit_code=unit, location=XmlLocation(path=LINE_PATH + "/q", line=line))


def _cn_line(net="200.00", qty="2", price="100.00", base=None, items=(), element="cac:CreditNoteLine",
             path=LINE_PATH):
    return CreditNoteLineContext(
        element=element, line_ids=["1"],
        line_extension_amounts=[] if net is None else [_money_occurrence("cbc:LineExtensionAmount", net, path, 95)],
        credited_quantities=[] if qty is None else [_quantity(qty)],
        price_amounts=[] if price is None else [_money_occurrence("cbc:PriceAmount", price, path + "/cac:Price", 107)],
        base_quantities=[] if base is None else [_quantity(base, line=108)],
        allowance_charges=[_ac(indicator, amount, line_level=True) for indicator, amount in items],
        location=XmlLocation(path=path, line=92, document_level=path == LINE_PATH),
    )


def _with_lines(*lines):
    model = _reference()
    model.line_contexts = list(lines)
    return model


PRECISION = (peppol_cn.SCOPE_NOT_EVALUABLE, "PRECISION_DE_DIVISION")


@pytest.mark.parametrize("net, qty, price, base, items, violated, scope", [
    ("200.00", "2", "100.00", None, (), False, EVALUATED),
    ("200.02", "2", "100.00", None, (), False, EVALUATED), ("199.98", "2", "100.00", None, (), False, EVALUATED),
    ("200.03", "2", "100.00", None, (), True, EVALUATED), ("199.97", "2", "100.00", None, (), True, EVALUATED),
    ("100.00", None, "100.00", None, (), False, EVALUATED),                 # quantité absente : 1
    ("200.00", None, "100.00", None, (), True, EVALUATED),
    (None, "2", "0.00", None, (), False, EVALUATED),                        # montant net absent : 0
    (None, "2", "100.00", None, (), True, EVALUATED),
    ("0.00", "2", None, None, (), False, EVALUATED),                        # prix absent : 0
    ("200.00", "2", "100.00", "0", (), False, EVALUATED),                   # quantité de base nulle : 1
    ("100.00", "2", "100.00", "2", (), False, EVALUATED),
    ("-200.00", "-2", "100.00", None, (), False, EVALUATED),                # signes tels qu'écrits
    ("200.00", "-2", "100.00", None, (), True, EVALUATED),
    ("-200.00", "2", "100.00", None, (), True, EVALUATED),
    ("199.73", "2", "100.00", None, (("false", "0.125"), ("false", "0.120")), False, EVALUATED),   # 0.245 → 0.25
    ("199.72", "2", "100.00", None, (("false", "0.125"), ("false", "0.120")), True, EVALUATED),
    ("199.78", "2", "100.00", None, (("true", "-0.245"),), False, EVALUATED),    # -0.245 → -0.24 (demis vers +inf)
    ("199.79", "2", "100.00", None, (("true", "-0.245"),), True, EVALUATED),
    ("200.00", "2", "100.00", None, (("1", "20.00"), ("0", "5.00")), False, EVALUATED),   # ni « true » ni « false »
    ("220.00", "2", "100.00", None, ((" true ", "20.00"),), False, EVALUATED),  # normalize-space de la valeur
    ("100.02", "3", "100.00", "3", (), False, PRECISION),                   # 100 ÷ 3 : réponse selon la précision
    ("100.01", "3", "100.00", "3", (), False, EVALUATED),
    ("1E2", "1", "100.00", None, (), False, UNREADABLE),
])
def test_r120_reads_the_six_variables_of_the_line_rule(net, qty, price, base, items, violated, scope):
    model = _with_lines(_cn_line(net, qty, price, base, items))
    assert _scope(R120, model) == scope
    assert bool(CHECKS[R120](model)) is violated


def test_r120_counts_the_credited_quantity_even_on_an_invoice_line():
    """La racine est un avoir : « quantity » lit cbc:CreditedQuantity, y compris pour une cac:InvoiceLine placée dans
    une extension (sa quantité facturée n'est pas lue : la quantité vaut 1)."""
    nested = _cn_line("20.00", None, "10.00", element="cac:InvoiceLine", path="/cn:CreditNote/x/Invoice/cac:InvoiceLine")
    model = _with_lines(_cn_line(), nested)
    (error,) = CHECKS[R120](model)
    assert error.message == (
        "Le montant net (20.00 EUR) de la ligne d'un document placé à l'intérieur de l'avoir (identifiant « 1 ») ne "
        "correspond pas à la quantité (non indiquée, comptée pour 1) multipliée par le prix unitaire (10.00 EUR), soit "
        "10.00 EUR.")
    assert error.xml_tag == "/cn:CreditNote/x/Invoice/cac:InvoiceLine/cbc:LineExtensionAmount"
    assert (error.received_value, error.expected_value) == ("20.00", "10.00")


@pytest.mark.parametrize("base, violated, constat, scope", [
    (None, False, None, EVALUATED), ("1", False, None, EVALUATED), ("0.5", False, None, EVALUATED),
    ("0", True, "nulle", EVALUATED), ("0.00", True, "nulle", EVALUATED), ("-1", True, "négative", EVALUATED),
    ("abc", False, None, UNREADABLE),
])
def test_r121_base_quantity_is_strictly_positive(base, violated, constat, scope):
    model = _with_lines(_cn_line(base=base))
    assert _scope(R121, model) == scope
    errors = CHECKS[R121](model)
    assert bool(errors) is violated
    if violated:
        assert f" est {constat} : elle doit être supérieure à zéro." in errors[0].message


def _pbq(unit="C62", credited=("C62",), invoiced=0, holder="cac:CreditNoteLine", holder_path=LINE_PATH):
    return CreditNotePriceBaseQuantity(
        raw_text="1", unit_code=unit, holder_element=holder,
        holder_location=XmlLocation(path=holder_path, line=92), holder_ids=["1.1"],
        credited_quantities=[_quantity("2", unit=value) for value in credited], invoiced_quantity_count=invoiced,
        location=XmlLocation(path=holder_path + "/cac:Price/cbc:BaseQuantity", line=108))


@pytest.mark.parametrize("occurrence, violated, variant_text", [
    (_pbq(), False, None),
    (_pbq("HUR"), True, "est exprimée dans l'unité « HUR », alors que la quantité créditée est exprimée dans l'unité "
                        "« C62 »."),
    (_pbq(credited=()), False, None),                                     # not($hasQuantity)
    (_pbq(credited=(), invoiced=1), True, "alors qu'aucune quantité créditée n'y est indiquée."),
    (_pbq(credited=(None,)), True, "alors que la quantité créditée n'indique aucune unité de mesure."),
    (_pbq(credited=("HUR", "C62")), False, None),                         # comparaison générale
    (_pbq("C62 "), True, "ne sont pas écrites exactement de la même façon"),
    (_pbq(""), True, "indique une unité de mesure sans valeur"),
    (_pbq("c62"), True, "« c62 »"),
])
def test_r130_compares_the_base_quantity_unit_to_the_credited_quantity_unit(occurrence, violated, variant_text):
    model = _reference()
    model.price_base_quantities = [occurrence]
    errors = CHECKS[R130](model)
    assert bool(errors) is violated
    if violated:
        assert variant_text in errors[0].message and "factur" not in errors[0].message + errors[0].recommendation
        assert "quantité créditée" in errors[0].message + errors[0].recommendation


def test_r130_names_the_holder_of_the_price():
    model = _reference()
    model.price_base_quantities = [_pbq("KGM", holder="cac:SubCreditNoteLine", holder_path=LINE_PATH + "/cac:SubCreditNoteLine")]
    (error,) = CHECKS[R130](model)
    assert error.message.startswith("Dans une sous-ligne d'avoir (identifiant « 1.1 »), la quantité de base")
    model.price_base_quantities = [_pbq("KGM", holder="cac:Item", holder_path="/cn:CreditNote/x")]
    (error,) = CHECKS[R130](model)
    assert error.message.startswith("Dans un élément placé à l'intérieur de l'avoir, la quantité de base")


def test_lot2_data_are_read_wherever_the_contexts_designate_them():
    """Extension additive du parser : remises et charges d'un élément de document ou d'une de ses lignes de niveau
    document (chemins à deux niveaux), toute ligne et toute quantité de base de prix (chemins relatifs)."""
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r041_document_dans_extension.xml"))
    (nested,) = model.allowance_charge_contexts
    assert nested.document_is_root is False and nested.line_location is None
    assert nested.multiplier_factors == ["10"] and nested.base_amounts == [] and nested.charge_indicators == ["false"]
    assert [line.element for line in model.line_contexts] == ["cac:CreditNoteLine", "cac:CreditNoteLine"]
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r043_remise_de_prix_hors_contexte.xml"))
    assert model.allowance_charge_contexts == []                             # remise de prix : hors contexte
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r130_sous_ligne.xml"))
    (sub_line,) = model.price_base_quantities
    assert (sub_line.holder_element, sub_line.holder_ids, sub_line.unit_code) == ("cac:SubCreditNoteLine", ["1.1"], "KGM")
    assert [q.unit_code for q in sub_line.credited_quantities] == ["C62"] and sub_line.invoiced_quantity_count == 0
    assert [line.element for line in model.line_contexts] == ["cac:CreditNoteLine"]   # une sous-ligne n'est pas visée
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r120_ligne_de_facture_dans_extension.xml"))
    nested_line = [line for line in model.line_contexts if line.element == "cac:InvoiceLine"]
    assert len(nested_line) == 1 and nested_line[0].credited_quantities == []
    model = parse_ubl_creditnote(str(FIX / "cnp_r20_r043_commentaire_dans_indicateur.xml"))
    (item,) = model.allowance_charge_contexts
    assert item.charge_indicators == ["false"] and item.charge_indicator_text_nodes == [["fa", "lse"]]
    assert item.line_element == "cac:CreditNoteLine" and item.location.credit_note_line == 1


def test_lot2_never_inverts_a_sign_and_reports_the_values_as_written(tmp_path):
    report = _run("cnp_r20_r040_signe_inverse.xml", tmp_path / "r040").report
    (entry,) = [e for e in report["erreurs"] if e["regle"] == R040]
    assert (entry["valeur_recue"], entry["valeur_attendue"]) == ("-20.00", "20.00")
    report = _run("cnp_r20_r120_signe_inverse.xml", tmp_path / "r120").report
    (entry,) = [e for e in report["erreurs"] if e["regle"] == R120]
    assert (entry["valeur_recue"], entry["valeur_attendue"]) == ("-200.00", "200.00")
    for name in ("cnp_r20_r040_charge_negative_conforme.xml", "cnp_r20_r121_quantite_de_base_negative.xml",
                 "cnp_r20_r055_avoir_montants_negatifs.xml"):
        report = _run(name, tmp_path / name).report
        assert R040 not in _rules(report) and R120 not in _rules(report), name


def test_r120_division_precision_is_declared_not_evaluable(tmp_path):
    result = _run("cnp_r20_r120_division_non_decimale.xml", tmp_path)
    assert (R120, "PRECISION_DE_DIVISION") in result.trace.rule_scope.not_evaluable
    detail = [d for d in result.report["portee_validation"]["detail_non_evaluees"] if d["regle"] == R120]
    assert detail and detail[0]["statut"] == "NON_EVALUABLE"
    assert detail[0]["explication"] == report_generator._SCOPE_MOTIF_LABELS["PRECISION_DE_DIVISION"]
    assert R121 not in [rule for rule, _m in result.trace.rule_scope.not_evaluable]     # R121 reste évaluée


def test_r130_compares_to_the_credited_quantity_only_even_when_an_invoiced_quantity_exists(tmp_path):
    """« $quantity » lit ../../cbc:CreditedQuantity (la racine est un avoir) ; « $hasQuantity » compte aussi
    cbc:InvoicedQuantity. Une cac:InvoiceLine placée dans une extension, qui porte une quantité facturée en C62 et une
    quantité de base en C62, viole donc la règle : aucune quantité créditée ne porte d'unité à comparer."""
    source = (FIX / "cnp_r20_r120_ligne_de_facture_dans_extension.xml").read_bytes().decode("utf-8")
    price = '              <cbc:PriceAmount currencyID="EUR">10.00</cbc:PriceAmount>\n'
    assert source.replace("\r\n", "\n").count(price) == 1
    path = tmp_path / "base_quantity_on_invoice_line.xml"
    path.write_bytes(source.replace("\r\n", "\n").replace(
        price, price + '              <cbc:BaseQuantity unitCode="C62">1</cbc:BaseQuantity>\n').encode("utf-8"))
    model = parse_ubl_creditnote(str(path))
    (occurrence,) = model.price_base_quantities
    assert occurrence.holder_element == "cac:InvoiceLine" and occurrence.unit_code == "C62"
    assert occurrence.credited_quantities == [] and occurrence.invoiced_quantity_count == 1
    (error,) = CHECKS[R130](model)
    assert error.message == (
        "Sur la ligne d'un document placé à l'intérieur de l'avoir (identifiant « B1 »), la quantité de base du prix "
        "unitaire est exprimée dans l'unité « C62 », alors qu'aucune quantité créditée n'y est indiquée.")
    assert (error.received_value, error.expected_value) == ("C62", None)
