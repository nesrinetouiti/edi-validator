# tests/test_multiprofile_foundation.py
# Tests R11 — stabilisation de la fondation multiprofils (guide R11 A–L,
# R11-V4-CLOSURE D/H, §9.9) : matrice explicite de 17 scénarios documentaires,
# 14 PROFILE (les 14 ProfileDefinition du registry réel) + 3 OUTCOME (les trois
# outcomes techniques non enregistrables), chacun relié au registry réel, à
# l'inventaire de ressources, aux bindings parser, aux resolvers R6/R7/R8 et à
# la route réellement exécutée par le moteur R9 (cible explicite pour les
# profils, mode prudent pour les outcomes), sans activer aucun profil, sans
# monkeypatch de détection et sans registry synthétique.
#
# Ces tests complètent les preuves existantes (resolvers par profil, routes
# unknown, matrice des 11 chemins de rapport, dispatcher) sans les dupliquer :
# ils apportent la preuve manquante d'un parcours de bout en bout de chaque
# profil déclaré et de chaque outcome, et le scan runtime consolidé. Un profil
# PLANNED correctement refusé est un résultat attendu, pas une activation.

import io
import re
import tokenize
from dataclasses import dataclass
from pathlib import Path

import pytest

import pipeline.validator as validator
from pipeline.parser_resolver import PARSER_BINDINGS, resolve_parser
from pipeline.schema_resolver import resolve_schema
from pipeline.validator import validate_document
from profiles.detector import detect_document, inspect_document, resolve_profile
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DocumentType,
    ProcessingStatus,
    ProfileStatus,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
)
from profiles.registry import UNKNOWN_OUTCOME_CODES, get_profile, list_profiles, load_resource_inventory
from profiles.resolution_context import EXPLICIT_TARGET_REQUIRED_PROFILE_IDS, ValidationTargetContext
from rules.dispatcher import available_code_list_ids
from rules.ruleset_registry import list_rulesets
from rules.ruleset_resolver import resolve_rulesets
from tests.test_multiprofile_pipeline import BASELINE, BASELINE_RULE_IDS, _Spies, expected_rule_counts

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = PROJECT_ROOT / "tests" / "fixtures"
DOC_UBL_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
# R15 : la facture AIFE du projet porte le marqueur exact du profil EN 16931
# (cbc:CustomizationID « urn:cen.eu:en16931:2017 »). Les lignes dont l'objet est
# « facture UBL dont le profil n'est pas reconnu » utilisent la même facture sans
# identification de profil (pendant de creditnote_ubl_sans_profil.xml).
DOC_UBL_INVOICE_SANS_PROFIL = PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"
# R13 : la matrice utilise un avoir qui ne déclare aucun profil (creditnote_ubl.xml
# porte le marqueur exact EN16931 CreditNote et est désormais reconnu par R5).
DOC_UBL_CREDITNOTE = FIXTURES / "creditnote_ubl_sans_profil.xml"
DOC_CII = FIXTURES / "valid_cii.xml"
DOC_UNKNOWN = FIXTURES / "unknown_format.xml"
PEPPOL = PROJECT_ROOT / "data" / "real_cases" / "peppol"
# R15-b : factures « Peppol » qui restent non reconnues (voir OUTCOME_ROWS).
DOC_PEPPOL_AUNZ = PROJECT_ROOT / "data" / "a10_tests" / "external" / "peppol_ubl_example_01.xml"
DOC_PEPPOL_SANS_PROCESSUS = FIXTURES / "invoice_en16931" / "inv_marqueur_peppol.xml"
# R19 : avoir « Peppol » qui reste non reconnu (voir OUTCOME_ROWS).
DOC_PEPPOL_CN_AUNZ = FIXTURES / "creditnote_peppol" / "cnp_specification_aunz.xml"


@dataclass(frozen=True)
class Expected:
    """Attentes d'une ligne de la matrice : route de bout en bout sous cible
    explicite et projection du rapport (processing, compliance, niveau atteint,
    XSD, rulesets achevés, raison d'arrêt, libellé legacy, codes d'erreur)."""

    processing: str
    compliance: str
    level: str
    xsd: str
    ruleset_used: list
    stop_reason: str
    profil: str
    error_codes: list


# Refus R6 d'un profil PLANNED sous cible explicite (UBL) : aucune étape aval.
PLANNED_UBL = Expected("UNSUPPORTED_PROFILE", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", [],
                       "UNSUPPORTED_PROFILE", "UNSUPPORTED", ["UNSUPPORTED_PROFILE"])
# Document CII sous cible explicite : gate legacy de format (service UBL seulement),
# avant toute résolution de schéma. R17 : ne concerne plus que FACTURX_CII (profil
# reporté) ; la cible CII_D16B_INVOICE ne passe pas par les gates legacy.
CII_LEGACY_GATE = Expected("UNKNOWN_PROFILE", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", [],
                           "IRR_TYPE", "INCONNU", ["IRR_TYPE"])
# R17 — CII D16B livré techniquement (PARTIALLY_SUPPORTED, plafond PARSED, schéma D16B
# inventorié et activé, cible explicite obligatoire). Document de la ligne :
# tests/fixtures/valid_cii.xml — spécification exacte et unique, structure invalide au
# schéma D16B. Sous cible explicite, la cible est confirmée par le document, le schéma
# D16B est exécuté et échoue : arrêt au contrôle de structure, aucun parser, aucune règle.
CII_D16B_STRUCTURE_FAILURE = Expected("COMPLETED", "NON_COMPLIANT", "XSD_ONLY", "FAILED", [],
                                      "IRR_SYNTAX", "CII_D16B_INVOICE", ["IRR_SYNTAX"])
CII_D16B_XSD_PATH = "schemas/cii_d16b_scrdm_uncoupled/uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd"
AIFE_XSD_PATH = "schemas/F1BASE_UBL-invoice-2.1.xsd"
# Seul profil activé (PARTIALLY_SUPPORTED) : pipeline complet.
AIFE_FULL = Expected("COMPLETED", "COMPLIANT", "FULL_PIPELINE", "PASSED", [BASELINE], "", "BASE", [])


@dataclass(frozen=True)
class ProfileRow:
    document: Path            # document réel de même syntaxe/type (jamais un marqueur fabriqué)
    status: ProfileStatus
    ceiling: ValidationLevel
    resource: str             # "enabled" | "declared_disabled" | "absent" (inventaire réel)
    parser_id: str | None     # identifiant résolu par R7 pour (syntaxe, version, type) du profil
    parser_reason: ResolutionReason
    r6_reason: ResolutionReason
    r8_reason: ResolutionReason
    e2e: Expected


def _ubl_invoice_planned():
    return ProfileRow(DOC_UBL_INVOICE_SANS_PROFIL, ProfileStatus.PLANNED, ValidationLevel.FULL_PIPELINE, "absent",
                      "ubl_invoice", ResolutionReason.OK, ResolutionReason.UNSUPPORTED_PROFILE,
                      ResolutionReason.UNSUPPORTED_PROFILE, PLANNED_UBL)


def _ubl_creditnote_planned(ceiling=ValidationLevel.FULL_PIPELINE, resource="absent"):
    # R13 : le parser `ubl_creditnote` est lié pour (UBL, 2.1, CREDIT_NOTE) ;
    # les profils CreditNote PLANNED restent refusés par R6 et R8.
    return ProfileRow(DOC_UBL_CREDITNOTE, ProfileStatus.PLANNED, ceiling, resource,
                      "ubl_creditnote", ResolutionReason.OK, ResolutionReason.UNSUPPORTED_PROFILE,
                      ResolutionReason.UNSUPPORTED_PROFILE, PLANNED_UBL)


# R13 — EN16931 CreditNote livré techniquement (PARTIALLY_SUPPORTED, ressource
# OASIS activée) ; R14 lot 1 — plafond SEMANTIC_RULES (premier lot de règles). Sous cible explicite et document qui ne
# déclare pas le profil : la cible ne force jamais le profil (INC-1) — refus R6
# UNKNOWN_PROFILE, refus R8 RULESET_INCOMPATIBLE, aucune étape aval.
# R15 — même contrat pour EN16931 Invoice (PARTIALLY_SUPPORTED, ressource OASIS
# Invoice activée) ; R16-a lot 1 — plafond SEMANTIC_RULES (R15 : PARSED).
EN16931_CN_TARGET_NOT_CONFIRMED = Expected(
    "UNSUPPORTED_PROFILE", "NOT_EVALUATED", "DETECTION_ONLY", "NOT_RUN", [],
    "UNKNOWN_PROFILE", "UNSUPPORTED", ["UNKNOWN_PROFILE"])


PROFILE_ROWS = {
    "AIFE_BASE_UBL_INVOICE": ProfileRow(
        DOC_UBL_INVOICE, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.FULL_PIPELINE, "enabled",
        "ubl_invoice", ResolutionReason.OK, ResolutionReason.OK, ResolutionReason.OK, AIFE_FULL),
    "AIFE_BASE_UBL_CREDITNOTE": _ubl_creditnote_planned(resource="declared_disabled"),
    "AIFE_FULL_UBL_INVOICE": _ubl_invoice_planned(),
    "AIFE_FULL_UBL_CREDITNOTE": _ubl_creditnote_planned(),
    "EN16931_CORE_UBL_INVOICE": ProfileRow(
        DOC_UBL_INVOICE_SANS_PROFIL, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.SEMANTIC_RULES, "enabled",
        "ubl_invoice", ResolutionReason.OK, ResolutionReason.UNKNOWN_PROFILE,
        ResolutionReason.RULESET_INCOMPATIBLE, EN16931_CN_TARGET_NOT_CONFIRMED),
    "EN16931_CORE_UBL_CREDITNOTE": ProfileRow(
        DOC_UBL_CREDITNOTE, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.SEMANTIC_RULES, "enabled",
        "ubl_creditnote", ResolutionReason.OK, ResolutionReason.UNKNOWN_PROFILE,
        ResolutionReason.RULESET_INCOMPATIBLE, EN16931_CN_TARGET_NOT_CONFIRMED),
    # R15-b — attendu actualisé (avant : _ubl_invoice_planned(), profil PLANNED sans ressource) : support
    # technique livré (PARTIALLY_SUPPORTED, plafond PARSED, schéma OASIS Invoice inventorié et activé). Sous
    # cible explicite et document qui ne déclare pas le profil : même contrat que les profils EN 16931 — la
    # cible ne force jamais le profil (refus R6 UNKNOWN_PROFILE, refus R8, aucune étape aval).
    # R16-b lot 1 — attendu actualisé (avant : plafond PARSED) : plafond SEMANTIC_RULES ; le reste de la
    # ligne est inchangé.
    "PEPPOL_BIS_UBL_INVOICE": ProfileRow(
        DOC_UBL_INVOICE_SANS_PROFIL, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.SEMANTIC_RULES, "enabled",
        "ubl_invoice", ResolutionReason.OK, ResolutionReason.UNKNOWN_PROFILE,
        ResolutionReason.RULESET_INCOMPATIBLE, EN16931_CN_TARGET_NOT_CONFIRMED),
    # R19 — attendu actualisé (avant : _ubl_creditnote_planned(), profil PLANNED sans ressource) : support
    # technique livré (PARTIALLY_SUPPORTED, plafond PARSED, schéma OASIS CreditNote inventorié et activé). Sous
    # cible explicite et document qui ne déclare pas le profil : même contrat que les autres profils à
    # marqueurs — la cible ne force jamais le profil (refus R6 UNKNOWN_PROFILE, refus R8, aucune étape aval).
    # R20, lot 1 — attendu actualisé (avant : plafond PARSED) : plafond SEMANTIC_RULES ; le reste de la ligne est
    # inchangé (le document de la ligne ne déclare pas le profil : aucune étape aval).
    "PEPPOL_BIS_UBL_CREDITNOTE": ProfileRow(
        DOC_UBL_CREDITNOTE, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.SEMANTIC_RULES, "enabled",
        "ubl_creditnote", ResolutionReason.OK, ResolutionReason.UNKNOWN_PROFILE,
        ResolutionReason.RULESET_INCOMPATIBLE, EN16931_CN_TARGET_NOT_CONFIRMED),
    "OASIS_UBL_INVOICE": ProfileRow(
        DOC_UBL_INVOICE_SANS_PROFIL, ProfileStatus.PLANNED, ValidationLevel.XSD_ONLY, "absent",
        "ubl_invoice", ResolutionReason.OK, ResolutionReason.UNSUPPORTED_PROFILE,
        ResolutionReason.UNSUPPORTED_PROFILE, PLANNED_UBL),
    "OASIS_UBL_CREDITNOTE": _ubl_creditnote_planned(ceiling=ValidationLevel.XSD_ONLY),
    # R17 — attendu actualisé. Avant : ligne "CII_D22B_INVOICE", profil PLANNED, plafond FULL_PIPELINE,
    # ressource « absent », aucun parser (PARSER_NOT_AVAILABLE), refus R6 et R8 UNSUPPORTED_PROFILE, route
    # CII_LEGACY_GATE (IRR_TYPE, « INCONNU »). Après : CII_D16B_INVOICE remplace ce profil en place — support
    # technique livré (PARTIALLY_SUPPORTED, plafond PARSED, schéma D16B activé, parser `cii_invoice` lié) ; R6
    # sélectionne le schéma D16B sous cible explicite ; R8 : aucun ruleset exécutable (R18) ; route : structure
    # contrôlée, en échec pour ce document.
    # R18, lot 1 — attendu actualisé (avant : plafond PARSED ; R8 RULESET_NOT_IMPLEMENTED, « aucun ruleset
    # exécutable ») : plafond SEMANTIC_RULES ; le ruleset EN16931_CORE_CII_INVOICE est activé et exige le modèle
    # du parser CII (CiiInvoice). La matrice interroge R8 avec le type de modèle générique « Invoice » : le
    # ruleset est alors incompatible (RULESET_INCOMPATIBLE) ; avec le modèle CiiInvoice il est exécutable
    # (contrôlé dans le test de la ligne). La route de la ligne est inchangée : le document échoue à la
    # structure, aucune règle n'est appelée.
    "CII_D16B_INVOICE": ProfileRow(
        DOC_CII, ProfileStatus.PARTIALLY_SUPPORTED, ValidationLevel.SEMANTIC_RULES, "enabled",
        "cii_invoice", ResolutionReason.OK, ResolutionReason.OK,
        ResolutionReason.RULESET_INCOMPATIBLE, CII_D16B_STRUCTURE_FAILURE),
    "FACTURX_CII": ProfileRow(
        DOC_CII, ProfileStatus.PLANNED, ValidationLevel.FULL_PIPELINE, "absent",
        None, ResolutionReason.SYNTAX_VERSION_UNKNOWN, ResolutionReason.UNSUPPORTED_PROFILE,
        ResolutionReason.UNSUPPORTED_PROFILE, CII_LEGACY_GATE),
    "UBL_GENERIC_INVOICE": ProfileRow(
        DOC_UBL_INVOICE_SANS_PROFIL, ProfileStatus.PLANNED, ValidationLevel.XSD_ONLY, "absent",
        "ubl_invoice", ResolutionReason.OK, ResolutionReason.UNSUPPORTED_PROFILE,
        ResolutionReason.UNSUPPORTED_PROFILE, PLANNED_UBL),
    "UBL_GENERIC_CREDITNOTE": _ubl_creditnote_planned(ceiling=ValidationLevel.XSD_ONLY),
}

# Outcomes techniques (mode prudent, détection R5 réelle) : outcome, document,
# syntaxe, type, niveau atteint, libellé legacy de format.
OUTCOME_ROWS = [
    ("UNKNOWN_UBL_PROFILE", DOC_UBL_INVOICE_SANS_PROFIL, SyntaxType.UBL, DocumentType.INVOICE, "DETECTION_ONLY",
     "UBL 2.1"),
    ("UNKNOWN_UBL_PROFILE", DOC_UBL_CREDITNOTE, SyntaxType.UBL, DocumentType.CREDIT_NOTE, "DETECTION_ONLY", "UBL 2.1"),
    # R15-b — documents actualisés. Avant : les exemples officiels Peppol BIS 3.0 `valid/base-example.xml` et
    # `edge/base-negative-inv-correction.xml` servaient de « facture UBL au profil non reconnu ». Ils sont
    # désormais reconnus par leurs marqueurs (parcours prouvé dans tests/test_ubl_invoice_peppol.py) ; les deux
    # lignes gardent leur rôle avec deux factures qui restent non reconnues : l'exemple Peppol « aunz »
    # (#conformant#, autre spécification) et une facture portant l'identifiant de spécification Peppol sans
    # identifiant de processus (identification incomplète).
    ("UNKNOWN_UBL_PROFILE", DOC_PEPPOL_AUNZ, SyntaxType.UBL, DocumentType.INVOICE,
     "DETECTION_ONLY", "UBL 2.1"),
    ("UNKNOWN_UBL_PROFILE", DOC_PEPPOL_SANS_PROCESSUS, SyntaxType.UBL,
     DocumentType.INVOICE, "DETECTION_ONLY", "UBL 2.1"),
    # R19 — document actualisé (avant : l'exemple d'origine OpenPeppol `unsupported/base-creditnote-correction.xml`,
    # désormais reconnu comme avoir Peppol BIS : parcours prouvé dans tests/test_peppol_creditnote.py). La ligne
    # garde son rôle avec un avoir « Peppol » qui reste non reconnu : spécification Peppol étrangère « aunz »
    # (#conformant#), refusée par R004.
    ("UNKNOWN_UBL_PROFILE", DOC_PEPPOL_CN_AUNZ, SyntaxType.UBL,
     DocumentType.CREDIT_NOTE, "DETECTION_ONLY", "UBL 2.1"),
    ("UNKNOWN_CII_PROFILE", DOC_CII, SyntaxType.CII, DocumentType.INVOICE, "DETECTION_ONLY", "CII D22B"),
    ("UNKNOWN_PROFILE", DOC_UNKNOWN, SyntaxType.UNKNOWN, DocumentType.UNKNOWN, "NOT_STARTED", "UNKNOWN"),
]

RUNTIME_MODULE_DIRS = ("pipeline", "profiles", "rules", "parsers", "models", "api")
FORBIDDEN_RUNTIME_PATTERNS = {
    "schema_used": re.compile(r"schema_used"),
    "schematron_engine": re.compile(r"schematron|svrl", re.IGNORECASE),
    "personal_path": re.compile(r"GIGABYTE|[A-Za-z]:\\Users|/home/|/Users/"),
}


def _projection(result):
    report, trace = result.report, result.trace
    return Expected(
        report["processing_status"], report["compliance_status"], report["validation_level"],
        report["xsd_status"], report["ruleset_used"], trace.stop_reason or "", report["profil"],
        [e["code"] for e in report["erreurs"]],
    )


# ============================================================
# 17 scénarios distincts : 14 PROFILE + 3 OUTCOME
# ============================================================

def test_matrix_covers_fourteen_profiles_and_three_outcomes_separately():
    registry_ids = [p.profile_id for p in list_profiles()]
    assert len(registry_ids) == 14 and set(PROFILE_ROWS) == set(registry_ids)
    assert len(UNKNOWN_OUTCOME_CODES) == 3 and not set(UNKNOWN_OUTCOME_CODES) & set(registry_ids)
    assert {row[0] for row in OUTCOME_ROWS} == set(UNKNOWN_OUTCOME_CODES)
    assert len(set(PROFILE_ROWS) | set(UNKNOWN_OUTCOME_CODES)) == 17
    for outcome in UNKNOWN_OUTCOME_CODES:
        with pytest.raises(KeyError):
            get_profile(outcome)
    statuses = [row.status for row in PROFILE_ROWS.values()]
    # R15 : trois profils activés (AIFE BASE Invoice, EN16931 CreditNote, EN16931 Invoice) ;
    # après R13 : 2 et 12 ; avant R13 : 1 et 13.
    # R15-b : quatre profils activés (+ Peppol BIS Invoice) et dix PLANNED ; après R15-a : 3 et 11.
    # R17 — attendu actualisé (avant : 4 et 10) : cinq profils activés (+ CII D16B Invoice) et neuf PLANNED.
    # R19 — attendu actualisé (avant : 5 et 9) : six profils activés (+ Peppol BIS CreditNote) et huit PLANNED.
    assert statuses.count(ProfileStatus.PARTIALLY_SUPPORTED) == 6 and statuses.count(ProfileStatus.PLANNED) == 8
    assert "CII_D16B_INVOICE" in registry_ids and "CII_D22B_INVOICE" not in registry_ids
    assert sum(1 for row in PROFILE_ROWS.values() if row.e2e is AIFE_FULL) == 1
    assert len({r.ruleset_id for r in list_rulesets()}) == 14


# ============================================================
# Lignes PROFILE : registry réel, inventaire, bindings, resolvers R6/R7/R8
# ============================================================

@pytest.mark.parametrize("profile_id", list(PROFILE_ROWS), ids=list(PROFILE_ROWS))
def test_profile_row_registry_resources_and_resolvers(profile_id):
    row = PROFILE_ROWS[profile_id]
    profile = get_profile(profile_id)
    assert profile.profile_status is row.status and profile.max_validation_level is row.ceiling
    assert profile.schema_ref and profile.container_format is not ContainerFormat.UNKNOWN
    # Inventaire réel : sont activées la ressource AIFE BASE Invoice et, depuis
    # R13 et R15, les schémas OASIS des deux profils EN 16931 ; le XSD CreditNote
    # AIFE est déclaré mais inactif ; les autres schémas ne sont pas déclarés
    # (présence disque ≠ activation ; aucune ressource inventée).
    inventory = load_resource_inventory()
    descriptor = inventory.resources.get(profile.schema_ref)
    observed_resource = ("absent" if descriptor is None
                         else "enabled" if descriptor.enabled else "declared_disabled")
    assert observed_resource == row.resource, profile_id
    # R7 sur les capacités déclarées du profil : `ubl_invoice` et, depuis R13,
    # `ubl_creditnote` sont liés ; depuis R17, `cii_invoice` pour (CII, D16B, INVOICE).
    parser = resolve_parser(syntax=profile.syntax, syntax_version=profile.syntax_version,
                            document_type=profile.document_type)
    assert parser.parser_id == row.parser_id and parser.reason is row.parser_reason, profile_id
    assert parser.supported is (row.parser_reason is ResolutionReason.OK)
    if parser.supported:
        assert callable(PARSER_BINDINGS.get(parser.parser_id))
    # Détection R5 réelle du document de même syntaxe/type, telle que
    # l'orchestrateur la demande pour cette cible : aucun profil résolu, version
    # UNKNOWN ; la cible explicite n'y change rien. R15 : pour toute cible sauf le
    # service historique AIFE BASE, c'est la détection complète (égale à
    # detect_document) ; le service historique ne soumet pas le document à la
    # reconnaissance des autres profils de facture (sa facture porte le marqueur
    # EN 16931 et serait sinon attribuée à ce profil).
    context = ValidationTargetContext(profile_id=profile_id)
    detection_profiles = validator._detection_profiles(context, None)
    detection = resolve_profile(inspect_document(row.document), profiles=detection_profiles)
    if profile_id == "AIFE_BASE_UBL_INVOICE":
        assert detection_profiles is not None
        assert detect_document(row.document).resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    else:
        assert detection_profiles is None and detection == detect_document(row.document)
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    assert detection.syntax is profile.syntax and detection.document_type is profile.document_type
    registry = {p.profile_id: p for p in list_profiles()}
    schema = resolve_schema(detection, registry, inventory, resolution_context=context)
    assert schema.reason is row.r6_reason and schema.supported is (row.r6_reason is ResolutionReason.OK), profile_id
    # R17 — attendu actualisé (avant : le seul schéma sélectionnable était celui du service AIFE,
    # `(schema.xsd_path == "schemas/F1BASE_UBL-invoice-2.1.xsd") is schema.supported`) : le schéma D16B est
    # sélectionné pour la cible CII_D16B_INVOICE ; chaque sélection porte le schéma de son profil.
    expected_xsd = {"AIFE_BASE_UBL_INVOICE": AIFE_XSD_PATH, "CII_D16B_INVOICE": CII_D16B_XSD_PATH}.get(profile_id)
    assert schema.supported is (expected_xsd is not None), profile_id
    assert schema.xsd_path == expected_xsd, profile_id
    rulesets = resolve_rulesets(
        profile=profile, detection=detection, parser_resolution=parser,
        ruleset_registry={r.ruleset_id: r for r in list_rulesets()},
        model_type="CreditNote" if profile.document_type is DocumentType.CREDIT_NOTE else "Invoice",
        available_code_lists=available_code_list_ids(), resolution_context=context,
    )
    assert rulesets.reason is row.r8_reason and rulesets.declared_rulesets == profile.declared_rulesets
    assert rulesets.executable_rulesets == ((BASELINE,) if row.r8_reason is ResolutionReason.OK else ())
    assert (BASELINE in rulesets.executable_rulesets) is (profile_id == "AIFE_BASE_UBL_INVOICE")
    if profile_id == "CII_D16B_INVOICE":
        # R18, lot 1 (ajout) : avec le modèle que produit le parser CII, R8 retient le ruleset de la facture
        # CII, et lui seul (le second ruleset déclaré reste vide et désactivé) ; jamais le bundle AIFE.
        with_cii_model = resolve_rulesets(
            profile=profile, detection=detection, parser_resolution=parser,
            ruleset_registry={r.ruleset_id: r for r in list_rulesets()}, model_type="CiiInvoice",
            available_code_lists=available_code_list_ids(), resolution_context=context)
        assert with_cii_model.reason is ResolutionReason.OK
        assert with_cii_model.executable_rulesets == ("EN16931_CORE_CII_INVOICE",)


@pytest.mark.parametrize("profile_id", list(PROFILE_ROWS), ids=list(PROFILE_ROWS))
def test_profile_row_end_to_end_under_explicit_target(monkeypatch, tmp_path, profile_id):
    """Route réelle du moteur R9 sous cible explicite : seul le profil activé
    atteint son niveau maximal ; chaque profil PLANNED est refusé avant XSD
    (R6) ou par la gate legacy de format (documents CII), sans XSD, parser,
    résolution de rulesets ni règle."""
    row = PROFILE_ROWS[profile_id]
    profile = get_profile(profile_id)
    spies = _Spies(monkeypatch)
    result = validate_document(str(row.document), output_dir=str(tmp_path),
                               service_context=ValidationTargetContext(profile_id=profile_id))
    trace, report = result.trace, result.report
    assert _projection(result) == row.e2e, profile_id
    # La cible explicite n'est attribuée qu'après les gates legacy : un document
    # CII est refusé par la gate de format avant toute attribution de profil.
    # R13 : une cible à marqueurs requis n'est pas étiquetée « service legacy ».
    # R17 : une cible « à cible explicite obligatoire » (CII D16B) non plus.
    structure_checked = row.e2e is CII_D16B_STRUCTURE_FAILURE
    expected_source = (validator.PROFILE_SOURCE_NONE if row.e2e is CII_LEGACY_GATE
                       else validator.PROFILE_SOURCE_EXPLICIT_TARGET
                       if profile.required_marker_ids or profile_id in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
                       else validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT)
    assert trace.profile_source == expected_source and trace.service_context.profile_id == profile_id
    assert trace.detection.resolved_profile_id is None
    assert report["code_statut"] == (250 if row.e2e is AIFE_FULL else 251)
    assert report["nb_erreurs"] == len(row.e2e.error_codes)
    activated = row.e2e is AIFE_FULL
    assert (trace.validation_level is profile.max_validation_level) is activated, profile_id
    assert (trace.profile is not None and report["profile_id"] == profile_id) is (row.e2e is not CII_LEGACY_GATE)
    if row.e2e is CII_LEGACY_GATE:
        # Gate legacy de format : aucune résolution R6 n'a eu lieu.
        assert trace.schema_resolution is None and trace.profile is None
        assert spies.count("resolve_schema") == 0
    elif structure_checked:
        # R17 — attendu actualisé (avant : ligne CII refusée par la gate legacy de format, aucune résolution
        # R6). Le schéma D16B est sélectionné et réellement exécuté ; il échoue pour ce document : niveau
        # XSD_ONLY (plafond PARSED non atteint), version publiée = celle du schéma sélectionné.
        assert profile_id == "CII_D16B_INVOICE"
        assert trace.schema_resolution.supported is True and trace.schema_resolution.xsd_path == CII_D16B_XSD_PATH
        assert trace.selected_profile_id == profile_id and trace.requested_target == profile_id
        assert trace.xsd_status is XsdStatus.FAILED and trace.xsd_used == "CrossIndustryInvoice_100pD16B.xsd"
        assert report["syntax_version"] == "CII_D16B" and report["profile_status"] == row.status.value
        # R18, lot 1 — attendu actualisé (avant : max_validation_level « PARSED ») : plafond SEMANTIC_RULES,
        # non atteint par ce document (arrêt à la structure).
        assert report["max_validation_level"] == "SEMANTIC_RULES" and report["format_detecte"] == "CII D16B"
        assert spies.count("resolve_schema") == 1 and spies.count("resolve_parser") == 0
    elif not activated:
        assert trace.schema_resolution is not None and trace.schema_resolution.supported is False
        assert trace.schema_resolution.reason is row.r6_reason and trace.schema_resolution.xsd_path is None
        assert report["max_validation_level"] == profile.max_validation_level.value
        # Résolution R6 refusée : la version publiée reste la version observée
        # (UNKNOWN), jamais celle d'une résolution refusée ni de la cible.
        assert report["profile_status"] == row.status.value and report["syntax_version"] == "UNKNOWN"
    assert spies.count("validate_xsd") == (1 if activated else 0)
    assert spies.count("parse_ubl") == (1 if activated else 0)
    assert spies.count("resolve_rulesets") == (1 if activated else 0)
    assert spies.count("dispatch_rules") == (1 if activated else 0)
    assert spies.rule_counts() == expected_rule_counts(1 if activated else 0)
    assert trace.ruleset_used == ((BASELINE,) if activated else ())
    # R17 — attendu actualisé (avant : aucun schéma exécuté hors AIFE) : le schéma D16B de la ligne CII.
    expected_xsd_used = ("F1BASE_UBL-invoice-2.1.xsd" if activated
                         else "CrossIndustryInvoice_100pD16B.xsd" if structure_checked else None)
    assert report["xsd_used"] == expected_xsd_used
    assert report["sources_validation"] == (
        report["sources_validation"] if activated
        else {"xsd": "CrossIndustryInvoice_100pD16B.xsd"} if structure_checked else {})
    assert trace.parser_resolution is None or activated
    assert trace.technical_failure is None


# ============================================================
# Lignes OUTCOME : mode prudent, détection R5 réelle, aucun profil
# ============================================================

@pytest.mark.parametrize("outcome, document, syntax, document_type, level, legacy_format", OUTCOME_ROWS,
                         ids=[f"{row[0]}:{row[1].name}" for row in OUTCOME_ROWS])
def test_outcome_row_in_prudent_mode(monkeypatch, tmp_path, outcome, document, syntax, document_type, level,
                                     legacy_format):
    assert outcome in UNKNOWN_OUTCOME_CODES
    spies = _Spies(monkeypatch)
    result = validate_document(str(document), output_dir=str(tmp_path))
    trace, report = result.trace, result.report
    assert trace.detection.syntax is syntax and trace.detection.document_type is document_type
    assert trace.detection.resolved_profile_id is None and trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert trace.profile is None and trace.profile_source == validator.PROFILE_SOURCE_NONE
    assert trace.processing_status is ProcessingStatus.UNKNOWN_PROFILE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level.value == level and trace.xsd_status is XsdStatus.NOT_RUN
    # R6 réellement consulté en mode prudent : refus UNKNOWN_PROFILE, aucun XSD implicite.
    # Avenant A4 du 20/11/2026 (exception R9-A4) — attendu actualisé pour la seule ligne du document CII
    # (avant : `spies.count("resolve_schema") == 1` pour toute ligne). Ce document déclare exactement la
    # spécification EN 16931 : R6 est consulté une fois pour l'observation de compatibilité structurelle (le
    # schéma D16B est alors exécuté une fois, hors du validateur historique compté ci-dessous ; issue
    # NON_COMPATIBLE, aucun profil choisi), puis une fois pour le refus UNKNOWN_PROFILE publié. Aucun profil,
    # aucun XSD publié, aucun parser, aucune règle : inchangé.
    assert spies.count("resolve_schema") == (2 if document == DOC_CII else 1)
    if document == DOC_CII:
        assert trace.structural_compatibility.outcome == "NON_COMPATIBLE"
    else:
        assert trace.structural_compatibility is None
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert trace.schema_resolution.xsd_path is None
    assert spies.count("validate_xsd") == 0 and spies.count("parse_ubl") == 0
    assert spies.count("resolve_parser") == 0 and spies.count("resolve_rulesets") == 0
    assert spies.count("dispatch_rules") == 0 and all(n == 0 for n in spies.rule_counts().values())
    assert trace.ruleset_used == () and trace.parser_resolution is None and trace.ruleset_resolution is None
    assert report["profil"] == "INCONNU" and report["code_statut"] == 251 and report["profile_id"] is None
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["validation_level"] == level and report["xsd_status"] == "NOT_RUN"
    assert report["xsd_used"] is None and report["ruleset_used"] == [] and report["sources_validation"] == {}
    assert report["syntax"] == syntax.value and report["syntax_version"] == "UNKNOWN"
    assert report["format_detecte"] == legacy_format
    assert [e["code"] for e in report["erreurs"]] == [trace.detection.reason.value]


# ============================================================
# Critères mesurables R11 : 0 route interdite sur la matrice complète
# ============================================================

def test_no_forbidden_routing_across_the_whole_matrix(monkeypatch, tmp_path):
    """Sur les 14 profils sous cible explicite et les 7 documents des outcomes :
    le bundle AIFE BASE n'est exécuté que pour AIFE_BASE_UBL_INVOICE (une fois
    par document), aucun XSD/parser/règle pour les autres lignes, aucun
    `ruleset_used` ailleurs, aucune règle AIFE sur Peppol/FULL/CreditNote/CII."""
    spies = _Spies(monkeypatch)
    executed = {}
    for profile_id, row in PROFILE_ROWS.items():
        result = validate_document(str(row.document), output_dir=str(tmp_path / profile_id),
                                   service_context=ValidationTargetContext(profile_id=profile_id))
        executed[profile_id] = result.trace.ruleset_used
    for index, (outcome, document, *_rest) in enumerate(OUTCOME_ROWS):
        result = validate_document(str(document), output_dir=str(tmp_path / f"{outcome}_{index}"))
        executed[f"{outcome}:{document.name}"] = result.trace.ruleset_used
    assert executed["AIFE_BASE_UBL_INVOICE"] == (BASELINE,)
    assert all(used == () for key, used in executed.items() if key != "AIFE_BASE_UBL_INVOICE")
    assert spies.count("validate_xsd") == 1 and spies.count("parse_ubl") == 1
    assert spies.count("dispatch_rules") == 1 and spies.rule_counts() == expected_rule_counts(1)
    # R17 — attendu actualisé (avant : 12 + …, « 14 profils − 2 documents CII (gate legacy) ») : la cible
    # CII_D16B_INVOICE ne passe plus par la gate legacy ; seule la ligne FACTURX_CII y est arrêtée.
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : 13 + len(OUTCOME_ROWS)) : une consultation de plus,
    # celle de l'observation de compatibilité structurelle du document CII des lignes d'outcome (sans cible).
    assert spies.count("resolve_schema") == 13 + len(OUTCOME_ROWS) + 1  # 14 profils − 1 document CII (gate legacy)


# ============================================================
# Scan runtime consolidé : aucun usage interdit dans le code de production
# ============================================================

def _runtime_modules():
    modules = sorted(PROJECT_ROOT.glob("*.py"))
    for directory in RUNTIME_MODULE_DIRS:
        modules.extend(sorted((PROJECT_ROOT / directory).rglob("*.py")))
    return modules


def _code_tokens(source):
    """Jetons de code (noms, opérateurs, littéraux courts) : les commentaires et
    les chaînes à triple guillemets (docstrings, textes) sont des mentions
    documentaires, pas des usages runtime."""
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type == tokenize.COMMENT:
            continue
        if token.type == tokenize.STRING and token.string.lstrip("rRbBuUfF").startswith(('"""', "'''")):
            continue
        yield token.string


def test_runtime_modules_have_no_schema_used_schematron_or_personal_paths():
    modules = _runtime_modules()
    assert len(modules) >= 20 and any(m.name == "validator.py" for m in modules)
    offenders = {}
    for module in modules:
        code = " ".join(_code_tokens(module.read_text(encoding="utf-8")))
        for name, pattern in FORBIDDEN_RUNTIME_PATTERNS.items():
            if pattern.search(code):
                offenders.setdefault(module.relative_to(PROJECT_ROOT).as_posix(), []).append(name)
    assert offenders == {}, offenders
    # Les artefacts Schematron ne sont ni importés ni exécutés : aucun moteur
    # Schematron, aucun flux SVRL dans les dépendances runtime des modules.
    for module in modules:
        source = module.read_text(encoding="utf-8")
        assert "isoschematron" not in source and "lxml.isoschematron" not in source, module.name
