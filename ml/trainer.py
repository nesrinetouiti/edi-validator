"""Isolation Forest : protocole figé, sélection robuste par validation croisée groupée multi-graines,
calibration du seuil, entraînement reproductible et évaluation finale sur un ensemble de
confirmation jamais consulté.

Protocole v5 (`PROTOCOL`, écrit et haché dans `ml/evaluation/v5/protocol.json` avant toute mesure) :
extension ciblée du contrat des features (schéma `edi-features-v2`, avenant LOCAL_ONLY du 21/11/2026).
Sur les mêmes plis groupés que la v4, il compare :

* l'Isolation Forest sur les **cinq features historiques** (configuration retenue en v4, référence) ;
* l'Isolation Forest sur les **sept features** du schéma v2 (recherche robuste, même grille que la v4) ;
* un **contrôle simple** « écart TVA totale / ventilations ≠ 0 » (négation de BR-CO-14), référence
  explicite, qui n'est pas un modèle ;
* à titre descriptif seulement, la combinaison Isolation Forest OU contrôle et les règles réellement
  exécutées par le moteur déterministe (jamais des entrées du modèle).

La qualification porte sur l'Isolation Forest seul. Le gain dû aux familles d'incohérence de TVA, que la
nouvelle feature décrit directement, est rapporté séparément du gain sur les anomalies statistiques ;
il n'est jamais présenté comme une découverte autonome du modèle.

Sélection, seuil, estimation imbriquée et règle d'arrêt : ceux de la v4 (développement seul, cinq plis
stratifiés groupés par famille, trois graines, critère de la plus mauvaise graine, seuil médian,
confirmation lue seulement si le critère robuste et l'estimation imbriquée satisfont les minima).
Les protocoles v1 à v4 et leurs résultats restent l'historique.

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

from ml.models import (FEATURE_NAMES, FEATURE_SCHEMA_VERSION, FEATURE_SETS, HISTORICAL_FEATURE_NAMES,
                       feature_schema_sha256, historical_feature_schema_sha256)

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "ml" / "data" / "dataset.csv"
CONFIRMATION = ROOT / "ml" / "data" / "confirmation_v2" / "confirmation.csv"
HISTORICAL_CONFIRMATION_V1 = ROOT / "ml" / "data" / "confirmation" / "confirmation.csv"
ARTIFACTS_DIR = ROOT / "ml" / "artifacts"
EVALUATION_DIR = ROOT / "ml" / "evaluation" / "v5"
HISTORICAL_PROTOCOL = ROOT / "ml" / "evaluation" / "protocol.json"            # protocole v1, conservé
HISTORICAL_PROTOCOL_V2 = ROOT / "ml" / "evaluation" / "v2" / "protocol.json"  # protocole v2, conservé
HISTORICAL_PROTOCOL_V3 = ROOT / "ml" / "evaluation" / "v3" / "protocol.json"  # protocole v3, conservé
HISTORICAL_PROTOCOL_V4 = ROOT / "ml" / "evaluation" / "v4" / "protocol.json"  # protocole v4, conservé
MODEL_FILE = "model.joblib"
MANIFEST_FILE = "model_manifest.json"
PROTOCOL_FILE = "protocol.json"
MODEL_VERSION = "edi-isolation-forest-v5"
DOMAIN_CURRENCY = "EUR"
DEVELOPMENT_SPLITS = ("train", "validation")
PREPROCESSINGS = ("raw", "signed_log", "signed_log_pca")   # tous acceptés à l'inférence
POPULATIONS = ("etiquette_0", "tout_le_train")
CONFIRMATION_SHA256 = "f24d795cecbfd580187426f3f1834ddc4642b4bbbae5da1f92d9a56c3b55a26d"
CONFIRMATION_V2_SCHEMA_V1_SHA256 = "2de96cd23445e919cb7d700efa88bd1bb1471d32d4503331be93e078ca3bcfb4"
CONFIRMATION_V1_SHA256 = "799b9b01373b372debc894c529824e632df3870dc655069a2a6fa09aa0796d23"
N_FOLDS = 5
NESTED_INNER_FOLDS = 4
FOLD_SEED = 20261124
SELECTION_SEEDS = (42, 0, 1)
DELIVERED_SEED = 42
GAP_FEATURE = "ecart_tva_ventilations_ht"
STATISTICAL_KINDS = ("MONTANTS_EXTREMES_COHERENTS", "TAUX_RARE_COHERENT", "LIGNES_TRES_NOMBREUSES")
VAT_INCONSISTENCY_KINDS = ("TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA")

BASELINE_CONFIG = {"n_estimators": 200, "contamination": "auto", "random_state": DELIVERED_SEED, "n_jobs": 1,
                   "max_samples": "auto", "max_features": 1.0, "preprocessing": "raw", "population": "etiquette_0",
                   "features": "historiques_5"}
V4_SELECTED_CONFIG = dict(BASELINE_CONFIG, population="tout_le_train", n_estimators=1000, max_samples=1024)
SEARCH_SPACE = [
    dict(BASELINE_CONFIG, features="etendues_7", population=pop, preprocessing=pre, n_estimators=n,
         max_samples=ms, max_features=mf)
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
    "version": "edi-if-protocol-v5",
    "previous_versions": {"v1": "ml/evaluation/protocol.json", "v2": "ml/evaluation/v2/protocol.json",
                          "v3": "ml/evaluation/v3/protocol.json", "v4": "ml/evaluation/v4/protocol.json",
                          "note": "résultats historiques conservés ; le test du dataset et la confirmation v1 ont été "
                                  "consultés ; la confirmation v2 n'a jamais été lue"},
    "motivation": ("v4 NON_QUALIFIE par la règle d'arrêt (rappel robuste 0,708, estimation imbriquée 0,715) ; "
                   "diagnostic : signal de cohérence présent dans les cinq features mais non exploité par "
                   "l'Isolation Forest, confusion avec les documents multi-taux normaux ; décision de la responsable : "
                   "extension ciblée du contrat des features"),
    "feature_contract": {
        "schema": "edi-features-v2", "schema_sha256": feature_schema_sha256(),
        "historical_schema": "edi-features-v1", "historical_schema_sha256": historical_feature_schema_sha256(),
        "features": list(FEATURE_NAMES), "historical_features": list(HISTORICAL_FEATURE_NAMES),
        "added": {"ecart_tva_ventilations_ht": "(BT-110 − Σ BT-117) / BT-109 ; négation de BR-CO-14 si ≠ 0 : "
                                               "reproduit une règle métier",
                  "nb_ventilations_tva": "nombre de ventilations distinctes (BT-118, BT-119)"},
        "not_inputs": "étiquettes, résultats des règles, profil, devise, origine, métadonnées de génération"},
    "arms": {
        "if_historiques_5": "Isolation Forest, cinq features, configuration retenue en v4 (référence, sans recherche)",
        "if_etendues_7": "Isolation Forest, sept features, recherche robuste sur la grille v4 (bras qualifié)",
        "controle_ecart": "écart ≠ 0 (exact, sans seuil appris) : référence explicite, reproduction de BR-CO-14",
        "descriptif": "combinaison Isolation Forest 7 OU contrôle ; règles déterministes exécutées (statut de "
                      "conformité du pipeline) ; jamais utilisés pour la sélection ni la qualification"},
    "attribution": {"statistical_kinds": list(STATISTICAL_KINDS), "vat_inconsistency_kinds": list(VAT_INCONSISTENCY_KINDS),
                    "rule": "gain du modèle rapporté par famille ; détections de l'Isolation Forest 7 non expliquées par "
                            "l'écart (écart nul) comptées à part ; recouvrement avec les règles exécutées publié"},
    "populations": {"etiquette_0": "partitions train et validation, EUR, synthétique, développement, étiquette 0",
                    "tout_le_train": "partitions train et validation, EUR, synthétique, développement, toutes "
                                     "étiquettes ignorées"},
    "labels": "étiquettes de génération inchangées, utilisées pour la sélection, la calibration et l'évaluation seulement",
    "preprocessings": {"raw": "valeurs brutes",
                       "signed_log": "sign(x)·log(1+|x|) sur total_ht et total_tva, log(1+x) sur nb_lignes ; "
                                     "autres colonnes brutes"},
    "search_space": SEARCH_SPACE,
    "reference_config": V4_SELECTED_CONFIG,
    "search_budget": {"configurations": len(SEARCH_SPACE) + 1,
                      "fits_selection": (len(SEARCH_SPACE) + 2) * N_FOLDS * len(SELECTION_SEEDS),
                      "fits_nested": N_FOLDS * len(SEARCH_SPACE) * NESTED_INNER_FOLDS,
                      "fits_template_sensitivity": N_FOLDS,
                      "resources": "un processus, n_jobs = 1, durée cible inférieure à deux heures"},
    "cross_validation": {"partitions": list(DEVELOPMENT_SPLITS), "folds": N_FOLDS, "seed": FOLD_SEED,
                         "method": "StratifiedGroupKFold (sklearn), groupes = familles, strates = étiquette ; plis "
                                   "identiques à la v4 (mêmes documents, même ordre, même graine), contrôlés",
                         "groups_check": ("composition des familles publiée (documents dérivés rattachés à leur base) ; "
                                          "sensibilité : plis groupés par gabarit pour la configuration retenue, "
                                          "rapportée, jamais utilisée pour décider"),
                         "fit_rule": "prétraitement et modèle appris sur les plis d'entraînement seulement"},
    "selection": {"seeds": list(SELECTION_SEEDS),
                  "primary": "rappel sous contraintes de la plus mauvaise graine (scores hors pli regroupés)",
                  "tie_break": "average precision moyenne des graines, puis configuration la plus simple",
                  "seeds_role": "mesure de stabilité ; le modèle livré est un seul Isolation Forest de graine 42"},
    "threshold": {"rule": "par graine : plus grand rappel sous contraintes sur les scores hors pli ; à défaut, plus "
                          "grand F1 avec faux positifs ≤ 1 % ; à défaut, plus grand F1 ; seuil livré = médiane des "
                          "trois graines", "constraints": CONSTRAINTS,
                  "implementation": "décalage de offset_ : score < 0 signalé, convention inchangée"},
    "final_model": "configuration retenue, graine 42, appris sur toute la population de développement",
    "nested_estimate": {"outer_folds": N_FOLDS, "inner_folds": NESTED_INNER_FOLDS, "inner_seed": DELIVERED_SEED},
    "stopping_rule": ("une seule passe sur le budget ; confirmation lue seulement si le critère robuste ≥ 0,80 et si "
                      "l'estimation imbriquée satisfait les quatre minima ; sinon NON_QUALIFIE, confirmation non lue "
                      "et conservée, aucune recherche supplémentaire sans décision de la responsable"),
    "comparator": "z-score : -max |z| (statistiques de la population d'entraînement, mêmes features que le bras), "
                  "seuil calibré hors pli",
    "confirmation": {"file": "ml/data/confirmation_v2/confirmation.csv", "sha256": CONFIRMATION_SHA256,
                     "schema_v1_extraction_sha256": CONFIRMATION_V2_SCHEMA_V1_SHA256,
                     "xml_listing_sha256": "31a04afd72f72534b33b1d9c007194831870e682376a6af8b99a54926189f599",
                     "reextraction": "mêmes documents (liste des XML contrôlée), schéma v2 figé avant la réextraction ; "
                                     "aucun résultat lu",
                     "rule": "lue une seule fois après figement du modèle, du prétraitement et du seuil",
                     "independence_limits": ("documents, familles et gabarits distincts du développement et lois propres "
                                             "des documents normaux ; définitions des anomalies, rendu XML, pipeline et "
                                             "qualification communs ; gabarits réservés déjà utilisés par des évaluations "
                                             "consultées ; un document par famille")},
    "historical_evaluations": {"dataset_test": "consulté pour v2 à v4", "confirmation_v1": CONFIRMATION_V1_SHA256,
                               "use": "test rapporté après la décision ; confirmation v1 non réextraite (schéma v1)"},
    "uncertainty": f"intervalles percentiles 95 % par rééchantillonnage des familles ({BOOTSTRAP_REPLICATES} tirages)",
    "qualification": QUALIFICATION,
    "qualification_rule": ("QUALIFIE si, sur la confirmation v2, l'Isolation Forest seul atteint accuracy ≥ 0,90, "
                           "précision ≥ 0,90, rappel ≥ 0,80 et faux positifs ≤ 1 % ; CIBLE_ATTEINTE si en plus "
                           "accuracy et précision ≥ 0,95 ; sinon NON_QUALIFIE (résultats livrés tels quels)"),
    "justification": {"recall_min": "au moins quatre anomalies sur cinq signalées pour que la priorisation soit utile",
                      "false_positive_rate_max": "au plus un document normal sur cent envoyé en revue manuelle"},
    "limits": ("la feature d'écart reproduit BR-CO-14 : les détections d'incohérence de TVA qu'elle permet ne sont pas "
               "une contribution autonome du modèle ; population « tout_le_train » contaminée par des anomalies du "
               "même mécanisme de génération que le développement"),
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


def feature_matrix(rows: Iterable[Mapping[str, Any]], names: tuple = FEATURE_NAMES) -> np.ndarray:
    """Features `names` (ordre contractuel d'un ensemble déclaré), float64 finis."""
    if tuple(names) not in FEATURE_SETS.values():
        raise ValueError("FEATURE_SET_UNKNOWN")
    matrix = np.array([[float(row[name]) for name in names] for row in rows], dtype=np.float64)
    if matrix.size and not np.isfinite(matrix).all():
        raise ValueError("FEATURE_NOT_FINITE")
    return matrix.reshape(-1, len(names))


def feature_names(config: Mapping[str, Any]) -> tuple:
    """Ensemble de features d'une configuration (cinq historiques par défaut, comme les protocoles v1 à v4)."""
    name = config.get("features", "historiques_5")
    if name not in FEATURE_SETS:
        raise ValueError("FEATURE_SET_UNKNOWN")
    return FEATURE_SETS[name]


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
        width = matrix.shape[1]
        if mean.shape != (width,) or components.shape != (width, width) \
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


def reference_stats(rows, names: tuple = FEATURE_NAMES) -> dict:
    """Moyennes et écarts types (population, ddof=0) de la population de référence."""
    matrix = feature_matrix(rows, names)
    return {name: {"mean": float(matrix[:, i].mean()), "std": float(matrix[:, i].std())}
            for i, name in enumerate(names)}


def zscore_scores(stats: Mapping[str, Mapping[str, float]], matrix: np.ndarray,
                  names: tuple = FEATURE_NAMES) -> np.ndarray:
    """Référence simple : -max |z| ; une feature d'écart type nul est ignorée (NON_VARIANT)."""
    columns = []
    for i, name in enumerate(names):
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
    matrix = feature_matrix(population, feature_names(config))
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


def score(model, rows, config: Mapping[str, Any], params: Optional[Mapping[str, Any]] = None) -> np.ndarray:
    if not rows:
        return np.zeros(0)
    return model.decision_function(preprocess(feature_matrix(rows, feature_names(config)), config["preprocessing"],
                                              params))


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
        out[folds == k] = score(model, held, config, params)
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
        scores[folds == k] = score(model, held, best["config"], params) - best["threshold"]
        chosen.append({"outer_fold": k, "config": best["config"], "inner_robust_recall": best["robust_recall"],
                       "threshold": best["threshold"],
                       "outer_metrics": metrics(labels[folds == k], scores[folds == k])})
    return {"pooled": metrics(labels, scores), "by_outer_fold": chosen, "scores": scores}


def zscore_oof(rows, folds, population: str, names: tuple = FEATURE_NAMES) -> np.ndarray:
    folds = np.asarray(folds)
    out = np.zeros(len(rows))
    for k in sorted(set(folds.tolist())):
        stats = reference_stats(population_rows([r for r, f in zip(rows, folds) if f != k], population), names)
        out[folds == k] = zscore_scores(stats, feature_matrix([r for r, f in zip(rows, folds) if f == k], names),
                                        names)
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
        "features": list(feature_names(config)), "feature_set": config.get("features", "historiques_5"),
        "domain": {"currency": DOMAIN_CURRENCY},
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


def gap_flags(rows) -> np.ndarray:
    """Contrôle simple de référence : écart TVA totale / ventilations exactement non nul."""
    from decimal import Decimal

    return np.array([Decimal(str(r[GAP_FEATURE])) != 0 for r in rows], dtype=bool)


def _flag_metrics(labels, flags) -> dict:
    """Métriques d'une décision binaire (signalé = True), via la convention score < 0."""
    return metrics(labels, np.where(flags, -1.0, 1.0))


def attribution(rows, flags: Mapping[str, np.ndarray]) -> dict:
    """Rappel par famille et par profil de chaque décision, et faux positifs, pour comparer ce que le modèle
    apporte en propre, ce que reproduit l'écart (BR-CO-14) et ce que voient les règles exécutées."""
    labels = np.array([int(r["label_anomalie"]) for r in rows])
    kinds = np.array([r["anomaly_kind"] or "AUCUNE" for r in rows])
    profiles = np.array([r["profile_id"] for r in rows])
    out = {"overall": {name: _flag_metrics(labels, f) for name, f in flags.items()}, "by_kind": {}, "by_profile": {}}
    for kind in sorted(set(kinds.tolist())):
        sel = kinds == kind
        out["by_kind"][kind] = {"n": int(sel.sum()), "positives": int(labels[sel].sum()),
                                **{name: int((f & sel).sum()) for name, f in flags.items()}}
    for profile in sorted(set(profiles.tolist())):
        sel = profiles == profile
        out["by_profile"][profile] = {
            "positives": int(labels[sel].sum()), "normals": int((labels[sel] == 0).sum()),
            **{name: {"tp": int((f & sel & (labels == 1)).sum()), "fp": int((f & sel & (labels == 0)).sum())}
               for name, f in flags.items()}}
    statistical = np.isin(kinds, STATISTICAL_KINDS)
    vat = np.isin(kinds, VAT_INCONSISTENCY_KINDS)
    out["statistical_kinds_recall"] = {name: float((f & statistical).sum() / max(1, statistical.sum()))
                                       for name, f in flags.items()}
    out["vat_inconsistency_kinds_recall"] = {name: float((f & vat).sum() / max(1, vat.sum())) for name, f in flags.items()}
    return out


def group_checks(rows) -> dict:
    """Composition des familles : chaque document dérivé est rattaché à la famille de sa base."""
    by_family = defaultdict(list)
    for r in rows:
        by_family[r["family_id"]].append(r)
    derived = [r for r in rows if r["generation_method"] in ("VARIANTE_PROCHE", "ANOMALIE_INJECTEE",
                                                             "VIOLATION_INJECTEE", "VARIANTE_AUTRE_PROFIL")]
    orphans = [r["doc_id"] for r in derived
               if not any(o["generation_method"] == "NORMAL" for o in by_family[r["family_id"]])]
    templates_per_family = Counter(len({r.get("template_id") for r in members}) for members in by_family.values())
    return {"families": len(by_family), "documents": len(rows),
            "families_by_size": dict(sorted(Counter(len(v) for v in by_family.values()).items())),
            "derived_documents": len(derived), "derived_without_base_in_family": len(orphans),
            "families_by_number_of_templates": dict(sorted(templates_per_family.items())),
            "templates": len({r.get("template_id") for r in rows})}


def template_sensitivity(rows, config: Mapping[str, Any]) -> dict:
    """Sensibilité : plis groupés par gabarit (au lieu des familles), graine 42 ; rapportée seulement."""
    from sklearn.model_selection import StratifiedGroupKFold

    labels = np.array([int(r["label_anomalie"]) for r in rows])
    groups = np.array([r.get("template_id") or "AUCUN" for r in rows])
    folds = np.full(len(rows), -1)
    splitter = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=FOLD_SEED)
    for k, (_train, test) in enumerate(splitter.split(np.zeros(len(rows)), labels, groups)):
        folds[test] = k
    scores = oof_scores(rows, folds.tolist(), config, DELIVERED_SEED)
    calibration = calibrate_threshold(labels, scores)
    return {"groups": "template_id", "templates": int(len(set(groups.tolist()))), "calibration": calibration,
            "pooled_at_threshold": metrics(labels, scores - calibration["threshold"])}


def run_experiment(dataset: Path = DATASET, artifacts_dir: Path = ARTIFACTS_DIR,
                   evaluation_dir: Path = EVALUATION_DIR, confirmation_path: Path = CONFIRMATION,
                   confirmation_sha256: str = CONFIRMATION_SHA256, search_space=None) -> dict:
    """Mêmes plis groupés : Isolation Forest 5 (référence), Isolation Forest 7 (recherche robuste), contrôle
    simple d'écart ; estimation imbriquée et règle d'arrêt du bras 7 ; modèle figé ; confirmation lue une fois."""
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
    reference = cv_evaluate(dev, folds, V4_SELECTED_CONFIG)
    results = [cv_evaluate(dev, folds, config) for config in space]
    timings["selection_seconds"] = round(time.perf_counter() - start, 2)
    selected = choose(results)
    best, threshold = selected["config"], selected["threshold"]
    baselines = {"isolation_forest_default_7": _summary(cv_evaluate(dev, folds, dict(BASELINE_CONFIG,
                                                                                     features="etendues_7"))),
                 "if_historiques_5_v4_config": _summary(reference)}
    for name, cfg in (("zscore_5", V4_SELECTED_CONFIG), ("zscore_7", best)):
        z_oof = zscore_oof(dev, folds, cfg["population"], feature_names(cfg))
        z_cal = calibrate_threshold(labels, z_oof)
        baselines[name] = {"calibration": z_cal, "pooled_at_threshold": metrics(labels, z_oof - z_cal["threshold"])}

    start = time.perf_counter()
    nested = nested_estimate(dev, folds, space)
    timings["nested_seconds"] = round(time.perf_counter() - start, 2)
    nested_verdict = qualification_verdict(nested["pooled"])
    gate = {"robust_recall": selected["robust_recall"], "robust_recall_ok": selected["robust_recall"] >=
            QUALIFICATION["recall_min"], "nested_verdict": nested_verdict["verdict"],
            "nested_checks": nested_verdict["checks"]}
    gate["open"] = bool(gate["robust_recall_ok"] and nested_verdict["verdict"] != "NON_QUALIFIE")

    oof_7 = oof_scores(dev, folds, best, DELIVERED_SEED) - threshold
    oof_5 = oof_scores(dev, folds, V4_SELECTED_CONFIG, DELIVERED_SEED) - reference["threshold"]
    gaps = gap_flags(dev)
    rules = np.array([r["compliance_status"] == "NON_COMPLIANT" for r in dev], dtype=bool)
    dev_attribution = attribution(dev, {
        "if_historiques_5": oof_5 < 0, "if_etendues_7": oof_7 < 0, "controle_ecart": gaps,
        "if_7_sans_ecart": (oof_7 < 0) & ~gaps, "if_7_ou_controle": (oof_7 < 0) | gaps,
        "regles_executees": rules, "if_7_ou_regles": (oof_7 < 0) | rules})
    sensitivity = template_sensitivity(dev, best)

    artifact = train_model(dataset, best, artifacts_dir, threshold=threshold, extra_manifest={
        "protocol_sha256": protocol_sha, "folds_sha256": folds_sha,
        "selection": {"search_budget": len(space), **_summary(selected)}})
    detector = AnomalyDetector.load(artifacts_dir)
    if isinstance(detector, str):
        raise RuntimeError(f"MODEL_NOT_LOADABLE: {detector}")
    names = detector.feature_names
    stats = reference_stats(reference_population(rows, best["population"]), names)
    z_threshold = baselines["zscore_7"]["calibration"]["threshold"]

    confirmation_rows, confirmation_scores = [], np.zeros(0)
    if not gate["open"]:
        confirmation = {"evaluations": 0, "sha256": confirmation_sha256,
                        "status": "non lue : règle d'arrêt (critère robuste ou estimation imbriquée insuffisants)"}
        verdict = {"checks": {}, "target_95_met": False, "verdict": "NON_QUALIFIE", "reason": "REGLE_D_ARRET",
                   "gate": gate}
    else:
        confirmation_rows = load_confirmation(confirmation_path, confirmation_sha256, rows)
        start = time.perf_counter()
        confirmation_scores = detector.score_vectors(feature_matrix(confirmation_rows, names))
        timings["confirmation_inference_seconds_per_document"] = (time.perf_counter() - start) / max(
            1, len(confirmation_rows))
        confirmation_labels = np.array([int(r["label_anomalie"]) for r in confirmation_rows])
        confirmation = {"evaluations": 1, "sha256": confirmation_sha256,
                        **_evaluate(confirmation_rows, confirmation_scores, confirmation_labels)}
        confirmation["zscore_reference"] = metrics(
            confirmation_labels, zscore_scores(stats, feature_matrix(confirmation_rows, names), names) - z_threshold)
        conf_gaps = gap_flags(confirmation_rows)
        conf_rules = np.array([r["compliance_status"] == "NON_COMPLIANT" for r in confirmation_rows], dtype=bool)
        confirmation["attribution"] = attribution(confirmation_rows, {
            "if_etendues_7": confirmation_scores < 0, "controle_ecart": conf_gaps,
            "if_7_sans_ecart": (confirmation_scores < 0) & ~conf_gaps,
            "if_7_ou_controle": (confirmation_scores < 0) | conf_gaps, "regles_executees": conf_rules,
            "if_7_ou_regles": (confirmation_scores < 0) | conf_rules})
        verdict = {**qualification_verdict(confirmation["metrics"]), "gate": gate}

    # --- Évaluation historique, rapportée après la décision, jamais utilisée pour décider ---------------
    test_rows = labelled(in_domain(split_rows(rows, "test")))
    test_scores = detector.score_vectors(feature_matrix(test_rows, names))
    historical = {"dataset_test": {"status": "historique : consulté pour v2 à v4",
                                   "metrics": metrics(np.array([int(r["label_anomalie"]) for r in test_rows]),
                                                      test_scores)},
                  "confirmation_v1": {"status": "historique, consultée pour v3, non réextraite (schéma v1)"}}

    evaluation = {
        "protocol_sha256": protocol_sha, "dataset_sha256": dataset_sha, "folds_sha256": folds_sha,
        "model_sha256": artifact.model_sha256, "model_version": MODEL_VERSION, "selected_config": best,
        "feature_names": list(names),
        "threshold": {"threshold": threshold, "per_seed": [s["calibration"] for s in selected["per_seed"]]},
        "development": {"documents": len(dev), "positives": int(labels.sum()), "folds": N_FOLDS,
                        "group_checks": group_checks(dev)},
        "reference_if_historiques_5": {**_summary(reference), "per_seed": reference["per_seed"]},
        "selection": {**_summary(selected), "per_seed": selected["per_seed"]},
        "selected_oof_seed_42": _evaluate(dev, oof_7, labels),
        "reference_oof_seed_42": _evaluate(dev, oof_5, labels),
        "controle_ecart": _flag_metrics(labels, gaps),
        "attribution_development": dev_attribution,
        "template_sensitivity": sensitivity,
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
                       json.dumps([reference] + results, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "evaluation.json", json.dumps(evaluation, ensure_ascii=False, indent=2) + "\n")
    _atomic_write_text(evaluation_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    _write_scores(evaluation_dir / "oof_predictions.csv", dev, oof_7, extra=folds)
    _write_scores(evaluation_dir / "oof_predictions_reference_5.csv", dev, oof_5, extra=folds)
    _write_scores(evaluation_dir / "nested_predictions.csv", dev, nested["scores"], extra=folds)
    _write_scores(evaluation_dir / "historical_test_predictions.csv", test_rows, test_scores)
    if confirmation_rows:
        _write_scores(evaluation_dir / "confirmation_predictions.csv", confirmation_rows, confirmation_scores)
    return evaluation


def main(argv: list[str]) -> int:
    # Campagne v5 close (NON_QUALIFIE) et modèle livré remplacé par le Random Forest v6 (22/11/2026) : aucune
    # relance par défaut vers `ml/artifacts/` ou `ml/evaluation/v5/`. Reproduction seulement vers deux dossiers
    # explicites, sans lecture de la confirmation (consommée).
    if len(argv) != 3 or argv[0] != "reproduce":
        print("usage : python -m ml.trainer reproduce <dossier_artefacts> <dossier_evaluation> (campagne v5 close)")
        return 2
    targets = [Path(a).resolve() for a in argv[1:]]
    if any(t in (ARTIFACTS_DIR.resolve(), EVALUATION_DIR.resolve()) for t in targets):
        print("refus : dossiers livrés ou historiques")
        return 2
    result = run_experiment(artifacts_dir=targets[0], evaluation_dir=targets[1],
                            confirmation_path=targets[1] / "confirmation_non_lue.csv")
    print(json.dumps({"selected_config": result["selected_config"], "threshold": result["threshold"]["threshold"],
                      "reference_5": {k: result["reference_if_historiques_5"][k] for k in ("robust_recall", "mean_recall")},
                      "selection_7": {k: result["selection"][k] for k in ("robust_recall", "mean_recall", "std_recall")},
                      "controle_ecart": result["controle_ecart"], "nested": result["nested_estimate"]["pooled"],
                      "gate": result["gate"], "confirmation": result["confirmation"].get("metrics"),
                      "qualification": result["qualification"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
