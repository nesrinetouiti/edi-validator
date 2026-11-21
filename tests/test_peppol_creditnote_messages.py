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
au lieu de « quantité facturée »). Aucun texte ne parle de « facture » ni de quantité « facturée ».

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
# R20, lot 2 — attendu actualisé (avant : les dix règles du lot 1) : lot 1 puis lot 2.
LOT_RULE_IDS = (R007, R004, R003, R010, R020, R051, R053, R054, R055, R005, R040, R041, R042, R043, R120, R121, R130)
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
)
OWN_TEMPLATE_IDS = ("peppol.PEPPOL-EN16931-R010.avoir", "peppol.PEPPOL-EN16931-R051.devise_absente_avoir",
                    # R20, lot 2
                    "peppol.PEPPOL-EN16931-R130.avoir", "peppol.PEPPOL-EN16931-R130.ecriture_avoir")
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
    assert len(LOT_RULE_IDS) == 17 and len(RULES_WITH_MESSAGES) == 16      # R20, lot 2 — avant : 10 et 9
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
