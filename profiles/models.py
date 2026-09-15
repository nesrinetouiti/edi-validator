# profiles/models.py
# Contrats de base Multiprofils (R3) : enums canoniques, marqueurs typés et résultats de résolution.
# Aucune détection, aucun registry, aucune règle métier : ce module ne contient que des contrats.

from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from typing import Any, Literal, get_origin


# ============================================================
# Enums de référence — guide §1.3
# ============================================================

class ContainerFormat(str, Enum):
    XML = "XML"
    PDF_GENERIC = "PDF_GENERIC"
    PDF_WITH_EMBEDDED_CII = "PDF_WITH_EMBEDDED_CII"
    FACTURX_PDF_A3 = "FACTURX_PDF_A3"
    IMAGE = "IMAGE"
    UNKNOWN = "UNKNOWN"


class SyntaxType(str, Enum):
    UBL = "UBL"
    CII = "CII"
    UNKNOWN = "UNKNOWN"


class SyntaxVersion(str, Enum):
    UBL_2_1 = "UBL_2_1"
    CII_D16B = "CII_D16B"
    CII_D22B = "CII_D22B"
    UNKNOWN = "UNKNOWN"


class DocumentType(str, Enum):
    INVOICE = "INVOICE"
    CREDIT_NOTE = "CREDIT_NOTE"
    UNKNOWN = "UNKNOWN"


class ProfileStatus(str, Enum):
    PLANNED = "PLANNED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


class ValidationLevel(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    DETECTION_ONLY = "DETECTION_ONLY"
    XSD_ONLY = "XSD_ONLY"
    PARSED = "PARSED"
    SEMANTIC_RULES = "SEMANTIC_RULES"
    FULL_PIPELINE = "FULL_PIPELINE"


class XsdStatus(str, Enum):
    NOT_RUN = "NOT_RUN"
    PASSED = "PASSED"
    FAILED = "FAILED"


class ProcessingStatus(str, Enum):
    COMPLETED = "COMPLETED"
    INPUT_REJECTED = "INPUT_REJECTED"
    UNKNOWN_PROFILE = "UNKNOWN_PROFILE"
    UNSUPPORTED_PROFILE = "UNSUPPORTED_PROFILE"
    TECHNICAL_FAILURE = "TECHNICAL_FAILURE"


class ComplianceStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    NOT_EVALUATED = "NOT_EVALUATED"


# ============================================================
# Raisons contrôlées — guide §2.7
# ============================================================

class DetectionReason(str, Enum):
    UNKNOWN_PROFILE = "UNKNOWN_PROFILE"
    PROFILE_MARKERS_INSUFFICIENT = "PROFILE_MARKERS_INSUFFICIENT"
    AMBIGUOUS_PROFILE = "AMBIGUOUS_PROFILE"


class ResolutionReason(str, Enum):
    OK = "OK"
    UNKNOWN_PROFILE = "UNKNOWN_PROFILE"
    UNSUPPORTED_PROFILE = "UNSUPPORTED_PROFILE"
    DOCUMENT_TYPE_UNSUPPORTED = "DOCUMENT_TYPE_UNSUPPORTED"
    SYNTAX_VERSION_UNKNOWN = "SYNTAX_VERSION_UNKNOWN"
    SCHEMA_NOT_DECLARED = "SCHEMA_NOT_DECLARED"
    SCHEMA_FILE_MISSING = "SCHEMA_FILE_MISSING"
    SCHEMA_HASH_MISMATCH = "SCHEMA_HASH_MISMATCH"
    PARSER_NOT_AVAILABLE = "PARSER_NOT_AVAILABLE"
    RULESET_NOT_IMPLEMENTED = "RULESET_NOT_IMPLEMENTED"
    RULESET_INCOMPATIBLE = "RULESET_INCOMPATIBLE"


# ============================================================
# Types de marqueurs — guide §9.2
# ============================================================

class MarkerType(str, Enum):
    CUSTOMIZATION_ID = "CUSTOMIZATION_ID"
    PROFILE_ID = "PROFILE_ID"
    NAMESPACE = "NAMESPACE"
    ROOT = "ROOT"
    FACTURX_METADATA = "FACTURX_METADATA"
    OTHER = "OTHER"


class MarkerMatchMode(str, Enum):
    EXACT = "EXACT"
    PREFIX = "PREFIX"
    REGEX = "REGEX"


class MarkerCombinationPolicy(str, Enum):
    ALL_REQUIRED = "ALL_REQUIRED"
    ANY_REQUIRED = "ANY_REQUIRED"
    COMPOSITE = "COMPOSITE"


# ============================================================
# Codes d'erreur de construction
# ============================================================

# Seuls COMPOSITE_MARKERS_EMPTY et COMPOSITE_MARKER_SOURCE_REQUIRED sont donnés
# littéralement par le guide (§9.2). Les autres codes de ce module sont des choix
# techniques internes stables de R3, figés par les tests, et ne sont pas normatifs.


def _require_tuple_containers(instance: Any) -> None:
    """Refuse tout conteneur non-tuple sur un champ déclaré tuple, sans conversion silencieuse."""
    for field in fields(instance):
        if get_origin(field.type) is tuple and not isinstance(
            getattr(instance, field.name), tuple
        ):
            raise ValueError("TUPLE_FIELD_REQUIRED")


@dataclass(frozen=True)
class CompositeMarkerExpression:
    all_of: tuple[str, ...] = ()
    any_of: tuple[str, ...] = ()
    none_of: tuple[str, ...] = ()
    source_ref: str = ""
    source_version: str = ""

    def __post_init__(self) -> None:
        _require_tuple_containers(self)
        if not self.all_of and not self.any_of:
            raise ValueError("COMPOSITE_MARKERS_EMPTY")
        if not self.source_ref or not self.source_version:
            raise ValueError("COMPOSITE_MARKER_SOURCE_REQUIRED")


@dataclass(frozen=True)
class ProfileMarkerDefinition:
    marker_id: str
    marker_type: MarkerType
    value: str
    match_mode: MarkerMatchMode
    source_id: str
    source_version: str
    priority: int = 0
    conflict_group: str | None = None

    def __post_init__(self) -> None:
        if not self.source_id or not self.source_version:
            raise ValueError("MARKER_SOURCE_REQUIRED")
        if not isinstance(self.match_mode, MarkerMatchMode):
            raise ValueError("MARKER_MATCH_MODE_REQUIRED")


@dataclass(frozen=True)
class RulesetDefinition:
    ruleset_id: str
    kind: Literal["TEMPORARY", "STRUCTURAL", "COMMON", "SPECIFIC"]
    syntaxes: tuple[SyntaxType, ...]
    document_types: tuple[DocumentType, ...]
    compatible_profile_ids: tuple[str, ...]
    required_parser_ids: tuple[str, ...]
    required_model_types: tuple[str, ...]
    implementation_ids: tuple[str, ...]
    code_list_refs: tuple[str, ...]
    normative_source_refs: tuple[str, ...]
    order: int
    enabled: bool

    def __post_init__(self) -> None:
        _require_tuple_containers(self)


# ============================================================
# Contrats de données Multiprofils — guide §2.2
# ============================================================

@dataclass(frozen=True)
class ProfileDefinition:
    profile_id: str
    label: str
    container_format: ContainerFormat
    syntax: SyntaxType
    syntax_version: SyntaxVersion
    document_type: DocumentType
    schema_ref: str | None
    declared_rulesets: tuple[str, ...]
    profile_status: ProfileStatus
    # Capacité maximale cible déclarée par le profil, jamais le niveau atteint par un document.
    max_validation_level: ValidationLevel
    marker_combination_policy: MarkerCombinationPolicy
    required_marker_ids: tuple[str, ...]
    optional_marker_ids: tuple[str, ...]
    forbidden_marker_ids: tuple[str, ...]
    detection_markers: tuple[ProfileMarkerDefinition, ...]
    forbidden_markers: tuple[ProfileMarkerDefinition, ...]
    normative_source_refs: tuple[str, ...]
    composite_marker_expression: CompositeMarkerExpression | None = None

    def __post_init__(self) -> None:
        if not self.profile_id:
            raise ValueError("PROFILE_ID_REQUIRED")
        _require_tuple_containers(self)
        if not isinstance(self.marker_combination_policy, MarkerCombinationPolicy):
            raise ValueError("MARKER_COMBINATION_POLICY_REQUIRED")
        if not isinstance(self.profile_status, ProfileStatus):
            raise ValueError("PROFILE_STATUS_REQUIRED")

        role_sets = (
            self.required_marker_ids,
            self.optional_marker_ids,
            self.forbidden_marker_ids,
        )
        assigned_ids: set[str] = set()
        for role_set in role_sets:
            for marker_id in role_set:
                if marker_id in assigned_ids:
                    raise ValueError("MARKER_ID_MULTIPLE_ROLES")
            assigned_ids.update(role_set)

        declared_marker_ids = {marker.marker_id for marker in self.detection_markers}
        declared_marker_ids.update(marker.marker_id for marker in self.forbidden_markers)
        for marker_id in assigned_ids:
            if marker_id not in declared_marker_ids:
                raise ValueError("MARKER_ID_UNDECLARED")

        expression = self.composite_marker_expression
        if self.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE:
            if expression is None:
                raise ValueError("COMPOSITE_EXPRESSION_REQUIRED")
            composite_ids = expression.all_of + expression.any_of + expression.none_of
            for marker_id in composite_ids:
                if marker_id not in declared_marker_ids:
                    raise ValueError("COMPOSITE_MARKER_ID_UNDECLARED")
        elif expression is not None:
            raise ValueError("COMPOSITE_EXPRESSION_NOT_ALLOWED")

        # Vise le profil PLANNED non sourcé, pas tout profil PLANNED.
        planned_documentary = (
            self.profile_status is ProfileStatus.PLANNED and not self.normative_source_refs
        )

        if (
            not planned_documentary
            and self.marker_combination_policy is MarkerCombinationPolicy.ANY_REQUIRED
            and not self.required_marker_ids
        ):
            raise ValueError("ANY_REQUIRED_MARKER_REQUIRED")

        if planned_documentary:
            if (
                self.detection_markers
                or self.forbidden_markers
                or assigned_ids
                or expression is not None
            ):
                raise ValueError("PLANNED_PROFILE_MUST_HAVE_EMPTY_MARKERS")


@dataclass(frozen=True)
class DetectionResult:
    container_format: ContainerFormat
    syntax: SyntaxType
    syntax_version: SyntaxVersion
    document_type: DocumentType
    customization_id: str | None
    profile_id_value: str | None
    resolved_profile_id: str | None
    matched_markers: tuple[str, ...]
    reason: DetectionReason | None

    def __post_init__(self) -> None:
        _require_tuple_containers(self)


@dataclass(frozen=True)
class SchemaResolution:
    schema_ref: str | None
    xsd_path: str | None
    syntax_version: SyntaxVersion
    supported: bool
    reason: ResolutionReason | None


@dataclass(frozen=True)
class ParserResolution:
    parser_id: str | None
    supported: bool
    reason: ResolutionReason | None


@dataclass(frozen=True)
class RulesetResolution:
    declared_rulesets: tuple[str, ...]
    executable_rulesets: tuple[str, ...]
    supported: bool
    reason: ResolutionReason | None

    def __post_init__(self) -> None:
        _require_tuple_containers(self)


# ============================================================
# Sérialisation déterministe — guide R3-D.4 / R3-V4-CLOSURE-E
# ============================================================

def _to_serializable(value: Any) -> Any:
    """Représentation JSON déterministe : Enum -> .value, None explicite, tuples -> listes."""
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _to_serializable(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, tuple):
        return [_to_serializable(item) for item in value]
    return value
