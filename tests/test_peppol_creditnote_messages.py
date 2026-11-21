# -*- coding: utf-8 -*-
"""R20, lots 1 et 2 — messages et recommandations des règles Peppol de l'avoir (profil PEPPOL_BIS_UBL_CREDITNOTE).

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le rapport pour les dix règles du lot 1 et les
sept règles du lot 2 (ruleset PEPPOL_BIS_CREDITNOTE). Même critère anti-artefacts que pour l'avoir EN 16931 et la facture Peppol :
français courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin XML, aucun marqueur de
gabarit ; les identifiants restent publiés dans leurs champs techniques.

Registre : messages/message_templates.py, PEPPOL_CREDITNOTE_REGISTRY. Les gabarits Peppol de la facture dont le
texte convient à un avoir sont repris tels quels (mêmes objets) ; deux formulations sont propres à l'avoir :
R010 (« documents électroniques » au lieu de « factures électroniques ») et R051 lorsque la devise de l'avoir
n'est pas indiquée (« dans laquelle l'avoir est établi »). Lot 2 : les gabarits de R040, R041, R042, R043, R120 (ses
deux formulations) et R121 sont repris tels quels ; R130 a deux formulations propres à l'avoir (« quantité créditée »
au lieu de « quantité facturée »). Aucun texte ne parle de « facture » ni de quantité « facturée ». Lot 3 : les
gabarits de F001 (deux formulations), R008, R002, R101 (« écriture »), CL002, CL003, CL001 (deux formulations chacune)
et CL006 (« écriture ») sont repris tels quels ; quatre formulations sont propres à l'avoir : R100 et R101 (« l'objet
de la ligne » au lieu de « l'objet facturé »), R080 (règle propre à l'avoir) et CL006 (code 3 : date d'émission « du
document » au lieu « de la facture »).

La table RULE_MESSAGES a été écrite à la main d'après les gabarits et le contenu des fixtures, puis confrontée au
vrai pipeline ; elle n'est jamais régénérée pour faire passer un test. Chaque gabarit du registre y figure au moins
une fois.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import messages.message_templates as mt
from pipeline.validator import validate_document
from rules.profiles import peppol_bis_creditnote as peppol_cn
from tests.test_creditnote_messages import assert_reads_like_plain_french

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_peppol"
PEP_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
CN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"

R007, R004, R003 = "PEPPOL-EN16931-R007", "PEPPOL-EN16931-R004", "PEPPOL-EN16931-R003"
R010, R020, R051 = "PEPPOL-EN16931-R010", "PEPPOL-EN16931-R020", "PEPPOL-EN16931-R051"
R053, R054, R055, R005 = "PEPPOL-EN16931-R053", "PEPPOL-EN16931-R054", "PEPPOL-EN16931-R055", "PEPPOL-EN16931-R005"
R040, R041, R042, R043 = "PEPPOL-EN16931-R040", "PEPPOL-EN16931-R041", "PEPPOL-EN16931-R042", "PEPPOL-EN16931-R043"
R120, R121, R130 = "PEPPOL-EN16931-R120", "PEPPOL-EN16931-R121", "PEPPOL-EN16931-R130"
F001, R008, R002 = "PEPPOL-EN16931-F001", "PEPPOL-EN16931-R008", "PEPPOL-EN16931-R002"
R100, R101, R080 = "PEPPOL-EN16931-R100", "PEPPOL-EN16931-R101", "PEPPOL-EN16931-R080"
CL001, CL002, CL003, CL006 = ("PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL003",
                              "PEPPOL-EN16931-CL006")
# R20, lot 2 — attendu actualisé (avant : les dix règles du lot 1) : lot 1 puis lot 2.
# R20, lot 3 — attendu actualisé (avant : lots 1 et 2) : dix règles à la suite.
LOT_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005, R040, R041, R042, R043, R120, R121, R130,
                F001, R008, R002, R100, R101, R080, CL002, CL003, CL006, CL001)
# R004 n'émet jamais de violation (elle peut seulement être non évaluable) : ni message ni gabarit.
RULES_WITH_MESSAGES = tuple(rule for rule in LOT_RULE_IDS if rule != R004)

RELAUNCH = "puis relancez la validation."
P01 = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"

# Recommandations exactes (écrites une fois ; les messages sont en toutes lettres dans la table).
ADVICE_PROCESS = ("Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
                  "facturation Peppol courante : « urn:fdc:peppol.eu:2017:poacc:billing:01:1.0 »), " + RELAUNCH)
ADVICE_REFERENCE = ("Indiquez la référence communiquée par l'acheteur ou, à défaut, la référence de son bon de "
                    "commande, " + RELAUNCH)
ADVICE_BUYER_ADDRESS = ("Indiquez l'adresse électronique de l'acheteur, c'est-à-dire l'identifiant sous lequel il "
                        "reçoit ses documents électroniques, " + RELAUNCH)
ADVICE_SELLER_ADDRESS = ("Indiquez l'adresse électronique du vendeur, c'est-à-dire l'identifiant sous lequel il "
                         "échange ses documents électroniques, " + RELAUNCH)
ADVICE_CURRENCY = ("Exprimez ce montant dans la devise de l'avoir, ou corrigez le code de cette devise s'il est "
                   "erroné, " + RELAUNCH)
ADVICE_DOCUMENT_CURRENCY = "Indiquez le code de la devise dans laquelle l'avoir est établi, " + RELAUNCH
ADVICE_WRITING = "Écrivez les codes de devise sans espace ni retour à la ligne, " + RELAUNCH
ADVICE_ADD_TOTAL = ("Ajoutez le total de TVA de l'avoir avec ses ventilations (base imposable, montant de TVA, "
                    "catégorie et taux), " + RELAUNCH)
ADVICE_ADD_TOTAL_NESTED = ("Ajoutez le total de TVA de ce document avec ses ventilations (base imposable, montant "
                           "de TVA, catégorie et taux), " + RELAUNCH)
ADVICE_GROUP = "Regroupez toutes les ventilations de TVA dans un seul total de TVA, " + RELAUNCH
ADVICE_ADD_ACCOUNTING_TOTAL = (
    "Ajoutez un total de TVA sans ventilation, exprimé dans la devise de comptabilisation, ou retirez cette devise "
    "si la TVA n'est pas comptabilisée dans une autre devise, " + RELAUNCH)
ADVICE_KEEP_ONE = ("Conservez un seul total de TVA sans ventilation, celui qui est exprimé dans la devise de "
                   "comptabilisation, " + RELAUNCH)
ADVICE_NO_ACCOUNTING_CURRENCY = (
    "Si la TVA est comptabilisée dans une autre devise, indiquez cette devise ; sinon, retirez tout total de TVA "
    "sans ventilation ou complétez-le avec ses ventilations. Relancez ensuite la validation.")
ADVICE_SIGN = ("Vérifiez le signe de ces deux montants, puis corrigez celui qui est erroné. Relancez ensuite la "
               "validation.")
ADVICE_SIGN_OPERAND = (
    "Vérifiez la devise indiquée pour chaque total de TVA, ainsi que la devise de l'avoir et la devise de "
    "comptabilisation, puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_SAME_CURRENCY = (
    "Indiquez une devise de comptabilisation différente de la devise de l'avoir ou, si la TVA est comptabilisée "
    "dans cette même devise, retirez la devise de comptabilisation, " + RELAUNCH)
ADVICE_EMPTY_CURRENCIES = (
    "Renseignez le code de la devise de l'avoir, puis indiquez une devise de comptabilisation différente ou "
    "retirez-la si la TVA est comptabilisée dans la devise de l'avoir. Relancez ensuite la validation.")

SIGN_PREFIX = "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : "
# R20, lot 2
ADVICE_ALLOWANCE = ("Vérifiez le montant, le montant de base et le pourcentage de cette remise, puis corrigez la donnée "
                    "erronée. Relancez ensuite la validation.")
ADVICE_ADD_BASE = "Indiquez le montant de base de cette remise, ou retirez son pourcentage, " + RELAUNCH
ADVICE_ADD_PERCENT = "Indiquez le pourcentage de cette remise, ou retirez son montant de base, " + RELAUNCH
ADVICE_ADD_PERCENT_CHARGE = "Indiquez le pourcentage de cette charge, ou retirez son montant de base, " + RELAUNCH
ADVICE_INDICATOR = "Écrivez « true » s'il s'agit d'une charge ou « false » s'il s'agit d'une remise, " + RELAUNCH
ADVICE_NET = ("Vérifiez la quantité, le prix unitaire, les remises et les charges de cette ligne, puis corrigez son "
              "montant net ou la donnée erronée. Relancez ensuite la validation.")
ADVICE_NET_INDICATOR = (
    "Écrivez « true » ou « false » dans l'indicateur de chaque remise ou charge de cette ligne : toute autre valeur "
    "l'exclut de ce calcul. Vérifiez aussi la quantité, le prix unitaire et le montant net de la ligne. Relancez "
    "ensuite la validation.")
ADVICE_BASE_QUANTITY = ("Indiquez la quantité à laquelle se rapporte le prix unitaire de cette ligne, ou retirez la "
                        "quantité de base si le prix vaut pour une seule unité, " + RELAUNCH)
ADVICE_UNIT = ("Exprimez la quantité créditée et la quantité de base du prix unitaire dans la même unité de mesure, "
               + RELAUNCH)
ADVICE_UNIT_WRITING = "Écrivez les codes d'unité de mesure sans espace, " + RELAUNCH
NET = "Le montant net ({}) de la {} ne correspond pas à la quantité ({}) multipliée par le prix unitaire ({}), soit {}."
LINE1 = "ligne d'avoir n° 1"
# R20, lot 3
ADVICE_DATE = ("Écrivez cette date sous la forme AAAA-MM-JJ (année, mois, jour), sans heure ni fuseau horaire, "
               + RELAUNCH)
ADVICE_DATE_SPACES = "Écrivez cette date sans espace ni retour à la ligne, " + RELAUNCH
ADVICE_EMPTY = "Renseignez cet élément ou retirez-le du document, " + RELAUNCH
ADVICE_NOTES = "Regroupez ces notes en une seule, " + RELAUNCH
ADVICE_LINE_REFERENCES = ("Conservez une seule référence de document sur cette ligne, celle qui identifie l'objet de "
                          "la ligne, " + RELAUNCH)
ADVICE_LINE_REFERENCE_CODE = ("Indiquez le code 130 pour la référence qui identifie l'objet de la ligne, et retirez "
                              "de la ligne toute autre référence de document, " + RELAUNCH)
ADVICE_LINE_REFERENCE_WRITING = "Écrivez ce code sans espace ni retour à la ligne, " + RELAUNCH
ADVICE_PROJECT = "Conservez une seule référence de projet pour l'avoir, " + RELAUNCH
ADVICE_PROJECT_NESTED = "Conservez une seule référence de projet pour ce document, " + RELAUNCH
ADVICE_ALLOWANCE_CODE = ("Indiquez un code de la liste UNCL 5189 des motifs de remise ou, si aucun ne convient, retirez "
                         "ce code et indiquez le motif de cette remise en toutes lettres, " + RELAUNCH)
ADVICE_CHARGE_CODE = ("Indiquez un code de la liste UNCL 7161 des motifs de charge ou, si aucun ne convient, retirez ce "
                      "code et indiquez le motif de cette charge en toutes lettres, " + RELAUNCH)
ADVICE_TAX_POINT_CODE = (
    "Indiquez l'un des trois codes admis : 3 (date d'émission du document), 35 (date de livraison effective) ou 432 "
    "(date de paiement), ou retirez ce code s'il n'a pas lieu d'être, " + RELAUNCH)
ADVICE_MIME = ("Indiquez l'un des six types de fichier admis (PDF, PNG, JPEG, CSV, classeur .xlsx ou .ods), en joignant "
               "le document dans ce format, ou retirez la pièce jointe, " + RELAUNCH)
NOT_A_DATE = "{} n'est pas au format AAAA-MM-JJ (valeur lue : « {} »)."
EMPTY = "{} est présent mais vide."
EMPTY_F = "{} est présente mais vide."
NOTES = ("{} comporte 2 notes, alors qu'une seule est admise, sauf lorsque le vendeur et l'acheteur sont tous deux "
         "établis en Allemagne (pays du vendeur : {}, pays de l'acheteur : FR).")
OBJECT_130 = ", alors que seul le code 130, qui identifie l'objet de la ligne, est admis sur une ligne."
NESTED = "(dans un document placé à l'intérieur de l'avoir)"
ALLOWANCE_CODE = ("Le code de motif {} de la {} ne figure pas dans la liste des codes de motif de remise admis "
                  "(UNCL 5189).")
TAX_POINT_CODE = ("Le code « {} » indiqué dans la période de facturation{} ne figure pas dans la liste des codes admis "
                  "pour la date d'exigibilité de la TVA (UNCL 2005).")
MIME = ("Le type de fichier « {} » de la pièce jointe {} ne figure pas dans la liste des types de fichier (types MIME) "
        "admis pour une pièce jointe.")
WHOLE_ALLOWANCE = "remise appliquée à l'ensemble de l'avoir (20.00 EUR)"
WHOLE_CHARGE = "charge appliquée à l'ensemble de l'avoir (10.00 EUR)"

# (fixture, règle, gabarit, message, recommandation) — une ligne par formulation rencontrée.
RULE_MESSAGES = [
    ("cnp_r20_r007_texte_apres_commentaire.xml", R007, "peppol.PEPPOL-EN16931-R007",
     "L'identifiant du processus de facturation (« urn:fdc:peppol.eu:2017:poacc:billing:01:1.0x ») n'est pas l'un des "
     "identifiants de processus admis par Peppol.", ADVICE_PROCESS),
    ("cnp_r20_r003_reference_absente.xml", R003, "peppol.PEPPOL-EN16931-R003",
     "L'avoir n'indique ni la référence de l'acheteur ni la référence du bon de commande.", ADVICE_REFERENCE),
    ("cnp_r20_r003_document_dans_extension.xml", R003, "peppol.PEPPOL-EN16931-R003",
     "Un document placé à l'intérieur de l'avoir n'indique ni la référence de l'acheteur ni la référence du bon de "
     "commande.", ADVICE_REFERENCE),
    ("cnp_r20_r003_document_dans_extension.xml", R053, "peppol.PEPPOL-EN16931-R053.aucun",
     "Un document placé à l'intérieur de l'avoir ne contient aucun total de TVA détaillé par ventilations, alors "
     "qu'il en faut exactement un.", ADVICE_ADD_TOTAL_NESTED),
    ("cnp_r20_r003_facture_dans_extension.xml", R003, "peppol.PEPPOL-EN16931-R003",
     "Un document placé à l'intérieur de l'avoir n'indique ni la référence de l'acheteur ni la référence du bon de "
     "commande.", ADVICE_REFERENCE),
    ("cnp_r20_r010_acheteur_sans_adresse.xml", R010, "peppol.PEPPOL-EN16931-R010.avoir",
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("cnp_r20_r010_partie_dans_extension.xml", R010, "peppol.PEPPOL-EN16931-R010.avoir",
     "L'adresse électronique de l'acheteur n'est pas indiquée.", ADVICE_BUYER_ADDRESS),
    ("cnp_r20_r020_vendeur_sans_adresse.xml", R020, "peppol.PEPPOL-EN16931-R020",
     "L'adresse électronique du vendeur n'est pas indiquée.", ADVICE_SELLER_ADDRESS),
    ("cnp_r20_r051_devise_total_differente.xml", R051, "peppol.PEPPOL-EN16931-R051",
     "Le montant à payer (240.00) est exprimé en USD, alors que la devise de l'avoir est EUR.", ADVICE_CURRENCY),
    ("cnp_r20_r051_devise_imbriquee_differente.xml", R051, "peppol.PEPPOL-EN16931-R051",
     "Le prix unitaire de la ligne d'avoir n° 1 (100.00) est exprimé en USD, alors que la devise de l'avoir est EUR.",
     ADVICE_CURRENCY),
    ("cnp_r20_r051_base_imposable_devise_differente.xml", R051, "peppol.PEPPOL-EN16931-R051",
     "La base imposable d'une ventilation de TVA (200.00) est exprimée en USD, alors que la devise de l'avoir est EUR.",
     ADVICE_CURRENCY),
    ("cnp_r20_r051_remise_de_prix_devise_differente.xml", R051, "peppol.PEPPOL-EN16931-R051",
     "Le montant de la remise ou de la charge de la ligne d'avoir n° 1 (5.00) est exprimé en USD, alors que la "
     "devise de l'avoir est EUR.", ADVICE_CURRENCY),
    ("cnp_r20_r051_devise_montant_vide.xml", R051, "peppol.PEPPOL-EN16931-R051",
     "Le montant à payer (240.00) indique une devise sans valeur, alors que la devise de l'avoir est EUR.",
     ADVICE_CURRENCY),
    ("cnp_r20_r051_code_devise_espace.xml", R051, "peppol.PEPPOL-EN16931-R051.ecriture",
     "Le montant à payer (240.00) est exprimé en EUR, mais ce code de devise et celui de l'avoir ne sont pas écrits "
     "exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.", ADVICE_WRITING),
    ("cnp_r20_r051_devise_document_absente.xml", R051, "peppol.PEPPOL-EN16931-R051.devise_absente_avoir",
     "Le montant total de TVA (40.00) est exprimé en EUR, mais la devise de l'avoir n'est pas indiquée : les deux "
     "devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("cnp_r20_r051_devise_document_absente.xml", R051, "peppol.PEPPOL-EN16931-R051.devise_absente_avoir",
     "Le prix unitaire de la ligne d'avoir n° 1 (100.00) est exprimé en EUR, mais la devise de l'avoir n'est pas "
     "indiquée : les deux devises ne peuvent pas être comparées.", ADVICE_DOCUMENT_CURRENCY),
    ("cnp_r20_r053_aucun_total_ventile.xml", R053, "peppol.PEPPOL-EN16931-R053.aucun",
     "L'avoir ne contient aucun total de TVA détaillé par ventilations, alors qu'il en faut exactement un.",
     ADVICE_ADD_TOTAL),
    ("cnp_r20_r053_deux_totaux_ventiles.xml", R053, "peppol.PEPPOL-EN16931-R053.plusieurs",
     "L'avoir contient 2 totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul.", ADVICE_GROUP),
    ("cnp_r20_r054_devise_sans_second_total.xml", R054, "peppol.PEPPOL-EN16931-R054.absent",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais le total de TVA exprimé dans cette devise, qui "
     "se présente sans ventilation, est absent de l'avoir.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("cnp_r20_r054_deux_totaux_sans_ventilation.xml", R054, "peppol.PEPPOL-EN16931-R054.plusieurs",
     "Une devise de comptabilisation de la TVA est indiquée (USD), mais l'avoir contient 2 totaux de TVA sans "
     "ventilation, alors qu'il n'en faut qu'un seul.", ADVICE_KEEP_ONE),
    ("cnp_r20_r054_second_total_sans_devise.xml", R054, "peppol.PEPPOL-EN16931-R054.sans_devise",
     "L'avoir contient un total de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA n'est "
     "indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    ("cnp_r20_r054_deux_totaux_sans_devise.xml", R054, "peppol.PEPPOL-EN16931-R054.sans_devise",
     "L'avoir contient 2 totaux de TVA sans ventilation, alors qu'aucune devise de comptabilisation de la TVA n'est "
     "indiquée.", ADVICE_NO_ACCOUNTING_CURRENCY),
    ("cnp_r20_r005_devise_identique.xml", R054, "peppol.PEPPOL-EN16931-R054.absent",
     "Une devise de comptabilisation de la TVA est indiquée (EUR), mais le total de TVA exprimé dans cette devise, qui "
     "se présente sans ventilation, est absent de l'avoir.", ADVICE_ADD_ACCOUNTING_TOTAL),
    # Devise de comptabilisation présente et vide : elle n'est pas citée.
    ("cnp_r20_r005_devises_vides.xml", R054, "peppol.PEPPOL-EN16931-R054.absent",
     "Une devise de comptabilisation de la TVA est indiquée, mais le total de TVA exprimé dans cette devise, qui se "
     "présente sans ventilation, est absent de l'avoir.", ADVICE_ADD_ACCOUNTING_TOTAL),
    ("cnp_r20_r055_signes_opposes.xml", R055, "peppol.PEPPOL-EN16931-R055.signe",
     "Le montant total de TVA (40.00 EUR) et le montant total de TVA dans la devise de comptabilisation (-38.50 USD) "
     "sont de signes opposés.", ADVICE_SIGN),
    ("cnp_r20_r055_total_dans_autre_devise.xml", R055, "peppol.PEPPOL-EN16931-R055.operande",
     SIGN_PREFIX + "aucun montant total de TVA n'est exprimé dans la devise de comptabilisation (USD).",
     ADVICE_SIGN_OPERAND),
    ("cnp_r20_r054_devise_sans_second_total.xml", R055, "peppol.PEPPOL-EN16931-R055.operande",
     SIGN_PREFIX + "aucun montant total de TVA n'est exprimé dans la devise de comptabilisation (USD).",
     ADVICE_SIGN_OPERAND),
    ("cnp_r20_r005_devises_vides.xml", R055, "peppol.PEPPOL-EN16931-R055.operande",
     SIGN_PREFIX + "aucun montant total de TVA n'est exprimé dans la devise de l'avoir, déclarée sans valeur, ni dans "
     "la devise de comptabilisation, déclarée sans valeur.", ADVICE_SIGN_OPERAND),
    ("cnp_r20_r005_devise_identique.xml", R005, "peppol.PEPPOL-EN16931-R005",
     "La devise de comptabilisation de la TVA (EUR) est identique à la devise de l'avoir.", ADVICE_SAME_CURRENCY),
    ("cnp_r20_r005_devise_espaces.xml", R005, "peppol.PEPPOL-EN16931-R005",
     "La devise de comptabilisation de la TVA (EUR) est identique à la devise de l'avoir.", ADVICE_SAME_CURRENCY),
    ("cnp_r20_r005_devises_vides.xml", R005, "peppol.PEPPOL-EN16931-R005.vide",
     "La devise de comptabilisation de la TVA est déclarée sans valeur, et la devise de l'avoir n'est pas renseignée "
     "non plus : elles ne sont pas différentes l'une de l'autre.", ADVICE_EMPTY_CURRENCIES),
    # ---- R20, lot 2 — remises et charges
    ("cnp_r20_r040_document_montant_errone.xml", R040, "peppol.PEPPOL-EN16931-R040",
     "Le montant de la remise appliquée à l'ensemble de l'avoir (20.00 EUR) ne correspond pas à 5 % de son montant de "
     "base (200.00 EUR), soit 10.00 EUR.", ADVICE_ALLOWANCE),
    ("cnp_r20_r040_ligne_hors_marge.xml", R040, "peppol.PEPPOL-EN16931-R040",
     "Le montant de la remise de 20.03 EUR appliquée à la ligne d'avoir n° 1 ne correspond pas à 10 % de son montant "
     "de base (200.00 EUR), soit 20.00 EUR.", ADVICE_ALLOWANCE),
    ("cnp_r20_r040_signe_inverse.xml", R040, "peppol.PEPPOL-EN16931-R040",
     "Le montant de la remise de -20.00 EUR appliquée à la ligne d'avoir n° 1 ne correspond pas à 10 % de son montant "
     "de base (200.00 EUR), soit 20.00 EUR.", ADVICE_ALLOWANCE),
    ("cnp_r20_r041_pourcentage_sans_base.xml", R041, "peppol.PEPPOL-EN16931-R041",
     "La remise de 20.00 EUR appliquée à la ligne d'avoir n° 1 indique un pourcentage (10 %) sans le montant de base "
     "auquel il s'applique.", ADVICE_ADD_BASE),
    ("cnp_r20_r041_capte_avant_r043.xml", R041, "peppol.PEPPOL-EN16931-R041",
     "La remise de 20.00 EUR appliquée à la ligne d'avoir n° 1 indique un pourcentage (10 %) sans le montant de base "
     "auquel il s'applique.", ADVICE_ADD_BASE),
    ("cnp_r20_r041_document_dans_extension.xml", R041, "peppol.PEPPOL-EN16931-R041",
     "La remise appliquée à l'ensemble d'un document placé à l'intérieur de l'avoir (0.00 EUR) indique un pourcentage "
     "(10 %) sans le montant de base auquel il s'applique.", ADVICE_ADD_BASE),
    ("cnp_r20_r042_base_sans_pourcentage.xml", R042, "peppol.PEPPOL-EN16931-R042",
     "La remise de 20.00 EUR appliquée à la ligne d'avoir n° 1 indique un montant de base (200.00 EUR) sans le "
     "pourcentage qui s'y applique.", ADVICE_ADD_PERCENT),
    ("cnp_r20_r042_document_charge.xml", R042, "peppol.PEPPOL-EN16931-R042",
     "La charge appliquée à l'ensemble de l'avoir (10.00 EUR) indique un montant de base (200.00 EUR) sans le "
     "pourcentage qui s'y applique.", ADVICE_ADD_PERCENT_CHARGE),
    ("cnp_r20_lot2_multi_erreurs.xml", R042, "peppol.PEPPOL-EN16931-R042",
     "La remise appliquée à l'ensemble de l'avoir (20.00 EUR) indique un montant de base (200.00 EUR) sans le "
     "pourcentage qui s'y applique.", ADVICE_ADD_PERCENT),
    ("cnp_r20_r043_indicateur_zero.xml", R043, "peppol.PEPPOL-EN16931-R043",
     "L'indicateur qui distingue une remise d'une charge est écrit « 0 » pour la remise de 0.00 EUR appliquée à la "
     "ligne d'avoir n° 1, alors que seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    ("cnp_r20_r043_indicateur_un_et_montant_net.xml", R043, "peppol.PEPPOL-EN16931-R043",
     "L'indicateur qui distingue une remise d'une charge est écrit « 1 » pour la charge de 20.00 EUR appliquée à la "
     "ligne d'avoir n° 1, alors que seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    ("cnp_r20_lot2_multi_erreurs.xml", R043, "peppol.PEPPOL-EN16931-R043",
     "L'indicateur qui distingue une remise d'une charge est écrit « 1 » pour la charge de 5.00 EUR appliquée à la "
     "ligne d'avoir n° 1, alors que seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    # ---- R20, lot 2 — lignes
    ("cnp_r20_r120_montant_net_errone.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("210.00 EUR", LINE1, "2", "100.00 EUR", "200.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_ecart_hors_marge.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("200.03 EUR", LINE1, "2", "100.00 EUR", "200.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_quantite_absente.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("200.00 EUR", LINE1, "non indiquée, comptée pour 1", "100.00 EUR", "100.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_prix_absent.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("200.00 EUR", LINE1, "2", "non indiqué, compté pour 0", "0.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_montant_net_absent.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("non indiqué, compté pour 0", LINE1, "2", "100.00 EUR", "200.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_signe_inverse.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("-200.00 EUR", LINE1, "2", "100.00 EUR", "200.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_deuxieme_ligne.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("60.00 EUR", "ligne d'avoir n° 2", "1", "50.00 EUR", "50.00 EUR"), ADVICE_NET),
    ("cnp_r20_r120_ligne_de_facture_dans_extension.xml", R120, "peppol.PEPPOL-EN16931-R120",
     NET.format("20.00 EUR", "ligne d'un document placé à l'intérieur de l'avoir (identifiant « B1 »)",
                "non indiquée, comptée pour 1", "10.00 EUR", "10.00 EUR"), ADVICE_NET),
    ("cnp_r20_r043_indicateur_un_et_montant_net.xml", R120, "peppol.PEPPOL-EN16931-R120.indicateur",
     NET.format("200.00 EUR", LINE1, "2", "110.00 EUR", "220.00 EUR"), ADVICE_NET_INDICATOR),
    ("cnp_r20_lot2_multi_erreurs.xml", R120, "peppol.PEPPOL-EN16931-R120.indicateur",
     NET.format("210.00 EUR", LINE1, "2", "100.00 EUR, la quantité de base, nulle, étant comptée pour 1",
                "200.00 EUR"), ADVICE_NET_INDICATOR),
    ("cnp_r20_r121_quantite_de_base_nulle.xml", R121, "peppol.PEPPOL-EN16931-R121",
     "La quantité de base du prix unitaire (0) de la ligne d'avoir n° 1 est nulle : elle doit être supérieure à zéro.",
     ADVICE_BASE_QUANTITY),
    ("cnp_r20_lot2_multi_erreurs.xml", R121, "peppol.PEPPOL-EN16931-R121",
     "La quantité de base du prix unitaire (0) de la ligne d'avoir n° 1 est nulle : elle doit être supérieure à zéro.",
     ADVICE_BASE_QUANTITY),
    ("cnp_r20_r121_quantite_de_base_negative.xml", R121, "peppol.PEPPOL-EN16931-R121",
     "La quantité de base du prix unitaire (-1) de la ligne d'avoir n° 1 est négative : elle doit être supérieure à "
     "zéro.", ADVICE_BASE_QUANTITY),
    ("cnp_r20_r130_unite_differente.xml", R130, "peppol.PEPPOL-EN16931-R130.avoir",
     "Sur la ligne d'avoir n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « HUR », alors que la "
     "quantité créditée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    ("cnp_r20_lot2_multi_erreurs.xml", R130, "peppol.PEPPOL-EN16931-R130.avoir",
     "Sur la ligne d'avoir n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « HUR », alors que la "
     "quantité créditée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    ("cnp_r20_r130_quantite_sans_unite.xml", R130, "peppol.PEPPOL-EN16931-R130.avoir",
     "Sur la ligne d'avoir n° 1, la quantité de base du prix unitaire est exprimée dans l'unité « C62 », alors que la "
     "quantité créditée n'indique aucune unité de mesure.", ADVICE_UNIT),
    ("cnp_r20_r130_sous_ligne.xml", R130, "peppol.PEPPOL-EN16931-R130.avoir",
     "Dans une sous-ligne d'avoir (identifiant « 1.1 »), la quantité de base du prix unitaire est exprimée dans l'unité "
     "« KGM », alors que la quantité créditée est exprimée dans l'unité « C62 ».", ADVICE_UNIT),
    ("cnp_r20_r130_unite_espaces.xml", R130, "peppol.PEPPOL-EN16931-R130.ecriture_avoir",
     "Sur la ligne d'avoir n° 1, l'unité de la quantité de base du prix unitaire et celle de la quantité créditée "
     "(« C62 ») ne sont pas écrites exactement de la même façon : l'une des deux comporte des espaces.",
     ADVICE_UNIT_WRITING),
    # ---- R20, lot 3 — F001
    ("cnp_r20_f001_fuseau_horaire.xml", F001, "peppol.PEPPOL-EN16931-F001",
     NOT_A_DATE.format("La date d'émission", "2026-03-15Z"), ADVICE_DATE),
    ("cnp_r20_f001_annee_cinq_chiffres.xml", F001, "peppol.PEPPOL-EN16931-F001",
     NOT_A_DATE.format("La date d'émission", "12026-03-15"), ADVICE_DATE),
    ("cnp_r20_f001_decalage_horaire.xml", F001, "peppol.PEPPOL-EN16931-F001",
     NOT_A_DATE.format("La date d'émission du document antérieur référencé", "2026-02-10+01:00"), ADVICE_DATE),
    ("cnp_r20_f001_periode_de_ligne.xml", F001, "peppol.PEPPOL-EN16931-F001",
     NOT_A_DATE.format("La date de début de la période de facturation de la " + LINE1, "2026-03-01Z"), ADVICE_DATE),
    ("cnp_r20_f001_date_de_livraison.xml", F001, "peppol.PEPPOL-EN16931-F001",
     NOT_A_DATE.format("La date de livraison", "2026-03-10-05:00"), ADVICE_DATE),
    ("cnp_r20_f001_espaces.xml", F001, "peppol.PEPPOL-EN16931-F001.espaces",
     "La date d'émission (« 2026-03-15 ») est entourée d'espaces ou de retours à la ligne, alors qu'elle doit être "
     "écrite sous la forme AAAA-MM-JJ, sans aucun autre caractère.", ADVICE_DATE_SPACES),
    # ---- R20, lot 3 — R008 (fixtures du lot 3, puis fixtures des lots 1 et 2 qui portent un élément vide)
    ("cnp_r20_r008_note_vide.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("Une note de l'avoir"), ADVICE_EMPTY),
    ("cnp_r20_r008_espaces_seulement.xml", R008, "peppol.PEPPOL-EN16931-R008",
     "La référence de l'acheteur ne contient que des espaces ou des retours à la ligne.", ADVICE_EMPTY),
    ("cnp_r20_r008_element_inconnu_dans_extension.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("L'élément « Vide », placé dans « ExtensionContent »,"), ADVICE_EMPTY),
    ("cnp_r20_r008_plusieurs_elements_vides.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La référence comptable de l'acheteur"), ADVICE_EMPTY),
    ("cnp_r20_r008_plusieurs_elements_vides.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La note de la " + LINE1), ADVICE_EMPTY),
    ("cnp_r20_r008_plusieurs_elements_vides.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La description de l'article de la " + LINE1), ADVICE_EMPTY),
    ("cnp_r20_r002_document_dans_extension.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("Le bloc d'informations sur le vendeur " + NESTED), ADVICE_EMPTY),
    ("cnp_r20_r002_document_dans_extension.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("Le bloc d'informations sur l'acheteur " + NESTED), ADVICE_EMPTY),
    ("cnp_r20_r080_facture_dans_extension.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("L'élément « AccountingSupplierParty » d'un document placé à l'intérieur de l'avoir"),
     ADVICE_EMPTY),
    ("cnp_r20_r080_facture_dans_extension.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("L'élément « AccountingCustomerParty » d'un document placé à l'intérieur de l'avoir"),
     ADVICE_EMPTY),
    ("cnp_r20_cl002_code_vide.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("Le code de motif d'une remise ou d'une charge appliquée à l'ensemble de l'avoir"), ADVICE_EMPTY),
    ("cnp_r20_r003_reference_vide.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La référence de l'acheteur"), ADVICE_EMPTY),
    ("cnp_r20_r010_adresse_vide.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("L'adresse électronique de l'acheteur"), ADVICE_EMPTY),
    ("cnp_r20_r010_acheteur_sans_partie.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY.format("Le bloc d'informations sur l'acheteur"), ADVICE_EMPTY),
    ("cnp_r20_r005_devises_vides.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La devise de l'avoir"), ADVICE_EMPTY),
    ("cnp_r20_r005_devises_vides.xml", R008, "peppol.PEPPOL-EN16931-R008",
     EMPTY_F.format("La devise de comptabilisation de la TVA"), ADVICE_EMPTY),
    # ---- R20, lot 3 — R002
    ("cnp_r20_r002_deux_notes.xml", R002, "peppol.PEPPOL-EN16931-R002", NOTES.format("L'avoir", "FR"), ADVICE_NOTES),
    ("cnp_r20_r002_deux_notes_vendeur_allemand.xml", R002, "peppol.PEPPOL-EN16931-R002",
     NOTES.format("L'avoir", "DE"), ADVICE_NOTES),
    ("cnp_r20_r002_document_dans_extension.xml", R002, "peppol.PEPPOL-EN16931-R002",
     NOTES.format("Un document placé à l'intérieur de l'avoir", "FR"), ADVICE_NOTES),
    # ---- R20, lot 3 — R100, R101 (l'objet de la ligne, jamais l'objet « facturé »)
    ("cnp_r20_r100_deux_references.xml", R100, "peppol.PEPPOL-EN16931-R100.avoir",
     "La ligne d'avoir n° 1 comporte 2 références de document, alors qu'une seule est admise.",
     ADVICE_LINE_REFERENCES),
    ("cnp_r20_r101_code_different.xml", R101, "peppol.PEPPOL-EN16931-R101.avoir",
     "La référence de document de la ligne d'avoir n° 1 indique le code de type « 916 »" + OBJECT_130,
     ADVICE_LINE_REFERENCE_CODE),
    ("cnp_r20_r101_sans_code.xml", R101, "peppol.PEPPOL-EN16931-R101.avoir",
     "La référence de document de la ligne d'avoir n° 1 n'indique aucun code de type" + OBJECT_130,
     ADVICE_LINE_REFERENCE_CODE),
    ("cnp_r20_r100_r101_sans_130.xml", R101, "peppol.PEPPOL-EN16931-R101.avoir",
     "Les 2 références de document de la ligne d'avoir n° 1 indiquent les codes de type « 50 » et « 916 »"
     + OBJECT_130, ADVICE_LINE_REFERENCE_CODE),
    ("cnp_r20_r101_ligne_dans_extension.xml", R101, "peppol.PEPPOL-EN16931-R101.avoir",
     "La référence de document de la ligne d'avoir placée à l'intérieur d'un autre élément (identifiant « A1 ») "
     "indique le code de type « 916 »" + OBJECT_130, ADVICE_LINE_REFERENCE_CODE),
    ("cnp_r20_r101_code_espaces.xml", R101, "peppol.PEPPOL-EN16931-R101.ecriture",
     "Le code de type de la référence de document de la ligne d'avoir n° 1 n'est pas écrit exactement « 130 » : il "
     "comporte des espaces ou des retours à la ligne.", ADVICE_LINE_REFERENCE_WRITING),
    # ---- R20, lot 3 — R080 (propre à l'avoir)
    ("cnp_r20_r080_deux_references_de_projet.xml", R080, "peppol.PEPPOL-EN16931-R080",
     "L'avoir comporte 2 références de projet (références de document de code 50), alors qu'une seule est admise.",
     ADVICE_PROJECT),
    ("cnp_r20_r080_document_dans_extension.xml", R080, "peppol.PEPPOL-EN16931-R080",
     "Un document placé à l'intérieur de l'avoir comporte 2 références de projet (références de document de code "
     "50), alors qu'une seule est admise.", ADVICE_PROJECT_NESTED),
    # ---- R20, lot 3 — CL002, CL003
    ("cnp_r20_cl002_code_hors_liste.xml", CL002, "peppol.PEPPOL-EN16931-CL002",
     ALLOWANCE_CODE.format("« 99 »", WHOLE_ALLOWANCE), ADVICE_ALLOWANCE_CODE),
    ("cnp_r20_cl002_code_vide.xml", CL002, "peppol.PEPPOL-EN16931-CL002",
     ALLOWANCE_CODE.format("sans valeur", WHOLE_ALLOWANCE), ADVICE_ALLOWANCE_CODE),
    ("cnp_r20_cl002_ligne.xml", CL002, "peppol.PEPPOL-EN16931-CL002",
     ALLOWANCE_CODE.format("« 99 »", "remise de 5.00 EUR appliquée à la " + LINE1), ADVICE_ALLOWANCE_CODE),
    ("cnp_r20_cl002_remise_de_prix.xml", CL002, "peppol.PEPPOL-EN16931-CL002",
     ALLOWANCE_CODE.format("« 99 »", "remise de 5.00 EUR appliquée au prix unitaire de la " + LINE1),
     ADVICE_ALLOWANCE_CODE),
    # Indicateur « 0 » : ni remise ni charge pour CL002 et CL003 ; R043 (lot 2) signale l'indicateur.
    ("cnp_r20_cl002_indicateur_zero_hors_contexte.xml", R043, "peppol.PEPPOL-EN16931-R043",
     "L'indicateur qui distingue une remise d'une charge est écrit « 0 » pour la " + WHOLE_ALLOWANCE + ", alors que "
     "seules les valeurs « true » et « false » sont admises.", ADVICE_INDICATOR),
    ("cnp_r20_cl002_espace_insecable.xml", CL002, "peppol.PEPPOL-EN16931-CL002.ecriture",
     "Le code de motif « 95 » de la " + WHOLE_ALLOWANCE + " n'est pas écrit comme dans la liste UNCL 5189 des "
     "motifs de remise : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 95 », " + RELAUNCH),
    ("cnp_r20_cl003_code_hors_liste.xml", CL003, "peppol.PEPPOL-EN16931-CL003",
     "Le code de motif « XYZ » de la " + WHOLE_CHARGE + " ne figure pas dans la liste des codes de motif de charge "
     "admis (UNCL 7161).", ADVICE_CHARGE_CODE),
    ("cnp_r20_cl003_casse.xml", CL003, "peppol.PEPPOL-EN16931-CL003.ecriture",
     "Le code de motif « fc » de la " + WHOLE_CHARGE + " n'est pas écrit comme dans la liste UNCL 7161 des motifs de "
     "charge : majuscules et minuscules sont distinguées.",
     "Écrivez ce code exactement comme dans la liste : « FC », " + RELAUNCH),
    # ---- R20, lot 3 — CL006 (code 3 : date d'émission « du document »)
    ("cnp_r20_cl006_code_hors_liste.xml", CL006, "peppol.PEPPOL-EN16931-CL006.avoir",
     TAX_POINT_CODE.format("5", ""), ADVICE_TAX_POINT_CODE),
    ("cnp_r20_cl006_deux_codes.xml", CL006, "peppol.PEPPOL-EN16931-CL006.avoir",
     TAX_POINT_CODE.format("7", ""), ADVICE_TAX_POINT_CODE),
    ("cnp_r20_cl006_periode_de_ligne.xml", CL006, "peppol.PEPPOL-EN16931-CL006.avoir",
     TAX_POINT_CODE.format("1", " de la " + LINE1), ADVICE_TAX_POINT_CODE),
    ("cnp_r20_cl006_espace_insecable.xml", CL006, "peppol.PEPPOL-EN16931-CL006.ecriture",
     "Le code « 3 » indiqué dans la période de facturation n'est pas écrit comme dans la liste UNCL 2005 des codes de "
     "date d'exigibilité de la TVA : une espace insécable ou un autre caractère d'espacement l'accompagne.",
     "Écrivez ce code exactement comme dans la liste : « 3 », " + RELAUNCH),
    # ---- R20, lot 3 — CL001
    ("cnp_r20_cl001_type_hors_liste.xml", CL001, "peppol.PEPPOL-EN16931-CL001",
     MIME.format("application/xml", "du document justificatif « PIECE-1 »"), ADVICE_MIME),
    ("cnp_r20_lot3_multi_erreurs.xml", CL001, "peppol.PEPPOL-EN16931-CL001",
     MIME.format("application/xml", "du document justificatif « PROJET-A »"), ADVICE_MIME),
    ("cnp_r20_cl001_reference_de_ligne.xml", CL001, "peppol.PEPPOL-EN16931-CL001",
     MIME.format("image/gif", "placée dans « DocumentReference »"), ADVICE_MIME),
    ("cnp_r20_cl001_casse.xml", CL001, "peppol.PEPPOL-EN16931-CL001.ecriture",
     "Le type de fichier « Application/PDF » de la pièce jointe du document justificatif « PIECE-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : majuscules et minuscules sont distinguées.",
     "Écrivez ce type de fichier exactement comme dans la liste : « application/pdf », " + RELAUNCH),
    ("cnp_r20_cl001_espace.xml", CL001, "peppol.PEPPOL-EN16931-CL001.ecriture",
     "Le type de fichier « application/pdf » de la pièce jointe du document justificatif « PIECE-1 » n'est pas écrit "
     "comme dans la liste des types de fichier admis : un caractère d'espacement l'accompagne.",
     "Écrivez ce type de fichier exactement comme dans la liste : « application/pdf », " + RELAUNCH),
]

SHARED_TEMPLATE_IDS = (
    "peppol.PEPPOL-EN16931-R007", "peppol.PEPPOL-EN16931-R003", "peppol.PEPPOL-EN16931-R020",
    "peppol.PEPPOL-EN16931-R051", "peppol.PEPPOL-EN16931-R051.ecriture",
    "peppol.PEPPOL-EN16931-R053.aucun", "peppol.PEPPOL-EN16931-R053.plusieurs",
    "peppol.PEPPOL-EN16931-R054.absent", "peppol.PEPPOL-EN16931-R054.plusieurs",
    "peppol.PEPPOL-EN16931-R054.sans_devise",
    "peppol.PEPPOL-EN16931-R055.signe", "peppol.PEPPOL-EN16931-R055.operande",
    "peppol.PEPPOL-EN16931-R005", "peppol.PEPPOL-EN16931-R005.vide",
    # R20, lot 2
    "peppol.PEPPOL-EN16931-R040", "peppol.PEPPOL-EN16931-R041", "peppol.PEPPOL-EN16931-R042",
    "peppol.PEPPOL-EN16931-R043", "peppol.PEPPOL-EN16931-R120", "peppol.PEPPOL-EN16931-R120.indicateur",
    "peppol.PEPPOL-EN16931-R121",
    # R20, lot 3
    "peppol.PEPPOL-EN16931-F001", "peppol.PEPPOL-EN16931-F001.espaces", "peppol.PEPPOL-EN16931-R008",
    "peppol.PEPPOL-EN16931-R002", "peppol.PEPPOL-EN16931-R101.ecriture",
    "peppol.PEPPOL-EN16931-CL002", "peppol.PEPPOL-EN16931-CL002.ecriture",
    "peppol.PEPPOL-EN16931-CL003", "peppol.PEPPOL-EN16931-CL003.ecriture", "peppol.PEPPOL-EN16931-CL006.ecriture",
    "peppol.PEPPOL-EN16931-CL001", "peppol.PEPPOL-EN16931-CL001.ecriture",
)
OWN_TEMPLATE_IDS = ("peppol.PEPPOL-EN16931-R010.avoir", "peppol.PEPPOL-EN16931-R051.devise_absente_avoir",
                    # R20, lot 2
                    "peppol.PEPPOL-EN16931-R130.avoir", "peppol.PEPPOL-EN16931-R130.ecriture_avoir",
                    # R20, lot 3
                    "peppol.PEPPOL-EN16931-R100.avoir", "peppol.PEPPOL-EN16931-R101.avoir",
                    "peppol.PEPPOL-EN16931-R080", "peppol.PEPPOL-EN16931-CL006.avoir")
TEMPLATE_IDS = tuple(sorted(SHARED_TEMPLATE_IDS + OWN_TEMPLATE_IDS))

_ARTEFACT = re.compile(
    r"PEPPOL-|\bR\d{3}\b|currencyID|TaxTotal|TaxCurrencyCode|EndpointID|ProfileID|CustomizationID|Schematron|XPath"
    r"|CreditNote|AllowanceCharge|ChargeIndicator|BaseQuantity|unitCode|LineExtensionAmount|MultiplierFactorNumeric")
_INVOICE_WORD = re.compile(r"\bfactures?\b", re.IGNORECASE)
# R20, lot 2 : ni « facturée », ni « facturé » dans un texte de l'avoir (la quantité d'un avoir est créditée).
_INVOICED_WORD = re.compile(r"\bfactur(?:é|ée|és|ées)\b", re.IGNORECASE)
FIELD_NAMES = {
    R007: {"Identifiant du processus de facturation"},
    R003: {"Référence de l'acheteur ou du bon de commande"},
    R010: {"Adresse électronique de l'acheteur"}, R020: {"Adresse électronique du vendeur"},
    R051: {"Montant à payer", "Prix unitaire", "Base imposable d'une ventilation de TVA",
           "Montant de la remise ou de la charge", "Montant total de TVA", "Montant de TVA d'une ventilation",
           "Total des lignes", "Montant total hors TVA", "Montant total TTC", "Montant net"},
    R053: {"Total de TVA détaillé par ventilations"}, R054: {"Total de TVA dans la devise de comptabilisation"},
    R055: {"Montant total de TVA dans la devise de comptabilisation"}, R005: {"Devise de comptabilisation de la TVA"},
    # R20, lot 2
    R040: {"Montant de la remise", "Montant de la charge"},
    R041: {"Montant de base de la remise", "Montant de base de la charge"},
    R042: {"Pourcentage de la remise", "Pourcentage de la charge"},
    R043: {"Indicateur de remise ou de charge"}, R120: {"Montant net de ligne"},
    R121: {"Quantité de base du prix unitaire"}, R130: {"Unité de mesure de la quantité de base du prix unitaire"},
    # R20, lot 3
    F001: {"Date d'émission", "Date d'émission du document antérieur référencé",
           "Date de début de la période de facturation de la ligne", "Date de livraison"},
    R008: {"Note de l'avoir", "Référence de l'acheteur", "Élément vide", "Référence comptable de l'acheteur",
           "Note de la ligne", "Description de l'article", "Informations sur le vendeur", "Informations sur l'acheteur",
           "Adresse électronique de l'acheteur", "Devise de l'avoir", "Devise de comptabilisation de la TVA",
           "Code de motif d'une remise ou d'une charge"},
    R002: {"Note de l'avoir"}, R100: {"Référence de document de la ligne"},
    R101: {"Type de la référence de document de la ligne"}, R080: {"Référence de projet"},
    CL002: {"Code de motif de la remise"}, CL003: {"Code de motif de la charge"},
    CL006: {"Code de la date d'exigibilité de la TVA", "Code de description de la période de facturation"},
    CL001: {"Type de fichier de la pièce jointe"},
}


def _run(name, tmp_path):
    return validate_document(str(FIX / name), output_dir=str(tmp_path))


def _peppol_entries(report):
    return [e for e in report["erreurs"] if e["regle"] in LOT_RULE_IDS]


# ============================================================
# Texte exact de chaque formulation, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule_and_every_template():
    assert {rule for _f, rule, _t, _m, _r in RULE_MESSAGES} == set(RULES_WITH_MESSAGES)
    # R20, lot 2 — avant : 10 et 9 ; R20, lot 3 — attendu actualisé (avant : 17 et 16) : 27 et 26.
    assert len(LOT_RULE_IDS) == 27 and len(RULES_WITH_MESSAGES) == 26
    # R20, lot 3 : 25 gabarits avant le lot 3 (21 repris + 4 propres), 16 ajoutés (12 repris + 4 propres).
    assert (len(SHARED_TEMPLATE_IDS), len(OWN_TEMPLATE_IDS), len(TEMPLATE_IDS)) == (33, 8, 41)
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
    template = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template(template_id)
    literal = [part for part in re.split(r"\{[a-z_]+\}", template.message_pattern) if part.strip()]
    assert all(part in message for part in literal), (template_id, message)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert any(e["message"] == message and e["recommandation"] == recommendation for e in written["erreurs"])


def test_every_published_peppol_text_reads_like_plain_french_and_never_speaks_of_an_invoice(tmp_path):
    """Tous les messages et recommandations des règles Peppol, dans tous les rapports des fixtures du lot : même
    critère anti-artefacts que l'avoir EN 16931 ; aucun ne parle de « facture » ; toute la carte (règles EN 16931
    de l'avoir comprises) non plus."""
    seen = set()
    for path in sorted(FIX.glob("cnp_r20_*.xml")):
        report = _run(path.name, tmp_path / path.stem).report
        for entry in report["erreurs"]:
            for text in (entry["message"], entry["recommandation"]):
                assert _INVOICE_WORD.search(text) is None, (path.name, text)
                assert _INVOICED_WORD.search(text) is None, (path.name, text)          # R20, lot 2
        for entry in _peppol_entries(report):
            for text in (entry["message"], entry["recommandation"]):
                assert_reads_like_plain_french(text, context=path.name)
                assert _ARTEFACT.search(text) is None, (path.name, text)
            assert entry["recommandation"].endswith((RELAUNCH, "Relancez ensuite la validation."))
            assert entry["recommandation"].split(" ", 1)[0] in (
                "Indiquez", "Ajoutez", "Exprimez", "Écrivez", "Regroupez", "Conservez", "Vérifiez", "Renseignez", "Si")
            assert entry["nom_champ"] in FIELD_NAMES[entry["regle"]], (path.name, entry["nom_champ"])
            seen.add((entry["regle"], entry["message"]))
    table = {(rule, message) for _f, rule, _t, message, _r in RULE_MESSAGES}
    assert table <= seen
    # Hors table : seulement les autres montants des deux fixtures « devise absente » et « devises vides ».
    others = seen - table
    assert others and all(rule == R051 and "n'est pas indiquée" in message for rule, message in others)


def test_messages_quote_the_data_of_the_document(tmp_path):
    report = _run("cnp_r20_r055_signes_opposes.xml", tmp_path / "signe").report
    (entry,) = _peppol_entries(report)
    assert "40.00 EUR" in entry["message"] and "-38.50 USD" in entry["message"]
    report = _run("cnp_r20_r051_devise_total_differente.xml", tmp_path / "devise").report
    (entry,) = _peppol_entries(report)
    assert ("240.00", "USD", "EUR") == tuple(re.findall(r"240\.00|USD|EUR", entry["message"]))
    assert (entry["valeur_recue"], entry["valeur_attendue"]) == ("USD", "EUR")
    report = _run("cnp_r20_r053_deux_totaux_ventiles.xml", tmp_path / "totaux").report
    (entry,) = _peppol_entries(report)
    assert "2 totaux de TVA" in entry["message"] and entry["valeur_recue"] == "2"


# ============================================================
# Registre : fermé, partagé quand le texte convient, propre à l'avoir sinon
# ============================================================

def test_peppol_creditnote_templates_are_a_closed_registry():
    assert mt.PEPPOL_CREDITNOTE_REGISTRY.template_ids() == TEMPLATE_IDS
    assert tuple(sorted(t.template_id for t in mt.PEPPOL_CREDITNOTE_TEMPLATES)) == TEMPLATE_IDS
    # Gabarits repris : ceux du registre de la facture Peppol, tels quels (même définition, même texte).
    for template_id in SHARED_TEMPLATE_IDS:
        assert mt.PEPPOL_CREDITNOTE_REGISTRY.get_template(template_id) == mt.PEPPOL_INVOICE_REGISTRY.get_template(
            template_id)
        (shared,) = [t for t in mt.PEPPOL_CREDITNOTE_TEMPLATES if t.template_id == template_id]
        assert shared is mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)        # aucune copie du texte
        template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        assert _INVOICE_WORD.search(template.message_pattern + " " + template.recommendation_pattern) is None
        assert _INVOICED_WORD.search(template.message_pattern + " " + template.recommendation_pattern) is None
    # Gabarits propres à l'avoir : absents de tout autre registre, terminés par « puis relancez la validation. ».
    for template_id in OWN_TEMPLATE_IDS:
        template = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template(template_id)
        assert template.recommendation_pattern.endswith(RELAUNCH) and template.message_type == "BUSINESS"
        assert _INVOICED_WORD.search(template.message_pattern + " " + template.recommendation_pattern) is None
        for registry in (mt.PILOT_REGISTRY, mt.EN16931_REGISTRY, mt.EN16931_INVOICE_REGISTRY,
                         mt.PEPPOL_INVOICE_REGISTRY, mt.CII_INVOICE_REGISTRY):
            assert template_id not in registry
    # Les deux formulations de la facture qui ne conviennent pas à un avoir ne sont pas reprises.
    assert "peppol.PEPPOL-EN16931-R010" not in mt.PEPPOL_CREDITNOTE_REGISTRY
    assert "peppol.PEPPOL-EN16931-R051.devise_absente" not in mt.PEPPOL_CREDITNOTE_REGISTRY
    invoice_r010 = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R010")
    assert "factures électroniques" in invoice_r010.recommendation_pattern
    invoice_r051 = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R051.devise_absente")
    assert "est établie" in invoice_r051.recommendation_pattern
    own = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R051.devise_absente_avoir")
    assert own.message_pattern == invoice_r051.message_pattern
    assert own.recommendation_pattern == invoice_r051.recommendation_pattern.replace("est établie", "est établi")
    # R20, lot 2 : les deux formulations de R130 de la facture (quantité « facturée ») ne sont pas reprises ; celles de
    # l'avoir gardent le message de la facture quand il convient, et disent « quantité créditée » sinon.
    for template_id in ("peppol.PEPPOL-EN16931-R130", "peppol.PEPPOL-EN16931-R130.ecriture"):
        assert template_id not in mt.PEPPOL_CREDITNOTE_REGISTRY
        invoice_template = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        assert "quantité facturée" in invoice_template.message_pattern + invoice_template.recommendation_pattern
    own_r130 = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R130.avoir")
    invoice_r130 = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R130")
    assert own_r130.message_pattern == invoice_r130.message_pattern
    assert own_r130.recommendation_pattern == invoice_r130.recommendation_pattern.replace(
        "quantité facturée", "quantité créditée")
    own_writing = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R130.ecriture_avoir")
    invoice_writing = mt.PEPPOL_INVOICE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R130.ecriture")
    assert own_writing.message_pattern == invoice_writing.message_pattern.replace(
        "quantité facturée", "quantité créditée")
    assert own_writing.recommendation_pattern == invoice_writing.recommendation_pattern
    # Registres existants : nombre de gabarits inchangé.
    assert len(mt.PEPPOL_INVOICE_TEMPLATES) == 65 and len(mt.PILOT_TEMPLATES) == 3


def test_lot3_credit_note_texts_replace_only_what_speaks_of_an_invoice():
    """R20, lot 3 : les formulations de la facture qui parlent de l'objet « facturé » (R100, R101) ou de la date
    d'émission « de la facture » (CL006) ne sont pas reprises ; celles de l'avoir gardent tout le reste mot pour mot.
    R080 n'a pas d'équivalent pour la facture."""
    for template_id in ("peppol.PEPPOL-EN16931-R100", "peppol.PEPPOL-EN16931-R101", "peppol.PEPPOL-EN16931-CL006"):
        assert template_id not in mt.PEPPOL_CREDITNOTE_REGISTRY
        invoice = mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id)
        assert _INVOICE_WORD.search(invoice.message_pattern + " " + invoice.recommendation_pattern) or (
            _INVOICED_WORD.search(invoice.message_pattern + " " + invoice.recommendation_pattern))

    def pair(template_id):
        return (mt.PEPPOL_CREDITNOTE_REGISTRY.get_template(template_id + ".avoir"),
                mt.PEPPOL_INVOICE_REGISTRY.get_template(template_id))

    own, invoice = pair("peppol.PEPPOL-EN16931-R100")
    assert own.message_pattern == invoice.message_pattern
    assert own.recommendation_pattern == invoice.recommendation_pattern.replace(
        "celle de l'objet facturé", "celle qui identifie l'objet de la ligne")
    own, invoice = pair("peppol.PEPPOL-EN16931-R101")
    assert own.message_pattern == invoice.message_pattern.replace(
        "qui désigne l'objet facturé", "qui identifie l'objet de la ligne")
    assert own.recommendation_pattern == invoice.recommendation_pattern.replace(
        "qui désigne l'objet facturé", "qui identifie l'objet de la ligne")
    own, invoice = pair("peppol.PEPPOL-EN16931-CL006")
    assert own.message_pattern == invoice.message_pattern
    assert own.recommendation_pattern == invoice.recommendation_pattern.replace(
        "date d'émission de la facture", "date d'émission du document")
    assert "peppol.PEPPOL-EN16931-R080" not in mt.PEPPOL_INVOICE_REGISTRY
    r080 = mt.PEPPOL_CREDITNOTE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R080")
    assert r080.required_placeholders == frozenset({"sujet", "count", "document"})
    rendered = mt.PEPPOL_CREDITNOTE_REGISTRY.render("peppol.PEPPOL-EN16931-R080",
                                                    {"sujet": "L'avoir", "count": 3, "document": "l'avoir"})
    assert rendered.message == ("L'avoir comporte 3 références de projet (références de document de code 50), alors "
                                "qu'une seule est admise.")


def test_peppol_creditnote_template_render_is_exact_and_fails_closed():
    rendered = mt.PEPPOL_CREDITNOTE_REGISTRY.render(
        "peppol.PEPPOL-EN16931-R051.devise_absente_avoir",
        {"montant": "Le montant à payer", "observed": "240.00", "constat": "est exprimé en EUR",
         "de_document": "de l'avoir", "document": "l'avoir"})
    assert rendered.message == ("Le montant à payer (240.00) est exprimé en EUR, mais la devise de l'avoir n'est pas "
                                "indiquée : les deux devises ne peuvent pas être comparées.")
    assert rendered.recommendation == ADVICE_DOCUMENT_CURRENCY
    with pytest.raises(mt.TemplateRenderError):
        mt.PEPPOL_CREDITNOTE_REGISTRY.render("peppol.PEPPOL-EN16931-R051.devise_absente_avoir", {"montant": "x"})
    with pytest.raises(Exception):
        mt.PEPPOL_CREDITNOTE_REGISTRY.get_template("peppol.PEPPOL-EN16931-R010")


def test_credit_note_texts_never_reach_the_report_of_another_profile(tmp_path):
    invoice = validate_document(str(PEP_FIX / "pep_r16_r010_acheteur_sans_adresse.xml"),
                                output_dir=str(tmp_path / "facture")).report
    (entry,) = [e for e in invoice["erreurs"] if e["regle"] == R010]
    assert "factures électroniques" in entry["recommandation"]
    assert "documents électroniques" not in entry["recommandation"]
    credit_note = validate_document(str(CN_FIX / "cn_en16931_valide.xml"), output_dir=str(tmp_path / "cn")).report
    assert not any(e["regle"].startswith("PEPPOL-") for e in credit_note["erreurs"])


def test_wording_of_the_document_is_that_of_a_credit_note_and_agrees_in_gender():
    """Désignation du document : « L'avoir », « l'avoir », « de l'avoir » (masculin) ; un document placé à
    l'intérieur est désigné par sa situation."""
    assert (peppol_cn._ROOT_WORDING.sujet, peppol_cn._ROOT_WORDING.document, peppol_cn._ROOT_WORDING.de_document) == (
        "L'avoir", "l'avoir", "de l'avoir")
    assert peppol_cn._NESTED_WORDING.sujet == "Un document placé à l'intérieur de l'avoir"
    for _f, _r, _t, message, recommendation in RULE_MESSAGES:
        for text in (message, recommendation):
            assert "l'avoir est établie" not in text and "avoir n'est pas indiquée" not in text.replace(
                "devise de l'avoir n'est pas indiquée", "")
