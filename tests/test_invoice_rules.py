# -*- coding: utf-8 -*-
"""R16-a — règles EN 16931 de la facture UBL (ruleset EN16931_CORE_INVOICE) :
lot 1 : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10 et BR-11 ;
lot 2 : BR-12, BR-13, BR-14, BR-CO-10, BR-CO-13, BR-CO-15 et BR-CO-16 ;
lot 3 : BR-45, BR-47, BR-48, BR-CO-18, BR-CO-14, BR-CO-17, BR-S-01, BR-S-02, BR-S-08 et BR-S-09 ;
lot 4 : BR-21, BR-22, BR-23, BR-25, BR-26, BR-CO-11 et BR-CO-12 (BR-24, interceptée par le contrôle de
structure pour une facture, n'est pas livrée) ;
lot 5 : BR-32, BR-33, BR-37, BR-38 et BR-50 (BR-31 et BR-36, interceptées par le contrôle de structure, ne
sont pas livrées).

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
from models.credit_note import (
    AllowanceCharge,
    CreditNote,
    CreditNoteParty,
    CreditNoteTaxSubtotal,
    CreditNoteTaxTotal,
    MonetaryAmount,
    PaymentMeans,
    Quantity,
    TaxCategory,
    TaxCategoryOccurrence,
    XmlLocation,
)
from models.ubl_invoice import UblAllowanceCharge, UblInvoice, UblInvoiceLine, UblPartyTaxScheme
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

# Liste fermée des lots livrés, dans l'ordre d'exécution (lot 1, lot 2, lot 3, lot 4, puis lot 5).
LOT1_RULE_IDS = ("BR-02", "BR-04", "BR-05", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10", "BR-11")
LOT2_RULE_IDS = ("BR-12", "BR-13", "BR-14", "BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16")
LOT3_RULE_IDS = ("BR-45", "BR-47", "BR-48", "BR-CO-18", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08",
                 "BR-S-09")
LOT4_RULE_IDS = ("BR-21", "BR-22", "BR-23", "BR-25", "BR-26", "BR-CO-11", "BR-CO-12")
LOT5_RULE_IDS = ("BR-32", "BR-33", "BR-37", "BR-38", "BR-50")
# Règles livrées jusqu'au lot 4 : aucune n'a pour contexte une remise ou une charge de niveau document, ni le
# compte à créditer d'un virement.
RULE_IDS_BEFORE_LOT5 = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS
LOT_RULE_IDS = RULE_IDS_BEFORE_LOT5 + LOT5_RULE_IDS
LOT_IMPLEMENTATION_IDS = tuple("EN16931-INV." + rule_id for rule_id in LOT_RULE_IDS)
# coverage_id de la liste fermée de la facture (LISTE_FERMEE_LOT_R16.csv), recopiés ici
# pour que le test ne dépende pas d'un fichier documentaire non versionné.
LOT_COVERAGE = {
    "BR-02": "COV-INV-02", "BR-04": "COV-INV-03", "BR-05": "COV-INV-04", "BR-06": "COV-INV-05",
    "BR-07": "COV-INV-06", "BR-08": "COV-INV-05", "BR-09": "COV-INV-05", "BR-10": "COV-INV-06",
    "BR-11": "COV-INV-06",
    "BR-12": "COV-INV-07", "BR-13": "COV-INV-07", "BR-14": "COV-INV-07",
    "BR-CO-10": "COV-INV-08", "BR-CO-13": "COV-INV-10", "BR-CO-15": "COV-INV-12", "BR-CO-16": "COV-INV-13",
    # lot 3
    "BR-45": "COV-INV-15", "BR-47": "COV-INV-15", "BR-48": "COV-INV-15", "BR-CO-18": "COV-INV-15",
    "BR-CO-14": "COV-INV-11", "BR-CO-17": "COV-INV-14",
    "BR-S-01": "COV-INV-17", "BR-S-02": "COV-INV-17", "BR-S-08": "COV-INV-17", "BR-S-09": "COV-INV-14",
    # lot 4
    "BR-21": "COV-INV-16", "BR-22": "COV-INV-16", "BR-23": "COV-INV-16", "BR-25": "COV-INV-16",
    "BR-26": "COV-INV-16", "BR-CO-11": "COV-INV-09", "BR-CO-12": "COV-INV-09",
    # lot 5
    "BR-32": "COV-INV-18", "BR-33": "COV-INV-18", "BR-37": "COV-INV-19", "BR-38": "COV-INV-19",
    "BR-50": "COV-INV-20",
}
DELIVERED_COVERAGES = ["COV-INV-02", "COV-INV-03", "COV-INV-04", "COV-INV-05", "COV-INV-06",
                       "COV-INV-07", "COV-INV-08", "COV-INV-09", "COV-INV-10", "COV-INV-11", "COV-INV-12",
                       "COV-INV-13", "COV-INV-14", "COV-INV-15", "COV-INV-16", "COV-INV-17",
                       "COV-INV-18", "COV-INV-19", "COV-INV-20"]                                  # lot 5
# Règles livrées pour l'avoir mais hors de la liste fermée de la facture : jamais exécutées sur une facture.
CREDIT_NOTE_ONLY_RULES = ("BR-29", "BR-53", "UBL-SR-44", "UBL-SR-47", "BR-CL-16", "BR-CL-18", "BR-E-01")
# Règles livrées pour la facture seulement : jamais exécutées sur un avoir.
INVOICE_ONLY_RULES = ("BR-11", "BR-CO-10", "BR-CO-16",
                      "BR-CO-18", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08",       # lot 3
                      "BR-23", "BR-CO-11", "BR-CO-12",                                           # lot 4
                      "BR-32", "BR-33", "BR-37", "BR-38")                                        # lot 5
# Lot 3 : règles déjà livrées pour l'avoir et rendues communes ; règles nouvelles, pour la facture seulement.
LOT3_COMMON_RULES = ("BR-45", "BR-47", "BR-48", "BR-S-09")
LOT3_INVOICE_ONLY_RULES = ("BR-CO-18", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08")
# Lot 4 : règles de ligne déjà livrées pour l'avoir et rendues communes ; règles nouvelles, pour la facture seulement.
LOT4_COMMON_RULES = ("BR-21", "BR-22", "BR-25", "BR-26")
LOT4_INVOICE_ONLY_RULES = ("BR-23", "BR-CO-11", "BR-CO-12")
# Règles de la règle de contexte des lignes que le contrôle de structure intercepte pour une facture : elles ne
# sont pas livrées (le schéma impose le montant net de toute ligne de facture ; BR-24 reste propre à l'avoir).
LINE_RULES_INTERCEPTED_BY_THE_XSD = ("BR-24",)
# Lot 5 : règle déjà livrée pour l'avoir et rendue commune ; règles nouvelles, pour la facture seulement.
LOT5_COMMON_RULES = ("BR-50",)
LOT5_INVOICE_ONLY_RULES = ("BR-32", "BR-33", "BR-37", "BR-38")
# Règles des deux règles de contexte des remises et des charges de niveau document que le contrôle de structure
# intercepte : elles ne sont pas livrées (le schéma impose le montant de toute remise ou charge).
DOCUMENT_ITEM_RULES_INTERCEPTED_BY_THE_XSD = ("BR-31", "BR-36")
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in inv_rules.IMPLEMENTATIONS}
CN_CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cn_rules.IMPLEMENTATIONS}
# « Recalculez » : recommandation de BR-S-09, reprise telle quelle du registre de l'avoir (lot 3) ; « Attribuez » :
# recommandation de BR-21, reprise de même (lot 4).
RECOMMENDATION_VERBS = ("Indiquez ", "Ajoutez ", "Renseignez ", "Vérifiez ", "Complétez ", "Faites figurer ",
                        "Recalculez ", "Attribuez ")

SELLER = "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party"
BUYER = "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party"
TOTAL = "/ubl:Invoice/cac:LegalMonetaryTotal"
TAX_TOTAL = "/ubl:Invoice/cac:TaxTotal"
BREAKDOWN = TAX_TOTAL + "/cac:TaxSubtotal"
LINE_BREAKDOWN = "/ubl:Invoice/cac:InvoiceLine/cac:TaxTotal/cac:TaxSubtotal"
LINE = "/ubl:Invoice/cac:InvoiceLine"
# Ligne de facture placée dans un autre élément (le schéma en admet dans un cac:GoodsItem).
NESTED_LINE = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
# Lot 5 : remise ou charge de niveau document, moyen de paiement de niveau document.
ITEM = "/ubl:Invoice/cac:AllowanceCharge"
PAYMENT = "/ubl:Invoice/cac:PaymentMeans"
ACCOUNT_ID = "/cac:PayeeFinancialAccount/cbc:ID"
# règle -> (champ, nom de champ publié, emplacement XML de la donnée). Pour les règles du lot 3 qui portent
# sur une ventilation, l'emplacement est celui d'une facture à un seul total de TVA de niveau document et une
# seule ventilation ; les autres cas sont dans VIOLATION_LOCATIONS.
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
    # lot 3
    "BR-45": ("BT-116", "Base imposable de la ventilation de TVA", BREAKDOWN + "/cbc:TaxableAmount"),
    "BR-47": ("BT-118", "Code de catégorie de TVA de la ventilation", BREAKDOWN + "/cac:TaxCategory/cbc:ID"),
    "BR-48": ("BT-119", "Taux de TVA de la ventilation", BREAKDOWN + "/cac:TaxCategory/cbc:Percent"),
    "BR-CO-18": ("BG-23", "Ventilation de TVA", BREAKDOWN),
    "BR-CO-14": ("BT-110", "Montant total de TVA", TAX_TOTAL + "/cbc:TaxAmount"),
    "BR-CO-17": ("BT-117", "Montant de TVA de la ventilation", BREAKDOWN + "/cbc:TaxAmount"),
    "BR-S-01": ("BT-118", "Ventilation de TVA de catégorie S", BREAKDOWN),
    "BR-S-02": ("BT-31", "Identifiant de TVA du vendeur", SELLER + "/cac:PartyTaxScheme/cbc:CompanyID"),
    "BR-S-08": ("BT-116", "Base imposable de la ventilation de TVA", BREAKDOWN + "/cbc:TaxableAmount"),
    "BR-S-09": ("BT-117", "Montant de TVA de la ventilation", BREAKDOWN + "/cbc:TaxAmount"),
    # lot 4 : pour les règles de ligne, l'emplacement est celui d'une facture à une seule ligne de niveau document ;
    # les autres cas (plusieurs lignes, ligne imbriquée) sont dans VIOLATION_LOCATIONS.
    "BR-21": ("BT-126", "Identifiant de ligne", LINE + "/cbc:ID"),
    "BR-22": ("BT-129", "Quantité facturée", LINE + "/cbc:InvoicedQuantity"),
    "BR-23": ("BT-130", "Unité de mesure de la quantité facturée", LINE + "/cbc:InvoicedQuantity/@unitCode"),
    "BR-25": ("BT-153", "Nom de l'article", LINE + "/cac:Item/cbc:Name"),
    "BR-26": ("BT-146", "Prix net unitaire de l'article", LINE + "/cac:Price/cbc:PriceAmount"),
    "BR-CO-11": ("BT-107", "Total des remises de niveau document", TOTAL + "/cbc:AllowanceTotalAmount"),
    "BR-CO-12": ("BT-108", "Total des charges de niveau document", TOTAL + "/cbc:ChargeTotalAmount"),
    # lot 5 : l'emplacement est celui d'une facture qui ne porte qu'une remise ou charge de niveau document, ou
    # qu'un moyen de paiement de niveau document ; les autres cas sont dans VIOLATION_LOCATIONS.
    "BR-32": ("BT-95", "Code de catégorie de TVA de la remise de niveau document", ITEM + "/cac:TaxCategory/cbc:ID"),
    "BR-33": ("BT-97", "Motif de la remise de niveau document", ITEM + "/cbc:AllowanceChargeReason"),
    "BR-37": ("BT-102", "Code de catégorie de TVA de la charge de niveau document", ITEM + "/cac:TaxCategory/cbc:ID"),
    "BR-38": ("BT-104", "Motif de la charge de niveau document", ITEM + "/cbc:AllowanceChargeReason"),
    "BR-50": ("BT-84", "Identifiant du compte de paiement", PAYMENT + ACCOUNT_ID),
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
    # Lot 3 : ligne de la ventilation (première du document), du total de TVA de niveau document
    # (premier du document) ou du vendeur.
    **{rule_id: ("<cac:TaxSubtotal>", 1) for rule_id in ("BR-45", "BR-47", "BR-48", "BR-CO-17", "BR-S-08", "BR-S-09")},
    **{rule_id: ("<cac:TaxTotal>", 1) for rule_id in ("BR-CO-18", "BR-CO-14", "BR-S-01")},
    "BR-S-02": ("<cac:Party>", 1),
    # Lot 4 : ligne de la ligne de facture (première du fichier) ; bloc des totaux pour BR-CO-11 et BR-CO-12.
    **{rule_id: ("<cac:InvoiceLine>", 1) for rule_id in ("BR-21", "BR-22", "BR-23", "BR-25", "BR-26")},
    "BR-CO-11": ("<cac:LegalMonetaryTotal>", 1), "BR-CO-12": ("<cac:LegalMonetaryTotal>", 1),
    # Lot 5 : ligne de la remise ou de la charge (première du fichier) ; ligne du compte à créditer (premier du
    # fichier) pour BR-50, que son identifiant soit absent ou vide.
    **{rule_id: ("<cac:AllowanceCharge>", 1) for rule_id in ("BR-32", "BR-33", "BR-37", "BR-38")},
    "BR-50": ("<cac:PayeeFinancialAccount>", 1),
}
# (fixture, règle) -> (emplacement XML, élément dont la ligne est publiée) lorsque la violation ne porte pas
# sur la ventilation unique de l'unique total de TVA de niveau document : seconde ventilation (indice « [2] » ;
# « [1] » pour la première dès qu'il y en a plusieurs), second total de TVA, ou total de TVA porté par la
# ligne de facture (dans le fichier, sa ventilation vient après celle du niveau document).
VIOLATION_LOCATIONS = {
    ("inv_r16_br45_base_imposable_absente.xml", "BR-45"): (
        BREAKDOWN + "[2]/cbc:TaxableAmount", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_br45_ventilation_de_ligne_sans_base.xml", "BR-45"): (
        LINE_BREAKDOWN + "/cbc:TaxableAmount", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_br47_code_categorie_absent.xml", "BR-47"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:ID", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_br47_br48_regime_non_tva.xml", "BR-47"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:ID", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_br47_br48_regime_non_tva.xml", "BR-48"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:Percent", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_br48_taux_absent.xml", "BR-48"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:Percent", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_brco14_second_total_tva_incoherent.xml", "BR-CO-14"): (
        TAX_TOTAL + "[2]/cbc:TaxAmount", ("<cac:TaxTotal>", 2)),
    ("inv_r16_brco17_sans_taux_montant_non_nul.xml", "BR-CO-17"): (
        BREAKDOWN + "[2]/cbc:TaxAmount", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_brco17_ventilation_de_ligne_incoherente.xml", "BR-CO-17"): (
        LINE_BREAKDOWN + "/cbc:TaxAmount", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_brs08_plusieurs_taux_base_incoherente.xml", "BR-S-08"): (
        BREAKDOWN + "[1]/cbc:TaxableAmount", ("<cac:TaxSubtotal>", 1)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-45"): (BREAKDOWN + "[2]/cbc:TaxableAmount", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-47"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:ID", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-48"): (
        BREAKDOWN + "[2]/cac:TaxCategory/cbc:Percent", ("<cac:TaxSubtotal>", 2)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-CO-17"): (BREAKDOWN + "[1]/cbc:TaxAmount", ("<cac:TaxSubtotal>", 1)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-S-08"): (
        BREAKDOWN + "[1]/cbc:TaxableAmount", ("<cac:TaxSubtotal>", 1)),
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-S-09"): (BREAKDOWN + "[1]/cbc:TaxAmount", ("<cac:TaxSubtotal>", 1)),
    # ---- Lot 4 : emplacement réel de la ligne fautive. Dans les fichiers à ligne imbriquée, celle-ci précède les
    # lignes de niveau document (première balise cac:InvoiceLine du fichier). BR-23 publie la ligne XML de la
    # quantité lorsqu'elle existe (attribut absent), celle de la ligne de facture sinon.
    **{(name, rule_id): (NESTED_LINE + tag, ("<cac:InvoiceLine>", 1))
       for name in ("inv_r16_brco10_ligne_imbriquee_comptee.xml", "inv_r16_brco10_ligne_imbriquee_non_comptee.xml")
       for rule_id, tag in (("BR-22", "/cbc:InvoicedQuantity"), ("BR-23", "/cbc:InvoicedQuantity/@unitCode"),
                            ("BR-26", "/cac:Price/cbc:PriceAmount"))},
    ("inv_r16_br21_deuxieme_ligne_sans_identifiant.xml", "BR-21"): (LINE + "[2]/cbc:ID", ("<cac:InvoiceLine>", 2)),
    ("inv_r16_br21_ligne_imbriquee_sans_identifiant.xml", "BR-21"): (NESTED_LINE + "/cbc:ID", ("<cac:InvoiceLine>", 1)),
    ("inv_r16_br22_deuxieme_ligne_sans_quantite.xml", "BR-22"): (
        LINE + "[2]/cbc:InvoicedQuantity", ("<cac:InvoiceLine>", 2)),
    ("inv_r16_br22_deuxieme_ligne_sans_quantite.xml", "BR-23"): (
        LINE + "[2]/cbc:InvoicedQuantity/@unitCode", ("<cac:InvoiceLine>", 2)),
    ("inv_r16_br23_unite_absente.xml", "BR-23"): (
        LINE + "/cbc:InvoicedQuantity/@unitCode", ("<cbc:InvoicedQuantity>", 1)),
    ("inv_r16_br23_ligne_imbriquee_sans_unite.xml", "BR-23"): (
        NESTED_LINE + "/cbc:InvoicedQuantity/@unitCode", ("<cbc:InvoicedQuantity>", 1)),
    ("inv_r16_br25_premiere_ligne_sans_nom.xml", "BR-25"): (LINE + "[1]/cac:Item/cbc:Name", ("<cac:InvoiceLine>", 1)),
    ("inv_r16_br25_deux_lignes_imbriquees_une_sans_nom.xml", "BR-25"): (
        NESTED_LINE + "[2]/cac:Item/cbc:Name", ("<cac:InvoiceLine>", 2)),
    ("inv_r16_br26_ligne_imbriquee_sans_prix.xml", "BR-26"): (
        NESTED_LINE + "/cac:Price/cbc:PriceAmount", ("<cac:InvoiceLine>", 1)),
    # ---- Lot 5 : emplacement réel de l'élément fautif lorsque le document porte plusieurs remises ou charges de
    # niveau document (l'indice porte sur toutes, remises et charges confondues), plusieurs moyens de paiement,
    # ou un moyen de paiement placé à l'intérieur d'une remise.
    ("inv_r16_br32_deuxieme_remise_sans_categorie.xml", "BR-32"): (
        ITEM + "[2]/cac:TaxCategory/cbc:ID", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_br33_deuxieme_remise_sans_motif.xml", "BR-33"): (
        ITEM + "[2]/cbc:AllowanceChargeReason", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_br37_deuxieme_charge_sans_categorie.xml", "BR-37"): (
        ITEM + "[2]/cac:TaxCategory/cbc:ID", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_br38_deuxieme_charge_sans_motif.xml", "BR-38"): (
        ITEM + "[2]/cbc:AllowanceChargeReason", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_br33_br37_remise_sans_motif_charge_sans_categorie.xml", "BR-33"): (
        ITEM + "[1]/cbc:AllowanceChargeReason", ("<cac:AllowanceCharge>", 1)),
    ("inv_r16_br33_br37_remise_sans_motif_charge_sans_categorie.xml", "BR-37"): (
        ITEM + "[2]/cac:TaxCategory/cbc:ID", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_br50_deuxieme_moyen_sans_identifiant.xml", "BR-50"): (
        PAYMENT + "[2]" + ACCOUNT_ID, ("<cac:PayeeFinancialAccount>", 2)),
    ("inv_r16_br50_moyen_de_paiement_imbrique.xml", "BR-50"): (
        ITEM + "/cac:PaymentMeans" + ACCOUNT_ID, ("<cac:PayeeFinancialAccount>", 1)),
    ("inv_r16_lot5_erreurs_multiples.xml", "BR-32"): (ITEM + "[1]/cac:TaxCategory/cbc:ID", ("<cac:AllowanceCharge>", 1)),
    ("inv_r16_lot5_erreurs_multiples.xml", "BR-33"): (ITEM + "[1]/cbc:AllowanceChargeReason", ("<cac:AllowanceCharge>", 1)),
    ("inv_r16_lot5_erreurs_multiples.xml", "BR-37"): (ITEM + "[2]/cac:TaxCategory/cbc:ID", ("<cac:AllowanceCharge>", 2)),
    ("inv_r16_lot5_erreurs_multiples.xml", "BR-38"): (ITEM + "[2]/cbc:AllowanceChargeReason", ("<cac:AllowanceCharge>", 2)),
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
    # (lot 3) la base imposable de la ventilation, 200.00, ne correspond plus à la ligne de 190.00 : BR-S-08
    ("inv_r16_brco10_montant_ligne_incoherent.xml", ["BR-CO-10", "BR-S-08"]),
    ("inv_r16_brco10_arrondi_accepte.xml", []),                  # 200.004 arrondi au centime = 200.00
    ("inv_r16_brco10_arrondi_refuse.xml", ["BR-CO-10"]),         # 200.005 arrondi au centime = 200.01
    ("inv_r16_brco10_plusieurs_lignes.xml", []),                 # 120.00 + 80.00 = 200.00
    ("inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml", ["BR-CO-10"]),   # 100.004 × 2 = 200.008 → 200.01
    # 150.00 + 50.00 (ligne imbriquée) = 200.00 : BR-CO-10 satisfaite. (lot 3) BR-S-08 ne somme que les lignes de
    # niveau document : la base imposable de 200.00 ne correspond pas à la seule ligne de niveau document, 150.00.
    # (lot 4) les règles de ligne visent toute ligne du document : la ligne imbriquée de ces deux fixtures n'a ni
    # quantité (BR-22 ; l'attribut unitCode n'existe donc pas non plus : BR-23) ni prix (BR-26). Elle a un
    # identifiant et un nom d'article : BR-21 et BR-25 sont satisfaites.
    ("inv_r16_brco10_ligne_imbriquee_comptee.xml", ["BR-S-08", "BR-22", "BR-23", "BR-26"]),
    # 200.00 + 50.00 (ligne imbriquée) = 250.00
    ("inv_r16_brco10_ligne_imbriquee_non_comptee.xml", ["BR-CO-10", "BR-22", "BR-23", "BR-26"]),
    # total hors TVA = somme des lignes − remises + charges
    # (lot 4) ces trois fixtures déclarent un total des remises (10.00) ou des charges (0.004, 0.005) sans aucune
    # remise ni charge de niveau document : la somme vaut zéro, le total déclaré non nul viole BR-CO-11 ou BR-CO-12.
    ("inv_r16_brco13_remise_non_deduite.xml", ["BR-CO-13", "BR-CO-11"]),
    ("inv_r16_brco13_arrondi_accepte.xml", ["BR-CO-12"]),        # 200.004 arrondi au centime = 200.00 : BR-CO-13 satisfaite
    ("inv_r16_brco13_arrondi_refuse.xml", ["BR-CO-13", "BR-CO-12"]),        # 200.005 arrondi au centime = 200.01
    # total TTC = total hors TVA + TVA, un seul total de TVA dans la devise du document
    # (lot 3) ces trois fixtures modifient le montant total de TVA sans toucher à la ventilation (40.00) :
    # BR-CO-14, qui compare le total déclaré tel quel à la somme des ventilations, est violée elle aussi.
    ("inv_r16_brco15_tva_incoherente.xml", ["BR-CO-15", "BR-CO-14"]),
    ("inv_r16_brco15_arrondi_accepte.xml", ["BR-CO-14"]),        # 240.004 arrondi au centime = 240.00 : BR-CO-15 satisfaite
    ("inv_r16_brco15_arrondi_refuse.xml", ["BR-CO-15", "BR-CO-14"]),        # 240.005 arrondi au centime = 240.01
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
    # (lot 3) montant total de TVA 50.00 pour une ventilation de 40.00 : BR-CO-14 s'ajoute
    ("inv_r16_lot2_erreurs_multiples.xml", ["BR-12", "BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16", "BR-CO-14"]),
    # ---- Lot 3
    # présence des données d'une ventilation de TVA (toute ventilation du document, celle d'une ligne comprise)
    ("inv_r16_br45_base_imposable_absente.xml", ["BR-45"]),      # seconde ventilation, taux 0 : aucun calcul ne lit la base
    # base absente d'une ventilation de catégorie S au taux 20 : chaque calcul qui la lit devient faux lui aussi
    ("inv_r16_br45_base_absente_taux_normal.xml", ["BR-45", "BR-CO-17", "BR-S-08", "BR-S-09"]),
    ("inv_r16_br45_ventilation_de_ligne_sans_base.xml", ["BR-45"]),          # ventilation du total de TVA d'une ligne
    ("inv_r16_br47_code_categorie_absent.xml", ["BR-47"]),
    ("inv_r16_br47_code_categorie_vide_accepte.xml", []),        # code présent mais vide : l'élément existe
    ("inv_r16_br47_br48_regime_non_tva.xml", ["BR-47", "BR-48"]),
    ("inv_r16_br48_taux_absent.xml", ["BR-48"]),
    ("inv_r16_br48_categorie_o_sans_taux.xml", []),              # catégorie O : dispensée de taux
    # au moins une ventilation dans un total de TVA de niveau document
    ("inv_r16_brco18_ventilation_absente.xml", ["BR-CO-18", "BR-S-01"]),     # article S, plus aucune ventilation S
    ("inv_r16_brco18_ventilation_absente_article_exonere.xml", ["BR-CO-18"]),
    ("inv_r16_brco18_ventilation_de_ligne_seulement.xml", ["BR-CO-18"]),     # la ventilation d'une ligne ne compte pas
    # montant total de TVA = somme des montants de TVA des ventilations, arrondie au centime
    ("inv_r16_brco14_total_tva_incoherent.xml", ["BR-CO-14"]),   # 40.00 déclaré, ventilation 39.50
    ("inv_r16_brco14_arrondi_accepte.xml", []),                  # 40.004 arrondi au centime = 40.00
    ("inv_r16_brco14_arrondi_refuse.xml", ["BR-CO-14"]),         # 40.005 arrondi au centime = 40.01
    ("inv_r16_brco14_plusieurs_ventilations.xml", []),           # 20.00 + 10.00 = 30.00
    ("inv_r16_brco14_plusieurs_ventilations_somme_arrondie.xml", ["BR-CO-14"]),   # 20.003 + 10.002 = 30.005 → 30.01
    ("inv_r16_brco14_second_total_tva_incoherent.xml", ["BR-CO-14"]),        # chaque total de TVA de niveau document
    # montant de TVA d'une ventilation = base × taux (200.00 × 20 % = 40.00), à moins d'une unité près, bornes exclues
    ("inv_r16_brco17_marge_haute_acceptee.xml", []),             # 40.99 − 1 = 39.99 < 40.00
    ("inv_r16_brco17_marge_haute_refusee.xml", ["BR-CO-17", "BR-S-09"]),     # 41.00 − 1 = 40.00, non inférieur à 40.00
    ("inv_r16_brco17_marge_basse_acceptee.xml", []),             # 39.01 + 1 = 40.01 > 40.00
    ("inv_r16_brco17_marge_basse_refusee.xml", ["BR-CO-17", "BR-S-09"]),     # 39.00 + 1 = 40.00, non supérieur à 40.00
    ("inv_r16_brco17_taux_nul_montant_arrondi_a_zero.xml", []),  # taux 0 : 0.49 s'arrondit à 0
    ("inv_r16_brco17_taux_nul_montant_non_nul.xml", ["BR-CO-17"]),           # taux 0 : 0.50 s'arrondit à 1
    ("inv_r16_brco17_sans_taux_montant_non_nul.xml", ["BR-CO-17"]),          # aucun taux : 5.00 ne s'arrondit pas à 0
    ("inv_r16_brco17_ventilation_de_ligne_incoherente.xml", ["BR-CO-17"]),   # ventilation d'une ligne : hors de BR-S-09
    # catégorie S déclarée par un article, une remise ou une charge ⇔ ventilation de catégorie S
    ("inv_r16_brs01_categorie_absente_de_la_ventilation.xml", ["BR-S-01"]),
    ("inv_r16_brs01_ventilation_sans_article.xml", ["BR-S-01", "BR-S-08"]),
    ("inv_r16_brs01_charge_sans_ventilation.xml", ["BR-S-01"]),  # la catégorie S n'est déclarée que par une charge
    ("inv_r16_brs01_charge_seule_avec_ventilation.xml", []),
    # article de catégorie S : identifiant fiscal du vendeur, ou identifiant de TVA de son représentant fiscal
    ("inv_r16_brs02_identifiant_tva_vendeur_absent.xml", ["BR-S-02"]),
    ("inv_r16_brs02_representant_fiscal_seul.xml", []),
    ("inv_r16_brs02_representant_fiscal_hors_regime_tva.xml", ["BR-S-02"]),
    ("inv_r16_brs02_identifiant_vendeur_vide_accepte.xml", []),  # identifiant présent mais vide : l'élément existe
    ("inv_r16_brs02_regime_fiscal_vendeur_sans_identifiant.xml", ["BR-S-02"]),
    ("inv_r16_brs02_categorie_article_hors_regime_tva.xml", ["BR-S-02"]),
    # base imposable d'une ventilation S = lignes + charges − remises de niveau document (ici 200.00), à moins
    # d'une unité près, bornes exclues
    ("inv_r16_brs08_base_incoherente.xml", ["BR-S-08"]),
    ("inv_r16_brs08_marge_haute_acceptee.xml", []),              # 200.99 − 1 = 199.99 < 200.00
    ("inv_r16_brs08_marge_haute_refusee.xml", ["BR-S-08"]),      # 201.00 − 1 = 200.00, non inférieur à 200.00
    ("inv_r16_brs08_marge_basse_acceptee.xml", []),              # 199.01 + 1 = 200.01 > 200.00
    ("inv_r16_brs08_marge_basse_refusee.xml", ["BR-S-08"]),      # 199.00 + 1 = 200.00, non supérieur à 200.00
    # base 200.70 pour une ligne de 199.70 : l'assertion calcule « base − 1 » en virgule flottante
    # (199.69999999999998…), valeur inférieure à 199.70 — elle est vraie, bien que l'écart soit d'une unité
    ("inv_r16_brs08_marge_binaire_acceptee.xml", []),
    ("inv_r16_brs08_plusieurs_taux_base_incoherente.xml", ["BR-S-08"]),
    ("inv_r16_brs08_taux_sans_ligne.xml", ["BR-S-08"]),
    ("inv_r16_brs08_remise_non_deduite.xml", ["BR-S-08"]),
    # seconde branche de l'assertion : base égale aux seules charges de niveau document, sans la ligne de 200.00
    ("inv_r16_brs08_base_sans_les_lignes_acceptee.xml", []),
    ("inv_r16_brs08_indicateur_de_charge_numerique.xml", []),    # indicateur « 1 » / « 0 » : charge / remise
    ("inv_r16_brs09_montant_tva_incoherent.xml", ["BR-CO-17", "BR-S-09"]),
    ("inv_r16_brs09_taux_arrondi_a_zero.xml", ["BR-S-09"]),      # taux 0.4 : BR-CO-17 n'exige qu'un montant arrondi à 0
    ("inv_r16_lot3_erreurs_multiples.xml",
     ["BR-45", "BR-47", "BR-48", "BR-CO-14", "BR-CO-17", "BR-S-02", "BR-S-08", "BR-S-09"]),
    # ---- Lot 4
    # identifiant de ligne : contenu comparé (vide ou espaces XML : violée ; un espace insécable est une valeur)
    ("inv_r16_br21_identifiant_ligne_vide.xml", ["BR-21"]),
    ("inv_r16_br21_identifiant_ligne_espaces_xml.xml", ["BR-21"]),
    ("inv_r16_br21_identifiant_ligne_espace_insecable.xml", []),
    ("inv_r16_br21_deuxieme_ligne_sans_identifiant.xml", ["BR-21"]),         # deux lignes, une seule fautive
    ("inv_r16_br21_ligne_imbriquee_sans_identifiant.xml", ["BR-21"]),        # ligne imbriquée, complète par ailleurs
    # quantité facturée absente : l'attribut unitCode n'existe pas non plus (BR-23)
    ("inv_r16_br22_quantite_absente.xml", ["BR-22", "BR-23"]),
    ("inv_r16_br22_deuxieme_ligne_sans_quantite.xml", ["BR-22", "BR-23"]),
    # unité de mesure : existence de l'attribut (un attribut vide existe)
    ("inv_r16_br23_unite_absente.xml", ["BR-23"]),
    ("inv_r16_br23_unite_vide_acceptee.xml", []),
    ("inv_r16_br23_ligne_imbriquee_sans_unite.xml", ["BR-23"]),
    # nom de l'article : contenu comparé
    ("inv_r16_br25_nom_article_absent.xml", ["BR-25"]),
    ("inv_r16_br25_nom_article_vide.xml", ["BR-25"]),
    ("inv_r16_br25_premiere_ligne_sans_nom.xml", ["BR-25"]),
    ("inv_r16_br25_deux_lignes_imbriquees_une_sans_nom.xml", ["BR-25"]),     # seconde ligne imbriquée seulement
    # prix net unitaire : existence
    ("inv_r16_br26_prix_absent.xml", ["BR-26"]),
    ("inv_r16_br26_ligne_imbriquee_sans_prix.xml", ["BR-26"]),
    # total des remises = somme des remises de niveau document, arrondie au centime ; ou ni total ni remise
    ("inv_r16_brco11_total_remises_incoherent.xml", ["BR-CO-11"]),           # 12.00 déclaré, remise de 10.00
    ("inv_r16_brco11_arrondi_accepte.xml", []),                  # 10.004 arrondi au centime = 10.00
    ("inv_r16_brco11_arrondi_refuse.xml", ["BR-CO-11"]),         # 10.005 arrondi au centime = 10.01
    ("inv_r16_brco11_total_absent_avec_remise.xml", ["BR-CO-11"]),
    ("inv_r16_brco11_remise_de_ligne_non_comptee.xml", []),      # ni total, ni remise de niveau document
    ("inv_r16_brco11_total_sans_remise_de_niveau_document.xml", ["BR-CO-11"]),   # la remise d'une ligne ne compte pas
    ("inv_r16_brco11_plusieurs_remises.xml", []),                # 6.00 + 4.00 = 10.00
    ("inv_r16_brco11_plusieurs_remises_somme_arrondie.xml", ["BR-CO-11"]),   # 5.002 + 5.003 = 10.005 → 10.01
    ("inv_r16_brco11_indicateur_numerique_total_incoherent.xml", ["BR-CO-11"]),  # indicateur « 0 » : remise comptée
    # total des remises juste (BR-CO-11 satisfaite), mais non déduit du total hors TVA
    ("inv_r16_brco11_total_exact_remise_non_deduite.xml", ["BR-CO-13"]),
    # total des charges = somme des charges de niveau document, arrondie au centime ; ou ni total ni charge
    ("inv_r16_brco12_total_charges_incoherent.xml", ["BR-CO-12"]),           # 17.00 déclaré, charge de 15.00
    ("inv_r16_brco12_arrondi_accepte.xml", []),                  # 15.004 arrondi au centime = 15.00
    ("inv_r16_brco12_arrondi_refuse.xml", ["BR-CO-12"]),         # 15.005 arrondi au centime = 15.01
    ("inv_r16_brco12_total_absent_avec_charge.xml", ["BR-CO-12"]),
    ("inv_r16_brco12_indicateur_numerique_total_incoherent.xml", ["BR-CO-12"]),  # indicateur « 1 » : charge comptée
    ("inv_r16_brco11_brco12_totaux_inverses.xml", ["BR-CO-11", "BR-CO-12"]),
    ("inv_r16_lot4_erreurs_multiples.xml", ["BR-21", "BR-22", "BR-23", "BR-25", "BR-26", "BR-CO-11", "BR-CO-12"]),
    # ---- Lot 5
    # code de catégorie de TVA d'une remise de niveau document : existence, dans une catégorie de régime VAT
    ("inv_r16_br32_categorie_tva_absente.xml", ["BR-32"]),       # aucune catégorie de TVA
    ("inv_r16_br32_code_categorie_absent.xml", ["BR-32"]),       # catégorie de régime VAT sans code
    ("inv_r16_br32_code_categorie_vide_accepte.xml", []),        # code présent mais vide : l'élément existe
    ("inv_r16_br32_regime_non_tva.xml", ["BR-32"]),              # code S porté par une catégorie de régime GST
    ("inv_r16_br32_deux_categories_dont_une_tva.xml", []),       # deux catégories, la seconde de régime VAT
    # deux catégories : celle de régime VAT n'a pas de code, le code est porté par celle de régime GST
    ("inv_r16_br32_deux_categories_code_hors_regime_tva.xml", ["BR-32"]),
    ("inv_r16_br32_indicateur_numerique.xml", ["BR-32"]),        # indicateur « 0 » : l'élément est une remise
    ("inv_r16_br32_deuxieme_remise_sans_categorie.xml", ["BR-32"]),          # deux remises, une seule fautive
    ("inv_r16_br32_br33_remise_de_ligne_non_visee.xml", []),     # remise portée par la ligne : hors contexte
    # motif ou code de motif d'une remise de niveau document : existence de l'un des deux
    ("inv_r16_br33_motif_absent.xml", ["BR-33"]),
    ("inv_r16_br33_code_motif_seul_accepte.xml", []),            # le code de motif suffit
    ("inv_r16_br33_motif_vide_accepte.xml", []),                 # motif présent mais vide : l'élément existe
    ("inv_r16_br33_deuxieme_remise_sans_motif.xml", ["BR-33"]),  # deux remises, une seule fautive
    ("inv_r16_br33_indicateur_numerique.xml", ["BR-33"]),        # indicateur « 0 »
    # code de catégorie de TVA d'une charge de niveau document
    ("inv_r16_br37_categorie_tva_absente.xml", ["BR-37"]),
    ("inv_r16_br37_code_categorie_absent.xml", ["BR-37"]),
    ("inv_r16_br37_code_categorie_vide_accepte.xml", []),        # code présent mais vide : l'élément existe
    ("inv_r16_br37_regime_non_tva.xml", ["BR-37"]),              # code S porté par une catégorie de régime GST
    ("inv_r16_br37_indicateur_numerique.xml", ["BR-37"]),        # indicateur « 1 » : l'élément est une charge
    ("inv_r16_br37_deuxieme_charge_sans_categorie.xml", ["BR-37"]),          # deux charges, une seule fautive
    ("inv_r16_br37_br38_charge_de_ligne_non_visee.xml", []),     # charge portée par la ligne : hors contexte
    # motif ou code de motif d'une charge de niveau document
    ("inv_r16_br38_motif_absent.xml", ["BR-38"]),
    ("inv_r16_br38_code_motif_vide_accepte.xml", []),            # code de motif présent mais vide : l'élément existe
    ("inv_r16_br38_deuxieme_charge_sans_motif.xml", ["BR-38"]),  # deux charges, une seule fautive
    ("inv_r16_br38_indicateur_numerique.xml", ["BR-38"]),        # indicateur « 1 »
    # une remise sans motif et une charge sans catégorie : chaque élément est contrôlé selon son indicateur
    ("inv_r16_br33_br37_remise_sans_motif_charge_sans_categorie.xml", ["BR-33", "BR-37"]),
    # identifiant du compte à créditer d'un virement (codes 30 et 58) : contenu comparé
    ("inv_r16_br50_compte_avec_identifiant.xml", []),
    ("inv_r16_br50_compte_sans_identifiant.xml", ["BR-50"]),
    ("inv_r16_br50_identifiant_vide.xml", ["BR-50"]),
    ("inv_r16_br50_identifiant_espaces_xml.xml", ["BR-50"]),
    ("inv_r16_br50_identifiant_espace_insecable_accepte.xml", []),           # U+00A0 n'est pas un espace XML
    ("inv_r16_br50_code_58_compte_sans_identifiant.xml", ["BR-50"]),
    ("inv_r16_br50_code_hors_virement_non_vise.xml", []),        # code 49 : hors contexte
    ("inv_r16_br50_code_avec_espaces_non_vise.xml", []),         # « 30 » entouré d'espaces : comparé tel qu'écrit
    ("inv_r16_br50_virement_sans_compte.xml", []),               # aucun compte à créditer : hors contexte
    ("inv_r16_br50_deuxieme_moyen_sans_identifiant.xml", ["BR-50"]),         # deux virements, un seul fautif
    ("inv_r16_br50_moyen_de_paiement_imbrique.xml", ["BR-50"]),  # moyen de paiement placé dans une remise
    ("inv_r16_lot5_erreurs_multiples.xml", ["BR-32", "BR-33", "BR-37", "BR-38", "BR-50"]),
]
# Une fixture où la règle est seule en violation. BR-12, BR-13 et BR-14 n'en ont pas : un total
# absent rend aussi fausse l'égalité officielle de chaque calcul qui l'utilise (voir ABSENT_TOTAL_FIXTURE).
# Lot 3 : les fixtures « montant de ligne incohérent » (BR-CO-10) et « TVA incohérente » (BR-CO-15) violent
# désormais aussi une règle du lot 3 ; ces deux règles sont rattachées ici à une autre de leurs fixtures
# existantes, où elles restent seules en violation.
# Lot 4 : les deux fixtures où BR-CO-13 était seule déclarent un total de remises ou de charges sans élément de
# niveau document, et violent désormais aussi BR-CO-11 ou BR-CO-12 ; BR-CO-13 est rattachée à une fixture du lot 4
# où la remise et son total sont cohérents. BR-22 n'a pas de fixture où elle est seule (voir
# ABSENT_QUANTITY_FIXTURE).
RULE_FIXTURE = {
    "BR-02": "inv_r16_br02_numero_vide.xml", "BR-04": "inv_r16_br04_type_absent.xml",
    "BR-05": "inv_r16_br05_devise_absente.xml", "BR-06": "inv_r16_br06_nom_vendeur_absent.xml",
    "BR-07": "inv_r16_br07_nom_acheteur_vide.xml", "BR-08": "inv_r16_br08_adresse_vendeur_absente.xml",
    "BR-09": "inv_r16_br09_pays_vendeur_absent.xml", "BR-10": "inv_r16_br10_adresse_acheteur_absente.xml",
    "BR-11": "inv_r16_br11_pays_acheteur_absent.xml",
    "BR-CO-10": "inv_r16_brco10_arrondi_refuse.xml",
    "BR-CO-13": "inv_r16_brco11_total_exact_remise_non_deduite.xml",
    "BR-CO-15": "inv_r16_brco15_deux_totaux_tva_meme_devise.xml",
    "BR-CO-16": "inv_r16_brco16_montant_a_payer_incoherent.xml",
    # lot 3
    "BR-45": "inv_r16_br45_base_imposable_absente.xml", "BR-47": "inv_r16_br47_code_categorie_absent.xml",
    "BR-48": "inv_r16_br48_taux_absent.xml", "BR-CO-18": "inv_r16_brco18_ventilation_absente_article_exonere.xml",
    "BR-CO-14": "inv_r16_brco14_total_tva_incoherent.xml", "BR-CO-17": "inv_r16_brco17_taux_nul_montant_non_nul.xml",
    "BR-S-01": "inv_r16_brs01_categorie_absente_de_la_ventilation.xml",
    "BR-S-02": "inv_r16_brs02_identifiant_tva_vendeur_absent.xml",
    "BR-S-08": "inv_r16_brs08_base_incoherente.xml", "BR-S-09": "inv_r16_brs09_taux_arrondi_a_zero.xml",
    # lot 4
    "BR-21": "inv_r16_br21_identifiant_ligne_vide.xml", "BR-23": "inv_r16_br23_unite_absente.xml",
    "BR-25": "inv_r16_br25_nom_article_absent.xml", "BR-26": "inv_r16_br26_prix_absent.xml",
    "BR-CO-11": "inv_r16_brco11_total_remises_incoherent.xml",
    "BR-CO-12": "inv_r16_brco12_total_charges_incoherent.xml",
    # lot 5
    "BR-32": "inv_r16_br32_categorie_tva_absente.xml", "BR-33": "inv_r16_br33_motif_absent.xml",
    "BR-37": "inv_r16_br37_categorie_tva_absente.xml", "BR-38": "inv_r16_br38_motif_absent.xml",
    "BR-50": "inv_r16_br50_compte_sans_identifiant.xml",
}
# règle de présence -> (fixture, calculs qui ne peuvent plus être vérifiés)
ABSENT_TOTAL_FIXTURE = {
    "BR-12": ("inv_r16_br12_somme_lignes_absente.xml", ["BR-CO-10", "BR-CO-13"]),
    "BR-13": ("inv_r16_br13_total_ht_absent.xml", ["BR-CO-13", "BR-CO-15"]),
    "BR-14": ("inv_r16_br14_total_ttc_absent.xml", ["BR-CO-15", "BR-CO-16"]),
}
# Lot 4 — règle de présence de la quantité -> (fixture, règles qui lisent cette quantité) : sans quantité,
# l'attribut unitCode n'existe pas non plus, l'assertion officielle de BR-23 est fausse elle aussi.
ABSENT_QUANTITY_FIXTURE = {
    "BR-22": ("inv_r16_br22_quantite_absente.xml", ["BR-23"]),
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
    # ---- Lot 3 (fixtures existantes, puis nouvelles) : montant vérifié, tel que déclaré ; régime de taxe
    # déclaré pour une ventilation qui n'est pas rattachée au régime de la TVA
    ("inv_r16_brco10_montant_ligne_incoherent.xml", "BR-S-08"): "200.00",
    ("inv_r16_brco10_ligne_imbriquee_comptee.xml", "BR-S-08"): "200.00",
    ("inv_r16_brco15_tva_incoherente.xml", "BR-CO-14"): "50.00",
    ("inv_r16_brco15_arrondi_accepte.xml", "BR-CO-14"): "40.004",
    ("inv_r16_brco15_arrondi_refuse.xml", "BR-CO-14"): "40.005",
    ("inv_r16_lot2_erreurs_multiples.xml", "BR-CO-14"): "50.00",
    ("inv_r16_br45_base_absente_taux_normal.xml", "BR-CO-17"): "40.00",
    ("inv_r16_br45_base_absente_taux_normal.xml", "BR-S-09"): "40.00",
    ("inv_r16_br47_br48_regime_non_tva.xml", "BR-47"): "GST",
    ("inv_r16_br47_br48_regime_non_tva.xml", "BR-48"): "GST",
    ("inv_r16_brco14_total_tva_incoherent.xml", "BR-CO-14"): "40.00",
    ("inv_r16_brco14_arrondi_refuse.xml", "BR-CO-14"): "40.00",
    ("inv_r16_brco14_plusieurs_ventilations_somme_arrondie.xml", "BR-CO-14"): "30.00",
    ("inv_r16_brco14_second_total_tva_incoherent.xml", "BR-CO-14"): "44.00",
    ("inv_r16_brco17_marge_haute_refusee.xml", "BR-CO-17"): "41.00",
    ("inv_r16_brco17_marge_haute_refusee.xml", "BR-S-09"): "41.00",
    ("inv_r16_brco17_marge_basse_refusee.xml", "BR-CO-17"): "39.00",
    ("inv_r16_brco17_marge_basse_refusee.xml", "BR-S-09"): "39.00",
    ("inv_r16_brco17_taux_nul_montant_non_nul.xml", "BR-CO-17"): "0.50",
    ("inv_r16_brco17_sans_taux_montant_non_nul.xml", "BR-CO-17"): "5.00",
    ("inv_r16_brco17_ventilation_de_ligne_incoherente.xml", "BR-CO-17"): "50.00",
    ("inv_r16_brs01_ventilation_sans_article.xml", "BR-S-08"): "200.00",
    ("inv_r16_brs08_base_incoherente.xml", "BR-S-08"): "203.00",
    ("inv_r16_brs08_marge_haute_refusee.xml", "BR-S-08"): "201.00",
    ("inv_r16_brs08_marge_basse_refusee.xml", "BR-S-08"): "199.00",
    ("inv_r16_brs08_plusieurs_taux_base_incoherente.xml", "BR-S-08"): "105.00",
    ("inv_r16_brs08_taux_sans_ligne.xml", "BR-S-08"): "200.00",
    ("inv_r16_brs08_remise_non_deduite.xml", "BR-S-08"): "200.00",
    ("inv_r16_brs09_montant_tva_incoherent.xml", "BR-CO-17"): "50.00",
    ("inv_r16_brs09_montant_tva_incoherent.xml", "BR-S-09"): "50.00",
    ("inv_r16_brs09_taux_arrondi_a_zero.xml", "BR-S-09"): "0.40",
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-CO-14"): "40.00",
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-CO-17"): "50.00",
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-S-08"): "203.00",
    ("inv_r16_lot3_erreurs_multiples.xml", "BR-S-09"): "50.00",
    # ---- Lot 4 (fixtures existantes, puis nouvelles) : total déclaré, tel qu'il figure dans le document ; aucune
    # valeur pour une règle de ligne (donnée absente ou vide) ni pour un total absent.
    ("inv_r16_brco13_remise_non_deduite.xml", "BR-CO-11"): "10.00",
    ("inv_r16_brco13_arrondi_accepte.xml", "BR-CO-12"): "0.004",
    ("inv_r16_brco13_arrondi_refuse.xml", "BR-CO-12"): "0.005",
    ("inv_r16_brco11_total_remises_incoherent.xml", "BR-CO-11"): "12.00",
    ("inv_r16_brco11_arrondi_refuse.xml", "BR-CO-11"): "10.00",
    ("inv_r16_brco11_total_sans_remise_de_niveau_document.xml", "BR-CO-11"): "10.00",
    ("inv_r16_brco11_plusieurs_remises_somme_arrondie.xml", "BR-CO-11"): "10.00",
    ("inv_r16_brco11_indicateur_numerique_total_incoherent.xml", "BR-CO-11"): "12.00",
    ("inv_r16_brco11_total_exact_remise_non_deduite.xml", "BR-CO-13"): "200.00",
    ("inv_r16_brco12_total_charges_incoherent.xml", "BR-CO-12"): "17.00",
    ("inv_r16_brco12_arrondi_refuse.xml", "BR-CO-12"): "15.00",
    ("inv_r16_brco12_indicateur_numerique_total_incoherent.xml", "BR-CO-12"): "17.00",
    ("inv_r16_brco11_brco12_totaux_inverses.xml", "BR-CO-11"): "15.00",
    ("inv_r16_brco11_brco12_totaux_inverses.xml", "BR-CO-12"): "10.00",
    ("inv_r16_lot4_erreurs_multiples.xml", "BR-CO-11"): "12.00",
    ("inv_r16_lot4_erreurs_multiples.xml", "BR-CO-12"): "17.00",
    # ---- Lot 5 : régime de taxe déclaré par la catégorie d'une remise ou d'une charge qui n'est pas rattachée au
    # régime de la TVA ; aucune valeur pour une donnée absente ou vide.
    ("inv_r16_br32_regime_non_tva.xml", "BR-32"): "GST",
    ("inv_r16_br37_regime_non_tva.xml", "BR-37"): "GST",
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
    assert len(LOT_RULE_IDS) == len(set(LOT_RULE_IDS)) == len(LOT_COVERAGE) == 38          # 33 jusqu'au lot 4
    # Ordre d'exécution : chaque lot suit le précédent (lots 1 à 5), dans l'ordre convenu.
    assert inv_rules.IMPLEMENTATION_IDS[:9] == tuple("EN16931-INV." + rule_id for rule_id in LOT1_RULE_IDS)
    assert inv_rules.IMPLEMENTATION_IDS[9:16] == (
        "EN16931-INV.BR-12", "EN16931-INV.BR-13", "EN16931-INV.BR-14", "EN16931-INV.BR-CO-10",
        "EN16931-INV.BR-CO-13", "EN16931-INV.BR-CO-15", "EN16931-INV.BR-CO-16")
    assert inv_rules.IMPLEMENTATION_IDS[16:26] == (
        "EN16931-INV.BR-45", "EN16931-INV.BR-47", "EN16931-INV.BR-48", "EN16931-INV.BR-CO-18",
        "EN16931-INV.BR-CO-14", "EN16931-INV.BR-CO-17",
        "EN16931-INV.BR-S-01", "EN16931-INV.BR-S-02", "EN16931-INV.BR-S-08", "EN16931-INV.BR-S-09")
    assert set(LOT3_COMMON_RULES) | set(LOT3_INVOICE_ONLY_RULES) == set(LOT3_RULE_IDS)
    assert inv_rules.IMPLEMENTATION_IDS[26:33] == (
        "EN16931-INV.BR-21", "EN16931-INV.BR-22", "EN16931-INV.BR-23", "EN16931-INV.BR-25",
        "EN16931-INV.BR-26", "EN16931-INV.BR-CO-11", "EN16931-INV.BR-CO-12")
    assert set(LOT4_COMMON_RULES) | set(LOT4_INVOICE_ONLY_RULES) == set(LOT4_RULE_IDS)
    assert not set(LOT4_COMMON_RULES) & set(LOT4_INVOICE_ONLY_RULES)
    # Lot 5 : cinq règles, à la suite du lot 4 (33 implémentations jusque-là).
    assert inv_rules.IMPLEMENTATION_IDS[33:] == (
        "EN16931-INV.BR-32", "EN16931-INV.BR-33", "EN16931-INV.BR-37", "EN16931-INV.BR-38", "EN16931-INV.BR-50")
    assert set(LOT5_COMMON_RULES) | set(LOT5_INVOICE_ONLY_RULES) == set(LOT5_RULE_IDS)
    assert not set(LOT5_COMMON_RULES) & set(LOT5_INVOICE_ONLY_RULES)
    assert RULE_IDS_BEFORE_LOT5 == LOT_RULE_IDS[:33] and LOT_RULE_IDS[33:] == LOT5_RULE_IDS
    # Aucune règle hors lot : ni règle de l'avoir hors liste fermée, ni BR-01 / BR-03 / BR-15 (détection, XSD),
    # ni (lot 4) BR-24, que le contrôle de structure intercepte pour une facture : elle n'a ni implémentation
    # « EN16931-INV. », ni liaison, ni couverture comptée.
    assert not set(CREDIT_NOTE_ONLY_RULES) & set(LOT_RULE_IDS)
    assert not {"BR-01", "BR-03", "BR-15", "BR-24"} & set(LOT_RULE_IDS)
    assert LINE_RULES_INTERCEPTED_BY_THE_XSD == ("BR-24",) and "BR-24" not in LOT_COVERAGE
    assert not any(i.endswith(".BR-24") for i in IMPLEMENTATION_BINDINGS if i.startswith("EN16931-INV."))
    assert not any(i.endswith(".BR-24") for i in get_ruleset(RULESET).implementation_ids)
    assert "EN16931-CN.BR-24" in get_ruleset(CN_RULESET).implementation_ids      # livrée pour l'avoir, inchangée
    # (lot 5) ni BR-31 ni BR-36, que le contrôle de structure intercepte (montant d'une remise, d'une charge), ni
    # les autres assertions des deux règles de contexte des remises et charges de niveau document, ni BR-49.
    assert DOCUMENT_ITEM_RULES_INTERCEPTED_BY_THE_XSD == ("BR-31", "BR-36")
    for outside in DOCUMENT_ITEM_RULES_INTERCEPTED_BY_THE_XSD + (
            "BR-49", "BR-CO-05", "BR-CO-06", "BR-CO-21", "BR-CO-22", "BR-DEC-01", "BR-DEC-02", "BR-DEC-05",
            "BR-DEC-06"):
        assert outside not in LOT_RULE_IDS and outside not in LOT_COVERAGE and outside not in CN_CHECKS
        # R18, lot 8 — attendu actualisé (avant : « for i in IMPLEMENTATION_BINDINGS », toutes les liaisons) : la facture CII
        # D16B livre BR-31, BR-36 et BR-49 sous ses propres identifiants (« EN16931-CII. », autre syntaxe, autre assertion) ;
        # pour toutes les liaisons UBL, l'absence reste exigée.
        assert not any(i.endswith("." + outside) for i in IMPLEMENTATION_BINDINGS if not i.startswith("EN16931-CII."))
        assert not any(i.endswith("." + outside) for i in get_ruleset(RULESET).implementation_ids)
    assert set(LOT_RULE_IDS) - set(CN_CHECKS) == set(INVOICE_ONLY_RULES)


def test_common_rules_are_the_same_functions_as_the_credit_note_ones():
    for rule_id in LOT_RULE_IDS:
        if rule_id not in INVOICE_ONLY_RULES:
            assert CHECKS[rule_id] is CN_CHECKS[rule_id], rule_id
    # BR-11, BR-CO-10, BR-CO-16 : écrites une fois dans le module commun, livrées pour la facture seulement.
    assert CHECKS["BR-11"] is cn_rules.check_br_11
    assert CHECKS["BR-CO-10"] is cn_rules.check_br_co_10
    assert CHECKS["BR-CO-16"] is cn_rules.check_br_co_16
    # Lot 3 : six règles nouvelles, écrites dans le module commun et livrées pour la facture seulement ;
    # BR-45, BR-47, BR-48 et BR-S-09 sont les fonctions de l'avoir (vérifié par la boucle ci-dessus).
    assert [CHECKS[rule_id] for rule_id in LOT3_INVOICE_ONLY_RULES] == [
        cn_rules.check_br_co_18, cn_rules.check_br_co_14, cn_rules.check_br_co_17,
        cn_rules.check_br_s_01, cn_rules.check_br_s_02, cn_rules.check_br_s_08]
    assert [CHECKS[rule_id] for rule_id in LOT3_COMMON_RULES] == [
        cn_rules.check_cn_br_45, cn_rules.check_cn_br_47, cn_rules.check_cn_br_48, cn_rules.check_cn_br_s_09]
    assert not set(LOT3_INVOICE_ONLY_RULES) & set(CN_CHECKS)
    # Lot 4 : trois règles nouvelles, écrites dans le module commun et livrées pour la facture seulement ; quatre
    # règles de ligne de l'avoir sont les mêmes fonctions (vérifié par la boucle ci-dessus). BR-24 n'est pas
    # livrée pour la facture : aucune implémentation de la facture n'appelle sa fonction.
    assert [CHECKS[rule_id] for rule_id in LOT4_INVOICE_ONLY_RULES] == [
        cn_rules.check_br_23, cn_rules.check_br_co_11, cn_rules.check_br_co_12]
    assert [CHECKS[rule_id] for rule_id in LOT4_COMMON_RULES] == [
        cn_rules.check_cn_br_21, cn_rules.check_cn_br_22, cn_rules.check_cn_br_25, cn_rules.check_cn_br_26]
    assert not any(function is cn_rules.check_cn_br_24 for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS)
    assert CN_CHECKS["BR-24"] is cn_rules.check_cn_br_24
    assert not set(LOT4_INVOICE_ONLY_RULES) & set(CN_CHECKS)
    # Lot 5 : quatre règles nouvelles, écrites dans le module commun et livrées pour la facture seulement ; BR-50
    # est la fonction de l'avoir (vérifié par la boucle ci-dessus), à sa place dans la composition de l'avoir.
    assert [CHECKS[rule_id] for rule_id in LOT5_INVOICE_ONLY_RULES] == [
        cn_rules.check_br_32, cn_rules.check_br_33, cn_rules.check_br_37, cn_rules.check_br_38]
    assert CHECKS["BR-50"] is CN_CHECKS["BR-50"] is cn_rules.check_cn_br_50
    assert cn_rules.IMPLEMENTATIONS[21][:3] == ("EN16931-CN.BR-50", "BR-50", "COV-CN-23")
    assert not set(LOT5_INVOICE_ONLY_RULES) & set(CN_CHECKS)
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
    # R16-b — attendu actualisé (avant : sorted([BASELINE, CN_RULESET, RULESET])) : le ruleset des règles
    # Peppol de la facture (PEPPOL_BIS_INVOICE) est activé à son tour ; aucun autre.
    # R18, lot 1 — attendu actualisé (avant : sorted([BASELINE, CN_RULESET, RULESET, "PEPPOL_BIS_INVOICE"])) : le
    # ruleset des règles de la facture CII D16B (EN16931_CORE_CII_INVOICE) est activé à son tour ; aucun autre.
    # R20, lot 1 — attendu actualisé (avant : sorted([BASELINE, CN_RULESET, RULESET, "PEPPOL_BIS_INVOICE",
    # "EN16931_CORE_CII_INVOICE"])) : le ruleset des règles Peppol de l'avoir (PEPPOL_BIS_CREDITNOTE) est activé.
    assert sorted(r.ruleset_id for r in list_rulesets() if r.enabled) == sorted(
        [BASELINE, CN_RULESET, RULESET, "PEPPOL_BIS_INVOICE", "EN16931_CORE_CII_INVOICE", "PEPPOL_BIS_CREDITNOTE"])


def test_profile_ceiling_is_semantic_rules_and_never_supported():
    profile = get_profile(PROFILE_ID)
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.declared_rulesets == (RULESET,)
    assert [p.profile_id for p in list_profiles() if p.profile_status is ProfileStatus.SUPPORTED] == []
    assert get_profile("AIFE_FULL_UBL_INVOICE").profile_status is ProfileStatus.PLANNED
    # R15-b — attendu actualisé (avant : PEPPOL_BIS_UBL_INVOICE était PLANNED) : support technique livré
    # jusqu'au parsing ; aucune règle, jamais SUPPORTED.
    peppol = get_profile("PEPPOL_BIS_UBL_INVOICE")
    assert peppol.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    # R16-b — attendu actualisé (avant : plafond ValidationLevel.PARSED) : la composition du profil s'exécute.
    assert peppol.max_validation_level is ValidationLevel.SEMANTIC_RULES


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
        "en16931.BR-21", "en16931.BR-22.facture", "en16931.BR-23.absente", "en16931.BR-23.operande",
        "en16931.BR-25", "en16931.BR-26",
        "en16931.BR-32.absente", "en16931.BR-32.regime", "en16931.BR-33",                     # lot 5
        "en16931.BR-37.absente", "en16931.BR-37.regime", "en16931.BR-38",                     # lot 5
        "en16931.BR-45", "en16931.BR-47.absent", "en16931.BR-47.regime",
        "en16931.BR-48.absent", "en16931.BR-48.regime",
        "en16931.BR-50",                                                                      # lot 5
        "en16931.BR-CO-10.ecart", "en16931.BR-CO-10.operande",
        "en16931.BR-CO-11.ecart", "en16931.BR-CO-11.operande", "en16931.BR-CO-11.sans_remise",
        "en16931.BR-CO-12.ecart", "en16931.BR-CO-12.operande", "en16931.BR-CO-12.sans_charge",
        "en16931.BR-CO-13.ecart", "en16931.BR-CO-13.operande",
        "en16931.BR-CO-14.ecart", "en16931.BR-CO-14.operande",
        "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva",
        "en16931.BR-CO-16.acompte", "en16931.BR-CO-16.acompte_arrondi", "en16931.BR-CO-16.arrondi",
        "en16931.BR-CO-16.egalite", "en16931.BR-CO-16.operande",
        "en16931.BR-CO-17.ecart", "en16931.BR-CO-17.operande", "en16931.BR-CO-17.regime",
        "en16931.BR-CO-17.sans_taux", "en16931.BR-CO-17.taux_nul",
        "en16931.BR-CO-18",
        "en16931.BR-S-01.sans_origine", "en16931.BR-S-01.ventilation_absente",
        "en16931.BR-S-02.identifiant", "en16931.BR-S-02.regime",
        "en16931.BR-S-08.ecart", "en16931.BR-S-08.operande", "en16931.BR-S-08.sans_origine",
        "en16931.BR-S-09.ecart", "en16931.BR-S-09.operande")
    assert {template_id.split(".")[1] for template_id in mt.EN16931_INVOICE_REGISTRY.template_ids()} == set(LOT_RULE_IDS)
    # 24 (lots 1 et 2) + 7 repris de l'avoir + 15 nouveaux (lot 3) + 3 repris de l'avoir + 9 nouveaux (lot 4)
    # + 1 repris de l'avoir + 6 nouveaux (lot 5)
    assert len(mt.EN16931_INVOICE_TEMPLATES) == 65               # 46 jusqu'au lot 3, 58 jusqu'au lot 4
    # Valeurs attendues par chaque formulation des lots 2 à 5 (les autres n'attendent que le nom du document).
    lot2_placeholders = {
        # lot 5 — gabarit repris de l'avoir
        "en16931.BR-50": {"moyen"},
        # lot 5 — gabarits propres à la facture : la remise ou la charge est désignée par la règle
        "en16931.BR-32.absente": {"remise"}, "en16931.BR-32.regime": {"remise"}, "en16931.BR-33": {"remise"},
        "en16931.BR-37.absente": {"charge"}, "en16931.BR-37.regime": {"charge"}, "en16931.BR-38": {"charge"},
        # lot 4 — gabarits repris de l'avoir
        "en16931.BR-21": {"ligne"}, "en16931.BR-25": {"ligne"}, "en16931.BR-26": {"ligne"},
        # lot 4 — gabarits propres à la facture
        "en16931.BR-22.facture": {"ligne"},
        "en16931.BR-23.absente": {"ligne"}, "en16931.BR-23.operande": {"ligne"},
        "en16931.BR-CO-11.ecart": {"observed", "basis", "expected", "de_document"},
        "en16931.BR-CO-11.sans_remise": {"observed", "de_document"},
        "en16931.BR-CO-11.operande": {"presence", "de_document"},
        "en16931.BR-CO-12.ecart": {"observed", "basis", "expected", "de_document"},
        "en16931.BR-CO-12.sans_charge": {"observed", "de_document"},
        "en16931.BR-CO-12.operande": {"presence", "de_document"},
        # lot 3 — gabarits repris de l'avoir
        "en16931.BR-45": {"occurrence"},
        "en16931.BR-47.absent": {"occurrence"}, "en16931.BR-47.regime": {"occurrence"},
        "en16931.BR-48.absent": {"occurrence"}, "en16931.BR-48.regime": {"occurrence"},
        "en16931.BR-S-09.ecart": {"ventilation", "observed", "taxable", "rate", "expected"},
        "en16931.BR-S-09.operande": {"ventilation", "missing"},
        # lot 3 — gabarits propres à la facture
        "en16931.BR-CO-18": {"document", "de_document"},
        "en16931.BR-CO-14.ecart": {"total", "observed", "basis", "expected"},
        "en16931.BR-CO-14.operande": {"total", "de_document"},
        "en16931.BR-CO-17.ecart": {"ventilation", "observed", "taxable", "rate", "expected"},
        "en16931.BR-CO-17.taux_nul": {"ventilation", "observed", "rate"},
        "en16931.BR-CO-17.sans_taux": {"ventilation", "observed"},
        "en16931.BR-CO-17.regime": {"ventilation", "observed"},
        "en16931.BR-CO-17.operande": {"ventilation", "missing"},
        "en16931.BR-S-01.ventilation_absente": {"de_document"},
        "en16931.BR-S-01.sans_origine": {"de_document"},
        "en16931.BR-S-02.identifiant": set(), "en16931.BR-S-02.regime": set(),
        "en16931.BR-S-08.ecart": {"ventilation", "observed", "rate", "expected", "detail"},
        "en16931.BR-S-08.sans_origine": {"ventilation", "rate"},
        "en16931.BR-S-08.operande": {"ventilation"},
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
                        "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva",
                        # lot 3
                        "en16931.BR-45", "en16931.BR-47.absent", "en16931.BR-47.regime",
                        "en16931.BR-48.absent", "en16931.BR-48.regime",
                        "en16931.BR-S-09.ecart", "en16931.BR-S-09.operande",
                        # lot 4
                        "en16931.BR-21", "en16931.BR-25", "en16931.BR-26",
                        # lot 5
                        "en16931.BR-50"):
        assert mt.EN16931_INVOICE_REGISTRY.get_template(template_id) == mt.EN16931_REGISTRY.get_template(template_id)
    # Le registre de l'avoir ne reçoit rien : ni BR-11, ni BR-CO-10, ni BR-CO-16, ni la formulation accordée au féminin.
    credit_note_ids = mt.EN16931_REGISTRY.template_ids()
    assert "en16931.BR-11" not in credit_note_ids and "en16931.BR-05.feminin" not in credit_note_ids
    assert not any(template_id.startswith(("en16931.BR-CO-16", "en16931.BR-CO-10")) for template_id in credit_note_ids)
    # Lot 3 : aucune formulation des six règles nouvelles dans le registre de l'avoir.
    assert not any(template_id.split(".")[1] in LOT3_INVOICE_ONLY_RULES for template_id in credit_note_ids)
    assert {template_id for template_id in mt.EN16931_INVOICE_REGISTRY.template_ids()
            if template_id.split(".")[1] in LOT3_INVOICE_ONLY_RULES}.isdisjoint(credit_note_ids)
    # Lot 4 : aucune formulation des trois règles nouvelles, ni la formulation de BR-22 propre à la facture, dans le
    # registre de l'avoir ; la formulation de BR-22 de l'avoir (« quantité créditée ») n'est pas dans celui de la facture.
    assert not any(template_id.split(".")[1] in LOT4_INVOICE_ONLY_RULES for template_id in credit_note_ids)
    assert "en16931.BR-22.facture" not in credit_note_ids and "en16931.BR-22" in credit_note_ids
    assert "en16931.BR-22" not in mt.EN16931_INVOICE_REGISTRY
    # BR-24, interceptée par le contrôle de structure pour une facture : son gabarit reste propre à l'avoir.
    assert "en16931.BR-24" in credit_note_ids and "en16931.BR-24" not in mt.EN16931_INVOICE_REGISTRY
    # Lot 5 : aucune formulation des quatre règles nouvelles dans le registre de l'avoir ; le gabarit de BR-50 y
    # reste, avec son texte d'origine (qui ne nomme pas le document).
    assert not any(template_id.split(".")[1] in LOT5_INVOICE_ONLY_RULES for template_id in credit_note_ids)
    br_50 = mt.EN16931_REGISTRY.get_template("en16931.BR-50")
    assert (br_50.message_pattern, br_50.recommendation_pattern) == (
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement ({moyen}).",
        "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation.")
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
    # Lot 3 : BR-S-09 et BR-45, hors lot jusqu'au lot 2, sont désormais livrées (voir plus bas) ; la liste
    # des règles hors lot garde le même nombre d'entrées, avec BR-E-01 et BR-53 à leur place.
    # Lot 4 : de même, BR-21 et BR-CO-11 sont désormais livrées ; BR-50 et UBL-SR-44 prennent leur place.
    # Lot 5 : BR-50 est désormais livrée (voir plus bas) ; BR-CL-16 prend sa place.
    for outside in ("en16931.BR-CL-16", "en16931.BR-29", "en16931.BR-CL-18", "en16931.BR-01", "en16931.UBL-SR-44",
                    "en16931.BR-E-01.aucune", "en16931.BR-53"):
        with pytest.raises(mt.TemplateRenderError):               # règle hors lot : aucun template
            mt.EN16931_INVOICE_REGISTRY.render(outside, values)
    assert "en16931.BR-E-01.aucune" in mt.EN16931_REGISTRY and "en16931.BR-53" in mt.EN16931_REGISTRY
    assert "en16931.BR-50" in mt.EN16931_REGISTRY and "en16931.UBL-SR-44" in mt.EN16931_REGISTRY
    assert "en16931.BR-CL-16" in mt.EN16931_REGISTRY
    # Lot 5 : rendu exact du gabarit repris de l'avoir (BR-50) et d'un gabarit propre à la facture ; les règles
    # interceptées par le contrôle de structure n'ont aucun gabarit.
    rendered = mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-50", {"moyen": "moyen de paiement n° 2"})
    assert (rendered.message, rendered.recommendation) == (
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 2).",
        "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation.")
    rendered = mt.EN16931_INVOICE_REGISTRY.render(
        "en16931.BR-32.regime", {"remise": "2e remise appliquée à l'ensemble de la facture (4.00 EUR)"})
    assert (rendered.message, rendered.recommendation) == (
        "La catégorie de TVA de la 2e remise appliquée à l'ensemble de la facture (4.00 EUR) n'est pas rattachée au "
        "régime de la TVA.",
        "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette remise, puis relancez la validation.")
    with pytest.raises(mt.TemplateRenderError):                   # valeur requise manquante
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-32.regime", {"charge": "charge"})
    for intercepted in ("en16931.BR-31", "en16931.BR-36", "en16931.BR-32", "en16931.BR-37"):
        with pytest.raises(mt.TemplateRenderError):               # BR-32 et BR-37 n'ont que des formulations nommées
            mt.EN16931_INVOICE_REGISTRY.render(intercepted, {"remise": "remise", "charge": "charge"})
        assert intercepted not in mt.EN16931_REGISTRY
    # Lot 4 : rendu exact d'un gabarit repris de l'avoir, de la formulation de BR-22 propre à la facture et d'un
    # gabarit propre à la facture ; la formulation de BR-22 de l'avoir est absente de ce registre.
    rendered = mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-21", {"ligne": "ligne de facture n° 2"})
    assert (rendered.message, rendered.recommendation) == (
        "La ligne de facture n° 2 n'a pas d'identifiant.",
        "Attribuez un identifiant à cette ligne, puis relancez la validation.")
    rendered = mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-22.facture", {"ligne": "ligne de facture n° 2"})
    assert (rendered.message, rendered.recommendation) == (
        "La quantité est absente de la ligne de facture n° 2.",
        "Indiquez la quantité facturée sur cette ligne, puis relancez la validation.")
    for credit_note_only in ("en16931.BR-22", "en16931.BR-24"):
        with pytest.raises(mt.TemplateRenderError):
            mt.EN16931_INVOICE_REGISTRY.render(credit_note_only, {"ligne": "ligne de facture n° 2"})
    rendered = mt.EN16931_INVOICE_REGISTRY.render(
        "en16931.BR-CO-11.ecart",
        {"observed": "12.00 EUR", "basis": "au montant de la remise appliquée à l'ensemble de la facture",
         "expected": "10.00 EUR", "de_document": "de la facture"})
    assert rendered.message == ("Le total des remises indiqué (12.00 EUR) ne correspond pas au montant de la remise "
                                "appliquée à l'ensemble de la facture, soit 10.00 EUR.")
    with pytest.raises(mt.TemplateRenderError):
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-CO-11.ecart", {"observed": "12.00 EUR"})
    # Lot 3 : rendu exact d'un gabarit repris de l'avoir et d'un gabarit propre à la facture.
    rendered = mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-45", {"occurrence": "ventilation de TVA n° 2"})
    assert rendered.message == "La base imposable est absente de la ventilation de TVA n° 2."
    rendered = mt.EN16931_INVOICE_REGISTRY.render(
        "en16931.BR-CO-14.ecart",
        {"total": "Le montant total de TVA", "observed": "40.00 EUR", "basis": "au montant de TVA de sa ventilation",
         "expected": "39.50 EUR"})
    assert rendered.message == ("Le montant total de TVA indiqué (40.00 EUR) ne correspond pas au montant de TVA de "
                                "sa ventilation, soit 39.50 EUR.")
    with pytest.raises(mt.TemplateRenderError):
        mt.EN16931_INVOICE_REGISTRY.render("en16931.BR-CO-14.ecart", {"total": "Le montant total de TVA"})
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
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : les 33 règles étaient évaluées sur la facture de référence) : elle
    # ne porte ni remise ni charge de niveau document, ni moyen de paiement ; les cinq règles du lot 5 n'y ont
    # pas de contexte. Les 33 règles des lots 1 à 4 restent évaluées.
    assert model.all_allowance_charges == [] and model.payment_means == []
    for rule_id in LOT_RULE_IDS:
        expected = ((inv_rules.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT) if rule_id in LOT5_RULE_IDS
                    else (inv_rules.SCOPE_EVALUATED, None))
        assert inv_rules.evaluation_scope("EN16931-INV." + rule_id, model) == expected, rule_id
    # La facture à plusieurs taux porte une remise et une charge de niveau document : seule BR-50 n'y a pas de contexte.
    multi = parse_ubl_invoice(str(FIX / "inv_en16931_multi_taux_remises_devises.xml"))
    assert [rule_id for rule_id in LOT_RULE_IDS
            if inv_rules.evaluation_scope("EN16931-INV." + rule_id, multi) != (inv_rules.SCOPE_EVALUATED, None)] == ["BR-50"]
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
# Lot 5 — dans un document sans remise ni charge de niveau document et sans compte à créditer d'un virement, les
# cinq règles du lot n'ont pas de contexte : elles sont appelées, signalées non applicables, et ne sont jamais
# comptées comme évaluées. C'est le cas de la facture de référence et de la plupart des fixtures des lots 1 à 4.
LOT5_NOT_APPLICABLE = tuple((rule_id, "CONTEXTE_ABSENT") for rule_id in LOT5_RULE_IDS)
NO_CONTEXT = "l'élément concerné par la règle est absent du document"


def _not_applicable_details(*rule_ids):
    """Entrées de `detail_non_evaluees` pour des règles sans contexte dans le document."""
    return [{"regle": rule_id, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": NO_CONTEXT}
            for rule_id in rule_ids]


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
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : BR-CO-16 seule, une règle non évaluée) : les cinq règles du lot 5,
    # sans contexte dans la facture de référence, sont signalées non applicables avant la règle non évaluable.
    assert scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS) + [{
        "regle": "BR-CO-16", "statut": "NON_EVALUABLE", "motif": "VALEUR_ILLISIBLE",
        "explication": "une valeur nécessaire au contrôle n'a pas pu être lue dans le document"}]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, 32, 6)
    assert "(32 règle(s) évaluée(s))" in scope["mention"]                          # 25 jusqu'au lot 3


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
# Lot 3 — ventilations de TVA et TVA au taux normal, appelées directement sur le modèle
# ============================================================
# Les attendus de chaque table sont calculés à la main d'après l'assertion officielle (fichier source
# EN16931-UBL-validation-preprocessed.sch : lignes 94, 127, 128, 217, 220 à 224, 330 et 331), jamais
# d'après le résultat du moteur. Trois distinctions y sont exercées pour chaque règle : la profondeur
# (partout dans le document, ou niveau document seulement), l'existence d'un élément par opposition à son
# contenu, et les branches de l'assertion.

LINE_TAX_TOTAL = "/ubl:Invoice/cac:InvoiceLine/cac:TaxTotal"


def _category(code="S", percent="20", scheme="VAT"):
    """Catégorie de TVA telle que lue : code (None = élément absent, '' = vide), taux, régime."""
    return TaxCategory(category_id=code, percent_raw=percent, percent=None if percent is None else Decimal(percent),
                       tax_scheme_id=scheme)


def _subtotal(taxable="200.00", tax="40.00", code="S", percent="20", scheme="VAT", line=68):
    return CreditNoteTaxSubtotal(
        taxable_amount=None if taxable is None else _amount(taxable), tax_amount=None if tax is None else _amount(tax),
        category=_category(code, percent, scheme), source_line=line)


def _tax_total(amount="40.00", *subtotals, path=TAX_TOTAL, document_level=True, invoice_line=None, line=66):
    return CreditNoteTaxTotal(
        tax_amount=None if amount is None else _amount(amount), subtotals=list(subtotals), source_line=line,
        location=XmlLocation(path=path, line=line, document_level=document_level, credit_note_line=invoice_line))


def _line_total(amount, *subtotals):
    """Total de TVA porté par la ligne de facture n° 1 (pas de niveau document)."""
    return _tax_total(amount, *subtotals, path=LINE_TAX_TOTAL, document_level=False, invoice_line=1, line=90)


def _with_tax(*totals, model=None):
    """Facture de référence dont tous les totaux de TVA sont remplacés : `all_tax_totals`, et sa vue de
    niveau document `tax_totals` (mêmes objets, comme le fait le parser)."""
    model = _invoice() if model is None else model
    model.all_tax_totals = list(totals)
    model.tax_totals = [total for total in totals if total.location.document_level]
    return model


def _one(taxable="200.00", tax="40.00", code="S", percent="20", scheme="VAT", amount=None):
    """Facture de référence dont l'unique ventilation de niveau document est remplacée."""
    return _with_tax(_tax_total(tax if amount is None else amount, _subtotal(taxable, tax, code, percent, scheme)))


def test_lot_3_rules_have_no_violation_on_the_valid_invoices():
    for model in (_invoice(), _multi(), parse_ubl_invoice(str(FIX / "inv_en16931_valide_ubl_2_1.xml"))):
        for rule_id in LOT3_RULE_IDS:
            assert CHECKS[rule_id](model) == [], rule_id
            assert _scope_of(rule_id, model) == EVALUATED, rule_id
    # La facture à plusieurs taux exerce chaque collection : deux totaux de TVA de niveau document (dont un
    # sans ventilation), deux ventilations (S et E), une remise et une charge de niveau document.
    multi = _multi()
    assert [len(total.subtotals) for total in multi.tax_totals] == [2, 0]
    assert [(c.charge_indicator_raw, c.amount.raw_text) for c in multi.all_allowance_charges] == [
        ("false", "10.00"), ("true", "15.00")]


# ---- BR-45, BR-47, BR-48 : règles communes (contexte : toute ventilation de tout total de TVA du document)

def test_br_45_47_48_check_every_breakdown_of_the_document():
    # Deux ventilations au niveau document : chacune est contrôlée, seule la fautive est signalée.
    model = _with_tax(_tax_total("40.00", _subtotal(), _subtotal(None, "0.00", None, None, "VAT", line=79)))
    for rule_id, tag in (("BR-45", "/cbc:TaxableAmount"), ("BR-47", "/cac:TaxCategory/cbc:ID"),
                         ("BR-48", "/cac:TaxCategory/cbc:Percent")):
        (error,) = CHECKS[rule_id](model)
        assert (error.rule_id, error.code, error.line) == (rule_id, "REJ_SEMAN", 79)
        assert error.xml_tag == BREAKDOWN + "[2]" + tag and error.received_value is None
        assert (error.bt, error.field_name) == RULE_DETAILS[rule_id][:2]
        assert _scope_of(rule_id, model) == EVALUATED
    # Ventilation du total de TVA d'une ligne de facture : même contrôle, emplacement réel.
    of_line = _with_tax(_tax_total("40.00", _subtotal()), _line_total("0.00", _subtotal(None, "0.00", None, None)))
    for rule_id in ("BR-45", "BR-47", "BR-48"):
        (error,) = CHECKS[rule_id](of_line)
        assert error.xml_tag.startswith(LINE_TAX_TOTAL + "/cac:TaxSubtotal/") and error.line == 68
    # Deux totaux de TVA de niveau document : chaque ventilation de chacun, désignée sans ambiguïté.
    two = _with_tax(_tax_total("40.00", _subtotal(), path=TAX_TOTAL + "[1]"),
                    _tax_total("44.00", _subtotal(None), path=TAX_TOTAL + "[2]", line=80))
    (error,) = CHECKS["BR-45"](two)
    assert error.xml_tag == TAX_TOTAL + "[2]/cac:TaxSubtotal/cbc:TaxableAmount"
    assert error.message == "La base imposable est absente de la ventilation de TVA n° 1 du total de TVA n° 2."
    # Plusieurs ventilations fautives : une violation par ventilation.
    several = _with_tax(_tax_total("40.00", _subtotal(None), _subtotal(None)), _line_total("0.00", _subtotal(None)))
    assert _ids(CHECKS["BR-45"](several)) == ["BR-45"] * 3


@pytest.mark.parametrize("code, percent, scheme, violated", [
    # (code de catégorie, taux, régime) -> règles violées parmi BR-47 et BR-48
    ("S", "20", "VAT", []), ("E", "0", "VAT", []),
    (None, "20", "VAT", ["BR-47"]),                   # cbc:ID absent
    ("", "20", "VAT", []),                            # cbc:ID présent mais vide : l'élément existe
    ("S", None, "VAT", ["BR-48"]),                    # taux absent
    ("O", None, "VAT", []), (" O ", None, "VAT", []),             # catégorie O : dispensée de taux
    ("o", None, "VAT", ["BR-48"]),                    # le code est comparé tel quel : « o » n'est pas « O »
    ("", None, "VAT", ["BR-48"]), (None, None, "VAT", ["BR-47", "BR-48"]),
    ("S", "20", "GST", ["BR-47", "BR-48"]),           # catégorie hors du régime de la TVA
    ("S", "20", None, ["BR-47", "BR-48"]), ("S", "20", "", ["BR-47", "BR-48"]),
    ("S", "20", "vat", []), ("S", "20", " Vat ", []),             # régime : majuscules et espaces XML ignorés
    ("O", None, "GST", ["BR-47", "BR-48"]),           # hors régime : la dispense de la catégorie O ne joue pas
])
def test_br_47_and_br_48_existence_content_and_tax_scheme(code, percent, scheme, violated):
    model = _one(code=code, percent=percent, scheme=scheme, tax="0.00")
    assert _ids(CHECKS["BR-47"](model) + CHECKS["BR-48"](model)) == violated
    for error in CHECKS["BR-47"](model) + CHECKS["BR-48"](model):
        # Hors régime de la TVA : le régime déclaré est publié ; élément absent : rien à publier.
        assert error.received_value == (scheme if not (scheme or "").strip().upper() == "VAT" else None)


def test_br_45_is_about_the_existence_of_the_taxable_amount_only():
    for raw in ("0", "0.00", "-200.00", "200.004"):
        assert CHECKS["BR-45"](_one(taxable=raw, tax="0.00", percent="0")) == []
    assert _ids(CHECKS["BR-45"](_one(taxable=None, tax="0.00", percent="0"))) == ["BR-45"]


def test_breakdown_presence_rules_three_scope_states_and_undetermined_precondition():
    # Non applicable : aucune ventilation dans tout le document (un total sans ventilation ne suffit pas).
    without = _with_tax(_tax_total("40.00"))
    none = _with_tax()
    for rule_id in ("BR-45", "BR-47", "BR-48"):
        for model in (without, none):
            assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == NOT_APPLICABLE
        # Évaluée dès qu'une ventilation existe, même portée par une ligne seulement.
        assert _scope_of(rule_id, _with_tax(_tax_total("40.00"), _line_total("0.00", _subtotal()))) == EVALUATED
        # Totaux de TVA non déterminés par le parser : précondition indisponible, jamais une violation.
        with pytest.raises(ValueError, match="TAX_TOTALS_UNDETERMINED"):
            CHECKS[rule_id](_invoice(all_tax_totals=None))


def test_shared_breakdown_rules_behave_for_an_invoice_as_for_a_credit_note():
    """BR-45, BR-47, BR-48 et BR-S-09 : mêmes fonctions, mêmes textes (aucun ne nomme le document) ; seuls
    la racine de l'emplacement XML et le libellé d'une ligne dépendent du type de document."""
    def faulty(model):
        model.all_tax_totals = [
            _tax_total("50.00", _subtotal(None, "50.00"), path=model_root(model) + "/cac:TaxTotal"),
            _tax_total("0.00", _subtotal("10.00", "9.00", None, None, "GST"), document_level=False, invoice_line=1,
                       path=model_root(model) + "/cac:Line/cac:TaxTotal", line=90)]
        model.tax_totals = model.all_tax_totals[:1]
        return model

    def model_root(model):
        return "/ubl:Invoice" if isinstance(model, UblInvoice) else "/cn:CreditNote"

    invoice, credit_note = faulty(_invoice()), faulty(_credit_note())
    for rule_id in LOT3_COMMON_RULES:
        of_invoice, of_credit_note = CHECKS[rule_id](invoice), CN_CHECKS[rule_id](credit_note)
        assert of_invoice and len(of_invoice) == len(of_credit_note), rule_id
        for mine, theirs in zip(of_invoice, of_credit_note):
            assert mine.message == theirs.message.replace("ligne d'avoir", "ligne de facture")
            assert mine.recommendation == theirs.recommendation
            assert (mine.bt, mine.field_name, mine.line, mine.received_value, mine.expected_value) == (
                theirs.bt, theirs.field_name, theirs.line, theirs.received_value, theirs.expected_value)
            assert mine.xml_tag == theirs.xml_tag.replace("/cn:CreditNote", "/ubl:Invoice")
    # Le libellé de la ligne est celui du type de document.
    assert "de la ligne de facture n° 1" in CHECKS["BR-47"](invoice)[-1].message
    assert "de la ligne d'avoir n° 1" in CN_CHECKS["BR-47"](credit_note)[-1].message


# ---- BR-CO-18 : au moins une ventilation dans un total de TVA de niveau document

def test_br_co_18_requires_a_breakdown_in_a_document_level_tax_total():
    assert CHECKS["BR-CO-18"](_invoice()) == []
    # Total de TVA sans ventilation.
    (error,) = CHECKS["BR-CO-18"](_with_tax(_tax_total("40.00")))
    assert (error.rule_id, error.code, error.bt, error.field_name, error.xml_tag) == (
        "BR-CO-18", "REJ_SEMAN") + RULE_DETAILS["BR-CO-18"]
    assert error.line == 66 and error.received_value is None and error.expected_value is None
    # Aucun total de TVA : violation, sans ligne inventée.
    (error,) = CHECKS["BR-CO-18"](_with_tax())
    assert error.line is None
    # Profondeur : la ventilation du total de TVA d'une ligne ne compte pas (chemin relatif à la racine).
    assert _ids(CHECKS["BR-CO-18"](_with_tax(_tax_total("40.00"), _line_total("40.00", _subtotal())))) == ["BR-CO-18"]
    assert _ids(CHECKS["BR-CO-18"](_with_tax(_line_total("40.00", _subtotal())))) == ["BR-CO-18"]
    # Plusieurs totaux de niveau document : une ventilation dans l'un d'eux suffit, où qu'il soit.
    assert CHECKS["BR-CO-18"](_with_tax(_tax_total("40.00", path=TAX_TOTAL + "[1]"),
                                        _tax_total("44.00", _subtotal(), path=TAX_TOTAL + "[2]"))) == []
    # Existence seulement : une ventilation incomplète ou d'une autre catégorie satisfait la règle.
    assert CHECKS["BR-CO-18"](_one(taxable=None, tax="0.00", code=None, percent=None, scheme=None)) == []
    # Contexte racine : la règle est toujours évaluée.
    for model in (_invoice(), _with_tax(), _with_tax(_tax_total("40.00"))):
        assert _scope_of("BR-CO-18", model) == EVALUATED


# ---- BR-CO-14 : montant total de TVA = somme des montants de TVA des ventilations, arrondie au centime

@pytest.mark.parametrize("declared, taxes, violated", [
    ("40.00", ["40.00"], False), ("40", ["40.00"], False), ("40.00", ["39.50"], True), ("40.00", ["41.00"], True),
    ("40.00", ["40.004"], False),                     # 40.004 arrondi au centime = 40.00
    ("40.00", ["40.005"], True),                      # 40.005 arrondi au centime = 40.01
    ("40.01", ["40.005"], False),
    ("40.004", ["40.004"], True),                     # seule la somme est arrondie, pas le total déclaré
    # Plusieurs ventilations : la somme est arrondie une seule fois.
    ("30.00", ["20.00", "10.00"], False), ("30.00", ["20.00", "20.00"], True),
    ("30.00", ["20.002", "10.002"], False),           # 30.004 arrondi au centime = 30.00
    ("30.00", ["20.003", "10.002"], True),            # 30.005 arrondi au centime = 30.01
    ("30.01", ["20.003", "10.002"], False),           # (un arrondi par ventilation aurait donné 30.00)
    ("0.00", ["20.00", "-20.00"], False), ("40.00", ["40.00", "0"], False),
    # Montants négatifs : signes conservés ; un demi est arrondi vers +infini.
    ("-40.00", ["-40.00"], False), ("-40.00", ["40.00"], True),
    ("-40.00", ["-40.005"], False),                   # -40.005 arrondi au centime = -40.00
    ("-40.01", ["-40.006"], False),                   # -40.006 arrondi au centime = -40.01
])
def test_br_co_14_total_vat_amount(declared, taxes, violated):
    model = _with_tax(_tax_total(declared, *[_subtotal(tax=tax) for tax in taxes]))
    errors = CHECKS["BR-CO-14"](model)
    assert _ids(errors) == (["BR-CO-14"] if violated else [])
    assert _scope_of("BR-CO-14", model) == EVALUATED
    if violated:
        error = errors[0]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-CO-14"]
        assert error.line == 66 and error.received_value == declared
        assert Decimal(error.expected_value) != Decimal(declared)
        assert Decimal(error.expected_value).as_tuple().exponent == -2      # somme arrondie au centime


def test_br_co_14_checks_each_document_level_tax_total_that_has_breakdowns():
    # Deux totaux de niveau document : chacun est comparé à ses propres ventilations.
    first = _tax_total("40.00", _subtotal(), path=TAX_TOTAL + "[1]")
    second = _tax_total("44.00", _subtotal(tax="40.00"), path=TAX_TOTAL + "[2]", line=80)
    (error,) = CHECKS["BR-CO-14"](_with_tax(first, second))
    assert (error.xml_tag, error.line, error.received_value, error.expected_value) == (
        TAX_TOTAL + "[2]/cbc:TaxAmount", 80, "44.00", "40.00")
    both = _with_tax(_tax_total("41.00", _subtotal(), path=TAX_TOTAL + "[1]"), second)
    assert [e.xml_tag for e in CHECKS["BR-CO-14"](both)] == [TAX_TOTAL + "[1]/cbc:TaxAmount", TAX_TOTAL + "[2]/cbc:TaxAmount"]
    # Un total sans ventilation satisfait l'assertion, quel que soit son montant.
    assert CHECKS["BR-CO-14"](_with_tax(_tax_total("40.00", _subtotal(), path=TAX_TOTAL + "[1]"),
                                        _tax_total("38.50", path=TAX_TOTAL + "[2]"))) == []
    # Profondeur : le total de TVA d'une ligne n'est pas visé, même incohérent.
    assert CHECKS["BR-CO-14"](_with_tax(_tax_total("40.00", _subtotal()), _line_total("99.00", _subtotal()))) == []
    # Une ventilation sans montant (impossible après le XSD) n'apporte rien à la somme, comme dans l'assertion.
    partial = _with_tax(_tax_total("40.00", _subtotal(), _subtotal(tax=None)))
    assert CHECKS["BR-CO-14"](partial) == [] and _scope_of("BR-CO-14", partial) == EVALUATED


def test_br_co_14_three_scope_states_and_absent_operand():
    # Non applicable : aucun total de TVA de niveau document ne porte de ventilation.
    for model in (_with_tax(), _with_tax(_tax_total("40.00")), _with_tax(_line_total("99.00", _subtotal()))):
        assert CHECKS["BR-CO-14"](model) == [] and _scope_of("BR-CO-14", model) == NOT_APPLICABLE
    # Opérande absent (impossible après le XSD) : l'égalité officielle est fausse — violation, sans somme publiée.
    absent = _with_tax(_tax_total(None, _subtotal()))
    (error,) = CHECKS["BR-CO-14"](absent)
    assert error.expected_value is None and error.received_value is None and _scope_of("BR-CO-14", absent) == EVALUATED
    # Non évaluable : montant présent mais illisible — ni violation, ni succès, ni exception.
    for incoherent in ("40.00", "99.00"):
        declared = _with_tax(_tax_total(incoherent, _subtotal()))
        declared.tax_totals[0].tax_amount = _unreadable()
        of_breakdown = _with_tax(_tax_total(incoherent, _subtotal()))
        of_breakdown.tax_totals[0].subtotals[0].tax_amount = _unreadable()
        for model in (declared, of_breakdown):
            assert CHECKS["BR-CO-14"](model) == [] and _scope_of("BR-CO-14", model) == UNREADABLE


# ---- BR-CO-17 : montant de TVA d'une ventilation = base imposable × taux (trois branches)

SANS_TAUX, TAUX_NUL, REGIME, ECART, OPERANDE = "sans_taux", "taux_nul", "regime", "ecart", "operande"
BR_CO_17_MARKERS = {
    ECART: "ne correspond pas à sa base imposable", TAUX_NUL: "alors que son taux de TVA est de",
    SANS_TAUX: "alors qu'aucun taux de TVA n'est indiqué", REGIME: "n'est pas rattachée au régime de la TVA",
    OPERANDE: "ne peut pas être vérifié",
}


@pytest.mark.parametrize("taxable, percent, scheme, tax, variant", [
    # --- Taux dont l'arrondi à l'entier n'est pas nul : base × taux arrondi au centime, à moins d'une unité près.
    ("200.00", "20", "VAT", "40.00", None),
    ("200.00", "20", "VAT", "40.99", None),            # 40.99 − 1 = 39.99 < 40.00
    ("200.00", "20", "VAT", "41.00", ECART),           # 41.00 − 1 = 40.00, non inférieur à 40.00
    ("200.00", "20", "VAT", "39.01", None),            # 39.01 + 1 = 40.01 > 40.00
    ("200.00", "20", "VAT", "39.00", ECART),           # 39.00 + 1 = 40.00, non supérieur à 40.00
    ("200.00", "20", "VAT", "50.00", ECART), ("200.00", "20", "VAT", "0.00", ECART),
    ("200.02", "20", "VAT", "41.00", ECART),           # 40.004 arrondi au centime = 40.00 : 40.00 n'est pas < 40.00
    ("200.03", "20", "VAT", "41.00", None),            # 40.006 arrondi au centime = 40.01 : 40.00 < 40.01 < 42.00
    ("200.00", "20.0", "VAT", "40.00", None), ("200.00", "5.5", "VAT", "11.00", None),
    ("200.00", "5.5", "VAT", "12.00", ECART),          # 12.00 − 1 = 11.00, non inférieur à 11.00
    # Valeurs absolues : le signe des montants est neutralisé.
    ("-200.00", "20", "VAT", "-40.00", None), ("-200.00", "20", "VAT", "40.00", None),
    ("200.00", "20", "VAT", "-40.00", None), ("-200.00", "20", "VAT", "-41.00", ECART),
    # Régime de la TVA : majuscules et espaces XML ignorés.
    ("200.00", "20", " vat ", "41.00", ECART), ("200.00", "20", "Vat", "40.00", None),
    # Taux 0.5 : son arrondi à l'entier vaut 1 — branche du calcul (1000.00 × 0.5 % = 5.00).
    ("1000.00", "0.5", "VAT", "5.00", None), ("1000.00", "0.5", "VAT", "0.49", ECART),
    # Taux négatif dont l'arrondi n'est pas nul : le produit est négatif, aucun montant n'est à moins d'une unité.
    ("1000.00", "-0.51", "VAT", "0.00", ECART),
    # --- Taux dont l'arrondi à l'entier est nul : le montant de TVA doit s'arrondir à zéro ; la base n'est pas lue.
    ("200.00", "0", "VAT", "0.00", None), ("200.00", "0", "VAT", "0.49", None),
    ("200.00", "0", "VAT", "0.50", TAUX_NUL),          # 0.50 s'arrondit à 1
    ("200.00", "0", "VAT", "-0.50", None),             # -0.50 s'arrondit à 0 (demi vers +infini)
    ("200.00", "0", "VAT", "-0.51", TAUX_NUL),         # -0.51 s'arrondit à -1
    ("200.00", "0.00", "VAT", "40.00", TAUX_NUL),
    ("1000.00", "0.4", "VAT", "0.40", None),           # taux 0.4 : arrondi nul — le produit (4.00) n'est pas exigé
    ("1000.00", "0.4", "VAT", "4.00", TAUX_NUL), ("1000.00", "0.49", "VAT", "0.49", None),
    ("1000.00", "-0.5", "VAT", "0.00", None),          # -0.5 s'arrondit à 0
    (None, "0", "VAT", "0.00", None),                  # base absente : cette branche ne la lit pas
    # --- Aucun taux lu (taux absent, ou catégorie hors du régime de la TVA) : montant arrondi à zéro exigé.
    ("200.00", None, "VAT", "0.00", None), ("200.00", None, "VAT", "0.49", None),
    ("200.00", None, "VAT", "5.00", SANS_TAUX), ("200.00", None, "VAT", "0.50", SANS_TAUX),
    ("200.00", "20", "GST", "40.00", REGIME),          # taux présent mais hors régime : il n'est pas lu
    ("200.00", "20", "GST", "0.00", None), ("200.00", "20", None, "40.00", REGIME),
    ("200.00", None, "GST", "5.00", REGIME), (None, None, "VAT", "0.00", None),
    # --- Opérande absent : la branche qui le lit est fausse.
    (None, "20", "VAT", "40.00", OPERANDE), ("200.00", "20", "VAT", None, OPERANDE), (None, "20", "VAT", None, OPERANDE),
    ("200.00", "0", "VAT", None, OPERANDE), ("200.00", None, "VAT", None, OPERANDE), ("200.00", "20", "GST", None, OPERANDE),
])
def test_br_co_17_category_tax_amount(taxable, percent, scheme, tax, variant):
    model = _one(taxable=taxable, tax=tax, percent=percent, scheme=scheme, amount="40.00")
    errors = CHECKS["BR-CO-17"](model)
    assert _ids(errors) == ([] if variant is None else ["BR-CO-17"])
    assert _scope_of("BR-CO-17", model) == EVALUATED
    if variant is not None:
        error = errors[0]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-CO-17"]
        assert error.line == 68 and error.received_value == tax
        assert [name for name, marker in BR_CO_17_MARKERS.items() if marker in error.message] == [variant]
        # Un montant calculé n'est publié que pour la branche qui en calcule un.
        assert (error.expected_value is not None) == (variant == ECART)


def test_br_co_17_uses_the_xpath_rounding_to_the_nearest_integer():
    """fn:round : entier le plus proche, demis vers +infini (0.5 → 1, -0.5 → 0)."""
    for value, expected in (("0.49", "0"), ("0.5", "1"), ("0.50", "1"), ("-0.5", "0"), ("-0.50", "0"), ("-0.51", "-1"),
                            ("1.5", "2"), ("-1.5", "-1"), ("0", "0"), ("20", "20"), ("0.4", "0")):
        assert cn_rules._round0(Decimal(value)) == Decimal(expected), value


def test_br_co_17_checks_every_breakdown_of_the_document_and_br_s_09_only_the_document_level_ones():
    """BR-CO-17 a pour contexte toute ventilation (celle d'un total de TVA de ligne comprise) ; BR-S-09
    seulement les ventilations de catégorie S des totaux de TVA de niveau document."""
    of_line = _with_tax(_tax_total("40.00", _subtotal()), _line_total("50.00", _subtotal(tax="50.00")))
    (error,) = CHECKS["BR-CO-17"](of_line)
    assert error.xml_tag == LINE_TAX_TOTAL + "/cac:TaxSubtotal/cbc:TaxAmount" and error.expected_value == "40.00"
    assert CHECKS["BR-S-09"](of_line) == [] and CHECKS["BR-CO-14"](of_line) == []
    # Au niveau document, une ventilation S incohérente viole les deux règles ; une ventilation d'une autre
    # catégorie ne viole que BR-CO-17.
    assert _ids(CHECKS["BR-CO-17"](_one(tax="50.00")) + CHECKS["BR-S-09"](_one(tax="50.00"))) == ["BR-CO-17", "BR-S-09"]
    other = _one(tax="50.00", code="Z")
    assert _ids(CHECKS["BR-CO-17"](other)) == ["BR-CO-17"] and CHECKS["BR-S-09"](other) == []
    # Une violation par ventilation fautive, dans l'ordre du document.
    several = _with_tax(_tax_total("40.00", _subtotal(tax="50.00"), _subtotal(), _subtotal(tax="5.00", percent=None, line=90)))
    assert [e.xml_tag for e in CHECKS["BR-CO-17"](several)] == [
        BREAKDOWN + "[1]/cbc:TaxAmount", BREAKDOWN + "[3]/cbc:TaxAmount"]


def test_br_co_17_and_br_s_09_differ_when_the_rate_rounds_to_zero():
    """Taux 0.4 % : BR-CO-17 n'exige qu'un montant de TVA arrondi à zéro ; BR-S-09 exige toujours le produit
    de la base par le taux (1000.00 × 0.4 % = 4.00), à moins d'une unité près."""
    model = _one(taxable="1000.00", tax="0.40", percent="0.4")
    assert CHECKS["BR-CO-17"](model) == []
    (error,) = CHECKS["BR-S-09"](model)
    assert error.expected_value == "4.00" and error.received_value == "0.40"
    reverse = _one(taxable="200.00", tax="0.60", percent="0")       # 0.60 − 1 < 0.00 < 0.60 + 1, mais 0.60 s'arrondit à 1
    assert _ids(CHECKS["BR-CO-17"](reverse)) == ["BR-CO-17"] and CHECKS["BR-S-09"](reverse) == []


def test_br_co_17_three_scope_states():
    # Non applicable : aucune ventilation dans le document.
    for model in (_with_tax(), _with_tax(_tax_total("40.00"))):
        assert CHECKS["BR-CO-17"](model) == [] and _scope_of("BR-CO-17", model) == NOT_APPLICABLE
    # Évaluée dès qu'une ventilation existe, même portée par une ligne seulement.
    assert _scope_of("BR-CO-17", _with_tax(_tax_total("40.00"), _line_total("40.00", _subtotal()))) == EVALUATED
    # Non évaluable : montant ou taux présent mais illisible — ni violation, ni succès, ni exception.
    for incoherent in ("40.00", "99.00"):
        tax = _one(tax=incoherent)
        tax.tax_totals[0].subtotals[0].tax_amount = _unreadable()
        taxable = _one(tax=incoherent)
        taxable.tax_totals[0].subtotals[0].taxable_amount = _unreadable()
        rate = _one(tax=incoherent)
        rate.tax_totals[0].subtotals[0].category = TaxCategory(category_id="S", percent_raw="abc", percent=None,
                                                               tax_scheme_id="VAT")
        for model in (tax, taxable, rate):
            assert CHECKS["BR-CO-17"](model) == [] and _scope_of("BR-CO-17", model) == UNREADABLE
    # Le taux d'une catégorie hors du régime de la TVA n'est pas lu : illisible, il ne change rien.
    not_read = _one(tax="0.00", scheme="GST")
    not_read.tax_totals[0].subtotals[0].category = TaxCategory(category_id="S", percent_raw="abc", percent=None,
                                                               tax_scheme_id="GST")
    assert CHECKS["BR-CO-17"](not_read) == [] and _scope_of("BR-CO-17", not_read) == EVALUATED


# ---- BR-S-09 : règle commune (ventilations de catégorie S des totaux de TVA de niveau document)

@pytest.mark.parametrize("taxable, percent, tax, violated", [
    ("200.00", "20", "40.00", False), ("200.00", "20", "40.99", False), ("200.00", "20", "41.00", True),
    ("200.00", "20", "39.01", False), ("200.00", "20", "39.00", True),
    ("-200.00", "20", "-40.00", False), ("200.00", "20", "-40.00", False),         # valeurs absolues
    ("200.00", "0", "0.99", False), ("200.00", "0", "1.00", True),                 # taux 0 : 1.00 − 1 n'est pas < 0.00
    ("1000.00", "0.4", "0.40", True),                 # 1000.00 × 0.4 % = 4.00 : 0.40 + 1 n'est pas > 4.00
    ("1000.00", "0.4", "3.01", False),
])
def test_br_s_09_standard_rated_tax_amount_on_an_invoice(taxable, percent, tax, violated):
    model = _one(taxable=taxable, tax=tax, percent=percent)
    errors = CHECKS["BR-S-09"](model)
    assert _ids(errors) == (["BR-S-09"] if violated else [])
    assert _scope_of("BR-S-09", model) == EVALUATED
    if violated:
        assert (errors[0].bt, errors[0].field_name, errors[0].xml_tag) == RULE_DETAILS["BR-S-09"]
        assert errors[0].line == 68 and errors[0].received_value == tax


def test_br_s_09_context_and_operands_on_an_invoice():
    # Contexte : catégorie S ET régime VAT, niveau document. Sinon la règle n'a pas de contexte.
    for model in (_one(code="Z", tax="99.00"), _one(code="s", tax="99.00"), _one(scheme="GST", tax="99.00"),
                  _one(code=None, tax="99.00"), _with_tax(_tax_total("40.00"), _line_total("99.00", _subtotal(tax="99.00")))):
        assert CHECKS["BR-S-09"](model) == [] and _scope_of("BR-S-09", model) == NOT_APPLICABLE
    assert _ids(CHECKS["BR-S-09"](_one(code=" S ", scheme=" vat ", tax="99.00"))) == ["BR-S-09"]
    # Chaque total de TVA de niveau document est visé.
    two = _with_tax(_tax_total("40.00", _subtotal(), path=TAX_TOTAL + "[1]"),
                    _tax_total("99.00", _subtotal(tax="99.00"), path=TAX_TOTAL + "[2]"))
    assert [e.xml_tag for e in CHECKS["BR-S-09"](two)] == [TAX_TOTAL + "[2]/cac:TaxSubtotal/cbc:TaxAmount"]
    # Opérande absent : violation, sans montant calculé (comportement de l'avoir).
    for absent in (_one(taxable=None), _one(percent=None), _one(tax=None)):
        (error,) = CHECKS["BR-S-09"](absent)
        assert error.expected_value is None
    # Montant ou taux illisible : défaillance technique, comme pour l'avoir (règle commune).
    unreadable = _one()
    unreadable.tax_totals[0].subtotals[0].tax_amount = _unreadable()
    with pytest.raises(ValueError, match="AMOUNT_UNREADABLE"):
        CHECKS["BR-S-09"](unreadable)
    rate = _one()
    rate.tax_totals[0].subtotals[0].category = TaxCategory(category_id="S", percent_raw="abc", percent=None,
                                                           tax_scheme_id="VAT")
    with pytest.raises(ValueError, match="PERCENT_UNREADABLE"):
        CHECKS["BR-S-09"](rate)


# ---- BR-S-01 : catégorie S déclarée (article, remise, charge) ⇔ ventilation de catégorie S

def _occurrence(code, scheme="VAT"):
    return TaxCategoryOccurrence(code=code, scheme=scheme, location=XmlLocation(
        path="/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory", line=95, credit_note_line=1))


def _charge(indicator="true", amount="10.00", categories=(("S", "20"),), document_level=True):
    return UblAllowanceCharge(
        charge_indicator_raw=indicator, amount=None if amount is None else _amount(amount),
        tax_categories=[_category(code, percent) for code, percent in categories],
        location=XmlLocation(path="/ubl:Invoice/cac:AllowanceCharge" if document_level
                             else "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge",
                             line=60, document_level=document_level, credit_note_line=None if document_level else 1))


def _standard(items=("S",), charges=(), breakdowns=("S",), line_breakdowns=()):
    """Facture de référence dont les catégories déclarées sont remplacées : articles (code de chaque
    cac:ClassifiedTaxCategory du document), remises et charges, ventilations de niveau document (code de
    chacune) et ventilations du total de TVA d'une ligne."""
    totals = [_tax_total("40.00", *[_subtotal(code=code) for code in breakdowns])]
    if line_breakdowns:
        totals.append(_line_total("40.00", *[_subtotal(code=code) for code in line_breakdowns]))
    model = _with_tax(*totals)
    model.classified_tax_category_codes = [_occurrence(code) for code in items]
    model.all_allowance_charges = list(charges)
    return model


ABSENTE, SANS_ORIGINE = "ne contient aucune ventilation pour cette catégorie", "ne relève de cette catégorie"


@pytest.mark.parametrize("items, charge_codes, breakdowns, outcome", [
    (["S"], [], ["S"], None), (["S", "E"], [], ["E", "S"], None),
    (["S"], [], ["Z"], ABSENTE), (["S"], [], [], ABSENTE),
    (["Z"], [], ["S"], SANS_ORIGINE), ([], [], ["S"], SANS_ORIGINE),
    (["Z"], ["S"], ["S"], None),                      # la catégorie S n'est déclarée que par une remise ou charge
    (["Z"], ["S"], ["Z"], ABSENTE), ([], ["S"], [], ABSENTE),
    (["Z"], ["Z"], ["Z"], None), ([], [], [], None),  # aucune catégorie S nulle part : rien à vérifier
    # Contenu comparé (après retrait des espaces XML) : seul « S » compte.
    ([" S "], [], ["S"], None), (["S"], [], ["\tS\n"], None),
    (["s"], [], ["S"], SANS_ORIGINE), (["SS"], [], ["S"], SANS_ORIGINE),
    ([""], [], ["S"], SANS_ORIGINE), ([None], [], ["S"], SANS_ORIGINE),            # code vide ou absent
    (["S"], [], [""], ABSENTE), (["S"], [], [None], ABSENTE),
])
def test_br_s_01_standard_rated_category_and_breakdown(items, charge_codes, breakdowns, outcome):
    model = _standard(items, [_charge(categories=((code, "20"),)) for code in charge_codes], breakdowns)
    errors = CHECKS["BR-S-01"](model)
    assert _ids(errors) == ([] if outcome is None else ["BR-S-01"])
    if outcome is not None:
        error = errors[0]
        assert outcome in error.message
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-S-01"]
        assert error.line == 66 and error.received_value is None and error.expected_value is None
    declared = "S" in [str(code).strip() for code in items + charge_codes]
    in_breakdown = "S" in [str(code).strip() for code in breakdowns]
    assert _scope_of("BR-S-01", model) == (EVALUATED if declared or in_breakdown else NOT_APPLICABLE)


def test_br_s_01_depth_tax_scheme_and_repeated_categories():
    # Profondeur : une remise ou charge de ligne compte (« // ») ; la ventilation du total de TVA d'une
    # ligne ne compte pas (chemin relatif à la racine).
    assert CHECKS["BR-S-01"](_standard(["Z"], [_charge(document_level=False)], ["S"])) == []
    assert ABSENTE in CHECKS["BR-S-01"](_standard(["S"], [], ["Z"], line_breakdowns=["S"]))[0].message
    assert CHECKS["BR-S-01"](_standard(["Z"], [], ["Z"], line_breakdowns=["S"])) == []
    # Chaque catégorie d'une remise ou charge est lue, pas seulement la première.
    second = _charge(categories=(("Z", "0"), ("S", "20")))
    assert CHECKS["BR-S-01"](_standard(["Z"], [second], ["S"])) == []
    assert ABSENTE in CHECKS["BR-S-01"](_standard(["Z"], [second], ["Z"]))[0].message
    # Une remise ou charge sans catégorie ne déclare rien.
    assert SANS_ORIGINE in CHECKS["BR-S-01"](_standard(["Z"], [_charge(categories=())], ["S"]))[0].message
    # Aucun des trois comptes ne teste le régime de taxe.
    without_scheme = _standard(["S"], [], ["S"])
    without_scheme.classified_tax_category_codes = [_occurrence("S", scheme="GST")]
    without_scheme.tax_totals[0].subtotals[0].category = _category("S", "20", "GST")
    assert CHECKS["BR-S-01"](without_scheme) == [] and _scope_of("BR-S-01", without_scheme) == EVALUATED
    # Aucun total de TVA : violation sans ligne inventée.
    none = _standard(["S"], [], [])
    none.all_tax_totals, none.tax_totals = [], []
    assert CHECKS["BR-S-01"](none)[0].line is None
    # Listes non déterminées par le parser : précondition indisponible, jamais une violation.
    with pytest.raises(ValueError, match="ALLOWANCE_CHARGES_UNDETERMINED"):
        CHECKS["BR-S-01"](_invoice(all_allowance_charges=None))
    with pytest.raises(ValueError, match="TAX_CATEGORY_CODES_UNDETERMINED"):
        CHECKS["BR-S-01"](_invoice(classified_tax_category_codes=None))


# ---- BR-S-02 : article de catégorie S → identifiant fiscal du vendeur ou de son représentant fiscal

def _scheme(company_id, scheme="VAT"):
    return UblPartyTaxScheme(company_id=company_id, tax_scheme_id=scheme)


def _identified(items=(("S", "VAT"),), seller=(), representative=()):
    """Facture de référence dont les catégories d'article (code, régime), les enregistrements fiscaux du
    vendeur et ceux du représentant fiscal (identifiant, régime) sont remplacés."""
    model = _invoice()
    model.classified_tax_category_codes = [_occurrence(code, scheme) for code, scheme in items]
    model.seller_tax_schemes = [_scheme(*entry) for entry in seller]
    model.tax_representative_tax_schemes = [_scheme(*entry) for entry in representative]
    return model


IDENTIFIANT, HORS_REGIME = "n'est indiqué", "aucun n'est rattaché au régime de la TVA"


@pytest.mark.parametrize("items, seller, representative, outcome", [
    # Identifiant du vendeur : n'importe lequel de ses enregistrements fiscaux, quel que soit le régime.
    ([("S", "VAT")], [("FR12345678901", "VAT")], [], None),
    ([("S", "VAT")], [("123", "TAX")], [], None), ([("S", "VAT")], [("123", None)], [], None),
    ([("S", "VAT")], [(None, "VAT"), ("123", "TAX")], [], None),
    ([("S", "VAT")], [("", "VAT")], [], None),        # identifiant présent mais vide : l'élément existe
    ([("S", "VAT")], [], [], IDENTIFIANT),
    ([("S", "VAT")], [(None, "VAT")], [], IDENTIFIANT),           # enregistrement fiscal sans identifiant
    # Représentant fiscal : son identifiant doit relever du régime de la TVA.
    ([("S", "VAT")], [], [("FR11122233344", "VAT")], None),
    ([("S", "VAT")], [], [("FR11122233344", " vat ")], None),
    ([("S", "VAT")], [], [("", "VAT")], None),        # élément vide : il existe
    ([("S", "VAT")], [], [("FR11122233344", "TAX")], IDENTIFIANT),
    ([("S", "VAT")], [], [("FR11122233344", None)], IDENTIFIANT),
    ([("S", "VAT")], [], [(None, "VAT")], IDENTIFIANT),
    ([("S", "VAT")], [(None, "VAT")], [("X", "TAX"), ("FR11122233344", "VAT")], None),
    # Article de catégorie S hors du régime de la TVA : l'assertion est fausse quels que soient les identifiants.
    ([("S", "GST")], [("FR12345678901", "VAT")], [], HORS_REGIME),
    ([("S", None)], [("FR12345678901", "VAT")], [("FR11122233344", "VAT")], HORS_REGIME),
    ([("S", "GST")], [], [], HORS_REGIME),
    ([("S", "GST"), ("S", "vat")], [("FR12345678901", "VAT")], [], None),          # un article S de régime VAT suffit
    ([("S", "GST"), ("S", "VAT")], [], [], IDENTIFIANT),
    # Aucun article de catégorie S : rien à vérifier, même sans aucun identifiant.
    ([("Z", "VAT")], [], [], None), ([], [], [], None), ([("s", "VAT")], [], [], None), ([(None, "VAT")], [], [], None),
    ([(" S ", "VAT")], [], [], IDENTIFIANT),          # espaces XML ignorés : c'est la catégorie S
])
def test_br_s_02_seller_tax_identifier(items, seller, representative, outcome):
    model = _identified(items, seller, representative)
    errors = CHECKS["BR-S-02"](model)
    assert _ids(errors) == ([] if outcome is None else ["BR-S-02"])
    if outcome is not None:
        error = errors[0]
        assert outcome in error.message
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-S-02"]
        assert error.line == model.seller.source_line and error.received_value is None
    standard = any((code or "").strip() == "S" for code, _scheme_id in items)
    assert _scope_of("BR-S-02", model) == (EVALUATED if standard else NOT_APPLICABLE)


def test_br_s_02_reads_what_the_parser_declares_and_never_guesses():
    # Les identifiants de TVA non vides déjà lus pour le vendeur (`seller.vat_identifiers`) ne sont pas
    # la donnée de la règle : elle lit l'existence de l'élément, dans les champs prévus pour cela.
    model = _identified(seller=[("", "VAT")])
    model.seller.vat_identifiers = []
    assert CHECKS["BR-S-02"](model) == []
    model = _identified(seller=[])
    model.seller.vat_identifiers = ["FR12345678901"]
    assert _ids(CHECKS["BR-S-02"](model)) == ["BR-S-02"]
    # Vendeur absent du modèle : violation sans ligne inventée.
    absent = _identified(seller=[])
    absent.seller = None
    assert CHECKS["BR-S-02"](absent)[0].line is None
    # Listes non déterminées par le parser : précondition indisponible, jamais une violation.
    for attribute in ("seller_tax_schemes", "tax_representative_tax_schemes"):
        with pytest.raises(ValueError, match="PARTY_TAX_SCHEMES_UNDETERMINED"):
            CHECKS["BR-S-02"](_invoice(**{attribute: None}))
    with pytest.raises(ValueError, match="TAX_CATEGORY_CODES_UNDETERMINED"):
        CHECKS["BR-S-02"](_invoice(classified_tax_category_codes=None))


# ---- BR-S-08 : base imposable d'une ventilation S = lignes + charges − remises de niveau document

def _rated_line(amount, categories=(("S", "20"),), line_id="1"):
    """Ligne de facture : montant net et catégories de TVA de l'article (code, taux)."""
    return UblInvoiceLine(line_id=line_id, line_extension_amount=None if amount is None else _amount(amount),
                          classified_tax_categories=[_category(code, percent) for code, percent in categories],
                          source_line=90)


def _base(taxable, percent="20", lines=(("200.00", (("S", "20"),)),), nested=(), charges=()):
    """Facture de référence dont la ventilation S de niveau document (base, taux), les lignes de niveau
    document, les lignes imbriquées et les remises et charges du document sont remplacées."""
    model = _one(taxable=taxable, percent=percent, tax="0.00")
    model.lines = [_rated_line(amount, categories, str(i)) for i, (amount, categories) in enumerate(lines, 1)]
    model.nested_lines = [_rated_line(amount, categories, f"N{i}") for i, (amount, categories) in enumerate(nested, 1)]
    model.all_allowance_charges = list(charges)
    return model


BASE_ECART, BASE_SANS_ORIGINE, BASE_ABSENTE = (
    "ne correspond pas au montant soumis à ce taux", "n'est soumise à ce taux", "elle est absente")
S20, S10, Z20 = (("S", "20"),), (("S", "10"),), (("Z", "20"),)


@pytest.mark.parametrize("taxable, lines, charges, outcome", [
    # Une ligne de 200.00 : la base doit s'en écarter de moins d'une unité (bornes exclues).
    ("200.00", [("200.00", S20)], [], None), ("200", [("200.00", S20)], [], None),
    ("200.99", [("200.00", S20)], [], None),           # 200.99 − 1 = 199.99 < 200.00
    ("201.00", [("200.00", S20)], [], BASE_ECART),     # 201.00 − 1 = 200.00, non inférieur à 200.00
    ("199.01", [("200.00", S20)], [], None),           # 199.01 + 1 = 200.01 > 200.00
    ("199.00", [("200.00", S20)], [], BASE_ECART),     # 199.00 + 1 = 200.00, non supérieur à 200.00
    ("203.00", [("200.00", S20)], [], BASE_ECART), ("0.00", [("200.00", S20)], [], BASE_ECART),
    # Plusieurs lignes : seules celles de catégorie S au taux de la ventilation sont additionnées.
    ("200.00", [("120.00", S20), ("80.00", S20)], [], None),
    ("120.00", [("120.00", S20), ("80.00", S10)], [], None), ("200.00", [("120.00", S20), ("80.00", S10)], [], BASE_ECART),
    ("120.00", [("120.00", S20), ("80.00", Z20)], [], None),
    ("170.00", [("200.00", S20), ("-30.00", S20)], [], None),                      # signes conservés
    ("-200.00", [("-200.00", S20)], [], None), ("-200.00", [("200.00", S20)], [], BASE_ECART),
    # Taux comparés comme des nombres.
    ("200.00", [("200.00", (("S", "20.0"),))], [], None), ("200.00", [("200.00", (("S", "20.00"),))], [], None),
    # Aucune ligne, remise ni charge de catégorie S à ce taux.
    ("200.00", [("200.00", S10)], [], BASE_SANS_ORIGINE), ("200.00", [("200.00", Z20)], [], BASE_SANS_ORIGINE),
    ("200.00", [("200.00", (("S", None),))], [], BASE_SANS_ORIGINE), ("0.00", [], [], BASE_SANS_ORIGINE),
    # Les deux prédicats d'une ligne sont indépendants : une catégorie de code S, et une catégorie à ce taux.
    ("200.00", [("200.00", (("Z", "20"), ("S", "10")))], [], None),
    ("200.00", [("200.00", (("S", "20"), ("Z", "0")))], [], None),
    ("200.00", [("200.00", (("Z", "20"), ("E", "10")))], [], BASE_SANS_ORIGINE),
    # Charges (indicateur vrai) ajoutées, remises (indicateur faux) retranchées — niveau document.
    ("175.00", [("170.00", S20)], [("true", "15.00", S20), ("false", "10.00", S20)], None),
    ("170.00", [("170.00", S20)], [("true", "15.00", S20), ("false", "10.00", S20)], BASE_ECART),
    ("175.00", [("170.00", S20)], [("1", "15.00", S20), ("0", "10.00", S20)], None),          # « 1 » / « 0 »
    ("175.00", [("170.00", S20)], [(" true ", "15.00", S20), ("false\n", "10.00", S20)], None),   # espaces XML
    ("185.00", [("170.00", S20)], [("true", "15.00", S20), ("false", "10.00", S10)], None),   # remise à un autre taux
    ("190.00", [("200.00", S20)], [("false", "10.00", S20)], None),
    ("200.00", [("200.00", S20)], [("false", "10.00", S20)], BASE_ECART),
    # La catégorie S n'est portée que par une charge de niveau document.
    ("10.00", [("200.00", Z20)], [("true", "10.00", S20)], None),
    ("210.00", [("200.00", Z20)], [("true", "10.00", S20)], BASE_ECART),
    # Seconde branche de l'assertion (lignes d'avoir : aucune dans une facture) : dès qu'une remise ou charge
    # de catégorie S à ce taux existe, la base peut aussi correspondre aux seules charges − remises.
    ("300.00", [("200.00", S20)], [("true", "100.00", S20)], None),                # première branche : 200 + 100
    ("100.00", [("200.00", S20)], [("true", "100.00", S20)], None),                # seconde branche : 100, sans la ligne
    ("100.99", [("200.00", S20)], [("true", "100.00", S20)], None),
    ("101.00", [("200.00", S20)], [("true", "100.00", S20)], BASE_ECART),
    ("200.00", [("200.00", S20)], [("true", "100.00", S20)], BASE_ECART),          # ni 300.00 ni 100.00
    ("-10.00", [("200.00", S20)], [("false", "10.00", S20)], None),                # seconde branche : − remise
    # Sans remise ni charge à ce taux, la seconde branche est fausse même si la base est proche de zéro.
    ("0.50", [("200.00", S20)], [], BASE_ECART), ("0.50", [("200.00", S20)], [("true", "100.00", S10)], BASE_ECART),
    # Base imposable absente : aucune branche ne peut être vraie.
    (None, [("200.00", S20)], [], BASE_ABSENTE), (None, [], [], BASE_ABSENTE),
])
def test_br_s_08_standard_rated_taxable_amount(taxable, lines, charges, outcome):
    model = _base(taxable, lines=lines,
                  charges=[_charge(indicator, amount, categories) for indicator, amount, categories in charges])
    errors = CHECKS["BR-S-08"](model)
    assert _ids(errors) == ([] if outcome is None else ["BR-S-08"])
    assert _scope_of("BR-S-08", model) == EVALUATED
    if outcome is not None:
        error = errors[0]
        assert outcome in error.message
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-S-08"]
        assert error.line == 68 and error.received_value == taxable
        # Un montant calculé n'est publié que lorsqu'il y a quelque chose à additionner.
        assert (error.expected_value is not None) == (outcome is BASE_ECART)


def test_br_s_08_margin_is_computed_as_the_official_assertion_writes_it():
    """« cbc:TaxableAmount - 1 » et « cbc:TaxableAmount + 1 » portent, dans l'assertion, sur la valeur non
    typée de l'élément : XPath 2.0 fait alors le calcul en virgule flottante binaire (xs:double), puis le
    résultat est converti en décimal sans arrondi. Lorsque la base s'écarte des lignes d'exactement une
    unité, le résultat dépend donc de l'erreur de représentation binaire de la base."""
    # Faits d'arithmétique binaire sur lesquels reposent les attendus ci-dessous (IEEE 754 double).
    assert Decimal(200.70 - 1) < Decimal("199.70") and Decimal(200.70 + 1) < Decimal("201.70")
    assert Decimal(200.30 - 1) > Decimal("199.30") and Decimal(200.30 + 1) > Decimal("201.30")
    assert Decimal(201.00 - 1) == Decimal("200.00") and Decimal(199.00 + 1) == Decimal("200.00")
    assert cn_rules._untyped_plus(_amount("200.70"), -1) == Decimal(200.70 - 1)
    assert cn_rules._untyped_plus(_amount("200.70"), 1) == Decimal(200.70 + 1)

    def violated(taxable, line):
        return _ids(CHECKS["BR-S-08"](_base(taxable, lines=[(line, S20)]))) == ["BR-S-08"]

    # Base 200.70 : « base − 1 » vaut un peu moins de 199.70 — la borne basse est acceptée, la borne haute refusée.
    assert not violated("200.70", "199.70") and violated("200.70", "201.70")
    # Base 200.30 : « base ± 1 » vaut un peu plus que le nombre exact — borne basse refusée, borne haute acceptée.
    assert violated("200.30", "199.30") and not violated("200.30", "201.30")
    # Base exactement représentable : les deux bornes sont refusées, comme en arithmétique décimale.
    assert violated("201.00", "200.00") and violated("199.00", "200.00")
    assert violated("200.50", "199.50") and violated("200.50", "201.50")
    # Hors de ces bornes exactes, le calcul binaire ne change rien.
    assert not violated("200.70", "199.71") and violated("200.70", "199.69")
    assert not violated("200.30", "201.29") and violated("200.30", "201.31")


def test_br_s_08_existence_reads_the_whole_document_and_sums_read_the_document_level_only():
    # Ligne imbriquée de catégorie S à ce taux : elle justifie le taux (« // »), mais n'entre pas dans la
    # somme (« ../../../ » : enfants directs de la racine).
    nested_only = _base("0.50", lines=[("200.00", Z20)], nested=[("200.00", S20)])
    assert CHECKS["BR-S-08"](nested_only) == []                    # 0.50 − 1 < 0.00 < 0.50 + 1
    (error,) = CHECKS["BR-S-08"](_base("200.00", lines=[("200.00", Z20)], nested=[("200.00", S20)]))
    assert BASE_ECART in error.message and error.expected_value == "0.00"
    (error,) = CHECKS["BR-S-08"](_base("200.00", lines=[("150.00", S20)], nested=[("50.00", S20)]))
    assert error.expected_value == "150.00"
    # Remise de ligne de catégorie S à ce taux : elle justifie le taux, sans entrer dans la somme.
    line_allowance = [_charge("false", "10.00", S20, document_level=False)]
    assert CHECKS["BR-S-08"](_base("0.50", lines=[("200.00", Z20)], charges=line_allowance)) == []
    (error,) = CHECKS["BR-S-08"](_base("190.00", lines=[("200.00", S20)], charges=line_allowance))
    assert error.expected_value == "200.00"
    # Remise sans emplacement connu (modèle construit sans parser) : traitée comme de niveau document.
    unlocated = _charge("false", "10.00", S20)
    unlocated.location = None
    assert CHECKS["BR-S-08"](_base("190.00", charges=[unlocated])) == []
    # Chaque catégorie d'une remise ou charge est lue (prédicats indépendants, comme pour une ligne).
    two_categories = [_charge("true", "10.00", (("Z", "20"), ("S", "0")))]
    assert CHECKS["BR-S-08"](_base("210.00", charges=two_categories)) == []
    # Indicateur absent (impossible après le XSD) : il n'est égal ni à vrai ni à faux — la remise ou charge
    # justifie le taux, mais n'entre dans aucune des deux sommes.
    assert CHECKS["BR-S-08"](_base("200.00", charges=[_charge(None, "10.00", S20)])) == []
    assert _ids(CHECKS["BR-S-08"](_base("210.00", charges=[_charge(None, "10.00", S20)]))) == ["BR-S-08"]
    # Indicateur présent mais qui n'est pas un booléen (impossible après le XSD), au niveau document : la
    # comparaison de l'assertion ne peut pas être évaluée — ni violation, ni succès.
    for taxable in ("200.00", "999.00"):
        not_boolean = _base(taxable, charges=[_charge("oui", "10.00", Z20)])
        assert CHECKS["BR-S-08"](not_boolean) == [] and _scope_of("BR-S-08", not_boolean) == UNREADABLE
    # Le même indicateur sur une remise de ligne n'est pas lu par les sommes : la règle reste évaluée.
    of_line = _base("200.00", charges=[_charge("oui", "10.00", S20, document_level=False)])
    assert CHECKS["BR-S-08"](of_line) == [] and _scope_of("BR-S-08", of_line) == EVALUATED
    # Une ligne sans montant net (impossible après le XSD) n'apporte rien à la somme.
    assert CHECKS["BR-S-08"](_base("200.00", lines=[("200.00", S20), (None, S20)])) == []
    # Le régime de taxe d'un article n'est pas testé par cette règle.
    without_scheme = _base("200.00")
    without_scheme.lines[0].classified_tax_categories = [_category("S", "20", "GST")]
    assert CHECKS["BR-S-08"](without_scheme) == []


def test_br_s_08_context_is_each_document_level_standard_rated_breakdown_with_a_rate():
    # Catégorie S ET régime VAT, niveau document, avec un taux : sinon la règle n'a rien à vérifier.
    incoherent = dict(taxable="999.00", tax="0.00")
    line_level = _with_tax(_tax_total("0.00"), _line_total("0.00", _subtotal("999.00", "0.00")))
    for model in (_one(code="Z", **incoherent), _one(scheme="GST", **incoherent), _one(code="s", **incoherent),
                  _one(code=None, **incoherent), _one(percent=None, **incoherent), line_level, _with_tax()):
        assert CHECKS["BR-S-08"](model) == [] and _scope_of("BR-S-08", model) == NOT_APPLICABLE
    assert _ids(CHECKS["BR-S-08"](_one(code=" S ", scheme=" vat ", **incoherent))) == ["BR-S-08"]
    # Chaque total de TVA de niveau document est visé ; une violation par ventilation fautive.
    two = _with_tax(_tax_total("0.00", _subtotal("999.00", "0.00"), path=TAX_TOTAL + "[1]"),
                    _tax_total("0.00", _subtotal("200.00", "0.00"), _subtotal("999.00", "0.00", "S", "10"),
                               path=TAX_TOTAL + "[2]"))
    assert [e.xml_tag for e in CHECKS["BR-S-08"](two)] == [
        TAX_TOTAL + "[1]/cac:TaxSubtotal/cbc:TaxableAmount", TAX_TOTAL + "[2]/cac:TaxSubtotal[2]/cbc:TaxableAmount"]
    # Plusieurs taux : chaque ventilation est comparée aux lignes de son propre taux.
    lines = [("100.00", S20), ("100.00", S10)]
    rates = _with_tax(_tax_total("0.00", _subtotal("100.00", "0.00"), _subtotal("100.00", "0.00", "S", "10")),
                      model=_base("0", lines=lines))
    assert CHECKS["BR-S-08"](rates) == []
    swapped = _with_tax(_tax_total("0.00", _subtotal("120.00", "0.00"), _subtotal("80.00", "0.00", "S", "10")),
                        model=_base("0", lines=lines))
    assert _ids(CHECKS["BR-S-08"](swapped)) == ["BR-S-08", "BR-S-08"]


def test_br_s_08_three_scope_states_and_undetermined_preconditions():
    assert _scope_of("BR-S-08", _invoice()) == EVALUATED
    assert _scope_of("BR-S-08", _one(code="Z")) == NOT_APPLICABLE
    # Non évaluable : montant ou taux présent mais illisible — ni violation, ni succès, ni exception.
    for taxable in ("200.00", "999.00"):
        base = _base(taxable)
        base.tax_totals[0].subtotals[0].taxable_amount = _unreadable()
        of_line = _base(taxable)
        of_line.lines[0].line_extension_amount = _unreadable()
        line_rate = _base(taxable)
        line_rate.lines[0].classified_tax_categories = [TaxCategory(category_id="S", percent_raw="abc", percent=None)]
        charge = _base(taxable, charges=[_charge()])
        charge.all_allowance_charges[0].amount = _unreadable()
        charge_rate = _base(taxable, charges=[_charge()])
        charge_rate.all_allowance_charges[0].tax_categories = [TaxCategory(category_id="S", percent_raw="abc")]
        for model in (base, of_line, line_rate, charge, charge_rate):
            assert CHECKS["BR-S-08"](model) == [] and _scope_of("BR-S-08", model) == UNREADABLE
    # Données non déterminées par le parser : précondition indisponible, jamais une violation.
    with pytest.raises(ValueError, match="ALLOWANCE_CHARGES_UNDETERMINED"):
        CHECKS["BR-S-08"](_invoice(all_allowance_charges=None))
    undetermined = _invoice()
    undetermined.lines[0].classified_tax_categories = None
    with pytest.raises(ValueError, match="LINE_TAX_CATEGORIES_UNDETERMINED"):
        CHECKS["BR-S-08"](undetermined)


def test_xs_boolean_reading_of_the_charge_indicator():
    for raw, expected in (("true", True), ("1", True), (" true ", True), ("false", False), ("0", False), ("\n0\t", False),
                          ("TRUE", None), ("oui", None), ("", None), (None, None), ("2", None)):
        assert cn_rules._xs_boolean(raw) is expected, raw


# ---- Les six règles nouvelles : livrées pour la facture seulement

def test_lot_3_new_rules_are_not_delivered_for_the_credit_note():
    credit_note_ids = get_ruleset(CN_RULESET).implementation_ids
    assert credit_note_ids == cn_rules.IMPLEMENTATION_IDS and len(credit_note_ids) == 30
    credit_note_rules = {rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS}
    new_functions = [CHECKS[rule_id] for rule_id in LOT3_INVOICE_ONLY_RULES]
    for rule_id in LOT3_INVOICE_ONLY_RULES:
        assert rule_id not in credit_note_rules and rule_id not in CN_CHECKS
        assert not any(i.endswith("." + rule_id) for i in credit_note_ids)
        assert not any(i.endswith("." + rule_id) for i in IMPLEMENTATION_BINDINGS if i.startswith("EN16931-CN."))
        with pytest.raises(KeyError):
            cn_rules.evaluation_scope("EN16931-CN." + rule_id, _credit_note())
    assert not any(function in new_functions for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)
    # BR-S-01, BR-S-02 et BR-S-08 lisent des données que seul le modèle de la facture porte : elles
    # refusent l'avoir (code propre) comme tout autre modèle.
    credit_note = _credit_note()
    for attribute in ("all_allowance_charges", "seller_tax_schemes", "tax_representative_tax_schemes"):
        assert not hasattr(credit_note, attribute)
    for rule_id in ("BR-S-01", "BR-S-02", "BR-S-08"):
        with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
            CHECKS[rule_id](credit_note)
        with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
            cn_rules.SHARED_SCOPES[rule_id](credit_note)
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):      # modèle du service historique
            CHECKS[rule_id](parse_ubl(str(AIFE_INVOICE)))
    # BR-CO-18, BR-CO-14 et BR-CO-17 sont écrites pour les deux types de document, comme BR-CO-16 : sur un
    # avoir cohérent, rien à dire ; sur un avoir incohérent, aucun texte n'existe (jamais une violation publiée).
    for rule_id in ("BR-CO-18", "BR-CO-14", "BR-CO-17"):
        assert CHECKS[rule_id](_credit_note()) == []
    without_breakdown = _credit_note()
    without_breakdown.tax_totals[0].subtotals = []
    incoherent = _credit_note()
    incoherent.tax_totals[0].tax_amount = _amount("999.00")
    incoherent.tax_totals[0].subtotals[0].tax_amount = _amount("555.00")
    for rule_id, model in (("BR-CO-18", without_breakdown), ("BR-CO-14", incoherent), ("BR-CO-17", incoherent)):
        with pytest.raises(mt.TemplateRenderError):
            CHECKS[rule_id](model)


def test_a_credit_note_is_not_checked_by_the_lot_3_invoice_only_rules(tmp_path):
    """Par le vrai pipeline : un avoir dont le montant total de TVA ne correspond plus à sa ventilation
    (BR-CO-14) et dont le vendeur n'a plus d'identifiant fiscal (BR-S-02) ne reçoit aucune de ces violations —
    ces règles ne sont pas dans sa composition."""
    text = (CN_FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    reference = parse_ubl_creditnote(str(CN_FIX / "cn_en16931_valide.xml"))
    (subtotal,) = reference.tax_totals[0].subtotals
    declared = subtotal.tax_amount.raw_text
    # Montant de TVA de la ventilation diminué de 0.50 : dans la marge de BR-S-09 (livrée pour l'avoir),
    # mais plus égal au montant total de TVA.
    lowered = str(Decimal(declared) - Decimal("0.50"))
    start = text.index("<cac:TaxSubtotal>")
    position = text.index(">" + declared + "</cbc:TaxAmount>", start)
    text = text[:position] + ">" + lowered + text[position + 1 + len(declared):]
    # Enregistrement fiscal du vendeur retiré.
    begin = text.index("<cac:PartyTaxScheme>")
    end = text.index("</cac:PartyTaxScheme>", begin) + len("</cac:PartyTaxScheme>")
    assert begin < text.index("</cac:AccountingSupplierParty>")
    text = text[:begin].rstrip(" ") + text[end:].lstrip("\r\n")
    path = tmp_path / "avoir_hors_lot_3.xml"
    path.write_text(text, encoding="utf-8", newline="\n")
    parsed = parse_ubl_creditnote(str(path))
    assert parsed.tax_totals[0].subtotals[0].tax_amount.raw_text == lowered
    assert parsed.tax_totals[0].tax_amount.raw_text == declared and parsed.seller.vat_identifiers == []
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.trace.xsd_status is XsdStatus.PASSED and result.trace.ruleset_used == (CN_RULESET,)
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS


def test_lots_1_and_2_do_not_read_the_data_added_to_the_invoice_model_for_lot_3():
    """Les champs ajoutés au modèle de la facture ne servent qu'aux règles du lot 3 : sans eux, les règles
    des lots 1 et 2 donnent exactement le même résultat sur chaque fixture ; seules BR-S-01, BR-S-02 et
    BR-S-08 en dépendent."""
    for name, _expected in FIXTURE_VIOLATIONS:
        model = parse_ubl_invoice(str(FIX / name))
        before = {rule_id: CHECKS[rule_id](model) for rule_id in LOT1_RULE_IDS + LOT2_RULE_IDS}
        before_scope = {rule_id: _scope_of(rule_id, model) for rule_id in LOT1_RULE_IDS + LOT2_RULE_IDS}
        model.all_allowance_charges = model.seller_tax_schemes = model.tax_representative_tax_schemes = None
        for line in model.all_lines:
            line.classified_tax_categories = None
        for rule_id in LOT1_RULE_IDS + LOT2_RULE_IDS + ("BR-45", "BR-47", "BR-48", "BR-CO-18", "BR-CO-14", "BR-CO-17",
                                                         "BR-S-09"):
            if rule_id in before:
                assert CHECKS[rule_id](model) == before[rule_id], (name, rule_id)
                assert _scope_of(rule_id, model) == before_scope[rule_id], (name, rule_id)
            else:
                CHECKS[rule_id](model)                              # aucune exception : ces règles ne les lisent pas
    with pytest.raises(DispatchError) as raised:
        dispatch_rules(_invoice(all_allowance_charges=None), _resolution(RULESET))
    assert raised.value.implementation_id == "EN16931-INV.BR-S-01"
    assert raised.value.partial.executed_rulesets == () and raised.value.partial.errors == ()


def test_lot_3_not_applicable_and_not_evaluable_rules_are_reported_and_never_counted_as_evaluated(tmp_path):
    # Article exonéré, total de TVA sans ventilation : six règles du lot 3 n'ont pas de contexte.
    result = _run("inv_r16_brco18_ventilation_absente_article_exonere.xml", tmp_path / "a")
    scope = result.report["portee_validation"]
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : les neuf règles du lot 3) : les cinq règles du lot 5 n'ont pas
    # de contexte non plus dans ce document (ni remise, ni charge, ni moyen de paiement).
    assert [d["regle"] for d in scope["detail_non_evaluees"]] == [
        "BR-45", "BR-47", "BR-48", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09",
        "BR-32", "BR-33", "BR-37", "BR-38", "BR-50"]
    assert {d["statut"] for d in scope["detail_non_evaluees"]} == {"NON_APPLICABLE"}
    # 17 jusqu'au lot 3 ; les sept règles du lot 4 ont toutes un contexte dans ce document ; aucune du lot 5.
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, 24, 24)
    assert scope["regles_non_evaluees"] == 14 and N_RULES == 38
    assert (scope["regles_en_violation"], scope["violations"]) == (1, 1) and _rules(result.report) == ["BR-CO-18"]
    # Montant illisible (impossible après le XSD) : les règles nouvelles sont non évaluables, jamais violées.
    model = _one(tax="99.00")
    model.tax_totals[0].subtotals[0].taxable_amount = _unreadable()
    assert _scope_of("BR-CO-17", model) == UNREADABLE and _scope_of("BR-S-08", model) == UNREADABLE
    assert CHECKS["BR-CO-17"](model) == [] and CHECKS["BR-S-08"](model) == []


# ============================================================
# Lot 4 — lignes de facture, totaux des remises et des charges, appelés directement sur le modèle
# ============================================================
# Les attendus de chaque table sont écrits à la main d'après l'assertion officielle (fichier source
# EN16931-UBL-validation-preprocessed.sch : lignes 139 à 141, 143 et 144 pour les règles de ligne, 63 et 64
# pour les totaux), jamais d'après le résultat du moteur. Trois distinctions y sont exercées : la profondeur (toute
# ligne du document pour les règles de ligne ; enfants directs de la racine pour les remises et charges),
# l'existence d'un élément ou d'un attribut par opposition à son contenu, et les branches de l'assertion.

# Règles de ligne livrées pour la facture (BR-24, interceptée par le contrôle de structure, n'en fait pas partie).
LINE_RULES = ("BR-21", "BR-22", "BR-23", "BR-25", "BR-26")
NBSP = " "


def _quantity(text="2", unit="C62", line=91):
    """Quantité telle que lue : texte ('' = élément vide), unité (None = attribut absent, '' = attribut vide)."""
    return Quantity(raw_text=text, value=Decimal(text) if text else None, unit_code=unit, source_line=line)


def _full_line(line_id="1", path=LINE, document_level=True, source_line=90, **overrides):
    """Ligne de facture complète (aucune règle de ligne violée), avec son emplacement ; `overrides` remplace
    un champ (None = élément absent)."""
    values = dict(
        line_id=line_id, invoiced_quantity=_quantity(), line_extension_amount=_amount("200.00"),
        item_name="Article exemple", price_amount=_amount("100.00"), classified_tax_categories=[_category()],
        source_line=source_line, location=XmlLocation(path=path, line=source_line, document_level=document_level))
    values.update(overrides)
    return UblInvoiceLine(**values)


def _nested(line_id="N1", position=None, source_line=70, **overrides):
    """Ligne de facture complète placée dans un cac:GoodsItem (pas de niveau document)."""
    path = NESTED_LINE + (f"[{position}]" if position else "")
    return _full_line(line_id, path=path, document_level=False, source_line=source_line, **overrides)


def _lined(lines, nested=()):
    """Facture de référence dont les lignes de niveau document et les lignes imbriquées sont remplacées."""
    model = _invoice()
    model.lines, model.nested_lines = list(lines), list(nested)
    return model


def test_lot_4_rules_have_no_violation_on_the_valid_invoices():
    for name in ("inv_en16931_valide.xml", "inv_en16931_multi_taux_remises_devises.xml",
                 "inv_en16931_valide_ubl_2_1.xml", "inv_r16_brs08_indicateur_de_charge_numerique.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        for rule_id in LOT4_RULE_IDS:
            assert CHECKS[rule_id](model) == [], (name, rule_id)
            assert _scope_of(rule_id, model) == EVALUATED, (name, rule_id)
    # La facture à plusieurs taux porte une remise et une charge de niveau document, et leurs deux totaux.
    multi = _multi()
    assert [(c.charge_indicator_raw, c.amount.raw_text) for c in multi.allowance_charges] == [
        ("false", "10.00"), ("true", "15.00")]
    assert (multi.monetary_total.allowance_total_amount.raw_text,
            multi.monetary_total.charge_total_amount.raw_text) == ("10.00", "15.00")
    assert len(multi.lines) == 3 and multi.nested_lines == []
    # Fixture du lot 3 aux indicateurs « 1 » et « 0 » : ses totaux (15.00 et 10.00) ne sont justes que si ces
    # indicateurs sont lus comme vrai et faux.
    numeric = parse_ubl_invoice(str(FIX / "inv_r16_brs08_indicateur_de_charge_numerique.xml"))
    assert sorted((c.charge_indicator_raw, c.amount.raw_text) for c in numeric.allowance_charges) == [
        ("0", "10.00"), ("1", "15.00")]
    assert (numeric.monetary_total.allowance_total_amount.raw_text,
            numeric.monetary_total.charge_total_amount.raw_text) == ("10.00", "15.00")


# ---- BR-21, BR-22, BR-23, BR-25 et BR-26 : chaque ligne de facture du document

@pytest.mark.parametrize("rule_id, overrides, violated", [
    # BR-21 — contenu de l'identifiant (normalize-space : seuls les espaces XML sont ignorés).
    ("BR-21", {"line_id": None}, True), ("BR-21", {"line_id": ""}, True), ("BR-21", {"line_id": " \t\r\n"}, True),
    ("BR-21", {"line_id": NBSP}, False), ("BR-21", {"line_id": "0"}, False), ("BR-21", {"line_id": "A 1"}, False),
    # BR-22 — existence de la quantité : un élément vide existe (impossible après le XSD).
    ("BR-22", {"invoiced_quantity": None}, True),
    ("BR-22", {"invoiced_quantity": Quantity(raw_text="")}, False),
    ("BR-22", {"invoiced_quantity": _quantity("0")}, False), ("BR-22", {"invoiced_quantity": _quantity("-1")}, False),
    ("BR-22", {"invoiced_quantity": _quantity(unit=None)}, False),               # l'unité relève de BR-23
    # BR-23 — existence de l'attribut unitCode : un attribut vide existe.
    ("BR-23", {"invoiced_quantity": None}, True), ("BR-23", {"invoiced_quantity": _quantity(unit=None)}, True),
    ("BR-23", {"invoiced_quantity": _quantity("", unit=None)}, True),            # élément vide, sans attribut
    ("BR-23", {"invoiced_quantity": _quantity(unit="")}, False), ("BR-23", {"invoiced_quantity": _quantity(unit=" ")}, False),
    ("BR-23", {"invoiced_quantity": _quantity(unit="C62")}, False),
    ("BR-23", {"invoiced_quantity": _quantity("")}, False),                      # élément vide, attribut présent
    # BR-25 — contenu du nom de l'article.
    ("BR-25", {"item_name": None}, True), ("BR-25", {"item_name": ""}, True), ("BR-25", {"item_name": "\n  \t"}, True),
    ("BR-25", {"item_name": NBSP}, False), ("BR-25", {"item_name": "x"}, False),
    # BR-26 — existence du prix net unitaire (un prix négatif relève d'une autre règle, hors lot).
    ("BR-26", {"price_amount": None}, True), ("BR-26", {"price_amount": _amount("0")}, False),
    ("BR-26", {"price_amount": _amount("-5.00")}, False), ("BR-26", {"price_amount": _unreadable("")}, False),
])
def test_line_rules_existence_and_content(rule_id, overrides, violated):
    model = _lined([_full_line(**overrides)])
    errors = CHECKS[rule_id](model)
    assert _ids(errors) == ([rule_id] if violated else [])
    assert _scope_of(rule_id, model) == EVALUATED
    if violated:
        (error,) = errors
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS[rule_id]
        assert error.received_value is None and error.expected_value is None
        # Ligne XML publiée : celle de la ligne de facture ; pour BR-23, celle de la quantité lorsqu'elle existe.
        quantity = model.lines[0].invoiced_quantity
        assert error.line == (91 if rule_id == "BR-23" and quantity is not None else 90)


def test_each_line_rule_reads_its_own_data_only():
    def violated(**overrides):
        model = _lined([_full_line(**overrides)])
        return [rule_id for rule_id in LINE_RULES if CHECKS[rule_id](model)]

    assert violated() == []
    assert violated(line_id="") == ["BR-21"]
    assert violated(invoiced_quantity=None) == ["BR-22", "BR-23"]    # sans quantité, l'attribut n'existe pas non plus
    assert violated(invoiced_quantity=_quantity(unit=None)) == ["BR-23"]
    # Montant net absent (impossible après le XSD) : aucune règle de ligne de la facture ne le lit.
    assert violated(line_extension_amount=None) == []
    assert violated(item_name=None) == ["BR-25"]
    assert violated(price_amount=None) == ["BR-26"]
    assert violated(line_id=None, invoiced_quantity=None, line_extension_amount=None, item_name=" ",
                    price_amount=None) == list(LINE_RULES)
    # BR-23 : deux formulations, selon que la quantité existe ou non.
    (absent,) = CHECKS["BR-23"](_lined([_full_line(invoiced_quantity=None)]))
    (without_unit,) = CHECKS["BR-23"](_lined([_full_line(invoiced_quantity=_quantity(unit=None))]))
    assert absent.message.endswith(" : la quantité elle-même est absente.")
    assert not without_unit.message.endswith("absente.") and absent.recommendation != without_unit.recommendation
    assert absent.xml_tag == without_unit.xml_tag == LINE + "/cbc:InvoicedQuantity/@unitCode"


def test_line_rules_check_every_invoice_line_of_the_document_nested_lines_included():
    """Le contexte officiel « cac:InvoiceLine » est relatif : il vise toute ligne du document. Deux lignes de
    niveau document et deux lignes imbriquées ; la seconde de chaque groupe est fautive."""
    def build(**fault):
        second, second_nested = _full_line("2", path=LINE + "[2]", source_line=110), _nested("N2", 2, source_line=80)
        for line in (second, second_nested):
            for attribute, value in fault.items():
                setattr(line, attribute, value)
        return _lined([_full_line("1", path=LINE + "[1]"), second], [_nested("N1", 1), second_nested])

    cases = (
        ("BR-21", {"line_id": ""}, "/cbc:ID"),
        ("BR-22", {"invoiced_quantity": None}, "/cbc:InvoicedQuantity"),
        ("BR-23", {"invoiced_quantity": None}, "/cbc:InvoicedQuantity/@unitCode"),
        ("BR-25", {"item_name": None}, "/cac:Item/cbc:Name"),
        ("BR-26", {"price_amount": None}, "/cac:Price/cbc:PriceAmount"),
    )
    for rule_id, fault, tag in cases:
        model = build(**fault)
        errors = CHECKS[rule_id](model)
        # Une violation par ligne fautive : la ligne de niveau document, puis la ligne imbriquée, chacune à
        # son emplacement réel. Les deux lignes complètes ne sont pas signalées.
        assert [(e.rule_id, e.xml_tag, e.line) for e in errors] == [
            (rule_id, LINE + "[2]" + tag, 110), (rule_id, NESTED_LINE + "[2]" + tag, 80)], rule_id
        assert all((e.bt, e.field_name) == RULE_DETAILS[rule_id][:2] for e in errors)
        assert _scope_of(rule_id, model) == EVALUATED
    # Seule une ligne imbriquée est fautive : la règle la voit, alors que `lines` ne la contient pas.
    only_nested = _lined([_full_line()], [_nested(price_amount=None)])
    (error,) = CHECKS["BR-26"](only_nested)
    assert error.xml_tag == NESTED_LINE + "/cac:Price/cbc:PriceAmount" and error.line == 70
    assert [line.line_id for line in only_nested.lines] == ["1"] and only_nested.get_nb_lines() == 1
    # Trois lignes fautives de niveau document : trois violations, dans l'ordre du document.
    three = _lined([_full_line(str(i), path=f"{LINE}[{i}]", source_line=90 + i, item_name=None) for i in (1, 2, 3)])
    assert [e.xml_tag for e in CHECKS["BR-25"](three)] == [f"{LINE}[{i}]/cac:Item/cbc:Name" for i in (1, 2, 3)]


def test_line_rules_scope_states():
    without = _lined([], [])
    for rule_id in LINE_RULES:
        # Non applicable : aucune ligne de facture dans tout le document (impossible après le XSD).
        assert CHECKS[rule_id](without) == [] and _scope_of(rule_id, without) == NOT_APPLICABLE
        # Évaluée dès qu'une ligne existe, même imbriquée seulement.
        assert _scope_of(rule_id, _lined([], [_nested()])) == EVALUATED
        assert _scope_of(rule_id, _lined([_full_line()])) == EVALUATED


def test_line_rules_designate_a_line_read_without_its_location():
    """Modèle construit sans parser (aucun emplacement connu) : l'emplacement d'une ligne de niveau document est
    reconstitué d'après sa position ; celui d'une ligne imbriquée reste général, sans chemin inventé."""
    model = _lined([_full_line("1", location=None, item_name=None), _full_line("2", location=None, item_name=None)],
                   [_nested("N1", location=None, item_name=None)])
    assert [e.xml_tag for e in CHECKS["BR-25"](model)] == [
        LINE + "[1]/cac:Item/cbc:Name", LINE + "[2]/cac:Item/cbc:Name",
        "/ubl:Invoice//cac:InvoiceLine/cac:Item/cbc:Name"]
    single = _lined([_full_line(location=None, item_name=None)])
    assert CHECKS["BR-25"](single)[0].xml_tag == LINE + "/cac:Item/cbc:Name"
    # Quantité dont la ligne XML n'est pas connue : BR-23 publie celle de la ligne de facture.
    unlocated = _lined([_full_line(invoiced_quantity=Quantity(raw_text="2"))])
    assert CHECKS["BR-23"](unlocated)[0].line == 90


def test_shared_line_rules_behave_for_an_invoice_as_for_a_credit_note():
    """BR-21, BR-22, BR-25 et BR-26 : mêmes fonctions pour l'avoir et la facture. Seuls dépendent du type
    de document la désignation de la ligne, la racine de l'emplacement XML, l'élément et le nom de la quantité,
    et la recommandation de BR-22 (quantité créditée / facturée)."""
    credit_note = _credit_note()
    credit_note.lines = credit_note.lines[:1]
    line = credit_note.lines[0]
    line.line_id, line.credited_quantity, line.line_extension_amount, line.item_name, line.price_amount = (
        "", None, None, None, None)
    invoice = _lined([_full_line(line_id="", invoiced_quantity=None, line_extension_amount=None, item_name=None,
                                 price_amount=None, source_line=line.source_line)])
    for rule_id in LOT4_COMMON_RULES:
        (mine,), (theirs,) = CHECKS[rule_id](invoice), CN_CHECKS[rule_id](credit_note)
        assert "ligne d'avoir n° 1" in theirs.message and "facture" not in theirs.message
        assert mine.message == theirs.message.replace("ligne d'avoir", "ligne de facture")
        assert (mine.code, mine.bt, mine.line, mine.received_value, mine.expected_value) == (
            theirs.code, theirs.bt, theirs.line, theirs.received_value, theirs.expected_value)
        assert mine.xml_tag == theirs.xml_tag.replace("/cn:CreditNote/cac:CreditNoteLine", LINE).replace(
            "cbc:CreditedQuantity", "cbc:InvoicedQuantity")
        if rule_id == "BR-22":
            assert (theirs.field_name, mine.field_name) == ("Quantité créditée", "Quantité facturée")
            assert theirs.recommendation == "Indiquez la quantité créditée sur cette ligne, puis relancez la validation."
            assert mine.recommendation == "Indiquez la quantité facturée sur cette ligne, puis relancez la validation."
        else:
            assert mine.field_name == theirs.field_name and mine.recommendation == theirs.recommendation
    # L'avoir garde sa lecture : ses lignes de niveau document (son modèle ne porte pas de ligne imbriquée).
    assert not hasattr(credit_note, "nested_lines") and not hasattr(credit_note, "all_lines")
    assert cn_rules.evaluation_scope("EN16931-CN.BR-21", credit_note) == EVALUATED
    # BR-24 reste propre à l'avoir : même lecture, même texte qu'avant ; elle refuse le modèle de la facture.
    (error,) = CN_CHECKS["BR-24"](credit_note)
    assert (error.message, error.recommendation, error.xml_tag, error.field_name) == (
        "Le montant net est absent de la ligne d'avoir n° 1.",
        "Indiquez le montant net de cette ligne, puis relancez la validation.",
        "/cn:CreditNote/cac:CreditNoteLine/cbc:LineExtensionAmount", "Montant net de ligne")
    with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):
        CN_CHECKS["BR-24"](invoice)
    assert "BR-24" not in CHECKS and "BR-24" not in cn_rules.SHARED_SCOPES
    credit_note.lines = []
    for rule_id in LOT4_COMMON_RULES + ("BR-24",):
        assert CN_CHECKS[rule_id](credit_note) == []
        assert cn_rules.evaluation_scope("EN16931-CN." + rule_id, credit_note) == NOT_APPLICABLE


# ---- BR-CO-11 et BR-CO-12 : total des remises / des charges de niveau document

# règle -> (total déclaré dans le bloc des totaux, indicateur des éléments additionnés, indicateur des autres)
ALLOWANCE_TOTAL_RULES = {
    "BR-CO-11": ("allowance_total_amount", "false", "true"),
    "BR-CO-12": ("charge_total_amount", "true", "false"),
}
T_ECART, T_SANS, T_OPERANDE = "ne correspond pas", "n'est pas nul", "ne peut pas être vérifié"


def _doc_item(indicator, amount, line=60):
    """Remise ou charge de niveau document telle que lue (indicateur ou montant None = élément absent)."""
    return AllowanceCharge(charge_indicator_raw=indicator, amount=None if amount is None else _amount(amount),
                           source_line=line)


def _summed(rule_id, declared, amounts, others=()):
    """Facture de référence dont le total déclaré de la règle et les remises et charges de niveau document sont
    remplacés : `amounts` pour les éléments que la règle additionne, `others` pour ceux de l'autre sorte."""
    attribute, indicator, other = ALLOWANCE_TOTAL_RULES[rule_id]
    model = _totals(**{attribute: declared})
    model.allowance_charges = ([_doc_item(indicator, amount) for amount in amounts]
                               + [_doc_item(other, amount) for amount in others])
    return model


ALLOWANCE_TOTAL_CASES = [
    # (total déclaré, montants des remises — ou des charges — de niveau document, cas attendu, somme attendue)
    ("10.00", ["10.00"], None, None), ("10", ["10.00"], None, None), ("10.000", ["10"], None, None),
    ("12.00", ["10.00"], T_ECART, "10.00"), ("9.99", ["10.00"], T_ECART, "10.00"),
    ("10.00", ["10.004"], None, None),                # 10.004 arrondi au centime = 10.00
    ("10.00", ["10.005"], T_ECART, "10.01"),          # 10.005 arrondi au centime = 10.01 (demi vers +infini)
    ("10.01", ["10.005"], None, None),
    ("10.004", ["10.004"], T_ECART, "10.00"),         # seule la somme est arrondie, pas le total déclaré
    # Plusieurs éléments : la somme est arrondie une seule fois.
    ("10.00", ["6.00", "4.00"], None, None), ("10.00", ["6.00", "6.00"], T_ECART, "12.00"),
    ("10.00", ["5.002", "5.002"], None, None),        # 10.004 arrondi au centime = 10.00
    ("10.00", ["5.002", "5.003"], T_ECART, "10.01"),  # 10.005 arrondi au centime = 10.01
    ("10.01", ["5.002", "5.003"], None, None),        # (un arrondi par élément aurait donné 10.00)
    ("0.00", ["10.00", "-10.00"], None, None),
    # Montants négatifs : signes conservés ; un demi est arrondi vers +infini.
    ("-10.00", ["-10.00"], None, None), ("-10.00", ["10.00"], T_ECART, "10.00"),
    ("-10.00", ["-10.005"], None, None),              # -10.005 arrondi au centime = -10.00
    ("-10.01", ["-10.006"], None, None),              # -10.006 arrondi au centime = -10.01
    # Aucun élément de niveau document : la somme vaut zéro ; un total nul la satisfait, un total non nul non.
    ("0", [], None, None), ("0.00", [], None, None), ("-0.00", [], None, None),
    ("10.00", [], T_SANS, "0.00"), ("0.004", [], T_SANS, "0.00"), ("-0.01", [], T_SANS, "0.00"),
    # Total absent : seconde branche de l'assertion, vraie seulement sans élément de niveau document.
    (None, [], None, None), (None, ["10.00"], T_OPERANDE, None), (None, ["0.00"], T_OPERANDE, None),
    (None, ["6.00", "4.00"], T_OPERANDE, None),
]


@pytest.mark.parametrize("rule_id", tuple(ALLOWANCE_TOTAL_RULES))
@pytest.mark.parametrize("declared, amounts, outcome, expected", ALLOWANCE_TOTAL_CASES)
def test_br_co_11_and_br_co_12_document_level_totals(rule_id, declared, amounts, outcome, expected):
    model = _summed(rule_id, declared, amounts)
    errors = CHECKS[rule_id](model)
    assert _ids(errors) == ([] if outcome is None else [rule_id])
    assert _scope_of(rule_id, model) == EVALUATED
    # L'autre règle ne lit ni ce total ni ces éléments.
    assert CHECKS["BR-CO-12" if rule_id == "BR-CO-11" else "BR-CO-11"](model) == []
    if outcome is not None:
        (error,) = errors
        assert [marker for marker in (T_ECART, T_SANS, T_OPERANDE) if marker in error.message] == [outcome]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS[rule_id]
        assert error.line == model.monetary_total.source_line
        # Total déclaré publié tel quel ; somme attendue publiée au centime, sauf lorsque le total manque.
        assert (error.received_value, error.expected_value) == (declared, expected)


def test_br_co_11_and_br_co_12_read_each_item_by_its_indicator():
    def both(model):
        return _ids(CHECKS["BR-CO-11"](model) + CHECKS["BR-CO-12"](model))

    def document(allowance_total, charge_total, *items):
        model = _totals(allowance_total_amount=allowance_total, charge_total_amount=charge_total)
        model.allowance_charges = [_doc_item(indicator, amount) for indicator, amount in items]
        return model

    # Une remise de 10.00 et une charge de 15.00 : chaque total est comparé aux éléments de son indicateur.
    assert both(document("10.00", "15.00", ("false", "10.00"), ("true", "15.00"))) == []
    swapped = document("15.00", "10.00", ("false", "10.00"), ("true", "15.00"))
    (allowance,), (charge,) = CHECKS["BR-CO-11"](swapped), CHECKS["BR-CO-12"](swapped)
    assert (allowance.received_value, allowance.expected_value) == ("15.00", "10.00")
    assert (charge.received_value, charge.expected_value) == ("10.00", "15.00")
    # « cbc:ChargeIndicator = false() » compare un booléen : « 0 » et « 1 » comptent, les espaces XML sont ignorés.
    for false, true in (("0", "1"), (" false ", "\ttrue\n"), ("false", "1"), ("0", "true")):
        assert both(document("10.00", "15.00", (false, "10.00"), (true, "15.00"))) == [], (false, true)
    (error,) = CHECKS["BR-CO-11"](document("12.00", None, ("0", "10.00")))
    assert error.expected_value == "10.00"                          # la remise d'indicateur « 0 » est comptée
    (error,) = CHECKS["BR-CO-12"](document(None, "17.00", ("1", "15.00")))
    assert error.expected_value == "15.00"                          # la charge d'indicateur « 1 » est comptée
    # Une charge n'est pas une remise : total des remises déclaré, seule une charge existe.
    only_charge = document("15.00", None, ("true", "15.00"))
    (error,) = CHECKS["BR-CO-11"](only_charge)
    assert T_SANS in error.message and error.expected_value == "0.00"
    (error,) = CHECKS["BR-CO-12"](only_charge)                      # et cette charge n'a pas de total des charges
    assert T_OPERANDE in error.message and error.expected_value is None and error.received_value is None
    # Indicateur absent (impossible après le XSD) : l'élément n'est ni une remise ni une charge.
    without_indicator = document(None, None, (None, "10.00"))
    assert both(without_indicator) == [] and _scope_of("BR-CO-11", without_indicator) == EVALUATED
    assert both(document("10.00", None, (None, "10.00"))) == ["BR-CO-11"]
    # Élément sans montant (impossible après le XSD) : il n'apporte rien à la somme, mais il existe.
    assert CHECKS["BR-CO-11"](_summed("BR-CO-11", "0.00", [None])) == []
    (error,) = CHECKS["BR-CO-11"](_summed("BR-CO-11", None, [None]))
    assert T_OPERANDE in error.message
    (error,) = CHECKS["BR-CO-11"](_summed("BR-CO-11", "10.00", [None, "4.00"]))
    assert T_ECART in error.message and error.expected_value == "4.00"


def test_br_co_11_and_br_co_12_read_the_document_level_items_only():
    """« ../cac:AllowanceCharge » : enfants directs de la racine (`allowance_charges` du modèle). Les remises et
    charges de ligne ne figurent que dans `all_allowance_charges` (lot 3), que ces règles ne lisent pas."""
    of_line = [_charge("false", "10.00", document_level=False), _charge("true", "15.00", document_level=False)]
    declared = _totals(allowance_total_amount="10.00", charge_total_amount="15.00")
    declared.allowance_charges, declared.all_allowance_charges = [], of_line
    (allowance,), (charge,) = CHECKS["BR-CO-11"](declared), CHECKS["BR-CO-12"](declared)
    assert T_SANS in allowance.message and T_SANS in charge.message
    absent = _totals()
    absent.allowance_charges, absent.all_allowance_charges = [], of_line
    assert CHECKS["BR-CO-11"](absent) == [] and CHECKS["BR-CO-12"](absent) == []
    absent.all_allowance_charges = None                             # liste du lot 3 non déterminée : jamais lue ici
    assert CHECKS["BR-CO-11"](absent) == [] and CHECKS["BR-CO-12"](absent) == []
    assert _scope_of("BR-CO-11", absent) == EVALUATED and _scope_of("BR-CO-12", absent) == EVALUATED
    # Par le vrai parser : une remise portée par une ligne n'entre pas dans `allowance_charges`.
    parsed = parse_ubl_invoice(str(FIX / "inv_r16_brco11_remise_de_ligne_non_comptee.xml"))
    assert parsed.allowance_charges == [] and len(parsed.all_allowance_charges) == 1
    assert parsed.lines[0].allowance_charges[0].amount.raw_text == "10.00"
    assert parsed.monetary_total.allowance_total_amount is None


def test_br_co_11_and_br_co_12_three_scope_states():
    for rule_id, (attribute, _indicator, _other) in ALLOWANCE_TOTAL_RULES.items():
        # 1. Évaluée dès que le bloc des totaux existe, avec ou sans total déclaré.
        assert _scope_of(rule_id, _invoice()) == EVALUATED
        # 2. Non applicable : pas de bloc des totaux (impossible après le XSD).
        without_total = _invoice(monetary_total=None)
        without_total.allowance_charges = [_doc_item("false", "10.00"), _doc_item("true", "10.00")]
        assert CHECKS[rule_id](without_total) == [] and _scope_of(rule_id, without_total) == NOT_APPLICABLE
        # 3. Non évaluable : total ou montant additionné illisible, ou indicateur qui n'est pas un booléen
        #    (impossibles après le XSD) — ni violation, ni succès, ni exception.
        for declared in ("10.00", "99.00"):
            unreadable_total = _summed(rule_id, declared, ["10.00"])
            setattr(unreadable_total.monetary_total, attribute, _unreadable())
            unreadable_amount = _summed(rule_id, declared, ["10.00"])
            unreadable_amount.allowance_charges[0].amount = _unreadable()
            not_boolean = _summed(rule_id, declared, ["10.00"])
            not_boolean.allowance_charges[0].charge_indicator_raw = "oui"
            for model in (unreadable_total, unreadable_amount, not_boolean):
                assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == UNREADABLE
        # Montant illisible d'un élément de l'autre sorte : cette règle ne le lit pas.
        other_kind = _summed(rule_id, "10.00", ["10.00"], others=["5.00"])
        other_kind.allowance_charges[1].amount = _unreadable()
        assert CHECKS[rule_id](other_kind) == [] and _scope_of(rule_id, other_kind) == EVALUATED


def test_lot_4_not_evaluable_rules_are_reported_and_never_counted_as_evaluated(monkeypatch, tmp_path):
    model = _invoice()
    model.allowance_charges = [_doc_item("oui", "10.00")]
    summary = summarize_rule_scope(model, dispatch_rules(model, _resolution(RULESET)))
    assert summary.not_evaluable == (("BR-CO-11", "VALEUR_ILLISIBLE"), ("BR-CO-12", "VALEUR_ILLISIBLE"))
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : aucune règle non applicable) : les cinq règles du lot 5 n'ont
    # pas de contexte dans la facture de référence (elles lisent `all_allowance_charges`, resté vide ici).
    assert summary.violated == () and summary.not_applicable == LOT5_NOT_APPLICABLE
    for rule_id in ("BR-CO-11", "BR-CO-12"):
        assert rule_id in summary.called and rule_id not in summary.evaluated

    def parser_with_a_non_boolean_indicator(filepath):
        parsed = parse_ubl_invoice(filepath)
        parsed.allowance_charges = [_doc_item("oui", "10.00")]
        return parsed

    monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice_en16931", parser_with_a_non_boolean_indicator)
    report = _run("inv_en16931_valide.xml", tmp_path).report
    scope = report["portee_validation"]
    assert _rules(report) == [] and report["code_statut"] == 250
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : les deux règles non évaluables seules) : cinq règles non applicables
    # les précèdent, 7 règles non évaluées au lieu de 2 ; 31 règles évaluées, comme avant.
    assert [(d["regle"], d["statut"], d["motif"]) for d in scope["detail_non_evaluees"]] == [
        (rule_id, "NON_APPLICABLE", "CONTEXTE_ABSENT") for rule_id in LOT5_RULE_IDS] + [
        ("BR-CO-11", "NON_EVALUABLE", "VALEUR_ILLISIBLE"), ("BR-CO-12", "NON_EVALUABLE", "VALEUR_ILLISIBLE")]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, 31, 7)
    assert "(31 règle(s) évaluée(s))" in scope["mention"]


def test_the_xsd_rejects_what_the_lot_4_rules_never_receive(monkeypatch, tmp_path):
    """Ce que le contrôle de structure arrête avant les règles du lot 4 : une ligne de facture sans montant net
    (c'est pourquoi BR-24 n'est pas livrée pour la facture), sans identifiant ou sans article ; une quantité vide ;
    un prix sans montant ; une remise sans montant ou dont l'indicateur n'est pas un booléen ; un total non
    numérique."""
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")

    def once(old, new):
        assert text.count(old) == 1, old
        return text.replace(old, new)

    amount = '    <cbc:LineExtensionAmount currencyID="EUR">200.00</cbc:LineExtensionAmount>\n    <cac:Item>\n'
    payable = '    <cbc:PayableAmount currencyID="EUR">240.00</cbc:PayableAmount>\n'
    allowance = ("  <cac:AllowanceCharge>\n    <cbc:ChargeIndicator>%s</cbc:ChargeIndicator>\n%s"
                 "  </cac:AllowanceCharge>\n  <cac:TaxTotal>\n")
    variants = {
        "ligne_sans_montant_net": once(amount, "    <cac:Item>\n"),
        "ligne_sans_identifiant": once("    <cbc:ID>1</cbc:ID>\n", ""),
        "quantite_vide": once('<cbc:InvoicedQuantity unitCode="C62">2</cbc:InvoicedQuantity>',
                              '<cbc:InvoicedQuantity unitCode="C62"></cbc:InvoicedQuantity>'),
        "prix_sans_montant": once('      <cbc:PriceAmount currencyID="EUR">100.00</cbc:PriceAmount>\n', ""),
        "remise_sans_montant": once("  <cac:TaxTotal>\n", allowance % ("false", "")),
        "indicateur_non_booleen": once(
            "  <cac:TaxTotal>\n", allowance % ("oui", '    <cbc:Amount currencyID="EUR">10.00</cbc:Amount>\n')),
        "total_des_remises_non_numerique": once(
            payable, '    <cbc:AllowanceTotalAmount currencyID="EUR">dix</cbc:AllowanceTotalAmount>\n' + payable),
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
    # BR-24 n'est donc dans aucune composition de la facture ; une ligne de niveau document comme une ligne
    # imbriquée sans montant net est rejetée de même par le contrôle de structure.
    nested = once("  <cac:TaxTotal>\n",
                  "  <cac:Delivery>\n    <cac:Shipment>\n      <cbc:ID>EXP-1</cbc:ID>\n      <cac:GoodsItem>\n"
                  "        <cac:InvoiceLine>\n          <cbc:ID>N1</cbc:ID>\n          <cac:Item>\n"
                  "            <cbc:Name>Article exemple imbrique</cbc:Name>\n          </cac:Item>\n"
                  "        </cac:InvoiceLine>\n      </cac:GoodsItem>\n    </cac:Shipment>\n  </cac:Delivery>\n"
                  "  <cac:TaxTotal>\n")
    path = tmp_path / "ligne_imbriquee_sans_montant_net.xml"
    path.write_text(nested, encoding="utf-8", newline="\n")
    result = validate_document(str(path), output_dir=str(tmp_path / "imbriquee"))
    assert result.trace.xsd_status is XsdStatus.FAILED and result.trace.rule_result is None
    assert spies.count("en16931_invoice_parser") == 0 and spies.called() == ()
    assert "BR-24" not in CHECKS and not any(i.endswith(".BR-24") for i in LOT_IMPLEMENTATION_IDS)


# ---- Les trois règles nouvelles : livrées pour la facture seulement

def test_lot_4_new_rules_are_not_delivered_for_the_credit_note():
    credit_note_ids = get_ruleset(CN_RULESET).implementation_ids
    assert credit_note_ids == cn_rules.IMPLEMENTATION_IDS and len(credit_note_ids) == 30
    credit_note_rules = {rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS}
    new_functions = [CHECKS[rule_id] for rule_id in LOT4_INVOICE_ONLY_RULES]
    for rule_id in LOT4_INVOICE_ONLY_RULES:
        assert rule_id not in credit_note_rules and rule_id not in CN_CHECKS
        assert not any(i.endswith("." + rule_id) for i in credit_note_ids)
        assert not any(i.endswith("." + rule_id) for i in IMPLEMENTATION_BINDINGS if i.startswith("EN16931-CN."))
        with pytest.raises(KeyError):
            cn_rules.evaluation_scope("EN16931-CN." + rule_id, _credit_note())
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):      # modèle du service historique
            CHECKS[rule_id](parse_ubl(str(AIFE_INVOICE)))
    assert not any(function in new_functions for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)
    # Les cinq règles de ligne de l'avoir restent dans sa composition, à leur place, avec leur portée.
    assert cn_rules.IMPLEMENTATION_IDS[14:19] == (
        "EN16931-CN.BR-21", "EN16931-CN.BR-22", "EN16931-CN.BR-24", "EN16931-CN.BR-25", "EN16931-CN.BR-26")
    # BR-23, BR-CO-11 et BR-CO-12 sont écrites pour les deux types de document, comme BR-CO-16 : sur un avoir
    # cohérent, rien à dire ; sur un avoir incohérent, aucun texte n'existe (jamais une violation publiée).
    for rule_id in LOT4_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](_credit_note()) == []
    without_unit = _credit_note()
    without_unit.lines[0].credited_quantity.unit_code = None
    incoherent = _credit_note()
    incoherent.monetary_total.allowance_total_amount = _amount("5.00")
    incoherent.monetary_total.charge_total_amount = _amount("5.00")
    incoherent.allowance_charges = []
    for rule_id, model in (("BR-23", without_unit), ("BR-CO-11", incoherent), ("BR-CO-12", incoherent)):
        with pytest.raises(mt.TemplateRenderError):
            CHECKS[rule_id](model)


def test_a_credit_note_is_not_checked_by_the_lot_4_invoice_only_rules(tmp_path):
    """Par le vrai pipeline : un avoir dont la quantité créditée n'a pas d'unité de mesure (BR-23) et qui déclare
    un total des remises sans aucune remise (BR-CO-11) ne reçoit aucune de ces violations — ces règles ne sont
    pas dans sa composition."""
    text = (CN_FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    quantity = '<cbc:CreditedQuantity unitCode="C62">2</cbc:CreditedQuantity>'
    assert text.count(quantity) == 1 and "AllowanceTotalAmount" not in text and "<cac:AllowanceCharge>" not in text
    text = text.replace(quantity, "<cbc:CreditedQuantity>2</cbc:CreditedQuantity>")
    # Total des remises de 0.004 : le total hors TVA (200.00 − 0.004, arrondi au centime) reste juste pour BR-CO-13.
    end = text.index("</cbc:TaxInclusiveAmount>") + len("</cbc:TaxInclusiveAmount>")
    text = text[:end] + '\n    <cbc:AllowanceTotalAmount currencyID="EUR">0.004</cbc:AllowanceTotalAmount>' + text[end:]
    path = tmp_path / "avoir_hors_lot_4.xml"
    path.write_text(text, encoding="utf-8", newline="\n")
    parsed = parse_ubl_creditnote(str(path))
    assert parsed.lines[0].credited_quantity.unit_code is None
    assert parsed.monetary_total.allowance_total_amount.raw_text == "0.004" and parsed.allowance_charges == []
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.trace.xsd_status is XsdStatus.PASSED and result.trace.ruleset_used == (CN_RULESET,)
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS


def test_a_nested_invoice_line_is_checked_through_the_real_pipeline(tmp_path):
    """Par le vrai pipeline, sur la fixture du lot 2 dont la ligne imbriquée n'a ni quantité ni prix : les règles
    de ligne la signalent à son emplacement réel ; la ligne de niveau document, complète, n'est pas signalée."""
    report = _run("inv_r16_brco10_ligne_imbriquee_non_comptee.xml", tmp_path).report
    line_errors = [e for e in report["erreurs"] if e["regle"] in LINE_RULES]
    assert [(e["regle"], e["balise_xml"]) for e in line_errors] == [
        ("BR-22", NESTED_LINE + "/cbc:InvoicedQuantity"), ("BR-23", NESTED_LINE + "/cbc:InvoicedQuantity/@unitCode"),
        ("BR-26", NESTED_LINE + "/cac:Price/cbc:PriceAmount")]
    assert all("placée à l'intérieur d'un autre élément (identifiant « N1 »)" in e["message"] for e in line_errors)
    scope = report["portee_validation"]
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : 33 règles appelées, toutes évaluées) : les cinq règles du lot 5
    # sont appelées et n'ont pas de contexte dans ce document.
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, 33, 5)
    assert scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS)
    assert (scope["regles_en_violation"], scope["violations"]) == (4, 4)


# ============================================================
# Lot 5 — remises et charges de niveau document, compte à créditer d'un virement, appelés directement sur le modèle
# ============================================================
# Les attendus de chaque table sont écrits à la main d'après l'assertion officielle (fichier source
# EN16931-UBL-validation-preprocessed.sch : lignes 41 et 42 pour les remises, 50 et 51 pour les charges, 190 pour
# le compte à créditer), jamais d'après le résultat du moteur. Trois distinctions y sont exercées : la profondeur
# (enfants directs de la racine pour les remises et les charges ; tout moyen de paiement du document pour BR-50),
# l'existence d'un élément par opposition à son contenu, et la lecture de l'indicateur comme un booléen.

# sorte d'élément -> (règle de la catégorie de TVA, règle du motif, indicateur de cette sorte)
ITEM_RULES = {
    "remise": ("BR-32", "BR-33", "false"),
    "charge": ("BR-37", "BR-38", "true"),
}
T_SANS_CATEGORIE, T_HORS_REGIME = "La catégorie de TVA n'est pas indiquée pour la ", " n'est pas rattachée au régime de la TVA."
S_VAT = ("S", "20", "VAT")
FAULTY = dict(categories=(), reasons=())           # ni catégorie de TVA, ni motif, ni code de motif


def _root_item(indicator="false", amount="10.00", categories=(S_VAT,), reasons=("Motif exemple",), reason_code=None,
               position=None, line=60, document_level=True, located=True):
    """Remise ou charge telle que lue : indicateur, montant, chaque catégorie de TVA (code, taux, régime ; code
    None = élément absent, '' = élément vide), chaque motif ('' = élément vide) et code de motif (None = élément
    absent). De niveau document par défaut, à l'emplacement donné par `position` ; sinon portée par la ligne."""
    path = ITEM + (f"[{position}]" if position else "") if document_level else LINE + "/cac:AllowanceCharge"
    location = XmlLocation(path=path, line=line, document_level=document_level,
                           credit_note_line=None if document_level else 1) if located else None
    return UblAllowanceCharge(
        charge_indicator_raw=indicator, amount=None if amount is None else _amount(amount),
        tax_categories=[_category(code, percent, scheme) for code, percent, scheme in categories],
        location=location, reasons=list(reasons), reason_code=reason_code)


def _itemed(*items):
    """Facture de référence dont les remises et charges de tout le document sont remplacées."""
    model = _invoice()
    model.all_allowance_charges = list(items)
    return model


def test_lot_5_rules_have_no_violation_on_the_valid_invoices():
    # Factures de référence : ni remise, ni charge, ni moyen de paiement ; les cinq règles n'ont pas de contexte.
    for name in ("inv_en16931_valide.xml", "inv_en16931_valide_ubl_2_1.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        assert model.all_allowance_charges == [] and model.payment_means == []
        for rule_id in LOT5_RULE_IDS:
            assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == NOT_APPLICABLE, (name, rule_id)
    # Facture à plusieurs taux et fixture aux indicateurs « 0 » et « 1 » : une remise et une charge de niveau
    # document, chacune avec son motif et une catégorie de TVA de régime VAT ; aucun moyen de paiement.
    for name, false, true in (("inv_en16931_multi_taux_remises_devises.xml", "false", "true"),
                              ("inv_r16_brs08_indicateur_de_charge_numerique.xml", "0", "1")):
        model = parse_ubl_invoice(str(FIX / name))
        assert [(c.charge_indicator_raw, c.reasons, c.reason_code, [(t.category_id, t.tax_scheme_id) for t in c.tax_categories])
                for c in model.all_allowance_charges] == [
            (false, ["Remise commerciale"], None, [("S", "VAT")]), (true, ["Frais de port"], None, [("S", "VAT")])]
        for rule_id in LOT5_INVOICE_ONLY_RULES:
            assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == EVALUATED, (name, rule_id)
        assert model.payment_means == []
        assert CHECKS["BR-50"](model) == [] and _scope_of("BR-50", model) == NOT_APPLICABLE


# ---- BR-32 et BR-37 : code de catégorie de TVA d'une remise, d'une charge de niveau document

CATEGORY_CASES = [
    # (catégories de TVA de l'élément, formulation attendue ou None, régime de taxe publié)
    ([S_VAT], None, None), ([("Z", "0", "VAT")], None, None),      # un code, quel qu'il soit, dans une catégorie VAT
    ([], T_SANS_CATEGORIE, None),                                  # aucune catégorie de TVA
    ([(None, "20", "VAT")], T_SANS_CATEGORIE, None),               # catégorie de régime VAT sans code
    ([("", "20", "VAT")], None, None),                             # code présent mais vide : l'élément existe
    # Régime de taxe : normalize-space(upper-case(x)) = 'VAT'.
    ([("S", "20", "vat")], None, None), ([("S", "20", " Vat\n")], None, None),
    ([("S", "20", "GST")], T_HORS_REGIME, "GST"), ([("S", "20", "VA T")], T_HORS_REGIME, "VA T"),
    ([("S", "20", "VATX")], T_HORS_REGIME, "VATX"),
    ([("S", "20", None)], T_HORS_REGIME, None),                    # régime non déclaré : aucune valeur à publier
    # Plusieurs catégories : une seule catégorie de régime VAT portant un code suffit, quel que soit son rang.
    ([("S", "20", "GST"), S_VAT], None, None), ([S_VAT, ("S", "20", "GST")], None, None),
    ([(None, "20", "VAT"), ("", "0", "VAT")], None, None),
    ([(None, "20", "VAT"), ("S", "20", "GST")], T_SANS_CATEGORIE, None),     # le seul code est hors du régime VAT
    ([(None, "20", "VAT"), (None, "0", "VAT")], T_SANS_CATEGORIE, None),
    ([("S", "20", "GST"), ("E", "0", "TAX")], T_HORS_REGIME, "GST, TAX"),
    ([("S", "20", "GST"), ("E", "0", "GST")], T_HORS_REGIME, "GST"),
    ([("S", "20", "GST"), ("E", "0", None)], T_HORS_REGIME, "GST"),
]


@pytest.mark.parametrize("noun", tuple(ITEM_RULES))
@pytest.mark.parametrize("categories, outcome, received", CATEGORY_CASES)
def test_br_32_and_br_37_vat_category_code(noun, categories, outcome, received):
    category_rule, reason_rule, indicator = ITEM_RULES[noun]
    model = _itemed(_root_item(indicator, categories=categories))
    errors = CHECKS[category_rule](model)
    assert _ids(errors) == ([] if outcome is None else [category_rule])
    assert _scope_of(category_rule, model) == EVALUATED
    # La règle du motif ne lit pas les catégories ; les règles de l'autre sorte d'élément n'ont pas de contexte.
    assert CHECKS[reason_rule](model) == [] and _scope_of(reason_rule, model) == EVALUATED
    for other in ITEM_RULES["charge" if noun == "remise" else "remise"][:2]:
        assert CHECKS[other](model) == [] and _scope_of(other, model) == NOT_APPLICABLE
    if outcome is not None:
        (error,) = errors
        assert [marker for marker in (T_SANS_CATEGORIE, T_HORS_REGIME) if marker in error.message] == [outcome]
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS[category_rule]
        # Ligne XML de la remise ou de la charge ; régime déclaré publié lorsqu'il n'est pas celui de la TVA.
        assert (error.line, error.received_value, error.expected_value) == (60, received, None)
        assert f"{noun} appliquée à l'ensemble de la facture (10.00 EUR)" in error.message


# ---- BR-33 et BR-38 : motif ou code de motif d'une remise, d'une charge de niveau document

REASON_CASES = [
    # (motifs de l'élément, code de motif, règle violée)
    (["Remise commerciale"], None, False), ([], "95", False), (["Remise commerciale"], "95", False),
    ([], None, True),                                              # ni motif ni code de motif
    # Existence : un élément présent, même vide ou fait d'espaces, satisfait la règle.
    ([""], None, False), ([], "", False), (["  "], None, False), ([], " ", False), (["", ""], None, False),
    (["", "Second motif"], None, False),
]


@pytest.mark.parametrize("noun", tuple(ITEM_RULES))
@pytest.mark.parametrize("reasons, reason_code, violated", REASON_CASES)
def test_br_33_and_br_38_reason_or_reason_code(noun, reasons, reason_code, violated):
    category_rule, reason_rule, indicator = ITEM_RULES[noun]
    model = _itemed(_root_item(indicator, reasons=reasons, reason_code=reason_code))
    errors = CHECKS[reason_rule](model)
    assert _ids(errors) == ([reason_rule] if violated else [])
    assert _scope_of(reason_rule, model) == EVALUATED
    assert CHECKS[category_rule](model) == []                       # la règle de la catégorie ne lit pas le motif
    for other in ITEM_RULES["charge" if noun == "remise" else "remise"][:2]:
        assert CHECKS[other](model) == [] and _scope_of(other, model) == NOT_APPLICABLE
    if violated:
        (error,) = errors
        assert error.message == f"Le motif de la {noun} appliquée à l'ensemble de la facture (10.00 EUR) n'est pas indiqué."
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS[reason_rule]
        assert (error.line, error.received_value, error.expected_value) == (60, None, None)


def test_lot_5_item_rules_read_each_item_by_its_indicator():
    def violated(*items):
        model = _itemed(*items)
        return [rule_id for rule_id in LOT5_INVOICE_ONLY_RULES if CHECKS[rule_id](model)]

    # « cbc:ChargeIndicator = false() » compare un booléen : « 0 » et « 1 » comptent, les espaces XML sont ignorés.
    for false in ("false", "0", " false ", "\n0\t"):
        assert violated(_root_item(false, **FAULTY)) == ["BR-32", "BR-33"], false
    for true in ("true", "1", "\ttrue\n", " 1 "):
        assert violated(_root_item(true, **FAULTY)) == ["BR-37", "BR-38"], true
    # Une remise et une charge : seules les règles de l'élément fautif, chacune pour sa donnée.
    assert violated(_root_item("false", position=1, **FAULTY), _root_item("true", position=2)) == ["BR-32", "BR-33"]
    assert violated(_root_item("false", position=1), _root_item("true", position=2, **FAULTY)) == ["BR-37", "BR-38"]
    assert violated(_root_item("false", position=1, categories=()),
                    _root_item("1", position=2, reasons=())) == ["BR-32", "BR-38"]
    assert violated(_root_item("0", position=1), _root_item("true", position=2)) == []
    # Indicateur absent (impossible après le XSD) : l'élément n'est ni une remise ni une charge.
    absent = _itemed(_root_item(None, **FAULTY))
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](absent) == [] and _scope_of(rule_id, absent) == NOT_APPLICABLE
    # Indicateur qui n'est pas un booléen (impossible après le XSD) : ni violation, ni succès, pour les quatre
    # règles — même lorsqu'une autre remise, lisible, est fautive.
    for raw in ("oui", "TRUE", "2", "vrai"):
        unreadable = _itemed(_root_item("false", position=1, **FAULTY), _root_item(raw, position=2, **FAULTY))
        for rule_id in LOT5_INVOICE_ONLY_RULES:
            assert CHECKS[rule_id](unreadable) == [] and _scope_of(rule_id, unreadable) == UNREADABLE, (raw, rule_id)


def test_lot_5_item_rules_check_every_document_level_item_and_locate_it():
    # Trois remises et une charge de niveau document, dans cet ordre : remise complète, charge sans catégorie de
    # TVA, remise sans catégorie ni motif, remise sans motif.
    model = _itemed(
        _root_item("false", "6.00", position=1, line=60), _root_item("true", "15.00", categories=(), position=2, line=70),
        _root_item("false", "4.00", position=3, line=80, **FAULTY),
        _root_item("0", "2.50", reasons=(), position=4, line=90))
    # Une violation par élément fautif, à son emplacement réel (indice parmi toutes les remises et charges).
    assert [(e.rule_id, e.xml_tag, e.line) for rule_id in LOT5_INVOICE_ONLY_RULES for e in CHECKS[rule_id](model)] == [
        ("BR-32", ITEM + "[3]/cac:TaxCategory/cbc:ID", 80),
        ("BR-33", ITEM + "[3]/cbc:AllowanceChargeReason", 80), ("BR-33", ITEM + "[4]/cbc:AllowanceChargeReason", 90),
        ("BR-37", ITEM + "[2]/cac:TaxCategory/cbc:ID", 70)]
    assert all(_scope_of(rule_id, model) == EVALUATED for rule_id in LOT5_INVOICE_ONLY_RULES)
    # Désignation : rang parmi les remises (et non parmi tous les éléments), suivi du montant déclaré ; la charge,
    # seule de sa sorte, n'a pas de rang.
    first, second = CHECKS["BR-33"](model)
    assert first.message == "Le motif de la 2e remise appliquée à l'ensemble de la facture (4.00 EUR) n'est pas indiqué."
    assert second.message == "Le motif de la 3e remise appliquée à l'ensemble de la facture (2.50 EUR) n'est pas indiqué."
    (charge,) = CHECKS["BR-37"](model)
    assert charge.message == (
        "La catégorie de TVA n'est pas indiquée pour la charge appliquée à l'ensemble de la facture (15.00 EUR).")
    # Modèle construit sans parser (aucun emplacement connu) : l'élément est tenu pour un enfant direct de la
    # racine ; son emplacement est reconstitué d'après sa position, sans ligne inventée.
    unlocated = _itemed(_root_item("true", located=False), _root_item("false", categories=(), located=False))
    (error,) = CHECKS["BR-32"](unlocated)
    assert (error.xml_tag, error.line) == (ITEM + "[2]/cac:TaxCategory/cbc:ID", None)
    (error,) = CHECKS["BR-38"](_itemed(_root_item("true", reasons=(), located=False)))
    assert (error.xml_tag, error.line) == (ITEM + "/cbc:AllowanceChargeReason", None)
    # Emplacement connu : c'est le chemin réel lu par le parser qui est publié, jamais un chemin reconstitué
    # (ici, un élément seul dans le modèle, dont le chemin réel porte l'indice 7).
    (error,) = CHECKS["BR-33"](_itemed(_root_item("false", reasons=(), position=7, line=88)))
    assert (error.xml_tag, error.line) == (ITEM + "[7]/cbc:AllowanceChargeReason", 88)
    (error,) = CHECKS["BR-32"](_itemed(_root_item("false", categories=(), position=7, line=88)))
    assert (error.xml_tag, error.line) == (ITEM + "[7]/cac:TaxCategory/cbc:ID", 88)
    # Montant absent (impossible après le XSD) : la désignation ne cite aucun montant.
    (error,) = CHECKS["BR-33"](_itemed(_root_item("false", amount=None, reasons=())))
    assert error.message == "Le motif de la remise appliquée à l'ensemble de la facture n'est pas indiqué."


def test_lot_5_item_rules_read_the_document_level_items_only():
    """Les deux contextes officiels sont absolus (« /ubl:Invoice/cac:AllowanceCharge[…] ») : seuls les enfants
    directs de la racine sont visés. Les règles lisent `all_allowance_charges` (chaque remise ou charge du
    document, avec son emplacement) et n'en retiennent que les éléments de niveau document."""
    of_line = [_root_item("false", document_level=False, **FAULTY), _root_item("true", document_level=False, **FAULTY)]
    only_lines = _itemed(*of_line)
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](only_lines) == [] and _scope_of(rule_id, only_lines) == NOT_APPLICABLE
    mixed = _itemed(_root_item("false", position=1), _root_item("true", position=2), *of_line)
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](mixed) == [] and _scope_of(rule_id, mixed) == EVALUATED
    # Indicateur illisible sur un élément de ligne : hors contexte, il ne rend pas ces règles non évaluables.
    line_unreadable = _itemed(_root_item("false"), _root_item("oui", document_level=False, **FAULTY))
    assert _scope_of("BR-32", line_unreadable) == EVALUATED and _scope_of("BR-37", line_unreadable) == NOT_APPLICABLE
    assert [rule_id for rule_id in LOT5_INVOICE_ONLY_RULES if CHECKS[rule_id](line_unreadable)] == []
    # Elles ne lisent pas `allowance_charges`, la vue de niveau document des lots 2 et 4 (qui ne porte ni chaque
    # catégorie de TVA ni l'existence du motif).
    other_view = _invoice()
    other_view.allowance_charges = [_doc_item("false", "10.00"), _doc_item("true", "15.00")]
    assert other_view.all_allowance_charges == []
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](other_view) == [] and _scope_of(rule_id, other_view) == NOT_APPLICABLE
    # Liste non déterminée par le parser : précondition indisponible, jamais une violation. BR-50 ne la lit pas.
    undetermined = _invoice(all_allowance_charges=None)
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        with pytest.raises(ValueError, match="ALLOWANCE_CHARGES_UNDETERMINED"):
            CHECKS[rule_id](undetermined)
        with pytest.raises(ValueError, match="ALLOWANCE_CHARGES_UNDETERMINED"):
            _scope_of(rule_id, undetermined)
    assert CHECKS["BR-50"](undetermined) == [] and _scope_of("BR-50", undetermined) == NOT_APPLICABLE
    # Par le vrai parser : une remise, une charge portée par la ligne, sans motif ni catégorie de TVA.
    for name, indicator in (("inv_r16_br32_br33_remise_de_ligne_non_visee.xml", "false"),
                            ("inv_r16_br37_br38_charge_de_ligne_non_visee.xml", "true")):
        parsed = parse_ubl_invoice(str(FIX / name))
        (item,) = parsed.all_allowance_charges
        assert (item.charge_indicator_raw, item.reasons, item.reason_code, item.tax_categories) == (indicator, [], None, [])
        assert item.location.path == LINE + "/cac:AllowanceCharge" and not item.location.document_level
        assert parsed.allowance_charges == []
        for rule_id in LOT5_INVOICE_ONLY_RULES:
            assert CHECKS[rule_id](parsed) == [] and _scope_of(rule_id, parsed) == NOT_APPLICABLE, (name, rule_id)


def test_lots_1_to_4_do_not_read_the_data_added_to_the_invoice_model_for_lot_5():
    """Les deux champs ajoutés à chaque remise ou charge (motifs, code de motif) ne servent qu'à BR-33 et BR-38 :
    sans eux, les 33 règles des lots 1 à 4, BR-32, BR-37 et BR-50 donnent exactement le même résultat sur chaque
    fixture."""
    others = RULE_IDS_BEFORE_LOT5 + ("BR-32", "BR-37", "BR-50")
    changed = set()
    for name, _expected in FIXTURE_VIOLATIONS:
        model = parse_ubl_invoice(str(FIX / name))
        before = {rule_id: CHECKS[rule_id](model) for rule_id in LOT_RULE_IDS}
        before_scope = {rule_id: _scope_of(rule_id, model) for rule_id in LOT_RULE_IDS}
        for item in model.all_allowance_charges:
            item.reasons, item.reason_code = [], None
        for rule_id in others:
            assert CHECKS[rule_id](model) == before[rule_id], (name, rule_id)
        for rule_id in LOT_RULE_IDS:
            assert _scope_of(rule_id, model) == before_scope[rule_id], (name, rule_id)
        changed |= {rule_id for rule_id in ("BR-33", "BR-38") if CHECKS[rule_id](model) != before[rule_id]}
    assert changed == {"BR-33", "BR-38"}


# ---- BR-50 : identifiant du compte à créditer d'un virement (règle commune à l'avoir et à la facture)

def _means(code="30", account_id="FR7630006000011234567890189", account=True, path=PAYMENT, line=70, located=True):
    """Moyen de paiement tel que lu : code brut (None = élément absent), compte à créditer présent ou non, et
    identifiant brut de ce compte (None = élément absent, '' = élément vide). Le compte est à la ligne `line + 3`."""
    location = XmlLocation(path=path, line=line, document_level=path.startswith(PAYMENT)) if located else None
    return PaymentMeans(
        code_raw=code, payee_account_present=account, payee_account_id=account_id if account else None,
        payee_account_line=line + 3 if account else None, source_line=line, location=location)


def _paid(*means):
    """Facture de référence dont les moyens de paiement de tout le document sont remplacés."""
    model = _invoice()
    model.payment_means = list(means)
    return model


BR_50_CASES = [
    # (code du moyen de paiement, compte à créditer présent, identifiant du compte, résultat attendu :
    #  None = règle satisfaite, True = règle violée, False = aucun contexte)
    ("30", True, "FR7630006000011234567890189", None), ("58", True, "x", None),
    # Contenu de l'identifiant (normalize-space : seuls les espaces XML sont ignorés).
    ("30", True, None, True), ("30", True, "", True), ("30", True, " \t\r\n", True),
    ("58", True, None, True), ("58", True, "", True),
    ("30", True, NBSP, None), ("30", True, " 0 ", None),
    # Code comparé tel qu'écrit, sans normalisation ; seuls « 30 » et « 58 » sont visés.
    ("49", True, None, False), ("31", True, None, False), (" 30", True, None, False), ("30 ", True, None, False),
    ("\n58", True, None, False), ("030", True, None, False), ("30.0", True, None, False), ("5 8", True, None, False),
    ("", True, None, False), (None, True, None, False),
    # Sans compte à créditer, la règle n'a pas de contexte.
    ("30", False, None, False), ("58", False, None, False),
]


@pytest.mark.parametrize("code, account, account_id, outcome", BR_50_CASES)
def test_br_50_payment_account_identifier_on_an_invoice(code, account, account_id, outcome):
    model = _paid(_means(code, account_id, account))
    errors = CHECKS["BR-50"](model)
    assert _ids(errors) == (["BR-50"] if outcome is True else [])
    assert _scope_of("BR-50", model) == (NOT_APPLICABLE if outcome is False else EVALUATED)
    if outcome is True:
        (error,) = errors
        assert (error.code, error.bt, error.field_name, error.xml_tag) == ("REJ_SEMAN",) + RULE_DETAILS["BR-50"]
        # Ligne XML du compte à créditer ; aucune valeur publiée pour une donnée absente ou vide.
        assert (error.line, error.received_value, error.expected_value) == (73, None, None)
        assert error.message.endswith(" pour le paiement par virement (moyen de paiement n° 1).")
    # Les règles des remises et des charges ne lisent pas les moyens de paiement.
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert CHECKS[rule_id](model) == [] and _scope_of(rule_id, model) == NOT_APPLICABLE


def test_br_50_checks_every_payment_means_of_the_document():
    """Le contexte officiel « cac:PaymentMeans[…]/cac:PayeeFinancialAccount » est relatif : il vise tout moyen de
    paiement du document, y compris un moyen de paiement placé à l'intérieur d'une remise."""
    nested = ITEM + "/cac:PaymentMeans"
    model = _paid(_means(path=PAYMENT + "[1]", line=70), _means(account_id=None, path=PAYMENT + "[2]", line=80),
                  _means("49", account_id=None, path=PAYMENT + "[3]", line=90),
                  _means("58", account_id="", path=nested, line=100))
    first, second = CHECKS["BR-50"](model)
    assert [(e.xml_tag, e.line) for e in (first, second)] == [
        (PAYMENT + "[2]" + ACCOUNT_ID, 83), (nested + ACCOUNT_ID, 103)]
    # Désignation : rang parmi tous les moyens de paiement du document.
    assert first.message.endswith("(moyen de paiement n° 2).") and second.message.endswith("(moyen de paiement n° 4).")
    assert _scope_of("BR-50", model) == EVALUATED
    # Sans emplacement connu (modèle construit sans parser) : emplacement reconstitué d'après la position.
    unlocated = _paid(_means(located=False), _means(account_id=None, located=False))
    assert CHECKS["BR-50"](unlocated)[0].xml_tag == PAYMENT + "[2]" + ACCOUNT_ID
    assert CHECKS["BR-50"](_paid(_means(account_id=None, located=False)))[0].xml_tag == PAYMENT + ACCOUNT_ID
    # Liste non déterminée par le parser : précondition indisponible, jamais une violation.
    undetermined = _invoice(payment_means=None)
    with pytest.raises(ValueError, match="PAYMENT_MEANS_UNDETERMINED"):
        CHECKS["BR-50"](undetermined)
    with pytest.raises(ValueError, match="PAYMENT_MEANS_UNDETERMINED"):
        _scope_of("BR-50", undetermined)
    # Par le vrai parser : moyen de paiement placé dans une remise, code écrit avec des espaces, identifiant blanc.
    (means,) = parse_ubl_invoice(str(FIX / "inv_r16_br50_moyen_de_paiement_imbrique.xml")).payment_means
    assert (means.code_raw, means.payee_account_present, means.payee_account_id) == ("30", True, None)
    assert means.location.path == nested and not means.location.document_level
    (spaced,) = parse_ubl_invoice(str(FIX / "inv_r16_br50_code_avec_espaces_non_vise.xml")).payment_means
    assert (spaced.code_raw, spaced.payee_account_present, spaced.payee_account_id) == (" 30 ", True, None)
    (blank,) = parse_ubl_invoice(str(FIX / "inv_r16_br50_identifiant_espaces_xml.xml")).payment_means
    assert (blank.code_raw, blank.payee_account_id) == ("30", "   ")
    (nbsp,) = parse_ubl_invoice(str(FIX / "inv_r16_br50_identifiant_espace_insecable_accepte.xml")).payment_means
    assert nbsp.payee_account_id == NBSP
    (without,) = parse_ubl_invoice(str(FIX / "inv_r16_br50_virement_sans_compte.xml")).payment_means
    assert (without.code_raw, without.payee_account_present, without.payee_account_id) == ("30", False, None)


def test_br_50_behaves_for_an_invoice_as_for_a_credit_note(monkeypatch):
    """BR-50 : même fonction pour l'avoir et la facture. Le texte ne nomme pas le document ; seuls dépendent du
    type de document la racine de l'emplacement XML et le registre qui rend le message."""
    def account_without_identifier(root):
        return PaymentMeans(code_raw="30", payee_account_present=True, payee_account_id="", payee_account_line=73,
                            source_line=70, location=XmlLocation(path=root + "/cac:PaymentMeans", line=70,
                                                                 document_level=True))

    credit_note = _credit_note()
    credit_note.payment_means = [account_without_identifier("/cn:CreditNote")]
    invoice = _paid(account_without_identifier("/ubl:Invoice"))
    (mine,), (theirs,) = CHECKS["BR-50"](invoice), CN_CHECKS["BR-50"](credit_note)
    assert (theirs.message, theirs.recommendation) == (
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 1).",
        "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation.")
    assert (mine.message, mine.recommendation) == (theirs.message, theirs.recommendation)
    assert (mine.code, mine.bt, mine.field_name, mine.line, mine.received_value, mine.expected_value) == (
        theirs.code, theirs.bt, theirs.field_name, theirs.line, theirs.received_value, theirs.expected_value)
    assert theirs.xml_tag == "/cn:CreditNote/cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID"
    assert mine.xml_tag == theirs.xml_tag.replace("/cn:CreditNote", "/ubl:Invoice") == PAYMENT + ACCOUNT_ID
    # Sans emplacement connu : l'emplacement est reconstitué sous la racine du type de document.
    credit_note.payment_means[0].location = invoice.payment_means[0].location = None
    assert CN_CHECKS["BR-50"](credit_note)[0].xml_tag == "/cn:CreditNote/cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID"
    assert CHECKS["BR-50"](invoice)[0].xml_tag == PAYMENT + ACCOUNT_ID
    # L'avoir garde sa portée, par le même prédicat ; le modèle du service historique reste refusé (code d'origine).
    assert cn_rules.evaluation_scope("EN16931-CN.BR-50", credit_note) == EVALUATED
    assert cn_rules.evaluation_scope("EN16931-CN.BR-50", _credit_note()) == NOT_APPLICABLE
    assert cn_rules.SHARED_SCOPES["BR-50"] is cn_rules._SCOPES["EN16931-CN.BR-50"]
    with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):
        CN_CHECKS["BR-50"](parse_ubl(str(AIFE_INVOICE)))
    # Chaque type de document rend son message par son propre registre (liste fermée de ses gabarits).
    rendered_by = []
    real_render = mt.TemplateRegistry.render

    def recording_render(self, template_id, values):
        rendered_by.append((self, template_id))
        return real_render(self, template_id, values)

    monkeypatch.setattr(mt.TemplateRegistry, "render", recording_render)
    assert len(CHECKS["BR-50"](invoice)) == 1 and len(CN_CHECKS["BR-50"](credit_note)) == 1
    assert [(registry is mt.EN16931_INVOICE_REGISTRY, registry is mt.EN16931_REGISTRY, template_id)
            for registry, template_id in rendered_by] == [(True, False, "en16931.BR-50"), (False, True, "en16931.BR-50")]


def test_a_credit_note_keeps_its_br_50_result_text_and_location(tmp_path):
    """Par le vrai pipeline, sur la fixture de l'avoir écrite pour BR-50 (R14) : même violation, même texte, même
    emplacement qu'avant que la règle devienne commune."""
    name = "cn_r14_br50_compte_sans_identifiant.xml"
    result = validate_document(str(CN_FIX / name), output_dir=str(tmp_path))
    (entry,) = result.report["erreurs"]
    lines = (CN_FIX / name).read_text(encoding="utf-8").split("\n")
    (account_line,) = [number for number, text in enumerate(lines, 1) if "<cac:PayeeFinancialAccount>" in text]
    assert (entry["regle"], entry["champ_bt"], entry["nom_champ"], entry["balise_xml"], entry["ligne"]) == (
        "BR-50", "BT-84", "Identifiant du compte de paiement",
        "/cn:CreditNote/cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID", account_line)
    assert (entry["message"], entry["recommandation"]) == (
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 1).",
        "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation.")
    assert result.trace.ruleset_used == (CN_RULESET,)
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS


# ---- Les quatre règles nouvelles : livrées pour la facture seulement

def test_lot_5_new_rules_are_not_delivered_for_the_credit_note():
    credit_note_ids = get_ruleset(CN_RULESET).implementation_ids
    assert credit_note_ids == cn_rules.IMPLEMENTATION_IDS and len(credit_note_ids) == 30
    credit_note_rules = {rule_id for _i, rule_id, _c, _f in cn_rules.IMPLEMENTATIONS}
    new_functions = [CHECKS[rule_id] for rule_id in LOT5_INVOICE_ONLY_RULES]
    credit_note = _credit_note()
    assert not hasattr(credit_note, "all_allowance_charges")
    for rule_id in LOT5_INVOICE_ONLY_RULES:
        assert rule_id not in credit_note_rules and rule_id not in CN_CHECKS
        assert not any(i.endswith("." + rule_id) for i in credit_note_ids)
        assert not any(i.endswith("." + rule_id) for i in IMPLEMENTATION_BINDINGS if i.startswith("EN16931-CN."))
        with pytest.raises(KeyError):
            cn_rules.evaluation_scope("EN16931-CN." + rule_id, credit_note)
        # Elles lisent des données que seul le modèle de la facture porte : elles refusent l'avoir (code propre)
        # comme tout autre modèle.
        with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
            CHECKS[rule_id](credit_note)
        with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
            cn_rules.SHARED_SCOPES[rule_id](credit_note)
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):      # modèle du service historique
            CHECKS[rule_id](parse_ubl(str(AIFE_INVOICE)))
    assert not any(function in new_functions for _i, _r, _c, function in cn_rules.IMPLEMENTATIONS)
    # Les sept règles du lot 4 de l'avoir, dont BR-50, restent dans sa composition, à leur place.
    assert cn_rules.IMPLEMENTATION_IDS[19:26] == (
        "EN16931-CN.BR-29", "EN16931-CN.BR-53", "EN16931-CN.BR-50", "EN16931-CN.UBL-SR-44", "EN16931-CN.UBL-SR-47",
        "EN16931-CN.BR-CL-16", "EN16931-CN.BR-CL-18")


def test_a_credit_note_is_not_checked_by_the_lot_5_invoice_only_rules(tmp_path):
    """Par le vrai pipeline : un avoir qui porte une remise et une charge de niveau document sans motif ni
    catégorie de TVA ne reçoit aucune violation — BR-32, BR-33, BR-37 et BR-38 ne sont pas dans sa composition.
    Les mêmes éléments, dans une facture, violent les quatre règles."""
    items = "".join(
        "  <cac:AllowanceCharge>\n    <cbc:ChargeIndicator>%s</cbc:ChargeIndicator>\n"
        '    <cbc:Amount currencyID="EUR">0.00</cbc:Amount>\n  </cac:AllowanceCharge>\n' % indicator
        for indicator in ("false", "true"))
    text = (CN_FIX / "cn_en16931_valide.xml").read_text(encoding="utf-8")
    assert text.count("  <cac:TaxTotal>\n") == 1 and "<cac:AllowanceCharge>" not in text
    path = tmp_path / "avoir_hors_lot_5.xml"
    path.write_text(text.replace("  <cac:TaxTotal>\n", items + "  <cac:TaxTotal>\n"), encoding="utf-8", newline="\n")
    parsed = parse_ubl_creditnote(str(path))
    assert [(c.charge_indicator_raw, c.amount.raw_text, c.reason, c.reason_code, c.category)
            for c in parsed.allowance_charges] == [("false", "0.00", None, None, None), ("true", "0.00", None, None, None)]
    result = validate_document(str(path), output_dir=str(tmp_path / "rapport"))
    assert result.trace.xsd_status is XsdStatus.PASSED and result.trace.ruleset_used == (CN_RULESET,)
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert result.trace.rule_result.executed_implementation_ids == cn_rules.IMPLEMENTATION_IDS
    # Dans une facture : les quatre règles du lot 5, après BR-CO-11 et BR-CO-12 (lot 4), violées elles aussi puisque
    # la remise et la charge n'ont pas de total.
    invoice_text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")
    assert invoice_text.count("  <cac:TaxTotal>\n") == 1
    invoice_path = tmp_path / "facture_meme_cas.xml"
    invoice_path.write_text(invoice_text.replace("  <cac:TaxTotal>\n", items + "  <cac:TaxTotal>\n"),
                            encoding="utf-8", newline="\n")
    report = validate_document(str(invoice_path), output_dir=str(tmp_path / "facture")).report
    assert report["xsd_status"] == "PASSED"
    assert _rules(report) == ["BR-CO-11", "BR-CO-12", "BR-32", "BR-33", "BR-37", "BR-38"]


def test_the_xsd_rejects_what_the_lot_5_rules_never_receive(monkeypatch, tmp_path):
    """Ce que le contrôle de structure arrête avant les règles du lot 5 : une remise ou une charge sans montant
    (c'est pourquoi BR-31 et BR-36 ne sont pas livrées), sans indicateur, ou dont l'indicateur n'est pas un
    booléen ; un moyen de paiement sans code, à deux codes, ou à deux comptes à créditer."""
    text = (FIX / "inv_en16931_valide.xml").read_text(encoding="utf-8")

    def once(new):
        assert text.count("  <cac:TaxTotal>\n") == 1
        return text.replace("  <cac:TaxTotal>\n", new + "  <cac:TaxTotal>\n")

    indicator = "    <cbc:ChargeIndicator>%s</cbc:ChargeIndicator>\n"
    amount = '    <cbc:Amount currencyID="EUR">0.00</cbc:Amount>\n'
    item = "  <cac:AllowanceCharge>\n%s    <cbc:AllowanceChargeReason>Motif exemple</cbc:AllowanceChargeReason>\n%s  </cac:AllowanceCharge>\n"
    code = "    <cbc:PaymentMeansCode>30</cbc:PaymentMeansCode>\n"
    account = "    <cac:PayeeFinancialAccount>\n      <cbc:ID>FR76</cbc:ID>\n    </cac:PayeeFinancialAccount>\n"
    means = "  <cac:PaymentMeans>\n%s%s  </cac:PaymentMeans>\n"
    # Témoins : les mêmes éléments, complets, passent le contrôle de structure.
    for name, content in (("temoin_remise", once(item % (indicator % "false", amount))),
                          ("temoin_moyen_de_paiement", once(means % (code, account)))):
        path = tmp_path / (name + ".xml")
        path.write_text(content, encoding="utf-8", newline="\n")
        assert validate_document(str(path), output_dir=str(tmp_path / name)).trace.xsd_status is XsdStatus.PASSED, name
    variants = {
        "remise_sans_montant": once(item % (indicator % "false", "")),               # BR-31
        "charge_sans_montant": once(item % (indicator % "true", "")),                # BR-36
        "remise_sans_indicateur": once(item % ("", amount)),
        "indicateur_non_booleen": once(item % (indicator % "oui", amount)),
        "indicateur_vide": once(item % (indicator % "", amount)),
        "moyen_de_paiement_sans_code": once(means % ("", account)),
        "moyen_de_paiement_a_deux_codes": once(means % (code + code, account)),
        "moyen_de_paiement_a_deux_comptes": once(means % (code, account + account)),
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
    # BR-31 et BR-36 ne sont donc dans aucune composition de la facture.
    for rule_id in DOCUMENT_ITEM_RULES_INTERCEPTED_BY_THE_XSD:
        assert rule_id not in CHECKS and not any(i.endswith("." + rule_id) for i in LOT_IMPLEMENTATION_IDS)


def test_lot_5_not_evaluable_rules_are_reported_and_never_counted_as_evaluated(monkeypatch, tmp_path):
    """Une remise ou charge de niveau document dont l'indicateur n'est pas un booléen (impossible après le XSD) :
    les quatre règles du lot 5 sont non évaluables, comme les règles des lots 3 et 4 qui lisent cet indicateur."""
    def with_a_non_boolean_indicator(parsed):
        parsed.allowance_charges = [_doc_item("oui", "10.00")]
        parsed.all_allowance_charges = [_root_item("oui")]
        return parsed

    not_evaluable = ("BR-S-08", "BR-CO-11", "BR-CO-12", "BR-32", "BR-33", "BR-37", "BR-38")
    model = with_a_non_boolean_indicator(_invoice())
    summary = summarize_rule_scope(model, dispatch_rules(model, _resolution(RULESET)))
    assert summary.not_evaluable == tuple((rule_id, "VALEUR_ILLISIBLE") for rule_id in not_evaluable)
    assert summary.not_applicable == (("BR-50", "CONTEXTE_ABSENT"),) and summary.violated == ()
    for rule_id in not_evaluable:
        assert rule_id in summary.called and rule_id not in summary.evaluated
    assert len(summary.evaluated) == 30

    monkeypatch.setitem(PARSER_BINDINGS, "ubl_invoice_en16931",
                        lambda filepath: with_a_non_boolean_indicator(parse_ubl_invoice(filepath)))
    report = _run("inv_en16931_valide.xml", tmp_path).report
    scope = report["portee_validation"]
    assert _rules(report) == [] and report["code_statut"] == 250
    assert [(d["regle"], d["statut"], d["motif"]) for d in scope["detail_non_evaluees"]] == [
        ("BR-50", "NON_APPLICABLE", "CONTEXTE_ABSENT")] + [
        (rule_id, "NON_EVALUABLE", "VALEUR_ILLISIBLE") for rule_id in not_evaluable]
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"],
            scope["regles_non_evaluees"]) == (38, 37, 30, 8)
    assert "(30 règle(s) évaluée(s))" in scope["mention"]


def test_lot_5_rules_through_the_real_pipeline(tmp_path):
    """Par le vrai pipeline : portée publiée et emplacements réels, sur quatre fixtures du lot."""
    # Les cinq règles violées : toutes ont un contexte, les 38 règles sont évaluées.
    report = _run("inv_r16_lot5_erreurs_multiples.xml", tmp_path / "m").report
    scope = report["portee_validation"]
    assert _rules(report) == ["BR-32", "BR-33", "BR-37", "BR-38", "BR-50"] and report["code_statut"] == 251
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"],
            scope["regles_non_evaluees"]) == (38, 38, 38, 0)
    assert (scope["regles_en_violation"], scope["violations"]) == (5, 5) and scope["detail_non_evaluees"] == []
    assert scope["mention"].startswith("5 violation(s) détectée(s) sur les 38 règle(s) évaluée(s)")
    # Virement sans compte à créditer : BR-50 n'a pas de contexte, pas plus que les règles des remises et charges.
    report = _run("inv_r16_br50_virement_sans_compte.xml", tmp_path / "v").report
    assert _rules(report) == [] and report["code_statut"] == 250
    assert report["portee_validation"]["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS)
    # Compte à créditer avec identifiant : BR-50 est évaluée et satisfaite ; les quatre autres restent sans contexte.
    report = _run("inv_r16_br50_compte_avec_identifiant.xml", tmp_path / "c").report
    scope = report["portee_validation"]
    assert _rules(report) == [] and scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_INVOICE_ONLY_RULES)
    assert (scope["regles_appelees"], scope["regles_evaluees"]) == (38, 34)
    assert "(34 règle(s) évaluée(s))" in scope["mention"]
    # Moyen de paiement placé dans une remise : signalé à son emplacement réel ; la remise, complète, ne l'est pas.
    report = _run("inv_r16_br50_moyen_de_paiement_imbrique.xml", tmp_path / "i").report
    (entry,) = report["erreurs"]
    assert (entry["regle"], entry["balise_xml"]) == ("BR-50", ITEM + "/cac:PaymentMeans" + ACCOUNT_ID)
    assert entry["message"].endswith("(moyen de paiement n° 1).")
    assert [d["regle"] for d in report["portee_validation"]["detail_non_evaluees"]] == ["BR-37", "BR-38"]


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
        # Détails techniques complets, publiés à part. Lot 3 : l'emplacement et la ligne d'une violation qui
        # ne porte pas sur la ventilation unique du total de TVA de niveau document sont dans VIOLATION_LOCATIONS.
        bt, field_name, xpath = RULE_DETAILS[rule_id]
        xpath, anchor = VIOLATION_LOCATIONS.get((name, rule_id), (xpath, RULE_LINE_ANCHOR[rule_id]))
        assert (entry["champ_bt"], entry["nom_champ"], entry["balise_xml"]) == (bt, field_name, xpath)
        assert entry["balise_xml"].startswith("/ubl:Invoice")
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
    # Lot 4 : de même, la fixture de BR-22 (quantité absente) viole aussi BR-23.
    assert set(RULE_FIXTURE) | set(ABSENT_TOTAL_FIXTURE) | set(ABSENT_QUANTITY_FIXTURE) == set(LOT_RULE_IDS)
    # Lot 5 : chacune des cinq règles du lot a une fixture où elle est seule en violation (38 règles ; 33 jusqu'au lot 4).
    assert len(RULE_FIXTURE) + len(ABSENT_TOTAL_FIXTURE) + len(ABSENT_QUANTITY_FIXTURE) == 38
    assert set(LOT5_RULE_IDS) <= set(RULE_FIXTURE)
    assert not set(RULE_FIXTURE) & set(ABSENT_TOTAL_FIXTURE)
    assert set(ABSENT_QUANTITY_FIXTURE) == {"BR-22"}
    assert set(ABSENT_TOTAL_FIXTURE) == {"BR-12", "BR-13", "BR-14"}
    table = dict(FIXTURE_VIOLATIONS)
    for rule_id, name in RULE_FIXTURE.items():
        assert table[name] == [rule_id]
    for rule_id, (name, calculations) in {**ABSENT_TOTAL_FIXTURE, **ABSENT_QUANTITY_FIXTURE}.items():
        assert table[name] == [rule_id] + calculations
    # Aucune fixture ne déclare une violation d'une règle qui n'est pas livrée pour la facture.
    assert {rule for _name, violated in FIXTURE_VIOLATIONS for rule in violated} == set(LOT_RULE_IDS)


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
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : 33 règles appelées, toutes évaluées) : les cinq règles du lot 5
    # sont appelées et n'ont pas de contexte dans ces documents.
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (N_RULES, 33, 5)
    assert scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS)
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
    # Lot 5 — attendu actualisé. Jusqu'au lot 4 : 33 règles appelées, applicables et évaluées, aucune non
    # évaluée, détail vide. Les cinq règles du lot 5 sont désormais appelées ; la facture de référence ne porte
    # ni remise ni charge de niveau document, ni moyen de paiement : elles y sont non applicables. Les 33 règles
    # évaluées, et la mention qui les compte, ne changent pas.
    assert N_RULES == 38
    assert scope == {
        "couverture": "PARTIELLE", "referentiel": "EN 16931",
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge "
                    "(33 règle(s) évaluée(s)). La conformité complète à EN 16931 n'a pas été établie."),
        "regles_appelees": 38, "regles_applicables": 33, "regles_evaluees": 33,
        "regles_non_evaluees": 5, "regles_en_violation": 0, "violations": 0,
        "detail_non_evaluees": [
            {"regle": "BR-32", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
             "explication": "l'élément concerné par la règle est absent du document"},
            {"regle": "BR-33", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
             "explication": "l'élément concerné par la règle est absent du document"},
            {"regle": "BR-37", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
             "explication": "l'élément concerné par la règle est absent du document"},
            {"regle": "BR-38", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
             "explication": "l'élément concerné par la règle est absent du document"},
            {"regle": "BR-50", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
             "explication": "l'élément concerné par la règle est absent du document"}],
    }
    assert scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["portee_validation"] == scope


def test_partial_scope_notice_with_violations(tmp_path):
    report = _run("inv_r16_lot1_erreurs_multiples.xml", tmp_path).report
    scope = report["portee_validation"]
    assert report["code_statut"] == 251 and report["compliance_status"] == "NON_COMPLIANT"
    assert scope["mention"] == (
        "5 violation(s) détectée(s) sur les 31 règle(s) évaluée(s) du périmètre actuellement pris en charge. "
        "Ce périmètre est partiel : l'absence d'autre anomalie au regard de EN 16931 n'est pas établie.")
    assert (scope["violations"], scope["regles_en_violation"]) == (5, 5)
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, 31, 31)
    # BR-08 violée (adresse du vendeur absente) → BR-09 non applicable ; BR-05 violée (devise du
    # document absente) → BR-CO-15, qui porte sur cette devise, n'a pas de contexte.
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : ces deux règles seules) : les cinq règles du lot 5, sans
    # contexte dans ce document, s'y ajoutent ; 38 règles appelées, 31 applicables et évaluées comme avant.
    assert scope["detail_non_evaluees"] == [
        {"regle": "BR-09", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
         "explication": "l'élément concerné par la règle est absent du document"},
        {"regle": "BR-CO-15", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
         "explication": "l'élément concerné par la règle est absent du document"}] + _not_applicable_details(
            *LOT5_RULE_IDS)
    assert scope["regles_non_evaluees"] == 7


def test_partial_scope_counts_not_applicable_and_not_evaluable_rules_separately(tmp_path):
    # Adresse de l'acheteur absente : BR-10 violée, BR-11 sans contexte.
    # Lot 5 — attendus actualisés dans ce test (jusqu'au lot 4 : BR-11 seule, puis BR-06 seule) : les cinq règles
    # du lot 5, sans contexte dans ces deux documents, sont signalées non applicables elles aussi.
    buyer = _run("inv_r16_br10_adresse_acheteur_absente.xml", tmp_path / "b")
    assert buyer.report["portee_validation"]["detail_non_evaluees"] == [{
        "regle": "BR-11", "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
        "explication": "l'élément concerné par la règle est absent du document"}] + _not_applicable_details(
            *LOT5_RULE_IDS)
    assert buyer.trace.rule_scope.not_applicable == (("BR-11", "CONTEXTE_ABSENT"),) + LOT5_NOT_APPLICABLE
    # Deux noms légaux du vendeur : BR-06 non évaluable, aucune violation, jamais comptée évaluée.
    result = _run("inv_r16_br06_deux_noms_legaux.xml", tmp_path / "n")
    scope = result.report["portee_validation"]
    assert _rules(result.report) == [] and result.report["code_statut"] == 250
    # Les règles non applicables sont publiées avant la règle non évaluable ; 38 règles appelées, dont 33
    # applicables (les 33 des lots 1 à 4) et 32 évaluées, comme avant ; 6 non évaluées au lieu de 1.
    assert scope["detail_non_evaluees"] == _not_applicable_details(*LOT5_RULE_IDS) + [{
        "regle": "BR-06", "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES",
        "explication": "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être "
                       "évaluée sans ambiguïté"}]
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (N_RULES, 33, 32)
    assert scope["regles_non_evaluees"] == 6 and "(32 règle(s) évaluée(s))" in scope["mention"]
    assert result.trace.rule_scope.not_evaluable == (("BR-06", "VALEURS_MULTIPLES"),)
    assert result.trace.rule_scope.not_applicable == LOT5_NOT_APPLICABLE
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
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : les 33 règles appelées étaient toutes évaluées, aucune non
    # applicable) : les cinq règles du lot 5 sont appelées et n'ont pas de contexte dans la facture de référence.
    assert summary.called == LOT_RULE_IDS and summary.evaluated == RULE_IDS_BEFORE_LOT5
    assert len(summary.called) == 38 and len(summary.evaluated) == 33
    assert summary.violated == ("BR-04",) and summary.violation_count == 1
    assert summary.not_applicable == LOT5_NOT_APPLICABLE and summary.not_evaluable == ()
    # Sur la facture à plusieurs taux (une remise et une charge de niveau document), seule BR-50 reste sans contexte.
    multi = _multi()
    multi_summary = summarize_rule_scope(multi, dispatch_rules(multi, _resolution(RULESET)))
    assert multi_summary.not_applicable == (("BR-50", "CONTEXTE_ABSENT"),) and multi_summary.violated == ()
    assert multi_summary.evaluated == tuple(rule_id for rule_id in LOT_RULE_IDS if rule_id != "BR-50")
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
    # 30 règles de l'avoir, dont 21 communes à la facture depuis le lot 4 (17 au lot 3, 13 jusqu'au lot 2) :
    # 9 restent propres à l'avoir (13 jusqu'au lot 3 : quatre règles de ligne sont devenues communes ; BR-24,
    # interceptée par le contrôle de structure pour une facture, reste propre à l'avoir).
    # Lot 5 — attendu actualisé (jusqu'au lot 4 : 9 règles, dont BR-50) : BR-50 est devenue commune ; 22 règles de
    # l'avoir sont communes à la facture, 8 lui restent propres.
    assert len(outside) == 8 and set(CREDIT_NOTE_ONLY_RULES) <= set(outside)
    assert set(outside) == set(CREDIT_NOTE_ONLY_RULES) | {"BR-24"}
    for rule_id in outside:
        with pytest.raises(TypeError, match="CREDIT_NOTE_MODEL_REQUIRED"):
            CN_CHECKS[rule_id](invoice)
    # BR-50, commune depuis le lot 5, accepte la facture : sans moyen de paiement, elle n'a rien à contrôler.
    assert invoice.payment_means == [] and CN_CHECKS["BR-50"](invoice) == []
    assert len([rule_id for rule_id in CN_CHECKS if rule_id in LOT_RULE_IDS]) == 22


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
    # BR-CL-18 : une seconde catégorie de TVA, de code X, est ajoutée à l'article (le schéma en autorise
    # plusieurs). Jusqu'au lot 2, le code S de l'unique catégorie était remplacé par X ; depuis le lot 3,
    # l'article doit rester de catégorie S pour que le document ne viole aucune règle livrée (BR-S-01, BR-S-08).
    text = once(text, "      </cac:ClassifiedTaxCategory>\n",
                "      </cac:ClassifiedTaxCategory>\n      <cac:ClassifiedTaxCategory>\n        <cbc:ID>X</cbc:ID>\n"
                "        <cbc:Percent>20</cbc:Percent>\n        <cac:TaxScheme>\n          <cbc:ID>VAT</cbc:ID>\n"
                "        </cac:TaxScheme>\n      </cac:ClassifiedTaxCategory>\n")
    path = tmp_path / "facture_hors_liste_fermee.xml"
    path.write_text(text, encoding="utf-8", newline="\n")

    # Le document porte bien les données que ces règles examineraient.
    model = parse_ubl_invoice(str(path))
    assert model.tax_currency_code == "USD" and model.period.end_date < model.period.start_date
    assert model.all_payment_means_codes == ["30", "999"] and model.all_payment_ids == ["REF-A", "REF-B"]
    assert [c.code for c in model.classified_tax_category_codes] == ["S", "X"]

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
    # R16-b — attendu actualisé (avant : … == cn_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS) : les
    # liaisons des règles Peppol de la facture suivent, et elles seules.
    from rules.profiles.peppol_bis_invoice import IMPLEMENTATION_IDS as peppol_implementation_ids
    # R18, lot 1 — attendu actualisé (avant : … == cn_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS +
    # peppol_implementation_ids) : les liaisons des règles de la facture CII D16B suivent, et elles seules.
    from rules.common.en16931_cii_invoice import IMPLEMENTATION_IDS as cii_implementation_ids
    # R20, lot 1 — attendu actualisé (avant : … + cii_implementation_ids) : les liaisons des règles Peppol de l'avoir
    # suivent, et elles seules.
    from rules.profiles.peppol_bis_creditnote import IMPLEMENTATION_IDS as peppol_cn_implementation_ids
    assert tuple(IMPLEMENTATION_BINDINGS)[19:] == (
        cn_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS + peppol_implementation_ids + cii_implementation_ids
        + peppol_cn_implementation_ids)
    assert all(key.startswith("EN16931-CII.") for key in cii_implementation_ids)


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
    lot5_fixtures = [name for name in rule_fixtures
                     if name.startswith(("inv_r16_br32_", "inv_r16_br33_", "inv_r16_br37_", "inv_r16_br38_",
                                         "inv_r16_br50_", "inv_r16_lot5_"))]
    lot4_fixtures = [name for name in rule_fixtures
                     if name.startswith(("inv_r16_br21_", "inv_r16_br22_", "inv_r16_br23_", "inv_r16_br25_",
                                         "inv_r16_br26_", "inv_r16_brco11_", "inv_r16_brco12_", "inv_r16_lot4_"))]
    lot3_fixtures = [name for name in rule_fixtures
                     if name.startswith(("inv_r16_br45_", "inv_r16_br47_", "inv_r16_br48_", "inv_r16_brco14_",
                                         "inv_r16_brco17_", "inv_r16_brco18_", "inv_r16_brs", "inv_r16_lot3_"))]
    lot2_fixtures = [name for name in rule_fixtures
                     if name.startswith(("inv_r16_br12_", "inv_r16_br13_", "inv_r16_br14_", "inv_r16_brco", "inv_r16_lot2_"))
                     and name not in lot3_fixtures and name not in lot4_fixtures]
    # 15 (lot 1) + 28 (lot 2) + 49 (lot 3) + 33 (lot 4) + 38 (lot 5) ; jusqu'au lot 2 : (43, 28) ; jusqu'au lot 3 :
    # (92, 28, 49) ; jusqu'au lot 4 : (125, 28, 49, 33).
    assert (len(rule_fixtures), len(lot2_fixtures), len(lot3_fixtures), len(lot4_fixtures), len(lot5_fixtures)) == (
        163, 28, 49, 33, 38)
    assert set(rule_fixtures) <= set(rows) and not set(lot3_fixtures) & set(lot4_fixtures)
    assert not set(lot5_fixtures) & (set(lot2_fixtures) | set(lot3_fixtures) | set(lot4_fixtures))
    assert len(rule_fixtures) - len(lot2_fixtures) - len(lot3_fixtures) - len(lot4_fixtures) - len(lot5_fixtures) == 15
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
        lot = ("5" if name in lot5_fixtures else "4" if name in lot4_fixtures else "3" if name in lot3_fixtures
               else "2" if name in lot2_fixtures else "1")
        assert comment.startswith(f"<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-a lot {lot} - "), name
        assert comment.endswith(" -->") and "--" not in comment[4:-3], name
