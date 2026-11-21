"""Isolation Forest : protocole figé, sélection, calibration du seuil, entraînement reproductible
et évaluation finale sur un ensemble de confirmation jamais consulté.

Population d'entraînement (dimension du protocole v3) : documents synthétiques de développement de la
partition `train`, devise du domaine (EUR), soit « etiquette_0 » (étiquetés 0 seulement, apprentissage de
la normalité), soit « tout_le_train » (tous les documents, étiquettes ignorées : apprentissage non
supervisé classique sur une population contaminée). L'étiquette n'est jamais une entrée du modèle, qui ne
voit que les cinq features contractuelles ; la validation, le test et la confirmation ne servent jamais à
l'ajustement.

Protocole v3 (`PROTOCOL`, écrit et haché dans `ml/evaluation/v3/protocol.json` avant toute mesure) :
budget figé de configurations ; sélection sur la validation par le rappel atteignable sous les
contraintes opérationnelles (précision ≥ 0,95 et faux positifs ≤ 1 %), départage par l'average precision
puis par la simplicité ; seuil calibré sur la validation et intégré au modèle (décalage de `offset_`) ;
qualification sur l'ensemble de confirmation (`ml/data/confirmation/`, généré et figé avant la sélection,
empreinte inscrite dans le protocole), lu une seule fois. Le test du dataset, consulté pour le modèle v2,
est rapporté comme historique. Les protocoles v1 et v2 et leurs résultats restent l'historique.

Convention du score inchangée : `decision_function` ; < 0 atypique (signalé), > 0 normal, = 0
frontière à revoir. Le score est indicatif : il ne modifie jamais la conformité ni le code du rapport.

Commande : `python -m ml.trainer` (depuis la racine, dataset et ensemble de confirmation présents).
"""
from __future__ import annotations

import csv
import hashlib
import io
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
CONFIRMATION = ROOT / "ml" / "data" / "confirmation" / "confirmation.csv"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"
EVALUATION_DIR = ROOT / "ml" / "evaluation" / "v3"
HISTORICAL_PROTOCOL = ROOT / "ml" / "evaluation" / "protocol.json"        # protocole v1, conservé
HISTORICAL_PROTOCOL_V2 = ROOT / "ml" / "evaluation" / "v2" / "protocol.json"  # protocole v2, conservé
MODEL_FILE = "model.joblib"
MANIFEST_FILE = "model_manifest.json"
PROTOCOL_FILE = "protocol.json"
MODEL_VERSION = "edi-isolation-forest-v3"
DOMAIN_CURRENCY = "EUR"
PREPROCESSINGS = ("raw", "signed_log", "signed_log_pca")
POPULATIONS = ("etiquette_0", "tout_le_train")
CONFIRMATION_SHA256 = "799b9b01373b372debc894c529824e632df3870dc655069a2a6fa09aa0796d23"

BASELINE_CONFIG = {"n_estimators": 200, "contamination": "auto", "random_state": 42, "n_jobs": 1,
                   "max_samples": "auto", "max_features": 1.0, "preprocessing": "raw", "population": "etiquette_0"}
SEARCH_SPACE = [
    dict(BASELINE_CONFIG, population=pop, preprocessing=pre, n_estimators=n, max_samples=ms, max_features=mf)
    for pop in POPULATIONS
    for pre in PREPROCESSINGS
    for n in (500, 1000)
    for ms in (256, 1024, 4096)
    for mf in (1.0, 0.8, 0.6)
]
CONSTRAINTS = {"min_precision": 0.95, "max_false_positive_rate": 0.01}
QUALIFICATION = {"subset": "confirmation", "accuracy_min": 0.90, "precision_min": 0.90, "recall_min": 0.80,
                 "false_positive_rate_max": 0.01, "accuracy_target": 0.95, "precision_target": 0.95}
STABILITY_SEEDS = (0, 1, 2, 3, 4, 42)
BOOTSTRAP_REPLICATES = 1000
PREDICTION_COLUMNS = ("doc_id", "family_id", "profile_id", "evaluation_subset", "generation_method", "anomaly_kind",
                      "label_anomalie", "compliance_status", "split", "score", "is_suspect")
PROTOCOL = {
    "version": "edi-if-protocol-v3",
    "previous_versions": {"v1": "ml/evaluation/protocol.json", "v2": "ml/evaluation/v2/protocol.json",
                          "note": "résultats historiques conservés ; le test du dataset a été consulté pour v2"},
    "motivation": ("v2 non qualifié (rappel 0,586) ; analyse des faux négatifs sur la validation : taux rares hors du "
                   "support de la référence mais scores proches des normaux (l'Isolation Forest ne mesure pas la "
                   "distance au-delà du support appris), part des TVA incohérentes indiscernable des documents "
                   "multi-taux ; hypothèse principale : population d'entraînement non filtrée par l'étiquette"),
    "populations": {"etiquette_0": "partition train, EUR, synthétique, développement, étiquette 0",
                    "tout_le_train": "partition train, EUR, synthétique, développement, toutes étiquettes ignorées"},
    "labels": "étiquettes de génération, utilisées pour la sélection, la calibration et l'évaluation seulement",
    "features": list(FEATURE_NAMES),
    "preprocessings": {"raw": "valeurs brutes",
                       "signed_log": "sign(x)·log(1+|x|) sur total_ht et total_tva, log(1+x) sur nb_lignes",
                       "signed_log_pca": "signed_log puis centrage et rotation sur les composantes principales "
                                         "de la population d'entraînement (appris sur le train seul)"},
    "search_space": SEARCH_SPACE,
    "search_budget": len(SEARCH_SPACE),
    "stopping_rule": ("une seule passe sur le budget ; si la configuration retenue n'atteint pas sur la validation un "
                      "rappel ≥ 0,80 sous contraintes, arrêt : verdict NON_QUALIFIE, ensemble de confirmation non lu "
                      "(conservé pour une campagne ultérieure), aucune recherche supplémentaire"),
    "selection": {"partition": "validation",
                  "primary": "rappel maximal sous contraintes (précision ≥ 0,95 et faux positifs ≤ 1 %)",
                  "tie_break": "average precision, puis configuration la plus simple"},
    "threshold": {"partition": "validation", "rule": "plus grand rappel sous contraintes ; à défaut, plus grand F1 "
                  "avec faux positifs ≤ 1 % ; à défaut, plus grand F1", "constraints": CONSTRAINTS,
                  "implementation": "décalage de offset_ : score < 0 signalé, convention inchangée"},
    "stability": {"partition": "validation", "random_states": list(STABILITY_SEEDS)},
    "comparator": "z-score : -max |z| (statistiques de la population d'entraînement), seuil calibré sur la "
                  "validation par la même règle",
    "confirmation": {"file": "ml/data/confirmation/confirmation.csv", "sha256": CONFIRMATION_SHA256,
                     "rule": "lu une seule fois après figement du modèle, du prétraitement et du seuil"},
    "historical_test": "test du dataset (gabarits inédits, distribution décalée), consulté pour v2 : rapporté, "
                       "jamais utilisé pour une décision",
    "uncertainty": f"intervalles percentiles 95 % par rééchantillonnage des familles ({BOOTSTRAP_REPLICATES} tirages)",
    "qualification": QUALIFICATION,
    "qualification_rule": ("QUALIFIE si, sur l'ensemble de confirmation, accuracy ≥ 0,90, précision ≥ 0,90, rappel "
                           "≥ 0,80 et faux positifs ≤ 1 % ; CIBLE_ATTEINTE si en plus accuracy et précision ≥ 0,95 ; "
                           "sinon NON_QUALIFIE (résultats livrés tels quels, sans intégration comme qualifié)"),
    "justification": {"recall_min": "au moins quatre anomalies sur cinq signalées pour que la priorisation soit utile",
                      "false_positive_rate_max": "au plus un document normal sur cent envoyé en revue manuelle"},
    "limits": ("population contaminée : les anomalies non étiquetées du train viennent du même mécanisme de "
               "génération que celles de la validation et de la confirmation, ce qui rend l'évaluation optimiste "
               "face à des types d'anomalies inédits"),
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


def reference_population(rows, population: str = "etiquette_0") -> list[dict]:
    """Population d'entraînement : train, EUR, synthétique, développement ; « etiquette_0 » garde les seuls
    documents étiquetés 0, « tout_le_train » garde tous les documents sans regarder l'étiquette."""
    if population not in POPULATIONS:
        raise ValueError("POPULATION_UNKNOWN")
    base = [r for r in in_domain(split_rows(rows, "train"))
            if r.get("origin") == "SYNTHETIQUE_GENERE" and not r.get("evaluation_subset")]
    return base if population == "tout_le_train" else [r for r in base if str(r.get("label_anomalie")) == "0"]


# ---------------------------------------------------------------------------
# Prétraitements (paramètres appris sur la référence uniquement, sérialisés en JSON)
# ---------------------------------------------------------------------------

def _signed_log(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


def _log_features(matrix: np.ndarray) -> np.ndarray:
    out = matrix.copy()
    out[:, 0] = _signed_log(out[:, 0])   # total_ht
    out[:, 1] = _signed_log(out[:, 1])   # total_tva
    out[:, 4] = np.log1p(out[:, 4])      # nb_lignes
    return out


def fit_preprocessing(name: str, reference: np.ndarray) -> Optional[dict]:
    if name in ("raw", "signed_log"):
        return None
    if name == "signed_log_pca":
        logged = _log_features(reference)
        mean = logged.mean(axis=0)
        eigenvalues, eigenvectors = np.linalg.eigh(np.cov(logged - mean, rowvar=False))
        order = np.argsort(eigenvalues)[::-1]
        components = eigenvectors[:, order].T
        for i, row in enumerate(components):  # signe déterministe : plus grande composante positive
            if row[np.argmax(np.abs(row))] < 0:
                components[i] = -row
        return {"mean": [float(v) for v in mean], "components": [[float(v) for v in row] for row in components]}
    raise ValueError("PREPROCESSING_UNKNOWN")


def preprocess(matrix: np.ndarray, name: str, params: Optional[Mapping[str, Any]] = None) -> np.ndarray:
    if name == "raw":
        return matrix.copy()
    if name == "signed_log":
        return _log_features(matrix)
    if name == "signed_log_pca":
        if not params:
            raise ValueError("PREPROCESSING_PARAMS_MISSING")
        mean = np.asarray(params["mean"], dtype=np.float64)
        components = np.asarray(params["components"], dtype=np.float64)
        if mean.shape != (len(FEATURE_NAMES),) or components.shape != (len(FEATURE_NAMES), len(FEATURE_NAMES)) \
                or not np.isfinite(mean).all() or not np.isfinite(components).all():
            raise ValueError("PREPROCESSING_PARAMS_INVALID")
        return (_log_features(matrix) - mean) @ components.T
    raise ValueError("PREPROCESSING_UNKNOWN")


# ---------------------------------------------------------------------------
# Métriques
# ---------------------------------------------------------------------------

def metrics(labels: np.ndarray, scores: np.ndarray) -> dict:
    """Matrice de confusion au seuil du modèle (score < 0 = signalé) et métriques de rang (-score)."""
    from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score

    labels = np.asarray(labels).astype(int)
    scores = np.asarray(scores, dtype=np.float64)
    if not len(labels):
        return {"n": 0}
    predicted = (scores < 0).astype(int)
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(labels, predicted, labels=[0, 1]).ravel())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    out = {"n": int(len(labels)), "positives": int(labels.sum()), "prevalence": float(labels.mean()),
           "tp": tp, "fp": fp, "tn": tn, "fn": fn, "accuracy": float((tp + tn) / len(labels)),
           "balanced_accuracy": float((recall + specificity) / 2) if 0 < labels.sum() < len(labels) else None,
           "precision": float(precision), "recall": float(recall), "f1": float(f1),
           "false_positive_rate": float(fp / (fp + tn)) if fp + tn else 0.0,
           "false_negative_rate": float(fn / (fn + tp)) if fn + tp else 0.0,
           "flagged": int(predicted.sum()), "flagged_share": float(predicted.mean()), "boundary": int((scores == 0).sum())}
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


def calibrate_threshold(labels: np.ndarray, scores: np.ndarray, constraints: Mapping[str, float] = CONSTRAINTS) -> dict:
    """Seuil t (signalé si score < t) : plus grand rappel sous contraintes ; à défaut, plus grand F1
    avec faux positifs ≤ max ; à défaut, plus grand F1. Candidats : milieux entre scores distincts."""
    labels = np.asarray(labels).astype(int)
    scores = np.asarray(scores, dtype=np.float64)
    unique = np.unique(scores)
    candidates = np.concatenate([[unique[0] - 1e-6], (unique[:-1] + unique[1:]) / 2, [unique[-1] + 1e-6]])
    order = np.argsort(scores)
    sorted_scores, sorted_labels = scores[order], labels[order]
    positives, negatives = int(labels.sum()), int(len(labels) - labels.sum())
    flagged = np.searchsorted(sorted_scores, candidates, side="left")      # nombre de scores < t
    tp = np.concatenate([[0], np.cumsum(sorted_labels)])[flagged]
    fp = flagged - tp
    precision = np.where(flagged > 0, tp / np.maximum(flagged, 1), 0.0)
    recall = tp / max(positives, 1)
    fpr = fp / max(negatives, 1)
    f1 = np.where(precision + recall > 0, 2 * precision * recall / np.maximum(precision + recall, 1e-12), 0.0)
    feasible = (flagged > 0) & (precision >= constraints["min_precision"]) & (fpr <= constraints["max_false_positive_rate"])
    if feasible.any():
        rule, mask, key = "RAPPEL_SOUS_CONTRAINTES", feasible, recall
    elif (fpr <= constraints["max_false_positive_rate"]).any():
        rule, mask, key = "F1_SOUS_BUDGET_FAUX_POSITIFS", fpr <= constraints["max_false_positive_rate"], f1
    else:
        rule, mask, key = "F1", np.ones(len(candidates), dtype=bool), f1
    best_value = key[mask].max()
    chosen = np.flatnonzero(mask & (key == best_value))
    i = chosen[np.argmax(precision[chosen])]  # départage : précision la plus haute
    return {"threshold": float(candidates[i]), "rule": rule, "recall": float(recall[i]),
            "precision": float(precision[i]), "false_positive_rate": float(fpr[i]), "f1": float(f1[i]),
            "feasible_under_constraints": bool(feasible.any())}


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
# Entraînement, sélection, sérialisation
# ---------------------------------------------------------------------------

def fit_model(rows, config: Mapping[str, Any]):
    """IsolationForest ajusté sur la population de référence ; rend (modèle, effectif, paramètres
    du prétraitement)."""
    from sklearn.ensemble import IsolationForest

    reference = reference_population(rows, config.get("population", "etiquette_0"))
    if len(reference) < 50:
        raise ValueError("REFERENCE_POPULATION_TOO_SMALL")
    matrix = feature_matrix(reference)
    params = fit_preprocessing(config["preprocessing"], matrix)
    model = IsolationForest(**{k: config[k] for k in ("n_estimators", "contamination", "random_state", "n_jobs",
                                                      "max_samples", "max_features")})
    model.fit(preprocess(matrix, config["preprocessing"], params))
    return model, len(reference), params


def score(model, rows, preprocessing: str, params: Optional[Mapping[str, Any]] = None) -> np.ndarray:
    if not rows:
        return np.zeros(0)
    return model.decision_function(preprocess(feature_matrix(rows), preprocessing, params))


def _xy(rows) -> tuple[list[dict], np.ndarray]:
    data = labelled(in_domain(rows))
    return data, np.array([int(r["label_anomalie"]) for r in data])


def _complexity(config: Mapping[str, Any]) -> tuple:
    return (POPULATIONS.index(config.get("population", "etiquette_0")), PREPROCESSINGS.index(config["preprocessing"]),
            config["n_estimators"], config["max_samples"], -config["max_features"])


def choose(experiments: list[dict]) -> dict:
    """Plus grand rappel sous contraintes, puis average precision, puis configuration la plus simple."""
    return min(experiments, key=lambda e: (-e["validation_operational"]["recall_under_constraints"],
                                           -(e["validation"]["average_precision"] or 0.0), _complexity(e["config"])))


def evaluate_config(rows, config: Mapping[str, Any]) -> dict:
    model, n_ref, params = fit_model(rows, config)
    data, labels = _xy(split_rows(rows, "validation"))
    scores = score(model, data, config["preprocessing"], params)
    calibration = calibrate_threshold(labels, scores)
    return {"config": dict(config), "reference_rows": n_ref, "validation": metrics(labels, scores),
            "validation_operational": {"recall_under_constraints": calibration["recall"]
                                       if calibration["feasible_under_constraints"] else 0.0, **calibration}}


def select_model(rows, search_space=None) -> tuple[dict, list[dict]]:
    experiments = [evaluate_config(rows, config) for config in (SEARCH_SPACE if search_space is None else search_space)]
    return choose(experiments)["config"], experiments


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def versions() -> dict:
    import joblib
    import sklearn
    return {"sklearn_version": sklearn.__version__, "joblib_version": joblib.__version__,
            "numpy_version": np.__version__, "python_version": platform.python_version()}


def _atomic_write_text(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    os.close(fd)
    try:
        Path(tmp).write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def train_model(dataset: Path, config: Mapping[str, Any], artifacts_dir: Path = ARTIFACTS_DIR,
                extra_manifest: Optional[Mapping[str, Any]] = None, threshold: float = 0.0) -> ModelArtifact:
    """Entraîne sur la population de référence, intègre le seuil calibré (offset_ += seuil), puis
    sérialise atomiquement le modèle et son manifeste. Jamais appelé pendant une requête."""
    import joblib

    dataset = Path(dataset)
    rows = load_rows(dataset)
    model, n_ref, params = fit_model(rows, config)
    model.offset_ = float(model.offset_ + threshold)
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
        "parameters": dict(config), "preprocessing": config["preprocessing"], "preprocessing_params": params,
        "threshold": {"decision_offset_shift": float(threshold),
                      "convention": "decision_function < 0 signalé ; seuil calibré intégré à offset_"},
        "feature_schema_version": FEATURE_SCHEMA_VERSION, "feature_schema_sha256": feature_schema_sha256(),
        "features": list(FEATURE_NAMES), "domain": {"currency": DOMAIN_CURRENCY},
        "dataset_file": "ml/data/dataset.csv", "dataset_sha256": sha256_file(dataset),
        "reference_population": {"rows": n_ref, "population": config.get("population", "etiquette_0"),
                                 "definition": PROTOCOL["populations"][config.get("population", "etiquette_0")]},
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
        groups[row.get(key) or "AUCUN"].append((int(row["label_anomalie"]), value))
    return {name: metrics(np.array([i[0] for i in items]), np.array([i[1] for i in items]))
            for name, items in sorted(groups.items())}


def _situations(rows, scores) -> dict:
    """Croisement descriptif conformité (règles exécutées) × signal statistique (score < 0)."""
    counter = Counter((r["compliance_status"], "SIGNAL" if s < 0 else "PAS_DE_SIGNAL") for r, s in zip(rows, scores))
    return {f"{k[0]} | {k[1]}": v for k, v in sorted(counter.items())}


def _evaluate(rows, scores, labels) -> dict:
    from sklearn.metrics import average_precision_score

    families = [r["family_id"] for r in rows]
    out = {"metrics": metrics(labels, scores),
           "ci95_family_bootstrap": {
               "accuracy": group_bootstrap(labels, scores, families, lambda y, s: float(((s < 0) == (y == 1)).mean())),
               "precision": group_bootstrap(labels, scores, families,
                                            lambda y, s: float(((s < 0) & (y == 1)).sum() / max(1, (s < 0).sum()))),
               "recall": group_bootstrap(labels, scores, families,
                                         lambda y, s: float(((s < 0) & (y == 1)).sum() / max(1, (y == 1).sum()))),
               "false_positive_rate": group_bootstrap(labels, scores, families,
                                                      lambda y, s: float(((s < 0) & (y == 0)).sum() / max(1, (y == 0).sum()))),
               "average_precision": group_bootstrap(labels, scores, families, lambda y, s: average_precision_score(y, -s))},
           "by_profile": _by(rows, scores, "profile_id"), "by_anomaly_kind": _by(rows, scores, "anomaly_kind"),
           "by_generation_method": _by(rows, scores, "generation_method"),
           "by_document_type": _by(rows, scores, "document_type"),
           "situations_rules_x_signal": _situations(rows, scores)}
    return out


def qualification_verdict(subset_metrics: Mapping[str, Any]) -> dict:
    q = QUALIFICATION
    if not subset_metrics.get("n"):
        return {"checks": {}, "target_95_met": False, "verdict": "NON_QUALIFIE", "reason": "SOUS_ENSEMBLE_VIDE"}
    checks = {"accuracy": subset_metrics["accuracy"] >= q["accuracy_min"],
              "precision": subset_metrics["precision"] >= q["precision_min"],
              "recall": subset_metrics["recall"] >= q["recall_min"],
              "false_positive_rate": subset_metrics["false_positive_rate"] <= q["false_positive_rate_max"]}
    target = subset_metrics["accuracy"] >= q["accuracy_target"] and subset_metrics["precision"] >= q["precision_target"]
    verdict = "NON_QUALIFIE" if not all(checks.values()) else ("CIBLE_ATTEINTE" if target else "QUALIFIE")
    return {"checks": checks, "target_95_met": bool(target and all(checks.values())), "verdict": verdict}


def _write_predictions(path: Path, rows, scores) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(PREDICTION_COLUMNS)
    for row, value in zip(rows, scores):
        writer.writerow([row["doc_id"], row["family_id"], row["profile_id"], row.get("evaluation_subset", ""),
                         row["generation_method"], row["anomaly_kind"], row["label_anomalie"], row["compliance_status"],
                         row["split"], f"{value:.9f}", int(value < 0)])
    _atomic_write_text(path, buffer.getvalue())


def load_confirmation(path: Path, expected_sha256: str, dataset_rows) -> list[dict]:
    """Ensemble de confirmation : empreinte figée vérifiée, indépendance du dataset contrôlée."""
    if sha256_file(path) != expected_sha256:
        raise ValueError("CONFIRMATION_CHANGED")
    rows = load_rows(path)
    if any(r["split"] != "confirmation" for r in rows):
        raise ValueError("CONFIRMATION_SPLIT_INVALID")
    shared_docs = {r["source_document_sha256"] for r in rows} & {r["source_document_sha256"] for r in dataset_rows}
    shared_families = {r["family_id"] for r in rows} & {r["family_id"] for r in dataset_rows}
    if shared_docs or shared_families:
        raise ValueError("CONFIRMATION_NOT_INDEPENDENT")
    return labelled(in_domain(rows))


def run_experiment(dataset: Path = DATASET, artifacts_dir: Path = ARTIFACTS_DIR,
                   evaluation_dir: Path = EVALUATION_DIR, confirmation_path: Path = CONFIRMATION,
                   confirmation_sha256: str = CONFIRMATION_SHA256) -> dict:
    """Sélection et calibration sur la validation → modèle figé → stabilité → confirmation lue une fois
    (si le seuil de validation est atteint) → test historique rapporté."""
    from ml.detector import AnomalyDetector

    protocol_sha = freeze_protocol(evaluation_dir)
    rows = load_rows(dataset)
    dataset_sha = sha256_file(dataset)
    timings = {}

    start = time.perf_counter()
    best, experiments = select_model(rows)
    timings["selection_seconds"] = round(time.perf_counter() - start, 2)
    selected = next(e for e in experiments if e["config"] == best)
    threshold = selected["validation_operational"]["threshold"]

    artifact = train_model(dataset, best, artifacts_dir, threshold=threshold, extra_manifest={
        "protocol_sha256": protocol_sha,
        "selection": {"search_budget": len(experiments), "validation": selected["validation"],
                      "validation_operational": selected["validation_operational"]}})
    detector = AnomalyDetector.load(artifacts_dir)
    if isinstance(detector, str):
        raise RuntimeError(f"MODEL_NOT_LOADABLE: {detector}")

    validation_rows, validation_labels = _xy(split_rows(rows, "validation"))
    validation_scores = detector.score_vectors(feature_matrix(validation_rows))
    stability = []
    for seed in STABILITY_SEEDS:
        stability.append(evaluate_config(rows, dict(best, random_state=seed)) | {"random_state": seed})
    stats = reference_stats(reference_population(rows, best["population"]))
    z_validation = zscore_scores(stats, feature_matrix(validation_rows))
    z_calibration = calibrate_threshold(validation_labels, z_validation)

    # --- Partition test : lue une seule fois, modèle, prétraitement et seuil figés -------------
    test_all = in_domain(split_rows(rows, "test"))
    start = time.perf_counter()
    test_scores_all = detector.score_vectors(feature_matrix(test_all))
    timings["test_inference_seconds_per_document"] = (time.perf_counter() - start) / max(1, len(test_all))
    keep = [str(r["label_anomalie"]) in ("0", "1") for r in test_all]
    test_rows = [r for r, k in zip(test_all, keep) if k]
    test_scores = test_scores_all[np.array(keep, dtype=bool)]
    test_labels = np.array([int(r["label_anomalie"]) for r in test_rows])
    z_test = zscore_scores(stats, feature_matrix(test_rows)) - z_calibration["threshold"]
    subsets = {}
    for name in ("gabarits_inedits", "distribution_decalee"):
        mask = np.array([r.get("evaluation_subset") == name for r in test_rows], dtype=bool)
        subsets[name] = _evaluate([r for r, m in zip(test_rows, mask) if m], test_scores[mask], test_labels[mask])
        subsets[name]["zscore_reference"] = metrics(test_labels[mask], z_test[mask])
    combined = _evaluate(test_rows, test_scores, test_labels)
    combined["zscore_reference"] = metrics(test_labels, z_test)
    unlabelled = [(r, s) for r, s, k in zip(test_all, test_scores_all, keep) if not k]

    # --- Confirmation : lue une seule fois, seulement si la règle d'arrêt ne s'applique pas -----
    validation_recall = selected["validation_operational"]["recall_under_constraints"]
    confirmation_rows, confirmation_scores = [], np.zeros(0)
    if validation_recall < QUALIFICATION["recall_min"]:
        confirmation = {"evaluations": 0, "sha256": confirmation_sha256,
                        "status": "non lue : règle d'arrêt (rappel de validation sous contraintes insuffisant)"}
        verdict = {"checks": {}, "target_95_met": False, "verdict": "NON_QUALIFIE",
                   "reason": "SEUIL_VALIDATION_NON_ATTEINT", "validation_recall_under_constraints": validation_recall}
    else:
        confirmation_rows = load_confirmation(confirmation_path, confirmation_sha256, rows)
        confirmation_scores = detector.score_vectors(feature_matrix(confirmation_rows))
        confirmation_labels = np.array([int(r["label_anomalie"]) for r in confirmation_rows])
        confirmation = {"evaluations": 1, "sha256": confirmation_sha256,
                        **_evaluate(confirmation_rows, confirmation_scores, confirmation_labels)}
        confirmation["zscore_reference"] = metrics(confirmation_labels,
                                                   zscore_scores(stats, feature_matrix(confirmation_rows))
                                                   - z_calibration["threshold"])
        verdict = qualification_verdict(confirmation["metrics"])

    evaluation = {
        "protocol_sha256": protocol_sha, "dataset_sha256": dataset_sha, "model_sha256": artifact.model_sha256,
        "model_version": MODEL_VERSION, "selected_config": best, "threshold": selected["validation_operational"],
        "validation": {"metrics_at_threshold": metrics(validation_labels, validation_scores),
                       "zscore_reference": metrics(validation_labels, z_validation - z_calibration["threshold"]),
                       "zscore_calibration": z_calibration},
        "stability_validation": [{"random_state": s["random_state"], "validation": s["validation"],
                                  "validation_operational": s["validation_operational"]} for s in stability],
        "confirmation": confirmation,
        "test": {"status": "historique : consulté pour le modèle v2, jamais utilisé pour une décision",
                 "subsets": subsets, "combined": combined,
                 "unlabelled_repository_documents": {
                     "documents": len(unlabelled),
                     "flagged_share": float(np.mean([s < 0 for _r, s in unlabelled])) if unlabelled else None}},
        "out_of_domain": {"documents": len(rows) - len(in_domain(rows)),
                          "behaviour": "IA indisponible (OUT_OF_DOMAIN_CURRENCY), aucun score"},
        "reference_stats": stats,
        "qualification": {"rule": PROTOCOL["qualification_rule"], "criteria": QUALIFICATION, **verdict},
        "historical": {"v1": "ml/evaluation/evaluation.json", "v2": "ml/evaluation/v2/evaluation.json",
                       "note": "évaluations antérieures conservées ; leurs tests ne sont jamais réutilisés comme confirmation"},
        "environment": versions(),
    }
    evaluation_dir = Path(evaluation_dir)
    _atomic_write_text(evaluation_dir / "experiments.json", json.dumps(experiments, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "evaluation.json", json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    _write_predictions(evaluation_dir / "test_predictions.csv", test_all, test_scores_all)
    _write_predictions(evaluation_dir / "validation_predictions.csv", validation_rows, validation_scores)
    if confirmation_rows:
        _write_predictions(evaluation_dir / "confirmation_predictions.csv", confirmation_rows, confirmation_scores)
    return evaluation


def main(argv: list[str]) -> int:
    result = run_experiment()
    print(json.dumps({"selected_config": result["selected_config"], "threshold": result["threshold"],
                      "confirmation": result["confirmation"].get("metrics"), "qualification": result["qualification"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
