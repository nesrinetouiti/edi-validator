"""R26 — Isolation Forest : protocole figé, sélection, entraînement reproductible, évaluation.

Population de référence : documents synthétiques étiquetés 0 de la partition `train`, en
devise du domaine (EUR). Les anomalies injectées, les documents non étiquetés et les autres
partitions ne servent jamais à l'ajustement ; l'étiquette n'est jamais une entrée du modèle.

Protocole (`PROTOCOL`, écrit et haché dans `ml/evaluation/protocol.json` avant toute mesure) :
sélection parmi un budget figé de 12 configurations sur la partition `validation` (average
precision, classe positive = anomalie étiquetée, rang par -score) ; modèle final entraîné sur
la population de référence ; stabilité par graines sur la validation ; partition `test` lue
une seule fois, après figement du modèle.

Convention du score (avenant §4) : `decision_function` ; < 0 atypique, > 0 normal, = 0
frontière à revoir statistiquement. Le score est indicatif : il ne modifie jamais la
conformité ni le code du rapport.

Commande : `python -m ml.trainer` (depuis la racine, dataset R25 présent).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
import tempfile
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional

import numpy as np

from ml.models import FEATURE_NAMES, FEATURE_SCHEMA_VERSION, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "ml" / "data" / "dataset.csv"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"
EVALUATION_DIR = ROOT / "ml" / "evaluation"
MODEL_FILE = "model.joblib"
MANIFEST_FILE = "model_manifest.json"
PROTOCOL_FILE = "protocol.json"
MODEL_VERSION = "edi-isolation-forest-v1"
DOMAIN_CURRENCY = "EUR"

# Décision groupée du 21/11/2026 (avenant §4) : baseline à évaluer, pas une performance garantie.
BASELINE_CONFIG = {"n_estimators": 200, "contamination": "auto", "random_state": 42, "n_jobs": 1,
                   "max_samples": "auto", "max_features": 1.0, "preprocessing": "raw"}
SEARCH_SPACE = [
    dict(BASELINE_CONFIG, preprocessing=pre, n_estimators=n, max_samples=ms)
    for pre in ("raw", "signed_log")
    for n in (100, 200, 400)
    for ms in ("auto", 512)
]
SELECTION_METRIC = "average_precision"
STABILITY_SEEDS = (0, 1, 2, 3, 4, 42)
BOOTSTRAP_REPLICATES = 1000
PREDICTION_COLUMNS = ("doc_id", "family_id", "profile_id", "generation_method", "anomaly_kind", "label_anomalie",
                      "compliance_status", "score", "is_suspect")
PROTOCOL = {
    "version": "edi-if-protocol-v1",
    "reference_population": "partition train, devise EUR, origine SYNTHETIQUE_GENERE, étiquette 0",
    "labels": "étiquettes de génération R25, utilisées pour la sélection et l'évaluation seulement",
    "features": list(FEATURE_NAMES),
    "baseline": BASELINE_CONFIG,
    "search_space": SEARCH_SPACE,
    "search_budget": len(SEARCH_SPACE),
    "selection": {"partition": "validation", "metric": SELECTION_METRIC, "positive_class": "anomalie étiquetée (1)",
                  "ranking": "-score", "tie_break": "configuration la plus simple : raw avant signed_log, "
                                                     "moins d'arbres, max_samples auto"},
    "decision_threshold": "score < 0 (frontière du modèle, contamination='auto'), jamais ajusté sur le test",
    "stability": {"partition": "validation", "random_states": list(STABILITY_SEEDS)},
    "comparator": "référence z-score : -max |z| sur les cinq features, moyennes et écarts types de la "
                  "population de référence ; repères indicatifs |z| > 2 et |z| > 3",
    "test": "lu une seule fois, après figement du modèle ; aucune décision n'en dépend",
    "uncertainty": f"intervalle percentile 95 % par rééchantillonnage des familles ({BOOTSTRAP_REPLICATES} tirages, "
                   "graine 42)",
    "acceptance": ("modèle retenu pour la suite si la borne basse de l'IC 95 % de l'average precision du test "
                   "dépasse la prévalence du test ; sinon livré comme NON_CONCLUANT, signal purement indicatif"),
}


@dataclass(frozen=True)
class ModelArtifact:
    model_path: str
    model_sha256: str
    manifest_path: str
    dataset_sha256: str
    feature_schema_sha256: str
    sklearn_version: str
    python_version: str
    parameters: dict

    def to_public_dict(self) -> dict:
        return dict(self.__dict__)


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------

def load_rows(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def feature_matrix(rows: Iterable[Mapping[str, Any]]) -> np.ndarray:
    """Cinq features dans l'ordre contractuel, float64 finis."""
    matrix = np.array([[float(row[name]) for name in FEATURE_NAMES] for row in rows], dtype=np.float64)
    if matrix.size and not np.isfinite(matrix).all():
        raise ValueError("FEATURE_NOT_FINITE")
    return matrix.reshape(-1, len(FEATURE_NAMES))


def labelled(rows: Iterable[Mapping[str, Any]]) -> list[dict]:
    return [r for r in rows if str(r.get("label_anomalie")) in ("0", "1")]


def in_domain(rows: Iterable[Mapping[str, Any]]) -> list[dict]:
    return [r for r in rows if r.get("currency") == DOMAIN_CURRENCY]


def split_rows(rows, split: str) -> list[dict]:
    return [r for r in rows if r.get("split") == split]


def reference_population(rows) -> list[dict]:
    return [r for r in in_domain(split_rows(rows, "train"))
            if str(r.get("label_anomalie")) == "0" and r.get("origin") == "SYNTHETIQUE_GENERE"]


# ---------------------------------------------------------------------------
# Prétraitement déterministe (sans ajustement : identique à l'inférence)
# ---------------------------------------------------------------------------

def _signed_log(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


def preprocess(matrix: np.ndarray, name: str) -> np.ndarray:
    if name == "raw":
        return matrix.copy()
    if name == "signed_log":
        out = matrix.copy()
        out[:, 0] = _signed_log(out[:, 0])   # total_ht
        out[:, 1] = _signed_log(out[:, 1])   # total_tva
        out[:, 4] = np.log1p(out[:, 4])      # nb_lignes
        return out
    raise ValueError("PREPROCESSING_UNKNOWN")


# ---------------------------------------------------------------------------
# Métriques
# ---------------------------------------------------------------------------

def metrics(labels: np.ndarray, scores: np.ndarray) -> dict:
    """Matrice de confusion au seuil 0 (score < 0 = signalé) et métriques de rang (-score)."""
    from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score

    labels = np.asarray(labels).astype(int)
    scores = np.asarray(scores, dtype=np.float64)
    if not len(labels):
        return {"n": 0}
    predicted = (scores < 0).astype(int)
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    out = {"n": int(len(labels)), "positives": int(labels.sum()), "prevalence": float(labels.mean()),
           "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn), "precision": float(precision),
           "recall": float(recall), "f1": float(f1), "false_positive_rate": float(fp / (fp + tn)) if fp + tn else 0.0,
           "flagged_share": float(predicted.mean()), "boundary": int((scores == 0).sum())}
    if 0 < labels.sum() < len(labels):
        out["average_precision"] = float(average_precision_score(labels, -scores))
        out["roc_auc"] = float(roc_auc_score(labels, -scores))
    else:
        out["average_precision"] = None
        out["roc_auc"] = None
    return out


def group_bootstrap(labels, scores, groups, metric: Callable, n_boot: int = BOOTSTRAP_REPLICATES,
                    seed: int = 42) -> Optional[dict]:
    """Intervalle percentile 95 % par rééchantillonnage des familles (jamais des documents)."""
    labels, scores, groups = np.asarray(labels), np.asarray(scores), np.asarray(groups)
    unique = np.unique(groups)
    if len(unique) < 20:
        return None
    rng = np.random.default_rng(seed)
    index = {g: np.flatnonzero(groups == g) for g in unique}
    values = []
    for _ in range(n_boot):
        idx = np.concatenate([index[g] for g in rng.choice(unique, size=len(unique), replace=True)])
        y = labels[idx]
        if 0 < y.sum() < len(y):
            values.append(metric(y, scores[idx]))
    if len(values) < n_boot * 0.8:
        return None
    return {"low": float(np.percentile(values, 2.5)), "high": float(np.percentile(values, 97.5)),
            "replicates": len(values)}


def reference_stats(rows) -> dict:
    """Moyennes et écarts types (population, ddof=0) de la population de référence."""
    matrix = feature_matrix(rows)
    return {name: {"mean": float(matrix[:, i].mean()), "std": float(matrix[:, i].std())}
            for i, name in enumerate(FEATURE_NAMES)}


def zscore_scores(stats: Mapping[str, Mapping[str, float]], matrix: np.ndarray) -> np.ndarray:
    """Référence simple : -max |z| ; une feature d'écart type nul est ignorée (NON_VARIANT)."""
    columns = []
    for i, name in enumerate(FEATURE_NAMES):
        std = stats[name]["std"]
        if std > 0:
            columns.append(np.abs((matrix[:, i] - stats[name]["mean"]) / std))
    if not columns:
        return np.zeros(len(matrix))
    return -np.max(np.vstack(columns), axis=0)


# ---------------------------------------------------------------------------
# Entraînement, sérialisation, sélection
# ---------------------------------------------------------------------------

def fit_model(rows, config: Mapping[str, Any]):
    from sklearn.ensemble import IsolationForest

    reference = reference_population(rows)
    if len(reference) < 50:
        raise ValueError("REFERENCE_POPULATION_TOO_SMALL")
    params = {k: config[k] for k in ("n_estimators", "contamination", "random_state", "n_jobs",
                                     "max_samples", "max_features")}
    model = IsolationForest(**params)
    model.fit(preprocess(feature_matrix(reference), config["preprocessing"]))
    return model, len(reference)


def score(model, rows, preprocessing: str) -> np.ndarray:
    if not rows:
        return np.zeros(0)
    return model.decision_function(preprocess(feature_matrix(rows), preprocessing))


def evaluate_split(model, rows, preprocessing: str) -> dict:
    data = labelled(in_domain(rows))
    labels = np.array([int(r["label_anomalie"]) for r in data])
    return metrics(labels, score(model, data, preprocessing))


def _complexity(config: Mapping[str, Any]) -> tuple:
    return (config["preprocessing"] != "raw", config["n_estimators"], config["max_samples"] != "auto")


def select_model(rows, search_space=SEARCH_SPACE) -> tuple[dict, list[dict]]:
    """Configuration de plus grande average precision sur la validation ; à égalité, la plus simple."""
    validation = split_rows(rows, "validation")
    experiments = []
    for config in search_space:
        model, n_ref = fit_model(rows, config)
        experiments.append({"config": dict(config), "validation": evaluate_split(model, validation,
                                                                                  config["preprocessing"]),
                            "reference_rows": n_ref})
    return choose(experiments)["config"], experiments


def choose(experiments: list[dict]) -> dict:
    """Plus grande métrique de sélection ; à égalité, la configuration la plus simple."""
    return min(experiments, key=lambda e: (-(e["validation"][SELECTION_METRIC] or 0.0), _complexity(e["config"])))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def versions() -> dict:
    import joblib
    import sklearn
    return {"sklearn_version": sklearn.__version__, "joblib_version": joblib.__version__,
            "numpy_version": np.__version__, "python_version": platform.python_version()}


def _atomic_write_text(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    os.close(fd)
    try:
        Path(tmp).write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def train_model(dataset: Path, config: Mapping[str, Any], artifacts_dir: Path = ARTIFACTS_DIR,
                extra_manifest: Optional[Mapping[str, Any]] = None) -> ModelArtifact:
    """Entraîne sur la population de référence, sérialise atomiquement le modèle et son
    manifeste (empreintes, versions, paramètres). Jamais appelé pendant une requête."""
    import joblib

    dataset = Path(dataset)
    rows = load_rows(dataset)
    model, n_ref = fit_model(rows, config)
    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".model_", dir=str(artifacts_dir))
    os.close(fd)
    try:
        joblib.dump(model, tmp)
        os.replace(tmp, artifacts_dir / MODEL_FILE)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    env = versions()
    manifest = {
        "model_file": MODEL_FILE, "model_sha256": sha256_file(artifacts_dir / MODEL_FILE),
        "model_version": MODEL_VERSION, "algorithm": "sklearn.ensemble.IsolationForest",
        "parameters": dict(config), "preprocessing": config["preprocessing"],
        "feature_schema_version": FEATURE_SCHEMA_VERSION, "feature_schema_sha256": feature_schema_sha256(),
        "features": list(FEATURE_NAMES), "domain": {"currency": DOMAIN_CURRENCY},
        "dataset_file": "ml/data/dataset.csv", "dataset_sha256": sha256_file(dataset),
        "reference_population": {"rows": n_ref, "definition": PROTOCOL["reference_population"]},
        "score_convention": "decision_function : < 0 atypique, > 0 normal, = 0 frontière à revoir",
        "status": "indicatif : ne modifie ni la conformité ni le code du rapport",
        **env,
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    _atomic_write_text(artifacts_dir / MANIFEST_FILE, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return ModelArtifact(model_path=f"ml/artifacts/{MODEL_FILE}", model_sha256=manifest["model_sha256"],
                         manifest_path=f"ml/artifacts/{MANIFEST_FILE}", dataset_sha256=manifest["dataset_sha256"],
                         feature_schema_sha256=manifest["feature_schema_sha256"],
                         sklearn_version=env["sklearn_version"], python_version=env["python_version"],
                         parameters=dict(config))


# ---------------------------------------------------------------------------
# Protocole et expérience complète
# ---------------------------------------------------------------------------

def protocol_text() -> str:
    return json.dumps(PROTOCOL, ensure_ascii=False, indent=2) + "\n"


def freeze_protocol(evaluation_dir: Path = EVALUATION_DIR) -> str:
    """Écrit le protocole avant toute mesure et rend son empreinte (refus s'il diffère)."""
    evaluation_dir = Path(evaluation_dir)
    evaluation_dir.mkdir(parents=True, exist_ok=True)
    path = evaluation_dir / PROTOCOL_FILE
    text = protocol_text()
    if path.exists() and path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
        raise ValueError("PROTOCOL_CHANGED")
    if not path.exists():
        _atomic_write_text(path, text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _by(rows, scores, key) -> dict:
    groups = defaultdict(list)
    for row, value in zip(rows, scores):
        groups[row[key] or "AUCUNE"].append((int(row["label_anomalie"]), value))
    return {name: metrics(np.array([i[0] for i in items]), np.array([i[1] for i in items]))
            for name, items in sorted(groups.items())}


def _situations(rows, scores) -> dict:
    """Croisement descriptif conformité (règles exécutées) × signal statistique (score < 0)."""
    counter = Counter((r["compliance_status"], "SIGNAL" if s < 0 else "PAS_DE_SIGNAL") for r, s in zip(rows, scores))
    return {f"{k[0]} | {k[1]}": v for k, v in sorted(counter.items())}


def zscore_reference_metrics(labels: np.ndarray, zscores: np.ndarray) -> dict:
    """Référence z-score aux repères du protocole : signalé si max |z| > 2 (resp. > 3) ;
    l'average precision (rang par max |z|) ne dépend d'aucun seuil."""
    return {"threshold_2": metrics(labels, zscores + 2.0), "threshold_3": metrics(labels, zscores + 3.0)}


def run_experiment(dataset: Path = DATASET, artifacts_dir: Path = ARTIFACTS_DIR,
                   evaluation_dir: Path = EVALUATION_DIR) -> dict:
    """Sélection (validation) → modèle figé → stabilité → évaluation unique du test."""
    from sklearn.metrics import average_precision_score

    from ml.detector import AnomalyDetector

    protocol_sha = freeze_protocol(evaluation_dir)
    rows = load_rows(dataset)
    dataset_sha = sha256_file(dataset)
    timings = {}

    start = time.perf_counter()
    best, experiments = select_model(rows)
    timings["selection_seconds"] = round(time.perf_counter() - start, 2)
    baseline_validation = next(e["validation"] for e in experiments if e["config"] == BASELINE_CONFIG)
    selected_validation = next(e["validation"] for e in experiments if e["config"] == best)

    start = time.perf_counter()
    artifact = train_model(dataset, best, artifacts_dir, extra_manifest={
        "protocol_sha256": protocol_sha,
        "selection": {"metric": SELECTION_METRIC, "search_budget": len(SEARCH_SPACE),
                      "validation_average_precision": selected_validation[SELECTION_METRIC]}})
    timings["final_fit_seconds"] = round(time.perf_counter() - start, 2)
    detector = AnomalyDetector.load(artifacts_dir)
    if isinstance(detector, str):
        raise RuntimeError(f"MODEL_NOT_LOADABLE: {detector}")

    stability = []
    for seed in STABILITY_SEEDS:
        model, _n = fit_model(rows, dict(best, random_state=seed))
        stability.append({"random_state": seed, "validation": evaluate_split(model, split_rows(rows, "validation"),
                                                                             best["preprocessing"])})

    stats = reference_stats(reference_population(rows))
    validation_rows = labelled(in_domain(split_rows(rows, "validation")))
    validation_labels = np.array([int(r["label_anomalie"]) for r in validation_rows])
    zscore_validation = zscore_reference_metrics(validation_labels, zscore_scores(stats, feature_matrix(validation_rows)))

    # --- Partition test : lue une seule fois, modèle figé -------------------------------------
    test_all = in_domain(split_rows(rows, "test"))
    start = time.perf_counter()
    test_scores_all = detector.score_vectors(feature_matrix(test_all))
    timings["test_inference_seconds_per_document"] = (time.perf_counter() - start) / max(1, len(test_all))
    test_rows = [r for r in test_all if str(r["label_anomalie"]) in ("0", "1")]
    test_scores = np.array([s for r, s in zip(test_all, test_scores_all) if str(r["label_anomalie"]) in ("0", "1")])
    test_labels = np.array([int(r["label_anomalie"]) for r in test_rows])
    test_metrics = metrics(test_labels, test_scores)
    families = [r["family_id"] for r in test_rows]
    ci = {"average_precision": group_bootstrap(test_labels, test_scores, families,
                                               lambda y, s: average_precision_score(y, -s)),
          "recall": group_bootstrap(test_labels, test_scores, families,
                                    lambda y, s: float(((s < 0) & (y == 1)).sum() / max(1, (y == 1).sum()))),
          "false_positive_rate": group_bootstrap(test_labels, test_scores, families,
                                                 lambda y, s: float(((s < 0) & (y == 0)).sum() / max(1, (y == 0).sum())))}
    zscore_test = zscore_reference_metrics(test_labels, zscore_scores(stats, feature_matrix(test_rows)))
    unlabelled_rows = [r for r in test_all if str(r["label_anomalie"]) not in ("0", "1")]
    unlabelled_scores = np.array([s for r, s in zip(test_all, test_scores_all)
                                  if str(r["label_anomalie"]) not in ("0", "1")])
    out_of_domain = [r for r in rows if r["currency"] != DOMAIN_CURRENCY]
    ap_low = (ci["average_precision"] or {}).get("low")
    verdict = "ACCEPTE" if ap_low is not None and ap_low > test_metrics["prevalence"] else "NON_CONCLUANT"

    evaluation = {
        "protocol_sha256": protocol_sha, "dataset_sha256": dataset_sha, "model_sha256": artifact.model_sha256,
        "model_version": MODEL_VERSION, "selected_config": best, "baseline_config": BASELINE_CONFIG,
        "validation": {"selected": selected_validation, "baseline": baseline_validation,
                       "zscore_reference": zscore_validation},
        "stability_validation": stability,
        "test": {"evaluations": 1, "metrics": test_metrics, "ci95_family_bootstrap": ci,
                 "by_profile": _by(test_rows, test_scores, "profile_id"),
                 "by_anomaly_kind": _by(test_rows, test_scores, "anomaly_kind"),
                 "by_generation_method": _by(test_rows, test_scores, "generation_method"),
                 "by_document_type": _by(test_rows, test_scores, "document_type"),
                 "zscore_reference": zscore_test,
                 "situations_rules_x_signal": _situations(test_rows, test_scores),
                 "unlabelled_repository_documents": {
                     "documents": len(unlabelled_rows),
                     "flagged_share": float((unlabelled_scores < 0).mean()) if len(unlabelled_scores) else None,
                     "situations_rules_x_signal": _situations(unlabelled_rows, unlabelled_scores)}},
        "out_of_domain": {"documents": len(out_of_domain), "currencies": dict(Counter(r["currency"] for r in out_of_domain)),
                          "behaviour": "IA indisponible (OUT_OF_DOMAIN_CURRENCY), aucun score"},
        "reference_stats": stats,
        "acceptance": {"rule": PROTOCOL["acceptance"], "ap_ci_low": ap_low,
                       "test_prevalence": test_metrics["prevalence"], "verdict": verdict},
        "environment": versions(),
    }
    evaluation_dir = Path(evaluation_dir)
    _atomic_write_text(evaluation_dir / "experiments.json",
                       json.dumps(experiments, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "evaluation.json",
                       json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    import io
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(PREDICTION_COLUMNS)
    for row, value in zip(test_all, test_scores_all):
        writer.writerow([row["doc_id"], row["family_id"], row["profile_id"], row["generation_method"],
                         row["anomaly_kind"], row["label_anomalie"], row["compliance_status"], f"{value:.9f}",
                         int(value < 0)])
    _atomic_write_text(evaluation_dir / "test_predictions.csv", buffer.getvalue())
    return evaluation


def main(argv: list[str]) -> int:
    result = run_experiment()
    print(json.dumps({"selected_config": result["selected_config"], "validation": result["validation"]["selected"],
                      "test": result["test"]["metrics"], "acceptance": result["acceptance"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
