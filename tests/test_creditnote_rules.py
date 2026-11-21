# tests/test_creditnote_rules.py
# R14, lot 1 — règles EN 16931 de l'avoir UBL (ruleset EN16931_CORE_CREDITNOTE) :
# BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10.
#
# Couvre : chaque règle appelée directement (valide, violation, absent/vide,
# non applicable, précondition indéterminée), message et recommandation, modèle
# et parser (trois états de l'adresse postale), composition et traçabilité,
# exécution dans le vrai pipeline (ordre, déduplication, ruleset_used, rapport),
# isolement Invoice / CreditNote / AIFE, frontières BR-01 et BR-03, et le fait
# qu'une défaillance technique n'est jamais rendue comme une violation métier.

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import pytest

from messages import message_templates as mt
from models.credit_note import CreditNote, CreditNoteParty
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_parser import parse_ubl
from pipeline import validator
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, PARSER_ID_UBL_INVOICE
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
from profiles.resolution_context import ValidationTargetContext
from rules import business_rules, dispatcher
from rules.business_rules import RuleError
from rules.common import en16931_creditnote as cn_rules
from rules.dispatcher import IMPLEMENTATION_BINDINGS, DispatchError, dispatch_rules
from rules.ruleset_registry import get_ruleset, list_rulesets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
DATA_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
PROFILE_ID = "EN16931_CORE_UBL_CREDITNOTE"
RULESET = "EN16931_CORE_CREDITNOTE"
BASELINE = "AIFE_BASE_INVOICE_V3_19"

LOT1_RULE_IDS = ("BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10")
LOT2_RULE_IDS = ("BR-12", "BR-13", "BR-14", "BR-45", "BR-47", "BR-48")
# Toutes les règles livrées, dans l'ordre d'exécution (liste fermée, complétée à chaque lot).
LOT3_RULE_IDS = ("BR-21", "BR-22", "BR-24", "BR-25", "BR-26")
LOT4_RULE_IDS = ("BR-29", "BR-53", "BR-50", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18")
LOT5_RULE_IDS = ("BR-CO-13", "BR-CO-15", "BR-S-09", "BR-E-01")
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS + LOT5_RULE_IDS
LOT_IMPLEMENTATION_IDS = tuple("EN16931-CN." + rule_id for rule_id in LOT_RULE_IDS)
# coverage_id du référentiel V1.2.5 (MATRICE_Q9_FINALE.csv), recopiés ici pour
# que le test ne dépende pas d'un fichier documentaire non versionné.
LOT_COVERAGE = {
    "BR-02": "COV-CN-02", "BR-04": "COV-CN-03", "BR-05": "COV-CN-04", "BR-06": "COV-CN-05",
    "BR-07": "COV-CN-06", "BR-08": "COV-CN-05", "BR-09": "COV-CN-05", "BR-10": "COV-CN-06",
    "BR-12": "COV-CN-07", "BR-13": "COV-CN-07", "BR-14": "COV-CN-07",
    "BR-45": "COV-CN-15", "BR-47": "COV-CN-15", "BR-48": "COV-CN-15",
    "BR-21": "COV-CN-16", "BR-22": "COV-CN-16", "BR-24": "COV-CN-16", "BR-25": "COV-CN-16",
    "BR-26": "COV-CN-16",
    "BR-29": "COV-CN-24", "BR-53": "COV-CN-25", "BR-50": "COV-CN-23",
    # compléments syntaxiques (SYN-) et listes de codes (sans coverage_id) : hors compteur métier
    "UBL-SR-44": "SYN-CN-02", "UBL-SR-47": "SYN-CN-03", "BR-CL-16": None, "BR-CL-18": None,
    "BR-CO-13": "COV-CN-10", "BR-CO-15": "COV-CN-12", "BR-S-09": "COV-CN-14", "BR-E-01": "COV-CN-22",
}
DELIVERED_COVERAGES = [
    "COV-CN-02", "COV-CN-03", "COV-CN-04", "COV-CN-05", "COV-CN-06",   # lot 1
    "COV-CN-07", "COV-CN-15",                                          # lot 2
    "COV-CN-16",                                                       # lot 3
    "COV-CN-23", "COV-CN-24", "COV-CN-25",                             # lot 4
    "COV-CN-10", "COV-CN-12", "COV-CN-14", "COV-CN-22",                # lot 5
]
DELIVERED_COMPLEMENTS = ["SYN-CN-02", "SYN-CN-03"]                    # lot 4 : UBL-SR-44, UBL-SR-47
DELIVERED_CODE_LIST_RULES = ["BR-CL-16", "BR-CL-18"]                  # lot 4
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cn_rules.IMPLEMENTATIONS}
# Règles dont une violation publie la valeur lue dans le document.
RULES_WITH_RECEIVED_VALUE = {"BR-47", "BR-48", "BR-29", "BR-53", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18",
                             "BR-CO-13", "BR-CO-15", "BR-S-09", "BR-E-01"}
# Toute recommandation commence par un verbe d'action à l'impératif.
RECOMMENDATION_VERBS = ("Indiquez ", "Ajoutez ", "Renseignez ", "Attribuez ", "Corrigez ", "Conservez ",
                        "Harmonisez ", "Remplacez-le ", "Vérifiez ", "Complétez ", "Faites ", "Recalculez ",
                        "Regroupez ")

# fixture -> règles violées attendues (dans l'ordre d'exécution)
FIXTURE_VIOLATIONS = [
    ("cn_en16931_valide.xml", []),
    ("cn_en16931_valide_ubl_2_1.xml", []),
    ("cn_en16931_multi_taux_remises_devises.xml", []),
    ("cn_r14_adresse_acheteur_sans_pays.xml", []),
    ("cn_r14_br02_numero_espace_insecable.xml", []),
    ("cn_r14_br06_deux_entites_un_seul_nom.xml", []),
    ("cn_r14_br06_deux_noms_legaux.xml", []),
    ("cn_r14_br02_numero_espaces_xml.xml", ["BR-02"]),
    ("cn_r14_br02_numero_vide.xml", ["BR-02"]),
    ("cn_r14_br04_type_absent.xml", ["BR-04"]),
    ("cn_r14_br05_devise_absente.xml", ["BR-05"]),
    ("cn_r14_br06_nom_vendeur_absent.xml", ["BR-06"]),
    ("cn_r14_br07_nom_acheteur_vide.xml", ["BR-07"]),
    ("cn_r14_br08_adresse_vendeur_absente.xml", ["BR-08"]),
    ("cn_r14_br09_pays_vendeur_absent.xml", ["BR-09"]),
    ("cn_r14_br10_adresse_acheteur_absente.xml", ["BR-10"]),
    ("cn_r14_erreurs_metier_multiples.xml", ["BR-04", "BR-05", "BR-07", "BR-08", "BR-10"]),
    # Lot 2
    ("cn_r14_br47_code_categorie_vide.xml", []),
    ("cn_r14_br48_categorie_o_sans_taux.xml", []),
    # Depuis le lot 5, un opérande absent viole aussi la règle de calcul qui l'utilise.
    ("cn_r14_br12_somme_lignes_absente.xml", ["BR-12", "BR-CO-13"]),
    ("cn_r14_br13_total_ht_absent.xml", ["BR-13", "BR-CO-13", "BR-CO-15"]),
    ("cn_r14_br14_total_ttc_absent.xml", ["BR-14", "BR-CO-15"]),
    ("cn_r14_br45_base_imposable_absente.xml", ["BR-45", "BR-S-09"]),
    ("cn_r14_br47_code_categorie_absent.xml", ["BR-47"]),
    ("cn_r14_br48_taux_absent.xml", ["BR-48", "BR-S-09"]),
    ("cn_r14_br47_br48_regime_non_tva.xml", ["BR-47", "BR-48"]),
    ("cn_r14_lot2_erreurs_multiples.xml",
     ["BR-12", "BR-14", "BR-45", "BR-48", "BR-CO-13", "BR-CO-15", "BR-S-09"]),
    # Lot 3
    ("cn_r14_lot3_prix_nul.xml", []),
    ("cn_r14_br21_identifiant_ligne_blanc.xml", ["BR-21"]),
    ("cn_r14_br22_quantite_absente.xml", ["BR-22"]),
    ("cn_r14_br24_montant_ligne_absent.xml", ["BR-24"]),
    ("cn_r14_br25_nom_article_vide.xml", ["BR-25"]),
    ("cn_r14_br26_prix_absent.xml", ["BR-26"]),
    ("cn_r14_lot3_erreurs_multiples.xml", ["BR-22", "BR-25", "BR-26"]),
    # Lot 4
    ("cn_r14_lot4_virement_et_periode_valides.xml", []),
    ("cn_r14_br29_periode_un_jour_et_date_seule.xml", []),
    ("cn_r14_br29_fuseau_horaire_ambigu.xml", []),
    ("cn_r14_br50_virement_sans_compte.xml", []),
    ("cn_r14_brcl16_code_zzz.xml", []),
    ("cn_r14_br29_periode_document_incoherente.xml", ["BR-29"]),
    # R14-FINAL : la période d'une ligne relève de BR-30 (non livrée), pas de BR-29.
    ("cn_r14_br29_periode_ligne_incoherente.xml", []),
    ("cn_r14_br53_devise_tva_sans_total.xml", ["BR-53"]),
    ("cn_r14_br50_compte_sans_identifiant.xml", ["BR-50"]),
    ("cn_r14_ublsr44_references_paiement_differentes.xml", ["UBL-SR-44"]),
    ("cn_r14_ublsr47_codes_paiement_differents.xml", ["UBL-SR-47"]),
    ("cn_r14_brcl16_code_paiement_hors_liste.xml", ["BR-CL-16"]),
    ("cn_r14_brcl18_categorie_article_hors_liste.xml", ["BR-CL-18"]),
    ("cn_r14_lot4_erreurs_multiples.xml",
     ["BR-29", "BR-53", "BR-50", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18"]),
    # Lot 5
    ("cn_r14_brs09_ecart_dans_la_tolerance.xml", []),
    ("cn_r14_lot5_montants_negatifs.xml", []),
    ("cn_r14_brco13_total_ht_incoherent.xml", ["BR-CO-13"]),
    ("cn_r14_brco13_remise_non_deduite.xml", ["BR-CO-13"]),
    ("cn_r14_brco15_total_ttc_incoherent.xml", ["BR-CO-15"]),
    ("cn_r14_brco15_deux_totaux_tva_meme_devise.xml", ["BR-CO-15"]),
    ("cn_r14_brs09_montant_tva_incoherent.xml", ["BR-S-09"]),
    ("cn_r14_bre01_article_exonere_sans_ventilation.xml", ["BR-E-01"]),
    ("cn_r14_lot5_erreurs_multiples.xml", ["BR-CO-13", "BR-CO-15", "BR-S-09", "BR-E-01"]),
    # R14-FINAL — occurrences répétables
    ("cn_r14_occ_tva_de_ligne_dans_la_devise_de_tva.xml", []),
    ("cn_r14_occ_tva_de_ligne_ventilation_incomplete.xml", ["BR-45", "BR-48"]),
    ("cn_r14_occ_deux_periodes_document.xml", ["BR-29"]),
    ("cn_r14_occ_deux_categories_article.xml", ["BR-CL-18"]),
    ("cn_r14_occ_erreurs_multiples.xml", ["BR-45", "BR-29", "BR-50", "BR-CL-18"]),
]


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


def _credit_note(**overrides) -> CreditNote:
    """Modèle de référence : l'avoir valide lu par le vrai parser (aucune
    violation pour les règles livrées), avec les champs remplacés demandés."""
    base = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    return dataclasses.replace(base, **overrides)


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _rules(report):
    return [error["regle"] for error in report["erreurs"]]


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
        monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, wrap("creditnote_parser", parse_ubl_creditnote))
        monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, wrap("invoice_parser", parse_ubl))

    def count(self, name):
        return self.calls.get(name, 0)

    def called(self):
        return tuple(key for key, count in self.rule_calls.items() if count)


# ============================================================
# Composition, traçabilité et compteurs
# ============================================================

def test_lot_composition_is_closed_ordered_and_traceable():
    assert tuple(rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS) == LOT_RULE_IDS
    assert cn_rules.IMPLEMENTATION_IDS == LOT_IMPLEMENTATION_IDS
    assert get_ruleset(RULESET).implementation_ids == LOT_IMPLEMENTATION_IDS
    for implementation_id, rule_id, coverage_id, function in cn_rules.IMPLEMENTATIONS:
        assert IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__module__ == cn_rules.__name__
        assert coverage_id == LOT_COVERAGE[rule_id]
    # Couvertures distinctes livrées : aucun double comptage (liste fermée par lot).
    business = sorted({c for c in LOT_COVERAGE.values() if c is not None and c.startswith("COV-")})
    assert business == sorted(DELIVERED_COVERAGES)
    assert sorted(c for c in LOT_COVERAGE.values() if c is not None and c.startswith("SYN-")) == DELIVERED_COMPLEMENTS
    assert sorted(r for r, c in LOT_COVERAGE.items() if c is None) == DELIVERED_CODE_LIST_RULES
    assert len(LOT_RULE_IDS) == len(set(LOT_RULE_IDS)) == len(LOT_COVERAGE)
    # BR-01 et BR-03 restent hors lot (frontières : détection et XSD).
    assert not {"BR-01", "BR-03"} & set(LOT_RULE_IDS)
    assert not hasattr(cn_rules, "check_cn_br_01") and not hasattr(cn_rules, "check_cn_br_03")


def test_ruleset_definition_is_partial_creditnote_only_and_sourced():
    ruleset = get_ruleset(RULESET)
    assert ruleset.enabled is True and ruleset.kind == "COMMON"
    assert ruleset.required_model_types == ("CreditNote",)
    assert ruleset.required_parser_ids == ("ubl_creditnote",)
    assert ruleset.code_list_refs == ("EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305")
    assert ruleset.normative_source_refs == (cn_rules.SOURCE_REF,)
    # Les 19 implémentations historiques ne sont pas réutilisées par ce ruleset.
    assert not set(ruleset.implementation_ids) & set(get_ruleset(BASELINE).implementation_ids)
    assert len(get_ruleset(BASELINE).implementation_ids) == 19
    # Aucun autre ruleset activé par ce lot. R16-a : le ruleset de la facture
    # EN 16931 (EN16931_CORE_INVOICE) est activé à son tour (matrice des 14
    # rulesets) ; aucun autre.
    # R16-b — attendu actualisé (avant : [BASELINE, RULESET, "EN16931_CORE_INVOICE"]) : le ruleset des
    # règles Peppol de la facture (PEPPOL_BIS_INVOICE) est activé à son tour ; aucun autre.
    # R18, lot 1 — attendu actualisé (avant : [BASELINE, RULESET, "EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"]) :
    # le ruleset des règles de la facture CII D16B (EN16931_CORE_CII_INVOICE) est activé à son tour ; aucun autre.
    # R20, lot 1 — attendu actualisé (avant : [BASELINE, "EN16931_CORE_CII_INVOICE", RULESET, "EN16931_CORE_INVOICE",
    # "PEPPOL_BIS_INVOICE"]) : le ruleset des règles Peppol de l'avoir (PEPPOL_BIS_CREDITNOTE) est activé à son tour.
    assert sorted(r.ruleset_id for r in list_rulesets() if r.enabled) == [
        BASELINE, "EN16931_CORE_CII_INVOICE", RULESET, "EN16931_CORE_INVOICE", "PEPPOL_BIS_CREDITNOTE",
        "PEPPOL_BIS_INVOICE"]


def test_profile_stays_partially_supported_never_supported():
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert [p.profile_id for p in list_profiles() if p.profile_status is ProfileStatus.SUPPORTED] == []
    # R19 — attendu actualisé (avant : PEPPOL_BIS_UBL_CREDITNOTE figurait parmi les avoirs PLANNED) : l'avoir
    # Peppol BIS est livré techniquement (PARTIALLY_SUPPORTED, plafond PARSED, aucune règle) ; les deux avoirs
    # AIFE restent PLANNED.
    for other in ("AIFE_BASE_UBL_CREDITNOTE", "AIFE_FULL_UBL_CREDITNOTE"):
        assert get_profile(other).profile_status is ProfileStatus.PLANNED
    peppol = get_profile("PEPPOL_BIS_UBL_CREDITNOTE")
    assert peppol.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R20, lot 1 — attendu actualisé (avant : plafond PARSED) : la composition du profil s'exécute.
    assert peppol.max_validation_level is ValidationLevel.SEMANTIC_RULES


# ============================================================
# Templates (ajout ; pilotes R12 inchangés)
# ============================================================

def test_templates_are_added_without_touching_the_r12_pilots():
    assert mt.PILOT_REGISTRY.template_ids() == ("legacy.BR-S-9", "legacy.G1.01", "legacy.G1.07")
    assert len(mt.PILOT_TEMPLATES) == 3
    # Un ou plusieurs templates par règle livrée (« en16931.<règle>[.<variante>] »), aucun autre.
    rules_with_templates = {template_id.split(".")[1] for template_id in mt.EN16931_REGISTRY.template_ids()}
    assert rules_with_templates == set(LOT_RULE_IDS)
    for template in mt.EN16931_CREDITNOTE_TEMPLATES:
        assert template.message_type == "BUSINESS" and template.recommendation_pattern
        assert not template.optional_placeholders
        # Ni identifiant de règle ni emplacement XML dans le texte : champs techniques à part.
        assert not template.required_placeholders & {"rule_id", "xpath", "bt"}


def test_template_render_is_exact_and_fails_closed():
    rendered = mt.EN16931_REGISTRY.render("en16931.BR-05", {"document": "l'avoir", "de_document": "de l'avoir"})
    assert rendered.message == "La devise de l'avoir n'est pas renseignée."
    assert rendered.recommendation == (
        "Indiquez le code de la devise dans laquelle l'avoir est établi, puis relancez la validation.")
    assert mt.en16931_template_id("BR-47", "absent") == "en16931.BR-47.absent"
    with pytest.raises(mt.TemplateRenderError):                   # placeholder requis manquant
        mt.EN16931_REGISTRY.render("en16931.BR-05", {"document": "l'avoir"})
    with pytest.raises(mt.TemplateRenderError):                   # règle interceptée : aucun template
        mt.EN16931_REGISTRY.render("en16931.BR-01", {})
    with pytest.raises(mt.TemplateRenderError):                   # variante inconnue
        mt.EN16931_REGISTRY.render("en16931.BR-47", {})


# ============================================================
# Modèle et parser : trois états de l'adresse postale
# ============================================================

def test_parser_distinguishes_absent_address_from_address_without_country():
    complete = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert complete.seller.postal_address_present is True and complete.seller.country_code == "FR"
    assert complete.buyer.postal_address_present is True and complete.buyer.country_code == "FR"
    assert isinstance(complete.seller.postal_address_line, int)
    assert complete.buyer.postal_address_line > complete.seller.postal_address_line

    absent = parse_ubl_creditnote(str(FIX / "cn_r14_br08_adresse_vendeur_absente.xml"))
    assert absent.seller.postal_address_present is False
    assert absent.seller.postal_address_line is None and absent.seller.country_code is None
    assert absent.buyer.postal_address_present is True

    without_country = parse_ubl_creditnote(str(FIX / "cn_r14_br09_pays_vendeur_absent.xml"))
    assert without_country.seller.postal_address_present is True
    assert isinstance(without_country.seller.postal_address_line, int)
    assert without_country.seller.country_code is None
    # Les deux états, autrefois indistincts (country_code None), sont séparés.
    assert absent.seller.country_code == without_country.seller.country_code
    assert absent.seller.postal_address_present != without_country.seller.postal_address_present


def test_model_default_presence_is_undetermined_not_absent():
    assert CreditNoteParty().postal_address_present is None
    assert CreditNoteParty().postal_address_line is None


def test_parser_extension_preserves_the_r13_fields():
    credit_note = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert credit_note.credit_note_id == "AV-2026-0042" and credit_note.credit_note_type_code == "381"
    assert credit_note.document_currency_code == "EUR"
    assert credit_note.seller.registration_name == "Fournisseur Exemple SAS"
    assert credit_note.buyer.registration_name == "Client Exemple SARL"
    assert credit_note.seller.vat_identifiers == ["FR12345678901"]
    assert credit_note.customization_id == "urn:cen.eu:en16931:2017"
    assert {f.name for f in dataclasses.fields(CreditNoteParty)} >= {
        "name", "registration_name", "company_id", "vat_identifiers", "endpoint_id",
        "endpoint_scheme_id", "country_code", "source_line"}


# ============================================================
# Règles appelées directement
# ============================================================

def test_valid_model_produces_no_violation_and_is_not_mutated():
    model = _credit_note()
    snapshot = copy.deepcopy(model)
    for rule_id in LOT_RULE_IDS:
        assert CHECKS[rule_id](model) == [], rule_id
    assert model == snapshot


HEADER_CASES = [
    ("BR-02", "credit_note_id", "BT-1", "cbc:ID", 7),
    ("BR-04", "credit_note_type_code", "BT-3", "cbc:CreditNoteTypeCode", 9),
    ("BR-05", "document_currency_code", "BT-5", "cbc:DocumentCurrencyCode", 11),
]


@pytest.mark.parametrize("rule_id, field, bt, tag, line", HEADER_CASES, ids=[c[0] for c in HEADER_CASES])
@pytest.mark.parametrize("value", [None, "", "   ", "\t\n "], ids=["absent", "vide", "espaces", "blancs"])
def test_header_rule_violation(rule_id, field, bt, tag, line, value):
    errors = CHECKS[rule_id](_credit_note(**{field: value}))
    assert len(errors) == 1
    error = errors[0]
    assert isinstance(error, RuleError)
    # xml_tag porte l'emplacement XML complet de la donnée (détail technique).
    assert (error.code, error.rule_id, error.bt, error.xml_tag, error.line) == (
        "REJ_SEMAN", rule_id, bt, "/cn:CreditNote/" + tag, line)
    assert error.received_value is None and error.expected_value is None
    assert error.message and error.recommendation.endswith("puis relancez la validation.")
    assert "facture" not in error.message and "AIFE" not in error.message
    # Les autres règles d'en-tête ne sont pas déclenchées par ce défaut.
    for other, *_rest in HEADER_CASES:
        if other != rule_id:
            assert CHECKS[other](_credit_note(**{field: value})) == []


@pytest.mark.parametrize("value", ["AV-1", " AV-1 ", "0", "-"], ids=["simple", "bords", "zero", "tiret"])
def test_header_rule_accepts_any_non_blank_value(value):
    # Présence uniquement : aucune règle du lot ne juge le format ou la valeur.
    for rule_id, field, *_rest in HEADER_CASES:
        assert CHECKS[rule_id](_credit_note(**{field: value})) == []


@pytest.mark.parametrize("rule_id, side, bt", [("BR-06", "seller", "BT-27"), ("BR-07", "buyer", "BT-44")])
def test_party_name_rule(rule_id, side, bt):
    for names in ([], [""], ["  "]):
        party = _party(registration_names=names, source_line=33)
        errors = CHECKS[rule_id](_credit_note(**{side: party}))
        assert [e.rule_id for e in errors] == [rule_id]
        assert errors[0].bt == bt and errors[0].line == 33
        assert errors[0].xml_tag.endswith("/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName")
    # Le nom commercial (cac:PartyName) ne remplace pas le nom légal exigé.
    party = _party(name="Nom commercial", registration_names=[])
    assert [e.rule_id for e in CHECKS[rule_id](_credit_note(**{side: party}))] == [rule_id]
    # Partie absente : la règle est violée, sans ligne inventée.
    errors = CHECKS[rule_id](_credit_note(**{side: None}))
    assert [e.rule_id for e in errors] == [rule_id] and errors[0].line is None
    # L'autre partie n'est pas concernée.
    other = "BR-07" if rule_id == "BR-06" else "BR-06"
    assert CHECKS[other](_credit_note(**{side: _party(registration_names=[])})) == []


@pytest.mark.parametrize("rule_id, side, bg", [("BR-08", "seller", "BG-5"), ("BR-10", "buyer", "BG-8")])
def test_postal_address_presence_rule(rule_id, side, bg):
    # 1. adresse absente → violation
    absent = _party(postal_address_present=False, postal_address_line=None, country_code=None, source_line=40)
    errors = CHECKS[rule_id](_credit_note(**{side: absent}))
    assert [e.rule_id for e in errors] == [rule_id]
    assert errors[0].bt == bg and errors[0].xml_tag.endswith("/cac:Party/cac:PostalAddress") and errors[0].line == 40
    # 2. adresse présente sans code pays → la présence est satisfaite
    without_country = _party(postal_address_present=True, country_code=None)
    assert CHECKS[rule_id](_credit_note(**{side: without_country})) == []
    # 3. adresse présente avec code pays
    assert CHECKS[rule_id](_credit_note(**{side: _party()})) == []
    # Partie absente : aucune adresse.
    assert [e.rule_id for e in CHECKS[rule_id](_credit_note(**{side: None}))] == [rule_id]


def test_br09_applies_only_to_a_present_seller_address():
    check = CHECKS["BR-09"]
    for value in (None, "", " "):
        errors = check(_credit_note(seller=_party(country_code=value, postal_address_line=27)))
        assert [e.rule_id for e in errors] == ["BR-09"]
        assert errors[0].bt == "BT-40" and errors[0].line == 27
        assert errors[0].xml_tag == (
            "/cn:CreditNote/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode")
    # Non applicable : adresse du vendeur absente (signalée par BR-08, pas par BR-09).
    absent = _party(postal_address_present=False, postal_address_line=None, country_code=None)
    assert check(_credit_note(seller=absent)) == []
    assert [e.rule_id for e in CHECKS["BR-08"](_credit_note(seller=absent))] == ["BR-08"]
    assert check(_credit_note(seller=None)) == []
    # Le code pays de l'acheteur n'est pas l'objet de BR-09 (BR-11, hors lot).
    assert check(_credit_note(buyer=_party(country_code=None))) == []
    # La règle vérifie la présence, pas l'appartenance à une liste de codes.
    assert check(_credit_note(seller=_party(country_code="ZZ"))) == []


@pytest.mark.parametrize("rule_id, side", [("BR-08", "seller"), ("BR-09", "seller"), ("BR-10", "buyer")])
def test_undetermined_address_presence_is_a_technical_precondition_failure(rule_id, side):
    undetermined = _party(postal_address_present=None)
    with pytest.raises(ValueError, match="POSTAL_ADDRESS_PRESENCE_UNDETERMINED"):
        CHECKS[rule_id](_credit_note(**{side: undetermined}))


@pytest.mark.parametrize("rule_id", LOT_RULE_IDS)
def test_rule_refuses_a_model_that_is_not_a_credit_note(rule_id):
    invoice = parse_ubl(str(DATA_INVOICE))
    with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):
        CHECKS[rule_id](invoice)
    with pytest.raises(TypeError):
        CHECKS[rule_id](None)


def test_rules_module_reads_only_the_model():
    source = Path(cn_rules.__file__).read_text(encoding="utf-8")
    for forbidden in ("lxml", "etree", "open(", "xpath(", "requests", "urllib", "importlib", "eval(", "exec("):
        assert forbidden not in source, forbidden


# ============================================================
# Dispatcher
# ============================================================

def _resolution(*rulesets):
    return RulesetResolution(
        declared_rulesets=tuple(rulesets), executable_rulesets=tuple(rulesets),
        supported=True, reason=ResolutionReason.OK)


def test_dispatch_executes_the_lot_once_in_order():
    result = dispatch_rules(_credit_note(), _resolution(RULESET))
    assert result.errors == ()
    assert result.executed_rulesets == (RULESET,)
    assert result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS


def test_shared_implementation_is_executed_once(monkeypatch):
    """Une implémentation partagée par deux rulesets n'est appelée qu'une fois
    et ses violations ne sont pas dupliquées (préparation de la réutilisation
    R16 / R20 du même ensemble CreditNote)."""
    spies = RuleSpies(monkeypatch)
    registry = {r.ruleset_id: r for r in list_rulesets()}
    registry["SYNTH_SECOND_CN"] = dataclasses.replace(
        registry[RULESET], ruleset_id="SYNTH_SECOND_CN",
        implementation_ids=("EN16931-CN.BR-04", "EN16931-CN.BR-02"), order=20)
    model = _credit_note(credit_note_type_code=None)
    result = dispatcher._dispatch_rules(
        model, _resolution(RULESET, "SYNTH_SECOND_CN", RULESET),
        ruleset_registry=registry, implementation_bindings=dispatcher.IMPLEMENTATION_BINDINGS)
    assert result.executed_rulesets == (RULESET, "SYNTH_SECOND_CN")
    assert result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert all(spies.rule_calls[i] == 1 for i in LOT_IMPLEMENTATION_IDS)
    assert [e.rule_id for e in result.errors] == ["BR-04"]


def test_invoice_rule_never_creditnote(monkeypatch, tmp_path):
    """Aucune règle Invoice / AIFE sur un avoir, aucune règle CreditNote sur une facture."""
    spies = RuleSpies(monkeypatch)
    result = _run("cn_r14_erreurs_metier_multiples.xml", tmp_path)
    assert spies.called() == LOT_IMPLEMENTATION_IDS
    assert all(spies.rule_calls[i] == 0 for i in get_ruleset(BASELINE).implementation_ids)
    assert result.trace.ruleset_used == (RULESET,) and spies.count("invoice_parser") == 0
    assert BASELINE not in json.dumps(result.report, ensure_ascii=False)

    spies = RuleSpies(monkeypatch)
    invoice = validate_document(str(DATA_INVOICE), output_dir=str(tmp_path / "inv"),
                                service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert spies.called() == get_ruleset(BASELINE).implementation_ids
    assert all(spies.rule_calls[i] == 0 for i in LOT_IMPLEMENTATION_IDS)
    assert invoice.trace.ruleset_used == (BASELINE,) and spies.count("creditnote_parser") == 0
    assert invoice.report["code_statut"] == 250

    # Garde du dispatcher : le ruleset CreditNote refuse un modèle Invoice et
    # le bundle historique refuse un modèle CreditNote, avant tout appel.
    with pytest.raises(ValueError, match="MODEL_TYPE_INCOMPATIBLE"):
        dispatch_rules(parse_ubl(str(DATA_INVOICE)), _resolution(RULESET))
    with pytest.raises(ValueError, match="MODEL_TYPE_INCOMPATIBLE"):
        dispatch_rules(_credit_note(), _resolution(BASELINE))


def test_legacy_invoice_service_answer_to_a_credit_note_is_unchanged(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    report = validate_invoice(str(FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path))
    assert report["code_statut"] == 251
    assert [e["code"] for e in report["erreurs"]] == ["UNSUPPORTED_DOCUMENT_TYPE"]
    assert spies.called() == () and spies.count("dispatch_rules") == 0


# ============================================================
# Pipeline réel
# ============================================================

def test_creditnote_rules_after_creditnote_parser(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path)
    trace = result.trace
    steps = [s for s in spies.order if not s.startswith("rule:")]
    assert steps == ["xsd", "creditnote_parser", "resolve_rulesets", "dispatch_rules"]
    assert [s[5:] for s in spies.order if s.startswith("rule:")] == list(LOT_IMPLEMENTATION_IDS)
    assert spies.order.index("creditnote_parser") < spies.order.index("rule:EN16931-CN.BR-02")
    assert trace.executed_steps == [
        validator.STEP_CHECK_FILE, validator.STEP_DETECTION, validator.STEP_INVENTORY,
        validator.STEP_SCHEMA_RESOLUTION, validator.STEP_XSD, validator.STEP_PARSER_RESOLUTION,
        validator.STEP_PARSE, validator.STEP_RULESET_RESOLUTION, validator.STEP_DISPATCH,
        validator.STEP_REPORT,
    ]
    assert trace.model_type == "CreditNote" and trace.parser_used == PARSER_ID_UBL_CREDITNOTE


def test_ruleset_used_exact(tmp_path):
    result = _run("cn_en16931_valide.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.ruleset_used == (RULESET,) and report["ruleset_used"] == [RULESET]
    assert trace.rule_result.executed_rulesets == (RULESET,)
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert report["sources_validation"] == {
        "xsd": "UBL-CreditNote-2.1.xsd", "regles_metier": "Rulesets exécutés : " + RULESET}
    assert "Schematron" not in json.dumps(report, ensure_ascii=False)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["ruleset_used"] == [RULESET] and "_filepath" not in written


def test_valid_credit_note_statuses_are_scoped_to_the_executed_rules(tmp_path):
    result = _run("cn_en16931_valide.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.processing_status is ProcessingStatus.COMPLETED
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES
    assert trace.compliance_status is ComplianceStatus.COMPLIANT
    assert trace.xsd_status is XsdStatus.PASSED and trace.technical_failure is None
    assert report["code_statut"] == 250 and report["erreurs"] == [] and report["nb_erreurs"] == 0
    # Support partiel publié : jamais SUPPORTED, jamais FULL_PIPELINE.
    assert report["profile_status"] == "PARTIALLY_SUPPORTED"
    assert report["max_validation_level"] == "SEMANTIC_RULES"
    assert report["validation_level"] == "SEMANTIC_RULES"
    assert report["profile_id"] == PROFILE_ID and report["document_type"] == "CreditNote"
    assert report["facture_id"] == "AV-2026-0042"


@pytest.mark.parametrize("name, expected", FIXTURE_VIOLATIONS, ids=[row[0] for row in FIXTURE_VIOLATIONS])
def test_fixture_violations_through_the_real_pipeline(tmp_path, name, expected):
    result = _run(name, tmp_path)
    trace, report = result.trace, result.report
    assert trace.xsd_status is XsdStatus.PASSED
    assert _rules(report) == expected
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert report["ruleset_used"] == [RULESET]
    assert report["compliance_status"] == ("NON_COMPLIANT" if expected else "COMPLIANT")
    assert report["code_statut"] == (251 if expected else 250)
    assert report["processing_status"] == "COMPLETED" and report["validation_level"] == "SEMANTIC_RULES"
    for entry in report["erreurs"]:
        assert entry["niveau"] == "REGLE METIER" and entry["code"] == "REJ_SEMAN"
        assert entry["recommandation"].startswith(RECOMMENDATION_VERBS), entry["recommandation"]
        # Détails techniques à part : la règle, le champ et l'emplacement XML sont
        # dans leurs champs, jamais dans les phrases.
        assert entry["balise_xml"].startswith("/cn:CreditNote") and entry["champ_bt"]
        for text in (entry["message"], entry["recommandation"]):
            assert entry["regle"] not in text and "cac:" not in text and "cbc:" not in text and "/cn:" not in text
        assert "facture" not in entry["message"] and "AIFE" not in entry["message"]
        if entry["regle"] not in RULES_WITH_RECEIVED_VALUE:
            assert entry["valeur_recue"] is None


def test_violation_location_is_reported_when_reliable(tmp_path):
    lines = {e["regle"]: e["ligne"] for e in _run("cn_r14_erreurs_metier_multiples.xml", tmp_path).report["erreurs"]}
    # Élément d'en-tête absent : aucune ligne inventée.
    assert lines["BR-04"] is None and lines["BR-05"] is None
    # Parties : ligne de l'élément cac:Party réellement lu.
    assert isinstance(lines["BR-07"], int) and isinstance(lines["BR-08"], int) and isinstance(lines["BR-10"], int)
    assert lines["BR-08"] < lines["BR-10"]
    blank_id = _run("cn_r14_br02_numero_vide.xml", tmp_path).report["erreurs"][0]
    assert blank_id["regle"] == "BR-02" and blank_id["ligne"] == 7
    no_country = _run("cn_r14_br09_pays_vendeur_absent.xml", tmp_path).report["erreurs"][0]
    assert no_country["regle"] == "BR-09" and isinstance(no_country["ligne"], int)


def test_no_rule_after_an_xsd_failure(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    for name in ("cn_en16931_erreur_xsd_balise_manquante.xml", "cn_en16931_erreurs_xsd_multiples.xml"):
        result = _run(name, tmp_path)
        assert result.trace.xsd_status is XsdStatus.FAILED
        assert result.report["ruleset_used"] == [] and result.trace.rule_result is None
        assert all(e["niveau"] != "REGLE METIER" for e in result.report["erreurs"])
    assert spies.count("creditnote_parser") == 0 and spies.count("dispatch_rules") == 0
    assert spies.called() == ()


def test_declared_version_2_0_never_runs_the_ruleset(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    result = _run("cn_en16931_ubl_2_0.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.xsd_status is XsdStatus.PASSED and trace.model_type == "CreditNote"
    assert spies.count("resolve_rulesets") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert trace.ruleset_resolution.reason is ResolutionReason.RULESET_INCOMPATIBLE
    assert trace.processing_status is ProcessingStatus.UNSUPPORTED_PROFILE
    assert trace.validation_level is ValidationLevel.PARSED
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert report["ruleset_used"] == [] and report["code_statut"] == 251
    entry = report["erreurs"][0]
    assert entry["code"] == "RULESET_INCOMPATIBLE" and entry["niveau"] != "REGLE METIER"
    assert "version UBL 2.0" in entry["message"] and "n'a donc pas été évaluée" in entry["message"]
    # Rien n'est affirmé sur un contenu métier qui n'a pas été contrôlé.
    assert "n'est pas en cause" not in entry["recommandation"] and "version 2.1" in entry["recommandation"]
    assert entry["recommandation"] != "Corriger le fichier et soumettre à nouveau."


@pytest.mark.parametrize("name", [
    "cn_marqueur_absent.xml", "cn_marqueur_vide.xml", "cn_marqueur_peppol.xml", "cn_marqueur_duplique.xml",
])
def test_br01_boundary_unrecognised_document_never_reaches_the_rules(monkeypatch, tmp_path, name):
    """Frontière BR-01 : sans le marqueur exact, le profil n'est pas reconnu ;
    aucune règle métier n'est exécutée et BR-01 n'est jamais émise."""
    spies = RuleSpies(monkeypatch)
    result = _run(name, tmp_path)
    assert result.trace.detection.resolved_profile_id is None
    assert spies.count("xsd") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert "BR-01" not in _rules(result.report)


def test_br03_boundary_missing_issue_date_is_rejected_by_the_xsd(monkeypatch, tmp_path):
    """Frontière BR-03 : cbc:IssueDate absent ou vide échoue au XSD ; la règle
    métier n'est ni exécutée ni émise."""
    spies = RuleSpies(monkeypatch)
    base = (FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    line = "  <cbc:IssueDate>2026-03-15</cbc:IssueDate>\n"
    assert base.count(line) == 1
    for label, replacement in (("absent", ""), ("vide", "  <cbc:IssueDate></cbc:IssueDate>\n")):
        path = tmp_path / f"cn_issue_date_{label}.xml"
        path.write_text(base.replace(line, replacement), encoding="utf-8")
        result = validate_document(str(path), output_dir=str(tmp_path / label))
        assert result.trace.detection.resolved_profile_id == PROFILE_ID
        assert result.trace.xsd_status is XsdStatus.FAILED, label
        assert result.report["ruleset_used"] == [] and "BR-03" not in _rules(result.report)
    assert spies.count("dispatch_rules") == 0 and spies.called() == ()


def test_ruleset_activation_gate(monkeypatch, tmp_path):
    """Le ruleset ne s'exécute que s'il est activé, implémenté, déclaré par le
    profil reconnu et compatible ; sinon aucune règle, conformité non évaluée."""
    real = {r.ruleset_id: r for r in list_rulesets()}

    # 1. Ruleset désactivé : refus RULESET_NOT_IMPLEMENTED, aucun dispatch.
    spies = RuleSpies(monkeypatch)
    disabled = dict(real)
    disabled[RULESET] = dataclasses.replace(real[RULESET], enabled=False)
    result = _run("cn_en16931_valide.xml", tmp_path / "a", ruleset_registry=disabled)
    assert result.trace.ruleset_resolution.reason is ResolutionReason.RULESET_NOT_IMPLEMENTED
    assert spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.report["code_statut"] == 251

    # 2. Ruleset activé mais sans implémentation : même refus.
    empty = dict(real)
    empty[RULESET] = dataclasses.replace(real[RULESET], implementation_ids=())
    result = _run("cn_en16931_valide.xml", tmp_path / "b", ruleset_registry=empty)
    assert result.trace.ruleset_resolution.reason is ResolutionReason.RULESET_NOT_IMPLEMENTED
    assert result.report["ruleset_used"] == []

    # 3. Profil au plafond PARSED : arrêt avant toute résolution de ruleset.
    spies = RuleSpies(monkeypatch)
    parsed = {p.profile_id: p for p in list_profiles()}
    parsed[PROFILE_ID] = dataclasses.replace(parsed[PROFILE_ID], max_validation_level=ValidationLevel.PARSED)
    result = _run("cn_en16931_valide.xml", tmp_path / "c", registry=parsed)
    assert spies.count("resolve_rulesets") == 0 and spies.called() == ()
    assert result.report["compliance_status"] == "NOT_EVALUATED" and result.report["ruleset_used"] == []

    # 4. Cible explicite vers un profil CreditNote PLANNED : jamais activé.
    # R19 : PEPPOL_BIS_UBL_CREDITNOTE n'est plus PLANNED (support technique livré) ; il reste dans la boucle,
    # assertions inchangées : sur cet avoir EN 16931 reconnu, la cible « avoir Peppol » est refusée (autre
    # profil reconnu), et aucune règle n'est appelée.
    spies = RuleSpies(monkeypatch)
    for planned in ("AIFE_BASE_UBL_CREDITNOTE", "PEPPOL_BIS_UBL_CREDITNOTE"):
        result = _run("cn_en16931_valide.xml", tmp_path / planned,
                      service_context=ValidationTargetContext(profile_id=planned))
        assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert spies.count("dispatch_rules") == 0 and spies.called() == ()

    # 5. Implémentation déclarée mais non liée : erreur de configuration, aucune règle appelée.
    unbound = dict(real)
    unbound[RULESET] = dataclasses.replace(real[RULESET], implementation_ids=("EN16931-CN.BR-99",))
    with pytest.raises(ValueError, match="IMPLEMENTATION_NOT_BOUND"):
        dispatcher._dispatch_rules(
            _credit_note(), _resolution(RULESET), ruleset_registry=unbound,
            implementation_bindings=IMPLEMENTATION_BINDINGS)


def test_technical_failure_in_a_rule_is_never_a_business_violation(monkeypatch, tmp_path):
    def boom(model):
        raise RuntimeError("detail interne /chemin/secret")

    bindings = dict(IMPLEMENTATION_BINDINGS)
    bindings["EN16931-CN.BR-06"] = boom
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    result = _run("cn_r14_br04_type_absent.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.validation_level is ValidationLevel.PARSED
    # Conservation atomique : le ruleset inachevé n'est pas publié, la violation
    # BR-04 déjà calculée n'est pas présentée comme un résultat.
    assert report["ruleset_used"] == [] and trace.ruleset_used == ()
    assert [e["code"] for e in report["erreurs"]] == ["TECHNICAL_FAILURE"]
    assert all(e["niveau"] != "REGLE METIER" for e in report["erreurs"])
    assert "BR-04" not in _rules(report)
    assert "Aucune correction du document n'est demandée" in report["erreurs"][0]["recommandation"]
    assert report["code_statut"] == 251
    assert "secret" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)


def test_undetermined_precondition_through_the_pipeline_is_a_technical_failure(monkeypatch, tmp_path):
    def parser_without_presence(filepath):
        model = parse_ubl_creditnote(filepath)
        model.seller.postal_address_present = None
        return model

    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, parser_without_presence)
    result = _run("cn_en16931_valide.xml", tmp_path)
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert result.trace.technical_failure is not None
    assert result.report["ruleset_used"] == []
    assert all(e["niveau"] != "REGLE METIER" for e in result.report["erreurs"])
    with pytest.raises(DispatchError) as raised:
        dispatch_rules(_credit_note(seller=_party(postal_address_present=None)), _resolution(RULESET))
    assert raised.value.implementation_id == "EN16931-CN.BR-08"
    assert raised.value.partial.executed_rulesets == () and raised.value.partial.errors == ()


def test_aife_19_rules_and_messages_are_untouched(tmp_path):
    assert tuple(IMPLEMENTATION_BINDINGS)[:19] == get_ruleset(BASELINE).implementation_ids
    for implementation_id in get_ruleset(BASELINE).implementation_ids:
        assert IMPLEMENTATION_BINDINGS[implementation_id].__module__ == business_rules.__name__
    report = validate_invoice(str(DATA_INVOICE), output_dir=str(tmp_path))
    assert report["code_statut"] == 250 and report["ruleset_used"] == [BASELINE]


# ============================================================
# Corrections du lot 1 — normalize-space, noms légaux multiples
# ============================================================

XML_BLANKS = [" ", "\t", "\r", "\n", " \t\r\n ", ""]
NON_XML_SPACES = [" ", " ", "   ", "　", "﻿"]


@pytest.mark.parametrize("value", XML_BLANKS, ids=["x20", "x9", "xD", "xA", "mix", "vide"])
def test_blank_means_xpath_normalize_space_empty(value):
    """Les quatre espaces XML (#x20, #x9, #xD, #xA) sont les seuls ignorés."""
    for rule_id, field, *_rest in HEADER_CASES:
        assert [e.rule_id for e in CHECKS[rule_id](_credit_note(**{field: value}))] == [rule_id]
    assert [e.rule_id for e in CHECKS["BR-09"](_credit_note(seller=_party(country_code=value)))] == ["BR-09"]
    assert [e.rule_id for e in CHECKS["BR-06"](_credit_note(seller=_party(registration_names=[value])))] == ["BR-06"]


@pytest.mark.parametrize("value", NON_XML_SPACES, ids=["nbsp", "em", "nbsp-sp-nbsp", "ideographic", "bom"])
def test_non_xml_unicode_space_is_a_value_not_a_blank(value):
    """U+00A0 et les autres espaces Unicode non XML ne sont pas retirés par
    normalize-space : la valeur n'est pas vide, la règle de présence n'est pas
    violée (str.strip() sans argument donnerait le résultat inverse)."""
    assert value.strip() == "" or value == "﻿"          # ce que ferait Python par défaut
    for rule_id, field, *_rest in HEADER_CASES:
        assert CHECKS[rule_id](_credit_note(**{field: value})) == []
    assert CHECKS["BR-09"](_credit_note(seller=_party(country_code=value))) == []
    assert CHECKS["BR-06"](_credit_note(seller=_party(registration_names=[value]))) == []


def test_parser_strips_only_xml_whitespace(tmp_path):
    xml_blank = parse_ubl_creditnote(str(FIX / "cn_r14_br02_numero_espaces_xml.xml"))
    assert xml_blank.credit_note_id is None
    nbsp = parse_ubl_creditnote(str(FIX / "cn_r14_br02_numero_espace_insecable.xml"))
    assert nbsp.credit_note_id == " "
    # Dans le vrai pipeline : les espaces XML violent BR-02, l'espace insécable non.
    assert _rules(_run("cn_r14_br02_numero_espaces_xml.xml", tmp_path).report) == ["BR-02"]
    report = _run("cn_r14_br02_numero_espace_insecable.xml", tmp_path).report
    assert _rules(report) == [] and report["compliance_status"] == "COMPLIANT"


def test_parser_keeps_every_legal_name_occurrence():
    one = parse_ubl_creditnote(str(FIX / "cn_r14_br06_deux_entites_un_seul_nom.xml"))
    assert one.seller.registration_names == ["Fournisseur Exemple SAS"]
    two = parse_ubl_creditnote(str(FIX / "cn_r14_br06_deux_noms_legaux.xml"))
    assert two.seller.registration_names == ["", "Fournisseur Exemple SAS"]
    assert two.buyer.registration_names == ["Client Exemple SARL"]
    none = parse_ubl_creditnote(str(FIX / "cn_r14_br06_nom_vendeur_absent.xml"))
    assert none.seller.registration_names == []
    assert CreditNoteParty().registration_names is None


@pytest.mark.parametrize("rule_id, side, impl", [
    ("BR-06", "seller", "EN16931-CN.BR-06"), ("BR-07", "buyer", "EN16931-CN.BR-07")])
def test_legal_name_follows_the_official_assertion_on_multiple_occurrences(rule_id, side, impl):
    def outcome(names):
        model = _credit_note(**{side: _party(registration_names=names)})
        return [e.rule_id for e in CHECKS[rule_id](model)], cn_rules.evaluation_scope(impl, model)

    evaluated = (cn_rules.SCOPE_EVALUATED, None)
    not_evaluable = (cn_rules.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)
    assert outcome([]) == ([rule_id], evaluated)                     # aucun nom
    assert outcome([""]) == ([rule_id], evaluated)                   # un nom vide
    assert outcome(["Exemple SAS"]) == ([], evaluated)               # un nom renseigné
    # Plusieurs valeurs : l'assertion officielle (normalize-space sur une
    # séquence) n'est pas évaluable ; aucune occurrence n'est choisie, aucune
    # violation n'est émise, la règle est déclarée NON ÉVALUABLE.
    assert outcome(["", "Exemple SAS"]) == ([], not_evaluable)
    assert outcome(["Exemple SAS", ""]) == ([], not_evaluable)
    assert outcome(["A", "B"]) == ([], not_evaluable)
    assert outcome(["", ""]) == ([], not_evaluable)
    undetermined = _credit_note(**{side: _party(registration_names=None)})
    with pytest.raises(ValueError, match="REGISTRATION_NAMES_UNDETERMINED"):
        CHECKS[rule_id](undetermined)


def test_evaluation_scope_statuses():
    model = _credit_note()
    for rule_id, implementation_id in zip(LOT_RULE_IDS, LOT_IMPLEMENTATION_IDS):
        expected = ((cn_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
                    if rule_id in NOT_APPLICABLE_ON_VALID else (cn_rules.SCOPE_EVALUATED, None))
        assert cn_rules.evaluation_scope(implementation_id, model) == expected, rule_id
    absent = _credit_note(seller=_party(postal_address_present=False, postal_address_line=None, country_code=None))
    assert cn_rules.evaluation_scope("EN16931-CN.BR-09", absent) == (
        cn_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
    assert cn_rules.evaluation_scope("EN16931-CN.BR-08", absent) == (cn_rules.SCOPE_EVALUATED, None)
    with pytest.raises(KeyError):
        cn_rules.evaluation_scope("BR-1", model)
    with pytest.raises(TypeError):
        cn_rules.evaluation_scope("EN16931-CN.BR-02", parse_ubl(str(DATA_INVOICE)))


# ============================================================
# Portée partielle publiée (clé additive `portee_validation`)
# ============================================================

N_RULES = len(LOT_RULE_IDS)
# Règles sans contexte dans la fixture valide de référence (ni période, ni devise
# de TVA, ni moyen de paiement) : appelées, non applicables, jamais comptées évaluées.
NOT_APPLICABLE_ON_VALID = ("BR-29", "BR-53", "BR-50", "BR-CL-16", "BR-E-01")
N_EVALUATED_ON_VALID = N_RULES - len(NOT_APPLICABLE_ON_VALID)


def _scope(report):
    return report["portee_validation"]


def test_partial_scope_notice_on_a_document_without_violation(tmp_path):
    report = _run("cn_en16931_valide.xml", tmp_path).report
    scope = _scope(report)
    assert report["code_statut"] == 250 and report["compliance_status"] == "COMPLIANT"
    assert scope["couverture"] == "PARTIELLE" and scope["referentiel"] == "EN 16931"
    assert scope["mention"] == (
        "Contrôles réalisés avec succès sur le périmètre actuellement pris en charge "
        f"({N_EVALUATED_ON_VALID} règle(s) évaluée(s)). La conformité complète à EN 16931 n'a pas été établie."
    )
    assert scope["regles_appelees"] == N_RULES
    assert scope["regles_applicables"] == scope["regles_evaluees"] == N_EVALUATED_ON_VALID
    assert scope["regles_non_evaluees"] == len(NOT_APPLICABLE_ON_VALID)
    assert scope["regles_en_violation"] == 0 and scope["violations"] == 0
    assert [(d["regle"], d["statut"]) for d in scope["detail_non_evaluees"]] == [
        (rule_id, "NON_APPLICABLE") for rule_id in NOT_APPLICABLE_ON_VALID]
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["portee_validation"] == scope


def test_partial_scope_notice_with_violations(tmp_path):
    report = _run("cn_r14_erreurs_metier_multiples.xml", tmp_path).report
    scope = _scope(report)
    assert report["code_statut"] == 251 and report["compliance_status"] == "NON_COMPLIANT"
    violated = _rules(report)
    assert scope["violations"] == len(violated) and scope["regles_en_violation"] == len(set(violated))
    assert scope["mention"].startswith(f"{len(violated)} violation(s) détectée(s) sur les ")
    assert "Ce périmètre est partiel" in scope["mention"]
    assert "n'est pas établie" in scope["mention"] and "succès" not in scope["mention"]
    # BR-08 violée (adresse du vendeur absente) → BR-09 non applicable.
    assert {"regle": "BR-09", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
            "explication": "l'élément concerné par la règle est absent du document"} in scope["detail_non_evaluees"]
    assert scope["regles_appelees"] == N_RULES
    assert scope["regles_evaluees"] == N_RULES - scope["regles_non_evaluees"]
    assert scope["regles_applicables"] == N_RULES - sum(
        1 for d in scope["detail_non_evaluees"] if d["statut"] == "NON_APPLICABLE")


def test_partial_scope_counts_a_not_evaluable_rule_separately(tmp_path):
    report = _run("cn_r14_br06_deux_noms_legaux.xml", tmp_path).report
    scope = _scope(report)
    assert _rules(report) == []                                   # aucune violation émise…
    detail = [d for d in scope["detail_non_evaluees"] if d["regle"] == "BR-06"]
    assert detail == [{
        "regle": "BR-06", "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES",
        "explication": "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être "
                       "évaluée sans ambiguïté"}]
    # …mais BR-06 n'est jamais comptée comme évaluée.
    assert scope["regles_appelees"] == N_RULES and scope["regles_evaluees"] == N_EVALUATED_ON_VALID - 1
    assert scope["regles_applicables"] == N_EVALUATED_ON_VALID
    assert scope["regles_non_evaluees"] == len(NOT_APPLICABLE_ON_VALID) + 1
    assert f"({N_EVALUATED_ON_VALID - 1} règle(s) évaluée(s))" in scope["mention"]
    trace = _run("cn_r14_br06_deux_noms_legaux.xml", tmp_path).trace
    assert trace.rule_scope.not_evaluable == (("BR-06", "VALEURS_MULTIPLES"),)
    assert "BR-06" in trace.rule_scope.called and "BR-06" not in trace.rule_scope.evaluated


def test_partial_scope_notice_never_reports_evaluated_rules_when_none_ran(monkeypatch, tmp_path):
    zero = {"regles_appelees": 0, "regles_applicables": 0, "regles_evaluees": 0,
            "regles_non_evaluees": 0, "regles_en_violation": 0, "violations": 0}

    def counts(scope):
        return {key: scope[key] for key in zero}

    xsd = _scope(_run("cn_en16931_erreur_xsd_balise_manquante.xml", tmp_path / "x").report)
    assert counts(xsd) == zero
    assert xsd["mention"] == ("Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. "
                              "La conformité à EN 16931 n'a pas été établie.")
    v20 = _run("cn_en16931_ubl_2_0.xml", tmp_path / "v").report
    assert counts(_scope(v20)) == zero and v20["compliance_status"] == "NOT_EVALUATED"
    assert _scope(v20)["mention"] == ("Aucune règle métier n'a été évaluée pour ce document. "
                                      "La conformité à EN 16931 n'a pas été établie.")
    refused = _scope(_run("cn_en16931_ubl_espaces_2_1.xml", tmp_path / "r").report)
    assert counts(refused) == zero and "Aucune règle métier" in refused["mention"]

    def boom(model):
        raise RuntimeError("x")

    bindings = dict(IMPLEMENTATION_BINDINGS)
    bindings["EN16931-CN.BR-10"] = boom
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    failed = _run("cn_r14_br04_type_absent.xml", tmp_path / "t").report
    assert failed["processing_status"] == "TECHNICAL_FAILURE" and failed["compliance_status"] == "NOT_EVALUATED"
    assert counts(_scope(failed)) == zero and "succès" not in _scope(failed)["mention"]


def test_partial_scope_notice_is_absent_outside_the_partial_profile(tmp_path):
    unknown = _run("cn_marqueur_absent.xml", tmp_path / "u").report
    assert "portee_validation" not in unknown
    legacy = validate_invoice(str(DATA_INVOICE), output_dir=str(tmp_path / "l"))
    assert "portee_validation" not in legacy and legacy["code_statut"] == 250
    aife = validate_document(str(DATA_INVOICE), output_dir=str(tmp_path / "a"),
                             service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert "portee_validation" not in aife.report and aife.trace.rule_scope is None
    legacy_cn = validate_invoice(str(FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "c"))
    assert "portee_validation" not in legacy_cn


def test_summarize_rule_scope_contract():
    from rules.dispatcher import RuleValidationResult, summarize_rule_scope

    model = _credit_note(credit_note_type_code=None)
    result = dispatch_rules(model, _resolution(RULESET))
    summary = summarize_rule_scope(model, result)
    assert summary.called == LOT_RULE_IDS
    assert summary.evaluated == tuple(r for r in LOT_RULE_IDS if r not in NOT_APPLICABLE_ON_VALID)
    assert summary.violated == ("BR-04",) and summary.violation_count == 1
    assert summary.not_applicable == tuple((r, "CONTEXTE_ABSENT") for r in NOT_APPLICABLE_ON_VALID)
    assert summary.not_evaluable == ()
    # Bundle historique : aucun résumé (rapport AIFE inchangé).
    invoice = parse_ubl(str(DATA_INVOICE))
    assert summarize_rule_scope(invoice, dispatch_rules(invoice, _resolution(BASELINE))) is None
    # Incohérence : une violation attribuée à une règle non évaluée est refusée.
    absent = _credit_note(seller=_party(postal_address_present=False, postal_address_line=None, country_code=None))
    forged = RuleValidationResult(
        errors=(RuleError(rule_id="BR-09"),), executed_rulesets=(RULESET,),
        executed_implementation_ids=LOT_IMPLEMENTATION_IDS)
    with pytest.raises(ValueError, match="RULE_SCOPE_INCONSISTENT"):
        summarize_rule_scope(absent, forged)


# ============================================================
# Règles interceptées par la détection ou le XSD (registre)
# ============================================================

INTERCEPTED_RULES = ("BR-01", "BR-03", "BR-15", "BR-16", "BR-31", "BR-36", "BR-41", "BR-46", "BR-49", "BR-55")


def _intercepted_register():
    import csv

    with (FIX / "REGISTRE_REGLES_INTERCEPTEES.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_intercepted_rules_register_is_complete_and_never_implemented():
    rows = _intercepted_register()
    assert tuple(row["regle"] for row in rows) == INTERCEPTED_RULES
    implemented = {rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS}
    assert not implemented & set(INTERCEPTED_RULES)
    for row in rows:
        assert row["statut_regle"] == "VERIFIED documentaire / NOT_IMPLEMENTED / NOT_EXECUTED"
        assert row["couche_interceptante"] in ("DETECTION", "XSD") and row["regles_metier_executees"] == "aucune"
        assert (FIX / row["fixture"]).is_file() and row["mutation"] and row["assertion_officielle"]


@pytest.mark.parametrize("rule_id", INTERCEPTED_RULES)
def test_intercepted_rule_is_stopped_upstream_and_never_emitted(monkeypatch, tmp_path, rule_id):
    """Chaque mutation violant l'assertion officielle est arrêtée avant les
    règles métier : c'est une interception structurelle, pas une évaluation
    métier de la règle (qui n'est ni exécutée ni émise)."""
    row = {r["regle"]: r for r in _intercepted_register()}[rule_id]
    spies = RuleSpies(monkeypatch)
    result = _run(row["fixture"], tmp_path)
    trace, report = result.trace, result.report
    assert spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert report["ruleset_used"] == [] and trace.rule_result is None and trace.rule_scope is None
    assert rule_id not in _rules(report)
    assert all(e["niveau"] != "REGLE METIER" for e in report["erreurs"])
    assert report["code_statut"] == 251
    assert report["erreurs"][0]["code"] == row["code_observe"]
    assert report["erreurs"][0]["message"] == row["message_observe"]
    assert report["validation_level"] == row["niveau_atteint"]
    assert report["xsd_status"] == row["xsd_status"]
    assert report["processing_status"] == row["processing_status"]
    assert report["compliance_status"] == row["compliance_status"]
    if row["couche_interceptante"] == "XSD":
        assert trace.detection.resolved_profile_id == PROFILE_ID
        assert trace.xsd_status is XsdStatus.FAILED and spies.count("creditnote_parser") == 0
        assert report["erreurs"][0]["niveau"] == "SYNTAXIQUE XSD"
        assert "aucune règle métier n'a été évaluée" in report["portee_validation"]["mention"]
    else:
        assert trace.detection.resolved_profile_id is None and spies.count("xsd") == 0
        assert report["compliance_status"] == "NOT_EVALUATED" and "portee_validation" not in report


# ============================================================
# Profils PLANNED : jamais activés par le pipeline
# ============================================================

# R19 — attendu actualisé (avant : la liste comprenait aussi PEPPOL_BIS_UBL_CREDITNOTE) : l'avoir Peppol BIS
# n'est plus PLANNED ; ses deux cas sont repris, avec leur attendu propre, dans le test qui suit la liste.
PLANNED_CREDITNOTE_PROFILES = ("AIFE_BASE_UBL_CREDITNOTE", "AIFE_FULL_UBL_CREDITNOTE")


def test_peppol_creditnote_profile_on_an_en16931_credit_note_runs_no_rule(monkeypatch, tmp_path):
    """R19 — reprise des deux cas que les deux tests suivants appliquaient à PEPPOL_BIS_UBL_CREDITNOTE quand il était
    PLANNED. Cible explicite : inchangé, la cible est refusée sur un avoir EN 16931 reconnu (aucun schéma, aucune
    règle). Détection fabriquée (à tort) désignant l'avoir Peppol : avant, aucun schéma n'était sélectionné ;
    désormais le profil est livré jusqu'à la lecture — schéma de l'avoir et parser de l'avoir, arrêt au
    plafond PARSED ; toujours aucune règle, conformité non évaluée, 251. R20, lot 1 (nom conservé) : la
    détection fabriquée fait désormais exécuter la composition de l'avoir Peppol, arrêtée par la garde R004
    (défaillance technique, attendu commenté plus bas)."""
    peppol = "PEPPOL_BIS_UBL_CREDITNOTE"
    spies = RuleSpies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path / "cible", service_context=ValidationTargetContext(profile_id=peppol))
    assert spies.count("xsd") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.trace.selected_profile_id is None

    real_resolve = validator.resolve_profile

    def fabricated(observation, **kwargs):
        return dataclasses.replace(real_resolve(observation, **kwargs), resolved_profile_id=peppol)

    monkeypatch.setattr(validator, "resolve_profile", fabricated)
    result = _run("cn_en16931_valide.xml", tmp_path / "fabrique")
    assert result.trace.detection.resolved_profile_id == peppol and result.trace.selected_profile_id == peppol
    assert result.report["validation_level"] == "PARSED" and result.report["xsd_status"] == "PASSED"
    # R20, lot 1 — attendu actualisé (avant : arrêt au plafond PARSED, aucun dispatch, aucune règle) : la
    # composition de l'avoir Peppol s'exécute désormais ; la garde PEPPOL-EN16931-R004 constate que
    # l'identifiant de spécification de ce document n'est pas celui d'un avoir Peppol (détection fabriquée) et
    # lève une défaillance technique — jamais un succès silencieux. Seul le ruleset entièrement achevé (celui de
    # l'avoir EN 16931, sans violation pour ce document) est conservé ; conformité non évaluée, 251.
    assert spies.count("dispatch_rules") == 1
    assert result.report["processing_status"] == "TECHNICAL_FAILURE"
    assert result.trace.technical_failure.implementation_id == "PEPPOL-CN.PEPPOL-EN16931-R004"
    assert [e["code"] for e in result.report["erreurs"]] == ["TECHNICAL_FAILURE"]
    assert result.report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"]
    assert result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.report["code_statut"] == 251


@pytest.mark.parametrize("planned", PLANNED_CREDITNOTE_PROFILES)
def test_planned_profile_is_never_activated_by_an_explicit_target(monkeypatch, tmp_path, planned):
    spies = RuleSpies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path, service_context=ValidationTargetContext(profile_id=planned))
    assert spies.count("xsd") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.trace.selected_profile_id is None


@pytest.mark.parametrize("planned", PLANNED_CREDITNOTE_PROFILES)
def test_planned_profile_is_never_activated_by_a_fabricated_detection(monkeypatch, tmp_path, planned):
    """Même si la détection désignait (à tort) un profil PLANNED, le pipeline ne
    sélectionne aucun schéma pour lui et n'exécute aucune règle."""
    real_resolve = validator.resolve_profile

    def fabricated(observation, **kwargs):
        return dataclasses.replace(real_resolve(observation, **kwargs), resolved_profile_id=planned)

    monkeypatch.setattr(validator, "resolve_profile", fabricated)
    spies = RuleSpies(monkeypatch)
    result = _run("cn_en16931_valide.xml", tmp_path)
    assert result.trace.detection.resolved_profile_id == planned
    assert spies.count("xsd") == 0 and spies.count("dispatch_rules") == 0 and spies.called() == ()
    assert result.report["ruleset_used"] == [] and result.report["compliance_status"] == "NOT_EVALUATED"
    assert result.report["code_statut"] == 251


def test_automatic_detection_only_resolves_activated_profiles():
    from profiles.detector import detect_document

    activated = {p.profile_id for p in list_profiles()
                 if p.profile_status in (ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED)}
    # R15 : la facture EN 16931 est activée (parsing seulement) ; aucun avoir ne
    # lui est attribué par la détection automatique (boucle ci-dessous inchangée).
    # R15-b : la facture Peppol BIS est activée à son tour (parsing seulement) ;
    # même constat pour les avoirs (boucle inchangée).
    # R17 — attendu actualisé (avant : quatre profils activés, le profil CII PLANNED sous l'identifiant
    # CII_D22B_INVOICE) : la facture CII D16B est activée (parsing seulement, cible explicite obligatoire) ;
    # la détection ne la reconnaît jamais, et aucun avoir ne lui est attribué (boucle inchangée).
    # R19 — attendu actualisé (avant : cinq profils activés) : l'avoir Peppol BIS est activé à son tour (parsing
    # seulement) ; aucun avoir EN 16931 du corpus ne lui est attribué (boucle inchangée).
    assert activated == {"AIFE_BASE_UBL_INVOICE", PROFILE_ID, "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE",
                         "CII_D16B_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE"}
    for path in sorted(FIX.glob("cn_*.xml")):
        if path.name == "cn_xml_malforme.xml":
            continue
        assert detect_document(path).resolved_profile_id in (None, PROFILE_ID), path.name

# ============================================================
# Lots 2 à 5 et occurrences répétables — logique des règles
# ============================================================
# Le texte exact des messages et des recommandations est vérifié, règle par
# règle, dans tests/test_creditnote_messages.py. Ici : conditions, portée,
# emplacement (xml_tag = chemin XML de la donnée) et ligne.

from decimal import Decimal  # noqa: E402

from models.credit_note import (  # noqa: E402
    DocumentPeriod,
    MonetaryAmount,
    PaymentMeans,
    TaxCategoryOccurrence,
    XmlLocation,
)

NOT_APPLICABLE = (cn_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
EVALUATED = (cn_rules.SCOPE_EVALUATED, None)
ROOT = "/cn:CreditNote"


def _multi():
    return parse_ubl_creditnote(str(FIX / "cn_en16931_multi_taux_remises_devises.xml"))


def _scope_of(rule_id, model):
    return cn_rules.evaluation_scope("EN16931-CN." + rule_id, model)


def _ids(errors):
    return [error.rule_id for error in errors]


def _amount(text, currency="EUR"):
    return MonetaryAmount(raw_text=text, value=Decimal(text), currency_id=currency, source_line=1)


# ------------------------------------------------------------ Lot 2 — totaux

TOTAL_CASES = [
    ("BR-12", "line_extension_amount", "BT-106", "cbc:LineExtensionAmount"),
    ("BR-13", "tax_exclusive_amount", "BT-109", "cbc:TaxExclusiveAmount"),
    ("BR-14", "tax_inclusive_amount", "BT-112", "cbc:TaxInclusiveAmount"),
]


@pytest.mark.parametrize("rule_id, attribute, bt, tag", TOTAL_CASES, ids=[c[0] for c in TOTAL_CASES])
def test_total_presence_rule(rule_id, attribute, bt, tag):
    model = _credit_note()
    setattr(model.monetary_total, attribute, None)
    errors = CHECKS[rule_id](model)
    assert _ids(errors) == [rule_id]
    error = errors[0]
    assert (error.bt, error.xml_tag, error.line) == (
        bt, f"{ROOT}/cac:LegalMonetaryTotal/{tag}", model.monetary_total.source_line)
    for other, *_rest in TOTAL_CASES:                              # seule la règle du montant manquant
        if other != rule_id:
            assert CHECKS[other](model) == []
    for raw in ("0", "0.00", "-240.00"):                           # un montant présent, même nul ou négatif
        present = _credit_note()
        getattr(present.monetary_total, attribute).raw_text = raw
        assert CHECKS[rule_id](present) == []
    without_total = _credit_note(monetary_total=None)              # non atteignable après le XSD
    assert CHECKS[rule_id](without_total) == [] and _scope_of(rule_id, without_total) == NOT_APPLICABLE


# ------------------------------------------------- Lot 2 — ventilations de TVA

def test_br45_reports_each_breakdown_without_taxable_amount():
    model = _multi()
    assert len(model.tax_totals) == 2 and len(model.tax_totals[0].subtotals) == 2
    assert model.all_tax_totals[0] is model.tax_totals[0]          # même objet : aucune lecture divergente
    assert CHECKS["BR-45"](model) == []
    second = model.tax_totals[0].subtotals[1]
    second.taxable_amount = None
    errors = CHECKS["BR-45"](model)
    assert _ids(errors) == ["BR-45"] and errors[0].line == second.source_line and errors[0].bt == "BT-116"
    assert errors[0].xml_tag == f"{ROOT}/cac:TaxTotal[1]/cac:TaxSubtotal[2]/cbc:TaxableAmount"
    model.tax_totals[0].subtotals[0].taxable_amount = None
    assert len(CHECKS["BR-45"](model)) == 2                        # une violation par ventilation
    single = _credit_note()
    single.tax_totals[0].subtotals[0].taxable_amount = None
    assert CHECKS["BR-45"](single)[0].xml_tag == f"{ROOT}/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount"


@pytest.mark.parametrize("scheme, is_vat", [
    ("VAT", True), ("vat", True), (" Vat ", True), ("\tVAT\n", True),
    ("GST", False), ("V AT", False), ("", False), (None, False), ("VAT ", False),
])
def test_br47_br48_require_a_category_in_the_vat_scheme(scheme, is_vat):
    model = _credit_note()
    model.tax_totals[0].subtotals[0].category.tax_scheme_id = scheme
    for rule_id in ("BR-47", "BR-48"):
        errors = CHECKS[rule_id](model)
        assert _ids(errors) == ([] if is_vat else [rule_id])
        if not is_vat:
            assert errors[0].received_value == scheme


def test_br47_tests_the_existence_of_the_category_code():
    model = _credit_note()
    category = model.tax_totals[0].subtotals[0].category
    category.category_id = None                                    # élément absent
    errors = CHECKS["BR-47"](model)
    assert _ids(errors) == ["BR-47"] and errors[0].bt == "BT-118"
    assert errors[0].xml_tag == f"{ROOT}/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID"
    for present in ("", "S", "ZZ"):                                # présent, même vide ou inconnu
        category.category_id = present
        assert CHECKS["BR-47"](model) == []


def test_br48_requires_a_rate_except_for_category_o():
    model = _credit_note()
    category = model.tax_totals[0].subtotals[0].category
    category.percent_raw, category.percent = None, None
    errors = CHECKS["BR-48"](model)
    assert _ids(errors) == ["BR-48"] and errors[0].bt == "BT-119"
    assert errors[0].xml_tag == f"{ROOT}/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:Percent"
    for code in ("O", " O ", "\tO"):
        category.category_id = code
        assert CHECKS["BR-48"](model) == []
    for code in ("o", "OO", "", None, "E"):                        # seule la valeur exacte « O » dispense
        category.category_id = code
        assert _ids(CHECKS["BR-48"](model)) == ["BR-48"]
    category.category_id, category.percent_raw = "S", "0"          # un taux nul est un taux présent
    assert CHECKS["BR-48"](model) == []


def test_breakdown_rules_are_not_applicable_without_any_breakdown():
    model = _credit_note(tax_totals=[], all_tax_totals=[])
    for rule_id in ("BR-45", "BR-47", "BR-48"):
        assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == NOT_APPLICABLE
    multi = _multi()                                               # total sans ventilation : pas de contexte
    assert multi.tax_totals[1].subtotals == []
    multi.all_tax_totals = multi.tax_totals = [multi.tax_totals[1]]
    assert _scope_of("BR-45", multi) == NOT_APPLICABLE
    undetermined = _credit_note(all_tax_totals=None)
    with pytest.raises(ValueError, match="TAX_TOTALS_UNDETERMINED"):
        CHECKS["BR-45"](undetermined)


def test_parser_distinguishes_absent_and_empty_category_code():
    absent = parse_ubl_creditnote(str(FIX / "cn_r14_br47_code_categorie_absent.xml"))
    assert absent.tax_totals[0].subtotals[0].category.category_id is None
    empty = parse_ubl_creditnote(str(FIX / "cn_r14_br47_code_categorie_vide.xml"))
    assert empty.tax_totals[0].subtotals[0].category.category_id == ""
    valid = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert valid.tax_totals[0].subtotals[0].category.category_id == "S"
    assert valid.lines[0].tax_category.category_id == "S"


# ------------------------------------------------------------- Lot 3 — lignes

LINE_CASES = [
    ("BR-21", "line_id", "BT-126", "/cbc:ID"),
    ("BR-22", "credited_quantity", "BT-129", "/cbc:CreditedQuantity"),
    ("BR-24", "line_extension_amount", "BT-131", "/cbc:LineExtensionAmount"),
    ("BR-25", "item_name", "BT-153", "/cac:Item/cbc:Name"),
    ("BR-26", "price_amount", "BT-146", "/cac:Price/cbc:PriceAmount"),
]
LINE_RULES = tuple(case[0] for case in LINE_CASES)


@pytest.mark.parametrize("rule_id, attribute, bt, suffix", LINE_CASES, ids=LINE_RULES)
def test_line_rule_reports_each_faulty_line_with_its_position(rule_id, attribute, bt, suffix):
    model = _multi()
    assert len(model.lines) == 3 and CHECKS[rule_id](model) == []
    setattr(model.lines[1], attribute, None)
    errors = CHECKS[rule_id](model)
    assert _ids(errors) == [rule_id]
    assert (errors[0].bt, errors[0].line) == (bt, model.lines[1].source_line)
    assert errors[0].xml_tag == f"{ROOT}/cac:CreditNoteLine[2]{suffix}"
    for other in LINE_RULES:                                       # seule la règle de la donnée manquante
        if other != rule_id:
            assert CHECKS[other](model) == [], other
    setattr(model.lines[2], attribute, None)                       # une violation par ligne fautive
    both = CHECKS[rule_id](model)
    assert [e.line for e in both] == [model.lines[1].source_line, model.lines[2].source_line]
    assert both[1].xml_tag == f"{ROOT}/cac:CreditNoteLine[3]{suffix}"


@pytest.mark.parametrize("value, blank", [
    (None, True), ("", True), (" ", True), ("\t\r\n", True),
    ("1", False), (" ", False), (" A ", False),
])
def test_br21_br25_follow_normalize_space(value, blank):
    for rule_id, attribute in (("BR-21", "line_id"), ("BR-25", "item_name")):
        model = _credit_note()
        setattr(model.lines[0], attribute, value)
        assert _ids(CHECKS[rule_id](model)) == ([rule_id] if blank else [])


def test_line_presence_rules_accept_zero_and_negative_amounts():
    model = _credit_note()
    line = model.lines[0]
    for holder in (line.credited_quantity, line.line_extension_amount, line.price_amount):
        holder.raw_text = "0"
    for rule_id in ("BR-22", "BR-24", "BR-26"):
        assert CHECKS[rule_id](model) == []
    line.credited_quantity.raw_text = "-2"                        # quantité négative : présente
    assert CHECKS["BR-22"](model) == []


def test_line_rules_are_not_applicable_without_lines():
    model = _credit_note(lines=[])
    for rule_id in LINE_RULES:
        assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == NOT_APPLICABLE


def test_price_presence_boundary_between_xsd_and_rule(tmp_path):
    absent = parse_ubl_creditnote(str(FIX / "cn_r14_br26_prix_absent.xml"))
    assert absent.lines[0].price_amount is None and absent.lines[0].base_quantity is None
    zero = parse_ubl_creditnote(str(FIX / "cn_r14_lot3_prix_nul.xml"))
    assert zero.lines[0].price_amount is not None and zero.lines[0].price_amount.raw_text == "0.00"
    # cac:Price présent sans cbc:PriceAmount : rejet XSD, BR-26 non exécutée.
    base = (FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    line = '      <cbc:PriceAmount currencyID="EUR">100.00</cbc:PriceAmount>\n'
    assert base.count(line) == 1
    path = tmp_path / "cn_price_sans_montant.xml"
    path.write_text(base.replace(line, ""), encoding="utf-8")
    result = validate_document(str(path), output_dir=str(tmp_path))
    assert result.trace.xsd_status is XsdStatus.FAILED
    assert result.report["ruleset_used"] == [] and "BR-26" not in _rules(result.report)


# ------------------------------------------------------------ Lot 4 — période

def _location(path=ROOT + "/cac:InvoicePeriod", line=13, document_level=True, credit_note_line=None,
              direct_child_of_line=False):
    return XmlLocation(path=path, line=line, document_level=document_level,
                       credit_note_line=credit_note_line, direct_child_of_line=direct_child_of_line)


def _period(start, end, **location):
    return DocumentPeriod(start_date=start, end_date=end, source_line=location.get("line", 13),
                          location=_location(**location))


@pytest.mark.parametrize("start, end, violated", [
    ("2026-03-10", "2026-03-01", True), ("2026-03-10", "2026-03-09", True), ("2027-01-01", "2026-12-31", True),
    ("2026-03-10", "2026-03-10", False), ("2026-03-01", "2026-03-15", False),
    ("2026-03-10", None, False), (None, "2026-03-01", False), (None, None, False),
    ("2026-03-10Z", "2026-03-09Z", True), ("2026-03-10Z", "2026-03-10Z", False),
    # 10 mars +02:00 commence avant le 10 mars Z ; 10 mars -05:00 commence après.
    ("2026-03-10Z", "2026-03-10+02:00", True), ("2026-03-10Z", "2026-03-10-05:00", False),
    (" 2026-03-10 ", "\t2026-03-01\n", True),
])
def test_br29_end_date_is_not_before_start_date(start, end, violated):
    model = _credit_note(all_periods=[_period(start, end)])
    errors = CHECKS["BR-29"](model)
    assert _ids(errors) == (["BR-29"] if violated else [])
    assert _scope_of("BR-29", model) == EVALUATED
    if violated:
        assert (errors[0].line, errors[0].bt) == (13, "BT-74")
        assert errors[0].xml_tag == f"{ROOT}/cac:InvoicePeriod/cbc:EndDate"
        assert errors[0].received_value == end.strip()


@pytest.mark.parametrize("start, end, motif", [
    ("2026-03-10Z", "2026-03-10", "FUSEAU_HORAIRE_AMBIGU"),
    ("2026-03-10", "2026-03-09+01:00", "FUSEAU_HORAIRE_AMBIGU"),
    ("10/03/2026", "2026-03-09", "VALEUR_ILLISIBLE"),
])
def test_br29_is_not_evaluable_when_the_comparison_is_ambiguous(start, end, motif):
    """Une seule date avec fuseau : le résultat dépend du fuseau implicite du
    moteur ; la règle n'émet rien et n'est pas comptée comme évaluée."""
    model = _credit_note(all_periods=[_period(start, end)])
    assert CHECKS["BR-29"](model) == []
    assert _scope_of("BR-29", model) == (cn_rules.SCOPE_NOT_EVALUABLE, motif)


def test_br29_context_follows_the_schematron_priority():
    """Chaque période du document est contrôlée, sauf la période portée
    directement par une ligne d'avoir : dans les artefacts officiels, une règle
    antérieure du même pattern (BR-30, non livrée) la prend en charge."""
    assert _scope_of("BR-29", _credit_note()) == NOT_APPLICABLE and CHECKS["BR-29"](_credit_note()) == []
    bad = ("2026-03-20", "2026-03-10")
    first = _period("2026-03-01", "2026-03-31", path=ROOT + "/cac:InvoicePeriod[1]", line=10)
    second = _period(*bad, path=ROOT + "/cac:InvoicePeriod[2]", line=14)
    of_line = _period(*bad, path=ROOT + "/cac:CreditNoteLine[2]/cac:InvoicePeriod", line=160,
                      document_level=False, credit_note_line=2, direct_child_of_line=True)
    nested = _period(*bad, path=ROOT + "/cac:CreditNoteLine[2]/cac:SubCreditNoteLine/cac:InvoicePeriod", line=170,
                     document_level=False, credit_note_line=2)
    errors = CHECKS["BR-29"](_credit_note(all_periods=[first, second, of_line, nested]))
    assert [e.line for e in errors] == [14, 170]                   # 2e période du document et période imbriquée
    assert errors[0].xml_tag == f"{ROOT}/cac:InvoicePeriod[2]/cbc:EndDate"
    only_line = _credit_note(all_periods=[of_line])                # seule une période de ligne : hors contexte
    assert CHECKS["BR-29"](only_line) == [] and _scope_of("BR-29", only_line) == NOT_APPLICABLE
    # Une période ambiguë rend toute la règle non évaluable : aucune violation partielle.
    ambiguous = _credit_note(all_periods=[_period("2026-03-01Z", "2026-03-31"), second])
    assert CHECKS["BR-29"](ambiguous) == [] and _scope_of("BR-29", ambiguous)[0] == cn_rules.SCOPE_NOT_EVALUABLE
    with pytest.raises(ValueError, match="PERIODS_UNDETERMINED"):
        CHECKS["BR-29"](_credit_note(all_periods=None))


def test_parser_reads_every_period_with_its_location():
    two = parse_ubl_creditnote(str(FIX / "cn_r14_occ_deux_periodes_document.xml"))
    assert [p.location.path for p in two.all_periods] == [
        f"{ROOT}/cac:InvoicePeriod[1]", f"{ROOT}/cac:InvoicePeriod[2]"]
    assert two.period is two.all_periods[0] and all(p.location.document_level for p in two.all_periods)
    of_line = parse_ubl_creditnote(str(FIX / "cn_r14_br29_periode_ligne_incoherente.xml"))
    location = of_line.all_periods[0].location
    assert (location.direct_child_of_line, location.credit_note_line, location.document_level) == (True, 1, False)
    assert of_line.period is None


# ------------------------------------------------------ Lot 4 — devise de TVA

def test_br53_requires_a_tax_total_in_the_tax_currency():
    multi = _multi()
    assert multi.tax_currency_code == "USD" and CHECKS["BR-53"](multi) == []
    assert [t.tax_amount.currency_id for t in multi.tax_totals] == ["EUR", "USD"]
    multi.all_tax_totals = multi.tax_totals = multi.tax_totals[:1]  # plus de total en USD
    errors = CHECKS["BR-53"](multi)
    assert _ids(errors) == ["BR-53"] and errors[0].received_value == "USD"
    assert errors[0].xml_tag == f"{ROOT}/cbc:TaxCurrencyCode" and errors[0].line == multi.xml_lines["tax_currency_code"]
    for raw in ("usd", "USD ", " USD", "", "EU"):                  # comparaison exacte avec currencyID
        model = _multi()
        model.tax_currency_code = raw
        assert _ids(CHECKS["BR-53"](model)) == ["BR-53"], repr(raw)
    same = _credit_note(tax_currency_code="EUR")
    assert CHECKS["BR-53"](same) == [] and _scope_of("BR-53", same) == EVALUATED
    absent = _credit_note()
    assert absent.tax_currency_code is None
    assert CHECKS["BR-53"](absent) == [] and _scope_of("BR-53", absent) == NOT_APPLICABLE


def test_br53_accepts_a_tax_total_carried_by_a_line():
    """« //cac:TaxTotal » : le montant en devise de TVA peut être porté par un
    total de TVA de ligne ; il est lu, la règle est satisfaite."""
    model = parse_ubl_creditnote(str(FIX / "cn_r14_occ_tva_de_ligne_dans_la_devise_de_tva.xml"))
    assert model.tax_currency_code == "USD"
    assert [t.tax_amount.currency_id for t in model.tax_totals] == ["EUR"]
    assert [(t.tax_amount.currency_id, t.location.credit_note_line) for t in model.all_tax_totals] == [
        ("EUR", None), ("USD", 1)]
    assert CHECKS["BR-53"](model) == []
    model.all_tax_totals = model.tax_totals                        # sans le total de ligne : violation
    assert _ids(CHECKS["BR-53"](model)) == ["BR-53"]


# ------------------------------------------------------- Lot 4 — paiement

def _means(code="30", ids=("REF",), account_id="FR76", present=True, line=70):
    return PaymentMeans(code_raw=code, payment_ids=list(ids), payee_account_present=present,
                        payee_account_id=account_id if present else None, payee_account_line=line + 3,
                        source_line=line)


def _paid(*means, **overrides):
    """Avoir de référence portant ces moyens de paiement (listes globales cohérentes)."""
    return _credit_note(
        payment_means=list(means),
        all_payment_ids=[value for m in means for value in m.payment_ids],
        all_payment_means_codes=[m.code_raw for m in means if m.code_raw is not None],
        **overrides)


def test_parser_reads_payment_means_and_raw_currencies():
    valid = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert valid.payment_means == [] and valid.all_payment_ids == [] and valid.all_payment_means_codes == []
    assert valid.tax_currency_code is None and valid.document_currency_code == "EUR"
    assert CreditNote().payment_means is None                     # non déterminé ≠ aucun
    paid = parse_ubl_creditnote(str(FIX / "cn_r14_lot4_virement_et_periode_valides.xml"))
    means = paid.payment_means[0]
    assert (means.code_raw, means.payment_ids, means.payee_account_present) == ("30", ["AV-2026-0042"], True)
    assert means.payee_account_id == "FR7630006000011234567890189"
    assert means.location.path == f"{ROOT}/cac:PaymentMeans" and means.payee_account_line > means.source_line
    no_id = parse_ubl_creditnote(str(FIX / "cn_r14_br50_compte_sans_identifiant.xml")).payment_means[0]
    assert no_id.payee_account_present is True and no_id.payee_account_id is None
    no_account = parse_ubl_creditnote(str(FIX / "cn_r14_br50_virement_sans_compte.xml")).payment_means[0]
    assert no_account.payee_account_present is False and no_account.payee_account_line is None
    two = parse_ubl_creditnote(str(FIX / "cn_r14_lot4_erreurs_multiples.xml"))
    assert [m.code_raw for m in two.payment_means] == ["30", "999"] == two.all_payment_means_codes
    assert two.all_payment_ids == ["REF-A", "REF-B"] and two.tax_currency_code == "GBP"
    assert [m.location.path for m in two.payment_means] == [f"{ROOT}/cac:PaymentMeans[1]", f"{ROOT}/cac:PaymentMeans[2]"]


@pytest.mark.parametrize("rule_id, field, code", [
    ("BR-50", "payment_means", "PAYMENT_MEANS_UNDETERMINED"),
    ("BR-CL-16", "payment_means", "PAYMENT_MEANS_UNDETERMINED"),
    ("UBL-SR-44", "all_payment_ids", "PAYMENT_IDS_UNDETERMINED"),
    ("UBL-SR-47", "all_payment_means_codes", "PAYMENT_MEANS_CODES_UNDETERMINED"),
])
def test_payment_rules_refuse_an_undetermined_model(rule_id, field, code):
    with pytest.raises(ValueError, match=code):
        CHECKS[rule_id](_credit_note(**{field: None}))


def test_br50_applies_to_the_account_of_a_credit_transfer():
    for account_id in (None, "", "  ", "\t"):
        errors = CHECKS["BR-50"](_paid(_means(account_id=account_id)))
        assert _ids(errors) == ["BR-50"] and (errors[0].line, errors[0].bt) == (73, "BT-84")
        assert errors[0].xml_tag == f"{ROOT}/cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID"
    assert _ids(CHECKS["BR-50"](_paid(_means(code="58", account_id=None)))) == ["BR-50"]
    assert CHECKS["BR-50"](_paid(_means(account_id=" "))) == []
    # Hors contexte : pas de compte, ou code autre que 30 / 58 (comparaison exacte).
    for means in (_means(present=False), _means(code="42", account_id=None), _means(code=" 30", account_id=None),
                  _means(code="030", account_id=None)):
        model = _paid(means)
        assert CHECKS["BR-50"](model) == [] and _scope_of("BR-50", model) == NOT_APPLICABLE
    assert _scope_of("BR-50", _paid()) == NOT_APPLICABLE
    second = CHECKS["BR-50"](_paid(_means(), _means(account_id=None, line=80)))
    assert [e.line for e in second] == [83]                        # le second moyen de paiement, pas le premier
    assert second[0].xml_tag == f"{ROOT}/cac:PaymentMeans[2]/cac:PayeeFinancialAccount/cbc:ID"


def test_ubl_sr_44_allows_one_distinct_payment_reference():
    check = CHECKS["UBL-SR-44"]
    assert check(_paid()) == [] and check(_paid(_means(ids=()))) == []
    assert check(_paid(_means(ids=("A", "A")), _means(ids=("A",)))) == []
    errors = check(_paid(_means(ids=("A",)), _means(ids=("B", "A"))))
    assert _ids(errors) == ["UBL-SR-44"] and errors[0].received_value == "« A », « B »"
    # Égalité de chaînes exacte (comme `. = .`) : « A » et « A » suivi d'un espace diffèrent.
    assert _ids(check(_paid(_means(ids=("A", "A "))))) == ["UBL-SR-44"]
    assert _scope_of("UBL-SR-44", _paid()) == EVALUATED


def test_ubl_sr_47_requires_the_same_payment_means_code():
    check = CHECKS["UBL-SR-47"]
    assert check(_paid(_means(), _means())) == []
    errors = check(_paid(_means(code="30"), _means(code="58"), _means(code="30")))
    assert _ids(errors) == ["UBL-SR-47"] and errors[0].received_value == "« 30 », « 58 »"
    assert _ids(check(_paid(_means(code="30"), _means(code="30 ")))) == ["UBL-SR-47"]


# -------------------------------------------------- Lot 4 — listes de codes

def test_code_lists_are_the_values_of_the_official_assertions():
    assert len(cn_rules.CODE_LIST_BR_CL_16) == 84 and {"1", "30", "58", "70", "74", "98", "ZZZ"} <= cn_rules.CODE_LIST_BR_CL_16
    assert not {"0", "71", "72", "73", "79", "90", "99", "ZZ", ""} & cn_rules.CODE_LIST_BR_CL_16
    assert cn_rules.CODE_LIST_BR_CL_18 == frozenset({"AE", "L", "M", "E", "S", "Z", "G", "O", "K", "B"})
    assert set(cn_rules.CODE_LISTS) == {
        "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305"}
    assert get_ruleset(RULESET).code_list_refs == tuple(cn_rules.CODE_LISTS)
    for code_list_id, values in cn_rules.CODE_LISTS.items():
        assert dispatcher.AVAILABLE_CODE_LISTS[code_list_id] is values
    assert dispatcher.available_code_list_ids()[:3] == (           # listes historiques AIFE en tête, inchangées
        "ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES")
    # R16-b, lot 4 — attendu actualisé (avant : « available_code_list_ids()[3:] == tuple(cn_rules.CODE_LISTS) ») : les deux
    # listes de l'avoir gardent leur place ; les quatre listes CEN des règles Peppol de listes de codes de la facture
    # les suivent.
    assert dispatcher.available_code_list_ids()[3:5] == tuple(cn_rules.CODE_LISTS)
    # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à « …BR_CL_24_MIME ») : les sept listes nouvelles des
    # règles de listes de codes du noyau CEN de la facture Peppol suivent ; les deux listes de l'avoir, que ces règles
    # lisent aussi, ne sont exposées qu'une fois, à leur place.
    # R18, lot 5 — attendu actualisé (avant : « [5:] », ces onze listes fermaient la liste exposée) : « [5:16] » — les sept
    # listes de codes de la facture CII D16B (autre ruleset, constantes propres) les suivent.
    assert dispatcher.available_code_list_ids()[5:16] == (
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
        "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
        "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
        "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
        "EN16931_1_3_16_BR_CL_17_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
        "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21",)


@pytest.mark.parametrize("code, valid", [
    ("30", True), ("1", True), ("ZZZ", True), (" 30 ", True), ("\t58\n", True),
    ("999", False), ("0", False), ("zzz", False), ("", False), ("  ", False), ("3 0", False), ("30 58", False),
    ("71", False), (" 30", False),
])
def test_br_cl_16_payment_means_code(code, valid):
    model = _paid(_means(code=code, present=False))
    errors = CHECKS["BR-CL-16"](model)
    assert _ids(errors) == ([] if valid else ["BR-CL-16"])
    if not valid:
        assert errors[0].received_value == code and errors[0].bt == "BT-81"
        assert errors[0].xml_tag == f"{ROOT}/cac:PaymentMeans/cbc:PaymentMeansCode"
    assert _scope_of("BR-CL-16", model) == EVALUATED and _scope_of("BR-CL-16", _paid()) == NOT_APPLICABLE


@pytest.mark.parametrize("code, valid", [
    ("S", True), ("AE", True), ("O", True), (" E ", True), ("B", True),
    ("X", False), ("s", False), ("", False), ("S E", False), ("VAT", False),
])
def test_br_cl_18_item_tax_category_code(code, valid):
    model = _multi()
    occurrence = model.classified_tax_category_codes[1]
    assert occurrence.location.credit_note_line == 2
    occurrence.code = code
    errors = CHECKS["BR-CL-18"](model)
    assert _ids(errors) == ([] if valid else ["BR-CL-18"])
    if not valid:
        assert errors[0].received_value == code and errors[0].line == occurrence.location.line
        assert errors[0].xml_tag == f"{ROOT}/cac:CreditNoteLine[2]/cac:Item/cac:ClassifiedTaxCategory/cbc:ID"


def test_br_cl_18_context_is_every_item_category_code_element():
    model = _credit_note()
    model.classified_tax_category_codes[0].code = None            # cbc:ID absent : pas de contexte
    assert CHECKS["BR-CL-18"](model) == [] and _scope_of("BR-CL-18", model) == NOT_APPLICABLE
    assert _scope_of("BR-CL-18", _credit_note(classified_tax_category_codes=[])) == NOT_APPLICABLE
    # Le code de la ventilation de TVA n'est pas l'objet de BR-CL-18 (BR-CL-17, hors périmètre).
    other = _credit_note()
    other.tax_category_codes[0].code = "X"
    other.tax_totals[0].subtotals[0].category.category_id = "X"
    assert CHECKS["BR-CL-18"](other) == []
    # Un article peut porter plusieurs catégories : chacune est contrôlée.
    two = parse_ubl_creditnote(str(FIX / "cn_r14_occ_deux_categories_article.xml"))
    assert [o.code for o in two.classified_tax_category_codes] == ["S", "X"]
    errors = CHECKS["BR-CL-18"](two)
    assert _ids(errors) == ["BR-CL-18"]
    assert errors[0].xml_tag == f"{ROOT}/cac:CreditNoteLine/cac:Item/cac:ClassifiedTaxCategory[2]/cbc:ID"
    with pytest.raises(ValueError, match="TAX_CATEGORY_CODES_UNDETERMINED"):
        CHECKS["BR-CL-18"](_credit_note(classified_tax_category_codes=None))


# ------------------------------------------------------------ Lot 5 — calculs

def _totals(model, **amounts):
    for attribute, text in amounts.items():
        setattr(model.monetary_total, attribute, None if text is None else _amount(text))
    return model


@pytest.mark.parametrize("value, expected", [
    ("1.234", "1.23"), ("1.235", "1.24"), ("1.2349", "1.23"), ("0.005", "0.01"), ("0.004", "0.00"),
    # fn:round arrondit les demis vers +infini, y compris pour un montant négatif.
    ("-0.005", "0.00"), ("-1.235", "-1.23"), ("-1.2351", "-1.24"), ("-1.236", "-1.24"), ("-0.015", "-0.01"),
    ("200", "200.00"), ("-200.00", "-200.00"),
])
def test_round2_is_xpath_round_half_towards_positive_infinity(value, expected):
    assert cn_rules._round2(Decimal(value)) == Decimal(expected)


@pytest.mark.parametrize("lines, allowances, charges, exclusive, violated", [
    ("200.00", None, None, "200.00", False),          # sans remise ni charge : égalité exacte
    ("200.00", None, None, "200", False),
    ("200.00", None, None, "200.01", True),
    ("200.004", None, None, "200.00", True),          # sans remise ni charge : aucun arrondi
    ("200.00", "10.00", None, "190.00", False),
    ("200.00", None, "5.00", "205.00", False),
    ("200.00", "10.00", "5.00", "195.00", False),
    ("200.00", "10.00", "5.00", "205.00", True),      # charges et remises inversées
    ("200.004", "0", None, "200.00", False),          # avec un total déclaré : arrondi à 2 décimales
    ("200.005", "0", None, "200.01", False),
    ("200.005", "0", None, "200.00", True),
    ("-200.00", "-10.00", None, "-190.00", False),    # avoir à montants négatifs : signes conservés
    ("-200.00", None, None, "200.00", True),
])
def test_br_co_13_total_without_vat(lines, allowances, charges, exclusive, violated):
    model = _totals(_credit_note(), line_extension_amount=lines, allowance_total_amount=allowances,
                    charge_total_amount=charges, tax_exclusive_amount=exclusive)
    errors = CHECKS["BR-CO-13"](model)
    assert _ids(errors) == (["BR-CO-13"] if violated else [])
    if violated:
        error = errors[0]
        assert error.bt == "BT-109" and error.line == model.monetary_total.source_line
        assert error.received_value == exclusive and error.expected_value is not None
        assert error.xml_tag == f"{ROOT}/cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount"


@pytest.mark.parametrize("attribute", ["tax_exclusive_amount", "line_extension_amount"])
def test_br_co_13_is_violated_when_an_operand_is_absent(attribute):
    """Assertion officielle : xs:decimal d'un élément absent rend l'égalité
    fausse — la règle est violée, sans valeur recalculée."""
    model = _totals(_credit_note(), **{attribute: None})
    errors = CHECKS["BR-CO-13"](model)
    assert _ids(errors) == ["BR-CO-13"] and errors[0].expected_value is None
    assert _scope_of("BR-CO-13", model) == EVALUATED
    without_total = _credit_note(monetary_total=None)
    assert CHECKS["BR-CO-13"](without_total) == [] and _scope_of("BR-CO-13", without_total) == NOT_APPLICABLE


@pytest.mark.parametrize("exclusive, tax, inclusive, violated", [
    ("200.00", "40.00", "240.00", False), ("200.00", "40.00", "240", False),
    ("200.00", "40.00", "240.01", True), ("200.00", "40.004", "240.00", False),
    ("200.00", "40.005", "240.01", False), ("200.00", "40.005", "240.00", True),
    ("-200.00", "-40.00", "-240.00", False), ("-200.00", "-40.00", "240.00", True),
    ("200.00", "0", "200.00", False),
])
def test_br_co_15_total_with_vat(exclusive, tax, inclusive, violated):
    model = _totals(_credit_note(), tax_exclusive_amount=exclusive, tax_inclusive_amount=inclusive)
    model.tax_totals[0].tax_amount = _amount(tax)
    errors = CHECKS["BR-CO-15"](model)
    assert _ids(errors) == (["BR-CO-15"] if violated else [])
    if violated:
        assert errors[0].bt == "BT-112" and errors[0].received_value == inclusive
        assert errors[0].xml_tag == f"{ROOT}/cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount"


def test_br_co_15_requires_exactly_one_document_level_tax_total_in_the_document_currency():
    multi = _multi()                                              # EUR (document) et USD (comptabilisation)
    assert multi.document_currency_code == "EUR" and CHECKS["BR-CO-15"](multi) == []
    none = _multi()
    none.tax_totals = none.tax_totals[1:]                         # seul le total en USD reste
    assert _ids(CHECKS["BR-CO-15"](none)) == ["BR-CO-15"]
    two = _credit_note()
    two.tax_totals = two.tax_totals + [dataclasses.replace(two.tax_totals[0])]
    assert _ids(CHECKS["BR-CO-15"](two)) == ["BR-CO-15"]
    # Un total de TVA de ligne dans la devise du document ne compte pas : le chemin de
    # l'assertion est relatif à la racine (cac:TaxTotal de niveau document).
    line_total = parse_ubl_creditnote(str(FIX / "cn_r14_occ_tva_de_ligne_ventilation_incomplete.xml"))
    assert len(line_total.all_tax_totals) == 2 and len(line_total.tax_totals) == 1
    assert CHECKS["BR-CO-15"](line_total) == []
    for raw in ("eur", "EUR ", ""):                                # comparaison exacte avec currencyID
        assert _ids(CHECKS["BR-CO-15"](_credit_note(document_currency_code=raw))) == ["BR-CO-15"], repr(raw)
    absent = _credit_note(document_currency_code=None)            # signalé par BR-05
    assert CHECKS["BR-CO-15"](absent) == [] and _scope_of("BR-CO-15", absent) == NOT_APPLICABLE
    for attribute in ("tax_inclusive_amount", "tax_exclusive_amount"):
        errors = CHECKS["BR-CO-15"](_totals(_credit_note(), **{attribute: None}))
        assert _ids(errors) == ["BR-CO-15"] and errors[0].expected_value is None


@pytest.mark.parametrize("taxable, rate, tax, violated", [
    ("200.00", "20", "40.00", False),
    ("200.00", "20", "40.99", False), ("200.00", "20", "39.01", False),   # écart < 1
    ("200.00", "20", "41.00", True), ("200.00", "20", "39.00", True),     # écart = 1 : bornes strictes
    ("200.00", "20", "50.00", True),
    ("-200.00", "20", "-40.00", False), ("-200.00", "20", "40.00", False),  # valeurs absolues
    ("200.00", "20", "-40.50", False), ("-200.00", "20", "-50.00", True),
    ("100.00", "5.5", "5.50", False), ("100.01", "5.5", "5.50", False), ("1000.00", "5.5", "56.10", True),
    ("200.00", "0", "0.00", False),
])
def test_br_s_09_vat_amount_of_a_standard_rated_breakdown(taxable, rate, tax, violated):
    model = _credit_note()
    subtotal = model.tax_totals[0].subtotals[0]
    subtotal.taxable_amount, subtotal.tax_amount = _amount(taxable), _amount(tax)
    subtotal.category.percent_raw, subtotal.category.percent = rate, Decimal(rate)
    errors = CHECKS["BR-S-09"](model)
    assert _ids(errors) == (["BR-S-09"] if violated else [])
    if violated:
        error = errors[0]
        assert error.bt == "BT-117" and error.line == subtotal.source_line and error.received_value == tax
        assert error.xml_tag == f"{ROOT}/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount"


def test_br_s_09_context_and_absent_operands():
    model = _credit_note()
    subtotal = model.tax_totals[0].subtotals[0]
    assert _scope_of("BR-S-09", model) == EVALUATED
    subtotal.taxable_amount = None                                # opérande absent → violation
    errors = CHECKS["BR-S-09"](model)
    assert _ids(errors) == ["BR-S-09"] and errors[0].expected_value is None
    subtotal.taxable_amount = _amount("200.00")
    subtotal.category.percent_raw, subtotal.category.percent = None, None
    assert _ids(CHECKS["BR-S-09"](model)) == ["BR-S-09"]
    # Hors contexte : catégorie autre que S, régime autre que VAT, « s » minuscule.
    for code, scheme in (("E", "VAT"), ("S", "GST"), ("s", "VAT"), (None, "VAT"), ("", "VAT")):
        other = _credit_note()
        category = other.tax_totals[0].subtotals[0].category
        category.category_id, category.tax_scheme_id = code, scheme
        other.tax_totals[0].subtotals[0].tax_amount = _amount("999.00")
        assert CHECKS["BR-S-09"](other) == [] and _scope_of("BR-S-09", other) == NOT_APPLICABLE
    spaced = _credit_note()
    spaced.tax_totals[0].subtotals[0].category.category_id = " S "
    spaced.tax_totals[0].subtotals[0].tax_amount = _amount("999.00")
    assert _ids(CHECKS["BR-S-09"](spaced)) == ["BR-S-09"]
    multi = _multi()                                              # seules les ventilations S, chacune séparément
    assert CHECKS["BR-S-09"](multi) == []
    multi.tax_totals[0].subtotals[1].tax_amount = _amount("999.00")       # ventilation non S
    assert CHECKS["BR-S-09"](multi) == []
    multi.tax_totals[0].subtotals[0].tax_amount = _amount("999.00")
    assert CHECKS["BR-S-09"](multi)[0].xml_tag == f"{ROOT}/cac:TaxTotal[1]/cac:TaxSubtotal[1]/cbc:TaxAmount"
    # Le total de TVA d'une ligne n'est pas dans le contexte « /*/cac:TaxTotal » de BR-S-09.
    line_total = parse_ubl_creditnote(str(FIX / "cn_r14_occ_tva_de_ligne_ventilation_incomplete.xml"))
    assert _ids(CHECKS["BR-S-09"](line_total)) == []


def test_unreadable_amount_is_a_technical_failure_not_a_violation():
    model = _credit_note()
    model.monetary_total.tax_exclusive_amount = MonetaryAmount(raw_text="abc", value=None)
    for rule_id in ("BR-CO-13", "BR-CO-15"):
        with pytest.raises(ValueError, match="AMOUNT_UNREADABLE"):
            CHECKS[rule_id](model)
    other = _credit_note()
    other.tax_totals[0].subtotals[0].tax_amount = MonetaryAmount(raw_text="abc", value=None)
    with pytest.raises(ValueError, match="AMOUNT_UNREADABLE"):
        CHECKS["BR-S-09"](other)


def _category(code, scheme="VAT"):
    return TaxCategoryOccurrence(code=code, scheme=scheme, location=_location(path=ROOT + "/x", line=5))


def test_br_e_01_exempt_category_requires_exactly_one_exempt_breakdown():
    check = CHECKS["BR-E-01"]
    valid = _credit_note()
    assert check(valid) == [] and _scope_of("BR-E-01", valid) == NOT_APPLICABLE     # aucune catégorie E
    multi = _multi()                                                                # article E + une ventilation E
    assert check(multi) == [] and _scope_of("BR-E-01", multi) == EVALUATED
    article = _credit_note(classified_tax_category_codes=[_category("E")])          # article E, sans ventilation E
    errors = check(article)
    assert _ids(errors) == ["BR-E-01"] and (errors[0].received_value, errors[0].expected_value) == ("0", "1")
    allowance = _credit_note()                                                       # remise ou charge E
    allowance.tax_category_codes = allowance.tax_category_codes + [_category(" E ", "vat")]
    assert _ids(check(allowance)) == ["BR-E-01"]
    two = _multi()                                                                   # deux ventilations E
    exempt = [s for s in two.tax_totals[0].subtotals if s.category.category_id == "E"][0]
    two.tax_totals[0].subtotals.append(dataclasses.replace(exempt))
    errors = check(two)
    assert _ids(errors) == ["BR-E-01"] and errors[0].received_value == "2"
    for code, scheme in (("E", "GST"), ("e", "VAT"), ("EE", "VAT"), (None, "VAT")):  # pas une catégorie E
        other = _credit_note(classified_tax_category_codes=[_category(code, scheme)])
        assert check(other) == [] and _scope_of("BR-E-01", other) == NOT_APPLICABLE
    with pytest.raises(ValueError, match="TAX_CATEGORY_CODES_UNDETERMINED"):
        check(_credit_note(tax_category_codes=None))


def test_parser_collects_every_tax_category_of_the_document():
    valid = parse_ubl_creditnote(str(FIX / "cn_en16931_valide.xml"))
    assert [(o.code, o.scheme) for o in valid.tax_category_codes] == [("S", "VAT")]
    assert [(o.code, o.scheme) for o in valid.classified_tax_category_codes] == [("S", "VAT")]
    multi = _multi()                                              # deux ventilations + remise et charge ; trois articles
    assert len(multi.tax_category_codes) == 4 and len(multi.classified_tax_category_codes) == 3
    assert ("E", "VAT") in [(o.code, o.scheme) for o in multi.tax_category_codes]
    assert [o.location.credit_note_line for o in multi.classified_tax_category_codes] == [1, 2, 3]
    assert CreditNote().tax_category_codes is None and CreditNote().classified_tax_category_codes is None
    article = parse_ubl_creditnote(str(FIX / "cn_r14_bre01_article_exonere_sans_ventilation.xml"))
    assert [(o.code, o.scheme) for o in article.classified_tax_category_codes] == [("E", "VAT")]


def test_negative_credit_note_amounts_keep_their_sign_and_pass(tmp_path):
    report = _run("cn_r14_lot5_montants_negatifs.xml", tmp_path).report
    assert _rules(report) == [] and report["code_statut"] == 250
    model = parse_ubl_creditnote(str(FIX / "cn_r14_lot5_montants_negatifs.xml"))
    assert model.monetary_total.tax_inclusive_amount.value == Decimal("-240.00")       # aucune inversion de signe
    assert model.tax_totals[0].subtotals[0].tax_amount.value == Decimal("-40.00")
    assert model.lines[0].credited_quantity.value == Decimal("-2")


# ---------------------------------------- Occurrences répétables (pipeline réel)

def test_breakdown_of_a_line_level_tax_total_is_checked(tmp_path):
    """Contexte « cac:TaxTotal/cac:TaxSubtotal » : le total de TVA porté par une
    ligne d'avoir est lu et contrôlé, pas seulement ceux de l'en-tête."""
    report = _run("cn_r14_occ_tva_de_ligne_ventilation_incomplete.xml", tmp_path).report
    assert _rules(report) == ["BR-45", "BR-48"]
    for entry in report["erreurs"]:
        assert entry["balise_xml"].startswith(f"{ROOT}/cac:CreditNoteLine/cac:TaxTotal/cac:TaxSubtotal/")
        assert "ligne d'avoir n° 1" in entry["message"]


def test_violations_carried_by_non_first_occurrences_are_all_reported(tmp_path):
    report = _run("cn_r14_occ_erreurs_multiples.xml", tmp_path).report
    assert _rules(report) == ["BR-45", "BR-29", "BR-50", "BR-CL-18"]
    by_rule = {e["regle"]: e for e in report["erreurs"]}
    assert by_rule["BR-29"]["balise_xml"] == f"{ROOT}/cac:InvoicePeriod[2]/cbc:EndDate"
    assert by_rule["BR-50"]["balise_xml"] == f"{ROOT}/cac:PaymentMeans[2]/cac:PayeeFinancialAccount/cbc:ID"
    assert by_rule["BR-CL-18"]["balise_xml"].endswith("/cac:ClassifiedTaxCategory[2]/cbc:ID")
    assert by_rule["BR-45"]["balise_xml"].startswith(f"{ROOT}/cac:CreditNoteLine/cac:TaxTotal/")
    assert all(isinstance(e["ligne"], int) for e in report["erreurs"])
    assert report["portee_validation"]["violations"] == 4


def test_line_period_is_outside_the_context_of_br29_through_the_pipeline(tmp_path):
    report = _run("cn_r14_br29_periode_ligne_incoherente.xml", tmp_path).report
    assert _rules(report) == [] and report["code_statut"] == 250
    detail = {d["regle"]: d for d in report["portee_validation"]["detail_non_evaluees"]}
    assert detail["BR-29"]["statut"] == "NON_APPLICABLE"


def test_absent_operand_is_reported_by_the_presence_rule_and_by_the_calculation_rule(tmp_path):
    report = _run("cn_r14_br13_total_ht_absent.xml", tmp_path).report
    assert _rules(report) == ["BR-13", "BR-CO-13", "BR-CO-15"]
    for rule_id in ("BR-CO-13", "BR-CO-15"):
        entry = [e for e in report["erreurs"] if e["regle"] == rule_id][0]
        assert "valeur_attendue" not in entry                      # aucune valeur recalculée inventée


def test_ambiguous_period_is_published_as_not_evaluated(tmp_path):
    report = _run("cn_r14_br29_fuseau_horaire_ambigu.xml", tmp_path).report
    assert _rules(report) == [] and report["code_statut"] == 250
    detail = {d["regle"]: d for d in report["portee_validation"]["detail_non_evaluees"]}
    assert detail["BR-29"]["statut"] == "NON_EVALUABLE" and detail["BR-29"]["motif"] == "FUSEAU_HORAIRE_AMBIGU"
    assert "fuseau" in detail["BR-29"]["explication"]
