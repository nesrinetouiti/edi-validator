# -*- coding: utf-8 -*-
"""R16-b, lots 1 à 5 — règles Peppol BIS Billing 3.0 de la facture UBL.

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

R16-b, lot 3 — neuf compléments syntaxiques s'ajoutent, à la suite : PEPPOL-EN16931-F001,
R008, R002, R100, R101, puis UBL-DT-01, UBL-SR-12, UBL-SR-18 et UBL-SR-48 (noyau CEN
que Peppol applique ; source : EN16931-UBL-validation-preprocessed.sch, 1.3.16).
Attendus actualisés dans ce fichier : les compteurs du lot 2 (17 règles Peppol, 55
règles appelées, 44 évaluées et 11 non évaluées pour la facture de référence) valent
désormais 26, 64, 52 et 12 ; chaque ligne modifiée porte la mention « lot 3 » et sa
valeur d'avant. Sept fixtures des lots 1 et 2 portent un élément vide ou un montant
à trois décimales : elles reçoivent en plus une violation de R008 ou de UBL-DT-01
(liste complète, avant → après, dans la section du lot 3, à la fin du fichier).

R16-b, lot 4 — cinq règles de listes de codes s'ajoutent, à la suite : PEPPOL-EN16931-CL002,
CL003, CL006, P0112 et CL001. Aucune liste de codes n'est recopiée depuis l'artefact Peppol : les
quatre listes exécutées sont celles des assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24
(artefacts 1.3.16, EUPL 1.2), égales aux variables Peppol (preuve : section du lot 4, à la fin du
fichier). Attendus actualisés dans ce fichier : les compteurs du lot 3 (26 règles Peppol, 64 règles
appelées, 52 évaluées et 12 non évaluées pour la facture de référence) valent désormais 31, 69, 53
et 16 ; chaque ligne modifiée porte la mention « lot 4 » et sa valeur d'avant. Aucune fixture des
lots précédents ne reçoit de violation nouvelle.

R16-b, lot 5 — neuf règles de listes de codes du noyau CEN que Peppol applique s'ajoutent, à la suite :
BR-CL-01, BR-CL-03, BR-CL-04, BR-CL-14, BR-CL-16, BR-CL-17, BR-CL-18, BR-CL-22 et BR-CL-23 (source :
EN16931-UBL-validation-preprocessed.sch, artefacts CEN 1.3.16, pattern « Codesmodel »). Chaque liste est celle de
son assertion CEN ; celles de BR-CL-16 et de BR-CL-18 sont les listes déjà déclarées pour l'avoir (mêmes objets).
Attendus actualisés dans ce fichier : les compteurs du lot 4 (31 règles Peppol, 69 règles appelées, 53 évaluées et
16 non évaluées pour la facture de référence) valent désormais 40, 78, 60 et 18 ; chaque ligne modifiée porte la
mention « lot 5 » et sa valeur d'avant. Cinq fixtures des lots précédents, volontairement écrites avec un code vide
ou un code écrit autrement que dans sa liste, reçoivent une violation nouvelle (liste fermée, avant → après, dans
la section du lot 5, à la fin du fichier).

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
    UblDateOccurrence,
    UblDocumentContext,
    UblEmptyElement,
    UblLineContext,
    UblLineDocumentReference,
    UblPartyOccurrence,
    UblPartyTaxSchemeValues,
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
# Lot 3 (ajout) : compléments syntaxiques.
F001, R008, R002 = "PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002"
R100, R101 = "PEPPOL-EN16931-R100", "PEPPOL-EN16931-R101"
DT01, SR12, SR18, SR48 = "UBL-DT-01", "UBL-SR-12", "UBL-SR-18", "UBL-SR-48"

# Liste fermée des règles livrées, dans l'ordre d'exécution (écrite à la main).
# R16-b, lot 2 — attendu actualisé (avant : les dix règles du lot 1) : les sept règles du lot 2 suivent.
LOT1_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005)
LOT2_RULE_IDS = (R040, R041, R042, R043, R120, R121, R130)
# R16-b, lot 3 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS, dix-sept règles) : les neuf
# compléments syntaxiques du lot 3 suivent.
LOT3_RULE_IDS = (F001, R008, R002, R100, R101, DT01, SR12, SR18, SR48)
# Lot 4 (ajout) : listes de codes.
CL002, CL003, CL006 = "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL006"
P0112, CL001 = "PEPPOL-EN16931-P0112", "PEPPOL-EN16931-CL001"
LOT4_RULE_IDS = (CL002, CL003, CL006, P0112, CL001)
# R16-b, lot 4 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS, vingt-six règles) :
# les cinq règles de listes de codes du lot 4 suivent.
# Lot 5 (ajout) : listes de codes du noyau CEN.
CL01, CL03, CL04, CL14, CL16 = "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16"
CL17, CL18, CL22, CL23 = "BR-CL-17", "BR-CL-18", "BR-CL-22", "BR-CL-23"
LOT5_RULE_IDS = (CL01, CL03, CL04, CL14, CL16, CL17, CL18, CL22, CL23)
# R16-b, lot 5 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS,
# trente et une règles) : les neuf règles de listes de codes du noyau CEN suivent.
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS + LOT5_RULE_IDS
LOT_IMPLEMENTATION_IDS = tuple("PEPPOL-INV." + rule_id for rule_id in LOT_RULE_IDS)
assert LOT_IMPLEMENTATION_IDS[31:] == (
    "PEPPOL-INV.BR-CL-01", "PEPPOL-INV.BR-CL-03", "PEPPOL-INV.BR-CL-04", "PEPPOL-INV.BR-CL-14", "PEPPOL-INV.BR-CL-16",
    "PEPPOL-INV.BR-CL-17", "PEPPOL-INV.BR-CL-18", "PEPPOL-INV.BR-CL-22", "PEPPOL-INV.BR-CL-23")
LOT_COVERAGE = {
    R007: "COV-PEP-13", R004: "COV-PEP-14",
    R003: "COV-PEP-15", R010: "COV-PEP-16", R020: "COV-PEP-16", R051: "COV-PEP-18",
    R053: "COV-PEP-17", R054: "COV-PEP-17", R055: "COV-PEP-17", R005: "COV-PEP-17",
    # Lot 2
    R040: "COV-PEP-19", R041: "COV-PEP-19", R042: "COV-PEP-19", R043: "COV-PEP-19",
    R120: "COV-PEP-20", R121: "COV-PEP-20", R130: "COV-PEP-20",
    # Lot 3 (ajout) : identifiants des compléments syntaxiques du référentiel.
    F001: "SYN-PEP-01", R008: "SYN-PEP-02", R002: "SYN-PEP-03", R100: "SYN-PEP-04", R101: "SYN-PEP-05",
    DT01: "SYN-PEP-CORE-01", SR12: "SYN-PEP-CORE-02", SR18: "SYN-PEP-CORE-03", SR48: "SYN-PEP-CORE-04",
    # Lot 4 (ajout) : une règle de liste de codes n'a pas d'identifiant de couverture dans le référentiel.
    CL002: None, CL003: None, CL006: None, P0112: None, CL001: None,
    # Lot 5 (ajout) : de même pour les règles de listes de codes du noyau CEN.
    CL01: None, CL03: None, CL04: None, CL14: None, CL16: None, CL17: None, CL18: None, CL22: None, CL23: None,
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
    # R16-b, lot 3 — attendu actualisé (avant : []) : R003 reste satisfaite (un élément vide existe) ; l'élément vide viole R008.
    "pep_r16_r003_reference_vide.xml": [R008],
    # R16-b, lot 3 — attendu actualisé (avant : [R003, R053]) : le second élément Invoice porte deux blocs de partie vides.
    "pep_r16_r003_document_dans_extension.xml": [R003, R053, R008, R008],
    # ---- R010 / R020 : adresses électroniques
    "pep_r16_r010_acheteur_sans_adresse.xml": [R010],
    # R16-b, lot 3 — attendu actualisé (avant : []) : R010 reste satisfaite (un élément vide existe) ; l'élément vide viole R008.
    "pep_r16_r010_adresse_vide.xml": [R008],
    # R16-b, lot 3 — attendu actualisé (avant : ["BR-07", "BR-10"]) : sans cac:Party, R010 non applicable ; le bloc vide viole R008.
    "pep_r16_r010_acheteur_sans_partie.xml": ["BR-07", "BR-10", R008],
    "pep_r16_r010_partie_dans_extension.xml": [R010],           # contexte relatif : où qu'il soit
    "pep_r16_r020_vendeur_sans_adresse.xml": [R020],
    # ---- R051 : devise des montants
    "pep_r16_r051_devise_total_differente.xml": [R051],
    "pep_r16_r051_devise_imbriquee_differente.xml": [R051],
    "pep_r16_r051_base_imposable_devise_differente.xml": [R051],
    "pep_r16_r051_code_devise_espace.xml": [R051],              # « EUR » suivi d'une espace : comparaison au caractère près
    # R16-b, lot 5 — attendu actualisé (avant : [R051]) : la devise vide du montant à payer n'est pas un code de la liste.
    "pep_r16_r051_devise_montant_vide.xml": [R051, CL03],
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
    # R16-b, lot 3 — attendu actualisé (avant : la même liste sans les deux R008) : les deux codes de devise vides violent R008.
    # R16-b, lot 5 — attendu actualisé (avant : la même liste sans BR-CL-04) : la devise vide du document n'est pas un code
    # de la liste (BR-CL-05, qui viserait la devise de comptabilisation vide, n'est pas livrée).
    "pep_r16_r005_devises_vides.xml": ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005, R008, R008, CL04],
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
    # R16-b, lot 3 — attendu actualisé (avant : [R041, R042]) : le second élément Invoice porte deux blocs de partie vides.
    "pep_r16_r040_document_dans_extension.xml": [R041, R042, R008, R008],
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
    # R16-b, lot 3 — attendu actualisé (avant : []) : R120 reste satisfaite (20.005 arrondi à 20.01 : 179.99 pour 179.97) ; les deux
    # remises de ligne, écrites avec trois décimales (10.002 et 10.003), violent UBL-DT-01.
    "pep_r16_r120_arrondi_demi_centime.xml": [DT01, DT01],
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
    # ================= LOT 3 (écrit à la main d'après le texte des assertions) =================
    # ---- F001 : date écrite en dix caractères, AAAA-MM-JJ
    "pep_r16_f001_date_fuseau_z.xml": [F001],                   # « 2026-03-15Z » : onze caractères
    "pep_r16_f001_date_fuseau_decalage.xml": [F001],            # « 2026-04-14+01:00 » : seize caractères
    "pep_r16_f001_date_espaces.xml": [F001],                    # espace avant la date : onze caractères
    "pep_r16_f001_date_espace_insecable.xml": [F001],           # espace insécable après la date : onze caractères
    "pep_r16_f001_annee_negative.xml": [F001],                  # « -2026-03-15 »
    "pep_r16_f001_annee_cinq_chiffres.xml": [F001],             # « 12026-04-14 »
    "pep_r16_f001_commentaire_dans_date.xml": [],               # deux nœuds texte : F001 non évaluable
    "pep_r16_f001_commentaire_en_fin.xml": [],                  # un seul nœud texte de dix caractères
    "pep_r16_f001_periodes_et_livraison.xml": [F001] * 4,       # exigibilité, début de période, livraison, fin de période de ligne
    "pep_r16_f001_dates_valides_partout.xml": [],               # sept dates de dix caractères
    "pep_r16_f001_date_hors_libelle.xml": [F001, F001],         # facture antérieure, référence de contrat
    # ---- R008 : aucun élément vide
    "pep_r16_r008_note_vide.xml": [R008],
    "pep_r16_r008_element_vide_avec_attribut.xml": [R008],      # les attributs ne sont pas lus
    "pep_r16_r008_element_espaces.xml": [R008],                 # retours à la ligne et espaces seulement
    "pep_r16_r008_espace_insecable.xml": [],                    # une espace insécable n'est pas un espace XML
    "pep_r16_r008_commentaire_seul.xml": [R008],                # un commentaire n'est ni un élément ni du texte
    "pep_r16_r008_agregats_vides.xml": [R008] * 3,              # élément d'adresse, livraison, conditions de paiement
    "pep_r16_r008_elements_de_ligne_vides.xml": [R008] * 3,     # note de ligne, élément sans libellé, description
    "pep_r16_r008_element_dans_extension.xml": [R008],          # autre espace de noms, dans une extension
    # ---- R002 : une seule note de niveau document, sauf vendeur et acheteur allemands
    "pep_r16_r002_deux_notes.xml": [R002],
    "pep_r16_r002_deux_notes_parties_allemandes.xml": [],       # « DE » et « DE » : exception de l'assertion
    # R16-b, lot 5 — attendu actualisé (avant : []) : l'exception de R002 joue toujours (« de » vaut « DE » pour elle) ; le pays
    # du vendeur écrit « de » n'est pas un code de la liste (BR-CL-14) ; « DE » entouré d'espaces en est un.
    "pep_r16_r002_pays_ecrit_en_minuscules.xml": [CL14],
    "pep_r16_r002_vendeur_seul_allemand.xml": [R002],           # « DE » et « FR »
    "pep_r16_r002_aucune_note.xml": [],                         # les notes d'une ligne ne sont pas visées
    # ---- R100 / R101 : référence de document d'une ligne
    "pep_r16_r100_reference_objet_facture.xml": [],             # une référence de type 130
    "pep_r16_r100_deux_references.xml": [R100],                 # dont une de type 130 : R101 satisfaite
    "pep_r16_r101_reference_autre_type.xml": [R101],            # type 50
    "pep_r16_r101_reference_sans_type.xml": [R101],
    "pep_r16_r101_type_avec_espace.xml": [R101],                # « 130 » précédé d'une espace : au caractère près
    "pep_r16_r101_deux_references_autres_types.xml": [R100, R101],
    # ---- UBL-DT-01 : deux caractères au plus après le point
    "pep_r16_dt01_trois_decimales.xml": [DT01],
    "pep_r16_dt01_zero_decimale.xml": [],                       # « 240 », « 240.0 » et « 200. »
    "pep_r16_dt01_espace_apres_montant.xml": [DT01],            # « 200.00 » suivi d'une espace
    "pep_r16_dt01_prix_et_remise_de_prix_non_vises.xml": [],    # prix unitaire et remise de prix : hors du contexte
    "pep_r16_dt01_commentaire_dans_montant.xml": [DT01],        # valeur entière « 240.000 »
    "pep_r16_dt01_montant_hors_liste.xml": [DT01],              # cbc:PerUnitAmount : tout nom terminé par « Amount »
    # ---- UBL-SR-12 / UBL-SR-18 : un seul identifiant de TVA
    "pep_r16_sr12_deux_identifiants_tva_vendeur.xml": [SR12],   # régimes « VAT » et « vat »
    "pep_r16_sr12_second_regime_non_tva.xml": [],               # second régime « FC »
    "pep_r16_sr12_regime_avec_espace.xml": [],                  # « VAT » précédé d'une espace : non compté
    "pep_r16_sr18_deux_identifiants_tva_acheteur.xml": [SR18],
    # ---- UBL-SR-48 : une catégorie de TVA, et une seule, par ligne
    "pep_r16_sr48_ligne_sans_categorie.xml": [SR48],            # seconde ligne, sans catégorie
    "pep_r16_sr48_ligne_deux_categories.xml": [SR48],
    "pep_r16_sr48_seule_ligne_sans_categorie.xml": ["BR-S-01", "BR-S-08", SR48],   # la ventilation reste sans origine
    # ---- plusieurs erreurs du lot 3
    "pep_r16_lot3_multi_erreurs.xml": [F001, R008, R002, R100, R101, DT01, SR12, SR18, SR48],
    # ================= LOT 4 (écrit à la main d'après le texte des assertions) =================
    # ---- CL002 : code de motif d'une remise (indicateur écrit « false »)
    "pep_r16_cl002_code_valide.xml": [],                         # « 95 » : code de la liste
    "pep_r16_cl002_code_hors_liste.xml": [CL002],                # « ZZZ »
    "pep_r16_cl002_espaces_xml_autour.xml": [],                  # « 95 » entouré d'espaces XML : normalize-space
    "pep_r16_cl002_espace_insecable.xml": [CL002],               # « 95 » suivi d'une espace insécable
    "pep_r16_cl002_commentaire_dans_code.xml": [],               # deux nœuds texte : CL002 non évaluable
    "pep_r16_cl002_indicateur_0_non_vise.xml": [R043],           # indicateur « 0 » : code hors du contexte ; R043
    "pep_r16_cl002_indicateur_espaces_non_vise.xml": [],         # « false » entouré d'espaces : code hors du contexte
    "pep_r16_cl002_indicateur_commentaire_vise.xml": [CL002],    # valeur entière « false » : code visé ; R043 non évaluable
    "pep_r16_cl002_remise_de_ligne.xml": [CL002],
    "pep_r16_cl002_remise_de_prix.xml": [CL002],                 # contexte relatif : la remise d'un prix est visée
    "pep_r16_cl002_remise_dans_conditions_de_livraison.xml": [CL002],
    "pep_r16_cl002_code_dans_extension.xml": [CL002],            # une violation : le code placé hors d'une remise n'est pas visé
    # ---- CL003 : code de motif d'une charge (indicateur écrit « true »)
    "pep_r16_cl003_code_valide.xml": [],                         # « FC » : code de la liste
    "pep_r16_cl003_code_hors_liste.xml": [CL003],                # « 95 » : code de motif de remise
    "pep_r16_cl003_casse_differente.xml": [CL003],               # « fc »
    "pep_r16_cl003_indicateur_1_non_vise.xml": [R043],           # indicateur « 1 » : code hors du contexte ; R043
    "pep_r16_cl003_charge_de_ligne.xml": [CL003],
    # ---- CL006 : code de description d'une période de facturation
    "pep_r16_cl006_code_valide.xml": [],                         # « 35 » : code de la liste
    "pep_r16_cl006_code_hors_liste.xml": [CL006],                # « 99 »
    "pep_r16_cl006_espaces_xml_autour.xml": [],
    "pep_r16_cl006_espace_insecable.xml": [CL006],
    "pep_r16_cl006_code_vide.xml": [R008, CL006],                # l'élément vide viole aussi R008, qui précède
    "pep_r16_cl006_commentaire_dans_code.xml": [],               # deux nœuds texte : CL006 non évaluable
    "pep_r16_cl006_periode_de_ligne.xml": [CL006],
    "pep_r16_cl006_deux_codes.xml": [CL006],                     # « 3 » et « 99 » : une violation, pour le second
    "pep_r16_cl006_code_hors_periode_de_facturation.xml": [],    # période de livraison : hors du contexte
    # ---- P0112 : codes de type 326 et 384 réservés aux factures entre parties allemandes
    "pep_r16_p0112_type_326_parties_francaises.xml": [P0112],
    "pep_r16_p0112_type_384_parties_francaises.xml": [P0112],
    "pep_r16_p0112_type_326_parties_allemandes.xml": [],
    # R16-b, lot 5 — attendu actualisé (avant : []) : P0112 reste satisfaite ; le pays du vendeur écrit « de » viole BR-CL-14.
    "pep_r16_p0112_type_384_parties_allemandes.xml": [CL14],
    "pep_r16_p0112_type_384_vendeur_seul_allemand.xml": [P0112],
    "pep_r16_p0112_type_326_espaces.xml": [P0112],               # « 326 » entouré d'espaces : normalize-space
    # R16-b, lot 5 — attendu actualisé (avant : []) : P0112 n'est toujours pas concernée (la valeur n'est ni 326 ni 384) ; « 326 »
    # suivi d'une espace insécable n'est pas un code de la liste des types de facture (BR-CL-01).
    "pep_r16_p0112_type_326_espace_insecable.xml": [CL01],
    "pep_r16_p0112_type_dans_extension.xml": [P0112],            # contexte relatif
    # ---- CL001 : type de fichier d'une pièce jointe
    "pep_r16_cl001_type_valide.xml": [],                         # application/pdf
    "pep_r16_cl001_type_hors_liste.xml": [CL001],                # application/xml
    "pep_r16_cl001_casse_differente.xml": [CL001],               # Application/PDF
    "pep_r16_cl001_espace_apres_le_type.xml": [CL001],           # attribut comparé tel quel
    "pep_r16_cl001_type_vide.xml": [CL001],
    "pep_r16_cl001_piece_d_un_contrat.xml": [CL001],             # deux pièces, une seule hors liste
    # ---- plusieurs erreurs du lot 4
    "pep_r16_lot4_multi_erreurs.xml": [CL002, CL003, CL006, P0112, CL001],
    # ================= LOT 5 (écrit à la main d'après le texte des assertions CEN) =================
    # ---- BR-CL-01 : code de type de facture
    "pep_r16_brcl01_code_valide.xml": [],                        # « 386 » : code de la liste
    "pep_r16_brcl01_code_hors_liste.xml": [CL01],                # « 999 »
    "pep_r16_brcl01_espaces_xml_autour.xml": [],                 # « 380 » entouré d'espaces XML : normalize-space
    "pep_r16_brcl01_code_avec_espace.xml": [CL01],               # « 38 0 » : un code qui contient un espace est refusé
    "pep_r16_brcl01_espace_insecable.xml": [CL01],               # « 380 » suivi d'une espace insécable
    "pep_r16_brcl01_code_d_avoir.xml": [CL01],                   # « 381 » : liste des types d'avoir, pas de facture
    "pep_r16_brcl01_code_vide.xml": ["BR-04", R008, CL01],       # non renseigné, élément vide, hors liste
    "pep_r16_brcl01_commentaire_dans_code.xml": [],              # valeur entière « 380 » : toujours évaluable
    "pep_r16_brcl01_type_dans_extension.xml": [CL01],            # contexte relatif
    # ---- BR-CL-03 : devise de chaque montant (R051 compare, elle, à la devise du document)
    "pep_r16_brcl03_devise_hors_liste.xml": [R051, CL03],        # « EURO »
    "pep_r16_brcl03_casse_differente.xml": [R051, CL03],         # « eur »
    "pep_r16_brcl03_espaces_xml_autour.xml": [R051],             # « EUR » entouré d'espaces : BR-CL-03 satisfaite
    "pep_r16_brcl03_code_avec_espace.xml": [R051, CL03],         # « EU R »
    "pep_r16_brcl03_espace_insecable.xml": [R051, CL03],
    "pep_r16_brcl03_total_de_comptabilisation.xml": [CL03],      # montant que R051 ne vise pas
    "pep_r16_brcl03_prix_de_ligne.xml": [R051, CL03],            # un seul des neuf montants
    # ---- BR-CL-04 : devise du document
    "pep_r16_brcl04_devise_hors_liste_partout.xml": [CL03] * 9 + [CL04],     # « EUX » partout : R051 satisfaite
    "pep_r16_brcl04_casse_differente_partout.xml": [CL03] * 9 + [CL04],      # « eur » partout
    "pep_r16_brcl04_extension_espaces_xml_autour.xml": [],       # second code, dans une extension : normalize-space
    "pep_r16_brcl04_extension_code_hors_liste.xml": [CL04],      # contexte relatif
    "pep_r16_brcl04_extension_code_avec_espace.xml": [CL04],
    "pep_r16_brcl04_extension_espace_insecable.xml": [CL04],
    # ---- BR-CL-14 : codes de pays
    "pep_r16_brcl14_code_valide.xml": [],                        # « BE »
    "pep_r16_brcl14_code_hors_liste.xml": [CL14],                # « XX »
    "pep_r16_brcl14_casse_differente.xml": [CL14],               # « fr »
    "pep_r16_brcl14_espaces_xml_autour.xml": [],
    "pep_r16_brcl14_code_avec_espace.xml": [CL14],               # « F R »
    "pep_r16_brcl14_espace_insecable.xml": [CL14],
    "pep_r16_brcl14_adresse_de_livraison.xml": [CL14],           # trois pays, un seul hors liste
    "pep_r16_brcl14_autres_adresses.xml": [CL14, CL14],          # siège du vendeur, représentant fiscal
    "pep_r16_brcl14_code_vide.xml": ["BR-09", R008, CL14],       # non renseigné, élément vide, hors liste
    "pep_r16_brcl14_pays_d_origine_non_vise.xml": [],            # cac:OriginCountry : hors du contexte
    # ---- BR-CL-16 : code de moyen de paiement
    "pep_r16_brcl16_code_valide.xml": [],                        # « 30 »
    "pep_r16_brcl16_code_hors_liste.xml": [CL16],                # « 99 »
    "pep_r16_brcl16_casse_differente.xml": [CL16],               # « zzz »
    "pep_r16_brcl16_espaces_xml_autour.xml": [],
    "pep_r16_brcl16_code_avec_espace.xml": [CL16],               # « 3 0 »
    "pep_r16_brcl16_espace_insecable.xml": [CL16],
    "pep_r16_brcl16_deux_moyens_un_seul_fautif.xml": [CL16],
    "pep_r16_brcl16_moyen_dans_une_remise.xml": [CL16],          # contexte relatif
    "pep_r16_brcl16_code_vide.xml": [R008, CL16],
    # ---- BR-CL-17 : catégorie de TVA d'une ventilation, d'une remise ou d'une charge. BR-S-01 est une équivalence
    # (des articles, remises ou charges « S » si et seulement si une ventilation « S ») : elle est violée dès que
    # la ventilation n'est plus « S » alors que l'article l'est.
    "pep_r16_brcl17_code_hors_liste.xml": ["BR-S-01", CL17],     # « X »
    "pep_r16_brcl17_casse_differente.xml": ["BR-S-01", CL17],    # « s »
    "pep_r16_brcl17_espaces_xml_autour.xml": [],
    "pep_r16_brcl17_code_avec_espace.xml": ["BR-S-01", CL17],    # « A E »
    "pep_r16_brcl17_espace_insecable.xml": ["BR-S-01", CL17],
    "pep_r16_brcl17_remise_document.xml": ["BR-S-08", CL17],     # la remise « X » n'entre plus dans la base « S »
    "pep_r16_brcl17_remise_de_ligne.xml": [CL17],                # catégorie d'une remise de ligne : contexte relatif
    "pep_r16_brcl17_code_vide.xml": ["BR-S-01", R008, CL17],
    "pep_r16_brcl17_brcl18_code_hors_liste_partout.xml": [CL17, CL18],   # plus aucune catégorie « S » : BR-S-… sans objet
    # ---- BR-CL-18 : catégorie de TVA de l'article d'une ligne. Ventilation « S » sans aucun article « S » : BR-S-01
    # (même équivalence) et BR-S-08 (base de la ventilation sans ligne).
    "pep_r16_brcl18_code_hors_liste.xml": ["BR-S-01", "BR-S-08", CL18],
    "pep_r16_brcl18_casse_differente.xml": ["BR-S-01", "BR-S-08", CL18],
    "pep_r16_brcl18_espaces_xml_autour.xml": [],
    "pep_r16_brcl18_code_avec_espace.xml": ["BR-S-01", "BR-S-08", CL18],
    "pep_r16_brcl18_espace_insecable.xml": ["BR-S-01", "BR-S-08", CL18],
    "pep_r16_brcl18_deux_lignes_une_fautive.xml": ["BR-S-08", CL18],     # il reste un article « S » : BR-S-01 satisfaite
    "pep_r16_brcl18_ligne_dans_extension.xml": [CL18],           # ligne de montant nul : aucune conséquence
    "pep_r16_brcl18_code_vide.xml": ["BR-S-01", "BR-S-08", R008, CL18],
    # ---- BR-CL-22 : code de motif d'exonération de TVA (casse indifférente)
    "pep_r16_brcl22_code_valide.xml": [],                        # « VATEX-EU-132 »
    "pep_r16_brcl22_code_hors_liste.xml": [CL22],                # « VATEX-XX-1 »
    "pep_r16_brcl22_casse_indifferente.xml": [],                 # « vatex-eu-132 » : comparé en majuscules
    "pep_r16_brcl22_espaces_xml_autour.xml": [],
    "pep_r16_brcl22_code_avec_espace.xml": [CL22],               # « VATEX-EU 132 »
    "pep_r16_brcl22_espace_insecable.xml": [CL22],
    "pep_r16_brcl22_code_de_l_article.xml": [CL22],              # deux codes, un seul hors liste
    "pep_r16_brcl22_code_vide.xml": [R008, CL22],
    "pep_r16_brcl22_code_dans_extension.xml": [CL22],            # aucun parent imposé
    "pep_r16_brcl22_commentaire_dans_code.xml": [],              # valeur entière : toujours évaluable
    # ---- BR-CL-23 : unité de mesure d'une quantité
    "pep_r16_brcl23_code_valide.xml": [],                        # « KGM »
    "pep_r16_brcl23_code_hors_liste.xml": [CL23],                # « ZZZZ »
    "pep_r16_brcl23_casse_differente.xml": [CL23],               # « c62 »
    "pep_r16_brcl23_espaces_xml_autour.xml": [],
    "pep_r16_brcl23_code_avec_espace.xml": [CL23],               # « C 62 »
    "pep_r16_brcl23_espace_insecable.xml": [CL23],
    "pep_r16_brcl23_quantite_de_base.xml": [R130, CL23],         # R130 : unité différente de celle de la quantité facturée
    "pep_r16_brcl23_unite_vide.xml": [CL23],                     # attribut présent et vide : BR-23 satisfaite
    "pep_r16_brcl23_ligne_d_avoir_dans_extension.xml": [CL23],   # quantité créditée, dans une extension
    # ---- code de motif vide dans une remise (complément du lot 4) : R008, puis CL002
    "pep_r16_lot5_code_de_motif_vide.xml": [R008, CL002],
    # ---- plusieurs erreurs du lot 5
    "pep_r16_lot5_multi_erreurs.xml": [CL01] + [CL03] * 9 + [CL04, CL14, CL16, CL17, CL18, CL22, CL23],
}
R16_FIXTURES = sorted(FIXTURE_VIOLATIONS)
LOT2_FIXTURES = sorted(name for name in FIXTURE_VIOLATIONS
                       if name.startswith(("pep_r16_r04", "pep_r16_r12", "pep_r16_r13", "pep_r16_lot2_")))
# R16-b, lot 3 — attendu actualisé (avant : 34 + 37) : 44 fixtures du lot 3 s'ajoutent.
# R16-b, lot 4 — attendu actualisé (avant : 34 + 37 + 44) : 41 fixtures du lot 4 s'ajoutent.
# R16-b, lot 5 — attendu actualisé (avant : 34 + 37 + 44 + 41) : 79 fixtures du lot 5 s'ajoutent.
EXPECTED_R16_FIXTURE_COUNT = 34 + 37 + 44 + 41 + 79
LOT3_FIXTURES = sorted(name for name in FIXTURE_VIOLATIONS if name.startswith((
    "pep_r16_f001_", "pep_r16_r008_", "pep_r16_r002_", "pep_r16_r100_", "pep_r16_r101_", "pep_r16_dt01_",
    "pep_r16_sr12_", "pep_r16_sr18_", "pep_r16_sr48_", "pep_r16_lot3_")))
LOT4_FIXTURES = sorted(name for name in FIXTURE_VIOLATIONS if name.startswith((
    "pep_r16_cl001_", "pep_r16_cl002_", "pep_r16_cl003_", "pep_r16_cl006_", "pep_r16_p0112_", "pep_r16_lot4_")))
LOT5_FIXTURES = sorted(name for name in FIXTURE_VIOLATIONS if name.startswith(("pep_r16_brcl", "pep_r16_lot5_")))

# Règles non évaluées de la facture de référence (écrit à la main) : ni remise ni charge de niveau document,
# aucun moyen de paiement, aucune devise de comptabilisation.
# R16-b, lot 2 — attendu actualisé (avant : les six premières) : sans remise ni charge, R040 à R043 n'ont pas
# de contexte ; sans quantité de base de prix, R130 non plus.
# R16-b, lot 3 — attendu actualisé (avant : la liste s'arrêtait à R130, onze règles) : sans aucun élément vide, R008 n'a pas de
# contexte ; les huit autres compléments sont évalués.
# R16-b, lot 4 — attendu actualisé (avant : la liste s'arrêtait à R008, douze règles) : sans remise ni charge, sans code de
# description de période et sans pièce jointe, CL002, CL003, CL006 et CL001 n'ont pas de contexte ; P0112 est évaluée.
# R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à CL001, seize règles) : sans moyen de paiement et sans code de
# motif d'exonération, BR-CL-16 et BR-CL-22 n'ont pas de contexte ; les sept autres règles du lot 5 sont évaluées.
REFERENCE_NOT_EVALUATED = ["BR-32", "BR-33", "BR-37", "BR-38", "BR-50", R005, R040, R041, R042, R043, R130, R008,
                           CL002, CL003, CL006, CL001, CL16, CL22]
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

# ---- Lot 3 (ajout) : écrit à la main d'après le contenu de chaque fixture. Lorsqu'une fixture porte plusieurs
# violations de la même règle, les champs figés sont ceux de la première.
ISSUE, DUE, FORMAT = "Date d'émission", "Date d'échéance", "AAAA-MM-JJ"
NOTE, EMPTY = "Note de la facture", "Élément vide"
LINE_REFERENCE, REFERENCE_TYPE = "Référence de document de la ligne", "Type de la référence de document de la ligne"
SUPPLIER, CUSTOMER = ROOT + "/cac:AccountingSupplierParty", ROOT + "/cac:AccountingCustomerParty"
TOTALS, CATEGORY = ROOT + "/cac:LegalMonetaryTotal", "Catégorie de TVA de l'article"
VIOLATION_DETAILS.update({
    # F001
    ("pep_r16_f001_date_fuseau_z.xml", F001): (ROOT + "/cbc:IssueDate", 9, "BT-2", ISSUE, "2026-03-15Z", FORMAT),
    ("pep_r16_f001_date_fuseau_decalage.xml", F001): (ROOT + "/cbc:DueDate", 10, "BT-9", DUE, "2026-04-14+01:00", FORMAT),
    ("pep_r16_f001_date_espaces.xml", F001): (ROOT + "/cbc:IssueDate", 9, "BT-2", ISSUE, "2026-03-15", FORMAT),
    ("pep_r16_f001_date_espace_insecable.xml", F001): (ROOT + "/cbc:IssueDate", 9, "BT-2", ISSUE, "2026-03-15", FORMAT),
    ("pep_r16_f001_annee_negative.xml", F001): (ROOT + "/cbc:IssueDate", 9, "BT-2", ISSUE, "-2026-03-15", FORMAT),
    ("pep_r16_f001_annee_cinq_chiffres.xml", F001): (ROOT + "/cbc:DueDate", 10, "BT-9", DUE, "12026-04-14", FORMAT),
    ("pep_r16_f001_periodes_et_livraison.xml", F001): (
        ROOT + "/cbc:TaxPointDate", 13, "BT-7", "Date d'exigibilité de la TVA", "2026-03-15Z", FORMAT),
    ("pep_r16_f001_date_hors_libelle.xml", F001): (
        ROOT + "/cac:BillingReference/cac:InvoiceDocumentReference/cbc:IssueDate", 18, "BT-26",
        "Date d'émission de la facture antérieure", "2026-01-31Z", FORMAT),
    # R008
    ("pep_r16_r008_note_vide.xml", R008): (ROOT + "/cbc:Note", 12, "BT-22", NOTE, None, None),
    ("pep_r16_r008_element_vide_avec_attribut.xml", R008): (ROOT + "/cbc:Note", 12, "BT-22", NOTE, None, None),
    ("pep_r16_r008_commentaire_seul.xml", R008): (ROOT + "/cbc:Note", 12, "BT-22", NOTE, None, None),
    ("pep_r16_r008_element_espaces.xml", R008): (
        ROOT + "/cbc:AccountingCost", 14, "BT-19", "Référence comptable de l'acheteur", None, None),
    ("pep_r16_r008_agregats_vides.xml", R008): (
        SUPPLIER + "/cac:Party/cac:PostalAddress/cbc:AdditionalStreetName", 23, "", EMPTY, None, None),
    ("pep_r16_r008_elements_de_ligne_vides.xml", R008): (LINE + "/cbc:Note", 89, "BT-127", "Note de la ligne", None, None),
    ("pep_r16_r008_element_dans_extension.xml", R008): (EXTENSION + "/Marqueur", 10, "", EMPTY, None, None),
    # R008 et UBL-DT-01 sur les fixtures des lots 1 et 2 (contenu inchangé)
    ("pep_r16_r003_reference_vide.xml", R008): (
        ROOT + "/cbc:BuyerReference", 14, "BT-10", "Référence de l'acheteur", None, None),
    ("pep_r16_r003_document_dans_extension.xml", R008): (
        EXTENSION + "/ubl:Invoice/cac:AccountingSupplierParty", 13, "BG-4", "Informations sur le vendeur", None, None),
    ("pep_r16_r010_adresse_vide.xml", R008): (
        CUSTOMER + "/cac:Party/cbc:EndpointID", 43, "BT-49", "Adresse électronique de l'acheteur", None, None),
    ("pep_r16_r010_acheteur_sans_partie.xml", R008): (CUSTOMER, 41, "BG-7", "Informations sur l'acheteur", None, None),
    ("pep_r16_r040_document_dans_extension.xml", R008): (
        EXTENSION + "/ubl:Invoice/cac:AccountingSupplierParty", 14, "BG-4", "Informations sur le vendeur", None, None),
    ("pep_r16_r120_arrondi_demi_centime.xml", DT01): (
        LINE_ITEM + "[1]/cbc:Amount", 94, "BT-136/BT-141", "Montant de la remise ou de la charge", "10.002", None),
    # R002
    ("pep_r16_r002_deux_notes.xml", R002): (ROOT + "/cbc:Note[2]", 13, "BT-22", NOTE, "2", "1"),
    ("pep_r16_r002_vendeur_seul_allemand.xml", R002): (ROOT + "/cbc:Note[2]", 13, "BT-22", NOTE, "3", "1"),
    # R100 / R101
    ("pep_r16_r100_deux_references.xml", R100): (
        LINE + "/cac:DocumentReference[2]", 95, "BT-128", LINE_REFERENCE, "2", "1"),
    ("pep_r16_r101_deux_references_autres_types.xml", R100): (
        LINE + "/cac:DocumentReference[2]", 95, "BT-128", LINE_REFERENCE, "2", "1"),
    ("pep_r16_r101_deux_references_autres_types.xml", R101): (
        LINE + "/cac:DocumentReference[1]/cbc:DocumentTypeCode", 91, "BT-128", REFERENCE_TYPE, "50", "130"),
    ("pep_r16_r101_reference_autre_type.xml", R101): (
        LINE + "/cac:DocumentReference/cbc:DocumentTypeCode", 91, "BT-128", REFERENCE_TYPE, "50", "130"),
    ("pep_r16_r101_reference_sans_type.xml", R101): (
        LINE + "/cac:DocumentReference/cbc:DocumentTypeCode", 91, "BT-128", REFERENCE_TYPE, None, "130"),
    ("pep_r16_r101_type_avec_espace.xml", R101): (
        LINE + "/cac:DocumentReference/cbc:DocumentTypeCode", 91, "BT-128", REFERENCE_TYPE, " 130", "130"),
    # UBL-DT-01
    ("pep_r16_dt01_trois_decimales.xml", DT01): (
        TOTALS + "/cbc:PayableAmount", 85, "BT-115", "Montant à payer", "240.000", None),
    ("pep_r16_dt01_espace_apres_montant.xml", DT01): (
        ROOT + "/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount", 70, "BT-116",
        "Base imposable d'une ventilation de TVA", "200.00 ", None),
    ("pep_r16_dt01_commentaire_dans_montant.xml", DT01): (
        TOTALS + "/cbc:TaxInclusiveAmount", 84, "BT-112", "Montant total TTC", "240.000", None),
    ("pep_r16_dt01_montant_hors_liste.xml", DT01): (
        ROOT + "/cac:TaxTotal/cac:TaxSubtotal/cbc:PerUnitAmount", 72, "", "Montant", "0.125", None),
    # UBL-SR-12 / UBL-SR-18
    ("pep_r16_sr12_deux_identifiants_tva_vendeur.xml", SR12): (
        SUPPLIER + "/cac:Party/cac:PartyTaxScheme[2]/cbc:CompanyID", 35, "BT-31", "Identifiant de TVA du vendeur",
        "2", "1"),
    ("pep_r16_sr18_deux_identifiants_tva_acheteur.xml", SR18): (
        CUSTOMER + "/cac:Party/cac:PartyTaxScheme[2]/cbc:CompanyID", 61, "BT-48", "Identifiant de TVA de l'acheteur",
        "2", "1"),
    # UBL-SR-48
    ("pep_r16_sr48_ligne_sans_categorie.xml", SR48): (
        ROOT + "/cac:InvoiceLine[2]/cac:Item/cac:ClassifiedTaxCategory", 109, "BT-151", CATEGORY, "0", "1"),
    ("pep_r16_sr48_ligne_deux_categories.xml", SR48): (
        LINE + "/cac:Item/cac:ClassifiedTaxCategory[2]", 100, "BT-151", CATEGORY, "2", "1"),
    ("pep_r16_sr48_seule_ligne_sans_categorie.xml", SR48): (
        LINE + "/cac:Item/cac:ClassifiedTaxCategory", 91, "BT-151", CATEGORY, "0", "1"),
})

# ---- Lot 4 (ajout) : écrit à la main d'après le contenu de chaque fixture.
REASON_CODE = "/cbc:AllowanceChargeReasonCode"
ALLOWANCE_CODE, CHARGE_CODE = "Code de motif de la remise", "Code de motif de la charge"
TAX_POINT_CODE, TYPE_CODE = "Code de la date d'exigibilité de la TVA", "Code de type de la facture"
PERIOD_CODE, MIME = ROOT + "/cac:InvoicePeriod/cbc:DescriptionCode", "Type de fichier de la pièce jointe"
ATTACHMENT = "/cac:Attachment/cbc:EmbeddedDocumentBinaryObject/@mimeCode"
SUPPORTING = ROOT + "/cac:AdditionalDocumentReference" + ATTACHMENT
VIOLATION_DETAILS.update({
    # CL002
    ("pep_r16_cl002_code_hors_liste.xml", CL002): (ITEM + REASON_CODE, 69, "BT-98", ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_espace_insecable.xml", CL002): (ITEM + REASON_CODE, 69, "BT-98", ALLOWANCE_CODE, "95", None),
    ("pep_r16_cl002_indicateur_commentaire_vise.xml", CL002): (
        ITEM + REASON_CODE, 69, "BT-98", ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_remise_de_ligne.xml", CL002): (LINE_ITEM + REASON_CODE, 93, "BT-140", ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_remise_de_prix.xml", CL002): (
        LINE + "/cac:Price/cac:AllowanceCharge" + REASON_CODE, 105, "", ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_remise_dans_conditions_de_livraison.xml", CL002): (
        ROOT + "/cac:DeliveryTerms/cac:AllowanceCharge" + REASON_CODE, 71, "", ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_code_dans_extension.xml", CL002): (
        ROOT + "/UBLExtensions/UBLExtension[1]/ExtensionContent/cac:AllowanceCharge" + REASON_CODE, 12, "",
        ALLOWANCE_CODE, "ZZZ", None),
    ("pep_r16_cl002_indicateur_0_non_vise.xml", R043): (ITEM + "/cbc:ChargeIndicator", 67, "BG-20", INDICATOR, "0", None),
    # CL003
    ("pep_r16_cl003_code_hors_liste.xml", CL003): (ITEM + REASON_CODE, 69, "BT-105", CHARGE_CODE, "95", None),
    ("pep_r16_cl003_casse_differente.xml", CL003): (ITEM + REASON_CODE, 69, "BT-105", CHARGE_CODE, "fc", None),
    ("pep_r16_cl003_charge_de_ligne.xml", CL003): (LINE_ITEM + REASON_CODE, 93, "BT-145", CHARGE_CODE, "95", None),
    ("pep_r16_cl003_indicateur_1_non_vise.xml", R043): (ITEM + "/cbc:ChargeIndicator", 67, "BG-21", INDICATOR, "1", None),
    # CL006
    ("pep_r16_cl006_code_hors_liste.xml", CL006): (PERIOD_CODE, 16, "BT-8", TAX_POINT_CODE, "99", None),
    ("pep_r16_cl006_espace_insecable.xml", CL006): (PERIOD_CODE, 16, "BT-8", TAX_POINT_CODE, "35", None),
    ("pep_r16_cl006_code_vide.xml", CL006): (PERIOD_CODE, 16, "BT-8", TAX_POINT_CODE, None, None),
    ("pep_r16_cl006_code_vide.xml", R008): (PERIOD_CODE, 16, "", EMPTY, None, None),
    ("pep_r16_cl006_deux_codes.xml", CL006): (PERIOD_CODE + "[2]", 17, "BT-8", TAX_POINT_CODE, "99", None),
    ("pep_r16_cl006_periode_de_ligne.xml", CL006): (
        LINE + "/cac:InvoicePeriod/cbc:DescriptionCode", 93, "", "Code de description de la période de facturation",
        "99", None),
    # P0112
    ("pep_r16_p0112_type_326_parties_francaises.xml", P0112): (ROOT + "/cbc:InvoiceTypeCode", 11, "BT-3", TYPE_CODE, "326", None),
    ("pep_r16_p0112_type_384_parties_francaises.xml", P0112): (ROOT + "/cbc:InvoiceTypeCode", 11, "BT-3", TYPE_CODE, "384", None),
    ("pep_r16_p0112_type_384_vendeur_seul_allemand.xml", P0112): (
        ROOT + "/cbc:InvoiceTypeCode", 11, "BT-3", TYPE_CODE, "384", None),
    ("pep_r16_p0112_type_326_espaces.xml", P0112): (ROOT + "/cbc:InvoiceTypeCode", 11, "BT-3", TYPE_CODE, "326", None),
    ("pep_r16_p0112_type_dans_extension.xml", P0112): (EXTENSION + "/cbc:InvoiceTypeCode", 10, "", TYPE_CODE, "384", None),
    # CL001
    ("pep_r16_cl001_type_hors_liste.xml", CL001): (SUPPORTING, 18, "BT-125", MIME, "application/xml", None),
    ("pep_r16_cl001_casse_differente.xml", CL001): (SUPPORTING, 18, "BT-125", MIME, "Application/PDF", None),
    ("pep_r16_cl001_espace_apres_le_type.xml", CL001): (SUPPORTING, 18, "BT-125", MIME, "application/pdf", None),
    ("pep_r16_cl001_type_vide.xml", CL001): (SUPPORTING, 18, "BT-125", MIME, None, None),
    ("pep_r16_cl001_piece_d_un_contrat.xml", CL001): (
        ROOT + "/cac:ContractDocumentReference" + ATTACHMENT, 18, "", MIME, "text/plain", None),
})

# ================= LOT 5 (ajout) : champs techniques des fixtures du lot 5 et, pour les cinq fixtures des lots
# précédents qui reçoivent une violation nouvelle, ceux de cette violation. Emplacements écrits en toutes lettres ;
# la ligne publiée est contrôlée, par le test, contre le fichier.
VIOLATION_DETAILS.update({
    ("pep_r16_brcl01_code_avec_espace.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", "38 0", None),
    ("pep_r16_brcl01_code_d_avoir.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", "381", None),
    ("pep_r16_brcl01_code_hors_liste.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", "999", None),
    ("pep_r16_brcl01_code_vide.xml", R008): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", None, None),
    ("pep_r16_brcl01_code_vide.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", None, None),
    ("pep_r16_brcl01_espace_insecable.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", "380", None),
    ("pep_r16_brcl01_type_dans_extension.xml", CL01): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:InvoiceTypeCode",
        10, "", "Code de type de la facture", "999", None),
    ("pep_r16_brcl03_casse_differente.xml", R051): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "eur", "EUR"),
    ("pep_r16_brcl03_casse_differente.xml", CL03): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount/@currencyID",
        85, "BT-115", "Montant à payer", "eur", None),
    ("pep_r16_brcl03_code_avec_espace.xml", R051): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "EU R", "EUR"),
    ("pep_r16_brcl03_code_avec_espace.xml", CL03): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount/@currencyID",
        85, "BT-115", "Montant à payer", "EU R", None),
    ("pep_r16_brcl03_devise_hors_liste.xml", R051): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "EURO", "EUR"),
    ("pep_r16_brcl03_devise_hors_liste.xml", CL03): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount/@currencyID",
        85, "BT-115", "Montant à payer", "EURO", None),
    ("pep_r16_brcl03_espace_insecable.xml", R051): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", "EUR\u00a0", "EUR"),
    ("pep_r16_brcl03_espace_insecable.xml", CL03): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount/@currencyID",
        85, "BT-115", "Montant à payer", "EUR", None),
    ("pep_r16_brcl03_espaces_xml_autour.xml", R051): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount", 85, "BT-5", "Montant à payer", " EUR ", "EUR"),
    ("pep_r16_brcl03_prix_de_ligne.xml", R051): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Price/cbc:PriceAmount", 102, "BT-5", "Prix unitaire", "EURO", "EUR"),
    ("pep_r16_brcl03_prix_de_ligne.xml", CL03): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Price/cbc:PriceAmount/@currencyID",
        102, "BT-146", "Prix unitaire", "EURO", None),
    ("pep_r16_brcl03_total_de_comptabilisation.xml", CL03): (
        "/ubl:Invoice/cac:TaxTotal[2]/cbc:TaxAmount/@currencyID", 83, "BT-111", "Montant total de TVA", "USX", None),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03): (
        "/ubl:Invoice/cac:TaxTotal/cbc:TaxAmount/@currencyID", 68, "BT-110", "Montant total de TVA", "eur", None),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL04): (
        "/ubl:Invoice/cbc:DocumentCurrencyCode", 13, "BT-5", "Devise de la facture", "eur", None),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03): (
        "/ubl:Invoice/cac:TaxTotal/cbc:TaxAmount/@currencyID", 68, "BT-110", "Montant total de TVA", "EUX", None),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL04): (
        "/ubl:Invoice/cbc:DocumentCurrencyCode", 13, "BT-5", "Devise de la facture", "EUX", None),
    ("pep_r16_brcl04_extension_code_avec_espace.xml", CL04): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:DocumentCurrencyCode",
        10, "", "Code de devise", "EU R", None),
    ("pep_r16_brcl04_extension_code_hors_liste.xml", CL04): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:DocumentCurrencyCode",
        10, "", "Code de devise", "XXZ", None),
    ("pep_r16_brcl04_extension_espace_insecable.xml", CL04): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:DocumentCurrencyCode",
        10, "", "Code de devise", "EUR", None),
    ("pep_r16_brcl14_adresse_de_livraison.xml", CL14): (
        "/ubl:Invoice/cac:Delivery/cac:DeliveryLocation/cac:Address/cac:Country/cbc:IdentificationCode",
        72, "BT-80", "Code de pays de l'adresse de livraison", "ZZ", None),
    ("pep_r16_brcl14_autres_adresses.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cac:RegistrationAddress/cac:Country/cbc:IdentificationCode",
        41, "", "Code de pays", "QQ", None),
    ("pep_r16_brcl14_casse_differente.xml", CL14): (
        "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        52, "BT-55", "Code de pays de l'adresse de l'acheteur", "fr", None),
    ("pep_r16_brcl14_code_avec_espace.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "BT-40", "Code de pays de l'adresse du vendeur", "F R", None),
    ("pep_r16_brcl14_code_hors_liste.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "BT-40", "Code de pays de l'adresse du vendeur", "XX", None),
    ("pep_r16_brcl14_code_vide.xml", R008): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "", "Élément vide", None, None),
    ("pep_r16_brcl14_code_vide.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "BT-40", "Code de pays de l'adresse du vendeur", None, None),
    ("pep_r16_brcl14_espace_insecable.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "BT-40", "Code de pays de l'adresse du vendeur", "FR", None),
    ("pep_r16_brcl16_casse_differente.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", "zzz", None),
    ("pep_r16_brcl16_code_avec_espace.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", "3 0", None),
    ("pep_r16_brcl16_code_hors_liste.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", "99", None),
    ("pep_r16_brcl16_code_vide.xml", R008): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", None, None),
    ("pep_r16_brcl16_code_vide.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", None, None),
    ("pep_r16_brcl16_deux_moyens_un_seul_fautif.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans[2]/cbc:PaymentMeansCode", 71, "BT-81", "Code de moyen de paiement", "99", None),
    ("pep_r16_brcl16_espace_insecable.xml", CL16): (
        "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", 68, "BT-81", "Code de moyen de paiement", "1", None),
    ("pep_r16_brcl16_moyen_dans_une_remise.xml", CL16): (
        "/ubl:Invoice/cac:AllowanceCharge/cac:PaymentMeans/cbc:PaymentMeansCode",
        80, "", "Code de moyen de paiement", "99", None),
    ("pep_r16_brcl17_brcl18_code_hors_liste_partout.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", "X", None),
    ("pep_r16_brcl17_brcl18_code_hors_liste_partout.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", "X", None),
    ("pep_r16_brcl17_casse_differente.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", "s", None),
    ("pep_r16_brcl17_code_avec_espace.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", "A E", None),
    ("pep_r16_brcl17_code_hors_liste.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", "X", None),
    ("pep_r16_brcl17_code_vide.xml", R008): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", None, None),
    ("pep_r16_brcl17_code_vide.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", None, None),
    ("pep_r16_brcl17_espace_insecable.xml", CL17): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID",
        73, "BT-118", "Code de catégorie de TVA de la ventilation", "S", None),
    ("pep_r16_brcl17_remise_de_ligne.xml", CL17): (
        "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge/cac:TaxCategory/cbc:ID",
        97, "", "Code de catégorie de TVA de la remise", "X", None),
    ("pep_r16_brcl17_remise_document.xml", CL17): (
        "/ubl:Invoice/cac:AllowanceCharge/cac:TaxCategory/cbc:ID",
        73, "BT-95", "Code de catégorie de TVA de la remise", "X", None),
    ("pep_r16_brcl18_casse_differente.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", "s", None),
    ("pep_r16_brcl18_code_avec_espace.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", "A E", None),
    ("pep_r16_brcl18_code_hors_liste.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", "X", None),
    ("pep_r16_brcl18_code_vide.xml", R008): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", None, None),
    ("pep_r16_brcl18_code_vide.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", None, None),
    ("pep_r16_brcl18_deux_lignes_une_fautive.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine[2]/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        112, "BT-151", "Code de catégorie de TVA de l'article", "X", None),
    ("pep_r16_brcl18_espace_insecable.xml", CL18): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        94, "BT-151", "Code de catégorie de TVA de l'article", "S", None),
    ("pep_r16_brcl18_ligne_dans_extension.xml", CL18): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
        17, "BT-151", "Code de catégorie de TVA de l'article", "X", None),
    ("pep_r16_brcl22_code_avec_espace.xml", CL22): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode",
        75, "BT-121", "Code de motif d'exonération de TVA", "VATEX-EU 132", None),
    ("pep_r16_brcl22_code_dans_extension.xml", CL22): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:TaxExemptionReasonCode",
        10, "", "Code de motif d'exonération de TVA", "ZZ", None),
    ("pep_r16_brcl22_code_de_l_article.xml", CL22): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:TaxExemptionReasonCode",
        98, "", "Code de motif d'exonération de TVA", "VATEX-XX-1", None),
    ("pep_r16_brcl22_code_hors_liste.xml", CL22): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode",
        75, "BT-121", "Code de motif d'exonération de TVA", "VATEX-XX-1", None),
    ("pep_r16_brcl22_code_vide.xml", R008): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode",
        75, "BT-121", "Code de motif d'exonération de TVA", None, None),
    ("pep_r16_brcl22_code_vide.xml", CL22): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode",
        75, "BT-121", "Code de motif d'exonération de TVA", None, None),
    ("pep_r16_brcl22_espace_insecable.xml", CL22): (
        "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode",
        75, "BT-121", "Code de motif d'exonération de TVA", "vatex-eu-132", None),
    ("pep_r16_brcl23_casse_differente.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode",
        89, "BT-130", "Unité de mesure de la quantité facturée", "c62", None),
    ("pep_r16_brcl23_code_avec_espace.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode",
        89, "BT-130", "Unité de mesure de la quantité facturée", "C 62", None),
    ("pep_r16_brcl23_code_hors_liste.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode",
        89, "BT-130", "Unité de mesure de la quantité facturée", "ZZZZ", None),
    ("pep_r16_brcl23_espace_insecable.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode",
        89, "BT-130", "Unité de mesure de la quantité facturée", "C62", None),
    ("pep_r16_brcl23_ligne_d_avoir_dans_extension.xml", CL23): (
        "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cac:CreditNoteLine/cbc:CreditedQuantity/@unitCode",
        12, "", "Unité de mesure de la quantité créditée", "ZZZZ", None),
    ("pep_r16_brcl23_quantite_de_base.xml", R130): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Price/cbc:BaseQuantity/@unitCode",
        103, "BT-150", "Unité de mesure de la quantité de base du prix unitaire", "ZZZZ", "C62"),
    ("pep_r16_brcl23_quantite_de_base.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cac:Price/cbc:BaseQuantity/@unitCode",
        103, "BT-150", "Unité de mesure de la quantité de base du prix unitaire", "ZZZZ", None),
    ("pep_r16_brcl23_unite_vide.xml", CL23): (
        "/ubl:Invoice/cac:InvoiceLine/cbc:InvoicedQuantity/@unitCode",
        89, "BT-130", "Unité de mesure de la quantité facturée", None, None),
    ("pep_r16_lot5_code_de_motif_vide.xml", R008): (
        "/ubl:Invoice/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode",
        69, "BT-98/BT-105", "Code de motif d'une remise ou d'une charge", None, None),
    ("pep_r16_lot5_code_de_motif_vide.xml", CL002): (
        "/ubl:Invoice/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode",
        69, "BT-98", "Code de motif de la remise", None, None),
    ("pep_r16_r051_devise_montant_vide.xml", CL03): (
        "/ubl:Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount/@currencyID", 85, "BT-115", "Montant à payer", None, None),
    ("pep_r16_r002_pays_ecrit_en_minuscules.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        28, "BT-40", "Code de pays de l'adresse du vendeur", "de", None),
    ("pep_r16_p0112_type_384_parties_allemandes.xml", CL14): (
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        26, "BT-40", "Code de pays de l'adresse du vendeur", "de", None),
    ("pep_r16_p0112_type_326_espace_insecable.xml", CL01): (
        "/ubl:Invoice/cbc:InvoiceTypeCode", 11, "BT-3", "Code de type de la facture", "326", None),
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
    # R16-b, lot 3 — attendu actualisé (avant : 17 implémentations, 19 + 30 + 38 + 17 liaisons).
    # R16-b, lot 4 — attendu actualisé (avant : 26 implémentations, 19 + 30 + 38 + 26 liaisons).
    # R16-b, lot 5 — attendu actualisé (avant : 31 implémentations, 19 + 30 + 38 + 31 liaisons).
    assert peppol.IMPLEMENTATION_IDS == LOT_IMPLEMENTATION_IDS and len(LOT_IMPLEMENTATION_IDS) == 40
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
    # R18, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 liaisons, compteur global) : sept liaisons des règles de
    # la facture CII D16B s'ajoutent (autre ruleset, autre syntaxe ; aucune ne s'exécute sur une facture Peppol).
    # R18, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 7, compteur global) : seize liaisons de la facture CII.
    # R18, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 16, compteur global) : vingt-cinq liaisons de la facture CII.
    # R18, lot 4 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 25, compteur global) : trente-cinq liaisons de la facture CII.
    # R18, lot 5 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 35, compteur global) : quarante-cinq liaisons de la facture CII.
    # R18, lot 6 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 45, compteur global) : cinquante-cinq liaisons de la facture CII.
    # R18, lot 7 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 55, compteur global) : soixante-cinq liaisons de la facture CII.
    # R18, lot 8 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 65, compteur global) : soixante-quatorze liaisons de la facture CII.
    # R20, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74, compteur global) : dix liaisons des règles Peppol de
    # l'avoir s'ajoutent (autre ruleset, autre modèle ; aucune ne s'exécute sur une facture Peppol).
    # R20, lot 2 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 10) : dix-sept liaisons des règles Peppol de
    # l'avoir (toujours aucune exécutée sur une facture Peppol).
    # R20, lot 3 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 + 17) : vingt-sept liaisons des règles Peppol de
    # l'avoir (toujours aucune exécutée sur une facture Peppol).
    assert len(dispatcher.IMPLEMENTATION_BINDINGS) == 19 + 30 + 38 + 40 + 74 + 27   # lot 5 — avant : 19 + 30 + 38 + 31
    # R16-b, lot 5 — attendu actualisé (avant : « official_ids = facture EN 16931 ∪ avoir ; not official_ids & LOT_RULE_IDS ») :
    # aucune règle de la composition d'une facture Peppol ne porte deux fois le même identifiant officiel (facture
    # EN 16931 et règles Peppol : disjoints) ; BR-CL-16 et BR-CL-18, règles du noyau CEN, sont livrées aussi pour l'avoir —
    # autre ruleset, autres identifiants d'implémentation, autres fonctions, même liste.
    assert not set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values()) & set(LOT_RULE_IDS)
    assert set(cn_rules.RULE_ID_BY_IMPLEMENTATION.values()) & set(LOT_RULE_IDS) == {CL16, CL18}
    assert not set(cn_rules.RULE_ID_BY_IMPLEMENTATION) & set(LOT_IMPLEMENTATION_IDS)
    for rule_id in (CL16, CL18):
        assert CHECKS[rule_id] is not cn_rules.IMPLEMENTATIONS[
            list(cn_rules.RULE_ID_BY_IMPLEMENTATION.values()).index(rule_id)][3]
    # R18, lot 1 — attendu actualisé (avant : (cn_rules, inv_rules, peppol), liste globale des compositions à portée
    # publiée) : la composition de la facture CII D16B s'ajoute, à la suite ; les trois premières sont inchangées.
    from rules.common import en16931_cii_invoice as cii_rules
    # R20, lot 1 — attendu actualisé (avant : (cn_rules, inv_rules, peppol, cii_rules)) : la composition des règles Peppol
    # de l'avoir s'ajoute, à la suite ; les quatre premières sont inchangées.
    from rules.profiles import peppol_bis_creditnote as peppol_cn
    assert dispatcher._SCOPED_COMPOSITIONS == (cn_rules, inv_rules, peppol, cii_rules, peppol_cn)
    assert peppol.SOURCE_REF == "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH"


def test_ruleset_definition_is_partial_peppol_only_and_sourced():
    validate_ruleset_registry()
    definition = get_ruleset(RULESET)
    assert definition.enabled and definition.kind == "SPECIFIC"
    assert definition.implementation_ids == LOT_IMPLEMENTATION_IDS
    assert definition.compatible_profile_ids == (PROFILE_ID,)
    assert definition.required_parser_ids == ("ubl_invoice_en16931",)
    assert definition.required_model_types == ("UblInvoice",)
    # R16-b, lot 3 — attendu actualisé (avant : la seule source Peppol) : s'y ajoute la source CEN des quatre règles « UBL-… ».
    # R16-b, lot 4 — attendu actualisé (avant : « definition.code_list_refs == () ») : les quatre listes CEN exécutées par les
    # règles de listes de codes sont déclarées, dans l'ordre des règles.
    # R16-b, lot 5 — attendu actualisé (avant : les quatre premières listes seulement) : les neuf listes des règles du lot 5
    # suivent, dans l'ordre des règles.
    assert definition.code_list_refs == (
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161", "EN16931_1_3_16_BR_CL_06_UNCL2005",
        "EN16931_1_3_16_BR_CL_24_MIME",
        "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217", "EN16931_1_3_16_BR_CL_04_ISO4217",
        "EN16931_1_3_16_BR_CL_14_ISO3166", "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_17_UNCL5305",
        "EN16931_1_3_16_BR_CL_18_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
        "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21") == tuple(peppol.CODE_LISTS)
    assert definition.normative_source_refs == (
        peppol.SOURCE_REF, peppol.CEN_SOURCE_REF) == (
        "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH", "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED")
    # Le ruleset EN 16931 de la facture est celui de R16-a, sans changement : 38 implémentations.
    en = get_ruleset(EN_RULESET)
    assert en.implementation_ids == inv_rules.IMPLEMENTATION_IDS and len(en.implementation_ids) == 38
    assert PROFILE_ID in en.compatible_profile_ids and en.required_model_types == ("UblInvoice",)
    # R20, lot 1 — attendu actualisé (avant : « L'avoir Peppol reste hors périmètre », ruleset désactivé) : le ruleset
    # de l'avoir Peppol est activé à son tour, pour le seul profil de l'avoir Peppol et le modèle de l'avoir ; il ne
    # partage aucun identifiant d'implémentation avec celui de la facture.
    creditnote = get_ruleset("PEPPOL_BIS_CREDITNOTE")
    assert creditnote.enabled is True and creditnote.compatible_profile_ids == ("PEPPOL_BIS_UBL_CREDITNOTE",)
    assert creditnote.required_model_types == ("CreditNote",)
    assert not set(creditnote.implementation_ids) & set(definition.implementation_ids)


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
    assert len(spies.calls) == 38 + 40 == len(set(spies.calls))          # lot 5 — avant : 38 + 31 (lot 4 : 38 + 26)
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
    # Correctif « service historique et facture Peppol reconnue » (contrat R9) — attendu actualisé (avant : « Une
    # facture Peppol confiée au service historique AIFE garde sa sortie de la V3 : aucune règle », profil
    # « BASE ») : le service historique refuse la facture Peppol reconnue ; toujours aucune règle, d'aucun profil.
    legacy = validate_invoice(str(FIX / REFERENCE), output_dir=str(tmp_path / "legacy"))
    assert legacy["profil"] == "UNSUPPORTED" and legacy["ruleset_used"] == [] and "portee_validation" not in legacy
    assert [e["code"] for e in legacy["erreurs"]] == ["UNSUPPORTED_PROFILE"] and legacy["xsd_used"] is None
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
    assert scope["regles_appelees"] == 78                               # lot 5 — avant : 69 ; 38 + 40 : jamais 79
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
    # Correctif « valeur coupée par un commentaire » — attendu actualisé (avant : model.profile_id == P01, le
    # texte placé avant le commentaire) : le champ d'en-tête du modèle porte désormais la valeur entière de
    # l'élément, comme la donnée lue par R007. La reconnaissance (profiles/detector.py, non modifiée) lit
    # toujours le premier nœud texte : assertion ci-dessus inchangée.
    assert model.document_contexts[0].profile_ids == [P01 + "x"] and model.profile_id == P01 + "x"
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
        78, 60, 1, 1)                                                       # lot 5 — avant : (69, 53, 1, 1)
    assert R007 in result.trace.rule_scope.evaluated and result.trace.rule_scope.violated == (R007,)
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_process_identifier_followed_by_a_comment_only_is_accepted(tmp_path):
    name = "pep_r16_r007_commentaire_en_fin.xml"
    model = parse_ubl_invoice(str(FIX / name))
    assert model.document_contexts[0].profile_ids == [P01]              # le commentaire ne fait pas partie de la valeur
    assert CHECKS[R007](model) == [] and peppol.evaluation_scope(IMPLEMENTATION_OF[R007], model) == EVALUATED
    report = _run(name, tmp_path).report
    assert report["erreurs"] == [] and report["code_statut"] == 250
    assert report["portee_validation"]["regles_evaluees"] == 60            # lot 5 — avant : 53 (lot 4 : 52)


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
    # lot 3 — avant : (55, 44, 43), 12 règles non évaluées, « 43 règle(s) évaluée(s) » ; huit compléments
    # évalués s'ajoutent, R008 est sans contexte.
    # R16-b, lot 4 — attendu actualisé (avant : (64, 52, 51) et 13 règles non évaluées) : P0112 est évaluée, les quatre
    # règles de liste sont sans contexte.
    # R16-b, lot 5 — attendu actualisé (avant : (69, 53, 52) et 17 règles non évaluées) : sept règles du lot 5 sont évaluées,
    # BR-CL-16 et BR-CL-22 sont sans contexte.
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (78, 60, 59)
    assert scope["regles_non_evaluees"] == 19
    summary = result.trace.rule_scope
    assert R004 in summary.called and R004 not in summary.evaluated and R004 not in summary.violated
    assert summary.not_evaluable == ((R004, "TEXTE_FRAGMENTE"),)
    # R16-b, lot 4 — attendu actualisé (avant : « 51 règle(s) évaluée(s) »).
    # R16-b, lot 5 — attendu actualisé (avant : « 52 règle(s) évaluée(s) »).
    assert scope["mention"] == (
        "Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (59 règle(s) évaluée(s)). La "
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
    # R16-b, lot 3 — attendu actualisé (avant : 9 + 12) : trois de ces cas sans violation en portent une désormais (élément vide,
    # montants à trois décimales) ; douze fixtures du lot 3 sont des cas valides ou limites sans violation.
    # R16-b, lot 4 — attendu actualisé (avant : 9 + 12 - 3 + 12) : treize fixtures du lot 4 sont des cas valides ou limites sans
    # violation.
    # R16-b, lot 5 — attendu actualisé (avant : 9 + 12 - 3 + 12 + 13) : trois de ces cas sans violation en portent une désormais
    # (pays écrit « de », code de type suivi d'une espace insécable) ; dix-sept fixtures du lot 5 sont des cas valides ou
    # limites sans violation.
    assert sum(1 for rules in FIXTURE_VIOLATIONS.values() if not rules) == 9 + 12 - 3 + 12 + 13 - 3 + 17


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
    assert scope["regles_appelees"] == 78 and scope["violations"] == len(expected)      # lot 5 — avant : 69 (lot 4 : 64)
    assert scope["regles_en_violation"] == len(set(expected))
    assert scope["regles_evaluees"] + scope["regles_non_evaluees"] == 78                # lot 5 — avant : 69 (lot 4 : 64)
    assert _written(report) == {k: v for k, v in report.items() if k != "_filepath"}


def test_each_delivered_rule_is_violated_by_a_schema_valid_document(tmp_path):
    """Aucune des quarante règles n'est interceptée par le XSD : pour chacune,
    un document conforme au schéma OASIS UBL 2.1 Invoice la viole — ou, pour
    R004 (qui n'émet jamais de violation), la rend non évaluable.
    R16-b, lot 2 — attendu actualisé (avant : les neuf preuves du lot 1) : une
    preuve par règle du lot 2 s'ajoute.
    R16-b, lot 3 — attendu actualisé (avant : « dix-sept règles », seize
    preuves) : une preuve par complément syntaxique s'ajoute.
    R16-b, lot 4 — attendu actualisé (avant : « vingt-six règles », vingt-cinq
    preuves) : une preuve par règle de liste de codes s'ajoute.
    R16-b, lot 5 — attendu actualisé (avant : « trente et une règles », trente
    preuves) : une preuve par règle de liste de codes du noyau CEN s'ajoute."""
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
              R130: "pep_r16_r130_unite_differente.xml",
              # Lot 3
              F001: "pep_r16_f001_date_fuseau_z.xml", R008: "pep_r16_r008_note_vide.xml",
              R002: "pep_r16_r002_deux_notes.xml", R100: "pep_r16_r100_deux_references.xml",
              R101: "pep_r16_r101_reference_autre_type.xml", DT01: "pep_r16_dt01_trois_decimales.xml",
              SR12: "pep_r16_sr12_deux_identifiants_tva_vendeur.xml",
              SR18: "pep_r16_sr18_deux_identifiants_tva_acheteur.xml", SR48: "pep_r16_sr48_ligne_deux_categories.xml",
              # R16-b, lot 4 — attendu actualisé (avant : la table s'arrêtait à SR48) : cinq preuves s'ajoutent.
              CL002: "pep_r16_cl002_code_hors_liste.xml", CL003: "pep_r16_cl003_code_hors_liste.xml",
              CL006: "pep_r16_cl006_code_hors_liste.xml", P0112: "pep_r16_p0112_type_326_parties_francaises.xml",
              CL001: "pep_r16_cl001_type_hors_liste.xml",
              # R16-b, lot 5 — attendu actualisé (avant : la table s'arrêtait à CL001) : neuf preuves s'ajoutent.
              CL01: "pep_r16_brcl01_code_hors_liste.xml", CL03: "pep_r16_brcl03_total_de_comptabilisation.xml",
              CL04: "pep_r16_brcl04_extension_code_hors_liste.xml", CL14: "pep_r16_brcl14_code_hors_liste.xml",
              CL16: "pep_r16_brcl16_code_hors_liste.xml", CL17: "pep_r16_brcl17_remise_de_ligne.xml",
              CL18: "pep_r16_brcl18_ligne_dans_extension.xml", CL22: "pep_r16_brcl22_code_hors_liste.xml",
              CL23: "pep_r16_brcl23_code_hors_liste.xml"}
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
        # R16-b, lot 4 — attendu actualisé (avant : la liste s'arrêtait à la fixture multi-erreurs du lot 3) : celle du lot 4
        # s'y ajoute, au même titre.
        # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à la fixture multi-erreurs du lot 4) : celle du lot 5 s'y
        # ajoute, au même titre.
        if name in ("pep_r16_r051_devise_document_absente.xml", "pep_r16_multi_erreurs.xml",
                    "pep_r16_lot2_multi_erreurs.xml", "pep_r16_lot3_multi_erreurs.xml",
                    "pep_r16_lot4_multi_erreurs.xml", "pep_r16_lot5_multi_erreurs.xml"):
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
        # lot 3 — avant : « 44 règle(s) évaluée(s) », 55 appelées, 44 applicables, 44 évaluées, 11 non évaluées
        # (lot 2 — avant : 42, 48, 42, 42 et 6).
        # R16-b, lot 4 — attendu actualisé (avant : « 52 règle(s) évaluée(s) », 64 appelées, 52 applicables, 52 évaluées, 12 non
        # évaluées).
        # R16-b, lot 5 — attendu actualisé (avant : « 53 règle(s) évaluée(s) », 69 appelées, 53 applicables, 53 évaluées, 16 non
        # évaluées).
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (60 règle(s) "
                    "évaluée(s)). La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie."),
        "regles_appelees": 78, "regles_applicables": 60, "regles_evaluees": 60, "regles_non_evaluees": 18,
        "regles_en_violation": 0, "violations": 0,
        "detail_non_evaluees": [
            {"regle": rule_id, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": NO_CONTEXT}
            for rule_id in REFERENCE_NOT_EVALUATED],
    }
    scope = trace.rule_scope
    assert scope.called == tuple(inv_rules.RULE_ID_BY_IMPLEMENTATION.values()) + LOT_RULE_IDS
    # lot 2 — avant : les neuf premières ; R120 et R121 sont évaluées pour toute facture (une ligne au moins).
    # lot 3 — avant : la liste s'arrêtait à R121 (et le filtre ne retenait que les identifiants « PEPPOL-… ») :
    # huit compléments évalués s'ajoutent, dont les quatre règles « UBL-… » du noyau CEN ; R008 n'en est pas.
    # R16-b, lot 4 — attendu actualisé (avant : la liste s'arrêtait à SR48) : P0112 est évaluée (la facture porte un code de type).
    # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à P0112) : sept règles du lot 5 sont évaluées (type, montants,
    # devise, pays, catégories de TVA, unité de mesure) ; BR-CL-16 et BR-CL-22 n'en sont pas.
    assert [rule for rule in scope.evaluated if rule in LOT_RULE_IDS] == [
        R007, R004, R003, R010, R020, R051, R053, R054, R055, R120, R121,
        F001, R002, R100, R101, DT01, SR12, SR18, SR48, P0112, CL01, CL03, CL04, CL14, CL17, CL18, CL23]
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
    # lot 3 — avant : 55 règles appelées (lot 2 — avant : 48).
    # R16-b, lot 4 — attendu actualisé (avant : 64 règles appelées).
    # R16-b, lot 5 — attendu actualisé (avant : 69 règles appelées).
    assert report["portee_validation"]["regles_appelees"] == 78 and report["portee_validation"]["violations"] == 0


# exemple officiel -> (règles évaluées, règles non évaluées) : écrit à la main puis confronté au pipeline.
# R16-b, lot 2 — attendus actualisés. Avant (48 règles) : 48, 47, 45, 45, 39, 39, 39, 45 règles évaluées, et
# les mêmes listes sans les règles du lot 2. Désormais (55 règles) : R120 et R121 sont évaluées partout ; R040
# et R043 dès qu'une remise ou une charge atteint leur règle de contexte ; R130 pour le seul exemple qui porte
# une quantité de base de prix ; aucun exemple ne porte un pourcentage sans base ni une base sans pourcentage
# (R041 et R042 sans contexte).
# R16-b, lot 3 — attendus actualisés. Avant (55 règles) : 53, 51, 49, 49, 41, 41, 41, 49 règles évaluées, et les
# mêmes listes sans R008. Désormais (64 règles) : aucun exemple officiel ne porte d'élément vide — R008 est sans
# contexte partout ; les huit autres compléments sont évalués partout (chaque exemple porte des dates, des
# montants, des lignes ; les dénombrements se font sur la racine).
# R16-b, lot 4 — attendus actualisés. Avant (64 règles) : 61, 59, 57, 57, 49, 49, 49, 57 règles évaluées, et les mêmes
# listes sans les règles du lot 4. Désormais (69 règles) : P0112 est évaluée partout (chaque exemple porte un code de
# type) ; un seul exemple porte des codes de motif — une remise et une charge : CL002 et CL003 y sont évaluées ;
# aucun exemple ne porte de code de description de période ni de pièce jointe (CL006 et CL001 sans contexte
# partout).
_NO_ITEM = [R040, R041, R042, R043, R130]
_NO_CODE = [CL002, CL003, CL006, CL001]
_E_O_Z = (["BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09", "BR-32", "BR-33", "BR-37", "BR-38", R005] + _NO_ITEM + [R008]
          + _NO_CODE)
# R16-b, lot 5 — attendus actualisés. Avant (69 règles) : 64, 60, 58, 58, 50, 50, 50, 58 règles évaluées, et les mêmes
# listes sans BR-CL-22. Désormais (78 règles) : chaque exemple porte un code de type, des montants, une devise, des
# pays, un moyen de paiement, des catégories de TVA et des unités de mesure — huit règles du lot 5 sont évaluées
# partout ; un seul exemple porte un code de motif d'exonération (BR-CL-22 y est évaluée, sans contexte ailleurs).
_NO_EXEMPTION_CODE = [CL22]
REAL_SCOPE = {
    "valid/Allowance-example.xml": (72, [R041, R042, R008, CL006, CL001] + _NO_EXEMPTION_CODE),
    "valid/Vat-category-S.xml": (68, [R005, R041, R042, R130, R008] + _NO_CODE + _NO_EXEMPTION_CODE),
    "valid/base-example.xml": (66, ["BR-32", "BR-33", R005, R041, R042, R130, R008] + _NO_CODE + _NO_EXEMPTION_CODE),
    "valid/sales-order-example.xml": (
        66, ["BR-32", "BR-33", R005, R041, R042, R130, R008] + _NO_CODE + _NO_EXEMPTION_CODE),
    "valid/vat-category-E.xml": (59, _E_O_Z),
    "valid/vat-category-O.xml": (58, _E_O_Z + _NO_EXEMPTION_CODE),
    "valid/vat-category-Z.xml": (58, _E_O_Z + _NO_EXEMPTION_CODE),
    "edge/base-negative-inv-correction.xml": (
        66, ["BR-32", "BR-33", R005, R041, R042, R130, R008] + _NO_CODE + _NO_EXEMPTION_CODE),
}


def test_real_sample_table_is_the_tracked_list():
    assert tuple(sorted(REAL_SCOPE)) == tuple(sorted(REAL_INVOICES)) and len(REAL_INVOICES) == 8
    assert sorted(p.name for p in (REAL / "valid").iterdir()) == sorted(
        Path(name).name for name in REAL_INVOICES if name.startswith("valid/"))
    assert [p.name for p in (REAL / "edge").iterdir()] == ["base-negative-inv-correction.xml"]


@pytest.mark.parametrize("name", REAL_INVOICES)
def test_official_peppol_examples_pass_the_48_rules_without_any_violation(monkeypatch, tmp_path, name):
    """R16-b, lot 2 — attendu actualisé (nom conservé) : 55 règles appelées (avant : 48).
    R16-b, lot 3 — attendu actualisé : 64 règles appelées (avant : 55).
    R16-b, lot 4 — attendu actualisé : 69 règles appelées (avant : 64).
    R16-b, lot 5 — attendu actualisé : 78 règles appelées (avant : 69)."""
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(REAL / name), output_dir=str(tmp_path)).report
    assert report["profile_id"] == PROFILE_ID and report["xsd_status"] == "PASSED"
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT"
    assert (report["statut"], report["code_statut"]) == ("ACCEPTEE", 250) and report["ruleset_used"] == COMPOSITION
    evaluated, not_evaluated = REAL_SCOPE[name]
    scope = report["portee_validation"]
    # R16-b, lot 4 — attendu actualisé (avant : 64 règles appelées).
    # R16-b, lot 5 — attendu actualisé (avant : 69 règles appelées).
    assert scope["regles_appelees"] == 78 and scope["regles_evaluees"] == evaluated and scope["violations"] == 0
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
        R120: EVALUATED, R121: EVALUATED, R130: NOT_APPLICABLE,
        # Lot 3 (ajout) : aucun élément vide ; dates, notes, lignes, montants et parties présents.
        F001: EVALUATED, R008: NOT_APPLICABLE, R002: EVALUATED, R100: EVALUATED, R101: EVALUATED,
        DT01: EVALUATED, SR12: EVALUATED, SR18: EVALUATED, SR48: EVALUATED,
        # Lot 4 (ajout) : ni code de motif, ni code de description de période, ni pièce jointe ; un code de type.
        CL002: NOT_APPLICABLE, CL003: NOT_APPLICABLE, CL006: NOT_APPLICABLE, P0112: EVALUATED, CL001: NOT_APPLICABLE,
        # R16-b, lot 5 — attendu actualisé (avant : la table s'arrêtait à CL001) : un code de type, des montants, une devise,
        # des pays, des catégories de TVA et une unité de mesure ; ni moyen de paiement, ni code de motif d'exonération.
        CL01: EVALUATED, CL03: EVALUATED, CL04: EVALUATED, CL14: EVALUATED, CL16: NOT_APPLICABLE, CL17: EVALUATED,
        CL18: EVALUATED, CL22: NOT_APPLICABLE, CL23: EVALUATED}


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
    # Lot 3 (ajout). UBL-SR-12 et UBL-SR-18 ont pour contexte la racine, toujours présente : voir leur test.
    (F001, "date_occurrences", "DATE_OCCURRENCES_UNDETERMINED"),
    (R008, "empty_elements", "EMPTY_ELEMENTS_UNDETERMINED"),
    (R002, "document_contexts", "DOCUMENT_CONTEXTS_UNDETERMINED"),
    (R100, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (R101, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    (DT01, "amount_named_elements", "AMOUNT_NAMED_ELEMENTS_UNDETERMINED"),
    (SR48, "line_contexts", "LINE_CONTEXTS_UNDETERMINED"),
    # Lot 4 (ajout)
    (CL002, "allowance_charge_reason_codes", "ALLOWANCE_CHARGE_REASON_CODES_UNDETERMINED"),
    (CL003, "allowance_charge_reason_codes", "ALLOWANCE_CHARGE_REASON_CODES_UNDETERMINED"),
    (CL006, "period_description_codes", "PERIOD_DESCRIPTION_CODES_UNDETERMINED"),
    (P0112, "invoice_type_code_occurrences", "INVOICE_TYPE_CODE_OCCURRENCES_UNDETERMINED"),
    (CL001, "embedded_documents", "EMBEDDED_DOCUMENTS_UNDETERMINED"),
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
    # lot 3 — avant : (55, 45, 44) et 11 règles non évaluées (lot 2 — avant : (48, 43, 42) et 6).
    # R16-b, lot 4 — attendu actualisé (avant : (64, 53, 52) et 12 règles non évaluées).
    # R16-b, lot 5 — attendu actualisé (avant : (69, 54, 53) et 16 règles non évaluées).
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (78, 61, 60)
    assert scope["regles_non_evaluees"] == 18 and R005 not in result.trace.rule_scope.evaluated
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
        assert scope["regles_evaluees"] == len(summary.evaluated) == 78 - len(not_evaluated), name   # lot 5 — avant : 69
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
                    "allowance_charge_contexts", "line_contexts", "price_base_quantities",
                    # Lot 3 (ajout)
                    "date_occurrences", "empty_elements", "supplier_country_codes", "customer_country_codes",
                    "amount_named_elements", "root_supplier_tax_schemes", "root_customer_tax_schemes",
                    # Lot 4 (ajout)
                    "allowance_charge_reason_codes", "period_description_codes", "invoice_type_code_occurrences",
                    "embedded_documents",
                    # Lot 5 (ajout)
                    "document_currency_code_occurrences", "country_code_occurrences", "payment_means_code_occurrences",
                    "tax_category_id_occurrences", "classified_tax_category_id_occurrences",
                    "tax_exemption_reason_code_occurrences", "unit_code_occurrences")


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
# R16-b, lot 3 — attendu actualisé (avant : « 44 règle(s) évaluée(s) » ; lot 2 — avant : 42).
# R16-b, lot 4 — attendu actualisé (avant : « 52 règle(s) évaluée(s) »).
# R16-b, lot 5 — attendu actualisé (avant : « 53 règle(s) évaluée(s) »).
SUCCESS_MENTION = ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (60 règle(s) "
                   "évaluée(s)). La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
SCOPE_KEYS = ["couverture", "referentiel", "mention", "regles_appelees", "regles_applicables", "regles_evaluees",
              "regles_non_evaluees", "regles_en_violation", "violations", "detail_non_evaluees"]


def test_scope_table_names_the_peppol_referential_and_the_official_prefix():
    # R18, lot 1 — attendu actualisé (avant : les trois premières entrées seulement, table globale des profils à portée
    # partielle) : le profil de la facture CII D16B s'ajoute ; les entrées existantes sont inchangées.
    # R20, lot 1 — attendus actualisés (avant : quatre entrées dans la première table, la seule facture Peppol dans la
    # seconde) : l'avoir Peppol s'ajoute aux deux tables, avec le même référentiel et le même préfixe officiel ; les
    # entrées existantes sont inchangées.
    assert report_generator.PARTIAL_SCOPE_PROFILES == {
        "EN16931_CORE_UBL_CREDITNOTE": "EN 16931", "EN16931_CORE_UBL_INVOICE": "EN 16931",
        PROFILE_ID: "Peppol BIS Billing 3.0", "CII_D16B_INVOICE": "EN 16931 (CII D16B)",
        "PEPPOL_BIS_UBL_CREDITNOTE": "Peppol BIS Billing 3.0"}
    assert report_generator.SPECIFICATION_PREFIXES == {PROFILE_ID: P, "PEPPOL_BIS_UBL_CREDITNOTE": P}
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
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["violations"]) == (78, 60, 0)   # lot 5 — avant : (69, 53, 0)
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
        # lot 3 — avant : « sur les 44 règle(s) évaluée(s) ».
        # R16-b, lot 4 — attendu actualisé (avant : « sur les 52 règle(s) évaluée(s) »).
        # R16-b, lot 5 — attendu actualisé (avant : « sur les 53 règle(s) évaluée(s) »).
        "1 violation(s) détectée(s) sur les 60 règle(s) évaluée(s) du périmètre actuellement pris en charge. Ce "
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
    # R16-b, lot 3 — attendus actualisés (avant : 17 règles en tout, tranches « [10:] », 55 appels) : les règles
    # du lot 2 occupent les rangs 10 à 16 ; les neuf compléments du lot 3 les suivent.
    # R16-b, lot 4 — attendu actualisé (avant : 26 règles en tout, 64 appels).
    # R16-b, lot 5 — attendu actualisé (avant : 31 règles en tout, 69 appels).
    assert LOT2_RULE_IDS == (R040, R041, R042, R043, R120, R121, R130) and len(LOT_RULE_IDS) == 40
    assert peppol.IMPLEMENTATION_IDS[10:17] == tuple("PEPPOL-INV." + rule for rule in LOT2_RULE_IDS)
    assert [coverage for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[10:17]] == ["COV-PEP-19"] * 4 + ["COV-PEP-20"] * 3
    assert get_ruleset(RULESET).implementation_ids[10:17] == peppol.IMPLEMENTATION_IDS[10:17]
    assert len(LOT2_FIXTURES) == 37
    spies = RuleSpies(monkeypatch)
    report = _run("pep_r16_lot2_multi_erreurs.xml", tmp_path).report
    assert spies.peppol_calls() == list(LOT_IMPLEMENTATION_IDS) and len(spies.calls) == 78   # lot 5 — avant : 69
    # Les sept règles du lot sortent dans l'ordre de la composition, après les règles du lot 1.
    assert _rules(report) == list(LOT2_RULE_IDS)
    # R16-b, lot 3 — attendu actualisé (avant : la liste comptait aussi « R100 », « R101 », « R002 » et « R008 »,
    # alors non livrées) : ces quatre règles sont livrées au lot 3 ; les autres règles des mêmes contextes ne
    # le sont toujours pas.
    for outside in ("R044", "R046", "R061", "R110", "R111"):
        assert "PEPPOL-EN16931-" + outside not in peppol.RULE_ID_BY_IMPLEMENTATION.values()
    for delivered in (R100, R101, R002, R008):
        assert delivered in peppol.RULE_ID_BY_IMPLEMENTATION.values()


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
    # R16-b, lot 3 — attendu actualisé (avant : [R041, R042]) : les deux blocs de partie vides de cet élément
    # violent R008.
    assert _rules(report) == [R041, R042, R008, R008] and report["xsd_status"] == "PASSED"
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
    # lot 3 — avant : (55, 42, 13).
    # R16-b, lot 4 — attendu actualisé (avant : (64, 50, 14)) : P0112 évaluée, quatre règles de liste sans contexte.
    # R16-b, lot 5 — attendu actualisé (avant : (69, 51, 18)).
    # Correctif « valeur coupée par un commentaire » — attendu actualisé (avant : (78, 58, 20)) : les règles
    # EN 16931 lisent la valeur entière de l'indicateur (« false »), comme leurs assertions officielles
    # (« cbc:ChargeIndicator = false() »). BR-S-08, BR-CO-11, BR-CO-12, BR-32 et BR-33, auparavant non
    # évaluables (valeur illisible), sont évaluées ; BR-37 et BR-38 (charges de niveau document) restent non
    # évaluées, faute de charge dans le document (non applicables, et non plus « valeur illisible »). R043,
    # qui lit les nœuds texte un par un, reste non évaluable : assertions ci-dessus inchangées.
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (78, 63, 15)
    details = {d["regle"]: (d["statut"], d["motif"]) for d in scope["detail_non_evaluees"]}
    assert not {"BR-S-08", "BR-CO-11", "BR-CO-12", "BR-32", "BR-33"} & set(details)
    assert details["BR-37"] == details["BR-38"] == ("NON_APPLICABLE", "CONTEXTE_ABSENT")
    assert {"BR-S-08", "BR-CO-11", "BR-CO-12", "BR-32", "BR-33"} <= set(summary.evaluated)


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
    # lot 3 — avant : (55, 45, 44).
    # R16-b, lot 4 — attendu actualisé (avant : (64, 53, 52)).
    # R16-b, lot 5 — attendu actualisé (avant : (69, 54, 53)).
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (78, 61, 60)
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


# ====================================================================================================
# LOT 3 — compléments syntaxiques : PEPPOL-EN16931-F001, R008, R002, R100, R101 ; UBL-DT-01, UBL-SR-12,
# UBL-SR-18, UBL-SR-48 (noyau CEN que Peppol applique)
# ====================================================================================================
# Attendus écrits à la main d'après le texte des assertions — PEPPOL-EN16931-UBL.sch (lignes 240-241, 267, 357,
# 358, 850-851 ; variables des lignes 50 et 51) et EN16931-UBL-validation-preprocessed.sch, artefacts CEN
# 1.3.16 (lignes 369-370, 388, 1097, 1103, 1117 et 1122) —, puis confrontés au vrai pipeline.

# ligne du fichier CEN -> expression de cette ligne (contexte de règle ou test d'assertion), recopiée à la main
# depuis EN16931-UBL-validation-preprocessed.sch, artefacts CEN 1.3.16 (le fichier source n'est pas suivi par
# le dépôt : la concordance ligne à ligne est contrôlée hors dépôt).
CEN_EXPRESSIONS = {
    369: "//*[ends-with(name(), 'Amount') and not(ends-with(name(),'PriceAmount')) and "
         "not(ancestor::cac:Price/cac:AllowanceCharge)]",
    370: "string-length(substring-after(.,'.'))<=2",
    388: "/ubl:Invoice | /cn:CreditNote",
    1097: "(count(cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme[cac:TaxScheme/upper-case(cbc:ID)='VAT']"
          "/cbc:CompanyID) <= 1)",
    1103: "(count(cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme[cac:TaxScheme/upper-case(cbc:ID)='VAT']"
          "/cbc:CompanyID) <= 1)",
    1117: "cac:InvoiceLine | cac:CreditNoteLine",
    1122: "count(cac:Item/cac:ClassifiedTaxCategory) = 1",
}
CEN_RULE_LINES = {DT01: 370, SR12: 1097, SR18: 1103, SR48: 1122}

# Fixtures des lots 1 et 2 dont le rapport change au lot 3 : nom -> (règles violées avant, après). Leur contenu
# XML n'est pas modifié ; elles portaient déjà, volontairement, un élément vide ou un montant à trois décimales.
EXISTING_FIXTURES_CHANGED_BY_LOT3 = {
    "pep_r16_r003_reference_vide.xml": ([], [R008]),
    "pep_r16_r003_document_dans_extension.xml": ([R003, R053], [R003, R053, R008, R008]),
    "pep_r16_r010_adresse_vide.xml": ([], [R008]),
    "pep_r16_r010_acheteur_sans_partie.xml": (["BR-07", "BR-10"], ["BR-07", "BR-10", R008]),
    "pep_r16_r005_devises_vides.xml": (
        ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005],
        ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005, R008, R008]),
    "pep_r16_r040_document_dans_extension.xml": ([R041, R042], [R041, R042, R008, R008]),
    "pep_r16_r120_arrondi_demi_centime.xml": ([], [DT01, DT01]),
}


def _location_at(path, line=5, **kwargs):
    return XmlLocation(path=path, line=line, **kwargs)


def _lot3_line(references=(), categories=1, *, element="cac:InvoiceLine", path=INVOICE_LINE_PATH, identifier="1"):
    """Ligne construite à la main : `references` — une liste de codes de type par cac:DocumentReference ;
    `categories` — nombre de cac:Item/cac:ClassifiedTaxCategory."""
    line = _line_context(element=element, path=path, identifier=identifier)
    line.document_references = [
        UblLineDocumentReference(
            type_codes=list(codes), location=_location_at(f"{path}/cac:DocumentReference[{position}]", 90 + position))
        for position, codes in enumerate(references, 1)]
    line.classified_tax_category_locations = [
        _location_at(f"{path}/cac:Item/cac:ClassifiedTaxCategory[{position}]", 95 + position)
        for position in range(1, categories + 1)]
    line.item_locations = [_location_at(path + "/cac:Item", 94)]
    return line


def _schemes(*pairs):
    """Enregistrements fiscaux construits à la main : (identifiants, [identifiants de régime par cac:TaxScheme])."""
    return [UblPartyTaxSchemeValues(
        company_ids=_many(company_ids), tax_scheme_ids=[_many(ids) for ids in tax_schemes],
        location=_location_at(f"/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme[{position}]",
                              28 + position))
        for position, (company_ids, tax_schemes) in enumerate(pairs, 1)]


# ============================================================
# Composition du lot 3 : à la suite des lots 1 et 2 ; provenance
# ============================================================

def test_lot3_rules_follow_the_lot2_rules_in_the_declared_order(monkeypatch, tmp_path):
    # R16-b, lot 4 — attendus actualisés (avant : 26 règles en tout, tranches « [17:] », 38 + 26 appels, et le décompte des
    # compléments lisait « c.startswith("SYN-") » sur toutes les règles) : les règles du lot 3 occupent les rangs 17 à
    # 25 ; les cinq règles de listes de codes du lot 4 les suivent, sans identifiant de couverture (None).
    # R16-b, lot 5 — attendus actualisés (avant : 31 règles en tout, « [26:] == [None] * 5 », « 34 + len(LOT4_FIXTURES) »,
    # 38 + 31 appels) : les neuf règles du lot 5 suivent celles du lot 4, sans identifiant de couverture non plus.
    assert LOT3_RULE_IDS == (F001, R008, R002, R100, R101, DT01, SR12, SR18, SR48) and len(LOT_RULE_IDS) == 40
    assert peppol.IMPLEMENTATION_IDS[17:26] == (
        "PEPPOL-INV.PEPPOL-EN16931-F001", "PEPPOL-INV.PEPPOL-EN16931-R008", "PEPPOL-INV.PEPPOL-EN16931-R002",
        "PEPPOL-INV.PEPPOL-EN16931-R100", "PEPPOL-INV.PEPPOL-EN16931-R101", "PEPPOL-INV.UBL-DT-01",
        "PEPPOL-INV.UBL-SR-12", "PEPPOL-INV.UBL-SR-18", "PEPPOL-INV.UBL-SR-48")
    assert peppol.IMPLEMENTATION_IDS[:17] == tuple("PEPPOL-INV." + rule for rule in LOT1_RULE_IDS + LOT2_RULE_IDS)
    # Compléments syntaxiques : identifiants « SYN-… » du référentiel, comptés à part des couvertures métier.
    assert [coverage for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[17:26]] == [
        "SYN-PEP-01", "SYN-PEP-02", "SYN-PEP-03", "SYN-PEP-04", "SYN-PEP-05",
        "SYN-PEP-CORE-01", "SYN-PEP-CORE-02", "SYN-PEP-CORE-03", "SYN-PEP-CORE-04"]
    assert all(coverage.startswith("COV-PEP-") for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[:17])
    assert len([c for _i, _r, c, _f in peppol.IMPLEMENTATIONS if c is not None and c.startswith("SYN-")]) == 9   # plafond : 10
    assert [c for _i, _r, c, _f in peppol.IMPLEMENTATIONS[26:]] == [None] * 14      # listes de codes : comptées à part
    assert get_ruleset(RULESET).implementation_ids[17:] == peppol.IMPLEMENTATION_IDS[17:]
    # R16-b, lot 4 — attendu actualisé (avant : « len(LOT3_FIXTURES) + len(LOT2_FIXTURES) + 34 == len(R16_FIXTURES) ») : les
    # fixtures du lot 4 s'ajoutent au total.
    assert len(LOT3_FIXTURES) == 44 and (
        len(LOT3_FIXTURES) + len(LOT2_FIXTURES) + 34 + len(LOT4_FIXTURES) + len(LOT5_FIXTURES) == len(R16_FIXTURES))
    spies = RuleSpies(monkeypatch)
    report = _run("pep_r16_lot3_multi_erreurs.xml", tmp_path).report
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert len(spies.calls) == 38 + 40 == len(set(spies.calls))               # lot 5 — avant : 38 + 31
    # Les neuf règles du lot sortent dans l'ordre de la composition.
    assert _rules(report) == list(LOT3_RULE_IDS)
    # Les règles « UBL-… » ne sont liées qu'au ruleset Peppol : la composition EN 16931 de la facture garde ses
    # 38 règles, sans elles.
    assert not {DT01, SR12, SR18, SR48} & set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values())
    assert len(inv_rules.IMPLEMENTATION_IDS) == 38 and get_ruleset(EN_RULESET).implementation_ids == inv_rules.IMPLEMENTATION_IDS
    for rule_id in (DT01, SR12, SR18, SR48):
        assert "EN16931-INV." + rule_id not in dispatcher.IMPLEMENTATION_BINDINGS


def test_lot3_provenance_names_the_cen_source_for_the_four_core_rules():
    assert peppol.CEN_SOURCE_REF == cn_rules.SOURCE_REF == inv_rules.SOURCE_REF == "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED"
    assert peppol.SOURCE_REF == "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH"
    assert list(peppol.SOURCE_REF_BY_IMPLEMENTATION) == list(peppol.IMPLEMENTATION_IDS)
    # R16-b, lot 5 — attendu actualisé (avant : les quatre seules règles « UBL-… ») : les neuf règles « BR-CL-… » du lot 5
    # viennent, elles aussi, du fichier de validation CEN.
    assert {implementation_id: source for implementation_id, source in peppol.SOURCE_REF_BY_IMPLEMENTATION.items()
            if source == peppol.CEN_SOURCE_REF} == {
        "PEPPOL-INV.UBL-DT-01": peppol.CEN_SOURCE_REF, "PEPPOL-INV.UBL-SR-12": peppol.CEN_SOURCE_REF,
        "PEPPOL-INV.UBL-SR-18": peppol.CEN_SOURCE_REF, "PEPPOL-INV.UBL-SR-48": peppol.CEN_SOURCE_REF,
        **{"PEPPOL-INV." + rule_id: peppol.CEN_SOURCE_REF for rule_id in LOT5_RULE_IDS}}
    assert all(source == peppol.SOURCE_REF for implementation_id, source in peppol.SOURCE_REF_BY_IMPLEMENTATION.items()
               if "PEPPOL-EN16931-" in implementation_id)
    assert get_ruleset(RULESET).normative_source_refs == (peppol.SOURCE_REF, peppol.CEN_SOURCE_REF)


def test_cen_expressions_are_quoted_to_the_letter_in_the_module():
    """Les contextes et les tests des quatre règles du noyau CEN sont cités mot pour mot dans le module (aux
    espaces et aux retours à la ligne des commentaires près), avec leur numéro de ligne."""
    import re as _re
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    module = _re.sub(r"[\s#]", "", source)
    for number, expression in CEN_EXPRESSIONS.items():
        assert _re.sub(r"\s", "", expression) in module, number
        assert f"ligne {number}" in source or f"lignes {number}" in source or f"l.{number}" in source, number
    assert sorted(CEN_RULE_LINES) == [DT01, SR12, SR18, SR48] and set(CEN_RULE_LINES.values()) <= set(CEN_EXPRESSIONS)
    for rule_id in CEN_RULE_LINES:
        assert peppol.SOURCE_REF_BY_IMPLEMENTATION["PEPPOL-INV." + rule_id] == peppol.CEN_SOURCE_REF


# ============================================================
# Interception par le XSD : aucune des neuf règles ; valeurs que le schéma refuse
# ============================================================

DATE_LINE = "  <cbc:IssueDate>2026-03-15</cbc:IssueDate>\n"
PAYABLE_LINE = '    <cbc:PayableAmount currencyID="EUR">240.00</cbc:PayableAmount>\n'


@pytest.mark.parametrize("old, new", [
    # Dates : une date impossible, un autre format, une heure, une date vide ne passent pas le schéma (xs:date).
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "2026-02-30")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "2026-02-29")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "2026-13-01")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "0000-03-15")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "15/03/2026")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "20260315")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "2026-03-15T00:00:00")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "2026-03-15+15:00")),
    (DATE_LINE, DATE_LINE.replace("2026-03-15", "")),
    # Montants : vide ou en notation scientifique (xs:decimal).
    (PAYABLE_LINE, PAYABLE_LINE.replace("240.00", "")),
    (PAYABLE_LINE, PAYABLE_LINE.replace("240.00", "2.4E2")),
    # Quantité vide.
    ('<cbc:InvoicedQuantity unitCode="C62">2</cbc:InvoicedQuantity>', '<cbc:InvoicedQuantity unitCode="C62"/>'),
    # Deux codes de pays dans une adresse, deux identifiants de régime dans un cac:TaxScheme.
    ("          <cbc:IdentificationCode>FR</cbc:IdentificationCode>\n        </cac:Country>\n      </cac:PostalAddress>\n"
     "      <cac:PartyTaxScheme>\n        <cbc:CompanyID>FR12345678901",
     "          <cbc:IdentificationCode>FR</cbc:IdentificationCode>\n          <cbc:IdentificationCode>DE"
     "</cbc:IdentificationCode>\n        </cac:Country>\n      </cac:PostalAddress>\n"
     "      <cac:PartyTaxScheme>\n        <cbc:CompanyID>FR12345678901"),
    ("        <cbc:CompanyID>FR12345678901</cbc:CompanyID>\n        <cac:TaxScheme>\n          <cbc:ID>VAT</cbc:ID>\n",
     "        <cbc:CompanyID>FR12345678901</cbc:CompanyID>\n        <cac:TaxScheme>\n          <cbc:ID>VAT</cbc:ID>\n"
     "          <cbc:ID>VAT</cbc:ID>\n"),
])
def test_lot3_values_the_schema_refuses_never_reach_the_rules(monkeypatch, tmp_path, old, new):
    """Ce que le schéma arrête avant les règles : le document n'est pas lu, aucune règle n'est appelée. Ces cas
    ne sont pas des fixtures du lot (qui sont toutes conformes au schéma) ; ils bornent ce que les règles
    peuvent rencontrer."""
    path = _variant(tmp_path, REFERENCE, old, new)
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "FAILED" and report["ruleset_used"] == [] and spies.calls == []
    assert {e["code"] for e in report["erreurs"]} == {"IRR_SYNTAX"}
    assert not [e for e in report["erreurs"] if e["regle"] in LOT_RULE_IDS]


def test_each_lot3_rule_adds_a_check_the_schema_does_not_make(tmp_path):
    """Valeur ajoutée de chaque complément : le document de preuve passe le contrôle de structure (schéma OASIS
    UBL 2.1 Invoice) et n'est signalé que par la règle — aucune règle EN 16931 ni Peppol des lots 1 et 2 ne
    dit la même chose."""
    proofs = {
        F001: "pep_r16_f001_date_fuseau_z.xml", R008: "pep_r16_r008_note_vide.xml", R002: "pep_r16_r002_deux_notes.xml",
        R100: "pep_r16_r100_deux_references.xml", R101: "pep_r16_r101_reference_autre_type.xml",
        DT01: "pep_r16_dt01_trois_decimales.xml", SR12: "pep_r16_sr12_deux_identifiants_tva_vendeur.xml",
        SR18: "pep_r16_sr18_deux_identifiants_tva_acheteur.xml", SR48: "pep_r16_sr48_ligne_deux_categories.xml"}
    assert tuple(proofs) == LOT3_RULE_IDS
    for rule_id, name in proofs.items():
        report = _run(name, tmp_path / rule_id).report
        assert report["xsd_status"] == "PASSED" and report["xsd_used"] == "UBL-Invoice-2.1.xsd", name
        assert _rules(report) == [rule_id], name
    assert peppol.INTERCEPTED_UPSTREAM == ("PEPPOL-EN16931-R001",)        # aucune règle du lot n'est interceptée


# ============================================================
# Fixtures des lots 1 et 2 dont le rapport change (éléments vides, trois décimales)
# ============================================================

def test_existing_fixtures_changed_by_lot3_are_a_closed_list():
    # R16-b, lot 4 — attendu actualisé (avant : « set(R16_FIXTURES) - set(LOT3_FIXTURES) ») : les fixtures du lot 4, postérieures,
    # n'entrent pas dans ce relevé des lots 1 et 2.
    # R16-b, lot 5 — attendu actualisé (avant : « … - set(LOT4_FIXTURES) ») : de même pour les fixtures du lot 5.
    before_lot3 = set(R16_FIXTURES) - set(LOT3_FIXTURES) - set(LOT4_FIXTURES) - set(LOT5_FIXTURES)
    assert len(before_lot3) == 34 + 37
    lot3_rules = set(LOT3_RULE_IDS)
    changed = {name for name in before_lot3 if lot3_rules & set(FIXTURE_VIOLATIONS[name])}
    assert changed == set(EXISTING_FIXTURES_CHANGED_BY_LOT3) and len(changed) == 7
    for name, (before, after) in EXISTING_FIXTURES_CHANGED_BY_LOT3.items():
        # R16-b, lot 5 — attendu actualisé (avant : « FIXTURE_VIOLATIONS[name] == after ») : ce relevé est celui du lot 3 ; la
        # violation que le lot 5 ajoute à l'une de ces fixtures (devises vides : BR-CL-04) est relevée dans la section du lot 5.
        assert [rule for rule in FIXTURE_VIOLATIONS[name] if rule not in LOT5_RULE_IDS] == after, name
        # Rien d'autre ne change : les règles d'avant, dans le même ordre, puis R008 ou UBL-DT-01 seulement.
        assert [rule for rule in after if rule not in lot3_rules] == before, name
        assert after[:len(before)] == before and set(after[len(before):]) <= {R008, DT01}, name
    # Trois de ces fixtures étaient des cas limites sans violation : elles restent le cas limite de leur règle
    # (toujours satisfaite), et portent désormais la violation de la règle du lot 3.
    assert sorted(name for name, (before, _after) in EXISTING_FIXTURES_CHANGED_BY_LOT3.items() if not before) == [
        "pep_r16_r003_reference_vide.xml", "pep_r16_r010_adresse_vide.xml", "pep_r16_r120_arrondi_demi_centime.xml"]


@pytest.mark.parametrize("name, rule_id", [
    ("pep_r16_r003_reference_vide.xml", R003), ("pep_r16_r010_adresse_vide.xml", R010),
    ("pep_r16_r120_arrondi_demi_centime.xml", R120)])
def test_limit_cases_of_lots_1_and_2_still_satisfy_their_own_rule(tmp_path, name, rule_id):
    result = _run(name, tmp_path)
    assert rule_id in result.trace.rule_scope.evaluated and rule_id not in _rules(result.report)
    assert _rules(result.report) == EXISTING_FIXTURES_CHANGED_BY_LOT3[name][1]
    assert result.report["compliance_status"] == "NON_COMPLIANT" and result.report["code_statut"] == 251


# ============================================================
# F001 — string-length(text()) = 10 and (string(.) castable as xs:date)
# ============================================================

def _date(nodes, *, element="cbc:IssueDate", parent="ubl:Invoice", grandparent=None, raw=None, path=None, line=9):
    nodes = _many(nodes)
    return UblDateOccurrence(
        element=element, parent=parent, grandparent=grandparent, text_nodes=nodes,
        raw_text="".join(nodes) if raw is None else raw,
        location=_location_at(path or "/ubl:Invoice/" + element, line, document_level=parent == "ubl:Invoice"))


def _with_dates(*dates):
    model = _reference()
    model.date_occurrences = list(dates)
    return model


@pytest.mark.parametrize("text, violated", [
    ("2026-03-15", False), ("9999-12-31", False), ("2024-02-29", False),      # dix caractères, date du calendrier
    ("2026-03-15Z", True), ("2026-03-15+01:00", True),                        # fuseau horaire : plus de dix caractères
    (" 2026-03-15", True), ("2026-03-15\n", True), ("2026-03-15 ", True),   # les espaces comptent
    ("-2026-03-15", True), ("12026-03-15", True),                             # année négative, cinq chiffres
    ("2026-02-30", True), ("2023-02-29", True), ("2026-13-01", True),         # dix caractères, pas une date
    ("0000-03-15", True), ("2026-3-015", True), ("15/03/2026", True), ("20260315", True), ("2026-03-1", True),
    (None, True),                                                             # élément vide : string-length(()) = 0
])
def test_f001_requires_one_text_node_of_ten_characters_that_is_a_date(text, violated):
    model = _with_dates(_date(text))
    assert _scope_of(F001, model) == EVALUATED
    assert bool(CHECKS[F001](model)) is violated


@pytest.mark.parametrize("value, castable", [
    ("2026-03-15", True), (" 2026-03-15\n", True), ("2026-03-15Z", True), ("2026-03-15+14:00", True),
    ("2026-03-15-05:30", True), ("-2026-03-15", True), ("12026-03-15", True), ("2000-02-29", True),
    ("2026-03-15+14:01", False), ("2026-03-15+15:00", False), ("2026-03-15+01:60", False), ("02026-03-15", False),
    ("0000-03-15", False), ("1900-02-29", False), ("2026-02-29", False), ("2026-04-31", False), ("2026-13-01", False),
    ("2026-00-10", False), ("2026-03-00", False), ("2026-03-15T00:00:00", False), ("15/03/2026", False),
    ("2026-03-15 ", False), ("", False), (None, False),
])
def test_f001_castable_as_date(value, castable):
    assert peppol._castable_as_xs_date(value) is castable


def test_f001_both_members_are_required():
    # Dix caractères dans le nœud texte, mais une valeur entière qui n'est pas une date (cas d'école : le schéma
    # ne l'admet pas) : le second membre est faux.
    assert len(CHECKS[F001](_with_dates(_date(["2026-03-15"], raw="2026-03-15x")))) == 1
    # Valeur entière correcte, nœud texte de onze caractères : le premier membre est faux.
    assert len(CHECKS[F001](_with_dates(_date(["2026-03-15 "], raw="2026-03-15")))) == 1


def test_f001_is_not_evaluable_when_a_comment_splits_the_date():
    fragmented = _date(["2026-03", "-15"])
    model = _with_dates(fragmented)
    assert _scope_of(F001, model) == FRAGMENTED and CHECKS[F001](model) == []
    # Une règle non évaluée n'émet aucune violation, même pour une autre date qui serait en défaut.
    model = _with_dates(_date("2026-03-15Z"), fragmented)
    assert _scope_of(F001, model) == FRAGMENTED and CHECKS[F001](model) == []
    # Un commentaire placé avant ou après la valeur laisse un seul nœud texte.
    assert _scope_of(F001, _with_dates(_date(["2026-03-15"]))) == EVALUATED


def test_f001_not_evaluable_is_published_and_never_counted_as_evaluated(tmp_path):
    name = "pep_r16_f001_commentaire_dans_date.xml"
    model = parse_ubl_invoice(str(FIX / name))
    issue, due = model.date_occurrences
    assert (issue.text_nodes, issue.raw_text) == (["2026-03", "-15"], "2026-03-15")
    assert (due.text_nodes, due.raw_text) == (["2026-04-14"], "2026-04-14")
    result = _run(name, tmp_path)
    scope, summary = result.report["portee_validation"], result.trace.rule_scope
    assert result.report["erreurs"] == [] and result.report["code_statut"] == 250
    assert {"regle": F001, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE", "explication": FRAGMENTED_LABEL} in (
        scope["detail_non_evaluees"])
    assert summary.not_evaluable == ((F001, "TEXTE_FRAGMENTE"),)
    assert F001 in summary.called and F001 not in summary.evaluated and F001 not in summary.violated
    # R16-b, lot 4 — attendu actualisé (avant : (64, 52, 51) et 13 règles non évaluées).
    # R16-b, lot 5 — attendu actualisé (avant : (69, 53, 52) et 17 règles non évaluées).
    assert (scope["regles_appelees"], scope["regles_applicables"], scope["regles_evaluees"]) == (78, 60, 59)
    assert scope["regles_non_evaluees"] == 19
    # Commentaire placé après la date : un seul nœud texte de dix caractères, règle évaluée et satisfaite.
    after = _run("pep_r16_f001_commentaire_en_fin.xml", tmp_path / "fin")
    assert after.report["erreurs"] == [] and F001 in after.trace.rule_scope.evaluated
    (issue, _due) = parse_ubl_invoice(str(FIX / "pep_r16_f001_commentaire_en_fin.xml")).date_occurrences
    assert issue.text_nodes == ["2026-03-15"]


def test_f001_context_is_the_six_date_elements_wherever_they_are(tmp_path):
    model = parse_ubl_invoice(str(FIX / "pep_r16_f001_periodes_et_livraison.xml"))
    assert [(d.element, d.parent, d.grandparent, d.text_nodes, d.location.line) for d in model.date_occurrences] == [
        ("cbc:IssueDate", "ubl:Invoice", None, ["2026-03-15"], 9),
        ("cbc:DueDate", "ubl:Invoice", None, ["2026-04-14"], 10),
        ("cbc:TaxPointDate", "ubl:Invoice", None, ["2026-03-15Z"], 13),
        ("cbc:StartDate", "cac:InvoicePeriod", "ubl:Invoice", ["2026-03-01Z"], 17),
        ("cbc:EndDate", "cac:InvoicePeriod", "ubl:Invoice", ["2026-03-31"], 18),
        ("cbc:ActualDeliveryDate", "cac:Delivery", "ubl:Invoice", ["2026-03-10+02:00"], 73),
        ("cbc:StartDate", "cac:InvoicePeriod", "cac:InvoiceLine", ["2026-03-01"], 100),
        ("cbc:EndDate", "cac:InvoicePeriod", "cac:InvoiceLine", ["2026-03-31Z"], 101)]
    # Une date d'un autre nom n'est pas visée : cbc:PaymentDueDate, même écrite avec un fuseau horaire.
    path = _variant(tmp_path, REFERENCE, "  <cac:TaxTotal>\n    <cbc:TaxAmount",
                    "  <cac:PaymentMeans>\n    <cbc:PaymentMeansCode>1</cbc:PaymentMeansCode>\n"
                    "    <cbc:PaymentDueDate>2026-04-14Z</cbc:PaymentDueDate>\n  </cac:PaymentMeans>\n"
                    "  <cac:TaxTotal>\n    <cbc:TaxAmount")
    result = validate_document(str(path), output_dir=str(tmp_path / "out"))
    assert result.report["xsd_status"] == "PASSED" and F001 not in _rules(result.report)
    assert [d.element for d in parse_ubl_invoice(str(path)).date_occurrences] == ["cbc:IssueDate", "cbc:DueDate"]
    # Une date d'un document placé dans une extension est visée (contexte relatif).
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    assert [(d.location.path, d.grandparent) for d in nested.date_occurrences] == [
        (EXTENSION + "/ubl:Invoice/cbc:IssueDate", "ExtensionContent"),
        ("/ubl:Invoice/cbc:IssueDate", None), ("/ubl:Invoice/cbc:DueDate", None)]


# ============================================================
# R008 — //*[not(*) and not(normalize-space())] : false()
# ============================================================

def test_r008_context_is_every_element_without_child_element_and_without_content():
    def read(name):
        return [(e.element, e.parent, e.has_attributes, e.raw_text, e.location.line)
                for e in parse_ubl_invoice(str(FIX / name)).empty_elements]

    assert read(REFERENCE) == []
    assert read("pep_r16_r008_note_vide.xml") == [("cbc:Note", "ubl:Invoice", False, "", 12)]
    # Les attributs ne sont pas lus par le test : un élément vide qui en porte est visé.
    assert read("pep_r16_r008_element_vide_avec_attribut.xml") == [("cbc:Note", "ubl:Invoice", True, "", 12)]
    assert read("pep_r16_r010_adresse_vide.xml") == [("cbc:EndpointID", "cac:Party", True, "", 43)]
    # Espaces XML seulement (espaces et retours à la ligne) ; un commentaire seul : ni élément ni texte.
    assert read("pep_r16_r008_element_espaces.xml") == [("cbc:AccountingCost", "ubl:Invoice", False, "\n\n  ", 14)]
    assert read("pep_r16_r008_commentaire_seul.xml") == [("cbc:Note", "ubl:Invoice", False, "", 12)]
    # Une espace insécable n'est pas un espace XML : l'élément a un contenu.
    assert read("pep_r16_r008_espace_insecable.xml") == []
    # Agrégats sans enfant, élément d'un autre espace de noms dans une extension, éléments d'une ligne.
    assert read("pep_r16_r008_agregats_vides.xml") == [
        ("cbc:AdditionalStreetName", "cac:PostalAddress", False, "", 23),
        ("cac:Delivery", "ubl:Invoice", False, "", 68), ("cac:PaymentTerms", "ubl:Invoice", False, "", 69)]
    assert read("pep_r16_r008_element_dans_extension.xml") == [("Marqueur", "ExtensionContent", False, "", 10)]
    assert read("pep_r16_r008_elements_de_ligne_vides.xml") == [
        ("cbc:Note", "cac:InvoiceLine", False, "", 89), ("cbc:AccountingCost", "cac:InvoiceLine", False, "", 92),
        ("cbc:Description", "cac:Item", False, " ", 94)]
    # Un élément qui a des enfants éléments n'est jamais visé, même sans texte propre ; la racine non plus.
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    assert [(e.element, e.parent, e.grandparent, e.location.path) for e in nested.empty_elements] == [
        ("cac:AccountingSupplierParty", "ubl:Invoice", "ExtensionContent",
         EXTENSION + "/ubl:Invoice/cac:AccountingSupplierParty"),
        ("cac:AccountingCustomerParty", "ubl:Invoice", "ExtensionContent",
         EXTENSION + "/ubl:Invoice/cac:AccountingCustomerParty")]


def test_r008_fails_once_for_each_element_of_its_context():
    model = _reference()
    model.empty_elements = [
        UblEmptyElement(element="cbc:StreetName", local_name="StreetName", parent="cac:PostalAddress",
                        parent_local_name="PostalAddress", grandparent="cac:Party",
                        location=_location_at("/ubl:Invoice/cac:Delivery/cac:DeliveryLocation/cac:Address/cbc:StreetName", 70)),
        UblEmptyElement(element="cbc:BuyerReference", local_name="BuyerReference", parent="ubl:Invoice",
                        parent_local_name="Invoice", has_attributes=True, raw_text=" \n",
                        location=_location_at("/ubl:Invoice/cbc:BuyerReference", 14, document_level=True)),
    ]
    assert _scope_of(R008, model) == EVALUATED
    first, second = CHECKS[R008](model)
    assert (first.rule_id, first.code, first.xml_tag, first.line, first.bt, first.field_name) == (
        R008, "REJ_SEMAN", "/ubl:Invoice/cac:Delivery/cac:DeliveryLocation/cac:Address/cbc:StreetName", 70, "",
        "Élément vide")
    assert (second.xml_tag, second.line, second.bt, second.field_name) == (
        "/ubl:Invoice/cbc:BuyerReference", 14, "BT-10", "Référence de l'acheteur")
    assert (first.received_value, first.expected_value) == (None, None)
    # Sans élément vide : règle sans contexte, jamais comptée comme satisfaite.
    model.empty_elements = []
    assert _scope_of(R008, model) == NOT_APPLICABLE and CHECKS[R008](model) == []


def test_r008_reports_every_empty_element_of_the_document_in_document_order(tmp_path):
    report = _run("pep_r16_r008_agregats_vides.xml", tmp_path).report
    assert [(e["regle"], e["ligne"], e["balise_xml"]) for e in report["erreurs"]] == [
        (R008, 23, "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cbc:AdditionalStreetName"),
        (R008, 68, "/ubl:Invoice/cac:Delivery"), (R008, 69, "/ubl:Invoice/cac:PaymentTerms")]
    scope = report["portee_validation"]
    # Avec un élément vide, R008 a un contexte : 54 règles évaluées (53 pour la facture de référence).
    # R16-b, lot 4 — attendu actualisé (avant : (64, 53, 11), « 53 règles évaluées (52 pour la facture de référence) »).
    # R16-b, lot 5 — attendu actualisé (avant : (69, 54, 15)).
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (78, 61, 17)
    assert (scope["regles_en_violation"], scope["violations"]) == (1, 3)
    assert R008 not in [d["regle"] for d in scope["detail_non_evaluees"]]


# ============================================================
# R002 — count(cbc:Note) <= 1 or ($supplierCountryIsDE and $customerCountryIsDE)
# ============================================================

def _notes_context(count, *, root=True, path="/ubl:Invoice"):
    return UblDocumentContext(
        is_root=root, buyer_references=["REF"], document_currency_codes=["EUR"],
        location=_location_at(path, 3),
        note_locations=[_location_at(f"{path}/cbc:Note[{position}]", 11 + position, document_level=root)
                        for position in range(1, count + 1)])


def _r002_model(contexts, supplier=("FR",), customer=("FR",)):
    model = _with_contexts(*contexts)
    model.supplier_country_codes, model.customer_country_codes = list(supplier), list(customer)
    return model


@pytest.mark.parametrize("count, supplier, customer, violated", [
    (0, ("FR",), ("FR",), False), (1, ("FR",), ("FR",), False),             # au plus une note
    (2, ("FR",), ("FR",), True), (3, ("FR",), ("DE",), True), (2, ("DE",), ("FR",), True),
    (2, ("DE",), ("DE",), False), (5, ("DE",), ("DE",), False),             # vendeur ET acheteur allemands
    (2, ("de",), (" DE\n",), False), (2, ("De ",), ("dE",), False),         # espaces XML normalisés, casse indifférente
    (2, ("D E",), ("DE",), True), (2, ("DEU",), ("DE",), True), (2, ("DE ",), ("DE",), True),
    (2, (), ("DE",), True), (2, ("DE",), (), True), (2, (), (), True),      # sans code de pays : '' n'est pas « DE »
])
def test_r002_allows_one_note_unless_both_parties_are_german(count, supplier, customer, violated):
    model = _r002_model([_notes_context(count)], supplier, customer)
    assert _scope_of(R002, model) == EVALUATED
    errors = CHECKS[R002](model)
    assert bool(errors) is violated
    if violated:
        (error,) = errors
        assert (error.xml_tag, error.line, error.bt, error.field_name, error.received_value, error.expected_value) == (
            "/ubl:Invoice/cbc:Note[2]", 13, "BT-22", "Note de la facture", str(count), "1")


def test_r002_each_document_element_is_a_context_and_the_countries_are_those_of_the_root(tmp_path):
    nested = EXTENSION + "/ubl:Invoice"
    model = _r002_model([_notes_context(1), _notes_context(2, root=False, path=nested)])
    (error,) = CHECKS[R002](model)
    assert error.xml_tag == nested + "/cbc:Note[2]"
    # Les pays sont lus à la racine du fichier (« /*/… ») : parties allemandes de la racine, exception pour tous.
    assert CHECKS[R002](_r002_model([_notes_context(2), _notes_context(3, root=False, path=nested)], ("DE",), ("DE",))) == []
    # Par le vrai pipeline : deux notes dans un document placé dans une extension (les parties de ce document
    # sont vides — ce sont celles de la racine, françaises, qui comptent).
    path = _variant(
        tmp_path, "pep_r16_r003_document_dans_extension.xml",
        "          <cbc:IssueDate>2026-03-15</cbc:IssueDate>\n          <cac:AccountingSupplierParty/>",
        "          <cbc:IssueDate>2026-03-15</cbc:IssueDate>\n          <cbc:Note>A</cbc:Note>\n"
        "          <cbc:Note>B</cbc:Note>\n          <cac:AccountingSupplierParty/>")
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == [R003, R053, R008, R008, R002]
    entry = report["erreurs"][-1]
    assert (entry["balise_xml"], entry["ligne"], entry["valeur_recue"]) == (nested + "/cbc:Note[2]", 14, "2")
    parsed = parse_ubl_invoice(str(path))
    assert (parsed.supplier_country_codes, parsed.customer_country_codes) == (["FR"], ["FR"])
    assert [len(context.note_locations) for context in parsed.document_contexts] == [1, 2]


def test_r002_ignores_the_countries_of_a_document_placed_in_an_extension(tmp_path):
    """Variables « /*/… » : les pays sont ceux des parties de la RACINE. Un document placé dans une extension,
    dont le vendeur et l'acheteur sont allemands, ne donne pas l'exception aux deux notes de la facture."""
    source = (FIX / "pep_r16_r003_document_dans_extension.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    parties = "          <cac:AccountingSupplierParty/>\n          <cac:AccountingCustomerParty/>\n"
    note = "  <cbc:Note>Facture de demonstration (donnees fictives)</cbc:Note>\n"
    assert source.count(parties) == 1 == source.count(note)

    def german(party):
        return (f"          <cac:{party}>\n            <cac:Party>\n              <cac:PostalAddress>\n"
                "                <cac:Country>\n                  <cbc:IdentificationCode>DE</cbc:IdentificationCode>\n"
                f"                </cac:Country>\n              </cac:PostalAddress>\n            </cac:Party>\n"
                f"          </cac:{party}>\n")

    path = tmp_path / "parties_allemandes_dans_extension.xml"
    path.write_bytes(source.replace(parties, german("AccountingSupplierParty") + german("AccountingCustomerParty"))
                     .replace(note, "  <cbc:Note>A</cbc:Note>\n  <cbc:Note>B</cbc:Note>\n").encode("utf-8"))
    parsed = parse_ubl_invoice(str(path))
    assert (parsed.supplier_country_codes, parsed.customer_country_codes) == (["FR"], ["FR"])
    assert [len(context.note_locations) for context in parsed.document_contexts] == [2, 0]
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    # Les parties du document placé dans l'extension n'ont pas d'adresse électronique (R010, R020) ; ses blocs
    # de partie ne sont plus vides (aucune violation de R008).
    assert report["xsd_status"] == "PASSED" and _rules(report) == [R003, R010, R020, R053, R002]
    entry = report["erreurs"][-1]
    assert (entry["balise_xml"], entry["valeur_recue"]) == ("/ubl:Invoice/cbc:Note[2]", "2")
    assert "(pays du vendeur : FR, pays de l'acheteur : FR)" in entry["message"]


def test_r002_reads_the_whole_value_of_the_country_codes_of_the_root():
    german = parse_ubl_invoice(str(FIX / "pep_r16_r002_vendeur_seul_allemand.xml"))
    assert (german.supplier_country_codes, german.customer_country_codes) == (["DE"], ["FR"])
    spaced = parse_ubl_invoice(str(FIX / "pep_r16_r002_pays_ecrit_en_minuscules.xml"))
    assert (spaced.supplier_country_codes, spaced.customer_country_codes) == (["de"], [" DE "])
    assert [location.line for location in spaced.document_contexts[0].note_locations] == [12, 13, 14]
    # Les notes d'une ligne ne sont pas des notes du document.
    lines = parse_ubl_invoice(str(FIX / "pep_r16_r002_aucune_note.xml"))
    assert lines.document_contexts[0].note_locations == []


def test_r002_not_evaluable_states():
    # Plusieurs codes de pays (refusé par le schéma) : normalize-space reçoit plusieurs éléments — erreur de type
    # dès qu'un élément de document porte plusieurs notes.
    for supplier, customer in ((("DE", "DE"), ("DE",)), (("FR",), ("DE", "FR"))):
        model = _r002_model([_notes_context(2)], supplier, customer)
        assert _scope_of(R002, model) == MULTIPLE_VALUES and CHECKS[R002](model) == []
    # Sans note en surnombre, les variables ne sont pas consultées : la règle est évaluée et satisfaite.
    model = _r002_model([_notes_context(1)], ("DE", "DE"), ("DE",))
    assert _scope_of(R002, model) == EVALUATED and CHECKS[R002](model) == []
    # Listes de codes non remplies par le parser : défaillance technique.
    for attribute, code in (("supplier_country_codes", "SUPPLIER_COUNTRY_CODES_UNDETERMINED"),
                            ("customer_country_codes", "CUSTOMER_COUNTRY_CODES_UNDETERMINED")):
        model = _r002_model([_notes_context(2)])
        setattr(model, attribute, None)
        for call in (lambda: CHECKS[R002](model), lambda: _scope_of(R002, model)):
            with pytest.raises(ValueError) as error:
                call()
            assert str(error.value) == code


# ============================================================
# R100 / R101 — références de document d'une ligne
# ============================================================

@pytest.mark.parametrize("references, r100, r101", [
    ([], False, False),                                  # sans référence : les deux assertions sont satisfaites
    ([["130"]], False, False),
    ([["50"]], False, True), ([[]], False, True),        # autre type ; référence sans code de type
    ([[" 130"]], False, True), ([["130 "]], False, True), ([["0130"]], False, True),   # comparaison de chaînes, au caractère près
    ([["130"], ["50"]], True, False),                    # comparaison générale : une référence de type 130 suffit à R101
    ([[], ["130"]], True, False),
    ([["50"], ["916"]], True, True), ([[], []], True, True),
    ([["50", "130"]], False, False),                     # deux codes dans une référence (refusé par le schéma) : l'un suffit
    ([["130"], ["130"], ["130"]], True, False),
])
def test_r100_and_r101_on_the_document_references_of_a_line(references, r100, r101):
    model = _with_lines(_lot3_line(references))
    assert _scope_of(R100, model) == EVALUATED == _scope_of(R101, model)
    assert bool(CHECKS[R100](model)) is r100 and bool(CHECKS[R101](model)) is r101
    if r100:
        (error,) = CHECKS[R100](model)
        assert (error.xml_tag, error.line, error.received_value, error.expected_value) == (
            INVOICE_LINE_PATH + "/cac:DocumentReference[2]", 92, str(len(references)), "1")


def test_r100_and_r101_each_line_of_the_file_is_a_context():
    nested = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
    credit = EXTENSION + "/cac:CreditNoteLine"
    model = _with_lines(
        _lot3_line([["130"]]), _lot3_line([["50"], ["50"]], path=nested, identifier="N1"),
        _lot3_line([[]], element="cac:CreditNoteLine", path=credit, identifier="C1"))
    assert [e.xml_tag for e in CHECKS[R100](model)] == [nested + "/cac:DocumentReference[2]"]
    assert [(e.xml_tag, e.received_value) for e in CHECKS[R101](model)] == [
        (nested + "/cac:DocumentReference[1]/cbc:DocumentTypeCode", "50"),
        (credit + "/cac:DocumentReference[1]/cbc:DocumentTypeCode", None)]
    # Lecture réelle : chaque cac:DocumentReference enfant direct de la ligne, avec la valeur entière de son code.
    parsed = parse_ubl_invoice(str(FIX / "pep_r16_r101_deux_references_autres_types.xml"))
    assert [(r.type_codes, r.location.path, r.location.line) for r in parsed.line_contexts[0].document_references] == [
        (["50"], INVOICE_LINE_PATH + "/cac:DocumentReference[1]", 91),
        (["916"], INVOICE_LINE_PATH + "/cac:DocumentReference[2]", 95)]
    spaced = parse_ubl_invoice(str(FIX / "pep_r16_r101_type_avec_espace.xml"))
    assert [r.type_codes for r in spaced.line_contexts[0].document_references] == [[" 130"]]
    assert _reference().line_contexts[0].document_references == []


# ============================================================
# UBL-DT-01 — string-length(substring-after(.,'.'))<=2
# ============================================================

def _named_amount(text, *, element="cbc:PayableAmount", parent="cac:LegalMonetaryTotal", currency="EUR"):
    return UblAmountOccurrence(element=element, parent=parent, raw_text=text, currency_id=currency,
                               location=_location_at(f"/ubl:Invoice/{parent}/{element}", 85))


@pytest.mark.parametrize("text, violated", [
    ("240.00", False), ("240", False), ("240.", False), ("240.0", False), (".5", False), ("-0.05", False), ("", False),
    (" 240.00", False), ("\n    240.00", False),                    # des espaces AVANT la valeur ne comptent pas
    ("240.000", True), ("0.125", True), ("-0.005", True), ("240.0000000", True),
    ("240.00 ", True), ("240.00\n  ", True), ("240.00 ", True),   # ce qui suit le point compte, espaces compris
    ("1.2.3", True),                                                # après le PREMIER point : « 2.3 »
])
def test_ubl_dt_01_counts_the_characters_after_the_first_point_as_written(text, violated):
    model = _reference()
    model.amount_named_elements = [_named_amount(text)]
    assert _scope_of(DT01, model) == EVALUATED
    assert bool(CHECKS[DT01](model)) is violated


def test_ubl_dt_01_context_is_every_element_named_amount_except_prices_and_price_allowances(tmp_path):
    def names(model):
        return [(a.element, a.parent, a.raw_text) for a in model.amount_named_elements]

    # Facture de référence : huit montants ; le prix unitaire (cbc:PriceAmount) n'en est pas.
    assert names(_reference()) == [
        ("cbc:TaxAmount", "cac:TaxTotal", "40.00"), ("cbc:TaxableAmount", "cac:TaxSubtotal", "200.00"),
        ("cbc:TaxAmount", "cac:TaxSubtotal", "40.00"), ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal", "200.00"),
        ("cbc:TaxExclusiveAmount", "cac:LegalMonetaryTotal", "200.00"),
        ("cbc:TaxInclusiveAmount", "cac:LegalMonetaryTotal", "240.00"),
        ("cbc:PayableAmount", "cac:LegalMonetaryTotal", "240.00"), ("cbc:LineExtensionAmount", "cac:InvoiceLine", "200.00")]
    # Remise sur le prix : ni son montant ni son montant de base ne sont visés (un cac:Price ancêtre porte un
    # cac:AllowanceCharge) ; le prix unitaire non plus. Le document passe sans violation.
    price = parse_ubl_invoice(str(FIX / "pep_r16_dt01_prix_et_remise_de_prix_non_vises.xml"))
    assert names(price) == names(_reference())
    assert [(a.element, a.parent, a.raw_text) for a in price.amount_occurrences if a.parent in (
        "cac:Price", "cac:AllowanceCharge")] == [
        ("cbc:PriceAmount", "cac:Price", "100.0000"), ("cbc:Amount", "cac:AllowanceCharge", "0.125"),
        ("cbc:BaseAmount", "cac:AllowanceCharge", "100.125")]
    # Tout nom terminé par « Amount » est visé, pas seulement les treize montants de la règle des devises.
    other = parse_ubl_invoice(str(FIX / "pep_r16_dt01_montant_hors_liste.xml"))
    assert ("cbc:PerUnitAmount", "cac:TaxSubtotal", "0.125") in names(other)
    assert "cbc:PerUnitAmount" not in [a.element for a in other.amount_occurrences]
    # Tout espace de noms : un élément d'une extension dont le nom se termine par « Amount » est visé, sauf si
    # son nom se termine par « PriceAmount ».
    path = _extension_document(tmp_path, [
        '<x:Bloc xmlns:x="urn:exemple:extension:1.0">',
        "  <x:TotalAmount>1.234</x:TotalAmount>",
        "  <x:UnitPriceAmount>1.2345</x:UnitPriceAmount>",
        "  <x:AmountDue>1.2345</x:AmountDue>",
        "</x:Bloc>"])
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == [DT01]
    (entry,) = report["erreurs"]
    assert (entry["balise_xml"], entry["ligne"], entry["valeur_recue"], entry["champ_bt"], entry["nom_champ"]) == (
        EXTENSION + "/Bloc/TotalAmount", 11, "1.234", "", "Montant")
    assert names(parse_ubl_invoice(str(path)))[0] == ("TotalAmount", "Bloc", "1.234")


def test_ubl_dt_01_reads_the_whole_value_of_the_element(tmp_path):
    # Un commentaire placé dans le montant ne fait pas partie de sa valeur : « 240.0 » + « 00 » = « 240.000 ».
    model = parse_ubl_invoice(str(FIX / "pep_r16_dt01_commentaire_dans_montant.xml"))
    assert "240.000" in [a.raw_text for a in model.amount_named_elements]
    assert _scope_of(DT01, model) == EVALUATED and len(CHECKS[DT01](model)) == 1
    # Trois décimales sur les remises de ligne d'une fixture du lot 2 : deux violations, une par montant.
    report = _run("pep_r16_r120_arrondi_demi_centime.xml", tmp_path).report
    assert [(e["regle"], e["ligne"], e["valeur_recue"], e["champ_bt"]) for e in report["erreurs"]] == [
        (DT01, 94, "10.002", "BT-136/BT-141"), (DT01, 99, "10.003", "BT-136/BT-141")]


# ============================================================
# UBL-SR-12 / UBL-SR-18 — au plus un identifiant de TVA par partie (racine du fichier)
# ============================================================

@pytest.mark.parametrize("schemes, violated", [
    ([], False),                                                     # aucun enregistrement fiscal
    ([("FR1", [["VAT"]])], False),
    ([("FR1", [["VAT"]]), ("FR2", [["VAT"]])], True),
    ([("FR1", [["VAT"]]), ("FR2", [["vat"]])], True), ([("FR1", [["Vat"]]), ("FR2", [["vAT"]])], True),   # upper-case
    ([("FR1", [["VAT"]]), ("FR2", [[" VAT"]])], False), ([("FR1", [["VAT"]]), ("FR2", [["VAT\n"]])], False),   # sans normalisation
    ([("FR1", [["VAT"]]), ("123", [["FC"]])], False),                # un seul régime VAT
    ([("FR1", [["VAT"]]), (None, [["VAT"]])], False),                # second enregistrement sans cbc:CompanyID
    ([("FR1", [["VAT"]]), ("", [["VAT"]])], True),                   # un cbc:CompanyID vide existe et compte
    ([(["FR1", "FR2"], [["VAT"]])], True),                           # deux cbc:CompanyID dans un enregistrement
    ([("FR1", [[]]), ("FR2", [[]])], False),                         # cac:TaxScheme sans cbc:ID : '' n'est pas « VAT »
    ([("FR1", []), ("FR2", [])], False),                             # sans cac:TaxScheme
    ([("FR1", [["FC"], ["VAT"]]), ("FR2", [["VAT"]])], True),        # comparaison générale : un cac:TaxScheme suffit
])
def test_ubl_sr_12_and_18_count_the_vat_identifiers_of_the_party(schemes, violated):
    for rule_id, attribute, bt, field_name in (
            (SR12, "root_supplier_tax_schemes", "BT-31", "Identifiant de TVA du vendeur"),
            (SR18, "root_customer_tax_schemes", "BT-48", "Identifiant de TVA de l'acheteur")):
        model = _reference()
        setattr(model, attribute, _schemes(*schemes))
        assert _scope_of(rule_id, model) == EVALUATED
        errors = CHECKS[rule_id](model)
        assert bool(errors) is violated, rule_id
        if violated:
            (error,) = errors                                            # une violation par partie, jamais par identifiant
            assert (error.bt, error.field_name, error.expected_value) == (bt, field_name, "1")
            assert error.xml_tag.endswith("/cbc:CompanyID")
    # Chaque règle ne lit que sa partie.
    model = _reference()
    model.root_supplier_tax_schemes = _schemes(("FR1", [["VAT"]]), ("FR2", [["VAT"]]))
    assert len(CHECKS[SR12](model)) == 1 and CHECKS[SR18](model) == []


def test_ubl_sr_12_and_18_not_evaluable_and_undetermined_states():
    for rule_id, attribute, code in ((SR12, "root_supplier_tax_schemes", "ROOT_SUPPLIER_TAX_SCHEMES_UNDETERMINED"),
                                     (SR18, "root_customer_tax_schemes", "ROOT_CUSTOMER_TAX_SCHEMES_UNDETERMINED")):
        # Plusieurs cbc:ID dans un cac:TaxScheme (refusé par le schéma) : upper-case reçoit plusieurs éléments.
        model = _reference()
        setattr(model, attribute, _schemes(("FR1", [["VAT", "VAT"]]), ("FR2", [["VAT"]])))
        assert _scope_of(rule_id, model) == MULTIPLE_VALUES and CHECKS[rule_id](model) == []
        # Le contexte est la racine, toujours présente : sans enregistrement fiscal, la règle est évaluée et
        # satisfaite (jamais « non applicable »).
        setattr(model, attribute, [])
        assert _scope_of(rule_id, model) == EVALUATED and CHECKS[rule_id](model) == []
        # Liste non remplie par le parser : défaillance technique.
        setattr(model, attribute, None)
        for call in (lambda: CHECKS[rule_id](model), lambda: _scope_of(rule_id, model)):
            with pytest.raises(ValueError) as error:
                call()
            assert str(error.value) == code


def test_ubl_sr_12_and_18_read_the_parties_of_the_root_only():
    model = parse_ubl_invoice(str(FIX / "pep_r16_sr12_deux_identifiants_tva_vendeur.xml"))
    base = "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme"
    assert [(s.company_ids, s.tax_scheme_ids, s.location.path, s.location.line) for s in model.root_supplier_tax_schemes] == [
        (["FR12345678901"], [["VAT"]], base + "[1]", 29), (["FR00000000000"], [["vat"]], base + "[2]", 35)]
    assert [(s.company_ids, s.tax_scheme_ids) for s in model.root_customer_tax_schemes] == [(["FR98765432109"], [["VAT"]])]
    spaced = parse_ubl_invoice(str(FIX / "pep_r16_sr12_regime_avec_espace.xml"))
    assert [s.tax_scheme_ids for s in spaced.root_supplier_tax_schemes] == [[["VAT"]], [[" VAT"]]]
    # Une partie placée dans une extension n'est pas une partie de la racine (contexte « /ubl:Invoice »).
    extension = parse_ubl_invoice(str(FIX / "pep_r16_r010_partie_dans_extension.xml"))
    assert len(extension.customer_parties) == 2 and len(extension.root_customer_tax_schemes) == 1
    assert extension.root_customer_tax_schemes[0].location.path == (
        "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme")


def test_ubl_sr_12_and_18_ignore_a_vat_registration_placed_in_an_extension(tmp_path):
    """Contexte « /ubl:Invoice » : un enregistrement fiscal de régime VAT porté par une partie placée dans une
    extension n'est pas un identifiant de TVA de l'acheteur de la facture."""
    path = _variant(
        tmp_path, "pep_r16_r010_partie_dans_extension.xml",
        "              <cbc:Name>Autre client exemple</cbc:Name>\n            </cac:PartyName>\n",
        "              <cbc:Name>Autre client exemple</cbc:Name>\n            </cac:PartyName>\n"
        "            <cac:PartyTaxScheme>\n              <cbc:CompanyID>FR22222222222</cbc:CompanyID>\n"
        "              <cac:TaxScheme>\n                <cbc:ID>VAT</cbc:ID>\n              </cac:TaxScheme>\n"
        "            </cac:PartyTaxScheme>\n")
    model = parse_ubl_invoice(str(path))
    assert [s.company_ids for s in model.root_customer_tax_schemes] == [["FR98765432109"]]
    assert [s.company_ids for s in model.root_supplier_tax_schemes] == [["FR12345678901"]]
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == [R010]       # comme la fixture d'origine


# ============================================================
# UBL-SR-48 — count(cac:Item/cac:ClassifiedTaxCategory) = 1
# ============================================================

@pytest.mark.parametrize("count, violated", [(0, True), (1, False), (2, True), (3, True)])
def test_ubl_sr_48_requires_exactly_one_tax_category_per_line(count, violated):
    model = _with_lines(_lot3_line(categories=count))
    assert _scope_of(SR48, model) == EVALUATED
    errors = CHECKS[SR48](model)
    assert bool(errors) is violated
    if violated:
        (error,) = errors
        assert (error.bt, error.field_name, error.received_value, error.expected_value) == (
            "BT-151", "Catégorie de TVA de l'article", str(count), "1")
        # Emplacement : la catégorie en surnombre ; sans catégorie, l'article qui devrait la porter.
        assert (error.xml_tag, error.line) == (
            (INVOICE_LINE_PATH + "/cac:Item/cac:ClassifiedTaxCategory[2]", 97) if count else
            (INVOICE_LINE_PATH + "/cac:Item/cac:ClassifiedTaxCategory", 94))


def test_ubl_sr_48_each_line_of_the_file_is_a_context(tmp_path):
    nested = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
    model = _with_lines(_lot3_line(), _lot3_line(categories=0, path=nested, identifier="N1"),
                        _lot3_line(categories=2, element="cac:CreditNoteLine", path=EXTENSION + "/cac:CreditNoteLine"))
    assert [e.received_value for e in CHECKS[SR48](model)] == ["0", "2"]
    # Lecture réelle : chaque cac:Item/cac:ClassifiedTaxCategory de chaque ligne.
    parsed = parse_ubl_invoice(str(FIX / "pep_r16_sr48_ligne_sans_categorie.xml"))
    assert [[c.line for c in line.classified_tax_category_locations] for line in parsed.line_contexts] == [[93], []]
    assert [[item.line for item in line.item_locations] for line in parsed.line_contexts] == [[91], [109]]
    two = parse_ubl_invoice(str(FIX / "pep_r16_sr48_ligne_deux_categories.xml"))
    assert [c.line for c in two.line_contexts[0].classified_tax_category_locations] == [93, 100]
    # La ligne du document placé dans une extension (fixture du lot 1) porte une catégorie : satisfaite.
    report = _run("pep_r16_r003_document_dans_extension.xml", tmp_path).report
    assert SR48 not in _rules(report)


def test_ubl_sr_48_and_the_en16931_rules_never_repeat_each_other(tmp_path):
    """Recouvrement avec les règles EN 16931 qui lisent la catégorie de TVA d'une ligne (BR-S-01, BR-S-08…) :
    aucune ne signale une ligne sans catégorie ou à deux catégories. Lorsque la seule ligne de la facture perd
    sa catégorie, BR-S-01 et BR-S-08 signalent la ventilation de TVA restée sans origine — une conséquence,
    dite autrement ; UBL-SR-48 est la seule à nommer la ligne."""
    for name in ("pep_r16_sr48_ligne_sans_categorie.xml", "pep_r16_sr48_ligne_deux_categories.xml"):
        assert _rules(_run(name, tmp_path / name).report) == [SR48]
    report = _run("pep_r16_sr48_seule_ligne_sans_categorie.xml", tmp_path / "seule").report
    assert _rules(report) == ["BR-S-01", "BR-S-08", SR48]
    messages = [e["message"] for e in report["erreurs"]]
    assert len(set(messages)) == 3
    assert "ligne de facture n° 1" in messages[2] and not any("ligne de facture" in text for text in messages[:2])
    assert all("ventilation" in text for text in messages[:2]) and "ventilation" not in messages[2]


# ============================================================
# Modèle : ajout seulement ; rapports des autres profils inchangés
# ============================================================

LOT3_MODEL_FIELDS = ("date_occurrences", "empty_elements", "supplier_country_codes", "customer_country_codes",
                     "amount_named_elements", "root_supplier_tax_schemes", "root_customer_tax_schemes")


def test_lot3_model_extension_is_additive_and_the_existing_data_are_untouched():
    import dataclasses
    from models.ubl_invoice import UblInvoice
    blank = UblInvoice()
    assert all(getattr(blank, name) is None for name in LOT3_MODEL_FIELDS)
    # Les sept champs du lot 3 sont les derniers champs de données ajoutés au modèle (avant les métadonnées).
    names = [f.name for f in dataclasses.fields(UblInvoice)]
    start = names.index("price_base_quantities") + 1
    # R16-b, lot 4 — attendu actualisé (avant : « names[start + 7] == "syntax" ») : les quatre champs du lot 4 suivent ceux du
    # lot 3, avant les métadonnées.
    assert tuple(names[start:start + 7]) == LOT3_MODEL_FIELDS and names[start + 7] == "allowance_charge_reason_codes"
    # Ajouts dans les contextes existants : en fin de classe, avec une valeur par défaut vide.
    assert [f.name for f in dataclasses.fields(UblDocumentContext)][-1] == "note_locations"
    assert [f.name for f in dataclasses.fields(UblLineContext)][-3:] == [
        "document_references", "classified_tax_category_locations", "item_locations"]
    assert UblDocumentContext().note_locations == [] and UblLineContext().document_references == []
    model = parse_ubl_invoice(str(FIX / "pep_r16_lot3_multi_erreurs.xml"))
    for name in LOT3_MODEL_FIELDS:
        assert isinstance(getattr(model, name), list), name
    # Données lues par les règles EN 16931 et par les lots 1 et 2 : inchangées (valeurs écrites à la main).
    assert (model.invoice_id, model.issue_date, model.due_date) == ("FA-2026-0042", "2026-03-15Z", "2026-04-14")
    assert model.notes == ["Premiere note (donnees fictives)", "Seconde note (donnees fictives)"]
    assert [(s.company_id, s.tax_scheme_id) for s in model.seller_tax_schemes] == [
        ("FR12345678901", "VAT"), ("FR00000000000", "VAT")]
    assert model.monetary_total.payable_amount.raw_text == "240.000" and len(model.amount_occurrences) == 9
    assert [len(line.classified_tax_categories) for line in model.lines] == [2]
    assert len(model.document_contexts) == 1 and len(model.line_contexts) == 1


def test_other_rules_and_their_texts_are_the_same_with_or_without_the_lot3_data(tmp_path):
    """Ni les 38 règles EN 16931 ni les dix-sept règles Peppol des lots 1 et 2 ne lisent une donnée du lot 3 :
    mêmes violations, mêmes textes, que les listes du lot 3 soient remplies ou non."""
    earlier = [function for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS] + [
        function for _i, _r, _c, function in peppol.IMPLEMENTATIONS[:17]]
    for name in ("pep_r16_lot3_multi_erreurs.xml", "pep_r16_sr48_seule_ligne_sans_categorie.xml",
                 "pep_r16_r005_devises_vides.xml", "pep_r16_lot2_multi_erreurs.xml", "pep_r16_multi_erreurs.xml",
                 "pep_r16_r040_document_dans_extension.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        with_data = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                     for function in earlier for e in function(model)]
        for attribute in LOT3_MODEL_FIELDS:
            setattr(model, attribute, None)
        for context in model.document_contexts:
            context.note_locations = []
        for line in model.line_contexts:
            line.document_references, line.classified_tax_category_locations, line.item_locations = [], [], []
        without = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                   for function in earlier for e in function(model)]
        assert with_data == without, name
        report = _run(name, tmp_path / name).report
        # R16-b, lot 5 — attendu actualisé (avant : « not in LOT3_RULE_IDS ») : les règles des lots 4 et 5, postérieures, ne font
        # pas partie des règles comparées (une de ces fixtures, aux devises vides, viole désormais BR-CL-04).
        assert [(e["regle"], e["message"]) for e in report["erreurs"]
                if e["regle"] not in LOT3_RULE_IDS + LOT4_RULE_IDS + LOT5_RULE_IDS] == [
            (rule_id, message) for rule_id, message, _r, _x, _l in with_data], name


def test_lot3_rules_do_not_mutate_the_model():
    for name in ("pep_r16_lot3_multi_erreurs.xml", "pep_r16_f001_commentaire_dans_date.xml",
                 "pep_r16_f001_periodes_et_livraison.xml", "pep_r16_r008_elements_de_ligne_vides.xml",
                 "pep_r16_r008_element_dans_extension.xml", "pep_r16_r002_pays_ecrit_en_minuscules.xml",
                 "pep_r16_dt01_montant_hors_liste.xml", "pep_r16_sr48_seule_ligne_sans_categorie.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        before = copy.deepcopy(model)
        for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS:
            function(model)
            peppol.evaluation_scope(implementation_id, model)
        assert model == before, name


def test_lot3_rules_never_run_for_another_profile(monkeypatch, tmp_path):
    """Les quatre règles « UBL-… » viennent du noyau CEN, mais ne sont liées qu'au profil Peppol : une facture
    EN 16931 qui porterait les mêmes défauts ne les reçoit pas (sa composition publiée ne change pas)."""
    spies = RuleSpies(monkeypatch)
    source = (FIX / "pep_r16_lot3_multi_erreurs.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    marker = f"  <cbc:CustomizationID>{P}</cbc:CustomizationID>\n"
    process = "  <cbc:ProfileID>urn:fdc:peppol.eu:2017:poacc:billing:01:1.0</cbc:ProfileID>\n"
    assert source.count(marker) == 1 == source.count(process)
    path = tmp_path / "en16931.xml"
    path.write_bytes(source.replace(marker, "  <cbc:CustomizationID>urn:cen.eu:en16931:2017</cbc:CustomizationID>\n")
                     .replace(process, "").encode("utf-8"))
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["profile_id"] == "EN16931_CORE_UBL_INVOICE" and report["ruleset_used"] == [EN_RULESET]
    assert spies.peppol_calls() == [] and len(spies.calls) == 38
    assert report["portee_validation"]["regles_appelees"] == 38
    assert not [e for e in report["erreurs"] if e["regle"] in LOT3_RULE_IDS]


def test_line_references_and_tax_categories_are_read_at_the_depth_of_the_assertions(tmp_path):
    """Revue interne du lot 3 — R100, R101 et UBL-SR-48 lisent les enfants de la ligne aux chemins exacts des
    assertions (cac:DocumentReference ; cac:Item/cac:ClassifiedTaxCategory), jamais ceux d'une sous-ligne.
    Une cac:SubInvoiceLine, qui n'est ni une cac:InvoiceLine ni une cac:CreditNoteLine, porte ici sa propre
    reference de document (code de type 50) et sa propre categorie de TVA : la ligne qui la contient garde
    zero reference et une seule categorie, et aucune des trois regles n'est violee."""
    sub_line = (
        "    </cac:Price>\n"
        "    <cac:SubInvoiceLine>\n"
        "      <cbc:ID>1.1</cbc:ID>\n"
        "      <cbc:LineExtensionAmount currencyID=\"EUR\">0.00</cbc:LineExtensionAmount>\n"
        "      <cac:DocumentReference>\n"
        "        <cbc:ID>DOC-SOUS-LIGNE</cbc:ID>\n"
        "        <cbc:DocumentTypeCode>50</cbc:DocumentTypeCode>\n"
        "      </cac:DocumentReference>\n"
        "      <cac:Item>\n"
        "        <cbc:Name>Composant</cbc:Name>\n"
        "        <cac:ClassifiedTaxCategory>\n"
        "          <cbc:ID>S</cbc:ID>\n"
        "          <cbc:Percent>20</cbc:Percent>\n"
        "          <cac:TaxScheme>\n"
        "            <cbc:ID>VAT</cbc:ID>\n"
        "          </cac:TaxScheme>\n"
        "        </cac:ClassifiedTaxCategory>\n"
        "      </cac:Item>\n"
        "    </cac:SubInvoiceLine>\n"
        "  </cac:InvoiceLine>\n")
    path = _variant(tmp_path, REFERENCE, "    </cac:Price>\n  </cac:InvoiceLine>\n", sub_line, name="sous_ligne.xml")
    parsed = parse_ubl_invoice(str(path))
    assert [(line.element, len(line.document_references), len(line.classified_tax_category_locations))
            for line in parsed.line_contexts] == [("cac:InvoiceLine", 0, 1)]
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == []
    scope = report["portee_validation"]
    assert (scope["regles_appelees"], scope["violations"]) == (78, 0)          # lot 5 — avant : (69, 0)


# ====================================================================================================
# LOT 4 — listes de codes : PEPPOL-EN16931-CL002, CL003, CL006, P0112, CL001
# ====================================================================================================
# Attendus écrits à la main d'après le texte des assertions — PEPPOL-EN16931-UBL.sch (lignes 813 à 831, 838 et
# 842 ; variables des lignes 50 et 51) —, puis confrontés au vrai pipeline. Aucune liste de codes de l'artefact
# Peppol n'est écrite ici : les listes exécutées sont celles des assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et
# BR-CL-24 (EN16931-UBL-validation-preprocessed.sch, artefacts CEN 1.3.16, EUPL 1.2), figées par leur empreinte.

import hashlib  # noqa: E402
import os  # noqa: E402
import re as _re4  # noqa: E402

from lxml import etree as _etree4  # noqa: E402

from models.ubl_invoice import (  # noqa: E402
    UblEmbeddedDocumentOccurrence,
    UblInvoiceTypeCodeOccurrence,
    UblPeriodDescriptionCode,
    UblReasonCodeOccurrence,
)

# liste -> (identifiant déclaré, constante du module, assertion CEN, ligne de l'assertion, ligne de sa règle de
# contexte, nombre de codes, empreinte SHA-256 de l'ensemble trié — sha256('\n'.join(sorted(codes)))). Écrit à la
# main ; les empreintes sont celles relevées hors dépôt sur les deux fichiers source.
CEN_LISTS = {
    "UNCL5189": ("EN16931_1_3_16_BR_CL_19_UNCL5189", peppol.CODE_LIST_BR_CL_19, "BR-CL-19", 1193, 1192, 19,
                 "75f1abab58475852299d606d1acf64d1579ea69fe0c50fbaf85b0171e605347b"),
    "UNCL7161": ("EN16931_1_3_16_BR_CL_20_UNCL7161", peppol.CODE_LIST_BR_CL_20, "BR-CL-20", 1196, 1195, 178,
                 "28b9fb10ade5adc771ae07f9c617f00c3f0735e4a75efd3ecf6e6cf66ae7f004"),
    "UNCL2005": ("EN16931_1_3_16_BR_CL_06_UNCL2005", peppol.CODE_LIST_BR_CL_06, "BR-CL-06", 1162, 1161, 3,
                 "8988a9573f6cafb3e816faec7156c870deb3149dd8daacce832eb26d7b64ddcd"),
    "MIMECODE": ("EN16931_1_3_16_BR_CL_24_MIME", peppol.CODE_LIST_BR_CL_24, "BR-CL-24", 1209, 1208, 6,
                 "dab819a3235b5c48b0dbb72f0939ccb3beaa759b67e557e5735732e1f6ccf8d1"),
}
# Règle livrée -> variable Peppol dont elle lit la liste (P0112 n'en lit aucune).
RULE_VARIABLES = {CL002: "UNCL5189", CL003: "UNCL7161", CL006: "UNCL2005", CL001: "MIMECODE"}
# Contextes des règles CEN dont les listes sont reprises (recopiés à la main du fichier CEN).
CEN_CONTEXTS = {
    "BR-CL-19": "cac:AllowanceCharge[cbc:ChargeIndicator = false()]/cbc:AllowanceChargeReasonCode",
    "BR-CL-20": "cac:AllowanceCharge[cbc:ChargeIndicator = true()]/cbc:AllowanceChargeReasonCode",
    "BR-CL-06": "cac:InvoicePeriod/cbc:DescriptionCode",
    "BR-CL-24": "cbc:EmbeddedDocumentBinaryObject[@mimeCode]",
}
CEN_LIST_TEST = "((not(contains(normalize-space(.), ' ')) and contains(' <LISTE> ', concat(' ', normalize-space(.), ' '))))"
SCHEMATRON = "{http://purl.oclc.org/dsdl/schematron}"
# Fichier CEN : présent sur le poste de développement, absent d'un clone (docs/sources_normatives/ n'est pas suivi).
CEN_FILE = (PROJECT_ROOT / "docs" / "sources_normatives" / "30_EN16931" / "VALIDATION_1.3.16" / "ubl" / "schematron"
            / "preprocessed" / "EN16931-UBL-validation-preprocessed.sch")
CEN_FILE_SHA256 = "268d4f7a2688676695e6c69cba6fba69a6802604fee12cb544a6b30ff09555a3"
# Fichier Peppol : jamais dans le dépôt ; cherché à côté du dépôt (ou sous EDI_EXTERNAL_SPECS si elle est définie).
PEPPOL_FILE = (Path(os.environ.get("EDI_EXTERNAL_SPECS") or PROJECT_ROOT.parent / "EDI_EXTERNAL_SPECS") / "40_PEPPOL"
               / "BIS_BILLING_3.0" / "RELEASE_3.0.21_2026-05" / "00_ORIGINAL" / "PEPPOL-EN16931-UBL.sch")
PEPPOL_FILE_SHA256 = "62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3"
# Règles de listes de codes retenues sans livraison (liste fermée) et leur motif.
WITHHELD = ("PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0100")
WITHHELD_MOTIF = "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE"

LOT4_MODEL_FIELDS = ("allowance_charge_reason_codes", "period_description_codes", "invoice_type_code_occurrences",
                     "embedded_documents")
DOCUMENT_ITEM = "/ubl:Invoice/cac:AllowanceCharge"


def _digest(codes):
    return hashlib.sha256("\n".join(sorted(codes)).encode("utf-8")).hexdigest()


def _source(path, expected_sha256):
    """Arbre XML du fichier source s'il est présent ET s'il est bien le fichier attendu ; sinon (None, raison)."""
    if not path.is_file():
        return None, "fichier absent de ce poste"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        return None, "fichier présent, mais ce n'est pas la version attendue (empreinte différente)"
    return _etree4.fromstring(data, _etree4.XMLParser(resolve_entities=False, no_network=True)), None


def _not_verified(record_property, what, reason):
    """Le test passe et dit ce qu'il n'a pas pu vérifier (aucun skip)."""
    record_property("non_verifie", f"{what} : {reason}")
    print(f"NON VERIFIE — {what} : {reason}")


def _cen_assertion(tree, rule_id):
    (assertion,) = [a for a in tree.iter(SCHEMATRON + "assert") if a.get("id") == rule_id]
    return assertion


def _cen_list(tree, rule_id):
    """(codes de la liste, forme du test, contexte, ligne de l'assertion, ligne de la règle) lus dans le fichier CEN."""
    assertion = _cen_assertion(tree, rule_id)
    test = assertion.get("test")
    if rule_id == "BR-CL-24":
        codes = _re4.findall(r"@mimeCode\s*=\s*'([^']*)'", test)
        shape = _re4.sub(r"@mimeCode\s*=\s*'[^']*'", "<EGALITE>", test)
    else:
        (inner,) = _re4.findall(r"contains\(\s*'( [^']* )'\s*,", test)
        codes = [code for code in inner.split(" ") if code]
        shape = test.replace(inner, " <LISTE> ")
    rule = assertion.getparent()
    return codes, shape, rule.get("context"), assertion.sourceline, rule.sourceline


def _peppol_variable(tree, name):
    """Jetons de la variable $name du pattern des listes de codes (tokenize(…, '\\s')), lus dans le fichier Peppol."""
    (pattern,) = [p for p in tree.iter(SCHEMATRON + "pattern")
                  if any(a.get("id") == CL002 for a in p.iter(SCHEMATRON + "assert"))]
    (let,) = [node for node in pattern if node.tag == SCHEMATRON + "let" and node.get("name") == name]
    inner = _re4.fullmatch(r"\s*tokenize\('([^']*)'\s*,\s*'\\s'\)\s*", let.get("value"), flags=_re4.S).group(1)
    return _re4.split(r"\s", inner), let.sourceline


def _reason_code(nodes, indicators=("false",), *, holder="ubl:Invoice", path=DOCUMENT_ITEM, amount="20.00",
                 parent=None, parent_path=None, line=69):
    """Code de motif construit à la main : `nodes` — ses nœuds texte ([] : élément vide) ; `indicators` — la
    valeur entière de chaque cbc:ChargeIndicator du cac:AllowanceCharge qui le porte."""
    nodes = _many(nodes)
    return UblReasonCodeOccurrence(
        text_nodes=nodes, raw_text="".join(nodes), charge_indicators=list(indicators),
        amounts=[_occurrence(amount, "cbc:Amount", "cac:AllowanceCharge", path)] if amount is not None else [],
        allowance_charge_location=XmlLocation(path=path, line=line - 2),
        holder_element=holder, holder_location=XmlLocation(path=path.rsplit("/", 1)[0], line=3),
        holder_parent_element=parent, holder_parent_location=XmlLocation(path=parent_path, line=87) if parent_path else None,
        location=XmlLocation(path=path + "/cbc:AllowanceChargeReasonCode", line=line))


def _with_reason_codes(*occurrences):
    model = _reference()
    model.allowance_charge_reason_codes = list(occurrences)
    return model


def _description_code(nodes, *, holder="ubl:Invoice", path="/ubl:Invoice/cac:InvoicePeriod", line=16):
    nodes = _many(nodes)
    return UblPeriodDescriptionCode(
        text_nodes=nodes, raw_text="".join(nodes), holder_element=holder,
        holder_location=XmlLocation(path=path.rsplit("/", 1)[0], line=3),
        location=XmlLocation(path=path + "/cbc:DescriptionCode", line=line))


def _with_description_codes(*occurrences):
    model = _reference()
    model.period_description_codes = list(occurrences)
    return model


def _type_code(text, *, parent="ubl:Invoice", path="/ubl:Invoice/cbc:InvoiceTypeCode", line=11):
    return UblInvoiceTypeCodeOccurrence(raw_text=text, parent=parent, location=XmlLocation(path=path, line=line))


def _p0112_model(codes, supplier=("FR",), customer=("FR",)):
    model = _reference()
    model.invoice_type_code_occurrences = [code if not isinstance(code, str) else _type_code(code) for code in codes]
    model.supplier_country_codes, model.customer_country_codes = list(supplier), list(customer)
    return model


def _attachment(mime, *, holder="cac:AdditionalDocumentReference", parent="ubl:Invoice", identifiers=("PJ-1",), line=18):
    path = f"/ubl:Invoice/{holder}"
    return UblEmbeddedDocumentOccurrence(
        mime_code=mime, holder_element=holder, holder_parent_element=parent, holder_ids=list(identifiers),
        holder_location=XmlLocation(path=path, line=line - 2),
        location=XmlLocation(path=path + "/cac:Attachment/cbc:EmbeddedDocumentBinaryObject", line=line))


def _with_attachments(*occurrences):
    model = _reference()
    model.embedded_documents = list(occurrences)
    return model


def _loose_document(tmp_path, body, name="hors_schema.xml"):
    """Document Invoice NON conforme au schéma, lu par le seul parser (jamais par le pipeline) : sert à vérifier
    la profondeur exacte à laquelle le parser relève un élément, y compris là où le schéma l'interdit."""
    path = tmp_path / name
    path.write_bytes((
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        '         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"\n'
        '         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        + body + "</Invoice>\n").encode("utf-8"))
    return parse_ubl_invoice(str(path))


# ============================================================
# Composition du lot 4 : à la suite des lots 1 à 3
# ============================================================

def test_lot4_rules_follow_the_lot3_rules_in_the_declared_order(monkeypatch, tmp_path):
    # R16-b, lot 5 — attendus actualisés (avant : 31 règles en tout, tranches « [26:] », 38 + 31 appels, « 41 + 44 + 37 + 34 »
    # fixtures) : les règles du lot 4 occupent les rangs 26 à 30 ; les neuf règles du lot 5 les suivent.
    assert LOT4_RULE_IDS == (CL002, CL003, CL006, P0112, CL001) and len(LOT_RULE_IDS) == 40
    assert peppol.IMPLEMENTATION_IDS[26:31] == (
        "PEPPOL-INV.PEPPOL-EN16931-CL002", "PEPPOL-INV.PEPPOL-EN16931-CL003", "PEPPOL-INV.PEPPOL-EN16931-CL006",
        "PEPPOL-INV.PEPPOL-EN16931-P0112", "PEPPOL-INV.PEPPOL-EN16931-CL001")
    assert peppol.IMPLEMENTATION_IDS[:26] == tuple(
        "PEPPOL-INV." + rule for rule in LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS)
    # Une règle de liste de codes n'a pas d'identifiant de couverture : elle n'est comptée ni comme couverture
    # métier (COV-…), ni comme complément syntaxique (SYN-…).
    assert [coverage for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[26:31]] == [None] * 5
    assert len({c for _i, _r, c, _f in peppol.IMPLEMENTATIONS if c and c.startswith("COV-PEP-")}) == 8
    assert get_ruleset(RULESET).implementation_ids[26:] == peppol.IMPLEMENTATION_IDS[26:]
    assert len(LOT4_FIXTURES) == 41 and (
        len(LOT5_FIXTURES) + len(LOT4_FIXTURES) + len(LOT3_FIXTURES) + len(LOT2_FIXTURES) + 34 == len(R16_FIXTURES))
    spies = RuleSpies(monkeypatch)
    report = _run("pep_r16_lot4_multi_erreurs.xml", tmp_path).report
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert len(spies.calls) == 38 + 40 == len(set(spies.calls))
    # Les cinq règles du lot sortent dans l'ordre de la composition, après toutes les autres.
    assert _rules(report) == list(LOT4_RULE_IDS)
    # Provenance : assertions du fichier Peppol ; les règles CEN dont les listes sont reprises ne sont pas livrées.
    for rule_id in LOT4_RULE_IDS:
        assert peppol.SOURCE_REF_BY_IMPLEMENTATION["PEPPOL-INV." + rule_id] == peppol.SOURCE_REF
    delivered = set(peppol.RULE_ID_BY_IMPLEMENTATION.values()) | set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values())
    assert not {"BR-CL-19", "BR-CL-20", "BR-CL-06", "BR-CL-24"} & delivered
    assert len(inv_rules.IMPLEMENTATION_IDS) == 38 and get_ruleset(EN_RULESET).code_list_refs == ()


def test_lot4_rules_never_run_for_another_profile(monkeypatch, tmp_path):
    """Une facture EN 16931 qui porte un code de motif ne reçoit aucune règle Peppol de liste de codes."""
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(EN_FIX / "inv_r16_br33_code_motif_seul_accepte.xml"),
                               output_dir=str(tmp_path)).report
    assert report["profile_id"] == "EN16931_CORE_UBL_INVOICE" and report["ruleset_used"] == [EN_RULESET]
    assert spies.peppol_calls() == [] and len(spies.calls) == 38
    assert not [e for e in report["erreurs"] if e["regle"] in LOT4_RULE_IDS]


# ============================================================
# Listes de codes : listes CEN, figées par empreinte ; égalité avec les variables Peppol
# ============================================================

def test_code_lists_are_frozen_by_count_and_digest_and_declared_in_the_registry():
    """Vérifié dans tous les cas, fichiers source présents ou non : le nombre de codes et l'empreinte SHA-256 de
    l'ensemble trié de chaque liste. Ces empreintes sont celles des listes des assertions CEN — et, à
    l'identique, celles des variables du fichier Peppol (relevé hors dépôt) : toute modification d'un code,
    dans le module, fait échouer ce test."""
    assert sorted(RULE_VARIABLES.values()) == sorted(CEN_LISTS)
    for variable, (list_id, constant, _rule, _line, _context, count, digest) in CEN_LISTS.items():
        assert isinstance(constant, frozenset) and len(constant) == count, variable
        assert _digest(constant) == digest, variable
        assert all(isinstance(code, str) and code and code == code.strip() and " " not in code for code in constant)
        assert peppol.CODE_LISTS[list_id] is constant and dispatcher.AVAILABLE_CODE_LISTS[list_id] is constant
    # R16-b, lot 5 — attendus actualisés (avant : les quatre listes du lot 4 étaient toutes les listes du module et du
    # ruleset ; « available_code_list_ids()[-4:] » ; 9 listes exposées ; aucune liste commune avec l'avoir) : les neuf
    # listes du lot 5 suivent celles du lot 4 ; le dispatcher expose 16 listes, sans doublon ; les listes de BR-CL-16
    # et de BR-CL-18 sont celles de l'avoir — mêmes identifiants, mêmes objets (preuve : section du lot 5).
    assert tuple(peppol.CODE_LISTS)[:4] == (
        peppol.CODE_LIST_BR_CL_19_ID, peppol.CODE_LIST_BR_CL_20_ID, peppol.CODE_LIST_BR_CL_06_ID,
        peppol.CODE_LIST_BR_CL_24_ID) == (
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161", "EN16931_1_3_16_BR_CL_06_UNCL2005",
        "EN16931_1_3_16_BR_CL_24_MIME") == get_ruleset(RULESET).code_list_refs[:4]
    assert tuple(peppol.CODE_LISTS) == get_ruleset(RULESET).code_list_refs and len(peppol.CODE_LISTS) == 13
    # Le dispatcher les expose après les listes historiques AIFE et celles de l'avoir, sans rien d'autre.
    assert dispatcher.available_code_list_ids()[5:9] == tuple(peppol.CODE_LISTS)[:4]
    assert dispatcher.available_code_list_ids()[:5] == (
        "ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES") + tuple(cn_rules.CODE_LISTS)
    # R18, lot 5 — attendu actualisé (avant : 16 listes exposées, compteur global) : 23 — les sept listes de codes de la facture
    # CII D16B (autre ruleset, constantes propres) suivent les seize listes de l'avoir et de la facture Peppol.
    assert len(dispatcher.AVAILABLE_CODE_LISTS) == 23 == len(set(dispatcher.available_code_list_ids()))
    # Les quatre listes du lot 4 et celles de l'avoir sont des objets distincts ; seules les listes de BR-CL-16 et de
    # BR-CL-18 (lot 5) sont communes au module Peppol et à l'avoir.
    assert not set(tuple(peppol.CODE_LISTS)[:4]) & set(cn_rules.CODE_LISTS)
    assert set(peppol.CODE_LISTS) & set(cn_rules.CODE_LISTS) == set(cn_rules.CODE_LISTS)


def test_ruleset_is_not_executable_without_each_of_its_code_lists(tmp_path):
    """Gate R8 : le ruleset Peppol n'est retenu que si ses quatre listes sont disponibles ; il suffit qu'une
    seule manque pour qu'il ne soit plus exécutable."""
    from rules.ruleset_resolver import resolve_rulesets
    trace = _run(REFERENCE, tmp_path).trace
    rulesets = {ruleset.ruleset_id: ruleset for ruleset in list_rulesets()}

    def resolve(available):
        return resolve_rulesets(
            profile=get_profile(PROFILE_ID), detection=trace.detection, parser_resolution=trace.parser_resolution,
            ruleset_registry=rulesets, model_type="UblInvoice", available_code_lists=available)

    assert resolve(dispatcher.available_code_list_ids()).executable_rulesets == (EN_RULESET, RULESET)
    for missing in peppol.CODE_LISTS:
        resolution = resolve([name for name in dispatcher.available_code_list_ids() if name != missing])
        assert RULESET not in resolution.executable_rulesets, missing


def test_code_lists_are_the_lists_of_the_cen_assertions_when_the_cen_file_is_present(record_property):
    """(a) Relecture du fichier CEN — source dont le dépôt détient la licence (EUPL 1.2). Lorsque le fichier est
    présent, chaque constante est comparée, code pour code, à la liste de son assertion, lue à la ligne
    annoncée. Dans un clone, le fichier est absent : cette comparaison est sans objet, et le test le dit ; les
    empreintes du test précédent restent vérifiées dans tous les cas."""
    tree, reason = _source(CEN_FILE, CEN_FILE_SHA256)
    if tree is None:
        _not_verified(record_property, "égalité des constantes et des listes du fichier CEN", reason)
        return
    for variable, (_list_id, constant, rule_id, line, context_line, count, digest) in CEN_LISTS.items():
        codes, shape, context, assertion_line, rule_line = _cen_list(tree, rule_id)
        assert set(codes) == constant and len(codes) == count == len(set(codes)), rule_id
        assert _digest(codes) == digest, rule_id
        assert (assertion_line, rule_line) == (line, context_line) and context == CEN_CONTEXTS[rule_id], rule_id
        if rule_id == "BR-CL-24":
            assert shape == "((" + " or ".join(["<EGALITE>"] * 6) + "))"
        else:
            assert shape == CEN_LIST_TEST, rule_id
        # Le module annonce la ligne de l'assertion et celle de sa règle de contexte.
        source = Path(peppol.__file__).read_text(encoding="utf-8")
        assert f"{rule_id} (ligne {line}, contexte ligne {context_line})" in source, rule_id
    record_property("verifie", "constantes égales aux listes des assertions CEN BR-CL-19, BR-CL-20, BR-CL-06, BR-CL-24")


def test_code_lists_equal_the_peppol_variables_when_the_peppol_file_is_present(record_property):
    """(c) Égalité sans copie. Lorsque le fichier Peppol 3.0.21 est présent sur le poste, chaque variable est
    relue et comparée, comme ensemble, à la constante CEN : mêmes codes, même nombre. Le fichier n'est jamais
    dans le dépôt : dans un clone, cette comparaison est sans objet, et le test le dit."""
    tree, reason = _source(PEPPOL_FILE, PEPPOL_FILE_SHA256)
    if tree is None:
        _not_verified(record_property, "égalité des constantes et des variables du fichier Peppol", reason)
        return
    lines = {"UNCL5189": 809, "UNCL7161": 810, "UNCL2005": 808, "MIMECODE": 807}
    for variable, (_list_id, constant, _rule, _line, _context, count, digest) in CEN_LISTS.items():
        tokens, line = _peppol_variable(tree, variable)
        assert set(tokens) == constant and len(tokens) == count == len(set(tokens)), variable
        assert _digest(tokens) == digest and line == lines[variable], variable
    # Chaque règle livrée lit bien la variable annoncée, avec le test recopié dans le module.
    tests = {a.get("id"): " ".join(a.get("test").split()) for a in tree.iter(SCHEMATRON + "assert")}
    for rule_id, variable in RULE_VARIABLES.items():
        operand = "@mimeCode" if rule_id == CL001 else "normalize-space(text())"
        assert tests[rule_id] == f"some $code in ${variable} satisfies {operand} = $code", rule_id
    assert tests[P0112] == ("not(normalize-space(.) = '326' or normalize-space(.) = '384') or "
                            "($supplierCountryIsDE and $customerCountryIsDE)")
    record_property("verifie", "constantes égales aux variables $UNCL5189, $UNCL7161, $UNCL2005 et $MIMECODE")


def test_official_expressions_of_lot4_are_quoted_to_the_letter_in_the_module():
    """Les contextes et les tests des cinq règles sont cités mot pour mot dans le module (aux espaces et aux
    retours à la ligne des commentaires près) — sans le contenu d'aucune variable de liste."""
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    module = _re4.sub(r"[\s#]", "", source)
    for expression in (
            "cac:AllowanceCharge[cbc:ChargeIndicator = 'false']/cbc:AllowanceChargeReasonCode",
            "cac:AllowanceCharge[cbc:ChargeIndicator = 'true']/cbc:AllowanceChargeReasonCode",
            "some $code in $UNCL5189 satisfies normalize-space(text()) = $code",
            "some $code in $UNCL7161 satisfies normalize-space(text()) = $code",
            "cac:InvoicePeriod/cbc:DescriptionCode",
            "some $code in $UNCL2005 satisfies normalize-space(text()) = $code",
            "cbc:EmbeddedDocumentBinaryObject[@mimeCode]",
            "some $code in $MIMECODE satisfies @mimeCode = $code",
            "not(normalize-space(.) = '326' or normalize-space(.) = '384') or ($supplierCountryIsDE and $customerCountryIsDE)"):
        assert _re4.sub(r"\s", "", expression) in module, expression
    # Aucun appel de découpage de liste, aucun texte de message officiel (licence Peppol non établie).
    for fragment in ("tokenize(", "MUST", "must be according", "Reason code", "Mime code"):
        assert fragment not in source, fragment


def test_withheld_code_list_rules_are_a_closed_list_never_delivered_nor_counted(tmp_path, record_property):
    """PEPPOL-EN16931-CL007, CL008 et P0100 : leur liste n'existe que dans l'artefact Peppol. Elles ne sont ni
    écrites, ni liées, ni exécutées, ni comptées, et n'ont ni gabarit ni fixture."""
    assert peppol.WITHHELD_CODE_LIST_RULES == WITHHELD and peppol.WITHHELD_CODE_LIST_MOTIF == WITHHELD_MOTIF
    assert not set(WITHHELD) & set(LOT_RULE_IDS) and not set(WITHHELD) & set(peppol.INTERCEPTED_UPSTREAM)
    templates = message_templates.PEPPOL_INVOICE_REGISTRY.template_ids()
    for rule_id in WITHHELD:
        assert rule_id not in peppol.RULE_ID_BY_IMPLEMENTATION.values()
        assert "PEPPOL-INV." + rule_id not in dispatcher.IMPLEMENTATION_BINDINGS
        assert "PEPPOL-INV." + rule_id not in get_ruleset(RULESET).implementation_ids
        assert not any(rule_id in template_id for template_id in templates)
        assert not list(FIX.glob("pep_r16_" + rule_id[-5:].lower() + "_*.xml"))
    # Jamais comptées : aucun rapport ne les nomme, ni parmi les règles évaluées ni parmi les non évaluées.
    for name in (REFERENCE, "pep_r16_lot4_multi_erreurs.xml", "pep_r16_r051_devise_total_differente.xml"):
        result = _run(name, tmp_path / name)
        text = json.dumps({k: v for k, v in result.report.items() if k != "_filepath"}, ensure_ascii=False)
        assert not any(rule_id in text for rule_id in WITHHELD), name
        assert not set(WITHHELD) & set(result.trace.rule_scope.called), name
        assert result.report["portee_validation"]["regles_appelees"] == 78          # lot 5 — avant : 69 ; 38 + 40 : jamais 81
    # Motif, vérifié lorsque les deux fichiers source sont présents : aucune liste littérale du fichier CEN n'est
    # égale à la liste de l'une de ces trois règles (seuls des nombres sont comparés ici ; rien n'est affiché).
    peppol_tree, peppol_reason = _source(PEPPOL_FILE, PEPPOL_FILE_SHA256)
    cen_tree, cen_reason = _source(CEN_FILE, CEN_FILE_SHA256)
    if peppol_tree is None or cen_tree is None:
        _not_verified(record_property, "absence d'une liste CEN égale aux listes des trois règles retenues",
                      peppol_reason or cen_reason)
        return
    cen_lists = [frozenset(code for code in inner.split(" ") if code)
                 for assertion in cen_tree.iter(SCHEMATRON + "assert")
                 for inner in _re4.findall(r"contains\(\s*'( [^']* )'\s*,", assertion.get("test"))]
    assert len(cen_lists) == 25
    (p0100,) = [a for a in peppol_tree.iter(SCHEMATRON + "assert") if a.get("id") == "PEPPOL-EN16931-P0100"]
    literal = _re4.search(r"tokenize\('([^']*)'\s*,\s*'\\s'\)", p0100.get("test")).group(1)
    withheld_lists = {
        "PEPPOL-EN16931-CL007": frozenset(_peppol_variable(peppol_tree, "ISO4217")[0]),
        "PEPPOL-EN16931-CL008": frozenset(_peppol_variable(peppol_tree, "eaid")[0]),
        "PEPPOL-EN16931-P0100": frozenset(_re4.split(r"\s", literal)),
    }
    assert tuple(withheld_lists) == WITHHELD
    for rule_id, codes in withheld_lists.items():
        assert codes and all(codes != cen for cen in cen_lists), rule_id
    record_property("verifie", "aucune liste CEN n'est égale aux listes de CL007, CL008 et P0100")


def test_source_comparisons_pass_and_say_what_they_could_not_verify_without_the_source_files(
        monkeypatch, tmp_path, capsys):
    """Situation d'un clone (docs/sources_normatives/ n'est pas suivi ; le fichier Peppol n'est jamais dans le
    dépôt) : les trois comparaisons aux fichiers source passent — sans skip — et disent ce qu'elles n'ont pas
    vérifié. Un fichier présent mais d'une autre version n'est comparé à rien non plus. Les empreintes et les
    nombres de codes, eux, restent vérifiés par un test qui ne lit aucun fichier source."""
    import sys
    module = sys.modules[__name__]
    recorded = []

    def record(key, value):
        recorded.append((key, value))

    other = tmp_path / "autre_version.sch"
    other.write_bytes(b'<schema xmlns="http://purl.oclc.org/dsdl/schematron"/>')
    for path, reason in ((tmp_path / "absent.sch", "fichier absent de ce poste"),
                         (other, "fichier présent, mais ce n'est pas la version attendue (empreinte différente)")):
        monkeypatch.setattr(module, "CEN_FILE", path)
        monkeypatch.setattr(module, "PEPPOL_FILE", path)
        recorded.clear()
        test_code_lists_are_the_lists_of_the_cen_assertions_when_the_cen_file_is_present(record)
        test_code_lists_equal_the_peppol_variables_when_the_peppol_file_is_present(record)
        test_withheld_code_list_rules_are_a_closed_list_never_delivered_nor_counted(tmp_path / path.stem, record)
        assert recorded == [
            ("non_verifie", "égalité des constantes et des listes du fichier CEN : " + reason),
            ("non_verifie", "égalité des constantes et des variables du fichier Peppol : " + reason),
            ("non_verifie", "absence d'une liste CEN égale aux listes des trois règles retenues : " + reason)]
    assert capsys.readouterr().out.count("NON VERIFIE — ") == 6
    # Sans aucun fichier source, le test des empreintes passe à l'identique.
    test_code_lists_are_frozen_by_count_and_digest_and_declared_in_the_registry()


# ============================================================
# Interception par le XSD : aucune des cinq règles ; valeurs que le schéma refuse
# ============================================================

ALLOWANCE_FIXTURE = "pep_r16_cl002_code_valide.xml"
INDICATOR_LINE = "    <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
REASON_CODE_LINE = "    <cbc:AllowanceChargeReasonCode>95</cbc:AllowanceChargeReasonCode>\n"
ATTACHMENT_FIXTURE = "pep_r16_cl001_type_valide.xml"
MIME_ATTRIBUTE = ' mimeCode="application/pdf"'
TYPE_LINE = "  <cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>\n"


@pytest.mark.parametrize("source, old, new", [
    # Indicateur : seules les quatre écritures de xs:boolean passent le schéma ; un seul indicateur par élément.
    (ALLOWANCE_FIXTURE, INDICATOR_LINE, INDICATOR_LINE.replace("false", "FALSE")),
    (ALLOWANCE_FIXTURE, INDICATOR_LINE, INDICATOR_LINE.replace("false", "non")),
    (ALLOWANCE_FIXTURE, INDICATOR_LINE, INDICATOR_LINE.replace("false", "")),
    (ALLOWANCE_FIXTURE, INDICATOR_LINE, INDICATOR_LINE + INDICATOR_LINE.replace("false", "true")),
    (ALLOWANCE_FIXTURE, INDICATOR_LINE, ""),
    # Un seul code de motif par remise ou charge.
    (ALLOWANCE_FIXTURE, REASON_CODE_LINE, REASON_CODE_LINE + REASON_CODE_LINE),
    # L'attribut mimeCode est obligatoire ; le contenu de la pièce jointe est du base64.
    (ATTACHMENT_FIXTURE, MIME_ATTRIBUTE, ""),
    (ATTACHMENT_FIXTURE, ">JVBERi0xLjQK<", ">%PDF<"),
    # Un seul code de type à la racine.
    (REFERENCE, TYPE_LINE, TYPE_LINE + TYPE_LINE.replace("380", "326")),
])
def test_lot4_values_the_schema_refuses_never_reach_the_rules(monkeypatch, tmp_path, source, old, new):
    """Ce que le schéma arrête avant les règles : le document n'est pas lu, aucune règle n'est appelée. Ces cas
    bornent ce que les règles peuvent rencontrer (deux indicateurs dans le même élément, par exemple)."""
    path = _variant(tmp_path, source, old, new)
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "FAILED" and report["ruleset_used"] == [] and spies.calls == []
    assert {e["code"] for e in report["erreurs"]} == {"IRR_SYNTAX"}


def test_each_lot4_rule_adds_a_check_the_schema_does_not_make(tmp_path):
    """Le schéma ne contraint la valeur d'aucun de ces codes : le document de preuve passe le contrôle de
    structure et n'est signalé que par la règle — aucune autre règle livrée ne dit la même chose."""
    proofs = {CL002: "pep_r16_cl002_code_hors_liste.xml", CL003: "pep_r16_cl003_code_hors_liste.xml",
              CL006: "pep_r16_cl006_code_hors_liste.xml", P0112: "pep_r16_p0112_type_326_parties_francaises.xml",
              CL001: "pep_r16_cl001_type_hors_liste.xml"}
    assert tuple(proofs) == LOT4_RULE_IDS
    for rule_id, name in proofs.items():
        report = _run(name, tmp_path / rule_id).report
        assert report["xsd_status"] == "PASSED" and report["xsd_used"] == "UBL-Invoice-2.1.xsd", name
        assert _rules(report) == [rule_id], name
    assert peppol.INTERCEPTED_UPSTREAM == ("PEPPOL-EN16931-R001",)        # aucune règle du lot n'est interceptée


def test_no_fixture_of_the_previous_lots_is_changed_by_lot4():
    """Aucune fixture des lots 1 à 3 ne portait de code de motif, de code de description de période, de pièce
    jointe ni de code de type 326 ou 384 : aucune ne reçoit de violation du lot 4 (leurs attendus, vérifiés par le
    vrai pipeline, sont ceux d'avant)."""
    # R16-b, lot 5 — attendu actualisé (avant : « set(R16_FIXTURES) - set(LOT4_FIXTURES) ») : les fixtures du lot 5, postérieures,
    # n'entrent pas dans ce relevé des lots 1 à 3.
    earlier = set(R16_FIXTURES) - set(LOT4_FIXTURES) - set(LOT5_FIXTURES)
    assert len(earlier) == 34 + 37 + 44
    assert not [name for name in earlier if set(LOT4_RULE_IDS) & set(FIXTURE_VIOLATIONS[name])]
    for name in sorted(earlier):
        model = parse_ubl_invoice(str(FIX / name))
        assert model.allowance_charge_reason_codes == [] and model.period_description_codes == [], name
        assert model.embedded_documents == [], name
        assert all(code.raw_text == "380" for code in model.invoice_type_code_occurrences), name


# ============================================================
# Profondeur exacte des contextes (parser)
# ============================================================

def test_reason_codes_are_read_at_the_exact_depth_of_the_context_wherever_the_allowance_is(tmp_path):
    """Contexte « cac:AllowanceCharge[…]/cbc:AllowanceChargeReasonCode » : le code est relevé lorsqu'il est un
    ENFANT DIRECT d'un cac:AllowanceCharge, où que soit celui-ci ; jamais lorsqu'il est placé ailleurs, ni
    plus bas."""
    # Niveau document, ligne, prix, conditions de livraison, extension : chaque remise est relevée.
    places = {
        "pep_r16_cl002_code_hors_liste.xml": ("ubl:Invoice", DOCUMENT_ITEM),
        "pep_r16_cl002_remise_de_ligne.xml": ("cac:InvoiceLine", "/ubl:Invoice/cac:InvoiceLine/cac:AllowanceCharge"),
        "pep_r16_cl002_remise_de_prix.xml": ("cac:Price", "/ubl:Invoice/cac:InvoiceLine/cac:Price/cac:AllowanceCharge"),
        "pep_r16_cl002_remise_dans_conditions_de_livraison.xml": (
            "cac:DeliveryTerms", "/ubl:Invoice/cac:DeliveryTerms/cac:AllowanceCharge"),
    }
    for name, (holder, path) in places.items():
        (occurrence,) = parse_ubl_invoice(str(FIX / name)).allowance_charge_reason_codes
        assert (occurrence.holder_element, occurrence.allowance_charge_location.path) == (holder, path), name
        assert occurrence.location.path == path + "/cbc:AllowanceChargeReasonCode"
        assert occurrence.text_nodes == ["ZZZ"] and occurrence.charge_indicators == ["false"], name
    price = parse_ubl_invoice(str(FIX / "pep_r16_cl002_remise_de_prix.xml")).allowance_charge_reason_codes[0]
    assert (price.holder_parent_element, price.holder_parent_location.path) == ("cac:InvoiceLine", "/ubl:Invoice/cac:InvoiceLine")
    # Extension : la remise est relevée ; le code placé directement dans une extension, hors de toute remise, non.
    model = parse_ubl_invoice(str(FIX / "pep_r16_cl002_code_dans_extension.xml"))
    assert [(o.holder_element, o.location.path) for o in model.allowance_charge_reason_codes] == [
        ("ExtensionContent", ROOT + "/UBLExtensions/UBLExtension[1]/ExtensionContent/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode")]
    source = (FIX / "pep_r16_cl002_code_dans_extension.xml").read_text(encoding="utf-8")
    assert source.count("<cbc:AllowanceChargeReasonCode>ZZZ</cbc:AllowanceChargeReasonCode>") == 2
    # Hors schéma (parser seul) : un code placé plus bas que l'enfant direct, ou dans un autre élément, n'est pas
    # relevé ; les deux indicateurs d'un même élément sont relevés tous les deux.
    loose = _loose_document(tmp_path, (
        "  <cac:AllowanceCharge>\n"
        "    <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
        "    <cbc:ChargeIndicator>true</cbc:ChargeIndicator>\n"
        "    <cbc:AllowanceChargeReasonCode>A1</cbc:AllowanceChargeReasonCode>\n"
        "    <cac:TaxCategory>\n"
        "      <cbc:AllowanceChargeReasonCode>A2</cbc:AllowanceChargeReasonCode>\n"
        "    </cac:TaxCategory>\n"
        "  </cac:AllowanceCharge>\n"
        "  <cac:PaymentTerms>\n"
        "    <cbc:AllowanceChargeReasonCode>A3</cbc:AllowanceChargeReasonCode>\n"
        "  </cac:PaymentTerms>\n"
        "  <cbc:AllowanceChargeReasonCode>A4</cbc:AllowanceChargeReasonCode>\n"))
    assert [(o.text_nodes, o.charge_indicators) for o in loose.allowance_charge_reason_codes] == [
        (["A1"], ["false", "true"])]


def test_reason_code_values_are_read_as_the_assertions_read_them(tmp_path):
    """Code : nœuds texte un par un. Indicateur : valeur textuelle entière, telle quelle."""
    code = parse_ubl_invoice(str(FIX / "pep_r16_cl002_commentaire_dans_code.xml")).allowance_charge_reason_codes[0]
    assert code.text_nodes == ["9", "5"] and code.raw_text == "95"
    spaces = parse_ubl_invoice(str(FIX / "pep_r16_cl002_espaces_xml_autour.xml")).allowance_charge_reason_codes[0]
    assert spaces.text_nodes == ["\n       95  "]
    nbsp = parse_ubl_invoice(str(FIX / "pep_r16_cl002_espace_insecable.xml")).allowance_charge_reason_codes[0]
    assert nbsp.text_nodes == ["95\u00a0"]
    indicators = {
        "pep_r16_cl002_indicateur_0_non_vise.xml": ["0"],
        "pep_r16_cl002_indicateur_espaces_non_vise.xml": [" false "],
        "pep_r16_cl002_indicateur_commentaire_vise.xml": ["false"],          # « fal<!-- … -->se »
        "pep_r16_cl003_indicateur_1_non_vise.xml": ["1"],
        "pep_r16_cl003_code_valide.xml": ["true"],
    }
    for name, expected in indicators.items():
        (occurrence,) = parse_ubl_invoice(str(FIX / name)).allowance_charge_reason_codes
        assert occurrence.charge_indicators == expected, name
    source = (FIX / "pep_r16_cl002_indicateur_commentaire_vise.xml").read_text(encoding="utf-8")
    assert "<cbc:ChargeIndicator>fal<!-- commentaire -->se</cbc:ChargeIndicator>" in source


def test_period_description_codes_are_read_at_the_exact_depth_of_the_context(tmp_path):
    """Contexte « cac:InvoicePeriod/cbc:DescriptionCode » : enfant direct d'un cac:InvoicePeriod, où que soit
    la période ; le code d'une autre période, ou placé plus bas, n'est pas relevé."""
    root = parse_ubl_invoice(str(FIX / "pep_r16_cl006_deux_codes.xml")).period_description_codes
    assert [(o.text_nodes, o.holder_element, o.location.path) for o in root] == [
        (["3"], "ubl:Invoice", ROOT + "/cac:InvoicePeriod/cbc:DescriptionCode[1]"),
        (["99"], "ubl:Invoice", ROOT + "/cac:InvoicePeriod/cbc:DescriptionCode[2]")]
    (line,) = parse_ubl_invoice(str(FIX / "pep_r16_cl006_periode_de_ligne.xml")).period_description_codes
    assert (line.holder_element, line.holder_location.path) == ("cac:InvoiceLine", LINE)
    other = parse_ubl_invoice(str(FIX / "pep_r16_cl006_code_hors_periode_de_facturation.xml"))
    assert other.period_description_codes == []
    assert "<cbc:DescriptionCode>99</cbc:DescriptionCode>" in (
        FIX / "pep_r16_cl006_code_hors_periode_de_facturation.xml").read_text(encoding="utf-8")
    comment = parse_ubl_invoice(str(FIX / "pep_r16_cl006_commentaire_dans_code.xml")).period_description_codes[0]
    assert comment.text_nodes == ["3", "5"] and comment.raw_text == "35"
    loose = _loose_document(tmp_path, (
        "  <cac:InvoicePeriod>\n"
        "    <cbc:DescriptionCode>P1</cbc:DescriptionCode>\n"
        "    <cac:Annexe>\n"
        "      <cbc:DescriptionCode>P2</cbc:DescriptionCode>\n"
        "    </cac:Annexe>\n"
        "  </cac:InvoicePeriod>\n"
        "  <cac:Delivery>\n"
        "    <cac:PromisedDeliveryPeriod>\n"
        "      <cbc:DescriptionCode>P3</cbc:DescriptionCode>\n"
        "    </cac:PromisedDeliveryPeriod>\n"
        "    <cac:Shipment>\n"
        "      <cac:InvoicePeriod>\n"
        "        <cbc:DescriptionCode>P4</cbc:DescriptionCode>\n"
        "      </cac:InvoicePeriod>\n"
        "    </cac:Shipment>\n"
        "  </cac:Delivery>\n"
        "  <cbc:DescriptionCode>P5</cbc:DescriptionCode>\n"))
    assert [(o.text_nodes, o.holder_element) for o in loose.period_description_codes] == [
        (["P1"], "ubl:Invoice"), (["P4"], "cac:Shipment")]


def test_invoice_type_codes_and_attachments_are_read_wherever_they_are(tmp_path):
    """Contextes « cbc:InvoiceTypeCode » et « cbc:EmbeddedDocumentBinaryObject[@mimeCode] » : aucun parent
    imposé ; pour le second, l'attribut doit exister."""
    extension = parse_ubl_invoice(str(FIX / "pep_r16_p0112_type_dans_extension.xml"))
    assert [(o.raw_text, o.parent, o.location.path) for o in extension.invoice_type_code_occurrences] == [
        ("384", "ExtensionContent", EXTENSION + "/cbc:InvoiceTypeCode"), ("380", "ubl:Invoice", ROOT + "/cbc:InvoiceTypeCode")]
    assert extension.invoice_type_code == "380"                      # la donnée lue par les règles EN 16931 ne change pas
    spaces = parse_ubl_invoice(str(FIX / "pep_r16_p0112_type_326_espaces.xml")).invoice_type_code_occurrences
    assert [o.raw_text for o in spaces] == [" 326 "]
    both = parse_ubl_invoice(str(FIX / "pep_r16_cl001_piece_d_un_contrat.xml")).embedded_documents
    assert [(o.mime_code, o.holder_element, o.holder_parent_element, o.holder_ids) for o in both] == [
        ("text/plain", "cac:ContractDocumentReference", "ubl:Invoice", ["CONTRAT-7"]),
        ("image/png", "cac:AdditionalDocumentReference", "ubl:Invoice", ["PJ-1"])]
    (trailing,) = parse_ubl_invoice(str(FIX / "pep_r16_cl001_espace_apres_le_type.xml")).embedded_documents
    assert trailing.mime_code == "application/pdf "                 # attribut tel quel
    loose = _loose_document(tmp_path, (
        '  <cbc:EmbeddedDocumentBinaryObject mimeCode="a/b">AA==</cbc:EmbeddedDocumentBinaryObject>\n'
        "  <cbc:EmbeddedDocumentBinaryObject>AA==</cbc:EmbeddedDocumentBinaryObject>\n"
        "  <cac:Signature>\n"
        "    <cac:DigitalSignatureAttachment>\n"
        '      <cbc:EmbeddedDocumentBinaryObject mimeCode="">AA==</cbc:EmbeddedDocumentBinaryObject>\n'
        "    </cac:DigitalSignatureAttachment>\n"
        "    <cbc:InvoiceTypeCode>384</cbc:InvoiceTypeCode>\n"
        "  </cac:Signature>\n"))
    assert [(o.mime_code, o.holder_element) for o in loose.embedded_documents] == [("a/b", None), ("", "cac:Signature")]
    assert [(o.raw_text, o.parent) for o in loose.invoice_type_code_occurrences] == [("384", "cac:Signature")]


# ============================================================
# CL002, CL003 — some $code in $LISTE satisfies normalize-space(text()) = $code
# ============================================================

@pytest.mark.parametrize("indicators, cl002, cl003", [
    (["false"], True, False), (["true"], False, True),
    # Écritures admises par le schéma, que le prédicat (comparaison de chaînes) ne reconnaît pas.
    (["0"], False, False), (["1"], False, False), ([" false "], False, False), (["true\n"], False, False),
    # Refusées par le schéma (casse, absence).
    (["FALSE"], False, False), (["True"], False, False), ([], False, False),
    # Deux indicateurs (refusé par le schéma) : comparaison générale — il suffit d'un ; un élément capté par la
    # règle de la ligne 818 n'atteint pas celle de la ligne 823.
    (["false", "true"], True, False), (["true", "false"], True, False), (["1", "true"], False, True),
    (["0", "false"], True, False),
])
def test_reason_code_context_is_a_string_comparison_and_the_first_rule_of_the_pattern_wins(indicators, cl002, cl003):
    assert "QQQ" not in peppol.CODE_LIST_BR_CL_19 | peppol.CODE_LIST_BR_CL_20
    model = _with_reason_codes(_reason_code("QQQ", indicators))
    for rule_id, in_context in ((CL002, cl002), (CL003, cl003)):
        assert _scope_of(rule_id, model) == (EVALUATED if in_context else NOT_APPLICABLE), rule_id
        assert [e.rule_id for e in CHECKS[rule_id](model)] == ([rule_id] if in_context else []), rule_id


@pytest.mark.parametrize("rule_id, indicator, nodes, violated", [
    # CL002 — liste des motifs de remise.
    (CL002, "false", ["95"], False), (CL002, "false", ["41"], False), (CL002, "false", ["105"], False),
    (CL002, "false", ["  95\n\t"], False),            # espaces XML retirés par normalize-space
    (CL002, "false", ["ZZZ"], True),                  # code de la liste des motifs de charge
    (CL002, "false", ["QQQ"], True), (CL002, "false", ["9"], True), (CL002, "false", ["095"], True),
    (CL002, "false", ["95.0"], True), (CL002, "false", ["9 5"], True),
    (CL002, "false", ["95\u00a0"], True),             # l'espace insécable n'est pas un espace XML
    (CL002, "false", [], True),                       # élément vide : '' n'est pas un code
    (CL002, "false", ["  \n "], True),                # espaces seulement
    # CL003 — liste des motifs de charge.
    (CL003, "true", ["FC"], False), (CL003, "true", ["AA"], False), (CL003, "true", ["ZZZ"], False),
    (CL003, "true", [" FC "], False),
    (CL003, "true", ["fc"], True), (CL003, "true", ["Fc"], True),       # casse stricte
    (CL003, "true", ["95"], True),                    # code de la liste des motifs de remise
    (CL003, "true", ["QQQ"], True), (CL003, "true", ["FC\u00a0"], True), (CL003, "true", [], True),
])
def test_reason_code_is_compared_to_each_code_of_the_list_after_normalize_space(rule_id, indicator, nodes, violated):
    model = _with_reason_codes(_reason_code(nodes, [indicator]))
    assert _scope_of(rule_id, model) == EVALUATED
    errors = CHECKS[rule_id](model)
    assert len(errors) == (1 if violated else 0)
    if violated:
        (error,) = errors
        assert (error.rule_id, error.xml_tag, error.line) == (rule_id, DOCUMENT_ITEM + "/cbc:AllowanceChargeReasonCode", 69)
        assert error.code == "REJ_SEMAN" and error.expected_value is None
    # L'autre règle n'est pas concernée par ce code.
    other = CL003 if rule_id == CL002 else CL002
    assert _scope_of(other, model) == NOT_APPLICABLE and CHECKS[other](model) == []


def test_reason_code_rules_are_not_evaluable_when_a_comment_splits_a_code_of_their_context():
    """Plusieurs nœuds texte : normalize-space(text()) échoue sur une erreur de type — la règle est NON
    ÉVALUABLE pour le document, n'émet aucune violation et n'est jamais comptée comme satisfaite. Un code coupé
    qui n'est pas dans le contexte de la règle ne la concerne pas."""
    split = _reason_code(["9", "5"], ["false"])
    wrong = _reason_code("QQQ", ["false"], path=DOCUMENT_ITEM + "[2]")
    model = _with_reason_codes(wrong, split)
    assert _scope_of(CL002, model) == FRAGMENTED and CHECKS[CL002](model) == []
    assert _scope_of(CL003, model) == NOT_APPLICABLE
    # Le même code coupé, porté par une charge : c'est CL003 qui n'est pas évaluable ; CL002 juge l'autre code.
    model = _with_reason_codes(wrong, _reason_code(["F", "C"], ["true"], path=DOCUMENT_ITEM + "[2]"))
    assert _scope_of(CL003, model) == FRAGMENTED and CHECKS[CL003](model) == []
    assert _scope_of(CL002, model) == EVALUATED and len(CHECKS[CL002](model)) == 1
    # Indicateur « 0 » : le code coupé n'est dans aucun contexte.
    model = _with_reason_codes(_reason_code(["9", "5"], ["0"]))
    assert _scope_of(CL002, model) == NOT_APPLICABLE == _scope_of(CL003, model)


def test_reason_code_violations_are_reported_one_by_one_in_document_order():
    model = _with_reason_codes(
        _reason_code("QQQ", ["false"], path=DOCUMENT_ITEM + "[1]", line=69),
        _reason_code("95", ["false"], path=DOCUMENT_ITEM + "[2]", line=79),
        _reason_code("95", ["true"], path=DOCUMENT_ITEM + "[3]", line=89),
        _reason_code("FC", ["true"], path=DOCUMENT_ITEM + "[4]", line=99),
        _reason_code("WWW", ["false"], path=DOCUMENT_ITEM + "[5]", line=109))
    assert [(e.line, e.received_value) for e in CHECKS[CL002](model)] == [(69, "QQQ"), (109, "WWW")]
    assert [(e.line, e.received_value) for e in CHECKS[CL003](model)] == [(89, "95")]


@pytest.mark.parametrize("name, rule_id", [
    ("pep_r16_cl002_commentaire_dans_code.xml", CL002), ("pep_r16_cl006_commentaire_dans_code.xml", CL006)])
def test_list_rule_not_evaluable_is_published_and_never_counted_as_evaluated(tmp_path, name, rule_id):
    result = _run(name, tmp_path)
    report, summary = result.report, result.trace.rule_scope
    assert report["xsd_status"] == "PASSED" and report["erreurs"] == [] and report["code_statut"] == 250
    scope = report["portee_validation"]
    assert {"regle": rule_id, "statut": "NON_EVALUABLE", "motif": "TEXTE_FRAGMENTE", "explication": FRAGMENTED_LABEL} in (
        scope["detail_non_evaluees"])
    assert summary.not_evaluable == ((rule_id, "TEXTE_FRAGMENTE"),)
    assert rule_id in summary.called and rule_id not in summary.evaluated and rule_id not in summary.violated
    assert scope["regles_appelees"] == 78 and scope["regles_applicables"] == scope["regles_evaluees"] + 1   # lot 5 — avant : 69


def test_indicator_written_otherwise_than_false_or_true_leaves_the_code_unchecked(tmp_path):
    """Le code « ZZZ », hors de la liste des motifs de remise, n'est signalé que si l'indicateur vaut exactement
    « false ». Écrit « 0 » ou entouré d'espaces, l'indicateur place le code hors du contexte des deux règles :
    elles sont publiées non applicables, jamais satisfaites."""
    for name, rules in (("pep_r16_cl002_indicateur_0_non_vise.xml", [R043]),
                        ("pep_r16_cl002_indicateur_espaces_non_vise.xml", []),
                        ("pep_r16_cl003_indicateur_1_non_vise.xml", [R043])):
        result = _run(name, tmp_path / name)
        assert _rules(result.report) == rules, name
        details = {d["regle"]: d["statut"] for d in result.report["portee_validation"]["detail_non_evaluees"]}
        assert details[CL002] == "NON_APPLICABLE" == details[CL003], name
        assert not {CL002, CL003} & set(result.trace.rule_scope.evaluated), name
    # Indicateur coupé par un commentaire : sa valeur entière reste « false » — le code est visé, et CL002 violée,
    # alors même que R043 (qui lit les nœuds texte de l'indicateur) n'est pas évaluable.
    result = _run("pep_r16_cl002_indicateur_commentaire_vise.xml", tmp_path / "commentaire")
    assert _rules(result.report) == [CL002]
    assert (R043, "TEXTE_FRAGMENTE") in result.trace.rule_scope.not_evaluable
    assert CL002 in result.trace.rule_scope.evaluated


def test_empty_reason_code_is_reported_by_both_the_empty_element_rule_and_the_list_rule(tmp_path):
    """Un code de motif vide viole deux assertions distinctes : R008 (élément présent mais vide) et CL002 (la
    chaîne vide n'est pas un code de la liste). BR-33, test d'existence, reste satisfaite.
    R16-b, lot 5 — attendu actualisé (avant : « Ce cas n'a pas de fixture : R008 désigne l'élément par le nom de ses
    balises, que le critère de lisibilité appliqué aux fixtures n'admet pas », et le premier message était
    « L'élément « AllowanceChargeReasonCode », placé dans « AllowanceCharge », est présent mais vide. ») : R008 nomme
    désormais le code de motif par son libellé métier, et le cas a sa fixture (pep_r16_lot5_code_de_motif_vide.xml)."""
    path = _variant(tmp_path, ALLOWANCE_FIXTURE, REASON_CODE_LINE,
                    "    <cbc:AllowanceChargeReasonCode></cbc:AllowanceChargeReasonCode>\n")
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == [R008, CL002]
    assert [e["message"] for e in report["erreurs"]] == [
        "Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide.",
        "Le code de motif sans valeur de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne figure pas dans "
        "la liste des codes de motif de remise admis (UNCL 5189)."]
    assert [e.get("valeur_recue") for e in report["erreurs"]] == [None, None]


def test_list_rule_and_the_en16931_reason_rule_never_repeat_each_other(tmp_path):
    """Recouvrement. BR-33 (règle EN 16931 livrée) est un test d'existence : un code de motif hors liste, sans
    motif en toutes lettres, la satisfait ; seule CL002 le signale. Sans motif ni code, c'est BR-33 seule."""
    reason = "    <cbc:AllowanceChargeReason>Remise commerciale</cbc:AllowanceChargeReason>\n"
    path = _variant(tmp_path, "pep_r16_cl002_code_hors_liste.xml", reason, "", name="code_seul.xml")
    report = validate_document(str(path), output_dir=str(tmp_path / "a")).report
    assert _rules(report) == [CL002]
    text = (FIX / ALLOWANCE_FIXTURE).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    assert text.count(reason) == 1 == text.count(REASON_CODE_LINE)
    path = tmp_path / "ni_motif_ni_code.xml"
    path.write_bytes(text.replace(reason, "").replace(REASON_CODE_LINE, "").encode("utf-8"))
    result = validate_document(str(path), output_dir=str(tmp_path / "b"))
    assert _rules(result.report) == ["BR-33"]
    details = {d["regle"]: d["statut"] for d in result.report["portee_validation"]["detail_non_evaluees"]}
    assert details[CL002] == "NON_APPLICABLE"


# ============================================================
# CL006 — some $code in $UNCL2005 satisfies normalize-space(text()) = $code
# ============================================================

@pytest.mark.parametrize("nodes, violated", [
    (["3"], False), (["35"], False), (["432"], False), ([" 35\n"], False),
    (["99"], True), (["03"], True), (["3.0"], True), (["3 5"], True), (["35\u00a0"], True), ([], True), ([" "], True),
])
def test_cl006_compares_the_code_to_each_code_of_the_list_after_normalize_space(nodes, violated):
    model = _with_description_codes(_description_code(nodes))
    assert _scope_of(CL006, model) == EVALUATED
    errors = CHECKS[CL006](model)
    assert len(errors) == (1 if violated else 0)
    if violated:
        assert (errors[0].xml_tag, errors[0].line, errors[0].bt) == (ROOT + "/cac:InvoicePeriod/cbc:DescriptionCode", 16, "BT-8")


def test_cl006_each_code_of_each_invoice_period_is_a_context():
    model = _with_description_codes(
        _description_code("3"), _description_code("99", line=17),
        _description_code("88", holder="cac:InvoiceLine", path=LINE + "/cac:InvoicePeriod", line=93),
        _description_code("35", holder="cac:InvoiceLine", path=LINE + "/cac:InvoicePeriod", line=94))
    assert [(e.line, e.received_value, e.bt) for e in CHECKS[CL006](model)] == [(17, "99", "BT-8"), (93, "88", "")]
    # Un seul code coupé par un commentaire rend la règle non évaluable pour tout le document.
    model.period_description_codes.append(_description_code(["3", "5"], line=95))
    assert _scope_of(CL006, model) == FRAGMENTED and CHECKS[CL006](model) == []


# ============================================================
# P0112 — codes de type 326 et 384, variables $supplierCountryIsDE et $customerCountryIsDE
# ============================================================

@pytest.mark.parametrize("code, supplier, customer, violated", [
    ("326", ("FR",), ("FR",), True), ("384", ("FR",), ("FR",), True),
    ("326", ("DE",), ("DE",), False), ("384", ("DE",), ("DE",), False),
    ("326", ("DE",), ("FR",), True), ("384", ("FR",), ("DE",), True),
    # upper-case(normalize-space(…)) : casse et espaces XML du code de pays indifférents.
    ("326", ("de",), (" De\n",), False), ("326", ("DE\u00a0",), ("DE",), True),
    # Sans code de pays, la variable vaut faux.
    ("384", (), ("DE",), True), ("384", ("DE",), (), True),
    # normalize-space(.) : espaces XML autour du code de type.
    (" 326\n", ("FR",), ("FR",), True), ("\t384 ", ("FR",), ("FR",), True),
    # Tout autre code satisfait l'assertion, quels que soient les pays.
    ("380", ("FR",), ("FR",), False), ("381", ("FR",), ("FR",), False), ("3260", ("FR",), ("FR",), False),
    ("32 6", ("FR",), ("FR",), False), ("326\u00a0", ("FR",), ("FR",), False), ("", ("FR",), ("FR",), False),
])
def test_p0112_reserves_the_two_codes_to_invoices_between_german_parties(code, supplier, customer, violated):
    model = _p0112_model([code], supplier, customer)
    assert _scope_of(P0112, model) == EVALUATED
    errors = CHECKS[P0112](model)
    assert len(errors) == (1 if violated else 0)
    if violated:
        (error,) = errors
        assert (error.rule_id, error.bt, error.field_name) == (P0112, "BT-3", "Code de type de la facture")
        assert (error.xml_tag, error.line, error.received_value) == (ROOT + "/cbc:InvoiceTypeCode", 11, code.strip())


def test_p0112_each_type_code_of_the_file_is_a_context_and_the_countries_are_those_of_the_root(tmp_path):
    """Le code de type placé dans une extension est contrôlé à son tour ; les pays restent ceux des parties de la
    racine du fichier (variables globales)."""
    nested = _type_code("384", parent="ExtensionContent", path=EXTENSION + "/cbc:InvoiceTypeCode", line=10)
    model = _p0112_model([nested, "326", "380"])
    assert [(e.line, e.received_value, e.bt) for e in CHECKS[P0112](model)] == [(10, "384", ""), (11, "326", "BT-3")]
    assert CHECKS[P0112](_p0112_model([nested, "326"], ("DE",), ("DE",))) == []
    result = _run("pep_r16_p0112_type_dans_extension.xml", tmp_path)
    assert _rules(result.report) == [P0112]
    (entry,) = result.report["erreurs"]
    assert (entry["balise_xml"], entry["ligne"]) == (EXTENSION + "/cbc:InvoiceTypeCode", 10)
    # La valeur entière du code est lue : un commentaire placé à l'intérieur n'en fait pas partie.
    path = _variant(tmp_path, "pep_r16_p0112_type_326_parties_francaises.xml", ">326<", ">3<!-- commentaire -->26<")
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["xsd_status"] == "PASSED" and _rules(report) == [P0112]


def test_p0112_not_evaluable_states():
    # Plusieurs codes de pays (refusé par le schéma) : normalize-space reçoit plusieurs éléments — erreur de type,
    # dès qu'un code de type consulte les variables.
    for supplier, customer in ((("FR", "DE"), ("DE",)), (("DE",), ("DE", "DE"))):
        model = _p0112_model(["326"], supplier, customer)
        assert _scope_of(P0112, model) == MULTIPLE_VALUES and CHECKS[P0112](model) == []
        # Sans code réservé, les variables ne sont pas consultées : la règle est évaluée, et satisfaite.
        model = _p0112_model(["380"], supplier, customer)
        assert _scope_of(P0112, model) == EVALUATED and CHECKS[P0112](model) == []
    # Pays non déterminés par le parser : défaillance technique, jamais un succès.
    model = _p0112_model(["326"])
    model.supplier_country_codes = None
    with pytest.raises(ValueError) as error:
        CHECKS[P0112](model)
    assert str(error.value) == "SUPPLIER_COUNTRY_CODES_UNDETERMINED"


# ============================================================
# CL001 — some $code in $MIMECODE satisfies @mimeCode = $code
# ============================================================

@pytest.mark.parametrize("mime, violated", [
    ("application/pdf", False), ("image/png", False), ("image/jpeg", False), ("text/csv", False),
    ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", False),
    ("application/vnd.oasis.opendocument.spreadsheet", False),
    # Aucune normalisation : ni la casse, ni les espaces XML.
    ("Application/PDF", True), ("application/pdf ", True), (" image/png", True), ("image/png\n", True),
    ("application/xml", True), ("text/plain", True), ("image/jpg", True), ("pdf", True), ("", True),
])
def test_cl001_compares_the_attribute_as_it_is(mime, violated):
    model = _with_attachments(_attachment(mime))
    assert _scope_of(CL001, model) == EVALUATED
    errors = CHECKS[CL001](model)
    assert len(errors) == (1 if violated else 0)
    if violated:
        (error,) = errors
        assert (error.rule_id, error.bt, error.line) == (CL001, "BT-125", 18)
        assert error.xml_tag == ROOT + "/cac:AdditionalDocumentReference/cac:Attachment/cbc:EmbeddedDocumentBinaryObject/@mimeCode"


def test_cl001_each_attachment_of_the_file_is_a_context(tmp_path):
    model = _with_attachments(
        _attachment("application/pdf"), _attachment("text/plain", holder="cac:ContractDocumentReference", line=30),
        _attachment("image/gif", holder="cac:DespatchDocumentReference", line=40))
    assert [(e.line, e.received_value, e.bt) for e in CHECKS[CL001](model)] == [(30, "text/plain", ""), (40, "image/gif", "")]
    report = _run("pep_r16_cl001_piece_d_un_contrat.xml", tmp_path).report
    assert _rules(report) == [CL001] and report["erreurs"][0]["valeur_recue"] == "text/plain"


# ============================================================
# Modèle : ajout seulement ; les autres règles ne lisent aucune donnée du lot 4
# ============================================================

def test_lot4_model_extension_is_additive_and_the_existing_data_are_untouched():
    import dataclasses
    from models.ubl_invoice import UblInvoice
    blank = UblInvoice()
    assert all(getattr(blank, name) is None for name in LOT4_MODEL_FIELDS)
    # Les quatre champs du lot 4 sont les derniers champs de données du modèle (avant les métadonnées).
    names = [f.name for f in dataclasses.fields(UblInvoice)]
    start = names.index("root_customer_tax_schemes") + 1
    # R16-b, lot 5 — attendu actualisé (avant : « names[start + 4] == "syntax" » et « NEW_MODEL_FIELDS[-4:] ») : les sept champs
    # du lot 5 suivent ceux du lot 4, avant les métadonnées.
    assert tuple(names[start:start + 4]) == LOT4_MODEL_FIELDS and names[start + 4] == "document_currency_code_occurrences"
    assert NEW_MODEL_FIELDS[-11:-7] == LOT4_MODEL_FIELDS
    model = parse_ubl_invoice(str(FIX / "pep_r16_lot4_multi_erreurs.xml"))
    assert [len(getattr(model, name)) for name in LOT4_MODEL_FIELDS] == [2, 1, 1, 1]
    # Données lues par les règles EN 16931 et par les lots 1 à 3 : inchangées (valeurs écrites à la main).
    assert (model.invoice_id, model.invoice_type_code, model.issue_date) == ("FA-2026-0042", "326", "2026-03-15")
    assert [(item.charge_indicator_raw, item.reason_code, item.reasons) for item in model.all_allowance_charges] == [
        ("false", "ZZZ", ["Remise commerciale"]), ("true", "95", ["Frais de port"])]
    assert [item.charge_indicators for item in model.allowance_charge_contexts] == [["false"], ["true"]]
    assert len(model.all_periods) == 1 and (model.period.start_date, model.period.end_date) == (None, None)
    assert len(model.document_contexts) == 1 and len(model.line_contexts) == 1 and model.empty_elements == []


def test_other_rules_and_their_texts_are_the_same_with_or_without_the_lot4_data(tmp_path):
    """Ni les 38 règles EN 16931 ni les vingt-six règles Peppol des lots 1 à 3 ne lisent une donnée du lot 4 :
    mêmes violations, mêmes textes, que les listes du lot 4 soient remplies ou non."""
    earlier = [function for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS] + [
        function for _i, _r, _c, function in peppol.IMPLEMENTATIONS[:26]]
    for name in ("pep_r16_lot4_multi_erreurs.xml", "pep_r16_cl006_code_vide.xml", "pep_r16_cl002_indicateur_0_non_vise.xml",
                 "pep_r16_lot3_multi_erreurs.xml", "pep_r16_lot2_multi_erreurs.xml", "pep_r16_multi_erreurs.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        with_data = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                     for function in earlier for e in function(model)]
        for attribute in LOT4_MODEL_FIELDS:
            setattr(model, attribute, None)
        without = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                   for function in earlier for e in function(model)]
        assert with_data == without, name
        report = _run(name, tmp_path / name).report
        assert [(e["regle"], e["message"]) for e in report["erreurs"] if e["regle"] not in LOT4_RULE_IDS] == [
            (rule_id, message) for rule_id, message, _r, _x, _l in with_data], name


def test_lot4_rules_do_not_mutate_the_model():
    for name in ("pep_r16_lot4_multi_erreurs.xml", "pep_r16_cl002_commentaire_dans_code.xml",
                 "pep_r16_cl002_code_dans_extension.xml", "pep_r16_cl002_remise_de_prix.xml",
                 "pep_r16_cl006_deux_codes.xml", "pep_r16_p0112_type_dans_extension.xml",
                 "pep_r16_cl001_piece_d_un_contrat.xml", "pep_r16_cl003_casse_differente.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        before = copy.deepcopy(model)
        for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS:
            function(model)
            peppol.evaluation_scope(implementation_id, model)
        assert model == before, name


def test_charge_indicators_are_read_as_direct_children_of_the_allowance_charge(tmp_path):
    """Revue interne du lot 4. Prédicat « [cbc:ChargeIndicator = 'false'] » : seuls les cbc:ChargeIndicator ENFANTS
    DIRECTS du cac:AllowanceCharge comptent. Un indicateur placé plus bas (hors schéma : parser seul) ne fait pas
    de la charge une remise : son code de motif reste celui d'une charge."""
    loose = _loose_document(tmp_path, (
        "  <cac:AllowanceCharge>\n"
        "    <cbc:ChargeIndicator>true</cbc:ChargeIndicator>\n"
        "    <cbc:AllowanceChargeReasonCode>A1</cbc:AllowanceChargeReasonCode>\n"
        "    <cac:TaxCategory>\n"
        "      <cbc:ChargeIndicator>false</cbc:ChargeIndicator>\n"
        "    </cac:TaxCategory>\n"
        "  </cac:AllowanceCharge>\n"))
    (occurrence,) = loose.allowance_charge_reason_codes
    assert occurrence.charge_indicators == ["true"]
    assert peppol._allowance_reason_codes(loose) == [] and peppol._charge_reason_codes(loose) == [occurrence]


# ====================================================================================================
# LOT 5 — listes de codes du noyau CEN : BR-CL-01, 03, 04, 14, 16, 17, 18, 22, 23
# ====================================================================================================
# Attendus écrits à la main d'après le texte des assertions — EN16931-UBL-validation-preprocessed.sch, artefacts CEN
# 1.3.16 (EUPL 1.2), pattern « Codesmodel », lignes 1148 à 1217 —, puis confrontés au vrai pipeline. Rien ne vient de
# l'artefact Peppol. Les listes sont figées par leur nombre de codes et leur empreinte ; elles sont relues dans le
# fichier CEN lorsqu'il est présent (docs/sources_normatives/ n'est pas suivi : dans un clone, le test passe et dit
# ce qu'il n'a pas vérifié).

from models.ubl_invoice import UblCodeOccurrence  # noqa: E402

# règle -> (identifiant déclaré, constante du module, ligne de l'assertion, ligne de sa règle de contexte, nombre de
# codes, empreinte SHA-256 de l'ensemble trié). Écrit à la main ; empreintes relevées hors dépôt sur le fichier CEN.
L5_LISTS = {
    CL01: ("EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", peppol.CODE_LIST_BR_CL_01, 1150, 1149, 50,
           "1a3611972201cb6360a0f7411a71c4132db59d77c718c4f6949b295c08806547"),
    CL03: ("EN16931_1_3_16_BR_CL_03_ISO4217", peppol.CODE_LIST_BR_CL_03, 1153, 1152, 178,
           "fdd6947f4342525be1cbd6f8a578e5b95566c25062f239794dd33dbd39592c5a"),
    CL04: ("EN16931_1_3_16_BR_CL_04_ISO4217", peppol.CODE_LIST_BR_CL_04, 1156, 1155, 178,
           "fdd6947f4342525be1cbd6f8a578e5b95566c25062f239794dd33dbd39592c5a"),
    CL14: ("EN16931_1_3_16_BR_CL_14_ISO3166", peppol.CODE_LIST_BR_CL_14, 1178, 1177, 251,
           "5bd0fbb04aeca3b44e1533361bed6cddd51e7325a3de398af2ab3ebb68062892"),
    CL16: ("EN16931_1_3_16_BR_CL_16_UNCL4461", peppol.CODE_LIST_BR_CL_16, 1184, 1183, 84,
           "8c4570105ad878267d1f645317638d7cd33bf98ed0d2ccefc89b25334f16ad37"),
    CL17: ("EN16931_1_3_16_BR_CL_17_UNCL5305", peppol.CODE_LIST_BR_CL_17, 1187, 1186, 10,
           "a5b43e45c93bfbc75050704d5b9f5517049a52db0f3f3089061b05bc011e96a0"),
    CL18: ("EN16931_1_3_16_BR_CL_18_UNCL5305", peppol.CODE_LIST_BR_CL_18, 1190, 1189, 10,
           "a5b43e45c93bfbc75050704d5b9f5517049a52db0f3f3089061b05bc011e96a0"),
    CL22: ("EN16931_1_3_16_BR_CL_22_VATEX", peppol.CODE_LIST_BR_CL_22, 1202, 1201, 88,
           "4d0dca0f58203318698e9c49ed5015452b1598b45d9eefda0c9d538efdbbdb23"),
    CL23: ("EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21", peppol.CODE_LIST_BR_CL_23, 1205, 1204, 2162,
           "3847fd1bdbb74b8d0891703a5a602ebfa8408373a9554b9486093cd1267838b3"),
}
# Empreinte de la liste des types d'avoir (seconde branche de BR-CL-01, 13 codes) : elle n'est pas livrée.
L5_CREDIT_NOTE_TYPES_DIGEST = "05886b62fd3b5ded9bdde038a0dc2aa4bc47f576d3b7641dfaffe6b9ffb96ff4"
# Contextes des neuf règles (recopiés à la main du fichier CEN).
L5_CONTEXTS = {
    CL01: "cbc:InvoiceTypeCode | cbc:CreditNoteTypeCode",
    CL03: ("cbc:Amount | cbc:BaseAmount | cbc:PriceAmount | cbc:TaxAmount | cbc:TaxableAmount | cbc:LineExtensionAmount "
           "| cbc:TaxExclusiveAmount | cbc:TaxInclusiveAmount | cbc:AllowanceTotalAmount | cbc:ChargeTotalAmount | "
           "cbc:PrepaidAmount | cbc:PayableRoundingAmount | cbc:PayableAmount"),
    CL04: "cbc:DocumentCurrencyCode",
    CL14: "cac:Country/cbc:IdentificationCode",
    CL16: "cac:PaymentMeans/cbc:PaymentMeansCode",
    CL17: "cac:TaxCategory/cbc:ID",
    CL18: "cac:ClassifiedTaxCategory/cbc:ID",
    CL22: "cbc:TaxExemptionReasonCode",
    CL23: "cbc:InvoicedQuantity[@unitCode] | cbc:BaseQuantity[@unitCode] | cbc:CreditedQuantity[@unitCode]",
}
# Forme de chaque test, la liste remplacée par « <LISTE> » (recopiée à la main du fichier CEN).
L5_SPACED = "( ( not(contains(normalize-space(.),' ')) and contains( ' <LISTE> ',concat(' ',normalize-space(.),' ') ) ) )"
L5_SHAPES = {
    CL01: ("(self::cbc:InvoiceTypeCode and ((not(contains(normalize-space(.), ' ')) and contains(' <LISTE> ', concat(' ', "
           "normalize-space(.), ' '))))) or (self::cbc:CreditNoteTypeCode and ((not(contains(normalize-space(.), ' ')) and "
           "contains(' <LISTE> ', concat(' ', normalize-space(.), ' ')))))"),
    CL03: CEN_LIST_TEST.replace("normalize-space(.)", "normalize-space(@currencyID)"),
    CL04: CEN_LIST_TEST,
    CL14: CEN_LIST_TEST,
    CL16: L5_SPACED,
    CL17: L5_SPACED,
    CL18: L5_SPACED,
    CL22: CEN_LIST_TEST.replace("concat(' ', normalize-space(.), ' ')", "concat(' ', normalize-space(upper-case(.)), ' ')"),
    CL23: CEN_LIST_TEST.replace("normalize-space(.)", "normalize-space(@unitCode)"),
}
# Sens des dix catégories de TVA : code -> (assertion CEN qui l'établit, libellé de son message). La recommandation
# de BR-CL-17 et de BR-CL-18 donne ces sens en français.
L5_CATEGORY_MEANINGS = {
    "S": ("BR-S-01", "Standard rated"), "Z": ("BR-Z-01", "Zero rated"), "E": ("BR-E-01", "Exempt from VAT"),
    "AE": ("BR-AE-01", "Reverse charge"), "K": ("BR-IC-01", "Intra-community supply"),
    "G": ("BR-G-01", "Export outside the EU"), "O": ("BR-O-01", "Not subject to VAT"), "L": ("BR-AF-01", "IGIC"),
    "M": ("BR-AG-01", "IPSI"), "B": ("BR-B-01", "Split payment"),
}
L5_CATEGORY_WORDS = {
    "S": "taux normal", "Z": "taux zéro", "E": "exonéré", "AE": "autoliquidation", "K": "livraison intracommunautaire",
    "G": "exportation hors UE", "O": "non soumis à la TVA", "L": "IGIC", "M": "IPSI", "B": "paiement scindé",
}

L5_MODEL_FIELDS = ("document_currency_code_occurrences", "country_code_occurrences", "payment_means_code_occurrences",
                   "tax_category_id_occurrences", "classified_tax_category_id_occurrences",
                   "tax_exemption_reason_code_occurrences", "unit_code_occurrences")
L5_SUPPLIER_COUNTRY = ["cac:Country", "cac:PostalAddress", "cac:Party", "cac:AccountingSupplierParty", "ubl:Invoice"]
L5_BREAKDOWN = ["cac:TaxCategory", "cac:TaxSubtotal", "cac:TaxTotal", "ubl:Invoice"]
L5_BREAKDOWN_PATH = ROOT + "/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory"
# règle -> (champ du modèle, élément, ancêtres, emplacement, code de l'état « non déterminé »)
L5_FIELDS = {
    CL04: ("document_currency_code_occurrences", "cbc:DocumentCurrencyCode", ["ubl:Invoice"],
           ROOT + "/cbc:DocumentCurrencyCode", "DOCUMENT_CURRENCY_CODE_OCCURRENCES_UNDETERMINED"),
    CL14: ("country_code_occurrences", "cbc:IdentificationCode", L5_SUPPLIER_COUNTRY,
           SUPPLIER + "/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
           "COUNTRY_CODE_OCCURRENCES_UNDETERMINED"),
    CL16: ("payment_means_code_occurrences", "cbc:PaymentMeansCode", ["cac:PaymentMeans", "ubl:Invoice"],
           ROOT + "/cac:PaymentMeans/cbc:PaymentMeansCode", "PAYMENT_MEANS_CODE_OCCURRENCES_UNDETERMINED"),
    CL17: ("tax_category_id_occurrences", "cbc:ID", L5_BREAKDOWN, L5_BREAKDOWN_PATH + "/cbc:ID",
           "TAX_CATEGORY_ID_OCCURRENCES_UNDETERMINED"),
    CL18: ("classified_tax_category_id_occurrences", "cbc:ID",
           ["cac:ClassifiedTaxCategory", "cac:Item", "cac:InvoiceLine", "ubl:Invoice"],
           INVOICE_LINE_PATH + "/cac:Item/cac:ClassifiedTaxCategory/cbc:ID",
           "CLASSIFIED_TAX_CATEGORY_ID_OCCURRENCES_UNDETERMINED"),
    CL22: ("tax_exemption_reason_code_occurrences", "cbc:TaxExemptionReasonCode", L5_BREAKDOWN,
           L5_BREAKDOWN_PATH + "/cbc:TaxExemptionReasonCode", "TAX_EXEMPTION_REASON_CODE_OCCURRENCES_UNDETERMINED"),
    CL23: ("unit_code_occurrences", "cbc:InvoicedQuantity", ["cac:InvoiceLine", "ubl:Invoice"],
           INVOICE_LINE_PATH + "/cbc:InvoicedQuantity", "UNIT_CODE_OCCURRENCES_UNDETERMINED"),
}
# Un code de chaque liste, et deux codes voisins dans l'ordre de l'assertion (écrits à la main).
L5_VALID = {CL01: "380", CL03: "EUR", CL04: "EUR", CL14: "FR", CL16: "ZZZ", CL17: "S", CL18: "AE",
            CL22: "VATEX-EU-132", CL23: "C62"}
L5_NEIGHBOURS = {CL01: "71 80", CL03: "AED AFN", CL04: "AED AFN", CL14: "1A AD", CL16: "1 2", CL17: "AE L",
                 CL18: "AE L", CL22: "VATEX-EU-79-C VATEX-EU-132", CL23: "10 11"}
NBSP5 = " "


def _l5_code(value, element, ancestors, path, line=20):
    return UblCodeOccurrence(element=element, value=value, ancestors=list(ancestors),
                             location=XmlLocation(path=path, line=line))


def _l5_model(rule_id, *values):
    """Facture de référence dont le contexte de la règle porte, à la place de ce qu'elle lit, les valeurs reçues
    (une occurrence par valeur ; None : attribut absent, pour BR-CL-03)."""
    model = _reference()
    if rule_id == CL01:
        model.invoice_type_code_occurrences = [_type_code(value) for value in values]
    elif rule_id == CL03:
        model.amount_occurrences = [
            _occurrence("240.00", "cbc:PayableAmount", "cac:LegalMonetaryTotal", ROOT + "/cac:LegalMonetaryTotal",
                        currency=value, line=84) for value in values]
    else:
        field, element, ancestors, path, _state = L5_FIELDS[rule_id]
        setattr(model, field, [_l5_code(value, element, ancestors, path) for value in values])
    return model


def _l5_cen_lists(tree, rule_id):
    """(listes de codes du test, forme du test, contexte, ligne de l'assertion, ligne de la règle) lus dans le
    fichier CEN ; BR-CL-01 porte deux listes (types de facture, types d'avoir)."""
    assertion = _cen_assertion(tree, rule_id)
    test = assertion.get("test")
    inners = _re4.findall(r"contains\(\s*'( [^']* )'\s*,", test)
    shape = test
    for inner in inners:
        shape = shape.replace(inner, " <LISTE> ")
    rule = assertion.getparent()
    return ([[code for code in inner.split(" ") if code] for inner in inners], shape, rule.get("context"),
            assertion.sourceline, rule.sourceline)


# ============================================================
# Composition du lot 5 : à la suite des lots 1 à 4
# ============================================================

def test_lot5_rules_follow_the_lot4_rules_in_the_declared_order(monkeypatch, tmp_path):
    assert LOT5_RULE_IDS == ("BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16", "BR-CL-17", "BR-CL-18",
                             "BR-CL-22", "BR-CL-23") and len(LOT_RULE_IDS) == 40
    assert peppol.IMPLEMENTATION_IDS[31:] == tuple("PEPPOL-INV." + rule_id for rule_id in LOT5_RULE_IDS)
    assert peppol.IMPLEMENTATION_IDS[:31] == tuple(
        "PEPPOL-INV." + rule for rule in LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS + LOT4_RULE_IDS)
    # Sans identifiant de couverture, comme les règles de listes du lot 4 : les couvertures métier restent huit, les
    # compléments syntaxiques neuf.
    assert [coverage for _i, _r, coverage, _f in peppol.IMPLEMENTATIONS[31:]] == [None] * 9
    assert len({c for _i, _r, c, _f in peppol.IMPLEMENTATIONS if c and c.startswith("COV-PEP-")}) == 8
    assert len([c for _i, _r, c, _f in peppol.IMPLEMENTATIONS if c and c.startswith("SYN-")]) == 9
    assert get_ruleset(RULESET).implementation_ids[31:] == peppol.IMPLEMENTATION_IDS[31:]
    assert len(LOT5_FIXTURES) == 79 and len(R16_FIXTURES) == EXPECTED_R16_FIXTURE_COUNT == 235
    spies = RuleSpies(monkeypatch)
    report = _run("pep_r16_lot5_multi_erreurs.xml", tmp_path).report
    assert spies.calls == list(inv_rules.IMPLEMENTATION_IDS) + list(LOT_IMPLEMENTATION_IDS)
    assert len(spies.calls) == 38 + 40 == len(set(spies.calls))
    # Les neuf règles du lot sortent dans l'ordre de la composition, après toutes les autres ; BR-CL-03 signale chacun
    # des neuf montants.
    assert _rules(report) == [CL01] + [CL03] * 9 + [CL04, CL14, CL16, CL17, CL18, CL22, CL23]
    assert list(dict.fromkeys(_rules(report))) == list(LOT5_RULE_IDS)
    # Provenance : le fichier de validation CEN ; les règles ne sont pas entrées dans la composition EN 16931.
    for rule_id in LOT5_RULE_IDS:
        assert peppol.SOURCE_REF_BY_IMPLEMENTATION["PEPPOL-INV." + rule_id] == peppol.CEN_SOURCE_REF
        assert rule_id not in inv_rules.RULE_ID_BY_IMPLEMENTATION.values()
        assert "EN16931-INV." + rule_id not in dispatcher.IMPLEMENTATION_BINDINGS
        assert CHECKS[rule_id].__module__ == "rules.profiles.peppol_bis_invoice"
    assert len(inv_rules.IMPLEMENTATION_IDS) == 38 and get_ruleset(EN_RULESET).code_list_refs == ()
    # Les règles de listes retenues sans livraison au lot 4 le restent.
    assert peppol.WITHHELD_CODE_LIST_RULES == WITHHELD and not set(WITHHELD) & set(LOT_RULE_IDS)


def test_lot5_rules_never_run_for_another_profile(monkeypatch, tmp_path):
    """Une facture EN 16931 ne reçoit aucune règle du lot 5 ; un avoir reçoit ses propres règles BR-CL-16 et BR-CL-18
    (autres identifiants, autres fonctions), jamais celles du module Peppol."""
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path / "en")).report
    assert report["profile_id"] == "EN16931_CORE_UBL_INVOICE" and report["ruleset_used"] == [EN_RULESET]
    assert spies.peppol_calls() == [] and len(spies.calls) == 38
    assert report["portee_validation"]["regles_appelees"] == 38
    spies.calls.clear()
    report = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report
    assert report["profile_id"] == "EN16931_CORE_UBL_CREDITNOTE" and spies.peppol_calls() == []
    assert {"EN16931-CN.BR-CL-16", "EN16931-CN.BR-CL-18"} <= set(spies.calls)
    # Le modèle d'un avoir, comme celui du service historique AIFE, est refusé par les fonctions du lot.
    for other in (parse_ubl_creditnote(str(CN_FIX / "cn_en16931_valide.xml")), parse_ubl(str(AIFE_INVOICE))):
        for rule_id in LOT5_RULE_IDS:
            with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
                CHECKS[rule_id](other)
            with pytest.raises(TypeError, match="UBL_INVOICE_MODEL_REQUIRED"):
                peppol.evaluation_scope(IMPLEMENTATION_OF[rule_id], other)


# ============================================================
# Listes de codes : listes CEN, figées par empreinte ; égalité avec les assertions
# ============================================================

def test_lot5_code_lists_are_frozen_by_count_and_digest_and_declared_in_the_registry():
    """Vérifié dans tous les cas, fichier source présent ou non : le nombre de codes et l'empreinte SHA-256 de
    l'ensemble trié de chaque liste — toute modification d'un code, dans le module, fait échouer ce test."""
    assert tuple(L5_LISTS) == LOT5_RULE_IDS
    for rule_id, (list_id, constant, _line, _context, count, digest) in L5_LISTS.items():
        assert isinstance(constant, frozenset) and len(constant) == count, rule_id
        assert _digest(constant) == digest, rule_id
        assert all(isinstance(code, str) and code and code == code.strip() and " " not in code for code in constant)
        assert peppol.CODE_LISTS[list_id] is constant and dispatcher.AVAILABLE_CODE_LISTS[list_id] is constant
        assert getattr(peppol, "CODE_LIST_" + rule_id.replace("-", "_") + "_ID") == list_id
    # Déclarées dans le ruleset et exposées par le dispatcher, à la suite des quatre listes du lot 4.
    assert tuple(peppol.CODE_LISTS)[4:] == tuple(list_id for list_id, *_rest in L5_LISTS.values())
    assert get_ruleset(RULESET).code_list_refs[4:] == tuple(peppol.CODE_LISTS)[4:]
    # Le dispatcher expose chaque identifiant une fois : les deux listes de l'avoir gardent leur place d'origine ; les
    # sept autres listes du lot 5 suivent celles du lot 4.
    exposed = dispatcher.available_code_list_ids()
    # R18, lot 5 — attendu actualisé (avant : 16 identifiants exposés ; « exposed[9:] », ces sept listes fermaient la liste) : 23 ;
    # « exposed[9:16] » — les sept listes de codes de la facture CII D16B les suivent, sous leurs propres identifiants.
    assert len(exposed) == len(set(exposed)) == 23
    assert exposed[9:16] == tuple(list_id for rule_id, (list_id, *_rest) in L5_LISTS.items() if rule_id not in (CL16, CL18))
    assert all(list_id.startswith("EN16931_CII_") for list_id in exposed[16:])
    # Ce que chaque liste contient, dit sans l'énumérer : trois lettres majuscules pour une devise, deux caractères
    # pour un pays (ce que disent les recommandations) ; les codes VATEX sont écrits en majuscules.
    assert all(len(code) == 3 and code.isalpha() and code.isupper() for code in peppol.CODE_LIST_BR_CL_03)
    assert all(len(code) == 2 and code == code.upper() for code in peppol.CODE_LIST_BR_CL_14)
    assert all(code == code.upper() and code.startswith("VATEX-") for code in peppol.CODE_LIST_BR_CL_22)
    assert all(code.isdigit() for code in peppol.CODE_LIST_BR_CL_01)
    # Une constante par règle, même lorsque deux assertions portent la même liste.
    assert peppol.CODE_LIST_BR_CL_03 == peppol.CODE_LIST_BR_CL_04 and peppol.CODE_LIST_BR_CL_03_ID != peppol.CODE_LIST_BR_CL_04_ID
    assert peppol.CODE_LIST_BR_CL_17 == peppol.CODE_LIST_BR_CL_18 and peppol.CODE_LIST_BR_CL_17_ID != peppol.CODE_LIST_BR_CL_18_ID
    # La liste des types d'avoir (seconde branche de BR-CL-01) n'est ni recopiée ni déclarée.
    assert L5_CREDIT_NOTE_TYPES_DIGEST not in {_digest(codes) for codes in peppol.CODE_LISTS.values()}
    assert all(len(codes) != 13 for codes in peppol.CODE_LISTS.values())


def test_br_cl_16_and_18_read_the_very_lists_of_the_credit_note_and_their_own_functions():
    """BR-CL-16 et BR-CL-18 existent pour l'avoir (R14). Leurs listes sont réutilisées par import — le même objet,
    sous le même identifiant, jamais une seconde copie ; leurs fonctions, elles, refusent le modèle de la facture :
    la facture Peppol a les siennes, dans le module Peppol."""
    assert peppol.CODE_LIST_BR_CL_16 is cn_rules.CODE_LIST_BR_CL_16 and peppol.CODE_LIST_BR_CL_18 is cn_rules.CODE_LIST_BR_CL_18
    assert peppol.CODE_LIST_BR_CL_16_ID == cn_rules.CODE_LIST_BR_CL_16_ID == "EN16931_1_3_16_BR_CL_16_UNCL4461"
    assert peppol.CODE_LIST_BR_CL_18_ID == cn_rules.CODE_LIST_BR_CL_18_ID == "EN16931_1_3_16_BR_CL_18_UNCL5305"
    for list_id, constant in cn_rules.CODE_LISTS.items():
        assert peppol.CODE_LISTS[list_id] is constant is dispatcher.AVAILABLE_CODE_LISTS[list_id]
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    assert "CODE_LIST_BR_CL_16: frozenset" not in source and "CODE_LIST_BR_CL_18: frozenset" not in source
    invoice = _reference()
    for function in (cn_rules.check_cn_br_cl_16, cn_rules.check_cn_br_cl_18):
        with pytest.raises(TypeError):
            function(invoice)
    assert CHECKS[CL16] is peppol.check_br_cl_16 and CHECKS[CL18] is peppol.check_br_cl_18
    # Les deux rulesets déclarent les deux listes ; chacun n'est exécutable que si elles sont disponibles.
    assert set(get_ruleset("EN16931_CORE_CREDITNOTE").code_list_refs) <= set(get_ruleset(RULESET).code_list_refs)


def test_lot5_ruleset_is_not_executable_without_each_of_its_code_lists(tmp_path):
    from rules.ruleset_resolver import resolve_rulesets
    trace = _run(REFERENCE, tmp_path).trace
    rulesets = {ruleset.ruleset_id: ruleset for ruleset in list_rulesets()}
    assert len(peppol.CODE_LISTS) == 13
    for missing in tuple(peppol.CODE_LISTS)[4:]:
        resolution = resolve_rulesets(
            profile=get_profile(PROFILE_ID), detection=trace.detection, parser_resolution=trace.parser_resolution,
            ruleset_registry=rulesets, model_type="UblInvoice",
            available_code_lists=[name for name in dispatcher.available_code_list_ids() if name != missing])
        assert RULESET not in resolution.executable_rulesets, missing


def test_lot5_code_lists_are_the_lists_of_the_cen_assertions_when_the_cen_file_is_present(record_property):
    """Relecture du fichier CEN — source dont le dépôt détient la licence (EUPL 1.2). Lorsque le fichier est présent
    et de la bonne empreinte, chaque constante est comparée, code pour code, à la liste de son assertion, lue à la
    ligne annoncée, avec son contexte et la forme de son test ; le sens des dix catégories de TVA est relu dans les
    assertions qui l'établissent. Dans un clone, le fichier est absent : cette comparaison est sans objet, et le
    test le dit ; les empreintes du test précédent restent vérifiées dans tous les cas."""
    tree, reason = _source(CEN_FILE, CEN_FILE_SHA256)
    if tree is None:
        _not_verified(record_property, "égalité des constantes du lot 5 et des listes du fichier CEN", reason)
        return
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    for rule_id, (_list_id, constant, line, context_line, count, digest) in L5_LISTS.items():
        lists, shape, context, assertion_line, rule_line = _l5_cen_lists(tree, rule_id)
        codes = lists[0]
        assert set(codes) == constant and len(codes) == count == len(set(codes)), rule_id
        assert _digest(codes) == digest, rule_id
        assert (assertion_line, rule_line) == (line, context_line), rule_id
        assert context == L5_CONTEXTS[rule_id] and shape == L5_SHAPES[rule_id], rule_id
        assert len(lists) == (2 if rule_id == CL01 else 1), rule_id
        # Le module annonce la ligne de l'assertion et celle de sa règle de contexte.
        assert f"{rule_id} (ligne {line}, contexte ligne {context_line})" in source, rule_id
    # Seconde branche de BR-CL-01 : la liste des types d'avoir, non livrée.
    credit_note_types = _l5_cen_lists(tree, CL01)[0][1]
    assert len(credit_note_types) == 13 and _digest(credit_note_types) == L5_CREDIT_NOTE_TYPES_DIGEST
    # Sens des dix catégories de TVA : l'assertion nommée porte le code dans son test et le libellé dans son message.
    assert set(L5_CATEGORY_MEANINGS) == peppol.CODE_LIST_BR_CL_17 == peppol.CODE_LIST_BR_CL_18
    for code, (assertion_id, label) in L5_CATEGORY_MEANINGS.items():
        assertion = _cen_assertion(tree, assertion_id)
        assert f"'{code}'" in assertion.get("test"), assertion_id
        assert label in " ".join("".join(assertion.itertext()).split()), assertion_id
    record_property("verifie", "constantes du lot 5 égales aux listes des assertions CEN ; sens des dix catégories de TVA")


def test_lot5_source_comparison_passes_and_says_what_it_could_not_verify_without_the_source_file(
        monkeypatch, tmp_path, capsys):
    """Situation d'un clone (docs/sources_normatives/ n'est pas suivi) : la comparaison au fichier CEN passe — sans
    skip — et dit ce qu'elle n'a pas vérifié. Un fichier présent mais d'une autre version n'est comparé à rien non
    plus. Les empreintes et les nombres de codes restent vérifiés par un test qui ne lit aucun fichier source."""
    import sys
    module = sys.modules[__name__]
    recorded = []
    other = tmp_path / "autre_version.sch"
    other.write_bytes(b'<schema xmlns="http://purl.oclc.org/dsdl/schematron"/>')
    for path, reason in ((tmp_path / "absent.sch", "fichier absent de ce poste"),
                         (other, "fichier présent, mais ce n'est pas la version attendue (empreinte différente)")):
        monkeypatch.setattr(module, "CEN_FILE", path)
        recorded.clear()
        test_lot5_code_lists_are_the_lists_of_the_cen_assertions_when_the_cen_file_is_present(
            lambda key, value: recorded.append((key, value)))
        assert recorded == [
            ("non_verifie", "égalité des constantes du lot 5 et des listes du fichier CEN : " + reason)]
    assert capsys.readouterr().out.count("NON VERIFIE — ") == 2
    test_lot5_code_lists_are_frozen_by_count_and_digest_and_declared_in_the_registry()


def test_official_expressions_of_lot5_are_quoted_to_the_letter_in_the_module():
    """Les contextes et les tests des neuf règles sont cités mot pour mot dans le module (aux espaces et aux retours à
    la ligne des commentaires près), la liste remplacée par « <liste> » — sauf la liste des dix catégories de TVA,
    citée en entier."""
    module = _re4.sub(r"[\s#]", "", Path(peppol.__file__).read_text(encoding="utf-8"))
    for rule_id in LOT5_RULE_IDS:
        assert _re4.sub(r"\s", "", L5_CONTEXTS[rule_id]) in module, rule_id
    shapes = dict(L5_SHAPES)
    shapes[CL01] = shapes[CL01].replace("<LISTE>", "<liste des types de facture>", 1).replace(
        "<LISTE>", "<liste des types d'avoir>", 1)
    shapes[CL17] = shapes[CL18] = L5_SPACED.replace("<LISTE>", "AE L M E S Z G O K B")
    for rule_id, shape in shapes.items():
        assert _re4.sub(r"\s", "", shape.replace("<LISTE>", "<liste>")) in module, rule_id


# ============================================================
# Interception par le XSD : aucune des neuf règles ; valeurs que le schéma refuse
# ============================================================

L5_PAYABLE = '    <cbc:PayableAmount currencyID="EUR">240.00</cbc:PayableAmount>\n'
L5_MEANS_CODE = "    <cbc:PaymentMeansCode>30</cbc:PaymentMeansCode>\n"
L5_LINE_CATEGORY = "      <cac:ClassifiedTaxCategory>\n        <cbc:ID>S</cbc:ID>\n"
L5_QUANTITY = '    <cbc:InvoicedQuantity unitCode="C62">2</cbc:InvoicedQuantity>\n'
L5_CURRENCY = "  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>\n"


@pytest.mark.parametrize("source, old, new", [
    # L'attribut currencyID est obligatoire sur un montant : un montant sans devise n'atteint jamais BR-CL-03.
    (REFERENCE, L5_PAYABLE, L5_PAYABLE.replace(' currencyID="EUR"', "")),
    # Un moyen de paiement porte exactement un code.
    ("pep_r16_brcl16_code_valide.xml", L5_MEANS_CODE, ""),
    ("pep_r16_brcl16_code_valide.xml", L5_MEANS_CODE, L5_MEANS_CODE + L5_MEANS_CODE),
    # Une catégorie de TVA porte au plus un code ; un seul code de type et une seule devise à la racine.
    (REFERENCE, L5_LINE_CATEGORY, L5_LINE_CATEGORY + "        <cbc:ID>S</cbc:ID>\n"),
    (REFERENCE, TYPE_LINE, TYPE_LINE + TYPE_LINE),
    (REFERENCE, L5_CURRENCY, L5_CURRENCY + L5_CURRENCY),
    # Deux attributs unitCode : document mal formé.
    (REFERENCE, L5_QUANTITY, L5_QUANTITY.replace(' unitCode="C62"', ' unitCode="C62" unitCode="C62"')),
])
def test_lot5_values_the_schema_refuses_never_reach_the_rules(monkeypatch, tmp_path, source, old, new):
    """Ce que le schéma (ou la lecture du XML) arrête avant les règles : aucune règle n'est appelée. Ces cas bornent
    ce que les règles peuvent rencontrer."""
    path = _variant(tmp_path, source, old, new)
    spies = RuleSpies(monkeypatch)
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    assert report["ruleset_used"] == [] and spies.calls == [] and report["statut"] == "REJETEE"
    if 'unitCode="C62" unitCode' in new:
        # Attribut en double : le document n'est pas du XML bien formé — arrêté avant le contrôle de structure.
        assert report["xsd_status"] == "NOT_RUN" and {e["code"] for e in report["erreurs"]} == {"IRR_XML_MALFORMED"}
    else:
        assert report["xsd_status"] == "FAILED" and {e["code"] for e in report["erreurs"]} == {"IRR_SYNTAX"}


def test_each_lot5_rule_adds_a_check_the_schema_does_not_make(tmp_path):
    """Le schéma ne contraint la valeur d'aucun de ces codes (texte libre) : le document de preuve passe le contrôle
    de structure et n'est signalé que par la règle — aucune autre règle livrée ne dit la même chose. Un attribut
    unitCode absent passe le schéma lui aussi : la quantité est alors hors du contexte de BR-CL-23."""
    proofs = {CL01: "pep_r16_brcl01_code_hors_liste.xml", CL03: "pep_r16_brcl03_total_de_comptabilisation.xml",
              CL04: "pep_r16_brcl04_extension_code_hors_liste.xml", CL14: "pep_r16_brcl14_code_hors_liste.xml",
              CL16: "pep_r16_brcl16_code_hors_liste.xml", CL17: "pep_r16_brcl17_remise_de_ligne.xml",
              CL18: "pep_r16_brcl18_ligne_dans_extension.xml", CL22: "pep_r16_brcl22_code_hors_liste.xml",
              CL23: "pep_r16_brcl23_code_hors_liste.xml"}
    assert tuple(proofs) == LOT5_RULE_IDS
    for rule_id, name in proofs.items():
        report = _run(name, tmp_path / rule_id).report
        assert report["xsd_status"] == "PASSED" and report["xsd_used"] == "UBL-Invoice-2.1.xsd", name
        assert _rules(report) == [rule_id], name
    assert peppol.INTERCEPTED_UPSTREAM == ("PEPPOL-EN16931-R001",)        # aucune règle du lot n'est interceptée
    result = _run("pep_r16_r130_quantite_sans_unite.xml", tmp_path / "sans_unite")
    assert result.report["xsd_status"] == "PASSED" and CL23 not in _rules(result.report)
    model = parse_ubl_invoice(str(FIX / "pep_r16_r130_quantite_sans_unite.xml"))
    assert [quantity.unit_code for line in model.line_contexts for quantity in line.invoiced_quantities] == [None]
    assert [(o.element, o.value) for o in model.unit_code_occurrences] == [("cbc:BaseQuantity", "C62")]
    model.unit_code_occurrences = []                                    # sans la quantité de base : plus aucun contexte
    assert peppol.evaluation_scope(IMPLEMENTATION_OF[CL23], model) == NOT_APPLICABLE


# ============================================================
# Fixtures des lots précédents dont le rapport change (XML inchangé)
# ============================================================

# fixture -> (règles avant, règles après, empreinte SHA-256 du fichier, fins de ligne neutralisées). Écrit à la main.
L5_CHANGED_FIXTURES = {
    "pep_r16_r051_devise_montant_vide.xml": ([R051], [R051, CL03], "f97c28a433ab8b595d0acfb33dcd892fa26355dfc52c623ed4abad5615c10244"),
    "pep_r16_r005_devises_vides.xml": (
        ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005, R008, R008],
        ["BR-05", "BR-CO-15"] + [R051] * 9 + [R054, R055, R005, R008, R008, CL04],
        "adce88e2a5a65c978451c9688813f1df639f458ea35b8422f6602ebb7942e833"),
    "pep_r16_r002_pays_ecrit_en_minuscules.xml": ([], [CL14], "fd2dfc2cf531a1f2eaed30ed4163aa0d37916029097153ea704be8cffb590050"),
    "pep_r16_p0112_type_384_parties_allemandes.xml": (
        [], [CL14], "da291204c78b928c80e9202af05801e676abbf7011325e4f632406f189dd5f6e"),
    "pep_r16_p0112_type_326_espace_insecable.xml": ([], [CL01], "e70d0c07e92777005dbcd02442161f1c69ebd80ecc152e9521cf35895ea0912a"),
}


def test_existing_fixtures_changed_by_lot5_are_a_closed_list(tmp_path):
    """Cinq fixtures des lots 1, 3 et 4, volontairement écrites avec un code vide ou un code écrit autrement que dans sa
    liste, reçoivent une violation du lot 5 — et rien d'autre : leurs violations d'avant sont conservées, en tête et
    dans le même ordre ; leur XML n'est pas modifié (empreinte figée). Aucune autre fixture antérieure ne change, ni
    aucune facture valide, ni aucun exemple officiel."""
    earlier = set(R16_FIXTURES) - set(LOT5_FIXTURES)
    assert len(earlier) == 34 + 37 + 44 + 41
    lot5_rules = set(LOT5_RULE_IDS)
    assert {name for name in earlier if lot5_rules & set(FIXTURE_VIOLATIONS[name])} == set(L5_CHANGED_FIXTURES)
    for name, (before, after, sha256) in L5_CHANGED_FIXTURES.items():
        assert FIXTURE_VIOLATIONS[name] == after and after[:len(before)] == before, name
        assert set(after[len(before):]) <= lot5_rules and len(after) == len(before) + 1, name
        data = (FIX / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == sha256, name
        assert _rules(_run(name, tmp_path / name).report) == after, name
    # Les factures valides de R15-b et les fixtures antérieures restantes : aucune violation du lot 5.
    for name in sorted(path.name for path in FIX.glob("pep_*.xml") if not path.name.startswith("pep_r16_")):
        report = _run(name, tmp_path / name).report
        assert not lot5_rules & set(_rules(report)), name


def test_lot5_messages_of_the_changed_fixtures_say_something_else_than_the_earlier_rules(tmp_path):
    """Recouvrements sur les fixtures existantes : la règle d'avant et la règle du lot 5 disent deux choses."""
    report = _run("pep_r16_r051_devise_montant_vide.xml", tmp_path / "a").report
    assert [(e["regle"], e["message"]) for e in report["erreurs"]] == [
        (R051, "Le montant à payer (240.00) indique une devise sans valeur, alors que la devise de la facture est EUR."),
        (CL03, "Le code de devise sans valeur indiqué pour le montant à payer (240.00) ne figure pas dans la liste des "
               "codes de devise admis (ISO 4217).")]
    report = _run("pep_r16_r005_devises_vides.xml", tmp_path / "b").report
    by_tag = [(e["regle"], e["message"]) for e in report["erreurs"]
              if e["balise_xml"] == "/ubl:Invoice/cbc:DocumentCurrencyCode"]
    assert by_tag == [
        ("BR-05", "La devise de la facture n'est pas renseignée."),
        (R008, "La devise de la facture est présente mais vide."),
        (CL04, "Le code de devise sans valeur de la facture ne figure pas dans la liste des codes de devise admis "
               "(ISO 4217).")]
    for name in ("pep_r16_r002_pays_ecrit_en_minuscules.xml", "pep_r16_p0112_type_384_parties_allemandes.xml"):
        (entry,) = _run(name, tmp_path / name).report["erreurs"]
        assert (entry["regle"], entry["valeur_recue"], entry["champ_bt"]) == (CL14, "de", "BT-40")
        assert entry["message"] == (
            "Le code de pays « de » de l'adresse du vendeur n'est pas écrit comme dans la liste ISO 3166-1 des codes de "
            "pays : majuscules et minuscules sont distinguées.")


# ============================================================
# Lecture : chaque code à la profondeur exacte de son contexte, valeur telle quelle
# ============================================================

def test_lot5_codes_are_read_at_the_exact_depth_of_each_context(tmp_path):
    """Document NON conforme au schéma, lu par le seul parser : chaque collection ne retient que les éléments que le
    contexte de sa règle désigne — parent imposé lorsque le chemin a deux niveaux, aucun parent sinon."""
    loose = _loose_document(tmp_path, (
        "  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>\n"
        "  <cac:Delivery>\n"
        "    <cbc:DocumentCurrencyCode>USD</cbc:DocumentCurrencyCode>\n"
        "    <cbc:IdentificationCode>AA</cbc:IdentificationCode>\n"
        "    <cac:Country><cbc:IdentificationCode>BB</cbc:IdentificationCode></cac:Country>\n"
        "    <cac:OriginCountry><cbc:IdentificationCode>CC</cbc:IdentificationCode></cac:OriginCountry>\n"
        "    <cac:Country><cac:Address><cbc:IdentificationCode>DD</cbc:IdentificationCode></cac:Address></cac:Country>\n"
        "    <cbc:PaymentMeansCode>1</cbc:PaymentMeansCode>\n"
        "    <cac:PaymentMeans><cbc:PaymentMeansCode>2</cbc:PaymentMeansCode>"
        "<cac:CardAccount><cbc:PaymentMeansCode>3</cbc:PaymentMeansCode></cac:CardAccount></cac:PaymentMeans>\n"
        "    <cac:TaxCategory><cbc:ID>S</cbc:ID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
        "<cbc:TaxExemptionReasonCode>E1</cbc:TaxExemptionReasonCode></cac:TaxCategory>\n"
        "    <cac:ClassifiedTaxCategory><cbc:ID>Z</cbc:ID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme>"
        "</cac:ClassifiedTaxCategory>\n"
        "    <cbc:TaxExemptionReasonCode>E2</cbc:TaxExemptionReasonCode>\n"
        "    <cbc:ID>hors categorie</cbc:ID>\n"
        '    <cbc:InvoicedQuantity unitCode="U1">1</cbc:InvoicedQuantity>\n'
        "    <cbc:InvoicedQuantity>1</cbc:InvoicedQuantity>\n"
        '    <cbc:BaseQuantity unitCode="U2">1</cbc:BaseQuantity>\n'
        '    <cbc:CreditedQuantity unitCode="U3">1</cbc:CreditedQuantity>\n'
        '    <cbc:DebitedQuantity unitCode="U4">1</cbc:DebitedQuantity>\n'
        '    <cbc:Quantity unitCode="U5">1</cbc:Quantity>\n'
        "  </cac:Delivery>\n"))

    def values(name):
        return [occurrence.value for occurrence in getattr(loose, name)]

    assert values("document_currency_code_occurrences") == ["EUR", "USD"]             # aucun parent imposé
    assert values("country_code_occurrences") == ["BB"]                               # enfant direct d'un cac:Country
    assert values("payment_means_code_occurrences") == ["2"]                          # enfant direct d'un cac:PaymentMeans
    assert values("tax_category_id_occurrences") == ["S"]                             # ni cac:TaxScheme, ni l'article
    assert values("classified_tax_category_id_occurrences") == ["Z"]
    assert values("tax_exemption_reason_code_occurrences") == ["E1", "E2"]            # aucun parent imposé
    assert values("unit_code_occurrences") == ["U1", "U2", "U3"]                      # trois noms, attribut présent
    assert [o.element for o in loose.unit_code_occurrences] == [
        "cbc:InvoicedQuantity", "cbc:BaseQuantity", "cbc:CreditedQuantity"]
    (country,) = loose.country_code_occurrences
    assert country.element == "cbc:IdentificationCode" and country.ancestors == ["cac:Country", "cac:Delivery", "ubl:Invoice"]
    assert country.location.path == "/ubl:Invoice/cac:Delivery/cac:Country[1]/cbc:IdentificationCode"
    assert loose.document_currency_code_occurrences[1].ancestors == ["cac:Delivery", "ubl:Invoice"]
    assert loose.tax_exemption_reason_code_occurrences[0].ancestors == ["cac:TaxCategory", "cac:Delivery", "ubl:Invoice"]


def test_lot5_values_are_read_as_the_assertions_read_them(tmp_path):
    """« . » lit la valeur textuelle ENTIÈRE de l'élément : un commentaire placé dans le code n'en fait pas partie et
    ne le coupe pas ; les espaces ne sont pas retirés par le parser (la règle les normalise) ; un attribut est lu tel
    quel. Un élément vide donne ''."""
    loose = _loose_document(tmp_path, (
        "  <cbc:DocumentCurrencyCode>E<!-- commentaire -->UR</cbc:DocumentCurrencyCode>\n"
        "  <cbc:DocumentCurrencyCode>\n    EUR  </cbc:DocumentCurrencyCode>\n"
        "  <cbc:DocumentCurrencyCode/>\n"
        '  <cbc:InvoicedQuantity unitCode=" C62 ">1</cbc:InvoicedQuantity>\n'
        '  <cbc:InvoicedQuantity unitCode="">1</cbc:InvoicedQuantity>\n'))
    assert [o.value for o in loose.document_currency_code_occurrences] == ["EUR", "\n    EUR  ", ""]
    assert [o.value for o in loose.unit_code_occurrences] == [" C62 ", ""]
    assert [o.raw_text for o in loose.invoice_type_code_occurrences] == []
    # Par le vrai pipeline : un code coupé par un commentaire est évalué (aucun état « non évaluable » dans ce lot).
    for name, rule_id in (("pep_r16_brcl01_commentaire_dans_code.xml", CL01),
                          ("pep_r16_brcl22_commentaire_dans_code.xml", CL22)):
        result = _run(name, tmp_path / name)
        assert result.report["erreurs"] == [] and rule_id in result.trace.rule_scope.evaluated, name
        assert result.trace.rule_scope.not_evaluable == (), name


def test_lot5_fixture_data_are_read_where_the_rules_expect_them():
    """Fixtures conformes au schéma : ce que le parser relève pour les contextes relatifs (extension, remise, autres
    adresses, ligne d'avoir)."""
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl14_autres_adresses.xml"))
    assert [(o.value, o.ancestors[1], o.location.line) for o in model.country_code_occurrences] == [
        ("FR", "cac:PostalAddress", 26), ("QQ", "cac:RegistrationAddress", 41), ("FR", "cac:PostalAddress", 58),
        ("QQ", "cac:PostalAddress", 80)]
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl16_moyen_dans_une_remise.xml"))
    (means,) = model.payment_means_code_occurrences
    assert (means.value, means.ancestors) == ("99", ["cac:PaymentMeans", "cac:AllowanceCharge", "ubl:Invoice"])
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl04_extension_code_hors_liste.xml"))
    assert [(o.value, o.ancestors[0]) for o in model.document_currency_code_occurrences] == [
        ("XXZ", "ExtensionContent"), ("EUR", "ubl:Invoice")]
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl23_ligne_d_avoir_dans_extension.xml"))
    assert [(o.element, o.value) for o in model.unit_code_occurrences] == [
        ("cbc:CreditedQuantity", "ZZZZ"), ("cbc:InvoicedQuantity", "C62")]
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl17_remise_de_ligne.xml"))
    assert [(o.value, o.ancestors[1]) for o in model.tax_category_id_occurrences] == [
        ("S", "cac:TaxSubtotal"), ("X", "cac:AllowanceCharge")]
    assert [o.value for o in model.classified_tax_category_id_occurrences] == ["S"]
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl22_code_de_l_article.xml"))
    assert [(o.value, o.ancestors[0]) for o in model.tax_exemption_reason_code_occurrences] == [
        ("VATEX-EU-132", "cac:TaxCategory"), ("VATEX-XX-1", "cac:ClassifiedTaxCategory")]


# ============================================================
# Le test commun, à la lettre
# ============================================================

@pytest.mark.parametrize("rule_id", LOT5_RULE_IDS)
def test_lot5_rule_reproduces_the_official_test_to_the_letter(rule_id):
    """not(contains(normalize-space(X), ' ')) and contains(' <liste> ', concat(' ', normalize-space(X), ' ')) :
    espaces XML normalisés ; un code qui contient encore un espace est refusé — même lorsque ses deux moitiés sont
    deux codes voisins de la liste, que le second membre, seul, trouverait ; casse stricte (sauf BR-CL-22, qui met le
    code en majuscules) ; une espace insécable n'est pas un espace XML ; une valeur vide est hors liste."""
    valid, neighbours = L5_VALID[rule_id], L5_NEIGHBOURS[rule_id]
    first, second = neighbours.split(" ")
    constant = L5_LISTS[rule_id][1]
    assert valid in constant and first in constant and second in constant
    cases = [
        (valid, False), ("\n\t  " + valid + " \r\n", False), (first, False), (second, False),
        (neighbours, True),                                 # « A B » : deux codes voisins, séparés par un espace
        (valid[:1] + " " + valid[1:], len(valid) > 1),      # espace à l'intérieur du code (aucun intérieur pour « S »)
        (valid + " " + valid, True),
        (valid + NBSP5, True), (NBSP5 + valid, True), (valid + " ", True),
        ("", True), ("   ", True), ("\n", True),
        ("QQ-HORS-LISTE", True), (valid + "X", True),
    ]
    if valid.lower() != valid:
        cases.append((valid.lower(), rule_id != CL22))      # BR-CL-22 : casse indifférente
        cases.append((" " + valid.lower() + " ", rule_id != CL22))
    if rule_id == CL03:
        cases.append((None, True))                          # attribut absent (refusé par le schéma) : lu comme ''
    for value, violated in cases:
        model = _l5_model(rule_id, value)
        errors = CHECKS[rule_id](model)
        assert bool(errors) is violated, (rule_id, value)
        assert peppol.evaluation_scope(IMPLEMENTATION_OF[rule_id], model) == EVALUATED, (rule_id, value)
        assert peppol._cen_listed(value, constant, upper_case=rule_id == CL22) is not violated, (rule_id, value)
    # Chaque élément du contexte est contrôlé ; une violation par code fautif, dans l'ordre du document.
    model = _l5_model(rule_id, valid, "QQ-1", valid, "QQ-2")
    assert [error.received_value for error in CHECKS[rule_id](model)] == ["QQ-1", "QQ-2"]
    assert all(error.rule_id == rule_id and error.code == "REJ_SEMAN" for error in CHECKS[rule_id](model))


def test_br_cl_22_compares_the_upper_cased_code_and_the_other_rules_do_not():
    """BR-CL-22 : « normalize-space(upper-case(.)) » pour l'appartenance, « normalize-space(.) » pour l'espace."""
    for value, violated in (("vatex-eu-132", False), ("Vatex-Eu-132", False), ("VATEX-EU-132", False),
                            ("  vatex-eu-132\n", False), ("vatex-eu 132", True), ("vatex-eu-132" + NBSP5, True),
                            ("VATEX-EU-", True), ("vatex", True)):
        assert bool(CHECKS[CL22](_l5_model(CL22, value))) is violated, value
    assert peppol._cen_listed("vatex-eu-132", peppol.CODE_LIST_BR_CL_22, upper_case=True)
    assert not peppol._cen_listed("vatex-eu-132", peppol.CODE_LIST_BR_CL_22)
    for rule_id, value in ((CL03, "eur"), (CL04, "Eur"), (CL14, "fr"), (CL16, "zzz"), (CL17, "s"), (CL18, "ae"),
                           (CL23, "c62")):
        assert CHECKS[rule_id](_l5_model(rule_id, value)), rule_id


@pytest.mark.parametrize("rule_id", LOT5_RULE_IDS)
def test_lot5_rule_scope_is_not_applicable_without_context_and_never_not_evaluable(rule_id):
    """Sans élément de son contexte, la règle est NON APPLICABLE — jamais comptée comme évaluée ; dès qu'elle en a
    un, elle est évaluée (aucune erreur de type possible : aucun état « non évaluable »). Une liste du modèle non
    remplie par le parser est une défaillance technique, jamais une violation."""
    implementation_id = IMPLEMENTATION_OF[rule_id]
    empty = _l5_model(rule_id)
    assert peppol.evaluation_scope(implementation_id, empty) == NOT_APPLICABLE and CHECKS[rule_id](empty) == []
    assert peppol.evaluation_scope(implementation_id, _l5_model(rule_id, "")) == EVALUATED
    field, state = {
        CL01: ("invoice_type_code_occurrences", "INVOICE_TYPE_CODE_OCCURRENCES_UNDETERMINED"),
        CL03: ("amount_occurrences", "AMOUNT_OCCURRENCES_UNDETERMINED"),
    }.get(rule_id) or (L5_FIELDS[rule_id][0], L5_FIELDS[rule_id][4])
    undetermined = _reference()
    setattr(undetermined, field, None)
    with pytest.raises(ValueError, match=state):
        CHECKS[rule_id](undetermined)
    with pytest.raises(ValueError, match=state):
        peppol.evaluation_scope(implementation_id, undetermined)


def test_lot5_not_applicable_rules_are_published_and_never_counted_as_evaluated(tmp_path):
    """Facture de référence : sans moyen de paiement et sans code de motif d'exonération, BR-CL-16 et BR-CL-22 sont
    publiées non applicables ; les sept autres règles du lot sont évaluées."""
    result = _run(REFERENCE, tmp_path)
    scope, summary = result.report["portee_validation"], result.trace.rule_scope
    details = {d["regle"]: (d["statut"], d["motif"], d["explication"]) for d in scope["detail_non_evaluees"]}
    for rule_id in (CL16, CL22):
        assert details[rule_id] == ("NON_APPLICABLE", "CONTEXTE_ABSENT", NO_CONTEXT)
        assert rule_id in summary.called and rule_id not in summary.evaluated
    assert [rule for rule in summary.evaluated if rule in LOT5_RULE_IDS] == [CL01, CL03, CL04, CL14, CL17, CL18, CL23]
    assert (scope["regles_appelees"], scope["regles_evaluees"], scope["regles_non_evaluees"]) == (78, 60, 18)
    # Avec un moyen de paiement, BR-CL-16 a un contexte ; avec un code de motif d'exonération, BR-CL-22 aussi.
    assert CL16 in _run("pep_r16_brcl16_code_valide.xml", tmp_path / "moyen").trace.rule_scope.evaluated
    assert CL22 in _run("pep_r16_brcl22_code_valide.xml", tmp_path / "motif").trace.rule_scope.evaluated


# ============================================================
# Contextes propres à chaque règle
# ============================================================

def test_br_cl_01_checks_every_invoice_type_code_and_only_the_invoice_branch(tmp_path):
    """Branche cbc:InvoiceTypeCode : chaque code de type de facture du fichier, où qu'il soit. Limite déclarée : la
    branche cbc:CreditNoteTypeCode n'est pas livrée — un tel élément, qui ne peut figurer dans une facture qu'à
    l'intérieur d'une extension, n'est pas contrôlé, et sa liste n'est pas recopiée."""
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl01_type_dans_extension.xml"))
    assert [(o.raw_text, o.parent) for o in model.invoice_type_code_occurrences] == [
        ("999", "ExtensionContent"), ("380", "ubl:Invoice")]
    (error,) = CHECKS[CL01](model)
    assert (error.xml_tag, error.line, error.bt) == (EXTENSION + "/cbc:InvoiceTypeCode", 10, "")
    # « 381 », type d'avoir, n'est pas un type de facture ; « 326 » et « 384 » en sont (P0112 les réserve aux parties
    # allemandes : autre règle, autre phrase).
    assert CHECKS[CL01](_l5_model(CL01, "381")) and not CHECKS[CL01](_l5_model(CL01, "326", "384", "380"))
    assert _rules(_run("pep_r16_p0112_type_326_parties_francaises.xml", tmp_path / "p0112").report) == [P0112]
    # cbc:CreditNoteTypeCode placé dans une extension : passe le schéma, n'est pas lu par la règle.
    path = _variant(tmp_path, "pep_r16_brcl01_type_dans_extension.xml",
                    "        <cbc:InvoiceTypeCode>999</cbc:InvoiceTypeCode>\n",
                    "        <cbc:CreditNoteTypeCode>999</cbc:CreditNoteTypeCode>\n")
    report = validate_document(str(path), output_dir=str(tmp_path / "avoir")).report
    assert report["xsd_status"] == "PASSED" and report["erreurs"] == []
    source = Path(peppol.__file__).read_text(encoding="utf-8")
    assert "Limite déclarée : la seconde branche (cbc:CreditNoteTypeCode" in source


def test_br_cl_03_checks_the_thirteen_amount_names_including_the_accounting_vat_total(tmp_path):
    """Treize noms, sans prédicat : le montant total de TVA dans la devise de comptabilisation, que R051 ne vise pas,
    est visé par BR-CL-03."""
    names = [name.strip() for name in L5_CONTEXTS[CL03].split("|")]
    assert len(names) == 13 == len(set(names)) and set(names) == peppol._BR_CL_03_ELEMENTS
    assert peppol._BR_CL_03_ELEMENTS - peppol._R051_ELEMENTS == {"cbc:TaxAmount"}
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl03_total_de_comptabilisation.xml"))
    assert len(model.amount_occurrences) == 10 == len(peppol._br_cl_03_amounts(model))
    assert len(peppol._r051_amounts(model)) == 9
    (error,) = CHECKS[CL03](model)
    assert (error.xml_tag, error.line, error.bt, error.received_value) == (
        ROOT + "/cac:TaxTotal[2]/cbc:TaxAmount/@currencyID", 83, "BT-111", "USX")
    assert CHECKS[R051](model) == []
    # Un élément de montant d'un autre nom n'est pas dans le contexte.
    other = _reference()
    other.amount_occurrences = [_occurrence("1.00", "cbc:PerUnitAmount", "cac:TaxCategory", L5_BREAKDOWN_PATH, currency="QQQ")]
    assert CHECKS[CL03](other) == [] and peppol.evaluation_scope(IMPLEMENTATION_OF[CL03], other) == NOT_APPLICABLE
    # Chacun des neuf montants est signalé, dans l'ordre du document, avec son terme métier.
    report = _run("pep_r16_brcl04_devise_hors_liste_partout.xml", tmp_path).report
    assert [(e["nom_champ"], e["champ_bt"], e["ligne"]) for e in report["erreurs"] if e["regle"] == CL03] == [
        ("Montant total de TVA", "BT-110", 68), ("Base imposable d'une ventilation de TVA", "BT-116", 70),
        ("Montant de TVA d'une ventilation", "BT-117", 71), ("Total des lignes", "BT-106", 82),
        ("Montant total hors TVA", "BT-109", 83), ("Montant total TTC", "BT-112", 84), ("Montant à payer", "BT-115", 85),
        ("Montant net", "BT-131", 90), ("Prix unitaire", "BT-146", 102)]
    assert CHECKS[R051](parse_ubl_invoice(str(FIX / "pep_r16_brcl04_devise_hors_liste_partout.xml"))) == []


def test_br_cl_17_and_18_each_read_their_own_context():
    """BR-CL-17 lit chaque cac:TaxCategory (ventilation, remise ou charge), BR-CL-18 chaque
    cac:ClassifiedTaxCategory (article) : une catégorie fautive n'est signalée que par sa règle."""
    model = _reference()
    assert [o.value for o in model.tax_category_id_occurrences] == ["S"]
    assert [o.value for o in model.classified_tax_category_id_occurrences] == ["S"]
    model.tax_category_id_occurrences[0].value = "X"
    assert [e.rule_id for e in CHECKS[CL17](model)] == [CL17] and CHECKS[CL18](model) == []
    model = _reference()
    model.classified_tax_category_id_occurrences[0].value = "X"
    assert [e.rule_id for e in CHECKS[CL18](model)] == [CL18] and CHECKS[CL17](model) == []
    for code in sorted(peppol.CODE_LIST_BR_CL_17):
        assert CHECKS[CL17](_l5_model(CL17, code)) == [] and CHECKS[CL18](_l5_model(CL18, code)) == []


def test_br_cl_23_reads_only_the_quantities_that_carry_a_unit_attribute(tmp_path):
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl23_quantite_de_base.xml"))
    assert [(o.element, o.value, o.ancestors[0]) for o in model.unit_code_occurrences] == [
        ("cbc:InvoicedQuantity", "C62", "cac:InvoiceLine"), ("cbc:BaseQuantity", "ZZZZ", "cac:Price")]
    (error,) = CHECKS[CL23](model)
    assert (error.xml_tag, error.bt) == (INVOICE_LINE_PATH + "/cac:Price/cbc:BaseQuantity/@unitCode", "BT-150")
    # Attribut présent et vide : dans le contexte, et hors liste ; BR-23 (test d'existence de l'attribut) est satisfaite.
    report = _run("pep_r16_brcl23_unite_vide.xml", tmp_path).report
    assert _rules(report) == [CL23] and report["erreurs"][0].get("valeur_recue") is None


# ============================================================
# Recouvrements : plusieurs règles, des phrases différentes
# ============================================================

def test_no_two_rules_say_the_same_sentence_about_a_lot5_fixture(tmp_path):
    """Une même donnée fautive peut déclencher plusieurs règles : dans aucun rapport des fixtures du lot, deux règles
    différentes ne publient la même phrase, ni la même recommandation pour deux constats différents du même code."""
    overlaps = 0
    for name in LOT5_FIXTURES:
        errors = _run(name, tmp_path / name).report["erreurs"]
        messages = {}
        for entry in errors:
            assert messages.setdefault(entry["message"], entry["regle"]) == entry["regle"], (name, entry["message"])
        tags = {}
        for entry in errors:
            tags.setdefault(entry["balise_xml"].split("/@")[0], set()).add(entry["regle"])
        overlaps += sum(1 for rules in tags.values() if len(rules) > 1)
    # Treize emplacements portent plusieurs règles : cinq montants (R051 et BR-CL-03), six codes vides (R008 et la
    # règle de liste ; BR-04 ou BR-09 en plus pour deux d'entre eux), la quantité de base (R130 et BR-CL-23) et le
    # code de motif vide (R008 et CL002).
    assert overlaps == 13


@pytest.mark.parametrize("name, sentences", [
    ("pep_r16_brcl03_devise_hors_liste.xml", [
        (R051, "Le montant à payer (240.00) est exprimé en EURO, alors que la devise de la facture est EUR."),
        (CL03, "Le code de devise « EURO » indiqué pour le montant à payer (240.00) ne figure pas dans la liste des codes "
               "de devise admis (ISO 4217).")]),
    ("pep_r16_brcl01_code_vide.xml", [
        ("BR-04", "Le type de document de la facture n'est pas renseigné."),
        (R008, "Le code de type de la facture est présent mais vide."),
        (CL01, "Le code de type sans valeur de la facture ne figure pas dans la liste des codes de type de facture admis "
               "(UNCL 1001).")]),
    ("pep_r16_brcl17_code_hors_liste.xml", [
        ("BR-S-01", "Des articles, remises ou charges relèvent de la catégorie de TVA « taux normal » (code S), mais le "
                    "récapitulatif de TVA de la facture ne contient aucune ventilation pour cette catégorie."),
        (CL17, "Le code de catégorie de TVA « X » de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
               "catégorie de TVA admis (UNCL 5305).")]),
    ("pep_r16_brcl23_quantite_de_base.xml", [
        (R130, "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « ZZZZ », "
               "alors que la quantité facturée est exprimée dans l'unité « C62 »."),
        (CL23, "L'unité de mesure « ZZZZ » de la quantité de base du prix unitaire de la ligne de facture n° 1 ne figure "
               "pas dans la liste des codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).")]),
    ("pep_r16_lot5_code_de_motif_vide.xml", [
        (R008, "Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide."),
        (CL002, "Le code de motif sans valeur de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne figure pas "
                "dans la liste des codes de motif de remise admis (UNCL 5189).")]),
])
def test_overlapping_rules_say_different_things(tmp_path, name, sentences):
    report = _run(name, tmp_path).report
    assert [(e["regle"], e["message"]) for e in report["erreurs"]] == sentences


def test_existence_rules_of_en16931_are_satisfied_by_a_code_out_of_its_list(tmp_path):
    """BR-04, BR-05, BR-09, BR-47, BR-32 et BR-23 sont des tests d'existence ou de contenu non vide : un code hors
    liste les satisfait — seule la règle de liste le signale. BR-S-01 et BR-S-08, elles, ne voient plus de catégorie
    « S » : elles signalent leurs propres conséquences, avec leurs propres phrases."""
    for name, rule_id in (("pep_r16_brcl01_code_hors_liste.xml", CL01), ("pep_r16_brcl14_code_hors_liste.xml", CL14),
                          ("pep_r16_brcl17_remise_de_ligne.xml", CL17), ("pep_r16_brcl23_code_hors_liste.xml", CL23),
                          ("pep_r16_brcl04_extension_code_hors_liste.xml", CL04)):
        assert _rules(_run(name, tmp_path / name).report) == [rule_id], name
    report = _run("pep_r16_brcl17_remise_document.xml", tmp_path / "remise").report
    assert _rules(report) == ["BR-S-08", CL17]                          # BR-32 (la catégorie existe) reste satisfaite
    report = _run("pep_r16_brcl17_brcl18_code_hors_liste_partout.xml", tmp_path / "partout").report
    assert _rules(report) == [CL17, CL18]
    not_evaluated = {d["regle"] for d in report["portee_validation"]["detail_non_evaluees"]}
    assert {"BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09"} <= not_evaluated


# ============================================================
# Modèle : ajout seulement ; rapports des autres profils inchangés
# ============================================================

def test_lot5_model_extension_is_additive_and_the_existing_data_are_untouched():
    import dataclasses
    from models.ubl_invoice import UblInvoice
    blank = UblInvoice()
    assert all(getattr(blank, name) is None for name in L5_MODEL_FIELDS)
    # Les sept champs du lot 5 sont les derniers champs de données du modèle (avant les métadonnées).
    names = [f.name for f in dataclasses.fields(UblInvoice)]
    start = names.index("embedded_documents") + 1
    assert tuple(names[start:start + 7]) == L5_MODEL_FIELDS and names[start + 7] == "syntax"
    assert NEW_MODEL_FIELDS[-7:] == L5_MODEL_FIELDS
    assert [f.name for f in dataclasses.fields(UblCodeOccurrence)] == ["element", "value", "ancestors", "location"]
    assert UblCodeOccurrence() == UblCodeOccurrence(element="", value="", ancestors=[], location=None)
    model = parse_ubl_invoice(str(FIX / "pep_r16_lot5_multi_erreurs.xml"))
    assert [len(getattr(model, name)) for name in L5_MODEL_FIELDS] == [1, 2, 1, 1, 1, 1, 1]
    # Données lues par les règles EN 16931 et par les lots 1 à 4 : inchangées (valeurs écrites à la main).
    assert (model.invoice_id, model.invoice_type_code, model.document_currency_code) == ("FA-2026-0042", "999", "EUX")
    assert [(m.code_raw, m.payee_account_present) for m in model.payment_means] == [("99", False)]
    assert [(c.code, c.scheme) for c in model.tax_category_codes] == [("X", "VAT")]
    assert model.lines[0].invoiced_quantity.unit_code == "ZZZZ" and model.seller.country_code == "XX"
    assert len(model.amount_occurrences) == 9 and [o.raw_text for o in model.invoice_type_code_occurrences] == ["999"]
    assert len(model.document_contexts) == 1 and len(model.line_contexts) == 1 and model.empty_elements == []


def test_other_rules_and_their_texts_are_the_same_with_or_without_the_lot5_data(tmp_path):
    """Ni les 38 règles EN 16931 ni les trente et une règles Peppol des lots 1 à 4 ne lisent une donnée du lot 5 :
    mêmes violations, mêmes textes, que les listes du lot 5 soient remplies ou non — y compris R008, dont les
    nouveaux libellés ne lisent que les éléments vides déjà relevés."""
    earlier = [function for _i, _r, _c, function in inv_rules.IMPLEMENTATIONS] + [
        function for _i, _r, _c, function in peppol.IMPLEMENTATIONS[:31]]
    for name in ("pep_r16_lot5_multi_erreurs.xml", "pep_r16_lot5_code_de_motif_vide.xml", "pep_r16_brcl14_code_vide.xml",
                 "pep_r16_brcl17_code_vide.xml", "pep_r16_brcl03_devise_hors_liste.xml", "pep_r16_r005_devises_vides.xml",
                 "pep_r16_lot4_multi_erreurs.xml", "pep_r16_lot3_multi_erreurs.xml", "pep_r16_multi_erreurs.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        with_data = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                     for function in earlier for e in function(model)]
        for attribute in L5_MODEL_FIELDS:
            setattr(model, attribute, None)
        without = [(e.rule_id, e.message, e.recommendation, e.xml_tag, e.line)
                   for function in earlier for e in function(model)]
        assert with_data == without, name
        report = _run(name, tmp_path / name).report
        assert [(e["regle"], e["message"]) for e in report["erreurs"] if e["regle"] not in LOT5_RULE_IDS] == [
            (rule_id, message) for rule_id, message, _r, _x, _l in with_data], name


def test_lot5_rules_do_not_mutate_the_model():
    for name in ("pep_r16_lot5_multi_erreurs.xml", "pep_r16_brcl14_autres_adresses.xml",
                 "pep_r16_brcl16_moyen_dans_une_remise.xml", "pep_r16_brcl17_remise_document.xml",
                 "pep_r16_brcl18_ligne_dans_extension.xml", "pep_r16_brcl22_code_de_l_article.xml",
                 "pep_r16_brcl23_ligne_d_avoir_dans_extension.xml", "pep_r16_brcl04_casse_differente_partout.xml"):
        model = parse_ubl_invoice(str(FIX / name))
        before = copy.deepcopy(model)
        for implementation_id, _rule_id, _coverage, function in peppol.IMPLEMENTATIONS[31:]:
            function(model)
            peppol.evaluation_scope(implementation_id, model)
        assert model == before, name


def test_lot5_reports_of_the_other_profiles_do_not_change(monkeypatch, tmp_path):
    """Facture AIFE (service historique et moteur), avoir et facture EN 16931 : aucune règle Peppol, aucun texte
    Peppol ; le bloc de portée de l'avoir et de la facture EN 16931 garde ses compteurs."""
    spies = RuleSpies(monkeypatch)
    aife = validate_invoice(str(AIFE_INVOICE), output_dir=str(tmp_path / "aife"))
    assert "portee_validation" not in aife and spies.peppol_calls() == []
    assert len(spies.calls) == 19
    engine = validate_document(str(AIFE_INVOICE), output_dir=str(tmp_path / "moteur")).report
    assert RULESET not in engine["ruleset_used"] and engine["profile_id"] != PROFILE_ID and spies.peppol_calls() == []
    credit_note = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report
    invoice = validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path / "en")).report
    assert credit_note["portee_validation"]["regles_appelees"] == 30
    assert invoice["portee_validation"]["regles_appelees"] == 38
    assert spies.peppol_calls() == []
