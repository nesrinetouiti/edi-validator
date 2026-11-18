# -*- coding: utf-8 -*-
"""R16-a, lots 1 et 2 — qualité des messages et recommandations de la facture EN 16931.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les 16 règles livrées pour la facture. Il applique le même critère
anti-artefacts que pour l'avoir (tests/test_creditnote_messages.py) : français
courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin
XML, aucun marqueur de template dans le texte affiché. Les identifiants restent
publiés dans leurs champs techniques.

La table RULE_MESSAGES a été écrite d'après les textes convenus pour la
facture (les phrases de l'avoir, avec « la facture » et l'accord qui en
découle ; BR-11 sur le modèle de BR-09 ; BR-CO-16 sur le modèle de BR-CO-15,
avec une formulation par branche de l'assertion), puis confrontée au vrai
pipeline et relue ligne à ligne ; elle n'est jamais régénérée pour faire passer
un test.
"""
from __future__ import annotations

import csv
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from models.credit_note import MonetaryAmount
from models.ubl_invoice import UblInvoiceLine
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.validator import validate_document, validate_invoice
from rules.common import en16931_invoice as inv_rules
from tests.test_creditnote_messages import ENGINE_MESSAGES as CREDIT_NOTE_ENGINE_MESSAGES
from tests.test_creditnote_messages import RULE_MESSAGES as CREDIT_NOTE_RULE_MESSAGES
from tests.test_creditnote_messages import assert_reads_like_plain_french

# fixture, règle, message exact, recommandation exacte
RULE_MESSAGES = [
    ('inv_r16_br02_numero_vide.xml', 'BR-02',
     "Le numéro de la facture n'est pas renseigné.",
     "Indiquez le numéro de la facture, puis relancez la validation."),
    ('inv_r16_br02_numero_espaces_xml.xml', 'BR-02',
     "Le numéro de la facture n'est pas renseigné.",
     "Indiquez le numéro de la facture, puis relancez la validation."),
    ('inv_r16_br04_type_absent.xml', 'BR-04',
     "Le type de document de la facture n'est pas renseigné.",
     'Indiquez le code du type de document, puis relancez la validation.'),
    ('inv_r16_br05_devise_absente.xml', 'BR-05',
     "La devise de la facture n'est pas renseignée.",
     "Indiquez le code de la devise dans laquelle la facture est établie, puis relancez la validation."),
    ('inv_r16_br06_nom_vendeur_absent.xml', 'BR-06',
     "Le nom du vendeur n'est pas renseigné.",
     'Indiquez le nom du vendeur (sa raison sociale), puis relancez la validation.'),
    ('inv_r16_br07_nom_acheteur_vide.xml', 'BR-07',
     "Le nom de l'acheteur n'est pas renseigné.",
     "Indiquez le nom de l'acheteur (sa raison sociale), puis relancez la validation."),
    ('inv_r16_br08_adresse_vendeur_absente.xml', 'BR-08',
     "L'adresse postale du vendeur est absente.",
     "Ajoutez l'adresse postale du vendeur, puis relancez la validation."),
    ('inv_r16_br09_pays_vendeur_absent.xml', 'BR-09',
     "Le pays du vendeur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse du vendeur, puis relancez la validation."),
    ('inv_r16_br10_adresse_acheteur_absente.xml', 'BR-10',
     "L'adresse postale de l'acheteur est absente.",
     "Ajoutez l'adresse postale de l'acheteur, puis relancez la validation."),
    ('inv_r16_br11_pays_acheteur_absent.xml', 'BR-11',
     "Le pays de l'acheteur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse de l'acheteur, puis relancez la validation."),
    ('inv_r16_br11_code_pays_espaces.xml', 'BR-11',
     "Le pays de l'acheteur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse de l'acheteur, puis relancez la validation."),
    # ---- Lot 2 : chaque fixture avec toutes ses violations, dans l'ordre d'exécution
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-12',
     "Le total des lignes de la facture (somme des montants nets) est absent.",
     "Ajoutez la somme des montants nets des lignes dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-CO-10',
     "Le total des lignes ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-CO-13',
     "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_brco10_montant_ligne_incoherent.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, "
     "soit 190.00 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_arrondi_refuse.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, "
     "soit 200.01 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
     "facture, soit 200.01 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_ligne_imbriquee_non_comptee.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
     "facture, dont 1 placée à l'intérieur d'un autre élément, soit 250.00 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-13',
     "Le montant total hors TVA de la facture est absent.",
     "Ajoutez le montant total hors TVA dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-CO-13',
     "Le montant total hors TVA ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : le montant total hors TVA est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-14',
     "Le montant total TTC de la facture est absent.",
     "Ajoutez le montant total TTC (TVA comprise) dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-CO-16',
     "Le montant à payer ne peut pas être vérifié : le montant total TTC est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_brco13_remise_non_deduite.xml', 'BR-CO-13',
     "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à partir de la "
     "somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (aucune).",
     "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
     "hors TVA ou la donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco13_arrondi_refuse.xml', 'BR-CO-13',
     "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (200.01) à partir de la "
     "somme des lignes (200.00), diminuée des remises (aucune) et augmentée des charges (0.005).",
     "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
     "hors TVA ou la donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_tva_incoherente.xml', 'BR-CO-15',
     "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté de la TVA "
     "(50.00), soit 250.00.",
     "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
     "donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_arrondi_refuse.xml', 'BR-CO-15',
     "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté de la TVA "
     "(40.005), soit 240.01.",
     "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
     "donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_deux_totaux_tva_meme_devise.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : 2 montants totaux de TVA sont exprimés dans la devise de "
     "la facture (EUR), alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise de la facture, puis relancez la validation."),
    ('inv_r16_brco15_aucun_total_tva_dans_la_devise.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : aucun montant total de TVA n'est exprimé dans la devise de "
     "la facture (EUR), alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise de la facture, puis relancez la validation."),
    ('inv_r16_brco16_montant_a_payer_incoherent.xml', 'BR-CO-16',
     "Le montant à payer indiqué (250.00 EUR) ne correspond pas au montant total TTC (240.00 EUR), alors "
     "qu'aucun montant déjà payé ni arrondi n'est indiqué.",
     "Vérifiez le montant total TTC et le montant à payer, puis corrigez la donnée erronée. Si un règlement a "
     "déjà été reçu, indiquez le montant déjà payé. Relancez ensuite la validation."),
    ('inv_r16_brco16_acompte_non_deduit.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
     "déjà payé (100.00 EUR), soit 140.00 EUR.",
     "Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la donnée "
     "erronée. Relancez ensuite la validation."),
    ('inv_r16_brco16_centime_refuse.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
     "déjà payé (0.006 EUR), soit 239.99 EUR.",
     "Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la donnée "
     "erronée. Relancez ensuite la validation."),
    ('inv_r16_brco16_arrondi_non_retire.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR), une fois l'arrondi (0.05 EUR) retiré, s'établit à 239.95 EUR et "
     "ne correspond pas au montant total TTC (240.00 EUR).",
     "Vérifiez le montant total TTC et l'arrondi, puis corrigez le montant à payer ou la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco16_acompte_et_arrondi_incoherents.xml', 'BR-CO-16',
     "Le montant à payer indiqué (141.05 EUR), une fois l'arrondi (0.05 EUR) retiré, s'établit à 141.00 EUR et "
     "ne correspond pas au total TTC (240.00 EUR) diminué du montant déjà payé (100.00 EUR), soit 140.00 EUR.",
     "Vérifiez le montant total TTC, le montant déjà payé et l'arrondi, puis corrigez le montant à payer ou la "
     "donnée erronée. Relancez ensuite la validation."),
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in inv_rules.IMPLEMENTATIONS)
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in inv_rules.IMPLEMENTATIONS}
# Règles du lot 2 communes à l'avoir et à la facture (BR-CO-16 n'est livrée que pour la facture).
LOT2_COMMON_RULES = ("BR-12", "BR-13", "BR-14", "BR-CO-13", "BR-CO-15")
# Fautes d'accord ou d'élision qu'une substitution mécanique du nom du document pourrait produire.
_AGREEMENT_SLIPS = ("de le ", "de l'facture", "l'facture", "le facture", "du facture", "la avoir", "de la avoir",
                    "est établi,", "est établi.", "facture n'est pas renseignés")
# « La facture est absent » : accord fautif lorsque la facture est le sujet. Lorsqu'elle complète un
# nom masculin (« Le montant total TTC de la facture est absent. »), l'accord au masculin est correct.
_MASCULINE_AFTER_INVOICE_SUBJECT = re.compile(r"(?<!de )\b[Ll]a facture est absent\b(?!e)")


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _business(report):
    return [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]


def assert_reads_like_plain_french_for_an_invoice(text, *, context=""):
    assert_reads_like_plain_french(text, context=context)
    assert "/ubl:" not in text and "avoir" not in text, (context, text)
    for slip in _AGREEMENT_SLIPS:
        assert slip not in text, (context, slip, text)
    assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(text) is None, (context, text)


def test_the_agreement_check_still_catches_a_masculine_agreement_with_the_invoice():
    for wrong in ("La facture est absent.", "Dans ce cas, la facture est absent."):
        assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(wrong) is not None, wrong
    for right in ("Le montant total TTC de la facture est absent.", "La facture est absente.",
                  "Le total des lignes de la facture (somme des montants nets) est absent."):
        assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(right) is None, right


# ============================================================
# Les 16 règles : message et recommandation exacts, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule():
    assert {rule for _fixture, rule, _m, _r in RULE_MESSAGES} == set(DELIVERED_RULES)
    assert len(DELIVERED_RULES) == 16


@pytest.mark.parametrize("fixture, rule_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule}:{fixture[8:-4]}" for fixture, rule, _m, _r in RULE_MESSAGES])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    # Le rapport contient exactement les anomalies que la table donne pour cette fixture, dans
    # l'ordre : une seule pour les fixtures du lot 1, plusieurs lorsqu'un total est absent (lot 2).
    expected = [(rule, text, advice) for name, rule, text, advice in RULE_MESSAGES if name == fixture]
    entries = _business(report)
    assert [(e["regle"], e["message"], e["recommandation"]) for e in entries] == expected
    (entry,) = [e for e in entries if e["regle"] == rule_id]       # un seul message par règle
    assert (entry["message"], entry["recommandation"]) == (message, recommendation)
    assert_reads_like_plain_french_for_an_invoice(message, context=rule_id)
    assert_reads_like_plain_french_for_an_invoice(recommendation, context=rule_id)
    # Le message dit ce qui ne va pas, la recommandation dit quoi faire.
    assert recommendation.endswith((", puis relancez la validation.", " Relancez ensuite la validation."))
    assert recommendation.startswith(("Indiquez ", "Ajoutez ", "Renseignez ", "Vérifiez ", "Complétez ",
                                      "Faites figurer "))
    assert message != recommendation
    # Détails techniques publiés à part, complets.
    assert entry["code"] == "REJ_SEMAN" and entry["champ_bt"].startswith(("BT-", "BG-"))
    assert entry["nom_champ"] and entry["balise_xml"].startswith("/ubl:Invoice")
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert entry in written["erreurs"]                           # texte réellement sérialisé


def test_recommendations_of_the_calculation_rules_never_state_the_value_to_enter():
    """Une recommandation dit quoi vérifier ; elle ne contient aucun montant
    (le montant calculé figure dans le message, pas dans la consigne)."""
    for _fixture, rule_id, _message, recommendation in RULE_MESSAGES:
        if rule_id.startswith("BR-CO-"):
            assert not any(character.isdigit() for character in recommendation), (rule_id, recommendation)


def test_every_business_message_of_the_corpus_reads_like_plain_french(tmp_path):
    """Toutes les fixtures du catalogue qui déclarent une violation : aucun
    message ni recommandation ne contient d'artefact, aucun n'est dupliqué dans
    un rapport, et chaque texte est l'un de ceux de la table."""
    table = {(rule, message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}
    seen = set()
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        fixtures = [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]
    assert len(fixtures) == 31                                    # 12 du lot 1, 19 du lot 2
    for name in fixtures:
        entries = _business(_run(name, tmp_path / name).report)
        assert entries, name
        texts = [(e["regle"], e["message"]) for e in entries]
        assert len(texts) == len(set(texts)), name                # aucune violation affichée deux fois
        for entry in entries:
            assert_reads_like_plain_french_for_an_invoice(entry["message"], context=name)
            assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=name)
            assert (entry["regle"], entry["message"], entry["recommandation"]) in table, name
            seen.add(entry["regle"])
    assert seen == set(DELIVERED_RULES)                           # les 16 règles sont passées par le critère


def test_common_rules_say_the_same_thing_as_for_the_credit_note_with_the_invoice_named():
    """Pour les règles communes, la phrase de la facture est celle de l'avoir où
    « l'avoir » devient « la facture » ; seul l'accord de BR-05 diffère."""
    credit_note = {rule: (message, recommendation)
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES}
    invoice = {rule: (message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}

    def named(text):
        return text.replace("de l'avoir", "de la facture").replace("l'avoir", "la facture")

    for rule_id in ("BR-02", "BR-04", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10"):
        assert invoice[rule_id] == (named(credit_note[rule_id][0]), named(credit_note[rule_id][1])), rule_id
    message, recommendation = credit_note["BR-05"]
    assert invoice["BR-05"] == (named(message), named(recommendation).replace("est établi,", "est établie,"))
    # BR-11 : pendant de BR-09 pour l'acheteur.
    assert invoice["BR-11"] == (invoice["BR-09"][0].replace("du vendeur", "de l'acheteur"),
                                invoice["BR-09"][1].replace("du vendeur", "de l'acheteur"))


def test_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot1_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-04", "Le type de document de la facture n'est pas renseigné."),
        ("BR-05", "La devise de la facture n'est pas renseignée."),
        ("BR-07", "Le nom de l'acheteur n'est pas renseigné."),
        ("BR-08", "L'adresse postale du vendeur est absente."),
        ("BR-11", "Le pays de l'acheteur n'est pas renseigné dans son adresse."),
    ]
    assert len({e["recommandation"] for e in entries}) == 5


def test_lot_2_common_rules_say_the_same_thing_as_for_the_credit_note_with_the_invoice_named():
    """Totaux et calculs communs : mêmes gabarits que pour l'avoir. Toute
    recommandation de la facture est celle de l'avoir où « l'avoir » devient
    « la facture » ; lorsque les montants des deux fixtures sont les mêmes, le
    message l'est aussi."""
    def named(text):
        return text.replace("de l'avoir", "de la facture").replace("l'avoir", "la facture")

    credit_note = {(rule, named(message), named(recommendation))
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES if rule in LOT2_COMMON_RULES}
    credit_note_advice = {(rule, recommendation) for rule, _message, recommendation in credit_note}
    invoice = {(rule, message, recommendation)
               for _fixture, rule, message, recommendation in RULE_MESSAGES if rule in LOT2_COMMON_RULES}
    assert {rule for rule, _m, _r in invoice} == set(LOT2_COMMON_RULES)
    for rule, _message, recommendation in invoice:
        assert (rule, recommendation) in credit_note_advice, (rule, recommendation)
    # Phrases identiques d'un type de document à l'autre (au nom du document près).
    identical = invoice & credit_note
    assert {(rule, message) for rule, message, _r in identical} == {
        ("BR-12", "Le total des lignes de la facture (somme des montants nets) est absent."),
        ("BR-13", "Le montant total hors TVA de la facture est absent."),
        ("BR-14", "Le montant total TTC de la facture est absent."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : il est absent."),
        ("BR-CO-13", "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à "
                     "partir de la somme des lignes (200.00), diminuée des remises (10.00) et augmentée des "
                     "charges (aucune)."),
        ("BR-CO-15", "Le montant total TTC ne peut pas être vérifié : il est absent."),
        ("BR-CO-15", "Le montant total TTC ne peut pas être vérifié : 2 montants totaux de TVA sont exprimés dans "
                     "la devise de la facture (EUR), alors qu'un seul est attendu."),
    }


def test_lot_2_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot2_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-12", "Le total des lignes de la facture (somme des montants nets) est absent."),
        ("BR-CO-10", "Le total des lignes ne peut pas être vérifié : il est absent."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente."),
        ("BR-CO-15", "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté "
                     "de la TVA (50.00), soit 250.00."),
        ("BR-CO-16", "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué "
                     "du montant déjà payé (100.00 EUR), soit 140.00 EUR."),
    ]
    assert len({e["message"] for e in entries}) == 5
    # Les deux calculs privés de la somme des lignes donnent la même consigne (compléter les totaux).
    assert [e["recommandation"] for e in entries].count(
        "Complétez les totaux de la facture, puis relancez la validation.") == 2
    assert len({e["recommandation"] for e in entries}) == 4
    for entry in entries:
        assert_reads_like_plain_french_for_an_invoice(entry["message"], context=entry["regle"])
        assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=entry["regle"])


# ============================================================
# Formulations sans fixture dédiée (variantes), à partir du modèle
# ============================================================

def _reference():
    return parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))


def _amount(text, currency="EUR"):
    return MonetaryAmount(raw_text=text, value=Decimal(text), currency_id=currency, source_line=1)


def _only(errors):
    assert len(errors) == 1
    assert_reads_like_plain_french_for_an_invoice(errors[0].message)
    assert_reads_like_plain_french_for_an_invoice(errors[0].recommendation)
    return errors[0]


def test_absent_operands_are_named_with_correct_agreement():
    model = _reference()
    model.monetary_total.tax_exclusive_amount = model.monetary_total.line_extension_amount = None
    assert _only(CHECKS["BR-CO-13"](model)).message == (
        "Le montant total hors TVA ne peut pas être vérifié : il est absent, de même que la somme des lignes.")
    both = _reference()
    both.monetary_total.tax_exclusive_amount = both.monetary_total.tax_inclusive_amount = None
    assert _only(CHECKS["BR-CO-15"](both)).message == (
        "Le montant total TTC ne peut pas être vérifié : il est absent, de même que le montant total hors TVA.")
    # BR-CO-16 : le montant à payer ne peut pas être absent après le contrôle de structure ; la
    # formulation existe pour le cas où le modèle est construit sans lui.
    payable = _reference()
    payable.monetary_total.payable_amount = None
    error = _only(CHECKS["BR-CO-16"](payable))
    assert error.message == "Le montant à payer ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez les totaux de la facture, puis relancez la validation."
    payable.monetary_total.tax_inclusive_amount = None
    assert _only(CHECKS["BR-CO-16"](payable)).message == (
        "Le montant à payer ne peut pas être vérifié : il est absent, de même que le montant total TTC.")


def _line(text, line_id, currency="EUR"):
    return UblInvoiceLine(line_id=line_id, line_extension_amount=_amount(text, currency=currency), source_line=1)


def test_br_co_10_says_how_many_lines_were_added_up_and_how_many_are_nested():
    advice = ("Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
              "Relancez ensuite la validation.")
    # Trois lignes de niveau document.
    model = _reference()
    model.lines = [_line("100.00", "1"), _line("60.00", "2"), _line("30.00", "3")]
    error = _only(CHECKS["BR-CO-10"](model))
    assert error.message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 3 lignes de "
        "facture, soit 190.00 EUR.")
    assert (error.recommendation, error.received_value, error.expected_value) == (advice, "200.00", "190.00")
    # Plusieurs lignes imbriquées : accord au pluriel.
    model.nested_lines = [_line("5.00", "N1"), _line("2.50", "N2")]
    assert _only(CHECKS["BR-CO-10"](model)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 5 lignes de "
        "facture, dont 2 placées à l'intérieur d'un autre élément, soit 197.50 EUR.")
    # Une seule ligne, et elle est imbriquée (aucune ligne de niveau document : impossible après le XSD).
    only_nested = _reference()
    only_nested.lines, only_nested.nested_lines = [], [_line("50.00", "N1")]
    assert _only(CHECKS["BR-CO-10"](only_nested)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, placée "
        "à l'intérieur d'un autre élément, soit 50.00 EUR.")
    # Aucune ligne (impossible après le XSD) : la somme vaut zéro, et le message le dit.
    none = _reference()
    none.lines = []
    assert _only(CHECKS["BR-CO-10"](none)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des lignes de "
        "facture (aucun montant de ligne), soit 0.00 EUR.")


def test_br_co_10_amounts_are_shown_as_declared_with_their_currency():
    # Total déclaré tel quel ; la somme calculée ne reçoit une devise que si tous les montants déclarent la même.
    model = _reference()
    model.monetary_total.line_extension_amount = _amount("200.5", currency="USD")
    model.lines = [_line("100", "1", currency="USD"), _line("100.004", "2", currency="USD")]
    error = _only(CHECKS["BR-CO-10"](model))
    assert error.message == (
        "Le total des lignes indiqué (200.5 USD) ne correspond pas à la somme des montants nets des 2 lignes de "
        "facture, soit 200.00 USD.")
    assert (error.received_value, error.expected_value) == ("200.5", "200.00")
    mixed = _reference()
    mixed.lines = [_line("100.00", "1"), _line("50.00", "2", currency="USD")]
    assert _only(CHECKS["BR-CO-10"](mixed)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
        "facture, soit 150.00.")
    # Total déclaré absent : aucune somme n'est publiée.
    absent = _reference()
    absent.monetary_total.line_extension_amount = None
    error = _only(CHECKS["BR-CO-10"](absent))
    assert error.message == "Le total des lignes ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez les totaux de la facture, puis relancez la validation."
    assert error.expected_value is None


def test_br_co_13_names_every_operand_it_used():
    model = _reference()
    model.monetary_total.allowance_total_amount = _amount("10.00")
    model.monetary_total.charge_total_amount = _amount("5.00")
    assert _only(CHECKS["BR-CO-13"](model)).message == (
        "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (195.00) à partir de la "
        "somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (5.00).")
    exact = _reference()                                            # sans remise ni charge : égalité exacte
    exact.monetary_total.tax_exclusive_amount = _amount("210.00")
    assert _only(CHECKS["BR-CO-13"](exact)).message == (
        "Le montant total hors TVA indiqué (210.00) ne correspond pas au montant calculé (200.00) à partir de la "
        "somme des lignes (200.00).")


def test_br_co_16_amounts_are_shown_as_declared_with_their_currency():
    # Montants déclarés tels quels (ni reformatés ni arrondis), chacun avec sa devise déclarée.
    model = _reference()
    model.monetary_total.tax_inclusive_amount = _amount("1240.5", currency="USD")
    model.monetary_total.payable_amount = _amount("1240.50", currency="USD")
    model.monetary_total.prepaid_amount = _amount("40", currency="USD")
    error = _only(CHECKS["BR-CO-16"](model))
    assert error.message == (
        "Le montant à payer indiqué (1240.50 USD) ne correspond pas au total TTC (1240.5 USD) diminué du montant "
        "déjà payé (40 USD), soit 1200.50 USD.")
    assert (error.received_value, error.expected_value) == ("1240.50", "1200.50")
    # Devises déclarées différentes : chaque montant garde la sienne, le montant calculé n'en reçoit aucune.
    mixed = _reference()
    mixed.monetary_total.prepaid_amount = _amount("100.00", currency="USD")
    assert _only(CHECKS["BR-CO-16"](mixed)).message == (
        "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
        "déjà payé (100.00 USD), soit 140.00.")
    # Sans montant déjà payé ni arrondi : le total TTC est comparé tel quel, sans arrondi.
    exact = _reference()
    exact.monetary_total.tax_inclusive_amount = _amount("240.004")
    error = _only(CHECKS["BR-CO-16"](exact))
    assert error.message == (
        "Le montant à payer indiqué (240.00 EUR) ne correspond pas au montant total TTC (240.004 EUR), alors "
        "qu'aucun montant déjà payé ni arrondi n'est indiqué.")
    assert error.expected_value == "240.004"


def test_br_co_16_rounding_formulations_state_the_comparison_actually_made():
    # Arrondi négatif, sans montant déjà payé.
    negative = _reference()
    negative.monetary_total.payable_rounding_amount = _amount("-0.03")
    error = _only(CHECKS["BR-CO-16"](negative))
    assert error.message == (
        "Le montant à payer indiqué (240.00 EUR), une fois l'arrondi (-0.03 EUR) retiré, s'établit à 240.03 EUR et "
        "ne correspond pas au montant total TTC (240.00 EUR).")
    assert error.expected_value == "239.97"
    # Le total TTC n'est pas arrondi lorsqu'aucun montant déjà payé n'en est déduit : le message montre
    # les deux valeurs réellement comparées, et aucune valeur attendue égale au montant déclaré n'est publiée.
    unrounded = _reference()
    unrounded.monetary_total.tax_inclusive_amount = _amount("240.004")
    unrounded.monetary_total.payable_amount = _amount("240.004")
    unrounded.monetary_total.payable_rounding_amount = _amount("0")
    error = _only(CHECKS["BR-CO-16"](unrounded))
    assert error.message == (
        "Le montant à payer indiqué (240.004 EUR), une fois l'arrondi (0 EUR) retiré, s'établit à 240.00 EUR et "
        "ne correspond pas au montant total TTC (240.004 EUR).")
    assert error.expected_value is None


# ============================================================
# Messages du moteur et mention de portée, pour une facture
# ============================================================

@pytest.mark.parametrize("fixture, code, message, recommendation", CREDIT_NOTE_ENGINE_MESSAGES,
                         ids=[m[0][3:-4] for m in CREDIT_NOTE_ENGINE_MESSAGES])
def test_engine_messages_are_the_same_for_an_invoice(tmp_path, fixture, code, message, recommendation):
    """Les messages du moteur (profil non reconnu, déclaration de version) ne
    dépendent pas du type de document : mêmes textes que pour l'avoir."""
    report = _run("inv_" + fixture[3:], tmp_path).report
    assert [e["code"] for e in report["erreurs"]] == [code]
    entry = report["erreurs"][0]
    assert entry["niveau"] != "REGLE METIER"                       # jamais présenté comme une violation métier
    assert (entry["message"], entry["recommandation"]) == (message, recommendation)
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    for text in (message, recommendation):
        assert "EN16931_CORE_UBL_INVOICE" not in text and "cbc:" not in text


def test_partial_scope_mentions_are_readable(tmp_path):
    for name in ("inv_en16931_valide.xml", "inv_r16_lot1_erreurs_multiples.xml",
                 "inv_en16931_erreurs_xsd_multiples.xml", "inv_en16931_ubl_2_0.xml"):
        scope = _run(name, tmp_path / name).report["portee_validation"]
        assert_reads_like_plain_french_for_an_invoice(scope["mention"], context=name)
        assert "EN 16931" in scope["mention"]
        for detail in scope["detail_non_evaluees"]:
            assert detail["explication"] and "_" not in detail["explication"]


def test_aife_messages_are_untouched(tmp_path):
    report = validate_invoice(str(PROJECT_ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_06_multiple_errors.xml"),
                              output_dir=str(tmp_path))
    assert [e["regle"] for e in report["erreurs"]] == ["BR-S-9", "G1.01", "G1.07"]
    assert report["erreurs"][1]["message"] == (
        "Le type de facture '999' n'est pas dans la liste officielle autorisée par l'AIFE.")
    assert "portee_validation" not in report
