"""R23 — connexion SQLite, migrations versionnées, sauvegarde et restauration.

Aucune logique métier en base : la base conserve les rapports produits par
l'orchestrateur et leurs références. Toutes les requêtes sont paramétrées.

Sauvegarde et reprise :
- `backup_database(db, destination)` copie une base cohérente par l'API de
  sauvegarde SQLite (lecture possible pendant la copie) ;
- `restore_database(backup, db)` remplace la base par une sauvegarde après
  contrôle d'intégrité (`PRAGMA integrity_check`) ;
- en cas d'arrêt brutal, le journal WAL est rejoué automatiquement à la
  prochaine ouverture ; aucune écriture partielle n'est visible car chaque
  enregistrement est une transaction unique.
"""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_MIGRATION_NAME = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")
BUSY_TIMEOUT_MS = 5000


class DatabaseError(RuntimeError):
    """Erreur contrôlée de persistance (`code` stable, sans donnée métier)."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        self.code = code
        super().__init__(code if detail is None else f"{code} ({detail})")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def connect(db_path: Path | str) -> sqlite3.Connection:
    """Ouvre une connexion avec clés étrangères actives, WAL et attente bornée."""
    connection = sqlite3.connect(str(db_path), timeout=BUSY_TIMEOUT_MS / 1000, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    if str(db_path) != ":memory:":
        connection.execute("PRAGMA journal_mode = WAL")
    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        connection.close()
        raise DatabaseError("DB_FOREIGN_KEYS_UNAVAILABLE")
    return connection


def available_migrations() -> list[tuple[int, str, Path]]:
    found = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        m = _MIGRATION_NAME.match(path.name)
        if m:
            found.append((int(m.group(1)), m.group(2), path))
    versions = [v for v, _n, _p in found]
    if versions != list(range(1, len(versions) + 1)):
        raise DatabaseError("DB_MIGRATIONS_NOT_CONTIGUOUS")
    return found


def current_version(connection: sqlite3.Connection) -> int:
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
    ).fetchone()
    if not exists:
        return 0
    row = connection.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return int(row[0] or 0)


def init_db(db_path: Path | str) -> int:
    """Crée ou met à jour le schéma ; idempotent. Retourne la version atteinte.

    Chaque migration s'applique dans sa propre transaction ; un échec annule
    entièrement la migration en cours et laisse la version précédente intacte.
    """
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_version ("
            " version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        version = current_version(connection)
        for number, name, path in available_migrations():
            if number <= version:
                continue
            script = path.read_text(encoding="utf-8")
            try:
                connection.execute("BEGIN IMMEDIATE")
                for statement in _statements(script):
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_version (version, name, applied_at) VALUES (?, ?, ?)",
                    (number, name, utc_now()),
                )
                connection.execute("COMMIT")
            except Exception as exc:
                connection.execute("ROLLBACK")
                raise DatabaseError("DB_MIGRATION_FAILED", f"{number:03d}") from exc
            version = number
        return version
    finally:
        connection.close()


def _statements(script: str) -> list[str]:
    """Découpe un script de migration en instructions (aucun `;` dans les littéraux)."""
    lines = [line for line in script.splitlines() if not line.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def backup_database(db_path: Path | str, destination: Path | str) -> Path:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = connect(db_path)
    try:
        target = sqlite3.connect(str(destination))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()
    return destination


def restore_database(backup_path: Path | str, db_path: Path | str) -> Path:
    backup_path, db_path = Path(backup_path), Path(db_path)
    check = sqlite3.connect(str(backup_path))
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise DatabaseError("DB_BACKUP_CORRUPT")
    finally:
        check.close()
    for suffix in ("-wal", "-shm"):
        try:
            os.remove(str(db_path) + suffix)
        except OSError:
            pass
    temporary = db_path.with_name(db_path.name + ".restore.tmp")
    backup_database(backup_path, temporary)
    os.replace(temporary, db_path)
    return db_path
