# -*- coding: utf-8 -*-
"""R18, lot 1 — messages et recommandations des règles de la facture CII D16B.

Chaque texte publié est figé ici, au caractère près, tel que le vrai pipeline le
publie (cible explicite CII_D16B_INVOICE) : message, recommandation, titre de la
carte (nom du champ), terme métier, emplacement XML, ligne, valeur lue et valeur
attendue. Les attendus sont écrits à la main ; ils ne sont jamais régénérés.

Principes contrôlés : français courant, ni identifiant de règle, ni nom de balise
préfixé, ni chemin XML dans les phrases ; la donnée utile est citée ; la
recommandation dit quoi corriger et se termine par « puis relancez la
validation. ». Une même donnée fautive signalée par deux règles reçoit deux
phrases qui disent des choses différentes.

Registre : messages.message_templates.CII_INVOICE_REGISTRY, propre à la facture
CII ; les registres existants (pilote, avoir, facture UBL, Peppol) ne changent pas.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import messages.message_templates as templates
from parsers.cii_parser import parse_cii_invoice
from profiles.resolution_context import ValidationTargetContext
from rules.common import en16931_cii_invoice as cii
from tests.test_cii_invoice_d16b import _line_of, _run, _written

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SYN = PROJECT_ROOT / "tests" / "fixtures" / "invoice_cii_d16b" / "synthetique"
TARGET = ValidationTargetContext(profile_id="CII_D16B_INVOICE")

ROOT = "/rsm:CrossIndustryInvoice"
DOCUMENT = ROOT + "/rsm:ExchangedDocument"
TRANSACTION = ROOT + "/rsm:SupplyChainTradeTransaction"
SETTLEMENT = TRANSACTION + "/ram:ApplicableHeaderTradeSettlement"
LINE_SETTLEMENT = TRANSACTION + "/ram:IncludedSupplyChainTradeLineItem/ram:SpecifiedLineTradeSettlement"
ISSUE_STRING = DOCUMENT + "/ram:IssueDateTime/udt:DateTimeString"
ISSUE_DATE_TIME = DOCUMENT + "/ram:IssueDateTime/udt:DateTime"

RELANCER = "puis relancez la validation."

# ---- BR-02, BR-04, BR-05 : mêmes phrases que pour la facture UBL
BR_02 = ("Le numéro de la facture n'est pas renseigné.", "Indiquez le numéro de la facture, " + RELANCER)
BR_04 = ("Le type de document de la facture n'est pas renseigné.", "Indiquez le code du type de document, " + RELANCER)
BR_05 = ("La devise de la facture n'est pas renseignée.",
         "Indiquez le code de la devise dans laquelle la facture est établie, " + RELANCER)
# ---- BR-03
BR_03_ABSENT = ("La date d'émission de la facture n'est pas renseignée.",
                "Indiquez la date d'émission de la facture sous la forme AAAAMMJJ (année, mois, jour), " + RELANCER)
BR_03_FORM = ("Écrivez la date d'émission sous la forme AAAAMMJJ (année, mois, jour) et déclarez-la avec le code de "
              "format « 102 », " + RELANCER)


def br_03_format(read, finding):
    return (f"La date d'émission de la facture (valeur lue : « {read} ») {finding}, alors qu'elle doit être déclarée "
            "avec le code de format « 102 » : elle n'est pas reconnue comme date d'émission.", BR_03_FORM)


BR_03_DATE_TIME = (
    "La date d'émission de la facture (valeur lue : « 2026-03-15T00:00:00 ») n'est pas indiquée sous la forme "
    "attendue : une date écrite AAAAMMJJ, déclarée avec le code de format « 102 ».", BR_03_FORM)
# ---- CII-SR-014
SR_014_NONE = (
    "L'en-tête de la facture doit comporter un code de type de document, et un seul ; il n'en comporte aucun.",
    "Ajoutez le code de type de document dans l'en-tête de la facture, une seule fois, " + RELANCER)
# ---- CII-DT-097
DT_097_RECOMMENDATION = "Écrivez cette date sous la forme AAAAMMJJ, sans séparateur ni autre caractère, " + RELANCER


def dt_097(date, read):
    return (f"{date} (valeur lue : « {read} ») n'a pas la forme AAAAMMJJ attendue pour une date déclarée avec le code "
            "de format « 102 » : quatre chiffres pour l'année, puis le mois (01 à 12) et le jour (01 à 31), sans "
            "séparateur.", DT_097_RECOMMENDATION)


DT_097_EMPTY = ("La date d'émission de la facture est déclarée avec le code de format « 102 », mais aucune valeur "
                "n'est indiquée.", "Indiquez cette date sous la forme AAAAMMJJ (année, mois, jour), " + RELANCER)
DT_097_SPACING = (
    "La date d'émission de la facture (« 20260315 ») est accompagnée d'une espace insécable ou d'un autre caractère "
    "d'espacement que la forme AAAAMMJJ n'admet pas.",
    "Écrivez cette date avec ses huit chiffres seulement, " + RELANCER)
ISSUE = ("BT-2", "Date d'émission de la facture")
# ---- CII-DT-037
DT_037_RECOMMENDATION = "Indiquez « VAT » comme régime de taxe, " + RELANCER
DT_037_WRITING = ("Écrivez ce code exactement ainsi : « VAT », en majuscules, sans espace ni retour à la ligne, "
                  + RELANCER)


def dt_037(holder, read):
    return (f"Le régime de taxe indiqué pour {holder} est « {read} », alors que seul le code « VAT » (TVA) est admis.",
            DT_037_RECOMMENDATION)


def dt_037_writing(holder, read, gap):
    return (f"Le régime de taxe indiqué pour {holder} (« {read} ») n'est pas écrit exactement « VAT » : {gap}.",
            DT_037_WRITING)


HEADER_TAX_CODE = SETTLEMENT + "/ram:ApplicableTradeTax/ram:TypeCode"
LINE_TAX_CODE = LINE_SETTLEMENT + "/ram:ApplicableTradeTax/ram:TypeCode"
TAX = ("", "Régime de taxe")

# Fixture -> violations publiées, dans l'ordre du rapport :
# (règle, terme métier, nom du champ, ligne ou texte unique de la ligne, emplacement XML, valeur lue,
#  valeur attendue ou None, (message, recommandation)).
EXPECTED = {
    # ---------------- BR-02
    "cii_r18_br02_numero_vide.xml": [
        ("BR-02", "BT-1", "Numéro de la facture", 13, DOCUMENT + "/ram:ID", None, None, BR_02)],
    "cii_r18_br02_numero_espaces.xml": [
        ("BR-02", "BT-1", "Numéro de la facture", 13, DOCUMENT + "/ram:ID", None, None, BR_02)],
    "cii_r18_br02_numero_commentaire_seul.xml": [
        ("BR-02", "BT-1", "Numéro de la facture", 13, DOCUMENT + "/ram:ID", None, None, BR_02)],
    # ---------------- BR-03 (la date vide est signalée par deux règles : deux constats différents)
    "cii_r18_br03_date_vide.xml": [
        ("CII-DT-097", *ISSUE, 16, ISSUE_STRING, None, "AAAAMMJJ", DT_097_EMPTY),
        ("BR-03", *ISSUE, 16, ISSUE_STRING, None, "AAAAMMJJ (format 102)", BR_03_ABSENT)],
    "cii_r18_br03_date_autre_format.xml": [
        ("BR-03", *ISSUE, 16, ISSUE_STRING, "202603", "AAAAMMJJ (format 102)",
         br_03_format("202603", "est déclarée avec le code de format « 610 »"))],
    "cii_r18_br03_date_sans_format.xml": [
        ("BR-03", *ISSUE, 16, ISSUE_STRING, "20260315", "AAAAMMJJ (format 102)",
         br_03_format("20260315", "est déclarée sans code de format"))],
    "cii_r18_br03_format_avec_espace.xml": [
        ("BR-03", *ISSUE, 16, ISSUE_STRING, "20260315", "AAAAMMJJ (format 102)",
         br_03_format("20260315", "est déclarée avec un code de format « 102 » accompagné d'espaces"))],
    "cii_r18_br03_date_heure.xml": [
        ("BR-03", *ISSUE, 16, ISSUE_DATE_TIME, "2026-03-15T00:00:00", "AAAAMMJJ (format 102)", BR_03_DATE_TIME)],
    "cii_r18_br03_aucune_date_102.xml": [
        ("BR-03", *ISSUE, 16, ISSUE_DATE_TIME, "2026-03-15T00:00:00", "AAAAMMJJ (format 102)", BR_03_DATE_TIME)],
    # ---------------- BR-04 et CII-SR-014 (le code absent est signalé par deux règles : deux constats différents)
    "cii_r18_br04_type_absent.xml": [
        ("CII-SR-014", "BT-3", "Code de type de la facture", 12, DOCUMENT + "/ram:TypeCode", "0", "1", SR_014_NONE),
        ("BR-04", "BT-3", "Code de type de la facture", 12, DOCUMENT + "/ram:TypeCode", None, None, BR_04)],
    "cii_r18_br04_type_vide.xml": [
        ("BR-04", "BT-3", "Code de type de la facture", 14, DOCUMENT + "/ram:TypeCode", None, None, BR_04)],
    "cii_r18_br04_type_espaces.xml": [
        ("BR-04", "BT-3", "Code de type de la facture", 14, DOCUMENT + "/ram:TypeCode", None, None, BR_04)],
    # ---------------- BR-05
    "cii_r18_br05_devise_absente.xml": [
        ("BR-05", "BT-5", "Code de devise du document", "<ram:ApplicableHeaderTradeSettlement>",
         SETTLEMENT + "/ram:InvoiceCurrencyCode", None, None, BR_05)],
    "cii_r18_br05_devise_vide.xml": [
        ("BR-05", "BT-5", "Code de devise du document", "<ram:InvoiceCurrencyCode/>",
         SETTLEMENT + "/ram:InvoiceCurrencyCode", None, None, BR_05)],
    # ---------------- CII-DT-097
    "cii_r18_dt097_date_avec_tirets.xml": [
        ("CII-DT-097", *ISSUE, 16, ISSUE_STRING, "2026-03-15", "AAAAMMJJ",
         dt_097("La date d'émission de la facture", "2026-03-15"))],
    "cii_r18_dt097_espace_insecable.xml": [
        ("CII-DT-097", *ISSUE, 16, ISSUE_STRING, "20260315", "AAAAMMJJ", DT_097_SPACING)],
    "cii_r18_dt097_dates_partout.xml": [
        ("CII-DT-097", *ISSUE, ">20261301<", ISSUE_STRING, "20261301", "AAAAMMJJ",
         dt_097("La date d'émission de la facture", "20261301")),
        ("CII-DT-097", "BT-134", "Date de début de la période de facturation de la ligne", ">20260132<",
         LINE_SETTLEMENT + "/ram:BillingSpecifiedPeriod/ram:StartDateTime/udt:DateTimeString", "20260132", "AAAAMMJJ",
         dt_097("La date de début de la période de facturation de la ligne de facture n° 1", "20260132")),
        ("CII-DT-097", "BT-135", "Date de fin de la période de facturation de la ligne", ">202603155<",
         LINE_SETTLEMENT + "/ram:BillingSpecifiedPeriod/ram:EndDateTime/udt:DateTimeString", "202603155", "AAAAMMJJ",
         dt_097("La date de fin de la période de facturation de la ligne de facture n° 1", "202603155")),
        ("CII-DT-097", "BT-72", "Date de livraison", ">2026031<",
         TRANSACTION + "/ram:ApplicableHeaderTradeDelivery/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime"
                       "/udt:DateTimeString", "2026031", "AAAAMMJJ", dt_097("La date de livraison", "2026031")),
        ("CII-DT-097", "", "Date", ">15/03/2026<", SETTLEMENT + "/ram:InvoiceDateTime/udt:DateTimeString",
         "15/03/2026", "AAAAMMJJ",
         dt_097("La date « InvoiceDateTime » placée dans « ApplicableHeaderTradeSettlement »", "15/03/2026")),
        ("CII-DT-097", "BT-73", "Date de début de la période de facturation", ">20260001<",
         SETTLEMENT + "/ram:BillingSpecifiedPeriod/ram:StartDateTime/udt:DateTimeString", "20260001", "AAAAMMJJ",
         dt_097("La date de début de la période de facturation", "20260001")),
        ("CII-DT-097", "BT-74", "Date de fin de la période de facturation", ">20260300<",
         SETTLEMENT + "/ram:BillingSpecifiedPeriod/ram:EndDateTime/udt:DateTimeString", "20260300", "AAAAMMJJ",
         dt_097("La date de fin de la période de facturation", "20260300")),
        ("CII-DT-097", "", "Date d'échéance", ">14.04.2026<",
         SETTLEMENT + "/ram:SpecifiedTradePaymentTerms/ram:DueDateDateTime/udt:DateTimeString", "14.04.2026",
         "AAAAMMJJ", dt_097("La date d'échéance indiquée dans les conditions de paiement", "14.04.2026"))],
    # ---------------- CII-DT-037
    "cii_r18_dt037_regime_autre.xml": [
        ("CII-DT-037", *TAX, 80, HEADER_TAX_CODE, "GST", "VAT", dt_037("la ventilation de TVA n° 1", "GST"))],
    "cii_r18_dt037_regime_minuscules.xml": [
        ("CII-DT-037", *TAX, 37, LINE_TAX_CODE, "vat", "VAT",
         dt_037_writing("la TVA de la ligne de facture n° 1", "vat", "les majuscules et les minuscules sont distinguées"))],
    "cii_r18_dt037_regime_espaces.xml": [
        ("CII-DT-037", *TAX, 80, HEADER_TAX_CODE, " VAT ", "VAT",
         dt_037_writing("la ventilation de TVA n° 1", "VAT",
                        "le code est accompagné d'espaces ou d'un autre caractère d'espacement"))],
    "cii_r18_dt037_regime_vide.xml": [
        ("CII-DT-037", *TAX, 80, HEADER_TAX_CODE, None, "VAT",
         ("Le régime de taxe indiqué pour la ventilation de TVA n° 1 est vide, alors que seul le code « VAT » (TVA) "
          "est admis.", DT_037_RECOMMENDATION))],
    "cii_r18_dt037_remises_et_autres_elements.xml": [
        ("CII-DT-037", *TAX, ">GST<", LINE_SETTLEMENT + "/ram:ApplicableTradeTax[2]/ram:TypeCode", "GST", "VAT",
         dt_037("l'indication de TVA n° 2 de la ligne de facture n° 1", "GST")),
        ("CII-DT-037", *TAX, ">TAX<", LINE_SETTLEMENT + "/ram:SpecifiedTradeAllowanceCharge/ram:CategoryTradeTax"
                                                         "/ram:TypeCode", "TAX", "VAT",
         dt_037("la catégorie de TVA de la remise ou charge n° 1 de la ligne de facture n° 1", "TAX")),
        ("CII-DT-037", *TAX, ">TVA<", SETTLEMENT + "/ram:SpecifiedTradeAllowanceCharge/ram:CategoryTradeTax"
                                                    "/ram:TypeCode", "TVA", "VAT",
         dt_037("la catégorie de TVA de la remise ou charge n° 1 appliquée à l'ensemble de la facture", "TVA")),
        ("CII-DT-037", *TAX, ">XYZ<", SETTLEMENT + "/ram:SubtotalCalculatedTradeTax/ram:TypeCode", "XYZ", "VAT",
         dt_037("l'élément de taxe « SubtotalCalculatedTradeTax »", "XYZ"))],
    # ---------------- plusieurs erreurs (numéro vide, code de type absent, date vide, devise absente, régime GST)
    "cii_r18_lot1_multi_erreurs.xml": [
        ("CII-SR-014", "BT-3", "Code de type de la facture", 12, DOCUMENT + "/ram:TypeCode", "0", "1", SR_014_NONE),
        ("CII-DT-097", *ISSUE, 15, ISSUE_STRING, None, "AAAAMMJJ", DT_097_EMPTY),
        ("CII-DT-037", *TAX, ">GST<", HEADER_TAX_CODE, "GST", "VAT", dt_037("la ventilation de TVA n° 1", "GST")),
        ("BR-02", "BT-1", "Numéro de la facture", 13, DOCUMENT + "/ram:ID", None, None, BR_02),
        ("BR-03", *ISSUE, 15, ISSUE_STRING, None, "AAAAMMJJ (format 102)", BR_03_ABSENT),
        ("BR-04", "BT-3", "Code de type de la facture", 12, DOCUMENT + "/ram:TypeCode", None, None, BR_04),
        ("BR-05", "BT-5", "Code de devise du document", "<ram:ApplicableHeaderTradeSettlement>",
         SETTLEMENT + "/ram:InvoiceCurrencyCode", None, None, BR_05)],
    # ---------------- fixture de R17 qui viole désormais une règle
    "cii_dates_formats_divers.xml": [
        ("CII-DT-097", *ISSUE, 16, ISSUE_STRING, "2026-03-15", "AAAAMMJJ",
         dt_097("La date d'émission de la facture", "2026-03-15"))],
}


@pytest.mark.parametrize("fixture", sorted(EXPECTED))
def test_published_violations_are_the_exact_texts(tmp_path, fixture):
    path = SYN / fixture
    report = _run(path, tmp_path, service_context=TARGET).report
    expected = []
    for rule, term, field_name, line, xml_path, received, wanted, (message, recommendation) in EXPECTED[fixture]:
        entry = {
            "niveau": "REGLE METIER", "code": "REJ_SEMAN", "regle": rule, "champ_bt": term, "nom_champ": field_name,
            "balise_xml": xml_path, "valeur_recue": received,
            "ligne": line if isinstance(line, int) else _line_of(path, line), "colonne": None,
            "message": message, "recommandation": recommendation,
        }
        if wanted is not None:
            entry["valeur_attendue"] = wanted
        expected.append(entry)
    assert report["erreurs"] == expected
    assert _written(report)["erreurs"] == expected                             # le JSON écrit porte les mêmes textes


class _RenderSpy:
    """Registre réel, dont chaque rendu est noté (identifiant du gabarit rendu)."""

    def __init__(self, registry):
        self._registry, self.rendered = registry, []

    def get_template(self, template_id):
        return self._registry.get_template(template_id)

    def render(self, template_id, values):
        self.rendered.append(template_id)
        return self._registry.render(template_id, values)


def test_every_message_variant_is_published_by_a_fixture(monkeypatch, tmp_path):
    """Chaque formulation du registre que le schéma laisse atteindre est rendue par le vrai pipeline sur une
    fixture dont le texte est figé ci-dessus ; la seule qui ne l'est pas (plusieurs codes de type : refusé
    par la structure) est figée sur le modèle."""
    spy = _RenderSpy(templates.CII_INVOICE_REGISTRY)
    monkeypatch.setattr(cii, "CII_INVOICE_REGISTRY", spy)
    for index, fixture in enumerate(sorted(EXPECTED)):
        report = _run(SYN / fixture, tmp_path / str(index), service_context=TARGET).report
        assert len(report["erreurs"]) == len(EXPECTED[fixture])
    reachable = {template.template_id for template in templates.CII_INVOICE_TEMPLATES} - {"cii.CII-SR-014.plusieurs"}
    assert set(spy.rendered) == reachable and len(reachable) == 13
    monkeypatch.undo()
    invoice = parse_cii_invoice(str(SYN / "cii_valide_reference.xml"))
    (block,) = invoice.exchanged_document_blocks
    block.type_codes = block.type_codes * 2
    (error,) = cii.check_cii_sr_014(invoice)
    assert error.message == ("L'en-tête de la facture doit comporter un code de type de document, et un seul ; "
                             "il en comporte 2.")
    assert error.recommendation == ("Conservez un seul code de type de document dans l'en-tête de la facture, "
                                    + RELANCER)


def test_registry_is_closed_and_built_like_the_other_invoice_registries():
    ids = [template.template_id for template in templates.CII_INVOICE_TEMPLATES]
    assert ids == [
        "en16931.BR-02", "en16931.BR-04", "en16931.BR-05.feminin",
        "en16931.BR-03", "en16931.BR-03.format", "en16931.BR-03.forme",
        "cii.CII-SR-014.aucun", "cii.CII-SR-014.plusieurs",
        "cii.CII-DT-097", "cii.CII-DT-097.vide", "cii.CII-DT-097.espacement",
        "cii.CII-DT-037", "cii.CII-DT-037.ecriture", "cii.CII-DT-037.vide",
    ]
    assert templates.cii_template_id("BR-03") == "en16931.BR-03"
    assert templates.cii_template_id("BR-05", "feminin") == "en16931.BR-05.feminin"
    assert templates.cii_template_id("CII-SR-014", "aucun") == "cii.CII-SR-014.aucun"
    assert templates.cii_template_id("CII-DT-097") == "cii.CII-DT-097"
    for template_id in ids:
        assert templates.CII_INVOICE_REGISTRY.get_template(template_id).message_type == "BUSINESS"
    # Templates repris des registres UBL : même définition, même texte — aucun texte n'est écrit une seconde fois.
    assert templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-02") == (
        templates.EN16931_REGISTRY.get_template("en16931.BR-02"))
    assert templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-04") == (
        templates.EN16931_REGISTRY.get_template("en16931.BR-04"))
    assert templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-05.feminin") == (
        templates.EN16931_INVOICE_REGISTRY.get_template("en16931.BR-05.feminin"))
    assert [rule_id for rule_id, _variant, _m, _r in templates._CII_INVOICE_TEXTS] == (
        ["BR-03"] * 3 + ["CII-SR-014"] * 2 + ["CII-DT-097"] * 3 + ["CII-DT-037"] * 3)
    # Les registres existants ne reçoivent aucun template de la facture CII.
    for registry in (templates.PILOT_REGISTRY, templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY,
                     templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in ("en16931.BR-03", "cii.CII-SR-014.aucun", "cii.CII-DT-097", "cii.CII-DT-037"):
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    assert len(templates.PILOT_TEMPLATES) == 3
    for name in ("cii_template_id", "CII_INVOICE_TEMPLATES", "build_cii_invoice_registry", "CII_INVOICE_REGISTRY"):
        assert name in templates.__all__
    assert templates.build_cii_invoice_registry() is not templates.CII_INVOICE_REGISTRY


def test_templates_follow_the_writing_rules():
    for template in templates.CII_INVOICE_TEMPLATES:
        for text in (template.message_pattern, template.recommendation_pattern):
            for forbidden in ("ram:", "udt:", "rsm:", "qdt:", "/rsm", "BR-", "CII-", "BT-", "XPath", "XSD", "TypeCode",
                              "DateTimeString", "REJ_", "  "):
                assert forbidden not in text, (template.template_id, forbidden)
        assert template.message_pattern[0] == "{" or template.message_pattern[0].isupper()
        assert template.message_pattern.endswith(".")
        assert template.recommendation_pattern.endswith((RELANCER, "Relancez ensuite la validation."))
        assert template.recommendation_pattern[0].isupper()
        assert template.optional_placeholders == frozenset()


def test_published_card_titles_are_readable_field_names(tmp_path):
    titles = {violation[2] for violations in EXPECTED.values() for violation in violations}
    assert titles == {
        "Numéro de la facture", "Date d'émission de la facture", "Code de type de la facture",
        "Code de devise du document", "Régime de taxe", "Date", "Date de livraison", "Date d'échéance",
        "Date de début de la période de facturation", "Date de fin de la période de facturation",
        "Date de début de la période de facturation de la ligne",
        "Date de fin de la période de facturation de la ligne",
    }
    for title in titles:
        assert title[0].isupper() and ":" not in title and "/" not in title


def test_same_defect_reported_by_two_rules_gets_two_different_sentences():
    for fixture, first, second in (("cii_r18_br03_date_vide.xml", "CII-DT-097", "BR-03"),
                                   ("cii_r18_br04_type_absent.xml", "CII-SR-014", "BR-04")):
        (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[fixture]
        assert (rule_a, rule_b) == (first, second)
        assert texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]
