"""R30 — services de l'API : un seul appel à l'orchestrateur par validation, aucune
logique métier dans les routes, aucune revalidation silencieuse en lecture.

Analyse statistique (R26–R28) : ajoutée au rapport persisté sous la clé additive `analyse_ia`, après la validation
déterministe et seulement si `ai_analysis_enabled` est actif ; le moteur écrit son rapport déterministe une seule fois
et n'est pas modifié ; les champs legacy `score_anomalie` et `interpretation_anomalie` restent ceux du moteur. Une
analyse indisponible ou en échec ne modifie jamais la conformité, le code ni les erreurs.

Sécurité : chaque service reçoit la portée de la requête (`Access`) : propriétaire (UNSCOPED en mode local,
identifiant interne de la session en mode public) et stockage privé correspondant. Une ressource d'une autre
portée est introuvable (404), y compris par son identifiant exact. Persistance : la copie JSON de travail du
moteur vit dans un dossier propre à la requête, supprimé à la fin ; un échec d'enregistrement retire les seuls
fichiers créés par la requête (original, propositions, exécution X2) et ne renvoie jamais d'identifiant."""
from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

from api.repositories import (PrivateStorage, proposal_from_storage, proposal_to_storage, source_lock,
                              valid_report_id, valid_run_id)
from config.settings import Settings
from database.repository import UNSCOPED, ReportRepository

LOGGER = logging.getLogger("edi.api")
V1_TARGETS = ("AIFE_BASE_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE",
              "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE", "CII_D16B_INVOICE")
XML_TYPES = ("application/xml", "text/xml")


class ApiError(Exception):
    """Erreur contrôlée : code HTTP, code stable, message compréhensible, sans détail interne."""

    def __init__(self, status: int, code: str, message: str, details: Optional[dict] = None,
                 headers: Optional[dict] = None, clear_session: bool = False) -> None:
        super().__init__(code)
        self.status, self.code, self.message, self.details = status, code, message, details
        self.headers, self.clear_session = headers or {}, clear_session


class _LocalAccess:
    """Portée par défaut (appel direct des services, mode local) : aucun filtrage par propriétaire."""

    def __init__(self, storage: PrivateStorage) -> None:
        self.owner, self.storage, self.session, self.session_id = UNSCOPED, storage, None, None


def _owner_value(access) -> Optional[str]:
    """Propriétaire à enregistrer : identifiant de session en mode public, NULL en mode local."""
    return access.session_id


def _with_ai(ai_service: Any, enabled: bool, path: str, report: dict) -> tuple[dict, Optional[dict]]:
    """Rapport avec la section additive `analyse_ia` (copie) et l'enregistrement d'anomalie à persister."""
    if not enabled:
        return report, None
    section = None
    if ai_service is not None:
        try:
            section = ai_service.analyse(path, report)
        except Exception:  # frontière d'orchestration : cause journalisée sans détail, résultat déterministe conservé
            LOGGER.exception("analyse_ia")
            section = _unavailable_section(report, "AI_ANALYSIS_FAILED")
    else:
        section = _unavailable_section(report, "AI_SERVICE_UNAVAILABLE")
    enriched = dict(report)
    enriched["analyse_ia"] = section
    severity = section.get("severite") or {}
    anomaly = {"available": bool(section.get("disponible")), "score": section.get("score"),
               "is_suspect": section.get("alerte"), "model_version": section.get("modele_version"),
               "reason": section.get("raison"), "final_severity": severity.get("final_severity")}
    return enriched, anomaly


def _unavailable_section(report: dict, reason: str) -> dict:
    """IA indisponible : signalée explicitement ; sévérité MEDIUM si violations métier, sinon LOW (R28)."""
    from ml.cross_checker import cross_check
    from ml.detector import AnomalyResult

    check = cross_check(report.get("erreurs") or [], AnomalyResult.unavailable(reason), None,
                        report.get("compliance_status"))
    return {"disponible": False, "raison": reason, "methode": None, "score": None, "alerte": None, "frontiere": None,
            "modele_version": None, "interpretation": None, "features": None, "analyse_zscore": None,
            "analyse_zscore_raison": None, "explication_shap": None, "severite_finale": check.final_severity,
            "severite": check.to_public_dict()}


def _context(target: Optional[str]):
    from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE
    from profiles.resolution_context import ValidationTargetContext
    if target is None:
        return None
    if target == "AIFE_BASE_UBL_INVOICE":
        return LEGACY_AIFE_BASE_INVOICE_SERVICE
    return ValidationTargetContext(profile_id=target)


class ValidationService:
    def __init__(self, settings: Settings, repository: ReportRepository, storage: PrivateStorage,
                 ai_service: Any = None) -> None:
        self.settings, self.repository, self.storage, self.ai_service = settings, repository, storage, ai_service

    def check_upload(self, filename: str, content_type: Optional[str], data: bytes) -> None:
        name = (filename or "").lower()
        if not data:
            raise ApiError(400, "EMPTY_FILE", "Le fichier transmis est vide.")
        if len(data) > self.settings.max_upload_bytes:
            raise ApiError(413, "FILE_TOO_LARGE", "Le fichier dépasse la taille maximale acceptée.")
        if name.endswith(".pdf") or data[:5] == b"%PDF-" or (content_type or "").startswith("application/pdf"):
            raise ApiError(415, "PDF_NOT_ACCEPTED",
                           "Les fichiers PDF ne sont pas acceptés : transmettez la facture au format XML.")
        if not name.endswith(".xml") or (content_type or "").split(";")[0].strip() not in XML_TYPES:
            raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE",
                           "Seuls les fichiers .xml de type application/xml ou text/xml sont acceptés.")

    def validate_upload(self, filename: str, content_type: Optional[str], data: bytes,
                        target_profile_id: Optional[str] = None, access=None) -> tuple[str, dict]:
        from pipeline.validator import validate_document

        access = access or _LocalAccess(self.storage)
        storage = access.storage
        self.check_upload(filename, content_type, data)
        if target_profile_id is not None and target_profile_id not in V1_TARGETS:
            raise ApiError(422, "TARGET_PROFILE_INVALID", "Le profil demandé n'est pas un profil V1 accepté.")
        sha = hashlib.sha256(data).hexdigest()
        with storage.work_dir() as work:
            fd, tmp = tempfile.mkstemp(prefix="upload_", suffix=".xml", dir=str(work))
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            output = work / "reports"
            output.mkdir()
            # La copie JSON écrite par le moteur reste dans le dossier de travail de la requête : le rapport
            # persisté fait foi et la copie est supprimée à la fin, succès ou échec (aucun orphelin).
            result = validate_document(tmp, output_dir=str(output), service_context=_context(target_profile_id),
                                       settings=self.settings)
            report = {k: v for k, v in result.report.items() if k != "_filepath"}
            proposals = result.trace.correction_proposals
            report, anomaly = _with_ai(self.ai_service, self.settings.ai_analysis_enabled, tmp, report)
            saved = self._persist(storage, access, report, filename, sha, data, anomaly, proposals, result,
                                  target_profile_id)
        LOGGER.info("validation", extra={"edi_event": {"report_id": saved.report_id, "source": sha[:12],
                                                         "statut": report.get("statut")}})
        return saved.report_id, report

    def _persist(self, storage, access, report, filename, sha, data, anomaly, proposals, result, target):
        """Original, enregistrement SQLite (transaction unique) puis propositions X2, sous le verrou de
        l'original. Tout échec retire ce que la requête a créé et n'expose aucun identifiant."""
        owner = _owner_value(access)
        with source_lock(f"{storage.base}|{sha}"):
            created = storage.store_original_owned(sha, data)
            try:
                saved = self.repository.save_validation(report, source_filename=Path(filename).name,
                                                        source_sha256=sha, anomaly=anomaly, owner_session_id=owner)
            except BaseException:
                if created and not self._referenced(sha, access):
                    storage.remove_original(sha)
                LOGGER.error("persistence_failed", extra={"edi_event": {"source": sha[:12], "stage": "database"}})
                raise
            if proposals:
                try:
                    xsd_path = result.trace.schema_resolution.xsd_path if result.trace.schema_resolution else None
                    storage.save_proposals(saved.report_id, {
                        "source_sha256": sha, "target_profile_id": target, "validation_id": saved.validation_id,
                        "proposals": [proposal_to_storage(p, xsd_path) for p in proposals]})
                except BaseException:
                    storage.remove_proposals(saved.report_id)
                    self.repository.delete_new_validation(saved.report_id)
                    if created and not self._referenced(sha, access):
                        storage.remove_original(sha)
                    LOGGER.error("persistence_failed", extra={"edi_event": {"source": sha[:12],
                                                                            "stage": "proposals"}})
                    raise
        return saved

    def _referenced(self, sha: str, access) -> bool:
        return self.repository.source_referenced(sha, access.owner if access.session_id else UNSCOPED)


class ReportService:
    def __init__(self, repository: ReportRepository, storage: PrivateStorage) -> None:
        self.repository, self.storage = repository, storage

    def get_report(self, report_id: str, access=None) -> dict:
        access = access or _LocalAccess(self.storage)
        report = self.repository.get_report(report_id, access.owner) if valid_report_id(report_id) else None
        if report is None:
            raise ApiError(404, "REPORT_NOT_FOUND", "Aucun rapport ne correspond à cet identifiant.")
        return report

    def get_json_bytes(self, report_id: str, access=None) -> bytes:
        access = access or _LocalAccess(self.storage)
        self.get_report(report_id, access)
        return self.repository.get_json_bytes(report_id, access.owner)

    def get_pdf_path(self, report_id: str, access=None) -> Path:
        from pipeline.report_pdf import PdfReportError, generate_pdf_report
        access = access or _LocalAccess(self.storage)
        report = self.get_report(report_id, access)
        path = access.storage.pdf_path(report_id)
        if not path.is_file():
            try:
                generate_pdf_report(report, path)
            except PdfReportError as exc:
                raise ApiError(500, "PDF_GENERATION_FAILED", "Le rapport PDF n'a pas pu être généré.") from exc
        return path


class ComparisonService:
    def __init__(self, repository: ReportRepository) -> None:
        self.repository = repository

    def compare(self, left_id: str, right_id: str, access=None) -> dict:
        owner = access.owner if access is not None else UNSCOPED
        # Chacun des deux rapports est contrôlé dans la portée de la requête.
        left = self.repository.get_report(left_id, owner) if valid_report_id(left_id) else None
        right = self.repository.get_report(right_id, owner) if valid_report_id(right_id) else None
        if left is None or right is None:
            raise ApiError(404, "REPORT_NOT_FOUND", "Au moins un des deux rapports est introuvable.")
        from database.repository import compare_report_dicts
        return compare_report_dicts(left_id, right_id, left, right).to_public_dict()


class CorrectionService:
    def __init__(self, settings: Settings, repository: ReportRepository, storage: PrivateStorage,
                 ai_service: Any = None) -> None:
        self.settings, self.repository, self.storage, self.ai_service = settings, repository, storage, ai_service

    def capability(self) -> dict:
        s = self.settings
        return {"enabled": s.xml_correction_enabled, "apply_enabled": s.xml_correction_apply_enabled,
                "bulk_enabled": s.xml_correction_bulk_apply_enabled}

    def list(self, report_id: str, access=None) -> dict:
        access = access or _LocalAccess(self.storage)
        report = self.repository.get_report(report_id, access.owner) if valid_report_id(report_id) else None
        if report is None:
            raise ApiError(404, "REPORT_NOT_FOUND", "Aucun rapport ne correspond à cet identifiant.")
        validation = self.repository.get_validation(report_id, access.owner) or {}
        sha = validation.get("source_sha256")
        runs = access.storage.runs_for_source(sha) if sha else []
        return {"report_id": report_id, "source_sha256": sha, "capability": self.capability(),
                "corrections_proposees": list(report.get("corrections_proposees") or []) if self.settings.xml_correction_enabled else [],
                "runs": runs if self.settings.xml_correction_enabled else []}

    def apply(self, report_id: str, correction_ids: list, source_sha256: str, confirm_destructive: bool,
              apply_all_safe: bool, access=None) -> dict:
        from pipeline.validator import validate_document
        from pipeline.xml_correction import CorrectionRefused, apply_corrections, rollback_run

        access = access or _LocalAccess(self.storage)
        storage = access.storage
        if not self.settings.xml_correction_enabled:
            raise ApiError(403, "CORRECTION_DISABLED", "La correction assistée n'est pas activée.")
        if self.repository.get_report(report_id, access.owner) is None if valid_report_id(report_id) else True:
            raise ApiError(404, "REPORT_NOT_FOUND", "Aucun rapport ne correspond à cet identifiant.")
        stored = storage.load_proposals(report_id)
        if stored is None:
            raise ApiError(409, "NO_PROPOSAL", "Aucune proposition de correction n'est conservée pour ce rapport.")
        if stored["source_sha256"] != source_sha256:
            raise ApiError(409, "SOURCE_CHANGED", "Le document source ne correspond plus aux propositions.")
        proposals = [proposal_from_storage(p) for p in stored["proposals"]]
        xsd_path = stored["proposals"][0]["xsd_path"]
        original = storage.original_path(source_sha256)
        if not original.is_file():
            raise ApiError(409, "SOURCE_UNAVAILABLE", "Le document source n'est plus disponible.")
        target = stored.get("target_profile_id")

        def revalidate(candidate, out, link):
            return validate_document(str(candidate), output_dir=str(out), service_context=_context(target),
                                     settings=self.settings, correction_link=link)
        codes = {"CORRECTION_DISABLED": 403, "CORRECTION_APPLY_DISABLED": 403, "CORRECTION_BULK_DISABLED": 403,
                 "CORRECTION_UNKNOWN": 422, "NO_CORRECTION_SELECTED": 422, "CORRECTION_SUGGESTION_ONLY": 422,
                 "DESTRUCTIVE_CONFIRMATION_REQUIRED": 422}
        try:
            run = apply_corrections(original, proposals, correction_ids, expected_source_sha256=source_sha256,
                                    settings=self.settings, revalidate=revalidate, xsd_path=xsd_path,
                                    bulk=apply_all_safe, confirm_destructive=confirm_destructive,
                                    storage_dir=storage.corrected_dir, base_dir=storage.base,
                                    original_ref=f"originals/{source_sha256}.xml")
        except CorrectionRefused as exc:
            raise ApiError(codes.get(exc.code, 409), exc.code, _refusal_message(exc.code)) from None
        report = {k: v for k, v in run.revalidation_report.items() if k != "_filepath"}
        candidate_sha = run.candidate_sha256
        candidate_path = storage.candidate_path(run.run_id)
        anomaly = None
        try:
            if candidate_path is not None:
                report, anomaly = _with_ai(self.ai_service, self.settings.ai_analysis_enabled, str(candidate_path),
                                           report)
            saved = self.repository.save_validation(report, source_filename=Path(run.candidate_ref).name,
                                                    source_sha256=candidate_sha,
                                                    parent_validation_id=stored["validation_id"],
                                                    correction_run_id=run.run_id, anomaly=anomaly,
                                                    owner_session_id=_owner_value(access))
        except BaseException:
            # Aucun faux succès : l'exécution non enregistrée est retirée (dossier et journal), l'original reste.
            rollback_run(storage.corrected_dir, run)
            LOGGER.error("persistence_failed", extra={"edi_event": {"run_id": run.run_id, "stage": "database"}})
            raise
        return {"run_id": run.run_id, "revalidation_status": run.status, "report_id": saved.report_id,
                "report_ref": run.revalidation_report_ref, "fichier_corrige": run.candidate_ref,
                "corrected_sha256": candidate_sha,
                "corrections_appliquees": [a.to_public_dict() for a in run.applied]}

    def candidate(self, run_id: str, access=None) -> Path:
        access = access or _LocalAccess(self.storage)
        if not self.settings.xml_correction_enabled:
            raise ApiError(403, "CORRECTION_DISABLED", "La correction assistée n'est pas activée.")
        path = access.storage.candidate_path(run_id)
        if path is not None and access.session_id is not None:
            # Mode public : le fichier corrigé suit les droits de la validation qui l'a produit.
            exists, owner = self.repository.run_owner(run_id) if valid_run_id(run_id) else (False, None)
            if not exists or owner != access.session_id:
                path = None
        if path is None:
            raise ApiError(404, "CANDIDATE_NOT_FOUND", "Aucun XML corrigé ne correspond à cet identifiant.")
        return path


_REFUSALS = {
    "SOURCE_CHANGED": "Le document source a changé depuis les propositions.",
    "CORRECTION_STALE": "Le bloc concerné a changé : la proposition n'est plus applicable.",
    "CORRECTION_CONFLICT": "Les corrections choisies portent sur le même bloc.",
    "CORRECTION_ALREADY_APPLIED": "Cette correction a déjà été appliquée à ce document.",
    "CONCURRENT_CORRECTION": "Une correction de ce document est déjà en cours.",
    "NO_SAFE_CORRECTION": "Aucune correction sûre n'est applicable automatiquement.",
    "CORRECTION_SUGGESTION_ONLY": "Cette proposition est une suggestion : elle ne peut pas être appliquée.",
    "DESTRUCTIVE_CONFIRMATION_REQUIRED": "Une suppression exige une confirmation explicite.",
    "CORRECTION_UNKNOWN": "Identifiant de correction inconnu pour ce rapport.",
    "NO_CORRECTION_SELECTED": "Aucune correction n'a été choisie.",
    "CORRECTION_APPLY_DISABLED": "L'application des corrections n'est pas activée.",
    "CORRECTION_BULK_DISABLED": "L'application groupée n'est pas activée.",
}


def _refusal_message(code: str) -> str:
    return _REFUSALS.get(code, "La correction n'a pas pu être appliquée.")
