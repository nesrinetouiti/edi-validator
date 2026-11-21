# tests/test_ruleset_resolver.py
# Tests R8 — Ruleset Resolver (rules/ruleset_resolver.py).
#
# Les entrées explicitement résolues (profil fourni, parser supporté, modèle et
# code lists déclarés disponibles par l'appelant) testent le resolver isolé.
# Elles ne prouvent ni détection réelle R5, ni qualification physique des code
# lists, ni exécution de règle (dispatcher R9). Les registries synthétiques sont
# des mappings locaux ; rules/ruleset_registry.py n'est jamais modifié.
#
# `test_ruleset_registry_ids_are_unique` et
# `test_ruleset_registry_reuses_canonical_profile_types` existent dans
# tests/test_ruleset_registry.py et sont exécutés par la commande ciblée R8
# sans être recopiés ici.

import ast
import inspect
import json
import logging
from pathlib import Path

import pytest

import rules.ruleset_resolver as ruleset_resolver
from profiles.models import (
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerCombinationPolicy,
    ParserResolution,
    ProfileDefinition,
    ProfileStatus,
    ResolutionReason,
    RulesetDefinition,
    RulesetResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    _to_serializable,
)
from profiles.registry import get_profile, list_profiles
from rules.ruleset_registry import list_rulesets
from rules.ruleset_resolver import ORDER_CONFLICT_DIAGNOSTIC, resolve_rulesets

BASELINE = "AIFE_BASE_INVOICE_V3_19"
BASELINE_CODE_LISTS = ("ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES")
# R14 lot 4 : listes de codes du ruleset CreditNote (assertions BR-CL-16 / BR-CL-18).
CREDITNOTE_CODE_LISTS = ("EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305")
# R16-b, lot 4 — attendu actualisé (avant : ALL_CODE_LISTS = BASELINE_CODE_LISTS + CREDITNOTE_CODE_LISTS) : listes de codes
# du ruleset PEPPOL_BIS_INVOICE (assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24) ; sans elles, ce ruleset
# n'est pas exécutable (gate R8).
# R16-b, lot 5 — attendu actualisé (avant : les quatre premières listes seulement) : s'y ajoutent les listes des assertions
# CEN BR-CL-01, 03, 04, 14, 17, 22 et 23, lues par les règles du lot 5 ; les deux autres listes que ce ruleset déclare
# (BR-CL-16, BR-CL-18) sont celles de l'avoir, déjà dans CREDITNOTE_CODE_LISTS.
PEPPOL_INVOICE_CODE_LISTS = (
    "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
    "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
    "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
    "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
    "EN16931_1_3_16_BR_CL_17_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
    "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21",
)
# R18, lot 5 — attendu actualisé (avant : ALL_CODE_LISTS = BASELINE_CODE_LISTS + CREDITNOTE_CODE_LISTS
# + PEPPOL_INVOICE_CODE_LISTS) : listes de codes du ruleset EN16931_CORE_CII_INVOICE (assertions CEN BR-CL-01, 03, 04,
# 14, 16, 17 et 18 du fichier de validation pour CII, identifiants propres) ; sans elles, ce ruleset n'est pas
# exécutable (gate R8).
CII_INVOICE_CODE_LISTS = (
    "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
    "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
    "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
    "EN16931_CII_1_3_16_BR_CL_18_UNCL5305",
)
ALL_CODE_LISTS = BASELINE_CODE_LISTS + CREDITNOTE_CODE_LISTS + PEPPOL_INVOICE_CODE_LISTS + CII_INVOICE_CODE_LISTS
FOUR_FIELDS = ("declared_rulesets", "executable_rulesets", "supported", "reason")


# ============================================================
# Fabriques
# ============================================================

def _real_registry():
    return {ruleset.ruleset_id: ruleset for ruleset in list_rulesets()}


def _detection(profile_id="AIFE_BASE_UBL_INVOICE", syntax=SyntaxType.UBL,
               document_type=DocumentType.INVOICE, version=SyntaxVersion.UBL_2_1):
    return DetectionResult(
        container_format=ContainerFormat.XML,
        syntax=syntax,
        syntax_version=version,
        document_type=document_type,
        customization_id=None,
        profile_id_value=None,
        resolved_profile_id=profile_id,
        matched_markers=(),
        reason=None if profile_id is not None else DetectionReason.UNKNOWN_PROFILE,
    )


def _detection_for(profile):
    return _detection(profile.profile_id, profile.syntax, profile.document_type, profile.syntax_version)


def _parser(parser_id="ubl_invoice", supported=True):
    if supported:
        return ParserResolution(parser_id=parser_id, supported=True, reason=ResolutionReason.OK)
    return ParserResolution(parser_id=None, supported=False, reason=ResolutionReason.PARSER_NOT_AVAILABLE)


def _profile(**overrides):
    values = {
        "profile_id": "SYNTH_UBL_INVOICE",
        "label": "Profil synthétique R8",
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "schema_ref": "SYNTH_SCHEMA",
        "declared_rulesets": ("SYNTH_RULESET",),
        "profile_status": ProfileStatus.PARTIALLY_SUPPORTED,
        "max_validation_level": ValidationLevel.FULL_PIPELINE,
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
    return ProfileDefinition(**values)


def _ruleset(**overrides):
    values = {
        "ruleset_id": "SYNTH_RULESET",
        "kind": "SPECIFIC",
        "syntaxes": (SyntaxType.UBL,),
        "document_types": (DocumentType.INVOICE,),
        "compatible_profile_ids": ("SYNTH_UBL_INVOICE",),
        "required_parser_ids": ("ubl_invoice",),
        "required_model_types": ("Invoice",),
        "implementation_ids": ("SYNTH_IMPL_1",),
        "code_list_refs": (),
        "normative_source_refs": (),
        "order": 20,
        "enabled": True,
    }
    values.update(overrides)
    return RulesetDefinition(**values)


def _resolve(profile, detection=None, parser=None, registry=None, model_type="Invoice",
             code_lists=()):
    return resolve_rulesets(
        profile=profile,
        detection=detection if detection is not None else (
            _detection_for(profile) if profile is not None else _detection(None)
        ),
        parser_resolution=parser if parser is not None else _parser(),
        ruleset_registry=registry if registry is not None else _real_registry(),
        model_type=model_type,
        available_code_lists=code_lists,
    )


def _best_effort_inputs(definition):
    """Capacités idéales pour une définition : parser et modèle requis, toutes
    les code lists déclarées disponibles (entrée explicite de l'appelant)."""
    parser = _parser(definition.required_parser_ids[0]) if definition.required_parser_ids else _parser()
    model = definition.required_model_types[0] if definition.required_model_types else None
    return parser, model, definition.code_list_refs


def _assert_empty(result, reason, declared=()):
    assert isinstance(result, RulesetResolution)
    assert result.declared_rulesets == declared
    assert result.executable_rulesets == ()
    assert result.supported is False
    assert result.reason is reason


# ============================================================
# Contrat et sérialisation
# ============================================================

def test_signature_is_keyword_only_and_result_has_four_fields():
    parameters = inspect.signature(resolve_rulesets).parameters
    # Correctif contractuel R9 : `resolution_context` optionnel (keyword-only,
    # défaut None) ajouté en fin de signature ; les six paramètres R8 sont inchangés.
    assert list(parameters) == ["profile", "detection", "parser_resolution", "ruleset_registry",
                                "model_type", "available_code_lists", "resolution_context"]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in parameters.values())
    assert parameters["resolution_context"].default is None
    assert all(p.default is inspect.Parameter.empty for name, p in parameters.items()
               if name != "resolution_context")
    with pytest.raises(TypeError):
        resolve_rulesets(None, _detection(None), _parser(), {}, None, ())  # type: ignore[misc]
    result = _resolve(None)
    payload = _to_serializable(result)
    assert tuple(payload.keys()) == FOUR_FIELDS
    assert "ruleset_used" not in payload and not hasattr(result, "ruleset_used")
    assert json.loads(json.dumps(payload)) == payload
    assert isinstance(result.declared_rulesets, tuple) and isinstance(result.executable_rulesets, tuple)
    positive = _resolve(get_profile("AIFE_BASE_UBL_INVOICE"), code_lists=BASELINE_CODE_LISTS)
    for res in (result, positive):
        assert (res.supported is True) == (res.reason is ResolutionReason.OK)
        assert (res.supported is True) == (res.executable_rulesets != ())
        assert not any(callable(v) for v in _to_serializable(res).values())


# ============================================================
# Baseline V3_19 (resolver isolé, aucune activation normative)
# ============================================================

def test_baseline_v3_19_is_the_only_executable_ruleset_for_aife_base_invoice():
    profile = get_profile("AIFE_BASE_UBL_INVOICE")
    assert profile.declared_rulesets == (BASELINE,)
    definition = _real_registry()[BASELINE]
    assert definition.enabled and len(definition.implementation_ids) == 19
    assert definition.code_list_refs == BASELINE_CODE_LISTS
    result = _resolve(profile, code_lists=BASELINE_CODE_LISTS)
    assert result == RulesetResolution(
        declared_rulesets=(BASELINE,),
        executable_rulesets=(BASELINE,),
        supported=True,
        reason=ResolutionReason.OK,
    )
    # Une code list requise manquante : plus exécutable.
    missing = _resolve(profile, code_lists=BASELINE_CODE_LISTS[:-1])
    _assert_empty(missing, ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    # Parser, modèle, type ou syntaxe différents : plus exécutable.
    for kwargs in (
        {"parser": _parser("ubl_creditnote")},
        {"parser": _parser(supported=False)},
        {"model_type": "CreditNote"},
        {"model_type": None},
        {"detection": _detection(document_type=DocumentType.CREDIT_NOTE)},
        {"detection": _detection(syntax=SyntaxType.CII, version=SyntaxVersion.CII_D22B)},
    ):
        result = _resolve(profile, code_lists=BASELINE_CODE_LISTS, **kwargs)
        assert result.executable_rulesets == () and result.supported is False
        assert result.reason is ResolutionReason.RULESET_INCOMPATIBLE
    # Aucune activation normative : le registry réel reste inchangé.
    assert _real_registry()[BASELINE] == definition


def test_real_fourteen_rulesets_matrix_only_baseline_executable():
    registry = _real_registry()
    assert len(registry) == 14
    # attente R8 par ruleset : exécutable via un profil synthétique le déclarant
    # avec des capacités idéales ? Seul le bundle baseline (enabled + 19 impl).
    # R14 lot 1 : EN16931_CORE_CREDITNOTE est le second ruleset exécutable.
    # R16-a lot 1 : EN16931_CORE_INVOICE est le troisième.
    # R16-b lot 1 — attendu actualisé (avant : trois rulesets exécutables) :
    # PEPPOL_BIS_INVOICE est le quatrième ; les dix autres restent non implémentés.
    # R18, lot 1 — attendu actualisé (avant : quatre rulesets exécutables) : EN16931_CORE_CII_INVOICE (règles de
    # la facture CII D16B) est le cinquième ; les neuf autres restent non implémentés.
    expected_executable = {
        # R20, lot 1 — attendu actualisé (avant : cinq rulesets exécutables) : PEPPOL_BIS_CREDITNOTE (règles Peppol de
        # l'avoir) est le sixième ; les huit autres restent non implémentés.
        ruleset_id: ruleset_id in (BASELINE, "EN16931_CORE_CREDITNOTE", "EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE",
                                   "EN16931_CORE_CII_INVOICE", "PEPPOL_BIS_CREDITNOTE")
        for ruleset_id in registry
    }
    for ruleset_id, definition in registry.items():
        parser, model, code_lists = _best_effort_inputs(definition)
        # profil synthétique compatible : premier profil autorisé par la définition
        profile = _profile(
            profile_id=definition.compatible_profile_ids[0],
            syntax=definition.syntaxes[0],
            document_type=definition.document_types[0],
            syntax_version=SyntaxVersion.UBL_2_1 if definition.syntaxes[0] is SyntaxType.UBL else SyntaxVersion.CII_D22B,
            declared_rulesets=(ruleset_id,),
        )
        result = _resolve(profile, parser=parser, model_type=model, code_lists=code_lists)
        assert (ruleset_id in result.executable_rulesets) is expected_executable[ruleset_id], ruleset_id
        assert result.declared_rulesets == (ruleset_id,)
        if not expected_executable[ruleset_id]:
            assert not definition.enabled or not definition.implementation_ids
            assert result.reason is ResolutionReason.RULESET_NOT_IMPLEMENTED
    assert sum(expected_executable.values()) == 6                              # R20, lot 1 — avant : 5 (R18 : 4)


def test_real_fourteen_profiles_with_real_registry():
    registry = _real_registry()
    for profile in list_profiles():
        parser_ids = tuple(pid for rid in profile.declared_rulesets if rid in registry
                           for pid in registry[rid].required_parser_ids)
        parser = _parser(parser_ids[0]) if parser_ids else _parser()
        model = "CreditNote" if profile.document_type is DocumentType.CREDIT_NOTE else "Invoice"
        result = _resolve(profile, parser=parser, model_type=model, code_lists=ALL_CODE_LISTS)
        assert result.declared_rulesets == profile.declared_rulesets
        if profile.profile_id == "AIFE_BASE_UBL_INVOICE":
            assert result.executable_rulesets == (BASELINE,) and result.reason is ResolutionReason.OK
        elif "EN16931_CORE_CREDITNOTE" in profile.declared_rulesets:
            # R14 lot 1 : le ruleset commun CreditNote est activé. Appelé
            # directement, sans cible et avec une détection fabriquée pour le
            # profil, le résolveur le retient pour les profils qui le
            # déclarent ; jamais le bundle AIFE historique.
            # R20, lot 1 — attendu actualisé pour PEPPOL_BIS_UBL_CREDITNOTE seulement (avant :
            # ("EN16931_CORE_CREDITNOTE",) pour tout profil) : son second ruleset déclaré est activé, la
            # composition est retenue dans l'ordre déclaré. Aucun autre profil ne le reçoit.
            if profile.profile_id == "PEPPOL_BIS_UBL_CREDITNOTE":
                assert profile.declared_rulesets == ("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE")
                assert result.executable_rulesets == ("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE")
            else:
                assert result.executable_rulesets == ("EN16931_CORE_CREDITNOTE",)
            assert BASELINE not in result.executable_rulesets
            # Sans ses listes de codes, le ruleset n'est pas exécutable (gate R8).
            without_lists = _resolve(profile, parser=parser, model_type=model, code_lists=BASELINE_CODE_LISTS)
            # R20, lot 1 — attendu actualisé pour PEPPOL_BIS_UBL_CREDITNOTE seulement (avant : rien d'exécutable pour
            # tout profil) : le ruleset Peppol de l'avoir ne déclare aucune liste de codes (aucune au lot 1) ; le
            # résolveur, appelé directement avec des listes réduites, le retient seul. Limite déclarée : le pipeline
            # fournit toujours toutes les listes liées au dispatcher (la composition entière est alors retenue).
            # R20, lot 3 — attendu actualisé (avant : PEPPOL_BIS_CREDITNOTE retenu seul) : le ruleset Peppol de
            # l'avoir déclare désormais quatre listes de codes ; sans elles, il n'est plus exécutable, comme pour les
            # autres profils.
            assert without_lists.executable_rulesets == () and without_lists.supported is False
            if profile.profile_status is ProfileStatus.PLANNED:
                # Garde effective du pipeline : un profil PLANNED n'est jamais
                # détecté ni sélectionné, et sous cible explicite le résolveur
                # refuse — rien d'exécutable.
                targeted = resolve_rulesets(
                    profile=profile, detection=_detection_for(profile),
                    parser_resolution=parser, ruleset_registry=registry, model_type=model,
                    available_code_lists=ALL_CODE_LISTS,
                    resolution_context=ValidationTargetContext(profile_id=profile.profile_id))
                assert targeted.executable_rulesets == () and targeted.supported is False
                assert targeted.reason is ResolutionReason.UNSUPPORTED_PROFILE
        elif "EN16931_CORE_INVOICE" in profile.declared_rulesets:
            # R16-a lot 1 : le ruleset commun de la facture est activé pour le
            # modèle UblInvoice. Avec le modèle du service historique
            # (« Invoice »), il reste inexécutable — incompatible, et non plus
            # « non implémenté » — et le bundle AIFE n'est jamais retenu.
            assert parser.parser_id == "ubl_invoice_en16931"
            assert result.executable_rulesets == () and result.supported is False
            assert result.reason is ResolutionReason.RULESET_INCOMPATIBLE
            # Appelé directement, sans cible, avec une détection fabriquée pour
            # le profil et le modèle de la facture EN 16931, le résolveur le
            # retient pour les profils qui le déclarent ; jamais le bundle AIFE.
            en16931 = _resolve(profile, parser=parser, model_type="UblInvoice", code_lists=ALL_CODE_LISTS)
            # R16-b lot 1 — attendu actualisé pour PEPPOL_BIS_UBL_INVOICE seulement (avant :
            # ("EN16931_CORE_INVOICE",) pour tout profil) : son second ruleset déclaré est activé, la
            # composition est retenue dans l'ordre déclaré. Aucun autre profil ne le reçoit.
            if profile.profile_id == "PEPPOL_BIS_UBL_INVOICE":
                assert profile.declared_rulesets == ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE")
                assert en16931.executable_rulesets == ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE")
                # Avec le modèle du service historique, aucun des deux n'est exécutable.
                assert "PEPPOL_BIS_INVOICE" not in result.executable_rulesets
            else:
                assert en16931.executable_rulesets == ("EN16931_CORE_INVOICE",)
            assert BASELINE not in en16931.executable_rulesets
            # Le parser historique des factures ne donne jamais accès à ce ruleset.
            legacy_parser = _resolve(profile, parser=_parser("ubl_invoice"), model_type="UblInvoice",
                                     code_lists=ALL_CODE_LISTS)
            assert legacy_parser.executable_rulesets == () and legacy_parser.supported is False
            if profile.profile_status is ProfileStatus.PLANNED:
                # Garde effective du pipeline : un profil PLANNED n'est jamais
                # détecté ni sélectionné, et sous cible explicite le résolveur
                # refuse — rien d'exécutable.
                targeted = resolve_rulesets(
                    profile=profile, detection=_detection_for(profile),
                    parser_resolution=parser, ruleset_registry=registry, model_type="UblInvoice",
                    available_code_lists=ALL_CODE_LISTS,
                    resolution_context=ValidationTargetContext(profile_id=profile.profile_id))
                assert targeted.executable_rulesets == () and targeted.supported is False
                assert targeted.reason is ResolutionReason.UNSUPPORTED_PROFILE
        elif "EN16931_CORE_CII_INVOICE" in profile.declared_rulesets:
            # R18, lot 1 — attendu actualisé (avant : ces deux profils relevaient de la branche générale
            # ci-dessous, « RULESET_NOT_IMPLEMENTED », aucun ruleset CII n'étant activé). Le ruleset commun de la
            # facture CII est activé pour le modèle du parser CII (CiiInvoice). Avec le modèle du service
            # historique (« Invoice »), il reste inexécutable — incompatible, et non plus « non implémenté » —
            # et le bundle AIFE n'est jamais retenu.
            assert profile.profile_id in ("CII_D16B_INVOICE", "FACTURX_CII")
            assert parser.parser_id == "cii_invoice"
            assert result.executable_rulesets == () and result.supported is False
            assert result.reason is ResolutionReason.RULESET_INCOMPATIBLE
            # Appelé directement, sans cible, avec une détection fabriquée pour le profil et le modèle de la
            # facture CII, le résolveur le retient pour les profils qui le déclarent ; le second ruleset déclaré
            # (CII_D16B_INVOICE, FACTURX_CII) reste vide et désactivé ; jamais le bundle AIFE.
            with_cii_model = _resolve(profile, parser=parser, model_type="CiiInvoice", code_lists=ALL_CODE_LISTS)
            assert with_cii_model.executable_rulesets == ("EN16931_CORE_CII_INVOICE",)
            assert BASELINE not in with_cii_model.executable_rulesets
            # R18, lot 5 — sans ses sept listes de codes (une seule manquante suffit), le ruleset n'est pas
            # exécutable (gate R8).
            for missing in CII_INVOICE_CODE_LISTS:
                lists = tuple(name for name in ALL_CODE_LISTS if name != missing)
                without_cii_list = _resolve(profile, parser=parser, model_type="CiiInvoice", code_lists=lists)
                assert without_cii_list.executable_rulesets == () and without_cii_list.supported is False, missing
            # Un parser UBL ne donne jamais accès à ce ruleset.
            ubl_parser = _resolve(profile, parser=_parser("ubl_invoice_en16931"), model_type="CiiInvoice",
                                  code_lists=ALL_CODE_LISTS)
            assert ubl_parser.executable_rulesets == () and ubl_parser.supported is False
            if profile.profile_status is ProfileStatus.PLANNED:
                # Garde effective du pipeline (Factur-X, reporté) : un profil PLANNED n'est jamais détecté ni
                # sélectionné, et sous cible explicite le résolveur refuse — rien d'exécutable.
                targeted = resolve_rulesets(
                    profile=profile, detection=_detection_for(profile),
                    parser_resolution=parser, ruleset_registry=registry, model_type="CiiInvoice",
                    available_code_lists=ALL_CODE_LISTS,
                    resolution_context=ValidationTargetContext(profile_id=profile.profile_id))
                assert targeted.executable_rulesets == () and targeted.supported is False
                assert targeted.reason is ResolutionReason.UNSUPPORTED_PROFILE
        else:
            assert result.executable_rulesets == () and result.supported is False
            assert result.reason is ResolutionReason.RULESET_NOT_IMPLEMENTED
            assert BASELINE not in result.executable_rulesets


# ============================================================
# Unknown / unsupported / cohérence
# ============================================================

def test_common_ruleset_not_applied_to_unknown_profile():
    registry = dict(_real_registry())
    registry["SYNTH_COMMON"] = _ruleset(ruleset_id="SYNTH_COMMON", kind="COMMON",
                                        compatible_profile_ids=tuple(p.profile_id for p in list_profiles()))
    result = _resolve(None, registry=registry, code_lists=BASELINE_CODE_LISTS)
    assert result == RulesetResolution((), (), False, ResolutionReason.UNKNOWN_PROFILE)
    # Profil fourni mais détection sans profil résolu : unknown, aucune substitution.
    result = _resolve(get_profile("AIFE_BASE_UBL_INVOICE"), detection=_detection(None),
                      registry=registry, code_lists=BASELINE_CODE_LISTS)
    assert result == RulesetResolution((), (), False, ResolutionReason.UNKNOWN_PROFILE)


def test_unsupported_profile_keeps_declaration_but_executes_nothing():
    profile = _profile(profile_status=ProfileStatus.UNSUPPORTED, declared_rulesets=("SYNTH_RULESET", "OTHER"))
    result = _resolve(profile, registry={"SYNTH_RULESET": _ruleset()})
    _assert_empty(result, ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET", "OTHER"))
    # PLANNED n'est pas transformé en UNSUPPORTED : ce sont les gates des définitions qui filtrent.
    planned = _profile(profile_status=ProfileStatus.PLANNED)
    result = _resolve(planned, registry={"SYNTH_RULESET": _ruleset()})
    assert result.executable_rulesets == ("SYNTH_RULESET",) and result.reason is ResolutionReason.OK
    result = _resolve(planned, registry={"SYNTH_RULESET": _ruleset(enabled=False)})
    _assert_empty(result, ResolutionReason.RULESET_NOT_IMPLEMENTED, ("SYNTH_RULESET",))


def test_profile_detection_incoherence_is_ruleset_incompatible():
    profile = _profile()
    registry = {"SYNTH_RULESET": _ruleset()}
    cases = (
        _detection("OTHER_PROFILE"),
        _detection("SYNTH_UBL_INVOICE", syntax=SyntaxType.CII, version=SyntaxVersion.CII_D22B),
        _detection("SYNTH_UBL_INVOICE", document_type=DocumentType.CREDIT_NOTE),
    )
    for detection in cases:
        result = _resolve(profile, detection=detection, registry=registry)
        _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("SYNTH_RULESET",))
    # Version détectée UNKNOWN : aucune version inventée, la cohérence porte sur syntaxe/type.
    result = _resolve(profile, detection=_detection("SYNTH_UBL_INVOICE", version=SyntaxVersion.UNKNOWN),
                      registry=registry)
    assert result.executable_rulesets == ("SYNTH_RULESET",)


# ============================================================
# Autorité de déclaration, ordre, déduplication
# ============================================================

def test_declared_ruleset_order_overrides_catalog_default(caplog):
    registry = {
        "R_A": _ruleset(ruleset_id="R_A", order=1, implementation_ids=("I_A",)),
        "R_B": _ruleset(ruleset_id="R_B", order=20, implementation_ids=("I_B",)),
    }
    profile = _profile(declared_rulesets=("R_B", "R_A"))
    caplog.set_level(logging.DEBUG, logger="rules.ruleset_resolver")
    result = _resolve(profile, registry=registry)
    assert result.declared_rulesets == ("R_B", "R_A")
    assert result.executable_rulesets == ("R_B", "R_A")
    messages = [r.getMessage() for r in caplog.records if r.name == "rules.ruleset_resolver"]
    assert any(ORDER_CONFLICT_DIAGNOSTIC in m for m in messages)
    assert not hasattr(result, "diagnostic")
    # Ordre déclaré déjà conforme au catalogue : aucun diagnostic.
    caplog.clear()
    aligned = _resolve(_profile(declared_rulesets=("R_A", "R_B")), registry=registry)
    assert aligned.executable_rulesets == ("R_A", "R_B")
    assert not any(ORDER_CONFLICT_DIAGNOSTIC in r.getMessage() for r in caplog.records)


def test_ruleset_order_never_injects_undeclared_ruleset():
    registry = {
        "R_DECLARED": _ruleset(ruleset_id="R_DECLARED", order=20),
        "R_FIRST": _ruleset(ruleset_id="R_FIRST", order=0),  # compatible, activé, mais non déclaré
    }
    result = _resolve(_profile(declared_rulesets=("R_DECLARED",)), registry=registry)
    assert result.declared_rulesets == ("R_DECLARED",)
    assert result.executable_rulesets == ("R_DECLARED",)
    assert "R_FIRST" not in result.executable_rulesets
    # Profil sans déclaration : rien, même si le catalogue contient des rulesets compatibles.
    none_declared = _resolve(_profile(declared_rulesets=()), registry=registry)
    _assert_empty(none_declared, ResolutionReason.RULESET_NOT_IMPLEMENTED)


def test_declared_duplicates_deduplicated_by_ruleset_id_only():
    registry = {
        "R_A": _ruleset(ruleset_id="R_A", implementation_ids=("SHARED_IMPL", "I_A")),
        "R_B": _ruleset(ruleset_id="R_B", implementation_ids=("SHARED_IMPL",)),
    }
    result = _resolve(_profile(declared_rulesets=("R_A", "R_B", "R_A", "R_B")), registry=registry)
    assert result.declared_rulesets == ("R_A", "R_B")
    # Deux rulesets partageant un implementation_id restent tous deux exécutables :
    # la déduplication par implementation_id appartient au dispatcher R9.
    assert result.executable_rulesets == ("R_A", "R_B")


def test_declared_not_implemented_absent_disabled_or_without_implementation():
    profile = _profile(declared_rulesets=("R_ABSENT", "R_DISABLED", "R_EMPTY"))
    registry = {
        "R_DISABLED": _ruleset(ruleset_id="R_DISABLED", enabled=False),
        "R_EMPTY": _ruleset(ruleset_id="R_EMPTY", implementation_ids=()),
    }
    result = _resolve(profile, registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_NOT_IMPLEMENTED, ("R_ABSENT", "R_DISABLED", "R_EMPTY"))
    # Priorité déterministe R8 (convention de session) : un ruleset défini, activé
    # et implémenté mais incompatible fait primer RULESET_INCOMPATIBLE.
    registry["R_INCOMPATIBLE"] = _ruleset(ruleset_id="R_INCOMPATIBLE", compatible_profile_ids=("SOMEONE_ELSE",))
    mixed = _resolve(_profile(declared_rulesets=("R_ABSENT", "R_INCOMPATIBLE")), registry=registry)
    _assert_empty(mixed, ResolutionReason.RULESET_INCOMPATIBLE, ("R_ABSENT", "R_INCOMPATIBLE"))


def test_common_ruleset_is_never_applied_without_explicit_profile_declaration():
    profile = get_profile("AIFE_BASE_UBL_INVOICE")
    registry = dict(_real_registry())
    # EN16931_CORE_INVOICE est compatible AIFE BASE mais non déclaré : même activé
    # synthétiquement, il n'est jamais ajouté.
    registry["EN16931_CORE_INVOICE"] = _ruleset(
        ruleset_id="EN16931_CORE_INVOICE", kind="COMMON",
        compatible_profile_ids=registry["EN16931_CORE_INVOICE"].compatible_profile_ids,
        implementation_ids=("SYNTH_EN_IMPL",),
    )
    assert "AIFE_BASE_UBL_INVOICE" in registry["EN16931_CORE_INVOICE"].compatible_profile_ids
    result = _resolve(profile, registry=registry, code_lists=BASELINE_CODE_LISTS)
    assert result.declared_rulesets == (BASELINE,)
    assert result.executable_rulesets == (BASELINE,)
    assert "EN16931_CORE_INVOICE" not in result.executable_rulesets


# ============================================================
# Gardes métier
# ============================================================

def test_en16931_invoice_not_applied_to_creditnote():
    registry = dict(_real_registry())
    registry["EN16931_CORE_INVOICE"] = _ruleset(
        ruleset_id="EN16931_CORE_INVOICE", kind="COMMON",
        compatible_profile_ids=("AIFE_BASE_UBL_INVOICE", "SYNTH_CN"),
        implementation_ids=("SYNTH_EN_IMPL",),
    )
    creditnote_profile = _profile(profile_id="SYNTH_CN", document_type=DocumentType.CREDIT_NOTE,
                                  declared_rulesets=("EN16931_CORE_INVOICE",))
    result = _resolve(creditnote_profile, parser=_parser("ubl_creditnote"), model_type="CreditNote",
                      registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("EN16931_CORE_INVOICE",))
    # Registry réel : le profil CreditNote AIFE BASE ne reçoit aucun ruleset Invoice.
    real = _resolve(get_profile("AIFE_BASE_UBL_CREDITNOTE"), parser=_parser("ubl_creditnote"),
                    model_type="CreditNote", code_lists=ALL_CODE_LISTS)
    # R14 lot 1 : seul le ruleset commun CreditNote peut être retenu ; aucun
    # ruleset Invoice, jamais le bundle AIFE historique.
    assert real.executable_rulesets == ("EN16931_CORE_CREDITNOTE",)
    assert BASELINE not in real.executable_rulesets
    assert "EN16931_CORE_INVOICE" not in real.executable_rulesets
    assert BASELINE not in real.declared_rulesets


def test_en16931_creditnote_not_applied_to_invoice():
    registry = dict(_real_registry())
    registry["EN16931_CORE_CREDITNOTE"] = _ruleset(
        ruleset_id="EN16931_CORE_CREDITNOTE", kind="COMMON",
        document_types=(DocumentType.CREDIT_NOTE,), required_parser_ids=("ubl_creditnote",),
        required_model_types=("CreditNote",), compatible_profile_ids=("SYNTH_UBL_INVOICE",),
        implementation_ids=("SYNTH_EN_CN_IMPL",),
    )
    invoice_profile = _profile(declared_rulesets=("EN16931_CORE_CREDITNOTE",))
    result = _resolve(invoice_profile, registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("EN16931_CORE_CREDITNOTE",))
    # Même avec parser/modèle CreditNote fournis, le type documentaire Invoice bloque.
    result = _resolve(invoice_profile, parser=_parser("ubl_creditnote"), model_type="CreditNote",
                      registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("EN16931_CORE_CREDITNOTE",))


def test_en16931_ubl_not_applied_to_cii():
    registry = dict(_real_registry())
    registry["EN16931_CORE_INVOICE"] = _ruleset(
        ruleset_id="EN16931_CORE_INVOICE", kind="COMMON",
        compatible_profile_ids=("SYNTH_CII",), implementation_ids=("SYNTH_EN_IMPL",),
    )
    cii_profile = _profile(profile_id="SYNTH_CII", syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D22B,
                           declared_rulesets=("EN16931_CORE_INVOICE",))
    result = _resolve(cii_profile, parser=_parser("cii_invoice"), registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("EN16931_CORE_INVOICE",))
    # Inverse : un ruleset CII déclaré par un profil UBL n'est jamais exécutable.
    registry["EN16931_CORE_CII_INVOICE"] = _ruleset(
        ruleset_id="EN16931_CORE_CII_INVOICE", kind="COMMON", syntaxes=(SyntaxType.CII,),
        required_parser_ids=("cii_invoice",), compatible_profile_ids=("SYNTH_UBL_INVOICE",),
        implementation_ids=("SYNTH_CII_IMPL",),
    )
    result = _resolve(_profile(declared_rulesets=("EN16931_CORE_CII_INVOICE",)), registry=registry)
    _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("EN16931_CORE_CII_INVOICE",))
    # Registry réel : le profil CII ne reçoit rien (rulesets désactivés) et jamais un ruleset UBL.
    # R17 — attendu actualisé (avant : get_profile("CII_D22B_INVOICE")) : le profil est CII_D16B_INVOICE.
    real = _resolve(get_profile("CII_D16B_INVOICE"), parser=_parser("cii_invoice"), code_lists=BASELINE_CODE_LISTS)
    assert real.executable_rulesets == () and BASELINE not in real.declared_rulesets
    assert real.declared_rulesets == ("EN16931_CORE_CII_INVOICE", "CII_D16B_INVOICE")


def test_generic_ubl_does_not_receive_en16931_automatically():
    registry = dict(_real_registry())
    registry["EN16931_CORE_INVOICE"] = _ruleset(
        ruleset_id="EN16931_CORE_INVOICE", kind="COMMON",
        compatible_profile_ids=("UBL_GENERIC_INVOICE", "OASIS_UBL_INVOICE"),
        implementation_ids=("SYNTH_EN_IMPL",),
    )
    registry["UBL_BASIC_STRUCTURE"] = _ruleset(
        ruleset_id="UBL_BASIC_STRUCTURE", kind="STRUCTURAL",
        compatible_profile_ids=("OASIS_UBL_INVOICE", "UBL_GENERIC_INVOICE"),
        implementation_ids=("SYNTH_STRUCT_IMPL",),
    )
    generic = _resolve(get_profile("UBL_GENERIC_INVOICE"), registry=registry, code_lists=BASELINE_CODE_LISTS)
    _assert_empty(generic, ResolutionReason.RULESET_NOT_IMPLEMENTED)
    oasis = _resolve(get_profile("OASIS_UBL_INVOICE"), registry=registry)
    assert oasis.declared_rulesets == ("UBL_BASIC_STRUCTURE",)
    assert oasis.executable_rulesets == ("UBL_BASIC_STRUCTURE",)  # déclaré explicitement seulement
    assert "EN16931_CORE_INVOICE" not in oasis.executable_rulesets
    # Registry réel : rien d'exécutable pour les fallbacks et OASIS.
    for profile_id in ("UBL_GENERIC_INVOICE", "UBL_GENERIC_CREDITNOTE", "OASIS_UBL_INVOICE", "OASIS_UBL_CREDITNOTE"):
        profile = get_profile(profile_id)
        model = "CreditNote" if profile.document_type is DocumentType.CREDIT_NOTE else "Invoice"
        parser = _parser("ubl_creditnote" if model == "CreditNote" else "ubl_invoice")
        assert _resolve(profile, parser=parser, model_type=model, code_lists=BASELINE_CODE_LISTS).executable_rulesets == ()


def test_aife_never_applied_to_peppol_and_base_never_to_full():
    registry = _real_registry()
    for profile_id in ("PEPPOL_BIS_UBL_INVOICE", "AIFE_FULL_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE"):
        profile = get_profile(profile_id)
        assert BASELINE not in profile.declared_rulesets
        result = _resolve(profile, code_lists=BASELINE_CODE_LISTS)
        assert BASELINE not in result.executable_rulesets and result.executable_rulesets == ()
        # Déclaration explicite synthétique du bundle BASE par un profil Peppol/FULL :
        # compatible_profile_ids exclut le profil, jamais exécutable.
        forced = _profile(profile_id=profile_id, declared_rulesets=(BASELINE,))
        result = _resolve(forced, code_lists=BASELINE_CODE_LISTS)
        _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    assert registry[BASELINE].compatible_profile_ids == ("AIFE_BASE_UBL_INVOICE",)


def test_ruleset_definition_compatibility_is_enforced():
    """Chaque axe de compatibilité est vérifié séparément sur un ruleset activé et
    implémenté : profil, syntaxe, type, parser, modèle, code list."""
    profile = _profile()
    checks = {
        "profile": (_ruleset(compatible_profile_ids=("OTHER",)), {}),
        "syntax": (_ruleset(syntaxes=(SyntaxType.CII,)), {}),
        "document_type": (_ruleset(document_types=(DocumentType.CREDIT_NOTE,)), {}),
        "parser": (_ruleset(required_parser_ids=("ubl_creditnote",)), {}),
        "model": (_ruleset(required_model_types=("CreditNote",)), {}),
        "code_list": (_ruleset(code_list_refs=("CL_REQUIRED",)), {"code_lists": ()}),
    }
    for label, (definition, kwargs) in checks.items():
        result = _resolve(profile, registry={"SYNTH_RULESET": definition}, **kwargs)
        assert result.executable_rulesets == (), label
        assert result.reason is ResolutionReason.RULESET_INCOMPATIBLE, label
    assert _resolve(profile, registry={"SYNTH_RULESET": _ruleset()}).executable_rulesets == ("SYNTH_RULESET",)


# ============================================================
# Parser / modèle / code lists
# ============================================================

def test_parser_requirements():
    profile = _profile()
    registry = {"SYNTH_RULESET": _ruleset(required_parser_ids=("ubl_invoice",))}
    for parser in (_parser(supported=False),
                   ParserResolution(parser_id=None, supported=True, reason=ResolutionReason.OK),
                   _parser("ubl_creditnote"), _parser("cii_invoice")):
        result = _resolve(profile, parser=parser, registry=registry)
        _assert_empty(result, ResolutionReason.RULESET_INCOMPATIBLE, ("SYNTH_RULESET",))
    # Sans parser requis, un parser non supporté n'empêche pas la résolution.
    no_parser = {"SYNTH_RULESET": _ruleset(required_parser_ids=(), required_model_types=())}
    result = _resolve(profile, parser=_parser(supported=False), model_type=None, registry=no_parser)
    assert result.executable_rulesets == ("SYNTH_RULESET",)


def test_model_requirements():
    profile = _profile()
    registry = {"SYNTH_RULESET": _ruleset(required_model_types=("Invoice",))}
    for model in (None, "CreditNote", "invoice", "Invoice "):
        _assert_empty(_resolve(profile, model_type=model, registry=registry),
                      ResolutionReason.RULESET_INCOMPATIBLE, ("SYNTH_RULESET",))
    assert _resolve(profile, model_type="Invoice", registry=registry).executable_rulesets == ("SYNTH_RULESET",)


def test_code_list_requirements():
    profile = _profile()
    registry = {"SYNTH_RULESET": _ruleset(code_list_refs=("CL_A", "CL_B"))}
    for available in ((), ("CL_A",), ("CL_B",), ["CL_A", "cl_b"]):
        _assert_empty(_resolve(profile, registry=registry, code_lists=available),
                      ResolutionReason.RULESET_INCOMPATIBLE, ("SYNTH_RULESET",))
    # Toutes les requises présentes ; les listes supplémentaires n'injectent rien.
    result = _resolve(profile, registry=registry, code_lists={"CL_B", "CL_A", "CL_EXTRA"})
    assert result.executable_rulesets == ("SYNTH_RULESET",)
    assert result.declared_rulesets == ("SYNTH_RULESET",)
    # Un ID présent dans code_list_refs ne prouve pas sa disponibilité : entrée explicite seulement.
    _assert_empty(_resolve(profile, registry=registry, code_lists=()),
                  ResolutionReason.RULESET_INCOMPATIBLE, ("SYNTH_RULESET",))


# ============================================================
# ruleset_used : frontière R8 (aucune exécution)
# ============================================================

def test_ruleset_used_contains_only_executed_rulesets():
    """À R8, aucune règle n'est exécutée et aucun `ruleset_used` n'est publié :
    le resolver ne produit que `executable_rulesets`. La preuve positive
    « ruleset_used = rulesets réellement exécutés » est une preuve d'intégration
    R9/R10, hors de ce fichier."""
    result = _resolve(get_profile("AIFE_BASE_UBL_INVOICE"), code_lists=BASELINE_CODE_LISTS)
    assert result.executable_rulesets == (BASELINE,)
    payload = _to_serializable(result)
    assert set(payload) == set(FOUR_FIELDS)
    for forbidden in ("ruleset_used", "executed_rulesets", "implementation_ids", "callable"):
        assert forbidden not in payload and not hasattr(result, forbidden)
    source = Path(ruleset_resolver.__file__).read_text(encoding="utf-8")
    assert "ruleset_used" not in source.replace("ne renseigne jamais `ruleset_used`", "")
    assert "executed" not in source.lower().replace("exécut", "")


def test_no_rule_execution_and_no_side_effects(monkeypatch):
    import rules.business_rules as business_rules
    import pipeline.rules_validator as rules_validator
    before = list_rulesets()
    called = []
    for name, obj in list(vars(business_rules).items()):
        if callable(obj) and not name.startswith("_") and getattr(obj, "__module__", None) == business_rules.__name__:
            monkeypatch.setattr(business_rules, name, lambda *a, _n=name, **k: called.append(_n))
    monkeypatch.setattr(rules_validator, "validate_rules", lambda *a, **k: called.append("validate_rules"))
    result = _resolve(get_profile("AIFE_BASE_UBL_INVOICE"), code_lists=BASELINE_CODE_LISTS)
    assert result.supported is True
    assert called == []
    assert list_rulesets() == before and list_rulesets() is before


def test_resolver_module_has_no_forbidden_imports_or_dynamic_code():
    source = Path(ruleset_resolver.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert imported == {"__future__", "logging", "collections.abc", "typing", "profiles.models",
                        "profiles.resolution_context"}
    forbidden_modules = {"rules.business_rules", "rules.dispatcher", "rules.ruleset_registry",
                         "pipeline.validator", "pipeline.report_generator", "pipeline.rules_validator",
                         "parsers", "socket", "urllib", "importlib", "lxml", "xmlschema"}
    assert not (imported & forbidden_modules)
    called = {node.func.id for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not (called & {"open", "eval", "exec", "__import__", "compile"})
    assert "getattr(" not in source and "importlib" not in source


# ============================================================
# Mauvais usage technique
# ============================================================

def test_technical_misuse_raises_stable_value_errors():
    profile = _profile()
    registry = {"SYNTH_RULESET": _ruleset()}
    base = dict(profile=profile, detection=_detection_for(profile), parser_resolution=_parser(),
                ruleset_registry=registry, model_type="Invoice", available_code_lists=())
    cases = {
        "DETECTION_RESULT_REQUIRED": {"detection": "not a detection"},
        "PARSER_RESOLUTION_REQUIRED": {"parser_resolution": {"parser_id": "ubl_invoice"}},
        "RULESET_REGISTRY_MAPPING_REQUIRED": {"ruleset_registry": list(registry.values())},
        "PROFILE_DEFINITION_REQUIRED": {"profile": "AIFE_BASE_UBL_INVOICE"},
        "MODEL_TYPE_INVALID": {"model_type": 42},
        "AVAILABLE_CODE_LISTS_COLLECTION_REQUIRED": {"available_code_lists": "ALLOWED_INVOICE_TYPES"},
        "CODE_LIST_ID_INVALID": {"available_code_lists": ("ALLOWED_INVOICE_TYPES", 3)},
        "RULESET_DEFINITION_REQUIRED": {"ruleset_registry": {"SYNTH_RULESET": {"enabled": True}}},
        "RULESET_REGISTRY_ID_MISMATCH": {"ruleset_registry": {"SYNTH_RULESET": _ruleset(ruleset_id="OTHER_ID")}},
    }
    for code, override in cases.items():
        with pytest.raises(ValueError) as error:
            resolve_rulesets(**{**base, **override})  # type: ignore[arg-type]
        assert str(error.value) == code, code
    # Un mapping incohérent sur une clé NON déclarée n'est pas consulté : pas d'erreur.
    result = resolve_rulesets(**{**base, "ruleset_registry": {
        "SYNTH_RULESET": _ruleset(), "UNRELATED": _ruleset(ruleset_id="MISMATCH")}})
    assert result.executable_rulesets == ("SYNTH_RULESET",)
    # Un profil unknown normal n'est jamais représenté par une exception.
    assert _resolve(None).reason is ResolutionReason.UNKNOWN_PROFILE


def test_registry_absent_key_and_none_value_are_distinct():
    """Frontière API : une clé absente du mapping est un ruleset déclaré mais non
    fourni (non implémenté, résultat typé) ; une clé présente avec la valeur
    None est un mapping techniquement incohérent (ValueError), comme tout autre
    mauvais type ou une identité interne incohérente."""
    profile = _profile(declared_rulesets=("SYNTH_RULESET",))

    missing = _resolve(profile, registry={})
    _assert_empty(missing, ResolutionReason.RULESET_NOT_IMPLEMENTED, ("SYNTH_RULESET",))

    with pytest.raises(ValueError) as none_error:
        _resolve(profile, registry={"SYNTH_RULESET": None})  # type: ignore[dict-item]
    assert str(none_error.value) == "RULESET_DEFINITION_REQUIRED"

    with pytest.raises(ValueError) as type_error:
        _resolve(profile, registry={"SYNTH_RULESET": {"enabled": True}})  # type: ignore[dict-item]
    assert str(type_error.value) == "RULESET_DEFINITION_REQUIRED"

    with pytest.raises(ValueError) as mismatch_error:
        _resolve(profile, registry={"SYNTH_RULESET": _ruleset(ruleset_id="OTHER_ID")})
    assert str(mismatch_error.value) == "RULESET_REGISTRY_ID_MISMATCH"


# ============================================================
# Cible de validation explicite (correctif contractuel R9) — extension
# backward-compatible : sans contexte, tout ce qui précède est inchangé.
# ============================================================

import pipeline.validator as validator  # noqa: E402
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE  # noqa: E402
from profiles.detector import detect_document, inspect_document, resolve_profile  # noqa: E402
from profiles.resolution_context import ValidationTargetContext  # noqa: E402

AIFE_TARGET = ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")
FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _legacy_service_detection(path):
    """Détection telle que le service historique AIFE BASE la demande (R15) : le
    document n'est pas soumis à la reconnaissance du profil du noyau EN 16931."""
    return resolve_profile(
        inspect_document(path),
        profiles=validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None),
    )


def _resolve_with_target(profile, detection, *, target=AIFE_TARGET, parser=None, registry=None,
                         model_type="Invoice", code_lists=BASELINE_CODE_LISTS):
    return resolve_rulesets(
        profile=profile, detection=detection,
        parser_resolution=parser if parser is not None else _parser(),
        ruleset_registry=registry if registry is not None else _real_registry(),
        model_type=model_type, available_code_lists=code_lists,
        resolution_context=target,
    )


def test_target_context_resolves_baseline_from_real_detection_without_fabrication():
    """Détection R5 réelle (profil None, version UNKNOWN) + cible AIFE explicite +
    parser UBL Invoice réellement supporté + modèle/code lists : le bundle
    baseline déclaré est résolu sans construire de DetectionResult."""
    # R15 : ce document porte le marqueur exact du profil EN 16931. La détection
    # complète l'attribue à ce profil, que la cible AIFE n'écrase jamais ; la
    # détection réelle demandée par le service historique AIFE BASE (profil None,
    # version UNKNOWN) reste celle d'avant R15.
    full = detect_document(FIXTURES_DIR / "valid_ubl.xml")
    assert full.resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    _assert_empty(_resolve_with_target(get_profile("AIFE_BASE_UBL_INVOICE"), full),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    detection = _legacy_service_detection(FIXTURES_DIR / "valid_ubl.xml")
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    snapshot = DetectionResult(**{f: getattr(detection, f) for f in detection.__dataclass_fields__})
    result = _resolve_with_target(get_profile("AIFE_BASE_UBL_INVOICE"), detection)
    assert result == RulesetResolution((BASELINE,), (BASELINE,), True, ResolutionReason.OK)
    assert detection == snapshot  # jamais mutée ni reconstruite
    # Sans contexte, la même détection réelle reste unknown (comportement R8 inchangé).
    assert _resolve(get_profile("AIFE_BASE_UBL_INVOICE"), detection=detection,
                    code_lists=BASELINE_CODE_LISTS).reason is ResolutionReason.UNKNOWN_PROFILE


def test_target_context_conflicts_and_gates():
    profile = get_profile("AIFE_BASE_UBL_INVOICE")
    real = _detection(None, version=SyntaxVersion.UNKNOWN)
    # Autre profil positivement résolu : conflit, jamais écrasé par la cible.
    other = _detection("PEPPOL_BIS_UBL_INVOICE", version=SyntaxVersion.UNKNOWN)
    _assert_empty(_resolve_with_target(profile, other), ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    # Syntaxe / type détectés incompatibles : refus.
    _assert_empty(_resolve_with_target(profile, _detection(None, syntax=SyntaxType.CII, version=SyntaxVersion.UNKNOWN)),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    _assert_empty(_resolve_with_target(profile, _detection(None, document_type=DocumentType.CREDIT_NOTE,
                                                           version=SyntaxVersion.UNKNOWN)),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    # Parser, modèle, code lists restent obligatoires.
    _assert_empty(_resolve_with_target(profile, real, parser=_parser(supported=False)),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    _assert_empty(_resolve_with_target(profile, real, model_type="CreditNote"),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    _assert_empty(_resolve_with_target(profile, real, code_lists=BASELINE_CODE_LISTS[:-1]),
                  ResolutionReason.RULESET_INCOMPATIBLE, (BASELINE,))
    # Ruleset absent/désactivé : non implémenté ; aucune injection de bundle par défaut.
    registry = dict(_real_registry())
    registry[BASELINE] = _ruleset(ruleset_id=BASELINE, compatible_profile_ids=("AIFE_BASE_UBL_INVOICE",),
                                  enabled=False)
    _assert_empty(_resolve_with_target(profile, real, registry=registry),
                  ResolutionReason.RULESET_NOT_IMPLEMENTED, (BASELINE,))
    peppol = get_profile("PEPPOL_BIS_UBL_INVOICE")
    peppol_result = _resolve_with_target(peppol, real, target=ValidationTargetContext("PEPPOL_BIS_UBL_INVOICE"))
    assert peppol_result.executable_rulesets == () and BASELINE not in peppol_result.declared_rulesets
    # UNSUPPORTED reste refusé.
    unsupported = _profile(profile_status=ProfileStatus.UNSUPPORTED, declared_rulesets=("SYNTH_RULESET",))
    _assert_empty(_resolve_with_target(unsupported, _detection(None, version=SyntaxVersion.UNKNOWN),
                                       target=ValidationTargetContext("SYNTH_UBL_INVOICE"),
                                       registry={"SYNTH_RULESET": _ruleset()}, code_lists=()),
                  ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET",))


def test_target_context_never_activates_planned_profile_while_auto_is_unchanged():
    """Cible explicite + PLANNED : refus UNSUPPORTED_PROFILE même avec ruleset
    activé/implémenté, parser, modèle et code lists compatibles. Sans contexte,
    le traitement historique de PLANNED (gates des définitions) est inchangé."""
    planned = _profile(profile_status=ProfileStatus.PLANNED, declared_rulesets=("SYNTH_RULESET",))
    registry = {"SYNTH_RULESET": _ruleset(code_list_refs=("CL_A",))}
    target = ValidationTargetContext("SYNTH_UBL_INVOICE")
    real = _detection(None, version=SyntaxVersion.UNKNOWN)
    with_target = _resolve_with_target(planned, real, target=target, parser=_parser("ubl_invoice"),
                                       registry=registry, model_type="Invoice", code_lists=("CL_A",))
    _assert_empty(with_target, ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET",))
    # Même avec une détection cohérente du profil PLANNED, la cible ne l'active pas.
    with_target_resolved = _resolve_with_target(planned, _detection_for(planned), target=target,
                                                registry=registry, code_lists=("CL_A",))
    _assert_empty(with_target_resolved, ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET",))
    # AUTO (resolution_context=None) : comportement historique conservé.
    auto = _resolve(planned, registry=registry, code_lists=("CL_A",))
    assert auto.executable_rulesets == ("SYNTH_RULESET",) and auto.reason is ResolutionReason.OK
    # UNSUPPORTED : refus inchangé dans les deux modes.
    unsupported = _profile(profile_status=ProfileStatus.UNSUPPORTED, declared_rulesets=("SYNTH_RULESET",))
    _assert_empty(_resolve(unsupported, registry=registry, code_lists=("CL_A",)),
                  ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET",))
    _assert_empty(_resolve_with_target(unsupported, real, target=target, registry=registry, code_lists=("CL_A",)),
                  ResolutionReason.UNSUPPORTED_PROFILE, ("SYNTH_RULESET",))
    # Registry réel : profil PLANNED sous cible explicite → UNSUPPORTED_PROFILE, jamais le bundle BASE.
    # R15-b — profil actualisé : ce contrôle portait sur PEPPOL_BIS_UBL_INVOICE, alors PLANNED ; il est
    # conservé à l'identique sur un profil de facture qui reste PLANNED (AIFE_FULL_UBL_INVOICE).
    planned_real = get_profile("AIFE_FULL_UBL_INVOICE")
    assert planned_real.profile_status is ProfileStatus.PLANNED
    real_planned = _resolve_with_target(planned_real, real, target=ValidationTargetContext(planned_real.profile_id))
    _assert_empty(real_planned, ResolutionReason.UNSUPPORTED_PROFILE, planned_real.declared_rulesets)
    assert BASELINE not in real_planned.declared_rulesets
    # Peppol BIS Invoice (avant : PLANNED → UNSUPPORTED_PROFILE) : profil activé à marqueurs requis ; une
    # cible que la détection n'a pas confirmée n'exécute rien (RULESET_INCOMPATIBLE), jamais le bundle BASE.
    peppol = get_profile("PEPPOL_BIS_UBL_INVOICE")
    assert peppol.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    real_peppol = _resolve_with_target(peppol, real, target=ValidationTargetContext(peppol.profile_id))
    _assert_empty(real_peppol, ResolutionReason.RULESET_INCOMPATIBLE, peppol.declared_rulesets)
    assert BASELINE not in real_peppol.declared_rulesets


def test_target_context_misuse_raises():
    profile = get_profile("AIFE_BASE_UBL_INVOICE")
    real = _detection(None, version=SyntaxVersion.UNKNOWN)
    with pytest.raises(ValueError) as wrong_type:
        _resolve_with_target(profile, real, target="AIFE_BASE_UBL_INVOICE")  # type: ignore[arg-type]
    assert str(wrong_type.value) == "RESOLUTION_CONTEXT_INVALID"
    with pytest.raises(ValueError) as mismatch:
        _resolve_with_target(get_profile("AIFE_FULL_UBL_INVOICE"), real)
    assert str(mismatch.value) == "TARGET_PROFILE_MISMATCH"
    with pytest.raises(ValueError) as none_profile:
        _resolve_with_target(None, real)
    assert str(none_profile.value) == "TARGET_PROFILE_MISMATCH"


# ============================================================
# R13 / G-04 (INC-1) — clause profile_coherent sous cible explicite
# ============================================================

def test_g04_explicit_target_with_required_markers_never_completes_unresolved_profile():
    """Une cible qui déclare des marqueurs requis (EN16931 CreditNote) ne
    complète jamais un profil que R5 n'a pas reconnu ; un profil sans marqueur
    requis (AIFE BASE Invoice) garde la complétion historique."""
    from pathlib import Path

    from pipeline.parser_resolver import resolve_parser
    from profiles.detector import detect_document
    from profiles.registry import get_profile
    from rules.dispatcher import available_code_list_ids

    root = Path(__file__).resolve().parent.parent
    registry = {r.ruleset_id: r for r in list_rulesets()}

    def resolve(document, profile_id, model_type, detect=detect_document):
        profile = get_profile(profile_id)
        parser = resolve_parser(syntax=profile.syntax, syntax_version=profile.syntax_version,
                                document_type=profile.document_type)
        return resolve_rulesets(
            profile=profile, detection=detect(document), parser_resolution=parser,
            ruleset_registry=registry, model_type=model_type,
            available_code_lists=available_code_list_ids(),
            resolution_context=ValidationTargetContext(profile_id=profile_id))

    unrecognised = resolve(root / "tests" / "fixtures" / "creditnote_ubl_sans_profil.xml",
                           "EN16931_CORE_UBL_CREDITNOTE", "CreditNote")
    assert unrecognised.supported is False and unrecognised.executable_rulesets == ()
    assert unrecognised.reason is ResolutionReason.RULESET_INCOMPATIBLE
    # R15 : la facture AIFE porte le marqueur du profil EN 16931. La complétion
    # historique porte sur la détection que le service historique demande (profil
    # non résolu) ; sous la détection complète, le profil EN 16931 reconnu n'est
    # jamais écrasé par la cible AIFE.
    aife_invoice = root / "data" / "valid" / "ubl_valide_complet.xml"
    assert detect_document(aife_invoice).resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    assert _legacy_service_detection(aife_invoice).resolved_profile_id is None
    legacy = resolve(aife_invoice, "AIFE_BASE_UBL_INVOICE", "Invoice", detect=_legacy_service_detection)
    assert legacy.supported is True and legacy.reason is ResolutionReason.OK
    overridden = resolve(aife_invoice, "AIFE_BASE_UBL_INVOICE", "Invoice")
    assert overridden.supported is False and overridden.executable_rulesets == ()
    assert overridden.reason is ResolutionReason.RULESET_INCOMPATIBLE
    # Facture sans identification de profil, détection complète : complétion historique.
    plain = resolve(root / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml", "AIFE_BASE_UBL_INVOICE", "Invoice")
    assert plain.supported is True and plain.reason is ResolutionReason.OK
