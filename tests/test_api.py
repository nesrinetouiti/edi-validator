"""R30 — API FastAPI V1 (guide §6.3) : contrats, statuts, sécurité, historique, comparaison sans recalcul,
JSON/PDF fidèles, X1, parcours X2 complet, analyse statistique (quatre situations, indisponibilité), santé."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from api.main import CORRELATION_HEADER, create_app
from config.settings import Settings

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
OK = MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml"
BUSINESS = MANUAL / "EN16931_CORE_UBL_INVOICE" / "02_erreurs_simples" / "inv_r16_br02_numero_vide.xml"
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
X2_ALL = Settings(xml_correction_enabled=True, xml_correction_apply_enabled=True,
                  xml_correction_bulk_apply_enabled=True)


def swapped_totals() -> bytes:
    """Facture EN 16931 dont les deux premiers enfants de LegalMonetaryTotal sont inversés (rejet XSD, MOVE_TAG)."""
    tree = etree.parse(str(OK))
    node = tree.getroot().find("cac:LegalMonetaryTotal", NS)
    first = list(node)[0]
    node.remove(first)
    node.insert(1, first)
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8")


def make(tmp_path, settings=Settings(), ai_service=None):
    return TestClient(create_app(settings, data_dir=tmp_path / "data", ai_service=ai_service))


def post(client, data: bytes, name="facture.xml", ctype="application/xml", **form):
    return client.post("/validate", files={"file": (name, data, ctype)}, data=form)


# ----------------------------------------------------------------------------- validation

def test_validate_xml(tmp_path):
    c = make(tmp_path)
    r = post(c, OK.read_bytes(), OK.name)
    body = r.json()
    assert r.status_code == 200 and body["result_type"] == "EDI_REPORT"
    assert body["edi_report"]["code_statut"] == 250 and body["edi_report"]["compliance_status"] == "COMPLIANT"
    assert body["correlation_id"] == r.headers[CORRELATION_HEADER] and len(body["report_id"]) == 36
    assert "analyse_ia" not in body["edi_report"]  # IA désactivée par défaut : rapport historique inchangé
    assert body["edi_report"]["score_anomalie"] is None


def test_validate_business_rejection_returns_200(tmp_path):
    r = post(make(tmp_path), BUSINESS.read_bytes(), BUSINESS.name)
    report = r.json()["edi_report"]
    assert r.status_code == 200 and report["code_statut"] == 251 and report["compliance_status"] == "NON_COMPLIANT"
    assert any(e["niveau"] == "REGLE METIER" for e in report["erreurs"])


def test_validate_xsd_rejection_returns_200(tmp_path):
    r = post(make(tmp_path), swapped_totals())
    report = r.json()["edi_report"]
    assert r.status_code == 200 and report["code_statut"] == 251
    assert any(e["niveau"] == "SYNTAXIQUE XSD" for e in report["erreurs"])


def test_validate_rejects_size(tmp_path):
    c = make(tmp_path, Settings(max_upload_bytes=1000))
    r = post(c, OK.read_bytes())
    assert r.status_code == 413 and r.json()["error_code"] == "FILE_TOO_LARGE"


@pytest.mark.parametrize("data, name, ctype, status, code", [
    (b"", "f.xml", "application/xml", 400, "EMPTY_FILE"),
    (b"%PDF-1.7 ...", "f.pdf", "application/pdf", 415, "PDF_NOT_ACCEPTED"),
    (b"%PDF-1.7 ...", "f.xml", "application/xml", 415, "PDF_NOT_ACCEPTED"),
    (b"<a/>", "f.txt", "text/plain", 415, "UNSUPPORTED_MEDIA_TYPE"),
    (b"<a/>", "f.xml", "application/json", 415, "UNSUPPORTED_MEDIA_TYPE"),
])
def test_validate_input_errors(tmp_path, data, name, ctype, status, code):
    r = post(make(tmp_path), data, name, ctype)
    assert r.status_code == status and r.json()["error_code"] == code
    assert set(r.json()) == {"error_code", "message", "correlation_id", "details"}


def test_validate_contract_errors(tmp_path):
    c = make(tmp_path)
    r = c.post("/validate", data={"target_profile_id": "X"})
    assert r.status_code == 422 and r.json()["error_code"] == "CONTRACT_INVALID"
    r = post(c, OK.read_bytes(), target_profile_id="FACTURX_CII")
    assert r.status_code == 422 and r.json()["error_code"] == "TARGET_PROFILE_INVALID"


def test_validate_with_explicit_v1_target(tmp_path):
    r = post(make(tmp_path), OK.read_bytes(), target_profile_id="EN16931_CORE_UBL_INVOICE")
    assert r.status_code == 200 and r.json()["edi_report"]["profile_id"] == "EN16931_CORE_UBL_INVOICE"


def test_validate_cleanup(tmp_path):
    c = make(tmp_path)
    for data in (OK.read_bytes(), b"<pas-du-xml", swapped_totals()):
        post(c, data)
    assert list((tmp_path / "data" / "tmp").iterdir()) == []


def test_hostile_xml_is_a_controlled_business_response(tmp_path):
    xxe = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///c:/windows/win.ini">]>'
           b'<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">&e;</Invoice>')
    r = post(make(tmp_path), xxe, "../../evil.xml")
    assert r.status_code == 200 and r.json()["edi_report"]["code_statut"] == 251
    text = r.text.lower()
    assert "win.ini" not in text and "[fonts]" not in text and "traceback" not in text
    assert not list((tmp_path / "data").rglob("evil.xml"))  # nom client jamais utilisé comme chemin


def test_one_engine_call_per_validation(tmp_path, monkeypatch):
    import pipeline.validator as V
    calls = []
    real = V.validate_document
    monkeypatch.setattr(V, "validate_document", lambda *a, **k: calls.append(1) or real(*a, **k))
    post(make(tmp_path), OK.read_bytes())
    assert calls == [1]


# ----------------------------------------------------------------------------- rapports et historique

def test_get_report(tmp_path):
    c = make(tmp_path)
    created = post(c, OK.read_bytes()).json()
    r = c.get(f"/reports/{created['report_id']}")
    assert r.status_code == 200 and r.json() == created["edi_report"]


def test_get_report_404(tmp_path):
    c = make(tmp_path)
    for rid in ("inconnu", "00000000-0000-0000-0000-000000000000"):
        r = c.get(f"/reports/{rid}")
        assert r.status_code == 404 and r.json()["error_code"] == "REPORT_NOT_FOUND"
    r = c.get("/reports/..%2F..%2Fedi_validator.sqlite3")  # chemin hors route : erreur typée, aucun contenu
    assert r.status_code == 404 and r.json()["error_code"] in ("REPORT_NOT_FOUND", "NOT_FOUND")
    assert set(r.json()) == {"error_code", "message", "correlation_id", "details"}


def test_download_json(tmp_path):
    c = make(tmp_path)
    created = post(c, BUSINESS.read_bytes()).json()
    r = c.get(f"/reports/{created['report_id']}/json")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
    assert "attachment" in r.headers["content-disposition"] and json.loads(r.content) == created["edi_report"]


def test_download_pdf(tmp_path):
    c = make(tmp_path)
    created = post(c, BUSINESS.read_bytes()).json()
    r = c.get(f"/reports/{created['report_id']}/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert c.get("/reports/00000000-0000-0000-0000-000000000000/pdf").status_code == 404


def test_pdf_matches_json(tmp_path):
    import fitz
    from pipeline.report_pdf import report_reference

    c = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service=_FakeAi(-0.2))
    created = post(c, OK.read_bytes()).json()
    pdf = c.get(f"/reports/{created['report_id']}/pdf").content
    text = "".join(page.get_text() for page in fitz.open(stream=pdf, filetype="pdf")).replace("\n", " ")
    report = json.loads(c.get(f"/reports/{created['report_id']}/json").content)
    assert report_reference(report) in text.replace(" ", "")  # PDF dérivé du JSON persisté
    assert "Analyse statistique" in text and "REVIEW" in text


def test_list_pagination(tmp_path):
    c = make(tmp_path)
    for _ in range(3):
        post(c, OK.read_bytes())
    page = c.get("/invoices?page=1&size=2").json()
    assert (page["total"], page["pages"], len(page["items"])) == (3, 2, 2)
    assert len(c.get("/invoices?page=2&size=2").json()["items"]) == 1
    for bad in ("page=0", "size=0", "size=101", "page=abc"):
        r = c.get(f"/invoices?{bad}")
        assert r.status_code in (400, 422) and "error_code" in r.json()


def test_list_filters(tmp_path):
    c = make(tmp_path)
    post(c, OK.read_bytes())
    post(c, BUSINESS.read_bytes())
    non = c.get("/invoices?compliance_status=NON_COMPLIANT").json()
    assert non["total"] == 1 and non["items"][0]["code_statut"] == 251
    assert c.get("/invoices?profile_id=EN16931_CORE_UBL_INVOICE").json()["total"] == 2
    assert c.get("/invoices?profile_id=AUTRE").json()["total"] == 0


def test_compare_reports(tmp_path):
    c = make(tmp_path)
    left = post(c, OK.read_bytes()).json()["report_id"]
    right = post(c, BUSINESS.read_bytes()).json()["report_id"]
    r = c.post("/reports/compare", json={"left_report_id": left, "right_report_id": right})
    body = r.json()
    assert r.status_code == 200 and body["equal"] is False and body["summary"]["by_category"]["STATUS"] >= 1
    assert c.post("/reports/compare", json={"left_report_id": left, "right_report_id": left}).json()["equal"]
    assert c.post("/reports/compare", json={"left_report_id": left}).status_code == 422
    assert c.post("/reports/compare", json={"left_report_id": left, "right_report_id": left, "x": 1}).status_code == 422
    missing = c.post("/reports/compare", json={"left_report_id": left, "right_report_id": "00000000-0000-0000-0000-000000000000"})
    assert missing.status_code == 404


def test_compare_does_not_call_validator(tmp_path, monkeypatch):
    c = make(tmp_path)
    left = post(c, OK.read_bytes()).json()["report_id"]
    import pipeline.validator as V
    monkeypatch.setattr(V, "validate_document", lambda *a, **k: (_ for _ in ()).throw(AssertionError("relancé")))
    assert c.post("/reports/compare", json={"left_report_id": left, "right_report_id": left}).status_code == 200
    assert c.get(f"/reports/{left}").status_code == 200 and c.get(f"/reports/{left}/pdf").status_code == 200


# ----------------------------------------------------------------------------- X1

def test_x1_fields_survive_the_schemas(tmp_path):
    on = Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True, xsd_details_enabled=True,
                  xsd_cascade_enabled=True)
    c = make(tmp_path, on)
    created = post(c, swapped_totals()).json()
    persisted = json.loads(c.get(f"/reports/{created['report_id']}/json").content)
    assert created["edi_report"] == persisted  # aucun champ additif X1 perdu par les schémas
    off = make(tmp_path / "off").post("/validate", files={"file": ("f.xml", swapped_totals(), "application/xml")}).json()
    keys = lambda r: set(r) | {k for e in r["erreurs"] for k in e}
    assert keys(created["edi_report"]) - keys(off["edi_report"])  # des champs X1 n'existent que sous indicateur


# ----------------------------------------------------------------------------- X2

def test_corrections_disabled_by_default(tmp_path):
    c = make(tmp_path)
    rid = post(c, swapped_totals()).json()["report_id"]
    listing = c.get(f"/reports/{rid}/corrections").json()
    assert listing["capability"] == {"enabled": False, "apply_enabled": False, "bulk_enabled": False}
    assert listing["corrections_proposees"] == []
    r = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": ["x"], "source_sha256": "0" * 64})
    assert r.status_code == 403 and r.json()["error_code"] == "CORRECTION_DISABLED"


def test_correction_flow_revalidates_and_links_a_new_report(tmp_path):
    c = make(tmp_path, X2_ALL)
    data = swapped_totals()
    created = post(c, data).json()
    rid, sha = created["report_id"], hashlib.sha256(data).hexdigest()
    listing = c.get(f"/reports/{rid}/corrections").json()
    assert listing["source_sha256"] == sha and listing["corrections_proposees"]
    move = next(p for p in listing["corrections_proposees"] if p["auto_applicable"] and not p["destructive"])
    r = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": [move["id"]], "source_sha256": sha})
    body = r.json()
    assert r.status_code == 200 and body["revalidation_status"] and body["report_id"] != rid
    new = c.get(f"/reports/{body['report_id']}").json()
    assert new["code_statut"] == 250 and c.get(f"/reports/{rid}").json()["code_statut"] == 251  # original conservé
    xml = c.get(f"/corrections/{body['run_id']}/xml")
    assert xml.status_code == 200 and hashlib.sha256(xml.content).hexdigest() == body["corrected_sha256"]
    history = c.get("/invoices").json()["items"]
    child = next(i for i in history if i["report_id"] == body["report_id"])
    assert child["parent_validation_id"] is not None
    again = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": [move["id"]], "source_sha256": sha})
    assert again.status_code == 409 and again.json()["error_code"] == "CORRECTION_ALREADY_APPLIED"


def test_correction_preconditions(tmp_path):
    c = make(tmp_path, X2_ALL)
    data = swapped_totals()
    rid = post(c, data).json()["report_id"]
    sha = hashlib.sha256(data).hexdigest()
    stale = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": ["x"], "source_sha256": "f" * 64})
    assert stale.status_code == 409 and stale.json()["error_code"] == "SOURCE_CHANGED"
    unknown = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": ["inconnue"], "source_sha256": sha})
    assert unknown.status_code == 422 and unknown.json()["error_code"] == "CORRECTION_UNKNOWN"
    empty = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": [], "source_sha256": sha})
    assert empty.status_code == 422 and empty.json()["error_code"] == "NO_CORRECTION_SELECTED"
    bad = c.post(f"/reports/{rid}/corrections/apply", json={"correction_ids": [], "source_sha256": "pas-un-hash"})
    assert bad.status_code == 422 and bad.json()["error_code"] == "CONTRACT_INVALID"
    assert c.post("/reports/00000000-0000-0000-0000-000000000000/corrections/apply",
                  json={"correction_ids": ["x"], "source_sha256": sha}).status_code == 404


def test_apply_flag_off_refuses_without_hidden_application(tmp_path):
    c = make(tmp_path, Settings(xml_correction_enabled=True))
    data = swapped_totals()
    rid = post(c, data).json()["report_id"]
    move = c.get(f"/reports/{rid}/corrections").json()["corrections_proposees"][0]
    r = c.post(f"/reports/{rid}/corrections/apply",
               json={"correction_ids": [move["id"]], "source_sha256": hashlib.sha256(data).hexdigest()})
    assert r.status_code == 403 and r.json()["error_code"] == "CORRECTION_APPLY_DISABLED"
    assert c.get("/invoices").json()["total"] == 1  # aucun nouveau rapport


def test_candidate_download_is_protected(tmp_path):
    c = make(tmp_path, X2_ALL)
    for run_id in ("run-00000000000000000000", "..%2F..%2Fedi_validator.sqlite3", "run-zz"):
        assert c.get(f"/corrections/{run_id}/xml").status_code == 404
    assert make(tmp_path / "off").get("/corrections/run-00000000000000000000/xml").status_code == 403


# ----------------------------------------------------------------------------- analyse statistique

class _FakeAi:
    """Service IA injecté (scores imposés) : vérifie le routage, la persistance et l'absence d'effet sur le verdict."""

    def __init__(self, score):
        self.score = score

    def health(self):
        return {"model": "ok", "reason": None, "model_version": "fake", "method": "random_forest"}

    def analyse(self, path, report):
        from ml.cross_checker import cross_check
        from ml.detector import AnomalyResult
        a = AnomalyResult.from_score(self.score, "fake", "random_forest")
        check = cross_check(report.get("erreurs") or [], a, None, report.get("compliance_status"))
        return {"disponible": True, "raison": None, "methode": "random_forest", "score": a.score, "alerte": a.is_suspect,
                "frontiere": a.boundary, "modele_version": "fake", "severite_finale": check.final_severity,
                "severite": check.to_public_dict()}


@pytest.mark.parametrize("doc, score, severity", [
    (BUSINESS, -0.3, "HIGH"), (BUSINESS, 0.3, "MEDIUM"), (OK, -0.3, "REVIEW"), (OK, 0.3, "LOW"), (OK, 0.0, "LOW"),
])
def test_four_rule_ai_situations(tmp_path, doc, score, severity):
    c = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service=_FakeAi(score))
    plain = make(tmp_path / "plain").post("/validate", files={"file": (doc.name, doc.read_bytes(), "application/xml")}).json()
    body = post(c, doc.read_bytes(), doc.name).json()
    report = body["edi_report"]
    assert report["analyse_ia"]["severite"]["final_severity"] == severity
    for key in ("code_statut", "statut", "compliance_status", "erreurs", "nb_erreurs", "score_anomalie"):
        assert report[key] == plain["edi_report"][key]  # le score ne modifie jamais le verdict déterministe
    assert "REJETEE" not in json.dumps(report["analyse_ia"])


def test_real_model_analysis_through_the_api(tmp_path):
    c = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service="auto")  # modèle livré réel
    report = post(c, OK.read_bytes(), OK.name).json()["edi_report"]
    ai = report["analyse_ia"]
    assert ai["disponible"] and ai["methode"] == "random_forest" and ai["severite"]["final_severity"] in ("LOW", "REVIEW")
    assert ai["explication_shap"]["available"] and ai["analyse_zscore"]["reference_population"] == "etiquette_0"
    assert report["code_statut"] == 250 and report["score_anomalie"] is None


def test_ai_unavailable_is_reported_explicitly(tmp_path):
    c = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service=None)
    report = post(c, BUSINESS.read_bytes()).json()["edi_report"]
    assert report["analyse_ia"]["disponible"] is False and report["analyse_ia"]["raison"] == "AI_SERVICE_UNAVAILABLE"
    assert report["analyse_ia"]["severite"]["final_severity"] == "MEDIUM" and report["code_statut"] == 251


def test_ai_failure_never_breaks_validation(tmp_path):
    class Broken(_FakeAi):
        def analyse(self, path, report):
            raise RuntimeError("panne interne C:\\chemin\\prive")
    r = post(make(tmp_path, Settings(ai_analysis_enabled=True), ai_service=Broken(0)), OK.read_bytes())
    assert r.status_code == 200 and r.json()["edi_report"]["analyse_ia"]["raison"] == "AI_ANALYSIS_FAILED"
    assert "prive" not in r.text


# ----------------------------------------------------------------------------- santé, sécurité, OpenAPI

def test_health_ok(tmp_path):
    body = make(tmp_path).get("/health").json()
    assert body["status"] == "ok" and body["database"] == "ok" and body["model"] == "disabled"
    assert body["checks"]["ocr"] == "not_provided"


def test_health_degraded(tmp_path):
    r = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service=None).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "degraded" and r.json()["model"] == "unavailable"


def test_health_unavailable(tmp_path):
    app = create_app(Settings(), data_dir=tmp_path / "data", ai_service=None)

    class Down:
        def list_invoices(self, *a, **k):
            raise RuntimeError("base indisponible")
    app.state.services.repository = Down()
    r = TestClient(app).get("/health")
    assert r.status_code == 503 and r.json()["status"] == "unavailable" and r.json()["database"] == "unavailable"


def test_no_ocr_route_and_closed_contract(tmp_path):
    paths = set(TestClient(create_app(Settings(), data_dir=tmp_path, ai_service=None)).get("/openapi.json").json()["paths"])
    assert not any("ocr" in p.lower() for p in paths)
    assert {"/validate", "/reports/{report_id}", "/reports/{report_id}/json", "/reports/{report_id}/pdf", "/invoices",
            "/reports/compare", "/health", "/reports/{report_id}/corrections",
            "/reports/{report_id}/corrections/apply", "/corrections/{run_id}/xml"} == paths


def test_openapi_lists_the_six_v1_targets_without_a_placeholder_value(tmp_path):
    """Swagger affichait « string » comme valeur pré-remplie de target_profile_id, ce qui faisait échouer
    l'exécution par défaut (422) ; la documentation propose désormais la liste fermée des six cibles V1."""
    from api.services import V1_TARGETS
    spec = TestClient(create_app(Settings(), data_dir=tmp_path, ai_service=None)).get("/openapi.json").json()
    ref = spec["paths"]["/validate"]["post"]["requestBody"]["content"]["multipart/form-data"]["schema"]["$ref"]
    prop = spec["components"]["schemas"][ref.rsplit("/", 1)[-1]]["properties"]["target_profile_id"]
    assert prop["enum"] == list(V1_TARGETS) and len(prop["enum"]) == 6
    assert "default" not in prop and "string" not in prop["enum"]
    # Sans exemple vide, Swagger UI pré-sélectionne et envoie la première cible (AIFE) : l'exemple doit rester "".
    assert prop["examples"] == [""]
    assert "target_profile_id" not in spec["components"]["schemas"][ref.rsplit("/", 1)[-1]].get("required", [])


def test_empty_target_is_the_same_as_no_target(tmp_path):
    c = make(tmp_path)
    absent = post(c, OK.read_bytes()).json()["edi_report"]
    empty = post(c, OK.read_bytes(), target_profile_id="").json()["edi_report"]
    keys = ("code_statut", "compliance_status", "processing_status", "profile_id", "xsd_status")
    assert {k: absent[k] for k in keys} == {k: empty[k] for k in keys}


def test_unexpected_error_is_controlled(tmp_path, monkeypatch):
    c = TestClient(create_app(Settings(), data_dir=tmp_path / "data", ai_service=None), raise_server_exceptions=False)
    import api.services as S
    monkeypatch.setattr(S.ValidationService, "validate_upload", lambda *a, **k: 1 / 0)
    r = post(c, OK.read_bytes())
    assert r.status_code == 500 and r.json()["error_code"] == "INTERNAL_ERROR"
    assert "Traceback" not in r.text and "ZeroDivision" not in r.text and r.headers[CORRELATION_HEADER]


def test_cors_is_restricted(tmp_path):
    c = make(tmp_path)
    ok = c.options("/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    bad = c.options("/health", headers={"Origin": "https://exemple.invalid", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


def test_correlation_id_is_echoed_only_when_safe(tmp_path):
    c = make(tmp_path)
    assert c.get("/health", headers={CORRELATION_HEADER: "abc-12345678"}).headers[CORRELATION_HEADER] == "abc-12345678"
    assert c.get("/health", headers={CORRELATION_HEADER: "<script>"}).headers[CORRELATION_HEADER] != "<script>"


def test_upload_is_bounded_before_the_service(tmp_path, monkeypatch):
    import api.services as S
    monkeypatch.setattr(S.ValidationService, "check_upload", lambda self, *a: None)  # seule la lecture bornée protège
    r = post(make(tmp_path, Settings(max_upload_bytes=1000)), OK.read_bytes())
    assert r.status_code == 413 and r.json()["error_code"] == "FILE_TOO_LARGE"


def test_pdf_shows_the_explanations_of_the_persisted_ai_section(tmp_path):
    import fitz

    c = make(tmp_path, Settings(ai_analysis_enabled=True), ai_service="auto")
    created = post(c, OK.read_bytes(), OK.name).json()
    ai = created["edi_report"]["analyse_ia"]
    pdf = c.get(f"/reports/{created['report_id']}/pdf").content
    text = " ".join(" ".join(p.get_text() for p in fitz.open(stream=pdf, filetype="pdf")).split())
    for expected in ("Sévérité de synthèse", ai["severite_finale"], "Raisons de la sévérité",
                     "Explication par z-score", "etiquette_0", "Explication SHAP", "Contribution φ (probabilité)",
                     ai["explication_shap"]["contributions"][0]["feature"]):
        assert expected in text, expected
    assert "analyse_zscore_raison" not in text  # plus de clé technique brute
