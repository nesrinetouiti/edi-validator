"""Contrat de données R24 (Guide §6.1, §6.4) : features et provenance.

Schéma courant `edi-features-v2` (avenant opérationnel du 21/11/2026, LOCAL_ONLY) : les cinq
features historiques du schéma `edi-features-v1`, dans leur ordre, puis deux features ajoutées
(`ecart_tva_ventilations_ht`, `nb_ventilations_tva`). Le schéma v1 reste décrit et haché à
l'identique (`historical_feature_schema`). `ecart_tva_ventilations_ht` est un écart exact, sans
arrondi ; `≠ 0` coïncide avec une violation de BR-CO-14 seulement si le document porte un seul total
de TVA dans sa devise et des ventilations dans cette devise, au plus au centime (BR-CO-14 compare la
somme arrondie au centime). Le libellé d'unité « négation de BR-CO-14 si ≠ 0 » de `FEATURE_UNITS`
est figé avec l'empreinte du schéma v2 et doit être lu sous ces conditions. Cette feature reproduit
une règle métier et ne doit jamais être présentée comme une découverte autonome du modèle.

Les valeurs métier restent en `Decimal` ; la conversion en `float` n'a lieu qu'à
la frontière du modèle (`FeatureRecord.to_vector`), avec contrôle des valeurs
finies, de l'ordre et de la version du schéma. Les métadonnées de provenance
ne font jamais partie du vecteur.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

# Ordre contractuel (ne jamais changer sans nouvelle version).
HISTORICAL_FEATURE_NAMES = ("total_ht", "total_tva", "taux_tva", "ratio_tva_ht", "nb_lignes")
HISTORICAL_FEATURE_SCHEMA_VERSION = "edi-features-v1"
EXTENSION_FEATURE_NAMES = ("ecart_tva_ventilations_ht", "nb_ventilations_tva")
FEATURE_NAMES = HISTORICAL_FEATURE_NAMES + EXTENSION_FEATURE_NAMES
FEATURE_SCHEMA_VERSION = "edi-features-v2"
HISTORICAL_FEATURE_UNITS = {
    "total_ht": "montant dans la devise du document (BT-109)",
    "total_tva": "montant dans la devise du document (BT-110)",
    "taux_tva": "pourcentage (BT-119 de la ventilation de plus grande base taxable)",
    "ratio_tva_ht": "rapport sans unité total_tva / total_ht",
    "nb_lignes": "nombre de lignes de document",
}
FEATURE_UNITS = {
    **HISTORICAL_FEATURE_UNITS,
    "ecart_tva_ventilations_ht": "rapport sans unité (BT-110 − Σ BT-117) / BT-109 (négation de BR-CO-14 si ≠ 0)",
    "nb_ventilations_tva": "nombre de ventilations de TVA distinctes (BT-118, BT-119)",
}
# Ensembles de features qu'un modèle peut déclarer dans son manifeste.
FEATURE_SETS = {"historiques_5": HISTORICAL_FEATURE_NAMES, "etendues_7": FEATURE_NAMES}
# Politique BT-119 multi-taux retenue (décision groupée du 21/11/2026, avenant §4).
RATE_POLICY = "LARGEST_TAXABLE_BASE_THEN_HIGHEST_RATE"


def feature_schema() -> dict:
    return {"version": FEATURE_SCHEMA_VERSION, "features": list(FEATURE_NAMES),
            "units": dict(FEATURE_UNITS), "rate_policy": RATE_POLICY, "dtype": "float64"}


def historical_feature_schema() -> dict:
    """Schéma v1, tel qu'il a été figé et haché pour les modèles v1 à v4."""
    return {"version": HISTORICAL_FEATURE_SCHEMA_VERSION, "features": list(HISTORICAL_FEATURE_NAMES),
            "units": dict(HISTORICAL_FEATURE_UNITS), "rate_policy": RATE_POLICY, "dtype": "float64"}


def _schema_sha256(schema: dict) -> str:
    body = json.dumps(schema, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def feature_schema_sha256() -> str:
    return _schema_sha256(feature_schema())


def historical_feature_schema_sha256() -> str:
    return _schema_sha256(historical_feature_schema())


class FeatureExtractionError(ValueError):
    """Extraction impossible pour ce document : l'IA est indisponible pour lui ; le
    résultat déterministe reste intact. `reason` est un code stable."""

    def __init__(self, reason: str, feature: Optional[str] = None) -> None:
        self.reason = reason
        self.feature = feature
        super().__init__(reason if feature is None else f"{reason}: {feature}")


@dataclass(frozen=True)
class FeatureRecord:
    """Un enregistrement par document logique : sept features (schéma v2) + provenance séparée."""

    total_ht: Decimal
    total_tva: Decimal
    taux_tva: Decimal
    ratio_tva_ht: Decimal
    nb_lignes: int
    ecart_tva_ventilations_ht: Decimal
    nb_ventilations_tva: int
    container_format: str
    syntax: str
    document_type: str
    profile_id: Optional[str]
    source_document_sha256: str
    currency: Optional[str] = None
    feature_schema_version: str = FEATURE_SCHEMA_VERSION
    provenance: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in FEATURE_NAMES[:4] + ("ecart_tva_ventilations_ht",):
            if not isinstance(getattr(self, name), Decimal):
                raise TypeError(f"{name}: Decimal attendu")
        if type(self.nb_lignes) is not int or self.nb_lignes < 0:
            raise TypeError("nb_lignes: entier positif ou nul attendu")
        if type(self.nb_ventilations_tva) is not int or self.nb_ventilations_tva < 1:
            raise TypeError("nb_ventilations_tva: entier au moins égal à 1 attendu")
        if self.feature_schema_version != FEATURE_SCHEMA_VERSION:
            raise FeatureExtractionError("FEATURE_SCHEMA_MISMATCH")

    def values(self, names: tuple = FEATURE_NAMES) -> tuple:
        if any(name not in FEATURE_NAMES for name in names):
            raise FeatureExtractionError("FEATURE_SCHEMA_MISMATCH")
        return tuple(getattr(self, name) for name in names)

    def to_vector(self, names: tuple = FEATURE_NAMES) -> tuple[float, ...]:
        """Frontière ML : conversion contrôlée en float64, valeurs finies uniquement, dans l'ordre
        de `names` (ensemble déclaré par le manifeste du modèle)."""
        vector = tuple(float(v) for v in self.values(names))
        if not all(math.isfinite(v) for v in vector):
            raise FeatureExtractionError("FEATURE_NOT_FINITE")
        return vector

    def to_public_dict(self) -> dict:
        return {
            **{name: (str(v) if isinstance(v, Decimal) else v) for name, v in zip(FEATURE_NAMES, self.values())},
            "container_format": self.container_format, "syntax": self.syntax,
            "document_type": self.document_type, "profile_id": self.profile_id,
            "source_document_sha256": self.source_document_sha256, "currency": self.currency,
            "feature_schema_version": self.feature_schema_version,
        }
