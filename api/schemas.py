"""R30 — DTO de l'API V1 (Guide §6.3). Les rapports sont transportés sans perte :
les champs legacy, multiprofils, X1, X2 et IA connus sont déclarés, et tout champ
additif non listé est conservé (`extra="allow"`), jamais filtré silencieusement."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class CanonicalReportResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    facture_id: Optional[str] = None
    date_validation: str
    document_type: Optional[str] = None
    format_detecte: Optional[str] = None
    xsd_used: Optional[str] = None
    profil: Optional[str] = None
    statut: str
    code_statut: int
    nb_erreurs: int
    erreurs: list[dict[str, Any]]
    score_anomalie: Optional[float] = None
    interpretation_anomalie: Optional[str] = None
    sources_validation: dict[str, Any] = Field(default_factory=dict)
    container_format: Optional[str] = None
    syntax: Optional[str] = None
    syntax_version: Optional[str] = None
    profile_id: Optional[str] = None
    profile_status: Optional[str] = None
    max_validation_level: Optional[str] = None
    validation_level: Optional[str] = None
    xsd_status: Optional[str] = None
    ruleset_used: list[str] = Field(default_factory=list)
    processing_status: Optional[str] = None
    compliance_status: Optional[str] = None
    portee_validation: Optional[dict[str, Any]] = None
    cascade_xsd: Optional[dict[str, Any]] = None
    corrections_proposees: Optional[list[dict[str, Any]]] = None
    corrections_appliquees: Optional[list[dict[str, Any]]] = None
    xml_corrige_disponible: Optional[bool] = None
    fichier_corrige: Optional[str] = None
    correction_run_id: Optional[str] = None
    original_sha256: Optional[str] = None
    corrected_sha256: Optional[str] = None
    analyse_ia: Optional[dict[str, Any]] = None


class ValidationResponse(BaseModel):
    result_type: Literal["EDI_REPORT"] = "EDI_REPORT"
    report_id: str
    correlation_id: str
    edi_report: CanonicalReportResponse


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    correlation_id: str
    details: Optional[dict[str, Any]] = None


class InvoiceSummary(BaseModel):
    report_id: str
    validation_id: str
    facture_id: Optional[str]
    date: str
    profile_id: Optional[str]
    document_type: Optional[str]
    processing_status: Optional[str]
    compliance_status: Optional[str]
    statut: Optional[str]
    code_statut: Optional[int]
    relation: str
    parent_validation_id: Optional[str]


class InvoiceListResponse(BaseModel):
    items: list[InvoiceSummary]
    page: int
    size: int
    total: int
    pages: int


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left_report_id: str = Field(min_length=1, max_length=64)
    right_report_id: str = Field(min_length=1, max_length=64)


class Difference(BaseModel):
    path: str
    left_value: Any = None
    right_value: Any = None
    category: Literal["PROFILE", "STATUS", "ERROR", "AMOUNT", "TAX", "AI", "METADATA"]


class ComparisonResponse(BaseModel):
    left_report_id: str
    right_report_id: str
    equal: bool
    differences: list[Difference]
    summary: dict[str, Any]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    version: str
    database: str
    model: str
    checks: dict[str, Any]


class CorrectionCapability(BaseModel):
    enabled: bool
    apply_enabled: bool
    bulk_enabled: bool


class CorrectionsResponse(BaseModel):
    report_id: str
    source_sha256: Optional[str]
    capability: CorrectionCapability
    corrections_proposees: list[dict[str, Any]]
    runs: list[dict[str, Any]]


class ApplyCorrectionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    correction_ids: list[str] = Field(default_factory=list, max_length=200)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm_destructive: bool = False
    apply_all_safe: bool = False


class ApplyCorrectionsResponse(BaseModel):
    run_id: str
    revalidation_status: str
    report_id: str
    report_ref: Optional[str]
    fichier_corrige: str
    corrected_sha256: str
    corrections_appliquees: list[dict[str, Any]]


class SessionInfo(BaseModel):
    created_at: str
    idle_expires_at: str
    absolute_expires_at: str


class SessionResponse(BaseModel):
    """Session anonyme (mode public) : aucune identité personnelle, aucun historique récupérable sans le cookie."""
    mode: Literal["local", "public"]
    session_required: bool
    session: Optional[SessionInfo] = None
    csrf_token: Optional[str] = None


class SessionRevokedResponse(BaseModel):
    revoked: bool
