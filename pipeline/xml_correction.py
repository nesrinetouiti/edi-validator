"""X2 — correction assistée XML : propositions, préconditions, application sûre.

Chaîne : erreur XSD → cause probable → proposition → préconditions → action
utilisateur → XML candidat séparé → revalidation complète par l'orchestrateur
unique → nouveau rapport lié. L'original n'est jamais modifié ; un candidat ne
devient jamais « conforme » par lui-même : seul son nouveau rapport peut le dire.

Seules des opérations structurelles qui conservent toutes les valeurs sont
applicables (réordonnancement d'un bloc de la liste blanche, déplacement d'une
balise unique, suppression confirmée d'une balise vide non autorisée). Une
balise manquante n'est jamais ajoutée avec une valeur inventée : c'est une
suggestion avec un extrait à compléter. Aucune correction de TVA, de total, de
devise, de pays ni d'aucune valeur métier.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import tempfile
import threading
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence

from lxml import etree

from config.settings import Settings
from pipeline.correction_models import (
    MANUAL_REVIEW_REQUIRED,
    REORDER_BLOCK_WHITELIST,
    REVALIDATED,
    REVALIDATION_FAILED,
    SNIPPET_NOTE,
    AppliedCorrection,
    CorrectionConfidence,
    CorrectionPrecondition,
    CorrectionProposal,
    CorrectionType,
)
from pipeline.xsd_advanced import X1Context, build_snippet, path_segments, project_path, schema_child_order, public_zone

LOGGER = logging.getLogger("edi.corrections")
V1_PROFILE_IDS = frozenset({
    "AIFE_BASE_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE",
    "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE", "CII_D16B_INVOICE",
})
DEFAULT_STORAGE_DIR = Path("reports") / "corrected_xml"
RUN_MANIFEST = "run.json"
JOURNAL = "journal.json"


class CorrectionRefused(RuntimeError):
    """Refus contrôlé (`code` stable) : rien n'est écrit, l'original reste intact."""

    def __init__(self, code: str, detail: Optional[str] = None) -> None:
        self.code = code
        super().__init__(code if detail is None else f"{code} ({detail})")


@dataclass(frozen=True)
class CorrectionContext:
    """Contexte réellement résolu du document original (jamais deviné ici)."""

    profile_id: Optional[str]
    document_type: Optional[str]
    syntax: Optional[str]
    xsd_used: Optional[str]
    xsd_path: Optional[str]
    schema_ref: Optional[str]
    ruleset_used: tuple = ()


@dataclass(frozen=True)
class CorrectionRun:
    run_id: str
    status: str
    applied: tuple
    candidate_ref: str
    candidate_sha256: str
    revalidation_report: dict
    revalidation_report_ref: Optional[str]

    def to_public_dict(self) -> dict:
        return {"run_id": self.run_id, "revalidation_status": self.status,
                "corrections_appliquees": [a.to_public_dict() for a in self.applied],
                "fichier_corrige": self.candidate_ref, "corrected_sha256": self.candidate_sha256,
                "revalidation_report_ref": self.revalidation_report_ref}


# ---------------------------------------------------------------------------
# Lecture sûre et navigation
# ---------------------------------------------------------------------------

def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _secure_parse(path: Path | str) -> etree._ElementTree:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=False,
                             huge_tree=False, load_dtd=False)
    tree = etree.parse(str(path), parser)
    if tree.docinfo.doctype or tree.docinfo.internalDTD is not None:
        raise CorrectionRefused("DOCTYPE_REFUSED")
    return tree


def _prefix_maps(schema: Any) -> tuple[dict, dict]:
    to_uri = {p: u for p, u in schema.namespaces.items() if p}
    to_prefix = {u: p for p, u in to_uri.items()}
    return to_uri, to_prefix


def _find_node(root: etree._Element, path: str, to_uri: Mapping[str, str]) -> Optional[etree._Element]:
    segments = path_segments(path)
    if not segments or etree.QName(root).localname != segments[0][1]:
        return None
    node = root
    for prefix, local, index in segments[1:]:
        uri = to_uri.get(prefix) if prefix else etree.QName(root).namespace
        if uri is None:
            return None
        matches = [c for c in node if isinstance(c.tag, str) and c.tag == f"{{{uri}}}{local}"]
        position = (index or 1) - 1
        if position >= len(matches) or (index is None and len(matches) != 1):
            return None
        node = matches[position]
    return node


def _child_names(node: etree._Element, to_prefix: Mapping[str, str]) -> Optional[list[str]]:
    names = []
    for child in node:
        if not isinstance(child.tag, str):
            return None  # commentaire ou instruction : réordonnancement non sûr
        q = etree.QName(child)
        prefix = to_prefix.get(q.namespace)
        if prefix is None:
            return None
        names.append(f"{prefix}:{q.localname}")
    if (node.text or "").strip() or any((c.tail or "").strip() for c in node):
        return None  # contenu mixte
    return names


def node_fingerprint(node: etree._Element) -> str:
    return hashlib.sha256(etree.tostring(node, method="c14n")).hexdigest()


def _stable_target(names: Sequence[str], order: Sequence[str]) -> Optional[list[int]]:
    if any(n not in order for n in names):
        return None
    return sorted(range(len(names)), key=lambda i: (order.index(names[i]), i))


def _single_move(current: list[int], target: list[int]) -> bool:
    for i in range(len(current)):
        rest = current[:i] + current[i + 1:]
        for j in range(len(current)):
            if rest[:j] + [current[i]] + rest[j:] == target:
                return True
    return False


def _correction_id(source_sha256: str, kind: CorrectionType, path: str, found: Optional[str],
                   expected: Optional[str]) -> str:
    seed = "|".join([source_sha256, kind.value, path, found or "", expected or ""])
    return "corr-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Propositions
# ---------------------------------------------------------------------------

def _messages(kind: CorrectionType, parent: str, found: Optional[str], expected: Optional[str],
              xsd_used: Optional[str]) -> str:
    schema = xsd_used or "du profil"
    return {
        CorrectionType.REORDER_BLOCK: (
            f"Les éléments du bloc {parent} ne suivent pas l’ordre du schéma {schema} : ils peuvent "
            f"être réordonnés sans modifier leur contenu."),
        CorrectionType.MOVE_TAG: (
            f"La balise {found} n’est pas à sa place dans {parent} : elle peut être déplacée à la "
            f"position prévue par le schéma {schema}, sans modifier son contenu."),
        CorrectionType.ADD_TAG: (
            f"La balise obligatoire {expected} est absente de {parent} : elle doit être ajoutée avec "
            f"une valeur réelle, qui ne peut pas être déduite automatiquement."),
        CorrectionType.REMOVE_TAG: (
            f"La balise vide {found} n’est pas autorisée dans {parent} : elle peut être supprimée "
            f"après confirmation explicite."),
        CorrectionType.ROOT_STRUCTURE_HINT: (
            f"La structure principale du document ne respecte pas l’ordre du schéma {schema} : "
            f"corriger d’abord l’erreur la plus haute, puis revalider le document."),
        CorrectionType.FALLBACK_MANUAL_REVIEW: (
            "Aucune correction automatique sûre n’est possible pour cette erreur : une revue manuelle "
            "est nécessaire."),
    }[kind]


def propose_corrections(source_path: Path | str, xsd_errors: Iterable[Any],
                        context: CorrectionContext) -> tuple[CorrectionProposal, ...]:
    """Propositions pour les erreurs XSD `IRR_SYNTAX` d'un document d'un profil V1
    réellement résolu. Profil inconnu, schéma illisible : aucune proposition."""
    if context.profile_id not in V1_PROFILE_IDS or not context.document_type or not context.syntax:
        return ()
    errors = [e for e in xsd_errors if getattr(e, "code", None) == "IRR_SYNTAX"]
    if not errors:
        return ()
    source_sha = file_sha256(source_path)
    schema = None
    if context.xsd_path and os.path.isfile(project_path(context.xsd_path)):
        try:
            from pipeline.xsd_validator import _load_schema
            schema = _load_schema(str(project_path(context.xsd_path)))
        except Exception:
            schema = None
    tree = _secure_parse(source_path)
    root = tree.getroot()
    to_uri, to_prefix = _prefix_maps(schema) if schema is not None else ({}, {})
    x1 = X1Context(context.profile_id, context.document_type, context.syntax, context.xsd_used, context.xsd_path)

    proposals = []
    for error in errors:
        proposals.append(_propose_one(error, source_sha, context, schema, root, to_uri, to_prefix, x1))
    return _with_conflicts(tuple(proposals))


def _propose_one(error, source_sha, context, schema, root, to_uri, to_prefix, x1) -> CorrectionProposal:
    path = getattr(error, "path", "") or ""
    category = getattr(error, "categorie_xsd", None)
    found = getattr(error, "found_tag", None)
    expected = getattr(error, "expected_tag", None)
    segments = path_segments(path)
    parent_name = (f"{segments[-1][0]}:{segments[-1][1]}" if segments and segments[-1][0]
                   else (segments[-1][1] if segments else path))
    base = dict(profile_id=context.profile_id, document_type=context.document_type, syntax=context.syntax,
                schema_ref=context.schema_ref, xsd_used=context.xsd_used, ruleset_used=tuple(context.ruleset_used),
                path=path, found=found, expected=expected)

    def make(kind, confidence, *, snippet=None, fingerprint=None, destructive=False, auto=False, target=()):
        precondition = CorrectionPrecondition(
            source_sha256=source_sha, profile_id=context.profile_id, document_type=context.document_type,
            syntax=context.syntax, xsd_used=context.xsd_used, parent_path=path or None,
            expected_node_fingerprint=fingerprint)
        return CorrectionProposal(
            correction_id=_correction_id(source_sha, kind, path, found, expected), type=kind,
            confidence=confidence, message=_messages(kind, parent_name, found, expected, context.xsd_used),
            snippet=snippet, preconditions=(precondition,), note=SNIPPET_NOTE if snippet else None,
            destructive=destructive, auto_applicable=auto, target_order=tuple(target), **base)

    fallback = make(CorrectionType.FALLBACK_MANUAL_REVIEW, CorrectionConfidence.FALLBACK)
    if context.syntax != "UBL" or schema is None:
        return fallback  # aucune correction UBL sur du CII ; schéma requis
    if category == "XSD_ROOT_STRUCTURE" or len(segments) == 1:
        return make(CorrectionType.ROOT_STRUCTURE_HINT, CorrectionConfidence.LOW)
    if category not in ("XSD_WRONG_ORDER", "XSD_MISSING_REQUIRED_TAG", "XSD_UNEXPECTED_TAG"):
        return fallback
    node = _find_node(root, path, to_uri)
    order = schema_child_order(schema, path)
    if node is None or order is None:
        return fallback
    names = _child_names(node, to_prefix)
    if names is None:
        return fallback
    fingerprint = node_fingerprint(node)

    # 1. Balise trouvée inconnue du bloc pour ce schéma : seule une balise vide et
    #    unique peut être retirée (après confirmation) ; sinon revue manuelle.
    if found and found not in order:
        candidates = [c for c, n in zip(node, names) if n == found]
        if len(candidates) == 1 and not candidates[0].attrib and len(candidates[0]) == 0 \
                and not (candidates[0].text or "").strip():
            return make(CorrectionType.REMOVE_TAG, CorrectionConfidence.MEDIUM, fingerprint=fingerprint,
                        destructive=True, auto=True, target=(found,))
        return fallback

    # 2. Balise attendue absente du bloc : ajout suggéré, jamais appliqué (valeur inconnue).
    if expected and expected not in names:
        if expected not in order:
            return fallback
        zone = public_zone(path, x1)
        snippet = build_snippet(error, zone, x1, schema) if zone is not None else None
        return make(CorrectionType.ADD_TAG, CorrectionConfidence.MEDIUM, snippet=snippet, fingerprint=fingerprint)

    # 3. Toutes les balises du bloc sont connues : l'ordre complet du schéma exécuté
    #    donne la cible. Déplacement unique (balises trouvée et attendue fiables) ou
    #    réordonnancement d'un bloc de la liste blanche ; jamais de suppression.
    if not found:
        return fallback  # balise trouvée ambiguë : aucune correction
    target = _stable_target(names, order)
    current = list(range(len(names)))
    if target is None or target == current:
        return fallback
    if expected and _single_move(current, target) and names.count(found) == 1:
        return make(CorrectionType.MOVE_TAG, CorrectionConfidence.HIGH, fingerprint=fingerprint,
                    auto=True, target=target)
    if parent_name in REORDER_BLOCK_WHITELIST:
        return make(CorrectionType.REORDER_BLOCK, CorrectionConfidence.HIGH, fingerprint=fingerprint,
                    auto=True, target=target)
    return fallback


def _with_conflicts(proposals: tuple) -> tuple:
    """Deux propositions applicables sur un même bloc, ou sur un bloc et l'un de ses
    descendants, sont en conflit : l'application groupée est alors bloquée."""
    applicable = [p for p in proposals if p.auto_applicable]
    conflicts = {p.correction_id: [] for p in proposals}
    for a in applicable:
        for b in applicable:
            if a is b:
                continue
            pa, pb = a.path.rstrip("/"), b.path.rstrip("/")
            if pa == pb or pb.startswith(pa + "/") or pa.startswith(pb + "/"):
                conflicts[a.correction_id].append(b.correction_id)
    return tuple(replace(p, conflicts_with=tuple(sorted(set(conflicts[p.correction_id])))) for p in proposals)


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

_LOCK = threading.Lock()
_IN_PROGRESS: set = set()
# Le journal est commun à toutes les sources d'un stockage : sa lecture et sa réécriture sont sérialisées dans le
# processus (deux corrections simultanées sur des sources différentes perdaient sinon l'entrée de l'une, ce qui
# permettait d'appliquer deux fois la même correction ; constaté lors de la campagne sécurité du 2026-11-22).
_JOURNAL_LOCK = threading.Lock()


def _progress_key(storage_dir: Path | str, source_sha: str) -> tuple[str, str]:
    """Clé du garde « correction en cours » : un même original dans un même stockage. Le verrou fichier et le
    journal sont déjà propres au stockage ; deux stockages isolés (sessions distinctes) ne se bloquent donc pas,
    même pour un contenu identique."""
    return str(Path(storage_dir).resolve()), source_sha


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _portable(path: Path, base: Path) -> str:
    try:
        rel = path.resolve().relative_to(base.resolve())
    except ValueError:
        rel = Path(path.name)
    return rel.as_posix()


def select_for_application(proposals: Sequence[CorrectionProposal], selected_ids: Sequence[str], *,
                           settings: Settings, bulk: bool, confirm_destructive: bool) -> list:
    """Contrôle des indicateurs, de la sélection et des confirmations (aucune écriture)."""
    if not settings.xml_correction_enabled:
        raise CorrectionRefused("CORRECTION_DISABLED")
    if not settings.xml_correction_apply_enabled:
        raise CorrectionRefused("CORRECTION_APPLY_DISABLED")
    by_id = {p.correction_id: p for p in proposals}
    if bulk:
        if not settings.xml_correction_bulk_apply_enabled:
            raise CorrectionRefused("CORRECTION_BULK_DISABLED")
        applicable = [p for p in proposals if p.auto_applicable]
        if any(p.conflicts_with for p in applicable):
            raise CorrectionRefused("CORRECTION_CONFLICT")
        chosen = [p for p in applicable if p.bulk_eligible]
        if not chosen:
            raise CorrectionRefused("NO_SAFE_CORRECTION")
        return chosen
    if not selected_ids:
        raise CorrectionRefused("NO_CORRECTION_SELECTED")
    chosen = []
    for cid in dict.fromkeys(selected_ids):
        proposal = by_id.get(cid)
        if proposal is None:
            raise CorrectionRefused("CORRECTION_UNKNOWN")
        if not proposal.auto_applicable or proposal.confidence in (CorrectionConfidence.LOW,
                                                                   CorrectionConfidence.FALLBACK):
            raise CorrectionRefused("CORRECTION_SUGGESTION_ONLY")
        if proposal.destructive and not confirm_destructive:
            raise CorrectionRefused("DESTRUCTIVE_CONFIRMATION_REQUIRED")
        chosen.append(proposal)
    ids = {p.correction_id for p in chosen}
    if any(set(p.conflicts_with) & ids for p in chosen):
        raise CorrectionRefused("CORRECTION_CONFLICT")
    return chosen


def _apply_one(root: etree._Element, proposal: CorrectionProposal, to_uri, to_prefix) -> tuple[str, str, str]:
    node = _find_node(root, proposal.path, to_uri)
    if node is None:
        raise CorrectionRefused("CORRECTION_TARGET_NOT_FOUND")
    fingerprint = proposal.preconditions[0].expected_node_fingerprint
    if fingerprint is None or node_fingerprint(node) != fingerprint:
        raise CorrectionRefused("CORRECTION_STALE")
    names = _child_names(node, to_prefix)
    if names is None:
        raise CorrectionRefused("CORRECTION_STALE")
    children = list(node)
    if proposal.type in (CorrectionType.REORDER_BLOCK, CorrectionType.MOVE_TAG):
        target = list(proposal.target_order)
        if sorted(target) != list(range(len(children))):
            raise CorrectionRefused("CORRECTION_STALE")
        tails = [c.tail for c in children]
        before = ", ".join(names)
        for child in children:
            node.remove(child)
        for position, index in enumerate(target):
            child = children[index]
            child.tail = tails[position]
            node.append(child)
        after = ", ".join(names[i] for i in target)
        return proposal.path, before, after
    if proposal.type is CorrectionType.REMOVE_TAG:
        (tag,) = proposal.target_order
        victims = [c for c, n in zip(children, names) if n == tag]
        if len(victims) != 1:
            raise CorrectionRefused("CORRECTION_STALE")
        victim = victims[0]
        previous = victim.getprevious()
        if previous is not None:
            previous.tail = victim.tail
        else:
            node.text = victim.tail
        node.remove(victim)
        return f"{proposal.path}/{tag}", tag, None
    raise CorrectionRefused("CORRECTION_SUGGESTION_ONLY")


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def apply_corrections(
    source_path: Path | str,
    proposals: Sequence[CorrectionProposal],
    selected_ids: Sequence[str] = (),
    *,
    expected_source_sha256: str,
    settings: Settings,
    revalidate: Callable[[Path, Path, dict], Any],
    xsd_path: str,
    bulk: bool = False,
    confirm_destructive: bool = False,
    storage_dir: Path | str = DEFAULT_STORAGE_DIR,
    base_dir: Path | str = ".",
    original_ref: Optional[str] = None,
) -> CorrectionRun:
    """Applique les corrections choisies à une copie, revalide le candidat et
    retourne l'exécution. `revalidate(candidat, dossier_rapport, lien)` doit appeler
    l'orchestrateur canonique (avec `correction_link=lien`) et rendre son
    `DocumentValidation`."""
    source_path, storage_dir, base_dir = Path(source_path), Path(storage_dir), Path(base_dir)
    chosen = select_for_application(proposals, selected_ids, settings=settings, bulk=bulk,
                                    confirm_destructive=confirm_destructive)
    source_sha = expected_source_sha256
    key = _progress_key(storage_dir, source_sha)
    with _LOCK:
        if key in _IN_PROGRESS:
            raise CorrectionRefused("CONCURRENT_CORRECTION")
        _IN_PROGRESS.add(key)
    lock = storage_dir / "locks" / f"{source_sha}.lock"
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.close(os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            raise CorrectionRefused("CONCURRENT_CORRECTION") from None
        try:
            return _apply_locked(source_path, chosen, source_sha, revalidate, storage_dir,
                                 base_dir, original_ref, xsd_path)
        finally:
            try:
                os.remove(str(lock))
            except OSError:
                pass
    finally:
        with _LOCK:
            _IN_PROGRESS.discard(key)


def rollback_run(storage_dir: Path | str, run: "CorrectionRun", wait_seconds: float = 5.0) -> bool:
    """Compensation : retire une exécution dont l'enregistrement a échoué (dossier `run-…` et entrées du
    journal ajoutées par elle), sous le même verrou que l'application. Seuls les fichiers de cette exécution
    sont touchés ; l'original et les autres exécutions restent intacts. Retourne True si le retrait a eu lieu."""
    import time

    storage_dir = Path(storage_dir)
    if not run.applied or not run.run_id.startswith("run-"):
        return False
    source_sha = run.applied[0].source_sha256
    key = _progress_key(storage_dir, source_sha)
    deadline = time.monotonic() + wait_seconds
    while True:
        with _LOCK:
            if key not in _IN_PROGRESS:
                _IN_PROGRESS.add(key)
                break
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    lock = storage_dir / "locks" / f"{source_sha}.lock"
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.close(os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            return False
        try:
            journal_path = storage_dir / JOURNAL
            with _JOURNAL_LOCK:
                journal = _read_json(journal_path, {})
                entries = list(journal.get(source_sha, []))
                for applied in run.applied:
                    if applied.correction_id in entries:
                        entries.remove(applied.correction_id)
                if entries:
                    journal[source_sha] = entries
                else:
                    journal.pop(source_sha, None)
                _atomic_write(journal_path, json.dumps(journal, ensure_ascii=False, indent=2).encode("utf-8"))
            run_dir = storage_dir / run.run_id
            if run_dir.is_dir() and run_dir.resolve().parent == storage_dir.resolve():
                shutil.rmtree(run_dir)
            LOGGER.warning("correction_run_rolled_back", extra={"edi_event": {"run_id": run.run_id,
                                                                              "source": source_sha[:12]}})
            return True
        finally:
            try:
                os.remove(str(lock))
            except OSError:
                pass
    finally:
        with _LOCK:
            _IN_PROGRESS.discard(key)


def _apply_locked(source_path, chosen, source_sha, revalidate, storage_dir, base_dir, original_ref, xsd_path):
    if file_sha256(source_path) != source_sha:
        raise CorrectionRefused("SOURCE_CHANGED")
    for proposal in chosen:
        pre = proposal.preconditions[0]
        if pre.source_sha256 != source_sha:
            raise CorrectionRefused("SOURCE_CHANGED")
    journal_path = storage_dir / JOURNAL
    with _JOURNAL_LOCK:
        already = set(_read_json(journal_path, {}).get(source_sha, []))
    if any(p.correction_id in already for p in chosen):
        raise CorrectionRefused("CORRECTION_ALREADY_APPLIED")

    from pipeline.xsd_validator import _load_schema
    if not xsd_path or not os.path.isfile(project_path(xsd_path)):
        raise CorrectionRefused("SCHEMA_UNAVAILABLE")
    schema = _load_schema(str(project_path(xsd_path)))
    to_uri, to_prefix = _prefix_maps(schema)
    original_bytes = source_path.read_bytes()
    tree = _secure_parse(source_path)
    root = tree.getroot()
    changes = []
    for proposal in sorted(chosen, key=lambda p: (-len(path_segments(p.path)), p.correction_id)):
        changes.append((proposal, _apply_one(root, proposal, to_uri, to_prefix)))
    output = etree.tostring(tree, xml_declaration=True, encoding="UTF-8")

    run_id = "run-" + uuid.uuid4().hex[:20]
    run_dir = storage_dir / run_id
    candidate = run_dir / f"{source_path.stem}.corrige.xml"
    _atomic_write(candidate, output)
    if source_path.read_bytes() != original_bytes:  # garde-fou : l'original n'est jamais touché
        raise CorrectionRefused("ORIGINAL_MODIFIED")
    candidate_sha = hashlib.sha256(output).hexdigest()
    candidate_ref = _portable(candidate, base_dir)

    link = {"correction_run_id": run_id, "original_sha256": source_sha, "corrected_sha256": candidate_sha,
            "fichier_corrige": candidate_ref}
    reval = revalidate(candidate, run_dir / "rapport", link)
    report = reval.report
    original = chosen[0].preconditions[0]
    if report.get("xsd_status") != "PASSED" or report.get("processing_status") == "TECHNICAL_FAILURE":
        status = REVALIDATION_FAILED
    elif (report.get("profile_id"), report.get("syntax")) != (original.profile_id, original.syntax) or \
            report.get("document_type") != original.document_type:
        status = MANUAL_REVIEW_REQUIRED
    else:
        status = REVALIDATED
    report_path = report.get("_filepath")
    report_ref = _portable(Path(report_path), base_dir) if report_path else None
    applied_at = _utc()
    applied = tuple(AppliedCorrection(
        correction_id=p.correction_id, type=p.type, confidence=p.confidence, profile_id=p.profile_id,
        document_type=p.document_type, syntax=p.syntax, xsd_used=p.xsd_used, target=target,
        from_value=before, to_value=after, original_ref=original_ref or source_path.name,
        applied_at=applied_at, source_sha256=source_sha, output_sha256=candidate_sha,
        output_ref=candidate_ref, revalidation_report_ref=report_ref, revalidation_status=status,
    ) for p, (target, before, after) in changes)

    manifest = {"run_id": run_id, "created_at": applied_at, "source_sha256": source_sha,
                "candidate": candidate_ref, "candidate_sha256": candidate_sha, "status": status,
                "revalidation_report_ref": report_ref,
                "corrections_appliquees": [a.to_public_dict() for a in applied]}
    _atomic_write(run_dir / RUN_MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    with _JOURNAL_LOCK:  # relecture sous verrou : les entrées écrites entre-temps pour d'autres sources sont gardées
        journal = _read_json(journal_path, {})
        journal.setdefault(source_sha, []).extend(p.correction_id for p in chosen)
        _atomic_write(journal_path, json.dumps(journal, ensure_ascii=False, indent=2).encode("utf-8"))
    LOGGER.info("correction_run", extra={"edi_event": {
        "run_id": run_id, "source": source_sha[:12], "candidate": candidate_sha[:12], "status": status,
        "corrections": [(p.correction_id, p.type.value) for p in chosen]}})
    return CorrectionRun(run_id, status, applied, candidate_ref, candidate_sha, report, report_ref)


# ---------------------------------------------------------------------------
# Rétention
# ---------------------------------------------------------------------------

def purge_expired_runs(storage_dir: Path | str, retention_days: int, now: Optional[datetime] = None) -> list:
    """Supprime les exécutions plus anciennes que la rétention (candidats et rapports
    de revalidation, y compris les échecs conservés pour audit). Ne touche ni aux
    originaux, ni au journal, ni aux exécutions récentes. Retourne les run_id supprimés."""
    storage_dir = Path(storage_dir)
    if retention_days < 0:
        raise ValueError("RETENTION_INVALID")
    now = now or datetime.now(timezone.utc)
    removed = []
    for run_dir in sorted(p for p in storage_dir.glob("run-*") if p.is_dir()):
        manifest = _read_json(run_dir / RUN_MANIFEST, None)
        if not isinstance(manifest, dict) or "created_at" not in manifest:
            continue
        created = datetime.fromisoformat(manifest["created_at"].replace("Z", "+00:00"))
        if now - created > timedelta(days=retention_days):
            shutil.rmtree(run_dir)
            removed.append(run_dir.name)
    return removed


# ---------------------------------------------------------------------------
# Contrat de présentation (R32) : cinq actions, contexte, cartes
# ---------------------------------------------------------------------------

UI_ACTIONS = ("Voir extrait XML", "Appliquer cette correction", "Appliquer toutes les corrections sûres",
              "Télécharger XML corrigé", "Ignorer les corrections")


def correction_presentation(report: Mapping[str, Any], settings: Settings,
                            proposals: Optional[Sequence[CorrectionProposal]] = None,
                            run: Optional[CorrectionRun] = None) -> dict:
    """Section « Corrections proposées » : données seulement, aucun calcul métier.
    Le bouton groupé n'est proposé qu'avec l'indicateur groupé, des corrections sûres
    et aucun conflit ; une suppression exige une confirmation."""
    public = list(report.get("corrections_proposees") or [])
    cards = []
    for item in public:
        cards.append({
            "id": item["id"], "type": item["type"], "confiance": item["confiance"], "message": item["message"],
            "chemin": item["chemin"], "extrait_xml": item["extrait_xml"], "note": item["note"],
            "applicable": bool(item["auto_applicable"] and settings.xml_correction_apply_enabled),
            "destructive": item["destructive"], "confirmation_requise": bool(item["destructive"]),
        })
    bulk = False
    if proposals is not None and settings.xml_correction_bulk_apply_enabled:
        applicable = [p for p in proposals if p.auto_applicable]
        bulk = bool([p for p in applicable if p.bulk_eligible]) and not any(p.conflicts_with for p in applicable)
    context = {"profile_id": report.get("profile_id"), "document_type": report.get("document_type"),
               "syntax": report.get("syntax"), "xsd_used": report.get("xsd_used"),
               "ruleset_used": list(report.get("ruleset_used") or [])}
    return {
        "titre": "Corrections proposées", "actions": list(UI_ACTIONS), "contexte": context,
        "propositions": cards, "application_groupee_disponible": bulk,
        "telechargement_disponible": bool(run is not None or report.get("xml_corrige_disponible")),
        "fichier_corrige": run.candidate_ref if run is not None else report.get("fichier_corrige"),
    }
