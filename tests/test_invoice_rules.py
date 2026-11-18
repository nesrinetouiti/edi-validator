# -*- coding: utf-8 -*-
"""R16-a, lot 1 — règles EN 16931 de la facture UBL (ruleset EN16931_CORE_INVOICE) :
BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10 et BR-11.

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
from pathlib import Path

import pytest

from messages import message_templates as mt
from models.credit_note import CreditNote, CreditNoteParty
from models.ubl_invoice import UblInvoice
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

# Liste fermée du lot 1, dans l'ordre d'exécution.
LOT_RULE_IDS = ("BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11")
LOT_IMPLEMENTATION_IDS = tuple("EN16931-INV." + rule_id for rule_id in LOT_RULE_IDS)
# coverage_id de la liste fermée de la facture (LISTE_FERMEE_LOT_R16.csv), recopiés ici
# pour que le test ne dépende pas d'un fichier documentaire non versionné.
LOT_COVERAGE = {
    "BR-02": "COV-INV-02", "BR-04": "COV-INV-03", "BR-05": "COV-INV-04", "BR-06": "COV-INV-05",
    "BR-07": "COV-INV-06", "BR-08": "COV-INV-05", "BR-09": "COV-INV-05", "BR-10": "COV-INV-06",
    "BR-11": "COV-INV-06",
}
DELIVERED_COVERAGES = ["COV-INV-02", "COV-INV-03", "COV-INV-04", "COV-INV-05", "COV-INV-06"]
# Règles livrées pour l'avoir mais hors de la liste fermée de la facture : jamais exécutées sur une facture.
CREDIT_NOTE_ONLY_RULES = ("BR-29", "BR-53", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18", "BR-E-01")
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in inv_rules.IMPLEMENTATIONS}
CN_CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cn_rules.IMPLEMENTATIONS}
RECOMMENDATION_VERBS = ("Indiquez ", "Ajoutez ", "Renseignez ")

SELLER = "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party"
BUYER = "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party"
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
}
# règle -> élément dont la ligne XML est publiée (None : élément absent, aucune ligne inventée),
# et rang de cet élément dans le document (1 = vendeur, 2 = acheteur).
RULE_LINE_ANCHOR = {
    "BR-02": ("<cbc:ID>", 1), "BR-04": None, "BR-05": None,
    "BR-06": ("<cac:Party>", 1), "BR-07": ("<cac:Party>", 2),
    "BR-08": ("<cac:Party>", 1), "BR-09": ("<cac:PostalAddress>", 1),
    "BR-10": ("<cac:Party>", 2), "BR-11": ("<cac:PostalAddress>", None),     # dernière adresse : celle de l'acheteur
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
]
# Une fixture de violation par règle du lot.
RULE_FIXTURE = {
    "BR-02": "inv_r16_br02_numero_vide.xml", "BR-04": "inv_r16_br04_type_absent.xml",
    "BR-05": "inv_r16_br05_devise_absente.xml", "BR-06": "inv_r16_br06_nom_vendeur_absent.xml",
    "BR-07": "inv_r16_br07_nom_acheteur_vide.xml", "BR-08": "inv_r16_br08_adresse_vendeur_absente.xml",
    "BR-09": "inv_r16_br09_pays_vendeur_absent.xml", "BR-10": "inv_r16_br10_adresse_acheteur_absente.xml",
    "BR-11": "inv_r16_br11_pays_acheteur_absent.xml",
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
    assert len(LOT_RULE_IDS) == len(set(LOT_RULE_IDS)) == len(LOT_COVERAGE) == 9
    # Aucune règle hors lot : ni règle de l'avoir hors liste fermée, ni BR-01 / BR-03 (détection, XSD).
    assert not set(CREDIT_NOTE_ONLY_RULES) & set(LOT_RULE_IDS)
    assert not {"BR-01", "BR-03"} & set(LOT_RULE_IDS)
    assert set(LOT_RULE_IDS) - set(CN_CHECKS) == {"BR-11"}


def test_common_rules_are_the_same_functions_as_the_credit_note_ones():
    for rule_id in LOT_RULE_IDS:
        if rule_id != "BR-11":
            assert CHECKS[rule_id] is CN_CHECKS[rule_id], rule_id
    # BR-11 : écrite une fois dans le module commun, livrée pour la facture seulement.
    assert CHECKS["BR-11"] is cn_rules.check_br_11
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
        "en16931.BR-08", "en16931.BR-09", "en16931.BR-10", "en16931.BR-11")
    assert {template_id.split(".")[1] for template_id in mt.EN16931_INVOICE_REGISTRY.template_ids()} == set(LOT_RULE_IDS)
    assert len(mt.EN16931_INVOICE_TEMPLATES) == 9
    for template in mt.EN16931_INVOICE_TEMPLATES:
        assert template.message_type == "BUSINESS" and template.recommendation_pattern
        assert not template.optional_placeholders
        assert template.required_placeholders <= {"document", "de_document"}
    # Règles communes : la définition du template de l'avoir, à l'identique (même texte, mêmes placeholders).
    for template_id in ("en16931.BR-02", "en16931.BR-04", "en16931.BR-06", "en16931.BR-07", "en16931.BR-08",
                        "en16931.BR-09", "en16931.BR-10"):
        assert mt.EN16931_INVOICE_REGISTRY.get_template(template_id) == mt.EN16931_REGISTRY.get_template(template_id)
    # Le registre de l'avoir ne reçoit rien : ni BR-11, ni la formulation accordée au féminin.
    credit_note_ids = mt.EN16931_REGISTRY.template_ids()
    assert "en16931.BR-11" not in credit_note_ids and "en16931.BR-05.feminin" not in credit_note_ids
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
    for outside in ("en16931.BR-12", "en16931.BR-29", "en16931.BR-CL-18", "en16931.BR-01"):
        with pytest.raises(mt.TemplateRenderError):               # règle hors lot : aucun template
            mt.EN16931_INVOICE_REGISTRY.render(outside, values)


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
        assert entry["valeur_recue"] is None and entry["colonne"] is None
        # La règle, le champ et l'emplacement XML ne sont jamais dans les phrases.
        for text in (entry["message"], entry["recommandation"]):
            assert rule_id not in text and entry["champ_bt"] not in text
            assert "cac:" not in text and "cbc:" not in text and "/ubl:" not in text and "/cn:" not in text
            assert "avoir" not in text and "AIFE" not in text
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}      # JSON écrit = rapport


@pytest.mark.parametrize("rule_id", LOT_RULE_IDS)
def test_each_rule_is_violated_alone_by_its_fixture(tmp_path, rule_id):
    report = _run(RULE_FIXTURE[rule_id], tmp_path).report
    (entry,) = report["erreurs"]
    assert entry["regle"] == rule_id and report["code_statut"] == 251
    assert report["portee_validation"]["violations"] == 1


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
                    "(9 règle(s) évaluée(s)). La conformité complète à EN 16931 n'a pas été établie."),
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
        "5 violation(s) détectée(s) sur les 8 règle(s) évaluée(s) du périmètre actuellement pris en charge. "
        "Ce périmètre est partiel : l'absence d'autre anomalie au regard de EN 16931 n'est pas établie.")
    assert (scope["violations"], scope["regles_en_violation"]) == (5, 5)
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, 8, 8)
    # BR-08 violée (adresse du vendeur absente) → BR-09 non applicable.
    assert scope["detail_non_evaluees"] == [{
        "regle": "BR-09", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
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
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, N_RULES, 8)
    assert scope["regles_non_evaluees"] == 1 and "(8 règle(s) évaluée(s))" in scope["mention"]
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
        assert "BR-11" not in _rules(result.report)                 # BR-11 n'est pas livrée pour l'avoir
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
    assert len(outside) == 22 and set(CREDIT_NOTE_ONLY_RULES) <= set(outside)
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
    assert len(rule_fixtures) == 15 and set(rule_fixtures) <= set(rows)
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
    # En-tête XML de chaque fixture : commentaire sans « -- », fichier UTF-8 en fins de ligne LF.
    for name in rule_fixtures:
        data = (FIX / name).read_bytes()
        assert b"\r" not in data and not data.startswith(b"\xef\xbb\xbf"), name
        comment = data.decode("utf-8").split("\n")[1]
        assert comment.startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-a lot 1 - ")
        assert comment.endswith(" -->") and "--" not in comment[4:-3], name
