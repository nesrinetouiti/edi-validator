"""Sessions anonymes côté serveur (migration 002) : création, résolution, rotation, révocation, purge.

Le jeton remis au navigateur n'est jamais stocké : seule son empreinte SHA-256 l'est, si bien qu'une copie
de la base ne permet pas de reprendre une session. L'identifiant interne (`id`) est le propriétaire des
validations ; il reste stable lors d'une rotation du jeton et n'est jamais transmis au client. Aucune donnée
personnelle ni de facturation n'est associée à une session. Toutes les requêtes sont paramétrées.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from database.db import DatabaseError, connect, init_db


@dataclass(frozen=True)
class SessionRow:
    id: str
    csrf_token: str
    created_at: str
    last_seen_at: str
    idle_expires_at: str
    absolute_expires_at: str
    rotated_at: Optional[str]
    revoked_at: Optional[str]

    def active(self, now: str) -> bool:
        return self.revoked_at is None and now < self.idle_expires_at and now < self.absolute_expires_at


_COLUMNS = "id, csrf_token, created_at, last_seen_at, idle_expires_at, absolute_expires_at, rotated_at, revoked_at"


class SessionStore:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = db_path
        init_db(db_path)

    def _write(self, sql: str, params: tuple) -> int:
        connection = connect(self.db_path)
        try:
            try:
                connection.execute("BEGIN IMMEDIATE")
                count = connection.execute(sql, params).rowcount
                connection.execute("COMMIT")
            except sqlite3.Error as exc:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
        finally:
            connection.close()
        return count

    def create(self, session_id: str, token_sha256: str, csrf_token: str, now: str, idle_expires_at: str,
               absolute_expires_at: str) -> None:
        self._write("INSERT INTO sessions (id, token_sha256, csrf_token, created_at, last_seen_at, idle_expires_at,"
                    " absolute_expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (session_id, token_sha256, csrf_token, now, now, idle_expires_at, absolute_expires_at))

    def find(self, token_sha256: str) -> Optional[SessionRow]:
        connection = connect(self.db_path)
        try:
            row = connection.execute(f"SELECT {_COLUMNS} FROM sessions WHERE token_sha256 = ?",
                                     (token_sha256,)).fetchone()
        finally:
            connection.close()
        return SessionRow(**dict(row)) if row is not None else None

    def touch(self, session_id: str, now: str, idle_expires_at: str) -> None:
        self._write("UPDATE sessions SET last_seen_at = ?, idle_expires_at = ? WHERE id = ? AND revoked_at IS NULL",
                    (now, idle_expires_at, session_id))

    def rotate(self, session_id: str, token_sha256: str, csrf_token: str, now: str, idle_expires_at: str) -> bool:
        """Nouveau jeton et nouveau jeton CSRF pour la même session : l'ancien jeton cesse immédiatement de valoir."""
        return self._write("UPDATE sessions SET token_sha256 = ?, csrf_token = ?, rotated_at = ?, last_seen_at = ?,"
                           " idle_expires_at = ? WHERE id = ? AND revoked_at IS NULL",
                           (token_sha256, csrf_token, now, now, idle_expires_at, session_id)) == 1

    def revoke(self, session_id: str, now: str) -> bool:
        return self._write("UPDATE sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
                           (now, session_id)) == 1

    def ended_before(self, cutoff: str) -> list[str]:
        """Sessions terminées (révoquées, inactives ou arrivées à échéance) avant `cutoff`."""
        connection = connect(self.db_path)
        try:
            rows = connection.execute(
                "SELECT id FROM sessions WHERE (revoked_at IS NOT NULL AND revoked_at < ?) OR idle_expires_at < ?"
                " OR absolute_expires_at < ? ORDER BY id", (cutoff, cutoff, cutoff)).fetchall()
        finally:
            connection.close()
        return [r[0] for r in rows]

    def delete_session_data(self, session_id: str) -> int:
        """Supprime, en une transaction, les validations de la session (dérivés d'abord, la clé étrangère
        parent étant RESTRICT ; rapports, erreurs et résultats statistiques suivent par cascade) puis la
        session. Retourne le nombre de validations supprimées. Les validations sans propriétaire ne sont
        jamais concernées."""
        connection = connect(self.db_path)
        removed = 0
        try:
            try:
                connection.execute("BEGIN IMMEDIATE")
                while True:
                    count = connection.execute(
                        "DELETE FROM validations WHERE owner_session_id = ? AND id NOT IN ("
                        " SELECT parent_validation_id FROM validations WHERE parent_validation_id IS NOT NULL)",
                        (session_id,)).rowcount
                    removed += count
                    if count == 0:
                        break
                left = connection.execute("SELECT COUNT(*) FROM validations WHERE owner_session_id = ?",
                                          (session_id,)).fetchone()[0]
                if left:  # dérivé appartenant à une autre portée : refus, rien n'est supprimé
                    raise DatabaseError("DB_PURGE_INCONSISTENT")
                connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
                connection.execute("COMMIT")
            except DatabaseError:
                connection.execute("ROLLBACK")
                raise
            except sqlite3.Error as exc:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
        finally:
            connection.close()
        return removed
