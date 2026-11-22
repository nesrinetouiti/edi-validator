"""R30 — routes de l'API V1 (guide §6.3). Aucune logique métier : contrôle de contrat, délégation aux services,
sérialisation. Les lectures (GET, comparaison, téléchargements) ne relancent jamais la validation. Les rapports sont
restitués avec leurs seuls champs réels (`response_model_exclude_unset`) : aucun champ absent n'est ajouté à null."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response

from api.schemas import (ApplyCorrectionsRequest, ApplyCorrectionsResponse, CanonicalReportResponse, CompareRequest,
                         ComparisonResponse, CorrectionsResponse, ErrorResponse, HealthResponse, InvoiceListResponse,
                         ValidationResponse)
from api.services import V1_TARGETS, ApiError

router = APIRouter()
ERRORS = {400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
          409: {"model": ErrorResponse}, 413: {"model": ErrorResponse}, 415: {"model": ErrorResponse},
          422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}
READ_CHUNK = 1024 * 1024


def _services(request: Request):
    return request.app.state.services


async def _bounded_read(upload: UploadFile, limit: int) -> bytes:
    """Lecture bornée : refus dès que la taille dépasse la limite, avant tout traitement coûteux."""
    chunks, total = [], 0
    while True:
        chunk = await upload.read(READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise ApiError(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale acceptée.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/validate", response_model=ValidationResponse, response_model_exclude_unset=True, responses=ERRORS,
             tags=["validation"])
async def validate(request: Request, file: UploadFile = File(...),
                   target_profile_id: Optional[str] = Form(
                       None, description="Profil V1 demandé (facultatif). Sans cible : mode prudent, aucun repli AIFE.",
                       # Exemple vide : sans lui, Swagger UI envoie d'office la première cible de la liste.
                       json_schema_extra={"enum": list(V1_TARGETS), "examples": [""]})):
    """Valide un document XML. Un rejet XSD ou métier est une réponse métier (HTTP 200)."""
    services = _services(request)
    data = await _bounded_read(file, services.settings.max_upload_bytes)
    report_id, report = services.validation.validate_upload(file.filename or "", file.content_type, data,
                                                            target_profile_id or None)
    return {"result_type": "EDI_REPORT", "report_id": report_id, "correlation_id": request.state.correlation_id,
            "edi_report": report}


@router.get("/reports/{report_id}", response_model=CanonicalReportResponse, response_model_exclude_unset=True,
            responses=ERRORS, tags=["rapports"])
def get_report(request: Request, report_id: str):
    return _services(request).reports.get_report(report_id)


@router.get("/reports/{report_id}/json", responses=ERRORS, tags=["rapports"])
def download_json(request: Request, report_id: str):
    data = _services(request).reports.get_json_bytes(report_id)
    return Response(content=data, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="rapport_{report_id}.json"'})


@router.get("/reports/{report_id}/pdf", responses=ERRORS, tags=["rapports"])
def download_pdf(request: Request, report_id: str):
    path = _services(request).reports.get_pdf_path(report_id)
    return FileResponse(path, media_type="application/pdf", filename=f"rapport_{report_id}.pdf")


@router.get("/invoices", response_model=InvoiceListResponse, responses=ERRORS, tags=["historique"])
def list_invoices(request: Request, page: int = Query(1), size: int = Query(20),
                  profile_id: Optional[str] = Query(None, max_length=64),
                  document_type: Optional[str] = Query(None, max_length=32),
                  compliance_status: Optional[str] = Query(None, max_length=32)):
    from database.db import DatabaseError

    try:
        result = _services(request).repository.list_invoices(page, size, profile_id=profile_id,
                                                              document_type=document_type,
                                                              compliance_status=compliance_status)
    except DatabaseError as exc:
        raise ApiError(400, "PAGINATION_INVALID" if exc.code == "DB_PAGINATION_INVALID" else "FILTER_INVALID",
                       "Pagination ou filtre invalide.") from None
    return result.to_public_dict()


@router.post("/reports/compare", response_model=ComparisonResponse, responses=ERRORS, tags=["historique"])
def compare(request: Request, body: CompareRequest):
    """Compare deux rapports persistés, sans relancer la validation."""
    return _services(request).comparison.compare(body.left_report_id, body.right_report_id)


@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}}, tags=["service"])
def health(request: Request):
    services = _services(request)
    checks, database = {}, "ok"
    try:
        services.repository.list_invoices(1, 1)
    except Exception:
        database = "unavailable"
    ai = services.ai_service
    if not services.settings.ai_analysis_enabled:
        model = "disabled"
    elif ai is None:
        model = "unavailable"
    else:
        ai_health = ai.health()
        checks["ai"] = ai_health
        model = "ok" if ai_health.get("model") == "ok" else "unavailable"
    checks["corrections"] = services.corrections.capability()
    checks["ocr"] = "not_provided"
    status = "unavailable" if database != "ok" else ("degraded" if model == "unavailable" else "ok")
    from api.main import API_VERSION
    body = {"status": status, "version": API_VERSION, "database": database, "model": model, "checks": checks}
    if status == "unavailable":
        return Response(content=HealthResponse(**body).model_dump_json(), status_code=503,
                        media_type="application/json")
    return body


@router.get("/reports/{report_id}/corrections", response_model=CorrectionsResponse, responses=ERRORS,
            tags=["corrections"])
def list_corrections(request: Request, report_id: str):
    return _services(request).corrections.list(report_id)


@router.post("/reports/{report_id}/corrections/apply", response_model=ApplyCorrectionsResponse, responses=ERRORS,
             tags=["corrections"])
def apply_corrections(request: Request, report_id: str, body: ApplyCorrectionsRequest):
    return _services(request).corrections.apply(report_id, body.correction_ids, body.source_sha256,
                                                body.confirm_destructive, body.apply_all_safe)


@router.get("/corrections/{run_id}/xml", responses=ERRORS, tags=["corrections"])
def download_candidate(request: Request, run_id: str):
    path = _services(request).corrections.candidate(run_id)
    return FileResponse(path, media_type="application/xml", filename=f"{run_id}.corrige.xml")
