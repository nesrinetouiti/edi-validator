"""R23 — objets de persistance (distincts des modèles métier de `models/`)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

RELATION_ORIGINAL = "ORIGINAL"
RELATION_CORRECTION_CANDIDATE = "CORRECTION_CANDIDATE"

# Catégories de différences de la comparaison (Guide §6.3, ComparisonResponse).
DIFF_CATEGORIES = ("PROFILE", "STATUS", "ERROR", "AMOUNT", "TAX", "AI", "METADATA")


@dataclass(frozen=True)
class SavedValidation:
    validation_id: str
    report_id: str
    report_sha256: str
    family_id: str


@dataclass(frozen=True)
class InvoiceSummary:
    report_id: str
    validation_id: str
    facture_id: Optional[str]
    created_at: str
    profile_id: Optional[str]
    document_type: Optional[str]
    processing_status: Optional[str]
    compliance_status: Optional[str]
    statut: Optional[str]
    code_statut: Optional[int]
    relation: str
    parent_validation_id: Optional[str]

    def to_public_dict(self) -> dict:
        return {
            "report_id": self.report_id, "validation_id": self.validation_id,
            "facture_id": self.facture_id, "date": self.created_at,
            "profile_id": self.profile_id, "document_type": self.document_type,
            "processing_status": self.processing_status, "compliance_status": self.compliance_status,
            "statut": self.statut, "code_statut": self.code_statut,
            "relation": self.relation, "parent_validation_id": self.parent_validation_id,
        }


@dataclass(frozen=True)
class Page:
    items: tuple[InvoiceSummary, ...]
    page: int
    size: int
    total: int

    @property
    def pages(self) -> int:
        return (self.total + self.size - 1) // self.size if self.total else 0

    def to_public_dict(self) -> dict:
        return {"items": [i.to_public_dict() for i in self.items], "page": self.page,
                "size": self.size, "total": self.total, "pages": self.pages}


@dataclass(frozen=True)
class Difference:
    path: str
    left_value: Any
    right_value: Any
    category: str

    def to_public_dict(self) -> dict:
        return {"path": self.path, "left_value": self.left_value,
                "right_value": self.right_value, "category": self.category}


@dataclass(frozen=True)
class ComparisonResult:
    left_report_id: str
    right_report_id: str
    differences: tuple[Difference, ...]
    excluded_paths: tuple[str, ...] = field(default=())

    @property
    def equal(self) -> bool:
        return not self.differences

    @property
    def summary(self) -> dict:
        counts = {c: 0 for c in DIFF_CATEGORIES}
        for d in self.differences:
            counts[d.category] += 1
        return {"total": len(self.differences), "by_category": counts,
                "excluded_volatile_paths": list(self.excluded_paths)}

    def to_public_dict(self) -> dict:
        return {"left_report_id": self.left_report_id, "right_report_id": self.right_report_id,
                "equal": self.equal, "differences": [d.to_public_dict() for d in self.differences],
                "summary": self.summary}
