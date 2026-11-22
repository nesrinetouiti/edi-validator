"""Rétention et nettoyage (mode public) : suppression effective des données des sessions terminées.

Deux notions distinctes :

- **expiration du droit d'accès** : immédiate, appliquée à chaque requête (session révoquée, inactive plus de
  `session_idle_seconds` ou ouverte depuis plus de `session_absolute_seconds`) ;
- **suppression des données** : par cette purge, au plus tôt `purge_grace_seconds` après la fin de la session
  (délai de sécurité pour les traitements en cours), puis à chaque passage (`purge_interval_seconds`).

Sont supprimés, pour chaque session terminée : ses validations, rapports, erreurs et résultats statistiques
(base, une transaction par session), puis son espace privé (originaux, propositions, PDF, fichiers corrigés).
Les validations sans propriétaire (historique antérieur à la migration 002 ou mode local) ne sont jamais
supprimées par cette purge. Les dossiers de travail `work_*` abandonnés (arrêt brutal) de plus d'une heure sont
retirés. Usage manuel : ``python -m api.maintenance --data-dir <dossier> [--dry-run]``.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from api.repositories import OWNER_ID
from api.security import iso, security_event, session_ref

LOGGER = logging.getLogger("edi.maintenance")
STALE_WORK_SECONDS = 3600


def _remove_stale_work(base: Path, now_epoch: float, dry_run: bool) -> int:
    removed = 0
    roots = [base / "tmp"] + sorted((base / "sessions").glob("*/tmp"))
    for root in roots:
        if not root.is_dir():
            continue
        for entry in root.glob("work_*"):
            try:
                if entry.is_dir() and now_epoch - entry.stat().st_mtime > STALE_WORK_SECONDS:
                    removed += 1
                    if not dry_run:
                        shutil.rmtree(entry, ignore_errors=True)
            except OSError:
                continue
    return removed


def purge(data_dir: Path, grace_seconds: int, now: Optional[datetime] = None, dry_run: bool = False) -> dict:
    """Purge les sessions terminées depuis plus de `grace_seconds`. Retourne un bilan sans donnée métier."""
    from database.sessions import SessionStore

    data_dir = Path(data_dir).resolve()
    now = now or datetime.now(timezone.utc)
    store = SessionStore(data_dir / "edi_validator.sqlite3")
    cutoff = iso(now - timedelta(seconds=grace_seconds))
    ended = store.ended_before(cutoff)
    summary = {"cutoff": cutoff, "sessions": 0, "validations": 0, "dossiers": 0, "travail_abandonne": 0,
               "dry_run": dry_run}
    for session_id in ended:
        if not OWNER_ID.match(session_id):
            continue
        summary["sessions"] += 1
        if dry_run:
            continue
        summary["validations"] += store.delete_session_data(session_id)
        private = data_dir / "sessions" / session_id
        if private.is_dir() and private.resolve().parent == (data_dir / "sessions").resolve():
            shutil.rmtree(private, ignore_errors=True)
            summary["dossiers"] += 1
        security_event("session_purged", session=session_ref(session_id))
    summary["travail_abandonne"] = _remove_stale_work(data_dir, time.time(), dry_run)
    LOGGER.info("retention_purge", extra={"edi_event": summary})
    return summary


async def purge_loop(services) -> None:
    """Passage périodique dans l'application (mode public). Une erreur est journalisée sans arrêter le service."""
    from fastapi.concurrency import run_in_threadpool

    while True:
        try:
            await run_in_threadpool(purge, services.data_dir, services.security.purge_grace_seconds,
                                    services.sessions.clock())
        except Exception:
            LOGGER.exception("retention_purge_failed")
        await asyncio.sleep(services.security.purge_interval_seconds)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Purge de rétention des sessions anonymes terminées.")
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--grace-seconds", type=int, default=3600)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not (args.data_dir / "edi_validator.sqlite3").is_file():
        print("Base introuvable dans le dossier indiqué.", file=sys.stderr)
        return 2
    print(json.dumps(purge(args.data_dir, args.grace_seconds, dry_run=args.dry_run), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
