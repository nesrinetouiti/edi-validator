"""Sécurité de l'API : configuration par mode, frontière HTTP, sessions anonymes, droits, limites.

Deux modes explicites, jamais déduits :

- ``local`` (par défaut) : V1 locale mono-utilisateur, comportement fonctionnel historique (aucune session,
  historique complet visible). Protections ajoutées sans effet sur les parcours légitimes : validation de
  l'en-tête Host (défense contre le DNS rebinding), refus des écritures depuis une origine de navigateur
  non autorisée, en-têtes de sécurité, limite de corps avant lecture. Ce mode n'est PAS un mode public.
- ``public`` : préparation d'une exposition sans compte. Démarrage refusé si une protection obligatoire est
  absente ou incohérente (`SecurityConfigError`). HTTPS exigé, sessions anonymes côté serveur obligatoires
  pour toute donnée, propriétaire contrôlé sur chaque ressource, jeton CSRF et contrôle d'origine sur toute
  écriture, quotas, limites de débit, concurrence bornée, documentation désactivée par défaut.

Aucune cryptographie maison : jetons `secrets.token_urlsafe` (CSPRNG, 256 bits), empreinte SHA-256 en base,
comparaisons `hmac.compare_digest`. Les limiteurs sont en mémoire : ils supposent un processus unique, ce
que le mode public impose (`workers == 1`).
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import logging
import re
import secrets
import shutil
import threading
import time
import uuid
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping, Optional

LOGGER = logging.getLogger("edi.security")

MODE_LOCAL, MODE_PUBLIC = "local", "public"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1", "testserver")
DEFAULT_LOCAL_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
SESSION_COOKIE = "__Host-edi_session"
CSRF_HEADER = "X-CSRF-Token"
CORRELATION_HEADER = "X-Correlation-ID"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
ALLOWED_METHODS = frozenset({"GET", "HEAD", "POST", "DELETE", "OPTIONS"})
MULTIPART_OVERHEAD = 64 * 1024
_CORRELATION = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")
DOCS_PATHS = ("/docs", "/docs/oauth2-redirect", "/redoc")

API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
# Swagger UI (FastAPI) charge son code depuis cdn.jsdelivr.net et démarre par un script en ligne.
DOCS_CSP = ("default-src 'none'; script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
            "style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; img-src 'self' data: "
            "https://fastapi.tiangolo.com; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
            "object-src 'none'; form-action 'none'")


class SecurityConfigError(ValueError):
    """Configuration de sécurité refusée : l'application ne démarre pas."""

    def __init__(self, code: str, key: Optional[str] = None) -> None:
        self.code, self.key = code, key
        super().__init__(code if key is None else f"{code}: {key}")


@dataclass(frozen=True)
class RateLimit:
    limit: int
    window_seconds: int


@dataclass(frozen=True)
class SecurityConfig:
    mode: str = MODE_LOCAL
    allowed_hosts: tuple = LOCAL_HOSTS
    allowed_origins: tuple = DEFAULT_LOCAL_ORIGINS
    trusted_proxies: tuple = ()
    docs_enabled: bool = True
    # Sessions (mode public) : inactivité 30 min, durée absolue 8 h (voir docs/security/API_SECURITY.md §4).
    session_idle_seconds: int = 1800
    session_absolute_seconds: int = 28800
    session_touch_seconds: int = 60
    # Taille maximale d'un fichier en mode public (10 Mio) ; None = limite canonique des réglages.
    upload_limit_bytes: Optional[int] = None
    # Traitements coûteux simultanés (validation, correction, PDF) et attente maximale (None = file d'attente).
    heavy_concurrency: int = 2
    heavy_wait_seconds: Optional[float] = None
    heavy_queue_limit: Optional[int] = None
    requests_per_ip: Optional[RateLimit] = None
    sessions_per_ip: Optional[RateLimit] = None
    validations_per_session: Optional[RateLimit] = None
    validations_per_ip: Optional[RateLimit] = None
    corrections_per_session: Optional[RateLimit] = None
    downloads_per_session: Optional[RateLimit] = None
    session_max_validations: Optional[int] = None
    min_free_disk_bytes: int = 0
    purge_interval_seconds: int = 0
    purge_grace_seconds: int = 3600
    workers: int = 1

    @property
    def public(self) -> bool:
        return self.mode == MODE_PUBLIC

    @classmethod
    def local(cls, **overrides: Any) -> "SecurityConfig":
        return replace(cls(), **overrides).validated()

    @classmethod
    def public_mode(cls, *, allowed_hosts, allowed_origins=(), **overrides: Any) -> "SecurityConfig":
        base = cls(mode=MODE_PUBLIC, allowed_hosts=tuple(allowed_hosts), allowed_origins=tuple(allowed_origins),
                   # Attente en file de 30 s : absorbe un démarrage à froid (schémas, modèle) et quelques envois
                   # simultanés d'une même session, puis refus contrôlé 503 (borne inférieure au délai de proxy).
                   docs_enabled=False, upload_limit_bytes=10 * 1024 * 1024, heavy_wait_seconds=30.0,
                   heavy_queue_limit=64,
                   requests_per_ip=RateLimit(300, 60), sessions_per_ip=RateLimit(20, 3600),
                   validations_per_session=RateLimit(30, 600), validations_per_ip=RateLimit(60, 600),
                   corrections_per_session=RateLimit(20, 600), downloads_per_session=RateLimit(120, 600),
                   session_max_validations=200, min_free_disk_bytes=512 * 1024 * 1024,
                   purge_interval_seconds=600)
        return replace(base, **overrides).validated()

    def validated(self) -> "SecurityConfig":
        if self.mode not in (MODE_LOCAL, MODE_PUBLIC):
            raise SecurityConfigError("SECURITY_MODE_INVALID", "mode")
        if not self.allowed_hosts or any(not isinstance(h, str) or not h or "*" in h for h in self.allowed_hosts):
            raise SecurityConfigError("SECURITY_HOSTS_INVALID", "allowed_hosts")
        for origin in self.allowed_origins:
            if not isinstance(origin, str) or "*" in origin or origin == "null" or \
                    not re.match(r"^https?://[^/\s]+$", origin):
                raise SecurityConfigError("SECURITY_ORIGIN_INVALID", "allowed_origins")
        for proxy in self.trusted_proxies:
            try:
                ipaddress.ip_network(proxy, strict=False)
            except ValueError:
                raise SecurityConfigError("SECURITY_PROXY_INVALID", "trusted_proxies") from None
        if self.heavy_concurrency < 1 or (self.heavy_queue_limit is not None and self.heavy_queue_limit < 0):
            raise SecurityConfigError("SECURITY_LIMIT_INVALID", "heavy_concurrency")
        if not 60 <= self.session_idle_seconds <= self.session_absolute_seconds <= 86400:
            raise SecurityConfigError("SECURITY_SESSION_TIMEOUT_INVALID", "session_idle_seconds")
        if self.upload_limit_bytes is not None and self.upload_limit_bytes < 1:
            raise SecurityConfigError("SECURITY_LIMIT_INVALID", "upload_limit_bytes")
        if self.public:
            required = ("requests_per_ip", "sessions_per_ip", "validations_per_session", "validations_per_ip",
                        "corrections_per_session", "downloads_per_session", "session_max_validations",
                        "upload_limit_bytes", "heavy_wait_seconds", "heavy_queue_limit")
            for key in required:
                if getattr(self, key) is None:
                    raise SecurityConfigError("SECURITY_PUBLIC_PROTECTION_MISSING", key)
            if "testserver" in self.allowed_hosts:
                raise SecurityConfigError("SECURITY_HOSTS_INVALID", "allowed_hosts")
            if any(not o.startswith("https://") for o in self.allowed_origins):
                raise SecurityConfigError("SECURITY_ORIGIN_NOT_HTTPS", "allowed_origins")
            if self.workers != 1:  # limiteurs, file de traitement et verrous en mémoire : processus unique
                raise SecurityConfigError("SECURITY_WORKERS_UNSUPPORTED", "workers")
            if self.purge_interval_seconds < 1:
                raise SecurityConfigError("SECURITY_PUBLIC_PROTECTION_MISSING", "purge_interval_seconds")
        return self

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "SecurityConfig":
        """Configuration depuis l'environnement (`EDI_API_*`). Absent : mode local historique."""
        mode = env.get("EDI_API_MODE", MODE_LOCAL).strip().lower() or MODE_LOCAL

        def items(name: str) -> Optional[tuple]:
            raw = env.get(name)
            return None if raw is None else tuple(x.strip() for x in raw.split(",") if x.strip())

        def integer(name: str) -> Optional[int]:
            raw = env.get(name)
            if raw is None:
                return None
            try:
                return int(raw)
            except ValueError:
                raise SecurityConfigError("SECURITY_VALUE_INVALID", name) from None

        overrides: dict[str, Any] = {}
        for key, name in (("trusted_proxies", "EDI_API_TRUSTED_PROXIES"),):
            if items(name) is not None:
                overrides[key] = items(name)
        for key, name in (("session_idle_seconds", "EDI_API_SESSION_IDLE_SECONDS"),
                          ("session_absolute_seconds", "EDI_API_SESSION_ABSOLUTE_SECONDS"),
                          ("upload_limit_bytes", "EDI_API_MAX_UPLOAD_BYTES"),
                          ("workers", "EDI_API_WORKERS"),
                          ("heavy_concurrency", "EDI_API_HEAVY_CONCURRENCY")):
            if integer(name) is not None:
                overrides[key] = integer(name)
        if env.get("EDI_API_DOCS") is not None:
            overrides["docs_enabled"] = env["EDI_API_DOCS"].strip() == "1"
        if mode == MODE_PUBLIC:
            hosts = items("EDI_API_ALLOWED_HOSTS")
            if not hosts:
                raise SecurityConfigError("SECURITY_PUBLIC_PROTECTION_MISSING", "EDI_API_ALLOWED_HOSTS")
            return cls.public_mode(allowed_hosts=hosts, allowed_origins=items("EDI_API_ALLOWED_ORIGINS") or (),
                                   **overrides)
        if mode != MODE_LOCAL:
            raise SecurityConfigError("SECURITY_MODE_INVALID", "EDI_API_MODE")
        if items("EDI_API_ALLOWED_HOSTS"):
            overrides["allowed_hosts"] = items("EDI_API_ALLOWED_HOSTS")
        if items("EDI_API_ALLOWED_ORIGINS") is not None:
            overrides["allowed_origins"] = items("EDI_API_ALLOWED_ORIGINS")
        return cls.local(**overrides)


# ----------------------------------------------------------------------------- horloge

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# ----------------------------------------------------------------------------- limiteurs

class RateLimiter:
    """Fenêtre glissante en mémoire, par (catégorie, clé). Bornée en nombre de clés (aucune croissance illimitée)."""

    MAX_KEYS = 50_000

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._hits: dict[tuple, deque] = {}
        self._lock = threading.Lock()
        self._clock = clock

    def hit(self, bucket: str, key: str, rule: Optional[RateLimit]) -> Optional[int]:
        """Enregistre un appel ; retourne le délai d'attente (s) si la limite est atteinte, sinon None."""
        if rule is None or key is None:
            return None
        now = self._clock()
        with self._lock:
            if len(self._hits) > self.MAX_KEYS:
                self._prune(now)
            hits = self._hits.setdefault((bucket, key), deque())
            while hits and hits[0] <= now - rule.window_seconds:
                hits.popleft()
            if len(hits) >= rule.limit:
                return max(1, int(hits[0] + rule.window_seconds - now) + 1)
            hits.append(now)
        return None

    def _prune(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - 86400]:
            del self._hits[key]
        if len(self._hits) > self.MAX_KEYS:  # dernier recours : on oublie les plus anciennes
            for key in sorted(self._hits, key=lambda k: self._hits[k][-1])[: len(self._hits) // 2]:
                del self._hits[key]


def _busy():
    from api.services import ApiError
    security_event("service_busy")
    return ApiError(503, "SERVICE_BUSY", "Le service est momentanément saturé : réessayez dans un instant.",
                    headers={"Retry-After": "5"})


class HeavyGate:
    """Nombre borné de traitements coûteux simultanés (validation, correction, PDF) dans le processus.

    `run` attend sa place dans la boucle d'événements, AVANT de confier le travail à un fil : l'attente est donc
    bornée de bout en bout (`wait_seconds`) et la file elle-même est bornée (`queue_limit` demandes en attente),
    ce qui limite aussi la mémoire retenue par les envois en attente. Sémaphore asyncio : ordre d'arrivée (FIFO).
    Mesure du 2026-11-22 : une attente prise après la remise au fil (réserve de 40 fils d'AnyIO) laissait une
    rafale de 200 envois attendre 45 s malgré une borne de 30 s. `slot` reste disponible pour le code synchrone."""

    def __init__(self, size: int, wait_seconds: Optional[float], queue_limit: Optional[int] = None) -> None:
        self.size, self.wait_seconds, self.queue_limit = size, wait_seconds, queue_limit
        self._semaphore = threading.BoundedSemaphore(size)
        self._loop_semaphores: dict = {}
        self._guard = threading.Lock()
        self.waiting = 0

    def _loop_semaphore(self):
        import asyncio
        loop = asyncio.get_running_loop()
        with self._guard:
            for dead in [k for k, (ref, _s) in self._loop_semaphores.items() if ref() is None]:
                del self._loop_semaphores[dead]
            entry = self._loop_semaphores.get(id(loop))
            if entry is None or entry[0]() is not loop:
                import weakref
                entry = (weakref.ref(loop), asyncio.Semaphore(self.size))
                self._loop_semaphores[id(loop)] = entry
            return entry[1]

    async def run(self, func, *args):
        import asyncio

        from fastapi.concurrency import run_in_threadpool
        semaphore = self._loop_semaphore()
        with self._guard:
            if self.queue_limit is not None and semaphore.locked() and self.waiting >= self.queue_limit:
                raise _busy()
            self.waiting += 1
        try:
            if self.wait_seconds is None:
                await semaphore.acquire()
            else:
                try:
                    await asyncio.wait_for(semaphore.acquire(), self.wait_seconds)
                except asyncio.TimeoutError:
                    raise _busy() from None
        finally:
            with self._guard:
                self.waiting -= 1
        try:
            return await run_in_threadpool(func, *args)
        finally:
            semaphore.release()

    @contextmanager
    def slot(self):
        acquired = self._semaphore.acquire(timeout=self.wait_seconds) if self.wait_seconds is not None \
            else self._semaphore.acquire()
        if not acquired:
            raise _busy()
        try:
            yield
        finally:
            self._semaphore.release()


# ----------------------------------------------------------------------------- journal de sécurité

def security_event(event: str, **fields: Any) -> None:
    """Événement de sécurité structuré. Jamais de jeton, cookie, contenu de facture ni chemin privé."""
    LOGGER.warning("security_event", extra={"edi_event": {"event": event, **fields}})


def session_ref(session_id: Optional[str]) -> Optional[str]:
    """Référence non réversible d'une session pour les journaux (jamais le jeton ni l'identifiant interne)."""
    return hashlib.sha256(session_id.encode("ascii")).hexdigest()[:12] if session_id else None


# ----------------------------------------------------------------------------- client et origine

def _trusted(ip: Optional[str], networks: tuple) -> bool:
    if not ip:
        return False
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(address in network for network in networks)


def resolve_client(scope: Mapping, networks: tuple) -> tuple[Optional[str], str]:
    """Adresse et schéma du client. Les en-têtes X-Forwarded-* ne sont lus que si le pair est un proxy
    explicitement autorisé ; sinon ils sont ignorés (un client ne peut pas usurper son adresse)."""
    peer = (scope.get("client") or (None,))[0]
    scheme = scope.get("scheme", "http")
    if not _trusted(peer, networks):
        return peer, scheme
    headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
    chain = [x.strip() for x in headers.get("x-forwarded-for", "").split(",") if x.strip()]
    client = peer
    for hop in reversed(chain):
        client = hop
        if not _trusted(hop, networks):
            break
    proto = headers.get("x-forwarded-proto", "").split(",")[-1].strip().lower()
    return client, proto if proto in ("http", "https") else scheme


def host_of(value: str) -> str:
    value = (value or "").strip().lower()
    if value.startswith("["):
        return value[1:value.find("]")] if "]" in value else value
    return value.rsplit(":", 1)[0] if value.count(":") == 1 else value


def origin_allowed(origin: Optional[str], host_header: str, scheme: str, config: SecurityConfig) -> bool:
    """Origine du navigateur acceptable pour une écriture : liste blanche ou même origine que l'API."""
    if origin is None:
        return not config.public  # client non navigateur (curl, scripts) : accepté en local seulement
    if origin == "null":
        return False
    if origin in config.allowed_origins:
        return True
    return origin == f"{scheme}://{(host_header or '').strip().lower()}"


# ----------------------------------------------------------------------------- frontière HTTP (ASGI)

class BodyTooLarge(Exception):
    pass


def _json_response(status: int, code: str, message: str, correlation_id: str,
                   headers: Optional[dict] = None) -> tuple[dict, bytes]:
    body = json.dumps({"error_code": code, "message": message, "correlation_id": correlation_id,
                       "details": None}, ensure_ascii=False).encode("utf-8")
    return {"status": status, "headers": headers or {}}, body


class EdgeMiddleware:
    """Premier contrôle de chaque requête HTTP : corrélation, client, Host, HTTPS, méthode, débit, taille du
    corps, en-têtes de sécurité et de cache sur toute réponse."""

    def __init__(self, app, config: SecurityConfig, limiter: RateLimiter, body_limit: int) -> None:
        self.app, self.config, self.limiter, self.body_limit = app, config, limiter, body_limit
        self.networks = tuple(ipaddress.ip_network(p, strict=False) for p in config.trusted_proxies)

    def _headers(self, path: str) -> list[tuple[bytes, bytes]]:
        csp = DOCS_CSP if path in DOCS_PATHS else API_CSP
        out = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"),
               (b"x-frame-options", b"DENY"), (b"content-security-policy", csp.encode()),
               (b"cross-origin-opener-policy", b"same-origin"), (b"cross-origin-resource-policy", b"same-origin"),
               (b"cache-control", b"no-store"), (b"pragma", b"no-cache")]
        if self.config.public:
            out.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
        return out

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers") or []}
        supplied = headers.get("x-correlation-id", "")
        correlation_id = supplied if _CORRELATION.match(supplied) else str(uuid.uuid4())
        client_ip, scheme = resolve_client(scope, self.networks)
        state = scope.setdefault("state", {})
        state.update(correlation_id=correlation_id, client_ip=client_ip, client_scheme=scheme,
                     body_too_large=False)
        security_headers = self._headers(scope.get("path", ""))

        async def send_secure(message):
            if message["type"] == "http.response.start":
                present = {k.lower() for k, _ in message.get("headers", [])}
                extra = [(k, v) for k, v in security_headers if k not in present]
                if b"x-correlation-id" not in present:
                    extra.append((b"x-correlation-id", correlation_id.encode()))
                message = {**message, "headers": list(message.get("headers", [])) + extra}
            await send(message)

        async def refuse(status, code, message, extra_headers=None):
            start, body = _json_response(status, code, message, correlation_id)
            hdrs = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
            hdrs += [(k.lower().encode(), v.encode()) for k, v in (extra_headers or {}).items()]
            await send_secure({"type": "http.response.start", "status": status, "headers": hdrs})
            await send_secure({"type": "http.response.body", "body": body})

        method = scope.get("method", "GET").upper()
        if not str(scope.get("path", "")).startswith("/"):  # Starlette 0.41 : chemin sans « / » (GHSA-jp82-jpqv-5vv3)
            return await refuse(400, "CONTRACT_INVALID", "Chemin de requête invalide.")
        if host_of(headers.get("host", "")) not in {host_of(h) for h in self.config.allowed_hosts}:
            security_event("host_refused", client_ip=client_ip, correlation_id=correlation_id)
            return await refuse(400, "HOST_INVALID", "Hôte non autorisé.")
        if self.config.public and scheme != "https":
            security_event("https_required", client_ip=client_ip, correlation_id=correlation_id)
            return await refuse(400, "HTTPS_REQUIRED", "Cette API n'est accessible qu'en HTTPS.")
        if method not in ALLOWED_METHODS:
            return await refuse(405, "METHOD_NOT_ALLOWED", "Méthode non autorisée pour cette ressource.")
        retry = self.limiter.hit("requests_ip", client_ip, self.config.requests_per_ip)
        if retry is not None:
            security_event("rate_limited", bucket="requests_ip", client_ip=client_ip, correlation_id=correlation_id)
            return await refuse(429, "RATE_LIMITED", "Trop de requêtes : réessayez plus tard.",
                                {"Retry-After": str(retry)})
        # Aucune route n'utilise de formulaire urlencodé : refusé avant tout analyseur (Starlette 0.41 n'y applique
        # pas ses limites de champs, GHSA-82w8-qh3p-5jfq).
        if method in UNSAFE_METHODS and headers.get("content-type", "").split(";")[0].strip().lower() == \
                "application/x-www-form-urlencoded":
            return await refuse(422, "CONTRACT_INVALID", "La requête ne respecte pas le contrat de l'API.")
        # Aucune réponse partielle n'est proposée : les en-têtes Range sont ignorés (analyse quadratique des plages
        # dans FileResponse de Starlette 0.41, CVE-2025-62727).
        if "range" in headers or "if-range" in headers:
            scope = {**scope, "headers": [(k, v) for k, v in scope.get("headers") or []
                                          if k.lower() not in (b"range", b"if-range")]}
        if method in UNSAFE_METHODS:
            declared = headers.get("content-length")
            if declared is not None:
                if not declared.isdigit():
                    return await refuse(400, "CONTRACT_INVALID", "En-tête Content-Length invalide.")
                if int(declared) > self.body_limit:
                    return await refuse(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale acceptée.")
        received = 0
        limit = self.body_limit

        async def bounded_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    state["body_too_large"] = True
                    raise BodyTooLarge()
            return message

        return await self.app(scope, bounded_receive, send_secure)


# ----------------------------------------------------------------------------- sessions et droits

@dataclass
class Access:
    """Portée d'une requête : propriétaire (UNSCOPED en local), stockage, session éventuelle."""

    owner: Any
    storage: Any
    session: Any = None
    session_id: Optional[str] = None


@dataclass
class SessionManager:
    store: Any
    config: SecurityConfig
    clock: Callable[[], datetime] = utc_now
    _touch_cache: dict = field(default_factory=dict)

    @staticmethod
    def token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    def _idle(self, now: datetime, absolute: str) -> str:
        return min(iso(now + timedelta(seconds=self.config.session_idle_seconds)), absolute)

    def create(self) -> tuple[str, Any]:
        now = self.clock()
        token, csrf, session_id = secrets.token_urlsafe(32), secrets.token_urlsafe(32), uuid.uuid4().hex
        absolute = iso(now + timedelta(seconds=self.config.session_absolute_seconds))
        self.store.create(session_id, self.token_hash(token), csrf, iso(now), self._idle(now, absolute), absolute)
        self._touch_cache[session_id] = now  # activité tout juste enregistrée : aucune écriture à la requête suivante
        security_event("session_created", session=session_ref(session_id))
        return token, self.store.find(self.token_hash(token))

    def resolve(self, token: Optional[str]) -> tuple[Optional[Any], str]:
        """(session active, motif). Un jeton inconnu n'est jamais adopté (pas de fixation de session)."""
        if not token:
            return None, "absent"
        if not _TOKEN.match(token):
            return None, "malformed"
        row = self.store.find(self.token_hash(token))
        if row is None:
            return None, "unknown"
        now = self.clock()
        if row.revoked_at is not None:
            return None, "revoked"
        if not row.active(iso(now)):
            return None, "expired"
        last = self._touch_cache.get(row.id)
        if last is None or (now - last).total_seconds() >= self.config.session_touch_seconds:
            from database.db import DatabaseError
            try:
                self.store.touch(row.id, iso(now), self._idle(now, row.absolute_expires_at))
            except DatabaseError:
                # Base momentanément occupée (mesure du 2026-11-22 : 14 réponses 500 sur 200 envois simultanés).
                # La session a déjà été vérifiée par lecture ; ne pas prolonger l'inactivité ne peut que la faire
                # expirer plus tôt, jamais plus tard. Nouvelle tentative à la requête suivante.
                security_event("session_touch_skipped", session=session_ref(row.id))
            else:
                self._touch_cache[row.id] = now
                if len(self._touch_cache) > 50_000:
                    self._touch_cache.clear()
        return row, "ok"

    def rotate(self, row) -> tuple[str, Any]:
        now = self.clock()
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        if not self.store.rotate(row.id, self.token_hash(token), csrf, iso(now),
                                 self._idle(now, row.absolute_expires_at)):
            return None, None
        security_event("session_rotated", session=session_ref(row.id))
        return token, self.store.find(self.token_hash(token))

    def revoke(self, row) -> None:
        self.store.revoke(row.id, iso(self.clock()))
        self._touch_cache.pop(row.id, None)
        security_event("session_revoked", session=session_ref(row.id))


def cookie_header(token: str, config: SecurityConfig) -> str:
    return (f"{SESSION_COOKIE}={token}; Path=/; Max-Age={config.session_absolute_seconds}; Secure; HttpOnly; "
            "SameSite=Strict")


def clear_cookie_header() -> str:
    return f"{SESSION_COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict"


def public_session(row) -> dict:
    return {"created_at": row.created_at, "idle_expires_at": row.idle_expires_at,
            "absolute_expires_at": row.absolute_expires_at}


def check_disk(path, minimum: int) -> None:
    if minimum <= 0:
        return
    from api.services import ApiError
    try:
        free = shutil.disk_usage(str(path)).free
    except OSError:
        free = 0
    if free < minimum:
        security_event("storage_low")
        raise ApiError(507, "STORAGE_UNAVAILABLE", "Le stockage du service est indisponible : réessayez plus tard.")


def csrf_matches(supplied: Optional[str], expected: str) -> bool:
    return bool(supplied) and hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))
