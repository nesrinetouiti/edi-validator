# -*- coding: utf-8 -*-
"""Avenant A4 du 20/11/2026 — choix du profil de validation CII par
compatibilité structurelle (docs/multiprofile/AVENANT_A4_SELECTION_CII_PAR_
COMPATIBILITE_2026-11-20.md ; texte approuvé : AMENDEMENT_PROPOSE_V2, cas du § 3).

Quatre notions, jamais confondues : profil identifié (détection, toujours nul
pour CII), compatibilité structurelle (observation COMPATIBLE / NON_COMPATIBLE /
NON_ETABLIE), profil de validation choisi (CII_D16B_INVOICE, provenance
CHOSEN_BY_STRUCTURAL_COMPATIBILITY), version réelle du document (non établie,
avec ou sans cible).

Exception R9-A4 : sans cible, le schéma D16B n'est exécuté (une fois) que si les
sept conditions cumulatives sont réunies ; chaque condition fausse → aucun schéma
exécuté (espions du validateur). COMPATIBLE → une seule exécution, résultat
réutilisé ; NON_COMPATIBLE → ni xsd_used, ni erreur de structure, ni
sources_validation ; NON_ETABLIE → aucun profil choisi, défaillance technique.

Les attendus sont écrits à la main d'après l'avenant (textes exacts du § 2).
"""
from __future__ import annotations

import dataclasses
import shutil

import pytest

import pipeline.validator as validator
import pipeline.xsd_validator as xsd_engine
from pipeline.validator import (
    LEGACY_AIFE_BASE_INVOICE_SERVICE,
    StructuralCompatibility,
    _structural_compatibility_candidate,
    validate_document,
    validate_invoice,
)
from profiles.detector import detect_document, inspect_document
from profiles.models import ContainerFormat, ProfileStatus, SyntaxType, SyntaxVersion, ValidationLevel
from profiles.registry import ResourceInventory, list_profiles
from profiles.resolution_context import (
    CII_CHOSEN_BY_COMPATIBILITY_SENTENCE,
    CII_SPECIFICATION_CONFIRMED,
    CII_VERSION_NOT_ESTABLISHED_SENTENCE,
    EXPLICIT_TARGET_REQUIRED_PROFILE_IDS,
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    STRUCTURAL_COMPATIBILITY_COMPATIBLE,
    STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL,
    STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE,
    STRUCTURAL_COMPATIBILITY_NOT_ESTABLISHED,
    STRUCTURAL_COMPATIBILITY_PROFILE_IDS,
    TARGET_PROVENANCE_DETECTION,
    TARGET_PROVENANCE_EXPLICIT_CONFIRMED,
    TARGET_PROVENANCE_EXPLICIT_REQUIRED,
    TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY,
    ValidationTargetContext,
)
from tests.test_cii_invoice_d16b import (
    AIFE_INVOICE,
    CATALOGUE_ROWS,
    CII_COMPATIBILITY_SENTENCE,
    CII_ROOT_FIXTURES,
    CII_RULESET,
    CII_VERSION_SENTENCE,
    FIX,
    LEGACY_CII_MESSAGE,
    NOT_COMPATIBLE_MESSAGE,
    ORACLE_CII,
    PEPPOL_INVOICE,
    PROFILE_ID,
    PROJECT_ROOT,
    READ_FIXTURES,
    REFERENCE,
    REFUSED_FIXTURES,
    SYN,
    TARGET,
    UBL_CREDIT_NOTE,
    UBL_INVOICE,
    UNKNOWN_CII_MESSAGE,
    XSD_DIR,
    XSD_NAME,
    XSD_PATH,
    XSD_SHA256,
    _codes,
    _Spies,
)
from profiles.registry import ResourceDescriptor

BOTH_VERSIONS = SYN / "cii_bordure_d22b_valide_aussi_d16b.xml"
D22B_ONLY = SYN / "cii_bordure_d22b_element_propre_a_d22b.xml"
# Les 12 exemples officiels du référentiel (vecteurs « SANS_CIBLE » actualisés, clause C9), écrits à la main.
OFFICIAL_COMPATIBLE = [
    "officiel_cen/CII_business_example_01.xml", "officiel_cen/CII_example1.xml", "officiel_cen/CII_example2.xml",
    "officiel_cen/CII_example3__instantane_cen.xml", "officiel_cen/CII_example4.xml", "officiel_cen/CII_example5.xml",
    "officiel_cen/CII_example6.xml", "officiel_cen/CII_example7.xml", "officiel_cen/CII_example8.xml",
    "officiel_cen/CII_example9.xml", "officiel_cen/XRechnung-O.xml", "officiel_cen/huf_example_cii.xml",
]
# Spécification d'un autre guide (FERD) : les 3 vecteurs MARQUEUR_NON_EN16931_EXACT.
OFFICIAL_OTHER_SPECIFICATION = [
    "officiel_cen/CII-BR-CO-10-RoundingIssue.xml", "officiel_cen/CII_business_example_02.xml",
    "officiel_cen/CII_business_example_Z.xml",
]
STRUCTURE_NOT_COMPATIBLE = [
    FIX / row["fixture"] for row in CATALOGUE_ROWS
    if row["declaration_specification"] == CII_SPECIFICATION_CONFIRMED and "structure=FAILED" in row["resultat_cible_d16b"]
] + [ORACLE_CII]
UNKNOWN_PROFILE_RECOMMENDATION = (
    "Vérifiez que le document indique le profil de facturation attendu et que ce profil correspond au type de "
    "document transmis (facture ou avoir), puis relancez la validation.")


def _run(path, tmp_path, **kwargs):
    return validate_document(str(path), output_dir=str(tmp_path), **kwargs)


def _public(report):
    return {key: value for key, value in report.items() if key not in ("_filepath", "date_validation")}


class _SchemaSpy:
    """Toute exécution de schéma passe par l'un de ces trois points : chargement
    d'un schéma par le validateur XSD (cache compris), exécution du schéma
    sélectionné par l'orchestrateur, validateur historique. Les trois sont
    comptés."""

    def __init__(self, monkeypatch):
        self.loaded = []
        self.selected = []
        self.legacy = 0
        real_load = xsd_engine._load_schema
        real_selected = validator._validate_selected_xsd
        real_legacy = validator.validate_xsd

        def load(path):
            self.loaded.append(str(path).replace("\\", "/").rsplit("/", 1)[-1])
            return real_load(path)

        def selected(accepted, xsd_file, *args, **kwargs):
            self.selected.append(xsd_file.name)
            return real_selected(accepted, xsd_file, *args, **kwargs)

        def legacy(accepted, **kwargs):
            self.legacy += 1
            return real_legacy(accepted, **kwargs)

        monkeypatch.setattr(xsd_engine, "_load_schema", load)
        monkeypatch.setattr(validator, "_validate_selected_xsd", selected)
        monkeypatch.setattr(validator, "validate_xsd", legacy)

    def nothing(self):
        return self.loaded == [] and self.selected == [] and self.legacy == 0

    def once(self):
        return self.selected == [XSD_NAME] and self.loaded == [XSD_NAME] and self.legacy == 0


def _with_specification(tmp_path, value, name):
    """Copie du document de référence dont seul l'identifiant de spécification change (valeur écrite à la main)."""
    text = (SYN / REFERENCE).read_text(encoding="utf-8")
    original = "<ram:ID>urn:cen.eu:en16931:2017</ram:ID>"
    assert text.count(original) == 1
    path = tmp_path / name
    path.write_text(text.replace(original, f"<ram:ID>{value}</ram:ID>"), encoding="utf-8")
    return path


def _descriptor(**overrides):
    values = dict(resource_id="CII_D16B_INVOICE_SCHEMA", logical_ref="CII_D16B_INVOICE_SCHEMA",
                  relative_path=XSD_PATH, sha256=XSD_SHA256, version="100.D16B", source_ref=None, enabled=True)
    values.update(overrides)
    return ResourceDescriptor(**values)


# ============================================================
# Libellés, liste fermée, phrases
# ============================================================

def test_closed_list_labels_and_sentences():
    assert STRUCTURAL_COMPATIBILITY_PROFILE_IDS == frozenset({PROFILE_ID})
    assert isinstance(STRUCTURAL_COMPATIBILITY_PROFILE_IDS, frozenset)
    assert STRUCTURAL_COMPATIBILITY_PROFILE_IDS <= EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
    assert not (STRUCTURAL_COMPATIBILITY_PROFILE_IDS & INTERNAL_TARGET_CONTEXT_PROFILE_IDS)  # jamais une détection
    # Correction (a) de l'avenant : provenance propre, jamais « CONFIRMED », jamais celle de la détection ou de la
    # cible explicite.
    assert TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY == "CHOSEN_BY_STRUCTURAL_COMPATIBILITY"
    assert "CONFIRMED" not in TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
    assert TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY not in (
        TARGET_PROVENANCE_DETECTION, TARGET_PROVENANCE_EXPLICIT_CONFIRMED, TARGET_PROVENANCE_EXPLICIT_REQUIRED)
    assert STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL == "STRUCTURAL_COMPATIBILITY"
    assert "CONFIRMED" not in STRUCTURAL_COMPATIBILITY_CONTEXT_LABEL
    assert validator.PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY == "STRUCTURAL_COMPATIBILITY"
    assert validator.PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY not in (
        validator.PROFILE_SOURCE_DETECTION, validator.PROFILE_SOURCE_EXPLICIT_TARGET,
        validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT, validator.PROFILE_SOURCE_NONE)
    assert (STRUCTURAL_COMPATIBILITY_COMPATIBLE, STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE,
            STRUCTURAL_COMPATIBILITY_NOT_ESTABLISHED) == ("COMPATIBLE", "NON_COMPATIBLE", "NON_ETABLIE")
    assert validator.STEP_STRUCTURAL_COMPATIBILITY == "observe_structural_compatibility"
    # Phrases exactes de l'avenant (§ 2, point 7) ; les constantes de tests sont écrites à la main.
    assert CII_VERSION_NOT_ESTABLISHED_SENTENCE == CII_VERSION_SENTENCE == (
        "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document.")
    assert CII_CHOSEN_BY_COMPATIBILITY_SENTENCE == CII_COMPATIBILITY_SENTENCE == (
        "Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format CII D16B ; il a "
        "été contrôlé selon ce format.")


# ============================================================
# COMPATIBLE : choisi par compatibilité, une seule exécution, résultat de la cible
# ============================================================

def test_compatible_document_is_chosen_without_target_with_a_single_schema_execution(monkeypatch, tmp_path):
    path = SYN / REFERENCE
    detection = detect_document(path)
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    spy = _SchemaSpy(monkeypatch)
    result = _run(path, tmp_path)
    trace, report = result.trace, result.report
    assert spy.once()                                                    # une seule exécution du schéma
    # Quatre notions distinctes.
    assert trace.detected_profile_id is None and trace.detection == detection           # profil identifié : nul
    assert trace.requested_target is None and trace.service_context is None
    assert trace.structural_compatibility == StructuralCompatibility(
        profile_id=PROFILE_ID, outcome="COMPATIBLE", schema_executed=XSD_NAME, reason=None)
    assert trace.selected_profile_id == PROFILE_ID                                      # profil de validation
    assert trace.profile_source == validator.PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY
    assert trace.target_provenance == "CHOSEN_BY_STRUCTURAL_COMPATIBILITY"
    assert trace.internal_target_context == "STRUCTURAL_COMPATIBILITY"
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN                       # version : non établie
    assert trace.resolution_input is trace.detection
    assert trace.cii_specification_policy.classification == CII_SPECIFICATION_CONFIRMED
    assert trace.executed_steps == [
        "check_file", "detect_document", "load_resource_inventory", "resolve_schema",
        "observe_structural_compatibility", "validate_xsd", "resolve_parser", "parse", "resolve_rulesets",
        "dispatch_rules", "generate_report"]
    # Valeurs et clés publiées inchangées (format de validation appliqué, clause C12).
    assert report["format_detecte"] == "CII D16B" and report["syntax_version"] == "CII_D16B"
    assert report["profile_id"] == PROFILE_ID and report["xsd_used"] == XSD_NAME and report["xsd_status"] == "PASSED"
    assert report["ruleset_used"] == [CII_RULESET] and report["code_statut"] == 250
    mention = report["portee_validation"]["mention"]
    # R18, lot 7 — attendu actualisé au report sur c1f532f6 (avant : « (54 règle(s) évaluée(s)) ») : 64 règles
    # évaluées avec les dix règles du lot 7.
    # R18, lot 8 — attendu actualisé au report sur 3384d654 (avant : « (64 règle(s) évaluée(s)) ») : 67 règles
    # évaluées, relevé sur le pipeline réel (74 appelées, sept sans objet pour ce document).
    assert mention == (
        CII_COMPATIBILITY_SENTENCE + " Contrôles réalisés avec succès sur le périmètre actuellement pris en charge "
        "(67 règle(s) évaluée(s)). La conformité complète à EN 16931 (CII D16B) n'a pas été établie. "
        + CII_VERSION_SENTENCE)


@pytest.mark.parametrize("fixture", READ_FIXTURES)
def test_chosen_by_compatibility_gives_the_result_of_the_explicit_target(tmp_path, fixture):
    """Même rapport que la cible explicite, aux deux différences près que l'avenant impose : la mention de
    portée commence par la phrase du choix par compatibilité ; la provenance (trace) est propre."""
    chosen = _run(FIX / fixture, tmp_path / "auto")
    explicit = _run(FIX / fixture, tmp_path / "cible", service_context=TARGET)
    assert explicit.trace.selected_profile_id == PROFILE_ID and explicit.report["xsd_status"] == "PASSED"
    auto_report, target_report = _public(chosen.report), _public(explicit.report)
    auto_mention = auto_report["portee_validation"].pop("mention")
    target_mention = target_report["portee_validation"].pop("mention")
    assert auto_report == target_report
    assert auto_mention == CII_COMPATIBILITY_SENTENCE + " " + target_mention
    assert target_mention.endswith(" " + CII_VERSION_SENTENCE) and CII_COMPATIBILITY_SENTENCE not in target_mention
    # La compatibilité n'est jamais présentée comme une conformité : la mention de portée est conservée.
    assert "n'a pas été établie" in auto_mention or "n'est pas établie" in auto_mention
    assert chosen.trace.rule_scope == explicit.trace.rule_scope
    assert chosen.trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
    assert explicit.trace.target_provenance == TARGET_PROVENANCE_EXPLICIT_REQUIRED
    assert explicit.trace.structural_compatibility is None                # sous cible : aucune observation
    assert (chosen.trace.requested_target, explicit.trace.requested_target) == (None, PROFILE_ID)


@pytest.mark.parametrize("fixture", OFFICIAL_COMPATIBLE)
def test_the_twelve_official_examples_are_chosen_by_compatibility(monkeypatch, tmp_path, fixture):
    spy = _SchemaSpy(monkeypatch)
    result = _run(FIX / fixture, tmp_path)
    assert spy.once()
    assert result.trace.selected_profile_id == PROFILE_ID and result.trace.detected_profile_id is None
    assert result.trace.structural_compatibility.outcome == "COMPATIBLE"
    assert result.trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
    mention = result.report["portee_validation"]["mention"]
    assert mention.startswith(CII_COMPATIBILITY_SENTENCE) and mention.endswith(CII_VERSION_SENTENCE)


def test_document_valid_in_d16b_and_d22b_is_chosen_and_a_d22b_only_document_never_is(monkeypatch, tmp_path):
    spy = _SchemaSpy(monkeypatch)
    both = _run(BOTH_VERSIONS, tmp_path / "deux")
    assert spy.once()
    assert both.trace.selected_profile_id == PROFILE_ID and both.trace.detected_profile_id is None
    assert both.trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert both.report["portee_validation"]["mention"].endswith(CII_VERSION_SENTENCE)
    monkeypatch.undo()
    spy = _SchemaSpy(monkeypatch)
    only = _run(D22B_ONLY, tmp_path / "d22b")
    assert spy.once()                                                    # observation, puis rien d'autre
    assert only.trace.selected_profile_id is None
    assert only.trace.structural_compatibility.outcome == "NON_COMPATIBLE"
    assert only.report["erreurs"][0]["message"] == NOT_COMPATIBLE_MESSAGE
    assert not any(profile.syntax_version is SyntaxVersion.CII_D22B for profile in list_profiles())  # aucun repli


# ============================================================
# NON_COMPATIBLE : rien n'est publié comme exécuté
# ============================================================

@pytest.mark.parametrize("path", STRUCTURE_NOT_COMPATIBLE, ids=[p.name for p in STRUCTURE_NOT_COMPATIBLE])
def test_not_compatible_publishes_neither_schema_nor_structure_errors_nor_sources(monkeypatch, tmp_path, path):
    spies = _Spies(monkeypatch)
    spy = _SchemaSpy(monkeypatch)
    result = _run(path, tmp_path)
    trace, report = result.trace, result.report
    assert spy.once()
    assert trace.structural_compatibility == StructuralCompatibility(
        profile_id=PROFILE_ID, outcome="NON_COMPATIBLE", schema_executed=XSD_NAME, reason=None)
    assert trace.selected_profile_id is None and trace.profile is None and trace.target_provenance is None
    assert trace.profile_source == validator.PROFILE_SOURCE_NONE and trace.cii_specification_policy is None
    assert trace.xsd_result is None and trace.xsd_used is None
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN" and report["sources_validation"] == {}
    assert report["nb_erreurs"] == 1 and _codes(report) == ["UNKNOWN_PROFILE"]       # aucune erreur de structure
    assert all(error["niveau"] != "SYNTAXIQUE XSD" for error in report["erreurs"])
    assert report["erreurs"][0]["message"] == NOT_COMPATIBLE_MESSAGE
    assert report["erreurs"][0]["recommandation"] == UNKNOWN_PROFILE_RECOMMENDATION
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["profile_id"] is None
    assert report["format_detecte"] == "CII D22B" and report["syntax_version"] == "UNKNOWN"   # libellé historique
    assert "portee_validation" not in report


def test_not_compatible_message_says_what_the_avenant_requires():
    assert "sa structure n'est pas celle du format CII D16B" in NOT_COMPATIBLE_MESSAGE
    assert CII_VERSION_SENTENCE in NOT_COMPATIBLE_MESSAGE
    assert "demandez explicitement son contrôle comme facture CII D16B" in NOT_COMPATIBLE_MESSAGE
    for forbidden in (PROFILE_ID, "rsm:", "ram:", "CrossIndustryInvoice", "D22B", "BR-", "non reconnu"):
        assert forbidden not in NOT_COMPATIBLE_MESSAGE


# ============================================================
# NON_ETABLIE : aucun profil choisi, défaillance technique publiée comme telle
# ============================================================

def _assert_not_established(result, reason):
    trace, report = result.trace, result.report
    assert trace.structural_compatibility.outcome == "NON_ETABLIE"
    assert trace.structural_compatibility.reason == reason and trace.structural_compatibility.schema_executed is None
    assert trace.selected_profile_id is None and trace.profile is None and trace.target_provenance is None
    assert trace.technical_failure.step == "observe_structural_compatibility"
    assert report["processing_status"] == "TECHNICAL_FAILURE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["validation_level"] == "DETECTION_ONLY" and report["profile_id"] is None
    assert report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN" and report["sources_validation"] == {}
    assert _codes(report) == ["TECHNICAL_FAILURE"] and report["code_statut"] == 251
    message = report["erreurs"][0]["message"]
    assert message.startswith("Défaillance technique lors de l'étape 'observe_structural_compatibility' : ")
    assert ("La compatibilité de la structure de ce document avec le format CII D16B n'a pas pu être établie : "
            "aucun profil de facturation n'a été choisi et le document n'a pas été contrôlé.") in message
    assert message.endswith(" " + CII_VERSION_SENTENCE)
    assert "non reconnu" not in message and "UNKNOWN_PROFILE" not in _codes(report)
    assert report["erreurs"][0]["recommandation"].startswith("Aucune correction du document n'est demandée")
    return message


@pytest.mark.parametrize("descriptor, reason", [
    (None, "SCHEMA_NOT_DECLARED"),
    (_descriptor(enabled=False), "UNSUPPORTED_PROFILE"),
    (_descriptor(sha256="0" * 64), "SCHEMA_HASH_MISMATCH"),
    (_descriptor(relative_path=XSD_DIR + "/uncefact/data/standard/ABSENT.xsd"), "SCHEMA_FILE_MISSING"),
], ids=["non_declaree", "desactivee", "empreinte_fausse", "fichier_absent"])
def test_unavailable_resource_chooses_no_profile_and_runs_no_schema(monkeypatch, tmp_path, descriptor, reason):
    """Condition (6) fausse : aucun schéma exécuté ; compatibilité NON_ETABLIE ; aucun choix."""
    spies = _Spies(monkeypatch)
    spy = _SchemaSpy(monkeypatch)
    resources = {} if descriptor is None else {descriptor.resource_id: descriptor}
    result = _run(SYN / REFERENCE, tmp_path, inventory=ResourceInventory(resources=resources))
    assert spy.nothing() and sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    message = _assert_not_established(result, reason)
    assert f"ressource de validation indisponible (raison : {reason})" in message
    assert result.trace.technical_failure.exception_type == "StructuralCompatibilityNotEstablished"


def test_unreadable_schema_chooses_no_profile(monkeypatch, tmp_path):
    """Schéma illisible (import manquant) : l'exécution n'aboutit pas, aucun profil choisi."""
    spies = _Spies(monkeypatch)
    root = tmp_path / "root"
    shutil.copytree(PROJECT_ROOT / XSD_DIR, root / XSD_DIR)
    (root / XSD_DIR / "uncefact" / "data" / "standard"
     / "CrossIndustryInvoice_UnqualifiedDataType_100pD16B.xsd").unlink()
    inventory = ResourceInventory(resources={"CII_D16B_INVOICE_SCHEMA": _descriptor()})
    with pytest.warns(Warning):
        result = validate_document(str(SYN / REFERENCE), output_dir=str(tmp_path / "out"),
                                   inventory=inventory, project_root=root)
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    reason = result.trace.structural_compatibility.reason
    assert reason == result.trace.technical_failure.exception_type and reason != "StructuralCompatibilityNotEstablished"
    _assert_not_established(result, reason)
    assert str(root) not in str(result.report)


@pytest.mark.parametrize("target", ["_load_schema", "resolve_schema"])
def test_technical_exception_during_the_observation_chooses_no_profile(monkeypatch, tmp_path, target):
    def broken(*_args, **_kwargs):
        raise OSError("détail interne /chemin/secret")

    if target == "_load_schema":
        monkeypatch.setattr(xsd_engine, "_load_schema", broken)
    else:
        real = validator.resolve_schema

        def resolve(detection, profiles, inventory, *args, **kwargs):
            if kwargs.get("resolution_context") is not None:
                raise OSError("détail interne /chemin/secret")
            return real(detection, profiles, inventory, *args, **kwargs)

        monkeypatch.setattr(validator, "resolve_schema", resolve)
    result = _run(SYN / REFERENCE, tmp_path)
    message = _assert_not_established(result, "OSError")
    assert "secret" not in message and isinstance(result.trace.technical_failure.cause, OSError)


# ============================================================
# Exception R9-A4 : chaque condition (1) à (7) fausse → aucun schéma exécuté
# ============================================================

def test_condition_1_service_context_or_target_runs_no_observation(monkeypatch, tmp_path):
    # Service historique AIFE : gate de format, aucun schéma.
    spy = _SchemaSpy(monkeypatch)
    legacy = _run(SYN / REFERENCE, tmp_path / "aife", service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert spy.nothing() and legacy.trace.structural_compatibility is None
    assert legacy.report["erreurs"][0]["message"] == LEGACY_CII_MESSAGE                 # inchangé, sans phrase
    # Cible d'un autre profil : refus, aucune observation, aucun schéma.
    for index, profile_id in enumerate(("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE",
                                        "EN16931_CORE_UBL_CREDITNOTE")):
        other = _run(SYN / REFERENCE, tmp_path / str(index),
                     service_context=ValidationTargetContext(profile_id=profile_id))
        assert other.trace.structural_compatibility is None and other.trace.selected_profile_id is None
        assert CII_VERSION_SENTENCE not in str(other.report)                            # autres profils : intacts
    assert spy.nothing()
    # Cible CII D16B : contrôle demandé (une exécution, celle de la cible), jamais une observation.
    targeted = _run(SYN / REFERENCE, tmp_path / "cible", service_context=TARGET)
    assert spy.once() and targeted.trace.structural_compatibility is None
    assert targeted.trace.target_provenance == TARGET_PROVENANCE_EXPLICIT_REQUIRED


def test_condition_2_a_resolved_profile_runs_no_observation(monkeypatch, tmp_path):
    real = validator.resolve_profile

    def resolved(observation, **kwargs):
        detection = real(observation, **kwargs)
        return dataclasses.replace(detection, resolved_profile_id="EN16931_CORE_UBL_INVOICE")

    monkeypatch.setattr(validator, "resolve_profile", resolved)
    spy = _SchemaSpy(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path)
    assert XSD_NAME not in spy.selected and XSD_NAME not in spy.loaded
    assert result.trace.structural_compatibility is None and result.trace.selected_profile_id != PROFILE_ID


def test_condition_3_non_cii_documents_run_no_observation(monkeypatch, tmp_path):
    spy = _SchemaSpy(monkeypatch)
    for index, path in enumerate((UBL_INVOICE, UBL_CREDIT_NOTE, PEPPOL_INVOICE, AIFE_INVOICE,
                                  PROJECT_ROOT / "tests" / "fixtures" / "unknown_format.xml",
                                  FIX / "synthetique" / "cii_racine_autre_espace_de_noms.xml")):
        result = _run(path, tmp_path / str(index))
        assert result.trace.structural_compatibility is None, path.name
        assert CII_VERSION_SENTENCE not in str(result.report), path.name
    assert XSD_NAME not in spy.selected and XSD_NAME not in spy.loaded
    # Conteneur PDF (parcours conteneur inchangé) : aucune observation, aucun schéma CII.
    pdf = tmp_path / "document.pdf"
    pdf.write_bytes(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n")
    result = _run(pdf, tmp_path / "pdf")
    assert result.trace.structural_compatibility is None and XSD_NAME not in spy.loaded


def test_condition_3_helper_requires_xml_container_and_cii_syntax():
    observation = inspect_document(SYN / REFERENCE)
    detection = detect_document(SYN / REFERENCE)
    profiles = {p.profile_id: p for p in list_profiles()}
    assert _structural_compatibility_candidate(None, None, detection, observation, profiles)[0].profile_id == PROFILE_ID
    for changed in (dataclasses.replace(detection, container_format=ContainerFormat.PDF_GENERIC),
                    dataclasses.replace(detection, syntax=SyntaxType.UBL)):
        assert _structural_compatibility_candidate(None, None, changed, observation, profiles) is None
    assert _structural_compatibility_candidate(
        None, None, detection, dataclasses.replace(observation, cii_specification_declaration=None), profiles) is None
    # Conditions (1) et (2) au niveau de la fonction.
    assert _structural_compatibility_candidate(TARGET, None, detection, observation, profiles) is None
    assert _structural_compatibility_candidate(None, profiles[PROFILE_ID], detection, observation, profiles) is None
    assert _structural_compatibility_candidate(
        None, None, dataclasses.replace(detection, resolved_profile_id="EN16931_CORE_UBL_INVOICE"),
        observation, profiles) is None


FACTURX_AND_OTHER_SPECIFICATIONS = {
    "facturx_minimum.xml": "urn:factur-x.eu:1p0:minimum",
    "facturx_basicwl.xml": "urn:factur-x.eu:1p0:basicwl",
    "facturx_basic.xml": "urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic",
    "facturx_extended.xml": "urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended",
    "cius_xrechnung.xml": "urn:cen.eu:en16931:2017#compliant#urn:xoev-de:kosit:standard:xrechnung_2.3",
    "extension.xml": "urn:cen.eu:en16931:2017#conformant#urn:exemple:extension",
    "casse.xml": "URN:CEN.EU:EN16931:2017",
    "espace_final.xml": "urn:cen.eu:en16931:2017 ",
}


@pytest.mark.parametrize("name", sorted(FACTURX_AND_OTHER_SPECIFICATIONS))
def test_condition_4_specification_not_exact_runs_no_schema(monkeypatch, tmp_path, name):
    path = _with_specification(tmp_path, FACTURX_AND_OTHER_SPECIFICATIONS[name], name)
    spy = _SchemaSpy(monkeypatch)
    result = _run(path, tmp_path / "out")
    assert spy.nothing()
    assert result.trace.structural_compatibility is None and result.trace.selected_profile_id is None
    assert _codes(result.report) == ["UNKNOWN_PROFILE"]
    assert result.report["erreurs"][0]["message"] == UNKNOWN_CII_MESSAGE


@pytest.mark.parametrize("fixture", REFUSED_FIXTURES + OFFICIAL_OTHER_SPECIFICATION)
def test_condition_4_absent_repeated_or_other_specification_runs_no_schema(monkeypatch, tmp_path, fixture):
    spy = _SchemaSpy(monkeypatch)
    result = _run(FIX / fixture, tmp_path)
    assert spy.nothing() and result.trace.structural_compatibility is None
    assert result.trace.selected_profile_id is None and result.trace.cii_specification_policy is None
    assert result.report["erreurs"][0]["message"] == UNKNOWN_CII_MESSAGE
    assert result.report["processing_status"] == "UNKNOWN_PROFILE" and result.report["xsd_used"] is None


@pytest.mark.parametrize("change", [
    "absent", {"profile_status": ProfileStatus.PLANNED}, {"profile_status": ProfileStatus.UNSUPPORTED},
    {"max_validation_level": ValidationLevel.DETECTION_ONLY}, {"max_validation_level": ValidationLevel.NOT_STARTED},
], ids=["absent", "planned", "unsupported", "plafond_detection", "plafond_non_demarre"])
def test_condition_5_profile_absent_planned_or_unsupported_runs_no_schema(monkeypatch, tmp_path, change):
    profiles = {p.profile_id: p for p in list_profiles()}
    if change == "absent":
        del profiles[PROFILE_ID]
    else:
        profiles[PROFILE_ID] = dataclasses.replace(profiles[PROFILE_ID], **change)
    spy = _SchemaSpy(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path, registry=profiles)
    assert spy.nothing() and result.trace.structural_compatibility is None
    assert result.trace.selected_profile_id is None and _codes(result.report) == ["UNKNOWN_PROFILE"]


@pytest.mark.parametrize("closed_list", [
    frozenset(), frozenset({PROFILE_ID, "EN16931_CORE_UBL_INVOICE"}), frozenset({"EN16931_CORE_UBL_INVOICE"}),
], ids=["vide", "deux_profils", "autre_profil"])
def test_condition_7_closed_list_of_a_single_cii_schema_or_no_schema(monkeypatch, tmp_path, closed_list):
    monkeypatch.setattr(validator, "STRUCTURAL_COMPATIBILITY_PROFILE_IDS", closed_list)
    spy = _SchemaSpy(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path)
    assert spy.nothing() and result.trace.structural_compatibility is None
    assert result.trace.selected_profile_id is None


def test_condition_7_the_schema_path_is_the_closed_cii_d16b_path(monkeypatch, tmp_path):
    # Un profil de la liste qui ne serait pas servi par le chemin fermé du schéma D16B n'est jamais observé.
    monkeypatch.setattr(validator, "CII_D16B_SCHEMA_PROFILE_IDS", frozenset())
    spy = _SchemaSpy(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path)
    assert spy.nothing() and result.trace.structural_compatibility is None


# ============================================================
# Cibles explicites : rapports d'avant, plus la phrase C12
# ============================================================

@pytest.mark.parametrize("fixture", CII_ROOT_FIXTURES + ["__oracle__"])
def test_explicit_target_reports_carry_the_version_sentence_and_no_compatibility_sentence(tmp_path, fixture):
    path = ORACLE_CII if fixture == "__oracle__" else FIX / fixture
    result = _run(path, tmp_path, service_context=TARGET)
    report = result.report
    assert result.trace.structural_compatibility is None
    assert result.trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert report["profile_id"] == PROFILE_ID
    mention = report["portee_validation"]["mention"]
    assert mention.endswith(" " + CII_VERSION_SENTENCE) and mention.count(CII_VERSION_SENTENCE) == 1
    assert CII_COMPATIBILITY_SENTENCE not in str(report)
    # Les messages publiés ne sont pas modifiés par la phrase (elle est portée par la mention de portée).
    assert all(CII_VERSION_SENTENCE not in (error.get("message") or "") for error in report["erreurs"])


# ============================================================
# Ce qui ne change pas : service historique AIFE (oracle V3), autres profils
# ============================================================

def test_legacy_aife_service_on_a_cii_document_is_unchanged(monkeypatch, tmp_path):
    for index, path in enumerate((ORACLE_CII, SYN / REFERENCE, BOTH_VERSIONS)):
        spy = _SchemaSpy(monkeypatch)
        report = validate_invoice(str(path), output_dir=str(tmp_path / str(index)))
        assert spy.nothing()
        assert _codes(report) == ["IRR_TYPE"] and report["erreurs"][0]["message"] == LEGACY_CII_MESSAGE
        assert report["format_detecte"] == "CII D22B" and report["profil"] == "INCONNU"
        assert "portee_validation" not in report and CII_VERSION_SENTENCE not in str(report)
        monkeypatch.undo()


def test_other_profiles_are_untouched(tmp_path):
    for index, (path, profile_id) in enumerate((
            (UBL_INVOICE, "EN16931_CORE_UBL_INVOICE"), (UBL_CREDIT_NOTE, "EN16931_CORE_UBL_CREDITNOTE"),
            (PEPPOL_INVOICE, "PEPPOL_BIS_UBL_INVOICE"))):
        result = _run(path, tmp_path / str(index))
        assert result.trace.structural_compatibility is None and result.trace.selected_profile_id == profile_id
        assert result.trace.profile_source == validator.PROFILE_SOURCE_DETECTION
        assert CII_VERSION_SENTENCE not in str(result.report)
        assert CII_COMPATIBILITY_SENTENCE not in str(result.report)


def test_guard_refuses_a_cii_profile_chosen_without_a_compatible_observation(monkeypatch, tmp_path):
    """Garde technique : un profil de la liste ne peut atteindre le schéma sans cible confirmée ni observation
    COMPATIBLE du même profil (défense en profondeur, jamais un choix par défaut)."""
    real = validator.StructuralCompatibility

    def forged(*, profile_id, outcome, schema_executed=None, reason=None):
        # L'observation COMPATIBLE est enregistrée pour un autre profil que celui choisi.
        return real(profile_id="AUTRE_PROFIL" if outcome == "COMPATIBLE" else profile_id, outcome=outcome,
                    schema_executed=schema_executed, reason=reason)

    monkeypatch.setattr(validator, "StructuralCompatibility", forged)
    with pytest.raises(ValueError, match="EXPLICIT_TARGET_PROFILE_SELECTED_WITHOUT_CONFIRMATION"):
        _run(SYN / REFERENCE, tmp_path)


def test_cii_target_on_a_non_cii_document_carries_no_cii_version_sentence(tmp_path):
    """La phrase de la clause C12 parle de la version CII d'un document CII : sous la cible CII D16B, un document
    d'une autre syntaxe (refusé par R6) ne la porte pas, ni dans la mention de portée ni dans le message."""
    for index, path in enumerate((UBL_INVOICE, UBL_CREDIT_NOTE, PEPPOL_INVOICE)):
        result = _run(path, tmp_path / str(index), service_context=TARGET)
        assert result.report["profile_id"] == PROFILE_ID and result.report["xsd_status"] == "NOT_RUN"
        assert result.trace.structural_compatibility is None
        assert "portee_validation" in result.report
        assert CII_VERSION_SENTENCE not in str(result.report)


NON_CII_DOCUMENTS = sorted(
    [path for path in (PROJECT_ROOT / "tests" / "fixtures").glob("*") if path.is_file()
     and path.suffix in (".xml", ".txt") and path.name != "valid_cii.xml"]
    + [path for folder in ("valid", "invalid", "external")
       for path in (PROJECT_ROOT / "data" / "a10_tests" / folder).glob("*") if path.is_file()]
    + sorted((PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol").glob("*.xml"))[:12]
    + sorted((PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931").glob("*.xml"))[:12]
    + sorted((PROJECT_ROOT / "tests" / "fixtures" / "creditnote").glob("*.xml"))[:12]
    + [FIX / "synthetique" / "cii_racine_autre_espace_de_noms.xml", FIX / "synthetique" / "cii_entree_xml_illisible.xml"])


@pytest.mark.parametrize("path", NON_CII_DOCUMENTS, ids=[p.name for p in NON_CII_DOCUMENTS])
def test_the_cii_version_sentence_never_appears_for_a_non_cii_document(tmp_path, path):
    """Décision du 20/11/2026 (report sur c1f532f6) : la phrase de la clause C12 est conservée dans les messages
    « profil non reconnu » des documents CII sans cible ; elle n'apparaît jamais pour un document qui n'est pas
    un document CII, dans aucun parcours (sans cible, service historique, chacune des cibles)."""
    contexts = [None, LEGACY_AIFE_BASE_INVOICE_SERVICE, TARGET] + [
        ValidationTargetContext(profile_id=pid)
        for pid in ("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE")]
    for index, context in enumerate(contexts):
        result = _run(path, tmp_path / str(index), service_context=context)
        assert result.trace.detection is None or result.trace.detection.syntax is not SyntaxType.CII
        assert result.trace.structural_compatibility is None
        text = str(result.report)
        assert CII_VERSION_SENTENCE not in text and CII_COMPATIBILITY_SENTENCE not in text, (path.name, context)
