# tests/test_ubl_creditnote.py
# R13 — support technique du profil EN16931_CORE_UBL_CREDITNOTE (C1..C5) :
# ressource XSD OASIS, politique UBLVersionID (HD-P02-04, option A pour les
# espaces de bord), cible explicite et contexte interne confirmé (INC-1, INC-2),
# provenance (INC-5), parser/modèle CreditNote, rapport PARSED / NOT_EVALUATED.
# Aucune règle métier n'est exécutée en R13 : les tests le vérifient.
#
# Les fixtures tests/fixtures/creditnote/cn_*.xml sont synthétiques (données
# fictives) ; leur catalogue est CATALOGUE_FIXTURES_CREDITNOTE.csv.

import csv
import dataclasses
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from models.credit_note import CreditNote, MonetaryAmount
from parsers.ubl_creditnote_parser import CreditNoteParsingError, parse_ubl_creditnote
from parsers.ubl_parser import parse_ubl
from pipeline import validator
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, PARSER_ID_UBL_INVOICE
from pipeline.schema_resolver import resolve_schema
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import detect_document, inspect_document, resolve_profile
from profiles.models import (
    ComplianceStatus,
    DetectionReason,
    ProcessingStatus,
    ProfileStatus,
    ResolutionReason,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
)
from profiles.registry import (
    ResourceDescriptor,
    ResourceInventory,
    compute_sha256,
    get_profile,
    list_profiles,
    load_resource_inventory,
)
from profiles.resolution_context import (
    INTERNAL_CONTEXT_LABEL,
    TARGET_PROVENANCE_DETECTION,
    TARGET_PROVENANCE_EXPLICIT_CONFIRMED,
    UBL_VERSION_ABSENT,
    UBL_VERSION_DECLARED_2_0,
    UBL_VERSION_DECLARED_2_1,
    UBL_VERSION_EDGE_WHITESPACE,
    UBL_VERSION_EMPTY,
    UBL_VERSION_HIGHER_THAN_2_1,
    UBL_VERSION_MALFORMED,
    UBL_VERSION_MULTIPLE,
    UBL_VERSION_OUT_OF_POLICY,
    UblVersionDeclaration,
    ValidationTargetContext,
    evaluate_ubl_version_policy,
    is_target_compatible,
)
from rules.dispatcher import available_code_list_ids
from rules.ruleset_registry import list_rulesets
from rules.ruleset_resolver import resolve_rulesets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
PROFILE_ID = "EN16931_CORE_UBL_CREDITNOTE"
XSD_NAME = "UBL-CreditNote-2.1.xsd"
XSD_PATH = "schemas/oasis_ubl_2_1/maindoc/UBL-CreditNote-2.1.xsd"
XSD_SHA256 = "a54651b1225052f811bf2ba01346f13f2454e7cc3e0be290c91dd680dc7b7b1a"
MARKER_ID = "MK_EN16931_UBL_CN_CUSTOMIZATIONID_EXACT"
DATA_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
# R15 : la facture AIFE (DATA_INVOICE) porte le marqueur exact du profil
# EN16931_CORE_UBL_INVOICE et est désormais reconnue en détection automatique.
# Les tests dont l'objet est « facture dont le profil n'est pas reconnu »
# utilisent la même facture sans identification de profil.
INVOICE_PROFILE_ID = "EN16931_CORE_UBL_INVOICE"
INVOICE_XSD_NAME = "UBL-Invoice-2.1.xsd"
INVOICE_XSD_PATH = "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd"
INVOICE_SANS_PROFIL = PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"
TARGET = ValidationTargetContext(profile_id=PROFILE_ID)
BASELINE_RULESET = "AIFE_BASE_INVOICE_V3_19"
# 22 fixtures R13 + fixtures R14 (cn_r14_*.xml, cn_frontiere_*.xml).
EXPECTED_FIXTURE_COUNT = 22 + 10 + 13 + 10 + 7 + 14 + 9 + 5 + 1 + 1  # R13 + lots 1 à 5 + corrections + occurrences répétables + affichage + nom du rapport


class Spies:
    """Compte les appels réels des étapes sensibles (comportement conservé)."""

    def __init__(self, monkeypatch):
        self.calls = {}

        def wrap(name, real):
            def spy(*args, **kwargs):
                self.calls[name] = self.calls.get(name, 0) + 1
                return real(*args, **kwargs)
            return spy

        monkeypatch.setattr(validator, "_validate_selected_xsd", wrap("xsd", validator._validate_selected_xsd))
        monkeypatch.setattr(validator, "validate_xsd", wrap("legacy_xsd", validator.validate_xsd))
        monkeypatch.setattr(validator, "resolve_rulesets", wrap("resolve_rulesets", validator.resolve_rulesets))
        monkeypatch.setattr(validator, "dispatch_rules", wrap("dispatch_rules", validator.dispatch_rules))
        monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, wrap("creditnote_parser", parse_ubl_creditnote))
        monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, wrap("invoice_parser", parse_ubl))

    def count(self, name):
        return self.calls.get(name, 0)


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _codes(report):
    return [error["code"] for error in report["erreurs"]]


def _legacy_service_detection(path):
    """Détection telle que le service historique AIFE BASE la demande (R15) : le
    document n'est pas soumis à la reconnaissance du profil du noyau EN 16931."""
    return resolve_profile(
        inspect_document(path),
        profiles=validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None),
    )


def _registry_with_parsed_ceiling():
    """Registre réel où seul le plafond du profil CreditNote est ramené à
    PARSED (état livré par R13). Depuis R14 lot 1 le plafond réel est
    SEMANTIC_RULES ; les tests de la capacité technique R13 (arrêt au plafond
    PARSED, conformité non évaluée) gardent leurs assertions d'origine sous ce
    registre injecté. Le comportement réel avec règles est couvert par
    tests/test_creditnote_rules.py."""
    registry = {p.profile_id: p for p in list_profiles()}
    registry[PROFILE_ID] = dataclasses.replace(
        registry[PROFILE_ID], max_validation_level=ValidationLevel.PARSED)
    return registry


# ============================================================
# C1 — ressource XSD OASIS : fermeture, hachages, isolement des XSD AIFE
# ============================================================

def test_c1_oasis_closure_is_inventoried_hashed_and_isolated_from_aife_schemas():
    inventory = load_resource_inventory()
    main = inventory.get_enabled("EN16931_UBL_CREDITNOTE_SCHEMA")
    assert main.relative_path == XSD_PATH and main.sha256 == XSD_SHA256
    assert compute_sha256(PROJECT_ROOT / XSD_PATH) == XSD_SHA256
    closure = {d.relative_path for d in inventory.resources.values() if d.relative_path.startswith("schemas/oasis_ubl_2_1/")}
    on_disk = {p.relative_to(PROJECT_ROOT).as_posix() for p in (PROJECT_ROOT / "schemas" / "oasis_ubl_2_1").rglob("*.xsd")}
    # R15 : le schéma principal OASIS UBL 2.1 Invoice rejoint le même dossier
    # (15 fichiers, avant R15 : 14) ; les 13 imports communs sont inchangés.
    assert closure == on_disk and len(closure) == 15
    assert {p for p in closure if "/maindoc/" in p} == {XSD_PATH, INVOICE_XSD_PATH}
    assert len({p for p in closure if "/common/" in p}) == 13
    for descriptor in inventory.resources.values():
        assert descriptor.validate(PROJECT_ROOT).is_file()
    # Les XSD AIFE restent à leur place et sous leurs empreintes inventoriées ;
    # la variante AIFE de UBL-UnqualifiedDataTypes n'est pas remplacée par OASIS.
    aife_udt = PROJECT_ROOT / "schemas" / "common" / "UBL-UnqualifiedDataTypes-2.1.xsd"
    oasis_udt = PROJECT_ROOT / "schemas" / "oasis_ubl_2_1" / "common" / "UBL-UnqualifiedDataTypes-2.1.xsd"
    assert aife_udt.is_file() and compute_sha256(aife_udt) != compute_sha256(oasis_udt)
    assert inventory.resources["AIFE_BASE_CREDITNOTE_SCHEMA"].enabled is False
    assert inventory.resources["AIFE_BASE_CREDITNOTE_SCHEMA"].relative_path == "schemas/F1BASE_UBL-CreditNote-2.1.xsd"


def test_c5_profile_status_ceiling_markers_and_default_off_rulesets():
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R14 lot 1 : plafond SEMANTIC_RULES et ruleset activé avec les 8
    # implémentations du lot (R13 : plafond PARSED, ruleset désactivé et vide).
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.required_marker_ids == (MARKER_ID,)
    assert profile.declared_rulesets == ("EN16931_CORE_CREDITNOTE",)
    ruleset = {r.ruleset_id: r for r in list_rulesets()}["EN16931_CORE_CREDITNOTE"]
    assert ruleset.enabled is True and len(ruleset.implementation_ids) >= 8
    assert all(i.startswith("EN16931-CN.") for i in ruleset.implementation_ids)
    # INC-6 : AIFE CreditNote jamais activé ni substitué.
    assert get_profile("AIFE_BASE_UBL_CREDITNOTE").profile_status is ProfileStatus.PLANNED
    assert [p.profile_id for p in list_profiles() if p.profile_status is ProfileStatus.SUPPORTED] == []


def test_closed_enumerations_are_unchanged():
    # NR-07 : aucune valeur ajoutée aux vocabulaires fermés par R13.
    assert [v.value for v in SyntaxVersion] == ["UBL_2_1", "CII_D16B", "CII_D22B", "UNKNOWN"]
    assert [v.value for v in DetectionReason] == [
        "UNKNOWN_PROFILE", "PROFILE_MARKERS_INSUFFICIENT", "AMBIGUOUS_PROFILE"]
    assert [v.value for v in ResolutionReason] == [
        "OK", "UNKNOWN_PROFILE", "UNSUPPORTED_PROFILE", "DOCUMENT_TYPE_UNSUPPORTED", "SYNTAX_VERSION_UNKNOWN",
        "SCHEMA_NOT_DECLARED", "SCHEMA_FILE_MISSING", "SCHEMA_HASH_MISMATCH", "PARSER_NOT_AVAILABLE",
        "RULESET_NOT_IMPLEMENTED", "RULESET_INCOMPATIBLE"]


# ============================================================
# Parcours nominal : détection → contexte interne → XSD → parser → PARSED
# ============================================================

def test_ubl_creditnote(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path, registry=_registry_with_parsed_ceiling())
    trace = result.trace
    # P2 : détection positive par le marqueur exact ; version observée jamais fabriquée.
    assert trace.detection.resolved_profile_id == PROFILE_ID
    assert trace.detection.matched_markers == (MARKER_ID,)
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    # P3 : contexte interne confirmé, sans cible utilisateur (INC-2, INC-5).
    assert trace.service_context is None and trace.requested_target is None
    assert trace.internal_target_context == INTERNAL_CONTEXT_LABEL
    assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    assert trace.target_provenance == TARGET_PROVENANCE_DETECTION
    assert trace.detected_profile_id == trace.selected_profile_id == PROFILE_ID
    # P4..P6 : schéma, XSD, parser — une fois chacun, dans cet ordre.
    assert trace.executed_steps == [
        validator.STEP_CHECK_FILE, validator.STEP_DETECTION, validator.STEP_INVENTORY,
        validator.STEP_SCHEMA_RESOLUTION, validator.STEP_XSD, validator.STEP_PARSER_RESOLUTION,
        validator.STEP_PARSE, validator.STEP_REPORT,
    ]
    assert spies.count("xsd") == 1 and spies.count("creditnote_parser") == 1
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.validation_level is ValidationLevel.PARSED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.technical_failure is None


def test_creditnote_xsd_valid(tmp_path):
    result = _run("cn_en16931_valide.xml", tmp_path, registry=_registry_with_parsed_ceiling())
    trace, report = result.trace, result.report
    assert trace.schema_resolution.supported is True and trace.schema_resolution.reason is ResolutionReason.OK
    assert trace.schema_resolution.schema_ref == "EN16931_UBL_CREDITNOTE_SCHEMA"
    assert trace.schema_resolution.xsd_path == XSD_PATH
    # Version du schéma sélectionné ≠ version observée (jamais falsifiée).
    assert trace.schema_resolution.syntax_version is SyntaxVersion.UBL_2_1
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert trace.xsd_status is XsdStatus.PASSED and trace.xsd_used == XSD_NAME
    assert trace.xsd_result.is_valid is True and trace.xsd_result.errors == []
    assert report["xsd_used"] == XSD_NAME and report["xsd_status"] == "PASSED"
    assert report["syntax_version"] == "UBL_2_1"
    # Source publiée = artefact réellement exécuté, sans attribution AIFE.
    assert report["sources_validation"] == {"xsd": XSD_NAME}


def test_creditnote_xsd_invalid(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_erreur_xsd_balise_manquante.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.detection.resolved_profile_id == PROFILE_ID
    assert trace.xsd_status is XsdStatus.FAILED and trace.xsd_used == XSD_NAME
    assert trace.validation_level is ValidationLevel.XSD_ONLY
    assert trace.compliance_status is ComplianceStatus.NON_COMPLIANT
    assert trace.processing_status is ProcessingStatus.COMPLETED
    # Arrêt immédiat : ni parser, ni résolution de rulesets, ni règle.
    assert spies.count("creditnote_parser") == 0 and spies.count("invoice_parser") == 0
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert trace.parser_resolution is None and trace.model_type is None
    assert report["code_statut"] == 251 and report["facture_id"] == "AV-2026-0042"
    assert _codes(report) == ["IRR_SYNTAX"]
    error = report["erreurs"][0]
    assert "cbc:PayableAmount" in error["message"]
    assert "/CreditNote/cac:LegalMonetaryTotal" in error["message"]
    assert "cbc:PayableAmount" in error["recommandation"]
    # Une erreur de structure reste une erreur XSD : jamais un code métier.
    assert report["ruleset_used"] == []


def test_creditnote_multiple_xsd_errors_are_all_listed_and_stop_before_rules(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    report = _run("cn_en16931_erreurs_xsd_multiples.xml", tmp_path).report
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert len(report["erreurs"]) >= 2 and set(_codes(report)) == {"IRR_SYNTAX"}
    assert report["nb_erreurs"] == len(report["erreurs"])
    joined = " ".join(error["message"] for error in report["erreurs"])
    assert "cbc:IssueDate" in joined and "cbc:PayableAmount" in joined
    assert spies.count("creditnote_parser") == 0 and spies.count("dispatch_rules") == 0


@pytest.mark.parametrize("name", [
    "cn_en16931_erreur_xsd_balise_manquante.xml", "cn_en16931_erreurs_xsd_multiples.xml",
])
def test_creditnote_xsd_messages_never_attribute_the_document_to_aife_or_invoice(tmp_path, name):
    report = _run(name, tmp_path).report
    for error in report["erreurs"]:
        text = f"{error['message']} {error.get('recommandation') or ''}"
        assert "AIFE" not in text and "F1BASE" not in text
        assert "facture" not in text.lower()


def test_creditnote_not_invoice_parser(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path)
    assert spies.count("creditnote_parser") == 1 and spies.count("invoice_parser") == 0
    assert result.trace.parser_used == PARSER_ID_UBL_CREDITNOTE
    assert result.trace.model_type == "CreditNote"
    # Le parser CreditNote refuse une facture ; le parser Invoice n'est pas le sien.
    with pytest.raises(CreditNoteParsingError):
        parse_ubl_creditnote(str(DATA_INVOICE))
    assert PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE] is not PARSER_BINDINGS[PARSER_ID_UBL_INVOICE]


def test_no_invoice_rules(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_multi_taux_remises_devises.xml", tmp_path)
    trace = result.trace
    # R14 lot 1 : le ruleset CreditNote s'exécute (R13 : aucune résolution ni
    # dispatch). Invariant conservé et renforcé : aucun ruleset ni aucune
    # implémentation Invoice / AIFE n'est exécuté sur un avoir.
    assert spies.count("resolve_rulesets") == 1 and spies.count("dispatch_rules") == 1
    assert trace.ruleset_used == ("EN16931_CORE_CREDITNOTE",)
    assert result.report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"]
    assert trace.rule_result.executed_rulesets == ("EN16931_CORE_CREDITNOTE",)
    assert all(i.startswith("EN16931-CN.") for i in trace.rule_result.executed_implementation_ids)
    historical = {r.ruleset_id: r for r in list_rulesets()}[BASELINE_RULESET].implementation_ids
    assert not set(historical) & set(trace.rule_result.executed_implementation_ids)
    assert spies.count("invoice_parser") == 0
    assert BASELINE_RULESET not in json.dumps(result.report, ensure_ascii=False)


def test_report_parsed_not_evaluated(tmp_path):
    result = _run("cn_en16931_valide.xml", tmp_path, registry=_registry_with_parsed_ceiling())
    report = result.report
    assert report["processing_status"] == "COMPLETED"
    assert report["validation_level"] == "PARSED"
    assert report["compliance_status"] == "NOT_EVALUATED"
    assert report["xsd_status"] == "PASSED" and report["ruleset_used"] == []
    assert report["profile_id"] == PROFILE_ID and report["profile_status"] == "PARTIALLY_SUPPORTED"
    assert report["max_validation_level"] == "PARSED"
    assert report["container_format"] == "XML" and report["syntax"] == "UBL"
    assert report["document_type"] == "CreditNote"
    # L'identifiant publié est le numéro de l'avoir (adaptateur typé).
    assert report["facture_id"] == "AV-2026-0042"
    # Conformité non évaluée : jamais 250 ; l'entrée explique l'arrêt au plafond.
    assert report["code_statut"] == 251 and _codes(report) == ["MAX_VALIDATION_LEVEL_REACHED"]
    entry = report["erreurs"][0]
    assert "Validation XSD et lecture du document réussies" in entry["message"]
    assert "aucune règle métier n'a été évaluée" in entry["message"]
    assert entry["recommandation"].startswith("Aucune correction du document n'est demandée")
    # Rapport réellement écrit, relisible, sans chemin interne publié.
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["validation_level"] == "PARSED" and "_filepath" not in written
    assert str(PROJECT_ROOT) not in json.dumps(written, ensure_ascii=False)


# ============================================================
# C2 — UBLVersionID : trois verdicts séparés (UV-01..UV-11), option A
# ============================================================

UV_MATRIX = [
    # id, fixture, classe, schéma sélectionné, ruleset autorisable, code de refus
    ("UV-01", "cn_en16931_valide.xml", UBL_VERSION_ABSENT, True, True, None),
    ("UV-02", "cn_en16931_ubl_2_0.xml", UBL_VERSION_DECLARED_2_0, True, False, None),
    ("UV-03", "cn_en16931_valide_ubl_2_1.xml", UBL_VERSION_DECLARED_2_1, True, True, None),
    ("UV-04", "cn_en16931_ubl_2_2.xml", UBL_VERSION_HIGHER_THAN_2_1, False, False, "UNSUPPORTED_PROFILE"),
    ("UV-05", "cn_en16931_ubl_vide.xml", UBL_VERSION_EMPTY, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-06", "cn_en16931_ubl_espaces_2_1.xml", UBL_VERSION_EDGE_WHITESPACE, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-07", "cn_en16931_ubl_malformee_2_1_0.xml", UBL_VERSION_MALFORMED, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-08", "cn_en16931_ubl_non_numerique.xml", UBL_VERSION_MALFORMED, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-09", "cn_en16931_ubl_multiple_identique.xml", UBL_VERSION_MULTIPLE, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-10", "cn_en16931_ubl_multiple_contradictoire.xml", UBL_VERSION_MULTIPLE, False, False, "SYNTAX_VERSION_UNKNOWN"),
    ("UV-11", "cn_en16931_ubl_espaces_2_0.xml", UBL_VERSION_EDGE_WHITESPACE, False, False, "SYNTAX_VERSION_UNKNOWN"),
]


@pytest.mark.parametrize("uv, name, classification, schema_selected, ruleset_allowed, refusal", UV_MATRIX,
                         ids=[row[0] for row in UV_MATRIX])
def test_ublversionid_three_separate_verdicts(monkeypatch, tmp_path, uv, name, classification, schema_selected,
                                              ruleset_allowed, refusal):
    spies = Spies(monkeypatch)
    result = _run(name, tmp_path, registry=_registry_with_parsed_ceiling())
    trace, report = result.trace, result.report
    policy = trace.ubl_version_policy
    assert trace.detection.resolved_profile_id == PROFILE_ID
    assert policy is not None and policy.classification == classification
    # La version observée par la détection n'est jamais déduite de la déclaration.
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    # Verdict 1 — schéma trouvé.
    assert policy.schema_selection_allowed is schema_selected
    assert trace.schema_resolution.supported is schema_selected
    # Verdict 2 — XSD exécuté / résultat / parser.
    assert spies.count("xsd") == (1 if schema_selected else 0)
    assert spies.count("creditnote_parser") == (1 if schema_selected else 0)
    assert trace.xsd_status is (XsdStatus.PASSED if schema_selected else XsdStatus.NOT_RUN)
    # Verdict 3 — droit d'exécution du ruleset (aucune règle exécutée en R13).
    assert policy.ruleset_execution_allowed is ruleset_allowed
    assert spies.count("dispatch_rules") == 0 and report["ruleset_used"] == []
    if schema_selected:
        assert trace.validation_level is ValidationLevel.PARSED
        assert trace.processing_status is ProcessingStatus.COMPLETED
        assert _codes(report) == ["MAX_VALIDATION_LEVEL_REACHED"]
        assert ("version UBL 2.0" in report["erreurs"][0]["message"]) is (classification == UBL_VERSION_DECLARED_2_0)
    else:
        # Refus de politique en amont : un seul refus, jamais un échec XSD.
        assert trace.schema_resolution.xsd_path is None
        assert trace.schema_resolution.reason.value == refusal
        assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
        assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
        assert trace.validation_level is ValidationLevel.DETECTION_ONLY
        assert report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN"
        assert _codes(report) == [refusal] and "IRR_SYNTAX" not in _codes(report)
        message = report["erreurs"][0]["message"]
        # R14-FINAL : message en français courant (ni nom d'élément XML ni identifiant de profil).
        assert "version UBL" in message and "n'a donc pas été contrôlé" in message
        assert "cbc:" not in message and PROFILE_ID not in message
        for raw in policy.declaration.raw_values:
            assert f"« {raw} »" in message          # valeur lue citée telle quelle
        assert "2.1" in message + report["erreurs"][0]["recommandation"]   # version attendue indiquée


@pytest.mark.parametrize("uv, name, classification, schema_selected, ruleset_allowed, refusal", UV_MATRIX,
                         ids=[row[0] for row in UV_MATRIX])
def test_ublversionid_matrix_on_the_real_current_profile(monkeypatch, tmp_path, uv, name, classification,
                                                         schema_selected, ruleset_allowed, refusal):
    """R14-FINAL : la matrice de versions est rejouée sur le profil réellement
    enregistré (aucun registre injecté), tel qu'il s'exécute aujourd'hui."""
    spies = Spies(monkeypatch)
    result = _run(name, tmp_path)
    trace, report = result.trace, result.report
    policy = trace.ubl_version_policy
    assert trace.detection.resolved_profile_id == PROFILE_ID
    assert policy is not None and policy.classification == classification
    assert policy.schema_selection_allowed is schema_selected
    assert policy.ruleset_execution_allowed is ruleset_allowed
    assert spies.count("xsd") == spies.count("creditnote_parser") == (1 if schema_selected else 0)
    assert spies.count("dispatch_rules") == (1 if ruleset_allowed else 0)
    if ruleset_allowed:
        # Version 2.1 ou absente : structure, lecture et règles métier exécutées.
        assert schema_selected and trace.validation_level is ValidationLevel.SEMANTIC_RULES
        assert trace.processing_status is ProcessingStatus.COMPLETED
        assert trace.compliance_status is ComplianceStatus.COMPLIANT
        assert report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"] and report["erreurs"] == []
        assert report["code_statut"] == 250 and report["portee_validation"]["regles_en_violation"] == 0
    elif schema_selected:
        # Version 2.0 : structure contrôlée, règles métier jamais exécutées.
        assert classification == UBL_VERSION_DECLARED_2_0
        assert trace.xsd_status is XsdStatus.PASSED and trace.validation_level is ValidationLevel.PARSED
        assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
        assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
        assert _codes(report) == ["RULESET_INCOMPATIBLE"] and report["ruleset_used"] == []
        assert report["code_statut"] == 251
    else:
        assert trace.xsd_status is XsdStatus.NOT_RUN and trace.schema_resolution.reason.value == refusal
        assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
        assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
        assert trace.validation_level is ValidationLevel.DETECTION_ONLY
        assert _codes(report) == [refusal] and report["ruleset_used"] == [] and report["xsd_used"] is None


def test_ublversionid_declaration_is_kept_raw_and_never_normalised():
    observation = inspect_document(FIX / "cn_en16931_ubl_espaces_2_1.xml")
    assert observation.ubl_version_declaration == UblVersionDeclaration(raw_values=(" 2.1 ",))
    assert observation.syntax_version is SyntaxVersion.UNKNOWN
    multiple = inspect_document(FIX / "cn_en16931_ubl_multiple_contradictoire.xml")
    assert multiple.ubl_version_declaration.raw_values == ("2.0", "2.1")
    assert inspect_document(FIX / "cn_en16931_valide.xml").ubl_version_declaration.raw_values == ()


@pytest.mark.parametrize("values, classification, schema, ruleset, reason", [
    ((), UBL_VERSION_ABSENT, True, True, None),
    (("2.1",), UBL_VERSION_DECLARED_2_1, True, True, None),
    (("2.0",), UBL_VERSION_DECLARED_2_0, True, False, None),
    (("",), UBL_VERSION_EMPTY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("   ",), UBL_VERSION_EMPTY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    ((" 2.1",), UBL_VERSION_EDGE_WHITESPACE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2.1\n",), UBL_VERSION_EDGE_WHITESPACE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("\t2.0",), UBL_VERSION_EDGE_WHITESPACE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2.2",), UBL_VERSION_HIGHER_THAN_2_1, False, False, ResolutionReason.UNSUPPORTED_PROFILE),
    (("2.10",), UBL_VERSION_HIGHER_THAN_2_1, False, False, ResolutionReason.UNSUPPORTED_PROFILE),
    (("3.0",), UBL_VERSION_HIGHER_THAN_2_1, False, False, ResolutionReason.UNSUPPORTED_PROFILE),
    (("1.0",), UBL_VERSION_OUT_OF_POLICY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("02.1",), UBL_VERSION_OUT_OF_POLICY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2.1.0",), UBL_VERSION_MALFORMED, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2,1",), UBL_VERSION_MALFORMED, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("abc",), UBL_VERSION_MALFORMED, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2.1", "2.1"), UBL_VERSION_MULTIPLE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
    (("2.0", "2.1"), UBL_VERSION_MULTIPLE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN),
])
def test_ubl_version_policy_unit(values, classification, schema, ruleset, reason):
    outcome = evaluate_ubl_version_policy(UblVersionDeclaration(raw_values=values))
    assert outcome.classification == classification
    assert outcome.schema_selection_allowed is schema and outcome.ruleset_execution_allowed is ruleset
    assert outcome.schema_refusal_reason is reason
    assert outcome.declaration.raw_values == values


def test_ubl_version_policy_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        evaluate_ubl_version_policy("2.1")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        UblVersionDeclaration(raw_values=["2.1"])  # type: ignore[arg-type]


def _registry_with_rules_ceiling():
    """Registre réel où seul le plafond du profil CreditNote est relevé, pour
    exercer la porte de version du ruleset (livrée en R13 pour R14)."""
    registry = {p.profile_id: p for p in list_profiles()}
    registry[PROFILE_ID] = dataclasses.replace(
        registry[PROFILE_ID], max_validation_level=ValidationLevel.SEMANTIC_RULES)
    return registry


def test_version_2_0_never_executes_rules_even_when_xsd_passes(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_ubl_2_0.xml", tmp_path, registry=_registry_with_rules_ceiling())
    trace = result.trace
    # Trois décisions distinctes : schéma sélectionné, XSD réussi, ruleset refusé.
    assert trace.schema_resolution.supported is True and trace.xsd_status is XsdStatus.PASSED
    assert trace.model_type == "CreditNote"
    assert trace.ruleset_resolution.supported is False
    assert trace.ruleset_resolution.reason is ResolutionReason.RULESET_INCOMPATIBLE
    assert trace.ruleset_resolution.executable_rulesets == ()
    assert trace.ruleset_resolution.declared_rulesets == ("EN16931_CORE_CREDITNOTE",)
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.validation_level is ValidationLevel.PARSED
    assert _codes(result.report) == ["RULESET_INCOMPATIBLE"] and result.report["ruleset_used"] == []


def test_version_2_1_reaches_the_ruleset_resolver_and_runs_the_creditnote_ruleset(monkeypatch, tmp_path):
    # R14 lot 1 (avant : « nothing_is_executable_before_r14 », aucun dispatch,
    # RULESET_NOT_IMPLEMENTED). Le ruleset est maintenant exécutable.
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_valide_ubl_2_1.xml", tmp_path)
    trace = result.trace
    assert spies.count("resolve_rulesets") == 1 and spies.count("dispatch_rules") == 1
    assert trace.ruleset_resolution.reason is ResolutionReason.OK
    assert trace.ruleset_resolution.executable_rulesets == ("EN16931_CORE_CREDITNOTE",)
    assert result.report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"]
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES
    assert trace.compliance_status is ComplianceStatus.COMPLIANT


# ============================================================
# C4 — marqueur : valeur exacte, enfant direct, sans normalisation
# ============================================================

MARKER_CASES = [
    ("cn_marqueur_absent.xml", DetectionReason.UNKNOWN_PROFILE),
    ("cn_marqueur_vide.xml", DetectionReason.UNKNOWN_PROFILE),
    ("cn_marqueur_duplique.xml", DetectionReason.PROFILE_MARKERS_INSUFFICIENT),
    # R19 — attendu actualisé (avant : UNKNOWN_PROFILE, aucun marqueur reconnu) : l'avoir Peppol BIS est livré ;
    # l'identifiant de spécification Peppol (R004) sans identifiant de processus est une preuve partielle de ce
    # profil (PROFILE_MARKERS_INSUFFICIENT, son marqueur R004 tracé). Toujours non reconnu, rien n'est exécuté.
    ("cn_marqueur_peppol.xml", DetectionReason.PROFILE_MARKERS_INSUFFICIENT),
    ("cn_marqueur_casse_differente.xml", DetectionReason.UNKNOWN_PROFILE),
    ("cn_marqueur_espaces.xml", DetectionReason.UNKNOWN_PROFILE),
    ("cn_marqueur_non_enfant_direct.xml", DetectionReason.UNKNOWN_PROFILE),
]
# R19 : marqueurs tracés comme preuve partielle (aucun pour les autres cas).
MARKER_PARTIAL = {"cn_marqueur_peppol.xml": ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004",)}


@pytest.mark.parametrize("name, reason", MARKER_CASES, ids=[row[0] for row in MARKER_CASES])
def test_unrecognised_creditnote_gets_no_schema_parser_or_rule(monkeypatch, tmp_path, name, reason):
    spies = Spies(monkeypatch)
    result = _run(name, tmp_path)
    trace, report = result.trace, result.report
    assert trace.detection.resolved_profile_id is None and trace.detection.reason is reason
    assert trace.detection.matched_markers == MARKER_PARTIAL.get(name, ())
    # La racine CreditNote seule ne crée jamais un profil ni un contexte interne.
    assert trace.profile is None and trace.internal_target_context is None
    assert trace.ubl_version_policy is None and trace.selected_profile_id is None
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert spies.count("xsd") == 0 and spies.count("legacy_xsd") == 0
    assert spies.count("creditnote_parser") == 0 and spies.count("dispatch_rules") == 0
    assert trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert report["profile_id"] is None and report["xsd_used"] is None
    assert _codes(report) == [reason.value]
    assert "profil de facturation" in report["erreurs"][0]["recommandation"]
    assert "cbc:" not in report["erreurs"][0]["recommandation"]


def test_marker_value_is_read_raw_from_the_direct_child_only():
    spaced = detect_document(FIX / "cn_marqueur_espaces.xml")
    assert spaced.customization_id == " urn:cen.eu:en16931:2017 " and spaced.resolved_profile_id is None
    nested = detect_document(FIX / "cn_marqueur_non_enfant_direct.xml")
    assert nested.customization_id is None and nested.resolved_profile_id is None
    upper = detect_document(FIX / "cn_marqueur_casse_differente.xml")
    assert upper.customization_id == "URN:CEN.EU:EN16931:2017" and upper.resolved_profile_id is None


def test_invoice_carrying_the_same_marker_is_never_claimed_by_the_creditnote_profile(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    invoice = PROJECT_ROOT / "tests" / "fixtures" / "valid_ubl.xml"
    assert detect_document(invoice).customization_id == "urn:cen.eu:en16931:2017"
    result = validate_document(str(invoice), output_dir=str(tmp_path))
    # R15 : la facture qui porte cette valeur est reconnue par le profil EN16931
    # Invoice (avant R15 : aucun profil, UNKNOWN_PROFILE, aucun XSD), jamais par
    # le profil CreditNote : seul le schéma Invoice est exécuté, le schéma et le
    # parser CreditNote ne le sont pas.
    trace, report = result.trace, result.report
    assert trace.detection.resolved_profile_id == INVOICE_PROFILE_ID
    assert trace.detection.resolved_profile_id != PROFILE_ID
    assert trace.detection.matched_markers == ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)
    assert trace.selected_profile_id == INVOICE_PROFILE_ID and report["profile_id"] == INVOICE_PROFILE_ID
    assert trace.schema_resolution.schema_ref == "EN16931_UBL_INVOICE_SCHEMA"
    assert trace.schema_resolution.xsd_path == INVOICE_XSD_PATH
    assert spies.count("xsd") == 1 and report["xsd_used"] == INVOICE_XSD_NAME
    assert report["xsd_used"] != XSD_NAME and spies.count("creditnote_parser") == 0
    assert report["ruleset_used"] == [] and spies.count("dispatch_rules") == 0
    # Une facture sans identification de profil reste inconnue (attente antérieure
    # conservée sur un document qui ne déclare aucun profil).
    unknown = validate_document(str(INVOICE_SANS_PROFIL), output_dir=str(tmp_path / "sans_profil"))
    assert unknown.trace.detection.resolved_profile_id is None
    assert unknown.trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert spies.count("xsd") == 1 and spies.count("creditnote_parser") == 0


# ============================================================
# Cible explicite (T-01..T-07) : jamais forcée, provenance tracée (INC-1, INC-5)
# ============================================================

def test_explicit_target_confirmed_by_markers(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path, service_context=TARGET)
    trace = result.trace
    assert trace.requested_target == trace.detected_profile_id == trace.selected_profile_id == PROFILE_ID
    assert trace.target_provenance == TARGET_PROVENANCE_EXPLICIT_CONFIRMED
    assert trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert trace.profile_source != validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    # Une cible utilisateur n'est jamais remplacée par un contexte interne.
    assert trace.internal_target_context is None
    # R14 lot 1 : niveau SEMANTIC_RULES (R13 : PARSED).
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES and spies.count("creditnote_parser") == 1
    assert spies.count("legacy_xsd") == 0


@pytest.mark.parametrize("name", ["cn_marqueur_absent.xml", "cn_marqueur_duplique.xml", "cn_marqueur_peppol.xml",
                                  "cn_marqueur_espaces.xml"])
def test_explicit_target_never_forces_an_unrecognised_document(monkeypatch, tmp_path, name):
    spies = Spies(monkeypatch)
    result = _run(name, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert trace.requested_target == PROFILE_ID and trace.detected_profile_id is None
    assert trace.selected_profile_id is None and trace.target_provenance is None
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE     # jamais OK
    assert spies.count("xsd") == 0 and spies.count("legacy_xsd") == 0
    assert spies.count("creditnote_parser") == 0 and spies.count("dispatch_rules") == 0
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert _codes(report) == ["UNKNOWN_PROFILE"] and report["xsd_used"] is None
    message = report["erreurs"][0]["message"]
    assert "jamais imposé" in message and PROFILE_ID not in message and "cbc:" not in message


def test_explicit_target_on_an_invoice_is_refused_by_document_type(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    # R15 : facture sans profil déclaré (la facture AIFE est désormais reconnue
    # comme EN16931 Invoice : cas traité plus bas).
    result = validate_document(str(INVOICE_SANS_PROFIL), output_dir=str(tmp_path), service_context=TARGET)
    trace = result.trace
    # Refus typé par R6 ; les gates du service historique ne s'appliquent pas à cette cible.
    assert validator.STEP_LEGACY_DOCUMENT_TYPE_GATE not in trace.executed_steps
    assert trace.schema_resolution.reason is ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED
    assert spies.count("xsd") == 0 and spies.count("legacy_xsd") == 0 and spies.count("invoice_parser") == 0
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert _codes(result.report) == ["DOCUMENT_TYPE_UNSUPPORTED"]
    # R15 : la facture AIFE est reconnue comme EN16931 Invoice ; sous la cible
    # CreditNote, R6 refuse d'abord parce qu'un autre profil est positivement
    # reconnu (jamais écrasé par la cible). Toujours aucun XSD ni parser.
    recognised = validate_document(str(DATA_INVOICE), output_dir=str(tmp_path / "reconnue"), service_context=TARGET)
    trace = recognised.trace
    assert trace.detected_profile_id == INVOICE_PROFILE_ID and trace.requested_target == PROFILE_ID
    assert validator.STEP_LEGACY_DOCUMENT_TYPE_GATE not in trace.executed_steps
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert trace.selected_profile_id is None and trace.internal_target_context is None
    assert spies.count("xsd") == 0 and spies.count("legacy_xsd") == 0 and spies.count("invoice_parser") == 0
    assert spies.count("creditnote_parser") == 0
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert recognised.report["xsd_used"] is None


def test_recognised_creditnote_under_another_creditnote_target_is_refused(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    other = ValidationTargetContext(profile_id="AIFE_BASE_UBL_CREDITNOTE")
    result = _run("cn_en16931_valide.xml", tmp_path, service_context=other)
    trace = result.trace
    assert trace.detected_profile_id == PROFILE_ID and trace.requested_target == "AIFE_BASE_UBL_CREDITNOTE"
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert trace.selected_profile_id is None and trace.internal_target_context is None
    assert spies.count("xsd") == 0 and spies.count("creditnote_parser") == 0
    assert result.report["xsd_used"] is None


def test_explicit_target_with_version_2_0_is_parsed_and_flagged(tmp_path):
    result = _run("cn_en16931_ubl_2_0.xml", tmp_path, service_context=TARGET)
    assert result.trace.validation_level is ValidationLevel.PARSED
    assert result.trace.ubl_version_policy.classification == UBL_VERSION_DECLARED_2_0
    assert result.trace.ubl_version_policy.ruleset_execution_allowed is False
    assert "version UBL 2.0" in result.report["erreurs"][0]["message"]


def test_inc1_target_with_required_markers_never_completes_an_unresolved_profile():
    profile = get_profile(PROFILE_ID)
    unrecognised = detect_document(FIX / "cn_marqueur_absent.xml")
    recognised = detect_document(FIX / "cn_en16931_valide.xml")
    assert is_target_compatible(unrecognised, profile) is False
    assert is_target_compatible(recognised, profile) is True
    # NR-01 : un profil sans marqueur requis (AIFE BASE) garde la complétion historique.
    # R15 : la facture AIFE porte le marqueur du profil EN 16931 ; la détection
    # complète l'attribue à ce profil (incompatible avec la cible AIFE, comme tout
    # autre profil résolu). La complétion historique porte sur la détection que
    # le service historique demande (profil non résolu).
    aife = get_profile("AIFE_BASE_UBL_INVOICE")
    full_detection = detect_document(DATA_INVOICE)
    assert full_detection.resolved_profile_id == INVOICE_PROFILE_ID
    assert is_target_compatible(full_detection, aife) is False
    invoice_detection = _legacy_service_detection(DATA_INVOICE)
    assert aife.required_marker_ids == () and invoice_detection.resolved_profile_id is None
    assert is_target_compatible(invoice_detection, aife) is True
    # Facture sans identification de profil, détection complète : même complétion.
    plain_detection = detect_document(INVOICE_SANS_PROFIL)
    assert plain_detection.resolved_profile_id is None
    assert is_target_compatible(plain_detection, aife) is True


def test_g04_ruleset_resolver_profile_coherence_under_explicit_target():
    profile = get_profile(PROFILE_ID)
    rulesets = {r.ruleset_id: r for r in list_rulesets()}

    def resolve(detection, target_profile, model_type):
        parser = validator.resolve_parser(
            syntax=target_profile.syntax, syntax_version=target_profile.syntax_version,
            document_type=target_profile.document_type)
        return resolve_rulesets(
            profile=target_profile, detection=detection, parser_resolution=parser, ruleset_registry=rulesets,
            model_type=model_type, available_code_lists=available_code_list_ids(),
            resolution_context=ValidationTargetContext(profile_id=target_profile.profile_id))

    unrecognised = resolve(detect_document(FIX / "cn_marqueur_absent.xml"), profile, "CreditNote")
    assert unrecognised.reason is ResolutionReason.RULESET_INCOMPATIBLE and unrecognised.executable_rulesets == ()
    recognised = resolve(detect_document(FIX / "cn_en16931_valide.xml"), profile, "CreditNote")
    # R14 lot 1 : profil reconnu → ruleset exécutable (R13 : RULESET_NOT_IMPLEMENTED).
    assert recognised.reason is ResolutionReason.OK
    assert recognised.executable_rulesets == ("EN16931_CORE_CREDITNOTE",)
    # Profil sans marqueur requis : comportement antérieur inchangé. R15 : sur la
    # détection que le service historique demande pour sa facture (profil non
    # résolu) ; sous la détection complète, le profil EN 16931 reconnu n'est
    # jamais écrasé par la cible AIFE.
    aife = resolve(_legacy_service_detection(DATA_INVOICE), get_profile("AIFE_BASE_UBL_INVOICE"), "Invoice")
    assert aife.reason is ResolutionReason.OK and aife.executable_rulesets == (BASELINE_RULESET,)
    overridden = resolve(detect_document(DATA_INVOICE), get_profile("AIFE_BASE_UBL_INVOICE"), "Invoice")
    assert overridden.reason is ResolutionReason.RULESET_INCOMPATIBLE and overridden.executable_rulesets == ()
    plain = resolve(detect_document(INVOICE_SANS_PROFIL), get_profile("AIFE_BASE_UBL_INVOICE"), "Invoice")
    assert plain.reason is ResolutionReason.OK and plain.executable_rulesets == (BASELINE_RULESET,)


# ============================================================
# Non-régression du service historique (NR-01..NR-08)
# ============================================================

def test_legacy_invoice_service_is_unchanged_by_r13(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = validate_document(str(DATA_INVOICE), output_dir=str(tmp_path),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    trace, report = result.trace, result.report
    assert report["code_statut"] == 250 and report["profil"] == "BASE"
    assert report["ruleset_used"] == [BASELINE_RULESET] and report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    # Aucun contexte interne CreditNote, aucune politique de version, aucun parser CreditNote.
    assert trace.internal_target_context is None and trace.target_provenance is None
    assert trace.ubl_version_policy is None
    assert spies.count("legacy_xsd") == 1 and spies.count("xsd") == 1
    assert spies.count("invoice_parser") == 1 and spies.count("creditnote_parser") == 0
    assert trace.model_type == "Invoice"


def test_legacy_invoice_service_keeps_its_historical_answer_for_a_recognised_creditnote(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    recognised = validate_invoice(str(FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path))
    unrecognised = validate_invoice(str(FIX / "cn_marqueur_absent.xml"), output_dir=str(tmp_path))
    for report in (recognised, unrecognised):
        assert report["code_statut"] == 251 and report["profil"] == "UNSUPPORTED"
        assert _codes(report) == ["UNSUPPORTED_DOCUMENT_TYPE"]
        assert report["xsd_used"] is None and report["ruleset_used"] == []
    assert recognised["erreurs"][0]["message"] == unrecognised["erreurs"][0]["message"]
    assert spies.count("creditnote_parser") == 0 and spies.count("invoice_parser") == 0


def test_aife_creditnote_schema_is_never_substituted(tmp_path):
    result = _run("cn_en16931_valide.xml", tmp_path)
    assert result.trace.schema_resolution.schema_ref == "EN16931_UBL_CREDITNOTE_SCHEMA"
    assert "F1BASE" not in json.dumps(result.report, ensure_ascii=False)


# ============================================================
# C1 / C3 — ressource absente, désactivée, altérée, import manquant
# ============================================================

def _detection_and_registry():
    return detect_document(FIX / "cn_en16931_valide.xml"), {p.profile_id: p for p in list_profiles()}


def _descriptor(**overrides):
    values = dict(resource_id="EN16931_UBL_CREDITNOTE_SCHEMA", logical_ref="EN16931_UBL_CREDITNOTE_SCHEMA",
                  relative_path=XSD_PATH, sha256=XSD_SHA256, version="2.1", source_ref=None, enabled=True)
    values.update(overrides)
    return ResourceDescriptor(**values)


@pytest.mark.parametrize("descriptor, reason", [
    (None, ResolutionReason.SCHEMA_NOT_DECLARED),
    (_descriptor(enabled=False), ResolutionReason.UNSUPPORTED_PROFILE),
    (_descriptor(sha256="0" * 64), ResolutionReason.SCHEMA_HASH_MISMATCH),
    (_descriptor(relative_path="schemas/oasis_ubl_2_1/maindoc/ABSENT.xsd"), ResolutionReason.SCHEMA_FILE_MISSING),
], ids=["absente", "desactivee", "hash_faux", "fichier_absent"])
def test_resource_gates_refuse_the_schema(descriptor, reason):
    detection, registry = _detection_and_registry()
    resources = {} if descriptor is None else {descriptor.resource_id: descriptor}
    result = resolve_schema(detection, registry, ResourceInventory(resources=resources), resolution_context=TARGET)
    assert result.supported is False and result.xsd_path is None and result.reason is reason


def test_missing_import_is_a_technical_failure_never_a_non_compliance(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    root = tmp_path / "root"
    shutil.copytree(PROJECT_ROOT / "schemas" / "oasis_ubl_2_1", root / "schemas" / "oasis_ubl_2_1")
    (root / "schemas" / "oasis_ubl_2_1" / "common" / "UBL-CommonBasicComponents-2.1.xsd").unlink()
    inventory = ResourceInventory(resources={"EN16931_UBL_CREDITNOTE_SCHEMA": _descriptor()})
    result = validate_document(str(FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "out"),
                               inventory=inventory, project_root=root)
    trace, report = result.trace, result.report
    assert trace.schema_resolution.supported is True          # schéma principal présent et haché
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.xsd_status is XsdStatus.NOT_RUN and report["xsd_used"] is None
    assert trace.technical_failure is not None and trace.technical_failure.step == validator.STEP_XSD
    assert _codes(report) == ["TECHNICAL_FAILURE"]
    assert spies.count("creditnote_parser") == 0 and spies.count("dispatch_rules") == 0
    # Aucun chemin interne publié ; recommandation : le document n'est pas en cause.
    assert str(root) not in json.dumps(report, ensure_ascii=False)
    assert report["erreurs"][0]["recommandation"].startswith("Aucune correction du document n'est demandée")


def test_parser_failure_is_a_technical_failure_with_no_internal_detail(monkeypatch, tmp_path):
    def broken(_path):
        raise RuntimeError("detail interne /chemin/secret")
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, broken)
    result = _run("cn_en16931_valide.xml", tmp_path)
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.xsd_status is XsdStatus.PASSED
    assert result.trace.validation_level is ValidationLevel.XSD_ONLY
    assert result.trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert "secret" not in json.dumps(result.report, ensure_ascii=False)
    assert _codes(result.report) == ["TECHNICAL_FAILURE"]


# ============================================================
# Parser et modèle CreditNote : collections, Decimal, signes, absence ≠ zéro
# ============================================================

def test_creditnote_model_header_parties_and_totals():
    cn = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert isinstance(cn, CreditNote) and type(cn).__name__ == "CreditNote"
    assert cn.credit_note_id == cn.document_id == "AV-2026-0042"
    assert cn.issue_date == "2026-03-15" and cn.credit_note_type_code == "381"
    assert cn.document_currency_code == "EUR" and cn.tax_currency_code is None
    assert cn.customization_id == "urn:cen.eu:en16931:2017" and cn.profile_id is None
    assert cn.buyer_reference == "SERVICE-ACHATS-01" and cn.declared_ubl_version_texts == []
    assert cn.seller.registration_name == "Fournisseur Exemple SAS" and cn.seller.company_id == "123456782"
    assert cn.seller.vat_identifiers == ["FR12345678901"] and cn.seller.country_code == "FR"
    assert cn.seller.endpoint_id == "12345678200077" and cn.seller.endpoint_scheme_id == "0009"
    assert cn.buyer.registration_name == "Client Exemple SARL"
    assert [(r.invoice_id, r.issue_date) for r in cn.billing_references] == [("FA-2026-0100", "2026-02-10")]
    total = cn.monetary_total
    assert total.payable_amount.value == Decimal("240.00") and total.payable_amount.currency_id == "EUR"
    assert total.payable_amount.raw_text == "240.00" and isinstance(total.payable_amount.source_line, int)
    # Absence ≠ zéro : un montant non déclaré reste None.
    assert total.allowance_total_amount is None and total.charge_total_amount is None
    assert total.prepaid_amount is None and total.payable_rounding_amount is None
    assert cn.allowance_charges == [] and cn.period is None and cn.order_reference_id is None
    assert isinstance(cn.xml_lines["credit_note_id"], int) and cn.xml_lines["tax_currency_code"] is None
    assert not hasattr(cn, "invoice_id") and not hasattr(cn, "invoice_lines")


def test_creditnote_model_keeps_every_occurrence_currency_and_sign():
    cn = parse_ubl_creditnote(str(FIX / "cn_en16931_multi_taux_remises_devises.xml"))
    assert cn.tax_currency_code == "USD" and cn.get_nb_lines() == 3
    # Lignes d'avoir : quantités et montants tels que déclarés, signes conservés.
    assert [line.line_id for line in cn.lines] == ["1", "2", "3"]
    assert [line.credited_quantity.value for line in cn.lines] == [Decimal("2"), Decimal("1"), Decimal("-1")]
    assert [line.line_extension_amount.value for line in cn.lines] == [
        Decimal("200.00"), Decimal("50.00"), Decimal("-30.00")]
    assert cn.lines[0].credited_quantity.unit_code == "C62"
    assert cn.lines[1].tax_category.category_id == "E" and cn.lines[1].tax_category.percent == Decimal("0")
    assert cn.lines[0].price_amount.value == Decimal("100.00") and cn.lines[0].base_quantity is None
    # Deux TaxTotal conservés avec la devise déclarée, sans choix du premier.
    assert [(t.tax_amount.currency_id, t.tax_amount.value) for t in cn.tax_totals] == [
        ("EUR", Decimal("35.00")), ("USD", Decimal("38.50"))]
    assert [len(t.subtotals) for t in cn.tax_totals] == [2, 0]
    subtotals = cn.tax_totals[0].subtotals
    assert [(s.category.category_id, s.category.percent, s.taxable_amount.value, s.tax_amount.value)
            for s in subtotals] == [("S", Decimal("20"), Decimal("175.00"), Decimal("35.00")),
                                    ("E", Decimal("0"), Decimal("50.00"), Decimal("0.00"))]
    assert subtotals[1].category.exemption_reason == "Exoneration (exemple fictif)"
    # Remise et charge distinguées par l'indicateur déclaré.
    assert [(a.is_charge, a.amount.value, a.reason) for a in cn.allowance_charges] == [
        (False, Decimal("10.00"), "Remise commerciale"), (True, Decimal("15.00"), "Frais de port")]
    assert cn.allowance_charges[0].base_amount.value == Decimal("100.00")
    assert cn.allowance_charges[0].percentage == Decimal("10") and cn.allowance_charges[1].base_amount is None
    assert [r.invoice_id for r in cn.billing_references] == ["FA-2026-0100", "FA-2026-0101"]
    assert (cn.period.start_date, cn.period.end_date) == ("2026-02-01", "2026-02-28")
    assert cn.monetary_total.allowance_total_amount.value == Decimal("10.00")
    assert cn.monetary_total.charge_total_amount.value == Decimal("15.00")


def test_creditnote_parser_keeps_unreadable_amount_text_without_inventing_a_value(tmp_path):
    source = (FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    path = tmp_path / "montant_illisible.xml"
    path.write_text(source.replace('240.00</cbc:PayableAmount>', 'deux cent quarante</cbc:PayableAmount>'),
                    encoding="utf-8")
    amount = parse_ubl_creditnote(str(path)).monetary_total.payable_amount
    assert isinstance(amount, MonetaryAmount)
    assert amount.value is None and amount.raw_text == "deux cent quarante" and amount.currency_id == "EUR"


def test_creditnote_parser_reads_declared_version_and_marker_raw(tmp_path):
    cn = parse_ubl_creditnote(str(FIX / "cn_en16931_ubl_espaces_2_0.xml"))
    assert cn.declared_ubl_version_texts == [" 2.0 "]
    assert parse_ubl_creditnote(str(FIX / "cn_marqueur_espaces.xml")).customization_id == " urn:cen.eu:en16931:2017 "


# ============================================================
# Entrée et catalogue des fixtures
# ============================================================

def test_malformed_creditnote_is_rejected_at_input_without_detection(monkeypatch, tmp_path):
    spies = Spies(monkeypatch)
    result = _run("cn_xml_malforme.xml", tmp_path)
    assert result.trace.processing_status is ProcessingStatus.INPUT_REJECTED
    assert result.trace.detection is None and result.trace.validation_level is ValidationLevel.NOT_STARTED
    assert _codes(result.report) == ["IRR_XML_MALFORMED"]
    assert spies.count("xsd") == 0 and spies.count("creditnote_parser") == 0


def test_fixture_catalogue_matches_the_files_and_the_observed_outcomes(tmp_path):
    with (FIX / "CATALOGUE_FIXTURES_CREDITNOTE.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert {row["fixture"] for row in rows} == {path.name for path in FIX.glob("cn_*.xml")}
    assert len(rows) == EXPECTED_FIXTURE_COUNT
    for row in rows:
        assert row["profil_vise"] == PROFILE_ID and row["resultat_attendu"] and row["erreurs_introduites"]
        report = _run(row["fixture"], tmp_path).report
        expected = row["resultat_attendu"]
        rules_executed = False
        if "XSD PASSED" in expected:
            # R14 lot 1 : règles exécutées sauf version 2.0 déclarée (R13 : PARSED partout).
            rules_executed = "regles executees" in expected
            assert report["xsd_status"] == "PASSED", row["fixture"]
            assert report["validation_level"] == ("SEMANTIC_RULES" if rules_executed else "PARSED"), row["fixture"]
            if rules_executed:
                violations = sorted({e["regle"] for e in report["erreurs"]})
                assert violations == sorted(filter(None, row["regles_violees"].split(" "))), row["fixture"]
        elif "XSD FAILED" in expected:
            assert report["xsd_status"] == "FAILED" and report["compliance_status"] == "NON_COMPLIANT", row["fixture"]
        elif "AVANT le XSD" in expected:
            assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["xsd_status"] == "NOT_RUN", row["fixture"]
        elif "profil non reconnu" in expected:
            assert report["processing_status"] == "UNKNOWN_PROFILE", row["fixture"]
        else:
            assert report["processing_status"] == "INPUT_REJECTED", row["fixture"]
        assert report["ruleset_used"] == (["EN16931_CORE_CREDITNOTE"] if rules_executed else []), row["fixture"]
