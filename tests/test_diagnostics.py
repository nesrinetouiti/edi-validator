"""Diagnostic de surapprentissage du candidat Random Forest (annexe v6) : métriques définies, sous-échantillonnage
par familles, composantes connexes, seuils sans fuite et protocole figé."""
from __future__ import annotations

import json

import numpy as np
import pytest

from ml import diagnostics as D


def test_defined_metrics_equations_and_counts():
    y = np.array([1, 1, 1, 0, 0, 0, 0, 0])
    flags = np.array([1, 1, 0, 1, 0, 0, 0, 0], dtype=bool)
    scores = np.array([0.9, 0.8, 0.3, 0.7, 0.2, 0.1, 0.05, 0.0])
    m = D.defined_metrics(y, flags, scores)
    assert (m["tp"], m["fp"], m["tn"], m["fn"]) == (2, 1, 4, 1)
    assert m["accuracy"] == pytest.approx(6 / 8)
    assert m["precision"] == pytest.approx(2 / 3)
    assert m["recall"] == pytest.approx(2 / 3)
    assert m["f1"] == pytest.approx(2 * 2 / (2 * 2 + 1 + 1))
    assert m["false_positive_rate"] == pytest.approx(1 / 5)
    assert m["balanced_accuracy"] == pytest.approx((2 / 3 + 4 / 5) / 2)
    assert m["average_precision"] is not None and m["roc_auc"] is not None


def test_undefined_metrics_are_declared_not_invented():
    m = D.defined_metrics(np.array([0, 0, 0]), np.array([False, False, False]))
    assert m["precision"] is None and m["recall"] is None and m["f1"] is None
    assert m["average_precision"] is None and "binaire" in m["ranking_metrics_note"]
    m2 = D.defined_metrics(np.array([1, 0]), np.array([True, False]))
    assert m2["average_precision"] is None


def _rows(n_fam=40, per=3):
    rows = []
    for f in range(n_fam):
        for i in range(per):
            rows.append({"doc_id": f"d{f}-{i}", "family_id": f"F{f}", "label_anomalie": "1" if (f % 5 == 0 and i == 1) else "0",
                         "template_id": f"T{f % 4}", "source_document_sha256": f"s{f}-{i}",
                         **{n: str(f * 10 + i) for n in D.FEATURE_NAMES}})
    return rows


def test_subsample_keeps_whole_families_and_both_strata():
    rows = _rows()
    sub = D.subsample_families(rows, 0.25, 42)
    fams = {r["family_id"] for r in sub}
    for f in fams:
        assert sum(r["family_id"] == f for r in sub) == 3  # familles entières
    assert any(int(r["label_anomalie"]) for r in sub) and len(fams) < 40
    assert D.subsample_families(rows, 0.25, 42) == sub
    assert D.subsample_families(rows, 1.0, 42) == rows


def test_connected_components_join_family_template_and_vectors():
    rows = _rows(n_fam=8, per=1)
    comps = D.connected_components(rows)
    assert len(set(comps)) == 4  # quatre gabarits, familles mono-document
    rows[1]["template_id"] = "T0"  # famille F1 déplacée vers le gabarit de F0
    rows.append(dict(rows[2], doc_id="x", template_id="T0"))  # F2 sur deux gabarits : relie T0 et T2
    comps = D.connected_components(rows)
    by_doc = dict(zip([r["doc_id"] for r in rows], comps))
    assert by_doc["d0-0"] == by_doc["d1-0"] == by_doc["d2-0"]


def test_internal_threshold_never_reads_evaluated_labels(monkeypatch):
    seen = []

    def fake_oof(rows, folds, config, seed, exclude_kind=None):
        seen.append({r["doc_id"] for r in rows})
        return np.linspace(0, 1, len(rows))

    monkeypatch.setattr(D.MC, "oof_scores", fake_oof)
    rows = _rows()
    train, test = rows[:60], rows[60:]
    monkeypatch.setattr(D.MC, "fit", lambda config, train_rows, seed: {"train": train_rows})
    monkeypatch.setattr(D.MC, "score", lambda fitted, rs: np.zeros(len(rs)))
    D.evaluate_split(train, test, {"method": "random_forest"}, 42, 7)
    assert seen and all(s <= {r["doc_id"] for r in train} for s in seen)


def test_protocol_frozen_and_change_refused(tmp_path):
    sha = D.freeze_protocol(tmp_path)
    assert sha == D.freeze_protocol(tmp_path)
    (tmp_path / D.PROTOCOL_FILE).write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="PROTOCOL_CHANGED"):
        D.freeze_protocol(tmp_path)


def test_protocol_forbids_confirmation_use_and_selection():
    text = D.protocol_text()
    data = json.loads(text)
    assert "aucune prédiction ni étiquette" in data["population"]
    assert "aucune recherche" in data["stopping_rule"]
    assert data["candidate"]["model_sha256"].startswith("6ea45be4")


def test_decision_rules_flag_a_large_gap_only_when_minima_fail():
    base = {"recall": 0.95, "precision": 0.97, "false_positive_rate": 0.002}
    result = {"D1_train_vs_heldout": {"summary": {"average_precision": {"train_mean": 1.0, "heldout_mean": 0.9}},
                                      "pooled_heldout_at_internal_thresholds": base},
              "D2_learning_curve": {"fractions": [{"heldout_average_precision": 0.9}, {"heldout_average_precision": 0.95}]},
              "D3_seed_stability": {"range": {"recall": [0.95, 0.97], "precision": [0.96, 0.98]}},
              "D6_unseen_templates": {"purged_template_folds": {"pooled": base}}}
    assert D.decisions(result)["any_defect"] is False
    result["D1_train_vs_heldout"]["pooled_heldout_at_internal_thresholds"] = dict(base, recall=0.7)
    assert D.decisions(result)["overfitting_defect"] is True


def test_bounds_rule_learns_only_training_normals():
    train = _rows(n_fam=10, per=2)
    for r in train:
        if r["label_anomalie"] == "1":
            for n in D.FEATURE_NAMES:
                r[n] = "100000"  # une anomalie extrême dans l'entraînement ne doit pas élargir les bornes
    test = [dict(train[0], doc_id="t1"), dict(train[0], doc_id="t2", **{D.FEATURE_NAMES[0]: "99999"})]
    flags = D.bounds_flags(train, test)
    assert flags.tolist() == [False, True]
    pct = D.bounds_flags(train, test, (10.0, 90.0))
    assert pct[1]


def test_bounds_protocol_frozen_and_forbids_confirmation(tmp_path):
    sha = D.freeze_bounds_protocol(tmp_path)
    assert sha == D.freeze_bounds_protocol(tmp_path)
    assert "confirmation : ni étiquette ni prédiction" in D.BOUNDS_PROTOCOL["population"]
    assert "non utilisée" in D.BOUNDS_PROTOCOL["population"]
    (tmp_path / D.BOUNDS_PROTOCOL_FILE).write_text("{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="PROTOCOL_CHANGED"):
        D.freeze_bounds_protocol(tmp_path)


def test_zscore_reference_check_detects_a_mismatch(tmp_path):
    good = D.b_zscore_reference()
    assert good["all_match"] and good["rows_recomputed"] == good["features"]["total_ht"]["n_shipped"]
    stats = json.loads((D.ROOT / "ml" / "artifacts" / "feature_stats.json").read_text(encoding="utf-8"))
    stats["features"]["total_ht"]["mean"] += 1.0
    (tmp_path / "s.json").write_text(json.dumps(stats), encoding="utf-8")
    assert D.b_zscore_reference(stats_path=tmp_path / "s.json")["all_match"] is False
