# -*- coding: utf-8 -*-
"""R16-a, lot 1 — qualité des messages et recommandations de la facture EN 16931.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les 9 règles livrées pour la facture. Il applique le même critère
anti-artefacts que pour l'avoir (tests/test_creditnote_messages.py) : français
courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin
XML, aucun marqueur de template dans le texte affiché. Les identifiants restent
publiés dans leurs champs techniques.

La table RULE_MESSAGES a été écrite d'après les textes convenus pour la
facture (les phrases de l'avoir, avec « la facture » et l'accord qui en
découle ; BR-11 sur le modèle de BR-09), puis confrontée au vrai pipeline et
relue ligne à ligne ; elle n'est jamais régénérée pour faire passer un test.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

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
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in inv_rules.IMPLEMENTATIONS)
# Fautes d'accord ou d'élision qu'une substitution mécanique du nom du document pourrait produire.
_AGREEMENT_SLIPS = ("de le ", "de l'facture", "l'facture", "le facture", "du facture", "la avoir", "de la avoir",
                    "est établi,", "est établi.", "facture est absent.", "facture n'est pas renseignés")


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _business(report):
    return [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]


def assert_reads_like_plain_french_for_an_invoice(text, *, context=""):
    assert_reads_like_plain_french(text, context=context)
    assert "/ubl:" not in text and "avoir" not in text, (context, text)
    for slip in _AGREEMENT_SLIPS:
        assert slip not in text, (context, slip, text)


# ============================================================
# Les 9 règles : message et recommandation exacts, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule():
    assert {rule for _fixture, rule, _m, _r in RULE_MESSAGES} == set(DELIVERED_RULES)
    assert len(DELIVERED_RULES) == 9


@pytest.mark.parametrize("fixture, rule_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule}:{fixture[8:-4]}" for fixture, rule, _m, _r in RULE_MESSAGES])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    (entry,) = _business(report)                                   # une seule anomalie, un seul message
    assert (entry["regle"], entry["message"], entry["recommandation"]) == (rule_id, message, recommendation)
    assert_reads_like_plain_french_for_an_invoice(message, context=rule_id)
    assert_reads_like_plain_french_for_an_invoice(recommendation, context=rule_id)
    # Le message dit ce qui ne va pas, la recommandation dit quoi faire.
    assert recommendation.endswith(", puis relancez la validation.")
    assert recommendation.startswith(("Indiquez ", "Ajoutez ", "Renseignez "))
    assert message != recommendation
    # Détails techniques publiés à part, complets.
    assert entry["code"] == "REJ_SEMAN" and entry["champ_bt"].startswith(("BT-", "BG-"))
    assert entry["nom_champ"] and entry["balise_xml"].startswith("/ubl:Invoice")
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert entry in written["erreurs"]                           # texte réellement sérialisé


def test_every_business_message_of_the_corpus_reads_like_plain_french(tmp_path):
    """Toutes les fixtures du catalogue qui déclarent une violation : aucun
    message ni recommandation ne contient d'artefact, aucun n'est dupliqué dans
    un rapport, et chaque texte est l'un de ceux de la table."""
    table = {(rule, message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}
    seen = set()
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        fixtures = [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]
    assert len(fixtures) == 12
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
    assert seen == set(DELIVERED_RULES)                           # les 9 règles sont passées par le critère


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
