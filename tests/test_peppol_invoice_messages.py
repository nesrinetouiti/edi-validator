# -*- coding: utf-8 -*-
"""R16-b, lots 1 à 5 — messages et recommandations des règles Peppol de la facture.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les règles Peppol livrées (ruleset PEPPOL_BIS_INVOICE : dix règles
au lot 1, sept au lot 2 — remises, charges et lignes). Même
critère anti-artefacts que pour l'avoir et la facture EN 16931 : français
courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin
XML, aucun marqueur de template dans le texte affiché. Les identifiants restent
publiés dans leurs champs techniques.

La table RULE_MESSAGES a été écrite à la main, d'après les textes convenus pour
ces règles, puis confrontée au vrai pipeline et relue ligne à ligne ; elle
n'est jamais régénérée pour faire passer un test. Chaque formulation du
registre Peppol y figure au moins une fois.

R16-b, lot 3 — neuf compléments syntaxiques s'ajoutent (treize gabarits). Un complément
reste un message lisible par un non-informaticien : la donnée est désignée par son
libellé métier ; le nom d'une balise n'apparaît, entre guillemets et sans préfixe, que
pour un élément que le projet ne sait pas nommer. Les attendus qui photographiaient le
lot 2 (17 règles, 16 avec message, 25 gabarits) valent désormais 26, 25 et 38 ; chaque
ligne modifiée porte la mention « lot 3 ».

R16-b, lot 4 — cinq règles de listes de codes s'ajoutent (neuf gabarits). Le message cite le
code lu et nomme la liste à laquelle il doit appartenir ; la recommandation renvoie à cette
liste, sans proposer un code au hasard : une liste longue est nommée, les deux listes courtes
(trois codes de date d'exigibilité de la TVA, six formats de pièce jointe) sont données en
entier, pour que le lecteur puisse corriger sans chercher ailleurs. Les attendus qui photographiaient le lot 3 (26
règles, 25 avec message, 38 gabarits) valent désormais 31, 30 et 47 ; chaque ligne modifiée
porte la mention « lot 4 ».

R16-b, lot 5 — neuf règles de listes de codes du noyau CEN s'ajoutent (dix-huit gabarits). Mêmes principes qu'au
lot 4 : le message cite le code lu, dit de quelle donnée il s'agit et nomme la liste en clair ; les listes longues
sont nommées, jamais énumérées ; la liste des dix catégories de TVA est donnée en entier, avec le sens de chaque
code. Les attendus qui photographiaient le lot 4 (31 règles, 30 avec message, 47 gabarits) valent désormais 40, 39
et 65 ; chaque ligne modifiée porte la mention « lot 5 ». R008 nomme désormais par leur libellé métier les éléments
de code que le projet sait nommer sans ambiguïté (aucun texte déjà figé pour une fixture antérieure ne change).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import messages.message_templates as mt
from models.credit_note import XmlLocation
from models.ubl_invoice import (
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblDateOccurrence,
    UblDocumentContext,
    UblEmptyElement,
    UblLineContext,
    UblLineDocumentReference,
    UblPartyTaxSchemeValues,
    UblPriceBaseQuantity,
    UblQuantityOccurrence,
    UblTaxTotalOccurrence,
)
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.validator import validate_document
from rules.profiles import peppol_bis_invoice as peppol
from tests.test_creditnote_messages import assert_reads_like_plain_french

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
EN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
REFERENCE = "pep_valide_processus_01.xml"

R003, R010, R020 = "PEPPOL-EN16931-R003", "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R020"
R051, R053, R054 = "PEPPOL-EN16931-R051", "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054"
R055, R005 = "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005"
R007, R004 = "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004"
R040, R041, R042, R043 = ("PEPPOL-EN16931-R040", "PEPPOL-EN16931-R041", "PEPPOL-EN16931-R042",
                          "PEPPOL-EN16931-R043")
R120, R121, R130 = "PEPPOL-EN16931-R120", "PEPPOL-EN16931-R121", "PEPPOL-EN16931-R130"
# R16-b, lot 2 — attendu actualisé (avant : les dix règles du lot 1) : les sept règles du lot 2 suivent.
LOT2_RULE_IDS = (R040, R041, R042, R043, R120, R121, R130)
# R16-b, lot 3 — attendu actualisé (avant : les dix-sept règles des lots 1 et 2) : les neuf compléments syntaxiques suivent.
F001, R008, R002 = "PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002"
R100, R101 = "PEPPOL-EN16931-R100", "PEPPOL-EN16931-R101"
DT01, SR12, SR18, SR48 = "UBL-DT-01", "UBL-SR-12", "UBL-SR-18", "UBL-SR-48"
LOT3_RULE_IDS = (F001, R008, R002, R100, R101, DT01, SR12, SR18, SR48)
# R16-b, lot 4 — attendu actualisé (avant : les vingt-six règles des lots 1 à 3) : les cinq règles de listes de codes suivent.
CL002, CL003, CL006 = "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL006"
P0112, CL001 = "PEPPOL-EN16931-P0112", "PEPPOL-EN16931-CL001"
LOT4_RULE_IDS = (CL002, CL003, CL006, P0112, CL001)
# R16-b, lot 5 — attendu actualisé (avant : les trente et une règles des lots 1 à 4) : les neuf règles de listes de codes du
# noyau CEN suivent.
CL01, CL03, CL04, CL14, CL16 = "BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16"
CL17, CL18, CL22, CL23 = "BR-CL-17", "BR-CL-18", "BR-CL-22", "BR-CL-23"
LOT5_RULE_IDS = (CL01, CL03, CL04, CL14, CL16, CL17, CL18, CL22, CL23)
LOT_RULE_IDS = ((R007, R004, R003, R010, R020, R051, R053, R054, R055, R005) + LOT2_RULE_IDS + LOT3_RULE_IDS
                + LOT4_RULE_IDS + LOT5_RULE_IDS)
# R004 n'émet jamais de violation (elle peut seulement être non évaluable) : elle n'a ni message ni gabarit.
RULES_WITH_MESSAGES = tuple(rule for rule in LOT_RULE_IDS if rule != R004)
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in peppol.IMPLEMENTATIONS}

# Recommandations exactes, une par formulation (écrites une fois ; les messages sont en toutes lettres dans la
# table).
ADVICE_REFERENCE = ("Indiquez la référence communiquée par l'acheteur ou, à défaut, la référence de son bon de "
                    "commande, puis relancez la validation.")
ADVICE_BUYER_ADDRESS = ("Indiquez l'adresse électronique de l'acheteur, c'est-à-dire l'identifiant sous lequel il "
                        "reçoit ses factures électroniques, puis relancez la validation.")
ADVICE_SELLER_ADDRESS = ("Indiquez l'adresse électronique du vendeur, c'est-à-dire l'identifiant sous lequel il "
                         "échange ses documents électroniques, puis relancez la validation.")
ADVICE_CURRENCY = ("Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est "
                   "erroné, puis relancez la validation.")
ADVICE_DOCUMENT_CURRENCY = ("Indiquez le code de la devise dans laquelle la facture est établie, puis relancez la "
                            "validation.")
ADVICE_WRITING = "Écrivez les codes de devise sans espace ni retour à la ligne, puis relancez la validation."
ADVICE_ADD_TOTAL = ("Ajoutez le total de TVA de la facture avec ses ventilations (base imposable, montant de TVA, "
                    "catégorie et taux), puis relancez la validation.")
ADVICE_ADD_TOTAL_NESTED = ("Ajoutez le total de TVA de ce document avec ses ventilations (base imposable, montant "
                           "de TVA, catégorie et taux), puis relancez la validation.")
ADVICE_GROUP = "Regroupez toutes les ventilations de TVA dans un seul total de TVA, puis relancez la validation."
ADVICE_ADD_ACCOUNTING_TOTAL = (
    "Ajoutez un total de TVA sans ventilation, exprimé dans la devise de comptabilisation, ou retirez cette devise "
    "si la TVA n'est pas comptabilisée dans une autre devise, puis relancez la validation.")
ADVICE_KEEP_ONE = ("Conservez un seul total de TVA sans ventilation, celui qui est exprimé dans la devise de "
                   "comptabilisation, puis relancez la validation.")
ADVICE_NO_ACCOUNTING_CURRENCY = (
    "Si la TVA est comptabilisée dans une autre devise, indiquez cette devise ; sinon, retirez tout total de TVA "
    "sans ventilation ou complétez-le avec ses ventilations. Relancez ensuite la validation.")
ADVICE_SIGN = ("Vérifiez le signe de ces deux montants, puis corrigez celui qui est erroné. Relancez ensuite la "
               "validation.")
ADVICE_SIGN_OPERAND = (
    "Vérifiez la devise indiquée pour chaque total de TVA, ainsi que la devise de la facture et la devise de "
    "comptabilisation, puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_SAME_CURRENCY = (
    "Indiquez une devise de comptabilisation différente de la devise de la facture ou, si la TVA est comptabilisée "
    "dans cette même devise, retirez la devise de comptabilisation, puis relancez la validation.")
ADVICE_EMPTY_CURRENCIES = (
    "Renseignez le code de la devise de la facture, puis indiquez une devise de comptabilisation différente ou "
    "retirez-la si la TVA est comptabilisée dans la devise de la facture. Relancez ensuite la validation.")

# ---- Lot 2 : recommandations exactes
ADVICE_ITEM_AMOUNT = ("Vérifiez le montant, le montant de base et le pourcentage de cette remise, puis corrigez la "
                      "donnée erronée. Relancez ensuite la validation.")
ADVICE_CHARGE_AMOUNT = ADVICE_ITEM_AMOUNT.replace("cette remise", "cette charge")
ADVICE_ADD_BASE = "Indiquez le montant de base de cette remise, ou retirez son pourcentage, puis relancez la validation."
ADVICE_ADD_PERCENT = ("Indiquez le pourcentage de cette remise, ou retirez son montant de base, puis relancez la "
                      "validation.")
ADVICE_ADD_PERCENT_CHARGE = ADVICE_ADD_PERCENT.replace("cette remise", "cette charge")
ADVICE_INDICATOR = ("Écrivez « true » s'il s'agit d'une charge ou « false » s'il s'agit d'une remise, puis relancez la "
                    "validation.")
ADVICE_NET = ("Vérifiez la quantité, le prix unitaire, les remises et les charges de cette ligne, puis corrigez son "
              "montant net ou la donnée erronée. Relancez ensuite la validation.")
ADVICE_NET_INDICATOR = (
    "Écrivez « true » ou « false » dans l'indicateur de chaque remise ou charge de cette ligne : toute autre valeur "
    "l'exclut de ce calcul. Vérifiez aussi la quantité, le prix unitaire et le montant net de la ligne. Relancez "
    "ensuite la validation.")
ADVICE_BASE_QUANTITY = (
    "Indiquez la quantité à laquelle se rapporte le prix unitaire de cette ligne, ou retirez la quantité de base si "
    "le prix vaut pour une seule unité, puis relancez la validation.")
ADVICE_UNIT = ("Exprimez la quantité facturée et la quantité de base du prix unitaire dans la même unité de mesure, "
               "puis relancez la validation.")
ADVICE_UNIT_WRITING = "Écrivez les codes d'unité de mesure sans espace, puis relancez la validation."

DOCUMENT_ALLOWANCE = "remise appliquée à l'ensemble de la facture (20.00 EUR)"
NET_OF_LINE_1 = "Le montant net ({net} EUR) de la ligne de facture n° 1 ne correspond pas à la quantité ({quantity}) "
PRICE_100 = "multipliée par le prix unitaire (100.00 EUR), soit {expected} EUR."
INDICATOR_SENTENCE = ("L'indicateur qui distingue une remise d'une charge est écrit « {value} » pour la {element}, alors "
                      "que seules les valeurs « true » et « false » sont admises.")
UNIT_SENTENCE = "Sur la ligne de facture n° {line}, la quantité de base du prix unitaire est exprimée dans l'unité « {unit} », "

NO_ACCOUNTING_AMOUNT = (
    "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : aucun montant "
    "total de TVA n'est exprimé dans la devise de comptabilisation (USD).")
NO_ACCOUNTING_TOTAL = (
    "Une devise de comptabilisation de la TVA est indiquée (EUR), mais le total de TVA exprimé dans cette devise, "
    "qui se présente sans ventilation, est absent de la facture.")
SAME_CURRENCY = "La devise de comptabilisation de la TVA (EUR) est identique à la devise de la facture."

T = "peppol."
# ---- Lot 3 : phrases et recommandations communes à plusieurs lignes de la table (écrites une fois).
DATE_SENTENCE = "La date {date} n'est pas au format AAAA-MM-JJ (valeur lue : « {value} »)."
DATE_SPACES = ("La date d'émission (« 2026-03-15 ») est entourée d'espaces ou de retours à la ligne, alors qu'elle doit "
               "être écrite sous la forme AAAA-MM-JJ, sans aucun autre caractère.")
L3_ADVICE_DATE = ("Écrivez cette date sous la forme AAAA-MM-JJ (année, mois, jour), sans heure ni fuseau horaire, puis "
                  "relancez la validation.")
L3_ADVICE_DATE_SPACES = "Écrivez cette date sans espace ni retour à la ligne, puis relancez la validation."
L3_ADVICE_EMPTY = "Renseignez cet élément ou retirez-le du document, puis relancez la validation."
L3_ADVICE_NOTES = "Regroupez ces notes en une seule, puis relancez la validation."
L3_ADVICE_ONE_REFERENCE = ("Conservez une seule référence de document sur cette ligne, celle de l'objet facturé, puis "
                           "relancez la validation.")
L3_ADVICE_REFERENCE_TYPE = ("Indiquez le code 130 pour la référence qui désigne l'objet facturé, et retirez de la ligne "
                            "toute autre référence de document, puis relancez la validation.")
L3_ADVICE_DECIMALS = "Écrivez ce montant avec deux décimales au plus, puis relancez la validation."
# Lot 4 (ajout)
L4_ADVICE_ALLOWANCE = ("Indiquez un code de la liste UNCL 5189 des motifs de remise ou, si aucun ne convient, retirez "
                       "ce code et indiquez le motif de cette remise en toutes lettres, puis relancez la validation.")
L4_ADVICE_CHARGE = ("Indiquez un code de la liste UNCL 7161 des motifs de charge ou, si aucun ne convient, retirez ce "
                    "code et indiquez le motif de cette charge en toutes lettres, puis relancez la validation.")
L4_ADVICE_PERIOD = ("Indiquez l'un des trois codes admis : 3 (date d'émission de la facture), 35 (date de livraison "
                    "effective) ou 432 (date de paiement), ou retirez ce code s'il n'a pas lieu d'être, puis relancez "
                    "la validation.")
L4_ADVICE_TYPE = ("Indiquez le code de type qui correspond à ce document, ou corrigez le pays de l'adresse du vendeur "
                  "ou de l'acheteur s'il est erroné, puis relancez la validation.")
L4_ADVICE_FILE = ("Indiquez l'un des six types de fichier admis (PDF, PNG, JPEG, CSV, classeur .xlsx ou .ods), en "
                  "joignant le document dans ce format, ou retirez la pièce jointe, puis relancez la validation.")
L4_ADVICE_PDF = "Écrivez ce type de fichier exactement comme dans la liste : « application/pdf », puis relancez la validation."
L4_NOT_ALLOWANCE = " ne figure pas dans la liste des codes de motif de remise admis (UNCL 5189)."
L4_NOT_CHARGE = " ne figure pas dans la liste des codes de motif de charge admis (UNCL 7161)."
L4_NOT_PERIOD = " ne figure pas dans la liste des codes admis pour la date d'exigibilité de la TVA (UNCL 2005)."
L4_NOT_FILE = " ne figure pas dans la liste des types de fichier (types MIME) admis pour une pièce jointe."
L4_GERMAN = (" est réservé aux factures dont le vendeur et l'acheteur sont tous deux établis en Allemagne (pays du "
             "vendeur : {supplier}, pays de l'acheteur : {customer}).")
# (fixture, règle, identifiant du template, message exact, recommandation exacte)
RULE_MESSAGES = [
    # ---- R007
    ("pep_r16_r007_texte_apres_commentaire.xml", R007, T + R007,
     "L'identifiant du processus de facturation (« urn:fdc:peppol.eu:2017:poacc:billing:01:1.0x ») n'est pas l'un "
     "des identifiants de processus admis par Peppol.",
     "Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
     "facturation Peppol courante : « urn:fdc:peppol.eu:2017:poacc:billing:01:1.0 »), puis relancez la validation."),
    # ---- R003
    ("pep_r16_r003_reference_absente.xml", R003, T + R003,
     "La facture n'indique ni la référence de l'acheteur ni la référence du bon de commande.", ADVICE_REFERENCE),
    ("pep_r16_r003_document_dans_extension.xml", R003, T + R003,
     "Un document placé à l'intérieur de la facture n'indique ni la référence de l'acheteur ni la référence du bon "
     "de commande.", ADVICE_REFERENCE),
    # ---- R010 / R020
    ("pep_r16_r010_acheteur_sans_adresse.xml", R010, T + R010,
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("pep_r16_r010_partie_dans_extension.xml", R010, T + R010,
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("pep_r16_r020_vendeur_sans_adresse.xml", R020, T + R020,
     "L'adresse électronique du vendeur n'est pas indiquée.", ADVICE_SELLER_ADDRESS),
    # ---- R051
    ("pep_r16_r051_devise_total_differente.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en USD, alors que la devise de la facture est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_devise_imbriquee_differente.xml", R051, T + R051,
     "Le prix unitaire de la ligne de facture n° 1 (100.00) est exprimé en USD, alors que la devise de la facture "
     "est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_base_imposable_devise_differente.xml", R051, T + R051,
     "La base imposable d'une ventilation de TVA (200.00) est exprimée en USD, alors que la devise de la facture "
     "est EUR.", ADVICE_CURRENCY),
    ("pep_r16_r051_devise_montant_vide.xml", R051, T + R051,
     "Le montant à payer (240.00) indique une devise sans valeur, alors que la devise de la facture est EUR.",
     ADVICE_CURRENCY),
    ("pep_r16_r051_code_devise_espace.xml", R051, T + R051 + ".ecriture",
     "Le montant à payer (240.00) est exprimé en EUR, mais ce code de devise et celui de la facture ne sont pas "
     "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.",
     ADVICE_WRITING),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "Le montant total TTC (240.00) est exprimé en EUR, mais la devise de la facture n'est pas indiquée : les deux "
     "devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "La base imposable d'une ventilation de TVA (200.00) est exprimée en EUR, mais la devise de la facture n'est "
     "pas indiquée : les deux devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_r051_devise_document_absente.xml", R051, T + R051 + ".devise_absente",
     "Le montant net de la ligne de facture n° 1 (200.00) est exprimé en EUR, mais la devise de la facture n'est "
     "pas indiquée : les deux devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("pep_r16_multi_erreurs.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en USD, alors que la devise de la facture est EUR.", ADVICE_CURRENCY),
    # ---- R053
    ("pep_r16_r053_aucun_total_ventile.xml", R053, T + R053 + ".aucun",
     "La facture ne contient aucun total de TVA détaillé par ventilations, alors qu'il en faut exactement un.",
     ADVICE_ADD_TOTAL),
    ("pep_r16_r003_document_dans_extension.xml", R053, T + R053 + ".aucun",
     "Un document placé à l'intérieur de la facture ne contient aucun total de TVA détaillé par ventilations, alors "
     "qu'il en faut exactement un.", ADVICE_ADD_TOTAL_NESTED),
    ("pep_r16_r053_deux_totaux_ventiles.xml", R053, T + R053 + ".plusieurs",
     "La facture contient 2 totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul.",
     ADVICE_GROUP),
    # ---- R054
    ("pep_r16_r054_devise_sans_second_total.xml", R054, T + R054 + ".absent",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais le total de TVA exprimé dans cette devise, "
     "qui se présente sans ventilation, est absent de la facture.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r005_devise_identique.xml", R054, T + R054 + ".absent", NO_ACCOUNTING_TOTAL, ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r005_devises_vides.xml", R054, T + R054 + ".absent",
     "Une devise de comptabilisation de la TVA est indiquée, mais le total de TVA exprimé dans cette devise, qui se "
     "présente sans ventilation, est absent de la facture.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("pep_r16_r054_deux_totaux_sans_ventilation.xml", R054, T + R054 + ".plusieurs",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais la facture contient 2 totaux de TVA sans "
     "ventilation, alors qu'il n'en faut qu'un seul.", ADVICE_KEEP_ONE),
    ("pep_r16_r054_second_total_sans_devise.xml", R054, T + R054 + ".sans_devise",
     "La facture contient un total de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA "
     "n'est indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    ("pep_r16_r054_deux_totaux_sans_devise.xml", R054, T + R054 + ".sans_devise",
     "La facture contient 2 totaux de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA "
     "n'est indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    # ---- R055
    ("pep_r16_r055_signes_opposes.xml", R055, T + R055 + ".signe",
     "Le montant total de TVA (40.00 EUR) et le montant total de TVA dans la devise de comptabilisation "
     "(-38.50 USD) sont de signes opposés.", ADVICE_SIGN),
    ("pep_r16_r055_total_dans_autre_devise.xml", R055, T + R055 + ".operande", NO_ACCOUNTING_AMOUNT,
     ADVICE_SIGN_OPERAND),
    ("pep_r16_r054_devise_sans_second_total.xml", R055, T + R055 + ".operande", NO_ACCOUNTING_AMOUNT,
     ADVICE_SIGN_OPERAND),
    ("pep_r16_r005_devises_vides.xml", R055, T + R055 + ".operande",
     "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : aucun montant "
     "total de TVA n'est exprimé dans la devise de la facture, déclarée sans valeur, ni dans la devise de "
     "comptabilisation, déclarée sans valeur.", ADVICE_SIGN_OPERAND),
    # ---- R005
    ("pep_r16_r005_devise_identique.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_r005_devise_espaces.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_multi_erreurs.xml", R005, T + R005, SAME_CURRENCY, ADVICE_SAME_CURRENCY),
    ("pep_r16_r005_devises_vides.xml", R005, T + R005 + ".vide",
     "La devise de comptabilisation de la TVA est déclarée sans valeur, et la devise de la facture n'est pas "
     "renseignée non plus : elles ne sont pas différentes l'une de l'autre.", ADVICE_EMPTY_CURRENCIES),
    # ================= LOT 2 =================
    # ---- R040
    ("pep_r16_r040_montant_incoherent.xml", R040, T + R040,
     "Le montant de la " + DOCUMENT_ALLOWANCE + " ne correspond pas à 15 % de son montant de base (200.00 EUR), soit "
     "30.00 EUR.", ADVICE_ITEM_AMOUNT),
    ("pep_r16_r040_ecart_juste_au_dela.xml", R040, T + R040,
     "Le montant de la " + DOCUMENT_ALLOWANCE + " ne correspond pas à 10.0105 % de son montant de base (200.00 EUR), "
     "soit 20.021 EUR.", ADVICE_ITEM_AMOUNT),
    ("pep_r16_r040_charge_ligne_incoherente.xml", R040, T + R040,
     "Le montant de la charge de 25.00 EUR appliquée à la ligne de facture n° 1 ne correspond pas à 10 % de son "
     "montant de base (200.00 EUR), soit 20.00 EUR.", ADVICE_CHARGE_AMOUNT),
    ("pep_r16_lot2_multi_erreurs.xml", R040, T + R040,
     "Le montant de la 1re remise appliquée à l'ensemble de la facture (30.00 EUR) ne correspond pas à 10 % de son "
     "montant de base (200.00 EUR), soit 20.00 EUR.", ADVICE_ITEM_AMOUNT),
    # ---- R041
    ("pep_r16_r041_pourcentage_sans_base.xml", R041, T + R041,
     "La " + DOCUMENT_ALLOWANCE + " indique un pourcentage (10 %) sans le montant de base auquel il s'applique.",
     ADVICE_ADD_BASE),
    ("pep_r16_r043_element_capte_non_evalue.xml", R041, T + R041,
     "La " + DOCUMENT_ALLOWANCE + " indique un pourcentage (10 %) sans le montant de base auquel il s'applique.",
     ADVICE_ADD_BASE),
    ("pep_r16_r041_remise_ligne_pourcentage_sans_base.xml", R041, T + R041,
     "La remise de 20.00 EUR appliquée à la ligne de facture n° 1 indique un pourcentage (10 %) sans le montant de "
     "base auquel il s'applique.", ADVICE_ADD_BASE),
    ("pep_r16_r040_document_dans_extension.xml", R041, T + R041,
     "La remise appliquée à l'ensemble d'un document placé à l'intérieur de la facture (0.00 EUR) indique un "
     "pourcentage (10 %) sans le montant de base auquel il s'applique.", ADVICE_ADD_BASE),
    ("pep_r16_lot2_multi_erreurs.xml", R041, T + R041,
     "La 2e remise appliquée à l'ensemble de la facture (10.00 EUR) indique un pourcentage (5 %) sans le montant de "
     "base auquel il s'applique.", ADVICE_ADD_BASE),
    # ---- R042
    ("pep_r16_r042_base_sans_pourcentage.xml", R042, T + R042,
     "La " + DOCUMENT_ALLOWANCE + " indique un montant de base (200.00 EUR) sans le pourcentage qui s'y applique.",
     ADVICE_ADD_PERCENT),
    ("pep_r16_r042_capte_indicateur_non_controle.xml", R042, T + R042,
     "La " + DOCUMENT_ALLOWANCE + " indique un montant de base (200.00 EUR) sans le pourcentage qui s'y applique.",
     ADVICE_ADD_PERCENT),
    ("pep_r16_r040_document_dans_extension.xml", R042, T + R042,
     "La charge de 0.00 EUR appliquée à la ligne de facture placée à l'intérieur d'un autre élément (identifiant "
     "« A1 ») indique un montant de base (0.00 EUR) sans le pourcentage qui s'y applique.", ADVICE_ADD_PERCENT_CHARGE),
    ("pep_r16_lot2_multi_erreurs.xml", R042, T + R042,
     "La 1re charge appliquée à l'ensemble de la facture (15.00 EUR) indique un montant de base (100.00 EUR) sans le "
     "pourcentage qui s'y applique.", ADVICE_ADD_PERCENT_CHARGE),
    # ---- R043
    ("pep_r16_r043_indicateur_1.xml", R043, T + R043,
     INDICATOR_SENTENCE.format(value="1", element="charge appliquée à l'ensemble de la facture (15.00 EUR)"),
     ADVICE_INDICATOR),
    ("pep_r16_r043_element_capte_non_evalue.xml", R043, T + R043,
     INDICATOR_SENTENCE.format(value="1", element="charge appliquée à l'ensemble de la facture (15.00 EUR)"),
     ADVICE_INDICATOR),
    ("pep_r16_r043_indicateur_0.xml", R043, T + R043,
     INDICATOR_SENTENCE.format(value="0", element=DOCUMENT_ALLOWANCE), ADVICE_INDICATOR),
    ("pep_r16_r120_indicateur_1_non_compte.xml", R043, T + R043,
     INDICATOR_SENTENCE.format(value="1", element="charge de 5.00 EUR appliquée à la ligne de facture n° 1"),
     ADVICE_INDICATOR),
    ("pep_r16_lot2_multi_erreurs.xml", R043, T + R043,
     INDICATOR_SENTENCE.format(value="1", element="2e charge appliquée à l'ensemble de la facture (5.00 EUR)"),
     ADVICE_INDICATOR),
    # ---- R120
    ("pep_r16_r120_montant_net_incoherent.xml", R120, T + R120,
     (NET_OF_LINE_1 + PRICE_100).format(net="210.00", quantity="2", expected="200.00"), ADVICE_NET),
    ("pep_r16_lot2_multi_erreurs.xml", R120, T + R120,
     (NET_OF_LINE_1 + PRICE_100).format(net="210.00", quantity="2", expected="200.00"), ADVICE_NET),
    ("pep_r16_r120_ecart_juste_au_dela.xml", R120, T + R120,
     (NET_OF_LINE_1 + PRICE_100).format(net="200.03", quantity="2", expected="200.00"), ADVICE_NET),
    ("pep_r16_r120_quantite_absente.xml", R120, T + R120,
     (NET_OF_LINE_1 + PRICE_100).format(net="200.00", quantity="non indiquée, comptée pour 1", expected="100.00"),
     ADVICE_NET),
    ("pep_r16_r120_indicateur_1_non_compte.xml", R120, T + R120 + ".indicateur",
     (NET_OF_LINE_1 + PRICE_100).format(net="205.00", quantity="2", expected="200.00"), ADVICE_NET_INDICATOR),
    ("pep_r16_r120_ligne_imbriquee.xml", R120, T + R120,
     "Le montant net (60.00 EUR) de la ligne de facture placée à l'intérieur d'un autre élément (identifiant « N1 ») "
     "ne correspond pas à la quantité (1) multipliée par le prix unitaire (50.00 EUR), moins la remise (5.00 EUR), "
     "soit 45.00 EUR.", ADVICE_NET),
    ("pep_r16_r120_ligne_dans_extension.xml", R120, T + R120,
     "Le montant net (0.00 EUR) de la ligne de facture placée à l'intérieur d'un autre élément (identifiant « X1 ») "
     "ne correspond pas à la quantité (1) multipliée par le prix unitaire (5.00 EUR), soit 5.00 EUR.", ADVICE_NET),
    ("pep_r16_r120_ligne_avoir_dans_extension.xml", R120, T + R120,
     "Le montant net (0.00 EUR) de la ligne d'avoir placée à l'intérieur de la facture (identifiant « C1 ») ne "
     "correspond pas à la quantité (non indiquée, comptée pour 1) multipliée par le prix unitaire (100.00 EUR pour "
     "une quantité de base de 1), soit 100.00 EUR.", ADVICE_NET),
    # ---- R121
    ("pep_r16_r121_quantite_de_base_nulle.xml", R121, T + R121,
     "La quantité de base du prix unitaire (0) de la ligne de facture n° 1 est nulle : elle doit être supérieure à "
     "zéro.", ADVICE_BASE_QUANTITY),
    ("pep_r16_r121_quantite_de_base_negative.xml", R121, T + R121,
     "La quantité de base du prix unitaire (-1) de la ligne de facture n° 1 est négative : elle doit être supérieure "
     "à zéro.", ADVICE_BASE_QUANTITY),
    ("pep_r16_lot2_multi_erreurs.xml", R121, T + R121,
     "La quantité de base du prix unitaire (0) de la ligne de facture n° 2 est nulle : elle doit être supérieure à "
     "zéro.", ADVICE_BASE_QUANTITY),
    # ---- R130
    ("pep_r16_r130_unite_differente.xml", R130, T + R130,
     UNIT_SENTENCE.format(line=1, unit="KGM") + "alors que la quantité facturée est exprimée dans l'unité « C62 ».",
     ADVICE_UNIT),
    ("pep_r16_lot2_multi_erreurs.xml", R130, T + R130,
     UNIT_SENTENCE.format(line=2, unit="KGM") + "alors que la quantité facturée est exprimée dans l'unité « C62 ».",
     ADVICE_UNIT),
    ("pep_r16_r130_quantite_sans_unite.xml", R130, T + R130,
     UNIT_SENTENCE.format(line=1, unit="C62") + "alors que la quantité facturée n'indique aucune unité de mesure.",
     ADVICE_UNIT),
    ("pep_r16_r120_ligne_avoir_dans_extension.xml", R130, T + R130,
     "Sur la ligne d'avoir placée à l'intérieur de la facture (identifiant « C1 »), la quantité de base du prix "
     "unitaire est exprimée dans l'unité « C62 », alors qu'aucune quantité facturée n'y est indiquée.", ADVICE_UNIT),
    ("pep_r16_r130_unite_avec_espace.xml", R130, T + R130 + ".ecriture",
     "Sur la ligne de facture n° 1, l'unité de la quantité de base du prix unitaire et celle de la quantité facturée "
     "(« C62 ») ne sont pas écrites exactement de la même façon : l'une des deux comporte des espaces.",
     ADVICE_UNIT_WRITING),
    # ================= LOT 3 =================
    # ---- F001
    ("pep_r16_f001_date_fuseau_z.xml", F001, T + F001, DATE_SENTENCE.format(date="d'émission", value="2026-03-15Z"),
     L3_ADVICE_DATE),
    ("pep_r16_lot3_multi_erreurs.xml", F001, T + F001, DATE_SENTENCE.format(date="d'émission", value="2026-03-15Z"),
     L3_ADVICE_DATE),
    ("pep_r16_f001_date_fuseau_decalage.xml", F001, T + F001,
     DATE_SENTENCE.format(date="d'échéance", value="2026-04-14+01:00"), L3_ADVICE_DATE),
    ("pep_r16_f001_annee_negative.xml", F001, T + F001, DATE_SENTENCE.format(date="d'émission", value="-2026-03-15"),
     L3_ADVICE_DATE),
    ("pep_r16_f001_annee_cinq_chiffres.xml", F001, T + F001,
     DATE_SENTENCE.format(date="d'échéance", value="12026-04-14"), L3_ADVICE_DATE),
    ("pep_r16_f001_date_espaces.xml", F001, T + F001 + ".espaces", DATE_SPACES, L3_ADVICE_DATE_SPACES),
    ("pep_r16_f001_date_espace_insecable.xml", F001, T + F001 + ".espaces", DATE_SPACES, L3_ADVICE_DATE_SPACES),
    ("pep_r16_f001_periodes_et_livraison.xml", F001, T + F001,
     DATE_SENTENCE.format(date="d'exigibilité de la TVA", value="2026-03-15Z"), L3_ADVICE_DATE),
    ("pep_r16_f001_periodes_et_livraison.xml", F001, T + F001,
     DATE_SENTENCE.format(date="de début de la période de facturation", value="2026-03-01Z"), L3_ADVICE_DATE),
    ("pep_r16_f001_periodes_et_livraison.xml", F001, T + F001,
     DATE_SENTENCE.format(date="de livraison", value="2026-03-10+02:00"), L3_ADVICE_DATE),
    ("pep_r16_f001_periodes_et_livraison.xml", F001, T + F001,
     DATE_SENTENCE.format(date="de fin de la période de facturation de la ligne de facture n° 1", value="2026-03-31Z"),
     L3_ADVICE_DATE),
    ("pep_r16_f001_date_hors_libelle.xml", F001, T + F001,
     DATE_SENTENCE.format(date="d'émission de la facture antérieure", value="2026-01-31Z"), L3_ADVICE_DATE),
    ("pep_r16_f001_date_hors_libelle.xml", F001, T + F001,
     "La date « IssueDate » placée dans « ContractDocumentReference » n'est pas au format AAAA-MM-JJ (valeur lue : "
     "« 2025-12-01Z »).", L3_ADVICE_DATE),
    # ---- R008
    ("pep_r16_r008_note_vide.xml", R008, T + R008, "Une note de la facture est présente mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r008_element_vide_avec_attribut.xml", R008, T + R008, "Une note de la facture est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_commentaire_seul.xml", R008, T + R008, "Une note de la facture est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_element_espaces.xml", R008, T + R008,
     "La référence comptable de l'acheteur ne contient que des espaces ou des retours à la ligne.", L3_ADVICE_EMPTY),
    ("pep_r16_lot3_multi_erreurs.xml", R008, T + R008, "La référence comptable de l'acheteur est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_agregats_vides.xml", R008, T + R008,
     "L'élément « AdditionalStreetName », placé dans « PostalAddress », est présent mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r008_agregats_vides.xml", R008, T + R008, "Le bloc d'informations de livraison est présent mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_agregats_vides.xml", R008, T + R008, "Le bloc des conditions de paiement est présent mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_elements_de_ligne_vides.xml", R008, T + R008,
     "La note de la ligne de facture n° 1 est présente mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r008_elements_de_ligne_vides.xml", R008, T + R008,
     "L'élément « AccountingCost », placé dans « InvoiceLine » (ligne de facture n° 1), est présent mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_elements_de_ligne_vides.xml", R008, T + R008,
     "La description de l'article de la ligne de facture n° 1 ne contient que des espaces ou des retours à la ligne.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r008_element_dans_extension.xml", R008, T + R008,
     "L'élément « Marqueur », placé dans « ExtensionContent », est présent mais vide.", L3_ADVICE_EMPTY),
    # R008 sur les fixtures des lots 1 et 2 qui portent un élément vide (contenu inchangé).
    ("pep_r16_r003_reference_vide.xml", R008, T + R008, "La référence de l'acheteur est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r010_adresse_vide.xml", R008, T + R008, "L'adresse électronique de l'acheteur est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r010_acheteur_sans_partie.xml", R008, T + R008,
     "Le bloc d'informations sur l'acheteur est présent mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r005_devises_vides.xml", R008, T + R008, "La devise de la facture est présente mais vide.",
     L3_ADVICE_EMPTY),
    ("pep_r16_r005_devises_vides.xml", R008, T + R008,
     "La devise de comptabilisation de la TVA est présente mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r003_document_dans_extension.xml", R008, T + R008,
     "Le bloc d'informations sur le vendeur (dans un document placé à l'intérieur de la facture) est présent mais "
     "vide.", L3_ADVICE_EMPTY),
    ("pep_r16_r040_document_dans_extension.xml", R008, T + R008,
     "Le bloc d'informations sur l'acheteur (dans un document placé à l'intérieur de la facture) est présent mais "
     "vide.", L3_ADVICE_EMPTY),
    # ---- R002
    ("pep_r16_r002_deux_notes.xml", R002, T + R002,
     "La facture comporte 2 notes, alors qu'une seule est admise, sauf lorsque le vendeur et l'acheteur sont tous "
     "deux établis en Allemagne (pays du vendeur : FR, pays de l'acheteur : FR).", L3_ADVICE_NOTES),
    ("pep_r16_r002_vendeur_seul_allemand.xml", R002, T + R002,
     "La facture comporte 3 notes, alors qu'une seule est admise, sauf lorsque le vendeur et l'acheteur sont tous "
     "deux établis en Allemagne (pays du vendeur : DE, pays de l'acheteur : FR).", L3_ADVICE_NOTES),
    # ---- R100
    ("pep_r16_r100_deux_references.xml", R100, T + R100,
     "La ligne de facture n° 1 comporte 2 références de document, alors qu'une seule est admise.", L3_ADVICE_ONE_REFERENCE),
    ("pep_r16_r101_deux_references_autres_types.xml", R100, T + R100,
     "La ligne de facture n° 1 comporte 2 références de document, alors qu'une seule est admise.", L3_ADVICE_ONE_REFERENCE),
    # ---- R101
    ("pep_r16_r101_reference_autre_type.xml", R101, T + R101,
     "La référence de document de la ligne de facture n° 1 indique le code de type « 50 », alors que seul le code "
     "130, qui désigne l'objet facturé, est admis sur une ligne.", L3_ADVICE_REFERENCE_TYPE),
    ("pep_r16_r101_reference_sans_type.xml", R101, T + R101,
     "La référence de document de la ligne de facture n° 1 n'indique aucun code de type, alors que seul le code 130, "
     "qui désigne l'objet facturé, est admis sur une ligne.", L3_ADVICE_REFERENCE_TYPE),
    ("pep_r16_r101_deux_references_autres_types.xml", R101, T + R101,
     "Les 2 références de document de la ligne de facture n° 1 indiquent les codes de type « 50 » et « 916 », alors "
     "que seul le code 130, qui désigne l'objet facturé, est admis sur une ligne.", L3_ADVICE_REFERENCE_TYPE),
    ("pep_r16_r101_type_avec_espace.xml", R101, T + R101 + ".ecriture",
     "Le code de type de la référence de document de la ligne de facture n° 1 n'est pas écrit exactement « 130 » : il "
     "comporte des espaces ou des retours à la ligne.",
     "Écrivez ce code sans espace ni retour à la ligne, puis relancez la validation."),
    # ---- UBL-DT-01
    ("pep_r16_dt01_trois_decimales.xml", DT01, T + DT01,
     "Le montant à payer (240.000 EUR) comporte 3 décimales, alors que deux au plus sont admises.", L3_ADVICE_DECIMALS),
    ("pep_r16_dt01_commentaire_dans_montant.xml", DT01, T + DT01,
     "Le montant total TTC (240.000 EUR) comporte 3 décimales, alors que deux au plus sont admises.", L3_ADVICE_DECIMALS),
    ("pep_r16_dt01_montant_hors_liste.xml", DT01, T + DT01,
     "Le montant « PerUnitAmount » (0.125 EUR) comporte 3 décimales, alors que deux au plus sont admises.",
     L3_ADVICE_DECIMALS),
    ("pep_r16_r120_arrondi_demi_centime.xml", DT01, T + DT01,
     "Le montant de la remise ou de la charge de la ligne de facture n° 1 (10.002 EUR) comporte 3 décimales, alors "
     "que deux au plus sont admises.", L3_ADVICE_DECIMALS),
    ("pep_r16_r120_arrondi_demi_centime.xml", DT01, T + DT01,
     "Le montant de la remise ou de la charge de la ligne de facture n° 1 (10.003 EUR) comporte 3 décimales, alors "
     "que deux au plus sont admises.", L3_ADVICE_DECIMALS),
    ("pep_r16_dt01_espace_apres_montant.xml", DT01, T + DT01 + ".espaces",
     "La base imposable d'une ventilation de TVA (200.00 EUR) est suivie d'espaces ou de retours à la ligne, qui "
     "sont comptés comme des décimales : deux caractères au plus sont admis après le point.",
     "Écrivez ce montant sans espace ni retour à la ligne après ses décimales, puis relancez la validation."),
    # ---- UBL-SR-12 / UBL-SR-18
    ("pep_r16_sr12_deux_identifiants_tva_vendeur.xml", SR12, T + SR12,
     "Le vendeur déclare 2 identifiants de TVA (« FR12345678901 » et « FR00000000000 »), alors qu'un seul est admis.",
     "Conservez un seul identifiant de TVA pour le vendeur, puis relancez la validation."),
    ("pep_r16_sr18_deux_identifiants_tva_acheteur.xml", SR18, T + SR18,
     "L'acheteur déclare 2 identifiants de TVA (« FR98765432109 » et « FR11111111111 »), alors qu'un seul est admis.",
     "Conservez un seul identifiant de TVA pour l'acheteur, puis relancez la validation."),
    # ---- UBL-SR-48
    ("pep_r16_sr48_ligne_sans_categorie.xml", SR48, T + SR48 + ".aucune",
     "L'article de la ligne de facture n° 2 n'indique aucune catégorie de TVA, alors qu'il en faut exactement une.",
     "Indiquez la catégorie de TVA de l'article de cette ligne, puis relancez la validation."),
    ("pep_r16_sr48_seule_ligne_sans_categorie.xml", SR48, T + SR48 + ".aucune",
     "L'article de la ligne de facture n° 1 n'indique aucune catégorie de TVA, alors qu'il en faut exactement une.",
     "Indiquez la catégorie de TVA de l'article de cette ligne, puis relancez la validation."),
    ("pep_r16_sr48_ligne_deux_categories.xml", SR48, T + SR48 + ".plusieurs",
     "L'article de la ligne de facture n° 1 indique 2 catégories de TVA, alors qu'il n'en faut qu'une seule.",
     "Conservez une seule catégorie de TVA pour l'article de cette ligne, puis relancez la validation."),
    # ================= LOT 4 (écrit à la main) =================
    # ---- CL002
    ("pep_r16_cl002_code_hors_liste.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise appliquée à l'ensemble de la facture (20.00 EUR)" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_indicateur_commentaire_vise.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise appliquée à l'ensemble de la facture (20.00 EUR)" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_lot4_multi_erreurs.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise appliquée à l'ensemble de la facture (20.00 EUR)" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_remise_de_ligne.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise de 10.00 EUR appliquée à la ligne de facture n° 1" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_remise_de_prix.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise de 10.00 EUR appliquée au prix unitaire de la ligne de facture n° 1"
     + L4_NOT_ALLOWANCE, L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_remise_dans_conditions_de_livraison.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise de 0.00 EUR placée dans « DeliveryTerms »" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_code_dans_extension.xml", CL002, T + CL002,
     "Le code de motif « ZZZ » de la remise de 0.00 EUR placée dans « ExtensionContent »" + L4_NOT_ALLOWANCE,
     L4_ADVICE_ALLOWANCE),
    ("pep_r16_cl002_espace_insecable.xml", CL002, T + CL002 + ".ecriture",
     "Le code de motif « 95 » de la remise appliquée à l'ensemble de la facture (20.00 EUR) n'est pas écrit comme dans "
     "la liste UNCL 5189 des motifs de remise : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 95 », puis relancez la validation."),
    # R043 sur les deux fixtures du lot 4 dont l'indicateur est écrit « 0 » ou « 1 » (code de motif hors du contexte).
    ("pep_r16_cl002_indicateur_0_non_vise.xml", R043, T + R043,
     "L'indicateur qui distingue une remise d'une charge est écrit « 0 » pour la remise appliquée à l'ensemble de la "
     "facture (20.00 EUR), alors que seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    ("pep_r16_cl003_indicateur_1_non_vise.xml", R043, T + R043,
     "L'indicateur qui distingue une remise d'une charge est écrit « 1 » pour la charge appliquée à l'ensemble de la "
     "facture (15.00 EUR), alors que seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    # ---- CL003
    ("pep_r16_cl003_code_hors_liste.xml", CL003, T + CL003,
     "Le code de motif « 95 » de la charge appliquée à l'ensemble de la facture (15.00 EUR)" + L4_NOT_CHARGE,
     L4_ADVICE_CHARGE),
    ("pep_r16_lot4_multi_erreurs.xml", CL003, T + CL003,
     "Le code de motif « 95 » de la charge appliquée à l'ensemble de la facture (15.00 EUR)" + L4_NOT_CHARGE,
     L4_ADVICE_CHARGE),
    ("pep_r16_cl003_charge_de_ligne.xml", CL003, T + CL003,
     "Le code de motif « 95 » de la charge de 5.00 EUR appliquée à la ligne de facture n° 1" + L4_NOT_CHARGE,
     L4_ADVICE_CHARGE),
    ("pep_r16_cl003_casse_differente.xml", CL003, T + CL003 + ".ecriture",
     "Le code de motif « fc » de la charge appliquée à l'ensemble de la facture (15.00 EUR) n'est pas écrit comme dans "
     "la liste UNCL 7161 des motifs de charge : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « FC », puis relancez la validation."),
    # ---- CL006
    ("pep_r16_cl006_code_hors_liste.xml", CL006, T + CL006,
     "Le code « 99 » indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD),
    ("pep_r16_cl006_deux_codes.xml", CL006, T + CL006,
     "Le code « 99 » indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD),
    ("pep_r16_lot4_multi_erreurs.xml", CL006, T + CL006,
     "Le code « 99 » indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD),
    ("pep_r16_cl006_periode_de_ligne.xml", CL006, T + CL006,
     "Le code « 99 » indiqué dans la période de facturation de la ligne de facture n° 1" + L4_NOT_PERIOD,
     L4_ADVICE_PERIOD),
    ("pep_r16_cl006_code_vide.xml", CL006, T + CL006,
     "Le code sans valeur indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD),
    # R008 sur la fixture du lot 4 qui porte un code vide (les deux règles disent deux choses différentes).
    ("pep_r16_cl006_code_vide.xml", R008, T + R008,
     "L'élément « DescriptionCode », placé dans « InvoicePeriod », est présent mais vide.", L3_ADVICE_EMPTY),
    ("pep_r16_cl006_espace_insecable.xml", CL006, T + CL006 + ".ecriture",
     "Le code « 35 » indiqué dans la période de facturation n'est pas écrit comme dans la liste UNCL 2005 des codes de "
     "date d'exigibilité de la TVA : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 35 », puis relancez la validation."),
    # ---- P0112
    ("pep_r16_p0112_type_326_parties_francaises.xml", P0112, T + P0112,
     "Le code de type « 326 » de la facture" + L4_GERMAN.format(supplier="FR", customer="FR"), L4_ADVICE_TYPE),
    ("pep_r16_p0112_type_326_espaces.xml", P0112, T + P0112,
     "Le code de type « 326 » de la facture" + L4_GERMAN.format(supplier="FR", customer="FR"), L4_ADVICE_TYPE),
    ("pep_r16_lot4_multi_erreurs.xml", P0112, T + P0112,
     "Le code de type « 326 » de la facture" + L4_GERMAN.format(supplier="FR", customer="FR"), L4_ADVICE_TYPE),
    ("pep_r16_p0112_type_384_parties_francaises.xml", P0112, T + P0112,
     "Le code de type « 384 » de la facture" + L4_GERMAN.format(supplier="FR", customer="FR"), L4_ADVICE_TYPE),
    ("pep_r16_p0112_type_384_vendeur_seul_allemand.xml", P0112, T + P0112,
     "Le code de type « 384 » de la facture" + L4_GERMAN.format(supplier="DE", customer="FR"), L4_ADVICE_TYPE),
    ("pep_r16_p0112_type_dans_extension.xml", P0112, T + P0112,
     "Le code de type « 384 » placé dans « ExtensionContent »" + L4_GERMAN.format(supplier="FR", customer="FR"),
     L4_ADVICE_TYPE),
    # ---- CL001
    ("pep_r16_cl001_type_hors_liste.xml", CL001, T + CL001,
     "Le type de fichier « application/xml » de la pièce jointe du document justificatif « PJ-1 »"
     + L4_NOT_FILE, L4_ADVICE_FILE),
    ("pep_r16_lot4_multi_erreurs.xml", CL001, T + CL001,
     "Le type de fichier « application/xml » de la pièce jointe du document justificatif « PJ-1 »"
     + L4_NOT_FILE, L4_ADVICE_FILE),
    ("pep_r16_cl001_type_vide.xml", CL001, T + CL001,
     "Le type de fichier sans valeur de la pièce jointe du document justificatif « PJ-1 »" + L4_NOT_FILE,
     L4_ADVICE_FILE),
    ("pep_r16_cl001_piece_d_un_contrat.xml", CL001, T + CL001,
     "Le type de fichier « text/plain » de la pièce jointe placée dans « ContractDocumentReference »"
     + L4_NOT_FILE, L4_ADVICE_FILE),
    ("pep_r16_cl001_casse_differente.xml", CL001, T + CL001 + ".ecriture",
     "Le type de fichier « Application/PDF » de la pièce jointe du document justificatif « PJ-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : majuscules et minuscules sont distinguées.", L4_ADVICE_PDF),
    ("pep_r16_cl001_espace_apres_le_type.xml", CL001, T + CL001 + ".ecriture",
     "Le type de fichier « application/pdf » de la pièce jointe du document justificatif « PJ-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : un caractère d'espacement l'accompagne.", L4_ADVICE_PDF),
    # ================= LOT 5 : règles de listes de codes du noyau CEN, et les règles déjà livrées que les fixtures du
    # lot déclenchent aussi (R051, R130, R008, CL002) ; les cinq dernières entrées sont celles des fixtures des lots
    # précédents qui reçoivent une violation du lot 5. Textes en toutes lettres.
    ("pep_r16_brcl01_code_avec_espace.xml", CL01, T + CL01,
     "Le code de type « 38 0 » de la facture ne figure pas dans la liste des codes de type de facture admis (UNCL "
     "1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_brcl01_code_d_avoir.xml", CL01, T + CL01,
     "Le code de type « 381 » de la facture ne figure pas dans la liste des codes de type de facture admis (UNCL "
     "1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_brcl01_code_hors_liste.xml", CL01, T + CL01,
     "Le code de type « 999 » de la facture ne figure pas dans la liste des codes de type de facture admis (UNCL "
     "1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_brcl01_code_vide.xml", R008, T + R008,
     "Le code de type de la facture est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl01_code_vide.xml", CL01, T + CL01,
     "Le code de type sans valeur de la facture ne figure pas dans la liste des codes de type de facture admis (UNCL "
     "1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_brcl01_espace_insecable.xml", CL01, T + CL01 + ".ecriture",
     "Le code de type « 380 » de la facture n'est pas écrit comme dans la liste UNCL 1001 des codes de type de "
     "facture : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 380 », puis relancez la validation."),
    ("pep_r16_brcl01_type_dans_extension.xml", CL01, T + CL01,
     "Le code de type « 999 » placé dans « ExtensionContent » ne figure pas dans la liste des codes de type de "
     "facture admis (UNCL 1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_brcl03_casse_differente.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en eur, alors que la devise de la facture est EUR.",
     "Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est erroné, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_casse_differente.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant à payer (240.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl03_code_avec_espace.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en EU R, alors que la devise de la facture est EUR.",
     "Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est erroné, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_code_avec_espace.xml", CL03, T + CL03,
     "Le code de devise « EU R » indiqué pour le montant à payer (240.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_devise_hors_liste.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en EURO, alors que la devise de la facture est EUR.",
     "Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est erroné, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_devise_hors_liste.xml", CL03, T + CL03,
     "Le code de devise « EURO » indiqué pour le montant à payer (240.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_espace_insecable.xml", R051, T + R051,
     "Le montant à payer (240.00) est exprimé en EUR\u00a0, alors que la devise de la facture est EUR.",
     "Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est erroné, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_espace_insecable.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « EUR » indiqué pour le montant à payer (240.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl03_espaces_xml_autour.xml", R051, T + R051 + ".ecriture",
     "Le montant à payer (240.00) est exprimé en EUR, mais ce code de devise et celui de la facture ne sont pas "
     "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.",
     "Écrivez les codes de devise sans espace ni retour à la ligne, puis relancez la validation."),
    ("pep_r16_brcl03_prix_de_ligne.xml", R051, T + R051,
     "Le prix unitaire de la ligne de facture n° 1 (100.00) est exprimé en EURO, alors que la devise de la facture "
     "est EUR.",
     "Exprimez ce montant dans la devise de la facture, ou corrigez le code de cette devise s'il est erroné, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_prix_de_ligne.xml", CL03, T + CL03,
     "Le code de devise « EURO » indiqué pour le prix unitaire de la ligne de facture n° 1 (100.00) ne figure pas "
     "dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl03_total_de_comptabilisation.xml", CL03, T + CL03,
     "Le code de devise « USX » indiqué pour le montant total de TVA (38.50) ne figure pas dans la liste des codes "
     "de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant total de TVA (40.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour la base imposable d'une ventilation de TVA (200.00) n'est pas écrit "
     "comme dans la liste ISO 4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant de TVA d'une ventilation (40.00) n'est pas écrit comme dans "
     "la liste ISO 4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le total des lignes (200.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant total hors TVA (200.00) n'est pas écrit comme dans la liste "
     "ISO 4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant total TTC (240.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant à payer (240.00) n'est pas écrit comme dans la liste ISO "
     "4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le montant net de la ligne de facture n° 1 (200.00) n'est pas écrit "
     "comme dans la liste ISO 4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL03, T + CL03 + ".ecriture",
     "Le code de devise « eur » indiqué pour le prix unitaire de la ligne de facture n° 1 (100.00) n'est pas écrit "
     "comme dans la liste ISO 4217 des codes de devise : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_casse_differente_partout.xml", CL04, T + CL04 + ".ecriture",
     "Le code de devise « eur » de la facture n'est pas écrit comme dans la liste ISO 4217 des codes de devise : "
     "majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total de TVA (40.00) ne figure pas dans la liste des codes "
     "de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour la base imposable d'une ventilation de TVA (200.00) ne figure pas dans "
     "la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant de TVA d'une ventilation (40.00) ne figure pas dans la liste "
     "des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le total des lignes (200.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total hors TVA (200.00) ne figure pas dans la liste des "
     "codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total TTC (240.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant à payer (240.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant net de la ligne de facture n° 1 (200.00) ne figure pas dans "
     "la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le prix unitaire de la ligne de facture n° 1 (100.00) ne figure pas "
     "dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_brcl04_devise_hors_liste_partout.xml", CL04, T + CL04,
     "Le code de devise « EUX » de la facture ne figure pas dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
     "validation."),
    ("pep_r16_brcl04_extension_code_avec_espace.xml", CL04, T + CL04,
     "Le code de devise « EU R » placé dans « ExtensionContent » ne figure pas dans la liste des codes de devise "
     "admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
     "validation."),
    ("pep_r16_brcl04_extension_code_hors_liste.xml", CL04, T + CL04,
     "Le code de devise « XXZ » placé dans « ExtensionContent » ne figure pas dans la liste des codes de devise "
     "admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
     "validation."),
    ("pep_r16_brcl04_extension_espace_insecable.xml", CL04, T + CL04 + ".ecriture",
     "Le code de devise « EUR » placé dans « ExtensionContent » n'est pas écrit comme dans la liste ISO 4217 des "
     "codes de devise : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « EUR », puis relancez la validation."),
    ("pep_r16_brcl14_adresse_de_livraison.xml", CL14, T + CL14,
     "Le code de pays « ZZ » de l'adresse de livraison ne figure pas dans la liste des codes de pays admis (ISO "
     "3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_autres_adresses.xml", CL14, T + CL14,
     "Le code de pays « QQ » placé dans « RegistrationAddress » ne figure pas dans la liste des codes de pays admis "
     "(ISO 3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_autres_adresses.xml", CL14, T + CL14,
     "Le code de pays « QQ » de l'adresse du représentant fiscal du vendeur ne figure pas dans la liste des codes de "
     "pays admis (ISO 3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_casse_differente.xml", CL14, T + CL14 + ".ecriture",
     "Le code de pays « fr » de l'adresse de l'acheteur n'est pas écrit comme dans la liste ISO 3166-1 des codes de "
     "pays : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « FR », puis relancez la validation."),
    ("pep_r16_brcl14_code_avec_espace.xml", CL14, T + CL14,
     "Le code de pays « F R » de l'adresse du vendeur ne figure pas dans la liste des codes de pays admis (ISO "
     "3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_code_hors_liste.xml", CL14, T + CL14,
     "Le code de pays « XX » de l'adresse du vendeur ne figure pas dans la liste des codes de pays admis (ISO "
     "3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_code_vide.xml", R008, T + R008,
     "L'élément « IdentificationCode », placé dans « Country », est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl14_code_vide.xml", CL14, T + CL14,
     "Le code de pays sans valeur de l'adresse du vendeur ne figure pas dans la liste des codes de pays admis (ISO "
     "3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_brcl14_espace_insecable.xml", CL14, T + CL14 + ".ecriture",
     "Le code de pays « FR » de l'adresse du vendeur n'est pas écrit comme dans la liste ISO 3166-1 des codes de "
     "pays : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « FR », puis relancez la validation."),
    ("pep_r16_brcl16_casse_differente.xml", CL16, T + CL16 + ".ecriture",
     "Le code « zzz » du moyen de paiement n'est pas écrit comme dans la liste UNCL 4461 des codes de moyen de "
     "paiement : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « ZZZ », puis relancez la validation."),
    ("pep_r16_brcl16_code_avec_espace.xml", CL16, T + CL16,
     "Le code « 3 0 » du moyen de paiement ne figure pas dans la liste des codes de moyen de paiement admis (UNCL "
     "4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_brcl16_code_hors_liste.xml", CL16, T + CL16,
     "Le code « 99 » du moyen de paiement ne figure pas dans la liste des codes de moyen de paiement admis (UNCL "
     "4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_brcl16_code_vide.xml", R008, T + R008,
     "Le code de moyen de paiement est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl16_code_vide.xml", CL16, T + CL16,
     "Le code sans valeur du moyen de paiement ne figure pas dans la liste des codes de moyen de paiement admis "
     "(UNCL 4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_brcl16_deux_moyens_un_seul_fautif.xml", CL16, T + CL16,
     "Le code « 99 » du moyen de paiement n° 2 ne figure pas dans la liste des codes de moyen de paiement admis "
     "(UNCL 4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_brcl16_espace_insecable.xml", CL16, T + CL16 + ".ecriture",
     "Le code « 1 » du moyen de paiement n'est pas écrit comme dans la liste UNCL 4461 des codes de moyen de "
     "paiement : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 1 », puis relancez la validation."),
    ("pep_r16_brcl16_moyen_dans_une_remise.xml", CL16, T + CL16,
     "Le code « 99 » du moyen de paiement d'une remise ou d'une charge ne figure pas dans la liste des codes de "
     "moyen de paiement admis (UNCL 4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_brcl17_brcl18_code_hors_liste_partout.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « X » de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
     "catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_brcl18_code_hors_liste_partout.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « X » de l'article de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_casse_differente.xml", CL17, T + CL17 + ".ecriture",
     "Le code de catégorie de TVA « s » de la ventilation de TVA n° 1 n'est pas écrit comme dans la liste UNCL 5305 "
     "des codes de catégorie de TVA : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « S », puis relancez la validation."),
    ("pep_r16_brcl17_code_avec_espace.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « A E » de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
     "catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_code_hors_liste.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « X » de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
     "catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_code_vide.xml", R008, T + R008,
     "Le code de catégorie de TVA d'une ventilation de TVA est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl17_code_vide.xml", CL17, T + CL17,
     "Le code de catégorie de TVA sans valeur de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
     "catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_espace_insecable.xml", CL17, T + CL17 + ".ecriture",
     "Le code de catégorie de TVA « S » de la ventilation de TVA n° 1 n'est pas écrit comme dans la liste UNCL 5305 "
     "des codes de catégorie de TVA : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « S », puis relancez la validation."),
    ("pep_r16_brcl17_remise_de_ligne.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « X » de la remise de 10.00 EUR appliquée à la ligne de facture n° 1 ne figure pas "
     "dans la liste des codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl17_remise_document.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « X » de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne figure pas "
     "dans la liste des codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl18_casse_differente.xml", CL18, T + CL18 + ".ecriture",
     "Le code de catégorie de TVA « s » de l'article de la ligne de facture n° 1 n'est pas écrit comme dans la liste "
     "UNCL 5305 des codes de catégorie de TVA : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « S », puis relancez la validation."),
    ("pep_r16_brcl18_code_avec_espace.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « A E » de l'article de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl18_code_hors_liste.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « X » de l'article de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl18_code_vide.xml", R008, T + R008,
     "Le code de catégorie de TVA de l'article de la ligne de facture n° 1 est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl18_code_vide.xml", CL18, T + CL18,
     "Le code de catégorie de TVA sans valeur de l'article de la ligne de facture n° 1 ne figure pas dans la liste "
     "des codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl18_deux_lignes_une_fautive.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « X » de l'article de la ligne de facture n° 2 ne figure pas dans la liste des "
     "codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl18_espace_insecable.xml", CL18, T + CL18 + ".ecriture",
     "Le code de catégorie de TVA « S » de l'article de la ligne de facture n° 1 n'est pas écrit comme dans la liste "
     "UNCL 5305 des codes de catégorie de TVA : une espace insécable ou un autre caractère d'espacement "
     "l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « S », puis relancez la validation."),
    ("pep_r16_brcl18_ligne_dans_extension.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « X » de l'article de la ligne de facture placée à l'intérieur d'un autre élément "
     "(identifiant « X1 ») ne figure pas dans la liste des codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_brcl22_code_avec_espace.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA « VATEX-EU 132 » de la ventilation de TVA n° 1 ne figure pas dans la "
     "liste des codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_brcl22_code_dans_extension.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA « ZZ » placé dans « ExtensionContent » ne figure pas dans la liste des "
     "codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_brcl22_code_de_l_article.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA « VATEX-XX-1 » de l'article de la ligne de facture n° 1 ne figure pas "
     "dans la liste des codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_brcl22_code_hors_liste.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA « VATEX-XX-1 » de la ventilation de TVA n° 1 ne figure pas dans la liste "
     "des codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_brcl22_code_vide.xml", R008, T + R008,
     "Le code de motif d'exonération d'une ventilation de TVA est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_brcl22_code_vide.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA sans valeur de la ventilation de TVA n° 1 ne figure pas dans la liste "
     "des codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_brcl22_espace_insecable.xml", CL22, T + CL22 + ".ecriture",
     "Le code de motif d'exonération de TVA « vatex-eu-132 » de la ventilation de TVA n° 1 n'est pas écrit comme "
     "dans la liste VATEX des codes de motif d'exonération : une espace insécable ou un autre caractère d'espacement "
     "l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « VATEX-EU-132 », puis relancez la validation."),
    ("pep_r16_brcl23_casse_differente.xml", CL23, T + CL23 + ".ecriture",
     "L'unité de mesure « c62 » de la quantité facturée de la ligne de facture n° 1 n'est pas écrite comme dans la "
     "liste UN/ECE des codes d'unité de mesure : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « C62 », puis relancez la validation."),
    ("pep_r16_brcl23_code_avec_espace.xml", CL23, T + CL23,
     "L'unité de mesure « C 62 » de la quantité facturée de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_brcl23_code_hors_liste.xml", CL23, T + CL23,
     "L'unité de mesure « ZZZZ » de la quantité facturée de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_brcl23_espace_insecable.xml", CL23, T + CL23 + ".ecriture",
     "L'unité de mesure « C62 » de la quantité facturée de la ligne de facture n° 1 n'est pas écrite comme dans la "
     "liste UN/ECE des codes d'unité de mesure : une espace insécable ou un autre caractère d'espacement "
     "l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « C62 », puis relancez la validation."),
    ("pep_r16_brcl23_ligne_d_avoir_dans_extension.xml", CL23, T + CL23,
     "L'unité de mesure « ZZZZ » de la quantité créditée de la ligne d'avoir placée à l'intérieur de la facture "
     "(identifiant « C1 ») ne figure pas dans la liste des codes d'unité de mesure admis (UN/ECE, Recommandations 20 "
     "et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_brcl23_quantite_de_base.xml", R130, T + R130,
     "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « ZZZZ », alors "
     "que la quantité facturée est exprimée dans l'unité « C62 ».",
     "Exprimez la quantité facturée et la quantité de base du prix unitaire dans la même unité de mesure, puis "
     "relancez la validation."),
    ("pep_r16_brcl23_quantite_de_base.xml", CL23, T + CL23,
     "L'unité de mesure « ZZZZ » de la quantité de base du prix unitaire de la ligne de facture n° 1 ne figure pas "
     "dans la liste des codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_brcl23_unite_vide.xml", CL23, T + CL23,
     "L'unité de mesure sans valeur de la quantité facturée de la ligne de facture n° 1 ne figure pas dans la liste "
     "des codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_lot5_code_de_motif_vide.xml", R008, T + R008,
     "Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide.",
     "Renseignez cet élément ou retirez-le du document, puis relancez la validation."),
    ("pep_r16_lot5_code_de_motif_vide.xml", CL002, T + CL002,
     "Le code de motif sans valeur de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne figure pas dans "
     "la liste des codes de motif de remise admis (UNCL 5189).",
     "Indiquez un code de la liste UNCL 5189 des motifs de remise ou, si aucun ne convient, retirez ce code et "
     "indiquez le motif de cette remise en toutes lettres, puis relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL01, T + CL01,
     "Le code de type « 999 » de la facture ne figure pas dans la liste des codes de type de facture admis (UNCL "
     "1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total de TVA (0.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour la base imposable d'une ventilation de TVA (200.00) ne figure pas dans "
     "la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant de TVA d'une ventilation (0.00) ne figure pas dans la liste "
     "des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le total des lignes (200.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total hors TVA (200.00) ne figure pas dans la liste des "
     "codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant total TTC (200.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant à payer (200.00) ne figure pas dans la liste des codes de "
     "devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le montant net de la ligne de facture n° 1 (200.00) ne figure pas dans "
     "la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL03, T + CL03,
     "Le code de devise « EUX » indiqué pour le prix unitaire de la ligne de facture n° 1 (100.00) ne figure pas "
     "dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL04, T + CL04,
     "Le code de devise « EUX » de la facture ne figure pas dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
     "validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL14, T + CL14,
     "Le code de pays « XX » de l'adresse du vendeur ne figure pas dans la liste des codes de pays admis (ISO "
     "3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
     "validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL16, T + CL16,
     "Le code « 99 » du moyen de paiement ne figure pas dans la liste des codes de moyen de paiement admis (UNCL "
     "4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
     "validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL17, T + CL17,
     "Le code de catégorie de TVA « X » de la ventilation de TVA n° 1 ne figure pas dans la liste des codes de "
     "catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL18, T + CL18,
     "Le code de catégorie de TVA « X » de l'article de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes de catégorie de TVA admis (UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), K "
     "(livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou B "
     "(paiement scindé), puis relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL22, T + CL22,
     "Le code de motif d'exonération de TVA « VATEX-XX-1 » de la ventilation de TVA n° 1 ne figure pas dans la liste "
     "des codes de motif d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    ("pep_r16_lot5_multi_erreurs.xml", CL23, T + CL23,
     "L'unité de mesure « ZZZZ » de la quantité facturée de la ligne de facture n° 1 ne figure pas dans la liste des "
     "codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, puis "
     "relancez la validation."),
    ("pep_r16_r051_devise_montant_vide.xml", CL03, T + CL03,
     "Le code de devise sans valeur indiqué pour le montant à payer (240.00) ne figure pas dans la liste des codes "
     "de devise admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
     "relancez la validation."),
    ("pep_r16_r002_pays_ecrit_en_minuscules.xml", CL14, T + CL14 + ".ecriture",
     "Le code de pays « de » de l'adresse du vendeur n'est pas écrit comme dans la liste ISO 3166-1 des codes de "
     "pays : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « DE », puis relancez la validation."),
    ("pep_r16_p0112_type_384_parties_allemandes.xml", CL14, T + CL14 + ".ecriture",
     "Le code de pays « de » de l'adresse du vendeur n'est pas écrit comme dans la liste ISO 3166-1 des codes de "
     "pays : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « DE », puis relancez la validation."),
    ("pep_r16_p0112_type_326_espace_insecable.xml", CL01, T + CL01 + ".ecriture",
     "Le code de type « 326 » de la facture n'est pas écrit comme dans la liste UNCL 1001 des codes de type de "
     "facture : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 326 », puis relancez la validation."),
    ("pep_r16_r005_devises_vides.xml", CL04, T + CL04,
     "Le code de devise sans valeur de la facture ne figure pas dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
     "validation."),
]

# Identifiants du registre Peppol (liste fermée, écrite à la main).
# R16-b, lot 2 — attendu actualisé (avant : 16 gabarits, ceux du lot 1) : neuf gabarits du lot 2 s'ajoutent.
# R16-b, lot 3 — attendu actualisé (avant : les 25 gabarits des lots 1 et 2, de « peppol.PEPPOL-EN16931-R003 » à
# « peppol.PEPPOL-EN16931-R130.ecriture ») : treize gabarits du lot 3 s'ajoutent, à leur place dans l'ordre
# alphabétique du registre — ceux des règles « UBL-… » viennent après ceux des règles « PEPPOL-… ».
# R16-b, lot 4 — attendu actualisé (avant : les 38 gabarits des lots 1 à 3, de « peppol.PEPPOL-EN16931-F001 » à
# « peppol.UBL-SR-48.plusieurs ») : neuf gabarits du lot 4 s'ajoutent, à leur place dans l'ordre alphabétique du
# registre — ceux des règles « CL… » en tête, celui de P0112 entre F001 et R002.
# R16-b, lot 5 — attendu actualisé (avant : les 47 gabarits des lots 1 à 4, de « peppol.PEPPOL-EN16931-CL001 » à
# « peppol.UBL-SR-48.plusieurs ») : dix-huit gabarits du lot 5 s'ajoutent, en tête dans l'ordre alphabétique du
# registre (« peppol.BR-CL-… » précède « peppol.PEPPOL-… »).
TEMPLATE_IDS = (
    T + CL01, T + CL01 + ".ecriture", T + CL03, T + CL03 + ".ecriture", T + CL04, T + CL04 + ".ecriture",
    T + CL14, T + CL14 + ".ecriture", T + CL16, T + CL16 + ".ecriture", T + CL17, T + CL17 + ".ecriture",
    T + CL18, T + CL18 + ".ecriture", T + CL22, T + CL22 + ".ecriture", T + CL23, T + CL23 + ".ecriture",
    T + CL001, T + CL001 + ".ecriture", T + CL002, T + CL002 + ".ecriture", T + CL003, T + CL003 + ".ecriture",
    T + CL006, T + CL006 + ".ecriture",
    T + F001, T + F001 + ".espaces", T + P0112, T + R002,
    T + R003, T + R005, T + R005 + ".vide", T + R007, T + R008, T + R010, T + R020,
    T + R040, T + R041, T + R042, T + R043,
    T + R051, T + R051 + ".devise_absente", T + R051 + ".ecriture",
    T + R053 + ".aucun", T + R053 + ".plusieurs",
    T + R054 + ".absent", T + R054 + ".plusieurs", T + R054 + ".sans_devise",
    T + R055 + ".operande", T + R055 + ".signe",
    T + R100, T + R101, T + R101 + ".ecriture",
    T + R120, T + R120 + ".indicateur", T + R121, T + R130, T + R130 + ".ecriture",
    T + DT01, T + DT01 + ".espaces", T + SR12, T + SR18, T + SR48 + ".aucune", T + SR48 + ".plusieurs",
)
LOT2_TEMPLATE_IDS = tuple(template_id for template_id in TEMPLATE_IDS if template_id.split(".")[1] in LOT2_RULE_IDS)
LOT3_TEMPLATE_IDS = tuple(template_id for template_id in TEMPLATE_IDS if template_id.split(".")[1] in LOT3_RULE_IDS)
LOT4_TEMPLATE_IDS = tuple(template_id for template_id in TEMPLATE_IDS if template_id.split(".")[1] in LOT4_RULE_IDS)
LOT5_TEMPLATE_IDS = tuple(template_id for template_id in TEMPLATE_IDS if template_id.split(".")[1] in LOT5_RULE_IDS)

# Titre de la carte (nom du champ) par règle ; pour R051, le nom du montant concerné.
FIELD_NAMES = {
    R007: {"Identifiant du processus de facturation"},
    R003: {"Référence de l'acheteur ou du bon de commande"},
    R010: {"Adresse électronique de l'acheteur"},
    R020: {"Adresse électronique du vendeur"},
    R051: {"Montant à payer", "Prix unitaire", "Base imposable d'une ventilation de TVA", "Montant total de TVA",
           "Montant de TVA d'une ventilation", "Total des lignes", "Montant total hors TVA", "Montant total TTC",
           "Montant net"},
    R053: {"Total de TVA détaillé par ventilations"},
    R054: {"Total de TVA dans la devise de comptabilisation"},
    R055: {"Montant total de TVA dans la devise de comptabilisation"},
    R005: {"Devise de comptabilisation de la TVA"},
    # Lot 2 (ajout)
    R040: {"Montant de la remise", "Montant de la charge"},
    R041: {"Montant de base de la remise"},
    R042: {"Pourcentage de la remise", "Pourcentage de la charge"},
    R043: {"Indicateur de remise ou de charge"},
    R120: {"Montant net de ligne"},
    R121: {"Quantité de base du prix unitaire"},
    R130: {"Unité de mesure de la quantité de base du prix unitaire"},
    # Lot 3 (ajout) : pour F001, R008 et UBL-DT-01, le nom de la donnée concernée.
    F001: {"Date d'émission", "Date d'échéance", "Date d'exigibilité de la TVA", "Date de livraison",
           "Date de début de la période de facturation", "Date de fin de la période de facturation de la ligne",
           "Date d'émission de la facture antérieure", "Date"},
    # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à « Élément vide ») : libellés métier des éléments de code
    # vides que les fixtures du lot 5 portent.
    R008: {"Note de la facture", "Référence comptable de l'acheteur", "Référence de l'acheteur",
           "Adresse électronique de l'acheteur", "Informations sur le vendeur", "Informations sur l'acheteur",
           "Informations de livraison", "Conditions de paiement", "Devise de la facture",
           "Devise de comptabilisation de la TVA", "Note de la ligne", "Description de l'article", "Élément vide",
           "Code de type de la facture", "Code de moyen de paiement", "Code de catégorie de TVA de la ventilation",
           "Code de catégorie de TVA de l'article", "Code de motif d'exonération de TVA",
           "Code de motif d'une remise ou d'une charge"},
    R002: {"Note de la facture"},
    R100: {"Référence de document de la ligne"},
    R101: {"Type de la référence de document de la ligne"},
    DT01: {"Montant à payer", "Montant total TTC", "Base imposable d'une ventilation de TVA",
           "Montant de la remise ou de la charge", "Montant"},
    SR12: {"Identifiant de TVA du vendeur"},
    SR18: {"Identifiant de TVA de l'acheteur"},
    SR48: {"Catégorie de TVA de l'article"},
    # Lot 4 (ajout)
    CL002: {"Code de motif de la remise"},
    CL003: {"Code de motif de la charge"},
    CL006: {"Code de la date d'exigibilité de la TVA", "Code de description de la période de facturation"},
    P0112: {"Code de type de la facture"},
    CL001: {"Type de fichier de la pièce jointe"},
    # Lot 5 (ajout) : pour BR-CL-03, le nom du montant concerné (comme pour R051).
    CL01: {"Code de type de la facture"},
    CL03: {"Montant à payer", "Prix unitaire", "Base imposable d'une ventilation de TVA", "Montant total de TVA",
           "Montant de TVA d'une ventilation", "Total des lignes", "Montant total hors TVA", "Montant total TTC",
           "Montant net"},
    CL04: {"Devise de la facture", "Code de devise"},
    CL14: {"Code de pays de l'adresse du vendeur", "Code de pays de l'adresse de l'acheteur",
           "Code de pays de l'adresse de livraison", "Code de pays de l'adresse du représentant fiscal du vendeur",
           "Code de pays"},
    CL16: {"Code de moyen de paiement"},
    CL17: {"Code de catégorie de TVA de la ventilation", "Code de catégorie de TVA de la remise"},
    CL18: {"Code de catégorie de TVA de l'article"},
    CL22: {"Code de motif d'exonération de TVA"},
    CL23: {"Unité de mesure de la quantité facturée", "Unité de mesure de la quantité de base du prix unitaire",
           "Unité de mesure de la quantité créditée"},
}

# Lot 2 : s'y ajoutent les noms d'éléments et d'attributs des remises, des charges et des lignes.
_PEPPOL_ARTEFACT = re.compile(
    r"PEPPOL|\bR\d{3}\b|currencyID|TaxTotal|TaxCurrencyCode|EndpointID|Schematron|XPath"
    r"|ChargeIndicator|AllowanceCharge|MultiplierFactor|BaseAmount|BaseQuantity|InvoicedQuantity|unitCode|u:slack")


def _run(name, tmp_path):
    return validate_document(str(FIX / name), output_dir=str(tmp_path))


def _peppol_entries(report):
    return [e for e in report["erreurs"] if e["regle"] in LOT_RULE_IDS]


def _reference():
    return parse_ubl_invoice(str(FIX / REFERENCE))


# ============================================================
# Texte exact de chaque formulation, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule_and_every_template():
    assert {rule for _f, rule, _t, _m, _r in RULE_MESSAGES} == set(RULES_WITH_MESSAGES)
    assert len(LOT_RULE_IDS) == 40 and len(RULES_WITH_MESSAGES) == 39     # lot 5 — avant : 31 et 30 (lot 4 : 26 et 25)
    assert {template for _f, _rule, template, _m, _r in RULE_MESSAGES} == set(TEMPLATE_IDS)
    assert all(template.startswith("peppol." + rule) for _f, rule, template, _m, _r in RULE_MESSAGES)


@pytest.mark.parametrize("fixture, rule_id, template_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule[-4:]}:{fixture[8:-4]}:{index}"
                              for index, (fixture, rule, _t, _m, _r) in enumerate(RULE_MESSAGES)])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, template_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    entries = [e for e in _peppol_entries(report) if e["regle"] == rule_id and e["message"] == message]
    assert entries, [(e["regle"], e["message"]) for e in _peppol_entries(report)]
    for entry in entries:
        assert entry["recommandation"] == recommendation
        assert entry["niveau"] == "REGLE METIER" and entry["code"] == "REJ_SEMAN"
    # Le texte publié est bien celui du template annoncé (aucune phrase construite hors du registre).
    template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
    literal = [part for part in re.split(r"\{[a-z_]+\}", template.message_pattern) if part.strip()]
    assert all(part in message for part in literal), (template_id, message)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert any(e["message"] == message and e["recommandation"] == recommendation for e in written["erreurs"])


def test_every_published_peppol_text_reads_like_plain_french(tmp_path):
    """Tous les messages et recommandations des règles Peppol, dans tous les
    rapports des fixtures du lot : même critère anti-artefacts que l'avoir et
    la facture EN 16931, plus les artefacts propres à Peppol."""
    seen = set()
    for path in sorted(FIX.glob("pep_r16_*.xml")):
        report = _run(path.name, tmp_path / path.stem).report
        for entry in _peppol_entries(report):
            for text in (entry["message"], entry["recommandation"]):
                assert_reads_like_plain_french(text, context=path.name)
                assert _PEPPOL_ARTEFACT.search(text) is None, (path.name, text)
            # La recommandation dit quoi faire et se termine comme celles de la facture EN 16931.
            assert entry["recommandation"].endswith(("puis relancez la validation.", "Relancez ensuite la validation."))
            assert entry["recommandation"].split(" ", 1)[0] in (
                "Indiquez", "Ajoutez", "Exprimez", "Écrivez", "Regroupez", "Conservez", "Vérifiez", "Renseignez", "Si")
            # Titre de la carte : un nom de champ lisible, commençant par une majuscule.
            assert entry["nom_champ"] in FIELD_NAMES[entry["regle"]], (path.name, entry["nom_champ"])
            assert entry["nom_champ"][0].isupper() and _PEPPOL_ARTEFACT.search(entry["nom_champ"]) is None
            assert ":" not in entry["nom_champ"] and "_" not in entry["nom_champ"]
            seen.add((entry["regle"], entry["message"]))
    # Chaque message de la table a bien été rencontré, et rien d'autre n'a été publié pour ces règles hormis
    # les six autres montants de la fixture « devise absente » et de la fixture « devises vides ».
    table = {(rule, message) for _f, rule, _t, message, _r in RULE_MESSAGES}
    assert table <= seen
    assert all(rule == R051 and "n'est pas indiquée" in message for rule, message in seen - table)
    assert len(seen - table) == 6


def test_messages_quote_the_data_of_the_document(tmp_path):
    report = _run("pep_r16_r055_signes_opposes.xml", tmp_path / "signe").report
    (entry,) = _peppol_entries(report)
    assert "40.00 EUR" in entry["message"] and "-38.50 USD" in entry["message"]
    report = _run("pep_r16_r051_devise_total_differente.xml", tmp_path / "devise").report
    (entry,) = _peppol_entries(report)
    assert ("240.00", "USD", "EUR") == tuple(re.findall(r"240\.00|USD|EUR", entry["message"]))
    assert (entry["valeur_recue"], entry["valeur_attendue"]) == ("USD", "EUR")
    report = _run("pep_r16_r053_deux_totaux_ventiles.xml", tmp_path / "totaux").report
    (entry,) = _peppol_entries(report)
    assert "2 totaux de TVA" in entry["message"] and entry["valeur_recue"] == "2"


# ============================================================
# Formulations composées par les règles (hors fixture : modèle lu puis modifié)
# ============================================================

def _amount(text, currency, *, element="cbc:TaxAmount", parent="cac:TaxTotal", has_subtotal=None, line_position=None):
    return UblAmountOccurrence(
        element=element, parent=parent, parent_has_tax_subtotal=has_subtotal, raw_text=text, currency_id=currency,
        location=XmlLocation(path="/ubl:Invoice/x/" + element, line=7, credit_note_line=line_position))


def _context_model(*, document=("EUR",), tax=("USD",), totals=()):
    model = _reference()
    model.document_contexts = [UblDocumentContext(
        is_root=True, buyer_references=["REF"], document_currency_codes=list(document),
        tax_currency_codes=list(tax), tax_totals=list(totals), location=XmlLocation(path="/ubl:Invoice", line=3))]
    return model


def _total(*amounts, subtotals=False):
    return UblTaxTotalOccurrence(has_subtotals=subtotals, tax_amounts=list(amounts),
                                 location=XmlLocation(path="/ubl:Invoice/cac:TaxTotal", line=5))


SIGN_PREFIX = "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : "


@pytest.mark.parametrize("document, tax, totals, missing", [
    # Aucun montant dans la devise de la facture.
    (("EUR",), ("USD",), [("38.50", "USD", False)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR)."),
    # Aucun montant dans aucune des deux devises.
    (("EUR",), ("USD",), [("31.00", "GBP", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR) ni dans la devise de "
     "comptabilisation (USD)."),
    (("EUR",), ("USD",), [],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture (EUR) ni dans la devise de "
     "comptabilisation (USD)."),
    # Devise de la facture absente : aucun montant ne peut la porter.
    ((), ("USD",), [("40.00", "EUR", True), ("38.50", "USD", False)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture, qui n'est pas indiquée."),
    ((), ("USD",), [("40.00", "EUR", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de la facture, qui n'est pas indiquée, ni dans la "
     "devise de comptabilisation (USD)."),
    # Devise de comptabilisation présente et vide.
    (("EUR",), ("",), [("40.00", "EUR", True)],
     "aucun montant total de TVA n'est exprimé dans la devise de comptabilisation, déclarée sans valeur."),
])
def test_r055_names_the_currency_in_which_no_vat_total_is_expressed(document, tax, totals, missing):
    model = _context_model(document=document, tax=tax, totals=[
        _total(_amount(text, currency, has_subtotal=subtotals or None), subtotals=subtotals)
        for text, currency, subtotals in totals])
    (error,) = CHECKS[R055](model)
    assert error.message == SIGN_PREFIX + missing
    assert error.recommendation == ADVICE_SIGN_OPERAND
    assert_reads_like_plain_french(error.message)


def test_r055_quotes_every_amount_of_each_sequence():
    model = _context_model(totals=[
        _total(_amount("40.00", "EUR", has_subtotal=True), _amount(" 2.00\n", "EUR", has_subtotal=True), subtotals=True),
        _total(_amount("-38.50", "USD")), _total(_amount("-1.25", "USD"))])
    (error,) = CHECKS[R055](model)
    assert error.message == (
        "Le montant total de TVA (40.00 EUR et 2.00 EUR) et le montant total de TVA dans la devise de "
        "comptabilisation (-38.50 USD et -1.25 USD) sont de signes opposés.")
    assert error.received_value == "-38.50 USD et -1.25 USD" and error.recommendation == ADVICE_SIGN


# (élément, parent, position de la ligne de facture) -> (désignation en tête de phrase, nom du champ, accord)
AMOUNT_LABELS = [
    ("cbc:Amount", "cac:AllowanceCharge", None, "Le montant de la remise ou de la charge",
     "Montant de la remise ou de la charge", "exprimé"),
    ("cbc:Amount", "cac:AllowanceCharge", 2, "Le montant de la remise ou de la charge de la ligne de facture n° 2",
     "Montant de la remise ou de la charge", "exprimé"),
    ("cbc:Amount", "cac:PaymentTerms", None, "Le montant", "Montant", "exprimé"),
    ("cbc:BaseAmount", "cac:AllowanceCharge", None, "Le montant de base de la remise ou de la charge",
     "Montant de base de la remise ou de la charge", "exprimé"),
    ("cbc:BaseAmount", "cac:Autre", None, "Le montant de base", "Montant de base", "exprimé"),
    ("cbc:PriceAmount", "cac:Price", 3, "Le prix unitaire de la ligne de facture n° 3", "Prix unitaire", "exprimé"),
    ("cbc:TaxAmount", "cac:TaxSubtotal", None, "Le montant de TVA d'une ventilation",
     "Montant de TVA d'une ventilation", "exprimé"),
    ("cbc:TaxAmount", "cac:TaxTotal", None, "Le montant total de TVA", "Montant total de TVA", "exprimé"),
    ("cbc:TaxableAmount", "cac:TaxSubtotal", None, "La base imposable d'une ventilation de TVA",
     "Base imposable d'une ventilation de TVA", "exprimée"),
    ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal", None, "Le total des lignes", "Total des lignes", "exprimé"),
    ("cbc:LineExtensionAmount", "cac:InvoiceLine", 1, "Le montant net de la ligne de facture n° 1", "Montant net",
     "exprimé"),
    ("cbc:TaxExclusiveAmount", "cac:LegalMonetaryTotal", None, "Le montant total hors TVA", "Montant total hors TVA",
     "exprimé"),
    ("cbc:TaxInclusiveAmount", "cac:LegalMonetaryTotal", None, "Le montant total TTC", "Montant total TTC", "exprimé"),
    ("cbc:AllowanceTotalAmount", "cac:LegalMonetaryTotal", None, "Le total des remises", "Total des remises",
     "exprimé"),
    ("cbc:ChargeTotalAmount", "cac:LegalMonetaryTotal", None, "Le total des charges", "Total des charges", "exprimé"),
    ("cbc:PrepaidAmount", "cac:LegalMonetaryTotal", None, "Le montant déjà payé", "Montant déjà payé", "exprimé"),
    ("cbc:PayableRoundingAmount", "cac:LegalMonetaryTotal", None, "L'arrondi du montant à payer",
     "Arrondi du montant à payer", "exprimé"),
    ("cbc:PayableAmount", "cac:LegalMonetaryTotal", None, "Le montant à payer", "Montant à payer", "exprimé"),
]


@pytest.mark.parametrize("element, parent, position, designation, field_name, agreement", AMOUNT_LABELS,
                         ids=[f"{element[4:]}:{parent[4:]}:{position}" for element, parent, position, *_ in AMOUNT_LABELS])
def test_r051_names_each_amount_with_its_article_and_agreement(element, parent, position, designation, field_name,
                                                              agreement):
    model = _context_model(tax=())
    model.amount_occurrences = [_amount("12.50", "USD", element=element, parent=parent,
                                        has_subtotal=True if parent == "cac:TaxTotal" else None, line_position=position)]
    (error,) = CHECKS[R051](model)
    assert error.message == f"{designation} (12.50) est {agreement} en USD, alors que la devise de la facture est EUR."
    assert error.field_name == field_name and error.recommendation == ADVICE_CURRENCY
    assert_reads_like_plain_french(error.message)


def test_r051_amount_label_table_covers_the_context_of_the_official_rule():
    names = {element for element, *_ in AMOUNT_LABELS}
    assert names == {"cbc:Amount", "cbc:BaseAmount", "cbc:PriceAmount", "cbc:TaxAmount", "cbc:TaxableAmount",
                     "cbc:LineExtensionAmount", "cbc:TaxExclusiveAmount", "cbc:TaxInclusiveAmount",
                     "cbc:AllowanceTotalAmount", "cbc:ChargeTotalAmount", "cbc:PrepaidAmount",
                     "cbc:PayableRoundingAmount", "cbc:PayableAmount"}
    assert len(names) == 13                                             # quatorze alternatives, cbc:TaxAmount deux fois


def test_r051_other_formulations():
    model = _context_model(tax=())
    payable = dict(element="cbc:PayableAmount", parent="cac:LegalMonetaryTotal")
    # Montant sans attribut de devise (impossible après le XSD) : la comparaison est fausse.
    model.amount_occurrences = [_amount("12.50", None, **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == "Le montant à payer (12.50) n'indique aucune devise, alors que la devise de la facture est EUR."
    assert error.received_value is None and error.expected_value == "EUR"
    # Plusieurs devises de la facture (impossible après le XSD) : l'une d'elles suffit ; sinon elles sont citées.
    model = _context_model(document=("EUR", "CHF"), tax=())
    model.amount_occurrences = [_amount("12.50", "CHF", **payable)]
    assert CHECKS[R051](model) == []
    model.amount_occurrences = [_amount("12.50", "USD", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en USD, alors que la devise de la facture est EUR ou CHF.")
    # Devise de la facture présente mais sans valeur : elle n'est pas indiquée.
    model = _context_model(document=(" ",), tax=())
    model.amount_occurrences = [_amount("12.50", "USD", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en USD, mais la devise de la facture n'est pas indiquée : les deux "
        "devises ne peuvent pas être comparées.")
    assert error.recommendation == ADVICE_DOCUMENT_CURRENCY and error.expected_value is None
    # Code de la devise de la facture entouré d'espaces : mêmes codes, écrits différemment.
    model = _context_model(document=("\n EUR ",), tax=())
    model.amount_occurrences = [_amount("12.50", "EUR", **payable)]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "Le montant à payer (12.50) est exprimé en EUR, mais ce code de devise et celui de la facture ne sont pas "
        "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.")
    assert error.recommendation == ADVICE_WRITING and (error.received_value, error.expected_value) == ("EUR", "EUR")
    # Même formulation pour un montant féminin : l'accord suit le nom du montant.
    model.amount_occurrences = [_amount("12.50", "EUR", element="cbc:TaxableAmount", parent="cac:TaxSubtotal")]
    (error,) = CHECKS[R051](model)
    assert error.message == (
        "La base imposable d'une ventilation de TVA (12.50) est exprimée en EUR, mais ce code de devise et celui de "
        "la facture ne sont pas écrits exactement de la même façon : l'un des deux comporte des espaces ou des "
        "retours à la ligne.")
    assert_reads_like_plain_french(error.message)


def test_r054_and_r005_wording_for_a_document_placed_inside_the_invoice():
    model = _reference()
    nested = UblDocumentContext(
        is_root=False, buyer_references=["REF"], document_currency_codes=["EUR"], tax_currency_codes=["USD"],
        tax_totals=[_total(_amount("1.00", "EUR", has_subtotal=True), subtotals=True), _total(), _total()],
        location=XmlLocation(path="/ubl:Invoice/x/ubl:Invoice", line=9))
    model.document_contexts = list(model.document_contexts) + [nested]
    (error,) = CHECKS[R054](model)
    assert error.message == (
        "Une devise de comptabilisation de la TVA est indiquée (USD), mais ce document contient 2 totaux de TVA sans "
        "ventilation, alors qu'il n'en faut qu'un seul.")
    assert error.xml_tag == "/ubl:Invoice/x/ubl:Invoice/cac:TaxTotal"
    nested.tax_currency_codes, nested.tax_totals = [], nested.tax_totals[:2]
    (error,) = CHECKS[R054](model)
    assert error.message == (
        "Un document placé à l'intérieur de la facture contient un total de TVA sans ventilation, alors qu'aucune "
        "devise de comptabilisation de la TVA n'est indiquée.")


# ============================================================
# Registre des templates Peppol : fermé ; les autres registres ne changent pas
# ============================================================

def test_peppol_templates_are_a_closed_registry_and_the_other_registries_are_untouched():
    assert mt.PEPPOL_INVOICE_REGISTRY.template_ids() == TEMPLATE_IDS and len(TEMPLATE_IDS) == 65   # lot 5 — avant : 47
    assert tuple(sorted(t.template_id for t in mt.PEPPOL_INVOICE_TEMPLATES)) == TEMPLATE_IDS
    assert {template_id.split(".")[1] for template_id in TEMPLATE_IDS} == set(RULES_WITH_MESSAGES)
    assert all(t.message_type == "BUSINESS" and t.optional_placeholders == frozenset() for t in mt.PEPPOL_INVOICE_TEMPLATES)
    assert mt.peppol_template_id(R003) == "peppol.PEPPOL-EN16931-R003"
    assert mt.peppol_template_id(R053, "aucun") == "peppol.PEPPOL-EN16931-R053.aucun"
    fresh = mt.build_peppol_invoice_registry()
    assert fresh is not mt.PEPPOL_INVOICE_REGISTRY and fresh.template_ids() == TEMPLATE_IDS
    # Les registres existants gardent exactement leur contenu (compteurs figés) ; aucun texte Peppol n'y entre,
    # aucun texte EN 16931 n'entre dans le registre Peppol.
    assert mt.PILOT_REGISTRY.template_ids() == ("legacy.BR-S-9", "legacy.G1.01", "legacy.G1.07")
    assert len(mt.EN16931_REGISTRY.template_ids()) == 37 and len(mt.EN16931_INVOICE_REGISTRY.template_ids()) == 65
    for registry in (mt.PILOT_REGISTRY, mt.EN16931_REGISTRY, mt.EN16931_INVOICE_REGISTRY):
        assert not any(template_id.startswith("peppol.") for template_id in registry.template_ids())
        assert not set(registry.template_ids()) & set(TEMPLATE_IDS)
    # R16-b, lot 3 — attendu actualisé (avant : tous les identifiants commençaient par « peppol.PEPPOL-EN16931-R ») : s'y
    # ajoutent la règle de format F001 et les quatre règles « UBL-… » du noyau CEN que Peppol applique.
    # R16-b, lot 4 — attendu actualisé (avant : trois préfixes, et les seuls gabarits du lot 3 hors « …-R ») : s'y ajoutent
    # les règles de listes de codes « CL… » et la règle P0112, dont tous les gabarits sont ceux du lot 4.
    # R16-b, lot 5 — attendu actualisé (avant : cinq préfixes, et les seuls gabarits des lots 3 et 4 hors « …-R ») : s'y ajoutent
    # les règles de listes de codes du noyau CEN « BR-CL-… », dont tous les gabarits sont ceux du lot 5.
    assert all(template_id.startswith(("peppol.PEPPOL-EN16931-R", "peppol.PEPPOL-EN16931-F001", "peppol.UBL-",
                                       "peppol.PEPPOL-EN16931-CL00", "peppol.PEPPOL-EN16931-P0112", "peppol.BR-CL-"))
               for template_id in TEMPLATE_IDS)
    assert sorted(t for t in TEMPLATE_IDS if not t.startswith("peppol.PEPPOL-EN16931-R")) == sorted(
        [t for t in LOT3_TEMPLATE_IDS if t.split(".")[1] in (F001, DT01, SR12, SR18, SR48)] + list(LOT4_TEMPLATE_IDS)
        + list(LOT5_TEMPLATE_IDS))
    # La règle interceptée en amont (R001) et la règle qui n'émet jamais de violation (R004) n'ont aucun texte.
    for without_text in ("PEPPOL-EN16931-R001", "PEPPOL-EN16931-R004"):
        assert not any(without_text in template_id for template_id in TEMPLATE_IDS)


def test_r007_message_quotes_the_value_as_read_and_the_standard_identifier_of_the_registry():
    """La valeur lue est citée telle qu'un lecteur la verrait (texte entier,
    espaces normalisés) ; la recommandation cite l'identifiant du processus de
    facturation courant, tiré du registre des profils, jamais une autre valeur."""
    from profiles import registry
    model = _reference()
    model.document_contexts[0].profile_ids = ["\n  urn:exemple:processus\t inconnu  "]
    (error,) = CHECKS[R007](model)
    assert error.message == (
        "L'identifiant du processus de facturation (« urn:exemple:processus inconnu ») n'est pas l'un des "
        "identifiants de processus admis par Peppol.")
    assert error.recommendation == (
        "Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
        "facturation Peppol courante : « " + registry.PEPPOL_BIS_PROCESS_IDS[0] + " »), puis relancez la validation.")
    assert (error.field_name, error.bt, error.received_value) == (
        "Identifiant du processus de facturation", "BT-23", "urn:exemple:processus inconnu")
    assert_reads_like_plain_french(error.message)
    assert_reads_like_plain_french(error.recommendation)
    # Identifiant sans valeur (impossible pour un document reconnu) : rien n'est cité entre guillemets.
    model.document_contexts[0].profile_ids = ["  "]
    (error,) = CHECKS[R007](model)
    assert error.message == (
        "L'identifiant du processus de facturation n'est pas l'un des identifiants de processus admis par Peppol.")
    assert error.received_value is None
    # Le gabarit ne contient aucun identifiant : la valeur citée vient de la règle.
    template = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R007")
    assert "urn:" not in template.message_pattern + template.recommendation_pattern
    assert template.required_placeholders == frozenset({"observed", "standard"})


def test_peppol_template_render_is_exact_and_fails_closed():
    rendered = mt.PEPPOL_INVOICE_REGISTRY.render(
        "peppol.PEPPOL-EN16931-R053.plusieurs", {"sujet": "La facture", "count": 3})
    assert rendered.message == "La facture contient 3 totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul."
    assert rendered.recommendation == ADVICE_GROUP
    with pytest.raises(mt.TemplateRenderError):
        mt.PEPPOL_INVOICE_REGISTRY.render("peppol.PEPPOL-EN16931-R053.plusieurs", {"sujet": "La facture"})
    for outside in ("peppol.PEPPOL-EN16931-R004", "peppol.PEPPOL-EN16931-R053", "en16931.BR-02", "legacy.G1.01"):
        with pytest.raises(mt.TemplateRenderError):
            mt.PEPPOL_INVOICE_REGISTRY.render(outside, {"sujet": "La facture", "document": "la facture",
                                                        "de_document": "de la facture"})
    # Un texte Peppol n'existe dans aucun autre registre.
    with pytest.raises(mt.TemplateRenderError):
        mt.EN16931_INVOICE_REGISTRY.render("peppol.PEPPOL-EN16931-R003", {"sujet": "La facture"})


def test_peppol_texts_never_reach_the_report_of_another_profile(tmp_path):
    report = validate_document(str(EN_FIX / "inv_en16931_valide.xml"), output_dir=str(tmp_path)).report
    assert "Peppol" not in json.dumps({k: v for k, v in report.items() if k != "_filepath"}, ensure_ascii=False)
    assert report["portee_validation"]["mention"].endswith("La conformité complète à EN 16931 n'a pas été établie.")


# ====================================================================================================
# LOT 2 — formulations composées par les règles des remises, des charges et des lignes
# ====================================================================================================
# Hors fixture : modèle de la facture de référence, complété à la main. Textes écrits à la main.

LINE_1 = "/ubl:Invoice/cac:InvoiceLine"


def _texts(value):
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _money(text, element, path, currency="EUR"):
    return UblAmountOccurrence(element=element, parent=None, raw_text=text, currency_id=currency,
                               location=XmlLocation(path=path + "/" + element, line=7))


def _item(indicator="false", amount="20.00", base=None, percent=None, *, line=None, line_element="cac:InvoiceLine",
          root=True, position=1, currency="EUR"):
    indicators = _texts(indicator)
    path = (line.path if line is not None else "/ubl:Invoice") + f"/cac:AllowanceCharge[{position}]"
    return UblAllowanceChargeValues(
        charge_indicators=indicators, charge_indicator_text_nodes=[[value] if value else [] for value in indicators],
        multiplier_factors=_texts(percent),
        amounts=[_money(text, "cbc:Amount", path, currency) for text in _texts(amount)],
        base_amounts=[_money(text, "cbc:BaseAmount", path, currency) for text in _texts(base)],
        document_is_root=root, line_location=line, line_element=line_element if line is not None else None,
        location=XmlLocation(path=path, line=5, document_level=line is None))


def _items_model(*items):
    model = _reference()
    model.allowance_charge_contexts = list(items)
    return model


def _line(net="200.00", quantity="2", price="100.00", base=None, items=(), *, element="cac:InvoiceLine", path=LINE_1,
          identifier="1", currency="EUR"):
    return UblLineContext(
        element=element, line_ids=_texts(identifier),
        line_extension_amounts=[_money(text, "cbc:LineExtensionAmount", path, currency) for text in _texts(net)],
        invoiced_quantities=[UblQuantityOccurrence(raw_text=text, unit_code="C62") for text in _texts(quantity)],
        price_amounts=[_money(text, "cbc:PriceAmount", path + "/cac:Price") for text in _texts(price)],
        base_quantities=[UblQuantityOccurrence(raw_text=text, unit_code="C62",
                                               location=XmlLocation(path=path + "/cac:Price/cbc:BaseQuantity", line=9))
                         for text in _texts(base)],
        allowance_charges=list(items), location=XmlLocation(path=path, line=8, document_level=True))


def _lines_model(*lines):
    model = _reference()
    model.line_contexts = list(lines)
    return model


def _line_items(*pairs, currency="EUR"):
    location = XmlLocation(path=LINE_1, line=8, document_level=True)
    return [_item(indicator, amount, line=location, position=position, currency=currency)
            for position, (indicator, amount) in enumerate(pairs, 1)]


def _one(rule_id, model):
    (error,) = CHECKS[rule_id](model)
    assert_reads_like_plain_french(error.message)
    assert_reads_like_plain_french(error.recommendation)
    return error


def test_lot2_templates_are_closed_and_their_placeholders_are_exact():
    assert LOT2_TEMPLATE_IDS == (
        T + R040, T + R041, T + R042, T + R043, T + R120, T + R120 + ".indicateur", T + R121, T + R130,
        T + R130 + ".ecriture")
    placeholders = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).required_placeholders
                    for template_id in LOT2_TEMPLATE_IDS}
    assert placeholders == {
        T + R040: {"element", "percent", "base", "expected", "cette"},
        T + R041: {"element", "percent", "cette"},
        T + R042: {"element", "base", "cette"},
        T + R043: {"constat", "element"},
        T + R120: {"observed", "ligne", "quantite", "prix", "ajustements", "expected"},
        T + R120 + ".indicateur": {"observed", "ligne", "quantite", "prix", "ajustements", "expected"},
        T + R121: {"observed", "ligne", "constat"},
        T + R130: {"lieu", "base_unit", "compared"},
        T + R130 + ".ecriture": {"lieu", "unit"},
    }
    # Les deux formulations de R120 ont le même message ; seule la recommandation diffère.
    standard = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + R120)
    indicator = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + R120 + ".indicateur")
    assert standard.message_pattern == indicator.message_pattern
    assert standard.recommendation_pattern == ADVICE_NET and indicator.recommendation_pattern == ADVICE_NET_INDICATOR
    # Aucun gabarit du lot ne cite la marge de calcul ni un identifiant ; les seules valeurs littérales sont
    # les deux écritures admises de l'indicateur.
    for template_id in LOT2_TEMPLATE_IDS:
        template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        both = template.message_pattern + template.recommendation_pattern
        assert "0.02" not in both and "0,02" not in both and "marge" not in both and "tolérance" not in both
        assert _PEPPOL_ARTEFACT.search(both) is None, template_id


def test_lot2_designations_are_those_of_the_en16931_invoice_rules(tmp_path):
    """Une remise de niveau document et une ligne sont désignées exactement comme dans les règles EN 16931 de la
    facture, pour le même document."""
    source = (FIX / "pep_r16_r040_montant_incoherent.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    reason = "    <cbc:AllowanceChargeReason>Remise commerciale</cbc:AllowanceChargeReason>\n"
    assert source.count(reason) == 1
    path = tmp_path / "sans_motif.xml"
    path.write_bytes(source.replace(reason, "").encode("utf-8"))
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    messages = {e["regle"]: e["message"] for e in report["erreurs"]}
    assert sorted(messages) == ["BR-33", R040]
    assert messages["BR-33"] == "Le motif de la remise appliquée à l'ensemble de la facture (20.00 EUR) n'est pas indiqué."
    assert messages[R040].startswith("Le montant de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne ")
    # Ligne : BR-22 et R120 nomment la même « ligne de facture n° 1 ».
    report = _run("pep_r16_r120_quantite_absente.xml", tmp_path / "ligne").report
    messages = {e["regle"]: e["message"] for e in report["erreurs"]}
    assert messages["BR-22"] == "La quantité est absente de la ligne de facture n° 1."
    assert " de la ligne de facture n° 1 ne correspond pas " in messages[R120]
    # Ligne imbriquée : même désignation que BR-CO-10 et les règles de ligne EN 16931.
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r120_ligne_imbriquee.xml"))
    from rules.common import en16931_creditnote as common
    labels = [label for _xpath, label, _line in common._invoice_lines(nested)]
    assert labels == ["ligne de facture n° 1", "ligne de facture placée à l'intérieur d'un autre élément (identifiant « N1 »)"]
    assert (" de la " + labels[1] + " ne correspond pas ") in _one(R120, nested).message


@pytest.mark.parametrize("items, index, label", [
    ([("false", "10.00")], 0, "remise appliquée à l'ensemble de la facture (10.00 EUR)"),
    ([("true", "15.00")], 0, "charge appliquée à l'ensemble de la facture (15.00 EUR)"),
    ([("0", "10.00")], 0, "remise appliquée à l'ensemble de la facture (10.00 EUR)"),          # xs:boolean, comme EN 16931
    ([("1", "15.00")], 0, "charge appliquée à l'ensemble de la facture (15.00 EUR)"),
    ([("oui", "15.00")], 0, "remise ou charge appliquée à l'ensemble de la facture (15.00 EUR)"),
    ([("false", None)], 0, "remise appliquée à l'ensemble de la facture"),                      # sans montant lisible
    ([("false", " 10.00\n")], 0, "remise appliquée à l'ensemble de la facture (10.00 EUR)"),
    # Rang parmi les remises (ou parmi les charges) du même élément, lorsqu'il y en a plusieurs.
    ([("false", "10.00"), ("true", "15.00"), ("false", "7.00")], 0, "1re remise appliquée à l'ensemble de la facture (10.00 EUR)"),
    ([("false", "10.00"), ("true", "15.00"), ("false", "7.00")], 2, "2e remise appliquée à l'ensemble de la facture (7.00 EUR)"),
    ([("false", "10.00"), ("true", "15.00"), ("false", "7.00")], 1, "charge appliquée à l'ensemble de la facture (15.00 EUR)"),
])
def test_document_level_allowance_or_charge_designation(items, index, label):
    built = [_item(indicator, amount, None, "10", position=position) for position, (indicator, amount) in enumerate(items, 1)]
    errors = CHECKS[R041](_items_model(*built))
    assert errors[index].message == f"La {label} indique un pourcentage (10 %) sans le montant de base auquel il s'applique."
    assert_reads_like_plain_french(errors[index].message)


def test_line_level_and_nested_designations_and_agreements():
    line = XmlLocation(path=LINE_1, line=8, document_level=True)
    # Ligne de niveau document ; deux remises sur la même ligne : chacune porte son rang.
    model = _items_model(_item("false", "5.00", None, "10", line=line, position=1),
                         _item("false", "7.00", None, "10", line=line, position=2),
                         _item("true", "3.00", None, "10", line=line, position=3))
    assert [e.message for e in CHECKS[R041](model)] == [
        "La 1re remise de 5.00 EUR appliquée à la ligne de facture n° 1 indique un pourcentage (10 %) sans le montant "
        "de base auquel il s'applique.",
        "La 2e remise de 7.00 EUR appliquée à la ligne de facture n° 1 indique un pourcentage (10 %) sans le montant "
        "de base auquel il s'applique.",
        "La charge de 3.00 EUR appliquée à la ligne de facture n° 1 indique un pourcentage (10 %) sans le montant de "
        "base auquel il s'applique."]
    assert [e.recommendation for e in CHECKS[R041](model)] == [
        ADVICE_ADD_BASE, ADVICE_ADD_BASE, ADVICE_ADD_BASE.replace("cette remise", "cette charge")]
    assert [(e.bt, e.field_name) for e in CHECKS[R041](model)] == [
        ("BT-137", "Montant de base de la remise"), ("BT-137", "Montant de base de la remise"),
        ("BT-142", "Montant de base de la charge")]
    # Indicateur qui ne dit ni remise ni charge : désignation et recommandation neutres, deux termes métier.
    error = _one(R042, _items_model(_item("x", "5.00", "50.00", None, line=line)))
    assert error.message == ("La remise ou charge de 5.00 EUR appliquée à la ligne de facture n° 1 indique un montant de "
                             "base (50.00 EUR) sans le pourcentage qui s'y applique.")
    assert error.recommendation == ("Indiquez le pourcentage de cette remise ou charge, ou retirez son montant de base, "
                                    "puis relancez la validation.")
    assert (error.bt, error.field_name) == ("BT-138/BT-143", "Pourcentage de la remise ou de la charge")
    # Élément de document placé dans la facture ; ligne inconnue des lignes de la facture.
    error = _one(R041, _items_model(_item("true", "5.00", None, "10", root=False)))
    assert error.message == ("La charge appliquée à l'ensemble d'un document placé à l'intérieur de la facture (5.00 EUR) "
                             "indique un pourcentage (10 %) sans le montant de base auquel il s'applique.")
    elsewhere = XmlLocation(path="/ubl:Invoice/x/cac:CreditNoteLine", line=9)
    error = _one(R041, _items_model(_item("false", "5.00", None, "10", line=elsewhere, line_element="cac:CreditNoteLine")))
    assert error.message == ("La remise de 5.00 EUR appliquée à la ligne d'avoir placée à l'intérieur de la facture "
                             "indique un pourcentage (10 %) sans le montant de base auquel il s'applique.")


def test_r040_formulations():
    # Charge, montant plus élevé que le calcul ; résultat exact au centime.
    error = _one(R040, _items_model(_item("true", "25.00", "200.00", "10")))
    assert error.message == ("Le montant de la charge appliquée à l'ensemble de la facture (25.00 EUR) ne correspond pas à "
                             "10 % de son montant de base (200.00 EUR), soit 20.00 EUR.")
    assert error.recommendation == ADVICE_CHARGE_AMOUNT
    # Résultat qui n'est pas exact au centime : toutes ses décimales, aucun arrondi d'affichage.
    error = _one(R040, _items_model(_item("false", "1.00", "33.333", "7.5")))
    assert error.message.endswith("ne correspond pas à 7.5 % de son montant de base (33.333 EUR), soit 2.499975 EUR.")
    assert error.expected_value == "2.499975"
    # Pourcentage et montants négatifs, espaces XML : valeurs citées telles qu'un lecteur les verrait.
    error = _one(R040, _items_model(_item("false", " 5.00\n", "\t200.00 ", " -10 ")))
    assert error.message == ("Le montant de la remise appliquée à l'ensemble de la facture (5.00 EUR) ne correspond pas à "
                             "-10 % de son montant de base (200.00 EUR), soit -20.00 EUR.")
    # Devises différentes pour le montant et sa base : le résultat calculé est cité sans devise.
    item = _item("false", "5.00", "200.00", "10")
    item.base_amounts[0].currency_id = "USD"
    error = _one(R040, _items_model(item))
    assert error.message.endswith("ne correspond pas à 10 % de son montant de base (200.00 USD), soit 20.00.")
    # Montant absent (impossible après le schéma) : compté pour 0, la remise est désignée sans montant.
    error = _one(R040, _items_model(_item("false", None, "200.00", "10")))
    assert error.message == ("Le montant de la remise appliquée à l'ensemble de la facture ne correspond pas à 10 % de son "
                             "montant de base (200.00 EUR), soit 20.00 EUR.")


def test_r043_formulations():
    error = _one(R043, _items_model(_item("TRUE", "15.00")))
    assert error.message == INDICATOR_SENTENCE.format(
        value="TRUE", element="remise ou charge appliquée à l'ensemble de la facture (15.00 EUR)")
    assert (error.bt, error.field_name, error.received_value) == ("BG-20/BG-21", "Indicateur de remise ou de charge", "TRUE")
    # Indicateur absent ou vide (impossible après le schéma) : rien n'est cité entre guillemets.
    for indicator in (None, ""):
        error = _one(R043, _items_model(_item(indicator, "15.00")))
        assert error.message == (
            "L'indicateur qui distingue une remise d'une charge n'est pas renseigné pour la remise ou charge appliquée à "
            "l'ensemble de la facture (15.00 EUR), alors que seules les valeurs « true » et « false » sont admises.")
        assert error.received_value is None and error.recommendation == ADVICE_INDICATOR
    # Ligne : groupe métier des remises ou des charges de ligne.
    line = XmlLocation(path=LINE_1, line=8, document_level=True)
    assert _one(R043, _items_model(_item("0", "5.00", line=line))).bt == "BG-27"
    assert _one(R043, _items_model(_item("1", "5.00", line=line))).bt == "BG-28"


NET_PREFIX = "Le montant net (210.00 EUR) de la ligne de facture n° 1 ne correspond pas à la quantité "


@pytest.mark.parametrize("kwargs, items, tail", [
    (dict(), (), "(2) multipliée par le prix unitaire (100.00 EUR), soit 200.00 EUR."),
    # Quantité de base déclarée ; nulle (comptée pour 1) ; négative.
    (dict(base="10"), (), "(2) multipliée par le prix unitaire (100.00 EUR pour une quantité de base de 10), soit 20.00 EUR."),
    (dict(base="0"), (), "(2) multipliée par le prix unitaire (100.00 EUR, la quantité de base, nulle, étant comptée pour 1), "
                         "soit 200.00 EUR."),
    (dict(base="-4"), (), "(2) multipliée par le prix unitaire (100.00 EUR pour une quantité de base de -4), soit -50.00 EUR."),
    # Quantité ou prix absents : valeur par défaut de la règle officielle, dite en toutes lettres.
    (dict(quantity=None), (), "(non indiquée, comptée pour 1) multipliée par le prix unitaire (100.00 EUR), soit 100.00 EUR."),
    (dict(price=None), (), "(2) multipliée par le prix unitaire (non indiqué, compté pour 0), soit 0.00 EUR."),
    # Charges et remises de la ligne : singulier, pluriel, somme arrondie au centime.
    (dict(), (("true", "5.00"),), "(2) multipliée par le prix unitaire (100.00 EUR), plus la charge (5.00 EUR), soit 205.00 EUR."),
    (dict(), (("false", "20.00"),), "(2) multipliée par le prix unitaire (100.00 EUR), moins la remise (20.00 EUR), soit "
                                    "180.00 EUR."),
    (dict(), (("true", "5.00"), ("false", "20.00"), ("true", "2.50"), ("false", "1.005")),
     "(2) multipliée par le prix unitaire (100.00 EUR), plus les charges (7.50 EUR), moins les remises (21.01 EUR), soit "
     "186.49 EUR."),
    # Résultat qui n'est pas exact au centime, puis sans écriture décimale finie.
    (dict(quantity="1.5", price="0.333"), (), "(1.5) multipliée par le prix unitaire (0.333 EUR), soit 0.4995 EUR."),
    (dict(quantity="3", price="10.00", base="7"), (),
     "(3) multipliée par le prix unitaire (10.00 EUR pour une quantité de base de 7), soit environ 4.29 EUR."),
])
def test_r120_formulations(kwargs, items, tail):
    error = _one(R120, _lines_model(_line("210.00", items=_line_items(*items), **kwargs)))
    assert error.message == NET_PREFIX + tail
    assert error.recommendation == ADVICE_NET and error.field_name == "Montant net de ligne"
    assert len(error.message) <= 260


def test_r120_other_formulations():
    # Remise ou charge dont l'indicateur n'est ni « true » ni « false » : hors du calcul, et la recommandation le dit.
    error = _one(R120, _lines_model(_line("210.00", items=_line_items(("1", "10.00"), ("true", "5.00")))))
    assert error.message == NET_PREFIX + "(2) multipliée par le prix unitaire (100.00 EUR), plus la charge (5.00 EUR), soit 205.00 EUR."
    assert error.recommendation == ADVICE_NET_INDICATOR
    # Montant net absent (impossible après le schéma) : compté pour 0.
    error = _one(R120, _lines_model(_line(None)))
    assert error.message == ("Le montant net (non indiqué, compté pour 0) de la ligne de facture n° 1 ne correspond pas à la "
                             "quantité (2) multipliée par le prix unitaire (100.00 EUR), soit 200.00 EUR.")
    assert error.received_value is None and error.xml_tag == LINE_1 + "/cbc:LineExtensionAmount"
    # Devises différentes : le résultat calculé est cité sans devise.
    error = _one(R120, _lines_model(_line("210.00", currency="USD")))
    assert error.message == ("Le montant net (210.00 USD) de la ligne de facture n° 1 ne correspond pas à la quantité (2) "
                             "multipliée par le prix unitaire (100.00 EUR), soit 200.00.")
    # Ligne dont l'identifiant diffère de sa position : désignation des règles EN 16931.
    model = _reference()
    model.lines[0].line_id = "A7"
    model.line_contexts = [_line("210.00", identifier="A7")]
    assert _one(R120, model).message.startswith(
        "Le montant net (210.00 EUR) de la ligne de facture n° 1 (identifiant « A7 ») ne correspond pas ")
    # Ligne d'avoir inconnue des lignes de la facture, sans identifiant.
    credit = _line("210.00", element="cac:CreditNoteLine", path="/ubl:Invoice/x/cac:CreditNoteLine", identifier=None)
    assert _one(R120, _lines_model(credit)).message.startswith(
        "Le montant net (210.00 EUR) de la ligne d'avoir placée à l'intérieur de la facture ne correspond pas ")


def test_r121_formulations():
    error = _one(R121, _lines_model(_line(base="0.000")))
    assert error.message == ("La quantité de base du prix unitaire (0.000) de la ligne de facture n° 1 est nulle : elle doit "
                             "être supérieure à zéro.")
    error = _one(R121, _lines_model(_line(base=" -2.5\n")))
    assert error.message == ("La quantité de base du prix unitaire (-2.5) de la ligne de facture n° 1 est négative : elle "
                             "doit être supérieure à zéro.")
    assert error.recommendation == ADVICE_BASE_QUANTITY and error.received_value == "-2.5"


def _base(unit, invoiced=("C62",), credited=0, holder="cac:InvoiceLine", path=LINE_1, identifiers=("1",)):
    return UblPriceBaseQuantity(
        raw_text="1", unit_code=unit, holder_element=holder,
        holder_location=XmlLocation(path=path, line=8), holder_ids=list(identifiers),
        invoiced_quantities=[UblQuantityOccurrence(raw_text="2", unit_code=code) for code in invoiced],
        credited_quantity_count=credited, location=XmlLocation(path=path + "/cac:Price/cbc:BaseQuantity", line=9))


def _bases_model(*occurrences):
    model = _reference()
    model.price_base_quantities = list(occurrences)
    return model


@pytest.mark.parametrize("occurrence, message, advice", [
    (_base("KGM"), "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « KGM », "
                   "alors que la quantité facturée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    (_base("KGM", (None,)), "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans l'unité "
                            "« KGM », alors que la quantité facturée n'indique aucune unité de mesure.", ADVICE_UNIT),
    (_base("KGM", ("",)), "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans l'unité "
                          "« KGM », alors que la quantité facturée indique une unité de mesure sans valeur.", ADVICE_UNIT),
    (_base("", ("C62",)), "Sur la ligne de facture n° 1, la quantité de base du prix unitaire indique une unité de mesure "
                          "sans valeur, alors que la quantité facturée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    (_base("KGM", (), credited=1), "Sur la ligne de facture n° 1, la quantité de base du prix unitaire est exprimée dans "
                                   "l'unité « KGM », alors qu'aucune quantité facturée n'y est indiquée.", ADVICE_UNIT),
    (_base(" C62", ("C62",)), "Sur la ligne de facture n° 1, l'unité de la quantité de base du prix unitaire et celle de la "
                              "quantité facturée (« C62 ») ne sont pas écrites exactement de la même façon : l'une des deux "
                              "comporte des espaces.", ADVICE_UNIT_WRITING),
    # Porteur du prix qui n'est pas une ligne de la facture : sous-ligne, autre élément.
    (_base("KGM", holder="cac:SubInvoiceLine", path=LINE_1 + "/cac:SubInvoiceLine", identifiers=("1.1",)),
     "Dans une sous-ligne de facture (identifiant « 1.1 »), la quantité de base du prix unitaire est exprimée dans l'unité "
     "« KGM », alors que la quantité facturée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    (_base("KGM", holder="cac:SubInvoiceLine", path=LINE_1 + "/cac:SubInvoiceLine", identifiers=()),
     "Dans une sous-ligne de facture, la quantité de base du prix unitaire est exprimée dans l'unité « KGM », alors que la "
     "quantité facturée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    (_base("KGM", holder="cac:LineItem", path="/ubl:Invoice/x/cac:LineItem"),
     "Dans un élément placé à l'intérieur de la facture, la quantité de base du prix unitaire est exprimée dans l'unité "
     "« KGM », alors que la quantité facturée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
])
def test_r130_formulations(occurrence, message, advice):
    error = _one(R130, _bases_model(occurrence))
    assert error.message == message and error.recommendation == advice
    assert error.field_name == "Unité de mesure de la quantité de base du prix unitaire"


@pytest.mark.parametrize("value, shown", [
    ("20", "20.00"), ("20.5", "20.50"), ("-20.5", "-20.50"), ("0", "0.00"), ("-0.004", "-0.004"), ("0.005", "0.005"),
    ("20.021", "20.021"), ("1234567890123456789012.10", "1234567890123456789012.10"), ("0.4995", "0.4995"),
    ("1/3", "environ 0.33"), ("2/3", "environ 0.67"), ("-1/3", "environ -0.33"), ("-2/3", "environ -0.67"),
    ("30/7", "environ 4.29"), ("1/6", "environ 0.17"), ("1/8", "0.125"), ("5/1000", "0.005"), ("1/200", "0.005"),
])
def test_computed_result_is_shown_as_it_is(value, shown):
    """Résultat calculé : deux décimales s'il est exact au centime, toutes ses décimales sinon ; « environ » et
    arrondi au centime lorsqu'il n'a pas d'écriture décimale finie."""
    from fractions import Fraction
    assert peppol._computed(Fraction(value)) == shown


# ====================================================================================================
# LOT 3 — formulations composées par les compléments syntaxiques
# ====================================================================================================
# Hors fixture : modèle de la facture de référence, complété à la main. Textes écrits à la main.

NESTED = "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/ubl:Invoice"
NESTED_LINE = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"
ADVICE_DATE = ("Écrivez cette date sous la forme AAAA-MM-JJ (année, mois, jour), sans heure ni fuseau horaire, puis "
               "relancez la validation.")
ADVICE_DATE_SPACES = "Écrivez cette date sans espace ni retour à la ligne, puis relancez la validation."
ADVICE_EMPTY = "Renseignez cet élément ou retirez-le du document, puis relancez la validation."
ADVICE_NOTES = "Regroupez ces notes en une seule, puis relancez la validation."
ADVICE_ONE_REFERENCE = ("Conservez une seule référence de document sur cette ligne, celle de l'objet facturé, puis "
                        "relancez la validation.")
ADVICE_REFERENCE_TYPE = ("Indiquez le code 130 pour la référence qui désigne l'objet facturé, et retirez de la ligne "
                         "toute autre référence de document, puis relancez la validation.")
ADVICE_TYPE_WRITING = "Écrivez ce code sans espace ni retour à la ligne, puis relancez la validation."
ADVICE_DECIMALS = "Écrivez ce montant avec deux décimales au plus, puis relancez la validation."
ADVICE_AMOUNT_SPACES = ("Écrivez ce montant sans espace ni retour à la ligne après ses décimales, puis relancez la "
                        "validation.")


def test_lot3_templates_are_closed_and_their_placeholders_are_exact():
    assert LOT3_TEMPLATE_IDS == (
        T + F001, T + F001 + ".espaces", T + R002, T + R008, T + R100, T + R101, T + R101 + ".ecriture",
        T + DT01, T + DT01 + ".espaces", T + SR12, T + SR18, T + SR48 + ".aucune", T + SR48 + ".plusieurs")
    assert len(LOT3_TEMPLATE_IDS) == 13 and len(TEMPLATE_IDS) == 16 + 9 + 13 + 9 + 18     # lot 5 — avant : 16 + 9 + 13 + 9
    placeholders = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).required_placeholders
                    for template_id in LOT3_TEMPLATE_IDS}
    assert placeholders == {
        T + F001: {"date", "lecture"},
        T + F001 + ".espaces": {"date", "observed"},
        T + R002: {"sujet", "count", "pays"},
        T + R008: {"element", "constat"},
        T + R100: {"ligne", "count"},
        T + R101: {"reference", "ligne", "constat"},
        T + R101 + ".ecriture": {"ligne"},
        T + DT01: {"montant", "observed", "count"},
        T + DT01 + ".espaces": {"montant", "observed", "constat"},
        T + SR12: {"count", "identifiants"},
        T + SR18: {"count", "identifiants"},
        T + SR48 + ".aucune": {"ligne"},
        T + SR48 + ".plusieurs": {"ligne", "count"},
    }
    recommendations = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).recommendation_pattern
                       for template_id in LOT3_TEMPLATE_IDS}
    assert recommendations == {
        T + F001: ADVICE_DATE, T + F001 + ".espaces": ADVICE_DATE_SPACES, T + R002: ADVICE_NOTES, T + R008: ADVICE_EMPTY,
        T + R100: ADVICE_ONE_REFERENCE, T + R101: ADVICE_REFERENCE_TYPE, T + R101 + ".ecriture": ADVICE_TYPE_WRITING,
        T + DT01: ADVICE_DECIMALS, T + DT01 + ".espaces": ADVICE_AMOUNT_SPACES,
        T + SR12: "Conservez un seul identifiant de TVA pour le vendeur, puis relancez la validation.",
        T + SR18: "Conservez un seul identifiant de TVA pour l'acheteur, puis relancez la validation.",
        T + SR48 + ".aucune": "Indiquez la catégorie de TVA de l'article de cette ligne, puis relancez la validation.",
        T + SR48 + ".plusieurs": ("Conservez une seule catégorie de TVA pour l'article de cette ligne, puis relancez la "
                                  "validation."),
    }
    # Aucun gabarit du lot ne nomme une balise, un attribut ni un identifiant de règle ; le seul code cité est
    # « 130 », valeur littérale de l'assertion officielle, et le seul format « AAAA-MM-JJ ».
    for template_id in LOT3_TEMPLATE_IDS:
        template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        both = template.message_pattern + template.recommendation_pattern
        assert _PEPPOL_ARTEFACT.search(both) is None and "UBL" not in both and "cbc" not in both, template_id
        assert not re.search(r"Note\b|Amount|Date\b|DocumentReference|CompanyID|normalize|castable", both), template_id
    # Les quatre règles du noyau CEN ont leurs gabarits dans le registre Peppol, pas dans ceux de la facture
    # EN 16931 (dont la composition publiée ne les contient pas).
    for registry in (mt.EN16931_REGISTRY, mt.EN16931_INVOICE_REGISTRY):
        assert not any(rule in template_id for template_id in registry.template_ids() for rule in (DT01, SR12, SR18, SR48))


# ---- F001

def _l3_date(text, *, element="cbc:IssueDate", parent="ubl:Invoice", grandparent=None, path="/ubl:Invoice/cbc:IssueDate",
             document_level=True):
    nodes = _texts(text)
    return UblDateOccurrence(element=element, parent=parent, grandparent=grandparent, text_nodes=nodes,
                             raw_text="".join(nodes),
                             location=XmlLocation(path=path, line=9, document_level=document_level))


def _l3_dates_model(*dates):
    model = _reference()
    model.date_occurrences = list(dates)
    return model


@pytest.mark.parametrize("occurrence, message, advice, field_name, bt", [
    (_l3_date("2026-03-15Z"),
     "La date d'émission n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-15Z »).", ADVICE_DATE,
     "Date d'émission", "BT-2"),
    (_l3_date("2026-03-15T10:00:00", element="cbc:DueDate", path="/ubl:Invoice/cbc:DueDate"),
     "La date d'échéance n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-15T10:00:00 »).", ADVICE_DATE,
     "Date d'échéance", "BT-9"),
    # Élément vide (refusé par le schéma) : rien n'est cité entre guillemets.
    (_l3_date(None, element="cbc:TaxPointDate", path="/ubl:Invoice/cbc:TaxPointDate"),
     "La date d'exigibilité de la TVA n'est pas au format AAAA-MM-JJ (aucune valeur lue).", ADVICE_DATE,
     "Date d'exigibilité de la TVA", "BT-7"),
    # Date correcte entourée d'espaces XML, ou d'une espace insécable : la phrase le dit.
    (_l3_date("\n    2026-03-15\n  "),
     "La date d'émission (« 2026-03-15 ») est entourée d'espaces ou de retours à la ligne, alors qu'elle doit être "
     "écrite sous la forme AAAA-MM-JJ, sans aucun autre caractère.", ADVICE_DATE_SPACES, "Date d'émission", "BT-2"),
    (_l3_date(" 2026-03-15"),
     "La date d'émission (« 2026-03-15 ») est entourée d'espaces ou de retours à la ligne, alors qu'elle doit être "
     "écrite sous la forme AAAA-MM-JJ, sans aucun autre caractère.", ADVICE_DATE_SPACES, "Date d'émission", "BT-2"),
    # Date entourée d'espaces qui n'est pas une date de dix caractères : formulation générale, valeur normalisée.
    (_l3_date(" 2026-03-15Z "),
     "La date d'émission n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-15Z »).", ADVICE_DATE,
     "Date d'émission", "BT-2"),
    # Période de facturation du document, période d'une ligne de niveau document, d'une ligne imbriquée.
    (_l3_date("2026-03-31Z", element="cbc:EndDate", parent="cac:InvoicePeriod", grandparent="ubl:Invoice",
              path="/ubl:Invoice/cac:InvoicePeriod/cbc:EndDate", document_level=False),
     "La date de fin de la période de facturation n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-31Z »).",
     ADVICE_DATE, "Date de fin de la période de facturation", "BT-74"),
    (_l3_date("2026-03-01Z", element="cbc:StartDate", parent="cac:InvoicePeriod", grandparent="cac:InvoiceLine",
              path=LINE_1 + "/cac:InvoicePeriod/cbc:StartDate", document_level=False),
     "La date de début de la période de facturation de la ligne de facture n° 1 n'est pas au format AAAA-MM-JJ "
     "(valeur lue : « 2026-03-01Z »).", ADVICE_DATE, "Date de début de la période de facturation de la ligne", "BT-134"),
    (_l3_date("2026-03-01Z", element="cbc:EndDate", parent="cac:InvoicePeriod", grandparent="cac:InvoiceLine",
              path=NESTED_LINE + "/cac:InvoicePeriod/cbc:EndDate", document_level=False),
     "La date de fin de la période de facturation de la ligne de facture placée à l'intérieur d'un autre élément "
     "n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-01Z »).", ADVICE_DATE,
     "Date de fin de la période de facturation de la ligne", "BT-135"),
    (_l3_date("2026-03-10Z", element="cbc:ActualDeliveryDate", parent="cac:Delivery", grandparent="ubl:Invoice",
              path="/ubl:Invoice/cac:Delivery/cbc:ActualDeliveryDate", document_level=False),
     "La date de livraison n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-10Z »).", ADVICE_DATE,
     "Date de livraison", "BT-72"),
    (_l3_date("2026-01-31Z", parent="cac:InvoiceDocumentReference", grandparent="cac:BillingReference",
              path="/ubl:Invoice/cac:BillingReference/cac:InvoiceDocumentReference/cbc:IssueDate", document_level=False),
     "La date d'émission de la facture antérieure n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-01-31Z »).",
     ADVICE_DATE, "Date d'émission de la facture antérieure", "BT-26"),
    # Date que le projet ne sait pas nommer : nom de la balise et de l'élément qui la contient, sans préfixe.
    (_l3_date("2026-03-10Z", element="cbc:StartDate", parent="cac:ValidityPeriod", grandparent="cac:Contract",
              path="/ubl:Invoice/cac:Contract/cac:ValidityPeriod/cbc:StartDate", document_level=False),
     "La date « StartDate » placée dans « ValidityPeriod » n'est pas au format AAAA-MM-JJ (valeur lue : "
     "« 2026-03-10Z »).", ADVICE_DATE, "Date", ""),
    # Une période de livraison (cac:Delivery/cac:InvoicePeriod n'existe pas : période d'un autre élément).
    (_l3_date("2026-03-10Z", element="cbc:EndDate", parent="cac:InvoicePeriod", grandparent="cac:PaymentTerms",
              path="/ubl:Invoice/cac:PaymentTerms/cac:InvoicePeriod/cbc:EndDate", document_level=False),
     "La date « EndDate » placée dans « InvoicePeriod » n'est pas au format AAAA-MM-JJ (valeur lue : « 2026-03-10Z »).",
     ADVICE_DATE, "Date", ""),
])
def test_f001_formulations(occurrence, message, advice, field_name, bt):
    error = _one(F001, _l3_dates_model(occurrence))
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.expected_value) == (field_name, bt, "AAAA-MM-JJ")
    assert error.xml_tag == occurrence.location.path and error.line == 9


def test_f001_wording_for_a_document_placed_inside_the_invoice(tmp_path):
    source = (FIX / "pep_r16_r003_document_dans_extension.xml").read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    old = "          <cbc:IssueDate>2026-03-15</cbc:IssueDate>\n          <cac:AccountingSupplierParty/>"
    assert source.count(old) == 1
    path = tmp_path / "document_dans_extension.xml"
    path.write_bytes(source.replace(old, old.replace("2026-03-15<", "2026-03-15Z<")).encode("utf-8"))
    report = validate_document(str(path), output_dir=str(tmp_path / "out")).report
    (entry,) = [e for e in report["erreurs"] if e["regle"] == F001]
    assert entry["message"] == (
        "La date d'émission d'un document placé à l'intérieur de la facture n'est pas au format AAAA-MM-JJ "
        "(valeur lue : « 2026-03-15Z »).")
    assert entry["balise_xml"] == NESTED + "/cbc:IssueDate" and entry["ligne"] == 12
    assert_reads_like_plain_french(entry["message"])


# ---- R008

def _l3_empty(element, parent, grandparent=None, *, raw="", path=None, document_level=False, attributes=False):
    return UblEmptyElement(
        element=element, local_name=element.rsplit(":", 1)[-1], parent=parent,
        parent_local_name=parent.rsplit(":", 1)[-1] if parent else None, grandparent=grandparent,
        has_attributes=attributes, raw_text=raw,
        location=XmlLocation(path=path or f"/ubl:Invoice/{parent}/{element}", line=20, document_level=document_level))


ROOT_PATH = "/ubl:Invoice/"
# (élément vide, message, nom du champ, terme métier) : chaque libellé métier du module, puis les désignations par
# le nom de la balise.
EMPTY_DESIGNATIONS = [
    (_l3_empty("cbc:ID", "ubl:Invoice", path=ROOT_PATH + "cbc:ID", document_level=True),
     "Le numéro de la facture est présent mais vide.", "Numéro de la facture", "BT-1"),
    (_l3_empty("cbc:InvoiceTypeCode", "ubl:Invoice", path=ROOT_PATH + "cbc:InvoiceTypeCode", document_level=True),
     "Le code de type de la facture est présent mais vide.", "Code de type de la facture", "BT-3"),
    (_l3_empty("cbc:DocumentCurrencyCode", "ubl:Invoice", path=ROOT_PATH + "cbc:DocumentCurrencyCode", document_level=True),
     "La devise de la facture est présente mais vide.", "Devise de la facture", "BT-5"),
    (_l3_empty("cbc:TaxCurrencyCode", "ubl:Invoice", path=ROOT_PATH + "cbc:TaxCurrencyCode", document_level=True),
     "La devise de comptabilisation de la TVA est présente mais vide.", "Devise de comptabilisation de la TVA", "BT-6"),
    (_l3_empty("cbc:BuyerReference", "ubl:Invoice", path=ROOT_PATH + "cbc:BuyerReference", document_level=True, attributes=True),
     "La référence de l'acheteur est présente mais vide.", "Référence de l'acheteur", "BT-10"),
    (_l3_empty("cbc:AccountingCost", "ubl:Invoice", raw=" \n ", path=ROOT_PATH + "cbc:AccountingCost", document_level=True),
     "La référence comptable de l'acheteur ne contient que des espaces ou des retours à la ligne.",
     "Référence comptable de l'acheteur", "BT-19"),
    (_l3_empty("cbc:Note", "ubl:Invoice", path=ROOT_PATH + "cbc:Note[2]", document_level=True),
     "Une note de la facture est présente mais vide.", "Note de la facture", "BT-22"),
    (_l3_empty("cbc:ID", "cac:OrderReference", "ubl:Invoice"),
     "La référence du bon de commande est présente mais vide.", "Référence du bon de commande", "BT-13"),
    (_l3_empty("cac:AccountingSupplierParty", "ubl:Invoice", path=ROOT_PATH + "cac:AccountingSupplierParty", document_level=True),
     "Le bloc d'informations sur le vendeur est présent mais vide.", "Informations sur le vendeur", "BG-4"),
    (_l3_empty("cac:Party", "cac:AccountingSupplierParty", "ubl:Invoice"),
     "Le bloc d'informations sur le vendeur est présent mais vide.", "Informations sur le vendeur", "BG-4"),
    (_l3_empty("cac:AccountingCustomerParty", "ubl:Invoice", path=ROOT_PATH + "cac:AccountingCustomerParty", document_level=True),
     "Le bloc d'informations sur l'acheteur est présent mais vide.", "Informations sur l'acheteur", "BG-7"),
    (_l3_empty("cac:Party", "cac:AccountingCustomerParty", "ubl:Invoice"),
     "Le bloc d'informations sur l'acheteur est présent mais vide.", "Informations sur l'acheteur", "BG-7"),
    (_l3_empty("cbc:EndpointID", "cac:Party", "cac:AccountingSupplierParty",
               path=ROOT_PATH + "cac:AccountingSupplierParty/cac:Party/cbc:EndpointID"),
     "L'adresse électronique du vendeur est présente mais vide.", "Adresse électronique du vendeur", "BT-34"),
    (_l3_empty("cbc:EndpointID", "cac:Party", "cac:AccountingCustomerParty",
               path=ROOT_PATH + "cac:AccountingCustomerParty/cac:Party/cbc:EndpointID"),
     "L'adresse électronique de l'acheteur est présente mais vide.", "Adresse électronique de l'acheteur", "BT-49"),
    (_l3_empty("cac:Delivery", "ubl:Invoice", path=ROOT_PATH + "cac:Delivery", document_level=True),
     "Le bloc d'informations de livraison est présent mais vide.", "Informations de livraison", "BG-13"),
    (_l3_empty("cac:InvoicePeriod", "ubl:Invoice", raw="\n  ", path=ROOT_PATH + "cac:InvoicePeriod", document_level=True),
     "La période de facturation ne contient que des espaces ou des retours à la ligne.", "Période de facturation",
     "BG-14"),
    (_l3_empty("cac:PaymentTerms", "ubl:Invoice", path=ROOT_PATH + "cac:PaymentTerms", document_level=True),
     "Le bloc des conditions de paiement est présent mais vide.", "Conditions de paiement", "BT-20"),
    # Accord au pluriel.
    (_l3_empty("cbc:Note", "cac:PaymentTerms", "ubl:Invoice"),
     "Les conditions de paiement sont présentes mais vides.", "Conditions de paiement", "BT-20"),
    (_l3_empty("cbc:Note", "cac:PaymentTerms", "ubl:Invoice", raw="  "),
     "Les conditions de paiement ne contiennent que des espaces ou des retours à la ligne.", "Conditions de paiement",
     "BT-20"),
    (_l3_empty("cbc:PaymentID", "cac:PaymentMeans", "ubl:Invoice"),
     "La référence de paiement est présente mais vide.", "Référence de paiement", "BT-83"),
    # Éléments d'une ligne : la ligne est désignée comme dans les règles EN 16931 de la facture.
    (_l3_empty("cbc:ID", "cac:InvoiceLine", "ubl:Invoice", path=LINE_1 + "/cbc:ID"),
     "L'identifiant de la ligne de facture n° 1 est présent mais vide.", "Identifiant de ligne", "BT-126"),
    (_l3_empty("cbc:Note", "cac:InvoiceLine", "ubl:Invoice", path=LINE_1 + "/cbc:Note"),
     "La note de la ligne de facture n° 1 est présente mais vide.", "Note de la ligne", "BT-127"),
    (_l3_empty("cbc:Name", "cac:Item", "cac:InvoiceLine", path=LINE_1 + "/cac:Item/cbc:Name"),
     "Le nom de l'article de la ligne de facture n° 1 est présent mais vide.", "Nom de l'article", "BT-153"),
    (_l3_empty("cbc:Description", "cac:Item", "cac:InvoiceLine", path=LINE_1 + "/cac:Item/cbc:Description"),
     "La description de l'article de la ligne de facture n° 1 est présente mais vide.", "Description de l'article",
     "BT-154"),
    # Article placé hors de toute ligne connue : aucune ligne n'est citée.
    (_l3_empty("cbc:Name", "cac:Item", "cac:GoodsItem", path="/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:Item/cbc:Name"),
     "Le nom de l'article est présent mais vide.", "Nom de l'article", "BT-153"),
    # Sans libellé métier : nom de la balise, entre guillemets et sans préfixe, et élément qui la contient.
    (_l3_empty("cac:PayeeParty", "ubl:Invoice", path=ROOT_PATH + "cac:PayeeParty", document_level=True),
     "L'élément « PayeeParty » de la facture est présent mais vide.", "Élément vide", ""),
    # R16-b, lot 5 (ajout) : éléments de code visés par les règles de listes de codes des lots 4 et 5.
    (_l3_empty("cbc:AllowanceChargeReasonCode", "cac:AllowanceCharge", "ubl:Invoice",
               path=ROOT_PATH + "cac:AllowanceCharge/cbc:AllowanceChargeReasonCode"),
     "Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide.",
     "Code de motif d'une remise ou d'une charge", "BT-98/BT-105"),
    (_l3_empty("cbc:AllowanceChargeReasonCode", "cac:AllowanceCharge", "cac:InvoiceLine",
               path=LINE_1 + "/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode"),
     "Le code de motif d'une remise ou d'une charge de la ligne de facture n° 1 est présent mais vide.",
     "Code de motif d'une remise ou d'une charge", "BT-140/BT-145"),
    (_l3_empty("cbc:PaymentMeansCode", "cac:PaymentMeans", "ubl:Invoice"),
     "Le code de moyen de paiement est présent mais vide.", "Code de moyen de paiement", "BT-81"),
    (_l3_empty("cbc:ID", "cac:TaxCategory", "cac:TaxSubtotal",
               path=ROOT_PATH + "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID"),
     "Le code de catégorie de TVA d'une ventilation de TVA est présent mais vide.",
     "Code de catégorie de TVA de la ventilation", "BT-118"),
    (_l3_empty("cbc:ID", "cac:ClassifiedTaxCategory", "cac:Item",
               path=LINE_1 + "/cac:Item/cac:ClassifiedTaxCategory/cbc:ID"),
     "Le code de catégorie de TVA de l'article de la ligne de facture n° 1 est présent mais vide.",
     "Code de catégorie de TVA de l'article", "BT-151"),
    (_l3_empty("cbc:TaxExemptionReasonCode", "cac:TaxCategory", "cac:TaxSubtotal", raw=" ",
               path=ROOT_PATH + "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:TaxExemptionReasonCode"),
     "Le code de motif d'exonération d'une ventilation de TVA ne contient que des espaces ou des retours à la ligne.",
     "Code de motif d'exonération de TVA", "BT-121"),
    (_l3_empty("cbc:StreetName", "cac:PostalAddress", "cac:Party", raw="\t"),
     "L'élément « StreetName », placé dans « PostalAddress », ne contient que des espaces ou des retours à la ligne.",
     "Élément vide", ""),
    (_l3_empty("cbc:LineID", "cac:OrderLineReference", "cac:InvoiceLine", path=LINE_1 + "/cac:OrderLineReference/cbc:LineID"),
     "L'élément « LineID », placé dans « OrderLineReference » (ligne de facture n° 1), est présent mais vide.",
     "Élément vide", ""),
    (_l3_empty("Marqueur", "ExtensionContent", "UBLExtension", path="/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/Marqueur"),
     "L'élément « Marqueur », placé dans « ExtensionContent », est présent mais vide.", "Élément vide", ""),
    # Même élément, parent différent : le libellé ne s'applique qu'à l'emplacement où il a ce sens.
    (_l3_empty("cbc:ID", "cac:ContractDocumentReference", "ubl:Invoice"),
     "L'élément « ID », placé dans « ContractDocumentReference », est présent mais vide.", "Élément vide", ""),
    (_l3_empty("cbc:EndpointID", "cac:Party", "cac:PayeeParty"),
     "L'élément « EndpointID », placé dans « Party », est présent mais vide.", "Élément vide", ""),
]


@pytest.mark.parametrize("element, message, field_name, bt", EMPTY_DESIGNATIONS,
                         ids=[f"{index}:{case[0].element}" for index, case in enumerate(EMPTY_DESIGNATIONS)])
def test_r008_names_each_empty_element_in_plain_words(element, message, field_name, bt):
    model = _reference()
    model.empty_elements = [element]
    (error,) = CHECKS[R008](model)
    assert error.message == message and error.recommendation == ADVICE_EMPTY
    assert (error.field_name, error.bt, error.xml_tag, error.line) == (field_name, bt, element.location.path, 20)
    assert_reads_like_plain_french(error.recommendation)
    assert error.message[0].isupper() and error.message.endswith(".") and "  " not in error.message


def test_r008_label_table_is_covered_and_agrees_in_gender_and_number():
    # Chaque libellé métier du module est exercé par la table ci-dessus.
    exercised = {(e.element, e.parent, e.grandparent) for e, _m, _f, _b in EMPTY_DESIGNATIONS} | {
        (e.element, e.parent, None) for e, _m, _f, _b in EMPTY_DESIGNATIONS}
    # R16-b, lot 5 — attendu actualisé (avant : 23 libellés) : six libellés d'éléments de code s'ajoutent.
    assert set(peppol._EMPTY_LABELS) <= exercised and len(peppol._EMPTY_LABELS) == 29
    # Accord : « présent », « présente », « présents », « présentes » ; le nom du champ commence par une majuscule.
    assert peppol._EMPTY_STATE == {
        "m": "est présent mais vide", "f": "est présente mais vide", "mp": "sont présents mais vides",
        "fp": "sont présentes mais vides"}
    for (element, parent, _grandparent), (noun, agreement, term, field_name) in peppol._EMPTY_LABELS.items():
        assert agreement in peppol._EMPTY_STATE and field_name[0].isupper() and term.startswith(("BT-", "BG-"))
        article = noun.split(" ", 1)[0].split("'")[0]
        assert (article in ("la", "une")) is (agreement == "f") or article in ("l", "les"), (element, parent)
        assert (article == "les") is agreement.endswith("p"), (element, parent)


def test_r008_wording_for_a_document_placed_inside_the_invoice():
    model = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    model.empty_elements = [
        # Libellé qui nomme le document, libellé qui ne le nomme pas, élément sans libellé.
        _l3_empty("cbc:ID", "ubl:Invoice", "ExtensionContent", path=NESTED + "/cbc:ID"),
        _l3_empty("cbc:BuyerReference", "ubl:Invoice", "ExtensionContent", path=NESTED + "/cbc:BuyerReference"),
        _l3_empty("cac:PayeeParty", "ubl:Invoice", "ExtensionContent", path=NESTED + "/cac:PayeeParty"),
        _l3_empty("cbc:Name", "cac:Item", "cac:InvoiceLine", path=NESTED + "/cac:InvoiceLine/cac:Item/cbc:Name"),
    ]
    assert [error.message for error in CHECKS[R008](model)] == [
        "Le numéro d'un document placé à l'intérieur de la facture est présent mais vide.",
        "La référence de l'acheteur (dans un document placé à l'intérieur de la facture) est présente mais vide.",
        "L'élément « PayeeParty » d'un document placé à l'intérieur de la facture est présent mais vide.",
        # La désignation de la ligne situe déjà l'élément : aucune seconde parenthèse.
        "Le nom de l'article de la ligne de facture placée à l'intérieur d'un autre élément (identifiant « A1 ») est "
        "présent mais vide."]


def test_r008_and_an_en16931_rule_say_two_different_things_about_the_same_empty_element(tmp_path):
    """Un élément vide qu'une règle EN 16931 exige non vide donne deux messages, de deux assertions officielles
    distinctes : la règle EN 16931 dit que la donnée n'est pas renseignée ; R008 dit que l'élément est présent
    mais vide. Les deux phrases ne se répètent pas."""
    report = _run("pep_r16_r005_devises_vides.xml", tmp_path).report
    by_tag = [(e["regle"], e["message"]) for e in report["erreurs"]
              if e["balise_xml"] == "/ubl:Invoice/cbc:DocumentCurrencyCode"]
    # R16-b, lot 5 — attendu actualisé (avant : les deux premières phrases seulement) : BR-CL-04 signale en outre que la valeur
    # vide n'est pas un code de la liste — troisième assertion, troisième phrase.
    assert by_tag == [("BR-05", "La devise de la facture n'est pas renseignée."),
                      (R008, "La devise de la facture est présente mais vide."),
                      (CL04, "Le code de devise sans valeur de la facture ne figure pas dans la liste des codes de devise "
                             "admis (ISO 4217).")]


# ---- R002

def _l3_notes_model(count, supplier=("FR",), customer=("FR",), *, root=True, path="/ubl:Invoice"):
    model = _reference()
    model.document_contexts = [UblDocumentContext(
        is_root=root, buyer_references=["REF"], document_currency_codes=["EUR"],
        location=XmlLocation(path=path, line=3),
        note_locations=[XmlLocation(path=f"{path}/cbc:Note[{position}]", line=11 + position) for position in range(1, count + 1)])]
    model.supplier_country_codes, model.customer_country_codes = list(supplier), list(customer)
    return model


NOTES_SENTENCE = ("{sujet} comporte {count} notes, alors qu'une seule est admise, sauf lorsque le vendeur et l'acheteur "
                  "sont tous deux établis en Allemagne (pays du vendeur : {supplier}, pays de l'acheteur : {customer}).")


@pytest.mark.parametrize("model, sujet, count, supplier, customer", [
    (_l3_notes_model(2), "La facture", 2, "FR", "FR"),
    (_l3_notes_model(12, ("DE",), (" it\n",)), "La facture", 12, "DE", "it"),       # code cité tel qu'écrit, espaces normalisés
    (_l3_notes_model(3, (), ("DE",)), "La facture", 3, "non indiqué", "DE"),
    (_l3_notes_model(2, ("",), ()), "La facture", 2, "non indiqué", "non indiqué"),
    (_l3_notes_model(2, root=False, path=NESTED), "Un document placé à l'intérieur de la facture", 2, "FR", "FR"),
])
def test_r002_formulations(model, sujet, count, supplier, customer):
    error = _one(R002, model)
    assert error.message == NOTES_SENTENCE.format(sujet=sujet, count=count, supplier=supplier, customer=customer)
    assert error.recommendation == ADVICE_NOTES
    assert (error.field_name, error.bt, error.received_value, error.expected_value) == (
        "Note de la facture", "BT-22", str(count), "1")


# ---- R100 / R101

def _l3_line(references=(), categories=1, *, element="cac:InvoiceLine", path=LINE_1, identifier="1"):
    line = _line(element=element, path=path, identifier=identifier)
    line.document_references = [
        UblLineDocumentReference(type_codes=list(codes),
                                 location=XmlLocation(path=f"{path}/cac:DocumentReference[{position}]", line=90 + position))
        for position, codes in enumerate(references, 1)]
    line.classified_tax_category_locations = [
        XmlLocation(path=f"{path}/cac:Item/cac:ClassifiedTaxCategory[{position}]", line=95 + position)
        for position in range(1, categories + 1)]
    line.item_locations = [XmlLocation(path=path + "/cac:Item", line=94)]
    return line


ONLY_130 = ", alors que seul le code 130, qui désigne l'objet facturé, est admis sur une ligne."


@pytest.mark.parametrize("references, message, advice, received", [
    ([["50"]], "La référence de document de la ligne de facture n° 1 indique le code de type « 50 »" + ONLY_130,
     ADVICE_REFERENCE_TYPE, "50"),
    ([[]], "La référence de document de la ligne de facture n° 1 n'indique aucun code de type" + ONLY_130,
     ADVICE_REFERENCE_TYPE, None),
    ([[""]], "La référence de document de la ligne de facture n° 1 indique un code de type sans valeur" + ONLY_130,
     ADVICE_REFERENCE_TYPE, None),
    ([["50"], ["916"]],
     "Les 2 références de document de la ligne de facture n° 1 indiquent les codes de type « 50 » et « 916 »" + ONLY_130,
     ADVICE_REFERENCE_TYPE, "50"),
    ([["50"], ["50"], []],
     "Les 3 références de document de la ligne de facture n° 1 indiquent le code de type « 50 »" + ONLY_130,
     ADVICE_REFERENCE_TYPE, "50"),
    ([[], []], "Les 2 références de document de la ligne de facture n° 1 n'indiquent aucun code de type" + ONLY_130,
     ADVICE_REFERENCE_TYPE, None),
    ([["50"], ["916"], ["1"]],
     "Les 3 références de document de la ligne de facture n° 1 indiquent les codes de type « 50 », « 916 » et « 1 »"
     + ONLY_130, ADVICE_REFERENCE_TYPE, "50"),
    # Code 130 entouré d'espaces : la comparaison officielle porte sur le texte exact.
    ([["130\n"]], "Le code de type de la référence de document de la ligne de facture n° 1 n'est pas écrit exactement "
     "« 130 » : il comporte des espaces ou des retours à la ligne.", ADVICE_TYPE_WRITING, "130\n"),
    ([["50"], [" 130"]], "Le code de type de la référence de document de la ligne de facture n° 1 n'est pas écrit "
     "exactement « 130 » : il comporte des espaces ou des retours à la ligne.", ADVICE_TYPE_WRITING, " 130"),
])
def test_r101_formulations(references, message, advice, received):
    error = _one(R101, _lines_model(_l3_line(references)))
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.received_value, error.expected_value) == (
        "Type de la référence de document de la ligne", "BT-128", received, "130")


def test_r100_formulations_and_line_designations():
    error = _one(R100, _lines_model(_l3_line([["130"], ["130"], ["50"]])))
    assert error.message == "La ligne de facture n° 1 comporte 3 références de document, alors qu'une seule est admise."
    assert error.recommendation == ADVICE_ONE_REFERENCE
    assert (error.field_name, error.bt) == ("Référence de document de la ligne", "BT-128")
    # Ligne imbriquée, ligne d'avoir placée dans une extension : désignées comme au lot 2.
    nested = _l3_line([["50"], ["50"]], path=NESTED_LINE, identifier="N1")
    credit = _l3_line([[]], categories=0, element="cac:CreditNoteLine",
                      path="/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cac:CreditNoteLine", identifier="C1")
    model = _lines_model(nested)
    assert [e.message for e in CHECKS[R100](model)] == [
        "La ligne de facture placée à l'intérieur d'un autre élément (identifiant « N1 ») comporte 2 références de "
        "document, alors qu'une seule est admise."]
    assert [e.message for e in CHECKS[R101](model)] == [
        "Les 2 références de document de la ligne de facture placée à l'intérieur d'un autre élément (identifiant "
        "« N1 ») indiquent le code de type « 50 »" + ONLY_130]
    model = _lines_model(credit)
    assert [e.message for e in CHECKS[R101](model)] == [
        "La référence de document de la ligne d'avoir placée à l'intérieur de la facture (identifiant « C1 ») "
        "n'indique aucun code de type" + ONLY_130]
    assert [e.message for e in CHECKS[SR48](model)] == [
        "L'article de la ligne d'avoir placée à l'intérieur de la facture (identifiant « C1 ») n'indique aucune "
        "catégorie de TVA, alors qu'il en faut exactement une."]
    # Plusieurs lignes placées ailleurs : chacune est précédée de son rang, comme au lot 2.
    model = _lines_model(nested, credit)
    assert [e.message for e in CHECKS[R100](model)] == [
        "La 1re ligne de facture placée à l'intérieur d'un autre élément (identifiant « N1 ») comporte 2 références "
        "de document, alors qu'une seule est admise."]
    for error in CHECKS[R100](model) + CHECKS[R101](model) + CHECKS[SR48](model):
        assert_reads_like_plain_french(error.message)


# ---- UBL-DT-01

def _l3_amount(text, element, parent, *, currency="EUR", path=None, line_position=None):
    return UblAmountOccurrence(
        element=element, parent=parent, raw_text=text, currency_id=currency,
        parent_has_tax_subtotal=True if parent == "cac:TaxTotal" else None,
        location=XmlLocation(path=path or f"/ubl:Invoice/{parent}/{element}", line=30, credit_note_line=line_position))


@pytest.mark.parametrize("amount, message, advice, field_name, bt", [
    (_l3_amount("240.000", "cbc:PayableAmount", "cac:LegalMonetaryTotal"),
     "Le montant à payer (240.000 EUR) comporte 3 décimales, alors que deux au plus sont admises.", ADVICE_DECIMALS,
     "Montant à payer", "BT-115"),
    (_l3_amount("200.12345", "cbc:TaxableAmount", "cac:TaxSubtotal", currency="USD"),
     "La base imposable d'une ventilation de TVA (200.12345 USD) comporte 5 décimales, alors que deux au plus sont "
     "admises.", ADVICE_DECIMALS, "Base imposable d'une ventilation de TVA", "BT-116"),
    # Sans devise déclarée : aucune devise n'est supposée.
    (_l3_amount("40.005", "cbc:TaxAmount", "cac:TaxTotal", currency=None),
     "Le montant total de TVA (40.005) comporte 3 décimales, alors que deux au plus sont admises.", ADVICE_DECIMALS,
     "Montant total de TVA", "BT-110"),
    # Montant d'une ligne de niveau document : la ligne est citée.
    (_l3_amount("200.000", "cbc:LineExtensionAmount", "cac:InvoiceLine", path=LINE_1 + "/cbc:LineExtensionAmount",
                line_position=2),
     "Le montant net de la ligne de facture n° 2 (200.000 EUR) comporte 3 décimales, alors que deux au plus sont "
     "admises.", ADVICE_DECIMALS, "Montant net", "BT-131"),
    (_l3_amount("10.002", "cbc:Amount", "cac:AllowanceCharge", path="/ubl:Invoice/cac:AllowanceCharge/cbc:Amount"),
     "Le montant de la remise ou de la charge (10.002 EUR) comporte 3 décimales, alors que deux au plus sont admises.",
     ADVICE_DECIMALS, "Montant de la remise ou de la charge", "BT-92/BT-99"),
    (_l3_amount("100.125", "cbc:BaseAmount", "cac:AllowanceCharge", path=LINE_1 + "/cac:AllowanceCharge/cbc:BaseAmount",
                line_position=1),
     "Le montant de base de la remise ou de la charge de la ligne de facture n° 1 (100.125 EUR) comporte 3 décimales, "
     "alors que deux au plus sont admises.", ADVICE_DECIMALS, "Montant de base de la remise ou de la charge",
     "BT-137/BT-142"),
    # Montant que le projet ne sait pas nommer : nom de la balise, sans préfixe.
    (_l3_amount("0.125", "cbc:PerUnitAmount", "cac:TaxSubtotal"),
     "Le montant « PerUnitAmount » (0.125 EUR) comporte 3 décimales, alors que deux au plus sont admises.",
     ADVICE_DECIMALS, "Montant", ""),
    (_l3_amount("1.234", "TotalAmount", "Bloc", currency=None),
     "Le montant « TotalAmount » (1.234) comporte 3 décimales, alors que deux au plus sont admises.", ADVICE_DECIMALS,
     "Montant", ""),
    # Deux décimales suivies d'espaces : accord avec le nom du montant.
    (_l3_amount("240.00 ", "cbc:PayableAmount", "cac:LegalMonetaryTotal"),
     "Le montant à payer (240.00 EUR) est suivi d'espaces ou de retours à la ligne, qui sont comptés comme des "
     "décimales : deux caractères au plus sont admis après le point.", ADVICE_AMOUNT_SPACES, "Montant à payer", "BT-115"),
    (_l3_amount("200.5\n      ", "cbc:TaxableAmount", "cac:TaxSubtotal"),
     "La base imposable d'une ventilation de TVA (200.5 EUR) est suivie d'espaces ou de retours à la ligne, qui sont "
     "comptés comme des décimales : deux caractères au plus sont admis après le point.", ADVICE_AMOUNT_SPACES,
     "Base imposable d'une ventilation de TVA", "BT-116"),
    # Trois décimales ET des espaces : le nombre de décimales est celui de la valeur, espaces de fin retirés.
    (_l3_amount("240.000\n", "cbc:PayableAmount", "cac:LegalMonetaryTotal"),
     "Le montant à payer (240.000 EUR) comporte 3 décimales, alors que deux au plus sont admises.", ADVICE_DECIMALS,
     "Montant à payer", "BT-115"),
])
def test_ubl_dt_01_formulations(amount, message, advice, field_name, bt):
    model = _reference()
    model.amount_named_elements = [amount]
    error = _one(DT01, model)
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.expected_value) == (field_name, bt, None)
    # Valeur reçue : la valeur normalisée ; telle qu'écrite lorsque ce sont les espaces qui comptent.
    assert error.received_value == (amount.raw_text if advice == ADVICE_AMOUNT_SPACES else amount.raw_text.strip())


def test_ubl_dt_01_names_every_amount_of_the_currency_rule_with_the_same_words():
    """Les montants que la règle des devises (R051) sait nommer gardent ici la même désignation."""
    for (element, parent), (article, noun, _feminine) in peppol._AMOUNT_LABELS.items():
        amount = _l3_amount("1.234", element, parent or "cac:Autre")
        model = _reference()
        model.amount_named_elements = [amount]
        (error,) = CHECKS[DT01](model)
        expected, field_name, _f = peppol._amount_label(amount)
        assert error.message.startswith(expected + " (1.234 EUR) comporte 3 décimales") and error.field_name == field_name
        assert expected == (article + noun)[:1].upper() + (article + noun)[1:]


# ---- UBL-SR-12 / UBL-SR-18 / UBL-SR-48

def _l3_schemes(*pairs):
    return [UblPartyTaxSchemeValues(
        company_ids=_texts(company), tax_scheme_ids=[["VAT"]],
        location=XmlLocation(path=f"/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme[{position}]",
                             line=28 + position))
        for position, company in enumerate(pairs, 1)]


@pytest.mark.parametrize("companies, count, shown", [
    (("FR1", "FR2"), 2, "« FR1 » et « FR2 »"),
    (("FR1", "FR2", "FR3"), 3, "« FR1 », « FR2 » et « FR3 »"),
    ((" FR1\n", "FR2"), 2, "« FR1 » et « FR2 »"),                    # valeur citée, espaces XML normalisés
    (("FR1", ""), 2, "« FR1 » et un identifiant sans valeur"),       # un élément vide existe et compte
    ((["FR1", "FR1"],), 2, "« FR1 » et « FR1 »"),                    # deux identifiants dans un même enregistrement
])
def test_ubl_sr_12_and_18_formulations(companies, count, shown):
    for rule_id, attribute, party, pour, field_name, bt in (
            (SR12, "root_supplier_tax_schemes", "Le vendeur", "le vendeur", "Identifiant de TVA du vendeur", "BT-31"),
            (SR18, "root_customer_tax_schemes", "L'acheteur", "l'acheteur", "Identifiant de TVA de l'acheteur", "BT-48")):
        model = _reference()
        setattr(model, attribute, _l3_schemes(*companies))
        error = _one(rule_id, model)
        assert error.message == f"{party} déclare {count} identifiants de TVA ({shown}), alors qu'un seul est admis."
        assert error.recommendation == f"Conservez un seul identifiant de TVA pour {pour}, puis relancez la validation."
        assert (error.field_name, error.bt, error.received_value, error.expected_value) == (field_name, bt, str(count), "1")


@pytest.mark.parametrize("categories, message, advice", [
    (0, "L'article de la ligne de facture n° 1 n'indique aucune catégorie de TVA, alors qu'il en faut exactement une.",
     "Indiquez la catégorie de TVA de l'article de cette ligne, puis relancez la validation."),
    (2, "L'article de la ligne de facture n° 1 indique 2 catégories de TVA, alors qu'il n'en faut qu'une seule.",
     "Conservez une seule catégorie de TVA pour l'article de cette ligne, puis relancez la validation."),
    (4, "L'article de la ligne de facture n° 1 indique 4 catégories de TVA, alors qu'il n'en faut qu'une seule.",
     "Conservez une seule catégorie de TVA pour l'article de cette ligne, puis relancez la validation."),
])
def test_ubl_sr_48_formulations(categories, message, advice):
    error = _one(SR48, _lines_model(_l3_line(categories=categories)))
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.received_value, error.expected_value) == (
        "Catégorie de TVA de l'article", "BT-151", str(categories), "1")


# ====================================================================================================
# LOT 4 — formulations des règles de listes de codes
# ====================================================================================================
# Hors fixture : modèle de la facture de référence, complété à la main. Textes écrits à la main.

from models.ubl_invoice import (  # noqa: E402
    UblEmbeddedDocumentOccurrence,
    UblInvoiceTypeCodeOccurrence,
    UblPeriodDescriptionCode,
    UblReasonCodeOccurrence,
)

L4_ITEM = "/ubl:Invoice/cac:AllowanceCharge"
ADVICE_WRITE_CODE = "Écrivez ce code exactement comme dans la liste : « {code} », puis relancez la validation."
SPACING = "une espace insécable ou un autre caractère d'espacement l'accompagne"
CASE = "majuscules et minuscules sont distinguées"


def _l4_reason(nodes, indicator="false", *, holder="ubl:Invoice", path=L4_ITEM, amount="20.00", parent=None,
               parent_path=None, currency="EUR"):
    nodes = _texts(nodes)
    return UblReasonCodeOccurrence(
        text_nodes=nodes, raw_text="".join(nodes), charge_indicators=[indicator],
        amounts=[_money(amount, "cbc:Amount", path, currency)] if amount is not None else [],
        allowance_charge_location=XmlLocation(path=path, line=67),
        holder_element=holder, holder_location=XmlLocation(path=path.rsplit("/", 1)[0], line=3),
        holder_parent_element=parent, holder_parent_location=XmlLocation(path=parent_path, line=8) if parent_path else None,
        location=XmlLocation(path=path + "/cbc:AllowanceChargeReasonCode", line=69))


def _l4_reasons_model(*occurrences, items=()):
    model = _reference()
    model.allowance_charge_reason_codes = list(occurrences)
    model.allowance_charge_contexts = list(items)
    return model


def _l4_period(nodes, *, holder="ubl:Invoice", path="/ubl:Invoice/cac:InvoicePeriod"):
    nodes = _texts(nodes)
    return UblPeriodDescriptionCode(
        text_nodes=nodes, raw_text="".join(nodes), holder_element=holder,
        holder_location=XmlLocation(path=path.rsplit("/", 1)[0], line=3),
        location=XmlLocation(path=path + "/cbc:DescriptionCode", line=16))


def _l4_periods_model(*occurrences):
    model = _reference()
    model.period_description_codes = list(occurrences)
    return model


def _l4_attachment(mime, *, holder="cac:AdditionalDocumentReference", parent="ubl:Invoice", identifiers=("PJ-1",),
                   path=None):
    path = path or f"/ubl:Invoice/{holder}"
    return UblEmbeddedDocumentOccurrence(
        mime_code=mime, holder_element=holder, holder_parent_element=parent, holder_ids=list(identifiers),
        holder_location=XmlLocation(path=path, line=16),
        location=XmlLocation(path=path + "/cac:Attachment/cbc:EmbeddedDocumentBinaryObject", line=18))


def _l4_attachments_model(*occurrences):
    model = _reference()
    model.embedded_documents = list(occurrences)
    return model


def test_lot4_templates_are_closed_and_their_placeholders_are_exact():
    assert LOT4_TEMPLATE_IDS == (
        T + CL001, T + CL001 + ".ecriture", T + CL002, T + CL002 + ".ecriture", T + CL003, T + CL003 + ".ecriture",
        T + CL006, T + CL006 + ".ecriture", T + P0112)
    assert len(LOT4_TEMPLATE_IDS) == 9 and len(TEMPLATE_IDS) == 16 + 9 + 13 + 9 + 18      # lot 5 — avant : 16 + 9 + 13 + 9
    placeholders = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).required_placeholders
                    for template_id in LOT4_TEMPLATE_IDS}
    assert placeholders == {
        T + CL001: {"code", "piece"},
        T + CL001 + ".ecriture": {"code", "piece", "ecart", "proche"},
        T + CL002: {"code", "element", "cette"},
        T + CL002 + ".ecriture": {"code", "element", "ecart", "proche"},
        T + CL003: {"code", "element", "cette"},
        T + CL003 + ".ecriture": {"code", "element", "ecart", "proche"},
        T + CL006: {"code", "lieu"},
        T + CL006 + ".ecriture": {"code", "lieu", "ecart", "proche"},
        T + P0112: {"code", "porteur", "pays"},
    }
    recommendations = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).recommendation_pattern
                       for template_id in LOT4_TEMPLATE_IDS}
    write_code = ADVICE_WRITE_CODE.replace("{code}", "{proche}")
    assert recommendations == {
        T + CL001: L4_ADVICE_FILE,
        T + CL001 + ".ecriture": L4_ADVICE_PDF.replace("application/pdf", "{proche}"),
        T + CL002: L4_ADVICE_ALLOWANCE.replace("cette remise", "{cette}"), T + CL002 + ".ecriture": write_code,
        T + CL003: L4_ADVICE_CHARGE.replace("cette charge", "{cette}"), T + CL003 + ".ecriture": write_code,
        T + CL006: L4_ADVICE_PERIOD, T + CL006 + ".ecriture": write_code,
        T + P0112: L4_ADVICE_TYPE,
    }
    # Aucun gabarit du lot ne nomme une balise, un attribut ni un identifiant de règle. Les listes sont nommées
    # (« UNCL 5189 », « UNCL 7161 », « UNCL 2005 », « types MIME ») : aucun mot d'un message n'est un code de l'une
    # des quatre listes exécutées, et aucune recommandation ne propose un code d'une liste longue. Seule exception,
    # voulue : la recommandation de CL006 donne les trois codes admis, tous et eux seuls, avec leur sens (la liste
    # est courte : le lecteur corrige sans chercher ailleurs). Celle de CL001 nomme les six formats en clair, sans
    # écrire aucun type MIME.
    # R16-b, lot 5 — attendu actualisé (avant : « set().union(*peppol.CODE_LISTS.values()) », le module n'exécutant alors que
    # ces quatre listes) : les quatre listes du lot 4, les seules que ces gabarits concernent.
    lot4_lists = [peppol.CODE_LIST_BR_CL_19, peppol.CODE_LIST_BR_CL_20, peppol.CODE_LIST_BR_CL_06, peppol.CODE_LIST_BR_CL_24]
    assert lot4_lists == list(peppol.CODE_LISTS.values())[:4]
    codes = set().union(*lot4_lists)
    assert len(codes) == 19 + 178 + 3 + 6
    for template_id in LOT4_TEMPLATE_IDS:
        template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        both = template.message_pattern + template.recommendation_pattern
        assert _PEPPOL_ARTEFACT.search(both) is None and "cbc" not in both and "mimeCode" not in both, template_id
        assert not re.search(r"ReasonCode|DescriptionCode|InvoiceTypeCode|BinaryObject|normalize|\$", both), template_id
        assert not codes & set(re.findall(r"[A-Za-z0-9/.+-]+", template.message_pattern)), template_id
        proposed = codes & set(re.findall(r"[A-Za-z0-9/.+-]+", template.recommendation_pattern))
        assert proposed == (set(peppol.CODE_LIST_BR_CL_06) if template_id == T + CL006 else set()), template_id
        assert "326" not in both and "384" not in both, template_id        # les deux codes viennent du document
    names = "".join(mt.PEPPOL_INVOICE_REGISTRY.get_template(t).message_pattern for t in LOT4_TEMPLATE_IDS)
    assert [names.count(name) for name in ("UNCL 5189", "UNCL 7161", "UNCL 2005", "types MIME")] == [2, 2, 2, 1]


@pytest.mark.parametrize("rule_id, indicator, nodes, message, advice, received", [
    # Code hors liste : le code lu est cité, la liste est nommée.
    (CL002, "false", "ZZZ", "Le code de motif « ZZZ » de la remise appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_ALLOWANCE, L4_ADVICE_ALLOWANCE, "ZZZ"),
    (CL003, "true", "95", "Le code de motif « 95 » de la charge appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_CHARGE, L4_ADVICE_CHARGE, "95"),
    # Espaces XML internes : le code est cité tel que la règle le compare (espaces normalisés).
    (CL002, "false", " 9 \n 5 ", "Le code de motif « 9 5 » de la remise appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_ALLOWANCE, L4_ADVICE_ALLOWANCE, "9 5"),
    # Code vide, ou fait des seuls espaces : rien n'est cité entre guillemets.
    (CL002, "false", None, "Le code de motif sans valeur de la remise appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_ALLOWANCE, L4_ADVICE_ALLOWANCE, None),
    (CL003, "true", " \n ", "Le code de motif sans valeur de la charge appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_CHARGE, L4_ADVICE_CHARGE, None),
    # Code de la liste accompagné d'un caractère d'espacement que normalize-space ne retire pas.
    (CL002, "false", "95 ",
     "Le code de motif « 95 » de la remise appliquée à l'ensemble de la facture (20.00 EUR) n'est pas écrit comme dans "
     "la liste UNCL 5189 des motifs de remise : " + SPACING + ".", ADVICE_WRITE_CODE.format(code="95"), "95"),
    (CL003, "true", " FC", "Le code de motif « FC » de la charge appliquée à l'ensemble de la facture (20.00 EUR) "
     "n'est pas écrit comme dans la liste UNCL 7161 des motifs de charge : " + SPACING + ".",
     ADVICE_WRITE_CODE.format(code="FC"), "FC"),
    # Code de la liste écrit avec d'autres majuscules ou minuscules.
    (CL003, "true", "Fc", "Le code de motif « Fc » de la charge appliquée à l'ensemble de la facture (20.00 EUR) n'est "
     "pas écrit comme dans la liste UNCL 7161 des motifs de charge : " + CASE + ".",
     ADVICE_WRITE_CODE.format(code="FC"), "Fc"),
    # Casse ET espacement à la fois, ou code simplement absent de la liste : formulation générale.
    (CL003, "true", "fc ", "Le code de motif « fc  » de la charge appliquée à l'ensemble de la facture (20.00 EUR)"
     + L4_NOT_CHARGE, L4_ADVICE_CHARGE, "fc "),
])
def test_reason_code_formulations(rule_id, indicator, nodes, message, advice, received):
    error = _one(rule_id, _l4_reasons_model(_l4_reason(nodes, indicator)))
    assert error.message == message and error.recommendation == advice
    assert error.received_value == received and error.expected_value is None
    noun = "remise" if rule_id == CL002 else "charge"
    assert error.field_name == f"Code de motif de la {noun}"
    assert error.bt == ("BT-98" if rule_id == CL002 else "BT-105")


def test_reason_code_designations_of_the_allowance_or_charge():
    """La remise ou la charge qui porte le code est désignée comme au lot 2 lorsqu'elle est de niveau document ou
    de ligne (même fonction, rang compris) ; par sa situation lorsqu'elle est ailleurs."""
    line = XmlLocation(path=LINE_1, line=8, document_level=True)
    # Deux remises de niveau document : chacune porte son rang, comme dans les messages du lot 2.
    items = [_item("false", "20.00", position=1), _item("false", "7.00", position=2)]
    model = _l4_reasons_model(_l4_reason("ZZZ", path=L4_ITEM + "[2]", amount="7.00"), items=items)
    error = _one(CL002, model)
    assert error.message == ("Le code de motif « ZZZ » de la 2e remise appliquée à l'ensemble de la facture (7.00 EUR)"
                             + L4_NOT_ALLOWANCE)
    assert error.message.split(" de la ", 1)[1].startswith(CHECKS[R043](_items_model(
        _item("0", "20.00", position=1), _item("0", "7.00", position=2)))[1].message.split(" pour la ", 1)[1].split(",")[0])
    # Remise et charge de ligne.
    model = _l4_reasons_model(
        _l4_reason("ZZZ", holder="cac:InvoiceLine", path=LINE_1 + "/cac:AllowanceCharge", amount="5.00"),
        items=[_item("false", "5.00", line=line)])
    model.allowance_charge_contexts[0].location = XmlLocation(path=LINE_1 + "/cac:AllowanceCharge", line=91)
    error = _one(CL002, model)
    assert error.message == ("Le code de motif « ZZZ » de la remise de 5.00 EUR appliquée à la ligne de facture n° 1"
                             + L4_NOT_ALLOWANCE)
    assert (error.bt, error.field_name) == ("BT-140", "Code de motif de la remise")
    error = _one(CL003, _l4_reasons_model(
        _l4_reason("95", "true", holder="cac:InvoiceLine", path=LINE_1 + "/cac:AllowanceCharge", amount="3.00")))
    assert error.message == ("Le code de motif « 95 » de la charge de 3.00 EUR appliquée à la ligne de facture n° 1"
                             + L4_NOT_CHARGE)
    assert (error.bt, error.recommendation) == ("BT-145", L4_ADVICE_CHARGE)
    # Remise d'un prix : la ligne est citée ; sans ligne connue, « d'un article ». Aucun terme métier.
    price = LINE_1 + "/cac:Price/cac:AllowanceCharge"
    error = _one(CL002, _l4_reasons_model(
        _l4_reason("ZZZ", holder="cac:Price", path=price, amount="1.50", parent="cac:InvoiceLine", parent_path=LINE_1)))
    assert error.message == ("Le code de motif « ZZZ » de la remise de 1.50 EUR appliquée au prix unitaire de la ligne de "
                             "facture n° 1" + L4_NOT_ALLOWANCE)
    assert error.bt == ""
    error = _one(CL002, _l4_reasons_model(_l4_reason(
        "ZZZ", holder="cac:Price", path="/ubl:Invoice/x/cac:Price/cac:AllowanceCharge", amount=None, parent="x",
        parent_path="/ubl:Invoice/x")))
    assert error.message == "Le code de motif « ZZZ » de la remise appliquée au prix unitaire d'un article" + L4_NOT_ALLOWANCE
    # Ailleurs : le nom de l'élément qui porte la remise, entre guillemets et sans préfixe.
    error = _one(CL003, _l4_reasons_model(_l4_reason(
        "95", "true", holder="cac:DeliveryTerms", path="/ubl:Invoice/cac:DeliveryTerms/cac:AllowanceCharge", amount=None)))
    assert error.message == "Le code de motif « 95 » de la charge placée dans « DeliveryTerms »" + L4_NOT_CHARGE
    assert error.bt == ""
    # Document placé dans la facture.
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    nested.allowance_charge_reason_codes = [_l4_reason("ZZZ", path=NESTED + "/cac:AllowanceCharge", amount="2.00")]
    error = _one(CL002, nested)
    assert error.message == ("Le code de motif « ZZZ » de la remise appliquée à l'ensemble d'un document placé à "
                             "l'intérieur de la facture (2.00 EUR)" + L4_NOT_ALLOWANCE)


@pytest.mark.parametrize("occurrence, message, advice, field_name, bt, received", [
    (_l4_period("99"), "Le code « 99 » indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD,
     "Code de la date d'exigibilité de la TVA", "BT-8", "99"),
    (_l4_period(None), "Le code sans valeur indiqué dans la période de facturation" + L4_NOT_PERIOD, L4_ADVICE_PERIOD,
     "Code de la date d'exigibilité de la TVA", "BT-8", None),
    (_l4_period("35 "), "Le code « 35 » indiqué dans la période de facturation n'est pas écrit comme dans la liste "
     "UNCL 2005 des codes de date d'exigibilité de la TVA : " + SPACING + ".", ADVICE_WRITE_CODE.format(code="35"),
     "Code de la date d'exigibilité de la TVA", "BT-8", "35"),
    # Période d'une ligne, période placée ailleurs : le lieu est dit, sans terme métier.
    (_l4_period("99", holder="cac:InvoiceLine", path=LINE_1 + "/cac:InvoicePeriod"),
     "Le code « 99 » indiqué dans la période de facturation de la ligne de facture n° 1" + L4_NOT_PERIOD,
     L4_ADVICE_PERIOD, "Code de description de la période de facturation", "", "99"),
    (_l4_period("99", holder="cac:Shipment", path="/ubl:Invoice/cac:Delivery/cac:Shipment/cac:InvoicePeriod"),
     "Le code « 99 » indiqué dans une période de facturation placée dans « Shipment »" + L4_NOT_PERIOD,
     L4_ADVICE_PERIOD, "Code de description de la période de facturation", "", "99"),
])
def test_cl006_formulations(occurrence, message, advice, field_name, bt, received):
    error = _one(CL006, _l4_periods_model(occurrence))
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.received_value) == (field_name, bt, received)
    assert (error.xml_tag, error.line) == (occurrence.location.path, 16)


def test_cl006_wording_for_a_document_placed_inside_the_invoice():
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    nested.period_description_codes = [_l4_period("99", path=NESTED + "/cac:InvoicePeriod")]
    error = _one(CL006, nested)
    assert error.message == ("Le code « 99 » indiqué dans la période de facturation d'un document placé à l'intérieur de "
                             "la facture" + L4_NOT_PERIOD)
    assert error.bt == ""


def _l4_types_model(codes, supplier=("FR",), customer=("FR",)):
    model = _reference()
    model.invoice_type_code_occurrences = list(codes)
    model.supplier_country_codes, model.customer_country_codes = list(supplier), list(customer)
    return model


def test_p0112_formulations():
    root = UblInvoiceTypeCodeOccurrence(raw_text=" 326\n", parent="ubl:Invoice",
                                        location=XmlLocation(path="/ubl:Invoice/cbc:InvoiceTypeCode", line=11))
    error = _one(P0112, _l4_types_model([root]))
    assert error.message == "Le code de type « 326 » de la facture" + L4_GERMAN.format(supplier="FR", customer="FR")
    assert error.recommendation == L4_ADVICE_TYPE
    assert (error.field_name, error.bt, error.received_value) == ("Code de type de la facture", "BT-3", "326")
    # Pays : cités tels que lus (espaces normalisés) ; « non indiqué » lorsqu'une adresse n'en porte pas.
    error = _one(P0112, _l4_types_model([root], supplier=(" de ",), customer=()))
    assert error.message == "Le code de type « 326 » de la facture" + L4_GERMAN.format(supplier="de", customer="non indiqué")
    # Document placé dans la facture ; élément placé hors de tout document.
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    nested.invoice_type_code_occurrences = [
        UblInvoiceTypeCodeOccurrence(raw_text="384", parent="ubl:Invoice",
                                     location=XmlLocation(path=NESTED + "/cbc:InvoiceTypeCode", line=12)),
        UblInvoiceTypeCodeOccurrence(raw_text="384", parent="ExtensionContent", location=XmlLocation(
            path="/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:InvoiceTypeCode", line=10))]
    first, second = CHECKS[P0112](nested)
    assert first.message == ("Le code de type « 384 » d'un document placé à l'intérieur de la facture"
                             + L4_GERMAN.format(supplier="FR", customer="FR"))
    assert second.message == ("Le code de type « 384 » placé dans « ExtensionContent »"
                              + L4_GERMAN.format(supplier="FR", customer="FR"))
    assert (first.bt, second.bt) == ("", "")
    for error in (first, second):
        assert_reads_like_plain_french(error.message)


@pytest.mark.parametrize("occurrence, message, advice, bt, received", [
    (_l4_attachment("application/xml"),
     "Le type de fichier « application/xml » de la pièce jointe du document justificatif « PJ-1 »" + L4_NOT_FILE,
     L4_ADVICE_FILE, "BT-125", "application/xml"),
    # Référence du document justificatif : espaces normalisés ; sans référence, rien n'est cité.
    (_l4_attachment("image/gif", identifiers=("  Bon de\n livraison 7 ",)),
     "Le type de fichier « image/gif » de la pièce jointe du document justificatif « Bon de livraison 7 »"
     + L4_NOT_FILE, L4_ADVICE_FILE, "BT-125", "image/gif"),
    (_l4_attachment("image/gif", identifiers=("",)),
     "Le type de fichier « image/gif » de la pièce jointe d'un document justificatif" + L4_NOT_FILE,
     L4_ADVICE_FILE, "BT-125", "image/gif"),
    # Attribut vide, ou fait des seuls espaces.
    (_l4_attachment(""), "Le type de fichier sans valeur de la pièce jointe du document justificatif « PJ-1 »"
     + L4_NOT_FILE, L4_ADVICE_FILE, "BT-125", None),
    (_l4_attachment("  "), "Le type de fichier sans valeur de la pièce jointe du document justificatif « PJ-1 »"
     + L4_NOT_FILE, L4_ADVICE_FILE, "BT-125", None),
    # Type de la liste écrit autrement : casse, espaces (aucune normalisation pour un attribut).
    (_l4_attachment("IMAGE/PNG"),
     "Le type de fichier « IMAGE/PNG » de la pièce jointe du document justificatif « PJ-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : " + CASE + ".",
     L4_ADVICE_PDF.replace("application/pdf", "image/png"), "BT-125", "IMAGE/PNG"),
    (_l4_attachment(" text/csv"),
     "Le type de fichier « text/csv » de la pièce jointe du document justificatif « PJ-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : un caractère d'espacement l'accompagne.",
     L4_ADVICE_PDF.replace("application/pdf", "text/csv"), "BT-125", "text/csv"),
    # Pièce jointe d'une autre référence de document, ou placée hors de toute référence : aucun terme métier.
    (_l4_attachment("text/plain", holder="cac:ContractDocumentReference"),
     "Le type de fichier « text/plain » de la pièce jointe placée dans « ContractDocumentReference »"
     + L4_NOT_FILE, L4_ADVICE_FILE, "", "text/plain"),
    (_l4_attachment("text/plain", holder=None, parent=None, identifiers=(), path="/ubl:Invoice/x"),
     "Le type de fichier « text/plain » de la pièce jointe" + L4_NOT_FILE, L4_ADVICE_FILE, "", "text/plain"),
])
def test_cl001_formulations(occurrence, message, advice, bt, received):
    error = _one(CL001, _l4_attachments_model(occurrence))
    assert error.message == message and error.recommendation == advice
    assert (error.field_name, error.bt, error.received_value) == ("Type de fichier de la pièce jointe", bt, received)
    assert error.xml_tag == occurrence.location.path + "/@mimeCode" and error.line == 18


def test_cl001_wording_for_a_document_placed_inside_the_invoice_and_for_the_longest_type():
    nested = parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))
    nested.embedded_documents = [_l4_attachment("a/b", path=NESTED + "/cac:AdditionalDocumentReference")]
    error = _one(CL001, nested)
    assert error.message == ("Le type de fichier « a/b » de la pièce jointe du document justificatif « PJ-1 » "
                             "(dans un document placé à l'intérieur de la facture)" + L4_NOT_FILE)
    assert error.bt == ""
    # Le plus long type de la liste, écrit avec une majuscule : la phrase reste sous la longueur admise.
    longest = max(peppol.CODE_LIST_BR_CL_24, key=len)
    error = _one(CL001, _l4_attachments_model(_l4_attachment(longest.capitalize())))
    assert error.message.endswith(" : " + CASE + ".") and longest.capitalize() in error.message
    assert error.recommendation == L4_ADVICE_PDF.replace("application/pdf", longest)


def test_list_rule_and_r008_say_two_different_things_about_the_same_empty_code(tmp_path):
    """Un code vide donne deux messages, de deux assertions officielles distinctes : R008 dit que l'élément est
    présent mais vide ; la règle de liste dit à quelle liste le code doit appartenir. Les deux phrases ne se
    répètent pas, et portent sur le même emplacement."""
    report = _run("pep_r16_cl006_code_vide.xml", tmp_path).report
    assert [(e["regle"], e["message"], e["balise_xml"]) for e in report["erreurs"]] == [
        (R008, "L'élément « DescriptionCode », placé dans « InvoicePeriod », est présent mais vide.",
         "/ubl:Invoice/cac:InvoicePeriod/cbc:DescriptionCode"),
        (CL006, "Le code sans valeur indiqué dans la période de facturation" + L4_NOT_PERIOD,
         "/ubl:Invoice/cac:InvoicePeriod/cbc:DescriptionCode")]
    assert [e["recommandation"] for e in report["erreurs"]] == [L3_ADVICE_EMPTY, L4_ADVICE_PERIOD]


def test_lot4_messages_quote_the_code_read_and_never_enumerate_the_list(tmp_path):
    """Le message cite le code du document et nomme la liste ; ni lui ni la recommandation ne citent entre
    guillemets un code de la liste — sauf, pour un code mal écrit, le code même que le document a voulu écrire.
    (La recommandation de CL006 donne, hors guillemets, les trois codes admis : test des gabarits ci-dessus.)"""
    own = {CL002: peppol.CODE_LIST_BR_CL_19, CL003: peppol.CODE_LIST_BR_CL_20, CL006: peppol.CODE_LIST_BR_CL_06,
           CL001: peppol.CODE_LIST_BR_CL_24}
    seen = 0
    for name in sorted(p.name for p in FIX.glob("pep_r16_*.xml")):
        report = _run(name, tmp_path / name).report
        for entry in (e for e in report["erreurs"] if e["regle"] in LOT4_RULE_IDS):
            seen += 1
            if entry.get("valeur_recue") is not None:
                assert f"« {entry['valeur_recue']} »" in entry["message"], (name, entry["message"])
            if entry["regle"] == P0112:
                assert entry["valeur_recue"] in ("326", "384"), name
                continue
            words = set(re.findall(r"« ([^»]*) »", entry["message"] + " " + entry["recommandation"]))
            quoted_codes = {word for word in words if word in own[entry["regle"]]}
            if quoted_codes:
                # Seule la variante « écriture » cite un code de la liste : celui que le document porte, mal écrit.
                assert "n'est pas écrit comme dans la liste" in entry["message"], (name, entry["message"])
                assert len(quoted_codes) == 1 and entry["valeur_recue"].lower() == quoted_codes.pop().lower(), name
            else:
                assert "ne figure pas dans la liste" in entry["message"], (name, entry["message"])
    # R16-b, lot 5 — attendu actualisé (avant : 30) : la fixture « code de motif vide » du lot 5 ajoute une violation de CL002.
    assert seen == 31


# ====================================================================================================
# LOT 5 — listes de codes du noyau CEN : BR-CL-01, 03, 04, 14, 16, 17, 18, 22, 23
# ====================================================================================================
# Textes écrits à la main puis confrontés au vrai pipeline (table RULE_MESSAGES) ; formulations que les fixtures
# n'atteignent pas : modèles construits à la main.

from models.ubl_invoice import UblCodeOccurrence, UblInvoiceTypeCodeOccurrence  # noqa: E402

L5_ADVICE = {
    CL01: "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, puis relancez la validation.",
    CL03: ("Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, puis "
           "relancez la validation."),
    CL04: ("Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, puis relancez la "
           "validation."),
    CL14: ("Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, puis relancez la "
           "validation."),
    CL16: ("Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, puis relancez la "
           "validation."),
    CL17: ("Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), "
           "K (livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou "
           "B (paiement scindé), puis relancez la validation."),
    CL22: ("Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
           "et indiquez le motif d'exonération en toutes lettres, puis relancez la validation."),
    CL23: ("Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, "
           "puis relancez la validation."),
}
L5_ADVICE[CL18] = L5_ADVICE[CL17]
L5_NOT_LISTED = {
    CL01: " ne figure pas dans la liste des codes de type de facture admis (UNCL 1001).",
    CL03: " ne figure pas dans la liste des codes de devise admis (ISO 4217).",
    CL04: " ne figure pas dans la liste des codes de devise admis (ISO 4217).",
    CL14: " ne figure pas dans la liste des codes de pays admis (ISO 3166-1).",
    CL16: " ne figure pas dans la liste des codes de moyen de paiement admis (UNCL 4461).",
    CL17: " ne figure pas dans la liste des codes de catégorie de TVA admis (UNCL 5305).",
    CL18: " ne figure pas dans la liste des codes de catégorie de TVA admis (UNCL 5305).",
    CL22: " ne figure pas dans la liste des codes de motif d'exonération admis (VATEX).",
    CL23: " ne figure pas dans la liste des codes d'unité de mesure admis (UN/ECE, Recommandations 20 et 21).",
}
L5_LIST_NAMES = {CL01: "UNCL 1001", CL03: "ISO 4217", CL04: "ISO 4217", CL14: "ISO 3166-1", CL16: "UNCL 4461",
                 CL17: "UNCL 5305", CL18: "UNCL 5305", CL22: "VATEX", CL23: "UN/ECE"}
L5_OWN_LISTS = {
    CL01: peppol.CODE_LIST_BR_CL_01, CL03: peppol.CODE_LIST_BR_CL_03, CL04: peppol.CODE_LIST_BR_CL_04,
    CL14: peppol.CODE_LIST_BR_CL_14, CL16: peppol.CODE_LIST_BR_CL_16, CL17: peppol.CODE_LIST_BR_CL_17,
    CL18: peppol.CODE_LIST_BR_CL_18, CL22: peppol.CODE_LIST_BR_CL_22, CL23: peppol.CODE_LIST_BR_CL_23}
L5_SUPPLIER = "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode"
L5_BREAKDOWN = "/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory"
L5_NESTED_NOTE = " (dans un document placé à l'intérieur de la facture)"
L5_FIELDS = {
    CL04: "document_currency_code_occurrences", CL14: "country_code_occurrences", CL16: "payment_means_code_occurrences",
    CL17: "tax_category_id_occurrences", CL18: "classified_tax_category_id_occurrences",
    CL22: "tax_exemption_reason_code_occurrences", CL23: "unit_code_occurrences"}


def _l5_code(value, element, ancestors, path):
    return UblCodeOccurrence(element=element, value=value, ancestors=list(ancestors),
                             location=XmlLocation(path=path, line=20))


def _l5_one(rule_id, occurrence, model=None):
    """Seule violation de la règle pour un modèle dont le contexte ne porte que `occurrence`."""
    model = model or _reference()
    setattr(model, L5_FIELDS[rule_id], [occurrence])
    (error,) = CHECKS[rule_id](model)
    assert_reads_like_plain_french(error.message)
    assert_reads_like_plain_french(error.recommendation)
    assert _PEPPOL_ARTEFACT.search(error.message + error.recommendation + error.field_name) is None
    return error


def _l5_nested():
    return parse_ubl_invoice(str(FIX / "pep_r16_r003_document_dans_extension.xml"))


def test_lot5_templates_are_closed_and_their_placeholders_are_exact():
    assert LOT5_TEMPLATE_IDS == tuple(
        T + rule_id + suffix for rule_id in LOT5_RULE_IDS for suffix in ("", ".ecriture"))
    assert len(LOT5_TEMPLATE_IDS) == 18 and len(TEMPLATE_IDS) == 16 + 9 + 13 + 9 + 18
    placeholders = {template_id: mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id).required_placeholders
                    for template_id in LOT5_TEMPLATE_IDS}
    holders = {CL01: {"porteur"}, CL03: {"montant", "valeur"}, CL04: {"porteur"}, CL14: {"porteur"}, CL16: {"moyen"},
               CL17: {"porteur"}, CL18: {"porteur"}, CL22: {"porteur"}, CL23: {"porteur"}}
    assert placeholders == {
        **{T + rule_id: {"code"} | holder for rule_id, holder in holders.items()},
        **{T + rule_id + ".ecriture": {"code", "ecart", "proche"} | holder for rule_id, holder in holders.items()}}
    write_code = ADVICE_WRITE_CODE.replace("{code}", "{proche}")
    for rule_id in LOT5_RULE_IDS:
        template = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + rule_id)
        written = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + rule_id + ".ecriture")
        assert template.recommendation_pattern == L5_ADVICE[rule_id], rule_id
        assert written.recommendation_pattern == write_code, rule_id
        assert template.message_pattern.endswith(L5_NOT_LISTED[rule_id]), rule_id
        assert "{ecart}." == written.message_pattern[-8:] and "comme dans la liste" in written.message_pattern, rule_id
        # La liste est nommée en clair dans les deux formulations ; aucune balise, aucun attribut, aucun identifiant.
        for text in (template.message_pattern, written.message_pattern):
            assert L5_LIST_NAMES[rule_id] in text, rule_id
        both = (template.message_pattern + template.recommendation_pattern + written.message_pattern
                + written.recommendation_pattern)
        assert _PEPPOL_ARTEFACT.search(both) is None and "cbc" not in both and "cac" not in both, rule_id
        assert not re.search(r"TaxCategory|PaymentMeansCode|IdentificationCode|InvoiceTypeCode|normalize|\$", both), rule_id
        assert len(template.recommendation_pattern) <= 260
    # BR-CL-17 et BR-CL-18 : mêmes textes (même assertion, même liste), deux gabarits.
    for suffix in ("", ".ecriture"):
        first = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + CL17 + suffix)
        second = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + CL18 + suffix)
        assert (first.message_pattern, first.recommendation_pattern) == (second.message_pattern, second.recommendation_pattern)


def test_lot5_recommendations_name_the_long_lists_and_give_the_ten_vat_categories_in_full():
    """Les listes longues (types de facture, devises, pays, moyens de paiement, motifs d'exonération, unités de mesure)
    sont nommées, jamais énumérées : aucun gabarit n'en cite un code. La liste des dix catégories de TVA, courte, est
    donnée en entier, chaque code avec son sens — celui que le fichier CEN établit (tests des règles)."""
    for rule_id in LOT5_RULE_IDS:
        for suffix in ("", ".ecriture"):
            template = mt.PEPPOL_INVOICE_REGISTRY.get_template(T + rule_id + suffix)
            in_message = {word for word in re.findall(r"[A-Za-z0-9-]+", template.message_pattern)
                          if word in L5_OWN_LISTS[rule_id]}
            in_advice = {word for word in re.findall(r"[A-Za-z0-9-]+", template.recommendation_pattern)
                         if word in L5_OWN_LISTS[rule_id]}
            if rule_id == CL23 and not suffix:
                # « Recommandations 20 et 21 » : le nom de la liste, dont les deux numéros sont aussi des codes d'unité.
                assert in_message == in_advice == {"20", "21"}
            elif rule_id in (CL17, CL18) and not suffix:
                assert in_message == set() and in_advice == set(peppol.CODE_LIST_BR_CL_17), rule_id
            else:
                assert in_message == set() == in_advice, (rule_id, suffix)
    for rule_id in LOT5_RULE_IDS:
        if rule_id not in (CL17, CL18):
            assert "(" not in L5_ADVICE[rule_id] and "«" not in L5_ADVICE[rule_id], rule_id
    advice = L5_ADVICE[CL17]
    given = re.findall(r"\b([A-Z]{1,2}) \(([^)]+)\)", advice)
    assert given == [("S", "taux normal"), ("Z", "taux zéro"), ("E", "exonéré"), ("AE", "autoliquidation"),
                     ("K", "livraison intracommunautaire"), ("G", "exportation hors UE"), ("O", "non soumis à la TVA"),
                     ("L", "IGIC"), ("M", "IPSI"), ("B", "paiement scindé")]
    assert {code for code, _meaning in given} == set(peppol.CODE_LIST_BR_CL_17) == set(peppol.CODE_LIST_BR_CL_18)
    assert advice.startswith("Indiquez l'un des dix codes admis : ") and len(advice) <= 260


def test_lot5_messages_quote_the_code_read_and_never_propose_a_code_of_a_long_list(tmp_path):
    """Par le vrai pipeline, sur toutes les fixtures : le message cite le code du document ; ni lui ni la recommandation
    ne citent entre guillemets un code de la liste — sauf, pour un code mal écrit, le code même que le document a
    voulu écrire."""
    seen = 0
    for name in sorted(p.name for p in FIX.glob("pep_r16_*.xml")):
        report = _run(name, tmp_path / name).report
        for entry in (e for e in report["erreurs"] if e["regle"] in LOT5_RULE_IDS):
            seen += 1
            received = entry.get("valeur_recue")
            if received is not None:
                assert f"« {received} »" in entry["message"], (name, entry["message"])
            else:
                assert " sans valeur " in entry["message"], (name, entry["message"])
            words = set(re.findall(r"« ([^»]*) »", entry["message"] + " " + entry["recommandation"]))
            quoted_codes = {word for word in words if word in L5_OWN_LISTS[entry["regle"]]}
            if quoted_codes:
                assert "comme dans la liste" in entry["message"], (name, entry["message"])
                assert len(quoted_codes) == 1 and received.upper() == quoted_codes.pop().upper(), name
            else:
                assert "ne figure pas dans la liste" in entry["message"], (name, entry["message"])
            assert entry["recommandation"] in (
                L5_ADVICE[entry["regle"]], ADVICE_WRITE_CODE.format(code=(received or "").upper())), name
    # Décompte fait à la main, par règle, sur les fixtures du lot : BR-CL-01 six violations, BR-CL-03 six, les fixtures
    # BR-CL-04 vingt-trois (deux fois neuf montants et la devise, puis trois), BR-CL-14 huit, BR-CL-16 sept, les fixtures
    # BR-CL-17 huit, BR-CL-18 huit, BR-CL-22 six, BR-CL-23 sept ; dix-sept pour la fixture multi-erreurs ; cinq pour les
    # fixtures des lots précédents.
    assert seen == 6 + 6 + 23 + 8 + 7 + 8 + 8 + 6 + 7 + 17 + 5 == 101


@pytest.mark.parametrize("value, variant, shown, near, gap", [
    ("EURO", None, "« EURO »", None, None), ("", None, "sans valeur", None, None), ("  ", None, "sans valeur", None, None),
    ("eur", "ecriture", "« eur »", "EUR", CASE), ("EUR ", "ecriture", "« EUR »", "EUR", SPACING),
    (" EUR", "ecriture", "« EUR »", "EUR", SPACING), ("EU R", None, "« EU R »", None, None),
    ("eur ", None, "« eur  »", None, None),       # deux écarts à la fois : aucun code proche n'est proposé
])
def test_lot5_writing_variant_is_chosen_like_in_lot4(value, variant, shown, near, gap):
    got_variant, values, _received = peppol._code_variant(value, peppol.CODE_LIST_BR_CL_03)
    assert got_variant == variant and values["code"] == shown
    assert (values.get("proche"), values.get("ecart")) == (near, gap)


def test_br_cl_22_writing_variant_never_blames_the_case():
    """BR-CL-22 compare le code mis en majuscules : la casse n'est jamais un écart ; seul un caractère d'espacement
    accolé au code l'est, et le code proposé est celui de la liste."""
    codes = peppol.CODE_LIST_BR_CL_22
    assert peppol._code_variant("vatex-eu-132 ", codes, fold=True) == (
        "ecriture", {"code": "« vatex-eu-132 »", "proche": "VATEX-EU-132", "ecart": SPACING}, "vatex-eu-132")
    assert peppol._code_variant("VATEX-XX-1", codes, fold=True) == (None, {"code": "« VATEX-XX-1 »"}, "VATEX-XX-1")
    assert peppol._near_code("vatex-eu-132", codes, True) is None and peppol._near_code("vatex-eu-132", codes) == (
        "VATEX-EU-132", False)
    error = _l5_one(CL22, _l5_code("vatex-eu-132 ", "cbc:TaxExemptionReasonCode",
                                   ["cac:TaxCategory", "cac:TaxSubtotal", "cac:TaxTotal", "ubl:Invoice"],
                                   L5_BREAKDOWN + "/cbc:TaxExemptionReasonCode"))
    assert error.message == (
        "Le code de motif d'exonération de TVA « vatex-eu-132 » de la ventilation de TVA n° 1 n'est pas écrit comme dans "
        "la liste VATEX des codes de motif d'exonération : " + SPACING + ".")
    assert error.recommendation == ADVICE_WRITE_CODE.format(code="VATEX-EU-132")
    assert (error.bt, error.field_name, error.received_value) == ("BT-121", "Code de motif d'exonération de TVA", "vatex-eu-132")


def test_br_cl_01_and_04_name_the_document_that_carries_the_code():
    nested = _l5_nested()
    nested.invoice_type_code_occurrences = [UblInvoiceTypeCodeOccurrence(
        raw_text="999", parent="ubl:Invoice", location=XmlLocation(path=NESTED + "/cbc:InvoiceTypeCode", line=20))]
    (error,) = CHECKS[CL01](nested)
    assert error.message == "Le code de type « 999 » d'un document placé à l'intérieur de la facture" + L5_NOT_LISTED[CL01]
    assert (error.bt, error.field_name, error.recommendation) == ("", "Code de type de la facture", L5_ADVICE[CL01])
    model = _reference()
    model.invoice_type_code_occurrences = [UblInvoiceTypeCodeOccurrence(raw_text="999", parent=None, location=None)]
    (error,) = CHECKS[CL01](model)
    assert error.message == "Le code de type « 999 » du document" + L5_NOT_LISTED[CL01]
    assert (error.xml_tag, error.line) == ("/ubl:Invoice/cbc:InvoiceTypeCode", None)
    error = _l5_one(CL04, _l5_code("XXZ", "cbc:DocumentCurrencyCode", ["ubl:Invoice", "ExtensionContent"],
                                   NESTED + "/cbc:DocumentCurrencyCode"), _l5_nested())
    assert error.message == "Le code de devise « XXZ » d'un document placé à l'intérieur de la facture" + L5_NOT_LISTED[CL04]
    assert (error.bt, error.field_name) == ("", "Code de devise")
    error = _l5_one(CL04, _l5_code("eur", "cbc:DocumentCurrencyCode", ["ubl:Invoice"], "/ubl:Invoice/cbc:DocumentCurrencyCode"))
    assert error.message == ("Le code de devise « eur » de la facture n'est pas écrit comme dans la liste ISO 4217 des codes "
                             "de devise : " + CASE + ".")
    assert (error.bt, error.field_name, error.recommendation) == (
        "BT-5", "Devise de la facture", ADVICE_WRITE_CODE.format(code="EUR"))


@pytest.mark.parametrize("element, parent, currency, text, sentence, field_name, bt", [
    ("cbc:TaxableAmount", "cac:TaxSubtotal", "EUX", "200.00",
     "Le code de devise « EUX » indiqué pour la base imposable d'une ventilation de TVA (200.00)",
     "Base imposable d'une ventilation de TVA", "BT-116"),
    ("cbc:PayableRoundingAmount", "cac:LegalMonetaryTotal", "EUX", "0.01",
     "Le code de devise « EUX » indiqué pour l'arrondi du montant à payer (0.01)", "Arrondi du montant à payer", "BT-114"),
    ("cbc:Amount", "cac:AllowanceCharge", "EUX", "20.00",
     "Le code de devise « EUX » indiqué pour le montant de la remise ou de la charge (20.00)",
     "Montant de la remise ou de la charge", "BT-92/BT-99"),
    ("cbc:PriceAmount", "cac:Price", "EUX", "100.00",
     "Le code de devise « EUX » indiqué pour le prix unitaire (100.00)", "Prix unitaire", "BT-146"),
    ("cbc:TaxAmount", "cac:TaxTotal", "EUX", "",
     "Le code de devise « EUX » indiqué pour le montant total de TVA (sans valeur)", "Montant total de TVA", "BT-111"),
    # Attribut absent (refusé par le schéma) : lu comme une valeur vide.
    ("cbc:PayableAmount", "cac:LegalMonetaryTotal", None, "240.00",
     "Le code de devise sans valeur indiqué pour le montant à payer (240.00)", "Montant à payer", "BT-115"),
])
def test_br_cl_03_names_each_amount_like_the_currency_rule(element, parent, currency, text, sentence, field_name, bt):
    model = _reference()
    model.amount_occurrences = [UblAmountOccurrence(
        element=element, parent=parent, raw_text=text, currency_id=currency,
        location=XmlLocation(path="/ubl:Invoice/" + parent + "/" + element, line=20))]
    (error,) = CHECKS[CL03](model)
    assert error.message == sentence + L5_NOT_LISTED[CL03] and error.recommendation == L5_ADVICE[CL03]
    assert (error.field_name, error.bt, error.received_value) == (field_name, bt, currency)
    assert error.xml_tag == "/ubl:Invoice/" + parent + "/" + element + "/@currencyID"
    assert_reads_like_plain_french(error.message)


@pytest.mark.parametrize("ancestors, path, model, holder, field_name, bt", [
    (["cac:Country", "cac:PostalAddress", "cac:Party", "cac:AccountingCustomerParty", "ubl:Invoice"],
     L5_SUPPLIER.replace("Supplier", "Customer"), None, "de l'adresse de l'acheteur",
     "Code de pays de l'adresse de l'acheteur", "BT-55"),
    (["cac:Country", "cac:PostalAddress", "cac:TaxRepresentativeParty", "ubl:Invoice"],
     "/ubl:Invoice/cac:TaxRepresentativeParty/cac:PostalAddress/cac:Country/cbc:IdentificationCode", None,
     "de l'adresse du représentant fiscal du vendeur", "Code de pays de l'adresse du représentant fiscal du vendeur",
     "BT-69"),
    (["cac:Country", "cac:Address", "cac:DeliveryLocation", "cac:Delivery", "ubl:Invoice"],
     "/ubl:Invoice/cac:Delivery/cac:DeliveryLocation/cac:Address/cac:Country/cbc:IdentificationCode", None,
     "de l'adresse de livraison", "Code de pays de l'adresse de livraison", "BT-80"),
    # Vendeur d'un document placé dans la facture : désigné, situé, sans terme métier.
    (["cac:Country", "cac:PostalAddress", "cac:Party", "cac:AccountingSupplierParty", "ubl:Invoice", "ExtensionContent",
      "UBLExtension", "UBLExtensions", "ubl:Invoice"],
     NESTED + "/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode", "nested",
     "de l'adresse du vendeur" + L5_NESTED_NOTE, "Code de pays de l'adresse du vendeur", ""),
    # Partie placée seule dans une extension : désignée, sans terme métier.
    (["cac:Country", "cac:PostalAddress", "cac:Party", "cac:AccountingSupplierParty", "ExtensionContent", "UBLExtension",
      "UBLExtensions", "ubl:Invoice"],
     "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cac:AccountingSupplierParty/cac:Party/cac:PostalAddress"
     "/cac:Country/cbc:IdentificationCode", None, "de l'adresse du vendeur", "Code de pays de l'adresse du vendeur", ""),
    # Adresse ou élément que le projet ne nomme pas : nom de la balise, entre guillemets.
    (["cac:Country", "cac:PayeeFinancialAccount", "cac:PaymentMeans", "ubl:Invoice"],
     "/ubl:Invoice/cac:PaymentMeans/cac:PayeeFinancialAccount/cac:Country/cbc:IdentificationCode", None,
     "placé dans « PayeeFinancialAccount »", "Code de pays", ""),
    (["cac:Country"], "/cac:Country/cbc:IdentificationCode", None, "du document", "Code de pays", ""),
])
def test_br_cl_14_names_the_address_that_carries_the_country(ancestors, path, model, holder, field_name, bt):
    error = _l5_one(CL14, _l5_code("XX", "cbc:IdentificationCode", ancestors, path), _l5_nested() if model else None)
    assert error.message == "Le code de pays « XX » " + holder + L5_NOT_LISTED[CL14]
    assert (error.field_name, error.bt, error.recommendation, error.xml_tag) == (field_name, bt, L5_ADVICE[CL14], path)


@pytest.mark.parametrize("ancestors, path, model, means, bt", [
    (["cac:PaymentMeans", "ubl:Invoice"], "/ubl:Invoice/cac:PaymentMeans/cbc:PaymentMeansCode", None,
     "moyen de paiement", "BT-81"),
    (["cac:PaymentMeans", "ubl:Invoice"], "/ubl:Invoice/cac:PaymentMeans[3]/cbc:PaymentMeansCode", None,
     "moyen de paiement n° 3", "BT-81"),
    (["cac:PaymentMeans", "ubl:Invoice", "ExtensionContent"], NESTED + "/cac:PaymentMeans[2]/cbc:PaymentMeansCode", "nested",
     "moyen de paiement n° 2 d'un document placé à l'intérieur de la facture", ""),
    (["cac:PaymentMeans", "cac:AllowanceCharge", "ubl:Invoice"],
     "/ubl:Invoice/cac:AllowanceCharge/cac:PaymentMeans/cbc:PaymentMeansCode", None,
     "moyen de paiement d'une remise ou d'une charge", ""),
    (["cac:PaymentMeans", "cac:StatementLine"], "/ubl:Invoice/cac:StatementLine/cac:PaymentMeans/cbc:PaymentMeansCode", None,
     "moyen de paiement placé dans « StatementLine »", ""),
    (["cac:PaymentMeans"], "/cac:PaymentMeans/cbc:PaymentMeansCode", None, "moyen de paiement", ""),
])
def test_br_cl_16_names_the_payment_means(ancestors, path, model, means, bt):
    error = _l5_one(CL16, _l5_code("99", "cbc:PaymentMeansCode", ancestors, path), _l5_nested() if model else None)
    assert error.message == "Le code « 99 » du " + means + L5_NOT_LISTED[CL16]
    assert (error.field_name, error.bt, error.recommendation) == ("Code de moyen de paiement", bt, L5_ADVICE[CL16])
    written = _l5_one(CL16, _l5_code("zzz", "cbc:PaymentMeansCode", ancestors, path), _l5_nested() if model else None)
    assert written.message == ("Le code « zzz » du " + means + " n'est pas écrit comme dans la liste UNCL 4461 des codes de "
                               "moyen de paiement : " + CASE + ".")
    assert written.recommendation == ADVICE_WRITE_CODE.format(code="ZZZ")


def test_br_cl_17_18_and_22_name_the_holder_of_the_vat_category(tmp_path):
    # Ventilation connue des règles EN 16931 : même désignation (« ventilation de TVA n° 1 »).
    error = _l5_one(CL17, _l5_code("X", "cbc:ID", ["cac:TaxCategory", "cac:TaxSubtotal", "cac:TaxTotal", "ubl:Invoice"],
                                   L5_BREAKDOWN + "/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » de la ventilation de TVA n° 1" + L5_NOT_LISTED[CL17]
    assert (error.bt, error.field_name) == ("BT-118", "Code de catégorie de TVA de la ventilation")
    # Ventilation que le modèle ne situe pas : désignée sans rang.
    error = _l5_one(CL17, _l5_code("X", "cbc:ID", ["cac:TaxCategory", "cac:TaxSubtotal", "cac:TaxTotal"],
                                   "/ubl:Invoice/cac:Autre/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » d'une ventilation de TVA" + L5_NOT_LISTED[CL17]
    # Charge de niveau document : désignation du lot 2, terme métier de la charge.
    model = parse_ubl_invoice(str(FIX / "pep_r16_cl003_code_valide.xml"))
    (occurrence,) = [o for o in model.tax_category_id_occurrences if o.ancestors[1] == "cac:AllowanceCharge"]
    occurrence.value = "X"
    (error,) = CHECKS[CL17](model)
    assert error.message == ("Le code de catégorie de TVA « X » de la charge appliquée à l'ensemble de la facture "
                             "(15.00 EUR)" + L5_NOT_LISTED[CL17])
    assert (error.bt, error.field_name) == ("BT-102", "Code de catégorie de TVA de la charge")
    # Remise ou charge que le lot 2 ne désigne pas (remise d'un prix) : située par sa ligne, sans terme métier.
    price = ["cac:TaxCategory", "cac:AllowanceCharge", "cac:Price", "cac:InvoiceLine", "ubl:Invoice"]
    error = _l5_one(CL17, _l5_code("X", "cbc:ID", price, LINE_1 + "/cac:Price/cac:AllowanceCharge/cac:TaxCategory/cbc:ID"))
    assert error.message == ("Le code de catégorie de TVA « X » d'une remise ou d'une charge de la ligne de facture n° 1"
                             + L5_NOT_LISTED[CL17])
    assert (error.bt, error.field_name) == ("", "Code de catégorie de TVA")
    error = _l5_one(CL17, _l5_code("X", "cbc:ID", ["cac:TaxCategory", "cac:AllowanceCharge", "cac:DeliveryTerms"],
                                   "/ubl:Invoice/cac:DeliveryTerms/cac:AllowanceCharge/cac:TaxCategory/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » d'une remise ou d'une charge" + L5_NOT_LISTED[CL17]
    # Autre porteur : nom de la balise, entre guillemets.
    error = _l5_one(CL17, _l5_code("X", "cbc:ID", ["cac:TaxCategory", "cac:Duty"], "/ubl:Invoice/cac:Duty/cac:TaxCategory/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » placé dans « Duty »" + L5_NOT_LISTED[CL17]
    # BR-CL-18 : article d'une ligne connue ; article que le modèle ne rattache à aucune ligne ; autre porteur.
    item = ["cac:ClassifiedTaxCategory", "cac:Item", "cac:InvoiceLine", "ubl:Invoice"]
    error = _l5_one(CL18, _l5_code("s", "cbc:ID", item, LINE_1 + "/cac:Item/cac:ClassifiedTaxCategory/cbc:ID"))
    assert error.message == ("Le code de catégorie de TVA « s » de l'article de la ligne de facture n° 1 n'est pas écrit "
                             "comme dans la liste UNCL 5305 des codes de catégorie de TVA : " + CASE + ".")
    assert (error.bt, error.recommendation) == ("BT-151", ADVICE_WRITE_CODE.format(code="S"))
    sub = ["cac:ClassifiedTaxCategory", "cac:Item", "cac:SubInvoiceLine", "cac:InvoiceLine", "ubl:Invoice"]
    error = _l5_one(CL18, _l5_code("X", "cbc:ID", sub, LINE_1 + "/cac:SubInvoiceLine/cac:Item/cac:ClassifiedTaxCategory/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » d'un article" + L5_NOT_LISTED[CL18] and error.bt == ""
    error = _l5_one(CL18, _l5_code("X", "cbc:ID", ["cac:ClassifiedTaxCategory", "cac:LineItem"],
                                   "/ubl:Invoice/cac:LineItem/cac:ClassifiedTaxCategory/cbc:ID"))
    assert error.message == "Le code de catégorie de TVA « X » placé dans « LineItem »" + L5_NOT_LISTED[CL18]
    assert error.recommendation == L5_ADVICE[CL18] == L5_ADVICE[CL17]
    # BR-CL-22 : code placé hors d'une catégorie de TVA ; code sans aucun porteur.
    error = _l5_one(CL22, _l5_code("ZZ", "cbc:TaxExemptionReasonCode", ["ExtensionContent", "UBLExtension"],
                                   "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cbc:TaxExemptionReasonCode"))
    assert error.message == "Le code de motif d'exonération de TVA « ZZ » placé dans « ExtensionContent »" + L5_NOT_LISTED[CL22]
    assert (error.bt, error.recommendation) == ("", L5_ADVICE[CL22])
    error = _l5_one(CL22, _l5_code("ZZ", "cbc:TaxExemptionReasonCode", [], "/cbc:TaxExemptionReasonCode"))
    assert error.message == "Le code de motif d'exonération de TVA « ZZ » du document" + L5_NOT_LISTED[CL22]


@pytest.mark.parametrize("element, ancestors, path, holder, field_name, bt", [
    ("cbc:InvoicedQuantity", ["cac:InvoiceLine", "ubl:Invoice"], LINE_1 + "/cbc:InvoicedQuantity",
     "de la quantité facturée de la ligne de facture n° 1", "Unité de mesure de la quantité facturée", "BT-130"),
    ("cbc:BaseQuantity", ["cac:Price", "cac:InvoiceLine", "ubl:Invoice"], LINE_1 + "/cac:Price/cbc:BaseQuantity",
     "de la quantité de base du prix unitaire de la ligne de facture n° 1",
     "Unité de mesure de la quantité de base du prix unitaire", "BT-150"),
    # Quantité d'un élément que le projet ne désigne pas comme une ligne : nom de la balise, entre guillemets.
    ("cbc:InvoicedQuantity", ["cac:SubInvoiceLine", "cac:InvoiceLine", "ubl:Invoice"],
     LINE_1 + "/cac:SubInvoiceLine/cbc:InvoicedQuantity", "de la quantité facturée placée dans « SubInvoiceLine »",
     "Unité de mesure de la quantité facturée", ""),
    ("cbc:BaseQuantity", ["cac:Price", "cac:SubInvoiceLine", "cac:InvoiceLine", "ubl:Invoice"],
     LINE_1 + "/cac:SubInvoiceLine/cac:Price/cbc:BaseQuantity",
     "de la quantité de base du prix unitaire placée dans « SubInvoiceLine »",
     "Unité de mesure de la quantité de base du prix unitaire", ""),
    ("cbc:BaseQuantity", ["cac:Item", "cac:InvoiceLine", "ubl:Invoice"], LINE_1 + "/cac:Item/cbc:BaseQuantity",
     "de la quantité de base du prix unitaire placée dans « Item »",
     "Unité de mesure de la quantité de base du prix unitaire", ""),
    ("cbc:CreditedQuantity", [], "/cbc:CreditedQuantity", "de la quantité créditée",
     "Unité de mesure de la quantité créditée", ""),
])
def test_br_cl_23_names_the_quantity_that_carries_the_unit(element, ancestors, path, holder, field_name, bt):
    error = _l5_one(CL23, _l5_code("ZZZZ", element, ancestors, path))
    assert error.message == "L'unité de mesure « ZZZZ » " + holder + L5_NOT_LISTED[CL23]
    assert (error.field_name, error.bt, error.recommendation, error.xml_tag) == (
        field_name, bt, L5_ADVICE[CL23], path + "/@unitCode")
    written = _l5_one(CL23, _l5_code("c62", element, ancestors, path))
    assert written.message == ("L'unité de mesure « c62 » " + holder + " n'est pas écrite comme dans la liste UN/ECE des "
                               "codes d'unité de mesure : " + CASE + ".")
    assert written.recommendation == ADVICE_WRITE_CODE.format(code="C62")


def test_r008_names_the_empty_code_elements_of_lots_4_and_5_and_keeps_every_earlier_text(tmp_path):
    """Incohérence relevée au lot 4 : R008 désignait un code de motif vide par le nom de ses balises, que le critère de
    lisibilité des fixtures refuse. Les éléments de code que le projet sait nommer sans ambiguïté ont désormais leur
    libellé métier ; la décision de R008 ne change pas, ni aucun texte figé pour une fixture antérieure."""
    report = _run("pep_r16_lot5_code_de_motif_vide.xml", tmp_path / "motif").report
    assert [(e["regle"], e["message"], e["balise_xml"], e["champ_bt"]) for e in report["erreurs"]] == [
        (R008, "Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de la facture est présent mais vide.",
         "/ubl:Invoice/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode", "BT-98/BT-105"),
        (CL002, "Le code de motif sans valeur de la remise appliquée à l'ensemble de la facture (20.00 EUR) ne figure pas "
                "dans la liste des codes de motif de remise admis (UNCL 5189).",
         "/ubl:Invoice/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode", "BT-98")]
    assert [e["recommandation"] for e in report["erreurs"]] == [L3_ADVICE_EMPTY, L4_ADVICE_ALLOWANCE]
    # Le code de description d'une période de facturation garde le texte figé au lot 4.
    report = _run("pep_r16_cl006_code_vide.xml", tmp_path / "periode").report
    assert report["erreurs"][0]["message"] == (
        "L'élément « DescriptionCode », placé dans « InvoicePeriod », est présent mais vide.")
    # Ce que le projet ne sait pas nommer sans ambiguïté à cette profondeur reste désigné par ses balises.
    model = _reference()
    model.empty_elements = [
        _l3_empty("cbc:AllowanceChargeReasonCode", "cac:AllowanceCharge", "cac:Price",
                  path=LINE_1 + "/cac:Price/cac:AllowanceCharge/cbc:AllowanceChargeReasonCode"),
        _l3_empty("cbc:IdentificationCode", "cac:Country", "cac:PostalAddress", path=L5_SUPPLIER),
        _l3_empty("cbc:ID", "cac:TaxCategory", "cac:AllowanceCharge",
                  path="/ubl:Invoice/cac:AllowanceCharge/cac:TaxCategory/cbc:ID"),
    ]
    assert [error.message for error in CHECKS[R008](model)] == [
        "L'élément « AllowanceChargeReasonCode », placé dans « AllowanceCharge » (ligne de facture n° 1), est présent mais "
        "vide.",
        "L'élément « IdentificationCode », placé dans « Country », est présent mais vide.",
        "L'élément « ID », placé dans « TaxCategory », est présent mais vide."]


def test_br_cl_23_publishes_a_business_term_for_a_quantity_of_an_invoice_line_only():
    """Les termes métier de la quantité facturée (BT-130) et de la quantité de base du prix (BT-150) sont ceux d'une
    ligne de facture : pour une quantité portée par une ligne d'avoir placée dans la facture — désignée, elle aussi,
    par sa ligne —, aucun terme métier n'est publié."""
    model = parse_ubl_invoice(str(FIX / "pep_r16_brcl23_ligne_d_avoir_dans_extension.xml"))
    line = "/ubl:Invoice/UBLExtensions/UBLExtension/ExtensionContent/cac:CreditNoteLine"
    credit_line = ["cac:CreditNoteLine", "ExtensionContent", "UBLExtension", "UBLExtensions", "ubl:Invoice"]
    label = "de la ligne d'avoir placée à l'intérieur de la facture (identifiant « C1 »)"
    for element, ancestors, path, noun in (
            ("cbc:InvoicedQuantity", credit_line, line + "/cbc:InvoicedQuantity", "quantité facturée"),
            ("cbc:BaseQuantity", ["cac:Price"] + credit_line, line + "/cac:Price/cbc:BaseQuantity",
             "quantité de base du prix unitaire"),
            ("cbc:CreditedQuantity", credit_line, line + "/cbc:CreditedQuantity", "quantité créditée")):
        error = _l5_one(CL23, _l5_code("ZZZZ", element, ancestors, path), model)
        assert error.message == "L'unité de mesure « ZZZZ » de la " + noun + " " + label + L5_NOT_LISTED[CL23]
        assert (error.bt, error.field_name) == ("", "Unité de mesure de la " + noun)
    # Même quantité, dans une ligne de facture : le terme métier est publié.
    error = _l5_one(CL23, _l5_code("ZZZZ", "cbc:InvoicedQuantity", ["cac:InvoiceLine", "ubl:Invoice"],
                                   LINE_1 + "/cbc:InvoicedQuantity"), model)
    assert (error.bt, error.message) == (
        "BT-130", "L'unité de mesure « ZZZZ » de la quantité facturée de la ligne de facture n° 1" + L5_NOT_LISTED[CL23])
