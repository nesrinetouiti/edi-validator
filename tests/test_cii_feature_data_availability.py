# -*- coding: utf-8 -*-
"""Facture CII D16B — disponibilité des données nécessaires aux étapes ultérieures (R24/R25).

Ce fichier ne livre AUCUN extracteur et n'entraîne aucun modèle : il prouve, à travers le pipeline
réel (cible explicite CII_D16B_INVOICE, contrôle de structure, parser), que le modèle remis par le
parser conserve ce dont dépendront les cinq données contractuelles :

    total_ht      montant total hors TVA (BT-109)          ram:TaxBasisTotalAmount
    total_tva     montant total de TVA (BT-110)            ram:TaxTotalAmount exprimé dans la devise de la facture
    taux_tva      taux des ventilations de TVA (BT-119)    ram:ApplicableTradeTax/ram:RateApplicablePercent
    ratio_tva_ht  total_tva / total_ht                     seulement si ses deux opérandes sont établis et HT non nul
    nb_lignes     lignes de facture réelles                ram:IncludedSupplyChainTradeLineItem

Ce qui est vérifié : toutes les occurrences sont conservées, dans l'ordre du document, avec leur
devise déclarée, leur écriture, leur valeur décimale exacte et leur ligne ; aucune première
occurrence, aucun taux unique, aucune devise ne sont choisis ; une donnée absente ou ambiguë est
constatée comme telle (jamais remplacée par zéro) ; un document arrêté avant le parser (structure
invalide, profil non retenu) ne remet aucun modèle.

La fonction `_inputs` ci-dessous est une lecture de contrôle propre à ce test (préconditions de
chaque donnée) ; elle n'est pas le futur extracteur. Attendus écrits à la main d'après le contenu
des documents. Aucune fixture n'est ajoutée ni modifiée ; les deux documents fabriqués le sont dans
un dossier temporaire, à partir de la facture de référence.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

import pipeline.validator as validator
from models.cii_invoice import CiiInvoice
from parsers.cii_parser import NS, NS_RAM
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_CII_INVOICE
from pipeline.validator import validate_document
from profiles.resolution_context import ValidationTargetContext

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_cii_d16b"
SYN = FIX / "synthetique"
OFFICIAL = FIX / "officiel_cen"
TARGET = ValidationTargetContext(profile_id="CII_D16B_INVOICE")

ABSENT, REPEATED, NO_CURRENCY, ZERO_BASE = "ABSENT", "REPETE", "DEVISE_NON_ETABLIE", "HT_NUL"
D = Decimal


def _through_pipeline(monkeypatch, tmp_path, path, **kwargs):
    """Soumet `path` au pipeline réel et rend (rapport, modèles remis par le parser CII)."""
    models = []
    real = PARSER_BINDINGS[PARSER_ID_CII_INVOICE]

    def spy(*args, **inner):
        model = real(*args, **inner)
        models.append(model)
        return model

    bindings = dict(PARSER_BINDINGS)
    bindings[PARSER_ID_CII_INVOICE] = spy
    monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
    report = validate_document(str(path), output_dir=str(tmp_path), **kwargs).report
    return report, models


def _model(monkeypatch, tmp_path, path) -> CiiInvoice:
    report, models = _through_pipeline(monkeypatch, tmp_path, path, service_context=TARGET)
    assert report["xsd_status"] == "PASSED" and report["profile_id"] == "CII_D16B_INVOICE", path.name
    (model,) = models                                    # le parser est appelé une fois, et une seule
    assert isinstance(model, CiiInvoice)
    return model


def _occurrences(invoice: CiiInvoice, local_name: str):
    """Toutes les occurrences du total `local_name` dans les blocs de totaux de l'en-tête, dans l'ordre."""
    return [amount for block in invoice.header_monetary_summations for amount in block.occurrences(local_name)]


def _inputs(invoice: CiiInvoice) -> dict:
    """Lecture de contrôle : chaque donnée vaut sa valeur lorsque ses préconditions sont satisfaites, sinon le
    motif qui l'empêche. Rien n'est choisi : une donnée portée plusieurs fois n'est pas lue."""
    bases = _occurrences(invoice, "TaxBasisTotalAmount")
    total_ht = bases[0].value if len(bases) == 1 else (ABSENT if not bases else REPEATED)
    currencies = [code.raw_text for code in invoice.invoice_currency_codes]
    if len(currencies) != 1 or not currencies[0]:
        total_tva = NO_CURRENCY
    else:
        matching = [a for a in _occurrences(invoice, "TaxTotalAmount") if a.currency_id == currencies[0]]
        total_tva = matching[0].value if len(matching) == 1 else (ABSENT if not matching else REPEATED)
    rates = [(tuple(c.raw_text for c in tax.category_codes), tuple(r.value for r in tax.rate_applicable_percents))
             for tax in invoice.header_trade_taxes]
    if not isinstance(total_ht, Decimal) or not isinstance(total_tva, Decimal):
        ratio = (total_ht if not isinstance(total_ht, Decimal) else total_tva)
    elif total_ht == 0:
        ratio = ZERO_BASE
    else:
        ratio = total_tva / total_ht
    return {"total_ht": total_ht, "total_tva": total_tva, "taux_tva": rates, "ratio_tva_ht": ratio,
            "nb_lignes": len(invoice.line_items)}


# (document, total_ht, total_tva, taux par ventilation (catégories, taux), ratio, nombre de lignes)
S20 = (("S",), (D("20"),))
CASES = [
    # facture valide simple
    (SYN / "cii_valide_reference.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    # plusieurs taux : deux ventilations, aucune n'est choisie
    (SYN / "cii_donnees_multi_lignes_taux_remises_charges.xml", D("195.00"), D("24.50"),
     [S20, (("S",), (D("5.5"),))], D("24.50") / D("195.00"), 3),
    # total TTC, total des lignes et montant à payer répétés : le total hors TVA, lui, est unique
    (SYN / "cii_montants_repetes_ordre_a.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    (SYN / "cii_montants_repetes_ordre_b.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    # total hors TVA porté deux fois (deux devises) : non établi, donc pas de ratio
    (SYN / "cii_r18_sr480_total_hors_tva_deux_devises.xml", REPEATED, D("40.00"), [S20], REPEATED, 1),
    # total de TVA dans deux devises : celui de la devise de la facture, quel que soit l'ordre
    (SYN / "cii_plusieurs_devises_ordre_a.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    (SYN / "cii_plusieurs_devises_ordre_b.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    (OFFICIAL / "CII_example5.xml", D("4000"), D("675.00"),
     [(("S",), (D("25"),)), (("S",), (D("12"),))], D("675.00") / D("4000"), 3),
    # aucun bloc de totaux : données absentes, jamais remplacées par zéro
    (SYN / "cii_r18_gardes_sans_bloc_de_totaux.xml", ABSENT, ABSENT, [S20], ABSENT, 1),
    # code de devise vide : le total de TVA ne peut pas être rattaché à la devise de la facture
    (SYN / "cii_r18_br05_devise_vide.xml", D("200.00"), NO_CURRENCY, [S20], NO_CURRENCY, 1),
    # hors champ de la TVA : aucun total de TVA, ventilation sans taux, motif d'exonération conservé
    (OFFICIAL / "CII_example7.xml", D("3200"), ABSENT, [(("O",), ())], ABSENT, 2),
    # deux taux et une exonération dans le même document
    (OFFICIAL / "CII_example2.xml", D("1436.5"), D("365.28"),
     [(("S",), (D("25"),)), (("S",), (D("15"),)), (("E",), (D("0"),))], D("365.28") / D("1436.5"), 5),
    # montants négatifs et écritures décimales diverses : signe et valeur exacts
    (SYN / "cii_signes_et_ecritures_decimales.xml", D("-200.000"), D("-40.0"), [S20], D("0.2"), 1),
]


@pytest.mark.parametrize("path, total_ht, total_tva, rates, ratio, lines", CASES, ids=[c[0].name for c in CASES])
def test_model_from_the_real_pipeline_keeps_the_data_of_the_five_features(
        monkeypatch, tmp_path, path, total_ht, total_tva, rates, ratio, lines):
    invoice = _model(monkeypatch, tmp_path, path)
    assert _inputs(invoice) == {
        "total_ht": total_ht, "total_tva": total_tva, "taux_tva": rates, "ratio_tva_ht": ratio, "nb_lignes": lines}
    # Lignes réelles : autant que d'éléments de ligne du document, dans l'ordre, chacune avec son emplacement.
    nodes = etree.parse(str(path)).getroot().findall(".//{%s}IncludedSupplyChainTradeLineItem" % NS_RAM)
    assert [item.location.line for item in invoice.line_items] == [node.sourceline for node in nodes]
    assert [item.position for item in invoice.line_items] == list(range(1, len(nodes) + 1))


def test_every_occurrence_keeps_its_writing_currency_role_and_location(monkeypatch, tmp_path):
    """Provenance : écriture d'origine, valeur exacte, devise déclarée (jamais supposée), ligne du document."""
    invoice = _model(monkeypatch, tmp_path, SYN / "cii_valide_reference.xml")
    (base,) = _occurrences(invoice, "TaxBasisTotalAmount")
    (vat,) = _occurrences(invoice, "TaxTotalAmount")
    assert (base.raw_text, base.value, base.currency_id, base.bt, base.location.line) == (
        "200.00", D("200.00"), None, "BT-109", 92)      # aucune devise n'est prêtée au montant qui n'en déclare pas
    assert (vat.raw_text, vat.value, vat.currency_id, vat.location.line) == ("40.00", D("40.00"), "EUR", 93)
    assert [c.raw_text for c in invoice.invoice_currency_codes] == ["EUR"] and invoice.tax_currency_codes == []
    (tax,) = invoice.header_trade_taxes
    assert [a.value for a in tax.basis_amounts] == [D("200.00")] and [a.value for a in tax.calculated_amounts] == [D("40.00")]
    (line,) = invoice.line_items
    assert [(q.value, q.unit_code) for q in line.billed_quantities] == [(D("2"), "C62")]

    # Écritures et signes : rien n'est normalisé dans le texte conservé.
    signed = _model(monkeypatch, tmp_path, SYN / "cii_signes_et_ecritures_decimales.xml")
    assert [a.raw_text for a in _occurrences(signed, "TaxBasisTotalAmount")] == ["-0200.000"]
    assert [a.raw_text for a in _occurrences(signed, "TaxTotalAmount")] == [" -40.0 "]
    assert [(q.value, q.unit_code) for q in signed.line_items[0].billed_quantities] == [(D("-2.000"), "C62")]


def test_repeated_amounts_and_currencies_are_all_kept_in_document_order(monkeypatch, tmp_path):
    """Montants répétés et devises différentes : toutes les occurrences, dans l'ordre, avec leur rôle."""
    by_order = {}
    for order in ("a", "b"):
        invoice = _model(monkeypatch, tmp_path, SYN / f"cii_montants_repetes_ordre_{order}.xml")
        by_order[order] = [a.value for a in _occurrences(invoice, "GrandTotalAmount")]
    assert by_order == {"a": [D("240.00"), D("999.99")], "b": [D("999.99"), D("240.00")]}

    vat_by_order = {}
    for order in ("a", "b"):
        invoice = _model(monkeypatch, tmp_path, SYN / f"cii_plusieurs_devises_ordre_{order}.xml")
        vat_by_order[order] = [(a.value, a.currency_id) for a in _occurrences(invoice, "TaxTotalAmount")]
        # Rôle de chaque devise : celle de la facture et celle de comptabilisation de la TVA, toutes deux conservées.
        assert [c.raw_text for c in invoice.invoice_currency_codes] == ["EUR"]
        assert [c.raw_text for c in invoice.tax_currency_codes] == ["USD"]
    assert vat_by_order == {"a": [(D("40.00"), "EUR"), (D("43.20"), "USD")],
                            "b": [(D("43.20"), "USD"), (D("40.00"), "EUR")]}

    twice = _model(monkeypatch, tmp_path, SYN / "cii_r18_sr480_total_hors_tva_deux_devises.xml")
    assert [(a.value, a.currency_id) for a in _occurrences(twice, "TaxBasisTotalAmount")] == [
        (D("200.00"), "EUR"), (D("216.00"), "USD")]


def test_exemption_and_missing_rate_are_kept_as_declared(monkeypatch, tmp_path):
    """Exonération et ventilation sans taux : catégorie, motif et absence de taux conservés tels quels."""
    outside = _model(monkeypatch, tmp_path, OFFICIAL / "CII_example7.xml")
    (tax,) = outside.header_trade_taxes
    assert [c.raw_text for c in tax.category_codes] == ["O"] and tax.rate_applicable_percents == []
    assert [t.raw_text for t in tax.exemption_reasons] == ["Tax"]
    assert _occurrences(outside, "TaxTotalAmount") == []          # aucun total de TVA : absent, pas zéro

    mixed = _model(monkeypatch, tmp_path, OFFICIAL / "CII_example2.xml")
    exempt = mixed.header_trade_taxes[2]
    assert [c.raw_text for c in exempt.category_codes] == ["E"]
    assert [t.raw_text for t in exempt.exemption_reasons] == ["Exempt New Means of Transport"]
    assert [a.value for a in exempt.basis_amounts] == [D("-25")]


def _derived(tmp_path, name, edit):
    """Document fabriqué dans le dossier temporaire à partir de la facture de référence."""
    tree = etree.parse(str(SYN / "cii_valide_reference.xml"))
    (block,) = tree.getroot().xpath(
        "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
        "/ram:SpecifiedTradeSettlementHeaderMonetarySummation", namespaces=NS)
    edit(block)
    path = tmp_path / name
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    return path


def test_zero_base_gives_no_ratio_and_extreme_amounts_stay_exact(monkeypatch, tmp_path):
    """Total hors TVA nul : la donnée est établie (0.00) mais le ratio ne l'est pas. Montant extrême : exact."""
    def zero(block):
        block.find("{%s}TaxBasisTotalAmount" % NS_RAM).text = "0.00"

    invoice = _model(monkeypatch, tmp_path, _derived(tmp_path, "ht_nul.xml", zero))
    assert _inputs(invoice) == {"total_ht": D("0.00"), "total_tva": D("40.00"), "taux_tva": [S20],
                                "ratio_tva_ht": ZERO_BASE, "nb_lignes": 1}

    # Total de TVA nul réellement déclaré : le ratio vaut zéro — à distinguer d'un total de TVA absent.
    def no_vat(block):
        block.find("{%s}TaxTotalAmount" % NS_RAM).text = "0.00"

    invoice = _model(monkeypatch, tmp_path, _derived(tmp_path, "tva_nulle.xml", no_vat))
    assert (_inputs(invoice)["total_tva"], _inputs(invoice)["ratio_tva_ht"]) == (D("0.00"), D("0"))

    def extreme(block):
        block.find("{%s}TaxBasisTotalAmount" % NS_RAM).text = "123456789012345678.99"
        block.find("{%s}TaxTotalAmount" % NS_RAM).text = "0.01"

    invoice = _model(monkeypatch, tmp_path, _derived(tmp_path, "montant_extreme.xml", extreme))
    inputs = _inputs(invoice)
    assert inputs["total_ht"] == D("123456789012345678.99") and inputs["total_tva"] == D("0.01")
    assert str(inputs["total_ht"]) == "123456789012345678.99"     # décimal exact : aucun passage par un flottant


@pytest.mark.parametrize("name", [
    "cii_structure_montant_non_numerique.xml", "cii_structure_element_obligatoire_absent.xml",
    "cii_entree_xml_illisible.xml"])
def test_a_document_stopped_before_the_parser_gives_no_model(monkeypatch, tmp_path, name):
    """Erreur de structure ou d'entrée : le parser n'est pas appelé, aucune donnée n'est tirée d'un document rejeté."""
    report, models = _through_pipeline(monkeypatch, tmp_path, SYN / name, service_context=TARGET)
    assert models == [] and report["ruleset_used"] == [] and report["compliance_status"] != "COMPLIANT"


def test_without_the_explicit_target_no_model_is_built(monkeypatch, tmp_path):
    """Sans cible explicite et sans profil de validation choisi : ni contrôle de structure publié, ni parser,
    ni donnée.

    Avenant A4 du 20/11/2026 — attendu actualisé (avant : `cii_valide_reference.xml` sans cible donnait
    `models == []`, `xsd_used` None et NOT_EVALUATED). Ce document indique la spécification EN 16931 et sa
    structure est compatible avec le format CII D16B : sans cible, le profil de validation est choisi par
    compatibilité structurelle et le modèle lu est le même que sous cible explicite. Le cas « aucun modèle »
    reste vrai pour un document dont la structure n'est pas compatible, ci-dessous."""
    report, models = _through_pipeline(monkeypatch, tmp_path / "auto", SYN / "cii_valide_reference.xml")
    assert len(models) == 1 and report["xsd_status"] == "PASSED" and report["profile_id"] == "CII_D16B_INVOICE"
    monkeypatch.undo()
    target_report, target_models = _through_pipeline(monkeypatch, tmp_path / "cible", SYN / "cii_valide_reference.xml",
                                                     service_context=TARGET)
    assert models == target_models                                        # mêmes données que sous cible
    monkeypatch.undo()
    report, models = _through_pipeline(monkeypatch, tmp_path / "d22b", SYN / "cii_bordure_d22b_element_propre_a_d22b.xml")
    assert models == [] and report["xsd_used"] is None and report["compliance_status"] == "NOT_EVALUATED"


def test_a_violation_does_not_hide_the_data(monkeypatch, tmp_path):
    """Un document en violation métier reste lu en entier : ses données restent disponibles, et le rapport
    porte les violations — les deux constats sont indépendants."""
    path = SYN / "cii_montants_repetes_ordre_a.xml"
    report, (invoice,) = _through_pipeline(monkeypatch, tmp_path, path, service_context=TARGET)
    assert report["compliance_status"] == "NON_COMPLIANT" and report["erreurs"]
    assert _inputs(invoice)["total_ht"] == D("200.00") and _inputs(invoice)["nb_lignes"] == 1
