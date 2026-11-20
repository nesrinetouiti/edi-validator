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

R18, lot 4 — totaux de la facture (BR-12 à BR-15, BR-CO-10 à BR-CO-15) : dix-sept
gabarits de l'avoir et de la facture UBL sont repris tels quels, deux formulations
sont propres à la facture CII (BR-15 ; BR-CO-15, devise écrite autrement). Chaque
violation de calcul cite le total indiqué, la valeur calculée et ses opérandes.

R18, lot 5 — montant à payer, TVA des ventilations, listes de codes (BR-CO-16, BR-CO-17,
BR-S-09, BR-CL-01, 03, 04, 14, 16, 17, 18) : douze gabarits de l'avoir et de la facture
UBL sont repris tels quels pour les trois calculs ; trois gabarits propres à la facture
CII servent aux sept règles de listes de codes (code hors liste, code vide, code écrit
autrement). Une violation de liste de codes cite le code lu, ce qui le porte et la liste
attendue, nommée par son usage ; elle n'énumère pas la liste et ne suggère aucun code.

R18, lot 6 — parties de la facture, données des ventilations de TVA (BR-06 à BR-11, BR-45
à BR-48) : dix gabarits de l'avoir et de la facture UBL sont repris tels quels ; deux
formulations sont propres à la facture CII (BR-46 ; BR-48, taux absent). La ventilation est
désignée par son rang lorsqu'il y en a plusieurs, puis par sa catégorie et son taux tels
qu'ils sont écrits.

R18, lot 7 — lignes de la facture, TVA au taux normal (BR-16, BR-21 à BR-26, BR-CO-18, BR-S-01,
BR-S-02) : huit gabarits de l'avoir et de la facture UBL sont repris tels quels ; cinq
formulations sont propres à la facture CII (BR-16 ; BR-S-01, élément qui déclare la catégorie
S, au singulier ou au pluriel ; BR-S-02, identifiant absent ou déclaré sans code de schéma admis).
La ligne est désignée par son rang, suivi de son identifiant s'il en diffère ; BR-S-02 cite les
lignes concernées et les codes de schéma lus.

R18, lot 8 — remises et charges de niveau document, moyens de paiement, base au taux normal (BR-31 à
BR-33, BR-36 à BR-38, BR-49, BR-50, BR-S-08) : dix gabarits de l'avoir et de la facture UBL sont repris
tels quels ; trois formulations sont propres à la facture CII (BR-31, BR-36 : montant absent ; BR-49 :
code du moyen de paiement absent). La remise ou la charge est désignée comme pour la facture UBL (rang
parmi les remises, ou les charges, s'il y en a plusieurs ; montant) ; le moyen de paiement d'un
virement l'est avec son code ; BR-S-08 cite la base indiquée, le taux, la base recalculée et ses
opérandes (sommes arrondies des lignes, des charges et des remises).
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

# ================= LOT 2 — gardes de cardinalité du bloc de totaux (CII-SR-477 à CII-SR-485) =================
# Un seul gabarit pour les neuf gardes : la phrase ne diffère que par le montant, le nombre d'occurrences et les
# valeurs lues (chacune suivie de la devise qu'elle déclare, dans l'ordre du document).
SUMMATION = SETTLEMENT + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"
GUARD_RECOMMENDATION = "Conservez une seule fois ce montant dans les totaux de la facture, " + RELANCER
# garde -> (désignation du montant, terme métier, nom du champ, nom de l'élément)
GUARD_AMOUNTS = {
    "CII-SR-477": ("Le total des lignes (somme des montants nets)", "BT-106", "Somme des montants nets de lignes",
                   "LineTotalAmount"),
    "CII-SR-478": ("Le total des charges", "BT-108", "Total des charges de niveau document", "ChargeTotalAmount"),
    "CII-SR-479": ("Le total des remises", "BT-107", "Total des remises de niveau document", "AllowanceTotalAmount"),
    "CII-SR-480": ("Le montant total hors TVA", "BT-109", "Montant total hors TVA", "TaxBasisTotalAmount"),
    "CII-SR-481": ("Le montant d'arrondi", "BT-114", "Montant d'arrondi", "RoundingAmount"),
    "CII-SR-482": ("Le montant total TTC", "BT-112", "Montant total TTC", "GrandTotalAmount"),
    "CII-SR-483": ("Le montant « InformationAmount »", "", "Montant", "InformationAmount"),
    "CII-SR-484": ("Le montant déjà payé", "BT-113", "Montant déjà payé", "TotalPrepaidAmount"),
    "CII-SR-485": ("Le montant « TotalDiscountAmount »", "", "Montant", "TotalDiscountAmount"),
    # R18, lot 3 (ajout) : seul le montant à payer a un terme métier ; les autres sont désignés par le nom de leur
    # élément, sans libellé métier.
    "CII-SR-486": ("Le montant « TotalAllowanceChargeAmount »", "", "Montant", "TotalAllowanceChargeAmount"),
    "CII-SR-487": ("Le montant à payer", "BT-115", "Montant à payer", "DuePayableAmount"),
    "CII-SR-488": ("Le montant « RetailValueExcludingTaxInformationAmount »", "", "Montant",
                   "RetailValueExcludingTaxInformationAmount"),
    "CII-SR-489": ("Le montant « TotalDepositFeeInformationAmount »", "", "Montant",
                   "TotalDepositFeeInformationAmount"),
    "CII-SR-490": ("Le montant « ProductValueExcludingTobaccoTaxInformationAmount »", "", "Montant",
                   "ProductValueExcludingTobaccoTaxInformationAmount"),
    "CII-SR-491": ("Le montant « TotalRetailValueInformationAmount »", "", "Montant",
                   "TotalRetailValueInformationAmount"),
    "CII-SR-492": ("Le montant « GrossLineTotalAmount »", "", "Montant", "GrossLineTotalAmount"),
    "CII-SR-493": ("Le montant « NetLineTotalAmount »", "", "Montant", "NetLineTotalAmount"),
    "CII-SR-494": ("Le montant « NetIncludingTaxesLineTotalAmount »", "", "Montant",
                   "NetIncludingTaxesLineTotalAmount"),
}


def guard(rule, line, values, count=2):
    """Violation attendue d'une garde : `line` est la ligne de la deuxième occurrence du montant."""
    designation, term, field_name, element = GUARD_AMOUNTS[rule]
    return (rule, term, field_name, line, SUMMATION + "/ram:" + element, str(count), "1 au plus",
            (f"{designation} figure {count} fois dans les totaux de la facture ({values}), alors qu'il ne peut y "
             "figurer qu'une fois.", GUARD_RECOMMENDATION))


# Le bloc de totaux de la facture de référence s'ouvre à la ligne 90 ; les lignes ci-dessous sont comptées à la main.
EXPECTED.update({
    "cii_r18_sr477_total_lignes_en_double.xml": [guard("CII-SR-477", 92, "200.00 et 210.00")],
    "cii_r18_sr477_total_lignes_meme_devise.xml": [guard("CII-SR-477", 92, "200.00 EUR et 200.00 EUR")],
    "cii_r18_sr478_total_charges_en_double.xml": [guard("CII-SR-478", 93, "0.00 et 15.00")],
    "cii_r18_sr479_total_remises_en_double.xml": [guard("CII-SR-479", 93, "0.00 et 0.00")],
    "cii_r18_sr480_total_hors_tva_deux_devises.xml": [guard("CII-SR-480", 93, "200.00 EUR et 216.00 USD")],
    "cii_r18_sr481_arrondi_en_double.xml": [guard("CII-SR-481", 95, "0.00 et 0.01")],
    "cii_r18_sr482_total_ttc_trois_fois.xml": [guard("CII-SR-482", 95, "240.00, 240.00 et 250.00", count=3)],
    "cii_r18_sr483_montant_information_en_double.xml": [guard("CII-SR-483", 96, "5.00 et 6.00")],
    "cii_r18_sr484_montant_paye_en_double.xml": [guard("CII-SR-484", 96, "0.00 et 40.00")],
    "cii_r18_sr485_total_remise_en_double.xml": [guard("CII-SR-485", 96, "1.00 et 2.00")],
    "cii_r18_gardes_multi_erreurs.xml": [
        guard("CII-SR-477", 92, "200.00 et 200.00"), guard("CII-SR-478", 94, "0.00 et 0.00"),
        guard("CII-SR-479", 96, "0.00 et 0.00"), guard("CII-SR-480", 98, "200.00 et 200.00"),
        guard("CII-SR-481", 101, "0.00 et 0.00"), guard("CII-SR-482", 103, "240.00 et 240.00"),
        guard("CII-SR-483", 105, "0.00 et 0.00"), guard("CII-SR-484", 107, "0.00 et 0.00"),
        guard("CII-SR-485", 109, "0.00 et 0.00")],
    # Fixtures de R17 (non modifiées) qui violent désormais deux gardes : mêmes montants, dans les deux ordres —
    # les valeurs sont citées dans l'ordre du document, aucune n'est choisie.
    # R18, lot 3 — attendu actualisé (avant : deux violations chacune, CII-SR-477 et CII-SR-482) : le montant à payer, porté deux
    # fois lui aussi (lignes 97 et 98), reçoit CII-SR-487 ; les fichiers ne sont pas modifiés.
    "cii_montants_repetes_ordre_a.xml": [
        guard("CII-SR-477", 92, "200.00 et -5.00"), guard("CII-SR-482", 96, "240.00 et 999.99"),
        guard("CII-SR-487", 98, "240.00 et 0.01")],
    "cii_montants_repetes_ordre_b.xml": [
        guard("CII-SR-477", 92, "-5.00 et 200.00"), guard("CII-SR-482", 96, "999.99 et 240.00"),
        guard("CII-SR-487", 98, "0.01 et 240.00")],
})

# ================= LOT 3 — gardes de cardinalité, suite (CII-SR-486 à CII-SR-494) =================
# Même gabarit. Lignes comptées à la main : le bloc de totaux s'ouvre à la ligne 90, ses montants suivent dans
# l'ordre du schéma (total des lignes 91, total hors TVA 92, total de TVA 93, total TTC 94, puis les montants
# ajoutés ; le montant à payer vient après « TotalAllowanceChargeAmount » et avant les sept autres du lot).
ZERO = "0.00 et 0.00"
EXPECTED.update({
    "cii_r18_sr486_montant_en_double.xml": [guard("CII-SR-486", 96, "0.00 et 5.00")],
    "cii_r18_sr487_montant_a_payer_en_double.xml": [guard("CII-SR-487", 96, "240.00 et 250.00")],
    "cii_r18_sr487_montant_a_payer_deux_devises.xml": [guard("CII-SR-487", 96, "240.00 EUR et 259.20 USD")],
    "cii_r18_sr488_montant_en_double.xml": [guard("CII-SR-488", 97, "1.00 et 2.00")],
    "cii_r18_sr489_montant_meme_devise.xml": [guard("CII-SR-489", 97, "3.00 EUR et 3.00 EUR")],
    "cii_r18_sr490_montant_en_double.xml": [guard("CII-SR-490", 97, "4.00 et 4.50")],
    "cii_r18_sr491_montant_trois_fois.xml": [guard("CII-SR-491", 97, "6.00, 6.00 et 7.00", count=3)],
    "cii_r18_sr492_montant_en_double.xml": [guard("CII-SR-492", 97, "200.00 et 201.00")],
    "cii_r18_sr493_montant_en_double.xml": [guard("CII-SR-493", 97, "200.00 et -1.00")],
    "cii_r18_sr494_montant_en_double.xml": [guard("CII-SR-494", 97, "240.00 et 241.00")],
    "cii_r18_gardes_lot3_multi_erreurs.xml": [
        guard("CII-SR-486", 96, ZERO), guard("CII-SR-487", 98, "240.00 et 240.00"), guard("CII-SR-488", 100, ZERO),
        guard("CII-SR-489", 102, ZERO), guard("CII-SR-490", 104, ZERO), guard("CII-SR-491", 106, ZERO),
        guard("CII-SR-492", 108, ZERO), guard("CII-SR-493", 110, ZERO), guard("CII-SR-494", 112, ZERO)],
    # Les dix-huit gardes, dans l'ordre du fichier source ; les deux totaux de TVA (lignes 99 et 100) n'en ont pas.
    "cii_r18_gardes_dix_huit_erreurs.xml": [
        guard("CII-SR-477", 92, "200.00 et 200.00"), guard("CII-SR-478", 94, ZERO), guard("CII-SR-479", 96, ZERO),
        guard("CII-SR-480", 98, "200.00 et 200.00"), guard("CII-SR-481", 102, ZERO),
        guard("CII-SR-482", 104, "240.00 et 240.00"), guard("CII-SR-483", 106, ZERO), guard("CII-SR-484", 108, ZERO),
        guard("CII-SR-485", 110, ZERO), guard("CII-SR-486", 112, ZERO), guard("CII-SR-487", 114, "240.00 et 240.00"),
        guard("CII-SR-488", 116, ZERO), guard("CII-SR-489", 118, ZERO), guard("CII-SR-490", 120, ZERO),
        guard("CII-SR-491", 122, ZERO), guard("CII-SR-492", 124, ZERO), guard("CII-SR-493", 126, ZERO),
        guard("CII-SR-494", 128, ZERO)],
})


# ================= LOT 4 — totaux de la facture : présence et calculs (BR-12 à BR-15, BR-CO-10 à BR-CO-15) =================
# Textes écrits à la main d'après les gabarits et le contenu des fixtures. Les lignes sont lues dans le fichier,
# indépendamment du parser : ligne du bloc de totaux, ou de la n-ième occurrence d'un de ses montants.
TOTALS_OPEN = "<ram:SpecifiedTradeSettlementHeaderMonetarySummation"


def in_totals(fixture, tag=None, occurrence=1):
    lines = (SYN / fixture).read_text(encoding="utf-8").split("\n")
    (start,) = [number for number, line in enumerate(lines, start=1) if TOTALS_OPEN in line]
    if tag is None:
        return start
    found = [number for number, line in enumerate(lines, start=1)
             if number > start and ("<ram:" + tag + ">" in line or "<ram:" + tag + " " in line)]
    return found[occurrence - 1]


COMPLETE_TOTALS = "Complétez les totaux de la facture, " + RELANCER
THEN_RERUN = "Relancez ensuite la validation."
BR_12 = ("Le total des lignes de la facture (somme des montants nets) est absent.",
         "Ajoutez la somme des montants nets des lignes dans les totaux de la facture, " + RELANCER)
BR_13 = ("Le montant total hors TVA de la facture est absent.",
         "Ajoutez le montant total hors TVA dans les totaux de la facture, " + RELANCER)
BR_14 = ("Le montant total TTC de la facture est absent.",
         "Ajoutez le montant total TTC (TVA comprise) dans les totaux de la facture, " + RELANCER)
BR_15 = ("Le montant à payer de la facture est absent.",
         "Ajoutez le montant à payer dans les totaux de la facture, " + RELANCER)
CO_10_FIX = "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. " + THEN_RERUN
CO_13_FIX = ("Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
             "hors TVA ou la donnée erronée. " + THEN_RERUN)
CO_14_FIX = ("Vérifiez le montant de TVA de chaque ventilation et le montant total de TVA, puis corrigez la donnée "
             "erronée. " + THEN_RERUN)
CO_15_FIX = ("Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
             "donnée erronée. " + THEN_RERUN)
CO_15_ONE_VAT_TOTAL = "Faites figurer un seul montant total de TVA dans la devise de la facture, " + RELANCER
CO_15_WRITING = ("Écrivez ces deux codes de devise exactement de la même façon, sans espace ni retour à la ligne, "
                 + RELANCER)
# total -> (règle de présence, terme métier, nom du champ, nom de l'élément, textes)
TOTALS = {
    "lines": ("BR-12", "BT-106", "Somme des montants nets de lignes", "LineTotalAmount", BR_12),
    "exclusive": ("BR-13", "BT-109", "Montant total hors TVA", "TaxBasisTotalAmount", BR_13),
    "inclusive": ("BR-14", "BT-112", "Montant total TTC", "GrandTotalAmount", BR_14),
    "payable": ("BR-15", "BT-115", "Montant à payer", "DuePayableAmount", BR_15),
    "allowances": ("BR-CO-11", "BT-107", "Total des remises de niveau document", "AllowanceTotalAmount", None),
    "charges": ("BR-CO-12", "BT-108", "Total des charges de niveau document", "ChargeTotalAmount", None),
    "vat": ("BR-CO-14", "BT-110", "Montant total de TVA", "TaxTotalAmount", None),
}


def absent(fixture, total):
    """Violation de présence : le total manque dans le bloc de totaux (ligne du bloc)."""
    rule, term, field_name, element, texts = TOTALS[total]
    return (rule, term, field_name, in_totals(fixture), SUMMATION + "/ram:" + element, None, None, texts)


def calc(fixture, rule, total, received, wanted, message, recommendation, occurrence=1, index=""):
    """Violation de calcul publiée à l'emplacement du total `total` (ligne du montant, ou du bloc s'il manque)."""
    _rule, term, field_name, element, _texts = TOTALS[total]
    line = in_totals(fixture, element, occurrence) if received is not None else in_totals(fixture)
    return (rule, term, field_name, line, SUMMATION + "/ram:" + element + index, received, wanted,
            (message, recommendation))


def co_10(fixture, received, wanted, basis):
    return calc(fixture, "BR-CO-10", "lines", received, wanted,
                f"Le total des lignes indiqué ({received}) ne correspond pas {basis}, soit {wanted}.", CO_10_FIX)


def co_10_missing(fixture):
    return calc(fixture, "BR-CO-10", "lines", None, None,
                "Le total des lignes ne peut pas être vérifié : il est absent.", COMPLETE_TOTALS)


def reductions(fixture, charge, received, wanted=None, basis=None, presence=None):
    """BR-CO-11 (remises) ou BR-CO-12 (charges) : écart, total sans remise ou charge, total absent."""
    rule, total, singular, plural = (("BR-CO-12", "charges", "charge", "charges") if charge
                                     else ("BR-CO-11", "allowances", "remise", "remises"))
    if presence is not None:
        return calc(fixture, rule, total, None, None,
                    f"Le total des {plural} ne peut pas être vérifié : il est absent, alors {presence}.", COMPLETE_TOTALS)
    if basis is None:
        return calc(fixture, rule, total, received, wanted,
                    f"Le total des {plural} indiqué ({received}) n'est pas nul, alors qu'aucune {singular} n'est "
                    "appliquée à l'ensemble de la facture.",
                    f"Ajoutez la {singular} appliquée à l'ensemble de la facture ou corrigez le total des {plural}, "
                    + RELANCER)
    return calc(fixture, rule, total, received, wanted,
                f"Le total des {plural} indiqué ({received}) ne correspond pas {basis}, soit {wanted}.",
                f"Vérifiez le montant de chaque {singular} appliquée à l'ensemble de la facture et le total des "
                f"{plural}, puis corrigez la donnée erronée. " + THEN_RERUN)


def co_13(fixture, received, wanted, operands):
    return calc(fixture, "BR-CO-13", "exclusive", received, wanted,
                f"Le montant total hors TVA indiqué ({received}) ne correspond pas au montant calculé ({wanted}) à "
                f"partir de {operands}.", CO_13_FIX)


def co_13_missing(fixture, received, missing):
    return calc(fixture, "BR-CO-13", "exclusive", received, None,
                f"Le montant total hors TVA ne peut pas être vérifié : {missing}.", COMPLETE_TOTALS)


def co_14(fixture, received, wanted, basis, label="Le montant total de TVA", occurrence=1, index="", currency=""):
    return calc(fixture, "BR-CO-14", "vat", received, wanted,
                f"{label} indiqué ({received} EUR) ne correspond pas {basis}, soit {wanted}{currency}.", CO_14_FIX,
                occurrence=occurrence, index=index)


def co_15(fixture, received, wanted, message, recommendation):
    return calc(fixture, "BR-CO-15", "inclusive", received, wanted, message, recommendation)


def co_15_gap(fixture, received, wanted, exclusive, vat):
    return co_15(fixture, received, wanted,
                 f"Le montant total TTC indiqué ({received}) ne correspond pas au total hors TVA ({exclusive}) "
                 f"augmenté de la TVA ({vat} EUR), soit {wanted}.", CO_15_FIX)


def co_15_missing(fixture, received, missing):
    return co_15(fixture, received, None, f"Le montant total TTC ne peut pas être vérifié : {missing}.", COMPLETE_TOTALS)


def co_15_vat_totals(fixture, count, currency="EUR"):
    return co_15(fixture, "240.00", None,
                 f"Le montant total TTC ne peut pas être vérifié : {count} dans la devise de la facture ({currency}), "
                 "alors qu'un seul est attendu.", CO_15_ONE_VAT_TOTAL)


ONE_ALLOWANCE = "au montant de la remise appliquée à l'ensemble de la facture"
ONE_CHARGE = "au montant de la charge appliquée à l'ensemble de la facture"
ONE_BREAKDOWN = "au montant de TVA de la ventilation de TVA"
F = "cii_r18_"
EXPECTED.update({
    # ---------------- présence : le total absent est signalé par la règle de présence et par les calculs qui le lisent
    F + "br12_total_lignes_absent.xml": [
        absent(F + "br12_total_lignes_absent.xml", "lines"), co_10_missing(F + "br12_total_lignes_absent.xml"),
        co_13_missing(F + "br12_total_lignes_absent.xml", "200.00", "la somme des lignes est absente")],
    F + "br13_total_hors_tva_absent.xml": [
        absent(F + "br13_total_hors_tva_absent.xml", "exclusive"),
        co_13_missing(F + "br13_total_hors_tva_absent.xml", None, "il est absent"),
        co_15_missing(F + "br13_total_hors_tva_absent.xml", "240.00", "le montant total hors TVA est absent")],
    F + "br14_total_ttc_absent.xml": [
        absent(F + "br14_total_ttc_absent.xml", "inclusive"),
        co_15_missing(F + "br14_total_ttc_absent.xml", None, "il est absent")],
    F + "br15_montant_a_payer_absent.xml": [absent(F + "br15_montant_a_payer_absent.xml", "payable")],
    F + "totaux_bloc_vide.xml": [
        absent(F + "totaux_bloc_vide.xml", "lines"), absent(F + "totaux_bloc_vide.xml", "exclusive"),
        absent(F + "totaux_bloc_vide.xml", "inclusive"), absent(F + "totaux_bloc_vide.xml", "payable"),
        co_10_missing(F + "totaux_bloc_vide.xml"),
        co_13_missing(F + "totaux_bloc_vide.xml", None, "il est absent, de même que la somme des lignes"),
        co_15_missing(F + "totaux_bloc_vide.xml", None, "il est absent, de même que le montant total hors TVA")],
    # ---------------- BR-CO-10
    F + "brco10_ecart.xml": [
        co_10(F + "brco10_ecart.xml", "210.00", "200.00", "à la somme des montants nets des 2 lignes de facture")],
    F + "brco10_arrondi_au_centime_inferieur.xml": [
        co_10(F + "brco10_arrondi_au_centime_inferieur.xml", "100.12", "100.13", "au montant net de la ligne de facture")],
    F + "brco10_aucune_ligne.xml": [
        co_10(F + "brco10_aucune_ligne.xml", "200.00", "0.00",
              "à la somme des montants nets des lignes de facture (aucun montant de ligne)")],
    F + "brco10_ecart_montants_multiples.xml": [
        co_10(F + "brco10_ecart_montants_multiples.xml", "210.00", "200.00",
              "à la somme des 2 montants nets portés par les 2 lignes de facture")],
    # ---------------- BR-CO-11 et BR-CO-12
    F + "brco11_ecart.xml": [reductions(F + "brco11_ecart.xml", False, "12.00", "10.00", ONE_ALLOWANCE)],
    F + "brco11_total_absent_avec_remise.xml": [
        reductions(F + "brco11_total_absent_avec_remise.xml", False, None,
                   presence="qu'une remise est appliquée à l'ensemble de la facture")],
    F + "brco11_total_sans_remise.xml": [reductions(F + "brco11_total_sans_remise.xml", False, "5.00", "0.00")],
    F + "brco11_remise_deux_montants.xml": [
        reductions(F + "brco11_remise_deux_montants.xml", False, "13.00", "10.00",
                   ONE_ALLOWANCE + " (premier montant indiqué pour chaque remise)")],
    F + "brco12_ecart.xml": [reductions(F + "brco12_ecart.xml", True, "6.00", "5.00", ONE_CHARGE)],
    F + "brco12_total_absent_avec_charges.xml": [
        reductions(F + "brco12_total_absent_avec_charges.xml", True, None,
                   presence="que 2 charges sont appliquées à l'ensemble de la facture")],
    F + "brco12_total_sans_charge.xml": [reductions(F + "brco12_total_sans_charge.xml", True, "3.00", "0.00")],
    # ---------------- BR-CO-13
    F + "brco13_ecart_remises_et_charges.xml": [
        co_13(F + "brco13_ecart_remises_et_charges.xml", "200.00", "195.00",
              "la somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (5.00)")],
    F + "brco13_ecart_remises_seules.xml": [
        co_13(F + "brco13_ecart_remises_seules.xml", "195.00", "190.00",
              "la somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (aucune)")],
    F + "brco13_ecart_sans_remise_ni_charge.xml": [
        co_13(F + "brco13_ecart_sans_remise_ni_charge.xml", "199.99", "200.00", "la somme des lignes (200.00)")],
    F + "brco13_trois_decimales.xml": [
        co_13(F + "brco13_trois_decimales.xml", "200.001", "200.00", "la somme des lignes (200.00)")],
    # ---------------- BR-CO-14
    F + "brco14_ecart.xml": [co_14(F + "brco14_ecart.xml", "41.00", "40.00", ONE_BREAKDOWN)],
    F + "brco14_ecart_deux_taux.xml": [
        co_14(F + "brco14_ecart_deux_taux.xml", "35.00", "35.50",
              "à la somme des montants de TVA des 2 ventilations de TVA")],
    # Deux totaux de TVA dans la devise de la facture : chacun est comparé à la ventilation (le second est en écart) ;
    # le montant total TTC, lui, ne peut être rapproché d'aucun des deux.
    F + "brco14_deux_totaux_meme_devise.xml": [
        co_14(F + "brco14_deux_totaux_meme_devise.xml", "41.00", "40.00", ONE_BREAKDOWN,
              label="Le montant total de TVA n° 2", occurrence=2, index="[2]"),
        co_15_vat_totals(F + "brco14_deux_totaux_meme_devise.xml", "2 montants totaux de TVA sont exprimés")],
    F + "brco14_total_sans_devise.xml": [
        co_15_vat_totals(F + "brco14_total_sans_devise.xml", "aucun montant total de TVA n'est exprimé")],
    # ---------------- BR-CO-15
    F + "brco15_ecart.xml": [co_15_gap(F + "brco15_ecart.xml", "241.00", "240.00", "200.00", "40.00")],
    F + "brco15_devise_ecrite_autrement.xml": [
        co_15(F + "brco15_devise_ecrite_autrement.xml", "240.00", None,
              "Le montant total TTC ne peut pas être vérifié : le code de devise de la facture et celui du montant "
              "total de TVA désignent la même devise (EUR) mais ne sont pas écrits de la même façon, alors qu'ils "
              "doivent être identiques au caractère près.", CO_15_WRITING)],
    # ---------------- plusieurs erreurs : montant à payer absent et les six calculs en écart
    F + "lot4_multi_erreurs.xml": [
        absent(F + "lot4_multi_erreurs.xml", "payable"),
        co_10(F + "lot4_multi_erreurs.xml", "999.00", "200.00", "à la somme des montants nets des 2 lignes de facture"),
        reductions(F + "lot4_multi_erreurs.xml", False, "1.00", "10.00", ONE_ALLOWANCE),
        reductions(F + "lot4_multi_erreurs.xml", True, "1.00", "5.00", ONE_CHARGE),
        co_13(F + "lot4_multi_erreurs.xml", "500.00", "999.00",
              "la somme des lignes (999.00), diminuée des remises (1.00) et augmentée des charges (1.00)"),
        co_14(F + "lot4_multi_erreurs.xml", "1.00", "39.00", ONE_BREAKDOWN),
        co_15_gap(F + "lot4_multi_erreurs.xml", "600.00", "501.00", "500.00", "1.00")],
    # ---------------- fixtures des lots 1 et 2 (non modifiées) qui reçoivent une violation du lot 4
    # R18, lot 4 — attendu ajouté (avant : aucune violation) : aucun bloc de totaux — le montant total TTC et le montant
    # total hors TVA manquent ; la violation est publiée à l'emplacement du règlement.
    F + "gardes_sans_bloc_de_totaux.xml": [
        ("BR-CO-15", "BT-112", "Montant total TTC", "<ram:ApplicableHeaderTradeSettlement>",
         SUMMATION + "/ram:GrandTotalAmount", None, None,
         ("Le montant total TTC ne peut pas être vérifié : il est absent, de même que le montant total hors TVA.",
          COMPLETE_TOTALS))],
    # R18, lot 4 — attendu ajouté (avant : aucune violation) : aucune ventilation de TVA — la somme vaut zéro.
    F + "dt037_aucun_element_de_taxe.xml": [
        co_14(F + "dt037_aucun_element_de_taxe.xml", "40.00", "0.00",
              "à la somme des montants de TVA des ventilations de TVA (aucun montant de TVA)", currency=" EUR")],
})
# R18, lot 4 — attendus actualisés (avant : la liste ci-dessus, lot 1) : une violation du lot 4 s'ajoute à la suite.
#   - devise de la facture vide : aucun total de TVA ne correspond à un code vide ;
#   - une remise de niveau document, aucun total des remises.
EXPECTED[F + "br05_devise_vide.xml"] = EXPECTED[F + "br05_devise_vide.xml"] + [
    co_15_vat_totals(F + "br05_devise_vide.xml", "aucun montant total de TVA n'est exprimé", "code de devise vide")]
EXPECTED[F + "dt037_remises_et_autres_elements.xml"] = EXPECTED[F + "dt037_remises_et_autres_elements.xml"] + [
    reductions(F + "dt037_remises_et_autres_elements.xml", False, None,
               presence="qu'une remise est appliquée à l'ensemble de la facture")]
LOT4_RULES = ("BR-12", "BR-13", "BR-14", "BR-15", "BR-CO-10", "BR-CO-11", "BR-CO-12", "BR-CO-13", "BR-CO-14", "BR-CO-15")

# ================= LOT 5 — montant à payer, TVA des ventilations, listes de codes =================
# Textes écrits à la main d'après les gabarits et le contenu des fixtures. Les lignes sont lues dans le fichier,
# indépendamment du parser : n-ième ligne qui porte un texte, ou première ligne qui le porte après un repère.
def nth(fixture, text, occurrence=1):
    lines = (SYN / fixture).read_text(encoding="utf-8").split("\n")
    return [number for number, line in enumerate(lines, start=1) if text in line][occurrence - 1]


def after(fixture, anchor, text, occurrence=1):
    """Première ligne qui porte `text` à partir de la n-ième ligne qui porte `anchor`."""
    lines = (SYN / fixture).read_text(encoding="utf-8").split("\n")
    start = [number for number, line in enumerate(lines, start=1) if anchor in line][occurrence - 1]
    return [number for number, line in enumerate(lines, start=1) if number >= start and text in line][0]


BREAKDOWN = SETTLEMENT + "/ram:ApplicableTradeTax"
PAYABLE = ("BT-115", "Montant à payer")
VAT_AMOUNT = ("BT-117", "Montant de TVA de la ventilation")
CO_16_EQUAL_FIX = ("Vérifiez le montant total TTC et le montant à payer, puis corrigez la donnée erronée. Si un règlement "
                   "a déjà été reçu, indiquez le montant déjà payé. " + THEN_RERUN)
CO_16_PREPAID_FIX = ("Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la "
                     "donnée erronée. " + THEN_RERUN)
CO_16_ROUNDING_FIX = ("Vérifiez le montant total TTC et l'arrondi, puis corrigez le montant à payer ou la donnée "
                      "erronée. " + THEN_RERUN)
CO_16_BOTH_FIX = ("Vérifiez le montant total TTC, le montant déjà payé et l'arrondi, puis corrigez le montant à payer "
                  "ou la donnée erronée. " + THEN_RERUN)
CO_17_FIX = ("Vérifiez la base imposable, le taux et le montant de TVA de cette ventilation, puis corrigez la donnée "
             "erronée. " + THEN_RERUN)
S_09_FIX = ("Recalculez le montant de TVA de cette ventilation (base imposable × taux), puis corrigez le montant ou la "
            "donnée erronée. " + THEN_RERUN)
CO_17_ZERO_RATE = ("que son taux de TVA est de 0 %",
                   "Vérifiez le taux et le montant de TVA de cette ventilation, puis corrigez la donnée erronée. "
                   + THEN_RERUN)
CO_17_NO_RATE = ("qu'aucun taux de TVA n'est indiqué pour cette ventilation",
                 "Indiquez le taux de TVA de cette ventilation ou corrigez son montant de TVA, " + RELANCER)
CO_17_REGIME = ("que cette ventilation n'est pas rattachée au régime de la TVA ; son taux ne peut pas être pris en compte",
                "Indiquez « VAT » comme régime de taxe de cette ventilation, " + RELANCER)
COMPLETE_BREAKDOWN = "Complétez cette ventilation de TVA, " + RELANCER
CASE_GAP = "les majuscules et les minuscules sont distinguées"
SPACING_GAP = "le code est accompagné d'une espace insécable ou d'un autre caractère d'espacement"


def co_16(fixture, received, wanted, message, recommendation):
    """BR-CO-16, publiée à l'emplacement du montant à payer (ligne du montant, ou du bloc de totaux s'il manque)."""
    line = in_totals(fixture, "DuePayableAmount") if received is not None else in_totals(fixture)
    return ("BR-CO-16", *PAYABLE, line, SUMMATION + "/ram:DuePayableAmount", received, wanted, (message, recommendation))


def co_16_equal(fixture, received, inclusive):
    return co_16(fixture, received, inclusive,
                 f"Le montant à payer indiqué ({received}) ne correspond pas au montant total TTC ({inclusive}), alors "
                 "qu'aucun montant déjà payé ni arrondi n'est indiqué.", CO_16_EQUAL_FIX)


def co_16_missing(fixture, received, missing):
    return co_16(fixture, received, None, f"Le montant à payer ne peut pas être vérifié : {missing}.", COMPLETE_TOTALS)


def vat_amount(fixture, rule, received, wanted, message, recommendation):
    """BR-CO-17 ou BR-S-09, publiée à l'emplacement du montant de TVA de la ventilation de niveau document (ligne du
    montant ; s'il manque, ligne de la ventilation — la seconde du fichier, après celle de la ligne de facture)."""
    line = (nth(fixture, "<ram:CalculatedAmount") if received is not None
            else nth(fixture, "<ram:ApplicableTradeTax>", 2))
    return (rule, *VAT_AMOUNT, line, BREAKDOWN + "/ram:CalculatedAmount", received, wanted, (message, recommendation))


def vat_gap(fixture, rule, received, wanted, basis, rate):
    return vat_amount(fixture, rule, received, wanted,
                      f"Le montant de TVA de la ventilation de TVA ({received}) ne correspond pas à sa base imposable "
                      f"({basis}) multipliée par son taux ({rate} %), soit {wanted}.",
                      CO_17_FIX if rule == "BR-CO-17" else S_09_FIX)


def vat_missing(fixture, rule, received, missing):
    return vat_amount(fixture, rule, received, None,
                      f"Le montant de TVA de la ventilation de TVA ne peut pas être vérifié : {missing}.",
                      COMPLETE_BREAKDOWN)


def vat_not_zero(fixture, received, texts):
    reason, recommendation = texts
    return vat_amount(fixture, "BR-CO-17", received, None,
                      f"Le montant de TVA de la ventilation de TVA ({received}) n'est pas nul, alors {reason}.",
                      recommendation)


def coded(rule, term, field_name, line, xml_path, received, title, holder, name, quoted=None, gap=None):
    """Violation d'une règle de liste de codes : code hors liste, code vide (`received` None) ou code écrit
    autrement (`gap` : ce qui le sépare du code de la liste ; `quoted` : le code cité, sans son espacement)."""
    if received is None:
        texts = (f"{title} {holder} est vide, alors qu'un code de la liste des {name} est attendu.",
                 f"Indiquez un code de la liste des {name}, " + RELANCER)
    elif gap is not None:
        texts = (f"{title} « {quoted or received} » {holder} n'est pas écrit comme dans la liste des {name} : {gap}.",
                 f"Écrivez ce code exactement comme dans la liste des {name}, " + RELANCER)
    else:
        texts = (f"{title} « {received} » {holder} ne figure pas dans la liste des {name} admis.",
                 f"Remplacez-le par un code de la liste des {name}, " + RELANCER)
    return (rule, term, field_name, line, xml_path, received, None, texts)


def cl_01(fixture, received, **more):
    return coded("BR-CL-01", "BT-3", "Code de type de la facture", nth(fixture, "<ram:TypeCode"),
                 DOCUMENT + "/ram:TypeCode", received, "Le code de type", "de la facture", "codes de type de facture",
                 **more)


def cl_03(fixture, received, amount, occurrence=1, index="", **more):
    return coded("BR-CL-03", "", "Code de devise du montant de TVA", in_totals(fixture, "TaxTotalAmount", occurrence),
                 SUMMATION + "/ram:TaxTotalAmount" + index + "/@currencyID", received, "Le code de devise",
                 f"indiqué pour le montant total de TVA ({amount})", "codes de devise", **more)


def cl_04(fixture, received, **more):
    return coded("BR-CL-04", "BT-5", "Code de devise du document", nth(fixture, "<ram:InvoiceCurrencyCode"),
                 SETTLEMENT + "/ram:InvoiceCurrencyCode", received, "Le code de devise", "de la facture",
                 "codes de devise", **more)


AGREEMENT = TRANSACTION + "/ram:ApplicableHeaderTradeAgreement"
# partie -> (terme métier, emplacement du code de pays, désignation, rang du code de pays dans le fichier)
ADDRESSES = {
    "seller": ("BT-40", AGREEMENT + "/ram:SellerTradeParty/ram:PostalTradeAddress/ram:CountryID",
               "l'adresse du vendeur", 1),
    "buyer": ("BT-55", AGREEMENT + "/ram:BuyerTradeParty/ram:PostalTradeAddress/ram:CountryID",
              "l'adresse de l'acheteur", 2),
    "ship_to": ("BT-80", TRANSACTION + "/ram:ApplicableHeaderTradeDelivery/ram:ShipToTradeParty/ram:PostalTradeAddress"
                         "/ram:CountryID", "l'adresse de livraison", 3),
}


def cl_14(fixture, received, party, **more):
    term, xml_path, holder, rank = ADDRESSES[party]
    return coded("BR-CL-14", term, "Code de pays", nth(fixture, "<ram:CountryID", rank), xml_path, received,
                 "Le code de pays", "indiqué pour " + holder, "codes de pays", **more)


def cl_16(fixture, received, rank=None, **more):
    """`rank` : rang du moyen de paiement lorsque la facture en porte plusieurs (None : un seul)."""
    return coded("BR-CL-16", "BT-81", "Code du moyen de paiement",
                 after(fixture, "<ram:SpecifiedTradeSettlementPaymentMeans>", "<ram:TypeCode", rank or 1),
                 SETTLEMENT + "/ram:SpecifiedTradeSettlementPaymentMeans" + (f"[{rank}]" if rank else "") + "/ram:TypeCode",
                 received, "Le code", "du moyen de paiement" + (f" n° {rank}" if rank else ""),
                 "codes de moyen de paiement", **more)


def cl_17(fixture, received, **more):
    return coded("BR-CL-17", "BT-95", "Code de catégorie de TVA",
                 after(fixture, "<ram:CategoryTradeTax>", "<ram:CategoryCode"),
                 SETTLEMENT + "/ram:SpecifiedTradeAllowanceCharge/ram:CategoryTradeTax/ram:CategoryCode", received,
                 "Le code de catégorie de TVA",
                 "indiqué pour la remise ou charge n° 1 appliquée à l'ensemble de la facture",
                 "codes de catégorie de TVA", **more)


def cl_18(fixture, received, header, **more):
    """Code de catégorie de la TVA de la ligne de facture (première indication de TVA du fichier), ou de la
    ventilation de TVA de niveau document (la seconde)."""
    if header:
        term, xml_path, holder, rank = "BT-118", BREAKDOWN + "/ram:CategoryCode", "la ventilation de TVA", 2
    else:
        term, xml_path, holder, rank = ("BT-151", LINE_SETTLEMENT + "/ram:ApplicableTradeTax/ram:CategoryCode",
                                        "la ligne de facture n° 1", 1)
    return coded("BR-CL-18", term, "Code de catégorie de TVA",
                 after(fixture, "<ram:ApplicableTradeTax>", "<ram:CategoryCode", rank), xml_path, received,
                 "Le code de catégorie de TVA", "indiqué pour " + holder, "codes de catégorie de TVA", **more)


EXPECTED.update({
    # ---------------- BR-CO-16 : une formulation par branche ; la valeur attendue est le montant à payer calculé
    F + "brco16_ecart.xml": [co_16_equal(F + "brco16_ecart.xml", "250.00", "240.00")],
    F + "brco16_trois_decimales.xml": [co_16_equal(F + "brco16_trois_decimales.xml", "240.001", "240.00")],
    F + "brco16_ecart_acompte.xml": [
        co_16(F + "brco16_ecart_acompte.xml", "240.00", "200.00",
              "Le montant à payer indiqué (240.00) ne correspond pas au total TTC (240.00) diminué du montant déjà payé "
              "(40.00), soit 200.00.", CO_16_PREPAID_FIX)],
    F + "brco16_ecart_arrondi.xml": [
        co_16(F + "brco16_ecart_arrondi.xml", "240.00", "240.05",
              "Le montant à payer indiqué (240.00), une fois l'arrondi (0.05) retiré, s'établit à 239.95 et ne "
              "correspond pas au montant total TTC (240.00).", CO_16_ROUNDING_FIX)],
    F + "brco16_ecart_acompte_et_arrondi.xml": [
        co_16(F + "brco16_ecart_acompte_et_arrondi.xml", "200.00", "200.05",
              "Le montant à payer indiqué (200.00), une fois l'arrondi (0.05) retiré, s'établit à 199.95 et ne "
              "correspond pas au total TTC (240.00) diminué du montant déjà payé (40.00), soit 200.00.", CO_16_BOTH_FIX)],
    # ---------------- BR-S-09 et BR-CO-17 sur la ventilation de catégorie S : même constat, deux recommandations
    F + "brs09_ecart.xml": [
        vat_gap(F + "brs09_ecart.xml", "BR-CO-17", "45.00", "40.00", "200.00", "20"),
        vat_gap(F + "brs09_ecart.xml", "BR-S-09", "45.00", "40.00", "200.00", "20")],
    F + "brs09_ecart_exactement_un.xml": [
        vat_gap(F + "brs09_ecart_exactement_un.xml", "BR-S-09", "41.00", "40.00", "200.00", "20")],
    F + "brs09_arrondi_et_borne.xml": [
        vat_gap(F + "brs09_arrondi_et_borne.xml", "BR-S-09", "1.03", "0.03", "0.25", "10")],
    F + "brs09_base_absente.xml": [
        vat_missing(F + "brs09_base_absente.xml", "BR-CO-17", "40.00", "la base imposable est absente"),
        vat_missing(F + "brs09_base_absente.xml", "BR-S-09", "40.00", "la base imposable est absente")],
    F + "brs09_taux_absent.xml": [
        vat_not_zero(F + "brs09_taux_absent.xml", "40.00", CO_17_NO_RATE),
        vat_missing(F + "brs09_taux_absent.xml", "BR-S-09", "40.00", "le taux de TVA est absent")],
    F + "brs09_montant_absent.xml": [
        vat_missing(F + "brs09_montant_absent.xml", "BR-CO-17", None, "il est absent"),
        vat_missing(F + "brs09_montant_absent.xml", "BR-S-09", None, "il est absent")],
    F + "brs09_code_s_suivi_d_une_espace.xml": [
        vat_gap(F + "brs09_code_s_suivi_d_une_espace.xml", "BR-CO-17", "45.00", "40.00", "200.00", "20")],
    # ---------------- BR-CO-17 : taux nul, aucun taux, régime autre que la TVA
    F + "brco17_taux_nul_montant_non_nul.xml": [
        vat_not_zero(F + "brco17_taux_nul_montant_non_nul.xml", "5.00", CO_17_ZERO_RATE)],
    F + "brco17_sans_taux_montant_non_nul.xml": [
        vat_not_zero(F + "brco17_sans_taux_montant_non_nul.xml", "5.00", CO_17_NO_RATE)],
    F + "brco17_categorie_o_autre_regime.xml": [
        ("CII-DT-037", *TAX, ">GST<", HEADER_TAX_CODE, "GST", "VAT", dt_037("la ventilation de TVA n° 1", "GST")),
        vat_not_zero(F + "brco17_categorie_o_autre_regime.xml", "5.00", CO_17_REGIME)],
    # Ventilation captée par une règle antérieure : seule la règle du lot 1 sur le régime de taxe s'exprime.
    F + "brco17_categorie_l_captee.xml": [
        ("CII-DT-037", *TAX, ">vat<", HEADER_TAX_CODE, "vat", "VAT",
         dt_037_writing("la ventilation de TVA n° 1", "vat", CASE_GAP))],
    # ---------------- listes de codes : hors liste, vide, écrit autrement
    F + "brcl01_type_hors_liste.xml": [cl_01(F + "brcl01_type_hors_liste.xml", "999")],
    F + "brcl03_devise_tva_hors_liste.xml": [
        cl_03(F + "brcl03_devise_tva_hors_liste.xml", "EUX", "43.20", occurrence=2, index="[2]")],
    F + "brcl04_devise_hors_liste.xml": [
        cl_03(F + "brcl04_devise_hors_liste.xml", "EUX", "40.00"), cl_04(F + "brcl04_devise_hors_liste.xml", "EUX")],
    F + "brcl04_devise_hors_liste_sans_total_de_tva.xml": [
        cl_04(F + "brcl04_devise_hors_liste_sans_total_de_tva.xml", "EUX")],
    F + "brcl04_devise_minuscules.xml": [
        cl_03(F + "brcl04_devise_minuscules.xml", "eur", "40.00", gap=CASE_GAP),
        cl_04(F + "brcl04_devise_minuscules.xml", "eur", gap=CASE_GAP)],
    F + "brcl14_pays_hors_liste.xml": [cl_14(F + "brcl14_pays_hors_liste.xml", "XX", "seller")],
    F + "brcl14_pays_vide.xml": [cl_14(F + "brcl14_pays_vide.xml", None, "seller")],
    F + "brcl14_pays_partout.xml": [
        cl_14(F + "brcl14_pays_partout.xml", "fr", "seller", gap=CASE_GAP),
        cl_14(F + "brcl14_pays_partout.xml", "FR ", "buyer", quoted="FR", gap=SPACING_GAP),
        cl_14(F + "brcl14_pays_partout.xml", "ZZ", "ship_to")],
    F + "brcl16_moyens_hors_liste.xml": [
        cl_16(F + "brcl16_moyens_hors_liste.xml", "99", rank=1),
        cl_16(F + "brcl16_moyens_hors_liste.xml", "zzz", rank=2, gap=CASE_GAP)],
    F + "brcl17_categorie_remise_hors_liste.xml": [cl_17(F + "brcl17_categorie_remise_hors_liste.xml", "X")],
    F + "brcl18_categories_hors_liste.xml": [
        cl_18(F + "brcl18_categories_hors_liste.xml", "s", header=False, gap=CASE_GAP),
        cl_18(F + "brcl18_categories_hors_liste.xml", "X", header=True)],
    # ---------------- plusieurs erreurs : les dix règles du lot, dans l'ordre de la composition
    F + "lot5_multi_erreurs.xml": [
        co_16_equal(F + "lot5_multi_erreurs.xml", "300.00", "235.00"),
        vat_gap(F + "lot5_multi_erreurs.xml", "BR-CO-17", "45.00", "38.00", "190.00", "20"),
        vat_gap(F + "lot5_multi_erreurs.xml", "BR-S-09", "45.00", "38.00", "190.00", "20"),
        cl_01(F + "lot5_multi_erreurs.xml", "999"),
        cl_03(F + "lot5_multi_erreurs.xml", "EUX", "45.00"),
        cl_04(F + "lot5_multi_erreurs.xml", "EUX"),
        cl_14(F + "lot5_multi_erreurs.xml", "XX", "seller"),
        cl_16(F + "lot5_multi_erreurs.xml", "99"),
        cl_17(F + "lot5_multi_erreurs.xml", "X"),
        cl_18(F + "lot5_multi_erreurs.xml", "Y", header=False)],
    # ---------------- fixtures des lots 1 et 4 (non modifiées), sans violation avant le lot 5
    # R18, lot 5 — attendu ajouté (avant : aucune violation) : la ventilation, au taux 20, porte un montant de TVA nul.
    F + "brco15_ttc_egal_hors_tva.xml": [
        vat_gap(F + "brco15_ttc_egal_hors_tva.xml", "BR-CO-17", "0.00", "40.00", "200.00", "20"),
        vat_gap(F + "brco15_ttc_egal_hors_tva.xml", "BR-S-09", "0.00", "40.00", "200.00", "20")],
    # R18, lot 5 — attendu ajouté (avant : aucune violation) : sans régime de taxe, le taux de la ventilation n'est pas lu.
    F + "dt037_regime_absent.xml": [vat_not_zero(F + "dt037_regime_absent.xml", "40.00", CO_17_REGIME)],
})
# R18, lot 5 — attendus actualisés (avant : les listes ci-dessus, lots 1 et 4) : une violation du lot 5 s'ajoute à la suite.
#   - code de type vide ou fait d'espaces : un code vide ne figure pas dans la liste (aucune valeur lue n'est publiée) ;
#   - code de devise vide : même constat ;
#   - montant à payer ou montant total TTC absent : le montant à payer ne peut pas être vérifié ;
#   - ventilation au régime GST, ou au régime vide : son taux n'est pas lu, son montant de TVA devrait être nul.
for _name, _added in (
        (F + "br04_type_vide.xml", cl_01(F + "br04_type_vide.xml", None)),
        (F + "br04_type_espaces.xml", cl_01(F + "br04_type_espaces.xml", None)),
        (F + "br05_devise_vide.xml", cl_04(F + "br05_devise_vide.xml", None)),
        (F + "br14_total_ttc_absent.xml",
         co_16_missing(F + "br14_total_ttc_absent.xml", "240.00", "le montant total TTC est absent")),
        (F + "br15_montant_a_payer_absent.xml", co_16_missing(F + "br15_montant_a_payer_absent.xml", None, "il est absent")),
        (F + "lot4_multi_erreurs.xml", co_16_missing(F + "lot4_multi_erreurs.xml", None, "il est absent")),
        (F + "totaux_bloc_vide.xml",
         co_16_missing(F + "totaux_bloc_vide.xml", None, "il est absent, de même que le montant total TTC")),
        (F + "dt037_regime_autre.xml", vat_not_zero(F + "dt037_regime_autre.xml", "40.00", CO_17_REGIME)),
        (F + "dt037_regime_vide.xml", vat_not_zero(F + "dt037_regime_vide.xml", "40.00", CO_17_REGIME)),
        (F + "lot1_multi_erreurs.xml", vat_not_zero(F + "lot1_multi_erreurs.xml", "40.00", CO_17_REGIME))):
    EXPECTED[_name] = EXPECTED[_name] + [_added]
LOT5_RULES = ("BR-CO-16", "BR-CO-17", "BR-S-09", "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16", "BR-CL-17",
              "BR-CL-18")
LIST_TEMPLATE_IDS = ("cii.liste.hors_liste", "cii.liste.vide", "cii.liste.ecriture")


# ================= LOT 6 — parties de la facture, données des ventilations de TVA =================
# Textes écrits à la main d'après les gabarits et le contenu des fixtures ; lignes lues dans le fichier (repères).
SELLER = AGREEMENT + "/ram:SellerTradeParty"
BUYER = AGREEMENT + "/ram:BuyerTradeParty"
# règle -> (terme métier, titre de la carte, emplacement XML, (message, recommandation)) — gabarits repris de l'avoir
# (BR-06 à BR-10) et de la facture UBL (BR-11), tels quels.
PARTY_TEXTS = {
    "BR-06": ("BT-27", "Nom du vendeur", SELLER + "/ram:Name",
              ("Le nom du vendeur n'est pas renseigné.", "Indiquez le nom du vendeur (sa raison sociale), " + RELANCER)),
    "BR-07": ("BT-44", "Nom de l'acheteur", BUYER + "/ram:Name",
              ("Le nom de l'acheteur n'est pas renseigné.",
               "Indiquez le nom de l'acheteur (sa raison sociale), " + RELANCER)),
    "BR-08": ("BG-5", "Adresse postale du vendeur", SELLER + "/ram:PostalTradeAddress",
              ("L'adresse postale du vendeur est absente.", "Ajoutez l'adresse postale du vendeur, " + RELANCER)),
    "BR-09": ("BT-40", "Code pays du vendeur", SELLER + "/ram:PostalTradeAddress/ram:CountryID",
              ("Le pays du vendeur n'est pas renseigné dans son adresse.",
               "Renseignez le code du pays dans l'adresse du vendeur, " + RELANCER)),
    "BR-10": ("BG-8", "Adresse postale de l'acheteur", BUYER + "/ram:PostalTradeAddress",
              ("L'adresse postale de l'acheteur est absente.", "Ajoutez l'adresse postale de l'acheteur, " + RELANCER)),
    "BR-11": ("BT-55", "Code pays de l'acheteur", BUYER + "/ram:PostalTradeAddress/ram:CountryID",
              ("Le pays de l'acheteur n'est pas renseigné dans son adresse.",
               "Renseignez le code du pays dans l'adresse de l'acheteur, " + RELANCER)),
}


def party(rule, line):
    term, title, xml_path, texts = PARTY_TEXTS[rule]
    return (rule, term, title, line, xml_path, None, None, texts)


def seller(fixture):
    return nth(fixture, "<ram:SellerTradeParty>")


def buyer(fixture):
    return nth(fixture, "<ram:BuyerTradeParty>")


def agreement(fixture):
    return nth(fixture, "<ram:ApplicableHeaderTradeAgreement>")


# Ventilations : (terme métier, titre de la carte, élément) par règle.
BREAKDOWN_FIELDS = {
    "BR-45": ("BT-116", "Base imposable de la ventilation de TVA", "ram:BasisAmount"),
    "BR-46": ("BT-117", "Montant de TVA de la ventilation", "ram:CalculatedAmount"),
    "BR-47": ("BT-118", "Code de catégorie de TVA de la ventilation", "ram:CategoryCode"),
    "BR-48": ("BT-119", "Taux de TVA de la ventilation", "ram:RateApplicablePercent"),
}
REGIME_FIX = "Indiquez « VAT » comme régime de taxe de cette ventilation, " + RELANCER
BREAKDOWN_TEXTS = {
    "BR-45": ("La base imposable est absente de la {}.", "Ajoutez la base imposable de cette ventilation de TVA, " + RELANCER),
    "BR-46": ("Le montant de TVA est absent de la {}.", "Ajoutez le montant de TVA de cette ventilation de TVA, " + RELANCER),
    "BR-47": ("La catégorie de TVA n'est pas indiquée dans la {}.",
              "Indiquez le code de la catégorie de TVA de cette ventilation, " + RELANCER),
    "BR-48": ("Le taux de TVA est absent de la {}.",
              "Indiquez le taux de TVA de cette ventilation (seule une ventilation de catégorie O, « hors champ de la "
              "TVA », en est dispensée), " + RELANCER),
}
REGIME_TEXTS = {
    "BR-47": "La {} n'est pas rattachée au régime de la TVA.",
    "BR-48": "La {} n'est pas rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.",
}


def breakdown(fixture, rule, occurrence, rank=1, regime=False, received=None, present=False):
    """Violation d'une règle des ventilations. `rank` : rang de la ventilation de niveau document (la première
    indication de TVA du fichier est celle de la ligne) ; `regime` : formulation « régime » ; `present` : la donnée
    figure (la règle est publiée à son emplacement) — sinon à celui de la ventilation."""
    term, title, element = BREAKDOWN_FIELDS[rule]
    xml_path = BREAKDOWN + (f"[{rank}]" if rank > 1 else "") + "/" + element
    line = (after(fixture, "<ram:ApplicableTradeTax>", "<" + element, rank + 1) if present
            else nth(fixture, "<ram:ApplicableTradeTax>", rank + 1))
    if regime:
        texts = (REGIME_TEXTS[rule].format(occurrence), REGIME_FIX)
    else:
        message, recommendation = BREAKDOWN_TEXTS[rule]
        texts = (message.format(occurrence), recommendation)
    return (rule, term, title, line, xml_path, received, None, texts)


def not_vat(fixture, occurrence, received):
    """BR-47 et BR-48 sur une ventilation dont le régime n'est pas retenu comme TVA (catégorie et taux présents)."""
    return [breakdown(fixture, "BR-47", occurrence, regime=True, received=received, present=True),
            breakdown(fixture, "BR-48", occurrence, regime=True, received=received, present=True)]


S20 = "ventilation de TVA (catégorie « S », taux de 20 %)"
Z0 = "ventilation de TVA (catégorie « Z », taux de 0 %)"
EXPECTED.update({
    # ---------------- BR-06, BR-07 : nom non renseigné (ligne du nom, ou de la partie s'il manque)
    F + "br06_nom_vendeur_absent.xml": [party("BR-06", seller(F + "br06_nom_vendeur_absent.xml"))],
    F + "br06_nom_vendeur_vide.xml": [party("BR-06", after(F + "br06_nom_vendeur_vide.xml", "<ram:SellerTradeParty>",
                                                           "<ram:Name"))],
    F + "br06_nom_vendeur_espaces.xml": [party("BR-06", after(F + "br06_nom_vendeur_espaces.xml",
                                                              "<ram:SellerTradeParty>", "<ram:Name"))],
    F + "br06_nom_vendeur_commentaire_seul.xml": [party("BR-06", after(F + "br06_nom_vendeur_commentaire_seul.xml",
                                                                       "<ram:SellerTradeParty>", "<ram:Name"))],
    F + "br07_nom_acheteur_absent.xml": [party("BR-07", buyer(F + "br07_nom_acheteur_absent.xml"))],
    F + "br07_nom_acheteur_vide.xml": [party("BR-07", after(F + "br07_nom_acheteur_vide.xml", "<ram:BuyerTradeParty>",
                                                            "<ram:Name"))],
    # ---------------- BR-08 à BR-11 : adresse absente (ligne de la partie), code de pays absent ou vide
    F + "br08_adresse_vendeur_absente.xml": [party("BR-08", seller(F + "br08_adresse_vendeur_absente.xml")),
                                             party("BR-09", seller(F + "br08_adresse_vendeur_absente.xml"))],
    F + "br08_adresse_vendeur_vide.xml": [party("BR-09", after(F + "br08_adresse_vendeur_vide.xml",
                                                               "<ram:SellerTradeParty>", "<ram:PostalTradeAddress"))],
    F + "br08_adresse_du_representant_fiscal_seule.xml": [
        party("BR-08", seller(F + "br08_adresse_du_representant_fiscal_seule.xml")),
        party("BR-09", seller(F + "br08_adresse_du_representant_fiscal_seule.xml"))],
    F + "br09_pays_vendeur_absent.xml": [party("BR-09", after(F + "br09_pays_vendeur_absent.xml",
                                                              "<ram:SellerTradeParty>", "<ram:PostalTradeAddress"))],
    # Code vide : BR-CL-14 (code vide, liste des codes de pays) puis BR-09 (pays non renseigné) — deux phrases.
    F + "br09_pays_vendeur_espaces.xml": [cl_14(F + "br09_pays_vendeur_espaces.xml", None, "seller"),
                                          party("BR-09", nth(F + "br09_pays_vendeur_espaces.xml", "<ram:CountryID"))],
    F + "br10_adresse_acheteur_absente.xml": [party("BR-10", buyer(F + "br10_adresse_acheteur_absente.xml")),
                                              party("BR-11", buyer(F + "br10_adresse_acheteur_absente.xml"))],
    F + "br10_adresse_de_livraison_seule.xml": [party("BR-10", buyer(F + "br10_adresse_de_livraison_seule.xml")),
                                                party("BR-11", buyer(F + "br10_adresse_de_livraison_seule.xml"))],
    F + "br11_pays_acheteur_absent.xml": [party("BR-11", after(F + "br11_pays_acheteur_absent.xml",
                                                               "<ram:BuyerTradeParty>", "<ram:PostalTradeAddress"))],
    F + "br11_pays_acheteur_vide.xml": [cl_14(F + "br11_pays_acheteur_vide.xml", None, "buyer"),
                                        party("BR-11", nth(F + "br11_pays_acheteur_vide.xml", "<ram:CountryID", 2))],
    # Partie absente : ses trois règles, à la ligne de l'accord commercial.
    F + "br06_08_09_vendeur_absent.xml": [party(rule, agreement(F + "br06_08_09_vendeur_absent.xml"))
                                          for rule in ("BR-06", "BR-08", "BR-09")],
    F + "br07_10_11_acheteur_absent.xml": [party(rule, agreement(F + "br07_10_11_acheteur_absent.xml"))
                                           for rule in ("BR-07", "BR-10", "BR-11")],
    # ---------------- BR-45 à BR-48 : la ventilation est désignée par son rang, sa catégorie et son taux
    F + "br45_base_absente.xml": [breakdown(F + "br45_base_absente.xml", "BR-45", Z0)],
    F + "br46_montant_absent.xml": [vat_missing(F + "br46_montant_absent.xml", "BR-CO-17", None, "il est absent"),
                                    breakdown(F + "br46_montant_absent.xml", "BR-46", Z0)],
    F + "br46_montant_absent_deux_bases.xml": [breakdown(F + "br46_montant_absent_deux_bases.xml", "BR-46", S20)],
    F + "br47_categorie_absente.xml": [breakdown(F + "br47_categorie_absente.xml", "BR-47",
                                                 "ventilation de TVA (taux de 20 %)")],
    F + "br47_48_regime_minuscules_admis.xml": [
        ("CII-DT-037", *TAX, ">vat<", HEADER_TAX_CODE, "vat", "VAT",
         dt_037_writing("la ventilation de TVA n° 1", "vat", CASE_GAP))],
    F + "br47_48_deux_ventilations.xml": [
        breakdown(F + "br47_48_deux_ventilations.xml", "BR-47", "ventilation de TVA n° 2", rank=2),
        breakdown(F + "br47_48_deux_ventilations.xml", "BR-48", "ventilation de TVA n° 2", rank=2)],
    F + "br48_taux_absent_categorie_o_espace.xml": [
        breakdown(F + "br48_taux_absent_categorie_o_espace.xml", "BR-48",
                  "ventilation de TVA (catégorie « O » accompagnée d'espaces)")],
    F + "br48_taux_absent_categorie_o_minuscule.xml": [
        cl_18(F + "br48_taux_absent_categorie_o_minuscule.xml", "o", header=True, gap=CASE_GAP),
        breakdown(F + "br48_taux_absent_categorie_o_minuscule.xml", "BR-48", "ventilation de TVA (catégorie « o »)")],
    # ---------------- plusieurs erreurs : les dix règles du lot, après BR-CO-17 (montant de TVA absent)
    F + "lot6_multi_erreurs.xml": [
        vat_missing(F + "lot6_multi_erreurs.xml", "BR-CO-17", None, "il est absent"),
        party("BR-06", seller(F + "lot6_multi_erreurs.xml")),
        party("BR-07", after(F + "lot6_multi_erreurs.xml", "<ram:BuyerTradeParty>", "<ram:Name")),
        party("BR-08", seller(F + "lot6_multi_erreurs.xml")), party("BR-09", seller(F + "lot6_multi_erreurs.xml")),
        party("BR-10", buyer(F + "lot6_multi_erreurs.xml")), party("BR-11", buyer(F + "lot6_multi_erreurs.xml")),
        breakdown(F + "lot6_multi_erreurs.xml", "BR-45", Z0), breakdown(F + "lot6_multi_erreurs.xml", "BR-46", Z0),
        *not_vat(F + "lot6_multi_erreurs.xml", Z0, None)],
    # ---------------- fixture du lot 5 (non modifiée), sans violation avant le lot 6
    # R18, lot 6 — attendu ajouté (avant : aucune violation) : ventilation de catégorie E sans taux.
    F + "brco17_sans_taux.xml": [breakdown(F + "brco17_sans_taux.xml", "BR-48", "ventilation de TVA (catégorie « E »)")],
})
# R18, lot 6 — attendus actualisés (avant : les listes ci-dessus, lots 1 et 5) : une ou deux violations du lot 6
# s'ajoutent à la suite.
#   - code de pays du vendeur vide : BR-09, après BR-CL-14 ;
#   - ventilation sans base, sans montant de TVA ou sans taux : BR-45, BR-46 ou BR-48 ;
#   - ventilation au régime GST, absent, vide ou « VAT » entouré d'espaces : BR-47 et BR-48 (formulation « régime »),
#     la valeur lue telle qu'elle est écrite.
for _name, _added in (
        (F + "brcl14_pays_vide.xml", [party("BR-09", nth(F + "brcl14_pays_vide.xml", "<ram:CountryID"))]),
        (F + "brs09_base_absente.xml", [breakdown(F + "brs09_base_absente.xml", "BR-45", S20)]),
        (F + "brs09_montant_absent.xml", [breakdown(F + "brs09_montant_absent.xml", "BR-46", S20)]),
        (F + "brs09_taux_absent.xml", [breakdown(F + "brs09_taux_absent.xml", "BR-48",
                                                 "ventilation de TVA (catégorie « S »)")]),
        (F + "brco17_sans_taux_montant_non_nul.xml", [breakdown(F + "brco17_sans_taux_montant_non_nul.xml", "BR-48",
                                                                "ventilation de TVA (catégorie « E »)")]),
        (F + "brco17_categorie_o_autre_regime.xml", [
            breakdown(F + "brco17_categorie_o_autre_regime.xml", "BR-47", "ventilation de TVA (catégorie « O »)",
                      regime=True, received="GST", present=True),
            breakdown(F + "brco17_categorie_o_autre_regime.xml", "BR-48", "ventilation de TVA (catégorie « O »)",
                      regime=True, received="GST")]),
        (F + "dt037_regime_absent.xml", not_vat(F + "dt037_regime_absent.xml", S20, None)),
        (F + "dt037_regime_autre.xml", not_vat(F + "dt037_regime_autre.xml", S20, "GST")),
        (F + "dt037_regime_espaces.xml", not_vat(F + "dt037_regime_espaces.xml", S20, " VAT ")),
        (F + "dt037_regime_vide.xml", not_vat(F + "dt037_regime_vide.xml", S20, None)),
        (F + "lot1_multi_erreurs.xml", not_vat(F + "lot1_multi_erreurs.xml", S20, "GST"))):
    EXPECTED[_name] = EXPECTED[_name] + _added
LOT6_RULES = ("BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11", "BR-45", "BR-46", "BR-47", "BR-48")
LOT6_TEMPLATE_IDS = (
    "en16931.BR-06", "en16931.BR-07", "en16931.BR-08", "en16931.BR-09", "en16931.BR-10", "en16931.BR-11",
    "en16931.BR-45", "en16931.BR-47.absent", "en16931.BR-47.regime", "en16931.BR-48.regime",
    "en16931.BR-46", "en16931.BR-48.sans_taux")

# ================= LOT 7 — lignes de la facture, TVA au taux normal =================
# Textes écrits à la main d'après les gabarits et le contenu des fixtures ; lignes lues dans le fichier (repères).
LINE_ITEM = TRANSACTION + "/ram:IncludedSupplyChainTradeLineItem"
L1, L2 = "ligne de facture n° 1", "ligne de facture n° 2"
# règle -> (terme métier, titre de la carte, chemin relatif à la ligne) — gabarits de l'avoir et de la facture UBL.
LINE_FIELDS = {
    "BR-21": ("BT-126", "Identifiant de ligne", "ram:AssociatedDocumentLineDocument/ram:LineID"),
    "BR-22": ("BT-129", "Quantité facturée", "ram:SpecifiedLineTradeDelivery/ram:BilledQuantity"),
    "BR-23": ("BT-130", "Unité de mesure de la quantité facturée",
              "ram:SpecifiedLineTradeDelivery/ram:BilledQuantity/@unitCode"),
    "BR-24": ("BT-131", "Montant net de ligne",
              "ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount"),
    "BR-25": ("BT-153", "Nom de l'article", "ram:SpecifiedTradeProduct/ram:Name"),
    "BR-26": ("BT-146", "Prix net unitaire de l'article",
              "ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount"),
}
LINE_TEXTS = {
    ("BR-21", None): ("La {} n'a pas d'identifiant.", "Attribuez un identifiant à cette ligne, " + RELANCER),
    ("BR-22", None): ("La quantité est absente de la {}.", "Indiquez la quantité facturée sur cette ligne, " + RELANCER),
    ("BR-23", "absente"): ("L'unité de mesure de la quantité n'est pas indiquée sur la {}.",
                           "Indiquez le code de l'unité de mesure de la quantité facturée sur cette ligne, " + RELANCER),
    ("BR-23", "operande"): ("L'unité de mesure de la quantité n'est pas indiquée sur la {} : la quantité elle-même est "
                            "absente.",
                            "Indiquez la quantité facturée sur cette ligne, avec le code de son unité de mesure, " + RELANCER),
    ("BR-24", None): ("Le montant net est absent de la {}.", "Indiquez le montant net de cette ligne, " + RELANCER),
    ("BR-25", None): ("Le nom de l'article n'est pas renseigné sur la {}.",
                      "Indiquez le nom de l'article de cette ligne, " + RELANCER),
    ("BR-26", None): ("Le prix net unitaire de l'article est absent de la {}.",
                      "Indiquez le prix net unitaire de l'article de cette ligne, " + RELANCER),
}


def line_rule(fixture, rule, label=L1, rank=None, at=None, variant=None):
    """Violation d'une règle de ligne. `rank` : rang de la ligne lorsque la facture en porte plusieurs ; `at` :
    ligne XML de la donnée présente (vide) ou de la quantité — sinon celle de la ligne de facture."""
    term, title, relative = LINE_FIELDS[rule]
    message, recommendation = LINE_TEXTS[(rule, variant)]
    line = at if at is not None else nth(fixture, "<ram:IncludedSupplyChainTradeLineItem>", rank or 1)
    return (rule, term, title, line, LINE_ITEM + (f"[{rank}]" if rank else "") + "/" + relative, None, None,
            (message.format(label), recommendation))


BR_16 = ("Aucune ligne ne figure dans la facture.",
         "Ajoutez au moins une ligne de la facture décrivant un article ou une prestation facturés, avec sa quantité, "
         "son prix net et son montant net, " + RELANCER)
CO_18 = ("Aucune ventilation de TVA ne figure dans la facture.",
         "Ajoutez au récapitulatif de TVA de la facture au moins une ventilation (base imposable, montant de TVA, "
         "catégorie et taux), " + RELANCER)
S_01_TAIL = (" de la catégorie de TVA « taux normal » (code S), mais le récapitulatif de TVA de la facture ne contient "
             "aucune ventilation pour cette catégorie.")
S_01_FIX = ("Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), ou corrigez la "
            "catégorie de TVA indiquée si elle est erronée, " + RELANCER)
S_01_FIX_PLURAL = ("Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), ou "
                   "corrigez les catégories de TVA indiquées si elles sont erronées, " + RELANCER)
S_02_ABSENT = (" de la catégorie de TVA « taux normal » (code S), mais ni l'identifiant de TVA du vendeur, ni son "
               "identifiant fiscal, ni l'identifiant de TVA de son représentant fiscal n'est indiqué.")
S_02_ABSENT_FIX = ("Indiquez l'identifiant de TVA ou l'identifiant fiscal du vendeur, déclaré avec le code de schéma "
                   "« VA » ou « FC », ou l'identifiant de TVA de son représentant fiscal, déclaré avec le code « VA », "
                   + RELANCER)
S_02_SCHEME = (" de la catégorie de TVA « taux normal » (code S), mais aucun identifiant fiscal indiqué pour le vendeur "
               "ou pour son représentant fiscal n'est déclaré avec un code de schéma admis : « VA » ou « FC » pour le "
               "vendeur, « VA » pour son représentant fiscal ({}).")
S_02_SCHEME_FIX = ("Déclarez l'identifiant de TVA ou l'identifiant fiscal du vendeur avec le code de schéma « VA » ou "
                   "« FC », ou l'identifiant de TVA de son représentant fiscal avec le code « VA », " + RELANCER)
SELLER_ID = AGREEMENT + "/ram:SellerTradeParty/ram:SpecifiedTaxRegistration/ram:ID"


def br_16(fixture):
    return ("BR-16", "BG-25", "Lignes de la facture", nth(fixture, "<rsm:SupplyChainTradeTransaction>"),
            LINE_ITEM, None, None, BR_16)


def co_18(fixture):
    return ("BR-CO-18", "BG-23", "Ventilation de TVA", nth(fixture, "<ram:ApplicableHeaderTradeSettlement>"),
            BREAKDOWN, None, None, CO_18)


def s_01(fixture, origin, plural=False):
    return ("BR-S-01", "BT-118", "Ventilation de TVA de catégorie S", nth(fixture, "<ram:ApplicableHeaderTradeSettlement>"),
            BREAKDOWN, "S", None, (origin + (" relèvent" if plural else " relève") + S_01_TAIL,
                                   S_01_FIX_PLURAL if plural else S_01_FIX))


def s_02(fixture, concerned="La ligne de facture n° 1 relève", reading=None, received=None, at=None):
    """BR-S-02 : formulation « absent » (aucun identifiant), ou « schema » (`reading` : les codes lus)."""
    texts = ((concerned + S_02_ABSENT, S_02_ABSENT_FIX) if reading is None
             else (concerned + S_02_SCHEME.format(reading), S_02_SCHEME_FIX))
    return ("BR-S-02", "BT-31", "Identifiant de TVA du vendeur", at or nth(fixture, "<ram:SellerTradeParty>"),
            SELLER_ID, received, None, texts)


ALLOWANCE_ORIGIN = "la remise ou charge n° 1 appliquée à l'ensemble de la facture"
EXPECTED.update({
    # ---------------- BR-16 : aucune ligne (ligne de la transaction)
    F + "br16_aucune_ligne.xml": [br_16(F + "br16_aucune_ligne.xml")],
    # ---------------- BR-21 : identifiant absent (ligne de la ligne de facture), vide ou fait d'espaces (sa ligne)
    F + "br21_identifiant_absent.xml": [line_rule(F + "br21_identifiant_absent.xml", "BR-21")],
    F + "br21_identifiant_vide.xml": [line_rule(F + "br21_identifiant_vide.xml", "BR-21",
                                                at=nth(F + "br21_identifiant_vide.xml", "<ram:LineID"))],
    F + "br21_identifiant_espaces.xml": [line_rule(F + "br21_identifiant_espaces.xml", "BR-21",
                                                   at=nth(F + "br21_identifiant_espaces.xml", "<ram:LineID"))],
    F + "br21_seconde_ligne_sans_identifiant.xml": [
        line_rule(F + "br21_seconde_ligne_sans_identifiant.xml", "BR-21", L2, rank=2,
                  at=nth(F + "br21_seconde_ligne_sans_identifiant.xml", "<ram:LineID", 2))],
    # ---------------- BR-22 et BR-23 : quantité absente (les deux règles), unité absente (ligne de la quantité)
    F + "br22_quantite_absente.xml": [line_rule(F + "br22_quantite_absente.xml", "BR-22"),
                                      line_rule(F + "br22_quantite_absente.xml", "BR-23", variant="operande")],
    F + "br22_livraison_absente.xml": [line_rule(F + "br22_livraison_absente.xml", "BR-22"),
                                       line_rule(F + "br22_livraison_absente.xml", "BR-23", variant="operande")],
    F + "br23_unite_absente.xml": [line_rule(F + "br23_unite_absente.xml", "BR-23", variant="absente",
                                             at=nth(F + "br23_unite_absente.xml", "<ram:BilledQuantity"))],
    F + "br23_autre_attribut_seul.xml": [line_rule(F + "br23_autre_attribut_seul.xml", "BR-23", variant="absente",
                                                   at=nth(F + "br23_autre_attribut_seul.xml", "<ram:BilledQuantity"))],
    # ---------------- BR-24 : montant net absent, bloc de totaux de ligne absent
    F + "br24_montant_net_absent.xml": [line_rule(F + "br24_montant_net_absent.xml", "BR-24")],
    F + "br24_bloc_de_totaux_de_ligne_absent.xml": [line_rule(F + "br24_bloc_de_totaux_de_ligne_absent.xml", "BR-24")],
    # ---------------- BR-25 : article ou nom absent (ligne de la ligne de facture), nom vide (sa ligne)
    F + "br25_produit_absent.xml": [line_rule(F + "br25_produit_absent.xml", "BR-25")],
    F + "br25_nom_absent.xml": [line_rule(F + "br25_nom_absent.xml", "BR-25")],
    F + "br25_nom_vide.xml": [line_rule(F + "br25_nom_vide.xml", "BR-25", at=nth(F + "br25_nom_vide.xml", "<ram:Name"))],
    F + "br25_nom_commentaire_seul.xml": [line_rule(F + "br25_nom_commentaire_seul.xml", "BR-25",
                                                    at=nth(F + "br25_nom_commentaire_seul.xml", "<ram:Name"))],
    # ---------------- BR-26 : prix net absent
    F + "br26_prix_net_absent.xml": [line_rule(F + "br26_prix_net_absent.xml", "BR-26")],
    F + "br26_accord_de_ligne_absent.xml": [line_rule(F + "br26_accord_de_ligne_absent.xml", "BR-26")],
    F + "br26_prix_brut_seul.xml": [line_rule(F + "br26_prix_brut_seul.xml", "BR-26")],
    # ---------------- BR-CO-18 : une seule violation, pour une ligne comme pour deux
    F + "brco18_aucune_ventilation.xml": [co_18(F + "brco18_aucune_ventilation.xml")],
    F + "brco18_deux_lignes_aucune_ventilation.xml": [co_18(F + "brco18_deux_lignes_aucune_ventilation.xml")],
    # ---------------- BR-S-01 : l'élément qui déclare la catégorie S est cité
    F + "brs01_ligne_s_sans_ventilation_s.xml": [s_01(F + "brs01_ligne_s_sans_ventilation_s.xml", "La " + L1)],
    F + "brs01_remise_s_sans_ventilation_s.xml": [
        s_01(F + "brs01_remise_s_sans_ventilation_s.xml", "L" + ALLOWANCE_ORIGIN[1:])],
    F + "brs01_ligne_et_remise_s_sans_ventilation_s.xml": [
        s_01(F + "brs01_ligne_et_remise_s_sans_ventilation_s.xml", "La " + L1 + " et " + ALLOWANCE_ORIGIN, plural=True)],
    F + "brs01_ligne_s_autre_regime.xml": [
        ("CII-DT-037", *TAX, ">GST<", LINE_TAX_CODE, "GST", "VAT", dt_037("la TVA de la " + L1, "GST")),
        s_01(F + "brs01_ligne_s_autre_regime.xml", "La " + L1)],
    # La ventilation S satisfait BR-S-01 ; seule BR-47 est violée, sur la seconde ventilation (sans catégorie).
    F + "brs01_ventilation_s_et_ventilation_sans_categorie.xml": [
        breakdown(F + "brs01_ventilation_s_et_ventilation_sans_categorie.xml", "BR-47",
                  "ventilation de TVA n° 2 (taux de 0 %)", rank=2)],
    # ---------------- BR-S-02 : ce qui manque, ce qui a été lu, les lignes concernées
    F + "brs02_aucun_identifiant.xml": [s_02(F + "brs02_aucun_identifiant.xml")],
    F + "brs02_schema_autre.xml": [s_02(F + "brs02_schema_autre.xml", reading="code lu pour le vendeur : « VAT »",
                                        received="VAT")],
    F + "brs02_sans_schema.xml": [s_02(F + "brs02_sans_schema.xml",
                                       reading="un identifiant sans code de schéma pour le vendeur")],
    F + "brs02_schema_minuscules.xml": [s_02(F + "brs02_schema_minuscules.xml", reading="code lu pour le vendeur : « va »",
                                             received="va")],
    F + "brs02_representant_fc.xml": [s_02(F + "brs02_representant_fc.xml",
                                           reading="code lu pour son représentant fiscal : « FC »", received="FC")],
    F + "brs02_deux_lignes.xml": [s_02(F + "brs02_deux_lignes.xml", "Les lignes de facture n° 1 et 2 relèvent")],
    F + "brs02_regime_minuscules.xml": [
        ("CII-DT-037", *TAX, ">vat<", LINE_TAX_CODE, "vat", "VAT", dt_037_writing("la TVA de la " + L1, "vat", CASE_GAP)),
        s_02(F + "brs02_regime_minuscules.xml")],
    F + "brs02_regime_espaces.xml": [
        ("CII-DT-037", *TAX, "> VAT <", LINE_TAX_CODE, " VAT ", "VAT",
         dt_037_writing("la TVA de la " + L1, "VAT", "le code est accompagné d'espaces ou d'un autre caractère "
                                                     "d'espacement"))],
    # ---------------- plusieurs erreurs : neuf règles du lot
    F + "lot7_multi_erreurs.xml": [
        line_rule(F + "lot7_multi_erreurs.xml", "BR-21", at=nth(F + "lot7_multi_erreurs.xml", "<ram:LineID")),
        line_rule(F + "lot7_multi_erreurs.xml", "BR-22"),
        line_rule(F + "lot7_multi_erreurs.xml", "BR-23", variant="operande"),
        line_rule(F + "lot7_multi_erreurs.xml", "BR-24"), line_rule(F + "lot7_multi_erreurs.xml", "BR-25"),
        line_rule(F + "lot7_multi_erreurs.xml", "BR-26"), co_18(F + "lot7_multi_erreurs.xml"),
        s_01(F + "lot7_multi_erreurs.xml", "La " + L1), s_02(F + "lot7_multi_erreurs.xml")],
})
# R18, lot 7 — attendus actualisés (avant : les listes ci-dessus, lots 1, 4, 5 et 6) : une violation du lot 7 s'ajoute à la
# suite.
#   - vendeur absent : BR-S-02 (à la ligne de l'accord commercial) ;
#   - aucune ventilation dont le code vaut exactement « S » pour une ligne de catégorie S : BR-S-01 ;
#   - aucune ligne : BR-16 ; une ligne sans montant net : BR-24 ; aucune ventilation : BR-CO-18.
for _name, _added in (
        (F + "br06_08_09_vendeur_absent.xml", [s_02(F + "br06_08_09_vendeur_absent.xml",
                                                    at=agreement(F + "br06_08_09_vendeur_absent.xml"))]),
        (F + "br47_categorie_absente.xml", [s_01(F + "br47_categorie_absente.xml", "La " + L1)]),
        (F + "brs09_code_s_suivi_d_une_espace.xml", [s_01(F + "brs09_code_s_suivi_d_une_espace.xml", "La " + L1)]),
        (F + "brco10_aucune_ligne.xml", [br_16(F + "brco10_aucune_ligne.xml")]),
        (F + "brco10_ecart_montants_multiples.xml", [line_rule(F + "brco10_ecart_montants_multiples.xml", "BR-24", L2,
                                                               rank=2)]),
        (F + "dt037_aucun_element_de_taxe.xml", [co_18(F + "dt037_aucun_element_de_taxe.xml")])):
    EXPECTED[_name] = EXPECTED[_name] + _added
LOT7_RULES = ("BR-16", "BR-21", "BR-22", "BR-23", "BR-24", "BR-25", "BR-26", "BR-CO-18", "BR-S-01", "BR-S-02")
LOT7_TEMPLATE_IDS = (
    "en16931.BR-21", "en16931.BR-22.facture", "en16931.BR-23.absente", "en16931.BR-23.operande", "en16931.BR-24",
    "en16931.BR-25", "en16931.BR-26", "en16931.BR-CO-18",
    "en16931.BR-16", "en16931.BR-S-01.origine", "en16931.BR-S-01.origines", "en16931.BR-S-02.absent",
    "en16931.BR-S-02.schema")

# ================= LOT 8 — remises et charges de niveau document, moyens de paiement, base au taux normal =================
# Textes écrits à la main d'après les gabarits et le contenu des fixtures ; lignes lues dans le fichier (repères).
ALLOWANCE_ITEM = SETTLEMENT + "/ram:SpecifiedTradeAllowanceCharge"
PAYMENT_MEANS = SETTLEMENT + "/ram:SpecifiedTradeSettlementPaymentMeans"
# règle -> (terme métier, titre de la carte, chemin relatif à la remise ou à la charge).
DOCUMENT_LEVEL_FIELDS = {
    "BR-31": ("BT-92", "Montant de la remise de niveau document", "ram:ActualAmount"),
    "BR-32": ("BT-95", "Code de catégorie de TVA de la remise de niveau document", "ram:CategoryTradeTax/ram:CategoryCode"),
    "BR-33": ("BT-97", "Motif de la remise de niveau document", "ram:Reason"),
    "BR-36": ("BT-99", "Montant de la charge de niveau document", "ram:ActualAmount"),
    "BR-37": ("BT-102", "Code de catégorie de TVA de la charge de niveau document", "ram:CategoryTradeTax/ram:CategoryCode"),
    "BR-38": ("BT-104", "Motif de la charge de niveau document", "ram:Reason"),
}
DOCUMENT_LEVEL_TEXTS = {
    ("BR-31", None): ("Le montant de la {} n'est pas indiqué.", "Indiquez le montant de cette remise, " + RELANCER),
    ("BR-32", "absente"): ("La catégorie de TVA n'est pas indiquée pour la {}.",
                           "Indiquez le code de la catégorie de TVA de cette remise, " + RELANCER),
    ("BR-32", "regime"): ("La catégorie de TVA de la {} n'est pas rattachée au régime de la TVA.",
                          "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette remise, " + RELANCER),
    ("BR-33", None): ("Le motif de la {} n'est pas indiqué.", "Indiquez le motif de cette remise, ou le code de ce motif, "
                      + RELANCER),
    ("BR-36", None): ("Le montant de la {} n'est pas indiqué.", "Indiquez le montant de cette charge, " + RELANCER),
    ("BR-37", "absente"): ("La catégorie de TVA n'est pas indiquée pour la {}.",
                           "Indiquez le code de la catégorie de TVA de cette charge, " + RELANCER),
    ("BR-37", "regime"): ("La catégorie de TVA de la {} n'est pas rattachée au régime de la TVA.",
                          "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette charge, " + RELANCER),
    ("BR-38", None): ("Le motif de la {} n'est pas indiqué.", "Indiquez le motif de cette charge, ou le code de ce motif, "
                      + RELANCER),
}
R1 = "remise appliquée à l'ensemble de la facture"
C1 = "charge appliquée à l'ensemble de la facture"


def document_level(fixture, rule, label, rank=None, variant=None, received=None, at_code=False):
    """Violation d'une règle des remises et des charges de niveau document. `rank` : rang du bloc parmi les remises et
    charges du règlement, lorsqu'il y en a plusieurs ; `at_code` : la règle est publiée à l'emplacement du code de
    catégorie (présent une fois) — sinon à la ligne du bloc."""
    term, title, relative = DOCUMENT_LEVEL_FIELDS[rule]
    message, recommendation = DOCUMENT_LEVEL_TEXTS[(rule, variant)]
    block = nth(fixture, "<ram:SpecifiedTradeAllowanceCharge>", rank or 1)
    line = after(fixture, "<ram:SpecifiedTradeAllowanceCharge>", "<ram:CategoryCode", rank or 1) if at_code else block
    return (rule, term, title, line, ALLOWANCE_ITEM + (f"[{rank}]" if rank else "") + "/" + relative, received, None,
            (message.format(label), recommendation))


BR_49 = ("Le code du {} n'est pas indiqué.",
         "Indiquez le code de ce moyen de paiement, choisi dans la liste des codes de moyen de paiement, " + RELANCER)
BR_50 = ("Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement ({}).",
         "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), " + RELANCER)


def br_49(fixture, rank=None):
    """BR-49, à la ligne du moyen de paiement ; `rank` : son rang lorsque la facture en porte plusieurs."""
    label = "moyen de paiement" + (f" n° {rank}" if rank else "")
    return ("BR-49", "BT-81", "Code du moyen de paiement", nth(fixture, "<ram:SpecifiedTradeSettlementPaymentMeans>", rank or 1),
            PAYMENT_MEANS + (f"[{rank}]" if rank else "") + "/ram:TypeCode", None, None,
            (BR_49[0].format(label), BR_49[1]))


def br_50(fixture, code="30", rank=None, iban=True, occurrence=None):
    """BR-50, à la ligne de l'IBAN s'il figure (`occurrence` : son rang dans le fichier, par défaut celui du moyen de
    paiement), sinon à celle du compte du bénéficiaire."""
    label = f"moyen de paiement de code « {code} »" if rank is None else f"moyen de paiement n° {rank}, de code « {code} »"
    line = (nth(fixture, "<ram:IBANID", occurrence or rank or 1) if iban
            else nth(fixture, "<ram:PayeePartyCreditorFinancialAccount>"))
    return ("BR-50", "BT-84", "Identifiant du compte de paiement", line,
            PAYMENT_MEANS + (f"[{rank}]" if rank else "") + "/ram:PayeePartyCreditorFinancialAccount/ram:IBANID",
            None, None, (BR_50[0].format(label), BR_50[1]))


S_08_GAP_FIX = ("Vérifiez le montant net des lignes, les remises et les charges soumis à ce taux, puis corrigez la base "
                "imposable de cette ventilation ou la donnée erronée. " + THEN_RERUN)
S_08_NO_ORIGIN_FIX = ("Vérifiez le taux de TVA des lignes, des remises et des charges, ainsi que celui de cette "
                      "ventilation, puis corrigez la donnée erronée. " + THEN_RERUN)


def s_08(fixture, received, wanted=None, detail=None, rate="20", rank=None):
    """BR-S-08, à l'emplacement de la base imposable de la ventilation de niveau document (sa ligne ; si elle manque,
    celle de la ventilation). `detail` None et `wanted` : ventilation sans origine ; `received` None : base absente ;
    `rank` : rang de la ventilation lorsqu'il y en a plusieurs."""
    lines = (SYN / fixture).read_text(encoding="utf-8").split("\n")
    start = [n for n, line in enumerate(lines, start=1) if "<ram:ApplicableHeaderTradeSettlement>" in line][0]
    tax = [n for n, line in enumerate(lines, start=1) if n > start and "<ram:ApplicableTradeTax>" in line][(rank or 1) - 1]
    basis = [n for n, line in enumerate(lines, start=1) if n > tax and "<ram:BasisAmount" in line][:1]
    label = "ventilation de TVA" + (f" n° {rank}" if rank else "")
    if received is None:
        texts = (f"La base imposable de la {label} ne peut pas être vérifiée : elle est absente.", COMPLETE_BREAKDOWN)
    elif detail is None:
        texts = (f"La {label} porte sur la catégorie de TVA « taux normal » (code S) au taux de {rate} %, mais aucune "
                 "ligne, remise ou charge de cette catégorie n'est soumise à ce taux.", S_08_NO_ORIGIN_FIX)
    else:
        texts = (f"La base imposable de la {label} ({received}), au taux de {rate} %, ne correspond pas au montant "
                 f"soumis à ce taux, soit {wanted} ({detail}).", S_08_GAP_FIX)
    return ("BR-S-08", "BT-116", "Base imposable de la ventilation de TVA", basis[0] if received is not None else tax,
            BREAKDOWN + (f"[{rank}]" if rank else "") + "/ram:BasisAmount", received, wanted, texts)


ALLOWANCE_TAX_CODE = ALLOWANCE_ITEM + "/ram:CategoryTradeTax/ram:TypeCode"
ALLOWANCE_TAX_HOLDER = "la catégorie de TVA de la remise ou charge n° 1 appliquée à l'ensemble de la facture"
LINES_200 = "somme des lignes : 200.00"
EXPECTED.update({
    # ---------------- BR-31 à BR-33 : la remise est désignée, avec son montant lorsqu'elle en porte un
    F + "br31_montant_absent.xml": [document_level(F + "br31_montant_absent.xml", "BR-31", R1)],
    F + "br32_categorie_absente.xml": [document_level(F + "br32_categorie_absente.xml", "BR-32", R1 + " (10.00)",
                                                      variant="absente")],
    F + "br32_categorie_sans_code.xml": [document_level(F + "br32_categorie_sans_code.xml", "BR-32", R1 + " (10.00)",
                                                        variant="absente")],
    F + "br32_regime_absent.xml": [document_level(F + "br32_regime_absent.xml", "BR-32", R1 + " (10.00)",
                                                  variant="regime", at_code=True)],
    F + "br32_regime_minuscules.xml": [
        ("CII-DT-037", *TAX, ">vat<", ALLOWANCE_TAX_CODE, "vat", "VAT",
         dt_037_writing(ALLOWANCE_TAX_HOLDER, "vat", CASE_GAP))],
    F + "br32_regime_entoure_d_espaces.xml": [
        ("CII-DT-037", *TAX, "> VAT <", ALLOWANCE_TAX_CODE, " VAT ", "VAT",
         dt_037_writing(ALLOWANCE_TAX_HOLDER, "VAT", "le code est accompagné d'espaces ou d'un autre caractère "
                                                     "d'espacement")),
        document_level(F + "br32_regime_entoure_d_espaces.xml", "BR-32", R1 + " (10.00)", variant="regime",
                       received=" VAT ", at_code=True)],
    F + "br32_code_vide.xml": [cl_17(F + "br32_code_vide.xml", None)],
    F + "br33_motif_absent.xml": [document_level(F + "br33_motif_absent.xml", "BR-33", R1 + " (10.00)")],
    # ---------------- BR-36 à BR-38 : la charge est désignée de même
    F + "br36_montant_absent.xml": [document_level(F + "br36_montant_absent.xml", "BR-36", C1)],
    F + "br37_categorie_absente.xml": [document_level(F + "br37_categorie_absente.xml", "BR-37", C1 + " (5.00)",
                                                      variant="absente")],
    F + "br37_regime_absent.xml": [document_level(F + "br37_regime_absent.xml", "BR-37", C1 + " (5.00)",
                                                  variant="regime", at_code=True)],
    F + "br37_regime_autre.xml": [
        ("CII-DT-037", *TAX, ">GST<", ALLOWANCE_TAX_CODE, "GST", "VAT", dt_037(ALLOWANCE_TAX_HOLDER, "GST")),
        document_level(F + "br37_regime_autre.xml", "BR-37", C1 + " (5.00)", variant="regime", received="GST",
                       at_code=True)],
    F + "br38_motif_absent.xml": [document_level(F + "br38_motif_absent.xml", "BR-38", C1 + " (5.00)")],
    # Deux remises : la seconde est désignée par son rang parmi les remises ; une seule charge : sans rang.
    F + "br33_38_deux_remises_une_charge.xml": [
        document_level(F + "br33_38_deux_remises_une_charge.xml", "BR-33", "2e " + R1 + " (5.00)", rank=2),
        document_level(F + "br33_38_deux_remises_une_charge.xml", "BR-38", C1 + " (7.50)", rank=3)],
    # ---------------- BR-49 : code absent (présent et vide : c'est BR-CL-16 qui le dit)
    F + "br49_code_absent.xml": [br_49(F + "br49_code_absent.xml")],
    F + "br49_code_vide.xml": [cl_16(F + "br49_code_vide.xml", None)],
    F + "br49_second_moyen_sans_code.xml": [br_49(F + "br49_second_moyen_sans_code.xml", rank=2)],
    # ---------------- BR-50 : compte d'un virement sans identifiant
    F + "br50_compte_sans_identifiant.xml": [br_50(F + "br50_compte_sans_identifiant.xml", iban=False)],
    F + "br50_iban_vide.xml": [br_50(F + "br50_iban_vide.xml")],
    F + "br50_iban_espaces.xml": [br_50(F + "br50_iban_espaces.xml")],
    F + "br50_code_58_sans_identifiant.xml": [br_50(F + "br50_code_58_sans_identifiant.xml", "58")],
    F + "br50_deux_moyens_second_en_defaut.xml": [br_50(F + "br50_deux_moyens_second_en_defaut.xml", "58", rank=2)],
    # ---------------- BR-S-08 : base indiquée, taux, base recalculée et ses opérandes (sommes arrondies à part)
    F + "brs08_ecart.xml": [s_08(F + "brs08_ecart.xml", "210.00", "200.00", LINES_200)],
    F + "brs08_sans_taux.xml": [
        vat_not_zero(F + "brs08_sans_taux.xml", "40.00", CO_17_NO_RATE),
        vat_missing(F + "brs08_sans_taux.xml", "BR-S-09", "40.00", "le taux de TVA est absent"),
        breakdown(F + "brs08_sans_taux.xml", "BR-48", "ventilation de TVA (catégorie « S »)")],
    F + "brs08_sans_origine.xml": [s_08(F + "brs08_sans_origine.xml", "200.00", "0.00")],
    F + "brs08_deux_taux_ecart.xml": [s_08(F + "brs08_deux_taux_ecart.xml", "90.00", "100.00",
                                           "somme des lignes : 100.00", rate="10", rank=2)],
    F + "brs08_arrondi_separe_ecart.xml": [s_08(F + "brs08_arrondi_separe_ecart.xml", "200.00", "199.99",
                                                LINES_200 + ", remises : 0.01")],
    F + "brs08_ecart_remises_et_charges.xml": [s_08(F + "brs08_ecart_remises_et_charges.xml", "200.00", "192.50",
                                                    LINES_200 + ", charges : 7.50, remises : 15.00")],
    # BR-S-08 satisfaite : elle lit les montants des lignes, des remises et des charges, pas les totaux déclarés.
    F + "brs08_base_suit_les_lignes.xml": [co_10(F + "brs08_base_suit_les_lignes.xml", "210.00", "200.00",
                                                 "au montant net de la ligne de facture")],
    F + "brs08_aucune_ligne_base_nulle.xml": [br_16(F + "brs08_aucune_ligne_base_nulle.xml")],
    F + "brs08_remise_s_total_des_remises_faux.xml": [
        reductions(F + "brs08_remise_s_total_des_remises_faux.xml", False, "12.00", "10.00", ONE_ALLOWANCE)],
    F + "brs08_charge_s_total_des_charges_faux.xml": [
        reductions(F + "brs08_charge_s_total_des_charges_faux.xml", True, "6.00", "5.00", ONE_CHARGE)],
    # ---------------- plusieurs erreurs : les neuf règles du lot
    F + "lot8_multi_erreurs.xml": [
        document_level(F + "lot8_multi_erreurs.xml", "BR-31", R1, rank=1),
        document_level(F + "lot8_multi_erreurs.xml", "BR-32", R1, rank=1, variant="absente"),
        document_level(F + "lot8_multi_erreurs.xml", "BR-33", R1, rank=1),
        document_level(F + "lot8_multi_erreurs.xml", "BR-36", C1, rank=2),
        document_level(F + "lot8_multi_erreurs.xml", "BR-37", C1, rank=2, variant="absente"),
        document_level(F + "lot8_multi_erreurs.xml", "BR-38", C1, rank=2),
        br_49(F + "lot8_multi_erreurs.xml", rank=1),
        br_50(F + "lot8_multi_erreurs.xml", "58", rank=2, occurrence=1),   # le premier moyen de paiement n'a pas de compte
        s_08(F + "lot8_multi_erreurs.xml", "210.00", "200.00", LINES_200)],
})
# R18, lot 8 — attendus actualisés (avant : les listes ci-dessus, lots 1 à 7 ; une fixture sans violation n'y figurait pas) :
# une violation du lot 8 s'ajoute à la suite.
#   - BR-S-08 : base de la ventilation « S » au taux 20 différente de la somme recalculée (aucune ligne, ligne sans montant
#     net ou de montant nul, catégorie de ligne écrite autrement, remise hors de la catégorie S, base qui ne suit ni la
#     ligne, ni les remises ou charges « S » au taux 20 ; deux ventilations « S » au même taux, chacune comparée à toute la
#     somme ; base absente) ;
#   - BR-32 : catégorie de TVA de la remise au régime « TVA ».
REMISE_10 = LINES_200 + ", remises : 10.00"
for _name, _added in (
        (F + "br16_aucune_ligne.xml", [s_08(F + "br16_aucune_ligne.xml", "200.00", "0.00")]),
        (F + "br24_bloc_de_totaux_de_ligne_absent.xml",
         [s_08(F + "br24_bloc_de_totaux_de_ligne_absent.xml", "200.00", "0.00", "somme des lignes : 0.00")]),
        (F + "br24_montant_net_absent.xml", [s_08(F + "br24_montant_net_absent.xml", "200.00", "0.00",
                                                  "somme des lignes : 0.00")]),
        (F + "br24_montant_net_nul.xml", [s_08(F + "br24_montant_net_nul.xml", "200.00", "0.00", "somme des lignes : 0.00")]),
        (F + "brcl17_categorie_remise_hors_liste.xml", [s_08(F + "brcl17_categorie_remise_hors_liste.xml", "190.00",
                                                             "200.00", LINES_200)]),
        (F + "brcl_codes_entoures_d_espaces.xml", [s_08(F + "brcl_codes_entoures_d_espaces.xml", "200.00", "0.00")]),
        (F + "brco10_arrondi_au_centime_inferieur.xml", [s_08(F + "brco10_arrondi_au_centime_inferieur.xml", "100.12",
                                                              "100.13", "somme des lignes : 100.13")]),
        (F + "brco10_aucune_ligne.xml", [s_08(F + "brco10_aucune_ligne.xml", "200.00", "0.00")]),
        (F + "brco10_ecart.xml", [s_08(F + "brco10_ecart.xml", "210.00", "200.00", LINES_200)]),
        (F + "brco11_ecart.xml", [s_08(F + "brco11_ecart.xml", "188.00", "190.00", REMISE_10)]),
        (F + "brco11_remise_deux_montants.xml", [s_08(F + "brco11_remise_deux_montants.xml", "187.00", "190.00",
                                                      REMISE_10 + ", premier montant indiqué pour chaque remise ou charge")]),
        (F + "brco11_total_absent_avec_remise.xml", [s_08(F + "brco11_total_absent_avec_remise.xml", "200.00", "190.00",
                                                          REMISE_10)]),
        (F + "brco11_total_sans_remise.xml", [s_08(F + "brco11_total_sans_remise.xml", "195.00", "200.00", LINES_200)]),
        (F + "brco12_ecart.xml", [s_08(F + "brco12_ecart.xml", "206.00", "205.00", LINES_200 + ", charges : 5.00")]),
        (F + "brco12_total_absent_avec_charges.xml", [s_08(F + "brco12_total_absent_avec_charges.xml", "200.00",
                                                           "207.50", LINES_200 + ", charges : 7.50")]),
        (F + "brco12_total_sans_charge.xml", [s_08(F + "brco12_total_sans_charge.xml", "203.00", "200.00", LINES_200)]),
        (F + "brco14_arrondi_demi_centime.xml", [
            s_08(F + "brco14_arrondi_demi_centime.xml", "100.00", "200.00", LINES_200, rank=1),
            s_08(F + "brco14_arrondi_demi_centime.xml", "100.00", "200.00", LINES_200, rank=2)]),
        (F + "brs01_ventilation_s_sans_ligne_s.xml", [s_08(F + "brs01_ventilation_s_sans_ligne_s.xml", "200.00", "0.00")]),
        (F + "brs09_base_absente.xml", [s_08(F + "brs09_base_absente.xml", None)]),
        (F + "lot5_multi_erreurs.xml", [s_08(F + "lot5_multi_erreurs.xml", "190.00", "0.00")]),
        (F + "dt037_remises_et_autres_elements.xml", [
            ("BR-32", "BT-95", "Code de catégorie de TVA de la remise de niveau document",
             after(F + "dt037_remises_et_autres_elements.xml", ">TVA<", "<ram:CategoryCode"),
             ALLOWANCE_ITEM + "/ram:CategoryTradeTax/ram:CategoryCode", "TVA", None,
             (DOCUMENT_LEVEL_TEXTS[("BR-32", "regime")][0].format(R1 + " (0.00)"),
              DOCUMENT_LEVEL_TEXTS[("BR-32", "regime")][1]))])):
    EXPECTED[_name] = EXPECTED.get(_name, []) + _added
LOT8_RULES = ("BR-31", "BR-32", "BR-33", "BR-36", "BR-37", "BR-38", "BR-49", "BR-50", "BR-S-08")
LOT8_TEMPLATE_IDS = (
    "en16931.BR-32.absente", "en16931.BR-32.regime", "en16931.BR-33", "en16931.BR-37.absente", "en16931.BR-37.regime",
    "en16931.BR-38", "en16931.BR-50", "en16931.BR-S-08.ecart", "en16931.BR-S-08.sans_origine",
    "en16931.BR-S-08.operande",
    "en16931.BR-31", "en16931.BR-36", "en16931.BR-49")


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
    # R18, lot 2 — attendu actualisé (avant : 13 formulations atteignables) : le gabarit commun des gardes s'ajoute.
    # R18, lot 4 — attendu actualisé (avant : 14 formulations atteignables) : 33, avec les dix-neuf formulations du lot 4, toutes
    # publiées par une fixture.
    # R18, lot 5 — attendu actualisé (avant : 33 formulations atteignables) : 48, avec les quinze formulations du lot 5 (douze
    # reprises, trois propres aux listes de codes), toutes publiées par une fixture.
    # R18, lot 6 — attendu actualisé (avant : 48 formulations atteignables) : 60, avec les douze formulations du lot 6 (dix
    # reprises, deux propres à la facture CII), toutes publiées par une fixture.
    # R18, lot 7 — attendu actualisé (avant : 60 formulations atteignables) : 73, avec les treize formulations du lot 7 (huit
    # reprises, cinq propres à la facture CII), toutes publiées par une fixture.
    # R18, lot 8 — attendu actualisé (avant : 73 formulations atteignables) : 86, avec les treize formulations du lot 8 (dix
    # reprises, trois propres à la facture CII), toutes publiées par une fixture.
    assert set(spy.rendered) == reachable and len(reachable) == 86
    assert set(LOT6_TEMPLATE_IDS) <= set(spy.rendered)
    assert set(LOT7_TEMPLATE_IDS) <= set(spy.rendered)                         # R18, lot 7 (ajout)
    assert set(LOT8_TEMPLATE_IDS) <= set(spy.rendered)                         # R18, lot 8 (ajout)
    # R18, lot 8 — attendu actualisé (avant : 49) : 52 — trois fixtures du lot 8 publient BR-CO-10, BR-CO-11 ou BR-CO-12 seule
    # (BR-S-08 y est satisfaite : elle lit les montants, pas les totaux déclarés).
    assert sum(1 for violations in EXPECTED.values() for violation in violations if violation[0] in LOT4_RULES) == 52
    # Lot 5 (ajout) : 59 violations du lot figées ci-dessus, dont 27 de listes de codes — 17 codes hors liste, 4 codes
    # vides, 6 codes écrits autrement : chacun des trois gabarits de liste est rendu.
    # R18, lot 6 — attendus actualisés (avant : 59 violations du lot 5, dont 27 de listes de codes — 17, 4, 6) : les fixtures
    # du lot 6 en publient cinq de plus — trois de listes de codes (deux codes de pays vides, une catégorie écrite en
    # minuscule) et deux de BR-CO-17 (montant de TVA absent) : 64, dont 30 de listes de codes — 17, 6, 7.
    # R18, lot 8 — attendus actualisés (avant : 64 violations du lot 5, dont 30 de listes de codes — 17, 6, 7) : les fixtures
    # du lot 8 en publient quatre de plus — deux codes vides (moyen de paiement, catégorie de TVA d'une remise) et deux
    # calculs (BR-CO-17, BR-S-09 : ventilation « S » sans taux) : 68, dont 32 de listes de codes — 17, 8, 7.
    assert sum(1 for violations in EXPECTED.values() for violation in violations if violation[0] in LOT5_RULES) == 68
    assert sum(spy.rendered.count(template_id) for template_id in LIST_TEMPLATE_IDS) == sum(
        1 for violations in EXPECTED.values() for violation in violations if violation[0].startswith("BR-CL-")) == 32
    assert [spy.rendered.count(template_id) for template_id in LIST_TEMPLATE_IDS] == [17, 8, 7]
    # Lot 6 (ajout) : 61 violations du lot figées ci-dessus — 44 sur les fixtures du lot, 17 sur douze fixtures existantes.
    # R18, lot 7 — attendu actualisé (avant : 61 violations du lot 6) : 62 — une fixture du lot 7 publie BR-47 seule (seconde
    # ventilation sans catégorie, à côté de la ventilation S).
    # R18, lot 8 — attendu actualisé (avant : 62) : 63 — BR-48 sur la ventilation « S » sans taux d'une fixture du lot 8.
    assert sum(1 for violations in EXPECTED.values() for violation in violations if violation[0] in LOT6_RULES) == 63
    # Lot 7 (ajout) : 48 violations du lot figées ci-dessus — 42 sur les fixtures du lot, 6 sur six fixtures existantes.
    # R18, lot 8 — attendu actualisé (avant : 48) : 49 — BR-16 sur la fixture du lot 8 sans ligne (base nulle).
    assert sum(1 for violations in EXPECTED.values() for violation in violations if violation[0] in LOT7_RULES) == 49
    # Lot 8 (ajout) : 56 violations du lot figées ci-dessus — 34 sur les fixtures du lot, 22 sur vingt et une fixtures
    # existantes (vingt de BR-S-08, dont une fixture qui en publie deux, et une de BR-32).
    assert sum(1 for violations in EXPECTED.values() for violation in violations if violation[0] in LOT8_RULES) == 56
    # R18, lot 3 — attendu actualisé (avant : 23 rendus du gabarit des gardes) : 62 — 2 de plus sur les deux fixtures de R17, 10 sur
    # les fixtures à un seul défaut du lot 3, 9 et 18 sur ses deux fixtures multi-erreurs.
    assert spy.rendered.count(templates.CII_TOTAL_GUARD_TEMPLATE_ID) == sum(
        1 for violations in EXPECTED.values() for violation in violations if violation[0] in GUARD_AMOUNTS) == 62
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
        # R18, lot 4 — attendu actualisé (avant : les trois gabarits repris ci-dessus étaient suivis de « en16931.BR-03 ») : dix-sept
        # gabarits de l'avoir et de la facture UBL repris tels quels pour les totaux.
        "en16931.BR-12", "en16931.BR-13", "en16931.BR-14",
        "en16931.BR-CO-10.ecart", "en16931.BR-CO-10.operande",
        "en16931.BR-CO-11.ecart", "en16931.BR-CO-11.sans_remise", "en16931.BR-CO-11.operande",
        "en16931.BR-CO-12.ecart", "en16931.BR-CO-12.sans_charge", "en16931.BR-CO-12.operande",
        "en16931.BR-CO-13.ecart", "en16931.BR-CO-13.operande", "en16931.BR-CO-14.ecart",
        "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva",
        # R18, lot 5 — attendu actualisé (avant : « en16931.BR-CO-15.tva » était suivi de « en16931.BR-03 ») : douze gabarits
        # de l'avoir et de la facture UBL repris tels quels pour le montant à payer et la TVA des ventilations.
        "en16931.BR-CO-16.egalite", "en16931.BR-CO-16.acompte", "en16931.BR-CO-16.arrondi",
        "en16931.BR-CO-16.acompte_arrondi", "en16931.BR-CO-16.operande",
        "en16931.BR-CO-17.ecart", "en16931.BR-CO-17.taux_nul", "en16931.BR-CO-17.sans_taux",
        "en16931.BR-CO-17.regime", "en16931.BR-CO-17.operande",
        "en16931.BR-S-09.ecart", "en16931.BR-S-09.operande",
        # R18, lot 6 — attendu actualisé (avant : « en16931.BR-S-09.operande » était suivi de « en16931.BR-03 ») : dix
        # gabarits de l'avoir et de la facture UBL repris tels quels pour les parties et les ventilations de TVA.
        "en16931.BR-06", "en16931.BR-07", "en16931.BR-08", "en16931.BR-09", "en16931.BR-10", "en16931.BR-11",
        "en16931.BR-45", "en16931.BR-47.absent", "en16931.BR-47.regime", "en16931.BR-48.regime",
        # R18, lot 7 — attendu actualisé (avant : « en16931.BR-48.regime » était suivi de « en16931.BR-03 ») : huit gabarits
        # de l'avoir et de la facture UBL repris tels quels pour les lignes de la facture et l'existence d'une ventilation.
        "en16931.BR-21", "en16931.BR-22.facture", "en16931.BR-23.absente", "en16931.BR-23.operande", "en16931.BR-24",
        "en16931.BR-25", "en16931.BR-26", "en16931.BR-CO-18",
        # R18, lot 8 — attendu actualisé (avant : « en16931.BR-CO-18 » était suivi de « en16931.BR-03 ») : dix gabarits de
        # l'avoir et de la facture UBL repris tels quels pour les remises et charges, le compte d'un virement et la base
        # au taux normal.
        "en16931.BR-32.absente", "en16931.BR-32.regime", "en16931.BR-33", "en16931.BR-37.absente",
        "en16931.BR-37.regime", "en16931.BR-38", "en16931.BR-50", "en16931.BR-S-08.ecart",
        "en16931.BR-S-08.sans_origine", "en16931.BR-S-08.operande",
        "en16931.BR-03", "en16931.BR-03.format", "en16931.BR-03.forme",
        "cii.CII-SR-014.aucun", "cii.CII-SR-014.plusieurs",
        "cii.CII-DT-097", "cii.CII-DT-097.vide", "cii.CII-DT-097.espacement",
        "cii.CII-DT-037", "cii.CII-DT-037.ecriture", "cii.CII-DT-037.vide",
        # R18, lot 4 (ajout) : deux formulations propres à la facture CII.
        "en16931.BR-15", "en16931.BR-CO-15.ecriture",
        # R18, lot 6 (ajout) : deux formulations propres à la facture CII.
        "en16931.BR-46", "en16931.BR-48.sans_taux",
        # R18, lot 7 (ajout) : cinq formulations propres à la facture CII.
        "en16931.BR-16", "en16931.BR-S-01.origine", "en16931.BR-S-01.origines", "en16931.BR-S-02.absent",
        "en16931.BR-S-02.schema",
        # R18, lot 8 (ajout) : trois formulations propres à la facture CII.
        "en16931.BR-31", "en16931.BR-36", "en16931.BR-49",
        # R18, lot 2 — attendu actualisé (avant : la liste s'arrêtait ici, quatorze gabarits) : un gabarit commun aux
        # neuf gardes de cardinalité du bloc de totaux.
        "cii.garde.total_unique",
        # R18, lot 5 — attendu actualisé (avant : la liste s'arrêtait ici, trente-quatre gabarits) : trois gabarits communs
        # aux sept règles de listes de codes.
        "cii.liste.hors_liste", "cii.liste.vide", "cii.liste.ecriture",
    ]
    # R18, lot 4 — attendu actualisé (avant : 15 gabarits) : 34 — dix-sept repris et deux propres à la facture CII s'ajoutent.
    # R18, lot 5 — attendu actualisé (avant : 34 gabarits) : 49 — douze repris et trois propres aux listes de codes s'ajoutent.
    # R18, lot 6 — attendu actualisé (avant : 49 gabarits) : 61 — dix repris et deux propres à la facture CII s'ajoutent.
    # R18, lot 7 — attendu actualisé (avant : 61 gabarits) : 74 — huit repris et cinq propres à la facture CII s'ajoutent.
    # R18, lot 8 — attendu actualisé (avant : 74 gabarits) : 87 — dix repris et trois propres à la facture CII s'ajoutent.
    assert templates.CII_TOTAL_GUARD_TEMPLATE_ID == "cii.garde.total_unique" and len(ids) == 87
    assert (templates.CII_CODE_LIST_TEMPLATE_ID, templates.CII_CODE_LIST_EMPTY_TEMPLATE_ID,
            templates.CII_CODE_LIST_WRITING_TEMPLATE_ID) == LIST_TEMPLATE_IDS
    placeholders = [templates.CII_INVOICE_REGISTRY.get_template(template_id).required_placeholders
                    for template_id in LIST_TEMPLATE_IDS]
    assert placeholders == [frozenset({"intitule", "code", "porteur", "liste"}),
                            frozenset({"intitule", "porteur", "liste"}),
                            frozenset({"intitule", "code", "porteur", "liste", "ecart"})]
    for name in ("CII_CODE_LIST_TEMPLATE_ID", "CII_CODE_LIST_EMPTY_TEMPLATE_ID", "CII_CODE_LIST_WRITING_TEMPLATE_ID"):
        assert name in templates.__all__
    # Les textes Peppol des règles de listes de codes ne sont pas repris ; les registres existants ne reçoivent pas
    # ceux de la facture CII.
    assert not any(template_id.startswith("peppol.") or ".BR-CL-" in template_id for template_id in ids)
    for registry in (templates.PILOT_REGISTRY, templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY,
                     templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in LIST_TEMPLATE_IDS:
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    # Gabarits repris : même définition, même texte que dans leur registre d'origine (aucun texte réécrit) ; la
    # formulation « BR-CO-14, opérande » de la facture UBL n'est pas reprise (sans objet pour la facture CII).
    for origin, template_id in templates._CII_INVOICE_SHARED_TEMPLATES:
        assert templates.CII_INVOICE_REGISTRY.get_template(template_id) == origin.get_template(template_id)
    # R18, lot 8 — attendu actualisé (avant : 50 gabarits repris) : 60.
    assert len(templates._CII_INVOICE_SHARED_TEMPLATES) == 60                  # R18, lot 7 — avant : 42 (lot 6 — avant : 32 ; lot 5 — avant : 20)
    assert "en16931.BR-CO-14.operande" not in ids
    for registry in (templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY, templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in ("en16931.BR-15", "en16931.BR-CO-15.ecriture"):
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    assert "CII_TOTAL_GUARD_TEMPLATE_ID" in templates.__all__
    guard_template = templates.CII_INVOICE_REGISTRY.get_template("cii.garde.total_unique")
    assert guard_template.required_placeholders == frozenset({"montant", "count", "valeurs", "de_document"})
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
        ["BR-03"] * 3 + ["CII-SR-014"] * 2 + ["CII-DT-097"] * 3 + ["CII-DT-037"] * 3
        + ["BR-15", "BR-CO-15"]                                               # R18, lot 4 (ajout)
        + ["BR-46", "BR-48"]                                                  # R18, lot 6 (ajout)
        + ["BR-16", "BR-S-01", "BR-S-01", "BR-S-02", "BR-S-02"]               # R18, lot 7 (ajout)
        + ["BR-31", "BR-36", "BR-49"])                                        # R18, lot 8 (ajout)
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
        # R18, lot 2 (ajout) : titres des cartes des gardes.
        "Somme des montants nets de lignes", "Total des charges de niveau document",
        "Total des remises de niveau document", "Montant total hors TVA", "Montant d'arrondi", "Montant total TTC",
        "Montant déjà payé", "Montant",
        # R18, lot 3 (ajout) : titre de la carte de la garde du montant à payer.
        "Montant à payer",
        # R18, lot 4 (ajout) : titre de la carte du montant total de TVA (les autres totaux sont déjà cités).
        "Montant total de TVA",
        # R18, lot 5 (ajout) : montant de TVA d'une ventilation ; codes contrôlés par une liste.
        "Montant de TVA de la ventilation", "Code de devise du montant de TVA", "Code de pays",
        "Code du moyen de paiement", "Code de catégorie de TVA",
        # R18, lot 6 (ajout) : parties de la facture ; données d'une ventilation de TVA (le montant de TVA est déjà cité).
        "Nom du vendeur", "Nom de l'acheteur", "Adresse postale du vendeur", "Code pays du vendeur",
        "Adresse postale de l'acheteur", "Code pays de l'acheteur", "Base imposable de la ventilation de TVA",
        "Code de catégorie de TVA de la ventilation", "Taux de TVA de la ventilation",
        # R18, lot 7 (ajout) : lignes de la facture et leurs données ; ventilation de TVA ; identifiant du vendeur.
        "Lignes de la facture", "Identifiant de ligne", "Quantité facturée", "Unité de mesure de la quantité facturée",
        "Montant net de ligne", "Nom de l'article", "Prix net unitaire de l'article", "Ventilation de TVA",
        "Ventilation de TVA de catégorie S", "Identifiant de TVA du vendeur",
        # R18, lot 8 (ajout) : données des remises et des charges de niveau document ; compte du bénéficiaire (le code du
        # moyen de paiement et la base imposable de la ventilation sont déjà cités).
        "Montant de la remise de niveau document", "Code de catégorie de TVA de la remise de niveau document",
        "Motif de la remise de niveau document", "Montant de la charge de niveau document",
        "Code de catégorie de TVA de la charge de niveau document", "Motif de la charge de niveau document",
        "Identifiant du compte de paiement",
    }
    for title in titles:
        assert title[0].isupper() and ":" not in title and "/" not in title


def test_same_defect_reported_by_two_rules_gets_two_different_sentences():
    for fixture, first, second in (("cii_r18_br03_date_vide.xml", "CII-DT-097", "BR-03"),
                                   ("cii_r18_br04_type_absent.xml", "CII-SR-014", "BR-04")):
        (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[fixture]
        assert (rule_a, rule_b) == (first, second)
        assert texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]


def test_lot_5_rules_on_the_same_data_and_what_their_sentences_say():
    """Lot 5. Un code de type vide est signalé par BR-04 (donnée non renseignée) et par BR-CL-01 (code vide, hors
    liste) : deux phrases différentes. BR-CO-17 et BR-S-09, elles, contrôlent le même calcul sur la même ventilation
    et reprennent sans les modifier les gabarits de la facture UBL : le constat est dit par la même phrase, la
    recommandation diffère — état repris tel quel, déclaré."""
    for fixture, first, second in ((F + "br04_type_vide.xml", "BR-04", "BR-CL-01"),
                                   (F + "br04_type_espaces.xml", "BR-04", "BR-CL-01")):
        (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[fixture]
        assert (rule_a, rule_b) == (first, second)
        assert texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]
    (_br05, _co15, cl04) = EXPECTED[F + "br05_devise_vide.xml"]
    assert cl04[0] == "BR-CL-04" and cl04[-1][0] != BR_05[0] and cl04[-1][1] != BR_05[1]
    (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[F + "brs09_ecart.xml"]
    assert (rule_a, rule_b) == ("BR-CO-17", "BR-S-09")
    assert texts_a[0] == texts_b[0] and texts_a[1] != texts_b[1]
    for template_id in ("en16931.BR-CO-17.ecart", "en16931.BR-CO-17.operande"):
        origin = templates.EN16931_INVOICE_REGISTRY.get_template(template_id)
        other = templates.EN16931_REGISTRY.get_template(template_id.replace("BR-CO-17", "BR-S-09"))
        assert origin.message_pattern == other.message_pattern                 # déjà ainsi dans les registres d'origine
    # Une règle de liste de codes ne cite jamais la liste elle-même, ni son édition, ni un code à choisir.
    for template_id in LIST_TEMPLATE_IDS:
        template = templates.CII_INVOICE_REGISTRY.get_template(template_id)
        for text in (template.message_pattern, template.recommendation_pattern):
            assert "{liste}" in text and "UNTDID" not in text and "ISO" not in text and "380" not in text


def test_lot_6_rules_on_the_same_data_and_what_their_sentences_say():
    """Lot 6. Un code de pays vide est signalé par BR-CL-14 (code vide, liste des codes de pays) et par BR-09 ou
    BR-11 (pays non renseigné) : deux phrases différentes. Une ventilation au régime GST est signalée par CII-DT-037
    (régime écrit autrement que « VAT »), BR-CO-17 (montant de TVA non nul), BR-47 (ventilation non rattachée au
    régime de la TVA) et BR-48 (son taux ne peut pas être pris en compte) : quatre phrases différentes, quatre
    recommandations dont deux identiques (corriger le régime). Les gabarits repris sont ceux de leur registre
    d'origine, à l'identique ; les deux propres à la facture CII ne figurent dans aucun autre registre."""
    for fixture in (F + "brcl14_pays_vide.xml", F + "br09_pays_vendeur_espaces.xml", F + "br11_pays_acheteur_vide.xml"):
        (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[fixture]
        assert (rule_a, rule_b) in (("BR-CL-14", "BR-09"), ("BR-CL-14", "BR-11"))
        assert texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]
    rules = [violation[0] for violation in EXPECTED[F + "dt037_regime_autre.xml"]]
    texts = [violation[-1] for violation in EXPECTED[F + "dt037_regime_autre.xml"]]
    assert rules == ["CII-DT-037", "BR-CO-17", "BR-47", "BR-48"]
    assert len({message for message, _r in texts}) == 4
    assert texts[2][1] == texts[3][1] == "Indiquez « VAT » comme régime de taxe de cette ventilation, " + RELANCER
    # BR-48 « taux absent » : même message que la formulation « absent » de l'avoir ; la recommandation de l'avoir
    # se termine par une phrase placée après « puis relancez la validation. », celle de la facture CII non.
    origin = templates.EN16931_REGISTRY.get_template("en16931.BR-48.absent")
    own = templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-48.sans_taux")
    assert own.message_pattern == origin.message_pattern and own.recommendation_pattern != origin.recommendation_pattern
    assert not origin.recommendation_pattern.endswith(RELANCER) and own.recommendation_pattern.endswith(RELANCER)
    for template_id in LOT6_TEMPLATE_IDS[:10]:
        origin = (templates.EN16931_INVOICE_REGISTRY if template_id == "en16931.BR-11" else templates.EN16931_REGISTRY)
        assert templates.CII_INVOICE_REGISTRY.get_template(template_id) == origin.get_template(template_id)
    for registry in (templates.PILOT_REGISTRY, templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY,
                     templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in LOT6_TEMPLATE_IDS[10:]:
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    # La ventilation est désignée, jamais par un nom de balise : rang, catégorie et taux tels qu'ils sont écrits.
    for fixture, violations in EXPECTED.items():
        for violation in violations:
            if violation[0] in ("BR-45", "BR-46", "BR-47", "BR-48"):
                assert "ventilation de TVA" in violation[-1][0] and "ram:" not in violation[-1][0], fixture


def test_lot_7_rules_on_the_same_data_and_what_their_sentences_say():
    """Lot 7. Une quantité absente est signalée par BR-22 (quantité absente) et par BR-23 (unité absente : la quantité
    elle-même manque) : deux phrases différentes. Une ligne de catégorie S sans ventilation S et sans identifiant du
    vendeur reçoit deux phrases différentes (BR-S-01, BR-S-02). BR-CO-18 et BR-S-02 publient une violation par
    document. Les gabarits repris sont ceux de leur registre d'origine, à l'identique ; les cinq propres à la facture
    CII ne figurent dans aucun autre registre, et ceux de la facture UBL pour BR-S-01 et BR-S-02 ne sont pas repris."""
    (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[F + "br22_quantite_absente.xml"]
    assert (rule_a, rule_b) == ("BR-22", "BR-23") and texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]
    texts = {violation[0]: violation[-1] for violation in EXPECTED[F + "lot7_multi_erreurs.xml"]}
    assert len({message for message, _r in texts.values()}) == len(texts) == 9
    assert texts["BR-S-01"][1] != texts["BR-S-02"][1]
    # Une violation par document, quel que soit le nombre de lignes concernées.
    assert len(EXPECTED[F + "brco18_deux_lignes_aucune_ventilation.xml"]) == len(EXPECTED[F + "brs02_deux_lignes.xml"]) == 1
    origins = {"en16931.BR-21": templates.EN16931_REGISTRY, "en16931.BR-24": templates.EN16931_REGISTRY,
               "en16931.BR-25": templates.EN16931_REGISTRY, "en16931.BR-26": templates.EN16931_REGISTRY}
    for template_id in LOT7_TEMPLATE_IDS[:8]:
        origin = origins.get(template_id, templates.EN16931_INVOICE_REGISTRY)
        assert templates.CII_INVOICE_REGISTRY.get_template(template_id) == origin.get_template(template_id)
    for registry in (templates.PILOT_REGISTRY, templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY,
                     templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in LOT7_TEMPLATE_IDS[8:]:
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    ids = {template.template_id for template in templates.CII_INVOICE_TEMPLATES}
    for template_id in ("en16931.BR-S-01.ventilation_absente", "en16931.BR-S-01.sans_origine",
                        "en16931.BR-S-02.identifiant", "en16931.BR-S-02.regime"):
        assert template_id not in ids
    # Les codes de schéma attendus sont ceux du test officiel ; aucune autre valeur n'est proposée.
    for template_id in ("en16931.BR-S-02.absent", "en16931.BR-S-02.schema"):
        template = templates.CII_INVOICE_REGISTRY.get_template(template_id)
        assert "« VA »" in template.recommendation_pattern and "« FC »" in template.recommendation_pattern
    assert templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-S-02.schema").required_placeholders == frozenset(
        {"concernees", "lecture"})
    assert templates.CII_INVOICE_REGISTRY.get_template("en16931.BR-S-01.origine").required_placeholders == frozenset(
        {"origine", "de_document"})
    # La ligne est désignée par son rang (et son identifiant s'il diffère), jamais par un nom de balise.
    for fixture, violations in EXPECTED.items():
        for violation in violations:
            if violation[0] in ("BR-21", "BR-22", "BR-23", "BR-24", "BR-25", "BR-26"):
                assert "ligne de facture n° " in violation[-1][0] and "ram:" not in violation[-1][0], fixture


def test_lot_8_rules_on_the_same_data_and_what_their_sentences_say():
    """Lot 8. Une catégorie de TVA de remise au régime écrit autrement que « VAT » est signalée par CII-DT-037 (écriture
    du régime) et par BR-32 (catégorie non rattachée au régime de la TVA) : deux phrases différentes. Un code de moyen de
    paiement absent (BR-49) et un code vide (BR-CL-16) reçoivent deux phrases différentes. Dans la fixture multi-erreurs,
    les neuf règles publient neuf phrases différentes, chacune désignant la remise, la charge, le moyen de paiement ou la
    ventilation concernés. Les gabarits repris sont ceux de leur registre d'origine, à l'identique ; les trois propres à
    la facture CII ne figurent dans aucun autre registre."""
    (rule_a, *_a, texts_a), (rule_b, *_b, texts_b) = EXPECTED[F + "br32_regime_entoure_d_espaces.xml"]
    assert (rule_a, rule_b) == ("CII-DT-037", "BR-32") and texts_a[0] != texts_b[0] and texts_a[1] != texts_b[1]
    (absent,), (empty,) = EXPECTED[F + "br49_code_absent.xml"], EXPECTED[F + "br49_code_vide.xml"]
    assert (absent[0], empty[0]) == ("BR-49", "BR-CL-16") and absent[-1][0] != empty[-1][0]
    texts = [violation[-1] for violation in EXPECTED[F + "lot8_multi_erreurs.xml"]]
    assert [violation[0] for violation in EXPECTED[F + "lot8_multi_erreurs.xml"]] == list(LOT8_RULES)
    assert len({message for message, _r in texts}) == 9
    origins = {"en16931.BR-50": templates.EN16931_REGISTRY}
    for template_id in LOT8_TEMPLATE_IDS[:10]:
        origin = origins.get(template_id, templates.EN16931_INVOICE_REGISTRY)
        assert templates.CII_INVOICE_REGISTRY.get_template(template_id) == origin.get_template(template_id)
    for registry in (templates.PILOT_REGISTRY, templates.EN16931_REGISTRY, templates.EN16931_INVOICE_REGISTRY,
                     templates.PEPPOL_INVOICE_REGISTRY):
        for template_id in LOT8_TEMPLATE_IDS[10:]:
            with pytest.raises(templates.TemplateRenderError):
                registry.render(template_id, {})
    # La remise ou la charge est désignée, jamais par un nom de balise ; le moyen de paiement d'un virement l'est avec son
    # code (les codes « 30 » et « 58 » sont ceux du test officiel) ; la base au taux normal cite ses opérandes.
    for fixture, violations in EXPECTED.items():
        for violation in violations:
            if violation[0] in ("BR-31", "BR-32", "BR-33", "BR-36", "BR-37", "BR-38"):
                message = violation[-1][0]
                assert ("remise appliquée à l'ensemble de la facture" in message
                        or "charge appliquée à l'ensemble de la facture" in message) and "ram:" not in message, fixture
            if violation[0] == "BR-50":
                assert "code « 30 »" in violation[-1][0] or "code « 58 »" in violation[-1][0], fixture
            if violation[0] == "BR-S-08" and violation[5] is not None and "soit" in violation[-1][0]:
                assert "somme des lignes : " in violation[-1][0], fixture
