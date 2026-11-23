"""Mission sécurité (2026-11-22) — mode local préservé, mode public sans compte : sessions anonymes côté serveur,
droits par ressource, CSRF et origine, HTTPS, Host, en-têtes, limites, quotas, rétention, échecs de persistance
sans faux succès ni résidu, isolation X2, lanceur refusant les configurations dangereuses.

Toutes les données sont synthétiques et écrites dans des dossiers temporaires dédiés."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from api.main import create_app
from api.security import (SESSION_COOKIE, RateLimit, SecurityConfig, SecurityConfigError, origin_allowed,
                          resolve_client)
from config.settings import Settings

ROOT = Path(__file__).resolve().parent.parent
OK = ROOT / "tests" / "manual_validation" / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml"
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"}
X2_ALL = Settings(xml_correction_enabled=True, xml_correction_apply_enabled=True,
                  xml_correction_bulk_apply_enabled=True)
HOST, APP = "api.test", "https://app.test"


def swapped(marker: str = "") -> bytes:
    tree = etree.parse(str(OK))
    node = tree.getroot().find("cac:LegalMonetaryTotal", NS)
    first = list(node)[0]
    node.remove(first)
    node.insert(1, first)
    if marker:
        tree.getroot().append(etree.Comment(marker))
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8")


def files(data: bytes, name="facture.xml"):
    return {"file": (name, data, "application/xml")}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


def public_config(**overrides):
    return SecurityConfig.public_mode(allowed_hosts=(HOST,), allowed_origins=(APP,),
                                      **{"min_free_disk_bytes": 0, **overrides})


def public_app(tmp_path, settings=Settings(), clock=None, **overrides):
    return create_app(settings, data_dir=tmp_path / "data", ai_service=None, security=public_config(**overrides),
                      clock=clock)


class Browser:
    """Contexte de navigateur indépendant (cookies propres) sur l'API publique."""

    def __init__(self, app):
        self.client = TestClient(app, base_url=f"https://{HOST}", raise_server_exceptions=False)
        self.csrf = None

    def open_session(self):
        r = self.client.post("/session", headers={"Origin": APP})
        assert r.status_code == 201, r.text
        self.csrf = r.json()["csrf_token"]
        return r

    def write(self, method, url, **kw):
        headers = {"Origin": APP, "X-CSRF-Token": self.csrf or "", **kw.pop("headers", {})}
        return self.client.request(method, url, headers=headers, **kw)

    def validate(self, data=None, **form):
        return self.write("POST", "/validate", files=files(data or OK.read_bytes()), data=form)

    def get(self, url, **kw):
        return self.client.get(url, **kw)


# ============================================================================= mode local

def local_client(tmp_path, settings=Settings(), **kw):
    return TestClient(create_app(settings, data_dir=tmp_path / "data", ai_service=None), **kw)


def test_local_mode_is_the_default_and_keeps_the_v1_contract(tmp_path):
    c = local_client(tmp_path)
    paths = set(c.get("/openapi.json").json()["paths"])
    assert "/session" not in paths and len(paths) == 10
    assert c.get("/session").status_code == 404
    r = c.post("/validate", files=files(OK.read_bytes()))
    assert r.status_code == 200 and r.json()["edi_report"]["code_statut"] == 250
    assert c.get("/invoices").json()["total"] == 1  # V1 locale : historique complet, sans session


def test_security_headers_on_api_and_docs(tmp_path):
    c = local_client(tmp_path)
    h = c.get("/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in h["content-security-policy"] and h["cache-control"] == "no-store"
    assert h["x-frame-options"] == "DENY" and "strict-transport-security" not in h  # HSTS : mode public seulement
    docs = c.get("/docs").headers["content-security-policy"]
    assert "https://cdn.jsdelivr.net" in docs and "frame-ancestors 'none'" in docs and "object-src 'none'" in docs


def test_host_header_is_validated_against_dns_rebinding(tmp_path):
    c = local_client(tmp_path)
    r = c.get("/invoices", headers={"Host": "attaquant.example"})
    assert r.status_code == 400 and r.json()["error_code"] == "HOST_INVALID"
    assert c.get("/invoices", headers={"Host": "127.0.0.1:8000"}).status_code == 200


def test_local_writes_from_a_foreign_browser_origin_are_refused(tmp_path):
    c = local_client(tmp_path)
    bad = c.post("/validate", files=files(OK.read_bytes()), headers={"Origin": "https://attaquant.example"})
    assert bad.status_code == 403 and bad.json()["error_code"] == "ORIGIN_REFUSED"
    assert c.get("/invoices").json()["total"] == 0
    same = c.post("/validate", files=files(OK.read_bytes()), headers={"Origin": "http://testserver"})
    allowed = c.post("/validate", files=files(OK.read_bytes()), headers={"Origin": "http://localhost:5173"})
    assert same.status_code == allowed.status_code == 200


def test_unsupported_methods_are_refused(tmp_path):
    r = local_client(tmp_path).request("TRACE", "/health")
    assert r.status_code == 405 and r.json()["error_code"] == "METHOD_NOT_ALLOWED"


def test_declared_body_too_large_is_refused_before_parsing(tmp_path):
    c = local_client(tmp_path, Settings(max_upload_bytes=1000))
    big = b"<a>" + b"x" * 200_000 + b"</a>"
    r = c.post("/validate", files=files(big))
    assert r.status_code == 413 and r.json()["error_code"] == "FILE_TOO_LARGE"
    assert list((tmp_path / "data" / "tmp").iterdir()) == []


def test_declared_length_above_the_limit_is_refused_without_reading_the_body():
    """La frontière refuse sur la seule longueur déclarée : ni lecture du corps, ni appel de l'application."""
    import asyncio
    from api.security import EdgeMiddleware, RateLimiter
    called, reads, sent = [], [], []

    async def app(scope, receive, send):
        called.append(1)

    async def receive():
        reads.append(1)
        return {"type": "http.request", "body": b"<a/>", "more_body": False}

    async def send(message):
        sent.append(message)
    edge = EdgeMiddleware(app, SecurityConfig.local(), RateLimiter(), body_limit=1000)
    scope = {"type": "http", "method": "POST", "path": "/validate", "scheme": "http", "client": ("127.0.0.1", 1),
             "headers": [(b"host", b"127.0.0.1:8000"), (b"content-length", b"999999999"),
                         (b"content-type", b"multipart/form-data; boundary=b")]}
    asyncio.run(edge(scope, receive, send))
    assert sent[0]["status"] == 413 and json.loads(sent[1]["body"])["error_code"] == "FILE_TOO_LARGE"
    assert called == [] and reads == []


def test_streamed_body_without_length_is_cut_at_the_limit(tmp_path):
    c = local_client(tmp_path, Settings(max_upload_bytes=1000))

    def chunks():
        yield b"--b\r\nContent-Disposition: form-data; name=\"file\"; filename=\"f.xml\"\r\n"
        yield b"Content-Type: application/xml\r\n\r\n"
        for _ in range(200):
            yield b"<x>" + b"y" * 1000 + b"</x>"
        yield b"\r\n--b--\r\n"
    r = c.post("/validate", content=chunks(), headers={"Content-Type": "multipart/form-data; boundary=b"})
    assert r.status_code == 413 and r.json()["error_code"] == "FILE_TOO_LARGE"


def test_starlette_advisories_are_mitigated_at_the_edge(tmp_path):
    c = local_client(tmp_path)
    rid = c.post("/validate", files=files(OK.read_bytes())).json()["report_id"]
    ranges = "bytes=" + ",".join(f"{i}-{i}" for i in range(0, 4000, 2))
    r = c.get(f"/reports/{rid}/pdf", headers={"Range": ranges})
    assert r.status_code == 200 and "content-range" not in r.headers  # aucune réponse partielle (CVE-2025-62727)
    form = c.post("/validate", content=b"a=1&" * 5000, headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert form.status_code == 422 and form.json()["error_code"] == "CONTRACT_INVALID"


def test_forwarded_headers_are_ignored_from_an_untrusted_peer():
    scope = {"client": ("203.0.113.9", 5000), "scheme": "http",
             "headers": [(b"x-forwarded-for", b"198.51.100.1"), (b"x-forwarded-proto", b"https")]}
    assert resolve_client(scope, ()) == ("203.0.113.9", "http")
    import ipaddress
    trusted = (ipaddress.ip_network("203.0.113.9/32"),)
    assert resolve_client(scope, trusted) == ("198.51.100.1", "https")
    spoof = {**scope, "headers": [(b"x-forwarded-for", b"10.9.9.9, 198.51.100.1")]}
    assert resolve_client(spoof, trusted)[0] == "198.51.100.1"  # l'entrée la plus à droite non fiable fait foi


def test_origin_rules():
    local, public = SecurityConfig.local(), public_config()
    assert origin_allowed(None, "127.0.0.1:8000", "http", local)
    assert not origin_allowed(None, HOST, "https", public)
    assert not origin_allowed("null", HOST, "https", public)
    assert origin_allowed(APP, HOST, "https", public) and origin_allowed(f"https://{HOST}", HOST, "https", public)
    assert not origin_allowed("https://app.test.attaquant.example", HOST, "https", public)


# ----------------------------------------------------------------------------- persistance : aucun résidu

def test_successful_validation_leaves_no_working_json(tmp_path):
    c = local_client(tmp_path)
    for data in (OK.read_bytes(), swapped(), b"<pas-du-xml"):
        assert c.post("/validate", files=files(data)).status_code == 200
    data = tmp_path / "data"
    assert list((data / "reports").iterdir()) == [] and list((data / "tmp").iterdir()) == []


def test_database_lock_gives_no_false_success_and_no_residue(tmp_path, monkeypatch):
    import database.db as dbm
    c = local_client(tmp_path, X2_ALL, raise_server_exceptions=False)
    db = tmp_path / "data" / "edi_validator.sqlite3"
    monkeypatch.setattr(dbm, "BUSY_TIMEOUT_MS", 100)
    with closing(sqlite3.connect(str(db), timeout=0.1, isolation_level=None)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        r = c.post("/validate", files=files(swapped("verrou")))
        lock.execute("ROLLBACK")
    assert r.status_code == 500 and r.json()["error_code"] == "INTERNAL_ERROR" and "report_id" not in r.json()
    data = tmp_path / "data"
    for sub in ("reports", "tmp", "originals", "proposals"):
        assert list((data / sub).iterdir()) == [], sub
    assert c.get("/invoices").json()["total"] == 0
    again = c.post("/validate", files=files(swapped("verrou")))  # reprise après défaillance
    assert again.status_code == 200 and c.get("/invoices").json()["total"] == 1
    assert len(list((data / "originals").iterdir())) == 1 and len(list((data / "proposals").iterdir())) == 1


def test_failed_write_never_removes_an_original_still_referenced(tmp_path, monkeypatch):
    c = local_client(tmp_path, raise_server_exceptions=False)
    first = c.post("/validate", files=files(swapped("partage")))
    assert first.status_code == 200
    import database.repository as R
    monkeypatch.setattr(R.ReportRepository, "save_validation",
                        lambda *a, **k: (_ for _ in ()).throw(R.DatabaseError("DB_WRITE_FAILED")))
    second = c.post("/validate", files=files(swapped("partage")))
    assert second.status_code == 500
    originals = list((tmp_path / "data" / "originals").iterdir())
    assert len(originals) == 1  # l'original appartient à la première validation : jamais supprimé
    assert c.get(f"/reports/{first.json()['report_id']}").status_code == 200


def test_proposal_write_failure_rolls_back_the_new_validation(tmp_path, monkeypatch):
    import api.repositories as AR
    c = local_client(tmp_path, X2_ALL, raise_server_exceptions=False)
    monkeypatch.setattr(AR.PrivateStorage, "save_proposals", lambda *a, **k: (_ for _ in ()).throw(OSError("plein")))
    r = c.post("/validate", files=files(swapped("propositions")))
    assert r.status_code == 500 and "report_id" not in r.json()
    assert c.get("/invoices").json()["total"] == 0
    data = tmp_path / "data"
    assert list((data / "originals").iterdir()) == [] and list((data / "proposals").iterdir()) == []


def test_x2_database_failure_rolls_back_the_run_and_allows_a_retry(tmp_path, monkeypatch):
    c = local_client(tmp_path, X2_ALL, raise_server_exceptions=False)
    created = c.post("/validate", files=files(swapped("x2"))).json()
    rid = created["report_id"]
    proposal = c.get(f"/reports/{rid}/corrections").json()["corrections_proposees"][0]
    sha = hashlib.sha256(swapped("x2")).hexdigest()
    body = {"correction_ids": [proposal["id"]], "source_sha256": sha}
    import database.repository as R
    real = R.ReportRepository.save_validation

    def failing(self, report, **kw):
        if kw.get("parent_validation_id"):
            raise R.DatabaseError("DB_WRITE_FAILED")
        return real(self, report, **kw)
    monkeypatch.setattr(R.ReportRepository, "save_validation", failing)
    r = c.post(f"/reports/{rid}/corrections/apply", json=body)
    assert r.status_code == 500 and "run_id" not in r.json()
    corrected = tmp_path / "data" / "corrected_xml"
    assert not list(corrected.glob("run-*"))
    assert json.loads((corrected / "journal.json").read_text(encoding="utf-8")).get(sha) is None
    assert c.get("/invoices").json()["total"] == 1
    monkeypatch.setattr(R.ReportRepository, "save_validation", real)
    retry = c.post(f"/reports/{rid}/corrections/apply", json=body)
    assert retry.status_code == 200 and retry.json()["revalidation_status"] == "REVALIDATED"
    assert (tmp_path / "data" / "originals" / f"{sha}.xml").read_bytes() == swapped("x2")


def test_concurrent_corrections_on_different_sources_keep_the_shared_journal(tmp_path, monkeypatch):
    """Régression : le journal X2 est commun à toutes les sources ; deux corrections simultanées sur des sources
    différentes perdaient l'entrée de l'une (lecture-modification-écriture non sérialisée), si bien qu'une même
    correction pouvait ensuite être appliquée deux fois. Une lecture ralentie force l'entrelacement."""
    import threading
    import time

    import pipeline.xml_correction as xc
    from pipeline.validator import validate_document
    from pipeline.xml_correction import CorrectionRefused, apply_corrections
    real_read = xc._read_json

    def slow_read(path, default):
        value = real_read(path, default)
        if Path(path).name == xc.JOURNAL:
            time.sleep(0.05)
        return value
    monkeypatch.setattr(xc, "_read_json", slow_read)
    store, docs = tmp_path / "store", []
    for i in range(6):
        path = tmp_path / f"doc{i}.xml"
        path.write_bytes(swapped(f"journal-{i}"))
        result = validate_document(str(path), output_dir=str(tmp_path / "out"), settings=X2_ALL)
        proposal = next(p for p in result.trace.correction_proposals if p.auto_applicable)
        docs.append((path, result, proposal))

    def apply(doc):
        path, result, proposal = doc
        return apply_corrections(
            path, result.trace.correction_proposals, [proposal.correction_id],
            expected_source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), settings=X2_ALL,
            xsd_path=result.trace.schema_resolution.xsd_path, storage_dir=store, base_dir=tmp_path,
            revalidate=lambda cand, out, link: validate_document(str(cand), output_dir=str(out), settings=X2_ALL,
                                                                 correction_link=link))
    threads = [threading.Thread(target=apply, args=(d,)) for d in docs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    journal = json.loads((store / xc.JOURNAL).read_text(encoding="utf-8"))
    assert len(journal) == 6
    for doc in docs:
        with pytest.raises(CorrectionRefused) as exc:
            apply(doc)
        assert exc.value.code == "CORRECTION_ALREADY_APPLIED"


def test_same_content_corrected_at_the_same_time_in_two_storages_and_refused_in_one(tmp_path):
    """Garde X2 indexé par (stockage, original) : deux sessions isolées corrigeant au même instant un contenu
    identique réussissent toutes deux ; dans un même stockage, la seconde demande simultanée reste refusée."""
    import threading

    from pipeline.validator import validate_document
    from pipeline.xml_correction import CorrectionRefused, apply_corrections
    path = tmp_path / "meme.xml"
    path.write_bytes(swapped("meme-contenu"))
    result = validate_document(str(path), output_dir=str(tmp_path / "out"), settings=X2_ALL)
    proposal = next(p for p in result.trace.correction_proposals if p.auto_applicable)
    inside, release = threading.Barrier(3, timeout=10), threading.Event()  # A, B et le fil principal

    def revalidate(cand, out, link):
        inside.wait()  # les deux exécutions sont réellement simultanées
        release.wait(10)
        return validate_document(str(cand), output_dir=str(out), settings=X2_ALL, correction_link=link)

    def apply(store, outcome):
        try:
            outcome.append(apply_corrections(
                path, result.trace.correction_proposals, [proposal.correction_id],
                expected_source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), settings=X2_ALL,
                xsd_path=result.trace.schema_resolution.xsd_path, storage_dir=store, base_dir=tmp_path,
                revalidate=revalidate).status)
        except CorrectionRefused as exc:
            outcome.append(exc.code)
    outcomes = {"A": [], "B": []}
    threads = [threading.Thread(target=apply, args=(tmp_path / f"session_{k}", outcomes[k])) for k in "AB"]
    for t in threads:
        t.start()
    inside.wait()
    release.set()
    for t in threads:
        t.join()
    assert outcomes == {"A": ["REVALIDATED"], "B": ["REVALIDATED"]}
    # Même stockage : une exécution en cours bloque la seconde (comportement historique conservé)
    import pipeline.xml_correction as xc
    inside, release = threading.Barrier(1), threading.Event()
    release.set()
    key = xc._progress_key(tmp_path / "session_C", hashlib.sha256(path.read_bytes()).hexdigest())
    xc._IN_PROGRESS.add(key)
    try:
        same = []
        apply(tmp_path / "session_C", same)
    finally:
        xc._IN_PROGRESS.discard(key)
    assert same == ["CONCURRENT_CORRECTION"]


_CWD_PROBE = r'''
import hashlib, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lxml import etree
from config.settings import Settings
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document
from profiles.resolution_context import ValidationTargetContext
x = Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True, xsd_details_enabled=True,
             xsd_confidence_visible=True, xsd_xml_snippet_enabled=True, xsd_priority_enabled=True,
             xsd_cascade_enabled=True, xml_correction_enabled=True, xml_correction_apply_enabled=True)
out = {}
for target, path in json.loads(sys.argv[2]):
    ctx = LEGACY_AIFE_BASE_INVOICE_SERVICE if target == "AIFE_BASE_UBL_INVOICE" else ValidationTargetContext(profile_id=target)
    r = validate_document(path, output_dir=tempfile.mkdtemp(), service_context=ctx, settings=x)
    out[target + "|" + Path(path).name] = {
        "rapport": {k: v for k, v in r.report.items() if k not in ("_filepath", "date_validation")},
        "propositions": [(p.type.value, p.auto_applicable) for p in r.trace.correction_proposals]}
print(json.dumps(out, sort_keys=True))
'''


def test_results_do_not_depend_on_the_working_directory(tmp_path):
    """Six profils, X1 et X2 : rapports et propositions identiques que le processus démarre à la racine du dépôt ou
    ailleurs (les ressources normatives sont résolues depuis la racine du projet, jamais du répertoire courant)."""
    import os
    import subprocess
    import sys
    manual = ROOT / "tests" / "manual_validation"
    swapped_path = tmp_path / "permute.xml"
    swapped_path.write_bytes(swapped("repertoire"))
    cases = [("AIFE_BASE_UBL_INVOICE", str(OK)), ("EN16931_CORE_UBL_INVOICE", str(swapped_path))]
    for profile in ("EN16931_CORE_UBL_CREDITNOTE", "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE",
                    "CII_D16B_INVOICE"):
        cases.append((profile, str(sorted((manual / profile / "01_valides").glob("*.xml"))[0])))
    script = tmp_path / "sonde.py"
    script.write_text(_CWD_PROBE, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    runs = {}
    for name, cwd in (("racine", ROOT), ("ailleurs", tmp_path)):
        done = subprocess.run([sys.executable, str(script), str(ROOT), json.dumps(cases)], cwd=str(cwd), env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=600)
        assert done.returncode == 0, done.stderr[-2000:]
        runs[name] = json.loads(done.stdout.strip().splitlines()[-1])
    assert runs["racine"] == runs["ailleurs"]
    moved = runs["ailleurs"]["EN16931_CORE_UBL_INVOICE|permute.xml"]["propositions"]
    assert ("MOVE_TAG", True) in [tuple(p) for p in moved]  # X2 automatique disponible hors de la racine
    assert len(runs["ailleurs"]) == 6


# ============================================================================= mode public : configuration

@pytest.mark.parametrize("overrides, code", [
    ({"allowed_hosts": ()}, "SECURITY_HOSTS_INVALID"),
    ({"allowed_hosts": ("*",)}, "SECURITY_HOSTS_INVALID"),
    ({"allowed_hosts": ("testserver",)}, "SECURITY_HOSTS_INVALID"),
    ({"allowed_origins": ("http://app.test",)}, "SECURITY_ORIGIN_NOT_HTTPS"),
    ({"allowed_origins": ("*",)}, "SECURITY_ORIGIN_INVALID"),
    ({"workers": 2}, "SECURITY_WORKERS_UNSUPPORTED"),
    ({"requests_per_ip": None}, "SECURITY_PUBLIC_PROTECTION_MISSING"),
    ({"session_idle_seconds": 10}, "SECURITY_SESSION_TIMEOUT_INVALID"),
    ({"trusted_proxies": ("pas-une-adresse",)}, "SECURITY_PROXY_INVALID"),
])
def test_public_mode_refuses_to_start_without_its_protections(overrides, code):
    args = {"allowed_hosts": (HOST,), "allowed_origins": (APP,), **overrides}
    with pytest.raises(SecurityConfigError) as exc:
        SecurityConfig.public_mode(**args)
    assert exc.value.code == code


def test_public_mode_from_environment():
    with pytest.raises(SecurityConfigError):
        SecurityConfig.from_env({"EDI_API_MODE": "public"})  # hôtes obligatoires
    with pytest.raises(SecurityConfigError):
        SecurityConfig.from_env({"EDI_API_MODE": "publique"})
    config = SecurityConfig.from_env({"EDI_API_MODE": "public", "EDI_API_ALLOWED_HOSTS": HOST,
                                      "EDI_API_ALLOWED_ORIGINS": APP})
    assert config.public and not config.docs_enabled and config.upload_limit_bytes == 10 * 1024 * 1024
    assert config.heavy_wait_seconds == 30.0 and config.heavy_concurrency == 2
    assert SecurityConfig.from_env({}).mode == "local" and SecurityConfig.from_env({}).heavy_wait_seconds is None


def test_processing_gate_refuses_with_503_when_saturated():
    import threading
    from api.security import HeavyGate
    from api.services import ApiError
    gate, held, release = HeavyGate(1, 0.2), threading.Event(), threading.Event()

    def hold():
        with gate.slot():
            held.set()
            release.wait(5)
    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    with pytest.raises(ApiError) as exc:
        with gate.slot():
            pass
    release.set()
    t.join()
    assert exc.value.status == 503 and exc.value.code == "SERVICE_BUSY" and exc.value.headers["Retry-After"] == "5"
    with gate.slot():  # la place libérée est de nouveau disponible
        pass


def test_async_gate_bounds_waiting_time_and_queue_length():
    """La place est attendue dans la boucle d'événements (avant la remise à un fil) : attente bornée et file
    bornée ; au-delà, refus 503 immédiat ; ordre d'arrivée respecté ; reprise normale ensuite."""
    import asyncio
    import threading
    from api.security import HeavyGate
    from api.services import ApiError

    async def scenario():
        import time
        gate = HeavyGate(1, 3.0, queue_limit=1)
        release, order = threading.Event(), []

        def hold():
            release.wait(5)
            return "occupe"
        holder = asyncio.create_task(gate.run(hold))
        await asyncio.sleep(0.05)
        queued = asyncio.create_task(gate.run(lambda: order.append("premier") or "premier"))
        await asyncio.sleep(0.05)
        started = time.perf_counter()
        with pytest.raises(ApiError) as full:  # file pleine : refus immédiat, sans attendre les 3 s
            await gate.run(lambda: "refuse")
        assert full.value.code == "SERVICE_BUSY" and time.perf_counter() - started < 1.0
        release.set()
        assert await holder == "occupe" and await queued == "premier"  # la demande en file est servie
        short = HeavyGate(1, 0.3)
        blocker = threading.Event()
        busy = asyncio.create_task(short.run(lambda: blocker.wait(5)))
        await asyncio.sleep(0.05)
        with pytest.raises(ApiError) as late:  # attente dépassée (0,3 s) : refus contrôlé
            await short.run(lambda: "trop tard")
        blocker.set()
        await busy
        assert late.value.code == "SERVICE_BUSY"
        assert await gate.run(lambda: "libre") == "libre" and gate.waiting == 0
        unbounded = HeavyGate(1, None)
        results = await asyncio.gather(*(unbounded.run(lambda i=i: order.append(i) or i) for i in range(5)))
        assert results == [0, 1, 2, 3, 4]
    asyncio.run(scenario())


def test_public_mode_requires_https_and_hides_docs(tmp_path):
    app = public_app(tmp_path)
    http = TestClient(app, base_url=f"http://{HOST}")
    r = http.get("/health")
    assert r.status_code == 400 and r.json()["error_code"] == "HTTPS_REQUIRED"
    https = TestClient(app, base_url=f"https://{HOST}")
    h = https.get("/health")
    assert h.status_code == 200 and h.headers["strict-transport-security"].startswith("max-age=31536000")
    assert https.get("/docs").status_code == 404 and https.get("/openapi.json").status_code == 404


def test_public_docs_can_be_enabled_explicitly_and_declare_the_csrf_token(tmp_path):
    spec = TestClient(public_app(tmp_path, docs_enabled=True), base_url=f"https://{HOST}").get("/openapi.json").json()
    assert spec["components"]["securitySchemes"]["csrf"]["name"] == "X-CSRF-Token"
    assert spec["paths"]["/validate"]["post"]["security"] == [{"csrf": []}]
    assert {"/session"} <= set(spec["paths"])


# ============================================================================= mode public : sessions

def test_no_session_no_data(tmp_path):
    b = Browser(public_app(tmp_path))
    for url in ("/invoices", f"/reports/{'0' * 8}-0000-4000-8000-{'0' * 12}"):
        r = b.get(url)
        assert r.status_code == 401 and r.json()["error_code"] == "SESSION_REQUIRED"
    r = b.write("POST", "/validate", files=files(OK.read_bytes()))
    assert r.status_code == 401
    assert b.get("/session").json() == {"mode": "public", "session_required": True, "session": None,
                                         "csrf_token": None}


def test_session_cookie_attributes_and_server_side_storage(tmp_path):
    app = public_app(tmp_path)
    b = Browser(app)
    r = b.open_session()
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=") and "Domain" not in cookie
    for attribute in ("Path=/", "Secure", "HttpOnly", "SameSite=Strict", "Max-Age=28800"):
        assert attribute in cookie
    token = cookie.split(";", 1)[0].split("=", 1)[1]
    assert len(token) == 43 and r.json()["csrf_token"] != token and r.json()["session"]["absolute_expires_at"]
    raw = (tmp_path / "data" / "edi_validator.sqlite3").read_bytes()
    assert token.encode() not in raw  # seule l'empreinte du jeton est conservée
    with closing(sqlite3.connect(str(tmp_path / "data" / "edi_validator.sqlite3"))) as c:
        assert c.execute("SELECT token_sha256 FROM sessions").fetchone()[0] == hashlib.sha256(token.encode()).hexdigest()
    assert "token" not in json.dumps(r.json()).replace("csrf_token", "")


def test_session_creation_requires_an_allowed_origin(tmp_path):
    c = TestClient(public_app(tmp_path), base_url=f"https://{HOST}")
    assert c.post("/session").status_code == 403
    assert c.post("/session", headers={"Origin": "https://attaquant.example"}).json()["error_code"] == "ORIGIN_REFUSED"
    assert c.post("/session", headers={"Origin": f"https://{HOST}"}).status_code == 201  # même origine


def test_writes_require_the_session_csrf_token(tmp_path):
    b = Browser(public_app(tmp_path))
    b.open_session()
    for headers in ({"X-CSRF-Token": ""}, {"X-CSRF-Token": "x" * 43}):
        r = b.client.post("/validate", files=files(OK.read_bytes()), headers={"Origin": APP, **headers})
        assert r.status_code == 403 and r.json()["error_code"] == "CSRF_TOKEN_INVALID"
    r = b.client.post("/validate", files=files(OK.read_bytes()),
                      headers={"Origin": "https://attaquant.example", "X-CSRF-Token": b.csrf})
    assert r.status_code == 403 and r.json()["error_code"] == "ORIGIN_REFUSED"
    assert b.validate().status_code == 200


def test_forged_or_unknown_cookie_is_never_adopted(tmp_path):
    b = Browser(public_app(tmp_path))
    b.client.cookies.set(SESSION_COOKIE, "A" * 43, domain=HOST)
    r = b.get("/invoices")
    assert r.status_code == 401 and "Max-Age=0" in r.headers["set-cookie"]
    b.client.cookies.clear()
    b.client.cookies.set(SESSION_COOKIE, "<script>", domain=HOST)
    assert b.get("/invoices").status_code == 401
    # Fixation : un jeton choisi par le client n'est jamais accepté, même lors de la création d'une session.
    b.client.cookies.clear()
    b.client.cookies.set(SESSION_COOKIE, "B" * 43, domain=HOST)
    r = b.client.post("/session", headers={"Origin": APP})
    assert r.status_code == 201 and "B" * 43 not in r.headers["set-cookie"]


def test_rotation_renews_the_token_and_keeps_the_history(tmp_path):
    b = Browser(public_app(tmp_path))
    b.open_session()
    old = b.client.cookies.get(SESSION_COOKIE)
    rid = b.validate().json()["report_id"]
    old_csrf = b.csrf
    assert b.client.post("/session", headers={"Origin": APP}).status_code == 403  # renouvellement : CSRF exigé
    r = b.write("POST", "/session")
    assert r.status_code == 201
    b.csrf = r.json()["csrf_token"]
    new = b.client.cookies.get(SESSION_COOKIE)
    assert new != old and b.csrf != old_csrf and b.get(f"/reports/{rid}").status_code == 200
    stale = TestClient(b.client.app, base_url=f"https://{HOST}")
    stale.cookies.set(SESSION_COOKIE, old, domain=HOST)
    assert stale.get(f"/reports/{rid}").status_code == 401


def test_busy_database_on_activity_update_does_not_fail_the_request(tmp_path, monkeypatch):
    """Régression (mesure de saturation) : l'écriture de l'activité de session rencontrant une base occupée ne doit
    pas transformer une requête légitime en 500 ; la session nouvellement créée n'écrit pas à sa première requête."""
    from database.db import DatabaseError
    from database.sessions import SessionStore
    clock = Clock()
    b = Browser(public_app(tmp_path, clock=clock))
    calls = []
    real = SessionStore.touch
    monkeypatch.setattr(SessionStore, "touch", lambda self, *a: calls.append(a) or real(self, *a))
    b.open_session()
    assert b.get("/invoices").status_code == 200 and calls == []  # aucune écriture juste après la création
    clock.advance(minutes=5)
    monkeypatch.setattr(SessionStore, "touch", lambda self, *a: (_ for _ in ()).throw(DatabaseError("DB_WRITE_FAILED")))
    assert b.get("/invoices").status_code == 200  # base occupée : la requête aboutit quand même
    clock.advance(minutes=26)  # l'inactivité n'a pas été prolongée : 31 min après la dernière écriture réussie
    assert b.get("/invoices").status_code == 401


def test_revocation_ends_access_immediately(tmp_path):
    b = Browser(public_app(tmp_path))
    b.open_session()
    token = b.client.cookies.get(SESSION_COOKIE)
    rid = b.validate().json()["report_id"]
    r = b.write("DELETE", "/session")
    assert r.status_code == 200 and r.json() == {"revoked": True} and r.headers["clear-site-data"] == '"cookies"'
    again = TestClient(b.client.app, base_url=f"https://{HOST}")
    again.cookies.set(SESSION_COOKIE, token, domain=HOST)
    assert again.get(f"/reports/{rid}").status_code == 401


def test_idle_and_absolute_expiry(tmp_path):
    clock = Clock()
    app = public_app(tmp_path, clock=clock)
    b = Browser(app)
    b.open_session()
    rid = b.validate().json()["report_id"]
    clock.advance(minutes=29)
    assert b.get(f"/reports/{rid}").status_code == 200  # activité : l'inactivité repart
    clock.advance(minutes=29)
    assert b.get(f"/reports/{rid}").status_code == 200
    clock.advance(minutes=31)
    assert b.get(f"/reports/{rid}").status_code == 401  # inactivité > 30 min
    c = Browser(app)
    c.open_session()
    for _ in range(17):  # activité régulière : la durée absolue de 8 h s'impose quand même
        clock.advance(minutes=29)
        last = c.get("/invoices").status_code
    assert last == 401


# ============================================================================= mode public : isolation A / B

def test_cross_session_access_is_refused_on_every_resource(tmp_path):
    app = public_app(tmp_path, X2_ALL)
    a, b = Browser(app), Browser(app)
    a.open_session()
    b.open_session()
    data = swapped("isolation-A")
    created = a.validate(data).json()
    rid = created["report_id"]
    sha = hashlib.sha256(data).hexdigest()
    proposal = a.get(f"/reports/{rid}/corrections").json()["corrections_proposees"][0]
    applied = a.write("POST", f"/reports/{rid}/corrections/apply",
                      json={"correction_ids": [proposal["id"]], "source_sha256": sha}).json()
    rb = b.validate(OK.read_bytes()).json()["report_id"]
    # A voit ses ressources
    assert a.get(f"/reports/{rid}").status_code == 200
    assert a.get(f"/reports/{rid}/json").status_code == 200
    assert a.get(f"/reports/{rid}/pdf").content.startswith(b"%PDF")
    assert a.get(f"/corrections/{applied['run_id']}/xml").status_code == 200
    assert {i["report_id"] for i in a.get("/invoices").json()["items"]} == {rid, applied["report_id"]}
    # B ne voit rien de A, même avec les identifiants exacts
    for url in (f"/reports/{rid}", f"/reports/{rid}/json", f"/reports/{rid}/pdf", f"/reports/{rid}/corrections",
                f"/reports/{applied['report_id']}", f"/corrections/{applied['run_id']}/xml"):
        r = b.get(url)
        assert r.status_code == 404, url
    assert b.write("POST", f"/reports/{rid}/corrections/apply",
                   json={"correction_ids": [proposal["id"]], "source_sha256": sha}).status_code == 404
    for pair in ((rid, rb), (rb, rid), (rid, applied["report_id"])):
        r = b.write("POST", "/reports/compare", json={"left_report_id": pair[0], "right_report_id": pair[1]})
        assert r.status_code == 404
    assert {i["report_id"] for i in b.get("/invoices").json()["items"]} == {rb}
    assert a.write("POST", "/reports/compare", json={"left_report_id": rid,
                                                     "right_report_id": applied["report_id"]}).status_code == 200
    # Stockage privé distinct : aucun fichier de A dans l'espace de B
    sessions = tmp_path / "data" / "sessions"
    spaces = sorted(sessions.iterdir())
    assert len(spaces) == 2 and not list((tmp_path / "data" / "originals").iterdir())
    owners = [s for s in spaces if (s / "originals" / f"{sha}.xml").is_file()]
    assert len(owners) == 1 and b"isolation-A" not in b"".join(p.read_bytes() for p in
                                                               (set(spaces) - set(owners)).pop().rglob("*.xml"))


def test_same_document_in_two_sessions_stays_separate(tmp_path):
    app = public_app(tmp_path, X2_ALL)
    a, b = Browser(app), Browser(app)
    a.open_session()
    b.open_session()
    data = swapped("commun")
    sha = hashlib.sha256(data).hexdigest()
    ra, rb = a.validate(data).json()["report_id"], b.validate(data).json()["report_id"]
    pa = a.get(f"/reports/{ra}/corrections").json()["corrections_proposees"][0]["id"]
    pb = b.get(f"/reports/{rb}/corrections").json()["corrections_proposees"][0]["id"]
    assert a.write("POST", f"/reports/{ra}/corrections/apply",
                   json={"correction_ids": [pa], "source_sha256": sha}).status_code == 200
    # B n'est pas gêné par la correction de A sur le même contenu et ne voit pas son exécution
    assert b.get(f"/reports/{rb}/corrections").json()["runs"] == []
    assert b.write("POST", f"/reports/{rb}/corrections/apply",
                   json={"correction_ids": [pb], "source_sha256": sha}).status_code == 200


def test_legacy_rows_without_owner_are_never_exposed_in_public_mode(tmp_path):
    local = local_client(tmp_path)
    legacy = local.post("/validate", files=files(OK.read_bytes())).json()["report_id"]
    b = Browser(public_app(tmp_path))
    b.open_session()
    assert b.get(f"/reports/{legacy}").status_code == 404 and b.get("/invoices").json()["total"] == 0
    assert local.get(f"/reports/{legacy}").status_code == 200  # ni supprimée ni attribuée


# ============================================================================= limites et quotas

def test_rate_limit_and_quota(tmp_path):
    b = Browser(public_app(tmp_path, validations_per_session=RateLimit(2, 600)))
    b.open_session()
    assert b.validate().status_code == b.validate().status_code == 200
    r = b.validate()
    assert r.status_code == 429 and r.json()["error_code"] == "RATE_LIMITED" and int(r.headers["retry-after"]) > 0
    q = Browser(public_app(tmp_path / "q", session_max_validations=1))
    q.open_session()
    assert q.validate().status_code == 200
    r = q.validate()
    assert r.status_code == 429 and r.json()["error_code"] == "SESSION_QUOTA_EXCEEDED"


def test_session_creation_is_rate_limited_per_client(tmp_path):
    c = TestClient(public_app(tmp_path, sessions_per_ip=RateLimit(2, 3600)), base_url=f"https://{HOST}")
    codes = []
    for _ in range(3):
        c.cookies.clear()
        codes.append(c.post("/session", headers={"Origin": APP}).status_code)
    assert codes == [201, 201, 429]


def test_low_disk_space_refuses_new_writes(tmp_path):
    b = Browser(public_app(tmp_path))
    b.open_session()
    app = b.client.app
    app.state.services.security = public_config(min_free_disk_bytes=10 ** 18)
    r = b.validate()
    assert r.status_code == 507 and r.json()["error_code"] == "STORAGE_UNAVAILABLE"


def test_public_upload_limit_is_lower_than_the_local_one(tmp_path):
    b = Browser(public_app(tmp_path, upload_limit_bytes=2000))
    b.open_session()
    r = b.validate(OK.read_bytes())
    assert r.status_code == 413 and r.json()["error_code"] == "FILE_TOO_LARGE"


def test_dangerous_xml_is_refused_without_external_access_in_public_mode(tmp_path):
    b = Browser(public_app(tmp_path))
    b.open_session()
    payloads = {
        "xxe": b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///c:/windows/win.ini">]><x>&e;</x>',
        "bombe": b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">'
                 b'<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;">]><l>&c;&c;&c;&c;</l>',
        "xinclude": b'<x xmlns:xi="http://www.w3.org/2001/XInclude"><xi:include href="file:///c:/windows/win.ini"'
                    b' parse="text"/></x>',
        "profondeur": b"<a>" * 5000 + b"</a>" * 5000,
    }
    for name, data in payloads.items():
        r = b.validate(data)
        assert r.status_code == 200 and r.json()["edi_report"]["code_statut"] == 251, name
        assert "[fonts]" not in r.text.lower() and "traceback" not in r.text.lower(), name


def test_public_health_is_minimal(tmp_path):
    class Ai:
        def health(self):
            return {"model": "ok", "model_version": "rf7", "method": "RF"}
    app = create_app(Settings(ai_analysis_enabled=True), data_dir=tmp_path / "d", ai_service=Ai(),
                     security=public_config())
    body = TestClient(app, base_url=f"https://{HOST}").get("/health").json()
    assert body["checks"]["ai"] == {"model": "ok"}


# ============================================================================= rétention

def test_purge_deletes_ended_sessions_only(tmp_path):
    from api.maintenance import purge
    clock = Clock()
    app = public_app(tmp_path, X2_ALL, clock=clock)
    old, active = Browser(app), Browser(app)
    old.open_session()
    data = swapped("ancienne")
    rid = old.validate(data).json()["report_id"]
    pid = old.get(f"/reports/{rid}/corrections").json()["corrections_proposees"][0]["id"]
    assert old.write("POST", f"/reports/{rid}/corrections/apply",
                     json={"correction_ids": [pid], "source_sha256": hashlib.sha256(data).hexdigest()}
                     ).status_code == 200
    legacy = local_client(tmp_path).post("/validate", files=files(OK.read_bytes())).json()["report_id"]
    clock.advance(hours=9)  # la session ancienne a dépassé sa durée absolue
    active.open_session()
    kept = active.validate().json()["report_id"]
    dry = purge(tmp_path / "data", 3600, now=clock.now, dry_run=True)
    assert dry["sessions"] == 1 and dry["validations"] == 0
    summary = purge(tmp_path / "data", 3600, now=clock.now)
    assert summary["sessions"] == 1 and summary["validations"] == 2 and summary["dossiers"] == 1
    assert active.get(f"/reports/{kept}").status_code == 200
    assert local_client(tmp_path).get(f"/reports/{legacy}").status_code == 200
    assert local_client(tmp_path).get(f"/reports/{rid}").status_code == 404
    assert len(list((tmp_path / "data" / "sessions").iterdir())) == 1


def test_purge_respects_the_grace_period(tmp_path):
    from api.maintenance import purge
    clock = Clock()
    b = Browser(public_app(tmp_path, clock=clock))
    b.open_session()
    b.validate()
    b.write("DELETE", "/session")
    assert purge(tmp_path / "data", 3600, now=clock.now)["sessions"] == 0  # révoquée à l'instant : délai de grâce
    assert purge(tmp_path / "data", 3600, now=clock.now + timedelta(hours=2))["validations"] == 1


# ============================================================================= lanceur

def test_launcher_refuses_dangerous_configurations(tmp_path):
    from api.serve import build_config
    with pytest.raises(SecurityConfigError) as exc:
        build_config({"EDI_API_HOST": "0.0.0.0"})
    assert exc.value.code == "SECURITY_LOCAL_MODE_NOT_LOOPBACK"
    public = {"EDI_API_MODE": "public", "EDI_API_ALLOWED_HOSTS": HOST, "EDI_API_ALLOWED_ORIGINS": APP}
    with pytest.raises(SecurityConfigError) as exc:
        build_config(public)
    assert exc.value.code == "SECURITY_TLS_REQUIRED"
    with pytest.raises(SecurityConfigError) as exc:
        build_config({**public, "EDI_API_TLS_PROXY": "1"})
    assert exc.value.code == "SECURITY_PROXY_REQUIRED"
    with pytest.raises(SecurityConfigError) as exc:
        build_config({**public, "EDI_API_TLS_CERT": str(tmp_path / "absent.pem"),
                      "EDI_API_TLS_KEY": str(tmp_path / "absent.key")})
    assert exc.value.code == "SECURITY_TLS_FILE_MISSING"
    cert, key = tmp_path / "c.pem", tmp_path / "k.pem"
    cert.write_text("x")
    key.write_text("x")
    config = build_config({**public, "EDI_API_TLS_CERT": str(cert), "EDI_API_TLS_KEY": str(key)})
    kwargs = config.uvicorn_kwargs()
    assert kwargs["workers"] == 1 and kwargs["proxy_headers"] is False and kwargs["ssl_certfile"] == str(cert)
    local = build_config({}).uvicorn_kwargs()
    assert local["host"] == "127.0.0.1" and "ssl_certfile" not in local
