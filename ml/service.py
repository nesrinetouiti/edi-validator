"""R28 — section `analyse_ia` d'un document validé (intégration additive).

`AiService` charge une fois le modèle livré, la référence z-score et le fond SHAP de `ml/artifacts/`, puis produit,
pour un document et son rapport déterministe : caractéristiques (R24, derrière les gates du pipeline), score (R26),
explications z-score (R27) et SHAP, sévérité de synthèse (R28). Toute impossibilité (modèle absent ou altéré,
statistiques ou fond indisponibles, document hors domaine, caractéristiques non extractibles) est restituée avec sa
raison ; le rapport déterministe n'est jamais modifié (il n'est ni écrit ni muté par ce module) et aucun entraînement
n'a lieu pendant une requête.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Optional

from ml import explainer as shap_explainer
from ml.cross_checker import cross_check
from ml.detector import DEFAULT_ARTIFACTS_DIR, AnomalyDetector, AnomalyResult
from ml.feature_analyzer import LIMITS, FeatureAnalysisError, analyze_features, load_stats
from ml.models import FeatureExtractionError

AI_SECTION_KEY = "analyse_ia"
NOTICE = ("Signal statistique indicatif d'un classifieur des familles d'anomalies étudiées (données synthétiques) : "
          "il ne modifie ni la conformité, ni le code du rapport, ni les erreurs constatées, et ne corrige rien.")
INTERPRETATIONS = {
    "ALERTE": "Le document ressemble aux familles d'anomalies apprises : vérification recommandée.",
    "NORMAL": "Le document ne ressemble pas aux familles d'anomalies apprises.",
    "FRONTIERE": "Score à la frontière : à revoir, sans conclusion.",
}


class AiService:
    def __init__(self, artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        loaded = AnomalyDetector.load(self.artifacts_dir)
        self.detector: Optional[AnomalyDetector] = None if isinstance(loaded, str) else loaded
        self.unavailable_reason: Optional[str] = loaded if isinstance(loaded, str) else None
        self.stats: Optional[dict] = None
        self.stats_reason: Optional[str] = None
        self.explainer: Any = shap_explainer.SHAP_NOT_APPLICABLE
        if self.detector is not None:
            try:
                self.stats = load_stats(self.artifacts_dir / "feature_stats.json")
            except FeatureAnalysisError as exc:
                self.stats_reason = exc.reason
            self.explainer = shap_explainer.ShapExplainer.load(self.detector, self.artifacts_dir)

    @property
    def available(self) -> bool:
        return self.detector is not None

    def health(self) -> dict:
        return {"model": "ok" if self.available else "unavailable", "reason": self.unavailable_reason,
                "model_version": self.detector.model_version if self.detector else None,
                "method": self.detector.method if self.detector else None,
                "feature_stats": "ok" if self.stats is not None else "unavailable",
                "shap": "ok" if not isinstance(self.explainer, str) else "unavailable"}

    def analyse(self, path: str, report: Mapping[str, Any]) -> dict:
        """Section `analyse_ia` pour le document `path` et son rapport déterministe (non modifié)."""
        from ml.feature_extractor import extract_document_features

        record, extraction_reason = None, None
        try:
            record = extract_document_features(path, report)
        except FeatureExtractionError as exc:
            extraction_reason = exc.reason
        if self.detector is None:
            anomaly = AnomalyResult.unavailable(self.unavailable_reason or "MODEL_MISSING")
        elif record is None:
            anomaly = AnomalyResult.unavailable(f"FEATURES_UNAVAILABLE:{extraction_reason}", self.detector.model_version,
                                                self.detector.method)
        else:
            anomaly = self.detector.detect(record)
        analysis, analysis_reason = None, None
        if anomaly.available and record is not None:
            if self.stats is None:
                analysis_reason = self.stats_reason or "STATS_UNAVAILABLE"
            else:
                try:
                    analysis = analyze_features(record, self.stats)
                except FeatureAnalysisError as exc:
                    analysis_reason = exc.reason
        explanation = None
        if anomaly.available:
            explanation = shap_explainer.explain_with(self.explainer, record)
        check = cross_check(report.get("erreurs") or [], anomaly, analysis, report.get("compliance_status"), explanation)
        return {
            "disponible": anomaly.available, "raison": anomaly.reason, "methode": anomaly.method,
            "score": anomaly.score, "alerte": anomaly.is_suspect, "frontiere": anomaly.boundary,
            "modele_version": anomaly.model_version, "interpretation": interpretation_of(anomaly),
            "features": record.to_public_dict() if record is not None else None,
            "analyse_zscore": analysis.to_public_dict() if analysis is not None else None,
            "analyse_zscore_raison": analysis_reason,
            "explication_shap": explanation.to_public_dict() if explanation is not None else None,
            "severite_finale": check.final_severity, "severite": check.to_public_dict(),
            "avertissement": NOTICE, "limites": LIMITS,
        }


def interpretation_of(anomaly: AnomalyResult) -> Optional[str]:
    if not anomaly.available:
        return None
    if anomaly.boundary:
        return INTERPRETATIONS["FRONTIERE"]
    return INTERPRETATIONS["ALERTE" if anomaly.is_suspect else "NORMAL"]
