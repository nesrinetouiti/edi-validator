# pipeline/validator.py
# Orchestrateur canonique du pipeline (R9) : un seul moteur d'exécution,
# validate_document(...), et une façade legacy validate_invoice(...) qui lui
# délègue avec un contexte de service explicite.
#
# Ordre du moteur (guide §1.1, R9 D.1) :
#   check_file → détection minimale sûre (R5) → resolve_schema (R6)
#   → validation XSD réelle (arrêt immédiat si échec) → plafond du profil
#   → resolve_parser (R7) → appel du binding parser → resolve_rulesets (R8)
#   → dispatch_rules (R9) → generate_report (point d'écriture unique).
#
# Mode prudent (service_context=None) : un profil inconnu ou non résolu n'entraîne
# ni XSD implicite, ni parser, ni règle ; la raison stable est portée dans le
# rapport et la compliance interne reste NOT_EVALUATED. Seule exception :
# l'exception R9-A4 (avenant A4 du 20/11/2026), observation de compatibilité
# structurelle d'un document CII avec le schéma D16B, à sept conditions
# cumulatives (_structural_compatibility_candidate) ; hors de ces conditions,
# aucun schéma n'est exécuté sans profil résolu.
#
# Façade legacy validate_invoice : le service historique « AIFE BASE Invoice »
# est une cible de validation explicitement demandée par l'appelant
# (ValidationTargetContext, profiles/resolution_context.py). Elle est
# distinguée des faits détectés : la DetectionResult réelle (profil None,
# version UNKNOWN, aucun marqueur ajouté) est transmise telle quelle aux
# resolvers R6/R8, qui reçoivent la cible séparément ; aucune DetectionResult
# secondaire n'est construite. La cible n'est jamais une qualification
# normative du document ni un fallback du mode prudent, et n'écrase jamais un
# profil positivement résolu par R5.

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional

from lxml import etree
from config.settings import Settings

from pipeline.format_detector import (
    FORMAT_CII,
    FORMAT_UBL,
    FORMAT_UNKNOWN,
    FormatDetectionError,
    detect_format,
)
from pipeline.input_handler import InputError, check_file
from pipeline.parser_resolver import PARSER_BINDINGS, resolve_parser
from pipeline.report_generator import generate_report
from pipeline.rules_validator import RulesValidationResult
from pipeline.schema_resolver import resolve_schema
from pipeline import xsd_validator as _xsd_engine
from pipeline.xsd_validator import XsdValidationResult, validate_xsd
from profiles.detector import inspect_document, resolve_profile
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    ParserResolution,
    ProcessingStatus,
    ProfileDefinition,
    ProfileStatus,
    ResolutionReason,
    RulesetDefinition,
    RulesetResolution,
    SchemaResolution,
    SyntaxType,
    ValidationLevel,
    XsdStatus,
)
from profiles.registry import (
    PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID,
    PEPPOL_BIS_CREDITNOTE_PROCESS_IDS,
    PEPPOL_BIS_CREDITNOTE_PROCESS_IDS_OUTSIDE_LOCAL_SUPPORT,
    ResourceInventory,
    list_profiles,
    load_resource_inventory,
)
from profiles.resolution_context import (
    CII_SPECIFICATION_ABSENT,
    CII_SPECIFICATION_IDS,
    CII_SPECIFICATION_MULTIPLE,
    CII_VERSION_NOT_ESTABLISHED_SENTENCE,
    EXPLICIT_TARGET_REQUIRED_PROFILE_IDS,
    INTERNAL_CONTEXT_LABEL,
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    STRUCTURAL_COMPATIBILITY_COMPATIBLE,
    STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL,
    STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE,
    STRUCTURAL_COMPATIBILITY_NOT_ESTABLISHED,
    STRUCTURAL_COMPATIBILITY_PROFILE_IDS,
    TARGET_PROVENANCE_DETECTION,
    TARGET_PROVENANCE_EXPLICIT_CONFIRMED,
    TARGET_PROVENANCE_EXPLICIT_REQUIRED,
    TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY,
    UBL_VERSION_DECLARED_2_0,
    UBL_VERSION_EDGE_WHITESPACE,
    UBL_VERSION_EMPTY,
    UBL_VERSION_HIGHER_THAN_2_1,
    UBL_VERSION_MULTIPLE,
    UBL_VERSION_POLICY_PROFILE_IDS,
    CiiSpecificationDeclaration,
    CiiSpecificationPolicyOutcome,
    UblVersionDeclaration,
    UblVersionPolicyOutcome,
    ValidationTargetContext,
    evaluate_cii_specification_policy,
    evaluate_ubl_version_policy,
)
from rules.dispatcher import (
    DispatchError,
    RuleScopeSummary,
    RuleValidationResult,
    available_code_list_ids,
    dispatch_rules,
    summarize_rule_scope,
)
from rules.ruleset_registry import list_rulesets
from rules.ruleset_resolver import resolve_rulesets

# Racine fixe du projet : le XSD sélectionné est toujours ancré ici, jamais
# relatif au répertoire courant.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Étapes tracées (noms stables, internes à la trace).
STEP_CHECK_FILE = "check_file"
STEP_DETECTION = "detect_document"
STEP_LEGACY_FORMAT_GATE = "legacy_format_gate"
STEP_LEGACY_DOCUMENT_TYPE_GATE = "legacy_document_type_gate"
STEP_INVENTORY = "load_resource_inventory"
STEP_SCHEMA_RESOLUTION = "resolve_schema"
STEP_XSD = "validate_xsd"
STEP_PARSER_RESOLUTION = "resolve_parser"
STEP_PARSE = "parse"
STEP_RULESET_RESOLUTION = "resolve_rulesets"
STEP_DISPATCH = "dispatch_rules"
STEP_REPORT = "generate_report"
# Avenant A4 (exception R9-A4) : observation de compatibilité structurelle CII
# D16B, sans profil résolu ni cible (une exécution du schéma, au plus).
STEP_STRUCTURAL_COMPATIBILITY = "observe_structural_compatibility"

# Provenance du profil appliqué.
PROFILE_SOURCE_NONE = "NONE"
PROFILE_SOURCE_DETECTION = "DETECTION"
PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT = "LEGACY_SERVICE_CONTEXT"
# R13 : cible explicitement demandée pour un profil à marqueurs requis. Elle
# n'est jamais étiquetée comme le service historique et ne force jamais le
# profil : la détection doit l'avoir positivement confirmé.
PROFILE_SOURCE_EXPLICIT_TARGET = "EXPLICIT_TARGET"
# Avenant A4 du 20/11/2026 : profil de validation choisi par compatibilité
# structurelle, sans cible de l'appelant (spécification exacte et unique, schéma
# D16B valide). Ni détection (R5 ne reconnaît jamais un profil CII), ni cible :
# ce n'est ni une identification de profil ni une preuve de version.
PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY = "STRUCTURAL_COMPATIBILITY"

# Raisons d'arrêt propres à l'orchestrateur (les autres raisons sont les valeurs
# de DetectionReason / ResolutionReason).
STOP_MAX_VALIDATION_LEVEL_REACHED = "MAX_VALIDATION_LEVEL_REACHED"
STOP_TECHNICAL_FAILURE = "TECHNICAL_FAILURE"

# Plafonds déclarés (max_validation_level) : ce qu'un profil autorise au plus.
# Le niveau réellement atteint n'est jamais déduit du plafond.
_LEVELS_WITHOUT_XSD = frozenset({ValidationLevel.NOT_STARTED, ValidationLevel.DETECTION_ONLY})
_LEVELS_WITHOUT_PARSER = frozenset({ValidationLevel.XSD_ONLY})
_LEVELS_WITHOUT_RULES = frozenset({ValidationLevel.PARSED})


# ============================================================
# Cible de service legacy — explicite, jamais déduite
# ============================================================

# Service historique de validate_invoice : AIFE BASE Invoice (bundle V3_19).
# Seule l'identité du profil est portée ; syntaxe, version, type, schéma et
# rulesets proviennent du registry R4.
LEGACY_AIFE_BASE_INVOICE_SERVICE = ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")


# ============================================================
# Trace d'exécution — locale à un appel, jamais globale
# ============================================================

@dataclass(frozen=True)
class TechnicalFailure:
    """Défaillance technique contrôlée à une frontière du moteur. `cause` est
    conservée en mémoire (jamais sérialisée) ; aucun chemin absolu public."""

    step: str
    exception_type: str
    cause: BaseException
    ruleset_id: str | None = None
    implementation_id: str | None = None


@dataclass(frozen=True)
class StructuralCompatibility:
    """Avenant A4 — observation de compatibilité structurelle d'un document CII
    avec le schéma du profil de validation candidat (exception R9-A4).

    `outcome` : COMPATIBLE (schéma exécuté, aucune erreur), NON_COMPATIBLE
    (schéma exécuté, erreurs : ni publiées, ni comptées, aucun profil choisi) ou
    NON_ETABLIE (ressource refusée par R6, schéma illisible ou exception
    technique : aucun profil choisi). `schema_executed` : nom du schéma
    réellement exécuté pour l'observation (None si aucune exécution n'a abouti).
    `reason` : raison du refus de ressource ou type de l'exception (NON_ETABLIE
    seulement). Ce n'est jamais une identification de profil ni de version, ni
    une conformité."""

    profile_id: str
    outcome: str
    schema_executed: str | None = None
    reason: str | None = None


class StructuralCompatibilityNotEstablished(Exception):
    """Cause conservée en mémoire (jamais publiée telle quelle) lorsque R6 refuse
    la ressource du schéma de l'observation (déclaration, activation, fichier,
    empreinte) : la compatibilité n'est pas établie."""


@dataclass
class ExecutionTrace:
    """Faits réellement exécutés pour un document (préparation R10)."""

    service_context: ValidationTargetContext | None = None
    executed_steps: list[str] = field(default_factory=list)
    input_error: InputError | None = None
    legacy_format: str | None = None
    detection: DetectionResult | None = None
    profile_source: str = PROFILE_SOURCE_NONE
    profile: ProfileDefinition | None = None
    resolution_input: DetectionResult | None = None
    schema_resolution: SchemaResolution | None = None
    xsd_status: XsdStatus = XsdStatus.NOT_RUN
    xsd_used: str | None = None
    xsd_result: XsdValidationResult | None = None
    parser_resolution: ParserResolution | None = None
    parser_used: str | None = None
    model_type: str | None = None
    ruleset_resolution: RulesetResolution | None = None
    rule_result: RuleValidationResult | None = None
    # R14 : portée réelle des règles exécutées (appelées / évaluées / non
    # évaluées / en violation). None pour le bundle historique AIFE.
    rule_scope: RuleScopeSummary | None = None
    technical_failure: TechnicalFailure | None = None
    stop_reason: str | None = None
    processing_status: ProcessingStatus | None = None
    compliance_status: ComplianceStatus | None = None
    validation_level: ValidationLevel | None = None
    # R13 / INC-5 — provenance de la cible, jamais confondue : profil détecté
    # par R5, cible demandée par l'appelant, profil finalement sélectionné
    # (None si aucun schéma n'a été sélectionné) et provenance de la sélection.
    detected_profile_id: str | None = None
    requested_target: str | None = None
    selected_profile_id: str | None = None
    target_provenance: str | None = None
    # Contexte de cible interne créé après détection positive (E1/G-03) :
    # libellé de trace, pas une valeur d'énumération.
    internal_target_context: str | None = None
    # R13 / INC-3 — déclaration brute de cbc:UBLVersionID et décision de la
    # politique de version (schéma sélectionnable / ruleset exécutable).
    ubl_version_declaration: UblVersionDeclaration | None = None
    ubl_version_policy: UblVersionPolicyOutcome | None = None
    # R17 — déclaration brute de la spécification d'un document CII et décision
    # de la politique « cible explicite obligatoire » (None si elle n'a pas été
    # évaluée : aucune cible de ce type, ou document d'une autre syntaxe).
    cii_specification_declaration: CiiSpecificationDeclaration | None = None
    cii_specification_policy: CiiSpecificationPolicyOutcome | None = None
    # Avenant A4 — observation de compatibilité structurelle, distincte du
    # profil détecté (detected_profile_id, toujours nul pour CII) et du profil
    # choisi (selected_profile_id). None : observation non tentée (une des sept
    # conditions de l'exception R9-A4 n'est pas réunie ; aucun schéma exécuté).
    structural_compatibility: "StructuralCompatibility | None" = None
    # X1/X2 — réglages validés injectés par l'appelant (config/settings.py) ;
    # jamais sérialisés. None : réglages par défaut (contrat V3 Core).
    settings: "Settings | None" = field(default=None, repr=False, compare=False)
    # X2 — chemin local du document accepté (mémoire seulement, jamais publié),
    # propositions de correction calculées (None : X2 désactivée) et lien d'un
    # candidat corrigé vers son original (None : document original).
    source_path: str | None = field(default=None, repr=False, compare=False)
    correction_proposals: tuple | None = field(default=None, repr=False, compare=False)
    correction_link: Mapping | None = field(default=None, repr=False, compare=False)

    def step(self, name: str) -> None:
        self.executed_steps.append(name)

    @property
    def profile_id(self) -> str | None:
        return self.profile.profile_id if self.profile is not None else None

    @property
    def ruleset_used(self) -> tuple[str, ...]:
        """Rulesets réellement achevés (jamais seulement résolus)."""
        return self.rule_result.executed_rulesets if self.rule_result is not None else ()


@dataclass(frozen=True)
class DocumentValidation:
    report: dict
    trace: ExecutionTrace


# ============================================================
# Helpers privés
# ============================================================

def _legacy_format_label(detection: DetectionResult) -> str:
    """Libellé legacy dérivé des seuls faits syntaxiques (même mapping que
    pipeline/format_detector.py::_detect_xml_format, sans seconde lecture)."""
    if detection.syntax is SyntaxType.UBL:
        return FORMAT_UBL
    if detection.syntax is SyntaxType.CII:
        return FORMAT_CII
    return FORMAT_UNKNOWN


def _detection_level(detection: DetectionResult | None) -> ValidationLevel:
    if detection is None:
        return ValidationLevel.NOT_STARTED
    if detection.syntax is not SyntaxType.UNKNOWN or detection.document_type is not DocumentType.UNKNOWN:
        return ValidationLevel.DETECTION_ONLY
    return ValidationLevel.NOT_STARTED


def _extract_id_light(filepath: str) -> Optional[str]:
    """
    Extraction légère du numéro de facture (cbc:ID) depuis un fichier XML.

    Utilisée uniquement après un échec XSD pour enrichir le rapport JSON
    avec l'identifiant du document, même quand la validation a échoué.

    Conditions strictes — cette fonction :
      - ne lance PAS le parser métier
      - ne lance PAS les règles métier
      - ne considère PAS le document comme valide
      - extrait UNIQUEMENT cbc:ID (premier enfant direct de la racine)
      - retourne None silencieusement si toute erreur survient

    Cas où elle retourne None (attendu et correct) :
      - XML mal formé (lxml ne peut pas parser)
      - cbc:ID absent du document
      - toute autre exception
    """
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        tree   = etree.parse(filepath, parser)
        root   = tree.getroot()
        NS_CBC = (
            "urn:oasis:names:specification:ubl:"
            "schema:xsd:CommonBasicComponents-2"
        )
        # Chercher cbc:ID enfant direct de la racine en priorité
        # (c'est l'identifiant de la facture, pas un ID imbriqué)
        el = root.find(f"{{{NS_CBC}}}ID")
        if el is None:
            # Fallback : premier cbc:ID dans le document
            el = root.find(f".//{{{NS_CBC}}}ID")
        if el is not None and el.text and el.text.strip():
            return el.text.strip()
    except Exception:
        pass
    return None


def _finish(
    trace: ExecutionTrace,
    *,
    output_dir: str,
    processing_status: ProcessingStatus,
    compliance_status: ComplianceStatus,
    validation_level: ValidationLevel,
    stop_reason: str | None,
    invoice_id: Optional[str] = None,
    format_detected: Optional[str] = None,
    input_error: Optional[InputError] = None,
    xsd_result: Optional[XsdValidationResult] = None,
    rules_result: Optional[RulesValidationResult] = None,
    document_type: Optional[str] = None,
    xsd_used: Optional[str] = None,
) -> DocumentValidation:
    """Point d'écriture unique du rapport : toute sortie du moteur passe ici."""
    input_error = _with_cii_version_sentence(trace, input_error)
    trace.processing_status = processing_status
    trace.compliance_status = compliance_status
    trace.validation_level = validation_level
    trace.stop_reason = stop_reason
    if input_error is not None:
        trace.input_error = input_error
    trace.step(STEP_REPORT)
    _propose_corrections(trace, xsd_result)
    report = generate_report(
        invoice_id=invoice_id,
        format_detected=format_detected,
        input_error=input_error,
        xsd_result=xsd_result,
        rules_result=rules_result,
        anomaly_score=None,
        output_dir=output_dir,
        document_type=document_type,
        xsd_used=xsd_used,
        execution_trace=trace,
        settings=trace.settings,
    )
    return DocumentValidation(report=report, trace=trace)


CORRECTION_LINK_KEYS = ("correction_run_id", "original_sha256", "corrected_sha256", "fichier_corrige")
_DOCUMENT_TYPE_LABELS = {DocumentType.INVOICE: "Invoice", DocumentType.CREDIT_NOTE: "CreditNote"}


def _propose_corrections(trace: ExecutionTrace, xsd_result: Optional[XsdValidationResult]) -> None:
    """X2 — propositions calculées une fois, avant le rapport, seulement si l'indicateur
    principal est actif et qu'un XSD du profil réellement résolu a échoué."""
    settings = trace.settings
    if settings is None or not settings.xml_correction_enabled:
        return
    proposals: tuple = ()
    resolution = trace.schema_resolution
    if (xsd_result is not None and xsd_result.has_errors() and trace.profile is not None
            and resolution is not None and trace.source_path and trace.detection is not None):
        from pipeline.xml_correction import CorrectionContext, propose_corrections
        context = CorrectionContext(
            profile_id=trace.profile.profile_id,
            document_type=_DOCUMENT_TYPE_LABELS.get(trace.detection.document_type),
            syntax=trace.detection.syntax.value, xsd_used=trace.xsd_used,
            xsd_path=resolution.xsd_path, schema_ref=resolution.schema_ref,
            ruleset_used=tuple(trace.ruleset_used))
        proposals = propose_corrections(trace.source_path, xsd_result.errors, context)
    trace.correction_proposals = proposals


def _cii_version_sentence_applies(trace: ExecutionTrace) -> bool:
    """Avenant A4, clause C12 : la phrase « version non établie » accompagne le
    rapport de tout document CII (conteneur XML) traité par le moteur
    multiprofil sans cible, ou sous la cible d'un profil de
    STRUCTURAL_COMPATIBILITY_PROFILE_IDS. Le service historique AIFE et les
    cibles des autres profils ne sont jamais concernés."""
    detection = trace.detection
    if (
        detection is None
        or detection.container_format is not ContainerFormat.XML
        or detection.syntax is not SyntaxType.CII
    ):
        return False
    context = trace.service_context
    return context is None or context.profile_id in STRUCTURAL_COMPATIBILITY_PROFILE_IDS


def _with_cii_version_sentence(trace: ExecutionTrace, input_error: Optional[InputError]) -> Optional[InputError]:
    """Avenant A4, clause C12, rapport sans profil de validation (aucune mention
    de portée) : la phrase est portée par le message du refus ou de la
    défaillance publié, une seule fois. Avec un profil de
    STRUCTURAL_COMPATIBILITY_PROFILE_IDS, elle est portée par la mention de
    portée (pipeline/report_generator.py) : le message n'est pas modifié."""
    if (
        input_error is None
        or trace.profile is not None
        or not _cii_version_sentence_applies(trace)
        or CII_VERSION_NOT_ESTABLISHED_SENTENCE in (input_error.message or "")
    ):
        return input_error
    return InputError(
        code=input_error.code,
        message=f"{input_error.message} {CII_VERSION_NOT_ESTABLISHED_SENTENCE}",
        line=input_error.line,
        column=input_error.column,
    )


def _technical_failure(
    trace: ExecutionTrace,
    step: str,
    exc: BaseException,
    *,
    ruleset_id: str | None = None,
    implementation_id: str | None = None,
) -> InputError:
    """Enregistre la cause dans la trace et construit l'erreur publique sans
    chemin interne (seul le type d'exception et l'étape sont publiés)."""
    trace.technical_failure = TechnicalFailure(
        step=step,
        exception_type=type(exc).__name__,
        cause=exc,
        ruleset_id=ruleset_id,
        implementation_id=implementation_id,
    )
    detail = f" ({implementation_id})" if implementation_id else ""
    return InputError(
        code=STOP_TECHNICAL_FAILURE,
        message=(
            f"Défaillance technique lors de l'étape '{step}'{detail} : "
            f"{type(exc).__name__}. La validation n'a pas pu être conclue."
        ),
    )


def _refusal_error(reason: str, message: str) -> InputError:
    return InputError(code=reason, message=message)


def _document_identifier(model: object) -> Optional[str]:
    """Identifiant du document pour le rapport, selon le type réel du modèle :
    numéro de facture (Invoice.invoice_id) ou numéro d'avoir
    (CreditNote.credit_note_id). Un avoir n'est jamais lu comme une facture."""
    if model is None:
        return None
    if type(model).__name__ == "CreditNote":
        return getattr(model, "credit_note_id", None)
    return getattr(model, "invoice_id", None)


# Les libellés du validateur XSD ont été rédigés pour le service historique
# « facture AIFE BASE ». Pour un avoir validé contre le schéma OASIS, ils sont
# reformulés par cette table fermée (aucune information ajoutée ni retirée) :
# un message ne doit jamais attribuer un avoir EN 16931 au profil AIFE BASE.
_CREDITNOTE_WORDING: tuple[tuple[str, str], ...] = (
    ("selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "selon le schéma UBL 2.1 CreditNote (OASIS)"),
    ("F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "UBL-CreditNote-2.1.xsd (OASIS UBL 2.1)"),
    ("du profil AIFE BASE", "du schéma UBL 2.1 CreditNote"),
    ("le profil AIFE BASE", "le schéma UBL 2.1 CreditNote"),
    ("la structure Invoice", "la structure CreditNote"),
    ("lignes de facture", "lignes d’avoir"),
    ("Ligne de facture", "Ligne d’avoir"),
    ("ligne de facture", "ligne d’avoir"),
    ("de la facture", "de l’avoir"),
    ("la facture", "l’avoir"),
)


def _creditnote_wording(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    for source, replacement in _CREDITNOTE_WORDING:
        text = text.replace(source, replacement)
    return text


# R15 : profils de facture validés contre le schéma OASIS UBL 2.1 Invoice (et
# non contre le schéma AIFE F1 BASE). Les libellés du validateur XSD historique
# nomment le schéma et le profil AIFE : pour ces profils, ils sont reformulés
# par cette table fermée (aucune information ajoutée ni retirée). Le service
# historique AIFE BASE n'est jamais concerné.
# R15-b : la facture Peppol BIS est validée contre le même schéma OASIS.
OASIS_INVOICE_SCHEMA_PROFILE_IDS: frozenset[str] = frozenset(
    {"EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE"}
)
_OASIS_INVOICE_WORDING: tuple[tuple[str, str], ...] = (
    ("selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "selon le schéma UBL 2.1 Invoice (OASIS)"),
    ("F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "UBL-Invoice-2.1.xsd (OASIS UBL 2.1)"),
    ("du profil AIFE BASE", "du schéma UBL 2.1 Invoice"),
    ("le profil AIFE BASE", "le schéma UBL 2.1 Invoice"),
)


def _oasis_invoice_wording(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    for source, replacement in _OASIS_INVOICE_WORDING:
        text = text.replace(source, replacement)
    return text


# R17 : profils validés contre le schéma UN/CEFACT CII D16B (sous-ensemble
# SCRDM distribué par CEN/TC 434, variante non couplée). Le validateur XSD
# historique refuse toute racine qui n'est pas une facture UBL, avant même de
# lire le schéma fourni : comme pour l'avoir (R13), le schéma sélectionné est
# exécuté ici avec les mêmes composants, et ses libellés — rédigés pour le
# service « facture AIFE BASE » — sont reformulés par cette table fermée
# (aucune information ajoutée ni retirée). Un message ne doit jamais attribuer
# une facture CII au profil AIFE BASE ni au schéma F1 BASE.
CII_D16B_SCHEMA_PROFILE_IDS: frozenset[str] = frozenset({"CII_D16B_INVOICE"})
_CII_D16B_WORDING: tuple[tuple[str, str], ...] = (
    ("selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "selon le schéma CII D16B (UN/CEFACT)"),
    ("F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)", "CrossIndustryInvoice_100pD16B.xsd (UN/CEFACT CII D16B)"),
    ("du profil AIFE BASE", "du schéma CII D16B"),
    ("le profil AIFE BASE", "le schéma CII D16B"),
    ("la structure Invoice", "la structure CrossIndustryInvoice"),
)

# R17 (décision D-3) — libellé public `format_detecte` d'un document CII traité
# sous la cible explicite d'un profil de CII_D16B_SCHEMA_PROFILE_IDS. Le libellé
# historique « CII D22B » (pipeline/format_detector.py, figé par l'oracle V3)
# reste celui du service historique et de tout parcours sans cette cible ; il
# n'est jamais publié à côté de `CII_D16B_INVOICE` :
#   - profil sélectionné (spécification confirmée, schéma D16B retenu) : la
#     version est celle de la cible demandée et du schéma exécuté ;
#   - cible demandée mais refusée avant toute sélection : seule la syntaxe est
#     établie, aucune version n'est affirmée.
CII_D16B_FORMAT_LABEL = "CII D16B"
CII_FORMAT_LABEL_VERSION_NOT_ESTABLISHED = "CII"

_CII_NAMESPACES = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
}


def _cii_d16b_wording(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    for source, replacement in _CII_D16B_WORDING:
        text = text.replace(source, replacement)
    return text


def _extract_cii_id_light(filepath: str) -> Optional[str]:
    """Extraction légère du numéro de facture d'un document CII
    (rsm:ExchangedDocument/ram:ID), après un échec de structure, pour
    identifier le document dans le rapport. Même contrat que
    _extract_id_light : ni parser métier, ni règle ; None silencieusement à la
    moindre erreur. Le numéro n'est retenu que s'il est unique et non vide :
    aucun choix entre plusieurs occurrences."""
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        root = etree.parse(filepath, parser).getroot()
        found = root.xpath("rsm:ExchangedDocument/ram:ID", namespaces=_CII_NAMESPACES)
        if len(found) == 1:
            value = str(found[0].xpath("string()")).strip(" \t\r\n")
            return value or None
    except Exception:
        pass
    return None


def _cii_specification_refusal_message(outcome: CiiSpecificationPolicyOutcome) -> str:
    """Message destiné à l'utilisateur lorsqu'une cible « à cible explicite
    obligatoire » n'est pas confirmée par le document. Ce n'est pas une erreur
    de structure : aucun schéma n'a été exécuté. Ni identifiant de profil ni
    nom d'élément XML (le code de refus et le profil demandé sont publiés dans
    les champs du rapport)."""
    values = outcome.declaration.identifiers
    if outcome.classification == CII_SPECIFICATION_ABSENT:
        detail = "le document n'indique pas la spécification qu'il applique"
    elif outcome.classification == CII_SPECIFICATION_MULTIPLE:
        detail = "le document indique plusieurs fois la spécification qu'il applique"
    elif values and not values[0].strip(" \t\r\n"):
        detail = "la spécification indiquée dans le document est vide"
    else:
        detail = "le document indique une autre spécification que celle de ce profil"
    read = ""
    shown = [value for value in values if value.strip(" \t\r\n")]
    if shown:
        label = "valeur lue" if len(shown) == 1 else "valeurs lues"
        read = f" ({label} : " + " ; ".join(f"« {value} »" for value in shown) + ")"
    return (
        f"Le profil de facturation demandé ne peut pas être appliqué à ce document : "
        f"{detail}{read}. Un profil demandé n'est jamais imposé à un document qui ne "
        f"l'indique pas exactement. Le document n'a donc pas été contrôlé : ni sa structure "
        f"ni ses règles métier n'ont été vérifiées."
    )


def _validate_selected_xsd(
    accepted: str, xsd_file: Path, document_type: DocumentType, profile_id: Optional[str] = None,
) -> XsdValidationResult:
    """Exécute le XSD sélectionné par R6.

    Factures : validate_xsd() historique, inchangé. Avoirs (R13) :
    validate_xsd() conserve pour toute racine CreditNote son refus historique
    UNSUPPORTED_DOCUMENT_TYPE (contrat du service legacy, protégé), même avec un
    schéma explicite ; le schéma sélectionné est donc exécuté ici avec les mêmes
    composants (cache de schémas, déduplication et mise en forme des erreurs du
    validateur XSD). Un schéma impossible à charger (fichier ou import absent)
    est une défaillance technique : l'exception est propagée à l'appelant, elle
    n'est jamais présentée comme une non-conformité du document.

    Factures CII D16B (R17) : même exécution que l'avoir — validate_xsd() refuse
    toute racine qui n'est pas une facture UBL avant de lire le schéma fourni ;
    libellés reformulés par la table fermée _CII_D16B_WORDING.
    """
    cii_d16b = profile_id in CII_D16B_SCHEMA_PROFILE_IDS
    if document_type is not DocumentType.CREDIT_NOTE and not cii_d16b:
        result = validate_xsd(accepted, xsd_path=str(xsd_file))
        if profile_id in OASIS_INVOICE_SCHEMA_PROFILE_IDS:
            # R15 : même validateur, libellés du schéma réellement exécuté.
            for error in result.errors:
                error.message = _oasis_invoice_wording(error.message)
                error.recommendation = _oasis_invoice_wording(error.recommendation)
                error.zone_metier = _oasis_invoice_wording(error.zone_metier)
        return result
    wording = _cii_d16b_wording if cii_d16b else _creditnote_wording
    result = XsdValidationResult()
    result.document_type = "Invoice" if cii_d16b else "CreditNote"
    result.xsd_used = xsd_file.name
    schema = _xsd_engine._load_schema(str(xsd_file))
    raw_errors = list(schema.iter_errors(accepted))
    if not raw_errors:
        result.is_valid = True
        return result
    try:
        lxml_root = etree.parse(
            accepted, etree.XMLParser(resolve_entities=False, no_network=True)
        ).getroot()
    except Exception:
        lxml_root = None
    result.errors = _xsd_engine._deduplicate_errors(raw_errors, lxml_root)
    for error in result.errors:
        error.message = wording(error.message)
        error.recommendation = wording(error.recommendation)
        error.zone_metier = wording(error.zone_metier)
    return result


_UBL_VERSION_REFUSAL_DETAILS = {
    UBL_VERSION_EMPTY: "elle est présente mais vide",
    UBL_VERSION_EDGE_WHITESPACE: "elle comporte des espaces avant ou après le numéro de version",
    UBL_VERSION_HIGHER_THAN_2_1: "elle est supérieure à la version 2.1 prise en charge",
    UBL_VERSION_MULTIPLE: "elle est indiquée plusieurs fois",
}


def _ubl_version_refusal_message(profile_id: str, outcome: UblVersionPolicyOutcome) -> str:
    """Message destiné à l'utilisateur pour un refus de politique de version.
    Ce n'est pas une erreur de structure XSD : aucun schéma n'a été exécuté."""
    detail = _UBL_VERSION_REFUSAL_DETAILS.get(
        outcome.classification, "ce n'est pas un numéro de version reconnu")
    values = outcome.declaration.raw_values
    declared = " ; ".join(f"« {value} »" for value in values)
    read = "valeur lue" if len(values) == 1 else "valeurs lues"
    # Message destiné à un lecteur non spécialiste : ni identifiant de profil
    # ni nom d'élément XML (le code de refus et le profil sont publiés dans les
    # champs du rapport). `profile_id` reste un paramètre de traçabilité.
    return (
        f"La version UBL indiquée dans le document n'est pas acceptée : {detail} "
        f"({read} : {declared}). Le document n'a donc pas été contrôlé : ni sa structure "
        f"ni ses règles métier n'ont été vérifiées."
    )


# ============================================================
# Moteur unique
# ============================================================

# R15 : profils dont la reconnaissance par marqueurs ne contredit pas le service
# historique AIFE BASE. Le marqueur du noyau EN 16931 (cbc:CustomizationID
# « urn:cen.eu:en16931:2017 ») est porté par les factures AIFE elles-mêmes : il
# déclare la norme de base, pas un autre profil métier. Liste fermée : tout
# autre profil positivement reconnu reste un conflit que le service historique
# ne surmonte jamais (contrat R9 inchangé).
#
# PEPPOL_BIS_UBL_INVOICE n'y figure pas (fin de la mesure conservatoire de
#   R15-b) : une facture que la détection reconnaît comme une facture Peppol BIS
#   relève d'un autre profil métier. Contrat R9
#   (R9_SAFE_MULTIPROFILE_ORCHESTRATION §3) : « a profile positively resolved by
#   detection must be the target itself » ; le service historique lui oppose un
#   refus contrôlé — ni schéma AIFE, ni règle AIFE, ni repli vers le profil
#   Peppol. La détection automatique (validate_document sans cible) n'est pas
#   modifiée : elle reconnaît le profil Peppol et le contrôle.
LEGACY_SERVICE_NEUTRAL_PROFILE_IDS: frozenset[str] = frozenset({"EN16931_CORE_UBL_INVOICE"})

# Désignation, dans le message de refus du service historique, du document que
# la détection a positivement reconnu comme relevant d'un autre profil. Table
# fermée ; tout autre profil reconnu est désigné sans le nommer. Le message ne
# porte ni identifiant de profil ni nom d'élément XML (le code de refus et les
# statuts sont publiés dans les champs du rapport).
_RECOGNISED_DOCUMENT_LABELS: dict[str, str] = {
    "PEPPOL_BIS_UBL_INVOICE": "une facture Peppol BIS Billing 3.0",
}


def _legacy_service_refusal_message(recognised_profile_id: str) -> str:
    """Message du refus contrôlé du service historique AIFE BASE lorsque la
    détection a positivement reconnu un autre profil (contrat R9) : ce que le
    document est, ce que le service n'a pas fait, et comment le faire contrôler."""
    recognised = _RECOGNISED_DOCUMENT_LABELS.get(
        recognised_profile_id, "un document d'un autre profil de facturation")
    return (
        f"Ce document est reconnu comme {recognised}. Le contrôle AIFE BASE qui a été demandé "
        f"ne s'applique pas à une facture d'un autre profil et n'est jamais imposé à un document "
        f"qui en indique un autre. Le document n'a donc pas été contrôlé : ni sa structure ni ses "
        f"règles métier n'ont été vérifiées. Pour le faire contrôler selon le profil qu'il indique, "
        f"soumettez-le à la validation avec identification automatique du profil."
    )


# R19 — avoir Peppol BIS Billing 3.0 dont l'identifiant de processus est l'un
# des trois autres identifiants officiels de la variable $profile (France
# réglementé, France non réglementé, processus 02 avec réponse). Le support
# local de l'avoir est limité au processus Billing 01 (contrat WP07 R19-D.4) :
# la détection laisse alors le profil non résolu (preuve partielle), et le
# message le dit tel quel — hors capacité locale, jamais « invalide au regard de
# Peppol ». Conditions cumulatives, sur les faits réels de la détection : avoir,
# profil non résolu pour preuve partielle, identifiant de spécification
# conforme à R004 (marqueur de l'avoir Peppol reconnu), identifiant de
# processus égal, après retrait des espaces XML de bord (normalize-space : les
# identifiants n'en contiennent aucun), à l'un des trois identifiants de la
# table fermée du registre. Aucun enum ni code de refus nouveau : le code reste
# la raison canonique de la détection.
def _peppol_creditnote_process_outside_local_support(detection: DetectionResult) -> Optional[str]:
    if (
        detection.document_type is not DocumentType.CREDIT_NOTE
        or detection.resolved_profile_id is not None
        or detection.reason is not DetectionReason.PROFILE_MARKERS_INSUFFICIENT
        or PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID not in detection.matched_markers
        or detection.profile_id_value is None
    ):
        return None
    process_id = detection.profile_id_value.strip(" \t\r\n")
    return process_id if process_id in PEPPOL_BIS_CREDITNOTE_PROCESS_IDS_OUTSIDE_LOCAL_SUPPORT else None


def _peppol_creditnote_process_message(process_id: str) -> str:
    """Message destiné à l'utilisateur : ce que le document indique, ce que le
    validateur prend en charge, et que rien n'a été contrôlé. Ni identifiant de
    profil ni nom d'élément XML (le code et les statuts sont publiés dans les
    champs du rapport)."""
    (supported,) = PEPPOL_BIS_CREDITNOTE_PROCESS_IDS
    return (
        f"Ce document se présente comme un avoir Peppol BIS Billing 3.0 qui indique le processus Peppol "
        f"« {process_id} ». Cette version du validateur ne prend en charge, pour un avoir Peppol, que le processus "
        f"de facturation « {supported} » : ce processus est hors de sa capacité, ce qui ne signifie pas que le "
        f"document est invalide au regard de Peppol. Le document n'a donc pas été contrôlé : ni sa structure ni "
        f"ses règles métier n'ont été vérifiées."
    )


def _detection_profiles(
    service_context: ValidationTargetContext | None,
    registry: Mapping[str, ProfileDefinition] | None,
):
    """Profils soumis à la détection (argument `profiles` de resolve_profile).

    Sans cible, ou pour toute cible autre que le service historique AIFE BASE :
    tous les profils, comme avant (None = registre réel).

    Service historique AIFE BASE — R15 : ce service valide toute facture UBL
    selon AIFE BASE. Les factures AIFE portent le marqueur du noyau EN 16931 ;
    depuis l'activation du profil EN16931_CORE_UBL_INVOICE, la détection
    complète les attribuerait à ce profil et le service historique les
    refuserait (« autre profil reconnu »). Pour ce service seulement, les
    profils de LEGACY_SERVICE_NEUTRAL_PROFILE_IDS ne sont donc pas soumis à la
    détection : sa trace et ses rapports restent ceux d'avant R15. Tout autre
    profil positivement reconnu — dont la facture Peppol BIS — reste détecté et
    refusé (contrat R9 ; voir le commentaire de la liste). Aucune
    DetectionResult secondaire n'est construite ; la détection automatique
    (sans cible) n'est pas modifiée.
    """
    profiles = None if registry is None else list(registry.values())
    if service_context is None or service_context.profile_id != LEGACY_AIFE_BASE_INVOICE_SERVICE.profile_id:
        return profiles
    candidates = list(list_profiles()) if profiles is None else profiles
    kept = [
        p for p in candidates
        if not (isinstance(p, ProfileDefinition) and p.profile_id in LEGACY_SERVICE_NEUTRAL_PROFILE_IDS)
    ]
    return profiles if len(kept) == len(candidates) else kept


def _structural_compatibility_candidate(
    service_context: ValidationTargetContext | None,
    profile: ProfileDefinition | None,
    detection: DetectionResult,
    observation,
    profiles_by_id: Mapping[str, ProfileDefinition],
) -> tuple[ProfileDefinition, CiiSpecificationPolicyOutcome] | None:
    """Avenant A4, exception R9-A4 (clause C11) : profil candidat à
    l'observation de compatibilité structurelle, ou None — et alors aucun
    schéma n'est exécuté sans profil résolu (mode prudent R9 inchangé).

    Conditions cumulatives (la condition (6), ressource déclarée à
    l'inventaire, activée, présente et conforme à son empreinte, est établie
    ensuite par le résolveur R6, règles du § 4 de R9 inchangées) :
      (1) aucun contexte de service et aucune cible ;
      (2) la détection n'a résolu aucun profil ;
      (3) conteneur XML, racine et namespace CII (syntaxe CII observée) ;
      (4) identifiant de spécification exactement celui du profil, une fois ;
      (5) profil présent au registre, ni PLANNED ni UNSUPPORTED, plafond
          autorisant le schéma ;
      (7) liste fermée d'un seul profil, donc d'un seul schéma, exécuté par le
          chemin fermé du schéma D16B ; aucun autre candidat, aucun import
          dynamique.
    """
    if service_context is not None:                                          # (1)
        return None
    if profile is not None or detection.resolved_profile_id is not None:     # (2)
        return None
    declaration = getattr(observation, "cii_specification_declaration", None)
    if (                                                                     # (3)
        detection.container_format is not ContainerFormat.XML
        or detection.syntax is not SyntaxType.CII
        or not isinstance(declaration, CiiSpecificationDeclaration)
    ):
        return None
    if len(STRUCTURAL_COMPATIBILITY_PROFILE_IDS) != 1:                       # (7)
        return None
    (candidate_id,) = STRUCTURAL_COMPATIBILITY_PROFILE_IDS
    if (                                                                     # (7)
        candidate_id not in CII_D16B_SCHEMA_PROFILE_IDS
        or candidate_id not in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
        or candidate_id in INTERNAL_TARGET_CONTEXT_PROFILE_IDS
    ):
        return None
    expected_specification = CII_SPECIFICATION_IDS.get(candidate_id)
    if not isinstance(expected_specification, str) or not expected_specification:
        return None
    policy = evaluate_cii_specification_policy(declaration, expected_specification)
    if not policy.target_confirmed:                                          # (4)
        return None
    candidate = profiles_by_id.get(candidate_id)
    if (                                                                     # (5)
        not isinstance(candidate, ProfileDefinition)
        or candidate.profile_id != candidate_id
        or candidate.profile_status in (ProfileStatus.PLANNED, ProfileStatus.UNSUPPORTED)
        or candidate.max_validation_level in _LEVELS_WITHOUT_XSD
        or candidate.container_format is not detection.container_format
        or candidate.syntax is not detection.syntax
        or candidate.document_type is not detection.document_type
    ):
        return None
    return candidate, policy


def validate_document(
    filepath: str,
    *,
    output_dir: str = "reports/json",
    service_context: ValidationTargetContext | None = None,
    registry: Mapping[str, ProfileDefinition] | None = None,
    inventory: ResourceInventory | None = None,
    ruleset_registry: Mapping[str, RulesetDefinition] | None = None,
    project_root: Path | None = None,
    settings: Settings | None = None,
    correction_link: Mapping | None = None,
) -> DocumentValidation:
    """Pipeline canonique multiprofil (une seule chaîne, un seul rapport).

    `registry`, `inventory`, `ruleset_registry` et `project_root` ne servent
    qu'à l'injection de fixtures synthétiques par les tests ; par défaut les
    registries R4 réels et la racine fixe du projet sont utilisés.
    """
    if service_context is not None and not isinstance(service_context, ValidationTargetContext):
        raise ValueError("SERVICE_CONTEXT_INVALID")
    if settings is not None and not isinstance(settings, Settings):
        raise ValueError("SETTINGS_INVALID")
    if correction_link is not None and set(correction_link) != set(CORRECTION_LINK_KEYS):
        raise ValueError("CORRECTION_LINK_INVALID")
    trace = ExecutionTrace(service_context=service_context, settings=settings,
                           correction_link=dict(correction_link) if correction_link is not None else None)
    root = _PROJECT_ROOT if project_root is None else Path(project_root)

    # ---- 1. Input Handler --------------------------------------------------
    trace.step(STEP_CHECK_FILE)
    try:
        accepted = check_file(filepath)
        trace.source_path = str(accepted)
    except InputError as e:
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.INPUT_REJECTED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.NOT_STARTED,
            stop_reason=e.code,
            invoice_id=None, format_detected=None, input_error=e,
        )

    # ---- 2. Détection minimale sûre (R5) + libellé legacy ------------------
    trace.step(STEP_DETECTION)
    is_pdf = Path(accepted).suffix.lower() == ".pdf"
    try:
        # Branche PDF historique (fitz) inchangée pour le libellé legacy ; la
        # détection typée d'un PDF ne prouve ni CII embarqué ni PDF/A-3.
        legacy_format = detect_format(accepted) if is_pdf else None
        # detect_document(path) == resolve_profile(inspect_document(path)) ;
        # la forme développée permet seulement l'injection de fixtures.
        observation = inspect_document(Path(accepted))
        detection = resolve_profile(
            observation,
            profiles=_detection_profiles(service_context, registry),
            inventory=inventory, project_root=project_root,
        )
        if not is_pdf:
            legacy_format = _legacy_format_label(detection)
    except FormatDetectionError as e:
        err = InputError(code="IRR_TYPE", message=str(e.message))
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.INPUT_REJECTED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.NOT_STARTED,
            stop_reason=err.code, invoice_id=None, format_detected=None, input_error=err,
        )
    except InputError as e:
        # Contrat legacy de la façade de détection (message historique conservé).
        err = InputError(
            code="IRR_TYPE",
            message=f"Impossible de lire le XML pour détecter le format : {e.message}",
        )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.INPUT_REJECTED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.NOT_STARTED,
            stop_reason=err.code, invoice_id=None, format_detected=None, input_error=err,
        )
    trace.detection = detection
    trace.legacy_format = legacy_format
    trace.ubl_version_declaration = observation.ubl_version_declaration
    trace.cii_specification_declaration = observation.cii_specification_declaration
    trace.detected_profile_id = detection.resolved_profile_id
    trace.requested_target = service_context.profile_id if service_context is not None else None

    profiles_by_id: Mapping[str, ProfileDefinition] = (
        {p.profile_id: p for p in list_profiles()} if registry is None else registry
    )

    # ---- 3. Profil applicable : détection réelle ou cible de service explicite
    # La DetectionResult réelle est la seule entrée de résolution transmise aux
    # resolvers ; la cible explicite leur est passée séparément
    # (resolution_context). Aucune DetectionResult secondaire n'est construite.
    trace.resolution_input = detection
    target_context: ValidationTargetContext | None = None
    profile: ProfileDefinition | None = None
    if service_context is None:
        if detection.resolved_profile_id is not None:
            candidate = profiles_by_id.get(detection.resolved_profile_id)
            if isinstance(candidate, ProfileDefinition):
                profile = candidate
                trace.profile_source = PROFILE_SOURCE_DETECTION
                trace.target_provenance = TARGET_PROVENANCE_DETECTION
                if (
                    candidate.profile_id in INTERNAL_TARGET_CONTEXT_PROFILE_IDS
                    and candidate.required_marker_ids
                ):
                    # R13 / E1 (P3), G-03 : contexte de cible interne confirmé,
                    # créé uniquement après détection positive par marqueurs et
                    # en l'absence de cible utilisateur. Même interface que la
                    # cible explicite ; le résolveur R6 reste l'autorité.
                    target_context = ValidationTargetContext(profile_id=candidate.profile_id)
                    trace.internal_target_context = INTERNAL_CONTEXT_LABEL
    else:
        service_profile = profiles_by_id.get(service_context.profile_id)
        if not isinstance(service_profile, ProfileDefinition):
            raise ValueError("SERVICE_CONTEXT_PROFILE_UNKNOWN")

        # R13 / INC-1 : une cible qui déclare des marqueurs requis n'est pas le
        # service historique. Elle ne passe pas par les gates legacy : le
        # résolveur R6 la confronte à la détection réelle et refuse avec une
        # raison typée (type documentaire, profil non reconnu, autre profil).
        marker_qualified_target = bool(service_profile.required_marker_ids)

        # R17 : cible d'un profil « à cible explicite obligatoire » (liste
        # fermée : CII_D16B_INVOICE). Ce n'est pas non plus le service
        # historique : elle ne passe pas par les gates legacy. Le résolveur R6
        # la confronte à la détection réelle (syntaxe, type, conteneur) et la
        # politique de spécification (étape 4) la confronte au document ; elle
        # ne force jamais le profil.
        explicit_only_target = service_profile.profile_id in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
        if (
            explicit_only_target
            and detection.syntax is SyntaxType.CII
            and service_profile.profile_id in CII_D16B_SCHEMA_PROFILE_IDS
        ):
            # Décision D-3 : jamais « CII D22B » à côté de cette cible. Tant que
            # le profil n'est pas sélectionné, aucune version n'est affirmée.
            legacy_format = CII_FORMAT_LABEL_VERSION_NOT_ESTABLISHED
            trace.legacy_format = legacy_format

        # Gate legacy 1 : le service historique ne traite que le format UBL.
        if not marker_qualified_target and not explicit_only_target and legacy_format != FORMAT_UBL:
            trace.step(STEP_LEGACY_FORMAT_GATE)
            err = InputError(
                code="IRR_TYPE",
                message=(
                    f"Format '{legacy_format}' détecté. "
                    "Seul UBL 2.1 est supporté en Phase 1. "
                    "CII D22B et Factur-X seront ajoutés en Phase 2."
                ),
            )
            return _finish(
                trace, output_dir=output_dir,
                processing_status=ProcessingStatus.UNKNOWN_PROFILE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=_detection_level(detection),
                stop_reason=err.code, invoice_id=None,
                format_detected=legacy_format, input_error=err,
            )

        if (
            not marker_qualified_target
            and not explicit_only_target
            and detection.document_type is not service_profile.document_type
            and (
                detection.resolved_profile_id is None
                or profiles_by_id[detection.resolved_profile_id].document_type
                is not service_profile.document_type
            )
        ):
            # Gate legacy 2 : type documentaire hors service (UBL CreditNote,
            # aucun profil résolu, ou — depuis R13 — avoir positivement reconnu
            # par ses marqueurs : la réponse du service historique « facture »
            # à un avoir reste inchangée) — comportement historique via validate_xsd
            # sans xsd_path : retour UNSUPPORTED_DOCUMENT_TYPE, aucun schéma
            # exécuté (garde technique si un XSD avait été exécuté).
            trace.step(STEP_LEGACY_DOCUMENT_TYPE_GATE)
            xsd_result = validate_xsd(accepted)
            if xsd_result.xsd_used is not None or not xsd_result.has_errors():
                raise ValueError("LEGACY_DOCUMENT_TYPE_GATE_EXECUTED_XSD")
            trace.xsd_result = xsd_result
            return _finish(
                trace, output_dir=output_dir,
                processing_status=ProcessingStatus.UNKNOWN_PROFILE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=_detection_level(detection),
                stop_reason="UNSUPPORTED_DOCUMENT_TYPE",
                invoice_id=_extract_id_light(accepted), format_detected=legacy_format,
                input_error=None, xsd_result=xsd_result,
                document_type=xsd_result.document_type, xsd_used=None,
            )
        # Cible explicite : le profil applicable reste la cible demandée, que
        # les faits réels soient compatibles ou en conflit (autre profil
        # positivement résolu, version observée connue et différente). La
        # détection reste inchangée et est transmise telle quelle ; la cible
        # est passée séparément à R6, autorité du refus. Aucun fallback AUTO.
        trace.profile_source = (
            PROFILE_SOURCE_EXPLICIT_TARGET if marker_qualified_target or explicit_only_target
            else PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
        )
        if marker_qualified_target and detection.resolved_profile_id == service_profile.profile_id:
            trace.target_provenance = TARGET_PROVENANCE_EXPLICIT_CONFIRMED
        profile = service_profile
        target_context = service_context
    trace.profile = profile

    # ---- 3 bis. Plafond déclaré NOT_STARTED / DETECTION_ONLY : aucune
    # résolution de schéma, aucun XSD, parser ni règle ; niveau réellement
    # atteint = détection.
    if profile is not None and profile.max_validation_level in _LEVELS_WITHOUT_XSD:
        err = _refusal_error(
            STOP_MAX_VALIDATION_LEVEL_REACHED,
            f"Le profil '{profile.profile_id}' est déclaré au niveau maximal "
            f"{profile.max_validation_level.value} : aucune validation XSD ni règle "
            f"métier n'a été exécutée (conformité non évaluée).",
        )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.COMPLETED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=_detection_level(detection),
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err,
        )

    # ---- 4. Schema Resolver (R6) — frontières techniques contrôlées --------
    try:
        if inventory is None:
            trace.step(STEP_INVENTORY)
            resource_inventory = load_resource_inventory()
        else:
            resource_inventory = inventory
    except Exception as exc:
        err = _technical_failure(trace, STEP_INVENTORY, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=_detection_level(detection),
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err,
        )
    trace.step(STEP_SCHEMA_RESOLUTION)

    # Avenant A4 du 20/11/2026 — exception R9-A4 : observation de compatibilité
    # structurelle CII D16B, sans cible et sans profil résolu, uniquement si les
    # sept conditions cumulatives sont réunies (_structural_compatibility_
    # candidate ; condition (6), la ressource, est établie par R6 ci-dessous).
    # Hors de ces conditions : mode prudent R9 inchangé, aucun schéma exécuté.
    # Le schéma est exécuté ici une fois :
    #   - COMPATIBLE : le profil de validation est choisi (provenance propre),
    #     le même résultat est réutilisé à l'étape 5 (aucune seconde exécution) ;
    #   - NON_COMPATIBLE : aucun profil choisi ; ni xsd_used, ni erreurs de
    #     structure, ni sources_validation ; parcours « profil non reconnu » avec
    #     un message qui le dit ;
    #   - NON_ETABLIE (ressource refusée par R6, schéma illisible, exception) :
    #     aucun profil choisi ; défaillance technique publiée comme telle.
    preselected_resolution: SchemaResolution | None = None
    preselected_xsd: XsdValidationResult | None = None
    compatibility_candidate = _structural_compatibility_candidate(
        service_context, profile, detection, observation, profiles_by_id
    )
    if compatibility_candidate is not None:
        candidate, compatibility_policy = compatibility_candidate
        trace.step(STEP_STRUCTURAL_COMPATIBILITY)
        internal_context = ValidationTargetContext(profile_id=candidate.profile_id)
        probe_resolution: SchemaResolution | None = None
        probe_result: XsdValidationResult | None = None
        probe_failure: BaseException | None = None
        try:
            probe_resolution = resolve_schema(
                detection, profiles_by_id, resource_inventory,
                project_root=project_root, resolution_context=internal_context,
            )
            if probe_resolution.supported and probe_resolution.xsd_path is not None:
                probe_result = _validate_selected_xsd(
                    accepted, root / probe_resolution.xsd_path, candidate.document_type, candidate.profile_id
                )
        except Exception as exc:
            probe_failure = exc
        if probe_failure is not None or probe_result is None:
            # NON_ETABLIE : la compatibilité n'est pas un fait établi du document.
            if probe_failure is not None:
                cause: BaseException = probe_failure
                reason = type(probe_failure).__name__
                detail = reason
            else:
                reason = (
                    probe_resolution.reason.value
                    if probe_resolution is not None and probe_resolution.reason is not None
                    else "SCHEMA_NOT_SELECTED"
                )
                cause = StructuralCompatibilityNotEstablished(reason)
                detail = f"ressource de validation indisponible (raison : {reason})"
            trace.structural_compatibility = StructuralCompatibility(
                profile_id=candidate.profile_id,
                outcome=STRUCTURAL_COMPATIBILITY_NOT_ESTABLISHED,
                schema_executed=None,
                reason=reason,
            )
            trace.technical_failure = TechnicalFailure(
                step=STEP_STRUCTURAL_COMPATIBILITY, exception_type=type(cause).__name__, cause=cause,
            )
            err = InputError(
                code=STOP_TECHNICAL_FAILURE,
                message=(
                    f"Défaillance technique lors de l'étape '{STEP_STRUCTURAL_COMPATIBILITY}' : {detail}. "
                    "La compatibilité de la structure de ce document avec le format CII D16B n'a pas pu "
                    "être établie : aucun profil de facturation n'a été choisi et le document n'a pas été "
                    "contrôlé. La validation n'a pas pu être conclue."
                ),
            )
            return _finish(
                trace, output_dir=output_dir,
                processing_status=ProcessingStatus.TECHNICAL_FAILURE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=_detection_level(detection),
                stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
                input_error=err,
            )
        if probe_result.has_errors():
            # NON_COMPATIBLE : rien n'est publié comme exécuté, aucun repli.
            trace.structural_compatibility = StructuralCompatibility(
                profile_id=candidate.profile_id,
                outcome=STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE,
                schema_executed=probe_result.xsd_used,
            )
        else:
            # COMPATIBLE : profil de validation choisi ; ni détection, ni cible.
            trace.structural_compatibility = StructuralCompatibility(
                profile_id=candidate.profile_id,
                outcome=STRUCTURAL_COMPATIBILITY_COMPATIBLE,
                schema_executed=probe_result.xsd_used,
            )
            profile = candidate
            target_context = internal_context
            trace.profile = profile
            trace.profile_source = PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY
            trace.internal_target_context = STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL
            trace.cii_specification_policy = compatibility_policy
            preselected_resolution, preselected_xsd = probe_resolution, probe_result

    # R13 / INC-3, E2 : politique de déclaration de version (HD-P02-04 b),
    # appliquée avant la résolution du schéma pour un profil positivement
    # reconnu qui y est soumis. Décision typée, détection jamais modifiée.
    version_policy: UblVersionPolicyOutcome | None = None
    if (
        profile is not None
        and profile.profile_id in UBL_VERSION_POLICY_PROFILE_IDS
        and detection.resolved_profile_id == profile.profile_id
        and observation.ubl_version_declaration is not None
    ):
        version_policy = evaluate_ubl_version_policy(observation.ubl_version_declaration)
        trace.ubl_version_policy = version_policy
        if not version_policy.schema_selection_allowed:
            # Refus contrôlé de la sélection : aucun schéma choisi, aucun XSD
            # exécuté, aucune validation aval ; motif distinct d'un échec XSD.
            refusal_reason = version_policy.schema_refusal_reason or ResolutionReason.SYNTAX_VERSION_UNKNOWN
            trace.schema_resolution = SchemaResolution(
                schema_ref=profile.schema_ref or None,
                xsd_path=None,
                syntax_version=detection.syntax_version,
                supported=False,
                reason=refusal_reason,
            )
            err = _refusal_error(
                refusal_reason.value,
                _ubl_version_refusal_message(profile.profile_id, version_policy),
            )
            return _finish(
                trace, output_dir=output_dir,
                processing_status=ProcessingStatus.UNSUPPORTED_PROFILE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=_detection_level(detection),
                stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
                input_error=err,
            )

    # R17 : politique « cible explicite obligatoire » (contrat du profil,
    # points 2 à 4), appliquée avant la résolution du schéma à un document CII
    # visé par une telle cible. La cible n'est confirmée que si le document
    # déclare exactement une fois, et exactement, la spécification attendue.
    # Sinon : refus contrôlé (précédent R13 / INC-1 : profil demandé non
    # confirmé par le document) — aucun schéma choisi, aucun XSD exécuté,
    # jamais le profil. Un document d'une autre syntaxe n'a pas de déclaration
    # CII : il est refusé par le résolveur R6 (syntaxe différente).
    if (
        profile is not None
        and trace.profile_source == PROFILE_SOURCE_EXPLICIT_TARGET
        and profile.profile_id in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
        and observation.cii_specification_declaration is not None
    ):
        specification_policy = evaluate_cii_specification_policy(
            observation.cii_specification_declaration, CII_SPECIFICATION_IDS[profile.profile_id]
        )
        trace.cii_specification_policy = specification_policy
        if not specification_policy.target_confirmed:
            trace.schema_resolution = SchemaResolution(
                schema_ref=profile.schema_ref or None,
                xsd_path=None,
                syntax_version=detection.syntax_version,
                supported=False,
                reason=ResolutionReason.UNKNOWN_PROFILE,
            )
            err = _refusal_error(
                ResolutionReason.UNKNOWN_PROFILE.value,
                _cii_specification_refusal_message(specification_policy),
            )
            return _finish(
                trace, output_dir=output_dir,
                processing_status=ProcessingStatus.UNSUPPORTED_PROFILE,
                compliance_status=ComplianceStatus.NOT_EVALUATED,
                validation_level=_detection_level(detection),
                stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
                input_error=err,
            )

    try:
        schema_resolution = (
            preselected_resolution if preselected_resolution is not None
            else resolve_schema(
                detection, profiles_by_id, resource_inventory,
                project_root=project_root, resolution_context=target_context,
            )
        )
    except Exception as exc:
        err = _technical_failure(trace, STEP_SCHEMA_RESOLUTION, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=_detection_level(detection),
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err,
        )
    trace.schema_resolution = schema_resolution

    if not schema_resolution.supported or schema_resolution.xsd_path is None:
        reason = (schema_resolution.reason.value if schema_resolution.reason is not None
                  else "UNKNOWN_PROFILE")
        if trace.profile is None:
            detection_reason = detection.reason.value if detection.reason is not None else reason
            if (
                trace.structural_compatibility is not None
                and trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE
            ):
                # Avenant A4 : spécification exacte, structure non compatible
                # avec le format CII D16B ; aucun profil choisi, version non
                # établie ; le contrôle explicite donne le détail des écarts.
                message = (
                    "Ce document indique la spécification EN 16931, mais sa structure n'est pas "
                    "celle du format CII D16B : aucun profil de facturation ne lui a été appliqué "
                    "et le document n'a donc pas été contrôlé. "
                    f"{CII_VERSION_NOT_ESTABLISHED_SENTENCE} "
                    "Pour obtenir le détail des écarts de structure, demandez explicitement son "
                    "contrôle comme facture CII D16B."
                )
            elif (outside_process := _peppol_creditnote_process_outside_local_support(detection)) is not None:
                # R19 : avoir Peppol d'un processus officiel hors capacité locale.
                message = _peppol_creditnote_process_message(outside_process)
            else:
                message = (
                    "Le profil de facturation de ce document n'a pas pu être reconnu. "
                    "Le document n'a donc pas été contrôlé : ni sa structure ni ses règles "
                    "métier n'ont été vérifiées."
                )
            err = _refusal_error(detection_reason, message)
            processing = ProcessingStatus.UNKNOWN_PROFILE
        elif (
            trace.profile_source == PROFILE_SOURCE_EXPLICIT_TARGET
            and detection.resolved_profile_id != trace.profile.profile_id
            # R17 : une cible « à cible explicite obligatoire » que le document
            # a confirmée n'est jamais reconnue par la détection ; son refus
            # vient alors de la ressource (schéma absent, empreinte), pas du
            # document : message du cas suivant.
            and not (
                trace.cii_specification_policy is not None
                and trace.cii_specification_policy.target_confirmed
            )
        ):
            # R13 / INC-1 : la cible demandée n'est pas confirmée par le
            # document ; elle ne force jamais le profil.
            if detection.resolved_profile_id is not None:
                observed = "le document relève d'un autre profil de facturation"
            else:
                observed = (
                    "le document n'indique pas ce profil (type de document différent, ou "
                    "identification du profil absente, différente ou indiquée plusieurs fois)"
                )
            err = _refusal_error(
                reason,
                f"Le profil de facturation demandé ne peut pas être appliqué à ce document : "
                f"{observed}. Un profil demandé n'est jamais imposé à un document qui ne "
                f"l'indique pas. Le document n'a donc pas été contrôlé.",
            )
            processing = ProcessingStatus.UNSUPPORTED_PROFILE
        elif (
            trace.profile_source == PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
            and trace.profile.profile_id == LEGACY_AIFE_BASE_INVOICE_SERVICE.profile_id
            and detection.resolved_profile_id is not None
            and detection.resolved_profile_id != trace.profile.profile_id
        ):
            # Contrat R9 : le service historique face à un document que la
            # détection a positivement reconnu comme relevant d'un autre profil.
            # Refus contrôlé produit par le résolveur R6 (raison inchangée) ; la
            # cible reste la cible demandée, rien n'est exécuté, aucun repli.
            # R21 : ce message nomme le contrôle AIFE BASE ; il ne s'applique
            # qu'à ce service. Une cible reportée sans marqueurs (OASIS, UBL
            # générique, AIFE FULL, AIFE BASE avoir) reçoit le refus général
            # ci-dessous, qui nomme le profil réellement demandé.
            err = _refusal_error(reason, _legacy_service_refusal_message(detection.resolved_profile_id))
            processing = ProcessingStatus.UNSUPPORTED_PROFILE
        else:
            err = _refusal_error(
                reason,
                f"Le profil '{trace.profile.profile_id}' ne dispose d'aucun schéma XSD "
                f"exécutable pour ce document (raison : {reason}). Aucune validation "
                f"XSD ni règle métier n'a été exécutée.",
            )
            processing = ProcessingStatus.UNSUPPORTED_PROFILE
        return _finish(
            trace, output_dir=output_dir,
            processing_status=processing,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=_detection_level(detection),
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err,
        )
    if profile is None:
        raise ValueError("SCHEMA_RESOLVED_WITHOUT_PROFILE")
    trace.selected_profile_id = profile.profile_id
    if profile.profile_id in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS:
        # R17 : un tel profil n'est sélectionné que sur cible explicite ET
        # spécification confirmée par le document ; garde technique sinon.
        # Avenant A4 : ou choisi par compatibilité structurelle — spécification
        # confirmée ET observation COMPATIBLE de ce même profil (liste fermée).
        compatible = (
            trace.profile_source == PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY
            and profile.profile_id in STRUCTURAL_COMPATIBILITY_PROFILE_IDS
            and trace.structural_compatibility is not None
            and trace.structural_compatibility.profile_id == profile.profile_id
            and trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_COMPATIBLE
            and preselected_xsd is not None
        )
        if (
            (trace.profile_source != PROFILE_SOURCE_EXPLICIT_TARGET and not compatible)
            or trace.cii_specification_policy is None
            or not trace.cii_specification_policy.target_confirmed
        ):
            raise ValueError("EXPLICIT_TARGET_PROFILE_SELECTED_WITHOUT_CONFIRMATION")
        trace.target_provenance = (
            TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY if compatible else TARGET_PROVENANCE_EXPLICIT_REQUIRED
        )
        if profile.profile_id in CII_D16B_SCHEMA_PROFILE_IDS:
            # Décision D-3 : le profil est sélectionné, le schéma D16B va être
            # exécuté — libellé de la version demandée et retenue.
            legacy_format = CII_D16B_FORMAT_LABEL
            trace.legacy_format = legacy_format

    # ---- 5. Validation XSD réelle, chemin explicite ancré sur la racine ----
    trace.step(STEP_XSD)
    xsd_file = root / schema_resolution.xsd_path
    try:
        # Avenant A4 (exception R9-A4) : le schéma exécuté pour l'observation
        # de compatibilité n'est pas exécuté une seconde fois ; son résultat
        # est réutilisé comme étape de structure du contrôle.
        xsd_result = (
            preselected_xsd if preselected_xsd is not None
            else _validate_selected_xsd(accepted, xsd_file, profile.document_type, profile.profile_id)
        )
    except Exception as exc:
        err = _technical_failure(trace, STEP_XSD, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=_detection_level(detection),
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err,
        )
    trace.xsd_result = xsd_result
    if xsd_result.xsd_used is not None and xsd_result.xsd_used != xsd_file.name:
        raise ValueError("XSD_USED_MISMATCH")
    trace.xsd_used = xsd_result.xsd_used
    document_type = xsd_result.document_type

    if xsd_result.has_errors():
        # Arrêt immédiat : ni parser métier, ni règle. Extraction légère de l'ID.
        trace.xsd_status = XsdStatus.FAILED if xsd_result.xsd_used is not None else XsdStatus.NOT_RUN
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.COMPLETED,
            compliance_status=(
                ComplianceStatus.NON_COMPLIANT if trace.xsd_status is XsdStatus.FAILED
                else ComplianceStatus.NOT_EVALUATED
            ),
            validation_level=(
                ValidationLevel.XSD_ONLY if trace.xsd_status is XsdStatus.FAILED
                else _detection_level(detection)
            ),
            stop_reason="IRR_SYNTAX" if trace.xsd_status is XsdStatus.FAILED else "UNSUPPORTED_DOCUMENT_TYPE",
            invoice_id=(
                _extract_cii_id_light(accepted) if profile.profile_id in CII_D16B_SCHEMA_PROFILE_IDS
                else _extract_id_light(accepted)
            ),
            format_detected=legacy_format,
            input_error=None, xsd_result=xsd_result,
            document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    trace.xsd_status = XsdStatus.PASSED

    # ---- 6. Plafond déclaré XSD_ONLY : arrêt après le résultat XSD réel,
    # aucun parser/ruleset/règle ; la réussite XSD ne vaut pas conformité.
    if profile.max_validation_level in _LEVELS_WITHOUT_PARSER:
        err = _refusal_error(
            STOP_MAX_VALIDATION_LEVEL_REACHED,
            f"Validation XSD réussie. Le profil '{profile.profile_id}' est déclaré au "
            f"niveau maximal {profile.max_validation_level.value} : aucune règle métier "
            f"n'a été évaluée (conformité non évaluée).",
        )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.COMPLETED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.XSD_ONLY,
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )

    # ---- 7. Parser Resolver (R7) puis binding réel -------------------------
    # R7 reçoit les capacités du profil/schéma résolu par R6 (syntaxe et type
    # du profil, version du schéma sélectionné) : sur le chemin de détection
    # elles sont égales aux faits R5 (R6 l'a vérifié) ; sur cible explicite,
    # la version est celle du schéma/cible, jamais une version « détectée ».
    trace.step(STEP_PARSER_RESOLUTION)
    try:
        parser_resolution = resolve_parser(
            syntax=profile.syntax,
            syntax_version=schema_resolution.syntax_version,
            document_type=profile.document_type,
            profile_id=profile.profile_id,
        )
    except Exception as exc:
        err = _technical_failure(trace, STEP_PARSER_RESOLUTION, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.XSD_ONLY,
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    trace.parser_resolution = parser_resolution
    binding = PARSER_BINDINGS.get(parser_resolution.parser_id) if parser_resolution.parser_id else None
    if not parser_resolution.supported or binding is None or not callable(binding):
        reason = parser_resolution.reason.value if parser_resolution.reason is not None else "PARSER_NOT_AVAILABLE"
        err = _refusal_error(
            reason,
            f"Validation XSD réussie, mais aucun parser métier n'est disponible pour ce "
            f"document (raison : {reason}). Aucune règle métier n'a été évaluée.",
        )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.UNSUPPORTED_PROFILE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.XSD_ONLY,
            stop_reason=err.code, invoice_id=None, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )

    trace.step(STEP_PARSE)
    try:
        model = binding(accepted)
    except Exception as e:
        if trace.profile_source == PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT:
            # Service legacy uniquement : message historique exact exigé par
            # l'oracle V3 (limite connue : str(e) publié) ; cause dans la trace.
            trace.technical_failure = TechnicalFailure(
                step=STEP_PARSE, exception_type=type(e).__name__, cause=e
            )
            err = InputError(
                code="IRR_TYPE",
                message=f"Erreur de parsing UBL : {str(e)}"
            )
        else:
            # Mode prudent : erreur publique contrôlée, str(e) jamais publié.
            err = _technical_failure(trace, STEP_PARSE, e)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.XSD_ONLY,
            stop_reason=STOP_TECHNICAL_FAILURE, invoice_id=None, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    trace.parser_used = parser_resolution.parser_id
    trace.model_type = type(model).__name__ if model is not None else None
    invoice_id = _document_identifier(model)

    # ---- 7 bis. Plafond déclaré PARSED : arrêt après parsing réussi, aucune
    # résolution de ruleset ni dispatch ; conformité non évaluée.
    if profile.max_validation_level in _LEVELS_WITHOUT_RULES:
        version_note = ""
        if version_policy is not None and version_policy.classification == UBL_VERSION_DECLARED_2_0:
            # HD-P02-04 (b) : incompatibilité signalée, valeur conservée ; la
            # structure a été validée, les règles ne s'exécuteront pas.
            version_note = (
                " Le document déclare la version UBL 2.0 (cbc:UBLVersionID) : sa structure "
                "a été contrôlée avec le schéma UBL 2.1, mais les règles métier de ce profil "
                "ne sont pas exécutées pour un document déclaré en version 2.0."
            )
        err = _refusal_error(
            STOP_MAX_VALIDATION_LEVEL_REACHED,
            f"Validation XSD et lecture du document réussies. Le profil "
            f"'{profile.profile_id}' est déclaré au niveau maximal "
            f"{profile.max_validation_level.value} : aucune règle métier n'a été "
            f"évaluée (conformité non évaluée).{version_note}",
        )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.COMPLETED,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.PARSED,
            stop_reason=err.code, invoice_id=invoice_id, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )

    # ---- 8. Ruleset Resolver (R8) — frontière technique contrôlée ----------
    trace.step(STEP_RULESET_RESOLUTION)
    try:
        rulesets_by_id: Mapping[str, RulesetDefinition] = (
            {r.ruleset_id: r for r in list_rulesets()} if ruleset_registry is None else ruleset_registry
        )
        if version_policy is not None and not version_policy.ruleset_execution_allowed:
            # R13 / INC-3 (HD-P02-04 b) : droit d'exécution refusé par la
            # déclaration de version (littéral 2.0), décision distincte de la
            # sélection du schéma et du résultat XSD, tous deux inchangés.
            ruleset_resolution = RulesetResolution(
                declared_rulesets=tuple(dict.fromkeys(profile.declared_rulesets)),
                executable_rulesets=(),
                supported=False,
                reason=ResolutionReason.RULESET_INCOMPATIBLE,
            )
        else:
            ruleset_resolution = resolve_rulesets(
                profile=profile,
                detection=detection,
                parser_resolution=parser_resolution,
                ruleset_registry=rulesets_by_id,
                model_type=trace.model_type,
                available_code_lists=available_code_list_ids(),
                resolution_context=target_context,
            )
    except Exception as exc:
        err = _technical_failure(trace, STEP_RULESET_RESOLUTION, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.PARSED,
            stop_reason=err.code, invoice_id=invoice_id, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    trace.ruleset_resolution = ruleset_resolution
    if not ruleset_resolution.supported:
        reason = (ruleset_resolution.reason.value if ruleset_resolution.reason is not None
                  else "RULESET_NOT_IMPLEMENTED")
        if version_policy is not None and not version_policy.ruleset_execution_allowed:
            # R14 / HD-P02-04 (b) : le refus vient de la version déclarée, pas
            # d'un défaut du document ni d'un ruleset manquant ; le message le
            # dit et indique la correction.
            err = _refusal_error(
                reason,
                "La structure du document est correcte, mais ses règles métier n'ont pas "
                "été contrôlées : le document indique la version UBL 2.0, alors que ces "
                "contrôles portent sur la version 2.1. Sa conformité n'a donc pas été évaluée.",
            )
        else:
            err = _refusal_error(
                reason,
                f"Validation XSD et lecture du document réussies, mais aucun ruleset métier "
                f"n'est exécutable pour le profil '{profile.profile_id}' (raison : {reason}). "
                f"Aucune règle métier n'a été évaluée.",
            )
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.UNSUPPORTED_PROFILE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.PARSED,
            stop_reason=err.code, invoice_id=invoice_id, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )

    # ---- 9. Dispatcher (R9) ------------------------------------------------
    # Contrat public R9 à deux paramètres : registry R4 et bindings fermés du
    # dispatcher (un ruleset_registry synthétique injecté ici ne sert qu'à la
    # résolution ; le dispatch reste canonique).
    trace.step(STEP_DISPATCH)
    try:
        rule_result = dispatch_rules(model, ruleset_resolution)
        rule_scope = summarize_rule_scope(model, rule_result)
    except DispatchError as exc:
        trace.rule_result = exc.partial
        err = _technical_failure(
            trace, STEP_DISPATCH, exc.__cause__ if exc.__cause__ is not None else exc,
            ruleset_id=exc.ruleset_id, implementation_id=exc.implementation_id,
        )
        partial = exc.partial if exc.partial.executed_rulesets else None
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.PARSED,
            stop_reason=err.code, invoice_id=invoice_id, format_detected=legacy_format,
            input_error=err,
            rules_result=RulesValidationResult(errors=list(partial.errors)) if partial else None,
            document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    except Exception as exc:
        err = _technical_failure(trace, STEP_DISPATCH, exc)
        return _finish(
            trace, output_dir=output_dir,
            processing_status=ProcessingStatus.TECHNICAL_FAILURE,
            compliance_status=ComplianceStatus.NOT_EVALUATED,
            validation_level=ValidationLevel.PARSED,
            stop_reason=err.code, invoice_id=invoice_id, format_detected=legacy_format,
            input_error=err, document_type=document_type, xsd_used=xsd_result.xsd_used,
        )
    trace.rule_result = rule_result
    trace.rule_scope = rule_scope

    # ---- 10. Rapport (une seule écriture) ----------------------------------
    rules_result = RulesValidationResult(errors=list(rule_result.errors))
    level = (
        ValidationLevel.FULL_PIPELINE
        if profile.max_validation_level is ValidationLevel.FULL_PIPELINE
        else ValidationLevel.SEMANTIC_RULES
    )
    return _finish(
        trace, output_dir=output_dir,
        processing_status=ProcessingStatus.COMPLETED,
        compliance_status=(
            ComplianceStatus.NON_COMPLIANT if rule_result.errors else ComplianceStatus.COMPLIANT
        ),
        validation_level=level,
        stop_reason=None, invoice_id=invoice_id, format_detected=legacy_format,
        input_error=None, xsd_result=xsd_result, rules_result=rules_result,
        document_type=document_type, xsd_used=xsd_result.xsd_used,
    )


# ============================================================
# Façade legacy — délègue au moteur unique avec le service explicite
# ============================================================

def validate_invoice(filepath: str, output_dir: str = "reports/json") -> dict:
    """
    Pipeline complet de validation d'une facture électronique (service
    historique AIFE BASE Invoice). Façade legacy : délègue intégralement à
    validate_document(...) avec le contexte de service explicite
    LEGACY_AIFE_BASE_INVOICE_SERVICE et retourne le rapport legacy.

    Étapes réellement exécutées (moteur unique) :
      1. Input Handler   — vérification préliminaire du fichier
      2. Détection       — conteneur / syntaxe / type (R5) et libellé de format
      3. Résolution XSD  — schéma autorisé du service (R6)
      4. Validation XSD  — niveau 1 syntaxique (AVANT le parsing)
                           arrête le pipeline si erreur
      5. Parser          — binding résolu (R7), uniquement si XSD valide
      6. Règles métier   — rulesets résolus (R8) et dispatchés (R9)
      7. Rapport JSON    — génération du rapport final
    """
    return validate_document(
        filepath,
        output_dir=output_dir,
        service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE,
    ).report
