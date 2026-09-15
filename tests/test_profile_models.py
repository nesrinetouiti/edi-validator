# tests/test_profile_models.py
# Tests des contrats de base Multiprofils (R3) : enums, marqueurs, invariants et sérialisation

import dataclasses
import json
import sys
from enum import Enum
from typing import get_args, get_type_hints

import pytest

import profiles.models as models
from profiles.models import (
    ComplianceStatus,
    CompositeMarkerExpression,
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ParserResolution,
    ProcessingStatus,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
    ResolutionReason,
    RulesetDefinition,
    RulesetResolution,
    SchemaResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
    _to_serializable,
)

R3_DATACLASSES = (
    CompositeMarkerExpression,
    ProfileMarkerDefinition,
    RulesetDefinition,
    ProfileDefinition,
    DetectionResult,
    SchemaResolution,
    ParserResolution,
    RulesetResolution,
)

RESOLUTION_DATACLASSES = (SchemaResolution, ParserResolution, RulesetResolution)


# ============================================================
# Fabriques de test
# ============================================================

def make_marker(marker_id="M_CUSTOMIZATION", **overrides):
    """Construit un ProfileMarkerDefinition valide et sourcé."""
    values = {
        "marker_id": marker_id,
        "marker_type": MarkerType.CUSTOMIZATION_ID,
        "value": "urn:test:customization:1.0",
        "match_mode": MarkerMatchMode.EXACT,
        "source_id": "SRC_TEST",
        "source_version": "1.0",
    }
    values.update(overrides)
    return ProfileMarkerDefinition(**values)


def make_expression(**overrides):
    """Construit une CompositeMarkerExpression valide et sourcée."""
    values = {
        "all_of": ("M_CUSTOMIZATION",),
        "any_of": (),
        "none_of": (),
        "source_ref": "SRC_TEST",
        "source_version": "1.0",
    }
    values.update(overrides)
    return CompositeMarkerExpression(**values)


def make_profile(**overrides):
    """Construit un ProfileDefinition valide, sourcé, en politique ALL_REQUIRED."""
    marker = make_marker()
    values = {
        "profile_id": "TEST_UBL_INVOICE",
        "label": "Profil de test",
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "schema_ref": "TEST_SCHEMA",
        "declared_rulesets": ("TEST_RULESET",),
        "profile_status": ProfileStatus.PARTIALLY_SUPPORTED,
        "max_validation_level": ValidationLevel.XSD_ONLY,
        "marker_combination_policy": MarkerCombinationPolicy.ALL_REQUIRED,
        "required_marker_ids": (marker.marker_id,),
        "optional_marker_ids": (),
        "forbidden_marker_ids": (),
        "detection_markers": (marker,),
        "forbidden_markers": (),
        "normative_source_refs": ("SRC_TEST",),
        "composite_marker_expression": None,
    }
    values.update(overrides)
    return ProfileDefinition(**values)


def make_detection_result(**overrides):
    """Construit un DetectionResult valide."""
    values = {
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "customization_id": "urn:test:customization:1.0",
        "profile_id_value": None,
        "resolved_profile_id": "TEST_UBL_INVOICE",
        "matched_markers": ("M_CUSTOMIZATION",),
        "reason": None,
    }
    values.update(overrides)
    return DetectionResult(**values)


# ============================================================
# Construction valide et invalide
# ============================================================

def test_valid_constructions_are_accepted():
    """Les contrats R3 acceptent une construction valide et conservent leurs valeurs."""
    profile = make_profile()
    assert profile.profile_id == "TEST_UBL_INVOICE"
    assert profile.max_validation_level is ValidationLevel.XSD_ONLY
    assert profile.composite_marker_expression is None
    assert make_detection_result().resolved_profile_id == "TEST_UBL_INVOICE"
    assert SchemaResolution(None, None, SyntaxVersion.UNKNOWN, False, None).supported is False


def test_profile_definition_rejects_empty_id():
    """profile_id vide interdit à la construction."""
    with pytest.raises(ValueError) as excinfo:
        make_profile(profile_id="")
    assert str(excinfo.value) == "PROFILE_ID_REQUIRED"


def test_unknown_values_are_explicit():
    """Les valeurs UNKNOWN / NOT_STARTED / NOT_RUN / NOT_EVALUATED sont explicites."""
    assert ContainerFormat.UNKNOWN.value == "UNKNOWN"
    assert SyntaxType.UNKNOWN.value == "UNKNOWN"
    assert SyntaxVersion.UNKNOWN.value == "UNKNOWN"
    assert DocumentType.UNKNOWN.value == "UNKNOWN"
    assert ValidationLevel.NOT_STARTED.value == "NOT_STARTED"
    assert XsdStatus.NOT_RUN.value == "NOT_RUN"
    assert ComplianceStatus.NOT_EVALUATED.value == "NOT_EVALUATED"
    assert ProcessingStatus.UNKNOWN_PROFILE.value == "UNKNOWN_PROFILE"
    # ProfileStatus décrit une maturité et n'expose pas de valeur UNKNOWN.
    assert not hasattr(ProfileStatus, "UNKNOWN")


def test_detection_only_nomenclature_is_unique():
    """DETECTION_ONLY est la seule nomenclature sérialisée ; aucun libellé supplanté ne subsiste."""
    assert ValidationLevel.DETECTION_ONLY.value == "DETECTION_ONLY"
    assert [level.value for level in ValidationLevel] == [
        "NOT_STARTED",
        "DETECTION_ONLY",
        "XSD_ONLY",
        "PARSED",
        "SEMANTIC_RULES",
        "FULL_PIPELINE",
    ]
    assert not hasattr(ValidationLevel, "XSD_PLUS_COMMON_RULES")
    assert not hasattr(ValidationLevel, "XSD_PLUS_SEMANTIC_RULES")
    assert len([lvl for lvl in ValidationLevel if "DETECTION" in lvl.value]) == 1


# ============================================================
# Marqueurs et politiques de combinaison
# ============================================================

def test_marker_definition_requires_source_and_match_mode():
    """Un marqueur exige source_id, source_version et un match_mode typé."""
    assert make_marker().match_mode is MarkerMatchMode.EXACT

    with pytest.raises(ValueError) as missing_source_id:
        make_marker(source_id="")
    assert str(missing_source_id.value) == "MARKER_SOURCE_REQUIRED"

    with pytest.raises(ValueError) as missing_source_version:
        make_marker(source_version="")
    assert str(missing_source_version.value) == "MARKER_SOURCE_REQUIRED"

    with pytest.raises(ValueError) as invalid_match_mode:
        make_marker(match_mode="EXACT")
    assert str(invalid_match_mode.value) == "MARKER_MATCH_MODE_REQUIRED"


def test_marker_id_cannot_have_multiple_roles():
    """Un marker_id ne cumule jamais required/optional/forbidden."""
    marker = make_marker()
    with pytest.raises(ValueError) as excinfo:
        make_profile(
            required_marker_ids=(marker.marker_id,),
            optional_marker_ids=(marker.marker_id,),
        )
    assert str(excinfo.value) == "MARKER_ID_MULTIPLE_ROLES"

    with pytest.raises(ValueError):
        make_profile(
            required_marker_ids=(marker.marker_id,),
            forbidden_marker_ids=(marker.marker_id,),
            forbidden_markers=(marker,),
        )


def test_marker_ids_must_be_declared():
    """Les IDs required/optional/forbidden référencent uniquement des marqueurs déclarés."""
    with pytest.raises(ValueError) as excinfo:
        make_profile(required_marker_ids=("M_INCONNU",))
    assert str(excinfo.value) == "MARKER_ID_UNDECLARED"


def test_marker_policy_all_required():
    """ALL_REQUIRED accepte des IDs requis déclarés et impose une expression composite absente."""
    profile = make_profile(marker_combination_policy=MarkerCombinationPolicy.ALL_REQUIRED)
    assert profile.marker_combination_policy is MarkerCombinationPolicy.ALL_REQUIRED
    assert profile.required_marker_ids == ("M_CUSTOMIZATION",)
    assert profile.composite_marker_expression is None

    with pytest.raises(ValueError) as excinfo:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.ALL_REQUIRED,
            composite_marker_expression=make_expression(),
        )
    assert str(excinfo.value) == "COMPOSITE_EXPRESSION_NOT_ALLOWED"


def test_marker_policy_any_required():
    """ANY_REQUIRED accepte des IDs requis déclarés et impose une expression composite absente."""
    profile = make_profile(marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED)
    assert profile.marker_combination_policy is MarkerCombinationPolicy.ANY_REQUIRED
    assert profile.composite_marker_expression is None

    with pytest.raises(ValueError) as excinfo:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
            composite_marker_expression=make_expression(),
        )
    assert str(excinfo.value) == "COMPOSITE_EXPRESSION_NOT_ALLOWED"


def test_non_composite_policy_rejects_composite_expression():
    """ALL_REQUIRED et ANY_REQUIRED refusent toute expression composite."""
    for policy in (MarkerCombinationPolicy.ALL_REQUIRED, MarkerCombinationPolicy.ANY_REQUIRED):
        with pytest.raises(ValueError) as excinfo:
            make_profile(
                marker_combination_policy=policy,
                composite_marker_expression=make_expression(),
            )
        assert str(excinfo.value) == "COMPOSITE_EXPRESSION_NOT_ALLOWED"


def _assert_composite_requires_sourced_expression():
    """Logique partagée : COMPOSITE exige une expression, et cette expression exige sa source."""
    with pytest.raises(ValueError) as missing_expression:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
            composite_marker_expression=None,
        )
    assert str(missing_expression.value) == "COMPOSITE_EXPRESSION_REQUIRED"

    with pytest.raises(ValueError) as missing_source_ref:
        make_expression(source_ref="")
    assert str(missing_source_ref.value) == "COMPOSITE_MARKER_SOURCE_REQUIRED"

    with pytest.raises(ValueError) as missing_source_version:
        make_expression(source_version="")
    assert str(missing_source_version.value) == "COMPOSITE_MARKER_SOURCE_REQUIRED"


def test_marker_policy_composite_requires_sourced_expression():
    """Alias de compatibilité du guide vers la même logique contractuelle."""
    _assert_composite_requires_sourced_expression()


def test_marker_policy_composite_requires_expression():
    """COMPOSITE sans expression est refusé."""
    _assert_composite_requires_sourced_expression()


def test_marker_policy_composite_requires_source():
    """Une expression composite sans source_ref/source_version est refusée."""
    _assert_composite_requires_sourced_expression()


def test_marker_policy_composite_rejects_unknown_marker_id():
    """Tous les IDs d'une expression composite doivent être déclarés par le profil."""
    with pytest.raises(ValueError) as excinfo:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
            composite_marker_expression=make_expression(all_of=("M_INCONNU",)),
        )
    assert str(excinfo.value) == "COMPOSITE_MARKER_ID_UNDECLARED"


def test_marker_policy_composite_all_any_none_semantics():
    """all_of/any_of/none_of sont trois ensembles distincts, immuables, et au moins un des deux
    premiers est non vide."""
    optional_marker = make_marker("M_OPTIONAL", marker_type=MarkerType.PROFILE_ID)
    forbidden_marker = make_marker("M_FORBIDDEN", marker_type=MarkerType.NAMESPACE)
    expression = make_expression(
        all_of=("M_CUSTOMIZATION",),
        any_of=("M_OPTIONAL",),
        none_of=("M_FORBIDDEN",),
    )
    profile = make_profile(
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
        required_marker_ids=(),
        detection_markers=(make_marker(), optional_marker),
        forbidden_markers=(forbidden_marker,),
        composite_marker_expression=expression,
    )
    assert profile.composite_marker_expression.all_of == ("M_CUSTOMIZATION",)
    assert profile.composite_marker_expression.any_of == ("M_OPTIONAL",)
    assert profile.composite_marker_expression.none_of == ("M_FORBIDDEN",)
    assert isinstance(profile.composite_marker_expression.all_of, tuple)

    # all_of seul et any_of seul sont acceptés ; none_of seul ne suffit jamais.
    assert make_expression(all_of=("M_CUSTOMIZATION",), any_of=()).any_of == ()
    assert make_expression(all_of=(), any_of=("M_CUSTOMIZATION",)).all_of == ()
    with pytest.raises(ValueError) as excinfo:
        make_expression(all_of=(), any_of=(), none_of=("M_FORBIDDEN",))
    assert str(excinfo.value) == "COMPOSITE_MARKERS_EMPTY"


def test_planned_profile_without_sources_has_empty_marker_sets():
    """Un profil PLANNED non sourcé conserve des marqueurs, ensembles et expression vides."""
    planned = make_profile(
        profile_id="PLANNED_PROFILE",
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.NOT_STARTED,
        normative_source_refs=(),
        required_marker_ids=(),
        detection_markers=(),
        composite_marker_expression=None,
    )
    assert planned.detection_markers == ()
    assert planned.required_marker_ids == ()
    assert planned.composite_marker_expression is None

    with pytest.raises(ValueError) as excinfo:
        make_profile(
            profile_status=ProfileStatus.PLANNED,
            normative_source_refs=(),
        )
    assert str(excinfo.value) == "PLANNED_PROFILE_MUST_HAVE_EMPTY_MARKERS"


def test_planned_profile_with_sources_may_declare_markers():
    """La règle PLANNED ne devient pas une interdiction générale de marqueurs."""
    sourced_planned = make_profile(
        profile_status=ProfileStatus.PLANNED,
        normative_source_refs=("SRC_TEST",),
    )
    assert sourced_planned.profile_status is ProfileStatus.PLANNED
    assert sourced_planned.detection_markers != ()


def test_any_required_policy_requires_at_least_one_required_marker_id():
    """ANY_REQUIRED exige au moins un ID requis ; un marqueur optionnel ne le remplace pas."""
    with pytest.raises(ValueError) as empty_required:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
            required_marker_ids=(),
        )
    assert str(empty_required.value) == "ANY_REQUIRED_MARKER_REQUIRED"

    accepted = make_profile(marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED)
    assert accepted.required_marker_ids == ("M_CUSTOMIZATION",)

    optional_marker = make_marker("M_OPTIONAL", marker_type=MarkerType.PROFILE_ID)
    with pytest.raises(ValueError) as optional_only:
        make_profile(
            marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
            required_marker_ids=(),
            optional_marker_ids=(optional_marker.marker_id,),
            detection_markers=(make_marker(), optional_marker),
        )
    assert str(optional_only.value) == "ANY_REQUIRED_MARKER_REQUIRED"


def test_any_required_planned_profile_without_sources_stays_documentary():
    """Le PLANNED non sourcé garde ses ensembles vides sous ANY_REQUIRED et conserve son erreur
    historique lorsqu'il déclare malgré tout des marqueurs."""
    documentary = make_profile(
        profile_id="PLANNED_ANY_REQUIRED",
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.NOT_STARTED,
        marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
        normative_source_refs=(),
        required_marker_ids=(),
        detection_markers=(),
        composite_marker_expression=None,
    )
    assert documentary.required_marker_ids == ()
    assert documentary.detection_markers == ()
    assert documentary.composite_marker_expression is None

    with pytest.raises(ValueError) as declared_markers:
        make_profile(
            profile_status=ProfileStatus.PLANNED,
            max_validation_level=ValidationLevel.NOT_STARTED,
            marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
            normative_source_refs=(),
            required_marker_ids=(),
        )
    assert str(declared_markers.value) == "PLANNED_PROFILE_MUST_HAVE_EMPTY_MARKERS"


# ============================================================
# Contrats critiques
# ============================================================

def test_schema_resolution_has_exactly_five_fields():
    """SchemaResolution expose exactement cinq champs, dans l'ordre canonique."""
    names = [field.name for field in dataclasses.fields(SchemaResolution)]
    assert names == ["schema_ref", "xsd_path", "syntax_version", "supported", "reason"]


def test_schema_resolution_has_no_normative_or_code_list_fields():
    """SchemaResolution ne porte ni provenance normative, ni code list, ni inventaire."""
    names = {field.name for field in dataclasses.fields(SchemaResolution)}
    for forbidden in ("normative", "code_list", "source", "inventory", "resource", "hash"):
        assert not any(forbidden in name for name in names)


def test_detection_result_reason_uses_detection_reason():
    """DetectionResult.reason est typé DetectionReason | None."""
    hint = get_type_hints(DetectionResult)["reason"]
    assert set(get_args(hint)) == {DetectionReason, type(None)}
    assert make_detection_result(reason=DetectionReason.UNKNOWN_PROFILE).reason is (
        DetectionReason.UNKNOWN_PROFILE
    )


def test_resolution_results_use_resolution_reason():
    """Les trois résultats de résolution utilisent ResolutionReason | None."""
    for dataclass_type in RESOLUTION_DATACLASSES:
        hint = get_type_hints(dataclass_type)["reason"]
        assert set(get_args(hint)) == {ResolutionReason, type(None)}


def test_ambiguous_profile_reason_is_typed():
    """AMBIGUOUS_PROFILE est une raison de détection typée, absente de ResolutionReason."""
    detection = make_detection_result(
        resolved_profile_id=None,
        reason=DetectionReason.AMBIGUOUS_PROFILE,
    )
    assert isinstance(detection.reason, DetectionReason)
    assert detection.reason.value == "AMBIGUOUS_PROFILE"
    assert not hasattr(ResolutionReason, "AMBIGUOUS_PROFILE")
    assert hasattr(DetectionReason, "PROFILE_MARKERS_INSUFFICIENT")
    assert not hasattr(ResolutionReason, "PROFILE_MARKERS_INSUFFICIENT")


def test_profile_definition_has_no_xsd_path_or_parser_callable():
    """ProfileDefinition ne porte ni chemin XSD concret ni callable parser."""
    hints = get_type_hints(ProfileDefinition)
    assert "xsd_path" not in hints
    assert not any("parser" in name for name in hints)
    assert not any("Callable" in str(hint) for hint in hints.values())
    assert hints["schema_ref"] is not None


# ============================================================
# Immutabilité, égalité et sérialisation
# ============================================================

def test_resolution_dataclasses_are_immutable():
    """Les résultats de résolution et de détection refusent toute réaffectation."""
    schema = SchemaResolution(None, None, SyntaxVersion.UNKNOWN, False, ResolutionReason.OK)
    with pytest.raises(dataclasses.FrozenInstanceError):
        schema.supported = True

    parser = ParserResolution(None, False, ResolutionReason.PARSER_NOT_AVAILABLE)
    with pytest.raises(dataclasses.FrozenInstanceError):
        parser.parser_id = "UBL"

    ruleset = RulesetResolution((), (), False, ResolutionReason.RULESET_NOT_IMPLEMENTED)
    with pytest.raises(dataclasses.FrozenInstanceError):
        ruleset.supported = True

    with pytest.raises(dataclasses.FrozenInstanceError):
        make_detection_result().resolved_profile_id = "AUTRE"


def test_all_multiprofile_dataclasses_are_frozen():
    """Toutes les dataclasses R3 sont déclarées frozen=True."""
    for dataclass_type in R3_DATACLASSES:
        assert dataclasses.is_dataclass(dataclass_type)
        assert dataclass_type.__dataclass_params__.frozen is True


def test_dataclass_equality_and_hash():
    """Les dataclasses R3 sont comparables et hachables à valeurs égales."""
    assert make_detection_result() == make_detection_result()
    assert hash(make_detection_result()) == hash(make_detection_result())
    assert len({make_detection_result(), make_detection_result()}) == 1
    assert make_detection_result() != make_detection_result(resolved_profile_id=None)
    assert make_marker() == make_marker()
    assert make_profile() == make_profile()


def test_detection_result_serialization():
    """La sérialisation est déterministe : Enum -> .value, None explicite, tuples -> listes."""
    detection = make_detection_result(
        profile_id_value=None,
        reason=DetectionReason.PROFILE_MARKERS_INSUFFICIENT,
    )
    payload = _to_serializable(detection)

    assert list(payload.keys()) == [
        "container_format",
        "syntax",
        "syntax_version",
        "document_type",
        "customization_id",
        "profile_id_value",
        "resolved_profile_id",
        "matched_markers",
        "reason",
    ]
    assert payload["container_format"] == "XML"
    assert payload["syntax"] == "UBL"
    assert payload["reason"] == "PROFILE_MARKERS_INSUFFICIENT"
    assert payload["profile_id_value"] is None
    assert payload["matched_markers"] == ["M_CUSTOMIZATION"]
    assert not any(isinstance(value, Enum) for value in payload.values())

    encoded = json.dumps(payload)
    assert json.loads(encoded) == payload
    assert '"profile_id_value": null' in encoded
    assert _to_serializable(detection) == payload


def test_nested_serialization_is_deterministic():
    """La sérialisation traverse les dataclasses imbriquées sans ordre aléatoire."""
    payload = _to_serializable(make_profile())
    assert payload["profile_status"] == "PARTIALLY_SUPPORTED"
    assert payload["max_validation_level"] == "XSD_ONLY"
    assert payload["composite_marker_expression"] is None
    assert payload["detection_markers"][0]["match_mode"] == "EXACT"
    assert payload["detection_markers"][0]["conflict_group"] is None
    assert json.loads(json.dumps(payload)) == payload


# ============================================================
# Conteneurs immuables et types pilotant les invariants
# ============================================================

def test_tuple_fields_reject_list_containers():
    """Un champ déclaré tuple refuse une liste, sans conversion silencieuse."""
    with pytest.raises(ValueError) as expression_error:
        make_expression(all_of=["M_CUSTOMIZATION"])
    assert str(expression_error.value) == "TUPLE_FIELD_REQUIRED"

    with pytest.raises(ValueError) as profile_error:
        make_profile(optional_marker_ids=[])
    assert str(profile_error.value) == "TUPLE_FIELD_REQUIRED"

    with pytest.raises(ValueError) as detection_error:
        make_detection_result(matched_markers=["M_CUSTOMIZATION"])
    assert str(detection_error.value) == "TUPLE_FIELD_REQUIRED"

    with pytest.raises(ValueError) as resolution_error:
        RulesetResolution([], (), False, ResolutionReason.RULESET_NOT_IMPLEMENTED)
    assert str(resolution_error.value) == "TUPLE_FIELD_REQUIRED"


def test_external_list_cannot_mutate_marker_sets_after_construction():
    """Une liste externe ne peut pas être conservée par le modèle puis mutée pour
    contourner l'unicité des rôles ou vider une expression composite."""
    marker = make_marker()
    optional_ids = []
    with pytest.raises(ValueError):
        make_profile(optional_marker_ids=optional_ids)
    optional_ids.append(marker.marker_id)

    profile = make_profile()
    assert profile.optional_marker_ids == ()
    assert profile.required_marker_ids == (marker.marker_id,)

    all_of = ["M_CUSTOMIZATION"]
    with pytest.raises(ValueError):
        make_expression(all_of=all_of)
    all_of.clear()

    expression = make_expression(all_of=("M_CUSTOMIZATION",))
    assert expression.all_of == ("M_CUSTOMIZATION",)


def test_tuple_fields_accept_valid_tuples():
    """Les constructions valides en tuples restent acceptées et conservent le type tuple."""
    profile = make_profile()
    for value in (
        profile.required_marker_ids,
        profile.optional_marker_ids,
        profile.forbidden_marker_ids,
        profile.declared_rulesets,
        profile.detection_markers,
        profile.forbidden_markers,
        profile.normative_source_refs,
    ):
        assert isinstance(value, tuple)

    assert isinstance(make_detection_result().matched_markers, tuple)
    assert RulesetResolution((), ("R1",), True, ResolutionReason.OK).executable_rulesets == ("R1",)


def test_invariant_types_reject_raw_strings():
    """marker_combination_policy et profile_status exigent leurs enums canoniques."""
    with pytest.raises(ValueError) as policy_error:
        make_profile(marker_combination_policy="COMPOSITE")
    assert str(policy_error.value) == "MARKER_COMBINATION_POLICY_REQUIRED"

    with pytest.raises(ValueError) as status_error:
        make_profile(profile_status="PLANNED")
    assert str(status_error.value) == "PROFILE_STATUS_REQUIRED"

    with pytest.raises(ValueError):
        make_profile(marker_combination_policy=None)


def test_canonical_enums_still_drive_invariants():
    """Les enums canoniques continuent de piloter les branches COMPOSITE et PLANNED."""
    with pytest.raises(ValueError) as composite_error:
        make_profile(marker_combination_policy=MarkerCombinationPolicy.COMPOSITE)
    assert str(composite_error.value) == "COMPOSITE_EXPRESSION_REQUIRED"

    with pytest.raises(ValueError) as planned_error:
        make_profile(profile_status=ProfileStatus.PLANNED, normative_source_refs=())
    assert str(planned_error.value) == "PLANNED_PROFILE_MUST_HAVE_EMPTY_MARKERS"


# ============================================================
# Unicité des types canoniques
# ============================================================

def test_canonical_types_are_defined_once_in_profiles_models():
    """Chaque type canonique R3 est défini une seule fois et importé depuis profiles.models."""
    canonical_names = [
        "ContainerFormat", "SyntaxType", "SyntaxVersion", "DocumentType",
        "ProfileStatus", "ValidationLevel", "XsdStatus", "ProcessingStatus",
        "ComplianceStatus", "DetectionReason", "ResolutionReason", "MarkerType",
        "MarkerMatchMode", "MarkerCombinationPolicy", "CompositeMarkerExpression",
        "ProfileMarkerDefinition", "RulesetDefinition", "ProfileDefinition",
        "DetectionResult", "SchemaResolution", "ParserResolution", "RulesetResolution",
    ]
    for name in canonical_names:
        declared = getattr(models, name)
        assert declared.__module__ == "profiles.models"
        assert declared.__name__ == name
        assert declared is sys.modules["profiles.models"].__dict__[name]

    defined_types = [
        obj for obj in vars(models).values()
        if isinstance(obj, type) and obj.__module__ == "profiles.models"
    ]
    assert len(defined_types) == len(canonical_names)
    assert len({obj.__name__ for obj in defined_types}) == len(defined_types)


def test_ruleset_definition_is_a_type_contract_only():
    """RulesetDefinition est un contrat de type R3 : aucun registry ni instance au niveau module."""
    names = [field.name for field in dataclasses.fields(RulesetDefinition)]
    assert names == [
        "ruleset_id", "kind", "syntaxes", "document_types", "compatible_profile_ids",
        "required_parser_ids", "required_model_types", "implementation_ids",
        "code_list_refs", "normative_source_refs", "order", "enabled",
    ]
    module_instances = [
        value for value in vars(models).values()
        if isinstance(value, R3_DATACLASSES)
    ]
    assert module_instances == []
    assert not any("REGISTRY" in name.upper() for name in vars(models))
