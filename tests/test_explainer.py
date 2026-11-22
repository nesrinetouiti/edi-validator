"""Explications SHAP du Random Forest livré : correction (cas analytiques, référence indépendante par permutations,
shap.ExactExplainer), additivité contrôlée sans redistribution, unités et signes (p_anomalie / score centré), fond
empreinté issu du développement, indisponibilités typées et absence d'effet sur les prédictions."""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import numpy as np
import pytest

from ml import explainer as E
from ml import trainer
from ml.detector import AnomalyDetector
from ml.models import FEATURE_NAMES
from tests.test_random_forest_detector import record_from_row

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "ml" / "artifacts"
D = len(FEATURE_NAMES)


def permutation_reference(f, x, bg):
    """Référence indépendante : moyenne des contributions marginales sur les 7! ordres, hybrides construits un à un."""
    cache = {}

    def v(S):
        key = frozenset(S)
        if key not in cache:
            H = bg.copy()
            for j in S:
                H[:, j] = x[j]
            cache[key] = float(np.mean(f(H)))
        return cache[key]

    phi = np.zeros(D)
    for order in itertools.permutations(range(D)):
        S = []
        for j in order:
            before = v(S)
            S.append(j)
            phi[j] += v(S) - before
    return phi / math.factorial(D)


@pytest.fixture(scope="module")
def shipped():
    det = AnomalyDetector.load(SHIPPED)
    assert not isinstance(det, str), det
    exp = E.ShapExplainer.load(det, SHIPPED)
    assert not isinstance(exp, str), exp
    rows = trainer.load_rows(ROOT / "ml" / "data" / "dataset.csv")
    dev = trainer.development_rows(rows)
    return det, exp, rows, dev


def test_linear_model_matches_closed_form():
    rng = np.random.default_rng(1)
    bg, x, w = rng.normal(size=(50, D)), rng.normal(size=D), np.arange(1.0, D + 1)
    phi, base, fx = E.exact_interventional_shap(lambda A: A @ w, x, bg)
    assert np.allclose(phi, w * (x - bg.mean(axis=0)), atol=1e-12)
    assert base == pytest.approx(float(np.mean(bg @ w))) and fx == pytest.approx(float(x @ w))


def test_interaction_model_matches_closed_form():
    rng = np.random.default_rng(2)
    bg, x = rng.normal(size=(40, D)), rng.normal(size=D)
    phi, _b, _f = E.exact_interventional_shap(lambda A: A[:, 0] * A[:, 1], x, bg)
    v0, v1 = x[0] * bg[:, 1].mean(), bg[:, 0].mean() * x[1]
    ve, vn = np.mean(bg[:, 0] * bg[:, 1]), x[0] * x[1]
    assert phi[0] == pytest.approx(0.5 * (v0 - ve) + 0.5 * (vn - v1), abs=1e-12)
    assert phi[1] == pytest.approx(0.5 * (v1 - ve) + 0.5 * (vn - v0), abs=1e-12)
    assert np.allclose(phi[2:], 0.0, atol=1e-15)  # caractéristiques sans effet : contribution nulle


def test_dummy_symmetry_and_nonlinear_against_permutation_reference():
    rng = np.random.default_rng(3)
    bg, x = rng.normal(size=(30, D)), rng.normal(size=D)
    f = lambda A: np.maximum(A[:, 2], A[:, 5]) + (A[:, 3] > 0)
    assert np.allclose(E.exact_interventional_shap(f, x, bg)[0], permutation_reference(f, x, bg), atol=1e-12)
    sym = lambda A: A[:, 0] + A[:, 1]
    xs = x.copy()
    xs[1] = xs[0]
    bgs = bg.copy()
    bgs[:, 1] = bgs[:, 0]
    phi = E.exact_interventional_shap(sym, xs, bgs)[0]
    assert phi[0] == pytest.approx(phi[1], abs=1e-14)


def test_shipped_rf_matches_independent_reference_and_exact_explainer(shipped):
    det, exp, _rows, dev = shipped
    X = trainer.feature_matrix(dev, FEATURE_NAMES)
    xs = X[np.random.default_rng(7).choice(len(X), 4, replace=False)]
    f = det.anomaly_probability
    ded = np.array([E.exact_interventional_shap(f, x, exp.background)[0] for x in xs])
    for x, phi in zip(xs, ded):
        assert np.allclose(phi, permutation_reference(f, x, exp.background), atol=1e-12)
    values, base = E.exact_explainer_reference(f, exp.background, xs, exact_invariants=True)
    assert np.allclose(values, ded, atol=1e-12)
    assert np.allclose(base, f(exp.background).mean(), atol=1e-12)


def test_exact_explainer_gap_is_explained_by_isclose_invariants(shipped):
    det, exp, _rows, dev = shipped
    X = trainer.feature_matrix(dev, FEATURE_NAMES)
    xs = X[np.random.default_rng(7).choice(len(X), 60, replace=False)]
    f = det.anomaly_probability
    ded = np.array([E.exact_interventional_shap(f, x, exp.background)[0] for x in xs])
    default, _ = E.exact_explainer_reference(f, exp.background, xs, exact_invariants=False)
    deviating = np.abs(default - ded).max(axis=1) > 1e-12
    close_not_equal = np.array([(np.isclose(x, exp.background) & (x != exp.background)).any() for x in xs])
    assert deviating.any()  # écart réel de la bibliothèque avec son test d'égalité approchée
    assert not (deviating & ~close_not_equal).any()  # ... seulement là où une valeur est « proche » sans être égale
    fixed, _ = E.exact_explainer_reference(f, exp.background, xs, exact_invariants=True)
    assert np.abs(fixed - ded).max() < 1e-12


def test_shipped_explanation_units_signs_and_additivity(shipped):
    det, exp, _rows, dev = shipped
    anomaly = next(r for r in dev if r["label_anomalie"] == "1")
    res = exp.explain(record_from_row(anomaly))
    assert res.available and res.method == E.METHOD and res.output == "p_anomalie"
    p = float(det.anomaly_probability(trainer.feature_matrix([anomaly], FEATURE_NAMES))[0])
    assert res.model_output == p and res.score == pytest.approx(res.probability_threshold - p, abs=1e-15)
    assert res.score == pytest.approx(det.detect(record_from_row(anomaly)).score, abs=1e-15)
    total_p = sum(c.contribution_probability for c in res.contributions)
    assert abs(res.base_value + total_p - p) <= E.ADDITIVITY_TOLERANCE and res.additivity_error <= 1e-9
    total_s = sum(c.contribution_score for c in res.contributions)
    assert res.probability_threshold - res.base_value + total_s == pytest.approx(res.score, abs=1e-9)
    assert all(c.contribution_score == -c.contribution_probability for c in res.contributions)
    mags = [abs(c.contribution_probability) for c in res.contributions]
    assert mags == sorted(mags, reverse=True) and {c.feature for c in res.contributions} == set(FEATURE_NAMES)
    json.dumps(res.to_public_dict(), ensure_ascii=False)


def test_explanation_does_not_change_predictions(shipped):
    det, exp, _rows, dev = shipped
    X = trainer.feature_matrix(dev[:50], FEATURE_NAMES)
    before = det.score_vectors(X).copy()
    for r in dev[:5]:
        exp.explain(record_from_row(r))
    assert np.array_equal(before, det.score_vectors(X))


def test_background_is_fixed_stratified_from_development_and_hashed(shipped):
    det, exp, rows, _dev = shipped
    chosen = E.background_rows(rows)
    assert len(chosen) == E.BACKGROUND_ROWS and chosen == E.background_rows(rows)
    dev_ids = {r["doc_id"] for r in trainer.development_rows(rows)}
    assert {r["doc_id"] for r in chosen} <= dev_ids  # jamais le test, jamais une confirmation
    text = E.background_text(chosen)
    import hashlib
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == det.manifest["shap"]["background_sha256"]
    assert (SHIPPED / E.BACKGROUND_FILE).read_bytes().replace(b"\r\n", b"\n") == text.encode("utf-8")
    profiles = {r["profile_id"] for r in chosen}
    assert len(profiles) == 6 and any(r["label_anomalie"] == "1" for r in chosen)


def test_unavailable_paths_are_typed(shipped, tmp_path, monkeypatch):
    det, exp, _rows, dev = shipped
    assert exp.explain(None).reason == E.FEATURES_UNAVAILABLE
    assert exp.explain(record_from_row(dev[0], currency="USD")).reason == E.OUT_OF_DOMAIN
    assert E.ShapExplainer.load("MODEL_MISSING") == E.SHAP_NOT_APPLICABLE
    assert E.ShapExplainer.load(det, tmp_path) == E.SHAP_BACKGROUND_MISSING
    (tmp_path / E.BACKGROUND_FILE).write_text("doc_id\nx\n", encoding="utf-8")
    assert E.ShapExplainer.load(det, tmp_path) == E.SHAP_BACKGROUND_CORRUPT
    assert E.explain_with("SHAP_BACKGROUND_MISSING", record_from_row(dev[0])).available is False
    broken = E.ShapExplainer(det, exp.background, exp.background_sha256)
    monkeypatch.setattr(broken, "detector", type("D", (), {"model_version": "v", "domain_currency": "EUR",
                                                         "feature_names": det.feature_names,
                                                         "anomaly_probability": staticmethod(lambda m: 1 / 0)})())
    assert broken.explain(record_from_row(dev[0])).reason == E.SHAP_COMPUTATION_ERROR


def test_additivity_failure_is_refused_not_redistributed(shipped, monkeypatch):
    det, exp, _rows, dev = shipped
    calls = {"n": 0}

    def drifting(m):
        calls["n"] += 1
        return det.anomaly_probability(m) + (0.01 if calls["n"] > 1 else 0.0)  # sortie incohérente entre appels

    fake = type("D", (), {"model_version": "v", "domain_currency": "EUR", "feature_names": det.feature_names,
                          "anomaly_probability": staticmethod(drifting)})()
    broken = E.ShapExplainer(det, exp.background, exp.background_sha256)
    monkeypatch.setattr(broken, "detector", fake)
    res = broken.explain(record_from_row(dev[0]))
    assert res.available is False and res.reason == E.SHAP_ADDITIVITY_FAILED and res.contributions == ()


def test_isolation_forest_detector_gets_no_shap(tmp_path):
    assert E.ShapExplainer.load(type("D", (), {"method": "isolation_forest"})()) == E.SHAP_NOT_APPLICABLE


def test_library_tree_shap_uses_the_whole_background(shipped):
    det, exp, _rows, dev = shipped
    X = trainer.feature_matrix(dev[:3], FEATURE_NAMES)
    _values, base = E.library_tree_shap(det._model, exp.background, X)
    assert base == pytest.approx(float(det.anomaly_probability(exp.background).mean()), abs=1e-12)  # aucun sous-échantillonnage


def test_well_formed_but_altered_background_is_refused_by_its_hash(shipped, tmp_path):
    det, _exp, _rows, _dev = shipped
    text = (SHIPPED / E.BACKGROUND_FILE).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    lines = text.splitlines()
    cells = lines[1].split(",")
    cells[3] = str(float(cells[3]) + 0.01)  # total_ht modifié : forme et types valides, empreinte différente
    lines[1] = ",".join(cells)
    (tmp_path / E.BACKGROUND_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert E.ShapExplainer.load(det, tmp_path) == E.SHAP_BACKGROUND_CORRUPT
    (tmp_path / E.BACKGROUND_FILE).write_text(text, encoding="utf-8")
    assert not isinstance(E.ShapExplainer.load(det, tmp_path), str)
