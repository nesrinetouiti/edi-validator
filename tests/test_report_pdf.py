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


# --- Correctif visuel (feature/pdf-report-visual-improvements) -------------------------------

MM = 72 / 25.4
NAVY_INT = 0x1F3864


def _spans(page):
    return [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", [])
            for s in line["spans"] if s["text"].strip()]


def _synthesis(text: str) -> str:
    return text.split("Synthèse", 1)[1].split("Identification du document", 1)[0]


def test_pdf_synthesis_distinguishes_no_violation_from_no_rule_evaluated(tmp_path):
    valid = _normalise(_pdf_text(generate_pdf_report(_report("cii", tmp_path), tmp_path / "v.pdf")))
    failed = _normalise(_pdf_text(generate_pdf_report(_report("xsd_fail", tmp_path), tmp_path / "f.pdf")))
    unknown = _normalise(_pdf_text(generate_pdf_report(_report("unknown", tmp_path), tmp_path / "u.pdf")))
    assert "aucune violation détectée sur les règles évaluées" in _synthesis(valid)
    assert "Aucune règle métier évaluée" not in _synthesis(valid)
    assert "Aucune règle métier évaluée : le contrôle de structure (XSD) a échoué" in _synthesis(failed)
    assert "aucune violation" not in _synthesis(failed).lower()
    assert "Aucune règle métier évaluée : le traitement s'est arrêté avant les règles métier." in _synthesis(unknown)
    assert "aucune violation" not in _synthesis(unknown).lower()


def test_pdf_codes_keep_their_value_next_to_a_readable_label(tmp_path):
    report = _report("xsd_fail", tmp_path)
    text = _normalise(_pdf_text(generate_pdf_report(report, tmp_path / "l.pdf")))
    assert f"Rejetée (REJETEE) — code {report['code_statut']}" in text
    assert "Non conforme (NON_COMPLIANT)" in text
    assert "Échec (FAILED)" in text
    assert "Structure (XSD) (XSD_ONLY)" in text
    assert "Erreur de structure (XSD) (IRR_SYNTAX)" in text


@pytest.mark.parametrize("name, expected", [("cii", report_pdf.STATE_OK), ("xsd_fail", report_pdf.STATE_KO),
                                            ("unknown", report_pdf.STATE_NEUTRAL)])
def test_pdf_verdict_colour_always_comes_with_its_label(name, expected, tmp_path):
    report = _report(name, tmp_path)
    with fitz.open(str(generate_pdf_report(report, tmp_path / "c.pdf"))) as doc:
        verdict = [s for s in _spans(doc[0]) if s["text"].startswith(report_pdf.STATUS_LABELS[report["statut"]])]
    assert verdict and f"({report['statut']})" in verdict[0]["text"]
    assert verdict[0]["color"] & 0xFFFFFF == int(expected.hexval(), 16)


def test_pdf_every_page_has_header_and_numbered_footer(tmp_path):
    report = copy.deepcopy(_report("en_inv_rules", tmp_path))
    report["erreurs"] = report["erreurs"] * 6
    with fitz.open(str(generate_pdf_report(report, tmp_path / "h.pdf"))) as doc:
        total = doc.page_count
        assert total > 2
        for number, page in enumerate(doc, start=1):
            text = page.get_text()
            assert "EDI Validator" in text and "Rapport de validation EDI" in text
            assert "Document non officiel" in text
            assert f"Page {number} / {total}" in text


def _layout_report(tmp_path, errors: int, filler: int):
    report = copy.deepcopy(_report("en_inv_rules", tmp_path))
    base = report["erreurs"][0]
    report["erreurs"] = [dict(base, message=base["message"] + " Détail." * (filler * (i % 3)))
                         for i in range(errors)]
    return report


@pytest.mark.parametrize("errors, filler", [(1, 0), (2, 9), (3, 25), (4, 4), (5, 40), (7, 15)])
def test_pdf_no_heading_left_alone_at_the_bottom_of_a_page(errors, filler, tmp_path):
    out = generate_pdf_report(_layout_report(tmp_path, errors, filler), tmp_path / "o.pdf")
    with fitz.open(str(out)) as doc:
        for number, page in enumerate(doc, start=1):
            body = [s for s in _spans(page) if 25 * MM < s["bbox"][1] < page.rect.height - 15 * MM]
            if number == doc.page_count or not body:
                continue
            bottom = max(s["bbox"][3] for s in body)
            last = [s for s in body if abs(s["bbox"][3] - bottom) < 1]
            assert not all(s["color"] & 0xFFFFFF == NAVY_INT and s["size"] >= 9.4 and "Bold" in s["font"] for s in last), \
                (number, [s["text"] for s in last])


def test_pdf_content_is_aligned_on_the_18_mm_margins(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    report["erreurs"][0]["chemin"] = "/Invoice/" + "/".join(f"cac:BlocImbrique{i}" for i in range(25))
    report["erreurs"][0]["message"] = "Message " + "accentué, « répété » ; " * 60
    with fitz.open(str(generate_pdf_report(report, tmp_path / "m.pdf"))) as doc:
        for page in doc:
            width = page.rect.width
            for span in _spans(page):
                assert span["bbox"][0] >= 18 * MM - 0.5, span["text"][:40]
                assert span["bbox"][2] <= width - 18 * MM + 0.5, span["text"][:40]
            drawings = [d["rect"] for d in page.get_drawings() if d["rect"].width > 100]
            assert drawings
            assert all(r.x0 >= 18 * MM - 0.5 and r.x1 <= width - 18 * MM + 0.5 for r in drawings)


def test_pdf_long_xml_path_wraps_at_separators_without_altering_it(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    path = "/Invoice/" + "/".join(f"cac:BlocImbrique{i}" for i in range(18))
    report["erreurs"] = [dict(report["erreurs"][0], chemin=path, details=None)]
    with fitz.open(str(generate_pdf_report(report, tmp_path / "p.pdf"))) as doc:
        lines = [line for page in doc for line in page.get_text().splitlines() if "BlocImbrique" in line]
    assert len(lines) > 1
    assert all(line.startswith("/") for line in lines)
    assert "".join(line.strip() for line in lines) == path


def test_pdf_long_xml_snippet_continues_on_next_page_with_indentation(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    body = "\n".join(f"    <cbc:Note>ligne {i} é</cbc:Note>" for i in range(160))
    report["erreurs"][0]["extrait_xml"] = f"<cac:Bloc>\n{body}\n</cac:Bloc>"
    with fitz.open(str(generate_pdf_report(report, tmp_path / "s.pdf"))) as doc:
        spans = [s for page in doc for s in _spans(page) if "cbc:Note" in s["text"] or "cac:Bloc" in s["text"]]
        pages = {page.number for page in doc for s in _spans(page) if "cbc:Note" in s["text"]}
    joined = " ".join(s["text"] for s in spans)
    assert all(f"ligne {i} é" in joined for i in range(160))
    assert len(pages) >= 2
    outer = next(s for s in spans if s["text"].strip() == "<cac:Bloc>")
    inner = next(s for s in spans if "ligne 0 é" in s["text"])
    indent = len(inner["text"]) - len(inner["text"].lstrip(" \xa0"))
    assert indent == 4 and not outer["text"][0].isspace()


def test_pdf_split_table_repeats_its_header_row(tmp_path):
    report = copy.deepcopy(_report("cii", tmp_path))
    scope = report["portee_validation"]
    scope["detail_non_evaluees"] = [dict(scope["detail_non_evaluees"][0], regle=f"BR-X-{i:03d}") for i in range(120)]
    out = generate_pdf_report(report, tmp_path / "t.pdf")
    with fitz.open(str(out)) as doc:
        pages_with_rules = [page.get_text() for page in doc if "BR-X-" in page.get_text()]
    assert len(pages_with_rules) >= 2
    for text in pages_with_rules:
        assert "Règle" in text and "Statut" in text and "Explication" in text
    full = _pdf_text(out)
    assert all(f"BR-X-{i:03d}" in full for i in range(120))


def _orphan_headings(path: Path) -> list:
    found = []
    with fitz.open(str(path)) as doc:
        for number, page in enumerate(doc, start=1):
            body = [s for s in _spans(page) if 25 * MM < s["bbox"][1] < page.rect.height - 15 * MM]
            if number == doc.page_count or not body:
                continue
            bottom = max(s["bbox"][3] for s in body)
            last = [s for s in body if abs(s["bbox"][3] - bottom) < 1]
            if all(s["color"] & 0xFFFFFF == NAVY_INT and s["size"] >= 9.4 and "Bold" in s["font"] for s in last):
                found.append((number, " ".join(s["text"] for s in last)))
    return found


def test_pdf_headings_are_never_orphaned_whatever_the_preceding_length(tmp_path):
    # Le texte de portée (avant « Exigences non évaluées » et « Erreurs ») est allongé pas à pas :
    # chaque titre passe ainsi par toutes les positions possibles en bas de page.
    report = copy.deepcopy(_report("en_inv_rules", tmp_path))
    report["erreurs"] = report["erreurs"][:2]
    mention = report["portee_validation"]["mention"]
    orphans = []
    for step in range(0, 64, 2):
        report["portee_validation"]["mention"] = mention + " Phrase de décalage de la mise en page." * step
        out = generate_pdf_report(report, tmp_path / f"d{step}.pdf")
        orphans += [(step, *o) for o in _orphan_headings(out)]
    assert orphans == []


def test_pdf_errors_section_has_its_heading(tmp_path):
    with fitz.open(str(generate_pdf_report(_report("en_inv_rules", tmp_path), tmp_path / "e.pdf"))) as doc:
        headings = [s["text"] for page in doc for s in _spans(page)
                    if s["color"] & 0xFFFFFF == NAVY_INT and s["size"] >= 11.5]
    assert "Erreurs" in headings


def test_pdf_tag_names_are_not_cut_in_the_occurrence_table(tmp_path):
    report = copy.deepcopy(_report("xsd_fail", tmp_path))
    tags = ("cbc:InvoiceTypeCode", "cbc:IssueDate", "cbc:PayableAmount", "cac:AccountingSupplierParty")
    report["erreurs"] = [dict(report["erreurs"][0], details=[
        {"chemin": "/Invoice", "ligne": 9, "colonne": None, "message_detail": "détail",
         "balise_trouvee": found, "balise_attendue": expected}
        for found, expected in zip(tags, reversed(tags))])]
    with fitz.open(str(generate_pdf_report(report, tmp_path / "b.pdf"))) as doc:
        lines = [line.strip() for page in doc for line in page.get_text().splitlines()]
    # Un nom de balise coupé laisse un préfixe strict en fin de ligne (ex. « cbc:Pay »).
    for tag in tags:
        cut = [line for line in lines if line.split() and line.split()[-1] != tag
               and len(line.split()[-1]) > 4 and tag.startswith(line.split()[-1])]
        assert cut == [], (tag, cut)
