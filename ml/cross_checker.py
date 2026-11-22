"""R28 — rapprochement des résultats déterministes et du signal statistique.

Matrice exacte (guide §6.4, R28-D ; frontière zéro : un score nul n'est pas une alerte, cohérent avec R26) :

| Violations métier | Score IA (τ − p_anomalie)             | Sévérité de synthèse |
|---|---|---|
| oui               | < 0                                    | HIGH   |
| oui               | ≥ 0 (dont frontière 0) ou indisponible | MEDIUM |
| non               | < 0                                    | REVIEW |
| non               | ≥ 0 (dont frontière 0) ou indisponible | LOW    |

IA indisponible : `ai_available=False`, MEDIUM si violations sinon LOW. Une violation métier est une erreur de niveau
« REGLE METIER » du rapport déterministe ; les erreurs XSD ou de contrôle d'entrée n'en sont pas.

La sévérité est une priorité de revue : elle ne modifie ni `compliance_status`, ni le code 250/251, ni aucune erreur.
REVIEW n'est pas un rejet ; LOW ne signifie pas COMPLIANT (en particulier lorsque le déterministe est NOT_EVALUATED) ;
« aucune violation dans les règles exécutées » n'est pas « toutes les règles normatives satisfaites ».
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional

from ml.detector import AnomalyResult

BUSINESS_LEVEL = "REGLE METIER"
SEVERITIES = ("HIGH", "MEDIUM", "REVIEW", "LOW")


@dataclass(frozen=True)
class CrossCheckResult:
    final_severity: str
    ai_available: bool
    has_business_violations: bool
    anomaly_score: Optional[float]
    reasons: tuple
    compliance_status: Optional[str]

    def __post_init__(self) -> None:
        if self.final_severity not in SEVERITIES:
            raise ValueError("CROSS_CHECK_SEVERITY_UNKNOWN")
        if self.final_severity == "HIGH" and not self.has_business_violations:
            raise ValueError("CROSS_CHECK_HIGH_REQUIRES_VIOLATION")
        if (self.anomaly_score is None) == self.ai_available:
            raise ValueError("CROSS_CHECK_SCORE_AVAILABILITY")

    def to_public_dict(self) -> dict:
        return {"final_severity": self.final_severity, "ai_available": self.ai_available,
                "has_business_violations": self.has_business_violations, "anomaly_score": self.anomaly_score,
                "reasons": list(self.reasons), "compliance_status": self.compliance_status,
                "status": "priorité de revue indicative ; ne modifie pas la conformité"}


def has_business_violations(errors: Iterable[Mapping]) -> bool:
    return any(isinstance(e, Mapping) and e.get("niveau") == BUSINESS_LEVEL for e in errors or ())


def cross_check(rule_errors: Iterable[Mapping], anomaly: Optional[AnomalyResult], analysis=None,
                compliance_status: Optional[str] = None, explanation=None) -> CrossCheckResult:
    """`analysis` : résultat z-score (R27) ; `explanation` : explication SHAP ; tous deux facultatifs et indicatifs."""
    violations = has_business_violations(rule_errors)
    available = anomaly is not None and anomaly.available
    alert = bool(available and anomaly.score < 0)
    reasons = []
    if violations:
        reasons.append("VIOLATIONS_METIER_CONSTATEES")
    elif compliance_status == "NOT_EVALUATED":
        reasons.append("REGLES_NON_EVALUEES")
    else:
        reasons.append("AUCUNE_VIOLATION_DANS_LES_REGLES_EXECUTEES")
    if not available:
        reasons.append("IA_INDISPONIBLE" + (f":{anomaly.reason}" if anomaly is not None and anomaly.reason else ""))
    elif alert:
        reasons.append("SIGNAL_STATISTIQUE_FAMILLE_ANOMALIE")
    elif anomaly.boundary:
        reasons.append("SCORE_FRONTIERE")
    else:
        reasons.append("AUCUN_SIGNAL_STATISTIQUE")
    if available and analysis is not None and getattr(analysis, "suspect_features", ()):
        reasons.append("FEATURES_ATYPIQUES:" + ",".join(analysis.suspect_features))
    if available and explanation is not None and getattr(explanation, "available", False):
        top = [c.feature for c in explanation.contributions[:2]]
        reasons.append("CONTRIBUTIONS_PRINCIPALES:" + ",".join(top))
    if violations:
        severity = "HIGH" if alert else "MEDIUM"
    else:
        severity = "REVIEW" if alert else "LOW"
    return CrossCheckResult(final_severity=severity, ai_available=available, has_business_violations=violations,
                            anomaly_score=anomaly.score if available else None, reasons=tuple(reasons),
                            compliance_status=compliance_status)
