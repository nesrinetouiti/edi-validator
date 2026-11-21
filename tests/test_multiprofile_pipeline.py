# tests/test_multiprofile_pipeline.py
# Tests R9 — dispatcher (rules/dispatcher.py) et orchestrateur sûr
# (pipeline/validator.py::validate_document / validate_invoice).
#
# Les fixtures synthétiques (rulesets, bindings, profils) sont des fixtures de
# contrat clairement séparées des preuves sur documents réels ; elles
# n'activent aucun profil réel et ne modifient aucun registry de production.
# L'oracle V3 (tests/fixtures/report_v3_baseline.json) a été capturé avant
# toute modification et n'est jamais régénéré depuis le code modifié.

import ast
import copy
import hashlib
import inspect
import json
import re
import socket
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import pipeline.validator as validator
import profiles.detector as detector
import rules.dispatcher as dispatcher
from models.invoice import Invoice, TaxSubtotal
from parsers.ubl_parser import parse_ubl
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_INVOICE
from pipeline.report_generator import SOURCES_VALIDATION
from pipeline.validator import (
    LEGACY_AIFE_BASE_INVOICE_SERVICE,
    validate_document,
    validate_invoice,
)
from profiles.detector import detect_document, inspect_document, resolve_profile
from profiles.resolution_context import ValidationTargetContext
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DetectionReason,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProcessingStatus,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
    ResolutionReason,
    RulesetDefinition,
    RulesetResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
)
from profiles.registry import list_profiles
from rules import business_rules
from rules.business_rules import RuleError
from rules.dispatcher import (
    AVAILABLE_CODE_LISTS,
    EMPTY_RESULT,
    IMPLEMENTATION_BINDINGS,
    DispatchError,
    RuleValidationResult,
    available_code_list_ids,
    dispatch_rules,
)
from rules.ruleset_registry import get_ruleset, list_rulesets

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BASELINE = "AIFE_BASE_INVOICE_V3_19"
# R14 : implémentations du lot CreditNote liées au dispatcher. Sur une facture,
# elles ne sont jamais appelées : leur compteur attendu est toujours 0.
# La liste fermée et son ordre sont épinglés dans tests/test_ruleset_registry.py et
# tests/test_creditnote_rules.py ; ici elle est lue dans le module de règles.
from rules.common.en16931_creditnote import IMPLEMENTATION_IDS as CREDITNOTE_RULE_IDS  # noqa: E402
# R16-a : implémentations de la facture EN 16931 liées au dispatcher. Elles ne
# sont jamais appelées par le service historique AIFE BASE ni pour un avoir :
# leur compteur attendu ici est toujours 0 (liste fermée et ordre épinglés dans
# tests/test_invoice_rules.py).
from rules.common.en16931_invoice import IMPLEMENTATION_IDS as EN16931_INVOICE_RULE_IDS  # noqa: E402
# R16-b : implémentations des règles Peppol de la facture liées au dispatcher.
# Elles ne sont jamais appelées par le service historique AIFE BASE, pour un
# avoir ni pour une facture EN 16931 : leur compteur attendu ici est toujours 0
# (liste fermée et ordre épinglés dans tests/test_peppol_invoice_rules.py).
from rules.profiles.peppol_bis_invoice import IMPLEMENTATION_IDS as PEPPOL_INVOICE_RULE_IDS  # noqa: E402
# R18, lot 1 : implémentations des règles de la facture CII D16B liées au
# dispatcher. Elles ne sont jamais appelées pour un document UBL (service
# historique AIFE BASE, avoir, facture EN 16931, facture Peppol) : leur compteur
# attendu ici est toujours 0 (liste fermée et ordre épinglés dans
# tests/test_cii_invoice_rules.py).
from rules.common.en16931_cii_invoice import IMPLEMENTATION_IDS as CII_INVOICE_RULE_IDS  # noqa: E402
# R20, lot 1 : implémentations des règles Peppol de l'avoir liées au dispatcher. Elles ne sont jamais appelées pour
# une facture (service historique AIFE BASE, facture EN 16931, facture Peppol, facture CII) ni pour un avoir
# EN 16931 : leur compteur attendu ici est toujours 0 (liste fermée et ordre épinglés dans
# tests/test_peppol_creditnote_rules.py).
from rules.profiles.peppol_bis_creditnote import IMPLEMENTATION_IDS as PEPPOL_CREDITNOTE_RULE_IDS  # noqa: E402


def expected_rule_counts(baseline_calls):
    """Compteurs attendus des espions de règles pour un parcours Invoice du
    service historique : les 19 règles historiques `baseline_calls` fois,
    aucune règle CreditNote, aucune règle de la facture EN 16931, aucune règle
    Peppol (R16-b — attendu actualisé : avant, la table s'arrêtait aux règles de
    la facture EN 16931), aucune règle de la facture CII D16B (R18, lot 1 —
    attendu actualisé : avant, la table s'arrêtait aux règles Peppol), aucune règle Peppol de l'avoir (R20, lot 1 —
    attendu actualisé : avant, la table s'arrêtait aux règles de la facture CII D16B)."""
    counts = {rid: baseline_calls for rid in BASELINE_RULE_IDS}
    counts.update({rid: 0 for rid in CREDITNOTE_RULE_IDS})
    counts.update({rid: 0 for rid in EN16931_INVOICE_RULE_IDS})
    counts.update({rid: 0 for rid in PEPPOL_INVOICE_RULE_IDS})
    counts.update({rid: 0 for rid in CII_INVOICE_RULE_IDS})
    counts.update({rid: 0 for rid in PEPPOL_CREDITNOTE_RULE_IDS})
    return counts
BASELINE_RULE_IDS = (
    "BR-1", "BR-2", "BR-3", "BR-5", "BR-S-9",
    "G1.01", "G1.05", "G1.07", "G1.09", "G1.10",
    "G1.14", "G1.24", "G1.36", "G2.01", "G2.31",
    "G1.12", "G1.15", "G1.16", "G6.25",
)


# ============================================================
# Fabriques synthétiques (dispatcher)
# ============================================================

def _resolution(executable=(BASELINE,), declared=None, supported=True, reason=ResolutionReason.OK):
    return RulesetResolution(
        declared_rulesets=tuple(executable) if declared is None else tuple(declared),
        executable_rulesets=tuple(executable),
        supported=supported,
        reason=reason,
    )


def _refused(reason=ResolutionReason.RULESET_NOT_IMPLEMENTED):
    return RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(),
                             supported=False, reason=reason)


def _ruleset(ruleset_id, implementation_ids, **overrides):
    values = {
        "ruleset_id": ruleset_id,
        "kind": "SPECIFIC",
        "syntaxes": (SyntaxType.UBL,),
        "document_types": (DocumentType.INVOICE,),
        "compatible_profile_ids": ("SYNTH_UBL_INVOICE",),
        "required_parser_ids": ("ubl_invoice",),
        "required_model_types": ("Invoice",),
        "implementation_ids": tuple(implementation_ids),
        "code_list_refs": (),
        "normative_source_refs": (),
        "order": 20,
        "enabled": True,
    }
    values.update(overrides)
    return RulesetDefinition(**values)


_NO_OVERRIDE = object()


class _Counter:
    """Binding synthétique comptant ses appels et retournant des RuleError fixes."""

    def __init__(self, name, errors=(), raises=None, returns=_NO_OVERRIDE):
        self.name = name
        self.calls = []
        self.errors = list(errors)
        self.raises = raises
        self.returns = returns

    def __call__(self, model):
        self.calls.append(model)
        if self.raises is not None:
            raise self.raises
        if self.returns is not _NO_OVERRIDE:
            return self.returns
        return list(self.errors)


def _synthetic_dispatch(model, resolution, registry, bindings):
    """Helper privé du dispatcher avec fixtures synthétiques (jamais le chemin de production)."""
    return dispatcher._dispatch_rules(
        model, resolution, ruleset_registry=registry, implementation_bindings=bindings
    )


def _spied_real_bindings():
    """Bindings réels enveloppés par des compteurs (fonctions historiques inchangées)."""
    spies = {}
    for rule_id, function in IMPLEMENTATION_BINDINGS.items():
        def make(fn, rid):
            def spy(model):
                spies[rid].calls.append(model)
                return fn(model)
            return spy
        spies[rule_id] = _Counter(rule_id)
        spies[rule_id].fn = make(function, rule_id)
    return spies, {rid: c.fn for rid, c in spies.items()}


def _real_registry():
    return {r.ruleset_id: r for r in list_rulesets()}


def _model():
    return Invoice(invoice_id="SYNTH-1", issue_date="2024-01-15", invoice_type_code="380",
                   currency_code="EUR")


# ============================================================
# Correctif R9 — cohérence de RulesetResolution avant EMPTY_RESULT
# ============================================================

def test_dispatcher_coherent_refusal_returns_empty_result_without_any_call(monkeypatch):
    spies, bindings = _spied_real_bindings()
    for reason in (r for r in ResolutionReason if r is not ResolutionReason.OK):
        result = _synthetic_dispatch(_model(), _refused(reason), _real_registry(), bindings)
        assert result is EMPTY_RESULT
        assert result == RuleValidationResult((), (), ())
    assert all(spy.calls == [] for spy in spies.values())

    # Chemin public (registry R4 réel) : tout appel d'un binding du module ferait
    # échouer le test (fail-fast effectivement relié à IMPLEMENTATION_BINDINGS).
    def fail_if_called(model):
        pytest.fail("Aucun binding métier ne doit être appelé sur un refus cohérent")

    public_bindings = {rule_id: fail_if_called for rule_id in BASELINE_RULE_IDS}
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", public_bindings)
    for reason in (r for r in ResolutionReason if r is not ResolutionReason.OK):
        assert dispatch_rules(_model(), _refused(reason)) is EMPTY_RESULT


@pytest.mark.parametrize("kwargs", [
    dict(executable=(), supported=False, reason=ResolutionReason.OK),
    dict(executable=(), supported=False, reason=None),
    dict(executable=(), supported=False, reason="RULESET_NOT_IMPLEMENTED"),
    dict(executable=(), supported=1, reason=ResolutionReason.RULESET_NOT_IMPLEMENTED),
    dict(executable=(), supported=True, reason=ResolutionReason.OK),
    dict(executable=(BASELINE,), supported=False, reason=ResolutionReason.RULESET_NOT_IMPLEMENTED),
    dict(executable=(BASELINE,), supported=True, reason=ResolutionReason.RULESET_INCOMPATIBLE),
    dict(executable=(BASELINE,), supported=True, reason=None),
], ids=[
    "refused_with_reason_OK", "refused_with_reason_None", "reason_wrong_type",
    "supported_wrong_type", "supported_without_executable",
    "unsupported_with_executable", "supported_with_non_OK_reason", "supported_with_None_reason",
])
def test_dispatcher_rejects_structurally_inconsistent_resolution(kwargs):
    spies, bindings = _spied_real_bindings()
    resolution = _resolution(declared=(BASELINE,), **kwargs)
    with pytest.raises(ValueError) as error:
        _synthetic_dispatch(_model(), resolution, _real_registry(), bindings)
    assert str(error.value) == "RULESET_RESOLUTION_INCONSISTENT"
    assert all(spy.calls == [] for spy in spies.values())
    with pytest.raises(ValueError) as public_error:
        dispatch_rules(_model(), resolution)
    assert str(public_error.value) == "RULESET_RESOLUTION_INCONSISTENT"


def test_dispatcher_positive_path_supported_with_reason_ok():
    spies, bindings = _spied_real_bindings()
    model = _model()
    result = _synthetic_dispatch(model, _resolution(), _real_registry(), bindings)
    assert isinstance(result, RuleValidationResult)
    assert result.executed_rulesets == (BASELINE,)
    assert result.executed_implementation_ids == BASELINE_RULE_IDS
    assert all(len(spies[rid].calls) == 1 for rid in BASELINE_RULE_IDS)
    assert all(err.rule_id for err in result.errors) and all(isinstance(e, RuleError) for e in result.errors)


# ============================================================
# Correctif R9 — exception levée par la règle ≠ résultat retourné invalide
# ============================================================

def test_rule_raising_typeerror_named_like_result_invalid_is_implementation_failure():
    registry = {"A": _ruleset("A", ("X",))}
    bindings = {"X": _Counter("X", raises=TypeError("RULE_RESULT_INVALID"))}
    with pytest.raises(DispatchError) as error:
        _synthetic_dispatch(_model(), _resolution(("A",)), registry, bindings)
    assert error.value.code == "RULE_IMPLEMENTATION_FAILED"
    assert error.value.implementation_id == "X" and error.value.ruleset_id == "A"
    assert isinstance(error.value.__cause__, TypeError)
    assert error.value.partial == EMPTY_RESULT


@pytest.mark.parametrize("returned", ["REJ_SEMAN", None, 42, [RuleError(rule_id="ok"), "pas une RuleError"], {"a": 1}],
                         ids=["str", "None", "int", "mixed_list", "dict"])
def test_rule_returning_invalid_value_is_result_invalid(returned):
    registry = {"A": _ruleset("A", ("X",))}
    binding = _Counter("X", returns=returned)
    with pytest.raises(DispatchError) as error:
        _synthetic_dispatch(_model(), _resolution(("A",)), registry, {"X": binding})
    assert error.value.code == "RULE_RESULT_INVALID"
    assert len(binding.calls) == 1
    assert isinstance(error.value.__cause__, TypeError)
    assert error.value.partial == EMPTY_RESULT


# ============================================================
# Correctif R9 — contrat public dispatch_rules(model, resolution)
# ============================================================

def test_dispatch_rules_public_signature_is_two_parameters():
    parameters = inspect.signature(dispatch_rules).parameters
    assert list(parameters) == ["model", "resolution"]
    assert all(p.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD for p in parameters.values())
    assert all(p.default is inspect.Parameter.empty for p in parameters.values())
    # Le chemin public utilise le registry canonique R4 et les bindings fermés.
    source = Path(dispatcher.__file__).read_text(encoding="utf-8")
    assert "ruleset_registry=_real_registry()" in source
    assert "implementation_bindings=IMPLEMENTATION_BINDINGS" in source


# ============================================================
# Dispatcher — invariants (déduplication, ordre, atomicité, non-mutation)
# ============================================================

def test_bindings_are_the_19_historical_functions_in_canonical_order():
    # R14 : les 19 liaisons historiques restent en tête, inchangées ; les
    # liaisons suivantes sont exactement celles du lot CreditNote, définies
    # dans leur propre module (jamais dans rules/business_rules.py).
    assert tuple(IMPLEMENTATION_BINDINGS)[:19] == BASELINE_RULE_IDS
    assert tuple(IMPLEMENTATION_BINDINGS)[:19] == get_ruleset(BASELINE).implementation_ids
    # R16-a : viennent ensuite, et seulement elles, les liaisons de la facture
    # EN 16931 (mêmes fonctions du module commun, identifiants propres).
    assert tuple(IMPLEMENTATION_BINDINGS)[19:19 + len(CREDITNOTE_RULE_IDS)] == CREDITNOTE_RULE_IDS
    # R16-b — attendu actualisé (avant : les liaisons de la facture EN 16931 étaient les dernières) :
    # viennent enfin, et seulement elles, les dix liaisons des règles Peppol de la facture, définies dans
    # leur propre module.
    invoice_start = 19 + len(CREDITNOTE_RULE_IDS)
    peppol_start = invoice_start + len(EN16931_INVOICE_RULE_IDS)
    assert tuple(IMPLEMENTATION_BINDINGS)[invoice_start:peppol_start] == EN16931_INVOICE_RULE_IDS
    # R18, lot 1 — attendu actualisé (avant : « [peppol_start:] == PEPPOL_INVOICE_RULE_IDS », les liaisons Peppol
    # étaient les dernières) : viennent enfin, et seulement elles, les sept liaisons des règles de la facture CII
    # D16B, définies dans leur propre module.
    cii_start = peppol_start + len(PEPPOL_INVOICE_RULE_IDS)
    assert tuple(IMPLEMENTATION_BINDINGS)[peppol_start:cii_start] == PEPPOL_INVOICE_RULE_IDS
    # R20, lot 1 — attendu actualisé (avant : « [cii_start:] == CII_INVOICE_RULE_IDS », les liaisons de la facture CII
    # étaient les dernières) : viennent enfin, et seulement elles, les dix liaisons des règles Peppol de l'avoir.
    peppol_cn_start = cii_start + len(CII_INVOICE_RULE_IDS)
    assert tuple(IMPLEMENTATION_BINDINGS)[cii_start:peppol_cn_start] == CII_INVOICE_RULE_IDS
    assert tuple(IMPLEMENTATION_BINDINGS)[peppol_cn_start:] == PEPPOL_CREDITNOTE_RULE_IDS
    # R16-b, lot 2 — attendu actualisé (avant : dix liaisons Peppol, 19 + 30 + 38 + 10 en tout).
    # R16-b, lot 3 — attendu actualisé (avant : 17 liaisons Peppol, 19 + 30 + 38 + 17 en tout).
    # R16-b, lot 4 — attendu actualisé (avant : 26 liaisons Peppol, 19 + 30 + 38 + 26 en tout).
    # R16-b, lot 5 — attendu actualisé (avant : 31 liaisons Peppol, 19 + 30 + 38 + 31 en tout).
    # R18, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 liaisons en tout) : sept liaisons de la facture CII.
    # R18, lot 2 — attendu actualisé (avant : sept liaisons de la facture CII, 19 + 30 + 38 + 40 + 7 en tout) : seize.
    # R18, lot 3 — attendu actualisé (avant : seize liaisons de la facture CII, 19 + 30 + 38 + 40 + 16 en tout) : vingt-cinq.
    # R18, lot 4 — attendu actualisé (avant : vingt-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 25 en tout) : trente-cinq.
    # R18, lot 5 — attendu actualisé (avant : trente-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 35 en tout) : quarante-cinq.
    # R18, lot 6 — attendu actualisé (avant : quarante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 45 en tout) : cinquante-cinq.
    # R18, lot 7 — attendu actualisé (avant : cinquante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 55 en tout) : soixante-cinq.
    # R18, lot 8 — attendu actualisé (avant : soixante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 65 en tout) : soixante-quatorze.
    assert len(PEPPOL_INVOICE_RULE_IDS) == 40 and len(CII_INVOICE_RULE_IDS) == 74
    # R20, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 en tout) : dix liaisons des règles Peppol de l'avoir.
    # R20, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 10) : dix-sept liaisons des règles Peppol de l'avoir.
    # R20, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 17) : vingt-sept liaisons des règles Peppol de l'avoir.
    assert len(IMPLEMENTATION_BINDINGS) == 19 + 30 + 38 + 40 + 74 + 27
    for rule_id in CII_INVOICE_RULE_IDS:
        assert IMPLEMENTATION_BINDINGS[rule_id].__module__ == 'rules.common.en16931_cii_invoice'
    for rule_id in BASELINE_RULE_IDS:
        function = IMPLEMENTATION_BINDINGS[rule_id]
        assert function.__module__ == business_rules.__name__
        assert getattr(business_rules, function.__name__) is function
    for rule_id in CREDITNOTE_RULE_IDS + EN16931_INVOICE_RULE_IDS:
        assert IMPLEMENTATION_BINDINGS[rule_id].__module__ == 'rules.common.en16931_creditnote'
    for rule_id in PEPPOL_INVOICE_RULE_IDS:
        assert IMPLEMENTATION_BINDINGS[rule_id].__module__ == 'rules.profiles.peppol_bis_invoice'
    with pytest.raises(TypeError):
        IMPLEMENTATION_BINDINGS["BR-1"] = lambda m: []  # type: ignore[index]


def test_available_code_lists_are_the_executed_constants_only():
    # R14 lot 4 : les trois listes historiques restent les premières ; les deux
    # suivantes sont celles du ruleset CreditNote (assertions BR-CL-16 / BR-CL-18).
    assert available_code_list_ids()[:3] == tuple(get_ruleset(BASELINE).code_list_refs)
    # R16-b, lot 4 — attendu actualisé (avant : « [3:] » pour les deux listes de l'avoir, cinq listes en tout) : les
    # quatre suivantes sont celles du ruleset PEPPOL_BIS_INVOICE (assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et
    # BR-CL-24).
    assert available_code_list_ids()[3:5] == tuple(get_ruleset("EN16931_CORE_CREDITNOTE").code_list_refs)
    # R16-b, lot 5 — attendu actualisé (avant : « [5:] » était toute la liste du ruleset PEPPOL_BIS_INVOICE, quatre listes) :
    # ce ruleset déclare en outre les neuf listes du lot 5, dont deux sont celles de l'avoir (BR-CL-16, BR-CL-18) ; le
    # dispatcher expose chaque liste une fois — les sept listes nouvelles suivent celles du lot 4.
    peppol_refs = tuple(get_ruleset("PEPPOL_BIS_INVOICE").code_list_refs)
    assert available_code_list_ids()[5:9] == peppol_refs[:4] == (
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
        "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",)
    # R18, lot 5 — attendu actualisé (avant : « [9:] », ces sept listes fermaient la liste exposée ; 16 listes) : « [9:16] » —
    # les sept listes du ruleset de la facture CII D16B (constantes propres, aucune n'est partagée) les suivent ; 23 listes.
    assert available_code_list_ids()[9:16] == tuple(
        name for name in peppol_refs[4:] if name not in get_ruleset("EN16931_CORE_CREDITNOTE").code_list_refs) == (
        "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
        "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
        "EN16931_1_3_16_BR_CL_17_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
        "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21",)
    assert set(peppol_refs) <= set(available_code_list_ids()) and len(peppol_refs) == 13
    assert len(set(available_code_list_ids())) == len(available_code_list_ids())
    assert AVAILABLE_CODE_LISTS["ALLOWED_INVOICE_TYPES"] is business_rules.ALLOWED_INVOICE_TYPES
    assert AVAILABLE_CODE_LISTS["ALLOWED_TAX_RATES"] is business_rules.ALLOWED_TAX_RATES
    assert AVAILABLE_CODE_LISTS["ALLOWED_TAX_CATEGORIES"] is business_rules.ALLOWED_TAX_CATEGORIES
    cii_refs = tuple(get_ruleset("EN16931_CORE_CII_INVOICE").code_list_refs)
    assert available_code_list_ids()[16:] == cii_refs == (
        "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
        "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
        "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
        "EN16931_CII_1_3_16_BR_CL_18_UNCL5305",)
    assert len(AVAILABLE_CODE_LISTS) == 23                                     # R18, lot 5 — avant : 16 (lot 5 de R16-b — avant : 9 ; lot 4 : 5)
    with pytest.raises(TypeError):
        AVAILABLE_CODE_LISTS["NEW_LIST"] = set()  # type: ignore[index]


def test_shared_implementation_is_executed_once():
    shared_error = RuleError(rule_id="X", message="partagée")
    registry = {
        "A": _ruleset("A", ("X", "Y")),
        "B": _ruleset("B", ("X", "Z")),
    }
    bindings = {
        "X": _Counter("X", errors=[shared_error]),
        "Y": _Counter("Y"),
        "Z": _Counter("Z", errors=[RuleError(rule_id="Z", message="z")]),
    }
    result = _synthetic_dispatch(_model(), _resolution(("A", "B")), registry, bindings)
    assert [len(b.calls) for b in bindings.values()] == [1, 1, 1]
    # Les deux rulesets sont achevés ; X n'est ni ré-exécutée ni double comptée
    # (provenance de la contribution partagée : premier ruleset, A).
    assert result.executed_rulesets == ("A", "B")
    assert result.executed_implementation_ids == ("X", "Y", "Z")
    assert result.errors == (shared_error, bindings["Z"].errors[0])
    assert result.errors[0] is shared_error


def test_duplicate_ruleset_ids_and_order_are_stable():
    registry = {"A": _ruleset("A", ("X",)), "B": _ruleset("B", ("Y",))}
    bindings = {"X": _Counter("X"), "Y": _Counter("Y")}
    result = _synthetic_dispatch(
        _model(), _resolution(("B", "A", "B", "A"), declared=("B", "A")), registry, bindings
    )
    assert result.executed_rulesets == ("B", "A")
    assert result.executed_implementation_ids == ("Y", "X")
    assert len(bindings["X"].calls) == 1 and len(bindings["Y"].calls) == 1


def test_no_dedup_state_persists_between_documents():
    registry = {"A": _ruleset("A", ("X",))}
    bindings = {"X": _Counter("X")}
    first, second = _model(), _model()
    r1 = _synthetic_dispatch(first, _resolution(("A",)), registry, bindings)
    r2 = _synthetic_dispatch(second, _resolution(("A",)), registry, bindings)
    assert r1.executed_implementation_ids == r2.executed_implementation_ids == ("X",)
    assert bindings["X"].calls == [first, second]


def test_configuration_errors_are_raised_before_any_call():
    counter = _Counter("X")
    cases = {
        "EXECUTABLE_RULESET_NOT_DECLARED": (
            _resolution(("A",), declared=("B",)), {"A": _ruleset("A", ("X",))}, {"X": counter}),
        "RULESET_DEFINITION_MISSING": (_resolution(("A",)), {}, {"X": counter}),
        "RULESET_DEFINITION_INVALID": (_resolution(("A",)), {"A": _ruleset("B", ("X",))}, {"X": counter}),
        "RULESET_NOT_EXECUTABLE": (_resolution(("A",)), {"A": _ruleset("A", ("X",), enabled=False)}, {"X": counter}),
        "MODEL_TYPE_INCOMPATIBLE": (_resolution(("A",)), {"A": _ruleset("A", ("X",), required_model_types=("CreditNote",))}, {"X": counter}),
        "IMPLEMENTATION_NOT_BOUND": (_resolution(("A",)), {"A": _ruleset("A", ("X", "MISSING"))}, {"X": counter}),
    }
    for code, (resolution, registry, bindings) in cases.items():
        with pytest.raises(ValueError) as error:
            _synthetic_dispatch(_model(), resolution, registry, bindings)
        assert str(error.value) == code, code
    assert counter.calls == []
    with pytest.raises(ValueError) as error:
        _synthetic_dispatch(_model(), "not a resolution", {}, {})  # type: ignore[arg-type]
    assert str(error.value) == "RULESET_RESOLUTION_REQUIRED"


def test_partial_result_keeps_only_fully_completed_rulesets():
    a_error = RuleError(rule_id="X", message="a")
    registry = {"A": _ruleset("A", ("X",)), "B": _ruleset("B", ("Y", "Z"))}
    bindings = {
        "X": _Counter("X", errors=[a_error]),
        "Y": _Counter("Y", errors=[RuleError(rule_id="Y", message="y")]),
        "Z": _Counter("Z", raises=RuntimeError("panne Z")),
    }
    with pytest.raises(DispatchError) as error:
        _synthetic_dispatch(_model(), _resolution(("A", "B")), registry, bindings)
    failure = error.value
    assert failure.code == "RULE_IMPLEMENTATION_FAILED"
    assert failure.ruleset_id == "B" and failure.implementation_id == "Z"
    assert isinstance(failure.__cause__, RuntimeError) and str(failure.__cause__) == "panne Z"
    # A achevé et conservé ; B commencé (Y exécutée) mais non achevé : exclu atomiquement.
    assert failure.partial == RuleValidationResult((a_error,), ("A",), ("X",))
    assert len(bindings["Y"].calls) == 1


def test_dispatcher_does_not_mutate_model_and_keeps_rule_errors_intact():
    model = _model()
    model.tax_subtotals.append(TaxSubtotal(taxable_amount=100.0, tax_amount=20.0, tax_rate=20))
    snapshot = copy.deepcopy(model)
    result = dispatch_rules(model, _resolution())
    assert model == snapshot
    assert isinstance(result.errors, tuple) and all(isinstance(e, RuleError) for e in result.errors)
    assert result.executed_rulesets == (BASELINE,)
    assert result.executed_implementation_ids == BASELINE_RULE_IDS


def test_dispatcher_module_has_no_io_network_or_dynamic_code():
    source = Path(dispatcher.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    # R14 : un seul import ajouté, le module de règles CreditNote (rules.common).
    # R16-b — attendu actualisé (avant : sans « rules.profiles ») : un seul import ajouté, le paquet des
    # règles propres à un profil (règles Peppol de la facture).
    assert imported == {"__future__", "dataclasses", "types", "typing", "profiles.models",
                        "rules", "rules.business_rules", "rules.common", "rules.profiles",
                        "rules.ruleset_registry"}
    called = {node.func.id for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not (called & {"open", "eval", "exec", "__import__", "compile"})
    # Scan des seules lignes de code (les commentaires d'en-tête énoncent les
    # interdictions sous forme de mentions négatives, qui ne sont pas des usages).
    code_lines = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
    for forbidden in ("lxml", "xmlschema", "socket", "urllib", "importlib", "parse_ubl", "validate_xsd",
                      "schematron", "Schematron"):
        assert forbidden not in code_lines


# ============================================================
# Orchestrateur — outillage (espions au point d'appel réel)
# ============================================================

DATA_VALID = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
DATA_TVA = PROJECT_ROOT / "data" / "invalid" / "erreur_metier_tva.xml"
DATA_XSD = PROJECT_ROOT / "data" / "invalid" / "erreur_xsd.xml"
FIXTURE_CREDITNOTE = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_ubl.xml"
# R13 : creditnote_ubl.xml porte le marqueur exact EN16931 CreditNote et est
# désormais reconnu ; les routes « profil inconnu » utilisent un avoir qui ne
# déclare aucun profil.
FIXTURE_CREDITNOTE_UNKNOWN = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_ubl_sans_profil.xml"
# R15 : la facture AIFE du projet (DATA_VALID) porte le marqueur exact du profil
# EN16931_CORE_UBL_INVOICE. Les tests dont l'objet est « facture UBL dont le profil
# n'est pas reconnu » utilisent la même facture sans identification de profil.
FIXTURE_INVOICE_UNKNOWN = PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"


def _legacy_service_detection(path):
    """Détection telle que le service historique AIFE BASE la demande (R15) : le
    document n'est pas soumis à la reconnaissance du profil du noyau EN 16931."""
    return resolve_profile(
        inspect_document(path),
        profiles=validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None),
    )
FIXTURE_CII = PROJECT_ROOT / "tests" / "fixtures" / "valid_cii.xml"
FIXTURE_UNKNOWN = PROJECT_ROOT / "tests" / "fixtures" / "unknown_format.xml"
PEPPOL_FILES = (
    PROJECT_ROOT / "data" / "a10_tests" / "external" / "peppol_ubl_example_01.xml",
    PROJECT_ROOT / "data" / "real_cases" / "peppol" / "valid" / "base-example.xml",
    PROJECT_ROOT / "data" / "real_cases" / "peppol" / "edge" / "base-negative-inv-correction.xml",
)
ORACLE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "report_v3_baseline.json"
DATE_PLACEHOLDER = "<DATE_VALIDATION_NORMALIZED>"
XSD_EXPECTED = PROJECT_ROOT / "schemas" / "F1BASE_UBL-invoice-2.1.xsd"


def _normalize(report):
    out = {k: v for k, v in report.items() if k != "_filepath"}
    assert ISO_RE.match(out["date_validation"]), out["date_validation"]
    out["date_validation"] = DATE_PLACEHOLDER
    return out


class _Spies:
    """Espions enveloppants sur chaque étape réelle du moteur (comportement réel
    conservé) ; `order` enregistre l'ordre effectif des appels."""

    def __init__(self, monkeypatch, parser_side_effect=None, rule_overrides=None):
        self.order = []
        self.calls = {}
        self.xsd_results = []
        self.xsd_kwargs = []

        def wrap(name, real, *, record=None):
            def spy(*args, **kwargs):
                self.order.append(name)
                self.calls[name] = self.calls.get(name, 0) + 1
                result = real(*args, **kwargs)
                if record is not None:
                    record(result, kwargs)
                return result
            return spy

        def record_xsd(result, kwargs):
            self.xsd_results.append(result)
            self.xsd_kwargs.append(kwargs)

        monkeypatch.setattr(validator, "check_file", wrap("check_file", validator.check_file))
        monkeypatch.setattr(validator, "inspect_document", wrap("inspect_document", validator.inspect_document))
        monkeypatch.setattr(validator, "resolve_profile", wrap("resolve_profile", validator.resolve_profile))
        monkeypatch.setattr(validator, "resolve_schema", wrap("resolve_schema", validator.resolve_schema))
        monkeypatch.setattr(validator, "validate_xsd", wrap("validate_xsd", validator.validate_xsd, record=record_xsd))
        monkeypatch.setattr(validator, "resolve_parser", wrap("resolve_parser", validator.resolve_parser))
        monkeypatch.setattr(validator, "resolve_rulesets", wrap("resolve_rulesets", validator.resolve_rulesets))
        monkeypatch.setattr(validator, "dispatch_rules", wrap("dispatch_rules", validator.dispatch_rules))
        monkeypatch.setattr(validator, "generate_report", wrap("generate_report", validator.generate_report))
        # Point d'appel réel du parser : le binding résolu par R7 (fonction
        # historique parse_ubl, jamais un binding déjà espionné).
        parser = (wrap("parse_ubl", parse_ubl) if parser_side_effect is None
                  else wrap("parse_ubl", parser_side_effect))
        monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, parser)
        # Point d'appel réel des règles : bindings fermés du dispatcher.
        self.rule_calls = {rid: [] for rid in IMPLEMENTATION_BINDINGS}
        bindings = {}
        for rid, function in IMPLEMENTATION_BINDINGS.items():
            override = (rule_overrides or {}).get(rid)

            def make(fn, rule_id, override_fn):
                def rule_spy(model):
                    self.rule_calls[rule_id].append(model)
                    self.order.append(f"rule:{rule_id}")
                    return (override_fn or fn)(model)
                return rule_spy
            bindings[rid] = make(function, rid, override)
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

    def count(self, name):
        return self.calls.get(name, 0)

    def rule_counts(self):
        return {rid: len(calls) for rid, calls in self.rule_calls.items()}


def _synthetic_profile(profile_id, **overrides):
    values = {
        "profile_id": profile_id,
        "label": "Profil synthétique R9",
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "schema_ref": "AIFE_BASE_INVOICE_SCHEMA",
        "declared_rulesets": (),
        "profile_status": ProfileStatus.PARTIALLY_SUPPORTED,
        "max_validation_level": ValidationLevel.FULL_PIPELINE,
        "marker_combination_policy": MarkerCombinationPolicy.ALL_REQUIRED,
        "required_marker_ids": (),
        "optional_marker_ids": (),
        "forbidden_marker_ids": (),
        "detection_markers": (),
        "forbidden_markers": (),
        "normative_source_refs": ("SYNTH_SOURCE_R9",),
        "composite_marker_expression": None,
    }
    values.update(overrides)
    return ProfileDefinition(**values)


SYNTH_CUSTOMIZATION = "urn:synth:r9:customization"
SYNTH_MARKER = ProfileMarkerDefinition(
    marker_id="SYNTH_CID", marker_type=MarkerType.CUSTOMIZATION_ID, value=SYNTH_CUSTOMIZATION,
    match_mode=MarkerMatchMode.EXACT, source_id="SYNTH_SOURCE_R9", source_version="0",
)


def _synthetic_observation(monkeypatch, *, customization=SYNTH_CUSTOMIZATION,
                           version=SyntaxVersion.UBL_2_1):
    """Scénario synthétique clairement séparé de la détection réelle : la
    lecture sécurisée reste réelle, seuls la version et le marqueur observé
    sont fournis synthétiquement (aucun profil réel n'est activé)."""
    real_inspect = detector.inspect_document

    def fake_inspect(path):
        observation = real_inspect(path)
        return replace(observation, syntax_version=version, customization_id=customization)

    monkeypatch.setattr(validator, "inspect_document", fake_inspect)


# ============================================================
# Tests nommés du guide (R9-G / R9-V4-CLOSURE G)
# ============================================================

def test_xsd_before_parser(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert result.report["code_statut"] == 250
    assert spies.count("validate_xsd") == 1 and spies.count("parse_ubl") == 1
    assert spies.order.index("validate_xsd") < spies.order.index("parse_ubl")
    assert spies.order.index("resolve_schema") < spies.order.index("validate_xsd")
    assert spies.order.index("parse_ubl") < spies.order.index("resolve_rulesets") < spies.order.index("dispatch_rules")
    assert not spies.xsd_results[0].has_errors()
    # Chemin XSD explicite, ancré sur la racine projet, jamais un défaut interne.
    xsd_path = Path(spies.xsd_kwargs[0]["xsd_path"])
    assert xsd_path.is_absolute() and xsd_path == XSD_EXPECTED
    assert result.trace.xsd_status is XsdStatus.PASSED
    assert result.trace.xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    assert result.trace.parser_used == PARSER_ID_UBL_INVOICE


def test_no_rules_after_xsd_failure(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_XSD), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    # La gate XSD est réellement atteinte et échoue.
    assert spies.count("validate_xsd") == 1
    assert spies.xsd_results[0].has_errors()
    assert spies.xsd_results[0].xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    # Aucune résolution de parser, aucun parser, aucun ruleset, aucune règle.
    assert spies.count("resolve_parser") == 0 and spies.count("parse_ubl") == 0
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert all(n == 0 for n in spies.rule_counts().values())
    report, trace = result.report, result.trace
    assert report["code_statut"] == 251 and "IRR_SYNTAX" in [e["code"] for e in report["erreurs"]]
    assert "REJ_SEMAN" not in [e["code"] for e in report["erreurs"]]
    assert report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    assert trace.xsd_status is XsdStatus.FAILED
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.compliance_status is ComplianceStatus.NON_COMPLIANT
    assert trace.validation_level is ValidationLevel.XSD_ONLY
    assert trace.ruleset_used == () and trace.rule_result is None
    assert trace.executed_steps == ["check_file", "detect_document", "load_resource_inventory",
                                    "resolve_schema", "validate_xsd", "generate_report"]


def test_aife_19_once(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    first = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                              service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert spies.rule_counts() == expected_rule_counts(1)
    assert [n[5:] for n in spies.order if n.startswith("rule:")] == list(BASELINE_RULE_IDS)
    assert spies.count("dispatch_rules") == 1
    trace = first.trace
    assert trace.rule_result.executed_rulesets == (BASELINE,)
    assert trace.rule_result.executed_implementation_ids == BASELINE_RULE_IDS
    assert trace.ruleset_used == (BASELINE,)
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.compliance_status is ComplianceStatus.COMPLIANT
    assert trace.validation_level is ValidationLevel.FULL_PIPELINE
    assert first.report["code_statut"] == 250 and first.report["profil"] == "BASE"
    # Second document : aucune déduplication globale, 19 règles à nouveau (rejet métier).
    second = validate_document(str(DATA_TVA), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert spies.rule_counts() == expected_rule_counts(2)
    assert second.trace.ruleset_used == (BASELINE,)
    assert second.trace.compliance_status is ComplianceStatus.NON_COMPLIANT
    assert "BR-S-9" in [e.get("regle") for e in second.report["erreurs"]]
    # Le modèle transmis aux règles n'est pas muté par le dispatcher.
    model = spies.rule_calls["BR-1"][0]
    assert all(call is model for call in (spies.rule_calls[rid][0] for rid in BASELINE_RULE_IDS))


def test_peppol_no_aife(monkeypatch, tmp_path):
    """Détection R5 réelle (aucun monkeypatch de détection) : aucun document
    Peppol réel ne reçoit le XSD AIFE, le parser AIFE ni une règle AIFE.

    R15-b — attendus actualisés pour la capacité livrée. Avant : les trois
    documents restaient non reconnus (aucun XSD, aucun parser). Depuis
    l'activation technique de PEPPOL_BIS_UBL_INVOICE : les deux exemples
    officiels Peppol BIS 3.0 sont reconnus par leurs marqueurs, contrôlés avec
    le schéma OASIS UBL 2.1 Invoice et lus par le parser des factures EN 16931,
    puis arrêtés au plafond PARSED (aucune règle) ; l'exemple « aunz »
    (#conformant#, autre spécification) reste non reconnu, sans aucun contrôle.
    La garde d'origine est conservée pour les trois : rien d'AIFE.

    R16-b lot 1 — attendus actualisés pour les deux exemples reconnus. Avant :
    arrêt au plafond PARSED, conformité NOT_EVALUATED, code 251, aucune
    résolution de rulesets ni dispatch, carte MAX_VALIDATION_LEVEL_REACHED.
    Désormais la composition déclarée s'exécute (EN16931_CORE_INVOICE puis
    PEPPOL_BIS_INVOICE) : niveau SEMANTIC_RULES, aucune violation, code 250.
    L'exemple « aunz » ne change pas ; la garde d'origine non plus : aucune
    règle AIFE, aucune règle de l'avoir."""
    spies = _Spies(monkeypatch)
    recognised = {PEPPOL_FILES[1].name, PEPPOL_FILES[2].name}
    composition = ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE")
    for path in PEPPOL_FILES:
        result = validate_document(str(path), output_dir=str(tmp_path))
        trace, report = result.trace, result.report
        assert trace.detection.syntax is SyntaxType.UBL
        assert trace.detection.document_type is DocumentType.INVOICE
        assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
        assert report["format_detecte"] == "UBL 2.1"
        assert "F1BASE" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
        if path.name in recognised:
            assert trace.detection.resolved_profile_id == "PEPPOL_BIS_UBL_INVOICE"
            assert trace.profile.profile_id == "PEPPOL_BIS_UBL_INVOICE"
            assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
            assert trace.processing_status is ProcessingStatus.COMPLETED
            assert trace.validation_level is ValidationLevel.SEMANTIC_RULES
            assert trace.compliance_status is ComplianceStatus.COMPLIANT and report["code_statut"] == 250
            assert trace.xsd_status is XsdStatus.PASSED and trace.xsd_used == "UBL-Invoice-2.1.xsd"
            assert trace.parser_used == "ubl_invoice_en16931" and trace.model_type == "UblInvoice"
            assert trace.ruleset_resolution.executable_rulesets == composition
            assert trace.rule_result.executed_rulesets == composition == trace.ruleset_used
            assert trace.rule_result.errors == ()
            assert report["profil"] == "PEPPOL_BIS_UBL_INVOICE" and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
            assert report["sources_validation"] == {
                "xsd": "UBL-Invoice-2.1.xsd",
                "regles_metier": "Rulesets exécutés : EN16931_CORE_INVOICE, PEPPOL_BIS_INVOICE"}
            assert report["erreurs"] == []
        else:
            assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
            assert trace.ruleset_used == () and report["code_statut"] == 251
            assert trace.detection.resolved_profile_id is None
            assert trace.profile is None and trace.profile_source == validator.PROFILE_SOURCE_NONE
            assert trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
            assert trace.validation_level is ValidationLevel.DETECTION_ONLY
            assert trace.xsd_status is XsdStatus.NOT_RUN and trace.xsd_used is None
            assert report["profil"] == "INCONNU"
            assert report["xsd_used"] is None and report["sources_validation"] == {}
            assert [e["code"] for e in report["erreurs"]] == [trace.detection.reason.value]
    # Schéma exécuté pour les deux documents reconnus seulement : jamais le XSD AIFE.
    assert spies.count("validate_xsd") == len(recognised) == 2
    assert all(Path(kwargs["xsd_path"]).name == "UBL-Invoice-2.1.xsd" for kwargs in spies.xsd_kwargs)
    assert all(Path(kwargs["xsd_path"]) != XSD_EXPECTED for kwargs in spies.xsd_kwargs)
    # Parser AIFE jamais appelé. R16-b : une résolution de rulesets et un dispatch par document reconnu ;
    # chaque règle de la facture EN 16931 et chaque règle Peppol une fois par document reconnu ; aucune
    # règle AIFE, aucune règle de l'avoir (avant : aucune résolution, aucun dispatch, aucune règle).
    assert spies.count("parse_ubl") == 0
    assert spies.count("resolve_parser") == len(recognised) == spies.count("resolve_rulesets")
    assert spies.count("dispatch_rules") == len(recognised)
    counts = spies.rule_counts()
    # R18, lot 1 — attendu actualisé (avant : l'ensemble des liaisons s'arrêtait aux règles Peppol) : les sept
    # liaisons de la facture CII D16B existent et ne sont jamais appelées pour un document Peppol.
    # R20, lot 1 — attendu actualisé (avant : l'ensemble des liaisons s'arrêtait aux règles de la facture CII) : les dix
    # liaisons des règles Peppol de l'avoir existent et ne sont jamais appelées pour une facture Peppol.
    assert all(counts[rid] == 0 for rid in BASELINE_RULE_IDS + CREDITNOTE_RULE_IDS + CII_INVOICE_RULE_IDS
               + PEPPOL_CREDITNOTE_RULE_IDS)
    assert all(counts[rid] == len(recognised) for rid in EN16931_INVOICE_RULE_IDS + PEPPOL_INVOICE_RULE_IDS)
    assert set(counts) == set(BASELINE_RULE_IDS + CREDITNOTE_RULE_IDS + EN16931_INVOICE_RULE_IDS
                              + PEPPOL_INVOICE_RULE_IDS + CII_INVOICE_RULE_IDS + PEPPOL_CREDITNOTE_RULE_IDS)
    assert spies.count("resolve_schema") == len(PEPPOL_FILES)


@pytest.mark.parametrize("path, syntax, document_type, expected_format", [
    (FIXTURE_INVOICE_UNKNOWN, SyntaxType.UBL, DocumentType.INVOICE, "UBL 2.1"),
    (FIXTURE_CREDITNOTE_UNKNOWN, SyntaxType.UBL, DocumentType.CREDIT_NOTE, "UBL 2.1"),
    (FIXTURE_CII, SyntaxType.CII, DocumentType.INVOICE, "CII D22B"),
    (FIXTURE_UNKNOWN, SyntaxType.UNKNOWN, DocumentType.UNKNOWN, "UNKNOWN"),
], ids=["ubl_invoice_generic", "ubl_creditnote", "cii", "unknown_root"])
def test_unknown_routes_receive_no_xsd_parser_or_rules(monkeypatch, tmp_path, path, syntax, document_type,
                                                      expected_format):
    spies = _Spies(monkeypatch)
    result = validate_document(str(path), output_dir=str(tmp_path))
    trace = result.trace
    assert trace.detection.syntax is syntax and trace.detection.document_type is document_type
    assert trace.detection.resolved_profile_id is None
    assert trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    expected_level = (ValidationLevel.DETECTION_ONLY if syntax is not SyntaxType.UNKNOWN
                      else ValidationLevel.NOT_STARTED)
    assert trace.validation_level is expected_level
    assert result.report["code_statut"] == 251 and result.report["profil"] == "INCONNU"
    assert result.report["format_detecte"] == expected_format
    assert result.report["xsd_used"] is None
    assert spies.count("validate_xsd") == 0 and spies.count("parse_ubl") == 0
    assert spies.count("dispatch_rules") == 0 and all(n == 0 for n in spies.rule_counts().values())


def test_real_detection_is_unknown_and_never_altered_by_the_legacy_service(tmp_path):
    # R15 : la détection complète attribue la facture AIFE au profil du noyau
    # EN 16931 (elle en porte le marqueur) ; le service historique ne la soumet
    # pas à cette reconnaissance : sa détection reste celle d'avant R15.
    assert detect_document(DATA_VALID).resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    real = _legacy_service_detection(DATA_VALID)
    assert real.resolved_profile_id is None
    assert real.syntax_version is SyntaxVersion.UNKNOWN
    assert real.reason is DetectionReason.UNKNOWN_PROFILE
    assert real.matched_markers == ()
    # Mode prudent sur une facture sans identification de profil : inchangé.
    unknown = detect_document(FIXTURE_INVOICE_UNKNOWN)
    assert unknown.resolved_profile_id is None and unknown.reason is DetectionReason.UNKNOWN_PROFILE
    prudent = validate_document(str(FIXTURE_INVOICE_UNKNOWN), output_dir=str(tmp_path))
    assert prudent.trace.detection == unknown and prudent.trace.resolution_input == unknown
    assert prudent.report["code_statut"] == 251
    legacy = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    # Les faits détectés sont conservés tels quels et sont la seule entrée de
    # résolution ; la cible explicite est tracée séparément.
    assert legacy.trace.detection == real
    assert legacy.trace.resolution_input is legacy.trace.detection
    assert legacy.trace.resolution_input.resolved_profile_id is None
    assert legacy.trace.resolution_input.syntax_version is SyntaxVersion.UNKNOWN
    assert legacy.trace.profile.profile_id == "AIFE_BASE_UBL_INVOICE"
    assert legacy.trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert legacy.trace.service_context is LEGACY_AIFE_BASE_INVOICE_SERVICE
    assert legacy.report["code_statut"] == 250


def test_ruleset_used_contains_only_executed_rulesets(monkeypatch, tmp_path):
    # Succès sans violation.
    ok = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                           service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert ok.trace.ruleset_used == (BASELINE,) and ok.report["nb_erreurs"] == 0
    # Échec XSD : résolu mais jamais exécuté.
    xsd = validate_document(str(DATA_XSD), output_dir=str(tmp_path),
                            service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert xsd.trace.ruleset_used == () and xsd.trace.ruleset_resolution is None
    # Unknown : rien de résolu, rien d'exécuté.
    # R15 : facture sans identification de profil (la facture AIFE est désormais
    # reconnue par le profil du noyau EN 16931 en détection automatique).
    unknown = validate_document(str(FIXTURE_INVOICE_UNKNOWN), output_dir=str(tmp_path))
    assert unknown.trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert unknown.trace.ruleset_used == () and unknown.trace.ruleset_resolution is None
    # Résolu (executable non vide) mais échec technique avant achèvement : non exécuté.
    spies = _Spies(monkeypatch, rule_overrides={"G6.25": lambda model: (_ for _ in ()).throw(RuntimeError("panne"))})
    failed = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert failed.trace.ruleset_resolution.executable_rulesets == (BASELINE,)
    assert failed.trace.ruleset_used == ()
    assert failed.trace.rule_result == EMPTY_RESULT
    assert failed.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert spies.rule_counts()["G6.25"] == 1
    # Implémentation absente : refus de configuration avant toute exécution.
    with pytest.raises(ValueError) as error:
        _synthetic_dispatch(_model(), _resolution(("A",)), {"A": _ruleset("A", ("ABSENTE",))}, {})
    assert str(error.value) == "IMPLEMENTATION_NOT_BOUND"


def test_single_canonical_orchestrator_entrypoint(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    calls = []
    real_validate_document = validator.validate_document

    def spy_validate_document(*args, **kwargs):
        calls.append((args, kwargs))
        return real_validate_document(*args, **kwargs)

    monkeypatch.setattr(validator, "validate_document", spy_validate_document)
    report = validate_invoice(str(DATA_VALID), output_dir=str(tmp_path))
    assert len(calls) == 1
    assert calls[0][0] == (str(DATA_VALID),)
    assert calls[0][1] == {"output_dir": str(tmp_path), "service_context": LEGACY_AIFE_BASE_INVOICE_SERVICE}
    assert report["code_statut"] == 250
    for step in ("check_file", "inspect_document", "resolve_profile", "resolve_schema", "validate_xsd",
                 "resolve_parser", "parse_ubl", "resolve_rulesets", "dispatch_rules", "generate_report"):
        assert spies.count(step) == 1, step
    assert spies.rule_counts() == expected_rule_counts(1)
    # Aucun alias mort : le validator n'importe plus parse_ubl ni validate_rules ;
    # une seule écriture de rapport dans le module.
    source = Path(validator.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_names = {alias.asname or alias.name for node in ast.walk(tree)
                      if isinstance(node, ast.ImportFrom) for alias in node.names}
    assert "parse_ubl" not in imported_names and "validate_rules" not in imported_names
    report_calls = [node for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "generate_report"]
    assert len(report_calls) == 1
    dispatch_calls = [node for node in ast.walk(tree)
                      if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                      and node.func.id == "dispatch_rules"]
    assert len(dispatch_calls) == 1 and len(dispatch_calls[0].args) == 2 and not dispatch_calls[0].keywords
    assert not hasattr(validator, "validate_rules") and not hasattr(validator, "parse_ubl")


def test_technical_failure_parser_exception(monkeypatch, tmp_path):
    """Parser en exception après XSD réussi : message legacy conservé, cause tracée."""
    boom = RuntimeError("erreur test")
    spies = _Spies(monkeypatch, parser_side_effect=lambda path: (_ for _ in ()).throw(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    report, trace = result.report, result.trace
    assert spies.count("parse_ubl") == 1 and spies.count("dispatch_rules") == 0
    assert all(n == 0 for n in spies.rule_counts().values())
    assert report["code_statut"] == 251 and report["erreurs"][0]["code"] == "IRR_TYPE"
    assert report["erreurs"][0]["message"] == "Erreur de parsing UBL : erreur test"
    assert report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.XSD_ONLY
    assert trace.xsd_status is XsdStatus.PASSED and trace.parser_used is None
    assert trace.technical_failure.step == "parse" and trace.technical_failure.cause is boom
    assert trace.ruleset_used == ()


def test_technical_failure_report(monkeypatch, tmp_path):
    """Règle en exception : état technique contrôlé, pas de violation factice,
    cause conservée, aucun chemin interne publié, modèle non muté."""
    panne = RuntimeError("panne G1.07 C:/chemin/prive")
    seen = {}

    def failing_rule(model):
        seen["model"] = model
        seen["snapshot"] = copy.deepcopy(model)
        raise panne

    spies = _Spies(monkeypatch, rule_overrides={"G1.07": failing_rule})
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    report, trace = result.report, result.trace
    assert spies.rule_counts()["G1.07"] == 1 and spies.rule_counts()["G6.25"] == 0
    assert [e["code"] for e in report["erreurs"]] == ["TECHNICAL_FAILURE"]
    assert "REJ_SEMAN" not in [e["code"] for e in report["erreurs"]]
    message = report["erreurs"][0]["message"]
    assert "dispatch_rules" in message and "G1.07" in message and "RuntimeError" in message
    assert "chemin/prive" not in message and "Users" not in message and ":/" not in message
    assert report["code_statut"] == 251 and report["profil"] == "INCONNU"
    assert report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.validation_level is ValidationLevel.PARSED
    assert trace.technical_failure.cause is panne
    assert trace.technical_failure.implementation_id == "G1.07" and trace.technical_failure.ruleset_id == BASELINE
    assert trace.rule_result == EMPTY_RESULT and trace.ruleset_used == ()
    assert seen["model"] == seen["snapshot"]
    assert isinstance(seen["model"], Invoice)


def test_technical_failure_xsd_exception(monkeypatch, tmp_path):
    """XSD en exception : aucun XSD annoncé, ni parser ni règle."""
    xsd_boom = RuntimeError("xsd panne")
    spies = _Spies(monkeypatch)
    monkeypatch.setattr(validator, "validate_xsd", lambda *a, **k: (_ for _ in ()).throw(xsd_boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert spies.count("parse_ubl") == 0 and spies.count("dispatch_rules") == 0
    assert result.report["xsd_used"] is None and result.report["sources_validation"] == {}
    assert [e["code"] for e in result.report["erreurs"]] == ["TECHNICAL_FAILURE"]
    assert result.trace.xsd_status is XsdStatus.NOT_RUN
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.technical_failure.cause is xsd_boom and result.trace.technical_failure.step == "validate_xsd"


# ============================================================
# Scénarios synthétiques positifs (séparés de la preuve de détection réelle)
# ============================================================

def _real_profiles():
    return {p.profile_id: p for p in list_profiles()}


def test_full_like_profile_detected_never_receives_base_bundle(monkeypatch, tmp_path):
    """Profil synthétique de type AIFE FULL résolu par marqueur synthétique :
    XSD et parser s'exécutent, mais aucun de ses rulesets n'est exécutable →
    aucune règle, jamais le bundle BASE. R16-a : EN16931_CORE_INVOICE est
    désormais implémenté pour la facture EN 16931 (parser et modèle propres) ;
    il est incompatible avec ce profil, le parser historique et le modèle
    Invoice : le refus est RULESET_INCOMPATIBLE (avant : RULESET_NOT_IMPLEMENTED).
    AIFE_FULL_INVOICE reste non implémenté. Aucun profil réel n'est activé
    (registry injecté)."""
    synth = _synthetic_profile(
        "SYNTH_AIFE_FULL_UBL_INVOICE",
        declared_rulesets=("EN16931_CORE_INVOICE", "AIFE_FULL_INVOICE"),
        required_marker_ids=("SYNTH_CID",), detection_markers=(SYNTH_MARKER,),
    )
    registry = dict(_real_profiles())
    registry[synth.profile_id] = synth
    _synthetic_observation(monkeypatch)
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    trace = result.trace
    assert trace.detection.resolved_profile_id == synth.profile_id
    assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    assert trace.xsd_status is XsdStatus.PASSED and spies.count("parse_ubl") == 1
    assert trace.ruleset_resolution.declared_rulesets == ("EN16931_CORE_INVOICE", "AIFE_FULL_INVOICE")
    assert trace.ruleset_resolution.executable_rulesets == ()
    assert trace.ruleset_resolution.reason is ResolutionReason.RULESET_INCOMPATIBLE
    assert spies.count("dispatch_rules") == 0 and all(n == 0 for n in spies.rule_counts().values())
    assert trace.ruleset_used == ()
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.PARSED
    assert result.report["code_statut"] == 251
    assert [e["code"] for e in result.report["erreurs"]] == ["RULESET_INCOMPATIBLE"]
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert result.report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}


def test_legacy_service_never_overrides_a_positively_detected_other_profile(monkeypatch, tmp_path):
    """Cible explicite AIFE + autre profil positivement résolu par R5 : la cible
    reste demandée (aucun fallback AUTO), la détection reste inchangée et R6
    refuse le conflit avec la détection réelle + la cible séparée."""
    synth = _synthetic_profile(
        "SYNTH_PEPPOL_LIKE_UBL_INVOICE",
        declared_rulesets=("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"),
        required_marker_ids=("SYNTH_CID",), detection_markers=(SYNTH_MARKER,),
    )
    registry = dict(_real_profiles())
    registry[synth.profile_id] = synth
    _synthetic_observation(monkeypatch)
    spies = _Spies(monkeypatch)
    args = _ResolverArgs(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry,
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    trace = result.trace
    # Cible explicite conservée, détection réelle inchangée (conflit connu).
    assert trace.service_context is LEGACY_AIFE_BASE_INVOICE_SERVICE
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.profile.profile_id == "AIFE_BASE_UBL_INVOICE"
    assert trace.detection.resolved_profile_id == synth.profile_id
    assert trace.resolution_input is trace.detection
    # R6 reçoit la détection réelle (identité) et la cible séparée ; il refuse.
    (schema_args, schema_kwargs), = args.calls["resolve_schema"]
    assert schema_args[0] is trace.detection
    assert schema_kwargs["resolution_context"] is LEGACY_AIFE_BASE_INVOICE_SERVICE
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    # Refus contrôlé : aucun XSD, parser, R8 ni dispatcher.
    assert spies.count("validate_xsd") == 0 and spies.count("resolve_parser") == 0
    assert spies.count("parse_ubl") == 0 and spies.count("resolve_rulesets") == 0
    assert spies.count("dispatch_rules") == 0 and all(n == 0 for n in spies.rule_counts().values())
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.DETECTION_ONLY
    assert trace.xsd_status is XsdStatus.NOT_RUN and trace.ruleset_used == ()
    # Projection R10 : refus UNSUPPORTED_PROFILE → libellé legacy "UNSUPPORTED" (§9.7).
    assert result.report["code_statut"] == 251 and result.report["profil"] == "UNSUPPORTED"
    assert [e["code"] for e in result.report["erreurs"]] == ["UNSUPPORTED_PROFILE"]
    assert result.report["xsd_used"] is None and result.report["sources_validation"] == {}


def test_legacy_service_with_known_incompatible_version_is_refused_by_r6(monkeypatch, tmp_path):
    """XML / UBL / INVOICE + cible AIFE + version observée connue et
    incompatible + profil None : refus contrôlé par R6 (aucune exception),
    aucun XSD/parser/règles/dispatcher."""
    _synthetic_observation(monkeypatch, customization=None, version=SyntaxVersion.CII_D16B)
    spies = _Spies(monkeypatch)
    args = _ResolverArgs(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    trace = result.trace
    assert trace.detection.syntax is SyntaxType.UBL and trace.detection.document_type is DocumentType.INVOICE
    assert trace.detection.syntax_version is SyntaxVersion.CII_D16B
    assert trace.detection.resolved_profile_id is None
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.resolution_input is trace.detection
    (schema_args, schema_kwargs), = args.calls["resolve_schema"]
    assert schema_args[0] is trace.detection
    assert schema_kwargs["resolution_context"] is LEGACY_AIFE_BASE_INVOICE_SERVICE
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert spies.count("validate_xsd") == 0 and spies.count("parse_ubl") == 0
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.technical_failure is None
    assert result.report["code_statut"] == 251 and result.report["xsd_used"] is None


def test_validator_has_no_auto_fallback_under_explicit_target():
    source = Path(validator.__file__).read_text(encoding="utf-8")
    assert "SERVICE_CONTEXT_NOT_APPLICABLE" not in source
    code_lines = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
    # Dans la branche service, aucune affectation de PROFILE_SOURCE_DETECTION.
    service_branch = code_lines.split("service_profile = profiles_by_id.get(service_context.profile_id)")[1]
    service_branch = service_branch.split("trace.profile = profile")[0]
    assert "PROFILE_SOURCE_DETECTION" not in service_branch
    assert "PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT" in service_branch


def test_xsd_only_profile_stops_after_xsd_without_parser_or_rules(monkeypatch, tmp_path):
    """Fallback générique synthétique activé (XSD_ONLY) : la réussite XSD ne
    vaut pas conformité, aucun parser ni ruleset n'est imposé, EN16931 jamais
    appliqué automatiquement."""
    generic = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=(), max_validation_level=ValidationLevel.XSD_ONLY,
        normative_source_refs=(),
    )
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = generic
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    trace = result.trace
    assert trace.detection.resolved_profile_id == "UBL_GENERIC_INVOICE"
    assert trace.xsd_status is XsdStatus.PASSED and spies.count("validate_xsd") == 1
    assert spies.count("resolve_parser") == 0 and spies.count("parse_ubl") == 0
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.XSD_ONLY
    assert trace.stop_reason == validator.STOP_MAX_VALIDATION_LEVEL_REACHED
    assert result.report["code_statut"] == 251
    assert [e["code"] for e in result.report["erreurs"]] == [validator.STOP_MAX_VALIDATION_LEVEL_REACHED]
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"


def test_technical_misuse_of_service_context_raises():
    with pytest.raises(ValueError) as error:
        validate_document(str(DATA_VALID), service_context="AIFE_BASE_UBL_INVOICE")  # type: ignore[arg-type]
    assert str(error.value) == "SERVICE_CONTEXT_INVALID"
    with pytest.raises(ValueError):
        ValidationTargetContext(profile_id="")
    with pytest.raises(ValueError) as unknown:
        validate_document(str(DATA_VALID), service_context=ValidationTargetContext("SYNTH_ABSENT"))
    assert str(unknown.value) == "SERVICE_CONTEXT_PROFILE_UNKNOWN"
    assert LEGACY_AIFE_BASE_INVOICE_SERVICE == ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")


# ============================================================
# Oracle V3 et sécurité
# ============================================================

def test_v3_oracle_is_preserved_by_the_legacy_facade(tmp_path, monkeypatch):
    oracle = json.loads(ORACLE_PATH.read_text(encoding="utf-8"))
    assert oracle["captured_from_commit"] == "4bc101aaa2ae565fe379b64b9b7ae010e5ca1455"
    assert len(oracle["cases"]) == 36
    # Horloge figée à la date de capture de l'oracle (2026-09-19) : le message
    # historique de G1.07 embarque `date.today()` ; il est comparé exactement,
    # sans normalisation, avec la même date que lors de la capture.
    import datetime as _datetime
    from rules import business_rules as _business_rules

    class _FrozenDate(_datetime.date):
        @classmethod
        def today(cls):
            return cls(2026, 9, 19)

    monkeypatch.setattr(_business_rules, "date", _FrozenDate)
    assert any("(2026-09-19)" in e["message"] for c in oracle["cases"] for e in c["report"]["erreurs"]
               if e.get("regle") == "G1.07")
    for case in oracle["cases"]:
        path = PROJECT_ROOT / case["input_path"]
        if case["input_sha256"] is not None:
            assert hashlib.sha256(path.read_bytes()).hexdigest() == case["input_sha256"], case["case_id"]
            target = str(path)
        else:
            assert not path.exists()
            target = case["input_path"]
        if case["mock"] is None:
            report = validate_invoice(target, output_dir=str(tmp_path))
        else:
            assert case["mock"]["v3_patch_target"] == "pipeline.validator.parse_ubl"
            with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: MagicMock(side_effect=RuntimeError("erreur test"))}):
                report = validate_invoice(target, output_dir=str(tmp_path))
        # Migration R10 : snapshot V3 identique hors champs additifs autorisés.
        # Projection legacy (13 clés, valeurs et ordre relatif) strictement
        # identique à l'oracle ; les seules clés supplémentaires (hors
        # `_filepath`, mémoire seulement) sont les champs additifs R10.
        legacy_keys = list(case["report"].keys())
        legacy_projection = {key: report[key] for key in legacy_keys}
        # Correctif A2 (« service historique et facture Peppol reconnue », contrat R9, décision du 20/11/2026) — attendu
        # actualisé pour les deux entrées de la liste fermée R9_SUPERSEDED_CASES (avant : rapport V3 de l'oracle,
        # schéma AIFE appliqué, 19 erreurs IRR_SYNTAX) : refus contrôlé, attendu écrit à la main dans
        # tests/test_report_v3_snapshot.py. L'oracle n'est ni modifié ni régénéré ; les 34 autres cas lui
        # restent comparés.
        from tests.test_report_v3_snapshot import R9_REFUSAL_REPORT, R9_SUPERSEDED_CASES
        expected = R9_REFUSAL_REPORT if case["case_id"] in R9_SUPERSEDED_CASES else case["report"]
        assert _normalize(legacy_projection) == expected, case["case_id"]
        public_keys = [key for key in report if key != "_filepath"]
        # Ordre relatif des clés legacy conservé ; ensemble public = legacy ∪ 11
        # clés additives R10 (aucune position absolue imposée aux nouvelles clés).
        assert [key for key in public_keys if key in legacy_keys] == legacy_keys, case["case_id"]
        assert set(public_keys) == set(legacy_keys) | {
            "container_format", "syntax", "syntax_version", "profile_id", "profile_status",
            "max_validation_level", "validation_level", "xsd_status", "ruleset_used",
            "processing_status", "compliance_status",
        }, case["case_id"]


def test_dtd_xxe_rejected_before_any_step_without_network(monkeypatch, tmp_path):
    def no_socket(*args, **kwargs):
        raise AssertionError("accès réseau interdit")
    monkeypatch.setattr(socket, "socket", no_socket)
    monkeypatch.setattr(socket, "create_connection", no_socket)
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY xxe SYSTEM "http://169.254.169.254/latest/meta-data/">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&xxe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    path = tmp_path / "xxe.xml"
    path.write_text(content, encoding="utf-8")
    spies = _Spies(monkeypatch)
    for context in (None, LEGACY_AIFE_BASE_INVOICE_SERVICE):
        result = validate_document(str(path), output_dir=str(tmp_path), service_context=context)
        assert result.report["code_statut"] == 251
        assert [e["code"] for e in result.report["erreurs"]] == ["IRR_XML_MALFORMED"]
        assert result.trace.processing_status is ProcessingStatus.INPUT_REJECTED
        assert result.trace.validation_level is ValidationLevel.NOT_STARTED
        assert result.trace.executed_steps == ["check_file", "generate_report"]
    assert spies.count("inspect_document") == 0 and spies.count("validate_xsd") == 0
    assert spies.count("parse_ubl") == 0 and spies.count("dispatch_rules") == 0


def test_validator_module_has_no_forbidden_dependencies():
    source = Path(validator.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not (imported & {"parsers", "parsers.ubl_parser", "pipeline.rules_validator.validate_rules",
                            "rules.business_rules", "socket", "urllib", "importlib", "requests"})
    assert "pipeline.rules_validator" in imported  # adaptation legacy RulesValidationResult seulement
    code_lines = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
    assert "validate_rules(" not in code_lines and "parse_ubl(" not in code_lines
    assert "schema_used" not in source and "Schematron" not in code_lines


# ============================================================
# Correctif contractuel A — cible explicite sans DetectionResult fabriquée
# ============================================================

class _ResolverArgs:
    """Capture les arguments réellement reçus par les resolvers (comportement réel conservé)."""

    def __init__(self, monkeypatch):
        self.calls = {}

        def wrap(name, real):
            def spy(*args, **kwargs):
                self.calls.setdefault(name, []).append((args, kwargs))
                return real(*args, **kwargs)
            return spy

        monkeypatch.setattr(validator, "resolve_schema", wrap("resolve_schema", validator.resolve_schema))
        monkeypatch.setattr(validator, "resolve_parser", wrap("resolve_parser", validator.resolve_parser))
        monkeypatch.setattr(validator, "resolve_rulesets", wrap("resolve_rulesets", validator.resolve_rulesets))


def test_legacy_service_passes_real_detection_and_explicit_target_to_resolvers(monkeypatch, tmp_path):
    args = _ResolverArgs(monkeypatch)
    real = _legacy_service_detection(DATA_VALID)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert result.report["code_statut"] == 250
    detection = result.trace.detection
    assert detection == real and result.trace.resolution_input is detection
    # R6 : DetectionResult réelle (identité) + cible séparée.
    (schema_args, schema_kwargs), = args.calls["resolve_schema"]
    assert schema_args[0] is detection
    assert schema_kwargs["resolution_context"] is LEGACY_AIFE_BASE_INVOICE_SERVICE
    # R7 : capacités du schéma/cible résolu (version du registry). R15 : le profil
    # sélectionné par R6 est transmis en plus (profile_id) ; le service historique
    # garde le parser de son tuple (ubl_invoice).
    (_, parser_kwargs), = args.calls["resolve_parser"]
    assert parser_kwargs == {"syntax": SyntaxType.UBL, "syntax_version": SyntaxVersion.UBL_2_1,
                             "document_type": DocumentType.INVOICE,
                             "profile_id": "AIFE_BASE_UBL_INVOICE"}
    assert result.trace.parser_resolution.parser_id == "ubl_invoice"
    assert result.trace.parser_used == "ubl_invoice"
    assert result.trace.schema_resolution.syntax_version is SyntaxVersion.UBL_2_1
    # R8 : DetectionResult réelle (identité) + cible séparée.
    (_, ruleset_kwargs), = args.calls["resolve_rulesets"]
    assert ruleset_kwargs["detection"] is detection
    assert ruleset_kwargs["resolution_context"] is LEGACY_AIFE_BASE_INVOICE_SERVICE
    assert ruleset_kwargs["profile"].profile_id == "AIFE_BASE_UBL_INVOICE"
    # Aucun résultat de détection n'a été reconstruit : profil None, version UNKNOWN conservés.
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    assert result.trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert result.trace.ruleset_used == (BASELINE,)


def test_prudent_mode_passes_no_target_and_stays_unknown(monkeypatch, tmp_path):
    args = _ResolverArgs(monkeypatch)
    result = validate_document(str(FIXTURE_INVOICE_UNKNOWN), output_dir=str(tmp_path))
    (schema_args, schema_kwargs), = args.calls["resolve_schema"]
    assert schema_args[0] is result.trace.detection
    assert schema_kwargs["resolution_context"] is None
    assert "resolve_parser" not in args.calls and "resolve_rulesets" not in args.calls
    assert result.trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert result.report["code_statut"] == 251 and result.report["xsd_used"] is None


def test_validator_production_never_rebuilds_a_detection_result():
    source = Path(validator.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_names = {alias.asname or alias.name for node in ast.walk(tree)
                      if isinstance(node, ast.ImportFrom) for alias in node.names}
    assert "replace" not in imported_names and "LegacyServiceContext" not in source
    constructed = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                   and isinstance(node.func, ast.Name) and node.func.id in {"replace", "DetectionResult"}]
    assert constructed == []
    assert "ValidationTargetContext" in imported_names
    # La compatibilité cible/détection est jugée par R6 (autorité du refus), pas par le validator.
    assert "is_target_compatible" not in source


# ============================================================
# Correctif B — plafond max_validation_level réellement respecté
# ============================================================

def _generic_fallback_registry(level, declared=()):
    """Registry injecté : fallback UBL_GENERIC_INVOICE synthétique activé au plafond
    demandé (schéma réel AIFE) ; aucun profil réel n'est activé."""
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=declared, max_validation_level=level,
        normative_source_refs=(),
    )
    return registry


@pytest.mark.parametrize("level", [ValidationLevel.NOT_STARTED, ValidationLevel.DETECTION_ONLY],
                         ids=["not_started", "detection_only"])
def test_levels_without_xsd_never_run_xsd_parser_or_rules(monkeypatch, tmp_path, level):
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               registry=_generic_fallback_registry(level))
    trace = result.trace
    assert trace.profile.profile_id == "UBL_GENERIC_INVOICE"
    assert spies.count("resolve_schema") == 0 and spies.count("validate_xsd") == 0
    assert spies.count("parse_ubl") == 0 and spies.count("resolve_rulesets") == 0
    assert spies.count("dispatch_rules") == 0 and all(n == 0 for n in spies.rule_counts().values())
    assert trace.xsd_status is XsdStatus.NOT_RUN and trace.xsd_used is None
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.DETECTION_ONLY  # détection réellement effectuée
    assert trace.stop_reason == validator.STOP_MAX_VALIDATION_LEVEL_REACHED
    assert result.report["code_statut"] == 251 and result.report["xsd_used"] is None
    assert result.report["sources_validation"] == {}
    assert trace.executed_steps == ["check_file", "detect_document", "generate_report"]


def test_parsed_level_stops_after_parser_even_with_compatible_ruleset(monkeypatch, tmp_path):
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch)
    # Ruleset synthétique compatible avec le fallback (registry de résolution
    # injecté) : même disponible, il ne doit être ni résolu ni dispatché.
    rulesets = {r.ruleset_id: r for r in list_rulesets()}
    rulesets[BASELINE] = replace(rulesets[BASELINE], compatible_profile_ids=("UBL_GENERIC_INVOICE",))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               registry=_generic_fallback_registry(ValidationLevel.PARSED, (BASELINE,)),
                               ruleset_registry=rulesets)
    trace = result.trace
    assert trace.xsd_status is XsdStatus.PASSED and spies.count("parse_ubl") == 1
    assert trace.parser_used == PARSER_ID_UBL_INVOICE and trace.model_type == "Invoice"
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert all(n == 0 for n in spies.rule_counts().values())
    assert trace.ruleset_resolution is None and trace.ruleset_used == ()
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.PARSED
    assert trace.stop_reason == validator.STOP_MAX_VALIDATION_LEVEL_REACHED
    assert result.report["code_statut"] == 251
    assert [e["code"] for e in result.report["erreurs"]] == [validator.STOP_MAX_VALIDATION_LEVEL_REACHED]
    assert "RULESET_NOT_IMPLEMENTED" not in [e["code"] for e in result.report["erreurs"]]
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"


def test_parsed_level_without_ruleset_is_not_a_false_unsupported(monkeypatch, tmp_path):
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               registry=_generic_fallback_registry(ValidationLevel.PARSED))
    assert spies.count("parse_ubl") == 1 and spies.count("resolve_rulesets") == 0
    assert result.trace.processing_status is ProcessingStatus.COMPLETED
    assert result.trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert result.trace.validation_level is ValidationLevel.PARSED
    assert result.report["code_statut"] == 251


def test_full_pipeline_baseline_level_is_preserved(tmp_path):
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert result.trace.validation_level is ValidationLevel.FULL_PIPELINE
    assert result.trace.ruleset_used == (BASELINE,) and result.report["code_statut"] == 250


# ============================================================
# Correctif C — frontières techniques contrôlées
# ============================================================

def _raise(exc):
    def _inner(*args, **kwargs):
        raise exc
    return _inner


def _assert_technical_report(result, *, cause, step, level, xsd_status, xsd_used):
    trace, report = result.trace, result.report
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is level
    assert trace.technical_failure.cause is cause and trace.technical_failure.step == step
    assert trace.xsd_status is xsd_status and trace.xsd_used == xsd_used
    assert trace.ruleset_used == ()
    assert report["code_statut"] == 251
    assert [e["code"] for e in report["erreurs"]] == ["TECHNICAL_FAILURE"]
    # Contenu public (hors `_filepath`, mémoire seulement) et JSON réellement écrit :
    # aucun chemin ni str(exception).
    public = json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
    written = Path(report["_filepath"]).read_text(encoding="utf-8")
    for text in (public, written):
        assert "prive" not in text and "Users" not in text and ":/" not in text and "_filepath" not in text
    assert step in report["erreurs"][0]["message"]
    assert report["xsd_used"] == xsd_used


def test_inventory_permission_error_is_a_controlled_technical_failure(monkeypatch, tmp_path):
    boom = PermissionError("acces refuse C:/prive/resources_inventory.csv")
    spies = _Spies(monkeypatch)
    monkeypatch.setattr(validator, "load_resource_inventory", _raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    _assert_technical_report(result, cause=boom, step="load_resource_inventory",
                             level=ValidationLevel.DETECTION_ONLY, xsd_status=XsdStatus.NOT_RUN, xsd_used=None)
    assert spies.count("resolve_schema") == 0 and spies.count("validate_xsd") == 0
    assert spies.count("parse_ubl") == 0 and spies.count("dispatch_rules") == 0
    assert result.report["sources_validation"] == {}


def test_resolver_exceptions_are_controlled_technical_failures(monkeypatch, tmp_path):
    # R6 en exception : avant XSD.
    boom = RuntimeError("panne resolve_schema C:/prive/x")
    spies = _Spies(monkeypatch)
    monkeypatch.setattr(validator, "resolve_schema", _raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    _assert_technical_report(result, cause=boom, step="resolve_schema",
                             level=ValidationLevel.DETECTION_ONLY, xsd_status=XsdStatus.NOT_RUN, xsd_used=None)
    assert spies.count("validate_xsd") == 0 and spies.count("parse_ubl") == 0
    monkeypatch.undo()

    # R7 en exception : XSD reste PASSED, aucun parser ni règle.
    boom = RuntimeError("panne resolve_parser C:/prive/y")
    spies = _Spies(monkeypatch)
    monkeypatch.setattr(validator, "resolve_parser", _raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    _assert_technical_report(result, cause=boom, step="resolve_parser", level=ValidationLevel.XSD_ONLY,
                             xsd_status=XsdStatus.PASSED, xsd_used="F1BASE_UBL-invoice-2.1.xsd")
    assert spies.count("validate_xsd") == 1 and spies.count("parse_ubl") == 0
    assert spies.count("dispatch_rules") == 0
    assert result.report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    monkeypatch.undo()

    # R8 en exception : parsing achevé, aucun dispatch.
    boom = RuntimeError("panne resolve_rulesets C:/prive/z")
    spies = _Spies(monkeypatch)
    monkeypatch.setattr(validator, "resolve_rulesets", _raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    _assert_technical_report(result, cause=boom, step="resolve_rulesets", level=ValidationLevel.PARSED,
                             xsd_status=XsdStatus.PASSED, xsd_used="F1BASE_UBL-invoice-2.1.xsd")
    assert spies.count("parse_ubl") == 1 and spies.count("dispatch_rules") == 0
    assert all(n == 0 for n in spies.rule_counts().values())


def test_prudent_parser_exception_never_publishes_str_of_exception(monkeypatch, tmp_path):
    """Mode prudent (cible non legacy) : le message historique n'est pas dû ;
    la forme contrôlée de _technical_failure est utilisée, sans chemin."""
    _synthetic_observation(monkeypatch, customization=None)
    boom = RuntimeError("panne parser C:/Users/prive/secret.xml")
    spies = _Spies(monkeypatch, parser_side_effect=_raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               registry=_generic_fallback_registry(ValidationLevel.FULL_PIPELINE))
    assert result.trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    _assert_technical_report(result, cause=boom, step="parse", level=ValidationLevel.XSD_ONLY,
                             xsd_status=XsdStatus.PASSED, xsd_used="F1BASE_UBL-invoice-2.1.xsd")
    assert "secret.xml" not in json.dumps(result.report, ensure_ascii=False)
    assert "Erreur de parsing UBL" not in result.report["erreurs"][0]["message"]
    assert spies.count("parse_ubl") == 1 and spies.count("dispatch_rules") == 0


def test_legacy_parser_exception_keeps_exact_historical_message(monkeypatch, tmp_path):
    """Service legacy uniquement : message historique exact exigé par l'oracle V3
    (limite connue : str(e) publié), cause conservée dans la trace."""
    boom = RuntimeError("erreur test")
    _Spies(monkeypatch, parser_side_effect=_raise(boom))
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert result.report["erreurs"][0]["code"] == "IRR_TYPE"
    assert result.report["erreurs"][0]["message"] == "Erreur de parsing UBL : erreur test"
    assert result.trace.technical_failure.cause is boom
    oracle = json.loads(ORACLE_PATH.read_text(encoding="utf-8"))
    case = next(c for c in oracle["cases"] if c["case_id"] == "mocked_parser_failure_after_xsd")
    # Migration R10 : projection legacy == oracle V3 ; champs additifs R10 fidèles
    # à l'exécution (échec parser après XSD réussi).
    legacy_projection = {key: result.report[key] for key in case["report"].keys()}
    assert _normalize(legacy_projection) == case["report"]
    assert result.report["code_statut"] == 251 and result.report["statut"] == "REJETEE"
    assert result.report["processing_status"] == "TECHNICAL_FAILURE"
    assert result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.report["xsd_status"] == "PASSED"
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert result.report["validation_level"] == "XSD_ONLY"
    assert result.report["ruleset_used"] == []
    # Version publiée = version résolue par R6 (UBL_2_1), détection R5 inchangée (UNKNOWN).
    assert result.report["syntax_version"] == "UBL_2_1"
    assert result.trace.detection.syntax_version is SyntaxVersion.UNKNOWN
