"""R26 après adoption du Random Forest à sept features : chargement contrôlé, convention de score centrée
s = τ − p_anomalie (θ = seuil du score brut du manifeste, τ = −θ), frontière zéro, refus typés, promotion à
l'identique du candidat v6 figé et cohérence du modèle livré avec ses preuves (sans relire la confirmation)."""
from __future__ import annotations

import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import joblib
import numpy as np
import pytest

from ml import method_comparison as MC
from ml import promotion
from ml import trainer
from ml.detector import (MODEL_CORRUPT, MODEL_INCOMPATIBLE, OUT_OF_DOMAIN, SCORE_NOT_FINITE, AnomalyDetector,
                         AnomalyResult)
from ml.models import FEATURE_NAMES, FeatureRecord, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "ml" / "artifacts"
V6 = ROOT / "ml" / "evaluation" / "v6"


def record_from_row(row, currency="EUR"):
    d = {n: Decimal(row[n]) for n in FEATURE_NAMES}
    return FeatureRecord(d["total_ht"], d["total_tva"], d["taux_tva"], d["ratio_tva_ht"], int(row["nb_lignes"]),
                         d["ecart_tva_ventilations_ht"], int(row["nb_ventilations_tva"]), "XML", "UBL", "Invoice",
                         row.get("profile_id"), "a" * 64, currency)


def _tiny_rf(tmp_path, theta=-0.5):
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, len(FEATURE_NAMES)))
    y = (X[:, 0] > 1.0).astype(int)
    model = RandomForestClassifier(n_estimators=10, random_state=0, n_jobs=1).fit(X, y)
    art = tmp_path / "artifacts"
    art.mkdir()
    joblib.dump(model, art / "model.joblib")
    import sklearn
    manifest = {"model_file": "model.joblib", "model_sha256": hashlib.sha256((art / "model.joblib").read_bytes()).hexdigest(),
                "model_version": "test-rf", "method": "random_forest", "preprocessing": "raw",
                "preprocessing_params": None, "positive_class": 1, "classes": [0, 1],
                "threshold": {"raw_score_threshold": theta, "probability_threshold": -theta},
                "feature_schema_sha256": feature_schema_sha256(), "features": list(FEATURE_NAMES),
                "domain": {"currency": "EUR"}, "sklearn_version": sklearn.__version__}
    (art / "model_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return art, model, X


def _rewrite(art, **changes):
    path = art / "model_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for k, v in changes.items():
        if v is None:
            manifest.pop(k, None)
        else:
            manifest[k] = v
    path.write_text(json.dumps(manifest), encoding="utf-8")


def test_score_is_tau_minus_probability_and_sign_matches_decision(tmp_path):
    art, model, X = _tiny_rf(tmp_path, theta=-0.3)
    det = AnomalyDetector.load(art)
    assert not isinstance(det, str) and det.method == "random_forest"
    p = model.predict_proba(X)[:, 1]
    s = det.score_vectors(X)
    assert np.array_equal(s, -p - (-0.3)) and np.allclose(s, 0.3 - p, atol=1e-15)
    assert np.array_equal(s < 0, p > 0.3)  # alerte ⇔ p_anomalie > τ


def test_zero_boundary_is_neither_alert_nor_normal(tmp_path, monkeypatch):
    art, model, _X = _tiny_rf(tmp_path, theta=-0.25)
    det = AnomalyDetector.load(art)
    monkeypatch.setattr(det, "anomaly_probability", lambda m: np.full(len(m), 0.25))
    rec = record_from_row({n: "1" for n in FEATURE_NAMES})
    res = det.detect(rec)
    assert res.score == 0.0 and res.boundary is True and res.is_suspect is False
    monkeypatch.setattr(det, "anomaly_probability", lambda m: np.full(len(m), 0.25 + 1e-12))
    assert det.detect(rec).is_suspect is True
    monkeypatch.setattr(det, "anomaly_probability", lambda m: np.full(len(m), np.nan))
    assert det.detect(rec).reason == SCORE_NOT_FINITE


@pytest.mark.parametrize("change", [dict(method="gradient_boosting"), dict(threshold={"raw_score_threshold": 0.4}),
                                    dict(threshold={"raw_score_threshold": True}), dict(threshold=None),
                                    dict(positive_class=0), dict(preprocessing="signed_log")])
def test_incompatible_manifests_are_refused(tmp_path, change):
    art, _m, _X = _tiny_rf(tmp_path)
    _rewrite(art, **change)
    assert AnomalyDetector.load(art) == MODEL_INCOMPATIBLE


def test_wrong_model_type_or_classes_refused_after_hash_check(tmp_path):
    from sklearn.ensemble import IsolationForest, RandomForestClassifier

    art, _m, X = _tiny_rf(tmp_path)
    for model in (IsolationForest(n_estimators=5, random_state=0).fit(X),
                  RandomForestClassifier(n_estimators=5, random_state=0).fit(X, (X[:, 0] > 0).astype(int) + 1)):
        joblib.dump(model, art / "model.joblib")
        _rewrite(art, model_sha256=hashlib.sha256((art / "model.joblib").read_bytes()).hexdigest())
        assert AnomalyDetector.load(art) == MODEL_INCOMPATIBLE
    (art / "model.joblib").write_bytes(b"autre contenu")
    assert AnomalyDetector.load(art) == MODEL_CORRUPT  # empreinte vérifiée avant toute désérialisation


def test_out_of_domain_and_missing_features_keep_method(tmp_path):
    art, _m, _X = _tiny_rf(tmp_path)
    det = AnomalyDetector.load(art)
    rec = record_from_row({n: "1" for n in FEATURE_NAMES}, currency="USD")
    res = det.detect(rec)
    assert res.reason == OUT_OF_DOMAIN and res.method == "random_forest" and res.score is None
    assert det.detect(None).available is False
    assert set(AnomalyResult.from_score(0.1, "v", "random_forest").to_public_dict()) == {
        "available", "score", "is_suspect", "boundary", "model_version", "reason", "method"}


def test_promotion_refuses_altered_candidate(tmp_path):
    copy = tmp_path / "v6"
    shutil.copytree(V6 / "candidate", copy / "candidate")
    for name in ("evaluation.json", "confirmation_read.json", "confirmation_evaluation.json"):
        shutil.copyfile(V6 / name, copy / name)
    assert promotion.verified_candidate(copy)["model_sha256"].startswith("6ea45be4")
    data = bytearray((copy / "candidate" / "model.joblib").read_bytes())
    data[-1] ^= 1
    (copy / "candidate" / "model.joblib").write_bytes(bytes(data))
    with pytest.raises(ValueError, match="CANDIDATE_BYTES_CHANGED"):
        promotion.verified_candidate(copy)


def test_promotion_copies_bytes_identically(tmp_path):
    manifest = promotion.promote_model(tmp_path / "art")
    assert (tmp_path / "art" / "model.joblib").read_bytes() == (V6 / "candidate" / "model.joblib").read_bytes()
    assert manifest["threshold"]["probability_threshold"] == -manifest["threshold"]["raw_score_threshold"]
    assert not list((tmp_path / "art").glob(".model_promotion*"))


def test_shipped_model_is_the_frozen_candidate_and_reproduces_its_score_function():
    det = AnomalyDetector.load(SHIPPED)
    assert not isinstance(det, str), det
    candidate = json.loads((V6 / "candidate" / "candidate_manifest.json").read_text(encoding="utf-8"))
    marker = json.loads((V6 / "confirmation_read.json").read_text(encoding="utf-8"))
    m = det.manifest
    assert m["method"] == "random_forest" and m["model_version"] == promotion.MODEL_VERSION
    assert m["model_sha256"] == candidate["model_sha256"] == marker["candidate_model_sha256"] \
        == m["historical_results_v6"]["bound_to_model_sha256"]
    assert m["threshold"]["raw_score_threshold"] == candidate["threshold"]
    assert m["features"] == candidate["features"] == list(FEATURE_NAMES) and m["classes"] == [0, 1]
    assert m["dataset_sha256"] == hashlib.sha256((ROOT / "ml" / "data" / "dataset.csv").read_bytes()).hexdigest()
    assert m == promotion.production_manifest(candidate) | {k: m[k] for k in ("zscore_reference", "shap") if k in m}
    # Même fonction de score que celle qui a produit les prédictions v6 (vérifiée sur le développement).
    dev = trainer.development_rows(trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv"))[:400]
    fitted = {"config": candidate["config"], "model": joblib.load(V6 / "candidate" / "model.joblib"), "params": None}
    expected = MC.score(fitted, dev) - candidate["threshold"]
    got = det.score_vectors(trainer.feature_matrix(dev, FEATURE_NAMES))
    assert np.array_equal(got, expected)
    singles = [det.detect(record_from_row(r)).score for r in dev[:25]]
    assert np.array_equal(np.array(singles), expected[:25])


def test_shipped_historical_results_match_saved_v6_evaluations():
    m = json.loads((SHIPPED / "model_manifest.json").read_text(encoding="utf-8"))
    conf = json.loads((V6 / "confirmation_evaluation.json").read_text(encoding="utf-8"))["metrics"]
    nested = json.loads((V6 / "evaluation.json").read_text(encoding="utf-8"))["nested_estimate"]["pooled"]
    h = m["historical_results_v6"]
    assert (h["confirmation_v2"]["tp"], h["confirmation_v2"]["fp"], h["confirmation_v2"]["fn"]) == \
        (conf["tp"], conf["fp"], conf["fn"]) == (290, 2, 0)
    assert h["nested_estimate_development"]["recall"] == nested["recall"]
    assert "CONSOMMÉE" in h["confirmation_v2"]["status"]
