"""X1 — contrat de présentation (affichage compact, détails consultables, confiance
conditionnelle, cartes existantes intactes). Les interactions React réelles sont
couvertes à R32 ; le secours Streamlit historique reste inchangé avec les réglages
par défaut."""
from __future__ import annotations

from pathlib import Path

from lxml import etree

import a10_prototype
from config.settings import DEFAULT_SETTINGS, Settings
from pipeline.validator import validate_document
from pipeline.xsd_advanced import CASCADE_KEY, presentation_cards

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
ALL_ON = Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True, xsd_details_enabled=True,
                  xsd_confidence_visible=True, xsd_xml_snippet_enabled=True, xsd_priority_enabled=True,
                  xsd_cascade_enabled=True)


def _lines_without_amounts(tmp_path):
    for path in sorted((MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides").glob("*.xml")):
        tree = etree.parse(str(path))
        lines = tree.getroot().findall("cac:InvoiceLine", NS)
        if len(lines) >= 3:
            for line in lines:
                node = line.find("cbc:LineExtensionAmount", NS)
                node.getparent().remove(node)
            tree.getroot().remove(tree.getroot().find("cbc:IssueDate", NS))
            out = tmp_path / "x1_ui.xml"
            tree.write(str(out), xml_declaration=True, encoding="UTF-8")
            return out
    raise AssertionError("fixture à trois lignes introuvable")


def _report(path, tmp_path, settings):
    return validate_document(str(path), output_dir=str(tmp_path / "json"), settings=settings).report


def test_ui_cards_are_compact_and_details_consultable(tmp_path):
    path = _lines_without_amounts(tmp_path)
    plain = _report(path, tmp_path, Settings(xsd_advanced_enabled=True))
    rich = _report(path, tmp_path, ALL_ON)
    cards = presentation_cards(rich)
    assert cards[0]["code"] == CASCADE_KEY  # cascade signalée en tête, sans masquer les cartes
    error_cards = [c for c in cards if c["code"] == "IRR_SYNTAX"]
    assert len(error_cards) < len([e for e in plain["erreurs"] if e["code"] == "IRR_SYNTAX"])
    assert sum(c.get("nb_details", 0) for c in error_cards) == len(
        [e for e in plain["erreurs"] if e["code"] == "IRR_SYNTAX"])
    for card in error_cards:
        assert card["confiance"] in ("haute", "moyenne", "faible", "fallback")
        assert card["titre"] and card["message"]


def test_ui_confidence_is_conditional(tmp_path):
    path = _lines_without_amounts(tmp_path)
    without = presentation_cards(_report(path, tmp_path, Settings(xsd_advanced_enabled=True)))
    assert all("confiance" not in c for c in without)


def test_ui_existing_cards_are_unchanged_with_defaults(tmp_path):
    path = sorted((MANUAL / "EN16931_CORE_UBL_INVOICE" / "03_multi_erreurs").glob("*.xml"))[0]
    report = _report(path, tmp_path, DEFAULT_SETTINGS)
    cards = presentation_cards(report)
    assert [c["code"] for c in cards] == [e["code"] for e in report["erreurs"]]
    assert all(set(c) == {"code", "titre", "message", "recommandation", "occurrences"} for c in cards)
    # Le secours Streamlit lit le même rapport : aucune clé X1 à afficher par défaut.
    cleaned = a10_prototype.clean_rapport_for_display(report)
    assert CASCADE_KEY not in cleaned
    assert all("details" not in e and "categorie_xsd" not in e for e in cleaned["erreurs"])
