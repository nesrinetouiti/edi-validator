"""R30 — stockage privé de l'API : originaux, propositions X2, PDF, candidats.

Noms maîtrisés (empreintes, identifiants validés) : aucun chemin fourni par le
client n'est utilisé pour lire ou écrire un fichier. Les rapports sont persistés
par le dépôt SQLite R23 (`database.repository.ReportRepository`).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional

from database.repository import ReportRepository

SHA256 = re.compile(r"^[0-9a-f]{64}$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
RUN_ID = re.compile(r"^run-[0-9a-f]{20}$")
OWNER_ID = re.compile(r"^[0-9a-f]{32}$")
# Verrous par original (processus unique) : création, enregistrement et éventuel retrait d'un même original
# ne s'entrelacent jamais entre requêtes simultanées.
_SOURCE_LOCKS: dict[str, threading.Lock] = {}
_SOURCE_LOCKS_GUARD = threading.Lock()


def source_lock(key: str) -> threading.Lock:
    with _SOURCE_LOCKS_GUARD:
        return _SOURCE_LOCKS.setdefault(key, threading.Lock())


def valid_report_id(value: str) -> bool:
    return isinstance(value, str) and bool(UUID.match(value))


def valid_run_id(value: str) -> bool:
    return isinstance(value, str) and bool(RUN_ID.match(value))


class PrivateStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base = Path(base_dir).resolve()
        for sub in ("originals", "proposals", "pdf", "corrected_xml", "reports", "tmp"):
            (self.base / sub).mkdir(parents=True, exist_ok=True)

    def for_owner(self, owner_id: str) -> "PrivateStorage":
        """Espace privé d'une session anonyme (mode public) : originaux, propositions, PDF et candidats X2 d'une
        session ne sont jamais lus ni écrits depuis une autre. L'identifiant interne n'est jamais exposé."""
        if not isinstance(owner_id, str) or not OWNER_ID.match(owner_id):
            raise ValueError("OWNER_ID_INVALID")
        return PrivateStorage(self.base / "sessions" / owner_id)

    @contextmanager
    def work_dir(self):
        """Dossier de travail propre à une requête (créé par elle seule, supprimé à la fin, succès ou échec)."""
        path = Path(tempfile.mkdtemp(prefix="work_", dir=str(self.tmp_dir)))
        try:
            yield path
        finally:
            shutil.rmtree(path, ignore_errors=True)

    # Dossiers
    @property
    def corrected_dir(self) -> Path:
        return self.base / "corrected_xml"

    @property
    def reports_dir(self) -> Path:
        return self.base / "reports"

    @property
    def tmp_dir(self) -> Path:
        return self.base / "tmp"

    def _atomic(self, path: Path, data: bytes) -> None:
        fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise

    # Originaux (immuables)
    def original_path(self, sha256: str) -> Path:
        if not SHA256.match(sha256 or ""):
            raise ValueError("SHA256_INVALID")
        return self.base / "originals" / f"{sha256}.xml"

    def store_original(self, sha256: str, data: bytes) -> Path:
        path = self.original_path(sha256)
        if not path.exists():
            self._atomic(path, data)
        return path

    def store_original_owned(self, sha256: str, data: bytes) -> bool:
        """Écrit l'original s'il est absent ; True seulement si cet appel l'a créé (il en est alors propriétaire)."""
        path = self.original_path(sha256)
        if path.exists():
            return False
        self._atomic(path, data)
        return True

    def remove_original(self, sha256: str) -> None:
        try:
            os.remove(self.original_path(sha256))
        except FileNotFoundError:
            pass

    def remove_proposals(self, report_id: str) -> None:
        if valid_report_id(report_id):
            try:
                os.remove(self.base / "proposals" / f"{report_id}.json")
            except FileNotFoundError:
                pass

    # Propositions X2 conservées côté serveur (champs internes compris)
    def save_proposals(self, report_id: str, payload: dict) -> None:
        if not valid_report_id(report_id):
            raise ValueError("REPORT_ID_INVALID")
        self._atomic(self.base / "proposals" / f"{report_id}.json",
                     json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def load_proposals(self, report_id: str) -> Optional[dict]:
        if not valid_report_id(report_id):
            return None
        path = self.base / "proposals" / f"{report_id}.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    # PDF dérivés
    def pdf_path(self, report_id: str) -> Path:
        if not valid_report_id(report_id):
            raise ValueError("REPORT_ID_INVALID")
        return self.base / "pdf" / f"{report_id}.pdf"

    # Candidats X2
    def candidate_path(self, run_id: str) -> Optional[Path]:
        if not valid_run_id(run_id):
            return None
        run_dir = self.corrected_dir / run_id
        if not run_dir.is_dir():
            return None
        candidates = sorted(run_dir.glob("*.corrige.xml"))
        if len(candidates) != 1:
            return None
        path = candidates[0].resolve()
        if self.corrected_dir.resolve() not in path.parents:
            return None
        return path

    def run_manifest(self, run_id: str) -> Optional[dict]:
        if not valid_run_id(run_id):
            return None
        path = self.corrected_dir / run_id / "run.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def runs_for_source(self, sha256: str) -> list[dict]:
        out = []
        for run_dir in sorted(self.corrected_dir.glob("run-*")):
            manifest = self.run_manifest(run_dir.name)
            if manifest and manifest.get("source_sha256") == sha256:
                out.append(manifest)
        return out


def build_repository(db_path: Path) -> ReportRepository:
    return ReportRepository(db_path)


def proposal_to_storage(proposal: Any, xsd_path: Optional[str]) -> dict:
    p = proposal
    pre = p.preconditions[0]
    return {
        "correction_id": p.correction_id, "type": p.type.value, "confidence": p.confidence.value,
        "profile_id": p.profile_id, "document_type": p.document_type, "syntax": p.syntax,
        "schema_ref": p.schema_ref, "xsd_used": p.xsd_used, "ruleset_used": list(p.ruleset_used),
        "path": p.path, "found": p.found, "expected": p.expected, "message": p.message, "snippet": p.snippet,
        "note": p.note, "depends_on": list(p.depends_on), "conflicts_with": list(p.conflicts_with),
        "destructive": p.destructive, "auto_applicable": p.auto_applicable,
        "target_order": list(p.target_order),
        "precondition": {"source_sha256": pre.source_sha256, "profile_id": pre.profile_id,
                         "document_type": pre.document_type, "syntax": pre.syntax, "xsd_used": pre.xsd_used,
                         "parent_path": pre.parent_path,
                         "expected_node_fingerprint": pre.expected_node_fingerprint},
        "xsd_path": xsd_path,
    }


def proposal_from_storage(data: dict):
    from pipeline.correction_models import (
        CorrectionConfidence,
        CorrectionPrecondition,
        CorrectionProposal,
        CorrectionType,
    )
    pre = data["precondition"]
    return CorrectionProposal(
        correction_id=data["correction_id"], type=CorrectionType(data["type"]),
        confidence=CorrectionConfidence(data["confidence"]), profile_id=data["profile_id"],
        document_type=data["document_type"], syntax=data["syntax"], schema_ref=data["schema_ref"],
        xsd_used=data["xsd_used"], ruleset_used=tuple(data["ruleset_used"]), path=data["path"],
        found=data["found"], expected=data["expected"], message=data["message"], snippet=data["snippet"],
        preconditions=(CorrectionPrecondition(**pre),), note=data["note"], depends_on=tuple(data["depends_on"]),
        conflicts_with=tuple(data["conflicts_with"]), destructive=data["destructive"],
        auto_applicable=data["auto_applicable"],
        target_order=tuple(data["target_order"]) if data["type"] != "REMOVE_TAG" else tuple(data["target_order"]),
    )
