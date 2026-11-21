# pipeline/report_generator.py
# Étape 6 du pipeline — génération du rapport JSON final

import hashlib
import json
import os
from datetime import datetime
from typing import Any, Optional
import re

from pipeline.input_handler import InputError
from pipeline.xsd_validator import XsdError, XsdValidationResult
from config.settings import DEFAULT_SETTINGS, Settings
from pipeline.rules_validator import RulesValidationResult
from rules.business_rules import RuleError
from rules.dispatcher import RuleValidationResult
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DetectionResult,
    DocumentType,
    ParserResolution,
    ProcessingStatus,
    ProfileDefinition,
    ResolutionReason,
    RulesetResolution,
    SchemaResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
)
from profiles.resolution_context import (
    CII_CHOSEN_BY_COMPATIBILITY_SENTENCE,
    CII_VERSION_NOT_ESTABLISHED_SENTENCE,
    STRUCTURAL_COMPATIBILITY_PROFILE_IDS,
    TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY,
)

# ------------------------------------------------------------------ #
#  Métadonnées multiprofils additives (R10) — guide §1.6 / §9.7
# ------------------------------------------------------------------ #
# Ajoutées uniquement lorsqu'un contexte d'exécution réel (`execution_trace`,
# trace locale à l'appel produite par l'orchestrateur) est fourni : les appels
# legacy sans contexte produisent le rapport V3 strict. Avec contexte, la trace
# validée fait autorité sur le résultat du traitement, les artefacts et les
# projections legacy des nouveaux chemins (`profil`, `statut`/`code_statut`,
# `sources_validation`) ; le générateur ne relance aucune détection, résolution
# ni validation et ne lit aucune ressource normative. Une trace invalide ou
# contradictoire lève ValueError (code stable) avant toute écriture : le
# plafond déclaré du profil, les faits de parser (R7 / binding), la résolution
# R8 et la défaillance technique portés par la trace sont contrôlés entre eux,
# avec le niveau annoncé et le statut de traitement (cohérence interne des
# données en mémoire ; aucune attestation de provenance de la trace). Les
# métadonnées internes V3.1 des erreurs XSD (categorie_xsd, expected_tag,
# found_tag, zone_metier, confiance_recommandation, priorite_xsd) restent
# cachées. `schema_ref` reste interne ; aucun `schema_used`.
MULTIPROFILE_KEYS = (
    "container_format",
    "syntax",
    "syntax_version",
    "profile_id",
    "profile_status",
    "max_validation_level",
    "validation_level",
    "xsd_status",
    "ruleset_used",
    "processing_status",
    "compliance_status",
)

# Attributs exigés du contexte d'exécution (contrat explicite de la trace ; le
# générateur ne dépend pas du module orchestrateur, qui l'importe). Les faits
# de parser (R7/binding), de résolution de rulesets (R8) et de défaillance
# technique sont consommés uniquement pour contrôler la cohérence interne.
_TRACE_ATTRIBUTES = (
    "detection", "profile", "schema_resolution", "input_error", "xsd_status",
    "xsd_used", "xsd_result", "parser_resolution", "parser_used", "model_type",
    "ruleset_resolution", "rule_result", "technical_failure", "processing_status",
    "compliance_status", "validation_level",
)
_LEVELS_BEFORE_XSD = frozenset({ValidationLevel.NOT_STARTED, ValidationLevel.DETECTION_ONLY})
_LEVELS_WITH_RULES = frozenset({ValidationLevel.SEMANTIC_RULES, ValidationLevel.FULL_PIPELINE})
_LEVELS_AFTER_PARSE = frozenset({ValidationLevel.PARSED}) | _LEVELS_WITH_RULES

# Capacités autorisées par plafond déclaré du profil (`max_validation_level`,
# orchestration R9 §6) : niveaux publiables et faits d'étapes admissibles
# (résolution R6/XSD, résolution R7/parsing, résolution R8/dispatch). Relation
# explicite, sans ordre lexical ni rang ordinal des enums. Le plafond interdit
# les étapes aval ; il n'efface pas la détection réellement effectuée (un
# profil plafonné NOT_STARTED publie DETECTION_ONLY lorsque la détection a eu
# lieu) et n'impose jamais d'atteindre le maximum (arrêts anticipés légitimes).
_CEILING_CAPABILITIES = {
    ValidationLevel.NOT_STARTED: (_LEVELS_BEFORE_XSD, False, False, False),
    ValidationLevel.DETECTION_ONLY: (_LEVELS_BEFORE_XSD, False, False, False),
    ValidationLevel.XSD_ONLY: (_LEVELS_BEFORE_XSD | {ValidationLevel.XSD_ONLY}, True, False, False),
    ValidationLevel.PARSED: (
        _LEVELS_BEFORE_XSD | {ValidationLevel.XSD_ONLY, ValidationLevel.PARSED}, True, True, False,
    ),
    ValidationLevel.SEMANTIC_RULES: (
        _LEVELS_BEFORE_XSD | {ValidationLevel.XSD_ONLY, ValidationLevel.PARSED, ValidationLevel.SEMANTIC_RULES},
        True, True, True,
    ),
    ValidationLevel.FULL_PIPELINE: (frozenset(ValidationLevel), True, True, True),
}

# Identifiant du profil dont le libellé legacy `profil` est historiquement
# "BASE" (heuristique monoprofil V3, guide §0.6) ; les autres profils connus
# sont publiés sous leur identifiant canonique (décision R10).
LEGACY_BASE_PROFILE_ID = "AIFE_BASE_UBL_INVOICE"
LEGACY_XSD_BASENAME = "F1BASE_UBL-invoice-2.1.xsd"
LEGACY_RULESET_ID = "AIFE_BASE_INVOICE_V3_19"


class _ExecutionContext:
    """Faits validés d'une trace d'exécution (aucune valeur devinée)."""

    __slots__ = (
        "detection", "profile", "schema_resolution", "xsd_status", "xsd_used",
        "executed_rulesets", "processing_status", "compliance_status", "validation_level",
    )

    def __init__(self, **values: Any) -> None:
        for name, value in values.items():
            setattr(self, name, value)


def _basename_any(path: str) -> str:
    """Basename d'un chemin stocké, séparateurs Windows et POSIX confondus,
    sans accès au système de fichiers."""
    return re.split(r"[\\/]", path)[-1]


def _input_error_public(error: InputError) -> tuple:
    return (error.code, error.message, getattr(error, "line", None), getattr(error, "column", None))


def _xsd_error_public(error: XsdError) -> tuple:
    """Champs d'une XsdError réellement sérialisés (jamais les champs V3.1 internes)."""
    return (
        error.code, error.path, error.line, getattr(error, "column", None),
        getattr(error, "occurrences", 1), error.message, getattr(error, "recommendation", None),
    )


def _xsd_result_public(result: XsdValidationResult) -> tuple:
    return (
        bool(result.is_valid), result.xsd_used, result.document_type,
        tuple(_xsd_error_public(error) for error in result.errors),
    )


def _rule_error_public(error: RuleError) -> tuple:
    """Champs d'une RuleError réellement sérialisés, dans l'ordre d'exécution."""
    return (
        error.code, error.rule_id, error.bt, error.field_name, error.xml_tag,
        error.received_value, error.expected_value, error.message, error.recommendation,
        getattr(error, "line", None),
    )


def _is_refusal_result(result: Optional[XsdValidationResult]) -> bool:
    """Résultat de refus sans exécution XSD (gate legacy CreditNote/Unknown :
    UNSUPPORTED_DOCUMENT_TYPE, aucun schéma chargé)."""
    return result is not None and result.xsd_used is None and result.has_errors()


def _detected_level(detection: Optional[DetectionResult]) -> ValidationLevel:
    """Niveau correspondant à la détection réellement effectuée (même critère
    que l'orchestrateur R9) : DETECTION_ONLY dès qu'une syntaxe ou un type
    documentaire fiable a été observé, sinon NOT_STARTED."""
    if detection is None:
        return ValidationLevel.NOT_STARTED
    if detection.syntax is not SyntaxType.UNKNOWN or detection.document_type is not DocumentType.UNKNOWN:
        return ValidationLevel.DETECTION_ONLY
    return ValidationLevel.NOT_STARTED


def _is_technical_failure_fact(value: Any) -> bool:
    """Structure utile d'une défaillance technique conservée par l'orchestrateur
    (vérification structurelle explicite, sans importer le type R9) : étape et
    type d'exception non vides, cause en mémoire (jamais sérialisée),
    ruleset/implémentation absents ou identifiants non vides."""
    if isinstance(value, (str, bytes)):
        return False
    step = getattr(value, "step", None)
    exception_type = getattr(value, "exception_type", None)
    if not isinstance(step, str) or not step or not isinstance(exception_type, str) or not exception_type:
        return False
    if not isinstance(getattr(value, "cause", None), BaseException):
        return False
    for name in ("ruleset_id", "implementation_id"):
        if not hasattr(value, name):
            return False
        identifier = getattr(value, name)
        if identifier is not None and (not isinstance(identifier, str) or not identifier):
            return False
    return True


def _stable_plan(executable_rulesets: tuple) -> tuple:
    """Plan d'exécution normalisé : déduplication stable des identifiants de
    rulesets (première occurrence, ordre déclaré), identique à celle du
    dispatcher R9 ; aucun registry n'est consulté."""
    seen: set = set()
    plan: list = []
    for ruleset_id in executable_rulesets:
        if ruleset_id not in seen:
            seen.add(ruleset_id)
            plan.append(ruleset_id)
    return tuple(plan)


def _validate_execution_context(
    trace: Any,
    *,
    input_error: Optional[InputError],
    xsd_result: Optional[XsdValidationResult],
    rules_result: Optional[RulesValidationResult],
    xsd_used_arg: Optional[str],
) -> _ExecutionContext:
    """Valide la trace et sa cohérence avec les arguments à publier avant toute
    construction d'entrée, toute projection et toute écriture. Contrôle de
    cohérence en mémoire sur les données disponibles : il ne rejoue pas le
    pipeline et ne prouve pas qu'un appelant a réellement exécuté ce qu'il
    déclare (une trace falsifiée mais cohérente n'est pas détectable ici).
    Aucune donnée n'est mutée ni corrigée. `legacy_xsd_used` et `error_count`
    sont dérivés des arguments par les mêmes prédicats que le rapport legacy.

    Codes stables (ValueError) :
    EXECUTION_TRACE_INVALID (attributs absents), EXECUTION_TRACE_INCOMPLETE
    (statut manquant), EXECUTION_TRACE_STATUS_INVALID (valeur hors enum/type),
    VALIDATION_LEVEL_INCONSISTENT (plafond déclaré vs niveau/faits, niveau vs
    étapes), INPUT_ERROR_INCONSISTENT, XSD_STATUS_INCONSISTENT,
    XSD_USED_INCONSISTENT, XSD_USED_NOT_BASENAME, XSD_RESULT_INCONSISTENT,
    XSD_RESULT_NOT_PUBLISHED, PROFILE_MISSING, SCHEMA_RESOLUTION_INCONSISTENT,
    XSD_RESOLUTION_INCONSISTENT, RULESET_WITHOUT_XSD, RULE_RESULT_INCONSISTENT,
    RULE_ERRORS_INCONSISTENT, PARSER_INCONSISTENT (structure de la résolution
    R7 et faits R7/binding),
    RULESET_RESOLUTION_INCONSISTENT (invariants structurels R8),
    RULESET_PLAN_INCONSISTENT (rulesets achevés vs plan exécutable),
    TECHNICAL_FAILURE_INCONSISTENT, COMPLIANCE_INCONSISTENT,
    REJECTION_WITHOUT_ERROR_ENTRY, INPUT_REJECTED_INCONSISTENT,
    UNKNOWN_PROFILE_INCONSISTENT, UNSUPPORTED_PROFILE_INCONSISTENT."""
    for name in _TRACE_ATTRIBUTES:
        if not hasattr(trace, name):
            raise ValueError("EXECUTION_TRACE_INVALID")
    for name in ("processing_status", "compliance_status", "validation_level", "xsd_status"):
        if getattr(trace, name) is None:
            raise ValueError("EXECUTION_TRACE_INCOMPLETE")

    # ---- Types et enums -------------------------------------------------
    processing = trace.processing_status
    compliance = trace.compliance_status
    level = trace.validation_level
    xsd_status = trace.xsd_status
    if not isinstance(processing, ProcessingStatus) or not isinstance(compliance, ComplianceStatus):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    if not isinstance(level, ValidationLevel) or not isinstance(xsd_status, XsdStatus):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    detection = trace.detection
    if detection is not None:
        if not isinstance(detection, DetectionResult):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        if (
            not isinstance(detection.container_format, ContainerFormat)
            or not isinstance(detection.syntax, SyntaxType)
            or not isinstance(detection.syntax_version, SyntaxVersion)
            or not isinstance(detection.document_type, DocumentType)
        ):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    profile = trace.profile
    if profile is not None and not isinstance(profile, ProfileDefinition):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    schema_resolution = trace.schema_resolution
    if schema_resolution is not None and not isinstance(schema_resolution, SchemaResolution):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    trace_input_error = trace.input_error
    if trace_input_error is not None and not isinstance(trace_input_error, InputError):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    if input_error is not None and not isinstance(input_error, InputError):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    trace_xsd_result = trace.xsd_result
    for candidate in (trace_xsd_result, xsd_result):
        if candidate is None:
            continue
        if not isinstance(candidate, XsdValidationResult):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        if candidate.xsd_used is not None and not isinstance(candidate.xsd_used, str):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        if not all(isinstance(error, XsdError) for error in candidate.errors):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    rule_result = trace.rule_result
    executed: tuple = ()
    traced_rule_errors: tuple = ()
    if rule_result is not None:
        if not isinstance(rule_result, RuleValidationResult):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        for ruleset_id in rule_result.executed_rulesets:
            if not isinstance(ruleset_id, str) or not ruleset_id:
                raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        if not all(isinstance(error, RuleError) for error in rule_result.errors):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        executed = rule_result.executed_rulesets
        traced_rule_errors = tuple(_rule_error_public(error) for error in rule_result.errors)
    if rules_result is not None:
        if not isinstance(rules_result, RulesValidationResult):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        if not all(isinstance(error, RuleError) for error in rules_result.errors):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    xsd_used = trace.xsd_used
    if xsd_used is not None and not isinstance(xsd_used, str):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    if xsd_used_arg is not None and not isinstance(xsd_used_arg, str):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    # Faits de parser (R7 / binding), de résolution R8 et de défaillance technique.
    parser_resolution = trace.parser_resolution
    if parser_resolution is not None:
        if (
            not isinstance(parser_resolution, ParserResolution)
            or not isinstance(parser_resolution.supported, bool)
            or (parser_resolution.parser_id is not None
                and (not isinstance(parser_resolution.parser_id, str) or not parser_resolution.parser_id))
            or (parser_resolution.reason is not None
                and not isinstance(parser_resolution.reason, ResolutionReason))
        ):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    parser_used = trace.parser_used
    model_type = trace.model_type
    for identifier in (parser_used, model_type):
        if identifier is not None and (not isinstance(identifier, str) or not identifier):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    ruleset_resolution = trace.ruleset_resolution
    if ruleset_resolution is not None:
        if (
            not isinstance(ruleset_resolution, RulesetResolution)
            or not isinstance(ruleset_resolution.supported, bool)
            or (ruleset_resolution.reason is not None
                and not isinstance(ruleset_resolution.reason, ResolutionReason))
        ):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        for ruleset_id in ruleset_resolution.declared_rulesets + ruleset_resolution.executable_rulesets:
            if not isinstance(ruleset_id, str) or not ruleset_id:
                raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
    technical_failure = trace.technical_failure
    if technical_failure is not None and not _is_technical_failure_fact(technical_failure):
        raise ValueError("EXECUTION_TRACE_STATUS_INVALID")

    # ---- Plafond déclaré du profil vs niveau annoncé et faits enregistrés ----
    # Le plafond interdit les étapes aval (relation explicite de capacités) ;
    # il n'impose pas d'atteindre le maximum et n'efface pas la détection.
    if profile is not None:
        ceiling = profile.max_validation_level
        if not isinstance(ceiling, ValidationLevel):
            raise ValueError("EXECUTION_TRACE_STATUS_INVALID")
        allowed_levels, schema_allowed, parser_allowed, rulesets_allowed = _CEILING_CAPABILITIES[ceiling]
        if level not in allowed_levels:
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
        if not schema_allowed and (
            schema_resolution is not None or xsd_status is not XsdStatus.NOT_RUN
            or trace_xsd_result is not None or technical_failure is not None
        ):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
        if not parser_allowed and (
            parser_resolution is not None or parser_used is not None or model_type is not None
        ):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
        if not rulesets_allowed and (ruleset_resolution is not None or rule_result is not None):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")

    # Valeurs dérivées des arguments, identiques à celles du rapport legacy.
    legacy_xsd_used = xsd_used_arg or (xsd_result.xsd_used if xsd_result is not None else None)
    error_count = 1 if input_error is not None else 0
    if xsd_result is not None and xsd_result.has_errors():
        error_count += len(xsd_result.errors)
    if rules_result is not None and rules_result.has_errors():
        error_count += len(rules_result.errors)

    # ---- Erreur d'entrée / refus : mêmes valeurs publiques des deux côtés ---
    if (input_error is None) != (trace_input_error is None):
        raise ValueError("INPUT_ERROR_INCONSISTENT")
    if input_error is not None and _input_error_public(input_error) != _input_error_public(trace_input_error):
        raise ValueError("INPUT_ERROR_INCONSISTENT")

    # ---- XSD : statut, basename, résultat de la trace et argument publié ---
    # Cohérence xsd_status / xsd_used (contrat §8) et avec la clé legacy : un
    # XSD seulement résolu n'est jamais annoncé exécuté ; basename sûr.
    if (xsd_status is XsdStatus.NOT_RUN) != (xsd_used is None):
        raise ValueError("XSD_STATUS_INCONSISTENT")
    if xsd_used != legacy_xsd_used:
        raise ValueError("XSD_USED_INCONSISTENT")
    if xsd_used is not None and (
        not xsd_used or "/" in xsd_used or "\\" in xsd_used or os.path.basename(xsd_used) != xsd_used
    ):
        raise ValueError("XSD_USED_NOT_BASENAME")
    if xsd_result is not None:
        # Un argument publié doit être une copie fidèle du résultat de la trace
        # (contenu, pas identité) ; un kwarg ne masque jamais une contradiction.
        if trace_xsd_result is None or _xsd_result_public(xsd_result) != _xsd_result_public(trace_xsd_result):
            raise ValueError("XSD_RESULT_INCONSISTENT")
    if xsd_status is XsdStatus.NOT_RUN:
        # Sans exécution : aucun résultat, ou le seul refus sans schéma chargé.
        if trace_xsd_result is not None and not _is_refusal_result(trace_xsd_result):
            raise ValueError("XSD_RESULT_INCONSISTENT")
    else:
        if trace_xsd_result is None or trace_xsd_result.xsd_used != xsd_used:
            raise ValueError("XSD_RESULT_INCONSISTENT")
        if xsd_status is XsdStatus.PASSED and (not trace_xsd_result.is_valid or trace_xsd_result.errors):
            raise ValueError("XSD_RESULT_INCONSISTENT")
        if xsd_status is XsdStatus.FAILED:
            if trace_xsd_result.is_valid or not trace_xsd_result.errors:
                raise ValueError("XSD_RESULT_INCONSISTENT")
            if xsd_result is None:
                # Les erreurs XSD réelles doivent figurer dans les arguments
                # publiés ; un refus arbitraire ne les remplace pas.
                raise ValueError("XSD_RESULT_NOT_PUBLISHED")

    # ---- Profil et résolution R6 vs exécution XSD ----------------------------
    if xsd_status is not XsdStatus.NOT_RUN and profile is None:
        raise ValueError("PROFILE_MISSING")
    if schema_resolution is not None and schema_resolution.supported is True:
        # Une résolution acceptée doit être complète et cohérente avec le profil
        # retenu (jamais un repli silencieux sur la version observée).
        if (
            not schema_resolution.schema_ref or not schema_resolution.xsd_path
            or not isinstance(schema_resolution.syntax_version, SyntaxVersion)
            or schema_resolution.syntax_version is SyntaxVersion.UNKNOWN
            or profile is None
            or profile.schema_ref != schema_resolution.schema_ref
            or profile.syntax_version is not schema_resolution.syntax_version
        ):
            raise ValueError("SCHEMA_RESOLUTION_INCONSISTENT")
    if xsd_status is not XsdStatus.NOT_RUN:
        # Le XSD annoncé exécuté est celui sélectionné par R6 (cohérence
        # nominale des basenames, sans relecture du schéma ni nouveau hash).
        if (
            schema_resolution is None or schema_resolution.supported is not True
            or not schema_resolution.xsd_path
            or _basename_any(schema_resolution.xsd_path) != xsd_used
        ):
            raise ValueError("XSD_RESOLUTION_INCONSISTENT")

    # ---- Règles : rulesets achevés et erreurs publiées = erreurs de la trace --
    if executed and xsd_status is not XsdStatus.PASSED:
        raise ValueError("RULESET_WITHOUT_XSD")
    if traced_rule_errors and not executed:
        raise ValueError("RULE_RESULT_INCONSISTENT")
    published_rule_errors = (
        tuple(_rule_error_public(error) for error in rules_result.errors) if rules_result is not None else ()
    )
    if published_rule_errors != traced_rule_errors:
        raise ValueError("RULE_ERRORS_INCONSISTENT")

    # ---- Parser : résolution R7, binding achevé, modèle (faits R9) -----------
    # R7 n'a lieu qu'après XSD réussi. Structure de la résolution (invariants
    # R7) : supportée ⇒ identifiant non vide et raison OK ; refusée ⇒ aucun
    # identifiant et raison typée, non-None, différente de OK. `parser_used`
    # n'est renseigné qu'après un binding achevé, pour l'identifiant résolu ;
    # une résolution supportée ne prouve pas que le binding a terminé (binding
    # absent → UNSUPPORTED_PROFILE, exception → TECHNICAL_FAILURE) ;
    # `model_type` peut rester None après un binding ayant retourné None (refus
    # R8 ensuite) ; aucune résolution R8 ni dispatch sans parsing achevé.
    if parser_resolution is not None:
        if xsd_status is not XsdStatus.PASSED:
            raise ValueError("PARSER_INCONSISTENT")
        if parser_resolution.supported is True:
            if not parser_resolution.parser_id or parser_resolution.reason is not ResolutionReason.OK:
                raise ValueError("PARSER_INCONSISTENT")
            if parser_used is None and processing not in (
                ProcessingStatus.UNSUPPORTED_PROFILE, ProcessingStatus.TECHNICAL_FAILURE,
            ):
                raise ValueError("PARSER_INCONSISTENT")
        else:
            if (
                parser_resolution.parser_id is not None
                or not isinstance(parser_resolution.reason, ResolutionReason)
                or parser_resolution.reason is ResolutionReason.OK
            ):
                raise ValueError("PARSER_INCONSISTENT")
            if processing is not ProcessingStatus.UNSUPPORTED_PROFILE:
                raise ValueError("PARSER_INCONSISTENT")
    if parser_used is not None:
        if (
            parser_resolution is None or parser_resolution.supported is not True
            or parser_used != parser_resolution.parser_id
        ):
            raise ValueError("PARSER_INCONSISTENT")
    elif model_type is not None or ruleset_resolution is not None or rule_result is not None:
        raise ValueError("PARSER_INCONSISTENT")

    # ---- Rulesets : invariants R8 et rulesets achevés vs plan exécutable -----
    # Résolution typée : supported ⇔ plan non vide ⇔ reason OK ; plan ⊆
    # déclarés. Déduplication stable identique au dispatcher. Conclusion
    # complète : rulesets achevés = plan normalisé ; panne partielle : préfixe
    # strict du plan (conservation atomique, résultat partiel éventuellement
    # vide) ; aucun dispatch après un refus R8 ; une résolution supportée suivie
    # d'un traitement COMPLETED implique un dispatch conclu.
    plan: tuple = ()
    if ruleset_resolution is not None:
        if ruleset_resolution.supported != bool(ruleset_resolution.executable_rulesets):
            raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
        if ruleset_resolution.supported:
            if ruleset_resolution.reason is not ResolutionReason.OK or not all(
                ruleset_id in ruleset_resolution.declared_rulesets
                for ruleset_id in ruleset_resolution.executable_rulesets
            ):
                raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
            plan = _stable_plan(ruleset_resolution.executable_rulesets)
        elif ruleset_resolution.reason is None or ruleset_resolution.reason is ResolutionReason.OK:
            raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
    if rule_result is not None:
        if ruleset_resolution is None or not ruleset_resolution.supported:
            raise ValueError("RULESET_PLAN_INCONSISTENT")
        if processing is ProcessingStatus.TECHNICAL_FAILURE:
            if len(executed) >= len(plan) or executed != plan[:len(executed)]:
                raise ValueError("RULESET_PLAN_INCONSISTENT")
        elif executed != plan:
            raise ValueError("RULESET_PLAN_INCONSISTENT")
    elif (
        ruleset_resolution is not None and ruleset_resolution.supported
        and processing is ProcessingStatus.COMPLETED
    ):
        raise ValueError("RULESET_PLAN_INCONSISTENT")

    # ---- Défaillance technique : fait présent, structuré, accordé au statut --
    # Le fait technique (cause en mémoire, jamais sérialisée) accompagne tout
    # TECHNICAL_FAILURE avec son erreur publique (code legacy IRR_TYPE admis
    # pour le message parser historique) et n'existe pour aucun autre statut.
    # Avec un résultat partiel du dispatcher, le ruleset en panne est le
    # premier ruleset du plan non achevé.
    if processing is ProcessingStatus.TECHNICAL_FAILURE:
        if technical_failure is None or trace_input_error is None:
            raise ValueError("TECHNICAL_FAILURE_INCONSISTENT")
        if rule_result is not None and technical_failure.ruleset_id != plan[len(executed)]:
            raise ValueError("TECHNICAL_FAILURE_INCONSISTENT")
    elif technical_failure is not None:
        raise ValueError("TECHNICAL_FAILURE_INCONSISTENT")

    # ---- Conformité / statut / entrées d'erreur -----------------------------
    if compliance is ComplianceStatus.COMPLIANT:
        if (
            processing is not ProcessingStatus.COMPLETED or not executed
            or traced_rule_errors or error_count != 0
        ):
            raise ValueError("COMPLIANCE_INCONSISTENT")
    elif compliance is ComplianceStatus.NON_COMPLIANT:
        if processing is not ProcessingStatus.COMPLETED or error_count == 0:
            raise ValueError("COMPLIANCE_INCONSISTENT")
        if executed:
            if not traced_rule_errors:
                raise ValueError("COMPLIANCE_INCONSISTENT")
        elif xsd_status is not XsdStatus.FAILED:
            raise ValueError("COMPLIANCE_INCONSISTENT")
    if processing is not ProcessingStatus.COMPLETED and compliance is not ComplianceStatus.NOT_EVALUATED:
        raise ValueError("COMPLIANCE_INCONSISTENT")
    if xsd_status is XsdStatus.FAILED and compliance is not ComplianceStatus.NON_COMPLIANT:
        raise ValueError("COMPLIANCE_INCONSISTENT")
    if compliance is not ComplianceStatus.COMPLIANT and error_count == 0:
        # Invariant legacy conservé : un rapport REJETEE/251 porte au moins
        # une entrée d'erreur (raison stable) ; jamais 250 par simple absence
        # d'erreur lorsque la conformité n'a pas été évaluée.
        raise ValueError("REJECTION_WITHOUT_ERROR_ENTRY")

    # ---- Statut de traitement vs profil, détection, refus ------------------
    if processing is ProcessingStatus.INPUT_REJECTED and (
        detection is not None or profile is not None or schema_resolution is not None
        or xsd_status is not XsdStatus.NOT_RUN or trace_xsd_result is not None
        or rule_result is not None or level is not ValidationLevel.NOT_STARTED
        or trace_input_error is None
    ):
        raise ValueError("INPUT_REJECTED_INCONSISTENT")
    if processing is ProcessingStatus.UNKNOWN_PROFILE and (
        profile is not None or xsd_status is not XsdStatus.NOT_RUN or rule_result is not None
        or (trace_input_error is None and not _is_refusal_result(trace_xsd_result))
    ):
        raise ValueError("UNKNOWN_PROFILE_INCONSISTENT")
    if processing is ProcessingStatus.UNSUPPORTED_PROFILE:
        # Refus métier cohérent avec la résolution enregistrée au stade atteint :
        # avant XSD → refus R6 (résolution présente, non acceptée) ; après XSD
        # réussi sans parsing → R7 a rendu une résolution (refusée ou binding
        # absent) ; après parsing → refus R8 enregistré. R6/R7 restent
        # légitimement supportés lors d'un refus ultérieur.
        if (
            profile is None or rule_result is not None or trace_input_error is None
            or xsd_status is XsdStatus.FAILED
        ):
            raise ValueError("UNSUPPORTED_PROFILE_INCONSISTENT")
        if xsd_status is XsdStatus.NOT_RUN:
            if schema_resolution is None or schema_resolution.supported is True:
                raise ValueError("UNSUPPORTED_PROFILE_INCONSISTENT")
        elif parser_used is None:
            if parser_resolution is None or ruleset_resolution is not None:
                raise ValueError("UNSUPPORTED_PROFILE_INCONSISTENT")
        elif ruleset_resolution is None or ruleset_resolution.supported is True:
            raise ValueError("UNSUPPORTED_PROFILE_INCONSISTENT")
    if processing is ProcessingStatus.COMPLETED:
        if compliance is ComplianceStatus.NOT_EVALUATED:
            if trace_input_error is None and not _is_refusal_result(trace_xsd_result):
                raise ValueError("COMPLIANCE_INCONSISTENT")
            if trace_input_error is not None:
                # Seul traitement COMPLETED non évalué portant une erreur de
                # refus : l'arrêt au plafond déclaré du profil. Le plafond est
                # alors le stade réellement atteint (avant XSD : plafond avant
                # XSD, la détection effectuée restant publiée).
                if profile is None:
                    raise ValueError("PROFILE_MISSING")
                ceiling = profile.max_validation_level
                stopped_at_ceiling = (
                    ceiling in _LEVELS_BEFORE_XSD if level in _LEVELS_BEFORE_XSD else ceiling is level
                )
                if not stopped_at_ceiling:
                    raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
        elif trace_input_error is not None:
            raise ValueError("COMPLIANCE_INCONSISTENT")

    # ---- Niveau réellement atteint vs étapes réellement exécutées ----------
    # Avant XSD : niveau de la détection réellement effectuée ; XSD_ONLY : XSD
    # exécuté, aucun parsing achevé ; PARSED et au-delà : parsing achevé.
    if level in _LEVELS_BEFORE_XSD:
        if (
            xsd_status is not XsdStatus.NOT_RUN or rule_result is not None
            or level is not _detected_level(detection)
        ):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
    elif level is ValidationLevel.XSD_ONLY:
        if xsd_status is XsdStatus.NOT_RUN or executed or parser_used is not None:
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
    elif level is ValidationLevel.PARSED:
        # Rulesets achevés à ce niveau uniquement pour une panne partielle
        # du dispatcher (conservation atomique par ruleset).
        if (
            xsd_status is not XsdStatus.PASSED or parser_used is None
            or (executed and processing is not ProcessingStatus.TECHNICAL_FAILURE)
        ):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
    else:
        if (
            xsd_status is not XsdStatus.PASSED or parser_used is None or not executed
            or processing is not ProcessingStatus.COMPLETED
            or compliance is ComplianceStatus.NOT_EVALUATED
            or profile is None
            or (level is ValidationLevel.FULL_PIPELINE) != (profile.max_validation_level is ValidationLevel.FULL_PIPELINE)
        ):
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
    if parser_used is not None and level not in _LEVELS_AFTER_PARSE:
        raise ValueError("VALIDATION_LEVEL_INCONSISTENT")
    if compliance is not ComplianceStatus.NOT_EVALUATED:
        expected_levels = _LEVELS_WITH_RULES if executed else frozenset({ValidationLevel.XSD_ONLY})
        if level not in expected_levels:
            raise ValueError("VALIDATION_LEVEL_INCONSISTENT")

    return _ExecutionContext(
        detection=detection, profile=profile, schema_resolution=schema_resolution,
        xsd_status=xsd_status, xsd_used=xsd_used, executed_rulesets=executed,
        processing_status=processing, compliance_status=compliance, validation_level=level,
    )


def _published_syntax_version(context: _ExecutionContext) -> Optional[str]:
    """Version publiée : version résolue par R6 lorsque la résolution réelle est
    acceptée (sa cohérence avec le profil retenu a été validée en amont, sans
    repli silencieux) ; sinon version observée par la détection (UNKNOWN
    inclus) ; null sans détection ni résolution. Une résolution refusée, une
    cible simplement demandée ou un nom de fichier ne remplacent jamais UNKNOWN.
    Une version observée connue et différente de la version résolue est une
    contradiction (SYNTAX_VERSION_INCONSISTENT). Ce champ n'affirme ni une
    détection R5 ni une exécution XSD (`xsd_status`/`xsd_used` font foi)."""
    detection = context.detection
    schema = context.schema_resolution
    if schema is not None and schema.supported is True:
        resolved = schema.syntax_version
        if (
            detection is not None
            and detection.syntax_version is not SyntaxVersion.UNKNOWN
            and detection.syntax_version is not resolved
        ):
            raise ValueError("SYNTAX_VERSION_INCONSISTENT")
        return resolved.value
    if detection is None:
        return None
    return detection.syntax_version.value


def _legacy_profile_label(context: _ExecutionContext, legacy_profil: str) -> str:
    """Libellé legacy `profil` avec contexte (décision R10) : chemins historiques
    conservés (BASE pour le service AIFE BASE, INCONNU/UNSUPPORTED des gates
    legacy et des entrées rejetées) ; UNSUPPORTED_PROFILE → "UNSUPPORTED" ;
    unknown sans profil → "INCONNU" ; profil connu non AIFE → son identifiant
    canonique (aucun BASE déduit d'un XSD ou d'un ruleset)."""
    processing = context.processing_status
    profile = context.profile
    if processing is ProcessingStatus.INPUT_REJECTED:
        return "INCONNU"
    if processing is ProcessingStatus.UNKNOWN_PROFILE:
        if legacy_profil == "BASE":
            raise ValueError("PROFILE_LABEL_INCONSISTENT")
        return legacy_profil
    if processing is ProcessingStatus.UNSUPPORTED_PROFILE:
        return "UNSUPPORTED"
    if profile is None:
        return "INCONNU"
    if profile.profile_id == LEGACY_BASE_PROFILE_ID:
        return legacy_profil
    return profile.profile_id


def _sources_from_execution(context: _ExecutionContext) -> dict:
    """`sources_validation` fondé sur les artefacts réellement exécutés :
    {} sans artefact ; XSD exécuté → libellé V3 pour le XSD historique, sinon
    son basename réel (aucune attribution AIFE) ; bundle historique seul achevé →
    libellés documentaires V3 ; autres rulesets achevés → libellé technique des
    identifiants exécutés, sans `norme_semantique` (référence documentaire,
    jamais une exécution Schematron)."""
    sources: dict = {}
    if context.xsd_status is not XsdStatus.NOT_RUN:
        sources["xsd"] = (
            SOURCES_VALIDATION["xsd"] if context.xsd_used == LEGACY_XSD_BASENAME else context.xsd_used
        )
    executed = context.executed_rulesets
    if executed:
        if executed == (LEGACY_RULESET_ID,):
            sources["regles_metier"] = SOURCES_VALIDATION["regles_metier"]
            sources["norme_semantique"] = SOURCES_VALIDATION["norme_semantique"]
        else:
            sources["regles_metier"] = "Rulesets exécutés : " + ", ".join(executed)
    return sources


def _multiprofile_metadata(context: _ExecutionContext) -> dict:
    """Projection JSON des faits réellement exécutés portés par la trace.

    Nullabilité par chemin : `container_format`/`syntax` valent null sans
    détection (entrée rejetée) ; `syntax_version` selon `_published_syntax_version` ;
    `profile_id`/`profile_status`/`max_validation_level` valent null sans profil
    retenu (le profil retenu peut provenir d'une cible explicite : ce n'est pas
    une preuve de profil détecté) ; `ruleset_used` est toujours une liste (vide
    si aucun ruleset achevé).
    """
    detection = context.detection
    profile = context.profile
    return {
        "container_format":     detection.container_format.value if detection is not None else None,
        "syntax":               detection.syntax.value if detection is not None else None,
        "syntax_version":       _published_syntax_version(context),
        "profile_id":           profile.profile_id if profile is not None else None,
        "profile_status":       profile.profile_status.value if profile is not None else None,
        "max_validation_level": profile.max_validation_level.value if profile is not None else None,
        "validation_level":     context.validation_level.value,
        "xsd_status":           context.xsd_status.value,
        "ruleset_used":         list(context.executed_rulesets),
        "processing_status":    context.processing_status.value,
        "compliance_status":    context.compliance_status.value,
    }


STATUS_ACCEPTED       = 250
STATUS_REJECTED       = 251
STATUS_ACCEPTED_LABEL = "ACCEPTEE"
STATUS_REJECTED_LABEL = "REJETEE"

SOURCES_VALIDATION = {
    "xsd":              "F1BASE_UBL-invoice-2.1.xsd (specifications AIFE v3.1)",
    "regles_metier":    "Annexe 7 — Regles de gestion V1.8 (AIFE v3.1)",
    "norme_semantique": "EN16931-1 (CEN, 2017)"
}


def generate_report(
    invoice_id:      Optional[str],
    format_detected: Optional[str],
    input_error:     Optional[InputError]            = None,
    xsd_result:      Optional[XsdValidationResult]  = None,
    rules_result:    Optional[RulesValidationResult] = None,
    anomaly_score:   Optional[float]                 = None,
    output_dir:      str                             = "reports/json",
    document_type:   Optional[str]                  = None,
    xsd_used:        Optional[str]                  = None,
    *,
    execution_trace: Optional[Any]                  = None,
    settings:        Optional[Settings]             = None,
) -> dict:
    """Génère le rapport JSON legacy et, lorsque `execution_trace` (contexte
    d'exécution réel de l'orchestrateur, keyword-only, optionnel) est fourni,
    y ajoute les métadonnées multiprofils additives (`MULTIPROFILE_KEYS`) après
    les clés legacy. Les paramètres existants et le contrat V3 sont inchangés ;
    sans contexte, le rapport reste strictement V3."""
    # --- Contexte d'exécution réel (R10) : validé avant toute construction ---
    # Une trace ou des arguments invalides/contradictoires sont refusés ici
    # (ValueError à code stable), avant les entrées d'erreur et l'écriture.
    _context = None
    if execution_trace is not None:
        _context = _validate_execution_context(
            execution_trace,
            input_error=input_error, xsd_result=xsd_result, rules_result=rules_result,
            xsd_used_arg=xsd_used,
        )

    all_errors = []

    # Erreur Input Handler
    if input_error is not None:
        all_errors.append({
            "niveau":         "CONTROLE ENTREE",
            "code":           input_error.code,
            "regle":          input_error.code,
            "ligne":          getattr(input_error, "line", None),
            "colonne":        getattr(input_error, "column", None),
            "message":        input_error.message,
            "recommandation": _get_input_recommendation(input_error.code),
        })

    # Erreurs XSD
    _xsd_pairs = []
    if xsd_result is not None and xsd_result.has_errors():
        _xsd_name = (
            xsd_used
            or (xsd_result.xsd_used if xsd_result.xsd_used else
                "F1BASE_UBL-invoice-2.1.xsd")
        )
        for err in xsd_result.errors:
            _xsd_pairs.append(({
                "niveau": (
                    "DETECTION FORMAT"
                    if err.code == "UNSUPPORTED_DOCUMENT_TYPE"
                    else "SYNTAXIQUE XSD"
                ),
                "code":           err.code,
                "regle":          err.code,
                "chemin":         err.path,
                "ligne":          err.line,
                "colonne":        getattr(err, "column", None),
                "occurrences":    getattr(err, "occurrences", 1),
                "message":        (
                    re.sub(
                        r"[ \t]*\r?\n(?:[ \t]*\r?\n)*[ \t]*",
                        " ",
                        err.message,
                    )
                    if err.code == "IRR_SYNTAX"
                    and isinstance(err.message, str)
                    else err.message
                ),
                "recommandation": (
                    "Transmettre un document UBL de type Invoice ou utiliser "
                    "une version du validateur compatible avec CreditNote."
                    if err.code == "UNSUPPORTED_DOCUMENT_TYPE"
                    else (
                        getattr(err, "recommendation", None)
                        or f"Corriger la structure XML selon le schéma "
                           f"{_xsd_name} (AIFE v3.1)."
                    )
                ),
            }, err))

    # X1 (guide X1-D) : champs additifs, uniquement avec l'indicateur principal
    # actif et un contexte d'exécution réel ; sinon entrées V3 Core inchangées.
    _x1_extras: dict = {}
    _settings = DEFAULT_SETTINGS if settings is None else settings
    if _xsd_pairs and _context is not None and _settings.xsd_advanced_enabled:
        from pipeline.xsd_advanced import X1Context, enrich_xsd_entries
        _schema_resolution = getattr(execution_trace, "schema_resolution", None)
        _detection = getattr(execution_trace, "detection", None)
        _profile = getattr(execution_trace, "profile", None)
        _x1_context = X1Context(
            profile_id=_profile.profile_id if _profile is not None else None,
            document_type=(document_type or xsd_result.document_type),
            syntax=(_detection.syntax.value if _detection is not None else None),
            xsd_used=(xsd_used or xsd_result.xsd_used),
            xsd_path=(_schema_resolution.xsd_path if _schema_resolution is not None else None),
        )
        _x1_entries, _x1_extras = enrich_xsd_entries(_xsd_pairs, _x1_context, _settings)
        all_errors.extend(_x1_entries)
    else:
        all_errors.extend(entry for entry, _err in _xsd_pairs)

    # Erreurs métier — ligne maintenant lue depuis err.line
    if rules_result is not None and rules_result.has_errors():
        for err in rules_result.errors:
            error_entry = {
                "niveau":         "REGLE METIER",
                "code":           err.code,
                "regle":          err.rule_id,
                "champ_bt":       err.bt,
                "nom_champ":      err.field_name,
                "balise_xml":     err.xml_tag,
                "valeur_recue":   err.received_value,
                "ligne":          getattr(err, "line", None),  # ← corrigé
                "colonne":        None,
                "message":        err.message,
                "recommandation": err.recommendation,
            }
            if err.expected_value is not None:
                error_entry["valeur_attendue"] = err.expected_value
            all_errors.append(error_entry)

    is_valid     = len(all_errors) == 0
    status_code  = STATUS_ACCEPTED if is_valid else STATUS_REJECTED
    status_label = STATUS_ACCEPTED_LABEL if is_valid else STATUS_REJECTED_LABEL

    anomaly_interpretation = None
    if anomaly_score is not None:
        anomaly_interpretation = (
            "Valeurs statistiquement normales — aucune anomalie détectée."
            if anomaly_score >= 0
            else "Valeurs statistiquement inhabituelles — vérification recommandée."
        )

    _document_type = (
        document_type
        or (xsd_result.document_type if xsd_result else None)
        or "INCONNU"
    )
    _xsd_used_final = (
        xsd_used
        or (xsd_result.xsd_used if xsd_result else None)
    )

    # --- Profil et sources : conditionnels selon l'étape d'arrêt du pipeline ---
    # Cas 1 : arrêt avant toute validation (input_error seul, aucun XSD ni règles)
    _has_only_input_error = (
        input_error is not None
        and xsd_result is None
        and rules_result is None
    )
    # Cas 2 : document détecté mais non supporté (CreditNote, Unknown)
    _has_unsupported = (
        xsd_result is not None
        and any(e.code == "UNSUPPORTED_DOCUMENT_TYPE" for e in xsd_result.errors)
    )
    # Cas 3 : XSD en échec (IRR_SYNTAX) — le pipeline s'arrête avant parse_ubl()
    # et validate_rules() ; seule la validation XSD a réellement été exécutée.
    _has_xsd_error_only = (
        xsd_result is not None
        and xsd_result.has_errors()
        and not _has_unsupported
        and rules_result is None
    )

    # Cas 4 : XSD réellement exécuté avec succès, mais le pipeline s'arrête
    # avant validate_rules() pour une autre raison que l'échec XSD lui-même
    # (ex. exception contrôlée du parser métier après XSD valide). Signal
    # fiable : xsd_used explicitement renseigné par l'appelant — jamais
    # déduit de la seule présence d'un input_error.
    _xsd_ran_without_rules = _has_only_input_error and bool(_xsd_used_final)

    if _has_only_input_error:
        _profil  = "INCONNU"
        _sources = (
            {"xsd": SOURCES_VALIDATION["xsd"]}
            if _xsd_ran_without_rules
            else {}
        )
    elif _has_unsupported:
        _profil  = "UNSUPPORTED"
        _sources = {}
    elif _has_xsd_error_only:
        # Profil inchangé (BASE) — seule la fidélité de sources_validation
        # est corrigée ici : ne déclarer que la source réellement appliquée.
        _profil  = "BASE"
        _sources = {"xsd": SOURCES_VALIDATION["xsd"]}
    else:
        _profil  = "BASE"
        _sources = SOURCES_VALIDATION

    # --- Contexte d'exécution réel (R10) : la trace validée fait autorité ---
    _multiprofile = None
    if _context is not None:
        _multiprofile = _multiprofile_metadata(_context)
        _profil = _legacy_profile_label(_context, _profil)
        _sources = _sources_from_execution(_context)
        is_valid = _context.compliance_status is ComplianceStatus.COMPLIANT
        status_code = STATUS_ACCEPTED if is_valid else STATUS_REJECTED
        status_label = STATUS_ACCEPTED_LABEL if is_valid else STATUS_REJECTED_LABEL

    report = {
        "facture_id":              invoice_id or "INCONNU",
        "date_validation":         datetime.now().isoformat(timespec="seconds"),
        "document_type":           _document_type,
        "format_detecte":          format_detected or "INCONNU",
        "xsd_used":                _xsd_used_final,
        "profil":                  _profil,
        "statut":                  status_label,
        "code_statut":             status_code,
        "nb_erreurs":              len(all_errors),
        "erreurs":                 all_errors,
        "score_anomalie":          anomaly_score,
        "interpretation_anomalie": anomaly_interpretation,
        "sources_validation":      _sources,
    }

    # Métadonnées multiprofils additives, dérivées de la trace validée et
    # sérialisées par le même chemin unique (avant l'écriture du JSON).
    if _multiprofile is not None:
        report.update(_multiprofile)

    # R14 : mention de portée partielle, additive, uniquement pour les profils
    # dont le périmètre de règles livré est partiel et déclaré comme tel. Le
    # rapport du service historique AIFE n'est jamais concerné.
    if _context is not None:
        _scope_notice = _partial_scope_notice(_context, execution_trace)
        if _scope_notice is not None:
            report[PARTIAL_SCOPE_KEY] = _scope_notice

    # X1 : champ de rapport additionnel (cascade), seulement sous indicateur.
    report.update(_x1_extras)

    # X2 (guide X2-D.6) : champs additifs, absents lorsque l'indicateur principal est
    # désactivé. Un candidat corrigé porte en plus son lien vers l'original.
    if _context is not None and _settings.xml_correction_enabled:
        _proposals = getattr(execution_trace, "correction_proposals", None) or ()
        _link = getattr(execution_trace, "correction_link", None)
        report["corrections_proposees"] = [p.to_public_dict() for p in _proposals]
        report["corrections_appliquees"] = []
        report["xml_corrige_disponible"] = _link is not None
        report["fichier_corrige"] = _link["fichier_corrige"] if _link is not None else None
        if _link is not None:
            report["correction_run_id"] = _link["correction_run_id"]
            report["original_sha256"] = _link["original_sha256"]
            report["corrected_sha256"] = _link["corrected_sha256"]

    os.makedirs(output_dir, exist_ok=True)
    filepath = _write_report_file(output_dir, _build_filename(invoice_id, status_code), report)

    report["_filepath"] = filepath
    return report


# ============================================================
# R14 — portée partielle de la validation (clé additive `portee_validation`)
# ============================================================
# Profils dont les règles livrées ne couvrent qu'une partie de leur référentiel.
# Table fermée : profil -> libellé du référentiel. Le code 250/251 et le libellé
# de statut restent ceux du contrat existant ; cette mention empêche de lire un
# résultat positif comme une conformité intégrale.
PARTIAL_SCOPE_KEY = "portee_validation"
PARTIAL_SCOPE_PROFILES = {
    "EN16931_CORE_UBL_CREDITNOTE": "EN 16931",
    "EN16931_CORE_UBL_INVOICE": "EN 16931",       # R16-a
    "PEPPOL_BIS_UBL_INVOICE": "Peppol BIS Billing 3.0",   # R16-b
    "CII_D16B_INVOICE": "EN 16931 (CII D16B)",            # R18, lot 1
    "PEPPOL_BIS_UBL_CREDITNOTE": "Peppol BIS Billing 3.0",    # R20, lot 1
}

# R16-b — extension déclarée d'une spécification (décision BT-24 de la
# responsable). L'identifiant de spécification d'une facture Peppol peut porter
# un suffixe après le préfixe officiel : le document est reconnu, mais les
# règles propres à cette extension ne sont pas contrôlées. La mention de portée
# le dit, et le bloc de portée porte une clé dédiée, présente seulement dans ce
# cas (aucune autre clé, aucun autre rapport n'est modifié).
# Table fermée : profil -> préfixe officiel de l'identifiant de spécification
# (même valeur que le marqueur du registre des profils, assertion
# PEPPOL-EN16931-R004 ; un test en contrôle l'égalité). Le suffixe est tiré de
# la valeur réellement observée par la détection (cbc:CustomizationID, espaces
# XML normalisés comme dans l'assertion), jamais d'une valeur reconstruite.
SCOPE_EXTENSION_KEY = "extension_non_evaluee"
SPECIFICATION_PREFIXES = {
    "PEPPOL_BIS_UBL_INVOICE": "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0",
    # R20, lot 1 : l'avoir Peppol, reconnu par la même assertion R004.
    "PEPPOL_BIS_UBL_CREDITNOTE": "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0",
}
_XML_WHITESPACE_RUN = re.compile("[ \t\r\n]+")


def _declared_extension(context: "_ExecutionContext") -> Optional[dict]:
    """Extension déclarée par le document pour un profil de
    SPECIFICATION_PREFIXES : identifiant de spécification tel qu'observé et
    suffixe qui suit le préfixe officiel ; None s'il n'y en a pas."""
    profile = context.profile
    prefix = SPECIFICATION_PREFIXES.get(profile.profile_id) if profile is not None else None
    observed = getattr(context.detection, "customization_id", None)
    if prefix is None or not isinstance(observed, str):
        return None
    normalized = _XML_WHITESPACE_RUN.sub(" ", observed).strip(" ")
    if not normalized.startswith(prefix) or normalized == prefix:
        return None
    return {"identifiant_declare": observed, "suffixe": normalized[len(prefix):]}


_SCOPE_MOTIF_LABELS = {
    "CONTEXTE_ABSENT": "l'élément concerné par la règle est absent du document",
    "VALEURS_MULTIPLES": (
        "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être "
        "évaluée sans ambiguïté"
    ),
    "FUSEAU_HORAIRE_AMBIGU": (
        "une seule des deux dates porte un fuseau horaire : leur comparaison dépend du "
        "fuseau implicite et ne peut pas être évaluée sans ambiguïté"
    ),
    "VALEUR_ILLISIBLE": (
        "une valeur nécessaire au contrôle n'a pas pu être lue dans le document"
    ),
    "PRECONDITION_ABSENTE": (
        "une donnée nécessaire au contrôle est absente ou illisible dans le document"
    ),
    # R16-b — règles Peppol de la facture (rules/profiles/peppol_bis_invoice.py).
    "TEXTE_FRAGMENTE": (
        "le texte de la donnée est coupé en plusieurs morceaux par un commentaire placé à "
        "l'intérieur : la règle officielle ne peut pas être évaluée"
    ),
    # R16-b, lot 2 — montant net de ligne (PEPPOL-EN16931-R120).
    "PRECISION_DE_DIVISION": (
        "le résultat du contrôle dépend du nombre de décimales conservées pour une division qui ne "
        "tombe pas juste : la règle officielle ne peut pas être évaluée sans ambiguïté"
    ),
}


def _partial_scope_notice(context: "_ExecutionContext", execution_trace: Any) -> Optional[dict]:
    """Mention de portée partielle et décompte exact des règles pour un profil
    de PARTIAL_SCOPE_PROFILES ; None pour tout autre profil (rapport inchangé).
    Les compteurs proviennent du résumé de portée réel de la trace : aucune
    règle non exécutée n'est comptée comme évaluée."""
    profile = context.profile
    if profile is None or profile.profile_id not in PARTIAL_SCOPE_PROFILES:
        return None
    referential = PARTIAL_SCOPE_PROFILES[profile.profile_id]
    scope = getattr(execution_trace, "rule_scope", None) if context.executed_rulesets else None

    called = len(scope.called) if scope is not None else 0
    evaluated = len(scope.evaluated) if scope is not None else 0
    not_applicable = list(scope.not_applicable) if scope is not None else []
    not_evaluable = list(scope.not_evaluable) if scope is not None else []
    violated = list(scope.violated) if scope is not None else []
    violations = scope.violation_count if scope is not None else 0

    if scope is None:
        if context.xsd_status is XsdStatus.FAILED:
            mention = (
                "Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été "
                f"évaluée. La conformité à {referential} n'a pas été établie."
            )
        else:
            mention = (
                "Aucune règle métier n'a été évaluée pour ce document. "
                f"La conformité à {referential} n'a pas été établie."
            )
    elif violations:
        mention = (
            f"{violations} violation(s) détectée(s) sur les {evaluated} règle(s) évaluée(s) du "
            "périmètre actuellement pris en charge. Ce périmètre est partiel : l'absence "
            f"d'autre anomalie au regard de {referential} n'est pas établie."
        )
    else:
        mention = (
            "Contrôles réalisés avec succès sur le périmètre actuellement pris en charge "
            f"({evaluated} règle(s) évaluée(s)). La conformité complète à {referential} "
            "n'a pas été établie."
        )
    extension = _declared_extension(context)
    if extension is not None:
        mention += (
            f" Le document déclare une extension de la spécification Peppol (« {extension['suffixe']} ») : "
            "ses règles ne sont pas contrôlées."
        )
    # Avenant A4 du 20/11/2026, clause C12 : pour un document CII contrôlé (ou
    # refusé) selon un profil de STRUCTURAL_COMPATIBILITY_PROFILE_IDS, avec ou
    # sans cible, la version réelle du document n'est pas établie ;
    # `format_detecte` et `syntax_version` désignent le format de validation
    # appliqué (valeurs et clés inchangées). Profil choisi par compatibilité
    # structurelle : la mention le dit d'abord. La compatibilité n'est jamais
    # présentée comme une conformité : la mention de portée est conservée.
    detection = context.detection
    if (
        profile.profile_id in STRUCTURAL_COMPATIBILITY_PROFILE_IDS
        and detection is not None
        and detection.syntax is SyntaxType.CII
        and detection.container_format is ContainerFormat.XML
    ):
        if getattr(execution_trace, "target_provenance", None) == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY:
            mention = f"{CII_CHOSEN_BY_COMPATIBILITY_SENTENCE} {mention}"
        mention = f"{mention} {CII_VERSION_NOT_ESTABLISHED_SENTENCE}"
    notice = {
        "couverture": "PARTIELLE",
        "referentiel": referential,
        "mention": mention,
        "regles_appelees": called,
        "regles_applicables": called - len(not_applicable),
        "regles_evaluees": evaluated,
        "regles_non_evaluees": len(not_applicable) + len(not_evaluable),
        "regles_en_violation": len(violated),
        "violations": violations,
        "detail_non_evaluees": [
            {"regle": rule_id, "statut": status, "motif": motif,
             "explication": _SCOPE_MOTIF_LABELS.get(motif, "")}
            for status, entries in (("NON_APPLICABLE", not_applicable), ("NON_EVALUABLE", not_evaluable))
            for rule_id, motif in entries
        ],
    }
    if extension is not None:
        notice[SCOPE_EXTENSION_KEY] = extension
    return notice


# Nom du fichier de rapport. L'identifiant vient du document : il n'est jamais
# utilisé tel quel comme nom de fichier. Le rapport, lui, garde l'identifiant
# d'origine. Un identifiant ordinaire donne exactement le nom historique.
_FILENAME_UNSAFE = re.compile(r'[<>:"|?*\x00-\x1f\x7f]')
_FILENAME_ID_MAX = 120          # au-delà : préfixe conservé + empreinte de l'identifiant complet
_FILENAME_MAX_RANK = 9999


def _safe_filename_part(invoice_id: Optional[str]) -> str:
    """Partie du nom tirée de l'identifiant. Règles historiques conservées
    (« / » → « - », espace → « _ ») ; en plus : « \\ » → « - », caractères
    interdits dans un nom de fichier Windows et caractères de contrôle → « _ ».
    Le résultat ne contient donc aucun séparateur de chemin : entouré de
    « rapport_ » et de « .json », il ne peut être ni « . », ni « .. », ni un nom
    de périphérique réservé, ni se terminer par un point ou une espace."""
    raw = invoice_id or "INCONNU"
    safe = raw.replace("/", "-").replace("\\", "-").replace(" ", "_")
    safe = _FILENAME_UNSAFE.sub("_", safe)
    if len(safe) > _FILENAME_ID_MAX:
        digest = hashlib.sha256(raw.encode("utf-8", "surrogatepass")).hexdigest()[:12]
        safe = f"{safe[:_FILENAME_ID_MAX - 13]}_{digest}"
    return safe


def _build_filename(invoice_id: Optional[str], status_code: int) -> str:
    safe_id   = _safe_filename_part(invoice_id)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return f"rapport_{safe_id}_{status_code}_{timestamp}.json"


def _write_report_file(output_dir: str, filename: str, report: dict) -> str:
    """Écrit le rapport dans `output_dir`, sans jamais écraser un fichier
    existant : si le nom est déjà pris (même identifiant assaini, même seconde),
    un rang est ajouté avant l'extension (_2, _3, …), le premier rapport gardant
    le nom historique. Le fichier est toujours créé directement dans le dossier
    de sortie."""
    if os.path.basename(filename) != filename or filename in (".", ".."):
        raise ValueError("REPORT_FILENAME_UNSAFE")
    stem, extension = os.path.splitext(filename)
    for rank in range(1, _FILENAME_MAX_RANK + 1):
        name = filename if rank == 1 else f"{stem}_{rank}{extension}"
        filepath = os.path.join(output_dir, name)
        try:
            with open(filepath, "x", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
        except FileExistsError:
            continue
        return filepath
    raise OSError("REPORT_FILENAME_EXHAUSTED")


def _get_input_recommendation(code: str) -> str:
    return {
        # --- Codes historiques — conservés pour rétrocompatibilité ---
        "IRR_VIDE":             "Vérifier que le fichier existe et n'est pas vide.",
        "IRR_TAILLE":           "Réduire la taille du fichier en dessous de 120 Mo.",
        "IRR_TYPE": (
            "Vérifier que le fichier est bien encodé en UTF-8 "
            "et que l'extension est .xml ou .pdf."
        ),
        # --- Nouveaux codes XML ---
        "IRR_EMPTY_FILE": (
            "Vérifier que l'export XML a été généré correctement, "
            "puis transmettre un fichier contenant une facture UBL valide."
        ),
        "IRR_XML_MALFORMED": (
            "Corriger le document XML conformément au message indiqué, "
            "puis vérifier sa syntaxe et supprimer toute construction XML "
            "signalée comme non autorisée."
        ),
        "IRR_XML_INVALID_CHAR": (
            "Vérifier la zone indiquée dans le message, "
            "supprimer les caractères non autorisés, "
            "puis exporter à nouveau le document en UTF-8."
        ),
        "IRR_NOT_XML": (
            "Transmettre un fichier XML bien formé contenant une facture UBL 2.1."
        ),
        # --- Refus et arrêts du pipeline multiprofil (R13) : recommandation
        # adaptée à la cause, jamais « corriger le fichier » par défaut lorsque
        # le document n'est pas en cause.
        # R14-FINAL : recommandations en français courant, sans nom d'élément XML
        # (le code de refus reste dans les champs du rapport). Une recommandation
        # ne dit jamais qu'un contenu non contrôlé est correct.
        "MAX_VALIDATION_LEVEL_REACHED": (
            "Aucune correction du document n'est demandée par ce message : le contrôle "
            "s'est arrêté à l'étape prévue pour ce profil. Les vérifications qui n'ont "
            "pas été réalisées sont indiquées dans le message."
        ),
        "UNKNOWN_PROFILE": (
            "Vérifiez que le document indique le profil de facturation attendu et que ce "
            "profil correspond au type de document transmis (facture ou avoir), puis "
            "relancez la validation."
        ),
        "PROFILE_MARKERS_INSUFFICIENT": (
            "Vérifiez que le profil de facturation est indiqué une seule fois dans le "
            "document, avec la valeur exacte attendue, puis relancez la validation."
        ),
        "SYNTAX_VERSION_UNKNOWN": (
            "Indiquez exactement la version 2.1, sans espace, ou retirez cette mention "
            "facultative, puis relancez la validation."
        ),
        "UNSUPPORTED_PROFILE": (
            "Vérifiez que le profil et la version indiqués dans le document sont pris en "
            "charge et correspondent au profil demandé, puis relancez la validation."
        ),
        # Règles métier non contrôlées (document lu, structure correcte) : ce
        # n'est pas une violation, et rien n'est affirmé sur le contenu métier.
        "RULESET_INCOMPATIBLE": (
            "Pour obtenir le contrôle des règles métier, vérifiez le profil et la version "
            "indiqués dans le document (la version 2.1 est attendue, ou aucune mention de "
            "version), puis relancez la validation."
        ),
        "TECHNICAL_FAILURE": (
            "Aucune correction du document n'est demandée : le contrôle n'a pas pu être "
            "mené à son terme pour une raison technique. Relancez la validation ; si le "
            "problème persiste, contactez l'administrateur du validateur."
        ),
    }.get(code, "Corriger le fichier et soumettre à nouveau.")
