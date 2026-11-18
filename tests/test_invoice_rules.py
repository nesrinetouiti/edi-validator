# -*- coding: utf-8 -*-
"""R16-a — règles EN 16931 de la facture UBL (ruleset EN16931_CORE_INVOICE) :
lot 1 : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10 et BR-11 ;
lot 2 : BR-12, BR-13, BR-14, BR-CO-10, BR-CO-13, BR-CO-15 et BR-CO-16.

Couvre : la composition (liste fermée, ordre, couverture, aucune règle hors
lot), chaque règle par sa fixture à travers le vrai pipeline, les cas valides
et limites, les violations multiples, les détails techniques de chaque
violation, la mention de portée partielle, les statuts (250 / 251), la version
UBL 2.0 déclarée, le JSON écrit, et l'isolation : aucune règle de l'avoir ni
règle AIFE pour une facture, aucune règle de la facture pour un avoir ni pour
le service historique AIFE BASE.

Les attendus (FIXTURE_VIOLATIONS, RULE_DETAILS) sont écrits d'après les
assertions officielles (EN16931-UBL-validation-preprocessed.sch, artefacts CEN
1.3.16), puis confrontés ici au moteur ; ils ne sont jamais régénérés à partir
de son résultat. Le texte exact des messages est fixé dans
tests/test_invoice_messages.py.
"""
from __future__ import annotations

import copy
import csv
import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest

from messages import message_templates as mt
from models.credit_note import CreditNote, CreditNoteParty, MonetaryAmount, XmlLocation
from models.ubl_invoice import UblInvoice, UblInvoiceLine
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from parsers.ubl_parser import parse_ubl
from pipeline import validator
from pipeline.parser_resolver import PARSER_BINDINGS
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.models import (
    ComplianceStatus,
    ProcessingStatus,
    ProfileStatus,
    ResolutionReason,
    RulesetResolution,
    ValidationLevel,
    XsdStatus,
)
from profiles.registry import get_profile, list_profiles
from rules import business_rules, dispatcher
from rules.common import en16931_creditnote as cn_rules
from rules.common import en16931_invoice as inv_rules
from rules.dispatcher import IMPLEMENTATION_BINDINGS, DispatchError, dispatch_rules, summarize_rule_scope
from rules.ruleset_registry import get_ruleset, list_rulesets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
PROFILE_ID = "EN16931_CORE_UBL_INVOICE"
RULESET = "EN16931_CORE_INVOICE"
CN_RULESET = "EN16931_CORE_CREDITNOTE"
BASELINE = "AIFE_BASE_INVOICE_V3_19"

# Liste fermée des lots livrés, dans l'ordre d'exécution (lot 1 puis lot 2).
LOT1_RULE_IDS = ("BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11")
LOT2_RULE_IDS = ("BR-12", "BR-13", "BR-14", "BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16")
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS
LOT_IMPLEMENTATION_IDS = tuple("EN16931-INV." + rule_id for rule_id in LOT_RULE_IDS)
# coverage_id de la liste fermée de la facture (LISTE_FERMEE_LOT_R16.csv), recopiés ici
# pour que le test ne dépende pas d'un fichier documentaire non versionné.
LOT_COVERAGE = {
    "BR-02": "COV-INV-02", "BR-04": "COV-INV-03", "BR-05": "COV-INV-04", "BR-06": "COV-INV-05",
    "BR-07": "COV-INV-06", "BR-08": "COV-INV-05", "BR-09": "COV-INV-05", "BR-10": "COV-INV-06",
    "BR-11": "COV-INV-06",
    "BR-12": "COV-INV-07", "BR-13": "COV-INV-07", "BR-14": "COV-INV-07",
    "BR-CO-10": "COV-INV-08", "BR-CO-13": "COV-INV-10", "BR-CO-15": "COV-INV-12", "BR-CO-16": "COV-INV-13",
}
DELIVERED_COVERAGES = ["COV-INV-02", "COV-INV-03", "COV-INV-04", "COV-INV-05", "COV-INV-06",
                       "COV-INV-07", "COV-INV-08", "COV-INV-10", "COV-INV-12", "COV-INV-13"]
# Règles livrées pour l'avoir mais hors de la liste fermée de la facture : jamais exécutées sur une facture.
CREDIT_NOTE_ONLY_RULES = ("BR-29", "BR-53", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18", "BR-E-01")
# Règles livrées pour la facture seulement : jamais exécutées sur un avoir.
INVOICE_ONLY_RULES = ("BR-11", "BR-CO-10", "BR-CO-16")
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in inv_rules.IMPLEMENTATIONS}
CN_CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cn_rules.IMPLEMENTATIONS}
RECOMMENDATION_VERBS = ("Indiquez ", "Ajoutez ", "Renseignez ", "Vérifiez ", "Complétez ", "Faites figurer ")

SELLER = "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party"
BUYER = "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party"
TOTAL = "/ubl:Invoice/cac:LegalMonetaryTotal"
# règle -> (champ, nom de champ publié, emplacement XML de la donnée)
RULE_DETAILS = {
    "BR-02": ("BT-1", "Numéro de la facture", "/ubl:Invoice/cbc:ID"),
    "BR-04": ("BT-3", "Code de type de la facture", "/ubl:Invoice/cbc:InvoiceTypeCode"),
    "BR-05": ("BT-5", "Code de devise du document", "/ubl:Invoice/cbc:DocumentCurrencyCode"),
    "BR-06": ("BT-27", "Nom du vendeur", SELLER + "/cac:PartyLegalEntity/cbc:RegistrationName"),
    "BR-07": ("BT-44", "Nom de l'acheteur", BUYER + "/cac:PartyLegalEntity/cbc:RegistrationName"),
    "BR-08": ("BG-5", "Adresse postale du vendeur", SELLER + "/cac:PostalAddress"),
    "BR-09": ("BT-40", "Code pays du vendeur", SELLER + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode"),
    "BR-10": ("BG-8", "Adresse postale de l'acheteur", BUYER + "/cac:PostalAddress"),
    "BR-11": ("BT-55", "Code pays de l'acheteur", BUYER + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode"),
    "BR-12": ("BT-106", "Somme des montants nets de lignes", TOTAL + "/cbc:LineExtensionAmount"),
    "BR-13": ("BT-109", "Montant total hors TVA", TOTAL + "/cbc:TaxExclusiveAmount"),
    "BR-14": ("BT-112", "Montant total TTC", TOTAL + "/cbc:TaxInclusiveAmount"),
    "BR-CO-10": ("BT-106", "Somme des montants nets de lignes", TOTAL + "/cbc:LineExtensionAmount"),
    "BR-CO-13": ("BT-109", "Montant total hors TVA", TOTAL + "/cbc:TaxExclusiveAmount"),
    "BR-CO-15": ("BT-112", "Montant total TTC", TOTAL + "/cbc:TaxInclusiveAmount"),
    "BR-CO-16": ("BT-115", "Montant à payer", TOTAL + "/cbc:PayableAmount"),
}
# règle -> élément dont la ligne XML est publiée (None : élément absent, aucune ligne inventée),
# et rang de cet élément dans le document (1 = vendeur, 2 = acheteur).
RULE_LINE_ANCHOR = {
    "BR-02": ("<cbc:ID>", 1), "BR-04": None, "BR-05": None,
    "BR-06": ("<cac:Party>", 1), "BR-07": ("<cac:Party>", 2),
    "BR-08": ("<cac:Party>", 1), "BR-09": ("<cac:PostalAddress>", 1),
    "BR-10": ("<cac:Party>", 2), "BR-11": ("<cac:PostalAddress>", None),     # dernière adresse : celle de l'acheteur
    # Lot 2 : ligne du bloc des totaux (un montant absent n'a pas de ligne propre).
    **{rule_id: ("<cac:LegalMonetaryTotal>", 1) for rule_id in LOT2_RULE_IDS},
}

# fixture -> règles violées attendues, dans l'ordre d'exécution (d'après les assertions)
FIXTURE_VIOLATIONS = [
    # documents sans violation
    ("inv_en16931_valide.xml", []),
    ("inv_en16931_valide_ubl_2_1.xml", []),
    ("inv_en16931_multi_taux_remises_devises.xml", []),
    # cas limites sans violation
    ("inv_r16_br02_numero_espace_insecable.xml", []),            # U+00A0 n'est pas un espace XML
    ("inv_r16_br06_deux_entites_un_seul_nom.xml", []),           # un seul nom légal : BR-06 satisfaite
    ("inv_r16_br06_deux_noms_legaux.xml", []),                   # BR-06 non évaluable
    # une règle violée
    ("inv_r16_br02_numero_vide.xml", ["BR-02"]),
    ("inv_r16_br02_numero_espaces_xml.xml", ["BR-02"]),
    ("inv_r16_br04_type_absent.xml", ["BR-04"]),
    ("inv_r16_br05_devise_absente.xml", ["BR-05"]),
    ("inv_r16_br06_nom_vendeur_absent.xml", ["BR-06"]),
    ("inv_r16_br07_nom_acheteur_vide.xml", ["BR-07"]),
    ("inv_r16_br08_adresse_vendeur_absente.xml", ["BR-08"]),     # BR-09 non applicable
    ("inv_r16_br09_pays_vendeur_absent.xml", ["BR-09"]),
    ("inv_r16_br10_adresse_acheteur_absente.xml", ["BR-10"]),    # BR-11 non applicable
    ("inv_r16_br11_pays_acheteur_absent.xml", ["BR-11"]),
    ("inv_r16_br11_code_pays_espaces.xml", ["BR-11"]),
    # plusieurs règles violées
    ("inv_r16_lot1_erreurs_multiples.xml", ["BR-04", "BR-05", "BR-07", "BR-08", "BR-11"]),
    # ---- Lot 2
    # total absent : sa règle de présence, puis chaque calcul dont l'égalité officielle devient fausse
    ("inv_r16_br12_somme_lignes_absente.xml", ["BR-12", "BR-CO-10", "BR-CO-13"]),
    ("inv_r16_br13_total_ht_absent.xml", ["BR-13", "BR-CO-13", "BR-CO-15"]),
    ("inv_r16_br14_total_ttc_absent.xml", ["BR-14", "BR-CO-15", "BR-CO-16"]),
    # somme des lignes = somme des montants nets de TOUTES les lignes du document, arrondie au centime
    ("inv_r16_brco10_montant_ligne_incoherent.xml", ["BR-CO-10"]),
    ("inv_r16_brco10_arrondi_accepte.xml", []),                  # 200.004 arrondi au centime = 200.00
    ("inv_r16_brco10_arrondi_refuse.xml", ["BR-CO-10"]),         # 200.005 arrondi au centime = 200.01
    ("inv_r16_brco10_plusieurs_lignes.xml", []),                 # 120.00 + 80.00 = 200.00
    ("inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml", ["BR-CO-10"]),   # 100.004 × 2 = 200.008 → 200.01
    ("inv_r16_brco10_ligne_imbriquee_comptee.xml", []),          # 150.00 + 50.00 (ligne imbriquée) = 200.00
    ("inv_r16_brco10_ligne_imbriquee_non_comptee.xml", ["BR-CO-10"]),       # 200.00 + 50.00 (ligne imbriquée) = 250.00
    # total hors TVA = somme des lignes − remises + charges
    ("inv_r16_brco13_remise_non_deduite.xml", ["BR-CO-13"]),
    ("inv_r16_brco13_arrondi_accepte.xml", []),                  # 200.004 arrondi au centime = 200.00
    ("inv_r16_brco13_arrondi_refuse.xml", ["BR-CO-13"]),         # 200.005 arrondi au centime = 200.01
    # total TTC = total hors TVA + TVA, un seul total de TVA dans la devise du document
    ("inv_r16_brco15_tva_incoherente.xml", ["BR-CO-15"]),
    ("inv_r16_brco15_arrondi_accepte.xml", []),                  # 240.004 arrondi au centime = 240.00
    ("inv_r16_brco15_arrondi_refuse.xml", ["BR-CO-15"]),         # 240.005 arrondi au centime = 240.01
    ("inv_r16_brco15_deux_totaux_tva_meme_devise.xml", ["BR-CO-15"]),
    ("inv_r16_brco15_aucun_total_tva_dans_la_devise.xml", ["BR-CO-15"]),
    # montant à payer = total TTC − montant déjà payé + arrondi (quatre branches)
    ("inv_r16_brco16_montant_a_payer_incoherent.xml", ["BR-CO-16"]),
    ("inv_r16_brco16_acompte_non_deduit.xml", ["BR-CO-16"]),
    ("inv_r16_brco16_acompte_deduit.xml", []),
    ("inv_r16_brco16_demi_centime_accepte.xml", []),             # 239.995 arrondi au centime = 240.00
    ("inv_r16_brco16_centime_refuse.xml", ["BR-CO-16"]),         # 239.994 arrondi au centime = 239.99
    ("inv_r16_brco16_arrondi_non_retire.xml", ["BR-CO-16"]),
    ("inv_r16_brco16_arrondi_present.xml", []),
    ("inv_r16_brco16_acompte_et_arrondi.xml", []),
    ("inv_r16_brco16_acompte_et_arrondi_incoherents.xml", ["BR-CO-16"]),
    ("inv_r16_lot2_erreurs_multiples.xml", ["BR-12", "BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16"]),
]
# Une fixture où la règle est seule en violation. BR-12, BR-13 et BR-14 n'en ont pas : un total
# absent rend aussi fausse l'égalité officielle de chaque calcul qui l'utilise (voir ABSENT_TOTAL_FIXTURE).
RULE_FIXTURE = {
    "BR-02": "inv_r16_br02_numero_vide.xml", "BR-04": "inv_r16_br04_type_absent.xml",
    "BR-05": "inv_r16_br05_devise_absente.xml", "BR-06": "inv_r16_br06_nom_vendeur_absent.xml",
    "BR-07": "inv_r16_br07_nom_acheteur_vide.xml", "BR-08": "inv_r16_br08_adresse_vendeur_absente.xml",
    "BR-09": "inv_r16_br09_pays_vendeur_absent.xml", "BR-10": "inv_r16_br10_adresse_acheteur_absente.xml",
    "BR-11": "inv_r16_br11_pays_acheteur_absent.xml",
    "BR-CO-10": "inv_r16_brco10_montant_ligne_incoherent.xml",
    "BR-CO-13": "inv_r16_brco13_remise_non_deduite.xml", "BR-CO-15": "inv_r16_brco15_tva_incoherente.xml",
    "BR-CO-16": "inv_r16_brco16_montant_a_payer_incoherent.xml",
}
# règle de présence -> (fixture, calculs qui ne peuvent plus être vérifiés)
ABSENT_TOTAL_FIXTURE = {
    "BR-12": ("inv_r16_br12_somme_lignes_absente.xml", ["BR-CO-10", "BR-CO-13"]),
    "BR-13": ("inv_r16_br13_total_ht_absent.xml", ["BR-CO-13", "BR-CO-15"]),
    "BR-14": ("inv_r16_br14_total_ttc_absent.xml", ["BR-CO-15", "BR-CO-16"]),
}
# (fixture, règle) -> valeur déclarée publiée dans `valeur_recue` (montant vérifié par un calcul,
# tel qu'il figure dans le document). Absente de cette table : aucune valeur publiée.
RECEIVED_VALUES = {
    ("inv_r16_br12_somme_lignes_absente.xml", "BR-CO-13"): "200.00",
    ("inv_r16_br13_total_ht_absent.xml", "BR-CO-15"): "240.00",
    ("inv_r16_br14_total_ttc_absent.xml", "BR-CO-16"): "240.00",
    ("inv_r16_brco10_montant_ligne_incoherent.xml", "BR-CO-10"): "200.00",
    ("inv_r16_brco10_arrondi_refuse.xml", "BR-CO-10"): "200.00",
    ("inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml", "BR-CO-10"): "200.00",
    ("inv_r16_brco10_ligne_imbriquee_non_comptee.xml", "BR-CO-10"): "200.00",
    ("inv_r16_brco13_remise_non_deduite.xml", "BR-CO-13"): "200.00",
    ("inv_r16_brco13_arrondi_refuse.xml", "BR-CO-13"): "200.00",
    ("inv_r16_brco15_tva_incoherente.xml", "BR-CO-15"): "240.00",
    ("inv_r16_brco15_arrondi_refuse.xml", "BR-CO-15"): "240.00",
    ("inv_r16_brco15_deux_totaux_tva_meme_devise.xml", "BR-CO-15"): "240.00",
    ("inv_r16_brco15_aucun_total_tva_dans_la_devise.xml", "BR-CO-15"): "240.00",
    ("inv_r16_brco16_montant_a_payer_incoherent.xml", "BR-CO-16"): "250.00",
    ("inv_r16_brco16_acompte_non_deduit.xml", "BR-CO-16"): "240.00",
    ("inv_r16_brco16_centime_refuse.xml", "BR-CO-16"): "240.00",
    ("inv_r16_brco16_arrondi_non_retire.xml", "BR-CO-16"): "240.00",
    ("inv_r16_brco16_acompte_et_arrondi_incoherents.xml", "BR-CO-16"): "141.05",
    ("inv_r16_lot2_erreurs_multiples.xml", "BR-CO-13"): "200.00",
    ("inv_r16_lot2_erreurs_multiples.xml", "BR-CO-15"): "240.00",
    ("inv_r16_lot2_erreurs_multiples.xml", "BR-CO-16"): "240.00",
}


# ============================================================
# Outils
# ============================================================

def _party(**overrides) -> CreditNoteParty:
    values = dict(
        name="Exemple", registration_name="Exemple SAS", registration_names=["Exemple SAS"],
        country_code="FR", source_line=20, postal_address_present=True, postal_address_line=25,
    )
    values.update(overrides)
    return CreditNoteParty(**values)


def _invoice(**overrides) -> UblInvoice:
    """Modèle de référence : la facture valide lue par le vrai parser (aucune
    violation pour les règles livrées), avec les champs remplacés demandés."""
    base = parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))
    return dataclasses.replace(base, **overrides)


def _credit_note() -> CreditNote:
    return parse_ubl_creditnote(str(CN_FIX / "cn_en16931_valide.xml"))


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _rules(report):
    return [error["regle"] for error in report["erreurs"]]


def _resolution(*rulesets):
    return RulesetResolution(
        declared_rulesets=tuple(rulesets), executable_rulesets=tuple(rulesets),
        supported=True, reason=ResolutionReason.OK)


def _line_of(name, tag, occurrence):
    """Numéro de ligne, dans la fixture, de la n-ième balise ouvrante `tag`
    (None = la dernière) : lu dans le texte du fichier, indépendamment du moteur."""
    numbers = [number for number, text in enumerate((FIX / name).read_text(encoding="utf-8").split("\n"), 1)
               if tag in text]
    return numbers[-1] if occurrence is None else numbers[occurrence - 1]


class RuleSpies:
    """Compte les appels réels de chaque implémentation liée au dispatcher et
    des étapes sensibles (comportement réel conservé)."""

    def __init__(self, monkeypatch):
        self.order = []
        self.rule_calls = {implementation_id: 0 for implementation_id in IMPLEMENTATION_BINDINGS}
        self.calls = {}
        bindings = {}
        for implementation_id, function in IMPLEMENTATION_BINDINGS.items():
            def make(fn, key):
                def spy(model):
                    self.rule_calls[key] += 1
                    self.order.append("rule:" + key)
                    return fn(model)
                return spy
            bindings[implementation_id] = make(function, implementation_id)
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

        def wrap(name, real):
            def spy(*args, **kwargs):
                self.calls[name] = self.calls.get(name, 0) + 1
                self.order.append(name)
                return real(*args, **kwargs)
            return spy

        monkeypatch.setattr(validator, "_validate_selected_xsd", wrap("xsd", validator._validate_selected_xsd))
        monkeypatch.setattr(validator, "resolve_rulesets", wrap("resolve_rulesets", validator.resolve_rulesets))
        monkeypatch.setattr(validator, "dispatch_rules", wrap("dispatch_rules", validator.dispatch_rules))
        monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice_en16931", wrap("en16931_invoice_parser", parse_ubl_invoice))
        monkeypatch.setitem(PARSER_BINDINGS, "ubl_creditnote", wrap("creditnote_parser", parse_ubl_creditnote))
        monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice", wrap("aife_invoice_parser", parse_ubl))

    def count(self, name):
        return self.calls.get(name, 0)

    def called(self):
        return tuple(key for key, count in self.rule_calls.items() if count)


# ============================================================
# Composition, traçabilité et compteurs
# ============================================================

def test_lot_composition_is_closed_ordered_and_traceable():
    assert inv_rules.RULESET_ID == RULESET
    assert tuple(rule_id for _i, rule_id, _c, _f in inv_rules.IMPLEMENTATIONS) == LOT_RULE_IDS
    assert inv_rules.IMPLEMENTATION_IDS == LOT_IMPLEMENTATION_IDS
    assert inv_rules.RULE_ID_BY_IMPLEMENTATION == dict(zip(LOT_IMPLEMENTATION_IDS, LOT_RULE_IDS))
    assert get_ruleset(RULESET).implementation_ids == LOT_IMPLEMENTATION_IDS
    for implementation_id, rule_id, coverage_id, function in inv_rules.IMPLEMENTATIONS:
        assert IMPLEMENTATION_BINDINGS[implementation_id] is function
        # Fonctions du module commun : importées, jamais recopiées.
        assert function.__module__ == cn_rules.__name__
        assert coverage_id == LOT_COVERAGE[rule_id]
    # Couvertures distinctes livrées : aucun double comptage.
    assert sorted(set(LOT_COVERAGE.values())) == DELIVERED_COVERAGES
    assert len(LOT_RULE_IDS) == len(set(LOT_RULE_IDS)) == len(LOT_COVERAGE) == 16
    # Ordre d'exécution : le lot 2 suit le lot 1, dans l'ordre convenu.
    assert inv_rules.IMPLEMENTATION_IDS[:9] == tuple("EN16931-INV." + rule_id for rule_id in LOT1_RULE_IDS)
    assert inv_rules.IMPLEMENTATION_IDS[9:] == (
        "EN16931-INV.BR-12", "EN16931-INV.BR-13", "EN16931-INV.BR-14", "EN16931-INV.BR-CO-10",
        "EN16931-INV.BR-CO-13", "EN16931-INV.BR-CO-15", "EN16931-INV.BR-CO-16")
    # Aucune règle hors lot : ni règle de l'avoir hors liste fermée, ni BR-01 / BR-03 / BR-15 (détection, XSD).
    assert not set(CREDIT_NOTE_ONLY_RULES) & set(LOT_RULE_IDS)
    assert not {"BR-01", "BR-03", "BR-15"} & set(LOT_RULE_IDS)
    assert set(LOT_RULE_IDS) - set(CN_CHECKS) == set(INVOICE_ONLY_RULES)


def test_common_rules_are_the_same_functions_as_the_credit_note_ones():
    for rule_id in LOT_RULE_IDS:
        if rule_id not in INVOICE_ONLY_RULES:
            assert CHECKS[rule_id] is CN_CHECKS[rule_id], rule_id
    # BR-11, BR-CO-10, BR-CO-16 : écrites une fois dans le module commun, livrées pour la facture seulement.
    assert CHECKS["BR-11"] is cn_rules.check_br_11
    assert CHECKS["BR-CO-10"] is cn_rules.check_br_co_10
    assert CHECKS["BR-CO-16"] is cn_rules.check_br_co_16
    assert "BR-11" not in CN_CHECKS and len(cn_rules.IMPLEMENTATIONS) == 30
    assert not any(i.endswith(".BR-11") for i in get_ruleset(CN_RULESET).implementation_ids)
    # Identifiants d'implémentation disjoints entre les trois compositions.
    assert not set(LOT_IMPLEMENTATION_IDS) & set(cn_rules.IMPLEMENTATION_IDS)
    assert not set(LOT_IMPLEMENTATION_IDS) & set(get_ruleset(BASELINE).implementation_ids)
    assert all(i.startswith("EN16931-INV.") for i in LOT_IMPLEMENTATION_IDS)


def test_ruleset_definition_is_partial_invoice_only_and_sourced():
    ruleset = get_ruleset(RULESET)
    assert ruleset.enabled is True and ruleset.kind == "COMMON"
    assert ruleset.required_model_types == ("UblInvoice",)
    assert ruleset.required_parser_ids == ("ubl_invoice_en16931",)
    assert ruleset.code_list_refs == ()
    assert ruleset.normative_source_refs == (inv_rules.SOURCE_REF,) == ("SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED",)
    # Les autres rulesets ne changent pas : 19 règles historiques, 30 règles de l'avoir.
    assert len(get_ruleset(BASELINE).implementation_ids) == 19
    assert get_ruleset(BASELINE).required_model_types == ("Invoice",)
    assert get_ruleset(CN_RULESET).implementation_ids == cn_rules.IMPLEMENTATION_IDS
    assert sorted(r.ruleset_id for r in list_rulesets() if r.enabled) == sorted([BASELINE, CN_RULESET, RULESET])


def test_profile_ceiling_is_semantic_rules_and_never_supported():
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.declared_rulesets == (RULESET,)
    assert [p.profile_id for p in list_profiles() if p.profile_status is ProfileStatus.SUPPORTED] == []
    for other in ("AIFE_FULL_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE"):
        assert get_profile(other).profile_status is ProfileStatus.PLANNED


def test_document_kind_descriptor():
    """Ce qui dépend du type de document : valeurs de l'avoir inchangées,
    valeurs de la facture."""
    credit_note = cn_rules._document_kind(_credit_note())
    assert credit_note.model_type is CreditNote and credit_note.registry is mt.EN16931_REGISTRY
    assert (credit_note.document, credit_note.de_document, credit_note.feminine) == ("l'avoir", "de l'avoir", False)
    assert (credit_note.xpath_root, credit_note.line_element, credit_note.line_label) == (
        "/cn:CreditNote", "cac:CreditNoteLine", "ligne d'avoir")
    assert (credit_note.id_attribute, credit_note.type_code_attribute, credit_note.quantity_attribute) == (
        "credit_note_id", "credit_note_type_code", "credited_quantity")
    assert (credit_note.type_code_element, credit_note.quantity_element) == (
        "cbc:CreditNoteTypeCode", "cbc:CreditedQuantity")
    assert (credit_note.id_field_name, credit_note.type_code_field_name, credit_note.quantity_field_name) == (
        "Numéro de l'avoir", "Code de type de l'avoir", "Quantité créditée")

    invoice = cn_rules._document_kind(_invoice())
    assert invoice.model_type is UblInvoice and invoice.registry is mt.EN16931_INVOICE_REGISTRY
    assert (invoice.document, invoice.de_document, invoice.feminine) == ("la facture", "de la facture", True)
    assert (invoice.xpath_root, invoice.line_element, invoice.line_label) == (
        "/ubl:Invoice", "cac:InvoiceLine", "ligne de facture")
    assert (invoice.id_attribute, invoice.type_code_attribute, invoice.quantity_attribute) == (
        "invoice_id", "invoice_type_code", "invoiced_quantity")
    assert (invoice.type_code_element, invoice.quantity_element) == ("cbc:InvoiceTypeCode", "cbc:InvoicedQuantity")
    assert (invoice.id_field_name, invoice.type_code_field_name, invoice.quantity_field_name) == (
        "Numéro de la facture", "Code de type de la facture", "Quantité facturée")
    assert (invoice.xpath_seller, invoice.xpath_buyer) == (SELLER, BUYER)
    # Les attributs nommés existent sur les modèles (aucun nom inventé).
    for kind, model, line in ((credit_note, _credit_note(), _credit_note().lines[0]),
                              (invoice, _invoice(), _invoice().lines[0])):
        assert hasattr(model, kind.id_attribute) and hasattr(model, kind.type_code_attribute)
        assert hasattr(line, kind.quantity_attribute)
        assert kind.id_attribute in model.xml_lines and kind.type_code_attribute in model.xml_lines
    with pytest.raises(dataclasses.FrozenInstanceError):
        invoice.document = "le document"


# ============================================================
# Templates (ajout ; registre de l'avoir et pilotes R12 inchangés)
# ============================================================

def test_invoice_templates_are_a_closed_registry_and_the_credit_note_registry_is_untouched():
    # Registre de la facture : exactement les formulations des règles livrées pour la facture.
    assert mt.EN16931_INVOICE_REGISTRY.template_ids() == (
        "en16931.BR-02", "en16931.BR-04", "en16931.BR-05.feminin", "en16931.BR-06", "en16931.BR-07",
        "en16931.BR-08", "en16931.BR-09", "en16931.BR-10", "en16931.BR-11",
        "en16931.BR-12", "en16931.BR-13", "en16931.BR-14",
        "en16931.BR-CO-10.ecart", "en16931.BR-CO-10.operande",
        "en16931.BR-CO-13.ecart", "en16931.BR-CO-13.operande",
        "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva",
        "en16931.BR-CO-16.acompte", "en16931.BR-CO-16.acompte_arrondi", "en16931.BR-CO-16.arrondi",
        "en16931.BR-CO-16.egalite", "en16931.BR-CO-16.operande")
    assert {template_id.split(".")[1] for template_id in mt.EN16931_INVOICE_REGISTRY.template_ids()} == set(LOT_RULE_IDS)
    assert len(mt.EN16931_INVOICE_TEMPLATES) == 24
    # Valeurs attendues par chaque formulation du lot 2 (les autres n'attendent que le nom du document).
    lot2_placeholders = {
        "en16931.BR-CO-10.ecart": {"observed", "basis", "expected"},
        "en16931.BR-CO-10.operande": {"missing", "de_document"},
        "en16931.BR-CO-13.ecart": {"observed", "expected", "operands"},
        "en16931.BR-CO-13.operande": {"missing", "de_document"},
        "en16931.BR-CO-15.ecart": {"observed", "exclusive", "tax", "expected"},
        "en16931.BR-CO-15.operande": {"missing", "de_document"},
        "en16931.BR-CO-15.tva": {"count", "currency", "de_document"},
        "en16931.BR-CO-16.egalite": {"observed", "inclusive"},
        "en16931.BR-CO-16.acompte": {"observed", "inclusive", "prepaid", "expected"},
        "en16931.BR-CO-16.arrondi": {"observed", "rounding", "computed", "inclusive"},
        "en16931.BR-CO-16.acompte_arrondi": {"observed", "rounding", "computed", "inclusive", "prepaid", "expected"},
        "en16931.BR-CO-16.operande": {"missing", "de_document"},
    }
    for template in mt.EN16931_INVOICE_TEMPLATES:
        assert template.message_type == "BUSINESS" and template.recommendation_pattern
        assert not template.optional_placeholders
        if template.template_id in lot2_placeholders:
            assert template.required_placeholders == lot2_placeholders[template.template_id], template.template_id
        else:
            assert template.required_placeholders <= {"document", "de_document"}
    # Règles communes : la définition du template de l'avoir, à l'identique (même texte, mêmes placeholders).
    for template_id in ("en16931.BR-02", "en16931.BR-04", "en16931.BR-06", "en16931.BR-07", "en16931.BR-08",
                        "en16931.BR-09", "en16931.BR-10",
                        "en16931.BR-12", "en16931.BR-13", "en16931.BR-14",
                        "en16931.BR-CO-13.ecart", "en16931.BR-CO-13.operande",
                        "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva"):
        assert mt.EN16931_INVOICE_REGISTRY.get_template(template_id) == mt.EN16931_REGISTRY.get_template(template_id)
    # Le registre de l'avoir ne reçoit rien : ni BR-11, ni BR-CO-10, ni BR-CO-16, ni la formulation accordée au féminin.
    credit_note_ids = mt.EN16931_REGISTRY.template_ids()
    assert "en16931.BR-11" not in credit_note_ids and "en16931.BR-05.feminin" not in credit_note_ids
    assert not any(template_id.startswith(("en16931.BR-CO-16", "en16931.BR-CO-10")) for template_id in credit_note_ids)
    assert len(credit_note_ids) == len(mt.EN16931_CREDITNOTE_TEMPLATES) == 37      # inchangé depuis R14
    assert mt.EN16931_REGISTRY.get_template("en16931.BR-05").recommendation_pattern == (
        "Indiquez le code de la devise dans laquelle {document} est établi, puis relancez la validation.")
    # Les trois templates pilotes R12 ne changent pas.
    assert mt.PILOT_REGISTRY.template_ids() == ("legacy.BR-S-9", "legacy.G1.01", "legacy.G1.07")
    assert len(mt.PILOT_TEMPLATES) == 3


def test_invoice_template_render_is_exact_and_fails_closed():
    values = {"document": "la facture", "de_document": "de la facture"}
    rendered = mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-05.feminin", values)
    assert rendered.message == "La devise de la facture n'est pas renseignée."
    assert rendered.recommendation == (
        "Indiquez le code de la devise dans laquelle la facture est établie, puis relancez la validation.")
    with pytest.raises(mt.TemplateRenderError):                   # placeholder requis manquant
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-05.feminin", {"document": "la facture"})
    with pytest.raises(mt.TemplateRenderError):                   # formulation de l'avoir : absente de ce registre
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-05", values)
    for outside in ("en16931.BR-21", "en16931.BR-29", "en16931.BR-CL-18", "en16931.BR-01", "en16931.BR-CO-11",
                    "en16931.BR-S-09.ecart", "en16931.BR-45"):
        with pytest.raises(mt.TemplateRenderError):               # règle hors lot : aucun template
            mt.EN16931_INVOICE_REGISTRY.render(outside, values)
    # Lot 2 : rendu exact d'une formulation de calcul, et refus si une valeur manque.
    rendered = mt.EN16931_INVOICE_REGISTRY.render(
        "en16931.BR-CO-16.acompte",
        {"observed": "240.00 EUR", "inclusive": "240.00 EUR", "prepaid": "100.00 EUR", "expected": "140.00 EUR"})
    assert rendered.message == ("Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) "
                                "diminué du montant déjà payé (100.00 EUR), soit 140.00 EUR.")
    with pytest.raises(mt.TemplateRenderError):
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-CO-16.acompte", {"observed": "240.00 EUR"})


# ============================================================
# Chaque règle, appelée directement sur le modèle
# ============================================================

def test_valid_invoice_has_no_violation_for_any_rule():
    model = _invoice()
    for rule_id in LOT_RULE_IDS:
        assert CHECKS[rule_id](model) == [], rule_id


@pytest.mark.parametrize("rule_id, overrides", [
    ("BR-02", {"invoice_id": None}), ("BR-02", {"invoice_id": ""}), ("BR-02", {"invoice_id": " \t\r\n"}),
    ("BR-04", {"invoice_type_code": None}), ("BR-04", {"invoice_type_code": "  "}),
    ("BR-05", {"document_currency_code": None}), ("BR-05", {"document_currency_code": ""}),
    ("BR-05", {"document_currency_code": "\n"}),
])
def test_header_rules_are_violated_by_an_absent_or_blank_value(rule_id, overrides):
    errors = CHECKS[rule_id](_invoice(**overrides))
    assert [e.rule_id for e in errors] == [rule_id]
    bt, field_name, xpath = RULE_DETAILS[rule_id]
    assert (errors[0].code, errors[0].bt, errors[0].field_name, errors[0].xml_tag) == ("REJ_SEMAN", bt, field_name, xpath)


@pytest.mark.parametrize("rule_id, overrides", [
    ("BR-02", {"invoice_id": " "}), ("BR-02", {"invoice_id": "0"}),
    ("BR-04", {"invoice_type_code": " "}), ("BR-05", {"document_currency_code": " "}),
])
def test_header_rules_accept_any_value_that_is_not_xml_whitespace(rule_id, overrides):
    """normalize-space ne retire que les espaces XML : un espace insécable est une valeur."""
    assert CHECKS[rule_id](_invoice(**overrides)) == []


@pytest.mark.parametrize("rule_id, side", [("BR-06", "seller"), ("BR-07", "buyer")])
def test_legal_name_rules(rule_id, side):
    def run(names):
        model = _invoice(**{side: _party(registration_names=names)})
        return [e.rule_id for e in CHECKS[rule_id](model)], inv_rules.evaluation_scope("EN16931-INV." + rule_id, model)

    evaluated = (inv_rules.SCOPE_EVALUATED, None)
    assert run(["Exemple SAS"]) == ([], evaluated)
    assert run([" "]) == ([], evaluated)                    # espace insécable : une valeur
    assert run([]) == ([rule_id], evaluated)                      # aucun nom légal
    assert run([""]) == ([rule_id], evaluated)
    assert run([" \t"]) == ([rule_id], evaluated)
    # Plusieurs noms légaux : l'assertion officielle n'est pas évaluable ; aucune violation, aucun choix.
    not_evaluable = (inv_rules.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)
    assert run(["", "Exemple SAS"]) == ([], not_evaluable)
    assert run(["", ""]) == ([], not_evaluable)
    # Partie absente : aucun nom légal.
    absent = _invoice(**{side: None})
    assert [e.rule_id for e in CHECKS[rule_id](absent)] == [rule_id]
    assert CHECKS[rule_id](absent)[0].line is None
    with pytest.raises(ValueError, match="REGISTRATION_NAMES_UNDETERMINED"):
        CHECKS[rule_id](_invoice(**{side: _party(registration_names=None)}))


@pytest.mark.parametrize("presence_rule, country_rule, side", [("BR-08", "BR-09", "seller"), ("BR-10", "BR-11", "buyer")])
def test_address_rules_three_states(presence_rule, country_rule, side):
    not_applicable = (inv_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
    evaluated = (inv_rules.SCOPE_EVALUATED, None)
    country_implementation = "EN16931-INV." + country_rule

    # 1. Adresse présente avec code pays : aucune violation.
    complete = _invoice()
    assert CHECKS[presence_rule](complete) == [] and CHECKS[country_rule](complete) == []
    assert inv_rules.evaluation_scope(country_implementation, complete) == evaluated

    # 2. Adresse présente sans code pays : seule la règle du pays est violée.
    for blank in (None, "", "  ", "\t\n"):
        without_country = _invoice(**{side: _party(country_code=blank)})
        assert CHECKS[presence_rule](without_country) == []
        errors = CHECKS[country_rule](without_country)
        assert [e.rule_id for e in errors] == [country_rule]
        assert errors[0].line == 25                               # ligne de l'adresse
        assert (errors[0].bt, errors[0].field_name, errors[0].xml_tag) == RULE_DETAILS[country_rule]
    assert CHECKS[country_rule](_invoice(**{side: _party(country_code=" ")})) == []

    # 3. Adresse absente : seule la règle de présence est violée ; la règle du pays n'a pas de contexte.
    absent = _invoice(**{side: _party(postal_address_present=False, postal_address_line=None, country_code=None)})
    errors = CHECKS[presence_rule](absent)
    assert [e.rule_id for e in errors] == [presence_rule] and errors[0].line == 20   # ligne de la partie
    assert CHECKS[country_rule](absent) == []
    assert inv_rules.evaluation_scope(country_implementation, absent) == not_applicable
    assert inv_rules.evaluation_scope("EN16931-INV." + presence_rule, absent) == evaluated

    # Partie absente : même traitement qu'une adresse absente, sans ligne inventée.
    no_party = _invoice(**{side: None})
    assert [e.rule_id for e in CHECKS[presence_rule](no_party)] == [presence_rule]
    assert CHECKS[presence_rule](no_party)[0].line is None and CHECKS[country_rule](no_party) == []

    # Présence non déterminée par le parser : précondition indisponible, jamais une violation.
    undetermined = _invoice(**{side: _party(postal_address_present=None)})
    for rule_id in (presence_rule, country_rule):
        with pytest.raises(ValueError, match="POSTAL_ADDRESS_PRESENCE_UNDETERMINED"):
            CHECKS[rule_id](undetermined)


def test_buyer_rules_do_not_look_at_the_seller_and_conversely():
    seller_only = _invoice(seller=_party(country_code=None))
    assert [e.rule_id for e in CHECKS["BR-09"](seller_only)] == ["BR-09"] and CHECKS["BR-11"](seller_only) == []
    buyer_only = _invoice(buyer=_party(country_code=None))
    assert [e.rule_id for e in CHECKS["BR-11"](buyer_only)] == ["BR-11"] and CHECKS["BR-09"](buyer_only) == []


def test_rules_do_not_mutate_the_model():
    for name, _expected in FIXTURE_VIOLATIONS:
        model = parse_ubl_invoice(str(FIX / name))
        before = copy.deepcopy(model)
        for rule_id in LOT_RULE_IDS:
            CHECKS[rule_id](model)
        assert model == before, name


def test_evaluation_scope_contract():
    model = _invoice()
    for implementation_id in LOT_IMPLEMENTATION_IDS:
        assert inv_rules.evaluation_scope(implementation_id, model) == (inv_rules.SCOPE_EVALUATED, None)
    with pytest.raises(KeyError):                                 # implémentation d'une autre composition
        inv_rules.evaluation_scope("EN16931-CN.BR-02", model)
    with pytest.raises(KeyError):
        inv_rules.evaluation_scope("BR-1", model)
    with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
        inv_rules.evaluation_scope("EN16931-INV.BR-02", _credit_note())
    with pytest.raises(TypeError):
        inv_rules.evaluation_scope("EN16931-INV.BR-02", parse_ubl(str(AIFE_INVOICE)))
    # La composition de l'avoir refuse de même une facture.
    with pytest.raises(TypeError):
        cn_rules.evaluation_scope("EN16931-CN.BR-02", model)
    with pytest.raises(KeyError):
        cn_rules.evaluation_scope("EN16931-INV.BR-02", _credit_note())


# ============================================================
# Lot 2 — totaux et calculs, appelés directement sur le modèle
# ============================================================
# Les attendus de chaque table sont calculés à la main d'après l'assertion
# officielle (round(x * 10 * 10) div 100 : arrondi au centime, demis vers
# +infini), jamais d'après le résultat du moteur.

EVALUATED = (inv_rules.SCOPE_EVALUATED, None)
NOT_APPLICABLE = (inv_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
UNREADABLE = (inv_rules.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_UNREADABLE_VALUE)


def _amount(text, currency="EUR"):
    return MonetaryAmount(raw_text=text, value=Decimal(text), currency_id=currency, source_line=1)


def _unreadable(text="abc"):
    """Montant présent dont le texte n'est pas un nombre (impossible après le XSD)."""
    return MonetaryAmount(raw_text=text, value=None, currency_id="EUR", source_line=1)


def _totals(model=None, **amounts):
    model = _invoice() if model is None else model
    for attribute, text in amounts.items():
        setattr(model.monetary_total, attribute, None if text is None else _amount(text))
    return model


def _ids(errors):
    return [error.rule_id for error in errors]


def _scope_of(rule_id, model):
    return inv_rules.evaluation_scope("EN16931-INV." + rule_id, model)


def _multi():
    return parse_ubl_invoice(str(FIX / "inv_en16931_multi_taux_remises_devises.xml"))


TOTAL_CASES = [("BR-12", "line_extension_amount"), ("BR-13", "tax_exclusive_amount"), ("BR-14", "tax_inclusive_amount")]


@pytest.mark.parametrize("rule_id, attribute", TOTAL_CASES, ids=[case[0] for case in TOTAL_CASES])
def test_total_presence_rule(rule_id, attribute):
    model = _totals(**{attribute: None})
    errors = CHECKS[rule_id](model)
    assert _ids(errors) == [rule_id]
    error = errors[0]
    assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS[rule_id]
    assert error.line == model.monetary_total.source_line and error.received_value is None
    for other, _attribute in TOTAL_CASES:                          # seule la règle du montant manquant
        if other != rule_id:
            assert CHECKS[other](model) == []
    for raw in ("0", "0.00", "-240.00"):                           # un montant présent, même nul ou négatif
        assert CHECKS[rule_id](_totals(**{attribute: raw})) == []
    # Portée : évaluée dès que le bloc des totaux existe ; sans lui, la règle n'a pas de contexte.
    assert _scope_of(rule_id, model) == EVALUATED
    without_total = _invoice(monetary_total=None)
    assert CHECKS[rule_id](without_total) == [] and _scope_of(rule_id, without_total) == NOT_APPLICABLE


def _line(text, line_id="1"):
    return UblInvoiceLine(line_id=line_id, line_extension_amount=None if text is None else _amount(text), source_line=1)


def _with_lines(declared, lines, nested=()):
    """Facture de référence dont la somme des lignes déclarée (BT-106), les lignes
    de niveau document et les lignes imbriquées sont remplacées."""
    model = _totals(line_extension_amount=declared)
    model.lines = [_line(text, str(index)) for index, text in enumerate(lines, 1)]
    model.nested_lines = [_line(text, f"N{index}") for index, text in enumerate(nested, 1)]
    return model


@pytest.mark.parametrize("declared, lines, nested, violated", [
    # Une ligne.
    ("200.00", ["200.00"], [], False), ("200", ["200.00"], [], False), ("200.00", ["190.00"], [], True),
    ("200.00", ["200.004"], [], False),               # 200.004 arrondi au centime = 200.00
    ("200.00", ["200.005"], [], True),                # 200.005 arrondi au centime = 200.01
    ("200.01", ["200.005"], [], False),
    ("200.004", ["200.004"], [], True),               # seul le calcul est arrondi, pas le total déclaré
    # Plusieurs lignes : la somme est arrondie une seule fois.
    ("200.00", ["120.00", "80.00"], [], False), ("200.00", ["200.00", "80.00"], [], True),
    ("200.00", ["100.002", "100.002"], [], False),    # 200.004 arrondi au centime = 200.00
    ("200.00", ["100.004", "100.004"], [], True),     # 200.008 arrondi au centime = 200.01
    ("200.01", ["100.004", "100.004"], [], False),    # (un arrondi par ligne aurait donné 200.00)
    ("0.00", ["100.00", "-100.00"], [], False),
    # Lignes imbriquées : elles comptent dans la somme (« // » : toute ligne du document).
    ("200.00", ["150.00"], ["50.00"], False), ("200.00", ["200.00"], ["50.00"], True),
    ("250.00", ["200.00"], ["50.00"], False), ("200.00", ["100.00"], ["60.00", "40.00"], False),
    ("200.00", ["100.00"], ["60.00", "40.01"], True),
    # Montants négatifs : signes conservés ; un demi est arrondi vers +infini.
    ("-200.00", ["-200.00"], [], False), ("-200.00", ["200.00"], [], True),
    ("-200.00", ["-200.005"], [], False),             # -200.005 arrondi au centime = -200.00
    ("-200.01", ["-200.006"], [], False),             # -200.006 arrondi au centime = -200.01
    # Aucune ligne (impossible après le XSD) : la somme vaut zéro.
    ("0", [], [], False), ("200.00", [], [], True),
])
def test_br_co_10_sum_of_line_net_amounts(declared, lines, nested, violated):
    model = _with_lines(declared, lines, nested)
    errors = CHECKS["BR-CO-10"](model)
    assert _ids(errors) == (["BR-CO-10"] if violated else [])
    assert _scope_of("BR-CO-10", model) == EVALUATED
    if violated:
        error = errors[0]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-CO-10"]
        assert error.line == model.monetary_total.source_line and error.received_value == declared
        assert Decimal(error.expected_value) != Decimal(declared)
        assert Decimal(error.expected_value).as_tuple().exponent == -2      # somme arrondie au centime


def test_br_co_10_counts_every_invoice_line_of_the_document():
    """Lignes de niveau document et lignes imbriquées : `all_lines` du modèle,
    dans cet ordre ; `lines` garde son sens (niveau document seulement)."""
    model = _with_lines("200.00", ["150.00"], ["30.00", "20.00"])
    assert [line.line_id for line in model.lines] == ["1"]
    assert [line.line_id for line in model.nested_lines] == ["N1", "N2"]
    assert [line.line_id for line in model.all_lines] == ["1", "N1", "N2"]
    assert model.get_nb_lines() == 1
    assert CHECKS["BR-CO-10"](model) == []
    model.nested_lines = model.nested_lines[:1]                    # une ligne imbriquée en moins : 180.00
    (error,) = CHECKS["BR-CO-10"](model)
    assert error.expected_value == "180.00"
    # `all_lines` est une nouvelle liste : la modifier ne touche pas le modèle, que la facture
    # ait des lignes des deux sortes, seulement des lignes imbriquées ou seulement des lignes de niveau document.
    model.all_lines.clear()
    assert len(model.all_lines) == 2
    only_nested = _with_lines("50.00", [], ["50.00"])
    only_nested.all_lines.clear()
    assert len(only_nested.nested_lines) == 1 and only_nested.all_lines is not only_nested.nested_lines
    only_document = _with_lines("200.00", ["200.00"])
    only_document.all_lines.clear()
    assert len(only_document.lines) == 1 and only_document.all_lines is not only_document.lines
    # Une ligne sans montant net (impossible après le XSD) n'apporte rien à la somme, comme dans l'assertion.
    partial = _with_lines("200.00", ["200.00", None], [None])
    assert CHECKS["BR-CO-10"](partial) == [] and _scope_of("BR-CO-10", partial) == EVALUATED


def test_br_co_10_is_violated_when_the_declared_total_is_absent():
    """Total déclaré absent : l'égalité officielle est fausse — violation, sans
    somme attendue publiée (même traitement que BR-CO-13)."""
    model = _totals(line_extension_amount=None)
    errors = CHECKS["BR-CO-10"](model)
    assert _ids(errors) == ["BR-CO-10"]
    assert errors[0].expected_value is None and errors[0].received_value is None
    assert _scope_of("BR-CO-10", model) == EVALUATED
    assert _ids(CHECKS["BR-12"](model)) == ["BR-12"] and _ids(CHECKS["BR-CO-13"](model)) == ["BR-CO-13"]


def test_br_co_10_three_scope_states():
    # 1. Évaluée.
    assert _scope_of("BR-CO-10", _invoice()) == EVALUATED
    # 2. Non applicable : pas de bloc des totaux (impossible après le XSD).
    without_total = _invoice(monetary_total=None)
    assert CHECKS["BR-CO-10"](without_total) == [] and _scope_of("BR-CO-10", without_total) == NOT_APPLICABLE
    # 3. Non évaluable : le total déclaré ou le montant d'une ligne — de niveau document ou
    #    imbriquée — est illisible. Ni violation, ni succès, ni exception.
    for incoherent in ("200.00", "999.00"):
        declared = _with_lines(incoherent, ["200.00"])
        declared.monetary_total.line_extension_amount = _unreadable()
        of_line = _with_lines(incoherent, ["200.00", "10.00"])
        of_line.lines[1].line_extension_amount = _unreadable()
        of_nested = _with_lines(incoherent, ["200.00"], ["10.00"])
        of_nested.nested_lines[0].line_extension_amount = _unreadable()
        for model in (declared, of_line, of_nested):
            assert CHECKS["BR-CO-10"](model) == []
            assert _scope_of("BR-CO-10", model) == UNREADABLE


def test_br_co_10_accepts_the_invoice_model_only():
    """La règle lit toutes les lignes du document, que seul le modèle de la
    facture porte : elle refuse l'avoir (code propre) comme tout autre modèle."""
    credit_note = _credit_note()
    assert not hasattr(credit_note, "nested_lines") and not hasattr(credit_note, "all_lines")
    with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
        cn_rules.check_br_co_10(credit_note)
    with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
        cn_rules._scope_br_co_10(credit_note)
    with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):      # modèle du service historique
        cn_rules.check_br_co_10(parse_ubl(str(AIFE_INVOICE)))
    assert "BR-CO-10" not in CN_CHECKS
    assert not any(function is cn_rules.check_br_co_10 for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)
    assert not any(i.endswith(".BR-CO-10") for i in get_ruleset(CN_RULESET).implementation_ids)
    with pytest.raises(KeyError):
        cn_rules.evaluation_scope("EN16931-CN.BR-CO-10", credit_note)


def test_a_credit_note_whose_line_total_does_not_match_its_lines_is_still_accepted(tmp_path):
    """Par le vrai pipeline : BR-CO-10 n'est pas dans la composition de l'avoir ;
    un avoir dont une ligne ne correspond plus au total des lignes ne reçoit
    aucune violation."""
    text = (CN_FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    start = text.index("<cbc:LineExtensionAmount", text.index("<cac:CreditNoteLine>"))
    end = text.index("</cbc:LineExtensionAmount>", start)
    opening = text[start:text.index(">", start) + 1]
    path = tmp_path / "avoir_ligne_incoherente.xml"
    path.write_text(text[:start] + opening + "999.00" + text[end:], encoding="utf-8", newline="\n")
    parsed = parse_ubl_creditnote(str(path))
    assert parsed.lines[0].line_extension_amount.raw_text == "999.00"
    assert parsed.monetary_total.line_extension_amount.raw_text != "999.00"
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.trace.ruleset_used == (CN_RULESET,)
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS


@pytest.mark.parametrize("lines, allowances, charges, exclusive, violated", [
    ("200.00", None, None, "200.00", False),          # sans remise ni charge : égalité exacte
    ("200.00", None, None, "200", False),
    ("200.00", None, None, "200.01", True),
    ("200.004", None, None, "200.00", True),          # sans remise ni charge : aucun arrondi
    ("200.00", "10.00", None, "190.00", False),
    ("200.00", "10.00", None, "200.00", True),        # remise non déduite
    ("200.00", None, "5.00", "205.00", False),
    ("200.00", "10.00", "5.00", "195.00", False),
    ("200.00", "10.00", "5.00", "205.00", True),      # charges et remises inversées
    ("200.00", None, "0.004", "200.00", False),       # 200.004 arrondi au centime = 200.00
    ("200.00", None, "0.005", "200.01", False),       # 200.005 arrondi au centime = 200.01
    ("200.00", None, "0.005", "200.00", True),
    ("200.004", "0", None, "200.00", False),          # avec un total déclaré : arrondi à 2 décimales
    ("-200.00", "-10.00", None, "-190.00", False),    # montants négatifs : signes conservés
    ("-200.00", None, None, "200.00", True),
])
def test_br_co_13_total_without_vat(lines, allowances, charges, exclusive, violated):
    model = _totals(line_extension_amount=lines, allowance_total_amount=allowances,
                    charge_total_amount=charges, tax_exclusive_amount=exclusive)
    errors = CHECKS["BR-CO-13"](model)
    assert _ids(errors) == (["BR-CO-13"] if violated else [])
    if violated:
        error = errors[0]
        assert (error.bt, error.field_name, error.xml_tag) == RULE_DETAILS["BR-CO-13"]
        assert error.line == model.monetary_total.source_line
        assert error.received_value == exclusive and error.expected_value is not None


@pytest.mark.parametrize("attribute", ["tax_exclusive_amount", "line_extension_amount"])
def test_br_co_13_is_violated_when_an_operand_is_absent(attribute):
    """Opérande absent : l'égalité officielle est fausse — violation, sans montant
    calculé inventé (même traitement que pour l'avoir)."""
    model = _totals(**{attribute: None})
    errors = CHECKS["BR-CO-13"](model)
    assert _ids(errors) == ["BR-CO-13"] and errors[0].expected_value is None
    assert _scope_of("BR-CO-13", model) == EVALUATED
    without_total = _invoice(monetary_total=None)
    assert CHECKS["BR-CO-13"](without_total) == [] and _scope_of("BR-CO-13", without_total) == NOT_APPLICABLE


@pytest.mark.parametrize("exclusive, tax, inclusive, violated", [
    ("200.00", "40.00", "240.00", False), ("200.00", "40.00", "240", False),
    ("200.00", "40.00", "240.01", True), ("200.00", "50.00", "240.00", True),
    ("200.00", "40.004", "240.00", False),            # 240.004 arrondi au centime = 240.00
    ("200.00", "40.005", "240.01", False),            # 240.005 arrondi au centime = 240.01
    ("200.00", "40.005", "240.00", True),
    ("-200.00", "-40.00", "-240.00", False), ("-200.00", "-40.00", "240.00", True),
    ("200.00", "0", "200.00", False),
])
def test_br_co_15_total_with_vat(exclusive, tax, inclusive, violated):
    model = _totals(tax_exclusive_amount=exclusive, tax_inclusive_amount=inclusive)
    model.tax_totals[0].tax_amount = _amount(tax)
    errors = CHECKS["BR-CO-15"](model)
    assert _ids(errors) == (["BR-CO-15"] if violated else [])
    if violated:
        assert (errors[0].bt, errors[0].field_name, errors[0].xml_tag) == RULE_DETAILS["BR-CO-15"]
        assert errors[0].received_value == inclusive and errors[0].line == model.monetary_total.source_line


def test_br_co_15_requires_exactly_one_document_level_tax_total_in_the_document_currency():
    multi = _multi()                                              # EUR (document) et USD (comptabilisation)
    assert multi.document_currency_code == "EUR"
    assert [total.tax_amount.currency_id for total in multi.tax_totals] == ["EUR", "USD"]
    assert CHECKS["BR-CO-15"](multi) == []
    none = _invoice()
    none.tax_totals[0].tax_amount = _amount("40.00", currency="USD")
    assert _ids(CHECKS["BR-CO-15"](none)) == ["BR-CO-15"] and CHECKS["BR-CO-15"](none)[0].expected_value is None
    two = _invoice()
    two.tax_totals = two.tax_totals + [copy.deepcopy(two.tax_totals[0])]
    assert _ids(CHECKS["BR-CO-15"](two)) == ["BR-CO-15"]
    # La devise est comparée telle quelle : une valeur entourée d'espaces ne correspond à aucun montant.
    for raw in (" EUR", "eur", ""):
        assert _ids(CHECKS["BR-CO-15"](_invoice(document_currency_code=raw))) == ["BR-CO-15"], repr(raw)
    # Sans devise du document, la règle n'a pas de contexte (l'absence relève de BR-05).
    absent = _invoice(document_currency_code=None)
    assert CHECKS["BR-CO-15"](absent) == [] and _scope_of("BR-CO-15", absent) == NOT_APPLICABLE
    assert _ids(CHECKS["BR-05"](absent)) == ["BR-05"]
    for attribute in ("tax_inclusive_amount", "tax_exclusive_amount"):
        model = _totals(**{attribute: None})
        errors = CHECKS["BR-CO-15"](model)
        assert _ids(errors) == ["BR-CO-15"] and errors[0].expected_value is None
        assert _scope_of("BR-CO-15", model) == EVALUATED


@pytest.mark.parametrize("inclusive, prepaid, rounding, payable, violated", [
    # Ni montant déjà payé ni arrondi : égalité exacte, sans aucun arrondi.
    ("240.00", None, None, "240.00", False), ("240.00", None, None, "240", False),
    ("240.00", None, None, "240.01", True), ("240.00", None, None, "250.00", True),
    ("240.004", None, None, "240.00", True), ("240.004", None, None, "240.004", False),
    # Montant déjà payé seul : (total TTC − montant déjà payé) arrondi au centime.
    ("240.00", "100.00", None, "140.00", False), ("240.00", "100.00", None, "240.00", True),
    ("240.00", "0", None, "240.00", False),
    ("240.00", "0.004", None, "240.00", False),       # 239.996 arrondi au centime = 240.00
    ("240.00", "0.005", None, "240.00", False),       # 239.995 arrondi au centime = 240.00 (demi vers +infini)
    ("240.00", "0.006", None, "240.00", True),        # 239.994 arrondi au centime = 239.99
    ("240.004", "0", None, "240.00", False),          # le total TTC est arrondi dans cette branche
    ("240.00", "240.00", None, "0.00", False), ("240.00", "300.00", None, "-60.00", False),
    # Arrondi seul : (montant à payer − arrondi) arrondi au centime = total TTC exact.
    ("240.00", None, "0.05", "240.05", False), ("240.00", None, "0.05", "240.00", True),
    ("240.00", None, "-0.03", "239.97", False),
    ("240.00", None, "0", "240.004", False),          # 240.004 arrondi au centime = 240.00
    ("240.00", None, "0", "240.005", True),           # 240.005 arrondi au centime = 240.01
    ("240.004", None, "0", "240.004", True),          # le total TTC n'est pas arrondi dans cette branche
    # Les deux : chaque membre est arrondi au centime.
    ("240.00", "100.00", "0.05", "140.05", False), ("240.00", "100.00", "0.05", "141.05", True),
    ("240.00", "100.00", "0.05", "140.00", True), ("240.004", "100.00", "0.05", "140.05", False),
    ("240.00", "100.004", "0.05", "140.05", False),   # 139.996 arrondi au centime = 140.00
    ("240.00", "100.006", "0.05", "140.05", True),    # 139.994 arrondi au centime = 139.99
    # Montants négatifs : signes conservés ; un demi est arrondi vers +infini.
    ("-240.00", None, None, "-240.00", False), ("-240.00", None, None, "240.00", True),
    ("-240.00", "0.005", None, "-240.00", False),     # -240.005 arrondi au centime = -240.00
    ("-240.00", "0.006", None, "-240.00", True),      # -240.006 arrondi au centime = -240.01
])
def test_br_co_16_amount_due_for_payment(inclusive, prepaid, rounding, payable, violated):
    model = _totals(tax_inclusive_amount=inclusive, prepaid_amount=prepaid, payable_rounding_amount=rounding,
                    payable_amount=payable)
    errors = CHECKS["BR-CO-16"](model)
    assert _ids(errors) == (["BR-CO-16"] if violated else [])
    assert _scope_of("BR-CO-16", model) == EVALUATED
    if violated:
        error = errors[0]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-CO-16"]
        assert error.line == model.monetary_total.source_line and error.received_value == payable
        # La valeur attendue publiée n'est jamais le montant déclaré lui-même.
        assert error.expected_value is None or Decimal(error.expected_value) != Decimal(payable)


def test_br_co_16_uses_the_same_rounding_as_the_other_calculations():
    """round(x * 10 * 10) div 100 : même utilitaire que BR-CO-13 et BR-CO-15."""
    for value, expected in (("239.994", "239.99"), ("239.995", "240.00"), ("239.996", "240.00"),
                            ("-240.005", "-240.00"), ("-240.006", "-240.01"), ("0.005", "0.01"), ("-0.005", "0.00")):
        assert cn_rules._round2(Decimal(value)) == Decimal(expected), value


@pytest.mark.parametrize("absent", [("tax_inclusive_amount",), ("payable_amount",), ("payable_amount", "tax_inclusive_amount")])
def test_br_co_16_is_violated_when_a_required_operand_is_absent(absent):
    """Opérande absent : aucune des quatre branches de l'assertion n'est vraie —
    violation, sans montant attendu inventé. (Le montant à payer ne peut pas
    être absent après le XSD : seul le total TTC atteint ce cas par le pipeline.)"""
    model = _totals(**{attribute: None for attribute in absent})
    errors = CHECKS["BR-CO-16"](model)
    assert _ids(errors) == ["BR-CO-16"] and errors[0].expected_value is None
    assert errors[0].received_value == (None if "payable_amount" in absent else "240.00")
    assert _scope_of("BR-CO-16", model) == EVALUATED
    # Montant déjà payé ou arrondi absents : ce sont des branches de l'assertion, pas des données manquantes.
    assert CHECKS["BR-CO-16"](_totals(prepaid_amount=None, payable_rounding_amount=None)) == []


def test_br_co_16_three_scope_states():
    # 1. Évaluée : le bloc des totaux existe et ses montants sont lisibles.
    assert _scope_of("BR-CO-16", _invoice()) == EVALUATED
    # 2. Non applicable : pas de bloc des totaux (impossible après le XSD), aucune violation.
    without_total = _invoice(monetary_total=None)
    assert CHECKS["BR-CO-16"](without_total) == [] and _scope_of("BR-CO-16", without_total) == NOT_APPLICABLE
    # 3. Non évaluable : un opérande présent mais illisible — ni violation, ni succès, ni exception.
    for attribute in ("payable_amount", "tax_inclusive_amount", "prepaid_amount", "payable_rounding_amount"):
        for incoherent in (False, True):
            model = _totals(payable_amount="999.00") if incoherent else _invoice()
            setattr(model.monetary_total, attribute, _unreadable())
            assert CHECKS["BR-CO-16"](model) == [], attribute
            assert _scope_of("BR-CO-16", model) == UNREADABLE, attribute
    # Un opérande illisible n'est jamais traité comme un opérande absent.
    model = _invoice()
    model.monetary_total.prepaid_amount = _unreadable("")
    assert CHECKS["BR-CO-16"](model) == [] and _scope_of("BR-CO-16", model) == UNREADABLE


def test_br_co_16_not_evaluable_is_reported_and_never_counted_as_evaluated(monkeypatch, tmp_path):
    model = _invoice()
    model.monetary_total.prepaid_amount = _unreadable()
    summary = summarize_rule_scope(model, dispatch_rules(model, _resolution(RULESET)))
    assert summary.not_evaluable == (("BR-CO-16", "VALEUR_ILLISIBLE"),) and summary.violated == ()
    assert "BR-CO-16" in summary.called and "BR-CO-16" not in summary.evaluated

    def parser_with_unreadable_prepaid(filepath):
        parsed = parse_ubl_invoice(filepath)
        parsed.monetary_total.prepaid_amount = _unreadable()
        return parsed

    monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice_en16931", parser_with_unreadable_prepaid)
    report = _run("inv_en16931_valide.xml", tmp_path).report
    scope = report["portee_validation"]
    assert _rules(report) == []
    assert scope["detail_non_evaluees"] == [{
        "regle": "BR-CO-16", "statut": "NON_EVALUABLE", "motif": "VALEUR_ILLISIBLE",
        "explication": "une valeur nécessaire au contrôle n'a pas pu être lue dans le document"}]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, 15, 1)
    assert "(15 règle(s) évaluée(s))" in scope["mention"]


def test_an_unreadable_amount_is_never_a_violation_nor_a_success_for_the_shared_calculations():
    """BR-CO-13 et BR-CO-15 (communes, comportement de l'avoir conservé) : un
    montant illisible est une défaillance technique, traitée par le dispatcher."""
    model = _invoice()
    model.monetary_total.tax_inclusive_amount = _unreadable()
    with pytest.raises(ValueError, match="AMOUNT_UNREADABLE"):
        CHECKS["BR-CO-15"](model)
    assert CHECKS["BR-CO-16"](model) == [] and _scope_of("BR-CO-16", model) == UNREADABLE
    with pytest.raises(DispatchError) as raised:
        dispatch_rules(model, _resolution(RULESET))
    assert raised.value.implementation_id == "EN16931-INV.BR-CO-15"
    assert raised.value.partial.executed_rulesets == () and raised.value.partial.errors == ()
    other = _invoice()
    other.monetary_total.line_extension_amount = _unreadable()
    with pytest.raises(ValueError, match="AMOUNT_UNREADABLE"):
        CHECKS["BR-CO-13"](other)


def test_the_xsd_rejects_a_non_numeric_or_missing_amount_before_any_rule(monkeypatch, tmp_path):
    """Un montant non numérique, ou un montant à payer absent, n'atteint jamais
    les règles : le contrôle de structure s'arrête avant."""
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")
    payable = '    <cbc:PayableAmount currencyID="EUR">240.00</cbc:PayableAmount>\n'
    assert text.count(payable) == 1
    variants = {
        "montant_a_payer_non_numerique": text.replace(payable, payable.replace("240.00", "abc")),
        "montant_a_payer_vide": text.replace(payable, payable.replace("240.00", "")),
        "montant_a_payer_absent": text.replace(payable, ""),
        "montant_deja_paye_non_numerique": text.replace(
            payable, '    <cbc:PrepaidAmount currencyID="EUR">1,5</cbc:PrepaidAmount>\n' + payable),
        "arrondi_non_numerique": text.replace(
            payable, '    <cbc:PayableRoundingAmount currencyID="EUR">NaN</cbc:PayableRoundingAmount>\n' + payable),
    }
    spies = RuleSpies(monkeypatch)
    for name, content in variants.items():
        path = tmp_path / (name + ".xml")
        path.write_text(content, encoding="utf-8", newline="\n")
        result = validate_document(str(path), output_dir=str(tmp_path / name))
        assert result.trace.xsd_status is XsdStatus.FAILED, name
        assert result.report["ruleset_used"] == [] and result.trace.rule_result is None, name
        assert all(e["niveau"] != "REGLE METIER" for e in result.report["erreurs"]), name
    assert spies.count("en16931_invoice_parser") == 0 and spies.called() == ()


def test_br_co_15_counts_only_the_document_level_tax_totals():
    """Dans l'assertion, cac:TaxTotal est un chemin relatif à la racine : un total
    de TVA porté par une ligne de facture, même dans la devise du document, ne
    compte pas."""
    model = _invoice()
    of_line = dataclasses.replace(copy.deepcopy(model.tax_totals[0]), location=XmlLocation(
        path="/ubl:Invoice/cac:InvoiceLine/cac:TaxTotal", line=90, document_level=False, credit_note_line=1))
    model.all_tax_totals = model.all_tax_totals + [of_line]
    assert len(model.tax_totals) == 1 and len(model.all_tax_totals) == 2
    assert CHECKS["BR-CO-15"](model) == []


def test_br_co_16_is_not_delivered_for_the_credit_note():
    """BR-CO-16 est écrite pour les deux types de document, mais n'est liée qu'à
    la facture : elle ne figure dans aucune composition de l'avoir et son texte
    n'existe que dans le registre de la facture. BR-CO-10, elle, refuse l'avoir
    (voir test_br_co_10_accepts_the_invoice_model_only)."""
    assert "BR-CO-16" not in CN_CHECKS and "BR-CO-10" not in CN_CHECKS
    assert not any(function is cn_rules.check_br_co_16 for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)
    credit_note_ids = get_ruleset(CN_RULESET).implementation_ids
    assert credit_note_ids == cn_rules.IMPLEMENTATION_IDS and len(credit_note_ids) == 30
    assert not any(i.endswith((".BR-CO-16", ".BR-CO-10")) for i in credit_note_ids)
    assert not any(i.endswith((".BR-CO-16", ".BR-CO-10")) for i in IMPLEMENTATION_BINDINGS if i.startswith("EN16931-CN."))
    assert "BR-CO-16" not in {rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS}
    # Appelée directement sur un avoir cohérent : rien à dire ; sur un avoir incohérent : aucun
    # texte disponible (jamais une violation publiée pour un avoir).
    assert cn_rules.check_br_co_16(_credit_note()) == []
    incoherent = _credit_note()
    incoherent.monetary_total.payable_amount = _amount("999.00")
    with pytest.raises(mt.TemplateRenderError):
        cn_rules.check_br_co_16(incoherent)
    with pytest.raises(KeyError):
        cn_rules.evaluation_scope("EN16931-CN.BR-CO-16", _credit_note())


def test_a_credit_note_with_an_incoherent_amount_due_is_still_accepted(tmp_path):
    """Par le vrai pipeline : un avoir dont le montant à payer ne correspond pas
    au total TTC ne reçoit aucune violation BR-CO-16 (règle hors de sa composition)."""
    text = (CN_FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    start = text.index("<cbc:PayableAmount")
    end = text.index("</cbc:PayableAmount>")
    opening = text[start:text.index(">", start) + 1]
    path = tmp_path / "avoir_montant_a_payer_incoherent.xml"
    path.write_text(text[:start] + opening + "999.00" + text[end:], encoding="utf-8", newline="\n")
    assert parse_ubl_creditnote(str(path)).monetary_total.payable_amount.raw_text == "999.00"
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.trace.ruleset_used == (CN_RULESET,)
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS


# ============================================================
# Pipeline réel
# ============================================================

def test_invoice_rules_run_after_the_xsd_and_the_invoice_parser(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    result = _run("inv_en16931_valide.xml", tmp_path)
    trace = result.trace
    steps = [s for s in spies.order if not s.startswith("rule:")]
    assert steps == ["xsd", "en16931_invoice_parser", "resolve_rulesets", "dispatch_rules"]
    assert [s[5:] for s in spies.order if s.startswith("rule:")] == list(LOT_IMPLEMENTATION_IDS)
    assert trace.executed_steps == [
        validator.STEP_CHECK_FILE, validator.STEP_DETECTION, validator.STEP_INVENTORY,
        validator.STEP_SCHEMA_RESOLUTION, validator.STEP_XSD, validator.STEP_PARSER_RESOLUTION,
        validator.STEP_PARSE, validator.STEP_RULESET_RESOLUTION, validator.STEP_DISPATCH,
        validator.STEP_REPORT,
    ]
    assert trace.model_type == "UblInvoice" and trace.parser_used == "ubl_invoice_en16931"


def test_valid_invoice_statuses_are_scoped_to_the_executed_rules(tmp_path):
    result = _run("inv_en16931_valide.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES
    assert trace.compliance_status is ComplianceStatus.COMPLIANT
    assert trace.xsd_status is XsdStatus.PASSED and trace.technical_failure is None
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250)
    assert report["erreurs"] == [] and report["nb_erreurs"] == 0
    # Support partiel publié : jamais SUPPORTED, jamais FULL_PIPELINE.
    assert report["profile_status"] == "PARTIALLY_SUPPORTED"
    assert report["max_validation_level"] == "SEMANTIC_RULES" and report["validation_level"] == "SEMANTIC_RULES"
    assert report["profile_id"] == PROFILE_ID and report["document_type"] == "Invoice"
    assert report["facture_id"] == "FA-2026-0042"
    assert trace.ruleset_used == (RULESET,) and report["ruleset_used"] == [RULESET]
    assert trace.rule_result.executed_rulesets == (RULESET,)
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert report["sources_validation"] == {
        "xsd": "UBL-Invoice-2.1.xsd", "regles_metier": "Rulesets exécutés : " + RULESET}
    text = json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
    assert "Schematron" not in text and "AIFE" not in text and BASELINE not in text and CN_RULESET not in text


@pytest.mark.parametrize("name, expected", FIXTURE_VIOLATIONS, ids=[row[0] for row in FIXTURE_VIOLATIONS])
def test_fixture_violations_through_the_real_pipeline(tmp_path, name, expected):
    result = _run(name, tmp_path)
    trace, report = result.trace, result.report
    assert trace.xsd_status is XsdStatus.PASSED and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert _rules(report) == expected
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert report["ruleset_used"] == [RULESET]
    assert report["compliance_status"] == ("NON_COMPLIANT" if expected else "COMPLIANT")
    assert (report["statut"], report["code_statut"]) == (("REJETEE", 251) if expected else ("ACCEPTEE", 250))
    assert report["nb_erreurs"] == len(expected)
    assert report["processing_status"] == "COMPLETED" and report["validation_level"] == "SEMANTIC_RULES"
    for entry in report["erreurs"]:
        rule_id = entry["regle"]
        assert entry["niveau"] == "REGLE METIER" and entry["code"] == "REJ_SEMAN"
        assert entry["recommandation"].startswith(RECOMMENDATION_VERBS), entry["recommandation"]
        # Détails techniques complets, publiés à part.
        assert (entry["champ_bt"], entry["nom_champ"], entry["balise_xml"]) == RULE_DETAILS[rule_id]
        assert entry["balise_xml"].startswith("/ubl:Invoice")
        anchor = RULE_LINE_ANCHOR[rule_id]
        assert entry["ligne"] == (None if anchor is None else _line_of(name, *anchor)), rule_id
        # Valeur publiée : aucune pour une donnée absente ou vide ; le montant déclaré pour un calcul.
        assert entry["valeur_recue"] == RECEIVED_VALUES.get((name, rule_id)), rule_id
        assert entry["colonne"] is None
        # La règle, le champ et l'emplacement XML ne sont jamais dans les phrases.
        for text in (entry["message"], entry["recommandation"]):
            assert rule_id not in text and entry["champ_bt"] not in text
            assert "cac:" not in text and "cbc:" not in text and "/ubl:" not in text and "/cn:" not in text
            assert "avoir" not in text and "AIFE" not in text
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}      # JSON écrit = rapport


@pytest.mark.parametrize("rule_id", tuple(RULE_FIXTURE))
def test_each_rule_is_violated_alone_by_its_fixture(tmp_path, rule_id):
    report = _run(RULE_FIXTURE[rule_id], tmp_path).report
    (entry,) = report["erreurs"]
    assert entry["regle"] == rule_id and report["code_statut"] == 251
    assert report["portee_validation"]["violations"] == 1


def test_every_rule_has_a_fixture_where_it_is_violated():
    # Toutes les règles livrées ont une fixture où elles sont seules en violation, sauf les trois
    # règles de présence d'un total : leur fixture viole aussi les calculs qui utilisent ce total.
    assert set(RULE_FIXTURE) | set(ABSENT_TOTAL_FIXTURE) == set(LOT_RULE_IDS)
    assert not set(RULE_FIXTURE) & set(ABSENT_TOTAL_FIXTURE)
    assert set(ABSENT_TOTAL_FIXTURE) == {"BR-12", "BR-13", "BR-14"}
    table = dict(FIXTURE_VIOLATIONS)
    for rule_id, name in RULE_FIXTURE.items():
        assert table[name] == [rule_id]
    for rule_id, (name, calculations) in ABSENT_TOTAL_FIXTURE.items():
        assert table[name] == [rule_id] + calculations


@pytest.mark.parametrize("rule_id", tuple(ABSENT_TOTAL_FIXTURE))
def test_an_absent_total_is_reported_by_its_rule_and_by_the_calculations_that_need_it(tmp_path, rule_id):
    """Un total absent : la règle de présence le signale ; l'égalité officielle de
    chaque calcul qui l'utilise est fausse elle aussi, et son message dit que la
    donnée manque (aucun montant calculé n'est inventé). Les autres règles ne
    sont pas touchées."""
    name, calculations = ABSENT_TOTAL_FIXTURE[rule_id]
    report = _run(name, tmp_path).report
    assert _rules(report) == [rule_id] + calculations
    presence, *others = report["erreurs"]
    assert presence["message"].endswith(("est absent.", "est absente.")) and presence["valeur_recue"] is None
    for entry in others:
        assert "ne peut pas être vérifié" in entry["message"] and "absent" in entry["message"]
        assert entry.get("valeur_attendue") is None
    scope = report["portee_validation"]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, N_RULES, 0)
    assert scope["regles_en_violation"] == scope["violations"] == 1 + len(calculations)


def test_multiple_violations_one_message_per_anomaly_in_execution_order(tmp_path):
    report = _run("inv_r16_lot1_erreurs_multiples.xml", tmp_path).report
    assert _rules(report) == ["BR-04", "BR-05", "BR-07", "BR-08", "BR-11"]
    texts = [(e["regle"], e["message"]) for e in report["erreurs"]]
    assert len(texts) == len(set(texts)) == 5                      # aucun doublon
    assert len({e["message"] for e in report["erreurs"]}) == 5
    lines = {e["regle"]: e["ligne"] for e in report["erreurs"]}
    # Élément d'en-tête absent : aucune ligne inventée ; parties : ligne réellement lue.
    assert lines["BR-04"] is None and lines["BR-05"] is None
    assert lines["BR-08"] < lines["BR-07"] < lines["BR-11"]
    # Adresse du vendeur absente : BR-09 n'a pas de contexte, elle n'émet rien.
    assert "BR-09" not in _rules(report)


def test_no_rule_after_an_xsd_failure(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    for name in ("inv_en16931_erreur_xsd_balise_manquante.xml", "inv_en16931_erreurs_xsd_multiples.xml"):
        result = _run(name, tmp_path)
        assert result.trace.xsd_status is XsdStatus.FAILED
        assert result.report["ruleset_used"] == [] and result.trace.rule_result is None
        assert all(e["niveau"] != "REGLE METIER" for e in result.report["erreurs"])
    assert spies.count("en16931_invoice_parser") == 0 and spies.count("dispatch_rules") == 0
    assert spies.called() == ()


def test_declared_version_2_0_never_runs_the_ruleset(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    result = _run("inv_en16931_ubl_2_0.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.xsd_status is XsdStatus.PASSED and trace.model_type == "UblInvoice"
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert trace.ruleset_resolution.reason is ResolutionReason.RULESET_INCOMPATIBLE
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.validation_level is ValidationLevel.PARSED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert report["ruleset_used"] == [] and report["code_statut"] == 251
    (entry,) = report["erreurs"]
    assert entry["code"] == "RULESET_INCOMPATIBLE" and entry["niveau"] != "REGLE METIER"
    assert "version UBL 2.0" in entry["message"] and "n'a donc pas été évaluée" in entry["message"]
    # La même facture sans déclaration de version exécute les règles.
    assert _run("inv_en16931_valide.xml", tmp_path / "sans").report["ruleset_used"] == [RULESET]


def test_unrecognised_or_refused_invoice_never_runs_a_rule(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    for name in ("inv_marqueur_absent.xml", "inv_marqueur_peppol.xml", "inv_en16931_ubl_2_2.xml",
                 "inv_en16931_ubl_vide.xml", "inv_xml_malforme.xml"):
        report = _run(name, tmp_path / name).report
        assert report["ruleset_used"] == [] and report["compliance_status"] == "NOT_EVALUATED", name
    assert spies.count("dispatch_rules") == 0 and spies.called() == ()


# ============================================================
# Portée partielle publiée (clé additive `portee_validation`)
# ============================================================

N_RULES = len(LOT_RULE_IDS)


def test_partial_scope_notice_on_a_document_without_violation(tmp_path):
    report = _run("inv_en16931_valide.xml", tmp_path).report
    scope = report["portee_validation"]
    assert scope == {
        "couverture": "PARTIELLE", "referentiel": "EN 16931",
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge "
                    "(16 règle(s) évaluée(s)). La conformité complète à EN 16931 n'a pas été établie."),
        "regles_appelees": N_RULES, "regles_applicables": N_RULES, "regles_evaluees": N_RULES,
        "regles_non_evaluees": 0, "regles_en_violation": 0, "violations": 0, "detail_non_evaluees": [],
    }
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["portee_validation"] == scope


def test_partial_scope_notice_with_violations(tmp_path):
    report = _run("inv_r16_lot1_erreurs_multiples.xml", tmp_path).report
    scope = report["portee_validation"]
    assert report["code_statut"] == 251 and report["compliance_status"] == "NON_COMPLIANT"
    assert scope["mention"] == (
        "5 violation(s) détectée(s) sur les 14 règle(s) évaluée(s) du périmètre actuellement pris en charge. "
        "Ce périmètre est partiel : l'absence d'autre anomalie au regard de EN 16931 n'est pas établie.")
    assert (scope["violations"], scope["regles_en_violation"]) == (5, 5)
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, 14, 14)
    # BR-08 violée (adresse du vendeur absente) → BR-09 non applicable ; BR-05 violée (devise du
    # document absente) → BR-CO-15, qui porte sur cette devise, n'a pas de contexte.
    assert scope["detail_non_evaluees"] == [
        {"regle": "BR-09", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
         "explication": "l'élément concerné par la règle est absent du document"},
        {"regle": "BR-CO-15", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
         "explication": "l'élément concerné par la règle est absent du document"}]


def test_partial_scope_counts_not_applicable_and_not_evaluable_rules_separately(tmp_path):
    # Adresse de l'acheteur absente : BR-10 violée, BR-11 sans contexte.
    buyer = _run("inv_r16_br10_adresse_acheteur_absente.xml", tmp_path / "b")
    assert buyer.report["portee_validation"]["detail_non_evaluees"] == [{
        "regle": "BR-11", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
        "explication": "l'élément concerné par la règle est absent du document"}]
    assert buyer.trace.rule_scope.not_applicable == (("BR-11", "CONTEXTE_ABSENT"),)
    # Deux noms légaux du vendeur : BR-06 non évaluable, aucune violation, jamais comptée évaluée.
    result = _run("inv_r16_br06_deux_noms_legaux.xml", tmp_path / "n")
    scope = result.report["portee_validation"]
    assert _rules(result.report) == [] and result.report["code_statut"] == 250
    assert scope["detail_non_evaluees"] == [{
        "regle": "BR-06", "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES",
        "explication": "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être "
                       "évaluée sans ambiguïté"}]
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, N_RULES, 15)
    assert scope["regles_non_evaluees"] == 1 and "(15 règle(s) évaluée(s))" in scope["mention"]
    assert result.trace.rule_scope.not_evaluable == (("BR-06", "VALEURS_MULTIPLES"),)
    assert "BR-06" in result.trace.rule_scope.called and "BR-06" not in result.trace.rule_scope.evaluated


def test_partial_scope_notice_never_reports_evaluated_rules_when_none_ran(monkeypatch, tmp_path):
    zero = {"regles_appelees": 0, "regles_applicables": 0, "regles_evaluees": 0,
            "regles_non_evaluees": 0, "regles_en_violation": 0, "violations": 0}

    def counts(scope):
        return {key: scope[key] for key in zero}

    xsd = _run("inv_en16931_erreur_xsd_balise_manquante.xml", tmp_path / "x").report["portee_validation"]
    assert counts(xsd) == zero
    assert xsd["mention"] == ("Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. "
                              "La conformité à EN 16931 n'a pas été établie.")
    v20 = _run("inv_en16931_ubl_2_0.xml", tmp_path / "v").report
    assert counts(v20["portee_validation"]) == zero and v20["compliance_status"] == "NOT_EVALUATED"
    assert v20["portee_validation"]["mention"] == (
        "Aucune règle métier n'a été évaluée pour ce document. La conformité à EN 16931 n'a pas été établie.")
    refused = _run("inv_en16931_ubl_espaces_2_1.xml", tmp_path / "r").report["portee_validation"]
    assert counts(refused) == zero and "Aucune règle métier" in refused["mention"]

    def boom(model):
        raise RuntimeError("x")

    bindings = dict(IMPLEMENTATION_BINDINGS)
    bindings["EN16931-INV.BR-10"] = boom
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    failed = _run("inv_r16_br04_type_absent.xml", tmp_path / "t").report
    assert failed["processing_status"] == "TECHNICAL_FAILURE" and failed["compliance_status"] == "NOT_EVALUATED"
    assert counts(failed["portee_validation"]) == zero and "succès" not in failed["portee_validation"]["mention"]


def test_partial_scope_mentions_never_name_a_credit_note(tmp_path):
    for name in ("inv_en16931_valide.xml", "inv_r16_lot1_erreurs_multiples.xml", "inv_r16_br06_deux_noms_legaux.xml",
                 "inv_en16931_erreurs_xsd_multiples.xml", "inv_en16931_ubl_2_0.xml"):
        scope = _run(name, tmp_path / name).report["portee_validation"]
        text = json.dumps(scope, ensure_ascii=False)
        assert "avoir" not in text.lower() and "EN 16931" in scope["mention"], name


def test_partial_scope_notice_is_absent_outside_the_partial_profiles(tmp_path):
    unknown = _run("inv_marqueur_absent.xml", tmp_path / "u").report
    assert "portee_validation" not in unknown
    legacy = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "l"))
    assert "portee_validation" not in legacy and legacy["code_statut"] == 250
    aife = validate_document(str(AIFE_INVOICE), output_dir=str(tmp_path / "a"),
                             service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert "portee_validation" not in aife.report and aife.trace.rule_scope is None


def test_summarize_rule_scope_covers_the_invoice_composition():
    model = _invoice(invoice_type_code=None)
    result = dispatch_rules(model, _resolution(RULESET))
    summary = summarize_rule_scope(model, result)
    assert summary.called == LOT_RULE_IDS and summary.evaluated == LOT_RULE_IDS
    assert summary.violated == ("BR-04",) and summary.violation_count == 1
    assert summary.not_applicable == () and summary.not_evaluable == ()
    # Bundle historique : aucun résumé (rapport AIFE inchangé).
    aife = parse_ubl(str(AIFE_INVOICE))
    assert summarize_rule_scope(aife, dispatch_rules(aife, _resolution(BASELINE))) is None
    # Avoir : le résumé reste celui de sa propre composition.
    credit_note = _credit_note()
    cn_summary = summarize_rule_scope(credit_note, dispatch_rules(credit_note, _resolution(CN_RULESET)))
    assert cn_summary.called == tuple(rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS)


# ============================================================
# Dispatcher et défaillances techniques
# ============================================================

def test_dispatch_executes_the_lot_once_in_order():
    result = dispatch_rules(_invoice(), _resolution(RULESET))
    assert result.errors == ()
    assert result.executed_rulesets == (RULESET,)
    assert result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS


def test_technical_failure_in_a_rule_is_never_a_business_violation(monkeypatch, tmp_path):
    def boom(model):
        raise RuntimeError("detail interne /chemin/secret")

    bindings = dict(IMPLEMENTATION_BINDINGS)
    bindings["EN16931-INV.BR-06"] = boom
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    result = _run("inv_r16_br04_type_absent.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.PARSED
    # Conservation atomique : le ruleset inachevé n'est pas publié, la violation
    # BR-04 déjà calculée n'est pas présentée comme un résultat.
    assert report["ruleset_used"] == [] and trace.ruleset_used == ()
    assert [e["code"] for e in report["erreurs"]] == ["TECHNICAL_FAILURE"]
    assert all(e["niveau"] != "REGLE METIER" for e in report["erreurs"])
    assert "BR-04" not in _rules(report) and report["code_statut"] == 251
    assert "secret" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)


def test_undetermined_precondition_through_the_pipeline_is_a_technical_failure(monkeypatch, tmp_path):
    def parser_without_presence(filepath):
        model = parse_ubl_invoice(filepath)
        model.buyer.postal_address_present = None
        return model

    monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice_en16931", parser_without_presence)
    result = _run("inv_en16931_valide.xml", tmp_path)
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert result.trace.technical_failure is not None
    assert result.report["ruleset_used"] == []
    assert all(e["niveau"] != "REGLE METIER" for e in result.report["erreurs"])
    with pytest.raises(DispatchError) as raised:
        dispatch_rules(_invoice(buyer=_party(postal_address_present=None)), _resolution(RULESET))
    assert raised.value.implementation_id == "EN16931-INV.BR-10"
    assert raised.value.partial.executed_rulesets == () and raised.value.partial.errors == ()


# ============================================================
# Isolation : facture EN 16931 / avoir / service historique AIFE BASE
# ============================================================

def test_an_invoice_never_runs_a_credit_note_rule_nor_an_aife_rule(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    for name in ("inv_en16931_valide.xml", "inv_r16_lot1_erreurs_multiples.xml",
                 "inv_en16931_multi_taux_remises_devises.xml"):
        result = _run(name, tmp_path / name)
        assert result.trace.ruleset_used == (RULESET,)
        assert BASELINE not in json.dumps(result.report, ensure_ascii=False)
    assert spies.called() == LOT_IMPLEMENTATION_IDS
    assert all(spies.rule_calls[i] == 3 for i in LOT_IMPLEMENTATION_IDS)
    assert all(spies.rule_calls[i] == 0 for i in cn_rules.IMPLEMENTATION_IDS)            # aucune « EN16931-CN. »
    assert all(spies.rule_calls[i] == 0 for i in get_ruleset(BASELINE).implementation_ids)
    assert spies.count("creditnote_parser") == 0 and spies.count("aife_invoice_parser") == 0


def test_a_credit_note_never_runs_an_invoice_rule(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    for name in ("cn_en16931_valide.xml", "cn_r14_erreurs_metier_multiples.xml", "cn_r14_adresse_acheteur_sans_pays.xml"):
        result = validate_document(str(CN_FIX / name), output_dir=str(tmp_path / name))
        assert result.trace.ruleset_used == (CN_RULESET,)
        assert not set(INVOICE_ONLY_RULES) & set(_rules(result.report))   # ni BR-11 ni BR-CO-16 pour l'avoir
    assert spies.called() == cn_rules.IMPLEMENTATION_IDS
    assert all(spies.rule_calls[i] == 0 for i in LOT_IMPLEMENTATION_IDS)                 # aucune « EN16931-INV. »
    assert spies.count("en16931_invoice_parser") == 0
    # Avoir dont l'adresse de l'acheteur n'a pas de pays : toujours sans violation pour l'avoir.
    report = validate_document(str(CN_FIX / "cn_r14_adresse_acheteur_sans_pays.xml"), output_dir=str(tmp_path / "x")).report
    assert report["erreurs"] == [] and report["code_statut"] == 250


def test_the_legacy_aife_service_never_runs_an_invoice_en16931_rule(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    # Façade historique sur la facture AIFE du projet : 19 règles historiques, rien d'autre.
    report = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert report["code_statut"] == 250 and report["ruleset_used"] == [BASELINE] and report["profil"] == "BASE"
    assert spies.called() == get_ruleset(BASELINE).implementation_ids
    # Façade historique sur une facture EN 16931 : contrôlée selon AIFE BASE (schéma F1 BASE), jamais par
    # les règles EN 16931, quel que soit son résultat.
    for name in ("inv_en16931_valide.xml", "inv_r16_lot1_erreurs_multiples.xml"):
        legacy = validate_invoice(str(FIX / name), output_dir=str(tmp_path / name))
        assert legacy["profil"] == "BASE" and RULESET not in legacy.get("ruleset_used", [])
        assert "portee_validation" not in legacy
    explicit = validate_document(str(FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path / "cible"),
                                 service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert explicit.trace.ruleset_used in ((), (BASELINE,))
    assert all(spies.rule_calls[i] == 0 for i in LOT_IMPLEMENTATION_IDS)                 # aucune « EN16931-INV. »
    assert all(spies.rule_calls[i] == 0 for i in cn_rules.IMPLEMENTATION_IDS)
    assert spies.count("en16931_invoice_parser") == 0


def test_dispatcher_guards_refuse_any_cross_execution():
    invoice, credit_note, aife = _invoice(), _credit_note(), parse_ubl(str(AIFE_INVOICE))
    for model, ruleset in ((invoice, CN_RULESET), (invoice, BASELINE), (credit_note, RULESET), (aife, RULESET)):
        with pytest.raises(ValueError, match="MODEL_TYPE_INCOMPATIBLE"):
            dispatch_rules(model, _resolution(ruleset))


def test_common_rules_refuse_any_other_model():
    aife = parse_ubl(str(AIFE_INVOICE))
    for rule_id in LOT_RULE_IDS:
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):   # code d'origine, conservé
            CHECKS[rule_id](aife)
        with pytest.raises(TypeError):
            CHECKS[rule_id](None)


def test_credit_note_only_rules_refuse_an_invoice():
    """Les règles de l'avoir hors du lot de la facture n'acceptent que l'avoir :
    même appelées directement, elles ne s'exécutent pas sur une facture."""
    invoice = parse_ubl_invoice(str(FIX / "inv_en16931_multi_taux_remises_devises.xml"))
    outside = [rule_id for rule_id in CN_CHECKS if rule_id not in LOT_RULE_IDS]
    assert len(outside) == 17 and set(CREDIT_NOTE_ONLY_RULES) <= set(outside)
    for rule_id in outside:
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):
            CN_CHECKS[rule_id](invoice)


def test_rules_outside_the_closed_list_never_fire_on_an_invoice(monkeypatch, tmp_path):
    """Facture qui, pour un avoir, violerait BR-29, BR-53, UBL-SR-44, UBL-SR-47,
    BR-CL-16 et BR-CL-18 : ces règles ne sont pas dans la liste fermée de la
    facture, aucune n'est exécutée."""
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")

    def once(source, old, new):
        assert source.count(old) == 1, old
        return source.replace(old, new)

    text = once(text, "  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>\n",
                "  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>\n"
                "  <cbc:TaxCurrencyCode>USD</cbc:TaxCurrencyCode>\n")                         # BR-53
    text = once(text, "  <cbc:BuyerReference>SERVICE-ACHATS-01</cbc:BuyerReference>\n",
                "  <cbc:BuyerReference>SERVICE-ACHATS-01</cbc:BuyerReference>\n"
                "  <cac:InvoicePeriod>\n    <cbc:StartDate>2026-03-10</cbc:StartDate>\n"
                "    <cbc:EndDate>2026-03-01</cbc:EndDate>\n  </cac:InvoicePeriod>\n")       # BR-29
    text = once(text, "  <cac:TaxTotal>\n",
                "  <cac:PaymentMeans>\n    <cbc:PaymentMeansCode>30</cbc:PaymentMeansCode>\n"
                "    <cbc:PaymentID>REF-A</cbc:PaymentID>\n  </cac:PaymentMeans>\n"
                "  <cac:PaymentMeans>\n    <cbc:PaymentMeansCode>999</cbc:PaymentMeansCode>\n"
                "    <cbc:PaymentID>REF-B</cbc:PaymentID>\n  </cac:PaymentMeans>\n"
                "  <cac:TaxTotal>\n")                                                         # UBL-SR-44/47, BR-CL-16
    text = once(text, "      <cac:ClassifiedTaxCategory>\n        <cbc:ID>S</cbc:ID>\n",
                "      <cac:ClassifiedTaxCategory>\n        <cbc:ID>X</cbc:ID>\n")           # BR-CL-18
    path = tmp_path / "facture_hors_liste_fermee.xml"
    path.write_text(text, encoding="utf-8", newline="\n")

    # Le document porte bien les données que ces règles examineraient.
    model = parse_ubl_invoice(str(path))
    assert model.tax_currency_code == "USD" and model.period.end_date < model.period.start_date
    assert model.all_payment_means_codes == ["30", "999"] and model.all_payment_ids == ["REF-A", "REF-B"]
    assert [c.code for c in model.classified_tax_category_codes] == ["X"]

    spies = RuleSpies(monkeypatch)
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    report = result.report
    assert result.trace.xsd_status is XsdStatus.PASSED and report["ruleset_used"] == [RULESET]
    assert report["erreurs"] == [] and report["code_statut"] == 250
    assert spies.called() == LOT_IMPLEMENTATION_IDS
    assert result.trace.rule_scope.called == LOT_RULE_IDS


def test_br_11_is_not_delivered_for_the_credit_note():
    """BR-11 est écrite pour les deux types de document, mais son texte n'existe
    que dans le registre de la facture : sur un avoir, elle ne peut publier
    aucune violation (elle n'est liée à aucun ruleset de l'avoir)."""
    assert cn_rules.check_br_11(_credit_note()) == []                # avoir conforme : rien à dire
    without_country = parse_ubl_creditnote(str(CN_FIX / "cn_r14_adresse_acheteur_sans_pays.xml"))
    with pytest.raises(mt.TemplateRenderError):
        cn_rules.check_br_11(without_country)
    assert not any(function is cn_rules.check_br_11 for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)


def test_aife_19_rules_are_untouched(tmp_path):
    assert tuple(IMPLEMENTATION_BINDINGS)[:19] == get_ruleset(BASELINE).implementation_ids
    for implementation_id in get_ruleset(BASELINE).implementation_ids:
        assert IMPLEMENTATION_BINDINGS[implementation_id].__module__ == business_rules.__name__
    assert tuple(IMPLEMENTATION_BINDINGS)[19:] == cn_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS


def test_composition_module_holds_no_rule_and_reads_only_the_model():
    source = Path(inv_rules.__file__).read_text(encoding="utf-8")
    for forbidden in ("lxml", "etree", "open(", "xpath(", "requests", "urllib", "importlib", "eval(", "exec(",
                      "def check_"):
        assert forbidden not in source, forbidden
    common = Path(cn_rules.__file__).read_text(encoding="utf-8")
    for forbidden in ("lxml", "etree", "open(", "xpath(", "requests", "urllib", "importlib", "eval(", "exec("):
        assert forbidden not in common, forbidden


# ============================================================
# Catalogue des fixtures
# ============================================================

def test_catalogue_expectations_match_the_engine(tmp_path):
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["fixture"]: row for row in csv.DictReader(stream)}
    rule_fixtures = sorted(path.name for path in FIX.glob("inv_r16_*.xml"))
    lot2_fixtures = [name for name in rule_fixtures
                     if name.startswith(("inv_r16_br12_", "inv_r16_br13_", "inv_r16_br14_", "inv_r16_brco", "inv_r16_lot2_"))]
    assert (len(rule_fixtures), len(lot2_fixtures)) == (43, 28) and set(rule_fixtures) <= set(rows)
    # Chaque fixture de règle est aussi dans la table de ce fichier, avec le même attendu.
    table = dict(FIXTURE_VIOLATIONS)
    assert set(rule_fixtures) <= set(table)
    for name in rule_fixtures:
        row = rows[name]
        expected = list(filter(None, row["regles_violees"].split(" ")))
        assert expected == table[name], name
        assert row["profil_vise"] == PROFILE_ID and "regles executees (EN16931_CORE_INVOICE)" in row["resultat_attendu"]
        assert _rules(_run(name, tmp_path / name).report) == expected, name
    # Les règles du lot sont toutes couvertes par au moins une fixture de violation.
    assert {rule for name in rule_fixtures for rule in table[name]} == set(LOT_RULE_IDS)
    # En-tête XML de chaque fixture : commentaire sans « -- », fichier UTF-8 sans BOM. Les fins de
    # ligne dépendent du checkout (LF, ou CRLF avec core.autocrlf) : elles sont normalisées avant
    # le contrôle, qui ne refuse qu'un retour chariot isolé.
    for name in rule_fixtures:
        data = (FIX / name).read_bytes()
        assert not data.startswith(b"\xef\xbb\xbf"), name
        normalized = data.replace(b"\r\n", b"\n")
        assert b"\r" not in normalized, name
        comment = normalized.decode("utf-8").split("\n")[1]
        lot = "2" if name in lot2_fixtures else "1"
        assert comment.startswith(f"<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-a lot {lot} - "), name
        assert comment.endswith(" -->") and "--" not in comment[4:-3], name
