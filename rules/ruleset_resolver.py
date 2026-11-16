# rules/ruleset_resolver.py
# Ruleset Resolver (R8) : declared_rulesets -> executable_rulesets.
#
# resolve_rulesets(*, profile, detection, parser_resolution, ruleset_registry,
#                  model_type, available_code_lists) -> RulesetResolution
#
# Le resolver part UNIQUEMENT des identifiants ordonnés de
# `profile.declared_rulesets`, charge chaque `RulesetDefinition` dans le mapping
# fourni (source runtime canonique : rules/ruleset_registry.py) et filtre par
# définition, activation, implémentation, compatibilité profil/syntaxe/type,
# parser résolu (R7), type de modèle fourni et code lists explicitement
# disponibles. Il n'exécute aucune règle, ne construit aucun modèle, ne lit
# aucun document ni aucune code list, n'importe pas rules/business_rules.py et
# ne renseigne jamais `ruleset_used` (exécution réelle : orchestration R9/R10).
#
# `RulesetResolution.supported=True` signifie seulement qu'au moins un ruleset
# déclaré est réellement exécutable avec les capacités explicitement fournies à
# cet appel ; ce n'est jamais `ProfileStatus.SUPPORTED`.
#
# Politique déterministe de raison (convention R8 de cette session, compatible
# avec les `ResolutionReason` existants ; ce n'est pas une règle normative du
# guide, qui ne fixe pas la priorité entre causes simultanées) :
#   1. UNKNOWN_PROFILE        : profil absent ou detection sans profil résolu ;
#   2. UNSUPPORTED_PROFILE    : profil fourni au statut UNSUPPORTED ;
#   3. RULESET_INCOMPATIBLE   : incohérence profil/detection, ou au moins un
#                               ruleset défini, activé et implémenté mais rejeté
#                               par compatibilité (profil, syntaxe, type, parser,
#                               modèle, code lists) ;
#   4. RULESET_NOT_IMPLEMENTED: sinon (ID déclaré absent du mapping, désactivé,
#                               sans implementation_ids, ou aucune déclaration).
#   Au moins un ruleset exécutable -> supported=True, reason=OK.

from __future__ import annotations

import logging
from collections.abc import Collection, Mapping
from typing import Any

from profiles.models import (
    DetectionResult,
    ParserResolution,
    ProfileDefinition,
    ProfileStatus,
    ResolutionReason,
    RulesetDefinition,
    RulesetResolution,
)
from profiles.resolution_context import ValidationTargetContext

_LOGGER = logging.getLogger(__name__)

# Code stable de diagnostic (journal uniquement, jamais un champ du résultat) :
# l'ordre déclaré par le profil l'emporte sur l'ordre de catalogue
# `RulesetDefinition.order`, qui ne réordonne rien et n'injecte rien.
ORDER_CONFLICT_DIAGNOSTIC = "RULESET_DECLARED_ORDER_OVERRIDES_CATALOG"

# Sentinel privé : distingue une clé absente du mapping (ruleset déclaré mais
# non fourni -> non implémenté) d'une clé présente avec une valeur None ou d'un
# mauvais type (mapping techniquement incohérent -> ValueError).
_MISSING_RULESET = object()


# ============================================================
# Normalisation des entrées (frontière API : erreurs techniques -> ValueError)
# ============================================================

def _normalize_code_lists(available_code_lists: Any) -> frozenset[str]:
    """Collection d'identifiants de code lists déclarés disponibles par
    l'appelant. Une chaîne brute n'est jamais interprétée caractère par
    caractère ; aucune code list n'est chargée, hashée ni inventée."""
    if isinstance(available_code_lists, (str, bytes)):
        raise ValueError("AVAILABLE_CODE_LISTS_COLLECTION_REQUIRED")
    if not isinstance(available_code_lists, Collection):
        raise ValueError("AVAILABLE_CODE_LISTS_COLLECTION_REQUIRED")
    identifiers: set[str] = set()
    for item in available_code_lists:
        if not isinstance(item, str) or not item:
            raise ValueError("CODE_LIST_ID_INVALID")
        identifiers.add(item)
    return frozenset(identifiers)


def _dedupe_declared(declared_rulesets: tuple[str, ...]) -> tuple[str, ...]:
    """Séquence déclarée, ordre d'origine, dédupliquée par ruleset_id en
    conservant la première occurrence. Aucune déduplication par
    implementation_id (responsabilité du dispatcher R9)."""
    seen: set[str] = set()
    ordered: list[str] = []
    for ruleset_id in declared_rulesets:
        if not isinstance(ruleset_id, str) or not ruleset_id:
            raise ValueError("DECLARED_RULESET_ID_INVALID")
        if ruleset_id in seen:
            continue
        seen.add(ruleset_id)
        ordered.append(ruleset_id)
    return tuple(ordered)


def _lookup_definition(
    ruleset_registry: Mapping[str, RulesetDefinition], ruleset_id: str
) -> RulesetDefinition | None:
    """Définition du mapping fourni uniquement (aucune autre source). Une
    valeur d'un mauvais type ou dont l'identité interne diffère de la clé est
    une erreur de configuration technique, jamais un refus métier."""
    definition = ruleset_registry.get(ruleset_id, _MISSING_RULESET)

    if definition is _MISSING_RULESET:
        return None

    if not isinstance(definition, RulesetDefinition):
        raise ValueError("RULESET_DEFINITION_REQUIRED")

    if definition.ruleset_id != ruleset_id:
        raise ValueError("RULESET_REGISTRY_ID_MISMATCH")

    return definition


# ============================================================
# Compatibilité d'un ruleset défini, activé et implémenté
# ============================================================

def _is_compatible(
    definition: RulesetDefinition,
    profile: ProfileDefinition,
    detection: DetectionResult,
    parser_resolution: ParserResolution,
    model_type: str | None,
    code_lists: frozenset[str],
) -> bool:
    if profile.profile_id not in definition.compatible_profile_ids:
        return False
    if detection.syntax not in definition.syntaxes:
        return False
    if detection.document_type not in definition.document_types:
        return False
    if definition.required_parser_ids:
        if (
            parser_resolution.supported is not True
            or parser_resolution.parser_id is None
            or parser_resolution.parser_id not in definition.required_parser_ids
        ):
            return False
    if definition.required_model_types:
        if model_type is None or model_type not in definition.required_model_types:
            return False
    for code_list_id in definition.code_list_refs:
        if code_list_id not in code_lists:
            return False
    return True


def _log_order_conflicts(
    declared: tuple[str, ...], ruleset_registry: Mapping[str, RulesetDefinition]
) -> None:
    """Journalise (sans effet sur le résultat) tout endroit où l'ordre déclaré
    par le profil contredit l'ordre de catalogue des définitions présentes."""
    previous: RulesetDefinition | None = None
    for ruleset_id in declared:
        definition = ruleset_registry.get(ruleset_id)
        if not isinstance(definition, RulesetDefinition):
            continue
        if previous is not None and previous.order > definition.order:
            _LOGGER.debug(
                "%s: declared order keeps %s (catalog order %s) before %s (catalog order %s)",
                ORDER_CONFLICT_DIAGNOSTIC,
                previous.ruleset_id, previous.order, definition.ruleset_id, definition.order,
            )
        previous = definition


# ============================================================
# Résolution
# ============================================================

def resolve_rulesets(
    *,
    profile: ProfileDefinition | None,
    detection: DetectionResult,
    parser_resolution: ParserResolution,
    ruleset_registry: Mapping[str, RulesetDefinition],
    model_type: str | None,
    available_code_lists: Collection[str],
    resolution_context: ValidationTargetContext | None = None,
) -> RulesetResolution:
    """Calcule `executable_rulesets` comme l'intersection ordonnée entre les
    identifiants déclarés par le profil et les définitions du mapping fourni
    qui sont activées, implémentées et compatibles avec les capacités
    explicitement fournies (guide §2.3 points 9–12, §2.7 contrôle 4).

    `resolution_context` (optionnel, keyword-only) : cible de validation
    explicitement demandée (ValidationTargetContext). Sans contexte, le
    comportement est strictement inchangé. Avec contexte, `profile` doit être
    la cible demandée (sinon erreur d'usage), la DetectionResult réelle est
    reçue telle quelle : `resolved_profile_id is None` n'est alors pas un
    refus, mais un profil positivement résolu différent reste un conflit ;
    syntaxe/type détectés doivent rester compatibles ; parser, modèle, code
    lists, activation et implémentations restent obligatoires ;
    `declared_rulesets` reste l'autorité, aucun bundle par défaut.
    """
    if not isinstance(detection, DetectionResult):
        raise ValueError("DETECTION_RESULT_REQUIRED")
    if not isinstance(parser_resolution, ParserResolution):
        raise ValueError("PARSER_RESOLUTION_REQUIRED")
    if isinstance(ruleset_registry, (str, bytes)) or not isinstance(ruleset_registry, Mapping):
        raise ValueError("RULESET_REGISTRY_MAPPING_REQUIRED")
    if profile is not None and not isinstance(profile, ProfileDefinition):
        raise ValueError("PROFILE_DEFINITION_REQUIRED")
    if model_type is not None and not isinstance(model_type, str):
        raise ValueError("MODEL_TYPE_INVALID")
    if resolution_context is not None and not isinstance(resolution_context, ValidationTargetContext):
        raise ValueError("RESOLUTION_CONTEXT_INVALID")
    if resolution_context is not None and (
        profile is None or profile.profile_id != resolution_context.profile_id
    ):
        raise ValueError("TARGET_PROFILE_MISMATCH")
    code_lists = _normalize_code_lists(available_code_lists)

    # 1. Unknown : aucune candidature, aucune substitution (jamais BASE/generic).
    #    Avec cible explicite, l'absence de profil résolu par R5 est complétée
    #    par la cible sans modifier la détection.
    if profile is None or (detection.resolved_profile_id is None and resolution_context is None):
        return RulesetResolution(
            declared_rulesets=(),
            executable_rulesets=(),
            supported=False,
            reason=ResolutionReason.UNKNOWN_PROFILE,
        )

    declared = _dedupe_declared(profile.declared_rulesets)

    # 2. Profil explicitement non supporté : déclaration conservée, rien d'exécutable.
    if profile.profile_status is ProfileStatus.UNSUPPORTED:
        return RulesetResolution(
            declared_rulesets=declared,
            executable_rulesets=(),
            supported=False,
            reason=ResolutionReason.UNSUPPORTED_PROFILE,
        )

    # 2'. Cible explicite : un profil PLANNED n'est jamais activé par la seule
    #     demande d'un service (déclaration conservée, rien d'exécutable). Sans
    #     contexte, PLANNED garde son traitement historique (gates des définitions).
    if resolution_context is not None and profile.profile_status is ProfileStatus.PLANNED:
        return RulesetResolution(
            declared_rulesets=declared,
            executable_rulesets=(),
            supported=False,
            reason=ResolutionReason.UNSUPPORTED_PROFILE,
        )

    # 3. Cohérence profil / détection : aucun fallback, aucune version inventée.
    #    Un profil positivement résolu différent de la cible est un conflit,
    #    même avec cible explicite. R13 / INC-1 (G-04) : une cible qui déclare
    #    des marqueurs requis ne complète jamais un profil non reconnu par R5.
    profile_coherent = detection.resolved_profile_id == profile.profile_id or (
        resolution_context is not None
        and detection.resolved_profile_id is None
        and not profile.required_marker_ids
    )
    if (
        not profile_coherent
        or detection.syntax is not profile.syntax
        or detection.document_type is not profile.document_type
    ):
        return RulesetResolution(
            declared_rulesets=declared,
            executable_rulesets=(),
            supported=False,
            reason=ResolutionReason.RULESET_INCOMPATIBLE,
        )

    # 4. Filtrage declared -> executable, ordre déclaré préservé.
    executable: list[str] = []
    saw_incompatible = False
    for ruleset_id in declared:
        definition = _lookup_definition(ruleset_registry, ruleset_id)
        if definition is None:
            continue  # déclaré mais absent du mapping : non implémenté
        if not definition.enabled or not definition.implementation_ids:
            continue  # désactivé ou sans implémentation : non implémenté
        if not _is_compatible(
            definition, profile, detection, parser_resolution, model_type, code_lists
        ):
            saw_incompatible = True
            continue
        executable.append(ruleset_id)

    _log_order_conflicts(declared, ruleset_registry)

    if executable:
        return RulesetResolution(
            declared_rulesets=declared,
            executable_rulesets=tuple(executable),
            supported=True,
            reason=ResolutionReason.OK,
        )
    return RulesetResolution(
        declared_rulesets=declared,
        executable_rulesets=(),
        supported=False,
        reason=(
            ResolutionReason.RULESET_INCOMPATIBLE
            if saw_incompatible
            else ResolutionReason.RULESET_NOT_IMPLEMENTED
        ),
    )
