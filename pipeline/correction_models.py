"""X2 — types canoniques de la correction assistée (Guide §6.1, §6.2, X2-D.1).

Définitions uniques : aucune redéfinition concurrente ailleurs. Les sérialiseurs
publics exposent exactement les clés du contrat ; `schema_ref`, préconditions,
dépendances et conflits restent internes ; aucune clé `profil` ni `schema_used`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

SNIPPET_NOTE = "Extrait indicatif, à adapter selon les données réelles de la facture."


class CorrectionType(str, Enum):
    MOVE_TAG = "MOVE_TAG"
    ADD_TAG = "ADD_TAG"
    REMOVE_TAG = "REMOVE_TAG"
    REORDER_BLOCK = "REORDER_BLOCK"
    ROOT_STRUCTURE_HINT = "ROOT_STRUCTURE_HINT"
    FALLBACK_MANUAL_REVIEW = "FALLBACK_MANUAL_REVIEW"


class CorrectionConfidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    FALLBACK = "FALLBACK"

    @property
    def public(self) -> str:
        return _PUBLIC_CONFIDENCE[self]


_PUBLIC_CONFIDENCE = {
    CorrectionConfidence.HIGH: "haute",
    CorrectionConfidence.MEDIUM: "moyenne",
    CorrectionConfidence.LOW: "faible",
    CorrectionConfidence.FALLBACK: "fallback",
}

# Liste blanche initiale des blocs réordonnables (X2-D.2) ; elle ne prouve pas à
# elle seule qu'un ordre est connu : le schéma exécuté du profil doit le donner.
REORDER_BLOCK_WHITELIST = (
    "cac:Party", "cac:LegalMonetaryTotal", "cac:TaxTotal", "cac:InvoiceLine",
    "cac:PostalAddress", "cac:PaymentMeans", "cac:AllowanceCharge",
)

REVALIDATED = "REVALIDATED"
REVALIDATION_FAILED = "REVALIDATION_FAILED"
MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"
REVALIDATION_STATUSES = (REVALIDATED, REVALIDATION_FAILED, MANUAL_REVIEW_REQUIRED)

PROPOSAL_PUBLIC_KEYS = (
    "id", "type", "profile_id", "document_type", "syntax", "xsd_used", "ruleset_used", "confiance",
    "message", "chemin", "balise_trouvee", "balise_attendue", "extrait_xml", "note", "destructive",
    "auto_applicable",
)
APPLIED_PUBLIC_KEYS = (
    "id", "type", "confiance", "date_correction", "profile_id", "document_type", "syntax", "xsd_used",
    "balise_cible", "from", "to", "fichier_original", "fichier_corrige", "source_sha256",
    "output_sha256", "revalidation_report_ref", "revalidation_status",
)


@dataclass(frozen=True)
class CorrectionPrecondition:
    source_sha256: str
    profile_id: str
    document_type: str
    syntax: str
    xsd_used: Optional[str] = None
    parent_path: Optional[str] = None
    expected_node_fingerprint: Optional[str] = None


@dataclass(frozen=True)
class CorrectionProposal:
    correction_id: str
    type: CorrectionType
    confidence: CorrectionConfidence
    profile_id: str
    document_type: str
    syntax: str
    schema_ref: Optional[str]
    xsd_used: Optional[str]
    ruleset_used: tuple
    path: str
    found: Optional[str]
    expected: Optional[str]
    message: str
    snippet: Optional[str]
    preconditions: tuple
    note: Optional[str] = None
    depends_on: tuple = ()
    conflicts_with: tuple = ()
    destructive: bool = False
    auto_applicable: bool = False
    # Données internes d'application (jamais publiées) : nouvel ordre des enfants
    # (REORDER_BLOCK, MOVE_TAG) ou balise à retirer (REMOVE_TAG).
    target_order: tuple = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.type, CorrectionType) or not isinstance(self.confidence, CorrectionConfidence):
            raise ValueError("CORRECTION_ENUM_INVALID")
        if not isinstance(self.ruleset_used, tuple) or not isinstance(self.preconditions, tuple):
            raise ValueError("CORRECTION_TUPLES_REQUIRED")
        expected_note = SNIPPET_NOTE if self.snippet is not None else None
        if self.note != expected_note:
            raise ValueError("CORRECTION_NOTE_MISMATCH")
        if self.type is CorrectionType.REMOVE_TAG and not self.destructive:
            raise ValueError("REMOVE_TAG_IS_DESTRUCTIVE")
        if self.auto_applicable and self.type in (CorrectionType.ADD_TAG, CorrectionType.ROOT_STRUCTURE_HINT,
                                                  CorrectionType.FALLBACK_MANUAL_REVIEW):
            raise ValueError("SUGGESTION_ONLY_TYPE")

    @property
    def bulk_eligible(self) -> bool:
        """Applicable par « Appliquer toutes les corrections sûres » : haute confiance,
        non destructive, sans dépendance ni conflit, valeur entièrement déterminée."""
        return (self.auto_applicable and self.confidence is CorrectionConfidence.HIGH
                and not self.destructive and not self.depends_on and not self.conflicts_with
                and self.type in (CorrectionType.MOVE_TAG, CorrectionType.REORDER_BLOCK))

    def to_public_dict(self) -> dict:
        return {
            "id": self.correction_id, "type": self.type.value, "profile_id": self.profile_id,
            "document_type": self.document_type, "syntax": self.syntax, "xsd_used": self.xsd_used,
            "ruleset_used": list(self.ruleset_used), "confiance": self.confidence.public,
            "message": self.message, "chemin": self.path, "balise_trouvee": self.found,
            "balise_attendue": self.expected, "extrait_xml": self.snippet, "note": self.note,
            "destructive": self.destructive, "auto_applicable": self.auto_applicable,
        }


@dataclass(frozen=True)
class AppliedCorrection:
    correction_id: str
    type: CorrectionType
    confidence: CorrectionConfidence
    profile_id: str
    document_type: str
    syntax: str
    xsd_used: Optional[str]
    target: str
    from_value: Optional[str]
    to_value: Optional[str]
    original_ref: str
    applied_at: str
    source_sha256: str
    output_sha256: str
    output_ref: str
    revalidation_report_ref: Optional[str]
    revalidation_status: str

    def __post_init__(self) -> None:
        for ref in (self.original_ref, self.output_ref, self.revalidation_report_ref):
            if ref is not None and (ref.startswith(("/", "\\")) or ":" in ref or ".." in ref.replace("\\", "/").split("/")):
                raise ValueError("CORRECTION_REFERENCE_NOT_PORTABLE")
        if self.revalidation_status not in REVALIDATION_STATUSES:
            raise ValueError("REVALIDATION_STATUS_INVALID")

    def to_public_dict(self) -> dict:
        return {
            "id": self.correction_id, "type": self.type.value, "confiance": self.confidence.public,
            "date_correction": self.applied_at, "profile_id": self.profile_id,
            "document_type": self.document_type, "syntax": self.syntax, "xsd_used": self.xsd_used,
            "balise_cible": self.target, "from": self.from_value, "to": self.to_value,
            "fichier_original": self.original_ref, "fichier_corrige": self.output_ref,
            "source_sha256": self.source_sha256, "output_sha256": self.output_sha256,
            "revalidation_report_ref": self.revalidation_report_ref,
            "revalidation_status": self.revalidation_status,
        }
