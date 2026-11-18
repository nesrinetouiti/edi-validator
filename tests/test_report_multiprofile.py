# tests/test_report_multiprofile.py
# Tests R10 — métadonnées multiprofils additives du rapport (guide §1.6, §9.7,
# R10-G / R10-V4-CLOSURE G) : contexte d'exécution réellement raccordé depuis
# l'orchestrateur, nullabilité par chemin, valeurs dérivées de l'exécution
# réelle, projection legacy avec contexte, matrice des 11 chemins EDI,
# refus des traces invalides ou contradictoires (C1–C9, puis P1–P5 : plafond
# déclaré, faits de parser, plan de rulesets, défaillance technique, refus
# métier), sérialisation et JSON sur disque.
#
# Les scénarios synthétiques (profils/rulesets injectés, observation synthétique,
# XSD synthétique dans une racine temporaire) sont des fixtures de contrat
# clairement séparées de la détection réelle ; aucun profil réel n'est activé,
# aucun registry de production n'est modifié (contrôlé avant/après).

import copy
import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

import pipeline.validator as validator
import rules.dispatcher as dispatcher
from pipeline.input_handler import InputError
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_INVOICE
from pipeline.report_generator import MULTIPROFILE_KEYS, SOURCES_VALIDATION, generate_report
from pipeline.rules_validator import RulesValidationResult
from pipeline.validator import (
    LEGACY_AIFE_BASE_INVOICE_SERVICE,
    TechnicalFailure,
    validate_document,
    validate_invoice,
)
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DetectionResult,
    DocumentType,
    ParserResolution,
    ProcessingStatus,
    ProfileStatus,
    ResolutionReason,
    RulesetResolution,
    SchemaResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
)
from pipeline.xsd_validator import XsdError, XsdValidationResult
from profiles.registry import ResourceDescriptor, ResourceInventory, compute_sha256, list_profiles
from rules.dispatcher import RuleValidationResult
from rules.ruleset_registry import list_rulesets
from tests.test_multiprofile_pipeline import (
    BASELINE,
    SYNTH_MARKER,
    _Spies,
    _generic_fallback_registry,
    _raise,
    _refused as _refused_rulesets,
    _resolution as _ruleset_resolution,
    _synthetic_observation,
    _synthetic_profile,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_VALID = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
DATA_TVA = PROJECT_ROOT / "data" / "invalid" / "erreur_metier_tva.xml"
DATA_XSD = PROJECT_ROOT / "data" / "invalid" / "erreur_xsd.xml"
FIXTURES = PROJECT_ROOT / "tests" / "fixtures"
# R15 : la facture AIFE du projet (DATA_VALID) porte le marqueur exact du profil
# EN16931_CORE_UBL_INVOICE et est désormais reconnue en détection automatique.
# Les tests dont l'objet est « facture UBL dont le profil n'est pas reconnu »
# utilisent la même facture sans identification de profil.
INVOICE_UNKNOWN = FIXTURES / "invoice_ubl_sans_profil.xml"
LEGACY_XSD = "F1BASE_UBL-invoice-2.1.xsd"
LEGACY_KEYS = [
    "facture_id", "date_validation", "document_type", "format_detecte", "xsd_used", "profil",
    "statut", "code_statut", "nb_erreurs", "erreurs", "score_anomalie",
    "interpretation_anomalie", "sources_validation",
]
# Oracle littéral des clés additives R10 (jamais lu depuis la constante de production).
EXPECTED_R10_KEYS = [
    "container_format", "syntax", "syntax_version", "profile_id", "profile_status",
    "max_validation_level", "validation_level", "xsd_status", "ruleset_used",
    "processing_status", "compliance_status",
]
ENUM_VALUES = {
    "container_format": {"XML", "PDF_GENERIC", "PDF_WITH_EMBEDDED_CII", "FACTURX_PDF_A3", "IMAGE", "UNKNOWN", None},
    "syntax": {"UBL", "CII", "UNKNOWN", None},
    "syntax_version": {"UBL_2_1", "CII_D16B", "CII_D22B", "UNKNOWN", None},
    "profile_status": {"PLANNED", "PARTIALLY_SUPPORTED", "SUPPORTED", "UNSUPPORTED", None},
    "max_validation_level": {"NOT_STARTED", "DETECTION_ONLY", "XSD_ONLY", "PARSED", "SEMANTIC_RULES", "FULL_PIPELINE", None},
    "validation_level": {"NOT_STARTED", "DETECTION_ONLY", "XSD_ONLY", "PARSED", "SEMANTIC_RULES", "FULL_PIPELINE"},
    "xsd_status": {"NOT_RUN", "PASSED", "FAILED"},
    "processing_status": {"COMPLETED", "INPUT_REJECTED", "UNKNOWN_PROFILE", "UNSUPPORTED_PROFILE", "TECHNICAL_FAILURE"},
    "compliance_status": {"COMPLIANT", "NON_COMPLIANT", "NOT_EVALUATED"},
}
FORBIDDEN_KEYS = (
    "schema_used", "schema_ref", "target_profile_status", "xsd_path",
    "categorie_xsd", "expected_tag", "found_tag", "zone_metier",
    "confiance_recommandation", "priorite_xsd",
)


@pytest.fixture(autouse=True)
def _production_registries_untouched():
    """Les registries réels sont relevés avant chaque test et recomparés après."""
    profiles_before = list_profiles()
    rulesets_before = list_rulesets()
    yield
    assert list_profiles() == profiles_before
    assert list_rulesets() == rulesets_before


def _real_profiles():
    return {p.profile_id: p for p in list_profiles()}


def _assert_contract(report):
    """Ordre relatif des clés legacy conservé ; ensemble public = legacy ∪ 11
    clés additives ; `_filepath` mémoire seulement ; types/nullabilité ;
    cohérences legacy ↔ additives ; sérialisation JSON ; aucun chemin."""
    public_keys = [k for k in report if k != "_filepath"]
    assert [k for k in public_keys if k in LEGACY_KEYS] == LEGACY_KEYS
    assert set(public_keys) == set(LEGACY_KEYS) | set(EXPECTED_R10_KEYS)
    assert len(public_keys) == len(LEGACY_KEYS) + len(EXPECTED_R10_KEYS)
    for key, allowed in ENUM_VALUES.items():
        assert report[key] in allowed, (key, report[key])
        assert report[key] is None or isinstance(report[key], str)
    assert isinstance(report["ruleset_used"], list) and all(isinstance(r, str) and r for r in report["ruleset_used"])
    assert report["profile_id"] is None or isinstance(report["profile_id"], str)
    assert (report["profile_id"] is None) == (report["profile_status"] is None) == (report["max_validation_level"] is None)
    assert (report["xsd_status"] == "NOT_RUN") == (report["xsd_used"] is None)
    if report["xsd_used"] is not None:
        assert "/" not in report["xsd_used"] and "\\" not in report["xsd_used"]
        assert Path(report["xsd_used"]).name == report["xsd_used"]
    assert isinstance(report["sources_validation"], dict)
    assert ("xsd" in report["sources_validation"]) == (report["xsd_status"] != "NOT_RUN")
    assert ("regles_metier" in report["sources_validation"]) == bool(report["ruleset_used"])
    assert (report["code_statut"] == 250) == (report["statut"] == "ACCEPTEE")
    assert (report["code_statut"] == 251) == (report["statut"] == "REJETEE")
    assert report["nb_erreurs"] == len(report["erreurs"])
    if report["compliance_status"] == "COMPLIANT":
        assert report["processing_status"] == "COMPLETED" and report["xsd_status"] == "PASSED"
        assert report["ruleset_used"] and report["nb_erreurs"] == 0 and report["code_statut"] == 250
    else:
        # NOT_EVALUATED comme NON_COMPLIANT : toujours REJETEE/251 avec au moins une erreur.
        assert report["code_statut"] == 251 and report["nb_erreurs"] >= 1
    if report["compliance_status"] == "NOT_EVALUATED" and report["processing_status"] != "TECHNICAL_FAILURE":
        assert report["ruleset_used"] == []
    if report["processing_status"] != "COMPLETED":
        assert report["compliance_status"] == "NOT_EVALUATED"
    if report["processing_status"] == "INPUT_REJECTED":
        assert report["container_format"] is None and report["syntax"] is None
        assert report["syntax_version"] is None and report["profile_id"] is None
    public = {k: v for k, v in report.items() if k != "_filepath"}
    assert json.loads(json.dumps(public, ensure_ascii=False)) == public
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == public and list(written.keys()) == list(public.keys())
    text = json.dumps(public, ensure_ascii=False)
    assert not re.search(r"[A-Za-z]:[\\/]", text) and "Users" not in text
    for forbidden in FORBIDDEN_KEYS:
        assert forbidden not in public
    return public


def _additive(report):
    return {key: report[key] for key in EXPECTED_R10_KEYS}


class _RuleResult:
    def __init__(self, executed_rulesets):
        self.executed_rulesets = executed_rulesets


def _trace(**values):
    trace = validator.ExecutionTrace()
    for name, value in values.items():
        setattr(trace, name, value)
    return trace


def _detection(**overrides):
    values = {
        "container_format": ContainerFormat.XML, "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UNKNOWN, "document_type": DocumentType.INVOICE,
        "customization_id": None, "profile_id_value": None, "resolved_profile_id": None,
        "matched_markers": (), "reason": None,
    }
    values.update(overrides)
    return DetectionResult(**values)


def _refusal(code="UNKNOWN_PROFILE"):
    return InputError(code=code, message="Refus contrôlé (test).")


# ============================================================
# Contrat des clés
# ============================================================

def test_production_key_constant_matches_literal_oracle():
    # Ensemble exact et absence de doublons ; aucun ordre imposé aux clés additives.
    assert set(MULTIPROFILE_KEYS) == set(EXPECTED_R10_KEYS)
    assert len(MULTIPROFILE_KEYS) == len(set(MULTIPROFILE_KEYS)) == len(EXPECTED_R10_KEYS)
    assert not (set(EXPECTED_R10_KEYS) & set(LEGACY_KEYS))


# ============================================================
# Tests nommés du guide
# ============================================================

def test_unknown_not_evaluated(tmp_path):
    expectations = {
        # R15 : facture sans profil déclaré (la facture AIFE est désormais reconnue).
        INVOICE_UNKNOWN: ("XML", "UBL", "DETECTION_ONLY"),
        # R13 : avoir sans profil déclaré (creditnote_ubl.xml est désormais reconnu).
        FIXTURES / "creditnote_ubl_sans_profil.xml": ("XML", "UBL", "DETECTION_ONLY"),
        FIXTURES / "valid_cii.xml": ("XML", "CII", "DETECTION_ONLY"),
        FIXTURES / "unknown_format.xml": ("XML", "UNKNOWN", "NOT_STARTED"),
    }
    for path, (container, syntax, level) in expectations.items():
        result = validate_document(str(path), output_dir=str(tmp_path))
        report = _assert_contract(result.report)
        assert _additive(report) == {
            "container_format": container, "syntax": syntax, "syntax_version": "UNKNOWN",
            "profile_id": None, "profile_status": None, "max_validation_level": None,
            "validation_level": level, "xsd_status": "NOT_RUN", "ruleset_used": [],
            "processing_status": "UNKNOWN_PROFILE", "compliance_status": "NOT_EVALUATED",
        }, path.name
        assert report["profil"] == "INCONNU" and report["statut"] == "REJETEE" and report["code_statut"] == 251
        assert report["xsd_used"] is None and report["sources_validation"] == {}
        # profile_id n'est jamais déduit du champ legacy `profil`.
        assert report["profile_id"] is None


def test_ruleset_used_executed_only(monkeypatch, tmp_path):
    accepted = validate_invoice(str(DATA_VALID), output_dir=str(tmp_path))
    assert _assert_contract(accepted)["ruleset_used"] == [BASELINE]
    rejected = validate_invoice(str(DATA_TVA), output_dir=str(tmp_path))
    assert _assert_contract(rejected)["ruleset_used"] == [BASELINE]
    xsd_failed = validate_invoice(str(DATA_XSD), output_dir=str(tmp_path))
    assert _assert_contract(xsd_failed)["ruleset_used"] == []
    # R15 : facture sans identification de profil (la facture AIFE est désormais
    # reconnue par le profil du noyau EN 16931 en détection automatique).
    unknown = validate_document(str(INVOICE_UNKNOWN), output_dir=str(tmp_path))
    assert unknown.report["processing_status"] == "UNKNOWN_PROFILE"
    assert _assert_contract(unknown.report)["ruleset_used"] == []
    # Résolu mais jamais achevé (panne d'une règle) : jamais annoncé.
    _Spies(monkeypatch, rule_overrides={"G6.25": _raise(RuntimeError("panne"))})
    failed = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert failed.trace.ruleset_resolution.executable_rulesets == (BASELINE,)
    report = _assert_contract(failed.report)
    assert report["ruleset_used"] == [] and report["processing_status"] == "TECHNICAL_FAILURE"
    assert report["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}


def test_xsd_used_null_when_not_run(monkeypatch, tmp_path):
    # R15 : facture sans profil déclaré (aucun schéma sélectionné, XSD jamais lancé).
    for path in (INVOICE_UNKNOWN, FIXTURES / "unknown_format.xml", FIXTURES / "empty.xml"):
        report = _assert_contract(validate_document(str(path), output_dir=str(tmp_path)).report)
        assert report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN"
        assert report["sources_validation"] == {}
    # Plafond DETECTION_ONLY avec schéma réel disponible : XSD résolu-able mais jamais lancé.
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=(), max_validation_level=ValidationLevel.DETECTION_ONLY,
        normative_source_refs=(),
    )
    _synthetic_observation(monkeypatch, customization=None)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    report = _assert_contract(result.report)
    assert report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN"
    assert report["profile_id"] == "UBL_GENERIC_INVOICE" and report["validation_level"] == "DETECTION_ONLY"
    assert report["profil"] == "UBL_GENERIC_INVOICE" and report["sources_validation"] == {}
    assert result.trace.schema_resolution is None
    # XSD réellement exécuté : basename seulement.
    executed = _assert_contract(validate_invoice(str(DATA_XSD), output_dir=str(tmp_path)))
    assert executed["xsd_used"] == LEGACY_XSD and executed["xsd_status"] == "FAILED"


def test_internal_v31_hidden(tmp_path):
    report = _assert_contract(validate_invoice(str(DATA_XSD), output_dir=str(tmp_path)))
    assert report["erreurs"] and report["erreurs"][0]["code"] == "IRR_SYNTAX"
    written = Path(validate_invoice(str(DATA_XSD), output_dir=str(tmp_path))["_filepath"]).read_text(encoding="utf-8")
    for field in ("categorie_xsd", "expected_tag", "found_tag", "zone_metier",
                  "confiance_recommandation", "priorite_xsd"):
        assert field not in written


# ============================================================
# Matrice des 11 chemins EDI (guide §9.7) — OCR hors périmètre
# ============================================================

LEGACY_FULL_SOURCES = dict(SOURCES_VALIDATION)
LEGACY_XSD_SOURCES = {"xsd": SOURCES_VALIDATION["xsd"]}


def _path_1_aife_accepted(monkeypatch, tmp_path):
    return validate_invoice(str(DATA_VALID), output_dir=str(tmp_path)), {
        "profil": "BASE", "statut": "ACCEPTEE", "code_statut": 250, "processing_status": "COMPLETED",
        "compliance_status": "COMPLIANT", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [BASELINE], "validation_level": "FULL_PIPELINE",
        "sources_validation": LEGACY_FULL_SOURCES,
        "profile_id": "AIFE_BASE_UBL_INVOICE", "profile_status": "PARTIALLY_SUPPORTED",
        "max_validation_level": "FULL_PIPELINE", "syntax_version": "UBL_2_1",
        "container_format": "XML", "syntax": "UBL",
    }


def _path_2_aife_rejected_by_rules(monkeypatch, tmp_path):
    return validate_invoice(str(DATA_TVA), output_dir=str(tmp_path)), {
        "profil": "BASE", "statut": "REJETEE", "code_statut": 251, "processing_status": "COMPLETED",
        "compliance_status": "NON_COMPLIANT", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [BASELINE], "validation_level": "FULL_PIPELINE",
        "sources_validation": LEGACY_FULL_SOURCES,
        "profile_id": "AIFE_BASE_UBL_INVOICE", "profile_status": "PARTIALLY_SUPPORTED",
        "syntax_version": "UBL_2_1",
    }


def _path_3_known_supported_synthetic(monkeypatch, tmp_path):
    """Profil synthétique SUPPORTED (registry injecté, aucune promotion réelle)
    résolu par marqueur synthétique ; ruleset baseline rendu compatible dans
    le registry de résolution injecté ; dispatch canonique réel."""
    synth = _synthetic_profile(
        "SYNTH_SUPPORTED_UBL_INVOICE", declared_rulesets=(BASELINE,),
        profile_status=ProfileStatus.SUPPORTED, required_marker_ids=("SYNTH_CID",),
        detection_markers=(SYNTH_MARKER,),
    )
    registry = dict(_real_profiles())
    registry[synth.profile_id] = synth
    rulesets = {r.ruleset_id: r for r in list_rulesets()}
    rulesets[BASELINE] = replace(rulesets[BASELINE], compatible_profile_ids=(synth.profile_id,))
    _synthetic_observation(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry,
                               ruleset_registry=rulesets)
    assert result.trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    return result.report, {
        "profil": synth.profile_id, "statut": "ACCEPTEE", "code_statut": 250, "processing_status": "COMPLETED",
        "compliance_status": "COMPLIANT", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [BASELINE], "validation_level": "FULL_PIPELINE",
        "sources_validation": LEGACY_FULL_SOURCES,
        "profile_id": synth.profile_id, "profile_status": "SUPPORTED", "syntax_version": "UBL_2_1",
    }


def _path_4_unknown_after_syntax_type(monkeypatch, tmp_path):
    return validate_document(str(FIXTURES / "valid_cii.xml"), output_dir=str(tmp_path)).report, {
        "profil": "INCONNU", "statut": "REJETEE", "code_statut": 251, "processing_status": "UNKNOWN_PROFILE",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "NOT_RUN", "xsd_used": None,
        "ruleset_used": [], "validation_level": "DETECTION_ONLY", "sources_validation": {},
        "profile_id": None, "syntax": "CII", "syntax_version": "UNKNOWN",
    }


def _path_5_totally_unknown(monkeypatch, tmp_path):
    return validate_document(str(FIXTURES / "unknown_format.xml"), output_dir=str(tmp_path)).report, {
        "profil": "INCONNU", "statut": "REJETEE", "code_statut": 251, "processing_status": "UNKNOWN_PROFILE",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "NOT_RUN", "xsd_used": None,
        "ruleset_used": [], "validation_level": "NOT_STARTED", "sources_validation": {},
        "profile_id": None, "syntax": "UNKNOWN", "syntax_version": "UNKNOWN",
    }


def _path_6_unsupported_profile(monkeypatch, tmp_path):
    """Profil PLANNED synthétique positivement résolu : refus R6 avant XSD.
    La résolution refusée n'est jamais utilisée pour `syntax_version` (version
    observée synthétique publiée)."""
    planned = _synthetic_profile(
        "SYNTH_PLANNED_UBL_INVOICE", declared_rulesets=("EN16931_CORE_INVOICE",),
        profile_status=ProfileStatus.PLANNED, required_marker_ids=("SYNTH_CID",),
        detection_markers=(SYNTH_MARKER,),
    )
    registry = dict(_real_profiles())
    registry[planned.profile_id] = planned
    _synthetic_observation(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    assert result.trace.schema_resolution is not None and result.trace.schema_resolution.supported is False
    return result.report, {
        "profil": "UNSUPPORTED", "statut": "REJETEE", "code_statut": 251, "processing_status": "UNSUPPORTED_PROFILE",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "NOT_RUN", "xsd_used": None,
        "ruleset_used": [], "validation_level": "DETECTION_ONLY", "sources_validation": {},
        "profile_id": planned.profile_id, "profile_status": "PLANNED", "syntax_version": "UBL_2_1",
    }


def _path_7_input_rejected(monkeypatch, tmp_path):
    return validate_document(str(FIXTURES / "empty.xml"), output_dir=str(tmp_path)).report, {
        "profil": "INCONNU", "statut": "REJETEE", "code_statut": 251, "processing_status": "INPUT_REJECTED",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "NOT_RUN", "xsd_used": None,
        "ruleset_used": [], "validation_level": "NOT_STARTED", "sources_validation": {},
        "profile_id": None, "container_format": None, "syntax": None, "syntax_version": None,
    }


def _path_8_xsd_failed(monkeypatch, tmp_path):
    return validate_invoice(str(DATA_XSD), output_dir=str(tmp_path)), {
        "profil": "BASE", "statut": "REJETEE", "code_statut": 251, "processing_status": "COMPLETED",
        "compliance_status": "NON_COMPLIANT", "xsd_status": "FAILED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [], "validation_level": "XSD_ONLY", "sources_validation": LEGACY_XSD_SOURCES,
        "profile_id": "AIFE_BASE_UBL_INVOICE", "syntax_version": "UBL_2_1",
    }


def _path_9_parser_failure_after_xsd(monkeypatch, tmp_path):
    _Spies(monkeypatch, parser_side_effect=_raise(RuntimeError("erreur test")))
    return validate_invoice(str(DATA_VALID), output_dir=str(tmp_path)), {
        "profil": "INCONNU", "statut": "REJETEE", "code_statut": 251, "processing_status": "TECHNICAL_FAILURE",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [], "validation_level": "XSD_ONLY", "sources_validation": LEGACY_XSD_SOURCES,
        "profile_id": "AIFE_BASE_UBL_INVOICE", "syntax_version": "UBL_2_1",
    }


def _path_10_xsd_only_success(monkeypatch, tmp_path):
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=(), max_validation_level=ValidationLevel.XSD_ONLY,
        normative_source_refs=(),
    )
    _synthetic_observation(monkeypatch, customization=None)
    return validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry).report, {
        "profil": "UBL_GENERIC_INVOICE", "statut": "REJETEE", "code_statut": 251, "processing_status": "COMPLETED",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [], "validation_level": "XSD_ONLY", "sources_validation": LEGACY_XSD_SOURCES,
        "profile_id": "UBL_GENERIC_INVOICE", "max_validation_level": "XSD_ONLY", "syntax_version": "UBL_2_1",
    }


def _path_11_technical_failure_before_conclusion(monkeypatch, tmp_path):
    _Spies(monkeypatch, rule_overrides={"G1.07": _raise(RuntimeError("panne C:/prive/x"))})
    return validate_invoice(str(DATA_VALID), output_dir=str(tmp_path)), {
        "profil": "INCONNU", "statut": "REJETEE", "code_statut": 251, "processing_status": "TECHNICAL_FAILURE",
        "compliance_status": "NOT_EVALUATED", "xsd_status": "PASSED", "xsd_used": LEGACY_XSD,
        "ruleset_used": [], "validation_level": "PARSED", "sources_validation": LEGACY_XSD_SOURCES,
        "profile_id": "AIFE_BASE_UBL_INVOICE", "syntax_version": "UBL_2_1",
    }


PATHS = [
    _path_1_aife_accepted, _path_2_aife_rejected_by_rules, _path_3_known_supported_synthetic,
    _path_4_unknown_after_syntax_type, _path_5_totally_unknown, _path_6_unsupported_profile,
    _path_7_input_rejected, _path_8_xsd_failed, _path_9_parser_failure_after_xsd,
    _path_10_xsd_only_success, _path_11_technical_failure_before_conclusion,
]


@pytest.mark.parametrize("scenario", PATHS, ids=[p.__name__[1:] for p in PATHS])
def test_eleven_edi_paths_mapping(monkeypatch, tmp_path, scenario):
    report, expected = scenario(monkeypatch, tmp_path)
    public = _assert_contract(report)
    for key, value in expected.items():
        assert public[key] == value, (scenario.__name__, key, public[key])


def test_matrix_covers_eleven_distinct_paths():
    assert len(PATHS) == 11 and len({p.__name__ for p in PATHS}) == 11


# ============================================================
# Échec technique partiel : seuls les rulesets achevés sont publiés
# ============================================================

def test_partial_technical_failure_publishes_only_completed_rulesets(monkeypatch, tmp_path):
    """Deux rulesets synthétiques (registry de résolution injecté + registry du
    dispatcher monkeypatché) : le premier achevé, le second en panne → seul le
    premier figure dans ruleset_used et dans sources_validation ; état
    TECHNICAL_FAILURE / PARSED / 251 ; profil connu publié sous son identifiant."""
    real = {r.ruleset_id: r for r in list_rulesets()}
    synth_a = replace(real[BASELINE], ruleset_id="SYNTH_A", compatible_profile_ids=("UBL_GENERIC_INVOICE",),
                      implementation_ids=("BR-1", "BR-2"), code_list_refs=())
    synth_b = replace(real[BASELINE], ruleset_id="SYNTH_B", compatible_profile_ids=("UBL_GENERIC_INVOICE",),
                      implementation_ids=("G1.07",), code_list_refs=())
    rulesets = dict(real)
    rulesets.update({"SYNTH_A": synth_a, "SYNTH_B": synth_b})
    monkeypatch.setattr(dispatcher, "_real_registry", lambda: dict(rulesets))
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=("SYNTH_A", "SYNTH_B"), normative_source_refs=(),
    )
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch, rule_overrides={"G1.07": _raise(RuntimeError("panne"))})
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry,
                               ruleset_registry=rulesets)
    assert result.trace.ruleset_resolution.executable_rulesets == ("SYNTH_A", "SYNTH_B")
    assert spies.rule_counts()["BR-1"] == 1 and spies.rule_counts()["G1.07"] == 1
    public = _assert_contract(result.report)
    assert public["ruleset_used"] == ["SYNTH_A"]
    assert public["processing_status"] == "TECHNICAL_FAILURE"
    assert public["compliance_status"] == "NOT_EVALUATED"
    assert public["validation_level"] == "PARSED"
    assert public["xsd_status"] == "PASSED"
    assert public["code_statut"] == 251 and public["statut"] == "REJETEE"
    assert public["profil"] == "UBL_GENERIC_INVOICE" and public["profile_id"] == "UBL_GENERIC_INVOICE"
    assert public["sources_validation"] == {
        "xsd": SOURCES_VALIDATION["xsd"], "regles_metier": "Rulesets exécutés : SYNTH_A",
    }
    assert [e["code"] for e in public["erreurs"]] == ["TECHNICAL_FAILURE"]


# ============================================================
# Artefact XSD réellement exécuté hors du schéma historique
# ============================================================

def test_synthetic_xsd_really_executed_is_published_by_its_real_basename(monkeypatch, tmp_path):
    """XSD synthétique (copie renommée du schéma UBL, racine temporaire confinée,
    inventaire injecté) réellement exécuté : `xsd_used` et `sources_validation.xsd`
    publient le basename réel, jamais le libellé AIFE historique."""
    root = tmp_path / "project"
    shutil.copytree(PROJECT_ROOT / "schemas", root / "schemas")
    synthetic_xsd = root / "schemas" / "SYNTH_OTHER_INVOICE.xsd"
    (root / "schemas" / LEGACY_XSD).rename(synthetic_xsd)
    inventory = ResourceInventory(resources={
        "SYNTH_OTHER_SCHEMA": ResourceDescriptor(
            resource_id="SYNTH_OTHER_SCHEMA", logical_ref="SYNTH_OTHER_SCHEMA",
            relative_path="schemas/SYNTH_OTHER_INVOICE.xsd", sha256=compute_sha256(synthetic_xsd),
            version=None, source_ref=None, enabled=True,
        ),
    })
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=(), schema_ref="SYNTH_OTHER_SCHEMA",
        max_validation_level=ValidationLevel.XSD_ONLY, normative_source_refs=(),
    )
    _synthetic_observation(monkeypatch, customization=None)
    spies = _Spies(monkeypatch)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path / "reports"), registry=registry,
                               inventory=inventory, project_root=root)
    assert spies.count("validate_xsd") == 1
    assert result.trace.schema_resolution.schema_ref == "SYNTH_OTHER_SCHEMA"
    assert result.trace.xsd_used == "SYNTH_OTHER_INVOICE.xsd"
    public = _assert_contract(result.report)
    assert public["xsd_used"] == "SYNTH_OTHER_INVOICE.xsd" and public["xsd_status"] == "PASSED"
    assert public["sources_validation"] == {"xsd": "SYNTH_OTHER_INVOICE.xsd"}
    assert public["profil"] == "UBL_GENERIC_INVOICE" and public["syntax_version"] == "UBL_2_1"
    assert public["processing_status"] == "COMPLETED" and public["compliance_status"] == "NOT_EVALUATED"
    assert public["validation_level"] == "XSD_ONLY" and public["code_statut"] == 251
    assert str(root) not in json.dumps(public, ensure_ascii=False)


# ============================================================
# Raccordement réel, statuts dérivés de la trace, version publiée
# ============================================================

def test_context_is_really_wired_from_the_orchestrator(monkeypatch, tmp_path):
    captured = {}
    real_generate_report = validator.generate_report

    def spy(*args, **kwargs):
        captured["kwargs"] = kwargs
        return real_generate_report(*args, **kwargs)

    monkeypatch.setattr(validator, "generate_report", spy)
    result = validate_document(str(DATA_VALID), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert captured["kwargs"]["execution_trace"] is result.trace
    public = _assert_contract(result.report)
    trace = result.trace
    assert public["processing_status"] == trace.processing_status.value
    assert public["compliance_status"] == trace.compliance_status.value
    assert public["validation_level"] == trace.validation_level.value
    assert public["xsd_status"] == trace.xsd_status.value and public["xsd_used"] == trace.xsd_used
    assert public["ruleset_used"] == list(trace.rule_result.executed_rulesets)
    assert public["profile_id"] == trace.profile.profile_id
    # Version publiée = version résolue par R6 (cible explicite) ; la détection R5 reste UNKNOWN.
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert trace.schema_resolution.syntax_version is SyntaxVersion.UBL_2_1
    assert public["syntax_version"] == "UBL_2_1"


def test_syntax_version_branches(monkeypatch, tmp_path):
    # 1. Détection seule (UNKNOWN observé, aucune résolution acceptée) → UNKNOWN.
    # R15 : facture sans profil déclaré (la facture AIFE est désormais reconnue).
    unknown = validate_document(str(INVOICE_UNKNOWN), output_dir=str(tmp_path))
    assert unknown.trace.profile is None
    assert _assert_contract(unknown.report)["syntax_version"] == "UNKNOWN"
    # 2. Entrée rejetée (aucune détection) → null.
    rejected = validate_document(str(FIXTURES / "empty.xml"), output_dir=str(tmp_path))
    assert rejected.trace.detection is None
    assert _assert_contract(rejected.report)["syntax_version"] is None
    # 3. Résolution R6 refusée (PLANNED) → version observée, jamais celle de la résolution refusée.
    planned = _synthetic_profile(
        "SYNTH_PLANNED_UBL_INVOICE", declared_rulesets=("EN16931_CORE_INVOICE",),
        profile_status=ProfileStatus.PLANNED, required_marker_ids=("SYNTH_CID",),
        detection_markers=(SYNTH_MARKER,),
    )
    registry = dict(_real_profiles())
    registry[planned.profile_id] = planned
    _synthetic_observation(monkeypatch, version=SyntaxVersion.UNKNOWN)
    refused = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    assert refused.trace.schema_resolution.supported is False
    assert _assert_contract(refused.report)["syntax_version"] == "UNKNOWN"
    # 4. Résolution acceptée sur le chemin de détection → version résolue (= observée).
    monkeypatch.undo()
    registry = dict(_real_profiles())
    registry["UBL_GENERIC_INVOICE"] = _synthetic_profile(
        "UBL_GENERIC_INVOICE", declared_rulesets=(), max_validation_level=ValidationLevel.XSD_ONLY,
        normative_source_refs=(),
    )
    _synthetic_observation(monkeypatch, customization=None)
    resolved = validate_document(str(DATA_VALID), output_dir=str(tmp_path), registry=registry)
    assert resolved.trace.schema_resolution.supported is True
    assert _assert_contract(resolved.report)["syntax_version"] == "UBL_2_1"


def test_no_compliance_without_rules_even_without_errors(tmp_path):
    """Une absence d'erreur ne suffit jamais à déclarer COMPLIANT : sans ruleset
    exécuté, la conformité reste NOT_EVALUATED (et le rapport reste 251)."""
    # R15 : facture sans profil déclaré (la facture AIFE est désormais reconnue et
    # soumise au schéma du profil EN 16931 : ce n'est plus un document « sans erreur »).
    for path in (INVOICE_UNKNOWN, FIXTURES / "valid_cii.xml"):
        public = _assert_contract(validate_document(str(path), output_dir=str(tmp_path)).report)
        assert public["compliance_status"] == "NOT_EVALUATED" and public["ruleset_used"] == []
        assert public["code_statut"] == 251


# ============================================================
# Refus des traces invalides ou contradictoires (aucune écriture)
# ============================================================
#
# Le contrôle du générateur est un contrôle de cohérence en mémoire sur les
# données disponibles (trace et arguments à publier) : il ne rejoue pas le
# pipeline et ne prouve pas la provenance d'une trace cohérente mais falsifiée.
# Chaque refus : code exact, répertoire cible jamais créé, fichier préexistant
# intact, aucun JSON nouveau, trace et arguments non mutés. Chaque famille a
# son témoin positif.

SENTINEL_NAME = "preexistant.json"
TARGET_DIR_NAME = "cible_jamais_creee"


def _generate(out_dir, trace, **kwargs):
    kwargs.setdefault("invoice_id", None)
    kwargs.setdefault("format_detected", None)
    return generate_report(output_dir=str(out_dir), execution_trace=trace, **kwargs)


def _snapshot(value):
    """Instantané comparable (valeurs, pas identités) d'une trace, d'un résultat
    ou des arguments, pour prouver l'absence de mutation."""
    if isinstance(value, (validator.ExecutionTrace, XsdValidationResult, RulesValidationResult,
                          RuleValidationResult)):
        return {k: _snapshot(v) for k, v in vars(value).items()}
    if isinstance(value, InputError):
        return (value.code, value.message, value.line, value.column)
    if isinstance(value, (list, tuple)):
        return tuple(_snapshot(v) for v in value)
    if isinstance(value, dict):
        return {k: _snapshot(v) for k, v in value.items()}
    return repr(value)


def _assert_refused(parent_dir, code, trace, **kwargs):
    """Refus démontré avant toute écriture : le générateur reçoit un
    sous-répertoire cible inexistant d'un parent temporaire portant un fichier
    sentinel préexistant ; après le ValueError, la cible n'existe toujours pas,
    le sentinel est intact, aucun JSON nouveau n'existe, trace et arguments
    sont inchangés."""
    parent_dir = Path(parent_dir)
    parent_dir.mkdir(parents=True, exist_ok=True)
    sentinel = parent_dir / SENTINEL_NAME
    if not sentinel.exists():
        sentinel.write_text('{"sentinel": true}', encoding="utf-8")
    target = parent_dir / TARGET_DIR_NAME
    assert not target.exists()
    sentinel_before = sentinel.read_bytes()
    parent_before = sorted(p.name for p in parent_dir.iterdir())
    jsons_before = sorted(str(p) for p in parent_dir.rglob("*.json"))
    before_trace, before_args = _snapshot(trace), _snapshot(kwargs)
    with pytest.raises(ValueError) as excinfo:
        _generate(target, trace, **kwargs)
    assert str(excinfo.value) == code
    assert not target.exists()
    assert sentinel.read_bytes() == sentinel_before
    assert sorted(p.name for p in parent_dir.iterdir()) == parent_before
    assert sorted(str(p) for p in parent_dir.rglob("*.json")) == jsons_before
    assert _snapshot(trace) == before_trace and _snapshot(kwargs) == before_args


def _projection(report):
    return {k: v for k, v in report.items() if k not in ("date_validation", "_filepath")}


def _capture(monkeypatch, path, **kwargs):
    """Trace réelle et arguments réellement transmis au générateur (spy local
    appelant le vrai générateur, restauré ensuite) ; `output_dir` et
    `execution_trace` sont retirés des arguments rendus."""
    captured = {}
    real = validator.generate_report

    def spy(*args, **kw):
        captured["kwargs"] = dict(kw)
        return real(*args, **kw)

    monkeypatch.setattr(validator, "generate_report", spy)
    result = validate_document(str(path), **kwargs)
    monkeypatch.setattr(validator, "generate_report", real)
    kw = captured["kwargs"]
    kw.pop("execution_trace")
    kw.pop("output_dir")
    return result, kw


def _mutated(trace, **changes):
    clone = copy.copy(trace)
    for name, value in changes.items():
        setattr(clone, name, value)
    return clone


def _faithful_copy(kwargs):
    """Copie fidèle des arguments (nouveaux objets, mêmes valeurs publiques) :
    résultats XSD/métier copiés en profondeur, erreur d'entrée reconstruite."""
    copied = dict(kwargs)
    for name in ("xsd_result", "rules_result"):
        if copied.get(name) is not None:
            copied[name] = copy.deepcopy(copied[name])
            assert copied[name] is not kwargs[name]
    err = copied.get("input_error")
    if err is not None:
        copied["input_error"] = InputError(err.code, err.message, err.line, err.column)
    return copied


def _aife_profile():
    return _real_profiles()["AIFE_BASE_UBL_INVOICE"]


def _resolution_for(profile, xsd_path="schemas/" + LEGACY_XSD):
    return SchemaResolution(schema_ref=profile.schema_ref, xsd_path=xsd_path,
                            syntax_version=profile.syntax_version, supported=True, reason=ResolutionReason.OK)


def _xsd_ok():
    return XsdValidationResult(is_valid=True, errors=[], xsd_used=LEGACY_XSD, document_type="Invoice")


def _xsd_failed():
    return XsdValidationResult(
        is_valid=False, xsd_used=LEGACY_XSD, document_type="Invoice",
        errors=[XsdError(code="IRR_SYNTAX", message="élément inattendu", path="/Invoice/x", line=3)],
    )


XSD_ONLY_PROFILE_ID = "SYNTH_XSD_ONLY_UBL_INVOICE"


def _xsd_only_ceiling():
    """Trace directe cohérente : profil synthétique déclaré au plafond XSD_ONLY,
    XSD réussi puis arrêt au plafond (COMPLETED / NOT_EVALUATED / XSD_ONLY,
    refus MAX_VALIDATION_LEVEL_REACHED, kwarg `xsd_result` absent comme dans
    l'orchestrateur). Aucun profil réel n'est utilisé ni modifié."""
    err = _refusal("MAX_VALIDATION_LEVEL_REACHED")
    profile = _synthetic_profile(XSD_ONLY_PROFILE_ID, declared_rulesets=(),
                                 max_validation_level=ValidationLevel.XSD_ONLY, normative_source_refs=())
    assert profile.max_validation_level is ValidationLevel.XSD_ONLY
    trace = _trace(detection=_detection(), profile=profile, schema_resolution=_resolution_for(profile),
                   input_error=err, xsd_status=XsdStatus.PASSED, xsd_used=LEGACY_XSD, xsd_result=_xsd_ok(),
                   processing_status=ProcessingStatus.COMPLETED, compliance_status=ComplianceStatus.NOT_EVALUATED,
                   validation_level=ValidationLevel.XSD_ONLY)
    return trace, dict(input_error=err, xsd_used=LEGACY_XSD, document_type="Invoice", format_detected="UBL 2.1")


def _rule_result(executed=(BASELINE,), errors=()):
    return RuleValidationResult(errors=tuple(errors), executed_rulesets=tuple(executed),
                                executed_implementation_ids=())


def _failure(step, ruleset_id=None, implementation_id=None):
    """Fait technique conforme à la trace R9 (cause en mémoire seulement)."""
    return TechnicalFailure(step=step, exception_type="RuntimeError", cause=RuntimeError("panne (test)"),
                            ruleset_id=ruleset_id, implementation_id=implementation_id)


def _parser_resolution(parser_id=PARSER_ID_UBL_INVOICE, supported=True):
    return ParserResolution(parser_id=parser_id if supported else None, supported=supported,
                            reason=ResolutionReason.OK if supported else ResolutionReason.PARSER_NOT_AVAILABLE)


SEMANTIC_PROFILE_ID = "SYNTH_SEMANTIC_UBL_INVOICE"


def _semantic_conclusion():
    """Trace directe cohérente : profil synthétique plafonné SEMANTIC_RULES,
    XSD réussi, parsing achevé (R7 supportée, binding achevé, modèle Invoice),
    résolution R8 exécutable et ruleset BASELINE achevé sans violation
    (COMPLETED / COMPLIANT / SEMANTIC_RULES, 250). Aucun profil réel utilisé."""
    profile = _synthetic_profile(SEMANTIC_PROFILE_ID, declared_rulesets=(BASELINE,),
                                 max_validation_level=ValidationLevel.SEMANTIC_RULES, normative_source_refs=())
    trace = _trace(detection=_detection(), profile=profile, schema_resolution=_resolution_for(profile),
                   xsd_status=XsdStatus.PASSED, xsd_used=LEGACY_XSD, xsd_result=_xsd_ok(),
                   parser_resolution=_parser_resolution(), parser_used=PARSER_ID_UBL_INVOICE, model_type="Invoice",
                   ruleset_resolution=_ruleset_resolution((BASELINE,)), rule_result=_rule_result(),
                   processing_status=ProcessingStatus.COMPLETED, compliance_status=ComplianceStatus.COMPLIANT,
                   validation_level=ValidationLevel.SEMANTIC_RULES)
    return trace, dict(invoice_id="F-SYNTH", xsd_result=trace.xsd_result,
                       rules_result=RulesValidationResult(errors=[]), xsd_used=LEGACY_XSD,
                       document_type="Invoice", format_detected="UBL 2.1")


def test_direct_coherent_fixtures_are_accepted(tmp_path):
    """Témoins positifs des fixtures directes : plafond XSD_ONLY, vrai échec
    XSD (toutes ses erreurs publiées), refus UNKNOWN avec erreur d'entrée."""
    trace, kwargs = _xsd_only_ceiling()
    public = _assert_contract(_generate(tmp_path / "ceiling", trace, **kwargs))
    assert public["code_statut"] == 251 and public["xsd_status"] == "PASSED"
    assert public["profil"] == XSD_ONLY_PROFILE_ID and public["max_validation_level"] == "XSD_ONLY"
    assert public["ruleset_used"] == [] and public["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    assert public["validation_level"] == "XSD_ONLY" and public["syntax_version"] == "UBL_2_1"
    failed = _mutated(trace, input_error=None, xsd_status=XsdStatus.FAILED, xsd_result=_xsd_failed(),
                      compliance_status=ComplianceStatus.NON_COMPLIANT)
    public = _assert_contract(_generate(tmp_path / "failed", failed, xsd_result=failed.xsd_result,
                                        xsd_used=LEGACY_XSD, document_type="Invoice", format_detected="UBL 2.1"))
    assert public["code_statut"] == 251 and public["xsd_status"] == "FAILED"
    assert [e["code"] for e in public["erreurs"]] == ["IRR_SYNTAX"] and public["erreurs"][0]["ligne"] == 3
    err = _refusal()
    unknown = _trace(detection=_detection(), input_error=err, processing_status=ProcessingStatus.UNKNOWN_PROFILE,
                     compliance_status=ComplianceStatus.NOT_EVALUATED, validation_level=ValidationLevel.DETECTION_ONLY)
    public = _assert_contract(_generate(tmp_path / "unknown", unknown, format_detected="UBL 2.1", input_error=err))
    assert public["code_statut"] == 251 and public["profil"] == "INCONNU"
    assert public["sources_validation"] == {} and public["profile_id"] is None


def test_generate_report_rejects_invalid_or_inconsistent_context(tmp_path):
    class _Incomplete:
        detection = None
        profile = None
        schema_resolution = None
        input_error = None
        xsd_status = None
        xsd_used = None
        xsd_result = None
        parser_resolution = None
        parser_used = None
        model_type = None
        ruleset_resolution = None
        rule_result = None
        technical_failure = None
        processing_status = None
        compliance_status = None
        validation_level = None

    class _Partial:
        # Trace au contrat R10 initial (11 attributs, statuts valides) : les
        # faits de parser, de résolution R8 et de défaillance technique sont
        # réellement absents du namespace (classe indépendante, sans héritage).
        detection = None
        profile = None
        schema_resolution = None
        input_error = None
        xsd_status = XsdStatus.NOT_RUN
        xsd_used = None
        xsd_result = None
        rule_result = None
        processing_status = ProcessingStatus.UNKNOWN_PROFILE
        compliance_status = ComplianceStatus.NOT_EVALUATED
        validation_level = ValidationLevel.NOT_STARTED

    assert not any(hasattr(_Partial(), name) for name in
                   ("parser_resolution", "parser_used", "model_type", "ruleset_resolution", "technical_failure"))
    _assert_refused(tmp_path, "EXECUTION_TRACE_INVALID", object())
    _assert_refused(tmp_path, "EXECUTION_TRACE_INVALID", _Partial())
    _assert_refused(tmp_path, "EXECUTION_TRACE_INCOMPLETE", _Incomplete())
    # XSD seulement résolu mais jamais lancé : jamais annoncé.
    err = _refusal()
    resolved_only = _trace(input_error=err, processing_status=ProcessingStatus.COMPLETED,
                           compliance_status=ComplianceStatus.NOT_EVALUATED,
                           validation_level=ValidationLevel.DETECTION_ONLY,
                           xsd_status=XsdStatus.NOT_RUN, xsd_used=LEGACY_XSD)
    _assert_refused(tmp_path, "XSD_STATUS_INCONSISTENT", resolved_only, input_error=err)
    # Positional-only compatibility : execution_trace est keyword-only.
    with pytest.raises(TypeError):
        generate_report(None, None, None, None, None, None, str(tmp_path / TARGET_DIR_NAME),
                        None, None, resolved_only)  # type: ignore[misc]
    assert sorted(p.name for p in tmp_path.iterdir()) == [SENTINEL_NAME]


def test_unknown_trace_without_error_entry_is_refused_before_writing(tmp_path):
    """Trace UNKNOWN_PROFILE / NOT_EVALUATED transmise sans erreur de refus : le
    générateur refuse (jamais ACCEPTEE/250 ni sources AIFE) et n'écrit rien."""
    trace = _trace(detection=_detection(), processing_status=ProcessingStatus.UNKNOWN_PROFILE,
                   compliance_status=ComplianceStatus.NOT_EVALUATED,
                   validation_level=ValidationLevel.DETECTION_ONLY)
    _assert_refused(tmp_path, "REJECTION_WITHOUT_ERROR_ENTRY", trace, format_detected="UBL 2.1")
    # Refus fourni d'un seul côté : incohérence entrée/trace.
    _assert_refused(tmp_path, "INPUT_ERROR_INCONSISTENT", trace, format_detected="UBL 2.1", input_error=_refusal())
    _assert_refused(tmp_path, "INPUT_ERROR_INCONSISTENT", _mutated(trace, input_error=_refusal()),
                    format_detected="UBL 2.1")
    # Même code mais message différent : incohérence.
    _assert_refused(tmp_path, "INPUT_ERROR_INCONSISTENT", _mutated(trace, input_error=_refusal()),
                    format_detected="UBL 2.1", input_error=InputError("UNKNOWN_PROFILE", "autre message"))


def test_invalid_enum_values_and_identifiers_are_refused(tmp_path):
    err = _refusal()
    base = dict(detection=_detection(), input_error=err, processing_status=ProcessingStatus.UNKNOWN_PROFILE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=ValidationLevel.DETECTION_ONLY)
    for field in ("processing_status", "compliance_status", "validation_level", "xsd_status",
                  "detection", "profile", "schema_resolution", "input_error", "xsd_result", "rule_result",
                  "parser_resolution", "ruleset_resolution", "technical_failure"):
        _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID", _trace(**{**base, field: "BOGUS"}),
                        input_error=err)
    _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID", _trace(**base), input_error=err,
                    rules_result="BOGUS")
    _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID", _trace(**base), input_error=err,
                    xsd_result="BOGUS")
    # Identifiants de rulesets : str non vides uniquement ; objet résultat typé.
    ceiling, kwargs = _xsd_only_ceiling()
    technical = _refusal("TECHNICAL_FAILURE")
    for bad in (_RuleResult(["SYNTH_A"]), _rule_result(executed=(object(),)), _rule_result(executed=("",)),
                _rule_result(executed=(None,))):
        _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID",
                        _mutated(ceiling, input_error=technical, processing_status=ProcessingStatus.TECHNICAL_FAILURE,
                                 validation_level=ValidationLevel.PARSED, rule_result=bad),
                        **{**kwargs, "input_error": technical})
    # Identifiants de parser / modèle : str non vides ; résolutions R7/R8 et fait
    # technique structurellement valides ; plafond déclaré typé.
    for field in ("parser_used", "model_type"):
        for bad in (5, ""):
            _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID", _trace(**{**base, field: bad}),
                            input_error=err)
    invalid_facts = {
        "parser_resolution": ParserResolution(parser_id="", supported=True, reason=ResolutionReason.OK),
        "ruleset_resolution": RulesetResolution(declared_rulesets=("",), executable_rulesets=(), supported=False,
                                                reason=ResolutionReason.RULESET_NOT_IMPLEMENTED),
        "technical_failure": replace(_failure("parse"), cause="pas une exception"),
    }
    for field, bad in invalid_facts.items():
        _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID", _trace(**{**base, field: bad}),
                        input_error=err)
    _assert_refused(tmp_path, "EXECUTION_TRACE_STATUS_INVALID",
                    _mutated(ceiling, profile=replace(ceiling.profile, max_validation_level="BOGUS")), **kwargs)


def test_inconsistent_traces_are_refused(tmp_path):
    ceiling, kwargs = _xsd_only_ceiling()
    # Basename sûr : aucun séparateur de chemin.
    for unsafe in ("schemas/" + LEGACY_XSD, "schemas\\" + LEGACY_XSD):
        result = replace(_xsd_ok(), xsd_used=unsafe)
        _assert_refused(tmp_path, "XSD_USED_NOT_BASENAME", _mutated(ceiling, xsd_used=unsafe, xsd_result=result),
                        **{**kwargs, "xsd_used": unsafe})
    # Clé legacy xsd_used différente de la trace.
    _assert_refused(tmp_path, "XSD_USED_INCONSISTENT", ceiling, **{**kwargs, "xsd_used": "autre.xsd"})
    # Ruleset achevé sans XSD réussi (profil plafonné FULL_PIPELINE : les rulesets
    # sont admissibles au plafond ; seule l'exécution XSD manque).
    full_profile = replace(ceiling.profile, max_validation_level=ValidationLevel.FULL_PIPELINE)
    _assert_refused(tmp_path, "RULESET_WITHOUT_XSD",
                    _mutated(ceiling, profile=full_profile, xsd_status=XsdStatus.NOT_RUN, xsd_used=None,
                             xsd_result=None, rule_result=_rule_result()),
                    **{**kwargs, "xsd_used": None})
    # COMPLIANT sans ruleset achevé / avec entrée d'erreur / hors COMPLETED.
    _assert_refused(tmp_path, "COMPLIANCE_INCONSISTENT",
                    _mutated(ceiling, compliance_status=ComplianceStatus.COMPLIANT), **kwargs)
    # Ruleset achevé avec faits de parser et plan R8 complets, mais entrée
    # d'erreur publiée : la conformité ne peut pas être COMPLIANT.
    semantic, semantic_kwargs = _semantic_conclusion()
    refusal = _refusal("MAX_VALIDATION_LEVEL_REACHED")
    _assert_refused(tmp_path, "COMPLIANCE_INCONSISTENT", _mutated(semantic, input_error=refusal),
                    **{**semantic_kwargs, "input_error": refusal})
    # Défaillance technique (fait technique conservé : R7 en exception après XSD
    # réussi, profil FULL_PIPELINE) annoncée NON_COMPLIANT : hors COMPLETED, la
    # conformité reste non évaluée.
    technical = _refusal("TECHNICAL_FAILURE")
    _assert_refused(tmp_path, "COMPLIANCE_INCONSISTENT",
                    _mutated(ceiling, profile=full_profile, input_error=technical,
                             processing_status=ProcessingStatus.TECHNICAL_FAILURE,
                             compliance_status=ComplianceStatus.NON_COMPLIANT,
                             technical_failure=_failure("resolve_parser")),
                    **{**kwargs, "input_error": technical})
    # XSD FAILED cohérent mais conformité non évaluée.
    failed = _mutated(ceiling, input_error=None, xsd_status=XsdStatus.FAILED, xsd_result=_xsd_failed())
    _assert_refused(tmp_path, "COMPLIANCE_INCONSISTENT", failed,
                    **{**kwargs, "input_error": None, "xsd_result": failed.xsd_result})
    # INPUT_REJECTED avec détection.
    rejected = _refusal("IRR_FILE")
    _assert_refused(tmp_path, "INPUT_REJECTED_INCONSISTENT",
                    _trace(detection=_detection(), input_error=rejected,
                           processing_status=ProcessingStatus.INPUT_REJECTED,
                           compliance_status=ComplianceStatus.NOT_EVALUATED,
                           validation_level=ValidationLevel.NOT_STARTED),
                    input_error=rejected)
    # Résolution R6 acceptée mais incohérente avec le profil retenu (aucun repli).
    other = _synthetic_profile("SYNTH_OTHER", schema_ref="SYNTH_OTHER_SCHEMA", normative_source_refs=())
    _assert_refused(tmp_path, "SCHEMA_RESOLUTION_INCONSISTENT", _mutated(ceiling, profile=other), **kwargs)
    _assert_refused(tmp_path, "SCHEMA_RESOLUTION_INCONSISTENT",
                    _mutated(ceiling, schema_resolution=replace(ceiling.schema_resolution,
                                                                syntax_version=SyntaxVersion.UNKNOWN)),
                    **kwargs)
    # Niveau annoncé sans les étapes correspondantes.
    _assert_refused(tmp_path, "VALIDATION_LEVEL_INCONSISTENT",
                    _mutated(ceiling, validation_level=ValidationLevel.DETECTION_ONLY), **kwargs)
    _assert_refused(tmp_path, "VALIDATION_LEVEL_INCONSISTENT",
                    _mutated(ceiling, validation_level=ValidationLevel.SEMANTIC_RULES), **kwargs)


def test_observed_version_contradicting_resolved_version_is_refused(tmp_path):
    """Une seule contradiction : panne technique XSD (fait technique conservé)
    après résolution R6 acceptée et avant tout résultat XSD (TECHNICAL_FAILURE /
    NOT_EVALUATED / DETECTION_ONLY / NOT_RUN), même syntaxe et même type
    documentaire, version observée connue (CII_D16B) incompatible avec la
    version résolue (CII_D22B). Témoin positif : la même trace avec une
    observation compatible publie la version résolue."""
    technical = _refusal("TECHNICAL_FAILURE")
    profile = _synthetic_profile("SYNTH_CII_INVOICE", syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D22B,
                                 schema_ref="SYNTH_CII_SCHEMA", declared_rulesets=(), normative_source_refs=())
    resolution = _resolution_for(profile, "schemas/synth_cii_d22b.xsd")
    assert resolution.supported is True and resolution.syntax_version is SyntaxVersion.CII_D22B

    def trace_with(observed):
        return _trace(detection=_detection(syntax=SyntaxType.CII, syntax_version=observed),
                      profile=profile, schema_resolution=resolution, input_error=technical,
                      technical_failure=_failure("validate_xsd"),
                      processing_status=ProcessingStatus.TECHNICAL_FAILURE,
                      compliance_status=ComplianceStatus.NOT_EVALUATED,
                      validation_level=ValidationLevel.DETECTION_ONLY)

    _assert_refused(tmp_path, "SYNTAX_VERSION_INCONSISTENT", trace_with(SyntaxVersion.CII_D16B),
                    input_error=technical, format_detected="CII D22B")
    for compatible in (SyntaxVersion.CII_D22B, SyntaxVersion.UNKNOWN):
        public = _assert_contract(_generate(tmp_path / compatible.value, trace_with(compatible),
                                            input_error=technical, format_detected="CII D22B"))
        assert public["syntax_version"] == "CII_D22B" and public["syntax"] == "CII"
        assert public["processing_status"] == "TECHNICAL_FAILURE" and public["xsd_status"] == "NOT_RUN"
        assert public["xsd_used"] is None and public["sources_validation"] == {}
        assert public["profil"] == "SYNTH_CII_INVOICE" and public["code_statut"] == 251


# ============================================================
# Contre-exemples C1–C9 sur traces réelles capturées, et témoins positifs
# ============================================================

@pytest.fixture
def real_traces(monkeypatch, tmp_path):
    # Un dossier de base par capture : le nom de fichier legacy
    # (`rapport_<id>_<code>_<seconde>.json`) peut sinon entrer en collision.
    def base(name):
        return str(tmp_path / "base" / name)

    return {
        "empty": _capture(monkeypatch, FIXTURES / "empty.xml", output_dir=base("empty")),
        # R15 : trace « profil inconnu » réelle prise sur une facture sans profil déclaré.
        "unknown": _capture(monkeypatch, INVOICE_UNKNOWN, output_dir=base("unknown")),
        "accepted": _capture(monkeypatch, DATA_VALID, output_dir=base("accepted"),
                             service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE),
        "xsd_failed": _capture(monkeypatch, DATA_XSD, output_dir=base("xsd_failed"),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE),
        "rules_rejected": _capture(monkeypatch, DATA_TVA, output_dir=base("rules_rejected"),
                                   service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE),
    }


def test_counter_examples_c1_to_c9_are_refused(real_traces, tmp_path):
    aife = _aife_profile()
    (empty, empty_kw), (unknown, unknown_kw) = real_traces["empty"], real_traces["unknown"]
    (ok, ok_kw), (xsd, xsd_kw), (tva, tva_kw) = (real_traces["accepted"], real_traces["xsd_failed"],
                                                real_traces["rules_rejected"])
    arbitrary = InputError("SOME_OTHER_REFUSAL", "refus arbitraire")
    # C1 : entrée rejetée réelle + profil ajouté.
    _assert_refused(tmp_path / "c1", "INPUT_REJECTED_INCONSISTENT", _mutated(empty.trace, profile=aife), **empty_kw)
    # C2 : unknown réel + profil ajouté.
    _assert_refused(tmp_path / "c2", "UNKNOWN_PROFILE_INCONSISTENT", _mutated(unknown.trace, profile=aife),
                    **unknown_kw)
    # C3 : R6.xsd_path remplacé, exécution laissée F1BASE.
    _assert_refused(tmp_path / "c3", "XSD_RESOLUTION_INCONSISTENT",
                    _mutated(ok.trace, schema_resolution=replace(ok.trace.schema_resolution,
                                                                 xsd_path="schemas/OTHER.xsd")), **ok_kw)
    # C4 : résultats XSD retirés de la trace et des arguments, refus arbitraire à la place.
    c4_kw = {**xsd_kw, "xsd_result": None, "input_error": arbitrary}
    _assert_refused(tmp_path / "c4", "INPUT_ERROR_INCONSISTENT", _mutated(xsd.trace, xsd_result=None), **c4_kw)
    _assert_refused(tmp_path / "c4b", "XSD_RESULT_INCONSISTENT",
                    _mutated(xsd.trace, xsd_result=None, input_error=arbitrary), **c4_kw)
    # C5 : la trace conserve ses erreurs XSD, l'argument est remplacé par un refus arbitraire.
    _assert_refused(tmp_path / "c5", "INPUT_ERROR_INCONSISTENT", xsd.trace, **c4_kw)
    _assert_refused(tmp_path / "c5b", "XSD_RESULT_NOT_PUBLISHED", _mutated(xsd.trace, input_error=arbitrary), **c4_kw)
    # C6 : RuleError présents dans la trace, conformité COMPLIANT et argument vidé.
    assert tva.trace.rule_result.errors
    _assert_refused(tmp_path / "c6", "RULE_ERRORS_INCONSISTENT",
                    _mutated(tva.trace, compliance_status=ComplianceStatus.COMPLIANT),
                    **{**tva_kw, "rules_result": RulesValidationResult(errors=[])})
    # C7 : seul validation_level remplacé par NOT_STARTED.
    _assert_refused(tmp_path / "c7", "VALIDATION_LEVEL_INCONSISTENT",
                    _mutated(ok.trace, validation_level=ValidationLevel.NOT_STARTED), **ok_kw)
    # C8 : basename du XsdValidationResult remplacé, R6 / trace.xsd_used / kwarg inchangés.
    other_result = replace(ok.trace.xsd_result, xsd_used="OTHER.xsd")
    _assert_refused(tmp_path / "c8", "XSD_RESULT_INCONSISTENT", _mutated(ok.trace, xsd_result=other_result),
                    **{**ok_kw, "xsd_result": other_result})
    # C9 : profil retiré alors que R6/XSD/règles ont eu lieu.
    _assert_refused(tmp_path / "c9", "PROFILE_MISSING", _mutated(ok.trace, profile=None), **ok_kw)
    # Variantes : erreur métier altérée, ajoutée ou réordonnée dans l'argument publié.
    altered = [replace(e, message=e.message + " (altéré)") for e in tva.trace.rule_result.errors]
    _assert_refused(tmp_path / "c6b", "RULE_ERRORS_INCONSISTENT", tva.trace,
                    **{**tva_kw, "rules_result": RulesValidationResult(errors=altered)})
    _assert_refused(tmp_path / "c6c", "RULE_ERRORS_INCONSISTENT", ok.trace,
                    **{**ok_kw, "rules_result": RulesValidationResult(errors=list(tva.trace.rule_result.errors))})
    if len(tva.trace.rule_result.errors) > 1:
        reordered = list(reversed(tva.trace.rule_result.errors))
        _assert_refused(tmp_path / "c6d", "RULE_ERRORS_INCONSISTENT", tva.trace,
                        **{**tva_kw, "rules_result": RulesValidationResult(errors=reordered)})


def test_original_traces_and_faithful_copies_are_accepted(real_traces, tmp_path):
    """Témoins positifs : chaque trace réelle non modifiée et une copie fidèle
    de ses arguments reproduisent la même projection publique ; le kwarg
    `xsd_result` peut être omis après XSD réussi (résultat dans la trace)."""
    for name, (result, kwargs) in real_traces.items():
        expected = _projection(_assert_contract(result.report))
        again = _generate(tmp_path / name / "same", result.trace, **kwargs)
        assert _projection(_assert_contract(again)) == expected, name
        copied = _generate(tmp_path / name / "copy", copy.copy(result.trace), **_faithful_copy(kwargs))
        assert _projection(_assert_contract(copied)) == expected, name
    ok, ok_kw = real_traces["accepted"]
    assert ok_kw["xsd_result"] is ok.trace.xsd_result
    without = _generate(tmp_path / "accepted" / "without_kwarg", ok.trace, **{**ok_kw, "xsd_result": None})
    assert _projection(_assert_contract(without)) == _projection(ok.report)
    xsd, _ = real_traces["xsd_failed"]
    public = _assert_contract(xsd.report)
    assert [e["code"] for e in public["erreurs"]] == [e.code for e in xsd.trace.xsd_result.errors]
    assert public["nb_erreurs"] == len(xsd.trace.xsd_result.errors) >= 1 and public["xsd_status"] == "FAILED"


def test_legacy_creditnote_gate_and_xsd_technical_failure_publish_no_xsd(monkeypatch, tmp_path):
    """Refus CreditNote legacy (résultat de refus sans schéma chargé) et panne
    XSD après résolution R6 acceptée : NOT_RUN, aucun XSD inventé, régénération
    acceptée à l'identique."""
    result, kwargs = _capture(monkeypatch, FIXTURES / "creditnote_ubl.xml", output_dir=str(tmp_path / "base"),
                              service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    public = _assert_contract(result.report)
    assert result.trace.xsd_result is not None and result.trace.xsd_result.xsd_used is None
    assert kwargs["xsd_result"] is result.trace.xsd_result and result.trace.input_error is None
    assert public["xsd_status"] == "NOT_RUN" and public["xsd_used"] is None and public["sources_validation"] == {}
    assert public["profil"] == "UNSUPPORTED" and [e["code"] for e in public["erreurs"]] == ["UNSUPPORTED_DOCUMENT_TYPE"]
    again = _generate(tmp_path / "creditnote", result.trace, **kwargs)
    assert _projection(_assert_contract(again)) == _projection(result.report)
    # Un refus ne prouve jamais une exécution : sous NOT_RUN, un résultat portant
    # un basename est refusé, qu'il soit dans la trace (résultat non refus) ou
    # dans l'argument publié (clé legacy xsd_used contredisant la trace).
    executed = replace(result.trace.xsd_result, xsd_used=LEGACY_XSD)
    _assert_refused(tmp_path / "creditnote_trace", "XSD_RESULT_INCONSISTENT",
                    _mutated(result.trace, xsd_result=executed), **{**kwargs, "xsd_result": None})
    _assert_refused(tmp_path / "creditnote_arg", "XSD_USED_INCONSISTENT",
                    result.trace, **{**kwargs, "xsd_result": executed})
    monkeypatch.setattr(validator, "validate_xsd", _raise(RuntimeError("panne xsd")))
    failure, kwargs = _capture(monkeypatch, DATA_VALID, output_dir=str(tmp_path / "base_failure"),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert failure.trace.schema_resolution.supported is True and failure.trace.xsd_result is None
    public = _assert_contract(failure.report)
    assert public["processing_status"] == "TECHNICAL_FAILURE" and public["xsd_status"] == "NOT_RUN"
    assert public["xsd_used"] is None and public["sources_validation"] == {}
    again = _generate(tmp_path / "xsd_failure", failure.trace, **kwargs)
    assert _projection(_assert_contract(again)) == _projection(failure.report)


# ============================================================
# Correctif de cohérence V3 — P1–P5 : plafond déclaré, faits de parser,
# plan de rulesets, défaillance technique, refus métier ; chemins R9 préservés
# ============================================================
#
# Les captures sont réelles (moteur R9 ; un MonkeyPatch dédié par capture,
# intégralement restauré). Chaque contre-exemple modifie une seule relation
# d'une trace réelle ou d'une fixture directe cohérente et doit être refusé
# avant toute écriture ; chaque famille conserve ses témoins acceptés.

PARTIAL_RULESET_IDS = ("SYNTH_A", "SYNTH_B")
CEILINGS = {
    "not_started": ValidationLevel.NOT_STARTED, "detection_only": ValidationLevel.DETECTION_ONLY,
    "xsd_only": ValidationLevel.XSD_ONLY, "parsed": ValidationLevel.PARSED,
    "semantic": ValidationLevel.SEMANTIC_RULES, "full": ValidationLevel.FULL_PIPELINE,
}
EXPECTED_R9_PROJECTIONS = {
    "not_started": ("COMPLETED", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", []),
    "detection_only": ("COMPLETED", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", []),
    "xsd_only": ("COMPLETED", "NOT_EVALUATED", "XSD_ONLY", "PASSED", []),
    "parsed": ("COMPLETED", "NOT_EVALUATED", "PARSED", "PASSED", []),
    "semantic": ("COMPLETED", "COMPLIANT", "SEMANTIC_RULES", "PASSED", [BASELINE]),
    "full": ("COMPLETED", "COMPLIANT", "FULL_PIPELINE", "PASSED", [BASELINE]),
    "partial": ("TECHNICAL_FAILURE", "NOT_EVALUATED", "PARSED", "PASSED", ["SYNTH_A"]),
    "parser_failure": ("TECHNICAL_FAILURE", "NOT_EVALUATED", "XSD_ONLY", "PASSED", []),
    "r7_refused": ("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "XSD_ONLY", "PASSED", []),
    "binding_absent": ("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "XSD_ONLY", "PASSED", []),
    "parser_none": ("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "PARSED", "PASSED", []),
    "r8_refused": ("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "PARSED", "PASSED", []),
    "r6_refused": ("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", []),
}


def _capture_isolated(path, setup=None, **kwargs):
    """Capture réelle sous un MonkeyPatch dédié, restauré à la sortie (aucun
    monkeypatch résiduel entre deux captures)."""
    with pytest.MonkeyPatch.context() as mp:
        if setup is not None:
            setup(mp)
        return _capture(mp, path, **kwargs)


def _partial_rulesets():
    real = {r.ruleset_id: r for r in list_rulesets()}
    rulesets = dict(real)
    rulesets["SYNTH_A"] = replace(real[BASELINE], ruleset_id="SYNTH_A", compatible_profile_ids=("UBL_GENERIC_INVOICE",),
                                  implementation_ids=("BR-1", "BR-2"), code_list_refs=())
    rulesets["SYNTH_B"] = replace(real[BASELINE], ruleset_id="SYNTH_B", compatible_profile_ids=("UBL_GENERIC_INVOICE",),
                                  implementation_ids=("G1.07",), code_list_refs=())
    return rulesets


def _capped(result, level):
    """Copie de la trace réelle dont seul le plafond déclaré du profil change."""
    return _mutated(result.trace, profile=replace(result.trace.profile, max_validation_level=level))


@pytest.fixture
def r9_traces(tmp_path):
    """Chemins R9 réels : les six plafonds (NOT_STARTED publiant DETECTION_ONLY,
    DETECTION_ONLY, XSD_ONLY, PARSED, SEMANTIC_RULES avec ruleset achevé sans
    violation, FULL_PIPELINE legacy), panne partielle du dispatcher, panne
    parser legacy, refus R7, binding absent après résolution R7 supportée,
    parser retournant None (refus R8), refus R8 (registry de rulesets vide),
    refus R6 (profil PLANNED synthétique positivement résolu)."""
    def base(name):
        return str(tmp_path / "base" / name)

    def observed(mp):
        _synthetic_observation(mp, customization=None)

    rulesets_generic = {r.ruleset_id: r for r in list_rulesets()}
    rulesets_generic[BASELINE] = replace(rulesets_generic[BASELINE], compatible_profile_ids=("UBL_GENERIC_INVOICE",))
    partial_rulesets = _partial_rulesets()

    def partial_setup(mp):
        mp.setattr(dispatcher, "_real_registry", lambda: dict(partial_rulesets))
        observed(mp)
        _Spies(mp, rule_overrides={"G1.07": _raise(RuntimeError("panne"))})

    def binding_absent_setup(mp):
        mp.setattr(validator, "resolve_parser", lambda **kw: _parser_resolution())
        mp.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, None)

    def r7_refused_setup(mp):
        mp.setattr(validator, "resolve_parser", lambda **kw: _parser_resolution(supported=False))

    planned = _synthetic_profile("SYNTH_PLANNED_UBL_INVOICE", declared_rulesets=("EN16931_CORE_INVOICE",),
                                 profile_status=ProfileStatus.PLANNED, required_marker_ids=("SYNTH_CID",),
                                 detection_markers=(SYNTH_MARKER,))
    planned_registry = dict(_real_profiles())
    planned_registry[planned.profile_id] = planned
    legacy = dict(service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    return {
        "not_started": _capture_isolated(DATA_VALID, observed, output_dir=base("not_started"),
                                         registry=_generic_fallback_registry(ValidationLevel.NOT_STARTED)),
        "detection_only": _capture_isolated(DATA_VALID, observed, output_dir=base("detection_only"),
                                            registry=_generic_fallback_registry(ValidationLevel.DETECTION_ONLY)),
        "xsd_only": _capture_isolated(DATA_VALID, observed, output_dir=base("xsd_only"),
                                      registry=_generic_fallback_registry(ValidationLevel.XSD_ONLY)),
        "parsed": _capture_isolated(DATA_VALID, observed, output_dir=base("parsed"),
                                    registry=_generic_fallback_registry(ValidationLevel.PARSED)),
        "semantic": _capture_isolated(DATA_VALID, observed, output_dir=base("semantic"),
                                      registry=_generic_fallback_registry(ValidationLevel.SEMANTIC_RULES, (BASELINE,)),
                                      ruleset_registry=rulesets_generic),
        "full": _capture_isolated(DATA_VALID, output_dir=base("full"), **legacy),
        "partial": _capture_isolated(
            DATA_VALID, partial_setup, output_dir=base("partial"),
            registry=_generic_fallback_registry(ValidationLevel.FULL_PIPELINE, PARTIAL_RULESET_IDS),
            ruleset_registry=partial_rulesets),
        "parser_failure": _capture_isolated(
            DATA_VALID, lambda mp: _Spies(mp, parser_side_effect=_raise(RuntimeError("erreur test"))),
            output_dir=base("parser_failure"), **legacy),
        "r7_refused": _capture_isolated(DATA_VALID, r7_refused_setup, output_dir=base("r7_refused"), **legacy),
        "binding_absent": _capture_isolated(DATA_VALID, binding_absent_setup, output_dir=base("binding_absent"),
                                            **legacy),
        "parser_none": _capture_isolated(DATA_VALID, lambda mp: _Spies(mp, parser_side_effect=lambda path: None),
                                         output_dir=base("parser_none"), **legacy),
        "r8_refused": _capture_isolated(DATA_VALID, output_dir=base("r8_refused"), ruleset_registry={}, **legacy),
        "r6_refused": _capture_isolated(DATA_VALID, lambda mp: _synthetic_observation(mp),
                                        output_dir=base("r6_refused"), registry=planned_registry),
    }


def test_r9_legitimate_paths_are_accepted_and_regenerated_identically(r9_traces, tmp_path):
    """Témoins positifs : chaque chemin R9 réel est accepté par le générateur et
    régénéré à l'identique depuis sa trace ; les faits distinctifs des branches
    (plafond déclaré, résolution R7 supportée sans binding achevé, modèle None
    après parsing, refus R8 enregistré, panne partielle) sont ceux que les
    gardes P1–P5 doivent préserver."""
    assert set(r9_traces) == set(EXPECTED_R9_PROJECTIONS)
    traces = {}
    for name, (result, kwargs) in r9_traces.items():
        public = _assert_contract(result.report)
        assert (public["processing_status"], public["compliance_status"], public["validation_level"],
                public["xsd_status"], public["ruleset_used"]) == EXPECTED_R9_PROJECTIONS[name], name
        again = _generate(tmp_path / name, result.trace, **kwargs)
        assert _projection(_assert_contract(again)) == _projection(result.report), name
        traces[name] = result.trace
    for name, ceiling in CEILINGS.items():
        assert traces[name].profile.max_validation_level is ceiling, name
        assert traces[name].processing_status is ProcessingStatus.COMPLETED, name
    # Plafond NOT_STARTED : la détection réellement effectuée reste publiée (R9).
    assert traces["not_started"].validation_level is ValidationLevel.DETECTION_ONLY
    for name in ("not_started", "detection_only"):
        assert traces[name].schema_resolution is None and traces[name].technical_failure is None
    assert traces["xsd_only"].parser_resolution is None and traces["xsd_only"].parser_used is None
    assert traces["parsed"].parser_used == PARSER_ID_UBL_INVOICE and traces["parsed"].model_type == "Invoice"
    assert traces["parsed"].ruleset_resolution is None and traces["parsed"].rule_result is None
    assert traces["semantic"].ruleset_resolution.executable_rulesets == (BASELINE,)
    assert traces["semantic"].rule_result.errors == ()
    # Arrêts anticipés sous un plafond FULL_PIPELINE : jamais rejetés pour ne pas
    # avoir atteint le maximum.
    for name in ("partial", "parser_failure", "r7_refused", "binding_absent", "parser_none", "r8_refused"):
        assert traces[name].profile.max_validation_level is ValidationLevel.FULL_PIPELINE, name
        assert traces[name].validation_level is not ValidationLevel.FULL_PIPELINE, name
    partial = traces["partial"]
    assert partial.ruleset_resolution.executable_rulesets == PARTIAL_RULESET_IDS
    assert partial.rule_result.executed_rulesets == ("SYNTH_A",)
    assert partial.technical_failure.step == "dispatch_rules"
    assert (partial.technical_failure.ruleset_id, partial.technical_failure.implementation_id) == ("SYNTH_B", "G1.07")
    failure = traces["parser_failure"]
    assert failure.parser_resolution.supported is True and failure.parser_used is None
    assert failure.technical_failure.step == "parse" and failure.input_error.code == "IRR_TYPE"
    assert traces["r7_refused"].parser_resolution.supported is False and traces["r7_refused"].parser_used is None
    binding = traces["binding_absent"]
    assert binding.parser_resolution.supported is True and binding.parser_used is None
    assert binding.technical_failure is None and binding.ruleset_resolution is None
    none = traces["parser_none"]
    assert none.parser_used == PARSER_ID_UBL_INVOICE and none.model_type is None
    assert none.ruleset_resolution.supported is False
    r8 = traces["r8_refused"]
    assert r8.model_type == "Invoice" and r8.ruleset_resolution.supported is False
    assert r8.schema_resolution.supported is True and r8.parser_resolution.supported is True
    r6 = traces["r6_refused"]
    assert r6.schema_resolution.supported is False and r6.parser_resolution is None


def test_p1_ceiling_contradictions_are_refused(r9_traces, tmp_path):
    """P1 : plafond déclaré incompatible avec le niveau annoncé ou avec les faits
    d'étapes → VALIDATION_LEVEL_INCONSISTENT avant toute écriture."""
    ceiling, kwargs = _xsd_only_ceiling()
    _assert_contract(_generate(tmp_path / "positive", ceiling, **kwargs))
    # Cas minimal : seul le niveau passe de XSD_ONLY à PARSED (plafond XSD_ONLY, aucun parsing).
    _assert_refused(tmp_path / "minimal", "VALIDATION_LEVEL_INCONSISTENT",
                    _mutated(ceiling, validation_level=ValidationLevel.PARSED), **kwargs)
    # Plafond remplacé par un niveau inférieur aux faits réellement exécutés
    # (niveau au-delà du plafond, ou faits d'étapes interdits sous ce plafond).
    lowered = [
        ("parsed", ValidationLevel.NOT_STARTED), ("parsed", ValidationLevel.DETECTION_ONLY),
        ("parsed", ValidationLevel.XSD_ONLY),
        ("xsd_only", ValidationLevel.NOT_STARTED), ("xsd_only", ValidationLevel.DETECTION_ONLY),
        ("semantic", ValidationLevel.PARSED), ("semantic", ValidationLevel.XSD_ONLY),
        ("semantic", ValidationLevel.DETECTION_ONLY), ("semantic", ValidationLevel.NOT_STARTED),
        # Panne partielle PARSED avec ruleset achevé : exige une capacité sémantique.
        ("partial", ValidationLevel.PARSED),
        # Faits R7 / R8 enregistrés sous un plafond qui les interdit (niveau admis).
        ("parser_failure", ValidationLevel.XSD_ONLY), ("binding_absent", ValidationLevel.XSD_ONLY),
        ("r8_refused", ValidationLevel.PARSED),
        # FULL_PIPELINE atteint sous un plafond SEMANTIC_RULES (contrôle existant conservé).
        ("full", ValidationLevel.SEMANTIC_RULES),
    ]
    for name, level in lowered:
        result, kw = r9_traces[name]
        _assert_refused(tmp_path / f"{name}_{level.value}", "VALIDATION_LEVEL_INCONSISTENT",
                        _capped(result, level), **kw)
    # Arrêt au plafond (COMPLETED / NOT_EVALUATED avec refus) : le plafond déclaré
    # est le stade atteint ; un plafond relevé contredit l'arrêt enregistré.
    raised = [("xsd_only", ValidationLevel.PARSED), ("xsd_only", ValidationLevel.FULL_PIPELINE),
              ("parsed", ValidationLevel.SEMANTIC_RULES), ("parsed", ValidationLevel.FULL_PIPELINE),
              ("not_started", ValidationLevel.XSD_ONLY), ("detection_only", ValidationLevel.PARSED)]
    for name, level in raised:
        result, kw = r9_traces[name]
        _assert_refused(tmp_path / f"{name}_up_{level.value}", "VALIDATION_LEVEL_INCONSISTENT",
                        _capped(result, level), **kw)
    # Témoins : avant XSD, NOT_STARTED et DETECTION_ONLY sont des plafonds
    # équivalents (la détection effectuée reste publiée) ; une panne ou un refus
    # avant le plafond n'est jamais rejeté pour ne pas avoir atteint le maximum.
    for name, level in (("not_started", ValidationLevel.DETECTION_ONLY), ("detection_only", ValidationLevel.NOT_STARTED)):
        result, kw = r9_traces[name]
        public = _assert_contract(_generate(tmp_path / f"{name}_ok_{level.value}", _capped(result, level), **kw))
        assert public["validation_level"] == "DETECTION_ONLY" and public["max_validation_level"] == level.value
    for name, level in (("parser_failure", ValidationLevel.SEMANTIC_RULES), ("parser_failure", ValidationLevel.PARSED),
                        ("r8_refused", ValidationLevel.SEMANTIC_RULES), ("partial", ValidationLevel.SEMANTIC_RULES),
                        ("r6_refused", ValidationLevel.XSD_ONLY)):
        result, kw = r9_traces[name]
        public = _assert_contract(_generate(tmp_path / f"{name}_ok_{level.value}", _capped(result, level), **kw))
        assert public["max_validation_level"] == level.value and public["validation_level"] != level.value


def test_p2_parser_facts_contradictions_are_refused(r9_traces, tmp_path):
    """P2 : parsing annoncé incompatible avec les faits de parser, dans les deux
    sens (niveau sans parsing achevé ; faits de parsing sous un niveau XSD_ONLY ;
    `parser_used` sans résolution supportée ou d'un autre identifiant ; faits R8
    sans parsing). Un succès XSD ne prouve pas le parsing ; une résolution
    supportée ne prouve pas que son binding a terminé."""
    parsed, kw = r9_traces["parsed"]
    full, full_kw = r9_traces["full"]
    failure, failure_kw = r9_traces["parser_failure"]
    refused, refused_kw = r9_traces["r7_refused"]
    not_started, ns_kw = r9_traces["not_started"]
    cases = [
        ("no_resolution", _mutated(parsed.trace, parser_resolution=None), kw, "PARSER_INCONSISTENT"),
        ("no_parser_used", _mutated(parsed.trace, parser_used=None), kw, "PARSER_INCONSISTENT"),
        ("other_parser", _mutated(parsed.trace, parser_used="other_parser"), kw, "PARSER_INCONSISTENT"),
        ("no_facts_parsed", _mutated(parsed.trace, parser_resolution=None, parser_used=None, model_type=None), kw,
         "VALIDATION_LEVEL_INCONSISTENT"),
        ("no_facts_full", _mutated(full.trace, parser_resolution=None, parser_used=None, model_type=None), full_kw,
         "PARSER_INCONSISTENT"),
        ("level_lowered", _mutated(parsed.trace, validation_level=ValidationLevel.XSD_ONLY), kw,
         "VALIDATION_LEVEL_INCONSISTENT"),
        ("model_without_parsing", _mutated(failure.trace, model_type="Invoice"), failure_kw, "PARSER_INCONSISTENT"),
        ("rulesets_without_parsing", _mutated(failure.trace, ruleset_resolution=_refused_rulesets()), failure_kw,
         "PARSER_INCONSISTENT"),
        ("resolution_before_xsd",
         _mutated(_capped(not_started, ValidationLevel.FULL_PIPELINE), parser_resolution=_parser_resolution()),
         ns_kw, "PARSER_INCONSISTENT"),
        ("refused_but_completed", _mutated(parsed.trace, parser_resolution=_parser_resolution(supported=False)), kw,
         "PARSER_INCONSISTENT"),
        ("supported_without_id",
         _mutated(parsed.trace, parser_resolution=ParserResolution(parser_id=None, supported=True,
                                                                    reason=ResolutionReason.OK)),
         kw, "PARSER_INCONSISTENT"),
        ("parsed_after_refusal", _mutated(refused.trace, parser_used=PARSER_ID_UBL_INVOICE), refused_kw,
         "PARSER_INCONSISTENT"),
    ]
    for name, trace, kwargs, code in cases:
        _assert_refused(tmp_path / name, code, trace, **kwargs)
    # Témoin : `model_type=None` après un binding ayant retourné None (refus R8
    # réel, UNSUPPORTED_PROFILE / PARSED) reste accepté ; jamais imposé non None.
    none, none_kw = r9_traces["parser_none"]
    assert none.trace.model_type is None and none.trace.parser_used == PARSER_ID_UBL_INVOICE
    public = _assert_contract(_generate(tmp_path / "parser_none_witness", none.trace, **none_kw))
    assert public["processing_status"] == "UNSUPPORTED_PROFILE" and public["validation_level"] == "PARSED"


def test_p2_parser_resolution_structure_contradictions_are_refused(r9_traces, tmp_path):
    """P2 (complément) : structure de la résolution R7 enregistrée. Supportée ⇒
    identifiant non vide et reason=OK ; refusée ⇒ parser_id=None et raison typée,
    non-None, différente de OK. Chaque cas modifie un seul champ d'une résolution
    réelle (témoin PARSED supporté, témoin refus R7). Témoins préservés : parser
    supporté et utilisé, binding absent après résolution supportée, refus R7
    cohérent, parser retournant None (model_type=None), panne parser legacy."""
    parsed, kw = r9_traces["parsed"]
    refused, refused_kw = r9_traces["r7_refused"]
    supported = parsed.trace.parser_resolution
    rejected = refused.trace.parser_resolution
    assert supported == ParserResolution(parser_id=PARSER_ID_UBL_INVOICE, supported=True, reason=ResolutionReason.OK)
    assert rejected == ParserResolution(parser_id=None, supported=False,
                                        reason=ResolutionReason.PARSER_NOT_AVAILABLE)
    cases = [
        ("supported_reason_not_available", parsed, kw,
         replace(supported, reason=ResolutionReason.PARSER_NOT_AVAILABLE)),
        ("refused_with_parser_id", refused, refused_kw, replace(rejected, parser_id=PARSER_ID_UBL_INVOICE)),
        ("refused_reason_ok", refused, refused_kw, replace(rejected, reason=ResolutionReason.OK)),
        ("refused_reason_none", refused, refused_kw, replace(rejected, reason=None)),
        ("supported_reason_none", parsed, kw, replace(supported, reason=None)),
    ]
    for name, result, kwargs, resolution in cases:
        _assert_refused(tmp_path / name, "PARSER_INCONSISTENT",
                        _mutated(result.trace, parser_resolution=resolution), **kwargs)
    for name in ("parsed", "binding_absent", "r7_refused", "parser_none", "parser_failure"):
        result, kwargs = r9_traces[name]
        again = _generate(tmp_path / f"{name}_witness", result.trace, **kwargs)
        assert _projection(_assert_contract(again)) == _projection(result.report), name


def test_p3_ruleset_plan_contradictions_are_refused(r9_traces, tmp_path):
    """P3 : rulesets achevés incompatibles avec la résolution R8 enregistrée
    (résolution absente, refusée, plan différent ; panne partielle hors préfixe
    strict du plan ; dispatch après refus ; COMPLETED sans dispatch après une
    résolution exécutable) et invariants structurels R8."""
    full, kw = r9_traces["full"]
    partial, pkw = r9_traces["partial"]
    parsed, parsed_kw = r9_traces["parsed"]
    r8, r8_kw = r9_traces["r8_refused"]
    plan_cases = [
        ("no_resolution", _mutated(full.trace, ruleset_resolution=None), kw),
        ("refused_resolution", _mutated(full.trace, ruleset_resolution=_refused_rulesets()), kw),
        ("plan_other", _mutated(full.trace, ruleset_resolution=_ruleset_resolution(("OTHER",))), kw),
        ("plan_superset", _mutated(full.trace, ruleset_resolution=_ruleset_resolution((BASELINE, "OTHER"))), kw),
        ("partial_not_prefix", _mutated(partial.trace, rule_result=_rule_result(executed=("SYNTH_B",))), pkw),
        ("partial_complete", _mutated(partial.trace, rule_result=_rule_result(executed=PARTIAL_RULESET_IDS)), pkw),
        ("partial_plan_shrunk", _mutated(partial.trace, ruleset_resolution=_ruleset_resolution(("SYNTH_A",))), pkw),
        ("completed_without_dispatch",
         _mutated(_capped(parsed, ValidationLevel.FULL_PIPELINE), ruleset_resolution=_ruleset_resolution((BASELINE,))),
         parsed_kw),
        ("dispatch_after_refusal", _mutated(r8.trace, rule_result=_rule_result()), r8_kw),
    ]
    for name, trace, kwargs in plan_cases:
        _assert_refused(tmp_path / name, "RULESET_PLAN_INCONSISTENT", trace, **kwargs)
    structural = [
        ("refused_with_plan", RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(BASELINE,),
                                                supported=False, reason=ResolutionReason.RULESET_NOT_IMPLEMENTED)),
        ("supported_without_plan", RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(),
                                                     supported=True, reason=ResolutionReason.OK)),
        ("supported_wrong_reason", RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(BASELINE,),
                                                     supported=True, reason=ResolutionReason.RULESET_NOT_IMPLEMENTED)),
        ("plan_not_declared", RulesetResolution(declared_rulesets=("OTHER",), executable_rulesets=(BASELINE,),
                                                supported=True, reason=ResolutionReason.OK)),
        ("refused_reason_ok", RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(),
                                                supported=False, reason=ResolutionReason.OK)),
        ("refused_without_reason", RulesetResolution(declared_rulesets=(BASELINE,), executable_rulesets=(),
                                                     supported=False, reason=None)),
    ]
    for name, resolution in structural:
        _assert_refused(tmp_path / name, "RULESET_RESOLUTION_INCONSISTENT",
                        _mutated(full.trace, ruleset_resolution=resolution), **kw)
    # Témoins : déduplication stable du plan (identique au dispatcher) respectée ;
    # panne partielle réelle (préfixe strict, résultat partiel) acceptée.
    duplicated = _ruleset_resolution((BASELINE, BASELINE), declared=(BASELINE,))
    again = _generate(tmp_path / "deduplicated", _mutated(full.trace, ruleset_resolution=duplicated), **kw)
    assert _projection(_assert_contract(again)) == _projection(full.report)
    public = _assert_contract(_generate(tmp_path / "partial_witness", partial.trace, **pkw))
    assert public["ruleset_used"] == ["SYNTH_A"] and public["processing_status"] == "TECHNICAL_FAILURE"


def test_p4_technical_failure_contradictions_are_refused(r9_traces, tmp_path):
    """P4 : statut technique incompatible avec la défaillance conservée (fait
    absent ou structurellement invalide, fait présent hors TECHNICAL_FAILURE,
    défaillance sans erreur publique, ruleset en panne différent du premier
    ruleset non achevé du plan). Le message parser legacy (IRR_TYPE) reste admis."""
    failure, kw = r9_traces["parser_failure"]
    full, full_kw = r9_traces["full"]
    partial, pkw = r9_traces["partial"]
    r8, r8_kw = r9_traces["r8_refused"]
    assert failure.trace.input_error.code == "IRR_TYPE"
    inconsistent = [
        ("missing_fact", _mutated(failure.trace, technical_failure=None), kw),
        ("completed_with_fact", _mutated(full.trace, technical_failure=_failure("parse")), full_kw),
        ("unsupported_with_fact", _mutated(r8.trace, technical_failure=_failure("resolve_rulesets")), r8_kw),
        ("failure_without_public_error", _mutated(failure.trace, input_error=None), {**kw, "input_error": None}),
        ("partial_wrong_ruleset",
         _mutated(partial.trace, technical_failure=replace(partial.trace.technical_failure, ruleset_id="SYNTH_A")),
         pkw),
        ("partial_without_ruleset",
         _mutated(partial.trace, technical_failure=replace(partial.trace.technical_failure, ruleset_id=None)), pkw),
    ]
    for name, trace, kwargs in inconsistent:
        _assert_refused(tmp_path / name, "TECHNICAL_FAILURE_INCONSISTENT", trace, **kwargs)
    invalid = [
        ("bogus", "BOGUS"),
        ("cause_not_exception", replace(failure.trace.technical_failure, cause="texte")),
        ("empty_step", replace(failure.trace.technical_failure, step="")),
        ("empty_ruleset_id", replace(failure.trace.technical_failure, ruleset_id="")),
    ]
    for name, fact in invalid:
        _assert_refused(tmp_path / name, "EXECUTION_TRACE_STATUS_INVALID",
                        _mutated(failure.trace, technical_failure=fact), **kw)
    # Témoin : la cause reste en mémoire, jamais sérialisée.
    public = _assert_contract(_generate(tmp_path / "witness", failure.trace, **kw))
    assert "erreur test" in public["erreurs"][0]["message"] and "RuntimeError(" not in json.dumps(public)


def test_p5_unsupported_profile_contradictions_are_refused(r9_traces, tmp_path):
    """P5 : refus métier incompatible avec la résolution enregistrée au stade
    réellement atteint (refus R8 après parsing avec résolution supportée ou
    absente ; refus R7 sans résolution R7 ; refus R6 sans résolution ou avec
    résolution acceptée ; refus sans profil). R6/R7 restent légitimement
    supportés lors d'un refus ultérieur."""
    r8, kw = r9_traces["r8_refused"]
    full, full_kw = r9_traces["full"]
    binding, binding_kw = r9_traces["binding_absent"]
    r6, r6_kw = r9_traces["r6_refused"]
    assert full.trace.ruleset_resolution.supported is True
    cases = [
        # Cas minimal P5 : résolution R8 refusée remplacée par celle, exécutable, d'une trace AIFE réussie.
        ("r8_supported_resolution", _mutated(r8.trace, ruleset_resolution=full.trace.ruleset_resolution), kw),
        ("r8_without_resolution", _mutated(r8.trace, ruleset_resolution=None), kw),
        ("r8_with_dispatch_result", _mutated(r8.trace, ruleset_resolution=full.trace.ruleset_resolution,
                                             rule_result=full.trace.rule_result), kw),
        ("r7_stage_without_resolution", _mutated(binding.trace, parser_resolution=None), binding_kw),
        ("r6_stage_without_resolution", _mutated(r6.trace, schema_resolution=None), r6_kw),
        ("r6_stage_supported_resolution", _mutated(r6.trace, schema_resolution=_resolution_for(r6.trace.profile)),
         r6_kw),
        ("without_profile", _mutated(r6.trace, profile=None), r6_kw),
    ]
    for name, trace, kwargs in cases:
        _assert_refused(tmp_path / name, "UNSUPPORTED_PROFILE_INCONSISTENT", trace, **kwargs)
    # Gardes antérieures (documentées) : un refus sans entrée d'erreur est arrêté
    # par REJECTION_WITHOUT_ERROR_ENTRY ; des faits R8 sans parsing par PARSER_INCONSISTENT.
    _assert_refused(tmp_path / "no_error_entry", "REJECTION_WITHOUT_ERROR_ENTRY",
                    _mutated(r8.trace, input_error=None), **{**kw, "input_error": None})
    _assert_refused(tmp_path / "r7_stage_with_r8_facts", "PARSER_INCONSISTENT",
                    _mutated(binding.trace, ruleset_resolution=_refused_rulesets()), **binding_kw)
    # Chemins R9 préservés : R6/R7 supportés lors d'un refus R8 ; R7 supportée
    # avec binding absent → UNSUPPORTED_PROFILE / XSD_ONLY ; refus R7 ; parser None.
    assert r8.trace.schema_resolution.supported is True and r8.trace.parser_resolution.supported is True
    assert binding.trace.parser_resolution.supported is True and binding.trace.validation_level is ValidationLevel.XSD_ONLY
    for name in ("r8_refused", "binding_absent", "r7_refused", "parser_none", "r6_refused"):
        result, kwargs = r9_traces[name]
        public = _assert_contract(_generate(tmp_path / f"{name}_witness", result.trace, **kwargs))
        assert public["processing_status"] == "UNSUPPORTED_PROFILE" and public["ruleset_used"] == []


def test_rule_errors_without_completed_ruleset_are_refused(real_traces, tmp_path):
    """Négatif dédié RULE_RESULT_INCONSISTENT : des RuleError tracées sans aucun
    ruleset achevé (le dispatcher ne produit jamais ce cas : conservation
    atomique par ruleset)."""
    tva, kwargs = real_traces["rules_rejected"]
    assert tva.trace.rule_result.errors
    orphan = RuleValidationResult(errors=tva.trace.rule_result.errors, executed_rulesets=(),
                                  executed_implementation_ids=())
    _assert_refused(tmp_path, "RULE_RESULT_INCONSISTENT", _mutated(tva.trace, rule_result=orphan), **kwargs)


def test_new_serialization_goes_through_the_single_generator(tmp_path):
    source = Path(validator.__file__).read_text(encoding="utf-8")
    assert source.count("execution_trace=trace") == 1
    assert "json.dump" not in source and "MULTIPROFILE_KEYS" not in source
    generator = Path(validator.generate_report.__code__.co_filename).read_text(encoding="utf-8")
    assert generator.count("json.dump(") == 1
    assert "schema_used" not in generator.replace("aucun `schema_used`", "")
