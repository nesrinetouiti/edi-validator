"""X2 — revalidation complète du candidat par l'orchestrateur unique, rapport lié,
route réelle par profil (Guide X2-D.5)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pipeline.correction_models import CorrectionType
from tests.test_xml_corrections import (
    APPLY,
    EN_CN,
    EN_INV,
    PEP_CN,
    PEP_INV,
    derive,
    only,
    reverse_children,
    run_apply,
    validate,
)


@pytest.mark.parametrize("source, profile, document_type", [
    (EN_INV, "EN16931_CORE_UBL_INVOICE", "Invoice"),
    (PEP_INV, "PEPPOL_BIS_UBL_INVOICE", "Invoice"),
    (EN_CN, "EN16931_CORE_UBL_CREDITNOTE", "CreditNote"),
    (PEP_CN, "PEPPOL_BIS_UBL_CREDITNOTE", "CreditNote"),
], ids=["en_inv", "pep_inv", "en_cn", "pep_cn"])
def test_candidate_follows_the_full_route_of_its_profile(source, profile, document_type, tmp_path):
    doc = derive(tmp_path, source, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    before = doc.read_bytes()
    result = validate(doc, tmp_path)
    assert result.report["profile_id"] == profile and result.report["xsd_status"] == "FAILED"
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    report = run.revalidation_report
    assert (report["profile_id"], report["document_type"], report["xsd_status"]) == (profile, document_type, "PASSED")
    assert report["validation_level"] == "SEMANTIC_RULES" and report["ruleset_used"]
    assert doc.read_bytes() == before


def test_candidate_report_is_linked_to_its_original(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id], settings=APPLY)
    report = run.revalidation_report
    assert report["correction_run_id"] == run.run_id
    assert report["original_sha256"] == hashlib.sha256(doc.read_bytes()).hexdigest()
    assert report["corrected_sha256"] == run.candidate_sha256
    assert report["xml_corrige_disponible"] is True and report["fichier_corrige"] == run.candidate_ref
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["correction_run_id"] == run.run_id
    assert run.revalidation_report_ref and not Path(run.revalidation_report_ref).is_absolute()


def test_revalidation_never_forces_the_previous_profile(tmp_path):
    """Le candidat est revalidé par détection (contexte d'origine seulement s'il existait) :
    l'ancienne cible n'est jamais imposée."""
    doc = derive(tmp_path, PEP_CN, "pcn.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert run.revalidation_report["profile_id"] == "PEPPOL_BIS_UBL_CREDITNOTE"
    assert run.status == "REVALIDATED"
