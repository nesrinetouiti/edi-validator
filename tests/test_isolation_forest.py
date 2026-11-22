"""Isolation Forest : reproductibilité, manifeste, convention du score, pannes contrôlées,
prétraitements appris, populations d'entraînement, calibration du seuil, protocole v4 figé, plis
groupés par famille, sélection robuste multi-graines, estimation imbriquée, règle d'arrêt, ensemble
de confirmation figé, indépendant et lu une seule fois, protocoles v1 à v3 conservés, cohérence
document par document des artefacts livrés.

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
from ml.models import FEATURE_NAMES, HISTORICAL_FEATURE_NAMES, FeatureRecord

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "ml" / "artifacts"
EVALUATION = ROOT / "ml" / "evaluation" / "v5"
HISTORICAL_PROTOCOL_SHA = "b3d7aafb80081b7299fb3e09523433e2aec7d553ddb8a10dc803f5c21723166d"
HISTORICAL_PROTOCOL_V4_SHA = "f1c81e8318ebb0d0d351306165ff36a25da65d94bd99d1d052961568f3d32399"
HISTORICAL_PROTOCOL_V3_SHA = "988446b0c815fbd47a80a34d42db3c98bee9b8d670e2abe889aa34851127c329"
HISTORICAL_PROTOCOL_V2_SHA = "ceec3d166e120ceadc215e0eeb331a471659c1d869be22a0dd420850121ffb71"


def _rows(n_normal=420, n_anomaly=70, seed=7, prefix="d", split_override=None):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_normal + n_anomaly):
        anomaly = i >= n_normal
        ht = float(rng.lognormal(7, 0.8)) * (500 if anomaly else 1)
        # Partitions de tailles différentes : une sélection lue sur le test serait détectée.
        split = split_override or ("train", "train", "train", "train", "validation", "validation", "test")[i % 7]
        subset = {"test": "gabarits_inedits" if i % 2 else "distribution_decalee",
                  "confirmation": "confirmation"}.get(split, "")
        vat = anomaly and i % 2 == 1  # une anomalie sur deux : TVA totale ≠ somme des ventilations
        rows.append({
            "doc_id": f"{prefix}{i}", "family_id": f"{prefix}f{i}", "origin": "SYNTHETIQUE_GENERE", "currency": "EUR",
            "label_anomalie": "1" if anomaly else "0",
            "anomaly_kind": ("TVA_INCOHERENTE" if vat else "MONTANTS_EXTREMES_COHERENTS") if anomaly else "",
            "generation_method": "ANOMALIE_INJECTEE" if anomaly else "NORMAL", "split": split,
            "evaluation_subset": subset, "profile_id": "EN16931_CORE_UBL_INVOICE", "syntax": "UBL",
            "document_type": "Invoice", "source_document_sha256": f"{prefix}{i:063d}"[-64:], "total_ht": f"{ht:.2f}",
            "total_tva": f"{ht * 0.2:.2f}", "taux_tva": "20", "ratio_tva_ht": "0.2",
            "nb_lignes": str(int(rng.integers(1, 10))),
            "ecart_tva_ventilations_ht": "0.1" if vat else "0", "nb_ventilations_tva": str(int(rng.integers(1, 3))),
            "compliance_status": "NON_COMPLIANT" if vat and i % 4 == 1 else "COMPLIANT",
            "template_id": f"gabarit-{i % 9}",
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
    return FeatureRecord(ht_d, tva_d, Decimal(rate), tva_d / ht_d, lines, Decimal("0"), 1, "XML", "UBL", "Invoice",
                         "EN16931_CORE_UBL_INVOICE", "a" * 64, currency)


def test_training_reproducible(tmp_path):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    config = dict(trainer.BASELINE_CONFIG, preprocessing="signed_log_pca")
    a = trainer.train_model(dataset, config, tmp_path / "a", threshold=-0.01)
    b = trainer.train_model(dataset, config, tmp_path / "b", threshold=-0.01)
    da, db = AnomalyDetector.load(tmp_path / "a"), AnomalyDetector.load(tmp_path / "b")
    matrix = trainer.feature_matrix(trainer.load_rows(dataset), da.feature_names)
    assert da.feature_names == HISTORICAL_FEATURE_NAMES  # la configuration de base garde les cinq features
    assert np.array_equal(da.score_vectors(matrix), db.score_vectors(matrix))
    assert a.parameters == b.parameters == config and a.model_sha256 == b.model_sha256
    assert trainer.BASELINE_CONFIG == {"n_estimators": 200, "contamination": "auto", "random_state": 42,
                                       "n_jobs": 1, "max_samples": "auto", "max_features": 1.0,
                                       "preprocessing": "raw", "population": "etiquette_0",
                                       "features": "historiques_5"}


def test_manifest_hash(trained):
    dataset, artifacts = trained
    manifest = json.loads((artifacts / "model_manifest.json").read_text(encoding="utf-8"))
    assert manifest["model_sha256"] == hashlib.sha256((artifacts / "model.joblib").read_bytes()).hexdigest()
    assert manifest["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    for key in ("sklearn_version", "python_version", "joblib_version", "numpy_version", "parameters",
                "feature_schema_sha256", "features", "reference_population", "score_convention", "status",
                "preprocessing_params", "threshold"):
        assert key in manifest
    expected = [r for r in trainer.load_rows(dataset) if r["split"] in ("train", "validation")
                and r["label_anomalie"] == "0"]
    assert manifest["reference_population"]["rows"] == len(expected)
    assert not list(artifacts.glob(".model_*")) and not list(artifacts.glob(".model_manifest*"))


def test_threshold_is_integrated_without_changing_the_convention(tmp_path):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "zero")
    trainer.train_model(dataset, trainer.BASELINE_CONFIG, tmp_path / "shifted", threshold=0.05)
    matrix = trainer.feature_matrix(trainer.load_rows(dataset), HISTORICAL_FEATURE_NAMES)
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
    H = HISTORICAL_FEATURE_NAMES
    with pytest.raises(ValueError):
        trainer.feature_matrix([{"total_ht": "nan", "total_tva": "1", "taux_tva": "1", "ratio_tva_ht": "1",
                                 "nb_lignes": "1"}], H)
    with pytest.raises(ValueError, match="FEATURE_SET_UNKNOWN"):
        trainer.feature_matrix([], ("total_ht",))
    row = {"total_ht": "1", "total_tva": "2", "taux_tva": "3", "ratio_tva_ht": "4", "nb_lignes": "5",
           "ecart_tva_ventilations_ht": "6", "nb_ventilations_tva": "7"}
    matrix = trainer.feature_matrix([row], H)
    assert matrix.tolist() == [[1.0, 2.0, 3.0, 4.0, 5.0]]
    assert trainer.feature_matrix([row]).tolist() == [[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]]  # ordre contractuel v2
    assert trainer.preprocess(trainer.feature_matrix([row]), "signed_log")[0, 5:].tolist() == [6.0, 7.0]
    assert trainer.feature_names({}) == H and trainer.feature_names({"features": "etendues_7"}) == FEATURE_NAMES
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
    assert reference == trainer.reference_population(rows, "etiquette_0")
    assert all(r["split"] in ("train", "validation") and r["label_anomalie"] == "0" and r["currency"] == "EUR"
               and r["origin"] == "SYNTHETIQUE_GENERE" and not r["evaluation_subset"] for r in reference)
    assert {r["split"] for r in reference} == {"train", "validation"}
    assert rows[0] not in reference and rows[1] not in reference and rows[2] not in reference
    everything = trainer.reference_population(rows, "tout_le_train")  # étiquettes ignorées, mêmes exclusions
    assert {r["label_anomalie"] for r in everything} == {"0", "1"} and set(map(id, reference)) < set(map(id, everything))
    assert len(everything) == len([r for r in rows[3:] if r["split"] in ("train", "validation")])
    assert not [r for r in everything if r["split"] == "test"]
    with pytest.raises(ValueError, match="POPULATION_UNKNOWN"):
        trainer.reference_population(rows, "validation")


def test_folds_are_grouped_by_family_stratified_and_deterministic():
    rows = trainer.development_rows(_rows())
    for r in rows[::3]:  # familles de plusieurs documents
        r["family_id"] = "shared-" + r["family_id"][-2:]
    folds = trainer.assign_folds(rows)
    assert folds == trainer.assign_folds(rows) and set(folds) == set(range(trainer.N_FOLDS))
    by_family = {}
    for r, f in zip(rows, folds):
        by_family.setdefault(r["family_id"], set()).add(f)
    assert all(len(v) == 1 for v in by_family.values())
    positives = [sum(1 for r, f in zip(rows, folds) if f == k and r["label_anomalie"] == "1") for k in range(5)]
    mean = sum(positives) / len(positives)  # stratification approchée : les familles ne sont jamais coupées
    assert all(0.5 * mean <= p <= 1.5 * mean for p in positives)
    assert {r["split"] for r in rows} == {"train", "validation"}


def test_out_of_fold_scores_never_train_on_the_scored_fold_and_ignore_labels():
    rows = trainer.development_rows(_rows())
    folds = trainer.assign_folds(rows)
    config = dict(trainer.BASELINE_CONFIG, population="tout_le_train")
    scores = trainer.oof_scores(rows, folds, config, 42)
    flipped = [dict(r, label_anomalie="0" if r["label_anomalie"] == "1" else "1") for r in rows]
    assert np.array_equal(trainer.oof_scores(flipped, folds, config, 42), scores)  # étiquettes jamais lues
    assert not np.array_equal(trainer.oof_scores(rows, folds, trainer.BASELINE_CONFIG, 42), scores)
    seen = []
    original = trainer.fit_on
    def spy(population, cfg):
        seen.append({r["doc_id"] for r in population})
        return original(population, cfg)
    import unittest.mock
    with unittest.mock.patch.object(trainer, "fit_on", spy):
        trainer.oof_scores(rows, folds, config, 42)
    for k, ids in enumerate(seen):
        assert not ids & {r["doc_id"] for r, f in zip(rows, folds) if f == k}


def test_robust_selection_uses_the_worst_seed_then_ap_then_simplest():  # noqa: C901
    def res(config, recalls, ap):
        return {"config": config, "robust_recall": min(recalls), "mean_average_precision": ap}
    simple = dict(trainer.BASELINE_CONFIG, n_estimators=500, max_samples=256)
    complex_ = dict(trainer.BASELINE_CONFIG, n_estimators=1000, max_samples=1024, preprocessing="signed_log")
    assert trainer.choose([res(complex_, [0.9, 0.7], 0.95), res(simple, [0.8, 0.8], 0.5)])["config"] == simple
    assert trainer.choose([res(complex_, [0.8, 0.8], 0.9), res(simple, [0.8, 0.8], 0.9)])["config"] == simple
    assert trainer.choose([res(simple, [0.8, 0.9], 0.7), res(complex_, [0.8, 0.85], 0.9)])["config"] == complex_
    other_pop = dict(simple, population="tout_le_train")
    assert trainer.choose([res(other_pop, [0.8], 0.9), res(simple, [0.8], 0.9)])["config"] == simple
    assert len(trainer.SEARCH_SPACE) == 32 and len({json.dumps(c, sort_keys=True) for c in trainer.SEARCH_SPACE}) == 32
    assert {c["features"] for c in trainer.SEARCH_SPACE} == {"etendues_7"}
    reference = trainer.V4_SELECTED_CONFIG  # configuration retenue en v4, cinq features, sans recherche
    assert reference["features"] == "historiques_5" and reference not in trainer.SEARCH_SPACE
    assert dict(reference, features="etendues_7") in trainer.SEARCH_SPACE  # même grille, mêmes paramètres
    assert trainer.PROTOCOL["search_budget"]["configurations"] == 33


def test_cv_evaluate_reports_every_seed_and_a_median_threshold():
    rows = trainer.development_rows(_rows())
    folds = trainer.assign_folds(rows)
    result = trainer.cv_evaluate(rows, folds, dict(trainer.BASELINE_CONFIG, n_estimators=50))
    assert [s["seed"] for s in result["per_seed"]] == list(trainer.SELECTION_SEEDS)
    recalls = [s["recall_under_constraints"] for s in result["per_seed"]]
    assert result["robust_recall"] == min(recalls) and result["mean_recall"] == pytest.approx(np.mean(recalls))
    assert result["threshold"] == np.median([s["calibration"]["threshold"] for s in result["per_seed"]])
    assert all(s["pooled_at_threshold"]["n"] == len(rows) and len(s["per_fold_at_threshold"]) == 5
               for s in result["per_seed"])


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
    assert trainer.zscore_scores(stats, matrix, HISTORICAL_FEATURE_NAMES).tolist() == [-2.0, -3.0]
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
                and r["label_anomalie"] in ("0", "1")}
    assert set(predicted) == expected
    ordered = sorted(predicted)
    scores = detector.score_vectors(trainer.feature_matrix([rows[d] for d in ordered], detector.feature_names))
    for doc_id, value in zip(ordered, scores):
        p, r = predicted[doc_id], rows[doc_id]
        assert (p["label_anomalie"], p["split"], p["family_id"], p["profile_id"]) == \
            (r["label_anomalie"], r["split"], r["family_id"], r["profile_id"]), doc_id
        assert abs(float(p["score"]) - value) <= 1e-8 and int(p["is_suspect"]) == int(value < 0), doc_id


def _confirmation(tmp_path, **kwargs):
    path = _write(_rows(n_normal=140, n_anomaly=20, seed=11, prefix="c", split_override="confirmation", **kwargs),
                  tmp_path / "confirmation.csv")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_confirmation_is_checked_for_integrity_and_independence(tmp_path):
    rows = _rows()
    path, sha = _confirmation(tmp_path)
    loaded = trainer.load_confirmation(path, sha, rows)
    assert len(loaded) == 160 and {r["split"] for r in loaded} == {"confirmation"}
    with pytest.raises(ValueError, match="CONFIRMATION_CHANGED"):
        trainer.load_confirmation(path, "0" * 64, rows)
    shared = _confirmation(tmp_path)[0]
    data = trainer.load_rows(shared)
    data[0]["family_id"] = rows[0]["family_id"]
    _write(data, shared)
    with pytest.raises(ValueError, match="CONFIRMATION_NOT_INDEPENDENT"):
        trainer.load_confirmation(shared, hashlib.sha256(shared.read_bytes()).hexdigest(), rows)
    data[0]["family_id"], data[0]["split"] = "cf0", "test"
    _write(data, shared)
    with pytest.raises(ValueError, match="CONFIRMATION_SPLIT_INVALID"):
        trainer.load_confirmation(shared, hashlib.sha256(shared.read_bytes()).hexdigest(), rows)


SMALL_SPACE = [dict(trainer.BASELINE_CONFIG, n_estimators=60, max_samples=128, features="etendues_7"),
               dict(trainer.BASELINE_CONFIG, n_estimators=60, max_samples=128, population="tout_le_train",
                    features="etendues_7")]
SMALL_REFERENCE = dict(trainer.BASELINE_CONFIG, n_estimators=60, max_samples=128, population="tout_le_train")


def test_stopping_rule_leaves_the_confirmation_unread(tmp_path, monkeypatch):
    rows = _rows()
    dataset = _write(rows, tmp_path / "dataset.csv")
    monkeypatch.setattr(trainer, "BASELINE_CONFIG", dict(SMALL_REFERENCE, population="etiquette_0"))
    monkeypatch.setattr(trainer, "V4_SELECTED_CONFIG", SMALL_REFERENCE)
    monkeypatch.setattr(trainer, "QUALIFICATION", dict(trainer.QUALIFICATION, recall_min=1.01))
    monkeypatch.setattr(trainer, "load_confirmation", lambda *a: pytest.fail("confirmation lue malgré l'arrêt"))
    result = trainer.run_experiment(dataset, tmp_path / "artifacts", tmp_path / "evaluation", tmp_path / "absent.csv",
                                    "0" * 64, search_space=SMALL_SPACE)
    assert result["confirmation"]["evaluations"] == 0 and not result["gate"]["open"]
    assert result["qualification"]["verdict"] == "NON_QUALIFIE"
    assert result["qualification"]["reason"] == "REGLE_D_ARRET"
    assert not (tmp_path / "evaluation" / "confirmation_predictions.csv").exists()


def test_run_experiment_end_to_end_selects_on_development_folds_only(tmp_path, monkeypatch):
    rows = _rows()
    dataset = _write(rows, tmp_path / "dataset.csv")
    confirmation, confirmation_sha = _confirmation(tmp_path)
    monkeypatch.setattr(trainer, "BASELINE_CONFIG", dict(SMALL_REFERENCE, population="etiquette_0"))
    monkeypatch.setattr(trainer, "V4_SELECTED_CONFIG", SMALL_REFERENCE)
    monkeypatch.setattr(trainer, "QUALIFICATION", dict(trainer.QUALIFICATION, recall_min=0.0, accuracy_min=0.0,
                                                       precision_min=0.0, false_positive_rate_max=1.0))
    result = trainer.run_experiment(dataset, tmp_path / "artifacts", tmp_path / "evaluation", confirmation,
                                    confirmation_sha, search_space=SMALL_SPACE)
    development = trainer.development_rows(rows)
    experiments = json.loads((tmp_path / "evaluation" / "experiments.json").read_text(encoding="utf-8"))
    assert [e["config"] for e in experiments] == [SMALL_REFERENCE] + SMALL_SPACE
    assert all(s["pooled_at_threshold"]["n"] == len(development) for e in experiments for s in e["per_seed"])
    assert result["development"]["documents"] == len(development)
    assert not {r["split"] for r in development} - {"train", "validation"}
    assert result["nested_estimate"]["pooled"]["n"] == len(development)
    assert len(result["nested_estimate"]["by_outer_fold"]) == trainer.N_FOLDS
    assert result["gate"]["open"] and result["confirmation"]["evaluations"] == 1
    assert result["confirmation"]["metrics"]["n"] == 160
    assert result["qualification"]["verdict"] == trainer.qualification_verdict(result["confirmation"]["metrics"])["verdict"]
    assert result["protocol_sha256"] == hashlib.sha256(trainer.protocol_text().encode()).hexdigest()
    folds = trainer.load_rows(tmp_path / "evaluation" / "folds.csv")
    assert hashlib.sha256((tmp_path / "evaluation" / "folds.csv").read_bytes()).hexdigest() == result["folds_sha256"]
    assert [r["doc_id"] for r in folds] == [r["doc_id"] for r in development]
    detector = AnomalyDetector.load(tmp_path / "artifacts")
    assert not isinstance(detector, str)
    assert detector.manifest["threshold"]["decision_offset_shift"] == result["threshold"]["threshold"]
    assert detector.manifest["parameters"]["random_state"] == trainer.DELIVERED_SEED
    by_id = {r["doc_id"]: r for r in rows}
    _assert_predictions_match(_predictions(tmp_path / "evaluation" / "historical_test_predictions.csv"), by_id,
                              detector, "test")
    predicted = _predictions(tmp_path / "evaluation" / "confirmation_predictions.csv")
    _assert_predictions_match(predicted, {r["doc_id"]: r for r in trainer.load_rows(confirmation)}, detector,
                              "confirmation")
    assert "historique" in result["historical"]["dataset_test"]["status"]
    assert detector.feature_names == FEATURE_NAMES and result["feature_names"] == list(FEATURE_NAMES)
    labels = np.array([int(r["label_anomalie"]) for r in development])
    gaps = np.array([r["ecart_tva_ventilations_ht"] != "0" for r in development])
    assert result["controle_ecart"]["tp"] == int((gaps & (labels == 1)).sum())
    assert result["controle_ecart"]["fp"] == int((gaps & (labels == 0)).sum()) == 0
    attribution = result["attribution_development"]
    assert set(attribution["overall"]) == {"if_historiques_5", "if_etendues_7", "controle_ecart", "if_7_sans_ecart",
                                           "if_7_ou_controle", "regles_executees", "if_7_ou_regles"}
    assert attribution["by_kind"]["TVA_INCOHERENTE"]["controle_ecart"] == attribution["by_kind"]["TVA_INCOHERENTE"]["n"]
    assert attribution["by_kind"]["MONTANTS_EXTREMES_COHERENTS"]["controle_ecart"] == 0
    assert attribution["by_kind"]["TVA_INCOHERENTE"]["if_7_sans_ecart"] == 0  # jamais attribué au modèle seul
    rules = sum(1 for r in development if r["compliance_status"] == "NON_COMPLIANT")
    assert attribution["overall"]["regles_executees"]["flagged"] == rules
    assert result["template_sensitivity"]["groups"] == "template_id"
    assert result["development"]["group_checks"]["documents"] == len(development)
    assert "attribution" in result["confirmation"]


def test_historical_protocols_v1_to_v4_are_preserved():
    data = trainer.HISTORICAL_PROTOCOL.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == HISTORICAL_PROTOCOL_SHA
    assert (ROOT / "ml" / "evaluation" / "evaluation.json").is_file()
    v2 = trainer.HISTORICAL_PROTOCOL_V2.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(v2).hexdigest() == HISTORICAL_PROTOCOL_V2_SHA
    v3 = trainer.HISTORICAL_PROTOCOL_V3.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(v3).hexdigest() == HISTORICAL_PROTOCOL_V3_SHA
    v4 = trainer.HISTORICAL_PROTOCOL_V4.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(v4).hexdigest() == HISTORICAL_PROTOCOL_V4_SHA
    for version in ("v2", "v3", "v4"):  # résultats historiques conservés tels quels
        evaluation = json.loads((ROOT / "ml" / "evaluation" / version / "evaluation.json").read_text(encoding="utf-8"))
        assert evaluation["qualification"]["verdict"] == "NON_QUALIFIE"
    v1_confirmation = ROOT / "ml" / "data" / "confirmation" / "confirmation.csv"
    assert trainer.sha256_file(v1_confirmation) == trainer.CONFIRMATION_V1_SHA256


def test_shipped_confirmation_set_is_frozen_and_independent():
    path = trainer.CONFIRMATION
    assert trainer.sha256_file(path) == trainer.CONFIRMATION_SHA256 == trainer.PROTOCOL["confirmation"]["sha256"]
    dataset = trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv")
    rows = trainer.load_confirmation(path, trainer.CONFIRMATION_SHA256, dataset)
    previous = trainer.load_rows(trainer.HISTORICAL_CONFIRMATION_V1)
    manifest = json.loads((path.parent / "confirmation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["files"]["confirmation.csv"] == trainer.CONFIRMATION_SHA256 and len(rows) == manifest["counts"]["rows"]
    assert all(v == 0 for k, v in manifest["independence"].items() if isinstance(v, int))
    assert manifest["generator_sha256_lf"] == __import__("ml.data_generator", fromlist=["x"]).text_sha256(
        ROOT / "ml" / "confirmation_generator.py")
    others = dataset + previous
    assert not {r["source_document_sha256"] for r in rows} & {r["source_document_sha256"] for r in others}
    assert not {r["family_id"] for r in rows} & {r["family_id"] for r in others}
    assert len({r["family_id"] for r in rows}) == len(rows)  # un document par famille
    dev_templates = {r["template_id"] for r in dataset if r["split"] != "test" and r["template_id"]}
    assert not dev_templates & {r["template_id"] for r in rows}
    H = HISTORICAL_FEATURE_NAMES  # règle d'indépendance figée sur les cinq valeurs historiques
    dev_vectors = {tuple(r[n] for n in H) for r in dataset if r["split"] != "test"}
    assert not dev_vectors & {tuple(r[n] for n in H) for r in rows}
    assert all(r[n] != "" for r in rows for n in FEATURE_NAMES)  # réextraite selon le schéma v2
    assert manifest["generated_xml"]["sha256_of_listing"] == trainer.PROTOCOL["confirmation"]["xml_listing_sha256"]
    assert {r["profile_id"] for r in rows if r["label_anomalie"] == "1"} == {r["profile_id"] for r in dataset}


def test_shipped_model_matches_its_manifest_and_published_evaluation():
    """Avant le 22/11/2026 : le modèle livré (`ml/artifacts/`) était l'Isolation Forest v5. Après l'adoption du
    Random Forest v6, ce même modèle (octets identiques) est conservé dans `ml/evaluation/v5/delivered_model/` et
    reste vérifié ici contre son manifeste et son évaluation ; le modèle livré est vérifié par
    `tests/test_random_forest_detector.py`, qui déclare ce prédécesseur (`previous_model`)."""
    detector = AnomalyDetector.load(EVALUATION / "delivered_model")
    assert not isinstance(detector, str), detector
    manifest = detector.manifest
    shipped = json.loads((SHIPPED / "model_manifest.json").read_text(encoding="utf-8"))
    assert shipped["previous_model"]["model_sha256"] == manifest["model_sha256"]
    assert shipped["previous_model"]["model_version"] == manifest["model_version"] and shipped["method"] == "random_forest"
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
    assert hashlib.sha256((EVALUATION / "folds.csv").read_bytes()).hexdigest() == evaluation["folds_sha256"] \
        == manifest["folds_sha256"]
    rows = {r["doc_id"]: r for r in trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv")}
    _assert_predictions_match(_predictions(EVALUATION / "historical_test_predictions.csv"), rows, detector, "test")
    assert evaluation["confirmation"]["sha256"] == trainer.CONFIRMATION_SHA256
    if evaluation["confirmation"]["evaluations"] == 1:
        confirmation = {r["doc_id"]: r for r in trainer.load_rows(trainer.CONFIRMATION)}
        _assert_predictions_match(_predictions(EVALUATION / "confirmation_predictions.csv"), confirmation, detector,
                                  "confirmation")
        assert evaluation["qualification"]["verdict"] == \
            trainer.qualification_verdict(evaluation["confirmation"]["metrics"])["verdict"]
    else:
        assert evaluation["qualification"]["reason"] == "REGLE_D_ARRET" and not evaluation["gate"]["open"]
