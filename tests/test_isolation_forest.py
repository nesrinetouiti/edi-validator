"""Isolation Forest : reproductibilité, manifeste, convention du score, pannes contrôlées,
prétraitements appris, calibration du seuil, protocole v2 figé, sélection et seuil sur la
validation, évaluation unique du holdout, cohérence document par document des artefacts livrés.

Les tests d'entraînement utilisent un petit dataset construit ici et des dossiers temporaires ;
le modèle livré n'est jamais réécrit par les tests.
"""
from __future__ import annotations

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from ml import trainer
from ml.detector import (
    MODEL_CORRUPT,
    MODEL_INCOMPATIBLE,
    MODEL_MISSING,
    OUT_OF_DOMAIN,
    SCHEMA_MISMATCH,
    AnomalyDetector,
    AnomalyResult,
)
from ml.models import FeatureRecord

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "ml" / "artifacts"
EVALUATION = ROOT / "ml" / "evaluation" / "v2"
HISTORICAL_PROTOCOL_SHA = "b3d7aafb80081b7299fb3e09523433e2aec7d553ddb8a10dc803f5c21723166d"


def _rows(n_normal=420, n_anomaly=70, seed=7):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_normal + n_anomaly):
        anomaly = i >= n_normal
        ht = float(rng.lognormal(7, 0.8)) * (500 if anomaly else 1)
        # Partitions de tailles différentes : une sélection lue sur le test serait détectée.
        split = ("train", "train", "train", "train", "validation", "validation", "test")[i % 7]
        subset = ("gabarits_inedits" if i % 2 else "distribution_decalee") if split == "test" else ""
        rows.append({
            "doc_id": f"d{i}", "family_id": f"f{i}", "origin": "SYNTHETIQUE_GENERE", "currency": "EUR",
            "label_anomalie": "1" if anomaly else "0", "anomaly_kind": "X" if anomaly else "",
            "generation_method": "ANOMALIE_INJECTEE" if anomaly else "NORMAL", "split": split,
            "evaluation_subset": subset, "profile_id": "EN16931_CORE_UBL_INVOICE", "syntax": "UBL",
            "document_type": "Invoice", "source_document_sha256": f"{i:064d}", "total_ht": f"{ht:.2f}",
            "total_tva": f"{ht * 0.2:.2f}", "taux_tva": "20", "ratio_tva_ht": "0.2",
            "nb_lignes": str(int(rng.integers(1, 10))), "compliance_status": "COMPLIANT",
        })
    return rows


def _write(rows, path):
    with path.open("w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.fixture
def trained(tmp_path):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    artifacts = tmp_path / "artifacts"
    trainer.train_model(dataset, trainer.BASELINE_CONFIG, artifacts)
    return dataset, artifacts


def _record(ht="1000.00", tva="200.00", rate="20", lines=3, currency="EUR"):
    ht_d, tva_d = Decimal(ht), Decimal(tva)
    return FeatureRecord(ht_d, tva_d, Decimal(rate), tva_d / ht_d, lines, "XML", "UBL", "Invoice",
                         "EN16931_CORE_UBL_INVOICE", "a" * 64, currency)


def test_training_reproducible(tmp_path):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    config = dict(trainer.BASELINE_CONFIG, preprocessing="signed_log_pca")
    a = trainer.train_model(dataset, config, tmp_path / "a", threshold=-0.01)
    b = trainer.train_model(dataset, config, tmp_path / "b", threshold=-0.01)
    da, db = AnomalyDetector.load(tmp_path / "a"), AnomalyDetector.load(tmp_path / "b")
    matrix = trainer.feature_matrix(trainer.load_rows(dataset))
    assert np.array_equal(da.score_vectors(matrix), db.score_vectors(matrix))
    assert a.parameters == b.parameters == config and a.model_sha256 == b.model_sha256
    assert trainer.BASELINE_CONFIG == {"n_estimators": 200, "contamination": "auto", "random_state": 42,
                                       "n_jobs": 1, "max_samples": "auto", "max_features": 1.0,
                                       "preprocessing": "raw"}


def test_manifest_hash(trained):
    dataset, artifacts = trained
    manifest = json.loads((artifacts / "model_manifest.json").read_text(encoding="utf-8"))
    assert manifest["model_sha256"] == hashlib.sha256((artifacts / "model.joblib").read_bytes()).hexdigest()
    assert manifest["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    for key in ("sklearn_version", "python_version", "joblib_version", "numpy_version", "parameters",
                "feature_schema_sha256", "features", "reference_population", "score_convention", "status",
                "preprocessing_params", "threshold"):
        assert key in manifest
    expected = [r for r in trainer.load_rows(dataset) if r["split"] == "train" and r["label_anomalie"] == "0"]
    assert manifest["reference_population"]["rows"] == len(expected)
    assert not list(artifacts.glob(".model_*")) and not list(artifacts.glob(".model_manifest*"))


def test_threshold_is_integrated_without_changing_the_convention(tmp_path):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "zero")
    trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "shifted", threshold=0.05)
    matrix = trainer.feature_matrix(trainer.load_rows(dataset))
    zero = AnomalyDetector.load(tmp_path / "zero").score_vectors(matrix)
    shifted = AnomalyDetector.load(tmp_path / "shifted").score_vectors(matrix)
    assert np.allclose(shifted, zero - 0.05)  # signalé si score < seuil ⇔ score décalé < 0


def test_score_sign(trained):
    _dataset, artifacts = trained
    detector = AnomalyDetector.load(artifacts)
    normal = detector.detect(_record())
    extreme = detector.detect(_record("90000000.00", "18000000.00"))
    assert normal.available and normal.score > 0 and normal.is_suspect is False and normal.boundary is False
    assert extreme.available and extreme.score < 0 and extreme.is_suspect is True
    boundary = AnomalyResult.from_score(0.0, "m")
    assert boundary.boundary is True and boundary.is_suspect is False
    with pytest.raises(ValueError):
        AnomalyResult(True, -0.1, False, False, "m")  # convention de signe imposée
    with pytest.raises(ValueError):
        AnomalyResult(False, 0.3, None, None, "m", "MODEL_MISSING")  # aucun score fabriqué
    with pytest.raises(ValueError):
        AnomalyResult(False)  # indisponible sans raison


def test_missing_model_skips_ai(tmp_path):
    assert AnomalyDetector.load(tmp_path / "absent") == MODEL_MISSING
    from ml.detector import detect
    result = detect(_record(), tmp_path / "absent")
    assert result.available is False and result.reason == MODEL_MISSING and result.score is None


def test_corrupt_model_skips_ai(trained):
    _dataset, artifacts = trained
    model = artifacts / "model.joblib"
    model.write_bytes(model.read_bytes()[:-10] + b"0123456789")
    assert AnomalyDetector.load(artifacts) == MODEL_CORRUPT  # empreinte vérifiée avant chargement
    (artifacts / "model_manifest.json").write_text("{pas du json", encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_CORRUPT


def test_substituted_model_is_refused_before_deserialization(trained, tmp_path, monkeypatch):
    dataset, artifacts = trained
    other = tmp_path / "other"
    trainer.train_model(dataset, dict(trainer.BASELINE_CONFIG, random_state=7), other)
    (artifacts / "model.joblib").write_bytes((other / "model.joblib").read_bytes())  # modèle valide, autre empreinte
    import joblib
    calls = []
    real_load = joblib.load
    monkeypatch.setattr(joblib, "load", lambda *a, **k: calls.append(a) or real_load(*a, **k))
    assert AnomalyDetector.load(artifacts) == MODEL_CORRUPT
    assert calls == []  # refusé avant toute désérialisation


def test_tampered_model_with_matching_hash_is_not_trusted_beyond_type(trained):
    _dataset, artifacts = trained
    import joblib
    path = artifacts / "model.joblib"
    joblib.dump({"pas": "un modèle"}, path)
    manifest_path = artifacts / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["model_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_INCOMPATIBLE


def test_schema_mismatch(trained):
    _dataset, artifacts = trained
    path = artifacts / "model_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    cases = [(dict(manifest, feature_schema_sha256="0" * 64), SCHEMA_MISMATCH),
             (dict(manifest, features=list(reversed(manifest["features"]))), SCHEMA_MISMATCH),
             (dict(manifest, sklearn_version="0.0.0"), MODEL_INCOMPATIBLE),
             (dict(manifest, preprocessing="inconnu"), MODEL_INCOMPATIBLE),
             (dict(manifest, preprocessing="signed_log_pca", preprocessing_params=None), MODEL_INCOMPATIBLE),
             (dict(manifest, preprocessing="signed_log_pca",
                   preprocessing_params={"mean": [0.0] * 5, "components": [[1.0] * 4] * 5}), MODEL_INCOMPATIBLE),
             (dict(manifest, model_file="../model.joblib"), MODEL_CORRUPT),
             (dict(manifest, model_file="autre.joblib"), MODEL_MISSING)]
    for altered, expected in cases:
        path.write_text(json.dumps(altered), encoding="utf-8")
        assert AnomalyDetector.load(artifacts) == expected, altered.get("preprocessing")


def test_out_of_domain_currency_is_unavailable(trained):
    _dataset, artifacts = trained
    detector = AnomalyDetector.load(artifacts)
    result = detector.detect(_record(currency="USD"))
    assert result.available is False and result.reason == OUT_OF_DOMAIN and result.score is None
    assert detector.detect(None).reason == "FEATURES_UNAVAILABLE"


def test_feature_vector_order_and_preprocessings():
    with pytest.raises(ValueError):
        trainer.feature_matrix([{"total_ht": "nan", "total_tva": "1", "taux_tva": "1", "ratio_tva_ht": "1",
                                 "nb_lignes": "1"}])
    matrix = trainer.feature_matrix([{"total_ht": "1", "total_tva": "2", "taux_tva": "3", "ratio_tva_ht": "4",
                                      "nb_lignes": "5"}])
    assert matrix.tolist() == [[1.0, 2.0, 3.0, 4.0, 5.0]]
    logged = trainer.preprocess(matrix, "signed_log")
    assert logged[0, 2:4].tolist() == [3.0, 4.0]
    assert logged[0, 0] == pytest.approx(np.log1p(1.0)) and logged[0, 4] == pytest.approx(np.log1p(5.0))
    assert trainer.preprocess(np.array([[-9.0, -1, 0, 0, 0]]), "signed_log")[0, 0] == pytest.approx(-np.log1p(9.0))
    rng = np.random.default_rng(1)
    reference = np.abs(rng.normal(100, 20, (300, 5)))
    params = trainer.fit_preprocessing("signed_log_pca", reference)
    rotated = trainer.preprocess(reference, "signed_log_pca", params)
    cov = np.cov(rotated, rowvar=False)
    assert np.allclose(cov - np.diag(np.diag(cov)), 0, atol=1e-9)  # composantes décorrélées
    assert np.allclose(rotated.mean(axis=0), 0, atol=1e-9) and np.all(np.diff(np.diag(cov)) <= 1e-12)
    assert json.loads(json.dumps(params)) == params  # paramètres sérialisables, sans pickle
    with pytest.raises(ValueError):
        trainer.preprocess(matrix, "signed_log_pca", None)
    with pytest.raises(ValueError):
        trainer.preprocess(matrix, "inconnu")


def test_metrics_match_scikit_learn():
    from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score, f1_score,
                                 precision_score, recall_score, roc_auc_score)
    labels = np.array([0, 0, 1, 1, 0, 1, 0, 0])
    scores = np.array([0.2, -0.05, -0.3, 0.01, 0.1, -0.2, 0.0, -0.01])
    m = trainer.metrics(labels, scores)
    pred = (scores < 0).astype(int)
    assert m["accuracy"] == pytest.approx(accuracy_score(labels, pred))
    assert m["balanced_accuracy"] == pytest.approx(balanced_accuracy_score(labels, pred))
    assert m["precision"] == pytest.approx(precision_score(labels, pred))
    assert m["recall"] == pytest.approx(recall_score(labels, pred))
    assert m["f1"] == pytest.approx(f1_score(labels, pred))
    assert m["average_precision"] == pytest.approx(average_precision_score(labels, -scores))
    assert m["roc_auc"] == pytest.approx(roc_auc_score(labels, -scores))
    assert m["false_positive_rate"] == pytest.approx(2 / 5) and m["false_negative_rate"] == pytest.approx(1 / 3)
    assert (m["tp"], m["fp"], m["tn"], m["fn"]) == (2, 2, 3, 1) and m["boundary"] == 1
    assert trainer.metrics(np.array([0, 0]), np.array([0.1, -0.1]))["average_precision"] is None


def test_threshold_calibration_rules():
    labels = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0] * 10)
    scores = np.array([-0.5, -0.4, 0.05, -0.3, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6] * 10) + np.repeat(np.arange(10), 10) * 1e-4
    c = trainer.calibrate_threshold(labels, scores, {"min_precision": 0.95, "max_false_positive_rate": 0.01})
    assert c["rule"] == "RAPPEL_SOUS_CONTRAINTES" and c["feasible_under_constraints"]
    flagged = scores < c["threshold"]
    assert flagged.sum() > 0 and labels[flagged].mean() >= 0.95
    assert c["recall"] == pytest.approx(labels[flagged].sum() / labels.sum())
    impossible = trainer.calibrate_threshold(np.array([1, 0, 1, 0]), np.array([0.1, -0.5, 0.2, -0.4]),
                                             {"min_precision": 0.95, "max_false_positive_rate": 0.01})
    assert impossible["rule"] in ("F1_SOUS_BUDGET_FAUX_POSITIFS", "F1") and not impossible["feasible_under_constraints"]


def test_reference_population_excludes_labels_holdout_and_out_of_domain():
    rows = _rows()
    rows[0]["currency"] = "USD"
    rows[1]["origin"] = "OFFICIEL"
    rows[2]["evaluation_subset"] = "gabarits_inedits"
    reference = trainer.reference_population(rows)
    assert all(r["split"] == "train" and r["label_anomalie"] == "0" and r["currency"] == "EUR"
               and r["origin"] == "SYNTHETIQUE_GENERE" and not r["evaluation_subset"] for r in reference)
    assert rows[0] not in reference and rows[1] not in reference and rows[2] not in reference


def test_selection_prefers_operational_recall_then_ap_then_simplest():
    def exp(config, recall, ap):
        return {"config": config, "validation": {"average_precision": ap},
                "validation_operational": {"recall_under_constraints": recall}}
    simple = dict(trainer.BASELINE_CONFIG, n_estimators=200, max_samples=256)
    complex_ = dict(trainer.BASELINE_CONFIG, n_estimators=500, max_samples=1024, preprocessing="signed_log_pca")
    assert trainer.choose([exp(complex_, 0.8, 0.9), exp(simple, 0.8, 0.9)])["config"] == simple
    assert trainer.choose([exp(simple, 0.7, 0.99), exp(complex_, 0.8, 0.5)])["config"] == complex_
    assert trainer.choose([exp(simple, 0.8, 0.7), exp(complex_, 0.8, 0.9)])["config"] == complex_
    assert len(trainer.SEARCH_SPACE) == 24 and len({json.dumps(c, sort_keys=True) for c in trainer.SEARCH_SPACE}) == 24


def test_protocol_is_frozen_before_measurement(tmp_path):
    sha = trainer.freeze_protocol(tmp_path)
    assert sha == hashlib.sha256(trainer.protocol_text().encode("utf-8")).hexdigest()
    assert trainer.freeze_protocol(tmp_path) == sha
    (tmp_path / trainer.PROTOCOL_FILE).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="PROTOCOL_CHANGED"):
        trainer.freeze_protocol(tmp_path)


def test_qualification_verdict_and_zscore_reference():
    good = {"n": 100, "accuracy": 0.96, "precision": 0.96, "recall": 0.85, "false_positive_rate": 0.004}
    assert trainer.qualification_verdict(good)["verdict"] == "CIBLE_ATTEINTE"
    assert trainer.qualification_verdict(dict(good, precision=0.92))["verdict"] == "QUALIFIE"
    assert trainer.qualification_verdict(dict(good, precision=0.89))["verdict"] == "NON_QUALIFIE"
    assert trainer.qualification_verdict(dict(good, recall=0.5))["verdict"] == "NON_QUALIFIE"
    assert trainer.qualification_verdict(dict(good, false_positive_rate=0.02))["verdict"] == "NON_QUALIFIE"
    assert trainer.qualification_verdict({"n": 0})["verdict"] == "NON_QUALIFIE"
    stats = {"total_ht": {"mean": 10.0, "std": 2.0}, "total_tva": {"mean": 0.0, "std": 0.0},
             "taux_tva": {"mean": 20.0, "std": 1.0}, "ratio_tva_ht": {"mean": 0.2, "std": 0.1},
             "nb_lignes": {"mean": 3.0, "std": 1.0}}
    matrix = np.array([[14.0, 99.0, 20.0, 0.2, 3.0], [10.0, 5.0, 23.0, 0.2, 3.0]])
    assert trainer.zscore_scores(stats, matrix).tolist() == [-2.0, -3.0]
    labels = np.array([0, 1] * 15)
    assert trainer.group_bootstrap(labels, np.where(labels == 1, -1.0, 1.0), [f"g{i}" for i in range(30)],
                                   lambda y, s: float(y.mean()))["replicates"] > 0
    assert trainer.group_bootstrap(labels[:10], labels[:10], [f"g{i}" for i in range(10)], lambda y, s: 0.0) is None


def _predictions(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    ids = [r["doc_id"] for r in rows]
    assert len(ids) == len(set(ids)), "identifiant dupliqué dans les prédictions"
    return {r["doc_id"]: r for r in rows}


def _assert_predictions_match(predicted: dict, rows: dict, detector, split: str) -> None:
    """Comparaison document par document par identifiant : ni ligne manquante, ni ligne en trop."""
    expected = {d for d, r in rows.items() if r["split"] == split and r["currency"] == trainer.DOMAIN_CURRENCY
                and (split == "test" or r["label_anomalie"] in ("0", "1"))}
    assert set(predicted) == expected
    ordered = sorted(predicted)
    scores = detector.score_vectors(trainer.feature_matrix([rows[d] for d in ordered]))
    for doc_id, value in zip(ordered, scores):
        p, r = predicted[doc_id], rows[doc_id]
        assert (p["label_anomalie"], p["split"], p["family_id"], p["profile_id"]) == \
            (r["label_anomalie"], r["split"], r["family_id"], r["profile_id"]), doc_id
        assert abs(float(p["score"]) - value) <= 1e-8 and int(p["is_suspect"]) == int(value < 0), doc_id


def test_run_experiment_end_to_end_uses_validation_for_selection(tmp_path):
    rows = _rows()
    dataset = _write(rows, tmp_path / "dataset.csv")
    result = trainer.run_experiment(dataset, tmp_path / "artifacts", tmp_path / "evaluation")
    validation_n = len([r for r in rows if r["split"] == "validation"])
    experiments = json.loads((tmp_path / "evaluation" / "experiments.json").read_text(encoding="utf-8"))
    assert len(experiments) == 24 and all(e["validation"]["n"] == validation_n for e in experiments)
    assert result["test"]["evaluations"] == 1
    assert set(result["test"]["subsets"]) == {"gabarits_inedits", "distribution_decalee"}
    assert result["test"]["combined"]["metrics"]["n"] == len([r for r in rows if r["split"] == "test"])
    assert result["protocol_sha256"] == hashlib.sha256(trainer.protocol_text().encode()).hexdigest()
    assert result["qualification"]["verdict"] in ("NON_QUALIFIE", "QUALIFIE", "CIBLE_ATTEINTE")
    detector = AnomalyDetector.load(tmp_path / "artifacts")
    assert not isinstance(detector, str)
    assert detector.manifest["threshold"]["decision_offset_shift"] == result["threshold"]["threshold"]
    by_id = {r["doc_id"]: r for r in rows}
    _assert_predictions_match(_predictions(tmp_path / "evaluation" / "test_predictions.csv"), by_id, detector, "test")
    _assert_predictions_match(_predictions(tmp_path / "evaluation" / "validation_predictions.csv"), by_id, detector,
                              "validation")
    assert len(result["stability_validation"]) == len(trainer.STABILITY_SEEDS)


def test_historical_v1_protocol_is_preserved():
    data = trainer.HISTORICAL_PROTOCOL.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == HISTORICAL_PROTOCOL_SHA
    assert (ROOT / "ml" / "evaluation" / "evaluation.json").is_file()


def test_shipped_model_matches_its_manifest_and_published_evaluation():
    detector = AnomalyDetector.load(SHIPPED)
    assert not isinstance(detector, str), detector
    manifest = detector.manifest
    assert manifest["model_version"] == trainer.MODEL_VERSION
    assert manifest["dataset_sha256"] == hashlib.sha256((ROOT / "ml" / "data" / "dataset.csv").read_bytes()).hexdigest()
    protocol = (EVALUATION / trainer.PROTOCOL_FILE).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(protocol).hexdigest() == manifest["protocol_sha256"]
    assert protocol.decode("utf-8") == trainer.protocol_text()
    evaluation = json.loads((EVALUATION / "evaluation.json").read_text(encoding="utf-8"))
    assert evaluation["model_sha256"] == manifest["model_sha256"]
    assert evaluation["selected_config"] in trainer.SEARCH_SPACE
    assert evaluation["selected_config"] == {k: manifest["parameters"][k] for k in trainer.BASELINE_CONFIG}
    assert evaluation["threshold"]["threshold"] == manifest["threshold"]["decision_offset_shift"]
    rows = {r["doc_id"]: r for r in trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv")}
    _assert_predictions_match(_predictions(EVALUATION / "test_predictions.csv"), rows, detector, "test")
    _assert_predictions_match(_predictions(EVALUATION / "validation_predictions.csv"), rows, detector, "validation")
    main = evaluation["test"]["subsets"][trainer.QUALIFICATION["subset"]]["metrics"]
    assert evaluation["qualification"]["verdict"] == trainer.qualification_verdict(main)["verdict"]
