# tests/test_profile_registry.py
# Tests du registry profils (R4) : unicité, statuts honnêtes, cohérence
# syntaxe/type/schema_ref, autorité runtime unique.
# Correctif R4 : compatibilité ruleset/profil (A), garde SUPPORTED honnête (B),
# PLANNED sourcé autorisé à porter des marqueurs (C), chemins portables (D).
# Correctif R4 n°2 : gate SUPPORTED vérifiable (parser/modèle/code lists/tous
# les rulesets déclarés), Peppol ProfileID seul non déclaré comme combinaison
# suffisante, container/syntaxe explicitement exhaustif (pas d'autorisation
# implicite par absence de clé).

import pytest

import profiles.registry as registry
from profiles.models import (
    ContainerFormat,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
    RulesetDefinition,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
)
from profiles.registry import (
    UNKNOWN_OUTCOME_CODES,
    CodeListDescriptor,
    ResourceDescriptor,
    ResourceInventory,
    check_container_syntax_compatible,
    check_ruleset_compatible_with_profile,
    check_supported_profile_requirements,
    check_syntax_version_compatible,
    get_profile,
    list_profiles,
    validate_registry,
)

_LEVELS_REQUIRING_DECLARED_RULESETS = (
    ValidationLevel.SEMANTIC_RULES,
    ValidationLevel.FULL_PIPELINE,
)


def _base_profile_kwargs(**overrides: object) -> dict:
    values: dict = {
        "profile_id": "SYNTH_PROFILE",
        "label": "Profil synthétique de test",
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "schema_ref": "SYNTH_SCHEMA",
        "declared_rulesets": (),
        "profile_status": ProfileStatus.PLANNED,
        "max_validation_level": ValidationLevel.XSD_ONLY,
        "marker_combination_policy": MarkerCombinationPolicy.ALL_REQUIRED,
        "required_marker_ids": (),
        "optional_marker_ids": (),
        "forbidden_marker_ids": (),
        "detection_markers": (),
        "forbidden_markers": (),
        "normative_source_refs": (),
        "composite_marker_expression": None,
    }
    values.update(overrides)
    return values


def _synth_ruleset(**overrides: object) -> RulesetDefinition:
    values: dict = {
        "ruleset_id": "SYNTH_RULESET",
        "kind": "SPECIFIC",
        "syntaxes": (SyntaxType.UBL,),
        "document_types": (DocumentType.INVOICE,),
        "compatible_profile_ids": ("SYNTH_PROFILE",),
        "required_parser_ids": (),
        "required_model_types": (),
        "implementation_ids": (),
        "code_list_refs": (),
        "normative_source_refs": (),
        "order": 999,
        "enabled": False,
    }
    values.update(overrides)
    return RulesetDefinition(**values)  # type: ignore[arg-type]


def test_registry_contains_exactly_fourteen_profiles():
    assert len(list_profiles()) == 14


def test_registry_ids_unique():
    ids = [p.profile_id for p in list_profiles()]
    assert len(ids) == len(set(ids))


def test_unknown_outcomes_are_not_registered_profiles():
    assert len(UNKNOWN_OUTCOME_CODES) == 3
    registered_ids = {p.profile_id for p in list_profiles()}
    for outcome_code in UNKNOWN_OUTCOME_CODES:
        assert outcome_code not in registered_ids
        try:
            get_profile(outcome_code)
        except KeyError as exc:
            assert "PROFILE_NOT_REGISTERED" in str(exc)
        else:
            raise AssertionError(f"{outcome_code} must not be a registered profile_id")


def test_get_profile_unknown_raises_key_error():
    try:
        get_profile("NOT_A_REAL_PROFILE")
    except KeyError as exc:
        assert "PROFILE_NOT_REGISTERED" in str(exc)
    else:
        raise AssertionError("Expected KeyError for unknown profile_id")


def test_schema_ref_is_unique_and_non_empty_for_every_profile():
    schema_refs = [p.schema_ref for p in list_profiles()]
    assert all(schema_refs)
    assert len(schema_refs) == len(set(schema_refs))


def test_syntax_and_document_type_are_always_known():
    for profile in list_profiles():
        assert profile.syntax is not SyntaxType.UNKNOWN
        assert profile.document_type is not DocumentType.UNKNOWN


def test_credit_note_profiles_never_declare_invoice_only_rulesets():
    invoice_only_rulesets = {"AIFE_BASE_INVOICE_V3_19"}
    for profile in list_profiles():
        if profile.document_type is DocumentType.CREDIT_NOTE:
            assert not (set(profile.declared_rulesets) & invoice_only_rulesets)


def test_declared_rulesets_reference_known_ruleset_ids():
    from rules.ruleset_registry import list_rulesets

    known_ids = {r.ruleset_id for r in list_rulesets()}
    for profile in list_profiles():
        for ruleset_id in profile.declared_rulesets:
            assert ruleset_id in known_ids


def test_aife_base_ubl_invoice_declares_only_v3_19_baseline_during_foundation():
    profile = get_profile("AIFE_BASE_UBL_INVOICE")
    assert profile.declared_rulesets == ("AIFE_BASE_INVOICE_V3_19",)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.max_validation_level is ValidationLevel.FULL_PIPELINE


def test_planned_profiles_without_source_carry_no_fictitious_markers_or_capabilities():
    """PLANNED sans normative_source_refs : marqueurs/capacités forcés vides."""
    for profile in list_profiles():
        if profile.profile_status is not ProfileStatus.PLANNED:
            continue
        if profile.normative_source_refs:
            continue
        assert profile.detection_markers == ()
        assert profile.forbidden_markers == ()
        assert profile.required_marker_ids == ()
        assert profile.optional_marker_ids == ()
        assert profile.forbidden_marker_ids == ()
        assert profile.composite_marker_expression is None


def test_planned_peppol_profiles_keep_profileid_knowledge_but_no_sufficient_combination():
    """Correctif R4 n°2 §4 : ProfileID seul (R001/R007) n'est pas une combinaison
    suffisante (CustomizationID/R004 manquant) ; les marqueurs restent vides et
    le profil demeure PLANNED. La connaissance partielle reste documentée via
    normative_source_refs, sans être présentée comme une détection qualifiée.

    R15-b — attendu actualisé pour PEPPOL_BIS_UBL_INVOICE seulement (avant : même
    état PLANNED sans marqueur que l'avoir). Décision BT-24 : la combinaison
    suffisante officielle est déclarée — CustomizationID (R004) ET ProfileID
    (R001/R007). L'invariant d'origine reste vrai et vérifié : ProfileID seul
    n'est jamais une combinaison suffisante. L'avoir Peppol est inchangé.

    R19 — attendu actualisé pour PEPPOL_BIS_UBL_CREDITNOTE (avant : PLANNED,
    aucun marqueur, politique ALL_REQUIRED, seule la référence historique
    déclarée). L'avoir Peppol déclare la même condition R004 que la facture et
    le seul processus Billing 01 ; l'invariant d'origine reste vrai et vérifié :
    ProfileID seul n'est jamais une combinaison suffisante (CustomizationID R004
    requis, dans all_of)."""
    for profile_id in ("PEPPOL_BIS_UBL_CREDITNOTE",):
        profile = get_profile(profile_id)
        assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
        # R20, lot 1 — attendu actualisé (avant : plafond PARSED) : la composition de l'avoir Peppol s'exécute.
        assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
        assert registry.PEPPOL_PROFILEID_SOURCE_REF in profile.normative_source_refs   # connaissance conservée
        assert len(profile.normative_source_refs) == 3
        assert profile.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
        assert profile.required_marker_ids == ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004",)
        assert profile.composite_marker_expression.all_of == profile.required_marker_ids
        assert profile.composite_marker_expression.any_of == ("MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01",)
        assert profile.forbidden_marker_ids == ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_NOT_R004",)
        assert profile.optional_marker_ids == ()
    invoice = get_profile("PEPPOL_BIS_UBL_INVOICE")
    assert invoice.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R16-b lot 1 — attendu actualisé (avant : plafond PARSED) : la composition déclarée s'exécute.
    assert invoice.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert registry.PEPPOL_PROFILEID_SOURCE_REF in invoice.normative_source_refs   # connaissance historique conservée
    assert len(invoice.normative_source_refs) == 3
    assert invoice.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
    expression = invoice.composite_marker_expression
    by_id = {marker.marker_id: marker for marker in invoice.detection_markers}
    # ProfileID seul ne suffit pas : le marqueur CustomizationID est exigé (all_of et « requis »).
    assert invoice.required_marker_ids == expression.all_of == ("MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004",)
    assert by_id[expression.all_of[0]].marker_type is MarkerType.CUSTOMIZATION_ID
    assert len(expression.any_of) == 4 and expression.none_of == ()
    assert all(by_id[marker_id].marker_type is MarkerType.PROFILE_ID for marker_id in expression.any_of)
    assert set(by_id) == set(expression.all_of) | set(expression.any_of)
    # Un seul marqueur interdit : le complément exact de R004, sur le même élément.
    assert invoice.forbidden_marker_ids == ("MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_NOT_R004",)
    (forbidden,) = invoice.forbidden_markers
    assert forbidden.marker_id == invoice.forbidden_marker_ids[0]
    assert forbidden.marker_type is MarkerType.CUSTOMIZATION_ID and invoice.optional_marker_ids == ()


def test_no_profile_is_supported_without_active_schema_and_applicable_rulesets():
    for profile in list_profiles():
        if profile.profile_status is not ProfileStatus.SUPPORTED:
            continue
        inventory = registry.load_resource_inventory()
        resource = inventory.resources.get(profile.schema_ref)
        assert resource is not None and resource.enabled
        if profile.max_validation_level in _LEVELS_REQUIRING_DECLARED_RULESETS:
            assert profile.declared_rulesets


def test_validate_registry_passes():
    validate_registry()  # ne doit lever aucune exception


def test_registry_has_no_yaml_dependency():
    assert "yaml" not in dir(registry)
    first_call = get_profile("AIFE_BASE_UBL_INVOICE")
    second_call = get_profile("AIFE_BASE_UBL_INVOICE")
    assert first_call == second_call


# ============================================================
# Correction A — compatibilité ruleset/profil et container/syntaxe/version
# ============================================================

def test_ruleset_declared_for_wrong_document_type_is_rejected():
    profile = ProfileDefinition(**_base_profile_kwargs(document_type=DocumentType.CREDIT_NOTE))
    ruleset = _synth_ruleset(document_types=(DocumentType.INVOICE,))
    with pytest.raises(ValueError, match="DECLARED_RULESET_DOCUMENT_TYPE_INCOMPATIBLE"):
        check_ruleset_compatible_with_profile(profile, ruleset)


def test_aife_base_bundle_declared_on_peppol_profile_is_rejected():
    profile = ProfileDefinition(**_base_profile_kwargs(profile_id="PEPPOL_BIS_UBL_INVOICE"))
    aife_ruleset = _synth_ruleset(
        ruleset_id="AIFE_BASE_INVOICE_V3_19",
        compatible_profile_ids=("AIFE_BASE_UBL_INVOICE",),
    )
    with pytest.raises(ValueError, match="DECLARED_RULESET_PROFILE_NOT_COMPATIBLE"):
        check_ruleset_compatible_with_profile(profile, aife_ruleset)


def test_ubl_ruleset_declared_with_cii_profile_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            syntax=SyntaxType.CII,
            syntax_version=SyntaxVersion.CII_D22B,
            container_format=ContainerFormat.XML,
        )
    )
    ubl_ruleset = _synth_ruleset(syntaxes=(SyntaxType.UBL,))
    with pytest.raises(ValueError, match="DECLARED_RULESET_SYNTAX_INCOMPATIBLE"):
        check_ruleset_compatible_with_profile(profile, ubl_ruleset)


def test_cii_ruleset_declared_with_ubl_profile_is_rejected():
    profile = ProfileDefinition(**_base_profile_kwargs())
    cii_ruleset = _synth_ruleset(syntaxes=(SyntaxType.CII,))
    with pytest.raises(ValueError, match="DECLARED_RULESET_SYNTAX_INCOMPATIBLE"):
        check_ruleset_compatible_with_profile(profile, cii_ruleset)


def test_ubl_syntax_with_cii_d22b_version_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.CII_D22B)
    )
    with pytest.raises(ValueError, match="PROFILE_SYNTAX_VERSION_INCOMPATIBLE"):
        check_syntax_version_compatible(profile)


def test_incompatible_container_and_syntax_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            container_format=ContainerFormat.FACTURX_PDF_A3,
            syntax=SyntaxType.UBL,
        )
    )
    with pytest.raises(ValueError, match="PROFILE_CONTAINER_SYNTAX_INCOMPATIBLE"):
        check_container_syntax_compatible(profile)


def test_real_registry_ruleset_and_syntax_combinations_are_all_compatible():
    """Aucune régression : les 14 profils réels restent tous conformes."""
    from rules.ruleset_registry import list_rulesets

    ruleset_lookup = {r.ruleset_id: r for r in list_rulesets()}
    for profile in list_profiles():
        check_container_syntax_compatible(profile)
        check_syntax_version_compatible(profile)
        for ruleset_id in profile.declared_rulesets:
            check_ruleset_compatible_with_profile(profile, ruleset_lookup[ruleset_id])


# ============================================================
# Correction B — gate SUPPORTED vérifiable (correctif R4 n°2 §3)
# ============================================================
# Table exigence -> preuve exploitable -> contrôle prévu -> comportement si
# absente : voir profiles/registry.py (commentaire au-dessus de
# check_supported_profile_requirements) et le rapport R4_CORRECTIF_2_*.md §3.
# Axes non couverts par construction (aucune preuve exploitable sans étendre un
# contrat R3 ou construire une architecture future, toutes deux interdites ce
# correctif) : disponibilité runtime réelle du parser/modèle au-delà de leur
# déclaration, samples requis, preuve de tests. Ces axes ne sont donc PAS
# testés ici : les tester impliquerait de fabriquer un mécanisme ad hoc.

def _synth_inventory(*, enabled: bool, code_lists: dict | None = None) -> ResourceInventory:
    descriptor = ResourceDescriptor(
        resource_id="SYNTH_SCHEMA",
        logical_ref="SYNTH_SCHEMA",
        relative_path="schemas/F1BASE_UBL-invoice-2.1.xsd",
        sha256="cdbb37dda9c486c37b13d964477a014be0ecd6a0e65d35000cf7a12ce9770b5e",
        version="2.1",
        source_ref=None,
        enabled=enabled,
    )
    return ResourceInventory(
        resources={"SYNTH_SCHEMA": descriptor}, code_lists=code_lists or {}
    )


def _fully_valid_ruleset(**overrides: object) -> RulesetDefinition:
    defaults: dict = {
        "enabled": True,
        "implementation_ids": ("SYNTH_IMPL",),
        "required_parser_ids": ("synth_parser",),
        "required_model_types": ("SynthModel",),
        "code_list_refs": (),
    }
    defaults.update(overrides)
    return _synth_ruleset(**defaults)


def test_supported_profile_without_active_schema_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.XSD_ONLY,
        )
    )
    inventory = _synth_inventory(enabled=False)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_MISSING_ACTIVE_SCHEMA"):
        check_supported_profile_requirements(profile, inventory, {})


def test_supported_xsd_only_profile_is_not_rejected_for_missing_rulesets():
    """XSD_ONLY n'exige ni parser/ruleset métier (aucune SUPPORTED_PROFILE_
    MISSING_RULESETS) ; la candidature est néanmoins refusée au motif du refus
    conservateur final (correctif R4 n°4 §3), faute de preuve de livraison."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.XSD_ONLY,
            declared_rulesets=(),
        )
    )
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE"):
        check_supported_profile_requirements(profile, inventory, {})


def test_supported_parsed_level_without_declared_rulesets_is_not_rejected_structurally():
    """Correctif R4 n°3 §3.B : PARSED sans ruleset déclaré n'est jamais rejeté
    pour SUPPORTED_PROFILE_MISSING_RULESETS (le registre ne peut pas exiger un
    ruleset métier uniquement pour vérifier des métadonnées qui n'existent que
    sur un ruleset). La candidature est néanmoins refusée par le refus
    conservateur final (correctif R4 n°4 §3), faute de preuve de livraison."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.PARSED,
            declared_rulesets=(),
        )
    )
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE"):
        check_supported_profile_requirements(profile, inventory, {})


def test_supported_profile_with_parser_not_declared_is_rejected():
    """Schéma actif et hashé valide, mais parser requis absent -> refus."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.PARSED,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(required_parser_ids=())
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_PARSER_NOT_DECLARED"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_profile_with_model_type_not_declared_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.PARSED,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(required_model_types=())
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_MODEL_TYPE_NOT_DECLARED"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_full_pipeline_ruleset_disabled_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(enabled=False)
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_RULESET_NOT_ENABLED"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_full_pipeline_ruleset_without_implementation_ids_is_rejected():
    """Identifiant d'implémentation non disponible -> refus."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(implementation_ids=())
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_RULESET_IMPLEMENTATION_MISSING"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_profile_with_two_rulesets_one_disabled_is_rejected():
    """Défaut corrigé : un seul ruleset activé ne suffit plus si un autre requis
    est désactivé (auparavant accepté à tort)."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET_OK", "SYNTH_RULESET_DISABLED"),
        )
    )
    ruleset_ok = _fully_valid_ruleset(ruleset_id="SYNTH_RULESET_OK")
    ruleset_disabled = _fully_valid_ruleset(ruleset_id="SYNTH_RULESET_DISABLED", enabled=False)
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_RULESET_NOT_ENABLED"):
        check_supported_profile_requirements(
            profile,
            inventory,
            {"SYNTH_RULESET_OK": ruleset_ok, "SYNTH_RULESET_DISABLED": ruleset_disabled},
        )


def test_supported_profile_with_unknown_declared_ruleset_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.PARSED,
            declared_rulesets=("MISSING_RULESET",),
        )
    )
    inventory = _synth_inventory(enabled=True)
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_RULESET_UNKNOWN"):
        check_supported_profile_requirements(profile, inventory, {})


def test_supported_profile_with_missing_code_list_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(code_list_refs=("SYNTH_CODELIST",))
    inventory = _synth_inventory(enabled=True, code_lists={})
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_CODE_LIST_MISSING"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_profile_with_disabled_code_list_is_rejected():
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    ruleset = _fully_valid_ruleset(code_list_refs=("SYNTH_CODELIST",))
    disabled_code_list = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="schemas/common/does_not_matter.gc",
        sha256="0" * 64,
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=False,
    )
    inventory = _synth_inventory(enabled=True, code_lists={"SYNTH_CODELIST": disabled_code_list})
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_CODE_LIST_MISSING"):
        check_supported_profile_requirements(profile, inventory, {"SYNTH_RULESET": ruleset})


def test_supported_profile_with_all_static_prerequisites_satisfied_is_still_refused():
    """Correctif R4 n°4 §3 : même lorsque tous les prérequis statiques sont
    satisfaits (schéma, rulesets, parser/modèle, code lists), la candidature
    SUPPORTED est refusée faute de mécanisme autorisé prouvant la livraison.
    Le code list réutilise un fichier réel du dépôt (schemas/common/) et son
    hash réel (correctif R4 n°3 §3.C)."""
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.SUPPORTED,
            max_validation_level=ValidationLevel.FULL_PIPELINE,
            declared_rulesets=("SYNTH_RULESET",),
        )
    )
    enabled_code_list = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="schemas/common/UBL-CoreComponentParameters-2.1.xsd",
        sha256="8be3379dbdcbcc7802fafdd16bac72c48fff1c0bb364213a31a17911dd06100b",
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    ruleset = _fully_valid_ruleset(code_list_refs=("SYNTH_CODELIST",))
    inventory = _synth_inventory(enabled=True, code_lists={"SYNTH_CODELIST": enabled_code_list})
    with pytest.raises(ValueError, match="SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE"):
        check_supported_profile_requirements(
            profile, inventory, {"SYNTH_RULESET": ruleset}
        )


# ============================================================
# Correction C — PLANNED sourcé peut porter des marqueurs qualifiés
# ============================================================

def test_planned_profile_with_sources_may_carry_qualified_markers():
    marker = ProfileMarkerDefinition(
        marker_id="SYNTH_MARKER",
        marker_type=MarkerType.PROFILE_ID,
        value="urn:test:synthetic",
        match_mode=MarkerMatchMode.EXACT,
        source_id="SYNTH_SOURCE",
        source_version="1.0",
    )
    profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_status=ProfileStatus.PLANNED,
            normative_source_refs=("SYNTH_SOURCE_REF",),
            marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
            required_marker_ids=("SYNTH_MARKER",),
            detection_markers=(marker,),
        )
    )
    assert profile.detection_markers == (marker,)


def test_planned_profile_without_sources_still_rejects_fictitious_markers():
    marker = ProfileMarkerDefinition(
        marker_id="SYNTH_MARKER",
        marker_type=MarkerType.PROFILE_ID,
        value="urn:test:synthetic",
        match_mode=MarkerMatchMode.EXACT,
        source_id="SYNTH_SOURCE",
        source_version="1.0",
    )
    with pytest.raises(ValueError, match="PLANNED_PROFILE_MUST_HAVE_EMPTY_MARKERS"):
        ProfileDefinition(
            **_base_profile_kwargs(
                profile_status=ProfileStatus.PLANNED,
                normative_source_refs=(),
                marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
                required_marker_ids=("SYNTH_MARKER",),
                detection_markers=(marker,),
            )
        )


# ============================================================
# Correction D — chemins portables, indépendants de l'OS hôte
# ============================================================

@pytest.mark.parametrize(
    "unsafe_path",
    [
        "/etc/passwd",
        "C:\\Windows\\System32\\drivers\\etc\\hosts",
        "D:/secrets.txt",
        "C:relative.file",
        "\\\\server\\share\\file.xsd",
        "//server/share/file.xsd",
    ],
)
def test_reject_unsafe_relative_path_rejects_portable_absolute_forms(unsafe_path):
    with pytest.raises(ValueError, match="RESOURCE_PATH_ABSOLUTE_REJECTED"):
        registry._reject_unsafe_relative_path(unsafe_path)


def test_reject_unsafe_relative_path_accepts_normal_relative_path():
    registry._reject_unsafe_relative_path("schemas/F1BASE_UBL-invoice-2.1.xsd")  # ne lève rien


# ============================================================
# Correctif R4 n°4 §4 — validate() rejette les chemins absolus avant
# résolution, même s'ils désignent un fichier réellement sous project_root
# (le confinement seul ne garantit pas qu'un chemin est relatif)
# ============================================================

_ABSOLUTE_FORMS = (
    "/etc/passwd",
    "C:\\Windows\\file.xsd",
    "D:/absolute/file.xsd",
    "C:relative.file",
    "\\\\server\\share\\file.xsd",
    "//server/share/file.xsd",
)


@pytest.mark.parametrize("unsafe_path", _ABSOLUTE_FORMS)
def test_resource_descriptor_validate_rejects_absolute_forms_before_resolution(
    unsafe_path, tmp_path
):
    descriptor = ResourceDescriptor(
        resource_id="SYNTH_SCHEMA",
        logical_ref="SYNTH_SCHEMA",
        relative_path=unsafe_path,
        sha256="0" * 64,
        version="1.0",
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_PATH_ABSOLUTE_REJECTED"):
        descriptor.validate(tmp_path)


@pytest.mark.parametrize("unsafe_path", _ABSOLUTE_FORMS)
def test_code_list_descriptor_validate_rejects_absolute_forms_before_resolution(
    unsafe_path, tmp_path
):
    descriptor = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path=unsafe_path,
        sha256="0" * 64,
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_PATH_ABSOLUTE_REJECTED"):
        descriptor.validate(tmp_path)


def test_resource_descriptor_validate_rejects_absolute_path_pointing_inside_project(tmp_path):
    """Le confinement seul ne suffit pas : un chemin ABSOLU désignant un fichier
    réellement sous project_root reste rejeté avant toute résolution (correctif
    R4 n°4 §4). Le même fichier désigné par un chemin relatif reste accepté."""
    real_file = tmp_path / "schema.xsd"
    real_file.write_text("<schema/>", encoding="utf-8")
    real_hash = registry.compute_sha256(real_file)

    absolute_descriptor = ResourceDescriptor(
        resource_id="SYNTH_SCHEMA",
        logical_ref="SYNTH_SCHEMA",
        relative_path=str(real_file),
        sha256=real_hash,
        version="1.0",
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_PATH_ABSOLUTE_REJECTED"):
        absolute_descriptor.validate(tmp_path)

    relative_descriptor = ResourceDescriptor(
        resource_id="SYNTH_SCHEMA",
        logical_ref="SYNTH_SCHEMA",
        relative_path="schema.xsd",
        sha256=real_hash,
        version="1.0",
        source_ref=None,
        enabled=True,
    )
    assert relative_descriptor.validate(tmp_path) == real_file.resolve()


@pytest.mark.parametrize(
    "descriptor_factory",
    [
        lambda path: ResourceDescriptor(
            resource_id="SYNTH_SCHEMA",
            logical_ref="SYNTH_SCHEMA",
            relative_path=path,
            sha256="0" * 64,
            version="1.0",
            source_ref=None,
            enabled=True,
        ),
        lambda path: CodeListDescriptor(
            code_list_id="SYNTH_CODELIST",
            source_id="SYNTH_SOURCE",
            version="1.0",
            relative_path=path,
            sha256="0" * 64,
            value_type="CODE",
            normalization="NONE",
            applicable_profiles=(),
            applicable_rulesets=(),
            applicable_fields=(),
            enabled=True,
        ),
    ],
)
def test_both_descriptors_reject_parent_traversal_outside_project(descriptor_factory, tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    descriptor = descriptor_factory("../outside.file")
    with pytest.raises(ValueError, match="PATH_OUTSIDE_PROJECT"):
        descriptor.validate(project_dir)


# ============================================================
# Correctif R4 n°2 §5 — container/syntaxe explicitement exhaustif
# ============================================================
# Une clé absente de _ALLOWED_CONTAINER_SYNTAXES ne doit jamais valoir
# autorisation implicite. IMAGE, PDF_GENERIC et UNKNOWN n'autorisent aujourd'hui
# aucune syntaxe. Correctif R4 n°3 §3.A : PDF_WITH_EMBEDDED_CII autorise CII
# (structurellement, PDF avec XML CII embarqué) mais reste rejeté avec UBL.

@pytest.mark.parametrize(
    "container_format,syntax",
    [
        (ContainerFormat.IMAGE, SyntaxType.UBL),
        (ContainerFormat.IMAGE, SyntaxType.CII),
        (ContainerFormat.PDF_GENERIC, SyntaxType.UBL),
        (ContainerFormat.PDF_GENERIC, SyntaxType.CII),
        (ContainerFormat.UNKNOWN, SyntaxType.UBL),
        (ContainerFormat.UNKNOWN, SyntaxType.CII),
        (ContainerFormat.PDF_WITH_EMBEDDED_CII, SyntaxType.UBL),
    ],
)
def test_unmapped_or_non_canonical_container_formats_never_allow_any_syntax(
    container_format, syntax
):
    profile = ProfileDefinition(
        **_base_profile_kwargs(container_format=container_format, syntax=syntax)
    )
    with pytest.raises(ValueError, match="PROFILE_CONTAINER_SYNTAX_INCOMPATIBLE"):
        check_container_syntax_compatible(profile)


@pytest.mark.parametrize(
    "container_format,syntax",
    [
        (ContainerFormat.XML, SyntaxType.UBL),
        (ContainerFormat.XML, SyntaxType.CII),
        (ContainerFormat.FACTURX_PDF_A3, SyntaxType.CII),
        (ContainerFormat.PDF_WITH_EMBEDDED_CII, SyntaxType.CII),
    ],
)
def test_canonically_used_container_formats_still_allow_their_declared_syntax(
    container_format, syntax
):
    profile = ProfileDefinition(
        **_base_profile_kwargs(container_format=container_format, syntax=syntax)
    )
    check_container_syntax_compatible(profile)  # ne doit rien lever


def test_validate_profile_set_rejects_injected_invalid_fixture_via_real_path():
    """Vérifie le passage réel par _validate_profile_set()/validate_registry(),
    pas seulement le helper check_container_syntax_compatible() isolé
    (correctif R4 n°2 §5)."""
    invalid_profile = ProfileDefinition(
        **_base_profile_kwargs(
            profile_id="SYNTH_INVALID_CONTAINER_SYNTAX",
            schema_ref="SYNTH_INVALID_CONTAINER_SYNTAX_SCHEMA",
            container_format=ContainerFormat.IMAGE,
            syntax=SyntaxType.UBL,
        )
    )
    with pytest.raises(ValueError, match="PROFILE_CONTAINER_SYNTAX_INCOMPATIBLE"):
        registry._validate_profile_set((*list_profiles(), invalid_profile))


def test_real_registry_still_passes_validate_registry_after_correctif_2():
    validate_registry()  # ne doit rien lever ; aucune régression sur les 14 profils réels


# ============================================================
# Correctif R4 n°3 §3 — statuts réels et validation physique des code lists
# ============================================================

def test_real_registry_statuses_are_exactly_one_partially_supported_and_rest_planned():
    """Aucune régression de statut réel introduite par le correctif n°3 : sur
    les 14 profils réels, exactement AIFE_BASE_UBL_INVOICE est
    PARTIALLY_SUPPORTED, les 13 autres restent PLANNED, et aucun n'est
    SUPPORTED (aucune promotion de statut n'est un objectif de ce correctif)."""
    profiles = list_profiles()
    assert len(profiles) == 14
    supported = [p.profile_id for p in profiles if p.profile_status is ProfileStatus.SUPPORTED]
    partially_supported = [
        p.profile_id for p in profiles if p.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    ]
    planned = [p.profile_id for p in profiles if p.profile_status is ProfileStatus.PLANNED]
    assert supported == []
    # R13 : EN16931_CORE_UBL_CREDITNOTE est livré techniquement ; avant R13 seul
    # AIFE_BASE_UBL_INVOICE était activé (13 PLANNED). R14 lot 1 : son plafond
    # passe de PARSED à SEMANTIC_RULES (premier lot de règles) ; jamais SUPPORTED.
    # R15 : EN16931_CORE_UBL_INVOICE est livré techniquement jusqu'au parsing
    # (plafond PARSED, avant R15 : PLANNED, plafond SEMANTIC_RULES) ; 11 PLANNED
    # (après R13 : 12) ; jamais SUPPORTED. R16-a lot 1 : son plafond passe de
    # PARSED à SEMANTIC_RULES (premier lot de règles) ; jamais SUPPORTED.
    # R15-b — attendu actualisé (avant : trois profils activés, 11 PLANNED) :
    # PEPPOL_BIS_UBL_INVOICE est livré techniquement jusqu'au parsing (plafond
    # PARSED, avant : PLANNED, plafond FULL_PIPELINE) ; 10 PLANNED ; jamais SUPPORTED.
    # R17 — attendu actualisé (avant : quatre profils activés, 10 PLANNED, le profil CII enregistré sous
    # l'identifiant CII_D22B_INVOICE, PLANNED, plafond FULL_PIPELINE) : CII_D16B_INVOICE le remplace en place et
    # est livré techniquement jusqu'au parsing (plafond PARSED) ; 9 PLANNED ; jamais SUPPORTED.
    # R19 — attendu actualisé (avant : cinq profils activés, 9 PLANNED, PEPPOL_BIS_UBL_CREDITNOTE PLANNED) :
    # l'avoir Peppol BIS est livré techniquement jusqu'au parsing (plafond PARSED) ; 8 PLANNED ; jamais SUPPORTED.
    assert partially_supported == [
        "AIFE_BASE_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE",
        "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE", "CII_D16B_INVOICE",
    ]
    assert len(planned) == 8
    assert "CII_D22B_INVOICE" not in {p.profile_id for p in profiles}
    cii = get_profile("CII_D16B_INVOICE")
    # R18, lot 1 — attendu actualisé (avant : plafond PARSED) : plafond SEMANTIC_RULES (premier lot de règles du
    # ruleset EN16931_CORE_CII_INVOICE) ; statut inchangé, jamais SUPPORTED.
    assert cii.max_validation_level is ValidationLevel.SEMANTIC_RULES and cii.schema_ref == "CII_D16B_INVOICE_SCHEMA"
    assert cii.declared_rulesets == ("EN16931_CORE_CII_INVOICE", "CII_D16B_INVOICE")
    assert cii.required_marker_ids == () and cii.detection_markers == ()
    peppol = get_profile("PEPPOL_BIS_UBL_INVOICE")
    # R16-b lot 1 — attendu actualisé (avant : plafond PARSED) : plafond SEMANTIC_RULES (les règles de
    # EN16931_CORE_INVOICE puis un premier lot de règles Peppol) ; statut inchangé, jamais SUPPORTED.
    assert peppol.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert peppol.schema_ref == "PEPPOL_BIS_INVOICE_SCHEMA"
    assert peppol.declared_rulesets == ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE")
    # R19 — attendu actualisé (avant : PLANNED) : support technique livré, plafond PARSED, schéma propre.
    peppol_cn = get_profile("PEPPOL_BIS_UBL_CREDITNOTE")
    assert peppol_cn.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R20, lot 1 — attendu actualisé (avant : plafond PARSED) : plafond SEMANTIC_RULES (les règles de
    # EN16931_CORE_CREDITNOTE puis un premier lot de règles Peppol de l'avoir) ; statut inchangé.
    assert peppol_cn.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert peppol_cn.schema_ref == "PEPPOL_BIS_CREDITNOTE_SCHEMA"
    assert peppol_cn.declared_rulesets == ("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE")
    invoice = get_profile("EN16931_CORE_UBL_INVOICE")
    assert invoice.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert invoice.required_marker_ids == ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)
    assert invoice.schema_ref == "EN16931_UBL_INVOICE_SCHEMA"
    credit_note = get_profile("EN16931_CORE_UBL_CREDITNOTE")
    assert credit_note.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert get_profile("AIFE_BASE_UBL_CREDITNOTE").profile_status is ProfileStatus.PLANNED


def test_code_list_descriptor_validate_accepts_real_file_with_matching_hash(tmp_path):
    """Correctif R4 n°3 §3.C : CodeListDescriptor.validate() suit exactement le
    même contrôle physique que ResourceDescriptor.validate() (confinement,
    présence, hash), avec un fichier temporaire réel de pytest."""
    real_file = tmp_path / "codelist.gc"
    real_file.write_text("SYNTH_CODE;LABEL\n", encoding="utf-8")
    descriptor = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="codelist.gc",
        sha256=registry.compute_sha256(real_file),
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    resolved = descriptor.validate(tmp_path)
    assert resolved == real_file.resolve()


def test_code_list_descriptor_validate_rejects_missing_file(tmp_path):
    descriptor = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="does_not_exist.gc",
        sha256="0" * 64,
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    with pytest.raises(FileNotFoundError, match="CODE_LIST_FILE_MISSING"):
        descriptor.validate(tmp_path)


def test_code_list_descriptor_validate_rejects_hash_mismatch(tmp_path):
    real_file = tmp_path / "codelist.gc"
    real_file.write_text("SYNTH_CODE;LABEL\n", encoding="utf-8")
    descriptor = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="codelist.gc",
        sha256="0" * 64,
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    with pytest.raises(ValueError, match="CODE_LIST_HASH_MISMATCH"):
        descriptor.validate(tmp_path)


def test_code_list_descriptor_validate_rejects_path_outside_project(tmp_path):
    outside_dir = tmp_path / "project"
    outside_dir.mkdir()
    descriptor = CodeListDescriptor(
        code_list_id="SYNTH_CODELIST",
        source_id="SYNTH_SOURCE",
        version="1.0",
        relative_path="../outside.gc",
        sha256="0" * 64,
        value_type="CODE",
        normalization="NONE",
        applicable_profiles=(),
        applicable_rulesets=(),
        applicable_fields=(),
        enabled=True,
    )
    with pytest.raises(ValueError, match="CODE_LIST_PATH_OUTSIDE_PROJECT"):
        descriptor.validate(outside_dir)
