# -*- coding: utf-8 -*-
"""R16-b, lot 1 — messages et recommandations des règles Peppol de la facture.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les huit règles Peppol livrées (ruleset PEPPOL_BIS_INVOICE). Même
critère anti-artefacts que pour l'avoir et la facture EN 16931 : français
courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin
XML, aucun marqueur de template dans le texte affiché. Les identifiants restent
publiés dans leurs champs techniques.

La table RULE_MESSAGES a été écrite à la main, d'après les textes convenus pour
ces règles, puis confrontée au vrai pipeline et relue ligne à ligne ; elle
n'est jamais régénérée pour faire passer un test. Chaque formulation du
registre Peppol y figure au moins une fois.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import messages.message_templates as mt
from models.credit_note import XmlLocation
from models.ubl_invoice import UblAmountOccurrence, UblDocumentContext, UblTaxTotalOccurrence
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.validator import validate_document
from rules.profiles import peppol_bis_invoice as peppol
from tests.test_creditnote_messages import assert_reads_like_plain_french

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
EN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
REFERENCE = "pep_valide_processus_01.xml"

R003, R010, R020 = "PEPPOL-EN16931-R003", "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R020"
R051, R053, R054 = "PEPPOL-EN16931-R051", "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054"
R055, R005 = "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005"
R007, R004 = "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004"
LOT_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005)
# R004 n'émet jamais de violation (elle peut seulement être non évaluable) : elle n'a ni message ni gabarit.
RULES_WITH_MESSAGES = tuple(rule for rule in LOT_RULE_IDS if rule != R004)
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in peppol.IMPLEMENTATIONS}

# Recommandations exactes, une par formulation (écrites une fois ; les messages sont en toutes lettres dans la
# table).
ADVICE_REFERENCE = ("Indiquez la référence communiquée par l'acheteur ou, à défaut, la référence de son bon de "
                    "commande, puis relancez la validation.")
ADVICE_BUYER_ADDRESS = ("Indiquez l'adresse électronique de l'acheteur, c'est-à-dire l'identifiant sous lequel il "
                        "reçoit ses factures électroniques, puis relancez la validation.")
ADVICE_SELLER_ADDRESS = ("Indiquez l'adresse électronique du vendeur, c'est-à-dire l'identifiant sous lequel il "
                         "échange ses documents électroniques, puis relancez la validation.")
ADVICE_CURRENCY = ("Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est "
                   "erroné, puis relancez la validation.")
ADVICE_DOCUMENT_CURRENCY = ("Indiquez le code de la devise dans laquelle la facture est établie, puis relancez la "
                            "validation.")
ADVICE_WRITING = "Écrivez les codes de devise sans espace ni retour à la ligne, puis relancez la validation."
ADVICE_ADD_TOTAL = ("Ajoutez le total de TVA de la facture avec ses ventilations (base imposable, montant de TVA, "
                    "catégorie et taux), puis relancez la validation.")
ADVICE_ADD_TOTAL_NESTED = ("Ajoutez le total de TVA de ce document avec ses ventilations (base imposable, montant "
                           "de TVA, catégorie et taux), puis relancez la validation.")
ADVICE_GROUP = "Regroupez toutes les ventilations de TVA dans un seul total de TVA, puis relancez la validation."
ADVICE_ADD_ACCOUNTING_TOTAL = (
    "Ajoutez un total de TVA sans ventilation, exprimé dans la devise de comptabilisation, ou retirez cette devise "
    "si la TVA n'est pas comptabilisée dans une autre devise, puis relancez la validation.")
ADVICE_KEEP_ONE = ("Conservez un seul total de TVA sans ventilation, celui qui est exprimé dans la devise de "
                   "comptabilisation, puis relancez la validation.")
ADVICE_NO_ACCOUNTING_CURRENCY = (
    "Si la TVA est comptabilisée dans une autre devise, indiquez cette devise ; sinon, retirez tout total de TVA "
    "sans ventilation ou complétez-le avec ses ventilations. Relancez ensuite la validation.")
ADVICE_SIGN = ("Vérifiez le signe de ces deux montants, puis corrigez celui qui est erroné. Relancez ensuite la "
               "validation.")
ADVICE_SIGN_OPERAND = (
    "Vérifiez la devise indiquée pour chaque total de TVA, ainsi que la devise de la facture et la devise de "
    "comptabilisation, puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_SAME_CURRENCY = (
    "Indiquez une devise de comptabilisation différente de la devise de la facture ou, si la TVA est comptabilisée "
    "dans cette même devise, retirez la devise de comptabilisation, puis relancez la validation.")
ADVICE_EMPTY_CURRENCIES = (
    "Renseignez le code de la devise de la facture, puis indiquez une devise de comptabilisation différente ou "
    "retirez-la si la TVA est comptabilisée dans la devise de la facture. Relancez ensuite la validation.")

NO_ACCOUNTING_AMOUNT = (
    "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : aucun montant "
    "total de TVA n'est exprimé dans la devise de comptabilisation (USD).")
NO_ACCOUNTING_TOTAL = (
    "Une devise de comptabilisation de la TVA est indiquée (EUR), mais le total de TVA exprimé dans cette devise, "
    "qui se présente sans ventilation, est absent de la facture.")
SAME_CURRENCY = "La devise de comptabilisation de la TVA (EUR) est identique à la devise de la facture."

T = "peppol."
# (fixture, règle, identifiant du template, message exact, recommandation exacte)
RULE_MESSAGES = [
    # ---- R007
    ("pep_r16_r007_texte_apres_commentaire.xml", R007, T + R007,
     "L'identifiant du processus de facturation (« urn:fdc:peppol.eu:2017:poacc:billing:01:1.0x ») n'est pas l'un "
     "des identifiants de processus admis par Peppol.",
     "Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
     "facturation Peppol courante : « urn:fdc:peppol.eu:2017:poacc:billing:01:1.0 »), puis relancez la validation."),
    # ---- R003
    ("pep_r16_r003_reference_absente.xml", R003, T + R003,
     "La facture n'indique ni la référence de l'acheteur ni la référence du bon de commande.", ADVICE_REFERENCE),
    ("pep_r16_r003_document_dans_extension.xml", R003, T + R003,
     "Un document placé à l'intérieur de la facture n'indique ni la référence de l'acheteur ni la référence du bon "
     "de commande.", ADVICE_REFERENCE),
    # ---- R010 / R020
    ("pep_r16_r010_acheteur_sans_adresse.xml", R010, T + R010,
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("pep_r16_r010_partie_dans_extension.xml", R010, T + R010,
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("pep_r16_r020_vendeur_sans_adresse.xml", R020, T + R020,
     "L'adresse électronique du vendeur n'est pas indiquée.", ADVICE_SELLER_ADDRESS),
    # ---- R051
    ("pep_r16_r051_devise_total_differente.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en USD, alors que la devise de la facture est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_devise_imbriquee_differente.xml", R051, T + R051,
     "Le prix unitaire de la ligne de facture n° 1 (100.00) est exprimé en USD, alors que la devise de la facture "
     "est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_base_imposable_devise_differente.xml", R051, T + R051,
     "La base imposable d'une ventilation de TVA (200.00) est exprimée en USD, alors que la devise de la facture "
     "est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_devise_montant_vide.xml", R051, T + R051,
     "Le montant à payer (240.00) indique une devise sans valeur, alors que la devise de la facture est EUR.",
     ADVICE_CURRENCY),
    ("pep_r16_r051_code_devise_espace.xml", R051, T + R051 + ".ecriture",
     "Le montant à payer (240.00) est exprimé en EUR, mais ce code de devise et celui de la facture ne sont pas "
     "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.",
     ADVICE_WRITING),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "Le montant total TTC (240.00) est exprimé en EUR, mais la devise de la facture n'est pas indiquée : les deux "
     "devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "La base imposable d'une ventilation de TVA (200.00) est exprimée en EUR, mais la devise de la facture n'est "
     "pas indiquée : les deux devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "Le montant net de la ligne de facture n° 1 (200.00) est exprimé en EUR, mais la devise de la facture n'est "
     "pas indiquée : les deux devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_multi_erreurs.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en USD, alors que la devise de la facture est EUR.", ADVICE_CURRENCY),
    # ---- R053
    ("pep_r16_r053_aucun_total_ventile.xml", R053, T + R053 + ".aucun",
     "La facture ne contient aucun total de TVA détaillé par ventilations, alors qu'il en faut exactement un.",
     ADVICE_ADD_TOTAL),
    ("pep_r16_r003_document_dans_extension.xml", R053, T + R053 + ".aucun",
     "Un document placé à l'intérieur de la facture ne contient aucun total de TVA détaillé par ventilations, alors "
     "qu'il en faut exactement un.", ADVICE_ADD_TOTAL_NESTED),
    ("pep_r16_r053_deux_totaux_ventiles.xml", R053, T + R053 + ".plusieurs",
     "La facture contient 2 totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul.",
     ADVICE_GROUP),
    # ---- R054
    ("pep_r16_r054_devise_sans_second_total.xml", R054, T + R054 + ".absent",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais le total de TVA exprimé dans cette devise, "
     "qui se présente sans ventilation, est absent de la facture.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r005_devise_identique.xml", R054, T + R054 + ".absent", NO_ACCOUNTING_TOTAL, ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r005_devises_vides.xml", R054, T + R054 + ".absent",
     "Une devise de comptabilisation de la TVA est indiquée, mais le total de TVA exprimé dans cette devise, qui se "
     "présente sans ventilation, est absent de la facture.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r054_deux_totaux_sans_ventilation.xml", R054, T + R054 + ".plusieurs",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais la facture contient 2 totaux de TVA sans "
     "ventilation, alors qu'il n'en faut qu'un seul.", ADVICE_KEEP_ONE),
    ("pep_r16_r054_second_total_sans_devise.xml", R054, T + R054 + ".sans_devise",
     "La facture contient un total de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA "
     "n'est indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    ("pep_r16_r054_deux_totaux_sans_devise.xml", R054, T + R054 + ".sans_devise",
     "La facture contient 2 totaux de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA "
     "n'est indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    # ---- R055
    ("pep_r16_r055_signes_opposes.xml", R055, T + R055 + ".signe",
     "Le montant total de TVA (40.00 EUR) et le montant total de TVA dans la devise de comptabilisation "
     "(-38.50 USD) sont de signes opposés.", ADVICE_SIGN),
    ("pep_r16_r055_total_dans_autre_devise.xml", R055, T + R055 + ".operande", NO_ACCOUNTING_AMOUNT,
     ADVICE_SIGN_OPERAND),
    ("pep_r16_r054_devise_sans_second_total.xml", R055, T + R055 + ".operande", NO_ACCOUNTING_AMOUNT,
     ADVICE_SIGN_OPERAND),
    ("pep_r16_r005_devises_vides.xml", R055, T + R055 + ".operande",
     "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : aucun montant "
     "total de TVA n'est exprimé dans la devise de la facture, déclarée sans valeur, ni dans la devise de "
     "comptabilisation, déclarée sans valeur.", ADVICE_SIGN_OPERAND),
    # ---- R005
    ("pep_r16_r005_devise_identique.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_r005_devise_espaces.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_multi_erreurs.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_r005_devises_vides.xml", R005, T + R005 + ".vide",
     "La devise de comptabilisation de la TVA est déclarée sans valeur, et la devise de la facture n'est pas "
     "renseignée non plus : elles ne sont pas différentes l'une de l'autre.", ADVICE_EMPTY_CURRENCIES),
]

# Identifiants du registre Peppol (liste fermée, écrite à la main).
TEMPLATE_IDS = (
    T + R003, T + R005, T + R005 + ".vide", T + R007, T + R010, T + R020,
    T + R051, T + R051 + ".devise_absente", T + R051 + ".ecriture",
    T + R053 + ".aucun", T + R053 + ".plusieurs",
    T + R054 + ".absent", T + R054 + ".plusieurs", T + R054 + ".sans_devise",
    T + R055 + ".operande", T + R055 + ".signe",
)

# Titre de la carte (nom du champ) par règle ; pour R051, le nom du montant concerné.
FIELD_NAMES = {
    R007: {"Identifiant du processus de facturation"},
    R003: {"Référence de l'acheteur ou du bon de commande"},
    R010: {"Adresse électronique de l'acheteur"},
    R020: {"Adresse électronique du vendeur"},
    R051: {"Montant à payer", "Prix unitaire", "Base imposable d'une ventilation de TVA", "Montant total de TVA",
           "Montant de TVA d'une ventilation", "Total des lignes", "Montant total hors TVA", "Montant total TTC",
           "Montant net"},
    R053: {"Total de TVA détaillé par ventilations"},
    R054: {"Total de TVA dans la devise de comptabilisation"},
    R055: {"Montant total de TVA dans la devise de comptabilisation"},
    R005: {"Devise de comptabilisation de la TVA"},
}

_PEPPOL_ARTEFACT = re.compile(r"PEPPOL|\bR\d{3}\b|currencyID|TaxTotal|TaxCurrencyCode|EndpointID|Schematron|XPath")


def _run(name, tmp_path):
    return validate_document(str(FIX / name), output_dir=str(tmp_path))


def _peppol_entries(report):
    return [e for e in report["erreurs"] if e["regle"] in LOT_RULE_IDS]


def _reference():
    return parse_ubl_invoice(str(FIX / REFERENCE))


# ============================================================
# Texte exact de chaque formulation, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule_and_every_template():
    assert {rule for _f, rule, _t, _m, _r in RULE_MESSAGES} == set(RULES_WITH_MESSAGES)
    assert len(LOT_RULE_IDS) == 10 and len(RULES_WITH_MESSAGES) == 9
    assert {template for _f, _rule, template, _m, _r in RULE_MESSAGES} == set(TEMPLATE_IDS)
    assert all(template.startswith("peppol." + rule) for _f, rule, template, _m, _r in RULE_MESSAGES)


@pytest.mark.parametrize("fixture, rule_id, template_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule[-4:]}:{fixture[8:-4]}:{index}"
                              for index, (fixture, rule, _t, _m, _r) in enumerate(RULE_MESSAGES)])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, template_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    entries = [e for e in _peppol_entries(report) if e["regle"] == rule_id and e["message"] == message]
    assert entries, [(e["regle"], e["message"]) for e in _peppol_entries(report)]
    for entry in entries:
        assert entry["recommandation"] == recommendation
        assert entry["niveau"] == "REGLE METIER" and entry["code"] == "REJ_SEMAN"
    # Le texte publié est bien celui du template annoncé (aucune phrase construite hors du registre).
    template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
    literal = [part for part in re.split(r"\{[a-z_]+\}", template.message_pattern) if part.strip()]
    assert all(part in message for part in literal), (template_id, message)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert any(e["message"] == message and e["recommandation"] == recommendation for e in written["erreurs"])


def test_every_published_peppol_text_reads_like_plain_french(tmp_path):
    """Tous les messages et recommandations des règles Peppol, dans tous les
    rapports des fixtures du lot : même critère anti-artefacts que l'avoir et
    la facture EN 16931, plus les artefacts propres à Peppol."""
    seen = set()
    for path in sorted(FIX.glob("pep_r16_*.xml")):
        report = _run(path.name, tmp_path / path.stem).report
        for entry in _peppol_entries(report):
            for text in (entry["message"], entry["recommandation"]):
                assert_reads_like_plain_french(text, context=path.name)
                assert _PEPPOL_ARTEFACT.search(text) is None, (path.name, text)
            # La recommandation dit quoi faire et se termine comme celles de la facture EN 16931.
            assert entry["recommandation"].endswith(("puis relancez la validation.", "Relancez ensuite la validation."))
            assert entry["recommandation"].split(" ", 1)[0] in (
                "Indiquez", "Ajoutez", "Exprimez", "Écrivez", "Regroupez", "Conservez", "Vérifiez", "Renseignez", "Si")
            # Titre de la carte : un nom de champ lisible, commençant par une majuscule.
            assert entry["nom_champ"] in FIELD_NAMES[entry["regle"]], (path.name, entry["nom_champ"])
            assert entry["nom_champ"][0].isupper() and _PEPPOL_ARTEFACT.search(entry["nom_champ"]) is None
            assert ":" not in entry["nom_champ"] and "_" not in entry["nom_champ"]
            seen.add((entry["regle"], entry["message"]))
    # Chaque message de la table a bien été rencontré, et rien d'autre n'a été publié pour ces règles hormis
    # les six autres montants de la fixture « devise absente » et de la fixture « devises vides ».
    table = {(rule, message) for _f, rule, _t, message, _r in RULE_MESSAGES}
    assert table <= seen
    assert all(rule == R051 and "n'est pas indiquée" in message for rule, message in seen - table)
    assert len(seen - table) == 6


def test_messages_quote_the_data_of_the_document(tmp_path):
    report = _run("pep_r16_r055_signes_opposes.xml", tmp_path / "signe").report
    (entry,) = _peppol_entries(report)
    assert "40.00 EUR" in entry["message"] and "-38.50 USD" in entry["message"]
    report = _run("pep_r16_r051_devise_total_differente.xml", tmp_path / "devise").report
    (entry,) = _peppol_entries(report)
    assert ("240.00", "USD", "EUR") == tuple(re.findall(r"240\.00|USD|EUR", entry["message"]))
    assert (entry["valeur_recue"], entry["valeur_attendue"]) == ("USD", "EUR")
    report = _run("pep_r16_r053_deux_totaux_ventiles.xml", tmp_path / "totaux").report
    (entry,) = _peppol_entries(report)
    assert "2 totaux de TVA" in entry["message"] and entry["valeur_recue"] == "2"


# ============================================================
# Formulations composées par les règles (hors fixture : modèle lu puis modifié)
# ============================================================

def _amount(text, currency, *, element="cbc:TaxAmount", parent="cac:TaxTotal", has_subtotal=None, line_position=None):
    return UblAmountOccurrence(
        element=element, parent=parent, parent_has_tax_subtotal=has_subtotal, raw_text=text, currency_id=currency,
        location=XmlLocation(path="/ubl:Invoice/x/" + element, line=7, credit_note_line=line_position))


def _context_model(*, document=("EUR",), tax=("USD",), totals=()):
    model = _reference()
    model.document_contexts = [UblDocumentContext(
        is_root=True, buyer_references=["REF"], document_currency_codes=list(document),
        tax_currency_codes=list(tax), tax_totals=list(totals), location=XmlLocation(path="/ubl:Invoice", line=3))]
    return model


def _total(*amounts, subtotals=False):
    return UblTaxTotalOccurrence(has_subtotals=subtotals, tax_amounts=list(amounts),
                                 location=XmlLocation(path="/ubl:Invoice/cac:TaxTotal", line=5))


SIGN_PREFIX = "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : "


@pytest.mark.parametrize("document, tax, totals, missing", [
    # Aucun montant dans la devise de la facture.
    (("EUR",), ("USD",), [("38.50", "USD", False)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR)."),
    # Aucun montant dans aucune des deux devises.
    (("EUR",), ("USD",), [("31.00", "GBP", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR) ni dans la devise de "
     "comptabilisation (USD)."),
    (("EUR",), ("USD",), [],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR) ni dans la devise de "
     "comptabilisation (USD)."),
    # Devise de la facture absente : aucun montant ne peut la porter.
    ((), ("USD",), [("40.00", "EUR", True), ("38.50", "USD", False)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture, qui n'est pas indiquée."),
    ((), ("USD",), [("40.00", "EUR", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture, qui n'est pas indiquée, ni dans la "
     "devise de comptabilisation (USD)."),
    # Devise de comptabilisation présente et vide.
    (("EUR",), ("",), [("40.00", "EUR", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de comptabilisation, déclarée sans valeur."),
])
def test_r055_names_the_currency_in_which_no_vat_total_is_expressed(document, tax, totals, missing):
    model = _context_model(document=document, tax=tax, totals=[
        _total(_amount(text, currency, has_subtotal=subtotals or None), subtotals=subtotals)
        for text, currency, subtotals in totals])
    (error,) = CHECKS[R055](model)
    assert error.message == SIGN_PREFIX + missing
    assert error.recommendation == ADVICE_SIGN_OPERAND
    assert_reads_like_plain_french(error.message)


def test_r055_quotes_every_amount_of_each_sequence():
    model = _context_model(totals=[
        _total(_amount("40.00", "EUR", has_subtotal=True), _amount(" 2.00\n", "EUR", has_subtotal=True), subtotals=True),
        _total(_amount("-38.50", "USD")), _total(_amount("-1.25", "USD"))])
    (error,) = CHECKS[R055](model)
    assert error.message == (
        "Le montant total de TVA (40.00 EUR et 2.00 EUR) et le montant total de TVA dans la devise de "
        "comptabilisation (-38.50 USD et -1.25 USD) sont de signes opposés.")
    assert error.received_value == "-38.50 USD et -1.25 USD" and error.recommendation == ADVICE_SIGN


# (élément, parent, position de la ligne de facture) -> (désignation en tête de phrase, nom du champ, accord)
AMOUNT_LABELS = [
    ("cbc:Amount", "cac:AllowanceCharge", None, "Le montant de la remise ou de la charge",
     "Montant de la remise ou de la charge", "exprimé"),
    ("cbc:Amount", "cac:AllowanceCharge", 2, "Le montant de la remise ou de la charge de la ligne de facture n° 2",
     "Montant de la remise ou de la charge", "exprimé"),
    ("cbc:Amount", "cac:PaymentTerms", None, "Le montant", "Montant", "exprimé"),
    ("cbc:BaseAmount", "cac:AllowanceCharge", None, "Le montant de base de la remise ou de la charge",
     "Montant de base de la remise ou de la charge", "exprimé"),
    ("cbc:BaseAmount", "cac:Autre", None, "Le montant de base", "Montant de base", "exprimé"),
    ("cbc:PriceAmount", "cac:Price", 3, "Le prix unitaire de la ligne de facture n° 3", "Prix unitaire", "exprimé"),
    ("cbc:TaxAmount", "cac:TaxSubtotal", None, "Le montant de TVA d'une ventilation",
     "Montant de TVA d'une ventilation", "exprimé"),
    ("cbc:TaxAmount", "cac:TaxTotal", None, "Le montant total de TVA", "Montant total de TVA", "exprimé"),
    ("cbc:TaxableAmount", "cac:TaxSubtotal", None, "La base imposable d'une ventilation de TVA",
     "Base imposable d'une ventilation de TVA", "exprimée"),
    ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal", None, "Le total des lignes", "Total des lignes", "exprimé"),
    ("cbc:LineExtensionAmount", "cac:InvoiceLine", 1, "Le montant net de la ligne de facture n° 1", "Montant net",
     "exprimé"),
    ("cbc:TaxExclusiveAmount", "cac:LegalMonetaryTotal", None, "Le montant total hors TVA", "Montant total hors TVA",
     "exprimé"),
    ("cbc:TaxInclusiveAmount", "cac:LegalMonetaryTotal", None, "Le montant total TTC", "Montant total TTC", "exprimé"),
    ("cbc:AllowanceTotalAmount", "cac:LegalMonetaryTotal", None, "Le total des remises", "Total des remises",
     "exprimé"),
    ("cbc:ChargeTotalAmount", "cac:LegalMonetaryTotal", None, "Le total des charges", "Total des charges", "exprimé"),
    ("cbc:PrepaidAmount", "cac:LegalMonetaryTotal", None, "Le montant déjà payé", "Montant déjà payé", "exprimé"),
    ("cbc:PayableRoundingAmount", "cac:LegalMonetaryTotal", None, "L'arrondi du montant à payer",
     "Arrondi du montant à payer", "exprimé"),
    ("cbc:PayableAmount", "cac:LegalMonetaryTotal", None, "Le montant à payer", "Montant à payer", "exprimé"),
]


@pytest.mark.parametrize("element, parent, position, designation, field_name, agreement", AMOUNT_LABELS,
                         ids=[f"{element[4:]}:{parent[4:]}:{position}" for element, parent, position, *_ in AMOUNT_LABELS])
def test_r051_names_each_amount_with_its_article_and_agreement(element, parent, position, designation, field_name,
                                                              agreement):
    model = _context_model(tax=())
    model.amount_occurrences = [_amount("12.50", "USD", element=element, parent=parent,
                                        has_subtotal=True if parent == "cac:TaxTotal" else None, line_position=position)]
    (error,) = CHECKS[R051](model)
    assert error.message == f"{designation} (12.50) est {agreement} en USD, alors que la devise de la facture est EUR."
    assert error.field_name == field_name and error.recommendation == ADVICE_CURRENCY
    assert_reads_like_plain_french(error.message)


def test_r051_amount_label_table_covers_the_context_of_the_official_rule():
    names = {element for element, *_ in AMOUNT_LABELS}
    assert names == {"cbc:Amount", "cbc:BaseAmount", "cbc:PriceAmount", "cbc:TaxAmount", "cbc:TaxableAmount",
                     "cbc:LineExtensionAmount", "cbc:TaxExclusiveAmount", "cbc:TaxInclusiveAmount",
                     "cbc:AllowanceTotalAmount", "cbc:ChargeTotalAmount", "cbc:PrepaidAmount",
                     "cbc:PayableRoundingAmount", "cbc:PayableAmount"}
    assert len(names) == 13                                             # quatorze alternatives, cbc:TaxAmount deux fois


def test_r051_other_formulations():
    model = _context_model(tax=())
    payable = dict(element="cbc:PayableAmount", parent="cac:LegalMonetaryTotal")
    # Montant sans attribut de devise (impossible après le XSD) : la comparaison est fausse.
    model.amount_occurrences = [_amount("12.50", None, **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == "Le montant à payer (12.50) n'indique aucune devise, alors que la devise de la facture est EUR."
    assert error.received_value is None and error.expected_value == "EUR"
    # Plusieurs devises de la facture (impossible après le XSD) : l'une d'elles suffit ; sinon elles sont citées.
    model = _context_model(document=("EUR", "CHF"), tax=())
    model.amount_occurrences = [_amount("12.50", "CHF", **payable)]
    assert CHECKS[R051](model) == []
    model.amount_occurrences = [_amount("12.50", "USD", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en USD, alors que la devise de la facture est EUR ou CHF.")
    # Devise de la facture présente mais sans valeur : elle n'est pas indiquée.
    model = _context_model(document=(" ",), tax=())
    model.amount_occurrences = [_amount("12.50", "USD", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en USD, mais la devise de la facture n'est pas indiquée : les deux "
        "devises ne peuvent pas être comparées.")
    assert error.recommendation == ADVICE_DOCUMENT_CURRENCY and error.expected_value is None
    # Code de la devise de la facture entouré d'espaces : mêmes codes, écrits différemment.
    model = _context_model(document=("\n EUR ",), tax=())
    model.amount_occurrences = [_amount("12.50", "EUR", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en EUR, mais ce code de devise et celui de la facture ne sont pas "
        "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.")
    assert error.recommendation == ADVICE_WRITING and (error.received_value, error.expected_value) == ("EUR", "EUR")
    # Même formulation pour un montant féminin : l'accord suit le nom du montant.
    model.amount_occurrences = [_amount("12.50", "EUR", element="cbc:TaxableAmount", parent="cac:TaxSubtotal")]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "La base imposable d'une ventilation de TVA (12.50) est exprimée en EUR, mais ce code de devise et celui de "
        "la facture ne sont pas écrits exactement de la même façon : l'un des deux comporte des espaces ou des "
        "retours à la ligne.")
    assert_reads_like_plain_french(error.message)


def test_r054_and_r005_wording_for_a_document_placed_inside_the_invoice():
    model = _reference()
    nested = UblDocumentContext(
        is_root=False, buyer_references=["REF"], document_currency_codes=["EUR"], tax_currency_codes=["USD"],
        tax_totals=[_total(_amount("1.00", "EUR", has_subtotal=True), subtotals=True), _total(), _total()],
        location=XmlLocation(path="/ubl:Invoice/x/ubl:Invoice", line=9))
    model.document_contexts = list(model.document_contexts) + [nested]
    (error,) = CHECKS[R054](model)
    assert error.message == (
        "Une devise de comptabilisation de la TVA est indiquée (USD), mais ce document contient 2 totaux de TVA sans "
        "ventilation, alors qu'il n'en faut qu'un seul.")
    assert error.xml_tag == "/ubl:Invoice/x/ubl:Invoice/cac:TaxTotal"
    nested.tax_currency_codes, nested.tax_totals = [], nested.tax_totals[:2]
    (error,) = CHECKS[R054](model)
    assert error.message == (
        "Un document placé à l'intérieur de la facture contient un total de TVA sans ventilation, alors qu'aucune "
        "devise de comptabilisation de la TVA n'est indiquée.")


# ============================================================
# Registre des templates Peppol : fermé ; les autres registres ne changent pas
# ============================================================

def test_peppol_templates_are_a_closed_registry_and_the_other_registries_are_untouched():
    assert mt.PEPPOL_INVOICE_REGISTRY.template_ids() == TEMPLATE_IDS and len(TEMPLATE_IDS) == 16
    assert tuple(sorted(t.template_id for t in mt.PEPPOL_INVOICE_TEMPLATES)) == TEMPLATE_IDS
    assert {template_id.split(".")[1] for template_id in TEMPLATE_IDS} == set(RULES_WITH_MESSAGES)
    assert all(t.message_type == "BUSINESS" and t.optional_placeholders == frozenset() for t in mt.PEPPOL_INVOICE_TEMPLATES)
    assert mt.peppol_template_id(R003) == "peppol.PEPPOL-EN16931-R003"
    assert mt.peppol_template_id(R053, "aucun") == "peppol.PEPPOL-EN16931-R053.aucun"
    fresh = mt.build_peppol_invoice_registry()
    assert fresh is not mt.PEPPOL_INVOICE_REGISTRY and fresh.template_ids() == TEMPLATE_IDS
    # Les registres existants gardent exactement leur contenu (compteurs figés) ; aucun texte Peppol n'y entre,
    # aucun texte EN 16931 n'entre dans le registre Peppol.
    assert mt.PILOT_REGISTRY.template_ids() == ("legacy.BR-S-9", "legacy.G1.01", "legacy.G1.07")
    assert len(mt.EN16931_REGISTRY.template_ids()) == 37 and len(mt.EN16931_INVOICE_REGISTRY.template_ids()) == 65
    for registry in (mt.PILOT_REGISTRY, mt.EN16931_REGISTRY, mt.EN16931_INVOICE_REGISTRY):
        assert not any(template_id.startswith("peppol.") for template_id in registry.template_ids())
        assert not set(registry.template_ids()) & set(TEMPLATE_IDS)
    assert all(template_id.startswith("peppol.PEPPOL-EN16931-R") for template_id in TEMPLATE_IDS)
    # La règle interceptée en amont (R001) et la règle qui n'émet jamais de violation (R004) n'ont aucun texte.
    for without_text in ("PEPPOL-EN16931-R001", "PEPPOL-EN16931-R004"):
        assert not any(without_text in template_id for template_id in TEMPLATE_IDS)


def test_r007_message_quotes_the_value_as_read_and_the_standard_identifier_of_the_registry():
    """La valeur lue est citée telle qu'un lecteur la verrait (texte entier,
    espaces normalisés) ; la recommandation cite l'identifiant du processus de
    facturation courant, tiré du registre des profils, jamais une autre valeur."""
    from profiles import registry
    model = _reference()
    model.document_contexts[0].profile_ids = ["\n  urn:exemple:processus\t inconnu  "]
    (error,) = CHECKS[R007](model)
    assert error.message == (
        "L'identifiant du processus de facturation (« urn:exemple:processus inconnu ») n'est pas l'un des "
        "identifiants de processus admis par Peppol.")
    assert error.recommendation == (
        "Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
        "facturation Peppol courante : « " + registry.PEPPOL_BIS_PROCESS_IDS[0] + " »), puis relancez la validation.")
    assert (error.field_name, error.bt, error.received_value) == (
        "Identifiant du processus de facturation", "BT-23", "urn:exemple:processus inconnu")
    assert_reads_like_plain_french(error.message)
    assert_reads_like_plain_french(error.recommendation)
    # Identifiant sans valeur (impossible pour un document reconnu) : rien n'est cité entre guillemets.
    model.document_contexts[0].profile_ids = ["  "]
    (error,) = CHECKS[R007](model)
    assert error.message == (
        "L'identifiant du processus de facturation n'est pas l'un des identifiants de processus admis par Peppol.")
    assert error.received_value is None
    # Le gabarit ne contient aucun identifiant : la valeur citée vient de la règle.
    template = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R007")
    assert "urn:" not in template.message_pattern + template.recommendation_pattern
    assert template.required_placeholders == frozenset({"observed", "standard"})


def test_peppol_template_render_is_exact_and_fails_closed():
    rendered = mt.PEPPOL_INVOICE_REGISTRY.render(
        "peppol.PEPPOL-EN16931-R053.plusieurs", {"sujet": "La facture", "count": 3})
    assert rendered.message == "La facture contient 3 totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul."
    assert rendered.recommendation == ADVICE_GROUP
    with pytest.raises(mt.TemplateRenderError):
        mt.PEPPOL_INVOICE_REGISTRY.render("peppol.PEPPOL-EN16931-R053.plusieurs", {"sujet": "La facture"})
    for outside in ("peppol.PEPPOL-EN16931-R004", "peppol.PEPPOL-EN16931-R053", "en16931.BR-02", "legacy.G1.01"):
        with pytest.raises(mt.TemplateRenderError):
            mt.PEPPOL_INVOICE_REGISTRY.render(outside, {"sujet": "La facture", "document": "la facture",
                                                        "de_document": "de la facture"})
    # Un texte Peppol n'existe dans aucun autre registre.
    with pytest.raises(mt.TemplateRenderError):
        mt.EN16931_INVOICE_REGISTRY.render("peppol.PEPPOL-EN16931-R003", {"sujet": "La facture"})


def test_peppol_texts_never_reach_the_report_of_another_profile(tmp_path):
    report = validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path)).report
    assert "Peppol" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
    assert report["portee_validation"]["mention"].endswith("La conformité complète à EN 16931 n'a pas été établie.")
