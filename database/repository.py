"""R23 — dépôt des rapports : écriture atomique, lecture, liste paginée, comparaison.

Le rapport canonique est conservé intégralement (JSON, version, empreinte) ;
les colonnes indexées n'en sont qu'une projection de recherche. La comparaison
lit deux rapports persistés, sans revalidation ni recalcul. Une correction X2
crée une nouvelle validation liée à son parent ; le rapport original n'est
jamais modifié.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Mapping, Optional

from database.db import DatabaseError, connect, init_db, utc_now
from database.models import (
    RELATION_CORRECTION_CANDIDATE,
    RELATION_ORIGINAL,
    ComparisonResult,
    Difference,
    InvoiceSummary,
    Page,
    SavedValidation,
)

REPORT_VERSION = "edi-report-v1"
MAX_PAGE_SIZE = 100
# Champs volatils exclus de la comparaison (liste fermée et documentée) : ils
# diffèrent à chaque exécution sans porter de résultat de validation.
VOLATILE_PATHS = ("date_validation", "_filepath")

_PROFILE_KEYS = frozenset({"profile_id", "profil", "profile_status", "syntax", "syntax_version",
                           "document_type", "format_detecte", "container_format", "max_validation_level"})
_STATUS_KEYS = frozenset({"statut", "code_statut", "compliance_status", "processing_status",
                          "validation_level", "xsd_status", "xsd_used", "ruleset_used"})
_ERROR_KEYS = frozenset({"erreurs", "nb_erreurs", "portee_validation", "cascade_xsd"})
_AI_KEYS = frozenset({"score_anomalie", "interpretation_anomalie", "analyse_ia"})
_AMOUNT_MARKERS = ("montant", "amount", "total_ht", "total_ttc")


class _Unscoped:
    """Portée « sans restriction de propriétaire » (mode local mono-utilisateur, maintenance)."""

    def __repr__(self) -> str:  # pragma: no cover - affichage de diagnostic
        return "UNSCOPED"


# Valeur par défaut des lectures : aucun filtrage par propriétaire (comportement historique).
# Une chaîne restreint la lecture aux validations de cette session ; None aux validations
# sans propriétaire. Le mode public passe toujours l'identifiant interne de la session.
UNSCOPED: Any = _Unscoped()


def _owner_clause(owner: Any, alias: str = "v") -> tuple[str, list]:
    if owner is UNSCOPED:
        return "", []
    if owner is None:
        return f" AND {alias}.owner_session_id IS NULL", []
    return f" AND {alias}.owner_session_id = ?", [str(owner)]
_TAX_MARKERS = ("tva", "tax", "vat")


def canonical_json(report: Mapping[str, Any]) -> str:
    public = {k: v for k, v in report.items() if k != "_filepath"}
    return json.dumps(public, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def report_sha256(report: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(report).encode("utf-8")).hexdigest()


class ReportRepository:
    """Accès aux rapports persistés. Une connexion par opération (sûr entre fils)."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = db_path
        init_db(db_path)

    # -- écriture -----------------------------------------------------------
    def save_validation(
        self,
        report: Mapping[str, Any],
        *,
        source_filename: str,
        source_sha256: str,
        parent_validation_id: Optional[str] = None,
        correction_run_id: Optional[str] = None,
        anomaly: Optional[Mapping[str, Any]] = None,
        owner_session_id: Optional[str] = None,
    ) -> SavedValidation:
        """Enregistre une validation, son rapport complet, ses erreurs et l'éventuel
        résultat statistique dans une seule transaction (rien de partiel en cas d'échec)."""
        if not isinstance(report, Mapping) or not isinstance(report.get("erreurs", []), list):
            raise DatabaseError("DB_REPORT_INVALID")
        if not isinstance(source_sha256, str) or len(source_sha256) != 64:
            raise DatabaseError("DB_SOURCE_HASH_INVALID")
        filename = Path(str(source_filename)).name  # jamais de chemin complet
        validation_id, report_id = str(uuid.uuid4()), str(uuid.uuid4())
        body = canonical_json(report)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        now = utc_now()
        connection = connect(self.db_path)
        try:
            try:
                connection.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as exc:  # base verrouillée ou en lecture seule : rien n'a été écrit
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
            try:
                if parent_validation_id is None:
                    family_id, relation = source_sha256, RELATION_ORIGINAL
                else:
                    row = connection.execute(
                        "SELECT family_id, owner_session_id FROM validations WHERE id = ?", (parent_validation_id,)
                    ).fetchone()
                    if row is None:
                        raise DatabaseError("DB_PARENT_NOT_FOUND")
                    if row["owner_session_id"] != owner_session_id:  # un dérivé garde le propriétaire du parent
                        raise DatabaseError("DB_PARENT_OWNER_MISMATCH")
                    family_id, relation = row["family_id"], RELATION_CORRECTION_CANDIDATE
                connection.execute(
                    "INSERT INTO validations (id, created_at, source_filename, source_sha256, family_id,"
                    " relation, parent_validation_id, correction_run_id, owner_session_id)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (validation_id, now, filename, source_sha256, family_id, relation,
                     parent_validation_id, correction_run_id, owner_session_id),
                )
                connection.execute(
                    "INSERT INTO reports (id, validation_id, created_at, report_version, report_sha256,"
                    " report_json, facture_id, profile_id, document_type, syntax, processing_status,"
                    " compliance_status, validation_level, statut, code_statut, nb_erreurs)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (report_id, validation_id, now, REPORT_VERSION, digest, body,
                     report.get("facture_id"), report.get("profile_id"), report.get("document_type"),
                     report.get("syntax"), report.get("processing_status"),
                     report.get("compliance_status"), report.get("validation_level"),
                     report.get("statut"), report.get("code_statut"), int(report.get("nb_erreurs") or 0)),
                )
                for position, entry in enumerate(report.get("erreurs") or []):
                    connection.execute(
                        "INSERT INTO errors (report_id, position, code, regle, niveau, chemin, message)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (report_id, position, entry.get("code"), entry.get("regle"), entry.get("niveau"),
                         entry.get("chemin"), entry.get("message")),
                    )
                if anomaly is not None:
                    connection.execute(
                        "INSERT INTO anomaly_results (report_id, available, score, is_suspect,"
                        " model_version, reason, final_severity) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (report_id, 1 if anomaly.get("available") else 0, anomaly.get("score"),
                         None if anomaly.get("is_suspect") is None else int(bool(anomaly.get("is_suspect"))),
                         anomaly.get("model_version"), anomaly.get("reason"), anomaly.get("final_severity")),
                    )
                connection.execute("COMMIT")
            except DatabaseError:
                connection.execute("ROLLBACK")
                raise
            except sqlite3.Error as exc:
                connection.execute("ROLLBACK")
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
        finally:
            connection.close()
        return SavedValidation(validation_id, report_id, digest, family_id)

    # -- lecture ------------------------------------------------------------
    def get_report(self, report_id: str, owner: Any = UNSCOPED) -> Optional[dict]:
        """Rapport complet persisté, vérifié par son empreinte ; None si inconnu ou hors de la portée `owner`."""
        clause, params = _owner_clause(owner)
        connection = connect(self.db_path)
        try:
            row = connection.execute(
                "SELECT r.report_json, r.report_sha256 FROM reports r JOIN validations v ON v.id = r.validation_id"
                f" WHERE r.id = ?{clause}", (str(report_id), *params)
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        body = row["report_json"]
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != row["report_sha256"]:
            raise DatabaseError("DB_REPORT_HASH_MISMATCH")
        return json.loads(body)

    def get_json_bytes(self, report_id: str, owner: Any = UNSCOPED) -> Optional[bytes]:
        report = self.get_report(report_id, owner)
        if report is None:
            return None
        return json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")

    def get_validation(self, report_id: str, owner: Any = UNSCOPED) -> Optional[dict]:
        clause, params = _owner_clause(owner)
        connection = connect(self.db_path)
        try:
            row = connection.execute(
                "SELECT v.id AS validation_id, v.source_filename, v.source_sha256, v.family_id,"
                " v.relation, v.parent_validation_id, v.correction_run_id, r.report_sha256"
                f" FROM reports r JOIN validations v ON v.id = r.validation_id WHERE r.id = ?{clause}",
                (str(report_id), *params),
            ).fetchone()
        finally:
            connection.close()
        return dict(row) if row is not None else None

    def run_owner(self, correction_run_id: str) -> tuple[bool, Optional[str]]:
        """(existe, propriétaire) de la validation produite par une exécution X2."""
        connection = connect(self.db_path)
        try:
            row = connection.execute(
                "SELECT owner_session_id FROM validations WHERE correction_run_id = ?", (str(correction_run_id),)
            ).fetchone()
        finally:
            connection.close()
        return (row is not None, row["owner_session_id"] if row is not None else None)

    def count_owned(self, owner_session_id: str) -> int:
        connection = connect(self.db_path)
        try:
            return int(connection.execute("SELECT COUNT(*) FROM validations WHERE owner_session_id = ?",
                                          (str(owner_session_id),)).fetchone()[0])
        finally:
            connection.close()

    def delete_new_validation(self, report_id: str) -> bool:
        """Compensation : supprime la validation que la requête en échec vient de créer, seulement si aucune
        autre validation n'en dérive. Retourne True si elle a été supprimée."""
        connection = connect(self.db_path)
        try:
            try:
                connection.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as exc:
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
            try:
                row = connection.execute("SELECT validation_id FROM reports WHERE id = ?", (str(report_id),)).fetchone()
                removed = 0
                if row is not None and connection.execute(
                        "SELECT 1 FROM validations WHERE parent_validation_id = ?", (row[0],)).fetchone() is None:
                    removed = connection.execute("DELETE FROM validations WHERE id = ?", (row[0],)).rowcount
                connection.execute("COMMIT")
            except sqlite3.Error as exc:
                connection.execute("ROLLBACK")
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
        finally:
            connection.close()
        return removed == 1

    def source_referenced(self, source_sha256: str, owner: Any = UNSCOPED) -> bool:
        """Une validation (de la portée `owner`) référence-t-elle encore cet original ?"""
        clause, params = _owner_clause(owner)
        connection = connect(self.db_path)
        try:
            return connection.execute(f"SELECT 1 FROM validations v WHERE v.source_sha256 = ?{clause} LIMIT 1",
                                      (str(source_sha256), *params)).fetchone() is not None
        finally:
            connection.close()

    def get_anomaly(self, report_id: str) -> Optional[dict]:
        connection = connect(self.db_path)
        try:
            row = connection.execute(
                "SELECT available, score, is_suspect, model_version, reason, final_severity"
                " FROM anomaly_results WHERE report_id = ?", (str(report_id),),
            ).fetchone()
        finally:
            connection.close()
        return dict(row) if row is not None else None

    def list_invoices(
        self,
        page: int = 1,
        size: int = 20,
        *,
        profile_id: Optional[str] = None,
        document_type: Optional[str] = None,
        compliance_status: Optional[str] = None,
        owner: Any = UNSCOPED,
    ) -> Page:
        if type(page) is not int or type(size) is not int or page < 1 or not 1 <= size <= MAX_PAGE_SIZE:
            raise DatabaseError("DB_PAGINATION_INVALID")
        clauses, params = [], []
        if owner is not UNSCOPED:
            clauses.append("v.owner_session_id IS NULL" if owner is None else "v.owner_session_id = ?")
            if owner is not None:
                params.append(str(owner))
        for column, value in (("r.profile_id", profile_id), ("r.document_type", document_type),
                              ("r.compliance_status", compliance_status)):
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(str(value))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        connection = connect(self.db_path)
        try:
            total = connection.execute(
                f"SELECT COUNT(*) FROM reports r JOIN validations v ON v.id = r.validation_id{where}", params
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT r.id, r.validation_id, r.facture_id, r.created_at, r.profile_id, r.document_type,"
                " r.processing_status, r.compliance_status, r.statut, r.code_statut, v.relation,"
                " v.parent_validation_id FROM reports r JOIN validations v ON v.id = r.validation_id"
                f"{where} ORDER BY r.created_at DESC, r.id ASC LIMIT ? OFFSET ?",
                [*params, size, (page - 1) * size],
            ).fetchall()
        finally:
            connection.close()
        items = tuple(InvoiceSummary(
            report_id=r["id"], validation_id=r["validation_id"], facture_id=r["facture_id"],
            created_at=r["created_at"], profile_id=r["profile_id"], document_type=r["document_type"],
            processing_status=r["processing_status"], compliance_status=r["compliance_status"],
            statut=r["statut"], code_statut=r["code_statut"], relation=r["relation"],
            parent_validation_id=r["parent_validation_id"]) for r in rows)
        return Page(items=items, page=page, size=size, total=int(total))

    def family_members(self, family_id: str) -> list[dict]:
        """Validations d'une même famille logique (original et candidats), pour le
        regroupement anti-fuite des partitions R25."""
        connection = connect(self.db_path)
        try:
            rows = connection.execute(
                "SELECT v.id AS validation_id, v.relation, v.parent_validation_id, r.id AS report_id"
                " FROM validations v JOIN reports r ON r.validation_id = v.id"
                " WHERE v.family_id = ? ORDER BY v.rowid", (str(family_id),),
            ).fetchall()
        finally:
            connection.close()
        return [dict(r) for r in rows]

    # -- rétention ----------------------------------------------------------
    def purge_older_than(self, cutoff_utc: str) -> int:
        """Supprime les familles (original et candidats) dont la validation la plus
        récente est antérieure à `cutoff_utc` (ISO 8601 UTC). Les rapports, erreurs et
        résultats statistiques suivent par cascade ; une famille partiellement récente
        est conservée entière. Une seule transaction ; retourne le nombre de validations
        supprimées."""
        if not isinstance(cutoff_utc, str) or not cutoff_utc.endswith("Z"):
            raise DatabaseError("DB_CUTOFF_INVALID")
        connection = connect(self.db_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                families = [r[0] for r in connection.execute(
                    "SELECT family_id FROM validations GROUP BY family_id HAVING MAX(created_at) < ?",
                    (cutoff_utc,))]
                removed = 0
                for family in families:
                    # Candidats d'abord (clé étrangère RESTRICT vers leur parent).
                    removed += connection.execute(
                        "DELETE FROM validations WHERE family_id = ? AND relation = 'CORRECTION_CANDIDATE'",
                        (family,)).rowcount
                    removed += connection.execute(
                        "DELETE FROM validations WHERE family_id = ?", (family,)).rowcount
                connection.execute("COMMIT")
            except sqlite3.Error as exc:
                connection.execute("ROLLBACK")
                raise DatabaseError("DB_WRITE_FAILED", type(exc).__name__) from exc
        finally:
            connection.close()
        return removed

    # -- comparaison --------------------------------------------------------
    def load_pair(self, left_id: str, right_id: str,
                  owner: Any = UNSCOPED) -> tuple[Optional[dict], Optional[dict]]:
        return self.get_report(left_id, owner), self.get_report(right_id, owner)

    def compare_reports(self, left_id: str, right_id: str) -> ComparisonResult:
        left, right = self.load_pair(left_id, right_id)
        if left is None or right is None:
            raise DatabaseError("DB_REPORT_NOT_FOUND")
        return compare_report_dicts(left_id, right_id, left, right)


def _flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for key in sorted(value):
            out.update(_flatten(value[key], f"{prefix}.{key}" if prefix else str(key)))
        return out or {prefix: {}}
    if isinstance(value, list):
        out = {}
        for index, item in enumerate(value):
            out.update(_flatten(item, f"{prefix}[{index}]"))
        return out or {prefix: []}
    return {prefix: value}


def _category(path: str) -> str:
    top = path.split(".", 1)[0].split("[", 1)[0]
    lowered = path.lower()
    if top in _AI_KEYS:
        return "AI"
    if top in _PROFILE_KEYS:
        return "PROFILE"
    if top in _STATUS_KEYS:
        return "STATUS"
    if any(m in lowered for m in _TAX_MARKERS) and top not in _ERROR_KEYS:
        return "TAX"
    if any(m in lowered for m in _AMOUNT_MARKERS) and top not in _ERROR_KEYS:
        return "AMOUNT"
    if top in _ERROR_KEYS:
        return "ERROR"
    return "METADATA"


def compare_report_dicts(left_id: str, right_id: str, left: Mapping, right: Mapping) -> ComparisonResult:
    """Différences champ par champ entre deux rapports déjà persistés (aucun recalcul)."""
    flat_left = _flatten({k: v for k, v in left.items() if k not in VOLATILE_PATHS})
    flat_right = _flatten({k: v for k, v in right.items() if k not in VOLATILE_PATHS})
    missing = object()
    differences = []
    for path in sorted(set(flat_left) | set(flat_right)):
        a, b = flat_left.get(path, missing), flat_right.get(path, missing)
        if a != b:
            differences.append(Difference(path, None if a is missing else a, None if b is missing else b,
                                          _category(path)))
    return ComparisonResult(str(left_id), str(right_id), tuple(differences), VOLATILE_PATHS)
