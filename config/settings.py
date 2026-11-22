"""Configuration canonique d'EDI Validator (source unique : `config/defaults.yaml`).

`Settings` est immuable et validé à la construction : aucun état global mutable.
Les composants reçoivent explicitement l'instance à utiliser ; à défaut, ils
utilisent `DEFAULT_SETTINGS`, identique au contenu de `defaults.yaml`.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Mapping

DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"

X1_MASTER_FLAG = "xsd_advanced_enabled"
X1_SUB_FLAGS = (
    "xsd_consolidation_enabled",
    "xsd_details_enabled",
    "xsd_confidence_visible",
    "xsd_xml_snippet_enabled",
    "xsd_priority_enabled",
    "xsd_cascade_enabled",
)
X2_MASTER_FLAG = "xml_correction_enabled"
X2_APPLY_FLAG = "xml_correction_apply_enabled"
X2_BULK_FLAG = "xml_correction_bulk_apply_enabled"


class ConfigurationError(ValueError):
    """Configuration refusée au démarrage. `code` est stable, `key` nomme le réglage."""

    def __init__(self, code: str, key: str | None = None, detail: str | None = None) -> None:
        self.code = code
        self.key = key
        message = code if key is None else f"{code}: {key}"
        if detail:
            message = f"{message} ({detail})"
        super().__init__(message)


@dataclass(frozen=True)
class Settings:
    """Réglages validés. Tous les indicateurs fonctionnels sont désactivés par défaut."""

    xsd_advanced_enabled: bool = False
    xsd_consolidation_enabled: bool = False
    xsd_details_enabled: bool = False
    xsd_confidence_visible: bool = False
    xsd_xml_snippet_enabled: bool = False
    xsd_priority_enabled: bool = False
    xsd_cascade_enabled: bool = False
    xml_correction_enabled: bool = False
    xml_correction_apply_enabled: bool = False
    xml_correction_bulk_apply_enabled: bool = False
    xml_correction_retention_days: int = 7
    # R30 — section `analyse_ia` ajoutée au rapport (désactivée par défaut : sortie historique inchangée).
    ai_analysis_enabled: bool = False
    # R30 — taille maximale d'un fichier transmis à l'API (120 Mio, limite historique).
    max_upload_bytes: int = 125829120

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if f.type in ("bool", bool) and type(value) is not bool:
                raise ConfigurationError("CONFIG_TYPE_INVALID", f.name, "booléen attendu")
            if f.type in ("int", int) and (type(value) is not int or value < 0):
                raise ConfigurationError("CONFIG_TYPE_INVALID", f.name, "entier positif ou nul attendu")
        if not self.xsd_advanced_enabled:
            for key in X1_SUB_FLAGS:
                if getattr(self, key):
                    raise ConfigurationError("CONFIG_SUBFLAG_REQUIRES_MASTER", key, X1_MASTER_FLAG)
        if self.xml_correction_apply_enabled and not self.xml_correction_enabled:
            raise ConfigurationError("CONFIG_SUBFLAG_REQUIRES_MASTER", X2_APPLY_FLAG, X2_MASTER_FLAG)
        if self.xml_correction_bulk_apply_enabled and not self.xml_correction_apply_enabled:
            raise ConfigurationError("CONFIG_SUBFLAG_REQUIRES_MASTER", X2_BULK_FLAG, X2_APPLY_FLAG)
        if self.max_upload_bytes < 1:
            raise ConfigurationError("CONFIG_TYPE_INVALID", "max_upload_bytes", "entier strictement positif attendu")

    # Vues dérivées : un sous-indicateur n'a d'effet que si l'indicateur principal
    # est actif (garanti par la validation ci-dessus).
    @property
    def x1_active(self) -> bool:
        return self.xsd_advanced_enabled


def _known_keys() -> frozenset[str]:
    return frozenset(f.name for f in fields(Settings))


def settings_from_mapping(values: Mapping[str, Any]) -> Settings:
    """Construit des réglages validés ; toute clé inconnue est refusée."""
    if not isinstance(values, Mapping):
        raise ConfigurationError("CONFIG_FORMAT_INVALID", None, "dictionnaire attendu")
    unknown = sorted(set(values) - _known_keys())
    if unknown:
        raise ConfigurationError("CONFIG_KEY_UNKNOWN", unknown[0])
    return Settings(**dict(values))


def load_settings(path: Path | None = None, overrides: Mapping[str, Any] | None = None) -> Settings:
    """Charge `defaults.yaml` (ou `path`), applique `overrides`, puis valide.

    Le fichier est lu avec `yaml.safe_load` : aucune construction d'objet Python.
    """
    import yaml  # dépendance déclarée dans requirements.txt

    source = DEFAULTS_PATH if path is None else Path(path)
    try:
        raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigurationError("CONFIG_FILE_UNREADABLE", source.name, type(exc).__name__) from None
    except yaml.YAMLError:
        raise ConfigurationError("CONFIG_FORMAT_INVALID", source.name, "YAML illisible") from None
    values: dict[str, Any] = dict(raw or {}) if isinstance(raw, Mapping) or raw is None else raw
    if not isinstance(values, dict):
        raise ConfigurationError("CONFIG_FORMAT_INVALID", source.name, "dictionnaire attendu")
    if overrides:
        values.update(overrides)
    return settings_from_mapping(values)


DEFAULT_SETTINGS = Settings()
