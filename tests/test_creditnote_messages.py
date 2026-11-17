# -*- coding: utf-8 -*-
"""R14-FINAL — qualité des messages et recommandations de l'avoir EN 16931.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les 30 règles livrées (toutes leurs formulations) et pour les
messages du moteur atteignables par un avoir. Il applique un critère
anti-artefacts : français courant, phrase complète, aucun identifiant de
règle ou de champ, aucun chemin XML, aucun marqueur de template dans le texte
affiché. Les identifiants restent publiés dans leurs champs techniques.

La table RULE_MESSAGES a été relevée par le vrai pipeline puis relue ligne à
ligne ; elle n'est jamais régénérée pour faire passer un test.
"""
from __future__ import annotations

import csv
import dataclasses
import json
import re
from pathlib import Path

import pytest

from models.credit_note import DocumentPeriod, TaxCategoryOccurrence, XmlLocation
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from pipeline.validator import validate_document, validate_invoice
from profiles.resolution_context import ValidationTargetContext
from rules.common import en16931_creditnote as cn_rules

# fixture, règle, message exact, recommandation exacte
RULE_MESSAGES = [
    ('cn_r14_br02_numero_espaces_xml.xml', 'BR-02',
     "Le numéro de l'avoir n'est pas renseigné.",
     "Indiquez le numéro de l'avoir, puis relancez la validation."),
    ('cn_r14_br04_type_absent.xml', 'BR-04',
     "Le type de document de l'avoir n'est pas renseigné.",
     'Indiquez le code du type de document, puis relancez la validation.'),
    ('cn_r14_br05_devise_absente.xml', 'BR-05',
     "La devise de l'avoir n'est pas renseignée.",
     "Indiquez le code de la devise dans laquelle l'avoir est établi, puis relancez la validation."),
    ('cn_r14_br06_nom_vendeur_absent.xml', 'BR-06',
     "Le nom du vendeur n'est pas renseigné.",
     'Indiquez le nom du vendeur (sa raison sociale), puis relancez la validation.'),
    ('cn_r14_br07_nom_acheteur_vide.xml', 'BR-07',
     "Le nom de l'acheteur n'est pas renseigné.",
     "Indiquez le nom de l'acheteur (sa raison sociale), puis relancez la validation."),
    ('cn_r14_br08_adresse_vendeur_absente.xml', 'BR-08',
     "L'adresse postale du vendeur est absente.",
     "Ajoutez l'adresse postale du vendeur, puis relancez la validation."),
    ('cn_r14_br09_pays_vendeur_absent.xml', 'BR-09',
     "Le pays du vendeur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse du vendeur, puis relancez la validation."),
    ('cn_r14_br10_adresse_acheteur_absente.xml', 'BR-10',
     "L'adresse postale de l'acheteur est absente.",
     "Ajoutez l'adresse postale de l'acheteur, puis relancez la validation."),
    ('cn_r14_br12_somme_lignes_absente.xml', 'BR-12',
     "Le total des lignes de l'avoir (somme des montants nets) est absent.",
     "Ajoutez la somme des montants nets des lignes dans les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_br13_total_ht_absent.xml', 'BR-13',
     "Le montant total hors TVA de l'avoir est absent.",
     "Ajoutez le montant total hors TVA dans les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_br14_total_ttc_absent.xml', 'BR-14',
     "Le montant total TTC de l'avoir est absent.",
     "Ajoutez le montant total TTC (TVA comprise) dans les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_br45_base_imposable_absente.xml', 'BR-45',
     'La base imposable est absente de la ventilation de TVA n° 1.',
     'Ajoutez la base imposable de cette ventilation de TVA, puis relancez la validation.'),
    ('cn_r14_br47_br48_regime_non_tva.xml', 'BR-47',
     "La ventilation de TVA n° 1 n'est pas rattachée au régime de la TVA.",
     'Indiquez « VAT » comme régime de taxe de cette ventilation, puis relancez la validation.'),
    ('cn_r14_br47_code_categorie_absent.xml', 'BR-47',
     "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA n° 1.",
     'Indiquez le code de la catégorie de TVA de cette ventilation, puis relancez la validation.'),
    ('cn_r14_br47_br48_regime_non_tva.xml', 'BR-48',
     "La ventilation de TVA n° 1 n'est pas rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.",
     'Indiquez « VAT » comme régime de taxe de cette ventilation, puis relancez la validation.'),
    ('cn_r14_br48_taux_absent.xml', 'BR-48',
     'Le taux de TVA est absent de la ventilation de TVA n° 1.',
     'Indiquez le taux de TVA de cette ventilation, puis relancez la validation. Seule la catégorie « hors champ de la TVA » (code O) dispense de taux.'),
    ('cn_r14_br21_identifiant_ligne_blanc.xml', 'BR-21',
     "La ligne d'avoir n° 1 n'a pas d'identifiant.",
     'Attribuez un identifiant à cette ligne, puis relancez la validation.'),
    ('cn_r14_br22_quantite_absente.xml', 'BR-22',
     "La quantité est absente de la ligne d'avoir n° 1.",
     'Indiquez la quantité créditée sur cette ligne, puis relancez la validation.'),
    ('cn_r14_br24_montant_ligne_absent.xml', 'BR-24',
     "Le montant net est absent de la ligne d'avoir n° 1.",
     'Indiquez le montant net de cette ligne, puis relancez la validation.'),
    ('cn_r14_br25_nom_article_vide.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la ligne d'avoir n° 1.",
     "Indiquez le nom de l'article de cette ligne, puis relancez la validation."),
    ('cn_r14_br26_prix_absent.xml', 'BR-26',
     "Le prix net unitaire de l'article est absent de la ligne d'avoir n° 1.",
     "Indiquez le prix net unitaire de l'article de cette ligne, puis relancez la validation."),
    ('cn_r14_br29_periode_document_incoherente.xml', 'BR-29',
     "La période de facturation de l'avoir se termine le 2026-03-01, avant son début le 2026-03-10.",
     'Corrigez les dates de la période de facturation : la date de fin ne peut pas précéder la date de début. Relancez ensuite la validation.'),
    ('cn_r14_occ_deux_periodes_document.xml', 'BR-29',
     "La période de facturation n° 2 de l'avoir se termine le 2026-03-10, avant son début le 2026-03-20.",
     'Corrigez les dates de la période de facturation : la date de fin ne peut pas précéder la date de début. Relancez ensuite la validation.'),
    ('cn_r14_br53_devise_tva_sans_total.xml', 'BR-53',
     "Une devise de comptabilisation de la TVA (USD) est indiquée, mais aucun montant total de TVA n'est exprimé dans cette devise.",
     "Ajoutez le montant total de TVA exprimé dans cette devise, ou retirez la devise de comptabilisation de la TVA si elle n'est pas nécessaire, puis relancez la validation."),
    ('cn_r14_lot4_erreurs_multiples.xml', 'BR-53',
     "Une devise de comptabilisation de la TVA (GBP) est indiquée, mais aucun montant total de TVA n'est exprimé dans cette devise.",
     "Ajoutez le montant total de TVA exprimé dans cette devise, ou retirez la devise de comptabilisation de la TVA si elle n'est pas nécessaire, puis relancez la validation."),
    ('cn_r14_br50_compte_sans_identifiant.xml', 'BR-50',
     "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 1).",
     "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation."),
    ('cn_r14_ublsr44_references_paiement_differentes.xml', 'UBL-SR-44',
     'Plusieurs références de paiement différentes sont indiquées (« REF-A », « REF-B ») ; une seule est admise.',
     "Conservez une seule référence de paiement pour l'ensemble des moyens de paiement, puis relancez la validation."),
    ('cn_r14_ublsr47_codes_paiement_differents.xml', 'UBL-SR-47',
     'Les moyens de paiement portent des codes différents (« 30 », « 58 ») ; ils doivent tous porter le même code.',
     'Harmonisez le code des moyens de paiement, puis relancez la validation.'),
    ('cn_r14_brcl16_code_paiement_hors_liste.xml', 'BR-CL-16',
     "Le code du moyen de paiement « 999 » (moyen de paiement n° 1) n'appartient pas à la liste des codes admis.",
     'Remplacez-le par un code de la liste des moyens de paiement admise (liste UNCL4461), puis relancez la validation.'),
    ('cn_r14_brcl18_categorie_article_hors_liste.xml', 'BR-CL-18',
     "Le code de catégorie de TVA « X » de l'article de la ligne d'avoir n° 1 n'appartient pas à la liste des codes admis.",
     "Remplacez-le par l'un des codes admis (AE, L, M, E, S, Z, G, O, K ou B), puis relancez la validation."),
    ('cn_r14_br12_somme_lignes_absente.xml', 'BR-CO-13',
     'Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente.',
     "Complétez les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_br13_total_ht_absent.xml', 'BR-CO-13',
     'Le montant total hors TVA ne peut pas être vérifié : il est absent.',
     "Complétez les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_brco13_remise_non_deduite.xml', 'BR-CO-13',
     'Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à partir de la somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (aucune).',
     'Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total hors TVA ou la donnée erronée. Relancez ensuite la validation.'),
    ('cn_r14_br14_total_ttc_absent.xml', 'BR-CO-15',
     'Le montant total TTC ne peut pas être vérifié : il est absent.',
     "Complétez les totaux de l'avoir, puis relancez la validation."),
    ('cn_r14_brco15_deux_totaux_tva_meme_devise.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : 2 montants totaux de TVA sont exprimés dans la devise de l'avoir (EUR), alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise de l'avoir, puis relancez la validation."),
    ('cn_r14_brco15_total_ttc_incoherent.xml', 'BR-CO-15',
     'Le montant total TTC indiqué (250.00) ne correspond pas au total hors TVA (200.00) augmenté de la TVA (40.00), soit 240.00.',
     'Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la donnée erronée. Relancez ensuite la validation.'),
    ('cn_r14_br45_base_imposable_absente.xml', 'BR-S-09',
     'Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente.',
     'Complétez cette ventilation de TVA, puis relancez la validation.'),
    ('cn_r14_brs09_montant_tva_incoherent.xml', 'BR-S-09',
     'Le montant de TVA de la ventilation n° 1 (50.00) ne correspond pas à sa base imposable (200.00) multipliée par son taux (20 %), soit 40.00.',
     'Recalculez le montant de TVA de cette ventilation (base imposable × taux), puis corrigez le montant ou la donnée erronée. Relancez ensuite la validation.'),
    ('cn_r14_bre01_article_exonere_sans_ventilation.xml', 'BR-E-01',
     "Des articles, remises ou charges sont exonérés de TVA, mais l'avoir ne contient aucune ventilation de TVA pour l'exonération.",
     'Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « exonéré » (code E), puis relancez la validation.'),
]


# ============================================================
# Outils
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
DATA_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cn_rules.IMPLEMENTATIONS}
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in cn_rules.IMPLEMENTATIONS)

# Artefacts qui ne doivent jamais apparaître dans un texte destiné à l'utilisateur.
_RULE_IDENTIFIER = re.compile(r"\b(?:BR|UBL)-[A-Z]{0,3}-?[0-9A-Z-]*\d\b")
_FIELD_IDENTIFIER = re.compile(r"\bB[TG]-\d+\b")
_MACHINE_WORD = re.compile(r"\b[A-Za-z]+_[A-Za-z_]+\b")
_FORBIDDEN_FRAGMENTS = ("_", "{", "}", "**", "`", "cac:", "cbc:", "/cn:", "None", "Traceback", "%s", "  ",
                        "--", "raison :", "XSD ni règle")


def assert_reads_like_plain_french(text, *, context=""):
    """Critère anti-artefacts : phrase complète, sans identifiant machine, sans
    chemin XML, sans marqueur de template ni de mise en forme non rendue."""
    assert isinstance(text, str) and text.strip() == text and text, context
    assert text[0].isupper() or text[0].isdigit(), (context, text)
    assert text.endswith("."), (context, text)
    for fragment in _FORBIDDEN_FRAGMENTS:
        assert fragment not in text, (context, fragment, text)
    assert _RULE_IDENTIFIER.search(text) is None, (context, text)
    assert _FIELD_IDENTIFIER.search(text) is None, (context, text)
    assert _MACHINE_WORD.search(text) is None, (context, text)
    assert len(text) <= 260, (context, len(text), text)
    assert "\n" not in text and "\t" not in text, (context, text)


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _business(report):
    return [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]


def _reference():
    return parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))


def _multi():
    return parse_ubl_creditnote(str(FIX / "cn_en16931_multi_taux_remises_devises.xml"))


# ============================================================
# Les 30 règles : message et recommandation exacts, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule():
    assert {rule for _fixture, rule, _m, _r in RULE_MESSAGES} == set(DELIVERED_RULES)
    assert len(DELIVERED_RULES) == 30


@pytest.mark.parametrize("fixture, rule_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule}:{fixture[7:-4]}:{index}" for index, (fixture, rule, _m, _r) in enumerate(RULE_MESSAGES)])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    entries = [e for e in _business(report) if e["regle"] == rule_id and e["message"] == message]
    assert entries, [(e["regle"], e["message"]) for e in _business(report)]
    entry = entries[0]
    assert entry["recommandation"] == recommendation
    assert_reads_like_plain_french(message, context=rule_id)
    assert_reads_like_plain_french(recommendation, context=rule_id)
    # Le message dit ce qui ne va pas, la recommandation dit quoi faire.
    assert recommendation.endswith(("relancez la validation.", "Relancez ensuite la validation.",
                                    "dispense de taux."))
    assert message != recommendation
    # Détails techniques publiés à part, complets.
    assert entry["code"] == "REJ_SEMAN" and entry["champ_bt"].startswith(("BT-", "BG-"))
    assert entry["nom_champ"] and entry["balise_xml"].startswith("/cn:CreditNote")
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert entry in written["erreurs"]                           # texte réellement sérialisé


def test_every_business_message_of_the_corpus_reads_like_plain_french(tmp_path):
    """Toutes les fixtures du catalogue : aucun message ni recommandation de
    règle métier ne contient d'artefact, et aucun n'est dupliqué dans un rapport."""
    seen = set()
    with (FIX / "CATALOGUE_FIXTURES_CREDITNOTE.csv").open(encoding="utf-8", newline="") as stream:
        fixtures = [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]
    assert len(fixtures) >= 40
    for name in fixtures:
        report = _run(name, tmp_path).report
        entries = _business(report)
        assert entries, name
        texts = [(e["regle"], e["message"]) for e in entries]
        assert len(texts) == len(set(texts)), name                # aucune violation affichée deux fois
        for entry in entries:
            assert_reads_like_plain_french(entry["message"], context=name)
            assert_reads_like_plain_french(entry["recommandation"], context=name)
            seen.add(entry["regle"])
    assert seen == set(DELIVERED_RULES)                           # les 30 règles sont passées par le critère


# ============================================================
# Formulations sans fixture dédiée (variantes), à partir du modèle
# ============================================================

def _only(errors):
    assert len(errors) == 1
    assert_reads_like_plain_french(errors[0].message)
    assert_reads_like_plain_french(errors[0].recommendation)
    return errors[0]


def test_line_is_named_by_its_position_and_by_its_identifier_when_it_differs():
    model = _multi()
    model.lines[1].line_id, model.lines[1].item_name = "L-20", None
    assert _only(CHECKS["BR-25"](model)).message == (
        "Le nom de l'article n'est pas renseigné sur la ligne d'avoir n° 2 (identifiant « L-20 »).")
    model.lines[1].line_id = "2"                                   # identifiant égal à la position : non répété
    assert _only(CHECKS["BR-25"](model)).message == "Le nom de l'article n'est pas renseigné sur la ligne d'avoir n° 2."
    model.lines[1].line_id, model.lines[1].item_name = None, "Article"
    assert _only(CHECKS["BR-21"](model)).message == "La ligne d'avoir n° 2 n'a pas d'identifiant."


def test_breakdown_is_named_by_where_it_is():
    multi = _multi()                                               # deux totaux de TVA de niveau document
    multi.tax_totals[0].subtotals[1].taxable_amount = None
    assert _only(CHECKS["BR-45"](multi)).message == (
        "La base imposable est absente de la ventilation de TVA n° 2 du total de TVA n° 1.")
    of_line = parse_ubl_creditnote(str(FIX / "cn_r14_occ_tva_de_ligne_ventilation_incomplete.xml"))
    assert CHECKS["BR-45"](of_line)[0].message == (
        "La base imposable est absente de la ventilation de TVA n° 1 de la ligne d'avoir n° 1.")
    nested = _reference()                                          # total de TVA ni au niveau document ni dans une ligne
    total = dataclasses.replace(nested.tax_totals[0], location=XmlLocation(
        path="/cn:CreditNote/cac:Delivery/cac:TaxTotal", line=40, document_level=False))
    total.subtotals = [dataclasses.replace(total.subtotals[0], taxable_amount=None)]
    nested.all_tax_totals = nested.all_tax_totals + [total]
    error = _only(CHECKS["BR-45"](nested))
    assert error.message == "La base imposable est absente de la ventilation de TVA n° 1 d'un total de TVA placé hors de l'en-tête."
    assert error.xml_tag == "/cn:CreditNote/cac:Delivery/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount"


def test_billing_period_outside_the_header_is_named_as_such():
    model = _reference()
    model.all_periods = [DocumentPeriod("2026-03-20", "2026-03-10", 170, XmlLocation(
        path="/cn:CreditNote/cac:CreditNoteLine/cac:SubCreditNoteLine/cac:InvoicePeriod", line=170,
        document_level=False, credit_note_line=1))]
    assert _only(CHECKS["BR-29"](model)).message == (
        "La période de facturation d'un élément placé hors de l'en-tête de l'avoir se termine le 2026-03-10, "
        "avant son début le 2026-03-20.")


def test_absent_operands_are_named_with_correct_agreement():
    model = _reference()
    model.monetary_total.tax_exclusive_amount = model.monetary_total.line_extension_amount = None
    assert _only(CHECKS["BR-CO-13"](model)).message == (
        "Le montant total hors TVA ne peut pas être vérifié : il est absent, de même que la somme des lignes.")
    both = _reference()
    both.monetary_total.tax_exclusive_amount = both.monetary_total.tax_inclusive_amount = None
    assert _only(CHECKS["BR-CO-15"](both)).message == (
        "Le montant total TTC ne peut pas être vérifié : il est absent, de même que le montant total hors TVA.")
    subtotal_model = _reference()
    subtotal = subtotal_model.tax_totals[0].subtotals[0]
    subtotal.taxable_amount, subtotal.category.percent_raw, subtotal.category.percent = None, None, None
    assert _only(CHECKS["BR-S-09"](subtotal_model)).message == (
        "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable et le taux de TVA "
        "sont absents.")
    # La donnée vérifiée est elle-même absente : elle n'est pas nommée deux fois.
    amount_model = _reference()
    amount_model.tax_totals[0].subtotals[0].tax_amount = None
    assert _only(CHECKS["BR-S-09"](amount_model)).message == (
        "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : il est absent.")


def test_tax_total_count_and_exemption_variants():
    none = _reference()
    none.tax_totals = []
    error = _only(CHECKS["BR-CO-15"](none))
    assert error.message == (
        "Le montant total TTC ne peut pas être vérifié : aucun montant total de TVA n'est exprimé dans la devise "
        "de l'avoir (EUR), alors qu'un seul est attendu.")
    assert error.recommendation == (
        "Faites figurer un seul montant total de TVA dans la devise de l'avoir, puis relancez la validation.")
    two = _multi()
    exempt = [s for s in two.tax_totals[0].subtotals if s.category.category_id == "E"][0]
    two.tax_totals[0].subtotals.append(dataclasses.replace(exempt))
    error = _only(CHECKS["BR-E-01"](two))
    assert error.message == (
        "Le récapitulatif de TVA de l'avoir contient 2 ventilations pour l'exonération, alors qu'une seule est attendue.")
    assert error.recommendation == (
        "Regroupez l'exonération dans une seule ventilation de TVA de catégorie « exonéré » (code E), "
        "puis relancez la validation.")


def test_item_category_outside_a_line_is_named_as_such():
    model = _reference()
    model.classified_tax_category_codes = [TaxCategoryOccurrence(code="X", scheme="VAT", location=XmlLocation(
        path="/cn:CreditNote/cac:Delivery/cac:Item/cac:ClassifiedTaxCategory", line=60, document_level=False))]
    assert _only(CHECKS["BR-CL-18"](model)).message == (
        "Le code de catégorie de TVA « X » d'un article de l'avoir n'appartient pas à la liste des codes admis.")


# ============================================================
# Messages du moteur atteignables par un avoir
# ============================================================

ENGINE_MESSAGES = [
    # fixture, code, message exact, recommandation exacte
    ("cn_marqueur_absent.xml", "UNKNOWN_PROFILE",
     "Le profil de facturation de ce document n'a pas pu être reconnu. Le document n'a donc pas été contrôlé : "
     "ni sa structure ni ses règles métier n'ont été vérifiées.",
     "Vérifiez que le document indique le profil de facturation attendu et que ce profil correspond au type de "
     "document transmis (facture ou avoir), puis relancez la validation."),
    ("cn_en16931_ubl_espaces_2_1.xml", "SYNTAX_VERSION_UNKNOWN",
     "La version UBL indiquée dans le document n'est pas acceptée : elle comporte des espaces avant ou après le "
     "numéro de version (valeur lue : «  2.1  »). Le document n'a donc pas été contrôlé : ni sa structure ni ses "
     "règles métier n'ont été vérifiées.",
     "Indiquez exactement la version 2.1, sans espace, ou retirez cette mention facultative, puis relancez la validation."),
    ("cn_en16931_ubl_vide.xml", "SYNTAX_VERSION_UNKNOWN",
     "La version UBL indiquée dans le document n'est pas acceptée : elle est présente mais vide (valeur lue : «  »). "
     "Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.",
     "Indiquez exactement la version 2.1, sans espace, ou retirez cette mention facultative, puis relancez la validation."),
    ("cn_en16931_ubl_2_2.xml", "UNSUPPORTED_PROFILE",
     "La version UBL indiquée dans le document n'est pas acceptée : elle est supérieure à la version 2.1 prise en "
     "charge (valeur lue : « 2.2 »). Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier "
     "n'ont été vérifiées.",
     "Vérifiez que le profil et la version indiqués dans le document sont pris en charge et correspondent au profil "
     "demandé, puis relancez la validation."),
    ("cn_en16931_ubl_2_0.xml", "RULESET_INCOMPATIBLE",
     "La structure du document est correcte, mais ses règles métier n'ont pas été contrôlées : le document indique "
     "la version UBL 2.0, alors que ces contrôles portent sur la version 2.1. Sa conformité n'a donc pas été évaluée.",
     "Pour obtenir le contrôle des règles métier, vérifiez le profil et la version indiqués dans le document "
     "(la version 2.1 est attendue, ou aucune mention de version), puis relancez la validation."),
]


@pytest.mark.parametrize("fixture, code, message, recommendation", ENGINE_MESSAGES, ids=[m[0][3:-4] for m in ENGINE_MESSAGES])
def test_engine_message_and_recommendation_are_exact(tmp_path, fixture, code, message, recommendation):
    report = _run(fixture, tmp_path).report
    assert [e["code"] for e in report["erreurs"]] == [code]
    entry = report["erreurs"][0]
    assert entry["niveau"] != "REGLE METIER"                       # jamais présenté comme une violation métier
    assert (entry["message"], entry["recommandation"]) == (message, recommendation)
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    for text in (message, recommendation):
        assert "cbc:" not in text and "EN16931_CORE_UBL_CREDITNOTE" not in text and "raison :" not in text
        assert _MACHINE_WORD.search(text) is None
    # Rien n'est affirmé sur un contenu qui n'a pas été contrôlé.
    assert "n'est pas en cause" not in message + recommendation


def test_every_version_refusal_quotes_the_value_read_and_stays_readable(tmp_path):
    names = ("cn_en16931_ubl_2_2.xml", "cn_en16931_ubl_vide.xml", "cn_en16931_ubl_espaces_2_1.xml",
             "cn_en16931_ubl_espaces_2_0.xml", "cn_en16931_ubl_malformee_2_1_0.xml", "cn_en16931_ubl_non_numerique.xml",
             "cn_en16931_ubl_multiple_identique.xml", "cn_en16931_ubl_multiple_contradictoire.xml")
    for name in names:
        result = _run(name, tmp_path)
        message = result.report["erreurs"][0]["message"]
        assert message.startswith("La version UBL indiquée dans le document n'est pas acceptée : ")
        for raw in result.trace.ubl_version_policy.declaration.raw_values:
            assert f"« {raw} »" in message
        plural = len(result.trace.ubl_version_policy.declaration.raw_values) > 1
        assert ("valeurs lues" in message) is plural
        assert message.endswith("Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.")


def test_explicit_target_refusal_is_readable(tmp_path):
    target = ValidationTargetContext(profile_id="EN16931_CORE_UBL_CREDITNOTE")
    report = _run("cn_marqueur_absent.xml", tmp_path, service_context=target).report
    message = report["erreurs"][0]["message"]
    assert message == (
        "Le profil de facturation demandé ne peut pas être appliqué à ce document : le document n'indique pas ce "
        "profil (type de document différent, ou identification du profil absente, différente ou indiquée plusieurs "
        "fois). Un profil demandé n'est jamais imposé à un document qui ne l'indique pas. Le document n'a donc pas "
        "été contrôlé.")
    assert "EN16931_CORE_UBL_CREDITNOTE" not in message and "cbc:" not in message


def test_partial_scope_mentions_are_readable(tmp_path):
    for name in ("cn_en16931_valide.xml", "cn_r14_lot5_erreurs_multiples.xml",
                 "cn_en16931_erreurs_xsd_multiples.xml", "cn_en16931_ubl_2_0.xml"):
        scope = _run(name, tmp_path).report["portee_validation"]
        assert_reads_like_plain_french(scope["mention"], context=name)
        assert "EN 16931" in scope["mention"]
        for detail in scope["detail_non_evaluees"]:
            assert detail["explication"] and "_" not in detail["explication"]


def test_structure_and_technical_messages_keep_their_historical_form(tmp_path):
    """Limite déclarée : les messages de structure (XSD) sont ceux du validateur
    XSD historique, avec le nom des balises et leur chemin ; la défaillance
    technique nomme l'étape. Ils ne sont pas réécrits (fichiers et contrats
    protégés) : ce test fixe ce qui est réellement publié."""
    xsd = _run("cn_frontiere_br15_montant_a_payer_absent.xml", tmp_path).report["erreurs"][0]
    assert xsd["niveau"] == "SYNTAXIQUE XSD" and xsd["code"] == "IRR_SYNTAX"
    assert xsd["message"] == (
        "Une balise obligatoire est absente ou mal positionnée. Balise attendue : cbc:PayableAmount. "
        "Bloc concerné : Totaux de l’avoir. Chemin : /CreditNote/cac:LegalMonetaryTotal.")
    assert xsd["chemin"] == "/CreditNote/cac:LegalMonetaryTotal" and "facture" not in xsd["message"]
    malformed = _run("cn_xml_malforme.xml", tmp_path).report["erreurs"][0]
    assert malformed["code"] == "IRR_XML_MALFORMED" and malformed["message"].startswith("Le document XML est mal formé")


def test_aife_messages_are_untouched(tmp_path):
    report = validate_invoice(str(PROJECT_ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_06_multiple_errors.xml"),
                              output_dir=str(tmp_path))
    assert [e["regle"] for e in report["erreurs"]] == ["BR-S-9", "G1.01", "G1.07"]
    assert report["erreurs"][1]["message"] == (
        "Le type de facture '999' n'est pas dans la liste officielle autorisée par l'AIFE.")
    assert "portee_validation" not in report
