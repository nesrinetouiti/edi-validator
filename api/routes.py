"""R30 — routes de l'API V1 (guide §6.3). Aucune logique métier : contrôle de contrat, délégation aux services,
sérialisation. Les lectures (GET, comparaison, téléchargements) ne relancent jamais la validation. Les rapports sont
restitués avec leurs seuls champs réels (`response_model_exclude_unset`) : aucun champ absent n'est ajouté à null.

Sécurité : chaque route obtient sa portée par `read_access` ou `write_access`. En mode local, la portée est
l'ensemble de l'historique (V1 mono-utilisateur) et une écriture depuis une origine de navigateur non autorisée est
refusée. En mode public, une session anonyme valide est exigée, toute écriture exige une origine autorisée et le
jeton CSRF de la session, et chaque ressource (rapport, JSON, PDF, corrections, fichier corrigé, historique,
comparaison) est restreinte à la session propriétaire. Les traitements coûteux passent par une file bornée et
s'exécutent hors de la boucle d'événements."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response

from api.schemas import (ApplyCorrectionsRequest, ApplyCorrectionsResponse, CanonicalReportResponse, CompareRequest,
                         ComparisonResponse, CorrectionsResponse, ErrorResponse, HealthResponse, InvoiceListResponse,
                         SessionResponse, SessionRevokedResponse, ValidationResponse)
from api.security import (CSRF_HEADER, SESSION_COOKIE, Access, check_disk, clear_cookie_header, cookie_header,
                          csrf_matches, origin_allowed, public_session, security_event, session_ref)
from api.services import V1_TARGETS, ApiError
from database.repository import UNSCOPED

router = APIRouter()
session_router = APIRouter()
ERRORS = {400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
          409: {"model": ErrorResponse}, 413: {"model": ErrorResponse}, 415: {"model": ErrorResponse},
          422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}
READ_CHUNK = 1024 * 1024


def _services(request: Request):
    return request.app.state.services


# ----------------------------------------------------------------------------- portée et limites

def _check_origin(request: Request) -> None:
    services = _services(request)
    if not origin_allowed(request.headers.get("origin"), request.headers.get("host", ""),
                          getattr(request.state, "client_scheme", "http"), services.security):
        security_event("origin_refused", client_ip=getattr(request.state, "client_ip", None),
                       correlation_id=request.state.correlation_id)
        raise ApiError(403, "ORIGIN_REFUSED", "Origine de la requête non autorisée.")


def _session(request: Request, required: bool):
    services = _services(request)
    token = request.cookies.get(SESSION_COOKIE)
    row, reason = services.sessions.resolve(token)
    if row is None and required:
        if token:
            security_event("session_invalid", reason=reason, client_ip=getattr(request.state, "client_ip", None),
                           correlation_id=request.state.correlation_id)
        raise ApiError(401, "SESSION_REQUIRED",
                       "Une session anonyme valide est requise : créez-en une avec POST /session.",
                       clear_session=bool(token))
    return row, token


def _access(request: Request, write: bool) -> Access:
    services = _services(request)
    if write:
        _check_origin(request)
    if not services.security.public:
        return Access(owner=UNSCOPED, storage=services.storage)
    row, _token = _session(request, required=True)
    if write and not csrf_matches(request.headers.get(CSRF_HEADER), row.csrf_token):
        security_event("csrf_refused", session=session_ref(row.id), correlation_id=request.state.correlation_id)
        raise ApiError(403, "CSRF_TOKEN_INVALID", "Jeton CSRF absent ou invalide pour cette session.")
    return Access(owner=row.id, storage=services.storage.for_owner(row.id), session=row, session_id=row.id)


def read_access(request: Request) -> Access:
    return _access(request, write=False)


def write_access(request: Request) -> Access:
    return _access(request, write=True)


def _limit(request: Request, bucket: str, key: Optional[str], rule) -> None:
    retry = _services(request).limiter.hit(bucket, key, rule)
    if retry is not None:
        security_event("rate_limited", bucket=bucket, client_ip=getattr(request.state, "client_ip", None),
                       correlation_id=request.state.correlation_id)
        raise ApiError(429, "RATE_LIMITED", "Trop de requêtes : réessayez plus tard.",
                       headers={"Retry-After": str(retry)})


def _limit_download(request: Request, access: Access) -> None:
    _limit(request, "downloads_session", access.session_id, _services(request).security.downloads_per_session)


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


# ----------------------------------------------------------------------------- validation

@router.post("/validate", response_model=ValidationResponse, response_model_exclude_unset=True, responses=ERRORS,
             tags=["validation"])
async def validate(request: Request, file: UploadFile = File(...),
                   target_profile_id: Optional[str] = Form(
                       None, description="Profil V1 demandé (facultatif). Sans cible : mode prudent, aucun repli AIFE.",
                       # Exemple vide : sans lui, Swagger UI envoie d'office la première cible de la liste.
                       json_schema_extra={"enum": list(V1_TARGETS), "examples": [""]}),
                   access: Access = Depends(write_access)):
    """Valide un document XML. Un rejet XSD ou métier est une réponse métier (HTTP 200)."""
    services = _services(request)
    security = services.security
    _limit(request, "validations_session", access.session_id, security.validations_per_session)
    _limit(request, "validations_ip", getattr(request.state, "client_ip", None) if security.public else None,
           security.validations_per_ip)
    if access.session_id and security.session_max_validations is not None and \
            await run_in_threadpool(services.repository.count_owned, access.session_id) >= \
            security.session_max_validations:
        raise ApiError(429, "SESSION_QUOTA_EXCEEDED",
                       "Le nombre maximal de validations conservées pour cette session est atteint.")
    check_disk(services.data_dir, security.min_free_disk_bytes)
    data = await _bounded_read(file, services.upload_limit)

    def run():
        with services.gate.slot():
            return services.validation.validate_upload(file.filename or "", file.content_type, data,
                                                       target_profile_id or None, access=access)

    report_id, report = await run_in_threadpool(run)
    return {"result_type": "EDI_REPORT", "report_id": report_id, "correlation_id": request.state.correlation_id,
            "edi_report": report}


# ----------------------------------------------------------------------------- rapports et historique

@router.get("/reports/{report_id}", response_model=CanonicalReportResponse, response_model_exclude_unset=True,
            responses=ERRORS, tags=["rapports"])
def get_report(request: Request, report_id: str, access: Access = Depends(read_access)):
    return _services(request).reports.get_report(report_id, access)


@router.get("/reports/{report_id}/json", responses=ERRORS, tags=["rapports"])
def download_json(request: Request, report_id: str, access: Access = Depends(read_access)):
    _limit_download(request, access)
    data = _services(request).reports.get_json_bytes(report_id, access)
    return Response(content=data, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="rapport_{report_id}.json"'})


@router.get("/reports/{report_id}/pdf", responses=ERRORS, tags=["rapports"])
def download_pdf(request: Request, report_id: str, access: Access = Depends(read_access)):
    _limit_download(request, access)
    services = _services(request)
    with services.gate.slot():
        path = services.reports.get_pdf_path(report_id, access)
    return FileResponse(path, media_type="application/pdf", filename=f"rapport_{report_id}.pdf")


@router.get("/invoices", response_model=InvoiceListResponse, responses=ERRORS, tags=["historique"])
def list_invoices(request: Request, page: int = Query(1), size: int = Query(20),
                  profile_id: Optional[str] = Query(None, max_length=64),
                  document_type: Optional[str] = Query(None, max_length=32),
                  compliance_status: Optional[str] = Query(None, max_length=32),
                  access: Access = Depends(read_access)):
    from database.db import DatabaseError

    try:
        result = _services(request).repository.list_invoices(page, size, profile_id=profile_id,
                                                              document_type=document_type,
                                                              compliance_status=compliance_status,
                                                              owner=access.owner)
    except DatabaseError as exc:
        raise ApiError(400, "PAGINATION_INVALID" if exc.code == "DB_PAGINATION_INVALID" else "FILTER_INVALID",
                       "Pagination ou filtre invalide.") from None
    return result.to_public_dict()


@router.post("/reports/compare", response_model=ComparisonResponse, responses=ERRORS, tags=["historique"])
def compare(request: Request, body: CompareRequest, access: Access = Depends(write_access)):
    """Compare deux rapports persistés, sans relancer la validation."""
    return _services(request).comparison.compare(body.left_report_id, body.right_report_id, access)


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
        # Mode public : état seulement, sans version ni détail des composants (exposition minimale).
        checks["ai"] = {"model": ai_health.get("model")} if services.security.public else ai_health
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


# ----------------------------------------------------------------------------- corrections X2

@router.get("/reports/{report_id}/corrections", response_model=CorrectionsResponse, responses=ERRORS,
            tags=["corrections"])
def list_corrections(request: Request, report_id: str, access: Access = Depends(read_access)):
    return _services(request).corrections.list(report_id, access)


@router.post("/reports/{report_id}/corrections/apply", response_model=ApplyCorrectionsResponse, responses=ERRORS,
             tags=["corrections"])
def apply_corrections(request: Request, report_id: str, body: ApplyCorrectionsRequest,
                      access: Access = Depends(write_access)):
    services = _services(request)
    _limit(request, "corrections_session", access.session_id, services.security.corrections_per_session)
    check_disk(services.data_dir, services.security.min_free_disk_bytes)
    with services.gate.slot():
        return services.corrections.apply(report_id, body.correction_ids, body.source_sha256,
                                          body.confirm_destructive, body.apply_all_safe, access)


@router.get("/corrections/{run_id}/xml", responses=ERRORS, tags=["corrections"])
def download_candidate(request: Request, run_id: str, access: Access = Depends(read_access)):
    _limit_download(request, access)
    path = _services(request).corrections.candidate(run_id, access)
    return FileResponse(path, media_type="application/xml", filename=f"{run_id}.corrige.xml")


# ----------------------------------------------------------------------------- sessions anonymes (mode public)

def _session_body(request: Request, row) -> dict:
    return {"mode": _services(request).security.mode, "session_required": True,
            "session": public_session(row) if row is not None else None,
            "csrf_token": row.csrf_token if row is not None else None}


@session_router.get("/session", response_model=SessionResponse, tags=["session"])
def get_session(request: Request):
    """État de la session anonyme du navigateur (aucune session : `session` vaut null). Le jeton CSRF n'est lisible
    que par l'origine de l'application (CORS) ; le jeton de session reste dans un cookie HttpOnly."""
    row, _token = _session(request, required=False)
    return _session_body(request, row)


@session_router.post("/session", response_model=SessionResponse, status_code=201, responses=ERRORS, tags=["session"])
def create_session(request: Request):
    """Crée une session anonyme, ou renouvelle le jeton de la session courante (jeton CSRF exigé). Aucune
    identité personnelle : la perte du cookie rend l'historique de la session inaccessible."""
    services = _services(request)
    _check_origin(request)
    row, _token = _session(request, required=False)
    if row is not None:
        if not csrf_matches(request.headers.get(CSRF_HEADER), row.csrf_token):
            security_event("csrf_refused", session=session_ref(row.id), correlation_id=request.state.correlation_id)
            raise ApiError(403, "CSRF_TOKEN_INVALID", "Jeton CSRF absent ou invalide pour cette session.")
        token, row = services.sessions.rotate(row)
        if token is None:
            raise ApiError(401, "SESSION_REQUIRED", "La session n'est plus active.", clear_session=True)
    else:
        _limit(request, "sessions_ip", getattr(request.state, "client_ip", None), services.security.sessions_per_ip)
        token, row = services.sessions.create()
    response = JSONResponse(status_code=201, content=_session_body(request, row))
    response.headers.append("set-cookie", cookie_header(token, services.security))
    return response


@session_router.delete("/session", response_model=SessionRevokedResponse, responses=ERRORS, tags=["session"])
def delete_session(request: Request, access: Access = Depends(write_access)):
    """Invalide la session côté serveur : ses ressources deviennent immédiatement inaccessibles, puis sont
    supprimées par la purge de rétention."""
    _services(request).sessions.revoke(access.session)
    response = JSONResponse(content={"revoked": True})
    response.headers.append("set-cookie", clear_cookie_header())
    response.headers["Clear-Site-Data"] = '"cookies"'
    return response
