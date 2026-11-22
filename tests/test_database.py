"""R23 — persistance SQLite des rapports : migrations, transactions, intégrité, historique."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

import pytest

import database.repository as repository_module
from database.db import (
    DatabaseError,
    available_migrations,
    backup_database,
    connect,
    current_version,
    init_db,
    restore_database,
)
from database.repository import VOLATILE_PATHS, ReportRepository, canonical_json, report_sha256
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
VALID_CN = MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "01_valides" / "cnp_valide_billing_01.xml"
INVALID = sorted((MANUAL / "EN16931_CORE_UBL_INVOICE" / "03_multi_erreurs").glob("*.xml"))[0]
AIFE = ROOT / "data" / "valid" / "ubl_valide_complet.xml"
SHA_A, SHA_B = "a" * 64, "b" * 64


def _report(path, tmp_path, context=None):
    return validate_document(str(path), output_dir=str(tmp_path / "json"), service_context=context).report


@pytest.fixture
def repo(tmp_path):
    return ReportRepository(tmp_path / "edi.sqlite3")


def test_migration_fresh(tmp_path):
    db = tmp_path / "fresh.sqlite3"
    # Migration 002 (sessions anonymes, mission sécurité du 2026-11-22) : schéma version 2 (avant : 1).
    assert init_db(db) == len(available_migrations()) == 2
    assert init_db(db) == 2  # idempotent
    with closing(connect(db)) as c:
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"schema_version", "validations", "reports", "errors", "anomaly_results", "sessions"} <= tables
        assert not any("ocr" in t for t in tables)
        assert [tuple(r) for r in c.execute("SELECT version, name FROM schema_version")] == [(1, "initial"), (2, "anonymous_sessions")]


def test_migration_failure_rolls_back(tmp_path, monkeypatch):
    broken = tmp_path / "migrations"
    broken.mkdir()
    (broken / "001_initial.sql").write_text("CREATE TABLE ok_table (id INTEGER);\nCREATE TABLE broken (;\n",
                                            encoding="utf-8")
    monkeypatch.setattr("database.db.MIGRATIONS_DIR", broken)
    db = tmp_path / "broken.sqlite3"
    with pytest.raises(DatabaseError) as exc:
        init_db(db)
    assert exc.value.code == "DB_MIGRATION_FAILED"
    with closing(connect(db)) as c:
        assert current_version(c) == 0
        assert c.execute("SELECT name FROM sqlite_master WHERE name='ok_table'").fetchone() is None


def test_down_migration_restores_empty_schema(tmp_path):
    db = tmp_path / "down.sqlite3"
    init_db(db)
    with closing(connect(db)) as c:
        for name in ("002_anonymous_sessions.down.sql", "001_initial.down.sql"):  # ordre inverse des migrations
            c.executescript((ROOT / "database" / "migrations" / name).read_text(encoding="utf-8"))
        assert current_version(c) == 0
        assert c.execute("SELECT name FROM sqlite_master WHERE name='reports'").fetchone() is None
    assert init_db(db) == 2


def test_fk(repo, tmp_path):
    with closing(connect(repo.db_path)) as c:
        assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("INSERT INTO reports (id, validation_id, created_at, report_version, report_sha256,"
                      " report_json) VALUES ('r', 'inconnue', 'now', 'v', ?, '{}')", (SHA_A,))
    with pytest.raises(DatabaseError) as exc:
        repo.save_validation(_report(VALID_CN, tmp_path), source_filename="x.xml", source_sha256=SHA_A,
                             parent_validation_id="inexistant")
    assert exc.value.code == "DB_PARENT_NOT_FOUND"


def test_indexes(repo):
    with closing(connect(repo.db_path)) as c:
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        assert {"idx_reports_profile", "idx_reports_compliance", "idx_reports_created",
                "idx_validations_family", "idx_errors_report"} <= names
        plan = " ".join(str(tuple(r)) for r in c.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM reports WHERE profile_id = ?", ("X",)))
        assert "idx_reports_profile" in plan
        plan = " ".join(str(tuple(r)) for r in c.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM validations WHERE family_id = ?", ("X",)))
        assert "idx_validations_family" in plan


def test_roundtrip_report(repo, tmp_path):
    for path, context in ((VALID_CN, None), (INVALID, None), (AIFE, LEGACY_AIFE_BASE_INVOICE_SERVICE)):
        report = _report(path, tmp_path, context)
        saved = repo.save_validation(report, source_filename=str(path), source_sha256=SHA_A)
        stored = repo.get_report(saved.report_id)
        assert stored == {k: v for k, v in report.items() if k != "_filepath"}
        assert saved.report_sha256 == report_sha256(report)
        validation = repo.get_validation(saved.report_id)
        assert validation["source_filename"] == path.name  # aucun chemin complet conservé
        with closing(connect(repo.db_path)) as c:
            n = c.execute("SELECT COUNT(*) FROM errors WHERE report_id = ?", (saved.report_id,)).fetchone()[0]
        assert n == len(report["erreurs"])
    assert repo.get_report("inconnu") is None


def test_report_hash_mismatch_is_detected(repo, tmp_path):
    saved = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A)
    with closing(connect(repo.db_path)) as c:
        c.execute("UPDATE reports SET report_json = replace(report_json, 'ACCEPTEE', 'REJETEE') WHERE id = ?",
                  (saved.report_id,))
    with pytest.raises(DatabaseError) as exc:
        repo.get_report(saved.report_id)
    assert exc.value.code == "DB_REPORT_HASH_MISMATCH"


def test_transaction_rollback(repo, tmp_path, monkeypatch):
    report = _report(INVALID, tmp_path)
    assert report["erreurs"]
    real_connect = repository_module.connect

    class FailingConnection:
        def __init__(self, inner):
            self.inner = inner

        def execute(self, sql, *params):
            if sql.startswith("INSERT INTO errors"):
                raise sqlite3.OperationalError("disque plein simulé")
            return self.inner.execute(sql, *params)

        def close(self):
            self.inner.close()
    monkeypatch.setattr(repository_module, "connect", lambda p: FailingConnection(real_connect(p)))
    with pytest.raises(DatabaseError) as exc:
        repo.save_validation(report, source_filename="a.xml", source_sha256=SHA_A)
    assert exc.value.code == "DB_WRITE_FAILED"
    monkeypatch.setattr(repository_module, "connect", real_connect)
    with closing(connect(repo.db_path)) as c:
        for table in ("validations", "reports", "errors", "anomaly_results"):
            assert c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table


def test_single_ai_result_per_report(repo, tmp_path):
    anomaly = {"available": True, "score": -0.02, "is_suspect": True, "model_version": "m1",
               "final_severity": "REVIEW"}
    saved = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A,
                                 anomaly=anomaly)
    assert repo.get_anomaly(saved.report_id)["final_severity"] == "REVIEW"
    with closing(connect(repo.db_path)) as c, pytest.raises(sqlite3.IntegrityError):
        c.execute("INSERT INTO anomaly_results (report_id, available) VALUES (?, 0)", (saved.report_id,))


def test_pagination(repo, tmp_path):
    report = _report(VALID_CN, tmp_path)
    for i in range(7):
        repo.save_validation(report, source_filename=f"f{i}.xml", source_sha256=SHA_A)
    first, last = repo.list_invoices(page=1, size=3), repo.list_invoices(page=3, size=3)
    assert (first.total, first.pages, len(first.items), len(last.items)) == (7, 3, 3, 1)
    seen = {i.report_id for p in (1, 2, 3) for i in repo.list_invoices(page=p, size=3).items}
    assert len(seen) == 7
    assert repo.list_invoices(page=5, size=3).items == ()
    for page, size in ((0, 10), (1, 0), (1, 101), ("1", 10)):
        with pytest.raises(DatabaseError) as exc:
            repo.list_invoices(page=page, size=size)
        assert exc.value.code == "DB_PAGINATION_INVALID"
    public = first.to_public_dict()
    assert set(public) == {"items", "page", "size", "total", "pages"}


def test_filters_are_parameterised(repo, tmp_path):
    repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A)
    repo.save_validation(_report(INVALID, tmp_path), source_filename="b.xml", source_sha256=SHA_B)
    assert repo.list_invoices(profile_id="PEPPOL_BIS_UBL_CREDITNOTE").total == 1
    assert repo.list_invoices(compliance_status="NON_COMPLIANT").total == 1
    assert repo.list_invoices(profile_id="x' OR '1'='1").total == 0
    assert repo.list_invoices().total == 2


def test_compare_reports_reads_persisted_reports_only(repo, tmp_path, monkeypatch):
    left = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A)
    right = repo.save_validation(_report(INVALID, tmp_path), source_filename="b.xml", source_sha256=SHA_B)
    import pipeline.validator as validator

    def forbidden(*_a, **_k):
        raise AssertionError("la comparaison ne revalide pas")
    monkeypatch.setattr(validator, "validate_document", forbidden)
    result = repo.compare_reports(left.report_id, right.report_id)
    assert not result.equal
    categories = {d.category for d in result.differences}
    assert {"PROFILE", "STATUS", "ERROR"} <= categories
    assert all(not d.path.startswith(VOLATILE_PATHS) for d in result.differences)
    same = repo.compare_reports(left.report_id, left.report_id)
    assert same.equal and same.summary["total"] == 0
    with pytest.raises(DatabaseError):
        repo.compare_reports(left.report_id, "inconnu")


def test_correction_lineage_keeps_original_immutable(repo, tmp_path):
    original_report = _report(INVALID, tmp_path)
    original = repo.save_validation(original_report, source_filename="o.xml", source_sha256=SHA_A)
    before = repo.get_report(original.report_id)
    candidate = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="c.xml", source_sha256=SHA_B,
                                     parent_validation_id=original.validation_id, correction_run_id="run-1")
    assert candidate.family_id == original.family_id == SHA_A
    assert repo.get_report(original.report_id) == before
    members = repo.family_members(SHA_A)
    assert [m["relation"] for m in members] == ["ORIGINAL", "CORRECTION_CANDIDATE"]
    assert members[1]["parent_validation_id"] == original.validation_id


def test_concurrent_read(repo, tmp_path):
    saved = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A)
    expected = repo.get_report(saved.report_id)
    results, errors = [], []

    def reader():
        try:
            for _ in range(20):
                results.append(repo.get_report(saved.report_id) == expected)
        except Exception as exc:  # pragma: no cover - remonté par l'assertion
            errors.append(exc)

    def writer():
        try:
            for i in range(10):
                repo.save_validation(expected, source_filename=f"w{i}.xml", source_sha256=SHA_B)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
    threads = [threading.Thread(target=reader) for _ in range(4)] + [threading.Thread(target=writer)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and all(results) and len(results) == 80
    assert repo.list_invoices().total == 11


def test_backup_and_restore(repo, tmp_path):
    saved = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="a.xml", source_sha256=SHA_A)
    backup = backup_database(repo.db_path, tmp_path / "backup" / "edi.bak")
    with closing(connect(repo.db_path)) as c:
        c.execute("DELETE FROM reports")
    assert repo.get_report(saved.report_id) is None
    restore_database(backup, repo.db_path)
    assert repo.get_report(saved.report_id) is not None
    corrupt = tmp_path / "corrupt.bak"
    corrupt.write_bytes(b"pas une base")
    with pytest.raises(Exception):
        restore_database(corrupt, repo.db_path)


def test_canonical_json_excludes_memory_path(tmp_path):
    report = _report(VALID_CN, tmp_path)
    assert "_filepath" in report and "_filepath" not in json.loads(canonical_json(report))


def test_retention_purges_whole_old_families_only(repo, tmp_path):
    old = repo.save_validation(_report(INVALID, tmp_path), source_filename="o.xml", source_sha256=SHA_A)
    repo.save_validation(_report(VALID_CN, tmp_path), source_filename="c.xml", source_sha256="c" * 64,
                         parent_validation_id=old.validation_id, correction_run_id="run-1")
    recent = repo.save_validation(_report(VALID_CN, tmp_path), source_filename="r.xml", source_sha256=SHA_B)
    with closing(connect(repo.db_path)) as c:
        c.execute("UPDATE validations SET created_at = '2020-01-01T00:00:00Z' WHERE family_id = ?", (SHA_A,))
    assert repo.purge_older_than("2025-01-01T00:00:00Z") == 2
    assert repo.get_report(old.report_id) is None and repo.get_report(recent.report_id) is not None
    with closing(connect(repo.db_path)) as c:
        assert c.execute("SELECT COUNT(*) FROM errors WHERE report_id = ?", (old.report_id,)).fetchone()[0] == 0
    assert repo.purge_older_than("2025-01-01T00:00:00Z") == 0
    with pytest.raises(DatabaseError):
        repo.purge_older_than("2025-01-01")


def test_compare_ignores_only_the_documented_volatile_fields(repo, tmp_path):
    first = _report(VALID_CN, tmp_path)
    second = dict(first, date_validation="2030-01-01T00:00:00")
    a = repo.save_validation(first, source_filename="a.xml", source_sha256=SHA_A)
    b = repo.save_validation(second, source_filename="a.xml", source_sha256=SHA_A)
    result = repo.compare_reports(a.report_id, b.report_id)
    assert result.equal and result.summary["excluded_volatile_paths"] == ["date_validation", "_filepath"]
    third = repo.save_validation(dict(first, statut="REJETEE"), source_filename="a.xml", source_sha256=SHA_A)
    assert [d.path for d in repo.compare_reports(a.report_id, third.report_id).differences] == ["statut"]


def test_retention_keeps_a_family_with_a_recent_candidate(repo, tmp_path):
    old = repo.save_validation(_report(INVALID, tmp_path), source_filename="o.xml", source_sha256=SHA_A)
    repo.save_validation(_report(VALID_CN, tmp_path), source_filename="c.xml", source_sha256="c" * 64,
                         parent_validation_id=old.validation_id, correction_run_id="run-1")
    with closing(connect(repo.db_path)) as c:
        c.execute("UPDATE validations SET created_at = '2020-01-01T00:00:00Z' WHERE id = ?", (old.validation_id,))
    assert repo.purge_older_than("2025-01-01T00:00:00Z") == 0
    assert repo.get_report(old.report_id) is not None
