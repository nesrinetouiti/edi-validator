# pipeline/schema_resolver.py
# Schema Resolver (R6) : sélection prudente d'un XSD local autorisé.
#
# resolve_schema(detection, registry, inventory) -> SchemaResolution
#
# Le resolver choisit uniquement une ressource déclarée dans l'inventaire R4,
# activée, présente et hashée, pour un profil réellement résolu par R5 et
# compatible avec les faits détectés (conteneur, syntaxe, version, type).
# Il ne lance jamais la validation XSD, ne construit aucun modèle métier,
# n'exécute aucune règle et n'accède pas au réseau. `xsd_used` n'est jamais
# renseigné ici : il appartient à l'exécution réelle du validateur.
#
# `SchemaResolution.supported=True` certifie une sélection de ressource
# autorisée ; ce n'est pas `ProfileStatus.SUPPORTED` et cela ne promeut aucun
# profil. Un refus attendu est un résultat typé avec une raison canonique
# (`ResolutionReason`) ; les exceptions restent réservées aux défaillances
# techniques imprévues (mauvais usage de l'API, registry incohérent).

from __future__ import annotations

import logging
from pathlib import Path, PurePosixPath
from typing import Mapping

from profiles.models import (
    DetectionResult,
    DocumentType,
    ProfileDefinition,
    ProfileStatus,
    ResolutionReason,
    SchemaResolution,
    SyntaxVersion,
)
from profiles.registry import UNKNOWN_OUTCOME_CODES, ResourceInventory
from profiles.resolution_context import ValidationTargetContext, is_target_compatible

# Racine fixe du projet, indépendante du répertoire courant.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent

_LOGGER = logging.getLogger(__name__)

# Seuls ces statuts permettent de sélectionner un schéma : un profil PLANNED
# n'est pas activé par la seule présence d'un fichier ou d'une ligne
# d'inventaire, et un profil UNSUPPORTED n'est jamais sélectionnable. Aucun
# statut global SUPPORTED n'est exigé pour le schéma actif de la baseline
# partielle (PARTIALLY_SUPPORTED).
_SELECTABLE_STATUSES = frozenset({ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED})

# Mapping fermé des codes techniques de ResourceDescriptor.validate() vers les
# raisons canoniques. Un code inconnu n'est jamais absorbé : il se propage.
_VALIDATION_FAILURE_REASONS: Mapping[str, ResolutionReason] = {
    "RESOURCE_FILE_MISSING": ResolutionReason.SCHEMA_FILE_MISSING,
    "RESOURCE_PATH_OUTSIDE_PROJECT": ResolutionReason.SCHEMA_FILE_MISSING,
    "RESOURCE_PATH_ABSOLUTE_REJECTED": ResolutionReason.SCHEMA_FILE_MISSING,
    "RESOURCE_HASH_MISMATCH": ResolutionReason.SCHEMA_HASH_MISMATCH,
    "RESOURCE_HASH_MISSING": ResolutionReason.SCHEMA_HASH_MISMATCH,
    "RESOURCE_HASH_INVALID": ResolutionReason.SCHEMA_HASH_MISMATCH,
}


def _refused(
    reason: ResolutionReason,
    *,
    syntax_version: SyntaxVersion,
    schema_ref: str | None = None,
) -> SchemaResolution:
    """Refus contrôlé : jamais de chemin exécutable, version observée conservée
    telle quelle (jamais remplacée par la version cible d'un profil)."""
    return SchemaResolution(
        schema_ref=schema_ref,
        xsd_path=None,
        syntax_version=syntax_version,
        supported=False,
        reason=reason,
    )


def _normalized_relative_path(relative_path: str) -> str:
    """Chemin relatif interne, séparateurs POSIX, sans chemin absolu."""
    return PurePosixPath(relative_path.replace("\\", "/")).as_posix()


def resolve_schema(
    detection: DetectionResult,
    registry: Mapping[str, ProfileDefinition],
    inventory: ResourceInventory,
    *,
    project_root: Path | None = None,
    resolution_context: ValidationTargetContext | None = None,
) -> SchemaResolution:
    """Sélectionne le XSD local autorisé pour le profil résolu par la détection.

    Ordre de décision (guide R6 D.1 / R6-V4-CLOSURE D) :
      1. profil résolu présent dans le mapping, sinon UNKNOWN_PROFILE ;
      2. compatibilité conteneur/syntaxe/version/type et éligibilité du profil ;
      3. `schema_ref` déclaré et ressource inventoriée, activée ;
      4. validation physique par ResourceDescriptor.validate(project_root) :
         garde lexicale, confinement, présence, format du hash, calcul, égalité ;
      5. réponse positive seulement si tous les contrôles ont réussi.

    `project_root` ne sert qu'aux tests (racine synthétique) ; par défaut la
    racine fixe du projet est utilisée, indépendamment du répertoire courant.

    `resolution_context` (optionnel, keyword-only) : cible de validation
    explicitement demandée par l'appelant (ValidationTargetContext). Sans
    contexte, le comportement ci-dessus est strictement inchangé. Avec contexte,
    le profil cible est lu dans `registry` et confronté à la DetectionResult
    RÉELLE, jamais modifiée : un conflit connu (conteneur, syntaxe, type, version
    observée connue, autre profil positivement résolu) est un refus contrôlé ;
    seuls `syntax_version == UNKNOWN` et `resolved_profile_id is None` peuvent
    être complétés par la cible. Une cible absente du registry est une erreur
    d'usage (ValueError), jamais un fallback. Les contrôles d'éligibilité, de
    ressource, d'activation, de présence et de hash restent identiques. Sur
    succès, `syntax_version` est celle du schéma/cible sélectionné (issue du
    ProfileDefinition), pas une version prétendument détectée.
    """
    if not isinstance(detection, DetectionResult):
        raise ValueError("DETECTION_RESULT_REQUIRED")
    if not isinstance(registry, Mapping):
        raise ValueError("PROFILE_REGISTRY_MAPPING_REQUIRED")
    if not isinstance(inventory, ResourceInventory):
        raise ValueError("RESOURCE_INVENTORY_REQUIRED")
    if resolution_context is not None and not isinstance(resolution_context, ValidationTargetContext):
        raise ValueError("RESOLUTION_CONTEXT_INVALID")

    observed_version = detection.syntax_version

    if resolution_context is None:
        profile_id = detection.resolved_profile_id

        # 1. Aucun profil résolu, outcome technique ou identifiant inconnu du
        #    registry : aucun XSD métier implicite.
        if profile_id is None or profile_id in UNKNOWN_OUTCOME_CODES:
            return _refused(ResolutionReason.UNKNOWN_PROFILE, syntax_version=observed_version)
        profile = registry.get(profile_id)
        if profile is None:
            return _refused(ResolutionReason.UNKNOWN_PROFILE, syntax_version=observed_version)
        if not isinstance(profile, ProfileDefinition) or profile.profile_id != profile_id:
            raise ValueError("PROFILE_REGISTRY_ENTRY_INVALID")
    else:
        # 1'. Cible explicite : profil lu dans le registry (erreur d'usage si
        #     absent), DetectionResult réelle inchangée ; un autre profil
        #     positivement résolu par R5 n'est jamais écrasé par la cible.
        profile_id = resolution_context.profile_id
        if profile_id in UNKNOWN_OUTCOME_CODES:
            raise ValueError("TARGET_PROFILE_INVALID")
        profile = registry.get(profile_id)
        if profile is None:
            raise ValueError("TARGET_PROFILE_UNKNOWN")
        if not isinstance(profile, ProfileDefinition) or profile.profile_id != profile_id:
            raise ValueError("PROFILE_REGISTRY_ENTRY_INVALID")
        if (
            detection.resolved_profile_id is not None
            and detection.resolved_profile_id != profile_id
        ):
            return _refused(
                ResolutionReason.UNSUPPORTED_PROFILE,
                syntax_version=observed_version, schema_ref=profile.schema_ref or None,
            )

    schema_ref = profile.schema_ref or None

    # 2. Compatibilité avec les faits détectés. Un profil dont l'identité ne
    #    correspond pas au conteneur/à la syntaxe observés n'est pas supporté
    #    pour ce document ; un type documentaire différent ou inconnu est un
    #    refus DOCUMENT_TYPE_UNSUPPORTED ; une version non établie (observée ou
    #    déclarée UNKNOWN) est SYNTAX_VERSION_UNKNOWN, jamais convertie en
    #    version connue par convenance ; deux versions connues et différentes
    #    rendent le profil non supporté pour ce document.
    if (
        profile.container_format is not detection.container_format
        or profile.syntax is not detection.syntax
    ):
        return _refused(
            ResolutionReason.UNSUPPORTED_PROFILE,
            syntax_version=observed_version, schema_ref=schema_ref,
        )
    if (
        detection.document_type is DocumentType.UNKNOWN
        or profile.document_type is not detection.document_type
    ):
        return _refused(
            ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED,
            syntax_version=observed_version, schema_ref=schema_ref,
        )
    if profile.syntax_version is SyntaxVersion.UNKNOWN:
        return _refused(
            ResolutionReason.SYNTAX_VERSION_UNKNOWN,
            syntax_version=observed_version, schema_ref=schema_ref,
        )
    if (
        resolution_context is not None
        and detection.resolved_profile_id is None
        and profile.required_marker_ids
    ):
        # R13 / INC-1 (HD-P02-04 d) : une cible explicite ne complète ni ne
        # force un profil à marqueurs requis que la détection n'a pas reconnu.
        # Refus « profil inconnu », jamais OK ; la cause exacte (marqueur absent,
        # différent, dupliqué) reste dans DetectionResult.reason et la trace.
        return _refused(
            ResolutionReason.UNKNOWN_PROFILE,
            syntax_version=observed_version, schema_ref=schema_ref,
        )
    if observed_version is SyntaxVersion.UNKNOWN:
        # Sans cible explicite, une version observée UNKNOWN n'est jamais
        # convertie ; avec cible explicite, elle est le seul inconnu (avec le
        # profil) que la cible complète, la DetectionResult restant inchangée.
        if resolution_context is None or not is_target_compatible(detection, profile):
            return _refused(
                ResolutionReason.SYNTAX_VERSION_UNKNOWN,
                syntax_version=observed_version, schema_ref=schema_ref,
            )
    elif profile.syntax_version is not observed_version:
        return _refused(
            ResolutionReason.UNSUPPORTED_PROFILE,
            syntax_version=observed_version, schema_ref=schema_ref,
        )

    # Éligibilité du profil : PLANNED/UNSUPPORTED ne sélectionnent rien.
    if profile.profile_status not in _SELECTABLE_STATUSES:
        return _refused(
            ResolutionReason.UNSUPPORTED_PROFILE,
            syntax_version=observed_version, schema_ref=schema_ref,
        )

    # 3. Ressource déclarée, inventoriée et activée.
    if not schema_ref:
        return _refused(ResolutionReason.SCHEMA_NOT_DECLARED, syntax_version=observed_version)
    descriptor = inventory.resources.get(schema_ref)
    if descriptor is None:
        return _refused(
            ResolutionReason.SCHEMA_NOT_DECLARED,
            syntax_version=observed_version, schema_ref=schema_ref,
        )
    if not descriptor.enabled:
        # Déclaré mais désactivé : présence sur disque ≠ activation. Aucun
        # enum dédié ; le profil n'est pas supporté pour la validation XSD.
        _LOGGER.debug("schema resolver: resource %s declared but not enabled", schema_ref)
        return _refused(
            ResolutionReason.UNSUPPORTED_PROFILE,
            syntax_version=observed_version, schema_ref=schema_ref,
        )

    # 4. Validation physique réutilisée telle quelle (aucun second validateur).
    root = _PROJECT_ROOT if project_root is None else Path(project_root)
    try:
        descriptor.validate(root)
    except (ValueError, FileNotFoundError) as exc:
        code = str(exc)
        reason = _VALIDATION_FAILURE_REASONS.get(code)
        if reason is None:
            raise
        # Cause technique conservée dans le diagnostic interne (journal), sans
        # chemin absolu et sans nouveau champ dans le résultat public.
        _LOGGER.debug(
            "schema resolver: resource %s rejected (%s) -> %s",
            schema_ref, code, reason.value, exc_info=exc,
        )
        return _refused(reason, syntax_version=observed_version, schema_ref=schema_ref)

    # 5. Sélection autorisée : chemin relatif interne ; version observée (chemin
    #    de détection, égale à celle du profil) ou version du schéma/cible
    #    sélectionné (cible explicite), jamais une version « détectée » inventée.
    return SchemaResolution(
        schema_ref=schema_ref,
        xsd_path=_normalized_relative_path(descriptor.relative_path),
        syntax_version=observed_version if resolution_context is None else profile.syntax_version,
        supported=True,
        reason=ResolutionReason.OK,
    )
