"""Explications SHAP du Random Forest livré (extension autorisée le 22/11/2026, en complément du z-score R27).

Sortie expliquée : p_anomalie(x), sortie `predict_proba` de la classe 1 du modèle livré (celui qui produit le score),
jamais un autre modèle. Mode **interventionnel** : la fonction de valeur d'une coalition S est
v(S) = moyenne sur le fond b de p_anomalie(x_S, b_¬S), avec un fond fixe de 300 documents tirés du développement
(population d'entraînement autorisée du classifieur), stratifié par profil et étiquette, empreinté au manifeste.

Calcul : valeurs de Shapley **exactes** de cette fonction de valeur, par énumération des 2^7 = 128 coalitions
(une seule prédiction groupée du modèle). Aucune redistribution de résidu : l'additivité est contrôlée a posteriori
et une explication qui ne la vérifie pas est déclarée indisponible. Correction vérifiée contre une référence
indépendante (formule des permutations sur les 7! ordres, v(S) évalué coalition par coalition), des cas analytiques
(modèle linéaire : φ_j = w_j (x_j − E[b_j]) ; produit x0·x1) et `shap.ExactExplainer` (même modèle, même classe,
même fond), avec qui l'accord est de l'ordre de 1e-16 dès que l'optimisation des entrées « invariantes » de shap
compare à égalité exacte.

Taille du fond : 300 documents ; mesurée sur des documents non vus à l'entraînement, elle réduit l'écart entre
fonds tirés avec trois graines de 0,013 (100 lignes) à 0,004 sur les importances moyennes, pour 0,23 s par document.

Écarts numériques mesurés avec `shap` 0.54.1 (22/11/2026, 60 documents du développement, fond de 100 lignes) :
* `ExactExplainer` : jusqu'à 4,1e-4 sur 28 documents. Cause établie : le masqueur tabulaire déclare invariante une
  valeur `np.isclose` (tolérance relative 1e-5) à celle du fond et réutilise alors une sortie antérieure, alors que
  le Random Forest sépare des valeurs aussi proches (par exemple un rapport TVA / hors TVA de 0,2000004 contre
  0,2000001) ; avec une égalité exacte, écart maximal 3,3e-16 sur les 60 documents.
* `TreeExplainer` (Tree SHAP interventionnel) : jusqu'à 9,4e-4 et additivité violée d'un vote d'arbre. Établi :
  la violation d'additivité n'apparaît qu'en présence d'égalités exactes entre une valeur (convertie en float32,
  comme le fait scikit-learn) et un seuil de séparation (5 392 documents sur 6 600 en comportent) ; sans égalité,
  additivité à 2e-8. Non établi : un écart résiduel jusqu'à 1e-3 subsiste sans égalité ; sa cause n'est pas
  démontrée. Tree SHAP n'est donc pas retenu comme référence numérique ; il reste un contrôle croisé
  (`library_tree_shap`).

Score centré : s(x) = τ − p_anomalie(x) ; ses contributions sont −φ_j et sa valeur de référence τ − E_b[p]. Le
mode interventionnel rompt les dépendances (montants, rapport et taux sont fortement liés) : les coalitions évaluent
des documents hybrides parfois incohérents. Les contributions expliquent le modèle sous ces hypothèses ; elles ne
démontrent aucune causalité métier et ne remplacent pas les règles. Une explication indisponible ne modifie ni le
score ni les résultats déterministes.
"""
from __future__ import annotations

import csv
import hashlib
import io
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np

from ml.models import FEATURE_NAMES, FeatureRecord

ROOT = Path(__file__).resolve().parent.parent
BACKGROUND_FILE = "shap_background.csv"
BACKGROUND_ROWS = 300
BACKGROUND_SEED = 42
BACKGROUND_POPULATION = ("développement étiqueté (train + validation, EUR, synthétique), population d'entraînement "
                         "du classifieur ; tirage stratifié par profil et étiquette, allocation proportionnelle")
METHOD = "shapley_interventionnel_exact"
OUTPUT = "p_anomalie"
ADDITIVITY_TOLERANCE = 1e-9

SHAP_NOT_APPLICABLE = "SHAP_NOT_APPLICABLE_FOR_METHOD"
SHAP_BACKGROUND_MISSING = "SHAP_BACKGROUND_MISSING"
SHAP_BACKGROUND_CORRUPT = "SHAP_BACKGROUND_CORRUPT"
SHAP_ADDITIVITY_FAILED = "SHAP_ADDITIVITY_FAILED"
SHAP_COMPUTATION_ERROR = "SHAP_COMPUTATION_ERROR"
FEATURES_UNAVAILABLE = "FEATURES_UNAVAILABLE"
OUT_OF_DOMAIN = "OUT_OF_DOMAIN_CURRENCY"
LIMITS = ("Contributions SHAP interventionnelles du modèle livré par rapport à un fond de 300 documents synthétiques "
          "du développement : elles décrivent comment le modèle a produit sa sortie, pas la cause métier d'une "
          "anomalie ; montants, rapport TVA / hors TVA et taux sont dépendants, et une contribution élevée de l'écart "
          "de ventilation ne prouve pas à elle seule une violation de BR-CO-14, qui relève du contrôle déterministe.")


@dataclass(frozen=True)
class ShapContribution:
    feature: str
    value: float
    contribution_probability: float   # φ_j, unité : p_anomalie
    contribution_score: float         # −φ_j, unité : score centré τ − p_anomalie

    def to_public_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass(frozen=True)
class ShapExplanation:
    available: bool
    method: Optional[str] = None
    output: Optional[str] = None
    base_value: Optional[float] = None          # E_b[p_anomalie]
    model_output: Optional[float] = None        # p_anomalie(x)
    probability_threshold: Optional[float] = None  # τ
    score: Optional[float] = None               # τ − p_anomalie(x)
    contributions: tuple = field(default_factory=tuple)
    additivity_error: Optional[float] = None
    background_sha256: Optional[str] = None
    model_version: Optional[str] = None
    reason: Optional[str] = None
    limits: str = LIMITS

    def __post_init__(self) -> None:
        if self.available:
            if self.reason is not None or not self.contributions or self.model_output is None:
                raise ValueError("SHAP_AVAILABLE_INCOMPLETE")
        elif self.contributions or self.model_output is not None or not self.reason:
            raise ValueError("SHAP_UNAVAILABLE_HAS_VALUES")

    @classmethod
    def unavailable(cls, reason: str, model_version: Optional[str] = None) -> "ShapExplanation":
        return cls(False, METHOD, OUTPUT, model_version=model_version, reason=reason)

    def to_public_dict(self) -> dict:
        out = {k: v for k, v in self.__dict__.items() if k != "contributions"}
        out["contributions"] = [c.to_public_dict() for c in self.contributions]
        out["status"] = "indicatif"
        return out


# ---------------------------------------------------------------------------
# Fond (background) : construction déterministe et contrôle d'empreinte
# ---------------------------------------------------------------------------

def _proportional_allocation(counts: dict, total: int) -> dict:
    """Plus forts restes : allocation entière proportionnelle, au moins 1 par strate non vide si possible."""
    n = sum(counts.values())
    raw = {k: total * v / n for k, v in counts.items()}
    alloc = {k: int(math.floor(x)) for k, x in raw.items()}
    for k in sorted(counts, key=lambda k: (-(raw[k] - alloc[k]), k))[: total - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


def background_rows(dataset_rows, rows: int = BACKGROUND_ROWS, seed: int = BACKGROUND_SEED) -> list:
    from ml import trainer as T

    dev = T.development_rows(dataset_rows)
    strata: dict = {}
    for r in dev:
        strata.setdefault((r["profile_id"], r["label_anomalie"]), []).append(r)
    alloc = _proportional_allocation({k: len(v) for k, v in strata.items()}, rows)
    rng = np.random.default_rng(seed)
    chosen = []
    for key in sorted(strata):
        members = sorted(strata[key], key=lambda r: r["doc_id"])
        idx = rng.choice(len(members), size=alloc[key], replace=False) if alloc[key] else []
        chosen.extend(members[i] for i in sorted(idx))
    return sorted(chosen, key=lambda r: r["doc_id"])


def background_text(chosen) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("doc_id", "profile_id", "label_anomalie") + FEATURE_NAMES)
    for r in chosen:
        writer.writerow([r["doc_id"], r["profile_id"], r["label_anomalie"]] + [r[n] for n in FEATURE_NAMES])
    return buffer.getvalue()


def build_background(dataset: Path, out: Path) -> dict:
    from ml import trainer as T

    text = background_text(background_rows(T.load_rows(dataset)))
    T._atomic_write_text(Path(out), text)
    return {"sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "rows": BACKGROUND_ROWS,
            "seed": BACKGROUND_SEED, "population": BACKGROUND_POPULATION}


def load_background(path: Path, expected_sha256: str) -> np.ndarray:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(SHAP_BACKGROUND_MISSING)
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError(SHAP_BACKGROUND_CORRUPT)
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    matrix = np.array([[float(r[n]) for n in FEATURE_NAMES] for r in rows], dtype=np.float64)
    if matrix.shape != (BACKGROUND_ROWS, len(FEATURE_NAMES)) or not np.isfinite(matrix).all():
        raise ValueError(SHAP_BACKGROUND_CORRUPT)
    return matrix


# ---------------------------------------------------------------------------
# Valeurs de Shapley interventionnelles exactes
# ---------------------------------------------------------------------------

_COALITIONS = np.array([[(c >> j) & 1 for j in range(len(FEATURE_NAMES))] for c in range(2 ** len(FEATURE_NAMES))],
                       dtype=bool)


def _weights(d: int) -> np.ndarray:
    return np.array([math.factorial(s) * math.factorial(d - s - 1) / math.factorial(d) for s in range(d)])


def exact_interventional_shap(predict, x: np.ndarray, background: np.ndarray) -> tuple:
    """φ (d,), valeur de référence E_b[f(b)] et f(x) pour `predict` : matrice (n, d) -> sortie (n,)."""
    d = background.shape[1]
    if x.shape != (d,) or d != _COALITIONS.shape[1]:
        raise ValueError("SHAP_DIMENSION")
    hybrids = np.repeat(background[None, :, :], len(_COALITIONS), axis=0)
    mask = np.repeat(_COALITIONS[:, None, :], len(background), axis=1)
    hybrids = np.where(mask, x[None, None, :], hybrids)
    v = np.asarray(predict(hybrids.reshape(-1, d)), dtype=np.float64).reshape(len(_COALITIONS), len(background))
    v = v.mean(axis=1)
    weights = _weights(d)
    sizes = _COALITIONS.sum(axis=1)
    phi = np.zeros(d)
    for j in range(d):
        without = np.flatnonzero(~_COALITIONS[:, j])
        phi[j] = float(np.sum(weights[sizes[without]] * (v[without | (1 << j)] - v[without])))
    return phi, float(v[0]), float(v[-1])


def exact_explainer_reference(predict, background: np.ndarray, X: np.ndarray, exact_invariants: bool = True):
    """Référence `shap.ExactExplainer` (même fonction, même fond) ; `exact_invariants` remplace, le temps de
    l'appel, le test `np.isclose` du masqueur par une égalité exacte (cause établie des écarts)."""
    import shap
    from shap.maskers import _tabular

    original = _tabular.Tabular.invariants
    if exact_invariants:
        _tabular.Tabular.invariants = lambda self, x: x == self.data
    try:
        result = shap.ExactExplainer(predict, shap.maskers.Independent(background, max_samples=len(background)))(
            X, silent=True)
    finally:
        _tabular.Tabular.invariants = original
    return np.asarray(result.values), np.asarray(result.base_values)


def library_tree_shap(model, background: np.ndarray, X: np.ndarray, mode: str = "interventional") -> tuple:
    """Contrôle croisé par la bibliothèque `shap` (Tree SHAP) : (valeurs (n, d) classe 1, valeur de référence)."""
    import shap

    if mode == "interventional":
        # Masqueur explicite : sans lui, shap sous-échantillonne silencieusement le fond à 100 lignes.
        masker = shap.maskers.Independent(background, max_samples=len(background))
        explainer = shap.TreeExplainer(model, data=masker, feature_perturbation="interventional",
                                       model_output="probability")
    else:
        explainer = shap.TreeExplainer(model, feature_perturbation="tree_path_dependent")
    values = np.asarray(explainer.shap_values(X, check_additivity=False))
    values = values[..., 1] if values.ndim == 3 else values
    return values, float(np.atleast_1d(explainer.expected_value)[1])


# ---------------------------------------------------------------------------
# Explicateur lié au détecteur livré
# ---------------------------------------------------------------------------

class ShapExplainer:
    """Explique les sorties du modèle effectivement chargé par `AnomalyDetector`."""

    def __init__(self, detector, background: np.ndarray, background_sha256: str) -> None:
        self.detector = detector
        self.background = background
        self.background_sha256 = background_sha256
        self.tau = -float(detector.raw_threshold)

    @classmethod
    def load(cls, detector, artifacts_dir: Optional[Path] = None) -> "ShapExplainer | str":
        from ml.detector import DEFAULT_ARTIFACTS_DIR

        if isinstance(detector, str) or getattr(detector, "method", None) != "random_forest":
            return SHAP_NOT_APPLICABLE
        info = detector.manifest.get("shap") or {}
        if info.get("method") != METHOD or info.get("output") != OUTPUT or not info.get("background_sha256"):
            return SHAP_BACKGROUND_MISSING
        name = info.get("background_file")
        if not isinstance(name, str) or Path(name).name != name:
            return SHAP_BACKGROUND_CORRUPT
        try:
            background = load_background(Path(artifacts_dir or DEFAULT_ARTIFACTS_DIR) / name, info["background_sha256"])
        except FileNotFoundError:
            return SHAP_BACKGROUND_MISSING
        except (ValueError, KeyError, UnicodeDecodeError):
            return SHAP_BACKGROUND_CORRUPT
        return cls(detector, background, info["background_sha256"])

    def explain(self, record: Optional[FeatureRecord]) -> ShapExplanation:
        version = self.detector.model_version
        if record is None:
            return ShapExplanation.unavailable(FEATURES_UNAVAILABLE, version)
        if self.detector.domain_currency and record.currency != self.detector.domain_currency:
            return ShapExplanation.unavailable(OUT_OF_DOMAIN, version)
        try:
            x = np.array(record.to_vector(self.detector.feature_names), dtype=np.float64)
            phi, base, fx = exact_interventional_shap(self.detector.anomaly_probability, x, self.background)
            p = float(self.detector.anomaly_probability(x[None, :])[0])
        except Exception:
            return ShapExplanation.unavailable(SHAP_COMPUTATION_ERROR, version)
        error = abs(base + float(phi.sum()) - p)
        if not (math.isfinite(error) and error <= ADDITIVITY_TOLERANCE and abs(fx - p) <= ADDITIVITY_TOLERANCE):
            return ShapExplanation.unavailable(SHAP_ADDITIVITY_FAILED, version)
        items = sorted((ShapContribution(n, float(v), float(c), float(-c))
                        for n, v, c in zip(self.detector.feature_names, x, phi)),
                       key=lambda c: (-abs(c.contribution_probability), self.detector.feature_names.index(c.feature)))
        return ShapExplanation(True, METHOD, OUTPUT, base, p, self.tau, self.tau - p, tuple(items), float(error),
                               self.background_sha256, version, None)


def global_importance(detector, background: np.ndarray, X: np.ndarray) -> dict:
    """Moyenne des |φ| sur les lignes de X (synthèse globale)."""
    values = np.array([exact_interventional_shap(detector.anomaly_probability, x, background)[0] for x in X])
    return {"features": list(detector.feature_names), "mean_abs": np.abs(values).mean(axis=0).tolist(),
            "mean": values.mean(axis=0).tolist(), "n": int(len(X)), "_values": values}


def explain_with(explainer: Any, record: Optional[FeatureRecord]) -> ShapExplanation:
    """Frontière d'orchestration : explicateur absent ou indisponible → explication indisponible typée."""
    if isinstance(explainer, str):
        return ShapExplanation.unavailable(explainer)
    if explainer is None:
        return ShapExplanation.unavailable(SHAP_BACKGROUND_MISSING)
    return explainer.explain(record)
