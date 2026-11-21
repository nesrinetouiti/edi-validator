"""X1 — contrat JSON : clés legacy conservées, champs X1 seulement sous indicateurs,
JSON écrit identique au rapport, aucune fuite de message brut ni de chemin absolu,
corpus manuel du guide (X1-G) indicateurs actifs et désactivés."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from config.settings import DEFAULT_SETTINGS, Settings
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document
from pipeline.xsd_advanced import CASCADE_KEY, X1_ENTRY_FIELDS

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
ALL_ON = Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True, xsd_details_enabled=True,
                  xsd_confidence_visible=True, xsd_xml_snippet_enabled=True, xsd_priority_enabled=True,
                  xsd_cascade_enabled=True)
LEGACY_ENTRY_KEYS = ("niveau", "code", "regle", "chemin", "ligne", "colonne", "occurrences", "message",
                     "recommandation")

# Tests manuels exacts du guide X1-G (+ contexte de service réel de chaque document).
MANUAL_X1 = [
    (ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_05_xsd_balise_manquante.xml", LEGACY_AIFE_BASE_INVOICE_SERVICE),
    (ROOT / "tests" / "fixtures" / "x1" / "ubl_valid_04_invoice_lines_ancienne_version_reconstituee.xml",
     LEGACY_AIFE_BASE_INVOICE_SERVICE),
    (ROOT / "data" / "real_cases" / "peppol" / "valid" / "base-example.xml", None),
    (ROOT / "data" / "real_cases" / "peppol" / "valid" / "Allowance-example.xml", None),
    (ROOT / "data" / "real_cases" / "peppol" / "edge" / "base-negative-inv-correction.xml", None),
]
RAW_MARKERS = ("Reason:", "Schema:", "Instance:", "xsd:sequence", "Path:", "XMLSchema", "xmlschema")


def _run(path, tmp_path, settings, context=None):
    return validate_document(str(path), output_dir=str(tmp_path / "json"), settings=settings,
                             service_context=context).report


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


def _corpus():
    files = [(p, None) for folder in sorted(MANUAL.iterdir()) if folder.is_dir()
             for p in sorted((folder / "04_xml_xsd").glob("*.xml"))]
    return files + MANUAL_X1


@pytest.mark.parametrize("path, context", MANUAL_X1, ids=[p.name for p, _c in MANUAL_X1])
def test_manual_x1_corpus_flags_on_and_off(path, context, tmp_path):
    off = _run(path, tmp_path, DEFAULT_SETTINGS, context)
    on = _run(path, tmp_path, ALL_ON, context)
    for key in ("statut", "code_statut", "compliance_status", "processing_status", "validation_level",
                "xsd_used", "ruleset_used", "profile_id", "document_type", "syntax"):
        assert on.get(key) == off.get(key), key  # X1 ne change ni le verdict ni la trace
    assert CASCADE_KEY not in off
    assert all(not set(e) & set(X1_ENTRY_FIELDS) for e in off["erreurs"])
    off_xsd = [e for e in off["erreurs"] if e["code"] == "IRR_SYNTAX"]
    on_xsd = [e for e in on["erreurs"] if e["code"] == "IRR_SYNTAX"]
    assert sum(e["occurrences"] for e in on_xsd) == sum(e["occurrences"] for e in off_xsd)
    assert sum(len(e["details"]) for e in on_xsd) == len(off_xsd)
    assert "REJ_SEMAN" not in [e["code"] for e in on["erreurs"]] or not off_xsd
    assert _written(on) == {k: v for k, v in on.items() if k != "_filepath"}


def test_x1_fields_only_under_their_flags(tmp_path):
    path = MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "04_xml_xsd" / "pep_structure_plusieurs_erreurs.xml"
    combos = {
        "master": (Settings(xsd_advanced_enabled=True), {"categorie_xsd", "zone_metier"}),
        "details": (Settings(xsd_advanced_enabled=True, xsd_details_enabled=True),
                    {"categorie_xsd", "zone_metier", "details"}),
        "consolidation": (Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True),
                          {"categorie_xsd", "zone_metier", "chemins_concernes"}),
        "confidence": (Settings(xsd_advanced_enabled=True, xsd_confidence_visible=True),
                       {"categorie_xsd", "zone_metier", "confiance_recommandation"}),
    }
    for name, (settings, expected) in combos.items():
        report = _written(_run(path, tmp_path, settings))
        for entry in report["erreurs"]:
            assert set(entry) - set(LEGACY_ENTRY_KEYS) == expected, name
            assert tuple(k for k in entry if k in LEGACY_ENTRY_KEYS) == LEGACY_ENTRY_KEYS


@pytest.mark.parametrize("path, context", _corpus(), ids=lambda v: getattr(v, "name", "ctx"))
def test_x1_json_never_leaks_raw_engine_text_or_private_paths(path, context, tmp_path):
    report = _run(path, tmp_path, ALL_ON, context)
    text = Path(report["_filepath"]).read_text(encoding="utf-8")
    for marker in RAW_MARKERS:
        assert marker not in text, marker
    assert not re.search(r"[A-Za-z]:[\\/]", text) and "Users" not in text
    assert str(tmp_path) not in text
    codes = [e["code"] for e in report["erreurs"]]
    if "IRR_SYNTAX" in codes:
        assert set(codes) == {"IRR_SYNTAX"}  # aucun REJ_SEMAN ni règle après un échec XSD


@pytest.mark.parametrize("name, path, context", [
    ("aife", ROOT / "data" / "valid" / "ubl_valide_complet.xml", LEGACY_AIFE_BASE_INVOICE_SERVICE),
    ("en_inv", MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml", None),
    ("en_cn", MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "01_valides" / "cn_en16931_valide.xml", None),
    ("pep_inv", MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "01_valides" / "pep_valide_processus_01.xml", None),
    ("pep_cn", MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "01_valides" / "cnp_valide_billing_01.xml", None),
    ("cii", MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_valide_reference.xml", None),
])
def test_valid_documents_are_untouched_by_x1(name, path, context, tmp_path):
    off, on = _run(path, tmp_path, DEFAULT_SETTINGS, context), _run(path, tmp_path, ALL_ON, context)
    strip = lambda r: {k: v for k, v in r.items() if k not in ("date_validation", "_filepath")}
    assert strip(on) == strip(off)


def test_credit_note_and_cii_never_receive_invoice_wording(tmp_path):
    for path in sorted((MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "04_xml_xsd").glob("*.xml")) + \
            sorted((MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "04_xml_xsd").glob("*.xml")):
        report = _run(path, tmp_path, ALL_ON)
        for entry in report["erreurs"]:
            for key in ("zone_metier", "extrait_xml"):
                assert "facture" not in str(entry.get(key) or "").lower(), (path.name, key)
            for detail in entry.get("details", []):
                assert "facture" not in str(detail.get("zone_metier") or "").lower()
        assert CASCADE_KEY not in report
    for path in sorted((MANUAL / "CII_D16B_INVOICE" / "04_xml_xsd").glob("*.xml")):
        report = _run(path, tmp_path, ALL_ON, None)
        for entry in report["erreurs"]:
            assert entry.get("zone_metier") is None and "extrait_xml" not in entry
