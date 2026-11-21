"""X2 — correction assistée XML : propositions et application (Guide X2-G).

Les documents sont dérivés, dans un dossier temporaire, de fixtures du projet ;
chaque attendu découle de la modification apportée (écrit à la main). Le
candidat est revalidé par l'orchestrateur réel.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from lxml import etree

from config.settings import ConfigurationError, Settings
from pipeline.correction_models import (
    APPLIED_PUBLIC_KEYS,
    PROPOSAL_PUBLIC_KEYS,
    REORDER_BLOCK_WHITELIST,
    SNIPPET_NOTE,
    CorrectionConfidence,
    CorrectionType,
)
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document
from pipeline.xml_correction import CorrectionRefused, apply_corrections

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
EN_INV = MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml"
PEP_INV = MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "01_valides" / "pep_valide_processus_01.xml"
EN_CN = MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "01_valides" / "cn_en16931_valide.xml"
PEP_CN = MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "01_valides" / "cnp_valide_billing_01.xml"
CII = MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_valide_reference.xml"
AIFE = ROOT / "data" / "valid" / "ubl_valide_complet.xml"
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
      "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"}

PROPOSE = Settings(xml_correction_enabled=True)
APPLY = Settings(xml_correction_enabled=True, xml_correction_apply_enabled=True)
BULK = Settings(xml_correction_enabled=True, xml_correction_apply_enabled=True, xml_correction_bulk_apply_enabled=True)


def derive(tmp_path, source, name, edit):
    tree = etree.parse(str(source))
    edit(tree.getroot())
    path = tmp_path / name
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    return path


def reverse_children(xpath):
    def edit(root):
        node = root.find(xpath, NS)
        kids = list(node)
        for k in kids:
            node.remove(k)
        for k in reversed(kids):
            node.append(k)
    return edit


def swap_first_two(xpath):
    def edit(root):
        node = root.find(xpath, NS)
        first = list(node)[0]
        node.remove(first)
        node.insert(1, first)
    return edit


def drop(xpath):
    def edit(root):
        node = root.find(xpath, NS)
        node.getparent().remove(node)
    return edit


def insert_empty_note(xpath):
    def edit(root):
        node = root.find(xpath, NS)
        node.insert(0, etree.Element(f"{{{NS['cbc']}}}Note"))
    return edit


def validate(path, tmp_path, settings=PROPOSE, context=None):
    return validate_document(str(path), output_dir=str(tmp_path / "json"), settings=settings,
                             service_context=context)


def proposals_of(result):
    return result.trace.correction_proposals


def run_apply(result, tmp_path, ids=(), settings=APPLY, context=None, **kwargs):
    source = Path(result.trace.source_path)
    trace = result.trace
    return apply_corrections(
        source, proposals_of(result), ids, expected_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        settings=settings, xsd_path=trace.schema_resolution.xsd_path, storage_dir=tmp_path / "store",
        base_dir=tmp_path, revalidate=lambda cand, out, link: validate_document(
            str(cand), output_dir=str(out), service_context=context, correction_link=link,
            settings=settings), **kwargs)


def only(result, kind):
    found = [p for p in proposals_of(result) if p.type is kind]
    assert len(found) == 1, [p.type for p in proposals_of(result)]
    return found[0]


# ---------------------------------------------------------------------------
# 30 tests V4 de la source
# ---------------------------------------------------------------------------

def test_correction_move_tag(tmp_path):
    doc = derive(tmp_path, EN_INV, "swap.xml", swap_first_two("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    move = only(result, CorrectionType.MOVE_TAG)
    assert move.confidence is CorrectionConfidence.HIGH and move.auto_applicable and not move.destructive
    run = run_apply(result, tmp_path, [move.correction_id])
    assert run.status == "REVALIDATED" and run.revalidation_report["compliance_status"] == "COMPLIANT"
    assert run.revalidation_report["xsd_status"] == "PASSED"


def test_correction_add_tag(tmp_path):
    doc = derive(tmp_path, EN_INV, "payable.xml", drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    result = validate(doc, tmp_path)
    add = only(result, CorrectionType.ADD_TAG)
    assert add.expected == "cbc:PayableAmount" and not add.auto_applicable
    assert add.snippet is not None and "À compléter" in add.snippet and add.note == SNIPPET_NOTE
    with pytest.raises(CorrectionRefused) as exc:
        run_apply(result, tmp_path, [add.correction_id])
    assert exc.value.code == "CORRECTION_SUGGESTION_ONLY"


def test_correction_remove_tag(tmp_path):
    doc = derive(tmp_path, EN_INV, "note.xml", insert_empty_note("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    remove = only(result, CorrectionType.REMOVE_TAG)
    assert remove.destructive and remove.found == "cbc:Note"
    with pytest.raises(CorrectionRefused) as exc:
        run_apply(result, tmp_path, [remove.correction_id])
    assert exc.value.code == "DESTRUCTIVE_CONFIRMATION_REQUIRED"
    run = run_apply(result, tmp_path, [remove.correction_id], confirm_destructive=True)
    assert run.status == "REVALIDATED" and run.revalidation_report["compliance_status"] == "COMPLIANT"


def test_correction_reorder_block(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    reorder = only(result, CorrectionType.REORDER_BLOCK)
    assert "cac:LegalMonetaryTotal" in REORDER_BLOCK_WHITELIST
    run = run_apply(result, tmp_path, [reorder.correction_id])
    assert run.status == "REVALIDATED" and run.revalidation_report["compliance_status"] == "COMPLIANT"
    before = etree.parse(str(doc)).getroot().find("cac:LegalMonetaryTotal", NS)
    after = etree.parse(str(tmp_path / run.candidate_ref)).getroot().find("cac:LegalMonetaryTotal", NS)
    assert sorted((c.tag, c.text, dict(c.attrib)) for c in before) == sorted((c.tag, c.text, dict(c.attrib)) for c in after)


def test_correction_fallback_manual(tmp_path):
    def bad_value(root):
        root.find("cac:LegalMonetaryTotal/cbc:PayableAmount", NS).text = "abc"
    result = validate(derive(tmp_path, EN_INV, "value.xml", bad_value), tmp_path)
    fallback = only(result, CorrectionType.FALLBACK_MANUAL_REVIEW)
    assert fallback.confidence is CorrectionConfidence.FALLBACK and not fallback.auto_applicable
    assert fallback.snippet is None and fallback.note is None


def test_no_correction_when_confidence_low(tmp_path):
    result = validate(derive(tmp_path, EN_INV, "root.xml", drop("cbc:IssueDate")), tmp_path)
    hint = only(result, CorrectionType.ROOT_STRUCTURE_HINT)
    assert hint.confidence is CorrectionConfidence.LOW and not hint.auto_applicable
    with pytest.raises(CorrectionRefused) as exc:
        run_apply(result, tmp_path, [hint.correction_id])
    assert exc.value.code == "CORRECTION_SUGGESTION_ONLY"


def test_no_correction_when_profile_unknown(tmp_path):
    result = validate(ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml", tmp_path)
    assert result.report["processing_status"] == "UNKNOWN_PROFILE"
    assert proposals_of(result) == () and result.report["corrections_proposees"] == []


def test_no_correction_when_expected_found_ambiguous(tmp_path):
    from types import SimpleNamespace
    from pipeline.xml_correction import CorrectionContext, propose_corrections
    doc = derive(tmp_path, EN_INV, "swap.xml", swap_first_two("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    t = result.trace
    ambiguous = SimpleNamespace(code="IRR_SYNTAX", path="/Invoice/cac:LegalMonetaryTotal",
                                categorie_xsd="XSD_WRONG_ORDER", found_tag=None, expected_tag=None)
    context = CorrectionContext(t.profile_id, "Invoice", "UBL", t.xsd_used, t.schema_resolution.xsd_path,
                                t.schema_resolution.schema_ref)
    (proposal,) = propose_corrections(doc, [ambiguous], context)
    assert proposal.type is CorrectionType.FALLBACK_MANUAL_REVIEW and not proposal.auto_applicable


def test_original_file_not_modified(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    before = doc.read_bytes()
    result = validate(doc, tmp_path)
    run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert doc.read_bytes() == before


def test_corrected_file_created_separately(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    candidate = tmp_path / run.candidate_ref
    assert candidate.is_file() and candidate.resolve() != doc.resolve()
    assert run.candidate_sha256 == hashlib.sha256(candidate.read_bytes()).hexdigest()
    assert run.candidate_sha256 != hashlib.sha256(doc.read_bytes()).hexdigest()


def test_xxe_disabled(tmp_path):
    from pipeline.xml_correction import _secure_parse
    hostile = tmp_path / "xxe.xml"
    hostile.write_text('<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x SYSTEM "file:///c:/windows/win.ini">]><a>&x;</a>',
                       encoding="utf-8")
    with pytest.raises(CorrectionRefused) as exc:
        _secure_parse(hostile)
    assert exc.value.code == "DOCTYPE_REFUSED"


def test_no_silent_deletion(tmp_path):
    def note_with_text(root):
        node = root.find("cac:LegalMonetaryTotal", NS)
        note = etree.Element(f"{{{NS['cbc']}}}Note")
        note.text = "donnée métier"
        node.insert(0, note)
    result = validate(derive(tmp_path, EN_INV, "note_text.xml", note_with_text), tmp_path)
    assert not any(p.type is CorrectionType.REMOVE_TAG for p in proposals_of(result))
    assert only(result, CorrectionType.FALLBACK_MANUAL_REVIEW)


def test_namespaces_preserved(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert etree.parse(str(tmp_path / run.candidate_ref)).getroot().nsmap == etree.parse(str(doc)).getroot().nsmap


def test_utf8_preserved(tmp_path):
    def accented(root):
        reverse_children("cac:LegalMonetaryTotal")(root)
        note = root.find("cbc:Note", NS)
        if note is None:
            note = etree.Element(f"{{{NS['cbc']}}}Note")
            root.find("cbc:InvoiceTypeCode", NS).addnext(note)
        note.text = "Prestation réalisée à Évry — œuvre « spéciale » ’"
    result = validate(derive(tmp_path, EN_INV, "utf8.xml", accented), tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    raw = (tmp_path / run.candidate_ref).read_bytes()
    assert raw.startswith(b"<?xml version='1.0' encoding='UTF-8'?>")
    assert "Prestation réalisée à Évry — œuvre « spéciale » ’" in raw.decode("utf-8")


def _swap_supplier_party(root):
    party = root.find("cac:AccountingSupplierParty/cac:Party", NS)
    kids = list(party)
    first, second = kids[0], kids[1]
    party.remove(first)
    second.addnext(first)


def test_aife_correction_on_aife(tmp_path):
    doc = derive(tmp_path, AIFE, "aife.xml", _swap_supplier_party)
    result = validate(doc, tmp_path, context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert result.report["profile_id"] == "AIFE_BASE_UBL_INVOICE"
    move = [p for p in proposals_of(result) if p.auto_applicable][0]
    assert move.profile_id == "AIFE_BASE_UBL_INVOICE" and move.xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    run = run_apply(result, tmp_path, [move.correction_id], context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert run.status == "REVALIDATED" and run.revalidation_report["profile_id"] == "AIFE_BASE_UBL_INVOICE"


def test_peppol_correction_on_peppol(tmp_path):
    doc = derive(tmp_path, PEP_INV, "pep.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    reorder = only(result, CorrectionType.REORDER_BLOCK)
    assert reorder.profile_id == "PEPPOL_BIS_UBL_INVOICE" and reorder.xsd_used == "UBL-Invoice-2.1.xsd"
    run = run_apply(result, tmp_path, [reorder.correction_id])
    assert run.status == "REVALIDATED" and run.revalidation_report["profile_id"] == "PEPPOL_BIS_UBL_INVOICE"


def test_no_aife_correction_on_peppol(tmp_path):
    doc = derive(tmp_path, PEP_INV, "pep.xml", reverse_children("cac:LegalMonetaryTotal"))
    for proposal in proposals_of(validate(doc, tmp_path)):
        assert proposal.profile_id == "PEPPOL_BIS_UBL_INVOICE"
        assert "F1BASE" not in (proposal.xsd_used or "") and "AIFE" not in proposal.message


def test_no_invoice_correction_on_creditnote(tmp_path):
    doc = derive(tmp_path, EN_CN, "cn.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    for proposal in proposals_of(result):
        assert proposal.document_type == "CreditNote" and proposal.xsd_used == "UBL-CreditNote-2.1.xsd"
        assert "Invoice" not in proposal.path and "facture" not in proposal.message
        assert proposal.snippet is None  # la note obligatoire parle de facture : pas d'extrait
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert run.revalidation_report["document_type"] == "CreditNote" and run.status == "REVALIDATED"


def test_no_ubl_correction_on_cii(tmp_path):
    def broken(root):
        node = root.find(".//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation", NS)
        kids = list(node)
        for k in kids:
            node.remove(k)
        for k in reversed(kids):
            node.append(k)
    from profiles.resolution_context import ValidationTargetContext
    # Un CII dont la structure échoue n'est pas choisi par compatibilité (A4) : cible explicite.
    result = validate(derive(tmp_path, CII, "cii.xml", broken), tmp_path,
                      context=ValidationTargetContext(profile_id="CII_D16B_INVOICE"))
    assert result.report["xsd_status"] == "FAILED"
    assert proposals_of(result) and all(p.type is CorrectionType.FALLBACK_MANUAL_REVIEW for p in proposals_of(result))

    def swapped(root):  # déplacement unique : réparable en UBL, jamais proposé en CII
        node = root.find(".//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation", NS)
        first = list(node)[0]
        node.remove(first)
        node.insert(1, first)
    result = validate(derive(tmp_path, CII, "cii_swap.xml", swapped), tmp_path,
                      context=ValidationTargetContext(profile_id="CII_D16B_INVOICE"))
    assert result.report["xsd_status"] == "FAILED"
    assert all(p.type is CorrectionType.FALLBACK_MANUAL_REVIEW and not p.auto_applicable
               for p in proposals_of(result))


def test_corrections_proposees_present(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    report = validate(doc, tmp_path).report
    assert [p["type"] for p in report["corrections_proposees"]] == ["REORDER_BLOCK"]
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["corrections_proposees"] == report["corrections_proposees"]


def test_corrections_appliquees_present(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    assert result.report["corrections_appliquees"] == []
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    (applied,) = run.applied
    assert applied.to_public_dict()["revalidation_status"] == "REVALIDATED"
    manifest = json.loads((tmp_path / "store" / run.run_id / "run.json").read_text(encoding="utf-8"))
    assert manifest["corrections_appliquees"] == [applied.to_public_dict()]


def test_xml_corrige_disponible_flag(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    assert validate(doc, tmp_path).report["xml_corrige_disponible"] is False
    assert "xml_corrige_disponible" not in validate(doc, tmp_path, Settings()).report


def test_fichier_corrige_path(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    assert result.report["fichier_corrige"] is None
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert not Path(run.candidate_ref).is_absolute() and ":" not in run.candidate_ref
    assert run.candidate_ref.startswith("store/") and run.candidate_ref.endswith(".corrige.xml")


def test_correction_contains_profile_and_schema(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    for public in validate(doc, tmp_path).report["corrections_proposees"]:
        assert public["profile_id"] == "EN16931_CORE_UBL_INVOICE" and public["xsd_used"] == "UBL-Invoice-2.1.xsd"
        assert public["document_type"] == "Invoice" and public["syntax"] == "UBL"
        assert public["ruleset_used"] == []
        assert "schema_ref" not in public and "schema_used" not in public and "profil" not in public


def test_ui_corrections_section(tmp_path):
    from pipeline.xml_correction import correction_presentation
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    view = correction_presentation(validate(doc, tmp_path).report, APPLY)
    assert view["titre"] == "Corrections proposées"
    assert view["actions"] == ["Voir extrait XML", "Appliquer cette correction",
                               "Appliquer toutes les corrections sûres", "Télécharger XML corrigé",
                               "Ignorer les corrections"]


def test_ui_download_button(tmp_path):
    from pipeline.xml_correction import correction_presentation
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    assert correction_presentation(result.report, APPLY)["telechargement_disponible"] is False
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    view = correction_presentation(run.revalidation_report, APPLY, run=run)
    assert view["telechargement_disponible"] is True and view["fichier_corrige"] == run.candidate_ref


def test_ui_xml_snippet(tmp_path):
    from pipeline.xml_correction import correction_presentation
    doc = derive(tmp_path, EN_INV, "payable.xml", drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    (card,) = correction_presentation(validate(doc, tmp_path).report, APPLY)["propositions"]
    assert card["extrait_xml"].startswith("<!-- Extrait indicatif") and card["note"] == SNIPPET_NOTE
    assert card["applicable"] is False


def test_ui_confidence_badge(tmp_path):
    from pipeline.xml_correction import correction_presentation
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    (card,) = correction_presentation(validate(doc, tmp_path).report, APPLY)["propositions"]
    assert card["confiance"] == "haute"


def test_ui_profile_badge(tmp_path):
    from pipeline.xml_correction import correction_presentation
    doc = derive(tmp_path, PEP_CN, "pcn.xml", reverse_children("cac:LegalMonetaryTotal"))
    view = correction_presentation(validate(doc, tmp_path).report, APPLY)
    assert view["contexte"] == {"profile_id": "PEPPOL_BIS_UBL_CREDITNOTE", "document_type": "CreditNote",
                                "syntax": "UBL", "xsd_used": "UBL-CreditNote-2.1.xsd", "ruleset_used": []}


# ---------------------------------------------------------------------------
# Contrats M5–M7 (indicateurs et sérialiseurs)
# ---------------------------------------------------------------------------

def test_xml_correction_master_off_hides_x2_contract(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path, Settings())
    for key in ("corrections_proposees", "corrections_appliquees", "xml_corrige_disponible", "fichier_corrige"):
        assert key not in result.report
    assert result.trace.correction_proposals is None


def test_xml_correction_apply_requires_master():
    with pytest.raises(ConfigurationError) as exc:
        Settings(xml_correction_apply_enabled=True)
    assert exc.value.key == "xml_correction_apply_enabled"


def test_xml_correction_bulk_requires_apply():
    with pytest.raises(ConfigurationError) as exc:
        Settings(xml_correction_enabled=True, xml_correction_bulk_apply_enabled=True)
    assert exc.value.key == "xml_correction_bulk_apply_enabled"


def test_correction_proposal_public_keys_exact(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    for proposal in proposals_of(validate(doc, tmp_path)):
        assert tuple(proposal.to_public_dict()) == PROPOSAL_PUBLIC_KEYS


def test_correction_proposal_confidence_is_localized(tmp_path):
    seen = set()
    for edit in (reverse_children("cac:LegalMonetaryTotal"), drop("cbc:IssueDate"),
                 drop("cac:LegalMonetaryTotal/cbc:PayableAmount")):
        doc = derive(tmp_path, EN_INV, "c.xml", edit)
        seen |= {p["confiance"] for p in validate(doc, tmp_path).report["corrections_proposees"]}
    assert seen <= {"haute", "moyenne", "faible", "fallback"} and {"haute", "moyenne", "faible"} <= seen


def test_correction_proposal_note_matches_snippet(tmp_path):
    for edit in (reverse_children("cac:LegalMonetaryTotal"), drop("cac:LegalMonetaryTotal/cbc:PayableAmount")):
        for p in validate(derive(tmp_path, EN_INV, "c.xml", edit), tmp_path).report["corrections_proposees"]:
            assert p["note"] == (SNIPPET_NOTE if p["extrait_xml"] is not None else None)


def test_applied_correction_public_keys_exact(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    (applied,) = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id]).applied
    assert tuple(applied.to_public_dict()) == APPLIED_PUBLIC_KEYS


def test_applied_correction_references_are_relative(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    (applied,) = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id]).applied
    public = applied.to_public_dict()
    for key in ("fichier_original", "fichier_corrige", "revalidation_report_ref"):
        assert public[key] and not Path(public[key]).is_absolute() and ":" not in public[key], key
    assert str(tmp_path) not in json.dumps(public)


def test_applied_correction_links_original_proposal(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    (applied,) = run_apply(result, tmp_path, [proposal.correction_id]).applied
    assert applied.correction_id == proposal.correction_id and applied.type is proposal.type
    assert applied.source_sha256 == proposal.preconditions[0].source_sha256
