"""Promotion contrôlée du candidat Random Forest v6 en modèle livré (`ml/artifacts/`).

Aucun réentraînement : les octets du candidat figé (`ml/evaluation/v6/candidate/model.joblib`), dont la confirmation
v2 a été lue une seule fois, sont copiés à l'identique après vérification de leur empreinte contre le manifeste du
candidat, l'évaluation v6 et le marqueur de confirmation. Le manifeste de production déclare la méthode, l'ordre des
classes, la classe positive, le seuil θ du score brut (−p_anomalie) et le seuil de probabilité τ = −θ, la population
d'entraînement, et les résultats historiques V6 attachés à CES octets (ils ne qualifient pas un modèle modifié).

Étapes séparées, qualifiées dans l'ordre :
* `python -m ml.promotion model` (R26) : modèle et manifeste ;
* `python -m ml.promotion explanations` (R27) : statistiques z-score (référence nommée, distincte de la population
  d'entraînement du classifieur) et fond SHAP empreintés, rattachés au manifeste.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping

from ml import trainer as T
from ml.models import FEATURE_SCHEMA_VERSION, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
V6_DIR = ROOT / "ml" / "evaluation" / "v6"
CANDIDATE_DIR = V6_DIR / "candidate"
ARTIFACTS_DIR = T.ARTIFACTS_DIR
MODEL_VERSION = "edi-random-forest-v6"
PREVIOUS_MODEL = {"model_version": "edi-isolation-forest-v5", "commit": "66b8949d",
                  "model_sha256": "1df36cf673bdf3a4752f2ce65333b79420fb82d3e193b916413ff3adfcb7cf16",
                  "status": "NON_QUALIFIE, historique conservé dans l'historique Git"}
SCOPE = ("classifieur supervisé des familles d'anomalies étudiées (montants extrêmes cohérents, taux rare cohérent, "
         "lignes très nombreuses, TVA incohérente, combinée) sur données synthétiques ; ne détecte pas de façon "
         "fiable une famille absente de son entraînement ; indicatif : ne modifie ni la conformité ni le code du "
         "rapport")


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def verified_candidate(v6_dir: Path = V6_DIR) -> dict:
    """Manifeste du candidat, après contrôle de ses octets et de sa chaîne de preuves v6."""
    v6_dir = Path(v6_dir)
    manifest = _json(v6_dir / "candidate" / "candidate_manifest.json")
    evaluation = _json(v6_dir / "evaluation.json")
    marker = _json(v6_dir / "confirmation_read.json")
    if _sha(v6_dir / "candidate" / "model.joblib") != manifest["model_sha256"]:
        raise ValueError("CANDIDATE_BYTES_CHANGED")
    if evaluation.get("candidate") != manifest or not evaluation["gate"]["open"]:
        raise ValueError("CANDIDATE_NOT_THE_EVALUATED_ONE")
    if marker.get("candidate_model_sha256") != manifest["model_sha256"] or marker.get("read") is not True:
        raise ValueError("CONFIRMATION_NOT_BOUND_TO_CANDIDATE")
    if manifest["method"] != "random_forest" or manifest["feature_schema_sha256"] != feature_schema_sha256():
        raise ValueError("CANDIDATE_INCOMPATIBLE")
    return manifest


def production_manifest(candidate: Mapping[str, Any], v6_dir: Path = V6_DIR) -> dict:
    v6_dir = Path(v6_dir)
    evaluation = _json(v6_dir / "evaluation.json")
    confirmation = _json(v6_dir / "confirmation_evaluation.json")
    theta = float(candidate["threshold"])
    nested = evaluation["nested_estimate"]["pooled"]
    conf = confirmation["metrics"]
    keep = ("n", "positives", "tp", "fp", "tn", "fn", "accuracy", "precision", "recall", "f1", "false_positive_rate",
            "balanced_accuracy", "average_precision", "roc_auc")
    return {
        "model_file": T.MODEL_FILE, "model_sha256": candidate["model_sha256"], "model_version": MODEL_VERSION,
        "method": "random_forest", "algorithm": "sklearn.ensemble.RandomForestClassifier",
        "parameters": dict(candidate["config"], random_state=candidate["seed"], n_jobs=1),
        "preprocessing": "raw", "preprocessing_params": None,
        "classes": [0, 1], "positive_class": 1, "positive_class_label": "anomalie",
        "threshold": {"raw_score_threshold": theta, "probability_threshold": -theta,
                      "convention": "score brut = −p_anomalie ; θ = raw_score_threshold ; τ = −θ ; score public = "
                                    "score brut − θ = τ − p_anomalie ; < 0 alerte, = 0 frontière à revoir, > 0 normal"},
        "feature_schema_version": FEATURE_SCHEMA_VERSION, "feature_schema_sha256": feature_schema_sha256(),
        "features": list(candidate["features"]), "feature_set": candidate["config"]["features"],
        "domain": {"currency": T.DOMAIN_CURRENCY},
        "dataset_file": "ml/data/dataset.csv", "dataset_sha256": candidate["dataset_sha256"],
        "training_population": {"rows": evaluation["development"]["documents"],
                                "positives": evaluation["development"]["positives"],
                                "population": "developpement_etiquete",
                                "definition": "partitions train et validation, EUR, synthétique, hors sous-ensembles "
                                              "réservés, étiquettes 0 et 1 (apprentissage supervisé)"},
        "score_convention": "τ − p_anomalie : < 0 alerte, > 0 normal, = 0 frontière à revoir",
        "output_semantics": "p_anomalie = predict_proba de la classe 1 ; ni score de conformité, ni probabilité "
                            "étalonnée sur des factures réelles",
        "scope": SCOPE, "status": "indicatif : ne modifie ni la conformité ni le code du rapport",
        "protocol_sha256": candidate["protocol_sha256"], "folds_sha256": candidate["folds_sha256"],
        "candidate_manifest": "ml/evaluation/v6/candidate/candidate_manifest.json",
        "candidate_manifest_sha256": _sha(v6_dir / "candidate" / "candidate_manifest.json"),
        "historical_results_v6": {
            "bound_to_model_sha256": candidate["model_sha256"],
            "nested_estimate_development": {k: nested.get(k) for k in keep},
            "confirmation_v2": {**{k: conf.get(k) for k in keep}, "status": "CONSOMMÉE (lue une fois, ne plus relire)",
                                "verdict": confirmation["qualification"]["verdict"]},
            "note": "résultats attachés à ces octets ; un modèle modifié n'en hérite pas"},
        "previous_model": PREVIOUS_MODEL,
        "sklearn_version": candidate["sklearn_version"], "joblib_version": candidate["joblib_version"],
        "numpy_version": candidate["numpy_version"], "python_version": candidate["python_version"],
    }


def promote_model(artifacts_dir: Path = ARTIFACTS_DIR, v6_dir: Path = V6_DIR) -> dict:
    """R26 : copie à l'identique du candidat vérifié et manifeste de production (écritures atomiques)."""
    candidate = verified_candidate(v6_dir)
    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    tmp = artifacts_dir / ".model_promotion.tmp"
    shutil.copyfile(Path(v6_dir) / "candidate" / "model.joblib", tmp)
    if _sha(tmp) != candidate["model_sha256"]:
        tmp.unlink()
        raise ValueError("COPY_CHANGED_BYTES")
    tmp.replace(artifacts_dir / T.MODEL_FILE)
    manifest = production_manifest(candidate, v6_dir)
    previous = artifacts_dir / T.MANIFEST_FILE
    if previous.exists():  # rattachements R27 conservés s'ils visent les mêmes octets
        old = _json(previous)
        if old.get("model_sha256") == manifest["model_sha256"]:
            for key in ("zscore_reference", "shap"):
                if key in old:
                    manifest[key] = old[key]
    T._atomic_write_text(previous, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def attach_explanations(artifacts_dir: Path = ARTIFACTS_DIR, dataset: Path = T.DATASET) -> dict:
    """R27 : statistiques z-score et fond SHAP construits sur le développement autorisé, empreintés au manifeste."""
    from ml import explainer, feature_analyzer

    artifacts_dir = Path(artifacts_dir)
    manifest_path = artifacts_dir / T.MANIFEST_FILE
    manifest = _json(manifest_path)
    if manifest.get("method") != "random_forest" or _sha(artifacts_dir / T.MODEL_FILE) != manifest["model_sha256"]:
        raise ValueError("MODEL_NOT_PROMOTED")
    stats_path = artifacts_dir / "feature_stats.json"
    stats = feature_analyzer.build_stats(dataset, stats_path, population=feature_analyzer.ZSCORE_REFERENCE)
    background = explainer.build_background(dataset, artifacts_dir / explainer.BACKGROUND_FILE)
    manifest["zscore_reference"] = {"population": stats["population"], "definition": stats["definition"],
                                    "rows": stats["features"]["total_ht"]["n"], "stats_file": stats_path.name,
                                    "stats_sha256": _sha(stats_path),
                                    "distinct_from_training_population": True,
                                    "reason": feature_analyzer.REFERENCE_REASON}
    manifest["shap"] = {"background_file": explainer.BACKGROUND_FILE, "background_sha256": background["sha256"],
                        "rows": background["rows"], "seed": background["seed"], "population": background["population"],
                        "method": explainer.METHOD, "output": explainer.OUTPUT}
    T._atomic_write_text(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def main(argv: list[str]) -> int:
    if argv[:1] == ["model"]:
        m = promote_model()
        print(json.dumps({k: m[k] for k in ("model_version", "model_sha256", "threshold")}, ensure_ascii=True, indent=2))
        return 0
    if argv[:1] == ["explanations"]:
        m = attach_explanations()
        print(json.dumps({k: m[k] for k in ("zscore_reference", "shap")}, ensure_ascii=True, indent=2))
        return 0
    print("usage : python -m ml.promotion model | explanations")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
