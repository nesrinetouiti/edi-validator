# -*- coding: utf-8 -*-
"""R18, lot 1 — règles EN 16931 de la facture CII D16B (profil CII_D16B_INVOICE).

Le profil exécute le ruleset EN16931_CORE_CII_INVOICE (rules/common/
en16931_cii_invoice.py). Lot 1, préconditions — sept règles livrées, dans l'ordre
d'exécution : CII-SR-014, CII-DT-097, CII-DT-037 (compléments syntaxiques), puis
BR-02, BR-03, BR-04, BR-05 (règles métier). Trois règles du lot ne sont pas
livrées : BR-01, CII-SR-009 et CII-SR-010 sont arrêtées en amont par la sélection
du profil (spécification exacte et unique) ; elles ne sont jamais exécutées ni
comptées comme évaluées.

Source des assertions : EN16931-CII-validation-preprocessed.sch, artefacts de
validation CEN 1.3.16 (lue, jamais exécutée). Les attendus de ce fichier sont
écrits à la main d'après le texte des assertions, puis confrontés au vrai
pipeline ; ils ne sont jamais régénérés. Le texte exact des messages est dans
tests/test_cii_invoice_messages.py.

Fixtures : tests/fixtures/invoice_cii_d16b/synthetique/cii_r18_*.xml (synthétiques,
dérivées de la facture de référence cii_valide_reference.xml) ; exemples officiels
CEN : tests/fixtures/invoice_cii_d16b/officiel_cen/ (octets protégés).

Aucun contrôle ne dépend de docs/ (le fichier source n'est relu que s'il est
présent), de la date du jour ni des fins de ligne du checkout.

R18, lot 2 — gardes de cardinalité. Neuf règles s'ajoutent, à la suite : CII-SR-477
à CII-SR-485 (chacun des neuf montants de totaux visés figure au plus une fois dans
le bloc de totaux de l'en-tête). Une garde n'est ni une couverture métier ni un
complément syntaxique (identifiant de référentiel : None). Attendus actualisés dans
ce fichier : partout où un compteur photographiait la composition du lot 1 (7 règles
appelées, 7 évaluées), il vaut désormais 16 ; chaque ligne modifiée porte la mention
« R18, lot 2 » et sa valeur d'avant. Deux fixtures de R17 (cii_montants_repetes_ordre_a
et _b), qui portent deux fois le total des lignes et le montant total TTC, reçoivent
deux violations (CII-SR-477, CII-SR-482) ; les attendus des fixtures du lot 1 ne
changent pas. Tests propres au lot : section « Lot 2 », à la fin du fichier.

R18, lot 3 — gardes de cardinalité, suite. Neuf règles s'ajoutent, à la suite : CII-SR-486
à CII-SR-494 (même règle de contexte, même forme, même mécanique) : les dix-huit montants
gardés du bloc de totaux y figurent chacun au plus une fois ; seul le total de TVA n'a pas
de garde. Attendus actualisés dans ce fichier : partout où un compteur photographiait la
composition du lot 2 (16 règles appelées, 9 gardes), il vaut désormais 25 et 18 ; chaque
ligne modifiée porte la mention « R18, lot 3 » et sa valeur d'avant. Les deux fixtures de
R17 cii_montants_repetes_ordre_a et _b, qui portent aussi deux fois le montant à payer,
reçoivent une troisième violation (CII-SR-487) ; le montant à payer n'est plus « sans
garde ». Les tests paramétrés du lot 2 portent désormais sur les dix-huit gardes ; tests
propres au lot : section « Lot 3 », à la fin du fichier.

R18, lot 4 — totaux de la facture : présence et calculs. Dix règles métier s'ajoutent,
à la suite des gardes : BR-12 à BR-15 (présence des quatre totaux obligatoires), BR-CO-10
à BR-CO-15 (calculs). Un opérande gardé porté plusieurs fois rend la règle de calcul NON
ÉVALUABLE (VALEURS_MULTIPLES) : la table des fixtures porte désormais, à part, les règles
non évaluables de chaque fixture (NOT_EVALUABLE_RULES). Attendus actualisés : partout où
un compteur photographiait la composition du lot 3 (25 règles appelées), il vaut 35 ;
chaque ligne modifiée porte la mention « R18, lot 4 » et sa valeur d'avant. Seize fixtures
de R17 et des lots 1 à 3, non modifiées, reçoivent une violation, une règle sans objet ou
une règle non évaluable du lot 4 (LOT4_ADDED, NOT_EVALUABLE_RULES). Tests propres au lot :
section « Lot 4 », à la fin du fichier.

R18, lot 5 — montant à payer, TVA des ventilations, listes de codes. Dix règles s'ajoutent,
à la suite : BR-CO-16, BR-CO-17, BR-S-09 (règles métier), puis BR-CL-01, 03, 04, 14, 16, 17
et 18 (listes de codes : ni couverture métier ni complément, comptées à part des gardes).
Attendus actualisés : partout où un compteur photographiait la composition du lot 4 (35
règles appelées), il vaut 45 ; chaque ligne modifiée porte la mention « R18, lot 5 » et sa
valeur d'avant. BR-CL-17 a pour contexte le code de catégorie de TVA d'une remise ou d'une
charge : elle est sans objet pour toute fixture qui n'en porte pas (la facture de référence
comprise). Les fixtures existantes, non modifiées, qui reçoivent une violation, une règle
sans objet ou une règle non évaluable du lot 5 sont listées à part (LOT5_ADDED,
LOT5_NOT_EVALUABLE). Tests propres au lot : section « Lot 5 », à la fin du fichier.

R18, lot 6 — parties de la facture, données des ventilations de TVA. Dix règles métier s'ajoutent, à la
suite : BR-06 à BR-11 (nom, adresse postale et code de pays du vendeur, puis de l'acheteur), BR-45 à BR-48
(base imposable, montant de TVA, code de catégorie et taux de chaque ventilation de TVA de niveau document,
mêmes ventilations captées que pour BR-CO-17). Attendus actualisés : partout où un compteur photographiait la
composition du lot 5 (45 règles appelées), il vaut 55 ; chaque ligne modifiée porte la mention « R18, lot 6 »
et sa valeur d'avant. Les fixtures existantes, non modifiées, qui reçoivent une violation ou une règle sans
objet du lot 6 sont listées à part (LOT6_ADDED). Tests propres au lot : section « Lot 6 », à la fin du
fichier.

R18, lot 7 — lignes de la facture, TVA au taux normal. Dix règles métier s'ajoutent, à la suite : BR-16 (au moins une
ligne), BR-21 à BR-26 (identifiant, quantité facturée et son unité, montant net, nom de l'article, prix net de chaque
ligne), BR-CO-18 (au moins une ventilation de TVA ; contexte : chaque ligne), BR-S-01 (ventilation de catégorie « S »,
à la lettre) et BR-S-02 (identifiant fiscal du vendeur). BR-CO-18 et BR-S-02 publient une violation par document
(choix de restitution déclaré). Attendus actualisés : partout où un compteur photographiait la composition du lot 6
(55 règles appelées), il vaut 65 ; chaque ligne modifiée porte la mention « R18, lot 7 » et sa valeur d'avant. Les
fixtures existantes, non modifiées, qui reçoivent une violation ou une règle sans objet du lot 7 sont listées à part
(LOT7_ADDED). Tests propres au lot : section « Lot 7 », à la fin du fichier.

R18, lot 8 (dernier lot) — remises et charges de niveau document, moyens de paiement, base au taux normal. Neuf règles
métier s'ajoutent, à la suite : BR-31, BR-32, BR-33 (montant, code de catégorie de TVA, motif de chaque remise de niveau
document), BR-36, BR-37, BR-38 (mêmes données de chaque charge), BR-49 (code de chaque moyen de paiement), BR-50
(identifiant du compte du bénéficiaire d'un virement), BR-S-08 (base imposable d'une ventilation au taux normal). Le
contexte des remises et des charges compare la chaîne de l'indicateur (« false », « true ») : un indicateur écrit « 0 »,
« 1 » ou entouré d'espaces n'en fait pas partie. Attendus actualisés : partout où un compteur photographiait la
composition du lot 7 (65 règles appelées), il vaut 74 ; chaque ligne modifiée porte la mention « R18, lot 8 » et sa
valeur d'avant. Les fixtures existantes, non modifiées, qui reçoivent une violation, une règle sans objet ou une règle
non évaluable du lot 8 sont listées à part (LOT8_ADDED, LOT8_NOT_EVALUABLE ; les remises et charges de niveau document
dont l'indicateur est écrit exactement « false » ou « true » : LOT8_DOCUMENT_ALLOWANCES, LOT8_DOCUMENT_CHARGES). Tests
propres au lot, dont la composition finale du profil confrontée aux 77 lignes de sa liste fermée : section « Lot 8 », à
la fin du fichier.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import re
from pathlib import Path

import pytest
from lxml import etree

import pipeline.validator as validator
from models.cii_invoice import (
    CiiAmount,
    CiiDateTimeString,
    CiiExchangedDocument,
    CiiInvoice,
    CiiLineItem,
    CiiLocation,
    CiiMonetarySummation,
    CiiText,
    CiiTradeTax,
)
from models.credit_note import CreditNote
from models.ubl_invoice import UblInvoice
from parsers.cii_parser import NS, NS_RAM, NS_RSM, parse_cii_invoice
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline import report_generator
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.models import ProfileStatus, ResolutionReason, RulesetResolution, ValidationLevel
from profiles.registry import get_profile, list_profiles, validate_registry
from profiles.resolution_context import (
    CII_SPECIFICATION_IDS,
    CiiSpecificationDeclaration,
    ValidationTargetContext,
    evaluate_cii_specification_policy,
)
from rules import dispatcher
from rules.common import en16931_cii_invoice as cii
from rules.common import en16931_creditnote as cn_rules
from rules.common import en16931_invoice as inv_rules
from rules.profiles import peppol_bis_invoice as peppol
from rules.ruleset_registry import get_ruleset, validate_ruleset_registry
from tests.test_cii_invoice_d16b import _Spies, _run, _written

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_cii_d16b"
SYN = FIX / "synthetique"
OFFICIAL = FIX / "officiel_cen"
MUTATIONS = FIX / "mutations_referentiel"
REFERENCE = SYN / "cii_valide_reference.xml"
UBL_INVOICE = PROJECT_ROOT / "tests" / "fixtures" / "valid_ubl.xml"
UBL_CREDIT_NOTE = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_ubl.xml"
PEPPOL_INVOICE = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol" / "pep_valide_processus_01.xml"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
SOURCE = (PROJECT_ROOT / "docs" / "sources_normatives" / "30_EN16931" / "VALIDATION_1.3.16" / "cii" / "schematron"
          / "preprocessed" / "EN16931-CII-validation-preprocessed.sch")

PROFILE_ID = "CII_D16B_INVOICE"
TARGET = ValidationTargetContext(profile_id=PROFILE_ID)
RULESET = "EN16931_CORE_CII_INVOICE"
SPECIFICATION = "urn:cen.eu:en16931:2017"
SOURCE_SHA256 = "54e0dc6d06cd7f17d268bb9696ff56f58d386ee28961c9bbef0a56718c400c89"
REFERENTIAL = "EN 16931 (CII D16B)"

SR014, DT097, DT037 = "CII-SR-014", "CII-DT-097", "CII-DT-037"
BR02, BR03, BR04, BR05 = "BR-02", "BR-03", "BR-04", "BR-05"

# Lot 2 (ajout) : gardes de cardinalité du bloc de totaux de l'en-tête.
SR477, SR478, SR479 = "CII-SR-477", "CII-SR-478", "CII-SR-479"
SR480, SR481, SR482 = "CII-SR-480", "CII-SR-481", "CII-SR-482"
SR483, SR484, SR485 = "CII-SR-483", "CII-SR-484", "CII-SR-485"
# Lot 3 (ajout) : gardes de cardinalité, suite (même bloc de totaux).
SR486, SR487, SR488 = "CII-SR-486", "CII-SR-487", "CII-SR-488"
SR489, SR490, SR491 = "CII-SR-489", "CII-SR-490", "CII-SR-491"
SR492, SR493, SR494 = "CII-SR-492", "CII-SR-493", "CII-SR-494"
# Lot 4 (ajout) : totaux de la facture — présence (BR-12 à BR-15), puis calculs (BR-CO-10 à BR-CO-15).
BR12, BR13, BR14, BR15 = "BR-12", "BR-13", "BR-14", "BR-15"
CO10, CO11, CO12 = "BR-CO-10", "BR-CO-11", "BR-CO-12"
CO13, CO14, CO15 = "BR-CO-13", "BR-CO-14", "BR-CO-15"
# Lot 5 (ajout) : montant à payer, TVA des ventilations, puis sept règles de listes de codes.
CO16, CO17, S09 = "BR-CO-16", "BR-CO-17", "BR-S-09"
CL01, CL03, CL04, CL14 = "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14"
CL16, CL17, CL18 = "BR-CL-16", "BR-CL-17", "BR-CL-18"
# Lot 6 (ajout) : parties de la facture, puis données des ventilations de TVA.
BR06, BR07, BR08, BR09, BR10, BR11 = "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11"
BR45, BR46, BR47, BR48 = "BR-45", "BR-46", "BR-47", "BR-48"
# Lot 7 (ajout) : lignes de la facture, existence d'une ventilation de TVA, puis TVA au taux normal.
BR16, BR21, BR22, BR23, BR24, BR25, BR26 = "BR-16", "BR-21", "BR-22", "BR-23", "BR-24", "BR-25", "BR-26"
CO18, S01, S02 = "BR-CO-18", "BR-S-01", "BR-S-02"
# Lot 8 (ajout) : remises, puis charges de niveau document, moyens de paiement, base imposable au taux normal.
BR31, BR32, BR33, BR36, BR37, BR38 = "BR-31", "BR-32", "BR-33", "BR-36", "BR-37", "BR-38"
BR49, BR50, S08 = "BR-49", "BR-50", "BR-S-08"
# Identifiants des sept listes de codes de la facture CII (écrits à la main), dans l'ordre des règles.
CII_CODE_LIST_IDS = (
    "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
    "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
    "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
    "EN16931_CII_1_3_16_BR_CL_18_UNCL5305")

# Liste fermée des règles livrées, dans l'ordre d'exécution (écrite à la main).
LOT1_RULE_IDS = (SR014, DT097, DT037, BR02, BR03, BR04, BR05)
LOT2_RULE_IDS = (SR477, SR478, SR479, SR480, SR481, SR482, SR483, SR484, SR485)
# R18, lot 2 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS, sept règles) : les neuf gardes suivent.
LOT3_RULE_IDS = (SR486, SR487, SR488, SR489, SR490, SR491, SR492, SR493, SR494)
GUARD_IDS = LOT2_RULE_IDS + LOT3_RULE_IDS                           # les dix-huit gardes, ordre du fichier source
# R18, lot 3 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS, seize règles) : les neuf gardes du lot 3 suivent.
LOT4_RULE_IDS = (BR12, BR13, BR14, BR15, CO10, CO11, CO12, CO13, CO14, CO15)
# R18, lot 4 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS, vingt-cinq règles) : les dix règles du lot 4 suivent.
LOT5_CODE_LIST_RULE_IDS = (CL01, CL03, CL04, CL14, CL16, CL17, CL18)
LOT5_RULE_IDS = (CO16, CO17, S09) + LOT5_CODE_LIST_RULE_IDS
# R18, lot 5 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS, trente-cinq règles) : les dix règles du lot 5 suivent.
LOT6_RULE_IDS = (BR06, BR07, BR08, BR09, BR10, BR11, BR45, BR46, BR47, BR48)
# R18, lot 6 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + … + LOT5_RULE_IDS, quarante-cinq règles) : les dix règles du lot 6 suivent.
LOT7_RULE_IDS = (BR16, BR21, BR22, BR23, BR24, BR25, BR26, CO18, S01, S02)
# R18, lot 7 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + … + LOT6_RULE_IDS, cinquante-cinq règles) : les dix règles du lot 7 suivent.
LOT8_RULE_IDS = (BR31, BR32, BR33, BR36, BR37, BR38, BR49, BR50, S08)
# R18, lot 8 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + … + LOT7_RULE_IDS, soixante-cinq règles) : les neuf règles du lot 8 suivent.
LOT_RULE_IDS = (LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS + LOT5_RULE_IDS + LOT6_RULE_IDS
                + LOT7_RULE_IDS + LOT8_RULE_IDS)
# R18, lot 2 — attendu actualisé (avant : les sept premiers identifiants seulement).
LOT_IMPLEMENTATION_IDS = (
    "EN16931-CII.CII-SR-014", "EN16931-CII.CII-DT-097", "EN16931-CII.CII-DT-037",
    "EN16931-CII.BR-02", "EN16931-CII.BR-03", "EN16931-CII.BR-04", "EN16931-CII.BR-05",
    "EN16931-CII.CII-SR-477", "EN16931-CII.CII-SR-478", "EN16931-CII.CII-SR-479",
    "EN16931-CII.CII-SR-480", "EN16931-CII.CII-SR-481", "EN16931-CII.CII-SR-482",
    "EN16931-CII.CII-SR-483", "EN16931-CII.CII-SR-484", "EN16931-CII.CII-SR-485",
    # R18, lot 3 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-485, seize identifiants).
    "EN16931-CII.CII-SR-486", "EN16931-CII.CII-SR-487", "EN16931-CII.CII-SR-488",
    "EN16931-CII.CII-SR-489", "EN16931-CII.CII-SR-490", "EN16931-CII.CII-SR-491",
    "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494",
    # R18, lot 4 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-494, vingt-cinq identifiants).
    "EN16931-CII.BR-12", "EN16931-CII.BR-13", "EN16931-CII.BR-14", "EN16931-CII.BR-15",
    "EN16931-CII.BR-CO-10", "EN16931-CII.BR-CO-11", "EN16931-CII.BR-CO-12",
    "EN16931-CII.BR-CO-13", "EN16931-CII.BR-CO-14", "EN16931-CII.BR-CO-15",
    # R18, lot 5 — attendu actualisé (avant : la liste s'arrêtait à BR-CO-15, trente-cinq identifiants).
    "EN16931-CII.BR-CO-16", "EN16931-CII.BR-CO-17", "EN16931-CII.BR-S-09",
    "EN16931-CII.BR-CL-01", "EN16931-CII.BR-CL-03", "EN16931-CII.BR-CL-04", "EN16931-CII.BR-CL-14",
    "EN16931-CII.BR-CL-16", "EN16931-CII.BR-CL-17", "EN16931-CII.BR-CL-18",
    # R18, lot 6 — attendu actualisé (avant : la liste s'arrêtait à BR-CL-18, quarante-cinq identifiants).
    "EN16931-CII.BR-06", "EN16931-CII.BR-07", "EN16931-CII.BR-08", "EN16931-CII.BR-09",
    "EN16931-CII.BR-10", "EN16931-CII.BR-11",
    "EN16931-CII.BR-45", "EN16931-CII.BR-46", "EN16931-CII.BR-47", "EN16931-CII.BR-48",
    # R18, lot 7 — attendu actualisé (avant : la liste s'arrêtait à BR-48, cinquante-cinq identifiants).
    "EN16931-CII.BR-16", "EN16931-CII.BR-21", "EN16931-CII.BR-22", "EN16931-CII.BR-23",
    "EN16931-CII.BR-24", "EN16931-CII.BR-25", "EN16931-CII.BR-26", "EN16931-CII.BR-CO-18",
    "EN16931-CII.BR-S-01", "EN16931-CII.BR-S-02",
    # R18, lot 8 — attendu actualisé (avant : la liste s'arrêtait à BR-S-02, soixante-cinq identifiants).
    "EN16931-CII.BR-31", "EN16931-CII.BR-32", "EN16931-CII.BR-33", "EN16931-CII.BR-36", "EN16931-CII.BR-37",
    "EN16931-CII.BR-38", "EN16931-CII.BR-49", "EN16931-CII.BR-50", "EN16931-CII.BR-S-08")
LOT_SIZE = 74                                                       # R18, lot 8 — avant : 65 (lot 7 — avant : 55 ; lot 6 — avant : 45 ; lot 5 — avant : 35 ; lot 4 — avant : 25 ; lot 3 — avant : 16 ; lot 2 — avant : 7)
# Couverture métier (COV-CII-…) ou complément syntaxique (SYN-CII-…) du référentiel V1.2.5.
LOT_COVERAGE = {
    SR014: "SYN-CII-03", DT097: "SYN-CII-04", DT037: "SYN-CII-05",
    BR02: "COV-CII-02", BR03: "COV-CII-02", BR04: "COV-CII-03", BR05: "COV-CII-04",
    # Lot 2 (ajout) : une garde de cardinalité n'a ni couverture métier ni complément.
    SR477: None, SR478: None, SR479: None, SR480: None, SR481: None, SR482: None, SR483: None, SR484: None,
    SR485: None,
    # Lot 3 (ajout) : neuf gardes de plus, sans couverture métier ni complément.
    SR486: None, SR487: None, SR488: None, SR489: None, SR490: None, SR491: None, SR492: None, SR493: None,
    SR494: None,
    # Lot 4 (ajout) : couvertures métier de la liste fermée du profil (plusieurs règles d'une même couverture
    # ne comptent qu'une fois).
    BR12: "COV-CII-07", BR13: "COV-CII-07", BR14: "COV-CII-07", BR15: "COV-CII-07",
    CO10: "COV-CII-08", CO11: "COV-CII-09", CO12: "COV-CII-09", CO13: "COV-CII-10",
    CO14: "COV-CII-11", CO15: "COV-CII-12",
    # Lot 5 (ajout) : deux couvertures métier (BR-CO-17 et BR-S-09 relèvent de la même) ; une règle de liste de
    # codes n'a ni couverture métier ni complément (None), comme une garde — elle est comptée à part.
    CO16: "COV-CII-13", CO17: "COV-CII-14", S09: "COV-CII-14",
    CL01: None, CL03: None, CL04: None, CL14: None, CL16: None, CL17: None, CL18: None,
    # Lot 6 (ajout) : trois couvertures métier de la liste fermée — vendeur (BR-06, BR-08, BR-09), acheteur (BR-07,
    # BR-10, BR-11), ventilation de TVA (BR-45 à BR-48).
    BR06: "COV-CII-05", BR07: "COV-CII-06", BR08: "COV-CII-05", BR09: "COV-CII-05", BR10: "COV-CII-06",
    BR11: "COV-CII-06", BR45: "COV-CII-15", BR46: "COV-CII-15", BR47: "COV-CII-15", BR48: "COV-CII-15",
    # Lot 7 (ajout) : deux couvertures métier de la liste fermée — lignes de la facture (BR-16, BR-21 à BR-26), TVA au
    # taux normal (BR-S-01, BR-S-02) ; BR-CO-18 relève de la ventilation de TVA (COV-CII-15, déjà comptée au lot 6).
    BR16: "COV-CII-16", BR21: "COV-CII-16", BR22: "COV-CII-16", BR23: "COV-CII-16", BR24: "COV-CII-16",
    BR25: "COV-CII-16", BR26: "COV-CII-16", CO18: "COV-CII-15", S01: "COV-CII-17", S02: "COV-CII-17",
    # Lot 8 (ajout) : trois couvertures métier de la liste fermée — remises (BR-31 à BR-33), charges (BR-36 à BR-38),
    # moyens de paiement (BR-49, BR-50) ; BR-S-08 relève de la TVA au taux normal (COV-CII-17, déjà comptée au lot 7).
    BR31: "COV-CII-18", BR32: "COV-CII-18", BR33: "COV-CII-18", BR36: "COV-CII-19", BR37: "COV-CII-19",
    BR38: "COV-CII-19", BR49: "COV-CII-20", BR50: "COV-CII-20", S08: "COV-CII-17",
}
# Règles du lot arrêtées en amont par la sélection du profil : jamais livrées, jamais évaluées.
# règle -> (identifiant du référentiel, fixtures de preuve : l'assertion officielle y est fausse et la
# sélection les refuse avant tout contrôle).
INTERCEPTED = {
    "BR-01": ("COV-CII-01", ("synthetique/cii_marqueur_vide.xml", "synthetique/cii_marqueur_absent.xml",
                             "synthetique/cii_marqueur_identifiant_absent.xml", "mutations_referentiel/NEG_BR-01.xml")),
    "CII-SR-009": ("SYN-CII-01", ("synthetique/cii_marqueur_parametre_en_double.xml",
                                  "synthetique/cii_marqueur_absent.xml",
                                  "mutations_referentiel/NEG_CII-SR-009.xml")),
    "CII-SR-010": ("SYN-CII-02", ("synthetique/cii_marqueur_identifiant_absent.xml",
                                  "synthetique/cii_marqueur_identifiant_en_double.xml",
                                  "synthetique/cii_marqueur_parametre_en_double.xml",
                                  "mutations_referentiel/NEG_CII-SR-010.xml")),
}

# Assertions officielles du lot, recopiées à la main du fichier source :
# règle -> (ligne de l'assertion, ligne de sa règle de contexte, contexte, test).
ROOT_CONTEXT = "/rsm:CrossIndustryInvoice"
OFFICIAL_ASSERTIONS = {
    "BR-01": (82, 81, ROOT_CONTEXT,
              "normalize-space(rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID) != ''"),
    "BR-02": (83, 81, ROOT_CONTEXT, "normalize-space(rsm:ExchangedDocument/ram:ID) != ''"),
    "BR-03": (84, 81, ROOT_CONTEXT,
              "normalize-space(rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString[@format='102']) != ''"),
    "BR-04": (85, 81, ROOT_CONTEXT, "normalize-space(rsm:ExchangedDocument/ram:TypeCode) != ''"),
    "BR-05": (86, 81, ROOT_CONTEXT,
              "normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/"
              "ram:InvoiceCurrencyCode) != ''"),
    "CII-SR-009": (355, 348, "/rsm:CrossIndustryInvoice/rsm:ExchangedDocumentContext",
                   "count(ram:GuidelineSpecifiedDocumentContextParameter) = 1"),
    "CII-SR-010": (356, 348, "/rsm:CrossIndustryInvoice/rsm:ExchangedDocumentContext",
                   "count(ram:GuidelineSpecifiedDocumentContextParameter/ram:ID) = 1"),
    "CII-SR-014": (362, 360, "/rsm:CrossIndustryInvoice/rsm:ExchangedDocument", "count(ram:TypeCode) = 1"),
    "CII-DT-037": (926, 925, "//ram:*[ends-with(name(), 'TradeTax')]", "not(ram:TypeCode) or (ram:TypeCode = 'VAT')"),
    "CII-DT-097": (988, 987, "//udt:DateTimeString[@format = '102']",
                   r"matches(.,'^\s*(\d{4})(1[0-2]|0[1-9]){1}(3[01]|[12][0-9]|0[1-9]){1}\s*$')"),
}
# Lot 2 (ajout) : les neuf gardes, même règle de contexte (ligne 825), lignes 836 à 844.
SUMMATION_CONTEXT = ("/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
                     "/ram:SpecifiedTradeSettlementHeaderMonetarySummation")
# garde -> (ligne de l'assertion, nom du montant, terme métier établi par le fichier source ou "")
GUARDS = {
    SR477: (836, "LineTotalAmount", "BT-106"), SR478: (837, "ChargeTotalAmount", "BT-108"),
    SR479: (838, "AllowanceTotalAmount", "BT-107"), SR480: (839, "TaxBasisTotalAmount", "BT-109"),
    SR481: (840, "RoundingAmount", "BT-114"), SR482: (841, "GrandTotalAmount", "BT-112"),
    SR483: (842, "InformationAmount", ""), SR484: (843, "TotalPrepaidAmount", "BT-113"),
    SR485: (844, "TotalDiscountAmount", ""),
    # Lot 3 (ajout) : lignes 845 à 853 ; seul le montant à payer a un terme métier établi par le fichier source.
    SR486: (845, "TotalAllowanceChargeAmount", ""), SR487: (846, "DuePayableAmount", "BT-115"),
    SR488: (847, "RetailValueExcludingTaxInformationAmount", ""),
    SR489: (848, "TotalDepositFeeInformationAmount", ""),
    SR490: (849, "ProductValueExcludingTobaccoTaxInformationAmount", ""),
    SR491: (850, "TotalRetailValueInformationAmount", ""), SR492: (851, "GrossLineTotalAmount", ""),
    SR493: (852, "NetLineTotalAmount", ""), SR494: (853, "NetIncludingTaxesLineTotalAmount", ""),
}
OFFICIAL_ASSERTIONS.update({
    rule_id: (line, 825, SUMMATION_CONTEXT, "count(ram:%s) <= 1" % name) for rule_id, (line, name, _bt) in GUARDS.items()})

# Lot 4 (ajout) : dix assertions du pattern « EN16931-CII-Model », recopiées à la main du fichier source.
TOTALS_CONTEXT = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation"                    # ligne 59
SETTLEMENT_PATH = "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
TOTALS_PATH = SETTLEMENT_PATH + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"
VAT_TOTAL_CONTEXT = TOTALS_CONTEXT + "/ram:TaxTotalAmount[@currencyID=" + SETTLEMENT_PATH + "/ram:InvoiceCurrencyCode]"   # ligne 168
OFFICIAL_ASSERTIONS.update({
    BR12: (60, 59, TOTALS_CONTEXT, "(ram:LineTotalAmount)"),
    BR13: (61, 59, TOTALS_CONTEXT, "(ram:TaxBasisTotalAmount)"),
    BR14: (62, 59, TOTALS_CONTEXT, "(ram:GrandTotalAmount)"),
    BR15: (63, 59, TOTALS_CONTEXT, "(ram:DuePayableAmount)"),
    CO10: (65, 59, TOTALS_CONTEXT,
           "xs:decimal(ram:LineTotalAmount) = round(xs:decimal(sum(../../ram:IncludedSupplyChainTradeLineItem/"
           "ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount)) "
           "* xs:decimal(100)) div xs:decimal(100)"),
    CO11: (66, 59, TOTALS_CONTEXT,
           "(not(" + SETTLEMENT_PATH + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=false()])"
           "and not (ram:AllowanceTotalAmount)) or ram:AllowanceTotalAmount = (round(sum(" + SETTLEMENT_PATH
           + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=false()]/ram:ActualAmount[1])"
           "* 10 * 10 ) div 100)"),
    CO12: (67, 59, TOTALS_CONTEXT,
           "(not(" + SETTLEMENT_PATH + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=true()])"
           "and not (ram:ChargeTotalAmount)) or ram:ChargeTotalAmount = (round(sum(" + SETTLEMENT_PATH
           + "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=true()]/ram:ActualAmount[1])"
           "* 10 * 10 ) div 100)"),
    CO13: (68, 59, TOTALS_CONTEXT,
           "(xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1]) - "
           "xs:decimal(ram:AllowanceTotalAmount[1]) + xs:decimal(ram:ChargeTotalAmount[1])) * 10 * 10) div 100)     "
           "or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1]) - "
           "xs:decimal(ram:AllowanceTotalAmount[1])) * 10 * 10) div 100) and not(ram:ChargeTotalAmount))     "
           "or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1]) + "
           "xs:decimal(ram:ChargeTotalAmount[1])) * 10 * 10) div 100) and not(ram:AllowanceTotalAmount))     "
           "or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1])) * 10 * 10) div 100) "
           "and not(ram:ChargeTotalAmount) and not(ram:AllowanceTotalAmount))"),
    CO14: (169, 168, VAT_TOTAL_CONTEXT,
           ". = (round(sum(" + SETTLEMENT_PATH + "/ram:ApplicableTradeTax/ram:CalculatedAmount)*10*10)div 100)"),
    CO15: (96, 81, ROOT_CONTEXT,
           "every $Currency in " + SETTLEMENT_PATH + "/ram:InvoiceCurrencyCode     satisfies     (     (     "
           "count(" + TOTALS_PATH + "/ram:TaxTotalAmount[@currencyID = $Currency]) = 1     and     "
           "xs:decimal((" + TOTALS_PATH + "/ram:GrandTotalAmount)[1])     =     round(     (     "
           "xs:decimal((" + TOTALS_PATH + "/ram:TaxBasisTotalAmount)[1])     +     "
           "xs:decimal((" + TOTALS_PATH + "/ram:TaxTotalAmount[@currencyID = $Currency])[1])     ) * 100     ) div 100     )"
           "     or     (     xs:decimal((" + TOTALS_PATH + "/ram:GrandTotalAmount)[1])     =     "
           "xs:decimal((" + TOTALS_PATH + "/ram:TaxBasisTotalAmount)[1])     )     )"),
})

# Lot 5 (ajout) : trois assertions du pattern « EN16931-CII-Model », recopiées à la main du fichier source.
STANDARD_RATED_CONTEXT = "//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax/ram:CategoryCode[.='S']"   # ligne 299
BREAKDOWN_CONTEXT = "//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"                                # ligne 333
VAT_RATE = ".[normalize-space(upper-case(ram:TypeCode)) = 'VAT']/xs:decimal(ram:RateApplicablePercent)"
OFFICIAL_ASSERTIONS.update({
    CO16: (69, 59, TOTALS_CONTEXT,
           "(xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1]) - "
           "xs:decimal(ram:TotalPrepaidAmount[1]) + xs:decimal(ram:RoundingAmount[1]))     "
           "or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1]) + "
           "xs:decimal(ram:RoundingAmount[1])) and not(ram:TotalPrepaidAmount))     "
           "or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1]) - "
           "xs:decimal(ram:TotalPrepaidAmount[1])) and not(ram:RoundingAmount))     "
           "or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1])) "
           "and not(ram:TotalPrepaidAmount) and not(ram:RoundingAmount))"),
    S09: (301, 299, STANDARD_RATED_CONTEXT,
          "(abs(xs:decimal(../ram:CalculatedAmount)) - 1 < round(abs(xs:decimal(../ram:BasisAmount)) * "
          "../ram:RateApplicablePercent) div 100 ) and (abs(xs:decimal(../ram:CalculatedAmount)) + 1 > "
          "round(abs(xs:decimal(../ram:BasisAmount)) * ../ram:RateApplicablePercent) div 100 )"),
    CO17: (339, 333, BREAKDOWN_CONTEXT,
           "(round(" + VAT_RATE + ") = 0 and (round(xs:decimal(ram:CalculatedAmount)) = 0)) "
           "or (round(" + VAT_RATE + ") != 0 and ((abs(xs:decimal(ram:CalculatedAmount)) - 1 <= "
           "round(abs(xs:decimal(ram:BasisAmount)) * (" + VAT_RATE + " div 100) * 10 * 10) div 100 ) "
           "and (abs(xs:decimal(ram:CalculatedAmount)) + 1 >= round(abs(xs:decimal(ram:BasisAmount)) * "
           "(" + VAT_RATE + " div 100) * 10 * 10) div 100 ))) "
           "or (not(exists(.[normalize-space(upper-case(ram:TypeCode))='VAT']/xs:decimal(ram:RateApplicablePercent))) "
           "and (round(xs:decimal(ram:CalculatedAmount)) = 0))"),
})
# Lot 5 (ajout) : sept assertions du pattern « EN16931-Codes », toutes de la même forme. La liste de chaque test
# officiel est celle du module (cii.CODE_LISTS), dont le nombre de valeurs et l'empreinte sont figés à la main dans
# la section « Lot 5 » (CODE_LIST_FACTS) ; quand le fichier source est présent, le test complet lui est comparé.
CODE_LIST_FRAME = "((not(contains(normalize-space(%s), ' ')) and contains(' %s ', concat(' ', normalize-space(%s), ' '))))"
# règle -> (ligne de l'assertion, ligne de sa règle de contexte, contexte, nœud lu, identifiant de la liste)
CODE_LIST_RULES = {
    CL01: (993, 992, "rsm:ExchangedDocument/ram:TypeCode", ".", CII_CODE_LIST_IDS[0]),
    CL03: (996, 995, "ram:TaxTotalAmount[@currencyID]", "@currencyID", CII_CODE_LIST_IDS[1]),
    CL04: (999, 998, "ram:InvoiceCurrencyCode", ".", CII_CODE_LIST_IDS[2]),
    CL14: (1023, 1022, "ram:CountryID", ".", CII_CODE_LIST_IDS[3]),
    CL16: (1029, 1028, "ram:SpecifiedTradeSettlementPaymentMeans/ram:TypeCode", ".", CII_CODE_LIST_IDS[4]),
    CL17: (1032, 1031, "ram:CategoryTradeTax/ram:CategoryCode", ".", CII_CODE_LIST_IDS[5]),
    CL18: (1035, 1034, "ram:ApplicableTradeTax/ram:CategoryCode", ".", CII_CODE_LIST_IDS[6]),
}
OFFICIAL_ASSERTIONS.update({
    rule_id: (line, context_line, context, CODE_LIST_FRAME % (node, " ".join(cii.CODE_LISTS[list_id]), node))
    for rule_id, (line, context_line, context, node, list_id) in CODE_LIST_RULES.items()})
# Lot 6 (ajout) : dix assertions du pattern « EN16931-CII-Model », recopiées à la main du fichier source.
AGREEMENT_FROM_ROOT = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement"
OFFICIAL_ASSERTIONS.update({
    BR06: (87, 81, ROOT_CONTEXT, "normalize-space(" + AGREEMENT_FROM_ROOT + "/ram:SellerTradeParty/ram:Name) != ''"),
    BR07: (88, 81, ROOT_CONTEXT, "normalize-space(" + AGREEMENT_FROM_ROOT + "/ram:BuyerTradeParty/ram:Name) != ''"),
    BR08: (89, 81, ROOT_CONTEXT, AGREEMENT_FROM_ROOT + "/ram:SellerTradeParty/ram:PostalTradeAddress"),
    BR09: (90, 81, ROOT_CONTEXT,
           "normalize-space(" + AGREEMENT_FROM_ROOT + "/ram:SellerTradeParty/ram:PostalTradeAddress/ram:CountryID) != ''"),
    BR10: (91, 81, ROOT_CONTEXT, AGREEMENT_FROM_ROOT + "/ram:BuyerTradeParty/ram:PostalTradeAddress"),
    BR11: (92, 81, ROOT_CONTEXT,
           "normalize-space(" + AGREEMENT_FROM_ROOT + "/ram:BuyerTradeParty/ram:PostalTradeAddress/ram:CountryID) != ''"),
    BR45: (334, 333, BREAKDOWN_CONTEXT, "(ram:BasisAmount)"),
    BR46: (335, 333, BREAKDOWN_CONTEXT, "(ram:CalculatedAmount)"),
    BR47: (336, 333, BREAKDOWN_CONTEXT, "(.[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)"),
    BR48: (337, 333, BREAKDOWN_CONTEXT,
           "(.[upper-case(ram:TypeCode) = 'VAT']/ram:RateApplicablePercent) or "
           "(.[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode = 'O')"),
})
# Lot 7 (ajout) : dix assertions du pattern « EN16931-CII-Model », recopiées à la main du fichier source.
LINE_CONTEXT = "//ram:IncludedSupplyChainTradeLineItem"                                    # ligne 109
STANDARD_RATED_LINE_CONTEXT = ("//rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem/"
                               "ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode = 'S']"
                               "[upper-case(ram:TypeCode) = 'VAT']")                         # ligne 304
OFFICIAL_ASSERTIONS.update({
    BR16: (93, 81, ROOT_CONTEXT, "//ram:IncludedSupplyChainTradeLineItem"),
    S01: (97, 81, ROOT_CONTEXT,
          "((count(//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S']) + "
          "count(//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])) >=2 or not "
          "(//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])) and      "
          "((count(//ram:CategoryTradeTax[ram:CategoryCode='S']) + "
          "count(//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])) >=2 or not "
          "(//ram:CategoryTradeTax[ram:CategoryCode='S']))"),
    BR21: (110, 109, LINE_CONTEXT, "normalize-space(ram:AssociatedDocumentLineDocument/ram:LineID) != ''"),
    BR22: (111, 109, LINE_CONTEXT, "(ram:SpecifiedLineTradeDelivery/ram:BilledQuantity)"),
    BR23: (112, 109, LINE_CONTEXT, "(ram:SpecifiedLineTradeDelivery/ram:BilledQuantity/@unitCode)"),
    BR24: (113, 109, LINE_CONTEXT,
           "(ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount)"),
    BR25: (114, 109, LINE_CONTEXT, "normalize-space(ram:SpecifiedTradeProduct/ram:Name) != ''"),
    BR26: (115, 109, LINE_CONTEXT, "(ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount)"),
    CO18: (120, 109, LINE_CONTEXT, "//rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"),
    S02: (305, 304, STANDARD_RATED_LINE_CONTEXT,
          "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/"
          "ram:SellerTradeParty/ram:SpecifiedTaxRegistration/ram:ID[@schemeID = ('VA', 'FC')] or "
          "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/"
          "ram:SellerTaxRepresentativeTradeParty/ram:SpecifiedTaxRegistration/ram:ID[@schemeID = 'VA']"),
})
# Lot 8 (ajout) : neuf assertions du pattern « EN16931-CII-Model », recopiées à la main du fichier source.
ALLOWANCE_CONTEXT = ("//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge/ram:ChargeIndicator"
                     "[udt:Indicator='false']")                                                  # ligne 41
CHARGE_CONTEXT = ("//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge/ram:ChargeIndicator"
                  "[udt:Indicator='true']")                                                      # ligne 50
PAYMENT_MEANS_CONTEXT = "//ram:SpecifiedTradeSettlementPaymentMeans"                             # ligne 153
TRANSFER_ACCOUNT_CONTEXT = ("//ram:SpecifiedTradeSettlementPaymentMeans[ram:TypeCode='30' or ram:TypeCode='58']"
                            "/ram:PayeePartyCreditorFinancialAccount")                            # ligne 34
_S08_ITEMS = ("round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
              "/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=%s() and "
              "ram:CategoryTradeTax/ram:CategoryCode='S' and ram:CategoryTradeTax/xs:decimal(ram:RateApplicablePercent)"
              "=$rate]/xs:decimal(ram:ActualAmount[1])) * 10 * 10) div 100")
OFFICIAL_ASSERTIONS.update({
    BR31: (42, 41, ALLOWANCE_CONTEXT, "(../ram:ActualAmount)"),
    BR32: (43, 41, ALLOWANCE_CONTEXT, "(../ram:CategoryTradeTax[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)"),
    BR33: (44, 41, ALLOWANCE_CONTEXT, "(../ram:Reason) or (../ram:ReasonCode)"),
    BR36: (51, 50, CHARGE_CONTEXT, "(../ram:ActualAmount)"),
    BR37: (52, 50, CHARGE_CONTEXT, "(../ram:CategoryTradeTax[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)"),
    BR38: (53, 50, CHARGE_CONTEXT, "(../ram:Reason) or (../ram:ReasonCode)"),
    BR49: (154, 153, PAYMENT_MEANS_CONTEXT, "(ram:TypeCode)"),
    BR50: (35, 34, TRANSFER_ACCOUNT_CONTEXT,
           "normalize-space(ram:IBANID) != '' or normalize-space(ram:ProprietaryID) != ''"),
    S08: (300, 299, STANDARD_RATED_CONTEXT,
          "every $rate in ../ram:RateApplicablePercent/xs:decimal(.) satisfies (../ram:BasisAmount = (round(sum("
          "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem/"
          "ram:SpecifiedLineTradeSettlement[ram:ApplicableTradeTax/ram:CategoryCode = 'S' and "
          "ram:ApplicableTradeTax/xs:decimal(ram:RateApplicablePercent) =$rate]/"
          "ram:SpecifiedTradeSettlementLineMonetarySummation/xs:decimal(ram:LineTotalAmount)) * 10 * 10) div 100 + "
          + _S08_ITEMS % "true" + " - " + _S08_ITEMS % "false" + "))"),
})

CHECKS ={rule_id: function for _impl, rule_id, _cov, function in cii.IMPLEMENTATIONS}
IMPLEMENTATION_OF = {rule_id: implementation_id for implementation_id, rule_id, _c, _f in cii.IMPLEMENTATIONS}

EVALUATED = (cii.SCOPE_EVALUATED, None)
NOT_APPLICABLE = (cii.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
MULTIPLE_VALUES = (cii.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)
UNREADABLE = (cii.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_UNREADABLE_VALUE)                 # lot 4 (ajout)

OFFICIAL_READ = (
    "CII_business_example_01.xml", "CII_example1.xml", "CII_example2.xml", "CII_example3.xml",
    "CII_example3__instantane_cen.xml", "CII_example4.xml", "CII_example5.xml", "CII_example6.xml",
    "CII_example7.xml", "CII_example8.xml", "CII_example9.xml", "XRechnung-O.xml", "huf_example_cii.xml",
)
OFFICIAL_REFUSED = ("CII-BR-CO-10-RoundingIssue.xml", "CII_business_example_02.xml", "CII_business_example_Z.xml")

# Fixture -> (règles en violation, dans l'ordre du rapport ; règles non applicables). Écrit à la main,
# une ligne par fixture qui atteint les règles.
FIXTURE_VIOLATIONS = {
    # ---- BR-02 : numéro de facture
    "cii_r18_br02_numero_vide.xml": ([BR02], []),
    "cii_r18_br02_numero_espaces.xml": ([BR02], []),                    # espaces et retour à la ligne : espaces XML
    "cii_r18_br02_numero_commentaire_seul.xml": ([BR02], []),           # un commentaire n'est pas du texte
    "cii_r18_br02_numero_espace_insecable.xml": ([], []),               # une espace insécable est du contenu
    # ---- BR-03 : date d'émission (la date vide viole aussi CII-DT-097, qui s'exécute avant)
    "cii_r18_br03_date_vide.xml": ([DT097, BR03], []),
    "cii_r18_br03_date_autre_format.xml": ([BR03], []),                 # format 610 : hors du contexte de CII-DT-097
    "cii_r18_br03_date_sans_format.xml": ([BR03], []),
    "cii_r18_br03_format_avec_espace.xml": ([BR03], []),                # « 102 » suivi d'une espace : au caractère près
    "cii_r18_br03_date_heure.xml": ([BR03], []),                        # udt:DateTime au lieu de udt:DateTimeString
    "cii_r18_br03_aucune_date_102.xml": ([BR03], [DT097]),              # aucune date au format 102 : CII-DT-097 sans objet
    # ---- BR-04 et CII-SR-014 : code de type de facture
    "cii_r18_br04_type_absent.xml": ([SR014, BR04], []),                # deux règles, deux constats
    "cii_r18_br04_type_vide.xml": ([BR04], []),                         # une occurrence : CII-SR-014 satisfaite
    "cii_r18_br04_type_espaces.xml": ([BR04], []),
    # ---- BR-05 : devise de la facture
    "cii_r18_br05_devise_absente.xml": ([BR05], []),
    "cii_r18_br05_devise_vide.xml": ([BR05], []),
    # ---- CII-DT-097 : date au format 102
    "cii_r18_dt097_date_avec_tirets.xml": ([DT097], []),
    "cii_r18_dt097_espace_insecable.xml": ([DT097], []),                # « \s » ne désigne que les espaces XML
    "cii_r18_dt097_commentaire_dans_date.xml": ([], []),                # la valeur entière est lue : 20260315
    "cii_r18_dt097_limites_admises.xml": ([], []),                      # huit dates à la limite de la forme admise
    "cii_r18_dt097_dates_partout.xml": ([DT097] * 8, []),               # huit emplacements
    # ---- CII-DT-037 : régime de taxe
    "cii_r18_dt037_regime_autre.xml": ([DT037], []),
    "cii_r18_dt037_regime_minuscules.xml": ([DT037], []),               # « vat » : au caractère près
    "cii_r18_dt037_regime_espaces.xml": ([DT037], []),                  # « VAT » entouré d'espaces
    "cii_r18_dt037_regime_vide.xml": ([DT037], []),
    "cii_r18_dt037_regime_absent.xml": ([], []),                        # not(ram:TypeCode) : assertion vraie
    "cii_r18_dt037_remises_et_autres_elements.xml": ([DT037] * 4, []),
    "cii_r18_dt037_aucun_element_de_taxe.xml": ([], [DT037]),           # aucun élément de taxe : règle sans objet
    # ---- plusieurs erreurs : les sept règles, dans l'ordre de la composition
    "cii_r18_lot1_multi_erreurs.xml": ([SR014, DT097, DT037, BR02, BR03, BR04, BR05], []),
    # ================= LOT 2 — gardes de cardinalité (écrit à la main d'après le texte des assertions) =================
    "cii_r18_sr477_total_lignes_en_double.xml": ([SR477], []),          # deux valeurs différentes
    "cii_r18_sr477_total_lignes_meme_devise.xml": ([SR477], []),        # deux fois la même valeur, même devise
    "cii_r18_sr478_total_charges_en_double.xml": ([SR478], []),
    "cii_r18_sr479_total_remises_en_double.xml": ([SR479], []),
    "cii_r18_sr480_total_hors_tva_deux_devises.xml": ([SR480], []),     # deux devises : deux éléments, garde violée
    "cii_r18_sr481_arrondi_en_double.xml": ([SR481], []),
    "cii_r18_sr482_total_ttc_trois_fois.xml": ([SR482], []),            # trois occurrences : une seule violation
    "cii_r18_sr483_montant_information_en_double.xml": ([SR483], []),
    "cii_r18_sr484_montant_paye_en_double.xml": ([SR484], []),
    "cii_r18_sr485_total_remise_en_double.xml": ([SR485], []),
    "cii_r18_gardes_montants_uniques.xml": ([], []),                    # les neuf montants une fois ; TVA en deux devises
    "cii_r18_gardes_multi_erreurs.xml": (list(LOT2_RULE_IDS), []),      # les neuf gardes, dans l'ordre de la composition
    # R18, lot 3 — attendu actualisé (avant : ([], list(LOT2_RULE_IDS)), neuf gardes sans objet) : les dix-huit gardes.
    "cii_r18_gardes_sans_bloc_de_totaux.xml": ([], list(GUARD_IDS)),       # aucun bloc de totaux : gardes sans objet
    # ================= LOT 3 — gardes de cardinalité, suite (écrit à la main d'après le texte des assertions) =================
    "cii_r18_sr486_montant_en_double.xml": ([SR486], []),
    "cii_r18_sr487_montant_a_payer_en_double.xml": ([SR487], []),       # deux valeurs différentes
    "cii_r18_sr487_montant_a_payer_deux_devises.xml": ([SR487], []),    # deux devises : deux éléments, garde violée
    "cii_r18_sr488_montant_en_double.xml": ([SR488], []),
    "cii_r18_sr489_montant_meme_devise.xml": ([SR489], []),             # deux fois la même valeur, même devise
    "cii_r18_sr490_montant_en_double.xml": ([SR490], []),
    "cii_r18_sr491_montant_trois_fois.xml": ([SR491], []),              # trois occurrences : une seule violation
    "cii_r18_sr492_montant_en_double.xml": ([SR492], []),
    "cii_r18_sr493_montant_en_double.xml": ([SR493], []),
    "cii_r18_sr494_montant_en_double.xml": ([SR494], []),
    "cii_r18_gardes_lot3_multi_erreurs.xml": (list(LOT3_RULE_IDS), []), # les neuf gardes du lot, dans l'ordre de la composition
    "cii_r18_gardes_dix_huit_erreurs.xml": (list(GUARD_IDS), []),       # les dix-huit gardes ; TVA en deux devises, sans garde
    "cii_r18_gardes_dix_huit_montants_uniques.xml": ([], []),           # les dix-huit montants une fois ; TVA en deux devises
    # ---- fixtures de R17 qui atteignent désormais les règles
    "cii_valide_reference.xml": ([], []),
    "cii_donnees_multi_lignes_taux_remises_charges.xml": ([], []),
    "cii_marqueur_commentaire_interne.xml": ([], []),
    "cii_marqueur_processus_et_specification.xml": ([], []),
    # R18, lot 2 — attendus actualisés (avant : ([], []) pour les deux) : ces fixtures portent deux fois le total
    # des lignes et le montant total TTC (et deux fois le montant à payer, dont la garde n'est pas de ce lot).
    # R18, lot 3 — attendu actualisé (avant : ([SR477, SR482], []) pour les deux) : la garde du montant à payer, porté deux fois
    # lui aussi, est livrée — CII-SR-487 s'ajoute ; les fichiers ne sont pas modifiés.
    "cii_montants_repetes_ordre_a.xml": ([SR477, SR482, SR487], []),
    "cii_montants_repetes_ordre_b.xml": ([SR477, SR482, SR487], []),
    # Deux totaux de TVA en deux devises : ce montant n'a pas de garde — aucune violation, à ce lot comme avant.
    "cii_plusieurs_devises_ordre_a.xml": ([], []),
    "cii_plusieurs_devises_ordre_b.xml": ([], []),
    "cii_signes_et_ecritures_decimales.xml": ([], []),
    "cii_bordure_d22b_valide_aussi_d16b.xml": ([], []),
    "cii_dates_formats_divers.xml": ([DT097], []),                      # date d'émission « 2026-03-15 » au format 102
    # ================= LOT 4 — totaux : présence et calculs (écrit à la main d'après le texte des assertions) =================
    # ---- présence : un total absent rend aussi fausses les égalités qui le lisent
    "cii_r18_br12_total_lignes_absent.xml": ([BR12, CO10, CO13], []),
    "cii_r18_br13_total_hors_tva_absent.xml": ([BR13, CO13, CO15], []),
    "cii_r18_br14_total_ttc_absent.xml": ([BR14, CO15], []),
    "cii_r18_br15_montant_a_payer_absent.xml": ([BR15], []),               # aucun calcul du lot ne lit ce montant
    "cii_r18_totaux_tous_nuls.xml": ([], []),                              # un montant nul est présent
    "cii_r18_totaux_bloc_vide.xml": ([BR12, BR13, BR14, BR15, CO10, CO13, CO15], [CO14]),
    # ---- BR-CO-10 : total des lignes
    "cii_r18_brco10_ecart.xml": ([CO10], []),
    "cii_r18_brco10_arrondi_demi_centime.xml": ([], []),                   # 100.125 -> 100.13
    "cii_r18_brco10_arrondi_demi_centime_negatif.xml": ([], []),           # -100.125 -> -100.12 (demi vers +infini)
    "cii_r18_brco10_arrondi_au_centime_inferieur.xml": ([CO10], []),       # 100.12 déclaré pour 100.125
    "cii_r18_brco10_ligne_sans_montant_net.xml": ([], []),
    "cii_r18_brco10_ligne_deux_montants_nets.xml": ([], []),               # 120.00 + 80.00 : tous deux additionnés
    "cii_r18_brco10_aucune_ligne.xml": ([CO10], []),                       # somme d'aucune ligne : zéro
    "cii_r18_brco10_ecart_montants_multiples.xml": ([CO10], []),
    # ---- BR-CO-11 et BR-CO-12 : totaux des remises et des charges
    "cii_r18_brco11_ecart.xml": ([CO11], []),
    "cii_r18_brco11_total_absent_avec_remise.xml": ([CO11], []),
    "cii_r18_brco11_total_sans_remise.xml": ([CO11], []),
    "cii_r18_brco11_12_totaux_nuls_sans_remise_ni_charge.xml": ([], []),
    "cii_r18_brco11_deux_remises_arrondi.xml": ([], []),                   # 5.125 + 5.00 -> 10.13
    "cii_r18_brco11_remise_deux_montants.xml": ([CO11], []),               # seul le premier montant du bloc est lu
    "cii_r18_brco11_12_indicateurs_ecrits_autrement.xml": ([], []),        # 0, « false », 1, « true » avec espaces
    "cii_r18_brco11_12_blocs_sans_indicateur.xml": ([], []),               # ni remise ni charge
    "cii_r18_brco11_remise_de_ligne_non_sommee.xml": ([], []),
    "cii_r18_brco12_ecart.xml": ([CO12], []),
    "cii_r18_brco12_total_absent_avec_charges.xml": ([CO12], []),
    "cii_r18_brco12_total_sans_charge.xml": ([CO12], []),
    # ---- BR-CO-13 : montant total hors TVA, quatre branches
    "cii_r18_brco13_remises_et_charges.xml": ([], []),
    "cii_r18_brco13_ecart_remises_et_charges.xml": ([CO13], []),
    "cii_r18_brco13_remises_seules.xml": ([], []),
    "cii_r18_brco13_ecart_remises_seules.xml": ([CO13], []),
    "cii_r18_brco13_charges_seules.xml": ([], []),
    "cii_r18_brco13_ecart_sans_remise_ni_charge.xml": ([CO13], []),
    "cii_r18_brco13_trois_decimales.xml": ([CO13], []),                    # 200.001 n'égale aucune valeur arrondie
    "cii_r18_totaux_ecritures_decimales_admises.xml": ([], []),            # +200.00, 200.0, 40, « 240.00 », 240.
    "cii_r18_totaux_grands_montants.xml": ([], []),
    # ---- BR-CO-14 : montant total de TVA
    "cii_r18_brco14_ecart.xml": ([CO14], []),
    "cii_r18_brco14_deux_taux.xml": ([], []),
    "cii_r18_brco14_ecart_deux_taux.xml": ([CO14], []),
    "cii_r18_brco14_deux_devises.xml": ([], []),                           # le total en devise de comptabilisation n'est pas contrôlé
    "cii_r18_brco14_deux_totaux_meme_devise.xml": ([CO14, CO15], []),      # chacun est évalué ; BR-CO-15 en exige un seul
    "cii_r18_brco14_total_sans_devise.xml": ([CO15], [CO14]),              # sans attribut de devise : hors contexte
    "cii_r18_brco14_arrondi_demi_centime.xml": ([], []),                   # 20.125 + 20.00 -> 40.13
    "cii_r18_brco14_ventilation_deux_montants.xml": ([], []),              # 30.00 + 10.00 : tous deux additionnés
    # ---- BR-CO-15 : montant total TTC
    "cii_r18_brco15_ecart.xml": ([CO15], []),
    "cii_r18_brco15_ttc_egal_hors_tva.xml": ([], [CO14]),                  # seconde branche : aucun total de TVA
    "cii_r18_brco15_devise_ecrite_autrement.xml": ([CO15], [CO14]),        # « EUR » suivi d'une espace : au caractère près
    # ---- plusieurs erreurs : montant à payer absent et les six calculs en écart
    "cii_r18_lot4_multi_erreurs.xml": ([BR15, CO10, CO11, CO12, CO13, CO14, CO15], []),
}

# R18, lot 4 — attendus actualisés de fixtures existantes (R17, lots 1 à 3 ; fichiers non modifiés). Avant : la
# valeur de la table ci-dessus. Après : les violations du lot 4 s'ajoutent à la fin (ses règles s'exécutent en
# dernier), ses règles sans objet à la suite des autres. fixture -> (violations ajoutées, règles sans objet ajoutées).
LOT4_ADDED = {
    # Aucun bloc de totaux : présence et calculs du bloc sans objet ; BR-CO-15 (contexte : la racine) constate
    # que le montant total TTC et le montant total hors TVA manquent.
    "cii_r18_gardes_sans_bloc_de_totaux.xml": ([CO15], [BR12, BR13, BR14, BR15, CO10, CO11, CO12, CO13, CO14]),
    # Code de devise vide : c'est un code — aucun total de TVA ne lui correspond (BR-CO-14 sans objet, BR-CO-15 violée).
    "cii_r18_br05_devise_vide.xml": ([CO15], [CO14]),
    # Aucun code de devise : BR-CO-14 et BR-CO-15 sans objet.
    "cii_r18_br05_devise_absente.xml": ([], [CO14, CO15]),
    "cii_r18_lot1_multi_erreurs.xml": ([], [CO14, CO15]),
    # Aucune ventilation de TVA : la somme vaut zéro, le total de TVA déclaré (40.00) ne lui est pas égal.
    "cii_r18_dt037_aucun_element_de_taxe.xml": ([CO14], []),
    # Une remise de niveau document, aucun total des remises.
    "cii_r18_dt037_remises_et_autres_elements.xml": ([CO11], []),
}
for _name, (_added, _not_applicable) in LOT4_ADDED.items():
    FIXTURE_VIOLATIONS[_name] = (FIXTURE_VIOLATIONS[_name][0] + _added, FIXTURE_VIOLATIONS[_name][1] + _not_applicable)

# R18, lot 4 (ajout) — règles NON ÉVALUABLES par fixture (motif VALEURS_MULTIPLES) : un opérande gardé du calcul
# figure plusieurs fois dans le bloc de totaux ; aucune occurrence n'est choisie, pas même la première. Avant ce
# lot, aucune fixture lue par le pipeline n'avait de règle non évaluable. Les fichiers ne sont pas modifiés.
NOT_EVALUABLE_RULES = {
    "cii_montants_repetes_ordre_a.xml": [CO10, CO13, CO15],                # total des lignes et total TTC en double
    "cii_montants_repetes_ordre_b.xml": [CO10, CO13, CO15],                # mêmes montants, autre ordre : même résultat
    "cii_r18_sr477_total_lignes_en_double.xml": [CO10, CO13],
    "cii_r18_sr477_total_lignes_meme_devise.xml": [CO10, CO13],
    "cii_r18_sr478_total_charges_en_double.xml": [CO12, CO13],
    "cii_r18_sr479_total_remises_en_double.xml": [CO11, CO13],
    "cii_r18_sr480_total_hors_tva_deux_devises.xml": [CO13, CO15],
    "cii_r18_sr482_total_ttc_trois_fois.xml": [CO15],
    "cii_r18_gardes_multi_erreurs.xml": [CO10, CO11, CO12, CO13, CO15],
    "cii_r18_gardes_dix_huit_erreurs.xml": [CO10, CO11, CO12, CO13, CO15],
}
MULTIPLE_TEXT = "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté"

# ================= LOT 5 — montant à payer, TVA des ventilations, listes de codes =================
# (écrit à la main d'après le texte des assertions, avant toute exécution du pipeline sur les fixtures du lot)
# Fixtures du lot : (règles en violation ; règles sans objet, HORS BR-CL-17 — voir plus bas).
FIXTURE_VIOLATIONS.update({
    # ---- BR-CO-16 : montant à payer, quatre branches, égalités exactes
    "cii_r18_brco16_ecart.xml": ([CO16], []),
    "cii_r18_brco16_trois_decimales.xml": ([CO16], []),                    # 240.001 pour 240.00 : aucun arrondi
    "cii_r18_brco16_acompte.xml": ([], []),
    "cii_r18_brco16_ecart_acompte.xml": ([CO16], []),
    "cii_r18_brco16_arrondi.xml": ([], []),
    "cii_r18_brco16_ecart_arrondi.xml": ([CO16], []),
    "cii_r18_brco16_acompte_et_arrondi.xml": ([], []),
    "cii_r18_brco16_ecart_acompte_et_arrondi.xml": ([CO16], []),
    "cii_r18_brco16_acompte_et_arrondi_nuls.xml": ([], []),                # présents et nuls : mêmes égalités
    # ---- BR-S-09 (bornes strictes) et BR-CO-17 (bornes larges) sur la même ventilation de catégorie S
    "cii_r18_brs09_ecart.xml": ([CO17, S09], []),
    "cii_r18_brs09_ecart_exactement_un.xml": ([S09], []),                  # écart de 1 : admis par BR-CO-17 seule
    "cii_r18_brs09_ecart_inferieur_a_un.xml": ([], []),
    "cii_r18_brs09_arrondi_et_borne.xml": ([S09], []),                     # 0.25 × 10 -> 0.03 ; 1.03 à la borne
    "cii_r18_brs09_montants_negatifs.xml": ([], []),
    "cii_r18_brs09_base_absente.xml": ([CO17, S09], []),
    "cii_r18_brs09_taux_absent.xml": ([CO17, S09], []),
    "cii_r18_brs09_montant_absent.xml": ([CO17, S09], []),
    "cii_r18_brs09_code_s_suivi_d_une_espace.xml": ([CO17], [S09]),        # « S » suivi d'une espace : hors contexte
    # ---- BR-CO-17 : trois branches, ventilations captées par une règle antérieure
    "cii_r18_brco17_deux_bases.xml": ([], []),                             # non évaluables (LOT5_NOT_EVALUABLE)
    "cii_r18_brco17_taux_nul.xml": ([], [S09]),
    "cii_r18_brco17_taux_nul_montant_non_nul.xml": ([CO17], [S09]),
    "cii_r18_brco17_sans_taux.xml": ([], [S09]),
    "cii_r18_brco17_sans_taux_montant_non_nul.xml": ([CO17], [S09]),
    "cii_r18_brco17_categorie_o_captee.xml": ([], [CO17, S09]),            # catégorie O, régime VAT : captée
    "cii_r18_brco17_categorie_l_captee.xml": ([DT037], [CO17, S09]),       # régime « vat » : captée (majuscules)
    "cii_r18_brco17_categorie_o_autre_regime.xml": ([DT037, CO17], [S09]), # régime GST : non captée
    "cii_r18_brco17_deux_ventilations_dont_une_captee.xml": ([], []),
    # ---- listes de codes
    "cii_r18_brcl01_type_hors_liste.xml": ([CL01], []),
    "cii_r18_brcl03_devise_tva_hors_liste.xml": ([CL03], []),
    "cii_r18_brcl04_devise_hors_liste.xml": ([CL03, CL04], []),            # le total de TVA reprend la devise
    "cii_r18_brcl04_devise_hors_liste_sans_total_de_tva.xml": ([CL04], [CO14, S09, CL03]),
    "cii_r18_brcl04_devise_minuscules.xml": ([CL03, CL04], []),
    "cii_r18_brcl14_pays_hors_liste.xml": ([CL14], []),
    "cii_r18_brcl14_pays_vide.xml": ([CL14], []),
    "cii_r18_brcl14_pays_partout.xml": ([CL14] * 3, []),                   # vendeur, acheteur, livraison
    "cii_r18_brcl16_moyens_hors_liste.xml": ([CL16] * 2, []),
    "cii_r18_brcl17_categorie_remise_hors_liste.xml": ([CL17], []),
    "cii_r18_brcl18_categories_hors_liste.xml": ([CL18] * 2, [S09]),       # ligne et ventilation
    "cii_r18_brcl_codes_entoures_d_espaces.xml": ([], []),                 # espaces XML normalisés
    # ---- plusieurs erreurs : les dix règles du lot, dans l'ordre de la composition
    "cii_r18_lot5_multi_erreurs.xml": ([CO16, CO17, S09, CL01, CL03, CL04, CL14, CL16, CL17, CL18], []),
})

# R18, lot 5 — attendus actualisés de fixtures existantes (R17, lots 1 à 4 ; fichiers non modifiés). Avant : la
# valeur des tables ci-dessus. Après : les violations du lot 5 s'ajoutent à la fin (ses règles s'exécutent en
# dernier), ses règles sans objet à la suite des autres. fixture -> (violations ajoutées, règles sans objet
# ajoutées, hors BR-CL-17).
LOT5_ADDED = {
    # Code de type : absent (BR-CL-01 sans objet), vide ou fait d'espaces (un code vide ne figure pas dans la liste).
    "cii_r18_br04_type_absent.xml": ([], [CL01]),
    "cii_r18_br04_type_vide.xml": ([CL01], []),
    "cii_r18_br04_type_espaces.xml": ([CL01], []),
    # Code de devise : absent (BR-CL-04 sans objet), vide.
    "cii_r18_br05_devise_absente.xml": ([], [CL04]),
    "cii_r18_br05_devise_vide.xml": ([CL04], []),
    # Montant à payer ou montant total TTC absent : les quatre branches de BR-CO-16 sont fausses.
    "cii_r18_br14_total_ttc_absent.xml": ([CO16], []),
    "cii_r18_br15_montant_a_payer_absent.xml": ([CO16], []),
    "cii_r18_lot4_multi_erreurs.xml": ([CO16], []),
    "cii_r18_totaux_bloc_vide.xml": ([CO16], [CL03]),                      # aucun total de TVA : BR-CL-03 sans objet
    "cii_r18_gardes_sans_bloc_de_totaux.xml": ([], [CO16, CL03]),          # aucun bloc de totaux
    "cii_r18_brco14_total_sans_devise.xml": ([], [CL03]),                  # total de TVA sans attribut de devise
    # Aucun total de TVA, ventilation au taux 20 dont le montant de TVA est nul : BR-CO-17 et BR-S-09 violées.
    "cii_r18_brco15_ttc_egal_hors_tva.xml": ([CO17, S09], [CL03]),
    # Aucun élément de taxe : ni ventilation, ni code de catégorie d'un élément ram:ApplicableTradeTax.
    "cii_r18_dt037_aucun_element_de_taxe.xml": ([], [CO17, S09, CL18]),
    # Ventilation sans régime « VAT » : son taux n'est pas lu, son montant de TVA (40.00) devrait être nul.
    "cii_r18_dt037_regime_absent.xml": ([CO17], []),
    "cii_r18_dt037_regime_autre.xml": ([CO17], []),
    "cii_r18_dt037_regime_vide.xml": ([CO17], []),
    "cii_r18_lot1_multi_erreurs.xml": ([CO17], [CL01, CL04]),              # régime GST ; type et devise absents
}
for _name, (_added, _not_applicable) in LOT5_ADDED.items():
    FIXTURE_VIOLATIONS[_name] = (FIXTURE_VIOLATIONS[_name][0] + _added, FIXTURE_VIOLATIONS[_name][1] + _not_applicable)

# BR-CL-17 a pour contexte le code de catégorie de TVA d'une remise ou d'une charge (ram:CategoryTradeTax) : elle
# n'a d'objet que pour les fixtures ci-dessous, qui en portent une (écrit à la main) ; pour toutes les autres —
# la facture de référence comprise — elle est sans objet. R18, lot 5 — attendu actualisé (avant : la liste des
# règles sans objet de ces fixtures ne citait pas BR-CL-17). Les règles sans objet sont publiées dans l'ordre de
# la composition : chaque liste est remise dans cet ordre.
WITH_ALLOWANCE_TAX_CATEGORY = (
    "cii_donnees_multi_lignes_taux_remises_charges.xml", "cii_r18_dt037_remises_et_autres_elements.xml",
    "cii_r18_brco11_ecart.xml", "cii_r18_brco11_total_absent_avec_remise.xml",
    "cii_r18_brco11_deux_remises_arrondi.xml", "cii_r18_brco11_remise_deux_montants.xml",
    "cii_r18_brco11_12_indicateurs_ecrits_autrement.xml", "cii_r18_brco11_12_blocs_sans_indicateur.xml",
    "cii_r18_brco12_ecart.xml", "cii_r18_brco12_total_absent_avec_charges.xml",
    "cii_r18_brco13_remises_et_charges.xml", "cii_r18_brco13_ecart_remises_et_charges.xml",
    "cii_r18_brco13_remises_seules.xml", "cii_r18_brco13_ecart_remises_seules.xml",
    "cii_r18_brco13_charges_seules.xml", "cii_r18_lot4_multi_erreurs.xml",
    "cii_r18_brcl17_categorie_remise_hors_liste.xml", "cii_r18_lot5_multi_erreurs.xml",
)
for _name, (_violations, _not_applicable) in FIXTURE_VIOLATIONS.items():
    if _name not in WITH_ALLOWANCE_TAX_CATEGORY:
        _not_applicable = _not_applicable + [CL17]
    FIXTURE_VIOLATIONS[_name] = (_violations, sorted(_not_applicable, key=LOT_RULE_IDS.index))

# R18, lot 5 (ajout) — règles NON ÉVALUABLES du lot (motif VALEURS_MULTIPLES), à la suite de celles du lot 4 :
# BR-CO-16 lorsqu'un de ses quatre opérandes gardés (montant à payer, total TTC, montant déjà payé, arrondi) figure
# plusieurs fois dans le bloc ; BR-CO-17 et BR-S-09 lorsqu'une ventilation porte plusieurs montants de TVA ou
# plusieurs bases imposables. Les fichiers existants ne sont pas modifiés.
LOT5_NOT_EVALUABLE = {
    "cii_montants_repetes_ordre_a.xml": [CO16], "cii_montants_repetes_ordre_b.xml": [CO16],
    "cii_r18_sr481_arrondi_en_double.xml": [CO16], "cii_r18_sr482_total_ttc_trois_fois.xml": [CO16],
    "cii_r18_sr484_montant_paye_en_double.xml": [CO16],
    "cii_r18_sr487_montant_a_payer_en_double.xml": [CO16], "cii_r18_sr487_montant_a_payer_deux_devises.xml": [CO16],
    "cii_r18_gardes_multi_erreurs.xml": [CO16], "cii_r18_gardes_lot3_multi_erreurs.xml": [CO16],
    "cii_r18_gardes_dix_huit_erreurs.xml": [CO16],
    "cii_r18_brco14_ventilation_deux_montants.xml": [CO17, S09],          # 30.00 + 10.00 dans la même ventilation
    "cii_r18_brco17_deux_bases.xml": [CO17, S09],
}
for _name, _rules in LOT5_NOT_EVALUABLE.items():
    NOT_EVALUABLE_RULES[_name] = NOT_EVALUABLE_RULES.get(_name, []) + _rules
# Occurrences multiples d'une donnée du lot : refusées par la structure D16B, avant toute règle.
STOPPED_BY_STRUCTURE = (
    "cii_r18_br02_numero_en_double.xml", "cii_r18_br03_deux_dates_emission.xml",
    "cii_r18_br05_devise_en_double.xml", "cii_structure_type_en_double.xml",
    # Lot 2 (ajout) : un montant vide n'est pas un décimal — refusé par la structure avant toute garde.
    "cii_r18_gardes_montant_vide.xml",
    # Lot 3 (ajout) : même cas sur le montant à payer.
    "cii_r18_gardes_montant_a_payer_vide.xml",
)

# ================= LOT 6 — parties de la facture, données des ventilations de TVA =================
# (écrit à la main d'après le texte des assertions, avant toute exécution du pipeline sur les fixtures du lot)
# Fixtures du lot : (règles en violation ; règles sans objet, dans l'ordre de la composition — BR-CL-17 comprise :
# aucune de ces fixtures ne porte de remise ni de charge).
FIXTURE_VIOLATIONS.update({
    # ---- BR-06 et BR-07 : nom du vendeur, nom de l'acheteur
    "cii_r18_br06_nom_vendeur_absent.xml": ([BR06], [CL17]),
    "cii_r18_br06_nom_vendeur_vide.xml": ([BR06], [CL17]),
    "cii_r18_br06_nom_vendeur_espaces.xml": ([BR06], [CL17]),                # espace, tabulation, retour à la ligne
    "cii_r18_br06_nom_vendeur_commentaire_seul.xml": ([BR06], [CL17]),       # un commentaire n'est pas du texte
    "cii_r18_br06_nom_vendeur_espace_insecable.xml": ([], [CL17]),           # une espace insécable est du contenu
    "cii_r18_br06_nom_vendeur_coupe_par_commentaire.xml": ([], [CL17]),      # la valeur entière est lue
    "cii_r18_br07_nom_acheteur_absent.xml": ([BR07], [CL17]),
    "cii_r18_br07_nom_acheteur_vide.xml": ([BR07], [CL17]),
    # ---- BR-08 à BR-11 : adresse postale et code de pays (une adresse absente n'a pas de code de pays)
    "cii_r18_br08_adresse_vendeur_absente.xml": ([BR08, BR09], [CL17]),
    "cii_r18_br08_adresse_vendeur_vide.xml": ([BR09], [CL17]),               # présente, même vide : BR-08 satisfaite
    "cii_r18_br08_adresse_du_representant_fiscal_seule.xml": ([BR08, BR09], [CL17]),   # autre partie : ne compte pas
    "cii_r18_br09_pays_vendeur_absent.xml": ([BR09], [CL17]),
    "cii_r18_br09_pays_vendeur_espaces.xml": ([CL14, BR09], [CL17]),         # code vide : hors liste et non renseigné
    "cii_r18_br10_adresse_acheteur_absente.xml": ([BR10, BR11], [CL17]),
    "cii_r18_br10_adresse_de_livraison_seule.xml": ([BR10, BR11], [CL17]),   # adresse de livraison : autre partie
    "cii_r18_br11_pays_acheteur_absent.xml": ([BR11], [CL17]),
    "cii_r18_br11_pays_acheteur_vide.xml": ([CL14, BR11], [CL17]),
    "cii_r18_br06_08_09_vendeur_absent.xml": ([BR06, BR08, BR09], [CL17]),   # partie absente : ses trois règles
    "cii_r18_br07_10_11_acheteur_absent.xml": ([BR07, BR10, BR11], [CL17]),
    # ---- BR-45 à BR-48 : données de chaque ventilation de TVA
    "cii_r18_br45_base_absente.xml": ([BR45], [S09, CL17]),                  # catégorie Z, taux 0, montant nul
    "cii_r18_br46_montant_absent.xml": ([CO17, BR46], [S09, CL17]),          # BR-CO-17 lit le montant absent
    "cii_r18_br46_montant_absent_deux_bases.xml": ([BR46], [CL17]),          # BR-CO-17, BR-S-09 non évaluables
    "cii_r18_br47_categorie_absente.xml": ([BR47], [S09, CL17]),
    "cii_r18_br47_48_regime_minuscules_admis.xml": ([DT037], [CL17]),        # upper-case('vat') = 'VAT'
    "cii_r18_br47_48_deux_ventilations.xml": ([BR47, BR48], [CL17]),         # seconde ventilation : ni catégorie, ni taux
    "cii_r18_br48_taux_absent_categorie_o_espace.xml": ([BR48], [S09, CL17]),          # « O » suivi d'une espace
    "cii_r18_br48_taux_absent_categorie_o_minuscule.xml": ([CL18, BR48], [S09, CL17]),
    "cii_r18_br45_48_categorie_o_captee_incomplete.xml": ([], [CO17, S09, CL17, BR45, BR46, BR47, BR48]),
    # ---- plusieurs erreurs : les dix règles du lot, et BR-CO-17 (montant de TVA absent)
    "cii_r18_lot6_multi_erreurs.xml": ([CO17] + list(LOT6_RULE_IDS), [S09, CL14, CL17]),
})

# R18, lot 6 — attendus actualisés de fixtures existantes (lots 1 et 5 ; fichiers non modifiés). Avant : la valeur
# des tables ci-dessus. Après : les violations du lot 6 s'ajoutent à la fin (ses règles s'exécutent en dernier), ses
# règles sans objet sont remises dans l'ordre de la composition. fixture -> (violations ajoutées, sans objet ajoutées).
LOT6_ADDED = {
    # Code de pays du vendeur vide : BR-CL-14 (code vide, hors liste) et BR-09 (non renseigné).
    "cii_r18_brcl14_pays_vide.xml": ([BR09], []),
    # Ventilation sans base, sans montant de TVA, sans taux (catégorie S, ou E sans taux).
    "cii_r18_brs09_base_absente.xml": ([BR45], []),
    "cii_r18_brs09_montant_absent.xml": ([BR46], []),
    "cii_r18_brs09_taux_absent.xml": ([BR48], []),
    "cii_r18_brco17_sans_taux.xml": ([BR48], []),
    "cii_r18_brco17_sans_taux_montant_non_nul.xml": ([BR48], []),
    # Régime GST, absent, vide ou « VAT » entouré d'espaces (upper-case ne les retire pas) : la ventilation n'est pas
    # retenue comme ventilation de TVA — BR-47 et BR-48 violées.
    "cii_r18_brco17_categorie_o_autre_regime.xml": ([BR47, BR48], []),
    "cii_r18_dt037_regime_absent.xml": ([BR47, BR48], []),
    "cii_r18_dt037_regime_autre.xml": ([BR47, BR48], []),
    "cii_r18_dt037_regime_espaces.xml": ([BR47, BR48], []),
    "cii_r18_dt037_regime_vide.xml": ([BR47, BR48], []),
    "cii_r18_lot1_multi_erreurs.xml": ([BR47, BR48], []),
    # Aucune ventilation, ou unique ventilation captée par une règle antérieure : BR-45 à BR-48 sans objet.
    "cii_r18_dt037_aucun_element_de_taxe.xml": ([], [BR45, BR46, BR47, BR48]),
    "cii_r18_brco17_categorie_o_captee.xml": ([], [BR45, BR46, BR47, BR48]),
    "cii_r18_brco17_categorie_l_captee.xml": ([], [BR45, BR46, BR47, BR48]),
}
for _name, (_added, _not_applicable) in LOT6_ADDED.items():
    FIXTURE_VIOLATIONS[_name] = (FIXTURE_VIOLATIONS[_name][0] + _added,
                                 sorted(FIXTURE_VIOLATIONS[_name][1] + _not_applicable, key=LOT_RULE_IDS.index))
# R18, lot 6 (ajout) — règles NON ÉVALUABLES : aucune règle du lot ne l'est sur un document lu (le schéma n'admet
# qu'une occurrence de chaque donnée qu'elles lisent) ; une fixture du lot rend non évaluables deux règles du lot 5.
LOT6_NOT_EVALUABLE = {"cii_r18_br46_montant_absent_deux_bases.xml": [CO17, S09]}
for _name, _rules in LOT6_NOT_EVALUABLE.items():
    NOT_EVALUABLE_RULES[_name] = NOT_EVALUABLE_RULES.get(_name, []) + _rules
# Lot 6 (ajout) : occurrences multiples d'une donnée du lot (deux noms, deux acheteurs, deux adresses, deux codes de
# pays, deux régimes, deux taux) et taux vide : refusés par la structure D16B, avant toute règle.
STOPPED_BY_STRUCTURE = STOPPED_BY_STRUCTURE + (
    "cii_r18_br06_deux_noms_vendeur.xml", "cii_r18_br07_deux_acheteurs.xml", "cii_r18_br08_deux_adresses_vendeur.xml",
    "cii_r18_br09_deux_codes_pays_vendeur.xml", "cii_r18_br47_deux_regimes.xml", "cii_r18_br48_taux_vide.xml",
    "cii_r18_br48_deux_taux.xml",
)

# ================= LOT 7 — lignes de la facture, TVA au taux normal =================
# (écrit à la main d'après le texte des assertions, avant toute exécution du pipeline sur les fixtures du lot)
# Fixtures du lot : (règles en violation ; règles sans objet, dans l'ordre de la composition).
LINE_RULES = [BR21, BR22, BR23, BR24, BR25, BR26]
NO_BREAKDOWN = [CO17, S09, CL17, BR45, BR46, BR47, BR48]
FIXTURE_VIOLATIONS.update({
    # ---- BR-16 : aucune ligne — les règles de ligne, BR-CO-18 et BR-S-02 sont sans objet
    "cii_r18_br16_aucune_ligne.xml": ([BR16], [CL17] + LINE_RULES + [CO18, S02]),
    # ---- BR-21 : identifiant de chaque ligne
    "cii_r18_br21_identifiant_absent.xml": ([BR21], [CL17]),
    "cii_r18_br21_identifiant_vide.xml": ([BR21], [CL17]),
    "cii_r18_br21_identifiant_espaces.xml": ([BR21], [CL17]),               # espace, tabulation, retour à la ligne
    "cii_r18_br21_identifiant_espace_insecable.xml": ([], [CL17]),          # une espace insécable est du contenu
    "cii_r18_br21_identifiant_coupe_par_commentaire.xml": ([], [CL17]),     # la valeur entière est lue
    "cii_r18_br21_seconde_ligne_sans_identifiant.xml": ([BR21], [CL17]),
    # ---- BR-22 et BR-23 : quantité facturée et son unité (sans quantité, l'attribut n'existe pas)
    "cii_r18_br22_quantite_absente.xml": ([BR22, BR23], [CL17]),
    "cii_r18_br22_livraison_absente.xml": ([BR22, BR23], [CL17]),
    "cii_r18_br22_quantite_nulle.xml": ([], [CL17]),                        # une quantité nulle est présente
    "cii_r18_br23_unite_absente.xml": ([BR23], [CL17]),
    "cii_r18_br23_unite_vide.xml": ([], [CL17]),                            # attribut présent, même vide : il existe
    "cii_r18_br23_autre_attribut_seul.xml": ([BR23], [CL17]),               # unitCodeListID ne remplace pas unitCode
    # ---- BR-24 : montant net de chaque ligne (totaux de la facture cohérents avec zéro)
    "cii_r18_br24_montant_net_absent.xml": ([BR24], [CL17]),
    "cii_r18_br24_bloc_de_totaux_de_ligne_absent.xml": ([BR24], [CL17]),
    "cii_r18_br24_montant_net_nul.xml": ([], [CL17]),
    # ---- BR-25 : nom de l'article (deux noms : non évaluable, voir LOT7_NOT_EVALUABLE)
    "cii_r18_br25_produit_absent.xml": ([BR25], [CL17]),
    "cii_r18_br25_nom_absent.xml": ([BR25], [CL17]),
    "cii_r18_br25_nom_vide.xml": ([BR25], [CL17]),
    "cii_r18_br25_nom_commentaire_seul.xml": ([BR25], [CL17]),
    "cii_r18_br25_nom_espace_insecable.xml": ([], [CL17]),
    "cii_r18_br25_deux_noms_ordre_a.xml": ([], [CL17]),
    "cii_r18_br25_deux_noms_ordre_b.xml": ([], [CL17]),
    # ---- BR-26 : prix net de l'article
    "cii_r18_br26_prix_net_absent.xml": ([BR26], [CL17]),
    "cii_r18_br26_accord_de_ligne_absent.xml": ([BR26], [CL17]),
    "cii_r18_br26_prix_brut_seul.xml": ([BR26], [CL17]),                    # le prix brut ne remplace pas le prix net
    # ---- BR-CO-18 : au moins une ventilation (une violation par document)
    "cii_r18_brco18_aucune_ventilation.xml": ([CO18], NO_BREAKDOWN + [S02]),
    "cii_r18_brco18_deux_lignes_aucune_ventilation.xml": ([CO18], NO_BREAKDOWN + [S02]),
    # ---- BR-S-01 : à la lettre (deux éléments S suffisent ; un seul sens ; aucun filtre de régime)
    "cii_r18_brs01_ligne_s_sans_ventilation_s.xml": ([S01], [S09, CL17]),
    "cii_r18_brs01_deux_lignes_s_sans_ventilation_s.xml": ([], [S09, CL17]),
    "cii_r18_brs01_remise_s_sans_ventilation_s.xml": ([S01], [S09, S02]),
    "cii_r18_brs01_ligne_et_remise_s_sans_ventilation_s.xml": ([S01], [S09]),
    "cii_r18_brs01_ventilation_s_sans_ligne_s.xml": ([], [CL17, S02]),
    # La ventilation S satisfait BR-S-01 ; la seconde ventilation, sans code de catégorie, ne viole que BR-47.
    "cii_r18_brs01_ventilation_s_et_ventilation_sans_categorie.xml": ([BR47], [CL17]),
    "cii_r18_brs01_ligne_s_autre_regime.xml": ([DT037, S01], [S09, CL17, S02]),
    # ---- BR-S-02 : identifiant fiscal du vendeur (code de schéma au caractère près ; une violation par document)
    "cii_r18_brs02_aucun_identifiant.xml": ([S02], [CL17]),
    "cii_r18_brs02_schema_autre.xml": ([S02], [CL17]),
    "cii_r18_brs02_sans_schema.xml": ([S02], [CL17]),
    "cii_r18_brs02_schema_minuscules.xml": ([S02], [CL17]),
    "cii_r18_brs02_identifiant_fiscal_fc.xml": ([], [CL17]),
    "cii_r18_brs02_identifiant_va_vide.xml": ([], [CL17]),
    "cii_r18_brs02_representant_va.xml": ([], [CL17]),
    "cii_r18_brs02_representant_fc.xml": ([S02], [CL17]),                   # seul « VA » est admis pour le représentant
    "cii_r18_brs02_deux_lignes.xml": ([S02], [CL17]),
    "cii_r18_brs02_regime_minuscules.xml": ([DT037, S02], [CL17]),          # upper-case('vat') = 'VAT'
    "cii_r18_brs02_regime_espaces.xml": ([DT037], [CL17, S02]),             # « VAT » entouré d'espaces : hors contexte
    "cii_r18_brs02_ligne_sans_regime.xml": ([], [CL17, S02]),
    # ---- plusieurs erreurs : neuf règles du lot
    "cii_r18_lot7_multi_erreurs.xml": (LINE_RULES + [CO18, S01, S02], NO_BREAKDOWN),
})

# R18, lot 7 — attendus actualisés de fixtures existantes (lots 1, 4, 5 et 6 ; fichiers non modifiés). Avant : la valeur
# des tables ci-dessus. Après : les violations du lot 7 s'ajoutent à la fin (ses règles s'exécutent en dernier), ses
# règles sans objet sont remises dans l'ordre de la composition. fixture -> (violations ajoutées, sans objet ajoutées).
_NO_STANDARD_RATED_LINE = ([], [S02])            # aucune ligne de catégorie S au régime VAT : BR-S-02 sans objet
LOT7_ADDED = {
    # Ligne de catégorie S, vendeur absent : aucun identifiant fiscal du vendeur.
    "cii_r18_br06_08_09_vendeur_absent.xml": ([S02], []),
    # Ligne de catégorie S, aucune ventilation dont le code vaut exactement « S » (code absent ; « S » suivi d'une espace).
    "cii_r18_br47_categorie_absente.xml": ([S01], []),
    "cii_r18_brs09_code_s_suivi_d_une_espace.xml": ([S01], []),
    # Aucune ligne : BR-16 violée, les règles de ligne, BR-CO-18 et BR-S-02 sans objet.
    "cii_r18_brco10_aucune_ligne.xml": ([BR16], LINE_RULES + [CO18, S02]),
    # Une ligne sans montant net.
    "cii_r18_brco10_ecart_montants_multiples.xml": ([BR24], []),
    "cii_r18_brco10_ligne_sans_montant_net.xml": ([BR24], []),
    # Aucune ventilation de TVA ; la ligne n'a pas d'indication de TVA (BR-S-02 sans objet).
    "cii_r18_dt037_aucun_element_de_taxe.xml": ([CO18], [S02]),
    # Aucune ligne de catégorie S au régime VAT (catégories Z, E, L, M, O, codes hors liste ou écrits autrement,
    # régime absent) : BR-S-02 sans objet.
    **{name: _NO_STANDARD_RATED_LINE for name in (
        "cii_r18_br45_48_categorie_o_captee_incomplete.xml", "cii_r18_br45_base_absente.xml",
        "cii_r18_br46_montant_absent.xml", "cii_r18_br48_taux_absent_categorie_o_espace.xml",
        "cii_r18_br48_taux_absent_categorie_o_minuscule.xml", "cii_r18_brcl04_devise_hors_liste_sans_total_de_tva.xml",
        "cii_r18_brcl18_categories_hors_liste.xml", "cii_r18_brcl_codes_entoures_d_espaces.xml",
        "cii_r18_brco17_categorie_l_captee.xml", "cii_r18_brco17_categorie_o_autre_regime.xml",
        "cii_r18_brco17_categorie_o_captee.xml", "cii_r18_brco17_sans_taux.xml",
        "cii_r18_brco17_sans_taux_montant_non_nul.xml", "cii_r18_brco17_taux_nul.xml",
        "cii_r18_brco17_taux_nul_montant_non_nul.xml", "cii_r18_dt037_regime_absent.xml",
        "cii_r18_lot5_multi_erreurs.xml", "cii_r18_lot6_multi_erreurs.xml")},
}
for _name, (_added, _not_applicable) in LOT7_ADDED.items():
    FIXTURE_VIOLATIONS[_name] = (FIXTURE_VIOLATIONS[_name][0] + _added,
                                 sorted(FIXTURE_VIOLATIONS[_name][1] + _not_applicable, key=LOT_RULE_IDS.index))
# R18, lot 7 (ajout) — règles NON ÉVALUABLES : le schéma admet plusieurs noms d'article dans une ligne — BR-25 n'y est
# pas évaluable (deux ordres). Aucune autre règle du lot ne l'est sur un document lu.
LOT7_NOT_EVALUABLE = {"cii_r18_br25_deux_noms_ordre_a.xml": [BR25], "cii_r18_br25_deux_noms_ordre_b.xml": [BR25]}
# Lot 7 (ajout) : fixtures du lot qui portent une remise dont la catégorie de TVA est déclarée (BR-CL-17 y a un objet).
LOT7_WITH_ALLOWANCE_TAX_CATEGORY = ("cii_r18_brs01_remise_s_sans_ventilation_s.xml",
                                    "cii_r18_brs01_ligne_et_remise_s_sans_ventilation_s.xml")
for _name, _rules in LOT7_NOT_EVALUABLE.items():
    NOT_EVALUABLE_RULES[_name] = NOT_EVALUABLE_RULES.get(_name, []) + _rules
# Lot 7 (ajout) : occurrences multiples ou valeurs refusées par la structure D16B, avant toute règle.
STOPPED_BY_STRUCTURE = STOPPED_BY_STRUCTURE + (
    "cii_r18_br21_deux_identifiants.xml", "cii_r18_br22_quantite_vide.xml", "cii_r18_br22_deux_quantites.xml",
    "cii_r18_br26_prix_net_sans_montant.xml", "cii_r18_brs02_deux_regimes_ligne.xml",
    "cii_r18_brs02_deux_categories_ligne.xml",
)

# ================= LOT 8 — remises et charges de niveau document, moyens de paiement, base au taux normal ==========
# (écrit à la main d'après le texte des assertions, avant toute exécution du pipeline sur les fixtures du lot)
ALLOWANCE_RULES, CHARGE_RULES = [BR31, BR32, BR33], [BR36, BR37, BR38]
DOCUMENT_LEVEL_RULES = ALLOWANCE_RULES + CHARGE_RULES
# R18, lot 8 — attendus actualisés de fixtures existantes (fichiers non modifiés). Avant : la valeur des tables
# ci-dessus. Après : les règles du lot 8 sans objet sont ajoutées, dans l'ordre de la composition ; ses violations
# s'ajoutent à la fin (ses règles s'exécutent en dernier).
# BR-31 à BR-33 (resp. BR-36 à BR-38) n'ont d'objet que pour les fixtures qui portent une remise (resp. une charge) de
# niveau document dont l'indicateur est écrit exactement « false » (resp. « true ») ; pour toutes les autres — la
# facture de référence comprise, et les fixtures dont l'indicateur est écrit « 0 », « 1 », entouré d'espaces ou avec
# udt:IndicatorString, ou dont la remise est de ligne — elles sont sans objet.
LOT8_DOCUMENT_ALLOWANCES = (
    "cii_donnees_multi_lignes_taux_remises_charges.xml", "cii_r18_brco13_remises_et_charges.xml",
    "cii_r18_brco13_ecart_remises_et_charges.xml", "cii_r18_lot4_multi_erreurs.xml",
    "cii_r18_brcl17_categorie_remise_hors_liste.xml", "cii_r18_brco11_deux_remises_arrondi.xml",
    "cii_r18_brco11_ecart.xml", "cii_r18_brco11_remise_deux_montants.xml", "cii_r18_brco11_total_absent_avec_remise.xml",
    "cii_r18_brco13_ecart_remises_seules.xml", "cii_r18_brco13_remises_seules.xml",
    "cii_r18_brs01_ligne_et_remise_s_sans_ventilation_s.xml", "cii_r18_brs01_remise_s_sans_ventilation_s.xml",
    "cii_r18_dt037_remises_et_autres_elements.xml", "cii_r18_lot5_multi_erreurs.xml",
)
LOT8_DOCUMENT_CHARGES = (
    "cii_donnees_multi_lignes_taux_remises_charges.xml", "cii_r18_brco13_remises_et_charges.xml",
    "cii_r18_brco13_ecart_remises_et_charges.xml", "cii_r18_lot4_multi_erreurs.xml",
    "cii_r18_brco12_ecart.xml", "cii_r18_brco12_total_absent_avec_charges.xml", "cii_r18_brco13_charges_seules.xml",
)
_S08_NOT_APPLICABLE = ([], [S08])        # aucune ventilation de catégorie exactement « S »
LOT8_ADDED = {
    # BR-S-08 violée : la base imposable de la ventilation « S » au taux 20 diffère de la somme recalculée —
    #   aucune ligne (ventilation sans origine) ;
    "cii_r18_br16_aucune_ligne.xml": ([S08], []), "cii_r18_brco10_aucune_ligne.xml": ([S08], []),
    "cii_r18_brs01_ventilation_s_sans_ligne_s.xml": ([S08], []),
    #   la ligne « S » n'a pas de montant net, ou un montant nul ;
    "cii_r18_br24_bloc_de_totaux_de_ligne_absent.xml": ([S08], []), "cii_r18_br24_montant_net_absent.xml": ([S08], []),
    "cii_r18_br24_montant_net_nul.xml": ([S08], []),
    #   catégorie de ligne écrite autrement que « S » (aucune ligne retenue) ;
    "cii_r18_brcl_codes_entoures_d_espaces.xml": ([S08], [BR50]),          # code « 30 » entouré d'espaces : BR-50 sans objet
    #   base qui ne suit pas le montant de la ligne, ni les remises ou charges « S » au taux 20 ;
    "cii_r18_brco10_arrondi_au_centime_inferieur.xml": ([S08], []), "cii_r18_brco10_ecart.xml": ([S08], []),
    "cii_r18_brcl17_categorie_remise_hors_liste.xml": ([S08], []),     # la remise n'est pas de catégorie « S »
    "cii_r18_brco11_ecart.xml": ([S08], []), "cii_r18_brco11_remise_deux_montants.xml": ([S08], []),
    "cii_r18_brco11_total_absent_avec_remise.xml": ([S08], []), "cii_r18_brco11_total_sans_remise.xml": ([S08], []),
    "cii_r18_brco12_ecart.xml": ([S08], []), "cii_r18_brco12_total_absent_avec_charges.xml": ([S08], []),
    "cii_r18_brco12_total_sans_charge.xml": ([S08], []),
    #   deux ventilations « S » au taux 20 (100.00 chacune) : chacune est comparée à toute la somme (200.00).
    "cii_r18_brco14_arrondi_demi_centime.xml": ([S08, S08], []),
    #   base absente.
    "cii_r18_brs09_base_absente.xml": ([S08], []),
    # Ventilation « S » sans origine ; moyen de paiement de code hors liste : BR-50 sans objet.
    "cii_r18_lot5_multi_erreurs.xml": ([S08], [BR50]),
    # BR-32 : la catégorie de TVA de la remise (régime « TVA ») n'est pas rattachée au régime de la TVA.
    "cii_r18_dt037_remises_et_autres_elements.xml": ([BR32], []),
    # Moyens de paiement de codes hors du filtre « 30 » ou « 58 » : BR-50 sans objet.
    "cii_r18_brcl16_moyens_hors_liste.xml": ([], [BR50]),
    # Aucune ventilation dont le code de catégorie vaut exactement « S » : BR-S-08 sans objet.
    **{name: _S08_NOT_APPLICABLE for name in (
        "cii_r18_br45_48_categorie_o_captee_incomplete.xml", "cii_r18_br45_base_absente.xml",
        "cii_r18_br46_montant_absent.xml", "cii_r18_br47_categorie_absente.xml",
        "cii_r18_br48_taux_absent_categorie_o_espace.xml", "cii_r18_br48_taux_absent_categorie_o_minuscule.xml",
        "cii_r18_brcl04_devise_hors_liste_sans_total_de_tva.xml", "cii_r18_brcl18_categories_hors_liste.xml",
        "cii_r18_brco17_categorie_l_captee.xml", "cii_r18_brco17_categorie_o_autre_regime.xml",
        "cii_r18_brco17_categorie_o_captee.xml", "cii_r18_brco17_sans_taux.xml",
        "cii_r18_brco17_sans_taux_montant_non_nul.xml", "cii_r18_brco17_taux_nul.xml",
        "cii_r18_brco17_taux_nul_montant_non_nul.xml", "cii_r18_brco18_aucune_ventilation.xml",
        "cii_r18_brco18_deux_lignes_aucune_ventilation.xml", "cii_r18_brs01_deux_lignes_s_sans_ventilation_s.xml",
        "cii_r18_brs01_ligne_s_autre_regime.xml", "cii_r18_brs01_ligne_s_sans_ventilation_s.xml",
        "cii_r18_brs09_code_s_suivi_d_une_espace.xml", "cii_r18_dt037_aucun_element_de_taxe.xml",
        "cii_r18_lot6_multi_erreurs.xml", "cii_r18_lot7_multi_erreurs.xml",
        "cii_r18_brs01_ligne_et_remise_s_sans_ventilation_s.xml", "cii_r18_brs01_remise_s_sans_ventilation_s.xml")},
}
for _name, (_violations, _not_applicable) in list(FIXTURE_VIOLATIONS.items()):
    _added, _added_na = LOT8_ADDED.get(_name, ([], []))
    _na = list(_added_na)
    if _name not in LOT8_DOCUMENT_ALLOWANCES:
        _na += ALLOWANCE_RULES
    if _name not in LOT8_DOCUMENT_CHARGES:
        _na += CHARGE_RULES
    FIXTURE_VIOLATIONS[_name] = (_violations + _added, sorted(_not_applicable + _na, key=LOT_RULE_IDS.index))
# R18, lot 8 (ajout) — règles NON ÉVALUABLES : BR-S-08 lorsqu'une ventilation « S » porte plusieurs bases imposables
# (écart déclaré : la comparaison générale serait vraie si l'une d'elles convenait) ou qu'une ligne retenue porte
# plusieurs montants nets dans son bloc de totaux (à la lettre : erreur de type).
LOT8_NOT_EVALUABLE = {
    "cii_r18_br46_montant_absent_deux_bases.xml": [S08], "cii_r18_brco17_deux_bases.xml": [S08],
    "cii_r18_brco10_ecart_montants_multiples.xml": [S08], "cii_r18_brco10_ligne_deux_montants_nets.xml": [S08],
}
# Fixtures du lot 8 : (règles en violation ; règles sans objet, dans l'ordre de la composition).
NO_ALLOWANCE_CATEGORY = [CL17]
FIXTURE_VIOLATIONS.update({
    # ---- BR-31 à BR-33 : remises (contexte : indicateur écrit exactement « false »)
    "cii_r18_br31_33_remise_complete.xml": ([], CHARGE_RULES),
    "cii_r18_br31_montant_absent.xml": ([BR31], CHARGE_RULES),
    "cii_r18_br31_montant_nul.xml": ([], CHARGE_RULES),                     # un montant nul est présent
    "cii_r18_br31_indicateur_zero.xml": ([], DOCUMENT_LEVEL_RULES),          # « 0 » n'est pas la chaîne « false »
    "cii_r18_br31_indicateur_false_entoure_d_espaces.xml": ([], DOCUMENT_LEVEL_RULES),
    "cii_r18_br32_categorie_absente.xml": ([BR32], NO_ALLOWANCE_CATEGORY + CHARGE_RULES),
    "cii_r18_br32_categorie_sans_code.xml": ([BR32], NO_ALLOWANCE_CATEGORY + CHARGE_RULES),
    "cii_r18_br32_regime_absent.xml": ([BR32], CHARGE_RULES),
    "cii_r18_br32_regime_minuscules.xml": ([DT037], CHARGE_RULES),           # upper-case('vat') = 'VAT'
    "cii_r18_br32_regime_entoure_d_espaces.xml": ([DT037, BR32], CHARGE_RULES),
    "cii_r18_br32_code_vide.xml": ([CL17], CHARGE_RULES),                    # le code existe, même vide
    "cii_r18_br32_deux_categories_une_au_regime_tva.xml": ([], CHARGE_RULES),
    "cii_r18_br33_motif_absent.xml": ([BR33], CHARGE_RULES),
    "cii_r18_br33_motif_vide.xml": ([], CHARGE_RULES),
    "cii_r18_br33_code_motif_seul.xml": ([], CHARGE_RULES),
    # ---- BR-36 à BR-38 : charges (contexte : indicateur écrit exactement « true »)
    "cii_r18_br36_38_charge_complete.xml": ([], ALLOWANCE_RULES),
    "cii_r18_br36_montant_absent.xml": ([BR36], ALLOWANCE_RULES),
    "cii_r18_br36_indicateur_un.xml": ([], DOCUMENT_LEVEL_RULES),            # « 1 » n'est pas la chaîne « true »
    "cii_r18_br36_indicateur_true_entoure_d_espaces.xml": ([], DOCUMENT_LEVEL_RULES),
    "cii_r18_br37_categorie_absente.xml": ([BR37], NO_ALLOWANCE_CATEGORY + ALLOWANCE_RULES),
    "cii_r18_br37_regime_absent.xml": ([BR37], ALLOWANCE_RULES),
    "cii_r18_br37_regime_autre.xml": ([DT037, BR37], ALLOWANCE_RULES),
    "cii_r18_br38_motif_absent.xml": ([BR38], ALLOWANCE_RULES),
    "cii_r18_br38_code_motif_vide.xml": ([], ALLOWANCE_RULES),
    "cii_r18_br33_38_deux_remises_une_charge.xml": ([BR33, BR38], []),
    # ---- BR-49 : code de chaque moyen de paiement
    "cii_r18_br49_code_absent.xml": ([BR49], [CL16] + NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES + [BR50]),
    "cii_r18_br49_code_vide.xml": ([CL16], NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES + [BR50]),
    "cii_r18_br49_second_moyen_sans_code.xml": ([BR49], NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES),
    "cii_r18_br49_aucun_moyen.xml": ([], [CL16] + NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES + [BR49, BR50]),
    # ---- BR-50 : identifiant du compte du bénéficiaire d'un moyen de paiement « 30 » ou « 58 »
    **{name: (violations, NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES + extra) for name, violations, extra in (
        ("cii_r18_br50_compte_sans_identifiant.xml", [BR50], []),
        ("cii_r18_br50_iban_vide.xml", [BR50], []),
        ("cii_r18_br50_iban_espaces.xml", [BR50], []),
        ("cii_r18_br50_iban_espace_insecable.xml", [], []),             # une espace insécable est du contenu
        ("cii_r18_br50_code_58_identifiant_propre.xml", [], []),
        ("cii_r18_br50_code_58_sans_identifiant.xml", [BR50], []),
        ("cii_r18_br50_iban_vide_identifiant_propre.xml", [], []),
        ("cii_r18_br50_code_entoure_d_espaces.xml", [], [BR50]),        # « 30 » entouré d'espaces : hors contexte
        ("cii_r18_br50_code_31_compte_sans_identifiant.xml", [], [BR50]),
        ("cii_r18_br50_virement_sans_compte.xml", [], [BR50]),          # aucun compte : le test n'en dit rien
        ("cii_r18_br50_deux_moyens_second_en_defaut.xml", [BR50], []),
    )},
    # ---- BR-S-08 : base imposable d'une ventilation de catégorie « S »
    **{name: (violations, NO_ALLOWANCE_CATEGORY + extra + DOCUMENT_LEVEL_RULES) for name, violations, extra in (
        ("cii_r18_brs08_ecart.xml", [S08], []),
        ("cii_r18_brs08_taux_ecrit_autrement.xml", [], []),             # 20.00 et 20 : décimaux égaux
        ("cii_r18_brs08_ligne_taux_ecrit_autrement.xml", [], []),
        ("cii_r18_brs08_sans_taux.xml", [CO17, S09, BR48], []),         # « every » sur une suite vide : vraie
        ("cii_r18_brs08_sans_origine.xml", [S08], []),
        ("cii_r18_brs08_base_nulle_sans_origine.xml", [], [S02]),       # 0 = 0 ; aucune ligne de catégorie S
        ("cii_r18_brs08_deux_taux.xml", [], []),
        ("cii_r18_brs08_deux_taux_ecart.xml", [S08], []),
        ("cii_r18_brs08_ligne_autre_categorie.xml", [], []),
        ("cii_r18_brs08_montants_negatifs.xml", [], []),
        ("cii_r18_brs08_deux_bases_ordre_a.xml", [], []),               # non évaluable : LOT8_NOT_EVALUABLE
        ("cii_r18_brs08_deux_bases_ordre_b.xml", [], []),
    )},
    "cii_r18_brs08_arrondi_separe.xml": ([], CHARGE_RULES),             # chaque somme est arrondie à part
    "cii_r18_brs08_arrondi_separe_ecart.xml": ([S08], CHARGE_RULES),
    "cii_r18_brs08_charge_indicateur_un.xml": ([], DOCUMENT_LEVEL_RULES),  # « 1 » compte pour BR-S-08 (booléen)
    "cii_r18_brs08_remises_et_charges.xml": ([], []),
    "cii_r18_brs08_ecart_remises_et_charges.xml": ([S08], []),
    "cii_r18_brs08_remise_autre_taux.xml": ([], CHARGE_RULES),          # remise au taux 10 : non retranchée
    "cii_r18_brs08_base_suit_les_lignes.xml": ([CO10], NO_ALLOWANCE_CATEGORY + DOCUMENT_LEVEL_RULES),
    # BR-S-08 lit les montants des lignes, des remises et des charges, pas les totaux déclarés : elle reste satisfaite
    # quand seul un total est faux (BR-CO-10, BR-CO-11, BR-CO-12) ; sans aucune ligne, une base nulle la satisfait.
    "cii_r18_brs08_aucune_ligne_base_nulle.xml": (
        [BR16], NO_ALLOWANCE_CATEGORY + [BR21, BR22, BR23, BR24, BR25, BR26, CO18, S02] + DOCUMENT_LEVEL_RULES),
    "cii_r18_brs08_remise_s_total_des_remises_faux.xml": ([CO11], CHARGE_RULES),
    "cii_r18_brs08_charge_s_total_des_charges_faux.xml": ([CO12], ALLOWANCE_RULES),
    # ---- plusieurs erreurs : les neuf règles du lot
    "cii_r18_lot8_multi_erreurs.xml": (list(LOT8_RULE_IDS), NO_ALLOWANCE_CATEGORY),
})
# Lot 8 (ajout) : fixtures du lot qui portent une remise ou une charge dont la catégorie de TVA déclare un code (BR-CL-17
# y a un objet) — écrit à la main.
LOT8_WITH_ALLOWANCE_TAX_CATEGORY = tuple("cii_r18_" + name + ".xml" for name in (
    "br31_33_remise_complete", "br31_montant_absent", "br31_montant_nul", "br31_indicateur_zero",
    "br31_indicateur_false_entoure_d_espaces", "br32_regime_absent", "br32_regime_minuscules",
    "br32_regime_entoure_d_espaces", "br32_code_vide", "br32_deux_categories_une_au_regime_tva", "br33_motif_absent",
    "br33_motif_vide", "br33_code_motif_seul", "br36_38_charge_complete", "br36_montant_absent", "br36_indicateur_un",
    "br36_indicateur_true_entoure_d_espaces", "br37_regime_absent", "br37_regime_autre", "br38_motif_absent",
    "br38_code_motif_vide", "br33_38_deux_remises_une_charge", "brs08_arrondi_separe", "brs08_arrondi_separe_ecart",
    "brs08_charge_indicateur_un", "brs08_remises_et_charges", "brs08_ecart_remises_et_charges",
    "brs08_remise_autre_taux", "brs08_remise_s_total_des_remises_faux", "brs08_charge_s_total_des_charges_faux"))
LOT8_NOT_EVALUABLE.update({"cii_r18_brs08_deux_bases_ordre_a.xml": [CO17, S09, S08],
                           "cii_r18_brs08_deux_bases_ordre_b.xml": [CO17, S09, S08]})
for _name, _rules in LOT8_NOT_EVALUABLE.items():
    NOT_EVALUABLE_RULES[_name] = NOT_EVALUABLE_RULES.get(_name, []) + _rules
# Lot 8 (ajout) : occurrences multiples ou valeurs refusées par la structure D16B, avant toute règle.
STOPPED_BY_STRUCTURE = STOPPED_BY_STRUCTURE + (
    "cii_r18_br31_deux_indicateurs.xml", "cii_r18_br31_indicateur_invalide.xml", "cii_r18_br33_deux_motifs.xml",
    "cii_r18_br49_deux_codes.xml", "cii_r18_br50_deux_iban.xml", "cii_r18_brs08_deux_taux_ventilation.xml",
)

MOTIF_TEXT ="l'élément concerné par la règle est absent du document"


def _rules(report):
    return [error["regle"] for error in report["erreurs"]]


def _reference():
    return parse_cii_invoice(str(REFERENCE))


def _resolution():
    return RulesetResolution(
        declared_rulesets=(RULESET, "CII_D16B_INVOICE"), executable_rulesets=(RULESET,),
        supported=True, reason=ResolutionReason.OK)


def _xpath1(path, context, test):
    """Évaluation indépendante (libxml2, XPath 1.0) d'une assertion officielle : une valeur par nœud de contexte."""
    tree = etree.parse(str(path))
    return [bool(node.xpath("boolean(" + test + ")", namespaces=NS)) for node in tree.xpath(context, namespaces=NS)]


# ============================================================
# Composition : fermée, ordonnée, traçable
# ============================================================

def test_composition_is_closed_ordered_and_traceable():
    assert tuple(entry[0] for entry in cii.IMPLEMENTATIONS) == LOT_IMPLEMENTATION_IDS == cii.IMPLEMENTATION_IDS
    assert tuple(entry[1] for entry in cii.IMPLEMENTATIONS) == LOT_RULE_IDS
    assert {entry[1]: entry[2] for entry in cii.IMPLEMENTATIONS} == LOT_COVERAGE
    assert cii.RULE_ID_BY_IMPLEMENTATION == dict(zip(LOT_IMPLEMENTATION_IDS, LOT_RULE_IDS))
    # R18, lot 2 — attendu actualisé (avant : 7 identifiants) : seize, les neuf gardes à la suite des sept règles du lot 1.
    # R18, lot 3 — attendu actualisé (avant : 16 identifiants) : vingt-cinq, les dix-huit gardes à la suite des sept règles du lot 1.
    # R18, lot 4 — attendu actualisé (avant : 25 identifiants) : trente-cinq, les dix règles du lot 4 à la suite des dix-huit gardes.
    # R18, lot 5 — attendu actualisé (avant : 35 identifiants) : quarante-cinq, les dix règles du lot 5 à la suite de celles du lot 4.
    # R18, lot 6 — attendu actualisé (avant : 45 identifiants) : cinquante-cinq, les dix règles du lot 6 à la suite de celles du lot 5.
    # R18, lot 7 — attendu actualisé (avant : 55 identifiants) : soixante-cinq, les dix règles du lot 7 à la suite de celles du lot 6.
    # R18, lot 8 — attendu actualisé (avant : 65 identifiants) : soixante-quatorze, les neuf règles du lot 8 à la suite de celles du lot 7.
    assert len(set(LOT_IMPLEMENTATION_IDS)) == len(LOT_IMPLEMENTATION_IDS) == LOT_SIZE == 74
    assert cii.IMPLEMENTATION_IDS[:7] == tuple("EN16931-CII." + rule for rule in LOT1_RULE_IDS)  # ordre du lot 1 conservé
    # Source : un seul fichier, celui de la validation CEN de EN 16931 pour CII.
    assert cii.RULESET_ID == RULESET and cii.SOURCE_SHA256 == SOURCE_SHA256
    assert cii.SOURCE_REF == "SRC_EN16931_CII_1.3.16_SCH_PREPROCESSED_D16B"
    assert cii.SOURCE_FILE == "EN16931-CII-validation-preprocessed.sch"
    assert cii.SOURCE_REF_BY_IMPLEMENTATION == {key: cii.SOURCE_REF for key in LOT_IMPLEMENTATION_IDS}
    # Compteurs séparés : couvertures métier et compléments syntaxiques livrés par ce lot.
    # R18, lot 2 — attendu actualisé (avant : chaque règle portait un identifiant de référentiel) : une garde n'en a pas (None).
    coverages = {value for value in LOT_COVERAGE.values() if value and value.startswith("COV-CII-")}
    complements = {value for value in LOT_COVERAGE.values() if value and value.startswith("SYN-CII-")}
    # R18, lot 5 — attendu actualisé (avant : « guards = toute règle sans identifiant de référentiel ») : les sept règles de
    # listes de codes n'en ont pas non plus ; gardes et listes de codes sont comptées à part, les unes des autres.
    without = tuple(rule for rule in LOT_RULE_IDS if LOT_COVERAGE[rule] is None)
    assert without == GUARD_IDS + LOT5_CODE_LIST_RULE_IDS == cii.GUARD_RULE_IDS + cii.CODE_LIST_RULE_IDS
    guards = tuple(rule for rule in without if rule.startswith("CII-SR-"))
    # R18, lot 3 — attendu actualisé (avant : guards == LOT2_RULE_IDS, 9 gardes) : dix-huit, celles des lots 2 et 3.
    assert guards == GUARD_IDS == cii.GUARD_RULE_IDS and len(guards) == 18      # gardes : comptées à part
    # R18, lot 4 — attendu actualisé (avant : trois couvertures métier, COV-CII-02 à 04) : neuf, avec les six du lot 4.
    # R18, lot 5 — attendu actualisé (avant : neuf couvertures métier, jusqu'à COV-CII-12) : onze, avec les deux du lot 5.
    # R18, lot 6 — attendu actualisé (avant : onze couvertures métier, sans COV-CII-05, 06 et 15) : quatorze, avec les trois du lot 6.
    # R18, lot 7 — attendu actualisé (avant : quatorze couvertures métier, sans COV-CII-16 et 17) : seize, avec les deux du lot 7
    # (BR-CO-18 relève de COV-CII-15, déjà comptée).
    # R18, lot 8 — attendu actualisé (avant : seize couvertures métier, sans COV-CII-18, 19 et 20) : dix-neuf, avec les trois
    # du lot 8 (BR-S-08 relève de COV-CII-17, déjà comptée) ; COV-CII-01 (BR-01, interceptée) n'est pas livrée.
    assert coverages == {"COV-CII-02", "COV-CII-03", "COV-CII-04", "COV-CII-05", "COV-CII-06", "COV-CII-07",
                         "COV-CII-08", "COV-CII-09", "COV-CII-10", "COV-CII-11", "COV-CII-12", "COV-CII-13",
                         "COV-CII-14", "COV-CII-15", "COV-CII-16", "COV-CII-17", "COV-CII-18", "COV-CII-19",
                         "COV-CII-20"}
    assert complements == {"SYN-CII-03", "SYN-CII-04", "SYN-CII-05"}
    # Registre : le ruleset commun CII porte la composition, activé, pour le modèle du parser CII.
    ruleset = get_ruleset(RULESET)
    assert ruleset.implementation_ids == LOT_IMPLEMENTATION_IDS and ruleset.enabled is True
    assert ruleset.required_model_types == ("CiiInvoice",) and ruleset.required_parser_ids == ("cii_invoice",)
    # R18, lot 5 — attendu actualisé (avant : « code_list_refs == () ») : les sept listes de codes de la facture CII.
    assert ruleset.normative_source_refs == (cii.SOURCE_REF,) and ruleset.code_list_refs == CII_CODE_LIST_IDS
    assert ruleset.kind == "COMMON" and ruleset.compatible_profile_ids == (PROFILE_ID, "FACTURX_CII")
    # Les deux autres rulesets CII restent vides et désactivés ; Factur-X est inchangé.
    for other in ("CII_BASIC_STRUCTURE", "CII_D16B_INVOICE"):
        assert get_ruleset(other).enabled is False and get_ruleset(other).implementation_ids == ()
        assert get_ruleset(other).required_model_types == ("CiiInvoice",)
    assert get_ruleset("FACTURX_CII").required_model_types == ("Invoice",)
    assert get_ruleset("FACTURX_CII").enabled is False
    # Liaisons fermées : chaque identifiant est lié à la fonction du module, et à elle seule.
    for implementation_id, _rule_id, _coverage, function in cii.IMPLEMENTATIONS:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
    cii_keys = {key for key in dispatcher.IMPLEMENTATION_BINDINGS if key.startswith("EN16931-CII.")}
    assert cii_keys == set(LOT_IMPLEMENTATION_IDS)
    # Identifiants distincts de ceux de toutes les autres compositions.
    others = (set(cn_rules.RULE_ID_BY_IMPLEMENTATION) | set(inv_rules.RULE_ID_BY_IMPLEMENTATION)
              | set(peppol.RULE_ID_BY_IMPLEMENTATION) | set(get_ruleset("AIFE_BASE_INVOICE_V3_19").implementation_ids))
    assert not others & set(LOT_IMPLEMENTATION_IDS)
    assert cii in dispatcher._SCOPED_COMPOSITIONS
    validate_ruleset_registry()
    validate_registry()


def test_profile_ceiling_is_semantic_rules_and_support_stays_partial():
    profile = get_profile(PROFILE_ID)
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.declared_rulesets == (RULESET, "CII_D16B_INVOICE")
    assert profile.detection_markers == () and profile.required_marker_ids == ()
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    # Portée partielle publiée : libellé du référentiel du profil.
    assert report_generator.PARTIAL_SCOPE_PROFILES[PROFILE_ID] == REFERENTIAL
    # R20, lot 1 — attendu actualisé (avant : les quatre premiers profils) : l'avoir Peppol s'ajoute à la table.
    assert set(report_generator.PARTIAL_SCOPE_PROFILES) == {
        "EN16931_CORE_UBL_CREDITNOTE", "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", PROFILE_ID,
        "PEPPOL_BIS_UBL_CREDITNOTE"}


def _flat(text):
    """Texte sans blancs ni marques de commentaire : compare un test recopié sur plusieurs lignes."""
    return re.sub(r"[#\s]", "", text)


def test_official_tests_are_copied_in_the_module_and_match_the_source_when_present():
    source_code = (PROJECT_ROOT / "rules" / "common" / "en16931_cii_invoice.py").read_text(encoding="utf-8")
    flat = _flat(source_code)
    for rule_id, (assert_line, context_line, context, test) in OFFICIAL_ASSERTIONS.items():
        # R18, lot 5 — attendu actualisé (avant : « assert _flat(test) in flat » pour toute règle) : le test d'une règle de
        # liste de codes est recopié dans le module par sa forme (liste remplacée par « <liste> ») et par sa liste,
        # constante du module — le test complet est reconstitué ici à partir des deux.
        if rule_id in CODE_LIST_RULES:
            node, list_id = CODE_LIST_RULES[rule_id][3:]
            assert _flat(CODE_LIST_FRAME % (".", "<liste>", ".")) in flat
            assert node == "." or "normalize-space(" + node + ")" in source_code, rule_id
            assert test == CODE_LIST_FRAME % (node, " ".join(cii.CODE_LISTS[list_id]), node)
        else:
            assert _flat(test) in flat, rule_id                               # test officiel recopié dans le module
        assert f"ligne {assert_line}" in source_code, rule_id                 # avec le numéro de ligne de l'assertion
        assert f"ligne {context_line}" in source_code or f"l.{context_line}" in source_code, rule_id
    # R18, lot 2 — attendu actualisé (avant : dix assertions) : dix-neuf, les neuf gardes comprises.
    # R18, lot 3 — attendu actualisé (avant : dix-neuf assertions) : vingt-huit, les neuf gardes du lot 3 comprises.
    # R18, lot 4 — attendu actualisé (avant : vingt-huit assertions) : trente-huit, les dix règles du lot 4 comprises.
    # R18, lot 5 — attendu actualisé (avant : trente-huit assertions) : quarante-huit, les dix règles du lot 5 comprises.
    # R18, lot 6 — attendu actualisé (avant : quarante-huit assertions) : cinquante-huit, les dix règles du lot 6 comprises.
    # R18, lot 7 — attendu actualisé (avant : cinquante-huit assertions) : soixante-huit, les dix règles du lot 7 comprises.
    # R18, lot 8 — attendu actualisé (avant : soixante-huit assertions) : soixante-dix-sept, les neuf règles du lot 8 comprises.
    assert set(OFFICIAL_ASSERTIONS) == set(LOT_RULE_IDS) | set(INTERCEPTED) and len(OFFICIAL_ASSERTIONS) == 77
    # Le fichier source n'est pas suivi par Git : il n'est relu que s'il est présent.
    if SOURCE.is_file():
        assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA256
        namespace = "{http://purl.oclc.org/dsdl/schematron}"
        found = {}
        for rule in etree.parse(str(SOURCE)).getroot().iter(namespace + "rule"):
            for assertion in rule.iter(namespace + "assert"):
                if assertion.get("id") in OFFICIAL_ASSERTIONS:
                    assert assertion.get("id") not in found
                    found[assertion.get("id")] = (assertion.sourceline, rule.sourceline, rule.get("context"),
                                                  assertion.get("test"))
                    assert assertion.get("flag") == "fatal"
        assert found == OFFICIAL_ASSERTIONS


# ============================================================
# Vraie route CII : la composition s'exécute une fois, dans l'ordre
# ============================================================

def test_reference_invoice_runs_the_composition_once_in_order(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    order = []
    for key, function in list(dispatcher.IMPLEMENTATION_BINDINGS.items()):
        def recorded(model, _key=key, _function=function):
            order.append(_key)
            return _function(model)
        dispatcher.IMPLEMENTATION_BINDINGS[key] = recorded
    result = _run(REFERENCE, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert order == list(LOT_IMPLEMENTATION_IDS)                               # ordre de la composition
    assert spies.rules_called() == set(LOT_IMPLEMENTATION_IDS)
    assert all(spies.rules[key] == 1 for key in LOT_IMPLEMENTATION_IDS)        # chacune une seule fois
    assert spies.steps["resolve_rulesets"] == 1 and spies.steps["dispatch_rules"] == 1
    assert spies.events == ["xsd", "parser:cii_invoice"]
    assert trace.executed_steps == [
        "check_file", "detect_document", "load_resource_inventory", "resolve_schema", "validate_xsd",
        "resolve_parser", "parse", "resolve_rulesets", "dispatch_rules", "generate_report"]
    assert trace.ruleset_resolution.declared_rulesets == (RULESET, "CII_D16B_INVOICE")
    assert trace.ruleset_resolution.executable_rulesets == (RULESET,)
    assert trace.rule_result.executed_rulesets == (RULESET,)
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert trace.rule_result.errors == () and trace.ruleset_used == (RULESET,)
    # R18, lot 5 — attendu actualisé (avant : « evaluated == LOT_RULE_IDS » et « not_applicable == () ») : la facture de
    # référence ne porte ni remise ni charge — BR-CL-17 (code de catégorie de TVA d'une remise ou d'une charge) y est
    # sans objet ; les quarante-quatre autres règles sont évaluées.
    assert trace.rule_scope.called == LOT_RULE_IDS
    # R18, lot 8 — attendu actualisé (avant : seule BR-CL-17 sans objet) : la facture de référence ne porte ni remise ni
    # charge de niveau document — BR-31 à BR-33 et BR-36 à BR-38 y sont sans objet ; BR-49, BR-50 (moyen de paiement
    # « 30 » muni d'un IBAN) et BR-S-08 (ventilation « S » au taux 20) y sont évaluées.
    reference_not_applicable = (CL17,) + tuple(DOCUMENT_LEVEL_RULES)
    assert trace.rule_scope.evaluated == tuple(rule for rule in LOT_RULE_IDS if rule not in reference_not_applicable)
    assert trace.rule_scope.not_applicable == tuple((rule, "CONTEXTE_ABSENT") for rule in reference_not_applicable)
    assert trace.rule_scope.not_evaluable == ()
    assert trace.validation_level is ValidationLevel.SEMANTIC_RULES and trace.stop_reason is None
    assert report["ruleset_used"] == [RULESET] and report["sources_validation"] == {
        "xsd": "CrossIndustryInvoice_100pD16B.xsd", "regles_metier": "Rulesets exécutés : " + RULESET}
    assert report["compliance_status"] == "COMPLIANT" and report["code_statut"] == 250
    assert report["validation_level"] == "SEMANTIC_RULES" and report["max_validation_level"] == "SEMANTIC_RULES"
    assert report["profile_status"] == "PARTIALLY_SUPPORTED" and report["erreurs"] == []
    # Portée partielle : conformité évaluée sur le seul périmètre exécuté, jamais « complète ».
    assert report["portee_validation"] == {
        "couverture": "PARTIELLE", "referentiel": REFERENTIAL,
        # R18, lot 2 — attendu actualisé (avant : « (7 règle(s) évaluée(s)) » et 7 aux quatre compteurs ci-dessous) : 16.
        # R18, lot 3 — attendu actualisé (avant : « (16 règle(s) évaluée(s)) » et 16 aux trois compteurs ci-dessous) : 25.
        # R18, lot 4 — attendu actualisé (avant : « (25 règle(s) évaluée(s)) » et 25 aux trois compteurs ci-dessous) : 35.
        # R18, lot 5 — attendu actualisé (avant : « (35 règle(s) évaluée(s)) », 35 aux trois compteurs, aucune règle non
        # évaluée, détail vide) : 45 règles appelées, 44 applicables et évaluées, BR-CL-17 sans objet.
        # R18, lot 6 — attendu actualisé (avant : « (44 règle(s) évaluée(s)) », 45 appelées, 44 applicables et évaluées) :
        # 55 appelées, 54 applicables et évaluées — les dix règles du lot 6 sont évaluées, BR-CL-17 reste sans objet.
        # R18, lot 7 — attendu actualisé (avant : « (54 règle(s) évaluée(s)) », 55 appelées, 54 applicables et évaluées) :
        # 65 appelées, 64 applicables et évaluées — les dix règles du lot 7 sont évaluées.
        # R18, lot 8 — attendu actualisé (avant : « (64 règle(s) évaluée(s)) », 65 appelées, 64 applicables et évaluées, seule
        # BR-CL-17 sans objet) : 74 appelées, 67 applicables et évaluées — BR-31 à BR-33 et BR-36 à BR-38 sans objet.
        # Avenant A4 du 20/11/2026 — attendu actualisé (avant : la mention s'arrêtait à « … n'a pas été établie. ») :
        # la phrase de la clause C12 suit, sous cible explicite.
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (67 règle(s) "
                    "évaluée(s)). La conformité complète à EN 16931 (CII D16B) n'a pas été établie. "
                    "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document."),
        "regles_appelees": 74, "regles_applicables": 67, "regles_evaluees": 67, "regles_non_evaluees": 7,
        "regles_en_violation": 0, "violations": 0,
        "detail_non_evaluees": [{"regle": rule, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
                                for rule in reference_not_applicable],
    }
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


@pytest.mark.parametrize("fixture", sorted(FIXTURE_VIOLATIONS))
def test_fixture_violations_and_scope_through_the_real_pipeline(tmp_path, fixture):
    violations, not_applicable = FIXTURE_VIOLATIONS[fixture]
    not_evaluable = NOT_EVALUABLE_RULES.get(fixture, [])                       # R18, lot 4 (ajout)
    result = _run(SYN / fixture, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert report["xsd_status"] == "PASSED" and report["validation_level"] == "SEMANTIC_RULES"
    assert report["ruleset_used"] == [RULESET] and report["processing_status"] == "COMPLETED"
    assert _rules(report) == violations
    assert all(error["niveau"] == "REGLE METIER" and error["code"] == "REJ_SEMAN" for error in report["erreurs"])
    assert report["compliance_status"] == ("NON_COMPLIANT" if violations else "COMPLIANT")
    assert report["code_statut"] == (251 if violations else 250)
    # Chaque règle de la composition est appelée une fois ; une règle sans objet n'est jamais comptée évaluée.
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert trace.rule_scope.called == LOT_RULE_IDS
    # R18, lot 4 — attendu actualisé (avant : « not_evaluable == () » et aucune règle non évaluable retranchée des compteurs) :
    # une règle de calcul dont un opérande gardé est répété est non évaluable — ni évaluée, ni en violation.
    assert trace.rule_scope.evaluated == tuple(
        r for r in LOT_RULE_IDS if r not in not_applicable and r not in not_evaluable)
    assert trace.rule_scope.not_applicable == tuple((r, "CONTEXTE_ABSENT") for r in not_applicable)
    assert trace.rule_scope.not_evaluable == tuple((r, "VALEURS_MULTIPLES") for r in not_evaluable)
    assert not set(violations) & (set(not_applicable) | set(not_evaluable))
    scope = report["portee_validation"]
    assert scope["referentiel"] == REFERENTIAL and scope["couverture"] == "PARTIELLE"
    # R18, lot 2 — attendu actualisé (avant : 7 règles appelées) : LOT_SIZE = 16.
    assert scope["regles_appelees"] == LOT_SIZE
    assert scope["regles_evaluees"] == LOT_SIZE - len(not_applicable) - len(not_evaluable)
    assert scope["regles_applicables"] == LOT_SIZE - len(not_applicable)
    assert scope["regles_non_evaluees"] == len(not_applicable) + len(not_evaluable)
    assert scope["violations"] == len(violations) and scope["regles_en_violation"] == len(set(violations))
    assert scope["detail_non_evaluees"] == [
        {"regle": r, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
        for r in not_applicable] + [
        {"regle": r, "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES", "explication": MULTIPLE_TEXT}
        for r in not_evaluable]
    assert "conformité complète" not in scope["mention"] or "n'a pas été établie" in scope["mention"]
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


def test_fixture_table_covers_every_lot_fixture():
    on_disk = sorted(path.name for path in SYN.glob("cii_r18_*.xml"))
    listed = sorted(name for name in list(FIXTURE_VIOLATIONS) + list(STOPPED_BY_STRUCTURE) if name.startswith("cii_r18_"))
    # R18, lot 2 — attendu actualisé (avant : 31 fixtures « cii_r18_ ») : 45, les 14 fixtures du lot 2 comprises.
    # R18, lot 3 — attendu actualisé (avant : 45 fixtures « cii_r18_ ») : 59, les 14 fixtures du lot 3 comprises.
    # R18, lot 4 — attendu actualisé (avant : 59 fixtures « cii_r18_ ») : 106, les 47 fixtures du lot 4 comprises.
    # R18, lot 5 — attendu actualisé (avant : 106 fixtures « cii_r18_ ») : 146, les 40 fixtures du lot 5 comprises.
    # R18, lot 6 — attendu actualisé (avant : 146 fixtures « cii_r18_ ») : 182, les 36 fixtures du lot 6 comprises.
    # R18, lot 7 — attendu actualisé (avant : 182 fixtures « cii_r18_ ») : 236, les 54 fixtures du lot 7 comprises.
    # R18, lot 8 — attendu actualisé (avant : 236 fixtures « cii_r18_ ») : 305, les 69 fixtures du lot 8 comprises.
    assert on_disk == listed and len(on_disk) == 305
    # Chaque règle livrée a au moins une fixture qui la viole seule, et la fixture multi-erreurs les viole toutes.
    for rule_id in LOT_RULE_IDS:
        # R18, lot 4 — attendu actualisé (avant : seule exception, CII-SR-014) : BR-12, BR-13 et BR-14 non plus ne peuvent pas être violées
        # seules — le total qui manque rend fausse au moins une égalité qui le lit (BR-CO-10, BR-CO-13, BR-CO-15).
        # R18, lot 5 — attendu actualisé (avant : exceptions CII-SR-014, BR-12, BR-13, BR-14) : BR-04 et BR-15 non plus ne peuvent
        # plus être violées seules — un code de type vide viole aussi BR-CL-01 (il ne figure pas dans la liste), un
        # montant à payer absent rend fausses les quatre branches de BR-CO-16.
        alone = any(set(v) == {rule_id} for v, _na in FIXTURE_VIOLATIONS.values())
        # R18, lot 6 — attendu actualisé (avant : exceptions CII-SR-014, BR-04, BR-12, BR-13, BR-14, BR-15) : BR-08 et BR-10 non plus
        # — une adresse absente n'a pas de code de pays (BR-09, BR-11).
        # R18, lot 7 — attendu actualisé (avant : exceptions CII-SR-014, BR-04, BR-12 à BR-15, BR-08, BR-10) : BR-22 non plus — une
        # quantité absente n'a pas d'unité de mesure (BR-23).
        assert alone is (rule_id not in (SR014, BR04, BR12, BR13, BR14, BR15, BR08, BR10, BR22)), rule_id
    # R18, lot 2 — attendu actualisé (avant : « == set(LOT_RULE_IDS) », qui ne comptait que le lot 1) : une fixture
    # multi-erreurs par lot.
    # R18, lot 5 — attendu actualisé (avant : « == set(LOT1_RULE_IDS) ») : la ventilation au régime GST de cette fixture viole
    # aussi BR-CO-17 (lot 5).
    # R18, lot 6 — attendu actualisé (avant : « | {CO17} ») : la même ventilation viole aussi BR-47 et BR-48 (lot 6).
    assert set(FIXTURE_VIOLATIONS["cii_r18_lot1_multi_erreurs.xml"][0]) == set(LOT1_RULE_IDS) | {CO17, BR47, BR48}
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_multi_erreurs.xml"][0] == list(LOT2_RULE_IDS)
    # Lot 3 (ajout) : une fixture multi-erreurs pour le lot, une pour les dix-huit gardes.
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_lot3_multi_erreurs.xml"][0] == list(LOT3_RULE_IDS)
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_dix_huit_erreurs.xml"][0] == list(GUARD_IDS)
    # Lot 4 (ajout) : deux fixtures multi-erreurs se partagent les dix règles (un total absent ne peut pas, en
    # même temps, être en écart) ; chaque fixture citée dans les tables existe.
    # R18, lot 5 — attendus actualisés (avant : « == set(LOT4_RULE_IDS) » ; règles non évaluables parmi BR-CO-10, 11, 12, 13
    # et 15) : ces deux fixtures violent aussi BR-CO-16 (lot 5) ; BR-CO-16, BR-CO-17 et BR-S-09 peuvent être non évaluables.
    assert (set(FIXTURE_VIOLATIONS["cii_r18_lot4_multi_erreurs.xml"][0])
            | set(FIXTURE_VIOLATIONS["cii_r18_totaux_bloc_vide.xml"][0])) == set(LOT4_RULE_IDS) | {CO16}
    assert set(NOT_EVALUABLE_RULES) | set(LOT4_ADDED) <= set(FIXTURE_VIOLATIONS)
    # R18, lot 7 — attendu actualisé (avant : sans BR-25) : deux noms d'article dans une même ligne rendent BR-25 non évaluable.
    # R18, lot 8 — attendu actualisé (avant : sans BR-S-08) : plusieurs bases imposables dans une ventilation « S », ou plusieurs
    # montants nets dans le bloc de totaux d'une ligne retenue, rendent BR-S-08 non évaluable.
    assert all(set(rules) <= {CO10, CO11, CO12, CO13, CO15, CO16, CO17, S09, BR25, S08}
               for rules in NOT_EVALUABLE_RULES.values())
    # Lot 5 (ajout) : une fixture multi-erreurs viole les dix règles du lot, dans l'ordre de la composition ; chaque
    # fixture citée dans les tables du lot existe ; BR-CL-17 a un objet pour dix-huit fixtures.
    # R18, lot 8 — attendu actualisé (avant : « == list(LOT5_RULE_IDS) ») : la ventilation « S » de cette fixture, sans ligne
    # de catégorie S au taux 20, viole aussi BR-S-08 (lot 8), à la fin.
    assert FIXTURE_VIOLATIONS["cii_r18_lot5_multi_erreurs.xml"][0] == list(LOT5_RULE_IDS) + [S08]
    assert set(LOT5_ADDED) | set(LOT5_NOT_EVALUABLE) | set(WITH_ALLOWANCE_TAX_CATEGORY) <= set(FIXTURE_VIOLATIONS)
    assert len(set(WITH_ALLOWANCE_TAX_CATEGORY)) == len(WITH_ALLOWANCE_TAX_CATEGORY) == 18
    # R18, lot 7 — attendu actualisé (avant : « if name in WITH_ALLOWANCE_TAX_CATEGORY ») : deux fixtures du lot 7 portent une
    # remise de catégorie S (LOT7_WITH_ALLOWANCE_TAX_CATEGORY) — BR-CL-17 y a un objet.
    # R18, lot 8 — attendu actualisé (avant : « WITH_ALLOWANCE_TAX_CATEGORY + LOT7_WITH_ALLOWANCE_TAX_CATEGORY ») : trente
    # fixtures du lot 8 portent une catégorie de TVA de remise ou de charge avec son code (LOT8_WITH_ALLOWANCE_TAX_CATEGORY).
    assert [name for name, (_v, na) in FIXTURE_VIOLATIONS.items() if CL17 not in na] == [
        name for name in FIXTURE_VIOLATIONS
        if name in WITH_ALLOWANCE_TAX_CATEGORY + LOT7_WITH_ALLOWANCE_TAX_CATEGORY + LOT8_WITH_ALLOWANCE_TAX_CATEGORY]
    assert len(set(LOT8_WITH_ALLOWANCE_TAX_CATEGORY)) == len(LOT8_WITH_ALLOWANCE_TAX_CATEGORY) == 30
    # Lot 6 (ajout) : une fixture multi-erreurs viole les dix règles du lot (avec BR-CO-17 : le montant de TVA de sa
    # ventilation est absent) ; chaque fixture citée dans les tables du lot existe.
    assert FIXTURE_VIOLATIONS["cii_r18_lot6_multi_erreurs.xml"][0] == [CO17] + list(LOT6_RULE_IDS)
    assert set(LOT6_ADDED) | set(LOT6_NOT_EVALUABLE) <= set(FIXTURE_VIOLATIONS)
    # Lot 7 (ajout) : la fixture multi-erreurs viole neuf règles du lot, dans l'ordre de la composition (BR-16 suppose
    # qu'aucune ligne n'existe : elle a sa propre fixture) ; chaque fixture citée dans les tables du lot existe.
    assert FIXTURE_VIOLATIONS["cii_r18_lot7_multi_erreurs.xml"][0] == [r for r in LOT7_RULE_IDS if r != BR16]
    assert set(LOT7_ADDED) | set(LOT7_NOT_EVALUABLE) <= set(FIXTURE_VIOLATIONS)
    # Lot 8 (ajout) : la fixture multi-erreurs viole les neuf règles du lot, dans l'ordre de la composition ; chaque
    # fixture citée dans les tables du lot existe ; les remises « false » et les charges « true » de niveau document
    # sont portées par quinze et sept fixtures existantes.
    assert FIXTURE_VIOLATIONS["cii_r18_lot8_multi_erreurs.xml"][0] == list(LOT8_RULE_IDS)
    assert (set(LOT8_ADDED) | set(LOT8_NOT_EVALUABLE) | set(LOT8_DOCUMENT_ALLOWANCES) | set(LOT8_DOCUMENT_CHARGES)
            <= set(FIXTURE_VIOLATIONS))
    assert len(set(LOT8_DOCUMENT_ALLOWANCES)) == len(LOT8_DOCUMENT_ALLOWANCES) == 15
    assert len(set(LOT8_DOCUMENT_CHARGES)) == len(LOT8_DOCUMENT_CHARGES) == 7


# Lot 5 (ajout) : règles sans objet de chaque exemple officiel lu, dans l'ordre de la composition (les exemples
# absents de la table n'en ont aucune).
OFFICIAL_NOT_APPLICABLE = {
    "CII_example1.xml": [CL17], "CII_example4.xml": [CL17], "CII_example8.xml": [CL17], "CII_example9.xml": [CL17],
    "huf_example_cii.xml": [CL17], "CII_example6.xml": [CL16, CL17],
    # R18, lot 6 — attendu actualisé (avant : sans BR-45 à BR-48) : l'unique ventilation de ces deux exemples, de catégorie O
    # au régime VAT, est captée par une règle antérieure du fichier source — BR-45 à BR-48 y sont sans objet.
    # R18, lot 7 — attendu actualisé (avant : sans BR-S-02) : aucune ligne de ces deux exemples n'est de catégorie S —
    # BR-S-02 y est sans objet.
    "CII_example7.xml": [CO14, CO17, S09, CL03, CL17, BR45, BR46, BR47, BR48, S02],
    "XRechnung-O.xml": [CO14, CO17, S09, CL03, BR45, BR46, BR47, BR48, S02],
}
# R18, lot 8 — attendu actualisé (avant : la table ci-dessus, sans les règles du lot 8) : règles du lot 8 sans objet de
# chaque exemple officiel lu, ajoutées dans l'ordre de la composition (écrit à la main) —
#   - sans remise de niveau document dont l'indicateur est écrit « false » : BR-31 à BR-33 ; sans charge « true » :
#     BR-36 à BR-38 (les exemples 2, 5 et business_example_01 portent l'une et l'autre) ;
#   - sans moyen de paiement (exemple 6) : BR-49 et BR-50 ; sans moyen de paiement de code « 30 » ou « 58 » muni d'un
#     compte du bénéficiaire (huf_example_cii) : BR-50 ;
#   - sans ventilation de catégorie « S » (exemple 7, XRechnung-O : catégorie O) : BR-S-08.
LOT8_OFFICIAL_NOT_APPLICABLE = {
    "CII_example1.xml": DOCUMENT_LEVEL_RULES, "CII_example4.xml": DOCUMENT_LEVEL_RULES,
    "CII_example8.xml": DOCUMENT_LEVEL_RULES, "CII_example9.xml": DOCUMENT_LEVEL_RULES,
    "CII_example3.xml": ALLOWANCE_RULES, "CII_example3__instantane_cen.xml": ALLOWANCE_RULES,
    "CII_example6.xml": DOCUMENT_LEVEL_RULES + [BR49, BR50], "huf_example_cii.xml": DOCUMENT_LEVEL_RULES + [BR50],
    "CII_example7.xml": DOCUMENT_LEVEL_RULES + [S08], "XRechnung-O.xml": ALLOWANCE_RULES + [S08],
}
for _name, _extra in LOT8_OFFICIAL_NOT_APPLICABLE.items():
    OFFICIAL_NOT_APPLICABLE[_name] = sorted(OFFICIAL_NOT_APPLICABLE.get(_name, []) + _extra, key=LOT_RULE_IDS.index)


@pytest.mark.parametrize("name", OFFICIAL_READ)
def test_official_cen_examples_pass_the_lot_without_any_violation(tmp_path, name):
    """Les exemples officiels CEN qui atteignent les règles (spécification exacte, valides au schéma D16B)
    passent les quarante-cinq règles (sept du lot 1, dix-huit gardes, dix règles de totaux du lot 4, dix règles du
    lot 5) sans aucune violation."""
    report = _run(OFFICIAL / name, tmp_path, service_context=TARGET).report
    assert report["xsd_status"] == "PASSED" and report["ruleset_used"] == [RULESET]
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT" and report["code_statut"] == 250
    scope = report["portee_validation"]
    # R18, lot 2 — attendu actualisé (avant : 7 règles appelées, 7 évaluées) : 16 et 16 — chaque exemple officiel lu porte un bloc de totaux.
    # R18, lot 3 — attendu actualisé (avant : 16 règles appelées, 16 évaluées) : 25 et 25.
    # R18, lot 4 — attendu actualisé (avant : 25 règles appelées, 25 évaluées pour chaque exemple) : 35 appelées ; 35 évaluées, sauf
    # pour les deux exemples sans montant total de TVA (montant total TTC égal au montant total hors TVA) : BR-CO-14
    # y est sans objet, BR-CO-15 y est satisfaite par sa seconde branche.
    # R18, lot 5 — attendu actualisé (avant : 35 règles appelées ; 35 évaluées, 34 pour les deux exemples sans montant total
    # de TVA, où seule BR-CO-14 était sans objet) : 45 appelées ; règles sans objet de chaque exemple, écrites à la main —
    #   - sans remise ni charge portant une catégorie de TVA : BR-CL-17 ;
    #   - sans moyen de paiement (exemple 6) : BR-CL-16 ;
    #   - sans montant total de TVA (exemple 7, XRechnung-O) : BR-CO-14 et BR-CL-03 ; leur seule ventilation, de
    #     catégorie O au régime VAT, est captée par une règle antérieure du fichier source (BR-CO-17 sans objet) et
    #     n'est pas de catégorie S (BR-S-09 sans objet).
    not_applicable = OFFICIAL_NOT_APPLICABLE.get(name, [])
    # R18, lot 6 — attendu actualisé (avant : 45 appelées, « 45 - len(not_applicable) » évaluées) : 55.
    # R18, lot 7 — attendu actualisé (avant : 55 appelées, « 55 - len(not_applicable) » évaluées) : 65.
    # R18, lot 8 — attendu actualisé (avant : 65 appelées, « 65 - len(not_applicable) » évaluées) : 74.
    assert scope["regles_appelees"] == 74 and scope["violations"] == 0
    assert scope["regles_evaluees"] == 74 - len(not_applicable)
    assert scope["detail_non_evaluees"] == [
        {"regle": rule, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
        for rule in not_applicable]


def test_official_examples_are_all_accounted_for():
    assert sorted(OFFICIAL_READ + OFFICIAL_REFUSED) == sorted(path.name for path in OFFICIAL.glob("*.xml"))
    assert len(OFFICIAL_READ) == 13 and len(OFFICIAL_REFUSED) == 3


@pytest.mark.parametrize("fixture", STOPPED_BY_STRUCTURE)
def test_multiple_occurrences_are_stopped_by_the_structure_before_any_rule(monkeypatch, tmp_path, fixture):
    """Le schéma D16B n'admet qu'une occurrence du numéro, du code de type, de la date d'émission et de la
    devise : plusieurs occurrences sont refusées par le contrôle de structure, aucune règle n'est appelée."""
    spies = _Spies(monkeypatch)
    report = _run(SYN / fixture, tmp_path, service_context=TARGET).report
    assert report["xsd_status"] == "FAILED" and report["validation_level"] == "XSD_ONLY"
    assert report["ruleset_used"] == [] and spies.rules_called() == set() and spies.steps["dispatch_rules"] == 0
    assert {error["code"] for error in report["erreurs"]} == {"IRR_SYNTAX"}
    assert report["portee_validation"]["regles_appelees"] == 0
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : la mention s'arrêtait à « … n'a pas été établie. ») :
    # la phrase de la clause C12 suit, sous cible explicite.
    assert report["portee_validation"]["mention"] == (
        "Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. La conformité à "
        "EN 16931 (CII D16B) n'a pas été établie. La version du format CII utilisée par l'émetteur ne peut pas "
        "être établie à partir du document.")


# ============================================================
# Règles interceptées par la sélection : jamais livrées, jamais évaluées
# ============================================================

def test_intercepted_rules_are_a_closed_list_never_delivered():
    assert [entry[0] for entry in cii.INTERCEPTED_UPSTREAM] == list(INTERCEPTED)
    assert {entry[0]: entry[1] for entry in cii.INTERCEPTED_UPSTREAM} == {k: v[0] for k, v in INTERCEPTED.items()}
    assert {entry[2] for entry in cii.INTERCEPTED_UPSTREAM} == {"SELECTION_DU_PROFIL"}
    assert not set(INTERCEPTED) & set(LOT_RULE_IDS)
    assert not any(key.split(".", 1)[-1] in INTERCEPTED for key in dispatcher.IMPLEMENTATION_BINDINGS
                   if key.startswith("EN16931-CII."))
    # Les dix règles du lot : sept livrées, trois interceptées.
    assert len(LOT1_RULE_IDS) + len(INTERCEPTED) == 10
    # Lot 2 : aucune des neuf gardes n'est interceptée (le schéma admet chaque montant plusieurs fois).
    assert not set(INTERCEPTED) & set(LOT2_RULE_IDS)
    # Lot 3 : aucune des neuf gardes suivantes ne l'est non plus.
    assert not set(INTERCEPTED) & set(LOT3_RULE_IDS)


def _spec_assertions(parameter_ids):
    """Les trois assertions officielles, évaluées à la main sur une déclaration (un seul
    rsm:ExchangedDocumentContext, imposé par le schéma) : (BR-01, CII-SR-009, CII-SR-010). BR-01 vaut None
    lorsque normalize-space recevrait plusieurs nœuds (erreur de type XPath 2.0)."""
    identifiers = [value for ids in parameter_ids for value in ids]
    if len(identifiers) > 1:
        br_01 = None
    else:
        br_01 = bool(identifiers) and re.sub("[ \t\r\n]+", " ", identifiers[0]).strip(" ") != ""
    return br_01, len(parameter_ids) == 1, len(identifiers) == 1


def test_a_document_confirmed_by_the_selection_can_never_violate_the_intercepted_rules():
    """Preuve par énumération : sur toutes les déclarations de zéro à trois paramètres portant chacun de
    zéro à deux identifiants (valeur exacte, vide, espaces, valeur entourée d'espaces, autre valeur), la
    politique de sélection ne confirme la cible que si les trois assertions sont vraies — et toute
    déclaration qui en viole une est refusée."""
    values = (SPECIFICATION, "", " \n", " " + SPECIFICATION + " ", "urn:exemple:autre")
    shapes = [()] + [(v,) for v in values] + [pair for pair in itertools.product(values, repeat=2)]
    confirmed, violating = 0, 0
    for count in range(4):
        for parameter_ids in itertools.product(shapes, repeat=count):
            outcome = evaluate_cii_specification_policy(
                CiiSpecificationDeclaration(parameter_ids=tuple(parameter_ids)), CII_SPECIFICATION_IDS[PROFILE_ID])
            assertions = _spec_assertions(parameter_ids)
            if outcome.target_confirmed:
                confirmed += 1
                assert assertions == (True, True, True), parameter_ids
            if assertions != (True, True, True):
                violating += 1
                assert outcome.target_confirmed is False, parameter_ids
    assert confirmed == 1 and violating > 1000                                 # une seule déclaration est confirmée


@pytest.mark.parametrize("rule_id, fixture", [(rule_id, fixture) for rule_id, (_c, fixtures) in INTERCEPTED.items()
                                              for fixture in fixtures])
def test_intercepted_rule_proof_fixture_is_refused_by_the_selection(monkeypatch, tmp_path, rule_id, fixture):
    """Sur chaque fixture de preuve, l'assertion officielle est fausse (évaluation indépendante), et la
    sélection refuse le document avant tout contrôle : aucune règle n'est appelée."""
    _line, _context_line, context, test = OFFICIAL_ASSERTIONS[rule_id]
    outcomes = _xpath1(FIX / fixture, context, test)
    assert outcomes and not all(outcomes), (rule_id, fixture, outcomes)
    spies = _Spies(monkeypatch)
    result = _run(FIX / fixture, tmp_path, service_context=TARGET)
    assert result.trace.cii_specification_policy.target_confirmed is False
    assert spies.nothing_was_executed() and spies.rules_called() == set()
    assert result.report["processing_status"] == "UNSUPPORTED_PROFILE" and result.report["ruleset_used"] == []
    assert result.report["portee_validation"]["regles_appelees"] == 0
    assert result.report["portee_validation"]["regles_evaluees"] == 0


def test_every_document_that_reaches_the_rules_satisfies_the_intercepted_assertions(tmp_path):
    """Sur tout le corpus : un document qui atteint les règles satisfait les trois assertions interceptées
    (évaluation indépendante), et le rapport ne les compte jamais."""
    reached = 0
    for path in sorted(FIX.rglob("*.xml")):
        if path.name.startswith(("cii_entree_", "cii_racine_")):
            continue
        report = _run(path, tmp_path / path.stem, service_context=TARGET).report
        if not report["ruleset_used"]:
            continue
        reached += 1
        for rule_id in INTERCEPTED:
            _line, _context_line, context, test = OFFICIAL_ASSERTIONS[rule_id]
            assert _xpath1(path, context, test) == [True], (path.name, rule_id)
        assert report["portee_validation"]["regles_appelees"] == LOT_SIZE          # R18, lot 2 — avant : 7
        assert not set(_rules(report)) & set(INTERCEPTED)
    # R18, lot 2 — attendu actualisé (avant : 52 documents) : 65, les 13 fixtures du lot 2 qui atteignent les règles comprises.
    # R18, lot 3 — attendu actualisé (avant : 65 documents) : 78, les 13 fixtures du lot 3 qui atteignent les règles comprises.
    # R18, lot 4 — attendu actualisé (avant : 78 documents) : 125, les 47 fixtures du lot 4 comprises (toutes atteignent les règles).
    # R18, lot 5 — attendu actualisé (avant : 125 documents) : 165, les 40 fixtures du lot 5 comprises (toutes atteignent les règles).
    # R18, lot 6 — attendu actualisé (avant : 165 documents) : 194, les 29 fixtures du lot 6 qui atteignent les règles comprises.
    # R18, lot 7 — attendu actualisé (avant : 194 documents) : 242, les 48 fixtures du lot 7 qui atteignent les règles comprises.
    # R18, lot 8 — attendu actualisé (avant : 242 documents) : 305, les 63 fixtures du lot 8 qui atteignent les règles comprises.
    assert reached == len(FIXTURE_VIOLATIONS) + len(OFFICIAL_READ) == 305


def test_second_document_context_is_stopped_by_the_structure(monkeypatch, tmp_path):
    """Un second rsm:ExchangedDocumentContext, sans paramètre, violerait CII-SR-009 sans que la déclaration
    change (un seul paramètre, un seul identifiant, valeur exacte) : la sélection confirme la cible, et
    c'est le schéma — un seul contexte de document — qui arrête le document. Aucune règle n'est appelée."""
    tree = etree.parse(str(REFERENCE))
    root = tree.getroot()
    (context,) = root.findall("{%s}ExchangedDocumentContext" % NS_RSM)
    context.addnext(etree.Element("{%s}ExchangedDocumentContext" % NS_RSM))
    path = tmp_path / "deux_contextes.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    _line, _context_line, sr_009_context, sr_009_test = OFFICIAL_ASSERTIONS["CII-SR-009"]
    assert _xpath1(path, sr_009_context, sr_009_test) == [True, False]
    spies = _Spies(monkeypatch)
    result = _run(path, tmp_path / "rapports", service_context=TARGET)
    assert result.trace.cii_specification_policy.target_confirmed is True
    assert result.report["xsd_status"] == "FAILED" and result.report["ruleset_used"] == []
    assert spies.rules_called() == set()


# ============================================================
# Isolation des syntaxes et des profils
# ============================================================

def test_no_cii_rule_runs_on_a_ubl_or_aife_document(monkeypatch, tmp_path):
    spies = _Spies(monkeypatch)
    reports = [
        _run(UBL_INVOICE, tmp_path / "1").report,
        _run(UBL_CREDIT_NOTE, tmp_path / "2").report,
        _run(PEPPOL_INVOICE, tmp_path / "3").report,
        _run(AIFE_INVOICE, tmp_path / "4", service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE).report,
        validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "5")),
        _run(UBL_INVOICE, tmp_path / "6", service_context=TARGET).report,           # cible CII sur un document UBL
        _run(AIFE_INVOICE, tmp_path / "7", service_context=TARGET).report,
    ]
    assert spies.parsers["cii_invoice"] == 0
    assert not any(key.startswith("EN16931-CII.") for key in spies.rules_called())
    assert spies.rules_called()                                                # les règles UBL, elles, s'exécutent
    for report in reports:
        assert RULESET not in report["ruleset_used"]
    for report in reports[-2:]:
        assert report["processing_status"] == "UNSUPPORTED_PROFILE" and report["xsd_used"] is None


@pytest.mark.parametrize("fixture", ["cii_valide_reference.xml", "cii_r18_lot1_multi_erreurs.xml",
                                     "cii_donnees_multi_lignes_taux_remises_charges.xml"])
def test_no_ubl_aife_or_peppol_rule_runs_on_a_cii_document(monkeypatch, tmp_path, fixture):
    spies = _Spies(monkeypatch)
    contexts = [None, TARGET, LEGACY_AIFE_BASE_INVOICE_SERVICE] + [
        ValidationTargetContext(profile_id=pid)
        for pid in ("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE")]
    for index, context in enumerate(contexts):
        report = _run(SYN / fixture, tmp_path / str(index), service_context=context).report
        # Avenant A4 du 20/11/2026 — attendus actualisés (avant : `[RULESET] if context is TARGET else []` ;
        # `spies.rules[key] == 1` ; parser CII 1 ; dispatch 1). Ces trois documents déclarent la spécification
        # exacte et sont valides au schéma D16B : sans cible, le profil de validation est choisi par
        # compatibilité structurelle et ils sont contrôlés de la même façon. Les règles CII, et elles seules,
        # s'exécutent donc dans deux parcours.
        assert report["ruleset_used"] == ([RULESET] if context is TARGET or context is None else [])
    assert spies.rules_called() == set(LOT_IMPLEMENTATION_IDS)                 # les règles CII, et elles seules
    assert all(spies.rules[key] == 2 for key in LOT_IMPLEMENTATION_IDS)        # sans cible, et sous la cible D16B
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 2, "ubl_invoice_en16931": 0}
    assert spies.steps["dispatch_rules"] == 2


def test_rule_functions_refuse_every_other_model():
    ubl_invoice = parse_ubl_invoice(str(UBL_INVOICE))
    credit_note = parse_ubl_creditnote(str(UBL_CREDIT_NOTE))
    assert isinstance(ubl_invoice, UblInvoice) and isinstance(credit_note, CreditNote)
    for function in CHECKS.values():
        for model in (ubl_invoice, credit_note, object(), None):
            with pytest.raises(TypeError) as error:
                function(model)
            assert str(error.value) == "CII_INVOICE_MODEL_REQUIRED"
    for implementation_id in LOT_IMPLEMENTATION_IDS:
        with pytest.raises(TypeError):
            cii.evaluation_scope(implementation_id, ubl_invoice)
    with pytest.raises(KeyError):
        cii.evaluation_scope("EN16931-INV.BR-02", _reference())
    # Réciproquement : les règles UBL de même identifiant officiel refusent le modèle CII.
    for function in (cn_rules.check_cn_br_02, cn_rules.check_cn_br_04, cn_rules.check_cn_br_05):
        with pytest.raises(TypeError):
            function(_reference())
    for function in (peppol.check_peppol_r003, peppol.check_peppol_f001):
        with pytest.raises(TypeError):
            function(_reference())
    # Le dispatcher refuse le ruleset CII pour un autre modèle, avant tout appel.
    with pytest.raises(ValueError) as error:
        dispatcher.dispatch_rules(ubl_invoice, _resolution())
    assert str(error.value) == "MODEL_TYPE_INCOMPATIBLE"


# ============================================================
# Règle par règle, sur le modèle : limites et cas que le schéma n'admet pas
# ============================================================

def _text(element, value, path=None, line=None):
    return CiiText(element=element, raw_text=value, location=CiiLocation(path, line) if path else None)


def test_reference_model_satisfies_every_rule_and_scope():
    invoice = _reference()
    for implementation_id, _rule_id, _coverage, function in cii.IMPLEMENTATIONS:
        assert function(invoice) == []
        # R18, lot 5 — attendu actualisé (avant : « == EVALUATED » pour toute règle) : sans remise ni charge, BR-CL-17 est sans objet.
        # R18, lot 8 — attendu actualisé (avant : seule BR-CL-17 sans objet) : sans remise ni charge de niveau document,
        # BR-31 à BR-33 et BR-36 à BR-38 le sont aussi.
        assert cii.evaluation_scope(implementation_id, invoice) == (
            NOT_APPLICABLE if _rule_id in [CL17] + DOCUMENT_LEVEL_RULES else EVALUATED)


@pytest.mark.parametrize("rule_id, attribute, field_name, bt", [
    (BR02, "document_ids", "Numéro de la facture", "BT-1"),
    (BR04, "type_codes", "Code de type de la facture", "BT-3"),
    (BR05, "invoice_currency_codes", "Code de devise du document", "BT-5"),
])
def test_normalize_space_rules_absent_blank_limit_and_multiple(rule_id, attribute, field_name, bt):
    check, implementation_id = CHECKS[rule_id], IMPLEMENTATION_OF[rule_id]
    element = {"document_ids": "ram:ID", "type_codes": "ram:TypeCode",
               "invoice_currency_codes": "ram:InvoiceCurrencyCode"}[attribute]
    # Absent : normalize-space(()) vaut '' — violation.
    invoice = _reference()
    setattr(invoice, attribute, [])
    (error,) = check(invoice)
    assert (error.rule_id, error.bt, error.field_name, error.code) == (rule_id, bt, field_name, "REJ_SEMAN")
    assert cii.evaluation_scope(implementation_id, invoice) == EVALUATED
    # Vide, espaces XML : violation. Espace insécable, autre caractère d'espacement, valeur : satisfaite.
    for value, violated in (("", True), (" ", True), ("\t\r\n ", True), (" ", False), (" ", False),
                            ("\u000b", False), (" x ", False), ("0", False)):
        invoice = _reference()
        setattr(invoice, attribute, [_text(element, value)])
        assert bool(check(invoice)) is violated, repr(value)
    # Plusieurs occurrences (que le schéma n'admet pas) : erreur de type XPath — non évaluable, aucune
    # violation, dans un ordre comme dans l'autre, même si l'une d'elles est vide.
    for values in (("A", "B"), ("B", "A"), ("", "A"), ("A", ""), ("", "")):
        invoice = _reference()
        setattr(invoice, attribute, [_text(element, value) for value in values])
        assert check(invoice) == []
        assert cii.evaluation_scope(implementation_id, invoice) == MULTIPLE_VALUES


def test_br_03_reads_only_the_date_string_declared_with_format_102():
    def with_dates(*dates):
        invoice = _reference()
        invoice.issue_date_times = [CiiDateTimeString(raw_text=value, format=fmt) for value, fmt in dates]
        return invoice

    scope = lambda invoice: cii.evaluation_scope(IMPLEMENTATION_OF[BR03], invoice)   # noqa: E731
    assert cii.check_br_03(with_dates(("20260315", "102"))) == []
    assert cii.check_br_03(with_dates(("2026-03-15", "102"))) == []            # la forme relève de CII-DT-097
    assert cii.check_br_03(with_dates((" ", "102"))) == []                # espace insécable : du contenu
    for dates in ((), (("", "102"),), ((" \n", "102"),), (("20260315", None),), (("20260315", "610"),),
                  (("20260315", "102 "),), (("20260315", " 102"),), (("20260315", ""),)):
        (error,) = cii.check_br_03(with_dates(*dates))
        assert (error.rule_id, error.bt, error.field_name) == (BR03, "BT-2", "Date d'émission de la facture")
        assert scope(with_dates(*dates)) == EVALUATED
    # Une date au format 102 et une autre à un autre format : seule la première est lue — satisfaite.
    assert cii.check_br_03(with_dates(("20260315", "102"), ("x", "610"))) == []
    assert cii.check_br_03(with_dates(("x", "610"), ("20260315", "102"))) == []
    # Deux dates au format 102 (que le schéma n'admet pas) : non évaluable, dans les deux ordres.
    for dates in ((("20260315", "102"), ("20260316", "102")), (("20260316", "102"), ("20260315", "102")),
                  (("", "102"), ("20260315", "102"))):
        assert cii.check_br_03(with_dates(*dates)) == [] and scope(with_dates(*dates)) == MULTIPLE_VALUES


def test_cii_sr_014_counts_the_type_codes_of_each_exchanged_document():
    def with_codes(*values):
        invoice = _reference()
        invoice.exchanged_document_blocks = [CiiExchangedDocument(
            type_codes=[_text("ram:TypeCode", value) for value in values],
            location=CiiLocation("/rsm:CrossIndustryInvoice/rsm:ExchangedDocument", 12))]
        return invoice

    assert cii.check_cii_sr_014(with_codes("380")) == []
    assert cii.check_cii_sr_014(with_codes("")) == []                          # un élément vide existe : compté
    (none,) = cii.check_cii_sr_014(with_codes())
    assert (none.received_value, none.expected_value, none.line) == ("0", "1", 12)
    assert none.xml_tag == "/rsm:CrossIndustryInvoice/rsm:ExchangedDocument/ram:TypeCode"
    (several,) = cii.check_cii_sr_014(with_codes("380", "381"))                # cas que le schéma n'admet pas
    assert several.received_value == "2" and "il en comporte 2" in several.message
    assert cii.check_cii_sr_014(with_codes("380", "380")) != []
    # Sans rsm:ExchangedDocument (cas que le schéma n'admet pas) : contexte absent.
    invoice = _reference()
    invoice.exchanged_document_blocks = []
    assert cii.check_cii_sr_014(invoice) == []
    assert cii.evaluation_scope(IMPLEMENTATION_OF[SR014], invoice) == NOT_APPLICABLE


# Valeur -> la date satisfait-elle l'assertion ? (écrit à la main d'après l'expression régulière officielle :
# espaces XML de bord admis ; « \d » : tout chiffre décimal Unicode ; mois 01 à 12 ; jour 01 à 31.)
FORMAT_102_CASES = {
    "20260315": True, " 20260315 ": True, "\t20260315\n": True, "20260315\r": True, "20260315\n\n": True,
    "20260231": True, "20260229": True, "20260431": True, "00000101": True, "99991231": True,
    "20260131": True, "20261201": True, "20260110": True, "20260120": True, "20260130": True,
    "٢٠٢٦0315": True,                                      # année en chiffres arabes-indiens
    "２０２６0315": True,                                      # année en chiffres pleine chasse
    "2026٠315": False,                                                    # mois : chiffres ASCII seulement
    "2026-03-15": False, "20261301": False, "20260001": False, "20260100": False, "20260132": False,
    "20260140": False, "20261232": False, "2026031": False, "202603155": False, "2026 0315": False,
    "20260315T": False, "+20260315": False, "": False, " ": False, "\n": False,
    "20260315 ": False, " 20260315": False, "20260315 ": False, "20260315\u000b": False,
    "20260315\u000c": False, "20260315\u0085": False, "15/03/2026": False, "20260315Z": False,
}


@pytest.mark.parametrize("value", sorted(FORMAT_102_CASES), ids=[repr(v) for v in sorted(FORMAT_102_CASES)])
def test_cii_dt_097_expression_table(value):
    invoice = _reference()
    invoice.date_time_strings = [CiiDateTimeString(raw_text=value, format="102", parent_element="ram:IssueDateTime")]
    errors = cii.check_cii_dt_097(invoice)
    assert (errors == []) is FORMAT_102_CASES[value]
    if errors:
        assert (errors[0].rule_id, errors[0].expected_value) == (DT097, "AAAAMMJJ")


def test_cii_dt_097_context_is_the_format_102_date_string_wherever_it_is():
    invoice = _reference()
    # Hors contexte : autre format, format absent, « 102 » écrit autrement — jamais contrôlés.
    invoice.date_time_strings = [CiiDateTimeString(raw_text="n'importe quoi", format=fmt)
                                 for fmt in (None, "", "610", "102 ", " 102", "0102", "102.0")]
    assert cii.check_cii_dt_097(invoice) == []
    assert cii.evaluation_scope(IMPLEMENTATION_OF[DT097], invoice) == NOT_APPLICABLE
    invoice.date_time_strings.append(CiiDateTimeString(raw_text="x", format="102"))
    assert len(cii.check_cii_dt_097(invoice)) == 1
    assert cii.evaluation_scope(IMPLEMENTATION_OF[DT097], invoice) == EVALUATED
    # Chaque date du contexte est contrôlée : une violation par date fautive, dans l'ordre du document.
    invoice.date_time_strings = [CiiDateTimeString(raw_text=value, format="102") for value in ("a", "20260315", "b")]
    assert [error.received_value for error in cii.check_cii_dt_097(invoice)] == ["a", "b"]


def _tax(element="ram:ApplicableTradeTax", parent="ram:ApplicableHeaderTradeSettlement", codes=()):
    return CiiTradeTax(element=element, parent_element=parent,
                       type_codes=[_text("ram:TypeCode", code) for code in codes])


def test_cii_dt_037_is_an_exact_comparison_on_every_trade_tax_element():
    def errors(*taxes):
        invoice = _reference()
        invoice.trade_taxes = list(taxes)
        return cii.check_cii_dt_037(invoice)

    assert errors(_tax(codes=("VAT",))) == [] and errors(_tax()) == []         # « VAT », ou aucun code
    for value in ("vat", "Vat", " VAT", "VAT ", "VAT\n", " VAT", "GST", "", " ", "VAT1", "TVA"):
        (error,) = errors(_tax(codes=(value,)))
        assert (error.rule_id, error.bt, error.field_name, error.expected_value) == (DT037, "", "Régime de taxe", "VAT")
        assert error.received_value == (value or None)
    # Comparaison générale : avec plusieurs codes (que le schéma n'admet pas), il suffit que l'un vaille « VAT »,
    # dans un ordre comme dans l'autre ; aucun : une violation qui les cite tous.
    assert errors(_tax(codes=("GST", "VAT"))) == [] and errors(_tax(codes=("VAT", "GST"))) == []
    (error,) = errors(_tax(codes=("GST", "TAX")))
    assert "« GST » et « TAX »" in error.message and error.received_value == "GST ; TAX"
    # Chaque élément de taxe est contrôlé, quel que soit son nom ; une violation par élément fautif.
    assert len(errors(_tax(codes=("X",)), _tax("ram:CategoryTradeTax", "ram:SpecifiedTradeAllowanceCharge", ("VAT",)),
                      _tax("ram:AppliedTradeTax", "ram:SpecifiedLogisticsServiceCharge", ("Y",)))) == 2
    invoice = _reference()
    invoice.trade_taxes = []
    assert cii.check_cii_dt_037(invoice) == []
    assert cii.evaluation_scope(IMPLEMENTATION_OF[DT037], invoice) == NOT_APPLICABLE
    invoice.trade_taxes = [_tax()]
    assert cii.evaluation_scope(IMPLEMENTATION_OF[DT037], invoice) == EVALUATED


def test_parser_reads_every_trade_tax_element_and_every_date_string_of_the_document():
    """Contextes « // » : le modèle porte chaque élément ram dont le nom se termine par « TradeTax » et
    chaque udt:DateTimeString, où qu'ils soient (comptage indépendant sur le fichier)."""
    for name in ("cii_r18_dt037_remises_et_autres_elements.xml", "cii_r18_dt097_dates_partout.xml",
                 "cii_donnees_multi_lignes_taux_remises_charges.xml"):
        root = etree.parse(str(SYN / name)).getroot()
        taxes = [node for node in root.iter() if isinstance(node.tag, str)
                 and etree.QName(node).namespace == NS_RAM and etree.QName(node).localname.endswith("TradeTax")]
        dates = root.findall(".//{%s}DateTimeString" % NS["udt"])
        invoice = parse_cii_invoice(str(SYN / name))
        assert [tax.location.line for tax in invoice.trade_taxes] == [node.sourceline for node in taxes]
        assert [date.location.line for date in invoice.date_time_strings] == [node.sourceline for node in dates]
        assert [date.format for date in invoice.date_time_strings] == [node.get("format") for node in dates]
    invoice = parse_cii_invoice(str(SYN / "cii_r18_dt037_remises_et_autres_elements.xml"))
    assert [tax.element for tax in invoice.trade_taxes] == [
        "ram:ApplicableTradeTax", "ram:ApplicableTradeTax", "ram:CategoryTradeTax", "ram:ApplicableTradeTax",
        "ram:CategoryTradeTax", "ram:SubtotalCalculatedTradeTax"]


def test_model_additions_of_the_lot_are_read_as_declared():
    """Ajouts du lot au modèle : racine, blocs rsm:ExchangedDocument, emplacement du règlement."""
    invoice = _reference()
    # La balise ouvrante de la racine s'étend des lignes 3 à 6 du fichier : la ligne connue est sa dernière.
    assert invoice.root_location == CiiLocation("/rsm:CrossIndustryInvoice", 6)
    (block,) = invoice.exchanged_document_blocks
    assert block.location == CiiLocation("/rsm:CrossIndustryInvoice/rsm:ExchangedDocument", 12)
    assert [(i.raw_text, i.location.line) for i in block.ids] == [("FA-CII-2026-0017", 13)]
    assert [(c.raw_text, c.location.line) for c in block.type_codes] == [("380", 14)]
    (issue,) = block.issue_date_times
    assert issue.element == "ram:IssueDateTime" and issue.location.line == 15 and issue.date_times == []
    assert [(d.raw_text, d.format, d.location.line) for d in issue.date_time_strings] == [("20260315", "102", 16)]
    assert invoice.header_settlement_locations == [CiiLocation(
        "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement", 70)]
    # Les données déjà lues à R17 le sont à l'identique.
    assert [i.raw_text for i in invoice.document_ids] == ["FA-CII-2026-0017"] == [i.raw_text for i in block.ids]
    assert invoice.type_codes == block.type_codes and invoice.issue_date_times == issue.date_time_strings
    # Date et heure (autre forme admise par le schéma) : lue telle quelle, aucune date calculée.
    other = parse_cii_invoice(str(SYN / "cii_r18_br03_date_heure.xml"))
    (issue,) = other.exchanged_document_blocks[0].issue_date_times
    assert issue.date_time_strings == [] and other.issue_date_times == []
    assert [(d.element, d.raw_text, d.location.line) for d in issue.date_times] == [
        ("udt:DateTime", "2026-03-15T00:00:00", 16)]


# ============================================================
# Portée NON ÉVALUABLE : publiée, jamais comptée évaluée
# ============================================================

def test_not_evaluable_rule_is_published_and_never_counted_as_evaluated(monkeypatch, tmp_path):
    """Deux numéros de facture ne passent pas le schéma ; le cas est rejoué avec un modèle modifié après
    lecture : BR-02 est appelée, non évaluable, sans violation, et jamais comptée comme évaluée."""
    real = validator.PARSER_BINDINGS["cii_invoice"]

    def two_numbers(path):
        invoice = real(path)
        invoice.document_ids = invoice.document_ids + [copy.deepcopy(invoice.document_ids[0])]
        return invoice

    monkeypatch.setattr(validator, "PARSER_BINDINGS", {**validator.PARSER_BINDINGS, "cii_invoice": two_numbers})
    result = _run(REFERENCE, tmp_path, service_context=TARGET)
    trace, report = result.trace, result.report
    assert trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS and _rules(report) == []
    assert trace.rule_scope.called == LOT_RULE_IDS
    # R18, lot 5 — attendu actualisé (avant : évaluées = toutes sauf BR-02) : BR-CL-17 est sans objet pour la facture de référence.
    # R18, lot 8 — attendu actualisé (avant : seule BR-CL-17 sans objet) : BR-31 à BR-33 et BR-36 à BR-38 le sont aussi.
    reference_not_applicable = (CL17,) + tuple(DOCUMENT_LEVEL_RULES)
    assert trace.rule_scope.evaluated == tuple(r for r in LOT_RULE_IDS if r != BR02 and r not in reference_not_applicable)
    assert trace.rule_scope.not_applicable == tuple((r, "CONTEXTE_ABSENT") for r in reference_not_applicable)
    assert trace.rule_scope.not_evaluable == ((BR02, "VALEURS_MULTIPLES"),)
    scope = report["portee_validation"]
    # R18, lot 2 — attendu actualisé (avant : 7 appelées, 6 évaluées, 7 applicables, « (6 règle(s) évaluée(s)) ») : 16, 15, 16.
    # R18, lot 3 — attendu actualisé (avant : 16 appelées, 15 évaluées, 16 applicables, « (15 règle(s) évaluée(s)) ») : 25, 24, 25.
    # R18, lot 4 — attendu actualisé (avant : 25 appelées, 24 évaluées, 25 applicables, « (24 règle(s) évaluée(s)) ») : 35, 34, 35.
    # R18, lot 5 — attendu actualisé (avant : 35 appelées, 34 évaluées, 1 non évaluée, 35 applicables, « (34 règle(s) évaluée(s)) »,
    # détail réduit à BR-02) : 45, 43, 2, 44 — BR-CL-17, sans objet, précède BR-02 dans le détail (sans objet, puis non évaluables).
    # R18, lot 6 — attendu actualisé (avant : 45, 43, 2, 44 et « (43 règle(s) évaluée(s)) ») : 55, 53, 2, 54.
    # R18, lot 7 — attendu actualisé (avant : 55, 53, 2, 54 et « (53 règle(s) évaluée(s)) ») : 65, 63, 2, 64.
    # R18, lot 8 — attendu actualisé (avant : 65, 63, 2, 64, détail ouvert par BR-CL-17 seule et « (63 règle(s) évaluée(s)) ») :
    # 74, 66, 8, 67 — les six règles des remises et des charges, sans objet, suivent BR-CL-17 dans le détail.
    assert scope["regles_appelees"] == 74 and scope["regles_evaluees"] == 66 and scope["regles_non_evaluees"] == 8
    assert scope["regles_applicables"] == 67 and scope["violations"] == 0
    assert scope["detail_non_evaluees"] == [{"regle": r, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
                                         for r in reference_not_applicable] + [{
        "regle": BR02, "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES",
        "explication": "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté"}]
    assert "(66 règle(s) évaluée(s))" in scope["mention"]                  # R18, lot 8 — avant : « (63 règle(s) évaluée(s)) »
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


def test_scope_summary_on_the_model_for_each_not_evaluable_rule():
    for rule_id, attribute in ((BR02, "document_ids"), (BR04, "type_codes"), (BR05, "invoice_currency_codes"),
                               (BR03, "issue_date_times")):
        invoice = _reference()
        values = getattr(invoice, attribute)
        setattr(invoice, attribute, values + [copy.deepcopy(values[0])])
        result = dispatcher.dispatch_rules(invoice, _resolution())
        summary = dispatcher.summarize_rule_scope(invoice, result)
        assert result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS and result.errors == ()
        assert summary.not_evaluable == ((rule_id, "VALEURS_MULTIPLES"),) and rule_id not in summary.evaluated
        # R18, lot 5 — attendu actualisé (avant : « LOT_SIZE - 1 ») : BR-CL-17, sans objet pour la facture de référence, n'est pas évaluée non plus.
        # R18, lot 8 — attendu actualisé (avant : « LOT_SIZE - 2 », seule BR-CL-17 sans objet) : les six règles des remises et
        # des charges de niveau document sont aussi sans objet pour la facture de référence.
        assert len(summary.evaluated) == LOT_SIZE - 2 - 6 and summary.violation_count == 0   # R18, lot 2 — avant : 6
        assert summary.not_applicable == tuple((r, "CONTEXTE_ABSENT") for r in [CL17] + DOCUMENT_LEVEL_RULES)


# ============================================================
# Désignations : lignes, dates, éléments de taxe
# ============================================================

def test_line_label_follows_the_ubl_convention():
    line = CiiLineItem(position=2, line_ids=[_text("ram:LineID", "2")])
    assert cii._line_label(line) == "ligne de facture n° 2"
    line.line_ids = [_text("ram:LineID", " A-7 ")]
    assert cii._line_label(line) == "ligne de facture n° 2 (identifiant « A-7 »)"
    line.line_ids = [_text("ram:LineID", "A"), _text("ram:LineID", "B")]          # aucun choix entre deux identifiants
    assert cii._line_label(line) == "ligne de facture n° 2"
    line.line_ids = []
    assert cii._line_label(line) == "ligne de facture n° 2"


def test_date_designations_are_the_terms_the_source_establishes():
    root = "/rsm:CrossIndustryInvoice"
    transaction = root + "/rsm:SupplyChainTradeTransaction"
    line = CiiLineItem(position=3, line_ids=[_text("ram:LineID", "L3")],
                       location=CiiLocation(transaction + "/ram:IncludedSupplyChainTradeLineItem[3]", 50))
    invoice = CiiInvoice(line_items=[line])
    cases = {
        root + "/rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString":
            ("La date d'émission de la facture", "Date d'émission de la facture", "BT-2"),
        transaction + "/ram:ApplicableHeaderTradeDelivery/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime"
                      "/udt:DateTimeString": ("La date de livraison", "Date de livraison", "BT-72"),
        transaction + "/ram:ApplicableHeaderTradeSettlement/ram:BillingSpecifiedPeriod/ram:StartDateTime"
                      "/udt:DateTimeString":
            ("La date de début de la période de facturation", "Date de début de la période de facturation", "BT-73"),
        transaction + "/ram:ApplicableHeaderTradeSettlement/ram:BillingSpecifiedPeriod/ram:EndDateTime"
                      "/udt:DateTimeString":
            ("La date de fin de la période de facturation", "Date de fin de la période de facturation", "BT-74"),
        transaction + "/ram:IncludedSupplyChainTradeLineItem[3]/ram:SpecifiedLineTradeSettlement"
                      "/ram:BillingSpecifiedPeriod/ram:StartDateTime/udt:DateTimeString":
            ("La date de début de la période de facturation de la ligne de facture n° 3 (identifiant « L3 »)",
             "Date de début de la période de facturation de la ligne", "BT-134"),
        transaction + "/ram:IncludedSupplyChainTradeLineItem[3]/ram:SpecifiedLineTradeSettlement"
                      "/ram:BillingSpecifiedPeriod/ram:EndDateTime/udt:DateTimeString":
            ("La date de fin de la période de facturation de la ligne de facture n° 3 (identifiant « L3 »)",
             "Date de fin de la période de facturation de la ligne", "BT-135"),
        # Nommée d'après les éléments du schéma ; le fichier source ne lui rattache aucun terme métier.
        transaction + "/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradePaymentTerms[2]/ram:DueDateDateTime"
                      "/udt:DateTimeString":
            ("La date d'échéance indiquée dans les conditions de paiement", "Date d'échéance", ""),
        # Toute autre date : nom de son élément, sans préfixe ; aucun terme métier.
        transaction + "/ram:ApplicableHeaderTradeSettlement/ram:InvoiceDateTime/udt:DateTimeString":
            ("La date « InvoiceDateTime » placée dans « ApplicableHeaderTradeSettlement »", "Date", ""),
        # La date de livraison n'est nommée qu'à l'emplacement que cite l'assertion (chemin absolu).
        transaction + "/ram:IncludedSupplyChainTradeLineItem[3]/ram:SpecifiedLineTradeDelivery"
                      "/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime/udt:DateTimeString":
            ("La date « OccurrenceDateTime » placée dans « ActualDeliverySupplyChainEvent »", "Date", ""),
    }
    for path, expected in cases.items():
        date = CiiDateTimeString(raw_text="x", format="102", location=CiiLocation(path, 1))
        assert cii._date_designation(invoice, date) == expected, path
    # Sans emplacement (modèle construit sans parser) : nom de l'élément porteur.
    bare = CiiDateTimeString(raw_text="x", format="102", parent_element="ram:IssueDateTime")
    assert cii._date_designation(invoice, bare) == ("La date « IssueDateTime »", "Date", "")


def test_trade_tax_designations(tmp_path):
    invoice = parse_cii_invoice(str(SYN / "cii_r18_dt037_remises_et_autres_elements.xml"))
    assert [cii._trade_tax_designation(invoice, tax) for tax in invoice.trade_taxes] == [
        "l'indication de TVA n° 1 de la ligne de facture n° 1",
        "l'indication de TVA n° 2 de la ligne de facture n° 1",
        "la catégorie de TVA de la remise ou charge n° 1 de la ligne de facture n° 1",
        "la ventilation de TVA n° 1",
        "la catégorie de TVA de la remise ou charge n° 1 appliquée à l'ensemble de la facture",
        "l'élément de taxe « SubtotalCalculatedTradeTax »",
    ]
    rich = parse_cii_invoice(str(SYN / "cii_donnees_multi_lignes_taux_remises_charges.xml"))
    assert [cii._trade_tax_designation(rich, tax) for tax in rich.trade_taxes] == [
        "la TVA de la ligne de facture n° 1", "la TVA de la ligne de facture n° 2",
        "la TVA de la ligne de facture n° 3", "la ventilation de TVA n° 1", "la ventilation de TVA n° 2",
        "la catégorie de TVA de la remise ou charge n° 1 appliquée à l'ensemble de la facture",
        "la catégorie de TVA de la remise ou charge n° 2 appliquée à l'ensemble de la facture",
    ]
    # Sans emplacement, ou plusieurs éléments de même nom hors des emplacements nommés : désignation générale.
    bare = CiiInvoice(trade_taxes=[_tax(codes=("X",))])
    assert cii._trade_tax_designation(bare, bare.trade_taxes[0]) == "l'élément de taxe « ApplicableTradeTax »"
    twice = CiiInvoice(trade_taxes=[
        CiiTradeTax(element="ram:AppliedTradeTax", parent_element="ram:SpecifiedLogisticsServiceCharge",
                    location=CiiLocation("/a/ram:AppliedTradeTax[%d]" % rank, rank)) for rank in (1, 2)])
    assert [cii._trade_tax_designation(twice, tax) for tax in twice.trade_taxes] == [
        "l'élément de taxe « AppliedTradeTax » n° 1", "l'élément de taxe « AppliedTradeTax » n° 2"]


# ============================================================
# Lot 2 — gardes de cardinalité du bloc de totaux (CII-SR-477 à CII-SR-485)
# ============================================================

XSD_RAM = (PROJECT_ROOT / "schemas" / "cii_d16b_scrdm_uncoupled" / "uncefact" / "data" / "standard"
           / "CrossIndustryInvoice_ReusableAggregateBusinessInformationEntity_100pD16B.xsd")
SUMMATION_ELEMENT = "ram:SpecifiedTradeSettlementHeaderMonetarySummation"
# R18, lot 3 — attendu actualisé (avant : les neuf gardes du lot 2) : les dix-huit gardes.
GUARD_FUNCTIONS = {rule_id: CHECKS[rule_id] for rule_id in GUARD_IDS}
# Montant du bloc de totaux sans garde : le total de TVA n'en a aucune (EN 16931 l'admet dans deux devises).
# R18, lot 3 — attendu actualisé (avant : UNGUARDED = ("TaxTotalAmount", "DuePayableAmount"), le montant à payer relevant
# d'une garde d'un lot suivant) : sa garde, CII-SR-487, est livrée — il n'est plus « sans garde ».
UNGUARDED = ("TaxTotalAmount",)


def _amount(name, value, currency=None, line=None):
    return CiiAmount(element="ram:" + name, raw_text=value, currency_id=currency,
                     location=CiiLocation(SUMMATION_CONTEXT + "/ram:" + name, line) if line else None)


def _with_totals(*blocks):
    """Facture de référence dont les blocs de totaux de l'en-tête sont remplacés par `blocks` (un bloc = la
    liste de ses montants, dans l'ordre)."""
    invoice = _reference()
    invoice.header_monetary_summations = [
        CiiMonetarySummation(element=SUMMATION_ELEMENT, amounts=list(amounts),
                             location=CiiLocation(SUMMATION_CONTEXT + ("[%d]" % rank if len(blocks) > 1 else ""),
                                                  90 + 10 * rank))
        for rank, amounts in enumerate(blocks, 1)]
    return invoice


def test_guards_are_a_closed_list_counted_apart_from_coverages_and_complements():
    # R18, lot 3 — attendu actualisé (avant : cii.GUARD_RULE_IDS == LOT2_RULE_IDS, neuf gardes) : dix-huit, lots 2 et 3.
    assert cii.GUARD_RULE_IDS == GUARD_IDS and len(LOT2_RULE_IDS) == len(LOT3_RULE_IDS) == 9 and len(GUARD_IDS) == 18
    assert cii.GUARDED_HEADER_TOTALS == {name: rule_id for rule_id, (_line, name, _bt) in GUARDS.items()}
    # Place dans la composition : à la suite des sept règles du lot 1, dans l'ordre du fichier source.
    # R18, lot 4 — attendu actualisé (avant : tranches « [7:] », les gardes fermaient la composition) : « [7:25] », dix règles les suivent.
    assert cii.IMPLEMENTATION_IDS[7:25] == tuple("EN16931-CII." + rule for rule in GUARD_IDS)   # lot 3 — avant : LOT2_RULE_IDS
    assert get_ruleset(RULESET).implementation_ids[7:25] == cii.IMPLEMENTATION_IDS[7:25]
    for implementation_id, rule_id, coverage, function in cii.IMPLEMENTATIONS[7:25]:
        assert coverage is None and rule_id in GUARDS                        # ni couverture métier, ni complément
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_cii_sr_" + rule_id[-3:]
    assert len({function for function in GUARD_FUNCTIONS.values()}) == 18    # lot 3 — avant : 9 ; dix-huit fonctions distinctes
    # Compteurs cumulés du profil après le lot 3 : 3 couvertures métier, 3 compléments, 18 gardes, 0 liste de codes,
    # 25 règles exécutées, 3 interceptées.
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 8 — attendu actualisé (avant : 16 couvertures métier) : 19.
    assert len({c for c in identifiers if c and c.startswith("COV-CII-")}) == 19        # R18, lot 7 — avant : 14 (lot 6 — avant : 11 ; lot 5 — avant : 9 ; lot 4 — avant : 3)
    assert len({c for c in identifiers if c and c.startswith("SYN-CII-")}) == 3
    # R18, lot 3 — attendu actualisé (avant : 9 gardes, 16 règles exécutées) : 18 et 25.
    # R18, lot 4 — attendu actualisé (avant : 25 règles exécutées, 3 couvertures métier) : 35 et 9 ; toujours 18 gardes, 3 compléments.
    # R18, lot 5 — attendu actualisé (avant : 18 règles sans identifiant de référentiel, 35 règles exécutées) : 25 (18 gardes et
    # 7 règles de listes de codes) et 45 ; toujours 18 gardes, 3 compléments, 3 règles interceptées.
    # R18, lot 6 — attendu actualisé (avant : 45 règles exécutées) : 55 ; toujours 25 règles sans identifiant de référentiel.
    # R18, lot 7 — attendu actualisé (avant : 55 règles exécutées) : 65 ; toujours 25 règles sans identifiant de référentiel.
    # R18, lot 8 — attendu actualisé (avant : 65 règles exécutées) : 74 ; toujours 25 règles sans identifiant de référentiel.
    assert identifiers.count(None) == 25 and len(cii.IMPLEMENTATIONS) == 74 and len(cii.INTERCEPTED_UPSTREAM) == 3
    assert len(cii.GUARD_RULE_IDS) == 18 and len(cii.CODE_LIST_RULE_IDS) == 7
    # Termes métier : ceux du fichier source, les mêmes que ceux que le parser attache aux montants lus.
    from parsers.cii_parser import _HEADER_SUMMATION_BT
    for rule_id, (_line, name, term) in GUARDS.items():
        assert cii._GUARD_BY_RULE[rule_id][0] == name and cii._GUARD_BY_RULE[rule_id][2] == term
        assert _HEADER_SUMMATION_BT.get(name, "") == term
    # Aucune garde n'est créée pour un montant qui n'en a pas dans ce lot.
    for name in UNGUARDED:
        assert name not in cii.GUARDED_HEADER_TOTALS


def test_schema_admits_several_occurrences_of_each_guarded_amount():
    """Aucune des dix-huit gardes n'est interceptée par le contrôle de structure : dans la copie du schéma D16B,
    chacun des dix-huit montants est déclaré 0..n dans le bloc de totaux, lui-même 0..1 dans le règlement."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}
    declared = {element.get("name"): element
                for element in types["TradeSettlementHeaderMonetarySummationType"].iter(xs + "element")}
    for _line, name, _term in GUARDS.values():
        assert declared[name].get("minOccurs") == "0" and declared[name].get("maxOccurs") == "unbounded", name
        assert declared[name].get("type") == "udt:AmountType"
    (block,) = [element for element in types["HeaderTradeSettlementType"].iter(xs + "element")
                if element.get("name") == "SpecifiedTradeSettlementHeaderMonetarySummation"]
    assert block.get("minOccurs") == "0" and block.get("maxOccurs") is None      # le bloc : zéro ou un


# R18, lot 3 — attendu actualisé (avant : paramétré sur LOT2_RULE_IDS, neuf gardes) : les dix-huit gardes.
@pytest.mark.parametrize("rule_id", GUARD_IDS)
def test_guard_counts_the_occurrences_of_its_amount_in_the_header_totals_block(rule_id):
    check, implementation_id = GUARD_FUNCTIONS[rule_id], IMPLEMENTATION_OF[rule_id]
    line, name, term = GUARDS[rule_id]
    assert f"{rule_id} (ligne {line}), contexte ligne 825 : count(ram:{name}) <= 1." in check.__doc__
    others = [_amount(other, "1.00") for _l, other, _t in GUARDS.values() if other != name]
    # Aucune occurrence, ou une seule : la garde est satisfaite — et évaluée dès que le bloc existe.
    for amounts in ([], others, others + [_amount(name, "200.00")], [_amount(name, "")]):
        invoice = _with_totals(amounts)
        assert check(invoice) == [] and cii.evaluation_scope(implementation_id, invoice) == EVALUATED
    # Deux occurrences : une violation, quelles que soient les valeurs et les devises (count() compte les
    # éléments) — valeurs identiques, devises différentes, une valeur vide.
    for pair in ((("200.00", None), ("200.00", None)), (("200.00", "EUR"), ("216.00", "USD")),
                 (("200.00", "EUR"), ("200.00", "EUR")), (("", None), ("200.00", None)), (("", None), ("", None))):
        invoice = _with_totals(others + [_amount(name, value, currency, 91 + rank)
                                         for rank, (value, currency) in enumerate(pair)])
        (error,) = check(invoice)
        assert (error.rule_id, error.code, error.bt) == (rule_id, "REJ_SEMAN", term)
        assert (error.received_value, error.expected_value) == ("2", "1 au plus")
        assert error.xml_tag == SUMMATION_CONTEXT + "/ram:" + name and error.line == 92   # ligne de la 2e occurrence
        assert " figure 2 fois " in error.message
        assert cii.evaluation_scope(implementation_id, invoice) == EVALUATED
    # Trois occurrences : une seule violation, qui dit trois.
    (error,) = check(_with_totals([_amount(name, value) for value in ("1.00", "2.00", "3.00")]))
    assert error.received_value == "3" and " figure 3 fois " in error.message and "(1.00, 2.00 et 3.00)" in error.message
    # Les autres montants en double ne concernent pas cette garde (ni le total de TVA, ni le montant à payer).
    doubled = [_amount(other, "1.00") for other in list(UNGUARDED) + [o for _l, o, _t in GUARDS.values() if o != name]] * 2
    assert check(_with_totals(doubled + [_amount(name, "200.00")])) == []


def test_guard_cites_every_value_with_its_currency_in_document_order():
    def message(*amounts):
        (error,) = cii.check_cii_sr_477(_with_totals(list(amounts)))
        return error.message

    head = "Le total des lignes (somme des montants nets) figure 2 fois dans les totaux de la facture ("
    tail = "), alors qu'il ne peut y figurer qu'une fois."
    line = lambda value, currency=None: _amount("LineTotalAmount", value, currency)      # noqa: E731
    assert message(line("200.00"), line("-5.00")) == head + "200.00 et -5.00" + tail
    assert message(line("-5.00"), line("200.00")) == head + "-5.00 et 200.00" + tail           # l'autre ordre
    assert message(line("200.00", "EUR"), line("216.00", "USD")) == head + "200.00 EUR et 216.00 USD" + tail
    assert message(line("200.00", "EUR"), line("200.00")) == head + "200.00 EUR et 200.00" + tail   # aucune devise prêtée
    assert message(line(" 200.00\n"), line("")) == head + "200.00 et sans valeur" + tail
    # La devise est citée sans ses espaces de bord ; une devise déclarée vide n'est pas citée.
    assert message(line("200.00", " EUR\n"), line("216.00", "")) == head + "200.00 EUR et 216.00" + tail


def test_guard_is_evaluated_block_by_block_and_only_on_the_header_path():
    twice = [_amount("GrandTotalAmount", "240.00", line=95), _amount("GrandTotalAmount", "250.00", line=96)]
    once = [_amount("GrandTotalAmount", "240.00", line=95)]
    # Plusieurs blocs (que le schéma n'admet pas) : chaque bloc est compté pour lui-même, jamais additionné.
    assert cii.check_cii_sr_482(_with_totals(once, once)) == []
    (error,) = cii.check_cii_sr_482(_with_totals(once, twice))
    assert error.xml_tag == SUMMATION_CONTEXT + "[2]/ram:GrandTotalAmount"
    assert len(cii.check_cii_sr_482(_with_totals(twice, twice))) == 2
    # Contexte en chemin absolu : un bloc de ce nom placé ailleurs (porté par `monetary_summations` seulement)
    # n'est pas visé ; sans bloc dans l'en-tête, les dix-huit gardes sont sans objet (lot 3 — avant : neuf).
    invoice = _with_totals()
    invoice.monetary_summations = [CiiMonetarySummation(element=SUMMATION_ELEMENT, amounts=twice * 2)]
    for rule_id in GUARD_IDS:
        assert GUARD_FUNCTIONS[rule_id](invoice) == []
        assert cii.evaluation_scope(IMPLEMENTATION_OF[rule_id], invoice) == NOT_APPLICABLE


def test_parser_reads_the_header_totals_block_on_its_absolute_path():
    """Ajout du lot au modèle : `header_monetary_summations` porte le bloc de totaux placé au chemin absolu
    des gardes, avec chaque montant dans l'ordre du document (comptage indépendant sur le fichier). Pour un
    document de structure correcte, c'est le même bloc que `monetary_summations` (lu comme à R17)."""
    for name, blocks in (("cii_r18_gardes_multi_erreurs.xml", 1), ("cii_r18_gardes_montants_uniques.xml", 1),
                         ("cii_r18_gardes_sans_bloc_de_totaux.xml", 0), ("cii_montants_repetes_ordre_b.xml", 1),
                         ("cii_donnees_multi_lignes_taux_remises_charges.xml", 1), ("cii_valide_reference.xml", 1)):
        nodes = etree.parse(str(SYN / name)).getroot().xpath(SUMMATION_CONTEXT, namespaces=NS)
        invoice = parse_cii_invoice(str(SYN / name))
        assert len(nodes) == len(invoice.header_monetary_summations) == blocks, name
        assert invoice.header_monetary_summations == invoice.monetary_summations
        for node, summation in zip(nodes, invoice.header_monetary_summations):
            assert summation.location.line == node.sourceline and summation.element == SUMMATION_ELEMENT
            assert [(a.element, a.raw_text, a.currency_id, a.location.line) for a in summation.amounts] == [
                ("ram:" + etree.QName(child).localname, child.text or "", child.get("currencyID"), child.sourceline)
                for child in node]
    (summation,) = parse_cii_invoice(str(SYN / "cii_r18_gardes_multi_erreurs.xml")).header_monetary_summations
    # R18, lot 3 — attendu actualisé (avant : « == [2] * 9 » sur les neuf montants gardés du lot 2, et « == [1, 1] » pour le total de
    # TVA et le montant à payer) : dans cette fixture du lot 2, les neuf montants du lot 2 figurent deux fois, le
    # montant à payer (désormais gardé) une fois, les huit autres montants du lot 3 jamais ; le total de TVA une fois.
    assert [len(summation.occurrences(name)) for _l, name, _t in GUARDS.values()] == [2] * 9 + [0, 1] + [0] * 7
    assert [len(summation.occurrences(name)) for name in UNGUARDED] == [1]
    # Lot 3 (ajout) : la fixture des dix-huit gardes porte chaque montant gardé deux fois, et deux totaux de TVA.
    (summation,) = parse_cii_invoice(str(SYN / "cii_r18_gardes_dix_huit_erreurs.xml")).header_monetary_summations
    assert [len(summation.occurrences(name)) for _l, name, _t in GUARDS.values()] == [2] * 18
    assert [len(summation.occurrences(name)) for name in UNGUARDED] == [2]


def test_header_total_guard_scope_tells_a_calculation_rule_whether_its_operand_is_unique():
    """Moyen exposé pour les règles de calcul des lots suivants : un montant gardé porté plusieurs fois rend
    la règle non évaluable (VALEURS_MULTIPLES) — aucune occurrence n'est jamais choisie."""
    (repeated,) = parse_cii_invoice(str(SYN / "cii_montants_repetes_ordre_a.xml")).header_monetary_summations
    (reference,) = _reference().header_monetary_summations
    assert cii.header_total_guard_scope(repeated, "LineTotalAmount") == MULTIPLE_VALUES
    assert cii.header_total_guard_scope(repeated, "GrandTotalAmount") == MULTIPLE_VALUES
    assert cii.header_total_guard_scope(repeated, "TaxBasisTotalAmount") == EVALUATED
    # R18, lot 3 (ajout) : le montant à payer, porté deux fois dans cette fixture, est désormais un montant gardé.
    assert cii.header_total_guard_scope(repeated, "DuePayableAmount") == MULTIPLE_VALUES
    assert cii.header_total_guard_scope(reference, "DuePayableAmount") == EVALUATED
    assert set(cii.GUARDED_HEADER_TOTALS) == {name for _l, name, _t in GUARDS.values()}
    assert len(cii.GUARDED_HEADER_TOTALS) == 18
    for _line, name, _term in GUARDS.values():
        assert cii.header_total_guard_scope(reference, name) == EVALUATED            # présent une fois, ou absent
        # Le résultat est celui de la garde elle-même : non évaluable si et seulement si elle est violée.
        for count in (0, 1, 2, 3):
            invoice = _with_totals([_amount(name, "1.00")] * count)
            (summation,) = invoice.header_monetary_summations
            violated = bool(CHECKS[cii.GUARDED_HEADER_TOTALS[name]](invoice))
            assert (cii.header_total_guard_scope(summation, name) == MULTIPLE_VALUES) is violated is (count > 1)
    # Un montant sans garde est refusé, jamais tenu pour unique (lot 3 — avant : le montant à payer en faisait
    # partie ; il est désormais accepté, voir plus haut ; le total de TVA reste refusé).
    for name in UNGUARDED + ("ram:LineTotalAmount", "", "Autre"):
        with pytest.raises(KeyError) as error:
            cii.header_total_guard_scope(repeated, name)
        assert error.value.args == ("HEADER_TOTAL_WITHOUT_GUARD",)


def test_guards_run_after_the_preconditions_of_lot_1(tmp_path):
    """Ordre de la composition, par le vrai pipeline : un document qui viole les sept règles du lot 1 et deux
    gardes publie d'abord les violations du lot 1, puis celles des gardes, dans l'ordre du fichier source."""
    source = (SYN / "cii_r18_lot1_multi_erreurs.xml").read_bytes().decode("utf-8")
    grand, basis = ("        <ram:GrandTotalAmount>240.00</ram:GrandTotalAmount>\n",
                    "        <ram:TaxBasisTotalAmount>200.00</ram:TaxBasisTotalAmount>\n")
    assert source.count(grand) == 1 and source.count(basis) == 1
    path = tmp_path / "lot1_et_gardes.xml"
    path.write_bytes(source.replace(grand, grand * 2).replace(basis, basis * 2).encode("utf-8"))
    result = _run(path, tmp_path / "rapports", service_context=TARGET)
    # R18, lot 5 — attendu actualisé (avant : « … + [SR480, SR482] », 9 règles en violation) : la ventilation au régime GST de
    # la fixture viole aussi BR-CO-17 (lot 5), publiée après les gardes.
    # R18, lot 6 — attendu actualisé (avant : « … + [SR480, SR482, CO17] », 10 règles en violation) : la même ventilation viole
    # aussi BR-47 et BR-48 (lot 6), publiées à la fin.
    assert _rules(result.report) == list(LOT1_RULE_IDS) + [SR480, SR482, CO17, BR47, BR48]
    assert result.trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert result.report["portee_validation"]["regles_en_violation"] == 12


def test_parser_keeps_every_header_totals_block_of_the_settlement(tmp_path):
    """Le schéma D16B n'admet qu'un bloc de totaux par règlement : un document qui en porte deux n'atteint pas
    le parser par le pipeline. Appelé directement sur un tel document, le parser conserve les deux blocs, dans
    l'ordre du document — aucun n'est choisi — et la garde est évaluée sur chacun."""
    tree = etree.parse(str(SYN / "cii_r18_sr482_total_ttc_trois_fois.xml"))
    (block,) = tree.getroot().xpath(SUMMATION_CONTEXT, namespaces=NS)
    second = copy.deepcopy(block)
    second.remove(second.findall("{%s}GrandTotalAmount" % NS_RAM)[2])        # second bloc : deux fois seulement
    block.addnext(second)
    path = tmp_path / "deux_blocs_de_totaux.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    nodes = etree.parse(str(path)).getroot().xpath(SUMMATION_CONTEXT, namespaces=NS)      # relecture indépendante
    assert len(nodes) == 2
    invoice = parse_cii_invoice(str(path))
    assert [summation.location.line for summation in invoice.header_monetary_summations] == [
        node.sourceline for node in nodes]
    assert [len(summation.occurrences("GrandTotalAmount")) for summation in invoice.header_monetary_summations] == [3, 2]
    assert invoice.header_monetary_summations == invoice.monetary_summations
    first, last = cii.check_cii_sr_482(invoice)
    assert (first.received_value, last.received_value) == ("3", "2")
    assert [first.line, last.line] == [node.findall("{%s}GrandTotalAmount" % NS_RAM)[1].sourceline for node in nodes]
    assert first.xml_tag != last.xml_tag and first.xml_tag.endswith("/ram:GrandTotalAmount")
    # R18, lot 3 — attendu actualisé (avant : « == [0] * 8 », les huit autres gardes du lot 2) : les dix-sept autres gardes.
    assert [len(check(invoice)) for rule_id, check in GUARD_FUNCTIONS.items() if rule_id != SR482] == [0] * 17


def test_parser_keeps_only_the_direct_child_blocks_as_header_totals(tmp_path):
    """Contexte des gardes : chemin absolu — le bloc de totaux ENFANT DIRECT du règlement de l'en-tête. Le schéma
    D16B ne l'admet nulle part ailleurs : un bloc placé plus bas n'atteint pas le parser par le pipeline. Appelé
    directement sur un tel document, le parser ne le range pas parmi les blocs de l'en-tête (il reste dans
    `monetary_summations`, « où qu'il soit ») et aucune garde ne le lit, même s'il répète un montant."""
    tree = etree.parse(str(SYN / "cii_r18_gardes_montants_uniques.xml"))
    (block,) = tree.getroot().xpath(SUMMATION_CONTEXT, namespaces=NS)
    nested = copy.deepcopy(block)
    nested.append(copy.deepcopy(nested.find("{%s}GrandTotalAmount" % NS_RAM)))  # bloc imbriqué : total TTC deux fois
    host = block.getparent().find("{%s}ApplicableTradeTax" % NS_RAM)          # enfant direct du règlement
    assert host is not None
    host.append(nested)
    path = tmp_path / "bloc_de_totaux_imbrique.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    root = etree.parse(str(path)).getroot()                                    # relecture indépendante
    assert len(root.xpath(SUMMATION_CONTEXT, namespaces=NS)) == 1
    assert len(root.xpath("//ram:SpecifiedTradeSettlementHeaderMonetarySummation", namespaces=NS)) == 2
    invoice = parse_cii_invoice(str(path))
    assert len(invoice.header_monetary_summations) == 1 and len(invoice.monetary_summations) == 2
    assert [len(s.occurrences("GrandTotalAmount")) for s in invoice.header_monetary_summations] == [1]
    assert sorted(len(s.occurrences("GrandTotalAmount")) for s in invoice.monetary_summations) == [1, 2]
    # R18, lot 3 — attendu actualisé (avant : « == [0] * 9 », les neuf gardes du lot 2) : aucune des dix-huit gardes ne lit le bloc imbriqué.
    assert [len(check(invoice)) for check in GUARD_FUNCTIONS.values()] == [0] * 18


# ============================================================
# Lot 3 — gardes de cardinalité, suite (CII-SR-486 à CII-SR-494)
# ============================================================
# Les tests paramétrés de la section « Lot 2 » portent désormais sur les dix-huit gardes (GUARD_IDS) :
# dénombrement, portée, bloc par bloc, chemin absolu, aide exposée. Ci-dessous : ce qui est propre au lot.

# Les dix-neuf montants du bloc de totaux, dans l'ordre de la séquence du schéma D16B (écrit à la main).
SCHEMA_TOTALS = (
    "LineTotalAmount", "ChargeTotalAmount", "AllowanceTotalAmount", "TaxBasisTotalAmount", "TaxTotalAmount",
    "RoundingAmount", "GrandTotalAmount", "InformationAmount", "TotalPrepaidAmount", "TotalDiscountAmount",
    "TotalAllowanceChargeAmount", "DuePayableAmount", "RetailValueExcludingTaxInformationAmount",
    "TotalDepositFeeInformationAmount", "ProductValueExcludingTobaccoTaxInformationAmount",
    "TotalRetailValueInformationAmount", "GrossLineTotalAmount", "NetLineTotalAmount",
    "NetIncludingTaxesLineTotalAmount")


def test_the_eighteen_guards_cover_every_amount_of_the_totals_block_except_the_tax_total():
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}
    declared = [element.get("name")
                for element in types["TradeSettlementHeaderMonetarySummationType"].iter(xs + "element")]
    assert tuple(declared) == SCHEMA_TOTALS and len(declared) == 19
    guarded = tuple(name for _l, name, _t in GUARDS.values())
    # Dix-huit montants gardés, dans l'ordre du schéma ; le seul montant sans garde est le total de TVA.
    assert guarded == tuple(name for name in SCHEMA_TOTALS if name != "TaxTotalAmount") and len(guarded) == 18
    assert tuple(cii.GUARDED_HEADER_TOTALS) == guarded and UNGUARDED == ("TaxTotalAmount",)
    assert [cii.GUARDED_HEADER_TOTALS[name] for name in guarded] == list(GUARD_IDS)
    # Lignes du fichier source : 836 à 853, sans trou, dans l'ordre des gardes.
    assert [GUARDS[rule_id][0] for rule_id in GUARD_IDS] == list(range(836, 854))
    # Place des gardes : toutes après les sept préconditions du lot 1 ; rien d'autre n'est livré à ce lot.
    assert cii.IMPLEMENTATION_IDS[:7] == tuple("EN16931-CII." + rule for rule in LOT1_RULE_IDS)
    assert cii.IMPLEMENTATION_IDS[7:16] == tuple("EN16931-CII." + rule for rule in LOT2_RULE_IDS)
    assert cii.IMPLEMENTATION_IDS[16:25] == tuple("EN16931-CII." + rule for rule in LOT3_RULE_IDS)  # lot 4 — avant : « [16:] »
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS
    # L'aide exposée aux règles de calcul accepte les dix-huit montants gardés et refuse le total de TVA.
    (reference,) = _reference().header_monetary_summations
    assert [cii.header_total_guard_scope(reference, name) for name in guarded] == [EVALUATED] * 18
    with pytest.raises(KeyError) as error:
        cii.header_total_guard_scope(reference, "TaxTotalAmount")
    assert error.value.args == ("HEADER_TOTAL_WITHOUT_GUARD",)


def test_cumulative_counters_of_the_profile_after_lot_3():
    """Compteurs cumulés : 25 règles exécutées (7 + 18 gardes), 3 interceptées, 3 couvertures métier,
    3 compléments syntaxiques, 0 liste de codes. Une garde n'est ni une couverture ni un complément."""
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 4 — attendu actualisé (avant : 25 règles et 25 fonctions) : 35 et 35 (compteurs du lot 4 : test dédié, section « Lot 4 »).
    # R18, lot 5 — attendu actualisé (avant : 35 règles et 35 fonctions) : 45 et 45 (compteurs du lot 5 : test dédié, section « Lot 5 »).
    # R18, lot 6 — attendu actualisé (avant : 45 règles et 45 fonctions) : 55 et 55 (compteurs du lot 6 : test dédié, section « Lot 6 »).
    # R18, lot 7 — attendu actualisé (avant : 55 règles et 55 fonctions) : 65 et 65 (compteurs du lot 7 : test dédié, section « Lot 7 »).
    # R18, lot 8 — attendu actualisé (avant : 65 règles) : 74.
    assert len(cii.IMPLEMENTATIONS) == len(set(cii.IMPLEMENTATION_IDS)) == 74
    # R18, lot 8 — attendu actualisé (avant : 65 fonctions distinctes) : 74.
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74          # fonctions distinctes
    assert len(cii.INTERCEPTED_UPSTREAM) == 3
    # R18, lot 4 — attendu actualisé (avant : trois couvertures métier) : neuf.
    assert sorted({c for c in identifiers if c and c.startswith("COV-CII-")}) == [
        "COV-CII-02", "COV-CII-03", "COV-CII-04", "COV-CII-05", "COV-CII-06", "COV-CII-07", "COV-CII-08",
        "COV-CII-09", "COV-CII-10", "COV-CII-11", "COV-CII-12", "COV-CII-13", "COV-CII-14", "COV-CII-15",
        # R18, lot 8 — attendu actualisé (avant : seize couvertures métier) : dix-neuf, avec COV-CII-18, 19 et 20 (lot 8).
        "COV-CII-16", "COV-CII-17", "COV-CII-18", "COV-CII-19", "COV-CII-20"]  # R18, lot 8 — avant : sans COV-CII-18, 19 et 20 ; R18, lot 7 — avant : sans COV-CII-16 et 17 (lot 6 — avant : sans COV-CII-05, 06 et 15)
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == [
        "SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    # R18, lot 5 — attendu actualisé (avant : « identifiers.count(None) == len(cii.GUARD_RULE_IDS) == 18 ») : les sept règles de
    # listes de codes n'ont pas non plus d'identifiant de référentiel.
    assert identifiers.count(None) - len(cii.CODE_LIST_RULE_IDS) == len(cii.GUARD_RULE_IDS) == 18
    # R18, lot 5 — attendu actualisé (avant : « == list(GUARD_IDS) » ; « aucune règle de liste de codes : le ruleset n'en
    # référence aucune ») : les sept règles de listes de codes suivent les gardes ; le ruleset référence leurs sept listes.
    assert [rule for _i, rule, coverage, _f in cii.IMPLEMENTATIONS if coverage is None] == list(
        GUARD_IDS + LOT5_CODE_LIST_RULE_IDS)
    assert get_ruleset(RULESET).code_list_refs == CII_CODE_LIST_IDS          # R18, lot 5 — avant : « == () »
    # R18, lot 8 — attendu actualisé (avant : 40 règles à identifiant de référentiel) : 49, avec les neuf du lot 8.
    assert len(identifiers) - identifiers.count(None) == 49                    # R18, lot 7 — avant : 30 (lot 6 — avant : 20 ; lot 5 — avant : 17 ; lot 4 — avant : 7)


def test_lot_3_amounts_are_named_without_any_invented_business_term():
    """Seul le montant à payer a un terme métier établi par le fichier source (BT-115, assertions BR-15 et
    BR-DEC-18) ; les huit autres montants du lot sont désignés par le nom de leur élément, sans terme métier
    ni libellé prêté."""
    assert cii._GUARD_BY_RULE[SR487] == ("DuePayableAmount", "Le montant à payer", "BT-115", "Montant à payer")
    assert [rule_id for rule_id in LOT3_RULE_IDS if GUARDS[rule_id][2]] == [SR487]
    for rule_id in LOT3_RULE_IDS:
        _line, name, term = GUARDS[rule_id]
        (error,) = CHECKS[rule_id](_with_totals([_amount(name, "1.00", "EUR", 95), _amount(name, "2.00", None, 96)]))
        assert (error.rule_id, error.code, error.bt, error.line) == (rule_id, "REJ_SEMAN", term, 96)
        assert error.xml_tag == SUMMATION_CONTEXT + "/ram:" + name
        assert (error.received_value, error.expected_value) == ("2", "1 au plus")
        if rule_id == SR487:
            assert error.field_name == "Montant à payer"
            assert error.message == ("Le montant à payer figure 2 fois dans les totaux de la facture (1.00 EUR et "
                                     "2.00), alors qu'il ne peut y figurer qu'une fois.")
        else:
            assert term == "" and error.field_name == "Montant"
            assert cii._GUARD_BY_RULE[rule_id] == (name, "Le montant « " + name + " »", "", "Montant")
            assert error.message == ("Le montant « " + name + " » figure 2 fois dans les totaux de la facture "
                                     "(1.00 EUR et 2.00), alors qu'il ne peut y figurer qu'une fois.")
        assert error.recommendation == ("Conservez une seule fois ce montant dans les totaux de la facture, "
                                        "puis relancez la validation.")


def test_guards_of_lots_2_and_3_run_in_source_order_after_the_preconditions(tmp_path):
    """Ordre de la composition, par le vrai pipeline : un document qui viole les sept règles du lot 1, une garde
    du lot 2 et deux gardes du lot 3 publie d'abord les violations du lot 1, puis celles des gardes dans l'ordre
    du fichier source — quel que soit l'ordre dans lequel les défauts sont introduits."""
    source = (SYN / "cii_r18_lot1_multi_erreurs.xml").read_bytes().decode("utf-8")
    grand = "        <ram:GrandTotalAmount>240.00</ram:GrandTotalAmount>\n"
    due = "        <ram:DuePayableAmount>240.00</ram:DuePayableAmount>\n"
    net = "        <ram:NetLineTotalAmount>200.00</ram:NetLineTotalAmount>\n"
    assert source.count(grand) == 1 and source.count(due) == 1 and source.count(net) == 0
    path = tmp_path / "lot1_et_gardes_des_lots_2_et_3.xml"
    path.write_bytes(source.replace(due, due * 2 + net * 2).replace(grand, grand * 2).encode("utf-8"))
    result = _run(path, tmp_path / "rapports", service_context=TARGET)
    assert result.report["xsd_status"] == "PASSED"
    # R18, lot 5 — attendu actualisé (avant : « … + [SR482, SR487, SR493] », 35 règles appelées, 10 en violation) : BR-CO-17
    # (ventilation au régime GST) s'ajoute après les gardes ; 45 règles appelées, 11 en violation.
    # R18, lot 6 — attendu actualisé (avant : « … + [SR482, SR487, SR493, CO17] », 45 règles appelées, 11 en violation) : BR-47 et
    # BR-48 (même ventilation, au régime GST) s'ajoutent à la fin ; 55 règles appelées, 13 en violation.
    assert _rules(result.report) == list(LOT1_RULE_IDS) + [SR482, SR487, SR493, CO17, BR47, BR48]
    assert result.trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    # R18, lot 7 — attendu actualisé (avant : 55 règles appelées) : 65 ; aucune règle du lot 7 en violation (13 inchangé).
    # R18, lot 8 — attendu actualisé (avant : 65 règles appelées) : 74 ; aucune règle du lot 8 en violation (13 inchangé).
    assert result.report["portee_validation"]["regles_appelees"] == 74
    assert result.report["portee_validation"]["regles_en_violation"] == 13


# ============================================================
# Lot 4 — totaux de la facture : présence (BR-12 à BR-15) et calculs (BR-CO-10 à BR-CO-15)
# ============================================================
# Le vrai pipeline est exercé par la table des fixtures (plus haut) et par tests/test_cii_invoice_messages.py.
# Ci-dessous : la composition, les faits du schéma, puis chaque règle sur le modèle — y compris les cas que le
# schéma n'admet pas (bloc de totaux placé ailleurs, plusieurs blocs, plusieurs codes de devise, valeur illisible).

from decimal import Decimal, InvalidOperation  # noqa: E402

from models.cii_invoice import CiiAllowanceCharge, CiiChargeIndicator  # noqa: E402

XSD_UDT = XSD_RAM.parent / "CrossIndustryInvoice_UnqualifiedDataType_100pD16B.xsd"
LINE_SUMMATION_ELEMENT = "ram:SpecifiedTradeSettlementLineMonetarySummation"
RELANCER_TEXT = "puis relancez la validation."
# Opérandes GARDÉS de chaque règle de calcul (écrit à la main d'après le texte des assertions).
GUARDED_OPERANDS = {
    CO10: ("LineTotalAmount",),
    CO11: ("AllowanceTotalAmount",),
    CO12: ("ChargeTotalAmount",),
    CO13: ("TaxBasisTotalAmount", "LineTotalAmount", "AllowanceTotalAmount", "ChargeTotalAmount"),
    CO14: (),
    CO15: ("GrandTotalAmount", "TaxBasisTotalAmount"),
}


def _dec(text):
    try:
        return Decimal(text.strip(" \t\r\n"))
    except InvalidOperation:
        return None


def _m(name, text, currency=None, line=None, path=TOTALS_PATH):
    """Un montant du modèle, avec sa valeur décimale (None si le texte n'est pas un nombre)."""
    return CiiAmount(element="ram:" + name, raw_text=text, value=_dec(text), currency_id=currency,
                     location=CiiLocation(path + "/ram:" + name, line) if line else None)


def _totals(lines="200.00", exclusive="200.00", tax=("40.00", "EUR"), grand="240.00", due="240.00",
            charges=None, allowances=None, extra=(), line=90, path=TOTALS_PATH):
    """Bloc de totaux du modèle : un argument None retire le montant ; `extra` ajoute des montants."""
    amounts = []
    for name, value in (("LineTotalAmount", lines), ("ChargeTotalAmount", charges),
                        ("AllowanceTotalAmount", allowances), ("TaxBasisTotalAmount", exclusive)):
        if value is not None:
            amounts.append(_m(name, value, path=path))
    if tax is not None:
        amounts.append(_m("TaxTotalAmount", tax[0], tax[1], path=path))
    for name, value in (("GrandTotalAmount", grand), ("DuePayableAmount", due)):
        if value is not None:
            amounts.append(_m(name, value, path=path))
    return CiiMonetarySummation(element=SUMMATION_ELEMENT, amounts=amounts + list(extra),
                                location=CiiLocation(path, line))


def _item(position, *nets):
    """Une ligne de facture du modèle, avec ses montants nets (aucun : pas de bloc de totaux de ligne)."""
    summations = [CiiMonetarySummation(element=LINE_SUMMATION_ELEMENT,
                                       amounts=[_m("LineTotalAmount", net) for net in nets])] if nets else []
    return CiiLineItem(position=position, monetary_summations=summations)


def _reduction(indicators, *amounts):
    """Une remise ou charge du modèle. `indicators` : textes des udt:Indicator (aucun : bloc sans indicateur)."""
    holders = [CiiChargeIndicator(indicators=[CiiText(element="udt:Indicator", raw_text=text) for text in indicators])
               ] if indicators else []
    return CiiAllowanceCharge(element="ram:SpecifiedTradeAllowanceCharge", charge_indicators=holders,
                              actual_amounts=[_m("ActualAmount", amount) for amount in amounts])


def _breakdown(*amounts):
    return CiiTradeTax(element="ram:ApplicableTradeTax",
                       calculated_amounts=[_m("CalculatedAmount", amount) for amount in amounts])


def _facture(blocks=None, lines=None, reductions=(), taxes=None, currencies=("EUR",), absolute=True):
    """Facture du modèle. `blocks` : bloc(s) de totaux (None : celui de la référence ; [] : aucun) ; `absolute` :
    les blocs sont aussi ceux du chemin absolu (False : blocs placés ailleurs, que le schéma n'admet pas)."""
    invoice = CiiInvoice()
    lines = [_item(1, "200.00")] if lines is None else list(lines)
    blocks = [_totals()] if blocks is None else (blocks if isinstance(blocks, list) else [blocks])
    invoice.line_items = lines
    invoice.monetary_summations = list(blocks)
    invoice.monetary_summation_line_items = [list(lines) for _block in blocks]
    invoice.header_monetary_summations = list(blocks) if absolute else []
    invoice.root_settlement_allowance_charges = list(reductions)
    invoice.root_settlement_trade_taxes = [_breakdown("40.00")] if taxes is None else list(taxes)
    invoice.invoice_currency_codes = [CiiText(element="ram:InvoiceCurrencyCode", raw_text=code) for code in currencies]
    return invoice


def _scope(rule_id, invoice):
    return cii.evaluation_scope(IMPLEMENTATION_OF[rule_id], invoice)


def _one(rule_id, invoice):
    (error,) = CHECKS[rule_id](invoice)
    assert error.rule_id == rule_id and error.code == "REJ_SEMAN" and _scope(rule_id, invoice) == EVALUATED
    return error


def _passes(rule_id, invoice):
    return CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == EVALUATED


def test_lot_4_rules_follow_the_guards_with_their_closed_list_coverages():
    """Compteurs cumulés du profil après le lot 4 : 35 règles exécutées (7 + 18 gardes + 10), 3 interceptées,
    9 couvertures métier, 3 compléments syntaxiques, 18 gardes, 0 liste de codes."""
    # R18, lot 5 — attendu actualisé (avant : tranches « [25:] », les règles du lot 4 fermaient la composition ; 35 identifiants) :
    # « [25:35] », dix règles les suivent ; 45 identifiants.
    assert cii.IMPLEMENTATION_IDS[25:35] == tuple("EN16931-CII." + rule for rule in LOT4_RULE_IDS)
    # R18, lot 6 — attendu actualisé (avant : 45 identifiants) : 55.
    # R18, lot 7 — attendu actualisé (avant : 55 identifiants) : 65.
    # R18, lot 8 — attendu actualisé (avant : 65 identifiants) : 74, les neuf règles du lot 8 comprises.
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS and len(cii.IMPLEMENTATION_IDS) == 74
    assert [(rule, coverage) for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[25:35]] == [
        (BR12, "COV-CII-07"), (BR13, "COV-CII-07"), (BR14, "COV-CII-07"), (BR15, "COV-CII-07"),
        (CO10, "COV-CII-08"), (CO11, "COV-CII-09"), (CO12, "COV-CII-09"), (CO13, "COV-CII-10"),
        (CO14, "COV-CII-11"), (CO15, "COV-CII-12")]
    for implementation_id, rule_id, _coverage, function in cii.IMPLEMENTATIONS[25:35]:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_" + rule_id.lower().replace("-", "_")
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 8 — attendu actualisé (avant : 65 fonctions distinctes) : 74.
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74          # R18, lot 7 — avant : 55 (lot 6 — avant : 45)
    assert sorted({c for c in identifiers if c and c.startswith("COV-CII-")}) == [
        "COV-CII-02", "COV-CII-03", "COV-CII-04", "COV-CII-05", "COV-CII-06", "COV-CII-07", "COV-CII-08",
        "COV-CII-09", "COV-CII-10", "COV-CII-11", "COV-CII-12", "COV-CII-13", "COV-CII-14", "COV-CII-15",
        # R18, lot 8 — attendu actualisé (avant : seize couvertures métier) : dix-neuf, avec COV-CII-18, 19 et 20 (lot 8).
        "COV-CII-16", "COV-CII-17", "COV-CII-18", "COV-CII-19", "COV-CII-20"]  # R18, lot 8 — avant : sans COV-CII-18, 19 et 20 ; R18, lot 7 — avant : sans COV-CII-16 et 17 (lot 6 — avant : sans COV-CII-05, 06 et 15)
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == [
        "SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    # R18, lot 5 — attendu actualisé (avant : « identifiers.count(None) == len(cii.GUARD_RULE_IDS) == 18 ») : les sept règles de
    # listes de codes n'ont pas non plus d'identifiant de référentiel.
    assert identifiers.count(None) - len(cii.CODE_LIST_RULE_IDS) == len(cii.GUARD_RULE_IDS) == 18 and len(cii.INTERCEPTED_UPSTREAM) == 3
    assert get_ruleset(RULESET).code_list_refs == CII_CODE_LIST_IDS          # R18, lot 5 — avant : « == () »
    # Aucune des dix règles n'est interceptée ; chacune a son test officiel recopié et ses lignes citées.
    assert not set(INTERCEPTED) & set(LOT4_RULE_IDS)
    for rule_id in LOT4_RULE_IDS:
        line, context_line, _context, _test = OFFICIAL_ASSERTIONS[rule_id]
        assert f"{rule_id} (ligne {line}), contexte ligne {context_line}" in CHECKS[rule_id].__doc__


def test_schema_leaves_every_lot_4_rule_violable():
    """Faits du schéma D16B sur lesquels reposent les règles (lus dans la copie du schéma) : aucun total n'est
    imposé, le bloc de totaux et les lignes n'existent que dans la transaction de la racine, et les opérandes
    répétables le sont bien."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    root = etree.parse(str(XSD_RAM)).getroot()
    types = {node.get("name"): node for node in root.findall(xs + "complexType")}

    def declared(type_name):
        return {e.get("name"): (e.get("minOccurs", "1"), e.get("maxOccurs", "1")) for e in types[type_name].iter(xs + "element")}

    block = declared("TradeSettlementHeaderMonetarySummationType")
    assert set(block) == set(SCHEMA_TOTALS) and set(block.values()) == {("0", "unbounded")}
    settlement = declared("HeaderTradeSettlementType")
    assert settlement["SpecifiedTradeSettlementHeaderMonetarySummation"] == ("0", "1")
    assert settlement["InvoiceCurrencyCode"] == ("0", "1")
    assert settlement["SpecifiedTradeAllowanceCharge"] == settlement["ApplicableTradeTax"] == ("0", "unbounded")
    reduction = declared("TradeAllowanceChargeType")
    assert reduction["ChargeIndicator"] == ("0", "1") and reduction["ActualAmount"] == ("0", "unbounded")
    assert declared("TradeSettlementLineMonetarySummationType")["LineTotalAmount"] == ("0", "unbounded")
    assert declared("LineTradeSettlementType")["SpecifiedTradeSettlementLineMonetarySummation"] == ("0", "1")
    assert declared("TradeTaxType")["CalculatedAmount"] == ("0", "unbounded")
    transaction = declared("SupplyChainTradeTransactionType")
    assert transaction["ApplicableHeaderTradeSettlement"] == ("1", "1")
    assert transaction["IncludedSupplyChainTradeLineItem"] == ("0", "unbounded")
    # Le bloc de totaux, le règlement de l'en-tête et les lignes ne sont déclarés nulle part ailleurs.
    holders = {}
    for type_name, node in types.items():
        for element in node.iter(xs + "element"):
            holders.setdefault(element.get("name"), set()).add(type_name)
    assert holders["SpecifiedTradeSettlementHeaderMonetarySummation"] == {"HeaderTradeSettlementType"}
    assert holders["ApplicableHeaderTradeSettlement"] == {"SupplyChainTradeTransactionType"}
    assert holders["IncludedSupplyChainTradeLineItem"] == {"SupplyChainTradeTransactionType"}
    # Montant : un décimal (vide et non numérique refusés) ; indicateur : un booléen, ou une chaîne.
    udt = {node.get("name"): node for node in etree.parse(str(XSD_UDT)).getroot().findall(xs + "complexType")}
    assert udt["AmountType"].find(xs + "simpleContent/" + xs + "extension").get("base") == "xsd:decimal"
    choice = udt["IndicatorType"].find(xs + "choice")
    assert [(e.get("name"), e.get("type")) for e in choice.findall(xs + "element")] == [
        ("IndicatorString", None), ("Indicator", "xsd:boolean")]


# ---------------- BR-12 à BR-15 : présence ----------------

PRESENCE = {BR12: ("LineTotalAmount", "BT-106", "Somme des montants nets de lignes", "lines"),
            BR13: ("TaxBasisTotalAmount", "BT-109", "Montant total hors TVA", "exclusive"),
            BR14: ("GrandTotalAmount", "BT-112", "Montant total TTC", "grand"),
            BR15: ("DuePayableAmount", "BT-115", "Montant à payer", "due")}


@pytest.mark.parametrize("rule_id", sorted(PRESENCE))
def test_presence_rule_only_tests_that_the_total_exists_in_each_totals_block(rule_id):
    name, term, field_name, argument = PRESENCE[rule_id]
    # Absent : une violation, à l'emplacement du bloc où il manque.
    error = _one(rule_id, _facture(_totals(**{argument: None})))
    assert (error.bt, error.field_name, error.line) == (term, field_name, 90)
    assert error.xml_tag == TOTALS_PATH + "/ram:" + name and error.received_value is None
    # Présent : une fois, nul, vide (test d'existence), ou plusieurs fois (la répétition relève de la garde).
    for value in ("200.00", "0.00", "0", "-5.00", ""):
        assert _passes(rule_id, _facture(_totals(**{argument: value})))
    assert _passes(rule_id, _facture(_totals(extra=[_m(name, "1.00"), _m(name, "2.00")])))
    # Contexte « où qu'il soit » : un bloc placé ailleurs qu'au chemin absolu est contrôlé lui aussi ; chaque
    # bloc l'est pour lui-même.
    elsewhere = _totals(**{argument: None}, line=40, path="/rsm:CrossIndustryInvoice/x:Ailleurs/" + SUMMATION_ELEMENT)
    assert _one(rule_id, _facture(elsewhere, absolute=False)).line == 40
    errors = CHECKS[rule_id](_facture([_totals(**{argument: None}), _totals(), elsewhere]))
    assert [error.line for error in errors] == [90, 40]
    # Sans bloc de totaux : sans objet.
    empty = _facture([])
    assert CHECKS[rule_id](empty) == [] and _scope(rule_id, empty) == NOT_APPLICABLE


def test_presence_rules_publish_what_is_missing_and_where_to_add_it():
    texts = {
        BR12: ("Le total des lignes de la facture (somme des montants nets) est absent.",
               "Ajoutez la somme des montants nets des lignes dans les totaux de la facture, "),
        BR13: ("Le montant total hors TVA de la facture est absent.",
               "Ajoutez le montant total hors TVA dans les totaux de la facture, "),
        BR14: ("Le montant total TTC de la facture est absent.",
               "Ajoutez le montant total TTC (TVA comprise) dans les totaux de la facture, "),
        BR15: ("Le montant à payer de la facture est absent.",
               "Ajoutez le montant à payer dans les totaux de la facture, "),
    }
    for rule_id, (message, recommendation) in texts.items():
        error = _one(rule_id, _facture(_totals(**{PRESENCE[rule_id][3]: None})))
        assert (error.message, error.recommendation) == (message, recommendation + RELANCER_TEXT)


# ---------------- BR-CO-10 : total des lignes ----------------

@pytest.mark.parametrize("nets, declared, expected", [
    ((("150.00",), ("50.00",)), "200.00", None),
    ((("150.00",), ("50.00",)), "200", None),                    # 200 et 200.00 sont égaux
    ((("150.00",), ("50.00",)), "200.01", "200.00"),
    ((("60.125",), ("40.00",)), "100.13", None),                 # 100.125 : demi arrondi vers le haut
    ((("60.125",), ("40.00",)), "100.12", "100.13"),
    ((("60.125",), ("40.00",)), "100.125", "100.13"),            # le total déclaré n'est pas arrondi
    ((("-60.125",), ("-40.00",)), "-100.12", None),              # négatif : demi vers +infini
    ((("-60.125",), ("-40.00",)), "-100.13", "-100.12"),
    ((("0.004",), ("0.004",)), "0.01", None),                    # 0.008 -> 0.01
    ((("0.004",),), "0.00", None),                               # 0.004 -> 0.00
    ((("120.00", "80.00"),), "200.00", None),                    # une ligne, deux montants nets : tous deux additionnés
    ((("120.00", "80.00"),), "120.00", "200.00"),                # jamais le premier seul
    ((("200.00",), ()), "200.00", None),                         # une ligne sans montant net n'apporte rien
    ((), "0.00", None),                                          # aucune ligne : la somme vaut zéro
    ((), "200.00", "0.00"),
    ((("999999999999.99",), ("0.01",)), "1000000000000.00", None),
])
def test_br_co_10_compares_the_declared_total_to_the_rounded_sum_of_the_line_net_amounts(nets, declared, expected):
    invoice = _facture(_totals(lines=declared), lines=[_item(rank, *values) for rank, values in enumerate(nets, 1)])
    if expected is None:
        assert _passes(CO10, invoice)
    else:
        error = _one(CO10, invoice)
        assert (error.bt, error.field_name) == ("BT-106", "Somme des montants nets de lignes")
        assert (error.received_value, error.expected_value) == (declared, expected)
        assert error.xml_tag == TOTALS_PATH + "/ram:LineTotalAmount"


def test_br_co_10_missing_total_lines_of_the_block_and_wordings():
    # Total déclaré absent : l'égalité est fausse — la phrase dit ce qui manque.
    error = _one(CO10, _facture(_totals(lines=None)))
    assert error.message == "Le total des lignes ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez les totaux de la facture, " + RELANCER_TEXT
    assert (error.line, error.received_value, error.expected_value) == (90, None, None)
    # Lignes additionnées : celles de la transaction du bloc, pas toute ligne du document.
    invoice = _facture(_totals(lines="200.00"), lines=[_item(1, "200.00")])
    invoice.line_items = invoice.line_items + [_item(2, "55.00")]              # ligne placée ailleurs
    assert _passes(CO10, invoice)
    invoice.monetary_summation_line_items = [list(invoice.line_items)]
    assert _one(CO10, invoice).expected_value == "255.00"
    # Désignation de ce qui est additionné (nombre de lignes et de montants).
    def basis(*nets, declared="1.00"):
        message = _one(CO10, _facture(_totals(lines=declared),
                                      lines=[_item(rank, *values) for rank, values in enumerate(nets, 1)])).message
        assert message.startswith("Le total des lignes indiqué (1.00) ne correspond pas ")
        return message[len("Le total des lignes indiqué (1.00) ne correspond pas "):]

    assert basis(("200.00",)) == "au montant net de la ligne de facture, soit 200.00."
    assert basis(("150.00",), ("50.00",), ("5.00",)) == (
        "à la somme des montants nets des 3 lignes de facture, soit 205.00.")
    assert basis() == "à la somme des montants nets des lignes de facture (aucun montant de ligne), soit 0.00."
    assert basis((), ()) == "à la somme des montants nets des lignes de facture (aucun montant de ligne), soit 0.00."
    assert basis(("120.00", "80.00")) == "à la somme des 2 montants nets portés par la ligne de facture, soit 200.00."
    assert basis(("120.00", "80.00"), ()) == (
        "à la somme des 2 montants nets portés par les 2 lignes de facture, soit 200.00.")
    assert basis(("120.00",), ()) == "au seul montant net porté par les 2 lignes de facture, soit 120.00."
    # Devise : citée seulement lorsque tous les montants déclarent la même.
    block = _totals(lines=None, extra=[_m("LineTotalAmount", "1.00", "EUR")])
    line = CiiLineItem(position=1, monetary_summations=[CiiMonetarySummation(
        element=LINE_SUMMATION_ELEMENT, amounts=[_m("LineTotalAmount", "2.00", "EUR")])])
    assert _one(CO10, _facture(block, lines=[line])).message == (
        "Le total des lignes indiqué (1.00 EUR) ne correspond pas au montant net de la ligne de facture, soit 2.00 EUR.")
    # Tables désalignées (modèle mal construit) : défaillance technique, jamais un résultat.
    broken = _facture()
    broken.monetary_summation_line_items = []
    with pytest.raises(ValueError) as failure:
        cii.check_br_co_10(broken)
    assert failure.value.args == ("SUMMATION_LINE_ITEMS_MISALIGNED",)


def test_half_cent_sums_are_rounded_on_exact_decimals():
    """Écart déclaré : la somme est calculée en décimaux exacts. 1.005 s'arrondit à 1.01 ; un calcul en binaire
    flottant, où 1.005 vaut un peu moins, donnerait 1.00."""
    assert _passes(CO10, _facture(_totals(lines="1.01"), lines=[_item(1, "1.005")]))
    assert _one(CO10, _facture(_totals(lines="1.00"), lines=[_item(1, "1.005")])).expected_value == "1.01"
    assert _passes(CO11, _facture(_totals(allowances="1.01"), reductions=[_reduction(("false",), "1.005")]))
    assert _passes(CO14, _facture(_totals(tax=("1.01", "EUR")), taxes=[_breakdown("1.005")]))


# ---------------- BR-CO-11 et BR-CO-12 : totaux des remises et des charges ----------------

ALLOWANCE_TOTALS = [(CO11, "false", "true", "allowances", "AllowanceTotalAmount", "BT-107",
                     "Total des remises de niveau document", "remise", "remises"),
                    (CO12, "true", "false", "charges", "ChargeTotalAmount", "BT-108",
                     "Total des charges de niveau document", "charge", "charges")]


@pytest.mark.parametrize("rule_id, mine, other, argument, name, term, field_name, singular, plural", ALLOWANCE_TOTALS)
def test_allowance_and_charge_totals_follow_the_two_branches_of_the_assertion(
        rule_id, mine, other, argument, name, term, field_name, singular, plural):
    def invoice(total, *reductions):
        return _facture(_totals(**{argument: total}), reductions=list(reductions))

    numeric = {"false": "0", "true": "1"}
    # Première branche : ni remise (ou charge) de niveau document, ni total.
    assert _passes(rule_id, invoice(None))
    assert _passes(rule_id, invoice(None, _reduction((other,), "9.00")))            # l'autre sens ne compte pas
    assert _passes(rule_id, invoice(None, _reduction((), "9.00")))                  # bloc sans indicateur : ni l'un ni l'autre
    # Seconde branche : total = somme arrondie des premiers montants des blocs du bon sens.
    assert _passes(rule_id, invoice("0.00"))                                         # somme d'aucun bloc : zéro
    assert _passes(rule_id, invoice("10.00", _reduction((mine,), "10.00")))
    assert _passes(rule_id, invoice("12.5", _reduction((mine,), "10.00"), _reduction((numeric[mine],), "2.50"),
                                    _reduction((other,), "99.00"), _reduction((), "77.00")))
    assert _passes(rule_id, invoice("10.00", _reduction((" " + mine + "\n",), "10.00")))      # espaces XML de bord
    assert _passes(rule_id, invoice("10.13", _reduction((mine,), "5.125"), _reduction((mine,), "5.00")))
    assert _passes(rule_id, invoice("-10.12", _reduction((mine,), "-5.125"), _reduction((mine,), "-5.00")))
    assert _passes(rule_id, invoice("10.00", _reduction((mine,), "10.00", "3.00")))  # premier montant du bloc seulement
    assert _passes(rule_id, invoice("0.00", _reduction((mine,))))                    # bloc sans montant : rien à la somme
    assert _passes(rule_id, invoice("10.00", _reduction((other, mine), "10.00")))   # l'un des indicateurs suffit
    # Écart : le total indiqué, ce à quoi il est comparé, la valeur calculée.
    error = _one(rule_id, invoice("12.00", _reduction((mine,), "10.00")))
    assert (error.bt, error.field_name, error.xml_tag) == (term, field_name, TOTALS_PATH + "/ram:" + name)
    assert (error.received_value, error.expected_value) == ("12.00", "10.00")
    assert error.message == (f"Le total des {plural} indiqué (12.00) ne correspond pas au montant de la {singular} "
                             "appliquée à l'ensemble de la facture, soit 10.00.")
    assert error.recommendation == (
        f"Vérifiez le montant de chaque {singular} appliquée à l'ensemble de la facture et le total des {plural}, "
        "puis corrigez la donnée erronée. Relancez ensuite la validation.")
    error = _one(rule_id, invoice("13.00", _reduction((mine,), "10.00", "3.00"), _reduction((mine,), "1.00")))
    assert error.message == (
        f"Le total des {plural} indiqué (13.00) ne correspond pas à la somme des montants des 2 {plural} appliquées "
        f"à l'ensemble de la facture (premier montant indiqué pour chaque {singular}), soit 11.00.")
    # Total non nul sans remise (ou charge).
    error = _one(rule_id, invoice("5.00", _reduction((other,), "5.00")))
    assert error.expected_value == "0.00" and error.message == (
        f"Le total des {plural} indiqué (5.00) n'est pas nul, alors qu'aucune {singular} n'est appliquée à l'ensemble "
        "de la facture.")
    # Total absent alors qu'une remise (ou charge) existe — même sans montant : les deux branches sont fausses.
    error = _one(rule_id, invoice(None, _reduction((mine,), "10.00")))
    assert (error.line, error.received_value) == (90, None) and error.message == (
        f"Le total des {plural} ne peut pas être vérifié : il est absent, alors qu'une {singular} est appliquée à "
        "l'ensemble de la facture.")
    error = _one(rule_id, invoice(None, _reduction((mine,)), _reduction((mine,), "1.00"), _reduction((mine,), "2.00")))
    assert error.message.endswith(f"il est absent, alors que 3 {plural} sont appliquées à l'ensemble de la facture.")
    # Chemin absolu : les remises et charges portées ailleurs (ligne, autre règlement) ne sont pas lues.
    elsewhere = invoice(None)
    elsewhere.header_allowance_charges = [_reduction((mine,), "10.00")]
    elsewhere.line_items[0].allowance_charges = [_reduction((mine,), "10.00")]
    assert _passes(rule_id, elsewhere)
    # Contexte « où qu'il soit » : un bloc de totaux placé ailleurs est contrôlé contre les mêmes remises.
    assert _one(rule_id, _facture(_totals(**{argument: "12.00"}, line=40), reductions=[_reduction((mine,), "10.00")],
                                  absolute=False)).line == 40
    # Indicateur qui n'est pas un booléen (impossible après le schéma) : la comparaison ne peut pas être évaluée.
    for text in ("FALSE", "oui", ""):
        unreadable = invoice("10.00", _reduction((mine,), "10.00"), _reduction((text,), "1.00"))
        assert CHECKS[rule_id](unreadable) == [] and _scope(rule_id, unreadable) == UNREADABLE
    # Sans bloc de totaux : sans objet.
    assert _scope(rule_id, _facture([], reductions=[_reduction((mine,), "10.00")])) == NOT_APPLICABLE


# ---------------- BR-CO-13 : montant total hors TVA ----------------

@pytest.mark.parametrize("lines, allowances, charges, exclusive, expected", [
    # remises et charges
    ("200.00", "10.00", "5.00", "195.00", None), ("200.00", "10.00", "5.00", "200.00", "195.00"),
    ("200.00", "0.00", "0.00", "200.00", None), ("100.10", "0.055", "0.05", "100.10", None),      # 100.095 -> 100.10
    ("100.10", "0.055", "0.05", "100.09", "100.10"), ("-200.00", "-10.005", "0.00", "-189.99", None),   # -189.995 -> -189.99
    # remises seules
    ("200.00", "10.00", None, "190.00", None), ("200.00", "10.00", None, "195.00", "190.00"),
    ("200.00", "10.005", None, "190.00", None),                                                   # 189.995 -> 190.00
    # charges seules
    ("200.00", None, "5.00", "205.00", None), ("200.00", None, "5.00", "200.00", "205.00"),
    ("200.00", None, "5.005", "205.01", None),                                                    # 205.005 -> 205.01
    # ni l'un ni l'autre : le total des lignes est arrondi lui aussi
    ("200.00", None, None, "200.00", None), ("200.00", None, None, "200", None),
    ("200.00", None, None, "199.99", "200.00"), ("200.005", None, None, "200.01", None),
    ("200.005", None, None, "200.005", "200.01"), ("200.00", None, None, "200.001", "200.00"),
    ("-200.005", None, None, "-200.00", None),                                                    # demi vers +infini
])
def test_br_co_13_follows_the_four_branches_selected_by_the_presence_of_the_two_totals(
        lines, allowances, charges, exclusive, expected):
    invoice = _facture(_totals(lines=lines, exclusive=exclusive, allowances=allowances, charges=charges))
    if expected is None:
        assert _passes(CO13, invoice)
        return
    error = _one(CO13, invoice)
    assert (error.bt, error.field_name, error.xml_tag) == ("BT-109", "Montant total hors TVA",
                                                           TOTALS_PATH + "/ram:TaxBasisTotalAmount")
    assert (error.received_value, error.expected_value) == (exclusive, expected)
    operands = f"la somme des lignes ({lines})"
    if allowances is not None or charges is not None:
        operands += f", diminuée des remises ({allowances or 'aucune'}) et augmentée des charges ({charges or 'aucune'})"
    assert error.message == (f"Le montant total hors TVA indiqué ({exclusive}) ne correspond pas au montant calculé "
                             f"({expected}) à partir de {operands}.")
    assert error.recommendation == (
        "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
        "hors TVA ou la donnée erronée. Relancez ensuite la validation.")


def test_br_co_13_branch_depends_on_the_totals_not_on_the_allowance_blocks_and_missing_operands():
    # La branche dépend de la présence des totaux dans le bloc, pas de l'existence de remises ou de charges.
    with_blocks = _facture(_totals(), reductions=[_reduction(("false",), "10.00"), _reduction(("true",), "5.00")])
    assert _passes(CO13, with_blocks)                                               # c'est BR-CO-11/12 qui le disent
    assert [error.rule_id for rule in (CO11, CO12) for error in CHECKS[rule](with_blocks)] == [CO11, CO12]
    assert _passes(CO13, _facture(_totals(exclusive="190.00", allowances="10.00")))  # total sans remise : idem
    # Opérandes absents : les quatre branches sont fausses ; la phrase dit ce qui manque.
    cases = {(None, "200.00"): "il est absent", ("200.00", None): "la somme des lignes est absente",
             (None, None): "il est absent, de même que la somme des lignes"}
    for (exclusive, lines), missing in cases.items():
        error = _one(CO13, _facture(_totals(lines=lines, exclusive=exclusive, allowances="1.00", charges="1.00")))
        assert error.message == f"Le montant total hors TVA ne peut pas être vérifié : {missing}."
        assert error.recommendation == "Complétez les totaux de la facture, " + RELANCER_TEXT
        assert error.line == 90 and error.expected_value is None
    # Chaque bloc de totaux est contrôlé pour lui-même, où qu'il soit.
    errors = cii.check_br_co_13(_facture([_totals(), _totals(exclusive="1.00", line=40)], absolute=False))
    assert [(error.line, error.expected_value) for error in errors] == [(40, "200.00")]


# ---------------- BR-CO-14 : montant total de TVA ----------------

def test_br_co_14_checks_each_vat_total_expressed_in_the_invoice_currency():
    def invoice(tax_totals, taxes=("40.00",), currencies=("EUR",), absolute=True):
        block = _totals(tax=None, extra=[_m("TaxTotalAmount", value, currency, line)
                                         for line, (value, currency) in enumerate(tax_totals, 93)])
        return _facture(block, taxes=[_breakdown(*amounts) if isinstance(amounts, tuple) else _breakdown(amounts)
                                      for amounts in taxes], currencies=currencies, absolute=absolute)

    assert _passes(CO14, invoice([("40.00", "EUR")]))
    assert _passes(CO14, invoice([("40", "EUR")]))                                   # 40 et 40.00 sont égaux
    assert _passes(CO14, invoice([("35.50", "EUR")], taxes=("30.00", "5.50")))
    assert _passes(CO14, invoice([("40.00", "EUR")], taxes=(("30.00", "10.00"),)))   # deux montants dans une ventilation
    assert _passes(CO14, invoice([("40.13", "EUR")], taxes=("20.125", "20.00")))     # 40.125 -> 40.13
    assert _passes(CO14, invoice([("-40.12", "EUR")], taxes=("-20.125", "-20.00")))  # demi vers +infini
    assert _passes(CO14, invoice([("0.00", "EUR")], taxes=()))                       # aucune ventilation : zéro
    # Écart ; le total déclaré n'est pas arrondi.
    error = _one(CO14, invoice([("41.00", "EUR")]))
    assert (error.bt, error.field_name, error.line) == ("BT-110", "Montant total de TVA", 93)
    assert error.xml_tag == TOTALS_PATH + "/ram:TaxTotalAmount"
    assert (error.received_value, error.expected_value) == ("41.00", "40.00")
    assert error.message == ("Le montant total de TVA indiqué (41.00 EUR) ne correspond pas au montant de TVA de la "
                             "ventilation de TVA, soit 40.00.")
    assert error.recommendation == ("Vérifiez le montant de TVA de chaque ventilation et le montant total de TVA, puis "
                                    "corrigez la donnée erronée. Relancez ensuite la validation.")
    assert _one(CO14, invoice([("40.125", "EUR")], taxes=("20.125", "20.00"))).expected_value == "40.13"
    # Sans aucun montant de ventilation, la valeur calculée est citée dans la devise que déclare le total.
    assert _one(CO14, invoice([("40.00", "EUR")], taxes=())).message.endswith(
        "ne correspond pas à la somme des montants de TVA des ventilations de TVA (aucun montant de TVA), soit 0.00 EUR.")
    assert _one(CO14, invoice([("1.00", "EUR")], taxes=("30.00", "5.50", "0.00"))).message.endswith(
        "ne correspond pas à la somme des montants de TVA des 3 ventilations de TVA, soit 35.50.")
    assert _one(CO14, invoice([("1.00", "EUR")], taxes=(("30.00", "10.00"), ()))).message.endswith(
        "ne correspond pas à la somme des 2 montants de TVA portés par les 2 ventilations de TVA, soit 40.00.")
    # Contexte : attribut de devise égal au code de devise de la facture, au caractère près.
    for currency in ("USD", "eur", " EUR", "EUR ", "", None):
        other = invoice([("999.00", currency)])
        assert CHECKS[CO14](other) == [] and _scope(CO14, other) == NOT_APPLICABLE
    assert _scope(CO14, invoice([("999.00", "EUR")], currencies=())) == NOT_APPLICABLE       # aucun code de devise
    assert _one(CO14, invoice([("999.00", "EUR ")], currencies=("EUR ",))).received_value == "999.00"
    # Le total exprimé dans une autre devise n'est pas contrôlé ; deux totaux dans la devise de la facture le sont
    # tous les deux, chacun pour lui-même (aucun n'est choisi).
    assert _passes(CO14, invoice([("40.00", "EUR"), ("999.00", "USD")]))
    assert _passes(CO14, invoice([("999.00", "USD"), ("40.00", "EUR")]))
    errors = CHECKS[CO14](invoice([("40.00", "EUR"), ("41.00", "EUR"), ("42.00", "EUR")]))
    assert [(error.line, error.received_value) for error in errors] == [(94, "41.00"), (95, "42.00")]
    assert errors[0].message.startswith("Le montant total de TVA n° 2 indiqué (41.00 EUR) ne correspond pas ")
    assert errors[1].message.startswith("Le montant total de TVA n° 3 indiqué (42.00 EUR) ne correspond pas ")
    # Plusieurs codes de devise (que le schéma n'admet pas) : un total est visé dès qu'il égale l'un d'eux.
    assert len(CHECKS[CO14](invoice([("1.00", "EUR"), ("2.00", "USD"), ("3.00", "GBP")], currencies=("EUR", "USD")))) == 2
    # Bloc de totaux placé ailleurs : son total de TVA est visé ; les ventilations, elles, sont lues au chemin absolu.
    elsewhere = invoice([("41.00", "EUR")], absolute=False)
    assert _one(CO14, elsewhere).expected_value == "40.00"
    elsewhere.header_trade_taxes = [_breakdown("1.00")]                              # « où qu'il soit » : jamais lu ici
    elsewhere.line_items[0].trade_taxes = [_breakdown("1.00")]
    assert _one(CO14, elsewhere).expected_value == "40.00"


# ---------------- BR-CO-15 : montant total TTC ----------------

@pytest.mark.parametrize("exclusive, tax_totals, grand, expected", [
    ("200.00", [("40.00", "EUR")], "240.00", None),
    ("200.00", [("40.00", "EUR")], "240", None),
    ("200.00", [("40.00", "EUR")], "241.00", "240.00"),
    ("200.00", [("40.125", "EUR")], "240.13", None),                # 240.125 -> 240.13
    ("200.00", [("40.125", "EUR")], "240.12", "240.13"),
    ("200.00", [("40.125", "EUR")], "240.125", "240.13"),           # le total déclaré n'est pas arrondi
    ("-200.00", [("-40.125", "EUR")], "-240.12", None),             # demi vers +infini
    ("200.00", [("40.00", "EUR"), ("43.20", "USD")], "240.00", None),      # l'autre devise n'est pas lue
    ("200.00", [("43.20", "USD"), ("40.00", "EUR")], "240.00", None),
    ("200.00", [("0.00", "EUR")], "200.00", None),
    # Seconde branche : TTC = hors TVA, quel que soit le nombre de totaux de TVA dans la devise.
    ("200.00", [], "200.00", None), ("200.00", [("40.00", "EUR"), ("40.00", "EUR")], "200.00", None),
    ("200.00", [("40.00", "EUR")], "200.0", None), ("200.00", [("5.00", "USD")], "200.00", None),
])
def test_br_co_15_adds_the_single_vat_total_of_the_invoice_currency_or_equals_the_total_without_vat(
        exclusive, tax_totals, grand, expected):
    block = _totals(exclusive=exclusive, tax=None, grand=grand,
                    extra=[_m("TaxTotalAmount", value, currency) for value, currency in tax_totals])
    invoice = _facture(block)
    if expected is None:
        assert _passes(CO15, invoice)
        return
    error = _one(CO15, invoice)
    assert (error.bt, error.field_name, error.xml_tag) == ("BT-112", "Montant total TTC",
                                                           TOTALS_PATH + "/ram:GrandTotalAmount")
    assert (error.received_value, error.expected_value) == (grand, expected)
    assert error.message == (f"Le montant total TTC indiqué ({grand}) ne correspond pas au total hors TVA ({exclusive}) "
                             f"augmenté de la TVA ({tax_totals[0][0]} EUR), soit {expected}.")
    assert error.recommendation == (
        "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
        "donnée erronée. Relancez ensuite la validation.")


def test_br_co_15_vat_total_count_currency_writing_and_missing_operands():
    def invoice(tax_totals, currencies=("EUR",), grand="240.00", exclusive="200.00", absolute=True):
        block = _totals(exclusive=exclusive, tax=None, grand=grand,
                        extra=[_m("TaxTotalAmount", value, currency) for value, currency in tax_totals])
        return _facture(block, currencies=currencies, absolute=absolute)

    head = "Le montant total TTC ne peut pas être vérifié : "
    one = "Faites figurer un seul montant total de TVA dans la devise de la facture, " + RELANCER_TEXT
    # Aucun total de TVA dans la devise de la facture, ou plusieurs : c'est l'assertion qui en exige un seul.
    error = _one(CO15, invoice([]))
    assert (error.message, error.recommendation) == (
        head + "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR), alors qu'un seul est "
        "attendu.", one)
    assert (error.received_value, error.expected_value) == ("240.00", None)
    for totals in ([("40.00", None)], [("40.00", "USD")], [("40.00", "eur")]):
        assert _one(CO15, invoice(totals)).message.startswith(head + "aucun montant total de TVA n'est exprimé dans ")
    error = _one(CO15, invoice([("40.00", "EUR"), ("40.00", "EUR")]))
    assert error.message == head + ("2 montants totaux de TVA sont exprimés dans la devise de la facture (EUR), alors "
                                    "qu'un seul est attendu.")
    assert _one(CO15, invoice([("1.00", "EUR"), ("2.00", "EUR"), ("3.00", "EUR")])).message.startswith(
        head + "3 montants totaux de TVA sont exprimés ")
    # Code de devise vide : c'est un code, auquel aucun total de TVA ne correspond.
    assert _one(CO15, invoice([("40.00", "EUR")], currencies=("",))).message == head + (
        "aucun montant total de TVA n'est exprimé dans la devise de la facture (code de devise vide), alors qu'un "
        "seul est attendu.")
    assert _passes(CO15, invoice([("40.00", "")], currencies=("",)))                 # attribut vide égal au code vide
    # Même devise écrite autrement (espaces) : la comparaison se fait au caractère près ; la phrase le dit.
    for code, attribute in (("EUR ", "EUR"), ("EUR", " EUR"), ("\nEUR", "EUR")):
        error = _one(CO15, invoice([("40.00", attribute)], currencies=(code,)))
        assert error.message == head + (
            "le code de devise de la facture et celui du montant total de TVA désignent la même devise (EUR) mais ne "
            "sont pas écrits de la même façon, alors qu'ils doivent être identiques au caractère près.")
        assert error.recommendation == ("Écrivez ces deux codes de devise exactement de la même façon, sans espace ni "
                                        "retour à la ligne, " + RELANCER_TEXT)
    assert _passes(CO15, invoice([("40.00", "EUR ")], currencies=("EUR ",)))        # écrits de la même façon
    # Montant total TTC ou hors TVA absent : les deux branches sont fausses.
    cases = {(None, "200.00"): "il est absent", ("240.00", None): "le montant total hors TVA est absent",
             (None, None): "il est absent, de même que le montant total hors TVA"}
    for (grand, exclusive), missing in cases.items():
        error = _one(CO15, invoice([("40.00", "EUR")], grand=grand, exclusive=exclusive))
        assert error.message == head + missing + "."
        assert error.recommendation == "Complétez les totaux de la facture, " + RELANCER_TEXT
    # Chemins absolus : un bloc de totaux placé ailleurs n'est pas lu — les deux montants manquent ; sans aucun
    # bloc de totaux, de même.
    for missing_block in (invoice([("40.00", "EUR")], absolute=False), _facture([])):
        error = _one(CO15, missing_block)
        assert error.message == head + "il est absent, de même que le montant total hors TVA."
        assert error.xml_tag == TOTALS_PATH + "/ram:GrandTotalAmount" and error.line is None
    # Sans code de devise : « every » ne porte sur rien — sans objet.
    without = invoice([], currencies=())
    assert CHECKS[CO15](without) == [] and _scope(CO15, without) == NOT_APPLICABLE
    # Plusieurs codes de devise (que le schéma n'admet pas) : chacun doit être satisfait.
    assert _passes(CO15, invoice([("40.00", "EUR"), ("40.00", "USD")], currencies=("EUR", "USD")))
    assert _one(CO15, invoice([("40.00", "EUR")], currencies=("EUR", "USD"))).message == head + (
        "aucun montant total de TVA n'est exprimé dans la devise de la facture (USD), alors qu'un seul est attendu.")
    assert _one(CO15, invoice([("40.00", "EUR"), ("41.00", "USD")], currencies=("EUR", "USD"))).message.endswith(
        "augmenté de la TVA (41.00 USD), soit 241.00.")


# ---------------- Gardes avant calculs ; valeurs illisibles ----------------

@pytest.mark.parametrize("rule_id", [CO10, CO11, CO12, CO13, CO14, CO15])
def test_repeated_guarded_operand_makes_the_calculation_not_evaluable_never_the_first_occurrence(rule_id):
    """Contrat de R18 : un opérande gardé porté plusieurs fois rend la règle NON ÉVALUABLE. Les deux valeurs sont
    choisies pour que la première occurrence satisfasse la règle dans un ordre et la viole dans l'autre : aucun
    des deux ordres ne donne de résultat."""
    correct = {"LineTotalAmount": "200.00", "AllowanceTotalAmount": "10.00", "ChargeTotalAmount": "5.00",
               "TaxBasisTotalAmount": "195.00", "GrandTotalAmount": "234.00"}
    reductions = [_reduction(("false",), "10.00"), _reduction(("true",), "5.00")]

    def invoice(name=None, values=()):
        arguments = dict(lines="200.00", allowances="10.00", charges="5.00", exclusive="195.00",
                         tax=("39.00", "EUR"), grand="234.00")
        key = {"LineTotalAmount": "lines", "AllowanceTotalAmount": "allowances", "ChargeTotalAmount": "charges",
               "TaxBasisTotalAmount": "exclusive", "GrandTotalAmount": "grand"}
        extra = []
        if name is not None:
            arguments[key[name]] = None
            extra = [_m(name, value) for value in values]
        return _facture(_totals(**arguments, extra=extra), reductions=reductions, taxes=[_breakdown("39.00")])

    assert _passes(rule_id, invoice())
    for name in GUARDED_OPERANDS[rule_id]:
        for values in ((correct[name], "999.00"), ("999.00", correct[name]), (correct[name], correct[name])):
            repeated = invoice(name, values)
            (block,) = repeated.monetary_summations
            assert cii.header_total_guard_scope(block, name) == MULTIPLE_VALUES     # moyen livré aux lots 2 et 3
            assert CHECKS[rule_id](repeated) == [] and _scope(rule_id, repeated) == MULTIPLE_VALUES
            assert CHECKS[cii.GUARDED_HEADER_TOTALS[name]](repeated) != []          # la garde, elle, le signale
        # Une seule occurrence, fausse : la règle est évaluée et violée.
        assert len(CHECKS[rule_id](invoice(name, ("999.00",)))) == 1
    # Un montant gardé qui n'est pas un opérande de la règle peut être répété sans la rendre non évaluable ; le
    # total de TVA, sans garde, ne rend jamais une règle non évaluable.
    for other in set(correct) - set(GUARDED_OPERANDS[rule_id]) | {"RoundingAmount", "DuePayableAmount"}:
        doubled = invoice()
        doubled.monetary_summations[0].amounts.extend([_m(other, "999.00"), _m(other, "999.00")])
        assert _scope(rule_id, doubled) == EVALUATED, other
    two_vat_totals = invoice()
    two_vat_totals.monetary_summations[0].amounts.append(_m("TaxTotalAmount", "39.00", "EUR"))
    assert _scope(rule_id, two_vat_totals) == EVALUATED


def test_br_co_15_repeated_total_across_two_header_blocks_is_not_evaluable_either():
    first, second = _totals(), _totals(line=120)
    invoice = _facture([first, second])
    assert CHECKS[CO15](invoice) == [] and _scope(CO15, invoice) == MULTIPLE_VALUES
    # Un seul des deux blocs porte les deux montants : évaluée.
    assert _passes(CO15, _facture([first, _totals(exclusive=None, grand=None, tax=None, line=120)]))


@pytest.mark.parametrize("rule_id, build", [
    (CO10, lambda: _facture(_totals(lines="abc"))),
    (CO10, lambda: _facture(lines=[_item(1, "x")])),
    (CO11, lambda: _facture(_totals(allowances="abc"))),
    (CO11, lambda: _facture(_totals(allowances="1.00"), reductions=[_reduction(("false",), "")])),
    (CO12, lambda: _facture(_totals(charges="1.00"), reductions=[_reduction(("true",), "un")])),
    (CO13, lambda: _facture(_totals(exclusive=""))),
    (CO13, lambda: _facture(_totals(charges="x"))),
    (CO14, lambda: _facture(_totals(tax=("x", "EUR")))),
    (CO14, lambda: _facture(taxes=[_breakdown("x")])),
    (CO15, lambda: _facture(_totals(grand="x"))),
    (CO15, lambda: _facture(_totals(tax=("x", "EUR")))),
])
def test_unreadable_amount_makes_the_calculation_not_evaluable(rule_id, build):
    """Un montant qui n'est pas un décimal ne passe pas le schéma ; s'il survenait, la conversion de l'assertion
    échouerait : la règle n'est ni violée ni satisfaite."""
    invoice = build()
    assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == UNREADABLE
    assert UNREADABLE == (cii.SCOPE_NOT_EVALUABLE, "VALEUR_ILLISIBLE")


# ---------------- Parser : ajouts du lot ----------------

def test_parser_reads_the_absolute_allowances_breakdowns_and_the_lines_of_each_totals_block():
    """Ajouts du lot au modèle, comparés à un comptage indépendant sur le fichier : remises, charges et
    ventilations de TVA du règlement de la transaction de la racine ; lignes de la transaction de chaque bloc
    de totaux (les objets mêmes de `line_items`)."""
    names = ("cii_valide_reference.xml", "cii_donnees_multi_lignes_taux_remises_charges.xml",
             "cii_r18_brco11_12_indicateurs_ecrits_autrement.xml", "cii_r18_brco11_12_blocs_sans_indicateur.xml",
             "cii_r18_brco11_remise_deux_montants.xml", "cii_r18_brco11_remise_de_ligne_non_sommee.xml",
             "cii_r18_brco14_deux_taux.xml", "cii_r18_brco14_ventilation_deux_montants.xml",
             "cii_r18_brco10_aucune_ligne.xml", "cii_r18_brco10_ligne_deux_montants_nets.xml",
             "cii_r18_gardes_sans_bloc_de_totaux.xml")
    counted = 0
    for name in names:
        root = etree.parse(str(SYN / name)).getroot()
        invoice = parse_cii_invoice(str(SYN / name))
        reductions = root.xpath(SETTLEMENT_PATH + "/ram:SpecifiedTradeAllowanceCharge", namespaces=NS)
        assert [(item.location.line, [text.raw_text for holder in item.charge_indicators for text in holder.indicators],
                 [amount.raw_text for amount in item.actual_amounts])
                for item in invoice.root_settlement_allowance_charges] == [
            (node.sourceline, [i.text or "" for i in node.xpath("ram:ChargeIndicator/udt:Indicator", namespaces=NS)],
             [a.text or "" for a in node.xpath("ram:ActualAmount", namespaces=NS)]) for node in reductions], name
        taxes = root.xpath(SETTLEMENT_PATH + "/ram:ApplicableTradeTax", namespaces=NS)
        assert [(tax.location.line, [amount.raw_text for amount in tax.calculated_amounts])
                for tax in invoice.root_settlement_trade_taxes] == [
            (node.sourceline, [a.text or "" for a in node.xpath("ram:CalculatedAmount", namespaces=NS)])
            for node in taxes], name
        # Pour un document de structure correcte : mêmes éléments que les listes « où qu'il soit » de R17.
        assert invoice.root_settlement_allowance_charges == invoice.header_allowance_charges
        assert invoice.root_settlement_trade_taxes == invoice.header_trade_taxes
        blocks = root.xpath(TOTALS_CONTEXT, namespaces=NS)
        assert len(invoice.monetary_summation_line_items) == len(invoice.monetary_summations) == len(blocks)
        for block, lines in zip(blocks, invoice.monetary_summation_line_items):
            siblings = block.xpath("../../ram:IncludedSupplyChainTradeLineItem", namespaces=NS)
            assert [line.location.line for line in lines] == [node.sourceline for node in siblings]
            assert all(any(line is item for item in invoice.line_items) for line in lines)
            assert [[a.raw_text for a in line.line_total_amounts] for line in lines] == [
                [a.text or "" for a in node.xpath(
                    "ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/"
                    "ram:LineTotalAmount", namespaces=NS)] for node in siblings]
        counted += len(reductions) + len(taxes)
    assert counted > 15
    assert [len(parse_cii_invoice(str(SYN / name)).root_settlement_allowance_charges) for name in names[2:6]] == [4, 2, 1, 0]


def test_parser_keeps_the_absolute_operands_apart_from_elements_placed_elsewhere(tmp_path):
    """Le schéma n'admet le règlement de l'en-tête que dans la transaction de la racine : un second règlement
    placé ailleurs n'atteint pas le parser par le pipeline. Appelé directement sur un tel document, le parser
    ne range dans les listes du chemin absolu que les éléments du règlement de la racine ; le bloc de totaux
    placé ailleurs reçoit les lignes de son propre conteneur (ici : aucune)."""
    tree = etree.parse(str(SYN / "cii_r18_brco13_remises_et_charges.xml"))
    root = tree.getroot()
    (settlement,) = root.xpath(SETTLEMENT_PATH, namespaces=NS)
    (delivery,) = root.xpath("rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeDelivery", namespaces=NS)
    delivery.append(copy.deepcopy(settlement))                                       # règlement imbriqué ailleurs
    path = tmp_path / "reglement_imbrique.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    reread = etree.parse(str(path)).getroot()                                        # relecture indépendante
    assert len(reread.xpath(SETTLEMENT_PATH, namespaces=NS)) == 1
    assert len(reread.xpath("//ram:ApplicableHeaderTradeSettlement", namespaces=NS)) == 2
    invoice = parse_cii_invoice(str(path))
    assert len(invoice.root_settlement_allowance_charges) == 2 and len(invoice.header_allowance_charges) == 4
    assert len(invoice.root_settlement_trade_taxes) == 1 and len(invoice.header_trade_taxes) == 2
    assert len(invoice.header_monetary_summations) == 1 and len(invoice.monetary_summations) == 2
    assert [len(lines) for lines in invoice.monetary_summation_line_items] == [0, 2]   # ordre du document
    # Règles : le bloc imbriqué (contexte « où qu'il soit ») est contrôlé ; ses lignes sont celles de son propre
    # conteneur — aucune : le total des lignes (200.00) n'égale pas une somme nulle. Les remises, les charges et
    # les ventilations lues sont celles du chemin absolu : rien n'est compté deux fois.
    (error,) = cii.check_br_co_10(invoice)
    assert error.expected_value == "0.00" and "/ram:ApplicableHeaderTradeDelivery/" in error.xml_tag
    for rule_id in (BR12, BR13, BR14, BR15, CO11, CO12, CO13, CO14, CO15):
        assert CHECKS[rule_id](invoice) == [], rule_id


def test_guards_run_before_the_calculations_through_the_real_pipeline(tmp_path):
    """Ordre de la composition, par le vrai pipeline : les gardes précèdent les règles de totaux. Un document
    qui répète le montant à payer et dont le total de TVA est en écart publie la garde, puis le calcul ; s'il
    répète aussi le montant total TTC, le calcul qui le lit devient non évaluable."""
    source = (SYN / "cii_r18_brco14_ecart.xml").read_bytes().decode("utf-8")
    due = "        <ram:DuePayableAmount>241.00</ram:DuePayableAmount>\n"
    grand = "        <ram:GrandTotalAmount>241.00</ram:GrandTotalAmount>\n"
    assert source.count(due) == 1 and source.count(grand) == 1
    path = tmp_path / "garde_puis_calcul.xml"
    path.write_bytes(source.replace(due, due * 2).encode("utf-8"))
    result = _run(path, tmp_path / "a", service_context=TARGET)
    # R18, lot 5 — attendu actualisé (avant : « not_evaluable == () ») : BR-CO-16 lit le montant à payer, répété — non évaluable.
    assert _rules(result.report) == [SR487, CO14]
    assert result.trace.rule_scope.not_evaluable == ((CO16, "VALEURS_MULTIPLES"),)
    assert result.trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    path.write_bytes(source.replace(due, due * 2).replace(grand, grand * 2).encode("utf-8"))
    result = _run(path, tmp_path / "b", service_context=TARGET)
    assert _rules(result.report) == [SR482, SR487, CO14]
    # R18, lot 5 — attendu actualisé (avant : BR-CO-15 seule non évaluable ; compteurs (35, 34, 1) ; détail réduit à BR-CO-15) :
    # BR-CO-16 l'est aussi (montant à payer et montant total TTC répétés) ; BR-CL-17 est sans objet ; (45, 42, 3).
    assert result.trace.rule_scope.not_evaluable == ((CO15, "VALEURS_MULTIPLES"), (CO16, "VALEURS_MULTIPLES"))
    scope = result.report["portee_validation"]
    # R18, lot 6 — attendu actualisé (avant : (45, 42, 3)) : (55, 52, 3).
    # R18, lot 7 — attendu actualisé (avant : (55, 52, 3)) : (65, 62, 3).
    # R18, lot 8 — attendu actualisé (avant : (65, 62, 3), détail ouvert par BR-CL-17 seule) : (74, 65, 9) — les six règles des
    # remises et des charges, sans objet, suivent BR-CL-17.
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (74, 65, 9)
    assert scope["detail_non_evaluees"] == [
        {"regle": r, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
        for r in [CL17] + DOCUMENT_LEVEL_RULES] + [
        {"regle": CO15, "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES", "explication": MULTIPLE_TEXT},
        {"regle": CO16, "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES", "explication": MULTIPLE_TEXT}]


def test_second_branch_of_br_co_15_is_an_exact_equality_and_a_repeated_total_is_never_read():
    """Seconde branche de BR-CO-15 : égalité exacte des deux montants déclarés, sans arrondi (200.004 n'égale pas
    200.00). Lecture d'un total gardé : la fonction interne refuse un montant répété plutôt que d'en rendre la
    première occurrence, même si le contrôle de portée était contourné."""
    block = _totals(exclusive="200.00", tax=None, grand="200.004")
    assert _one(CO15, _facture(block)).message.startswith(
        "Le montant total TTC ne peut pas être vérifié : aucun montant total de TVA n'est exprimé ")
    assert _passes(CO15, _facture(_totals(exclusive="200.00", tax=None, grand="200.000")))
    repeated = _totals(lines=None, extra=[_m("LineTotalAmount", "200.00"), _m("LineTotalAmount", "999.00")])
    with pytest.raises(ValueError) as failure:
        cii._only(repeated, "LineTotalAmount")
    assert failure.value.args == ("GUARDED_TOTAL_REPEATED",)
    assert cii._only(_totals(), "LineTotalAmount").raw_text == "200.00" and cii._only(_totals(), "RoundingAmount") is None


# ============================================================
# Lot 5 — montant à payer (BR-CO-16), TVA des ventilations (BR-CO-17, BR-S-09), listes de codes (BR-CL-…)
# ============================================================
# Le vrai pipeline est exercé par la table des fixtures (plus haut) et par tests/test_cii_invoice_messages.py.
# Ci-dessous : la composition et ses compteurs, les faits du schéma, les listes de codes (nombre de valeurs,
# empreinte, comparaison au fichier source), puis chaque règle sur le modèle — branches, bornes, opérandes absents
# ou répétés, cas que le schéma n'admet pas.

import dataclasses  # noqa: E402

from models.cii_invoice import CiiNumeric  # noqa: E402

XSD_QDT = XSD_RAM.parent / "CrossIndustryInvoice_QualifiedDataType_100pD16B.xsd"
BREAKDOWN_PATH = SETTLEMENT_PATH + "/ram:ApplicableTradeTax"
TRANSACTION_PATH = "/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction"
AGREEMENT_PATH = TRANSACTION_PATH + "/ram:ApplicableHeaderTradeAgreement"
VAT_AMOUNT_TITLE = "Montant de TVA de la ventilation"
COMPLETE_BREAKDOWN = "Complétez cette ventilation de TVA, " + RELANCER_TEXT
# Opérandes GARDÉS de BR-CO-16 (écrit à la main d'après le texte de l'assertion : les quatre montants lus « [1] »).
CO16_OPERANDS = ("DuePayableAmount", "GrandTotalAmount", "TotalPrepaidAmount", "RoundingAmount")

# règle -> (identifiant de la liste, nombre de valeurs, empreinte SHA-256 du texte de la liste — valeurs séparées
# par une espace, dans l'ordre du test officiel —, calculée hors dépôt sur le fichier source ; nom de la liste dans
# les phrases ; un code de la liste). Écrit à la main ; les lignes et les contextes sont dans CODE_LIST_RULES.
CODE_LIST_FACTS = {
    CL01: ("EN16931_CII_1_3_16_BR_CL_01_UNCL1001", 62,
           "372862b1c155338decb23acfeeee373e7d55b1add1344666450dced79f8f25f0", "codes de type de facture", "380"),
    CL03: ("EN16931_CII_1_3_16_BR_CL_03_ISO4217", 178,
           "086abfb711a1527cc1466715dfed6bf1eb58650e32e2ad4c738feb7736fe7254", "codes de devise", "EUR"),
    CL04: ("EN16931_CII_1_3_16_BR_CL_04_ISO4217", 178,
           "086abfb711a1527cc1466715dfed6bf1eb58650e32e2ad4c738feb7736fe7254", "codes de devise", "EUR"),
    CL14: ("EN16931_CII_1_3_16_BR_CL_14_ISO3166", 251,
           "2835c3967d0e6e3298360572ba142ffd8ec2d69ea872e5ffef0ae9308ecfd157", "codes de pays", "FR"),
    CL16: ("EN16931_CII_1_3_16_BR_CL_16_UNCL4461", 84,
           "7ebecf886eeeaf9264d3133bf1d75a8588b1a7d15b7c63aa5f7ead83eb6b49f2", "codes de moyen de paiement", "ZZZ"),
    CL17: ("EN16931_CII_1_3_16_BR_CL_17_UNCL5305", 10,
           "145b2d2a5c5f5dc2ebc7bab5982b6929429495aa9f1570b9137851030e7c7695", "codes de catégorie de TVA", "AE"),
    CL18: ("EN16931_CII_1_3_16_BR_CL_18_UNCL5305", 10,
           "145b2d2a5c5f5dc2ebc7bab5982b6929429495aa9f1570b9137851030e7c7695", "codes de catégorie de TVA", "AE"),
}


def _texts(element, values, path=None, line=None):
    """Textes du modèle : None -> aucun élément ; une chaîne -> un élément ; un tuple -> plusieurs."""
    if values is None:
        return []
    values = values if isinstance(values, tuple) else (values,)
    return [CiiText(element=element, raw_text=value, location=CiiLocation(path, line) if path else None)
            for value in values]


def _several(name, values):
    if values is None:
        return []
    return [_m(name, value) for value in (values if isinstance(values, tuple) else (values,))]


def _vat(category="S", basis="200.00", rate="20", amount="40.00", regime="VAT", path=BREAKDOWN_PATH, line=None):
    """Une ventilation de TVA du modèle (None retire l'élément ; un tuple en porte plusieurs)."""
    rates = [] if rate is None else [
        CiiNumeric(element="ram:RateApplicablePercent", raw_text=text, value=_dec(text))
        for text in (rate if isinstance(rate, tuple) else (rate,))]
    return CiiTradeTax(
        element="ram:ApplicableTradeTax", parent_element="ram:ApplicableHeaderTradeSettlement",
        calculated_amounts=_several("CalculatedAmount", amount), basis_amounts=_several("BasisAmount", basis),
        type_codes=_texts("ram:TypeCode", regime), category_codes=_texts("ram:CategoryCode", category),
        rate_applicable_percents=rates, location=CiiLocation(path, line) if path else None)


def _with_vat(*taxes):
    """Facture du modèle dont les ventilations de TVA de niveau document sont `taxes`."""
    invoice = _facture(taxes=taxes)
    invoice.header_trade_taxes = list(taxes)
    invoice.trade_taxes = list(taxes)
    return invoice


def _payable(due="240.00", grand="240.00", prepaid=None, rounding=None, extra=()):
    """Facture du modèle : montant à payer, total TTC et, s'ils sont donnés, montant déjà payé et arrondi."""
    more = [_m(name, value) for name, value in (("TotalPrepaidAmount", prepaid), ("RoundingAmount", rounding))
            if value is not None]
    return _facture(_totals(grand=grand, due=due, extra=more + list(extra)))


def _digest(values):
    return hashlib.sha256(" ".join(values).encode("utf-8")).hexdigest()


def test_lot_5_rules_follow_lot_4_with_their_closed_list_counters():
    """Compteurs cumulés du profil après le lot 5 : 45 règles exécutées (7 + 18 gardes + 10 + 10), 3 interceptées,
    11 couvertures métier, 3 compléments syntaxiques, 18 gardes, 7 règles de listes de codes, 45 fonctions."""
    # R18, lot 6 — attendu actualisé (avant : tranches « [35:] », les règles du lot 5 fermaient la composition ; 45 identifiants) :
    # « [35:45] », dix règles les suivent ; 55 identifiants.
    assert cii.IMPLEMENTATION_IDS[35:45] == tuple("EN16931-CII." + rule for rule in LOT5_RULE_IDS)
    # R18, lot 7 — attendu actualisé (avant : 55 identifiants) : 65.
    # R18, lot 8 — attendu actualisé (avant : 65 identifiants) : 74, les neuf règles du lot 8 comprises.
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS and len(cii.IMPLEMENTATION_IDS) == 74
    assert [(rule, coverage) for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[35:45]] == [
        (CO16, "COV-CII-13"), (CO17, "COV-CII-14"), (S09, "COV-CII-14"),
        (CL01, None), (CL03, None), (CL04, None), (CL14, None), (CL16, None), (CL17, None), (CL18, None)]
    for implementation_id, rule_id, _coverage, function in cii.IMPLEMENTATIONS[35:45]:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_" + rule_id.lower().replace("-", "_")
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 8 — attendu actualisé (avant : 65 fonctions distinctes) : 74.
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74          # R18, lot 7 — avant : 55 (lot 6 — avant : 45)
    assert sorted({c for c in identifiers if c and c.startswith("COV-CII-")}) == [
        "COV-CII-02", "COV-CII-03", "COV-CII-04", "COV-CII-05", "COV-CII-06", "COV-CII-07", "COV-CII-08",
        "COV-CII-09", "COV-CII-10", "COV-CII-11", "COV-CII-12", "COV-CII-13", "COV-CII-14", "COV-CII-15",
        # R18, lot 8 — attendu actualisé (avant : seize couvertures métier) : dix-neuf, avec COV-CII-18, 19 et 20 (lot 8).
        "COV-CII-16", "COV-CII-17", "COV-CII-18", "COV-CII-19", "COV-CII-20"]  # R18, lot 8 — avant : sans COV-CII-18, 19 et 20 ; R18, lot 7 — avant : sans COV-CII-16 et 17 (lot 6 — avant : sans COV-CII-05, 06 et 15)
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == [
        "SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    # Sans identifiant de référentiel : les dix-huit gardes et les sept règles de listes de codes, comptées à part.
    assert cii.CODE_LIST_RULE_IDS == LOT5_CODE_LIST_RULE_IDS and len(cii.GUARD_RULE_IDS) == 18
    assert not set(cii.GUARD_RULE_IDS) & set(cii.CODE_LIST_RULE_IDS)
    assert identifiers.count(None) == 18 + 7 and len(cii.INTERCEPTED_UPSTREAM) == 3
    # R18, lot 6 — attendu actualisé (avant : 20) : 30, avec les dix règles du lot 6.
    # R18, lot 7 — attendu actualisé (avant : 30) : 40, avec les dix règles du lot 7.
    # R18, lot 8 — attendu actualisé (avant : 40 règles à identifiant de référentiel) : 49, avec les neuf du lot 8.
    assert len(identifiers) - identifiers.count(None) == 49          # 17 avant le lot 5 : BR-CO-16, BR-CO-17, BR-S-09
    # Aucune des dix règles n'est interceptée ; chacune a ses lignes citées dans sa documentation.
    assert not set(INTERCEPTED) & set(LOT5_RULE_IDS)
    for rule_id in LOT5_RULE_IDS:
        line, context_line, _context, _test = OFFICIAL_ASSERTIONS[rule_id]
        assert f"{rule_id} (ligne {line}), contexte ligne {context_line}" in CHECKS[rule_id].__doc__
    # Ordre à l'intérieur du lot : les trois calculs, puis les listes de codes par numéro croissant.
    assert [int(rule[-2:]) for rule in LOT5_CODE_LIST_RULE_IDS] == [1, 3, 4, 14, 16, 17, 18]


def test_schema_leaves_every_lot_5_rule_violable():
    """Faits du schéma D16B (variante non couplée, lus dans la copie du schéma) sur lesquels reposent les règles :
    les montants de BR-CO-16 sont facultatifs et répétables ; une ventilation porte au plus un régime, une catégorie
    et un taux, mais plusieurs montants et plusieurs bases ; les codes sont des jetons sans énumération."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}

    def declared(type_name):
        return {e.get("name"): (e.get("type"), e.get("minOccurs", "1"), e.get("maxOccurs", "1"))
                for e in types[type_name].iter(xs + "element")}

    block = declared("TradeSettlementHeaderMonetarySummationType")
    for name in CO16_OPERANDS + ("TaxTotalAmount",):
        assert block[name] == ("udt:AmountType", "0", "unbounded"), name
    assert declared("TradeSettlementLineMonetarySummationType")["TaxTotalAmount"] == ("udt:AmountType", "0", "unbounded")
    tax = declared("TradeTaxType")
    assert tax["CalculatedAmount"] == tax["BasisAmount"] == ("udt:AmountType", "0", "unbounded")
    assert tax["TypeCode"] == ("qdt:TaxTypeCodeType", "0", "1")
    assert tax["CategoryCode"] == ("qdt:TaxCategoryCodeType", "0", "1")
    assert tax["RateApplicablePercent"] == ("udt:PercentType", "0", "1")
    settlement = declared("HeaderTradeSettlementType")
    assert settlement["ApplicableTradeTax"] == ("ram:TradeTaxType", "0", "unbounded")
    assert settlement["InvoiceCurrencyCode"] == ("qdt:CurrencyCodeType", "0", "1")
    assert settlement["SpecifiedTradeSettlementPaymentMeans"] == ("ram:TradeSettlementPaymentMeansType", "0", "unbounded")
    assert declared("TradeSettlementPaymentMeansType")["TypeCode"] == ("qdt:PaymentMeansCodeType", "0", "1")
    assert declared("ExchangedDocumentType")["TypeCode"] == ("qdt:DocumentCodeType", "0", "1")
    assert declared("TradeAddressType")["CountryID"] == ("qdt:CountryIDType", "0", "1")
    assert declared("TradeAllowanceChargeType")["CategoryTradeTax"] == ("ram:TradeTaxType", "0", "unbounded")
    # Chaque type de code étend un type de contenu qui restreint xsd:token sans aucune énumération : le contrôle de
    # structure laisse passer toute valeur — aucune règle de liste de codes n'est interceptée.
    qdt = etree.parse(str(XSD_QDT)).getroot()
    complex_types = {node.get("name"): node for node in qdt.findall(xs + "complexType")}
    simple_types = {node.get("name"): node for node in qdt.findall(xs + "simpleType")}
    for name in ("DocumentCodeType", "CurrencyCodeType", "CountryIDType", "PaymentMeansCodeType", "TaxCategoryCodeType"):
        base = complex_types[name].find(xs + "simpleContent/" + xs + "extension").get("base")
        assert base == "qdt:" + name[:-4] + "ContentType", name
        restriction = simple_types[base[4:]].find(xs + "restriction")
        assert restriction.get("base") == "xsd:token" and len(restriction) == 0, name
    udt = {node.get("name"): node for node in etree.parse(str(XSD_UDT)).getroot().findall(xs + "complexType")}
    attributes = {a.get("name"): a.get("type") for a in udt["AmountType"].iter(xs + "attribute")}
    assert attributes["currencyID"] == "xsd:token"
    assert udt["PercentType"].find(xs + "simpleContent/" + xs + "extension").get("base") == "xsd:decimal"


# ---------------- Listes de codes : constantes ----------------

def test_code_lists_are_frozen_by_count_and_digest_and_declared_in_the_registry():
    """Les sept listes : identifiant, nombre de valeurs, empreinte du texte de la liste (celle du fichier source,
    calculée hors dépôt) — sans lire aucun fichier source. L'égalité au fichier source, valeur par valeur, est
    contrôlée par test_official_tests_are_copied_in_the_module_and_match_the_source_when_present quand il est présent."""
    assert tuple(CODE_LIST_FACTS) == tuple(CODE_LIST_RULES) == LOT5_CODE_LIST_RULE_IDS == cii.CODE_LIST_RULE_IDS
    assert tuple(cii.CODE_LISTS) == CII_CODE_LIST_IDS == tuple(fact[0] for fact in CODE_LIST_FACTS.values())
    for rule_id, (list_id, count, digest, _name, sample) in CODE_LIST_FACTS.items():
        values = cii.CODE_LISTS[list_id]
        constant = "CODE_LIST_" + rule_id.replace("-", "_")
        assert getattr(cii, constant + "_ID") == list_id and getattr(cii, constant) is values
        assert isinstance(values, tuple) and len(values) == len(set(values)) == count, rule_id
        assert _digest(values) == digest, rule_id                     # mêmes valeurs, même ordre que le test officiel
        assert all(isinstance(code, str) and code and code == code.strip() and " " not in code for code in values)
        assert sample in values and dispatcher.AVAILABLE_CODE_LISTS[list_id] is values
        assert list_id.startswith("EN16931_CII_1_3_16_" + rule_id.replace("-", "_") + "_")
    # Quelques faits lus dans le fichier source (écrits à la main).
    assert cii.CODE_LIST_BR_CL_17 == cii.CODE_LIST_BR_CL_18 == ("AE", "L", "M", "E", "S", "Z", "G", "O", "K", "B")
    assert cii.CODE_LIST_BR_CL_03 == cii.CODE_LIST_BR_CL_04 and cii.CODE_LIST_BR_CL_03 is not cii.CODE_LIST_BR_CL_04
    assert cii.CODE_LIST_BR_CL_17 is not cii.CODE_LIST_BR_CL_18
    assert cii.CODE_LIST_BR_CL_01[0] == "71" and cii.CODE_LIST_BR_CL_01[-1] == "935" and "999" not in cii.CODE_LIST_BR_CL_01
    assert {"380", "381", "384", "389", "751"} <= set(cii.CODE_LIST_BR_CL_01)
    assert {"EUR", "USD", "HUF", "XXX"} <= set(cii.CODE_LIST_BR_CL_04) and "EUX" not in cii.CODE_LIST_BR_CL_04
    assert all(len(code) == 3 and code.isalnum() and code == code.upper() for code in cii.CODE_LIST_BR_CL_04)
    assert {"FR", "DE", "1A", "XI"} <= set(cii.CODE_LIST_BR_CL_14) and not {"XX", "ZZ"} & set(cii.CODE_LIST_BR_CL_14)
    assert all(len(code) == 2 and code == code.upper() for code in cii.CODE_LIST_BR_CL_14)
    assert {"1", "30", "58", "70", "74", "98", "ZZZ"} <= set(cii.CODE_LIST_BR_CL_16)
    assert not {"0", "71", "72", "73", "99"} & set(cii.CODE_LIST_BR_CL_16)
    # Registre et dispatcher : les sept listes, à la suite de celles des autres profils, sans rien d'autre.
    assert get_ruleset(RULESET).code_list_refs == CII_CODE_LIST_IDS
    assert dispatcher.available_code_list_ids()[-7:] == CII_CODE_LIST_IDS
    assert len(dispatcher.AVAILABLE_CODE_LISTS) == 23 == len(set(dispatcher.available_code_list_ids()))
    # Aucune constante partagée avec les listes des autres profils : ni identifiant, ni objet.
    others = {**cn_rules.CODE_LISTS, **peppol.CODE_LISTS}
    assert not set(cii.CODE_LISTS) & set(others)
    assert not any(values is other for values in cii.CODE_LISTS.values() for other in others.values())
    assert dispatcher.available_code_list_ids()[:16] == (
        "ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES") + tuple(cn_rules.CODE_LISTS) + tuple(
        name for name in peppol.CODE_LISTS if name not in cn_rules.CODE_LISTS)


def test_code_lists_equal_the_lists_of_the_source_file_when_it_is_present(record_property):
    """Comparaison directe au fichier source (lu, jamais exécuté) : pour chaque règle, la liste du module est celle
    du test officiel — mêmes valeurs, même ordre, même nombre. Sans le fichier (clone : docs/ n'est pas suivi), le
    test passe et dit ce qu'il n'a pas vérifié ; les empreintes, elles, restent contrôlées par le test précédent."""
    if not SOURCE.is_file() or hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA256:
        record_property("non_verifie", "égalité des listes du module et des listes du fichier CEN : fichier absent "
                                       "de ce poste ou d'une autre version")
        return
    namespace = "{http://purl.oclc.org/dsdl/schematron}"
    found = {}
    for assertion in etree.parse(str(SOURCE)).getroot().iter(namespace + "assert"):
        if assertion.get("id") in CODE_LIST_RULES:
            match = re.fullmatch(
                r"\(\(not\(contains\(normalize-space\((\.|@currencyID)\), ' '\)\) and contains\(' (.*) ', "
                r"concat\(' ', normalize-space\((\.|@currencyID)\), ' '\)\)\)\)", assertion.get("test"))
            assert match and match.group(1) == match.group(3), assertion.get("id")
            found[assertion.get("id")] = (assertion.sourceline, match.group(1), tuple(match.group(2).split(" ")))
    assert tuple(found) == LOT5_CODE_LIST_RULE_IDS
    for rule_id, (line, node, values) in found.items():
        list_id, count, digest, _name, _sample = CODE_LIST_FACTS[rule_id]
        assert (line, node) == (CODE_LIST_RULES[rule_id][0], CODE_LIST_RULES[rule_id][3]), rule_id
        assert values == cii.CODE_LISTS[list_id] and len(values) == count and _digest(values) == digest, rule_id
    record_property("verifie", "les sept listes du module sont celles du fichier CEN, valeur par valeur")


# ---------------- BR-CO-16 : montant à payer ----------------

@pytest.mark.parametrize("prepaid, rounding, due, expected, message", [
    # aucun des deux : BT-115 = BT-112
    (None, None, "240.00", None, None),
    (None, None, "240.01", "240.00",
     "Le montant à payer indiqué (240.01) ne correspond pas au montant total TTC (240.00), alors qu'aucun montant "
     "déjà payé ni arrondi n'est indiqué."),
    # déjà payé seul : BT-115 = BT-112 − BT-113
    ("40.00", None, "200.00", None, None),
    ("40.00", None, "240.00", "200.00",
     "Le montant à payer indiqué (240.00) ne correspond pas au total TTC (240.00) diminué du montant déjà payé "
     "(40.00), soit 200.00."),
    # arrondi seul : BT-115 = BT-112 + BT-114
    (None, "0.05", "240.05", None, None),
    (None, "0.05", "240.00", "240.05",
     "Le montant à payer indiqué (240.00), une fois l'arrondi (0.05) retiré, s'établit à 239.95 et ne correspond "
     "pas au montant total TTC (240.00)."),
    # les deux : BT-115 = BT-112 − BT-113 + BT-114
    ("40.00", "-0.05", "199.95", None, None),
    ("40.00", "-0.05", "200.00", "199.95",
     "Le montant à payer indiqué (200.00), une fois l'arrondi (-0.05) retiré, s'établit à 200.05 et ne correspond "
     "pas au total TTC (240.00) diminué du montant déjà payé (40.00), soit 200.00."),
    # présents et nuls : mêmes branches, mêmes égalités
    ("0.00", "0", "240.00", None, None),
    ("0.00", None, "240.00", None, None),
    (None, "0.00", "240.00", None, None),
    # le montant déjà payé ne s'ajoute pas, l'arrondi ne se retranche pas
    ("40.00", None, "280.00", "200.00", None),
    (None, "0.05", "239.95", "240.05", None),
    ("40.00", "0.05", "199.95", "200.05", None),
])
def test_br_co_16_follows_the_four_branches_of_the_assertion(prepaid, rounding, due, expected, message):
    invoice = _payable(due=due, prepaid=prepaid, rounding=rounding)
    if expected is None:
        assert _passes(CO16, invoice)
        return
    error = _one(CO16, invoice)
    assert (error.bt, error.field_name, error.line) == ("BT-115", "Montant à payer", 90)
    assert error.xml_tag == TOTALS_PATH + "/ram:DuePayableAmount"
    assert (error.received_value, error.expected_value) == (due, expected)
    if message is not None:
        assert error.message == message
    assert error.recommendation.endswith("Relancez ensuite la validation.")


def test_br_co_16_is_an_exact_equality_without_any_rounding():
    """Aucune branche n'arrondit : 240.004 n'égale pas 240.00 ; l'égalité est numérique (240.000 égale 240.00)."""
    assert _one(CO16, _payable(due="240.004")).expected_value == "240.00"
    assert _one(CO16, _payable(due="239.996")).expected_value == "240.00"
    assert _passes(CO16, _payable(due="240.000"))
    assert _passes(CO16, _payable(due=" 240.0\n", grand="+240.00"))
    assert _one(CO16, _payable(due="200.005", prepaid="40.00")).expected_value == "200.00"
    assert _passes(CO16, _payable(due="200.005", prepaid="40.00", rounding="0.005"))
    assert _passes(CO16, _payable(due="-240.00", grand="-240.00"))
    assert _passes(CO16, _payable(due="0.00", grand="240.00", prepaid="240.00"))


def test_br_co_16_missing_operand_is_a_violation_that_says_what_is_missing():
    cases = (
        (dict(due=None), None, "Le montant à payer ne peut pas être vérifié : il est absent."),
        (dict(grand=None), "240.00", "Le montant à payer ne peut pas être vérifié : le montant total TTC est absent."),
        (dict(due=None, grand=None), None,
         "Le montant à payer ne peut pas être vérifié : il est absent, de même que le montant total TTC."),
        (dict(due=None, prepaid="40.00", rounding="0.05"), None,
         "Le montant à payer ne peut pas être vérifié : il est absent."),
    )
    for arguments, received, message in cases:
        error = _one(CO16, _payable(**arguments))
        assert (error.message, error.recommendation) == (
            message, "Complétez les totaux de la facture, " + RELANCER_TEXT)
        assert (error.received_value, error.expected_value, error.bt) == (received, None, "BT-115")
        assert error.xml_tag == TOTALS_PATH + "/ram:DuePayableAmount"


@pytest.mark.parametrize("name", CO16_OPERANDS)
def test_br_co_16_is_not_evaluable_when_a_guarded_operand_is_repeated(name):
    """Écart déclaré : l'assertion lit « [1] » ; un opérande gardé porté plusieurs fois rend la règle NON ÉVALUABLE,
    dans un ordre comme dans l'autre — aucune occurrence n'est choisie, pas même la première."""
    assert name in cii.GUARDED_HEADER_TOTALS
    first, second = _m(name, "240.00"), _m(name, "999.00")
    for extra in ([first, second], [second, first], [first, first]):
        base = {"DuePayableAmount": dict(due=None), "GrandTotalAmount": dict(grand=None)}.get(name, {})
        invoice = _payable(extra=extra, **base)
        assert _scope(CO16, invoice) == MULTIPLE_VALUES and CHECKS[CO16](invoice) == []
        assert CHECKS[cii.GUARDED_HEADER_TOTALS[name]](invoice) != []            # la garde, elle, est violée
    # Un montant non lu par la règle, répété, ne la rend pas non évaluable.
    invoice = _payable(extra=[_m("LineTotalAmount", "1.00"), _m("ChargeTotalAmount", "1.00"), _m("ChargeTotalAmount", "2.00")])
    assert _passes(CO16, invoice)


def test_br_co_16_scope_blocks_and_unreadable_values():
    assert _scope(CO16, _facture(blocks=[])) == NOT_APPLICABLE and CHECKS[CO16](_facture(blocks=[])) == []
    for name in CO16_OPERANDS:
        base = {"DuePayableAmount": dict(due=None), "GrandTotalAmount": dict(grand=None)}.get(name, {})
        invoice = _payable(extra=[_m(name, "abc")], **base)
        assert _scope(CO16, invoice) == UNREADABLE and CHECKS[CO16](invoice) == []
    # Contexte « où qu'il soit » : un bloc placé ailleurs que dans le règlement de la transaction est contrôlé ;
    # avec plusieurs blocs, chacun l'est — une violation par bloc en défaut.
    elsewhere = _facture(_totals(due="250.00"), absolute=False)
    assert _one(CO16, elsewhere).expected_value == "240.00"
    two = _facture([_totals(due="250.00", line=90), _totals(), _totals(grand="100.00", due="90.00", line=120)])
    assert [(e.line, e.received_value, e.expected_value) for e in CHECKS[CO16](two)] == [
        (90, "250.00", "240.00"), (120, "90.00", "100.00")]


# ---------------- BR-S-09 : ventilation de catégorie « S » ----------------

@pytest.mark.parametrize("basis, rate, amount, violated", [
    ("200.00", "20", "40.00", False),
    ("200.00", "20", "40.99", False), ("200.00", "20", "41.00", True),       # bornes strictes : un écart de 1 viole
    ("200.00", "20", "39.01", False), ("200.00", "20", "39.00", True),
    ("200.00", "20", "-40.50", False), ("200.00", "20", "-41.00", True),     # valeur absolue du montant
    ("-200.00", "20", "-40.00", False), ("-200.00", "20", "40.00", False),   # valeur absolue de la base
    # round() arrondit à l'entier le produit base × taux (en pourcentage), demis vers +infini : 0.25 × 10 = 2.5 -> 3
    ("0.25", "10", "1.02", False), ("0.25", "10", "1.03", True),
    ("0.24", "10", "1.01", False), ("0.24", "10", "1.02", True),             # 2.4 -> 2
    ("0.25", "-10", "0.975", False), ("0.25", "-10", "0.98", True),          # -2.5 -> -2 (demi vers +infini)
    ("200.00", "0", "0.99", False), ("200.00", "0", "1.00", True),
    ("1000000000.00", "20", "200000000.99", False), ("1000000000.00", "20", "200000001.00", True),
])
def test_br_s_09_strict_bounds_absolute_values_and_integer_rounding(basis, rate, amount, violated):
    invoice = _with_vat(_vat(basis=basis, rate=rate, amount=amount, line=79))
    if not violated:
        assert _passes(S09, invoice)
        return
    error = _one(S09, invoice)
    assert (error.bt, error.field_name, error.line) == ("BT-117", VAT_AMOUNT_TITLE, 79)
    assert error.xml_tag == BREAKDOWN_PATH + "/ram:CalculatedAmount" and error.received_value == amount
    assert error.recommendation == ("Recalculez le montant de TVA de cette ventilation (base imposable × taux), puis "
                                    "corrigez le montant ou la donnée erronée. Relancez ensuite la validation.")


def test_br_s_09_message_names_the_breakdown_and_its_operands():
    error = _one(S09, _with_vat(_vat(amount="45.00")))
    assert error.message == ("Le montant de TVA de la ventilation de TVA (45.00) ne correspond pas à sa base imposable "
                             "(200.00) multipliée par son taux (20 %), soit 40.00.")
    assert (error.received_value, error.expected_value) == ("45.00", "40.00")
    # Plusieurs ventilations : chacune est désignée par son rang ; une violation par ventilation en défaut.
    errors = CHECKS[S09](_with_vat(_vat(), _vat(basis="100.00", rate="10", amount="20.00"), _vat(category="E"),
                                   _vat(basis="50.00", rate="5.5", amount="9.00")))
    assert [(e.expected_value, e.message.split(" (")[0]) for e in errors] == [
        ("10.00", "Le montant de TVA de la ventilation de TVA n° 2"),
        ("2.75", "Le montant de TVA de la ventilation de TVA n° 4")]


def test_br_s_09_context_is_the_exact_category_code_whatever_the_tax_regime():
    """Contexte : code de catégorie valant exactement « S » — ni retrait d'espaces, ni changement de casse — et
    sans condition sur le régime de taxe ; toute ventilation de niveau document, où que soit le règlement."""
    wrong = dict(amount="45.00")
    for category in ("S ", " S", "s", "S\n", "", "SS", "Z", "E", None):
        invoice = _with_vat(_vat(category=category, **wrong))
        assert _scope(S09, invoice) == NOT_APPLICABLE and CHECKS[S09](invoice) == [], category
    for regime in ("VAT", "vat", "GST", "", None):
        assert _one(S09, _with_vat(_vat(regime=regime, **wrong))).expected_value == "40.00"
    elsewhere = "/rsm:CrossIndustryInvoice/rsm:Autre/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"
    assert _one(S09, _with_vat(_vat(path=elsewhere, **wrong))).xml_tag == elsewhere + "/ram:CalculatedAmount"
    assert _one(S09, _with_vat(_vat(path=None, **wrong))).xml_tag == BREAKDOWN_PATH + "/ram:CalculatedAmount"
    assert _scope(S09, _with_vat()) == NOT_APPLICABLE
    # Une ventilation de ligne n'est pas un nœud de contexte.
    invoice = _with_vat()
    invoice.trade_taxes = [_vat(**wrong)]
    assert _scope(S09, invoice) == NOT_APPLICABLE and CHECKS[S09](invoice) == []


def test_br_s_09_missing_multiple_and_unreadable_operands():
    cases = ((dict(amount=None), None, "il est absent"),
             (dict(basis=None), "40.00", "la base imposable est absente"),
             (dict(rate=None), "40.00", "le taux de TVA est absent"))
    for arguments, received, missing in cases:
        error = _one(S09, _with_vat(_vat(line=78, **arguments)))
        assert error.message == "Le montant de TVA de la ventilation de TVA ne peut pas être vérifié : " + missing + "."
        assert (error.recommendation, error.received_value, error.expected_value) == (COMPLETE_BREAKDOWN, received, None)
        assert (error.line, error.xml_tag) == (78, BREAKDOWN_PATH + "/ram:CalculatedAmount")
    error = _one(S09, _with_vat(_vat(amount=None, basis=None, rate=None)))
    assert error.message.startswith("Le montant de TVA de la ventilation de TVA ne peut pas être vérifié : il est absent, ")
    # Opérande porté plusieurs fois : erreur de type à la lettre — NON ÉVALUABLE, dans un ordre comme dans l'autre.
    for arguments in (dict(amount=("40.00", "1.00")), dict(amount=("1.00", "40.00")), dict(basis=("200.00", "1.00")),
                      dict(basis=("1.00", "200.00")), dict(rate=("20", "10")), dict(rate=("10", "20"))):
        invoice = _with_vat(_vat(**arguments))
        assert _scope(S09, invoice) == MULTIPLE_VALUES and CHECKS[S09](invoice) == [], arguments
    # Une seule ventilation « S » ambiguë suffit ; une ventilation d'une autre catégorie, ambiguë, ne compte pas.
    assert _scope(S09, _with_vat(_vat(), _vat(amount=("40.00", "1.00")))) == MULTIPLE_VALUES
    assert _passes(S09, _with_vat(_vat(), _vat(category="E", amount=("40.00", "1.00"))))
    for arguments in (dict(amount="abc"), dict(basis=""), dict(rate="vingt")):
        invoice = _with_vat(_vat(**arguments))
        assert _scope(S09, invoice) == UNREADABLE and CHECKS[S09](invoice) == [], arguments
    with pytest.raises(ValueError) as failure:
        cii._single([1, 2])
    assert failure.value.args == ("OPERAND_REPEATED",)
    assert cii._single([]) is None and cii._single(["a"]) == "a"


# ---------------- BR-CO-17 : montant de TVA d'une ventilation ----------------

@pytest.mark.parametrize("basis, rate, amount, violated", [
    ("200.00", "20", "40.00", False),
    ("200.00", "20", "41.00", False), ("200.00", "20", "41.01", True),       # bornes larges : un écart de 1 est admis
    ("200.00", "20", "39.00", False), ("200.00", "20", "38.99", True),
    ("200.00", "20", "-41.00", False), ("200.00", "20", "-41.01", True),
    ("-200.00", "20", "40.00", False),
    # arrondi au centime du produit base × taux ÷ 100, demis vers +infini : 0.25 × 10 % = 0.025 -> 0.03
    ("0.25", "10", "1.03", False), ("0.25", "10", "1.031", True),
    ("0.24", "10", "1.02", False), ("0.24", "10", "1.021", True),            # 0.024 -> 0.02
    ("0.25", "-10", "0.98", False), ("0.25", "-10", "0.981", True),          # -0.025 -> -0.02
    # taux arrondi à l'entier non nul : 0.5 -> 1 ; la branche du calcul s'applique avec le taux écrit
    ("200.00", "0.5", "0.00", False), ("200.00", "0.5", "2.00", False), ("200.00", "0.5", "2.01", True),
    # taux négatif arrondi à −1 : la valeur attendue est négative (−1.02) — aucun montant ne la satisfait
    ("200.00", "-0.51", "0.00", True), ("200.00", "-0.51", "1.02", True),
])
def test_br_co_17_inclusive_bounds_and_rounding_to_the_cent(basis, rate, amount, violated):
    invoice = _with_vat(_vat(basis=basis, rate=rate, amount=amount, line=79))
    if not violated:
        assert _passes(CO17, invoice)
        return
    error = _one(CO17, invoice)
    assert (error.bt, error.field_name, error.line) == ("BT-117", VAT_AMOUNT_TITLE, 79)
    assert error.xml_tag == BREAKDOWN_PATH + "/ram:CalculatedAmount" and error.received_value == amount
    assert " ne correspond pas à sa base imposable (" + basis + ") multipliée par son taux (" + rate + " %), soit " in error.message
    assert error.recommendation == ("Vérifiez la base imposable, le taux et le montant de TVA de cette ventilation, puis "
                                    "corrigez la donnée erronée. Relancez ensuite la validation.")


@pytest.mark.parametrize("rate, amount, violated", [
    # taux nul à l'entier (de −0.5 inclus à 0.5 exclu) : le montant de TVA doit s'arrondir à zéro
    ("0", "0.00", False), ("0", "0.49", False), ("0", "0.50", True), ("0", "-0.50", False), ("0", "-0.51", True),
    ("0.4", "0.00", False), ("0.49", "5.00", True), ("-0.5", "0.00", False), ("-0.5", "5.00", True),
    ("0.00", "40.00", True),
])
def test_br_co_17_zero_rate_branch_requires_a_tax_amount_rounding_to_zero(rate, amount, violated):
    invoice = _with_vat(_vat(category="Z", rate=rate, amount=amount))
    if not violated:
        assert _passes(CO17, invoice)
        return
    error = _one(CO17, invoice)
    assert error.message == (f"Le montant de TVA de la ventilation de TVA ({amount}) n'est pas nul, alors que son taux "
                             f"de TVA est de {rate} %.")
    assert (error.received_value, error.expected_value) == (amount, None)
    assert error.recommendation == ("Vérifiez le taux et le montant de TVA de cette ventilation, puis corrigez la donnée "
                                    "erronée. Relancez ensuite la validation.")


def test_br_co_17_reads_the_rate_only_under_the_vat_regime():
    """Le taux n'est lu que si le régime, mis en majuscules et espaces normalisés, vaut « VAT » ; sinon, comme
    lorsqu'il est absent, le montant de TVA doit s'arrondir à zéro."""
    for regime in ("VAT", "vat", " VAT ", "Vat\n"):
        assert _passes(CO17, _with_vat(_vat(regime=regime)))                       # 200.00 × 20 % = 40.00
        assert _one(CO17, _with_vat(_vat(regime=regime, amount="45.00"))).expected_value == "40.00"
    for regime in ("GST", "", "V A T", "VAT ", None):
        error = _one(CO17, _with_vat(_vat(regime=regime)))                           # le taux 20 n'est pas lu
        assert error.message == ("Le montant de TVA de la ventilation de TVA (40.00) n'est pas nul, alors que cette "
                                 "ventilation n'est pas rattachée au régime de la TVA ; son taux ne peut pas être "
                                 "pris en compte.")
        assert error.recommendation == "Indiquez « VAT » comme régime de taxe de cette ventilation, " + RELANCER_TEXT
        assert error.expected_value is None
        assert _passes(CO17, _with_vat(_vat(regime=regime, amount="0.00")))
        assert _passes(CO17, _with_vat(_vat(regime=regime, amount="0.49", rate="abc")))  # taux non lu : jamais illisible
    # Régime de la TVA, aucun taux : même exigence, autre formulation.
    error = _one(CO17, _with_vat(_vat(category="E", rate=None, amount="5.00")))
    assert error.message == ("Le montant de TVA de la ventilation de TVA (5.00) n'est pas nul, alors qu'aucun taux de "
                             "TVA n'est indiqué pour cette ventilation.")
    assert error.recommendation == ("Indiquez le taux de TVA de cette ventilation ou corrigez son montant de TVA, "
                                    + RELANCER_TEXT)
    assert _passes(CO17, _with_vat(_vat(category="E", rate=None, amount="0.00")))
    assert _passes(CO17, _with_vat(_vat(category="E", rate=None, amount="-0.50", basis=None)))  # base non lue


def test_br_co_17_missing_multiple_and_unreadable_operands():
    cases = ((dict(amount=None), None, "il est absent"),
             (dict(amount=None, rate=None), None, "il est absent"),
             (dict(amount=None, rate="0"), None, "il est absent"),
             (dict(amount=None, regime="GST"), None, "il est absent"),
             (dict(basis=None), "40.00", "la base imposable est absente"),
             (dict(amount=None, basis=None), None, "il est absent, de même que la base imposable"))
    for arguments, received, missing in cases:
        error = _one(CO17, _with_vat(_vat(line=78, **arguments)))
        assert error.message == "Le montant de TVA de la ventilation de TVA ne peut pas être vérifié : " + missing + "."
        assert (error.recommendation, error.received_value, error.expected_value) == (COMPLETE_BREAKDOWN, received, None)
        assert (error.line, error.xml_tag, error.bt) == (78, BREAKDOWN_PATH + "/ram:CalculatedAmount", "BT-117")
    assert _passes(CO17, _with_vat(_vat(basis=None, rate="0", amount="0.00")))      # la base n'est lue que par le calcul
    for arguments in (dict(amount=("40.00", "1.00")), dict(amount=("1.00", "40.00")), dict(basis=("200.00", "1.00")),
                      dict(basis=("1.00", "200.00")), dict(rate=("20", "10")), dict(regime=("VAT", "VAT")),
                      dict(regime=("GST", "VAT"))):
        invoice = _with_vat(_vat(**arguments))
        assert _scope(CO17, invoice) == MULTIPLE_VALUES and CHECKS[CO17](invoice) == [], arguments
    assert _scope(CO17, _with_vat(_vat(), _vat(category="E", basis=("1.00", "2.00")))) == MULTIPLE_VALUES
    for arguments in (dict(amount="abc"), dict(basis=""), dict(rate="vingt")):
        invoice = _with_vat(_vat(**arguments))
        assert _scope(CO17, invoice) == UNREADABLE and CHECKS[CO17](invoice) == [], arguments
    assert _scope(CO17, _with_vat()) == NOT_APPLICABLE and CHECKS[CO17](_with_vat()) == []


@pytest.mark.parametrize("category", ["L", "M", "O"])
def test_br_co_17_does_not_apply_to_a_breakdown_captured_by_an_earlier_rule(category):
    """Première règle du pattern : une ventilation du règlement de la transaction dont la catégorie vaut exactement
    « L », « M » ou « O » et dont le régime, mis en majuscules, vaut exactement « VAT » est le contexte d'une règle
    antérieure (lignes 191, 208, 278) — BR-CO-17 n'y est pas évaluée, quel que soit son montant."""
    wrong = dict(category=category, rate=None, amount="5.00")
    for regime in ("VAT", "vat", "Vat"):
        for path in (BREAKDOWN_PATH, BREAKDOWN_PATH + "[2]", None):
            invoice = _with_vat(_vat(regime=regime, path=path, **wrong))
            assert _scope(CO17, invoice) == NOT_APPLICABLE and CHECKS[CO17](invoice) == [], (regime, path)
    # Non captée : régime qui n'égale pas « VAT » au caractère près une fois en majuscules (BR-CO-17, elle, normalise
    # les espaces), régime absent ou porté deux fois, catégorie écrite autrement, règlement hors de la transaction.
    assert "aucun taux de TVA n'est indiqué" in _one(CO17, _with_vat(_vat(regime=" VAT ", **wrong))).message
    for regime in ("GST", "", None):
        assert "n'est pas rattachée au régime de la TVA" in _one(CO17, _with_vat(_vat(regime=regime, **wrong))).message
    assert _scope(CO17, _with_vat(_vat(regime=("VAT", "VAT"), **wrong))) == MULTIPLE_VALUES
    for other in (category.lower(), category + " ", "E", "AE", "S", "Z", "G", "K", None):
        arguments = dict(wrong, category=other)
        assert len(CHECKS[CO17](_with_vat(_vat(**arguments)))) == 1, other
    elsewhere = "/rsm:CrossIndustryInvoice/rsm:Autre/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"
    assert _one(CO17, _with_vat(_vat(path=elsewhere, **wrong))).xml_tag == elsewhere + "/ram:CalculatedAmount"
    # Une ventilation captée et une autre : seule la seconde est contrôlée, désignée par son rang dans le document.
    invoice = _with_vat(_vat(**wrong), _vat(amount="45.00"))
    (error,) = CHECKS[CO17](invoice)
    assert error.message.startswith("Le montant de TVA de la ventilation de TVA n° 2 (45.00) ne correspond pas ")
    assert _scope(CO17, invoice) == EVALUATED
    # BR-S-09 n'est pas concernée par cette capture : son contexte est le code de catégorie « S ».
    assert cii._CAPTURING_CATEGORIES == ("L", "M", "O")


# ---------------- Listes de codes : sémantique de l'assertion ----------------

def _coded(rule_id, value):
    """Une facture lue par le parser, dont le premier code visé par `rule_id` reçoit `value` (BR-CL-17 : la facture
    de référence ne porte ni remise ni charge — une fixture du lot 4 qui porte une remise est lue)."""
    if rule_id == CL17:
        invoice = parse_cii_invoice(str(SYN / "cii_r18_brco11_ecart.xml"))
    else:
        invoice = _reference()
    # Les textes et les montants du modèle sont immuables : l'élément est remplacé dans la liste que la règle lit.
    if rule_id == CL03:
        (position,) = [index for index, amount in enumerate(invoice.amounts) if amount.element == "ram:TaxTotalAmount"]
        invoice.amounts[position] = dataclasses.replace(invoice.amounts[position], currency_id=value)
        return invoice
    if rule_id in (CL17, CL18):
        element = "ram:CategoryTradeTax" if rule_id == CL17 else "ram:ApplicableTradeTax"
        codes = [tax for tax in invoice.trade_taxes if tax.element == element][0].category_codes
    else:
        codes = {CL01: invoice.all_document_type_codes, CL04: invoice.all_invoice_currency_codes,
                 CL14: invoice.country_ids, CL16: invoice.payment_means[0].type_codes}[rule_id]
    codes[0] = dataclasses.replace(codes[0], raw_text=value)
    return invoice


def _split(rule_id, good):
    """Un code de la liste de `rule_id` (le code `good` s'il a deux caractères au moins) coupé en deux par une
    espace : « E UR » pour « EUR »."""
    code = good if len(good) > 1 else next(code for code in cii.CODE_LISTS[CODE_LIST_FACTS[rule_id][0]] if len(code) > 1)
    return code[:1] + " " + code[1:]


def test_br_cl_04_checks_every_invoice_currency_code_of_the_model():
    """Revue du lot 5 — contexte relatif « ram:InvoiceCurrencyCode » : chaque code de devise du modèle est contrôlé,
    pas seulement le premier. (Le schéma D16B n'en admet qu'un par document : seul un modèle construit en porte
    deux ; la règle n'en suppose pas moins aucun rang.)"""
    invoice = _reference()
    (first,) = invoice.all_invoice_currency_codes
    invoice.all_invoice_currency_codes.append(dataclasses.replace(first, raw_text="EUX"))
    (error,) = CHECKS[CL04](invoice)
    assert error.rule_id == CL04 and error.received_value == "EUX" and "« EUX »" in error.message
    invoice.all_invoice_currency_codes[0] = dataclasses.replace(first, raw_text="EUY")
    assert [error.received_value for error in CHECKS[CL04](invoice)] == ["EUY", "EUX"]


@pytest.mark.parametrize("rule_id", LOT5_CODE_LIST_RULE_IDS)
def test_code_list_rule_semantics_spaces_case_and_membership(rule_id):
    """Sémantique de l'assertion : la valeur, espaces XML normalisés, ne contient aucune espace et figure dans la
    liste, au caractère près. Une valeur vide, une autre casse, une espace insécable, deux codes accolés ou un
    fragment de code violent la règle ; les espaces XML autour d'un code sont normalisés."""
    list_id, _count, _digest_value, name, good = CODE_LIST_FACTS[rule_id]
    check = CHECKS[rule_id]
    for value in (good, " " + good, good + "\n", "\t " + good + " \r\n"):
        invoice = _coded(rule_id, value)
        assert check(invoice) == [] and _scope(rule_id, invoice) == EVALUATED, repr(value)
    # Chaque valeur de la liste est admise.
    for value in cii.CODE_LISTS[list_id]:
        assert check(_coded(rule_id, value)) == [], value
    hors_liste = " ne figure pas dans la liste des " + name + " admis."
    replace = "Remplacez-le par un code de la liste des " + name + ", " + RELANCER_TEXT
    ecriture = " n'est pas écrit comme dans la liste des " + name + " : "
    rewrite = "Écrivez ce code exactement comme dans la liste des " + name + ", " + RELANCER_TEXT
    cases = [
        # (valeur, valeur citée, fin du message, recommandation)
        ("QQ9", "QQ9", hors_liste, replace),
        (good + " " + good, good + " " + good, hors_liste, replace),            # deux codes de la liste, accolés
        # Revue du lot 5 — un code de la liste coupé par une espace interne (un xsd:token l'admet) : la valeur contient
        # une espace, la règle est violée, même si le code se retrouve une fois l'espace retirée.
        (_split(rule_id, good), _split(rule_id, good), hors_liste, replace),
        (good[:-1] if len(good) > 1 else "X", good[:-1] if len(good) > 1 else "X", hors_liste, replace),  # fragment
        (good + " ", good, ecriture + "le code est accompagné d'une espace insécable ou d'un autre caractère "
                                           "d'espacement.", rewrite),
    ]
    if good.lower() != good:
        cases.append((good.lower(), good.lower(), ecriture + "les majuscules et les minuscules sont distinguées.", rewrite))
        cases.append((" " + good.lower(), good.lower(),
                      ecriture + "les majuscules et les minuscules sont distinguées et le code est accompagné d'une "
                                 "espace insécable ou d'un autre caractère d'espacement.", rewrite))
    for value, quoted, ending, recommendation in cases:
        (error,) = check(_coded(rule_id, value))
        assert (error.rule_id, error.code, error.received_value, error.expected_value) == (rule_id, "REJ_SEMAN", value, None)
        assert "« " + quoted + " »" in error.message and error.message.endswith(ending), repr(value)
        assert error.recommendation == recommendation
    for value in ("", " ", " \n\t "):
        (error,) = check(_coded(rule_id, value))
        assert error.message.endswith(" est vide, alors qu'un code de la liste des " + name + " est attendu.")
        assert error.recommendation == "Indiquez un code de la liste des " + name + ", " + RELANCER_TEXT
        assert error.received_value is None and "«" not in error.message          # aucune valeur lue n'est publiée
    # Fonctions internes : appartenance et écart d'écriture.
    codes = cii.CODE_LISTS[list_id]
    assert cii._in_code_list(good, codes) and cii._in_code_list(" " + good + " ", codes)
    assert not cii._in_code_list(None, codes) and not cii._in_code_list("", codes)
    assert not cii._in_code_list(good + " " + good, codes) and not cii._in_code_list(good + " ", codes)
    assert cii._writing_gap("QQ9", codes) is None and cii._writing_gap(good, codes) is None


def test_code_list_rules_are_not_applicable_without_their_context_node():
    empty = CiiInvoice()
    for rule_id in LOT5_CODE_LIST_RULE_IDS:
        assert _scope(rule_id, empty) == NOT_APPLICABLE and CHECKS[rule_id](empty) == [], rule_id
    reference = _reference()
    for rule_id in LOT5_CODE_LIST_RULE_IDS:
        assert _scope(rule_id, reference) == (NOT_APPLICABLE if rule_id == CL17 else EVALUATED), rule_id
    # BR-CL-03 ne vise qu'un total de TVA qui porte l'attribut de devise ; un attribut vide est un code vide.
    assert _scope(CL03, _coded(CL03, None)) == NOT_APPLICABLE and CHECKS[CL03](_coded(CL03, None)) == []
    (error,) = CHECKS[CL03](_coded(CL03, ""))
    assert error.message == ("Le code de devise indiqué pour le montant total de TVA (40.00) est vide, alors qu'un code "
                             "de la liste des codes de devise est attendu.")
    assert error.bt == "" and error.field_name == "Code de devise du montant de TVA"
    assert error.xml_tag == TOTALS_PATH + "/ram:TaxTotalAmount/@currencyID" and error.received_value is None
    # Un autre montant du bloc, même avec une devise hors liste, n'est pas visé ; le total de TVA d'une ligne l'est.
    invoice = _reference()
    invoice.amounts = [amount if amount.element == "ram:TaxTotalAmount" else dataclasses.replace(amount, currency_id="EUX")
                       for amount in invoice.amounts]
    assert len(invoice.amounts) > 5 and CHECKS[CL03](invoice) == []
    line_total = CiiAmount(element="ram:TaxTotalAmount", raw_text="1.00", value=Decimal("1.00"), currency_id="EUX",
                           parent_element=LINE_SUMMATION_ELEMENT)
    invoice = CiiInvoice(amounts=[line_total])
    (error,) = CHECKS[CL03](invoice)
    assert error.message == ("Le code de devise « EUX » indiqué pour le total de TVA de la ligne de facture (1.00) ne "
                             "figure pas dans la liste des codes de devise admis.")
    assert error.xml_tag == "//ram:TaxTotalAmount/@currencyID" and error.line is None      # sans emplacement connu


@pytest.mark.parametrize("path, holder, term", [
    (AGREEMENT_PATH + "/ram:SellerTradeParty/ram:PostalTradeAddress/ram:CountryID", "l'adresse du vendeur", "BT-40"),
    (AGREEMENT_PATH + "/ram:BuyerTradeParty/ram:PostalTradeAddress/ram:CountryID", "l'adresse de l'acheteur", "BT-55"),
    (AGREEMENT_PATH + "/ram:SellerTaxRepresentativeTradeParty/ram:PostalTradeAddress/ram:CountryID",
     "l'adresse du représentant fiscal du vendeur", "BT-69"),
    (TRANSACTION_PATH + "/ram:ApplicableHeaderTradeDelivery/ram:ShipToTradeParty/ram:PostalTradeAddress/ram:CountryID",
     "l'adresse de livraison", "BT-80"),
    # Tout autre code de pays est désigné par le nom de l'élément qui le porte, sans terme métier prêté.
    (SETTLEMENT_PATH + "/ram:PayeeTradeParty/ram:PostalTradeAddress/ram:CountryID",
     "l'adresse de l'élément « PayeeTradeParty »", ""),
    # Même nom d'élément, autre niveau (livraison d'une ligne) : ce n'est pas l'adresse de livraison de la facture.
    (TRANSACTION_PATH + "/ram:IncludedSupplyChainTradeLineItem[2]/ram:SpecifiedLineTradeDelivery/ram:ShipToTradeParty[1]"
     "/ram:PostalTradeAddress/ram:CountryID", "l'adresse de l'élément « ShipToTradeParty »", ""),
    (TRANSACTION_PATH + "/ram:ApplicableHeaderTradeDelivery/ram:UltimateShipToTradeParty/ram:PostalTradeAddress"
     "/ram:CountryID", "l'adresse de l'élément « UltimateShipToTradeParty »", ""),
    (SETTLEMENT_PATH + "/ram:ApplicableTradeTax/ram:ServiceSupplyTradeCountry/ram:CountryID",
     "l'élément « ServiceSupplyTradeCountry »", ""),
])
def test_br_cl_14_names_the_holder_of_each_country_code(path, holder, term):
    code = CiiText(element="ram:CountryID", raw_text="XX", parent_element="ram:" + path.split("/ram:")[-2].split("[")[0],
                   location=CiiLocation(path, 53))
    invoice = CiiInvoice(country_ids=[CiiText(element="ram:CountryID", raw_text="FR"), code])
    (error,) = _one_of(CL14, invoice)
    assert (error.bt, error.field_name, error.line, error.xml_tag) == (term, "Code de pays", 53, path)
    assert error.message == ("Le code de pays « XX » indiqué pour " + holder + " ne figure pas dans la liste des codes "
                             "de pays admis.")


def _one_of(rule_id, invoice):
    errors = CHECKS[rule_id](invoice)
    assert all(error.rule_id == rule_id and error.code == "REJ_SEMAN" for error in errors)
    return errors


def test_code_list_rules_report_one_violation_per_faulty_node_with_its_holder_and_term():
    # BR-CL-14 : un code de pays sans emplacement connu est désigné par son élément parent.
    lone = CiiInvoice(country_ids=[CiiText(element="ram:CountryID", raw_text="XX", parent_element="ram:PostalTradeAddress")])
    (error,) = CHECKS[CL14](lone)
    assert "indiqué pour l'élément « PostalTradeAddress »" in error.message and error.bt == ""
    assert error.xml_tag == "//ram:CountryID" and error.line is None
    # BR-CL-16 : un moyen de paiement, ou plusieurs (désignés par leur rang).
    invoice = _coded(CL16, "99")
    (error,) = CHECKS[CL16](invoice)
    assert error.message == ("Le code « 99 » du moyen de paiement ne figure pas dans la liste des codes de moyen de "
                             "paiement admis.")
    assert (error.bt, error.field_name) == ("BT-81", "Code du moyen de paiement")
    invoice.payment_means = invoice.payment_means + [copy.deepcopy(invoice.payment_means[0])]
    assert [e.message.split(" ne figure")[0] for e in CHECKS[CL16](invoice)] == [
        "Le code « 99 » du moyen de paiement n° 1", "Le code « 99 » du moyen de paiement n° 2"]
    # BR-CL-17 : remise (BT-95) ou charge (BT-102) de niveau document ; remise ou charge d'une ligne : aucun terme.
    invoice = parse_cii_invoice(str(SYN / "cii_r18_dt037_remises_et_autres_elements.xml"))
    for tax in invoice.trade_taxes:
        tax.category_codes[:] = [dataclasses.replace(code, raw_text="X") for code in tax.category_codes]
    errors = CHECKS[CL17](invoice)
    assert [(e.bt, e.message.split(" indiqué pour ")[1].split(" ne figure")[0]) for e in errors] == [
        ("", "la remise ou charge n° 1 de la ligne de facture n° 1"),
        ("BT-95", "la remise ou charge n° 1 appliquée à l'ensemble de la facture")]
    assert all(e.field_name == "Code de catégorie de TVA" and e.received_value == "X" for e in errors)
    charges = parse_cii_invoice(str(SYN / "cii_r18_brco12_ecart.xml"))
    for tax in charges.trade_taxes:
        tax.category_codes[:] = [dataclasses.replace(code, raw_text="X") for code in tax.category_codes]
    assert {e.bt for e in CHECKS[CL17](charges)} == {"BT-102"}
    # BR-CL-18 : TVA d'une ligne (BT-151), ventilation de la facture (BT-118) ; BR-CL-17 et BR-CL-18 ne se
    # recouvrent pas — chacune ne lit que les éléments de taxe de son nom.
    errors = CHECKS[CL18](invoice)
    assert {e.bt for e in errors} == {"BT-151", "BT-118"}
    assert len(errors) + len(CHECKS[CL17](invoice)) == sum(
        len(tax.category_codes) for tax in invoice.trade_taxes
        if tax.element in ("ram:ApplicableTradeTax", "ram:CategoryTradeTax"))
    assert not {e.xml_tag for e in errors} & {e.xml_tag for e in CHECKS[CL17](invoice)}
    # Un élément de taxe d'un autre nom n'est visé par aucune des deux règles.
    other = CiiInvoice(trade_taxes=[CiiTradeTax(element="ram:SubtotalCalculatedTradeTax",
                                                category_codes=_texts("ram:CategoryCode", "X"))])
    assert CHECKS[CL17](other) == [] == CHECKS[CL18](other)
    assert _scope(CL17, other) == NOT_APPLICABLE == _scope(CL18, other)


def test_parser_collects_every_document_type_code_and_every_invoice_currency_code(tmp_path):
    """Ajouts du parser (lot 5) : les contextes de BR-CL-01 et de BR-CL-04 sont relatifs — tout code de type d'un
    rsm:ExchangedDocument, tout ram:InvoiceCurrencyCode, où qu'ils soient. Le schéma n'en admet qu'un de chaque :
    le cas est rejoué par un document que le parser lit directement."""
    reference = _reference()
    assert [code.raw_text for code in reference.all_document_type_codes] == [code.raw_text for code in reference.type_codes]
    assert [code.raw_text for code in reference.all_invoice_currency_codes] == ["EUR"]
    assert len(reference.all_document_type_codes) == 1 and reference.payment_means[0].type_codes     # autre parent
    assert reference.all_document_type_codes[0].location.path == "/rsm:CrossIndustryInvoice/rsm:ExchangedDocument/ram:TypeCode"
    tree = etree.parse(str(REFERENCE))
    root = tree.getroot()
    (document,) = root.findall("{%s}ExchangedDocument" % NS_RSM)
    second = copy.deepcopy(document)
    second.find("{%s}TypeCode" % NS_RAM).text = "999"
    (delivery,) = root.iter("{%s}ApplicableHeaderTradeDelivery" % NS_RAM)
    delivery.append(second)                                                    # un second document, placé ailleurs
    currency = etree.SubElement(delivery, "{%s}InvoiceCurrencyCode" % NS_RAM)
    currency.text = "QQQ"
    path = tmp_path / "codes_ailleurs.xml"
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    invoice = parse_cii_invoice(str(path))
    assert [code.raw_text for code in invoice.all_document_type_codes] == ["380", "999"]
    assert [code.raw_text for code in invoice.all_invoice_currency_codes] == ["QQQ", "EUR"]   # ordre du document
    assert [code.raw_text for code in invoice.invoice_currency_codes] == ["EUR"]            # chemin absolu : inchangé
    assert [(e.received_value, e.line is not None) for e in CHECKS[CL01](invoice)] == [("999", True)]
    assert [e.received_value for e in CHECKS[CL04](invoice)] == ["QQQ"]


# ============================================================
# Lot 6 — parties de la facture (BR-06 à BR-11), données des ventilations de TVA (BR-45 à BR-48)
# ============================================================
# Le vrai pipeline est exercé par la table des fixtures (plus haut) et par tests/test_cii_invoice_messages.py.
# Ci-dessous : la composition et ses compteurs, les faits du schéma, puis chaque règle sur le modèle — absence,
# valeur vide, limites, occurrences multiples (que le schéma n'admet pas), première règle du pattern.

from models.cii_invoice import CiiParty, CiiPostalAddress  # noqa: E402

SELLER_PATH = AGREEMENT_PATH + "/ram:SellerTradeParty"
BUYER_PATH = AGREEMENT_PATH + "/ram:BuyerTradeParty"
# règle -> (attribut du modèle, chemin de la partie, terme métier, titre de la carte) — écrit à la main.
PARTY_RULES = {
    BR06: ("seller_parties", SELLER_PATH, "BT-27", "Nom du vendeur"),
    BR07: ("buyer_parties", BUYER_PATH, "BT-44", "Nom de l'acheteur"),
    BR08: ("seller_parties", SELLER_PATH, "BG-5", "Adresse postale du vendeur"),
    BR09: ("seller_parties", SELLER_PATH, "BT-40", "Code pays du vendeur"),
    BR10: ("buyer_parties", BUYER_PATH, "BG-8", "Adresse postale de l'acheteur"),
    BR11: ("buyer_parties", BUYER_PATH, "BT-55", "Code pays de l'acheteur"),
}
NAME_RULES, ADDRESS_RULES, COUNTRY_RULES = (BR06, BR07), (BR08, BR10), (BR09, BR11)
BREAKDOWN_RULES = (BR45, BR46, BR47, BR48)


def _party(path, names=None, addresses=None, line=None):
    """Une partie du modèle : `names` (None : aucun nom ; une chaîne : un nom ; un tuple : plusieurs) ; `addresses` :
    liste de listes de codes de pays (chaque liste : une adresse), None : aucune adresse."""
    return CiiParty(
        element="ram:" + path.rsplit(":", 1)[-1], names=_texts("ram:Name", names, path + "/ram:Name"),
        postal_addresses=[CiiPostalAddress(country_ids=_texts("ram:CountryID", tuple(codes),
                                                               path + "/ram:PostalTradeAddress/ram:CountryID"),
                                           location=CiiLocation(path + "/ram:PostalTradeAddress"))
                          for codes in (addresses or [])],
        location=CiiLocation(path, line))


def _with_party(rule_id, *parties):
    invoice = _reference()
    setattr(invoice, PARTY_RULES[rule_id][0], list(parties))
    return invoice


def test_lot_6_rules_follow_lot_5_with_their_closed_list_counters():
    """Compteurs cumulés du profil après le lot 6 : 55 règles exécutées (7 + 18 gardes + 10 + 10 + 10), 3
    interceptées, 14 couvertures métier, 3 compléments syntaxiques, 18 gardes, 7 règles de listes de codes,
    55 fonctions."""
    # R18, lot 7 — attendus actualisés (avant : tranches « [45:] », les règles du lot 6 fermaient la composition ; 55
    # identifiants, 55 fonctions, 14 couvertures métier, 30 règles à identifiant de référentiel) : « [45:55] », dix règles
    # les suivent ; 65 identifiants, 65 fonctions, 16 couvertures métier, 40 règles à identifiant de référentiel.
    assert cii.IMPLEMENTATION_IDS[45:55] == tuple("EN16931-CII." + rule for rule in LOT6_RULE_IDS)
    # R18, lot 8 — attendu actualisé (avant : 65 identifiants) : 74, les neuf règles du lot 8 comprises.
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS and len(cii.IMPLEMENTATION_IDS) == 74
    assert [(rule, coverage) for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[45:55]] == [
        (BR06, "COV-CII-05"), (BR07, "COV-CII-06"), (BR08, "COV-CII-05"), (BR09, "COV-CII-05"),
        (BR10, "COV-CII-06"), (BR11, "COV-CII-06"),
        (BR45, "COV-CII-15"), (BR46, "COV-CII-15"), (BR47, "COV-CII-15"), (BR48, "COV-CII-15")]
    for implementation_id, rule_id, _coverage, function in cii.IMPLEMENTATIONS[45:55]:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_" + rule_id.lower().replace("-", "_")
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 8 — attendu actualisé (avant : 65 fonctions distinctes) : 74.
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74
    coverages = sorted({c for c in identifiers if c and c.startswith("COV-CII-")})
    # R18, lot 8 — attendu actualisé (avant : 16 couvertures métier) : 19.
    assert len(coverages) == 19 and {"COV-CII-05", "COV-CII-06", "COV-CII-15"} <= set(coverages)
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == ["SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    assert identifiers.count(None) == 18 + 7 and len(cii.GUARD_RULE_IDS) == 18 and len(cii.CODE_LIST_RULE_IDS) == 7
    # R18, lot 8 — attendu actualisé (avant : 40 règles à identifiant de référentiel) : 49, avec les neuf du lot 8.
    assert len(identifiers) - identifiers.count(None) == 49 and len(cii.INTERCEPTED_UPSTREAM) == 3
    # Plusieurs règles d'une même couverture ne comptent qu'une fois : trois couvertures pour dix règles.
    assert len({coverage for _i, rule, coverage, _f in cii.IMPLEMENTATIONS if rule in LOT6_RULE_IDS}) == 3
    # Aucune des dix règles n'est interceptée ; chacune a ses lignes citées dans sa documentation.
    assert not set(INTERCEPTED) & set(LOT6_RULE_IDS)
    for rule_id in LOT6_RULE_IDS:
        line, context_line, _context, _test = OFFICIAL_ASSERTIONS[rule_id]
        assert f"{rule_id} (ligne {line}), contexte ligne {context_line}" in CHECKS[rule_id].__doc__
    # Ordre du lot : les six règles des parties (ordre du fichier source), puis les quatre des ventilations.
    assert [OFFICIAL_ASSERTIONS[rule][0] for rule in LOT6_RULE_IDS] == [87, 88, 89, 90, 91, 92, 334, 335, 336, 337]


def test_schema_leaves_every_lot_6_rule_violable_and_admits_one_occurrence_of_each_operand():
    """Faits du schéma D16B (copie du dépôt) : les parties, leur nom, leur adresse et le code de pays sont
    facultatifs (chaque règle reste violable : aucune n'est interceptée) et n'admettent qu'une occurrence ; une
    ventilation porte plusieurs montants et plusieurs bases, mais un régime, une catégorie et un taux au plus.
    Le règlement de l'en-tête n'existe que dans la transaction, enfant unique de la racine."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}

    def declared(type_name):
        return {e.get("name"): (e.get("type"), e.get("minOccurs", "1"), e.get("maxOccurs", "1"))
                for e in types[type_name].iter(xs + "element")}

    transaction = declared("SupplyChainTradeTransactionType")
    assert transaction["ApplicableHeaderTradeAgreement"] == ("ram:HeaderTradeAgreementType", "1", "1")
    assert transaction["ApplicableHeaderTradeSettlement"] == ("ram:HeaderTradeSettlementType", "1", "1")
    agreement = declared("HeaderTradeAgreementType")
    assert agreement["SellerTradeParty"] == agreement["BuyerTradeParty"] == ("ram:TradePartyType", "0", "1")
    party = declared("TradePartyType")
    assert party["Name"] == ("udt:TextType", "0", "1")
    assert party["PostalTradeAddress"] == ("ram:TradeAddressType", "0", "1")
    assert declared("TradeAddressType")["CountryID"] == ("qdt:CountryIDType", "0", "1")
    tax = declared("TradeTaxType")
    assert tax["BasisAmount"] == tax["CalculatedAmount"] == ("udt:AmountType", "0", "unbounded")
    assert tax["TypeCode"] == ("qdt:TaxTypeCodeType", "0", "1")
    assert tax["CategoryCode"] == ("qdt:TaxCategoryCodeType", "0", "1")
    assert tax["RateApplicablePercent"] == ("udt:PercentType", "0", "1")
    # Un nom est un xsd:string, un code de pays un xsd:token sans énumération : tous deux peuvent être vides.
    udt = {node.get("name"): node for node in etree.parse(str(XSD_UDT)).getroot().findall(xs + "complexType")}
    assert udt["TextType"].find(xs + "simpleContent/" + xs + "extension").get("base") == "xsd:string"
    qdt = etree.parse(str(XSD_QDT)).getroot()
    simple = {node.get("name"): node for node in qdt.findall(xs + "simpleType")}
    restriction = simple["CountryIDContentType"].find(xs + "restriction")
    assert restriction.get("base") == "xsd:token" and len(restriction) == 0
    # Le règlement de l'en-tête et la transaction ne sont déclarés qu'une fois chacun : le contexte
    # « //ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax » désigne, dans un document de structure
    # correcte, les ventilations du règlement de la transaction (celles que captent les règles des lignes 191,
    # 208 et 278).
    schema_text = XSD_RAM.read_text(encoding="utf-8")
    assert schema_text.count('name="ApplicableHeaderTradeSettlement"') == 1
    root_schema = (XSD_RAM.parent / "CrossIndustryInvoice_100pD16B.xsd").read_text(encoding="utf-8")
    assert root_schema.count('name="SupplyChainTradeTransaction"') == 1 and 'minOccurs="0"' not in (
        root_schema.split('name="SupplyChainTradeTransaction"')[1].split("/>")[0])


# ---------------- BR-06, BR-07 : nom du vendeur, nom de l'acheteur ----------------

@pytest.mark.parametrize("rule_id", NAME_RULES)
def test_party_name_rules_absent_blank_limit_and_multiple(rule_id):
    _attribute, path, term, title = PARTY_RULES[rule_id]
    # Partie absente, nom absent : normalize-space(()) vaut '' — violation, à l'emplacement où ajouter le nom.
    for invoice in (_with_party(rule_id), _with_party(rule_id, _party(path, None, [["FR"]], line=47))):
        error = _one(rule_id, invoice)
        assert (error.bt, error.field_name, error.xml_tag) == (term, title, path + "/ram:Name")
        assert error.received_value is None and error.expected_value is None
    assert _one(rule_id, _with_party(rule_id, _party(path, None, line=47))).line == 47          # ligne de la partie
    # Vide, espaces XML, commentaire seul (valeur '') : violation. Espace insécable, autre espacement, valeur : satisfaite.
    for value, violated in (("", True), (" ", True), ("\t\r\n ", True), (" ", False), (" ", False),
                            ("\u000b", False), (" x ", False), ("0", False)):
        assert bool(CHECKS[rule_id](_with_party(rule_id, _party(path, value)))) is violated, repr(value)
    # Plusieurs noms, ou plusieurs parties nommées (que le schéma n'admet pas) : erreur de type XPath — non
    # évaluable, aucune violation, dans un ordre comme dans l'autre, même si l'un est vide.
    for values in (("A", "B"), ("B", "A"), ("", "A"), ("A", "")):
        for invoice in (_with_party(rule_id, _party(path, values)),
                        _with_party(rule_id, _party(path, values[0]), _party(path, values[1]))):
            assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == MULTIPLE_VALUES
    # Deux parties dont une seule porte un nom : un nœud — évaluée, satisfaite ou non selon ce nom.
    assert _passes(rule_id, _with_party(rule_id, _party(path, None), _party(path, "Nom")))
    assert _one(rule_id, _with_party(rule_id, _party(path, None), _party(path, " ")))


def test_party_name_violation_points_at_the_name_its_party_or_the_agreement():
    invoice = _with_party(BR06, _party(SELLER_PATH, "", line=47))
    invoice.seller_parties[0].names[0] = _text("ram:Name", "", SELLER_PATH + "/ram:Name", 48)
    error = _one(BR06, invoice)
    assert (error.xml_tag, error.line) == (SELLER_PATH + "/ram:Name", 48)                    # le nom vide lui-même
    invoice = _with_party(BR06)
    assert invoice.header_agreement_locations == [CiiLocation(AGREEMENT_PATH, 46)]
    assert (_one(BR06, invoice).xml_tag, _one(BR06, invoice).line) == (SELLER_PATH + "/ram:Name", 46)   # l'accord
    invoice.header_agreement_locations = []
    assert _one(BR06, invoice).line == invoice.root_location.line                             # la racine


# ---------------- BR-08, BR-10 : adresse postale (test d'existence) ----------------

@pytest.mark.parametrize("rule_id", ADDRESS_RULES)
def test_party_address_rules_only_test_that_an_address_exists(rule_id):
    _attribute, path, term, title = PARTY_RULES[rule_id]
    for invoice in (_with_party(rule_id), _with_party(rule_id, _party(path, "Nom", None, line=47))):
        error = _one(rule_id, invoice)
        assert (error.bt, error.field_name, error.xml_tag) == (term, title, path + "/ram:PostalTradeAddress")
    assert _one(rule_id, _with_party(rule_id, _party(path, "Nom", None, line=47))).line == 47
    # Une adresse présente, même vide (sans code de pays), satisfait la règle ; plusieurs adresses aussi (aucune
    # erreur de type : la règle est toujours évaluée).
    for addresses in ([[]], [["FR"]], [[], []], [["FR"], ["BE"]]):
        assert _passes(rule_id, _with_party(rule_id, _party(path, "Nom", addresses)))
    assert _passes(rule_id, _with_party(rule_id, _party(path, None, None), _party(path, None, [[]])))
    assert _scope(rule_id, _with_party(rule_id)) == EVALUATED                                 # contexte : la racine


# ---------------- BR-09, BR-11 : code de pays de l'adresse ----------------

@pytest.mark.parametrize("rule_id", COUNTRY_RULES)
def test_party_country_rules_absent_blank_limit_and_multiple(rule_id):
    _attribute, path, term, title = PARTY_RULES[rule_id]
    country = path + "/ram:PostalTradeAddress/ram:CountryID"
    # Partie absente, adresse absente, adresse sans code : violation, à l'emplacement où ajouter le code.
    for invoice in (_with_party(rule_id), _with_party(rule_id, _party(path, "Nom", None)),
                    _with_party(rule_id, _party(path, "Nom", [[]]))):
        error = _one(rule_id, invoice)
        assert (error.bt, error.field_name, error.xml_tag) == (term, title, country)
    for value, violated in (("", True), (" ", True), ("\t\r\n ", True), (" ", False), ("XX", False),
                            (" FR ", False), ("fr", False)):
        assert bool(CHECKS[rule_id](_with_party(rule_id, _party(path, "Nom", [[value]])))) is violated, repr(value)
    # Plusieurs codes (une adresse ou deux, que le schéma n'admet pas) : non évaluable, dans un ordre comme dans l'autre.
    for addresses in ([["FR", "BE"]], [["BE", "FR"]], [["FR"], [""]], [[""], ["FR"]]):
        invoice = _with_party(rule_id, _party(path, "Nom", [list(codes) for codes in addresses]))
        assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == MULTIPLE_VALUES


def test_party_rules_read_only_the_seller_and_buyer_of_the_agreement():
    """Le chemin de chaque assertion désigne le vendeur ou l'acheteur de l'accord commercial de niveau document :
    l'adresse ou le nom d'une autre partie (représentant fiscal du vendeur) ne compte pas, et le vendeur ne
    remplace pas l'acheteur."""
    invoice = _reference()
    representative = _party(AGREEMENT_PATH + "/ram:SellerTaxRepresentativeTradeParty", "Représentant", [["FR"]])
    invoice.seller_parties = [_party(SELLER_PATH, None, None)]
    invoice.seller_tax_representative_parties = [representative]
    assert [error.rule_id for rule in (BR06, BR08, BR09) for error in CHECKS[rule](invoice)] == [BR06, BR08, BR09]
    assert all(_passes(rule, invoice) for rule in (BR07, BR10, BR11))
    invoice.buyer_parties = []
    assert [error.rule_id for rule in (BR07, BR10, BR11) for error in CHECKS[rule](invoice)] == [BR07, BR10, BR11]


def test_parser_reads_the_location_of_each_header_trade_agreement(tmp_path):
    """Ajout du parser (lot 6) : l'emplacement de chaque accord commercial de niveau document (chemin des parties
    lues par BR-06 à BR-11). Les parties restent lues comme avant (même chemin, mêmes données)."""
    reference = _reference()
    assert reference.header_agreement_locations == [CiiLocation(AGREEMENT_PATH, 46)]
    assert [(p.element, [n.raw_text for n in p.names]) for p in reference.seller_parties + reference.buyer_parties] == [
        ("ram:SellerTradeParty", ["Vendeur Exemple SARL"]), ("ram:BuyerTradeParty", ["Acheteur Exemple SAS"])]
    assert [[c.raw_text for a in p.postal_addresses for c in a.country_ids]
            for p in reference.seller_parties + reference.buyer_parties] == [["FR"], ["FR"]]
    invoice = parse_cii_invoice(str(SYN / "cii_r18_br06_08_09_vendeur_absent.xml"))
    assert invoice.seller_parties == [] and len(invoice.header_agreement_locations) == 1
    assert invoice.header_agreement_locations[0].path == AGREEMENT_PATH


# ---------------- BR-45 à BR-48 : données de chaque ventilation ----------------

def _breakdowns(*taxes):
    return _with_vat(*taxes)


def test_br_45_and_br_46_only_test_that_an_amount_exists():
    for rule_id, field in ((BR45, "basis"), (BR46, "amount")):
        error = _one(rule_id, _breakdowns(_vat(**{field: None})))
        element = "ram:BasisAmount" if rule_id == BR45 else "ram:CalculatedAmount"
        assert error.xml_tag == BREAKDOWN_PATH + "/" + element
        # Plusieurs montants : la séquence n'est pas vide — satisfaite, et évaluée (aucune erreur de type).
        assert _passes(rule_id, _breakdowns(_vat(**{field: ("200.00", "10.00")})))
        # Un montant nul ou négatif est présent.
        assert _passes(rule_id, _breakdowns(_vat(**{field: "0.00"})))
        assert _passes(rule_id, _breakdowns(_vat(**{field: "-1.00"})))
        # Le régime n'importe pas ici.
        assert _one(rule_id, _breakdowns(_vat(regime="GST", **{field: None})))
        assert _passes(rule_id, _breakdowns(_vat(regime=("VAT", "VAT"))))


@pytest.mark.parametrize("regime, retained", [
    ("VAT", True), ("vat", True), ("Vat", True), (" VAT", False), ("VAT ", False), ("V AT", False), ("", False),
    (None, False), ("GST", False),
])
def test_br_47_and_br_48_retain_a_breakdown_whose_upper_cased_regime_is_exactly_vat(regime, retained):
    """upper-case(ram:TypeCode) = 'VAT', sans normalize-space : « vat » est retenu, « VAT » accompagné d'une
    espace ne l'est pas ; sans régime, upper-case(()) vaut '' — la ventilation n'est pas retenue."""
    complete = _breakdowns(_vat(regime=regime))
    assert _passes(BR47, complete) is retained and _passes(BR48, complete) is retained
    if not retained:
        for rule_id in (BR47, BR48):
            error = _one(rule_id, complete)
            assert error.message.endswith("n'est pas rattachée au régime de la TVA."
                                          if rule_id == BR47 else "son taux ne peut pas être pris en compte.")
            assert error.received_value == (regime or None)                                # tel qu'il est écrit
    # BR-45 et BR-46 ne lisent pas le régime.
    assert _passes(BR45, complete) and _passes(BR46, complete)


def test_br_47_category_presence_and_br_48_rate_or_category_o():
    # BR-47 : une catégorie présente, même vide, satisfait la règle ; absente : violée.
    assert _passes(BR47, _breakdowns(_vat(category="")))
    assert _one(BR47, _breakdowns(_vat(category=None))).xml_tag == BREAKDOWN_PATH + "/ram:CategoryCode"
    # BR-48 : un taux présent (même nul) satisfait la règle ; absent : violée, sauf catégorie « O ».
    assert _passes(BR48, _breakdowns(_vat(rate="0")))
    for category in ("S", "Z", "E", "o", "O ", " O", "", None):
        error = _one(BR48, _breakdowns(_vat(category=category, rate=None)))
        assert error.xml_tag == BREAKDOWN_PATH + "/ram:RateApplicablePercent", repr(category)
    # Seconde branche, à la lettre : une ventilation de catégorie « O » au régime « VAT » du règlement de la
    # transaction est captée par la règle de la ligne 278 (BR-48 sans objet) ; elle n'est atteinte que par une
    # ventilation placée hors de la transaction (que le schéma n'admet pas) — la catégorie « O » la dispense
    # alors du taux, de même qu'un code parmi plusieurs (comparaison générale).
    captured = _breakdowns(_vat(category="O", rate=None))
    assert CHECKS[BR48](captured) == [] and _scope(BR48, captured) == NOT_APPLICABLE
    elsewhere = "/rsm:CrossIndustryInvoice/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"
    assert _passes(BR48, _breakdowns(_vat(category="O", rate=None, path=elsewhere)))
    assert _passes(BR48, _breakdowns(_vat(category=("S", "O"), rate=None, path=elsewhere)))
    assert _one(BR48, _breakdowns(_vat(category="O ", rate=None, path=elsewhere)))
    assert _one(BR48, _breakdowns(_vat(category="O", rate=None, regime="GST", path=elsewhere)))


def test_br_47_and_br_48_are_not_evaluable_when_a_breakdown_has_several_regimes():
    """Plusieurs régimes (que le schéma n'admet pas) : upper-case n'admet qu'une valeur — erreur de type, NON
    ÉVALUABLE, dans un ordre comme dans l'autre ; BR-45 et BR-46, qui ne lisent pas le régime, restent évaluées."""
    for regimes in (("VAT", "GST"), ("GST", "VAT"), ("VAT", "VAT")):
        invoice = _breakdowns(_vat(regime=regimes, category=None, rate=None))
        for rule_id in (BR47, BR48):
            assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == MULTIPLE_VALUES
        assert _passes(BR45, invoice) and _passes(BR46, invoice)
    # Une seule ventilation à plusieurs régimes suffit : la règle entière est non évaluable.
    invoice = _breakdowns(_vat(category=None), _vat(regime=("VAT", "GST")))
    assert CHECKS[BR47](invoice) == [] and _scope(BR47, invoice) == MULTIPLE_VALUES


@pytest.mark.parametrize("category, regime", [("L", "VAT"), ("M", "VAT"), ("O", "VAT"), ("O", "vat"), ("L", "Vat")])
def test_lot_6_breakdown_rules_do_not_apply_to_a_breakdown_captured_by_an_earlier_rule(category, regime):
    """Même mécanique que BR-CO-17 (lot 5, `_br_co_17_nodes`) : une ventilation de catégorie « L », « M » ou « O »
    dont le régime, mis en majuscules, vaut « VAT » est le contexte d'une règle placée avant la ligne 333 —
    BR-45 à BR-48 ne s'y appliquent pas, même si elle n'a ni base, ni montant, ni taux."""
    empty = _vat(category=category, regime=regime, basis=None, amount=None, rate=None)
    invoice = _breakdowns(empty)
    for rule_id in BREAKDOWN_RULES:
        assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == NOT_APPLICABLE
    assert cii._br_co_17_nodes(invoice) == [] and cii._scope_br_co_17(invoice) == NOT_APPLICABLE
    # Avec une seconde ventilation, non captée : les règles sont évaluées sur elle seule, désignée par son rang.
    invoice = _breakdowns(empty, _vat(basis=None, amount=None, category=None, rate=None))
    designations = [error.message for rule_id in BREAKDOWN_RULES for error in CHECKS[rule_id](invoice)]
    assert len(designations) == 4 and all("ventilation de TVA n° 2" in text for text in designations)
    # Autre régime, catégorie écrite autrement : non captée.
    for other in (dict(regime="GST"), dict(regime=" VAT"), dict(category=category.lower()), dict(category=category + " ")):
        invoice = _breakdowns(_vat(**{**dict(category=category, regime=regime, rate=None), **other}))
        assert _scope(BR45, invoice) == EVALUATED, other


def test_breakdown_designation_cites_the_rank_category_and_rate_as_written():
    one = _breakdowns(_vat(basis=None))
    assert _one(BR45, one).message == "La base imposable est absente de la ventilation de TVA (catégorie « S », taux de 20 %)."
    two = _breakdowns(_vat(), _vat(basis=None, category="Z", rate="0.00"))
    assert _one(BR45, two).message == (
        "La base imposable est absente de la ventilation de TVA n° 2 (catégorie « Z », taux de 0.00 %).")
    # Catégorie absente ou vide, taux absent : ils ne sont pas cités.
    assert _one(BR47, _breakdowns(_vat(category=None))).message == (
        "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA (taux de 20 %).")
    assert _one(BR48, _breakdowns(_vat(category=" ", rate=None))).message == (
        "Le taux de TVA est absent de la ventilation de TVA.")
    # Plusieurs catégories (que le schéma n'admet pas) : aucune n'est choisie pour la désignation.
    assert _one(BR46, _breakdowns(_vat(amount=None, category=("S", "Z")))).message == (
        "Le montant de TVA est absent de la ventilation de TVA (taux de 20 %).")
    # Emplacement : la donnée si elle figure une fois, sinon la ventilation (sa ligne).
    error = _one(BR47, _breakdowns(_vat(category=None, line=78)))
    assert (error.xml_tag, error.line) == (BREAKDOWN_PATH + "/ram:CategoryCode", 78)


def test_lot_6_rules_on_the_reference_and_on_a_breakdown_free_invoice():
    reference = _reference()
    for rule_id in LOT6_RULE_IDS:
        assert _passes(rule_id, reference)
    without = _breakdowns()
    assert without.header_trade_taxes == []
    for rule_id in BREAKDOWN_RULES:
        assert CHECKS[rule_id](without) == [] and _scope(rule_id, without) == NOT_APPLICABLE


# ============================================================
# Lot 7 — lignes de la facture (BR-16, BR-21 à BR-26), ventilation de TVA (BR-CO-18), TVA au taux normal
# (BR-S-01, BR-S-02)
# ============================================================
# Le vrai pipeline est exercé par la table des fixtures (plus haut) et par tests/test_cii_invoice_messages.py.
# Ci-dessous : la composition et ses compteurs, les faits du schéma, puis chaque règle sur le modèle — absence,
# valeur vide, limites, occurrences multiples, première règle du pattern, choix de restitution.

from models.cii_invoice import CiiAllowanceCharge, CiiNumeric, CiiTaxRegistration, CiiTradePrice  # noqa: E402

LINE_PATH = TRANSACTION_PATH + "/ram:IncludedSupplyChainTradeLineItem"
LINE_RULES_7 = (BR21, BR22, BR23, BR24, BR25, BR26)
TEXT_LINE_RULES = {BR21: ("line_ids", "ram:AssociatedDocumentLineDocument/ram:LineID", "BT-126", "Identifiant de ligne"),
                   BR25: ("product_names", "ram:SpecifiedTradeProduct/ram:Name", "BT-153", "Nom de l'article")}
# règle -> (chemin relatif de la donnée, terme métier, titre de la carte) — écrit à la main.
PRESENCE_LINE_RULES = {
    BR22: ("ram:SpecifiedLineTradeDelivery/ram:BilledQuantity", "BT-129", "Quantité facturée"),
    BR23: ("ram:SpecifiedLineTradeDelivery/ram:BilledQuantity/@unitCode", "BT-130",
           "Unité de mesure de la quantité facturée"),
    BR24: ("ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
           "BT-131", "Montant net de ligne"),
    BR26: ("ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount", "BT-146",
           "Prix net unitaire de l'article"),
}


def _line_tax(path, category="S", regime="VAT"):
    """Indication de TVA d'une ligne du modèle (None retire l'élément ; un tuple en porte plusieurs)."""
    return CiiTradeTax(element="ram:ApplicableTradeTax", parent_element="ram:SpecifiedLineTradeSettlement",
                       type_codes=_texts("ram:TypeCode", regime), category_codes=_texts("ram:CategoryCode", category),
                       location=CiiLocation(path + "/ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax"))


def _line(position=1, count=1, ids="1", names="Article", quantities=(("2", "C62"),), nets=("200.00",),
          prices=("100.00",), taxes=(("S", "VAT"),), path=None, line=None):
    """Ligne de facture du modèle. None retire la donnée ; `quantities` : (texte, unité ou None) par quantité ;
    `prices` : montants du prix net (() : prix net sans montant, que le schéma n'admet pas) ; `taxes` :
    (catégorie, régime) par indication de TVA."""
    path = path or LINE_PATH + (f"[{position}]" if count > 1 else "")
    return CiiLineItem(
        position=position,
        line_ids=_texts("ram:LineID", ids, path + "/ram:AssociatedDocumentLineDocument/ram:LineID", line),
        product_names=_texts("ram:Name", names, path + "/ram:SpecifiedTradeProduct/ram:Name", line),
        billed_quantities=[CiiNumeric(element="ram:BilledQuantity", raw_text=text, value=_dec(text), unit_code=unit)
                           for text, unit in (quantities or ())],
        monetary_summations=[] if nets is None else [
            CiiMonetarySummation(element=LINE_SUMMATION_ELEMENT, amounts=[_m("LineTotalAmount", net) for net in nets])],
        net_prices=[] if prices is None else [
            CiiTradePrice(element="ram:NetPriceProductTradePrice", charge_amounts=[_m("ChargeAmount", p) for p in prices])],
        trade_taxes=[_line_tax(path, category, regime) for category, regime in (taxes or ())],
        location=CiiLocation(path, line))


def _with_lines(*lines, invoice=None):
    """Facture de référence (ou `invoice`) dont les lignes sont `lines` ; les éléments de taxe du document suivent."""
    invoice = invoice or _reference()
    invoice.line_items = list(lines)
    invoice.trade_taxes = ([tax for tax in invoice.trade_taxes if tax.parent_element != "ram:SpecifiedLineTradeSettlement"]
                           + [tax for item in lines for tax in item.trade_taxes])
    return invoice


def test_lot_7_rules_follow_lot_6_with_their_closed_list_counters():
    """Compteurs cumulés du profil après le lot 7 : 65 règles exécutées (7 + 18 gardes + 10 + 10 + 10 + 10), 3
    interceptées, 16 couvertures métier, 3 compléments syntaxiques, 18 gardes, 7 règles de listes de codes,
    65 fonctions."""
    # R18, lot 8 — attendus actualisés (avant : tranches « [55:] », les règles du lot 7 fermaient la composition ; 65 identifiants, 65 fonctions, 16 couvertures métier, 40 règles à identifiant de référentiel) : « [55:65] », neuf règles les suivent ; 74, 74, 19, 49.
    assert cii.IMPLEMENTATION_IDS[55:65] == tuple("EN16931-CII." + rule for rule in LOT7_RULE_IDS)
    # R18, lot 8 — attendu actualisé (avant : 65 identifiants) : 74, les neuf règles du lot 8 comprises.
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS and len(cii.IMPLEMENTATION_IDS) == 74
    # R18, lot 8 — attendu actualisé (avant : « IMPLEMENTATIONS[55:] ») : « [55:65] ».
    assert [(rule, coverage) for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[55:65]] == [
        (BR16, "COV-CII-16"), (BR21, "COV-CII-16"), (BR22, "COV-CII-16"), (BR23, "COV-CII-16"), (BR24, "COV-CII-16"),
        (BR25, "COV-CII-16"), (BR26, "COV-CII-16"), (CO18, "COV-CII-15"), (S01, "COV-CII-17"), (S02, "COV-CII-17")]
    # R18, lot 8 — attendu actualisé (avant : « IMPLEMENTATIONS[55:] ») : « [55:65] ».
    for implementation_id, rule_id, _coverage, function in cii.IMPLEMENTATIONS[55:65]:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_" + rule_id.lower().replace("-", "_")
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    # R18, lot 8 — attendu actualisé (avant : 65 fonctions distinctes) : 74.
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74
    coverages = sorted({c for c in identifiers if c and c.startswith("COV-CII-")})
    # R18, lot 8 — attendu actualisé (avant : 16 couvertures métier) : 19.
    assert len(coverages) == 19 and {"COV-CII-16", "COV-CII-17"} <= set(coverages)
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == ["SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    assert identifiers.count(None) == 18 + 7 and len(cii.GUARD_RULE_IDS) == 18 and len(cii.CODE_LIST_RULE_IDS) == 7
    # R18, lot 8 — attendu actualisé (avant : 40 règles à identifiant de référentiel) : 49, avec les neuf du lot 8.
    assert len(identifiers) - identifiers.count(None) == 49 and len(cii.INTERCEPTED_UPSTREAM) == 3
    # Deux couvertures nouvelles (lignes, TVA au taux normal) ; BR-CO-18 relève d'une couverture déjà comptée.
    assert {coverage for _i, rule, coverage, _f in cii.IMPLEMENTATIONS if rule in LOT7_RULE_IDS} == {
        "COV-CII-15", "COV-CII-16", "COV-CII-17"}
    assert {coverage for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[:55]} >= {"COV-CII-15"}
    # Aucune des dix règles n'est interceptée ; chacune a ses lignes citées dans sa documentation.
    assert not set(INTERCEPTED) & set(LOT7_RULE_IDS)
    for rule_id in LOT7_RULE_IDS:
        line, context_line, _context, _test = OFFICIAL_ASSERTIONS[rule_id]
        assert f"{rule_id} (ligne {line}), contexte ligne {context_line}" in CHECKS[rule_id].__doc__
    # Ordre du lot (liste fermée) : la ligne, les données de la ligne, la ventilation, la TVA au taux normal.
    assert [OFFICIAL_ASSERTIONS[rule][:2] for rule in LOT7_RULE_IDS] == [
        (93, 81), (110, 109), (111, 109), (112, 109), (113, 109), (114, 109), (115, 109), (120, 109), (97, 81),
        (305, 304)]


def test_schema_leaves_every_lot_7_rule_violable_and_admits_several_item_names():
    """Faits du schéma D16B (copie du dépôt) : la ligne de facture et chacune des données lues par le lot sont
    facultatives (chaque règle reste violable : aucune n'est interceptée) ; un document de ligne, une livraison,
    une quantité, un prix net n'admettent qu'une occurrence ; un article admet plusieurs noms ; le montant d'un prix
    est obligatoire, pas le prix net lui-même (la réserve XSD_REDONDANT du référentiel sur BR-26 ne se vérifie pas)."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}

    def declared(type_name):
        return {e.get("name"): (e.get("type"), e.get("minOccurs", "1"), e.get("maxOccurs", "1"))
                for e in types[type_name].iter(xs + "element")}

    assert declared("SupplyChainTradeTransactionType")["IncludedSupplyChainTradeLineItem"] == (
        "ram:SupplyChainTradeLineItemType", "0", "unbounded")
    item = declared("SupplyChainTradeLineItemType")
    assert item["AssociatedDocumentLineDocument"] == ("ram:DocumentLineDocumentType", "1", "1")
    assert item["SpecifiedTradeProduct"] == ("ram:TradeProductType", "0", "1")
    assert item["SpecifiedLineTradeAgreement"] == ("ram:LineTradeAgreementType", "0", "1")
    assert item["SpecifiedLineTradeDelivery"] == ("ram:LineTradeDeliveryType", "0", "1")
    assert item["SpecifiedLineTradeSettlement"] == ("ram:LineTradeSettlementType", "1", "1")
    assert declared("DocumentLineDocumentType")["LineID"] == ("udt:IDType", "0", "1")
    assert declared("LineTradeDeliveryType")["BilledQuantity"] == ("udt:QuantityType", "0", "1")
    settlement = declared("LineTradeSettlementType")
    assert settlement["SpecifiedTradeSettlementLineMonetarySummation"] == (
        "ram:TradeSettlementLineMonetarySummationType", "0", "1")
    assert settlement["ApplicableTradeTax"] == ("ram:TradeTaxType", "0", "unbounded")
    assert declared("TradeSettlementLineMonetarySummationType")["LineTotalAmount"] == ("udt:AmountType", "0", "unbounded")
    assert declared("TradeProductType")["Name"] == ("udt:TextType", "0", "unbounded")        # plusieurs noms admis
    agreement = declared("LineTradeAgreementType")
    assert agreement["NetPriceProductTradePrice"] == agreement["GrossPriceProductTradePrice"] == (
        "ram:TradePriceType", "0", "1")
    assert declared("TradePriceType")["ChargeAmount"] == ("udt:AmountType", "1", "unbounded")
    assert declared("TradePartyType")["SpecifiedTaxRegistration"] == ("ram:TaxRegistrationType", "0", "unbounded")
    assert declared("TaxRegistrationType")["ID"] == ("udt:IDType", "0", "1")
    assert declared("HeaderTradeSettlementType")["ApplicableTradeTax"] == ("ram:TradeTaxType", "0", "unbounded")
    assert declared("HeaderTradeAgreementType")["SellerTaxRepresentativeTradeParty"] == ("ram:TradePartyType", "0", "1")
    # Attributs facultatifs : l'unité d'une quantité, le code de schéma d'un identifiant.
    udt = {node.get("name"): node for node in etree.parse(str(XSD_UDT)).getroot().findall(xs + "complexType")}
    attributes = {(type_name, a.get("name")): a.get("use", "optional")
                  for type_name in ("QuantityType", "IDType") for a in udt[type_name].iter(xs + "attribute")}
    assert attributes[("QuantityType", "unitCode")] == attributes[("IDType", "schemeID")] == "optional"
    # La ligne de facture n'est déclarée qu'à un endroit : dans la transaction.
    assert XSD_RAM.read_text(encoding="utf-8").count('name="IncludedSupplyChainTradeLineItem"') == 1


# ---------------- BR-16 : au moins une ligne ----------------

def test_br_16_requires_at_least_one_line_wherever_it_is():
    reference = _reference()
    assert reference.transaction_locations == [CiiLocation(TRANSACTION_PATH, 19)]
    assert _passes(BR16, reference)
    error = _one(BR16, _with_lines())
    assert (error.bt, error.field_name, error.line) == ("BG-25", "Lignes de la facture", 19)
    assert error.xml_tag == TRANSACTION_PATH + "/ram:IncludedSupplyChainTradeLineItem"
    assert error.message == "Aucune ligne ne figure dans la facture."
    # Contexte : la racine — toujours évaluée ; une ligne placée ailleurs compte aussi (« // »).
    assert _passes(BR16, _with_lines(_line(path="/rsm:CrossIndustryInvoice/ram:IncludedSupplyChainTradeLineItem")))
    invoice = _with_lines()
    invoice.transaction_locations = []
    assert _one(BR16, invoice).line == invoice.root_location.line                         # la racine


# ---------------- BR-21, BR-25 : identifiant de ligne, nom de l'article ----------------

@pytest.mark.parametrize("rule_id", sorted(TEXT_LINE_RULES))
def test_line_text_rules_absent_blank_limit_and_multiple(rule_id):
    attribute, relative, term, title = TEXT_LINE_RULES[rule_id]
    key = "ids" if rule_id == BR21 else "names"
    # Absent : violation, à l'emplacement où ajouter la donnée, ligne XML de la ligne de facture.
    error = _one(rule_id, _with_lines(_line(line=20, **{key: None})))
    assert (error.bt, error.field_name, error.xml_tag, error.line) == (term, title, LINE_PATH + "/" + relative, 20)
    assert error.received_value is None and error.expected_value is None
    # Vide, espaces XML (valeur ''), commentaire seul : violation. Espace insécable, autre espacement, valeur : satisfaite.
    for value, violated in (("", True), (" ", True), ("\t\r\n ", True), (" ", False), (" ", False),
                            ("\u000b", False), (" x ", False), ("0", False)):
        assert bool(CHECKS[rule_id](_with_lines(_line(**{key: value})))) is violated, repr(value)
    # Plusieurs éléments dans une même ligne : erreur de type XPath — non évaluable, aucune violation, dans un
    # ordre comme dans l'autre, même si l'un est vide ; une seule ligne concernée suffit.
    for values in (("A", "B"), ("", "A"), ("A", "")):
        for invoice in (_with_lines(_line(**{key: values})),
                        _with_lines(_line(1, 2, **{key: None}), _line(2, 2, **{key: values}))):
            assert CHECKS[rule_id](invoice) == [] and _scope(rule_id, invoice) == MULTIPLE_VALUES
    assert _scope(rule_id, _with_lines()) == NOT_APPLICABLE


def test_line_text_violation_points_at_the_blank_element_itself():
    invoice = _with_lines(_line(ids="", names=" ", line=21))
    for rule_id in (BR21, BR25):
        error = _one(rule_id, invoice)
        assert error.xml_tag == LINE_PATH + "/" + TEXT_LINE_RULES[rule_id][1] and error.line == 21


# ---------------- BR-22, BR-23, BR-24, BR-26 : tests d'existence ----------------

def test_presence_line_rules_only_test_that_the_element_exists():
    # Absents : une violation par règle, à l'emplacement de la donnée manquante.
    invoice = _with_lines(_line(quantities=None, nets=None, prices=None, line=20))
    for rule_id, (relative, term, title) in PRESENCE_LINE_RULES.items():
        error = _one(rule_id, invoice)
        assert (error.bt, error.field_name, error.xml_tag, error.line) == (term, title, LINE_PATH + "/" + relative, 20)
    # Présents, même nuls : satisfaites ; plusieurs : satisfaites (aucune erreur de type).
    assert all(_passes(rule_id, _with_lines(_line(quantities=(("0", "C62"),), nets=("0.00",), prices=("0.00",))))
               for rule_id in PRESENCE_LINE_RULES)
    several = _line(quantities=(("1", "C62"), ("2", None)), nets=("100.00", "100.00"), prices=("1.00", "2.00"))
    assert all(_passes(rule_id, _with_lines(several)) for rule_id in PRESENCE_LINE_RULES)
    # BR-24 : un bloc de totaux de ligne sans montant net ne suffit pas ; BR-26 : un prix net sans montant non plus
    # (le schéma l'interdit), le prix brut ne remplace pas le prix net.
    assert _one(BR24, _with_lines(_line(nets=())))
    assert _one(BR26, _with_lines(_line(prices=())))
    gross_only = _line(prices=None)
    gross_only.gross_prices = [CiiTradePrice(element="ram:GrossPriceProductTradePrice",
                                             charge_amounts=[_m("ChargeAmount", "120.00")])]
    assert _one(BR26, _with_lines(gross_only))
    # Sans ligne : sans objet.
    for rule_id in PRESENCE_LINE_RULES:
        assert CHECKS[rule_id](_with_lines()) == [] and _scope(rule_id, _with_lines()) == NOT_APPLICABLE


def test_br_23_reads_only_the_existence_of_the_unit_attribute():
    # Attribut présent, même vide : satisfaite. Absent : violée (formulation « absente »), à la ligne de la quantité.
    assert _passes(BR23, _with_lines(_line(quantities=(("2", ""),))))
    quantity = CiiNumeric(element="ram:BilledQuantity", raw_text="2", value=Decimal("2"), unit_code=None,
                          location=CiiLocation(LINE_PATH + "/ram:SpecifiedLineTradeDelivery/ram:BilledQuantity", 34))
    item = _line(quantities=None, line=20)
    item.billed_quantities = [quantity]
    error = _one(BR23, _with_lines(item))
    assert error.line == 34 and error.message == (
        "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 1.")
    # Sans quantité : l'attribut n'existe pas non plus (formulation « operande »), à la ligne de la ligne de facture.
    error = _one(BR23, _with_lines(_line(quantities=None, line=20)))
    assert error.line == 20 and error.message == ("L'unité de mesure de la quantité n'est pas indiquée sur la ligne de "
                                                  "facture n° 1 : la quantité elle-même est absente.")
    # Plusieurs quantités (que le schéma n'admet pas) : il suffit qu'une porte l'attribut.
    assert _passes(BR23, _with_lines(_line(quantities=(("2", None), ("3", "C62")))))
    assert _one(BR23, _with_lines(_line(quantities=(("2", None), ("3", None)))))


def test_line_rules_report_one_violation_per_faulty_line_designated_by_its_rank_and_identifier():
    invoice = _with_lines(_line(1, 3, ids="1"), _line(2, 3, ids="A2", quantities=None),
                          _line(3, 3, ids="3", quantities=None))
    errors = CHECKS[BR22](invoice)
    assert [error.message for error in errors] == [
        "La quantité est absente de la ligne de facture n° 2 (identifiant « A2 »).",
        "La quantité est absente de la ligne de facture n° 3."]
    assert [error.xml_tag for error in errors] == [
        LINE_PATH + "[2]/ram:SpecifiedLineTradeDelivery/ram:BilledQuantity",
        LINE_PATH + "[3]/ram:SpecifiedLineTradeDelivery/ram:BilledQuantity"]
    # Contexte « // » : une ligne placée hors de la transaction (que le schéma n'admet pas) est contrôlée aussi.
    elsewhere = _line(nets=None, path="/rsm:CrossIndustryInvoice/ram:IncludedSupplyChainTradeLineItem")
    assert _one(BR24, _with_lines(elsewhere)).xml_tag.startswith("/rsm:CrossIndustryInvoice/ram:IncludedSupplyChainTradeLineItem/")


# ---------------- BR-CO-18 : au moins une ventilation de TVA ----------------

def test_br_co_18_one_violation_per_document_and_not_applicable_without_any_line():
    without = _with_lines(_line(1, 3), _line(2, 3), _line(3, 3))
    without.header_trade_taxes = []
    error = _one(CO18, without)                                     # trois lignes, une seule violation (choix déclaré)
    assert (error.bt, error.field_name, error.xml_tag, error.line) == (
        "BG-23", "Ventilation de TVA", BREAKDOWN_PATH, 70)
    assert error.message == "Aucune ventilation de TVA ne figure dans la facture."
    # Sans ligne : la règle (contexte : chaque ligne) est sans objet, même sans ventilation.
    no_line = _with_lines()
    no_line.header_trade_taxes = []
    assert CHECKS[CO18](no_line) == [] and _scope(CO18, no_line) == NOT_APPLICABLE
    # Une ventilation dont le règlement n'est pas dans une transaction (que le schéma n'admet pas) ne compte pas ;
    # une ventilation incomplète, même sans régime, existe.
    elsewhere = _with_lines(_line())
    elsewhere.header_trade_taxes = [_vat(path="/rsm:CrossIndustryInvoice/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax")]
    assert _one(CO18, elsewhere)
    incomplete = _with_lines(_line())
    incomplete.header_trade_taxes = [_vat(category=None, basis=None, amount=None, rate=None, regime=None)]
    assert _passes(CO18, incomplete)


# ---------------- BR-S-01 : à la lettre ----------------

HEADER_ALLOWANCE_PATH = SETTLEMENT_PATH + "/ram:SpecifiedTradeAllowanceCharge"


def _standard_rated_invoice(lines=0, categories=0, breakdowns=0, code="S"):
    """Facture du modèle portant `lines` indications de TVA de ligne, `categories` catégories de remise et
    `breakdowns` ventilations, toutes de code `code` (aucun autre élément de taxe)."""
    items = [_line(rank, lines, taxes=((code, "VAT"),)) for rank in range(1, lines + 1)]
    allowances = [CiiAllowanceCharge(element="ram:SpecifiedTradeAllowanceCharge",
                                     location=CiiLocation(HEADER_ALLOWANCE_PATH + (f"[{rank}]" if categories > 1 else "")))
                  for rank in range(1, categories + 1)]
    taxes = [CiiTradeTax(element="ram:CategoryTradeTax", parent_element="ram:SpecifiedTradeAllowanceCharge",
                         category_codes=_texts("ram:CategoryCode", code),
                         location=CiiLocation(allowance.location.path + "/ram:CategoryTradeTax"))
             for allowance in allowances]
    headers = [_vat(category=code, path=BREAKDOWN_PATH + (f"[{rank}]" if breakdowns > 1 else ""))
               for rank in range(1, breakdowns + 1)]
    invoice = _with_lines(*items)
    invoice.header_allowance_charges = allowances
    invoice.header_trade_taxes = headers
    invoice.trade_taxes = [tax for item in items for tax in item.trade_taxes] + taxes + headers
    return invoice


@pytest.mark.parametrize("lines, categories, breakdowns, violated", [
    (0, 0, 0, False), (1, 0, 0, True), (2, 0, 0, False), (3, 0, 0, False), (1, 0, 1, False), (0, 1, 0, True),
    (0, 2, 0, False), (0, 1, 1, False), (1, 1, 0, True), (2, 1, 0, True), (1, 2, 0, True), (2, 2, 0, False),
    (0, 0, 1, False), (0, 0, 2, False),
])
def test_br_s_01_follows_the_letter_of_both_counts(lines, categories, breakdowns, violated):
    """(L + H >= 2 ou L = 0) et (C + H >= 2 ou C = 0) : deux éléments de catégorie S suffisent, même sans
    ventilation S ; une ventilation S sans ligne ni remise S satisfait l'assertion (un seul sens est contrôlé).
    Toujours évaluée (contexte : la racine)."""
    invoice = _standard_rated_invoice(lines, categories, breakdowns)
    assert bool(CHECKS[S01](invoice)) is violated and _scope(S01, invoice) == EVALUATED
    if violated:
        error = _one(S01, invoice)
        assert (error.bt, error.field_name, error.xml_tag, error.received_value) == (
            "BT-118", "Ventilation de TVA de catégorie S", BREAKDOWN_PATH, "S")
        # L'élément cité est celui dont le décompte vaut un (jamais celui que l'assertion ne met pas en défaut).
        line_named = lines == 1 and "ligne de facture" in error.message
        allowance_named = categories == 1 and "remise ou charge" in error.message
        assert line_named == (lines == 1) and allowance_named == (categories == 1)


def test_br_s_01_counts_exact_codes_without_any_regime_filter():
    # Code écrit autrement (« S » suivi d'une espace, minuscule) : il ne compte ni dans un sens, ni dans l'autre.
    for code in ("S ", " S", "s", ""):
        assert _passes(S01, _standard_rated_invoice(1, 1, 0, code=code)), repr(code)
    invoice = _standard_rated_invoice(1, 0, 1)
    invoice.header_trade_taxes[0].category_codes[0] = _text("ram:CategoryCode", "S ")
    assert _one(S01, invoice)                                         # la ventilation « S » suivie d'une espace ne compte pas
    # Aucun filtre de régime : une ligne de catégorie S au régime GST, ou sans régime, compte.
    for regime in ("GST", None):
        item = _line(taxes=(("S", regime),))
        invoice = _with_lines(item)
        invoice.header_trade_taxes = []
        invoice.trade_taxes = list(item.trade_taxes)
        assert _one(S01, invoice)
    # Une catégorie parmi plusieurs (que le schéma n'admet pas) : comparaison générale, il suffit qu'une vaille « S ».
    item = _line(taxes=((("Z", "S"), "VAT"),))
    invoice = _with_lines(item)
    invoice.header_trade_taxes, invoice.trade_taxes = [], list(item.trade_taxes)
    assert _one(S01, invoice)


def test_br_s_01_designates_the_element_that_declares_the_category():
    assert _one(S01, _standard_rated_invoice(1, 0, 0)).message.startswith(
        "La ligne de facture n° 1 relève de la catégorie de TVA « taux normal » (code S), mais le récapitulatif")
    assert _one(S01, _standard_rated_invoice(0, 1, 0)).message.startswith(
        "La remise ou charge n° 1 appliquée à l'ensemble de la facture relève de la catégorie")
    error = _one(S01, _standard_rated_invoice(1, 1, 0))
    assert error.message.startswith("La ligne de facture n° 1 et la remise ou charge n° 1 appliquée à l'ensemble de "
                                    "la facture relèvent de la catégorie")
    assert error.recommendation == ("Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » "
                                    "(code S), ou corrigez les catégories de TVA indiquées si elles sont erronées, "
                                    "puis relancez la validation.")
    # Remise ou charge d'une ligne, d'un prix de ligne.
    item = _line(taxes=None)
    line_allowance = CiiAllowanceCharge(element="ram:SpecifiedTradeAllowanceCharge", location=CiiLocation(
        LINE_PATH + "/ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeAllowanceCharge"))
    item.allowance_charges = [line_allowance]
    for path, expected in (
            (line_allowance.location.path + "/ram:CategoryTradeTax", "La remise ou charge n° 1 de la ligne de facture n° 1"),
            (LINE_PATH + "/ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:AppliedTradeAllowanceCharge"
             "/ram:CategoryTradeTax", "Une remise ou charge du prix de la ligne de facture n° 1")):
        invoice = _with_lines(item)
        invoice.header_trade_taxes = []
        invoice.trade_taxes = [CiiTradeTax(element="ram:CategoryTradeTax", parent_element="ram:SpecifiedTradeAllowanceCharge"
                                           if "LineTradeSettlement" in path else "ram:AppliedTradeAllowanceCharge",
                                           category_codes=_texts("ram:CategoryCode", "S"), location=CiiLocation(path))]
        assert _one(S01, invoice).message.startswith(expected + " relève de la catégorie"), path


# ---------------- BR-S-02 : identifiant fiscal du vendeur ----------------

def _registration(*schemes, value="FR00123456789"):
    """Un ram:SpecifiedTaxRegistration par code de schéma (None : identifiant sans attribut schemeID)."""
    return [CiiTaxRegistration(ids=[CiiText(element="ram:ID", raw_text=value,
                                            attributes=(() if scheme is None else (("schemeID", scheme),)))])
            for scheme in schemes]


def _seller_ids(*schemes, representative=None, value="FR00123456789"):
    """Facture de référence dont le vendeur porte un identifiant fiscal par code de schéma ; `representative` :
    codes de schéma des identifiants d'un représentant fiscal (None : aucun représentant)."""
    invoice = _reference()
    invoice.seller_parties[0].tax_registrations = _registration(*schemes, value=value)
    if representative is not None:
        invoice.seller_tax_representative_parties = [
            CiiParty(element="ram:SellerTaxRepresentativeTradeParty", tax_registrations=_registration(*representative))]
    return invoice


@pytest.mark.parametrize("seller, representative, satisfied", [
    (("VA",), None, True), (("FC",), None, True), (("VAT", "FC"), None, True), ((), ("VA",), True),
    ((), None, False), (("VAT",), None, False), (("va",), None, False), ((" VA",), None, False), (("VA ",), None, False),
    ((None,), None, False), (("",), None, False), ((), ("FC",), False), ((), ("VAT",), False), (("XX",), ("FC",), False),
])
def test_br_s_02_compares_the_scheme_identifier_exactly(seller, representative, satisfied):
    invoice = _seller_ids(*seller, representative=representative)
    assert _passes(S02, invoice) is satisfied
    if not satisfied:
        error = _one(S02, invoice)
        assert (error.bt, error.field_name, error.line) == ("BT-31", "Identifiant de TVA du vendeur", 47)
        assert error.xml_tag == AGREEMENT_PATH + "/ram:SellerTradeParty/ram:SpecifiedTaxRegistration/ram:ID"


def test_br_s_02_an_existing_identifier_suffices_even_empty_and_the_seller_may_be_absent():
    assert _passes(S02, _seller_ids("VA", value=""))
    invoice = _seller_ids(representative=("VA",))
    invoice.seller_parties = []
    assert _passes(S02, invoice)
    invoice.seller_tax_representative_parties = []
    error = _one(S02, invoice)
    assert (error.xml_tag, error.line) == (AGREEMENT_PATH + "/ram:SellerTradeParty/ram:SpecifiedTaxRegistration/ram:ID", 46)


def test_br_s_02_messages_say_what_is_missing_and_what_was_read():
    head = "La ligne de facture n° 1 relève de la catégorie de TVA « taux normal » (code S), mais "
    error = _one(S02, _seller_ids())
    assert error.message == head + ("ni l'identifiant de TVA du vendeur, ni son identifiant fiscal, ni l'identifiant "
                                    "de TVA de son représentant fiscal n'est indiqué.")
    assert error.received_value is None
    tail = ("aucun identifiant fiscal indiqué pour le vendeur ou pour son représentant fiscal n'est déclaré avec un code "
            "de schéma admis : « VA » ou « FC » pour le vendeur, « VA » pour son représentant fiscal (")
    for seller, representative, reading, received in (
            (("VAT",), None, "code lu pour le vendeur : « VAT »", "VAT"),
            (("VAT", "VAT", "IT"), None, "codes lus pour le vendeur : « VAT » et « IT »", "VAT, VAT, IT"),
            ((None,), None, "un identifiant sans code de schéma pour le vendeur", None),
            ((None, ""), ("FC",), "2 identifiants sans code de schéma pour le vendeur ; code lu pour son représentant "
                                  "fiscal : « FC »", "FC")):
        error = _one(S02, _seller_ids(*seller, representative=representative))
        assert error.message == head + tail + reading + ").", reading
        assert error.received_value == received
        assert error.recommendation == (
            "Déclarez l'identifiant de TVA ou l'identifiant fiscal du vendeur avec le code de schéma « VA » ou « FC », "
            "ou l'identifiant de TVA de son représentant fiscal avec le code « VA », puis relancez la validation.")


@pytest.mark.parametrize("regime, retained", [
    ("VAT", True), ("vat", True), ("Vat", True), (" VAT", False), ("VAT ", False), ("", False), (None, False),
    ("GST", False),
])
def test_br_s_02_context_is_a_standard_rated_line_tax_whose_upper_cased_regime_is_vat(regime, retained):
    invoice = _with_lines(_line(taxes=(("S", regime),)), invoice=_seller_ids())
    assert bool(CHECKS[S02](invoice)) is retained
    assert _scope(S02, invoice) == (EVALUATED if retained else NOT_APPLICABLE)


def test_br_s_02_context_category_capture_multiple_regimes_and_lines_outside_a_transaction():
    # Catégorie au caractère près ; une catégorie parmi plusieurs suffit (comparaison générale).
    for category, retained in (("S", True), ("S ", False), ("s", False), ("Z", False), (("Z", "S"), True)):
        invoice = _with_lines(_line(taxes=((category, "VAT"),)), invoice=_seller_ids())
        assert _scope(S02, invoice) == (EVALUATED if retained else NOT_APPLICABLE), repr(category)
    # Première règle du pattern : une indication « S » qui porte aussi un code « AE », « L », « M », « E », « G », « K »
    # ou « O » (que le schéma n'admet pas) est captée par une règle antérieure (lignes 187 à 295).
    for other in ("AE", "L", "M", "E", "G", "K", "O"):
        invoice = _with_lines(_line(taxes=((("S", other), "VAT"),)), invoice=_seller_ids())
        assert CHECKS[S02](invoice) == [] and _scope(S02, invoice) == NOT_APPLICABLE, other
    invoice = _with_lines(_line(taxes=((("S", "AE"), "GST"),)), invoice=_seller_ids())
    assert _scope(S02, invoice) == NOT_APPLICABLE                     # régime GST : ni captée, ni retenue
    # Plusieurs régimes (que le schéma n'admet pas) : upper-case n'admet qu'une valeur — non évaluable.
    for regimes in (("VAT", "GST"), ("GST", "VAT"), ("VAT", "VAT")):
        invoice = _with_lines(_line(taxes=(("S", regimes),)), invoice=_seller_ids())
        assert CHECKS[S02](invoice) == [] and _scope(S02, invoice) == MULTIPLE_VALUES
    # Une ligne qui n'est pas enfant d'une transaction (que le schéma n'admet pas) n'est pas un contexte.
    invoice = _with_lines(_line(path="/rsm:CrossIndustryInvoice/ram:IncludedSupplyChainTradeLineItem"),
                          invoice=_seller_ids())
    assert _scope(S02, invoice) == NOT_APPLICABLE
    assert _scope(S02, _with_lines(invoice=_seller_ids())) == NOT_APPLICABLE


@pytest.mark.parametrize("count, expected", [
    (1, "La ligne de facture n° 1 relève"),
    (2, "Les lignes de facture n° 1 et 2 relèvent"),
    (4, "Les lignes de facture n° 1, 2, 3 et 4 relèvent"),
    (10, "Les lignes de facture n° 1, 2, 3, 4, 5, 6, 7, 8, 9 et 10 relèvent"),
    (12, "Les 12 lignes de facture concernées, dont la première est la n° 1, relèvent"),
])
def test_br_s_02_one_violation_per_document_citing_the_concerned_lines(count, expected):
    lines = [_line(rank, count) for rank in range(1, count + 1)]
    error = _one(S02, _with_lines(*lines, invoice=_seller_ids()))
    assert error.message.startswith(expected + " de la catégorie de TVA « taux normal » (code S), mais ni")
    # Une ligne qui porte deux indications « S » n'est citée qu'une fois ; une ligne d'une autre catégorie ne l'est pas.
    if count == 2:
        lines = [_line(1, 3, taxes=(("S", "VAT"), ("S", "VAT"))), _line(2, 3, taxes=(("Z", "VAT"),)), _line(3, 3)]
        error = _one(S02, _with_lines(*lines, invoice=_seller_ids()))
        assert error.message.startswith("Les lignes de facture n° 1 et 3 relèvent")


def test_parser_reads_the_location_of_each_transaction(tmp_path):
    assert _reference().transaction_locations == [CiiLocation(TRANSACTION_PATH, 19)]
    invoice = parse_cii_invoice(str(SYN / "cii_r18_br16_aucune_ligne.xml"))
    assert invoice.line_items == [] and invoice.transaction_locations[0].path == TRANSACTION_PATH


def test_lot_7_rules_on_the_reference_and_without_any_line():
    reference = _reference()
    for rule_id in LOT7_RULE_IDS:
        assert _passes(rule_id, reference), rule_id
    without = _with_lines()
    assert _one(BR16, without) and _passes(S01, without)
    for rule_id in LINE_RULES_7 + (CO18, S02):
        assert CHECKS[rule_id](without) == [] and _scope(rule_id, without) == NOT_APPLICABLE, rule_id


# ============================================================
# Lot 8 — remises et charges de niveau document, moyens de paiement, base au taux normal (dernier lot de R18)
# ============================================================

from models.cii_invoice import CiiFinancialAccount, CiiPaymentMeans  # noqa: E402

CLOSED_LIST_SHA256 = "8f89d1bce1fd929293cc649cb5f8fa83630abb614ecfc668ee8dde8c95fb3080"
CLOSED_LIST_FILE = (PROJECT_ROOT / "docs" / "referentiel_v1_2_5" / "02_REFERENTIEL_NORMATIF_V1_2_5"
                    / "05_DOSSIERS_Q9_Q10_A_FINALISER" / "CII_D16B_INVOICE" / "LISTE_FERMEE.csv")
# Les 77 lignes de la liste fermée du profil (rule_id, kind, coverage_id), dans l'ordre du fichier, recopiées à la main.
CLOSED_LIST = (
    ("BR-01", "METIER", "COV-CII-01"), ("BR-02", "METIER", "COV-CII-02"), ("BR-03", "METIER", "COV-CII-02"),
    ("BR-04", "METIER", "COV-CII-03"), ("BR-05", "METIER", "COV-CII-04"), ("BR-06", "METIER", "COV-CII-05"),
    ("BR-08", "METIER", "COV-CII-05"), ("BR-09", "METIER", "COV-CII-05"), ("BR-07", "METIER", "COV-CII-06"),
    ("BR-10", "METIER", "COV-CII-06"), ("BR-11", "METIER", "COV-CII-06"), ("BR-12", "METIER", "COV-CII-07"),
    ("BR-13", "METIER", "COV-CII-07"), ("BR-14", "METIER", "COV-CII-07"), ("BR-15", "METIER", "COV-CII-07"),
    ("BR-CO-10", "METIER", "COV-CII-08"), ("BR-CO-11", "METIER", "COV-CII-09"), ("BR-CO-12", "METIER", "COV-CII-09"),
    ("BR-CO-13", "METIER", "COV-CII-10"), ("BR-CO-14", "METIER", "COV-CII-11"), ("BR-CO-15", "METIER", "COV-CII-12"),
    ("BR-CO-16", "METIER", "COV-CII-13"), ("BR-CO-17", "METIER", "COV-CII-14"), ("BR-S-09", "METIER", "COV-CII-14"),
    ("BR-45", "METIER", "COV-CII-15"), ("BR-46", "METIER", "COV-CII-15"), ("BR-47", "METIER", "COV-CII-15"),
    ("BR-48", "METIER", "COV-CII-15"), ("BR-CO-18", "METIER", "COV-CII-15"), ("BR-16", "METIER", "COV-CII-16"),
    ("BR-21", "METIER", "COV-CII-16"), ("BR-22", "METIER", "COV-CII-16"), ("BR-23", "METIER", "COV-CII-16"),
    ("BR-24", "METIER", "COV-CII-16"), ("BR-25", "METIER", "COV-CII-16"), ("BR-26", "METIER", "COV-CII-16"),
    ("BR-S-01", "METIER", "COV-CII-17"), ("BR-S-02", "METIER", "COV-CII-17"), ("BR-S-08", "METIER", "COV-CII-17"),
    ("BR-31", "METIER", "COV-CII-18"), ("BR-32", "METIER", "COV-CII-18"), ("BR-33", "METIER", "COV-CII-18"),
    ("BR-36", "METIER", "COV-CII-19"), ("BR-37", "METIER", "COV-CII-19"), ("BR-38", "METIER", "COV-CII-19"),
    ("BR-49", "METIER", "COV-CII-20"), ("BR-50", "METIER", "COV-CII-20"),
    ("CII-SR-009", "COMPLEMENT", ""), ("CII-SR-010", "COMPLEMENT", ""), ("CII-SR-014", "COMPLEMENT", ""),
    ("CII-DT-097", "COMPLEMENT", ""), ("CII-DT-037", "COMPLEMENT", ""),
    ("BR-CL-01", "LISTE_CODES", ""), ("BR-CL-03", "LISTE_CODES", ""), ("BR-CL-04", "LISTE_CODES", ""),
    ("BR-CL-14", "LISTE_CODES", ""), ("BR-CL-16", "LISTE_CODES", ""), ("BR-CL-17", "LISTE_CODES", ""),
    ("BR-CL-18", "LISTE_CODES", ""),
) + tuple(("CII-SR-%d" % number, "GARDE_INDISPENSABLE", "") for number in range(477, 495))
# Compléments syntaxiques : identifiant du référentiel V1.2.5 (SYN-CII-…), absent de la liste fermée.
COMPLEMENT_IDS = {"CII-SR-009": "SYN-CII-01", "CII-SR-010": "SYN-CII-02", "CII-SR-014": "SYN-CII-03",
                  "CII-DT-097": "SYN-CII-04", "CII-DT-037": "SYN-CII-05"}
# Motif de chaque règle interceptée (liste fermée, écrite à la main) : la sélection du profil l'arrête.
INTERCEPTED_REASONS = {
    "BR-01": "la sélection exige un identifiant de spécification unique, de valeur exacte : il n'est jamais vide",
    "CII-SR-009": "la sélection exige exactement un paramètre de spécification ; le schéma, un seul contexte de document",
    "CII-SR-010": "la sélection exige exactement un identifiant de spécification",
}


def test_final_composition_matches_the_77_rows_of_the_closed_list():
    """Fin de R18 : les 77 lignes de la liste fermée du profil sont réparties en 74 règles livrées (exécutées, une fois
    chacune) et 3 règles interceptées par la sélection du profil (avec leur motif) ; aucune règle hors de la liste,
    aucune en double, aucune règle exclue (Tier B : aucune pour ce profil). Catégories : 47 métier (46 livrées), 5
    compléments (3 livrés), 7 listes de codes, 18 gardes ; couvertures métier livrées : 19 sur 20 (COV-CII-01 n'a pour
    seule règle que BR-01, interceptée)."""
    rules = [rule for rule, _kind, _coverage in CLOSED_LIST]
    assert len(CLOSED_LIST) == len(set(rules)) == 77
    delivered = [rule for _i, rule, _c, _f in cii.IMPLEMENTATIONS]
    intercepted = [entry[0] for entry in cii.INTERCEPTED_UPSTREAM]
    assert len(delivered) == len(set(delivered)) == 74 and len(intercepted) == 3
    assert not set(delivered) & set(intercepted)                              # aucune règle des deux côtés
    assert sorted(delivered + intercepted) == sorted(rules)                   # rien hors de la liste, rien de manquant
    assert {entry[0]: entry[3] for entry in cii.INTERCEPTED_UPSTREAM} == INTERCEPTED_REASONS
    assert {entry[2] for entry in cii.INTERCEPTED_UPSTREAM} == {"SELECTION_DU_PROFIL"}
    # Chaque règle livrée porte la catégorie et la couverture de sa ligne de la liste fermée.
    row = {rule: (kind, coverage) for rule, kind, coverage in CLOSED_LIST}
    for _implementation_id, rule, coverage, _function in cii.IMPLEMENTATIONS:
        kind, listed = row[rule]
        if kind == "METIER":
            assert coverage == listed, rule
        elif kind == "COMPLEMENT":
            assert coverage == COMPLEMENT_IDS[rule], rule
        elif kind == "LISTE_CODES":
            assert coverage is None and rule in cii.CODE_LIST_RULE_IDS, rule
        else:
            assert kind == "GARDE_INDISPENSABLE" and coverage is None and rule in cii.GUARD_RULE_IDS, rule
    for rule, coverage, _step, _reason in cii.INTERCEPTED_UPSTREAM:
        kind, listed = row[rule]
        assert coverage == (listed if kind == "METIER" else COMPLEMENT_IDS[rule])
    # Compteurs par catégorie.
    kinds = [kind for _rule, kind, _coverage in CLOSED_LIST]
    assert (kinds.count("METIER"), kinds.count("COMPLEMENT"), kinds.count("LISTE_CODES"),
            kinds.count("GARDE_INDISPENSABLE")) == (47, 5, 7, 18)
    delivered_kinds = [row[rule][0] for rule in delivered]
    assert (delivered_kinds.count("METIER"), delivered_kinds.count("COMPLEMENT"), delivered_kinds.count("LISTE_CODES"),
            delivered_kinds.count("GARDE_INDISPENSABLE")) == (46, 3, 7, 18)
    listed_coverages = {coverage for _rule, kind, coverage in CLOSED_LIST if kind == "METIER"}
    delivered_coverages = {coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS if coverage and coverage.startswith("COV-")}
    assert len(listed_coverages) == 20 and listed_coverages - delivered_coverages == {"COV-CII-01"}
    assert len(delivered_coverages) == 19
    # Une seule exécution par règle : identifiants et fonctions distincts, liés une fois.
    assert len(set(cii.IMPLEMENTATION_IDS)) == len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74
    # La liste fermée (docs/, non suivi par Git) n'est relue que si elle est présente : mêmes lignes, même empreinte.
    if CLOSED_LIST_FILE.is_file():
        import csv
        assert hashlib.sha256(CLOSED_LIST_FILE.read_bytes()).hexdigest() == CLOSED_LIST_SHA256
        with CLOSED_LIST_FILE.open(encoding="utf-8-sig", newline="") as handle:
            read = [(r["rule_id"], r["kind"], r["coverage_id"]) for r in csv.DictReader(handle)]
        assert tuple(read) == CLOSED_LIST


# Ordre d'exécution (contrat de R18 : préconditions ; gardes avant tout calcul monétaire ; calculs BR-CO-10 à 16 ;
# listes de codes ; autres règles) : catégorie de chaque règle livrée, écrite à la main.
PRECONDITIONS = (SR014, DT097, DT037, BR02, BR03, BR04, BR05)
CONTRACT_CALCULATIONS = (CO10, CO11, CO12, CO13, CO14, CO15, CO16)
OTHER_CALCULATIONS = (CO17, S09, S08)                 # calculs monétaires hors de BR-CO-10 à 16 : « autres règles »
# Écarts à l'ordre du contrat, tenus de l'ordre des lots (déclarés, aucun ajustement fait) : BR-12 à BR-15 (présence des
# totaux, lot 4) suivent les gardes au lieu de précéder ; BR-CO-17 et BR-S-09 (lot 5) précèdent les listes de codes.
ORDER_DEVIATIONS = (BR12, BR13, BR14, BR15, CO17, S09)


def _category(rule_id):
    if rule_id in PRECONDITIONS:
        return "preconditions"
    if rule_id in GUARD_IDS:
        return "gardes"
    if rule_id in CONTRACT_CALCULATIONS:
        return "calculs"
    if rule_id in LOT5_CODE_LIST_RULE_IDS:
        return "listes"
    return "autres"


def test_execution_order_of_the_final_composition_and_its_declared_deviations():
    order = [rule for _i, rule, _c, _f in cii.IMPLEMENTATIONS]
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS == tuple("EN16931-CII." + r for r in order)
    categories = [_category(rule) for rule in order]
    # Suite des catégories, telle qu'elle est : préconditions, gardes, présence des totaux, calculs, deux autres calculs,
    # listes de codes, autres règles.
    blocks = [category for index, category in enumerate(categories) if index == 0 or categories[index - 1] != category]
    assert blocks == ["preconditions", "gardes", "autres", "calculs", "autres", "listes", "autres"]
    position = {rule: index for index, rule in enumerate(order)}
    # Invariants tenus : toutes les gardes précèdent tout calcul monétaire (ceux de BR-CO-10 à 16 et les autres) ; les
    # préconditions précèdent les gardes ; les calculs BR-CO-10 à 16 précèdent les listes de codes, qui précèdent les
    # autres règles hors des écarts déclarés.
    assert max(position[r] for r in GUARD_IDS) < min(position[r] for r in CONTRACT_CALCULATIONS + OTHER_CALCULATIONS)
    assert max(position[r] for r in PRECONDITIONS) < min(position[r] for r in GUARD_IDS)
    assert max(position[r] for r in CONTRACT_CALCULATIONS) < min(position[r] for r in LOT5_CODE_LIST_RULE_IDS)
    others = [r for r in order if _category(r) == "autres" and r not in ORDER_DEVIATIONS]
    assert max(position[r] for r in LOT5_CODE_LIST_RULE_IDS) < min(position[r] for r in others)
    # Écarts déclarés : exactement ces six règles sont hors de la place que leur donne le contrat.
    misplaced = [r for r in order if _category(r) == "autres" and position[r] < max(position[x] for x in LOT5_CODE_LIST_RULE_IDS)]
    assert tuple(misplaced) == ORDER_DEVIATIONS
    # BR-S-08 lit les montants des remises et des charges : elle suit leurs règles de présence (BR-31, BR-36).
    assert position[S08] > position[BR31] and position[S08] > position[BR36] and order[-1] == S08


def test_lot_8_rules_follow_lot_7_with_their_closed_list_counters():
    """Compteurs cumulés définitifs du profil après le lot 8 : 74 règles exécutées (7 + 18 gardes + 10 + 10 + 10 + 10 +
    9), 3 interceptées, 19 couvertures métier sur 20, 3 compléments syntaxiques, 18 gardes, 7 règles de listes de codes,
    74 fonctions."""
    assert cii.IMPLEMENTATION_IDS[65:] == tuple("EN16931-CII." + rule for rule in LOT8_RULE_IDS)
    assert get_ruleset(RULESET).implementation_ids == cii.IMPLEMENTATION_IDS and len(cii.IMPLEMENTATION_IDS) == 74
    assert [(rule, coverage) for _i, rule, coverage, _f in cii.IMPLEMENTATIONS[65:]] == [
        (BR31, "COV-CII-18"), (BR32, "COV-CII-18"), (BR33, "COV-CII-18"), (BR36, "COV-CII-19"), (BR37, "COV-CII-19"),
        (BR38, "COV-CII-19"), (BR49, "COV-CII-20"), (BR50, "COV-CII-20"), (S08, "COV-CII-17")]
    for implementation_id, rule_id, _coverage, function in cii.IMPLEMENTATIONS[65:]:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_" + rule_id.lower().replace("-", "_")
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 74
    coverages = sorted({c for c in identifiers if c and c.startswith("COV-CII-")})
    assert coverages == ["COV-CII-%02d" % number for number in range(2, 21)]
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == ["SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    assert identifiers.count(None) == 18 + 7 and len(cii.GUARD_RULE_IDS) == 18 and len(cii.CODE_LIST_RULE_IDS) == 7
    assert len(identifiers) - identifiers.count(None) == 49 and len(cii.INTERCEPTED_UPSTREAM) == 3
    # Trois couvertures nouvelles (remises, charges, moyens de paiement) ; BR-S-08 relève d'une couverture déjà comptée.
    assert {coverage for _i, rule, coverage, _f in cii.IMPLEMENTATIONS if rule in LOT8_RULE_IDS} == {
        "COV-CII-17", "COV-CII-18", "COV-CII-19", "COV-CII-20"}
    assert "COV-CII-17" in {coverage for _i, _rule, coverage, _f in cii.IMPLEMENTATIONS[:65]}
    # Aucune des neuf règles n'est interceptée ; chacune a ses lignes citées dans sa documentation.
    assert not set(INTERCEPTED) & set(LOT8_RULE_IDS)
    for rule_id in LOT8_RULE_IDS:
        line, context_line, _context, _test = OFFICIAL_ASSERTIONS[rule_id]
        assert f"{rule_id} (ligne {line}), contexte ligne {context_line}" in CHECKS[rule_id].__doc__
    assert [OFFICIAL_ASSERTIONS[rule][:2] for rule in LOT8_RULE_IDS] == [
        (42, 41), (43, 41), (44, 41), (51, 50), (52, 50), (53, 50), (154, 153), (35, 34), (300, 299)]


def test_schema_leaves_every_lot_8_rule_violable():
    """Faits du schéma D16B (copie du dépôt) : le montant, le motif, le code de motif et la catégorie de TVA d'une
    remise ou d'une charge sont facultatifs ; son indicateur aussi (0..1), de type udt:IndicatorType — un choix entre
    udt:Indicator (xsd:boolean : « 0 », « 1 », espaces de bord admis) et udt:IndicatorString ; le code d'un moyen de
    paiement, son compte du bénéficiaire, l'IBAN et l'identifiant propre de ce compte sont facultatifs et uniques ; la
    base imposable d'une ventilation est 0..n, son taux 0..1. Chaque règle du lot reste violable : aucune n'est
    interceptée."""
    xs = "{http://www.w3.org/2001/XMLSchema}"
    types = {node.get("name"): node for node in etree.parse(str(XSD_RAM)).getroot().findall(xs + "complexType")}

    def declared(type_name):
        return {e.get("name"): (e.get("type"), e.get("minOccurs", "1"), e.get("maxOccurs", "1"))
                for e in types[type_name].iter(xs + "element")}

    settlement = declared("HeaderTradeSettlementType")
    assert settlement["SpecifiedTradeAllowanceCharge"] == ("ram:TradeAllowanceChargeType", "0", "unbounded")
    assert settlement["SpecifiedTradeSettlementPaymentMeans"] == ("ram:TradeSettlementPaymentMeansType", "0", "unbounded")
    item = declared("TradeAllowanceChargeType")
    assert item["ChargeIndicator"] == ("udt:IndicatorType", "0", "1")
    assert item["ActualAmount"] == ("udt:AmountType", "0", "unbounded")
    assert item["Reason"] == ("udt:TextType", "0", "1")
    assert item["ReasonCode"] == ("qdt:AllowanceChargeReasonCodeType", "0", "1")
    assert item["CategoryTradeTax"] == ("ram:TradeTaxType", "0", "unbounded")
    tax = declared("TradeTaxType")
    for element in ("TypeCode", "CategoryCode", "RateApplicablePercent"):
        assert tax[element][1:] == ("0", "1"), element
    assert tax["BasisAmount"] == ("udt:AmountType", "0", "unbounded")
    means = declared("TradeSettlementPaymentMeansType")
    assert means["TypeCode"] == ("qdt:PaymentMeansCodeType", "0", "1")
    assert means["PayeePartyCreditorFinancialAccount"] == ("ram:CreditorFinancialAccountType", "0", "1")
    account = declared("CreditorFinancialAccountType")
    assert account["IBANID"] == account["ProprietaryID"] == ("udt:IDType", "0", "1")
    # L'indicateur : udt:Indicator (booléen XSD) ou udt:IndicatorString, l'un ou l'autre.
    udt = {node.get("name"): node for node in etree.parse(str(XSD_UDT)).getroot().findall(xs + "complexType")}
    (choice,) = udt["IndicatorType"].iter(xs + "choice")
    options = {e.get("name"): e.get("type") for e in choice.findall(xs + "element")}
    assert sorted(options) == ["Indicator", "IndicatorString"] and options["Indicator"] == "xsd:boolean"


@pytest.mark.parametrize("fixture, allowances, charges", [
    ("cii_r18_br31_33_remise_complete.xml", 1, 0),
    ("cii_r18_br31_indicateur_zero.xml", 0, 0),                     # « 0 » : un booléen faux, pas la chaîne « false »
    ("cii_r18_br31_indicateur_false_entoure_d_espaces.xml", 0, 0),
    ("cii_r18_br36_38_charge_complete.xml", 0, 1),
    ("cii_r18_br36_indicateur_un.xml", 0, 0),
    ("cii_r18_br36_indicateur_true_entoure_d_espaces.xml", 0, 0),
    ("cii_r18_brco11_12_indicateurs_ecrits_autrement.xml", 0, 0),   # 0, false entouré d'espaces, 1, true entouré d'espaces
    ("cii_r18_brco11_12_blocs_sans_indicateur.xml", 0, 0),          # udt:IndicatorString
    ("cii_r18_brco11_remise_de_ligne_non_sommee.xml", 0, 0),        # remise de ligne : hors du règlement d'en-tête
    ("cii_r18_br33_38_deux_remises_une_charge.xml", 2, 1),
])
def test_indicator_context_compares_the_string_and_differs_from_the_boolean_totals(tmp_path, fixture, allowances,
                                                                                     charges):
    """Le contexte de BR-31 à BR-33 (BR-36 à BR-38) compare la chaîne de l'indicateur à « false » (« true ») ;
    BR-CO-11 et BR-CO-12 (lot 4) et BR-S-08 la convertissent en booléen. Évaluation indépendante (libxml2, XPath
    1.0 : même comparaison de chaînes) du nombre de nœuds de contexte, confrontée au vrai pipeline."""
    path = SYN / fixture
    assert len(_xpath1(path, ALLOWANCE_CONTEXT, "true()")) == allowances
    assert len(_xpath1(path, CHARGE_CONTEXT, "true()")) == charges
    invoice = parse_cii_invoice(str(path))
    assert len(cii._document_level_nodes(invoice, cii._DOCUMENT_ALLOWANCES)) == allowances
    assert len(cii._document_level_nodes(invoice, cii._DOCUMENT_CHARGES)) == charges
    scope = _run(path, tmp_path, service_context=TARGET).trace.rule_scope
    not_applicable = {rule for rule, _motif in scope.not_applicable}
    assert ({BR31, BR32, BR33} <= not_applicable) is (allowances == 0)
    assert ({BR36, BR37, BR38} <= not_applicable) is (charges == 0)
    # Les écritures « 0 », « 1 » et entourées d'espaces sont bien des remises et des charges pour BR-CO-11 et BR-CO-12.
    booleans = [cii._xs_boolean(text) for item in invoice.root_settlement_allowance_charges
                for text in cii._indicator_texts(item)]
    if fixture in ("cii_r18_br31_indicateur_zero.xml", "cii_r18_br31_indicateur_false_entoure_d_espaces.xml"):
        assert booleans == [False] and CO11 not in not_applicable
    if fixture in ("cii_r18_br36_indicateur_un.xml", "cii_r18_br36_indicateur_true_entoure_d_espaces.xml"):
        assert booleans == [True] and CO12 not in not_applicable


def _l8_item(indicators=("false",), amounts=("10.00",), reasons=("Remise",), reason_codes=(), taxes=(("VAT", "S", "20"),),
             path="/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
                  "/ram:SpecifiedTradeAllowanceCharge", holders=1):
    """Remise ou charge de niveau document du modèle ; `taxes` : (régime ou None, code ou None, taux ou None) par
    catégorie de TVA ; `indicators` : les udt:Indicator de chaque ram:ChargeIndicator (`holders` indicateurs)."""
    def tax(regime, code, rate):
        return CiiTradeTax(element="ram:CategoryTradeTax", parent_element="ram:SpecifiedTradeAllowanceCharge",
                           type_codes=[] if regime is None else ([_text("ram:TypeCode", r) for r in regime]
                                                                 if isinstance(regime, tuple) else [_text("ram:TypeCode", regime)]),
                           category_codes=[] if code is None else [_text("ram:CategoryCode", code)],
                           rate_applicable_percents=[] if rate is None else [
                               CiiNumeric(element="ram:RateApplicablePercent", raw_text=rate, value=_dec(rate))])
    return CiiAllowanceCharge(
        element="ram:SpecifiedTradeAllowanceCharge", parent_element="ram:ApplicableHeaderTradeSettlement",
        charge_indicators=[CiiChargeIndicator(indicators=[_text("udt:Indicator", value) for value in indicators])
                           for _ in range(holders)],
        actual_amounts=[CiiAmount(element="ram:ActualAmount", raw_text=a, value=_dec(a)) for a in amounts],
        reasons=[_text("ram:Reason", r) for r in reasons], reason_codes=[_text("ram:ReasonCode", r) for r in reason_codes],
        category_trade_taxes=[tax(*entry) for entry in taxes], location=CiiLocation(path, 90))


def _l8_with(*items, root=None):
    """Facture de référence dont les remises et charges de niveau document sont `items` (celles du chemin absolu aussi,
    sauf `root` explicite)."""
    invoice = _reference()
    invoice.header_allowance_charges = list(items)
    invoice.root_settlement_allowance_charges = list(items if root is None else root)
    return invoice


def test_br_31_to_38_contexts_on_the_model():
    # Chaîne exacte : « false » → remise ; « true » → charge ; tout autre écriture : hors contexte.
    for value, allowance, charge in (("false", True, False), ("true", False, True), ("0", False, False),
                                     ("1", False, False), (" false", False, False), ("False", False, False),
                                     ("TRUE", False, False), ("", False, False)):
        invoice = _l8_with(_l8_item(indicators=(value,), amounts=()))
        assert bool(CHECKS[BR31](invoice)) is allowance and bool(CHECKS[BR36](invoice)) is charge, repr(value)
        assert _scope(BR31, invoice) == (EVALUATED if allowance else NOT_APPLICABLE)
        assert _scope(BR36, invoice) == (EVALUATED if charge else NOT_APPLICABLE)
    # Un indicateur portant « false » et « true » (que le schéma n'admet pas) n'est traité que par la première règle.
    both = _l8_with(_l8_item(indicators=("true", "false"), amounts=()))
    assert [e.rule_id for e in CHECKS[BR31](both)] == [BR31] and CHECKS[BR36](both) == []
    assert _scope(BR36, both) == NOT_APPLICABLE
    # Sans indicateur : hors contexte ; deux indicateurs « false » (que le schéma n'admet pas) : une évaluation par bloc.
    assert _scope(BR31, _l8_with(_l8_item(indicators=(), holders=0))) == NOT_APPLICABLE
    assert len(CHECKS[BR31](_l8_with(_l8_item(amounts=(), holders=2)))) == 1
    # Contexte « // » : les remises de tout règlement d'en-tête (`header_allowance_charges`), pas celles du seul chemin
    # absolu ; une remise de ligne n'en fait pas partie.
    invoice = _l8_with(_l8_item(amounts=()), root=())
    assert len(CHECKS[BR31](invoice)) == 1
    assert _passes(BR31, _l8_with(_l8_item(amounts=("0.00",))))          # montant nul : présent
    assert _passes(BR31, _l8_with(_l8_item(amounts=("1.00", "2.00"))))   # plusieurs montants : présents
    assert _passes(BR33, _l8_with(_l8_item(reasons=("",))))             # motif vide : présent
    assert _passes(BR33, _l8_with(_l8_item(reasons=(), reason_codes=("",))))
    assert len(CHECKS[BR33](_l8_with(_l8_item(reasons=())))) == 1


def test_br_32_and_br_37_regime_and_category_code_on_the_model():
    def variant(rule_id, *taxes, indicator="false"):
        errors = CHECKS[rule_id](_l8_with(_l8_item(indicators=(indicator,), taxes=taxes)))
        return [error.received_value for error in errors], [error.message for error in errors]

    assert variant(BR32, ("VAT", "S", "20")) == ([], [])
    assert variant(BR32, ("vat", "S", "20")) == ([], [])                 # upper-case('vat') = 'VAT'
    assert variant(BR32, ("VAT", "", "20")) == ([], [])                  # code présent, même vide
    assert variant(BR32, (None, "S", "20"), ("VAT", "S", "20")) == ([], [])   # il suffit d'une catégorie
    received, messages = variant(BR32, (" VAT ", "S", "20"))             # upper-case sans retrait d'espaces
    assert received == [" VAT "] and "n'est pas rattachée au régime de la TVA" in messages[0]
    received, messages = variant(BR32, (None, "S", "20"))
    assert received == [None] and "n'est pas rattachée au régime de la TVA" in messages[0]
    received, messages = variant(BR32, ("GST", "S", "20"), ("TVA", "S", "20"), ("GST", "Z", "0"))
    assert received == ["GST, TVA"]                                      # régimes lus, sans doublon
    received, messages = variant(BR32, ("VAT", None, "20"))
    assert received == [None] and messages[0].startswith("La catégorie de TVA n'est pas indiquée pour la remise")
    received, messages = variant(BR32)
    assert received == [None] and messages[0].startswith("La catégorie de TVA n'est pas indiquée pour la remise")
    received, messages = variant(BR37, ("GST", "S", "20"), indicator="true")
    assert received == ["GST"] and "de la charge appliquée à l'ensemble de la facture (10.00)" in messages[0]
    # Plusieurs régimes dans une catégorie (que le schéma n'admet pas) : erreur de type — non évaluable.
    invoice = _l8_with(_l8_item(taxes=((("VAT", "GST"), "S", "20"),)))
    assert CHECKS[BR32](invoice) == [] and _scope(BR32, invoice) == MULTIPLE_VALUES
    assert _scope(BR31, invoice) == EVALUATED and _scope(BR37, invoice) == NOT_APPLICABLE


def test_document_level_designation_counts_the_items_of_the_same_sense():
    # Rang parmi les remises (sens lu comme un booléen : « 0 » est une remise), montant cité s'il est unique.
    items = [_l8_item(indicators=("0",)), _l8_item(amounts=("5.00",), reasons=()), _l8_item(indicators=("true",))]
    (error,) = CHECKS[BR33](_l8_with(*items))
    assert error.message == "Le motif de la 2e remise appliquée à l'ensemble de la facture (5.00) n'est pas indiqué."
    (error,) = CHECKS[BR33](_l8_with(_l8_item(amounts=("1.00", "2.00"), reasons=())))
    assert error.message == "Le motif de la remise appliquée à l'ensemble de la facture n'est pas indiqué."


def _l8_means(codes=("30",), accounts=((("FR76",), ()),), path="/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction"
              "/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementPaymentMeans"):
    """Moyen de paiement du modèle ; `accounts` : (IBAN, identifiants propres) par compte du bénéficiaire."""
    return CiiPaymentMeans(
        type_codes=[_text("ram:TypeCode", code) for code in codes],
        payee_accounts=[CiiFinancialAccount(iban_ids=[_text("ram:IBANID", v) for v in ibans],
                                            proprietary_ids=[_text("ram:ProprietaryID", v) for v in owns])
                        for ibans, owns in accounts],
        location=CiiLocation(path, 70))


def _l8_paying(*means):
    invoice = _reference()
    invoice.payment_means = list(means)
    return invoice


def test_br_49_and_br_50_on_the_model():
    assert _scope(BR49, _l8_paying()) == NOT_APPLICABLE and _scope(BR50, _l8_paying()) == NOT_APPLICABLE
    assert len(CHECKS[BR49](_l8_paying(_l8_means(codes=())))) == 1
    assert _passes(BR49, _l8_paying(_l8_means(codes=("",))))              # code présent, même vide
    # BR-50 : filtre « 30 » ou « 58 », au caractère près, comparaison générale.
    for codes, retained in ((("30",), True), (("58",), True), ((" 30",), False), (("30 ",), False), (("31",), False),
                            (("31", "58"), True), ((), False)):
        invoice = _l8_paying(_l8_means(codes=codes, accounts=(((" ",), ()),)))
        assert bool(CHECKS[BR50](invoice)) is retained, codes
        assert _scope(BR50, invoice) == (EVALUATED if retained else NOT_APPLICABLE), codes
    # normalize-space : espaces XML retirés, espace insécable gardée ; l'un des deux identifiants suffit.
    for ibans, owns, violated in (((), (), True), (("",), (), True), ((" \t\n",), (), True), ((" ",), (), False),
                                  (("",), ("CPT",), False), ((), ("CPT",), False), (("FR76",), ("",), False)):
        invoice = _l8_paying(_l8_means(accounts=((ibans, owns),)))
        assert bool(CHECKS[BR50](invoice)) is violated, (ibans, owns)
    # Aucun compte : hors contexte ; deux comptes (que le schéma n'admet pas) : une évaluation par compte.
    assert _scope(BR50, _l8_paying(_l8_means(accounts=()))) == NOT_APPLICABLE
    assert len(CHECKS[BR50](_l8_paying(_l8_means(accounts=(((), ()), ((), ())))))) == 2
    # Deux IBAN, ou deux identifiants propres, dans un compte (que le schéma n'admet pas) : erreur de type — non évaluable.
    for account in ((("A", "B"), ()), ((), ("A", "B"))):
        invoice = _l8_paying(_l8_means(accounts=(account,)))
        assert CHECKS[BR50](invoice) == [] and _scope(BR50, invoice) == MULTIPLE_VALUES
    # Désignation : code cité ; rang lorsqu'il y a plusieurs moyens de paiement.
    (error,) = CHECKS[BR50](_l8_paying(_l8_means(), _l8_means(codes=("58",), accounts=((("",), ()),))))
    assert error.message.endswith("(moyen de paiement n° 2, de code « 58 »).") and error.bt == "BT-84"


def _l8_line(position, category="S", rate="20", nets=("200.00",), taxes=None,
             path="/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem"):
    """Ligne du modèle : (catégorie, taux) par indication de TVA (`taxes`), montants nets d'un bloc de totaux."""
    taxes = ((category, rate),) if taxes is None else taxes
    return CiiLineItem(
        position=position, location=CiiLocation(path + "[%d]" % position, 20 + position),
        trade_taxes=[CiiTradeTax(element="ram:ApplicableTradeTax", parent_element="ram:SpecifiedLineTradeSettlement",
                                 type_codes=[_text("ram:TypeCode", "VAT")],
                                 category_codes=[] if code is None else [_text("ram:CategoryCode", code)],
                                 rate_applicable_percents=[] if value is None else [
                                     CiiNumeric(element="ram:RateApplicablePercent", raw_text=value, value=_dec(value))])
                     for code, value in taxes],
        monetary_summations=[CiiMonetarySummation(element="ram:SpecifiedTradeSettlementLineMonetarySummation", amounts=[
            CiiAmount(element="ram:LineTotalAmount", raw_text=amount, value=_dec(amount)) for amount in nets])])


def _l8_rated(basis=("200.00",), rate=("20",), lines=None, items=()):
    """Facture de référence : une ventilation « S » (bases et taux donnés), `lines`, remises et charges `items`."""
    invoice = _l8_with(*items)
    (tax,) = invoice.header_trade_taxes
    tax.basis_amounts = [CiiAmount(element="ram:BasisAmount", raw_text=b, value=_dec(b)) for b in basis]
    tax.rate_applicable_percents = [CiiNumeric(element="ram:RateApplicablePercent", raw_text=r, value=_dec(r))
                                    for r in rate]
    invoice.line_items = [_l8_line(1)] if lines is None else list(lines)
    return invoice


def test_br_s_08_sums_filters_and_rounding_on_the_model():
    assert _passes(S08, _l8_rated())
    assert _passes(S08, _l8_rated(rate=("20.00",)))                        # décimaux égaux
    assert _passes(S08, _l8_rated(rate=()))                                # « every » sur une suite vide : vraie
    assert _passes(S08, _l8_rated(basis=(), rate=()))                      # sans taux, la base n'est pas lue
    (error,) = CHECKS[S08](_l8_rated(basis=()))
    assert error.message == "La base imposable de la ventilation de TVA ne peut pas être vérifiée : elle est absente."
    # Deux prédicats indépendants sur la ligne : une indication « S » et une indication au taux (même distinctes).
    assert _passes(S08, _l8_rated(lines=[_l8_line(1, taxes=(("S", "10"), ("Z", "20")))]))
    assert _passes(S08, _l8_rated(basis=("0.00",), lines=[_l8_line(1, taxes=(("Z", "20"),))]))  # aucune ligne : 0 = 0
    (error,) = CHECKS[S08](_l8_rated(lines=[_l8_line(1, taxes=(("s", "20"),))]))  # code au caractère près
    assert "aucune ligne, remise ou charge de cette catégorie n'est soumise à ce taux" in error.message
    # Ligne hors de la transaction de la racine (que le schéma n'admet pas) : non retenue.
    outside = _l8_line(1, path="/rsm:CrossIndustryInvoice/ram:IncludedSupplyChainTradeLineItem")
    assert CHECKS[S08](_l8_rated(lines=[outside]))
    # Chaque somme est arrondie à part (fn:round, demis vers +infini), puis lignes + charges − remises.
    lines = [_l8_line(1, nets=("100.005",)), _l8_line(2, nets=("100.004",))]          # 200.009 -> 200.01
    assert _passes(S08, _l8_rated(basis=("200.01",), lines=lines))
    remise = _l8_item(amounts=("0.005",))                                             # 0.01 (arrondi à part)
    assert _passes(S08, _l8_rated(basis=("199.99",), items=[remise]))
    assert CHECKS[S08](_l8_rated(basis=("200.00",), items=[remise]))
    negative = _l8_item(amounts=("-0.005",))                                          # round(-0.5) = -0 : 0.00
    assert _passes(S08, _l8_rated(basis=("200.00",), items=[negative]))
    # Remises et charges : indicateur lu comme un booléen (« 1 » compte), premier montant de chaque bloc, catégorie
    # « S » et taux en deux prédicats, aucun filtre de régime ; une remise hors du chemin absolu n'est pas comptée.
    charge = _l8_item(indicators=("1",), amounts=("5.00", "99.00"), taxes=((None, "S", "20"),))
    assert _passes(S08, _l8_rated(basis=("205.00",), items=[charge]))
    other_rate = _l8_item(taxes=(("VAT", "S", "10"),))
    assert _passes(S08, _l8_rated(basis=("200.00",), items=[other_rate]))
    split = _l8_item(taxes=(("VAT", "S", "10"), ("VAT", "Z", "20")))
    assert _passes(S08, _l8_rated(basis=("190.00",), items=[split]))
    invoice = _l8_rated(basis=("200.00",), items=[_l8_item()])
    invoice.root_settlement_allowance_charges = []
    assert _passes(S08, invoice)
    (error,) = CHECKS[S08](_l8_rated(basis=("200.00",), items=[_l8_item(), _l8_item(indicators=("true",), amounts=("7.50",))]))
    assert error.message == ("La base imposable de la ventilation de TVA (200.00), au taux de 20 %, ne correspond pas au "
                             "montant soumis à ce taux, soit 197.50 (somme des lignes : 200.00, charges : 7.50, "
                             "remises : 10.00).")
    assert error.expected_value == "197.50" and error.received_value == "200.00" and error.bt == "BT-116"


def test_br_s_08_multiple_and_unreadable_operands_are_not_evaluated():
    # ÉCART DÉCLARÉ 1 : plusieurs bases imposables dans la ventilation (à la lettre : comparaison générale) — non
    # évaluable, dans les deux ordres, que l'une d'elles convienne ou non.
    for basis in (("200.00", "210.00"), ("210.00", "200.00"), ("210.00", "220.00")):
        invoice = _l8_rated(basis=basis)
        assert CHECKS[S08](invoice) == [] and _scope(S08, invoice) == MULTIPLE_VALUES
    # Plusieurs montants nets dans le bloc de totaux d'une ligne retenue : erreur de type (à la lettre) ; une ligne non
    # retenue (autre taux) ne compte pas.
    assert _scope(S08, _l8_rated(lines=[_l8_line(1, nets=("100.00", "100.00"))])) == MULTIPLE_VALUES
    assert _scope(S08, _l8_rated(lines=[_l8_line(1), _l8_line(2, rate="10", nets=("1.00", "2.00"))])) == EVALUATED
    # Valeur illisible (que le schéma n'admet pas) : non évaluable.
    invoice = _l8_rated()
    invoice.header_trade_taxes[0].basis_amounts = [CiiAmount(element="ram:BasisAmount", raw_text="deux cents", value=None)]
    assert CHECKS[S08](invoice) == [] and _scope(S08, invoice) == UNREADABLE
    invoice = _l8_rated(items=[_l8_item(indicators=("oui",))])
    assert CHECKS[S08](invoice) == [] and _scope(S08, invoice) == UNREADABLE
    # Sans ventilation de catégorie exactement « S » : sans objet.
    invoice = _l8_rated()
    invoice.header_trade_taxes[0].category_codes = [_text("ram:CategoryCode", "S ")]
    assert _scope(S08, invoice) == NOT_APPLICABLE


def test_lot_8_rules_on_the_reference_and_official_examples_stay_without_violation(tmp_path):
    reference = _reference()
    for rule_id in (BR49, BR50, S08):
        assert _passes(rule_id, reference), rule_id
    for rule_id in DOCUMENT_LEVEL_RULES:
        assert CHECKS[rule_id](reference) == [] and _scope(rule_id, reference) == NOT_APPLICABLE, rule_id
    for name in OFFICIAL_READ:
        report = _run(OFFICIAL / name, tmp_path / name, service_context=TARGET).report
        assert not [error for error in report["erreurs"] if error["regle"] in LOT8_RULE_IDS], name
