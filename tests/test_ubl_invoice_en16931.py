# -*- coding: utf-8 -*-
"""R15 — support technique du profil EN16931_CORE_UBL_INVOICE.

Détection par marqueur exact, politique de déclaration de version, schéma
OASIS UBL 2.1 Invoice, lecture du document (modèle UblInvoice). À l'étape R15
le profil s'arrêtait au niveau PARSED, sans aucune règle. Depuis R16-a (lot 1)
le ruleset EN16931_CORE_INVOICE exécute un premier lot de règles : les attendus
de ce fichier qui fixaient « plafond PARSED / aucune règle / conformité non
évaluée » pour un document de structure correcte sont actualisés (niveau
SEMANTIC_RULES, ruleset exécuté, conformité sur le périmètre livré) ; les
règles elles-mêmes sont testées dans tests/test_invoice_rules.py. Le service
historique AIFE BASE reste inchangé : la même facture donne, selon le point
d'entrée, le résultat AIFE historique ou le résultat du profil EN 16931, sans
exécution croisée.

Fixtures : tests/fixtures/invoice_en16931/ (synthétiques, données fictives),
transposées des fixtures techniques de l'avoir ; catalogue
CATALOGUE_FIXTURES_INVOICE_EN16931.csv.
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

import pipeline.validator as validator
from models.credit_note import AllowanceCharge, CreditNote, CreditNoteLine
from models.ubl_invoice import UblAllowanceCharge, UblInvoice, UblInvoiceLine
from parsers.ubl_invoice_parser import InvoiceParsingError, parse_ubl_invoice
from pipeline import parser_resolver
from pipeline.parser_resolver import PARSER_BINDINGS, PROFILE_PARSER_IDS, resolve_parser
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import detect_document
from profiles.models import (
    DetectionReason,
    DocumentType,
    MarkerMatchMode,
    MarkerType,
    ProfileStatus,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
)
from profiles.registry import get_profile, list_profiles, load_resource_inventory
from profiles.resolution_context import (
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    UBL_VERSION_POLICY_PROFILE_IDS,
    ValidationTargetContext,
)
from rules import dispatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
INVOICE_WITHOUT_PROFILE = PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"
PROFILE_ID = "EN16931_CORE_UBL_INVOICE"
CN_PROFILE_ID = "EN16931_CORE_UBL_CREDITNOTE"
XSD_PATH = "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd"
XSD_SHA256 = "40fae8cb436f3a9506d7acce65ba162caef3b0bed4d5cbc0992b2153ded4edf4"
# 22 (R15) + 15 (R16-a lot 1) + 28 (R16-a lot 2) + 49 (R16-a lot 3) + 33 (R16-a lot 4) + 38 (R16-a lot 5)
# fixtures de règles inv_r16_* ; 65 jusqu'au lot 2, 114 jusqu'au lot 3, 147 jusqu'au lot 4.
# R16-a, clôture : + 8 fixtures de frontière inv_frontiere_* (185 jusqu'au lot 5).
EXPECTED_FIXTURE_COUNT = 193
RULESET = "EN16931_CORE_INVOICE"
# Implémentations des lots 1 à 5 de la facture (R16-a), dans l'ordre d'exécution.
INVOICE_IMPLEMENTATION_IDS = tuple("EN16931-INV." + rule_id for rule_id in (
    "BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11",
    "BR-12", "BR-13", "BR-14", "BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16",
    "BR-45", "BR-47", "BR-48", "BR-CO-18", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09",
    "BR-21", "BR-22", "BR-23", "BR-25", "BR-26", "BR-CO-11", "BR-CO-12",
    "BR-32", "BR-33", "BR-37", "BR-38", "BR-50"))
# R16-a, lot 5 : règles sans contexte dans une facture qui ne porte ni remise ni charge de niveau document, ni
# compte à créditer d'un virement (cas de la facture de référence) — appelées, jamais comptées comme évaluées.
LOT5_RULES_WITHOUT_CONTEXT = ("BR-32", "BR-33", "BR-37", "BR-38", "BR-50")


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _codes(report):
    return [e["code"] for e in report["erreurs"]]


class _Spies:
    """Compte les appels des parsers et des implémentations de règles."""

    def __init__(self, monkeypatch):
        self.parsers = {key: 0 for key in PARSER_BINDINGS}
        self.rules = {key: 0 for key in dispatcher.IMPLEMENTATION_BINDINGS}
        bindings = dict(PARSER_BINDINGS)
        for key, function in PARSER_BINDINGS.items():
            if function is not None:
                bindings[key] = self._count(self.parsers, key, function)
        monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
        rules = {key: self._count(self.rules, key, function)
                 for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()}
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", rules)

    @staticmethod
    def _count(counter, key, function):
        def spy(*args, **kwargs):
            counter[key] += 1
            return function(*args, **kwargs)
        return spy

    def rules_called(self):
        return {key for key, count in self.rules.items() if count}


# ============================================================
# Registre, marqueur, ressource
# ============================================================

def test_profile_is_declared_as_delivered_technical_support_only():
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED          # jamais SUPPORTED
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES       # R16-a lot 1 (R15 : PARSED)
    assert profile.syntax is SyntaxType.UBL and profile.syntax_version is SyntaxVersion.UBL_2_1
    assert profile.document_type is DocumentType.INVOICE
    assert profile.schema_ref == "EN16931_UBL_INVOICE_SCHEMA"
    assert profile.declared_rulesets == ("EN16931_CORE_INVOICE",)
    (marker,) = profile.detection_markers
    assert profile.required_marker_ids == (marker.marker_id,) == ("MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT",)
    assert marker.marker_type is MarkerType.CUSTOMIZATION_ID and marker.match_mode is MarkerMatchMode.EXACT
    assert marker.value == "urn:cen.eu:en16931:2017" and marker.source_version == "1.3.16"
    assert len(profile.normative_source_refs) == 2
    assert PROFILE_ID in INTERNAL_TARGET_CONTEXT_PROFILE_IDS and PROFILE_ID in UBL_VERSION_POLICY_PROFILE_IDS


def test_oasis_invoice_schema_is_inventoried_hashed_and_distinct_from_the_aife_schema():
    inventory = load_resource_inventory()
    descriptor = inventory.resources["EN16931_UBL_INVOICE_SCHEMA"]
    assert descriptor.enabled and descriptor.relative_path == XSD_PATH and descriptor.sha256 == XSD_SHA256
    assert hashlib.sha256((PROJECT_ROOT / XSD_PATH).read_bytes()).hexdigest() == XSD_SHA256
    descriptor.validate(PROJECT_ROOT)
    aife = inventory.resources["AIFE_BASE_INVOICE_SCHEMA"]
    assert aife.relative_path == "schemas/F1BASE_UBL-invoice-2.1.xsd" and aife.sha256 != XSD_SHA256


def test_the_other_planned_profiles_are_not_activated():
    activated = {p.profile_id for p in list_profiles()
                 if p.profile_status in (ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED)}
    # R15-b — attendu actualisé (avant : trois profils activés, PEPPOL_BIS_UBL_INVOICE PLANNED) : la facture
    # Peppol BIS est activée à son tour (support technique, plafond PARSED) ; les autres restent PLANNED.
    # R17 — attendu actualisé (avant : quatre profils activés, le profil CII PLANNED sous l'identifiant
    # CII_D22B_INVOICE) : la facture CII D16B est activée à son tour (support technique, plafond PARSED, cible
    # explicite obligatoire) ; les autres restent PLANNED.
    # R19 — attendu actualisé (avant : cinq profils activés, PEPPOL_BIS_UBL_CREDITNOTE PLANNED) : l'avoir Peppol BIS
    # est activé à son tour (support technique, plafond PARSED) ; les autres restent PLANNED.
    assert activated == {"AIFE_BASE_UBL_INVOICE", CN_PROFILE_ID, PROFILE_ID, "PEPPOL_BIS_UBL_INVOICE", "CII_D16B_INVOICE",
                         "PEPPOL_BIS_UBL_CREDITNOTE"}
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    assert get_profile("PEPPOL_BIS_UBL_INVOICE").profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R16-b lot 1 — attendu actualisé (avant : plafond PARSED) : sa composition de règles s'exécute.
    assert get_profile("PEPPOL_BIS_UBL_INVOICE").max_validation_level is ValidationLevel.SEMANTIC_RULES
    # R20, lot 1 — attendu actualisé (avant : plafond PARSED) : la composition de l'avoir Peppol s'exécute.
    assert get_profile("PEPPOL_BIS_UBL_CREDITNOTE").max_validation_level is ValidationLevel.SEMANTIC_RULES
    for planned in ("AIFE_FULL_UBL_INVOICE", "OASIS_UBL_INVOICE", "UBL_GENERIC_INVOICE"):
        assert get_profile(planned).profile_status is ProfileStatus.PLANNED, planned


# ============================================================
# Détection : marqueur exact, enfant direct, sans normalisation
# ============================================================

@pytest.mark.parametrize("name, expected_profile, expected_reason", [
    ("inv_en16931_valide.xml", PROFILE_ID, None),
    ("inv_en16931_valide_ubl_2_1.xml", PROFILE_ID, None),
    ("inv_en16931_multi_taux_remises_devises.xml", PROFILE_ID, None),
    ("inv_en16931_ubl_2_2.xml", PROFILE_ID, None),                      # version : politique distincte de la détection
    ("inv_marqueur_absent.xml", None, DetectionReason.UNKNOWN_PROFILE),
    ("inv_marqueur_vide.xml", None, DetectionReason.UNKNOWN_PROFILE),
    ("inv_marqueur_espaces.xml", None, DetectionReason.UNKNOWN_PROFILE),          # aucune normalisation
    ("inv_marqueur_casse_differente.xml", None, DetectionReason.UNKNOWN_PROFILE),  # sensible à la casse
    ("inv_marqueur_non_enfant_direct.xml", None, DetectionReason.UNKNOWN_PROFILE),
    # Valeur préfixée Peppol, sans identifiant de processus : jamais la facture EN 16931 (marqueur exact).
    # R15-b — attendu actualisé (avant : UNKNOWN_PROFILE) : le marqueur Peppol est désormais déclaré ; il est
    # reconnu seul, sans cbc:ProfileID : preuve partielle, profil non sélectionné.
    ("inv_marqueur_peppol.xml", None, DetectionReason.PROFILE_MARKERS_INSUFFICIENT),
    ("inv_marqueur_duplique.xml", None, DetectionReason.PROFILE_MARKERS_INSUFFICIENT),
])
def test_detection_by_exact_marker(name, expected_profile, expected_reason):
    detection = detect_document(FIX / name)
    assert detection.syntax is SyntaxType.UBL and detection.document_type is DocumentType.INVOICE
    assert detection.resolved_profile_id == expected_profile
    assert detection.reason is expected_reason
    assert detection.syntax_version is SyntaxVersion.UNKNOWN            # jamais déduite du document


def test_the_root_discriminates_invoice_and_credit_note_with_the_same_marker():
    assert detect_document(FIX / "inv_en16931_valide.xml").resolved_profile_id == PROFILE_ID
    assert detect_document(CN_FIX / "cn_en16931_valide.xml").resolved_profile_id == CN_PROFILE_ID


def test_profile_identifier_element_is_not_a_discriminator(tmp_path):
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")
    marker = "<cbc:CustomizationID>urn:cen.eu:en16931:2017</cbc:CustomizationID>"
    assert text.count(marker) == 1
    for value in ("Invoicing on purchase order", "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0", "P1"):
        path = tmp_path / "facture.xml"
        path.write_text(text.replace(marker, f"{marker}\n  <cbc:ProfileID>{value}</cbc:ProfileID>"), encoding="utf-8")
        assert detect_document(path).resolved_profile_id == PROFILE_ID, value


def test_file_name_and_folder_prove_nothing(tmp_path):
    source = (FIX / "inv_marqueur_absent.xml").read_bytes()
    for name in ("EN16931_CORE_UBL_INVOICE.xml", "en16931/facture_valide.xml"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source)
        assert detect_document(path).resolved_profile_id is None


# ============================================================
# Parcours nominal : structure contrôlée, document lu, règles du lot exécutées
# ============================================================

def test_recognised_invoice_runs_its_rules_and_is_compliant_on_the_delivered_scope_only(monkeypatch, tmp_path):
    """R15 : ce parcours s'arrêtait au niveau PARSED (aucune règle, conformité
    non évaluée, 251). R16-a lot 1 : les règles livrées sont exécutées ; le
    résultat positif ne vaut que pour ce périmètre, déclaré partiel."""
    spies = _Spies(monkeypatch)
    result = _run("inv_en16931_valide.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.profile.profile_id == PROFILE_ID and trace.selected_profile_id == PROFILE_ID
    assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    assert trace.internal_target_context == validator.INTERNAL_CONTEXT_LABEL
    assert trace.parser_used == "ubl_invoice_en16931" and trace.model_type == "UblInvoice"
    assert trace.ruleset_used == (RULESET,)
    assert trace.ruleset_resolution.executable_rulesets == (RULESET,)
    assert trace.ruleset_resolution.reason is ResolutionReason.OK
    # Rapport : niveau réellement atteint, rien de plus.
    assert report["profil"] == PROFILE_ID and report["profile_id"] == PROFILE_ID
    assert report["document_type"] == "Invoice" and report["facture_id"] == "FA-2026-0042"
    assert report["xsd_used"] == "UBL-Invoice-2.1.xsd" and report["xsd_status"] == "PASSED"
    assert report["validation_level"] == "SEMANTIC_RULES" and report["processing_status"] == "COMPLETED"
    assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == [RULESET]
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250)
    assert _codes(report) == [] and report["nb_erreurs"] == 0
    # Le résultat positif n'est jamais présenté comme une conformité intégrale.
    scope = report["portee_validation"]
    assert scope["couverture"] == "PARTIELLE" and scope["referentiel"] == "EN 16931"
    # R16-a, lot 5 — attendu actualisé (jusqu'au lot 4 : les 33 règles appelées étaient toutes évaluées) : les cinq
    # règles du lot 5 sont appelées, mais n'ont pas de contexte dans cette facture ; 33 règles restent évaluées.
    assert len(INVOICE_IMPLEMENTATION_IDS) == 38 and scope["regles_appelees"] == 38
    assert scope["regles_evaluees"] == 33 and scope["violations"] == 0
    assert [(d["regle"], d["statut"]) for d in scope["detail_non_evaluees"]] == [
        (rule_id, "NON_APPLICABLE") for rule_id in LOT5_RULES_WITHOUT_CONTEXT]
    assert scope["mention"].endswith("La conformité complète à EN 16931 n'a pas été établie.")
    # Un seul parser appelé : celui du profil. Seules les règles du lot de la
    # facture, une fois chacune : aucune règle AIFE, aucune règle de l'avoir.
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 0, "ubl_invoice_en16931": 1}
    assert spies.rules_called() == set(INVOICE_IMPLEMENTATION_IDS)
    assert all(spies.rules[key] == 1 for key in INVOICE_IMPLEMENTATION_IDS)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}
    text = json.dumps(written, ensure_ascii=False)
    assert "AIFE" not in text and "F1BASE" not in text


def test_explicit_target_is_confirmed_by_the_marker_and_never_forces_the_profile(tmp_path):
    confirmed = _run("inv_en16931_valide.xml", tmp_path, service_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert confirmed.trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert confirmed.trace.target_provenance == validator.TARGET_PROVENANCE_EXPLICIT_CONFIRMED
    assert confirmed.report["validation_level"] == "SEMANTIC_RULES"            # R16-a lot 1 (R15 : PARSED)
    assert confirmed.report["ruleset_used"] == [RULESET] and confirmed.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    # Document qui n'indique pas le profil : la cible ne le force jamais.
    refused = validate_document(str(INVOICE_WITHOUT_PROFILE), output_dir=str(tmp_path),
                                service_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert refused.trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert refused.report["xsd_status"] == "NOT_RUN" and refused.report["compliance_status"] == "NOT_EVALUATED"
    assert _codes(refused.report) == ["UNKNOWN_PROFILE"]
    # Avoir portant le même marqueur : type de document différent.
    credit_note = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path),
                                    service_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert credit_note.report["xsd_status"] == "NOT_RUN" and credit_note.report["ruleset_used"] == []
    assert credit_note.report["compliance_status"] == "NOT_EVALUATED"


# ============================================================
# Déclaration de version (même politique que l'avoir)
# ============================================================

@pytest.mark.parametrize("name, processing, level, xsd_status, code", [
    # R16-a lot 1 — version absente ou « 2.1 » : les règles du lot sont exécutées, sans violation
    # (R15 : COMPLETED / PARSED / MAX_VALIDATION_LEVEL_REACHED, aucune règle).
    ("inv_en16931_valide.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),                              # absente
    ("inv_en16931_valide_ubl_2_1.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),                      # « 2.1 »
    # « 2.0 » : structure contrôlée, document lu, règles jamais exécutées. Le refus est désormais celui
    # du droit d'exécution des règles, comme pour l'avoir (R15 : arrêt au plafond PARSED du profil,
    # COMPLETED / MAX_VALIDATION_LEVEL_REACHED).
    ("inv_en16931_ubl_2_0.xml", "UNSUPPORTED_PROFILE", "PARSED", "PASSED", "RULESET_INCOMPATIBLE"),         # « 2.0 »
    ("inv_en16931_ubl_2_2.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "UNSUPPORTED_PROFILE"),
    ("inv_en16931_ubl_vide.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_espaces_2_1.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_espaces_2_0.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_non_numerique.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_malformee_2_1_0.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_multiple_identique.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN",
     "SYNTAX_VERSION_UNKNOWN"),
    ("inv_en16931_ubl_multiple_contradictoire.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN",
     "SYNTAX_VERSION_UNKNOWN"),
])
def test_declared_version_policy(monkeypatch, tmp_path, name, processing, level, xsd_status, code):
    spies = _Spies(monkeypatch)
    report = _run(name, tmp_path).report
    assert report["processing_status"] == processing and report["validation_level"] == level
    assert report["xsd_status"] == xsd_status and _codes(report) == ([] if code is None else [code])
    if code is None:
        # Déclaration acceptée : seules les règles du lot de la facture sont exécutées.
        assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == [RULESET]
        assert spies.rules_called() == set(INVOICE_IMPLEMENTATION_IDS)
    else:
        assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
        assert spies.rules_called() == set()
    if xsd_status == "NOT_RUN":
        # Refus avant tout contrôle : ni schéma, ni lecture ; ce n'est pas une erreur de structure.
        assert report["xsd_used"] is None and sum(spies.parsers.values()) == 0
        assert "IRR_SYNTAX" not in _codes(report)


def test_declared_version_2_0_is_reported_without_claiming_a_structure_error(tmp_path):
    report = _run("inv_en16931_ubl_2_0.xml", tmp_path).report
    (entry,) = report["erreurs"]
    assert "version UBL 2.0" in entry["message"] and report["xsd_status"] == "PASSED"
    # R16-a : le message est celui du droit d'exécution des règles (même texte que pour l'avoir).
    assert entry["message"] == (
        "La structure du document est correcte, mais ses règles métier n'ont pas été contrôlées : le document "
        "indique la version UBL 2.0, alors que ces contrôles portent sur la version 2.1. Sa conformité n'a donc "
        "pas été évaluée.")
    assert entry["niveau"] != "REGLE METIER" and report["validation_level"] == "PARSED"


# ============================================================
# Structure : arrêt immédiat, libellés du schéma réellement exécuté
# ============================================================

@pytest.mark.parametrize("name", ["inv_en16931_erreur_xsd_balise_manquante.xml", "inv_en16931_erreurs_xsd_multiples.xml"])
def test_structure_error_stops_the_pipeline_before_the_parser(monkeypatch, tmp_path, name):
    spies = _Spies(monkeypatch)
    report = _run(name, tmp_path).report
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert report["compliance_status"] == "NON_COMPLIANT" and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert set(_codes(report)) == {"IRR_SYNTAX"} and report["ruleset_used"] == []
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    for entry in report["erreurs"]:
        # Le schéma exécuté est le schéma OASIS : aucun libellé du profil AIFE.
        for text in (entry["message"], entry.get("recommandation") or ""):
            assert "AIFE" not in text and "F1BASE" not in text, text


def test_unreadable_xml_is_rejected_at_input(tmp_path):
    report = _run("inv_xml_malforme.xml", tmp_path).report
    assert report["processing_status"] == "INPUT_REJECTED" and _codes(report) == ["IRR_XML_MALFORMED"]
    assert report["xsd_status"] == "NOT_RUN" and report["compliance_status"] == "NOT_EVALUATED"


# ------------------------------------------------------------
# Frontières (R16-a, clôture) : règles de la liste fermée interceptées avant les règles métier
# ------------------------------------------------------------

CAC_XSD_PATH = "schemas/oasis_ubl_2_1/common/UBL-CommonAggregateComponents-2.1.xsd"
# Règle interceptée par le contrôle de structure -> (fixture de frontière, fichier du schéma, type du schéma,
# élément que ce type déclare obligatoire). Chaque fixture est dérivée de inv_en16931_valide.xml par une seule
# modification : l'élément est retiré, ou son parent est ajouté sans lui.
XSD_FRONTIERS = {
    "BR-03": ("inv_frontiere_br03_date_emission_absente.xml", XSD_PATH, "InvoiceType", "cbc:IssueDate"),
    "BR-15": ("inv_frontiere_br15_montant_a_payer_absent.xml", CAC_XSD_PATH, "MonetaryTotalType", "cbc:PayableAmount"),
    "BR-16": ("inv_frontiere_br16_aucune_ligne.xml", XSD_PATH, "InvoiceType", "cac:InvoiceLine"),
    "BR-24": ("inv_frontiere_br24_ligne_sans_montant_net.xml", CAC_XSD_PATH, "InvoiceLineType",
              "cbc:LineExtensionAmount"),
    "BR-31": ("inv_frontiere_br31_remise_document_sans_montant.xml", CAC_XSD_PATH, "AllowanceChargeType", "cbc:Amount"),
    "BR-36": ("inv_frontiere_br36_charge_document_sans_montant.xml", CAC_XSD_PATH, "AllowanceChargeType", "cbc:Amount"),
    "BR-46": ("inv_frontiere_br46_ventilation_sans_montant_tva.xml", CAC_XSD_PATH, "TaxSubtotalType", "cbc:TaxAmount"),
    "BR-49": ("inv_frontiere_br49_moyen_paiement_sans_code.xml", CAC_XSD_PATH, "PaymentMeansType",
              "cbc:PaymentMeansCode"),
}
# Liste fermée des 9 règles interceptées : BR-01 par la reconnaissance du profil (identification absente), les
# huit autres par le contrôle de structure. Avec les 38 règles livrées : les 47 règles de la liste fermée du profil.
INTERCEPTED_RULE_FIXTURES = {"BR-01": "inv_marqueur_absent.xml",
                             **{rule_id: entry[0] for rule_id, entry in XSD_FRONTIERS.items()}}


def _schema_occurrences(xsd_path, type_name, element):
    """(minOccurs, maxOccurs) de `element` tel que le type `type_name` du schéma le déclare."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    tree = etree.parse(str(PROJECT_ROOT / xsd_path))
    (complex_type,) = [node for node in tree.iter(xs + "complexType") if node.get("name") == type_name]
    (declaration,) = [node for node in complex_type.iter(xs + "element") if node.get("ref") == element]
    return declaration.get("minOccurs"), declaration.get("maxOccurs")


def _lines(name):
    """Lignes d'une fixture sans son commentaire d'en-tête (fins de ligne du checkout normalisées)."""
    data = (FIX / name).read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf"), name                         # UTF-8 sans BOM
    lines = data.replace(b"\r\n", b"\n").decode("utf-8").split("\n")
    assert "\r" not in "".join(lines) and lines[1].startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - "), name
    return lines[:1] + lines[2:], lines[1]


def test_the_intercepted_rules_are_a_closed_list_outside_the_delivered_rules(monkeypatch, tmp_path):
    delivered = {implementation_id.split(".", 1)[1] for implementation_id in INVOICE_IMPLEMENTATION_IDS}
    assert len(INTERCEPTED_RULE_FIXTURES) == 9 and len(delivered) == 38
    assert not set(INTERCEPTED_RULE_FIXTURES) & delivered                    # jamais livrées, jamais exécutées
    assert len(delivered | set(INTERCEPTED_RULE_FIXTURES)) == 47             # liste fermée du profil
    assert tuple(INTERCEPTED_RULE_FIXTURES) == (
        "BR-01", "BR-03", "BR-15", "BR-16", "BR-24", "BR-31", "BR-36", "BR-46", "BR-49")
    for rule_id in INTERCEPTED_RULE_FIXTURES:
        assert not any(key.endswith("." + rule_id) for key in dispatcher.IMPLEMENTATION_BINDINGS
                       if key.startswith("EN16931-INV.")), rule_id
    # Une fixture de frontière par règle interceptée par le contrôle de structure, et aucune autre.
    assert sorted(path.name for path in FIX.glob("inv_frontiere_*.xml")) == sorted(
        entry[0] for entry in XSD_FRONTIERS.values())
    assert len(set(INTERCEPTED_RULE_FIXTURES.values())) == 9
    # BR-01 : le schéma n'impose pas l'identification du profil ; c'est la reconnaissance du profil qui arrête
    # le document — rien n'est contrôlé, aucune lecture métier, aucune règle, et la règle n'est jamais nommée.
    assert _schema_occurrences(XSD_PATH, "InvoiceType", "cbc:CustomizationID") == ("0", "1")
    assert "cbc:CustomizationID>" not in (FIX / "inv_marqueur_absent.xml").read_text(encoding="utf-8")
    spies = _Spies(monkeypatch)
    report = _run(INTERCEPTED_RULE_FIXTURES["BR-01"], tmp_path).report
    assert report["processing_status"] == "UNKNOWN_PROFILE" and _codes(report) == ["UNKNOWN_PROFILE"]
    assert report["xsd_status"] == "NOT_RUN" and report["validation_level"] == "DETECTION_ONLY"
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert "BR-01" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)


@pytest.mark.parametrize("rule_id", sorted(XSD_FRONTIERS))
def test_frontier_is_rejected_by_the_structure_check_before_any_rule(monkeypatch, tmp_path, rule_id):
    """Chaque règle réputée interceptée par le contrôle de structure l'est réellement : le schéma impose
    l'élément, et le document qui en est privé s'arrête à la structure — aucune lecture métier, aucune règle
    exécutée, la règle jamais nommée. Une frontière qui passerait la structure changerait le décompte du profil."""
    name, xsd_path, type_name, element = XSD_FRONTIERS[rule_id]
    # Le schéma : l'élément est obligatoire dans son type.
    min_occurs, _max_occurs = _schema_occurrences(xsd_path, type_name, element)
    assert min_occurs == "1", (rule_id, element)
    # La fixture : la facture de référence, à une seule modification près (un bloc de lignes retiré, ou ajouté).
    reference, _comment = _lines("inv_en16931_valide.xml")
    frontier, comment = _lines(name)
    assert comment.startswith(
        f"<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-a cloture - frontiere {rule_id} : ")
    assert comment.endswith(" (rejet attendu au XSD) -->") and "--" not in comment[4:-3]
    prefix = 0
    while prefix < min(len(reference), len(frontier)) and reference[prefix] == frontier[prefix]:
        prefix += 1
    suffix = 0
    while (suffix < min(len(reference), len(frontier)) - prefix
           and reference[len(reference) - 1 - suffix] == frontier[len(frontier) - 1 - suffix]):
        suffix += 1
    removed = reference[prefix:len(reference) - suffix]
    added = frontier[prefix:len(frontier) - suffix]
    assert (removed and not added) or (added and not removed), (rule_id, removed, added)
    if removed:
        assert any(f"<{element}" in line for line in removed), rule_id       # l'élément obligatoire est retiré
    else:
        assert not any(f"<{element}" in line for line in added), rule_id     # son parent est ajouté sans lui
    # Le vrai pipeline : rejet à l'étape de structure, par le schéma OASIS, pour cet élément.
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert report["profil"] == PROFILE_ID and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert report["validation_level"] != "SEMANTIC_RULES" and report["ruleset_used"] == []
    assert report["compliance_status"] == "NON_COMPLIANT" and report["code_statut"] == 251
    assert result.trace.rule_result is None and result.trace.ruleset_used == ()
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    (entry,) = report["erreurs"]
    assert entry["code"] == "IRR_SYNTAX" and entry["niveau"] != "REGLE METIER"
    assert f"Balise attendue : {element}." in entry["message"], entry["message"]
    # L'identifiant de la règle n'apparaît nulle part : ni message, ni recommandation, ni rapport écrit.
    for text in (entry["message"], entry.get("recommandation") or "", entry.get("regle") or ""):
        assert rule_id not in text, text
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert rule_id not in json.dumps(written, ensure_ascii=False)
    assert written == {k: v for k, v in report.items() if k != "_filepath"}


# ============================================================
# Lecture du document (modèle UblInvoice)
# ============================================================

def test_parser_reads_the_invoice_as_declared():
    invoice = parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))
    assert type(invoice).__name__ == "UblInvoice" and invoice.document_type == "Invoice"
    assert invoice.invoice_id == invoice.document_id == "FA-2026-0042"
    assert invoice.issue_date == "2026-03-15" and invoice.due_date == "2026-04-14"
    assert invoice.invoice_type_code == "380" and invoice.document_currency_code == "EUR"
    assert invoice.customization_id == "urn:cen.eu:en16931:2017" and invoice.tax_currency_code is None
    assert invoice.seller.registration_name == "Fournisseur Exemple SAS" and invoice.seller.country_code == "FR"
    assert invoice.buyer.registration_name == "Client Exemple SARL" and invoice.buyer.postal_address_present is True
    (tax_total,) = invoice.tax_totals
    assert tax_total.tax_amount.raw_text == "40.00" and tax_total.tax_amount.currency_id == "EUR"
    assert tax_total.location.document_level and tax_total.location.path == "/ubl:Invoice/cac:TaxTotal"
    (subtotal,) = tax_total.subtotals
    assert subtotal.category.category_id == "S" and subtotal.category.percent == Decimal("20")
    total = invoice.monetary_total
    assert (total.line_extension_amount.value, total.tax_inclusive_amount.value, total.payable_amount.value) == (
        Decimal("200.00"), Decimal("240.00"), Decimal("240.00"))
    (line,) = invoice.lines
    assert line.line_id == "1" and line.item_name == "Article exemple 1"
    assert line.invoiced_quantity.value == Decimal("2") and line.invoiced_quantity.unit_code == "C62"
    assert line.price_amount.value == Decimal("100.00") and line.tax_category.category_id == "S"
    (classified,) = invoice.classified_tax_category_codes
    assert classified.location.credit_note_line == 1                           # position de la ligne de facture
    assert classified.location.path == "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory"
    assert invoice.billing_references == [] and invoice.payment_means == [] and invoice.all_periods == []


def test_parser_keeps_every_repeated_occurrence():
    invoice = parse_ubl_invoice(str(FIX / "inv_en16931_multi_taux_remises_devises.xml"))
    assert len(invoice.lines) == 3 and len(invoice.allowance_charges) == 2
    assert len(invoice.tax_totals) == 2 and invoice.all_tax_totals == invoice.tax_totals
    assert invoice.tax_currency_code is not None
    assert {t.tax_amount.currency_id for t in invoice.tax_totals} == {invoice.document_currency_code,
                                                                       invoice.tax_currency_code}
    (period,) = invoice.all_periods
    assert period is invoice.period and period.location.document_level
    assert sum(len(t.subtotals) for t in invoice.tax_totals) >= 2
    assert len(invoice.classified_tax_category_codes) == 3
    assert [c.location.credit_note_line for c in invoice.classified_tax_category_codes] == [1, 2, 3]


def test_parser_never_accepts_a_credit_note():
    with pytest.raises(InvoiceParsingError):
        parse_ubl_invoice(str(CN_FIX / "cn_en16931_valide.xml"))


# ------------------------------------------------------------
# Lignes imbriquées (R16-a, lot 2) : cac:InvoiceLine hors du niveau document
# ------------------------------------------------------------

NESTED_LINE_FIXTURES = ("inv_r16_brco10_ligne_imbriquee_comptee.xml", "inv_r16_brco10_ligne_imbriquee_non_comptee.xml")
NESTED_LINE_PATH = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
# R16-a, lot 4 : fixtures des règles de ligne dont une ligne est imbriquée (fixture -> nombre de lignes
# imbriquées). Les règles de ligne visent toute cac:InvoiceLine du document.
LOT4_NESTED_LINE_FIXTURES = {
    "inv_r16_br21_ligne_imbriquee_sans_identifiant.xml": 1,
    "inv_r16_br23_ligne_imbriquee_sans_unite.xml": 1,
    "inv_r16_br25_deux_lignes_imbriquees_une_sans_nom.xml": 2,
    "inv_r16_br26_ligne_imbriquee_sans_prix.xml": 1,
}


def test_only_the_two_dedicated_fixtures_have_a_nested_invoice_line():
    """Toutes les fixtures lisibles : `lines` = lignes de niveau document, avec
    leur emplacement réel ; `nested_lines` vide, sauf pour les deux fixtures
    écrites pour ce cas au lot 2 et, depuis le lot 4, pour les quatre fixtures
    des règles de ligne qui portent une ou deux lignes imbriquées."""
    parsed = 0
    for path in sorted(FIX.glob("inv_*.xml")):
        if path.name == "inv_xml_malforme.xml":
            continue
        invoice = parse_ubl_invoice(str(path))
        parsed += 1
        expected_nested = 1 if path.name in NESTED_LINE_FIXTURES else LOT4_NESTED_LINE_FIXTURES.get(path.name, 0)
        assert len(invoice.nested_lines) == expected_nested, path.name
        assert invoice.all_lines == invoice.lines + invoice.nested_lines, path.name
        assert invoice.get_nb_lines() == len(invoice.lines), path.name
        several = len(invoice.lines) > 1
        for position, line in enumerate(invoice.lines, 1):
            assert line.location.document_level and line.location.line == line.source_line, path.name
            assert line.location.credit_note_line is None and not line.location.direct_child_of_line
            assert line.location.path == "/ubl:Invoice/cac:InvoiceLine" + (f"[{position}]" if several else ""), path.name
    assert parsed == EXPECTED_FIXTURE_COUNT - 1


def test_parser_reads_a_nested_invoice_line_with_its_amount_and_real_location():
    name = "inv_r16_brco10_ligne_imbriquee_non_comptee.xml"
    invoice = parse_ubl_invoice(str(FIX / name))
    reference = parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))
    # La ligne de niveau document est lue comme avant (seule sa position dans le fichier change).
    (line,) = invoice.lines
    (expected,) = reference.lines
    assert dataclasses.replace(line, source_line=None, location=None, line_extension_amount=None,
                               invoiced_quantity=None, price_amount=None) == dataclasses.replace(
        expected, source_line=None, location=None, line_extension_amount=None, invoiced_quantity=None, price_amount=None)
    assert line.line_extension_amount.raw_text == "200.00" and line.location.path == "/ubl:Invoice/cac:InvoiceLine"
    # La ligne imbriquée : même lecture, chemin réel, jamais « /ubl:Invoice/cac:InvoiceLine[n] ».
    (nested,) = invoice.nested_lines
    assert nested.line_id == "N1" and nested.item_name == "Article exemple imbrique"
    assert nested.line_extension_amount.value == Decimal("50.00") and nested.line_extension_amount.currency_id == "EUR"
    assert nested.invoiced_quantity is None and nested.price_amount is None and nested.tax_category is None
    location = nested.location
    assert location.path == NESTED_LINE_PATH
    assert (location.document_level, location.credit_note_line, location.direct_child_of_line) == (False, None, False)
    numbers = [number for number, text in enumerate((FIX / name).read_text(encoding="utf-8").split("\n"), 1)
               if "<cac:InvoiceLine>" in text]
    assert location.line == nested.source_line == numbers[0] and line.source_line == numbers[1]
    assert invoice.all_lines == [line, nested]
    assert invoice.get_nb_lines() == 1


def test_nested_lines_inside_a_line_are_read_in_document_order_and_sub_lines_are_not_lines(tmp_path):
    """Une cac:InvoiceLine imbriquée dans une ligne de facture, une autre imbriquée
    dans la première, et une cac:SubInvoiceLine (autre élément : ce n'est pas une
    cac:InvoiceLine). Document conforme au schéma UBL 2.1 Invoice."""
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")

    def once(source, old, new):
        assert source.count(old) == 1, old
        return source.replace(old, new)

    def nested_line(identifier, value, indent, inner=""):
        pad = " " * indent
        return (f"{pad}<cac:Delivery>\n{pad}  <cac:Shipment>\n{pad}    <cbc:ID>EXP-{identifier}</cbc:ID>\n"
                f"{pad}    <cac:GoodsItem>\n{pad}      <cac:InvoiceLine>\n{pad}        <cbc:ID>{identifier}</cbc:ID>\n"
                f'{pad}        <cbc:LineExtensionAmount currencyID="EUR">{value}</cbc:LineExtensionAmount>\n'
                f"{inner}{pad}        <cac:Item>\n{pad}          <cbc:Name>Article {identifier}</cbc:Name>\n"
                f"{pad}        </cac:Item>\n{pad}      </cac:InvoiceLine>\n{pad}    </cac:GoodsItem>\n"
                f"{pad}  </cac:Shipment>\n{pad}</cac:Delivery>\n")

    amount = ('    <cbc:InvoicedQuantity unitCode="C62">2</cbc:InvoicedQuantity>\n'
              '    <cbc:LineExtensionAmount currencyID="EUR">200.00</cbc:LineExtensionAmount>\n')
    text = once(text, amount, amount.replace("200.00", "150.00")
                + nested_line("N1", "30.00", 4, inner=nested_line("N2", "20.00", 12)))
    text = once(text, "    </cac:Price>\n  </cac:InvoiceLine>\n",
                "    </cac:Price>\n    <cac:SubInvoiceLine>\n      <cbc:ID>S1</cbc:ID>\n"
                '      <cbc:LineExtensionAmount currencyID="EUR">5.00</cbc:LineExtensionAmount>\n'
                "      <cac:Item>\n        <cbc:Name>Sous-ligne</cbc:Name>\n      </cac:Item>\n"
                "    </cac:SubInvoiceLine>\n  </cac:InvoiceLine>\n")
    path = tmp_path / "facture_lignes_imbriquees.xml"
    path.write_text(text, encoding="utf-8", newline="\n")

    invoice = parse_ubl_invoice(str(path))
    assert [(line.line_id, line.line_extension_amount.raw_text) for line in invoice.lines] == [("1", "150.00")]
    assert invoice.lines[0].item_name == "Article exemple 1"            # la ligne ne lit pas le contenu imbriqué
    assert [(line.line_id, line.line_extension_amount.raw_text) for line in invoice.nested_lines] == [
        ("N1", "30.00"), ("N2", "20.00")]
    inside = "/ubl:Invoice/cac:InvoiceLine/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
    first, second = invoice.nested_lines
    assert first.location.path == inside and first.item_name == "Article N1"
    assert second.location.path == inside + "/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
    # Position de la ligne de niveau document qui les contient ; aucune n'est de niveau document.
    assert [(l.location.document_level, l.location.credit_note_line) for l in invoice.nested_lines] == [(False, 1)] * 2
    assert [line.line_id for line in invoice.all_lines] == ["1", "N1", "N2"]
    # Par le vrai pipeline : document conforme au schéma ; 150.00 + 30.00 + 20.00 = 200.00 (la
    # sous-ligne de 5.00 ne compte pas) : la somme des lignes (BR-CO-10) est juste.
    # R16-a, lot 3 — attendu actualisé (jusqu'au lot 2 : aucune violation, 250) : BR-S-08 compare la base
    # imposable de la ventilation (200.00) aux seules lignes de niveau document de catégorie S (150.00) ;
    # les lignes imbriquées n'y entrent pas.
    # R16-a, lot 4 — attendu actualisé (jusqu'au lot 3 : BR-S-08 seule) : les règles de ligne visent toute
    # cac:InvoiceLine du document. Les deux lignes imbriquées de ce document n'ont ni quantité ni prix :
    # pour chacune, BR-22 (quantité), BR-23 (unité de mesure : l'attribut n'existe pas sans la quantité)
    # et BR-26 (prix) sont violées, à l'emplacement réel de la ligne. Elles ont un identifiant et un nom
    # d'article : BR-21 et BR-25 sont satisfaites ; la sous-ligne n'est pas visée.
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.report["xsd_status"] == "PASSED" and result.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    inner = inside + "/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
    assert [(e["regle"], e["valeur_recue"], e.get("valeur_attendue"), e["balise_xml"])
            for e in result.report["erreurs"]] == [
        ("BR-S-08", "200.00", "150.00", "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount"),
        ("BR-22", None, None, inside + "/cbc:InvoicedQuantity"),
        ("BR-22", None, None, inner + "/cbc:InvoicedQuantity"),
        ("BR-23", None, None, inside + "/cbc:InvoicedQuantity/@unitCode"),
        ("BR-23", None, None, inner + "/cbc:InvoicedQuantity/@unitCode"),
        ("BR-26", None, None, inside + "/cac:Price/cbc:PriceAmount"),
        ("BR-26", None, None, inner + "/cac:Price/cbc:PriceAmount"),
    ]
    # Chaque ligne imbriquée est désignée par son rang et son identifiant ; aucune ligne XML n'est inventée.
    quantity_errors = [e for e in result.report["erreurs"] if e["regle"] == "BR-22"]
    assert [e["message"] for e in quantity_errors] == [
        "La quantité est absente de la 1re ligne de facture placée à l'intérieur d'un autre élément "
        "(identifiant « N1 »).",
        "La quantité est absente de la 2e ligne de facture placée à l'intérieur d'un autre élément "
        "(identifiant « N2 »)."]
    assert [e["ligne"] for e in quantity_errors] == [first.source_line, second.source_line]
    assert result.report["code_statut"] == 251


def test_the_credit_note_model_has_no_nested_line_field():
    """L'extension est propre au modèle de la facture : le modèle de l'avoir et
    son parser ne changent pas."""
    credit_note_fields = {field.name for field in dataclasses.fields(CreditNote)}
    assert "nested_lines" not in credit_note_fields and not hasattr(CreditNote, "all_lines")
    assert "location" not in {field.name for field in dataclasses.fields(CreditNoteLine)}
    invoice_fields = {field.name for field in dataclasses.fields(UblInvoice)}
    # R16-a, lot 3 : trois champs ajoutés au modèle de la facture (jusqu'au lot 2 : les cinq premiers).
    # R16-b, lot 1 — attendu actualisé (avant : les huit premiers) : cinq champs ajoutés pour les règles
    # Peppol (éléments de document, parties, devise de comptabilisation, montants), sans modifier les autres.
    # R16-b, lot 2 — attendu actualisé (avant : les treize premiers) : trois champs ajoutés pour les règles
    # Peppol des remises, des charges et des lignes, sans modifier les autres.
    assert invoice_fields - credit_note_fields == {
        "invoice_id", "invoice_type_code", "due_date", "payment_terms_notes", "nested_lines",
        "all_allowance_charges", "seller_tax_schemes", "tax_representative_tax_schemes",
        # R20, lot 1 — attendu actualisé (avant : « "document_contexts", "supplier_parties", "customer_parties",
        # "tax_currency_code_occurrences", "amount_occurrences", » figuraient ici) : ces cinq champs sont ajoutés aussi
        # au modèle de l'avoir (règles Peppol de l'avoir, mêmes classes), sans modifier ses autres champs.
        # R20, lot 2 — attendu actualisé (avant : « "allowance_charge_contexts", "line_contexts",
        # "price_base_quantities", » figuraient ici) : ces trois champs sont ajoutés aussi au modèle de l'avoir (règles
        # Peppol des remises, charges et lignes de l'avoir), sans modifier ses autres champs.
        # R16-b, lot 3 — attendu actualisé (avant : les seize premiers) : sept champs ajoutés pour les compléments
        # syntaxiques du profil Peppol (dates, éléments vides, pays et enregistrements fiscaux des parties,
        # éléments de montant), sans modifier les autres.
        # R20, lot 3 — attendu actualisé (avant : « "date_occurrences", "empty_elements", "supplier_country_codes",
        # "customer_country_codes", » figuraient ici) : ces quatre champs sont ajoutés aussi au modèle de l'avoir
        # (compléments syntaxiques Peppol de l'avoir, mêmes classes), sans modifier ses autres champs.
        "amount_named_elements", "root_supplier_tax_schemes", "root_customer_tax_schemes",
        # R16-b, lot 4 — attendu actualisé (avant : les vingt-trois premiers) : quatre champs ajoutés pour les règles de
        # listes de codes du profil Peppol (codes de motif, codes de description de période, codes de type,
        # pièces jointes), sans modifier les autres.
        # R20, lot 3 — attendu actualisé (avant : « "allowance_charge_reason_codes", "period_description_codes", » et
        # « "embedded_documents", » figuraient ici) : ces trois champs sont ajoutés aussi au modèle de l'avoir (listes
        # de codes Peppol de l'avoir, mêmes classes), sans modifier ses autres champs.
        "invoice_type_code_occurrences",
        # R16-b, lot 5 — attendu actualisé (avant : les vingt-sept premiers) : sept champs ajoutés pour les règles de
        # listes de codes du noyau CEN du profil Peppol (devise du document, pays, moyens de paiement, catégories de
        # TVA, motifs d'exonération, unités de mesure), sans modifier les autres.
        "document_currency_code_occurrences", "country_code_occurrences", "payment_means_code_occurrences",
        "tax_category_id_occurrences", "classified_tax_category_id_occurrences",
        "tax_exemption_reason_code_occurrences", "unit_code_occurrences"}
    # R16-a, lot 3 : un champ ajouté à la ligne de facture (jusqu'au lot 2 : les deux premiers).
    assert {field.name for field in dataclasses.fields(UblInvoiceLine)} - {
        field.name for field in dataclasses.fields(CreditNoteLine)} == {
        "invoiced_quantity", "location", "classified_tax_categories"}
    # Valeurs par défaut : un modèle construit sans parser n'a aucune ligne imbriquée.
    assert UblInvoice().nested_lines == [] and UblInvoice().all_lines == [] and UblInvoiceLine().location is None
    # Lot 3 : sans parser, les données ajoutées sont « non déterminées » (None), jamais « aucune ».
    blank = UblInvoice()
    assert blank.all_allowance_charges is None and blank.seller_tax_schemes is None
    assert blank.tax_representative_tax_schemes is None and UblInvoiceLine().classified_tax_categories is None
    for name in ("all_allowance_charges", "seller_tax_schemes", "tax_representative_tax_schemes"):
        assert name not in credit_note_fields
    # R16-a, lot 5 : aucun champ ajouté au modèle de la facture ni à sa ligne (ensembles ci-dessus inchangés) ;
    # deux champs ajoutés à la remise ou charge lue où qu'elle soit (jusqu'au lot 4 : les quatre premiers). Sans
    # parser : aucun motif, aucun code de motif.
    assert [field.name for field in dataclasses.fields(UblAllowanceCharge)] == [
        "charge_indicator_raw", "amount", "tax_categories", "location", "reasons", "reason_code"]
    assert (UblAllowanceCharge().reasons, UblAllowanceCharge().reason_code) == ([], None)
    # La remise ou charge du modèle de l'avoir (models/credit_note.py) ne change pas.
    assert [field.name for field in dataclasses.fields(AllowanceCharge)] == [
        "charge_indicator_raw", "is_charge", "amount", "base_amount", "percentage_raw", "percentage", "reason",
        "reason_code", "category", "source_line"]


# ------------------------------------------------------------
# Données lues pour le lot 3 (R16-a) : remises et charges de tout le document, catégories de TVA de
# chaque article, enregistrements fiscaux du vendeur et de son représentant fiscal
# ------------------------------------------------------------

def test_parser_reads_the_tax_registrations_of_the_seller_and_of_the_tax_representative():
    invoice = parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))
    (scheme,) = invoice.seller_tax_schemes                           # celui du vendeur, pas celui de l'acheteur
    assert (scheme.company_id, scheme.tax_scheme_id) == ("FR12345678901", "VAT")
    assert scheme.location.path == "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme"
    assert not scheme.location.document_level and scheme.location.credit_note_line is None
    assert invoice.tax_representative_tax_schemes == []
    assert invoice.seller.vat_identifiers == ["FR12345678901"]       # lecture existante inchangée
    # Élément cbc:CompanyID présent mais vide : il existe ('' et non None) ; l'ancienne liste ne le voit pas.
    empty = parse_ubl_invoice(str(FIX / "inv_r16_brs02_identifiant_vendeur_vide_accepte.xml"))
    assert [(s.company_id, s.tax_scheme_id) for s in empty.seller_tax_schemes] == [("", "VAT")]
    assert empty.seller.vat_identifiers == []
    # Enregistrement fiscal sans cbc:CompanyID : l'élément est absent (None).
    without = parse_ubl_invoice(str(FIX / "inv_r16_brs02_regime_fiscal_vendeur_sans_identifiant.xml"))
    assert [(s.company_id, s.tax_scheme_id) for s in without.seller_tax_schemes] == [(None, "VAT")]
    # Aucun enregistrement fiscal du vendeur.
    absent = parse_ubl_invoice(str(FIX / "inv_r16_brs02_identifiant_tva_vendeur_absent.xml"))
    assert absent.seller_tax_schemes == [] and absent.tax_representative_tax_schemes == []
    # Représentant fiscal : cac:TaxRepresentativeParty/cac:PartyTaxScheme, avec son régime.
    for name, scheme_id in (("inv_r16_brs02_representant_fiscal_seul.xml", "VAT"),
                            ("inv_r16_brs02_representant_fiscal_hors_regime_tva.xml", "TAX")):
        represented = parse_ubl_invoice(str(FIX / name))
        (scheme,) = represented.tax_representative_tax_schemes
        assert (scheme.company_id, scheme.tax_scheme_id) == ("FR11122233344", scheme_id)
        assert scheme.location.path == "/ubl:Invoice/cac:TaxRepresentativeParty/cac:PartyTaxScheme"
        assert represented.seller_tax_schemes == []
        assert represented.buyer.vat_identifiers == ["FR98765432109"]


def test_parser_reads_every_allowance_charge_and_every_item_tax_category(tmp_path):
    # Remises et charges de niveau document : mêmes éléments que `allowance_charges`, avec leur emplacement.
    multi = parse_ubl_invoice(str(FIX / "inv_en16931_multi_taux_remises_devises.xml"))
    assert [(c.charge_indicator_raw, c.amount.raw_text, c.location.document_level) for c in multi.all_allowance_charges] == [
        ("false", "10.00", True), ("true", "15.00", True)]
    assert [c.location.path for c in multi.all_allowance_charges] == [
        "/ubl:Invoice/cac:AllowanceCharge[1]", "/ubl:Invoice/cac:AllowanceCharge[2]"]
    assert [[(t.category_id, t.percent, t.tax_scheme_id) for t in c.tax_categories] for c in multi.all_allowance_charges] == [
        [("S", Decimal("20"), "VAT")], [("S", Decimal("20"), "VAT")]]
    assert [(c.is_charge, c.amount.raw_text) for c in multi.allowance_charges] == [(False, "10.00"), (True, "15.00")]
    assert [[(t.category_id, t.percent) for t in line.classified_tax_categories] for line in multi.lines] == [
        [("S", Decimal("20"))], [("E", Decimal("0"))], [("S", Decimal("20"))]]
    # Indicateur numérique (« 1 », « 0 ») : admis par le schéma, conservé tel quel.
    numeric = parse_ubl_invoice(str(FIX / "inv_r16_brs08_indicateur_de_charge_numerique.xml"))
    assert [(c.charge_indicator_raw, c.amount.raw_text) for c in numeric.all_allowance_charges] == [
        ("0", "10.00"), ("1", "15.00")]

    # Document conforme au schéma : second enregistrement fiscal du vendeur, remise de ligne portant deux
    # catégories de TVA, article portant deux catégories de TVA, remise sur le prix (sans catégorie).
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")

    def once(source, old, new):
        assert source.count(old) == 1, old
        return source.replace(old, new)

    def category(tag, code, percent, pad):
        return (f"{pad}<cac:{tag}>\n{pad}  <cbc:ID>{code}</cbc:ID>\n{pad}  <cbc:Percent>{percent}</cbc:Percent>\n"
                f"{pad}  <cac:TaxScheme>\n{pad}    <cbc:ID>VAT</cbc:ID>\n{pad}  </cac:TaxScheme>\n{pad}</cac:{tag}>\n")

    text = once(text, "      <cac:PartyLegalEntity>\n        <cbc:RegistrationName>Fournisseur Exemple SAS",
                "      <cac:PartyTaxScheme>\n        <cbc:CompanyID>123456782</cbc:CompanyID>\n        <cac:TaxScheme>\n"
                "          <cbc:ID>TAX</cbc:ID>\n        </cac:TaxScheme>\n      </cac:PartyTaxScheme>\n"
                "      <cac:PartyLegalEntity>\n        <cbc:RegistrationName>Fournisseur Exemple SAS")
    text = once(text, "    <cac:Item>\n",
                "    <cac:AllowanceCharge>\n      <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
                '      <cbc:Amount currencyID="EUR">0.00</cbc:Amount>\n'
                + category("TaxCategory", "Z", "0", "      ") + category("TaxCategory", "S", "20", "      ")
                + "    </cac:AllowanceCharge>\n    <cac:Item>\n")
    text = once(text, "      </cac:ClassifiedTaxCategory>\n",
                "      </cac:ClassifiedTaxCategory>\n" + category("ClassifiedTaxCategory", "E", "0", "      "))
    text = once(text, "    </cac:Price>\n",
                "      <cac:AllowanceCharge>\n        <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
                '        <cbc:Amount currencyID="EUR">0.00</cbc:Amount>\n      </cac:AllowanceCharge>\n    </cac:Price>\n')
    path = tmp_path / "facture_remises_et_categories.xml"
    path.write_text(text, encoding="utf-8", newline="\n")

    invoice = parse_ubl_invoice(str(path))
    assert [(s.company_id, s.tax_scheme_id) for s in invoice.seller_tax_schemes] == [
        ("FR12345678901", "VAT"), ("123456782", "TAX")]
    assert [s.location.path[-len("cac:PartyTaxScheme[n]"):] for s in invoice.seller_tax_schemes] == [
        "cac:PartyTaxScheme[1]", "cac:PartyTaxScheme[2]"]
    of_line, of_price = invoice.all_allowance_charges                 # ordre du document
    assert of_line.location.path == "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge"
    assert (of_line.location.document_level, of_line.location.credit_note_line, of_line.location.direct_child_of_line) == (
        False, 1, True)
    assert [(t.category_id, t.percent) for t in of_line.tax_categories] == [("Z", Decimal("0")), ("S", Decimal("20"))]
    assert of_price.location.path == "/ubl:Invoice/cac:InvoiceLine/cac:Price/cac:AllowanceCharge"
    assert of_price.tax_categories == [] and not of_price.location.document_level
    assert invoice.allowance_charges == []                           # vue de niveau document : inchangée
    (line,) = invoice.lines
    assert [(t.category_id, t.percent) for t in line.classified_tax_categories] == [
        ("S", Decimal("20")), ("E", Decimal("0"))]
    assert line.tax_category == line.classified_tax_categories[0]    # lecture existante : la première catégorie
    assert len(line.allowance_charges) == 1 and line.allowance_charges[0].category.category_id == "Z"
    # Par le vrai pipeline : document conforme au schéma, aucune violation (la remise de ligne, de montant
    # nul, et la seconde catégorie de l'article ne changent aucun calcul).
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.report["xsd_status"] == "PASSED" and result.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250


def test_data_added_for_lot_3_agree_with_what_the_parser_already_read():
    """Toutes les fixtures lisibles : les champs ajoutés décrivent les mêmes éléments que les lectures
    existantes, qui ne changent pas (remises et charges de niveau document, première catégorie de l'article,
    identifiants de TVA non vides du vendeur)."""
    parsed = 0
    for path in sorted(FIX.glob("inv_*.xml")):
        if path.name == "inv_xml_malforme.xml":
            continue
        invoice = parse_ubl_invoice(str(path))
        parsed += 1
        document_level = [c for c in invoice.all_allowance_charges if c.location.document_level]
        assert [(c.charge_indicator_raw, c.amount) for c in document_level] == [
            (c.charge_indicator_raw, c.amount) for c in invoice.allowance_charges], path.name
        assert [c.tax_categories[:1] for c in document_level] == [
            [c.category] if c.category is not None else [] for c in invoice.allowance_charges], path.name
        for line in invoice.all_lines:
            assert line.classified_tax_categories[:1] == ([line.tax_category] if line.tax_category is not None else [])
        assert [s.company_id for s in invoice.seller_tax_schemes if s.company_id] == (
            invoice.seller.vat_identifiers if invoice.seller is not None else []), path.name
        # Chaque catégorie d'article du document est lue par l'une des lignes ou reste hors ligne.
        from_lines = sum(len(line.classified_tax_categories) for line in invoice.all_lines)
        assert from_lines <= len(invoice.classified_tax_category_codes), path.name
    assert parsed == EXPECTED_FIXTURE_COUNT - 1


# ------------------------------------------------------------
# Données lues pour le lot 5 (R16-a) : motif et code de motif de chaque remise ou charge du document
# ------------------------------------------------------------

def test_parser_reads_the_reason_and_the_reason_code_of_every_allowance_charge(tmp_path):
    """Motif et code de motif tels que déclarés, où que soit la remise ou la charge : un élément présent et vide
    existe ('' et non None), le texte n'est pas normalisé, chaque motif est conservé."""
    def read(name):
        return [(c.charge_indicator_raw, c.reasons, c.reason_code)
                for c in parse_ubl_invoice(str(FIX / name)).all_allowance_charges]

    assert read("inv_en16931_valide.xml") == []
    assert read("inv_en16931_multi_taux_remises_devises.xml") == [
        ("false", ["Remise commerciale"], None), ("true", ["Frais de port"], None)]
    assert read("inv_r16_br33_motif_absent.xml") == [("false", [], None)]
    assert read("inv_r16_br33_code_motif_seul_accepte.xml") == [("false", [], "95")]
    assert read("inv_r16_br33_motif_vide_accepte.xml") == [("false", [""], None)]
    assert read("inv_r16_br38_code_motif_vide_accepte.xml") == [("true", [], "")]
    assert read("inv_r16_br33_deuxieme_remise_sans_motif.xml") == [
        ("false", ["Remise commerciale"], None), ("false", [], None)]
    assert read("inv_r16_br32_br33_remise_de_ligne_non_visee.xml") == [("false", [], None)]   # remise portée par la ligne
    # Document conforme au schéma : code de motif et deux motifs (le schéma en autorise plusieurs), dont un vide.
    text = (FIX / "inv_r16_br33_motif_absent.xml").read_text(encoding="utf-8")
    indicator = "    <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
    assert text.count(indicator) == 1
    text = text.replace(indicator, indicator
                        + "    <cbc:AllowanceChargeReasonCode> 95 </cbc:AllowanceChargeReasonCode>\n"
                        + "    <cbc:AllowanceChargeReason> Remise  commerciale </cbc:AllowanceChargeReason>\n"
                        + "    <cbc:AllowanceChargeReason></cbc:AllowanceChargeReason>\n")
    path = tmp_path / "remise_a_plusieurs_motifs.xml"
    path.write_text(text, encoding="utf-8", newline="\n")
    invoice = parse_ubl_invoice(str(path))
    (item,) = invoice.all_allowance_charges
    assert (item.reasons, item.reason_code) == ([" Remise  commerciale ", ""], " 95 ")
    assert item.location.path == "/ubl:Invoice/cac:AllowanceCharge" and item.location.document_level
    # Lecture existante de la vue de niveau document, inchangée : premier motif et code, espaces de bord retirés.
    (existing,) = invoice.allowance_charges
    assert (existing.reason, existing.reason_code) == ("Remise  commerciale", "95")
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.report["xsd_status"] == "PASSED" and result.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250


def test_data_added_for_lot_5_agree_with_what_the_parser_already_read():
    """Toutes les fixtures lisibles : le motif et le code de motif ajoutés au lot 5 décrivent les mêmes éléments
    que la lecture existante des remises et charges de niveau document, qui ne change pas."""
    parsed = compared = 0
    for path in sorted(FIX.glob("inv_*.xml")):
        if path.name == "inv_xml_malforme.xml":
            continue
        invoice = parse_ubl_invoice(str(path))
        parsed += 1
        document_level = [c for c in invoice.all_allowance_charges if c.location.document_level]
        assert len(document_level) == len(invoice.allowance_charges), path.name
        for item, existing in zip(document_level, invoice.allowance_charges):
            compared += 1
            first_reason = item.reasons[0].strip(" \t\r\n") if item.reasons else ""
            assert (first_reason or None) == existing.reason, path.name
            assert ((item.reason_code or "").strip(" \t\r\n") or None) == existing.reason_code, path.name
    # 27 remises et charges de niveau document dans les fixtures des lots 1 à 4, 32 dans celles du lot 5.
    # R16-a, clôture — attendu actualisé (jusqu'au lot 5 : 59) : les frontières BR-31 et BR-36 portent chacune
    # une remise ou une charge de niveau document (sans montant) : 59 + 2.
    assert parsed == EXPECTED_FIXTURE_COUNT - 1 and compared == 61


# ============================================================
# Choix du parser : propre au profil, sans effet sur les autres
# ============================================================

def test_profile_parser_selection_is_a_closed_table():
    tuple_args = dict(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1, document_type=DocumentType.INVOICE)
    # R15-b — attendu actualisé (avant : la seule entrée du profil EN 16931, et PEPPOL_BIS_UBL_INVOICE lu par
    # le parser historique du tuple) : la facture Peppol BIS est lue par le même parser que la facture EN 16931.
    assert PROFILE_PARSER_IDS == {PROFILE_ID: "ubl_invoice_en16931", "PEPPOL_BIS_UBL_INVOICE": "ubl_invoice_en16931"}
    assert PARSER_BINDINGS["ubl_invoice_en16931"] is parse_ubl_invoice
    # Sans profil, ou pour tout autre profil : parser historique du tuple.
    assert resolve_parser(**tuple_args).parser_id == "ubl_invoice"
    for other in ("AIFE_BASE_UBL_INVOICE", "AIFE_FULL_UBL_INVOICE", "INCONNU"):
        assert resolve_parser(**tuple_args, profile_id=other).parser_id == "ubl_invoice", other
    assert resolve_parser(**tuple_args, profile_id="PEPPOL_BIS_UBL_INVOICE").parser_id == "ubl_invoice_en16931"
    selected = resolve_parser(**tuple_args, profile_id=PROFILE_ID)
    assert selected.parser_id == "ubl_invoice_en16931" and selected.supported and selected.reason is ResolutionReason.OK
    # Le profil ne crée pas de parser pour un tuple non couvert.
    credit_note = resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1,
                                 document_type=DocumentType.CREDIT_NOTE, profile_id=PROFILE_ID)
    assert credit_note.parser_id == "ubl_creditnote"
    unknown_version = resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UNKNOWN,
                                     document_type=DocumentType.INVOICE, profile_id=PROFILE_ID)
    assert unknown_version.parser_id is None and unknown_version.reason is ResolutionReason.SYNTAX_VERSION_UNKNOWN
    with pytest.raises(ValueError):
        resolve_parser(**tuple_args, profile_id=123)
    assert parser_resolver.PARSER_COMPATIBILITY[(SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.INVOICE)] == (
        "ubl_invoice")


# ============================================================
# Service historique AIFE BASE : inchangé, aucune exécution croisée
# ============================================================

def test_same_invoice_two_entry_points_two_separate_results(monkeypatch, tmp_path):
    """La facture AIFE du projet porte le marqueur du noyau EN 16931."""
    assert detect_document(AIFE_INVOICE).resolved_profile_id == PROFILE_ID
    spies = _Spies(monkeypatch)
    legacy = validate_document(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"),
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert legacy.report["code_statut"] == 250 and legacy.report["profil"] == "BASE"
    assert legacy.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert legacy.trace.detection.resolved_profile_id is None                 # trace historique conservée
    assert legacy.trace.parser_used == "ubl_invoice" and legacy.trace.model_type == "Invoice"
    assert legacy.trace.ruleset_used == ("AIFE_BASE_INVOICE_V3_19",)
    assert spies.parsers["ubl_invoice"] == 1 and spies.parsers["ubl_invoice_en16931"] == 0
    assert len(spies.rules_called()) == 19 and not any(k.startswith("EN16931") for k in spies.rules_called())
    assert validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "facade"))["code_statut"] == 250

    # Détection automatique : profil du noyau EN 16931, schéma OASIS. Cette facture
    # AIFE F1 BASE n'a ni ligne ni montant à payer : sa structure n'est pas celle
    # d'une facture UBL complète, le contrôle s'arrête au schéma. Aucune règle AIFE.
    spies = _Spies(monkeypatch)
    detected = validate_document(str(AIFE_INVOICE), output_dir=str(tmp_path / "en16931"))
    assert detected.report["profil"] == PROFILE_ID and detected.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert detected.report["xsd_status"] == "FAILED" and detected.report["validation_level"] == "XSD_ONLY"
    assert set(_codes(detected.report)) == {"IRR_SYNTAX"} and detected.report["ruleset_used"] == []
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert not any("AIFE" in e["message"] or "F1BASE" in e["message"] for e in detected.report["erreurs"])


def test_only_the_core_en16931_profile_is_neutral_for_the_legacy_service():
    """R15-b — attendu actualisé (avant : la liste ne contenait que le profil du noyau EN 16931). Le profil
    EN 16931 reste le seul « neutre » au sens du marqueur porté par les factures AIFE ; PEPPOL_BIS_UBL_INVOICE
    y est ajouté à titre conservatoire (oracle V3 immuable, décision de la responsable attendue). La liste
    reste fermée : voir tests/test_ubl_invoice_peppol.py.
    Correctif « service historique et facture Peppol reconnue » (contrat R9) — attendu actualisé (avant :
    frozenset({PROFILE_ID, "PEPPOL_BIS_UBL_INVOICE"}), mesure conservatoire de R15-b) : la liste revient au
    seul profil du noyau EN 16931 ; la facture Peppol reconnue est refusée par le service historique (voir
    tests/test_legacy_service_recognised_profile.py)."""
    assert validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS == frozenset({PROFILE_ID})
    assert validator._detection_profiles(None, None) is None
    assert validator._detection_profiles(ValidationTargetContext(profile_id=PROFILE_ID), None) is None
    assert validator._detection_profiles(ValidationTargetContext(profile_id=CN_PROFILE_ID), None) is None
    kept = validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None)
    # Attendu actualisé (avant : « … not in (PROFILE_ID, "PEPPOL_BIS_UBL_INVOICE") ») : le profil Peppol reste
    # soumis à la détection du service historique.
    assert [p.profile_id for p in kept] == [p.profile_id for p in list_profiles() if p.profile_id != PROFILE_ID]
    assert "PEPPOL_BIS_UBL_INVOICE" in {p.profile_id for p in kept}
    assert CN_PROFILE_ID in {p.profile_id for p in kept}                       # un avoir reste reconnu


# ============================================================
# Catalogue des fixtures
# ============================================================

def test_fixture_catalogue_matches_the_files_and_the_observed_outcomes(tmp_path):
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert {row["fixture"] for row in rows} == {path.name for path in FIX.glob("inv_*.xml")}
    assert len(rows) == EXPECTED_FIXTURE_COUNT
    for row in rows:
        assert row["profil_vise"] == PROFILE_ID and row["resultat_attendu"] and row["erreurs_introduites"]
        report = _run(row["fixture"], tmp_path).report
        expected = row["resultat_attendu"]
        rules_executed = False
        if "XSD PASSED" in expected:
            # R16-a lot 1 : règles exécutées sauf version 2.0 déclarée (R15 : PARSED / NOT_EVALUATED partout).
            rules_executed = "regles executees" in expected
            violated = sorted(filter(None, row["regles_violees"].split(" ")))
            assert report["xsd_status"] == "PASSED", row["fixture"]
            assert report["validation_level"] == ("SEMANTIC_RULES" if rules_executed else "PARSED"), row["fixture"]
            if rules_executed:
                assert sorted({e["regle"] for e in report["erreurs"]}) == violated, row["fixture"]
                assert report["compliance_status"] == ("NON_COMPLIANT" if violated else "COMPLIANT"), row["fixture"]
                assert report["code_statut"] == (251 if violated else 250), row["fixture"]
            else:
                assert report["compliance_status"] == "NOT_EVALUATED" and not violated, row["fixture"]
        elif "XSD FAILED" in expected:
            assert report["xsd_status"] == "FAILED" and report["compliance_status"] == "NON_COMPLIANT", row["fixture"]
        elif "AVANT le XSD" in expected:
            assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["xsd_status"] == "NOT_RUN", row["fixture"]
        elif "profil non reconnu" in expected:
            assert report["processing_status"] == "UNKNOWN_PROFILE", row["fixture"]
        else:
            assert report["processing_status"] == "INPUT_REJECTED", row["fixture"]
        if not rules_executed:
            assert not row["regles_violees"], row["fixture"]
        assert report["ruleset_used"] == ([RULESET] if rules_executed else []), row["fixture"]
