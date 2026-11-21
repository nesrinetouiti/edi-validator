# profiles/resolution_context.py
# Contexte de cible de validation explicite (R9, correctif contractuel A).
#
# DetectionResult (R5) = faits réellement observés dans le document.
# ValidationTargetContext = profil de validation explicitement demandé par un
# service/appelant (ex. service historique validate_invoice → AIFE BASE Invoice).
#
# L'un n'est jamais transformé en l'autre : le contexte n'est pas une preuve de
# détection, n'ajoute aucun marqueur, ne modifie jamais `syntax_version` ni
# `resolved_profile_id` d'une DetectionResult, n'est pas un fallback du mode
# prudent, n'active aucun profil PLANNED/UNSUPPORTED, n'autorise aucune
# ressource/règle absente et ne contourne aucun resolver. Il ne porte que
# l'identité du profil cible ; syntaxe, version, type documentaire, schema_ref
# et declared_rulesets de la cible proviennent du ProfileDefinition canonique R4.

from __future__ import annotations

import re
from dataclasses import dataclass

from profiles.models import (
    ContainerFormat,
    DetectionResult,
    DocumentType,
    ProfileDefinition,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
)


@dataclass(frozen=True)
class ValidationTargetContext:
    """Cible de validation explicitement demandée : uniquement un `profile_id`.

    Aucune version de syntaxe autoritaire, aucun marqueur, aucun chemin de
    schéma, aucun ruleset injecté : ces éléments restent ceux du registry R4.
    """

    profile_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not self.profile_id:
            raise ValueError("TARGET_PROFILE_ID_REQUIRED")


def is_target_compatible(detection: DetectionResult, target: ProfileDefinition) -> bool:
    """Compatibilité stricte entre les faits R5 réels et le profil cible.

    Les faits structurants doivent être établis ET positivement égaux à la
    cible : conteneur, syntaxe, type documentaire. Une version observée connue
    doit être égale à celle de la cible ; un profil positivement résolu doit
    être la cible. Les seuls inconnus que la cible peut compléter, sans que la
    DetectionResult soit modifiée, sont `syntax_version == UNKNOWN` et
    `resolved_profile_id is None`. Aucune détection, aucun fallback, aucune
    activation : fonction pure, sans effet de bord.
    """
    if not isinstance(detection, DetectionResult):
        raise ValueError("DETECTION_RESULT_REQUIRED")
    if not isinstance(target, ProfileDefinition):
        raise ValueError("PROFILE_DEFINITION_REQUIRED")
    if (
        detection.container_format is ContainerFormat.UNKNOWN
        or detection.container_format is not target.container_format
    ):
        return False
    if detection.syntax is SyntaxType.UNKNOWN or detection.syntax is not target.syntax:
        return False
    if (
        detection.document_type is DocumentType.UNKNOWN
        or detection.document_type is not target.document_type
    ):
        return False
    if (
        detection.syntax_version is not SyntaxVersion.UNKNOWN
        and detection.syntax_version is not target.syntax_version
    ):
        return False
    if (
        detection.resolved_profile_id is not None
        and detection.resolved_profile_id != target.profile_id
    ):
        return False
    # R13 / INC-1 (HD-P02-04 d) : une cible qui déclare des marqueurs requis ne
    # complète jamais un profil que la détection n'a pas positivement reconnu.
    # Un profil sans marqueur requis (service historique AIFE BASE) garde le
    # comportement antérieur.
    if detection.resolved_profile_id is None and target.required_marker_ids:
        return False
    return True


# ============================================================
# R13 — contexte de cible interne confirmé et politique UBLVersionID
# (HD-P02-04, errata E1/E2, INC-2/INC-3 ; structure parallèle : aucun champ
# n'est ajouté à DetectionResult et aucune valeur à une énumération fermée)
# ============================================================

# Profils pour lesquels un ValidationTargetContext peut être créé en interne
# après détection positive par leurs marqueurs qualifiés (G-03), et auxquels la
# politique de déclaration de version ci-dessous s'applique (préséance locale
# HD-P02-04). Les autres profils UBL ne sont pas concernés.
# R15 : la facture EN 16931 suit la même politique que l'avoir (même contrat de
# marqueur exact, même énoncé harmonisé de la déclaration de version).
# R15-b : la facture Peppol BIS suit la même politique testée que la facture
# EN 16931 (contexte interne après reconnaissance par ses marqueurs, même
# traitement de la déclaration de version).
# R19 : l'avoir Peppol BIS suit la même politique testée que l'avoir EN 16931
# (contrat R19-D.2 : version « selon R13 »), contexte interne après
# reconnaissance par ses marqueurs.
INTERNAL_TARGET_CONTEXT_PROFILE_IDS: frozenset[str] = frozenset(
    {"EN16931_CORE_UBL_CREDITNOTE", "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE",
     "PEPPOL_BIS_UBL_CREDITNOTE"}
)
UBL_VERSION_POLICY_PROFILE_IDS: frozenset[str] = frozenset(
    {"EN16931_CORE_UBL_CREDITNOTE", "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE",
     "PEPPOL_BIS_UBL_CREDITNOTE"}
)

# Libellés de trace (provenance INC-5 / E1). Ce ne sont pas des valeurs
# d'énumération fermée : ils ne figurent que dans la trace d'exécution.
TARGET_PROVENANCE_DETECTION = "DETECTION"
TARGET_PROVENANCE_EXPLICIT_CONFIRMED = "EXPLICIT_TARGET_CONFIRMED_BY_MARKERS"
INTERNAL_CONTEXT_LABEL = "DETECTION_CONFIRMED"

# Classes de déclaration de cbc:UBLVersionID (libellés de trace).
UBL_VERSION_ABSENT = "ABSENT"
UBL_VERSION_DECLARED_2_1 = "DECLARED_2_1"
UBL_VERSION_DECLARED_2_0 = "DECLARED_2_0"
UBL_VERSION_EMPTY = "EMPTY"
UBL_VERSION_EDGE_WHITESPACE = "EDGE_WHITESPACE"
UBL_VERSION_HIGHER_THAN_2_1 = "HIGHER_THAN_2_1"
UBL_VERSION_OUT_OF_POLICY = "OUT_OF_POLICY"
UBL_VERSION_MALFORMED = "MALFORMED"
UBL_VERSION_MULTIPLE = "MULTIPLE"

_VERSION_SHAPE = re.compile(r"[0-9]+\.[0-9]+")


@dataclass(frozen=True)
class UblVersionDeclaration:
    """Texte brut des éléments cbc:UBLVersionID enfants directs de la racine.

    Une entrée par occurrence, dans l'ordre du document, sans aucune
    normalisation (un élément vide donne la chaîne vide). Structure parallèle à
    DetectionResult (INC-3) : la version observée par la détection reste
    SyntaxVersion.UNKNOWN et n'est jamais déduite de ce texte.
    """

    raw_values: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.raw_values, tuple) or not all(isinstance(v, str) for v in self.raw_values):
            raise ValueError("UBL_VERSION_DECLARATION_INVALID")

    @property
    def occurrences(self) -> int:
        return len(self.raw_values)


@dataclass(frozen=True)
class UblVersionPolicyOutcome:
    """Trois décisions séparées (E2) : classe de la déclaration, droit de
    sélectionner le schéma UBL 2.1, droit d'exécuter le ruleset du profil.
    `schema_refusal_reason` est une valeur existante de ResolutionReason."""

    declaration: UblVersionDeclaration
    classification: str
    schema_selection_allowed: bool
    ruleset_execution_allowed: bool
    schema_refusal_reason: ResolutionReason | None


def evaluate_ubl_version_policy(declaration: UblVersionDeclaration) -> UblVersionPolicyOutcome:
    """Politique HD-P02-04 (b) harmonisée par E2, option A pour les espaces de bord.

    absent → schéma et ruleset autorisables ; « 2.1 » exact → idem ; « 2.0 »
    exact → schéma 2.1 sélectionnable (minimum déclaré), ruleset jamais exécuté
    automatiquement ; vide, espaces de bord, malformée, hors politique,
    supérieure à 2.1 ou multiple → refus contrôlé de la sélection, aucune
    validation aval. Aucune normalisation, aucune conversion approximative.
    """
    if not isinstance(declaration, UblVersionDeclaration):
        raise ValueError("UBL_VERSION_DECLARATION_REQUIRED")

    def outcome(classification: str, schema: bool, ruleset: bool,
                reason: ResolutionReason | None) -> UblVersionPolicyOutcome:
        return UblVersionPolicyOutcome(declaration, classification, schema, ruleset, reason)

    if declaration.occurrences == 0:
        return outcome(UBL_VERSION_ABSENT, True, True, None)
    if declaration.occurrences > 1:
        return outcome(UBL_VERSION_MULTIPLE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    value = declaration.raw_values[0]
    if value == "2.1":
        return outcome(UBL_VERSION_DECLARED_2_1, True, True, None)
    if value == "2.0":
        return outcome(UBL_VERSION_DECLARED_2_0, True, False, None)
    if value.strip() == "":
        return outcome(UBL_VERSION_EMPTY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    if value != value.strip():
        return outcome(UBL_VERSION_EDGE_WHITESPACE, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    if _VERSION_SHAPE.fullmatch(value):
        major, minor = (int(part) for part in value.split("."))
        if (major, minor) > (2, 1):
            # Version connue et différente de la cible : profil non supporté
            # pour ce document, jamais un rabattement vers UNKNOWN.
            return outcome(UBL_VERSION_HIGHER_THAN_2_1, False, False, ResolutionReason.UNSUPPORTED_PROFILE)
        return outcome(UBL_VERSION_OUT_OF_POLICY, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    return outcome(UBL_VERSION_MALFORMED, False, False, ResolutionReason.SYNTAX_VERSION_UNKNOWN)


# ============================================================
# R17 — profils « à cible explicite obligatoire » et déclaration de la
# spécification d'un document CII (structure parallèle, comme R13 : aucun champ
# n'est ajouté à DetectionResult et aucune valeur à une énumération fermée)
# ============================================================

# Profils qui ne sont JAMAIS reconnus par la détection et ne s'appliquent que
# sur cible explicite de l'appelant. Liste fermée : `CII_D16B_INVOICE` seul.
# Le namespace CII « :100 » est commun à D16B et D22B et la structure seule ne
# prouve pas la version (un document D22B peut être valide au schéma D16B) :
# la version n'est donc jamais déduite du document, jamais supposée D16B. La
# cible explicite est nécessaire, elle n'est pas suffisante : le document doit
# en plus déclarer la spécification attendue, exactement et une seule fois
# (politique ci-dessous), puis être valide au schéma D16B. Ces profils ne
# figurent pas dans INTERNAL_TARGET_CONTEXT_PROFILE_IDS : aucun contexte de
# cible n'est jamais créé pour eux sans demande de l'appelant.
EXPLICIT_TARGET_REQUIRED_PROFILE_IDS: frozenset[str] = frozenset({"CII_D16B_INVOICE"})

# Valeur exacte de la spécification attendue (BT-24) pour chaque profil de la
# liste : rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContext
# Parameter/ram:ID. Source : binding CEN de EN 16931 pour CII (validation
# 1.3.16, exemples officiels) ; contrat MARQUEURS_ET_IDENTIFICATION du profil.
# Une CIUS, une extension, un profil Factur-X/FERD ou une valeur suffixée
# (« #compliant#… ») ne sont jamais assimilés à cette valeur.
CII_SPECIFICATION_IDS: dict[str, str] = {"CII_D16B_INVOICE": "urn:cen.eu:en16931:2017"}

# Provenance de la sélection (libellé de trace, pas une valeur d'énumération).
TARGET_PROVENANCE_EXPLICIT_REQUIRED = "EXPLICIT_TARGET_REQUIRED_CONFIRMED_BY_SPECIFICATION"

# Avenant A4 du 20/11/2026 (docs/multiprofile/AVENANT_A4_SELECTION_CII_PAR_
# COMPATIBILITE_2026-11-20.md) — choix du PROFIL DE VALIDATION par compatibilité
# structurelle, sans cible de l'appelant. Quatre notions, jamais confondues :
#   - profil identifié (détection R5) : toujours nul pour CII, version UNKNOWN ;
#   - compatibilité structurelle : issue d'une exécution unique du schéma D16B
#     retenu (COMPATIBLE / NON_COMPATIBLE / NON_ETABLIE), publiée comme une
#     observation distincte (« compatible avec D16B », jamais « est D16B ») ;
#   - profil de validation choisi : CII_D16B_INVOICE si, et seulement si, la
#     compatibilité est COMPATIBLE, avec la provenance propre ci-dessous
#     (distincte de la détection et de la cible explicite) ;
#   - version réelle du document : non établie, avec ou sans cible.
# Exception R9-A4 (clause C11) : le schéma n'est exécuté sans profil résolu que
# si les sept conditions cumulatives de l'avenant sont réunies (voir
# pipeline/validator.py, _structural_compatibility_applies). Condition (7) :
# liste fermée d'UN SEUL profil, donc d'un seul schéma ; toute autre taille de
# liste interdit l'observation.
STRUCTURAL_COMPATIBILITY_PROFILE_IDS: frozenset[str] = frozenset({"CII_D16B_INVOICE"})
TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY = "CHOSEN_BY_STRUCTURAL_COMPATIBILITY"
STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL = "STRUCTURAL_COMPATIBILITY"

# Issues de l'observation de compatibilité structurelle (libellés de trace).
STRUCTURAL_COMPATIBILITY_COMPATIBLE = "COMPATIBLE"
STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE = "NON_COMPATIBLE"
STRUCTURAL_COMPATIBILITY_NOT_ESTABLISHED = "NON_ETABLIE"

# Phrases du rapport (avenant A4, clause C12), textes exacts de l'avenant.
# Pour un document CII traité par le moteur multiprofil sans cible, ou sous la
# cible d'un profil de STRUCTURAL_COMPATIBILITY_PROFILE_IDS : la version réelle
# du document n'est jamais établie (`format_detecte` et `syntax_version`
# désignent le format de validation appliqué, valeurs et clés inchangées). Le
# service historique AIFE n'est jamais concerné.
CII_VERSION_NOT_ESTABLISHED_SENTENCE = (
    "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document."
)
CII_CHOSEN_BY_COMPATIBILITY_SENTENCE = (
    "Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format "
    "CII D16B ; il a été contrôlé selon ce format."
)

# Classes de la déclaration de spécification CII (libellés de trace).
CII_SPECIFICATION_CONFIRMED = "CONFIRMED"
CII_SPECIFICATION_ABSENT = "ABSENT"
CII_SPECIFICATION_MULTIPLE = "MULTIPLE"
CII_SPECIFICATION_DIFFERENT = "DIFFERENT"


@dataclass(frozen=True)
class CiiSpecificationDeclaration:
    """Déclaration de spécification d'un document CII, telle qu'elle est écrite.

    `parameter_ids` : une entrée par élément
    ram:GuidelineSpecifiedDocumentContextParameter porté par un
    rsm:ExchangedDocumentContext enfant direct de la racine, dans l'ordre du
    document ; chaque entrée est le tuple des valeurs textuelles de ses
    éléments ram:ID enfants directs, sans aucune normalisation (un élément vide
    donne la chaîne vide ; un paramètre sans identifiant donne un tuple vide).
    Structure parallèle à DetectionResult : la détection d'un document CII
    reste inchangée (profil non résolu, version UNKNOWN)."""

    parameter_ids: tuple[tuple[str, ...], ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.parameter_ids, tuple) or not all(
            isinstance(ids, tuple) and all(isinstance(value, str) for value in ids)
            for ids in self.parameter_ids
        ):
            raise ValueError("CII_SPECIFICATION_DECLARATION_INVALID")

    @property
    def identifiers(self) -> tuple[str, ...]:
        """Toutes les valeurs d'identifiant, dans l'ordre du document."""
        return tuple(value for ids in self.parameter_ids for value in ids)


@dataclass(frozen=True)
class CiiSpecificationPolicyOutcome:
    """Décision de la politique : classe de la déclaration et confirmation (ou
    non) de la cible explicite par le document."""

    declaration: CiiSpecificationDeclaration
    classification: str
    target_confirmed: bool


def evaluate_cii_specification_policy(
    declaration: CiiSpecificationDeclaration, expected_specification_id: str
) -> CiiSpecificationPolicyOutcome:
    """Politique de sélection R17 (contrat du profil, points 2 et 3).

    La cible explicite n'est confirmée que si le document porte exactement un
    paramètre de spécification, que ce paramètre porte exactement un
    identifiant, et que cet identifiant est exactement la valeur attendue
    (comparaison de la valeur telle qu'elle est écrite : ni retrait d'espaces,
    ni changement de casse, ni préfixe). Aucun paramètre ou aucun identifiant →
    ABSENT ; plusieurs paramètres ou plusieurs identifiants → MULTIPLE (aucun
    choix premier/dernier) ; valeur unique différente → DIFFERENT. Fonction
    pure : elle ne lit aucun document et ne modifie aucune détection."""
    if not isinstance(declaration, CiiSpecificationDeclaration):
        raise ValueError("CII_SPECIFICATION_DECLARATION_REQUIRED")
    if not isinstance(expected_specification_id, str) or not expected_specification_id:
        raise ValueError("CII_SPECIFICATION_ID_REQUIRED")
    identifiers = declaration.identifiers
    if len(declaration.parameter_ids) > 1 or len(identifiers) > 1:
        classification = CII_SPECIFICATION_MULTIPLE
    elif not identifiers:
        classification = CII_SPECIFICATION_ABSENT
    elif identifiers[0] == expected_specification_id:
        classification = CII_SPECIFICATION_CONFIRMED
    else:
        classification = CII_SPECIFICATION_DIFFERENT
    return CiiSpecificationPolicyOutcome(
        declaration, classification, classification == CII_SPECIFICATION_CONFIRMED
    )
