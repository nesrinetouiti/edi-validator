# -*- coding: utf-8 -*-
"""R19 — support technique du profil PEPPOL_BIS_UBL_CREDITNOTE (avoir Peppol BIS Billing 3.0).

Peppol BIS Billing 3.0.21, avoir UBL 2.1 : reconnaissance sur les enfants directs de la racine CreditNote
par les deux conditions officielles — cbc:CustomizationID selon l'assertion PEPPOL-EN16931-R004 (« PREFIX +
format », même expression que la facture Peppol) et cbc:ProfileID égal au seul identifiant du processus de
facturation Billing 01 (support local, contrat WP07 R19-D.3/D.4) ; schéma OASIS UBL 2.1 CreditNote (même
fichier et même empreinte que l'avoir EN 16931) ; lecture par le parser et le modèle de l'avoir de R13,
inchangés ; plafond PARSED, conformité NOT_EVALUATED, aucune règle exécutée (les règles sont l'objet de R20).

Les trois autres identifiants de processus de la variable officielle $profile (France réglementé et non
réglementé, processus 02 avec réponse) sont hors de la capacité locale : le document n'est pas contrôlé et le
message le dit, sans le déclarer invalide au regard de Peppol.

Fixtures : tests/fixtures/creditnote_peppol/ (synthétiques, données fictives), dérivées des avoirs synthétiques
du projet ; catalogue CATALOGUE_FIXTURES_CREDITNOTE_PEPPOL.csv. Échantillon réel : l'exemple d'origine
OpenPeppol suivi sous data/real_cases/peppol/unsupported/ (octets protégés, lu seulement ; provenance de
release non établie, il n'est pas présenté comme l'exemple de la release 3.0.21).

Les onze tests nommés par le contrat (WP07, R19-G) portent leur nom exact ; les autres couvrent les cas
limites et la non-régression. Aucun contrôle ne dépend des fins de ligne du checkout.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

import pipeline.validator as validator
import profiles.detector as detector
import profiles.registry as registry
from models.credit_note import CreditNote
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from pipeline.input_handler import InputError
from pipeline.parser_resolver import (
    PARSER_BINDINGS,
    PARSER_ID_UBL_CREDITNOTE,
    PROFILE_PARSER_IDS,
    resolve_parser,
)
from pipeline.schema_resolver import resolve_schema
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import DocumentObservation, detect_document, resolve_profile
from profiles.models import (
    ContainerFormat,
    DetectionReason,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileStatus,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
)
from profiles.registry import (
    ResourceDescriptor,
    ResourceInventory,
    get_profile,
    list_profiles,
    load_resource_inventory,
    validate_registry,
)
from profiles.resolution_context import (
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    UBL_VERSION_POLICY_PROFILE_IDS,
    ValidationTargetContext,
)
from rules import dispatcher
from rules.ruleset_registry import get_ruleset

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_peppol"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
PEP_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol" / "unsupported" / "base-creditnote-correction.xml"
ORACLE = PROJECT_ROOT / "tests" / "fixtures" / "report_v3_baseline.json"

PROFILE_ID = "PEPPOL_BIS_UBL_CREDITNOTE"
EN_CN_ID = "EN16931_CORE_UBL_CREDITNOTE"
PEPPOL_INVOICE_ID = "PEPPOL_BIS_UBL_INVOICE"
XSD_PATH = "schemas/oasis_ubl_2_1/maindoc/UBL-CreditNote-2.1.xsd"
XSD_SHA256 = "a54651b1225052f811bf2ba01346f13f2454e7cc3e0be290c91dd680dc7b7b1a"
ORACLE_SHA256 = "e959b6a723d5eb4195d5b61034d6cab0ef5246dfc08dba10f8e79b1dbaa958b2"
REAL_SHA256 = "75ccf756138c7665d47949fe0d2ce97876d7420dbfa75b618a3fcd5b56b189b2"
DECLARED_RULESETS = ("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE")

# Valeurs officielles, écrites à la main (PEPPOL-EN16931-UBL.sch, release 3.0.21 : assertion R004, ligne 269 ;
# variable $profile, ligne 18).
P = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
P01 = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
PFR = "urn:peppol:france:billing:regulated"
PFN = "urn:peppol:france:billing:non-regulated"
P02 = "urn:peppol:bis:billing_with_response"
EN = "urn:cen.eu:en16931:2017"
SB_C = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:selfbilling:3.0"

MK_C = "MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004"
MK_NOT_C = "MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_NOT_R004"
MK_01 = "MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01"
MK_EN_CN = "MK_EN16931_UBL_CN_CUSTOMIZATIONID_EXACT"
MK_INV_C = "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004"
MK_INV_01 = "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_01"

# Messages et recommandations écrits à la main (texte exact).
PARSED_MESSAGE = (
    "Validation XSD et lecture du document réussies. Le profil 'PEPPOL_BIS_UBL_CREDITNOTE' est déclaré au niveau "
    "maximal PARSED : aucune règle métier n'a été évaluée (conformité non évaluée).")
VERSION_2_0_NOTE = (
    " Le document déclare la version UBL 2.0 (cbc:UBLVersionID) : sa structure a été contrôlée avec le schéma "
    "UBL 2.1, mais les règles métier de ce profil ne sont pas exécutées pour un document déclaré en version 2.0.")
PARSED_RECOMMENDATION = (
    "Aucune correction du document n'est demandée par ce message : le contrôle s'est arrêté à l'étape prévue "
    "pour ce profil. Les vérifications qui n'ont pas été réalisées sont indiquées dans le message.")
# R20, lot 1 : refus des règles pour une version UBL 2.0 déclarée (texte écrit à la main).
VERSION_2_0_MESSAGE = (
    "La structure du document est correcte, mais ses règles métier n'ont pas été contrôlées : le document indique "
    "la version UBL 2.0, alors que ces contrôles portent sur la version 2.1. Sa conformité n'a donc pas été évaluée.")
UNRECOGNISED_MESSAGE = (
    "Le profil de facturation de ce document n'a pas pu être reconnu. Le document n'a donc pas été contrôlé : "
    "ni sa structure ni ses règles métier n'ont été vérifiées.")


def _process_message(process_id):
    return (
        f"Ce document se présente comme un avoir Peppol BIS Billing 3.0 qui indique le processus Peppol "
        f"« {process_id} ». Cette version du validateur ne prend en charge, pour un avoir Peppol, que le processus "
        f"de facturation « urn:fdc:peppol.eu:2017:poacc:billing:01:1.0 » : ce processus est hors de sa capacité, "
        f"ce qui ne signifie pas que le document est invalide au regard de Peppol. Le document n'a donc pas été "
        f"contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.")


def _run(path, tmp_path, **kwargs):
    return validate_document(str(path), output_dir=str(tmp_path), **kwargs)


def _target(path, tmp_path, profile_id):
    return _run(path, tmp_path, service_context=ValidationTargetContext(profile_id=profile_id))


def _codes(report):
    return [e["code"] for e in report["erreurs"]]


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


class _Spies:
    """Compte les appels réels des parsers, des implémentations de règles, de la résolution des rulesets et du
    dispatch, et relève chaque schéma réellement exécuté (chemin relatif à la racine du projet)."""

    def __init__(self, monkeypatch):
        self.parsers = {key: 0 for key in PARSER_BINDINGS}
        self.rules = {key: 0 for key in dispatcher.IMPLEMENTATION_BINDINGS}
        self.steps = {"resolve_rulesets": 0, "dispatch_rules": 0}
        self.schemas = []
        bindings = dict(PARSER_BINDINGS)
        for key, function in PARSER_BINDINGS.items():
            if function is not None:
                bindings[key] = self._count(self.parsers, key, function)
        monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", {
            key: self._count(self.rules, key, function)
            for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()})
        for name in self.steps:
            monkeypatch.setattr(validator, name, self._count(self.steps, name, getattr(validator, name)))
        real_selected = validator._validate_selected_xsd

        def selected_spy(accepted, xsd_file, *args, **kwargs):
            self.schemas.append(Path(xsd_file).resolve().relative_to(PROJECT_ROOT).as_posix())
            return real_selected(accepted, xsd_file, *args, **kwargs)

        monkeypatch.setattr(validator, "_validate_selected_xsd", selected_spy)
        real_legacy = validator.validate_xsd

        def legacy_spy(accepted, **kwargs):
            # Validateur historique : seul un schéma réellement exécuté est relevé (sa garde « type
            # documentaire » refuse un avoir sans exécuter aucun schéma).
            result = real_legacy(accepted, **kwargs)
            if result.xsd_used is not None:
                self.schemas.append(kwargs.get("xsd_path") or result.xsd_used)
            return result

        monkeypatch.setattr(validator, "validate_xsd", legacy_spy)

    @staticmethod
    def _count(counter, key, function):
        def spy(*args, **kwargs):
            counter[key] += 1
            return function(*args, **kwargs)
        return spy

    def rules_called(self):
        return {key for key, count in self.rules.items() if count}

    def nothing_was_executed(self):
        return (self.schemas == [] and sum(self.parsers.values()) == 0 and self.rules_called() == set()
                and self.steps == {"resolve_rulesets": 0, "dispatch_rules": 0})

    def read_once_then_composition(self):
        """R20, lot 1 : schéma de l'avoir exécuté une fois, parser de l'avoir appelé une fois, puis la composition
        déclarée du profil — les 30 règles de l'avoir EN 16931 et les 10 règles Peppol de l'avoir, chacune une
        fois ; aucune autre règle (ni AIFE, ni facture, ni CII)."""
        expected = {key for key in self.rules if key.startswith(("EN16931-CN.", "PEPPOL-CN."))}
        return (self.schemas == [XSD_PATH]
                and self.parsers == {key: (1 if key == PARSER_ID_UBL_CREDITNOTE else 0) for key in self.parsers}
                # R20, lot 2 — attendu actualisé (avant : 30 + 10) : 30 + 17 règles.
                # R20, lot 3 — attendu actualisé (avant : 30 + 17) : 30 + 27 règles.
                and len(expected) == 30 + 27 and self.rules_called() == expected
                and all(self.rules[key] == 1 for key in expected)
                and self.steps == {"resolve_rulesets": 1, "dispatch_rules": 1})

    def read_once_without_rules(self):
        """Schéma de l'avoir exécuté une fois, parser de l'avoir appelé une fois, rien d'autre."""
        return (self.schemas == [XSD_PATH]
                and self.parsers == {key: (1 if key == PARSER_ID_UBL_CREDITNOTE else 0) for key in self.parsers}
                and self.rules_called() == set() and self.steps == {"resolve_rulesets": 0, "dispatch_rules": 0})


# ============================================================
# Détection : table de chaque fixture
# ============================================================

INSUFFICIENT = DetectionReason.PROFILE_MARKERS_INSUFFICIENT
UNKNOWN = DetectionReason.UNKNOWN_PROFILE
# fixture -> (profil résolu, raison, marqueurs reconnus, type de document) ; None : rejet à l'entrée.
CN, UNK = DocumentType.CREDIT_NOTE, DocumentType.UNKNOWN
DETECTION = {
    "cnp_valide_billing_01.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_donnees_multi_taux_remises_devises.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_marqueur_suffixe_extension.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_marqueur_espaces_xml.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    # CustomizationID présent et refusé par R004 (assertion fatale) : positivement exclu, aucune preuve partielle.
    "cnp_marqueur_double_deux_points.xml": (None, UNKNOWN, (), CN),
    "cnp_marqueur_prefixe_tronque.xml": (None, UNKNOWN, (), CN),
    "cnp_marqueur_casse_differente.xml": (None, UNKNOWN, (), CN),
    "cnp_specification_aunz.xml": (None, UNKNOWN, (), CN),
    "cnp_self_billing.xml": (None, UNKNOWN, (), CN),
    # CustomizationID absent, vide, hors espace de noms cbc ou en double, processus Billing 01 présent : partiel.
    "cnp_marqueur_namespace_faux.xml": (None, INSUFFICIENT, (MK_01,), CN),
    "cnp_marqueur_customization_absent.xml": (None, INSUFFICIENT, (MK_01,), CN),
    "cnp_marqueur_customization_vide.xml": (None, INSUFFICIENT, (MK_01,), CN),
    "cnp_marqueur_customization_duplique.xml": (None, INSUFFICIENT, (MK_01,), CN),
    # CustomizationID conforme ; processus absent, vide, en double, inconnu, ou hors capacité locale.
    "cnp_processus_absent.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_vide.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_duplique.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_inconnu.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_02_reponse.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_france_regulated.xml": (None, INSUFFICIENT, (MK_C,), CN),
    "cnp_processus_france_non_regulated.xml": (None, INSUFFICIENT, (MK_C,), CN),
    # Racine inconnue du détecteur : ni syntaxe ni type établis.
    "cnp_self_billing_racine.xml": (None, UNKNOWN, (), UNK),
    "cnp_racine_namespace_faux.xml": (None, UNKNOWN, (), UNK),
    # Valeur EN 16931 stricte : avoir EN 16931, jamais Peppol.
    "cnp_en16931_strict_processus_billing_01.xml": (EN_CN_ID, None, (MK_EN_CN,), CN),
    # Version et structure : la reconnaissance du profil n'en dépend pas.
    "cnp_version_ubl_2_1.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_2_0.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_2_2.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_1_0.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_vide.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_espaces.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_malformee.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_version_ubl_contradictoire.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_structure_une_erreur.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_structure_plusieurs_erreurs.xml": (PROFILE_ID, None, (MK_C, MK_01), CN),
    "cnp_entree_xml_illisible.xml": None,
    "cnp_entree_doctype_entite_externe.xml": None,
}
RECOGNISED = sorted(name for name, expected in DETECTION.items() if expected and expected[0] == PROFILE_ID)
EXPECTED_FIXTURE_COUNT = 35                 # fixtures de R19 (support technique)
# R20, lot 2 — attendu actualisé (avant : 37, fixtures du lot 1) : 37 + 38.
# R20, lot 3 — attendu actualisé (avant : 75, lots 1 et 2) : 37 + 38 + 56.
EXPECTED_R20_FIXTURE_COUNT = 131            # fixtures de R20, lots 1 à 3 (règles) : cnp_r20_*.xml
COMPOSITION = ["EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"]
# Variantes de version et de structure : reconnues, mais arrêtées avant ou au contrôle de structure.
READ_AND_STOPPED = sorted(set(RECOGNISED) - {
    "cnp_version_ubl_2_2.xml", "cnp_version_ubl_1_0.xml", "cnp_version_ubl_vide.xml", "cnp_version_ubl_espaces.xml",
    "cnp_version_ubl_malformee.xml", "cnp_version_ubl_contradictoire.xml", "cnp_structure_une_erreur.xml",
    "cnp_structure_plusieurs_erreurs.xml"})


def test_detection_table_covers_every_fixture():
    # R20, lot 1 — attendu actualisé (avant : la table couvrait tous les fichiers cnp_*.xml) : elle couvre les 35
    # fixtures de R19 ; les 37 fixtures de règles cnp_r20_*.xml, toutes reconnues, ont leur propre table
    # (tests/test_peppol_creditnote_rules.py).
    every = sorted(p.name for p in FIX.glob("cnp_*.xml"))
    r20 = [name for name in every if name.startswith("cnp_r20_")]
    assert len(r20) == EXPECTED_R20_FIXTURE_COUNT and len(every) == EXPECTED_FIXTURE_COUNT + EXPECTED_R20_FIXTURE_COUNT
    assert all(detect_document(FIX / name).resolved_profile_id == PROFILE_ID for name in r20)
    every = [name for name in every if name not in r20]
    assert sorted(DETECTION) == every and len(every) == EXPECTED_FIXTURE_COUNT
    assert len(RECOGNISED) == 14 and len(READ_AND_STOPPED) == 6
    assert sum(1 for e in DETECTION.values() if e and e[1] is UNKNOWN) == 7
    assert sum(1 for e in DETECTION.values() if e and e[1] is INSUFFICIENT) == 11


@pytest.mark.parametrize("name", sorted(DETECTION))
def test_detection_of_each_fixture(name):
    expected = DETECTION[name]
    if expected is None:
        with pytest.raises(InputError) as error:
            detect_document(FIX / name)
        assert error.value.code == "IRR_XML_MALFORMED"
        return
    profile_id, reason, markers, document_type = expected
    detection = detect_document(FIX / name)
    assert detection.document_type is document_type
    assert detection.resolved_profile_id == profile_id and detection.reason is reason
    assert detection.matched_markers == markers
    assert detection.syntax_version is SyntaxVersion.UNKNOWN                    # jamais déduite du document
    assert detection.resolved_profile_id != PEPPOL_INVOICE_ID                   # jamais la facture Peppol


# ============================================================
# Tests nommés par le contrat (WP07, R19-G)
# ============================================================

def test_peppol_creditnote_standard_billing_markers():
    """Déclaration du profil et reconnaissance de la paire standard Billing 01."""
    validate_registry()
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED                  # jamais SUPPORTED
    # R20, lot 1 — attendu actualisé (avant : plafond PARSED, aucune règle) : la composition déclarée s'exécute.
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.syntax is SyntaxType.UBL and profile.syntax_version is SyntaxVersion.UBL_2_1
    assert profile.document_type is DocumentType.CREDIT_NOTE and profile.container_format is ContainerFormat.XML
    assert profile.schema_ref == "PEPPOL_BIS_CREDITNOTE_SCHEMA" and profile.declared_rulesets == DECLARED_RULESETS
    assert profile.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
    assert profile.required_marker_ids == (MK_C,) and profile.optional_marker_ids == ()
    assert [m.marker_id for m in profile.detection_markers] == [MK_C, MK_01]
    assert profile.forbidden_marker_ids == (MK_NOT_C,)
    expression = profile.composite_marker_expression
    assert expression.all_of == (MK_C,) and expression.any_of == (MK_01,) and expression.none_of == ()
    assert expression.source_version == "3.0.21" and "R004" in expression.source_ref
    assert "62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3" in expression.source_ref
    assert "BILLING_01" in expression.source_ref
    by_id = {m.marker_id: m for m in profile.detection_markers + profile.forbidden_markers}
    # Mêmes expressions que la facture Peppol (texte écrit à la main) : R004, son complément exact, Billing 01.
    assert by_id[MK_C].marker_type is MarkerType.CUSTOMIZATION_ID and by_id[MK_C].value == (
        r"[ \t\r\n]*urn:cen\.eu:en16931:2017\#compliant\#urn:fdc:peppol\.eu:2017:poacc:billing:3\.0"
        r"(?:(?!::)[\s\S])*")
    assert by_id[MK_NOT_C].marker_type is MarkerType.CUSTOMIZATION_ID
    assert by_id[MK_NOT_C].value == r"(?!(?:" + by_id[MK_C].value + r")\Z)[\s\S]*"
    assert by_id[MK_01].marker_type is MarkerType.PROFILE_ID
    assert by_id[MK_01].value == r"[ \t\r\n]*urn:fdc:peppol\.eu:2017:poacc:billing:01:1\.0[ \t\r\n]*"
    invoice = {m.marker_id: m for m in get_profile(PEPPOL_INVOICE_ID).detection_markers}
    assert by_id[MK_C].value == invoice[MK_INV_C].value and by_id[MK_01].value == invoice[MK_INV_01].value
    for marker in by_id.values():
        assert marker.match_mode is MarkerMatchMode.REGEX and marker.source_version == "3.0.21" and marker.source_id
    assert registry.PEPPOL_BIS_CREDITNOTE_PROCESS_IDS == (P01,)
    assert registry.PEPPOL_BIS_CREDITNOTE_PROCESS_IDS_OUTSIDE_LOCAL_SUPPORT == (PFR, PFN, P02)
    assert profile.normative_source_refs == (
        registry.PEPPOL_PROFILEID_SOURCE_REF, registry.PEPPOL_BIS_CREDITNOTE_XSD_SOURCE_REF,
        registry.PEPPOL_BIS_CREDITNOTE_MARKERS_SOURCE_REF)
    assert PROFILE_ID in INTERNAL_TARGET_CONTEXT_PROFILE_IDS and PROFILE_ID in UBL_VERSION_POLICY_PROFILE_IDS
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    # Reconnaissance : fixture de référence et exemple d'origine OpenPeppol, valeurs observées telles qu'écrites.
    for path in (FIX / "cnp_valide_billing_01.xml", REAL):
        detection = detect_document(path)
        assert detection.resolved_profile_id == PROFILE_ID and detection.reason is None
        assert detection.matched_markers == (MK_C, MK_01)
        assert detection.customization_id == P and detection.profile_id_value == P01
    spaces = detect_document(FIX / "cnp_marqueur_espaces_xml.xml")
    assert spaces.customization_id == "\n    \t \r" + P + "\n  " and spaces.profile_id_value == " \t\n    " + P01 + "\r\n  "
    suffix = detect_document(FIX / "cnp_marqueur_suffixe_extension.xml")
    assert suffix.customization_id == P + "#conformant#urn:exemple:extension:1.0"


def test_peppol_creditnote_reuses_r13_parser(monkeypatch, tmp_path):
    """Le parser et le modèle de l'avoir de R13 sont réutilisés tels quels : aucun second parser."""
    assert PROFILE_ID not in PROFILE_PARSER_IDS                                 # aucun parser propre au profil
    resolution = resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1,
                                document_type=DocumentType.CREDIT_NOTE, profile_id=PROFILE_ID)
    assert resolution.supported and resolution.parser_id == PARSER_ID_UBL_CREDITNOTE == "ubl_creditnote"
    assert PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE] is parse_ubl_creditnote
    models = []

    def keep(path):
        model = parse_ubl_creditnote(path)
        models.append(model)
        return model

    spies = _Spies(monkeypatch)
    spied = dict(validator.PARSER_BINDINGS)
    counted = spied[PARSER_ID_UBL_CREDITNOTE]
    spied[PARSER_ID_UBL_CREDITNOTE] = lambda path: (counted(path), keep(path))[1]
    monkeypatch.setattr(validator, "PARSER_BINDINGS", spied)
    result = _run(FIX / "cnp_valide_billing_01.xml", tmp_path)
    assert result.trace.parser_used == "ubl_creditnote" and result.trace.model_type == "CreditNote"
    # R20, lot 1 — attendu actualisé (avant : « spies.read_once_without_rules() ») : après la même lecture
    # unique, la composition déclarée s'exécute ; toujours aucun second parser.
    assert spies.read_once_then_composition()
    (model,) = models
    assert type(model) is CreditNote and model.document_type == "CreditNote"
    assert model.credit_note_id == "AV-2026-0042" and model.credit_note_type_code == "381"
    assert model.customization_id == P and model.profile_id == P01
    assert [line.line_id for line in model.lines] == ["1"] and model.billing_references[0].invoice_id == "FA-2026-0100"
    # Même lecture que l'avoir EN 16931 du même contenu (seuls les deux marqueurs diffèrent ; la ligne
    # cbc:ProfileID ajoutée décale d'une ligne les numéros de ligne XML conservés par le modèle).
    en = parse_ubl_creditnote(str(CN_FIX / "cn_en16931_valide.xml"))

    def values(cn):
        totals = cn.monetary_total
        return (
            [(l.line_id, l.credited_quantity.value, l.credited_quantity.unit_code, l.line_extension_amount.value,
              l.item_name, l.price_amount.value, l.tax_category.category_id, l.tax_category.percent) for l in cn.lines],
            [(a.raw_text, a.value, a.currency_id) for a in (
                totals.line_extension_amount, totals.tax_exclusive_amount, totals.tax_inclusive_amount,
                totals.payable_amount)],
            [(t.tax_amount.value, t.tax_amount.currency_id,
              [(s.taxable_amount.value, s.tax_amount.value, s.category.category_id, s.category.percent)
               for s in t.subtotals]) for t in cn.tax_totals],
            (cn.seller.registration_name, cn.seller.vat_identifiers, cn.buyer.registration_name),
            (cn.credit_note_id, cn.issue_date, cn.document_currency_code, cn.buyer_reference))

    assert values(model) == values(en)
    assert model.lines[0].source_line == en.lines[0].source_line + 1


def test_peppol_creditnote_xsd_before_parser(monkeypatch, tmp_path):
    """Le schéma OASIS UBL 2.1 CreditNote est exécuté avant le parser ; un échec de structure arrête tout."""
    inventory = load_resource_inventory()
    descriptor = inventory.resources["PEPPOL_BIS_CREDITNOTE_SCHEMA"]
    assert descriptor.enabled and descriptor.relative_path == XSD_PATH and descriptor.sha256 == XSD_SHA256
    assert hashlib.sha256((PROJECT_ROOT / XSD_PATH).read_bytes()).hexdigest() == XSD_SHA256
    descriptor.validate(PROJECT_ROOT)
    en = inventory.resources["EN16931_UBL_CREDITNOTE_SCHEMA"]
    assert (en.relative_path, en.sha256, en.version) == (descriptor.relative_path, descriptor.sha256, descriptor.version)
    # Parcours nominal : structure contrôlée puis lecture, dans cet ordre.
    result = _run(FIX / "cnp_valide_billing_01.xml", tmp_path / "ok")
    steps = result.trace.executed_steps
    assert steps.index(validator.STEP_XSD) < steps.index(validator.STEP_PARSE)
    assert result.trace.schema_resolution.xsd_path == XSD_PATH and result.trace.xsd_used == "UBL-CreditNote-2.1.xsd"
    # Échec de structure : aucun parser, aucune règle ; messages au nom du schéma réellement exécuté.
    for name, count in (("cnp_structure_une_erreur.xml", 1), ("cnp_structure_plusieurs_erreurs.xml", 2)):
        spies = _Spies(monkeypatch)
        report = _run(FIX / name, tmp_path / name).report
        assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
        assert report["compliance_status"] == "NON_COMPLIANT" and report["ruleset_used"] == []
        assert _codes(report) == ["IRR_SYNTAX"] * count and report["profile_id"] == PROFILE_ID
        assert spies.schemas == [XSD_PATH] and sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
        text = json.dumps(report, ensure_ascii=False)
        assert "F1BASE" not in text and "AIFE" not in text and "Invoice-2.1" not in text
        monkeypatch.undo()


# R20, lot 1 — attendus actualisés pour les trois premières lignes (avant, toutes trois : COMPLETED, PARSED, PASSED,
# carte MAX_VALIDATION_LEVEL_REACHED, aucune règle). Désormais : déclaration absente ou « 2.1 » — les règles
# s'exécutent (aucun code) ; « 2.0 » — structure contrôlée, document lu, règles refusées par la version déclarée
# (RULESET_INCOMPATIBLE), comme pour l'avoir EN 16931 et la facture Peppol. Les quatre refus avant tout contrôle
# sont inchangés.
@pytest.mark.parametrize("name, processing, level, xsd_status, code", [
    ("cnp_valide_billing_01.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),
    ("cnp_version_ubl_2_1.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),
    ("cnp_version_ubl_2_0.xml", "UNSUPPORTED_PROFILE", "PARSED", "PASSED", "RULESET_INCOMPATIBLE"),
    ("cnp_version_ubl_1_0.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("cnp_version_ubl_vide.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("cnp_version_ubl_espaces.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("cnp_version_ubl_malformee.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
])
def test_peppol_creditnote_unknown_version_policy(monkeypatch, tmp_path, name, processing, level, xsd_status, code):
    """Politique de version de R13 : absente ou « 2.1 » exacte → structure et lecture ; « 2.0 » exacte → structure
    et lecture, règles jamais exécutées ; toute autre déclaration → refus avant tout contrôle. La version observée
    par la détection reste UNKNOWN : une déclaration n'est jamais convertie en observation."""
    spies = _Spies(monkeypatch)
    result = _run(FIX / name, tmp_path)
    report = result.report
    assert result.trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert report["processing_status"] == processing and report["validation_level"] == level
    assert report["xsd_status"] == xsd_status and report["profile_id"] == PROFILE_ID
    if code is None:
        # Version acceptée : la composition déclarée s'exécute, sans violation.
        assert report["compliance_status"] == "COMPLIANT" and _codes(report) == []
        assert report["ruleset_used"] == COMPOSITION and spies.read_once_then_composition()
        assert report["syntax_version"] == "UBL_2_1"
        return
    assert report["compliance_status"] == "NOT_EVALUATED"
    assert _codes(report) == [code] and report["ruleset_used"] == []
    if xsd_status == "NOT_RUN":
        assert spies.nothing_was_executed() and result.trace.schema_resolution.supported is False
        assert report["xsd_used"] is None and report["syntax_version"] == "UNKNOWN"
        assert report["erreurs"][0]["message"].startswith("La version UBL indiquée dans le document n'est pas acceptée : ")
    else:
        assert spies.read_once_without_rules() and report["syntax_version"] == "UBL_2_1"
        # R20, lot 1 — attendu actualisé (avant : message du plafond PARSED suivi de VERSION_2_0_NOTE) : le message
        # de refus des règles pour une version 2.0 déclarée, celui de l'avoir EN 16931 et de la facture Peppol.
        assert report["erreurs"][0]["message"] == VERSION_2_0_MESSAGE


@pytest.mark.parametrize("name, code", [
    ("cnp_version_ubl_contradictoire.xml", "SYNTAX_VERSION_UNKNOWN"),
    ("cnp_version_ubl_2_2.xml", "UNSUPPORTED_PROFILE"),
])
def test_peppol_creditnote_rejects_conflicting_version(monkeypatch, tmp_path, name, code):
    """Déclaration contradictoire (2.0 puis 2.1) ou version supérieure à 2.1 : refus contrôlé avant tout schéma,
    sans choix d'une occurrence ni rabattement vers une version inconnue ; même refus sous cible explicite."""
    spies = _Spies(monkeypatch)
    for result in (_run(FIX / name, tmp_path / "auto"), _target(FIX / name, tmp_path / "cible", PROFILE_ID)):
        report = result.report
        assert report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(report) == [code]
        assert report["xsd_status"] == "NOT_RUN" and report["compliance_status"] == "NOT_EVALUATED"
        assert result.trace.schema_resolution.supported is False and result.trace.schema_resolution.xsd_path is None
    assert spies.nothing_was_executed()
    detail = {"cnp_version_ubl_contradictoire.xml": "elle est indiquée plusieurs fois (valeurs lues : « 2.0 » ; « 2.1 »)",
              "cnp_version_ubl_2_2.xml": "elle est supérieure à la version 2.1 prise en charge (valeur lue : « 2.2 »)"}
    assert report["erreurs"][0]["message"] == (
        f"La version UBL indiquée dans le document n'est pas acceptée : {detail[name]}. Le document n'a donc pas été "
        f"contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.")


def test_peppol_creditnote_rejects_self_billing(monkeypatch, tmp_path):
    """Self-Billing n'est pas Billing : l'identifiant de spécification Self-Billing ne satisfait pas R004 (document
    positivement exclu) ; la racine SelfBilledCreditNote est inconnue du détecteur. Aucun repli, rien d'exécuté,
    et la cible explicite ne force jamais le profil."""
    assert not re.fullmatch(registry.PEPPOL_BIS_CUSTOMIZATION_REGEX, SB_C)
    spies = _Spies(monkeypatch)
    for name in ("cnp_self_billing.xml", "cnp_self_billing_racine.xml"):
        auto = _run(FIX / name, tmp_path / name / "auto")
        assert auto.trace.detection.resolved_profile_id is None and auto.trace.profile is None
        assert auto.report["processing_status"] == "UNKNOWN_PROFILE" and _codes(auto.report) == ["UNKNOWN_PROFILE"]
        assert auto.report["profile_id"] is None and auto.report["erreurs"][0]["message"] == UNRECOGNISED_MESSAGE
        forced = _target(FIX / name, tmp_path / name / "cible", PROFILE_ID)
        assert forced.trace.selected_profile_id is None and forced.report["xsd_status"] == "NOT_RUN"
        assert forced.report["processing_status"] == "UNSUPPORTED_PROFILE"
    assert spies.nothing_was_executed()


def test_peppol_creditnote_no_invoice_fallback(monkeypatch, tmp_path):
    """Avoir et facture Peppol ne se confondent jamais, dans aucun sens ; aucun repli vers AIFE ni EN 16931."""
    # Mêmes marqueurs : la racine décide (le type documentaire filtre les candidats du détecteur).
    for document_type, expected in ((DocumentType.INVOICE, PEPPOL_INVOICE_ID), (DocumentType.CREDIT_NOTE, PROFILE_ID)):
        result = resolve_profile(_observation(P, P01, document_type))
        assert result.resolved_profile_id == expected and result.reason is None
    # Les quatre processus de la facture Peppol restent reconnus pour une facture.
    for process in (P01, PFR, PFN, P02):
        assert resolve_profile(_observation(P, process, DocumentType.INVOICE)).resolved_profile_id == PEPPOL_INVOICE_ID
    spies = _Spies(monkeypatch)
    invoice = PEP_FIX / "pep_valide_processus_01.xml"
    credit_note = FIX / "cnp_valide_billing_01.xml"
    # Cible « avoir Peppol » sur une facture Peppol, cible « facture Peppol » sur un avoir Peppol : refus R6.
    for path, target in ((invoice, PROFILE_ID), (credit_note, PEPPOL_INVOICE_ID), (credit_note, EN_CN_ID),
                         (credit_note, "EN16931_CORE_UBL_INVOICE")):
        forced = _target(path, tmp_path / target / path.stem, target)
        assert forced.trace.schema_resolution.supported is False, (path.name, target)
        assert forced.trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE, (path.name, target)
        assert forced.report["processing_status"] == "UNSUPPORTED_PROFILE" and forced.report["xsd_status"] == "NOT_RUN"
        assert forced.report["erreurs"][0]["message"] == (
            "Le profil de facturation demandé ne peut pas être appliqué à ce document : le document relève d'un "
            "autre profil de facturation. Un profil demandé n'est jamais imposé à un document qui ne l'indique pas. "
            "Le document n'a donc pas été contrôlé.")
    assert spies.nothing_was_executed()
    # Service historique AIFE BASE (facture) sur l'avoir Peppol : réponse historique inchangée, aucun schéma.
    legacy = validate_invoice(str(credit_note), output_dir=str(tmp_path / "legacy"))
    assert legacy["code_statut"] == 251 and _codes(legacy) == ["UNSUPPORTED_DOCUMENT_TYPE"]
    assert legacy["xsd_used"] is None and legacy["ruleset_used"] == [] and legacy["profil"] == "UNSUPPORTED"
    assert spies.nothing_was_executed()
    # Parcours automatique : seul le parser de l'avoir est appelé, jamais celui d'une facture.
    _run(credit_note, tmp_path / "auto")
    assert spies.parsers["ubl_invoice"] == spies.parsers["ubl_invoice_en16931"] == 0
    assert spies.parsers["ubl_creditnote"] == 1


@pytest.mark.parametrize("name, process", [
    ("cnp_processus_02_reponse.xml", P02),
    ("cnp_processus_france_regulated.xml", PFR),
    ("cnp_processus_france_non_regulated.xml", PFN),
])
def test_peppol_creditnote_process_outside_local_support(monkeypatch, tmp_path, name, process):
    """Processus officiels autres que Billing 01 : hors capacité locale, pas invalides. Le document n'est pas
    contrôlé et le message le dit honnêtement ; la même paire sur une facture est reconnue (facture Peppol)."""
    spies = _Spies(monkeypatch)
    result = _run(FIX / name, tmp_path)
    report = result.report
    assert result.trace.detection.reason is INSUFFICIENT and result.trace.detection.matched_markers == (MK_C,)
    assert result.trace.profile is None and report["profile_id"] is None and report["profil"] == "INCONNU"
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["validation_level"] == "DETECTION_ONLY" and report["xsd_status"] == "NOT_RUN"
    assert _codes(report) == ["PROFILE_MARKERS_INSUFFICIENT"] and spies.nothing_was_executed()
    (entry,) = report["erreurs"]
    assert entry["message"] == _process_message(process)
    assert "invalide au regard" in entry["message"] and "ne signifie pas" in entry["message"]
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}
    assert resolve_profile(_observation(P, process, DocumentType.INVOICE)).resolved_profile_id == PEPPOL_INVOICE_ID
    # Processus inconnu, absent, vide ou en double : message ordinaire « non reconnu », jamais « hors capacité ».
    for other in ("cnp_processus_inconnu.xml", "cnp_processus_absent.xml", "cnp_processus_vide.xml",
                  "cnp_processus_duplique.xml", "cnp_marqueur_customization_absent.xml"):
        plain = _run(FIX / other, tmp_path / other).report
        assert plain["erreurs"][0]["message"] == UNRECOGNISED_MESSAGE, other
    # Espaces XML de bord autour d'un processus hors capacité : même diagnostic (égalité après normalize-space).
    spaced = _derive(tmp_path, "processus_02_espaces.xml", P01, "\n  " + process + " \t")
    assert _run(spaced, tmp_path / "espaces").report["erreurs"][0]["message"] == _process_message(process)
    # Le même processus, mais sans identifiant de spécification Peppol établi (en double : non évaluable ; absent ;
    # ou refusé par R004) : le document ne se présente pas comme un avoir Peppol — message ordinaire.
    identification = f"  <cbc:CustomizationID>{P}</cbc:CustomizationID>\n  <cbc:ProfileID>{P01}</cbc:ProfileID>"
    for label, customization in (("double", f"  <cbc:CustomizationID>{P}</cbc:CustomizationID>\n" * 2),
                                 ("absent", ""), ("r004", f"  <cbc:CustomizationID>{P}::x</cbc:CustomizationID>\n")):
        path = _derive(tmp_path, f"processus_hors_capacite_{label}.xml", identification,
                       customization + f"  <cbc:ProfileID>{process}</cbc:ProfileID>")
        other = _run(path, tmp_path / label).report
        assert other["processing_status"] == "UNKNOWN_PROFILE", label
        assert other["erreurs"][0]["message"] == UNRECOGNISED_MESSAGE, label


@pytest.mark.parametrize("code", ["381", "396", "81", "83", "532", "380", "999", ""])
def test_peppol_creditnote_type_codes(monkeypatch, tmp_path, code):
    """Code de type d'avoir (BT-3) : lu et conservé tel quel par le modèle, sans intervenir dans la
    reconnaissance. La liste P0101 (381, 396, 81, 83, 532) n'existe que dans l'artefact OpenPeppol (réserve A3) :
    elle n'est ni copiée ni contrôlée à R19 — un code hors de cette liste n'est pas signalé ici (règle de R20)."""
    path = _derive(tmp_path, f"type_{code or 'vide'}.xml", "<cbc:CreditNoteTypeCode>381</cbc:CreditNoteTypeCode>",
                   f"<cbc:CreditNoteTypeCode>{code}</cbc:CreditNoteTypeCode>")
    detection = detect_document(path)
    assert detection.resolved_profile_id == PROFILE_ID and detection.matched_markers == (MK_C, MK_01)
    models = []
    real = PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE]
    monkeypatch.setattr(validator, "PARSER_BINDINGS", {
        **PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE: lambda p: models.append(real(p)) or models[-1]})
    report = _run(path, tmp_path / "out").report
    # R20, lot 1 — attendu actualisé (avant : niveau PARSED, carte MAX_VALIDATION_LEVEL_REACHED, conformité non
    # évaluée) : la composition s'exécute. Seul le code vide est signalé, par la règle EN 16931 du type de document
    # (BR-04) ; la liste P0101 reste non livrée (réserve A3) : 380 et 999 ne sont pas signalés.
    # R20, lot 3 — attendu actualisé (avant : ["BR-04"] pour le code vide) : l'élément vide est aussi signalé par
    # PEPPOL-EN16931-R008 (élément présent mais vide) ; P0101 reste non livrée.
    assert report["validation_level"] == "SEMANTIC_RULES"
    assert [e["regle"] for e in report["erreurs"]] == ([] if code else ["BR-04", "PEPPOL-EN16931-R008"])
    assert report["compliance_status"] == ("COMPLIANT" if code else "NON_COMPLIANT")
    (model,) = models
    # Tel qu'écrit ; un élément vide est lu comme absent (None), jamais remplacé par un code supposé.
    assert model.credit_note_type_code == (code or None)
    # Aucune liste de codes Peppol n'est inventoriée ni chargée.
    inventory = load_resource_inventory()
    assert not any(re.search(r"PEPPOL|P0101|CL007|CL008", key) for key in inventory.code_lists)
    # R20, lot 3 — attendu actualisé (avant : aucune liste déclarée) : seules les quatre listes CEN des règles
    # CL002, CL003, CL006 et CL001 sont déclarées ; aucune liste Peppol (P0101, CL007, CL008).
    assert get_ruleset("PEPPOL_BIS_CREDITNOTE").code_list_refs == (
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
        "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME")
    assert not any("P0101" in key for key in dispatcher.IMPLEMENTATION_BINDINGS)


def test_peppol_creditnote_technical_report_not_evaluated(monkeypatch, tmp_path):
    """Rapport canonique unique du parcours technique : structure contrôlée, document lu, plafond PARSED,
    conformité non évaluée, aucun ruleset ; le JSON écrit est le rapport en mémoire."""
    result = _run(FIX / "cnp_valide_billing_01.xml", tmp_path)
    report, trace = result.report, result.trace
    assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    assert trace.target_provenance == "DETECTION" and trace.internal_target_context == "DETECTION_CONFIRMED"
    # R20, lot 1 — attendus actualisés (nom conservé). Avant : plafond PARSED, NOT_EVALUATED, aucun ruleset,
    # REJETEE/251, une carte MAX_VALIDATION_LEVEL_REACHED, pas de bloc de portée. Désormais : la composition
    # déclarée s'exécute (niveau SEMANTIC_RULES, aucune violation, ACCEPTEE/250) et le bloc de portée partielle dit
    # que la conformité complète n'est pas établie. Inchangé : profil, schéma, lecture, JSON écrit = rapport.
    assert trace.selected_profile_id == PROFILE_ID and trace.ruleset_used == tuple(COMPOSITION)
    assert trace.ubl_version_policy is not None and trace.ubl_version_policy.classification == "ABSENT"
    assert report["profile_id"] == PROFILE_ID and report["profil"] == PROFILE_ID
    assert report["profile_status"] == "PARTIALLY_SUPPORTED" and report["max_validation_level"] == "SEMANTIC_RULES"
    assert report["document_type"] == "CreditNote" and report["facture_id"] == "AV-2026-0042"
    assert report["container_format"] == "XML" and report["syntax"] == "UBL" and report["syntax_version"] == "UBL_2_1"
    assert report["format_detecte"] == "UBL 2.1"
    assert report["xsd_used"] == "UBL-CreditNote-2.1.xsd" and report["xsd_status"] == "PASSED"
    assert report["validation_level"] == "SEMANTIC_RULES" and report["processing_status"] == "COMPLETED"
    assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == COMPOSITION
    assert report["statut"] == "ACCEPTEE" and report["code_statut"] == 250 and report["nb_erreurs"] == 0
    assert report["sources_validation"] == {
        "xsd": "UBL-CreditNote-2.1.xsd",
        "regles_metier": "Rulesets exécutés : EN16931_CORE_CREDITNOTE, PEPPOL_BIS_CREDITNOTE"}
    scope = report["portee_validation"]
    assert (scope["couverture"], scope["referentiel"], scope["regles_appelees"]) == (
        "PARTIELLE", "Peppol BIS Billing 3.0", 57)                # R20, lot 2 (avant : 40) ; R20, lot 3 (avant : 47)
    text = json.dumps(report, ensure_ascii=False)
    assert report["erreurs"] == [] and "MAX_VALIDATION_LEVEL_REACHED" not in text and PARSED_MESSAGE not in text
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}
    text = json.dumps(_written(report), ensure_ascii=False)
    assert "F1BASE" not in text and "AIFE" not in text and str(PROJECT_ROOT) not in text and "schema_used" not in text
    # Exemple d'origine OpenPeppol : même parcours, numéro d'avoir publié.
    real = _run(REAL, tmp_path / "reel").report
    assert real["profile_id"] == PROFILE_ID and real["validation_level"] == "SEMANTIC_RULES"
    assert real["facture_id"] == "Snippet1" and _codes(real) == [] and real["ruleset_used"] == COMPOSITION


@pytest.mark.parametrize("path", [FIX / name for name in READ_AND_STOPPED] + [REAL], ids=lambda p: p.name)
def test_peppol_creditnote_no_financial_rules_before_r20(monkeypatch, tmp_path, path):
    """Aucune règle n'était appelée à R19 — ni règle Peppol, ni règle du noyau EN 16931 de l'avoir (pourtant
    compatible avec ce profil), ni règle AIFE, ni règle d'une facture ; aucune résolution de rulesets.
    R20, lot 1 — attendus actualisés (nom conservé). Avant : niveau PARSED, aucun ruleset, aucune règle,
    PEPPOL_BIS_CREDITNOTE désactivé et vide. Désormais : chaque avoir de structure correcte et de version
    acceptée reçoit exactement la composition déclarée (30 + 10 règles, chacune une fois) ; la version 2.0
    déclarée ne reçoit toujours aucune règle. Dans tous les cas : aucune règle AIFE, aucune règle de facture."""
    spies = _Spies(monkeypatch)
    report = _run(path, tmp_path).report
    assert report["profile_id"] == PROFILE_ID
    if path.name == "cnp_version_ubl_2_0.xml":
        assert report["validation_level"] == "PARSED" and report["ruleset_used"] == []
        assert report["compliance_status"] == "NOT_EVALUATED" and spies.read_once_without_rules()
    else:
        assert report["validation_level"] == "SEMANTIC_RULES" and report["ruleset_used"] == COMPOSITION
        assert report["compliance_status"] == "COMPLIANT" and spies.read_once_then_composition()
    assert get_profile(PROFILE_ID).declared_rulesets == DECLARED_RULESETS
    peppol = get_ruleset("PEPPOL_BIS_CREDITNOTE")
    # R20, lot 2 — attendu actualisé (avant : 10) : 17 implémentations (lots 1 et 2).
    # R20, lot 3 — attendu actualisé (avant : 17) : 27 implémentations (lots 1 à 3).
    assert peppol.enabled is True and len(peppol.implementation_ids) == 27
    core = get_ruleset("EN16931_CORE_CREDITNOTE")
    assert core.enabled is True and PROFILE_ID in core.compatible_profile_ids


# ============================================================
# Reconnaissance : règle officielle, combinaisons, ambiguïté
# ============================================================

def _observation(customization, profile, document_type=DocumentType.CREDIT_NOTE, **extra):
    return DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UNKNOWN,
        document_type=document_type, customization_id=customization, profile_id_value=profile, **extra)


def _normalize_space(value):
    return " ".join(part for part in re.split("[ \t\r\n]+", value) if part)


def _official_r004(text):
    value = _normalize_space("" if text is None else text)
    return value.startswith(P) and "::" not in value


def test_detector_decides_as_r004_and_the_billing_01_process_together_and_never_ambiguously():
    """Détecteur réel et registre réel, sur un ensemble combiné de valeurs : l'avoir Peppol est reconnu si et
    seulement si R004 est satisfaite ET l'identifiant de processus est Billing 01 (après normalize-space) ; la
    valeur EN 16931 stricte désigne l'avoir EN 16931 ; jamais d'ambiguïté ; jamais la facture Peppol."""
    leads = ("", " ", "\n\t", " ", "x")
    cores = (P, P + "#conformant#urn:exemple:1.0", P + "::x", P[:-1], P.upper(), EN, SB_C, "")
    tails = ("", " ", "\r\n", ":", "::")
    customizations = [None] + sorted({lead + core + tail for lead in leads for core in cores for tail in tails})
    processes = (None, P01, " " + P01 + "\n", P02, PFR, PFN, P01 + "x", P01.upper(), "", "urn:exemple:1.0")
    counts = {PROFILE_ID: 0, EN_CN_ID: 0, "partial": 0, "unknown": 0}
    for customization in customizations:
        r004 = _official_r004(customization)
        for process in processes:
            billing_01 = process is not None and _normalize_space(process) == P01
            result = resolve_profile(_observation(customization, process))
            assert result.reason is not DetectionReason.AMBIGUOUS_PROFILE
            assert result.resolved_profile_id != PEPPOL_INVOICE_ID
            assert result.customization_id == customization and result.profile_id_value == process
            if r004 and billing_01:
                assert result.resolved_profile_id == PROFILE_ID and result.matched_markers == (MK_C, MK_01)
                counts[PROFILE_ID] += 1
            elif customization == EN:
                assert result.resolved_profile_id == EN_CN_ID and result.matched_markers == (MK_EN_CN,)
                counts[EN_CN_ID] += 1
            elif r004 or (customization is None and billing_01):
                assert result.resolved_profile_id is None and result.reason is INSUFFICIENT
                assert result.matched_markers == ((MK_C,) if r004 else (MK_01,))
                counts["partial"] += 1
            else:
                assert result.resolved_profile_id is None and result.matched_markers == ()
                assert result.reason is UNKNOWN
                counts["unknown"] += 1
    assert all(count > 5 for count in counts.values()), counts
    # Multiplicité contradictoire : jamais de choix arbitraire.
    for extra in (dict(customization_id_conflict=True), dict(profile_id_conflict=True)):
        customization = None if "customization_id_conflict" in extra else P
        process = None if "profile_id_conflict" in extra else P01
        result = resolve_profile(_observation(customization, process, **extra))
        assert result.resolved_profile_id is None and result.reason is INSUFFICIENT


def test_en16931_credit_notes_of_the_corpus_are_unchanged():
    """Les avoirs EN 16931 du corpus restent EN 16931 ou non reconnus ; seul l'avoir portant l'identifiant de
    spécification Peppol sans identifiant de processus change : preuve partielle de l'avoir Peppol."""
    results = {}
    for path in sorted(CN_FIX.glob("cn_*.xml")):
        try:
            detection = detect_document(path)
        except InputError:
            continue
        assert detection.resolved_profile_id in (None, EN_CN_ID), path.name
        assert detection.reason is not DetectionReason.AMBIGUOUS_PROFILE, path.name
        results[path.name] = detection
    assert {d.resolved_profile_id for d in results.values()} == {None, EN_CN_ID}
    peppol_marker = results["cn_marqueur_peppol.xml"]
    assert peppol_marker.reason is INSUFFICIENT and peppol_marker.matched_markers == (MK_C,)
    assert [name for name, d in results.items() if MK_C in d.matched_markers or MK_01 in d.matched_markers] == [
        "cn_marqueur_peppol.xml"]


def test_file_name_and_folder_prove_nothing(tmp_path):
    source = (FIX / "cnp_processus_absent.xml").read_bytes()
    for name in ("PEPPOL_BIS_UBL_CREDITNOTE.xml", "peppol/billing-3.0/avoir_valide.xml"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source)
        assert detect_document(path).resolved_profile_id is None


# ============================================================
# Cible explicite, entrée refusée, ressources, parser
# ============================================================

def test_explicit_target_is_confirmed_when_the_document_is_recognised(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    result = _target(FIX / "cnp_valide_billing_01.xml", tmp_path, PROFILE_ID)
    assert result.trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert result.trace.target_provenance == "EXPLICIT_TARGET_CONFIRMED_BY_MARKERS"
    # R20, lot 1 — attendu actualisé (avant : niveau PARSED, carte MAX_VALIDATION_LEVEL_REACHED, aucune règle) : la
    # cible confirmée reçoit la composition déclarée.
    assert result.report["validation_level"] == "SEMANTIC_RULES" and _codes(result.report) == []
    assert spies.read_once_then_composition()


@pytest.mark.parametrize("name", [
    "cnp_processus_absent.xml", "cnp_processus_02_reponse.xml", "cnp_marqueur_customization_absent.xml",
    "cnp_marqueur_double_deux_points.xml"])
def test_explicit_target_never_forces_the_profile(monkeypatch, tmp_path, name):
    """Une cible explicite ne complète jamais un avoir que la détection n'a pas reconnu (INC-1)."""
    spies = _Spies(monkeypatch)
    result = _target(FIX / name, tmp_path, PROFILE_ID)
    assert result.trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert result.trace.selected_profile_id is None and result.report["processing_status"] == "UNSUPPORTED_PROFILE"
    assert _codes(result.report) == ["UNKNOWN_PROFILE"] and spies.nothing_was_executed()


@pytest.mark.parametrize("name", ["cnp_entree_xml_illisible.xml", "cnp_entree_doctype_entite_externe.xml"])
def test_unreadable_or_doctype_input_is_rejected_before_detection(monkeypatch, tmp_path, name):
    """XML mal formé, DOCTYPE et entité externe : rejet à l'entrée, aucune entité résolue, aucun accès réseau."""
    spies = _Spies(monkeypatch)
    result = _run(FIX / name, tmp_path)
    assert result.trace.detection is None and result.report["processing_status"] == "INPUT_REJECTED"
    assert _codes(result.report) == ["IRR_XML_MALFORMED"] and spies.nothing_was_executed()
    assert "fichier_absent_r19" not in json.dumps(result.report, ensure_ascii=False)


def _descriptor(**overrides):
    values = dict(resource_id="PEPPOL_BIS_CREDITNOTE_SCHEMA", logical_ref="PEPPOL_BIS_CREDITNOTE_SCHEMA",
                  relative_path=XSD_PATH, sha256=XSD_SHA256, version="2.1", source_ref=None, enabled=True)
    values.update(overrides)
    return ResourceDescriptor(**values)


@pytest.mark.parametrize("descriptor, reason", [
    (None, ResolutionReason.SCHEMA_NOT_DECLARED),
    (_descriptor(enabled=False), ResolutionReason.UNSUPPORTED_PROFILE),
    (_descriptor(sha256="0" * 64), ResolutionReason.SCHEMA_HASH_MISMATCH),
    (_descriptor(relative_path="schemas/oasis_ubl_2_1/maindoc/ABSENT.xsd"), ResolutionReason.SCHEMA_FILE_MISSING),
], ids=["absente", "desactivee", "hash_faux", "fichier_absent"])
def test_resource_gates_refuse_the_schema(monkeypatch, tmp_path, descriptor, reason):
    detection = detect_document(FIX / "cnp_valide_billing_01.xml")
    profiles = {p.profile_id: p for p in list_profiles()}
    resources = {} if descriptor is None else {descriptor.resource_id: descriptor}
    inventory = ResourceInventory(resources=resources)
    resolution = resolve_schema(detection, profiles, inventory,
                                resolution_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert resolution.supported is False and resolution.xsd_path is None and resolution.reason is reason
    spies = _Spies(monkeypatch)
    report = _run(FIX / "cnp_valide_billing_01.xml", tmp_path, inventory=inventory).report
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(report) == [reason.value]
    assert report["xsd_status"] == "NOT_RUN" and spies.nothing_was_executed()


def test_missing_import_is_a_technical_failure_never_a_non_compliance(monkeypatch, tmp_path):
    root = tmp_path / "root"
    shutil.copytree(PROJECT_ROOT / "schemas" / "oasis_ubl_2_1", root / "schemas" / "oasis_ubl_2_1")
    (root / "schemas" / "oasis_ubl_2_1" / "common" / "UBL-CommonBasicComponents-2.1.xsd").unlink()
    inventory = ResourceInventory(resources={"PEPPOL_BIS_CREDITNOTE_SCHEMA": _descriptor()})
    result = _run(FIX / "cnp_valide_billing_01.xml", tmp_path / "out", inventory=inventory, project_root=root)
    report = result.report
    assert result.trace.schema_resolution.supported is True
    assert report["processing_status"] == "TECHNICAL_FAILURE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None and _codes(report) == ["TECHNICAL_FAILURE"]
    assert result.trace.technical_failure.step == validator.STEP_XSD and result.trace.parser_used is None
    assert str(root) not in json.dumps(report, ensure_ascii=False)


def test_parser_failure_is_a_controlled_technical_failure(monkeypatch, tmp_path):
    def broken(_path):
        raise RuntimeError("detail interne /chemin/secret")
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, broken)
    report = _run(FIX / "cnp_valide_billing_01.xml", tmp_path).report
    assert report["processing_status"] == "TECHNICAL_FAILURE" and report["xsd_status"] == "PASSED"
    assert report["validation_level"] == "XSD_ONLY" and report["compliance_status"] == "NOT_EVALUATED"
    assert _codes(report) == ["TECHNICAL_FAILURE"] and "secret" not in json.dumps(report, ensure_ascii=False)


# ============================================================
# Oracle V3 et échantillon réel
# ============================================================

def test_v3_oracle_case_of_the_peppol_credit_note_is_unchanged(tmp_path):
    """Le cas `unsupported_peppol_creditnote` de l'oracle V3 (service historique, même fichier) reste exact :
    l'oracle n'est ni modifié ni régénéré, la garde « type documentaire » du service ne dépend pas du profil."""
    raw = ORACLE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ORACLE_SHA256
    (case,) = [c for c in json.loads(raw.decode("utf-8"))["cases"] if c["case_id"] == "unsupported_peppol_creditnote"]
    assert case["input_path"] == "data/real_cases/peppol/unsupported/base-creditnote-correction.xml"
    assert hashlib.sha256(REAL.read_bytes()).hexdigest() == case["input_sha256"] == REAL_SHA256
    assert detect_document(REAL).resolved_profile_id == PROFILE_ID                 # désormais reconnu par la détection
    report = validate_invoice(str(REAL), output_dir=str(tmp_path))
    projection = {key: report[key] for key in case["report"]}
    projection["date_validation"] = case["report"]["date_validation"]
    assert projection == case["report"]


# ============================================================
# Fixtures et catalogue
# ============================================================

CATALOGUE_COLUMNS = ["fixture", "profil_vise", "format_version", "categorie", "regles_concernees",
                     "erreurs_introduites", "resultat_attendu", "origine", "regles_violees"]


def _catalogue():
    with (FIX / "CATALOGUE_FIXTURES_CREDITNOTE_PEPPOL.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == CATALOGUE_COLUMNS
        return list(reader)


def _lf_lines(path):
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf"), path.name                    # UTF-8 sans BOM
    text = data.replace(b"\r\n", b"\n").decode("utf-8")                       # fins de ligne du checkout neutralisées
    assert "\r" not in text, path.name
    return text.split("\n")


def _derive(tmp_path, name, old, new):
    """Document fabriqué dans le dossier temporaire : une seule chaîne remplacée dans la fixture de référence."""
    text = (FIX / "cnp_valide_billing_01.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    assert text.count(old) == 1, old
    path = tmp_path / name
    path.write_bytes(text.replace(old, new).encode("utf-8"))
    return path


def test_catalogue_lists_every_fixture_once():
    rows = _catalogue()
    names = [row["fixture"] for row in rows]
    # R20, lot 1 — attendu actualisé (avant : 35 lignes, toutes de R19, sans règle violée) : 37 lignes s'ajoutent
    # pour les fixtures de règles cnp_r20_*.xml (leur colonne « regles_violees » est contrôlée dans
    # tests/test_peppol_creditnote_rules.py) ; les six lignes de R19 dont le document est reconnu et lu disent
    # désormais ce que deviennent les règles.
    r19 = [row for row in rows if not row["fixture"].startswith("cnp_r20_")]
    assert len(names) == len(set(names)) == EXPECTED_FIXTURE_COUNT + EXPECTED_R20_FIXTURE_COUNT
    assert sorted(row["fixture"] for row in r19) == sorted(DETECTION) and len(r19) == EXPECTED_FIXTURE_COUNT
    assert sorted(p.name for p in FIX.iterdir()) == sorted(
        [row["fixture"] for row in rows] + ["CATALOGUE_FIXTURES_CREDITNOTE_PEPPOL.csv", "LISEZ_MOI.md"])
    read_with_rules = {"cnp_valide_billing_01.xml", "cnp_donnees_multi_taux_remises_devises.xml",
                       "cnp_marqueur_suffixe_extension.xml", "cnp_marqueur_espaces_xml.xml", "cnp_version_ubl_2_1.xml"}
    for row in r19:
        assert re.fullmatch(r"cnp_[a-z0-9]+_[a-z0-9_]+\.xml", row["fixture"]), row["fixture"]
        assert row["profil_vise"] == PROFILE_ID and row["format_version"] == "UBL 2.1 CreditNote"
        assert row["categorie"] and row["erreurs_introduites"] and row["regles_violees"] == ""
        if row["fixture"] in read_with_rules:
            assert row["regles_concernees"] == (
                # R20, lot 2 — attendu actualisé (avant : « R20 lot 1 : … puis 10 regles Peppol … ») : 17 règles.
                # R20, lot 3 — attendu actualisé (avant : « R20 lots 1 et 2 : … puis 17 regles Peppol … ») : 27 règles.
                "R20 lots 1 a 3 : 30 regles EN 16931 de l avoir puis 27 regles Peppol ; aucune violation attendue")
        elif row["fixture"] == "cnp_version_ubl_2_0.xml":
            assert row["regles_concernees"] == (
                "aucune (version UBL 2.0 declaree : structure controlee, regles non executees)")
        else:
            assert row["regles_concernees"] == "aucune (R19 : aucune regle metier)"
        assert row["origine"] in ("synthetique, derivee de tests/fixtures/creditnote/cn_en16931_valide.xml",
                                  "synthetique, derivee de tests/fixtures/creditnote/cn_en16931_multi_taux_remises_devises.xml")


@pytest.mark.parametrize("name", sorted(DETECTION))
def test_fixture_is_synthetic_and_well_formed_text(name):
    lines = _lf_lines(FIX / name)
    assert lines[0] == '<?xml version="1.0" encoding="UTF-8"?>'
    assert lines[1].startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R19 - ")
    assert lines[1].endswith(" -->") and "--" not in lines[1][4:-3]
    assert lines[-1] == "" and not any(line != line.rstrip(" \t") for line in lines)


def test_reference_fixture_is_the_en16931_reference_with_the_two_peppol_markers():
    reference = _lf_lines(CN_FIX / "cn_en16931_valide.xml")
    peppol = _lf_lines(FIX / "cnp_valide_billing_01.xml")
    marker = f"  <cbc:CustomizationID>{EN}</cbc:CustomizationID>"
    index = reference.index(marker)
    assert peppol[:index] == reference[:1] + [peppol[1]] + reference[2:index]   # seul le commentaire change
    assert peppol[index:index + 2] == [f"  <cbc:CustomizationID>{P}</cbc:CustomizationID>",
                                       f"  <cbc:ProfileID>{P01}</cbc:ProfileID>"]
    assert peppol[index + 2:] == reference[index + 1:]


def test_fixture_catalogue_matches_the_observed_outcomes(tmp_path):
    """Attendus du catalogue (écrits à la main) confrontés au vrai pipeline."""
    for row in _catalogue():
        expected = dict(item.split("=", 1) for item in row["resultat_attendu"].split(" ; "))
        assert list(expected) == ["detection", "raison", "traitement", "niveau", "structure", "conformite", "codes",
                                  "regles"], row["fixture"]
        path = FIX / row["fixture"]
        if expected["detection"] == "rejet a l entree":
            with pytest.raises(InputError):
                detect_document(path)
        else:
            detection = detect_document(path)
            assert (detection.resolved_profile_id or "aucune") == expected["detection"], row["fixture"]
            assert (detection.reason.value if detection.reason else "aucune") == expected["raison"], row["fixture"]
            # R20, lot 1 : les fixtures de règles cnp_r20_*.xml ne figurent pas dans la table de détection de R19 ;
            # toutes désignent l'avoir Peppol (contrôlé par le catalogue).
            if not row["fixture"].startswith("cnp_r20_"):
                assert DETECTION[row["fixture"]][0] == detection.resolved_profile_id, row["fixture"]
        report = _run(path, tmp_path / row["fixture"]).report
        assert report["processing_status"] == expected["traitement"], row["fixture"]
        assert report["validation_level"] == expected["niveau"], row["fixture"]
        assert report["xsd_status"] == expected["structure"], row["fixture"]
        assert report["compliance_status"] == expected["conformite"], row["fixture"]
        assert ("+".join(_codes(report)) or "aucun") == expected["codes"], row["fixture"]
        assert ("+".join(report["ruleset_used"]) or "aucune") == expected["regles"], row["fixture"]


def test_outside_local_support_diagnostic_is_reserved_to_a_credit_note():
    """Revue de R19 : le diagnostic « hors capacité locale » n'est jamais rendu pour un autre type de document,
    même si les autres faits de la détection lui ressemblent (protection directe, indépendante du marqueur)."""
    import dataclasses
    process = registry.PEPPOL_BIS_CREDITNOTE_PROCESS_IDS_OUTSIDE_LOCAL_SUPPORT[0]
    detection = resolve_profile(_observation(P, process))
    assert validator._peppol_creditnote_process_outside_local_support(detection) == process
    invoice_like = dataclasses.replace(detection, document_type=DocumentType.INVOICE)
    assert validator._peppol_creditnote_process_outside_local_support(invoice_like) is None
