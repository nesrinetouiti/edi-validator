"""R30 — application FastAPI V1 (guide §6.3) : fabrique `create_app`, dépendances injectées, erreurs contrôlées.

Aucun pipeline métier dans les routes : elles délèguent aux services de `api/services.py`, qui appellent le moteur
canonique une seule fois par validation. Chaque réponse porte un `X-Correlation-ID` ; les erreurs techniques sont
journalisées avec leur cause et restituées sans trace ni chemin privé. CORS restreint aux origines déclarées.
Aucune route OCR. Lancement : `uvicorn --factory api.main:create_app` (stockage et base dans `EDI_API_DATA_DIR`, par défaut
`reports/api_storage`, ignoré par Git, à protéger selon la politique de déploiement).
"""
from __future__ import annotations

import logging
import os
import re
import uuid
from pathlib import Path
from typing import Any, Optional, Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.repositories import PrivateStorage, build_repository
from api.services import ApiError, ComparisonService, CorrectionService, ReportService, ValidationService
from config.settings import Settings, load_settings

API_VERSION = "1.0.0"
LOGGER = logging.getLogger("edi.api")
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "reports" / "api_storage"  # ignoré par Git (reports/)
DEFAULT_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
CORRELATION_HEADER = "X-Correlation-ID"
_CORRELATION = re.compile(r"^[A-Za-z0-9-]{8,64}$")


class Services:
    """Conteneur des dépendances de l'application (injectables en test)."""

    def __init__(self, settings: Settings, data_dir: Path, ai_service: Any) -> None:
        self.settings = settings
        self.storage = PrivateStorage(data_dir)
        self.repository = build_repository(Path(data_dir) / "edi_validator.sqlite3")
        self.ai_service = ai_service
        self.validation = ValidationService(settings, self.repository, self.storage, ai_service)
        self.reports = ReportService(self.repository, self.storage)
        self.comparison = ComparisonService(self.repository)
        self.corrections = CorrectionService(settings, self.repository, self.storage, ai_service)


def _default_ai_service(settings: Settings) -> Any:
    if not settings.ai_analysis_enabled:
        return None
    try:
        from ml.service import AiService
        return AiService()
    except Exception:  # capacité optionnelle : son échec n'empêche pas le service déterministe
        LOGGER.exception("ai_service_unavailable")
        return None


def _error(status: int, code: str, message: str, correlation_id: str, details: Optional[dict] = None) -> JSONResponse:
    body = {"error_code": code, "message": message, "correlation_id": correlation_id, "details": details}
    return JSONResponse(status_code=status, content=body, headers={CORRELATION_HEADER: correlation_id})


def create_app(settings: Optional[Settings] = None, data_dir: Optional[Path] = None, ai_service: Any = "auto",
               allowed_origins: Sequence[str] = DEFAULT_ORIGINS) -> FastAPI:
    settings = settings or load_settings()
    data_dir = Path(data_dir or os.environ.get("EDI_API_DATA_DIR") or DEFAULT_DATA_DIR)
    ai = _default_ai_service(settings) if ai_service == "auto" else ai_service
    app = FastAPI(title="EDI Validator API", version=API_VERSION,
                  description="Validation EDI (UBL, CII), rapports JSON/PDF, historique, comparaison, correction "
                              "assistée et analyse statistique indicative. Aucun OCR.")
    app.state.services = Services(settings, data_dir, ai)
    app.add_middleware(CORSMiddleware, allow_origins=list(allowed_origins), allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type", CORRELATION_HEADER], expose_headers=[CORRELATION_HEADER],
                       allow_credentials=False)

    @app.middleware("http")
    async def correlation(request: Request, call_next):
        supplied = request.headers.get(CORRELATION_HEADER, "")
        request.state.correlation_id = supplied if _CORRELATION.match(supplied) else str(uuid.uuid4())
        try:
            response = await call_next(request)
        except Exception:  # dernier recours : aucune trace ni chemin dans la réponse
            LOGGER.exception("unhandled", extra={"correlation_id": request.state.correlation_id})
            return _error(500, "INTERNAL_ERROR", "Une erreur technique est survenue.", request.state.correlation_id)
        response.headers[CORRELATION_HEADER] = request.state.correlation_id
        return response

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        return _error(exc.status, exc.code, exc.message, request.state.correlation_id, exc.details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        message = {404: "Ressource introuvable.", 405: "Méthode non autorisée pour cette ressource."}.get(
            exc.status_code, "Requête refusée.")
        return _error(exc.status_code, code, message, request.state.correlation_id)

    @app.exception_handler(RequestValidationError)
    async def contract_error(request: Request, exc: RequestValidationError):
        fields = sorted({".".join(str(p) for p in e.get("loc", ()) if p != "body") for e in exc.errors()})
        return _error(422, "CONTRACT_INVALID", "La requête ne respecte pas le contrat de l'API.",
                      request.state.correlation_id, {"fields": fields})

    @app.exception_handler(Exception)
    async def technical_error(request: Request, exc: Exception):
        LOGGER.exception("technical_error", extra={"correlation_id": getattr(request.state, "correlation_id", None)})
        return _error(500, "INTERNAL_ERROR", "Une erreur technique est survenue.",
                      getattr(request.state, "correlation_id", str(uuid.uuid4())))

    from api.routes import router
    app.include_router(router)
    return app
