"""R22 — rapport PDF dérivé exclusivement du rapport JSON canonique.

Les rapports utilisés sont produits par l'orchestrateur réel (six profils, refus,
échec XSD) ; le texte du PDF est relu avec PyMuPDF et comparé aux valeurs du
JSON. Aucun test ne déduit l'attendu du PDF lui-même.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import fitz  # PyMuPDF, déjà dépendance du projet
import pytest

import pipeline.report_pdf as report_pdf
from pipeline.report_pdf import (
    NOT_OFFICIAL_NOTICE,
    PdfReportError,
    generate_pdf_report,
    report_reference,
)
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
DOCS = {
    "aife": (ROOT / "data" / "valid" / "ubl_valide_complet.xml", LEGACY_AIFE_BASE_INVOICE_SERVICE),
    "en_inv_rules": (MANUAL / "EN16931_CORE_UBL_INVOICE" / "03_multi_erreurs", None),
    "pep_cn": (MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "01_valides" / "cnp_valide_billing_01.xml", None),
    "cii": (MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_valide_reference.xml", None),
    "xsd_fail": (MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "04_xml_xsd" / "pep_structure_plusieurs_erreurs.xml", None),
    "unknown": (ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml", None),
}


def _report(name, tmp_path):
    path, context = DOCS[name]
    if path.is_dir():
        path = sorted(path.glob("*.xml"))[0]
    return validate_document(str(path), output_dir=str(tmp_path), service_context=context).report


def _pdf_text(path: Path) -> str:
    with fitz.open(str(path)) as doc:
        return "\n".join(page.get_text() for page in doc)


def _normalise(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.parametrize("name", sorted(DOCS))
def test_pdf_matches_json(name, tmp_path):
    report = _report(name, tmp_path)
    out = generate_pdf_report(report, tmp_path / "rapport.pdf")
    assert out == tmp_path / "rapport.pdf" and out.stat().st_size > 0
    text = _normalise(_pdf_text(out))
    for key in ("facture_id", "statut", "code_statut", "format_detecte", "document_type"):
        assert _normalise(str(report[key])) in text, key
    if report.get("xsd_used"):
        assert report["xsd_used"] in text
    for key in ("profile_id", "compliance_status", "processing_status", "validation_level", "xsd_status"):
        if report.get(key):
            assert str(report[key]) in text, key
    for ruleset in report.get("ruleset_used") or []:
        assert ruleset in text
    for entry in report["erreurs"]:
        assert _normalise(entry["message"])[:60] in text
        if entry.get("recommandation"):
            assert _normalise(entry["recommandation"])[:60] in text
        if entry.get("chemin"):
            assert entry["chemin"].replace(" ", "") in text.replace(" ", "")
    scope = report.get("portee_validation")
    if scope:
        assert _normalise(scope["mention"])[:60] in text
        for item in scope["detail_non_evaluees"]:
            assert item["regle"] in text
    assert report_reference(report) in text.replace(" ", "")


def test_pdf_null_optional_fields(tmp_path):
    report = _report("unknown", tmp_path)
    assert report["xsd_used"] is None and report["profile_id"] is None
    text = _normalise(_pdf_text(generate_pdf_report(report, tmp_path / "r.pdf")))
    assert "non renseigné" in text
    assert "None" not in text and "null" not in text
    minimal = {"facture_id": "INCONNU", "date_validation": "2026-11-21T10:00:00", "statut": "REJETEE",
               "code_statut": 251, "erreurs": []}
    text = _normalise(_pdf_text(generate_pdf_report(minimal, tmp_path / "m.pdf")))
    assert "Aucune erreur dans le rapport." in text
    assert "Le rapport ne déclare pas de portée de validation." in text


def test_pdf_line_and_column_only_when_present(tmp_path):
    report = _report("xsd_fail", tmp_path)
    entry = report["erreurs"][0]
    text = _normalise(_pdf_text(generate_pdf_report(report, tmp_path / "r.pdf")))
    assert ("Ligne" in text) == any(e.get("ligne") is not None for e in report["erreurs"])
    if entry.get("colonne") is None:
        assert "Colonne" not in text


def test_pdf_atomic_write(tmp_path, monkeypatch):
    report = _report("cii", tmp_path)
    target = tmp_path / "out" / "rapport.pdf"
    target.parent.mkdir()
    target.write_bytes(b"ancien contenu")

    class Boom(RuntimeError):
        pass

    def broken_build(self, *args, **kwargs):
        Path(self.filename).write_bytes(b"%PDF-partiel")
        raise Boom("panne")
    monkeypatch.setattr(report_pdf.SimpleDocTemplate, "build", broken_build)
    with pytest.raises(PdfReportError) as exc:
        generate_pdf_report(report, target)
    assert exc.value.code == "PDF_GENERATION_FAILED"
    assert target.read_bytes() == b"ancien contenu"
    assert sorted(p.name for p in target.parent.iterdir()) == ["rapport.pdf"]


def test_pdf_long_errors(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    long_path = "/Invoice/" + "/".join(f"cac:Element{i}" for i in range(60))
    report["erreurs"] = [dict(report["erreurs"][0], chemin=long_path,
                              message="Message très long " + "é" * 3000, ligne=i) for i in range(80)]
    report["nb_erreurs"] = 80
    out = generate_pdf_report(report, tmp_path / "long.pdf")
    with fitz.open(str(out)) as doc:
        pages = doc.page_count
        last = doc[pages - 1].get_text()
    assert pages > 3
    assert f"Page {pages}" in last
    assert "Erreur 80" in _pdf_text(out)


def test_pdf_unicode_and_markup_are_escaped(tmp_path):
    report = copy.deepcopy(_report("cii", tmp_path))
    report["facture_id"] = "F<b>1</b>&amp;€ œ « » ’"
    report["erreurs"] = [{"code": "X", "regle": "X", "message": "<font size=40>injection</font> & <br/>",
                          "recommandation": "Vérifier l’élément « ram:Note »."}]
    text = _pdf_text(generate_pdf_report(report, tmp_path / "u.pdf"))
    assert "F<b>1</b>&amp;€ œ « » ’" in text
    assert "<font size=40>injection</font> & <br/>" in _normalise(text)
    assert "Vérifier l’élément « ram:Note »." in _normalise(text)


def test_pdf_no_business_recalculation(tmp_path, monkeypatch):
    report = _report("en_inv_rules", tmp_path)
    frozen = json.dumps(report, sort_keys=True, ensure_ascii=False)
    import pipeline.validator as validator
    import rules.dispatcher as dispatcher

    def forbidden(*_a, **_k):
        raise AssertionError("le PDF ne doit appeler aucun composant de validation")
    for module, name in ((validator, "validate_document"), (validator, "validate_xsd"),
                         (dispatcher, "dispatch_rules")):
        monkeypatch.setattr(module, name, forbidden)
    altered = copy.deepcopy(report)
    altered["statut"], altered["code_statut"] = "ACCEPTEE", 250  # incohérent volontairement
    text = _normalise(_pdf_text(generate_pdf_report(altered, tmp_path / "a.pdf")))
    assert "ACCEPTEE" in text and "250" in text  # restitution fidèle, aucun recalcul
    assert json.dumps(report, sort_keys=True, ensure_ascii=False) == frozen  # rapport non muté


def test_pdf_states_it_is_not_official(tmp_path):
    text = _normalise(_pdf_text(generate_pdf_report(_report("pep_cn", tmp_path), tmp_path / "o.pdf")))
    assert _normalise(NOT_OFFICIAL_NOTICE) in text
    assert "certifié" not in text.lower() and "rapport officiel" not in text.lower()


def test_pdf_is_deterministic(tmp_path):
    report = _report("pep_cn", tmp_path)
    a = generate_pdf_report(report, tmp_path / "a.pdf").read_bytes()
    b = generate_pdf_report(report, tmp_path / "b.pdf").read_bytes()
    assert a == b


@pytest.mark.parametrize("bad, code", [
    ("pas un rapport", "PDF_REPORT_INVALID"),
    ({"facture_id": "X"}, "PDF_REPORT_INCOMPLETE"),
    ({"facture_id": "X", "date_validation": "d", "statut": "s", "code_statut": 1, "erreurs": "x"},
     "PDF_REPORT_INVALID"),
])
def test_pdf_invalid_input_is_a_controlled_error(bad, code, tmp_path):
    with pytest.raises(PdfReportError) as exc:
        generate_pdf_report(bad, tmp_path / "x.pdf")
    assert exc.value.code == code
    assert not (tmp_path / "x.pdf").exists()


def test_pdf_renders_x1_x2_and_ai_fields_from_json_only(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    report["erreurs"][0].update({
        "categorie_xsd": "XSD_MISSING_REQUIRED_TAG", "zone_metier": "Totaux de la facture",
        "confiance_recommandation": "haute", "chemins_concernes": ["/Invoice/cac:LegalMonetaryTotal"],
        "details": [{"chemin": "/Invoice/cac:LegalMonetaryTotal", "ligne": 12, "colonne": None,
                     "message_detail": "détail", "balise_trouvee": None, "balise_attendue": "cbc:PayableAmount",
                     "categorie_xsd": "XSD_MISSING_REQUIRED_TAG", "zone_metier": "Totaux de la facture",
                     "confiance_recommandation": "haute"}],
        "extrait_xml": "<!-- Extrait indicatif, à adapter selon les données réelles de la facture. -->",
    })
    report.update({"corrections_proposees": [{"id": "c1", "type": "ADD_TAG", "confiance": "haute",
                                              "message": "Ajouter la balise", "extrait_xml": "<a/>",
                                              "note": "Extrait indicatif, à adapter selon les données réelles de la facture."}],
                   "corrections_appliquees": [], "xml_corrige_disponible": False,
                   "analyse_ia": {"available": False, "reason": "MODEL_MISSING"}})
    text = _normalise(_pdf_text(generate_pdf_report(report, tmp_path / "x.pdf")))
    for value in ("XSD_MISSING_REQUIRED_TAG", "Totaux de la facture", "haute", "cbc:PayableAmount",
                  "Extrait indicatif, à adapter selon les données réelles de la facture.", "ADD_TAG",
                  "MODEL_MISSING", "Correction assistée"):
        assert value in text, value


def test_pdf_text_stays_inside_the_printable_area(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    report["erreurs"][0]["extrait_xml"] = (
        "<!-- Extrait indicatif, à adapter selon les données réelles de la facture. -->\n<cac:LegalMonetaryTotal>\n"
        "  <!-- éléments précédents selon le schéma : " + ", ".join(f"cbc:Element{i}" for i in range(40)) + " -->\n"
        "</cac:LegalMonetaryTotal>")
    out = generate_pdf_report(report, tmp_path / "w.pdf")
    with fitz.open(str(out)) as doc:
        for page in doc:
            width = page.rect.width
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        assert span["bbox"][2] <= width - 30, span["text"][:40]
    assert "cbc:Element39" in _pdf_text(out)
