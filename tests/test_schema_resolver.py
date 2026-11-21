# tests/test_schema_resolver.py
# Tests R6 — Schema Resolver (pipeline/schema_resolver.py).
#
# Les entrées explicitement résolues (resolved_profile_id fourni) servent à
# tester le resolver isolé ; elles ne prouvent pas que R5 détecte ce profil
# dans un document réel. Les inventaires synthétiques sont confinés à tmp_path.

import ast
import json
import logging
import os
import shutil
import socket
from pathlib import Path

import pytest

import pipeline.schema_resolver as schema_resolver
from pipeline.schema_resolver import resolve_schema
from profiles.detector import detect_document
from profiles.models import (
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerCombinationPolicy,
    ProfileDefinition,
    ProfileStatus,
    ResolutionReason,
    SchemaResolution,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    _to_serializable,
)
from profiles.registry import (
    ResourceDescriptor,
    ResourceInventory,
    UNKNOWN_OUTCOME_CODES,
    compute_sha256,
    list_profiles,
    load_resource_inventory,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).parent / "fixtures"
REAL_INVOICE_XSD = PROJECT_ROOT / "schemas" / "F1BASE_UBL-invoice-2.1.xsd"
REAL_CREDITNOTE_XSD = PROJECT_ROOT / "schemas" / "F1BASE_UBL-CreditNote-2.1.xsd"
FIVE_FIELDS = ("schema_ref", "xsd_path", "syntax_version", "supported", "reason")


# ============================================================
# Fabriques
# ============================================================

def _registry():
    return {profile.profile_id: profile for profile in list_profiles()}


def _detection(**overrides):
    values = {
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "customization_id": None,
        "profile_id_value": None,
        "resolved_profile_id": "AIFE_BASE_UBL_INVOICE",
        "matched_markers": (),
        "reason": None,
    }
    values.update(overrides)
    return DetectionResult(**values)


def _detection_for(profile, **overrides):
    values = {
        "container_format": profile.container_format,
        "syntax": profile.syntax,
        "syntax_version": profile.syntax_version,
        "document_type": profile.document_type,
        "resolved_profile_id": profile.profile_id,
    }
    values.update(overrides)
    return _detection(**values)


def _profile(**overrides):
    values = {
        "profile_id": "SYNTH_PROFILE",
        "label": "Profil synthétique R6",
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UBL_2_1,
        "document_type": DocumentType.INVOICE,
        "schema_ref": "SYNTH_SCHEMA",
        "declared_rulesets": (),
        "profile_status": ProfileStatus.PARTIALLY_SUPPORTED,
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
    return ProfileDefinition(**values)


def _descriptor(relative_path, sha256, *, enabled=True, resource_id="SYNTH_SCHEMA"):
    return ResourceDescriptor(
        resource_id=resource_id,
        logical_ref=resource_id,
        relative_path=relative_path,
        sha256=sha256,
        version=None,
        source_ref=None,
        enabled=enabled,
    )


def _synth_root(tmp_path, *, content=b"<xs:schema/>", enabled=True, sha256=None,
                relative_path="schemas/synthetic.xsd", present=True):
    """Racine projet synthétique confinée dans tmp_path avec un inventaire d'une ressource."""
    root = tmp_path / "project"
    file_path = root / relative_path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(content)
    digest = compute_sha256(file_path) if sha256 is None else sha256
    if not present:
        file_path.unlink()
    inventory = ResourceInventory(
        resources={"SYNTH_SCHEMA": _descriptor(relative_path, digest, enabled=enabled)}
    )
    return root, inventory


def _assert_refused(result, reason, *, schema_ref=None):
    assert isinstance(result, SchemaResolution)
    assert result.supported is False
    assert result.xsd_path is None
    assert result.reason is reason
    assert result.schema_ref == schema_ref


# ============================================================
# Tests nommés du guide (R6-G / R6-V4-CLOSURE G)
# ============================================================

def test_schema_resolver_aife_invoice():
    result = resolve_schema(_detection(), _registry(), load_resource_inventory())
    assert result == SchemaResolution(
        schema_ref="AIFE_BASE_INVOICE_SCHEMA",
        xsd_path="schemas/F1BASE_UBL-invoice-2.1.xsd",
        syntax_version=SyntaxVersion.UBL_2_1,
        supported=True,
        reason=ResolutionReason.OK,
    )
    assert not os.path.isabs(result.xsd_path)
    assert (PROJECT_ROOT / result.xsd_path).is_file()


def test_creditnote_inactive():
    # Le XSD CreditNote est présent sur disque mais déclaré inactif : présence ≠ activation.
    assert REAL_CREDITNOTE_XSD.is_file()
    inventory = load_resource_inventory()
    assert inventory.resources["AIFE_BASE_CREDITNOTE_SCHEMA"].enabled is False
    profile = _registry()["AIFE_BASE_UBL_CREDITNOTE"]
    result = resolve_schema(_detection_for(profile), _registry(), inventory)
    _assert_refused(result, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA")
    # Même une candidature PARTIALLY_SUPPORTED n'active pas un descripteur désactivé.
    activated = _profile(profile_id="SYNTH_CN", document_type=DocumentType.CREDIT_NOTE,
                         schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA")
    result = resolve_schema(_detection_for(activated), {"SYNTH_CN": activated}, inventory)
    _assert_refused(result, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA")


def test_unknown_no_schema():
    inventory = load_resource_inventory()
    none = resolve_schema(_detection(resolved_profile_id=None, reason=DetectionReason.UNKNOWN_PROFILE),
                          _registry(), inventory)
    _assert_refused(none, ResolutionReason.UNKNOWN_PROFILE)
    assert none.syntax_version is SyntaxVersion.UBL_2_1
    # Les trois outcomes techniques ne sont jamais des profile_id : aucun schéma.
    assert len(UNKNOWN_OUTCOME_CODES) == 3
    for outcome in UNKNOWN_OUTCOME_CODES:
        result = resolve_schema(_detection(resolved_profile_id=outcome), _registry(), inventory)
        _assert_refused(result, ResolutionReason.UNKNOWN_PROFILE)
    # Identifiant absent du registry.
    result = resolve_schema(_detection(resolved_profile_id="NOT_A_PROFILE"), _registry(), inventory)
    _assert_refused(result, ResolutionReason.UNKNOWN_PROFILE)


def test_cross_type_rejected():
    registry, inventory = _registry(), load_resource_inventory()
    # Avoir → profil Invoice : refusé, aucun XSD croisé.
    cn = resolve_schema(_detection(document_type=DocumentType.CREDIT_NOTE), registry, inventory)
    _assert_refused(cn, ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # Facture → profil CreditNote : refusé.
    inv = resolve_schema(_detection(resolved_profile_id="AIFE_BASE_UBL_CREDITNOTE"), registry, inventory)
    _assert_refused(inv, ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA")
    # Type inconnu : refusé.
    unknown_type = resolve_schema(_detection(document_type=DocumentType.UNKNOWN), registry, inventory)
    _assert_refused(unknown_type, ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # CII → profil UBL et UBL → profil CII : jamais de XSD croisé.
    cii = resolve_schema(_detection(syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D22B),
                         registry, inventory)
    _assert_refused(cii, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # R17 — attendu actualisé (avant : profil "CII_D22B_INVOICE", schema_ref "CII_D22B_INVOICE_SCHEMA") : même
    # refus pour le profil CII_D16B_INVOICE, qui le remplace.
    ubl_for_cii = resolve_schema(_detection(resolved_profile_id="CII_D16B_INVOICE"), registry, inventory)
    _assert_refused(ubl_for_cii, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="CII_D16B_INVOICE_SCHEMA")
    # Conteneur PDF pour un profil XML : refusé.
    pdf = resolve_schema(_detection(container_format=ContainerFormat.PDF_GENERIC), registry, inventory)
    _assert_refused(pdf, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")


def test_schema_resolver_maps_resource_hash_mismatch(tmp_path, caplog):
    # Copie temporaire corrompue du XSD réel ; l'original n'est jamais touché.
    original_hash = compute_sha256(REAL_INVOICE_XSD)
    root = tmp_path / "project"
    copy = root / "schemas" / "F1BASE_UBL-invoice-2.1.xsd"
    copy.parent.mkdir(parents=True)
    shutil.copyfile(REAL_INVOICE_XSD, copy)
    copy.write_bytes(copy.read_bytes() + b"<!-- corrompu -->")
    inventory = ResourceInventory(resources={
        "SYNTH_SCHEMA": _descriptor("schemas/F1BASE_UBL-invoice-2.1.xsd", original_hash),
    })
    profile = _profile()
    caplog.set_level(logging.DEBUG, logger="pipeline.schema_resolver")
    result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"),
                            {"SYNTH_PROFILE": profile}, inventory, project_root=root)
    _assert_refused(result, ResolutionReason.SCHEMA_HASH_MISMATCH, schema_ref="SYNTH_SCHEMA")
    # Cause technique exacte conservée dans le diagnostic interne, sans chemin absolu.
    records = [r for r in caplog.records if r.name == "pipeline.schema_resolver"]
    assert records, "diagnostic interne attendu"
    record = records[-1]
    assert record.exc_info is not None
    assert str(record.exc_info[1]) == "RESOURCE_HASH_MISMATCH"
    assert "RESOURCE_HASH_MISMATCH" in record.getMessage()
    assert str(root) not in record.getMessage()
    assert compute_sha256(REAL_INVOICE_XSD) == original_hash
    # Hash attendu absent ou mal formé : la vérification ne peut pas réussir.
    for bad in ("", "abc", "z" * 64):
        bad_inventory = ResourceInventory(resources={
            "SYNTH_SCHEMA": _descriptor("schemas/F1BASE_UBL-invoice-2.1.xsd", bad),
        })
        bad_result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"),
                                    {"SYNTH_PROFILE": profile}, bad_inventory, project_root=root)
        _assert_refused(bad_result, ResolutionReason.SCHEMA_HASH_MISMATCH, schema_ref="SYNTH_SCHEMA")


def test_no_network(monkeypatch):
    source = Path(schema_resolver.__file__).read_text(encoding="utf-8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    forbidden = {
        "xmlschema", "socket", "urllib", "urllib.request", "requests", "http", "http.client",
        "parsers", "parsers.ubl_parser", "pipeline.xsd_validator", "pipeline.rules_validator",
        "pipeline.validator", "pipeline.report_generator", "rules.business_rules", "fitz", "lxml",
    }
    assert not (imported & forbidden), imported & forbidden
    assert not any(name.startswith(("parsers", "urllib", "http", "rules")) for name in imported)

    def no_socket(*args, **kwargs):
        raise AssertionError("accès réseau interdit dans le schema resolver")
    monkeypatch.setattr(socket, "socket", no_socket)
    monkeypatch.setattr(socket, "create_connection", no_socket)
    result = resolve_schema(_detection(), _registry(), load_resource_inventory())
    assert result.supported is True


# ============================================================
# Matrice des 14 profils et outcomes
# ============================================================

def test_fourteen_profiles_matrix():
    registry, inventory = _registry(), load_resource_inventory()
    expected = {
        "AIFE_BASE_UBL_INVOICE": ResolutionReason.OK,
        "AIFE_BASE_UBL_CREDITNOTE": ResolutionReason.UNSUPPORTED_PROFILE,   # PLANNED, XSD inactif
        "AIFE_FULL_UBL_INVOICE": ResolutionReason.UNSUPPORTED_PROFILE,      # PLANNED
        "AIFE_FULL_UBL_CREDITNOTE": ResolutionReason.UNSUPPORTED_PROFILE,
        "EN16931_CORE_UBL_INVOICE": ResolutionReason.OK,                     # R15 : PARTIALLY_SUPPORTED, XSD OASIS activé
        "EN16931_CORE_UBL_CREDITNOTE": ResolutionReason.OK,                  # R13 : PARTIALLY_SUPPORTED, XSD OASIS activé
        # R15-b — attendu actualisé (avant : UNSUPPORTED_PROFILE, profil PLANNED) : PARTIALLY_SUPPORTED, même
        # XSD OASIS que la facture EN 16931, par sa propre ligne d'inventaire.
        "PEPPOL_BIS_UBL_INVOICE": ResolutionReason.OK,
        # R19 — attendu actualisé (avant : UNSUPPORTED_PROFILE, profil PLANNED) : PARTIALLY_SUPPORTED, même
        # XSD OASIS que l'avoir EN 16931, par sa propre ligne d'inventaire.
        "PEPPOL_BIS_UBL_CREDITNOTE": ResolutionReason.OK,
        "OASIS_UBL_INVOICE": ResolutionReason.UNSUPPORTED_PROFILE,
        "OASIS_UBL_CREDITNOTE": ResolutionReason.UNSUPPORTED_PROFILE,
        # R17 — attendu actualisé (avant : "CII_D22B_INVOICE": UNSUPPORTED_PROFILE, profil PLANNED) :
        # CII_D16B_INVOICE est PARTIALLY_SUPPORTED, schéma D16B inventorié et activé. Cette matrice interroge
        # R6 seul, avec une détection fabriquée qui porte déjà le profil et sa version ; dans le moteur, la
        # détection réelle ne résout jamais ce profil et une cible explicite est exigée
        # (tests/test_cii_invoice_d16b.py).
        "CII_D16B_INVOICE": ResolutionReason.OK,
        "FACTURX_CII": ResolutionReason.SYNTAX_VERSION_UNKNOWN,           # version déclarée UNKNOWN
        "UBL_GENERIC_INVOICE": ResolutionReason.UNSUPPORTED_PROFILE,
        "UBL_GENERIC_CREDITNOTE": ResolutionReason.UNSUPPORTED_PROFILE,
    }
    selected_paths = {
        "AIFE_BASE_UBL_INVOICE": "schemas/F1BASE_UBL-invoice-2.1.xsd",
        "EN16931_CORE_UBL_INVOICE": "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd",
        "EN16931_CORE_UBL_CREDITNOTE": "schemas/oasis_ubl_2_1/maindoc/UBL-CreditNote-2.1.xsd",
        "PEPPOL_BIS_UBL_INVOICE": "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd",
        "PEPPOL_BIS_UBL_CREDITNOTE": "schemas/oasis_ubl_2_1/maindoc/UBL-CreditNote-2.1.xsd",
        "CII_D16B_INVOICE": (
            "schemas/cii_d16b_scrdm_uncoupled/uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd"),
    }
    assert set(expected) == set(registry) and len(registry) == 14
    for profile_id, reason in expected.items():
        profile = registry[profile_id]
        result = resolve_schema(_detection_for(profile), registry, inventory)
        assert result.reason is reason, profile_id
        assert result.supported is (reason is ResolutionReason.OK), profile_id
        assert result.syntax_version is profile.syntax_version, profile_id
        if reason is ResolutionReason.OK:
            assert result.xsd_path == selected_paths[profile_id]
        else:
            assert result.xsd_path is None, profile_id
    # Avant R13 : un seul profil sélectionnable (AIFE BASE Invoice) ; après R13 :
    # deux ; R15 : trois (EN16931 Invoice) ; R15-b : quatre (Peppol BIS Invoice).
    # R17 — attendu actualisé (avant : 4) : cinq (CII D16B Invoice).
    # R19 — attendu actualisé (avant : 5) : six (Peppol BIS CreditNote).
    assert sum(1 for reason in expected.values() if reason is ResolutionReason.OK) == 6


def test_real_r5_detection_composition_selects_no_business_schema():
    registry, inventory = _registry(), load_resource_inventory()
    # R15 : facture sans profil déclaré (valid_ubl.xml porte le marqueur exact
    # EN16931 Invoice et est désormais reconnue : voir plus bas).
    for name in ("invoice_ubl_sans_profil.xml", "creditnote_ubl_sans_profil.xml", "valid_cii.xml",
                 "unknown_format.xml"):
        detection = detect_document(FIXTURES_DIR / name)
        assert detection.resolved_profile_id is None
        result = resolve_schema(detection, registry, inventory)
        _assert_refused(result, ResolutionReason.UNKNOWN_PROFILE)
        assert result.syntax_version is SyntaxVersion.UNKNOWN
    # R15 : la fixture portant le marqueur exact EN16931 Invoice est reconnue
    # (avant R15 : non reconnue). Sans contexte de cible, la version observée
    # UNKNOWN n'est jamais convertie : aucun schéma sélectionné.
    recognized_invoice = detect_document(FIXTURES_DIR / "valid_ubl.xml")
    assert recognized_invoice.resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    assert recognized_invoice.syntax_version is SyntaxVersion.UNKNOWN
    invoice_without_context = resolve_schema(recognized_invoice, registry, inventory)
    assert invoice_without_context.supported is False and invoice_without_context.xsd_path is None
    assert invoice_without_context.reason is ResolutionReason.SYNTAX_VERSION_UNKNOWN
    assert invoice_without_context.syntax_version is SyntaxVersion.UNKNOWN
    # R13 : la fixture portant le marqueur exact EN16931 CreditNote est reconnue
    # (avant R13 : non reconnue). Sans contexte de cible, la version observée
    # UNKNOWN n'est toujours jamais convertie : aucun schéma sélectionné.
    recognized = detect_document(FIXTURES_DIR / "creditnote_ubl.xml")
    assert recognized.resolved_profile_id == "EN16931_CORE_UBL_CREDITNOTE"
    assert recognized.syntax_version is SyntaxVersion.UNKNOWN
    without_context = resolve_schema(recognized, registry, inventory)
    assert without_context.supported is False and without_context.xsd_path is None
    assert without_context.reason is ResolutionReason.SYNTAX_VERSION_UNKNOWN
    assert without_context.syntax_version is SyntaxVersion.UNKNOWN


# ============================================================
# Version : UNKNOWN jamais forcée, incompatibilité démontrée refusée
# ============================================================

def test_version_unknown_is_not_forced_and_mismatch_is_rejected():
    registry, inventory = _registry(), load_resource_inventory()
    # Version observée UNKNOWN (résultat réel de R5) : aucune substitution par UBL_2_1.
    unknown = resolve_schema(_detection(syntax_version=SyntaxVersion.UNKNOWN), registry, inventory)
    _assert_refused(unknown, ResolutionReason.SYNTAX_VERSION_UNKNOWN, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    assert unknown.syntax_version is SyntaxVersion.UNKNOWN
    # Version déclarée UNKNOWN par le profil (FACTURX_CII) : même refus.
    facturx = registry["FACTURX_CII"]
    declared_unknown = resolve_schema(_detection_for(facturx), registry, inventory)
    _assert_refused(declared_unknown, ResolutionReason.SYNTAX_VERSION_UNKNOWN, schema_ref="FACTURX_CII_SCHEMA")
    # Deux versions connues et différentes : profil non supporté pour ce document.
    cii_profile = _profile(profile_id="SYNTH_CII", syntax=SyntaxType.CII,
                           syntax_version=SyntaxVersion.CII_D22B)
    mismatch = resolve_schema(
        _detection(resolved_profile_id="SYNTH_CII", syntax=SyntaxType.CII,
                   syntax_version=SyntaxVersion.CII_D16B),
        {"SYNTH_CII": cii_profile}, inventory,
    )
    _assert_refused(mismatch, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="SYNTH_SCHEMA")
    assert mismatch.syntax_version is SyntaxVersion.CII_D16B


# ============================================================
# Éligibilité du profil et ressource déclarée/activée
# ============================================================

def test_planned_or_unsupported_profile_never_selects_even_with_active_resource():
    inventory = load_resource_inventory()
    for status in (ProfileStatus.PLANNED, ProfileStatus.UNSUPPORTED):
        profile = _profile(profile_status=status, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
        result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"),
                                {"SYNTH_PROFILE": profile}, inventory)
        _assert_refused(result, ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # PARTIALLY_SUPPORTED suffit pour le schéma actif : aucun statut SUPPORTED exigé.
    partial = _profile(schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"), {"SYNTH_PROFILE": partial}, inventory)
    assert result.supported is True and result.reason is ResolutionReason.OK
    assert {p.profile_status for p in list_profiles()} == {ProfileStatus.PLANNED, ProfileStatus.PARTIALLY_SUPPORTED}


def test_schema_not_declared():
    inventory = load_resource_inventory()
    absent = _profile(schema_ref="NOT_IN_INVENTORY")
    result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"), {"SYNTH_PROFILE": absent}, inventory)
    _assert_refused(result, ResolutionReason.SCHEMA_NOT_DECLARED, schema_ref="NOT_IN_INVENTORY")
    none_ref = _profile(schema_ref=None)
    result = resolve_schema(_detection(resolved_profile_id="SYNTH_PROFILE"), {"SYNTH_PROFILE": none_ref}, inventory)
    _assert_refused(result, ResolutionReason.SCHEMA_NOT_DECLARED)
    empty_inventory = ResourceInventory(resources={})
    result = resolve_schema(_detection(), _registry(), empty_inventory)
    _assert_refused(result, ResolutionReason.SCHEMA_NOT_DECLARED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")


def test_schema_file_missing_and_unsafe_paths(tmp_path):
    profile = _profile()
    detection = _detection(resolved_profile_id="SYNTH_PROFILE")
    root, missing = _synth_root(tmp_path, present=False)
    _assert_refused(resolve_schema(detection, {"SYNTH_PROFILE": profile}, missing, project_root=root),
                    ResolutionReason.SCHEMA_FILE_MISSING, schema_ref="SYNTH_SCHEMA")
    # Traversal hors racine et formes absolues portables : refus sans chemin.
    outside = tmp_path / "outside.xsd"
    outside.write_bytes(b"<xs:schema/>")
    digest = compute_sha256(outside)
    for unsafe in ("../outside.xsd", "/etc/outside.xsd", "C:/outside.xsd", "\\\\host\\share\\outside.xsd"):
        inventory = ResourceInventory(resources={"SYNTH_SCHEMA": _descriptor(unsafe, digest)})
        result = resolve_schema(detection, {"SYNTH_PROFILE": profile}, inventory, project_root=root)
        _assert_refused(result, ResolutionReason.SCHEMA_FILE_MISSING, schema_ref="SYNTH_SCHEMA")
        assert str(tmp_path) not in json.dumps(_to_serializable(result))
    # Descripteur désactivé dans une racine synthétique : présence ≠ activation.
    root, disabled = _synth_root(tmp_path, enabled=False)
    _assert_refused(resolve_schema(detection, {"SYNTH_PROFILE": profile}, disabled, project_root=root),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="SYNTH_SCHEMA")
    # Ressource synthétique valide : sélection avec chemin relatif POSIX.
    root, valid = _synth_root(tmp_path, relative_path="schemas\\synthetic.xsd")
    ok = resolve_schema(detection, {"SYNTH_PROFILE": profile}, valid, project_root=root)
    assert ok == SchemaResolution("SYNTH_SCHEMA", "schemas/synthetic.xsd", SyntaxVersion.UBL_2_1,
                                  True, ResolutionReason.OK)


def test_resolution_independent_of_cwd(tmp_path, monkeypatch):
    before = resolve_schema(_detection(), _registry(), load_resource_inventory())
    monkeypatch.chdir(tmp_path)
    assert not (Path.cwd() / "schemas").exists()
    after = resolve_schema(_detection(), _registry(), load_resource_inventory())
    assert after == before
    assert after.supported is True
    assert after.xsd_path == "schemas/F1BASE_UBL-invoice-2.1.xsd"
    assert schema_resolver._PROJECT_ROOT == PROJECT_ROOT


# ============================================================
# Contrat : cinq champs, nullabilité, sérialisation, aucune exécution
# ============================================================

def test_five_fields_nullability_and_serialization():
    ok = resolve_schema(_detection(), _registry(), load_resource_inventory())
    refused = resolve_schema(_detection(resolved_profile_id=None), _registry(), load_resource_inventory())
    for result in (ok, refused):
        payload = _to_serializable(result)
        assert tuple(payload.keys()) == FIVE_FIELDS
        assert json.loads(json.dumps(payload)) == payload
        assert "schema_used" not in payload and "xsd_used" not in payload
        serialized = json.dumps(payload)
        assert ":\\" not in serialized and str(PROJECT_ROOT) not in serialized
        assert (result.supported is True) == (result.reason is ResolutionReason.OK)
        assert (result.xsd_path is not None) == result.supported
    assert _to_serializable(refused)["xsd_path"] is None
    assert _to_serializable(refused)["schema_ref"] is None
    assert _to_serializable(ok)["reason"] == "OK"
    assert _to_serializable(refused)["reason"] == "UNKNOWN_PROFILE"


def test_no_xsd_parser_or_rule_execution(monkeypatch):
    import xmlschema
    import parsers.ubl_parser as ubl_parser
    import pipeline.xsd_validator as xsd_validator
    import pipeline.rules_validator as rules_validator

    def forbidden(*args, **kwargs):
        raise AssertionError("exécution interdite pendant la résolution de schéma")
    monkeypatch.setattr(xmlschema, "XMLSchema", forbidden)
    monkeypatch.setattr(xsd_validator, "validate_xsd", forbidden)
    monkeypatch.setattr(ubl_parser, "parse_ubl", forbidden)
    monkeypatch.setattr(rules_validator, "validate_rules", forbidden)
    result = resolve_schema(_detection(), _registry(), load_resource_inventory())
    assert result.supported is True


def test_original_xsd_files_unchanged():
    assert compute_sha256(REAL_INVOICE_XSD) == "cdbb37dda9c486c37b13d964477a014be0ecd6a0e65d35000cf7a12ce9770b5e"
    assert compute_sha256(REAL_CREDITNOTE_XSD) == "7882d3c4545fe02153b2358d9ab1b3efd0409e3e17da1ac9d1f9878f036bdb4c"


def test_invalid_inputs_raise_instead_of_guessing():
    inventory = load_resource_inventory()
    with pytest.raises(ValueError) as detection_error:
        resolve_schema("not a detection", _registry(), inventory)  # type: ignore[arg-type]
    assert str(detection_error.value) == "DETECTION_RESULT_REQUIRED"
    with pytest.raises(ValueError) as registry_error:
        resolve_schema(_detection(), list(list_profiles()), inventory)  # type: ignore[arg-type]
    assert str(registry_error.value) == "PROFILE_REGISTRY_MAPPING_REQUIRED"
    with pytest.raises(ValueError) as inventory_error:
        resolve_schema(_detection(), _registry(), {})  # type: ignore[arg-type]
    assert str(inventory_error.value) == "RESOURCE_INVENTORY_REQUIRED"
    # Entrée de registry incohérente (clé ≠ profile_id) : erreur technique, pas un refus déguisé.
    other = _registry()["AIFE_BASE_UBL_CREDITNOTE"]
    with pytest.raises(ValueError) as entry_error:
        resolve_schema(_detection(), {"AIFE_BASE_UBL_INVOICE": other}, inventory)
    assert str(entry_error.value) == "PROFILE_REGISTRY_ENTRY_INVALID"
    # Un code de validation inconnu se propage sans être absorbé.
    class _Broken:
        enabled = True
        relative_path = "schemas/x.xsd"

        def validate(self, root):
            raise ValueError("UNEXPECTED_CODE")
    broken_inventory = ResourceInventory(resources={"AIFE_BASE_INVOICE_SCHEMA": _Broken()})  # type: ignore[dict-item]
    with pytest.raises(ValueError) as unexpected:
        resolve_schema(_detection(), _registry(), broken_inventory)
    assert str(unexpected.value) == "UNEXPECTED_CODE"


# ============================================================
# Cible de validation explicite (correctif contractuel R9) — extension
# backward-compatible : sans contexte, tout ce qui précède est inchangé.
# ============================================================

import inspect  # noqa: E402

import pipeline.validator as validator  # noqa: E402
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE  # noqa: E402
from profiles.detector import inspect_document, resolve_profile  # noqa: E402
from profiles.resolution_context import ValidationTargetContext  # noqa: E402

AIFE_TARGET = ValidationTargetContext(profile_id="AIFE_BASE_UBL_INVOICE")


def _real_detection(**overrides):
    """DetectionResult telle que R5 la produit pour tout document réel :
    profil None, version UNKNOWN ; faits structurants réels."""
    values = {"resolved_profile_id": None, "syntax_version": SyntaxVersion.UNKNOWN,
              "reason": DetectionReason.UNKNOWN_PROFILE}
    values.update(overrides)
    return _detection(**values)


def test_signature_extension_is_keyword_only_and_optional():
    parameters = inspect.signature(resolve_schema).parameters
    assert list(parameters) == ["detection", "registry", "inventory", "project_root", "resolution_context"]
    assert parameters["resolution_context"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["resolution_context"].default is None
    assert parameters["project_root"].kind is inspect.Parameter.KEYWORD_ONLY


def test_target_selects_aife_schema_from_real_detection_without_modifying_it():
    registry, inventory = _registry(), load_resource_inventory()
    # R15 : ce document porte le marqueur exact du profil EN 16931. La détection
    # complète l'attribue à ce profil, que la cible AIFE n'écrase jamais ; la
    # détection réelle demandée par le service historique AIFE BASE (profil None,
    # version UNKNOWN) reste celle d'avant R15.
    full = detect_document(FIXTURES_DIR / "valid_ubl.xml")
    assert full.resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    _assert_refused(resolve_schema(full, registry, inventory, resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    detection = resolve_profile(
        inspect_document(FIXTURES_DIR / "valid_ubl.xml"),
        profiles=validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None),
    )
    assert detection.resolved_profile_id is None and detection.syntax_version is SyntaxVersion.UNKNOWN
    snapshot = _detection(**{f: getattr(detection, f) for f in detection.__dataclass_fields__})
    result = resolve_schema(detection, registry, inventory, resolution_context=AIFE_TARGET)
    assert result == SchemaResolution(
        schema_ref="AIFE_BASE_INVOICE_SCHEMA",
        xsd_path="schemas/F1BASE_UBL-invoice-2.1.xsd",
        syntax_version=SyntaxVersion.UBL_2_1,  # version du schéma/cible (registry), pas une version détectée
        supported=True,
        reason=ResolutionReason.OK,
    )
    assert detection == snapshot
    # Sans contexte, la même détection réelle reste unknown (R6 inchangé).
    _assert_refused(resolve_schema(detection, registry, inventory), ResolutionReason.UNKNOWN_PROFILE)
    # Synthétique équivalent : seuls version UNKNOWN et profil None sont complétés.
    assert resolve_schema(_real_detection(), registry, inventory, resolution_context=AIFE_TARGET).supported is True


def test_target_refusals_on_known_conflicts_and_eligibility():
    registry, inventory = _registry(), load_resource_inventory()
    # Version observée connue et différente : refus.
    _assert_refused(resolve_schema(_real_detection(syntax_version=SyntaxVersion.CII_D22B), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # Syntaxe / type / conteneur incompatibles ou inconnus : refus, jamais complétés par la cible.
    _assert_refused(resolve_schema(_real_detection(syntax=SyntaxType.CII), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    _assert_refused(resolve_schema(_real_detection(syntax=SyntaxType.UNKNOWN), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    _assert_refused(resolve_schema(_real_detection(document_type=DocumentType.CREDIT_NOTE), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    _assert_refused(resolve_schema(_real_detection(document_type=DocumentType.UNKNOWN), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    _assert_refused(resolve_schema(_real_detection(container_format=ContainerFormat.UNKNOWN), registry, inventory,
                                   resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # Autre profil positivement résolu : la cible ne l'écrase jamais.
    _assert_refused(resolve_schema(_real_detection(resolved_profile_id="PEPPOL_BIS_UBL_INVOICE", reason=None),
                                   registry, inventory, resolution_context=AIFE_TARGET),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    # PLANNED / UNSUPPORTED restent refusés ; ressource désactivée idem.
    # R15-b — profil actualisé : ce refus « PLANNED » portait sur PEPPOL_BIS_UBL_INVOICE ; il est conservé à
    # l'identique sur un profil de facture qui reste PLANNED (AIFE_FULL_UBL_INVOICE).
    assert registry["AIFE_FULL_UBL_INVOICE"].profile_status is ProfileStatus.PLANNED
    _assert_refused(resolve_schema(_real_detection(), registry, inventory,
                                   resolution_context=ValidationTargetContext("AIFE_FULL_UBL_INVOICE")),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_FULL_INVOICE_SCHEMA")
    # Peppol BIS Invoice (avant : UNSUPPORTED_PROFILE, PLANNED) : profil activé à marqueurs requis ; une cible
    # que la détection n'a pas reconnue n'est jamais complétée (UNKNOWN_PROFILE), aucun schéma sélectionné.
    _assert_refused(resolve_schema(_real_detection(), registry, inventory,
                                   resolution_context=ValidationTargetContext("PEPPOL_BIS_UBL_INVOICE")),
                    ResolutionReason.UNKNOWN_PROFILE, schema_ref="PEPPOL_BIS_INVOICE_SCHEMA")
    unsupported = _profile(profile_status=ProfileStatus.UNSUPPORTED, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    _assert_refused(resolve_schema(_real_detection(), {"SYNTH_PROFILE": unsupported}, inventory,
                                   resolution_context=ValidationTargetContext("SYNTH_PROFILE")),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_INVOICE_SCHEMA")
    cn_profile = registry["AIFE_BASE_UBL_CREDITNOTE"]
    _assert_refused(resolve_schema(_real_detection(document_type=DocumentType.CREDIT_NOTE), registry, inventory,
                                   resolution_context=ValidationTargetContext(cn_profile.profile_id)),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA")
    # Version déclarée UNKNOWN par la cible : rien à compléter, refus inchangé.
    _assert_refused(resolve_schema(_real_detection(container_format=ContainerFormat.FACTURX_PDF_A3,
                                                   syntax=SyntaxType.CII), registry, inventory,
                                   resolution_context=ValidationTargetContext("FACTURX_CII")),
                    ResolutionReason.SYNTAX_VERSION_UNKNOWN, schema_ref="FACTURX_CII_SCHEMA")


def test_target_keeps_resource_and_hash_gates(tmp_path):
    profile = _profile()
    target = ValidationTargetContext("SYNTH_PROFILE")
    root, missing = _synth_root(tmp_path, present=False)
    _assert_refused(resolve_schema(_real_detection(), {"SYNTH_PROFILE": profile}, missing, project_root=root,
                                   resolution_context=target),
                    ResolutionReason.SCHEMA_FILE_MISSING, schema_ref="SYNTH_SCHEMA")
    root, disabled = _synth_root(tmp_path, enabled=False)
    _assert_refused(resolve_schema(_real_detection(), {"SYNTH_PROFILE": profile}, disabled, project_root=root,
                                   resolution_context=target),
                    ResolutionReason.UNSUPPORTED_PROFILE, schema_ref="SYNTH_SCHEMA")
    root, wrong_hash = _synth_root(tmp_path, sha256="0" * 64)
    _assert_refused(resolve_schema(_real_detection(), {"SYNTH_PROFILE": profile}, wrong_hash, project_root=root,
                                   resolution_context=target),
                    ResolutionReason.SCHEMA_HASH_MISMATCH, schema_ref="SYNTH_SCHEMA")
    root, valid = _synth_root(tmp_path)
    ok = resolve_schema(_real_detection(), {"SYNTH_PROFILE": profile}, valid, project_root=root,
                        resolution_context=target)
    assert ok == SchemaResolution("SYNTH_SCHEMA", "schemas/synthetic.xsd", SyntaxVersion.UBL_2_1,
                                  True, ResolutionReason.OK)


def test_target_misuse_raises_instead_of_fallback():
    registry, inventory = _registry(), load_resource_inventory()
    with pytest.raises(ValueError) as unknown:
        resolve_schema(_real_detection(), registry, inventory,
                       resolution_context=ValidationTargetContext("NOT_A_PROFILE"))
    assert str(unknown.value) == "TARGET_PROFILE_UNKNOWN"
    with pytest.raises(ValueError) as outcome:
        resolve_schema(_real_detection(), registry, inventory,
                       resolution_context=ValidationTargetContext("UNKNOWN_UBL_PROFILE"))
    assert str(outcome.value) == "TARGET_PROFILE_INVALID"
    with pytest.raises(ValueError) as wrong_type:
        resolve_schema(_real_detection(), registry, inventory, resolution_context="AIFE_BASE_UBL_INVOICE")  # type: ignore[arg-type]
    assert str(wrong_type.value) == "RESOLUTION_CONTEXT_INVALID"
