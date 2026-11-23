"""X2 — sécurité et clôture : préconditions, idempotence, conflits, destructif,
journal anonymisé, rétention, concurrence (Guide X2-G, 14 tests conservés)."""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from lxml import etree

from pipeline.correction_models import CorrectionType
from pipeline.validator import validate_document
from pipeline.xml_correction import CorrectionRefused, apply_corrections, purge_expired_runs
from tests.test_xml_corrections import (
    APPLY,
    BULK,
    EN_INV,
    NS,
    derive,
    drop,
    insert_empty_note,
    only,
    proposals_of,
    reverse_children,
    run_apply,
    swap_first_two,
    validate,
)


def _two_blocks(root):
    reverse_children("cac:LegalMonetaryTotal")(root)
    swap_first_two("cac:AccountingSupplierParty/cac:Party")(root)


def test_correction_precondition_rejects_changed_source(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    sha = hashlib.sha256(doc.read_bytes()).hexdigest()
    doc.write_bytes(doc.read_bytes().replace(b"</Invoice>", b"<!-- modifie -->\n</Invoice>"))
    with pytest.raises(CorrectionRefused) as exc:
        apply_corrections(doc, proposals_of(result), [proposal.correction_id], expected_source_sha256=sha,
                          settings=APPLY, xsd_path=result.trace.schema_resolution.xsd_path,
                          storage_dir=tmp_path / "store", base_dir=tmp_path,
                          revalidate=lambda c, o, link=None: validate_document(str(c), output_dir=str(o)))
    assert exc.value.code == "SOURCE_CHANGED"
    assert not (tmp_path / "store").exists() or not list((tmp_path / "store").glob("run-*"))


def test_correction_is_idempotent(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    again = validate(doc, tmp_path)
    assert only(again, CorrectionType.REORDER_BLOCK).correction_id == proposal.correction_id  # empreinte stable
    run_apply(result, tmp_path, [proposal.correction_id])
    with pytest.raises(CorrectionRefused) as exc:
        run_apply(result, tmp_path, [proposal.correction_id])
    assert exc.value.code == "CORRECTION_ALREADY_APPLIED"
    assert len(list((tmp_path / "store").glob("run-*"))) == 1


def test_correction_conflict_blocks_bulk_apply(tmp_path):
    def nested(root):
        # Deux propositions sur le même bloc : l'une d'ordre, l'autre de suppression.
        reverse_children("cac:LegalMonetaryTotal")(root)
    doc = derive(tmp_path, EN_INV, "nested.xml", nested)
    result = validate(doc, tmp_path)
    proposals = list(proposals_of(result))
    # Construire un conflit réel : même bloc réclamé deux fois (copie de la proposition sur un autre id).
    from dataclasses import replace
    twin = replace(proposals[0], correction_id=proposals[0].correction_id + "-b")
    from pipeline.xml_correction import _with_conflicts
    conflicting = _with_conflicts((proposals[0], twin))
    assert all(p.conflicts_with for p in conflicting)
    source = Path(result.trace.source_path)
    with pytest.raises(CorrectionRefused) as exc:
        apply_corrections(source, conflicting, (), bulk=True,
                          expected_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                          settings=BULK, xsd_path=result.trace.schema_resolution.xsd_path,
                          storage_dir=tmp_path / "store", base_dir=tmp_path,
                          revalidate=lambda c, o, link=None: validate_document(str(c), output_dir=str(o)))
    assert exc.value.code == "CORRECTION_CONFLICT"


def test_remove_tag_never_bulk_applied(tmp_path):
    doc = derive(tmp_path, EN_INV, "note.xml", insert_empty_note("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    remove = only(result, CorrectionType.REMOVE_TAG)
    assert not remove.bulk_eligible
    with pytest.raises(CorrectionRefused) as exc:
        run_apply(result, tmp_path, (), settings=BULK, bulk=True)
    assert exc.value.code == "NO_SAFE_CORRECTION"


def test_unknown_add_value_is_suggestion_only(tmp_path):
    doc = derive(tmp_path, EN_INV, "payable.xml", drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    result = validate(doc, tmp_path)
    add = only(result, CorrectionType.ADD_TAG)
    assert not add.auto_applicable and not add.bulk_eligible
    for kwargs in ({"ids": [add.correction_id]}, {"ids": (), "settings": BULK, "bulk": True}):
        with pytest.raises(CorrectionRefused):
            run_apply(result, tmp_path, **kwargs)
    assert not (tmp_path / "store").exists() or not list((tmp_path / "store").glob("run-*"))


def test_corrected_xml_is_fully_revalidated(tmp_path, monkeypatch):
    import pipeline.validator as validator
    calls = []
    real_xsd = validator.validate_xsd

    def spy(*args, **kwargs):
        calls.append(args[0])
        return real_xsd(*args, **kwargs)
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    monkeypatch.setattr(validator, "validate_xsd", spy)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert calls and calls[-1].endswith(".corrige.xml")
    report = run.revalidation_report
    assert report["ruleset_used"] == ["EN16931_CORE_INVOICE"] and report["validation_level"] == "SEMANTIC_RULES"


def test_revalidation_profile_divergence_requires_manual_review(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    source = Path(result.trace.source_path)

    class Divergent:
        def __init__(self, report):
            self.report = report

    def revalidate(candidate, out, link=None):
        real = validate_document(str(candidate), output_dir=str(out))
        return Divergent(dict(real.report, profile_id="PEPPOL_BIS_UBL_INVOICE"))
    run = apply_corrections(source, proposals_of(result), [proposal.correction_id],
                            expected_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                            settings=APPLY, xsd_path=result.trace.schema_resolution.xsd_path,
                            storage_dir=tmp_path / "store", base_dir=tmp_path, revalidate=revalidate)
    assert run.status == "MANUAL_REVIEW_REQUIRED"
    assert all(a.revalidation_status == "MANUAL_REVIEW_REQUIRED" for a in run.applied)


def test_original_report_is_not_mutated(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    snapshot = json.dumps(result.report, sort_keys=True, ensure_ascii=False)
    written = Path(result.report["_filepath"]).read_bytes()
    run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert json.dumps(result.report, sort_keys=True, ensure_ascii=False) == snapshot
    assert Path(result.report["_filepath"]).read_bytes() == written
    assert result.report["compliance_status"] == "NON_COMPLIANT"


def test_candidate_generation_does_not_set_compliant(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id],
                    )
    # Seul le nouveau rapport constate la conformité ; l'exécution ne la porte pas elle-même.
    assert "compliance_status" not in run.to_public_dict()
    assert run.revalidation_report["compliance_status"] == "COMPLIANT"
    assert result.report["compliance_status"] == "NON_COMPLIANT"


def test_failed_candidate_is_marked_revalidation_failed(tmp_path):
    def two_errors(root):
        reverse_children("cac:LegalMonetaryTotal")(root)
        root.find("cbc:IssueDate", NS).text = "pas une date"
    doc = derive(tmp_path, EN_INV, "fail.xml", two_errors)
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    assert run.status == "REVALIDATION_FAILED" and run.revalidation_report["xsd_status"] == "FAILED"
    assert (tmp_path / run.candidate_ref).is_file()  # conservé pour audit selon la rétention
    manifest = json.loads((tmp_path / "store" / run.run_id / "run.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "REVALIDATION_FAILED"


def test_public_output_ref_is_relative(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    public = json.dumps(run.to_public_dict(), ensure_ascii=False)
    assert str(tmp_path) not in public and "C:" not in public and "\\" not in public


def test_correction_log_redacts_business_content(tmp_path, caplog):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    amounts = [n.text for n in etree.parse(str(doc)).getroot().find("cac:LegalMonetaryTotal", NS)]
    with caplog.at_level(logging.INFO, logger="edi.corrections"):
        run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    records = [r for r in caplog.records if r.name == "edi.corrections"]
    assert records
    for record in records:
        text = record.getMessage() + json.dumps(getattr(record, "edi_event", {}), ensure_ascii=False)
        assert run.run_id in text
        for value in amounts:
            assert value not in text
        assert "<" not in text and str(tmp_path) not in text


def test_corrected_xml_retention_policy(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    run = run_apply(result, tmp_path, [only(result, CorrectionType.REORDER_BLOCK).correction_id])
    store = tmp_path / "store"
    assert purge_expired_runs(store, retention_days=7) == []
    later = datetime.now(timezone.utc) + timedelta(days=8)
    assert purge_expired_runs(store, retention_days=7, now=later) == [run.run_id]
    assert not (store / run.run_id).exists()
    assert doc.is_file() and (store / "journal.json").is_file()  # originaux et journal conservés
    with pytest.raises(ValueError):
        purge_expired_runs(store, retention_days=-1)


def test_concurrent_correction_on_same_source_is_controlled(tmp_path):
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    gate, outcomes = threading.Event(), []
    source = Path(result.trace.source_path)
    sha = hashlib.sha256(source.read_bytes()).hexdigest()

    def slow_revalidate(candidate, out, link=None):
        gate.wait(timeout=10)
        return validate_document(str(candidate), output_dir=str(out))

    def worker(revalidate):
        try:
            outcomes.append(apply_corrections(
                source, proposals_of(result), [proposal.correction_id], expected_source_sha256=sha,
                settings=APPLY, xsd_path=result.trace.schema_resolution.xsd_path,
                storage_dir=tmp_path / "store", base_dir=tmp_path, revalidate=revalidate).status)
        except CorrectionRefused as exc:
            outcomes.append(exc.code)
    first = threading.Thread(target=worker, args=(slow_revalidate,))
    first.start()
    for _ in range(200):
        if (tmp_path / "store" / "locks").exists() and list((tmp_path / "store" / "locks").iterdir()):
            break
        threading.Event().wait(0.01)
    worker(lambda c, o, link=None: validate_document(str(c), output_dir=str(o)))
    gate.set()
    first.join(timeout=30)
    assert sorted(outcomes) == ["CONCURRENT_CORRECTION", "REVALIDATED"]
    assert not list((tmp_path / "store" / "locks").iterdir())


def test_stale_block_fingerprint_is_refused(tmp_path):
    """Seconde barrière : même fichier, mais proposition dont l'empreinte du bloc ne
    correspond plus (bloc modifié depuis la proposition) : refus, rien n'est écrit."""
    from dataclasses import replace
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    stale = replace(proposal, preconditions=(replace(proposal.preconditions[0], expected_node_fingerprint="0" * 64),))
    source = Path(result.trace.source_path)
    with pytest.raises(CorrectionRefused) as exc:
        apply_corrections(source, (stale,), [stale.correction_id],
                          expected_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                          settings=APPLY, xsd_path=result.trace.schema_resolution.xsd_path,
                          storage_dir=tmp_path / "store", base_dir=tmp_path,
                          revalidate=lambda c, o, link=None: validate_document(str(c), output_dir=str(o)))
    assert exc.value.code == "CORRECTION_STALE"
    assert not list((tmp_path / "store").glob("run-*"))


def test_destructive_proposal_is_never_bulk_eligible_whatever_its_type(tmp_path):
    from dataclasses import replace
    doc = derive(tmp_path, EN_INV, "swap.xml", swap_first_two("cac:LegalMonetaryTotal"))
    move = only(validate(doc, tmp_path), CorrectionType.MOVE_TAG)
    assert move.bulk_eligible
    assert not replace(move, destructive=True).bulk_eligible


def test_in_process_guard_refuses_a_second_concurrent_run(tmp_path):
    import pipeline.xml_correction as xc
    doc = derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal"))
    result = validate(doc, tmp_path)
    proposal = only(result, CorrectionType.REORDER_BLOCK)
    sha = hashlib.sha256(Path(result.trace.source_path).read_bytes()).hexdigest()
    # Mission sécurité 2026-11-22 : le garde est indexé par (stockage, original) et non plus par l'original seul
    # (avant : `xc._IN_PROGRESS.add(sha)`) ; le comportement dans un même stockage est inchangé.
    key = xc._progress_key(tmp_path / "store", sha)
    xc._IN_PROGRESS.add(key)  # exécution concurrente simulée dans le même processus et le même stockage
    try:
        with pytest.raises(CorrectionRefused) as exc:
            run_apply(result, tmp_path, [proposal.correction_id])
        assert exc.value.code == "CONCURRENT_CORRECTION"
    finally:
        xc._IN_PROGRESS.discard(key)
