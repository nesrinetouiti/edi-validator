# profiles/detector.py
# Détection prudente conteneur / syntaxe / version / type / profil (R5).
#
# Lecture minimale et sécurisée d'un document (racine, namespace, CustomizationID,
# ProfileID), puis résolution du profil uniquement à partir des marqueurs qualifiés
# déclarés par le registry R4 (profiles/registry.py), source runtime unique.
#
# Ce module ne fait jamais : validation XSD, parser métier, exécution de règles,
# OCR, accès réseau, lecture d'un schéma indiqué par le document, qualification
# depuis un nom de fichier/dossier, ni fallback vers AIFE BASE.
#
# Un profil non prouvé retourne resolved_profile_id=None avec une raison
# contrôlée (DetectionReason) : un résultat unknown est un cas métier attendu,
# pas une exception. Les rejets d'entrée/sécurité (fichier absent, vide, trop
# volumineux, encodage, XML mal formé, DOCTYPE) restent des InputError typées
# issues des protections existantes de pipeline/input_handler.py.

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

from lxml import etree

from pipeline.input_handler import (
    InputError,
    _build_xml_error_message,
    _classify_xml_error,
    check_file,
)
from profiles.models import (
    CompositeMarkerExpression,
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
    SyntaxType,
    SyntaxVersion,
)
from profiles.resolution_context import CiiSpecificationDeclaration, UblVersionDeclaration
from profiles.registry import (
    UNKNOWN_OUTCOME_CODES,
    ResourceInventory,
    list_profiles,
    load_resource_inventory,
)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ============================================================
# Identités syntaxiques reconnues — QName complet racine + namespace
# ============================================================

UBL_INVOICE_NAMESPACE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
UBL_CREDITNOTE_NAMESPACE = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
UBL_CBC_NAMESPACE = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CII_NAMESPACE = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"

# La racine fixe uniquement la syntaxe et le type documentaire ; jamais un profil
# métier (AIFE/Peppol/EN16931/OASIS) ni une version de syntaxe. Le namespace UBL
# est commun à plusieurs versions et le namespace CII ":100" ne prouve ni D16B
# ni D22B (il leur est commun) :
# aucune preuve document-level de version n'est autorisée en R5, la version
# typée reste donc SyntaxVersion.UNKNOWN.
_ROOT_IDENTITIES: Mapping[str, tuple[SyntaxType, DocumentType]] = {
    f"{{{UBL_INVOICE_NAMESPACE}}}Invoice": (SyntaxType.UBL, DocumentType.INVOICE),
    f"{{{UBL_CREDITNOTE_NAMESPACE}}}CreditNote": (SyntaxType.UBL, DocumentType.CREDIT_NOTE),
    f"{{{CII_NAMESPACE}}}CrossIndustryInvoice": (SyntaxType.CII, DocumentType.INVOICE),
}

# Emplacement attendu des marqueurs UBL : enfants directs de la racine, namespace
# cbc. Aucune recherche globale par nom local (pièces jointes, lignes, etc.).
_UBL_CUSTOMIZATION_ID_TAG = f"{{{UBL_CBC_NAMESPACE}}}CustomizationID"
_UBL_PROFILE_ID_TAG = f"{{{UBL_CBC_NAMESPACE}}}ProfileID"
# R13 / INC-3 : la déclaration cbc:UBLVersionID est lue telle quelle (toutes les
# occurrences, texte brut) dans une structure parallèle ; elle n'est jamais
# convertie en version observée (syntax_version reste UNKNOWN).
_UBL_VERSION_ID_TAG = f"{{{UBL_CBC_NAMESPACE}}}UBLVersionID"

# R17 : déclaration de la spécification d'un document CII (BT-24), lue telle
# quelle dans une structure parallèle. Elle n'est jamais un marqueur de
# détection : la détection d'un document CII reste « profil non résolu, version
# UNKNOWN » ; la déclaration ne sert qu'à confirmer une cible explicite
# (profiles/resolution_context.py, politique « cible explicite obligatoire »).
CII_RAM_NAMESPACE = (
    "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
)
_CII_CONTEXT_TAG = f"{{{CII_NAMESPACE}}}ExchangedDocumentContext"
_CII_SPECIFICATION_PARAMETER_TAG = (
    f"{{{CII_RAM_NAMESPACE}}}GuidelineSpecifiedDocumentContextParameter"
)
_CII_SPECIFICATION_ID_TAG = f"{{{CII_RAM_NAMESPACE}}}ID"

# En-tête PDF attendu en tête de fichier : une extension .pdf seule ne prouve
# pas le conteneur.
_PDF_HEADER = b"%PDF-"

# Seuls fallbacks enregistrables (guide §2.4) : jamais AIFE, Peppol, EN16931.
FALLBACK_PROFILE_IDS: Mapping[DocumentType, str] = {
    DocumentType.INVOICE: "UBL_GENERIC_INVOICE",
    DocumentType.CREDIT_NOTE: "UBL_GENERIC_CREDITNOTE",
}

# Un fallback PLANNED décrit une cible documentaire, pas une capacité runtime ;
# UNSUPPORTED n'est jamais activé. Seuls ces statuts valent « activé ».
_ACTIVATED_STATUSES = frozenset({ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED})

# Issues d'évaluation d'un marqueur : une absence vérifiée (NO_MATCH) est
# distincte d'une condition impossible à évaluer avec les extracteurs
# disponibles (NOT_EVALUABLE), qui ne prouve jamais une absence.
_MATCHED = "MATCHED"
_NO_MATCH = "NO_MATCH"
_NOT_EVALUABLE = "NOT_EVALUABLE"

_DOCTYPE_REJECTED_MESSAGE = (
    "Le document XML contient une déclaration DOCTYPE, "
    "qui n’est pas autorisée pour des raisons de sécurité."
)


# ============================================================
# Observation minimale d'un document — structure interne R5
# ============================================================

@dataclass(frozen=True)
class DocumentObservation:
    """Faits syntaxiques réellement observés, avant toute résolution de profil.

    Structure interne du détecteur (pas un contrat de rapport) : elle permet de
    séparer la lecture sécurisée (inspect_document) de la résolution des
    marqueurs (resolve_profile) et de tester cette dernière avec des
    observations synthétiques sans activer aucun profil réel.

    Les indicateurs *_conflict signalent une multiplicité contradictoire de
    l'élément (plusieurs CustomizationID ou ProfileID) : la valeur n'est alors
    ni choisie arbitrairement ni exploitable, le champ vaut None.
    """

    container_format: ContainerFormat
    syntax: SyntaxType
    syntax_version: SyntaxVersion
    document_type: DocumentType
    customization_id: str | None
    profile_id_value: str | None
    customization_id_conflict: bool = False
    profile_id_conflict: bool = False
    # Déclaration brute de cbc:UBLVersionID (None hors XML/UBL : non extraite).
    ubl_version_declaration: UblVersionDeclaration | None = None
    # R17 : déclaration brute de la spécification CII (None hors XML/CII : non
    # extraite). Champ optionnel : il n'entre dans aucune DetectionResult.
    cii_specification_declaration: CiiSpecificationDeclaration | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.container_format, ContainerFormat):
            raise ValueError("OBSERVATION_CONTAINER_FORMAT_INVALID")
        if not isinstance(self.syntax, SyntaxType):
            raise ValueError("OBSERVATION_SYNTAX_INVALID")
        if not isinstance(self.syntax_version, SyntaxVersion):
            raise ValueError("OBSERVATION_SYNTAX_VERSION_INVALID")
        if not isinstance(self.document_type, DocumentType):
            raise ValueError("OBSERVATION_DOCUMENT_TYPE_INVALID")
        if self.customization_id_conflict and self.customization_id is not None:
            raise ValueError("OBSERVATION_CUSTOMIZATION_ID_CONFLICT_INVALID")
        if self.profile_id_conflict and self.profile_id_value is not None:
            raise ValueError("OBSERVATION_PROFILE_ID_CONFLICT_INVALID")
        if self.ubl_version_declaration is not None and not isinstance(
            self.ubl_version_declaration, UblVersionDeclaration
        ):
            raise ValueError("OBSERVATION_UBL_VERSION_DECLARATION_INVALID")
        if self.cii_specification_declaration is not None and not isinstance(
            self.cii_specification_declaration, CiiSpecificationDeclaration
        ):
            raise ValueError("OBSERVATION_CII_SPECIFICATION_DECLARATION_INVALID")

    @property
    def ubl_markers_extracted(self) -> bool:
        """CustomizationID/ProfileID ne sont extraits que pour XML/UBL ; ailleurs
        ces marqueurs ne sont pas évaluables (aucun extracteur disponible)."""
        return (
            self.container_format is ContainerFormat.XML
            and self.syntax is SyntaxType.UBL
        )


# ============================================================
# Lecture sécurisée minimale
# ============================================================

def _secure_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        recover=False,
    )


def _single_direct_child_text(root: etree._Element, tag: str) -> tuple[str | None, bool]:
    """Texte de l'unique enfant direct `tag` de la racine.

    (None, False) si absent ; (texte, False) si unique ; (None, True) si la
    multiplicité est contradictoire (aucun choix arbitraire premier/dernier).
    Aucune normalisation de la valeur.
    """
    children = root.findall(tag)
    if not children:
        return None, False
    if len(children) > 1:
        return None, True
    return children[0].text, False


def inspect_document(path: Path) -> DocumentObservation:
    """Lecture minimale et sécurisée : conteneur, syntaxe, type, marqueurs bruts.

    Réutilise intégralement check_file() (existence, fichier vide, extension,
    taille, encodage UTF-8, XML bien formé, DOCTYPE). Toute InputError est
    propagée telle quelle : un rejet d'entrée/sécurité n'est jamais converti en
    détection acceptée.
    """
    accepted = check_file(str(path))
    extension = Path(accepted).suffix.lower()

    if extension == ".pdf":
        with open(accepted, "rb") as stream:
            header = stream.read(len(_PDF_HEADER))
        # Aucune preuve d'un CII embarqué exploitable ni de PDF/A-3 en R5 :
        # au mieux PDF_GENERIC, jamais PDF_WITH_EMBEDDED_CII ni FACTURX_PDF_A3.
        container = (
            ContainerFormat.PDF_GENERIC if header == _PDF_HEADER else ContainerFormat.UNKNOWN
        )
        return DocumentObservation(
            container_format=container,
            syntax=SyntaxType.UNKNOWN,
            syntax_version=SyntaxVersion.UNKNOWN,
            document_type=DocumentType.UNKNOWN,
            customization_id=None,
            profile_id_value=None,
        )

    # XML : check_file() a déjà validé la syntaxe et rejeté tout DOCTYPE réel ;
    # la relecture ci-dessous garde les mêmes protections (défense en
    # profondeur pour l'appel direct) sans récupération permissive.
    try:
        tree = etree.parse(accepted, _secure_parser())
    except etree.XMLSyntaxError as exc:
        raise InputError(
            code=_classify_xml_error(exc, accepted),
            message=_build_xml_error_message(exc),
        ) from exc
    if tree.docinfo.doctype:
        raise InputError(code="IRR_XML_MALFORMED", message=_DOCTYPE_REJECTED_MESSAGE)

    root = tree.getroot()
    identity = _ROOT_IDENTITIES.get(root.tag)
    if identity is None:
        return DocumentObservation(
            container_format=ContainerFormat.XML,
            syntax=SyntaxType.UNKNOWN,
            syntax_version=SyntaxVersion.UNKNOWN,
            document_type=DocumentType.UNKNOWN,
            customization_id=None,
            profile_id_value=None,
        )

    syntax, document_type = identity
    customization_id: str | None = None
    profile_id_value: str | None = None
    customization_conflict = False
    profile_conflict = False
    ubl_version_declaration: UblVersionDeclaration | None = None
    if syntax is SyntaxType.UBL:
        customization_id, customization_conflict = _single_direct_child_text(
            root, _UBL_CUSTOMIZATION_ID_TAG
        )
        profile_id_value, profile_conflict = _single_direct_child_text(root, _UBL_PROFILE_ID_TAG)
        ubl_version_declaration = UblVersionDeclaration(
            raw_values=tuple(child.text or "" for child in root.findall(_UBL_VERSION_ID_TAG))
        )
    cii_specification_declaration: CiiSpecificationDeclaration | None = None
    if syntax is SyntaxType.CII:
        # R17 : toutes les occurrences, valeur textuelle entière de chaque
        # identifiant, sans normalisation ni choix premier/dernier.
        cii_specification_declaration = CiiSpecificationDeclaration(
            parameter_ids=tuple(
                tuple(
                    str(identifier.xpath("string()"))
                    for identifier in parameter.findall(_CII_SPECIFICATION_ID_TAG)
                )
                for context in root.findall(_CII_CONTEXT_TAG)
                for parameter in context.findall(_CII_SPECIFICATION_PARAMETER_TAG)
            )
        )

    return DocumentObservation(
        container_format=ContainerFormat.XML,
        syntax=syntax,
        syntax_version=SyntaxVersion.UNKNOWN,
        document_type=document_type,
        customization_id=customization_id,
        profile_id_value=profile_id_value,
        customization_id_conflict=customization_conflict,
        profile_id_conflict=profile_conflict,
        ubl_version_declaration=ubl_version_declaration,
        cii_specification_declaration=cii_specification_declaration,
    )


# ============================================================
# Évaluation des marqueurs — match_mode sourcé, sans eval ni chaîne dynamique
# ============================================================

def _value_matches(marker: ProfileMarkerDefinition, observed: str) -> bool:
    if not isinstance(marker.match_mode, MarkerMatchMode):
        raise ValueError("MARKER_MATCH_MODE_INVALID")
    if not marker.source_id or not marker.source_version:
        raise ValueError("MARKER_SOURCE_REQUIRED")
    if not marker.value:
        raise ValueError("MARKER_VALUE_REQUIRED")
    if marker.match_mode is MarkerMatchMode.EXACT:
        return observed == marker.value
    if marker.match_mode is MarkerMatchMode.PREFIX:
        return observed.startswith(marker.value)
    if marker.match_mode is MarkerMatchMode.REGEX:
        try:
            pattern = re.compile(marker.value)
        except re.error as exc:
            raise ValueError("MARKER_REGEX_INVALID") from exc
        return pattern.fullmatch(observed) is not None
    raise ValueError("MARKER_MATCH_MODE_INVALID")


def _evaluate_marker(marker: ProfileMarkerDefinition, observation: DocumentObservation) -> str:
    """MATCHED / NO_MATCH (absence vérifiée) / NOT_EVALUABLE (extracteur absent
    ou multiplicité contradictoire). Seuls CUSTOMIZATION_ID et PROFILE_ID
    disposent d'un extracteur en R5, et uniquement pour XML/UBL."""
    if not isinstance(marker, ProfileMarkerDefinition):
        raise ValueError("MARKER_DEFINITION_REQUIRED")
    if not observation.ubl_markers_extracted:
        return _NOT_EVALUABLE
    if marker.marker_type is MarkerType.CUSTOMIZATION_ID:
        if observation.customization_id_conflict:
            return _NOT_EVALUABLE
        observed = observation.customization_id
    elif marker.marker_type is MarkerType.PROFILE_ID:
        if observation.profile_id_conflict:
            return _NOT_EVALUABLE
        observed = observation.profile_id_value
    else:
        return _NOT_EVALUABLE
    if observed is None:
        return _NO_MATCH
    return _MATCHED if _value_matches(marker, observed) else _NO_MATCH


@dataclass(frozen=True)
class _CandidateEvaluation:
    profile_id: str
    qualified: bool
    matched_marker_ids: tuple[str, ...]
    evidence_insufficient: bool


def _marker_lookup(profile: ProfileDefinition) -> dict[str, ProfileMarkerDefinition]:
    lookup: dict[str, ProfileMarkerDefinition] = {}
    for marker in profile.detection_markers + profile.forbidden_markers:
        if not isinstance(marker, ProfileMarkerDefinition):
            raise ValueError("MARKER_DEFINITION_REQUIRED")
        existing = lookup.get(marker.marker_id)
        if existing is not None and existing != marker:
            raise ValueError("MARKER_ID_DUPLICATE")
        lookup[marker.marker_id] = marker
    return lookup


def _check_roles_are_unique(*role_sets: tuple[str, ...]) -> None:
    assigned: set[str] = set()
    for role_set in role_sets:
        for marker_id in role_set:
            if marker_id in assigned:
                raise ValueError("MARKER_ID_MULTIPLE_ROLES")
        assigned.update(role_set)


def _positive_and_forbidden_ids(
    profile: ProfileDefinition,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """(all_of, any_of, forbidden) selon la politique, avec les invariants R3
    revérifiés : aucune expression/source/rôle invalide n'est acceptée."""
    policy = profile.marker_combination_policy
    if not isinstance(policy, MarkerCombinationPolicy):
        raise ValueError("MARKER_COMBINATION_POLICY_INVALID")
    expression = profile.composite_marker_expression

    if policy is MarkerCombinationPolicy.COMPOSITE:
        if expression is None:
            raise ValueError("COMPOSITE_EXPRESSION_REQUIRED")
        if not isinstance(expression, CompositeMarkerExpression):
            raise ValueError("COMPOSITE_EXPRESSION_INVALID")
        if not expression.source_ref or not expression.source_version:
            raise ValueError("COMPOSITE_MARKER_SOURCE_REQUIRED")
        if not expression.all_of and not expression.any_of:
            raise ValueError("COMPOSITE_MARKERS_EMPTY")
        # Un ID « required » reste exigé même sous COMPOSITE : il rejoint all_of.
        all_of = expression.all_of + tuple(
            marker_id for marker_id in profile.required_marker_ids
            if marker_id not in expression.all_of
        )
        any_of = expression.any_of
        forbidden = expression.none_of + profile.forbidden_marker_ids
        _check_roles_are_unique(all_of, any_of, profile.optional_marker_ids, forbidden)
        return all_of, any_of, forbidden

    if expression is not None:
        raise ValueError("COMPOSITE_EXPRESSION_NOT_ALLOWED")
    _check_roles_are_unique(
        profile.required_marker_ids, profile.optional_marker_ids, profile.forbidden_marker_ids
    )
    if policy is MarkerCombinationPolicy.ALL_REQUIRED:
        return profile.required_marker_ids, (), profile.forbidden_marker_ids
    if policy is MarkerCombinationPolicy.ANY_REQUIRED:
        return (), profile.required_marker_ids, profile.forbidden_marker_ids
    raise ValueError("MARKER_COMBINATION_POLICY_INVALID")


def _evaluate_candidate(
    profile: ProfileDefinition, observation: DocumentObservation
) -> _CandidateEvaluation:
    lookup = _marker_lookup(profile)
    all_of, any_of, forbidden = _positive_and_forbidden_ids(profile)

    def marker(marker_id: str) -> ProfileMarkerDefinition:
        definition = lookup.get(marker_id)
        if definition is None:
            raise ValueError("MARKER_ID_UNDECLARED")
        return definition

    matched: set[str] = set()
    unevaluable = False
    qualified = True

    # Un forbidden satisfait exclut le candidat ; un forbidden non évaluable ne
    # prouve pas son absence et ne peut donc pas qualifier le candidat.
    forbidden_hit = False
    for marker_id in forbidden:
        status = _evaluate_marker(marker(marker_id), observation)
        if status == _MATCHED:
            forbidden_hit = True
        elif status == _NOT_EVALUABLE:
            unevaluable = True

    for marker_id in all_of:
        status = _evaluate_marker(marker(marker_id), observation)
        if status == _MATCHED:
            matched.add(marker_id)
        else:
            qualified = False
            unevaluable = unevaluable or status == _NOT_EVALUABLE

    any_hit = False
    for marker_id in any_of:
        status = _evaluate_marker(marker(marker_id), observation)
        if status == _MATCHED:
            matched.add(marker_id)
            any_hit = True
        elif status == _NOT_EVALUABLE:
            unevaluable = True
    if any_of and not any_hit:
        qualified = False

    # Ensembles vides jamais suffisants : all(()) ne résout aucun profil.
    if not all_of and not any_of:
        qualified = False

    positive_matched = bool(matched)

    # optional ne remplace jamais required : seulement tracé dans matched_markers.
    for marker_id in profile.optional_marker_ids:
        if _evaluate_marker(marker(marker_id), observation) == _MATCHED:
            matched.add(marker_id)

    if forbidden_hit:
        # Le document est positivement exclu de ce profil : aucune preuve
        # partielle n'est conservée à son sujet.
        return _CandidateEvaluation(profile.profile_id, False, (), False)
    if unevaluable:
        qualified = False

    evidence_insufficient = (not qualified) and (positive_matched or unevaluable)
    return _CandidateEvaluation(
        profile_id=profile.profile_id,
        qualified=qualified,
        matched_marker_ids=tuple(sorted(matched)),
        evidence_insufficient=evidence_insufficient,
    )


# ============================================================
# Filtrage des candidats et fallbacks génériques
# ============================================================

def _version_demonstrably_incompatible(
    declared: SyntaxVersion, observed: SyntaxVersion
) -> bool:
    """Seule une version observée ET déclarée toutes deux connues et différentes
    est une incompatibilité démontrée. Une version UNKNOWN n'est jamais une
    preuve positive et n'est jamais remplacée par la version cible du profil."""
    if declared is SyntaxVersion.UNKNOWN or observed is SyntaxVersion.UNKNOWN:
        return False
    return declared is not observed


def _is_compatible(profile: ProfileDefinition, observation: DocumentObservation) -> bool:
    if observation.syntax is SyntaxType.UNKNOWN or observation.document_type is DocumentType.UNKNOWN:
        return False
    if profile.container_format is not observation.container_format:
        return False
    if profile.syntax is not observation.syntax:
        return False
    if profile.document_type is not observation.document_type:
        return False
    return not _version_demonstrably_incompatible(profile.syntax_version, observation.syntax_version)


def _eligible_fallback(
    observation: DocumentObservation,
    profiles_by_id: Mapping[str, ProfileDefinition],
    inventory: ResourceInventory | None,
    project_root: Path,
) -> ProfileDefinition | None:
    """Fallback générique uniquement s'il est déclaré, activé, compatible avec
    le conteneur/syntaxe/type observés et doté d'un schéma inventorié, activé,
    présent et hashé (ResourceDescriptor.validate). Sinon None : jamais AIFE."""
    if not observation.ubl_markers_extracted:
        return None
    fallback_id = FALLBACK_PROFILE_IDS.get(observation.document_type)
    if fallback_id is None:
        return None
    profile = profiles_by_id.get(fallback_id)
    if profile is None:
        return None
    if not _is_compatible(profile, observation):
        return None
    if profile.profile_status not in _ACTIVATED_STATUSES:
        return None

    # Un fallback qui exigerait lui-même des marqueurs n'est pas générique :
    # il est traité comme candidat ordinaire, jamais résolu par cette voie.
    all_of, any_of, forbidden = _positive_and_forbidden_ids(profile)
    if all_of or any_of:
        return None
    lookup = _marker_lookup(profile)
    for marker_id in forbidden:
        definition = lookup.get(marker_id)
        if definition is None:
            raise ValueError("MARKER_ID_UNDECLARED")
        if _evaluate_marker(definition, observation) != _NO_MATCH:
            return None

    if not profile.schema_ref:
        return None
    if inventory is None:
        inventory = load_resource_inventory()
    descriptor = inventory.resources.get(profile.schema_ref)
    if descriptor is None or not descriptor.enabled:
        return None
    try:
        descriptor.validate(project_root)
    except (ValueError, FileNotFoundError):
        return None
    return profile


def _profiles_by_id(profiles: Iterable[ProfileDefinition]) -> dict[str, ProfileDefinition]:
    by_id: dict[str, ProfileDefinition] = {}
    for profile in profiles:
        if not isinstance(profile, ProfileDefinition):
            raise ValueError("PROFILE_DEFINITION_REQUIRED")
        if profile.profile_id in UNKNOWN_OUTCOME_CODES:
            raise ValueError("OUTCOME_CODE_MUST_NOT_BE_REGISTERED")
        if profile.profile_id in by_id:
            raise ValueError("PROFILE_ID_DUPLICATE")
        by_id[profile.profile_id] = profile
    return by_id


# ============================================================
# Résolution prudente
# ============================================================

def resolve_profile(
    observation: DocumentObservation,
    *,
    profiles: Iterable[ProfileDefinition] | None = None,
    inventory: ResourceInventory | None = None,
    project_root: Path | None = None,
) -> DetectionResult:
    """Résout au plus un profil à partir des marqueurs qualifiés du registry.

    - exactement un candidat entièrement prouvé → resolved_profile_id, reason=None ;
    - plusieurs candidats prouvés → None + AMBIGUOUS_PROFILE (aucune priorité par
      ordre, nom ou score ; aucun fallback n'efface un conflit) ;
    - sinon fallback générique éligible → resolved_profile_id, reason=None ;
    - sinon None + PROFILE_MARKERS_INSUFFICIENT (preuve partielle ou condition
      non évaluable, y compris multiplicité contradictoire) ou UNKNOWN_PROFILE.

    `profiles`/`inventory`/`project_root` ne servent qu'à l'injection de
    fixtures synthétiques ; par défaut le registry R4 réel est utilisé et
    l'inventaire n'est chargé que si un fallback doit être vérifié.
    """
    if not isinstance(observation, DocumentObservation):
        raise ValueError("OBSERVATION_REQUIRED")
    by_id = _profiles_by_id(list_profiles() if profiles is None else profiles)
    root = _PROJECT_ROOT if project_root is None else Path(project_root)

    common = dict(
        container_format=observation.container_format,
        syntax=observation.syntax,
        syntax_version=observation.syntax_version,
        document_type=observation.document_type,
        customization_id=observation.customization_id,
        profile_id_value=observation.profile_id_value,
    )

    evaluations = [
        _evaluate_candidate(profile, observation)
        for profile in by_id.values()
        if _is_compatible(profile, observation)
    ]
    qualified = [evaluation for evaluation in evaluations if evaluation.qualified]

    if len(qualified) == 1:
        winner = qualified[0]
        return DetectionResult(
            **common,
            resolved_profile_id=winner.profile_id,
            matched_markers=winner.matched_marker_ids,
            reason=None,
        )

    if len(qualified) > 1:
        conserved: set[str] = set()
        for evaluation in qualified:
            conserved.update(evaluation.matched_marker_ids)
        return DetectionResult(
            **common,
            resolved_profile_id=None,
            matched_markers=tuple(sorted(conserved)),
            reason=DetectionReason.AMBIGUOUS_PROFILE,
        )

    fallback = _eligible_fallback(observation, by_id, inventory, root)
    if fallback is not None:
        return DetectionResult(
            **common,
            resolved_profile_id=fallback.profile_id,
            matched_markers=(),
            reason=None,
        )

    partial: set[str] = set()
    for evaluation in evaluations:
        if evaluation.evidence_insufficient:
            partial.update(evaluation.matched_marker_ids)
    insufficient = (
        observation.customization_id_conflict
        or observation.profile_id_conflict
        or any(evaluation.evidence_insufficient for evaluation in evaluations)
    )
    return DetectionResult(
        **common,
        resolved_profile_id=None,
        matched_markers=tuple(sorted(partial)),
        reason=(
            DetectionReason.PROFILE_MARKERS_INSUFFICIENT
            if insufficient
            else DetectionReason.UNKNOWN_PROFILE
        ),
    )


def detect_document(path: Path) -> DetectionResult:
    """Signature de référence R5 (guide §2.7) : lecture sécurisée minimale puis
    résolution prudente contre le registry réel. Lève InputError pour tout rejet
    d'entrée/sécurité ; retourne un résultat typé pour tout cas de détection."""
    return resolve_profile(inspect_document(path))
