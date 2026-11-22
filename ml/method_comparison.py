"""Comparaison méthodologique contrôlée (protocole v6) : Isolation Forest (référence historique),
Local Outlier Factor en mode novelty et Random Forest supervisé, sur la même population d'évaluation, les
mêmes plis groupés par famille que les campagnes v4 et v5, les mêmes métriques et la même règle de seuil.

Module expérimental isolé : il réutilise les fonctions de `ml/trainer.py` sans les modifier et n'écrit que
sous `ml/evaluation/v6/`. Le modèle de production (`ml/artifacts/`) n'est pas touché.

Étapes :
* `python -m ml.method_comparison select` — protocole figé (refus s'il diffère), validation croisée groupée,
  sélection dans chaque méthode puis entre méthodes, estimation imbriquée de toute la procédure, analyses
  (gabarits non vus, familles d'anomalies inconnues, apport des caractéristiques reproduisant BR-CO-14,
  référence hybride descriptive), gel du candidat seulement si les gates sont satisfaites ;
* `python -m ml.method_comparison confirm` — lecture unique de la confirmation v2, seulement pour un
  candidat figé dont l'empreinte est vérifiée ; refus si la confirmation a déjà été lue.

Convention commune des scores : plus bas = plus atypique ; signalé si score < seuil (score décalé < 0).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import time
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Optional

import numpy as np

from ml import trainer as T
from ml.models import FEATURE_SETS, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
EVALUATION_DIR = ROOT / "ml" / "evaluation" / "v6"
CANDIDATE_DIR = EVALUATION_DIR / "candidate"
PROTOCOL_FILE = "protocol.json"
CONFIRMATION_MARKER = "confirmation_read.json"
METHODS = ("isolation_forest", "lof_novelty", "random_forest")      # ordre d'interprétabilité (départage)
FEATURE_ORDER = ("historiques_5", "etendues_7")
SEEDS = T.SELECTION_SEEDS
DELIVERED_SEED = T.DELIVERED_SEED
KINDS = ("MONTANTS_EXTREMES_COHERENTS", "TAUX_RARE_COHERENT", "LIGNES_TRES_NOMBREUSES", "TVA_INCOHERENTE",
         "COMBINEE_EXTREME_ET_TVA")

IF_REFERENCES = {
    "if_historiques_5": dict(T.V4_SELECTED_CONFIG, method="isolation_forest"),
    "if_etendues_7": dict(T.BASELINE_CONFIG, method="isolation_forest", features="etendues_7",
                          population="tout_le_train", n_estimators=500, max_samples=1024, max_features=0.8),
}
LOF_SPACE = [{"method": "lof_novelty", "features": fs, "scaling": sc, "n_neighbors": k}
             for fs in FEATURE_ORDER for sc in ("standard", "signed_log_standard") for k in (10, 20, 35, 60)]
RF_SPACE = [{"method": "random_forest", "features": fs, "n_estimators": 300, "max_features": "sqrt",
             "max_depth": d, "min_samples_leaf": leaf, "class_weight": cw}
            for fs in FEATURE_ORDER for d in (None, 12) for leaf in (1, 5) for cw in (None, "balanced_subsample")]

PROTOCOL = {
    "version": "edi-method-comparison-protocol-v6",
    "decision": "comparaison Isolation Forest / LOF novelty / Random Forest supervisé autorisée le 22/11/2026",
    "previous_versions": {"v1": "ml/evaluation/protocol.json", "v2": "ml/evaluation/v2/protocol.json",
                          "v3": "ml/evaluation/v3/protocol.json", "v4": "ml/evaluation/v4/protocol.json",
                          "v5": "ml/evaluation/v5/protocol.json",
                          "status": "v2 à v5 NON_QUALIFIE ; résultats conservés"},
    "evaluation_population": "développement étiqueté (partitions train + validation, EUR, synthétique, hors "
                             "sous-ensembles réservés) : mêmes documents et mêmes cinq plis groupés par famille que v4/v5",
    "feature_sets": {k: list(v) for k, v in FEATURE_SETS.items()},
    "feature_schema_sha256": feature_schema_sha256(),
    "not_inputs": "étiquettes (sauf comme cible d'entraînement du Random Forest), noms de fichiers, identifiants, "
                  "profil, devise, origine, gabarit, métadonnées de génération, résultats des règles",
    "methods": {
        "isolation_forest": {"role": "référence historique non recherchée (baseline NON_QUALIFIEE)",
                             "configs": IF_REFERENCES,
                             "reuse": "résultats v5 strictement comparables (mêmes plis, mêmes cellules historiques) ; "
                                      "reproduction minimale : scores hors pli graine 42 de la référence 5 caract."},
        "lof_novelty": {"training_population": "documents étiquetés 0 des plis d'entraînement (novelty=True), "
                                               "évaluation sur le pli tenu à l'écart",
                        "space": LOF_SPACE, "seeds": "aucune (déterministe)",
                        "scaling": "standard ou log signé puis standard, appris sur la population d'entraînement du "
                                   "pli ; colonne sans variance centrée, non réduite"},
        "random_forest": {"training_population": "documents étiquetés des plis d'entraînement (étiquettes "
                                                 "d'entraînement seulement)", "space": RF_SPACE,
                          "seeds": list(SEEDS), "imbalance": "poids de classe aucun ou balanced_subsample"}},
    "budget": {"configurations": len(LOF_SPACE) + len(RF_SPACE) + len(IF_REFERENCES),
               "fits_selection": (len(LOF_SPACE) + len(RF_SPACE) * len(SEEDS)) * T.N_FOLDS,
               "fits_nested": T.N_FOLDS * T.NESTED_INNER_FOLDS * (len(LOF_SPACE) + len(RF_SPACE) + len(IF_REFERENCES)),
               "resources": "un processus, n_jobs = 1, durée cible inférieure à deux heures"},
    "threshold": {"rule": "par graine, plus grand rappel sous contraintes sur les scores hors pli regroupés ; à défaut, "
                          "plus grand F1 avec faux positifs ≤ 1 % ; à défaut, plus grand F1 ; seuil = médiane des graines",
                  "constraints": T.CONSTRAINTS},
    "selection": {"within_method": "rappel sous contraintes de la plus mauvaise graine, puis average precision moyenne, "
                                   "puis simplicité (cinq caractéristiques avant sept)",
                  "across_methods": "plus grand critère robuste, puis average precision, puis ordre Isolation Forest, "
                                    "LOF, Random Forest"},
    "gates": {"robust": "critère robuste du candidat ≥ 0,80",
              "nested": "estimation imbriquée de toute la procédure (méthodes, configurations, seuil ; 5 plis externes, "
                        "4 internes, graine 42) satisfaisant accuracy ≥ 0,90, précision ≥ 0,90, rappel ≥ 0,80, faux "
                        "positifs ≤ 1 %",
              "deterministic_methods": "pour LOF, la règle de la plus mauvaise graine se réduit à une valeur ; les "
                                       "répétitions identiques ne sont pas présentées comme preuve de robustesse ; la "
                                       "variabilité entre plis et l'intervalle de rééchantillonnage des familles sont "
                                       "rapportés (information, non gate)"},
    "analyses": ["gabarits non vus (plis groupés par gabarit)", "familles d'anomalies inconnues (entraînement et seuil "
                 "sans la famille)", "apport des caractéristiques reproduisant BR-CO-14", "référence hybride descriptive "
                 "Isolation Forest 5 OU contrôle d'écart", "importances du Random Forest"],
    "stopping_rule": "une seule passe ; gates non satisfaites : NON_QUALIFIE, confirmation v2 non lue et conservée",
    "confirmation": {"file": "ml/data/confirmation_v2/confirmation.csv", "sha256": T.CONFIRMATION_SHA256,
                     "rule": "lecture unique après gel et commit du candidat et contrôle des séparations ; aucune autre "
                             "confirmation ne sera générée"},
    "qualification": T.QUALIFICATION,
}


# ---------------------------------------------------------------------------
# Ajustement et scores
# ---------------------------------------------------------------------------

def _names(config: Mapping[str, Any]) -> tuple:
    return FEATURE_SETS[config["features"]]


def fit_scaling(name: str, matrix: np.ndarray) -> dict:
    base = T._log_features(matrix) if name == "signed_log_standard" else matrix
    if name not in ("standard", "signed_log_standard"):
        raise ValueError("SCALING_UNKNOWN")
    std = base.std(axis=0)
    return {"name": name, "mean": base.mean(axis=0).tolist(), "scale": np.where(std > 0, std, 1.0).tolist()}


def apply_scaling(params: Mapping[str, Any], matrix: np.ndarray) -> np.ndarray:
    base = T._log_features(matrix) if params["name"] == "signed_log_standard" else matrix
    return (base - np.asarray(params["mean"])) / np.asarray(params["scale"])


def labelled_training(rows) -> list:
    """Documents étiquetés utilisables pour l'apprentissage : EUR, synthétiques, hors sous-ensembles réservés."""
    return T.labelled(T.population_rows(rows, "tout_le_train"))


def fit(config: Mapping[str, Any], train_rows, seed: Optional[int]) -> dict:
    method, names = config["method"], _names(config)
    if method == "isolation_forest":
        model, params = T.fit_on(T.population_rows(train_rows, config["population"]), dict(config, random_state=seed))
        return {"config": dict(config), "model": model, "params": params}
    if method == "lof_novelty":
        from sklearn.neighbors import LocalOutlierFactor

        normals = T.population_rows(train_rows, "etiquette_0")
        matrix = T.feature_matrix(normals, names)
        scaling = fit_scaling(config["scaling"], matrix)
        model = LocalOutlierFactor(n_neighbors=config["n_neighbors"], novelty=True, contamination="auto")
        model.fit(apply_scaling(scaling, matrix))
        return {"config": dict(config), "model": model, "params": scaling, "training_rows": len(normals)}
    if method == "random_forest":
        from sklearn.ensemble import RandomForestClassifier

        data = labelled_training(train_rows)
        labels = np.array([int(r["label_anomalie"]) for r in data])
        model = RandomForestClassifier(n_estimators=config["n_estimators"], max_features=config["max_features"],
                                       max_depth=config["max_depth"], min_samples_leaf=config["min_samples_leaf"],
                                       class_weight=config["class_weight"], random_state=seed, n_jobs=1)
        model.fit(T.feature_matrix(data, names), labels)
        return {"config": dict(config), "model": model, "params": None, "training_rows": len(data)}
    raise ValueError("METHOD_UNKNOWN")


def score(fitted: Mapping[str, Any], rows) -> np.ndarray:
    """Score commun : plus bas = plus atypique."""
    if not rows:
        return np.zeros(0)
    config, model = fitted["config"], fitted["model"]
    matrix = T.feature_matrix(rows, _names(config))
    if config["method"] == "isolation_forest":
        return model.decision_function(T.preprocess(matrix, config["preprocessing"], fitted["params"]))
    if config["method"] == "lof_novelty":
        return model.decision_function(apply_scaling(fitted["params"], matrix))
    return -model.predict_proba(matrix)[:, list(model.classes_).index(1)]


def seeds_for(config: Mapping[str, Any], seeds=SEEDS) -> tuple:
    return (None,) if config["method"] == "lof_novelty" else tuple(seeds)


def oof_scores(rows, folds, config, seed, exclude_kind: Optional[str] = None) -> np.ndarray:
    """Scores hors pli ; `exclude_kind` retire une famille d'anomalies de chaque population d'entraînement."""
    folds = np.asarray(folds)
    out = np.zeros(len(rows))
    for k in sorted(set(folds.tolist())):
        train = [r for r, f in zip(rows, folds) if f != k and r.get("anomaly_kind") != exclude_kind]
        fitted = fit(config, train, seed)
        out[folds == k] = score(fitted, [r for r, f in zip(rows, folds) if f == k])
    return out


def cv_evaluate(rows, folds, config, seeds=SEEDS, keep_scores: bool = False) -> dict:
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    folds_arr = np.asarray(folds)
    per_seed, kept = [], {}
    for seed in seeds_for(config, seeds):
        scores = oof_scores(rows, folds, config, seed)
        calibration = T.calibrate_threshold(labels, scores)
        shifted = scores - calibration["threshold"]
        per_seed.append({"seed": seed, "recall_under_constraints": calibration["recall"]
                         if calibration["feasible_under_constraints"] else 0.0, "calibration": calibration,
                         "pooled_at_threshold": T.metrics(labels, shifted),
                         "per_fold_at_threshold": [T.metrics(labels[folds_arr == k], shifted[folds_arr == k])
                                                   for k in sorted(set(folds_arr.tolist()))]})
        if keep_scores:
            kept[seed] = scores
    recalls = [s["recall_under_constraints"] for s in per_seed]
    aps = [s["pooled_at_threshold"]["average_precision"] or 0.0 for s in per_seed]
    fold_recalls = [m["recall"] for s in per_seed for m in s["per_fold_at_threshold"]]
    out = {"config": dict(config), "robust_recall": float(min(recalls)), "mean_recall": float(np.mean(recalls)),
           "std_recall": float(np.std(recalls)), "mean_average_precision": float(np.mean(aps)),
           "threshold": float(np.median([s["calibration"]["threshold"] for s in per_seed])),
           "fold_recall_range": [float(min(fold_recalls)), float(max(fold_recalls))],
           "deterministic": config["method"] == "lof_novelty", "per_seed": per_seed}
    if keep_scores:
        out["_scores"] = kept
    return out


def _complexity(config: Mapping[str, Any]) -> tuple:
    feat = FEATURE_ORDER.index(config["features"])
    if config["method"] == "lof_novelty":
        return (feat, config["scaling"] != "standard", config["n_neighbors"])
    if config["method"] == "random_forest":
        return (feat, config["max_depth"] is None, -config["min_samples_leaf"], config["class_weight"] is not None)
    return (feat,)


def choose_within(results: list) -> dict:
    return min(results, key=lambda e: (-e["robust_recall"], -e["mean_average_precision"], _complexity(e["config"])))


def choose_across(best_by_method: Mapping[str, dict]) -> dict:
    return min(best_by_method.values(), key=lambda e: (-e["robust_recall"], -e["mean_average_precision"],
                                                       METHODS.index(e["config"]["method"])))


def best_by_method(results: list) -> dict:
    grouped = defaultdict(list)
    for r in results:
        grouped[r["config"]["method"]].append(r)
    return {m: choose_within(v) for m, v in grouped.items()}


def nested_estimate(rows, folds, candidates: list) -> dict:
    """Toute la procédure (méthodes, configurations, seuil) refaite dans chaque pli externe, graine 42."""
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    folds = np.asarray(folds)
    scores = np.zeros(len(rows))
    chosen = []
    for k in sorted(set(folds.tolist())):
        inner = [r for r, f in zip(rows, folds) if f != k]
        inner_folds = T.assign_folds(inner, T.NESTED_INNER_FOLDS, T.FOLD_SEED + 1 + k)
        results = [cv_evaluate(inner, inner_folds, c, seeds=(DELIVERED_SEED,)) for c in candidates]
        best = choose_across(best_by_method(results))
        fitted = fit(best["config"], inner, DELIVERED_SEED)
        held = [r for r, f in zip(rows, folds) if f == k]
        scores[folds == k] = score(fitted, held) - best["threshold"]
        chosen.append({"outer_fold": k, "config": best["config"], "inner_robust_recall": best["robust_recall"],
                       "threshold": best["threshold"], "outer_metrics": T.metrics(labels[folds == k], scores[folds == k])})
    return {"pooled": T.metrics(labels, scores), "by_outer_fold": chosen, "scores": scores}


# ---------------------------------------------------------------------------
# Analyses
# ---------------------------------------------------------------------------

def gap_flags(rows) -> np.ndarray:
    return np.array([Decimal(str(r["ecart_tva_ventilations_ht"])) != 0 for r in rows], dtype=bool)


def by_kind(rows, flags) -> dict:
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    kinds = np.array([r["anomaly_kind"] or "AUCUNE" for r in rows])
    out = {k: {"n": int((kinds == k).sum()), "signalés": int((flags & (kinds == k)).sum())} for k in sorted(set(kinds))}
    out["_faux_positifs"] = int((flags & (labels == 0)).sum())
    return out


def by_profile(rows, flags) -> dict:
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    profiles = np.array([r["profile_id"] for r in rows])
    return {p: {"anomalies": int(((profiles == p) & (labels == 1)).sum()),
                "signalées": int(((profiles == p) & (labels == 1) & flags).sum()),
                "normaux": int(((profiles == p) & (labels == 0)).sum()),
                "faux_positifs": int(((profiles == p) & (labels == 0) & flags).sum())} for p in sorted(set(profiles))}


def rule_attribution(rows, flags) -> dict:
    """Apport des caractéristiques reproduisant BR-CO-14 : détections à écart non nul, rappel par groupe de familles."""
    kinds = np.array([r["anomaly_kind"] for r in rows])
    gaps = gap_flags(rows)
    statistical = np.isin(kinds, KINDS[:3])
    vat = np.isin(kinds, KINDS[3:])
    return {"detections_with_nonzero_gap": int((flags & gaps).sum()), "detections": int(flags.sum()),
            "recall_statistical_kinds": float((flags & statistical).sum() / max(1, statistical.sum())),
            "recall_vat_inconsistency_kinds": float((flags & vat).sum() / max(1, vat.sum())),
            "recall_vat_kinds_without_gap_signal": int((flags & vat & ~gaps).sum())}


def template_sensitivity(rows, config) -> dict:
    from sklearn.model_selection import StratifiedGroupKFold

    labels = np.array([int(r["label_anomalie"]) for r in rows])
    groups = np.array([r.get("template_id") or "AUCUN" for r in rows])
    folds = np.full(len(rows), -1)
    splitter = StratifiedGroupKFold(n_splits=T.N_FOLDS, shuffle=True, random_state=T.FOLD_SEED)
    for k, (_tr, te) in enumerate(splitter.split(np.zeros(len(rows)), labels, groups)):
        folds[te] = k
    seed = None if config["method"] == "lof_novelty" else DELIVERED_SEED
    scores = oof_scores(rows, folds.tolist(), config, seed)
    calibration = T.calibrate_threshold(labels, scores)
    shifted = scores - calibration["threshold"]
    return {"templates": int(len(set(groups.tolist()))), "calibration": calibration,
            "pooled_at_threshold": T.metrics(labels, shifted),
            "per_fold_recall": [T.metrics(labels[folds == k], shifted[folds == k])["recall"] for k in range(T.N_FOLDS)]}


def unknown_families(rows, folds, config) -> dict:
    """Pour chaque famille d'anomalies : entraînement sans elle, seuil calibré sans elle, rappel mesuré sur elle."""
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    kinds = np.array([r["anomaly_kind"] for r in rows])
    seed = None if config["method"] == "lof_novelty" else DELIVERED_SEED
    out = {}
    for kind in KINDS:
        if not (kinds == kind).any():
            out[kind] = None  # famille absente : aucune mesure inventée
            continue
        scores = oof_scores(rows, folds, config, seed, exclude_kind=kind)
        known = kinds != kind
        calibration = T.calibrate_threshold(labels[known], scores[known])
        flags = scores - calibration["threshold"] < 0
        out[kind] = {"recall_on_unknown_family": float(flags[kinds == kind].mean()),
                     "recall_on_known_families": float(flags[known & (labels == 1)].mean()),
                     "false_positive_rate": float(flags[labels == 0].mean())}
    return out


# ---------------------------------------------------------------------------
# Protocole, gel, écriture
# ---------------------------------------------------------------------------

def protocol_text() -> str:
    return json.dumps(PROTOCOL, ensure_ascii=False, indent=2) + "\n"


def freeze_protocol(evaluation_dir: Path = EVALUATION_DIR) -> str:
    evaluation_dir = Path(evaluation_dir)
    evaluation_dir.mkdir(parents=True, exist_ok=True)
    path, text = evaluation_dir / PROTOCOL_FILE, protocol_text()
    if path.exists() and path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
        raise ValueError("PROTOCOL_CHANGED")
    if not path.exists():
        T._atomic_write_text(path, text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _public(result: Mapping[str, Any]) -> dict:
    return {k: v for k, v in result.items() if not k.startswith("_")}


def _write_scores(path: Path, rows, scores, folds=None) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("doc_id", "family_id", "profile_id", "anomaly_kind", "label_anomalie", "score", "is_suspect")
                    + (("fold",) if folds is not None else ()))
    for i, (row, value) in enumerate(zip(rows, scores)):
        writer.writerow([row["doc_id"], row["family_id"], row["profile_id"], row["anomaly_kind"], row["label_anomalie"],
                         f"{value:.9f}", int(value < 0)] + ([folds[i]] if folds is not None else []))
    T._atomic_write_text(path, buffer.getvalue())


def freeze_candidate(dataset: Path, rows, selected: Mapping[str, Any], protocol_sha: str, folds_sha: str,
                     candidate_dir: Path = CANDIDATE_DIR) -> dict:
    import joblib

    config = selected["config"]
    seed = None if config["method"] == "lof_novelty" else DELIVERED_SEED
    fitted = fit(config, T.development_rows(rows), seed)
    candidate_dir = Path(candidate_dir)
    candidate_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(fitted["model"], candidate_dir / "model.joblib")
    manifest = {"method": config["method"], "config": config, "features": list(_names(config)),
                "feature_schema_sha256": feature_schema_sha256(), "preprocessing_params": fitted["params"],
                "threshold": selected["threshold"], "seed": seed, "score_convention": "plus bas = plus atypique ; "
                "signalé si score − seuil < 0", "dataset_sha256": T.sha256_file(dataset), "protocol_sha256": protocol_sha,
                "folds_sha256": folds_sha, "model_sha256": T.sha256_file(candidate_dir / "model.joblib"),
                "training_population": "développement complet (train + validation)", **T.versions()}
    T._atomic_write_text(candidate_dir / "candidate_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def run_selection(dataset: Path = T.DATASET, evaluation_dir: Path = EVALUATION_DIR,
                  lof_space=None, rf_space=None, if_references=None, candidate_dir: Optional[Path] = None) -> dict:
    lof_space = LOF_SPACE if lof_space is None else lof_space
    rf_space = RF_SPACE if rf_space is None else rf_space
    if_references = IF_REFERENCES if if_references is None else if_references
    evaluation_dir = Path(evaluation_dir)
    candidate_dir = Path(candidate_dir) if candidate_dir else evaluation_dir / "candidate"
    protocol_sha = freeze_protocol(evaluation_dir)
    rows = T.load_rows(dataset)
    dev = T.development_rows(rows)
    folds = T.assign_folds(dev)
    folds_sha = T._write_folds(evaluation_dir / "folds.csv", dev, folds)
    labels = np.array([int(r["label_anomalie"]) for r in dev])
    timings = {}

    start = time.perf_counter()
    results = [cv_evaluate(dev, folds, c, keep_scores=True) for c in list(if_references.values()) + lof_space + rf_space]
    timings["selection_seconds"] = round(time.perf_counter() - start, 2)
    best = best_by_method(results)
    selected = choose_across(best)

    # Résultats par jeu de caractéristiques dans chaque méthode, et attributions (graine 42 ou déterministe).
    def flags_of(result):
        seed = None if result["deterministic"] else DELIVERED_SEED
        return result["_scores"][seed] - result["threshold"] < 0
    per_method = {}
    for method in METHODS:
        mine = [r for r in results if r["config"]["method"] == method]
        per_method[method] = {}
        for fs in FEATURE_ORDER:
            subset = [r for r in mine if r["config"]["features"] == fs]
            if not subset:
                continue
            b = choose_within(subset)
            flags = flags_of(b)
            per_method[method][fs] = {"best": _public(b), "pooled_at_selected_threshold": T.metrics(labels, np.where(flags, -1.0, 1.0)),
                                      "by_kind": by_kind(dev, flags), "by_profile": by_profile(dev, flags),
                                      "rule_attribution": rule_attribution(dev, flags)}

    start = time.perf_counter()
    nested = nested_estimate(dev, folds, list(if_references.values()) + lof_space + rf_space)
    timings["nested_seconds"] = round(time.perf_counter() - start, 2)
    nested_verdict = T.qualification_verdict(nested["pooled"])
    gate = {"robust_recall": selected["robust_recall"], "robust_ok": selected["robust_recall"] >= T.QUALIFICATION["recall_min"],
            "nested_verdict": nested_verdict["verdict"], "nested_checks": nested_verdict["checks"]}
    gate["open"] = bool(gate["robust_ok"] and nested_verdict["verdict"] != "NON_QUALIFIE")

    start = time.perf_counter()
    analyses = {"template_sensitivity": {m: template_sensitivity(dev, b["config"]) for m, b in best.items()},
                "unknown_families": {m: unknown_families(dev, folds, b["config"]) for m, b in best.items()}}
    timings["analyses_seconds"] = round(time.perf_counter() - start, 2)
    sel_flags = flags_of(selected)
    selected_seed = None if selected["deterministic"] else DELIVERED_SEED
    gaps = gap_flags(dev)
    v5_reference = {r["doc_id"]: float(r["score"]) for r in csv.DictReader(
        (ROOT / "ml" / "evaluation" / "v5" / "oof_predictions_reference_5.csv").open(encoding="utf-8"))}
    reproduction = None
    if "if_historiques_5" in if_references and set(v5_reference) == {r["doc_id"] for r in dev}:
        ref = next(r for r in results if r["config"] == if_references["if_historiques_5"])
        mine = ref["_scores"][DELIVERED_SEED] - ref["threshold"]
        v5 = json.loads((ROOT / "ml" / "evaluation" / "v5" / "evaluation.json").read_text(encoding="utf-8"))
        ext = next((r for r in results if r["config"] == if_references.get("if_etendues_7")), None)
        reproduction = {"documents": len(dev), "max_abs_difference": float(max(abs(mine[i] - v5_reference[r["doc_id"]])
                                                                              for i, r in enumerate(dev))),
                        "robust_recall_5_equals_v5": ref["robust_recall"] == v5["reference_if_historiques_5"]["robust_recall"],
                        "robust_recall_7_equals_v5": ext is not None and ext["robust_recall"] == v5["selection"]["robust_recall"]}
    hybrid = None
    if set(v5_reference) == {r["doc_id"] for r in dev}:
        if5 = np.array([v5_reference[r["doc_id"]] < 0 for r in dev])
        hybrid = {"description": "Isolation Forest 5 caract. (v5, graine 42) OU contrôle d'écart ; référence hybride "
                                 "descriptive, ni modèle ni candidat", "metrics": T.metrics(labels, np.where(if5 | gaps, -1.0, 1.0)),
                  "by_kind": by_kind(dev, if5 | gaps)}
    importances = None
    if selected["config"]["method"] == "random_forest":
        fitted = fit(selected["config"], dev, DELIVERED_SEED)
        importances = dict(zip(_names(selected["config"]), fitted["model"].feature_importances_.tolist()))

    candidate = freeze_candidate(dataset, rows, selected, protocol_sha, folds_sha, candidate_dir) if gate["open"] else None
    evaluation = {
        "protocol_sha256": protocol_sha, "dataset_sha256": T.sha256_file(dataset), "folds_sha256": folds_sha,
        "development": {"documents": len(dev), "positives": int(labels.sum()), "folds": T.N_FOLDS},
        "best_by_method": {m: _public(b) for m, b in best.items()},
        "per_method_feature_sets": per_method,
        "selected": _public(selected),
        "selected_oof": {"seed": selected_seed, "metrics": T.metrics(labels, selected["_scores"][selected_seed] - selected["threshold"]),
                         "by_kind": by_kind(dev, sel_flags), "by_profile": by_profile(dev, sel_flags),
                         "rule_attribution": rule_attribution(dev, sel_flags),
                         "ci95_family_bootstrap": T._evaluate(dev, selected["_scores"][selected_seed] - selected["threshold"],
                                                              labels)["ci95_family_bootstrap"]},
        "controle_ecart": T.metrics(labels, np.where(gaps, -1.0, 1.0)),
        "hybrid_reference": hybrid,
        "if_reproduction": reproduction,
        "nested_estimate": {"pooled": nested["pooled"], "by_outer_fold": nested["by_outer_fold"], "verdict": nested_verdict},
        "gate": gate, "analyses": analyses, "random_forest_importances": importances,
        "candidate": candidate,
        "status": ("CANDIDAT_FIGE : confirmation v2 autorisée après commit du candidat" if gate["open"] else
                   "NON_QUALIFIE : règle d'arrêt, confirmation v2 non lue"),
        "environment": T.versions(),
    }
    T._atomic_write_text(evaluation_dir / "experiments.json",
                         json.dumps([_public(r) for r in results], ensure_ascii=False, indent=2) + "\n")
    T._atomic_write_text(evaluation_dir / "evaluation.json", json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n")
    T._atomic_write_text(evaluation_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    _write_scores(evaluation_dir / "oof_selected.csv", dev, selected["_scores"][selected_seed] - selected["threshold"], folds)
    for method, b in best.items():
        seed = None if b["deterministic"] else DELIVERED_SEED
        _write_scores(evaluation_dir / f"oof_best_{method}.csv", dev, b["_scores"][seed] - b["threshold"], folds)
    _write_scores(evaluation_dir / "nested_predictions.csv", dev, nested["scores"], folds)
    return evaluation


def run_confirmation(dataset: Path = T.DATASET, evaluation_dir: Path = EVALUATION_DIR,
                     confirmation_path: Path = T.CONFIRMATION, confirmation_sha256: str = T.CONFIRMATION_SHA256) -> dict:
    """Lecture unique de la confirmation v2 pour un candidat figé et vérifié."""
    import joblib

    evaluation_dir = Path(evaluation_dir)
    marker = evaluation_dir / CONFIRMATION_MARKER
    if marker.exists():
        raise ValueError("CONFIRMATION_ALREADY_READ")
    evaluation = json.loads((evaluation_dir / "evaluation.json").read_text(encoding="utf-8"))
    if not evaluation["gate"]["open"] or not evaluation["candidate"]:
        raise ValueError("NO_FROZEN_CANDIDATE")
    candidate_dir = evaluation_dir / "candidate"
    manifest = json.loads((candidate_dir / "candidate_manifest.json").read_text(encoding="utf-8"))
    if manifest != evaluation["candidate"] or T.sha256_file(candidate_dir / "model.joblib") != manifest["model_sha256"]:
        raise ValueError("CANDIDATE_CHANGED")
    if manifest["feature_schema_sha256"] != feature_schema_sha256() or T.sha256_file(dataset) != manifest["dataset_sha256"]:
        raise ValueError("CANDIDATE_CONTEXT_CHANGED")
    rows = T.load_rows(dataset)
    confirmation = T.load_confirmation(confirmation_path, confirmation_sha256, rows)
    T._atomic_write_text(marker, json.dumps({"read": True, "candidate_model_sha256": manifest["model_sha256"],
                                             "confirmation_sha256": confirmation_sha256}, indent=2) + "\n")
    fitted = {"config": manifest["config"], "model": joblib.load(candidate_dir / "model.joblib"),
              "params": manifest["preprocessing_params"]}
    shifted = score(fitted, confirmation) - manifest["threshold"]
    labels = np.array([int(r["label_anomalie"]) for r in confirmation])
    flags = shifted < 0
    gaps = gap_flags(confirmation)
    rules = np.array([r["compliance_status"] == "NON_COMPLIANT" for r in confirmation], dtype=bool)
    result = {"evaluations": 1, "candidate_model_sha256": manifest["model_sha256"], "sha256": confirmation_sha256,
              **T._evaluate(confirmation, shifted, labels),
              "by_kind_flags": by_kind(confirmation, flags), "rule_attribution": rule_attribution(confirmation, flags),
              "controle_ecart": T.metrics(labels, np.where(gaps, -1.0, 1.0)),
              "regles_executees": T.metrics(labels, np.where(rules, -1.0, 1.0)),
              "qualification": T.qualification_verdict(T.metrics(labels, shifted))}
    T._atomic_write_text(evaluation_dir / "confirmation_evaluation.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    _write_scores(evaluation_dir / "confirmation_predictions.csv", confirmation, shifted)
    return result


def main(argv: list[str]) -> int:
    if argv[:1] == ["confirm"]:
        result = run_confirmation()
        print(json.dumps({"metrics": result["metrics"], "qualification": result["qualification"]}, ensure_ascii=False, indent=2))
        return 0
    if argv[:1] != ["select"]:
        print("usage : python -m ml.method_comparison select [<dossier_evaluation>] | confirm")
        return 2
    # Campagne v6 close (candidat figé, confirmation consommée) : aucune relance par défaut sur `ml/evaluation/v6/`.
    target = Path(argv[1]).resolve() if len(argv) > 1 else EVALUATION_DIR.resolve()
    if target == EVALUATION_DIR.resolve() and (EVALUATION_DIR / CONFIRMATION_MARKER).exists():
        print("refus : campagne v6 close ; reproduire vers un autre dossier : select <dossier_evaluation>")
        return 2
    result = run_selection(evaluation_dir=target)
    print(json.dumps({"best_by_method": {m: {k: b[k] for k in ("config", "robust_recall", "mean_recall", "fold_recall_range")}
                                         for m, b in result["best_by_method"].items()},
                      "selected": {k: result["selected"][k] for k in ("config", "robust_recall", "threshold")},
                      "nested": result["nested_estimate"]["pooled"], "gate": result["gate"], "status": result["status"]},
                     ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
