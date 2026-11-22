"""Lanceur Uvicorn contrôlé : refuse les configurations dangereuses avant d'ouvrir un port.

    python -m api.serve                      # mode local : 127.0.0.1:8000, HTTP, sans proxy
    EDI_API_MODE=public EDI_API_ALLOWED_HOSTS=... EDI_API_TLS_CERT=... EDI_API_TLS_KEY=... python -m api.serve

Règles : en mode local, écoute sur une interface de boucle locale uniquement (127.0.0.1 ou ::1). En mode
public, HTTPS obligatoire, soit par certificat chargé par Uvicorn (`EDI_API_TLS_CERT`/`EDI_API_TLS_KEY`, TLS
1.2 minimum), soit derrière un proxy TLS déclaré (`EDI_API_TLS_PROXY=1` et `EDI_API_TRUSTED_PROXIES`) ; un seul
processus ; en-têtes de proxy d'Uvicorn désactivés (l'application ne les lit que depuis les proxies déclarés).
Ce lanceur ne publie rien : toute exposition sur Internet reste une décision d'hébergement distincte.
"""
from __future__ import annotations

import ipaddress
import os
import ssl
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

from api.security import SecurityConfig, SecurityConfigError


@dataclass(frozen=True)
class ServeConfig:
    host: str
    port: int
    security: SecurityConfig
    certfile: Optional[str]
    keyfile: Optional[str]
    behind_tls_proxy: bool

    def uvicorn_kwargs(self) -> dict:
        kwargs = {"host": self.host, "port": self.port, "factory": True, "workers": 1, "proxy_headers": False,
                  "server_header": False, "date_header": True, "log_level": "info"}
        if self.certfile:
            kwargs.update(ssl_certfile=self.certfile, ssl_keyfile=self.keyfile,
                          ssl_version=ssl.PROTOCOL_TLS_SERVER, ssl_ciphers="ECDHE+AESGCM:ECDHE+CHACHA20")
        return kwargs


def _loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def build_config(env: Mapping[str, str]) -> ServeConfig:
    security = SecurityConfig.from_env(env)
    host = env.get("EDI_API_HOST", "127.0.0.1")
    try:
        port = int(env.get("EDI_API_PORT", "8000"))
    except ValueError:
        raise SecurityConfigError("SECURITY_VALUE_INVALID", "EDI_API_PORT") from None
    cert, key = env.get("EDI_API_TLS_CERT"), env.get("EDI_API_TLS_KEY")
    behind_proxy = env.get("EDI_API_TLS_PROXY") == "1"
    if bool(cert) != bool(key):
        raise SecurityConfigError("SECURITY_TLS_INCOMPLETE", "EDI_API_TLS_CERT")
    for path in (cert, key):
        if path and not Path(path).is_file():
            raise SecurityConfigError("SECURITY_TLS_FILE_MISSING", "EDI_API_TLS_CERT")
    if not security.public:
        if not _loopback(host):  # la V1 locale sans contrôle d'accès ne s'ouvre jamais au réseau
            raise SecurityConfigError("SECURITY_LOCAL_MODE_NOT_LOOPBACK", "EDI_API_HOST")
    else:
        if not cert and not behind_proxy:
            raise SecurityConfigError("SECURITY_TLS_REQUIRED", "EDI_API_TLS_CERT")
        if behind_proxy and not security.trusted_proxies:
            raise SecurityConfigError("SECURITY_PROXY_REQUIRED", "EDI_API_TRUSTED_PROXIES")
        if env.get("WEB_CONCURRENCY", "1") != "1":
            raise SecurityConfigError("SECURITY_WORKERS_UNSUPPORTED", "WEB_CONCURRENCY")
    return ServeConfig(host, port, security, cert, key, behind_proxy)


def main() -> int:
    try:
        config = build_config(os.environ)
    except SecurityConfigError as exc:
        print(f"Démarrage refusé : {exc.code} ({exc.key})", file=sys.stderr)
        return 2
    import uvicorn
    # Certaines ressources normatives sont résolues relativement au dossier courant (ex. XSD AIFE historique) :
    # le service démarre toujours depuis la racine du dépôt, quel que soit le dossier d'appel.
    os.chdir(Path(__file__).resolve().parent.parent)
    uvicorn.run("api.main:create_app", **config.uvicorn_kwargs())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
