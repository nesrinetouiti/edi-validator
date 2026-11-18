# -*- coding: utf-8 -*-
"""R16-b, lots 1 et 2 — règles Peppol BIS Billing 3.0 de la facture UBL.

Le profil PEPPOL_BIS_UBL_INVOICE exécute sa composition déclarée : les 38 règles
de EN16931_CORE_INVOICE (inchangées, exécutées une seule fois), puis les
dix-sept règles du ruleset PEPPOL_BIS_INVOICE (rules/profiles/peppol_bis_invoice.py) :
lot 1 — PEPPOL-EN16931-R007, R004, R003, R010, R020, R051, R053, R054, R055 et R005 ;
lot 2 — PEPPOL-EN16931-R040, R041, R042, R043 (remises et charges), R120, R121 et
R130 (lignes), à la suite.

R16-b, lot 2 — attendus actualisés dans ce fichier : partout où un compteur
photographiait la composition du lot 1 (10 règles Peppol, 48 règles appelées, 42
évaluées pour la facture de référence, 6 non évaluées), il vaut désormais 17, 55,
44 et 11 ; chaque ligne modifiée porte la mention « lot 2 ». Les attendus des
fixtures du lot 1 (règles violées, textes, champs techniques) ne changent pas.

Source des assertions : PEPPOL-EN16931-UBL.sch, release 3.0.21 (lue, jamais
exécutée). Les attendus de ce fichier sont écrits à la main d'après le texte des
assertions, puis confrontés au vrai pipeline ; ils ne sont jamais régénérés.

Fixtures : tests/fixtures/invoice_peppol/pep_r16_*.xml (synthétiques, dérivées
de la facture de référence pep_valide_processus_01.xml). Exemples officiels :
data/real_cases/peppol/ (octets protégés, lus seulement).

Aucun contrôle ne dépend des fins de ligne du checkout.
"""
from __future__ import annotations

import copy
import csv
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

import messages.message_templates as message_templates
import pipeline.validator as validator
from models.credit_note import XmlLocation
from models.ubl_invoice import (
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblDocumentContext,
    UblLineContext,
    UblPartyOccurrence,
    UblPriceBaseQuantity,
    UblQuantityOccurrence,
    UblTaxCurrencyCodeOccurrence,
    UblTaxTotalOccurrence,
)
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from parsers.ubl_parser import parse_ubl
from pipeline import report_generator
from pipeline.validator import validate_document, validate_invoice
from profiles import registry
from profiles.detector import detect_document
from profiles.models import ProfileStatus, ValidationLevel
from profiles.registry import get_profile, list_profiles
from profiles.resolution_context import ValidationTargetContext
from rules import dispatcher
from rules.common import en16931_creditnote as cn_rules
from rules.common import en16931_invoice as inv_rules
from rules.profiles import peppol_bis_invoice as peppol
from rules.ruleset_registry import get_ruleset, list_rulesets, validate_ruleset_registry
from tests.test_ubl_invoice_peppol import _official_profile, _official_r004

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
EN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
REFERENCE = "pep_valide_processus_01.xml"

PROFILE_ID = "PEPPOL_BIS_UBL_INVOICE"
RULESET = "PEPPOL_BIS_INVOICE"
EN_RULESET = "EN16931_CORE_INVOICE"
COMPOSITION = [EN_RULESET, RULESET]

R003, R010, R020 = "PEPPOL-EN16931-R003", "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R020"
R051, R053, R054 = "PEPPOL-EN16931-R051", "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054"
R055, R005 = "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005"
R007, R004 = "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004"
R040, R041, R042, R043 = ("PEPPOL-EN16931-R040", "PEPPOL-EN16931-R041", "PEPPOL-EN16931-R042",
                          "PEPPOL-EN16931-R043")
R120, R121, R130 = "PEPPOL-EN16931-R120", "PEPPOL-EN16931-R121", "PEPPOL-EN16931-R130"

# Liste fermée des règles livrées, dans l'ordre d'exécution (écrite à la main).
# R16-b, lot 2 — attendu actualisé (avant : les dix règles du lot 1) : les sept règles du lot 2 suivent.
LOT1_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005)
LOT2_RULE_IDS = (R040, R041, R042, R043, R120, R121, R130)
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS
LOT_IMPLEMENTATION_IDS = tuple("PEPPOL-INV." + rule_id for rule_id in LOT_RULE_IDS)
LOT_COVERAGE = {
    R007: "COV-PEP-13", R004: "COV-PEP-14",
    R003: "COV-PEP-15", R010: "COV-PEP-16", R020: "COV-PEP-16", R051: "COV-PEP-18",
    R053: "COV-PEP-17", R054: "COV-PEP-17", R055: "COV-PEP-17", R005: "COV-PEP-17",
    # Lot 2
    R040: "COV-PEP-19", R041: "COV-PEP-19", R042: "COV-PEP-19", R043: "COV-PEP-19",
    R120: "COV-PEP-20", R121: "COV-PEP-20", R130: "COV-PEP-20",
}
# Règle officielle arrêtée en amont par la reconnaissance du profil : jamais livrée, jamais évaluée.
# (R007 et R004, d'abord déclarées interceptées, sont livrées : un identifiant coupé par un commentaire
# est reconnu sur son premier nœud texte, alors que l'assertion officielle lit tout l'élément.)
INTERCEPTED_UPSTREAM = ("PEPPOL-EN16931-R001",)

CHECKS = {rule_id: function for _impl, rule_id, _cov, function in peppol.IMPLEMENTATIONS}
IMPLEMENTATION_OF = {rule_id: implementation_id for implementation_id, rule_id, _c, _f in peppol.IMPLEMENTATIONS}

EVALUATED = (peppol.SCOPE_EVALUATED, None)
NOT_APPLICABLE = (peppol.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
MULTIPLE_VALUES = (peppol.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)
FRAGMENTED = (peppol.SCOPE_NOT_EVALUABLE, peppol.MOTIF_FRAGMENTED_TEXT)
UNREADABLE = (peppol.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_UNREADABLE_VALUE)
DIVISION_PRECISION = (peppol.SCOPE_NOT_EVALUABLE, peppol.MOTIF_DIVISION_PRECISION)

REAL_INVOICES = (
    "valid/Allowance-example.xml", "valid/Vat-category-S.xml", "valid/base-example.xml",
    "valid/sales-order-example.xml", "valid/vat-category-E.xml", "valid/vat-category-O.xml",
    "valid/vat-category-Z.xml", "edge/base-negative-inv-correction.xml",
)

# Fixture -> règles en violation, dans l'ordre du rapport (écrit à la main : une ligne par fixture du lot).
# Les règles EN 16931 qui apparaissent sont la conséquence inévitable du défaut introduit (elles précèdent
# toujours les règles Peppol : ordre de la composition).
FIXTURE_VIOLATIONS = {
    # ---- R007 / R004 : identifiant coupé par un commentaire XML
    "pep_r16_r007_texte_apres_commentaire.xml": [R007],        # valeur entière : « …1.0x »
    "pep_r16_r007_commentaire_en_fin.xml": [],                  # valeur entière inchangée
    "pep_r16_r004_commentaire_puis_deux_points.xml": [],        # deux nœuds texte : R004 non évaluable
    "pep_r16_r004_commentaire_au_milieu.xml": [],               # deux nœuds texte : R004 non évaluable
    # ---- R003 : référence de l'acheteur ou du bon de commande
    "pep_r16_r003_reference_absente.xml": [R003],
    "pep_r16_r003_commande_seule.xml": [],                      # cac:OrderReference/cbc:ID seul : l'assertion est vraie
    "pep_r16_r003_reference_vide.xml": [],                      # un élément vide existe
    "pep_r16_r003_document_dans_extension.xml": [R003, R053],   # un second élément Invoice, dans une extension
    # ---- R010 / R020 : adresses électroniques
    "pep_r16_r010_acheteur_sans_adresse.xml": [R010],
    "pep_r16_r010_adresse_vide.xml": [],                        # un élément vide existe
    "pep_r16_r010_acheteur_sans_partie.xml": ["BR-07", "BR-10"],   # sans cac:Party : R010 non applicable
    "pep_r16_r010_partie_dans_extension.xml": [R010],           # contexte relatif : où qu'il soit
    "pep_r16_r020_vendeur_sans_adresse.xml": [R020],
    # ---- R051 : devise des montants
    "pep_r16_r051_devise_total_differente.xml": [R051],
    "pep_r16_r051_devise_imbriquee_differente.xml": [R051],
    "pep_r16_r051_base_imposable_devise_differente.xml": [R051],
    "pep_r16_r051_code_devise_espace.xml": [R051],              # « EUR » suivi d'une espace : comparaison au caractère près
    "pep_r16_r051_devise_montant_vide.xml": [R051],
    "pep_r16_r051_devise_document_absente.xml": ["BR-05"] + [R051] * 9,   # chacun des neuf montants
    "pep_r16_r051_total_comptabilisation_non_vise.xml": [],     # le total en devise de comptabilisation n'est pas visé
    # ---- R053 : un seul total de TVA détaillé par ventilations
    "pep_r16_r053_aucun_total_ventile.xml": ["BR-CO-15", "BR-CO-18", "BR-S-01", R053],
    "pep_r16_r053_deux_totaux_ventiles.xml": ["BR-CO-15", R053],
    # ---- R054 : total de TVA sans ventilation si et seulement si devise de comptabilisation
    "pep_r16_r054_devise_sans_second_total.xml": [R054, R055],
    "pep_r16_r054_second_total_sans_devise.xml": [R054],
    "pep_r16_r054_deux_totaux_sans_ventilation.xml": [R054],
    "pep_r16_r054_deux_totaux_sans_devise.xml": [R054],
    # ---- R055 : même signe
    "pep_r16_r055_signes_opposes.xml": [R055],
    "pep_r16_r055_montant_nul.xml": [],                         # zéro satisfait les deux comparaisons
    "pep_r16_r055_total_dans_autre_devise.xml": [R055],
    # ---- R005 : devise de comptabilisation différente de la devise de la facture
    "pep_r16_r005_devise_identique.xml": [R054, R005],
    "pep_r16_r005_devise_espaces.xml": [R054, R005],            # identique après normalize-space
    "pep_r16_r005_commentaire_dans_code.xml": [],               # deux nœuds texte : R005 non évaluable
    "pep_r16_r005_devises_vides.xml": ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005],
    # ---- plusieurs erreurs
    "pep_r16_multi_erreurs.xml": ["BR-10", R003, R010, R020, R051, R054, R005],
    # ================= LOT 2 (écrit à la main d'après le texte des assertions) =================
    # ---- R040 : montant = montant de base × pourcentage ÷ 100, à 0.02 près
    "pep_r16_r040_remise_document_coherente.xml": [],           # 10 % de 200.00 = 20.00
    "pep_r16_r040_ecart_limite_admis.xml": [],                  # 10.01 % de 200.00 = 20.02 pour 20.00 : borne incluse
    "pep_r16_r040_ecart_juste_au_dela.xml": [R040],             # 10.0105 % de 200.00 = 20.021 pour 20.00
    "pep_r16_r040_montant_incoherent.xml": [R040],              # 15 % de 200.00 = 30.00 pour 20.00
    "pep_r16_r040_charge_ligne_incoherente.xml": [R040],        # charge de ligne : 10 % de 200.00 pour 25.00
    "pep_r16_r040_ni_base_ni_pourcentage.xml": [],              # premier membre de l'assertion vrai
    "pep_r16_r040_remise_de_prix_non_visee.xml": [],            # remise d'un prix : hors des contextes
    "pep_r16_r040_document_dans_extension.xml": [R041, R042],   # un second élément Invoice, dans une extension
    # ---- R041 / R042 : pourcentage sans base, base sans pourcentage (éléments captés avant R040 et R043)
    "pep_r16_r041_pourcentage_sans_base.xml": [R041],
    "pep_r16_r041_remise_ligne_pourcentage_sans_base.xml": [R041],
    "pep_r16_r042_base_sans_pourcentage.xml": [R042],
    "pep_r16_r042_capte_indicateur_non_controle.xml": [R042],   # indicateur « 0 » : R043 non évaluée pour cet élément
    # ---- R043 : indicateur « true » ou « false »
    "pep_r16_r043_indicateur_1.xml": [R043],
    "pep_r16_r043_indicateur_0.xml": [R043],
    "pep_r16_r043_indicateur_commentaire.xml": [],              # deux nœuds texte : R043 non évaluable
    "pep_r16_r043_element_capte_non_evalue.xml": [R041, R043],  # « 0 » capté par R041 ; « 1 » viole R043
    # ---- R120 : montant net de ligne
    "pep_r16_r120_montant_net_incoherent.xml": [R120],          # 210.00 pour 2 × 100.00
    "pep_r16_r120_ecart_limite_admis.xml": [],                  # 200.02 pour 200.00 : borne incluse
    "pep_r16_r120_ecart_juste_au_dela.xml": [R120],             # 200.03 pour 200.00
    "pep_r16_r120_quantite_absente.xml": ["BR-22", "BR-23", R120],   # quantité comptée pour 1 : 100.00 pour 200.00
    "pep_r16_r120_prix_absent.xml": ["BR-26"],                  # prix compté pour 0 : 0.00 pour 0.00
    "pep_r16_r120_quantite_de_base.xml": [],                    # 20 × (100.00 ÷ 10) = 200.00
    "pep_r16_r120_remise_et_charge_de_ligne.xml": [],           # 200.00 + 5.00 − 10.00 = 195.00
    "pep_r16_r120_arrondi_demi_centime.xml": [],                # 20.005 arrondi à 20.01 : 179.99 pour 179.97
    "pep_r16_r120_indicateur_1_non_compte.xml": [R043, R120],   # charge « 1 » non comptée : 200.00 pour 205.00
    "pep_r16_r120_division_sans_ecriture_finie.xml": [],        # 3 × (10.00 ÷ 3) pour 10.00
    "pep_r16_r120_precision_de_division.xml": [],               # … pour 10.02 : R120 non évaluable
    "pep_r16_r120_ligne_imbriquee.xml": [R120],                 # ligne imbriquée : contexte relatif
    "pep_r16_r120_ligne_dans_extension.xml": [R120],            # ligne placée dans une extension
    "pep_r16_r120_ligne_avoir_dans_extension.xml": [R120, R130],    # cac:CreditNoteLine dans une extension
    # ---- R121 : quantité de base supérieure à zéro
    "pep_r16_r121_quantite_de_base_nulle.xml": [R121],
    "pep_r16_r121_quantite_de_base_negative.xml": [R121],
    # ---- R130 : unité de la quantité de base
    "pep_r16_r130_unite_differente.xml": [R130],
    "pep_r16_r130_quantite_sans_unite.xml": ["BR-23", R130],
    "pep_r16_r130_base_sans_unite.xml": [],                     # sans attribut unitCode : hors du contexte
    "pep_r16_r130_unite_avec_espace.xml": [R130],               # « C62 » suivi d'une espace : au caractère près
    # ---- plusieurs erreurs du lot 2
    "pep_r16_lot2_multi_erreurs.xml": [R040, R041, R042, R043, R120, R121, R130],
}
R16_FIXTURES = sorted(FIXTURE_VIOLATIONS)
LOT2_FIXTURES = sorted(name for name in FIXTURE_VIOLATIONS
                       if name.startswith(("pep_r16_r04", "pep_r16_r12", "pep_r16_r13", "pep_r16_lot2_")))
EXPECTED_R16_FIXTURE_COUNT = 34 + 37        # R16-b, lot 2 — attendu actualisé (avant : 34) : 37 fixtures du lot 2

# Règles non évaluées de la facture de référence (écrit à la main) : ni remise ni charge de niveau document,
# aucun moyen de paiement, aucune devise de comptabilisation.
# R16-b, lot 2 — attendu actualisé (avant : les six premières) : sans remise ni charge, R040 à R043 n'ont pas
# de contexte ; sans quantité de base de prix, R130 non plus.
REFERENCE_NOT_EVALUATED = ["BR-32", "BR-33", "BR-37", "BR-38", "BR-50", R005, R040, R041, R042, R043, R130]
NO_CONTEXT = "l'élément concerné par la règle est absent du document"
MULTIPLE = "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté"
FRAGMENTED_LABEL = ("le texte de la donnée est coupé en plusieurs morceaux par un commentaire placé à l'intérieur : la règle "
                    "officielle ne peut pas être évaluée")

ROOT = "/ubl:Invoice"
EXTENSION = ROOT + "/UBLExtensions/UBLExtension/ExtensionContent"
# (fixture, règle) -> (emplacement XML, ligne, champ, nom du champ, valeur reçue, valeur attendue) : écrit à la
# main d'après le contenu de chaque fixture.
VIOLATION_DETAILS = {
    ("pep_r16_r007_texte_apres_commentaire.xml", R007): (
        ROOT + "/cbc:ProfileID", 7, "BT-23", "Identifiant du processus de facturation",
        "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0x", None),
    ("pep_r16_r003_reference_absente.xml", R003): (
        ROOT + "/cbc:BuyerReference", 5, "BT-10", "Référence de l'acheteur ou du bon de commande", None, None),
    ("pep_r16_r003_document_dans_extension.xml", R003): (
        EXTENSION + "/ubl:Invoice/cbc:BuyerReference", 10, "BT-10", "Référence de l'acheteur ou du bon de commande",
        None, None),
    ("pep_r16_r003_document_dans_extension.xml", R053): (
        EXTENSION + "/ubl:Invoice/cac:TaxTotal", 10, "BT-110", "Total de TVA détaillé par ventilations", "0", "1"),
    ("pep_r16_r010_acheteur_sans_adresse.xml", R010): (
        ROOT + "/cac:AccountingCustomerParty/cac:Party/cbc:EndpointID", 42, "BT-49",
        "Adresse électronique de l'acheteur", None, None),
    ("pep_r16_r010_partie_dans_extension.xml", R010): (
        EXTENSION + "/cac:AccountingCustomerParty/cac:Party/cbc:EndpointID", 11, "BT-49",
        "Adresse électronique de l'acheteur", None, None),
    ("pep_r16_r020_vendeur_sans_adresse.xml", R020): (
        ROOT + "/cac:AccountingSupplierParty/cac:Party/cbc:EndpointID", 16, "BT-34",
        "Adresse électronique du vendeur", None, None),
    ("pep_r16_r051_devise_total_differente.xml", R051): (
        ROOT + "/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "USD", "EUR"),
    ("pep_r16_r051_devise_imbriquee_differente.xml", R051): (
        ROOT + "/cac:InvoiceLine/cac:Price/cbc:PriceAmount", 102, "BT-5", "Prix unitaire", "USD", "EUR"),
    ("pep_r16_r051_base_imposable_devise_differente.xml", R051): (
        ROOT + "/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount", 70, "BT-5",
        "Base imposable d'une ventilation de TVA", "USD", "EUR"),
    ("pep_r16_r051_code_devise_espace.xml", R051): (
        ROOT + "/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "EUR ", "EUR"),
    ("pep_r16_r051_devise_montant_vide.xml", R051): (
        ROOT + "/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "", "EUR"),
    ("pep_r16_r053_aucun_total_ventile.xml", R053): (
        ROOT + "/cac:TaxTotal", 5, "BT-110", "Total de TVA détaillé par ventilations", "0", "1"),
    ("pep_r16_r053_deux_totaux_ventiles.xml", R053): (
        ROOT + "/cac:TaxTotal", 67, "BT-110", "Total de TVA détaillé par ventilations", "2", "1"),
    ("pep_r16_r054_devise_sans_second_total.xml", R054): (
        ROOT + "/cac:TaxTotal", 5, "BT-111", "Total de TVA dans la devise de comptabilisation", "0", "1"),
    ("pep_r16_r054_second_total_sans_devise.xml", R054): (
        ROOT + "/cac:TaxTotal", 81, "BT-111", "Total de TVA dans la devise de comptabilisation", "1", "0"),
    ("pep_r16_r054_deux_totaux_sans_ventilation.xml", R054): (
        ROOT + "/cac:TaxTotal", 82, "BT-111", "Total de TVA dans la devise de comptabilisation", "2", "1"),
    ("pep_r16_r054_deux_totaux_sans_devise.xml", R054): (
        ROOT + "/cac:TaxTotal", 81, "BT-111", "Total de TVA dans la devise de comptabilisation", "2", "0"),
    ("pep_r16_r054_devise_sans_second_total.xml", R055): (
        ROOT + "/cac:TaxTotal/cbc:TaxAmount", 68, "BT-111",
        "Montant total de TVA dans la devise de comptabilisation", None, None),
    ("pep_r16_r055_signes_opposes.xml", R055): (
        ROOT + "/cac:TaxTotal[2]/cbc:TaxAmount", 83, "BT-111",
        "Montant total de TVA dans la devise de comptabilisation", "-38.50 USD", None),
    ("pep_r16_r055_total_dans_autre_devise.xml", R055): (
        ROOT + "/cac:TaxTotal/cbc:TaxAmount", 68, "BT-111",
        "Montant total de TVA dans la devise de comptabilisation", None, None),
    ("pep_r16_r005_devise_identique.xml", R054): (
        ROOT + "/cac:TaxTotal", 5, "BT-111", "Total de TVA dans la devise de comptabilisation", "0", "1"),
    ("pep_r16_r005_devise_espaces.xml", R054): (
        ROOT + "/cac:TaxTotal", 5, "BT-111", "Total de TVA dans la devise de comptabilisation", "0", "1"),
    ("pep_r16_r005_devise_identique.xml", R005): (
        ROOT + "/cbc:TaxCurrencyCode", 14, "BT-6", "Devise de comptabilisation de la TVA", "EUR", None),
    ("pep_r16_r005_devise_espaces.xml", R005): (
        ROOT + "/cbc:TaxCurrencyCode", 14, "BT-6", "Devise de comptabilisation de la TVA", "EUR", None),
    ("pep_r16_r005_devises_vides.xml", R005): (
        ROOT + "/cbc:TaxCurrencyCode", 14, "BT-6", "Devise de comptabilisation de la TVA", None, None),
}

# ---- Lot 2 (ajout) : écrit à la main d'après le contenu de chaque fixture.
ITEM, LINE = ROOT + "/cac:AllowanceCharge", ROOT + "/cac:InvoiceLine"
LINE_ITEM, BASE_QUANTITY = LINE + "/cac:AllowanceCharge", LINE + "/cac:Price/cbc:BaseQuantity"
NET, INDICATOR = "Montant net de ligne", "Indicateur de remise ou de charge"
BASE_UNIT = "Unité de mesure de la quantité de base du prix unitaire"
VIOLATION_DETAILS.update({
    ("pep_r16_r040_ecart_juste_au_dela.xml", R040): (
        ITEM + "/cbc:Amount", 71, "BT-92", "Montant de la remise", "20.00", "20.021"),
    ("pep_r16_r040_montant_incoherent.xml", R040): (
        ITEM + "/cbc:Amount", 71, "BT-92", "Montant de la remise", "20.00", "30.00"),
    ("pep_r16_r040_charge_ligne_incoherente.xml", R040): (
        LINE_ITEM + "/cbc:Amount", 95, "BT-141", "Montant de la charge", "25.00", "20.00"),
    ("pep_r16_r040_document_dans_extension.xml", R041): (
        EXTENSION + "/ubl:Invoice/cac:AllowanceCharge/cbc:BaseAmount", 16, "BT-93", "Montant de base de la remise",
        None, None),
    ("pep_r16_r040_document_dans_extension.xml", R042): (
        EXTENSION + "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge/cbc:MultiplierFactorNumeric", 43, "BT-143",
        "Pourcentage de la charge", None, None),
    ("pep_r16_r041_pourcentage_sans_base.xml", R041): (
        ITEM + "/cbc:BaseAmount", 67, "BT-93", "Montant de base de la remise", None, None),
    ("pep_r16_r041_remise_ligne_pourcentage_sans_base.xml", R041): (
        LINE_ITEM + "/cbc:BaseAmount", 91, "BT-137", "Montant de base de la remise", None, None),
    ("pep_r16_r042_base_sans_pourcentage.xml", R042): (
        ITEM + "/cbc:MultiplierFactorNumeric", 67, "BT-94", "Pourcentage de la remise", None, None),
    ("pep_r16_r042_capte_indicateur_non_controle.xml", R042): (
        ITEM + "/cbc:MultiplierFactorNumeric", 67, "BT-94", "Pourcentage de la remise", None, None),
    ("pep_r16_r043_indicateur_1.xml", R043): (ITEM + "/cbc:ChargeIndicator", 67, "BG-21", INDICATOR, "1", None),
    ("pep_r16_r043_indicateur_0.xml", R043): (ITEM + "/cbc:ChargeIndicator", 67, "BG-20", INDICATOR, "0", None),
    ("pep_r16_r043_element_capte_non_evalue.xml", R041): (
        ITEM + "[1]/cbc:BaseAmount", 67, "BT-93", "Montant de base de la remise", None, None),
    ("pep_r16_r043_element_capte_non_evalue.xml", R043): (
        ITEM + "[2]/cbc:ChargeIndicator", 80, "BG-21", INDICATOR, "1", None),
    ("pep_r16_r120_montant_net_incoherent.xml", R120): (
        LINE + "/cbc:LineExtensionAmount", 90, "BT-131", NET, "210.00", "200.00"),
    ("pep_r16_r120_ecart_juste_au_dela.xml", R120): (
        LINE + "/cbc:LineExtensionAmount", 90, "BT-131", NET, "200.03", "200.00"),
    ("pep_r16_r120_quantite_absente.xml", R120): (
        LINE + "/cbc:LineExtensionAmount", 89, "BT-131", NET, "200.00", "100.00"),
    ("pep_r16_r120_indicateur_1_non_compte.xml", R043): (
        LINE_ITEM + "/cbc:ChargeIndicator", 91, "BG-28", INDICATOR, "1", None),
    ("pep_r16_r120_indicateur_1_non_compte.xml", R120): (
        LINE + "/cbc:LineExtensionAmount", 90, "BT-131", NET, "205.00", "200.00"),
    ("pep_r16_r120_ligne_imbriquee.xml", R120): (
        ROOT + "/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine/cbc:LineExtensionAmount", 74, "BT-131", NET,
        "60.00", "45.00"),
    ("pep_r16_r120_ligne_dans_extension.xml", R120): (
        EXTENSION + "/cac:InvoiceLine/cbc:LineExtensionAmount", 13, "BT-131", NET, "0.00", "5.00"),
    ("pep_r16_r120_ligne_avoir_dans_extension.xml", R120): (
        EXTENSION + "/cac:CreditNoteLine/cbc:LineExtensionAmount", 13, "BT-131", NET, "0.00", "100.00"),
    ("pep_r16_r120_ligne_avoir_dans_extension.xml", R130): (
        EXTENSION + "/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity/@unitCode", 26, "BT-150", BASE_UNIT, "C62", None),
    ("pep_r16_r121_quantite_de_base_nulle.xml", R121): (
        BASE_QUANTITY, 103, "BT-149", "Quantité de base du prix unitaire", "0", None),
    ("pep_r16_r121_quantite_de_base_negative.xml", R121): (
        BASE_QUANTITY, 103, "BT-149", "Quantité de base du prix unitaire", "-1", None),
    ("pep_r16_r130_unite_differente.xml", R130): (BASE_QUANTITY + "/@unitCode", 103, "BT-150", BASE_UNIT, "KGM", "C62"),
    ("pep_r16_r130_quantite_sans_unite.xml", R130): (BASE_QUANTITY + "/@unitCode", 103, "BT-150", BASE_UNIT, "C62", None),
    ("pep_r16_r130_unite_avec_espace.xml", R130): (BASE_QUANTITY + "/@unitCode", 103, "BT-150", BASE_UNIT, "C62 ", "C62"),
})


# ============================================================
# Outils
# ============================================================

def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _business(report):
    return [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]


def _rules(report):
    return [e["regle"] for e in report["erreurs"]]


def _written(report):
    return json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))


def _reference():
    return parse_ubl_invoice(str(FIX / REFERENCE))


def _amount(text, currency, *, element="cbc:TaxAmount", parent="cac:TaxTotal", has_subtotal=None, line=None):
    return UblAmountOccurrence(
        element=element, parent=parent, parent_has_tax_subtotal=has_subtotal, raw_text=text, currency_id=currency,
        location=XmlLocation(path="/ubl:Invoice/" + (parent or "") + "/" + element, line=line))


def _total(*amounts, subtotals=False):
    return UblTaxTotalOccurrence(has_subtotals=subtotals, tax_amounts=list(amounts),
                                 location=XmlLocation(path="/ubl:Invoice/cac:TaxTotal", line=1, document_level=True))


def _context(*, buyer=("REF",), order=(), document=("EUR",), tax=(), totals=(), root=True):
    return UblDocumentContext(
        is_root=root, buyer_references=list(buyer), order_reference_ids=list(order),
        document_currency_codes=list(document), tax_currency_codes=list(tax), tax_totals=list(totals),
        location=XmlLocation(path="/ubl:Invoice", line=3))


def _with_contexts(*contexts):
    model = _reference()
    model.document_contexts = list(contexts)
    return model


class RuleSpies:
    """Compte et ordonne les appels réels des implémentations liées au dispatcher."""

    def __init__(self, monkeypatch):
        self.calls = []
        bindings = {key: self._spy(key, function) for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()}
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

    def _spy(self, key, function):
        def spy(model):
            self.calls.append(key)
            return function(model)
        return spy

    def count(self, key):
        return self.calls.count(key)

    def peppol_calls(self):
        return [key for key in self.calls if key.startswith("PEPPOL-INV.")]


# ============================================================
# Composition : fermée, ordonnée, traçable
# ============================================================

def test_lot_composition_is_closed_ordered_and_traceable():
    assert peppol.RULESET_ID == RULESET
    # R16-b, lot 2 — attendus actualisés (avant : 10 implémentations, 19 + 30 + 38 + 10 liaisons).
    assert peppol.IMPLEMENTATION_IDS == LOT_IMPLEMENTATION_IDS and len(LOT_IMPLEMENTATION_IDS) == 17
    assert peppol.IMPLEMENTATION_IDS[:10] == tuple("PEPPOL-INV." + rule for rule in LOT1_RULE_IDS)   # ordre du lot 1 conservé
    assert [(impl, rule, coverage) for impl, rule, coverage, _function in peppol.IMPLEMENTATIONS] == [
        ("PEPPOL-INV." + rule, rule, LOT_COVERAGE[rule]) for rule in LOT_RULE_IDS]
    assert peppol.RULE_ID_BY_IMPLEMENTATION == dict(zip(LOT_IMPLEMENTATION_IDS, LOT_RULE_IDS))
    # Chaque identifiant est lié, dans le dispatcher, à la fonction du module (liaison fermée).
    for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__module__ == "rules.profiles.peppol_bis_invoice"
    # Identifiants distincts de tous les autres rulesets (aucune règle AIFE, EN 16931 ou d'avoir).
    others = {i for ruleset in list_rulesets() if ruleset.ruleset_id != RULESET for i in ruleset.implementation_ids}
    assert not others & set(LOT_IMPLEMENTATION_IDS)
    assert len(dispatcher.IMPLEMENTATION_BINDINGS) == 19 + 30 + 38 + 17
    official_ids = set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values()) | set(cn_rules.RULE_ID_BY_IMPLEMENTATION.values())
    assert not official_ids & set(LOT_RULE_IDS)
    assert dispatcher._SCOPED_COMPOSITIONS == (cn_rules, inv_rules, peppol)
    assert peppol.SOURCE_REF == "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH"


def test_ruleset_definition_is_partial_peppol_only_and_sourced():
    validate_ruleset_registry()
    definition = get_ruleset(RULESET)
    assert definition.enabled and definition.kind == "SPECIFIC"
    assert definition.implementation_ids == LOT_IMPLEMENTATION_IDS
    assert definition.compatible_profile_ids == (PROFILE_ID,)
    assert definition.required_parser_ids == ("ubl_invoice_en16931",)
    assert definition.required_model_types == ("UblInvoice",)
    assert definition.code_list_refs == () and definition.normative_source_refs == (peppol.SOURCE_REF,)
    # Le ruleset EN 16931 de la facture est celui de R16-a, sans changement : 38 implémentations.
    en = get_ruleset(EN_RULESET)
    assert en.implementation_ids == inv_rules.IMPLEMENTATION_IDS and len(en.implementation_ids) == 38
    assert PROFILE_ID in en.compatible_profile_ids and en.required_model_types == ("UblInvoice",)
    # L'avoir Peppol reste hors périmètre.
    assert get_ruleset("PEPPOL_BIS_CREDITNOTE").enabled is False


def test_profile_ceiling_is_semantic_rules_and_never_supported():
    profile = get_profile(PROFILE_ID)
    assert profile.max_validation_level is ValidationLevel.SEMANTIC_RULES
    assert profile.profile_status is ProfileStatus.PARTIALLY_SUPPORTED
    assert profile.declared_rulesets == (EN_RULESET, RULESET)
    assert not any(p.profile_status is ProfileStatus.SUPPORTED for p in list_profiles())
    # Aucun autre profil ne déclare le ruleset Peppol de la facture.
    assert [p.profile_id for p in list_profiles() if RULESET in p.declared_rulesets] == [PROFILE_ID]


def test_shared_implementation_is_executed_once(monkeypatch, tmp_path):
    """Pour une facture Peppol, chaque règle EN 16931 est appelée une seule
    fois (mêmes fonctions, mêmes identifiants que pour la facture EN 16931),
    puis chaque règle Peppol une seule fois, dans l'ordre déclaré."""
    spies = RuleSpies(monkeypatch)
    result = _run(REFERENCE, tmp_path)
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert len(spies.calls) == 38 + 17 == len(set(spies.calls))          # lot 2 — avant : 38 + 10
    assert all(spies.count(implementation_id) == 1 for implementation_id in inv_rules.IMPLEMENTATION_IDS)
    trace = result.trace
    assert trace.ruleset_resolution.declared_rulesets == (EN_RULESET, RULESET)
    assert trace.ruleset_resolution.executable_rulesets == (EN_RULESET, RULESET)
    assert trace.rule_result.executed_rulesets == (EN_RULESET, RULESET) == trace.ruleset_used
    assert trace.rule_result.executed_implementation_ids == inv_rules.IMPLEMENTATION_IDS + LOT_IMPLEMENTATION_IDS
    assert trace.parser_used == "ubl_invoice_en16931" and trace.model_type == "UblInvoice"
    # Hors espions : les fonctions liées aux identifiants EN 16931 sont celles de la composition de la
    # facture EN 16931 (mêmes objets — aucune copie, aucune variante pour Peppol).
    monkeypatch.undo()
    for implementation_id, _rule_id, _coverage, function in inv_rules.IMPLEMENTATIONS:
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
    # Même document sous le seul ruleset EN 16931 (résultat de référence) : mêmes violations, même texte.
    en_only = [function(parse_ubl_invoice(str(FIX / "pep_r16_multi_erreurs.xml")))
               for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS]
    report = _run("pep_r16_multi_erreurs.xml", tmp_path / "multi").report
    expected = [(e.rule_id, e.message, e.recommendation) for errors in en_only for e in errors]
    assert expected and [(e["regle"], e["message"], e["recommandation"]) for e in report["erreurs"]
                         if not e["regle"].startswith("PEPPOL-")] == expected


def test_en16931_and_peppol_violations_are_reported_in_composition_order(tmp_path):
    report = _run("pep_r16_multi_erreurs.xml", tmp_path).report
    rules = _rules(report)
    assert rules == ["BR-10", R003, R010, R020, R051, R054, R005]
    first_peppol = next(index for index, rule in enumerate(rules) if rule.startswith("PEPPOL-"))
    assert all(not rule.startswith("PEPPOL-") for rule in rules[:first_peppol])
    assert all(rule.startswith("PEPPOL-") for rule in rules[first_peppol:])
    # Les règles Peppol sortent dans l'ordre du lot.
    assert [LOT_RULE_IDS.index(rule) for rule in rules[first_peppol:]] == sorted(
        LOT_RULE_IDS.index(rule) for rule in rules[first_peppol:])


def test_no_peppol_rule_runs_for_an_en16931_invoice_an_aife_invoice_or_a_credit_note(monkeypatch, tmp_path):
    spies = RuleSpies(monkeypatch)
    en = validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path / "en")).report
    assert en["profile_id"] == "EN16931_CORE_UBL_INVOICE" and en["ruleset_used"] == [EN_RULESET]
    assert en["portee_validation"]["referentiel"] == "EN 16931" and en["portee_validation"]["regles_appelees"] == 38
    credit_note = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report
    assert credit_note["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"]
    assert credit_note["portee_validation"]["regles_appelees"] == 30
    aife = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert aife["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"] and "portee_validation" not in aife
    assert spies.peppol_calls() == [] and len(spies.calls) == 38 + 30 + 19
    # Une facture Peppol confiée au service historique AIFE garde sa sortie de la V3 : aucune règle.
    legacy = validate_invoice(str(FIX / REFERENCE), output_dir=str(tmp_path / "legacy"))
    assert legacy["profil"] == "BASE" and legacy["ruleset_used"] == [] and "portee_validation" not in legacy
    assert spies.peppol_calls() == [] and len(spies.calls) == 38 + 30 + 19


def test_peppol_rules_accept_the_ubl_invoice_model_only():
    credit_note = parse_ubl_creditnote(str(CN_FIX / "cn_en16931_valide.xml"))
    legacy = parse_ubl(str(AIFE_INVOICE))
    for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS:
        for other in (credit_note, legacy, object(), None):
            with pytest.raises(TypeError) as error:
                function(other)
            assert str(error.value) == "UBL_INVOICE_MODEL_REQUIRED"
            with pytest.raises(TypeError):
                peppol.evaluation_scope(implementation_id, other)
    with pytest.raises(KeyError) as error:
        peppol.evaluation_scope("EN16931-INV.BR-02", _reference())
    assert str(error.value) == "'IMPLEMENTATION_NOT_IN_MODULE'"


def test_explicit_peppol_target_runs_the_same_composition(tmp_path):
    result = _run(REFERENCE, tmp_path, service_context=ValidationTargetContext(profile_id=PROFILE_ID))
    assert result.trace.target_provenance == validator.TARGET_PROVENANCE_EXPLICIT_CONFIRMED
    assert result.report["ruleset_used"] == COMPOSITION and result.report["compliance_status"] == "COMPLIANT"
    # Une cible EN 16931 ne s'applique jamais à une facture Peppol : aucune règle.
    refused = _run(REFERENCE, tmp_path / "en", service_context=ValidationTargetContext(profile_id="EN16931_CORE_UBL_INVOICE"))
    assert refused.report["ruleset_used"] == [] and refused.report["compliance_status"] == "NOT_EVALUATED"


# ============================================================
# Règle interceptée en amont (liste fermée) ; R007 et R004 livrées
# ============================================================

# règle -> fixtures de R15-b dont le défaut est visible dès le premier nœud texte de l'identifiant (valeurs
# écrites à la main dans ces fixtures) : la reconnaissance du profil les écarte, aucune règle ne s'exécute.
# Lorsque le défaut n'apparaît qu'après un commentaire placé dans l'élément, le document est reconnu : c'est
# alors R007 (violée) ou R004 (non évaluable) qui le signalent — tests plus bas.
UPSTREAM_FIXTURES = {
    "PEPPOL-EN16931-R001": ["pep_processus_absent.xml"],
    "PEPPOL-EN16931-R007": ["pep_processus_absent.xml", "pep_processus_inconnu.xml", "pep_processus_vide.xml"],
    "PEPPOL-EN16931-R004": [
        "pep_marqueur_double_deux_points.xml", "pep_marqueur_prefixe_tronque.xml", "pep_marqueur_casse_differente.xml",
        "pep_marqueur_conformant.xml", "pep_marqueur_espace_insecable.xml", "pep_marqueur_customization_absent.xml"],
}


def test_upstream_intercepted_rules_are_a_closed_list_and_are_never_delivered():
    assert peppol.INTERCEPTED_UPSTREAM == INTERCEPTED_UPSTREAM == ("PEPPOL-EN16931-R001",)
    # R007 et R004 ne sont plus interceptées : elles sont livrées, en tête du lot.
    assert LOT_RULE_IDS[:2] == (R007, R004) and peppol.IMPLEMENTATION_IDS[:2] == (
        "PEPPOL-INV.PEPPOL-EN16931-R007", "PEPPOL-INV.PEPPOL-EN16931-R004")
    assert sorted(UPSTREAM_FIXTURES) == ["PEPPOL-EN16931-R001", "PEPPOL-EN16931-R004", "PEPPOL-EN16931-R007"]
    for rule_id in INTERCEPTED_UPSTREAM:
        assert rule_id not in LOT_RULE_IDS and rule_id not in peppol.RULE_ID_BY_IMPLEMENTATION.values()
        assert "PEPPOL-INV." + rule_id not in dispatcher.IMPLEMENTATION_BINDINGS
        assert "PEPPOL-INV." + rule_id not in get_ruleset(RULESET).implementation_ids


@pytest.mark.parametrize("rule_id, name", [(rule, name) for rule, names in sorted(UPSTREAM_FIXTURES.items())
                                           for name in names])
def test_a_document_violating_an_upstream_rule_is_not_recognised_and_receives_no_rule(
        monkeypatch, tmp_path, rule_id, name):
    """Un défaut visé par R001, R007 ou R004 et visible dès le premier nœud
    texte est arrêté par la reconnaissance du profil : le document n'est pas
    une facture Peppol reconnue, aucune règle ne s'exécute, et aucune de ces
    trois règles n'est comptée comme évaluée."""
    detection = detect_document(FIX / name)
    # La fixture viole bien l'assertion officielle (fonctions de référence écrites mot pour mot à R15-b).
    if rule_id == "PEPPOL-EN16931-R001":
        assert detection.profile_id_value is None                       # cbc:ProfileID absent
    elif rule_id == "PEPPOL-EN16931-R007":
        assert _official_profile(detection.profile_id_value) == "Unknown"
    else:
        assert _official_r004(detection.customization_id) is False
    assert detection.resolved_profile_id is None
    spies = RuleSpies(monkeypatch)
    report = _run(name, tmp_path).report
    assert spies.calls == [] and report["ruleset_used"] == [] and report["profile_id"] is None
    assert report["compliance_status"] == "NOT_EVALUATED" and report["validation_level"] == "DETECTION_ONLY"
    assert "portee_validation" not in report and _business(report) == []
    assert rule_id not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)


def test_no_report_of_a_recognised_invoice_counts_an_upstream_rule(tmp_path):
    report = _run(REFERENCE, tmp_path).report
    scope = report["portee_validation"]
    assert scope["regles_appelees"] == 55                               # lot 2 — avant : 48 ; 38 + 17 : jamais 56
    text = json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
    for rule_id in INTERCEPTED_UPSTREAM:
        assert rule_id not in text


# ============================================================
# R007 — $profile != 'Unknown' (valeur textuelle entière de cbc:ProfileID)
# ============================================================

P01 = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"


def test_r007_and_r004_read_the_values_declared_in_the_profile_registry():
    """Les identifiants approuvés et le préfixe officiel viennent du registre
    des profils (mêmes objets) : aucune seconde liste dans le module de règles."""
    assert peppol.PEPPOL_BIS_PROCESS_IDS is registry.PEPPOL_BIS_PROCESS_IDS
    assert peppol.PEPPOL_BIS_CUSTOMIZATION_PREFIX is registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX
    assert registry.PEPPOL_BIS_PROCESS_IDS[0] == P01 and len(registry.PEPPOL_BIS_PROCESS_IDS) == 4
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    for value in registry.PEPPOL_BIS_PROCESS_IDS + (registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX,):
        assert value not in source


def test_recognised_process_identifier_followed_by_a_comment_then_text_violates_r007(monkeypatch, tmp_path):
    """Cas limite prouvé hors dépôt au premier rendu, devenu test : la
    reconnaissance lit le premier nœud texte (identifiant approuvé) ; la valeur
    entière de l'élément, « …1.0x », n'est pas un identifiant approuvé. Le
    document est reconnu, contrôlé, et rejeté par R007 (avant : 250, aucune
    violation)."""
    name = "pep_r16_r007_texte_apres_commentaire.xml"
    detection = detect_document(FIX / name)
    assert detection.resolved_profile_id == PROFILE_ID and detection.profile_id_value == P01
    model = parse_ubl_invoice(str(FIX / name))
    assert model.document_contexts[0].profile_ids == [P01 + "x"] and model.profile_id == P01
    assert _official_profile(P01 + "x") == "Unknown" and _official_profile(P01) == "01"
    spies = RuleSpies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert spies.calls[38:40] == ["PEPPOL-INV.PEPPOL-EN16931-R007", "PEPPOL-INV.PEPPOL-EN16931-R004"]
    assert (report["statut"], report["code_statut"], report["compliance_status"]) == ("REJETEE", 251, "NON_COMPLIANT")
    (entry,) = report["erreurs"]
    assert entry["regle"] == R007 and entry["niveau"] == "REGLE METIER" and entry["code"] == "REJ_SEMAN"
    assert entry["message"] == (
        "L'identifiant du processus de facturation (« urn:fdc:peppol.eu:2017:poacc:billing:01:1.0x ») n'est pas l'un "
        "des identifiants de processus admis par Peppol.")
    assert (entry["balise_xml"], entry["ligne"], entry["valeur_recue"]) == ("/ubl:Invoice/cbc:ProfileID", 7, P01 + "x")
    scope = report["portee_validation"]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_en_violation"], scope["violations"]) == (
        55, 44, 1, 1)                                                       # lot 2 — avant : (48, 42, 1, 1)
    assert R007 in result.trace.rule_scope.evaluated and result.trace.rule_scope.violated == (R007,)
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_process_identifier_followed_by_a_comment_only_is_accepted(tmp_path):
    name = "pep_r16_r007_commentaire_en_fin.xml"
    model = parse_ubl_invoice(str(FIX / name))
    assert model.document_contexts[0].profile_ids == [P01]              # le commentaire ne fait pas partie de la valeur
    assert CHECKS[R007](model) == [] and peppol.evaluation_scope(IMPLEMENTATION_OF[R007], model) == EVALUATED
    report = _run(name, tmp_path).report
    assert report["erreurs"] == [] and report["code_statut"] == 250
    assert report["portee_validation"]["regles_evaluees"] == 44            # lot 2 — avant : 42


@pytest.mark.parametrize("values, violated", [
    ([P01], False),
    (["urn:peppol:france:billing:regulated"], False), (["urn:peppol:france:billing:non-regulated"], False),
    (["urn:peppol:bis:billing_with_response"], False),
    (["\n  " + P01 + "\t "], False),                  # normalize-space : espaces XML de bord ignorés
    ([P01 + "x"], True), (["x" + P01], True), ([P01.upper()], True),     # valeur entière, sensible à la casse
    ([P01.replace("billing:01", "billing: 01")], True),
    ([P01 + " "], True),                         # un espace insécable n'est pas un espace XML
    ([P01 + " " + P01], True),
    ([""], True), (["   "], True),
    ([], True),                                       # cbc:ProfileID absent : valeur vide, 'Unknown'
])
def test_r007_compares_the_whole_normalised_value_to_the_approved_identifiers(values, violated):
    model = _with_contexts(_context())
    model.document_contexts[0].profile_ids = list(values)
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R007], model) == EVALUATED
    errors = CHECKS[R007](model)
    assert bool(errors) is violated
    # Même décision que la variable officielle écrite mot pour mot à R15-b.
    assert (_official_profile(values[0] if values else None) == "Unknown") is violated


def test_r007_reads_the_root_only_and_is_reported_once():
    """$profile est une variable globale : elle lit les cbc:ProfileID de la
    racine du fichier, jamais ceux d'un élément de document placé plus bas."""
    nested_bad = _context(root=False)
    nested_bad.profile_ids = ["inconnu"]
    root_ok = _context()
    root_ok.profile_ids = [P01]
    assert CHECKS[R007](_with_contexts(root_ok, nested_bad)) == []
    root_bad = _context()
    root_bad.profile_ids = [P01 + "x"]
    nested_ok = _context(root=False)
    nested_ok.profile_ids = [P01]
    (error,) = CHECKS[R007](_with_contexts(root_bad, nested_ok))
    assert error.xml_tag == "/ubl:Invoice/cbc:ProfileID" and error.rule_id == R007
    # Plusieurs cbc:ProfileID à la racine (refusé par le schéma et par la reconnaissance) : erreur de type.
    several = _context()
    several.profile_ids = [P01, P01]
    model = _with_contexts(several)
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R007], model) == MULTIPLE_VALUES and CHECKS[R007](model) == []


# ============================================================
# R004 — identifiant de spécification : jamais violée, parfois non évaluable
# ============================================================

P_PREFIX = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"


@pytest.mark.parametrize("name, nodes", [
    ("pep_r16_r004_commentaire_puis_deux_points.xml", [P_PREFIX, "::x"]),
    ("pep_r16_r004_commentaire_au_milieu.xml", [P_PREFIX, "#suite"]),
])
def test_specification_identifier_split_by_a_comment_makes_r004_not_evaluable(monkeypatch, tmp_path, name, nodes):
    """Second cas limite prouvé hors dépôt, devenu test : un commentaire placé
    dans cbc:CustomizationID sépare deux nœuds texte ; l'assertion officielle
    échoue sur une erreur de type. Le document, reconnu sur son premier nœud
    texte, n'est pas rejeté (aucune violation ne peut être affirmée), mais R004
    est publiée NON ÉVALUABLE et n'est jamais comptée comme évaluée."""
    detection = detect_document(FIX / name)
    assert detection.resolved_profile_id == PROFILE_ID and detection.customization_id == nodes[0]
    model = parse_ubl_invoice(str(FIX / name))
    assert model.document_contexts[0].customization_id_text_nodes == [nodes]
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R004], model) == FRAGMENTED
    assert CHECKS[R004](model) == []
    spies = RuleSpies(monkeypatch)
    result = _run(name, tmp_path)
    report = result.report
    assert spies.count("PEPPOL-INV.PEPPOL-EN16931-R004") == 1
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250) and report["erreurs"] == []
    scope = report["portee_validation"]
    assert {"regle": R004, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE", "explication": FRAGMENTED_LABEL} in (
        scope["detail_non_evaluees"])
    # lot 2 — avant : (48, 42, 41), 7 règles non évaluées, « 41 règle(s) évaluée(s) ».
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (55, 44, 43)
    assert scope["regles_non_evaluees"] == 12
    summary = result.trace.rule_scope
    assert R004 in summary.called and R004 not in summary.evaluated and R004 not in summary.violated
    assert summary.not_evaluable == ((R004, "TEXTE_FRAGMENTE"),)
    assert scope["mention"] == (
        "Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (43 règle(s) évaluée(s)). La "
        "conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_r004_is_evaluated_and_true_for_every_other_recognised_document(tmp_path):
    for name in [REFERENCE, "pep_marqueur_suffixe_extension.xml", "pep_marqueur_espaces_xml.xml"] + [
            n for n in R16_FIXTURES if not n.startswith("pep_r16_r004_")]:
        model = parse_ubl_invoice(str(FIX / name))
        (nodes,) = model.document_contexts[0].customization_id_text_nodes
        assert len(nodes) == 1 and _official_r004(nodes[0]) is True, name
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[R004], model) == EVALUATED and CHECKS[R004](model) == []


def test_r004_never_emits_a_violation():
    """Sur un document reconnu, un seul nœud texte satisfait toujours
    l'assertion. Si elle était fausse (modèle incohérent avec la
    reconnaissance), la règle lève une exception : défaillance technique,
    jamais une violation ni un succès."""
    assert not any(template_id.startswith("peppol." + R004)
                   for template_id in message_templates.PEPPOL_INVOICE_REGISTRY.template_ids())
    for nodes in ([["x" + P_PREFIX]], [[P_PREFIX + "::a"]], [[""]], [[]], []):
        model = _with_contexts(_context())
        model.document_contexts[0].customization_id_text_nodes = nodes
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[R004], model) == EVALUATED
        with pytest.raises(ValueError) as error:
            CHECKS[R004](model)
        assert str(error.value) == "SPECIFICATION_IDENTIFIER_NOT_RECOGNISED"
    # Valeurs admises (préfixe, suffixe sans « :: », espaces XML de bord) : aucune violation.
    for text in (P_PREFIX, P_PREFIX + "#ext", "\n " + P_PREFIX + " \t", P_PREFIX + ":"):
        model = _with_contexts(_context())
        model.document_contexts[0].customization_id_text_nodes = [[text]]
        assert CHECKS[R004](model) == []
    # Plusieurs éléments cbc:CustomizationID (refusé par le schéma et par la reconnaissance) : erreur de type.
    model = _with_contexts(_context())
    model.document_contexts[0].customization_id_text_nodes = [[P_PREFIX], [P_PREFIX]]
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R004], model) == MULTIPLE_VALUES and CHECKS[R004](model) == []
    # Seule la racine — le document reconnu — est lue.
    nested = _context(root=False)
    nested.customization_id_text_nodes = []
    root = _context()
    root.customization_id_text_nodes = [[P_PREFIX]]
    assert CHECKS[R004](_with_contexts(root, nested)) == []


# ============================================================
# Fixtures du lot : violations exactes par le vrai pipeline
# ============================================================

def test_fixture_table_covers_every_fixture_of_the_lot():
    assert R16_FIXTURES == sorted(p.name for p in FIX.glob("pep_r16_*.xml"))
    assert len(R16_FIXTURES) == EXPECTED_R16_FIXTURE_COUNT
    # Chaque règle livrée a au moins une fixture qui la viole et une fixture du lot qui ne la viole pas.
    for rule_id in LOT_RULE_IDS:
        if rule_id == R004:
            # R004 n'émet jamais de violation : elle peut seulement être non évaluable.
            assert not any(rule_id in rules for rules in FIXTURE_VIOLATIONS.values())
            continue
        assert any(rule_id in rules for rules in FIXTURE_VIOLATIONS.values()), rule_id
        assert any(rule_id not in rules for rules in FIXTURE_VIOLATIONS.values()), rule_id
    # lot 2 — avant : 9 ; douze fixtures du lot 2 sont des cas valides ou des cas limites sans violation.
    assert sum(1 for rules in FIXTURE_VIOLATIONS.values() if not rules) == 9 + 12   # cas valides et cas limites


@pytest.mark.parametrize("name", R16_FIXTURES)
def test_fixture_violations_are_exact(tmp_path, name):
    expected = FIXTURE_VIOLATIONS[name]
    report = _run(name, tmp_path).report
    # Chaque fixture est conforme au schéma : la règle est atteinte après une validation XSD réussie.
    assert report["xsd_status"] == "PASSED" and report["xsd_used"] == "UBL-Invoice-2.1.xsd"
    assert report["profile_id"] == PROFILE_ID and report["validation_level"] == "SEMANTIC_RULES"
    assert report["processing_status"] == "COMPLETED" and report["ruleset_used"] == COMPOSITION
    assert _rules(report) == expected and report["nb_erreurs"] == len(expected)
    assert all(e["niveau"] == "REGLE METIER" and e["code"] == "REJ_SEMAN" for e in report["erreurs"])
    assert report["compliance_status"] == ("NON_COMPLIANT" if expected else "COMPLIANT")
    assert (report["code_statut"], report["statut"]) == ((251, "REJETEE") if expected else (250, "ACCEPTEE"))
    scope = report["portee_validation"]
    assert scope["regles_appelees"] == 55 and scope["violations"] == len(expected)      # lot 2 — avant : 48
    assert scope["regles_en_violation"] == len(set(expected))
    assert scope["regles_evaluees"] + scope["regles_non_evaluees"] == 55                # lot 2 — avant : 48
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_each_delivered_rule_is_violated_by_a_schema_valid_document(tmp_path):
    """Aucune des dix-sept règles n'est interceptée par le XSD : pour chacune,
    un document conforme au schéma OASIS UBL 2.1 Invoice la viole — ou, pour
    R004 (qui n'émet jamais de violation), la rend non évaluable.
    R16-b, lot 2 — attendu actualisé (avant : les neuf preuves du lot 1) : une
    preuve par règle du lot 2 s'ajoute."""
    r004 = _run("pep_r16_r004_commentaire_puis_deux_points.xml", tmp_path / "r004")
    assert r004.report["xsd_status"] == "PASSED" and r004.trace.rule_scope.not_evaluable == (
        (R004, "TEXTE_FRAGMENTE"),)
    proofs = {R007: "pep_r16_r007_texte_apres_commentaire.xml", R003: "pep_r16_r003_reference_absente.xml", R010: "pep_r16_r010_acheteur_sans_adresse.xml",
              R020: "pep_r16_r020_vendeur_sans_adresse.xml", R051: "pep_r16_r051_devise_total_differente.xml",
              R053: "pep_r16_r053_deux_totaux_ventiles.xml", R054: "pep_r16_r054_second_total_sans_devise.xml",
              R055: "pep_r16_r055_signes_opposes.xml", R005: "pep_r16_r005_devise_identique.xml",
              # Lot 2
              R040: "pep_r16_r040_montant_incoherent.xml", R041: "pep_r16_r041_pourcentage_sans_base.xml",
              R042: "pep_r16_r042_base_sans_pourcentage.xml", R043: "pep_r16_r043_indicateur_1.xml",
              R120: "pep_r16_r120_montant_net_incoherent.xml", R121: "pep_r16_r121_quantite_de_base_nulle.xml",
              R130: "pep_r16_r130_unite_differente.xml"}
    assert sorted(proofs) == sorted(rule for rule in LOT_RULE_IDS if rule != R004)
    for rule_id, name in proofs.items():
        report = _run(name, tmp_path / rule_id).report
        assert report["xsd_status"] == "PASSED" and rule_id in _rules(report), name


@pytest.mark.parametrize("name, rule_id", sorted(VIOLATION_DETAILS))
def test_violation_technical_fields_are_exact(tmp_path, name, rule_id):
    path, line, bt, field_name, received, expected = VIOLATION_DETAILS[(name, rule_id)]
    report = _run(name, tmp_path).report
    (entry,) = [e for e in report["erreurs"] if e["regle"] == rule_id][:1]
    assert entry["balise_xml"] == path and entry["ligne"] == line
    assert entry["champ_bt"] == bt and entry["nom_champ"] == field_name
    assert entry.get("valeur_recue") == received and entry.get("valeur_attendue") == expected
    # La ligne publiée est bien, dans le fichier, celle de l'élément désigné ; lorsque cet élément est absent
    # (c'est le défaut signalé), celle de l'élément qui le porterait — pour la racine, la fin de sa balise
    # ouvrante.
    source = (FIX / name).read_bytes().replace(b"\r\n", b"\n").decode("utf-8").split("\n")[line - 1]
    anchor = path.rsplit("/", 1)[1].split("[")[0]
    if "<" + anchor not in source:
        parent = path.rsplit("/", 2)[-2].split("[")[0].replace("ubl:", "")
        assert "<" + parent in source or (parent == "Invoice" and source.endswith('CommonBasicComponents-2">')), (
            source, path)


def test_every_violating_fixture_of_a_peppol_rule_has_its_technical_fields_frozen():
    frozen = {key for key in VIOLATION_DETAILS}
    for name, rules in FIXTURE_VIOLATIONS.items():
        if name in ("pep_r16_r051_devise_document_absente.xml", "pep_r16_multi_erreurs.xml",
                    "pep_r16_lot2_multi_erreurs.xml"):
            continue                                                    # mêmes règles, déjà figées une à une
        for rule_id in set(rules) & set(LOT_RULE_IDS):
            if name == "pep_r16_r005_devises_vides.xml" and rule_id != R005:
                continue
            assert (name, rule_id) in frozen, (name, rule_id)


def test_nine_amounts_are_reported_one_by_one_in_document_order(tmp_path):
    report = _run("pep_r16_r051_devise_document_absente.xml", tmp_path).report
    entries = [e for e in report["erreurs"] if e["regle"] == R051]
    assert [(e["nom_champ"], e["ligne"]) for e in entries] == [
        ("Montant total de TVA", 67), ("Base imposable d'une ventilation de TVA", 69),
        ("Montant de TVA d'une ventilation", 70), ("Total des lignes", 81), ("Montant total hors TVA", 82),
        ("Montant total TTC", 83), ("Montant à payer", 84), ("Montant net", 89), ("Prix unitaire", 101)]
    assert all(e["valeur_recue"] == "EUR" and e.get("valeur_attendue") is None for e in entries)


# ============================================================
# Facture de référence et exemples officiels : aucune violation
# ============================================================

def test_reference_invoice_runs_both_rulesets_without_any_violation(tmp_path):
    result = _run(REFERENCE, tmp_path)
    trace, report = result.trace, result.report
    assert trace.executed_steps == ["check_file", "detect_document", "load_resource_inventory", "resolve_schema",
                                    "validate_xsd", "resolve_parser", "parse", "resolve_rulesets", "dispatch_rules",
                                    "generate_report"]
    assert trace.stop_reason is None
    # La carte du plafond a disparu : les règles s'exécutent.
    assert report["erreurs"] == [] and report["nb_erreurs"] == 0
    assert "MAX_VALIDATION_LEVEL_REACHED" not in json.dumps(report, ensure_ascii=False)
    assert report["max_validation_level"] == "SEMANTIC_RULES" and report["validation_level"] == "SEMANTIC_RULES"
    assert report["processing_status"] == "COMPLETED" and report["compliance_status"] == "COMPLIANT"
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250)
    assert report["ruleset_used"] == COMPOSITION
    assert report["sources_validation"] == {
        "xsd": "UBL-Invoice-2.1.xsd", "regles_metier": "Rulesets exécutés : EN16931_CORE_INVOICE, PEPPOL_BIS_INVOICE"}
    assert report["portee_validation"] == {
        "couverture": "PARTIELLE",
        "referentiel": "Peppol BIS Billing 3.0",
        # lot 2 — avant : « 42 règle(s) évaluée(s) », 48 appelées, 42 applicables, 42 évaluées, 6 non évaluées.
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (44 règle(s) "
                    "évaluée(s)). La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie."),
        "regles_appelees": 55, "regles_applicables": 44, "regles_evaluees": 44, "regles_non_evaluees": 11,
        "regles_en_violation": 0, "violations": 0,
        "detail_non_evaluees": [
            {"regle": rule_id, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": NO_CONTEXT}
            for rule_id in REFERENCE_NOT_EVALUATED],
    }
    scope = trace.rule_scope
    assert scope.called == tuple(inv_rules.RULE_ID_BY_IMPLEMENTATION.values()) + LOT_RULE_IDS
    # lot 2 — avant : les neuf premières ; R120 et R121 sont évaluées pour toute facture (une ligne au moins).
    assert [rule for rule in scope.evaluated if rule.startswith("PEPPOL-")] == [
        R007, R004, R003, R010, R020, R051, R053, R054, R055, R120, R121]
    # JSON écrit : identique au rapport en mémoire ; aucune attribution AIFE.
    written = _written(report)
    assert written == {k: v for k, v in report.items() if k != "_filepath"}
    assert list(written)[:13] == ["facture_id", "date_validation", "document_type", "format_detecte", "xsd_used",
                                  "profil", "statut", "code_statut", "nb_erreurs", "erreurs", "score_anomalie",
                                  "interpretation_anomalie", "sources_validation"]
    text = json.dumps(written, ensure_ascii=False)
    assert "AIFE" not in text and "F1BASE" not in text


@pytest.mark.parametrize("name", [
    REFERENCE, "pep_valide_processus_02_reponse.xml", "pep_valide_processus_france_regulated.xml",
    "pep_valide_processus_france_non_regulated.xml", "pep_donnees_multi_taux_remise_charge.xml",
    "pep_marqueur_suffixe_extension.xml", "pep_marqueur_espaces_xml.xml", "pep_version_ubl_2_1.xml"])
def test_recognised_valid_fixtures_of_r15b_have_no_violation(tmp_path, name):
    report = _run(name, tmp_path).report
    assert report["profile_id"] == PROFILE_ID and report["ruleset_used"] == COMPOSITION
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT" and report["code_statut"] == 250
    # lot 2 — avant : 48 règles appelées.
    assert report["portee_validation"]["regles_appelees"] == 55 and report["portee_validation"]["violations"] == 0


# exemple officiel -> (règles évaluées, règles non évaluées) : écrit à la main puis confronté au pipeline.
# R16-b, lot 2 — attendus actualisés. Avant (48 règles) : 48, 47, 45, 45, 39, 39, 39, 45 règles évaluées, et
# les mêmes listes sans les règles du lot 2. Désormais (55 règles) : R120 et R121 sont évaluées partout ; R040
# et R043 dès qu'une remise ou une charge atteint leur règle de contexte ; R130 pour le seul exemple qui porte
# une quantité de base de prix ; aucun exemple ne porte un pourcentage sans base ni une base sans pourcentage
# (R041 et R042 sans contexte).
_NO_ITEM = [R040, R041, R042, R043, R130]
_E_O_Z = ["BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09", "BR-32", "BR-33", "BR-37", "BR-38", R005] + _NO_ITEM
REAL_SCOPE = {
    "valid/Allowance-example.xml": (53, [R041, R042]),
    "valid/Vat-category-S.xml": (51, [R005, R041, R042, R130]),
    "valid/base-example.xml": (49, ["BR-32", "BR-33", R005, R041, R042, R130]),
    "valid/sales-order-example.xml": (49, ["BR-32", "BR-33", R005, R041, R042, R130]),
    "valid/vat-category-E.xml": (41, _E_O_Z),
    "valid/vat-category-O.xml": (41, _E_O_Z),
    "valid/vat-category-Z.xml": (41, _E_O_Z),
    "edge/base-negative-inv-correction.xml": (49, ["BR-32", "BR-33", R005, R041, R042, R130]),
}


def test_real_sample_table_is_the_tracked_list():
    assert tuple(sorted(REAL_SCOPE)) == tuple(sorted(REAL_INVOICES)) and len(REAL_INVOICES) == 8
    assert sorted(p.name for p in (REAL / "valid").iterdir()) == sorted(
        Path(name).name for name in REAL_INVOICES if name.startswith("valid/"))
    assert [p.name for p in (REAL / "edge").iterdir()] == ["base-negative-inv-correction.xml"]


@pytest.mark.parametrize("name", REAL_INVOICES)
def test_official_peppol_examples_pass_the_48_rules_without_any_violation(monkeypatch, tmp_path, name):
    """R16-b, lot 2 — attendu actualisé (nom conservé) : 55 règles appelées (avant : 48)."""
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(REAL / name), output_dir=str(tmp_path)).report
    assert report["profile_id"] == PROFILE_ID and report["xsd_status"] == "PASSED"
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT"
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250) and report["ruleset_used"] == COMPOSITION
    evaluated, not_evaluated = REAL_SCOPE[name]
    scope = report["portee_validation"]
    assert scope["regles_appelees"] == 55 and scope["regles_evaluees"] == evaluated and scope["violations"] == 0
    assert [d["regle"] for d in scope["detail_non_evaluees"]] == not_evaluated
    assert all(d["statut"] == "NON_APPLICABLE" for d in scope["detail_non_evaluees"])
    assert "extension_non_evaluee" not in scope


# ============================================================
# Portée : NON_APPLICABLE, NON_EVALUABLE
# ============================================================

def test_evaluation_scope_of_the_reference_invoice():
    model = _reference()
    assert {rule: peppol.evaluation_scope(IMPLEMENTATION_OF[rule], model) for rule in LOT_RULE_IDS} == {
        R007: EVALUATED, R004: EVALUATED, R003: EVALUATED, R010: EVALUATED, R020: EVALUATED, R051: EVALUATED, R053: EVALUATED, R054: EVALUATED,
        R055: EVALUATED, R005: NOT_APPLICABLE,
        # Lot 2 (ajout) : ni remise ni charge, pas de quantité de base de prix ; une ligne.
        R040: NOT_APPLICABLE, R041: NOT_APPLICABLE, R042: NOT_APPLICABLE, R043: NOT_APPLICABLE,
        R120: EVALUATED, R121: EVALUATED, R130: NOT_APPLICABLE}


@pytest.mark.parametrize("rule_id, attribute, code", [
    (R007, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R004, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R003, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R053, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R054, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R055, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R010, "customer_parties", "CUSTOMER_PARTIES_UNDETERMINED"),
    (R020, "supplier_parties", "SUPPLIER_PARTIES_UNDETERMINED"),
    (R051, "amount_occurrences", "AMOUNT_OCCURRENCES_UNDETERMINED"),
    (R005, "tax_currency_code_occurrences", "TAX_CURRENCY_CODES_UNDETERMINED"),
    # Lot 2 (ajout)
    (R040, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R041, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R042, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R043, "allowance_charge_contexts", "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED"),
    (R120, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (R121, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (R130, "price_base_quantities", "PRICE_BASE_QUANTITIES_UNDETERMINED"),
])
def test_absent_context_is_not_applicable_and_an_unfilled_model_is_a_technical_failure(rule_id, attribute, code):
    model = _reference()
    setattr(model, attribute, [])
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[rule_id], model) == NOT_APPLICABLE
    assert CHECKS[rule_id](model) == []
    # Liste non remplie par le parser : précondition indisponible, jamais une violation ni un succès.
    setattr(model, attribute, None)
    for call in (lambda: CHECKS[rule_id](model), lambda: peppol.evaluation_scope(IMPLEMENTATION_OF[rule_id], model)):
        with pytest.raises(ValueError) as error:
            call()
        assert str(error.value) == code


def test_r010_not_applicable_is_reported_and_never_counted_as_evaluated(tmp_path):
    result = _run("pep_r16_r010_acheteur_sans_partie.xml", tmp_path)
    scope = result.report["portee_validation"]
    assert {"regle": R010, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": NO_CONTEXT} in (
        scope["detail_non_evaluees"])
    assert R010 not in result.trace.rule_scope.evaluated and R010 in result.trace.rule_scope.called
    assert R020 in result.trace.rule_scope.evaluated
    assert R010 not in _rules(result.report)


def test_r005_not_evaluable_is_reported_and_never_counted_as_evaluated_nor_violated(tmp_path):
    """Un commentaire placé dans cbc:TaxCurrencyCode sépare deux nœuds texte :
    « normalize-space(text()) » échoue sur une erreur de type. La règle n'est ni
    violée ni satisfaite ; le rapport le dit."""
    name = "pep_r16_r005_commentaire_dans_code.xml"
    model = parse_ubl_invoice(str(FIX / name))
    (occurrence,) = model.tax_currency_code_occurrences
    assert occurrence.text_nodes == ["US", "D"] and occurrence.sibling_document_currency_text_nodes == ["EUR"]
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R005], model) == FRAGMENTED
    assert CHECKS[R005](model) == []
    result = _run(name, tmp_path)
    scope = result.report["portee_validation"]
    assert {"regle": R005, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE", "explication": FRAGMENTED_LABEL} in (
        scope["detail_non_evaluees"])
    # lot 2 — avant : (48, 43, 42) et 6 règles non évaluées.
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (55, 45, 44)
    assert scope["regles_non_evaluees"] == 11 and R005 not in result.trace.rule_scope.evaluated
    assert result.trace.rule_scope.not_evaluable == ((R005, "TEXTE_FRAGMENTE"),)
    # Les autres règles lisent la valeur textuelle de l'élément (« USD ») : R054 et R055 sont satisfaites.
    assert result.report["erreurs"] == [] and R055 in result.trace.rule_scope.evaluated
    (context,) = model.document_contexts
    assert context.tax_currency_codes == ["USD"]


def test_r005_not_evaluable_when_the_parent_carries_several_document_currency_texts():
    model = _reference()
    model.tax_currency_code_occurrences = [
        UblTaxCurrencyCodeOccurrence(text_nodes=["USD"], sibling_document_currency_text_nodes=["EUR", "EUR"])]
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R005], model) == MULTIPLE_VALUES
    assert CHECKS[R005](model) == []
    # Deux causes, deux motifs : plusieurs éléments cbc:DocumentCurrencyCode (valeurs multiples), ou un seul
    # élément dont le texte est coupé par un commentaire (texte fragmenté).
    for count, expected in ((2, MULTIPLE_VALUES), (1, FRAGMENTED), (None, MULTIPLE_VALUES)):
        model.tax_currency_code_occurrences = [UblTaxCurrencyCodeOccurrence(
            text_nodes=["USD"], sibling_document_currency_text_nodes=["EU", "R"], sibling_document_currency_count=count)]
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[R005], model) == expected, count
        assert CHECKS[R005](model) == []
    parsed = parse_ubl_invoice(str(FIX / "pep_r16_r005_devise_espaces.xml"))
    assert [o.sibling_document_currency_count for o in parsed.tax_currency_code_occurrences] == [1]
    absent = parse_ubl_invoice(str(FIX / "pep_r16_r051_devise_document_absente.xml"))
    assert absent.tax_currency_code_occurrences == []


def test_r055_not_evaluable_states():
    usd = _amount("38.50", "USD")
    eur = _amount("40.00", "EUR", has_subtotal=True)
    # Plusieurs codes : normalize-space() reçoit plusieurs éléments (erreur de type).
    for kwargs in (dict(tax=("USD", "USD")), dict(tax=("USD",), document=("EUR", "EUR"))):
        model = _with_contexts(_context(totals=[_total(eur, subtotals=True), _total(usd)], **kwargs))
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == MULTIPLE_VALUES
        assert CHECKS[R055](model) == []
    # … sauf sans aucun montant : le prédicat n'est alors jamais évalué, les séquences sont vides (violation).
    model = _with_contexts(_context(tax=("USD", "USD"), totals=[]))
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == EVALUATED
    assert len(CHECKS[R055](model)) == 1
    # Montant comparé non convertible en nombre (impossible après le XSD à la racine).
    for text in ("abc", "", "12,5", "1 000", "0x10", "+INF"):
        model = _with_contexts(_context(tax=("USD",), totals=[_total(eur, subtotals=True), _total(_amount(text, "USD"))]))
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == UNREADABLE, text
        assert CHECKS[R055](model) == []
    # Un montant illisible exprimé dans une autre devise n'entre dans aucune des deux séquences.
    model = _with_contexts(_context(tax=("USD",), totals=[_total(eur, subtotals=True), _total(usd), _total(_amount("abc", "GBP"))]))
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == EVALUATED and CHECKS[R055](model) == []
    # Sans devise de comptabilisation, rien n'est comparé.
    model = _with_contexts(_context(tax=(), document=("EUR", "EUR"), totals=[_total(_amount("abc", "EUR"))]))
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == EVALUATED and CHECKS[R055](model) == []


def test_a_not_evaluated_rule_is_never_counted_as_satisfied(tmp_path):
    for name in R16_FIXTURES:
        result = _run(name, tmp_path / name)
        scope, summary = result.report["portee_validation"], result.trace.rule_scope
        not_evaluated = [d["regle"] for d in scope["detail_non_evaluees"]]
        assert scope["regles_evaluees"] == len(summary.evaluated) == 55 - len(not_evaluated), name   # lot 2 — avant : 48
        assert not set(not_evaluated) & set(summary.evaluated), name
        assert not set(not_evaluated) & set(_rules(result.report)), name


# ============================================================
# R003 — cbc:BuyerReference or cac:OrderReference/cbc:ID
# ============================================================

@pytest.mark.parametrize("buyer, order, violated", [
    (["REF"], [], False), ([], ["BC-1"], False), (["REF"], ["BC-1"], False),
    ([""], [], False),                 # élément présent et vide : il existe
    ([], [""], False), (["  "], [], False), ([" "], [], False),
    ([], [], True),
])
def test_r003_is_an_existence_test(buyer, order, violated):
    model = _with_contexts(_context(buyer=buyer, order=order))
    assert bool(CHECKS[R003](model)) is violated


def test_r003_reads_the_direct_children_of_each_document_element_only():
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    root, inner = nested.document_contexts
    assert (root.is_root, root.buyer_references, root.location.path) == (True, ["SERVICE-ACHATS-01"], "/ubl:Invoice")
    assert (inner.is_root, inner.buyer_references, inner.order_reference_ids) == (False, [], [])
    assert inner.location.path == EXTENSION + "/ubl:Invoice" and inner.location.line == 10
    (error,) = CHECKS[R003](nested)
    assert error.xml_tag == EXTENSION + "/ubl:Invoice/cbc:BuyerReference"
    # Une référence de commande placée dans une ligne n'est pas celle du document.
    model = _reference()
    assert model.document_contexts[0].order_reference_ids == []
    order_only = parse_ubl_invoice(str(FIX / "pep_r16_r003_commande_seule.xml"))
    assert order_only.document_contexts[0].order_reference_ids == ["BC-2026-0007"]
    assert order_only.document_contexts[0].buyer_references == []
    empty = parse_ubl_invoice(str(FIX / "pep_r16_r003_reference_vide.xml"))
    assert empty.document_contexts[0].buyer_references == [""] and empty.buyer_reference is None


# ============================================================
# R010 / R020 — cbc:EndpointID
# ============================================================

@pytest.mark.parametrize("rule_id, attribute, other_rule", [
    (R010, "customer_parties", R020), (R020, "supplier_parties", R010)])
def test_endpoint_rules_are_existence_tests_on_each_party(rule_id, attribute, other_rule):
    model = _reference()
    location = XmlLocation(path="/ubl:Invoice/x/cac:Party", line=7)
    for endpoints, violated in (([], True), ([""], False), (["  "], False), (["0088:1"], False), (["a", "b"], False)):
        setattr(model, attribute, [UblPartyOccurrence(endpoint_ids=endpoints, location=location)])
        assert bool(CHECKS[rule_id](model)) is violated, endpoints
        assert CHECKS[other_rule](model) == []                         # l'autre partie n'est pas lue
    # Chaque cac:Party du contexte est contrôlé : une violation par partie sans adresse.
    setattr(model, attribute, [UblPartyOccurrence(endpoint_ids=[], location=location),
                               UblPartyOccurrence(endpoint_ids=["x"], location=location),
                               UblPartyOccurrence(endpoint_ids=[], location=location)])
    errors = CHECKS[rule_id](model)
    assert len(errors) == 2 and {e.xml_tag for e in errors} == {"/ubl:Invoice/x/cac:Party/cbc:EndpointID"}
    assert {e.line for e in errors} == {7}


def test_parties_are_read_wherever_they_are():
    model = parse_ubl_invoice(str(FIX / "pep_r16_r010_partie_dans_extension.xml"))
    assert [(p.location.path, p.endpoint_ids) for p in model.customer_parties] == [
        (EXTENSION + "/cac:AccountingCustomerParty/cac:Party", []),
        ("/ubl:Invoice/cac:AccountingCustomerParty/cac:Party", ["98765432400019"])]
    assert [(p.location.path, p.endpoint_ids) for p in model.supplier_parties] == [
        ("/ubl:Invoice/cac:AccountingSupplierParty/cac:Party", ["12345678200077"])]
    empty = parse_ubl_invoice(str(FIX / "pep_r16_r010_adresse_vide.xml"))
    assert empty.customer_parties[0].endpoint_ids == [""] and empty.buyer.endpoint_id is None
    without = parse_ubl_invoice(str(FIX / "pep_r16_r010_acheteur_sans_partie.xml"))
    assert without.customer_parties == [] and len(without.supplier_parties) == 1


# ============================================================
# R051 — @currencyID = $documentCurrencyCode
# ============================================================

R051_CONTEXT_NAMES = (
    "cbc:Amount", "cbc:BaseAmount", "cbc:PriceAmount", "cbc:TaxableAmount", "cbc:LineExtensionAmount",
    "cbc:TaxExclusiveAmount", "cbc:TaxInclusiveAmount", "cbc:AllowanceTotalAmount", "cbc:ChargeTotalAmount",
    "cbc:PrepaidAmount", "cbc:PayableRoundingAmount", "cbc:PayableAmount")


def _r051_model(amounts, document=("EUR",)):
    model = _with_contexts(_context(document=document))
    model.amount_occurrences = list(amounts)
    return model


def test_r051_context_is_the_fourteen_alternatives_of_the_official_rule():
    # Douze noms d'éléments visés où qu'ils soient, quel que soit leur parent…
    for name in R051_CONTEXT_NAMES:
        for parent in ("cac:LegalMonetaryTotal", "cac:AllowanceCharge", "cac:TaxTotal", "x:Autre", None):
            model = _r051_model([_amount("1.00", "USD", element=name, parent=parent)])
            assert len(CHECKS[R051](model)) == 1, (name, parent)
    # … et cbc:TaxAmount sous deux formes seulement.
    cases = [("cac:TaxSubtotal", None, True), ("cac:TaxTotal", True, True),
             ("cac:TaxTotal", False, False),      # total sans ventilation : montant en devise de comptabilisation
             ("cac:TaxTotal", None, False), ("x:Autre", None, False), (None, None, False)]
    for parent, has_subtotal, in_context in cases:
        model = _r051_model([_amount("1.00", "USD", parent=parent, has_subtotal=has_subtotal)])
        assert bool(CHECKS[R051](model)) is in_context, (parent, has_subtotal)
        assert (peppol.evaluation_scope(IMPLEMENTATION_OF[R051], model) == EVALUATED) is in_context
    # Aucun autre élément de montant n'est visé (cbc:PaidAmount, cbc:RoundingAmount…).
    for name in ("cbc:PaidAmount", "cbc:RoundingAmount", "cbc:TransactionCurrencyTaxAmount", "cbc:Quantity"):
        assert CHECKS[R051](_r051_model([_amount("1.00", "USD", element=name, parent="x:Autre")])) == []


@pytest.mark.parametrize("currency, document, violated", [
    ("EUR", ("EUR",), False),
    ("USD", ("EUR",), True),
    ("eur", ("EUR",), True),                      # sensible à la casse
    ("EUR ", ("EUR",), True), (" EUR", ("EUR",), True),      # aucune normalisation de l'attribut
    ("EUR", (" EUR ",), True),                    # ni de la valeur de l'élément
    (" EUR ", (" EUR ",), False),                 # caractère pour caractère
    ("EUR", ("EUR\n",), True),
    ("", ("EUR",), True), ("", ("",), False),
    (None, ("EUR",), True),                       # sans attribut : comparaison fausse
    ("EUR", (), True), (None, (), True),          # sans devise de la facture : comparaison fausse
    ("USD", ("EUR", "USD"), False),               # comparaison générale : une valeur suffit
    ("GBP", ("EUR", "USD"), True),
])
def test_r051_compares_the_attribute_to_the_document_currency_character_by_character(currency, document, violated):
    model = _r051_model([_amount("10.00", currency, element="cbc:PayableAmount", parent="cac:LegalMonetaryTotal")],
                        document=document)
    assert bool(CHECKS[R051](model)) is violated


def test_r051_uses_the_document_currency_of_the_root_only():
    """$documentCurrencyCode = /*/cbc:DocumentCurrencyCode : la devise de la
    racine du fichier, y compris pour un montant placé dans un autre élément de
    document."""
    amount = _amount("10.00", "USD", element="cbc:PayableAmount", parent="cac:LegalMonetaryTotal")
    model = _with_contexts(_context(document=("EUR",)), _context(document=("USD",), root=False))
    model.amount_occurrences = [amount]
    assert len(CHECKS[R051](model)) == 1
    model = _with_contexts(_context(document=("USD",)), _context(document=("EUR",), root=False))
    model.amount_occurrences = [amount]
    assert CHECKS[R051](model) == []
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    inner = [a for a in nested.amount_occurrences if a.location.path.startswith(EXTENSION)]
    assert [a.element for a in inner] == ["cbc:PayableAmount", "cbc:LineExtensionAmount", "cbc:PriceAmount"]
    assert CHECKS[R051](nested) == []                                   # tous en EUR, devise de la racine


def test_amount_occurrences_are_read_wherever_they_are_in_document_order():
    model = _reference()
    assert [(a.element, a.parent, a.parent_has_tax_subtotal, a.raw_text, a.currency_id, a.location.line)
            for a in model.amount_occurrences] == [
        ("cbc:TaxAmount", "cac:TaxTotal", True, "40.00", "EUR", 68),
        ("cbc:TaxableAmount", "cac:TaxSubtotal", None, "200.00", "EUR", 70),
        ("cbc:TaxAmount", "cac:TaxSubtotal", None, "40.00", "EUR", 71),
        ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal", None, "200.00", "EUR", 82),
        ("cbc:TaxExclusiveAmount", "cac:LegalMonetaryTotal", None, "200.00", "EUR", 83),
        ("cbc:TaxInclusiveAmount", "cac:LegalMonetaryTotal", None, "240.00", "EUR", 84),
        ("cbc:PayableAmount", "cac:LegalMonetaryTotal", None, "240.00", "EUR", 85),
        ("cbc:LineExtensionAmount", "cac:InvoiceLine", None, "200.00", "EUR", 90),
        ("cbc:PriceAmount", "cac:Price", None, "100.00", "EUR", 102),
    ]
    assert [a.location.credit_note_line for a in model.amount_occurrences] == [None] * 7 + [1, 1]
    multi = parse_ubl_invoice(str(FIX / "pep_donnees_multi_taux_remise_charge.xml"))
    totals = [(a.parent_has_tax_subtotal, a.raw_text, a.currency_id) for a in multi.amount_occurrences
              if a.element == "cbc:TaxAmount" and a.parent == "cac:TaxTotal"]
    assert totals == [(True, "35.00", "EUR"), (False, "38.50", "USD")]
    assert {a.element for a in multi.amount_occurrences} >= {"cbc:Amount", "cbc:BaseAmount", "cbc:AllowanceTotalAmount",
                                                             "cbc:ChargeTotalAmount"}
    # Le total en USD (sans ventilation) n'est pas visé ; tous les autres montants sont en EUR.
    assert CHECKS[R051](multi) == []
    assert [a.raw_text for a in multi.amount_occurrences if a.currency_id != "EUR"] == ["38.50"]


# ============================================================
# R053 / R054 — dénombrements exacts
# ============================================================

@pytest.mark.parametrize("with_subtotals, without, violated", [
    (1, 0, False), (1, 1, False), (1, 3, False), (0, 0, True), (0, 2, True), (2, 0, True), (3, 1, True)])
def test_r053_counts_the_tax_totals_carrying_breakdowns(with_subtotals, without, violated):
    totals = [_total(subtotals=True) for _ in range(with_subtotals)] + [_total() for _ in range(without)]
    model = _with_contexts(_context(totals=totals))
    errors = CHECKS[R053](model)
    assert bool(errors) is violated
    if violated:
        assert (errors[0].received_value, errors[0].expected_value) == (str(with_subtotals), "1")


@pytest.mark.parametrize("tax, without, violated", [
    ((), 0, False), ((), 1, True), ((), 2, True),
    (("USD",), 1, False), (("USD",), 0, True), (("USD",), 2, True),
    (("",), 1, False), (("",), 0, True),          # cbc:TaxCurrencyCode présent et vide : il existe
    (("USD", "GBP"), 1, False),                   # plusieurs éléments : le test d'existence reste vrai
])
def test_r054_expects_one_total_without_breakdown_if_and_only_if_a_tax_currency_is_declared(tax, without, violated):
    totals = [_total(subtotals=True)] + [_total() for _ in range(without)]
    model = _with_contexts(_context(tax=tax, totals=totals))
    errors = CHECKS[R054](model)
    assert bool(errors) is violated
    if violated:
        assert (errors[0].received_value, errors[0].expected_value) == (str(without), "1" if tax else "0")


def test_each_document_element_is_a_context_of_the_counting_rules():
    model = _with_contexts(_context(totals=[_total(subtotals=True)]),
                           _context(totals=[_total(), _total()], root=False))
    assert CHECKS[R053](model)[0].received_value == "0" and len(CHECKS[R053](model)) == 1
    assert CHECKS[R054](model)[0].received_value == "2" and len(CHECKS[R054](model)) == 1
    parsed = parse_ubl_invoice(str(FIX / "pep_r16_r054_deux_totaux_sans_ventilation.xml"))
    (context,) = parsed.document_contexts
    assert [(t.has_subtotals, [a.raw_text for a in t.tax_amounts], t.location.line) for t in context.tax_totals] == [
        (True, ["40.00"], 68), (False, ["38.50"], 82), (False, ["1.00"], 85)]
    assert context.tax_currency_codes == ["USD"] and context.document_currency_codes == ["EUR"]


# ============================================================
# R055 — comparaisons générales de séquences
# ============================================================

def _r055_model(tax_amounts, document_amounts, tax=("USD",), document=("EUR",)):
    totals = [_total(*[_amount(text, "EUR", has_subtotal=True) for text in document_amounts], subtotals=True),
              _total(*[_amount(text, "USD") for text in tax_amounts])]
    return _with_contexts(_context(tax=tax, document=document, totals=totals))


@pytest.mark.parametrize("tax_amounts, document_amounts, violated", [
    (["38.50"], ["40.00"], False),                # deux montants positifs
    (["-38.50"], ["-40.00"], False),              # deux montants négatifs
    (["0"], ["40.00"], False), (["0.00"], ["-40.00"], False),      # zéro satisfait les deux comparaisons
    (["38.50"], ["0"], False), (["-38.50"], ["-0.00"], False), (["0"], ["0"], False),
    (["-38.50"], ["40.00"], True),                # signes opposés
    (["38.50"], ["-40.00"], True),
    (["0.01"], ["-0.01"], True),
    (["38.50", "-1.00"], ["40.00"], False),       # comparaison générale : un élément de la séquence suffit
    (["-38.50", "-1.00"], ["40.00"], True),
    (["-38.50"], ["40.00", "-2.00"], False),
    ([], ["40.00"], True),                        # séquence vide : comparaison fausse
    (["38.50"], [], True),
    ([], [], True),
    (["1e2"], ["40.00"], False),                  # converti en xs:double (hors schéma)
    (["-1E2"], ["40.00"], True),
    (["0." + "0" * 400 + "1"], ["-40.00"], False),    # xs:double : une valeur trop petite vaut zéro
    ([" 38.50\n"], ["\t40.00 "], False),          # espaces XML ignorés par la conversion
])
def test_r055_general_comparisons(tax_amounts, document_amounts, violated):
    model = _r055_model(tax_amounts, document_amounts)
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R055], model) == EVALUATED
    assert bool(CHECKS[R055](model)) is violated


def test_r055_is_satisfied_without_a_tax_currency_whatever_the_amounts():
    for tax_amounts, document_amounts in ((["-38.50"], ["40.00"]), ([], []), (["38.50"], [])):
        assert CHECKS[R055](_r055_model(tax_amounts, document_amounts, tax=())) == []


def test_r055_selects_the_amounts_by_exact_attribute_against_the_normalised_codes():
    # Code entouré d'espaces XML : normalize-space() le ramène à « USD ».
    assert CHECKS[R055](_r055_model(["-38.50"], ["40.00"], tax=(" USD\n",))) != []
    assert CHECKS[R055](_r055_model(["38.50"], ["40.00"], tax=(" USD\n",), document=("\tEUR ",))) == []
    # L'attribut, lui, n'est pas normalisé : « USD » suivi d'une espace n'est pas « USD ».
    totals = [_total(_amount("40.00", "EUR", has_subtotal=True), subtotals=True), _total(_amount("38.50", "USD "))]
    assert len(CHECKS[R055](_with_contexts(_context(tax=("USD",), totals=totals)))) == 1
    # Seuls les montants des cac:TaxTotal enfants directs du document sont lus, dans les deux devises.
    totals = [_total(_amount("40.00", "EUR", has_subtotal=True), subtotals=True), _total(_amount("38.50", "USD")),
              _total(_amount("-5.00", "GBP"))]
    assert CHECKS[R055](_with_contexts(_context(tax=("USD",), totals=totals))) == []
    # Même devise des deux côtés (R005 violée par ailleurs) : la même séquence est comparée à elle-même.
    totals = [_total(_amount("40.00", "EUR", has_subtotal=True), subtotals=True)]
    assert CHECKS[R055](_with_contexts(_context(tax=("EUR",), totals=totals))) == []
    # Sans devise de la facture : le code comparé est vide, aucun montant ne le porte.
    totals = [_total(_amount("40.00", "EUR", has_subtotal=True), subtotals=True), _total(_amount("38.50", "USD"))]
    assert len(CHECKS[R055](_with_contexts(_context(tax=("USD",), document=(), totals=totals)))) == 1


# ============================================================
# R005 — not(normalize-space(text()) = normalize-space(../cbc:DocumentCurrencyCode/text()))
# ============================================================

@pytest.mark.parametrize("tax_nodes, document_nodes, violated", [
    (["USD"], ["EUR"], False),
    (["EUR"], ["EUR"], True),
    ([" EUR "], ["EUR"], True), (["EUR"], ["\n EUR\t"], True),      # normalize-space des deux côtés
    (["eur"], ["EUR"], False),                    # sensible à la casse
    (["EUR "], ["EUR"], False),              # un espace insécable n'est pas un espace XML
    (["EUR"], [], False),                         # devise de la facture absente : '' ≠ « EUR »
    ([], ["EUR"], False),                         # élément vide : '' ≠ « EUR »
    ([], [], True),                               # deux valeurs vides sont égales
    (["  "], [], True), ([], [" \n"], True),
])
def test_r005_compares_the_normalised_texts(tax_nodes, document_nodes, violated):
    model = _reference()
    model.tax_currency_code_occurrences = [UblTaxCurrencyCodeOccurrence(
        text_nodes=tax_nodes, sibling_document_currency_text_nodes=document_nodes,
        location=XmlLocation(path="/ubl:Invoice/cbc:TaxCurrencyCode", line=14, document_level=True))]
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[R005], model) == EVALUATED
    assert bool(CHECKS[R005](model)) is violated


def test_tax_currency_code_is_read_wherever_it_is_with_its_own_parent():
    model = parse_ubl_invoice(str(FIX / "pep_r16_r005_devise_espaces.xml"))
    (occurrence,) = model.tax_currency_code_occurrences
    assert occurrence.text_nodes == [" EUR "] and occurrence.sibling_document_currency_text_nodes == ["EUR"]
    assert occurrence.location.path == "/ubl:Invoice/cbc:TaxCurrencyCode" and occurrence.location.document_level
    empty = parse_ubl_invoice(str(FIX / "pep_r16_r005_devises_vides.xml"))
    (occurrence,) = empty.tax_currency_code_occurrences
    assert occurrence.text_nodes == [] and occurrence.sibling_document_currency_text_nodes == []
    assert empty.document_contexts[0].tax_currency_codes == [""]
    assert empty.document_contexts[0].document_currency_codes == [""]
    assert _reference().tax_currency_code_occurrences == []
    # Chaque occurrence est contrôlée avec le cbc:DocumentCurrencyCode de son propre parent.
    model = _reference()
    model.tax_currency_code_occurrences = [
        UblTaxCurrencyCodeOccurrence(text_nodes=["USD"], sibling_document_currency_text_nodes=["EUR"]),
        UblTaxCurrencyCodeOccurrence(text_nodes=["GBP"], sibling_document_currency_text_nodes=["GBP"],
                                     location=XmlLocation(path="/ubl:Invoice/x/cbc:TaxCurrencyCode", line=9))]
    (error,) = CHECKS[R005](model)
    assert error.xml_tag == "/ubl:Invoice/x/cbc:TaxCurrencyCode" and error.received_value == "GBP"


# ============================================================
# Modèle : ajout seulement ; les règles ne le modifient pas
# ============================================================

NEW_MODEL_FIELDS = ("document_contexts", "supplier_parties", "customer_parties", "tax_currency_code_occurrences",
                    "amount_occurrences",
                    # Lot 2 (ajout)
                    "allowance_charge_contexts", "line_contexts", "price_base_quantities")


def test_model_extension_is_additive_and_leaves_the_existing_data_untouched():
    model = _reference()
    for name in NEW_MODEL_FIELDS:
        assert isinstance(getattr(model, name), list), name
    # Valeurs par défaut : non déterminé (None) pour un modèle construit sans parser.
    from models.ubl_invoice import UblInvoice
    blank = UblInvoice()
    assert all(getattr(blank, name) is None for name in NEW_MODEL_FIELDS)
    # Les données lues par les règles EN 16931 sont celles de R16-a (valeurs écrites à la main).
    assert (model.invoice_id, model.buyer_reference, model.order_reference_id) == ("FA-2026-0042", "SERVICE-ACHATS-01", None)
    assert (model.document_currency_code, model.tax_currency_code) == ("EUR", None)
    assert (model.seller.endpoint_id, model.seller.endpoint_scheme_id) == ("12345678200077", "0009")
    assert model.buyer.endpoint_id == "98765432400019" and len(model.tax_totals) == 1 == len(model.all_tax_totals)
    assert model.tax_totals[0].tax_amount.raw_text == "40.00" and model.tax_totals[0].location.path == "/ubl:Invoice/cac:TaxTotal"
    assert model.monetary_total.payable_amount.currency_id == "EUR" and [line.line_id for line in model.lines] == ["1"]


def test_rules_do_not_mutate_the_model():
    for name in (REFERENCE, "pep_r16_multi_erreurs.xml", "pep_r16_r005_devises_vides.xml",
                 "pep_r16_r003_document_dans_extension.xml", "pep_r16_lot2_multi_erreurs.xml",
                 "pep_r16_r040_document_dans_extension.xml", "pep_r16_r120_ligne_avoir_dans_extension.xml",
                 "pep_r16_r120_precision_de_division.xml", "pep_r16_r043_indicateur_commentaire.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        before = copy.deepcopy(model)
        for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS:
            function(model)
            peppol.evaluation_scope(implementation_id, model)
        assert model == before, name


# ============================================================
# Mention d'extension (décision BT-24) — bloc de portée
# ============================================================

P = "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
SUFFIX = "#conformant#urn:exemple:extension:1.0"
EXTENSION_SENTENCE = (" Le document déclare une extension de la spécification Peppol (« #conformant#urn:exemple:"
                      "extension:1.0 ») : ses règles ne sont pas contrôlées.")
# R16-b, lot 2 — attendu actualisé (avant : « 42 règle(s) évaluée(s) »).
SUCCESS_MENTION = ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (44 règle(s) "
                   "évaluée(s)). La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
SCOPE_KEYS = ["couverture", "referentiel", "mention", "regles_appelees", "regles_applicables", "regles_evaluees",
              "regles_non_evaluees", "regles_en_violation", "violations", "detail_non_evaluees"]


def test_scope_table_names_the_peppol_referential_and_the_official_prefix():
    assert report_generator.PARTIAL_SCOPE_PROFILES == {
        "EN16931_CORE_UBL_CREDITNOTE": "EN 16931", "EN16931_CORE_UBL_INVOICE": "EN 16931",
        PROFILE_ID: "Peppol BIS Billing 3.0"}
    assert report_generator.SPECIFICATION_PREFIXES == {PROFILE_ID: P}
    assert report_generator.SPECIFICATION_PREFIXES[PROFILE_ID] == registry.PEPPOL_BIS_CUSTOMIZATION_PREFIX
    assert report_generator.SCOPE_EXTENSION_KEY == "extension_non_evaluee"


def test_declared_extension_is_carried_by_the_scope_block(tmp_path):
    result = _run("pep_marqueur_suffixe_extension.xml", tmp_path)
    report = result.report
    assert result.trace.detection.customization_id == P + SUFFIX          # valeur réellement observée
    scope = report["portee_validation"]
    assert list(scope) == SCOPE_KEYS + ["extension_non_evaluee"]
    assert scope["mention"] == SUCCESS_MENTION + EXTENSION_SENTENCE
    assert scope["extension_non_evaluee"] == {"identifiant_declare": P + SUFFIX, "suffixe": SUFFIX}
    # Le résultat des règles exécutées n'est pas modifié ; la mention dit ce qui n'est pas contrôlé.
    assert report["erreurs"] == [] and report["ruleset_used"] == COMPOSITION
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["violations"]) == (55, 44, 0)   # lot 2 — avant : (48, 42, 0)
    assert _written(report)["portee_validation"] == scope
    # Sans suffixe : même bloc, sans la clé ni la phrase (aucun autre rapport n'est modifié).
    plain = _run(REFERENCE, tmp_path / "ref").report["portee_validation"]
    assert list(plain) == SCOPE_KEYS and plain["mention"] == SUCCESS_MENTION
    assert {k: v for k, v in scope.items() if k not in ("mention", "extension_non_evaluee")} == {
        k: v for k, v in plain.items() if k != "mention"}


def test_extension_suffix_comes_from_the_observed_value_with_xml_spaces_normalised(tmp_path):
    # Espaces XML autour de la valeur exacte : aucune extension.
    spaces = _run("pep_marqueur_espaces_xml.xml", tmp_path / "espaces")
    assert spaces.trace.detection.customization_id == "\n    \t \r" + P + "\n  "
    assert "extension_non_evaluee" not in spaces.report["portee_validation"]
    assert spaces.report["portee_validation"]["mention"] == SUCCESS_MENTION
    # Suffixe entouré d'espaces XML : l'identifiant publié est la valeur observée, le suffixe est normalisé.
    source = (FIX / "pep_marqueur_suffixe_extension.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    observed = "\n  " + P + "#ext:\tun  deux \n"
    assert source.count(P + SUFFIX) == 1
    path = tmp_path / "suffixe_espaces.xml"
    path.write_bytes(source.replace(P + SUFFIX, observed).encode("utf-8"))
    result = validate_document(str(path), output_dir=str(tmp_path / "out"))
    assert result.trace.detection.customization_id == observed
    scope = result.report["portee_validation"]
    assert scope["extension_non_evaluee"] == {"identifiant_declare": observed, "suffixe": "#ext: un deux"}
    assert scope["mention"].endswith(
        " Le document déclare une extension de la spécification Peppol (« #ext: un deux ») : ses règles ne sont "
        "pas contrôlées.")


def test_extension_sentence_is_added_to_each_form_of_the_scope_mention(tmp_path):
    source = (FIX / "pep_marqueur_suffixe_extension.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    buyer_reference = "  <cbc:BuyerReference>SERVICE-ACHATS-01</cbc:BuyerReference>\n"
    payable = '    <cbc:PayableAmount currencyID="EUR">240.00</cbc:PayableAmount>\n'
    assert source.count(buyer_reference) == 1 == source.count(payable)
    # Avec une violation.
    violating = tmp_path / "violation.xml"
    violating.write_bytes(source.replace(buyer_reference, "").encode("utf-8"))
    report = validate_document(str(violating), output_dir=str(tmp_path / "a")).report
    assert _rules(report) == [R003] and report["code_statut"] == 251
    assert report["portee_validation"]["mention"] == (
        "1 violation(s) détectée(s) sur les 44 règle(s) évaluée(s) du périmètre actuellement pris en charge. Ce "
        "périmètre est partiel : l'absence d'autre anomalie au regard de Peppol BIS Billing 3.0 n'est pas établie."
        + EXTENSION_SENTENCE)
    # Structure refusée : aucune règle, l'extension reste signalée.
    broken = tmp_path / "structure.xml"
    broken.write_bytes(source.replace(payable, "").encode("utf-8"))
    report = validate_document(str(broken), output_dir=str(tmp_path / "b")).report
    assert report["xsd_status"] == "FAILED" and report["ruleset_used"] == []
    assert report["portee_validation"]["mention"] == (
        "Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. La conformité à Peppol BIS "
        "Billing 3.0 n'a pas été établie." + EXTENSION_SENTENCE)
    assert report["portee_validation"]["extension_non_evaluee"]["suffixe"] == SUFFIX
    assert report["portee_validation"]["regles_appelees"] == 0


def test_no_other_profile_ever_carries_the_extension_key(tmp_path):
    reports = [
        validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path / "en")).report,
        validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report,
    ]
    for report in reports:
        assert list(report["portee_validation"]) == SCOPE_KEYS
        assert "extension" not in json.dumps(report, ensure_ascii=False)
    aife = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert "portee_validation" not in aife and "extension" not in json.dumps(aife, ensure_ascii=False)


# ============================================================
# Fixtures du lot et catalogue
# ============================================================

def _lf_lines(path):
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf"), path.name                    # UTF-8 sans BOM
    text = data.replace(b"\r\n", b"\n").decode("utf-8")                       # fins de ligne du checkout neutralisées
    assert "\r" not in text, path.name
    return text.split("\n")


@pytest.mark.parametrize("name", R16_FIXTURES)
def test_fixture_is_synthetic_and_well_formed_text(name):
    lines = _lf_lines(FIX / name)
    assert lines[0] == '<?xml version="1.0" encoding="UTF-8"?>'
    assert lines[1].startswith("<!-- FIXTURE SYNTHETIQUE (donnees fictives) - EDI Validator R16-b - ")
    assert lines[1].endswith(" -->") and "--" not in lines[1][4:-3]
    assert lines[-1] == "" and not any(line != line.rstrip(" \t") for line in lines)
    # Chaque fixture du lot porte les deux marqueurs Peppol de la facture de référence — tels quels, sauf
    # dans les quatre fixtures qui placent un commentaire dans l'un des deux.
    customization = [line for line in lines if line.startswith("  <cbc:CustomizationID>")]
    process = [line for line in lines if line.startswith("  <cbc:ProfileID>")]
    assert len(customization) == 1 == len(process)
    if name.startswith("pep_r16_r004_"):
        assert customization[0].startswith(f"  <cbc:CustomizationID>{P}<!-- commentaire -->")
    else:
        assert customization[0] == f"  <cbc:CustomizationID>{P}</cbc:CustomizationID>"
    if name.startswith("pep_r16_r007_"):
        assert process[0].startswith(
            "  <cbc:ProfileID>urn:fdc:peppol.eu:2017:poacc:billing:01:1.0<!-- commentaire -->")
    else:
        assert process[0] == "  <cbc:ProfileID>urn:fdc:peppol.eu:2017:poacc:billing:01:1.0</cbc:ProfileID>"
    assert detect_document(FIX / name).resolved_profile_id == PROFILE_ID


def _catalogue():
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_PEPPOL.csv").open(encoding="utf-8", newline="") as stream:
        return {row["fixture"]: row for row in csv.DictReader(stream)}


def test_catalogue_describes_each_fixture_of_the_lot_with_its_violated_rules(tmp_path):
    """Attendus du catalogue (écrits à la main) confrontés à la table de ce
    fichier et au vrai pipeline."""
    rows = _catalogue()
    assert sorted(name for name in rows if name.startswith("pep_r16_")) == R16_FIXTURES
    for name in R16_FIXTURES:
        row, expected = rows[name], FIXTURE_VIOLATIONS[name]
        assert row["profil_vise"] == PROFILE_ID and row["format_version"] == "UBL 2.1 Invoice", name
        assert row["origine"] == "synthetique, derivee de tests/fixtures/invoice_peppol/pep_valide_processus_01.xml"
        assert row["categorie"] and row["erreurs_introduites"] and row["regles_concernees"], name
        # Colonne « regles_violees » : chaque règle une fois, dans l'ordre du rapport.
        assert row["regles_violees"] == "+".join(dict.fromkeys(expected)), name
        fields = dict(item.split("=", 1) for item in row["resultat_attendu"].split(" ; "))
        report = _run(name, tmp_path / name).report
        assert fields == {
            "detection": PROFILE_ID, "raison": "aucune", "traitement": "COMPLETED", "niveau": "SEMANTIC_RULES",
            "structure": "PASSED", "conformite": "NON_COMPLIANT" if expected else "COMPLIANT",
            "codes": "+".join(["REJ_SEMAN"] * len(expected)) or "aucun",
            "regles": "EN16931_CORE_INVOICE+PEPPOL_BIS_INVOICE"}, name
        assert ("+".join(e["code"] for e in report["erreurs"]) or "aucun") == fields["codes"], name
        assert "+".join(dict.fromkeys(_rules(report))) == row["regles_violees"], name


# ====================================================================================================
# LOT 2 — remises, charges et lignes : PEPPOL-EN16931-R040, R041, R042, R043, R120, R121, R130
# ====================================================================================================
# Attendus écrits à la main d'après le texte des assertions (PEPPOL-EN16931-UBL.sch, lignes 286 à 298, 318
# à 356 et 366 à 373, et fonction u:slack, lignes 62 à 67), puis confrontés au vrai pipeline.

INVOICE_LINE_PATH = "/ubl:Invoice/cac:InvoiceLine"
PRECISION_LABEL = ("le résultat du contrôle dépend du nombre de décimales conservées pour une division qui ne tombe pas "
                   "juste : la règle officielle ne peut pas être évaluée sans ambiguïté")


def _many(value):
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _occurrence(text, element, parent, base_path, currency="EUR", line=5):
    return UblAmountOccurrence(element=element, parent=parent, raw_text=text, currency_id=currency,
                               location=XmlLocation(path=base_path + "/" + element, line=line))


def _item(indicator="false", amount="20.00", base=None, percent=None, *, line=None, root=True, position=1, nodes=None):
    """Remise ou charge construite à la main : `indicator`, `amount`, `base` et `percent` valent None (élément
    absent), un texte, ou une liste de textes (plusieurs éléments) ; `line` : emplacement de sa ligne."""
    indicators = _many(indicator)
    path = (line.path if line is not None else "/ubl:Invoice") + f"/cac:AllowanceCharge[{position}]"
    return UblAllowanceChargeValues(
        charge_indicators=indicators,
        charge_indicator_text_nodes=nodes if nodes is not None else [[value] if value else [] for value in indicators],
        multiplier_factors=_many(percent),
        amounts=[_occurrence(text, "cbc:Amount", "cac:AllowanceCharge", path) for text in _many(amount)],
        base_amounts=[_occurrence(text, "cbc:BaseAmount", "cac:AllowanceCharge", path) for text in _many(base)],
        document_is_root=root, line_location=line, line_element="cac:InvoiceLine" if line is not None else None,
        location=XmlLocation(path=path, line=5, document_level=line is None))


def _with_items(*items):
    model = _reference()
    model.allowance_charge_contexts = list(items)
    return model


def _line_context(net="200.00", quantity="2", price="100.00", base=None, items=(), *, element="cac:InvoiceLine",
                  unit="C62", base_unit="C62", path=INVOICE_LINE_PATH, identifier="1"):
    """Ligne construite à la main ; None = élément absent, liste = plusieurs éléments."""
    return UblLineContext(
        element=element, line_ids=[identifier],
        line_extension_amounts=[_occurrence(text, "cbc:LineExtensionAmount", element, path, line=90)
                                for text in _many(net)],
        invoiced_quantities=[UblQuantityOccurrence(raw_text=text, unit_code=unit) for text in _many(quantity)],
        price_amounts=[_occurrence(text, "cbc:PriceAmount", "cac:Price", path + "/cac:Price", line=102)
                       for text in _many(price)],
        base_quantities=[UblQuantityOccurrence(raw_text=text, unit_code=base_unit,
                                               location=XmlLocation(path=path + "/cac:Price/cbc:BaseQuantity", line=103))
                         for text in _many(base)],
        allowance_charges=list(items), location=XmlLocation(path=path, line=87, document_level=True))


def _with_lines(*lines):
    model = _reference()
    model.line_contexts = list(lines)
    return model


def _line_items(*pairs):
    """Remises et charges d'une ligne : (indicateur, montant ou liste de montants)."""
    location = XmlLocation(path=INVOICE_LINE_PATH, line=87, document_level=True)
    return [_item(indicator, amount, line=location, position=position)
            for position, (indicator, amount) in enumerate(pairs, 1)]


def _scope_of(rule_id, model):
    return peppol.evaluation_scope(IMPLEMENTATION_OF[rule_id], model)


def _extension_document(tmp_path, content, name="extension.xml"):
    """Facture de référence portant `content` (lignes XML) dans une extension ; fichier écrit sous tmp_path."""
    lines = (FIX / REFERENCE).read_bytes().replace(b"\r\n", b"\n").decode("utf-8").split("\n")
    marker = next(i for i, text in enumerate(lines) if text.startswith("  <cbc:CustomizationID>"))
    block = ["  <ext:UBLExtensions>", "    <ext:UBLExtension>", "      <ext:ExtensionContent>"]
    block += ["        " + text for text in content]
    block += ["      </ext:ExtensionContent>", "    </ext:UBLExtension>", "  </ext:UBLExtensions>"]
    lines[marker:marker] = block
    lines.insert(4, '            xmlns:ext="urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"')
    path = tmp_path / name
    path.write_bytes("\n".join(lines).encode("utf-8"))
    return path


def _variant(tmp_path, source, old, new, name="variante.xml"):
    """Copie d'une fixture avec un seul remplacement de texte."""
    text = (FIX / source).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    assert text.count(old) == 1, (source, old, text.count(old))
    path = tmp_path / name
    path.write_bytes(text.replace(old, new).encode("utf-8"))
    return path


# ============================================================
# Composition du lot 2 : à la suite du lot 1
# ============================================================

def test_lot2_rules_follow_the_lot1_rules_in_the_declared_order(monkeypatch, tmp_path):
    assert LOT2_RULE_IDS == (R040, R041, R042, R043, R120, R121, R130) and len(LOT_RULE_IDS) == 17
    assert peppol.IMPLEMENTATION_IDS[10:] == tuple("PEPPOL-INV." + rule for rule in LOT2_RULE_IDS)
    assert [coverage for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[10:]] == ["COV-PEP-19"] * 4 + ["COV-PEP-20"] * 3
    assert get_ruleset(RULESET).implementation_ids[10:] == peppol.IMPLEMENTATION_IDS[10:]
    assert len(LOT2_FIXTURES) == 37
    spies = RuleSpies(monkeypatch)
    report = _run("pep_r16_lot2_multi_erreurs.xml", tmp_path).report
    assert spies.peppol_calls() == list(LOT_IMPLEMENTATION_IDS) and len(spies.calls) == 55
    # Les sept règles du lot sortent dans l'ordre de la composition, après les règles du lot 1.
    assert _rules(report) == list(LOT2_RULE_IDS)
    # Aucune règle complémentaire du lot 3 (R100, R101), aucune autre règle des mêmes contextes.
    for outside in ("R100", "R101", "R044", "R046", "R061", "R110", "R111", "R002", "R008"):
        assert "PEPPOL-EN16931-" + outside not in peppol.RULE_ID_BY_IMPLEMENTATION.values()


def test_no_english_message_and_no_code_list_of_the_official_file_is_copied_into_the_module():
    """La licence de redistribution des artefacts Peppol n'est pas établie : le module cite les expressions
    `test`, les contextes et les variables des règles livrées, jamais le texte des messages officiels."""
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    for fragment in ("MUST", "must equal", "is NOT allowed", "Only one", "tokenize("):
        assert fragment not in source, fragment
    templates = Path(message_templates.__file__).read_text(encoding="utf-8")
    assert "MUST" not in templates


# ============================================================
# Trois règles de contexte successives : un élément n'est traité que par la première
# ============================================================

@pytest.mark.parametrize("percent, base, r041, r042, reaches", [
    ("10", None, True, False, False),        # ligne 286 : pourcentage sans montant de base
    (None, "200.00", False, True, False),    # ligne 289 : montant de base sans pourcentage
    ("10", "200.00", False, False, True),    # ligne 292 : les deux
    (None, None, False, False, True),        # ligne 292 : aucun des deux
    ("", None, True, False, False),          # tests d'existence : un élément vide existe
    (None, "", False, True, False),
    (["10", "12"], None, True, False, False),
])
def test_an_allowance_or_charge_is_handled_by_the_first_matching_rule_only(percent, base, r041, r042, reaches):
    # Indicateur « 1 » et montant sans rapport avec la base : R043 et R040 seraient violées si l'élément
    # atteignait leur règle.
    model = _with_items(_item("1", "99.00", base, percent))
    assert bool(CHECKS[R041](model)) is r041 and bool(CHECKS[R042](model)) is r042
    assert _scope_of(R041, model) == (EVALUATED if r041 else NOT_APPLICABLE)
    assert _scope_of(R042, model) == (EVALUATED if r042 else NOT_APPLICABLE)
    expected = EVALUATED if reaches else NOT_APPLICABLE
    assert _scope_of(R040, model) == expected and _scope_of(R043, model) == expected
    assert bool(CHECKS[R043](model)) is reaches
    assert bool(CHECKS[R040](model)) is (reaches and percent is not None)
    assert len(CHECKS[R041](model)) + len(CHECKS[R042](model)) + len(CHECKS[R043](model)) == 1


def test_captured_elements_are_skipped_one_by_one_and_the_others_are_evaluated():
    model = _with_items(
        _item("1", "99.00", None, "10", position=1),          # captée par la règle 286
        _item("0", "99.00", "200.00", None, position=2),      # captée par la règle 289
        _item("1", "99.00", "200.00", "10", position=3),      # atteint la règle 292
        _item("true", "20.00", "200.00", "10", position=4))   # atteint la règle 292, satisfait tout
    assert [e.xml_tag for e in CHECKS[R041](model)] == ["/ubl:Invoice/cac:AllowanceCharge[1]/cbc:BaseAmount"]
    assert [e.xml_tag for e in CHECKS[R042](model)] == ["/ubl:Invoice/cac:AllowanceCharge[2]/cbc:MultiplierFactorNumeric"]
    assert [e.xml_tag for e in CHECKS[R040](model)] == ["/ubl:Invoice/cac:AllowanceCharge[3]/cbc:Amount"]
    assert [e.xml_tag for e in CHECKS[R043](model)] == ["/ubl:Invoice/cac:AllowanceCharge[3]/cbc:ChargeIndicator"]


def test_capture_is_published_by_the_pipeline_as_not_applicable_never_as_satisfied(tmp_path):
    """Un pourcentage sans base (ou une base sans pourcentage) est capté par R041 (ou R042) : R040 et R043 ne
    sont pas évaluées pour cet élément ; seul élément du document, elles sont publiées non applicables."""
    for name, violated, other in (("pep_r16_r041_pourcentage_sans_base.xml", R041, R042),
                                  ("pep_r16_r042_base_sans_pourcentage.xml", R042, R041),
                                  ("pep_r16_r042_capte_indicateur_non_controle.xml", R042, R041)):
        result = _run(name, tmp_path / name)
        summary, scope = result.trace.rule_scope, result.report["portee_validation"]
        assert _rules(result.report) == [violated] and summary.violated == (violated,)
        for rule_id in (R040, R043, other):
            assert rule_id in summary.called and rule_id not in summary.evaluated, (name, rule_id)
            assert {"regle": rule_id, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT",
                    "explication": NO_CONTEXT} in scope["detail_non_evaluees"], (name, rule_id)
    # L'indicateur « 0 » de la fixture captée violerait R043 s'il était contrôlé (même élément, sans base).
    model = parse_ubl_invoice(str(FIX / "pep_r16_r042_capte_indicateur_non_controle.xml"))
    (item,) = model.allowance_charge_contexts
    assert item.charge_indicators == ["0"] and CHECKS[R043](model) == []
    item.base_amounts = []
    assert [e.received_value for e in CHECKS[R043](model)] == ["0"]
    # Deux éléments : l'un capté (indicateur « 0 »), l'autre contrôlé (indicateur « 1 ») — une seule violation.
    report = _run("pep_r16_r043_element_capte_non_evalue.xml", tmp_path / "deux").report
    assert [(e["regle"], e.get("valeur_recue")) for e in report["erreurs"]] == [(R041, None), (R043, "1")]


# ============================================================
# Contextes : deux niveaux pour les remises et charges, relatifs pour les lignes et la quantité de base
# ============================================================

def test_allowance_charge_contexts_are_the_two_level_paths_of_the_official_rules():
    multi = parse_ubl_invoice(str(FIX / "pep_r16_lot2_multi_erreurs.xml"))
    assert [(i.location.path, i.document_is_root, i.line_location) for i in multi.allowance_charge_contexts] == [
        (f"/ubl:Invoice/cac:AllowanceCharge[{n}]", True, None) for n in (1, 2, 3, 4)]
    assert [(i.charge_indicators, i.multiplier_factors, [a.raw_text for a in i.amounts],
             [a.raw_text for a in i.base_amounts]) for i in multi.allowance_charge_contexts] == [
        (["false"], ["10"], ["30.00"], ["200.00"]), (["false"], ["5"], ["10.00"], []),
        (["true"], [], ["15.00"], ["100.00"]), (["1"], [], ["5.00"], [])]
    # Remise d'une ligne de niveau document : visée, avec l'emplacement de sa ligne.
    line = parse_ubl_invoice(str(FIX / "pep_r16_r040_charge_ligne_incoherente.xml"))
    (item,) = line.allowance_charge_contexts
    assert item.location.path == "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge" and item.document_is_root is True
    assert (item.line_location.path, item.line_element) == ("/ubl:Invoice/cac:InvoiceLine", "cac:InvoiceLine")
    # Remise d'un prix : jamais visée, bien qu'elle porte un pourcentage sans base et un indicateur « 0 ».
    price = parse_ubl_invoice(str(FIX / "pep_r16_r040_remise_de_prix_non_visee.xml"))
    assert price.allowance_charge_contexts == [] and len(price.all_allowance_charges) == 1
    assert price.all_allowance_charges[0].location.path == "/ubl:Invoice/cac:InvoiceLine/cac:Price/cac:AllowanceCharge"
    for rule_id in (R040, R041, R042, R043):
        assert _scope_of(rule_id, price) == NOT_APPLICABLE and CHECKS[rule_id](price) == []
    # Remise d'une ligne imbriquée : la ligne n'est pas l'enfant direct d'un élément de document.
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r120_ligne_imbriquee.xml"))
    assert nested.allowance_charge_contexts == [] and len(nested.all_allowance_charges) == 1
    assert [line.location.path for line in nested.line_contexts] == [
        "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine", "/ubl:Invoice/cac:InvoiceLine"]
    # Ligne placée directement dans une extension : ses remises ne sont pas visées non plus.
    assert parse_ubl_invoice(str(FIX / "pep_r16_r120_ligne_dans_extension.xml")).allowance_charge_contexts == []


def test_an_invoice_element_placed_in_an_extension_is_a_context_like_in_lot_1(tmp_path):
    """Les contextes « ubl-invoice:Invoice/cac:AllowanceCharge » et « …/cac:InvoiceLine/cac:AllowanceCharge » ne
    commencent pas par « / » : ils désignent tout élément Invoice, où qu'il soit — comme le contexte
    « ubl-creditnote:CreditNote | ubl-invoice:Invoice » du lot 1 (même liste d'éléments de document)."""
    name = "pep_r16_r040_document_dans_extension.xml"
    model = parse_ubl_invoice(str(FIX / name))
    assert [context.is_root for context in model.document_contexts] == [True, False]
    document, line = model.allowance_charge_contexts
    assert (document.document_is_root, document.line_location) == (False, None)
    assert document.location.path == EXTENSION + "/ubl:Invoice/cac:AllowanceCharge"
    assert (line.document_is_root, line.line_location.path) == (False, EXTENSION + "/ubl:Invoice/cac:InvoiceLine")
    report = _run(name, tmp_path).report
    assert _rules(report) == [R041, R042] and report["xsd_status"] == "PASSED"
    # Les règles du lot 1 contrôlent ce même élément (il porte ici sa référence et son total de TVA).
    assert R003 not in _rules(report) and R053 not in _rules(report)
    # Sa ligne est une ligne du fichier : R120 et R121 la contrôlent (1 × 0.00 pour 0.00).
    assert [line.location.path for line in model.line_contexts] == [
        EXTENSION + "/ubl:Invoice/cac:InvoiceLine", "/ubl:Invoice/cac:InvoiceLine"]


def test_a_credit_note_element_in_an_extension_pairs_with_its_own_line_element_only(tmp_path):
    """Les deux autres branches des contextes : « ubl-creditnote:CreditNote/cac:AllowanceCharge » et
    « ubl-creditnote:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge ». Une cac:InvoiceLine placée dans un
    CreditNote n'est pas la ligne de niveau document de cet élément : ses remises ne sont pas visées."""
    item = ["<cac:AllowanceCharge>", "  <cbc:ChargeIndicator>false</cbc:ChargeIndicator>",
            "  <cbc:MultiplierFactorNumeric>10</cbc:MultiplierFactorNumeric>",
            '  <cbc:Amount currencyID="EUR">0.00</cbc:Amount>', "</cac:AllowanceCharge>"]
    def line(element):
        return ([f"<cac:{element}>", "  <cbc:ID>L1</cbc:ID>",
                 '  <cbc:LineExtensionAmount currencyID="EUR">0.00</cbc:LineExtensionAmount>']
                + ["  " + text for text in item]
                + ["  <cac:Item>", "    <cbc:Name>Article annexe</cbc:Name>", "  </cac:Item>", f"</cac:{element}>"])

    content = (['<cn:CreditNote xmlns:cn="urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2">']
               + ["  " + text for text in item + line("CreditNoteLine") + line("InvoiceLine")] + ["</cn:CreditNote>"])
    path = _extension_document(tmp_path, content)
    result = validate_document(str(path), output_dir=str(tmp_path / "out"))
    assert result.report["xsd_status"] == "PASSED" and result.report["profile_id"] == PROFILE_ID
    model = parse_ubl_invoice(str(path))
    base = EXTENSION + "/CreditNote"
    assert [(i.location.path, i.document_is_root, i.line_element) for i in model.allowance_charge_contexts] == [
        (base + "/cac:AllowanceCharge", False, None),
        (base + "/cac:CreditNoteLine/cac:AllowanceCharge", False, "cac:CreditNoteLine")]
    assert len(model.all_allowance_charges) == 3                      # la troisième, sous cac:InvoiceLine, n'est pas visée
    errors = [e for e in result.report["erreurs"] if e["regle"] == R041]
    assert [e["balise_xml"] for e in errors] == [
        base + "/cac:AllowanceCharge/cbc:BaseAmount", base + "/cac:CreditNoteLine/cac:AllowanceCharge/cbc:BaseAmount"]
    assert [e["message"] for e in errors] == [
        "La remise appliquée à l'ensemble d'un document placé à l'intérieur de la facture (0.00 EUR) indique un "
        "pourcentage (10 %) sans le montant de base auquel il s'applique.",
        "La remise de 0.00 EUR appliquée à la ligne d'avoir placée à l'intérieur de la facture (identifiant « L1 ») "
        "indique un pourcentage (10 %) sans le montant de base auquel il s'applique."]
    # Les deux lignes sont des lignes du fichier (contexte relatif de R120 et R121).
    assert [(line.element, line.location.path) for line in model.line_contexts] == [
        ("cac:CreditNoteLine", base + "/cac:CreditNoteLine"), ("cac:InvoiceLine", base + "/cac:InvoiceLine"),
        ("cac:InvoiceLine", "/ubl:Invoice/cac:InvoiceLine")]


def test_line_contexts_and_price_base_quantities_are_read_wherever_they_are():
    reference = _reference()
    (line,) = reference.line_contexts
    assert (line.element, line.line_ids, line.location.path, line.location.line) == (
        "cac:InvoiceLine", ["1"], "/ubl:Invoice/cac:InvoiceLine", 87)
    assert [(a.raw_text, a.currency_id, a.location.line) for a in line.line_extension_amounts] == [("200.00", "EUR", 90)]
    assert [(q.raw_text, q.unit_code) for q in line.invoiced_quantities] == [("2", "C62")]
    assert [(a.raw_text, a.location.line) for a in line.price_amounts] == [("100.00", 102)]
    assert line.base_quantities == [] and line.allowance_charges == []
    assert reference.price_base_quantities == [] and reference.allowance_charge_contexts == []
    # Ligne d'avoir placée dans une extension : lue comme une ligne ; sa quantité créditée n'est pas une
    # quantité facturée.
    credit = parse_ubl_invoice(str(FIX / "pep_r16_r120_ligne_avoir_dans_extension.xml"))
    first, second = credit.line_contexts
    assert (first.element, first.line_ids, first.invoiced_quantities) == ("cac:CreditNoteLine", ["C1"], [])
    assert first.location.path == EXTENSION + "/cac:CreditNoteLine" and second.location.path == INVOICE_LINE_PATH
    (base,) = credit.price_base_quantities
    assert (base.raw_text, base.unit_code, base.holder_element, base.holder_ids) == ("1", "C62", "cac:CreditNoteLine", ["C1"])
    assert base.invoiced_quantities == [] and base.credited_quantity_count == 1
    assert base.location.path == EXTENSION + "/cac:CreditNoteLine/cac:Price/cbc:BaseQuantity" and base.location.line == 26
    # Quantité de base sans attribut unitCode : lue par la ligne (R120, R121), hors du contexte de R130.
    without = parse_ubl_invoice(str(FIX / "pep_r16_r130_base_sans_unite.xml"))
    assert without.price_base_quantities == []
    assert [(q.raw_text, q.unit_code) for q in without.line_contexts[0].base_quantities] == [("1", None)]
    spaced = parse_ubl_invoice(str(FIX / "pep_r16_r130_unite_avec_espace.xml"))
    assert [(b.unit_code, [q.unit_code for q in b.invoiced_quantities]) for b in spaced.price_base_quantities] == [
        ("C62 ", ["C62"])]
    # Remises et charges d'une ligne, dans l'ordre du document.
    both = parse_ubl_invoice(str(FIX / "pep_r16_r120_remise_et_charge_de_ligne.xml"))
    assert [(i.charge_indicators, [a.raw_text for a in i.amounts]) for i in both.line_contexts[0].allowance_charges] == [
        (["true"], ["5.00"]), (["false"], ["10.00"])]


def test_values_are_the_whole_text_of_each_element_and_the_indicator_is_read_node_by_node(tmp_path):
    """Un commentaire placé dans un montant ne coupe pas sa valeur (xs:decimal lit la valeur entière de
    l'élément) ; placé dans l'indicateur, il sépare deux nœuds texte."""
    path = _variant(tmp_path, "pep_r16_r040_montant_incoherent.xml",
                    '<cbc:Amount currencyID="EUR">20.00</cbc:Amount>',
                    '<cbc:Amount currencyID="EUR">3<!-- commentaire -->0.00</cbc:Amount>')
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    model = parse_ubl_invoice(str(path))
    (item,) = model.allowance_charge_contexts
    assert [a.raw_text for a in item.amounts] == ["30.00"] and report["xsd_status"] == "PASSED"
    assert CHECKS[R040](model) == [] and R040 not in _rules(report)     # 15 % de 200.00 = 30.00
    fragmented = parse_ubl_invoice(str(FIX / "pep_r16_r043_indicateur_commentaire.xml"))
    (item,) = fragmented.allowance_charge_contexts
    assert item.charge_indicators == ["false"] and item.charge_indicator_text_nodes == [["fal", "se"]]


# ============================================================
# R040 — montant = montant de base × pourcentage ÷ 100, à 0.02 près (u:slack)
# ============================================================

@pytest.mark.parametrize("amount, base, percent, violated", [
    ("20.00", "200.00", "10", False),
    ("20.02", "200.00", "10", False), ("19.98", "200.00", "10", False),      # écart de 0.02 : bornes incluses
    ("20.021", "200.00", "10", True), ("19.979", "200.00", "10", True),      # juste au-delà, des deux côtés
    ("20.03", "200.00", "10", True), ("20.00", "200.00", "15", True),
    ("20.00", "200.00", "10.01", False), ("20.00", "200.00", "10.0105", True),
    ("0.05", "0.1", "70", False), ("0.049", "0.1", "70", True),              # décimal exact : 0.1 × 70 ÷ 100 = 0.07
    ("0.00", "0.00", "10", False), ("0.02", "200.00", "0", False), ("0.021", "200.00", "0", True),
    ("-20.00", "-200.00", "10", False), ("-20.00", "200.00", "-10", False), ("20.00", "-200.00", "10", True),
    (" 20.00\n", "\t200.00 ", " 10 ", False),                                # espaces XML ignorés par xs:decimal
    ("+20.", "200", "10.0", False), (".5", "5", "10", False), ("-.5", "5", "10", True),
    (None, "200.00", "10", True),                                            # montant absent : compté pour 0
    (None, "1.00", "2", False), (None, "1.00", "2.1", True),                 # 0 pour 0.02 ; 0 pour 0.021
    ("1" + "0" * 30 + ".01", "1" + "0" * 30, "100", False),                  # aucune perte de chiffres
    ("1" + "0" * 30 + ".03", "1" + "0" * 30, "100", True),
])
def test_r040_compares_the_amount_to_the_percentage_of_the_base_within_the_official_slack(amount, base, percent, violated):
    model = _with_items(_item("false", amount, base, percent))
    assert _scope_of(R040, model) == EVALUATED
    assert bool(CHECKS[R040](model)) is violated


def test_r040_is_satisfied_without_a_percentage_and_a_base_whatever_the_amount():
    """not(cbc:MultiplierFactorNumeric and cbc:BaseAmount) : le premier membre est vrai, rien n'est calculé —
    même si le montant n'est pas lisible."""
    for amount in ("20.00", "abc", None, ["1", "2"]):
        model = _with_items(_item("false", amount))
        assert _scope_of(R040, model) == EVALUATED and CHECKS[R040](model) == []


@pytest.mark.parametrize("amount, base, percent, expected", [
    (["20.00", "20.00"], "200.00", "10", MULTIPLE_VALUES),       # xs:decimal reçoit plusieurs éléments
    ("20.00", ["200.00", "200.00"], "10", MULTIPLE_VALUES),
    ("20.00", "200.00", ["10", "10"], MULTIPLE_VALUES),
    ("abc", "200.00", "10", UNREADABLE), ("20.00", "1e2", "10", UNREADABLE), ("20.00", "200.00", "INF", UNREADABLE),
    ("", "200.00", "10", UNREADABLE), ("20.00", "", "10", UNREADABLE), ("20.00", "200.00", "", UNREADABLE),
    ("1 0", "200.00", "10", UNREADABLE), ("20,00", "200.00", "10", UNREADABLE), ("20.00", "200.00", "10 %", UNREADABLE),
    ("٢٠", "200.00", "10", UNREADABLE),                          # chiffres hors ASCII : refusés par xs:decimal
    ("20.00", "200.00", "0x0A", UNREADABLE), ("NaN", "200.00", "10", UNREADABLE),
])
def test_r040_is_not_evaluable_when_the_official_conversion_would_fail(amount, base, percent, expected):
    """Impossible après le schéma (xs:decimal, un seul élément) : ni violation, ni succès."""
    bad = _item("false", amount, base, percent, position=1)
    good_but_wrong = _item("false", "99.00", "200.00", "10", position=2)       # violerait R040 si elle était évaluée
    model = _with_items(bad, good_but_wrong)
    assert _scope_of(R040, model) == expected and CHECKS[R040](model) == []
    assert len(CHECKS[R040](_with_items(good_but_wrong))) == 1


def test_r040_technical_fields_and_designation_of_the_amount():
    model = _with_items(_item("true", "25.00", "200.00", "10"))
    (error,) = CHECKS[R040](model)
    assert (error.rule_id, error.bt, error.field_name) == (R040, "BT-99", "Montant de la charge")
    assert (error.xml_tag, error.line) == ("/ubl:Invoice/cac:AllowanceCharge[1]/cbc:Amount", 5)
    assert (error.received_value, error.expected_value) == ("25.00", "20.00")
    # Indicateur illisible : ni remise ni charge — les deux termes métier, désignation neutre.
    (error,) = CHECKS[R040](_with_items(_item("oui", "25.00", "200.00", "10")))
    assert (error.bt, error.field_name) == ("BT-92/BT-99", "Montant de la remise ou de la charge")
    # Montant absent (impossible après le schéma) : compté pour 0, emplacement de la remise.
    (error,) = CHECKS[R040](_with_items(_item("false", None, "200.00", "10")))
    assert (error.xml_tag, error.received_value, error.expected_value) == (
        "/ubl:Invoice/cac:AllowanceCharge[1]/cbc:Amount", None, "20.00")


# ============================================================
# R041 / R042 — false() dans leur contexte
# ============================================================

def test_r041_and_r042_fail_once_for_each_element_of_their_context():
    line = XmlLocation(path=INVOICE_LINE_PATH, line=87, document_level=True)
    model = _with_items(
        _item("false", "20.00", None, "10", position=1), _item("true", "5.00", None, "2.5", position=2),
        _item("false", "20.00", "200.00", None, position=3), _item("true", "5.00", "50.00", None, line=line))
    assert [(e.bt, e.field_name, e.line) for e in CHECKS[R041](model)] == [
        ("BT-93", "Montant de base de la remise", 5), ("BT-100", "Montant de base de la charge", 5)]
    assert [(e.bt, e.field_name) for e in CHECKS[R042](model)] == [
        ("BT-94", "Pourcentage de la remise"), ("BT-143", "Pourcentage de la charge")]
    assert all(e.received_value is None and e.expected_value is None for e in CHECKS[R041](model) + CHECKS[R042](model))
    # Les valeurs ne sont jamais converties : un pourcentage illisible reste une violation de R041.
    model = _with_items(_item("false", "abc", None, "dix"))
    assert len(CHECKS[R041](model)) == 1 and _scope_of(R041, model) == EVALUATED


# ============================================================
# R043 — normalize-space(cbc:ChargeIndicator/text()) = 'true' or … = 'false'
# ============================================================

@pytest.mark.parametrize("nodes, violated", [
    ([["true"]], False), ([["false"]], False),
    ([[" true\n"]], False), ([["\tfalse "]], False),            # normalize-space : espaces XML de bord ignorés
    ([["1"]], True), ([["0"]], True),                           # admis par le schéma (xs:boolean), pas par Peppol
    ([["TRUE"]], True), ([["True"]], True), ([["False"]], True), ([["yes"]], True), ([["non"]], True),
    ([["tr ue"]], True), ([["true "]], True),              # un espace insécable n'est pas un espace XML
    ([[]], True),                                               # élément vide : aucun nœud texte, ''
    ([], True),                                                 # indicateur absent : ''
])
def test_r043_is_a_string_comparison_on_the_single_text_node(nodes, violated):
    indicators = ["".join(element) for element in nodes]
    model = _with_items(_item(indicators, "20.00", nodes=nodes))
    assert _scope_of(R043, model) == EVALUATED
    assert bool(CHECKS[R043](model)) is violated


def test_r043_not_evaluable_states():
    # Un commentaire dans l'élément : deux nœuds texte, normalize-space échoue sur une erreur de type.
    model = _with_items(_item("true", "20.00", nodes=[["tr", "ue"]]))
    assert _scope_of(R043, model) == FRAGMENTED and CHECKS[R043](model) == []
    # Plusieurs éléments (refusé par le schéma) : même erreur, autre cause.
    model = _with_items(_item(["true", "false"], "20.00"))
    assert _scope_of(R043, model) == MULTIPLE_VALUES and CHECKS[R043](model) == []
    # Un seul nœud texte en tout (second élément vide) : l'assertion s'évalue sur ce nœud.
    model = _with_items(_item(["1", ""], "20.00"))
    assert _scope_of(R043, model) == EVALUATED and len(CHECKS[R043](model)) == 1
    # Un élément capté par R041 n'entre pas dans la portée de R043, même fragmenté.
    model = _with_items(_item("true", "20.00", None, "10", nodes=[["tr", "ue"]]))
    assert _scope_of(R043, model) == NOT_APPLICABLE
    # Non évaluable pour un élément : la règle n'émet aucune violation, même pour un autre élément fautif.
    model = _with_items(_item("true", "20.00", nodes=[["tr", "ue"]], position=1), _item("1", "5.00", position=2))
    assert _scope_of(R043, model) == FRAGMENTED and CHECKS[R043](model) == []


def test_r043_values_reachable_after_the_schema(tmp_path):
    """Le schéma (xs:boolean) admet « true », « false », « 1 » et « 0 » : seules « 1 » et « 0 » sont des valeurs
    fautives atteignables ; « TRUE », « yes » ou un élément vide sont arrêtés par le XSD."""
    source = "pep_r16_r043_indicateur_1.xml"
    indicator = "<cbc:ChargeIndicator>1</cbc:ChargeIndicator>"
    cases = (("true", "PASSED", []), (" true ", "PASSED", []), ("1", "PASSED", [R043]), (" 1\n   ", "PASSED", [R043]),
             ("TRUE", "FAILED", None), ("True", "FAILED", None), ("yes", "FAILED", None), ("", "FAILED", None))
    for index, (value, xsd, rules) in enumerate(cases):
        path = _variant(tmp_path, source, indicator, f"<cbc:ChargeIndicator>{value}</cbc:ChargeIndicator>",
                        name=f"indicateur_{index}.xml")
        report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
        assert report["xsd_status"] == xsd, value
        if rules is None:
            assert report["ruleset_used"] == [] and [e["code"] for e in report["erreurs"]] == ["IRR_SYNTAX"], value
        else:
            assert _rules(report) == rules, value
    # Commentaire placé avant la valeur : un seul nœud texte, « 1 » — R043 est violée (les règles EN 16931, qui
    # lisent le texte placé avant le premier commentaire, ne voient pas cet indicateur : leurs constats ne
    # sont pas contrôlés ici).
    path = _variant(tmp_path, source, indicator, "<cbc:ChargeIndicator><!-- commentaire -->1</cbc:ChargeIndicator>",
                    name="indicateur_commentaire_avant.xml")
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report).count(R043) == 1


def test_r043_not_evaluable_is_published_and_never_counted_as_evaluated(tmp_path):
    name = "pep_r16_r043_indicateur_commentaire.xml"
    model = parse_ubl_invoice(str(FIX / name))
    assert _scope_of(R043, model) == FRAGMENTED and CHECKS[R043](model) == []
    # R040 lit la valeur de l'élément, pas ses nœuds texte : elle reste évaluée (ni pourcentage ni base).
    assert _scope_of(R040, model) == EVALUATED
    result = _run(name, tmp_path)
    scope, summary = result.report["portee_validation"], result.trace.rule_scope
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert {"regle": R043, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE", "explication": FRAGMENTED_LABEL} in (
        scope["detail_non_evaluees"])
    assert R043 in summary.called and R043 not in summary.evaluated and (R043, "TEXTE_FRAGMENTE") in summary.not_evaluable
    assert R040 in summary.evaluated and R120 in summary.evaluated
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (55, 42, 13)


# ============================================================
# R120 — montant net = quantité × (prix ÷ quantité de base) + charges − remises, à 0.02 près
# ============================================================

@pytest.mark.parametrize("net, quantity, price, base, items, violated", [
    ("200.00", "2", "100.00", None, (), False),
    ("200.02", "2", "100.00", None, (), False), ("199.98", "2", "100.00", None, (), False),     # bornes incluses
    ("200.021", "2", "100.00", None, (), True), ("199.979", "2", "100.00", None, (), True),
    ("210.00", "2", "100.00", None, (), True),
    # Valeurs par défaut des variables : quantité absente → 1, prix absent → 0, montant net absent → 0.
    ("100.00", None, "100.00", None, (), False), ("200.00", None, "100.00", None, (), True),
    ("0.00", "2", None, None, (), False), ("0.02", "2", None, None, (), False), ("0.03", "2", None, None, (), True),
    (None, "2", "0.01", None, (), False), (None, "2", "100.00", None, (), True),
    # Quantité de base : absente ou NULLE → 1 ; négative : utilisée telle quelle.
    ("200.00", "20", "100.00", "10", (), False), ("2000.00", "20", "100.00", "10", (), True),
    ("200.00", "2", "100.00", "0", (), False), ("200.00", "2", "100.00", "0.000", (), False),
    ("200.00", "2", "100.00", "-0", (), False),
    ("-200.00", "2", "100.00", "-1", (), False), ("200.00", "2", "100.00", "-1", (), True),
    ("200.00", "-2", "100.00", "-1", (), False),
    ("25.00", "1", "100.00", "4", (), False), ("12.50", "0.5", "100.00", "4", (), False),          # divisions exactes
    # Remises et charges de la ligne.
    ("195.00", "2", "100.00", None, (("true", "5.00"), ("false", "10.00")), False),
    ("200.00", "2", "100.00", None, (("true", "5.00"), ("false", "10.00")), True),
    ("205.00", "2", "100.00", None, (("true", "5.00"),), False), ("190.00", "2", "100.00", None, (("false", "10.00"),), False),
    ("205.00", "2", "100.00", None, ((" true\n", "5.00"),), False),          # normalize-space de l'indicateur
    # Comparaison de CHAÎNES : « 1 », « 0 », « TRUE » ne désignent ni une charge ni une remise.
    ("200.00", "2", "100.00", None, (("1", "5.00"),), False), ("205.00", "2", "100.00", None, (("1", "5.00"),), True),
    ("200.00", "2", "100.00", None, (("0", "10.00"),), False), ("190.00", "2", "100.00", None, (("0", "10.00"),), True),
    ("200.00", "2", "100.00", None, (("TRUE", "5.00"), ("", "7.00"), (None, "9.00")), False),
    # Chaque cbc:Amount d'une remise retenue est additionné.
    ("185.00", "2", "100.00", None, (("false", ["10.00", "5.00"]),), False),
    # Somme arrondie au centime, demis vers +infini : 20.005 → 20.01 ; −20.005 → −20.00 ; 2.005 → 2.01.
    ("179.97", "2", "100.00", None, (("false", "10.002"), ("false", "10.003")), False),
    ("179.969", "2", "100.00", None, (("false", "10.002"), ("false", "10.003")), True),
    ("220.02", "2", "100.00", None, (("false", "-10.002"), ("false", "-10.003")), False),
    ("220.021", "2", "100.00", None, (("false", "-10.002"), ("false", "-10.003")), True),
    ("202.03", "2", "100.00", None, (("true", "2.005"),), False), ("202.031", "2", "100.00", None, (("true", "2.005"),), True),
    ("202.02", "2", "100.00", None, (("true", "2.004"),), False), ("202.021", "2", "100.00", None, (("true", "2.004"),), True),
    # Ni le montant net, ni la quantité, ni le prix ne sont arrondis.
    ("200.006", "2", "100.003", None, (), False), ("0.335", "3.35", "0.1", None, (), False),
    (" 200.00\n", "\t2 ", " 100.00 ", None, (), False), ("+200.", "2.", "100", None, (), False),
])
def test_r120_reproduces_the_six_variables_and_the_official_slack(net, quantity, price, base, items, violated):
    model = _with_lines(_line_context(net, quantity, price, base, _line_items(*items)))
    assert _scope_of(R120, model) == EVALUATED
    assert bool(CHECKS[R120](model)) is violated


def test_r120_reads_the_invoiced_quantity_even_for_a_credit_note_line():
    """« if (/ubl-invoice:Invoice) » teste la racine du fichier, toujours une facture ici : la quantité d'une
    cac:CreditNoteLine placée dans une extension est sa quantité FACTURÉE — absente, donc 1."""
    credit = _line_context("100.00", None, "100.00", element="cac:CreditNoteLine", path=EXTENSION + "/cac:CreditNoteLine")
    assert CHECKS[R120](_with_lines(credit)) == []
    model = parse_ubl_invoice(str(FIX / "pep_r16_r120_ligne_avoir_dans_extension.xml"))
    (error,) = CHECKS[R120](model)                                       # quantité créditée 2 : jamais lue
    assert (error.received_value, error.expected_value) == ("0.00", "100.00")
    assert error.xml_tag == EXTENSION + "/cac:CreditNoteLine/cbc:LineExtensionAmount"


def test_r120_each_line_of_the_file_is_a_context(tmp_path):
    for name, path in (("pep_r16_r120_ligne_imbriquee.xml",
                        "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"),
                       ("pep_r16_r120_ligne_dans_extension.xml", EXTENSION + "/cac:InvoiceLine")):
        report = _run(name, tmp_path / name).report
        (entry,) = report["erreurs"]
        assert entry["regle"] == R120 and entry["balise_xml"] == path + "/cbc:LineExtensionAmount"
    # Une violation par ligne fautive, dans l'ordre du document.
    model = _with_lines(_line_context("1.00", path="/ubl:Invoice/cac:InvoiceLine[1]"),
                        _line_context("200.00", path="/ubl:Invoice/cac:InvoiceLine[2]"),
                        _line_context("3.00", path="/ubl:Invoice/cac:InvoiceLine[3]"))
    assert [e.xml_tag for e in CHECKS[R120](model)] == [
        "/ubl:Invoice/cac:InvoiceLine[1]/cbc:LineExtensionAmount", "/ubl:Invoice/cac:InvoiceLine[3]/cbc:LineExtensionAmount"]


@pytest.mark.parametrize("kwargs, expected", [
    (dict(net=["200.00", "200.00"]), MULTIPLE_VALUES), (dict(quantity=["2", "2"]), MULTIPLE_VALUES),
    (dict(price=["100.00", "100.00"]), MULTIPLE_VALUES), (dict(base=["1", "1"]), MULTIPLE_VALUES),
    (dict(net="abc"), UNREADABLE), (dict(quantity="deux"), UNREADABLE), (dict(price="1e2"), UNREADABLE),
    (dict(base="INF"), UNREADABLE), (dict(net=""), UNREADABLE), (dict(quantity="2 0"), UNREADABLE),
])
def test_r120_is_not_evaluable_when_a_variable_cannot_be_computed(kwargs, expected):
    """Impossible après le schéma. Une ligne non évaluable rend la règle non évaluable : aucune violation,
    même pour une autre ligne fautive."""
    wrong = _line_context("1.00", path="/ubl:Invoice/cac:InvoiceLine[2]")
    model = _with_lines(_line_context(**kwargs), wrong)
    assert _scope_of(R120, model) == expected and CHECKS[R120](model) == []
    assert len(CHECKS[R120](_with_lines(wrong))) == 1


def test_r120_not_evaluable_states_of_the_line_allowances_and_charges():
    # Plusieurs indicateurs dans une remise de la ligne : normalize-space reçoit plusieurs éléments.
    model = _with_lines(_line_context(items=_line_items((["true", "true"], "5.00"))))
    assert _scope_of(R120, model) == MULTIPLE_VALUES and CHECKS[R120](model) == []
    # Montant illisible d'une remise RETENUE : la somme échoue.
    for indicator in ("true", "false"):
        model = _with_lines(_line_context(items=_line_items((indicator, "abc"))))
        assert _scope_of(R120, model) == UNREADABLE and CHECKS[R120](model) == []
    # Montant illisible d'une remise NON retenue (indicateur « 1 ») : jamais converti, règle évaluée.
    model = _with_lines(_line_context(items=_line_items(("1", "abc"))))
    assert _scope_of(R120, model) == EVALUATED and CHECKS[R120](model) == []


@pytest.mark.parametrize("net, expected", [
    ("10.00", EVALUATED), ("10.01", EVALUATED), ("9.99", EVALUATED),      # loin de la limite : même réponse partout
    ("10.02", DIVISION_PRECISION), ("9.98", DIVISION_PRECISION),          # à la limite exacte : dépend du processeur
    ("10.03", EVALUATED), ("9.97", EVALUATED),
    ("10.020000000000000001", DIVISION_PRECISION),                        # dans la zone d'incertitude du quotient
    ("10.0200000000001", EVALUATED),
])
def test_r120_division_without_a_finite_decimal_expansion(net, expected):
    """3 × (10.00 ÷ 3) : le quotient n'a pas d'écriture décimale finie ; le nombre de chiffres conservés est
    « défini par l'implémentation ». La règle ne répond que si la réponse est la même pour le quotient exact
    et pour ses encadrements à dix-huit chiffres ; sinon elle est non évaluable."""
    model = _with_lines(_line_context(net, "3", "10.00", "3"))
    assert _scope_of(R120, model) == expected
    errors = CHECKS[R120](model)
    if expected == DIVISION_PRECISION:
        assert errors == []
    else:
        assert bool(errors) is (abs(Decimal(net) - 10) > Decimal("0.02"))


def test_r120_quotient_candidates():
    assert peppol._quotients(Decimal("100.00"), Decimal("4")) == [Fraction(25)]             # division exacte
    assert peppol._quotients(Decimal("1"), Decimal("8")) == [Fraction(1, 8)]
    candidates = peppol._quotients(Decimal("10.00"), Decimal("3"))
    assert Fraction(10, 3) in candidates and len(candidates) == 5
    assert candidates[0] == Fraction("3.33333333333333333") and candidates[-1] == Fraction("3.33333333333333334")
    assert Fraction("3.333333333333333333") in candidates and Fraction("3.333333333333333334") in candidates
    # Une division exacte à la limite de la marge est évaluée sans ambiguïté.
    exact = _with_lines(_line_context("75.02", "3", "100.00", "4"))
    assert _scope_of(R120, exact) == EVALUATED and CHECKS[R120](exact) == []
    exact = _with_lines(_line_context("75.021", "3", "100.00", "4"))
    assert len(CHECKS[R120](exact)) == 1


def test_r120_division_precision_is_published_and_never_counted_as_evaluated(tmp_path):
    name = "pep_r16_r120_precision_de_division.xml"
    result = _run(name, tmp_path)
    scope, summary = result.report["portee_validation"], result.trace.rule_scope
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert {"regle": R120, "statut": "NON_EVALUABLE", "motif": "PRECISION_DE_DIVISION",
            "explication": PRECISION_LABEL} in scope["detail_non_evaluees"]
    assert summary.not_evaluable == ((R120, "PRECISION_DE_DIVISION"),)
    assert R120 in summary.called and R120 not in summary.evaluated and R120 not in summary.violated
    # R121 et R130 ne lisent pas les variables de R120 : elles restent évaluées (et satisfaites).
    assert R121 in summary.evaluated and R130 in summary.evaluated
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (55, 45, 44)
    assert report_generator._SCOPE_MOTIF_LABELS[peppol.MOTIF_DIVISION_PRECISION] == PRECISION_LABEL
    # Même ligne, loin de la limite : évaluée et satisfaite.
    near = _run("pep_r16_r120_division_sans_ecriture_finie.xml", tmp_path / "loin")
    assert near.report["erreurs"] == [] and R120 in near.trace.rule_scope.evaluated


def test_r120_rounded_sum_uses_the_rounding_of_the_en16931_rules():
    """round(somme * 10 * 10) div 100 : même utilitaire que les règles EN 16931 (demis vers +infini)."""
    assert peppol._round2 is cn_rules._round2
    for values, expected in ((["10.002", "10.003"], "20.01"), (["-10.002", "-10.003"], "-20.00"), (["2.005"], "2.01"),
                             (["2.004"], "2.00"), (["-2.005"], "-2.00"), (["-2.006"], "-2.01"), ([], "0"),
                             (["1" + "0" * 40 + ".005", "0.000"], "1" + "0" * 40 + ".01")):
        assert peppol._rounded_sum([Decimal(value) for value in values]) == Decimal(expected), values


# ============================================================
# R121 — not(cac:Price/cbc:BaseQuantity) or xs:decimal(cac:Price/cbc:BaseQuantity) > 0
# ============================================================

@pytest.mark.parametrize("base, violated", [
    (None, False), ("1", False), ("10", False), ("0.001", False), (" 2\n", False), ("+1.", False),
    ("0", True), ("0.00", True), ("-0", True), ("-1", True), ("-0.001", True),
])
def test_r121_requires_a_base_quantity_above_zero_when_it_is_declared(base, violated):
    model = _with_lines(_line_context("200.00", "2", "100.00", base))
    assert _scope_of(R121, model) == EVALUATED
    errors = CHECKS[R121](model)
    assert bool(errors) is violated
    if violated:
        assert (errors[0].bt, errors[0].received_value, errors[0].line) == ("BT-149", base, 103)
        assert errors[0].xml_tag == INVOICE_LINE_PATH + "/cac:Price/cbc:BaseQuantity"


def test_r121_not_evaluable_states_and_independence_from_r120():
    for base, expected in ((["1", "1"], MULTIPLE_VALUES), ("abc", UNREADABLE), ("", UNREADABLE), ("1e1", UNREADABLE)):
        model = _with_lines(_line_context(base=base), _line_context(base="0", path="/ubl:Invoice/cac:InvoiceLine[2]"))
        assert _scope_of(R121, model) == expected and CHECKS[R121](model) == []
    # R121 ne lit aucune variable de R120 : montant net illisible, R121 reste évaluée.
    model = _with_lines(_line_context(net="abc", base="0"))
    assert _scope_of(R120, model) == UNREADABLE and _scope_of(R121, model) == EVALUATED
    assert len(CHECKS[R121](model)) == 1 and CHECKS[R120](model) == []
    # Une quantité de base nulle viole R121 et vaut 1 pour R120.
    model = parse_ubl_invoice(str(FIX / "pep_r16_r121_quantite_de_base_nulle.xml"))
    assert len(CHECKS[R121](model)) == 1 and CHECKS[R120](model) == []


# ============================================================
# R130 — not($hasQuantity) or @unitCode = $quantity/@unitCode
# ============================================================

def _base_quantity(unit, invoiced=("C62",), credited=0, holder="cac:InvoiceLine", path=INVOICE_LINE_PATH):
    """`invoiced` : unité de chaque cbc:InvoicedQuantity de l'élément porteur (None = sans attribut)."""
    return UblPriceBaseQuantity(
        raw_text="1", unit_code=unit, holder_element=holder,
        holder_location=XmlLocation(path=path, line=87, document_level=True), holder_ids=["1"],
        invoiced_quantities=[UblQuantityOccurrence(raw_text="2", unit_code=code) for code in invoiced],
        credited_quantity_count=credited,
        location=XmlLocation(path=path + "/cac:Price/cbc:BaseQuantity", line=103))


def _with_base_quantities(*occurrences):
    model = _reference()
    model.price_base_quantities = list(occurrences)
    return model


@pytest.mark.parametrize("unit, invoiced, credited, violated", [
    ("C62", ("C62",), 0, False),
    ("KGM", ("C62",), 0, True),
    ("c62", ("C62",), 0, True),                    # sensible à la casse
    ("C62 ", ("C62",), 0, True), ("C62", (" C62",), 0, True),      # aucune normalisation : caractère pour caractère
    ("", ("",), 0, False), ("", ("C62",), 0, True), ("C62", ("",), 0, True),   # un attribut vide existe
    ("C62", (None,), 0, True),                     # quantité facturée sans unité : séquence vide, comparaison fausse
    ("C62", (), 0, False),                         # aucune quantité : not($hasQuantity)
    ("C62", (), 1, True),                          # quantité créditée seule : $quantity est vide
    ("C62", ("C62",), 1, False),
    ("C62", ("KGM", "C62"), 0, False),             # comparaison générale : une unité suffit
    ("C62", ("KGM", None), 0, True),
])
def test_r130_compares_the_unit_codes_character_by_character(unit, invoiced, credited, violated):
    model = _with_base_quantities(_base_quantity(unit, invoiced, credited))
    assert _scope_of(R130, model) == EVALUATED                         # aucune conversion : toujours évaluable
    errors = CHECKS[R130](model)
    assert bool(errors) is violated
    if violated:
        assert errors[0].received_value == unit and errors[0].bt == "BT-150"
        assert errors[0].xml_tag == INVOICE_LINE_PATH + "/cac:Price/cbc:BaseQuantity/@unitCode"


def test_r130_context_is_every_price_base_quantity_carrying_a_unit(tmp_path):
    # Sans attribut unitCode : hors contexte (règle non applicable), bien que la ligne porte une quantité de base.
    without = _run("pep_r16_r130_base_sans_unite.xml", tmp_path / "sans")
    assert without.report["erreurs"] == []
    assert (R130, "CONTEXTE_ABSENT") in without.trace.rule_scope.not_applicable
    # Une quantité de base par porteur : chacune est comparée à la quantité de SON porteur.
    model = _with_base_quantities(
        _base_quantity("KGM", ("KGM",), path="/ubl:Invoice/cac:InvoiceLine[1]"),
        _base_quantity("KGM", ("C62",), path="/ubl:Invoice/cac:InvoiceLine[2]"),
        _base_quantity("KGM", (), holder="cac:Autre", path="/ubl:Invoice/cac:Autre"))
    assert [e.xml_tag for e in CHECKS[R130](model)] == ["/ubl:Invoice/cac:InvoiceLine[2]/cac:Price/cbc:BaseQuantity/@unitCode"]
    # Exemple officiel : quantités de base de même unité que la quantité facturée.
    official = parse_ubl_invoice(str(REAL / "valid" / "Allowance-example.xml"))
    assert [(b.unit_code, [q.unit_code for q in b.invoiced_quantities]) for b in official.price_base_quantities] == [
        ("C62", ["C62"]), ("C62", ["C62"])]
    assert CHECKS[R130](official) == []


# ============================================================
# Modèle : ajout seulement ; rapports des autres profils inchangés
# ============================================================

def test_lot2_model_extension_is_additive_and_the_en16931_data_are_untouched():
    from models.ubl_invoice import UblInvoice
    blank = UblInvoice()
    assert (blank.allowance_charge_contexts, blank.line_contexts, blank.price_base_quantities) == (None, None, None)
    model = parse_ubl_invoice(str(FIX / "pep_r16_lot2_multi_erreurs.xml"))
    # Données lues par les règles EN 16931 : celles de R16-a, inchangées (valeurs écrites à la main).
    assert [(i.charge_indicator_raw, i.amount.raw_text) for i in model.all_allowance_charges] == [
        ("false", "30.00"), ("false", "10.00"), ("true", "15.00"), ("1", "5.00")]
    assert [(line.line_id, line.invoiced_quantity.raw_text, line.line_extension_amount.raw_text,
             line.price_amount.raw_text) for line in model.lines] == [("1", "2", "210.00", "100.00"), ("2", "1", "50.00", "50.00")]
    assert (model.lines[1].base_quantity.raw_text, model.lines[1].base_quantity.unit_code) == ("0", "KGM")
    assert model.nested_lines == [] and len(model.allowance_charges) == 4
    assert model.monetary_total.allowance_total_amount.raw_text == "40.00"
    assert model.monetary_total.charge_total_amount.raw_text == "20.00"


def test_en16931_rules_and_their_texts_are_the_same_with_or_without_the_lot2_data(tmp_path):
    """Les 38 règles EN 16931 ne lisent aucune donnée du lot 2 : mêmes violations, mêmes textes, que les
    listes du lot 2 soient remplies ou non."""
    for name in ("pep_r16_lot2_multi_erreurs.xml", "pep_r16_r120_quantite_absente.xml",
                 "pep_r16_r130_quantite_sans_unite.xml", "pep_r16_r120_prix_absent.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        with_data = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                     for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS for e in function(model)]
        model.allowance_charge_contexts = model.line_contexts = model.price_base_quantities = None
        without = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                   for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS for e in function(model)]
        assert with_data == without, name
        report = _run(name, tmp_path / name).report
        assert [(e["regle"], e["message"]) for e in report["erreurs"] if not e["regle"].startswith("PEPPOL-")] == [
            (rule_id, message) for rule_id, message, _r, _x, _l in with_data], name
