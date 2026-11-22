"""R27 — explications statistiques indicatives par z-score.

Équations : μ_j = moyenne de la feature j sur la référence ; σ_j = racine de la moyenne des écarts
quadratiques à μ_j (ddof = 0) ; z_j = (x_j − μ_j) / σ_j.

Référence : population **nommée et versionnée** dans le manifeste du modèle livré (`zscore_reference`) ; à
défaut (modèles historiques Isolation Forest), sa population d'entraînement (`reference_population`). Depuis
l'adoption du Random Forest (22/11/2026) la référence est `etiquette_0` : documents étiquetés normaux des
partitions de développement `train` et `validation` (jamais le test ni les confirmations). Elle diffère
volontairement de la population d'entraînement du classifieur (documents normaux ET anomalies) : une référence
comprenant les anomalies élargit les dispersions et masque les écarts que l'explication doit décrire. Les
statistiques sont versionnées dans `ml/artifacts/feature_stats.json` avec les empreintes du dataset et du schéma.

Écart type nul : `NON_VARIANT` et `z_score = None` (jamais un zéro inventé ni un écart type artificiel). Une
référence constante n'implique pas que la nouvelle valeur lui soit égale : l'explication indique alors si la
valeur diffère de cette constante (`differs_from_constant`), sans mesure en écarts types. Seuils indicatifs
|z| > 2 (atypique) et |z| > 3 (très atypique), tolérance de calcul de 1e-9 aux frontières.

Les explications décrivent un écart par rapport au jeu de référence : elles ne prouvent ni une
cause, ni une erreur, ni une obligation fiscale, ne proposent jamais de remplacer une valeur
par la moyenne et ne modifient ni la conformité ni les messages normatifs.

Commande : `python -m ml.feature_analyzer` (écrit les statistiques depuis le dataset R25).
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Optional

from ml.models import FEATURE_NAMES, FeatureRecord, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
STATS_PATH = ROOT / "ml" / "artifacts" / "feature_stats.json"
DATASET = ROOT / "ml" / "data" / "dataset.csv"
THRESHOLD_ATYPICAL = 2.0
THRESHOLD_VERY_ATYPICAL = 3.0
TOLERANCE = 1e-9
LEVELS = ("NORMAL", "ATYPIQUE", "TRES_ATYPIQUE", "NON_VARIANT")
ZSCORE_REFERENCE = "etiquette_0"
REFERENCE_REASON = ("documents normaux du développement : distance à la distribution normale apprise, sans la "
                    "dispersion ajoutée par les anomalies ; population distincte de celle d'entraînement du "
                    "Random Forest (normaux et anomalies)")
SUSPECT_LEVELS = ("ATYPIQUE", "TRES_ATYPIQUE")
DOMAIN_CURRENCY = "EUR"
MODEL_MANIFEST = ROOT / "ml" / "artifacts" / "model_manifest.json"
POPULATION_DEFINITIONS = {
    "etiquette_0": "partitions train et validation, devise EUR, origine SYNTHETIQUE_GENERE, développement, "
                   "étiquette 0",
    "tout_le_train": "partitions train et validation, devise EUR, origine SYNTHETIQUE_GENERE, développement, "
                     "toutes étiquettes (ignorées), population d'entraînement du modèle livré",
}
LABELS = {
    "total_ht": "Total hors TVA", "total_tva": "Total de TVA", "taux_tva": "Taux de TVA dominant",
    "ratio_tva_ht": "Rapport TVA / hors TVA", "nb_lignes": "Nombre de lignes",
    "ecart_tva_ventilations_ht": "Écart entre la TVA totale et la somme des ventilations (rapporté au hors TVA)",
    "nb_ventilations_tva": "Nombre de ventilations de TVA",
}
LIMITS = ("Indicateurs statistiques calculés sur le jeu de référence (données synthétiques) ; taux dominant pour "
          "une facture multi-taux, domaine EUR seulement, montants d'avoir lus tels qu'écrits, nombre de lignes "
          "toujours nul pour AIFE BASE (sans niveau ligne). L'écart entre la TVA totale et la somme des ventilations "
          "est calculé exactement, sans arrondi ; il coïncide avec une violation de BR-CO-14 seulement lorsqu'il "
          "existe un seul total de TVA dans la devise du document et que toutes les ventilations sont dans cette "
          "devise et exprimées au plus au centime (BR-CO-14 compare la somme arrondie au centime) : hors de ces "
          "conditions, un écart non nul ne prouve pas une violation. La règle relève du contrôle déterministe ; "
          "l'indicateur statistique ne la découvre pas.")


class FeatureAnalysisError(ValueError):
    """Analyse impossible pour ce document ; `reason` est un code stable."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class FeatureAnalysisItem:
    feature: str
    value: float
    mean: float
    std: float
    z_score: Optional[float]
    level: str
    interpretation: str
    differs_from_constant: Optional[bool] = None

    def __post_init__(self) -> None:
        if self.level not in LEVELS or (self.level == "NON_VARIANT") != (self.z_score is None):
            raise ValueError("FEATURE_ANALYSIS_ITEM_INVALID")
        if (self.level == "NON_VARIANT") != (self.differs_from_constant is not None):
            raise ValueError("FEATURE_ANALYSIS_ITEM_INVALID")

    def to_public_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass(frozen=True)
class FeatureAnalysisResult:
    items: tuple
    dataset_sha256: str
    feature_schema_sha256: str
    limits: str = LIMITS

    reference_population: Optional[str] = None

    @property
    def suspect_features(self) -> tuple:
        return tuple(i.feature for i in self.items if i.level in SUSPECT_LEVELS)

    @property
    def features_differing_from_constant(self) -> tuple:
        return tuple(i.feature for i in self.items if i.differs_from_constant)

    def to_public_dict(self) -> dict:
        return {"items": [i.to_public_dict() for i in self.items], "suspect_features": list(self.suspect_features),
                "features_differing_from_constant": list(self.features_differing_from_constant),
                "reference_population": self.reference_population,
                "dataset_sha256": self.dataset_sha256, "feature_schema_sha256": self.feature_schema_sha256,
                "limits": self.limits, "status": "indicatif"}


def compute_reference_stats(rows: Iterable[Mapping], dataset_sha256: str, population: str = "etiquette_0") -> dict:
    """Moyenne et écart type (population, ddof = 0) de chaque feature sur `rows`."""
    if population not in POPULATION_DEFINITIONS:
        raise FeatureAnalysisError("POPULATION_UNKNOWN")
    rows = list(rows)
    if not rows:
        raise FeatureAnalysisError("REFERENCE_EMPTY")
    features = {}
    for name in FEATURE_NAMES:
        values = [float(r[name]) for r in rows]
        mean = math.fsum(values) / len(values)
        features[name] = {"mean": mean, "std": math.sqrt(math.fsum((v - mean) ** 2 for v in values) / len(values)),
                          "n": len(values)}
    return {"features": features, "dataset_sha256": dataset_sha256, "feature_schema_sha256": feature_schema_sha256(),
            "population": population, "definition": POPULATION_DEFINITIONS[population],
            "ddof": 0, "domain": {"currency": DOMAIN_CURRENCY},
            "thresholds": {"atypical": THRESHOLD_ATYPICAL, "very_atypical": THRESHOLD_VERY_ATYPICAL,
                           "tolerance": TOLERANCE}}


def model_population(manifest: Path = MODEL_MANIFEST) -> str:
    """Référence z-score nommée dans le manifeste du modèle livré (`zscore_reference`), à défaut sa population
    d'entraînement historique (`reference_population`, modèles Isolation Forest)."""
    try:
        data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise FeatureAnalysisError("MODEL_MANIFEST_UNAVAILABLE") from None
    if not isinstance(data, dict):
        raise FeatureAnalysisError("MODEL_MANIFEST_UNAVAILABLE")
    if data.get("method") == "random_forest":
        population = (data.get("zscore_reference") or {}).get("population", ZSCORE_REFERENCE)
    else:
        population = (data.get("reference_population") or {}).get("population")
    if population not in POPULATION_DEFINITIONS:
        raise FeatureAnalysisError("POPULATION_UNKNOWN")
    return population


def build_stats(dataset: Path = DATASET, out: Path = STATS_PATH, population: Optional[str] = None) -> dict:
    """Statistiques de la population d'entraînement du modèle livré, écrites avec leurs empreintes."""
    from ml import trainer

    population = population or model_population()
    stats = compute_reference_stats(trainer.reference_population(trainer.load_rows(dataset), population),
                                    hashlib.sha256(Path(dataset).read_bytes()).hexdigest(), population)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(out)
    return stats


def load_stats(path: Path = STATS_PATH) -> dict:
    try:
        stats = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise FeatureAnalysisError("STATS_UNAVAILABLE") from None
    _check_stats(stats)
    return stats


def _check_stats(stats: Mapping) -> None:
    if not isinstance(stats, Mapping) or stats.get("feature_schema_sha256") != feature_schema_sha256():
        raise FeatureAnalysisError("FEATURE_SCHEMA_MISMATCH")
    features = stats.get("features")
    if not isinstance(features, Mapping):
        raise FeatureAnalysisError("STATS_INCOMPLETE")
    for name in FEATURE_NAMES:
        ref = features.get(name)
        if not isinstance(ref, Mapping) or not all(isinstance(ref.get(k), (int, float)) for k in ("mean", "std")):
            raise FeatureAnalysisError("STATS_INCOMPLETE")
        if not math.isfinite(ref["mean"]) or not math.isfinite(ref["std"]) or ref["std"] < 0:
            raise FeatureAnalysisError("STATS_INCOMPLETE")


def level_for(z: Optional[float]) -> str:
    if z is None:
        return "NON_VARIANT"
    magnitude = abs(z)
    if magnitude > THRESHOLD_VERY_ATYPICAL + TOLERANCE:
        return "TRES_ATYPIQUE"
    if magnitude > THRESHOLD_ATYPICAL + TOLERANCE:
        return "ATYPIQUE"
    return "NORMAL"


def _fr(value: float) -> str:
    return f"{value:.2f}".replace(".", ",").replace("-", "−")


def _fr_value(value: float) -> str:
    return f"{value:.6g}".replace(".", ",").replace("-", "−")


def interpretation(feature: str, z: Optional[float], level: str, value: Optional[float] = None,
                   constant: Optional[float] = None) -> str:
    label = LABELS[feature]
    if level == "NON_VARIANT":
        if value is not None and constant is not None and value != constant:
            return (f"{label} : valeur {_fr_value(value)} différente de la valeur constante du jeu de référence "
                    f"({_fr_value(constant)}). Écart type de référence nul : aucune mesure en écarts types (z-score "
                    "non défini). Écart à vérifier dans son contexte ; ce n'est ni une erreur constatée ni une "
                    "obligation fiscale.")
        return (f"{label} : valeur égale à la valeur constante du jeu de référence ; écart type de référence nul, "
                "z-score non défini.")
    if level == "NORMAL":
        return f"{label} : dans la plage habituelle du jeu de référence (z = {_fr(z)})."
    direction = "supérieure" if z > 0 else "inférieure"
    strength = "nettement " if level == "TRES_ATYPIQUE" else ""
    return (f"{label} : valeur {strength}{direction} à celles du jeu de référence (z = {_fr(z)}). "
            "Écart statistique indicatif à vérifier dans son contexte commercial ; "
            "ce n'est ni une erreur constatée ni une obligation fiscale.")


def analyze_features(record: Optional[FeatureRecord], stats: Mapping) -> FeatureAnalysisResult:
    """z-score par feature, trié par |z| décroissant (features sans variance en dernier)."""
    _check_stats(stats)
    if record is None:
        raise FeatureAnalysisError("FEATURES_UNAVAILABLE")
    domain = (stats.get("domain") or {}).get("currency")
    if domain and record.currency != domain:
        raise FeatureAnalysisError("OUT_OF_DOMAIN_CURRENCY")
    items = []
    for name, value in zip(FEATURE_NAMES, record.to_vector()):
        ref = stats["features"][name]
        mean, std = float(ref["mean"]), float(ref["std"])
        z = None if std == 0 else (value - mean) / std
        level = level_for(z)
        differs = None if z is not None else value != mean
        items.append(FeatureAnalysisItem(name, value, mean, std, z, level, interpretation(name, z, level, value, mean),
                                         differs))
    items.sort(key=lambda i: (i.z_score is None, 0.0 if i.z_score is None else -abs(i.z_score)))
    return FeatureAnalysisResult(tuple(items), str(stats.get("dataset_sha256", "")), stats["feature_schema_sha256"],
                                 reference_population=stats.get("population"))


def main(argv: list[str]) -> int:
    stats = build_stats()
    print(json.dumps({k: stats[k] for k in ("features", "dataset_sha256")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
