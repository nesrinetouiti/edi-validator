"""Isolation Forest : protocole figé, sélection robuste par validation croisée groupée multi-graines,
calibration du seuil, entraînement reproductible et évaluation finale sur un ensemble de
confirmation jamais consulté.

Protocole v4 (`PROTOCOL`, écrit et haché dans `ml/evaluation/v4/protocol.json` avant toute mesure) :

* **données de sélection** : développement seul (partitions `train` et `validation` du dataset,
  synthétique, EUR, hors sous-ensembles réservés), réparti en cinq plis stratifiés groupés par famille
  (`folds.csv`, empreinte consignée) ; le test du dataset et la confirmation v1, consultés, ne servent à
  aucune décision ;
* **population d'entraînement** : « etiquette_0 » (étiquetés 0) ou « tout_le_train » (tous, étiquettes
  ignorées) ; l'étiquette n'est jamais une entrée du modèle, qui ne voit que les cinq features
  contractuelles, éventuellement transformées (`signed_log`) ;
* **sélection** : pour chaque configuration et chacune de trois graines prédéfinies, scores hors pli
  regroupés, seuil calibré sur ces scores ; critère robuste = rappel sous contraintes (précision ≥ 0,95,
  faux positifs ≤ 1 %) de la **plus mauvaise graine** ; départage par l'average precision moyenne puis
  par la simplicité. Les graines mesurent la stabilité ; le modèle livré utilise la graine 42 ;
* **seuil livré** : médiane des seuils des trois graines, intégré au modèle (décalage de `offset_`) ;
* **estimation honnête** : validation croisée imbriquée groupée (cinq plis externes, quatre internes,
  sélection et seuil refaits dans chaque pli externe) ;
* **règle d'arrêt** : la confirmation n'est lue que si le critère robuste ≥ 0,80 **et** l'estimation
  imbriquée satisfait les minima ; sinon NON_QUALIFIE, confirmation conservée non lue ;
* **qualification** : sur la confirmation v2 (`ml/data/confirmation_v2/`, mécanisme de génération
  indépendant, empreinte inscrite dans le protocole), lue une seule fois.

Les protocoles v1, v2 et v3 et leurs résultats restent l'historique.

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
CONFIRMATION = ROOT / "ml" / "data" / "confirmation_v2" / "confirmation.csv"
HISTORICAL_CONFIRMATION_V1 = ROOT / "ml" / "data" / "confirmation" / "confirmation.csv"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"
EVALUATION_DIR = ROOT / "ml" / "evaluation" / "v4"
HISTORICAL_PROTOCOL = ROOT / "ml" / "evaluation" / "protocol.json"            # protocole v1, conservé
HISTORICAL_PROTOCOL_V2 = ROOT / "ml" / "evaluation" / "v2" / "protocol.json"  # protocole v2, conservé
HISTORICAL_PROTOCOL_V3 = ROOT / "ml" / "evaluation" / "v3" / "protocol.json"  # protocole v3, conservé
MODEL_FILE = "model.joblib"
MANIFEST_FILE = "model_manifest.json"
PROTOCOL_FILE = "protocol.json"
MODEL_VERSION = "edi-isolation-forest-v4"
DOMAIN_CURRENCY = "EUR"
DEVELOPMENT_SPLITS = ("train", "validation")
PREPROCESSINGS = ("raw", "signed_log", "signed_log_pca")   # tous acceptés à l'inférence
POPULATIONS = ("etiquette_0", "tout_le_train")
CONFIRMATION_SHA256 = "2de96cd23445e919cb7d700efa88bd1bb1471d32d4503331be93e078ca3bcfb4"
CONFIRMATION_V1_SHA256 = "799b9b01373b372debc894c529824e632df3870dc655069a2a6fa09aa0796d23"
N_FOLDS = 5
NESTED_INNER_FOLDS = 4
FOLD_SEED = 20261124
SELECTION_SEEDS = (42, 0, 1)
DELIVERED_SEED = 42

BASELINE_CONFIG = {"n_estimators": 200, "contamination": "auto", "random_state": DELIVERED_SEED, "n_jobs": 1,
                   "max_samples": "auto", "max_features": 1.0, "preprocessing": "raw", "population": "etiquette_0"}
V3_SELECTED_CONFIG = dict(BASELINE_CONFIG, population="tout_le_train", n_estimators=500, max_samples=256,
                          max_features=0.8)
SEARCH_SPACE = [
    dict(BASELINE_CONFIG, population=pop, preprocessing=pre, n_estimators=n, max_samples=ms, max_features=mf)
    for pop in POPULATIONS
    for pre in ("raw", "signed_log")
    for n in (500, 1000)
    for ms in (256, 1024)
    for mf in (1.0, 0.8)
]
CONSTRAINTS = {"min_precision": 0.95, "max_false_positive_rate": 0.01}
QUALIFICATION = {"subset": "confirmation_v2", "accuracy_min": 0.90, "precision_min": 0.90, "recall_min": 0.80,
                 "false_positive_rate_max": 0.01, "accuracy_target": 0.95, "precision_target": 0.95}
BOOTSTRAP_REPLICATES = 1000
PREDICTION_COLUMNS = ("doc_id", "family_id", "profile_id", "evaluation_subset", "generation_method", "anomaly_kind",
                      "label_anomalie", "compliance_status", "split", "score", "is_suspect")
PROTOCOL = {
    "version": "edi-if-protocol-v4",
    "previous_versions": {"v1": "ml/evaluation/protocol.json", "v2": "ml/evaluation/v2/protocol.json",
                          "v3": "ml/evaluation/v3/protocol.json",
                          "note": "résultats historiques conservés ; le test du dataset et la confirmation v1 ont été "
                                  "consultés et ne servent à aucune décision"},
    "motivation": ("v3 NON_QUALIFIE sur la confirmation v1 (rappel 0,752) : ce résultat a motivé la campagne, il ne sert "
                   "ni au choix des paramètres ni au seuil. Rappel de validation v3 entre 0,747 et 0,846 selon la "
                   "graine : sélection trop dépendante d'une graine et d'une validation de 91 anomalies"),
    "diagnosis_development_only": {
        "identical_vectors_with_opposite_labels": 0,
        "feature_extraction": "ratio = total_tva / total_ht exact sur tous les documents ; nb_lignes = 0 pour AIFE ; "
                              "ordre contractuel vérifié ; qualification indépendante du dataset : 0 écart",
        "labels": "étiquette 1 = anomalie injectée (5 familles) ; violations ordinaires et variantes étiquetées 0 ; "
                  "contrôle indépendant dans le XML : TVA totale ≠ somme des ventilations pour 100 % des familles de "
                  "TVA incohérente, égalité pour 100 % des autres",
        "signal": "la coordonnée log(ratio_tva_ht / (taux_tva / 100)), calculée depuis les cinq features, sépare 97 % "
                  "des TVA incohérentes mono-taux et 80 % des multi-taux au seuil laissant passer 1 % des normaux : "
                  "l'information est présente dans les entrées",
        "model": "l'Isolation Forest donne aux TVA incohérentes des scores atteints par 4 à 12 % des normaux (montants "
                 "légitimement élevés) : difficulté du modèle, pas information absente ; 1 TVA incohérente détectée "
                 "sur 8 en validation quelle que soit la configuration",
        "exploratory_probes": ("sondes déclarées sur la validation, hors budget de sélection : coordonnée de cohérence "
                               "ajoutée aux entrées (brutes ou log), reparamétrisations sans perte d'information "
                               "(montant, cohérence, taux, lignes), avec les deux populations : toutes moins bonnes que "
                               "les entrées brutes (rappel sous contraintes 0 à 0,64 contre 0,75 à 0,85) ; non retenues"),
    },
    "populations": {"etiquette_0": "partitions train et validation, EUR, synthétique, développement, étiquette 0",
                    "tout_le_train": "partitions train et validation, EUR, synthétique, développement, toutes "
                                     "étiquettes ignorées"},
    "labels": "étiquettes de génération, utilisées pour la sélection, la calibration et l'évaluation seulement",
    "features": list(FEATURE_NAMES),
    "preprocessings": {"raw": "valeurs brutes",
                       "signed_log": "sign(x)·log(1+|x|) sur total_ht et total_tva, log(1+x) sur nb_lignes"},
    "search_space": SEARCH_SPACE,
    "search_budget": {"configurations": len(SEARCH_SPACE),
                      "fits_selection": len(SEARCH_SPACE) * N_FOLDS * len(SELECTION_SEEDS),
                      "fits_nested": N_FOLDS * len(SEARCH_SPACE) * NESTED_INNER_FOLDS,
                      "baselines": ["IsolationForest par défaut (200 arbres, étiquette 0, brut)",
                                    "configuration retenue en v3", "z-score -max|z|"],
                      "resources": "un processus, n_jobs = 1, durée cible inférieure à deux heures"},
    "cross_validation": {"partitions": list(DEVELOPMENT_SPLITS), "folds": N_FOLDS, "seed": FOLD_SEED,
                         "method": "StratifiedGroupKFold (sklearn), groupes = familles, strates = étiquette",
                         "groups_note": ("une famille regroupe un document, ses variantes et ses dérivés ; les features "
                                         "ne dépendent pas du gabarit (qualification : features attendues calculées "
                                         "depuis la spécification seule), le gabarit n'est donc pas un groupe distinct"),
                         "fit_rule": "prétraitement et modèle appris sur les plis d'entraînement seulement"},
    "selection": {"seeds": list(SELECTION_SEEDS),
                  "primary": "rappel sous contraintes de la plus mauvaise graine (scores hors pli regroupés)",
                  "tie_break": "average precision moyenne des graines, puis configuration la plus simple",
                  "seeds_role": "mesure de stabilité ; le modèle livré est un seul Isolation Forest de graine 42"},
    "threshold": {"rule": "par graine : plus grand rappel sous contraintes sur les scores hors pli ; à défaut, plus "
                          "grand F1 avec faux positifs ≤ 1 % ; à défaut, plus grand F1 ; seuil livré = médiane des "
                          "trois graines", "constraints": CONSTRAINTS,
                  "implementation": "décalage de offset_ : score < 0 signalé, convention inchangée",
                  "comparability": "contamination « auto » : offset_ = -0,5 et normalisation par max_samples, les "
                                   "scores des modèles de plis et du modèle final sont sur la même échelle"},
    "final_model": "configuration retenue, graine 42, appris sur toute la population de développement",
    "nested_estimate": {"outer_folds": N_FOLDS, "inner_folds": NESTED_INNER_FOLDS, "inner_seed": DELIVERED_SEED,
                        "rule": "dans chaque pli externe : sélection et seuil par la même règle sur les plis internes "
                                "(une graine), modèle appris sur le reste du développement, pli externe noté"},
    "stopping_rule": ("une seule passe sur le budget ; confirmation lue seulement si le critère robuste ≥ 0,80 et si "
                      "l'estimation imbriquée satisfait les quatre minima ; sinon NON_QUALIFIE, confirmation non lue "
                      "et conservée, aucune recherche supplémentaire sans décision de la responsable"),
    "comparator": "z-score : -max |z| (statistiques de la population d'entraînement), seuil calibré hors pli",
    "confirmation": {"file": "ml/data/confirmation_v2/confirmation.csv", "sha256": CONFIRMATION_SHA256,
                     "generator": "ml/confirmation_generator.py (lois propres, voir son manifeste)",
                     "rule": "lue une seule fois après figement du modèle, du prétraitement et du seuil"},
    "historical_evaluations": {"dataset_test": "consulté pour v2 et v3", "confirmation_v1": CONFIRMATION_V1_SHA256,
                               "use": "rapportés après la décision, jamais utilisés pour une décision"},
    "uncertainty": f"intervalles percentiles 95 % par rééchantillonnage des familles ({BOOTSTRAP_REPLICATES} tirages)",
    "qualification": QUALIFICATION,
    "qualification_rule": ("QUALIFIE si, sur la confirmation v2, accuracy ≥ 0,90, précision ≥ 0,90, rappel ≥ 0,80 et "
                           "faux positifs ≤ 1 % ; CIBLE_ATTEINTE si en plus accuracy et précision ≥ 0,95 ; sinon "
                           "NON_QUALIFIE (résultats livrés tels quels, sans intégration comme qualifié)"),
    "justification": {"recall_min": "au moins quatre anomalies sur cinq signalées pour que la priorisation soit utile",
                      "false_positive_rate_max": "au plus un document normal sur cent envoyé en revue manuelle"},
    "limits": ("population « tout_le_train » contaminée par des anomalies du même mécanisme de génération que le "
               "développement ; la confirmation v2 change les lois des documents normaux mais garde les définitions "
               "des anomalies, qui définissent la classe positive"),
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


def population_rows(rows, population: str = "etiquette_0") -> list[dict]:
    """Population d'entraînement extraite de `rows` : EUR, synthétique, hors sous-ensembles réservés ;
    « etiquette_0 » garde les seuls documents étiquetés 0, « tout_le_train » garde tous les documents
    sans regarder l'étiquette."""
    if population not in POPULATIONS:
        raise ValueError("POPULATION_UNKNOWN")
    base = [r for r in in_domain(rows) if r.get("origin") == "SYNTHETIQUE_GENERE" and not r.get("evaluation_subset")]
    return base if population == "tout_le_train" else [r for r in base if str(r.get("label_anomalie")) == "0"]


def reference_population(rows, population: str = "etiquette_0") -> list[dict]:
    """Population d'entraînement du modèle livré : partitions de développement (train + validation)."""
    return population_rows([r for r in rows if r.get("split") in DEVELOPMENT_SPLITS], population)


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

def fit_on(population: list, config: Mapping[str, Any]):
    """IsolationForest ajusté sur `population` ; rend (modèle, paramètres du prétraitement)."""
    from sklearn.ensemble import IsolationForest

    if len(population) < 50:
        raise ValueError("REFERENCE_POPULATION_TOO_SMALL")
    matrix = feature_matrix(population)
    params = fit_preprocessing(config["preprocessing"], matrix)
    model = IsolationForest(**{k: config[k] for k in ("n_estimators", "contamination", "random_state", "n_jobs",
                                                      "max_samples", "max_features")})
    model.fit(preprocess(matrix, config["preprocessing"], params))
    return model, params


def fit_model(rows, config: Mapping[str, Any]):
    """Modèle livré : population de développement ; rend (modèle, effectif, paramètres)."""
    reference = reference_population(rows, config.get("population", "etiquette_0"))
    model, params = fit_on(reference, config)
    return model, len(reference), params


def score(model, rows, preprocessing: str, params: Optional[Mapping[str, Any]] = None) -> np.ndarray:
    if not rows:
        return np.zeros(0)
    return model.decision_function(preprocess(feature_matrix(rows), preprocessing, params))


def _complexity(config: Mapping[str, Any]) -> tuple:
    return (POPULATIONS.index(config.get("population", "etiquette_0")), PREPROCESSINGS.index(config["preprocessing"]),
            config["n_estimators"], config["max_samples"] if isinstance(config["max_samples"], int) else 0,
            -config["max_features"])


def development_rows(rows) -> list[dict]:
    """Documents étiquetés du développement : partitions train + validation, EUR, synthétiques."""
    return labelled(population_rows([r for r in rows if r.get("split") in DEVELOPMENT_SPLITS], "tout_le_train"))


def assign_folds(rows, n_folds: int = N_FOLDS, seed: int = FOLD_SEED) -> list[int]:
    """Plis stratifiés sur l'étiquette et groupés par famille (aucune famille sur deux plis)."""
    from sklearn.model_selection import StratifiedGroupKFold

    labels = np.array([int(r["label_anomalie"]) for r in rows])
    groups = np.array([r["family_id"] for r in rows])
    folds = np.full(len(rows), -1)
    splitter = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    for k, (_train, test) in enumerate(splitter.split(np.zeros(len(rows)), labels, groups)):
        folds[test] = k
    if (folds < 0).any():
        raise ValueError("FOLD_ASSIGNMENT_INCOMPLETE")
    by_family = defaultdict(set)
    for row, fold in zip(rows, folds):
        by_family[row["family_id"]].add(int(fold))
    if any(len(v) > 1 for v in by_family.values()):
        raise ValueError("FAMILY_ACROSS_FOLDS")
    return [int(f) for f in folds]


def oof_scores(rows, folds, config: Mapping[str, Any], seed: int) -> np.ndarray:
    """Scores hors pli : pour chaque pli, modèle appris sur la population des autres plis."""
    folds = np.asarray(folds)
    out = np.zeros(len(rows))
    for k in sorted(set(folds.tolist())):
        train = population_rows([r for r, f in zip(rows, folds) if f != k], config.get("population", "etiquette_0"))
        model, params = fit_on(train, dict(config, random_state=seed))
        held = [r for r, f in zip(rows, folds) if f == k]
        out[folds == k] = score(model, held, config["preprocessing"], params)
    return out


def cv_evaluate(rows, folds, config: Mapping[str, Any], seeds=SELECTION_SEEDS) -> dict:
    """Critère robuste d'une configuration : par graine, seuil calibré sur les scores hors pli regroupés."""
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    folds_arr = np.asarray(folds)
    per_seed = []
    for seed in seeds:
        scores = oof_scores(rows, folds, config, seed)
        calibration = calibrate_threshold(labels, scores)
        shifted = scores - calibration["threshold"]
        per_seed.append({
            "seed": seed, "recall_under_constraints": calibration["recall"]
            if calibration["feasible_under_constraints"] else 0.0, "calibration": calibration,
            "pooled_at_threshold": metrics(labels, shifted),
            "per_fold_at_threshold": [metrics(labels[folds_arr == k], shifted[folds_arr == k])
                                      for k in sorted(set(folds_arr.tolist()))]})
    recalls = [s["recall_under_constraints"] for s in per_seed]
    aps = [s["pooled_at_threshold"]["average_precision"] or 0.0 for s in per_seed]
    return {"config": dict(config), "robust_recall": float(min(recalls)), "mean_recall": float(np.mean(recalls)),
            "std_recall": float(np.std(recalls)), "mean_average_precision": float(np.mean(aps)),
            "threshold": float(np.median([s["calibration"]["threshold"] for s in per_seed])), "per_seed": per_seed}


def choose(results: list[dict]) -> dict:
    """Plus grand rappel robuste (plus mauvaise graine), puis average precision moyenne, puis simplicité."""
    return min(results, key=lambda e: (-e["robust_recall"], -e["mean_average_precision"], _complexity(e["config"])))


def nested_estimate(rows, folds, search_space) -> dict:
    """Validation croisée imbriquée : sélection et seuil refaits dans chaque pli externe (une graine)."""
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    folds = np.asarray(folds)
    scores = np.zeros(len(rows))
    chosen = []
    for k in sorted(set(folds.tolist())):
        inner_rows = [r for r, f in zip(rows, folds) if f != k]
        inner_folds = assign_folds(inner_rows, NESTED_INNER_FOLDS, FOLD_SEED + 1 + k)
        results = [cv_evaluate(inner_rows, inner_folds, c, seeds=(DELIVERED_SEED,)) for c in search_space]
        best = choose(results)
        model, params = fit_on(population_rows(inner_rows, best["config"]["population"]),
                               dict(best["config"], random_state=DELIVERED_SEED))
        held = [r for r, f in zip(rows, folds) if f == k]
        scores[folds == k] = score(model, held, best["config"]["preprocessing"], params) - best["threshold"]
        chosen.append({"outer_fold": k, "config": best["config"], "inner_robust_recall": best["robust_recall"],
                       "threshold": best["threshold"],
                       "outer_metrics": metrics(labels[folds == k], scores[folds == k])})
    return {"pooled": metrics(labels, scores), "by_outer_fold": chosen, "scores": scores}


def zscore_oof(rows, folds, population: str) -> np.ndarray:
    folds = np.asarray(folds)
    out = np.zeros(len(rows))
    for k in sorted(set(folds.tolist())):
        stats = reference_stats(population_rows([r for r, f in zip(rows, folds) if f != k], population))
        out[folds == k] = zscore_scores(stats, feature_matrix([r for r, f in zip(rows, folds) if f == k]))
    return out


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


def _write_folds(path: Path, rows, folds) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("doc_id", "family_id", "template_id", "profile_id", "label_anomalie", "split", "fold"))
    for row, fold in zip(rows, folds):
        writer.writerow((row["doc_id"], row["family_id"], row.get("template_id", ""), row["profile_id"],
                         row["label_anomalie"], row["split"], fold))
    _atomic_write_text(path, buffer.getvalue())
    return sha256_file(path)


def _write_scores(path: Path, rows, scores, extra: Optional[list] = None) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(PREDICTION_COLUMNS + (("fold",) if extra is not None else ()))
    for i, (row, value) in enumerate(zip(rows, scores)):
        writer.writerow([row["doc_id"], row["family_id"], row["profile_id"], row.get("evaluation_subset", ""),
                         row["generation_method"], row["anomaly_kind"], row["label_anomalie"], row["compliance_status"],
                         row["split"], f"{value:.9f}", int(value < 0)] + ([extra[i]] if extra is not None else []))
    _atomic_write_text(path, buffer.getvalue())


def _summary(result: Mapping[str, Any]) -> dict:
    return {k: result[k] for k in ("config", "robust_recall", "mean_recall", "std_recall", "mean_average_precision",
                                   "threshold")}


def run_experiment(dataset: Path = DATASET, artifacts_dir: Path = ARTIFACTS_DIR,
                   evaluation_dir: Path = EVALUATION_DIR, confirmation_path: Path = CONFIRMATION,
                   confirmation_sha256: str = CONFIRMATION_SHA256, search_space=None) -> dict:
    """Validation croisée groupée multi-graines → configuration robuste → estimation imbriquée → règle
    d'arrêt → modèle figé → confirmation lue une fois → évaluations historiques rapportées."""
    from ml.detector import AnomalyDetector

    space = SEARCH_SPACE if search_space is None else search_space
    evaluation_dir = Path(evaluation_dir)
    protocol_sha = freeze_protocol(evaluation_dir)
    rows = load_rows(dataset)
    dataset_sha = sha256_file(dataset)
    timings = {}
    dev = development_rows(rows)
    folds = assign_folds(dev)
    folds_sha = _write_folds(evaluation_dir / "folds.csv", dev, folds)
    labels = np.array([int(r["label_anomalie"]) for r in dev])

    start = time.perf_counter()
    results = [cv_evaluate(dev, folds, config) for config in space]
    timings["selection_seconds"] = round(time.perf_counter() - start, 2)
    selected = choose(results)
    best, threshold = selected["config"], selected["threshold"]
    baselines = {"isolation_forest_default": _summary(cv_evaluate(dev, folds, BASELINE_CONFIG)),
                 "v3_selected_config": _summary(next((r for r in results if r["config"] == V3_SELECTED_CONFIG),
                                                     None) or cv_evaluate(dev, folds, V3_SELECTED_CONFIG))}
    z_oof = zscore_oof(dev, folds, best["population"])
    z_calibration = calibrate_threshold(labels, z_oof)
    baselines["zscore"] = {"calibration": z_calibration, "pooled_at_threshold": metrics(labels,
                                                                                       z_oof - z_calibration["threshold"])}

    start = time.perf_counter()
    nested = nested_estimate(dev, folds, space)
    timings["nested_seconds"] = round(time.perf_counter() - start, 2)
    nested_verdict = qualification_verdict(nested["pooled"])
    gate = {"robust_recall": selected["robust_recall"], "robust_recall_ok": selected["robust_recall"] >=
            QUALIFICATION["recall_min"], "nested_verdict": nested_verdict["verdict"],
            "nested_checks": nested_verdict["checks"]}
    gate["open"] = bool(gate["robust_recall_ok"] and nested_verdict["verdict"] != "NON_QUALIFIE")

    oof_best = oof_scores(dev, folds, best, DELIVERED_SEED) - threshold
    artifact = train_model(dataset, best, artifacts_dir, threshold=threshold, extra_manifest={
        "protocol_sha256": protocol_sha, "folds_sha256": folds_sha,
        "selection": {"search_budget": len(space), **_summary(selected)}})
    detector = AnomalyDetector.load(artifacts_dir)
    if isinstance(detector, str):
        raise RuntimeError(f"MODEL_NOT_LOADABLE: {detector}")
    stats = reference_stats(reference_population(rows, best["population"]))

    confirmation_rows, confirmation_scores = [], np.zeros(0)
    if not gate["open"]:
        confirmation = {"evaluations": 0, "sha256": confirmation_sha256,
                        "status": "non lue : règle d'arrêt (critère robuste ou estimation imbriquée insuffisants)"}
        verdict = {"checks": {}, "target_95_met": False, "verdict": "NON_QUALIFIE", "reason": "REGLE_D_ARRET",
                   "gate": gate}
    else:
        confirmation_rows = load_confirmation(confirmation_path, confirmation_sha256, rows)
        start = time.perf_counter()
        confirmation_scores = detector.score_vectors(feature_matrix(confirmation_rows))
        timings["confirmation_inference_seconds_per_document"] = (time.perf_counter() - start) / max(
            1, len(confirmation_rows))
        confirmation_labels = np.array([int(r["label_anomalie"]) for r in confirmation_rows])
        confirmation = {"evaluations": 1, "sha256": confirmation_sha256,
                        **_evaluate(confirmation_rows, confirmation_scores, confirmation_labels)}
        confirmation["zscore_reference"] = metrics(confirmation_labels,
                                                   zscore_scores(stats, feature_matrix(confirmation_rows))
                                                   - z_calibration["threshold"])
        verdict = {**qualification_verdict(confirmation["metrics"]), "gate": gate}

    # --- Évaluations historiques, rapportées après la décision, jamais utilisées pour décider ---------
    test_all = in_domain(split_rows(rows, "test"))
    test_rows = labelled(test_all)
    test_scores = detector.score_vectors(feature_matrix(test_rows))
    historical = {"dataset_test": {"status": "historique : consulté pour v2 et v3",
                                   "metrics": metrics(np.array([int(r["label_anomalie"]) for r in test_rows]),
                                                      test_scores)}}
    if HISTORICAL_CONFIRMATION_V1.is_file() and sha256_file(HISTORICAL_CONFIRMATION_V1) == CONFIRMATION_V1_SHA256:
        v1_rows = labelled(in_domain(load_rows(HISTORICAL_CONFIRMATION_V1)))
        historical["confirmation_v1"] = {
            "status": "historique : consultée pour v3", "metrics": metrics(
                np.array([int(r["label_anomalie"]) for r in v1_rows]),
                detector.score_vectors(feature_matrix(v1_rows)))}

    evaluation = {
        "protocol_sha256": protocol_sha, "dataset_sha256": dataset_sha, "folds_sha256": folds_sha,
        "model_sha256": artifact.model_sha256, "model_version": MODEL_VERSION, "selected_config": best,
        "threshold": {"threshold": threshold, "per_seed": [s["calibration"] for s in selected["per_seed"]]},
        "development": {"documents": len(dev), "positives": int(labels.sum()), "folds": N_FOLDS},
        "selection": {**_summary(selected), "per_seed": selected["per_seed"]},
        "selected_oof_seed_42": {**_evaluate(dev, oof_best, labels)},
        "baselines": baselines,
        "nested_estimate": {"pooled": nested["pooled"], "by_outer_fold": nested["by_outer_fold"],
                            "verdict": nested_verdict},
        "gate": gate,
        "confirmation": confirmation,
        "historical": historical,
        "out_of_domain": {"documents": len(rows) - len(in_domain(rows)),
                          "behaviour": "IA indisponible (OUT_OF_DOMAIN_CURRENCY), aucun score"},
        "reference_stats": stats,
        "qualification": {"rule": PROTOCOL["qualification_rule"], "criteria": QUALIFICATION, **verdict},
        "environment": versions(),
    }
    _atomic_write_text(evaluation_dir / "experiments.json",
                       json.dumps([{k: v for k, v in r.items()} for r in results], ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "evaluation.json", json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    _write_scores(evaluation_dir / "oof_predictions.csv", dev, oof_best, extra=folds)
    _write_scores(evaluation_dir / "nested_predictions.csv", dev, nested["scores"], extra=folds)
    _write_scores(evaluation_dir / "historical_test_predictions.csv", test_rows, test_scores)
    if confirmation_rows:
        _write_scores(evaluation_dir / "confirmation_predictions.csv", confirmation_rows, confirmation_scores)
    return evaluation


def main(argv: list[str]) -> int:
    result = run_experiment()
    print(json.dumps({"selected_config": result["selected_config"], "threshold": result["threshold"]["threshold"],
                      "selection": {k: result["selection"][k] for k in ("robust_recall", "mean_recall", "std_recall")},
                      "nested": result["nested_estimate"]["pooled"], "gate": result["gate"],
                      "confirmation": result["confirmation"].get("metrics"), "qualification": result["qualification"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
