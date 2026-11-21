"""R24 — extraction des cinq features (Guide R24-G, §6.4, §6.6).

Les attendus sont relevés à la main dans le XML de chaque document (montants,
ventilations, lignes) ; les documents fabriqués le sont dans un dossier
temporaire à partir de fixtures du projet.
"""
from __future__ import annotations

import copy
import math
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

from ml.feature_extractor import (
    check_feature_gates,
    extract_document_features,
    extract_features,
    parse_for_features,
)
from ml.models import FEATURE_NAMES, FeatureExtractionError, FeatureRecord, feature_schema
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
PEPPOL = ROOT / "data" / "real_cases" / "peppol"
CN_FIX = ROOT / "tests" / "fixtures" / "creditnote_peppol"
CII_DIR = MANUAL / "CII_D16B_INVOICE" / "01_valides"
D = Decimal
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
      "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"}


def features(path, tmp_path, context=None):
    report = validate_document(str(path), output_dir=str(tmp_path / "json"), service_context=context).report
    return extract_document_features(str(path), report), report


def derive(tmp_path, source, name, edit):
    tree = etree.parse(str(source))
    edit(tree.getroot())
    out = tmp_path / name
    tree.write(str(out), xml_declaration=True, encoding="UTF-8")
    return out


# (document, contexte, total_ht, total_tva, taux_tva, nb_lignes, profil)
UBL_CASES = [
    (MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml", None,
     D("200.00"), D("40.00"), D("20"), 1, "EN16931_CORE_UBL_INVOICE"),
    (MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "01_valides" / "pep_valide_processus_01.xml", None,
     D("200.00"), D("40.00"), D("20"), 1, "PEPPOL_BIS_UBL_INVOICE"),
    # Service AIFE : le schéma F1BASE n'autorise aucune InvoiceLine (zéro ligne observé).
    (ROOT / "data" / "valid" / "ubl_valide_complet.xml", LEGACY_AIFE_BASE_INVOICE_SERVICE,
     D("1000.00"), D("200.00"), D("20"), 0, "AIFE_BASE_UBL_INVOICE"),
    # Deux ventilations 5000 à 25 % et 2000 à 15 % : base dominante 5000.
    (PEPPOL / "valid" / "Vat-category-S.xml", None, D("7000"), D("1550.00"), D("25"), 3, "PEPPOL_BIS_UBL_INVOICE"),
    # Exonération : zéro réellement observé, distinct d'une absence.
    (PEPPOL / "valid" / "vat-category-E.xml", None, D("1200.00"), D("0.00"), D("0"), 1, "PEPPOL_BIS_UBL_INVOICE"),
]


@pytest.mark.parametrize("path, context, ht, tva, rate, lines, profile", UBL_CASES, ids=[c[0].name for c in UBL_CASES])
def test_features_ubl(path, context, ht, tva, rate, lines, profile, tmp_path):
    record, report = features(path, tmp_path, context)
    assert record.values() == (ht, tva, rate, tva / ht, lines)
    assert record.profile_id == profile and record.syntax == "UBL" and record.document_type == "Invoice"


def test_features_cii(tmp_path):
    record, _ = features(CII_DIR / "cii_valide_reference.xml", tmp_path)
    assert record.values() == (D("200.00"), D("40.00"), D("20"), D("0.2"), 1)
    # Ventilations 95 à 20 % et 100 à 5,5 % : la base dominante (100) donne 5,5, ni le premier
    # taux ni le plus élevé.
    multi, _ = features(CII_DIR / "cii_donnees_multi_lignes_taux_remises_charges.xml", tmp_path)
    assert multi.values()[:3] == (D("195.00"), D("24.50"), D("5.5"))
    assert multi.nb_lignes == 3 and multi.syntax == "CII" and multi.profile_id == "CII_D16B_INVOICE"


def test_features_cii_permutations_are_stable(tmp_path):
    a, _ = features(CII_DIR / "cii_plusieurs_devises_ordre_a.xml", tmp_path)
    b, _ = features(MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_plusieurs_devises_ordre_a.xml", tmp_path)
    assert a.values() == b.values() == (D("200.00"), D("40.00"), D("20"), D("0.2"), 1)
    order_b = sorted(ROOT.glob("tests/**/cii_plusieurs_devises_ordre_b.xml"))
    assert order_b
    c, _ = features(order_b[0], tmp_path)
    assert c.values() == a.values()  # même document, montants permutés : mêmes features


def test_features_peppol_creditnote_single(tmp_path):
    path = CN_FIX / "cnp_donnees_multi_taux_remises_devises.xml"
    record, report = features(path, tmp_path)
    # Évalué par deux rulesets (EN 16931 et Peppol), il reste un seul document logique.
    assert report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"]
    assert isinstance(record, FeatureRecord) and record.document_type == "CreditNote"
    # 175 à 20 % et 50 exonérés : 20 ; TVA dans la devise de l'avoir (EUR), pas la TVA en USD.
    assert record.values() == (D("225.00"), D("35.00"), D("20"), D("35.00") / D("225.00"), 3)
    assert record.currency == "EUR"
    again, _ = features(path, tmp_path)
    assert again == record and again.source_document_sha256 == record.source_document_sha256


def test_multirate_dominant(tmp_path):
    source = PEPPOL / "valid" / "Vat-category-S.xml"

    def swap_subtotals(root):
        total = root.find("cac:TaxTotal", NS)
        subs = total.findall("cac:TaxSubtotal", NS)
        for s in subs:
            total.remove(s)
        for s in reversed(subs):
            total.append(s)
    permuted = derive(tmp_path, source, "permuted.xml", swap_subtotals)
    a, _ = features(source, tmp_path)
    b, _ = features(permuted, tmp_path)
    assert a.taux_tva == b.taux_tva == D("25")

    def tie(root):
        for taxable in root.findall("cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount", NS):
            taxable.text = "3500.00"
    tied = derive(tmp_path, source, "tie.xml", tie)
    record, _ = features(tied, tmp_path)
    assert record.taux_tva == D("25")  # égalité : taux le plus élevé


def test_multirate_rate_is_not_100_ratio(tmp_path):
    record, _ = features(PEPPOL / "valid" / "Vat-category-S.xml", tmp_path)
    assert record.taux_tva == D("25") and record.ratio_tva_ht * 100 != record.taux_tva
    single, _ = features(UBL_CASES[0][0], tmp_path)
    assert single.ratio_tva_ht * 100 == single.taux_tva  # vrai seulement pour un taux unique


def test_zero_ht_error(tmp_path):
    def zero(root):
        root.find("cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", NS).text = "0.00"
    doc = derive(tmp_path, UBL_CASES[0][0], "zero.xml", zero)
    report = validate_document(str(doc), output_dir=str(tmp_path / "json")).report
    with pytest.raises(FeatureExtractionError) as exc:
        extract_document_features(str(doc), report)
    assert exc.value.reason == "TOTAL_HT_ZERO"
    assert report["xsd_status"] == "PASSED"  # le résultat déterministe reste disponible


def test_missing_feature_error(tmp_path):
    def drop_tax(root):
        root.remove(root.find("cac:TaxTotal", NS))
    cases = {
        "TOTAL_TVA_ABSENT": derive(tmp_path, UBL_CASES[0][0], "notax.xml", drop_tax),
        "RATE_NOT_ESTABLISHED": PEPPOL / "valid" / "vat-category-O.xml",
        "TOTAL_HT_REPEATED": next(ROOT.glob("tests/**/cii_r18_sr480_total_hors_tva_deux_devises.xml")),
    }
    for reason, path in cases.items():
        report = validate_document(str(path), output_dir=str(tmp_path / "json")).report
        with pytest.raises(FeatureExtractionError) as exc:
            extract_document_features(str(path), report)
        assert exc.value.reason == reason, path.name


def test_signs_are_kept_as_written(tmp_path):
    record, _ = features(PEPPOL / "edge" / "base-negative-inv-correction.xml", tmp_path)
    assert record.values()[:3] == (D("-1325"), D("-331.25"), D("25.0"))
    assert record.ratio_tva_ht == D("0.25")


def test_rule_composition_does_not_change_features(tmp_path):
    path = CN_FIX / "cnp_donnees_multi_taux_remises_devises.xml"
    record, report = features(path, tmp_path)
    narrowed = dict(report, ruleset_used=["EN16931_CORE_CREDITNOTE"])
    assert extract_document_features(str(path), narrowed).values() == record.values()
    model = parse_for_features(str(path), "UBL", "CreditNote")
    direct = extract_features(model, {"container_format": "XML", "syntax": "UBL", "document_type": "CreditNote",
                                      "profile_id": "PEPPOL_BIS_UBL_CREDITNOTE",
                                      "source_document_sha256": record.source_document_sha256})
    assert direct.values() == record.values()


def test_feature_order_types_and_no_hidden_sixth_feature(tmp_path):
    assert FEATURE_NAMES == ("total_ht", "total_tva", "taux_tva", "ratio_tva_ht", "nb_lignes")
    assert feature_schema()["features"] == list(FEATURE_NAMES)
    record, _ = features(UBL_CASES[0][0], tmp_path)
    vector = record.to_vector()
    assert len(vector) == 5 and all(isinstance(v, float) and math.isfinite(v) for v in vector)
    assert vector == (200.0, 40.0, 20.0, 0.2, 1.0)
    assert all(isinstance(v, Decimal) for v in record.values()[:4]) and type(record.nb_lignes) is int
    # Provenance et métadonnées hors du vecteur.
    assert record.currency == "EUR" and record.profile_id not in vector


def test_extraction_gates_follow_the_pipeline(tmp_path):
    xsd_fail = MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "04_xml_xsd" / "pep_structure_une_erreur.xml"
    unknown = ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"
    for path, reason in ((xsd_fail, "XSD_NOT_PASSED"), (unknown, "XSD_NOT_PASSED")):
        report = validate_document(str(path), output_dir=str(tmp_path / "json")).report
        with pytest.raises(FeatureExtractionError) as exc:
            extract_document_features(str(path), report)
        assert exc.value.reason == reason
    with pytest.raises(FeatureExtractionError) as exc:
        check_feature_gates({"xsd_status": "PASSED", "processing_status": "TECHNICAL_FAILURE",
                             "validation_level": "XSD_ONLY", "profile_id": "EN16931_CORE_UBL_INVOICE"})
    assert exc.value.reason == "PIPELINE_NOT_COMPLETED"


def test_unsupported_model_and_bad_provenance_are_refused():
    with pytest.raises(FeatureExtractionError) as exc:
        extract_features(object(), {"container_format": "XML", "syntax": "UBL", "document_type": "Invoice",
                                    "source_document_sha256": "a" * 64})
    assert exc.value.reason == "MODEL_UNSUPPORTED"
    with pytest.raises(FeatureExtractionError) as exc:
        extract_features(object(), {"syntax": "UBL"})
    assert exc.value.reason == "PROVENANCE_INCOMPLETE"


def test_three_flows_present(tmp_path):
    flows = set()
    for path, context, *_rest in UBL_CASES[:1]:
        flows.add((features(path, tmp_path, context)[0].syntax, "Invoice"))
    flows.add(("UBL", features(CN_FIX / "cnp_valide_billing_01.xml", tmp_path)[0].document_type))
    flows.add(("CII", features(CII_DIR / "cii_valide_reference.xml", tmp_path)[0].document_type))
    assert flows == {("UBL", "Invoice"), ("UBL", "CreditNote"), ("CII", "Invoice")}


def test_features_en16931_creditnote(tmp_path):
    record, report = features(MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "01_valides" / "cn_en16931_valide.xml", tmp_path)
    assert report["profile_id"] == "EN16931_CORE_UBL_CREDITNOTE"
    assert record.values() == (D("200.00"), D("40.00"), D("20"), D("0.2"), 1)
    assert record.document_type == "CreditNote" and record.currency == "EUR"


def test_ubl_controlled_refusals(tmp_path):
    source = UBL_CASES[0][0]

    def currency(root):
        root.find("cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", NS).set("currencyID", "USD")

    def repeated(root):
        total = root.find("cac:TaxTotal", NS)
        twin = copy.deepcopy(total)
        for sub in twin.findall("cac:TaxSubtotal", NS):
            twin.remove(sub)
        total.addnext(twin)

    def no_breakdown(root):
        total = root.find("cac:TaxTotal", NS)
        for sub in total.findall("cac:TaxSubtotal", NS):
            total.remove(sub)

    def mixed_signs(root):
        total = root.find("cac:TaxTotal", NS)
        sub = total.find("cac:TaxSubtotal", NS)
        twin = copy.deepcopy(sub)
        twin.find("cbc:TaxableAmount", NS).text = "-50.00"
        twin.find("cac:TaxCategory/cbc:Percent", NS).text = "10"
        sub.addnext(twin)

    cases = {"CURRENCY_MISMATCH": currency, "TOTAL_TVA_REPEATED": repeated,
             "RATE_BREAKDOWN_ABSENT": no_breakdown, "RATE_BREAKDOWN_SIGNS_MIXED": mixed_signs}
    for reason, edit in cases.items():
        doc = derive(tmp_path, source, f"{reason}.xml", edit)
        report = validate_document(str(doc), output_dir=str(tmp_path / "json")).report
        assert report["xsd_status"] == "PASSED", reason
        assert report["processing_status"] == "COMPLETED", reason  # chaque cas est réellement exercé
        with pytest.raises(FeatureExtractionError) as exc:
            extract_document_features(str(doc), report)
        assert exc.value.reason == reason


def test_document_not_fully_processed_is_never_extracted(tmp_path):
    path = MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "05_profils_versions" / "cn_en16931_ubl_2_0.xml"
    report = validate_document(str(path), output_dir=str(tmp_path / "json")).report
    assert report["xsd_status"] == "PASSED" and report["processing_status"] == "UNSUPPORTED_PROFILE"
    with pytest.raises(FeatureExtractionError) as exc:
        extract_document_features(str(path), report)
    assert exc.value.reason == "PIPELINE_NOT_COMPLETED"


def test_non_finite_values_never_reach_the_model():
    for bad in (Decimal("NaN"), Decimal("Infinity")):
        record = FeatureRecord(bad, D("1"), D("20"), D("0.2"), 1, "XML", "UBL", "Invoice", None, "a" * 64, "EUR")
        with pytest.raises(FeatureExtractionError) as exc:
            record.to_vector()
        assert exc.value.reason == "FEATURE_NOT_FINITE"
    with pytest.raises(TypeError):
        FeatureRecord(1.0, D("1"), D("20"), D("0.2"), 1, "XML", "UBL", "Invoice", None, "a" * 64)
