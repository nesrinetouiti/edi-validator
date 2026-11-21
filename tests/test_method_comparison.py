"""Comparaison de méthodes (protocole v6) : populations d'entraînement de chaque méthode, absence de fuite
entre plis, convention des scores, sélection, familles inconnues, gel du candidat et lecture unique de la
confirmation. Données synthétiques construites ici ; aucun artefact livré n'est réécrit."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from ml import method_comparison as mc
from ml import trainer as T
from ml.models import FEATURE_SETS


def _rows(n_normal=360, n_anomaly=60, seed=3, prefix="d", split_override=None):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_normal + n_anomaly):
        anomaly = i >= n_normal
        vat = anomaly and i % 2 == 1
        ht = float(rng.lognormal(7, 0.6)) * (400 if anomaly and not vat else 1)
        split = split_override or ("train", "train", "train", "train", "validation", "validation", "test")[i % 7]
        rows.append({
            "doc_id": f"{prefix}{i}", "family_id": f"{prefix}f{i}", "origin": "SYNTHETIQUE_GENERE", "currency": "EUR",
            "label_anomalie": "1" if anomaly else "0",
            "anomaly_kind": ("TVA_INCOHERENTE" if vat else "MONTANTS_EXTREMES_COHERENTS") if anomaly else "",
            "generation_method": "ANOMALIE_INJECTEE" if anomaly else "NORMAL", "split": split,
            "evaluation_subset": "confirmation" if split == "confirmation" else "",
            "profile_id": ("EN16931_CORE_UBL_INVOICE", "CII_D16B_INVOICE")[i % 2], "syntax": "UBL",
            "document_type": "Invoice", "source_document_sha256": f"{prefix}{i:063d}"[-64:], "total_ht": f"{ht:.2f}",
            "total_tva": f"{ht * (0.6 if vat else 0.2):.2f}", "taux_tva": "20", "ratio_tva_ht": "0.6" if vat else "0.2",
            "nb_lignes": str(int(rng.integers(1, 9))), "ecart_tva_ventilations_ht": "0.4" if vat else "0",
            "nb_ventilations_tva": "1", "compliance_status": "NON_COMPLIANT" if vat else "COMPLIANT",
            "template_id": f"gabarit-{i % 6}",
        })
    return rows


def _write(rows, path):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


LOF = {"method": "lof_novelty", "features": "historiques_5", "scaling": "signed_log_standard", "n_neighbors": 15}
RF = {"method": "random_forest", "features": "etendues_7", "n_estimators": 25, "max_features": "sqrt", "max_depth": None,
      "min_samples_leaf": 1, "class_weight": "balanced_subsample"}
IF = dict(T.BASELINE_CONFIG, method="isolation_forest", n_estimators=40, max_samples=128)


def test_protocol_budget_and_spaces_are_frozen(tmp_path):
    assert len(mc.LOF_SPACE) == 16 and len(mc.RF_SPACE) == 16 and set(mc.IF_REFERENCES) == {"if_historiques_5", "if_etendues_7"}
    assert {c["features"] for c in mc.LOF_SPACE + mc.RF_SPACE} == set(FEATURE_SETS)
    assert all(c["n_estimators"] == 300 for c in mc.RF_SPACE)
    assert mc.IF_REFERENCES["if_historiques_5"]["features"] == "historiques_5"
    assert mc.PROTOCOL["budget"]["configurations"] == 34
    sha = mc.freeze_protocol(tmp_path)
    assert sha == hashlib.sha256(mc.protocol_text().encode("utf-8")).hexdigest() == mc.freeze_protocol(tmp_path)
    (tmp_path / mc.PROTOCOL_FILE).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="PROTOCOL_CHANGED"):
        mc.freeze_protocol(tmp_path)


def test_scaling_is_learned_on_training_and_never_invents_variance():
    matrix = np.array([[1.0, 2.0, 20.0, 0.2, 3.0, 0.0, 1.0], [3.0, 6.0, 20.0, 0.2, 5.0, 0.0, 1.0]])
    params = mc.fit_scaling("standard", matrix)
    assert params["scale"][2] == 1.0 and params["scale"][5] == 1.0  # colonnes constantes : centrées, non réduites
    scaled = mc.apply_scaling(params, np.array([[2.0, 4.0, 20.0, 0.2, 4.0, 0.5, 1.0]]))
    assert scaled[0, 0] == pytest.approx(0.0) and scaled[0, 5] == pytest.approx(0.5)
    logged = mc.fit_scaling("signed_log_standard", matrix)
    assert logged["mean"][0] == pytest.approx(np.mean(np.log1p([1.0, 3.0])))
    with pytest.raises(ValueError, match="SCALING_UNKNOWN"):
        mc.fit_scaling("minmax", matrix)


def test_training_populations_by_method_and_no_fold_leakage(monkeypatch):
    rows = T.development_rows(_rows())
    folds = T.assign_folds(rows)
    seen = []
    original = mc.fit

    def spy(config, train_rows, seed):
        seen.append((config["method"], {r["doc_id"] for r in train_rows}))
        return original(config, train_rows, seed)
    monkeypatch.setattr(mc, "fit", spy)
    for config in (LOF, RF, IF):
        seen.clear()
        mc.oof_scores(rows, folds, config, 42 if config["method"] != "lof_novelty" else None)
        for k, (_method, ids) in enumerate(seen):
            assert not ids & {r["doc_id"] for r, f in zip(rows, folds) if f == k}  # jamais le pli noté
    fitted = original(LOF, rows, None)
    assert fitted["training_rows"] == sum(1 for r in rows if r["label_anomalie"] == "0")  # normaux seulement
    fitted = original(RF, rows, 1)
    assert fitted["training_rows"] == len(rows) and fitted["model"].n_features_in_ == 7


def test_random_forest_learns_only_from_training_labels():
    rows = T.development_rows(_rows())
    folds = T.assign_folds(rows)
    base = mc.oof_scores(rows, folds, RF, 7)
    # Inverser les étiquettes du pli 0 ne change pas ses propres scores (seuls les autres plis l'entraînent).
    flipped = [dict(r, label_anomalie="1" if r["label_anomalie"] == "0" else "0") if f == 0 else r
               for r, f in zip(rows, folds)]
    again = mc.oof_scores(flipped, folds, RF, 7)
    assert np.array_equal(base[np.asarray(folds) == 0], again[np.asarray(folds) == 0])
    assert not np.array_equal(base[np.asarray(folds) != 0], again[np.asarray(folds) != 0])


def test_common_score_convention_lower_is_more_atypical():
    rows = T.development_rows(_rows())
    folds = T.assign_folds(rows)
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    for config, seed in ((LOF, None), (RF, 5), (IF, 42)):
        scores = mc.oof_scores(rows, folds, config, seed)
        assert scores[labels == 1].mean() < scores[labels == 0].mean(), config["method"]


def test_lof_is_evaluated_once_and_reported_as_deterministic():
    rows = T.development_rows(_rows())
    folds = T.assign_folds(rows)
    lof = mc.cv_evaluate(rows, folds, LOF)
    assert [s["seed"] for s in lof["per_seed"]] == [None] and lof["deterministic"] and lof["std_recall"] == 0.0
    assert len(lof["per_seed"][0]["per_fold_at_threshold"]) == T.N_FOLDS
    assert lof["fold_recall_range"][0] <= lof["fold_recall_range"][1]
    rf = mc.cv_evaluate(rows, folds, RF)
    assert [s["seed"] for s in rf["per_seed"]] == list(T.SELECTION_SEEDS) and not rf["deterministic"]
    assert rf["robust_recall"] == min(s["recall_under_constraints"] for s in rf["per_seed"])


def test_selection_rules_within_and_across_methods():
    def res(config, robust, ap):
        return {"config": config, "robust_recall": robust, "mean_average_precision": ap}
    lof7 = dict(LOF, features="etendues_7")
    assert mc.choose_within([res(lof7, 0.8, 0.9), res(LOF, 0.8, 0.9)])["config"] == LOF  # cinq avant sept
    assert mc.choose_within([res(LOF, 0.7, 0.99), res(lof7, 0.8, 0.5)])["config"] == lof7
    best = {"isolation_forest": res(IF, 0.8, 0.9), "lof_novelty": res(LOF, 0.8, 0.9), "random_forest": res(RF, 0.8, 0.95)}
    assert mc.choose_across(best)["config"] == RF  # même critère robuste : average precision
    best["random_forest"] = res(RF, 0.8, 0.9)
    assert mc.choose_across(best)["config"] == IF  # égalité complète : ordre d'interprétabilité


def test_unknown_family_is_removed_from_training_and_threshold(monkeypatch):
    rows = T.development_rows(_rows())
    folds = T.assign_folds(rows)
    kinds_seen = []
    original = mc.fit

    def spy(config, train_rows, seed):
        kinds_seen.append({r["anomaly_kind"] for r in train_rows})
        return original(config, train_rows, seed)
    monkeypatch.setattr(mc, "fit", spy)
    monkeypatch.setattr(mc, "KINDS", ("TVA_INCOHERENTE",))
    result = mc.unknown_families(rows, folds, RF)
    assert all("TVA_INCOHERENTE" not in kinds for kinds in kinds_seen) and len(kinds_seen) == T.N_FOLDS
    assert set(result) == {"TVA_INCOHERENTE"} and 0.0 <= result["TVA_INCOHERENTE"]["recall_on_unknown_family"] <= 1.0


def test_rule_attribution_counts_gap_detections():
    rows = T.development_rows(_rows())
    flags = np.array([r["label_anomalie"] == "1" for r in rows])
    attribution = mc.rule_attribution(rows, flags)
    vat = sum(1 for r in rows if r["anomaly_kind"] == "TVA_INCOHERENTE")
    assert attribution["detections_with_nonzero_gap"] == vat and attribution["recall_vat_inconsistency_kinds"] == 1.0
    assert attribution["recall_vat_kinds_without_gap_signal"] == 0


def _selection(tmp_path, monkeypatch, open_gate: bool):
    dataset = _write(_rows(), tmp_path / "dataset.csv")
    if open_gate:
        monkeypatch.setattr(T, "QUALIFICATION", dict(T.QUALIFICATION, recall_min=0.0, accuracy_min=0.0, precision_min=0.0,
                                                     false_positive_rate_max=1.0))
    else:
        monkeypatch.setattr(T, "QUALIFICATION", dict(T.QUALIFICATION, recall_min=1.01))
    result = mc.run_selection(dataset, tmp_path / "v6", lof_space=[LOF], rf_space=[RF], if_references={"if": IF})
    return dataset, result


def test_closed_gate_freezes_nothing_and_refuses_the_confirmation(tmp_path, monkeypatch):
    dataset, result = _selection(tmp_path, monkeypatch, open_gate=False)
    assert not result["gate"]["open"] and result["candidate"] is None and "NON_QUALIFIE" in result["status"]
    assert not (tmp_path / "v6" / "candidate").exists()
    with pytest.raises(ValueError, match="NO_FROZEN_CANDIDATE"):
        mc.run_confirmation(dataset, tmp_path / "v6", tmp_path / "absent.csv", "0" * 64)
    evaluation = json.loads((tmp_path / "v6" / "evaluation.json").read_text(encoding="utf-8"))
    assert set(evaluation["best_by_method"]) == {"isolation_forest", "lof_novelty", "random_forest"}
    assert evaluation["nested_estimate"]["pooled"]["n"] == evaluation["development"]["documents"]
    assert set(evaluation["analyses"]["unknown_families"]["random_forest"]) == set(mc.KINDS)
    assert evaluation["analyses"]["template_sensitivity"]["lof_novelty"]["templates"] == 6


def test_frozen_candidate_is_confirmed_once_and_tampering_is_refused(tmp_path, monkeypatch):
    dataset, result = _selection(tmp_path, monkeypatch, open_gate=True)
    assert result["gate"]["open"] and result["candidate"]["model_sha256"] == T.sha256_file(tmp_path / "v6" / "candidate" / "model.joblib")
    confirmation = _write(_rows(n_normal=120, n_anomaly=20, seed=9, prefix="c", split_override="confirmation"),
                          tmp_path / "confirmation.csv")
    sha = hashlib.sha256(confirmation.read_bytes()).hexdigest()
    out = mc.run_confirmation(dataset, tmp_path / "v6", confirmation, sha)
    assert out["evaluations"] == 1 and out["metrics"]["n"] == 140 and "qualification" in out
    with pytest.raises(ValueError, match="CONFIRMATION_ALREADY_READ"):
        mc.run_confirmation(dataset, tmp_path / "v6", confirmation, sha)
    (tmp_path / "v6" / mc.CONFIRMATION_MARKER).unlink()
    (tmp_path / "v6" / "candidate" / "model.joblib").write_bytes(b"altere")
    with pytest.raises(ValueError, match="CANDIDATE_CHANGED"):
        mc.run_confirmation(dataset, tmp_path / "v6", confirmation, sha)
