"""Diagnostic de surapprentissage et de fuite du candidat Random Forest à sept features (annexe expérimentale v6).

Module isolé : il réutilise `ml/trainer.py` et `ml/method_comparison.py` sans les modifier et n'écrit que sous
`ml/evaluation/v6_diagnostic/`. Il ne lit **jamais** les prédictions de la confirmation v2 pour choisir, calibrer
ou comparer quoi que ce soit : seules ses métadonnées (gabarits, familles) servent à documenter ses liens avec
l'historique, et ses prédictions sauvegardées ne sont relues que pour recalculer les métriques déjà publiées.

Toutes les mesures portent sur le développement étiqueté (partitions train + validation, EUR, synthétique). Chaque
seuil utilisé pour une mesure tenue à l'écart est calibré sur les seules données d'entraînement de ce pli (scores
hors pli internes), jamais sur les étiquettes des observations évaluées. Toute statistique (z-score, plages) est
apprise sur les plis d'entraînement.

Commande : `python -m ml.diagnostics run` (protocole figé : refus s'il a changé).
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Optional

import numpy as np

from ml import method_comparison as MC
from ml import trainer as T
from ml.models import FEATURE_NAMES, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "ml" / "evaluation" / "v6_diagnostic"
V6_DIR = ROOT / "ml" / "evaluation" / "v6"
PROTOCOL_FILE = "protocol.json"
CONFIRMATION_V1 = ROOT / "ml" / "data" / "confirmation" / "confirmation.csv"
SEED = T.DELIVERED_SEED
INNER_SEED_OFFSET = 101
LEARNING_FRACTIONS = (0.1, 0.25, 0.5, 0.75, 1.0)
STABILITY_SEEDS = tuple(range(10))
ZSCORE_REFERENCES = ("etiquette_0", "tout_le_train")


def candidate_config() -> dict:
    manifest = json.loads((V6_DIR / "candidate" / "candidate_manifest.json").read_text(encoding="utf-8"))
    return dict(manifest["config"])


PROTOCOL = {
    "version": "edi-rf7-diagnostic-protocol-v6a",
    "decision": "adoption contrôlée du Random Forest à sept features, diagnostic de surapprentissage et de fuite "
                "autorisé le 22/11/2026, développement seul",
    "candidate": {"manifest": "ml/evaluation/v6/candidate/candidate_manifest.json",
                  "model_sha256": "6ea45be4577672be4d1f236e5869c235b027f842a6b04f4225102189f6ed6e93",
                  "rule": "configuration, sept features et seuil conservés ; le diagnostic ne sélectionne rien"},
    "population": "développement étiqueté (train + validation, EUR, synthétique, hors sous-ensembles réservés), "
                  "6 600 documents ; confirmation v2 consommée : aucune prédiction ni étiquette utilisée",
    "threshold_rule": "dans chaque pli, seuil calibré par la règle v6 (rappel sous contraintes) sur les scores hors "
                      "pli internes (4 plis groupés par famille) de la seule partie d'entraînement ; jamais sur les "
                      "étiquettes évaluées",
    "measures": {
        "D1_train_vs_heldout": "5 plis externes v6 : métriques de resubstitution et tenues à l'écart, AP et ROC-AUC "
                               "sur scores continus, rappel/précision/faux positifs au seuil calibré en interne",
        "D2_learning_curve": "fractions de familles d'entraînement " + str(list(LEARNING_FRACTIONS)) +
                             ", tirage par famille (graine 42), stratifié sur la présence d'une anomalie",
        "D3_seed_stability": "graines " + str(list(STABILITY_SEEDS)) + " du Random Forest, plis v6, seuil "
                             "par pli calibré sur les scores hors pli des autres plis",
        "D4_profiles_errors": "prédictions de l'estimation imbriquée v6 (externes, déjà sauvegardées) : profils, "
                              "familles, faux positifs et faux négatifs",
        "D5_generator_signatures": "plages des normaux apprises sur les plis d'entraînement : part des anomalies hors "
                                   "plage par famille ; séparabilité univariée ; corrélations de Spearman",
        "D6_unseen_templates": "gabarits tenus à l'écart (5 plis de gabarits) avec purge de toute famille présente "
                               "dans un gabarit tenu à l'écart ; et plis groupés par composantes connexes famille-"
                               "gabarit-source-vecteur",
        "D7_zscore_references": "références z-score étiquette 0 et tout le train apprises sur les plis "
                                "d'entraînement, mesurées sur le pli tenu à l'écart (descriptif)",
        "D8_metric_recomputation": "AP, PR-AUC trapézoïdale et ROC-AUC recalculées depuis les scores continus "
                                   "sauvegardés ; décisions binaires déclarées sans métrique de classement",
        "D9_confirmation_links": "métadonnées de la confirmation v2 (gabarits, familles, sources) comparées aux "
                                 "évaluations consultées antérieurement",
    },
    "budget": {"fits": "D1 25 ; D2 125 ; D3 50 ; D6 50 ; total 250 ajustements du Random Forest (300 arbres)",
               "resources": "un processus, n_jobs = 1"},
    "decision_rules": {
        "overfitting_defect": "défaut si, en moyenne sur les plis externes, AP tenue à l'écart < AP d'entraînement − "
                              "0,05 ET (rappel < 0,80 OU précision < 0,90 OU faux positifs > 1 %) au seuil interne",
        "learning_curve": "défaut si l'AP tenue à l'écart à 100 % est inférieure de plus de 0,02 à celle d'une "
                          "fraction plus petite (dégradation avec plus de données)",
        "seed_instability": "défaut si l'écart entre graines du rappel ou de la précision au seuil interne dépasse 0,05",
        "template_leakage": "défaut si, gabarits tenus à l'écart et purgés, rappel < 0,80 OU précision < 0,90 OU faux "
                            "positifs > 1 % ; sinon conclusion limitée à ces 30 gabarits synthétiques",
        "consequence": "aucun défaut : candidat conservé sans modification ; défaut : nouvelle hypothèse versionnée "
                       "avec protocole, budget et critères d'arrêt avant toute modification"},
    "stopping_rule": "une seule passe ; aucune recherche d'hyperparamètres dans cette annexe",
    "feature_schema_sha256": feature_schema_sha256(),
}


# ---------------------------------------------------------------------------
# Métriques (valeurs non définies déclarées, jamais inventées)
# ---------------------------------------------------------------------------

def defined_metrics(labels, flags, scores: Optional[np.ndarray] = None) -> dict:
    """Matrice de confusion et métriques ; `scores` continus (plus haut = plus anormal) pour AP/ROC-AUC."""
    from sklearn.metrics import auc, average_precision_score, precision_recall_curve, roc_auc_score

    y = np.asarray(labels).astype(int)
    f = np.asarray(flags).astype(bool)
    tp, fp = int((f & (y == 1)).sum()), int((f & (y == 0)).sum())
    fn, tn = int((~f & (y == 1)).sum()), int((~f & (y == 0)).sum())
    n = len(y)
    out = {"n": n, "positives": int(y.sum()), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
           "accuracy": (tp + tn) / n if n else None,
           "precision": tp / (tp + fp) if tp + fp else None,
           "recall": tp / (tp + fn) if tp + fn else None,
           "false_positive_rate": fp / (fp + tn) if fp + tn else None,
           "specificity": tn / (tn + fp) if tn + fp else None}
    out["f1"] = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    out["balanced_accuracy"] = ((out["recall"] + out["specificity"]) / 2
                                if out["recall"] is not None and out["specificity"] is not None else None)
    both = 0 < y.sum() < n
    if scores is not None and both:
        s = np.asarray(scores, dtype=np.float64)
        prec, rec, _ = precision_recall_curve(y, s)
        out["average_precision"] = float(average_precision_score(y, s))
        out["pr_auc_trapezoidal"] = float(auc(rec, prec))
        out["roc_auc"] = float(roc_auc_score(y, s))
    else:
        out["average_precision"] = out["pr_auc_trapezoidal"] = out["roc_auc"] = None
        out["ranking_metrics_note"] = ("non définies : décision binaire sans score continu" if scores is None
                                       else "non définies : une seule classe présente")
    return {k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in out.items()}


# ---------------------------------------------------------------------------
# Outils de plis et de seuils sans fuite
# ---------------------------------------------------------------------------

def labels_of(rows) -> np.ndarray:
    return np.array([int(r["label_anomalie"]) for r in rows])


def internal_threshold(train_rows, config, seed, inner_seed: int) -> dict:
    """Seuil calibré sur les scores hors pli internes de la seule partie d'entraînement."""
    inner_folds = T.assign_folds(train_rows, T.NESTED_INNER_FOLDS, inner_seed)
    scores = MC.oof_scores(train_rows, inner_folds, config, seed)
    return T.calibrate_threshold(labels_of(train_rows), scores)


def evaluate_split(train_rows, test_rows, config, seed, inner_seed) -> dict:
    """Ajuste sur `train_rows`, seuil interne, mesures d'entraînement (resubstitution) et tenues à l'écart."""
    calibration = internal_threshold(train_rows, config, seed, inner_seed)
    fitted = MC.fit(config, train_rows, seed)
    t = calibration["threshold"]
    s_train, s_test = MC.score(fitted, train_rows), MC.score(fitted, test_rows)
    return {"threshold": t, "calibration": calibration,
            "train": defined_metrics(labels_of(train_rows), s_train < t, -s_train),
            "heldout": defined_metrics(labels_of(test_rows), s_test < t, -s_test),
            "_test_scores": s_test - t}


def _mean(values) -> Optional[float]:
    values = [v for v in values if v is not None]
    return float(np.mean(values)) if values else None


def _range(values) -> Optional[list]:
    values = [v for v in values if v is not None]
    return [float(min(values)), float(max(values))] if values else None


# ---------------------------------------------------------------------------
# D1 — entraînement contre tenu à l'écart
# ---------------------------------------------------------------------------

def d1_train_vs_heldout(dev, folds, config) -> dict:
    folds = np.asarray(folds)
    per_fold, pooled = [], np.zeros(len(dev))
    for k in range(T.N_FOLDS):
        train = [r for r, f in zip(dev, folds) if f != k]
        test = [r for r, f in zip(dev, folds) if f == k]
        res = evaluate_split(train, test, config, SEED, T.FOLD_SEED + INNER_SEED_OFFSET + k)
        pooled[folds == k] = res.pop("_test_scores")
        per_fold.append({"fold": k, **res})
    y = labels_of(dev)
    summary = {m: {"train_mean": _mean([p["train"][m] for p in per_fold]),
                   "heldout_mean": _mean([p["heldout"][m] for p in per_fold]),
                   "heldout_range": _range([p["heldout"][m] for p in per_fold])}
               for m in ("average_precision", "roc_auc", "recall", "precision", "false_positive_rate", "accuracy", "f1")}
    return {"per_fold": per_fold, "summary": summary,
            "pooled_heldout_at_internal_thresholds": defined_metrics(y, pooled < 0, -pooled),
            "_pooled": pooled}


# ---------------------------------------------------------------------------
# D2 — courbe d'apprentissage (sous-échantillonnage par familles)
# ---------------------------------------------------------------------------

def subsample_families(rows, fraction: float, seed: int) -> list:
    if fraction >= 1.0:
        return list(rows)
    families = defaultdict(list)
    for r in rows:
        families[r["family_id"]].append(r)
    with_anomaly = sorted(f for f, m in families.items() if any(int(r["label_anomalie"]) for r in m))
    without = sorted(f for f in families if f not in set(with_anomaly))
    rng = np.random.default_rng(seed)
    keep = set()
    for group in (with_anomaly, without):
        n = max(1, int(round(fraction * len(group))))
        keep.update(rng.choice(group, size=n, replace=False).tolist())
    return [r for r in rows if r["family_id"] in keep]


def d2_learning_curve(dev, folds, config) -> dict:
    folds = np.asarray(folds)
    out = []
    for fraction in LEARNING_FRACTIONS:
        per_fold = []
        for k in range(T.N_FOLDS):
            train = subsample_families([r for r, f in zip(dev, folds) if f != k], fraction, SEED + k)
            test = [r for r, f in zip(dev, folds) if f == k]
            res = evaluate_split(train, test, config, SEED, T.FOLD_SEED + INNER_SEED_OFFSET + k)
            res.pop("_test_scores")
            per_fold.append({"fold": k, "train_documents": len(train), "train_positives": int(labels_of(train).sum()),
                             "train": res["train"], "heldout": res["heldout"]})
        out.append({"fraction": fraction, "train_documents_mean": float(np.mean([p["train_documents"] for p in per_fold])),
                    **{f"{side}_{m}": _mean([p[side][m] for p in per_fold])
                       for side in ("train", "heldout") for m in ("average_precision", "roc_auc", "recall", "precision",
                                                                  "false_positive_rate")},
                    "heldout_recall_range": _range([p["heldout"]["recall"] for p in per_fold]),
                    "per_fold": per_fold})
    return {"fractions": out}


# ---------------------------------------------------------------------------
# D3 — stabilité entre graines
# ---------------------------------------------------------------------------

def d3_seed_stability(dev, folds, config) -> dict:
    y = labels_of(dev)
    folds = np.asarray(folds)
    out = []
    for seed in STABILITY_SEEDS:
        scores = MC.oof_scores(dev, folds.tolist(), config, seed)
        shifted = np.zeros(len(dev))
        for k in range(T.N_FOLDS):
            other = folds != k  # seuil du pli k calibré sur les scores hors pli des autres plis seulement
            t = T.calibrate_threshold(y[other], scores[other])["threshold"]
            shifted[folds == k] = scores[folds == k] - t
        out.append({"seed": seed, **defined_metrics(y, shifted < 0, -scores)})
    keys = ("recall", "precision", "false_positive_rate", "accuracy", "average_precision", "roc_auc")
    return {"per_seed": out, "range": {k: _range([o[k] for o in out]) for k in keys},
            "note": "seuil du pli calibré sur les autres plis : les modèles de ces plis ont vu le pli évalué à "
                    "l'entraînement ; approximation, l'estimation imbriquée reste la référence externe"}


# ---------------------------------------------------------------------------
# D4 — profils et erreurs (prédictions externes de l'estimation imbriquée v6)
# ---------------------------------------------------------------------------

def _read_scores(path: Path) -> dict:
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return {r["doc_id"]: r for r in csv.DictReader(handle)}


def d4_profiles_errors(dev) -> dict:
    nested = _read_scores(V6_DIR / "nested_predictions.csv")
    if set(nested) != {r["doc_id"] for r in dev}:
        raise ValueError("NESTED_PREDICTIONS_MISMATCH")
    s = np.array([float(nested[r["doc_id"]]["score"]) for r in dev])
    y = labels_of(dev)
    flags = s < 0
    out = {"pooled": defined_metrics(y, flags, -s), "by_profile": {}, "by_anomaly_kind": {}, "errors": []}
    for key, target in (("profile_id", "by_profile"), ("anomaly_kind", "by_anomaly_kind")):
        groups = defaultdict(list)
        for i, r in enumerate(dev):
            groups[r[key] or "AUCUNE"].append(i)
        for name, idx in sorted(groups.items()):
            idx = np.array(idx)
            out[target][name] = defined_metrics(y[idx], flags[idx], -s[idx])
    for i, r in enumerate(dev):
        if flags[i] != bool(y[i]):
            out["errors"].append({"doc_id": r["doc_id"], "type": "FAUX_POSITIF" if flags[i] else "FAUX_NEGATIF",
                                  "profile_id": r["profile_id"], "anomaly_kind": r["anomaly_kind"] or None,
                                  "generation_method": r["generation_method"], "template_id": r["template_id"],
                                  "score": float(s[i]), **{n: r[n] for n in FEATURE_NAMES}})
    out["note"] = ("seuils et configurations choisis dans les plis internes de chaque pli externe (estimation imbriquée "
                   "v6, graine 42) : mesure externe de la procédure, pas du modèle final")
    return out


# ---------------------------------------------------------------------------
# D5 — signatures du générateur et redondances
# ---------------------------------------------------------------------------

def d5_generator_signatures(dev, folds) -> dict:
    from scipy.stats import spearmanr
    from sklearn.metrics import roc_auc_score

    folds = np.asarray(folds)
    X = T.feature_matrix(dev, FEATURE_NAMES)
    y = labels_of(dev)
    kinds = np.array([r["anomaly_kind"] or "AUCUNE" for r in dev])
    outside = np.zeros_like(X, dtype=bool)
    for k in range(T.N_FOLDS):
        normals = X[(folds != k) & (y == 0)]
        lo, hi = normals.min(axis=0), normals.max(axis=0)
        held = folds == k
        outside[held] = (X[held] < lo) | (X[held] > hi)
    any_out = outside.any(axis=1)
    by_kind = {}
    for kind in sorted(set(kinds.tolist())):
        m = kinds == kind
        by_kind[kind] = {"n": int(m.sum()), "hors_plage_au_moins_une_feature": int(any_out[m].sum()),
                         "par_feature": {n: int(outside[m, j].sum()) for j, n in enumerate(FEATURE_NAMES)}}
    univariate = {}
    for j, n in enumerate(FEATURE_NAMES):
        auc = roc_auc_score(y, X[:, j])
        univariate[n] = {"roc_auc_brut": float(auc), "roc_auc_symetrique": float(max(auc, 1 - auc))}
    rho = spearmanr(X).statistic
    return {"outside_training_normal_range": by_kind,
            "normals_outside_range": int(any_out[y == 0].sum()), "normals": int((y == 0).sum()),
            "univariate_separability": univariate,
            "spearman": {"features": list(FEATURE_NAMES), "matrix": np.round(rho, 6).tolist()},
            "note": "plages des normaux apprises sur les plis d'entraînement et appliquées au pli tenu à l'écart ; "
                    "séparabilité univariée et corrélations descriptives sur tout le développement"}


# ---------------------------------------------------------------------------
# D6 — gabarits inconnus (purge) et composantes connexes
# ---------------------------------------------------------------------------

def connected_components(rows) -> list:
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    for r in rows:
        f = "F:" + r["family_id"]
        union(f, "T:" + (r["template_id"] or "AUCUN"))
        union(f, "S:" + r["source_document_sha256"])
        union(f, "V:" + "|".join(r[n] for n in FEATURE_NAMES))
    return [find("F:" + r["family_id"]) for r in rows]


def _group_folds(rows, groups, seed=T.FOLD_SEED) -> np.ndarray:
    from sklearn.model_selection import StratifiedGroupKFold

    folds = np.full(len(rows), -1)
    splitter = StratifiedGroupKFold(n_splits=T.N_FOLDS, shuffle=True, random_state=seed)
    for k, (_tr, te) in enumerate(splitter.split(np.zeros(len(rows)), labels_of(rows), np.asarray(groups))):
        folds[te] = k
    return folds


def d6_unseen_templates(dev, config) -> dict:
    y = labels_of(dev)
    templates = np.array([r["template_id"] or "AUCUN" for r in dev])
    t_folds = _group_folds(dev, templates)
    pooled, per_fold = np.zeros(len(dev)), []
    for k in range(T.N_FOLDS):
        held_templates = set(templates[t_folds == k].tolist())
        held_families = {r["family_id"] for r, f in zip(dev, t_folds) if f == k}
        test = [r for r, f in zip(dev, t_folds) if f == k]
        train = [r for r, f in zip(dev, t_folds) if f != k and r["family_id"] not in held_families]
        purged = sum(1 for r, f in zip(dev, t_folds) if f != k and r["family_id"] in held_families)
        res = evaluate_split(train, test, config, SEED, T.FOLD_SEED + INNER_SEED_OFFSET + 10 + k)
        pooled[t_folds == k] = res.pop("_test_scores")
        per_fold.append({"fold": k, "templates_heldout": sorted(held_templates), "train_documents": len(train),
                         "purged_documents": purged, "test_documents": len(test), **res})
    comps = connected_components(dev)
    sizes = Counter(comps)
    c_folds = _group_folds(dev, comps)
    pooled_c, per_fold_c = np.zeros(len(dev)), []
    for k in range(T.N_FOLDS):
        train = [r for r, f in zip(dev, c_folds) if f != k]
        test = [r for r, f in zip(dev, c_folds) if f == k]
        res = evaluate_split(train, test, config, SEED, T.FOLD_SEED + INNER_SEED_OFFSET + 20 + k)
        pooled_c[c_folds == k] = res.pop("_test_scores")
        per_fold_c.append({"fold": k, "test_documents": len(test), "test_positives": int(labels_of(test).sum()), **res})
    return {"purged_template_folds": {"per_fold": per_fold, "pooled": defined_metrics(y, pooled < 0, -pooled)},
            "component_folds": {"components": len(sizes), "largest_component_documents": max(sizes.values()),
                                "largest_component_share": max(sizes.values()) / len(dev),
                                "templates": len(set(templates.tolist())),
                                "per_fold": per_fold_c, "pooled": defined_metrics(y, pooled_c < 0, -pooled_c)},
            "multi_template_families": _multi_template(dev)}


def _multi_template(rows) -> dict:
    fam = defaultdict(set)
    docs = Counter()
    for r in rows:
        fam[r["family_id"]].add(r["template_id"])
        docs[r["family_id"]] += 1
    multi = [f for f, t in fam.items() if len(t) > 1]
    return {"families": len(multi), "documents": int(sum(docs[f] for f in multi))}


# ---------------------------------------------------------------------------
# D7 — références z-score (descriptif, sans fuite)
# ---------------------------------------------------------------------------

def d7_zscore_references(dev, folds) -> dict:
    folds = np.asarray(folds)
    X = T.feature_matrix(dev, FEATURE_NAMES)
    y = labels_of(dev)
    out = {}
    for ref in ZSCORE_REFERENCES:
        z = np.full_like(X, np.nan)
        constant = np.zeros(len(FEATURE_NAMES), dtype=int)
        for k in range(T.N_FOLDS):
            base = X[(folds != k) & ((y == 0) if ref == "etiquette_0" else np.ones(len(y), dtype=bool))]
            mean, std = base.mean(axis=0), base.std(axis=0)
            held = folds == k
            for j in range(X.shape[1]):
                if std[j] == 0:
                    constant[j] += 1
                else:
                    z[held, j] = (X[held, j] - mean[j]) / std[j]
        per_feature = {}
        for j, n in enumerate(FEATURE_NAMES):
            col = z[:, j]
            defined = ~np.isnan(col)
            per_feature[n] = {"folds_with_zero_std": int(constant[j]),
                              "normals_abs_z_gt_2": float((np.abs(col[(y == 0) & defined]) > 2).mean()) if ((y == 0) & defined).any() else None,
                              "anomalies_abs_z_gt_2": float((np.abs(col[(y == 1) & defined]) > 2).mean()) if ((y == 1) & defined).any() else None}
        maxz = np.nanmax(np.abs(np.nan_to_num(z, nan=0.0)), axis=1)
        out[ref] = {"per_feature": per_feature,
                    "max_abs_z_gt_2": defined_metrics(y, maxz > 2, maxz),
                    "max_abs_z_gt_3": defined_metrics(y, maxz > 3, maxz)}
    out["note"] = ("statistiques apprises sur les plis d'entraînement, mesurées sur le pli tenu à l'écart ; z-score non "
                   "défini (σ = 0) exclu du maximum ; descriptif, ne sélectionne pas le modèle")
    return out


# ---------------------------------------------------------------------------
# D8 — recalcul des métriques de classement publiées
# ---------------------------------------------------------------------------

def d8_metric_recomputation() -> dict:
    evaluation = json.loads((V6_DIR / "evaluation.json").read_text(encoding="utf-8"))
    out = {"continuous_scores": {}, "binary_decisions": {}}
    for name in ("oof_best_isolation_forest", "oof_best_lof_novelty", "oof_best_random_forest", "nested_predictions",
                 "confirmation_predictions"):
        rows = list(_read_scores(V6_DIR / f"{name}.csv").values())
        y = np.array([int(r["label_anomalie"]) for r in rows])
        s = np.array([float(r["score"]) for r in rows])
        out["continuous_scores"][name] = defined_metrics(y, s < 0, -s)
    stored = {}
    for method, sets in evaluation["per_method_feature_sets"].items():
        for fs, block in sets.items():
            stored[f"{method}/{fs}"] = {"stored_average_precision_from_binary": block["pooled_at_selected_threshold"]["average_precision"],
                                        "stored_roc_auc_from_binary": block["pooled_at_selected_threshold"]["roc_auc"]}
    out["binary_decisions"] = {
        "per_method_feature_sets.pooled_at_selected_threshold": stored,
        "controle_ecart": {"stored_average_precision": evaluation["controle_ecart"]["average_precision"]},
        "hybrid_reference": {"stored_average_precision": (evaluation.get("hybrid_reference") or {}).get("metrics", {}).get("average_precision")},
        "correction": "ces valeurs ont été calculées depuis des décisions binaires (±1) et ne sont pas des métriques de "
                      "classement : à lire comme non définies ; les valeurs continues correctes sont dans "
                      "`continuous_scores` (scores hors pli sauvegardés, graine 42 ou déterministe)"}
    out["note"] = ("le score des fichiers est décalé (score − seuil) ; −score est orienté « plus haut = plus anormal ». "
                   "Pour l'estimation imbriquée, les scores proviennent de cinq modèles et seuils différents : AP et "
                   "ROC-AUC regroupées sont indicatives")
    return out


# ---------------------------------------------------------------------------
# D9 — liens de la confirmation v2 avec l'historique (métadonnées seulement)
# ---------------------------------------------------------------------------

def d9_confirmation_links(rows) -> dict:
    conf2 = T.load_rows(T.CONFIRMATION)
    conf1 = T.load_rows(CONFIRMATION_V1) if CONFIRMATION_V1.exists() else []
    dev = T.development_rows(rows)
    t_conf2 = {r["template_id"] for r in conf2}
    consulted = {"test_partition_R25_R26": {r["template_id"] for r in rows if r["split"] == "test"},
                 "confirmation_v1_v3": {r["template_id"] for r in conf1},
                 "development": {r["template_id"] for r in dev}}
    union_consulted = consulted["test_partition_R25_R26"] | consulted["confirmation_v1_v3"]
    return {"confirmation_v2_documents": len(conf2), "confirmation_v2_templates": len(t_conf2),
            "shared_with": {k: len(t_conf2 & v) for k, v in consulted.items()},
            "shared_with_consulted_evaluations": len(t_conf2 & union_consulted),
            "shared_template_ids_with_consulted": sorted(t_conf2 & union_consulted),
            "shared_families_with_development": len({r["family_id"] for r in conf2} & {r["family_id"] for r in dev}),
            "shared_sources_with_development": len({r["source_document_sha256"] for r in conf2}
                                                   & {r["source_document_sha256"] for r in dev}),
            "note": "métadonnées seulement ; aucune prédiction ni étiquette de la confirmation n'est utilisée ici"}


# ---------------------------------------------------------------------------
# Exécution
# ---------------------------------------------------------------------------

def protocol_text() -> str:
    return json.dumps(PROTOCOL, ensure_ascii=False, indent=2) + "\n"


def freeze_protocol(out_dir: Path = OUT_DIR) -> str:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path, text = out_dir / PROTOCOL_FILE, protocol_text()
    if path.exists() and path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
        raise ValueError("PROTOCOL_CHANGED")
    if not path.exists():
        T._atomic_write_text(path, text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def decisions(result: Mapping[str, Any]) -> dict:
    d1 = result["D1_train_vs_heldout"]["summary"]
    pooled = result["D1_train_vs_heldout"]["pooled_heldout_at_internal_thresholds"]
    gap = (d1["average_precision"]["train_mean"] or 0) - (d1["average_precision"]["heldout_mean"] or 0)
    minima_ok = lambda m: (m["recall"] or 0) >= 0.80 and (m["precision"] or 0) >= 0.90 and \
        (m["false_positive_rate"] if m["false_positive_rate"] is not None else 1) <= 0.01
    lc = result["D2_learning_curve"]["fractions"]
    full = lc[-1]["heldout_average_precision"] or 0
    lc_defect = any((f["heldout_average_precision"] or 0) > full + 0.02 for f in lc[:-1])
    rng = result["D3_seed_stability"]["range"]
    seed_defect = any(rng[k] is not None and rng[k][1] - rng[k][0] > 0.05 for k in ("recall", "precision"))
    tmpl = result["D6_unseen_templates"]["purged_template_folds"]["pooled"]
    out = {"overfitting_defect": bool(gap > 0.05 and not minima_ok(pooled)), "ap_gap_train_minus_heldout": gap,
           "learning_curve_defect": bool(lc_defect), "seed_instability_defect": bool(seed_defect),
           "template_leakage_defect": bool(not minima_ok(tmpl))}
    out["any_defect"] = any(v for k, v in out.items() if k.endswith("_defect"))
    out["consequence"] = ("défaut détecté : nouvelle hypothèse versionnée requise avant toute modification"
                          if out["any_defect"] else "aucun défaut au sens du protocole : candidat conservé sans modification")
    return out


def run(dataset: Path = T.DATASET, out_dir: Path = OUT_DIR) -> dict:
    out_dir = Path(out_dir)
    protocol_sha = freeze_protocol(out_dir)
    rows = T.load_rows(dataset)
    dev = T.development_rows(rows)
    folds = T.assign_folds(dev)
    if T.sha256_file(V6_DIR / "folds.csv") != json.loads((V6_DIR / "evaluation.json").read_text(encoding="utf-8"))["folds_sha256"]:
        raise ValueError("V6_FOLDS_CHANGED")
    config = candidate_config()
    timings, result = {}, {"protocol_sha256": protocol_sha, "dataset_sha256": T.sha256_file(dataset),
                           "config": config, "development": {"documents": len(dev), "positives": int(labels_of(dev).sum())}}
    steps = (("D1_train_vs_heldout", lambda: d1_train_vs_heldout(dev, folds, config)),
             ("D2_learning_curve", lambda: d2_learning_curve(dev, folds, config)),
             ("D3_seed_stability", lambda: d3_seed_stability(dev, folds, config)),
             ("D4_profiles_errors", lambda: d4_profiles_errors(dev)),
             ("D5_generator_signatures", lambda: d5_generator_signatures(dev, folds)),
             ("D6_unseen_templates", lambda: d6_unseen_templates(dev, config)),
             ("D7_zscore_references", lambda: d7_zscore_references(dev, folds)),
             ("D8_metric_recomputation", d8_metric_recomputation),
             ("D9_confirmation_links", lambda: d9_confirmation_links(rows)))
    for name, step in steps:
        start = time.perf_counter()
        result[name] = step()
        timings[name] = round(time.perf_counter() - start, 2)
        print(name, timings[name], "s", flush=True)
    pooled = result["D1_train_vs_heldout"].pop("_pooled")
    result["decisions"] = decisions(result)
    result["environment"] = T.versions()
    T._atomic_write_text(out_dir / "diagnostic.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    T._atomic_write_text(out_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    MC._write_scores(out_dir / "heldout_internal_threshold_predictions.csv", dev, pooled, folds)
    return result


# ---------------------------------------------------------------------------
# Annexe bornée v6b : séparabilité par construction, taille du fond SHAP sur le développement, référence z-score
# ---------------------------------------------------------------------------

BOUNDS_DIR = OUT_DIR / "bornes"
BOUNDS_PROTOCOL_FILE = "protocol_bornes.json"
PERCENTILE_BOUNDS = (0.5, 99.5)
BACKGROUND_SIZES = (100, 200, 300)
BACKGROUND_SEEDS = (42, 43, 44)
EXPLAINED_DOCUMENTS = 120

BOUNDS_PROTOCOL = {
    "version": "edi-rf7-bounds-protocol-v6b",
    "decision": "précision de la responsable du 22/11/2026 : documenter la séparabilité par construction et la comparer "
                "à une baseline de bornes apprises sur les normaux d'entraînement ; justifier la taille du fond SHAP sur "
                "le développement seul ; vérifier la référence z-score livrée",
    "population": "développement étiqueté (6 600 documents) ; confirmation : ni étiquette ni prédiction ; partition test "
                  "historique : non utilisée",
    "baselines": {
        "B1_bornes_min_max": "signalé si au moins une caractéristique sort de [min, max] des documents normaux des plis "
                             "d'entraînement (sept caractéristiques), aucun seuil calibré",
        "B2_bornes_percentiles": "même règle avec les percentiles " + str(list(PERCENTILE_BOUNDS)) + " des normaux des plis "
                                 "d'entraînement",
        "plis": "plis v6 groupés par famille ; puis plis de gabarits avec purge des familles liées (comme D6)",
        "comparaison": "Random Forest retenu aux seuils internes : valeurs D1 et D6 déjà mesurées, non recalculées"},
    "background_size": {
        "documents_expliques": f"{EXPLAINED_DOCUMENTS} documents du développement tirés (graine 7) hors de tous les fonds "
                               "comparés",
        "fonds": f"tailles {list(BACKGROUND_SIZES)}, graines {list(BACKGROUND_SEEDS)}, tirage stratifié profil × étiquette "
                 "du développement",
        "regle": "plus petite taille dont l'écart maximal des moyennes |φ| entre paires de graines est ≤ 0,005 et le coût "
                 "≤ 0,5 s par document ; à défaut, 300",
        "consultation_anterieure": "une première mesure, faite sur 120 documents de la partition test historique, avait "
                                   "conduit à 300 lignes ; elle est conservée comme trace et remplacée par cette mesure"},
    "zscore_reference": "recalcul indépendant (pandas, sans les fonctions du projet) des effectifs, moyennes et écarts "
                        "types ddof = 0 des normaux du développement, comparés au fichier livré (tolérance relative 1e-12)",
    "stopping_rule": "une seule passe ; aucun changement du modèle",
}


def bounds_protocol_text() -> str:
    return json.dumps(BOUNDS_PROTOCOL, ensure_ascii=False, indent=2) + "\n"


def freeze_bounds_protocol(out_dir: Path = BOUNDS_DIR) -> str:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path, text = out_dir / BOUNDS_PROTOCOL_FILE, bounds_protocol_text()
    if path.exists() and path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
        raise ValueError("PROTOCOL_CHANGED")
    if not path.exists():
        T._atomic_write_text(path, text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def bounds_flags(train_rows, test_rows, percentiles: Optional[tuple] = None) -> np.ndarray:
    """Règle de bornes apprise sur les seuls normaux de `train_rows`, appliquée à `test_rows`."""
    normals = T.feature_matrix([r for r in train_rows if r["label_anomalie"] == "0"], FEATURE_NAMES)
    if percentiles is None:
        lo, hi = normals.min(axis=0), normals.max(axis=0)
    else:
        lo, hi = np.percentile(normals, percentiles[0], axis=0), np.percentile(normals, percentiles[1], axis=0)
    X = T.feature_matrix(test_rows, FEATURE_NAMES)
    return ((X < lo) | (X > hi)).any(axis=1)


def _bounds_on_folds(dev, folds, percentiles, purge_families: bool) -> dict:
    folds = np.asarray(folds)
    flags = np.zeros(len(dev), dtype=bool)
    for k in sorted(set(folds.tolist())):
        held_families = {r["family_id"] for r, f in zip(dev, folds) if f == k} if purge_families else set()
        train = [r for r, f in zip(dev, folds) if f != k and r["family_id"] not in held_families]
        test_idx = np.flatnonzero(folds == k)
        flags[test_idx] = bounds_flags(train, [dev[i] for i in test_idx], percentiles)
    y = labels_of(dev)
    kinds = np.array([r["anomaly_kind"] or "AUCUNE" for r in dev])
    return {"metrics": defined_metrics(y, flags),
            "by_kind": {k: {"n": int((kinds == k).sum()), "signales": int((flags & (kinds == k)).sum())}
                        for k in sorted(set(kinds.tolist()))}}


def b_separability(dev, folds) -> dict:
    templates = np.array([r["template_id"] or "AUCUN" for r in dev])
    t_folds = _group_folds(dev, templates)
    out = {}
    for name, pct in (("B1_bornes_min_max", None), ("B2_bornes_percentiles", PERCENTILE_BOUNDS)):
        out[name] = {"plis_familles": _bounds_on_folds(dev, folds, pct, False),
                     "plis_gabarits_purges": _bounds_on_folds(dev, t_folds.tolist(), pct, True)}
    return out


def b_background_size(rows, dev) -> dict:
    from ml import explainer
    from ml.detector import AnomalyDetector

    detector = AnomalyDetector.load()
    if isinstance(detector, str):
        raise ValueError(detector)
    backgrounds = {(n, s): explainer.background_rows(rows, rows=n, seed=s) for n in BACKGROUND_SIZES
                   for s in BACKGROUND_SEEDS}
    used = {r["doc_id"] for b in backgrounds.values() for r in b}
    pool = [r for r in dev if r["doc_id"] not in used]
    rng = np.random.default_rng(7)
    explained = [pool[i] for i in sorted(rng.choice(len(pool), EXPLAINED_DOCUMENTS, replace=False))]
    X = T.feature_matrix(explained, FEATURE_NAMES)
    result = {"explained_documents": len(explained), "explained_positives": int(labels_of(explained).sum()), "sizes": {}}
    for n in BACKGROUND_SIZES:
        start = time.perf_counter()
        phis = {s: np.array([explainer.exact_interventional_shap(detector.anomaly_probability, x,
                                                                 T.feature_matrix(backgrounds[(n, s)], FEATURE_NAMES))[0]
                             for x in X]) for s in BACKGROUND_SEEDS}
        cost = (time.perf_counter() - start) / (len(BACKGROUND_SEEDS) * len(X))
        means = {s: np.abs(v).mean(axis=0) for s, v in phis.items()}
        pairs = [(a, b) for i, a in enumerate(BACKGROUND_SEEDS) for b in BACKGROUND_SEEDS[i + 1:]]
        from scipy.stats import spearmanr
        result["sizes"][str(n)] = {
            "max_mean_abs_phi_difference": float(max(np.abs(means[a] - means[b]).max() for a, b in pairs)),
            "mean_local_max_abs_phi_difference": float(np.mean([np.abs(phis[a] - phis[b]).max(axis=1).mean() for a, b in pairs])),
            "spearman_of_mean_abs_phi": [float(spearmanr(means[a], means[b]).statistic) for a, b in pairs],
            "seconds_per_document": float(cost)}
    eligible = [n for n in BACKGROUND_SIZES if result["sizes"][str(n)]["max_mean_abs_phi_difference"] <= 0.005
                and result["sizes"][str(n)]["seconds_per_document"] <= 0.5]
    result["chosen_size"] = min(eligible) if eligible else 300
    result["rule"] = BOUNDS_PROTOCOL["background_size"]["regle"]
    return result


def b_zscore_reference(dataset: Path = T.DATASET, stats_path: Path = ROOT / "ml" / "artifacts" / "feature_stats.json") -> dict:
    """Recalcul indépendant (csv + float, sans `ml.trainer`) de la référence `etiquette_0` livrée."""
    with Path(dataset).open(encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["split"] in ("train", "validation") and r["currency"] == "EUR"
                and r["origin"] == "SYNTHETIQUE_GENERE" and not r["evaluation_subset"] and r["label_anomalie"] == "0"]
    shipped = json.loads(Path(stats_path).read_text(encoding="utf-8"))
    out = {"rows_recomputed": len(rows), "population_shipped": shipped["population"], "features": {}}
    ok = shipped["population"] == "etiquette_0"
    for name in FEATURE_NAMES:
        values = np.array([float(r[name]) for r in rows])
        mean, std = float(values.mean()), float(values.std(ddof=0))
        ref = shipped["features"][name]
        same = ref["n"] == len(rows) and abs(ref["mean"] - mean) <= 1e-12 * max(1.0, abs(mean)) and \
            abs(ref["std"] - std) <= 1e-12 * max(1.0, abs(std))
        ok = ok and same
        out["features"][name] = {"n_shipped": ref["n"], "mean_shipped": ref["mean"], "mean_recomputed": mean,
                                 "std_shipped": ref["std"], "std_recomputed": std, "match": bool(same)}
    out["all_match"] = bool(ok)
    return out


def run_bounds(dataset: Path = T.DATASET, out_dir: Path = BOUNDS_DIR) -> dict:
    out_dir = Path(out_dir)
    protocol_sha = freeze_bounds_protocol(out_dir)
    rows = T.load_rows(dataset)
    dev = T.development_rows(rows)
    folds = T.assign_folds(dev)
    result = {"protocol_sha256": protocol_sha, "dataset_sha256": T.sha256_file(dataset)}
    timings = {}
    for name, step in (("separability", lambda: b_separability(dev, folds)),
                       ("background_size", lambda: b_background_size(rows, dev)),
                       ("zscore_reference", lambda: b_zscore_reference(dataset))):
        start = time.perf_counter()
        result[name] = step()
        timings[name] = round(time.perf_counter() - start, 2)
        print(name, timings[name], "s", flush=True)
    T._atomic_write_text(out_dir / "bornes.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    T._atomic_write_text(out_dir / "timings.json", json.dumps(timings, indent=2) + "\n")
    return result


def main(argv: list[str]) -> int:
    if argv[:1] == ["freeze"]:
        print(freeze_protocol())
        return 0
    if argv[:1] == ["freeze-bounds"]:
        print(freeze_bounds_protocol())
        return 0
    if argv[:1] == ["bounds"]:
        result = run_bounds()
        print(json.dumps({"chosen_background_size": result["background_size"]["chosen_size"],
                          "zscore_reference_match": result["zscore_reference"]["all_match"]}, indent=2))
        return 0
    if argv[:1] != ["run"]:
        print("usage : python -m ml.diagnostics freeze | run | freeze-bounds | bounds")
        return 2
    result = run()
    print(json.dumps(result["decisions"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
