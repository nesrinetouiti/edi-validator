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

from dataclasses import dataclass

from profiles.models import (
    ContainerFormat,
    DetectionResult,
    DocumentType,
    ProfileDefinition,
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
    return True
