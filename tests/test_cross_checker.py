"""R28 — matrice de sévérité déterministe/IA (guide R28, §6.4) : table de vérité exhaustive, frontière zéro cohérente
avec R26, IA indisponible, déterministe non évalué, REVIEW jamais rejet, sérialisation, et service `analyse_ia`
sur le modèle livré et des documents réels (rapport déterministe inchangé)."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

import pytest

from ml import service as S
from ml.cross_checker import BUSINESS_LEVEL, CrossCheckResult, cross_check, has_business_violations
from ml.detector import AnomalyResult
from tests.test_random_forest_detector import record_from_row

ROOT = Path(__file__).resolve().parent.parent
VIOLATION = [{"niveau": BUSINESS_LEVEL, "code": "REJ_SEMAN", "regle": "BR-CO-14"}]
XSD_ONLY = [{"niveau": "SYNTAXIQUE XSD", "code": "IRR_SYNTAX"}]
ENTRY_ONLY = [{"niveau": "CONTROLE ENTREE", "code": "X"}]
ALERT = AnomalyResult.from_score(-0.08, "m1", "random_forest")
NORMAL = AnomalyResult.from_score(0.12, "m1", "random_forest")
BOUNDARY = AnomalyResult.from_score(0.0, "m1", "random_forest")
UNAVAILABLE = AnomalyResult.unavailable("MODEL_MISSING")


def test_high():
    r = cross_check(VIOLATION, ALERT, None, "NON_COMPLIANT")
    assert (r.final_severity, r.has_business_violations, r.ai_available) == ("HIGH", True, True)
    assert r.anomaly_score == -0.08 and r.compliance_status == "NON_COMPLIANT"


def test_medium():
    for anomaly in (NORMAL, BOUNDARY, UNAVAILABLE, None):
        assert cross_check(VIOLATION, anomaly, None, "NON_COMPLIANT").final_severity == "MEDIUM"


def test_review():
    r = cross_check([], ALERT, None, "COMPLIANT")
    assert r.final_severity == "REVIEW" and not r.has_business_violations
    assert "SIGNAL_STATISTIQUE_FAMILLE_ANOMALIE" in r.reasons


def test_low():
    for anomaly in (NORMAL, BOUNDARY, UNAVAILABLE, None):
        assert cross_check([], anomaly, None, "COMPLIANT").final_severity == "LOW"
    assert "SCORE_FRONTIERE" in cross_check([], BOUNDARY, None, "COMPLIANT").reasons


def test_ai_unavailable():
    r = cross_check(VIOLATION, UNAVAILABLE, None, "NON_COMPLIANT")
    assert r.ai_available is False and r.anomaly_score is None
    assert "IA_INDISPONIBLE:MODEL_MISSING" in r.reasons
    r2 = cross_check([], None, None, "COMPLIANT")
    assert r2.final_severity == "LOW" and r2.ai_available is False and "IA_INDISPONIBLE" in r2.reasons


def test_review_not_rejected():
    public = cross_check([], ALERT, None, "COMPLIANT").to_public_dict()
    assert public["final_severity"] == "REVIEW" and public["compliance_status"] == "COMPLIANT"
    assert "REJETEE" not in json.dumps(public) and 251 not in public.values() and "251" not in json.dumps(public)


def test_not_evaluated_low_is_not_compliance():
    r = cross_check(XSD_ONLY, NORMAL, None, "NOT_EVALUATED")
    assert r.final_severity == "LOW" and not r.has_business_violations
    assert "REGLES_NON_EVALUEES" in r.reasons and r.compliance_status == "NOT_EVALUATED"
    assert "AUCUNE_VIOLATION_DANS_LES_REGLES_EXECUTEES" not in r.reasons


def test_only_business_rule_errors_are_violations():
    assert has_business_violations(VIOLATION) and not has_business_violations(XSD_ONLY + ENTRY_ONLY)
    assert not has_business_violations(None) and not has_business_violations([None, "x"])


@pytest.mark.parametrize("violations, anomaly, expected", [
    (True, ALERT, "HIGH"), (True, NORMAL, "MEDIUM"), (True, BOUNDARY, "MEDIUM"), (True, UNAVAILABLE, "MEDIUM"),
    (False, ALERT, "REVIEW"), (False, NORMAL, "LOW"), (False, BOUNDARY, "LOW"), (False, UNAVAILABLE, "LOW"),
])
def test_cross_checker(violations, anomaly, expected):
    errors = VIOLATION if violations else []
    r = cross_check(errors, anomaly, None, "NON_COMPLIANT" if violations else "COMPLIANT")
    assert r.final_severity == expected
    assert r.ai_available == anomaly.available  # cohérence avec R26 : frontière 0 = disponible, non alerte


def test_zero_boundary_is_consistent_between_r26_and_r28():
    for score, alert in ((-1e-12, True), (0.0, False), (1e-12, False)):
        a = AnomalyResult.from_score(score, "m", "random_forest")
        assert a.is_suspect is alert and a.boundary is (score == 0)
        assert cross_check([], a).final_severity == ("REVIEW" if alert else "LOW")
        assert cross_check(VIOLATION, a).final_severity == ("HIGH" if alert else "MEDIUM")


def test_result_invariants():
    with pytest.raises(ValueError):
        CrossCheckResult("HIGH", True, False, -0.1, (), "COMPLIANT")  # HIGH sans violation interdit
    with pytest.raises(ValueError):
        CrossCheckResult("LOW", True, False, None, (), "COMPLIANT")
    with pytest.raises(ValueError):
        CrossCheckResult("REJETEE", False, False, None, (), None)


# ---------------------------------------------------------------------------- service, modèle livré

@pytest.fixture(scope="module")
def service():
    svc = S.AiService()
    assert svc.available and svc.stats is not None and not isinstance(svc.explainer, str), svc.health()
    return svc


def _rows():
    from ml import trainer
    return trainer.development_rows(trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv"))


def _report_for(row):
    errors = [{"niveau": BUSINESS_LEVEL, "code": "REJ_SEMAN", "regle": rule} for rule in row["rules_violated"].split("|") if rule]
    return {"erreurs": errors, "compliance_status": row["compliance_status"], "code_statut": int(row["code_statut"])}


@pytest.mark.parametrize("kind, status, expected", [
    ("MONTANTS_EXTREMES_COHERENTS", "COMPLIANT", "REVIEW"),
    ("TVA_INCOHERENTE", "NON_COMPLIANT", "HIGH"),
    ("VIOLATION_TVA_VENTILATION_ECART", "NON_COMPLIANT", "MEDIUM"),
    ("", "COMPLIANT", "LOW"),
])
def test_four_cases_with_the_delivered_model_on_dataset_rows(service, monkeypatch, kind, status, expected):
    candidates = [r for r in _rows() if r["anomaly_kind"] == kind and r["compliance_status"] == status]
    assert candidates, (kind, status)
    row = candidates[0]
    monkeypatch.setattr("ml.feature_extractor.extract_document_features", lambda path, report: record_from_row(row))
    report = _report_for(row)
    before = copy.deepcopy(report)
    section = service.analyse("document.xml", report)
    assert report == before  # rapport déterministe non muté
    assert section["severite"]["final_severity"] == expected, (row["doc_id"], section["score"])
    assert section["severite"]["compliance_status"] == status and section["disponible"] is True
    assert section["explication_shap"]["available"] and section["analyse_zscore"]["reference_population"] == "etiquette_0"
    json.dumps(section, ensure_ascii=False)


def _validate(path):
    from pipeline.validator import validate_document
    with tempfile.TemporaryDirectory() as tmp:
        return validate_document(str(path), output_dir=tmp).report


@pytest.mark.parametrize("relative", [
    "tests/manual_validation/EN16931_CORE_UBL_INVOICE/01_valides/inv_en16931_valide.xml",
    "tests/manual_validation/CII_D16B_INVOICE/06_cas_limites/cii_r18_brco14_ventilation_deux_montants.xml",
])
def test_real_documents_keep_their_deterministic_report(service, relative):
    path = ROOT / relative
    report = _validate(path)
    frozen = json.dumps({k: v for k, v in report.items() if k != "_filepath"}, sort_keys=True, default=str)
    section = service.analyse(str(path), report)
    assert json.dumps({k: v for k, v in report.items() if k != "_filepath"}, sort_keys=True, default=str) == frozen
    assert report["score_anomalie"] is None and report["interpretation_anomalie"] is None  # JSON legacy inchangé
    if section["disponible"]:
        assert section["severite"]["final_severity"] in ("LOW", "REVIEW")
    else:
        assert section["raison"].startswith("FEATURES_UNAVAILABLE") and section["severite"]["final_severity"] == "LOW"
        assert section["explication_shap"] is None and section["severite"]["ai_available"] is False
    json.dumps(section, ensure_ascii=False)


def test_degraded_artifacts_never_touch_the_deterministic_result(tmp_path):
    import shutil
    art = tmp_path / "art"
    shutil.copytree(ROOT / "ml" / "artifacts", art)
    (art / "shap_background.csv").write_text("doc_id\nx\n", encoding="utf-8")
    (art / "feature_stats.json").write_text("{", encoding="utf-8")
    svc = S.AiService(art)
    health = svc.health()
    assert health["model"] == "ok" and health["shap"] == "unavailable" and health["feature_stats"] == "unavailable"
    row = next(r for r in _rows() if r["anomaly_kind"] == "MONTANTS_EXTREMES_COHERENTS")
    import ml.feature_extractor as fe
    original = fe.extract_document_features
    fe.extract_document_features = lambda path, report: record_from_row(row)
    try:
        section = svc.analyse("d.xml", _report_for(row))
    finally:
        fe.extract_document_features = original
    assert section["disponible"] and section["explication_shap"]["available"] is False
    assert section["explication_shap"]["reason"] == "SHAP_BACKGROUND_CORRUPT"
    assert section["analyse_zscore"] is None and section["analyse_zscore_raison"] == "STATS_UNAVAILABLE"
    assert section["severite"]["final_severity"] == "REVIEW"  # score intact malgré les explications indisponibles
    (art / "model.joblib").unlink()
    missing = S.AiService(art)
    assert missing.health()["model"] == "unavailable" and missing.health()["reason"] == "MODEL_MISSING"
    section = missing.analyse("d.xml", _report_for(row))
    assert section["disponible"] is False and section["severite"]["final_severity"] == "LOW"
