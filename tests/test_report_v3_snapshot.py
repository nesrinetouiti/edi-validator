# tests/test_report_v3_snapshot.py
# Tests R10 — snapshot V3 du rapport legacy (guide R10-G / R10-V4-CLOSURE G).
#
# L'oracle tests/fixtures/report_v3_baseline.json a été capturé sur le code V3
# avant toute modification et n'est jamais régénéré. Contrat : snapshot V3
# identique hors champs additifs autorisés ; la projection legacy (13 clés,
# valeurs, types, nullabilité, ordre relatif) est comparée strictement ; les
# seules clés supplémentaires sont les métadonnées multiprofils R10.

import hashlib
import json
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_INVOICE
from pipeline.report_generator import MULTIPROFILE_KEYS, generate_report
from pipeline.validator import validate_invoice
from pipeline.xsd_validator import XsdError, XsdValidationResult

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ORACLE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "report_v3_baseline.json"
ORACLE_SHA256 = "e959b6a723d5eb4195d5b61034d6cab0ef5246dfc08dba10f8e79b1dbaa958b2"
DATE_PLACEHOLDER = "<DATE_VALIDATION_NORMALIZED>"
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
LEGACY_KEYS = [
    "facture_id", "date_validation", "document_type", "format_detecte", "xsd_used", "profil",
    "statut", "code_statut", "nb_erreurs", "erreurs", "score_anomalie",
    "interpretation_anomalie", "sources_validation",
]
# Oracle littéral des clés additives R10 (jamais lu depuis la constante de production).
EXPECTED_R10_KEYS = [
    "container_format", "syntax", "syntax_version", "profile_id", "profile_status",
    "max_validation_level", "validation_level", "xsd_status", "ruleset_used",
    "processing_status", "compliance_status",
]
INTERNAL_V31_FIELDS = (
    "categorie_xsd", "expected_tag", "found_tag", "zone_metier",
    "confiance_recommandation", "priorite_xsd",
)


@pytest.fixture(autouse=True)
def _frozen_capture_clock(monkeypatch):
    """Horloge figée à la date de capture de l'oracle (2026-09-19) : le message
    historique de G1.07 embarque `date.today()` ; il est comparé exactement,
    sans normalisation, avec la même date que lors de la capture."""
    import datetime as _datetime
    from rules import business_rules as _business_rules

    class _FrozenDate(_datetime.date):
        @classmethod
        def today(cls):
            return cls(2026, 9, 19)

    monkeypatch.setattr(_business_rules, "date", _FrozenDate)


def _oracle():
    raw = ORACLE_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ORACLE_SHA256, "oracle V3 modifié : interdit"
    return json.loads(raw.decode("utf-8"))


def _normalize(report):
    out = {k: v for k, v in report.items() if k != "_filepath"}
    assert ISO_RE.match(out["date_validation"]), out["date_validation"]
    out["date_validation"] = DATE_PLACEHOLDER
    return out


def _run_case(case, tmp_path):
    path = PROJECT_ROOT / case["input_path"]
    if case["input_sha256"] is not None:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == case["input_sha256"], case["case_id"]
        target = str(path)
    else:
        assert not path.exists()
        target = case["input_path"]
    if case["mock"] is None:
        return validate_invoice(target, output_dir=str(tmp_path))
    with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: MagicMock(side_effect=RuntimeError("erreur test"))}):
        return validate_invoice(target, output_dir=str(tmp_path))


# Correctif A2 (« service historique et facture Peppol reconnue », contrat R9) — décision de la responsable du
# 20/11/2026, option (a) liste fermée (STATUS, addenda (18) et (19)) : l'oracle est protégé. Le fichier de l'oracle n'est ni modifié ni régénéré (son empreinte
# reste contrôlée) ; le rapport V3 figé de ces deux entrées y demeure, comme trace historique. Liste FERMÉE des
# deux entrées dont l'attendu applicable change, parce que le comportement voulu change : la détection réelle
# reconnaît ces deux factures comme des factures Peppol BIS ; le service historique leur oppose le refus
# contrôlé du contrat R9 au lieu de leur appliquer le schéma AIFE (avant : REJETEE, 251, « profil » BASE,
# xsd_used F1BASE_UBL-invoice-2.1.xsd, 19 erreurs IRR_SYNTAX). Le nouvel attendu est écrit à la main, d'après le
# contrat ; il n'est jamais produit par le moteur. La troisième entrée de la catégorie
# (legacy_service_peppol_a10_external_01) n'est pas reconnue comme Peppol par la détection : elle n'est pas
# concernée et reste comparée à l'oracle.
R9_SUPERSEDED_CASES = ("legacy_service_peppol_base_example", "legacy_service_peppol_negative_inv")
R9_REFUSAL_REPORT = {
    "facture_id": "INCONNU",
    "date_validation": DATE_PLACEHOLDER,
    "document_type": "INCONNU",
    "format_detecte": "UBL 2.1",
    "xsd_used": None,
    "profil": "UNSUPPORTED",
    "statut": "REJETEE",
    "code_statut": 251,
    "nb_erreurs": 1,
    "erreurs": [{
        "niveau": "CONTROLE ENTREE",
        "code": "UNSUPPORTED_PROFILE",
        "regle": "UNSUPPORTED_PROFILE",
        "ligne": None,
        "colonne": None,
        "message": (
            "Ce document est reconnu comme une facture Peppol BIS Billing 3.0. Le contrôle AIFE BASE qui a été "
            "demandé ne s'applique pas à une facture d'un autre profil et n'est jamais imposé à un document qui "
            "en indique un autre. Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier "
            "n'ont été vérifiées. Pour le faire contrôler selon le profil qu'il indique, soumettez-le à la "
            "validation avec identification automatique du profil."),
        "recommandation": (
            "Vérifiez que le profil et la version indiqués dans le document sont pris en charge et "
            "correspondent au profil demandé, puis relancez la validation."),
    }],
    "score_anomalie": None,
    "interpretation_anomalie": None,
    "sources_validation": {},
}


def _expected_report(case):
    """Attendu applicable à un cas : celui de l'oracle, sauf pour les deux entrées de R9_SUPERSEDED_CASES."""
    return R9_REFUSAL_REPORT if case["case_id"] in R9_SUPERSEDED_CASES else case["report"]


def _assert_snapshot(case, report):
    keys = list(report.keys())
    assert list(case["report"].keys()) == LEGACY_KEYS, case["case_id"]
    expected = _expected_report(case)
    assert list(expected.keys()) == LEGACY_KEYS, case["case_id"]
    legacy_projection = {key: report[key] for key in LEGACY_KEYS}
    assert _normalize(legacy_projection) == expected, case["case_id"]
    # Types et nullabilité legacy identiques à l'attendu (clé par clé).
    for key in LEGACY_KEYS:
        if key == "date_validation":
            continue
        assert type(report[key]) is type(expected[key]), (case["case_id"], key)
    # Ordre relatif des clés legacy conservé ; ensemble public = legacy ∪ 11 clés
    # additives R10 (aucune position absolue imposée aux nouvelles clés).
    public_keys = [k for k in keys if k != "_filepath"]
    assert [k for k in public_keys if k in LEGACY_KEYS] == LEGACY_KEYS, case["case_id"]
    assert set(public_keys) == set(LEGACY_KEYS) | set(EXPECTED_R10_KEYS), case["case_id"]
    assert len(public_keys) == len(LEGACY_KEYS) + len(EXPECTED_R10_KEYS), case["case_id"]
    assert keys[-1] == "_filepath"


def _walk_keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _walk_keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _walk_keys(inner)


# ============================================================
# Tests nommés du guide
# ============================================================

def test_production_key_constant_matches_literal_oracle():
    # Ensemble exact et absence de doublons ; aucun ordre imposé aux clés additives.
    assert set(MULTIPROFILE_KEYS) == set(EXPECTED_R10_KEYS)
    assert len(MULTIPROFILE_KEYS) == len(set(MULTIPROFILE_KEYS)) == len(EXPECTED_R10_KEYS)
    assert not (set(EXPECTED_R10_KEYS) & set(LEGACY_KEYS))


def test_v3_snapshot_accepted(tmp_path):
    cases = [c for c in _oracle()["cases"] if c["category"] == "ACCEPTED"]
    assert len(cases) == 7
    for case in cases:
        report = _run_case(case, tmp_path)
        _assert_snapshot(case, report)
        assert report["code_statut"] == 250 and report["statut"] == "ACCEPTEE"
        assert report["nb_erreurs"] == 0 and report["erreurs"] == []
        assert report["profil"] == "BASE" and report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
        assert set(report["sources_validation"]) == {"xsd", "regles_metier", "norme_semantique"}
        # Champs additifs cohérents avec l'exécution réelle (XSD + 19 règles).
        assert report["processing_status"] == "COMPLETED"
        assert report["compliance_status"] == "COMPLIANT"
        assert report["xsd_status"] == "PASSED"
        assert report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
        assert report["validation_level"] == "FULL_PIPELINE"
        assert report["profile_id"] == "AIFE_BASE_UBL_INVOICE" and report["syntax_version"] == "UBL_2_1"


def test_v3_snapshot_rejected(tmp_path):
    oracle = _oracle()
    rejected = [c for c in oracle["cases"] if c["category"] != "ACCEPTED"]
    assert len(rejected) == 29 and len(oracle["cases"]) == 36
    expected_by_category = {
        "RULES_REJECTED": ("COMPLETED", "NON_COMPLIANT", "PASSED", ["AIFE_BASE_INVOICE_V3_19"], "FULL_PIPELINE"),
        "XSD_REJECTED": ("COMPLETED", "NON_COMPLIANT", "FAILED", [], "XSD_ONLY"),
        "INPUT_REJECTED": ("INPUT_REJECTED", "NOT_EVALUATED", "NOT_RUN", [], "NOT_STARTED"),
        "UNSUPPORTED_TYPE": ("UNKNOWN_PROFILE", "NOT_EVALUATED", "NOT_RUN", [], "DETECTION_ONLY"),
        "UNSUPPORTED_FORMAT": ("UNKNOWN_PROFILE", "NOT_EVALUATED", "NOT_RUN", [], None),
        "PARSER_FAILURE_AFTER_XSD": ("TECHNICAL_FAILURE", "NOT_EVALUATED", "PASSED", [], "XSD_ONLY"),
    }
    for case in rejected:
        report = _run_case(case, tmp_path)
        _assert_snapshot(case, report)
        assert report["code_statut"] == 251 and report["statut"] == "REJETEE", case["case_id"]
        category = case["category"]
        if case["case_id"] in R9_SUPERSEDED_CASES:
            # Correctif A2 (contrat R9, décision du 20/11/2026) — facture que la détection reconnaît comme Peppol BIS : refus contrôlé
            # du service historique, rien n'est exécuté (avant : schéma AIFE exécuté, xsd_status FAILED).
            assert category == "LEGACY_SERVICE_ON_PEPPOL_INPUT"
            assert report["processing_status"] == "UNSUPPORTED_PROFILE", case["case_id"]
            assert report["compliance_status"] == "NOT_EVALUATED", case["case_id"]
            assert report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None, case["case_id"]
            assert report["ruleset_used"] == [] and report["validation_level"] == "DETECTION_ONLY", case["case_id"]
            assert report["profile_id"] == "AIFE_BASE_UBL_INVOICE", case["case_id"]      # la cible demandée
            assert report["syntax_version"] == "UNKNOWN", case["case_id"]
            continue
        if category == "LEGACY_SERVICE_ON_PEPPOL_INPUT":
            # Service legacy sur entrée Peppol réelle : comportement historique
            # (AIFE BASE appliqué), XSD exécuté ; règles seulement si XSD réussi.
            assert report["xsd_status"] in ("PASSED", "FAILED")
            if report["xsd_status"] == "PASSED":
                assert report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
            else:
                assert report["ruleset_used"] == []
            continue
        processing, compliance, xsd_status, ruleset_used, level = expected_by_category[category]
        assert report["processing_status"] == processing, case["case_id"]
        assert report["compliance_status"] == compliance, case["case_id"]
        assert report["xsd_status"] == xsd_status, case["case_id"]
        assert report["ruleset_used"] == ruleset_used, case["case_id"]
        if level is not None:
            assert report["validation_level"] == level, case["case_id"]
        else:
            # Format non supporté : CII (syntaxe connue) → DETECTION_ONLY ; racine inconnue → NOT_STARTED.
            assert report["validation_level"] in ("DETECTION_ONLY", "NOT_STARTED")
        # Cohérence xsd_status / xsd_used (clé legacy) sur tout chemin rejeté.
        assert (report["xsd_status"] == "NOT_RUN") == (report["xsd_used"] is None), case["case_id"]
        # Version publiée : résolue (UBL_2_1) dès qu'un XSD a réellement été
        # exécuté sur la cible legacy ; observée sinon ; null sans détection.
        if report["xsd_status"] != "NOT_RUN":
            assert report["syntax_version"] == "UBL_2_1", case["case_id"]
        elif processing == "INPUT_REJECTED":
            assert report["syntax_version"] is None, case["case_id"]
        else:
            assert report["syntax_version"] == "UNKNOWN", case["case_id"]


def test_oracle_fixture_is_immutable():
    raw = ORACLE_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ORACLE_SHA256
    assert raw[:3] != b"\xef\xbb\xbf" and b"\r\n" not in raw and raw.endswith(b"\n")
    oracle = json.loads(raw.decode("utf-8"))
    assert oracle["captured_from_commit"] == "4bc101aaa2ae565fe379b64b9b7ae010e5ca1455"
    for case in oracle["cases"]:
        assert list(case["report"].keys()) == LEGACY_KEYS
        assert not (set(case["report"]) & set(EXPECTED_R10_KEYS))
    # Date de capture portée par les messages G1.07 de l'oracle (horloge figée des tests).
    assert any("(2026-09-19)" in e["message"] for c in oracle["cases"] for e in c["report"]["erreurs"]
               if e.get("regle") == "G1.07")


def test_r9_superseded_cases_are_a_closed_list_and_the_oracle_keeps_their_v3_report():
    """Correctif A2 (contrat R9, décision du 20/11/2026). La liste des entrées dont l'attendu applicable n'est plus celui de l'oracle
    est fermée à deux cas ; l'oracle conserve, intact, leur rapport V3 (trace historique) ; seules les
    factures que la détection réelle reconnaît comme Peppol BIS y figurent."""
    from profiles.detector import detect_document

    assert R9_SUPERSEDED_CASES == ("legacy_service_peppol_base_example", "legacy_service_peppol_negative_inv")
    cases = {c["case_id"]: c for c in _oracle()["cases"] if c["category"] == "LEGACY_SERVICE_ON_PEPPOL_INPUT"}
    assert sorted(cases) == sorted(R9_SUPERSEDED_CASES + ("legacy_service_peppol_a10_external_01",))
    for case_id, case in cases.items():
        path = PROJECT_ROOT / case["input_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == case["input_sha256"], case_id
        recognised = detect_document(path).resolved_profile_id
        frozen = case["report"]
        if case_id in R9_SUPERSEDED_CASES:
            assert recognised == "PEPPOL_BIS_UBL_INVOICE", case_id
            # Rapport V3 figé, conservé dans l'oracle : le schéma AIFE appliqué à une facture Peppol.
            assert (frozen["statut"], frozen["code_statut"], frozen["nb_erreurs"]) == ("REJETEE", 251, 19), case_id
            assert frozen["profil"] == "BASE" and frozen["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd", case_id
            assert {e["code"] for e in frozen["erreurs"]} == {"IRR_SYNTAX"}, case_id
            assert _expected_report(case) is R9_REFUSAL_REPORT
        else:
            assert recognised is None, case_id                    # non reconnue : non concernée par R9
            assert _expected_report(case) is frozen


# ============================================================
# Compatibilité des appels legacy sans contexte et JSON sur disque
# ============================================================

def test_legacy_generate_report_without_context_stays_pure_v3(tmp_path):
    report = generate_report(
        invoice_id="FAC-R10", format_detected="UBL 2.1",
        xsd_result=XsdValidationResult(is_valid=True, document_type="Invoice",
                                       xsd_used="F1BASE_UBL-invoice-2.1.xsd"),
        output_dir=str(tmp_path),
    )
    assert list(report.keys()) == LEGACY_KEYS + ["_filepath"]
    assert not (set(report) & set(EXPECTED_R10_KEYS))
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert list(written.keys()) == LEGACY_KEYS


def test_json_on_disk_equals_returned_dict_except_filepath(tmp_path):
    oracle = _oracle()
    for case_id in ("valid_ubl_valide_complet", "rules_erreur_metier_tva", "xsd_erreur_xsd",
                    "input_fixture_empty", "unsupported_fixture_creditnote_ubl",
                    "unsupported_fixture_valid_cii", "mocked_parser_failure_after_xsd"):
        case = next(c for c in oracle["cases"] if c["case_id"] == case_id)
        report = _run_case(case, tmp_path)
        written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
        public = {k: v for k, v in report.items() if k != "_filepath"}
        assert written == public, case_id
        assert list(written.keys()) == list(public.keys()), case_id
        assert "_filepath" not in written
        assert json.loads(json.dumps(public, ensure_ascii=False)) == public


def test_internal_v31_hidden_and_no_absolute_paths(tmp_path):
    oracle = _oracle()
    xsd_cases = [c for c in oracle["cases"] if c["category"] == "XSD_REJECTED"]
    assert xsd_cases
    for case in xsd_cases + [next(c for c in oracle["cases"] if c["case_id"] == "valid_ubl_valide_complet")]:
        report = _run_case(case, tmp_path)
        public = {k: v for k, v in report.items() if k != "_filepath"}
        keys = set(_walk_keys(public))
        assert not (keys & set(INTERNAL_V31_FIELDS)), case["case_id"]
        assert not (keys & {"schema_used", "schema_ref", "target_profile_status", "xsd_path", "_filepath"})
        text = json.dumps(public, ensure_ascii=False)
        assert not re.search(r"[A-Za-z]:[\\/]", text), case["case_id"]
        assert "Users" not in text and str(PROJECT_ROOT) not in text and str(tmp_path) not in text
        written = Path(report["_filepath"]).read_text(encoding="utf-8")
        assert not re.search(r"[A-Za-z]:[\\/]", written) and "Users" not in written


def test_xsd_error_entries_keep_legacy_shape_with_internal_fields_present_on_result(tmp_path):
    """Les XsdError portent bien les champs internes V3.1 (non None sur une
    erreur réelle), et le rapport ne les publie pas."""
    from pipeline.xsd_validator import validate_xsd
    result = validate_xsd(str(PROJECT_ROOT / "data" / "invalid" / "erreur_xsd.xml"))
    assert result.has_errors() and isinstance(result.errors[0], XsdError)
    assert result.errors[0].categorie_xsd is not None
    report = generate_report(invoice_id="X", format_detected="UBL 2.1", xsd_result=result,
                             document_type="Invoice", xsd_used=result.xsd_used, output_dir=str(tmp_path))
    for entry in report["erreurs"]:
        assert not (set(entry) & set(INTERNAL_V31_FIELDS))
        assert set(entry) == {"niveau", "code", "regle", "chemin", "ligne", "colonne", "occurrences",
                              "message", "recommandation"}
