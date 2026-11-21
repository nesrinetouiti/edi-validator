"""X1 — analyse XSD avancée : contrats unitaires (Guide X1-G, liste fermée).

Les erreurs XSD sont produites par le validateur réel sur des documents dérivés,
dans un dossier temporaire, de fixtures du projet ; les attendus sont écrits à la
main d'après la modification apportée au document.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree

import pipeline.xsd_validator as xv
from config.settings import ConfigurationError, DEFAULT_SETTINGS, Settings, X1_SUB_FLAGS, load_settings
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document
from pipeline.xsd_advanced import (
    CASCADE_KEY,
    CASCADE_MESSAGE,
    CONFIDENCE_VALUES,
    DETAIL_KEYS,
    PUBLIC_CATEGORIES,
    SNIPPET_NOTE,
    SNIPPET_PLACEHOLDER,
    X1_ENTRY_FIELDS,
    X1Context,
    XsdAdvancedCategory,
    XsdErrorDetail,
    consolidation_key,
    enrich_xsd_entries,
    priority_rank,
    public_zone,
)

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
EN_INV = MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml"
EN_INV_LINES = MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides"
EN_CN = MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "01_valides" / "cn_en16931_valide.xml"
CII = MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_valide_reference.xml"
AIFE_LINES = ROOT / "data" / "a10_tests" / "valid" / "ubl_valid_04_invoice_lines (2).xml"
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}

ALL_ON = Settings(xsd_advanced_enabled=True, xsd_consolidation_enabled=True, xsd_details_enabled=True,
                  xsd_confidence_visible=True, xsd_xml_snippet_enabled=True, xsd_priority_enabled=True,
                  xsd_cascade_enabled=True)
MASTER_ONLY = Settings(xsd_advanced_enabled=True)


def _multi_line_source() -> Path:
    """Facture EN 16931 du projet ayant au moins trois lignes."""
    for path in sorted(EN_INV_LINES.glob("*.xml")):
        if len(etree.parse(str(path)).getroot().findall("cac:InvoiceLine", NS)) >= 3:
            return path
    raise AssertionError("aucune facture EN 16931 à trois lignes dans la zone manuelle")


def _derive(tmp_path, source, name, edit):
    tree = etree.parse(str(source))
    edit(tree.getroot())
    path = tmp_path / name
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    return path


def _drop_line_amounts(root):
    for line in root.findall("cac:InvoiceLine", NS):
        node = line.find("cbc:LineExtensionAmount", NS)
        node.getparent().remove(node)


def _drop(xpath):
    def edit(root):
        node = root.find(xpath, NS)
        node.getparent().remove(node)
    return edit


def _cascade_edit(root):
    _drop("cbc:IssueDate")(root)
    _drop("cac:LegalMonetaryTotal/cbc:PayableAmount")(root)
    _drop_line_amounts(root)


def _run(path, tmp_path, settings=DEFAULT_SETTINGS, context=None):
    return validate_document(str(path), output_dir=str(tmp_path / "json"), settings=settings,
                             service_context=context).report


def _xsd_entries(report):
    return [e for e in report["erreurs"] if e["code"] == "IRR_SYNTAX"]


# ---------------------------------------------------------------------------

def test_xsd_expected_found_advanced_patterns():
    """Extraction prudente sur les formes de messages xmlschema : guillemets simples
    et doubles, `{namespace}Tag`, `message` et `reason` ; ambiguïté → None."""
    cbc = NS["cbc"]
    cases = [
        (SimpleNamespace(message="'cbc:Note' is not an element of the element list", reason=None), ("cbc:Note", None)),
        (SimpleNamespace(message='"cbc:Note" is not an element of the element list', reason=None), ("cbc:Note", None)),
        (SimpleNamespace(message=None, reason=f"'{{{cbc}}}Note' is not an element of the element list"), ("cbc:Note", None)),
        (SimpleNamespace(message="value doesn't match: minOccurs='1' 'cbc:ID' is not valid", reason=None), (None, "cbc:ID")),
        (SimpleNamespace(message="'cbc:Note' is not an element of the element list",
                         reason="'cbc:ID' is not an element of the element list"), (None, None)),
        (SimpleNamespace(message="erreur sans balise", reason=None), (None, None)),
    ]
    for err, expected in cases:
        assert xv._extract_xsd_tags(err) == expected, err


def test_xsd_attribute_error_classification(tmp_path):
    def remove_currency(root):
        node = root.find("cac:LegalMonetaryTotal/cbc:PayableAmount", NS)
        del node.attrib["currencyID"]
    doc = _derive(tmp_path, EN_INV, "attr.xml", remove_currency)
    result = xv.validate_xsd(str(doc), str(ROOT / "schemas" / "oasis_ubl_2_1" / "maindoc" / "UBL-Invoice-2.1.xsd"))
    (error,) = result.errors
    assert error.categorie_xsd == "XSD_ATTRIBUTE_ERROR"
    assert error.explication_xsd == "Attribut obligatoire absent : currencyID."
    report = _run(doc, tmp_path, ALL_ON)
    (entry,) = _xsd_entries(report)
    assert entry["categorie_xsd"] == "XSD_ATTRIBUTE_ERROR"
    assert entry["details"][0]["message_detail"] == "Attribut obligatoire absent : currencyID."
    legacy = _run(doc, tmp_path)
    assert legacy["erreurs"][0]["recommandation"] == entry["recommandation"]
    assert legacy["erreurs"][0]["message"] == entry["message"]


def test_xsd_consolidation_by_zone(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "lines.xml", _drop_line_amounts)
    raw = _xsd_entries(_run(doc, tmp_path, MASTER_ONLY))
    assert len(raw) >= 3 and all(e["zone_metier"] == "Ligne de facture" for e in raw)
    consolidated = _xsd_entries(_run(doc, tmp_path, Settings(xsd_advanced_enabled=True,
                                                              xsd_consolidation_enabled=True)))
    assert len(consolidated) == 1
    (entry,) = consolidated
    assert entry["chemins_concernes"] == [e["chemin"] for e in raw]
    assert entry["zone_metier"] == "Ligne de facture"


def test_xsd_consolidation_keeps_occurrences(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "lines.xml", _drop_line_amounts)
    raw = _xsd_entries(_run(doc, tmp_path, MASTER_ONLY))
    (entry,) = _xsd_entries(_run(doc, tmp_path, ALL_ON))
    assert entry["occurrences"] == sum(e["occurrences"] for e in raw)


def test_xsd_consolidation_keeps_details(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "lines.xml", _drop_line_amounts)
    raw = _xsd_entries(_run(doc, tmp_path, MASTER_ONLY))
    (entry,) = _xsd_entries(_run(doc, tmp_path, ALL_ON))
    assert [d["chemin"] for d in entry["details"]] == [e["chemin"] for e in raw]
    assert [d["ligne"] for d in entry["details"]] == [e["ligne"] for e in raw]
    assert all(list(d) == list(DETAIL_KEYS) for d in entry["details"])


def test_xsd_confidence_exposed_when_enabled(tmp_path):
    doc = _derive(tmp_path, EN_INV, "payable.xml", _drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    (off,) = _xsd_entries(_run(doc, tmp_path, MASTER_ONLY))
    assert "confiance_recommandation" not in off
    (on,) = _xsd_entries(_run(doc, tmp_path, Settings(xsd_advanced_enabled=True, xsd_confidence_visible=True)))
    assert on["confiance_recommandation"] == "haute"
    assert on["confiance_recommandation"] in CONFIDENCE_VALUES


def test_xsd_priority_sorting(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "cascade.xml", _cascade_edit)
    settings = Settings(xsd_advanced_enabled=True, xsd_priority_enabled=True)
    entries = _xsd_entries(_run(doc, tmp_path, settings))
    ranks = [priority_rank(e) for e in entries]
    assert ranks == sorted(ranks)
    assert entries[0]["chemin"] == "/Invoice"


def test_xsd_cascade_message(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "cascade.xml", _cascade_edit)
    report = _run(doc, tmp_path, Settings(xsd_advanced_enabled=True, xsd_cascade_enabled=True))
    cascade = report[CASCADE_KEY]
    assert cascade["message"] == CASCADE_MESSAGE == (
        "La structure générale de la facture semble invalide. Plusieurs erreurs secondaires peuvent être "
        "causées par une section principale absente ou mal positionnée. Corriger d’abord l’erreur la plus "
        "haute dans la structure XML.")
    assert cascade["chemin_racine"] == "/Invoice" and cascade["erreurs_secondaires"] >= 2
    # Détails secondaires ni masqués ni fusionnés par la cascade.
    plain = _run(doc, tmp_path, MASTER_ONLY)
    assert len(_xsd_entries(report)) == len(_xsd_entries(plain))
    # Une seule erreur secondaire : pas de cascade.
    single = _derive(tmp_path, EN_INV, "single.xml", lambda r: (_drop("cbc:IssueDate")(r),
                                                                 _drop("cac:LegalMonetaryTotal/cbc:PayableAmount")(r)))
    assert CASCADE_KEY not in _run(single, tmp_path, Settings(xsd_advanced_enabled=True, xsd_cascade_enabled=True))
    # Jamais pour un avoir (message propre à la facture).
    cn = _derive(tmp_path, EN_CN, "cn.xml", lambda r: (_drop("cbc:IssueDate")(r),
                                                       _drop("cac:LegalMonetaryTotal/cbc:PayableAmount")(r)))
    assert CASCADE_KEY not in _run(cn, tmp_path, ALL_ON)


def test_xsd_xml_snippet_only_when_reliable(tmp_path):
    doc = _derive(tmp_path, EN_INV, "payable.xml", _drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    (entry,) = _xsd_entries(_run(doc, tmp_path, Settings(xsd_advanced_enabled=True, xsd_xml_snippet_enabled=True)))
    snippet = entry["extrait_xml"]
    assert snippet.startswith(f"<!-- {SNIPPET_NOTE} -->")
    assert SNIPPET_NOTE == "Extrait indicatif, à adapter selon les données réelles de la facture."
    assert f'<cbc:PayableAmount currencyID="{SNIPPET_PLACEHOLDER}">{SNIPPET_PLACEHOLDER}</cbc:PayableAmount>' in snippet
    assert "cbc:PayableRoundingAmount" in snippet  # ordre lu dans le schéma exécuté
    wrapped = snippet.replace("<cac:LegalMonetaryTotal>", f'<cac:LegalMonetaryTotal xmlns:cac="{NS["cac"]}" '
                              f'xmlns:cbc="{NS["cbc"]}">', 1)
    etree.fromstring(wrapped.encode("utf-8"))  # extrait bien formé
    assert "<Invoice" not in snippet  # jamais un XML complet


def test_xsd_no_snippet_when_unreliable(tmp_path):
    settings = Settings(xsd_advanced_enabled=True, xsd_xml_snippet_enabled=True)
    # Avoir : la note obligatoire parle de facture, aucun extrait.
    cn = _derive(tmp_path, EN_CN, "cn.xml", _drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    assert all("extrait_xml" not in e for e in _xsd_entries(_run(cn, tmp_path, settings)))
    # Valeur invalide (pas de balise attendue) : aucun extrait.
    def bad_value(root):
        root.find("cac:LegalMonetaryTotal/cbc:PayableAmount", NS).text = "abc"
    value = _derive(tmp_path, EN_INV, "value.xml", bad_value)
    assert all("extrait_xml" not in e for e in _xsd_entries(_run(value, tmp_path, settings)))
    # Racine (XSD_ROOT_STRUCTURE) : suggestion seulement, aucun extrait.
    root = _derive(tmp_path, EN_INV, "root.xml", _drop("cbc:IssueDate"))
    assert all("extrait_xml" not in e for e in _xsd_entries(_run(root, tmp_path, settings)))
    # Schéma introuvable : aucun extrait, jamais d'ordre supposé.
    context = X1Context("EN16931_CORE_UBL_INVOICE", "Invoice", "UBL", "UBL-Invoice-2.1.xsd", xsd_path=None)
    error = SimpleNamespace(categorie_xsd="XSD_MISSING_REQUIRED_TAG", expected_tag="cbc:PayableAmount",
                            found_tag=None, path="/Invoice/cac:LegalMonetaryTotal", confiance_recommandation="haute")
    entries, _ = enrich_xsd_entries([({"code": "IRR_SYNTAX", "chemin": error.path, "message": "m"}, error)],
                                    context, settings)
    assert "extrait_xml" not in entries[0]


def test_xsd_advanced_master_flag_off_keeps_v3_core_contract(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "cascade.xml", _cascade_edit)
    for path, context in ((doc, None), (AIFE_LINES, LEGACY_AIFE_BASE_INVOICE_SERVICE),
                          (ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_05_xsd_balise_manquante.xml",
                           LEGACY_AIFE_BASE_INVOICE_SERVICE)):
        default = _run(path, tmp_path, None, context)
        explicit = _run(path, tmp_path, Settings(), context)
        for report in (default, explicit):
            assert CASCADE_KEY not in report
            for entry in report["erreurs"]:
                assert not set(entry) & set(X1_ENTRY_FIELDS)
        strip = lambda r: {k: v for k, v in r.items() if k not in ("date_validation", "_filepath")}
        assert strip(default) == strip(explicit)


def test_xsd_subflag_requires_master_flag(tmp_path):
    for flag in X1_SUB_FLAGS:
        with pytest.raises(ConfigurationError) as exc:
            Settings(**{flag: True})
        assert exc.value.code == "CONFIG_SUBFLAG_REQUIRES_MASTER" and exc.value.key == flag
        with pytest.raises(ConfigurationError):
            load_settings(overrides={flag: True})
    assert load_settings() == Settings() == DEFAULT_SETTINGS
    with pytest.raises(ConfigurationError) as exc:
        load_settings(overrides={"xsd_advanced_enabled": "true"})
    assert exc.value.code == "CONFIG_TYPE_INVALID"
    with pytest.raises(ConfigurationError) as exc:
        load_settings(overrides={"inconnu": True})
    assert exc.value.code == "CONFIG_KEY_UNKNOWN"
    bad = tmp_path / "bad.yaml"
    bad.write_text("xsd_advanced_enabled: [\n", encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc:
        load_settings(bad)
    assert exc.value.code == "CONFIG_FORMAT_INVALID"
    unsafe = tmp_path / "unsafe.yaml"
    unsafe.write_text("xsd_advanced_enabled: !!python/object/apply:os.system ['echo x']\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_settings(unsafe)


def _record(category="XSD_MISSING_REQUIRED_TAG", zone="Ligne de facture", expected="cbc:ID", found=None):
    error = SimpleNamespace(categorie_xsd=category, expected_tag=expected, found_tag=found)
    return {"error": error, "zone": zone}


def test_xsd_consolidation_does_not_merge_different_profiles():
    record = _record()
    keys = {consolidation_key(record, X1Context(p, "Invoice", "UBL", "UBL-Invoice-2.1.xsd"))
            for p in ("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "AIFE_BASE_UBL_INVOICE")}
    assert len(keys) == 3
    base = X1Context("EN16931_CORE_UBL_INVOICE", "Invoice", "UBL", "UBL-Invoice-2.1.xsd")
    other_type = X1Context("EN16931_CORE_UBL_INVOICE", "CreditNote", "UBL", "UBL-Invoice-2.1.xsd")
    other_xsd = X1Context("EN16931_CORE_UBL_INVOICE", "Invoice", "UBL", "F1BASE_UBL-invoice-2.1.xsd")
    assert len({consolidation_key(record, c) for c in (base, other_type, other_xsd)}) == 3


def test_xsd_consolidation_does_not_merge_incompatible_causes(tmp_path):
    context = X1Context("EN16931_CORE_UBL_INVOICE", "Invoice", "UBL", "UBL-Invoice-2.1.xsd")
    keys = {consolidation_key(_record(**kw), context) for kw in (
        {}, {"expected": "cbc:Note"}, {"category": "XSD_WRONG_ORDER", "found": "cac:Item"},
        {"zone": "TVA"})}
    assert len(keys) == 4
    assert consolidation_key(_record(zone=None), context) is None  # zone inconnue : jamais fusionnée
    def two_causes(root):
        _drop("cac:LegalMonetaryTotal/cbc:PayableAmount")(root)
        _drop("cac:TaxTotal/cbc:TaxAmount")(root)
    doc = _derive(tmp_path, EN_INV, "two.xml", two_causes)
    assert len(_xsd_entries(_run(doc, tmp_path, ALL_ON))) == len(_xsd_entries(_run(doc, tmp_path, MASTER_ONLY))) == 2


def test_xsd_details_keep_legacy_fields(tmp_path):
    doc = _derive(tmp_path, _multi_line_source(), "lines.xml", _drop_line_amounts)
    legacy_keys = {"niveau", "code", "regle", "chemin", "ligne", "colonne", "occurrences", "message", "recommandation"}
    for entry in _run(doc, tmp_path, ALL_ON)["erreurs"]:
        assert legacy_keys <= set(entry) and entry["code"] == entry["regle"] == "IRR_SYNTAX"
        assert entry["niveau"] == "SYNTAXIQUE XSD"


def test_xsd_category_mapping_is_backward_compatible(tmp_path):
    docs = [_derive(tmp_path, _multi_line_source(), "cascade.xml", _cascade_edit),
            _derive(tmp_path, EN_INV, "value.xml", lambda r: setattr(
                r.find("cac:LegalMonetaryTotal/cbc:PayableAmount", NS), "text", "abc"))]
    docs += sorted((MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "04_xml_xsd").glob("pep_structure_*.xml"))
    for doc in docs:
        legacy = _xsd_entries(_run(doc, tmp_path))
        enriched = _xsd_entries(_run(doc, tmp_path, MASTER_ONLY))
        assert len(legacy) == len(enriched)
        for a, b in zip(legacy, enriched):
            assert {k: b[k] for k in a} == a  # clés et valeurs legacy intactes
            assert b["categorie_xsd"] in PUBLIC_CATEGORIES


def test_xsd_priority_sort_is_stable():
    entries = [{"code": "IRR_SYNTAX", "chemin": "/Invoice/cac:TaxTotal", "n": i} for i in range(5)]
    entries.insert(2, {"code": "IRR_SYNTAX", "chemin": "/Invoice", "n": 99})
    ranked = sorted(entries, key=priority_rank)
    assert [e["n"] for e in ranked] == [99, 0, 1, 2, 3, 4]
    assert priority_rank({"chemin": "/Invoice/cac:InvoiceLine[2]"}) == 3
    assert priority_rank({"chemin": "/Invoice/cac:X", "categorie_xsd": "XSD_UNKNOWN"}) == 4


def test_xsd_snippet_never_invents_business_value(tmp_path):
    source = EN_INV
    doc = _derive(tmp_path, source, "payable.xml", _drop("cac:LegalMonetaryTotal/cbc:PayableAmount"))
    (entry,) = _xsd_entries(_run(doc, tmp_path, ALL_ON))
    snippet = entry["extrait_xml"]
    body = re.sub(r"<!--.*?-->", "", snippet, flags=re.S)
    assert not re.search(r"\d", body)  # aucun montant, aucune date
    texts = [t.strip() for t in re.findall(r">([^<]+)<", body) if t.strip()]
    assert texts == [SNIPPET_PLACEHOLDER]
    assert set(re.findall(r'="([^"]*)"', body)) == {SNIPPET_PLACEHOLDER}


def test_xsd_advanced_category_values_match_v3_1():
    assert tuple(c.value for c in XsdAdvancedCategory) == PUBLIC_CATEGORIES == (
        "XSD_MISSING_REQUIRED_TAG", "XSD_WRONG_ORDER", "XSD_UNEXPECTED_TAG", "XSD_INVALID_STRUCTURE",
        "XSD_ROOT_STRUCTURE", "XSD_ATTRIBUTE_ERROR", "XSD_UNKNOWN")
    assert {xv._XSD_MISSING_REQUIRED_TAG, xv._XSD_WRONG_ORDER, xv._XSD_UNEXPECTED_TAG, xv._XSD_INVALID_STRUCTURE,
            xv._XSD_ROOT_STRUCTURE, xv._XSD_ATTRIBUTE_ERROR, xv._XSD_UNKNOWN} == set(PUBLIC_CATEGORIES)


def test_xsd_public_category_never_uses_short_alias(tmp_path):
    seen = set()
    for folder in sorted(MANUAL.iterdir()):
        for path in sorted((folder / "04_xml_xsd").glob("*.xml")) if folder.is_dir() else []:
            for entry in _xsd_entries(_run(path, tmp_path, ALL_ON)):
                seen.add(entry["categorie_xsd"])
                for detail in entry.get("details", []):
                    seen.add(detail["categorie_xsd"])
    assert seen and seen <= set(PUBLIC_CATEGORIES)
    for short in ("MISSING_REQUIRED", "WRONG_ORDER", "UNEXPECTED_TAG", "INVALID_STRUCTURE"):
        assert short not in seen


def _detail(**overrides):
    values = dict(chemin="/Invoice", ligne=3, colonne=None, message_detail="m", balise_trouvee=None,
                  balise_attendue="cbc:ID", categorie_xsd="XSD_MISSING_REQUIRED_TAG", zone_metier=None,
                  confiance_recommandation="haute")
    values.update(overrides)
    return XsdErrorDetail(**values)


def test_xsd_error_detail_public_keys_exact():
    assert tuple(_detail().to_public_dict()) == DETAIL_KEYS == (
        "chemin", "ligne", "colonne", "message_detail", "balise_trouvee", "balise_attendue",
        "categorie_xsd", "zone_metier", "confiance_recommandation")


def test_xsd_error_detail_confidence_serialization():
    for value in ("haute", "moyenne", "faible", "fallback"):
        assert _detail(confiance_recommandation=value).to_public_dict()["confiance_recommandation"] == value
    for bad in ("HIGH", "high", "élevée", None):
        with pytest.raises(ValueError):
            _detail(confiance_recommandation=bad)
    with pytest.raises(ValueError):
        _detail(categorie_xsd="MISSING_REQUIRED")


def test_xsd_error_detail_keeps_nullable_positions():
    public = _detail(ligne=None, colonne=None).to_public_dict()
    assert public["ligne"] is None and public["colonne"] is None


def test_public_zone_table_is_closed_and_never_invoice_text_for_credit_notes():
    inv = X1Context("EN16931_CORE_UBL_INVOICE", "Invoice", "UBL", "x")
    cn = X1Context("EN16931_CORE_UBL_CREDITNOTE", "CreditNote", "UBL", "x")
    cii = X1Context("CII_D16B_INVOICE", "Invoice", "CII", "x")
    expected = {
        "/Invoice": "Structure générale",
        "/Invoice/cac:AccountingSupplierParty": "Bloc vendeur",
        "/Invoice/cac:AccountingCustomerParty": "Bloc acheteur",
        "/Invoice/cac:AccountingSupplierParty/cac:Party": "Partie",
        "/Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity": "Identité légale",
        "/Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme": "Informations fiscales",
        "/Invoice/cac:AccountingCustomerParty/cac:Party/cac:PostalAddress": "Adresse postale",
        "/Invoice/cac:TaxTotal/cac:TaxSubtotal": "TVA",
        "/Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount": "Totaux de la facture",
        "/Invoice/cac:InvoiceLine[2]": "Ligne de facture",
        "/Invoice/cac:AllowanceCharge": "Remise ou charge",
        "/Invoice/cac:Delivery": "Livraison",
        "/Invoice/cac:PaymentMeans": "Moyens de paiement",
        "/Invoice/cac:PaymentTerms": "Conditions de paiement",
        # Élément hors table : zone de l'ancêtre le plus proche présent dans la table.
        "/Invoice/cac:OrderReference": "Structure générale",
        "/Invoice/cac:AccountingSupplierParty/cac:Party/cbc:EndpointID": "Partie",
    }
    assert public_zone("not-a-path", inv) is None and public_zone("", inv) is None
    for path, zone in expected.items():
        assert public_zone(path, inv) == zone, path
    assert public_zone("/CreditNote", cn) is None
    assert public_zone("/CreditNote/cac:LegalMonetaryTotal", cn) is None
    assert public_zone("/CreditNote/cac:TaxTotal", cn) == "TVA"
    assert public_zone("/rsm:CrossIndustryInvoice", cii) is None


def test_xsd_confidence_degrades_without_reliable_context():
    """`haute` exige une zone connue ; `XSD_UNKNOWN` est toujours `fallback`."""
    from pipeline.xsd_advanced import public_confidence
    high = SimpleNamespace(categorie_xsd="XSD_MISSING_REQUIRED_TAG", confiance_recommandation="haute")
    assert public_confidence(high, "Totaux de la facture") == "haute"
    assert public_confidence(high, None) == "moyenne"
    unknown = SimpleNamespace(categorie_xsd="XSD_UNKNOWN", confiance_recommandation="faible")
    assert public_confidence(unknown, "TVA") == "fallback"
    odd = SimpleNamespace(categorie_xsd="XSD_WRONG_ORDER", confiance_recommandation=None)
    assert public_confidence(odd, "TVA") == "faible"
