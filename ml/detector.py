"""R26 — détecteur : chargement contrôlé du modèle du projet et inférence.

Deux méthodes déclarées par le manifeste (champ `method`, absent = historique Isolation Forest) :
* `isolation_forest` (historique, v1 à v5) : score = decision_function, seuil intégré à `offset_` ;
* `random_forest` (modèle livré depuis l'adoption du 22/11/2026, candidat v6 figé) : classifieur supervisé des
  familles d'anomalies étudiées. Soit θ le seuil du score brut (−p_anomalie) inscrit au manifeste et τ = −θ le
  seuil de probabilité ; score public = −p_anomalie − θ = τ − p_anomalie. p_anomalie est la sortie
  `predict_proba` de la classe 1 (« anomalie ») : ni un score de conformité, ni une probabilité étalonnée sur des
  factures réelles.
Convention commune : score < 0 alerte, = 0 frontière (à revoir), > 0 normal.

Seul le modèle livré dans `ml/artifacts/` est chargé, et seulement après contrôle de son
empreinte (avant toute désérialisation), du schéma et de l'ordre des features, du
prétraitement et des versions déclarées par son manifeste : aucun fichier fourni par un
utilisateur n'est désérialisé. Modèle absent, altéré ou incompatible, document hors domaine :
IA indisponible avec une raison typée ; le résultat déterministe n'est jamais modifié. Aucun
entraînement n'a lieu au moment d'une requête.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from ml.models import FEATURE_SETS, FeatureRecord, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ARTIFACTS_DIR = ROOT / "ml" / "artifacts"

MODEL_MISSING = "MODEL_MISSING"
MODEL_CORRUPT = "MODEL_CORRUPT"
MODEL_INCOMPATIBLE = "MODEL_INCOMPATIBLE"
SCHEMA_MISMATCH = "FEATURE_SCHEMA_MISMATCH"
OUT_OF_DOMAIN = "OUT_OF_DOMAIN_CURRENCY"
FEATURES_UNAVAILABLE = "FEATURES_UNAVAILABLE"
SCORE_NOT_FINITE = "SCORE_NOT_FINITE"
KNOWN_PREPROCESSING = ("raw", "signed_log", "signed_log_pca")
METHODS = {"isolation_forest": "IsolationForest", "random_forest": "RandomForestClassifier"}
POSITIVE_CLASS = 1


@dataclass(frozen=True)
class AnomalyResult:
    """Observation statistique (avenant §4) : `score` = decision_function, `is_suspect` =
    score < 0, `boundary` = score exactement nul, à revoir statistiquement (ce n'est pas une
    sévérité). IA indisponible : aucun score, raison typée."""

    available: bool
    score: Optional[float] = None
    is_suspect: Optional[bool] = None
    boundary: Optional[bool] = None
    model_version: Optional[str] = None
    reason: Optional[str] = None
    method: Optional[str] = None

    def __post_init__(self) -> None:
        if self.available:
            if self.score is None or not math.isfinite(self.score):
                raise ValueError("ANOMALY_SCORE_REQUIRED")
            if self.is_suspect is not (self.score < 0) or self.boundary is not (self.score == 0):
                raise ValueError("ANOMALY_SCORE_CONVENTION")
            if self.reason is not None:
                raise ValueError("ANOMALY_AVAILABLE_HAS_NO_REASON")
        elif self.score is not None or self.is_suspect is not None or self.boundary is not None or not self.reason:
            raise ValueError("ANOMALY_UNAVAILABLE_HAS_NO_SCORE")

    @classmethod
    def from_score(cls, score: float, model_version: Optional[str], method: Optional[str] = None) -> "AnomalyResult":
        score = float(score)
        return cls(True, score, score < 0, score == 0, model_version, None, method)

    @classmethod
    def unavailable(cls, reason: str, model_version: Optional[str] = None,
                    method: Optional[str] = None) -> "AnomalyResult":
        return cls(False, None, None, None, model_version, reason, method)

    def to_public_dict(self) -> dict:
        return {"available": self.available, "score": self.score, "is_suspect": self.is_suspect,
                "boundary": self.boundary, "model_version": self.model_version, "reason": self.reason,
                "method": self.method}


class AnomalyDetector:
    """Détecteur chargé une fois ; `detect` est pur et sans effet de bord."""

    def __init__(self, model: Any, manifest: dict) -> None:
        self._model = model
        self.manifest = manifest
        self.model_version = manifest.get("model_version")
        self.method = manifest.get("method", "isolation_forest")
        self.preprocessing = manifest["preprocessing"]
        self.preprocessing_params = manifest.get("preprocessing_params")
        # Ensemble de features déclaré par le manifeste (cinq historiques ou sept du schéma v2).
        self.feature_names = tuple(manifest["features"])
        self.domain_currency = (manifest.get("domain") or {}).get("currency")
        # Random Forest : θ (seuil du score brut −p_anomalie) ; τ = −θ (seuil de probabilité).
        self.raw_threshold = (manifest.get("threshold") or {}).get("raw_score_threshold")

    @classmethod
    def load(cls, artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR) -> "AnomalyDetector | str":
        """Le détecteur, ou la raison typée de son indisponibilité."""
        artifacts_dir = Path(artifacts_dir)
        manifest_path = artifacts_dir / "model_manifest.json"
        if not manifest_path.is_file():
            return MODEL_MISSING
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return MODEL_CORRUPT
        if not isinstance(manifest, dict):
            return MODEL_CORRUPT
        name = manifest.get("model_file")
        if not isinstance(name, str) or not name or Path(name).name != name:
            return MODEL_CORRUPT  # aucun chemin hors du dossier d'artefacts
        model_path = artifacts_dir / name
        if not model_path.is_file():
            return MODEL_MISSING
        if hashlib.sha256(model_path.read_bytes()).hexdigest() != manifest.get("model_sha256"):
            return MODEL_CORRUPT  # empreinte contrôlée AVANT toute désérialisation
        names = manifest.get("features")
        if manifest.get("feature_schema_sha256") != feature_schema_sha256() or \
                not isinstance(names, list) or tuple(names) not in FEATURE_SETS.values():
            return SCHEMA_MISMATCH
        if manifest.get("preprocessing") not in KNOWN_PREPROCESSING:
            return MODEL_INCOMPATIBLE
        method = manifest.get("method", "isolation_forest")
        if method not in METHODS:
            return MODEL_INCOMPATIBLE
        if method == "random_forest":
            threshold = (manifest.get("threshold") or {}).get("raw_score_threshold")
            if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) \
                    or not -1.0 <= threshold <= 0.0 or manifest.get("preprocessing") != "raw" \
                    or manifest.get("positive_class") != POSITIVE_CLASS:
                return MODEL_INCOMPATIBLE
        try:  # paramètres du prétraitement (JSON) contrôlés avant tout chargement du modèle
            import numpy as np

            from ml.trainer import preprocess
            preprocess(np.zeros((1, len(names))), manifest["preprocessing"], manifest.get("preprocessing_params"))
        except (ValueError, KeyError, TypeError):
            return MODEL_INCOMPATIBLE
        try:
            import joblib
            import sklearn
        except ImportError:
            return MODEL_INCOMPATIBLE
        if manifest.get("sklearn_version") != sklearn.__version__:
            return MODEL_INCOMPATIBLE
        try:
            model = joblib.load(model_path)
        except Exception:
            return MODEL_CORRUPT
        if type(model).__name__ != METHODS[method] or getattr(model, "n_features_in_", None) != len(names):
            return MODEL_INCOMPATIBLE
        if method == "random_forest" and [int(c) for c in getattr(model, "classes_", [])] != [0, POSITIVE_CLASS]:
            return MODEL_INCOMPATIBLE
        return cls(model, manifest)

    def _scores(self, matrix):
        """Scores publics d'une matrice (colonnes dans l'ordre de `feature_names`)."""
        from ml.trainer import preprocess

        if self.method == "random_forest":
            return -self.anomaly_probability(matrix) - self.raw_threshold  # = τ − p_anomalie
        return self._model.decision_function(preprocess(matrix, self.preprocessing, self.preprocessing_params))

    def anomaly_probability(self, matrix):
        """p_anomalie (Random Forest seulement) : sortie predict_proba de la classe 1, non étalonnée."""
        if self.method != "random_forest":
            raise ValueError("NO_PROBABILITY_FOR_METHOD")
        return self._model.predict_proba(matrix)[:, list(self._model.classes_).index(POSITIVE_CLASS)]

    def detect(self, record: Optional[FeatureRecord]) -> AnomalyResult:
        if record is None:
            return AnomalyResult.unavailable(FEATURES_UNAVAILABLE, self.model_version, self.method)
        if self.domain_currency and record.currency != self.domain_currency:
            return AnomalyResult.unavailable(OUT_OF_DOMAIN, self.model_version, self.method)
        import numpy as np

        vector = np.array([record.to_vector(self.feature_names)], dtype=np.float64)
        value = float(self._scores(vector)[0])
        if not math.isfinite(value):
            return AnomalyResult.unavailable(SCORE_NOT_FINITE, self.model_version, self.method)
        return AnomalyResult.from_score(value, self.model_version, self.method)

    def score_vectors(self, matrix) -> Any:
        """Scores d'une matrice déjà extraite, colonnes dans l'ordre de `feature_names` ; même prétraitement."""
        if getattr(matrix, "ndim", 2) != 2 or matrix.shape[1] != len(self.feature_names):
            raise ValueError("FEATURE_MATRIX_WIDTH")
        return self._scores(matrix)


def detect(record: Optional[FeatureRecord], artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR) -> AnomalyResult:
    loaded = AnomalyDetector.load(artifacts_dir)
    if isinstance(loaded, str):
        return AnomalyResult.unavailable(loaded)
    return loaded.detect(record)
