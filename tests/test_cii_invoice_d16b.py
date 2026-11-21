# -*- coding: utf-8 -*-
"""R17 — support technique du profil CII_D16B_INVOICE.

Facture UN/CEFACT Cross Industry Invoice D16B (binding CEN EN 16931 natif,
sous-ensemble SCRDM distribué par CEN/TC 434, variante non couplée) : sélection
par cible explicite, contrôle de structure sur le schéma D16B, lecture du
document dans un modèle propre (CiiInvoice), rapport. Plafond PARSED : aucune
règle métier n'est exécutée à cette étape (R18), conformité NOT_EVALUATED,
ruleset_used vide.

Politique de sélection : racine CII ; spécification « urn:cen.eu:en16931:2017 »
déclarée exactement et une seule fois ; cible explicite CII_D16B_INVOICE
obligatoire ; schéma D16B valide. Sans cible, un document CII garde son
résultat d'avant R17 (profil non reconnu). La version n'est jamais déduite du
namespace, ni de la structure.

Fixtures : tests/fixtures/invoice_cii_d16b/ — exemples officiels CEN copiés à
l'octet, mutations du référentiel, fixtures synthétiques (données fictives) ;
catalogue CATALOGUE_FIXTURES_INVOICE_CII_D16B.csv ; vecteurs de détection
rejoués VECTEURS_DETECTION_REJOUES.csv.

Aucun contrôle ne dépend de docs/, de la date du jour ni des fins de ligne du
checkout (les octets du corpus et du schéma sont protégés par un .gitattributes
local et vérifiés par empreinte).

R18, lot 1 — attendus actualisés dans ce fichier. Le profil exécute désormais un
premier lot de règles (ruleset EN16931_CORE_CII_INVOICE, sept règles ; tests :
tests/test_cii_invoice_rules.py) : son plafond est SEMANTIC_RULES. Partout où un
attendu photographiait, pour un document LU, le plafond PARSED, la conformité
NOT_EVALUATED et un ruleset_used vide, il vaut désormais SEMANTIC_RULES, la
conformité évaluée sur les règles exécutées et le ruleset exécuté ; chaque
ligne modifiée porte la mention « R18, lot 1 — attendu actualisé » et sa valeur
d'avant. Le support technique sans règle (identifiant contractuel
test_support_without_rules) reste contrôlé, à l'identique, sur le profil
plafonné à PARSED. Les refus (spécification non confirmée, structure invalide,
absence de cible) gardent leurs attendus ; le corpus passe de 57 à 88 fichiers
(31 fixtures « cii_r18_ »).

R18, lot 2 — attendus actualisés dans ce fichier (mention « R18, lot 2 — attendu
actualisé » et valeur d'avant) : neuf gardes de cardinalité s'ajoutent au
ruleset (seize règles appelées) et le corpus passe de 88 à 102 fichiers
(14 fixtures « cii_r18_ » de plus, 45 en tout). Deux fixtures de R17,
cii_montants_repetes_ordre_a.xml et _b.xml, non modifiées, violent désormais
deux gardes : leur attendu vient du catalogue.

R18, lot 3 — attendus actualisés dans ce fichier (mention « R18, lot 3 — attendu
actualisé » et valeur d'avant) : neuf gardes de cardinalité de plus (vingt-cinq
règles appelées) et le corpus passe de 102 à 116 fichiers (14 fixtures
« cii_r18_ » de plus, 59 en tout). Les deux fixtures de R17 citées ci-dessus
violent une troisième garde (montant à payer) : attendu du catalogue.

R18, lot 4 — attendus actualisés dans ce fichier (mention « R18, lot 4 — attendu
actualisé » et valeur d'avant) : dix règles de totaux de plus (trente-cinq règles
appelées) et le corpus passe de 116 à 163 fichiers (47 fixtures « cii_r18_ » de
plus, 106 en tout). Quatre fixtures des lots 1 et 2, non modifiées, reçoivent
une violation du lot 4 : attendu du catalogue.

R18, lot 5 — attendus actualisés dans ce fichier (mention « R18, lot 5 — attendu
actualisé » et valeur d'avant) : dix règles de plus (montant à payer, TVA des
ventilations, sept listes de codes ; quarante-cinq règles appelées) et le corpus
passe de 163 à 203 fichiers (40 fixtures « cii_r18_ » de plus, 146 en tout).
Douze fixtures des lots 1 et 4, non modifiées, reçoivent une ou deux violations
du lot 5 : attendu du catalogue.

R18, lot 6 — attendus actualisés dans ce fichier (mention « R18, lot 6 — attendu
actualisé » et valeur d'avant) : dix règles de plus (parties de la facture, données
des ventilations de TVA ; cinquante-cinq règles appelées) et le corpus passe de 203
à 239 fichiers (36 fixtures « cii_r18_ » de plus, 182 en tout). Douze fixtures des
lots 1 et 5, non modifiées, reçoivent une ou deux violations du lot 6 : attendu du
catalogue.

R18, lot 7 — attendus actualisés dans ce fichier (mention « R18, lot 7 — attendu
actualisé » et valeur d'avant) : dix règles de plus (lignes de la facture, existence
d'une ventilation de TVA, TVA au taux normal ; soixante-cinq règles appelées) et le
corpus passe de 239 à 293 fichiers (54 fixtures « cii_r18_ » de plus, 236 en tout).
Sept fixtures des lots 1, 4, 5 et 6, non modifiées, reçoivent une violation du lot 7 :
attendu du catalogue.

R18, lot 8 — attendus actualisés dans ce fichier (mention « R18, lot 8 — attendu
actualisé » et valeur d'avant) : neuf règles de plus (remises et charges de niveau
document, moyens de paiement, base au taux normal ; soixante-quatorze règles appelées)
et le corpus passe de 293 à 362 fichiers (69 fixtures « cii_r18_ » de plus, 305 en
tout). Vingt et une fixtures des lots 1, 4, 5 et 7, non modifiées, reçoivent une ou
deux violations du lot 8 : attendu du catalogue.

Avenant A4 du 20/11/2026 (docs/multiprofile/AVENANT_A4_SELECTION_CII_PAR_
COMPATIBILITE_2026-11-20.md) — attendus actualisés dans ce fichier (mention
« Avenant A4 du 20/11/2026 — attendu actualisé (avant : …) »). Sans cible, le
profil de validation CII_D16B_INVOICE est choisi par compatibilité structurelle
lorsque la spécification est exacte et unique et que le schéma D16B valide le
document (exception R9-A4 : une seule exécution du schéma, résultat réutilisé) ;
spécification exacte mais structure non compatible : aucun profil, schéma exécuté
une fois sans rien publier, message dédié. La détection n'identifie toujours ni
profil ni version. Rapport (clause C12) : la phrase « La version du format CII
utilisée par l'émetteur ne peut pas être établie à partir du document. » figure,
avec ou sans cible, dans la mention de portée ou dans le message publié. Les
noms des tests de R17 sont conservés (clause C5), leur sens est précisé dans
leur docstring. Colonne `resultat_sans_cible` du catalogue et attendus des
vecteurs rejoués : colonne `note_avenant_a4` (valeur d'avant).
"""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest
import xmlschema
from lxml import etree

import pipeline.validator as validator
import profiles.registry as registry
from models.cii_invoice import CiiAmount, CiiInvoice, CiiLocation
from parsers.cii_parser import NS_RAM, NS_UDT, CiiParsingError, parse_cii_invoice
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_CII_INVOICE, resolve_parser
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import DocumentObservation, detect_document, inspect_document
from profiles.models import (
    ComplianceStatus,
    ContainerFormat,
    DetectionReason,
    DetectionResult,
    DocumentType,
    MarkerMatchMode,
    MarkerType,
    ProcessingStatus,
    ProfileMarkerDefinition,
    ProfileStatus,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
    XsdStatus,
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
    CII_SPECIFICATION_ABSENT,
    CII_SPECIFICATION_CONFIRMED,
    CII_SPECIFICATION_DIFFERENT,
    CII_SPECIFICATION_IDS,
    CII_SPECIFICATION_MULTIPLE,
    EXPLICIT_TARGET_REQUIRED_PROFILE_IDS,
    INTERNAL_TARGET_CONTEXT_PROFILE_IDS,
    STRUCTURAL_COMPATIBILITY_COMPATIBLE,
    STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE,
    TARGET_PROVENANCE_EXPLICIT_REQUIRED,
    TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY,
    UBL_VERSION_POLICY_PROFILE_IDS,
    CiiSpecificationDeclaration,
    ValidationTargetContext,
    evaluate_cii_specification_policy,
)
from rules import dispatcher
from rules.ruleset_registry import list_rulesets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_cii_d16b"
SYN = FIX / "synthetique"
OFFICIAL = FIX / "officiel_cen"
MUTATIONS = FIX / "mutations_referentiel"
CATALOGUE = FIX / "CATALOGUE_FIXTURES_INVOICE_CII_D16B.csv"
VECTORS = FIX / "VECTEURS_DETECTION_REJOUES.csv"
ORACLE_CII = PROJECT_ROOT / "tests" / "fixtures" / "valid_cii.xml"       # entrée de l'oracle V3 : jamais modifiée
UBL_INVOICE = PROJECT_ROOT / "tests" / "fixtures" / "valid_ubl.xml"
UBL_CREDIT_NOTE = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_ubl.xml"
PEPPOL_INVOICE = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol" / "pep_valide_processus_01.xml"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"

PROFILE_ID = "CII_D16B_INVOICE"
TARGET = ValidationTargetContext(profile_id=PROFILE_ID)
SPECIFICATION = "urn:cen.eu:en16931:2017"                 # valeur écrite à la main (contrat du profil)
XSD_DIR = "schemas/cii_d16b_scrdm_uncoupled"
XSD_PATH = XSD_DIR + "/uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd"
XSD_NAME = "CrossIndustryInvoice_100pD16B.xsd"
XSD_SHA256 = "b9798aafcba039d0630f0015ffae5092a1758bf924d19d97b6bf0bf9d95f22a0"
LICENSE_SHA256 = "281eed0c9d46e36be532978deb16e6351025c6ff32d97fe24e8cb190e4e0d923"
REFERENCE = "cii_valide_reference.xml"
RICH = "cii_donnees_multi_lignes_taux_remises_charges.xml"
HEADER = "/rsm:CrossIndustryInvoice"
SETTLEMENT = HEADER + "/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
SUMMATION = SETTLEMENT + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"
LINE = HEADER + "/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem"

# Textes publiés, écrits à la main.
PARSED_MESSAGE = (
    "Validation XSD et lecture du document réussies. Le profil 'CII_D16B_INVOICE' est déclaré au niveau maximal "
    "PARSED : aucune règle métier n'a été évaluée (conformité non évaluée).")
PARSED_RECOMMENDATION = (
    "Aucune correction du document n'est demandée par ce message : le contrôle s'est arrêté à l'étape prévue pour "
    "ce profil. Les vérifications qui n'ont pas été réalisées sont indiquées dans le message.")
REFUSAL_HEAD = "Le profil de facturation demandé ne peut pas être appliqué à ce document : "
REFUSAL_TAIL = (
    ". Un profil demandé n'est jamais imposé à un document qui ne l'indique pas exactement. Le document n'a donc "
    "pas été contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.")
REFUSAL_RECOMMENDATION = (
    "Vérifiez que le document indique le profil de facturation attendu et que ce profil correspond au type de "
    "document transmis (facture ou avoir), puis relancez la validation.")
UNKNOWN_PROFILE_MESSAGE = (
    "Le profil de facturation de ce document n'a pas pu être reconnu. Le document n'a donc pas été contrôlé : ni "
    "sa structure ni ses règles métier n'ont été vérifiées.")
LEGACY_CII_MESSAGE = (
    "Format 'CII D22B' détecté. Seul UBL 2.1 est supporté en Phase 1. CII D22B et Factur-X seront ajoutés en "
    "Phase 2.")
# Avenant A4 du 20/11/2026, clause C12 — phrase exacte de l'avenant (§ 2, point 7).
CII_VERSION_SENTENCE = (
    "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document.")
CII_COMPATIBILITY_SENTENCE = (
    "Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format CII D16B ; il a "
    "été contrôlé selon ce format.")
# Avenant A4 du 20/11/2026 — attendu actualisé (avant : UNKNOWN_PROFILE_MESSAGE seul, pour un document CII sans
# cible) : le message du refus « profil non reconnu » d'un document CII porte la phrase de la clause C12.
UNKNOWN_CII_MESSAGE = UNKNOWN_PROFILE_MESSAGE + " " + CII_VERSION_SENTENCE
# Avenant A4 du 20/11/2026 : spécification exacte, structure non compatible avec le format CII D16B.
NOT_COMPATIBLE_MESSAGE = (
    "Ce document indique la spécification EN 16931, mais sa structure n'est pas celle du format CII D16B : aucun "
    "profil de facturation ne lui a été appliqué et le document n'a donc pas été contrôlé. "
    + CII_VERSION_SENTENCE
    + " Pour obtenir le détail des écarts de structure, demandez explicitement son contrôle comme facture CII D16B.")


# ============================================================
# Outils
# ============================================================

def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _run(path, tmp_path, **kwargs):
    return validate_document(str(path), output_dir=str(tmp_path), **kwargs)


def _codes(report):
    return [e["code"] for e in report["erreurs"]]


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


def _catalogue():
    with CATALOGUE.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _vectors():
    with VECTORS.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _line_of(path, text):
    """Numéro de ligne de l'unique ligne du fichier qui contient `text` (calcul
    indépendant du parser)."""
    lines = [i for i, line in enumerate(Path(path).read_text(encoding="utf-8").split("\n"), start=1) if text in line]
    assert len(lines) == 1, (text, lines)
    return lines[0]


def _result_text(result):
    report = result.report
    return " ; ".join([
        "traitement=" + report["processing_status"], "niveau=" + report["validation_level"],
        "structure=" + report["xsd_status"], "conformite=" + report["compliance_status"],
        "profil=" + (report["profile_id"] or "aucun"), "format=" + report["format_detecte"],
        "codes=" + ("+".join(_codes(report)) or "aucun"),
    ])


def _specification_class(result):
    policy = result.trace.cii_specification_policy
    return policy.classification if policy is not None else "non evaluee"


class _Spies:
    """Compte les appels réels : chaque parser, chaque implémentation de règle,
    les étapes du moteur, et chaque exécution d'un schéma (dans l'ordre)."""

    def __init__(self, monkeypatch):
        self.parsers = {key: 0 for key in PARSER_BINDINGS}
        self.rules = {key: 0 for key in dispatcher.IMPLEMENTATION_BINDINGS}
        self.steps = {"resolve_schema": 0, "resolve_parser": 0, "resolve_rulesets": 0, "dispatch_rules": 0}
        self.schemas = []
        self.events = []
        bindings = dict(PARSER_BINDINGS)
        for key, function in PARSER_BINDINGS.items():
            if function is not None:
                bindings[key] = self._parser_spy(key, function)
        monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
        rules = {key: self._count(self.rules, key, function)
                 for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()}
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", rules)
        for name in self.steps:
            monkeypatch.setattr(validator, name, self._count(self.steps, name, getattr(validator, name)))
        real_selected = validator._validate_selected_xsd

        def selected_spy(accepted, xsd_file, *args, **kwargs):
            self.schemas.append(Path(xsd_file).name)
            self.events.append("xsd")
            return real_selected(accepted, xsd_file, *args, **kwargs)

        monkeypatch.setattr(validator, "_validate_selected_xsd", selected_spy)
        real_legacy_xsd = validator.validate_xsd

        def legacy_xsd_spy(accepted, **kwargs):
            if kwargs.get("xsd_path") is None:
                self.events.append("legacy_document_type_gate")
            return real_legacy_xsd(accepted, **kwargs)

        monkeypatch.setattr(validator, "validate_xsd", legacy_xsd_spy)

    @staticmethod
    def _count(counter, key, function):
        def spy(*args, **kwargs):
            counter[key] += 1
            return function(*args, **kwargs)
        return spy

    def _parser_spy(self, key, function):
        def spy(*args, **kwargs):
            self.parsers[key] += 1
            self.events.append("parser:" + key)
            return function(*args, **kwargs)
        return spy

    def rules_called(self):
        return {key for key, count in self.rules.items() if count}

    def nothing_was_executed(self):
        return (self.schemas == [] and sum(self.parsers.values()) == 0 and self.rules_called() == set()
                and self.steps["resolve_parser"] == 0 and self.steps["resolve_rulesets"] == 0
                and self.steps["dispatch_rules"] == 0)


CATALOGUE_ROWS = _catalogue()
CII_ROOT_FIXTURES = [row["fixture"] for row in CATALOGUE_ROWS
                     if row["famille"] not in ("document rejete a l'entree", "autre racine")]
# R18, lot 1 — attendu actualisé (avant : « traitement=COMPLETED ; niveau=PARSED ») : un document lu atteint
# désormais les règles.
READ_FIXTURES = [row["fixture"] for row in CATALOGUE_ROWS if row["resultat_cible_d16b"].startswith(
    "traitement=COMPLETED ; niveau=SEMANTIC_RULES")]
# Ruleset et implémentations exécutés pour un document lu (R18, lot 1 ; écrits à la main).
CII_RULESET = "EN16931_CORE_CII_INVOICE"
CII_IMPLEMENTATION_IDS = (
    "EN16931-CII.CII-SR-014", "EN16931-CII.CII-DT-097", "EN16931-CII.CII-DT-037",
    "EN16931-CII.BR-02", "EN16931-CII.BR-03", "EN16931-CII.BR-04", "EN16931-CII.BR-05",
    # R18, lot 2 — attendu actualisé (avant : la liste s'arrêtait à BR-05, sept implémentations) : les neuf
    # gardes de cardinalité du bloc de totaux suivent.
    "EN16931-CII.CII-SR-477", "EN16931-CII.CII-SR-478", "EN16931-CII.CII-SR-479",
    "EN16931-CII.CII-SR-480", "EN16931-CII.CII-SR-481", "EN16931-CII.CII-SR-482",
    "EN16931-CII.CII-SR-483", "EN16931-CII.CII-SR-484", "EN16931-CII.CII-SR-485",
    # R18, lot 3 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-485, seize implémentations) : les neuf gardes
    # de cardinalité suivantes du même bloc de totaux.
    "EN16931-CII.CII-SR-486", "EN16931-CII.CII-SR-487", "EN16931-CII.CII-SR-488",
    "EN16931-CII.CII-SR-489", "EN16931-CII.CII-SR-490", "EN16931-CII.CII-SR-491",
    "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494",
    # R18, lot 4 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-494, vingt-cinq implémentations) : les dix règles
    # de totaux (présence, puis calculs) suivent les gardes.
    "EN16931-CII.BR-12", "EN16931-CII.BR-13", "EN16931-CII.BR-14", "EN16931-CII.BR-15",
    "EN16931-CII.BR-CO-10", "EN16931-CII.BR-CO-11", "EN16931-CII.BR-CO-12",
    "EN16931-CII.BR-CO-13", "EN16931-CII.BR-CO-14", "EN16931-CII.BR-CO-15",
    # R18, lot 5 — attendu actualisé (avant : la liste s'arrêtait à BR-CO-15, trente-cinq implémentations) : montant à
    # payer, TVA des ventilations, puis sept règles de listes de codes.
    "EN16931-CII.BR-CO-16", "EN16931-CII.BR-CO-17", "EN16931-CII.BR-S-09",
    "EN16931-CII.BR-CL-01", "EN16931-CII.BR-CL-03", "EN16931-CII.BR-CL-04", "EN16931-CII.BR-CL-14",
    "EN16931-CII.BR-CL-16", "EN16931-CII.BR-CL-17", "EN16931-CII.BR-CL-18",
    # R18, lot 6 — attendu actualisé (avant : la liste s'arrêtait à BR-CL-18, quarante-cinq implémentations) : parties de
    # la facture, puis données des ventilations de TVA.
    "EN16931-CII.BR-06", "EN16931-CII.BR-07", "EN16931-CII.BR-08", "EN16931-CII.BR-09",
    "EN16931-CII.BR-10", "EN16931-CII.BR-11",
    "EN16931-CII.BR-45", "EN16931-CII.BR-46", "EN16931-CII.BR-47", "EN16931-CII.BR-48",
    # R18, lot 7 — attendu actualisé (avant : la liste s'arrêtait à BR-48, cinquante-cinq implémentations) : lignes de la
    # facture, existence d'une ventilation de TVA, puis TVA au taux normal.
    "EN16931-CII.BR-16", "EN16931-CII.BR-21", "EN16931-CII.BR-22", "EN16931-CII.BR-23",
    "EN16931-CII.BR-24", "EN16931-CII.BR-25", "EN16931-CII.BR-26", "EN16931-CII.BR-CO-18",
    "EN16931-CII.BR-S-01", "EN16931-CII.BR-S-02",
    # R18, lot 8 — attendu actualisé (avant : la liste s'arrêtait à BR-S-02, soixante-cinq implémentations) : remises,
    # puis charges de niveau document, moyens de paiement, puis base imposable au taux normal.
    "EN16931-CII.BR-31", "EN16931-CII.BR-32", "EN16931-CII.BR-33", "EN16931-CII.BR-36", "EN16931-CII.BR-37",
    "EN16931-CII.BR-38", "EN16931-CII.BR-49", "EN16931-CII.BR-50", "EN16931-CII.BR-S-08")
STRUCTURE_FIXTURES =[row["fixture"] for row in CATALOGUE_ROWS if row["famille"] == "structure D16B invalide"]
REFUSED_FIXTURES = [row["fixture"] for row in CATALOGUE_ROWS
                    if row["resultat_cible_d16b"].startswith("traitement=UNSUPPORTED_PROFILE ; niveau=DETECTION_ONLY")]


# ============================================================
# Registres : CII_D16B_INVOICE remplace CII_D22B_INVOICE
# ============================================================

def test_profile_replaces_d22b_in_both_registries():
    profiles = {p.profile_id: p for p in list_profiles()}
    assert len(profiles) == 14 and PROFILE_ID in profiles and "CII_D22B_INVOICE" not in profiles
    profile = get_profile(PROFILE_ID)
    assert profile.label == "UN/CEFACT CII D16B — Facture"
    assert profile.container_format is ContainerFormat.XML and profile.syntax is SyntaxType.CII
    assert profile.syntax_version is SyntaxVersion.CII_D16B and profile.document_type is DocumentType.INVOICE
    assert profile.schema_ref == "CII_D16B_INVOICE_SCHEMA"
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R18, lot 1 — attendu actualisé (avant : ValidationLevel.PARSED) : un premier lot de règles est livré.
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.declared_rulesets == ("EN16931_CORE_CII_INVOICE", "CII_D16B_INVOICE")
    assert profile.normative_source_refs == (registry.CII_D16B_XSD_SOURCE_REF,)
    assert XSD_SHA256 in registry.CII_D16B_XSD_SOURCE_REF and "100.D16B" in registry.CII_D16B_XSD_SOURCE_REF
    assert not hasattr(registry, "CII_D22B_ARTIFACT_SOURCE_REF")
    # Rulesets : identifiants repris.
    rulesets = {r.ruleset_id: r for r in list_rulesets()}
    assert len(rulesets) == 14 and "CII_D22B_INVOICE" not in rulesets
    for ruleset_id in ("EN16931_CORE_CII_INVOICE", "CII_BASIC_STRUCTURE", "CII_D16B_INVOICE"):
        ruleset = rulesets[ruleset_id]
        assert PROFILE_ID in ruleset.compatible_profile_ids and "CII_D22B_INVOICE" not in ruleset.compatible_profile_ids
        # R18, lot 1 — attendu actualisé (avant : les trois rulesets désactivés et vides, « aucun n'est exécutable
        # à cette étape ») : le ruleset commun porte les règles livrées (sept au lot 1, seize au lot 2, vingt-cinq au lot 3, trente-cinq au lot 4, quarante-cinq au lot 5, cinquante-cinq au lot 6, soixante-cinq au lot 7, soixante-quatorze depuis le lot 8 — R18, lot 8 : attendu actualisé, avant « soixante-cinq depuis le lot 7 » ; R18, lot 7 : avant « cinquante-cinq depuis le lot 6 ») ;
        # les deux autres restent vides.
        if ruleset_id == CII_RULESET:
            assert ruleset.enabled is True and ruleset.implementation_ids == CII_IMPLEMENTATION_IDS
        else:
            assert ruleset.enabled is False and ruleset.implementation_ids == ()
        assert ruleset.syntaxes == (SyntaxType.CII,) and ruleset.required_parser_ids == ("cii_invoice",)
        assert ruleset.required_model_types == ("CiiInvoice",)                 # R18, lot 1 (avant : « Invoice »)
    assert rulesets["EN16931_CORE_CII_INVOICE"].compatible_profile_ids == (PROFILE_ID, "FACTURX_CII")
    # R18, lot 1 — attendu actualisé (avant : aucune liaison « CII… » ni « EN16931-CII… ») : les seules liaisons
    # de la facture CII sont les implémentations livrées (sept au lot 1, seize au lot 2, vingt-cinq au lot 3, trente-cinq depuis le lot 4).
    assert not any(key.upper().startswith("CII") for key in dispatcher.IMPLEMENTATION_BINDINGS)
    assert tuple(key for key in dispatcher.IMPLEMENTATION_BINDINGS
                 if key.upper().startswith("EN16931-CII")) == CII_IMPLEMENTATION_IDS
    # Aucun profil SUPPORTED ; Factur-X reste reporté ; aucun identifiant D22B nulle part.
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    assert get_profile("FACTURX_CII").profile_status is ProfileStatus.PLANNED
    assert not any("D22B" in p.profile_id or "D22B" in (p.schema_ref or "") for p in list_profiles())
    validate_registry()


def test_explicit_target_profile_declares_no_marker_and_the_registry_refuses_one(monkeypatch):
    profile = get_profile(PROFILE_ID)
    assert EXPLICIT_TARGET_REQUIRED_PROFILE_IDS == frozenset({PROFILE_ID})
    assert CII_SPECIFICATION_IDS == {PROFILE_ID: SPECIFICATION}
    assert profile.detection_markers == () and profile.forbidden_markers == ()
    assert profile.required_marker_ids == () and profile.optional_marker_ids == ()
    assert profile.forbidden_marker_ids == () and profile.composite_marker_expression is None
    # Jamais de contexte de cible créé sans demande de l'appelant ; aucune politique UBL.
    assert PROFILE_ID not in INTERNAL_TARGET_CONTEXT_PROFILE_IDS
    assert PROFILE_ID not in UBL_VERSION_POLICY_PROFILE_IDS
    # Mutation : le même profil avec un marqueur de détection est refusé par le registre.
    marker = ProfileMarkerDefinition(
        marker_id="MK_SYNTH_CII", marker_type=MarkerType.OTHER, value=SPECIFICATION,
        match_mode=MarkerMatchMode.EXACT, source_id="SYNTH", source_version="1")
    mutated = dataclasses.replace(profile, detection_markers=(marker,), required_marker_ids=("MK_SYNTH_CII",))
    others = tuple(p for p in list_profiles() if p.profile_id != PROFILE_ID)
    with pytest.raises(ValueError) as error:
        registry._validate_profile_set(others + (mutated,))
    assert str(error.value) == "EXPLICIT_TARGET_PROFILE_MUST_NOT_DECLARE_MARKERS"
    registry._validate_profile_set(others + (profile,))


# ============================================================
# Schéma D16B : copie à l'octet, inventaire, fermeture d'imports
# ============================================================

XSD_IMPORTS = [
    "uncefact/data/standard/CrossIndustryInvoice_QualifiedDataType_100pD16B.xsd",
    "uncefact/data/standard/CrossIndustryInvoice_ReusableAggregateBusinessInformationEntity_100pD16B.xsd",
    "uncefact/data/standard/CrossIndustryInvoice_UnqualifiedDataType_100pD16B.xsd",
]
XSD_MAIN = "uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd"


def _xsd_manifest():
    """Manifeste suivi du dossier du schéma (lu par les tests seulement)."""
    with (PROJECT_ROOT / XSD_DIR / "MANIFEST_SHA256.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_xsd_folder_is_exactly_the_manifest_byte_for_byte():
    """Le dossier distribué entier est copié : 54 fichiers, ni plus ni moins,
    chacun à l'octet (empreinte et taille du manifeste)."""
    rows = _xsd_manifest()
    assert list(rows[0]) == ["chemin", "sha256", "octets", "role"]
    assert len(rows) == 54 and len({row["chemin"] for row in rows}) == 54
    roles = [row["role"] for row in rows]
    assert (roles.count("PRINCIPAL"), roles.count("IMPORT"), roles.count("DISTRIBUE_NON_IMPORTE")) == (1, 3, 50)
    by_role = {role: sorted(row["chemin"] for row in rows if row["role"] == role) for role in set(roles)}
    assert by_role["PRINCIPAL"] == [XSD_MAIN] and by_role["IMPORT"] == XSD_IMPORTS
    assert all(path.startswith(("uncefact/codelist/standard/", "uncefact/identifierlist/standard/"))
               for path in by_role["DISTRIBUE_NON_IMPORTE"])
    on_disk = sorted(p.relative_to(PROJECT_ROOT / XSD_DIR).as_posix() for p in (PROJECT_ROOT / XSD_DIR).rglob("*.xsd"))
    assert on_disk == sorted(row["chemin"] for row in rows)                    # aucun fichier en trop ni en moins
    for row in rows:
        data = (PROJECT_ROOT / XSD_DIR / row["chemin"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["sha256"], row["chemin"]
        assert len(data) == int(row["octets"]), row["chemin"]
    assert {row["chemin"]: row["sha256"] for row in rows}[XSD_MAIN] == XSD_SHA256
    assert sum(int(row["octets"]) for row in rows) == 454725
    # Le manifeste n'est lu par aucun code de production.
    for folder in ("pipeline", "profiles", "rules", "parsers", "models", "messages", "api"):
        for module in (PROJECT_ROOT / folder).rglob("*.py"):
            assert "MANIFEST_SHA256" not in module.read_text(encoding="utf-8").replace(
                "schemas/cii_d16b_scrdm_uncoupled/MANIFEST_SHA256.csv", ""), module.name
    assert "MANIFEST_SHA256" not in (PROJECT_ROOT / "a10_prototype.py").read_text(encoding="utf-8")


def test_runtime_inventory_holds_the_main_schema_and_its_three_imports_only():
    """Inventaire runtime : le schéma principal (activé) et ses trois imports,
    avec les empreintes du manifeste. Les cinquante autres fichiers du dossier
    ne sont pas inventoriés : ils ne sont jamais chargés, et chaque ligne de
    l'inventaire est hachée à chaque chargement."""
    inventory = load_resource_inventory()
    lines = {rid: d for rid, d in inventory.resources.items() if "CII_D16B" in rid or "CII_D16B" in d.logical_ref}
    # R19 — attendu actualisé (avant : 22 lignes au total) : la ligne PEPPOL_BIS_CREDITNOTE_SCHEMA de l'avoir Peppol
    # BIS s'ajoute (même fichier que l'avoir EN 16931) ; les quatre lignes CII sont inchangées.
    assert len(lines) == 4 and len(inventory.resources) == 23
    main = lines["CII_D16B_INVOICE_SCHEMA"]
    assert main.enabled is True and main.relative_path == XSD_PATH and main.sha256 == XSD_SHA256
    assert main.logical_ref == "CII_D16B_INVOICE_SCHEMA"
    assert main.version == "100.D16B" and "CEN_CII_D16B_SCRDM_UNCOUPLED_1.3.16" in main.source_ref
    assert [rid for rid, d in lines.items() if d.enabled] == ["CII_D16B_INVOICE_SCHEMA"]
    imports = {rid: d for rid, d in lines.items() if rid != "CII_D16B_INVOICE_SCHEMA"}
    assert all(d.logical_ref == "CII_D16B_INVOICE_SCHEMA_IMPORT_CLOSURE" and d.enabled is False
               for d in imports.values())
    assert sorted(d.relative_path for d in imports.values()) == [XSD_DIR + "/" + path for path in XSD_IMPORTS]
    manifest = {XSD_DIR + "/" + row["chemin"]: row for row in _xsd_manifest()}
    for descriptor in lines.values():
        row = manifest[descriptor.relative_path]
        assert descriptor.sha256 == row["sha256"], descriptor.relative_path
        assert row["role"] == ("PRINCIPAL" if descriptor.enabled else "IMPORT")
        assert descriptor.validate(PROJECT_ROOT).is_file()
    # Aucun fichier « distribué, non importé » n'est inventorié.
    inventoried = {d.relative_path for d in inventory.resources.values()}
    assert not any(XSD_DIR + "/" + row["chemin"] in inventoried
                   for row in _xsd_manifest() if row["role"] == "DISTRIBUE_NON_IMPORTE")
    assert not any("DISTRIBUTED_SET" in d.logical_ref for d in inventory.resources.values())


def test_xsd_folder_carries_its_licence_and_protects_its_bytes():
    other = sorted(p.relative_to(PROJECT_ROOT / XSD_DIR).as_posix()
                   for p in (PROJECT_ROOT / XSD_DIR).rglob("*") if p.is_file() and p.suffix != ".xsd")
    assert other == [".gitattributes", "LICENSE.txt", "MANIFEST_SHA256.csv"]
    assert _sha(PROJECT_ROOT / XSD_DIR / "LICENSE.txt") == LICENSE_SHA256
    assert b"EUROPEAN UNION PUBLIC LICENCE v. 1.2" in (PROJECT_ROOT / XSD_DIR / "LICENSE.txt").read_bytes()
    attributes = (PROJECT_ROOT / XSD_DIR / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "*.xsd -text" in attributes and "LICENSE.txt -text" in attributes
    # Ni schéma AIFE F1 BASE CII, ni schéma D22B, ni variante couplée dans le dépôt.
    names = [p.name for p in (PROJECT_ROOT / "schemas").rglob("*.xsd")]
    assert not any("D22B" in name or "F1BASE_Cross" in name for name in names)
    assert names.count(XSD_NAME) == 1


def test_schema_loads_from_four_local_files_only():
    schema = xmlschema.XMLSchema(str(PROJECT_ROOT / XSD_PATH))
    loaded = sorted(
        Path(s.url).name for group in schema.maps.namespaces.values() for s in group
        if s.url and "cii_d16b_scrdm_uncoupled" in s.url.replace("\\", "/"))
    assert loaded == [
        "CrossIndustryInvoice_100pD16B.xsd",
        "CrossIndustryInvoice_QualifiedDataType_100pD16B.xsd",
        "CrossIndustryInvoice_ReusableAggregateBusinessInformationEntity_100pD16B.xsd",
        "CrossIndustryInvoice_UnqualifiedDataType_100pD16B.xsd",
    ]
    assert schema.version == "100.D16B"
    assert schema.target_namespace == "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
    # Tout fichier réellement ouvert est inventorié au runtime : le principal et ses trois imports, rien d'autre.
    opened = sorted(
        Path(s.url.replace("file:///", "").replace("%20", " ")).resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        for group in schema.maps.namespaces.values() for s in group
        if s.url and "cii_d16b_scrdm_uncoupled" in s.url.replace("\\", "/"))
    inventoried = sorted(d.relative_path for d in load_resource_inventory().resources.values()
                         if d.relative_path.startswith(XSD_DIR + "/"))
    assert opened == inventoried == sorted([XSD_PATH] + [XSD_DIR + "/" + path for path in XSD_IMPORTS])
    # Aucun emplacement distant dans les 54 fichiers.
    for path in (PROJECT_ROOT / XSD_DIR).rglob("*.xsd"):
        for element in etree.parse(str(path)).iter("{http://www.w3.org/2001/XMLSchema}import",
                                                   "{http://www.w3.org/2001/XMLSchema}include"):
            location = element.get("schemaLocation") or ""
            assert "://" not in location and not location.startswith(("/", "\\")), (path.name, location)


def test_amount_elements_of_the_schema_are_exactly_the_elements_named_amount():
    """Hypothèse du modèle (collection `amounts`) : dans le schéma D16B, un
    élément est de type udt:AmountType si et seulement si son nom se termine
    par « Amount »."""
    schema = xmlschema.XMLSchema(str(PROJECT_ROOT / XSD_PATH))
    typed, named = set(), set()
    for definition in schema.maps.types.values():
        content = getattr(definition, "content", None)
        if content is None or not hasattr(content, "iter_elements"):
            continue
        for element in content.iter_elements():
            if not getattr(element, "name", None) or getattr(element, "type", None) is None:
                continue
            local = element.name.split("}")[-1]
            if element.type.name == "{%s}AmountType" % NS_UDT:
                typed.add((element.name.split("}")[0].lstrip("{"), local))
            if local.endswith("Amount"):
                named.add((element.name.split("}")[0].lstrip("{"), local))
    assert typed == named and len(typed) == 44
    assert {namespace for namespace, _local in typed} == {NS_RAM}
    summation = schema.maps.types["{%s}TradeSettlementHeaderMonetarySummationType" % NS_RAM]
    totals = [(e.name.split("}")[-1], e.min_occurs, e.max_occurs) for e in summation.content.iter_elements()]
    assert len(totals) == 19 and all(low == 0 and high is None for _name, low, high in totals)   # tous 0..n


# ============================================================
# Politique de spécification (fonction pure) et lecture du détecteur
# ============================================================

@pytest.mark.parametrize("parameter_ids, classification", [
    (((SPECIFICATION,),), CII_SPECIFICATION_CONFIRMED),
    ((), CII_SPECIFICATION_ABSENT),
    (((),), CII_SPECIFICATION_ABSENT),
    ((("",),), CII_SPECIFICATION_DIFFERENT),
    (((" " + SPECIFICATION,),), CII_SPECIFICATION_DIFFERENT),
    (((SPECIFICATION + " ",),), CII_SPECIFICATION_DIFFERENT),
    (((SPECIFICATION + "\n",),), CII_SPECIFICATION_DIFFERENT),
    (((SPECIFICATION.upper(),),), CII_SPECIFICATION_DIFFERENT),
    (((SPECIFICATION + "#compliant#urn:exemple.test:cius:1.0",),), CII_SPECIFICATION_DIFFERENT),
    ((("urn:ferd:CrossIndustryDocument:invoice:1p0:comfort",),), CII_SPECIFICATION_DIFFERENT),
    (((SPECIFICATION,), (SPECIFICATION,)), CII_SPECIFICATION_MULTIPLE),
    (((SPECIFICATION, SPECIFICATION),), CII_SPECIFICATION_MULTIPLE),
    (((SPECIFICATION,), ()), CII_SPECIFICATION_MULTIPLE),
    (((), (SPECIFICATION,)), CII_SPECIFICATION_MULTIPLE),
    ((("autre",), (SPECIFICATION,)), CII_SPECIFICATION_MULTIPLE),
])
def test_specification_policy_table(parameter_ids, classification):
    declaration = CiiSpecificationDeclaration(parameter_ids=parameter_ids)
    outcome = evaluate_cii_specification_policy(declaration, SPECIFICATION)
    assert outcome.classification == classification and outcome.declaration is declaration
    assert outcome.target_confirmed is (classification == CII_SPECIFICATION_CONFIRMED)


def test_specification_policy_rejects_invalid_arguments():
    with pytest.raises(ValueError):
        CiiSpecificationDeclaration(parameter_ids=[(SPECIFICATION,)])            # type: ignore[arg-type]
    with pytest.raises(ValueError):
        CiiSpecificationDeclaration(parameter_ids=((1,),))                       # type: ignore[arg-type]
    with pytest.raises(ValueError):
        evaluate_cii_specification_policy((SPECIFICATION,), SPECIFICATION)       # type: ignore[arg-type]
    with pytest.raises(ValueError):
        evaluate_cii_specification_policy(CiiSpecificationDeclaration(), "")
    with pytest.raises(ValueError):
        DocumentObservation(
            container_format=ContainerFormat.XML, syntax=SyntaxType.CII, syntax_version=SyntaxVersion.UNKNOWN,
            document_type=DocumentType.INVOICE, customization_id=None, profile_id_value=None,
            cii_specification_declaration=("x",))                               # type: ignore[arg-type]


@pytest.mark.parametrize("fixture", CII_ROOT_FIXTURES + ["__oracle__"])
def test_cii_detected_unknown_version(fixture):
    """La détection d'un document CII est celle d'avant R17 : syntaxe CII, type
    INVOICE, version UNKNOWN, aucun profil, aucune valeur de marqueur — quels
    que soient la spécification déclarée et le contenu. La déclaration de
    spécification est lue à part ; elle n'entre dans aucune DetectionResult."""
    path = ORACLE_CII if fixture == "__oracle__" else FIX / fixture
    detection = detect_document(path)
    assert detection == DetectionResult(
        container_format=ContainerFormat.XML, syntax=SyntaxType.CII, syntax_version=SyntaxVersion.UNKNOWN,
        document_type=DocumentType.INVOICE, customization_id=None, profile_id_value=None,
        resolved_profile_id=None, matched_markers=(), reason=DetectionReason.UNKNOWN_PROFILE)
    assert [f.name for f in dataclasses.fields(DetectionResult)] == [
        "container_format", "syntax", "syntax_version", "document_type", "customization_id",
        "profile_id_value", "resolved_profile_id", "matched_markers", "reason"]
    observation = inspect_document(path)
    assert isinstance(observation.cii_specification_declaration, CiiSpecificationDeclaration)
    assert observation.ubl_version_declaration is None and observation.customization_id is None
    # Lecture indépendante de la déclaration.
    root = etree.parse(str(path)).getroot()
    expected = tuple(
        tuple(str(identifier.xpath("string()")) for identifier in parameter.findall("{%s}ID" % NS_RAM))
        for context in root.findall("{urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100}"
                                    "ExchangedDocumentContext")
        for parameter in context.findall("{%s}GuidelineSpecifiedDocumentContextParameter" % NS_RAM))
    assert observation.cii_specification_declaration.parameter_ids == expected


def test_ubl_documents_carry_no_cii_declaration_and_their_detection_is_unchanged():
    for path, profile_id in ((UBL_INVOICE, "EN16931_CORE_UBL_INVOICE"),
                             (UBL_CREDIT_NOTE, "EN16931_CORE_UBL_CREDITNOTE"),
                             (PEPPOL_INVOICE, "PEPPOL_BIS_UBL_INVOICE")):
        observation = inspect_document(path)
        assert observation.cii_specification_declaration is None
        assert observation.ubl_version_declaration is not None
        assert detect_document(path).resolved_profile_id == profile_id


# ============================================================
# Sans cible : jamais de version identifiée ; profil de validation choisi seulement par compatibilité
# (Avenant A4 du 20/11/2026 — intitulé actualisé, avant : « Sans cible : jamais D16B, rien n'est exécuté »)
# ============================================================

@pytest.mark.parametrize("fixture", CII_ROOT_FIXTURES + ["__oracle__"])
def test_cii_version_requires_explicit_target(monkeypatch, tmp_path, fixture):
    """Nom de test de R17 conservé (clause C5 de l'avenant A4) ; sens précisé : AUCUNE VERSION n'est jamais
    détectée ni demandée sans cible (profil identifié nul, version UNKNOWN, aucune cible) ; sans cible, le
    profil de validation n'est choisi QUE par compatibilité structurelle (spécification exacte et unique, schéma
    D16B valide) ; un document propre à D22B ou de structure non compatible n'est jamais choisi.

    Avenant A4 du 20/11/2026 — attendus actualisés (avant : pour tout document, `trace.selected_profile_id is
    None`, `spies.nothing_was_executed()`, `spies.steps["resolve_schema"] == 1`, message UNKNOWN_PROFILE_MESSAGE
    et « D16B » absent du rapport écrit). Les attendus d'un document non compatible ou de spécification non
    exacte sont ceux d'avant, à ceci près : spécification exacte → le schéma D16B est exécuté une fois pour
    l'observation, sans rien publier, message NOT_COMPATIBLE_MESSAGE ; et le message porte la phrase C12."""
    path = ORACLE_CII if fixture == "__oracle__" else FIX / fixture
    row = next((r for r in CATALOGUE_ROWS if r["fixture"] == fixture), None)
    # Document de l'oracle V3 (hors catalogue) : spécification exacte, structure non compatible avec D16B.
    specification_exact = row is None or row["declaration_specification"] == CII_SPECIFICATION_CONFIRMED
    compatible = row is not None and "structure=PASSED" in row["resultat_cible_d16b"]
    spies = _Spies(monkeypatch)
    result = _run(path, tmp_path)
    trace, report = result.trace, result.report
    # Jamais de version détectée ni demandée, pour aucun document.
    assert trace.requested_target is None and trace.detected_profile_id is None
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN and trace.detection.resolved_profile_id is None
    if compatible:
        assert trace.selected_profile_id == PROFILE_ID and trace.profile.profile_id == PROFILE_ID
        assert trace.profile_source == validator.PROFILE_SOURCE_STRUCTURAL_COMPATIBILITY
        assert trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
        assert trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_COMPATIBLE
        assert trace.cii_specification_policy.classification == CII_SPECIFICATION_CONFIRMED
        assert spies.schemas == [XSD_NAME] and spies.steps["resolve_schema"] == 1      # une seule exécution
        assert report["profile_id"] == PROFILE_ID and report["format_detecte"] == "CII D16B"
        assert report["xsd_status"] == "PASSED" and report["syntax_version"] == "CII_D16B"
        mention = report["portee_validation"]["mention"]
        assert mention.startswith(CII_COMPATIBILITY_SENTENCE) and mention.endswith(CII_VERSION_SENTENCE)
        return
    assert trace.selected_profile_id is None and trace.profile is None
    assert trace.profile_source == validator.PROFILE_SOURCE_NONE and trace.cii_specification_policy is None
    assert trace.target_provenance is None
    assert sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert spies.steps["resolve_parser"] == 0 and spies.steps["resolve_rulesets"] == 0
    assert spies.steps["dispatch_rules"] == 0
    assert spies.schemas == ([XSD_NAME] if specification_exact else [])
    assert spies.steps["resolve_schema"] == (2 if specification_exact else 1)
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert report["processing_status"] == "UNKNOWN_PROFILE" and report["validation_level"] == "DETECTION_ONLY"
    assert report["profile_id"] is None and report["profil"] == "INCONNU" and report["syntax"] == "CII"
    assert report["syntax_version"] == "UNKNOWN" and report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None
    assert report["ruleset_used"] == [] and report["compliance_status"] == "NOT_EVALUATED"
    assert report["format_detecte"] == "CII D22B" and report["sources_validation"] == {}
    assert report["code_statut"] == 251 and _codes(report) == ["UNKNOWN_PROFILE"]
    assert "portee_validation" not in report
    if specification_exact:
        assert trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE
        assert report["erreurs"][0]["message"] == NOT_COMPATIBLE_MESSAGE
    else:
        assert trace.structural_compatibility is None                       # aucune observation, aucun schéma
        assert report["erreurs"][0]["message"] == UNKNOWN_CII_MESSAGE
        assert "D16B" not in json.dumps(_written(report), ensure_ascii=False)


# ============================================================
# Cible explicite : pipeline complet jusqu'à la lecture
# ============================================================

def test_cii_pipeline(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    # R18, lot 1 — attendu actualisé (avant : … "resolve_parser", "parse", "generate_report") : après la lecture,
    # les rulesets sont résolus et les règles exécutées.
    assert trace.executed_steps == [
        "check_file", "detect_document", "load_resource_inventory", "resolve_schema", "validate_xsd",
        "resolve_parser", "parse", "resolve_rulesets", "dispatch_rules", "generate_report"]
    assert spies.events == ["xsd", "parser:cii_invoice"] and spies.schemas == [XSD_NAME]
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 1, "ubl_invoice_en16931": 0}
    # Provenance : profil demandé, jamais détecté ; sélection confirmée par la spécification du document.
    assert trace.detected_profile_id is None and trace.detection.resolved_profile_id is None
    assert trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    assert trace.requested_target == PROFILE_ID and trace.selected_profile_id == PROFILE_ID
    assert trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert trace.target_provenance == TARGET_PROVENANCE_EXPLICIT_REQUIRED
    assert trace.internal_target_context is None
    assert trace.cii_specification_policy.classification == CII_SPECIFICATION_CONFIRMED
    assert trace.cii_specification_declaration.parameter_ids == ((SPECIFICATION,),)
    assert trace.schema_resolution.schema_ref == "CII_D16B_INVOICE_SCHEMA"
    assert trace.schema_resolution.xsd_path == XSD_PATH
    assert trace.schema_resolution.syntax_version is SyntaxVersion.CII_D16B
    assert trace.xsd_status is XsdStatus.PASSED and trace.xsd_used == XSD_NAME
    assert trace.parser_used == PARSER_ID_CII_INVOICE and trace.model_type == "CiiInvoice"
    assert trace.processing_status is ProcessingStatus.COMPLETED
    # R18, lot 1 — attendus actualisés (avant : NOT_EVALUATED ; PARSED ; aucune résolution de ruleset ni résultat
    # de règle ; arrêt « MAX_VALIDATION_LEVEL_REACHED ») : la conformité est évaluée sur les règles exécutées.
    assert trace.compliance_status is ComplianceStatus.COMPLIANT
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES
    assert trace.ruleset_resolution.executable_rulesets == (CII_RULESET,) and trace.technical_failure is None
    assert trace.rule_result.executed_rulesets == (CII_RULESET,)
    assert trace.rule_result.executed_implementation_ids == CII_IMPLEMENTATION_IDS and trace.rule_result.errors == ()
    assert trace.stop_reason is None
    # R18, lot 1 — attendus actualisés (avant : statut « REJETEE », code 251, une erreur ; sources_validation
    # {"xsd": …} ; plafond et niveau « PARSED » ; ruleset_used [] ; conformité « NOT_EVALUATED ») ; la clé
    # additive « portee_validation » publie la portée partielle.
    expected = {
        "facture_id": "FA-CII-2026-0017", "document_type": "Invoice", "format_detecte": "CII D16B",
        "xsd_used": XSD_NAME, "profil": PROFILE_ID, "statut": "ACCEPTEE", "code_statut": 250, "nb_erreurs": 0,
        "score_anomalie": None, "interpretation_anomalie": None,
        "sources_validation": {"xsd": XSD_NAME, "regles_metier": "Rulesets exécutés : EN16931_CORE_CII_INVOICE"},
        "container_format": "XML", "syntax": "CII", "syntax_version": "CII_D16B", "profile_id": PROFILE_ID,
        "profile_status": "PARTIALLY_SUPPORTED", "max_validation_level": "SEMANTIC_RULES",
        "validation_level": "SEMANTIC_RULES", "xsd_status": "PASSED", "ruleset_used": [CII_RULESET],
        "processing_status": "COMPLETED", "compliance_status": "COMPLIANT",
    }
    assert {key: report[key] for key in expected} == expected
    assert set(report) == set(expected) | {"date_validation", "erreurs", "_filepath", "portee_validation"}
    # R18, lot 1 — attendu actualisé (avant : un message « MAX_VALIDATION_LEVEL_REACHED ») : aucune violation.
    assert report["erreurs"] == []
    assert report["portee_validation"]["couverture"] == "PARTIELLE"
    assert report["portee_validation"]["referentiel"] == "EN 16931 (CII D16B)"
    # R18, lot 2 — attendu actualisé (avant : 7 règles appelées) : 16, avec les neuf gardes de cardinalité.
    # R18, lot 3 — attendu actualisé (avant : 16 règles appelées) : 25, avec les dix-huit gardes de cardinalité.
    # R18, lot 4 — attendu actualisé (avant : 25 règles appelées) : 35, avec les dix règles de totaux.
    # R18, lot 5 — attendu actualisé (avant : 35 règles appelées) : 45, avec les dix règles du lot 5.
    # R18, lot 6 — attendu actualisé (avant : 45 règles appelées) : 55, avec les dix règles du lot 6.
    # R18, lot 7 — attendu actualisé (avant : 55 règles appelées) : 65, avec les dix règles du lot 7.
    # R18, lot 8 — attendu actualisé (avant : 65 règles appelées) : 74, avec les neuf règles du lot 8.
    assert report["portee_validation"]["regles_appelees"] == 74 and report["portee_validation"]["violations"] == 0
    # Avenant A4 du 20/11/2026 (clause C12) — attendu ajouté : sous cible explicite aussi, la mention de portée
    # dit que la version du document n'est pas établie (avant : mention sans cette phrase) ; elle ne dit pas que
    # le profil a été choisi par compatibilité (il a été demandé).
    assert report["portee_validation"]["mention"].endswith(" " + CII_VERSION_SENTENCE)
    assert CII_COMPATIBILITY_SENTENCE not in report["portee_validation"]["mention"]
    # Le JSON écrit est le rapport en mémoire (hors chemin du fichier, jamais écrit).
    written = _written(report)
    assert written == {key: value for key, value in report.items() if key != "_filepath"}
    assert "_filepath" not in written and "D22B" not in json.dumps(written, ensure_ascii=False)


def _registry_capped_at_parsed():
    """Registre des profils dans lequel le profil CII est plafonné à PARSED : l'état du support technique
    livré à R17, rejoué par injection (le registre réel, lui, porte le plafond SEMANTIC_RULES depuis R18)."""
    profiles = {p.profile_id: p for p in list_profiles()}
    profiles[PROFILE_ID] = dataclasses.replace(profiles[PROFILE_ID], max_validation_level=ValidationLevel.PARSED)
    return profiles


@pytest.mark.parametrize("fixture", READ_FIXTURES)
def test_support_without_rules(monkeypatch, tmp_path, fixture):
    """Document lu, profil plafonné à PARSED : aucune résolution de ruleset, aucun dispatch, aucune règle
    appelée ; conformité non évaluée, aucun ruleset publié.

    R18, lot 1 — attendu actualisé (avant : ce support sans règle était celui du registre réel, plafonné à
    PARSED). Le registre réel exécute désormais un premier lot de règles ; le support technique sans règle est
    contrôlé ici à l'identique, avec le profil plafonné à PARSED par injection, puis le même document est
    passé au registre réel : il atteint les règles."""
    spies = _Spies(monkeypatch)
    result = _run(FIX / fixture, tmp_path / "plafond_parsed", service_context=TARGET,
                  registry=_registry_capped_at_parsed())
    trace, report = result.trace, result.report
    assert trace.validation_level is ValidationLevel.PARSED and trace.xsd_status is XsdStatus.PASSED
    assert spies.steps["resolve_rulesets"] == 0 and spies.steps["dispatch_rules"] == 0
    assert spies.rules_called() == set() and trace.ruleset_used == ()
    assert spies.events == ["xsd", "parser:cii_invoice"]
    assert report["ruleset_used"] == [] and report["compliance_status"] == "NOT_EVALUATED"
    assert report["code_statut"] == 251 and report["statut"] == "REJETEE"       # jamais « acceptée » sans règles
    # R18, lot 1 — attendu actualisé (avant : « portee_validation » absente du rapport) : le profil publie sa
    # portée partielle ; sans règle exécutée, elle dit qu'aucune règle n'a été évaluée.
    assert report["sources_validation"] == {"xsd": XSD_NAME}
    assert report["portee_validation"]["regles_appelees"] == 0 and report["portee_validation"]["regles_evaluees"] == 0
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : la mention s'arrêtait à « … n'a pas été établie. ») :
    # la phrase de la clause C12 suit, sous cible explicite.
    assert report["portee_validation"]["mention"] == (
        "Aucune règle métier n'a été évaluée pour ce document. La conformité à EN 16931 (CII D16B) n'a pas été "
        "établie. " + CII_VERSION_SENTENCE)
    assert _codes(report) == ["MAX_VALIDATION_LEVEL_REACHED"]
    assert report["erreurs"][0]["message"] == PARSED_MESSAGE
    assert report["erreurs"][0]["recommandation"] == PARSED_RECOMMENDATION
    assert report["profile_status"] == "PARTIALLY_SUPPORTED" and report["max_validation_level"] == "PARSED"
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}
    # Registre réel : le même document atteint les règles, celles de la facture CII et elles seules.
    real = _run(FIX / fixture, tmp_path / "registre_reel", service_context=TARGET)
    assert real.trace.validation_level is ValidationLevel.SEMANTIC_RULES and real.trace.ruleset_used == (CII_RULESET,)
    assert real.report["max_validation_level"] == "SEMANTIC_RULES" and real.report["ruleset_used"] == [CII_RULESET]
    assert real.report["compliance_status"] in ("COMPLIANT", "NON_COMPLIANT")
    assert "MAX_VALIDATION_LEVEL_REACHED" not in _codes(real.report)
    assert spies.rules_called() == set(CII_IMPLEMENTATION_IDS)
    assert spies.steps["resolve_rulesets"] == 1 and spies.steps["dispatch_rules"] == 1


@pytest.mark.parametrize("fixture", STRUCTURE_FIXTURES + ["__oracle__"])
def test_cii_xsd_before_parser(monkeypatch, tmp_path, fixture):
    """Structure D16B invalide : arrêt immédiat, le parser n'est jamais appelé."""
    path = ORACLE_CII if fixture == "__oracle__" else FIX / fixture
    spies = _Spies(monkeypatch)
    result = _run(path, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert spies.events == ["xsd"] and spies.schemas == [XSD_NAME]
    assert sum(spies.parsers.values()) == 0 and spies.steps["resolve_parser"] == 0
    assert spies.steps["resolve_rulesets"] == 0 and spies.rules_called() == set()
    assert trace.executed_steps[-2:] == ["validate_xsd", "generate_report"]
    assert trace.xsd_status is XsdStatus.FAILED and trace.validation_level is ValidationLevel.XSD_ONLY
    assert trace.parser_resolution is None and trace.parser_used is None and trace.model_type is None
    assert trace.selected_profile_id == PROFILE_ID
    assert report["processing_status"] == "COMPLETED" and report["compliance_status"] == "NON_COMPLIANT"
    assert report["xsd_used"] == XSD_NAME and report["sources_validation"] == {"xsd": XSD_NAME}
    assert report["format_detecte"] == "CII D16B" and report["syntax_version"] == "CII_D16B"
    assert report["document_type"] == "Invoice" and report["ruleset_used"] == []
    assert set(_codes(report)) == {"IRR_SYNTAX"} and report["nb_erreurs"] >= 1
    for error in report["erreurs"]:
        assert error["niveau"] == "SYNTAXIQUE XSD" and error["chemin"].startswith(HEADER)
        text = error["message"] + " " + error["recommandation"]
        assert "AIFE" not in text and "F1BASE" not in text and "UBL" not in text and "D22B" not in text
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


@pytest.mark.parametrize("fixture", CII_ROOT_FIXTURES)
def test_ubl_rules_not_cii(monkeypatch, tmp_path, fixture):
    """Sur un document CII, quel que soit le parcours (sans cible, cible D16B,
    service historique, cible d'un profil UBL activé) : aucun parser UBL, aucune
    règle UBL ni AIFE, aucun schéma UBL."""
    spies = _Spies(monkeypatch)
    contexts = [None, TARGET, LEGACY_AIFE_BASE_INVOICE_SERVICE] + [
        ValidationTargetContext(profile_id=pid)
        for pid in ("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE")]
    # Avenant A4 du 20/11/2026 — attendus actualisés (avant : seul le parcours « cible D16B » pouvait faire
    # contrôler le document et exécuter le ruleset CII ; `if context is not TARGET` pour la branche « rien
    # d'exécuté » ; `assert not any(count > 1 …)` ; résolution des rulesets et dispatch : `== read`). Un document
    # lu est désormais contrôlé de la même façon sans cible (profil choisi par compatibilité structurelle) :
    # deux parcours (sans cible, cible D16B) exécutent le ruleset CII, et lui seul, une fois chacun.
    read = int(fixture in READ_FIXTURES)
    for index, context in enumerate(contexts):
        result = _run(FIX / fixture, tmp_path / str(index), service_context=context)
        if context is not TARGET and context is not None:
            assert result.trace.ruleset_used == () and result.report["ruleset_used"] == []
            assert result.trace.selected_profile_id is None and result.report["xsd_used"] is None
        else:
            # R18, lot 1 — attendu actualisé (avant : ruleset_used vide pour tout parcours) : sous la cible D16B,
            # un document lu exécute le ruleset de la facture CII, et lui seul.
            assert result.report["ruleset_used"] == ([CII_RULESET] if read else [])
            assert result.trace.ruleset_used == ((CII_RULESET,) if read else ())
            if context is None and not read:
                assert result.trace.selected_profile_id is None and result.report["xsd_used"] is None
    # R18, lot 1 — attendu actualisé (avant : aucune règle appelée, aucune résolution de ruleset, aucun
    # dispatch) : les seules règles appelées sont celles de la facture CII, pour un document lu.
    assert spies.rules_called() == (set(CII_IMPLEMENTATION_IDS) if read else set())
    assert all(count in (0, 2 * read) for count in spies.rules.values())
    assert spies.steps["resolve_rulesets"] == 2 * read and spies.steps["dispatch_rules"] == 2 * read
    assert spies.parsers["ubl_invoice"] == 0 and spies.parsers["ubl_creditnote"] == 0
    assert spies.parsers["ubl_invoice_en16931"] == 0
    assert set(spies.schemas) <= {XSD_NAME}


# ============================================================
# Bordure de version D22B
# ============================================================

def test_cii_d22b_structure_not_assumed_d16b(monkeypatch, tmp_path):
    """Le namespace CII est commun à D16B et D22B et la structure seule ne
    prouve pas la version. Deux documents synthétiques valides en D22B (constat
    hors dépôt, catalogue) : l'un est aussi valide en D16B, l'autre porte un
    élément absent du schéma D16B. Avec la cible D16B : le premier est contrôlé
    comme D16B parce que D16B est demandé (jamais parce qu'il serait prouvé) ; le
    second est refusé par la structure D16B, sans aucun repli vers D22B.

    Nom de test de R17 conservé (clause C5 de l'avenant A4) ; sens précisé : un
    document propre à D22B (non compatible avec le schéma D16B) n'est JAMAIS
    choisi. Avenant A4 du 20/11/2026 — attendu actualisé (avant : « Sans cible :
    rien n'est sélectionné, pour l'un comme pour l'autre ») : sans cible, le
    document valide dans les deux versions est contrôlé selon le profil de
    validation CII D16B choisi par compatibilité structurelle, version non
    établie ; le document propre à D22B n'est jamais choisi."""
    both, d22b_only = SYN / "cii_bordure_d22b_valide_aussi_d16b.xml", SYN / "cii_bordure_d22b_element_propre_a_d22b.xml"
    reference = etree.parse(str(SYN / REFERENCE)).getroot()
    for path in (both, d22b_only):
        root = etree.parse(str(path)).getroot()
        assert root.tag == reference.tag and root.nsmap == reference.nsmap          # même namespace, même racine
        assert detect_document(path) == detect_document(SYN / REFERENCE)
        spies = _Spies(monkeypatch)
        without = _run(path, tmp_path / (path.stem + "_sans"))
        # La version n'est jamais détectée, pour l'un comme pour l'autre.
        assert without.trace.detection.syntax_version is SyntaxVersion.UNKNOWN
        assert without.trace.detected_profile_id is None and without.trace.requested_target is None
        if path is both:
            # Avenant A4 du 20/11/2026 — attendus actualisés (avant : `selected_profile_id is None`,
            # `spies.nothing_was_executed()`, syntax_version « UNKNOWN », profile_id None, format « CII D22B »).
            # Le document déclare la spécification EN 16931 et sa structure est compatible avec le schéma D16B :
            # il est contrôlé selon ce format. Ni la trace ni le rapport ne disent qu'il « est » D16B : la
            # compatibilité est une observation distincte, la provenance est celle d'un choix par compatibilité,
            # et le rapport dit que la version n'est pas établie.
            assert without.trace.selected_profile_id == PROFILE_ID
            assert without.trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
            assert without.trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_COMPATIBLE
            assert without.report["syntax_version"] == "CII_D16B"           # format de validation appliqué (C12)
            assert without.report["format_detecte"] == "CII D16B" and spies.schemas == [XSD_NAME]
            assert without.report["portee_validation"]["mention"].endswith(CII_VERSION_SENTENCE)
        else:
            # Élément propre à D22B : jamais choisi. Avenant A4 du 20/11/2026 — attendu actualisé (avant :
            # `spies.nothing_was_executed()`) : le schéma D16B est exécuté une fois pour l'observation (issue
            # NON_COMPATIBLE, rien de publié) ; ni parser, ni règle, ni autre schéma.
            assert without.trace.selected_profile_id is None
            assert without.trace.structural_compatibility.outcome == STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE
            assert without.report["erreurs"][0]["message"] == NOT_COMPATIBLE_MESSAGE
            assert spies.schemas == [XSD_NAME] and sum(spies.parsers.values()) == 0
            assert spies.rules_called() == set()
            assert without.report["syntax_version"] == "UNKNOWN" and without.report["profile_id"] is None
            assert without.report["format_detecte"] == "CII D22B"                   # libellé historique, pas une preuve
            assert without.report["xsd_status"] == "NOT_RUN" and without.report["xsd_used"] is None
        monkeypatch.undo()
    selected = _run(both, tmp_path / "cible_1", service_context=TARGET)
    # R18, lot 1 — attendu actualisé (avant : validation_level « PARSED ») : le document lu atteint les règles.
    assert selected.trace.selected_profile_id == PROFILE_ID
    assert selected.report["validation_level"] == "SEMANTIC_RULES"
    assert selected.report["syntax_version"] == "CII_D16B"
    assert selected.trace.detection.syntax_version is SyntaxVersion.UNKNOWN           # jamais « détectée »
    assert selected.trace.target_provenance == TARGET_PROVENANCE_EXPLICIT_REQUIRED
    spies = _Spies(monkeypatch)
    refused = _run(d22b_only, tmp_path / "cible_2", service_context=TARGET)
    assert refused.report["xsd_status"] == "FAILED" and refused.report["validation_level"] == "XSD_ONLY"
    assert spies.schemas == [XSD_NAME] and sum(spies.parsers.values()) == 0          # un seul schéma, aucun repli
    assert refused.report["erreurs"][0]["message"] == (
        "La balise IndustryAssignedID n’est pas attendue à cet emplacement. Chemin : " + LINE
        + "/ram:SpecifiedTradeProduct.")
    assert refused.report["erreurs"][0]["recommandation"] == (
        "Déplacer ou supprimer la balise indiquée selon la structure attendue par le schéma CII D16B.")
    # Aucun profil ni parser D22B n'existe : la version D22B n'a aucune route.
    assert resolve_parser(syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D22B,
                          document_type=DocumentType.INVOICE).supported is False
    assert not any(p.syntax_version is SyntaxVersion.CII_D22B for p in list_profiles())


# ============================================================
# Cible non confirmée par le document : refus contrôlé, texte exact
# ============================================================

REFUSALS = {
    "synthetique/cii_marqueur_absent.xml": "le document n'indique pas la spécification qu'il applique",
    "synthetique/cii_marqueur_identifiant_absent.xml": "le document n'indique pas la spécification qu'il applique",
    "synthetique/cii_marqueur_autre_parametre.xml": "le document n'indique pas la spécification qu'il applique",
    "synthetique/cii_marqueur_vide.xml": "la spécification indiquée dans le document est vide",
    "synthetique/cii_marqueur_espaces_de_bord.xml": (
        "le document indique une autre spécification que celle de ce profil "
        "(valeur lue : «  urn:cen.eu:en16931:2017  »)"),
    "synthetique/cii_marqueur_casse_differente.xml": (
        "le document indique une autre spécification que celle de ce profil "
        "(valeur lue : « URN:CEN.EU:EN16931:2017 »)"),
    "synthetique/cii_marqueur_suffixe_cius.xml": (
        "le document indique une autre spécification que celle de ce profil "
        "(valeur lue : « urn:cen.eu:en16931:2017#compliant#urn:exemple.test:cius:1.0 »)"),
    "synthetique/cii_marqueur_autre_specification.xml": (
        "le document indique une autre spécification que celle de ce profil "
        "(valeur lue : « urn:exemple.test:specification:autre:1.0 »)"),
    "synthetique/cii_marqueur_parametre_en_double.xml": (
        "le document indique plusieurs fois la spécification qu'il applique "
        "(valeurs lues : « urn:cen.eu:en16931:2017 » ; « urn:cen.eu:en16931:2017 »)"),
    "synthetique/cii_marqueur_identifiant_en_double.xml": (
        "le document indique plusieurs fois la spécification qu'il applique "
        "(valeurs lues : « urn:cen.eu:en16931:2017 » ; « urn:cen.eu:en16931:2017 »)"),
    "officiel_cen/CII_business_example_02.xml": (
        "le document indique une autre spécification que celle de ce profil "
        "(valeur lue : « urn:ferd:CrossIndustryDocument:invoice:1p0:comfort »)"),
    "mutations_referentiel/NEG_BR-01.xml": "le document n'indique pas la spécification qu'il applique",
    "mutations_referentiel/NEG_CII-SR-009.xml": (
        "le document indique plusieurs fois la spécification qu'il applique (valeurs lues : "
        "« urn:ferd:CrossIndustryDocument:invoice:1p0:comfort » ; "
        "« urn:ferd:CrossIndustryDocument:invoice:1p0:comfort »)"),
}


def test_refusal_table_covers_the_refused_fixtures():
    assert set(REFUSALS) <= set(REFUSED_FIXTURES) and len(REFUSED_FIXTURES) == 20
    families = {row["fixture"]: row["declaration_specification"] for row in CATALOGUE_ROWS}
    assert {families[name] for name in REFUSED_FIXTURES} == {"ABSENT", "DIFFERENT", "MULTIPLE"}


@pytest.mark.parametrize("fixture", REFUSED_FIXTURES)
def test_target_not_confirmed_by_the_document_is_refused_before_any_control(monkeypatch, tmp_path, fixture):
    spies = _Spies(monkeypatch)
    result = _run(FIX / fixture, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert spies.nothing_was_executed() and spies.steps["resolve_schema"] == 0      # refus avant R6 et avant tout XSD
    assert trace.selected_profile_id is None and trace.requested_target == PROFILE_ID
    assert trace.detected_profile_id is None and trace.target_provenance is None
    assert trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
    assert trace.cii_specification_policy.target_confirmed is False
    assert trace.schema_resolution.supported is False and trace.schema_resolution.xsd_path is None
    assert trace.schema_resolution.reason is ResolutionReason.UNKNOWN_PROFILE
    assert trace.stop_reason == "UNKNOWN_PROFILE"
    # Précédent R13 / INC-1 : mêmes statut et code ; le profil publié est le profil demandé, non appliqué.
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["profil"] == "UNSUPPORTED"
    assert report["profile_id"] == PROFILE_ID and report["validation_level"] == "DETECTION_ONLY"
    assert report["syntax_version"] == "UNKNOWN" and report["xsd_status"] == "NOT_RUN"
    assert report["xsd_used"] is None and report["sources_validation"] == {} and report["ruleset_used"] == []
    assert report["compliance_status"] == "NOT_EVALUATED" and report["code_statut"] == 251
    assert report["facture_id"] == "INCONNU" and report["document_type"] == "INCONNU"
    assert report["format_detecte"] == "CII"                 # ni « CII D22B », ni version affirmée
    assert _codes(report) == ["UNKNOWN_PROFILE"]
    message = report["erreurs"][0]["message"]
    assert message.startswith(REFUSAL_HEAD) and message.endswith(REFUSAL_TAIL)
    if fixture in REFUSALS:
        assert message == REFUSAL_HEAD + REFUSALS[fixture] + REFUSAL_TAIL
    assert report["erreurs"][0]["recommandation"] == REFUSAL_RECOMMENDATION
    assert "CII_D16B" not in message and "ram:" not in message
    assert "D22B" not in json.dumps(_written(report), ensure_ascii=False)
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


def test_structure_mutations_of_the_referential_are_invalid_at_the_schema_but_never_reach_it(monkeypatch, tmp_path):
    """Quatre mutations du référentiel sont invalides au schéma D16B ; leur base
    porte la spécification FERD : sous la cible D16B elles sont refusées avant
    tout contrôle de structure (la spécification passe avant le schéma)."""
    schema = xmlschema.XMLSchema(str(PROJECT_ROOT / XSD_PATH))
    spies = _Spies(monkeypatch)
    for name in ("NEG_BR-02.xml", "NEG_BR-03.xml", "NEG_BR-26.xml", "NEG_CII-SR-014.xml", "NEG_CII-SR-010.xml"):
        assert not schema.is_valid(str(MUTATIONS / name)), name
        result = _run(MUTATIONS / name, tmp_path / name, service_context=TARGET)
        assert result.report["xsd_status"] == "NOT_RUN" and _codes(result.report) == ["UNKNOWN_PROFILE"]
    assert spies.schemas == []
    for name in ("NEG_BR-01.xml", "NEG_CII-SR-009.xml"):
        assert schema.is_valid(str(MUTATIONS / name)), name


# ============================================================
# Messages de structure : texte exact
# ============================================================

ORDER = "La structure du document ne respecte pas l’ordre attendu par le schéma CII D16B."
GENERIC_RECOMMENDATION = "Vérifier la structure de la section concernée selon le schéma CII D16B (UN/CEFACT)."
STRUCTURE_MESSAGES = {
    "cii_structure_element_obligatoire_absent.xml": [(
        HEADER + "/rsm:ExchangedDocument",
        "Une balise obligatoire est absente ou mal positionnée. Balise attendue : IssueDateTime. Chemin : "
        + HEADER + "/rsm:ExchangedDocument.",
        "Ajouter ou repositionner IssueDateTime à l’emplacement attendu dans la structure XML.")],
    "cii_structure_bloc_livraison_absent.xml": [(
        HEADER + "/rsm:SupplyChainTradeTransaction",
        ORDER + " Balise attendue : ApplicableHeaderTradeDelivery. Balise trouvée : ApplicableHeaderTradeSettlement."
        " Chemin : " + HEADER + "/rsm:SupplyChainTradeTransaction.",
        "Ajouter ou repositionner ApplicableHeaderTradeDelivery à l'emplacement attendu avant "
        "ApplicableHeaderTradeSettlement.")],
    "cii_structure_ordre_incorrect.xml": [(
        HEADER + "/rsm:ExchangedDocument",
        ORDER + " Balise attendue : ID. Balise trouvée : TypeCode. Chemin : " + HEADER + "/rsm:ExchangedDocument.",
        "Ajouter ou repositionner ID à l'emplacement attendu avant TypeCode.")],
    "cii_structure_numero_absent.xml": [(
        HEADER + "/rsm:ExchangedDocument",
        ORDER + " Balise attendue : ID. Balise trouvée : TypeCode. Chemin : " + HEADER + "/rsm:ExchangedDocument.",
        "Ajouter ou repositionner ID à l'emplacement attendu avant TypeCode.")],
    "cii_structure_element_inconnu.xml": [(
        HEADER + "/rsm:ExchangedDocument",
        ORDER + " Balise attendue : IssueDateTime. Balise trouvée : ElementInconnu. Chemin : "
        + HEADER + "/rsm:ExchangedDocument.",
        "Ajouter ou repositionner IssueDateTime à l'emplacement attendu avant ElementInconnu.")],
    "cii_structure_type_en_double.xml": [(
        HEADER + "/rsm:ExchangedDocument",
        ORDER + " Balise attendue : IssueDateTime. Balise trouvée : TypeCode. Chemin : "
        + HEADER + "/rsm:ExchangedDocument.",
        "Ajouter ou repositionner IssueDateTime à l'emplacement attendu avant TypeCode.")],
    "cii_structure_montant_non_numerique.xml": [(
        LINE + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
        ORDER + " Chemin : " + LINE
        + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount.",
        GENERIC_RECOMMENDATION)],
    "cii_structure_attribut_inconnu.xml": [(
        LINE + "/ram:SpecifiedLineTradeDelivery/ram:BilledQuantity",
        ORDER + " Chemin : " + LINE + "/ram:SpecifiedLineTradeDelivery/ram:BilledQuantity.",
        GENERIC_RECOMMENDATION)],
    "cii_structure_erreurs_multiples.xml": [
        (HEADER + "/rsm:ExchangedDocument",
         ORDER + " Balise attendue : IssueDateTime. Balise trouvée : ElementInconnu. Chemin : "
         + HEADER + "/rsm:ExchangedDocument.",
         "Ajouter ou repositionner IssueDateTime à l'emplacement attendu avant ElementInconnu."),
        (LINE + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
         ORDER + " Chemin : " + LINE
         + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount.",
         GENERIC_RECOMMENDATION),
        (SUMMATION + "/ram:GrandTotalAmount",
         ORDER + " Chemin : " + SUMMATION + "/ram:GrandTotalAmount.", GENERIC_RECOMMENDATION),
        (HEADER + "/rsm:SupplyChainTradeTransaction",
         ORDER + " Balise attendue : ApplicableHeaderTradeDelivery. Balise trouvée : ApplicableHeaderTradeSettlement."
         " Chemin : " + HEADER + "/rsm:SupplyChainTradeTransaction.",
         "Ajouter ou repositionner ApplicableHeaderTradeDelivery à l'emplacement attendu avant "
         "ApplicableHeaderTradeSettlement."),
    ],
}


@pytest.mark.parametrize("fixture", sorted(STRUCTURE_MESSAGES))
def test_structure_messages_are_the_exact_french_texts(tmp_path, fixture):
    report = _run(SYN / fixture, tmp_path, service_context=TARGET).report
    published = [(e["chemin"], e["message"], e["recommandation"]) for e in report["erreurs"]]
    assert published == STRUCTURE_MESSAGES[fixture]
    assert all(e["code"] == "IRR_SYNTAX" and e["occurrences"] == 1 for e in report["erreurs"])
    # Le numéro de facture est lu pour identifier le document, s'il est unique ; sinon il reste inconnu.
    expected_id = "INCONNU" if fixture == "cii_structure_numero_absent.xml" else "FA-CII-2026-0017"
    assert report["facture_id"] == expected_id


def test_structure_error_on_the_oracle_document_under_the_d16b_target(tmp_path):
    report = _run(ORACLE_CII, tmp_path, service_context=TARGET).report
    assert report["facture_id"] == "FAC-CII-001" and report["xsd_status"] == "FAILED"
    assert [(e["chemin"], e["message"], e["recommandation"]) for e in report["erreurs"]] == \
        STRUCTURE_MESSAGES["cii_structure_bloc_livraison_absent.xml"]


# ============================================================
# Cibles croisées
# ============================================================

@pytest.mark.parametrize("path, detected", [
    (UBL_INVOICE, "EN16931_CORE_UBL_INVOICE"),
    (PEPPOL_INVOICE, "PEPPOL_BIS_UBL_INVOICE"),
    (UBL_CREDIT_NOTE, "EN16931_CORE_UBL_CREDITNOTE"),
    (PROJECT_ROOT / "tests" / "fixtures" / "invoice_ubl_sans_profil.xml", None),
    (PROJECT_ROOT / "tests" / "fixtures" / "unknown_format.xml", None),
], ids=["facture_en16931", "facture_peppol", "avoir_en16931", "facture_sans_profil", "racine_inconnue"])
def test_d16b_target_never_activates_d16b_on_another_document(monkeypatch, tmp_path, path, detected):
    spies = _Spies(monkeypatch)
    result = _run(path, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert spies.nothing_was_executed() and trace.selected_profile_id is None
    assert trace.detected_profile_id == detected and trace.requested_target == PROFILE_ID
    assert trace.cii_specification_policy is None                     # pas un document CII : R6 refuse
    assert trace.schema_resolution.supported is False
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(report) == ["UNSUPPORTED_PROFILE"]
    assert report["profile_id"] == PROFILE_ID and report["profil"] == "UNSUPPORTED"
    assert report["xsd_status"] == "NOT_RUN" and report["ruleset_used"] == []
    assert report["format_detecte"] in ("UBL 2.1", "UNKNOWN")         # jamais un libellé CII
    assert report["erreurs"][0]["message"].startswith(REFUSAL_HEAD)
    # La cible D16B n'active pas non plus le profil que le document déclare.
    assert sum(spies.parsers.values()) == 0


@pytest.mark.parametrize("target", [
    "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE", "AIFE_BASE_UBL_INVOICE",
    "FACTURX_CII", "AIFE_FULL_UBL_INVOICE", "OASIS_UBL_INVOICE", "UBL_GENERIC_INVOICE",
])
def test_target_of_another_profile_never_activates_d16b(monkeypatch, tmp_path, target):
    spies = _Spies(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path, service_context=ValidationTargetContext(profile_id=target))
    trace, report = result.trace, result.report
    assert spies.nothing_was_executed() and trace.selected_profile_id is None
    assert trace.cii_specification_policy is None and trace.target_provenance is None
    assert report["profile_id"] != PROFILE_ID and report["xsd_used"] is None and report["ruleset_used"] == []
    assert report["format_detecte"] == "CII D22B"                     # parcours sans cible D16B : libellé inchangé
    assert report["validation_level"] == "DETECTION_ONLY" and report["compliance_status"] == "NOT_EVALUATED"
    if target in ("AIFE_BASE_UBL_INVOICE", "FACTURX_CII", "AIFE_FULL_UBL_INVOICE", "OASIS_UBL_INVOICE",
                  "UBL_GENERIC_INVOICE"):
        # Cible sans marqueur requis : gate historique de format, message historique.
        assert _codes(report) == ["IRR_TYPE"] and report["erreurs"][0]["message"] == LEGACY_CII_MESSAGE
        assert report["processing_status"] == "UNKNOWN_PROFILE" and report["profile_id"] is None
    else:
        assert _codes(report) == ["UNSUPPORTED_PROFILE"] and report["processing_status"] == "UNSUPPORTED_PROFILE"


def test_invalid_target_contexts_are_usage_errors(tmp_path):
    with pytest.raises(ValueError):
        _run(SYN / REFERENCE, tmp_path, service_context="CII_D16B_INVOICE")
    with pytest.raises(ValueError) as error:
        _run(SYN / REFERENCE, tmp_path, service_context=ValidationTargetContext(profile_id="CII_D22B_INVOICE"))
    assert str(error.value) == "SERVICE_CONTEXT_PROFILE_UNKNOWN"
    with pytest.raises(ValueError):
        _run(SYN / REFERENCE, tmp_path, service_context=ValidationTargetContext(profile_id="UNKNOWN_CII_PROFILE"))


def test_profile_is_never_selected_without_explicit_target_even_if_detection_claimed_it(monkeypatch, tmp_path):
    """Garde technique du moteur : si une détection désignait ce profil (ce que
    la détection réelle ne fait jamais), le moteur ne le sélectionnerait pas
    sans cible explicite ni spécification confirmée."""
    real = validator.resolve_profile

    def claiming(observation, **kwargs):
        detection = real(observation, **kwargs)
        return dataclasses.replace(detection, resolved_profile_id=PROFILE_ID, reason=None)

    monkeypatch.setattr(validator, "resolve_profile", claiming)
    spies = _Spies(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path)                    # version observée UNKNOWN : R6 refuse
    assert result.trace.selected_profile_id is None and spies.schemas == []
    assert _codes(result.report) == ["SYNTAX_VERSION_UNKNOWN"]

    def claiming_version(observation, **kwargs):
        detection = real(observation, **kwargs)
        return dataclasses.replace(detection, resolved_profile_id=PROFILE_ID, reason=None,
                                   syntax_version=SyntaxVersion.CII_D16B)

    monkeypatch.setattr(validator, "resolve_profile", claiming_version)
    with pytest.raises(ValueError) as error:
        _run(SYN / REFERENCE, tmp_path / "b")
    assert str(error.value) == "EXPLICIT_TARGET_PROFILE_SELECTED_WITHOUT_CONFIRMATION"
    assert spies.schemas == [] and sum(spies.parsers.values()) == 0


# ============================================================
# Service historique et document de l'oracle V3
# ============================================================

def test_oracle_cii_document_on_its_three_routes(monkeypatch, tmp_path):
    # Le fichier lui-même est protégé par l'oracle V3 (tests/test_report_v3_snapshot.py) : il n'est que lu ici.
    spies = _Spies(monkeypatch)
    legacy = validate_invoice(str(ORACLE_CII), output_dir=str(tmp_path / "legacy"))
    assert _codes(legacy) == ["IRR_TYPE"] and legacy["erreurs"][0]["message"] == LEGACY_CII_MESSAGE
    assert legacy["format_detecte"] == "CII D22B" and legacy["profil"] == "INCONNU" and legacy["profile_id"] is None
    assert legacy["processing_status"] == "UNKNOWN_PROFILE" and legacy["validation_level"] == "DETECTION_ONLY"
    assert legacy["xsd_used"] is None and legacy["facture_id"] == "INCONNU" and legacy["document_type"] == "INCONNU"
    assert spies.nothing_was_executed() and spies.steps["resolve_schema"] == 0     # gate historique de format
    automatic = _run(ORACLE_CII, tmp_path / "auto").report
    assert _codes(automatic) == ["UNKNOWN_PROFILE"] and automatic["format_detecte"] == "CII D22B"
    assert automatic["profile_id"] is None and automatic["xsd_used"] is None
    # Avenant A4 du 20/11/2026 — attendus actualisés (avant : `spies.nothing_was_executed()` après le parcours
    # sans cible, message « profil non reconnu ») : ce document déclare la spécification EN 16931 ; le schéma
    # D16B est exécuté une fois pour l'observation de compatibilité, la structure n'est pas compatible (issue
    # NON_COMPATIBLE), aucun profil n'est choisi et rien n'est publié comme exécuté.
    assert spies.schemas == [XSD_NAME] and sum(spies.parsers.values()) == 0 and spies.rules_called() == set()
    assert automatic["erreurs"][0]["message"] == NOT_COMPATIBLE_MESSAGE
    assert automatic["xsd_status"] == "NOT_RUN" and automatic["processing_status"] == "UNKNOWN_PROFILE"
    assert automatic["sources_validation"] == {} and automatic["nb_erreurs"] == 1
    targeted = _run(ORACLE_CII, tmp_path / "cible", service_context=TARGET).report
    assert targeted["profile_id"] == PROFILE_ID and targeted["format_detecte"] == "CII D16B"
    assert targeted["xsd_status"] == "FAILED" and targeted["validation_level"] == "XSD_ONLY"
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : `spies.schemas == [XSD_NAME]`, le seul parcours
    # « cible ») : une exécution par parcours (observation sans cible, puis contrôle sous cible).
    assert spies.schemas == [XSD_NAME, XSD_NAME] and sum(spies.parsers.values()) == 0


def test_aife_and_ubl_routes_never_touch_the_cii_parser_or_schema(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    legacy = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert legacy["code_statut"] == 250 and legacy["profil"] == "BASE" and legacy["format_detecte"] == "UBL 2.1"
    assert legacy["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"] and legacy["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    for index, path in enumerate((UBL_INVOICE, PEPPOL_INVOICE, UBL_CREDIT_NOTE)):
        report = _run(path, tmp_path / str(index)).report
        assert report["profile_id"] != PROFILE_ID and report["xsd_used"] != XSD_NAME
    assert spies.parsers["cii_invoice"] == 0 and XSD_NAME not in spies.schemas
    assert spies.parsers["ubl_invoice"] == 1                      # le service historique lit sa facture, comme avant


# ============================================================
# Ressource : absente, désactivée, altérée, import manquant
# ============================================================

def _descriptor(**overrides):
    values = dict(resource_id="CII_D16B_INVOICE_SCHEMA", logical_ref="CII_D16B_INVOICE_SCHEMA",
                  relative_path=XSD_PATH, sha256=XSD_SHA256, version="100.D16B", source_ref=None, enabled=True)
    values.update(overrides)
    return ResourceDescriptor(**values)


@pytest.mark.parametrize("descriptor, reason", [
    (None, "SCHEMA_NOT_DECLARED"),
    (_descriptor(enabled=False), "UNSUPPORTED_PROFILE"),
    (_descriptor(sha256="0" * 64), "SCHEMA_HASH_MISMATCH"),
    (_descriptor(relative_path=XSD_DIR + "/uncefact/data/standard/ABSENT.xsd"), "SCHEMA_FILE_MISSING"),
], ids=["absente", "desactivee", "empreinte_fausse", "fichier_absent"])
def test_resource_gates_refuse_the_schema(monkeypatch, tmp_path, descriptor, reason):
    spies = _Spies(monkeypatch)
    resources = {} if descriptor is None else {descriptor.resource_id: descriptor}
    result = _run(SYN / REFERENCE, tmp_path, service_context=TARGET, inventory=ResourceInventory(resources=resources))
    trace, report = result.trace, result.report
    assert trace.cii_specification_policy.target_confirmed is True
    assert trace.schema_resolution.supported is False and trace.schema_resolution.reason.value == reason
    assert trace.selected_profile_id is None and spies.nothing_was_executed()
    assert report["processing_status"] == "UNSUPPORTED_PROFILE" and _codes(report) == [reason]
    assert report["xsd_status"] == "NOT_RUN" and report["format_detecte"] == "CII"
    # La cause est la ressource, pas le document : le message ne reproche rien au document.
    assert report["erreurs"][0]["message"] == (
        f"Le profil 'CII_D16B_INVOICE' ne dispose d'aucun schéma XSD exécutable pour ce document (raison : "
        f"{reason}). Aucune validation XSD ni règle métier n'a été exécutée.")


def test_missing_import_is_a_technical_failure_never_a_non_compliance(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    root = tmp_path / "root"
    shutil.copytree(PROJECT_ROOT / XSD_DIR, root / XSD_DIR)
    (root / XSD_DIR / "uncefact" / "data" / "standard"
     / "CrossIndustryInvoice_UnqualifiedDataType_100pD16B.xsd").unlink()
    inventory = ResourceInventory(resources={"CII_D16B_INVOICE_SCHEMA": _descriptor()})
    result = validate_document(str(SYN / REFERENCE), output_dir=str(tmp_path / "out"), service_context=TARGET,
                               inventory=inventory, project_root=root)
    trace, report = result.trace, result.report
    assert trace.schema_resolution.supported is True              # schéma principal présent et haché
    assert trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert trace.xsd_status is XsdStatus.NOT_RUN and report["xsd_used"] is None
    assert trace.technical_failure is not None and trace.technical_failure.step == validator.STEP_XSD
    assert _codes(report) == ["TECHNICAL_FAILURE"] and sum(spies.parsers.values()) == 0
    assert str(root) not in json.dumps(report, ensure_ascii=False)
    assert report["erreurs"][0]["recommandation"].startswith("Aucune correction du document n'est demandée")


def test_import_with_a_wrong_hash_stops_the_inventory_before_any_schema(monkeypatch, tmp_path):
    """Chaque fichier inventorié est contrôlé au chargement de l'inventaire,
    activé ou non : un import dont l'empreinte ne correspond pas arrête le
    chargement ; le moteur conclut à une défaillance technique, sans schéma."""
    source = (PROJECT_ROOT / "resources" / "resources_inventory.csv").read_text(encoding="utf-8")
    import_line = next(line for line in source.splitlines()
                       if line.startswith("CEN_CII_D16B_IMPORT_CROSSINDUSTRYINVOICE_UNQUALIFIEDDATATYPE_100PD16B,"))
    digest = import_line.split(",")[3]
    altered = tmp_path / "inventory.csv"
    altered.write_text(source.replace(import_line, import_line.replace(digest, "0" * 64)), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        load_resource_inventory(altered)
    assert str(error.value) == "RESOURCE_HASH_MISMATCH"
    # Même refus pour chacun des trois imports inventoriés, et pour un import inventorié mais absent du disque.
    import_lines = [line for line in source.splitlines() if ",CII_D16B_INVOICE_SCHEMA_IMPORT_CLOSURE," in line]
    assert len(import_lines) == 3
    for index, line in enumerate(import_lines):
        wrong = tmp_path / f"inventory_hash_{index}.csv"
        wrong.write_text(source.replace(line, line.replace(line.split(",")[3], "f" * 64)), encoding="utf-8")
        with pytest.raises(ValueError) as hash_error:
            load_resource_inventory(wrong)
        assert str(hash_error.value) == "RESOURCE_HASH_MISMATCH"
        missing = tmp_path / f"inventory_absent_{index}.csv"
        missing.write_text(source.replace(line, line.replace("_100pD16B.xsd,", "_100pD16B_ABSENT.xsd,", 1)),
                           encoding="utf-8")
        with pytest.raises(FileNotFoundError) as missing_error:
            load_resource_inventory(missing)
        assert str(missing_error.value) == "RESOURCE_FILE_MISSING"
    monkeypatch.setattr(validator, "load_resource_inventory", lambda: load_resource_inventory(altered))
    spies = _Spies(monkeypatch)
    result = _run(SYN / REFERENCE, tmp_path / "out", service_context=TARGET)
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.technical_failure.step == validator.STEP_INVENTORY
    assert spies.nothing_was_executed() and _codes(result.report) == ["TECHNICAL_FAILURE"]
    assert result.report["compliance_status"] == "NOT_EVALUATED" and result.report["xsd_status"] == "NOT_RUN"


def test_parser_failure_is_a_technical_failure_with_no_internal_detail(monkeypatch, tmp_path):
    def broken(_path):
        raise RuntimeError("detail interne /chemin/secret")
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_CII_INVOICE, broken)
    result = _run(SYN / REFERENCE, tmp_path, service_context=TARGET)
    assert result.trace.processing_status is ProcessingStatus.TECHNICAL_FAILURE
    assert result.trace.xsd_status is XsdStatus.PASSED and result.trace.validation_level is ValidationLevel.XSD_ONLY
    assert result.trace.compliance_status is ComplianceStatus.NOT_EVALUATED
    assert "secret" not in json.dumps(result.report, ensure_ascii=False)
    assert _codes(result.report) == ["TECHNICAL_FAILURE"] and result.report["format_detecte"] == "CII D16B"


# ============================================================
# Entrée : DOCTYPE, XML illisible, autre racine
# ============================================================

@pytest.mark.parametrize("name", ["cii_entree_doctype_entite_externe.xml", "cii_entree_xml_illisible.xml"])
@pytest.mark.parametrize("context", [None, TARGET], ids=["sans_cible", "cible_d16b"])
def test_unreadable_or_doctype_documents_are_rejected_at_input(monkeypatch, tmp_path, name, context):
    spies = _Spies(monkeypatch)
    result = _run(SYN / name, tmp_path, service_context=context)
    assert result.trace.processing_status is ProcessingStatus.INPUT_REJECTED
    assert result.trace.detection is None and spies.nothing_was_executed() and spies.steps["resolve_schema"] == 0
    assert _codes(result.report) == ["IRR_XML_MALFORMED"] and result.report["profile_id"] is None
    assert result.report["validation_level"] == "NOT_STARTED" and result.report["format_detecte"] == "INCONNU"
    with pytest.raises(CiiParsingError):
        parse_cii_invoice(str(SYN / name))


def test_parser_is_hardened_and_refuses_a_non_cii_root(tmp_path):
    with pytest.raises(CiiParsingError):
        parse_cii_invoice(str(UBL_INVOICE))
    with pytest.raises(CiiParsingError):
        parse_cii_invoice(str(SYN / "cii_racine_autre_espace_de_noms.xml"))
    with pytest.raises(CiiParsingError):
        parse_cii_invoice(str(tmp_path / "absent.xml"))
    # Entité interne déclarée dans un DOCTYPE : refus, jamais de substitution.
    secret = tmp_path / "secret.txt"
    secret.write_text("CONTENU-SECRET", encoding="utf-8")
    text = (SYN / REFERENCE).read_text(encoding="utf-8").replace(
        "<rsm:CrossIndustryInvoice xmlns:rsm=",
        '<!DOCTYPE x [ <!ENTITY e SYSTEM "%s"> ]>\n<rsm:CrossIndustryInvoice xmlns:rsm=' % secret.as_uri(), 1
    ).replace("FA-CII-2026-0017", "&e;", 1)
    doc = tmp_path / "xxe.xml"
    doc.write_text(text, encoding="utf-8")
    with pytest.raises(CiiParsingError):
        parse_cii_invoice(str(doc))
    report = validate_document(str(doc), output_dir=str(tmp_path / "out"), service_context=TARGET).report
    assert report["processing_status"] == "INPUT_REJECTED" and "CONTENU-SECRET" not in json.dumps(report)


# ============================================================
# Modèle : provenance, emplacements, toutes les occurrences
# ============================================================

def test_cii_mapping():
    """Facture de référence : chaque donnée est lue à son chemin D16B (binding
    CEN natif), avec son terme métier, son texte source, son emplacement."""
    path = SYN / REFERENCE
    invoice = parse_cii_invoice(str(path))
    assert isinstance(invoice, CiiInvoice) and type(invoice).__name__ == "CiiInvoice"
    assert invoice.invoice_id == "FA-CII-2026-0017"
    assert (invoice.exchanged_document_contexts, invoice.exchanged_documents, invoice.trade_transactions) == (1, 1, 1)
    (parameter,) = invoice.specification_parameters
    (specification,) = parameter.ids
    assert (specification.element, specification.raw_text, specification.bt) == ("ram:ID", SPECIFICATION, "BT-24")
    assert specification.parent_element == "ram:GuidelineSpecifiedDocumentContextParameter"
    assert specification.location == CiiLocation(
        path=HEADER + "/rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID",
        line=_line_of(path, "<ram:ID>urn:cen.eu:en16931:2017</ram:ID>"))
    (number,) = invoice.document_ids
    assert (number.raw_text, number.bt, number.location.path) == (
        "FA-CII-2026-0017", "BT-1", HEADER + "/rsm:ExchangedDocument/ram:ID")
    (type_code,) = invoice.type_codes
    assert (type_code.raw_text, type_code.bt, type_code.location.path) == (
        "380", "BT-3", HEADER + "/rsm:ExchangedDocument/ram:TypeCode")
    (issue,) = invoice.issue_date_times
    assert (issue.raw_text, issue.format, issue.parent_element, issue.bt) == (
        "20260315", "102", "ram:IssueDateTime", "BT-2")
    assert issue.location.path == HEADER + "/rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString"
    # Parties.
    (seller,) = invoice.seller_parties
    (buyer,) = invoice.buyer_parties
    assert invoice.seller_tax_representative_parties == []
    assert (seller.element, seller.names[0].raw_text, seller.names[0].bt) == (
        "ram:SellerTradeParty", "Vendeur Exemple SARL", "BT-27")
    assert (buyer.element, buyer.names[0].raw_text, buyer.names[0].bt) == (
        "ram:BuyerTradeParty", "Acheteur Exemple SAS", "BT-44")
    assert [(c.raw_text, c.bt) for c in seller.postal_addresses[0].country_ids] == [("FR", "BT-40")]
    assert [(c.raw_text, c.bt) for c in buyer.postal_addresses[0].country_ids] == [("FR", "BT-55")]
    (registration,) = seller.tax_registrations
    assert (registration.ids[0].raw_text, registration.ids[0].attribute("schemeID"), registration.ids[0].bt) == (
        "FR00123456789", "VA", "BT-31/BT-32")
    assert registration.ids[0].attributes == (("schemeID", "VA"),) and registration.ids[0].attribute("absent") is None
    assert buyer.tax_registrations == []
    # Règlement de niveau document.
    assert [(c.raw_text, c.bt, c.location.path) for c in invoice.invoice_currency_codes] == [
        ("EUR", "BT-5", SETTLEMENT + "/ram:InvoiceCurrencyCode")]
    assert invoice.tax_currency_codes == [] and invoice.header_allowance_charges == []
    (tax,) = invoice.header_trade_taxes
    assert (tax.element, tax.parent_element) == ("ram:ApplicableTradeTax", "ram:ApplicableHeaderTradeSettlement")
    assert [(a.raw_text, a.value, a.currency_id, a.bt) for a in tax.calculated_amounts] == [
        ("40.00", Decimal("40.00"), None, "BT-117")]
    assert [(a.raw_text, a.value, a.bt) for a in tax.basis_amounts] == [("200.00", Decimal("200.00"), "BT-116")]
    assert [(c.raw_text, c.bt) for c in tax.category_codes] == [("S", "BT-118")]
    assert [(c.raw_text, c.bt) for c in tax.type_codes] == [("VAT", None)]
    assert [(p.raw_text, p.value, p.bt) for p in tax.rate_applicable_percents] == [("20", Decimal("20"), "BT-119")]
    (means,) = invoice.payment_means
    assert [(c.raw_text, c.bt) for c in means.type_codes] == [("30", "BT-81")]
    assert [(i.raw_text, i.bt) for i in means.payee_accounts[0].iban_ids] == [
        ("FR7600000000000000000000000", "BT-84")]
    assert means.payee_accounts[0].proprietary_ids == []
    # Totaux de niveau document : cinq montants, dans l'ordre du document.
    (summation,) = invoice.monetary_summations
    assert summation.element == "ram:SpecifiedTradeSettlementHeaderMonetarySummation"
    assert summation.location.path == SUMMATION
    assert [(a.element, a.raw_text, a.value, a.currency_id, a.bt, a.location.path) for a in summation.amounts] == [
        ("ram:LineTotalAmount", "200.00", Decimal("200.00"), None, "BT-106", SUMMATION + "/ram:LineTotalAmount"),
        ("ram:TaxBasisTotalAmount", "200.00", Decimal("200.00"), None, "BT-109", SUMMATION + "/ram:TaxBasisTotalAmount"),
        ("ram:TaxTotalAmount", "40.00", Decimal("40.00"), "EUR", "BT-110/BT-111", SUMMATION + "/ram:TaxTotalAmount"),
        ("ram:GrandTotalAmount", "240.00", Decimal("240.00"), None, "BT-112", SUMMATION + "/ram:GrandTotalAmount"),
        ("ram:DuePayableAmount", "240.00", Decimal("240.00"), None, "BT-115", SUMMATION + "/ram:DuePayableAmount"),
    ]
    assert summation.amounts[3].location.line == _line_of(path, "<ram:GrandTotalAmount>240.00</ram:GrandTotalAmount>")
    assert summation.occurrences("ChargeTotalAmount") == [] and len(summation.occurrences("GrandTotalAmount")) == 1
    assert all(a.parent_element == summation.element for a in summation.amounts)
    # Ligne.
    (line,) = invoice.line_items
    assert line.position == 1 and line.location.path == LINE
    assert [(i.raw_text, i.bt) for i in line.line_ids] == [("1", "BT-126")]
    assert [(n.raw_text, n.bt) for n in line.product_names] == [("Prestation de conseil (exemple fictif)", "BT-153")]
    (price,) = line.net_prices
    assert [(a.raw_text, a.value, a.bt) for a in price.charge_amounts] == [("100.00", Decimal("100.00"), "BT-146")]
    assert line.gross_prices == [] and line.allowance_charges == []
    assert [(q.raw_text, q.value, q.unit_code, q.bt, q.bt_unit_code) for q in line.billed_quantities] == [
        ("2", Decimal("2"), "C62", "BT-129", "BT-130")]
    assert [(c.raw_text, c.bt) for t in line.trade_taxes for c in t.category_codes] == [("S", "BT-151")]
    assert [(p.raw_text, p.bt) for t in line.trade_taxes for p in t.rate_applicable_percents] == [("20", "BT-152")]
    assert [(a.raw_text, a.value, a.bt) for a in line.line_total_amounts] == [("200.00", Decimal("200.00"), "BT-131")]
    assert line.line_total_amounts[0].location.path == (
        LINE + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount")
    # Collections « où qu'ils soient ».
    assert [a.raw_text for a in invoice.amounts] == [
        "100.00", "200.00", "40.00", "200.00", "200.00", "200.00", "40.00", "240.00", "240.00"]
    assert [(t.element, t.parent_element) for t in invoice.trade_taxes] == [
        ("ram:ApplicableTradeTax", "ram:SpecifiedLineTradeSettlement"),
        ("ram:ApplicableTradeTax", "ram:ApplicableHeaderTradeSettlement")]
    assert [(d.raw_text, d.format, d.parent_element) for d in invoice.date_time_strings] == [
        ("20260315", "102", "ram:IssueDateTime"), ("20260414", "102", "ram:DueDateDateTime")]
    assert [c.raw_text for c in invoice.country_ids] == ["FR", "FR"]


def test_model_keeps_every_block_of_a_rich_document():
    invoice = parse_cii_invoice(str(SYN / RICH))
    assert [line.position for line in invoice.line_items] == [1, 2, 3]
    assert [line.location.path for line in invoice.line_items] == [LINE + "[%d]" % i for i in (1, 2, 3)]
    assert [[i.raw_text for i in line.line_ids] for line in invoice.line_items] == [["1"], ["2"], ["3"]]
    assert [[(q.raw_text, q.unit_code) for q in line.billed_quantities] for line in invoice.line_items] == [
        [("2", "C62")], [("8", "KGM")], [("-1", "C62")]]
    assert [[a.value for a in line.line_total_amounts] for line in invoice.line_items] == [
        [Decimal("200.00")], [Decimal("100.00")], [Decimal("-100.00")]]
    assert [[p.raw_text for t in line.trade_taxes for p in t.rate_applicable_percents]
            for line in invoice.line_items] == [["20"], ["5.5"], ["20"]]
    first = invoice.line_items[0]
    (gross,) = first.gross_prices
    assert [a.raw_text for a in gross.charge_amounts] == ["110.00"]
    assert [(q.raw_text, q.unit_code) for q in gross.basis_quantities] == [("1", "C62")]
    (applied,) = gross.applied_allowance_charges
    assert applied.element == "ram:AppliedTradeAllowanceCharge" and [a.raw_text for a in applied.actual_amounts] == ["10.00"]
    assert [i.raw_text for c in applied.charge_indicators for i in c.indicators] == ["false"]
    (line_allowance,) = first.allowance_charges
    assert line_allowance.parent_element == "ram:SpecifiedLineTradeSettlement"
    assert [a.bt for a in line_allowance.actual_amounts] == [None]            # terme de ligne non relevé à cette étape
    assert [r.raw_text for r in line_allowance.reasons] == ["Remise de ligne (exemple fictif)"]
    # Ventilation de la TVA : deux blocs, dans l'ordre du document.
    assert [[a.raw_text for a in tax.calculated_amounts] + [a.raw_text for a in tax.basis_amounts]
            + [p.raw_text for p in tax.rate_applicable_percents] for tax in invoice.header_trade_taxes] == [
        ["19.00", "95.00", "20"], ["5.50", "100.00", "5.5"]]
    # Remise puis charge de niveau document ; le sens n'est pas décidé à la lecture.
    allowance, charge = invoice.header_allowance_charges
    assert [i.raw_text for c in allowance.charge_indicators for i in c.indicators] == ["false"]
    assert [i.raw_text for c in charge.charge_indicators for i in c.indicators] == ["true"]
    assert [(a.raw_text, a.bt) for a in allowance.actual_amounts] == [("20.00", "BT-92/BT-99")]
    assert [(a.raw_text, a.bt) for a in charge.actual_amounts] == [("15.00", "BT-92/BT-99")]
    assert [(r.raw_text, r.bt) for r in allowance.reason_codes] == [("95", "BT-98/BT-105")]
    assert [(r.raw_text, r.bt) for r in charge.reasons] == [("Frais de port (exemple fictif)", "BT-97/BT-104")]
    assert charge.reason_codes == []
    assert [p.raw_text for p in allowance.calculation_percents] == ["10"] and charge.calculation_percents == []
    assert [(c.raw_text, c.bt) for t in allowance.category_trade_taxes for c in t.category_codes] == [
        ("S", "BT-95/BT-102")]
    assert [(p.raw_text, p.bt) for t in charge.category_trade_taxes for p in t.rate_applicable_percents] == [
        ("20", "BT-96/BT-103")]
    # Parties : deux enregistrements fiscaux du vendeur, un représentant fiscal.
    (seller,) = invoice.seller_parties
    assert [(r.ids[0].raw_text, r.ids[0].attribute("schemeID")) for r in seller.tax_registrations] == [
        ("FR00123456789", "VA"), ("12345678900017", "FC")]
    (representative,) = invoice.seller_tax_representative_parties
    assert [(i.raw_text, i.bt) for r in representative.tax_registrations for i in r.ids] == [("BE0000000097", "BT-63")]
    assert [c.raw_text for c in invoice.country_ids] == ["FR", "FR", "BE"]
    # Totaux : neuf montants, chacun avec son terme métier.
    (summation,) = invoice.monetary_summations
    assert [(a.element[4:], a.raw_text, a.bt) for a in summation.amounts] == [
        ("LineTotalAmount", "200.00", "BT-106"), ("ChargeTotalAmount", "15.00", "BT-108"),
        ("AllowanceTotalAmount", "20.00", "BT-107"), ("TaxBasisTotalAmount", "195.00", "BT-109"),
        ("TaxTotalAmount", "24.50", "BT-110/BT-111"), ("RoundingAmount", "0.00", "BT-114"),
        ("GrandTotalAmount", "219.50", "BT-112"), ("TotalPrepaidAmount", "19.50", "BT-113"),
        ("DuePayableAmount", "200.00", "BT-115")]
    assert len(invoice.amounts) == 25 and len(invoice.trade_taxes) == 7 and len(invoice.date_time_strings) == 5
    assert [(t.element, t.parent_element) for t in invoice.trade_taxes][-2:] == [
        ("ram:CategoryTradeTax", "ram:SpecifiedTradeAllowanceCharge")] * 2


def test_repeated_amounts_are_all_kept_in_both_orders():
    """Le schéma D16B admet plusieurs occurrences d'un même total : toutes sont
    conservées, dans l'ordre du document, avec leur emplacement indexé. Aucune
    n'est choisie — ni la première, ni la dernière, ni la plus plausible."""
    first = parse_cii_invoice(str(SYN / "cii_montants_repetes_ordre_a.xml")).monetary_summations[0]
    second = parse_cii_invoice(str(SYN / "cii_montants_repetes_ordre_b.xml")).monetary_summations[0]
    assert [(a.element[4:], a.raw_text) for a in first.amounts] == [
        ("LineTotalAmount", "200.00"), ("LineTotalAmount", "-5.00"), ("TaxBasisTotalAmount", "200.00"),
        ("TaxTotalAmount", "40.00"), ("GrandTotalAmount", "240.00"), ("GrandTotalAmount", "999.99"),
        ("DuePayableAmount", "240.00"), ("DuePayableAmount", "0.01")]
    assert [(a.element[4:], a.raw_text) for a in second.amounts] == [
        ("LineTotalAmount", "-5.00"), ("LineTotalAmount", "200.00"), ("TaxBasisTotalAmount", "200.00"),
        ("TaxTotalAmount", "40.00"), ("GrandTotalAmount", "999.99"), ("GrandTotalAmount", "240.00"),
        ("DuePayableAmount", "0.01"), ("DuePayableAmount", "240.00")]
    for summation, values in ((first, [Decimal("240.00"), Decimal("999.99")]),
                              (second, [Decimal("999.99"), Decimal("240.00")])):
        occurrences = summation.occurrences("GrandTotalAmount")
        assert [a.value for a in occurrences] == values
        assert [a.location.path for a in occurrences] == [
            SUMMATION + "/ram:GrandTotalAmount[1]", SUMMATION + "/ram:GrandTotalAmount[2]"]
        assert occurrences[0].location.line + 1 == occurrences[1].location.line
        assert all(a.bt == "BT-112" for a in occurrences)
    # Même ensemble de valeurs dans les deux documents : seul l'ordre diffère, et il est conservé.
    assert sorted((a.element, a.value) for a in first.amounts) == sorted((a.element, a.value) for a in second.amounts)
    assert [a.value for a in first.amounts] != [a.value for a in second.amounts]
    # Le modèle n'expose aucune valeur unique pour ces totaux.
    assert not any(hasattr(first, name) for name in ("grand_total_amount", "due_payable_amount", "line_total_amount"))


def test_currencies_are_kept_as_declared_in_both_orders():
    first = parse_cii_invoice(str(SYN / "cii_plusieurs_devises_ordre_a.xml"))
    second = parse_cii_invoice(str(SYN / "cii_plusieurs_devises_ordre_b.xml"))
    assert [(a.raw_text, a.currency_id) for a in first.monetary_summations[0].occurrences("TaxTotalAmount")] == [
        ("40.00", "EUR"), ("43.20", "USD")]
    assert [(a.raw_text, a.currency_id) for a in second.monetary_summations[0].occurrences("TaxTotalAmount")] == [
        ("43.20", "USD"), ("40.00", "EUR")]
    for invoice in (first, second):
        assert [c.raw_text for c in invoice.invoice_currency_codes] == ["EUR"]
        assert [(c.raw_text, c.bt) for c in invoice.tax_currency_codes] == [("USD", None)]
        summation = invoice.monetary_summations[0]
        assert [a.currency_id for a in summation.occurrences("GrandTotalAmount")] == ["EUR"]
        # Un montant sans attribut de devise ne reçoit aucune devise : ni celle du document, ni une autre.
        assert [a.currency_id for a in summation.occurrences("LineTotalAmount")] == [None]
        assert [a.currency_id for a in summation.occurrences("DuePayableAmount")] == [None]
        assert all(a.bt == "BT-110/BT-111" for a in summation.occurrences("TaxTotalAmount"))
        assert sorted(a.currency_id for a in invoice.amounts if a.currency_id) == ["EUR", "EUR", "USD"]


def test_signs_and_decimal_writings_are_kept_as_written():
    invoice = parse_cii_invoice(str(SYN / "cii_signes_et_ecritures_decimales.xml"))
    (summation,) = invoice.monetary_summations
    assert [(a.element[4:], a.raw_text, a.value) for a in summation.amounts] == [
        ("LineTotalAmount", "-200.00", Decimal("-200.00")),
        ("TaxBasisTotalAmount", "-0200.000", Decimal("-200.000")),
        ("TaxTotalAmount", " -40.0 ", Decimal("-40.0")),
        ("RoundingAmount", ".5", Decimal("0.5")),
        ("GrandTotalAmount", "-240.", Decimal("-240")),
        ("DuePayableAmount", "-239.50", Decimal("-239.50")),
    ]
    # Les décimales écrites sont conservées (aucune précision ajoutée ni retirée).
    assert str(summation.amounts[0].value) == "-200.00" and str(summation.amounts[1].value) == "-200.000"
    line = invoice.line_items[0]
    assert [(a.raw_text, a.value) for a in line.net_prices[0].charge_amounts] == [("+100.00", Decimal("100.00"))]
    assert [(q.raw_text, q.value) for q in line.billed_quantities] == [("-2.000", Decimal("-2.000"))]
    assert [a.value for a in line.line_total_amounts] == [Decimal("-200.00")]
    assert [a.value for a in invoice.header_trade_taxes[0].calculated_amounts] == [Decimal("-40.00")]
    assert all(isinstance(a.value, Decimal) for a in invoice.amounts)
    # Un texte qui n'est pas un décimal XSD garde son texte et n'a pas de valeur (lecture directe).
    from parsers.cii_parser import _decimal
    for text in ("deux cents", "1E3", "NaN", "Infinity", "1,5", "", " ", "1 000", "--1", "0x10"):
        assert _decimal(text) is None, text
    assert _decimal("\n\t 12.30 \r") == Decimal("12.30") and str(_decimal("-0")) == "-0"


def test_dates_are_kept_as_written_without_interpretation():
    invoice = parse_cii_invoice(str(SYN / "cii_dates_formats_divers.xml"))
    assert [(d.raw_text, d.format, d.parent_element, d.bt) for d in invoice.date_time_strings] == [
        ("2026-03-15", "102", "ram:IssueDateTime", None),
        ("202603", "610", "ram:OccurrenceDateTime", None),
        (" 20260414 ", None, "ram:DueDateDateTime", None),
    ]
    assert [(d.raw_text, d.format, d.bt) for d in invoice.issue_date_times] == [("2026-03-15", "102", "BT-2")]
    assert not hasattr(invoice, "issue_date") and not hasattr(invoice.date_time_strings[0], "date")


def test_invoice_id_is_projected_only_when_unique(tmp_path):
    source = (SYN / REFERENCE).read_text(encoding="utf-8")
    cases = {
        "deux": (source.replace("    <ram:ID>FA-CII-2026-0017</ram:ID>\n",
                                "    <ram:ID>FA-1</ram:ID>\n    <ram:ID>FA-2</ram:ID>\n"), None, ["FA-1", "FA-2"]),
        "absent": (source.replace("    <ram:ID>FA-CII-2026-0017</ram:ID>\n", ""), None, []),
        "vide": (source.replace("<ram:ID>FA-CII-2026-0017</ram:ID>", "<ram:ID>  </ram:ID>"), None, ["  "]),
        "espaces": (source.replace("<ram:ID>FA-CII-2026-0017</ram:ID>", "<ram:ID> FA-9 </ram:ID>"), "FA-9", [" FA-9 "]),
    }
    for name, (text, expected, raw) in cases.items():
        assert text != source
        path = tmp_path / (name + ".xml")
        path.write_text(text, encoding="utf-8")
        invoice = parse_cii_invoice(str(path))               # lecture directe : le parser ne valide pas
        assert invoice.invoice_id == expected, name
        assert [i.raw_text for i in invoice.document_ids] == raw, name
        assert validator._extract_cii_id_light(str(path)) == expected, name
    assert validator._extract_cii_id_light(str(tmp_path / "absent_du_disque.xml")) is None
    assert validator._extract_cii_id_light(str(UBL_INVOICE)) is None


@pytest.mark.parametrize("fixture", READ_FIXTURES)
def test_no_occurrence_is_lost(fixture):
    """Comptage indépendant (lxml) de chaque famille d'éléments : le modèle
    porte autant d'occurrences que le document, avec le même texte, dans le
    même ordre."""
    path = FIX / fixture
    root = etree.parse(str(path)).getroot()
    invoice = parse_cii_invoice(str(path))
    ram = lambda name: list(root.iter("{%s}%s" % (NS_RAM, name)))                    # noqa: E731
    elements = [e for e in root.iter() if isinstance(e.tag, str)]
    amounts = [e for e in elements if etree.QName(e).namespace == NS_RAM and etree.QName(e).localname.endswith("Amount")]
    assert [(etree.QName(e).localname, str(e.xpath("string()")), e.get("currencyID")) for e in amounts] == [
        (a.element[4:], a.raw_text, a.currency_id) for a in invoice.amounts]
    assert all(a.value is not None and isinstance(a, CiiAmount) for a in invoice.amounts)   # structure valide
    taxes = [e for e in elements if etree.QName(e).namespace == NS_RAM and etree.QName(e).localname.endswith("TradeTax")]
    assert len(taxes) == len(invoice.trade_taxes)
    dates = list(root.iter("{%s}DateTimeString" % NS_UDT))
    assert [(str(e.xpath("string()")), e.get("format")) for e in dates] == [
        (d.raw_text, d.format) for d in invoice.date_time_strings]
    assert [str(e.xpath("string()")) for e in ram("CountryID")] == [c.raw_text for c in invoice.country_ids]
    lines = ram("IncludedSupplyChainTradeLineItem")
    # R18, lot 4 — attendu actualisé (avant : « >= 1 » pour toute fixture lue) : une fixture du lot 4, sans aucune
    # ligne de facture (le schéma l'admet), en porte zéro ; toutes les autres en portent au moins une.
    assert len(lines) == len(invoice.line_items)
    # R18, lot 7 — attendu actualisé (avant : seule « cii_r18_brco10_aucune_ligne.xml » ne portait aucune ligne) : la fixture
    # de BR-16 du lot 7 n'en porte aucune non plus.
    # R18, lot 8 — attendu actualisé (avant : deux fixtures sans ligne) : la fixture du lot 8 sans ligne (base nulle) n'en
    # porte aucune non plus.
    assert (len(lines) == 0) is fixture.endswith(("cii_r18_brco10_aucune_ligne.xml", "cii_r18_br16_aucune_ligne.xml",
                                                  "cii_r18_brs08_aucune_ligne_base_nulle.xml"))
    summations = ram("SpecifiedTradeSettlementHeaderMonetarySummation")
    assert len(summations) == len(invoice.monetary_summations)
    for node, summation in zip(summations, invoice.monetary_summations):
        assert [etree.QName(child).localname for child in node if isinstance(child.tag, str)] == [
            a.element[4:] for a in summation.amounts]
    assert len(ram("SpecifiedTradeSettlementPaymentMeans")) == len(invoice.payment_means)
    line_totals = [e for line in lines for e in line.iter("{%s}LineTotalAmount" % NS_RAM)]
    assert [str(e.xpath("string()")) for e in line_totals] == [
        a.raw_text for line in invoice.line_items for a in line.line_total_amounts]
    # Chaque emplacement publié désigne bien l'élément lu.
    namespaces = {"rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100", "ram": NS_RAM, "udt": NS_UDT}
    for amount in invoice.amounts[:40]:
        (found,) = root.getroottree().xpath(amount.location.path, namespaces=namespaces)
        assert str(found.xpath("string()")) == amount.raw_text and found.sourceline == amount.location.line


# ============================================================
# Libellé de format (décision D-3)
# ============================================================

def test_format_label_never_shows_d22b_next_to_the_d16b_profile(tmp_path):
    assert validator.CII_D16B_FORMAT_LABEL == "CII D16B"
    assert validator.CII_FORMAT_LABEL_VERSION_NOT_ESTABLISHED == "CII"
    seen = set()
    for row in CATALOGUE_ROWS:
        for index, context in enumerate((None, TARGET)):
            report = _run(FIX / row["fixture"], tmp_path / (str(index) + row["fixture"].replace("/", "_")),
                          service_context=context).report
            label, profile_id = report["format_detecte"], report["profile_id"]
            seen.add((label, profile_id, report["xsd_status"] != "NOT_RUN"))
            if profile_id == PROFILE_ID:
                assert "D22B" not in json.dumps(_written(report), ensure_ascii=False), row["fixture"]
            if label == "CII D16B":
                assert profile_id == PROFILE_ID and report["xsd_used"] == XSD_NAME
                assert report["syntax_version"] == "CII_D16B"
            if label == "CII":
                assert profile_id == PROFILE_ID and report["xsd_used"] is None
                assert report["syntax_version"] == "UNKNOWN"
            if label == "CII D22B":
                assert profile_id is None and context is None
    assert {("CII D22B", None, False), ("CII D16B", PROFILE_ID, True), ("CII", PROFILE_ID, False)} <= seen


# ============================================================
# Catalogue, empreintes, vecteurs de détection
# ============================================================

def test_catalogue_lists_every_fixture_once_with_its_family_and_hash():
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : la liste s'arrêtait à « declaration_specification ») :
    # la colonne « note_avenant_a4 » porte la valeur d'avant de chaque attendu « sans cible » actualisé.
    assert list(CATALOGUE_ROWS[0]) == [
        "fixture", "famille", "origine", "licence", "sha256", "description", "resultat_sans_cible",
        "resultat_cible_d16b", "declaration_specification", "note_avenant_a4"]
    names = [row["fixture"] for row in CATALOGUE_ROWS]
    on_disk = sorted(p.relative_to(FIX).as_posix() for p in FIX.rglob("*.xml"))
    # R18, lot 1 — attendus actualisés (avant : 57 fichiers, dont 34 synthétiques) : 31 fixtures « cii_r18_ »
    # s'ajoutent au dossier synthétique ; les 57 fichiers de R17 sont inchangés (empreintes ci-dessous).
    # R18, lot 2 — attendus actualisés (avant : 88 fichiers, dont 65 synthétiques et 31 « cii_r18_ ») : 14 fixtures
    # du lot 2 s'ajoutent ; les 88 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 3 — attendus actualisés (avant : 102 fichiers, dont 79 synthétiques et 45 « cii_r18_ ») : 14 fixtures
    # du lot 3 s'ajoutent ; les 102 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 4 — attendus actualisés (avant : 116 fichiers, dont 93 synthétiques et 59 « cii_r18_ ») : 47 fixtures
    # du lot 4 s'ajoutent ; les 116 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 5 — attendus actualisés (avant : 163 fichiers, dont 140 synthétiques et 106 « cii_r18_ ») : 40 fixtures
    # du lot 5 s'ajoutent ; les 163 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 6 — attendus actualisés (avant : 203 fichiers, dont 180 synthétiques et 146 « cii_r18_ ») : 36 fixtures
    # du lot 6 s'ajoutent ; les 203 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 7 — attendus actualisés (avant : 239 fichiers, dont 216 synthétiques et 182 « cii_r18_ ») : 54 fixtures
    # du lot 7 s'ajoutent ; les 239 fichiers précédents sont inchangés (empreintes ci-dessous).
    # R18, lot 8 — attendus actualisés (avant : 293 fichiers, dont 270 synthétiques et 236 « cii_r18_ ») : 69 fixtures
    # du lot 8 s'ajoutent ; les 293 fichiers précédents sont inchangés (empreintes ci-dessous).
    assert sorted(names) == on_disk and len(set(names)) == len(names) == 362
    by_folder = {}
    for name in names:
        by_folder[name.split("/")[0]] = by_folder.get(name.split("/")[0], 0) + 1
    assert by_folder == {"officiel_cen": 16, "mutations_referentiel": 7, "synthetique": 339}   # R18, lot 8 — avant : 270
    lot_1 = [name for name in names if name.startswith("synthetique/cii_r18_")]
    # R18, lot 8 — attendu actualisé (avant : 236 fixtures « cii_r18_ ») : 305, les 69 fixtures du lot 8 comprises.
    assert len(lot_1) == 305 and len(names) - len(lot_1) == 57     # fixtures « cii_r18_ » des lots 1 (31), 2 (14), 3 (14), 4 (47), 5 (40), 6 (36), 7 (54) et 8 (69)
    for row in CATALOGUE_ROWS:
        assert _sha(FIX / row["fixture"]) == row["sha256"], row["fixture"]
        folder = row["fixture"].split("/")[0]
        if folder == "synthetique":
            assert row["licence"] == "projet EDI Validator" and row["origine"].startswith("synthetique")
            head = (FIX / row["fixture"]).read_text(encoding="utf-8").split("\n")[1]
            # R18, lot 1 — attendu actualisé (avant : en-tête « … R17 … » pour tout fichier synthétique) : les
            # fixtures du lot portent l'étape qui les a écrites.
            step = "R18" if row["fixture"] in lot_1 else "R17"
            assert head.startswith(
                f"<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator {step} - facture CII D16B - ")
        else:
            assert row["licence"].startswith("EUPL 1.2")
            assert b"Licensed under European Union Public Licence (EUPL) version 1.2." in (FIX / row["fixture"]).read_bytes()
    assert _sha(FIX / "LICENSE.txt") == LICENSE_SHA256
    attributes = (FIX / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "*.xml -text" in attributes and "LICENSE.txt -text" in attributes
    # Écart d'empreinte connu de CII_example3.xml : les deux versions sont au catalogue, distinctes.
    hashes = {row["fixture"]: row["sha256"] for row in CATALOGUE_ROWS}
    assert hashes["officiel_cen/CII_example3.xml"] == "eda939773fa9556acb411555ef2e73df8d1eabe1d2c9ba99445a00abf889db6d"
    assert hashes["officiel_cen/CII_example3__instantane_cen.xml"] == (
        "5c2e9de624dc72fcc7249cb82924fd443aa140b04b30da2a8549775d39caa377")
    assert hashes["officiel_cen/CII_business_example_01.xml"] == hashes["officiel_cen/CII_example2.xml"]
    assert (FIX / "LISEZ_MOI.md").is_file()


@pytest.mark.parametrize("row", CATALOGUE_ROWS, ids=[row["fixture"] for row in CATALOGUE_ROWS])
def test_catalogue_matches_the_real_pipeline(tmp_path, row):
    without = _run(FIX / row["fixture"], tmp_path / "sans")
    targeted = _run(FIX / row["fixture"], tmp_path / "cible", service_context=TARGET)
    assert _result_text(without) == row["resultat_sans_cible"]
    assert _result_text(targeted) == row["resultat_cible_d16b"]
    assert _specification_class(targeted) == row["declaration_specification"]
    # Avenant A4 du 20/11/2026 — attendus actualisés (avant : `_specification_class(without) == "non evaluee"` et
    # `without.trace.selected_profile_id is None` pour toute ligne ; colonne `resultat_sans_cible` à
    # « traitement=UNKNOWN_PROFILE … » pour tout document CII). Un document que la cible explicite fait contrôler
    # (structure valide, donc spécification exacte et unique) est contrôlé de la même façon sans cible ; la
    # colonne `note_avenant_a4` porte l'attendu d'avant, mot pour mot.
    observation = without.trace.structural_compatibility
    if "structure=PASSED" in row["resultat_cible_d16b"]:
        assert row["resultat_sans_cible"] == row["resultat_cible_d16b"]
        assert row["note_avenant_a4"] == (
            "Avenant A4 du 20/11/2026 — attendu actualisé (avant : traitement=UNKNOWN_PROFILE ; "
            "niveau=DETECTION_ONLY ; structure=NOT_RUN ; conformite=NOT_EVALUATED ; profil=aucun ; "
            "format=CII D22B ; codes=UNKNOWN_PROFILE)")
        assert _specification_class(without) == CII_SPECIFICATION_CONFIRMED
        assert without.trace.selected_profile_id == PROFILE_ID
        assert without.trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
        assert observation.outcome == STRUCTURAL_COMPATIBILITY_COMPATIBLE
    else:
        assert row["note_avenant_a4"] == ""
        assert _specification_class(without) == "non evaluee"
        assert without.trace.selected_profile_id is None
        if row["declaration_specification"] == CII_SPECIFICATION_CONFIRMED:
            assert observation.outcome == STRUCTURAL_COMPATIBILITY_NOT_COMPATIBLE
        else:
            assert observation is None


def test_detection_vectors_of_the_referential_are_replayed():
    """Les 32 vecteurs de détection du référentiel. Trente sont rejoués sur une
    fixture dont l'empreinte est celle du vecteur ; les deux vecteurs de
    bordure (exemple Factur-X non copiable) le sont sur un document synthétique,
    ce que la table déclare.

    Avenant A4 du 20/11/2026 (clause C9) — attendus actualisés (avant : 13
    sélections CII_D16B_INVOICE, 19 UNKNOWN_CII_PROFILE ; toute ligne
    « SANS_CIBLE » attendait UNKNOWN_CII_PROFILE ; aucune colonne de note). Douze
    vecteurs « SANS_CIBLE » (spécification exacte et unique, schéma D16B valide :
    justification indépendante du code, A4/vecteurs_a4_independants.csv)
    attendent CII_D16B_INVOICE choisi par compatibilité, version non établie ; le
    vecteur de bordure Factur-X « SANS_CIBLE » est non rejouable : attendu du
    référentiel conservé ; les 3 vecteurs MARQUEUR_NON_EN16931_EXACT et les 16
    vecteurs « CIBLE » ne changent pas."""
    rows = _vectors()
    assert len(rows) == 32 and len({row["vector_id"] for row in rows}) == 32
    expected = [row["profil_selectionne_attendu"] for row in rows]
    assert expected.count("CII_D16B_INVOICE") == 25 and expected.count("UNKNOWN_CII_PROFILE") == 7
    without_target = [row for row in rows if row["cible"] == "aucune"]
    assert len(without_target) == 16
    updated = [row for row in rows if row["note_avenant_a4"].startswith(
        "Avenant A4 du 20/11/2026 — attendu actualisé (avant : UNKNOWN_CII_PROFILE)")]
    not_replayable = [row for row in rows if row["note_avenant_a4"].startswith(
        "Avenant A4 du 20/11/2026 — vecteur non rejouable")]
    assert len(updated) == 12 and len(not_replayable) == 1
    assert all(row in without_target and row["profil_selectionne_attendu"] == PROFILE_ID for row in updated)
    assert all(row["rejeu"].startswith("EXACT") for row in updated)
    assert not_replayable[0]["profil_selectionne_attendu"] == "UNKNOWN_CII_PROFILE"     # attendu conservé
    assert not_replayable[0]["categorie"] == "VERSION_BORDURE" and not_replayable[0]["cible"] == "aucune"
    assert all(row["note_avenant_a4"] == "" for row in rows if row not in updated and row not in not_replayable)
    assert sum(row["profil_selectionne_attendu"] == "CII_D16B_INVOICE" for row in without_target) == 12
    exact = [row for row in rows if row["rejeu"].startswith("EXACT")]
    substituted = [row for row in rows if row["rejeu"].startswith("SUBSTITUTION_SYNTHETIQUE")]
    assert len(exact) == 30 and len(substituted) == 2
    assert {row["categorie"] for row in substituted} == {"VERSION_BORDURE"}
    assert {row["fixture_rejouee"] for row in substituted} == {"synthetique/cii_bordure_d22b_valide_aussi_d16b.xml"}
    for row in rows:
        path = FIX / row["fixture_rejouee"]
        assert _sha(path) == row["sha256_fixture"], row["vector_id"]
        if row in exact:
            assert row["sha256_fixture"] == row["sha256_du_vecteur"], row["vector_id"]
        assert row["cible"] in ("CII_D16B_INVOICE", "aucune")
        assert row["vector_id"].endswith("-CIBLE" if row["cible"] == PROFILE_ID else "-SANS_CIBLE")


@pytest.mark.parametrize("row", _vectors(), ids=[row["vector_id"][-48:] for row in _vectors()])
def test_detection_vector(tmp_path, row):
    context = TARGET if row["cible"] == PROFILE_ID else None
    result = _run(FIX / row["fixture_rejouee"], tmp_path, service_context=context)
    selected = result.trace.selected_profile_id
    if row["note_avenant_a4"].startswith("Avenant A4 du 20/11/2026 — vecteur non rejouable"):
        # Avenant A4 du 20/11/2026 — attendu actualisé (avant : le document de substitution était rejoué contre
        # l'attendu du vecteur, UNKNOWN_CII_PROFILE). Le document du vecteur n'est pas dans le dépôt : son attendu
        # du référentiel est conservé, sans pouvoir être rejoué. Le document de substitution (valide en D16B et en
        # D22B) porte le cas de bordure : choisi par compatibilité structurelle, version non établie.
        assert row["profil_selectionne_attendu"] == "UNKNOWN_CII_PROFILE"
        assert selected == PROFILE_ID and result.trace.detected_profile_id is None
        assert result.trace.target_provenance == TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY
        assert result.report["portee_validation"]["mention"].endswith(CII_VERSION_SENTENCE)
        return
    if row["profil_selectionne_attendu"] == "CII_D16B_INVOICE":
        assert selected == PROFILE_ID and result.report["xsd_status"] == "PASSED"
        # R18, lot 1 — attendu actualisé (avant : ruleset_used vide, « aucun ruleset avant R18 ») : le document
        # sélectionné et lu exécute le ruleset de la facture CII.
        assert result.report["ruleset_used"] == [CII_RULESET]
        # Avenant A4 du 20/11/2026 — attendu ajouté : provenance selon le parcours ; version jamais détectée.
        assert result.trace.target_provenance == (
            TARGET_PROVENANCE_EXPLICIT_REQUIRED if context is TARGET else TARGET_PROVENANCE_STRUCTURAL_COMPATIBILITY)
        assert result.trace.detection.syntax_version is SyntaxVersion.UNKNOWN
    else:
        # UNKNOWN_CII_PROFILE : nom de l'issue (aucun profil sélectionné), pas une valeur du rapport.
        assert selected is None and result.trace.detection.syntax is SyntaxType.CII
        assert result.report["xsd_status"] == "NOT_RUN" and result.report["ruleset_used"] == []


# ============================================================
# Tests ajoutés par la revue interne de R17 (deux mutations y avaient survécu)
# ============================================================

def test_specification_is_read_only_in_the_document_context_of_the_root(tmp_path):
    """La spécification est lue dans rsm:ExchangedDocumentContext, enfant direct de la racine, et nulle part
    ailleurs : un paramètre de spécification égaré plus bas dans le document n'entre pas dans la déclaration
    (il ne peut ni confirmer ni infirmer la cible) ; c'est le contrôle de structure qui le refuse ensuite."""
    import copy

    from parsers.cii_parser import NS_RSM

    tree = etree.parse(str(SYN / REFERENCE))
    root = tree.getroot()
    (context,) = root.findall("{%s}ExchangedDocumentContext" % NS_RSM)
    (parameter,) = context.findall("{%s}GuidelineSpecifiedDocumentContextParameter" % NS_RAM)
    stray = copy.deepcopy(parameter)
    (stray_id,) = stray.findall("{%s}ID" % NS_RAM)
    stray_id.text = "urn:exemple:autre:specification"
    (document,) = root.findall("{%s}ExchangedDocument" % NS_RSM)
    document.append(stray)
    path = tmp_path / "specification_egaree.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")

    declaration = inspect_document(path).cii_specification_declaration
    assert declaration.parameter_ids == ((SPECIFICATION,),)
    assert evaluate_cii_specification_policy(declaration, SPECIFICATION).classification == CII_SPECIFICATION_CONFIRMED
    result = _run(path, tmp_path / "rapports", service_context=TARGET)
    assert result.trace.selected_profile_id == PROFILE_ID
    assert result.report["xsd_status"] == "FAILED" and result.report["validation_level"] == "XSD_ONLY"
    assert result.report["ruleset_used"] == []


def test_amount_cut_by_a_comment_is_read_whole(tmp_path):
    """Un commentaire placé dans un montant n'en fait pas partie et ne le coupe pas : le parseur lit la valeur
    textuelle entière de l'élément (« 2<!-- c -->40.00 » se lit « 240.00 »), dans le bloc de totaux comme dans
    la collection de tous les montants du document."""
    tree = etree.parse(str(SYN / REFERENCE))
    (node,) = tree.getroot().iter("{%s}DuePayableAmount" % NS_RAM)
    whole = node.text
    assert whole == "240.00"
    node.text = whole[:1]
    comment = etree.Comment(" c ")
    comment.tail = whole[1:]
    node.append(comment)
    path = tmp_path / "montant_coupe_par_un_commentaire.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    assert b"2<!-- c -->40.00" in path.read_bytes()

    invoice = parse_cii_invoice(str(path))
    (summation,) = invoice.monetary_summations
    (due,) = [amount for amount in summation.amounts if amount.element == "ram:DuePayableAmount"]
    assert (due.raw_text, due.value) == ("240.00", Decimal("240.00"))
    (everywhere,) = [amount for amount in invoice.amounts if amount.element == "ram:DuePayableAmount"]
    assert (everywhere.raw_text, everywhere.value) == ("240.00", Decimal("240.00"))
