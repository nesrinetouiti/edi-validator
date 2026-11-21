"""R26 — Isolation Forest : reproductibilité, manifeste, convention du score, pannes
contrôlées (modèle absent, altéré, incompatible, schéma différent, hors domaine), protocole
figé, sélection sur la validation, évaluation unique du test.

Les tests d'entraînement utilisent un petit dataset construit ici (valeurs explicites) et des
dossiers temporaires ; le modèle livré n'est jamais réécrit par les tests.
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
EVALUATION = ROOT / "ml" / "evaluation"


def _rows(n_normal=360, n_anomaly=60, seed=7):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_normal + n_anomaly):
        anomaly = i >= n_normal
        ht = float(rng.lognormal(7, 0.8)) * (500 if anomaly else 1)
        # Partitions de tailles différentes : une sélection lue sur le test serait détectée.
        split = ("train", "train", "train", "train", "validation", "validation", "test")[i % 7]
        rows.append({
            "doc_id": f"d{i}", "family_id": f"f{i}", "origin": "SYNTHETIQUE_GENERE", "currency": "EUR",
            "label_anomalie": "1" if anomaly else "0", "anomaly_kind": "X" if anomaly else "",
            "generation_method": "ANOMALIE_INJECTEE" if anomaly else "NORMAL", "split": split,
            "profile_id": "EN16931_CORE_UBL_INVOICE", "syntax": "UBL", "document_type": "Invoice",
            "source_document_sha256": f"{i:064d}", "total_ht": f"{ht:.2f}", "total_tva": f"{ht * 0.2:.2f}",
            "taux_tva": "20", "ratio_tva_ht": "0.2", "nb_lignes": str(int(rng.integers(1, 10))),
            "compliance_status": "COMPLIANT",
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
    a = trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "a")
    b = trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "b")
    da, db = AnomalyDetector.load(tmp_path / "a"), AnomalyDetector.load(tmp_path / "b")
    matrix = trainer.feature_matrix(trainer.load_rows(dataset))
    assert np.array_equal(da.score_vectors(matrix), db.score_vectors(matrix))
    assert a.parameters == b.parameters == trainer.BASELINE_CONFIG
    assert trainer.BASELINE_CONFIG == {"n_estimators": 200, "contamination": "auto", "random_state": 42,
                                       "n_jobs": 1, "max_samples": "auto", "max_features": 1.0,
                                       "preprocessing": "raw"}


def test_manifest_hash(trained):
    dataset, artifacts = trained
    manifest = json.loads((artifacts / "model_manifest.json").read_text(encoding="utf-8"))
    assert manifest["model_sha256"] == hashlib.sha256((artifacts / "model.joblib").read_bytes()).hexdigest()
    assert manifest["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    for key in ("sklearn_version", "python_version", "joblib_version", "numpy_version", "parameters",
                "feature_schema_sha256", "features", "reference_population", "score_convention", "status"):
        assert key in manifest
    expected = [r for r in trainer.load_rows(dataset) if r["split"] == "train" and r["label_anomalie"] == "0"]
    assert manifest["reference_population"]["rows"] == len(expected)
    assert not list(artifacts.glob(".model_*")) and not list(artifacts.glob(".model_manifest*"))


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


def test_tampered_model_with_matching_hash_is_not_trusted_beyond_type(trained, tmp_path):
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
    path.write_text(json.dumps(dict(manifest, feature_schema_sha256="0" * 64)), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == SCHEMA_MISMATCH
    path.write_text(json.dumps(dict(manifest, features=list(reversed(manifest["features"])))), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == SCHEMA_MISMATCH
    path.write_text(json.dumps(dict(manifest, sklearn_version="0.0.0")), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_INCOMPATIBLE
    path.write_text(json.dumps(dict(manifest, preprocessing="inconnu")), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_INCOMPATIBLE
    path.write_text(json.dumps(dict(manifest, model_file="../model.joblib")), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_CORRUPT  # aucun chemin hors du dossier d'artefacts
    path.write_text(json.dumps(dict(manifest, model_file="autre.joblib")), encoding="utf-8")
    assert AnomalyDetector.load(artifacts) == MODEL_MISSING


def test_out_of_domain_currency_is_unavailable(trained):
    _dataset, artifacts = trained
    detector = AnomalyDetector.load(artifacts)
    result = detector.detect(_record(currency="USD"))
    assert result.available is False and result.reason == OUT_OF_DOMAIN and result.score is None
    assert detector.detect(None).reason == "FEATURES_UNAVAILABLE"


def test_feature_vector_order_and_finite_values():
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
    with pytest.raises(ValueError):
        trainer.preprocess(matrix, "inconnu")


def test_metrics_match_scikit_learn():
    from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
    labels = np.array([0, 0, 1, 1, 0, 1, 0, 0])
    scores = np.array([0.2, -0.05, -0.3, 0.01, 0.1, -0.2, 0.0, -0.01])
    m = trainer.metrics(labels, scores)
    pred = (scores < 0).astype(int)
    assert m["precision"] == pytest.approx(precision_score(labels, pred))
    assert m["recall"] == pytest.approx(recall_score(labels, pred))
    assert m["f1"] == pytest.approx(f1_score(labels, pred))
    assert m["average_precision"] == pytest.approx(average_precision_score(labels, -scores))
    assert m["roc_auc"] == pytest.approx(roc_auc_score(labels, -scores))
    assert m["false_positive_rate"] == pytest.approx(2 / 5) and m["boundary"] == 1
    assert trainer.metrics(np.array([0, 0]), np.array([0.1, -0.1]))["average_precision"] is None


def test_reference_population_excludes_labels_test_and_out_of_domain():
    rows = _rows()
    rows[0]["currency"] = "USD"
    rows[1]["origin"] = "OFFICIEL"
    reference = trainer.reference_population(rows)
    assert all(r["split"] == "train" and r["label_anomalie"] == "0" and r["currency"] == "EUR"
               and r["origin"] == "SYNTHETIQUE_GENERE" for r in reference)
    assert rows[0] not in reference and rows[1] not in reference


def test_selection_prefers_metric_then_simplest_configuration():
    simple = dict(trainer.BASELINE_CONFIG, n_estimators=100)
    complex_ = dict(trainer.BASELINE_CONFIG, n_estimators=400, preprocessing="signed_log")
    better = dict(trainer.BASELINE_CONFIG, n_estimators=400)
    exp = lambda c, ap: {"config": c, "validation": {"average_precision": ap}}
    assert trainer.choose([exp(complex_, 0.5), exp(simple, 0.5)])["config"] == simple
    assert trainer.choose([exp(simple, 0.4), exp(better, 0.6)])["config"] == better
    assert len(trainer.SEARCH_SPACE) == 12 and trainer.BASELINE_CONFIG in trainer.SEARCH_SPACE


def test_protocol_is_frozen_before_measurement(tmp_path):
    sha = trainer.freeze_protocol(tmp_path)
    assert sha == hashlib.sha256(trainer.protocol_text().encode("utf-8")).hexdigest()
    assert trainer.freeze_protocol(tmp_path) == sha  # identique : accepté
    (tmp_path / trainer.PROTOCOL_FILE).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="PROTOCOL_CHANGED"):
        trainer.freeze_protocol(tmp_path)


def test_zscore_reference_and_group_bootstrap():
    stats = {"total_ht": {"mean": 10.0, "std": 2.0}, "total_tva": {"mean": 0.0, "std": 0.0},
             "taux_tva": {"mean": 20.0, "std": 1.0}, "ratio_tva_ht": {"mean": 0.2, "std": 0.1},
             "nb_lignes": {"mean": 3.0, "std": 1.0}}
    matrix = np.array([[14.0, 99.0, 20.0, 0.2, 3.0], [10.0, 5.0, 23.0, 0.2, 3.0]])
    assert trainer.zscore_scores(stats, matrix).tolist() == [-2.0, -3.0]  # écart type nul ignoré
    labels = np.array([0, 1] * 15)
    scores = np.where(labels == 1, -1.0, 1.0)
    assert trainer.group_bootstrap(labels, scores, [f"g{i}" for i in range(30)],
                                   lambda y, s: float(y.mean()))["replicates"] > 0
    assert trainer.group_bootstrap(labels[:10], scores[:10], [f"g{i}" for i in range(10)], lambda y, s: 0.0) is None


def test_run_experiment_end_to_end_uses_validation_for_selection(tmp_path):
    rows = _rows()
    dataset = _write(rows, tmp_path / "dataset.csv")
    result = trainer.run_experiment(dataset, tmp_path / "artifacts", tmp_path / "evaluation")
    validation_n = len([r for r in rows if r["split"] == "validation"])
    experiments = json.loads((tmp_path / "evaluation" / "experiments.json").read_text(encoding="utf-8"))
    assert len(experiments) == 12 and all(e["validation"]["n"] == validation_n for e in experiments)
    assert result["test"]["evaluations"] == 1
    assert result["test"]["metrics"]["n"] == len([r for r in rows if r["split"] == "test"])
    assert result["protocol_sha256"] == hashlib.sha256(trainer.protocol_text().encode()).hexdigest()
    assert result["acceptance"]["verdict"] in ("ACCEPTE", "NON_CONCLUANT")
    detector = AnomalyDetector.load(tmp_path / "artifacts")
    assert not isinstance(detector, str)
    assert detector.manifest["protocol_sha256"] == result["protocol_sha256"]
    assert {k: detector.manifest["parameters"][k] for k in trainer.BASELINE_CONFIG} == result["selected_config"]
    with (tmp_path / "evaluation" / "test_predictions.csv").open(encoding="utf-8") as handle:
        published = list(csv.DictReader(handle))
    assert tuple(published[0]) == trainer.PREDICTION_COLUMNS
    test_rows = {r["doc_id"]: r for r in rows if r["split"] == "test"}
    scores = detector.score_vectors(trainer.feature_matrix([test_rows[p["doc_id"]] for p in published]))
    assert np.allclose(scores, [float(p["score"]) for p in published], atol=1e-8)
    assert len(result["stability_validation"]) == len(trainer.STABILITY_SEEDS)


def test_zscore_reference_uses_the_protocol_thresholds():
    labels = np.array([0, 0, 1, 1])
    zscores = np.array([-1.5, -2.5, -2.5, -3.5])  # -max |z|
    reference = trainer.zscore_reference_metrics(labels, zscores)
    assert reference["threshold_2"]["flagged_share"] == pytest.approx(0.75)  # max |z| > 2
    assert reference["threshold_3"]["flagged_share"] == pytest.approx(0.25)  # max |z| > 3
    assert reference["threshold_2"]["average_precision"] == reference["threshold_3"]["average_precision"]


def test_shipped_model_matches_its_manifest_and_published_evaluation():
    detector = AnomalyDetector.load(SHIPPED)
    assert not isinstance(detector, str), detector
    manifest = detector.manifest
    assert manifest["dataset_sha256"] == hashlib.sha256((ROOT / "ml" / "data" / "dataset.csv").read_bytes()).hexdigest()
    protocol = (EVALUATION / trainer.PROTOCOL_FILE).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(protocol).hexdigest() == manifest["protocol_sha256"]
    assert protocol.decode("utf-8") == trainer.protocol_text()
    evaluation = json.loads((EVALUATION / "evaluation.json").read_text(encoding="utf-8"))
    assert evaluation["model_sha256"] == manifest["model_sha256"]
    assert evaluation["selected_config"] in trainer.SEARCH_SPACE
    rows = {r["doc_id"]: r for r in trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv")}
    with (EVALUATION / "test_predictions.csv").open(encoding="utf-8") as h:
        published = list(csv.DictReader(h))
    assert {p["doc_id"] for p in published} == {d for d, r in rows.items() if r["split"] == "test"
                                                 and r["currency"] == trainer.DOMAIN_CURRENCY}
    sample = published[::25]
    scores = detector.score_vectors(trainer.feature_matrix([rows[p["doc_id"]] for p in sample]))
    assert np.allclose(scores, [float(p["score"]) for p in sample], atol=1e-8)


def test_notebook_phases_4_and_5_read_the_shipped_model():
    import nbformat  # dépendance du notebook, présente dans le venv du projet (pas de skip)
    nb = nbformat.read(str(ROOT / "ml" / "notebooks" / "edi_anomaly_detection_crispdm.ipynb"), as_version=4)
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert [c.execution_count for c in code] == list(range(1, len(code) + 1))
    outputs = [o for c in code for o in c.get("outputs", [])]
    assert not [o for o in outputs if o.get("output_type") == "error"]
    text = "".join(o.get("text", "") for o in outputs if o.get("output_type") == "stream")
    manifest = json.loads((SHIPPED / "model_manifest.json").read_text(encoding="utf-8"))
    assert f"modèle : {manifest['model_sha256']} | dataset conforme : True" in text
    assert "conforme au manifeste du modèle : True" in text
    assert "scores recalculés identiques aux prédictions publiées : True" in text
    markdown = "\n".join(c.source for c in nb.cells if c.cell_type == "markdown")
    assert "Phase 4 — Modélisation (R26)" in markdown and "Phase 5 — Évaluation (R26)" in markdown
    assert "Commentaire à compléter" not in markdown
    for name in ("fig06_selection_validation.png", "fig07_scores_test.png", "fig08_strates_test.png"):
        assert (ROOT / "ml" / "figures" / name).stat().st_size > 10_000
