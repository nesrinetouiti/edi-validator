# -*- coding: utf-8 -*-
"""R15-b — support technique du profil PEPPOL_BIS_UBL_INVOICE.

Peppol BIS Billing 3.0.21, facture UBL 2.1 : reconnaissance par les deux
marqueurs officiels (cbc:CustomizationID selon l'assertion PEPPOL-EN16931-R004,
cbc:ProfileID parmi les quatre identifiants de processus de la variable
officielle $profile), schéma OASIS UBL 2.1 Invoice, lecture du document (même
parser et même modèle que la facture EN 16931), plafond PARSED.

À R15-b, aucune règle métier n'était exécutée — ni règle Peppol, ni règle du
noyau EN 16931, ni règle AIFE, ni règle de l'avoir : conformité NOT_EVALUATED,
ruleset_used vide. Le service historique AIFE BASE garde ses sorties de la V3
(mesure conservatoire : voir pipeline/validator.py).

R16-b, lot 1 — attendus actualisés : le plafond du profil passe de PARSED à
SEMANTIC_RULES. Un document reconnu, de structure correcte et de version
acceptée, reçoit désormais sa composition déclarée (les 38 règles de
EN16931_CORE_INVOICE puis les règles de PEPPOL_BIS_INVOICE) ; les tests qui
photographiaient l'arrêt au niveau PARSED disent chacun ce qu'ils affirmaient
avant. Tout le reste est inchangé : reconnaissance par les marqueurs, schéma,
parser, version, cible explicite, service historique, et aucune règle AIFE ni
d'avoir. Les règles elles-mêmes sont testées dans
tests/test_peppol_invoice_rules.py et tests/test_peppol_invoice_messages.py.

Fixtures : tests/fixtures/invoice_peppol/ (synthétiques, données fictives),
dérivées des fixtures de la facture EN 16931 ; catalogue
CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv. Les fixtures pep_r16_*.xml (règles,
R16-b) sont dérivées de la facture de référence. Échantillons réels : exemples
officiels suivis sous data/real_cases/peppol/ (octets protégés, lus seulement).

Aucun contrôle ne dépend des fins de ligne du checkout.
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

import pipeline.validator as validator
import profiles.detector as detector
import profiles.registry as registry
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.input_handler import InputError
from pipeline.parser_resolver import PARSER_BINDINGS, PROFILE_PARSER_IDS, resolve_parser
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import DocumentObservation, detect_document, resolve_profile
from profiles.models import (
    ContainerFormat,
    DetectionReason,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileMarkerDefinition,
    ProfileStatus,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
)
from profiles.registry import get_profile, list_profiles, load_resource_inventory, validate_registry
from profiles.resolution_context import (
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    UBL_VERSION_POLICY_PROFILE_IDS,
    ValidationTargetContext,
)
from rules import dispatcher
from rules.common import en16931_invoice as en16931_rules
from rules.profiles import peppol_bis_invoice as peppol_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
EN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol"
AUNZ = PROJECT_ROOT / "data" / "a10_tests" / "external" / "peppol_ubl_example_01.xml"
INVOICE_WITHOUT_PROFILE = PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml"

PROFILE_ID = "PEPPOL_BIS_UBL_INVOICE"
EN_PROFILE_ID = "EN16931_CORE_UBL_INVOICE"
AIFE_PROFILE_ID = "AIFE_BASE_UBL_INVOICE"
XSD_PATH = "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd"
XSD_SHA256 = "40fae8cb436f3a9506d7acce65ba162caef3b0bed4d5cbc0992b2153ded4edf4"
EXPECTED_FIXTURE_COUNT = 28                 # fixtures de R15-b (support technique)
# R16-b, lot 2 — attendu actualisé (avant : 34, fixtures du lot 1) : 37 fixtures du lot 2 s'ajoutent.
# R16-b, lot 3 — attendu actualisé (avant : 34 + 37) : 44 fixtures du lot 3 s'ajoutent.
# R16-b, lot 4 — attendu actualisé (avant : 34 + 37 + 44) : 41 fixtures du lot 4 s'ajoutent.
# R16-b, lot 5 — attendu actualisé (avant : 34 + 37 + 44 + 41) : 79 fixtures du lot 5 s'ajoutent.
EXPECTED_R16_FIXTURE_COUNT = 34 + 37 + 44 + 41 + 79   # fixtures de R16-b, lots 1 à 5 (règles) : pep_r16_*.xml
# R16-b, clôture — deux fixtures de frontière pep_frontiere_*.xml s'ajoutent (BR-03 et BR-15, interceptées par le
# contrôle de structure) : troisième famille, avec sa propre table (XSD_FRONTIERS).
EXPECTED_FRONTIER_FIXTURE_COUNT = 2
EN_RULESET = "EN16931_CORE_INVOICE"
PEPPOL_RULESET = "PEPPOL_BIS_INVOICE"
COMPOSITION = (EN_RULESET, PEPPOL_RULESET)

# Valeurs officielles, écrites à la main (PEPPOL-EN16931-UBL.sch, release 3.0.21 :
# assertion R004, ligne 269 ; variable $profile, ligne 18).
P = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
P01 = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
PFR = "urn:peppol:france:billing:regulated"
PFN = "urn:peppol:france:billing:non-regulated"
P02 = "urn:peppol:bis:billing_with_response"
EN = "urn:cen.eu:en16931:2017"
AUNZ_VALUE = "urn:cen.eu:en16931:2017#conformant#urn:fdc:peppol.eu:2017:poacc:billing:international:aunz:3.0"

MK_C = "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004"
MK_NOT_C = "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_NOT_R004"
MK_01 = "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_01"
MK_FR = "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_REGULATED"
MK_FN = "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_NON_REGULATED"
MK_02 = "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_WITH_RESPONSE"
MK_EN = "MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT"

# R16-b — le message du plafond PARSED (« Validation XSD et lecture du document réussies. Le profil
# 'PEPPOL_BIS_UBL_INVOICE' est déclaré au niveau maximal PARSED… ») n'est plus publié pour ce profil : les
# règles s'exécutent. Une version UBL 2.0 déclarée reçoit le message de refus des règles, celui de la facture
# EN 16931 (texte écrit à la main).
VERSION_2_0_MESSAGE = (
    "La structure du document est correcte, mais ses règles métier n'ont pas été contrôlées : le document indique "
    "la version UBL 2.0, alors que ces contrôles portent sur la version 2.1. Sa conformité n'a donc pas été évaluée.")


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _codes(report):
    return [e["code"] for e in report["erreurs"]]


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


class _Spies:
    """Compte les appels réels des parsers, des implémentations de règles, de la
    résolution des rulesets, du dispatch, et relève le schéma réellement exécuté."""

    def __init__(self, monkeypatch):
        self.parsers = {key: 0 for key in PARSER_BINDINGS}
        self.rules = {key: 0 for key in dispatcher.IMPLEMENTATION_BINDINGS}
        self.steps = {"resolve_rulesets": 0, "dispatch_rules": 0}
        self.xsd_paths = []
        bindings = dict(PARSER_BINDINGS)
        for key, function in PARSER_BINDINGS.items():
            if function is not None:
                bindings[key] = self._count(self.parsers, key, function)
        monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
        rules = {key: self._count(self.rules, key, function)
                 for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()}
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", rules)
        for name in self.steps:
            monkeypatch.setattr(validator, name, self._count(self.steps, name, getattr(validator, name)))
        real_xsd = validator.validate_xsd

        def xsd_spy(accepted, **kwargs):
            self.xsd_paths.append(kwargs.get("xsd_path"))
            return real_xsd(accepted, **kwargs)

        monkeypatch.setattr(validator, "validate_xsd", xsd_spy)

    @staticmethod
    def _count(counter, key, function):
        def spy(*args, **kwargs):
            counter[key] += 1
            return function(*args, **kwargs)
        return spy

    def rules_called(self):
        return {key for key, count in self.rules.items() if count}

    def composition_ran_once(self):
        """R16-b : exactement les 38 règles de la facture EN 16931 et les 17
        règles Peppol, chacune une fois ; aucune règle AIFE, aucune règle de
        l'avoir. R16-b, lot 2 — attendu actualisé (avant : 10 règles Peppol).
        R16-b, lot 3 — attendu actualisé (avant : 38 + 17) : 26 règles Peppol.
        R16-b, lot 4 — attendu actualisé (avant : 38 + 26) : 31 règles Peppol.
        R16-b, lot 5 — attendu actualisé (avant : 38 + 31) : 40 règles Peppol."""
        expected = {key for key in self.rules if key.startswith(("EN16931-INV.", "PEPPOL-INV."))}
        return (len(expected) == 38 + 40 and self.rules_called() == expected
                and all(self.rules[key] == 1 for key in expected))

    def only_invoice_composition_rules(self):
        """Aucune règle AIFE (19 identifiants historiques), aucune règle de l'avoir."""
        return all(key.startswith(("EN16931-INV.", "PEPPOL-INV.")) for key in self.rules_called())

    def nothing_was_executed(self):
        return (self.xsd_paths == [] and sum(self.parsers.values()) == 0 and self.rules_called() == set()
                and self.steps == {"resolve_rulesets": 0, "dispatch_rules": 0})


# ============================================================
# Registre, marqueurs, ressource
# ============================================================

def test_profile_is_declared_as_delivered_technical_support_only():
    validate_registry()
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED          # jamais SUPPORTED
    # R16-b lot 1 — attendu actualisé (avant : plafond PARSED, aucune règle) : la composition s'exécute.
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.syntax is SyntaxType.UBL and profile.syntax_version is SyntaxVersion.UBL_2_1
    assert profile.document_type is DocumentType.INVOICE and profile.container_format is ContainerFormat.XML
    assert profile.schema_ref == "PEPPOL_BIS_INVOICE_SCHEMA"
    assert profile.declared_rulesets == ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE")   # composition inchangée
    assert profile.marker_combination_policy is MarkerCombinationPolicy.COMPOSITE
    assert profile.required_marker_ids == (MK_C,)
    assert [m.marker_id for m in profile.detection_markers] == [MK_C, MK_01, MK_FR, MK_FN, MK_02]
    # Un marqueur interdit, sur le même élément : le complément exact de R004 (assertion fatale).
    assert profile.forbidden_marker_ids == (MK_NOT_C,) and profile.optional_marker_ids == ()
    (forbidden,) = profile.forbidden_markers
    assert forbidden.marker_id == MK_NOT_C and forbidden.marker_type is MarkerType.CUSTOMIZATION_ID
    assert forbidden.match_mode is MarkerMatchMode.REGEX and forbidden.source_version == "3.0.21"
    expression = profile.composite_marker_expression
    assert expression.all_of == (MK_C,) and expression.any_of == (MK_01, MK_FR, MK_FN, MK_02)
    assert expression.none_of == () and expression.source_version == "3.0.21"
    assert "PEPPOL-EN16931-UBL.sch" in expression.source_ref and "R004" in expression.source_ref
    assert "62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3" in expression.source_ref
    for marker in profile.detection_markers:
        assert marker.match_mode is MarkerMatchMode.REGEX and marker.source_version == "3.0.21"
        assert marker.source_id
    # La source historique reste déclarée ; les deux nouvelles références s'y ajoutent.
    assert profile.normative_source_refs == (
        registry.PEPPOL_PROFILEID_SOURCE_REF, registry.PEPPOL_BIS_INVOICE_XSD_SOURCE_REF,
        registry.PEPPOL_BIS_INVOICE_MARKERS_SOURCE_REF)
    assert PROFILE_ID in INTERNAL_TARGET_CONTEXT_PROFILE_IDS and PROFILE_ID in UBL_VERSION_POLICY_PROFILE_IDS
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())


def test_marker_expressions_are_the_declared_texts():
    """Texte exact des cinq expressions déclarées (écrit à la main)."""
    by_id = {m.marker_id: m for m in get_profile(PROFILE_ID).detection_markers}
    assert by_id[MK_C].marker_type is MarkerType.CUSTOMIZATION_ID
    assert by_id[MK_C].value == (
        r"[ \t\r\n]*urn:cen\.eu:en16931:2017\#compliant\#urn:fdc:peppol\.eu:2017:poacc:billing:3\.0"
        r"(?:(?!::)[\s\S])*")
    expected = {
        MK_01: r"[ \t\r\n]*urn:fdc:peppol\.eu:2017:poacc:billing:01:1\.0[ \t\r\n]*",
        MK_FR: r"[ \t\r\n]*urn:peppol:france:billing:regulated[ \t\r\n]*",
        MK_FN: r"[ \t\r\n]*urn:peppol:france:billing:non\-regulated[ \t\r\n]*",
        MK_02: r"[ \t\r\n]*urn:peppol:bis:billing_with_response[ \t\r\n]*",
    }
    for marker_id, value in expected.items():
        assert by_id[marker_id].marker_type is MarkerType.PROFILE_ID and by_id[marker_id].value == value
    # Marqueur interdit : la négation de la même expression R004, jusqu'à la fin de la valeur.
    (forbidden,) = get_profile(PROFILE_ID).forbidden_markers
    assert forbidden.value == (
        r"(?!(?:[ \t\r\n]*urn:cen\.eu:en16931:2017\#compliant\#urn:fdc:peppol\.eu:2017:poacc:billing:3\.0"
        r"(?:(?!::)[\s\S])*)\Z)[\s\S]*")
    assert forbidden.value == r"(?!(?:" + by_id[MK_C].value + r")\Z)[\s\S]*"
    assert registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX == P
    assert registry.PEPPOL_BIS_PROCESS_IDS == (P01, PFR, PFN, P02)


def test_schema_line_points_to_the_oasis_invoice_schema_already_inventoried():
    inventory = load_resource_inventory()
    descriptor = inventory.resources["PEPPOL_BIS_INVOICE_SCHEMA"]
    assert descriptor.enabled and descriptor.relative_path == XSD_PATH and descriptor.sha256 == XSD_SHA256
    assert hashlib.sha256((PROJECT_ROOT / XSD_PATH).read_bytes()).hexdigest() == XSD_SHA256
    descriptor.validate(PROJECT_ROOT)
    # Même fichier, même empreinte que la facture EN 16931 ; jamais le schéma AIFE.
    en = inventory.resources["EN16931_UBL_INVOICE_SCHEMA"]
    assert (en.relative_path, en.sha256, en.version) == (descriptor.relative_path, descriptor.sha256, descriptor.version)
    aife = inventory.resources["AIFE_BASE_INVOICE_SCHEMA"]
    assert aife.relative_path == "schemas/F1BASE_UBL-invoice-2.1.xsd" and aife.sha256 != XSD_SHA256


def test_only_the_four_delivered_profiles_are_activated():
    activated = {p.profile_id for p in list_profiles()
                 if p.profile_status in (ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED)}
    # R17 — attendu actualisé (avant : quatre profils activés, le profil CII PLANNED sous l'identifiant
    # CII_D22B_INVOICE) : la facture CII D16B est activée (support technique, plafond PARSED, cible explicite
    # obligatoire). Le nom du test date de R15-b ; il vérifie désormais les cinq profils livrés.
    # R19 — attendu actualisé (avant : cinq profils activés, l'avoir Peppol PLANNED sans marqueur) : l'avoir Peppol
    # BIS est livré techniquement (six profils) ; ses marqueurs lui sont propres (identifiants « _CN_ »), jamais ceux
    # de la facture, et il n'admet que le processus Billing 01.
    assert activated == {AIFE_PROFILE_ID, EN_PROFILE_ID, "EN16931_CORE_UBL_CREDITNOTE", PROFILE_ID, "CII_D16B_INVOICE",
                         "PEPPOL_BIS_UBL_CREDITNOTE"}
    credit_note = get_profile("PEPPOL_BIS_UBL_CREDITNOTE")
    assert credit_note.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert credit_note.document_type is DocumentType.CREDIT_NOTE
    invoice_ids = {m.marker_id for m in get_profile(PROFILE_ID).detection_markers + get_profile(PROFILE_ID).forbidden_markers}
    assert not invoice_ids & {m.marker_id for m in credit_note.detection_markers + credit_note.forbidden_markers}
    assert credit_note.composite_marker_expression.any_of == ("MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01",)


# ============================================================
# Équivalence des marqueurs avec les assertions officielles
# ============================================================

def _normalize_space(value):
    """fn:normalize-space : les espaces XML (espace, tabulation, retour chariot,
    saut de ligne) de bord sont retirés, chaque suite interne devient un espace.
    Aucun autre caractère n'est un espace (un espace insécable est conservé)."""
    return " ".join(part for part in re.split("[ \t\r\n]+", value) if part)


def _official_r004(text):
    """Assertion PEPPOL-EN16931-R004, mot pour mot :
    starts-with(normalize-space(cbc:CustomizationID/text()), P)
    and not(contains(normalize-space(cbc:CustomizationID/text()), '::'))."""
    value = _normalize_space("" if text is None else text)
    return value.startswith(P) and not ("::" in value)


def _official_profile(text):
    """Variable officielle $profile : '01', '02' ou 'Unknown' (R007 : != 'Unknown')."""
    value = _normalize_space("" if text is None else text)
    if value in ("urn:fdc:peppol.eu:2017:poacc:billing:01:1.0", "urn:peppol:france:billing:regulated",
                 "urn:peppol:france:billing:non-regulated"):
        return "01"
    if value == "urn:peppol:bis:billing_with_response":
        return "02"
    return "Unknown"


def _markers():
    by_id = {m.marker_id: m for m in get_profile(PROFILE_ID).detection_markers}
    return by_id[MK_C], [by_id[marker_id] for marker_id in (MK_01, MK_FR, MK_FN, MK_02)]


def _registry_r004(value):
    """Décision du registre pour une valeur brute, par le code réel du détecteur."""
    customization, _profiles = _markers()
    return detector._value_matches(customization, value)


def _registry_profile(value):
    _customization, profiles = _markers()
    return [marker.marker_id for marker in profiles if detector._value_matches(marker, value)]


def _registry_not_r004(value):
    """Décision du marqueur interdit (complément de R004) pour une valeur brute présente."""
    (forbidden,) = get_profile(PROFILE_ID).forbidden_markers
    return detector._value_matches(forbidden, value)


# Table écrite à la main : chaque branche de R004 (préfixe, espaces XML, « :: »).
R004_TABLE = [
    (P, True),                                                     # valeur exacte des exemples officiels
    (P + "#conformant#urn:exemple:extension:1.0", True),           # suffixe d'extension : commence par P
    (P + "x", True),                                               # toute suite sans « :: »
    (P + ":", True),                                               # un seul deux-points
    (P + ": :", True),                                             # deux deux-points séparés par un espace
    (P + ":\n:", True),                                            # … par un saut de ligne (réduit à un espace)
    (P + ":\u00a0:", True),                                        # … par un espace insécable (conservé)
    (" " + P, True),                                               # espace de tête retiré
    ("\t\r\n " + P + " \n", True),                                 # les quatre espaces XML, des deux côtés
    (P + " suite", True),
    (P + "\u00a0", True),                                          # espace insécable en fin : un caractère comme un autre
    (P + "::", False),                                             # « :: » interdit
    (P + "::extension", False),
    (P + "#a::b", False),                                          # « :: » n'importe où dans la suite
    (" " + P + " ::", False),
    (P + "\n::\n", False),
    (P[:-1], False),                                               # préfixe tronqué d'un caractère
    ("urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing", False),
    (P.upper(), False),                                            # sensible à la casse
    (P.replace("#compliant#", "#COMPLIANT#"), False),
    (P.replace("#compliant#", "#conformant#"), False),             # « conformant » n'est pas « compliant »
    (AUNZ_VALUE, False),
    (EN, False),                                                   # valeur EN 16931 stricte : autre profil
    ("", False),
    ("   ", False),
    ("\u00a0" + P, False),                                         # un espace insécable n'est pas un espace XML
    ("\u2003" + P, False),                                         # ni un espace cadratin
    ("x" + P, False),
    (":" + P, False),
    (P.replace("#compliant#", " #compliant#"), False),             # espace à l'intérieur du préfixe
    (P.replace(":3.0", "\n:3.0"), False),                          # saut de ligne à l'intérieur du préfixe
    (P[1:], False),
    (P.replace("cen.eu", "cenxeu"), False),                        # un point du préfixe est un point, rien d'autre
    (P.replace("billing:3.0", "billing:3x0"), False),
    (P.replace("#compliant#", "compliant"), False),
]


@pytest.mark.parametrize("value, expected", R004_TABLE)
def test_customization_marker_follows_r004_on_each_branch(value, expected):
    assert _official_r004(value) is expected                       # la fonction de référence dit bien cela
    assert _registry_r004(value) is expected                       # l'expression du registre aussi
    assert _registry_not_r004(value) is (not expected)             # le marqueur interdit en est la négation exacte


LEADS = ("", " ", "\t", "\r", "\n", " \t\r\n", "\u00a0", " \u00a0", "\u2003", "x", ":", "::")
CORES = (P, P[:-1], P[1:], P.upper(), P.replace("#compliant#", "#conformant#"),
         P.replace("#compliant#", "#COMPLIANT#"), P.replace("#compliant#", " #compliant#"),
         P.replace(":3.0", "\n:3.0"), P.replace("billing:3.0", "billing::3.0"), EN, AUNZ_VALUE, "", P + P)
TAILS = ("", " ", "\n", "\t\r", "\u00a0", "#conformant#urn:exemple:extension:1.0", "x", ":", "::", ":::", ":x:",
         "::x", ": :", ":\n:", ":\t:", ":\r:", ":\u00a0:", " ::", "#a::b", "\n::\n", " : : ", "#x:")
ENDS = ("", " ", "\n", ":", "\u00a0")


def _customization_values():
    values = {lead + core + tail + end for lead in LEADS for core in CORES for tail in TAILS for end in ENDS}
    return sorted(values)


def test_customization_marker_is_equivalent_to_r004_on_a_large_combined_set():
    """Comparaison systématique : pour chaque valeur construite par combinaison
    (espaces XML et autres espaces en tête, préfixe exact ou altéré, suites avec
    ou sans « :: », fins diverses), l'expression du registre décide exactement
    comme l'assertion officielle appliquée mot pour mot."""
    values = _customization_values()
    accepted = refused = 0
    for value in values:
        official = _official_r004(value)
        assert _registry_r004(value) is official, repr(value)
        accepted += official
        refused += not official
    # Les deux issues sont largement représentées (décompte de la fonction de référence),
    # y compris celles qui ne tiennent qu'à « :: ».
    assert (len(values), accepted, refused) == (16149, 816, 15333)
    only_double_colon = [v for v in values if _normalize_space(v).startswith(P) and "::" in v]
    assert len(only_double_colon) == 432 and not any(_registry_r004(v) for v in only_double_colon)
    non_breaking = [v for v in values if v.startswith("\u00a0" + P)]
    assert non_breaking and not any(_registry_r004(v) for v in non_breaking)


def test_forbidden_marker_is_the_exact_complement_of_r004_on_the_same_large_set():
    """Pour chaque valeur présente, exactement une des deux expressions du
    registre correspond : l'expression R004 ou son complément (marqueur
    interdit). Aucune valeur n'échappe aux deux, aucune ne satisfait les deux ;
    le complément décide comme la négation de l'assertion officielle."""
    values = _customization_values()
    excluded = 0
    for value in values:
        positive, forbidden = _registry_r004(value), _registry_not_r004(value)
        assert positive is not forbidden, repr(value)              # exactement une des deux
        assert forbidden is (not _official_r004(value)), repr(value)
        excluded += forbidden
    assert (len(values), excluded) == (16149, 15333)
    # Branches écrites à la main : valeurs exclues (présentes, R004 non satisfaite)…
    for value in ("", " ", "\n", "x", EN, AUNZ_VALUE, P + "::", P + "::x", " " + P + " ::", P[:-1], P.upper(),
                  P.replace("#compliant#", "#conformant#"), "\u00a0" + P, P.replace("cen.eu", "cenxeu"),
                  P + "\n::", "::" + P, P + ":" + ":"):
        assert _registry_not_r004(value) is True and _registry_r004(value) is False, repr(value)
    # … et valeurs admises par R004, jamais exclues (suffixe, espaces XML, saut de ligne final).
    for value in (P, " " + P, P + "\n", "\t\r\n " + P + " \n", P + "#conformant#urn:exemple:extension:1.0",
                  P + ":", P + ": :", P + ":\n:", P + "\u00a0", P + P):
        assert _registry_not_r004(value) is False and _registry_r004(value) is True, repr(value)


PROFILE_TABLE = [
    (P01, "01", [MK_01]), (PFR, "01", [MK_FR]), (PFN, "01", [MK_FN]), (P02, "02", [MK_02]),
    (" " + P01 + " ", "01", [MK_01]),                              # espaces XML de bord retirés
    ("\n\t" + P02 + "\r\n", "02", [MK_02]),
    (P01 + "x", "Unknown", []), ("x" + P01, "Unknown", []), (P01[:-1], "Unknown", []),
    (P01.upper(), "Unknown", []),                                  # sensible à la casse
    (P01.replace("billing:01", "billing: 01"), "Unknown", []),     # espace interne : jamais retiré
    (P01 + " " + P02, "Unknown", []),                              # deux identifiants dans un élément
    ("\u00a0" + P01, "Unknown", []), (P01 + "\u00a0", "Unknown", []),
    ("urn:exemple:processus:inconnu:1.0", "Unknown", []), ("", "Unknown", []), ("  ", "Unknown", []),
    ("Invoicing on purchase order", "Unknown", []), ("urn:peppol:france:billing", "Unknown", []),
]


@pytest.mark.parametrize("value, profile, marker_ids", PROFILE_TABLE)
def test_profile_markers_follow_the_official_profile_variable_on_each_branch(value, profile, marker_ids):
    assert _official_profile(value) == profile
    assert _registry_profile(value) == marker_ids


def _profile_values():
    cores = []
    for process_id in (P01, PFR, PFN, P02):
        cores += [process_id, process_id[:-1], process_id[1:], process_id + "x", process_id.upper(),
                  process_id.replace(":", ": ", 1), process_id + " " + process_id, process_id + process_id]
    cores += ["", "urn:exemple:processus:inconnu:1.0", "P1", P, EN]
    edges = ("", " ", "\t", "\r", "\n", " \t\r\n", "\u00a0", "\u2003", "x", ":")
    return sorted({lead + core + end for lead in edges for core in cores for end in edges})


def test_profile_markers_are_equivalent_to_the_official_profile_variable_on_a_large_combined_set():
    values = _profile_values()
    recognised = 0
    for value in values:
        matched = _registry_profile(value)
        official = _official_profile(value)
        assert bool(matched) is (official != "Unknown"), repr(value)
        assert len(matched) <= 1, repr(value)                      # jamais deux identifiants à la fois
        if matched:
            recognised += 1
            assert official == ("02" if matched == [MK_02] else "01"), repr(value)
    # 4 identifiants x 6 bords d'espaces XML en tête x 6 en fin = 144 valeurs reconnues, sur 3651.
    assert (len(values), recognised) == (3651, 144)


def _observation(customization, profile, document_type=DocumentType.INVOICE):
    return DocumentObservation(
        container_format=ContainerFormat.XML, syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UNKNOWN,
        document_type=document_type, customization_id=customization, profile_id_value=profile)


def test_detector_decides_as_the_two_official_conditions_together_and_never_ambiguously():
    """Registre réel et détecteur réel, sur les mêmes valeurs combinées : le
    profil Peppol est résolu si et seulement si les DEUX conditions officielles
    sont vraies ; la valeur EN 16931 stricte désigne toujours la facture
    EN 16931 ; jamais les deux profils, jamais d'ambiguïté. R004 est fatale : un
    identifiant de spécification présent qui ne la satisfait pas exclut le
    document (UNKNOWN_PROFILE, aucune preuve conservée, même avec un identifiant
    de processus Peppol). Une preuve partielle n'existe que dans deux cas :
    R004 satisfaite sans identifiant de processus approuvé, ou identifiant de
    spécification absent avec un identifiant de processus Peppol."""
    customizations = [None] + _customization_values()[::7] + [P, EN, AUNZ_VALUE, " " + P, P + "::x"]
    profiles = (None, P01, " " + P02 + "\n", PFR, PFN, "urn:exemple:processus:inconnu:1.0", "", P01 + "x")
    counts = {PROFILE_ID: 0, EN_PROFILE_ID: 0, "partial": 0, "excluded": 0, "unknown": 0}
    for customization in customizations:
        r004 = _official_r004(customization)
        for profile in profiles:
            process = _official_profile(profile) != "Unknown"
            result = resolve_profile(_observation(customization, profile))
            assert result.reason is not DetectionReason.AMBIGUOUS_PROFILE
            assert result.customization_id == customization and result.profile_id_value == profile   # jamais normalisées
            if r004 and process:
                assert result.resolved_profile_id == PROFILE_ID and result.reason is None
                assert MK_C in result.matched_markers and len(result.matched_markers) == 2
                counts[PROFILE_ID] += 1
            elif customization == EN:
                assert result.resolved_profile_id == EN_PROFILE_ID and result.matched_markers == (MK_EN,)
                counts[EN_PROFILE_ID] += 1
            elif r004 or (customization is None and process):
                assert result.resolved_profile_id is None
                assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT
                assert len(result.matched_markers) == 1
                if r004:
                    assert result.matched_markers == (MK_C,)
                else:
                    assert result.matched_markers[0] in (MK_01, MK_FR, MK_FN, MK_02)
                counts["partial"] += 1
            else:
                # Identifiant de spécification présent et non conforme à R004 (exclusion positive),
                # ou aucun des deux marqueurs : profil inconnu, aucune preuve partielle.
                assert result.resolved_profile_id is None and result.matched_markers == ()
                assert result.reason is DetectionReason.UNKNOWN_PROFILE
                counts["excluded" if (customization is not None and process) else "unknown"] += 1
    assert all(count > 5 for count in counts.values()), counts
    assert counts["excluded"] > 1000                               # R004 non satisfaite + processus Peppol
    # Un avoir portant les mêmes marqueurs n'est jamais une facture Peppol.
    # R19 — attendu actualisé (avant : aucun profil, aucun marqueur) : c'est l'avoir Peppol BIS, par ses propres
    # marqueurs ; jamais la facture Peppol.
    credit_note = resolve_profile(_observation(P, P01, DocumentType.CREDIT_NOTE))
    assert credit_note.resolved_profile_id == "PEPPOL_BIS_UBL_CREDITNOTE" and credit_note.reason is None
    assert credit_note.matched_markers == ("MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004",
                                           "MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01")
    assert not set(credit_note.matched_markers) & {MK_C, MK_01, MK_FR, MK_FN, MK_02}
    # Multiplicité contradictoire : jamais de choix arbitraire.
    for conflict in (dict(customization_id=None, customization_id_conflict=True, profile_id_value=P01),
                     dict(customization_id=P, profile_id_value=None, profile_id_conflict=True)):
        observation = DocumentObservation(
            container_format=ContainerFormat.XML, syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UNKNOWN,
            document_type=DocumentType.INVOICE, **conflict)
        result = resolve_profile(observation)
        assert result.resolved_profile_id is None
        assert result.reason is DetectionReason.PROFILE_MARKERS_INSUFFICIENT


# ============================================================
# Détection : chaque fixture
# ============================================================

INSUFFICIENT = DetectionReason.PROFILE_MARKERS_INSUFFICIENT
UNKNOWN = DetectionReason.UNKNOWN_PROFILE
# fixture -> (profil résolu, raison, marqueurs reconnus) ; None : rejet à l'entrée.
DETECTION = {
    "pep_valide_processus_01.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_valide_processus_02_reponse.xml": (PROFILE_ID, None, (MK_C, MK_02)),
    "pep_valide_processus_france_regulated.xml": (PROFILE_ID, None, (MK_C, MK_FR)),
    "pep_valide_processus_france_non_regulated.xml": (PROFILE_ID, None, (MK_C, MK_FN)),
    "pep_donnees_multi_taux_remise_charge.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_marqueur_suffixe_extension.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_marqueur_espaces_xml.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    # CustomizationID présent et refusé par R004 (assertion fatale) : document positivement exclu du profil,
    # aucune preuve partielle, même avec un identifiant de processus Peppol (contrat : V03, V04, V05, V15).
    "pep_marqueur_double_deux_points.xml": (None, UNKNOWN, ()),
    "pep_marqueur_prefixe_tronque.xml": (None, UNKNOWN, ()),
    "pep_marqueur_casse_differente.xml": (None, UNKNOWN, ()),
    "pep_marqueur_conformant.xml": (None, UNKNOWN, ()),
    "pep_marqueur_espace_insecable.xml": (None, UNKNOWN, ()),
    # CustomizationID absent de la racine (ou en double : non évaluable) avec un identifiant de processus
    # Peppol : le marqueur interdit ne s'applique pas à une valeur absente — preuve partielle (constat réel,
    # admis par le contrat, V08 et V09).
    "pep_marqueur_customization_absent.xml": (None, INSUFFICIENT, (MK_01,)),
    "pep_marqueur_customization_duplique.xml": (None, INSUFFICIENT, (MK_01,)),
    "pep_marqueur_customization_non_enfant_direct.xml": (None, INSUFFICIENT, (MK_01,)),
    # Valeur EN 16931 stricte : facture EN 16931, jamais Peppol, même avec un processus Peppol.
    "pep_marqueur_en16931_strict_processus_peppol.xml": (EN_PROFILE_ID, None, (MK_EN,)),
    # CustomizationID conforme, identifiant de processus absent, inconnu, vide ou en double.
    "pep_processus_absent.xml": (None, INSUFFICIENT, (MK_C,)),
    "pep_processus_inconnu.xml": (None, INSUFFICIENT, (MK_C,)),
    "pep_processus_vide.xml": (None, INSUFFICIENT, (MK_C,)),
    "pep_processus_duplique.xml": (None, INSUFFICIENT, (MK_C,)),
    # Version et structure : la reconnaissance du profil n'en dépend pas.
    "pep_version_ubl_2_1.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_version_ubl_2_0.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_version_ubl_2_2.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_version_ubl_vide.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_version_ubl_contradictoire.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_structure_une_erreur.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_structure_plusieurs_erreurs.xml": (PROFILE_ID, None, (MK_C, MK_01)),
    "pep_xml_illisible.xml": None,
}
RECOGNISED = sorted(name for name, expected in DETECTION.items() if expected and expected[0] == PROFILE_ID)
NOT_SELECTED = sorted(name for name, expected in DETECTION.items() if expected and expected[0] is None)


def test_detection_table_covers_every_fixture():
    # R16-b — attendu actualisé (avant : la table couvrait tous les fichiers pep_*.xml) : elle couvre les 28
    # fixtures de R15-b ; les 34 fixtures de règles pep_r16_*.xml, toutes reconnues, ont leur propre table
    # (tests/test_peppol_invoice_rules.py).
    # R16-b, clôture — attendu actualisé (avant : tout fichier hors pep_r16_*.xml figurait dans la table, et le
    # total valait 28 + 235) : les deux fixtures de frontière pep_frontiere_*.xml, reconnues elles aussi, ont leur
    # propre table (XSD_FRONTIERS) ; le total vaut 28 + 235 + 2.
    every = sorted(p.name for p in FIX.glob("pep_*.xml"))
    r16 = [name for name in every if name.startswith("pep_r16_")]
    frontiers = [name for name in every if name.startswith("pep_frontiere_")]
    assert sorted(DETECTION) == [name for name in every if name not in r16 and name not in frontiers]
    assert len(r16) == EXPECTED_R16_FIXTURE_COUNT and len(frontiers) == EXPECTED_FRONTIER_FIXTURE_COUNT
    assert len(every) == EXPECTED_FIXTURE_COUNT + EXPECTED_R16_FIXTURE_COUNT + EXPECTED_FRONTIER_FIXTURE_COUNT
    assert all(detect_document(FIX / name).resolved_profile_id == PROFILE_ID for name in r16 + frontiers)
    assert len(DETECTION) == EXPECTED_FIXTURE_COUNT and len(RECOGNISED) == 14 and len(NOT_SELECTED) == 12
    # Non sélectionnés : 5 exclus par R004 (UNKNOWN_PROFILE), 7 identifications incomplètes ou contradictoires.
    assert sum(1 for name in NOT_SELECTED if DETECTION[name][1] is UNKNOWN) == 5
    assert sum(1 for name in NOT_SELECTED if DETECTION[name][1] is INSUFFICIENT) == 7


@pytest.mark.parametrize("name", sorted(DETECTION))
def test_detection_of_each_fixture(name):
    expected = DETECTION[name]
    if expected is None:
        with pytest.raises(InputError) as error:
            detect_document(FIX / name)
        assert error.value.code == "IRR_XML_MALFORMED"
        return
    profile_id, reason, markers = expected
    detection = detect_document(FIX / name)
    assert detection.syntax is SyntaxType.UBL and detection.document_type is DocumentType.INVOICE
    assert detection.resolved_profile_id == profile_id and detection.reason is reason
    assert detection.matched_markers == markers
    assert detection.syntax_version is SyntaxVersion.UNKNOWN                    # jamais déduite du document


def test_observed_marker_values_are_kept_exactly_as_written():
    """Suffixe admis et espaces XML : le document est reconnu et la valeur
    observée est conservée telle quelle (aucune normalisation, aucune troncature)
    dans la détection, dans la trace et dans le modèle lu."""
    suffix = detect_document(FIX / "pep_marqueur_suffixe_extension.xml")
    assert suffix.resolved_profile_id == PROFILE_ID
    assert suffix.customization_id == P + "#conformant#urn:exemple:extension:1.0"
    assert parse_ubl_invoice(str(FIX / "pep_marqueur_suffixe_extension.xml")).customization_id == (
        P + "#conformant#urn:exemple:extension:1.0")
    spaces = detect_document(FIX / "pep_marqueur_espaces_xml.xml")
    assert spaces.resolved_profile_id == PROFILE_ID
    assert spaces.customization_id == "\n    \t \r" + P + "\n  "
    assert spaces.profile_id_value == " \t\n    " + P01 + "\r\n  "
    non_breaking = detect_document(FIX / "pep_marqueur_espace_insecable.xml")
    assert non_breaking.resolved_profile_id is None and non_breaking.customization_id == "\u00a0" + P


def test_file_name_and_folder_prove_nothing(tmp_path):
    source = (FIX / "pep_processus_absent.xml").read_bytes()
    for name in ("PEPPOL_BIS_UBL_INVOICE.xml", "peppol/billing-3.0/facture_valide.xml"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source)
        assert detect_document(path).resolved_profile_id is None


def test_peppol_and_en16931_invoices_are_never_confused():
    for name in RECOGNISED:
        assert detect_document(FIX / name).resolved_profile_id == PROFILE_ID
    # Toutes les factures EN 16931 du corpus restent EN 16931 ou non reconnues, jamais Peppol.
    en_results = set()
    for path in sorted(EN_FIX.glob("inv_*.xml")):
        if path.name == "inv_xml_malforme.xml":
            continue
        detection = detect_document(path)
        assert detection.resolved_profile_id in (None, EN_PROFILE_ID), path.name
        assert detection.reason is not DetectionReason.AMBIGUOUS_PROFILE, path.name
        en_results.add(detection.resolved_profile_id)
    assert en_results == {None, EN_PROFILE_ID}
    # La facture AIFE du projet (marqueur EN 16931 strict) n'est jamais une facture Peppol.
    aife = detect_document(PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml")
    assert aife.resolved_profile_id == EN_PROFILE_ID


# ============================================================
# Échantillons réels (exemples officiels suivis, octets protégés)
# ============================================================

REAL_INVOICES = (
    "valid/Allowance-example.xml", "valid/Vat-category-S.xml", "valid/base-example.xml",
    "valid/sales-order-example.xml", "valid/vat-category-E.xml", "valid/vat-category-O.xml",
    "valid/vat-category-Z.xml", "edge/base-negative-inv-correction.xml",
)


def test_real_sample_list_is_the_tracked_one():
    assert sorted(p.name for p in (REAL / "valid").iterdir()) == sorted(
        Path(name).name for name in REAL_INVOICES if name.startswith("valid/"))
    assert [p.name for p in (REAL / "edge").iterdir()] == ["base-negative-inv-correction.xml"]
    assert [p.name for p in (REAL / "unsupported").iterdir()] == ["base-creditnote-correction.xml"]


@pytest.mark.parametrize("name", REAL_INVOICES)
def test_real_peppol_invoice_is_recognised_read_and_stopped_at_parsed(monkeypatch, tmp_path, name):
    """R16-b lot 1 — attendus actualisés (le nom du test est conservé, comme
    ceux des autres tests adaptés de ce fichier ; il ne s'arrête plus au niveau
    PARSED). Avant : arrêt au niveau PARSED, NOT_EVALUATED, ruleset_used vide, carte
    MAX_VALIDATION_LEVEL_REACHED, aucune résolution de rulesets ni dispatch.
    Désormais chaque exemple officiel reçoit les 38 règles EN 16931 puis les 10
    règles Peppol, sans aucune violation. Reconnaissance, schéma et parser sont
    inchangés."""
    detection = detect_document(REAL / name)
    assert detection.resolved_profile_id == PROFILE_ID and detection.matched_markers == (MK_C, MK_01)
    assert detection.customization_id == P and detection.profile_id_value == P01
    spies = _Spies(monkeypatch)
    result = validate_document(str(REAL / name), output_dir=str(tmp_path))
    trace, report = result.trace, result.report
    assert trace.selected_profile_id == PROFILE_ID and trace.parser_used == "ubl_invoice_en16931"
    assert trace.model_type == "UblInvoice" and trace.ruleset_used == COMPOSITION
    assert report["profil"] == PROFILE_ID and report["document_type"] == "Invoice"
    assert report["xsd_used"] == "UBL-Invoice-2.1.xsd" and report["xsd_status"] == "PASSED"
    assert report["validation_level"] == "SEMANTIC_RULES" and report["processing_status"] == "COMPLETED"
    assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == list(COMPOSITION)
    assert _codes(report) == [] and report["code_statut"] == 250
    assert report["facture_id"] not in (None, "", "INCONNU")
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 0, "ubl_invoice_en16931": 1}
    assert spies.composition_ran_once() and spies.steps == {"resolve_rulesets": 1, "dispatch_rules": 1}


def test_real_peppol_credit_note_stays_unrecognised(monkeypatch, tmp_path):
    """R19 — attendus actualisés (le nom du test est conservé ; l'avoir n'est plus « non reconnu »). Avant : profil
    non reconnu (UNKNOWN_PROFILE, aucun marqueur), rien d'exécuté. Désormais l'exemple d'origine OpenPeppol est
    reconnu comme avoir Peppol BIS (profil PEPPOL_BIS_UBL_CREDITNOTE, ses propres marqueurs), contrôlé avec le
    schéma de l'avoir et lu par le parser de l'avoir, arrêté au plafond PARSED. Inchangé et toujours vérifié : ce
    n'est jamais la facture Peppol — ni son schéma, ni son parser, ni une règle (tests/test_peppol_creditnote.py)."""
    path = REAL / "unsupported" / "base-creditnote-correction.xml"
    detection = detect_document(path)
    assert detection.document_type is DocumentType.CREDIT_NOTE and detection.resolved_profile_id != PROFILE_ID
    assert detection.resolved_profile_id == "PEPPOL_BIS_UBL_CREDITNOTE" and detection.reason is None
    spies = _Spies(monkeypatch)
    report = validate_document(str(path), output_dir=str(tmp_path)).report
    # R20, lot 1 — attendus actualisés (avant : carte MAX_VALIDATION_LEVEL_REACHED, niveau PARSED, aucun ruleset,
    # aucune règle) : la composition de l'avoir Peppol s'exécute (règles de l'avoir EN 16931 puis règles Peppol de
    # l'avoir), sans violation. Inchangé : jamais une règle de la facture Peppol, ni son schéma, ni son parser.
    assert report["processing_status"] == "COMPLETED" and _codes(report) == []
    assert report["profile_id"] == "PEPPOL_BIS_UBL_CREDITNOTE" and report["validation_level"] == "SEMANTIC_RULES"
    assert report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"] and spies.xsd_paths == []
    assert spies.rules_called() and all(key.startswith(("EN16931-CN.", "PEPPOL-CN.")) for key in spies.rules_called())
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 1, "cii_invoice": 0, "ubl_invoice_en16931": 0}


def test_other_peppol_specification_stays_unrecognised(monkeypatch, tmp_path):
    """Exemple « aunz » (#conformant#, autre spécification Peppol) : R004 échoue,
    le profil n'est pas sélectionné et rien n'est contrôlé. Son cbc:ProfileID est
    l'identifiant de processus Peppol 01, mais son identifiant de spécification
    est présent et ne satisfait pas R004 (assertion fatale) : le document est
    positivement exclu du profil, aucune preuve partielle n'est conservée —
    UNKNOWN_PROFILE, comme avant l'activation du profil (contrat, vecteur V15)."""
    detection = detect_document(AUNZ)
    assert detection.customization_id == AUNZ_VALUE and detection.profile_id_value == P01
    assert not _official_r004(detection.customization_id) and _official_profile(detection.profile_id_value) == "01"
    assert _registry_not_r004(detection.customization_id) is True
    assert detection.resolved_profile_id is None and detection.matched_markers == ()
    assert detection.reason is DetectionReason.UNKNOWN_PROFILE
    spies = _Spies(monkeypatch)
    report = validate_document(str(AUNZ), output_dir=str(tmp_path)).report
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["profile_id"] is None
    assert report["profil"] == "INCONNU" and report["compliance_status"] == "NOT_EVALUATED"
    assert _codes(report) == ["UNKNOWN_PROFILE"] and spies.nothing_was_executed()
    (entry,) = report["erreurs"]
    assert entry["message"] == (
        "Le profil de facturation de ce document n'a pas pu être reconnu. Le document n'a donc pas été contrôlé : "
        "ni sa structure ni ses règles métier n'ont été vérifiées.")


# ============================================================
# Parcours nominal : structure contrôlée, document lu, aucune règle
# ============================================================

def test_recognised_invoice_is_read_and_stops_at_parsed_without_any_rule(monkeypatch, tmp_path):
    """R16-b lot 1 — attendus actualisés (nom conservé). Avant : arrêt après la
    lecture (étapes jusqu'à « parse »), stop_reason MAX_VALIDATION_LEVEL_REACHED,
    aucune résolution de rulesets ni dispatch, aucune règle, niveau PARSED,
    NOT_EVALUATED, REJETEE/251, pas de bloc de portée, une carte de plafond.
    Désormais : les deux rulesets déclarés s'exécutent (38 + 40 règles depuis
    le lot 5 de R16-b — avant : 38 + 31 au lot 4, 38 + 26 au lot 3, 38 + 17 au lot 2, 38 + 10 au lot 1 —, chacune
    une fois), niveau SEMANTIC_RULES, aucune violation, ACCEPTEE/250, bloc de
    portée partielle. Inchangé : profil, schéma et son empreinte, parser et
    modèle, aucune attribution AIFE."""
    spies = _Spies(monkeypatch)
    result = _run("pep_valide_processus_01.xml", tmp_path)
    trace, report = result.trace, result.report
    assert trace.executed_steps == ["check_file", "detect_document", "load_resource_inventory", "resolve_schema",
                                    "validate_xsd", "resolve_parser", "parse", "resolve_rulesets", "dispatch_rules",
                                    "generate_report"]
    assert trace.profile.profile_id == PROFILE_ID and trace.selected_profile_id == PROFILE_ID
    assert trace.detected_profile_id == PROFILE_ID and trace.requested_target is None
    assert trace.profile_source == validator.PROFILE_SOURCE_DETECTION
    assert trace.internal_target_context == validator.INTERNAL_CONTEXT_LABEL
    assert trace.detection.customization_id == P and trace.detection.profile_id_value == P01
    assert trace.schema_resolution.schema_ref == "PEPPOL_BIS_INVOICE_SCHEMA"
    assert trace.schema_resolution.xsd_path == XSD_PATH and trace.schema_resolution.reason is ResolutionReason.OK
    assert trace.parser_used == "ubl_invoice_en16931" and trace.model_type == "UblInvoice"
    # La composition déclarée, dans son ordre : une résolution de rulesets, un dispatch.
    assert trace.ruleset_resolution.declared_rulesets == COMPOSITION
    assert trace.ruleset_resolution.executable_rulesets == COMPOSITION
    assert trace.rule_result.executed_rulesets == COMPOSITION and trace.rule_result.errors == ()
    assert trace.rule_scope is not None and len(trace.rule_scope.called) == 38 + 40   # lot 5 — avant : 38 + 31
    assert trace.ruleset_used == COMPOSITION and trace.stop_reason is None
    assert spies.steps == {"resolve_rulesets": 1, "dispatch_rules": 1}
    assert spies.composition_ran_once()
    # R16-b, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 10).
    # R16-b, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 17).
    # R16-b, lot 4 — attendu actualisé (avant : 19 + 30 + 38 + 26).
    # R16-b, lot 5 — attendu actualisé (avant : 19 + 30 + 38 + 31).
    # R18, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40, compteur global des liaisons) : sept liaisons des
    # règles de la facture CII D16B s'ajoutent ; aucune n'est appelée pour une facture Peppol (ligne suivante).
    # R18, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 7) : seize liaisons de la facture CII.
    # R18, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 16) : vingt-cinq liaisons de la facture CII.
    # R18, lot 4 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 25) : trente-cinq liaisons de la facture CII.
    # R18, lot 5 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 35) : quarante-cinq liaisons de la facture CII.
    # R18, lot 6 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 45) : cinquante-cinq liaisons de la facture CII.
    # R18, lot 7 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 55) : soixante-cinq liaisons de la facture CII.
    # R18, lot 8 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 65) : soixante-quatorze liaisons de la facture CII.
    # R20, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74) : dix liaisons des règles Peppol de l'avoir.
    # R20, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 10) : dix-sept liaisons des règles Peppol de l'avoir.
    # R20, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 17) : vingt-sept liaisons des règles Peppol de l'avoir.
    assert len(spies.rules) == 19 + 30 + 38 + 40 + 74 + 27       # règles AIFE, avoir, facture EN 16931, Peppol, CII, avoir Peppol
    assert all(count == 0 for key, count in spies.rules.items()
               if not key.startswith(("EN16931-INV.", "PEPPOL-INV.")))        # aucune règle AIFE, aucune règle d'avoir
    # Un seul parser appelé, celui de la facture EN 16931 ; le parser AIFE jamais.
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 0, "ubl_invoice_en16931": 1}
    # Schéma réellement exécuté : le fichier OASIS inventorié, vérifié par son empreinte.
    (executed,) = spies.xsd_paths
    assert Path(executed) == PROJECT_ROOT / XSD_PATH
    assert hashlib.sha256(Path(executed).read_bytes()).hexdigest() == XSD_SHA256
    # Rapport en mémoire : niveau réellement atteint, rien de plus.
    assert report["profil"] == PROFILE_ID and report["profile_id"] == PROFILE_ID
    assert report["profile_status"] == "PARTIALLY_SUPPORTED" and report["max_validation_level"] == "SEMANTIC_RULES"
    assert report["document_type"] == "Invoice" and report["facture_id"] == "FA-2026-0042"
    assert report["format_detecte"] == "UBL 2.1" and report["syntax_version"] == "UBL_2_1"
    assert report["xsd_used"] == "UBL-Invoice-2.1.xsd" and report["xsd_status"] == "PASSED"
    assert report["validation_level"] == "SEMANTIC_RULES" and report["processing_status"] == "COMPLETED"
    assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == list(COMPOSITION)
    assert report["sources_validation"] == {
        "xsd": "UBL-Invoice-2.1.xsd", "regles_metier": "Rulesets exécutés : EN16931_CORE_INVOICE, PEPPOL_BIS_INVOICE"}
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250)
    # Le résultat positif ne vaut pas conformité complète : le bloc de portée le dit.
    scope = report["portee_validation"]
    assert (scope["couverture"], scope["referentiel"]) == ("PARTIELLE", "Peppol BIS Billing 3.0")
    assert (scope["regles_appelees"], scope["violations"]) == (78, 0)          # lot 5 — avant : (69, 0)
    assert scope["mention"].endswith("La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
    # La carte du plafond n'existe plus : aucune erreur, aucun message de plafond.
    assert report["erreurs"] == [] and report["nb_erreurs"] == 0
    # JSON écrit : identique au rapport en mémoire ; aucune attribution AIFE ; les deux rulesets exécutés
    # sont nommés (avant : aucun).
    written = _written(report)
    assert written == {k: v for k, v in report.items() if k != "_filepath"}
    text = json.dumps(written, ensure_ascii=False)
    assert "AIFE" not in text and "F1BASE" not in text and "MAX_VALIDATION_LEVEL_REACHED" not in text
    assert "EN16931_CORE_INVOICE" in text and "PEPPOL_BIS_INVOICE" in text


@pytest.mark.parametrize("name", RECOGNISED)
def test_no_rule_of_any_ruleset_runs_for_a_recognised_peppol_invoice(monkeypatch, tmp_path, name):
    """R16-b lot 1 — attendus actualisés (nom conservé). Avant : aucune règle
    d'aucun ruleset pour les 14 fixtures reconnues. Désormais : les huit
    fixtures de structure correcte et de version acceptée reçoivent exactement
    la composition déclarée (38 + 40 règles depuis le lot 5 de R16-b — avant :
    38 + 31 au lot 4, 38 + 26 au lot 3, 38 + 17 au lot 2, 38 + 10 au lot 1 —, chacune une fois, aucune violation) ;
    les six autres (structure refusée, version refusée ou 2.0) ne reçoivent
    toujours aucune règle. Dans tous les cas : aucune règle AIFE, aucune règle
    d'avoir, jamais le parser AIFE."""
    checked = {"pep_valide_processus_01.xml", "pep_valide_processus_02_reponse.xml",
               "pep_valide_processus_france_regulated.xml", "pep_valide_processus_france_non_regulated.xml",
               "pep_donnees_multi_taux_remise_charge.xml", "pep_marqueur_suffixe_extension.xml",
               "pep_marqueur_espaces_xml.xml", "pep_version_ubl_2_1.xml"}
    assert checked <= set(RECOGNISED) and len(RECOGNISED) - len(checked) == 6
    spies = _Spies(monkeypatch)
    report = _run(name, tmp_path).report
    assert report["profile_id"] == PROFILE_ID
    assert spies.only_invoice_composition_rules()
    assert spies.parsers["ubl_invoice"] == 0 and spies.parsers["ubl_creditnote"] == 0
    if name in checked:
        assert report["ruleset_used"] == list(COMPOSITION) and report["compliance_status"] == "COMPLIANT"
        assert report["erreurs"] == [] and report["xsd_status"] == "PASSED"
        assert spies.composition_ran_once() and spies.steps == {"resolve_rulesets": 1, "dispatch_rules": 1}
    else:
        assert report["ruleset_used"] == []
        assert report["compliance_status"] in ("NOT_EVALUATED", "NON_COMPLIANT")   # NON_COMPLIANT : structure seulement
        assert (report["compliance_status"] == "NON_COMPLIANT") is (report["xsd_status"] == "FAILED")
        assert spies.rules_called() == set() and spies.steps == {"resolve_rulesets": 0, "dispatch_rules": 0}


def test_document_is_read_with_the_en16931_invoice_parser_and_model():
    model = parse_ubl_invoice(str(FIX / "pep_donnees_multi_taux_remise_charge.xml"))
    assert type(model).__name__ == "UblInvoice" and model.document_type == "Invoice"
    assert model.customization_id == P and model.profile_id == P01
    assert model.invoice_id == "FA-2026-0042" and model.invoice_type_code == "380"
    assert model.buyer_reference == "SERVICE-ACHATS-01" and len(model.notes) == 1
    assert (model.document_currency_code, model.tax_currency_code) == ("EUR", "USD")
    # Toutes les occurrences sont conservées : trois lignes (dont une négative), deux totaux de TVA.
    assert [line.line_id for line in model.lines] == ["1", "2", "3"]
    assert [line.line_extension_amount.raw_text for line in model.lines] == ["200.00", "50.00", "-30.00"]
    assert [line.invoiced_quantity.value for line in model.lines] == [Decimal("2"), Decimal("1"), Decimal("-1")]
    assert [line.tax_category.category_id for line in model.lines] == ["S", "E", "S"]
    assert [(t.tax_amount.raw_text, t.tax_amount.currency_id, len(t.subtotals)) for t in model.tax_totals] == [
        ("35.00", "EUR", 2), ("38.50", "USD", 0)]
    assert [s.category.category_id for s in model.tax_totals[0].subtotals] == ["S", "E"]
    # Une remise (avec base et pourcentage) et une charge de niveau document.
    assert [(a.is_charge, a.amount.raw_text) for a in model.allowance_charges] == [(False, "10.00"), (True, "15.00")]
    assert model.allowance_charges[0].base_amount.raw_text == "100.00" and model.allowance_charges[0].percentage_raw == "10"
    assert model.monetary_total.payable_amount.value == Decimal("260.00")
    assert model.seller.endpoint_id == "12345678200077" and model.seller.endpoint_scheme_id == "0009"
    assert model.buyer.endpoint_id == "98765432400019"


# ============================================================
# Déclaration de version (même politique que la facture EN 16931)
# ============================================================

# R16-b lot 1 — attendus actualisés pour les trois premières lignes (avant, toutes trois : COMPLETED, PARSED,
# PASSED, carte MAX_VALIDATION_LEVEL_REACHED, aucune règle). Désormais : déclaration absente ou « 2.1 » — les
# règles s'exécutent (aucun code) ; « 2.0 » — structure contrôlée, document lu, règles refusées par la version
# déclarée (RULESET_INCOMPATIBLE), comme pour la facture EN 16931. Les trois refus avant tout contrôle sont
# inchangés.
@pytest.mark.parametrize("name, processing, level, xsd_status, code", [
    ("pep_valide_processus_01.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),                       # absente
    ("pep_version_ubl_2_1.xml", "COMPLETED", "SEMANTIC_RULES", "PASSED", None),                           # « 2.1 »
    # « 2.0 » : structure contrôlée avec le schéma 2.1, document lu ; les règles ne s'exécutent pas.
    ("pep_version_ubl_2_0.xml", "UNSUPPORTED_PROFILE", "PARSED", "PASSED", "RULESET_INCOMPATIBLE"),
    ("pep_version_ubl_2_2.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "UNSUPPORTED_PROFILE"),
    ("pep_version_ubl_vide.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "SYNTAX_VERSION_UNKNOWN"),
    ("pep_version_ubl_contradictoire.xml", "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN",
     "SYNTAX_VERSION_UNKNOWN"),
])
def test_declared_version_policy(monkeypatch, tmp_path, name, processing, level, xsd_status, code):
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert result.trace.detected_profile_id == PROFILE_ID and result.trace.ubl_version_policy is not None
    assert report["processing_status"] == processing and report["validation_level"] == level
    assert report["xsd_status"] == xsd_status and _codes(report) == ([] if code is None else [code])
    if code is None:
        # Version acceptée : la composition déclarée s'exécute, sans violation.
        assert report["compliance_status"] == "COMPLIANT" and report["ruleset_used"] == list(COMPOSITION)
        assert spies.composition_ran_once()
        assert result.trace.ubl_version_policy.ruleset_execution_allowed is True
    else:
        assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
        assert spies.rules_called() == set()
    if xsd_status == "NOT_RUN":
        # Refus avant tout contrôle : ni schéma, ni lecture ; ce n'est pas une erreur de structure.
        assert report["xsd_used"] is None and spies.nothing_was_executed()
        assert result.trace.selected_profile_id is None
        assert report["erreurs"][0]["message"].startswith("La version UBL indiquée dans le document n'est pas acceptée")
    else:
        assert spies.parsers["ubl_invoice_en16931"] == 1 and report["xsd_used"] == "UBL-Invoice-2.1.xsd"


def test_declared_version_2_0_is_reported_without_claiming_a_structure_error(tmp_path):
    """R16-b lot 1 — attendu actualisé. Avant : message du plafond PARSED suivi
    de « Le document déclare la version UBL 2.0 (cbc:UBLVersionID) : sa
    structure a été contrôlée avec le schéma UBL 2.1, mais les règles métier de
    ce profil ne sont pas exécutées pour un document déclaré en version 2.0. »
    Désormais : le message de refus des règles pour une version 2.0 déclarée,
    le même que pour la facture EN 16931. Toujours sans erreur de structure."""
    result = _run("pep_version_ubl_2_0.xml", tmp_path)
    (entry,) = result.report["erreurs"]
    assert result.trace.ubl_version_policy.classification == "DECLARED_2_0"
    assert entry["niveau"] != "REGLE METIER" and result.report["xsd_status"] == "PASSED"
    assert entry["code"] == "RULESET_INCOMPATIBLE" and entry["message"] == VERSION_2_0_MESSAGE
    assert result.trace.parser_used == "ubl_invoice_en16931" and result.trace.rule_result is None
    en = validate_document(str(EN_FIX / "inv_en16931_ubl_2_0.xml"), output_dir=str(tmp_path / "en")).report
    assert [(e["code"], e["message"]) for e in en["erreurs"]] == [("RULESET_INCOMPATIBLE", VERSION_2_0_MESSAGE)]
    assert (en["processing_status"], en["validation_level"]) == (
        result.report["processing_status"], result.report["validation_level"])


def test_version_policy_is_the_one_of_the_en16931_invoice(tmp_path):
    """Même décision, cas par cas, que pour la facture EN 16931 portant la même déclaration."""
    pairs = {"pep_version_ubl_2_1.xml": "inv_en16931_valide_ubl_2_1.xml", "pep_version_ubl_2_0.xml": "inv_en16931_ubl_2_0.xml",
             "pep_version_ubl_2_2.xml": "inv_en16931_ubl_2_2.xml", "pep_version_ubl_vide.xml": "inv_en16931_ubl_vide.xml",
             "pep_version_ubl_contradictoire.xml": "inv_en16931_ubl_multiple_contradictoire.xml"}
    for peppol_name, en_name in pairs.items():
        peppol = _run(peppol_name, tmp_path / "pep").trace.ubl_version_policy
        en = validate_document(str(EN_FIX / en_name), output_dir=str(tmp_path / "en")).trace.ubl_version_policy
        assert dataclasses.astuple(peppol) == dataclasses.astuple(en), peppol_name


# ============================================================
# Structure : arrêt immédiat, libellés du schéma réellement exécuté
# ============================================================

@pytest.mark.parametrize("name, count", [("pep_structure_une_erreur.xml", 1), ("pep_structure_plusieurs_erreurs.xml", 2)])
def test_structure_error_stops_the_pipeline_before_the_parser(monkeypatch, tmp_path, name, count):
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert report["profil"] == PROFILE_ID and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert report["compliance_status"] == "NON_COMPLIANT" and report["code_statut"] == 251
    assert _codes(report) == ["IRR_SYNTAX"] * count and report["ruleset_used"] == []
    assert result.trace.executed_steps[-2:] == ["validate_xsd", "generate_report"]
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert [Path(p).name for p in spies.xsd_paths] == ["UBL-Invoice-2.1.xsd"]
    for entry in report["erreurs"]:
        assert entry["niveau"] == "SYNTAXIQUE XSD"
        # Le schéma exécuté est le schéma OASIS : aucun libellé du profil AIFE.
        for text in (entry["message"], entry.get("recommandation") or ""):
            assert "AIFE" not in text and "F1BASE" not in text, text
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_structure_messages_name_the_schema_really_executed(tmp_path):
    one = _run("pep_structure_une_erreur.xml", tmp_path / "une").report["erreurs"][0]
    assert one["message"] == (
        "Une balise obligatoire est absente ou mal positionnée. Balise attendue : cbc:PayableAmount. "
        "Bloc concerné : Totaux de la facture. Chemin : /Invoice/cac:LegalMonetaryTotal.")
    several = _run("pep_structure_plusieurs_erreurs.xml", tmp_path / "plusieurs").report["erreurs"]
    assert all(entry["message"].startswith(
        "La structure du document ne respecte pas l’ordre attendu par le schéma UBL 2.1 Invoice.") for entry in several)
    # Même facture, même défaut, sous le profil EN 16931 : mêmes messages (même schéma, mêmes libellés).
    en = validate_document(str(EN_FIX / "inv_en16931_erreurs_xsd_multiples.xml"), output_dir=str(tmp_path / "en")).report
    assert [e["message"] for e in several] == [e["message"] for e in en["erreurs"]]


def test_unreadable_xml_is_rejected_at_input(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    report = _run("pep_xml_illisible.xml", tmp_path).report
    assert report["processing_status"] == "INPUT_REJECTED" and _codes(report) == ["IRR_XML_MALFORMED"]
    assert report["xsd_status"] == "NOT_RUN" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["validation_level"] == "NOT_STARTED" and spies.nothing_was_executed()


# ============================================================
# Frontières (R16-b, clôture) : règles de la liste fermée interceptées avant les règles métier
# ============================================================

CAC_XSD_PATH = "schemas/oasis_ubl_2_1/common/UBL-CommonAggregateComponents-2.1.xsd"
REFERENCE_FIXTURE = "pep_valide_processus_01.xml"
# Règle interceptée par le contrôle de structure -> (fixture de frontière, fichier du schéma, type du schéma,
# élément que ce type déclare obligatoire). Chaque fixture est la facture Peppol de référence privée de cet élément.
XSD_FRONTIERS = {
    "BR-03": ("pep_frontiere_br03_date_emission_absente.xml", XSD_PATH, "InvoiceType", "cbc:IssueDate"),
    "BR-15": ("pep_frontiere_br15_montant_a_payer_absent.xml", CAC_XSD_PATH, "MonetaryTotalType", "cbc:PayableAmount"),
}
# Règle interceptée par la reconnaissance du profil -> (fixture de R15-b réutilisée, élément d'identification que le
# schéma laisse facultatif). Chaque fixture est la facture Peppol de référence privée de cet élément.
RECOGNITION_FRONTIERS = {
    "PEPPOL-EN16931-R001": ("pep_processus_absent.xml", "cbc:ProfileID"),
    "BR-01": ("pep_marqueur_customization_absent.xml", "cbc:CustomizationID"),
}
# Liste fermée des 4 règles interceptées (jamais livrées, jamais exécutées, jamais comptées comme évaluées).
INTERCEPTED_RULE_FIXTURES = {
    **{rule_id: entry[0] for rule_id, entry in RECOGNITION_FRONTIERS.items()},
    **{rule_id: entry[0] for rule_id, entry in XSD_FRONTIERS.items()},
}


def _schema_occurrences(xsd_path, type_name, element):
    """(minOccurs, maxOccurs) de `element` tel que le type `type_name` du schéma le déclare."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    tree = etree.parse(str(PROJECT_ROOT / xsd_path))
    (complex_type,) = [node for node in tree.iter(xs + "complexType") if node.get("name") == type_name]
    (declaration,) = [node for node in complex_type.iter(xs + "element") if node.get("ref") == element]
    return declaration.get("minOccurs"), declaration.get("maxOccurs")


def _single_removed_line(name):
    """La fixture est la facture de référence à une seule ligne près (commentaire d'en-tête mis à part) : rend
    cette ligne et le commentaire de la fixture. Fins de ligne du checkout neutralisées."""
    reference, fixture = _lf_lines(FIX / REFERENCE_FIXTURE), _lf_lines(FIX / name)
    comment = fixture[1]
    assert comment.startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - ") and comment.endswith(" -->")
    reference, fixture = reference[:1] + reference[2:], fixture[:1] + fixture[2:]
    assert len(fixture) == len(reference) - 1, name
    index = next(i for i, line in enumerate(reference) if i >= len(fixture) or fixture[i] != line)
    assert reference[:index] + reference[index + 1:] == fixture, name          # une seule modification
    return reference[index], comment


def test_the_frontier_fixtures_are_a_closed_list(tmp_path):
    assert tuple(INTERCEPTED_RULE_FIXTURES) == ("PEPPOL-EN16931-R001", "BR-01", "BR-03", "BR-15")
    assert len(set(INTERCEPTED_RULE_FIXTURES.values())) == 4
    # Une fixture de frontière par règle interceptée par le contrôle de structure, et aucune autre ; les deux
    # frontières de la reconnaissance du profil sont des fixtures de R15-b, réutilisées telles quelles.
    assert sorted(path.name for path in FIX.glob("pep_frontiere_*.xml")) == sorted(
        entry[0] for entry in XSD_FRONTIERS.values())
    assert len(XSD_FRONTIERS) == EXPECTED_FRONTIER_FIXTURE_COUNT
    for name, _element in RECOGNITION_FRONTIERS.values():
        assert name in DETECTION and DETECTION[name][0] is None                # profil non sélectionné (table de R15-b)
    # Aucune des quatre règles n'a d'implémentation liée, dans aucun des deux rulesets de la composition.
    for rule_id in INTERCEPTED_RULE_FIXTURES:
        assert not any(key.endswith("." + rule_id) for key in dispatcher.IMPLEMENTATION_BINDINGS
                       if key.startswith(("EN16931-INV.", "PEPPOL-INV."))), rule_id
    # La facture de référence, elle, atteint les règles : les frontières n'en diffèrent que par l'élément retiré.
    report = _run(REFERENCE_FIXTURE, tmp_path).report
    assert report["validation_level"] == "SEMANTIC_RULES" and report["ruleset_used"] == list(COMPOSITION)


@pytest.mark.parametrize("rule_id", sorted(XSD_FRONTIERS))
def test_frontier_is_rejected_by_the_structure_check_before_any_rule(monkeypatch, tmp_path, rule_id):
    """BR-03 et BR-15 sont réellement interceptées par le contrôle de structure : le schéma impose l'élément, et
    la facture Peppol qui en est privée s'arrête à la structure — aucune lecture métier, aucune règle exécutée,
    la règle jamais nommée ni comptée. Une frontière qui passerait la structure changerait le décompte du profil."""
    name, xsd_path, type_name, element = XSD_FRONTIERS[rule_id]
    assert _schema_occurrences(xsd_path, type_name, element) == ("1", "1"), (rule_id, element)
    removed, comment = _single_removed_line(name)
    assert removed.strip().startswith(f"<{element}"), rule_id                 # l'élément obligatoire est retiré
    assert comment.startswith(
        f"<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-b cloture - frontiere {rule_id} : ")
    assert comment.endswith(" (rejet attendu au XSD) -->") and "--" not in comment[4:-3]
    # Le document est reconnu comme facture Peppol ; le vrai pipeline l'arrête à la structure, pour cet élément.
    assert detect_document(FIX / name).resolved_profile_id == PROFILE_ID
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert report["profil"] == PROFILE_ID and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert report["validation_level"] != "SEMANTIC_RULES" and report["ruleset_used"] == []
    assert report["compliance_status"] == "NON_COMPLIANT" and report["code_statut"] == 251
    assert result.trace.rule_result is None and result.trace.ruleset_used == ()
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert spies.steps == {"resolve_rulesets": 0, "dispatch_rules": 0}
    assert [Path(p).name for p in spies.xsd_paths] == ["UBL-Invoice-2.1.xsd"]
    (entry,) = report["erreurs"]
    assert entry["code"] == "IRR_SYNTAX" and entry["niveau"] == "SYNTAXIQUE XSD"
    assert f"Balise attendue : {element}." in entry["message"], entry["message"]
    # Aucune règle n'est comptée comme évaluée, et l'identifiant de la règle n'apparaît nulle part.
    scope = report["portee_validation"]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_en_violation"]) == (0, 0, 0)
    assert scope["detail_non_evaluees"] == []
    written = _written(report)
    assert rule_id not in json.dumps(written, ensure_ascii=False)
    assert written == {k: v for k, v in report.items() if k != "_filepath"}


@pytest.mark.parametrize("rule_id", sorted(RECOGNITION_FRONTIERS))
def test_frontier_is_stopped_by_the_recognition_of_the_profile(monkeypatch, tmp_path, rule_id):
    """PEPPOL-EN16931-R001 (identifiant de processus absent) et BR-01 (identifiant de spécification absent) : le
    schéma laisse ces deux éléments facultatifs ; c'est la reconnaissance du profil qui arrête le document. Il
    n'est reconnu comme facture d'aucun profil (identification incomplète) : rien n'est contrôlé — ni structure,
    ni lecture métier, ni règle —, la conformité n'est pas évaluée, et la règle n'est ni nommée ni comptée."""
    name, element = RECOGNITION_FRONTIERS[rule_id]
    assert _schema_occurrences(XSD_PATH, "InvoiceType", element) == ("0", "1"), element
    removed, _comment = _single_removed_line(name)
    assert removed.startswith(f"  <{element}>") and f"<{element}" not in (FIX / name).read_text(encoding="utf-8")
    detection = detect_document(FIX / name)
    assert detection.resolved_profile_id is None and detection.reason is INSUFFICIENT
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert report["profil"] == "INCONNU" and report["processing_status"] == "UNKNOWN_PROFILE"
    assert _codes(report) == ["PROFILE_MARKERS_INSUFFICIENT"]
    assert report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None
    assert report["validation_level"] == "DETECTION_ONLY" and report["validation_level"] != "SEMANTIC_RULES"
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    assert result.trace.rule_result is None and result.trace.ruleset_used == ()
    assert spies.nothing_was_executed()
    assert all(entry["niveau"] != "REGLE METIER" for entry in report["erreurs"])
    # Aucun décompte de règles n'est publié, et l'identifiant de la règle n'apparaît nulle part.
    assert report.get("portee_validation") is None
    written = _written(report)
    text = json.dumps(written, ensure_ascii=False)
    assert rule_id not in text and "R001" not in text
    assert written == {k: v for k, v in report.items() if k != "_filepath"}


def test_r001_is_not_checked_for_an_invoice_element_placed_in_an_extension(tmp_path):
    """Limite déclarée depuis le lot 1 (en-tête de rules/profiles/peppol_bis_invoice.py), rappelée ici pour que le
    classement de R001 ne dise pas plus que ce qui est vrai : R001 est interceptée pour la RACINE du fichier, qui
    est le document reconnu. Un élément Invoice placé dans une extension — autre contexte de la même règle
    officielle — n'est pas contrôlé par R001 : un document reconnu qui en porte un, sans identifiant de processus,
    atteint les règles, et R001 n'est ni publiée ni comptée."""
    name = "pep_r16_r003_document_dans_extension.xml"
    root = etree.parse(str(FIX / name)).getroot()
    ubl, cbc = "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}", (
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}")
    (nested,) = [element for element in root.iter(ubl + "Invoice") if element is not root]
    assert nested.find(cbc + "ProfileID") is None and root.find(cbc + "ProfileID") is not None
    report = _run(name, tmp_path).report
    assert report["validation_level"] == "SEMANTIC_RULES" and report["ruleset_used"] == list(COMPOSITION)
    assert "PEPPOL-EN16931-R001" not in json.dumps(_written(report), ensure_ascii=False)
    assert peppol_rules.INTERCEPTED_UPSTREAM == ("PEPPOL-EN16931-R001",)


# ------------------------------------------------------------
# Répartition des 65 lignes de la liste fermée du profil
# ------------------------------------------------------------
# Les 65 identifiants de la liste fermée (matrice Q9 finale, lignes du profil, dans l'ordre du fichier), figés ici :
# la matrice est sous docs/, qui n'est pas dans un clone.
CLOSED_LIST_BUSINESS = (
    "BR-01", "BR-02", "BR-03", "BR-04", "BR-05", "BR-06", "BR-08", "BR-09", "BR-07", "BR-10", "BR-11", "BR-12",
    "BR-13", "BR-14", "BR-15", "BR-CO-10", "BR-CO-11", "BR-CO-12", "BR-CO-13", "BR-CO-14", "BR-CO-15",
    "PEPPOL-EN16931-R001", "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004", "PEPPOL-EN16931-R003",
    "PEPPOL-EN16931-R020", "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054",
    "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005", "PEPPOL-EN16931-R051", "PEPPOL-EN16931-R040",
    "PEPPOL-EN16931-R041", "PEPPOL-EN16931-R042", "PEPPOL-EN16931-R043", "PEPPOL-EN16931-R120",
    "PEPPOL-EN16931-R121", "PEPPOL-EN16931-R130")
CLOSED_LIST_SYNTAX = (
    "PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002", "PEPPOL-EN16931-R100",
    "PEPPOL-EN16931-R101", "UBL-DT-01", "UBL-SR-12", "UBL-SR-18", "UBL-SR-48")
CLOSED_LIST_CODE_LISTS = (
    "PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL006",
    "PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0100", "PEPPOL-EN16931-P0112",
    "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16", "BR-CL-17", "BR-CL-18", "BR-CL-22", "BR-CL-23")
CLOSED_LIST = CLOSED_LIST_BUSINESS + CLOSED_LIST_SYNTAX + CLOSED_LIST_CODE_LISTS
# Répartition, écrite à la main. Exécutées par le ruleset EN16931_CORE_INVOICE (18 des 38 règles de ce ruleset :
# les 20 autres s'exécutent sur une facture Peppol sans être des lignes de cette liste).
EXECUTED_BY_THE_EN16931_RULESET = (
    "BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11", "BR-12", "BR-13", "BR-14",
    "BR-CO-10", "BR-CO-11", "BR-CO-12", "BR-CO-13", "BR-CO-14", "BR-CO-15")
# Exécutées par le ruleset PEPPOL_BIS_INVOICE : 17 règles métier, 9 compléments syntaxiques, 14 listes de codes.
EXECUTED_BY_THE_PEPPOL_RULESET = (
    "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004", "PEPPOL-EN16931-R003", "PEPPOL-EN16931-R020",
    "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054", "PEPPOL-EN16931-R055",
    "PEPPOL-EN16931-R005", "PEPPOL-EN16931-R051", "PEPPOL-EN16931-R040", "PEPPOL-EN16931-R041",
    "PEPPOL-EN16931-R042", "PEPPOL-EN16931-R043", "PEPPOL-EN16931-R120", "PEPPOL-EN16931-R121",
    "PEPPOL-EN16931-R130",
    "PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002", "PEPPOL-EN16931-R100",
    "PEPPOL-EN16931-R101", "UBL-DT-01", "UBL-SR-12", "UBL-SR-18", "UBL-SR-48",
    "PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL006",
    "PEPPOL-EN16931-P0112", "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16", "BR-CL-17", "BR-CL-18",
    "BR-CL-22", "BR-CL-23")
# Retenues sans livraison -> motif (liste propre à l'artefact Peppol, licence de redistribution non établie).
WITHHELD_RULE_MOTIFS = {
    rule_id: "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE"
    for rule_id in ("PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0100")}
MATRIX = (PROJECT_ROOT / "docs" / "referentiel_v1_2_5" / "02_REFERENTIEL_NORMATIF_V1_2_5"
          / "07_CONTROLES_QUALITE_ET_RECONCILIATION" / "MATRICE_Q9_FINALE.csv")


def test_the_65_lines_of_the_closed_list_are_executed_intercepted_or_withheld(record_property, tmp_path):
    """Répartition complète de la liste fermée du profil : 58 règles exécutées, 4 interceptées en amont (chacune
    avec son fichier), 3 retenues sans livraison (chacune avec son motif). La somme vaut 65 ; aucune règle
    n'appartient à deux groupes ; une règle interceptée ou retenue n'est jamais exécutée ni comptée."""
    assert len(CLOSED_LIST) == len(set(CLOSED_LIST)) == 65
    assert (len(CLOSED_LIST_BUSINESS), len(CLOSED_LIST_SYNTAX), len(CLOSED_LIST_CODE_LISTS)) == (39, 9, 17)
    executed = EXECUTED_BY_THE_EN16931_RULESET + EXECUTED_BY_THE_PEPPOL_RULESET
    groups = (set(executed), set(INTERCEPTED_RULE_FIXTURES), set(WITHHELD_RULE_MOTIFS))
    assert [len(group) for group in groups] == [58, 4, 3] and len(executed) == 58
    assert set().union(*groups) == set(CLOSED_LIST) and sum(len(group) for group in groups) == 65   # aucun doublon
    # Le code dit la même chose : ce que les deux rulesets de la composition exécutent réellement.
    en_rule_ids = set(en16931_rules.RULE_ID_BY_IMPLEMENTATION.values())
    peppol_rule_ids = tuple(peppol_rules.RULE_ID_BY_IMPLEMENTATION.values())
    assert len(en_rule_ids) == 38 and len(peppol_rule_ids) == len(set(peppol_rule_ids)) == 40
    assert en_rule_ids & set(CLOSED_LIST) == set(EXECUTED_BY_THE_EN16931_RULESET)
    assert len(en_rule_ids - set(CLOSED_LIST)) == 20                          # exécutées, hors de la liste fermée
    assert set(peppol_rule_ids) == set(EXECUTED_BY_THE_PEPPOL_RULESET) and not en_rule_ids & set(peppol_rule_ids)
    assert tuple(peppol_rules.WITHHELD_CODE_LIST_RULES) == tuple(WITHHELD_RULE_MOTIFS)
    assert set(WITHHELD_RULE_MOTIFS.values()) == {peppol_rules.WITHHELD_CODE_LIST_MOTIF}
    assert set(peppol_rules.INTERCEPTED_UPSTREAM) <= set(INTERCEPTED_RULE_FIXTURES)
    # Par nature : 39 règles métier (18 + 17 exécutées, 4 interceptées), 9 compléments (tous exécutés),
    # 17 listes de codes (14 exécutées, 3 retenues).
    assert set(CLOSED_LIST_BUSINESS) - groups[0] == groups[1] and len(set(CLOSED_LIST_BUSINESS) & groups[0]) == 35
    assert set(CLOSED_LIST_SYNTAX) <= groups[0]
    assert set(CLOSED_LIST_CODE_LISTS) - groups[0] == groups[2] and len(set(CLOSED_LIST_CODE_LISTS) & groups[0]) == 14
    # Une facture Peppol appelle 78 règles : les 58 de la liste, et les 20 autres règles du ruleset EN 16931.
    report = _run(REFERENCE_FIXTURE, tmp_path).report
    assert report["portee_validation"]["regles_appelees"] == 78 == len(en_rule_ids) + len(peppol_rule_ids)
    # Aucune règle interceptée ou retenue n'a d'implémentation liée, ni de mention dans le rapport.
    text = json.dumps(_written(report), ensure_ascii=False)
    for rule_id in list(INTERCEPTED_RULE_FIXTURES) + list(WITHHELD_RULE_MOTIFS):
        assert not any(key.endswith("." + rule_id) for key in dispatcher.IMPLEMENTATION_BINDINGS
                       if key.startswith(("EN16931-INV.", "PEPPOL-INV."))), rule_id
        assert rule_id not in text, rule_id
    # Chaque règle interceptée a son fichier ; chaque règle retenue n'a aucune fixture.
    for name in INTERCEPTED_RULE_FIXTURES.values():
        assert (FIX / name).is_file(), name
    for rule_id in WITHHELD_RULE_MOTIFS:
        assert not list(FIX.glob("pep_*_" + rule_id.rsplit("-", 1)[-1].lower() + "_*.xml")), rule_id
    # La matrice elle-même, lorsqu'elle est présente sur le poste (docs/ n'est pas suivi).
    if not MATRIX.is_file():
        reason = "docs/referentiel_v1_2_5 est absent de ce poste (dossier non suivi)"
        record_property("non_verifie", f"relecture de la matrice Q9 finale : {reason}")
        print(f"NON VERIFIE — relecture de la matrice Q9 finale : {reason}")
        return
    with MATRIX.open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["profile_id"] == PROFILE_ID]
    assert tuple(row["rule_id_officiel"] for row in rows) == CLOSED_LIST
    assert {row["statut_documentaire"] for row in rows} == {"VERIFIED"}
    by_kind = {kind: tuple(row["rule_id_officiel"] for row in rows if row["kind"] == kind)
               for kind in ("METIER", "COMPLEMENT", "LISTE_CODES")}
    assert by_kind == {"METIER": CLOSED_LIST_BUSINESS, "COMPLEMENT": CLOSED_LIST_SYNTAX,
                       "LISTE_CODES": CLOSED_LIST_CODE_LISTS}


# ============================================================
# Cible explicite : confirmée par les marqueurs, jamais imposée
# ============================================================

def _with_target(path, tmp_path, profile_id):
    return validate_document(str(path), output_dir=str(tmp_path),
                             service_context=ValidationTargetContext(profile_id=profile_id))


def test_explicit_peppol_target_is_confirmed_when_the_document_is_recognised(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    confirmed = _with_target(FIX / "pep_valide_processus_01.xml", tmp_path, PROFILE_ID)
    assert confirmed.trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert confirmed.trace.target_provenance == validator.TARGET_PROVENANCE_EXPLICIT_CONFIRMED
    assert confirmed.trace.requested_target == PROFILE_ID and confirmed.trace.selected_profile_id == PROFILE_ID
    assert confirmed.trace.internal_target_context is None
    # R16-b lot 1 — attendu actualisé (avant : niveau PARSED, ruleset_used vide, carte
    # MAX_VALIDATION_LEVEL_REACHED, aucune règle) : la cible confirmée reçoit la composition déclarée.
    assert confirmed.report["validation_level"] == "SEMANTIC_RULES"
    assert confirmed.report["ruleset_used"] == list(COMPOSITION)
    assert confirmed.report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert _codes(confirmed.report) == [] and confirmed.report["compliance_status"] == "COMPLIANT"
    assert spies.parsers["ubl_invoice_en16931"] == 1 and spies.composition_ran_once()


@pytest.mark.parametrize("path, r6_reason, detected", [
    # Document qui n'indique pas le profil : la cible ne le complète ni ne le force.
    (INVOICE_WITHOUT_PROFILE, ResolutionReason.UNKNOWN_PROFILE, None),
    (FIX / "pep_processus_absent.xml", ResolutionReason.UNKNOWN_PROFILE, None),
    (FIX / "pep_marqueur_double_deux_points.xml", ResolutionReason.UNKNOWN_PROFILE, None),
    (FIX / "pep_marqueur_customization_duplique.xml", ResolutionReason.UNKNOWN_PROFILE, None),
    (AUNZ, ResolutionReason.UNKNOWN_PROFILE, None),
    # Document d'un autre profil reconnu : la cible ne l'écrase jamais.
    (EN_FIX / "inv_en16931_valide.xml", ResolutionReason.UNSUPPORTED_PROFILE, EN_PROFILE_ID),
    (FIX / "pep_marqueur_en16931_strict_processus_peppol.xml", ResolutionReason.UNSUPPORTED_PROFILE, EN_PROFILE_ID),
    # Avoir portant les marqueurs Peppol : type de document différent.
    # R19 — attendu actualisé (avant : DOCUMENT_TYPE_UNSUPPORTED, aucun profil détecté) : l'exemple d'origine
    # OpenPeppol est désormais reconnu comme avoir Peppol BIS ; la cible « facture Peppol » est refusée comme pour
    # tout autre profil reconnu. Le refus par type de document reste couvert par l'avoir qui porte l'identifiant de
    # spécification Peppol sans identifiant de processus (profil non résolu).
    (REAL / "unsupported" / "base-creditnote-correction.xml", ResolutionReason.UNSUPPORTED_PROFILE,
     "PEPPOL_BIS_UBL_CREDITNOTE"),
    (CN_FIX / "cn_marqueur_peppol.xml", ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED, None),
    (CN_FIX / "cn_en16931_valide.xml", ResolutionReason.UNSUPPORTED_PROFILE, "EN16931_CORE_UBL_CREDITNOTE"),
], ids=lambda value: value.name if isinstance(value, Path) else None)
def test_explicit_peppol_target_never_forces_the_profile(monkeypatch, tmp_path, path, r6_reason, detected):
    spies = _Spies(monkeypatch)
    refused = _with_target(path, tmp_path, PROFILE_ID)
    trace, report = refused.trace, refused.report
    assert trace.detected_profile_id == detected and trace.selected_profile_id is None
    assert trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET and trace.target_provenance is None
    assert trace.schema_resolution.supported is False and trace.schema_resolution.reason is r6_reason
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None and report["ruleset_used"] == []
    assert _codes(report) == [r6_reason.value] and spies.nothing_was_executed()
    assert report["erreurs"][0]["message"].startswith(
        "Le profil de facturation demandé ne peut pas être appliqué à ce document : ")


def test_other_targets_on_a_peppol_invoice_behave_as_observed_without_forcing_anything(monkeypatch, tmp_path):
    """Comportement réel constaté et figé pour une facture Peppol reconnue.

    Cible EN16931_CORE_UBL_INVOICE : le document relève d'un autre profil
    reconnu — refus contrôlé, rien n'est exécuté. Cible AIFE BASE (service
    historique) : mesure conservatoire — le document n'est pas soumis à la
    reconnaissance du profil Peppol, le service répond comme en V3 (schéma AIFE,
    erreurs de structure), sans parser ni règle."""
    path = FIX / "pep_valide_processus_01.xml"
    spies = _Spies(monkeypatch)
    en = _with_target(path, tmp_path / "en", EN_PROFILE_ID)
    assert en.trace.detected_profile_id == PROFILE_ID and en.trace.selected_profile_id is None
    assert en.trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert en.report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(en.report) == ["UNSUPPORTED_PROFILE"]
    assert en.report["profile_id"] == EN_PROFILE_ID and en.report["profil"] == "UNSUPPORTED"
    assert en.report["erreurs"][0]["message"] == (
        "Le profil de facturation demandé ne peut pas être appliqué à ce document : le document relève d'un autre "
        "profil de facturation. Un profil demandé n'est jamais imposé à un document qui ne l'indique pas. "
        "Le document n'a donc pas été contrôlé.")
    assert spies.nothing_was_executed()

    # Correctif « service historique et facture Peppol reconnue » (contrat R9) — attendus actualisés (avant,
    # mesure conservatoire : profil détecté None, raison UNKNOWN_PROFILE, « profil » BASE, schéma
    # F1BASE_UBL-invoice-2.1.xsd exécuté, xsd_status FAILED, niveau XSD_ONLY, 11 erreurs IRR_SYNTAX) : la cible
    # AIFE BASE se comporte comme toute autre cible face à un autre profil reconnu — refus contrôlé, rien
    # n'est exécuté.
    aife = _with_target(path, tmp_path / "aife", AIFE_PROFILE_ID)
    assert aife.trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert aife.trace.detected_profile_id == PROFILE_ID and aife.trace.detection.reason is None
    assert aife.trace.selected_profile_id is None
    assert aife.trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert aife.report["profil"] == "UNSUPPORTED" and aife.report["xsd_used"] is None
    assert aife.report["xsd_status"] == "NOT_RUN" and aife.report["validation_level"] == "DETECTION_ONLY"
    assert _codes(aife.report) == ["UNSUPPORTED_PROFILE"] and aife.report["nb_erreurs"] == 1
    assert aife.report["profile_id"] == AIFE_PROFILE_ID and aife.report["processing_status"] == "UNSUPPORTED_PROFILE"
    assert aife.report["ruleset_used"] == [] and spies.nothing_was_executed()


# ============================================================
# Service historique AIFE BASE : refus contrôlé d'une facture Peppol reconnue (contrat R9)
# ============================================================
# Correctif « service historique et facture Peppol reconnue » — section actualisée (avant : « Service historique
# AIFE BASE : sorties de la V3 (mesure conservatoire) »). La mesure conservatoire de R15-b est levée : le contrat
# R9 s'applique. Chaque attendu modifié ci-dessous porte sa valeur d'avant.

def test_legacy_service_neutral_list_is_closed_to_the_core_profile_only():
    # Attendu actualisé (avant : test « …is_closed_to_exactly_two_profiles », liste == {EN_PROFILE_ID, PROFILE_ID},
    # profils conservés == tous sauf ces deux-là, len(kept) == 12) : le profil Peppol n'est plus dans la liste.
    assert validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS == frozenset({EN_PROFILE_ID})
    assert isinstance(validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS, frozenset)
    kept = validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None)
    all_ids = [p.profile_id for p in list_profiles()]
    assert [p.profile_id for p in kept] == [i for i in all_ids if i != EN_PROFILE_ID]
    assert len(kept) == 13 and {"EN16931_CORE_UBL_CREDITNOTE", PROFILE_ID} <= {p.profile_id for p in kept}
    # Portée : le seul service historique. La détection automatique et toute autre cible voient tous les profils.
    assert validator._detection_profiles(None, None) is None
    for other in (PROFILE_ID, EN_PROFILE_ID, "EN16931_CORE_UBL_CREDITNOTE", "AIFE_FULL_UBL_INVOICE"):
        assert validator._detection_profiles(ValidationTargetContext(profile_id=other), None) is None


def test_legacy_service_refuses_recognised_peppol_invoices_without_fabricating_a_detection(monkeypatch, tmp_path):
    """Attendus actualisés (avant : test « …keeps_its_v3_output_on_peppol_invoices… » — détection du service
    historique sans profil ni marqueur, raison UNKNOWN_PROFILE ; rapport de la V3 : profil « BASE », schéma
    F1BASE_UBL-invoice-2.1.xsd exécuté, 19 erreurs IRR_SYNTAX). Contrat R9 : la détection réelle reconnaît le
    profil Peppol, le service historique refuse, rien n'est exécuté, la cible reste la cible demandée."""
    spies = _Spies(monkeypatch)
    path = REAL / "valid" / "base-example.xml"
    assert detect_document(path).resolved_profile_id == PROFILE_ID            # la détection automatique reconnaît le profil
    result = validate_document(str(path), output_dir=str(tmp_path), service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    trace, report = result.trace, result.report
    # Trace du service historique : la détection réelle (profil reconnu par ses marqueurs), jamais fabriquée.
    assert trace.detection.resolved_profile_id == PROFILE_ID and trace.detection.matched_markers != ()
    assert trace.detection.reason is None
    assert trace.detection == detect_document(path)
    assert trace.detection.customization_id == P and trace.detection.profile_id_value == P01
    assert trace.resolution_input is trace.detection                          # aucune détection secondaire
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.profile.profile_id == AIFE_PROFILE_ID                        # la cible reste la cible demandée
    assert trace.selected_profile_id is None
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert report["profil"] == "UNSUPPORTED" and report["xsd_used"] is None and report["xsd_status"] == "NOT_RUN"
    assert report["nb_erreurs"] == 1 and _codes(report) == ["UNSUPPORTED_PROFILE"]
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["ruleset_used"] == []
    assert spies.nothing_was_executed()
    facade = validate_invoice(str(path), output_dir=str(tmp_path / "facade"))
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in facade.items() if k not in drop} == {k: v for k, v in report.items() if k not in drop}


def test_legacy_service_still_refuses_any_other_positively_recognised_profile(monkeypatch, tmp_path):
    """La liste est fermée : un profil positivement reconnu qui n'y figure pas
    reste un refus contrôlé du service historique (contrat R9). Profil
    synthétique reconnu par un marqueur exact réellement porté par le document ;
    aucune détection n'est fabriquée."""
    marker = ProfileMarkerDefinition(
        marker_id="SYNTH_R15B_CID", marker_type=MarkerType.CUSTOMIZATION_ID, value=AUNZ_VALUE,
        match_mode=MarkerMatchMode.EXACT, source_id="SYNTH_SOURCE_R15B", source_version="0")
    synth = dataclasses.replace(
        get_profile("AIFE_FULL_UBL_INVOICE"), profile_id="SYNTH_R15B_OTHER_INVOICE",
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED, required_marker_ids=("SYNTH_R15B_CID",),
        detection_markers=(marker,), normative_source_refs=("SYNTH_SOURCE_R15B",))
    profiles = {p.profile_id: p for p in list_profiles()}
    profiles[synth.profile_id] = synth
    assert synth.profile_id not in validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS
    spies = _Spies(monkeypatch)
    result = validate_document(str(AUNZ), output_dir=str(tmp_path), registry=profiles,
                               service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    trace, report = result.trace, result.report
    assert trace.detection.resolved_profile_id == synth.profile_id and trace.detection.matched_markers == ("SYNTH_R15B_CID",)
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.profile.profile_id == AIFE_PROFILE_ID                         # la cible reste la cible demandée
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(report) == ["UNSUPPORTED_PROFILE"]
    assert report["profil"] == "UNSUPPORTED" and report["xsd_used"] is None and spies.nothing_was_executed()
    # Sans ce profil synthétique, le même document suit le service historique comme en V3.
    plain = validate_document(str(AUNZ), output_dir=str(tmp_path / "v3"), service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)
    assert plain.trace.detection.resolved_profile_id is None and plain.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"


# ============================================================
# Tests de garde nommés (contrat R15)
# ============================================================

def test_peppol_never_routes_to_aife(monkeypatch, tmp_path):
    """Aucun document Peppol reconnu — fixtures et exemples officiels — ne
    reçoit le schéma AIFE, le parser AIFE ou une règle AIFE, en détection
    automatique comme sous cible explicite Peppol ; un document Peppol non
    reconnu ne retombe jamais sur AIFE."""
    spies = _Spies(monkeypatch)
    documents = [FIX / name for name in RECOGNISED] + [REAL / name for name in REAL_INVOICES]
    for index, path in enumerate(documents):
        for target in (None, PROFILE_ID):
            kwargs = {} if target is None else {"service_context": ValidationTargetContext(profile_id=target)}
            result = validate_document(str(path), output_dir=str(tmp_path / f"{index}_{target}"), **kwargs)
            assert result.trace.profile.profile_id == PROFILE_ID, path.name
            assert result.trace.profile_source != validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
            assert result.trace.parser_used in (None, "ubl_invoice_en16931"), path.name
            # R16-b lot 1 — attendu actualisé (avant : ruleset_used toujours vide) : aucune règle, ou la
            # composition déclarée du profil ; jamais le bundle AIFE.
            assert result.trace.ruleset_used in ((), COMPOSITION), path.name
            assert result.report["profil"] in (PROFILE_ID, "UNSUPPORTED")
            text = json.dumps({k: v for k, v in result.report.items() if k != "_filepath"}, ensure_ascii=False)
            assert "AIFE" not in text and "F1BASE" not in text, path.name
    for name in NOT_SELECTED:                                                  # aucun repli
        result = _run(name, tmp_path / name)
        assert result.trace.profile is None and result.report["xsd_used"] is None, name
    # R16-b lot 1 — attendu actualisé (avant : aucune règle appelée) : seules des règles de la composition
    # du profil ont été appelées ; aucune des 19 règles AIFE, aucune règle d'avoir.
    assert spies.parsers["ubl_invoice"] == 0 and spies.only_invoice_composition_rules()
    assert spies.rules_called() == {key for key in spies.rules if key.startswith(("EN16931-INV.", "PEPPOL-INV."))}
    assert all(spies.rules[key] == 0 for key in dispatcher.IMPLEMENTATION_BINDINGS
               if not key.startswith(("EN16931-INV.", "PEPPOL-INV.")))
    assert spies.xsd_paths and {Path(p).name for p in spies.xsd_paths} == {"UBL-Invoice-2.1.xsd"}
    # Tables fermées : le profil n'a ni le parser AIFE, ni le bundle AIFE.
    assert PROFILE_PARSER_IDS[PROFILE_ID] == "ubl_invoice_en16931"
    selected = resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1,
                              document_type=DocumentType.INVOICE, profile_id=PROFILE_ID)
    assert selected.parser_id == "ubl_invoice_en16931" and PARSER_BINDINGS[selected.parser_id] is parse_ubl_invoice
    assert "AIFE_BASE_INVOICE_V3_19" not in get_profile(PROFILE_ID).declared_rulesets
    assert get_profile(PROFILE_ID).schema_ref != get_profile(AIFE_PROFILE_ID).schema_ref


@pytest.mark.parametrize("name", NOT_SELECTED)
def test_profile_wrong_marker(monkeypatch, tmp_path, name):
    """Marqueur faux, partiel, absent ou multiple : le profil n'est pas
    sélectionné, rien n'est contrôlé, la cible explicite n'y change rien. Le
    code publié est la raison de la détection : UNKNOWN_PROFILE quand
    l'identifiant de spécification est présent et refusé par R004,
    PROFILE_MARKERS_INSUFFICIENT quand l'identification est incomplète."""
    spies = _Spies(monkeypatch)
    result = _run(name, tmp_path / "auto")
    report = result.report
    assert result.trace.profile is None and report["profile_id"] is None and report["profil"] == "INCONNU"
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["validation_level"] == "DETECTION_ONLY"
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    assert _codes(report) == [DETECTION[name][1].value] and report["sources_validation"] == {}
    assert result.trace.detection.matched_markers == DETECTION[name][2]
    forced = _with_target(FIX / name, tmp_path / "cible", PROFILE_ID)
    assert forced.trace.selected_profile_id is None and forced.report["xsd_status"] == "NOT_RUN"
    assert _codes(forced.report) == ["UNKNOWN_PROFILE"] and spies.nothing_was_executed()


def test_profile_wrong_document_type(monkeypatch, tmp_path):
    """Racine CreditNote avec les marqueurs Peppol : jamais la facture Peppol.
    Le profil Peppol de l'avoir reste PLANNED (hors périmètre) : inchangé.

    R19 — attendus actualisés (avant : profil de l'avoir PLANNED ; pour les deux avoirs, aucun profil, raison
    UNKNOWN_PROFILE, aucun marqueur ; cible « facture Peppol » refusée DOCUMENT_TYPE_UNSUPPORTED). L'avoir Peppol
    BIS est livré : l'exemple d'origine est reconnu comme avoir Peppol (la cible « facture Peppol » est alors refusée
    comme pour tout autre profil reconnu, UNSUPPORTED_PROFILE) ; l'avoir sans identifiant de processus est une
    preuve partielle de l'avoir Peppol (cible refusée par type de document, comme avant). Inchangé : jamais la
    facture Peppol, rien de la facture n'est exécuté."""
    assert get_profile("PEPPOL_BIS_UBL_CREDITNOTE").profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    expected = {
        "base-creditnote-correction.xml": ("PEPPOL_BIS_UBL_CREDITNOTE", None, ResolutionReason.UNSUPPORTED_PROFILE),
        "cn_marqueur_peppol.xml": (None, DetectionReason.PROFILE_MARKERS_INSUFFICIENT,
                                   ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED),
    }
    spies = _Spies(monkeypatch)
    for path in (REAL / "unsupported" / "base-creditnote-correction.xml", CN_FIX / "cn_marqueur_peppol.xml"):
        resolved, reason, r6_reason = expected[path.name]
        detection = detect_document(path)
        assert detection.document_type is DocumentType.CREDIT_NOTE and detection.resolved_profile_id == resolved
        assert detection.reason is reason and not set(detection.matched_markers) & {MK_C, MK_01, MK_FR, MK_FN, MK_02}
        target = _with_target(path, tmp_path / "cible", PROFILE_ID)
        assert target.trace.schema_resolution.reason is r6_reason
        assert target.report["xsd_status"] == "NOT_RUN" and target.report["compliance_status"] == "NOT_EVALUATED"
    assert spies.nothing_was_executed()
    auto = validate_document(str(CN_FIX / "cn_marqueur_peppol.xml"), output_dir=str(tmp_path / "auto"))
    assert auto.report["processing_status"] == "UNKNOWN_PROFILE" and auto.report["profile_id"] is None
    assert spies.nothing_was_executed()


@pytest.mark.parametrize("path", [
    INVOICE_WITHOUT_PROFILE, AUNZ, FIX / "pep_processus_absent.xml", FIX / "pep_marqueur_conformant.xml",
    EN_FIX / "inv_marqueur_peppol.xml", EN_FIX / "inv_marqueur_absent.xml",
], ids=lambda path: path.name)
def test_profile_unknown_no_rules(monkeypatch, tmp_path, path):
    """Profil non reconnu : aucun schéma, aucun parser, aucune règle, aucun repli."""
    spies = _Spies(monkeypatch)
    result = validate_document(str(path), output_dir=str(tmp_path))
    report = result.report
    assert result.trace.detection.resolved_profile_id is None and result.trace.profile is None
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["xsd_used"] is None and report["ruleset_used"] == [] and report["sources_validation"] == {}
    assert _codes(report) == [result.trace.detection.reason.value] and spies.nothing_was_executed()


# ============================================================
# Fixtures et catalogue
# ============================================================

CATALOGUE_COLUMNS = ["fixture", "profil_vise", "format_version", "categorie", "regles_concernees",
                     "erreurs_introduites", "resultat_attendu", "origine", "regles_violees"]


def _catalogue():
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == CATALOGUE_COLUMNS
        return list(reader)


def _lf_lines(path):
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf"), path.name                    # UTF-8 sans BOM
    text = data.replace(b"\r\n", b"\n").decode("utf-8")                       # fins de ligne du checkout neutralisées
    assert "\r" not in text, path.name
    return text.split("\n")


def test_catalogue_has_the_columns_of_the_en16931_invoice_catalogue():
    with (EN_FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        assert csv.DictReader(stream).fieldnames == CATALOGUE_COLUMNS
    rows = _catalogue()
    assert sorted(row["fixture"] for row in rows) == sorted(p.name for p in FIX.glob("pep_*.xml"))
    # R16-b lot 1 — attendu actualisé (avant : 28 lignes, toutes dérivées des fixtures de la facture EN 16931
    # et sans règle violée) : 34 lignes (71 depuis le lot 2) s'ajoutent pour les fixtures de règles
    # pep_r16_*.xml, dérivées de la
    # facture Peppol de référence ; leur colonne « regles_violees » est contrôlée dans
    # tests/test_peppol_invoice_rules.py. Les 28 lignes de R15-b gardent leurs exigences.
    # R16-b, clôture — attendu actualisé (avant : 28 + 235 lignes ; toute ligne hors pep_r16_*.xml était une ligne
    # de R15-b) : deux lignes s'ajoutent en fin de catalogue pour les fixtures de frontière pep_frontiere_*.xml,
    # dérivées elles aussi de la facture Peppol de référence ; elles ne sont pas des lignes de R15-b.
    assert len(rows) == EXPECTED_FIXTURE_COUNT + EXPECTED_R16_FIXTURE_COUNT + EXPECTED_FRONTIER_FIXTURE_COUNT == len(
        {row["fixture"] for row in rows})
    assert sorted(p.name for p in FIX.iterdir()) == sorted(
        [row["fixture"] for row in rows] + ["CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv", "LISEZ_MOI.md"])
    assert [row["fixture"] for row in rows[-EXPECTED_FRONTIER_FIXTURE_COUNT:]] == sorted(
        p.name for p in FIX.glob("pep_frontiere_*.xml"))                    # les frontières restent en fin de catalogue
    r15b = [row for row in rows if not row["fixture"].startswith(("pep_r16_", "pep_frontiere_"))]
    assert len(r15b) == EXPECTED_FIXTURE_COUNT and [row["fixture"] for row in rows[:EXPECTED_FIXTURE_COUNT]] == [
        row["fixture"] for row in r15b]                                     # les lignes de R15-b restent en tête
    for row in rows:
        assert re.fullmatch(r"pep_[a-z0-9]+_[a-z0-9_]+\.xml", row["fixture"]), row["fixture"]
        assert row["profil_vise"] == PROFILE_ID and row["format_version"] == "UBL 2.1 Invoice"
        assert row["erreurs_introduites"] and row["categorie"]
    for row in r15b:
        assert row["origine"].startswith("synthetique, derivee de tests/fixtures/invoice_en16931/")
        assert row["regles_violees"] == ""
    for row in rows[EXPECTED_FIXTURE_COUNT:]:
        assert row["origine"] == "synthetique, derivee de tests/fixtures/invoice_peppol/pep_valide_processus_01.xml"


@pytest.mark.parametrize("name", sorted(DETECTION))
def test_fixture_is_synthetic_and_well_formed_text(name):
    lines = _lf_lines(FIX / name)
    assert lines[0] == '<?xml version="1.0" encoding="UTF-8"?>'
    assert lines[1].startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R15-b - ")
    assert lines[1].endswith(" -->") and "--" not in lines[1][4:-3]
    assert lines[-1] == "" and not any(line != line.rstrip(" \t") for line in lines)


def test_reference_fixture_is_the_en16931_reference_with_the_two_peppol_markers():
    reference = _lf_lines(EN_FIX / "inv_en16931_valide.xml")
    peppol = _lf_lines(FIX / "pep_valide_processus_01.xml")
    marker = f"  <cbc:CustomizationID>{EN}</cbc:CustomizationID>"
    assert reference.count(marker) == 1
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
            # Le catalogue et la table de détection du test disent la même chose (fixtures de R15-b ; les
            # fixtures de règles de R16-b sont toutes reconnues).
            # R16-b, clôture — attendu actualisé (avant : seules les fixtures pep_r16_*.xml étaient hors de la
            # table de détection) : les deux fixtures de frontière pep_frontiere_*.xml sont reconnues elles aussi.
            if row["fixture"].startswith(("pep_r16_", "pep_frontiere_")):
                assert detection.resolved_profile_id == PROFILE_ID
            else:
                assert DETECTION[row["fixture"]][0] == detection.resolved_profile_id
        report = _run(row["fixture"], tmp_path).report
        assert report["processing_status"] == expected["traitement"], row["fixture"]
        assert report["validation_level"] == expected["niveau"], row["fixture"]
        assert report["xsd_status"] == expected["structure"], row["fixture"]
        assert report["compliance_status"] == expected["conformite"], row["fixture"]
        assert ("+".join(_codes(report)) or "aucun") == expected["codes"], row["fixture"]
        assert ("+".join(report["ruleset_used"]) or "aucune") == expected["regles"], row["fixture"]
        if expected["detection"] == PROFILE_ID:
            # R16-b lot 1 — attendu actualisé (avant : jamais de règle pour ce profil) : aucune règle, ou
            # la composition déclarée du profil, selon ce que le catalogue annonce.
            assert expected["regles"] in ("aucune", "EN16931_CORE_INVOICE+PEPPOL_BIS_INVOICE"), row["fixture"]
            assert report["ruleset_used"] in ([], list(COMPOSITION)), row["fixture"]
            assert (expected["regles"] == "aucune") is (expected["niveau"] != "SEMANTIC_RULES"), row["fixture"]
