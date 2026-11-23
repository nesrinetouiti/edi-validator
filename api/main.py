"""R30 — application FastAPI V1 (guide §6.3) : fabrique `create_app`, dépendances injectées, erreurs contrôlées.

Aucun pipeline métier dans les routes : elles délèguent aux services de `api/services.py`, qui appellent le moteur
canonique une seule fois par validation. Chaque réponse porte un `X-Correlation-ID` ; les erreurs techniques sont
journalisées avec leur cause et restituées sans trace ni chemin privé. CORS restreint aux origines déclarées.
Aucune route OCR. Lancement : `uvicorn --factory api.main:create_app` (stockage et base dans `EDI_API_DATA_DIR`, par défaut
`reports/api_storage`, ignoré par Git, à protéger selon la politique de déploiement), ou `python -m api.serve`.

Sécurité (voir `api/security.py` et `docs/security/API_SECURITY.md`) : mode `local` par défaut (V1 locale
mono-utilisateur, comportement fonctionnel historique) ; mode `public` explicite (`EDI_API_MODE=public` ou
`security=SecurityConfig.public_mode(...)`), dont le démarrage est refusé si une protection obligatoire manque.
"""
from __future__ import annotations

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Optional, Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.repositories import PrivateStorage, build_repository
from api.security import (CSRF_HEADER, MULTIPART_OVERHEAD, BodyTooLarge, EdgeMiddleware, HeavyGate, RateLimiter,
                          SecurityConfig, SessionManager, clear_cookie_header, utc_now)
from api.services import ApiError, ComparisonService, CorrectionService, ReportService, ValidationService
from config.settings import Settings, load_settings

API_VERSION = "1.0.0"
LOGGER = logging.getLogger("edi.api")
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "reports" / "api_storage"  # ignoré par Git (reports/)
DEFAULT_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
CORRELATION_HEADER = "X-Correlation-ID"


class Services:
    """Conteneur des dépendances de l'application (injectables en test)."""

    def __init__(self, settings: Settings, data_dir: Path, ai_service: Any,
                 security: Optional[SecurityConfig] = None, clock: Optional[Callable] = None) -> None:
        self.settings = settings
        self.security = security or SecurityConfig.local()
        self.data_dir = Path(data_dir)
        self.storage = PrivateStorage(data_dir)
        self.db_path = Path(data_dir) / "edi_validator.sqlite3"
        self.repository = build_repository(self.db_path)
        self.ai_service = ai_service
        self.validation = ValidationService(settings, self.repository, self.storage, ai_service)
        self.reports = ReportService(self.repository, self.storage)
        self.comparison = ComparisonService(self.repository)
        self.corrections = CorrectionService(settings, self.repository, self.storage, ai_service)
        cap = self.security.upload_limit_bytes
        self.upload_limit = settings.max_upload_bytes if cap is None else min(cap, settings.max_upload_bytes)
        self.limiter = RateLimiter()
        self.gate = HeavyGate(self.security.heavy_concurrency, self.security.heavy_wait_seconds,
                              self.security.heavy_queue_limit)
        self.sessions = None
        if self.security.public:
            from database.sessions import SessionStore
            self.sessions = SessionManager(SessionStore(self.db_path), self.security, clock or utc_now)


def _default_ai_service(settings: Settings) -> Any:
    if not settings.ai_analysis_enabled:
        return None
    try:
        from ml.service import AiService
        return AiService()
    except Exception:  # capacité optionnelle : son échec n'empêche pas le service déterministe
        LOGGER.exception("ai_service_unavailable")
        return None


def _correlation(request: Request) -> str:
    return getattr(request.state, "correlation_id", None) or str(uuid.uuid4())


def _error(status: int, code: str, message: str, correlation_id: str, details: Optional[dict] = None,
           headers: Optional[dict] = None) -> JSONResponse:
    body = {"error_code": code, "message": message, "correlation_id": correlation_id, "details": details}
    return JSONResponse(status_code=status, content=body, headers={CORRELATION_HEADER: correlation_id,
                                                                     **(headers or {})})


def _resolve_security(security: Optional[SecurityConfig], allowed_origins: Sequence[str]) -> SecurityConfig:
    if security is not None:
        return security.validated()
    config = SecurityConfig.from_env(os.environ)
    if not config.public and "EDI_API_ALLOWED_ORIGINS" not in os.environ:
        config = replace(config, allowed_origins=tuple(allowed_origins)).validated()
    return config


def _public_openapi(app: FastAPI) -> None:
    """Mode public : la documentation (si activée) déclare le jeton CSRF des écritures (bouton Authorize)."""
    default = app.openapi

    def openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = default()
        schema.setdefault("components", {}).setdefault("securitySchemes", {})["csrf"] = {
            "type": "apiKey", "in": "header", "name": CSRF_HEADER,
            "description": "Jeton CSRF renvoyé par GET/POST /session ; le cookie de session est envoyé par le "
                           "navigateur."}
        for item in schema.get("paths", {}).values():
            for method, operation in item.items():
                if method.upper() in ("POST", "DELETE"):
                    operation["security"] = [{"csrf": []}]
        app.openapi_schema = schema
        return schema

    app.openapi = openapi


def create_app(settings: Optional[Settings] = None, data_dir: Optional[Path] = None, ai_service: Any = "auto",
               allowed_origins: Sequence[str] = DEFAULT_ORIGINS, security: Optional[SecurityConfig] = None,
               clock: Optional[Callable] = None) -> FastAPI:
    settings = settings or load_settings()
    security = _resolve_security(security, allowed_origins)
    data_dir = Path(data_dir or os.environ.get("EDI_API_DATA_DIR") or DEFAULT_DATA_DIR)
    ai = _default_ai_service(settings) if ai_service == "auto" else ai_service
    services = Services(settings, data_dir, ai, security, clock)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = None
        if security.public and security.purge_interval_seconds > 0:
            from api.maintenance import purge_loop
            task = asyncio.create_task(purge_loop(services))
        try:
            yield
        finally:
            if task is not None:
                task.cancel()

    docs = security.docs_enabled
    app = FastAPI(title="EDI Validator API", version=API_VERSION, lifespan=lifespan,
                  docs_url="/docs" if docs else None, redoc_url="/redoc" if docs else None,
                  openapi_url="/openapi.json" if docs else None,
                  description="Validation EDI (UBL, CII), rapports JSON/PDF, historique, comparaison, correction "
                              "assistée et analyse statistique indicative. Aucun OCR.")
    app.state.services = services
    if security.public:
        app.add_middleware(CORSMiddleware, allow_origins=list(security.allowed_origins),
                           allow_methods=["GET", "POST", "DELETE"],
                           allow_headers=["Content-Type", CORRELATION_HEADER, CSRF_HEADER],
                           expose_headers=[CORRELATION_HEADER, "Retry-After"], allow_credentials=True)
        _public_openapi(app)
    else:
        app.add_middleware(CORSMiddleware, allow_origins=list(security.allowed_origins), allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", CORRELATION_HEADER], expose_headers=[CORRELATION_HEADER],
                           allow_credentials=False)

    @app.middleware("http")
    async def correlation(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception:  # dernier recours : aucune trace ni chemin dans la réponse
            LOGGER.exception("unhandled", extra={"correlation_id": _correlation(request)})
            return _error(500, "INTERNAL_ERROR", "Une erreur technique est survenue.", _correlation(request))
        response.headers[CORRELATION_HEADER] = _correlation(request)
        return response

    app.add_middleware(EdgeMiddleware, config=security, limiter=services.limiter,
                       body_limit=services.upload_limit + MULTIPART_OVERHEAD)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError):
        response = _error(exc.status, exc.code, exc.message, _correlation(request), exc.details, exc.headers)
        if exc.clear_session:
            response.headers.append("set-cookie", clear_cookie_header())
        return response

    @app.exception_handler(BodyTooLarge)
    async def body_too_large(request: Request, exc: BodyTooLarge):
        return _error(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale acceptée.", _correlation(request))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if getattr(request.state, "body_too_large", False):  # corps interrompu par la limite de la frontière HTTP
            return _error(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale acceptée.",
                          _correlation(request))
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        message = {404: "Ressource introuvable.", 405: "Méthode non autorisée pour cette ressource."}.get(
            exc.status_code, "Requête refusée.")
        return _error(exc.status_code, code, message, _correlation(request))

    @app.exception_handler(RequestValidationError)
    async def contract_error(request: Request, exc: RequestValidationError):
        fields = sorted({".".join(str(p) for p in e.get("loc", ()) if p != "body") for e in exc.errors()})
        return _error(422, "CONTRACT_INVALID", "La requête ne respecte pas le contrat de l'API.",
                      _correlation(request), {"fields": fields})

    @app.exception_handler(Exception)
    async def technical_error(request: Request, exc: Exception):
        LOGGER.exception("technical_error", extra={"correlation_id": _correlation(request)})
        return _error(500, "INTERNAL_ERROR", "Une erreur technique est survenue.", _correlation(request))

    from api.routes import router, session_router
    app.include_router(router)
    if security.public:
        app.include_router(session_router)
    return app
