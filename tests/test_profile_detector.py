# tests/test_profile_detector.py
# Tests R5 — détection prudente conteneur/syntaxe/type/profil (profiles/detector.py)
# et compatibilité de la façade legacy (pipeline/format_detector.py).
#
# Toutes les fixtures sont synthétiques, écrites sous tmp_path ou issues de
# tests/fixtures. Les profils/inventaires synthétiques sont injectés via les
# paramètres de resolve_profile() : aucun changement persistant du registry,
# aucun profil réel activé, aucune source synthétique présentée comme normative.

import ast
import json
import os
import socket
from pathlib import Path

import fitz  # PyMuPDF — dépendance existante de la façade PDF historique
import pytest
from lxml import etree

import pipeline.input_handler as input_handler
import profiles.detector as detector
from pipeline.format_detector import (
    CII_NAMESPACE,
    FORMAT_CII,
    FORMAT_FACTURX,
    FORMAT_PDF_OCR,
    FORMAT_UBL,
    FORMAT_UNKNOWN,
    UBL_CREDITNOTE_NAMESPACE,
    UBL_INVOICE_NAMESPACE,
    FormatDetectionError,
    detect_format,
)
from pipeline.input_handler import InputError
from profiles.detector import (
    FALLBACK_PROFILE_IDS,
    DocumentObservation,
    detect_document,
    inspect_document,
    resolve_profile,
)
from profiles.models import (
    CompositeMarkerExpression,
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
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
    get_profile,
    list_profiles,
    load_resource_inventory,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"

# Valeurs purement synthétiques : elles ne proviennent d'aucune source normative
# et ne sont jamais présentées comme des marqueurs officiels.
SYNTH_CUSTOMIZATION = "urn:synthetic:test:customization:1.0"
SYNTH_PROFILE_ID_VALUE = "urn:synthetic:test:profile:1.0"


# ============================================================
# Fabriques de documents synthétiques
# ============================================================

def _write(tmp_path, name, content, encoding="utf-8"):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding=encoding)
    return path


def _ubl(root, namespace, customization=None, profile_id=None, extra="", body=""):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<{root} xmlns="{namespace}" xmlns:cbc="{CBC}" xmlns:cac="{CAC}">',
    ]
    if customization is not None:
        lines.append(f"  <cbc:CustomizationID>{customization}</cbc:CustomizationID>")
    if profile_id is not None:
        lines.append(f"  <cbc:ProfileID>{profile_id}</cbc:ProfileID>")
    lines.append("  <cbc:ID>DOC-1</cbc:ID>")
    if extra:
        lines.append(extra)
    if body:
        lines.append(body)
    lines.append(f"</{root}>")
    return "\n".join(lines) + "\n"


def ubl_invoice(**kwargs):
    return _ubl("Invoice", UBL_INVOICE_NAMESPACE, **kwargs)


def ubl_creditnote(**kwargs):
    return _ubl("CreditNote", UBL_CREDITNOTE_NAMESPACE, **kwargs)


def cii_invoice():
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<rsm:CrossIndustryInvoice xmlns:rsm="{CII_NAMESPACE}"\n'
        '  xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100">\n'
        "  <rsm:ExchangedDocumentContext>\n"
        "    <ram:GuidelineSpecifiedDocumentContextParameter>\n"
        "      <ram:ID>urn:synthetic:guideline</ram:ID>\n"
        "    </ram:GuidelineSpecifiedDocumentContextParameter>\n"
        "  </rsm:ExchangedDocumentContext>\n"
        "</rsm:CrossIndustryInvoice>\n"
    )


def _pdf_bytes(embedded_name=None):
    doc = fitz.open()
    try:
        doc.new_page()
        if embedded_name is not None:
            doc.embfile_add(embedded_name, b"<x/>", filename=embedded_name)
        return doc.tobytes()
    finally:
        doc.close()


# ============================================================
# Fabriques de profils, observations et inventaires synthétiques
# ============================================================

def _marker(marker_id, value=SYNTH_CUSTOMIZATION, marker_type=MarkerType.CUSTOMIZATION_ID,
            match_mode=MarkerMatchMode.EXACT):
    return ProfileMarkerDefinition(
        marker_id=marker_id,
        marker_type=marker_type,
        value=value,
        match_mode=match_mode,
        source_id="SRC_SYNTHETIC_TEST",
        source_version="test-0",
    )


def _profile(**overrides):
    """Profil synthétique ALL_REQUIRED sur un marqueur CustomizationID synthétique."""
    marker = _marker("M_SYNTH_CUSTOMIZATION")
    values = {
        "profile_id": "SYNTH_UBL_INVOICE",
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
        "required_marker_ids": (marker.marker_id,),
        "optional_marker_ids": (),
        "forbidden_marker_ids": (),
        "detection_markers": (marker,),
        "forbidden_markers": (),
        "normative_source_refs": ("SRC_SYNTHETIC_TEST",),
        "composite_marker_expression": None,
    }
    values.update(overrides)
    return ProfileDefinition(**values)


def _fallback(document_type=DocumentType.INVOICE, status=ProfileStatus.PARTIALLY_SUPPORTED,
              schema_ref="SYNTH_GENERIC_SCHEMA", **overrides):
    values = {
        "profile_id": FALLBACK_PROFILE_IDS[document_type],
        "label": "Fallback synthétique",
        "document_type": document_type,
        "schema_ref": schema_ref,
        "profile_status": status,
        "required_marker_ids": (),
        "detection_markers": (),
        "normative_source_refs": (),
    }
    values.update(overrides)
    return _profile(**values)


def _observation(**overrides):
    values = {
        "container_format": ContainerFormat.XML,
        "syntax": SyntaxType.UBL,
        "syntax_version": SyntaxVersion.UNKNOWN,
        "document_type": DocumentType.INVOICE,
        "customization_id": SYNTH_CUSTOMIZATION,
        "profile_id_value": None,
    }
    values.update(overrides)
    return DocumentObservation(**values)


def _synth_inventory(tmp_path, *, enabled=True, present=True, hash_ok=True,
                     resource_id="SYNTH_GENERIC_SCHEMA"):
    """Inventaire synthétique confiné dans tmp_path (racine projet de test)."""
    schema = tmp_path / "schemas" / "synthetic_generic.xsd"
    schema.parent.mkdir(parents=True, exist_ok=True)
    schema.write_text('<?xml version="1.0"?><xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"/>',
                      encoding="utf-8")
    sha256 = compute_sha256(schema) if hash_ok else "0" * 64
    if not present:
        schema.unlink()
    descriptor = ResourceDescriptor(
        resource_id=resource_id,
        logical_ref=resource_id,
        relative_path="schemas/synthetic_generic.xsd",
        sha256=sha256,
        version=None,
        source_ref=None,
        enabled=enabled,
    )
    return ResourceInventory(resources={resource_id: descriptor})


def _resolve(observation, profiles, tmp_path=None, inventory=None):
    return resolve_profile(
        observation,
        profiles=profiles,
        inventory=inventory if inventory is not None else ResourceInventory(resources={}),
        project_root=tmp_path,
    )


def _assert_unknown_ubl(result, document_type):
    assert result.container_format is ContainerFormat.XML
    assert result.syntax is SyntaxType.UBL
    assert result.syntax_version is SyntaxVersion.UNKNOWN
    assert result.document_type is document_type
    assert result.resolved_profile_id is None
    assert result.matched_markers == ()
    assert result.reason is DetectionReason.UNKNOWN_PROFILE


# ============================================================
# Tests nommés du guide (R5-G / WP01 §8.17)
# ============================================================

def test_detect_ubl_invoice():
    # R15 : le marqueur exact du profil EN16931 Invoice est déclaré au registre.
    # La fixture qui porte ce marqueur est positivement reconnue (avant R15 :
    # resolved_profile_id None, UNKNOWN_PROFILE). La version observée reste
    # UNKNOWN : aucune version n'est déduite du profil. cbc:ProfileID n'est pas
    # discriminant.
    result = detect_document(FIXTURES_DIR / "valid_ubl.xml")
    assert result.container_format is ContainerFormat.XML
    assert result.syntax is SyntaxType.UBL
    assert result.syntax_version is SyntaxVersion.UNKNOWN
    assert result.document_type is DocumentType.INVOICE
    assert result.resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    assert result.matched_markers == ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)
    assert result.reason is None
    # Les valeurs XML brutes vont dans les deux champs dédiés R3, jamais dans matched_markers.
    assert result.customization_id == "urn:cen.eu:en16931:2017"
    assert result.profile_id_value == "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
    # Une facture sans identification de profil reste inconnue (attente antérieure
    # conservée sur un document qui ne déclare aucun profil).
    unknown = detect_document(FIXTURES_DIR / "invoice_ubl_sans_profil.xml")
    _assert_unknown_ubl(unknown, DocumentType.INVOICE)
    assert unknown.customization_id is None and unknown.profile_id_value is None


def test_detect_ubl_creditnote():
    # R13 (INC-7) : le marqueur exact du profil EN16931 CreditNote est déclaré
    # au registre. La fixture qui porte ce marqueur est positivement reconnue
    # (avant R13 : resolved_profile_id None, UNKNOWN_PROFILE). La version
    # observée reste UNKNOWN : aucune version n'est déduite du profil.
    result = detect_document(FIXTURES_DIR / "creditnote_ubl.xml")
    assert result.container_format is ContainerFormat.XML
    assert result.syntax is SyntaxType.UBL
    assert result.syntax_version is SyntaxVersion.UNKNOWN
    assert result.document_type is DocumentType.CREDIT_NOTE
    assert result.resolved_profile_id == "EN16931_CORE_UBL_CREDITNOTE"
    assert result.matched_markers == ("MK_EN16931_UBL_CN_CUSTOMIZATIONID_EXACT",)
    assert result.reason is None
    assert result.customization_id == "urn:cen.eu:en16931:2017"
    assert result.profile_id_value is None
    # Un avoir sans identification de profil reste inconnu (attente antérieure
    # conservée sur un document qui ne déclare aucun profil).
    unknown = detect_document(FIXTURES_DIR / "creditnote_ubl_sans_profil.xml")
    _assert_unknown_ubl(unknown, DocumentType.CREDIT_NOTE)
    assert unknown.customization_id is None and unknown.profile_id_value is None


def test_creditnote_root_sets_document_type_but_not_aife_profile(tmp_path):
    path = _write(tmp_path, "cn.xml", ubl_creditnote())
    result = detect_document(path)
    assert result.document_type is DocumentType.CREDIT_NOTE
    assert result.syntax is SyntaxType.UBL
    assert result.resolved_profile_id is None
    assert result.resolved_profile_id != "AIFE_BASE_UBL_CREDITNOTE"
    assert result.reason is DetectionReason.UNKNOWN_PROFILE
    # Même en présence d'une valeur non qualifiée, la racine CreditNote ne prouve aucun profil.
    with_value = detect_document(_write(tmp_path, "cn2.xml", ubl_creditnote(customization="urn:x")))
    assert with_value.document_type is DocumentType.CREDIT_NOTE
    assert with_value.resolved_profile_id is None


def test_unknown_ubl_no_base_fallback(tmp_path):
    for name, content in (
        ("invoice_plain.xml", ubl_invoice()),
        ("invoice_marked.xml", ubl_invoice(customization="urn:unknown", profile_id="urn:unknown")),
        ("creditnote_plain.xml", ubl_creditnote()),
    ):
        result = detect_document(_write(tmp_path, name, content))
        assert result.syntax is SyntaxType.UBL
        assert result.resolved_profile_id is None
        assert result.resolved_profile_id not in ("AIFE_BASE_UBL_INVOICE", "AIFE_BASE_UBL_CREDITNOTE")
        assert result.resolved_profile_id not in FALLBACK_PROFILE_IDS.values()
        assert result.reason is DetectionReason.UNKNOWN_PROFILE
        assert result.resolved_profile_id not in UNKNOWN_OUTCOME_CODES


def test_profile_not_inferred_from_root(tmp_path):
    # Racine Invoice / CreditNote / CrossIndustryInvoice → syntaxe et type seulement.
    cases = (
        ("inv.xml", ubl_invoice(), SyntaxType.UBL, DocumentType.INVOICE),
        ("cn.xml", ubl_creditnote(), SyntaxType.UBL, DocumentType.CREDIT_NOTE),
        ("cii.xml", cii_invoice(), SyntaxType.CII, DocumentType.INVOICE),
    )
    for name, content, syntax, document_type in cases:
        result = detect_document(_write(tmp_path, name, content))
        assert result.syntax is syntax
        assert result.document_type is document_type
        assert result.resolved_profile_id is None
        assert result.matched_markers == ()
    # Un profil synthétique qui exige un marqueur ne se résout pas sur la seule racine.
    observation = inspect_document(_write(tmp_path, "inv_no_marker.xml", ubl_invoice()))
    result = _resolve(observation, (_profile(),), tmp_path)
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.UNKNOWN_PROFILE


def test_sample_name_ignored(tmp_path):
    content = ubl_invoice(customization="urn:cen.eu:en16931:2017")
    paths = (
        _write(tmp_path, "aife_base_invoice_valid.xml", content),
        _write(tmp_path, "samples/peppol/PEPPOL_BIS_UBL_INVOICE.xml", content),
        _write(tmp_path, "data/samples/profiles/oasis_ubl_invoice/valid/factur-x.xml", content),
        _write(tmp_path, "UNKNOWN_UBL_PROFILE.XML", content),
    )
    results = [detect_document(path) for path in paths]
    assert all(result == results[0] for result in results)
    # R15 : ce contenu porte le marqueur exact du profil EN16931 Invoice ; il est
    # reconnu par ce marqueur, à l'identique sous les quatre noms (avant R15 :
    # None). Aucun nom de fichier ou de dossier n'oriente la décision.
    assert results[0].resolved_profile_id == "EN16931_CORE_UBL_INVOICE"
    assert results[0].matched_markers == ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)
    # Le même jeu de noms sans marqueur : aucun profil, quel que soit le nom.
    plain = ubl_invoice()
    unmarked = [detect_document(_write(tmp_path / "sans_marqueur", str(path.relative_to(tmp_path)), plain))
                for path in paths]
    assert all(result == unmarked[0] for result in unmarked)
    assert unmarked[0].resolved_profile_id is None
    assert unmarked[0].reason is DetectionReason.UNKNOWN_PROFILE
    # Idem pour un profil synthétique : le nom n'apporte aucune preuve supplémentaire.
    synthetic = [_resolve(inspect_document(path), (_profile(),), tmp_path) for path in paths]
    assert all(result == synthetic[0] for result in synthetic)
    assert synthetic[0].resolved_profile_id is None


def test_unqualified_marker_cannot_resolve_profile(tmp_path):
    # Valeur présente dans le document mais déclarée par aucun profil du registry réel.
    path = _write(tmp_path, "inv.xml", ubl_invoice(customization=SYNTH_CUSTOMIZATION))
    real = detect_document(path)
    assert real.customization_id == SYNTH_CUSTOMIZATION
    assert real.resolved_profile_id is None
    assert real.reason is DetectionReason.UNKNOWN_PROFILE
    # Un marqueur sans source n'est pas constructible (invariant R3 réutilisé).
    with pytest.raises(ValueError) as error:
        ProfileMarkerDefinition(
            marker_id="M", marker_type=MarkerType.CUSTOMIZATION_ID, value=SYNTH_CUSTOMIZATION,
            match_mode=MarkerMatchMode.EXACT, source_id="", source_version="",
        )
    assert str(error.value) == "MARKER_SOURCE_REQUIRED"
    # Un marqueur déclaré sans rôle (ni required, ni optional) ne qualifie rien.
    unrolled = _profile(required_marker_ids=())
    result = _resolve(inspect_document(path), (unrolled,), tmp_path)
    assert result.resolved_profile_id is None
    assert result.matched_markers == ()


def test_conflicting_profile_markers_return_ambiguous_profile(tmp_path):
    observation = inspect_document(
        _write(tmp_path, "inv.xml", ubl_invoice(customization=SYNTH_CUSTOMIZATION))
    )
    first = _profile(profile_id="SYNTH_A", schema_ref="SCHEMA_A",
                     detection_markers=(_marker("M_A"),), required_marker_ids=("M_A",))
    second = _profile(profile_id="SYNTH_B", schema_ref="SCHEMA_B",
                      detection_markers=(_marker("M_B"),), required_marker_ids=("M_B",))
    result = _resolve(observation, (first, second), tmp_path)
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.AMBIGUOUS_PROFILE
    assert result.matched_markers == ("M_A", "M_B")
    # L'ordre du registry ne départage jamais.
    reversed_result = _resolve(observation, (second, first), tmp_path)
    assert reversed_result == result
    # Un fallback éligible n'efface pas l'ambiguïté.
    inventory = _synth_inventory(tmp_path)
    with_fallback = _resolve(observation, (first, second, _fallback()), tmp_path, inventory)
    assert with_fallback.resolved_profile_id is None
    assert with_fallback.reason is DetectionReason.AMBIGUOUS_PROFILE


def test_doctype_rejected(tmp_path):
    body = (
        f'<Invoice xmlns="{UBL_INVOICE_NAMESPACE}" xmlns:cbc="{CBC}">\n'
        "  <cbc:CustomizationID>&x;</cbc:CustomizationID>\n</Invoice>\n"
    )
    variants = {
        "dtd_interne_sans_entite.xml": "<!DOCTYPE Invoice [<!ELEMENT Invoice ANY>]>\n",
        "entite_interne.xml": '<!DOCTYPE Invoice [<!ENTITY x "valeur">]>\n',
        "entite_externe_fichier.xml": '<!DOCTYPE Invoice [<!ENTITY x SYSTEM "file:///etc/passwd">]>\n',
        "entite_externe_reseau.xml": '<!DOCTYPE Invoice [<!ENTITY x SYSTEM "http://169.254.169.254/">]>\n',
        "sous_ensemble_externe.xml": '<!DOCTYPE Invoice SYSTEM "http://example.invalid/i.dtd">\n',
    }
    for name, doctype in variants.items():
        path = _write(tmp_path, name, '<?xml version="1.0" encoding="UTF-8"?>\n' + doctype + body)
        with pytest.raises(InputError) as error:
            detect_document(path)
        assert error.value.code == "IRR_XML_MALFORMED"
        with pytest.raises(FormatDetectionError) as facade_error:
            detect_format(str(path))
        assert isinstance(facade_error.value.__cause__, InputError)


# ============================================================
# Syntaxe, type et version : aucune version forcée
# ============================================================

def test_cii_recognized_without_forced_d22b(tmp_path):
    for path in (FIXTURES_DIR / "valid_cii.xml", _write(tmp_path, "cii.xml", cii_invoice())):
        result = detect_document(path)
        assert result.container_format is ContainerFormat.XML
        assert result.syntax is SyntaxType.CII
        assert result.syntax_version is SyntaxVersion.UNKNOWN
        assert result.document_type is DocumentType.INVOICE
        assert result.customization_id is None
        assert result.profile_id_value is None
        assert result.resolved_profile_id is None
        assert result.resolved_profile_id != "CII_D22B_INVOICE"
        assert result.reason is DetectionReason.UNKNOWN_PROFILE
        # Le libellé legacy reste historique sans prouver la version typée.
        assert detect_format(str(path)) == FORMAT_CII == "CII D22B"


def test_ubl_version_not_inferred_from_namespace(tmp_path):
    plain = detect_document(_write(tmp_path, "inv.xml", ubl_invoice()))
    assert plain.syntax_version is SyntaxVersion.UNKNOWN
    # Aucune preuve document-level de version n'est autorisée en R5 : même un
    # élément UBLVersionID ne fait pas passer la version typée à UBL_2_1.
    with_version = detect_document(
        _write(tmp_path, "inv_v.xml", ubl_invoice(extra="  <cbc:UBLVersionID>2.1</cbc:UBLVersionID>"))
    )
    assert with_version.syntax_version is SyntaxVersion.UNKNOWN
    assert detect_format(str(tmp_path / "inv.xml")) == FORMAT_UBL == "UBL 2.1"


def test_resolved_profile_never_copies_target_version(tmp_path):
    observation = _observation()  # version observée UNKNOWN
    result = _resolve(observation, (_profile(),), tmp_path)
    assert result.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert result.syntax_version is SyntaxVersion.UNKNOWN
    assert result.matched_markers == ("M_SYNTH_CUSTOMIZATION",)
    assert result.reason is None


def test_demonstrated_version_incompatibility_excludes_candidate(tmp_path):
    profile = _profile(syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D22B)
    # Observation CII synthétique portant une version démontrée D16B : incompatibilité.
    incompatible = DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.CII_D16B, document_type=DocumentType.INVOICE,
        customization_id=None, profile_id_value=None,
    )
    result = _resolve(incompatible, (profile,), tmp_path)
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.UNKNOWN_PROFILE
    # Version UNKNOWN : pas d'exclusion, mais aucun extracteur CII → non évaluable, non résolu.
    unknown = DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.UNKNOWN, document_type=DocumentType.INVOICE,
        customization_id=None, profile_id_value=None,
    )
    result = _resolve(unknown, (profile,), tmp_path)
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    assert result.syntax_version is SyntaxVersion.UNKNOWN


# ============================================================
# Extraction des marqueurs : emplacement, namespace, multiplicité
# ============================================================

def test_markers_outside_expected_location_are_ignored(tmp_path):
    wrong_ns = ubl_invoice(extra=f"  <CustomizationID>{SYNTH_CUSTOMIZATION}</CustomizationID>")
    nested = ubl_invoice(extra=(
        "  <cac:AdditionalDocumentReference>\n"
        f"    <cbc:CustomizationID>{SYNTH_CUSTOMIZATION}</cbc:CustomizationID>\n"
        f"    <cbc:ProfileID>{SYNTH_PROFILE_ID_VALUE}</cbc:ProfileID>\n"
        "  </cac:AdditionalDocumentReference>"
    ))
    in_line = ubl_invoice(extra=(
        "  <cac:InvoiceLine>\n"
        f"    <cbc:CustomizationID>{SYNTH_CUSTOMIZATION}</cbc:CustomizationID>\n"
        "  </cac:InvoiceLine>"
    ))
    for name, content in (("wrong_ns.xml", wrong_ns), ("nested.xml", nested), ("line.xml", in_line)):
        observation = inspect_document(_write(tmp_path, name, content))
        assert observation.customization_id is None
        assert observation.profile_id_value is None
        assert observation.customization_id_conflict is False
        result = _resolve(observation, (_profile(),), tmp_path)
        assert result.resolved_profile_id is None
        assert result.reason is DetectionReason.UNKNOWN_PROFILE


def test_contradictory_marker_multiplicity_is_not_resolved_arbitrarily(tmp_path):
    content = ubl_invoice(
        customization=SYNTH_CUSTOMIZATION,
        extra="  <cbc:CustomizationID>urn:other</cbc:CustomizationID>",
    )
    observation = inspect_document(_write(tmp_path, "dup.xml", content))
    assert observation.customization_id is None
    assert observation.customization_id_conflict is True
    assert observation.profile_id_conflict is False
    # Ni le premier ni le dernier élément n'est retenu ; le marqueur est non évaluable.
    result = _resolve(observation, (_profile(),), tmp_path)
    assert result.customization_id is None
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # Même deux valeurs identiques restent une multiplicité contradictoire.
    same = ubl_invoice(customization=SYNTH_CUSTOMIZATION,
                       extra=f"  <cbc:CustomizationID>{SYNTH_CUSTOMIZATION}</cbc:CustomizationID>")
    assert inspect_document(_write(tmp_path, "dup_same.xml", same)).customization_id_conflict is True
    # ProfileID en double : même décision prudente.
    dup_profile = ubl_invoice(profile_id="urn:a", extra="  <cbc:ProfileID>urn:b</cbc:ProfileID>")
    observation = inspect_document(_write(tmp_path, "dup_pid.xml", dup_profile))
    assert observation.profile_id_value is None and observation.profile_id_conflict is True
    real = detect_document(tmp_path / "dup_pid.xml")
    assert real.resolved_profile_id is None
    assert real.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT


def test_marker_values_are_not_normalized(tmp_path):
    padded = ubl_invoice(customization=f" {SYNTH_CUSTOMIZATION} ")
    observation = inspect_document(_write(tmp_path, "padded.xml", padded))
    assert observation.customization_id == f" {SYNTH_CUSTOMIZATION} "
    result = _resolve(observation, (_profile(),), tmp_path)
    assert result.resolved_profile_id is None
    upper = _observation(customization_id=SYNTH_CUSTOMIZATION.upper())
    assert _resolve(upper, (_profile(),), tmp_path).resolved_profile_id is None


# ============================================================
# Faux positifs AIFE / Peppol / OASIS et profils réels sans marqueurs
# ============================================================

def test_false_positives_aife_peppol_oasis_never_resolve(tmp_path):
    documents = {
        "peppol_like.xml": ubl_invoice(
            customization="urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0",
            profile_id="urn:fdc:peppol.eu:2017:poacc:billing:01:1.0",
        ),
        "peppol_profileid_only.xml": ubl_invoice(profile_id="urn:peppol:france:billing:regulated"),
        "en16931_like.xml": ubl_invoice(customization="urn:cen.eu:en16931:2017"),
        "aife_like.xml": ubl_invoice(customization="urn:aife:base", profile_id="urn:aife:profile"),
        "oasis_like.xml": ubl_invoice(),
        "peppol_cn.xml": ubl_creditnote(profile_id="urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"),
    }
    forbidden_ids = {profile.profile_id for profile in list_profiles()} | set(UNKNOWN_OUTCOME_CODES)
    # R15 : seule la facture qui porte la valeur exacte du noyau EN 16931 est
    # reconnue, par le marqueur déclaré de ce profil et par lui seul (avant R15 :
    # None). Les valeurs AIFE non qualifiées, le document sans marqueur et
    # l'avoir restent non reconnus.
    # R15-b — attendus actualisés pour la capacité livrée (PEPPOL_BIS_UBL_INVOICE
    # reconnu par ses deux marqueurs officiels) :
    #   - `peppol_like.xml` (CustomizationID et ProfileID Peppol) : avant, non
    #     reconnu (UNKNOWN_PROFILE, aucun marqueur) ; désormais reconnu, par les
    #     marqueurs déclarés de ce profil et par eux seuls ;
    #   - `peppol_profileid_only.xml` (identifiant de processus Peppol sans
    #     CustomizationID) : avant, UNKNOWN_PROFILE sans marqueur ; désormais
    #     toujours non reconnu, mais la preuve partielle est tracée
    #     (PROFILE_MARKERS_INSUFFICIENT, un marqueur ProfileID) : l'identifiant
    #     de spécification étant absent, le marqueur interdit (complément de
    #     R004) ne s'applique pas ;
    #   - `peppol_cn.xml` : inchangé (le profil Peppol de l'avoir reste PLANNED).
    # R19 — attendu actualisé pour `peppol_cn.xml` (avant : UNKNOWN_PROFILE, aucun marqueur, profil de l'avoir
    #   PLANNED) : l'avoir Peppol BIS est livré ; un avoir portant l'identifiant du processus Billing 01 sans
    #   CustomizationID reste non reconnu, mais la preuve partielle est tracée (PROFILE_MARKERS_INSUFFICIENT, le
    #   marqueur ProfileID de l'avoir), comme `peppol_profileid_only.xml` pour la facture.
    recognized = {
        "en16931_like.xml": ("EN16931_CORE_UBL_INVOICE", ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)),
        "peppol_like.xml": ("PEPPOL_BIS_UBL_INVOICE", ("MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004",
                                                       "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_01")),
    }
    partial = {
        "peppol_profileid_only.xml": ("MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_REGULATED",),
        "peppol_cn.xml": ("MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01",),
    }
    for name, content in documents.items():
        result = detect_document(_write(tmp_path, name, content))
        if name in recognized:
            profile_id, marker_ids = recognized[name]
            assert result.resolved_profile_id == profile_id
            assert result.resolved_profile_id not in forbidden_ids - {profile_id}
            assert result.matched_markers == marker_ids
            assert result.reason is None
            continue
        assert result.resolved_profile_id is None
        assert result.resolved_profile_id not in forbidden_ids
        if name in partial:
            assert result.matched_markers == partial[name]
            assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
            continue
        assert result.matched_markers == ()
        assert result.reason is DetectionReason.UNKNOWN_PROFILE


def test_real_registry_profiles_have_no_markers_and_never_resolve(tmp_path):
    profiles = list_profiles()
    assert len(profiles) == 14
    # R13 (INC-7) puis R15 : seuls les deux profils EN 16931 UBL déclarent un
    # marqueur (un CustomizationID exact, requis ; avant R15 : l'avoir seul). Les
    # 12 autres profils restent sans marqueur.
    # R15-b — attendu actualisé (avant : les deux profils EN 16931 seuls, 12
    # profils sans marqueur) : PEPPOL_BIS_UBL_INVOICE déclare ses deux conditions
    # officielles (expression composite : CustomizationID requis ET l'un des
    # quatre ProfileID) ; les 11 autres profils restent sans marqueur.
    # R19 — attendu actualisé (avant : trois profils à marqueurs, 11 sans) : PEPPOL_BIS_UBL_CREDITNOTE déclare la
    # même condition R004 (identifiant propre à l'avoir) et le seul ProfileID Billing 01 ; 10 profils sans marqueur.
    with_markers = [p.profile_id for p in profiles if p.detection_markers or p.required_marker_ids]
    assert with_markers == ["EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE", "PEPPOL_BIS_UBL_INVOICE",
                            "PEPPOL_BIS_UBL_CREDITNOTE"]
    expected_marker_ids = {
        "EN16931_CORE_UBL_INVOICE": ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",),
        "EN16931_CORE_UBL_CREDITNOTE": ("MK_EN16931_UBL_CN_CUSTOMIZATIONID_EXACT",),
    }
    peppol_profile_markers = (
        "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_01", "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_REGULATED",
        "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_NON_REGULATED",
        "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_WITH_RESPONSE")
    for profile in profiles:
        if profile.profile_id == "PEPPOL_BIS_UBL_INVOICE":
            assert profile.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
            assert profile.required_marker_ids == ("MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004",)
            assert [m.marker_id for m in profile.detection_markers] == [
                "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004", *peppol_profile_markers]
            assert [m.marker_type for m in profile.detection_markers] == (
                [MarkerType.CUSTOMIZATION_ID] + [MarkerType.PROFILE_ID] * 4)
            assert all(m.match_mode is MarkerMatchMode.REGEX for m in profile.detection_markers)
            expression = profile.composite_marker_expression
            assert expression.all_of == profile.required_marker_ids and expression.any_of == peppol_profile_markers
            assert expression.none_of == () and expression.source_version == "3.0.21"
            # Marqueur interdit : complément exact de R004 (identifiant de spécification
            # présent et non conforme : document positivement exclu du profil).
            assert profile.forbidden_marker_ids == ("MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_NOT_R004",)
            assert [m.marker_id for m in profile.forbidden_markers] == list(profile.forbidden_marker_ids)
            assert profile.forbidden_markers[0].marker_type is MarkerType.CUSTOMIZATION_ID
            assert profile.forbidden_markers[0].match_mode is MarkerMatchMode.REGEX
            assert profile.optional_marker_ids == ()
            continue
        if profile.profile_id == "PEPPOL_BIS_UBL_CREDITNOTE":
            assert profile.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
            assert profile.required_marker_ids == ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004",)
            assert [m.marker_id for m in profile.detection_markers] == [
                "MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004", "MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01"]
            assert [m.marker_type for m in profile.detection_markers] == [
                MarkerType.CUSTOMIZATION_ID, MarkerType.PROFILE_ID]
            assert all(m.match_mode is MarkerMatchMode.REGEX for m in profile.detection_markers)
            expression = profile.composite_marker_expression
            assert expression.all_of == profile.required_marker_ids
            assert expression.any_of == ("MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01",)
            assert expression.none_of == () and expression.source_version == "3.0.21"
            assert profile.forbidden_marker_ids == ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_NOT_R004",)
            assert [m.marker_id for m in profile.forbidden_markers] == list(profile.forbidden_marker_ids)
            assert profile.optional_marker_ids == ()
            continue
        if profile.profile_id in expected_marker_ids:
            assert profile.required_marker_ids == expected_marker_ids[profile.profile_id]
            assert [m.marker_id for m in profile.detection_markers] == list(profile.required_marker_ids)
            marker = profile.detection_markers[0]
            assert marker.marker_type is MarkerType.CUSTOMIZATION_ID
            assert marker.match_mode is MarkerMatchMode.EXACT
            assert marker.value == "urn:cen.eu:en16931:2017"
        else:
            assert profile.detection_markers == ()
            assert profile.required_marker_ids == ()
        assert profile.forbidden_markers == ()
        assert profile.optional_marker_ids == ()
        assert profile.forbidden_marker_ids == ()
        assert profile.composite_marker_expression is None
    observations = (
        _observation(customization_id="urn:x", profile_id_value="urn:y"),
        _observation(document_type=DocumentType.CREDIT_NOTE, customization_id="urn:x"),
        DocumentObservation(
            container_format=ContainerFormat.XML, syntax=SyntaxType.CII,
            syntax_version=SyntaxVersion.UNKNOWN, document_type=DocumentType.INVOICE,
            customization_id=None, profile_id_value=None,
        ),
    )
    for observation in observations:
        result = resolve_profile(observation)  # registry et inventaire réels
        assert result.resolved_profile_id is None
        assert result.matched_markers == ()
        assert result.reason is DetectionReason.UNKNOWN_PROFILE


def test_real_fallbacks_are_not_eligible():
    inventory = load_resource_inventory()
    for fallback_id in FALLBACK_PROFILE_IDS.values():
        profile = get_profile(fallback_id)
        assert profile.profile_status is ProfileStatus.PLANNED
        assert profile.schema_ref not in inventory.resources
        assert detector._eligible_fallback(
            _observation(document_type=profile.document_type, customization_id=None),
            {profile.profile_id: profile}, inventory, detector._PROJECT_ROOT,
        ) is None
    # Aucune modification du registry réel par les tests synthétiques.
    assert {p.profile_status for p in list_profiles()} == {
        ProfileStatus.PLANNED, ProfileStatus.PARTIALLY_SUPPORTED
    }


# ============================================================
# Politiques de combinaison (fixtures synthétiques isolées)
# ============================================================

def test_policy_all_required_positive_and_negative(tmp_path):
    profile = _profile(
        detection_markers=(_marker("M_C"), _marker("M_P", SYNTH_PROFILE_ID_VALUE, MarkerType.PROFILE_ID)),
        required_marker_ids=("M_C", "M_P"),
    )
    both = _observation(profile_id_value=SYNTH_PROFILE_ID_VALUE)
    result = _resolve(both, (profile,), tmp_path)
    assert result.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert result.matched_markers == ("M_C", "M_P")
    assert result.reason is None
    only_one = _observation(profile_id_value=None)
    partial = _resolve(only_one, (profile,), tmp_path)
    assert partial.resolved_profile_id is None
    assert partial.matched_markers == ("M_C",)
    assert partial.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    none = _observation(customization_id=None)
    assert _resolve(none, (profile,), tmp_path).reason is DetectionReason.UNKNOWN_PROFILE


def test_policy_any_required_positive_and_negative(tmp_path):
    profile = _profile(
        marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED,
        detection_markers=(_marker("M_C"), _marker("M_P", SYNTH_PROFILE_ID_VALUE, MarkerType.PROFILE_ID)),
        required_marker_ids=("M_C", "M_P"),
    )
    one = _resolve(_observation(profile_id_value=None), (profile,), tmp_path)
    assert one.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert one.matched_markers == ("M_C",)
    other = _resolve(_observation(customization_id=None, profile_id_value=SYNTH_PROFILE_ID_VALUE),
                     (profile,), tmp_path)
    assert other.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert other.matched_markers == ("M_P",)
    none = _resolve(_observation(customization_id="urn:other"), (profile,), tmp_path)
    assert none.resolved_profile_id is None
    assert none.reason is DetectionReason.UNKNOWN_PROFILE


def test_policy_composite_all_any_none_semantics(tmp_path):
    markers = (
        _marker("M_ALL"),
        _marker("M_ANY_1", "urn:any:1", MarkerType.PROFILE_ID),
        _marker("M_ANY_2", "urn:any:2", MarkerType.PROFILE_ID),
        _marker("M_NONE", "urn:forbidden", MarkerType.PROFILE_ID),
    )
    expression = CompositeMarkerExpression(
        all_of=("M_ALL",), any_of=("M_ANY_1", "M_ANY_2"), none_of=("M_NONE",),
        source_ref="SRC_SYNTHETIC_TEST", source_version="test-0",
    )
    profile = _profile(
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
        composite_marker_expression=expression, detection_markers=markers, required_marker_ids=(),
    )
    ok = _resolve(_observation(profile_id_value="urn:any:2"), (profile,), tmp_path)
    assert ok.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert ok.matched_markers == ("M_ALL", "M_ANY_2")
    # all_of manquant
    no_all = _resolve(_observation(customization_id=None, profile_id_value="urn:any:1"), (profile,), tmp_path)
    assert no_all.resolved_profile_id is None
    assert no_all.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # any_of manquant
    no_any = _resolve(_observation(profile_id_value="urn:none:of:them"), (profile,), tmp_path)
    assert no_any.resolved_profile_id is None
    assert no_any.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # none_of satisfait → exclu, sans preuve partielle conservée
    hit = _resolve(_observation(profile_id_value="urn:forbidden"), (profile,), tmp_path)
    assert hit.resolved_profile_id is None
    assert hit.matched_markers == ()
    assert hit.reason is DetectionReason.UNKNOWN_PROFILE
    # any_of vide : all_of seul suffit
    only_all = CompositeMarkerExpression(all_of=("M_ALL",), source_ref="S", source_version="1")
    profile_all = _profile(
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
        composite_marker_expression=only_all, detection_markers=markers, required_marker_ids=(),
    )
    assert _resolve(_observation(), (profile_all,), tmp_path).resolved_profile_id == "SYNTH_UBL_INVOICE"


def test_composite_invalid_configurations_are_refused(tmp_path):
    # Invariants R3 réutilisés à la construction : aucune expression non sourcée ni vide.
    with pytest.raises(ValueError) as empty:
        CompositeMarkerExpression(source_ref="S", source_version="1")
    assert str(empty.value) == "COMPOSITE_MARKERS_EMPTY"
    with pytest.raises(ValueError) as unsourced:
        CompositeMarkerExpression(all_of=("M_SYNTH_CUSTOMIZATION",))
    assert str(unsourced.value) == "COMPOSITE_MARKER_SOURCE_REQUIRED"
    with pytest.raises(ValueError) as missing:
        _profile(marker_combination_policy=MarkerCombinationPolicy.COMPOSITE, required_marker_ids=())
    assert str(missing.value) == "COMPOSITE_EXPRESSION_REQUIRED"
    with pytest.raises(ValueError) as not_allowed:
        _profile(composite_marker_expression=CompositeMarkerExpression(
            all_of=("M_SYNTH_CUSTOMIZATION",), source_ref="S", source_version="1"))
    assert str(not_allowed.value) == "COMPOSITE_EXPRESSION_NOT_ALLOWED"
    with pytest.raises(ValueError) as unknown_id:
        _profile(marker_combination_policy=MarkerCombinationPolicy.COMPOSITE, required_marker_ids=(),
                 composite_marker_expression=CompositeMarkerExpression(
                     all_of=("M_UNDECLARED",), source_ref="S", source_version="1"))
    assert str(unknown_id.value) == "COMPOSITE_MARKER_ID_UNDECLARED"
    # Le détecteur revérifie les invariants sans les contourner (objet contourné via object.__setattr__).
    profile = _profile()
    object.__setattr__(profile, "composite_marker_expression", CompositeMarkerExpression(
        all_of=("M_SYNTH_CUSTOMIZATION",), source_ref="S", source_version="1"))
    with pytest.raises(ValueError) as detector_error:
        _resolve(_observation(), (profile,), tmp_path)
    assert str(detector_error.value) == "COMPOSITE_EXPRESSION_NOT_ALLOWED"


def test_optional_does_not_replace_required(tmp_path):
    profile = _profile(
        detection_markers=(_marker("M_REQ"), _marker("M_OPT", "urn:opt", MarkerType.PROFILE_ID)),
        required_marker_ids=("M_REQ",), optional_marker_ids=("M_OPT",),
    )
    optional_only = _resolve(_observation(customization_id=None, profile_id_value="urn:opt"), (profile,), tmp_path)
    assert optional_only.resolved_profile_id is None
    assert optional_only.reason is DetectionReason.UNKNOWN_PROFILE
    assert optional_only.matched_markers == ()
    both = _resolve(_observation(profile_id_value="urn:opt"), (profile,), tmp_path)
    assert both.resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert both.matched_markers == ("M_OPT", "M_REQ")


def test_forbidden_marker_excludes_candidate(tmp_path):
    profile = _profile(
        detection_markers=(_marker("M_REQ"),),
        forbidden_markers=(_marker("M_FORBIDDEN", "urn:forbidden", MarkerType.PROFILE_ID),),
        required_marker_ids=("M_REQ",), forbidden_marker_ids=("M_FORBIDDEN",),
    )
    excluded = _resolve(_observation(profile_id_value="urn:forbidden"), (profile,), tmp_path)
    assert excluded.resolved_profile_id is None
    assert excluded.matched_markers == ()
    assert excluded.reason is DetectionReason.UNKNOWN_PROFILE
    allowed = _resolve(_observation(profile_id_value="urn:other"), (profile,), tmp_path)
    assert allowed.resolved_profile_id == "SYNTH_UBL_INVOICE"
    absent = _resolve(_observation(profile_id_value=None), (profile,), tmp_path)
    assert absent.resolved_profile_id == "SYNTH_UBL_INVOICE"


def test_empty_marker_sets_are_never_sufficient(tmp_path):
    documentary = _profile(required_marker_ids=(), detection_markers=(), normative_source_refs=())
    assert documentary.required_marker_ids == ()
    result = _resolve(_observation(), (documentary,), tmp_path)
    assert result.resolved_profile_id is None
    assert result.reason is DetectionReason.UNKNOWN_PROFILE
    declared_unused = _profile(required_marker_ids=())
    assert _resolve(_observation(), (declared_unused,), tmp_path).resolved_profile_id is None
    with pytest.raises(ValueError) as error:
        _profile(marker_combination_policy=MarkerCombinationPolicy.ANY_REQUIRED, required_marker_ids=())
    assert str(error.value) == "ANY_REQUIRED_MARKER_REQUIRED"


def test_marker_id_roles_and_declarations_are_enforced(tmp_path):
    with pytest.raises(ValueError) as roles:
        _profile(optional_marker_ids=("M_SYNTH_CUSTOMIZATION",))
    assert str(roles.value) == "MARKER_ID_MULTIPLE_ROLES"
    with pytest.raises(ValueError) as undeclared:
        _profile(required_marker_ids=("M_MISSING",))
    assert str(undeclared.value) == "MARKER_ID_UNDECLARED"
    duplicate = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION"),
                                            _marker("M_SYNTH_CUSTOMIZATION", "urn:other")))
    with pytest.raises(ValueError) as dup:
        _resolve(_observation(), (duplicate,), tmp_path)
    assert str(dup.value) == "MARKER_ID_DUPLICATE"
    with pytest.raises(ValueError) as dup_profile:
        _resolve(_observation(), (_profile(), _profile()), tmp_path)
    assert str(dup_profile.value) == "PROFILE_ID_DUPLICATE"
    with pytest.raises(ValueError) as outcome:
        _resolve(_observation(), (_profile(profile_id="UNKNOWN_UBL_PROFILE"),), tmp_path)
    assert str(outcome.value) == "OUTCOME_CODE_MUST_NOT_BE_REGISTERED"


# ============================================================
# Modes de comparaison EXACT / PREFIX / REGEX
# ============================================================

def test_match_mode_exact_prefix_regex(tmp_path):
    exact = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION"),))
    assert _resolve(_observation(), (exact,), tmp_path).resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert _resolve(_observation(customization_id=SYNTH_CUSTOMIZATION + "x"), (exact,), tmp_path
                    ).resolved_profile_id is None

    prefix = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", "urn:synthetic:test:",
                                                 match_mode=MarkerMatchMode.PREFIX),))
    assert _resolve(_observation(), (prefix,), tmp_path).resolved_profile_id == "SYNTH_UBL_INVOICE"
    assert _resolve(_observation(customization_id="urn:other:synthetic:test:"), (prefix,), tmp_path
                    ).resolved_profile_id is None

    regex = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", r"urn:synthetic:test:customization:\d\.\d",
                                                match_mode=MarkerMatchMode.REGEX),))
    assert _resolve(_observation(), (regex,), tmp_path).resolved_profile_id == "SYNTH_UBL_INVOICE"
    # fullmatch : un suffixe non couvert ne matche pas (pas de recherche partielle).
    assert _resolve(_observation(customization_id=SYNTH_CUSTOMIZATION + "#suffix"), (regex,), tmp_path
                    ).resolved_profile_id is None


def test_invalid_match_configuration_is_refused(tmp_path):
    with pytest.raises(ValueError) as mode:
        _marker("M", match_mode="EXACT")
    assert str(mode.value) == "MARKER_MATCH_MODE_REQUIRED"
    bad_regex = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", "urn:(unclosed",
                                                    match_mode=MarkerMatchMode.REGEX),))
    with pytest.raises(ValueError) as regex_error:
        _resolve(_observation(), (bad_regex,), tmp_path)
    assert str(regex_error.value) == "MARKER_REGEX_INVALID"
    empty_value = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", ""),))
    with pytest.raises(ValueError) as value_error:
        _resolve(_observation(), (empty_value,), tmp_path)
    assert str(value_error.value) == "MARKER_VALUE_REQUIRED"
    # Un PREFIX vide matcherait tout : refusé de la même façon.
    empty_prefix = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", "",
                                                       match_mode=MarkerMatchMode.PREFIX),))
    with pytest.raises(ValueError):
        _resolve(_observation(), (empty_prefix,), tmp_path)


def test_non_evaluable_forbidden_condition_does_not_prove_absence(tmp_path):
    # NAMESPACE/ROOT/FACTURX_METADATA/OTHER n'ont aucun extracteur en R5.
    profile = _profile(
        forbidden_markers=(_marker("M_NS", UBL_INVOICE_NAMESPACE, MarkerType.NAMESPACE),),
        forbidden_marker_ids=("M_NS",),
    )
    result = _resolve(_observation(), (profile,), tmp_path)
    assert result.resolved_profile_id is None
    assert result.matched_markers == ("M_SYNTH_CUSTOMIZATION",)
    assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # none_of composite non évaluable : même prudence.
    expression = CompositeMarkerExpression(all_of=("M_SYNTH_CUSTOMIZATION",), none_of=("M_ROOT",),
                                           source_ref="S", source_version="1")
    composite = _profile(
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE, required_marker_ids=(),
        composite_marker_expression=expression,
        detection_markers=(_marker("M_SYNTH_CUSTOMIZATION"), _marker("M_ROOT", "Invoice", MarkerType.ROOT)),
    )
    composite_result = _resolve(_observation(), (composite,), tmp_path)
    assert composite_result.resolved_profile_id is None
    assert composite_result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # Un required non évaluable ne qualifie pas non plus.
    required_ns = _profile(detection_markers=(_marker("M_SYNTH_CUSTOMIZATION", UBL_INVOICE_NAMESPACE,
                                                      MarkerType.NAMESPACE),))
    required_result = _resolve(_observation(), (required_ns,), tmp_path)
    assert required_result.resolved_profile_id is None
    assert required_result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
    # Marqueurs CUSTOMIZATION_ID/PROFILE_ID non évaluables hors XML/UBL (CII : pas d'extracteur).
    cii_profile = _profile(syntax=SyntaxType.CII, syntax_version=SyntaxVersion.UNKNOWN)
    cii_observation = DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.UNKNOWN, document_type=DocumentType.INVOICE,
        customization_id=None, profile_id_value=None,
    )
    assert _resolve(cii_observation, (cii_profile,), tmp_path).reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT


# ============================================================
# Filtrage conteneur / syntaxe / type
# ============================================================

def test_candidates_filtered_by_container_syntax_and_type(tmp_path):
    invoice_profile = _profile()
    # CreditNote → jamais un profil Invoice, même avec un marqueur qui matche.
    creditnote = _resolve(_observation(document_type=DocumentType.CREDIT_NOTE), (invoice_profile,), tmp_path)
    assert creditnote.resolved_profile_id is None
    assert creditnote.reason is DetectionReason.UNKNOWN_PROFILE
    # CII → jamais un profil UBL.
    cii = DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.UNKNOWN, document_type=DocumentType.INVOICE,
        customization_id=None, profile_id_value=None,
    )
    assert _resolve(cii, (invoice_profile,), tmp_path).resolved_profile_id is None
    # PDF générique → aucun candidat XML.
    pdf = DocumentObservation(
        container_format=ContainerFormat.PDF_GENERIC, syntax=SyntaxType.UNKNOWN,
        syntax_version=SyntaxVersion.UNKNOWN, document_type=DocumentType.UNKNOWN,
        customization_id=None, profile_id_value=None,
    )
    pdf_result = _resolve(pdf, (invoice_profile, _fallback()), tmp_path, _synth_inventory(tmp_path))
    assert pdf_result.resolved_profile_id is None
    assert pdf_result.reason is DetectionReason.UNKNOWN_PROFILE
    # Depuis un fichier : un avoir ne devient jamais une facture.
    observation = inspect_document(_write(tmp_path, "cn.xml", ubl_creditnote(customization=SYNTH_CUSTOMIZATION)))
    assert _resolve(observation, (invoice_profile,), tmp_path).resolved_profile_id is None
    cn_profile = _profile(profile_id="SYNTH_UBL_CREDITNOTE", document_type=DocumentType.CREDIT_NOTE)
    assert _resolve(observation, (invoice_profile, cn_profile), tmp_path).resolved_profile_id == "SYNTH_UBL_CREDITNOTE"


# ============================================================
# Fallbacks génériques synthétiques
# ============================================================

def test_synthetic_fallback_eligible_only_when_declared_activated_compatible_and_resourced(tmp_path):
    inventory = _synth_inventory(tmp_path)
    observation = inspect_document(_write(tmp_path, "inv.xml", ubl_invoice()))
    eligible = _resolve(observation, (_profile(), _fallback()), tmp_path, inventory)
    assert eligible.resolved_profile_id == "UBL_GENERIC_INVOICE"
    assert eligible.matched_markers == ()
    assert eligible.reason is None
    assert eligible.syntax_version is SyntaxVersion.UNKNOWN
    # Un profil spécifique prouvé prime sur le fallback.
    proven = _resolve(_observation(), (_profile(), _fallback()), tmp_path, inventory)
    assert proven.resolved_profile_id == "SYNTH_UBL_INVOICE"
    # Inactif (PLANNED / UNSUPPORTED).
    for status in (ProfileStatus.PLANNED, ProfileStatus.UNSUPPORTED):
        inactive = _resolve(observation, (_fallback(status=status),), tmp_path, inventory)
        assert inactive.resolved_profile_id is None
        assert inactive.reason is DetectionReason.UNKNOWN_PROFILE
    # Absent du registry injecté.
    assert _resolve(observation, (_profile(),), tmp_path, inventory).resolved_profile_id is None
    # Incompatible avec le type (avoir vs fallback facture) et inversement.
    cn = inspect_document(_write(tmp_path, "cn.xml", ubl_creditnote()))
    assert _resolve(cn, (_fallback(),), tmp_path, inventory).resolved_profile_id is None
    cn_fallback = _fallback(document_type=DocumentType.CREDIT_NOTE)
    assert _resolve(cn, (cn_fallback,), tmp_path, inventory).resolved_profile_id == "UBL_GENERIC_CREDITNOTE"
    assert _resolve(observation, (cn_fallback,), tmp_path, inventory).resolved_profile_id is None
    # Jamais de fallback pour CII.
    cii = inspect_document(_write(tmp_path, "cii.xml", cii_invoice()))
    assert _resolve(cii, (_fallback(),), tmp_path, inventory).resolved_profile_id is None


def test_synthetic_fallback_rejected_without_valid_resource(tmp_path):
    observation = inspect_document(_write(tmp_path, "inv.xml", ubl_invoice()))
    # Chaque inventaire est construit juste avant usage : ils partagent le même
    # fichier synthétique sous tmp_path et son état (présent/absent) doit être
    # celui du cas testé.
    cases = (
        ("not_in_inventory", lambda: ResourceInventory(resources={})),
        ("disabled", lambda: _synth_inventory(tmp_path, enabled=False)),
        ("file_missing", lambda: _synth_inventory(tmp_path, present=False)),
        ("hash_mismatch", lambda: _synth_inventory(tmp_path, hash_ok=False)),
    )
    for label, build_inventory in cases:
        result = _resolve(observation, (_fallback(),), tmp_path, build_inventory())
        assert result.resolved_profile_id is None, label
        assert result.reason is DetectionReason.UNKNOWN_PROFILE, label
    # schema_ref absent / autre ressource : non éligible.
    other = _resolve(observation, (_fallback(schema_ref="OTHER_REF"),), tmp_path, _synth_inventory(tmp_path))
    assert other.resolved_profile_id is None
    # Un « fallback » qui exige des marqueurs n'est pas générique : jamais résolu par cette voie.
    marked = _fallback(detection_markers=(_marker("M_X", "urn:x"),), required_marker_ids=("M_X",),
                       normative_source_refs=("SRC_SYNTHETIC_TEST",))
    assert _resolve(observation, (marked,), tmp_path, _synth_inventory(tmp_path)).resolved_profile_id is None
    # Un forbidden satisfait exclut aussi le fallback.
    forbidding = _fallback(forbidden_markers=(_marker("M_F", "urn:x"),), forbidden_marker_ids=("M_F",),
                           normative_source_refs=("SRC_SYNTHETIC_TEST",))
    with_value = inspect_document(_write(tmp_path, "inv_x.xml", ubl_invoice(customization="urn:x")))
    assert _resolve(with_value, (forbidding,), tmp_path, _synth_inventory(tmp_path)).resolved_profile_id is None
    assert _resolve(observation, (forbidding,), tmp_path, _synth_inventory(tmp_path)).resolved_profile_id == "UBL_GENERIC_INVOICE"


def test_fallback_resource_never_loaded_when_not_needed(tmp_path, monkeypatch):
    def fail():
        raise AssertionError("inventaire réel chargé sans nécessité")
    monkeypatch.setattr(detector, "load_resource_inventory", fail)
    # Registry réel : fallbacks PLANNED → refus avant tout accès à l'inventaire.
    result = detect_document(_write(tmp_path, "inv.xml", ubl_invoice()))
    assert result.resolved_profile_id is None
    # Profil spécifique prouvé : le fallback n'est pas consulté.
    assert resolve_profile(_observation(), profiles=(_profile(), _fallback()), project_root=tmp_path
                           ).resolved_profile_id == "SYNTH_UBL_INVOICE"


# ============================================================
# Contrat R3 : neuf champs, valeurs nulles cohérentes, sérialisation déterministe
# ============================================================

def test_detection_result_has_nine_r3_fields_and_deterministic_serialization(tmp_path):
    expected = [
        "container_format", "syntax", "syntax_version", "document_type", "customization_id",
        "profile_id_value", "resolved_profile_id", "matched_markers", "reason",
    ]
    result = detect_document(_write(tmp_path, "inv.xml", ubl_invoice(customization="urn:x")))
    assert isinstance(result, DetectionResult)
    payload = _to_serializable(result)
    assert list(payload.keys()) == expected
    assert payload == _to_serializable(detect_document(tmp_path / "inv.xml"))
    encoded = json.dumps(payload, sort_keys=True)
    assert json.loads(encoded) == payload
    assert payload["resolved_profile_id"] is None
    assert payload["profile_id_value"] is None
    assert payload["matched_markers"] == []
    assert payload["reason"] == "UNKNOWN_PROFILE"
    # Les outcomes techniques restent hors registry : jamais dans resolved_profile_id
    # (la raison UNKNOWN_PROFILE, elle, est une DetectionReason typée distincte).
    assert payload["resolved_profile_id"] not in UNKNOWN_OUTCOME_CODES
    # Un résultat résolu porte reason=None ; un résultat non résolu porte toujours une raison.
    resolved = _resolve(_observation(), (_profile(),), tmp_path)
    assert (resolved.resolved_profile_id is not None) == (resolved.reason is None)
    assert (result.resolved_profile_id is None) == (result.reason is not None)


def test_matched_markers_are_stable_ids_sorted_without_duplicates(tmp_path):
    markers = (
        _marker("M_Z"),
        _marker("M_A", SYNTH_PROFILE_ID_VALUE, MarkerType.PROFILE_ID),
        _marker("M_M", "urn:synthetic:test:", match_mode=MarkerMatchMode.PREFIX),
    )
    profile = _profile(detection_markers=markers, required_marker_ids=("M_Z", "M_A"), optional_marker_ids=("M_M",))
    result = _resolve(_observation(profile_id_value=SYNTH_PROFILE_ID_VALUE), (profile,), tmp_path)
    assert result.matched_markers == ("M_A", "M_M", "M_Z")
    assert len(set(result.matched_markers)) == len(result.matched_markers)
    assert SYNTH_CUSTOMIZATION not in result.matched_markers
    assert isinstance(result.matched_markers, tuple)


# ============================================================
# Protections d'entrée réutilisées et sécurité XML
# ============================================================

def test_input_protections_are_applied_on_direct_call(tmp_path, monkeypatch):
    with pytest.raises(InputError) as missing:
        detect_document(tmp_path / "absent.xml")
    assert missing.value.code == "IRR_EMPTY_FILE"
    with pytest.raises(InputError) as empty:
        detect_document(_write(tmp_path, "empty.xml", b""))
    assert empty.value.code == "IRR_EMPTY_FILE"
    with pytest.raises(InputError) as extension:
        detect_document(_write(tmp_path, "invoice.txt", ubl_invoice()))
    assert extension.value.code == "IRR_TYPE"
    monkeypatch.setattr(input_handler, "MAX_FILE_SIZE_BYTES", 64)
    with pytest.raises(InputError) as too_large:
        detect_document(_write(tmp_path, "large.xml", ubl_invoice()))
    assert too_large.value.code == "IRR_TAILLE"
    monkeypatch.undo()
    with pytest.raises(InputError) as malformed:
        detect_document(_write(tmp_path, "malformed.xml", "<Invoice><cbc:ID>1</Invoice>"))
    assert malformed.value.code == "IRR_XML_MALFORMED"
    with pytest.raises(InputError) as truncated:
        detect_document(_write(tmp_path, "truncated.xml", ubl_invoice()[:-12]))
    assert truncated.value.code == "IRR_XML_MALFORMED"
    with pytest.raises(InputError) as not_xml:
        detect_document(_write(tmp_path, "text.xml", "ceci n'est pas du XML"))
    assert not_xml.value.code == "IRR_NOT_XML"
    with pytest.raises(InputError) as utf16:
        detect_document(_write(tmp_path, "utf16.xml", ubl_invoice().encode("utf-16")))
    assert utf16.value.code == "IRR_TYPE"
    with pytest.raises(InputError) as latin1:
        detect_document(_write(tmp_path, "latin1.xml", ubl_invoice(customization="é").encode("latin-1")))
    assert latin1.value.code == "IRR_TYPE"
    with pytest.raises(InputError) as invalid_char:
        detect_document(_write(tmp_path, "nul.xml", ubl_invoice(customization="a\x00b").encode("utf-8")))
    assert invalid_char.value.code == "IRR_XML_INVALID_CHAR"
    # Aucun rejet n'est converti en résultat typé : reason ne porte jamais un code d'entrée.
    assert {reason.value for reason in DetectionReason} == {
        "UNKNOWN_PROFILE", "PROFILE_MARKERS_INSUFFICIENT", "AMBIGUOUS_PROFILE"
    }


def test_doctype_mention_in_text_or_comment_is_not_a_false_positive(tmp_path):
    content = ubl_invoice(
        customization=SYNTH_CUSTOMIZATION,
        extra=(
            "  <!-- <!DOCTYPE Invoice [ <!ENTITY x SYSTEM \"http://example.invalid\"> ]> -->\n"
            "  <cbc:Note>Mention textuelle : &lt;!DOCTYPE test&gt;</cbc:Note>"
        ),
    )
    result = detect_document(_write(tmp_path, "mention.xml", content))
    assert result.syntax is SyntaxType.UBL
    assert result.customization_id == SYNTH_CUSTOMIZATION
    assert detect_format(str(tmp_path / "mention.xml")) == FORMAT_UBL


def test_pdf_container_requires_real_header(tmp_path):
    real = detect_document(_write(tmp_path, "doc.pdf", _pdf_bytes()))
    assert real.container_format is ContainerFormat.PDF_GENERIC
    assert real.syntax is SyntaxType.UNKNOWN
    assert real.syntax_version is SyntaxVersion.UNKNOWN
    assert real.document_type is DocumentType.UNKNOWN
    assert real.customization_id is None and real.profile_id_value is None
    assert real.resolved_profile_id is None
    assert real.matched_markers == ()
    assert real.reason is DetectionReason.UNKNOWN_PROFILE
    fake = detect_document(_write(tmp_path, "fake.pdf", b"ceci n'est pas un PDF"))
    assert fake.container_format is ContainerFormat.UNKNOWN
    assert fake.resolved_profile_id is None
    # Un XML renommé .pdf n'est pas un PDF prouvé.
    renamed = detect_document(_write(tmp_path, "renamed.pdf", ubl_invoice()))
    assert renamed.container_format is ContainerFormat.UNKNOWN
    assert renamed.syntax is SyntaxType.UNKNOWN


def test_detector_has_no_network_parser_xsd_or_rule_dependencies(monkeypatch, tmp_path):
    source = Path(detector.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    forbidden = {
        "parsers", "parsers.ubl_parser", "pipeline.xsd_validator", "pipeline.rules_validator",
        "pipeline.validator", "pipeline.format_detector", "rules.business_rules", "xmlschema",
        "fitz", "socket", "urllib", "urllib.request", "requests", "http", "http.client",
    }
    assert not (imported & forbidden), imported & forbidden
    assert not any(name.startswith(("parsers", "urllib", "http")) for name in imported)
    assert "eval(" not in source and "exec(" not in source
    # Aucune connexion réseau, même face à une entité externe http : rejet avant toute résolution.
    def no_socket(*args, **kwargs):
        raise AssertionError("accès réseau interdit dans le détecteur")
    monkeypatch.setattr(socket, "socket", no_socket)
    monkeypatch.setattr(socket, "create_connection", no_socket)
    xxe = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [<!ENTITY x SYSTEM "http://169.254.169.254/latest/meta-data/">]>\n'
        f'<Invoice xmlns="{UBL_INVOICE_NAMESPACE}" xmlns:cbc="{CBC}"><cbc:CustomizationID>&x;</cbc:CustomizationID></Invoice>\n'
    )
    with pytest.raises(InputError):
        detect_document(_write(tmp_path, "xxe.xml", xxe))
    # Un schemaLocation indiqué par le document n'est jamais résolu.
    located = ubl_invoice(customization=SYNTH_CUSTOMIZATION).replace(
        f'xmlns="{UBL_INVOICE_NAMESPACE}"',
        f'xmlns="{UBL_INVOICE_NAMESPACE}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:schemaLocation="http://example.invalid/UBL-Invoice-2.1.xsd"',
    )
    assert detect_document(_write(tmp_path, "located.xml", located)).syntax is SyntaxType.UBL


def test_secure_parser_settings():
    parser = detector._secure_parser()
    assert parser.resolvers is not None
    parsed = etree.fromstring(
        f'<Invoice xmlns="{UBL_INVOICE_NAMESPACE}"/>'.encode("utf-8"), parser
    )
    assert parsed.tag == f"{{{UBL_INVOICE_NAMESPACE}}}Invoice"
    with pytest.raises(etree.XMLSyntaxError):
        etree.fromstring(b"<Invoice><cbc:ID>1</Invoice>", parser)  # aucune récupération permissive


# ============================================================
# Façade legacy : valeurs, erreurs, PDF
# ============================================================

def test_facade_legacy_values_and_namespaces_preserved():
    assert FORMAT_UBL == "UBL 2.1"
    assert FORMAT_CII == "CII D22B"
    assert FORMAT_FACTURX == "Factur-X"
    assert FORMAT_PDF_OCR == "PDF_OCR"
    assert FORMAT_UNKNOWN == "UNKNOWN"
    assert UBL_INVOICE_NAMESPACE == "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
    assert UBL_CREDITNOTE_NAMESPACE == "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
    assert CII_NAMESPACE == "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
    assert detect_format(str(FIXTURES_DIR / "valid_ubl.xml")) == FORMAT_UBL
    assert detect_format(str(FIXTURES_DIR / "creditnote_ubl.xml")) == FORMAT_UBL
    assert detect_format(str(FIXTURES_DIR / "valid_cii.xml")) == FORMAT_CII
    assert detect_format(str(FIXTURES_DIR / "unknown_format.xml")) == FORMAT_UNKNOWN


def test_facade_xml_errors_keep_format_detection_error_contract(tmp_path):
    with pytest.raises(FormatDetectionError) as malformed:
        detect_format(str(FIXTURES_DIR / "malformed.xml"))
    assert isinstance(malformed.value.__cause__, InputError)
    assert malformed.value.message.startswith("Impossible de lire le XML pour détecter le format")
    with pytest.raises(FormatDetectionError) as missing:
        detect_format(str(tmp_path / "absent.xml"))
    assert isinstance(missing.value.__cause__, InputError)
    with pytest.raises(FormatDetectionError) as extension:
        detect_format(str(_write(tmp_path, "file.txt", "x")))
    assert "non supportée" in extension.value.message
    # Un UBL au profil inconnu conserve FORMAT_UBL sans exiger de resolved_profile_id.
    path = _write(tmp_path, "unknown_profile.xml", ubl_invoice(customization="urn:x"))
    assert detect_document(path).resolved_profile_id is None
    assert detect_format(str(path)) == FORMAT_UBL


def test_facade_pdf_branch_preserved_and_typed_result_stays_generic(tmp_path):
    plain = _write(tmp_path, "plain.pdf", _pdf_bytes())
    facturx_named = _write(tmp_path, "named.pdf", _pdf_bytes("factur-x.xml"))
    other_named = _write(tmp_path, "other.pdf", _pdf_bytes("annexe.xml"))
    assert detect_format(str(plain)) == FORMAT_PDF_OCR
    assert detect_format(str(other_named)) == FORMAT_PDF_OCR
    # Heuristique legacy transitoire conservée...
    assert detect_format(str(facturx_named)) == FORMAT_FACTURX
    # ...mais jamais présentée comme qualification Factur-X typée.
    for path in (plain, facturx_named, other_named):
        typed = detect_document(path)
        assert typed.container_format is ContainerFormat.PDF_GENERIC
        assert typed.container_format not in (ContainerFormat.PDF_WITH_EMBEDDED_CII, ContainerFormat.FACTURX_PDF_A3)
        assert typed.syntax is SyntaxType.UNKNOWN
        assert typed.resolved_profile_id is None
        assert typed.resolved_profile_id != "FACTURX_CII"
    with pytest.raises(FormatDetectionError) as broken:
        detect_format(str(_write(tmp_path, "broken.pdf", b"%PDF-1.7 broken")))
    assert "Impossible d'ouvrir le PDF" in broken.value.message


def test_facade_pdf_resources_closed_on_error(tmp_path, monkeypatch):
    path = _write(tmp_path, "doc.pdf", _pdf_bytes("factur-x.xml"))
    closed = []
    real_open = fitz.open

    class _Wrapper:
        def __init__(self, doc):
            self._doc = doc

        def embfile_count(self):
            return self._doc.embfile_count()

        def embfile_info(self, index):
            raise RuntimeError("lecture de pièce jointe impossible")

        def close(self):
            closed.append(True)
            self._doc.close()

    monkeypatch.setattr(fitz, "open", lambda p: _Wrapper(real_open(p)))
    with pytest.raises(RuntimeError):
        detect_format(str(path))
    assert closed == [True]


def test_observation_rejects_inconsistent_fields():
    with pytest.raises(ValueError):
        DocumentObservation(
            container_format="XML", syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UNKNOWN,
            document_type=DocumentType.INVOICE, customization_id=None, profile_id_value=None,
        )
    with pytest.raises(ValueError):
        _observation(customization_id="urn:x", customization_id_conflict=True)
    with pytest.raises(ValueError):
        resolve_profile("not an observation")  # type: ignore[arg-type]
    assert os.path.isabs(detector._PROJECT_ROOT)
