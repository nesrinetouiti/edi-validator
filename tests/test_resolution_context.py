# tests/test_resolution_context.py
# Tests du contexte de cible de validation explicite (profiles/resolution_context.py).
#
# ValidationTargetContext = profil explicitement demandé par un service ;
# DetectionResult = faits R5 réels. Le contexte ne prouve rien, n'ajoute aucun
# marqueur et ne modifie jamais la détection. Les DetectionResult synthétiques
# testent le contrat de compatibilité ; elles ne prouvent aucune détection réelle.

import dataclasses
import inspect
from pathlib import Path

import pytest

import pipeline.validator as validator
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE
from profiles.detector import detect_document, inspect_document, resolve_profile
from profiles.models import (
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    ProfileDefinition,
    ProfileStatus,
    SyntaxType,
    SyntaxVersion,
)
from profiles.registry import get_profile
from profiles.resolution_context import ValidationTargetContext, is_target_compatible

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AIFE = get_profile("AIFE_BASE_UBL_INVOICE")
TARGET = ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")


def _detection(**overrides):
    values = {
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UNKNOWN,
        "document_type": DocumentType.INVOICE,
        "customization_id": None,
        "profile_id_value": None,
        "resolved_profile_id": None,
        "matched_markers": (),
        "reason": DetectionReason.UNKNOWN_PROFILE,
    }
    values.update(overrides)
    return DetectionResult(**values)


# ============================================================
# Contrat du contexte
# ============================================================

def test_context_is_frozen_typed_and_carries_only_the_profile_id():
    context = ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")
    assert dataclasses.is_dataclass(context) and context.__dataclass_params__.frozen
    assert [f.name for f in dataclasses.fields(context)] == ["profile_id"]
    assert context.profile_id == "AIFE_BASE_UBL_INVOICE"
    with pytest.raises(dataclasses.FrozenInstanceError):
        context.profile_id = "OTHER"  # type: ignore[misc]
    # Aucune version, aucun marqueur, aucun chemin, aucun ruleset : pas de champ pour cela.
    for forbidden in ("syntax_version", "markers", "xsd_path", "schema_path", "rulesets", "declared_rulesets"):
        assert not hasattr(context, forbidden)
    with pytest.raises(TypeError):
        ValidationTargetContext(profile_id="X", syntax_version=SyntaxVersion.UBL_2_1)  # type: ignore[call-arg]


@pytest.mark.parametrize("bad", ["", None, 42, b"AIFE"], ids=["empty", "None", "int", "bytes"])
def test_profile_id_is_required(bad):
    with pytest.raises(ValueError) as error:
        ValidationTargetContext(profile_id=bad)  # type: ignore[arg-type]
    assert str(error.value) == "TARGET_PROFILE_ID_REQUIRED"


def test_helper_is_pure_and_keyword_free():
    parameters = inspect.signature(is_target_compatible).parameters
    assert list(parameters) == ["detection", "target"]
    with pytest.raises(ValueError) as detection_error:
        is_target_compatible("not a detection", AIFE)  # type: ignore[arg-type]
    assert str(detection_error.value) == "DETECTION_RESULT_REQUIRED"
    with pytest.raises(ValueError) as profile_error:
        is_target_compatible(_detection(), "AIFE_BASE_UBL_INVOICE")  # type: ignore[arg-type]
    assert str(profile_error.value) == "PROFILE_DEFINITION_REQUIRED"


# ============================================================
# Compatibilité stricte faits R5 ↔ cible
# ============================================================

@pytest.mark.parametrize("overrides", [
    {"container_format": ContainerFormat.UNKNOWN},
    {"container_format": ContainerFormat.PDF_GENERIC},
    {"syntax": SyntaxType.UNKNOWN},
    {"document_type": DocumentType.UNKNOWN},
    {"syntax": SyntaxType.CII},
    {"document_type": DocumentType.CREDIT_NOTE},
    {"syntax_version": SyntaxVersion.CII_D22B},
    {"syntax_version": SyntaxVersion.CII_D16B},
    {"resolved_profile_id": "PEPPOL_BIS_UBL_INVOICE", "reason": None},
    {"resolved_profile_id": "UNKNOWN_UBL_PROFILE"},
], ids=[
    "container_unknown", "container_pdf", "syntax_unknown", "document_type_unknown",
    "cii", "ubl_creditnote", "version_known_incompatible", "version_known_incompatible_2",
    "other_profile_resolved", "outcome_code_as_profile",
])
def test_target_aife_refused_on_incompatible_or_unknown_structural_facts(overrides):
    detection = _detection(**overrides)
    assert is_target_compatible(detection, AIFE) is False


def test_target_aife_allowed_only_when_unknowns_are_version_and_profile():
    detection = _detection()  # XML / UBL / INVOICE / version UNKNOWN / profil None
    before = dataclasses.replace(detection)
    assert is_target_compatible(detection, AIFE) is True
    # La détection n'est ni mutée ni reconstruite par le contrôle.
    assert detection == before
    assert detection.syntax_version is SyntaxVersion.UNKNOWN
    assert detection.resolved_profile_id is None
    # Version connue égale et profil résolu égal : également compatibles.
    assert is_target_compatible(_detection(syntax_version=SyntaxVersion.UBL_2_1), AIFE) is True
    assert is_target_compatible(_detection(resolved_profile_id="AIFE_BASE_UBL_INVOICE", reason=None), AIFE) is True


def test_real_r5_detection_is_compatible_with_aife_target_without_being_modified():
    # R15 : la facture AIFE porte le marqueur exact du profil EN 16931. La
    # détection complète l'attribue à ce profil (incompatible avec la cible AIFE,
    # comme tout autre profil résolu) ; le service historique AIFE BASE ne la
    # soumet pas à cette reconnaissance : sa détection réelle reste celle d'avant
    # R15 (profil None, version UNKNOWN), compatible avec la cible et jamais modifiée.
    path = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
    full = detect_document(path)
    assert full.resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    assert is_target_compatible(full, AIFE) is False
    detection = resolve_profile(
        inspect_document(path),
        profiles=validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None),
    )
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    snapshot = dataclasses.replace(detection)
    assert is_target_compatible(detection, AIFE) is True
    assert detection == snapshot
    # Détection complète d'une facture sans identification de profil : même contrat.
    unknown = detect_document(PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml")
    assert unknown.resolved_profile_id is None and unknown.syntax_version is SyntaxVersion.UNKNOWN
    unknown_snapshot = dataclasses.replace(unknown)
    assert is_target_compatible(unknown, AIFE) is True
    assert unknown == unknown_snapshot
    # Documents réels non compatibles avec la cible Invoice AIFE.
    for name in ("creditnote_ubl.xml", "valid_cii.xml", "unknown_format.xml"):
        other = detect_document(PROJECT_ROOT / "tests" / "fixtures" / name)
        assert is_target_compatible(other, AIFE) is False, name


def test_target_never_activates_planned_or_alters_registry():
    # R15-b — profil actualisé : ce test utilisait PEPPOL_BIS_UBL_INVOICE comme
    # profil PLANNED sans marqueur ; il est désormais activé avec des marqueurs
    # requis. Le même contrôle est conservé, à l'identique, sur un profil de
    # facture qui reste PLANNED sans marqueur (AIFE_FULL_UBL_INVOICE).
    planned = get_profile("AIFE_FULL_UBL_INVOICE")
    assert isinstance(planned, ProfileDefinition)
    assert planned.profile_status is ProfileStatus.PLANNED and planned.required_marker_ids == ()
    # Le helper ne juge que la compatibilité structurelle : l'éligibilité
    # (PLANNED/UNSUPPORTED, ressources) reste aux resolvers.
    assert is_target_compatible(_detection(), planned) is True
    assert get_profile("AIFE_FULL_UBL_INVOICE") == planned
    # PEPPOL_BIS_UBL_INVOICE (avant : True, profil PLANNED sans marqueur) : une
    # cible à marqueurs requis ne complète jamais un profil que la détection n'a
    # pas reconnu ; le registre n'est pas altéré.
    peppol = get_profile("PEPPOL_BIS_UBL_INVOICE")
    assert peppol.required_marker_ids and is_target_compatible(_detection(), peppol) is False
    assert is_target_compatible(_detection(resolved_profile_id="PEPPOL_BIS_UBL_INVOICE", reason=None), peppol) is True
    assert get_profile("PEPPOL_BIS_UBL_INVOICE") == peppol
