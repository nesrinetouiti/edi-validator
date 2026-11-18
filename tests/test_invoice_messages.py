# -*- coding: utf-8 -*-
"""R16-a, lots 1 à 5 — qualité des messages et recommandations de la facture EN 16931.

Ce fichier fixe, mot pour mot, les phrases réellement sérialisées dans le
rapport pour les 38 règles livrées pour la facture. Il applique le même critère
anti-artefacts que pour l'avoir (tests/test_creditnote_messages.py) : français
courant, phrase complète, aucun identifiant de règle ou de champ, aucun chemin
XML, aucun marqueur de template dans le texte affiché. Les identifiants restent
publiés dans leurs champs techniques.

La table RULE_MESSAGES a été écrite d'après les textes convenus pour la
facture (les phrases de l'avoir, avec « la facture » et l'accord qui en
découle ; BR-11 sur le modèle de BR-09 ; BR-CO-16 sur le modèle de BR-CO-15,
avec une formulation par branche de l'assertion ; lot 3 : BR-45, BR-47, BR-48
et BR-S-09 reprennent les phrases de l'avoir, BR-CO-14, BR-CO-17, BR-CO-18,
BR-S-01, BR-S-02 et BR-S-08 ont une formulation par cas de l'assertion ; lot 4 :
BR-21, BR-25 et BR-26 reprennent les phrases de l'avoir, BR-22 aussi avec
« quantité facturée », BR-23, BR-CO-11 et BR-CO-12 ont une formulation par cas ; lot 5 :
BR-50 reprend la phrase de l'avoir, BR-32 et BR-37 ont une formulation par cas, BR-33 et
BR-38 une seule, la remise ou la charge étant désignée par son rang et son montant), puis
confrontée au vrai pipeline et relue ligne à ligne ; elle n'est jamais
régénérée pour faire passer un test.
"""
from __future__ import annotations

import csv
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from models.credit_note import (
    AllowanceCharge,
    CreditNoteTaxSubtotal,
    CreditNoteTaxTotal,
    MonetaryAmount,
    PaymentMeans,
    Quantity,
    TaxCategory,
    TaxCategoryOccurrence,
    XmlLocation,
)
from models.ubl_invoice import UblAllowanceCharge, UblInvoiceLine
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.validator import validate_document, validate_invoice
from rules.common import en16931_invoice as inv_rules
from tests.test_creditnote_messages import ENGINE_MESSAGES as CREDIT_NOTE_ENGINE_MESSAGES
from tests.test_creditnote_messages import RULE_MESSAGES as CREDIT_NOTE_RULE_MESSAGES
from tests.test_creditnote_messages import assert_reads_like_plain_french

# Lot 3 — recommandations exactes, une par formulation (écrites une fois ; les messages sont en toutes
# lettres dans la table).
ADVICE_BASE = "Ajoutez la base imposable de cette ventilation de TVA, puis relancez la validation."
ADVICE_CATEGORY = "Indiquez le code de la catégorie de TVA de cette ventilation, puis relancez la validation."
ADVICE_SCHEME = "Indiquez « VAT » comme régime de taxe de cette ventilation, puis relancez la validation."
ADVICE_RATE = ("Indiquez le taux de TVA de cette ventilation, puis relancez la validation. Seule la catégorie "
               "« hors champ de la TVA » (code O) dispense de taux.")
ADVICE_COMPLETE = "Complétez cette ventilation de TVA, puis relancez la validation."
ADVICE_NO_BREAKDOWN = ("Ajoutez au récapitulatif de TVA de la facture au moins une ventilation (base imposable, "
                       "montant de TVA, catégorie et taux), puis relancez la validation.")
ADVICE_TOTAL = ("Vérifiez le montant de TVA de chaque ventilation et le montant total de TVA, puis corrigez la donnée "
                "erronée. Relancez ensuite la validation.")
ADVICE_AMOUNT = ("Vérifiez la base imposable, le taux et le montant de TVA de cette ventilation, puis corrigez la "
                 "donnée erronée. Relancez ensuite la validation.")
ADVICE_ZERO_RATE = ("Vérifiez le taux et le montant de TVA de cette ventilation, puis corrigez la donnée erronée. "
                    "Relancez ensuite la validation.")
ADVICE_NO_RATE = ("Indiquez le taux de TVA de cette ventilation ou corrigez son montant de TVA, puis relancez la "
                  "validation.")
ADVICE_ADD_STANDARD = ("Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), "
                       "puis relancez la validation.")
ADVICE_CHECK_STANDARD = ("Vérifiez la catégorie de TVA des articles, des remises et des charges, ainsi que les "
                         "ventilations du récapitulatif de TVA, puis corrigez la donnée erronée. Relancez ensuite la "
                         "validation.")
ADVICE_IDENTIFIER = ("Indiquez l'identifiant de TVA du vendeur, son identifiant fiscal ou l'identifiant de TVA de son "
                     "représentant fiscal, puis relancez la validation.")
ADVICE_ITEM_SCHEME = ("Indiquez « VAT » comme régime de taxe de la catégorie de TVA de ces articles, puis relancez "
                      "la validation.")
ADVICE_TAXABLE = ("Vérifiez le montant net des lignes, les remises et les charges soumis à ce taux, puis corrigez la "
                  "base imposable de cette ventilation ou la donnée erronée. Relancez ensuite la validation.")
ADVICE_RATES = ("Vérifiez le taux de TVA des lignes, des remises et des charges, ainsi que celui de cette ventilation, "
                "puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_RECOMPUTE = ("Recalculez le montant de TVA de cette ventilation (base imposable × taux), puis corrigez le "
                    "montant ou la donnée erronée. Relancez ensuite la validation.")
# Lot 3 — messages qui reviennent dans plusieurs fixtures.
NO_BREAKDOWN = "Aucune ventilation de TVA ne figure dans la facture."
STANDARD_WITHOUT_BREAKDOWN = (
    "Des articles, remises ou charges relèvent de la catégorie de TVA « taux normal » (code S), mais le "
    "récapitulatif de TVA de la facture ne contient aucune ventilation pour cette catégorie.")
NO_SELLER_IDENTIFIER = (
    "Des articles relèvent de la catégorie de TVA « taux normal » (code S), mais ni l'identifiant de TVA du vendeur, "
    "ni son identifiant fiscal, ni l'identifiant de TVA de son représentant fiscal n'est indiqué.")

# Lot 4 — recommandations exactes, une par formulation.
ADVICE_LINE_ID = "Attribuez un identifiant à cette ligne, puis relancez la validation."
ADVICE_QUANTITY = "Indiquez la quantité facturée sur cette ligne, puis relancez la validation."
ADVICE_UNIT = ("Indiquez le code de l'unité de mesure de la quantité facturée sur cette ligne, puis relancez la "
               "validation.")
ADVICE_QUANTITY_AND_UNIT = ("Indiquez la quantité facturée sur cette ligne, avec le code de son unité de mesure, puis "
                            "relancez la validation.")
ADVICE_ITEM_NAME = "Indiquez le nom de l'article de cette ligne, puis relancez la validation."
ADVICE_PRICE = "Indiquez le prix net unitaire de l'article de cette ligne, puis relancez la validation."
ADVICE_ALLOWANCES = ("Vérifiez le montant de chaque remise appliquée à l'ensemble de la facture et le total des remises, "
                     "puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_ADD_ALLOWANCE = ("Ajoutez la remise appliquée à l'ensemble de la facture ou corrigez le total des remises, puis "
                        "relancez la validation.")
ADVICE_CHARGES = ("Vérifiez le montant de chaque charge appliquée à l'ensemble de la facture et le total des charges, "
                  "puis corrigez la donnée erronée. Relancez ensuite la validation.")
ADVICE_ADD_CHARGE = ("Ajoutez la charge appliquée à l'ensemble de la facture ou corrigez le total des charges, puis "
                     "relancez la validation.")
ADVICE_TOTALS = "Complétez les totaux de la facture, puis relancez la validation."
# Lot 4 — désignation d'une ligne imbriquée et messages qui reviennent dans plusieurs fixtures.
NESTED_N1 = "ligne de facture placée à l'intérieur d'un autre élément (identifiant « N1 »)"
NESTED_WITHOUT_QUANTITY = "La quantité est absente de la " + NESTED_N1 + "."
NESTED_WITHOUT_UNIT_NOR_QUANTITY = ("L'unité de mesure de la quantité n'est pas indiquée sur la " + NESTED_N1
                                    + " : la quantité elle-même est absente.")
NESTED_WITHOUT_PRICE = "Le prix net unitaire de l'article est absent de la " + NESTED_N1 + "."
NO_DOCUMENT_ALLOWANCE = "n'est pas nul, alors qu'aucune remise n'est appliquée à l'ensemble de la facture."
NO_DOCUMENT_CHARGE = "n'est pas nul, alors qu'aucune charge n'est appliquée à l'ensemble de la facture."
ONE_ALLOWANCE = "ne correspond pas au montant de la remise appliquée à l'ensemble de la facture, soit"
ONE_CHARGE = "ne correspond pas au montant de la charge appliquée à l'ensemble de la facture, soit"
BR_CO_13_ALLOWANCE_NOT_DEDUCTED = (
    "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à partir de la "
    "somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (aucune).")
ADVICE_BR_CO_13 = ("Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le "
                   "montant total hors TVA ou la donnée erronée. Relancez ensuite la validation.")

# Lot 5 — recommandations exactes, une par formulation.
ADVICE_ALLOWANCE_CATEGORY = "Indiquez le code de la catégorie de TVA de cette remise, puis relancez la validation."
ADVICE_ALLOWANCE_SCHEME = ("Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette remise, puis relancez "
                           "la validation.")
ADVICE_ALLOWANCE_REASON = "Indiquez le motif de cette remise, ou le code de ce motif, puis relancez la validation."
ADVICE_CHARGE_CATEGORY = "Indiquez le code de la catégorie de TVA de cette charge, puis relancez la validation."
ADVICE_CHARGE_SCHEME = ("Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette charge, puis relancez "
                        "la validation.")
ADVICE_CHARGE_REASON = "Indiquez le motif de cette charge, ou le code de ce motif, puis relancez la validation."
ADVICE_ACCOUNT = "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation."
# Lot 5 — désignation d'une remise ou d'une charge de niveau document, et messages qui reviennent dans plusieurs
# fixtures.
ALLOWANCE_10 = "remise appliquée à l'ensemble de la facture (10.00 EUR)"
CHARGE_15 = "charge appliquée à l'ensemble de la facture (15.00 EUR)"
ALLOWANCE_WITHOUT_CATEGORY = "La catégorie de TVA n'est pas indiquée pour la " + ALLOWANCE_10 + "."
ALLOWANCE_WITHOUT_REASON = "Le motif de la " + ALLOWANCE_10 + " n'est pas indiqué."
CHARGE_WITHOUT_CATEGORY = "La catégorie de TVA n'est pas indiquée pour la " + CHARGE_15 + "."
CHARGE_WITHOUT_REASON = "Le motif de la " + CHARGE_15 + " n'est pas indiqué."
ACCOUNT_WITHOUT_IDENTIFIER = ("Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement "
                              "(moyen de paiement n° 1).")

# fixture, règle, message exact, recommandation exacte
RULE_MESSAGES = [
    ('inv_r16_br02_numero_vide.xml', 'BR-02',
     "Le numéro de la facture n'est pas renseigné.",
     "Indiquez le numéro de la facture, puis relancez la validation."),
    ('inv_r16_br02_numero_espaces_xml.xml', 'BR-02',
     "Le numéro de la facture n'est pas renseigné.",
     "Indiquez le numéro de la facture, puis relancez la validation."),
    ('inv_r16_br04_type_absent.xml', 'BR-04',
     "Le type de document de la facture n'est pas renseigné.",
     'Indiquez le code du type de document, puis relancez la validation.'),
    ('inv_r16_br05_devise_absente.xml', 'BR-05',
     "La devise de la facture n'est pas renseignée.",
     "Indiquez le code de la devise dans laquelle la facture est établie, puis relancez la validation."),
    ('inv_r16_br06_nom_vendeur_absent.xml', 'BR-06',
     "Le nom du vendeur n'est pas renseigné.",
     'Indiquez le nom du vendeur (sa raison sociale), puis relancez la validation.'),
    ('inv_r16_br07_nom_acheteur_vide.xml', 'BR-07',
     "Le nom de l'acheteur n'est pas renseigné.",
     "Indiquez le nom de l'acheteur (sa raison sociale), puis relancez la validation."),
    ('inv_r16_br08_adresse_vendeur_absente.xml', 'BR-08',
     "L'adresse postale du vendeur est absente.",
     "Ajoutez l'adresse postale du vendeur, puis relancez la validation."),
    ('inv_r16_br09_pays_vendeur_absent.xml', 'BR-09',
     "Le pays du vendeur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse du vendeur, puis relancez la validation."),
    ('inv_r16_br10_adresse_acheteur_absente.xml', 'BR-10',
     "L'adresse postale de l'acheteur est absente.",
     "Ajoutez l'adresse postale de l'acheteur, puis relancez la validation."),
    ('inv_r16_br11_pays_acheteur_absent.xml', 'BR-11',
     "Le pays de l'acheteur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse de l'acheteur, puis relancez la validation."),
    ('inv_r16_br11_code_pays_espaces.xml', 'BR-11',
     "Le pays de l'acheteur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse de l'acheteur, puis relancez la validation."),
    # ---- Lot 2 : chaque fixture avec toutes ses violations, dans l'ordre d'exécution
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-12',
     "Le total des lignes de la facture (somme des montants nets) est absent.",
     "Ajoutez la somme des montants nets des lignes dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-CO-10',
     "Le total des lignes ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br12_somme_lignes_absente.xml', 'BR-CO-13',
     "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_brco10_montant_ligne_incoherent.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, "
     "soit 190.00 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_arrondi_refuse.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, "
     "soit 200.01 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_plusieurs_lignes_somme_arrondie.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
     "facture, soit 200.01 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco10_ligne_imbriquee_non_comptee.xml', 'BR-CO-10',
     "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
     "facture, dont 1 placée à l'intérieur d'un autre élément, soit 250.00 EUR.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-13',
     "Le montant total hors TVA de la facture est absent.",
     "Ajoutez le montant total hors TVA dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-CO-13',
     "Le montant total hors TVA ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br13_total_ht_absent.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : le montant total hors TVA est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-14',
     "Le montant total TTC de la facture est absent.",
     "Ajoutez le montant total TTC (TVA comprise) dans les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : il est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_br14_total_ttc_absent.xml', 'BR-CO-16',
     "Le montant à payer ne peut pas être vérifié : le montant total TTC est absent.",
     "Complétez les totaux de la facture, puis relancez la validation."),
    ('inv_r16_brco13_remise_non_deduite.xml', 'BR-CO-13',
     "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à partir de la "
     "somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (aucune).",
     "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
     "hors TVA ou la donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco13_arrondi_refuse.xml', 'BR-CO-13',
     "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (200.01) à partir de la "
     "somme des lignes (200.00), diminuée des remises (aucune) et augmentée des charges (0.005).",
     "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant total "
     "hors TVA ou la donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_tva_incoherente.xml', 'BR-CO-15',
     "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté de la TVA "
     "(50.00), soit 250.00.",
     "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
     "donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_arrondi_refuse.xml', 'BR-CO-15',
     "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté de la TVA "
     "(40.005), soit 240.01.",
     "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC ou la "
     "donnée erronée. Relancez ensuite la validation."),
    ('inv_r16_brco15_deux_totaux_tva_meme_devise.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : 2 montants totaux de TVA sont exprimés dans la devise de "
     "la facture (EUR), alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise de la facture, puis relancez la validation."),
    ('inv_r16_brco15_aucun_total_tva_dans_la_devise.xml', 'BR-CO-15',
     "Le montant total TTC ne peut pas être vérifié : aucun montant total de TVA n'est exprimé dans la devise de "
     "la facture (EUR), alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise de la facture, puis relancez la validation."),
    ('inv_r16_brco16_montant_a_payer_incoherent.xml', 'BR-CO-16',
     "Le montant à payer indiqué (250.00 EUR) ne correspond pas au montant total TTC (240.00 EUR), alors "
     "qu'aucun montant déjà payé ni arrondi n'est indiqué.",
     "Vérifiez le montant total TTC et le montant à payer, puis corrigez la donnée erronée. Si un règlement a "
     "déjà été reçu, indiquez le montant déjà payé. Relancez ensuite la validation."),
    ('inv_r16_brco16_acompte_non_deduit.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
     "déjà payé (100.00 EUR), soit 140.00 EUR.",
     "Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la donnée "
     "erronée. Relancez ensuite la validation."),
    ('inv_r16_brco16_centime_refuse.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
     "déjà payé (0.006 EUR), soit 239.99 EUR.",
     "Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la donnée "
     "erronée. Relancez ensuite la validation."),
    ('inv_r16_brco16_arrondi_non_retire.xml', 'BR-CO-16',
     "Le montant à payer indiqué (240.00 EUR), une fois l'arrondi (0.05 EUR) retiré, s'établit à 239.95 EUR et "
     "ne correspond pas au montant total TTC (240.00 EUR).",
     "Vérifiez le montant total TTC et l'arrondi, puis corrigez le montant à payer ou la donnée erronée. "
     "Relancez ensuite la validation."),
    ('inv_r16_brco16_acompte_et_arrondi_incoherents.xml', 'BR-CO-16',
     "Le montant à payer indiqué (141.05 EUR), une fois l'arrondi (0.05 EUR) retiré, s'établit à 141.00 EUR et "
     "ne correspond pas au total TTC (240.00 EUR) diminué du montant déjà payé (100.00 EUR), soit 140.00 EUR.",
     "Vérifiez le montant total TTC, le montant déjà payé et l'arrondi, puis corrigez le montant à payer ou la "
     "donnée erronée. Relancez ensuite la validation."),
    # ---- Lot 3 : violations que les règles du lot 3 ajoutent à des fixtures des lots précédents (à la suite
    # de celles déjà listées plus haut pour la même fixture, dans l'ordre d'exécution)
    ('inv_r16_brco10_montant_ligne_incoherent.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (200.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 190.00 EUR (somme des lignes : 190.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brco10_ligne_imbriquee_comptee.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (200.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 150.00 EUR (somme des lignes : 150.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brco15_tva_incoherente.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (50.00 EUR) ne correspond pas au montant de TVA de sa ventilation, soit "
     "40.00 EUR.", ADVICE_TOTAL),
    ('inv_r16_brco15_arrondi_accepte.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (40.004 EUR) ne correspond pas au montant de TVA de sa ventilation, soit "
     "40.00 EUR.", ADVICE_TOTAL),
    ('inv_r16_brco15_arrondi_refuse.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (40.005 EUR) ne correspond pas au montant de TVA de sa ventilation, soit "
     "40.00 EUR.", ADVICE_TOTAL),
    # ---- Lot 3 : chaque fixture avec toutes ses violations, dans l'ordre d'exécution
    ('inv_r16_br45_base_imposable_absente.xml', 'BR-45',
     "La base imposable est absente de la ventilation de TVA n° 2.", ADVICE_BASE),
    ('inv_r16_br45_base_absente_taux_normal.xml', 'BR-45',
     "La base imposable est absente de la ventilation de TVA n° 1.", ADVICE_BASE),
    ('inv_r16_br45_base_absente_taux_normal.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente.",
     ADVICE_COMPLETE),
    ('inv_r16_br45_base_absente_taux_normal.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 ne peut pas être vérifiée : elle est absente.", ADVICE_COMPLETE),
    ('inv_r16_br45_base_absente_taux_normal.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente.",
     ADVICE_COMPLETE),
    ('inv_r16_br45_ventilation_de_ligne_sans_base.xml', 'BR-45',
     "La base imposable est absente de la ventilation de TVA n° 1 de la ligne de facture n° 1.", ADVICE_BASE),
    ('inv_r16_br47_code_categorie_absent.xml', 'BR-47',
     "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA n° 2.", ADVICE_CATEGORY),
    ('inv_r16_br47_br48_regime_non_tva.xml', 'BR-47',
     "La ventilation de TVA n° 2 n'est pas rattachée au régime de la TVA.", ADVICE_SCHEME),
    ('inv_r16_br47_br48_regime_non_tva.xml', 'BR-48',
     "La ventilation de TVA n° 2 n'est pas rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.",
     ADVICE_SCHEME),
    ('inv_r16_br48_taux_absent.xml', 'BR-48',
     "Le taux de TVA est absent de la ventilation de TVA n° 2.", ADVICE_RATE),
    ('inv_r16_brco18_ventilation_absente.xml', 'BR-CO-18', NO_BREAKDOWN, ADVICE_NO_BREAKDOWN),
    ('inv_r16_brco18_ventilation_absente.xml', 'BR-S-01', STANDARD_WITHOUT_BREAKDOWN, ADVICE_ADD_STANDARD),
    ('inv_r16_brco18_ventilation_absente_article_exonere.xml', 'BR-CO-18', NO_BREAKDOWN, ADVICE_NO_BREAKDOWN),
    ('inv_r16_brco18_ventilation_de_ligne_seulement.xml', 'BR-CO-18', NO_BREAKDOWN, ADVICE_NO_BREAKDOWN),
    ('inv_r16_brco14_total_tva_incoherent.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (40.00 EUR) ne correspond pas au montant de TVA de sa ventilation, soit "
     "39.50 EUR.", ADVICE_TOTAL),
    ('inv_r16_brco14_arrondi_refuse.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (40.00 EUR) ne correspond pas au montant de TVA de sa ventilation, soit "
     "40.01 EUR.", ADVICE_TOTAL),
    ('inv_r16_brco14_plusieurs_ventilations_somme_arrondie.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (30.00 EUR) ne correspond pas à la somme des montants de TVA de ses "
     "2 ventilations, soit 30.01 EUR.", ADVICE_TOTAL),
    ('inv_r16_brco14_second_total_tva_incoherent.xml', 'BR-CO-14',
     "Le montant du total de TVA n° 2 indiqué (44.00 USD) ne correspond pas au montant de TVA de sa ventilation, "
     "soit 40.00 USD.", ADVICE_TOTAL),
    ('inv_r16_brco17_marge_haute_refusee.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 (41.00 EUR) ne correspond pas à sa base imposable (200.00 EUR) "
     "multipliée par son taux (20 %), soit 40.00 EUR.", ADVICE_AMOUNT),
    ('inv_r16_brco17_marge_haute_refusee.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 (41.00) ne correspond pas à sa base imposable (200.00) multipliée "
     "par son taux (20 %), soit 40.00.", ADVICE_RECOMPUTE),
    ('inv_r16_brco17_marge_basse_refusee.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 (39.00 EUR) ne correspond pas à sa base imposable (200.00 EUR) "
     "multipliée par son taux (20 %), soit 40.00 EUR.", ADVICE_AMOUNT),
    ('inv_r16_brco17_marge_basse_refusee.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 (39.00) ne correspond pas à sa base imposable (200.00) multipliée "
     "par son taux (20 %), soit 40.00.", ADVICE_RECOMPUTE),
    ('inv_r16_brco17_taux_nul_montant_non_nul.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 (0.50 EUR) n'est pas nul, alors que son taux de TVA est de 0 %.",
     ADVICE_ZERO_RATE),
    ('inv_r16_brco17_sans_taux_montant_non_nul.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 2 (5.00 EUR) n'est pas nul, alors qu'aucun taux de TVA n'est indiqué "
     "pour cette ventilation.", ADVICE_NO_RATE),
    ('inv_r16_brco17_ventilation_de_ligne_incoherente.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 de la ligne de facture n° 1 (50.00 EUR) ne correspond pas à sa base "
     "imposable (200.00 EUR) multipliée par son taux (20 %), soit 40.00 EUR.", ADVICE_AMOUNT),
    ('inv_r16_brs01_categorie_absente_de_la_ventilation.xml', 'BR-S-01', STANDARD_WITHOUT_BREAKDOWN, ADVICE_ADD_STANDARD),
    ('inv_r16_brs01_ventilation_sans_article.xml', 'BR-S-01',
     "Le récapitulatif de TVA de la facture contient une ventilation pour la catégorie « taux normal » (code S), "
     "mais aucun article, aucune remise ni aucune charge ne relève de cette catégorie.", ADVICE_CHECK_STANDARD),
    ('inv_r16_brs01_ventilation_sans_article.xml', 'BR-S-08',
     "La ventilation n° 1 porte sur la catégorie de TVA « taux normal » (code S) au taux de 20 %, mais aucune ligne, "
     "remise ou charge de cette catégorie n'est soumise à ce taux.", ADVICE_RATES),
    ('inv_r16_brs01_charge_sans_ventilation.xml', 'BR-S-01', STANDARD_WITHOUT_BREAKDOWN, ADVICE_ADD_STANDARD),
    ('inv_r16_brs02_identifiant_tva_vendeur_absent.xml', 'BR-S-02', NO_SELLER_IDENTIFIER, ADVICE_IDENTIFIER),
    ('inv_r16_brs02_representant_fiscal_hors_regime_tva.xml', 'BR-S-02', NO_SELLER_IDENTIFIER, ADVICE_IDENTIFIER),
    ('inv_r16_brs02_regime_fiscal_vendeur_sans_identifiant.xml', 'BR-S-02', NO_SELLER_IDENTIFIER, ADVICE_IDENTIFIER),
    ('inv_r16_brs02_categorie_article_hors_regime_tva.xml', 'BR-S-02',
     "Des articles relèvent de la catégorie de TVA « taux normal » (code S), mais aucun n'est rattaché au régime de "
     "la TVA.", ADVICE_ITEM_SCHEME),
    ('inv_r16_brs08_base_incoherente.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (203.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 200.00 EUR (somme des lignes : 200.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brs08_marge_haute_refusee.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (201.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 200.00 EUR (somme des lignes : 200.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brs08_marge_basse_refusee.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (199.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 200.00 EUR (somme des lignes : 200.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brs08_plusieurs_taux_base_incoherente.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (105.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 100.00 EUR (somme des lignes : 100.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brs08_taux_sans_ligne.xml', 'BR-S-08',
     "La ventilation n° 1 porte sur la catégorie de TVA « taux normal » (code S) au taux de 10 %, mais aucune ligne, "
     "remise ou charge de cette catégorie n'est soumise à ce taux.", ADVICE_RATES),
    ('inv_r16_brs08_remise_non_deduite.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (200.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 190.00 EUR (somme des lignes : 200.00 EUR, remises : 10.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_brs09_montant_tva_incoherent.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 (50.00 EUR) ne correspond pas à sa base imposable (200.00 EUR) "
     "multipliée par son taux (20 %), soit 40.00 EUR.", ADVICE_AMOUNT),
    ('inv_r16_brs09_montant_tva_incoherent.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 (50.00) ne correspond pas à sa base imposable (200.00) multipliée "
     "par son taux (20 %), soit 40.00.", ADVICE_RECOMPUTE),
    ('inv_r16_brs09_taux_arrondi_a_zero.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 (0.40) ne correspond pas à sa base imposable (1000.00) multipliée "
     "par son taux (0.4 %), soit 4.00.", ADVICE_RECOMPUTE),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-45',
     "La base imposable est absente de la ventilation de TVA n° 2.", ADVICE_BASE),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-47',
     "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA n° 2.", ADVICE_CATEGORY),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-48',
     "Le taux de TVA est absent de la ventilation de TVA n° 2.", ADVICE_RATE),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-CO-14',
     "Le montant total de TVA indiqué (40.00 EUR) ne correspond pas à la somme des montants de TVA de ses "
     "2 ventilations, soit 50.00 EUR.", ADVICE_TOTAL),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-CO-17',
     "Le montant de TVA de la ventilation n° 1 (50.00 EUR) ne correspond pas à sa base imposable (203.00 EUR) "
     "multipliée par son taux (20 %), soit 40.60 EUR.", ADVICE_AMOUNT),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-S-02', NO_SELLER_IDENTIFIER, ADVICE_IDENTIFIER),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-S-08',
     "La base imposable de la ventilation n° 1 (203.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
     "ce taux, soit 200.00 EUR (somme des lignes : 200.00 EUR).", ADVICE_TAXABLE),
    ('inv_r16_lot3_erreurs_multiples.xml', 'BR-S-09',
     "Le montant de TVA de la ventilation n° 1 (50.00) ne correspond pas à sa base imposable (203.00) multipliée "
     "par son taux (20 %), soit 40.60.", ADVICE_RECOMPUTE),
    # ---- Lot 4 : violations que les règles du lot 4 ajoutent à des fixtures des lots précédents (à la suite de
    # celles déjà listées plus haut pour la même fixture, dans l'ordre d'exécution). Les deux fixtures à ligne
    # imbriquée : cette ligne n'a ni quantité ni prix. Les trois fixtures du total hors TVA : un total de remises
    # ou de charges y est déclaré sans aucune remise ni charge appliquée à l'ensemble de la facture.
    ('inv_r16_brco10_ligne_imbriquee_comptee.xml', 'BR-22', NESTED_WITHOUT_QUANTITY, ADVICE_QUANTITY),
    ('inv_r16_brco10_ligne_imbriquee_comptee.xml', 'BR-23', NESTED_WITHOUT_UNIT_NOR_QUANTITY, ADVICE_QUANTITY_AND_UNIT),
    ('inv_r16_brco10_ligne_imbriquee_comptee.xml', 'BR-26', NESTED_WITHOUT_PRICE, ADVICE_PRICE),
    ('inv_r16_brco10_ligne_imbriquee_non_comptee.xml', 'BR-22', NESTED_WITHOUT_QUANTITY, ADVICE_QUANTITY),
    ('inv_r16_brco10_ligne_imbriquee_non_comptee.xml', 'BR-23', NESTED_WITHOUT_UNIT_NOR_QUANTITY,
     ADVICE_QUANTITY_AND_UNIT),
    ('inv_r16_brco10_ligne_imbriquee_non_comptee.xml', 'BR-26', NESTED_WITHOUT_PRICE, ADVICE_PRICE),
    ('inv_r16_brco13_remise_non_deduite.xml', 'BR-CO-11',
     "Le total des remises indiqué (10.00 EUR) " + NO_DOCUMENT_ALLOWANCE, ADVICE_ADD_ALLOWANCE),
    ('inv_r16_brco13_arrondi_accepte.xml', 'BR-CO-12',
     "Le total des charges indiqué (0.004 EUR) " + NO_DOCUMENT_CHARGE, ADVICE_ADD_CHARGE),
    ('inv_r16_brco13_arrondi_refuse.xml', 'BR-CO-12',
     "Le total des charges indiqué (0.005 EUR) " + NO_DOCUMENT_CHARGE, ADVICE_ADD_CHARGE),
    # ---- Lot 4 : chaque fixture avec toutes ses violations, dans l'ordre d'exécution
    ('inv_r16_br21_identifiant_ligne_vide.xml', 'BR-21',
     "La ligne de facture n° 1 n'a pas d'identifiant.", ADVICE_LINE_ID),
    ('inv_r16_br21_identifiant_ligne_espaces_xml.xml', 'BR-21',
     "La ligne de facture n° 1 n'a pas d'identifiant.", ADVICE_LINE_ID),
    ('inv_r16_br21_deuxieme_ligne_sans_identifiant.xml', 'BR-21',
     "La ligne de facture n° 2 n'a pas d'identifiant.", ADVICE_LINE_ID),
    ('inv_r16_br21_ligne_imbriquee_sans_identifiant.xml', 'BR-21',
     "La ligne de facture placée à l'intérieur d'un autre élément n'a pas d'identifiant.", ADVICE_LINE_ID),
    ('inv_r16_br22_quantite_absente.xml', 'BR-22',
     "La quantité est absente de la ligne de facture n° 1.", ADVICE_QUANTITY),
    ('inv_r16_br22_quantite_absente.xml', 'BR-23',
     "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 1 : la quantité elle-même est "
     "absente.", ADVICE_QUANTITY_AND_UNIT),
    ('inv_r16_br22_deuxieme_ligne_sans_quantite.xml', 'BR-22',
     "La quantité est absente de la ligne de facture n° 2.", ADVICE_QUANTITY),
    ('inv_r16_br22_deuxieme_ligne_sans_quantite.xml', 'BR-23',
     "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 2 : la quantité elle-même est "
     "absente.", ADVICE_QUANTITY_AND_UNIT),
    ('inv_r16_br23_unite_absente.xml', 'BR-23',
     "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 1.", ADVICE_UNIT),
    ('inv_r16_br23_ligne_imbriquee_sans_unite.xml', 'BR-23',
     "L'unité de mesure de la quantité n'est pas indiquée sur la " + NESTED_N1 + ".", ADVICE_UNIT),
    ('inv_r16_br25_nom_article_absent.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1.", ADVICE_ITEM_NAME),
    ('inv_r16_br25_nom_article_vide.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1.", ADVICE_ITEM_NAME),
    ('inv_r16_br25_premiere_ligne_sans_nom.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1.", ADVICE_ITEM_NAME),
    ('inv_r16_br25_deux_lignes_imbriquees_une_sans_nom.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la 2e ligne de facture placée à l'intérieur d'un autre élément "
     "(identifiant « N2 »).", ADVICE_ITEM_NAME),
    ('inv_r16_br26_prix_absent.xml', 'BR-26',
     "Le prix net unitaire de l'article est absent de la ligne de facture n° 1.", ADVICE_PRICE),
    ('inv_r16_br26_ligne_imbriquee_sans_prix.xml', 'BR-26', NESTED_WITHOUT_PRICE, ADVICE_PRICE),
    ('inv_r16_brco11_total_remises_incoherent.xml', 'BR-CO-11',
     "Le total des remises indiqué (12.00 EUR) " + ONE_ALLOWANCE + " 10.00 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_brco11_arrondi_refuse.xml', 'BR-CO-11',
     "Le total des remises indiqué (10.00 EUR) " + ONE_ALLOWANCE + " 10.01 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_brco11_total_absent_avec_remise.xml', 'BR-CO-11',
     "Le total des remises ne peut pas être vérifié : il est absent, alors qu'une remise est appliquée à "
     "l'ensemble de la facture.", ADVICE_TOTALS),
    ('inv_r16_brco11_total_sans_remise_de_niveau_document.xml', 'BR-CO-11',
     "Le total des remises indiqué (10.00 EUR) " + NO_DOCUMENT_ALLOWANCE, ADVICE_ADD_ALLOWANCE),
    ('inv_r16_brco11_plusieurs_remises_somme_arrondie.xml', 'BR-CO-11',
     "Le total des remises indiqué (10.00 EUR) ne correspond pas à la somme des montants des 2 remises appliquées "
     "à l'ensemble de la facture, soit 10.01 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_brco11_indicateur_numerique_total_incoherent.xml', 'BR-CO-11',
     "Le total des remises indiqué (12.00 EUR) " + ONE_ALLOWANCE + " 10.00 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_brco11_total_exact_remise_non_deduite.xml', 'BR-CO-13', BR_CO_13_ALLOWANCE_NOT_DEDUCTED, ADVICE_BR_CO_13),
    ('inv_r16_brco12_total_charges_incoherent.xml', 'BR-CO-12',
     "Le total des charges indiqué (17.00 EUR) " + ONE_CHARGE + " 15.00 EUR.", ADVICE_CHARGES),
    ('inv_r16_brco12_arrondi_refuse.xml', 'BR-CO-12',
     "Le total des charges indiqué (15.00 EUR) " + ONE_CHARGE + " 15.01 EUR.", ADVICE_CHARGES),
    ('inv_r16_brco12_total_absent_avec_charge.xml', 'BR-CO-12',
     "Le total des charges ne peut pas être vérifié : il est absent, alors qu'une charge est appliquée à "
     "l'ensemble de la facture.", ADVICE_TOTALS),
    ('inv_r16_brco12_indicateur_numerique_total_incoherent.xml', 'BR-CO-12',
     "Le total des charges indiqué (17.00 EUR) " + ONE_CHARGE + " 15.00 EUR.", ADVICE_CHARGES),
    ('inv_r16_brco11_brco12_totaux_inverses.xml', 'BR-CO-11',
     "Le total des remises indiqué (15.00 EUR) " + ONE_ALLOWANCE + " 10.00 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_brco11_brco12_totaux_inverses.xml', 'BR-CO-12',
     "Le total des charges indiqué (10.00 EUR) " + ONE_CHARGE + " 15.00 EUR.", ADVICE_CHARGES),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-21',
     "La ligne de facture n° 1 n'a pas d'identifiant.", ADVICE_LINE_ID),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-22',
     "La quantité est absente de la ligne de facture n° 1.", ADVICE_QUANTITY),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-23',
     "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 1 : la quantité elle-même est "
     "absente.", ADVICE_QUANTITY_AND_UNIT),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-25',
     "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1.", ADVICE_ITEM_NAME),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-26',
     "Le prix net unitaire de l'article est absent de la ligne de facture n° 1.", ADVICE_PRICE),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-CO-11',
     "Le total des remises indiqué (12.00 EUR) " + ONE_ALLOWANCE + " 10.00 EUR.", ADVICE_ALLOWANCES),
    ('inv_r16_lot4_erreurs_multiples.xml', 'BR-CO-12',
     "Le total des charges indiqué (17.00 EUR) " + ONE_CHARGE + " 15.00 EUR.", ADVICE_CHARGES),
    # ---- Lot 5
    ('inv_r16_br32_categorie_tva_absente.xml', 'BR-32', ALLOWANCE_WITHOUT_CATEGORY, ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_br32_code_categorie_absent.xml', 'BR-32', ALLOWANCE_WITHOUT_CATEGORY, ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_br32_regime_non_tva.xml', 'BR-32',
     "La catégorie de TVA de la remise appliquée à l'ensemble de la facture (10.00 EUR) n'est pas rattachée au "
     "régime de la TVA.", ADVICE_ALLOWANCE_SCHEME),
    ('inv_r16_br32_deux_categories_code_hors_regime_tva.xml', 'BR-32', ALLOWANCE_WITHOUT_CATEGORY,
     ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_br32_indicateur_numerique.xml', 'BR-32', ALLOWANCE_WITHOUT_CATEGORY, ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_br32_deuxieme_remise_sans_categorie.xml', 'BR-32',
     "La catégorie de TVA n'est pas indiquée pour la 2e remise appliquée à l'ensemble de la facture (4.00 EUR).",
     ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_br33_motif_absent.xml', 'BR-33', ALLOWANCE_WITHOUT_REASON, ADVICE_ALLOWANCE_REASON),
    ('inv_r16_br33_deuxieme_remise_sans_motif.xml', 'BR-33',
     "Le motif de la 2e remise appliquée à l'ensemble de la facture (4.00 EUR) n'est pas indiqué.",
     ADVICE_ALLOWANCE_REASON),
    ('inv_r16_br33_indicateur_numerique.xml', 'BR-33', ALLOWANCE_WITHOUT_REASON, ADVICE_ALLOWANCE_REASON),
    ('inv_r16_br37_categorie_tva_absente.xml', 'BR-37', CHARGE_WITHOUT_CATEGORY, ADVICE_CHARGE_CATEGORY),
    ('inv_r16_br37_code_categorie_absent.xml', 'BR-37', CHARGE_WITHOUT_CATEGORY, ADVICE_CHARGE_CATEGORY),
    ('inv_r16_br37_regime_non_tva.xml', 'BR-37',
     "La catégorie de TVA de la charge appliquée à l'ensemble de la facture (15.00 EUR) n'est pas rattachée au "
     "régime de la TVA.", ADVICE_CHARGE_SCHEME),
    ('inv_r16_br37_indicateur_numerique.xml', 'BR-37', CHARGE_WITHOUT_CATEGORY, ADVICE_CHARGE_CATEGORY),
    ('inv_r16_br37_deuxieme_charge_sans_categorie.xml', 'BR-37',
     "La catégorie de TVA n'est pas indiquée pour la 2e charge appliquée à l'ensemble de la facture (6.00 EUR).",
     ADVICE_CHARGE_CATEGORY),
    ('inv_r16_br38_motif_absent.xml', 'BR-38', CHARGE_WITHOUT_REASON, ADVICE_CHARGE_REASON),
    ('inv_r16_br38_deuxieme_charge_sans_motif.xml', 'BR-38',
     "Le motif de la 2e charge appliquée à l'ensemble de la facture (6.00 EUR) n'est pas indiqué.",
     ADVICE_CHARGE_REASON),
    ('inv_r16_br38_indicateur_numerique.xml', 'BR-38', CHARGE_WITHOUT_REASON, ADVICE_CHARGE_REASON),
    ('inv_r16_br33_br37_remise_sans_motif_charge_sans_categorie.xml', 'BR-33', ALLOWANCE_WITHOUT_REASON,
     ADVICE_ALLOWANCE_REASON),
    ('inv_r16_br33_br37_remise_sans_motif_charge_sans_categorie.xml', 'BR-37', CHARGE_WITHOUT_CATEGORY,
     ADVICE_CHARGE_CATEGORY),
    ('inv_r16_br50_compte_sans_identifiant.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
    ('inv_r16_br50_identifiant_vide.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
    ('inv_r16_br50_identifiant_espaces_xml.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
    ('inv_r16_br50_code_58_compte_sans_identifiant.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
    ('inv_r16_br50_deuxieme_moyen_sans_identifiant.xml', 'BR-50',
     "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 2).",
     ADVICE_ACCOUNT),
    ('inv_r16_br50_moyen_de_paiement_imbrique.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
    ('inv_r16_lot5_erreurs_multiples.xml', 'BR-32', ALLOWANCE_WITHOUT_CATEGORY, ADVICE_ALLOWANCE_CATEGORY),
    ('inv_r16_lot5_erreurs_multiples.xml', 'BR-33', ALLOWANCE_WITHOUT_REASON, ADVICE_ALLOWANCE_REASON),
    ('inv_r16_lot5_erreurs_multiples.xml', 'BR-37', CHARGE_WITHOUT_CATEGORY, ADVICE_CHARGE_CATEGORY),
    ('inv_r16_lot5_erreurs_multiples.xml', 'BR-38', CHARGE_WITHOUT_REASON, ADVICE_CHARGE_REASON),
    ('inv_r16_lot5_erreurs_multiples.xml', 'BR-50', ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT),
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in inv_rules.IMPLEMENTATIONS)
CHECKS = {rule_id: function for _impl, rule_id, _cov, function in inv_rules.IMPLEMENTATIONS}
# Règles du lot 2 communes à l'avoir et à la facture (BR-CO-16 n'est livrée que pour la facture).
LOT2_COMMON_RULES = ("BR-12", "BR-13", "BR-14", "BR-CO-13", "BR-CO-15")
# Règles du lot 3 communes à l'avoir et à la facture (les six autres ne sont livrées que pour la facture).
LOT3_COMMON_RULES = ("BR-45", "BR-47", "BR-48", "BR-S-09")
LOT3_RULES = ("BR-45", "BR-47", "BR-48", "BR-CO-18", "BR-CO-14", "BR-CO-17", "BR-S-01", "BR-S-02", "BR-S-08", "BR-S-09")
LOT4_RULES = ("BR-21", "BR-22", "BR-23", "BR-25", "BR-26", "BR-CO-11", "BR-CO-12")
# Règles de ligne du lot 4 communes à l'avoir et à la facture (BR-23, BR-CO-11 et BR-CO-12 ne sont livrées que
# pour la facture).
# BR-24, interceptée par le contrôle de structure pour une facture, n'est pas livrée : elle reste propre à l'avoir.
LOT4_COMMON_RULES = ("BR-21", "BR-22", "BR-25", "BR-26")
# Lot 5 : BR-50 est commune à l'avoir et à la facture ; BR-32, BR-33, BR-37 et BR-38 ne sont livrées que pour la
# facture. BR-31 et BR-36, interceptées par le contrôle de structure, ne sont pas livrées.
LOT5_RULES = ("BR-32", "BR-33", "BR-37", "BR-38", "BR-50")
# Fautes d'accord ou d'élision qu'une substitution mécanique du nom du document pourrait produire.
_AGREEMENT_SLIPS = ("de le ", "de l'facture", "l'facture", "le facture", "du facture", "la avoir", "de la avoir",
                    "est établi,", "est établi.", "facture n'est pas renseignés")
# « La facture est absent » : accord fautif lorsque la facture est le sujet. Lorsqu'elle complète un
# nom masculin (« Le montant total TTC de la facture est absent. »), l'accord au masculin est correct.
_MASCULINE_AFTER_INVOICE_SUBJECT = re.compile(r"(?<!de )\b[Ll]a facture est absent\b(?!e)")


def _run(name, tmp_path, **kwargs):
    return validate_document(str(FIX / name), output_dir=str(tmp_path), **kwargs)


def _business(report):
    return [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]


def assert_reads_like_plain_french_for_an_invoice(text, *, context=""):
    assert_reads_like_plain_french(text, context=context)
    assert "/ubl:" not in text and "avoir" not in text, (context, text)
    for slip in _AGREEMENT_SLIPS:
        assert slip not in text, (context, slip, text)
    assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(text) is None, (context, text)


def test_the_agreement_check_still_catches_a_masculine_agreement_with_the_invoice():
    for wrong in ("La facture est absent.", "Dans ce cas, la facture est absent."):
        assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(wrong) is not None, wrong
    for right in ("Le montant total TTC de la facture est absent.", "La facture est absente.",
                  "Le total des lignes de la facture (somme des montants nets) est absent."):
        assert _MASCULINE_AFTER_INVOICE_SUBJECT.search(right) is None, right


# ============================================================
# Les 38 règles : message et recommandation exacts, par le vrai pipeline
# ============================================================

def test_the_table_covers_every_delivered_rule():
    assert {rule for _fixture, rule, _m, _r in RULE_MESSAGES} == set(DELIVERED_RULES)
    # 38 règles depuis le lot 5 (33 jusqu'au lot 4) : les cinq règles du lot 5 suivent celles du lot 4.
    assert len(DELIVERED_RULES) == 38 and DELIVERED_RULES[16:26] == LOT3_RULES and DELIVERED_RULES[26:33] == LOT4_RULES
    assert DELIVERED_RULES[33:] == LOT5_RULES
    assert "BR-24" not in DELIVERED_RULES                        # interceptée par le contrôle de structure
    assert "BR-31" not in DELIVERED_RULES and "BR-36" not in DELIVERED_RULES     # de même (lot 5)


@pytest.mark.parametrize("fixture, rule_id, message, recommendation", RULE_MESSAGES,
                         ids=[f"{rule}:{fixture[8:-4]}" for fixture, rule, _m, _r in RULE_MESSAGES])
def test_rule_message_and_recommendation_are_exact(tmp_path, fixture, rule_id, message, recommendation):
    report = _run(fixture, tmp_path).report
    # Le rapport contient exactement les anomalies que la table donne pour cette fixture, dans
    # l'ordre : une seule pour les fixtures du lot 1, plusieurs lorsqu'un total est absent (lot 2).
    expected = [(rule, text, advice) for name, rule, text, advice in RULE_MESSAGES if name == fixture]
    entries = _business(report)
    assert [(e["regle"], e["message"], e["recommandation"]) for e in entries] == expected
    (entry,) = [e for e in entries if e["regle"] == rule_id]       # un seul message par règle
    assert (entry["message"], entry["recommandation"]) == (message, recommendation)
    assert_reads_like_plain_french_for_an_invoice(message, context=rule_id)
    assert_reads_like_plain_french_for_an_invoice(recommendation, context=rule_id)
    # Le message dit ce qui ne va pas, la recommandation dit quoi faire. Lot 3 : deux recommandations reprises
    # telles quelles du registre de l'avoir ajoutent une fin (« … dispense de taux. », BR-48) et un verbe
    # (« Recalculez », BR-S-09) à ceux des lots 1 et 2.
    assert recommendation.endswith((", puis relancez la validation.", " Relancez ensuite la validation.",
                                    " (code O) dispense de taux."))
    # Lot 4 : « Attribuez », verbe de la recommandation de BR-21 reprise telle quelle du registre de l'avoir.
    assert recommendation.startswith(("Indiquez ", "Ajoutez ", "Renseignez ", "Vérifiez ", "Complétez ",
                                      "Faites figurer ", "Recalculez ", "Attribuez "))
    assert recommendation.startswith("Attribuez ") == (recommendation == ADVICE_LINE_ID)
    assert (recommendation.endswith(" dispense de taux.")) == (recommendation == ADVICE_RATE)
    assert recommendation.startswith("Recalculez ") == (recommendation == ADVICE_RECOMPUTE)
    assert message != recommendation
    # Détails techniques publiés à part, complets.
    assert entry["code"] == "REJ_SEMAN" and entry["champ_bt"].startswith(("BT-", "BG-"))
    assert entry["nom_champ"] and entry["balise_xml"].startswith("/ubl:Invoice")
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert entry in written["erreurs"]                           # texte réellement sérialisé


def test_recommendations_of_the_calculation_rules_never_state_the_value_to_enter():
    """Une recommandation dit quoi vérifier ; elle ne contient aucun montant
    (le montant calculé figure dans le message, pas dans la consigne)."""
    checked = set()
    for _fixture, rule_id, _message, recommendation in RULE_MESSAGES:
        # Lot 3 : même exigence pour les règles de la TVA au taux normal (BR-S-…) et pour les ventilations.
        if rule_id.startswith(("BR-CO-", "BR-S-")) or rule_id in LOT3_RULES:
            assert not any(character.isdigit() for character in recommendation), (rule_id, recommendation)
            checked.add(rule_id)
    assert checked == {"BR-CO-10", "BR-CO-13", "BR-CO-15", "BR-CO-16"} | set(LOT3_RULES) | {"BR-CO-11", "BR-CO-12"}


def test_every_business_message_of_the_corpus_reads_like_plain_french(tmp_path):
    """Toutes les fixtures du catalogue qui déclarent une violation : aucun
    message ni recommandation ne contient d'artefact, aucun n'est dupliqué dans
    un rapport, et chaque texte est l'un de ceux de la table."""
    table = {(rule, message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}
    seen = set()
    with (FIX / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        fixtures = [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]
    # 12 du lot 1, 21 du lot 2, 34 du lot 3. Jusqu'au lot 2 : 31 (12 + 19) ; deux fixtures du lot 2 sans
    # violation jusque-là en reçoivent une d'une règle du lot 3 (ligne imbriquée comptée : BR-S-08 ;
    # total TTC arrondi accepté : BR-CO-14).
    # Lot 4 : 27 fixtures du lot, et une fixture du lot 2 sans violation jusque-là (total hors TVA arrondi
    # accepté) qui en reçoit une de BR-CO-12 : 67 + 27 + 1.
    # Lot 5 : 25 fixtures du lot déclarent une violation ; aucune fixture des lots précédents n'en reçoit de
    # nouvelle : 95 + 25.
    assert len(fixtures) == 120
    for name in fixtures:
        entries = _business(_run(name, tmp_path / name).report)
        assert entries, name
        texts = [(e["regle"], e["message"]) for e in entries]
        assert len(texts) == len(set(texts)), name                # aucune violation affichée deux fois
        for entry in entries:
            assert_reads_like_plain_french_for_an_invoice(entry["message"], context=name)
            assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=name)
            assert (entry["regle"], entry["message"], entry["recommandation"]) in table, name
            seen.add(entry["regle"])
    assert seen == set(DELIVERED_RULES)                           # les 38 règles sont passées par le critère


def test_common_rules_say_the_same_thing_as_for_the_credit_note_with_the_invoice_named():
    """Pour les règles communes, la phrase de la facture est celle de l'avoir où
    « l'avoir » devient « la facture » ; seul l'accord de BR-05 diffère."""
    credit_note = {rule: (message, recommendation)
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES}
    invoice = {rule: (message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}

    def named(text):
        return text.replace("de l'avoir", "de la facture").replace("l'avoir", "la facture")

    for rule_id in ("BR-02", "BR-04", "BR-06", "BR-07", "BR-08", "BR-09", "BR-10"):
        assert invoice[rule_id] == (named(credit_note[rule_id][0]), named(credit_note[rule_id][1])), rule_id
    message, recommendation = credit_note["BR-05"]
    assert invoice["BR-05"] == (named(message), named(recommendation).replace("est établi,", "est établie,"))
    # BR-11 : pendant de BR-09 pour l'acheteur.
    assert invoice["BR-11"] == (invoice["BR-09"][0].replace("du vendeur", "de l'acheteur"),
                                invoice["BR-09"][1].replace("du vendeur", "de l'acheteur"))


def test_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot1_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-04", "Le type de document de la facture n'est pas renseigné."),
        ("BR-05", "La devise de la facture n'est pas renseignée."),
        ("BR-07", "Le nom de l'acheteur n'est pas renseigné."),
        ("BR-08", "L'adresse postale du vendeur est absente."),
        ("BR-11", "Le pays de l'acheteur n'est pas renseigné dans son adresse."),
    ]
    assert len({e["recommandation"] for e in entries}) == 5


def test_lot_2_common_rules_say_the_same_thing_as_for_the_credit_note_with_the_invoice_named():
    """Totaux et calculs communs : mêmes gabarits que pour l'avoir. Toute
    recommandation de la facture est celle de l'avoir où « l'avoir » devient
    « la facture » ; lorsque les montants des deux fixtures sont les mêmes, le
    message l'est aussi."""
    def named(text):
        return text.replace("de l'avoir", "de la facture").replace("l'avoir", "la facture")

    credit_note = {(rule, named(message), named(recommendation))
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES if rule in LOT2_COMMON_RULES}
    credit_note_advice = {(rule, recommendation) for rule, _message, recommendation in credit_note}
    invoice = {(rule, message, recommendation)
               for _fixture, rule, message, recommendation in RULE_MESSAGES if rule in LOT2_COMMON_RULES}
    assert {rule for rule, _m, _r in invoice} == set(LOT2_COMMON_RULES)
    for rule, _message, recommendation in invoice:
        assert (rule, recommendation) in credit_note_advice, (rule, recommendation)
    # Phrases identiques d'un type de document à l'autre (au nom du document près).
    identical = invoice & credit_note
    assert {(rule, message) for rule, message, _r in identical} == {
        ("BR-12", "Le total des lignes de la facture (somme des montants nets) est absent."),
        ("BR-13", "Le montant total hors TVA de la facture est absent."),
        ("BR-14", "Le montant total TTC de la facture est absent."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : il est absent."),
        ("BR-CO-13", "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (190.00) à "
                     "partir de la somme des lignes (200.00), diminuée des remises (10.00) et augmentée des "
                     "charges (aucune)."),
        ("BR-CO-15", "Le montant total TTC ne peut pas être vérifié : il est absent."),
        ("BR-CO-15", "Le montant total TTC ne peut pas être vérifié : 2 montants totaux de TVA sont exprimés dans "
                     "la devise de la facture (EUR), alors qu'un seul est attendu."),
    }


def test_lot_2_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot2_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-12", "Le total des lignes de la facture (somme des montants nets) est absent."),
        ("BR-CO-10", "Le total des lignes ne peut pas être vérifié : il est absent."),
        ("BR-CO-13", "Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente."),
        ("BR-CO-15", "Le montant total TTC indiqué (240.00) ne correspond pas au total hors TVA (200.00) augmenté "
                     "de la TVA (50.00), soit 250.00."),
        ("BR-CO-16", "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué "
                     "du montant déjà payé (100.00 EUR), soit 140.00 EUR."),
        # Lot 3 : le montant total de TVA de cette fixture (50.00) ne correspond pas non plus à sa ventilation.
        ("BR-CO-14", "Le montant total de TVA indiqué (50.00 EUR) ne correspond pas au montant de TVA de sa "
                     "ventilation, soit 40.00 EUR."),
    ]
    assert len({e["message"] for e in entries}) == 6              # 5 jusqu'au lot 2
    # Les deux calculs privés de la somme des lignes donnent la même consigne (compléter les totaux).
    assert [e["recommandation"] for e in entries].count(
        "Complétez les totaux de la facture, puis relancez la validation.") == 2
    assert len({e["recommandation"] for e in entries}) == 5      # 4 jusqu'au lot 2
    for entry in entries:
        assert_reads_like_plain_french_for_an_invoice(entry["message"], context=entry["regle"])
        assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=entry["regle"])


# ============================================================
# Formulations sans fixture dédiée (variantes), à partir du modèle
# ============================================================

def _reference():
    return parse_ubl_invoice(str(FIX / "inv_en16931_valide.xml"))


def _amount(text, currency="EUR"):
    return MonetaryAmount(raw_text=text, value=Decimal(text), currency_id=currency, source_line=1)


def _only(errors):
    assert len(errors) == 1
    assert_reads_like_plain_french_for_an_invoice(errors[0].message)
    assert_reads_like_plain_french_for_an_invoice(errors[0].recommendation)
    return errors[0]


def test_absent_operands_are_named_with_correct_agreement():
    model = _reference()
    model.monetary_total.tax_exclusive_amount = model.monetary_total.line_extension_amount = None
    assert _only(CHECKS["BR-CO-13"](model)).message == (
        "Le montant total hors TVA ne peut pas être vérifié : il est absent, de même que la somme des lignes.")
    both = _reference()
    both.monetary_total.tax_exclusive_amount = both.monetary_total.tax_inclusive_amount = None
    assert _only(CHECKS["BR-CO-15"](both)).message == (
        "Le montant total TTC ne peut pas être vérifié : il est absent, de même que le montant total hors TVA.")
    # BR-CO-16 : le montant à payer ne peut pas être absent après le contrôle de structure ; la
    # formulation existe pour le cas où le modèle est construit sans lui.
    payable = _reference()
    payable.monetary_total.payable_amount = None
    error = _only(CHECKS["BR-CO-16"](payable))
    assert error.message == "Le montant à payer ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez les totaux de la facture, puis relancez la validation."
    payable.monetary_total.tax_inclusive_amount = None
    assert _only(CHECKS["BR-CO-16"](payable)).message == (
        "Le montant à payer ne peut pas être vérifié : il est absent, de même que le montant total TTC.")


def _line(text, line_id, currency="EUR"):
    return UblInvoiceLine(line_id=line_id, line_extension_amount=_amount(text, currency=currency), source_line=1)


def test_br_co_10_says_how_many_lines_were_added_up_and_how_many_are_nested():
    advice = ("Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
              "Relancez ensuite la validation.")
    # Trois lignes de niveau document.
    model = _reference()
    model.lines = [_line("100.00", "1"), _line("60.00", "2"), _line("30.00", "3")]
    error = _only(CHECKS["BR-CO-10"](model))
    assert error.message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 3 lignes de "
        "facture, soit 190.00 EUR.")
    assert (error.recommendation, error.received_value, error.expected_value) == (advice, "200.00", "190.00")
    # Plusieurs lignes imbriquées : accord au pluriel.
    model.nested_lines = [_line("5.00", "N1"), _line("2.50", "N2")]
    assert _only(CHECKS["BR-CO-10"](model)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 5 lignes de "
        "facture, dont 2 placées à l'intérieur d'un autre élément, soit 197.50 EUR.")
    # Une seule ligne, et elle est imbriquée (aucune ligne de niveau document : impossible après le XSD).
    only_nested = _reference()
    only_nested.lines, only_nested.nested_lines = [], [_line("50.00", "N1")]
    assert _only(CHECKS["BR-CO-10"](only_nested)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas au montant net de la ligne de facture, placée "
        "à l'intérieur d'un autre élément, soit 50.00 EUR.")
    # Aucune ligne (impossible après le XSD) : la somme vaut zéro, et le message le dit.
    none = _reference()
    none.lines = []
    assert _only(CHECKS["BR-CO-10"](none)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des lignes de "
        "facture (aucun montant de ligne), soit 0.00 EUR.")


def test_br_co_10_amounts_are_shown_as_declared_with_their_currency():
    # Total déclaré tel quel ; la somme calculée ne reçoit une devise que si tous les montants déclarent la même.
    model = _reference()
    model.monetary_total.line_extension_amount = _amount("200.5", currency="USD")
    model.lines = [_line("100", "1", currency="USD"), _line("100.004", "2", currency="USD")]
    error = _only(CHECKS["BR-CO-10"](model))
    assert error.message == (
        "Le total des lignes indiqué (200.5 USD) ne correspond pas à la somme des montants nets des 2 lignes de "
        "facture, soit 200.00 USD.")
    assert (error.received_value, error.expected_value) == ("200.5", "200.00")
    mixed = _reference()
    mixed.lines = [_line("100.00", "1"), _line("50.00", "2", currency="USD")]
    assert _only(CHECKS["BR-CO-10"](mixed)).message == (
        "Le total des lignes indiqué (200.00 EUR) ne correspond pas à la somme des montants nets des 2 lignes de "
        "facture, soit 150.00.")
    # Total déclaré absent : aucune somme n'est publiée.
    absent = _reference()
    absent.monetary_total.line_extension_amount = None
    error = _only(CHECKS["BR-CO-10"](absent))
    assert error.message == "Le total des lignes ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez les totaux de la facture, puis relancez la validation."
    assert error.expected_value is None


def test_br_co_13_names_every_operand_it_used():
    model = _reference()
    model.monetary_total.allowance_total_amount = _amount("10.00")
    model.monetary_total.charge_total_amount = _amount("5.00")
    assert _only(CHECKS["BR-CO-13"](model)).message == (
        "Le montant total hors TVA indiqué (200.00) ne correspond pas au montant calculé (195.00) à partir de la "
        "somme des lignes (200.00), diminuée des remises (10.00) et augmentée des charges (5.00).")
    exact = _reference()                                            # sans remise ni charge : égalité exacte
    exact.monetary_total.tax_exclusive_amount = _amount("210.00")
    assert _only(CHECKS["BR-CO-13"](exact)).message == (
        "Le montant total hors TVA indiqué (210.00) ne correspond pas au montant calculé (200.00) à partir de la "
        "somme des lignes (200.00).")


def test_br_co_16_amounts_are_shown_as_declared_with_their_currency():
    # Montants déclarés tels quels (ni reformatés ni arrondis), chacun avec sa devise déclarée.
    model = _reference()
    model.monetary_total.tax_inclusive_amount = _amount("1240.5", currency="USD")
    model.monetary_total.payable_amount = _amount("1240.50", currency="USD")
    model.monetary_total.prepaid_amount = _amount("40", currency="USD")
    error = _only(CHECKS["BR-CO-16"](model))
    assert error.message == (
        "Le montant à payer indiqué (1240.50 USD) ne correspond pas au total TTC (1240.5 USD) diminué du montant "
        "déjà payé (40 USD), soit 1200.50 USD.")
    assert (error.received_value, error.expected_value) == ("1240.50", "1200.50")
    # Devises déclarées différentes : chaque montant garde la sienne, le montant calculé n'en reçoit aucune.
    mixed = _reference()
    mixed.monetary_total.prepaid_amount = _amount("100.00", currency="USD")
    assert _only(CHECKS["BR-CO-16"](mixed)).message == (
        "Le montant à payer indiqué (240.00 EUR) ne correspond pas au total TTC (240.00 EUR) diminué du montant "
        "déjà payé (100.00 USD), soit 140.00.")
    # Sans montant déjà payé ni arrondi : le total TTC est comparé tel quel, sans arrondi.
    exact = _reference()
    exact.monetary_total.tax_inclusive_amount = _amount("240.004")
    error = _only(CHECKS["BR-CO-16"](exact))
    assert error.message == (
        "Le montant à payer indiqué (240.00 EUR) ne correspond pas au montant total TTC (240.004 EUR), alors "
        "qu'aucun montant déjà payé ni arrondi n'est indiqué.")
    assert error.expected_value == "240.004"


def test_br_co_16_rounding_formulations_state_the_comparison_actually_made():
    # Arrondi négatif, sans montant déjà payé.
    negative = _reference()
    negative.monetary_total.payable_rounding_amount = _amount("-0.03")
    error = _only(CHECKS["BR-CO-16"](negative))
    assert error.message == (
        "Le montant à payer indiqué (240.00 EUR), une fois l'arrondi (-0.03 EUR) retiré, s'établit à 240.03 EUR et "
        "ne correspond pas au montant total TTC (240.00 EUR).")
    assert error.expected_value == "239.97"
    # Le total TTC n'est pas arrondi lorsqu'aucun montant déjà payé n'en est déduit : le message montre
    # les deux valeurs réellement comparées, et aucune valeur attendue égale au montant déclaré n'est publiée.
    unrounded = _reference()
    unrounded.monetary_total.tax_inclusive_amount = _amount("240.004")
    unrounded.monetary_total.payable_amount = _amount("240.004")
    unrounded.monetary_total.payable_rounding_amount = _amount("0")
    error = _only(CHECKS["BR-CO-16"](unrounded))
    assert error.message == (
        "Le montant à payer indiqué (240.004 EUR), une fois l'arrondi (0 EUR) retiré, s'établit à 240.00 EUR et "
        "ne correspond pas au montant total TTC (240.004 EUR).")
    assert error.expected_value is None


# ============================================================
# Lot 3 — règles communes, erreurs multiples et formulations sans fixture dédiée
# ============================================================

def test_lot_3_common_rules_say_the_same_thing_as_for_the_credit_note():
    """BR-45, BR-47, BR-48 et BR-S-09 : mêmes gabarits que pour l'avoir (aucun ne nomme le document). Toute
    recommandation de la facture est celle de l'avoir ; lorsque la ventilation et les montants des deux
    fixtures sont les mêmes, le message l'est aussi."""
    credit_note = {(rule, message, recommendation)
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES if rule in LOT3_COMMON_RULES}
    credit_note_advice = {(rule, recommendation) for rule, _message, recommendation in credit_note}
    invoice = {(rule, message, recommendation)
               for _fixture, rule, message, recommendation in RULE_MESSAGES if rule in LOT3_COMMON_RULES}
    assert {rule for rule, _m, _r in invoice} == set(LOT3_COMMON_RULES)
    for rule, _message, recommendation in invoice:
        assert (rule, recommendation) in credit_note_advice, (rule, recommendation)
    identical = invoice & credit_note
    assert {(rule, message) for rule, message, _r in identical} == {
        ("BR-45", "La base imposable est absente de la ventilation de TVA n° 1."),
        ("BR-S-09", "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente."),
        ("BR-S-09", "Le montant de TVA de la ventilation n° 1 (50.00) ne correspond pas à sa base imposable (200.00) "
                    "multipliée par son taux (20 %), soit 40.00."),
    }
    # Les fixtures de la facture placent l'anomalie de BR-47 et BR-48 sur une seconde ventilation : au rang
    # de la ventilation près, ce sont les phrases de l'avoir.
    renumbered = {(rule, message.replace("n° 2", "n° 1")) for rule, message, _r in invoice}
    credit_note_messages = {(rule, message) for rule, message, _r in credit_note}
    for expected in (
            ("BR-47", "La ventilation de TVA n° 1 n'est pas rattachée au régime de la TVA."),
            ("BR-47", "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA n° 1."),
            ("BR-48", "La ventilation de TVA n° 1 n'est pas rattachée au régime de la TVA ; son taux ne peut pas être "
                      "pris en compte."),
            ("BR-48", "Le taux de TVA est absent de la ventilation de TVA n° 1.")):
        assert expected in renumbered and expected in credit_note_messages, expected


def test_lot_3_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot3_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-45", "La base imposable est absente de la ventilation de TVA n° 2."),
        ("BR-47", "La catégorie de TVA n'est pas indiquée dans la ventilation de TVA n° 2."),
        ("BR-48", "Le taux de TVA est absent de la ventilation de TVA n° 2."),
        ("BR-CO-14", "Le montant total de TVA indiqué (40.00 EUR) ne correspond pas à la somme des montants de TVA de "
                     "ses 2 ventilations, soit 50.00 EUR."),
        ("BR-CO-17", "Le montant de TVA de la ventilation n° 1 (50.00 EUR) ne correspond pas à sa base imposable "
                     "(203.00 EUR) multipliée par son taux (20 %), soit 40.60 EUR."),
        ("BR-S-02", NO_SELLER_IDENTIFIER),
        ("BR-S-08", "La base imposable de la ventilation n° 1 (203.00 EUR), au taux de 20 %, ne correspond pas au "
                    "montant soumis à ce taux, soit 200.00 EUR (somme des lignes : 200.00 EUR)."),
        ("BR-S-09", "Le montant de TVA de la ventilation n° 1 (50.00) ne correspond pas à sa base imposable (203.00) "
                    "multipliée par son taux (20 %), soit 40.60."),
    ]
    assert len({e["message"] for e in entries}) == 8 and len({e["recommandation"] for e in entries}) == 8
    for entry in entries:
        assert_reads_like_plain_french_for_an_invoice(entry["message"], context=entry["regle"])
        assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=entry["regle"])


TAX_TOTAL = "/ubl:Invoice/cac:TaxTotal"


def _breakdown(taxable="200.00", tax="40.00", code="S", percent="20", scheme="VAT", currency="EUR"):
    return CreditNoteTaxSubtotal(
        taxable_amount=None if taxable is None else _amount(taxable, currency),
        tax_amount=None if tax is None else _amount(tax, currency),
        category=TaxCategory(category_id=code, percent_raw=percent, percent=None if percent is None else Decimal(percent),
                             tax_scheme_id=scheme),
        source_line=68)


def _tax_total(amount, *breakdowns, path=TAX_TOTAL, document_level=True, invoice_line=None, currency="EUR"):
    return CreditNoteTaxTotal(
        tax_amount=None if amount is None else _amount(amount, currency), subtotals=list(breakdowns), source_line=66,
        location=XmlLocation(path=path, line=66, document_level=document_level, credit_note_line=invoice_line))


def _taxed(*totals, model=None):
    """Facture de référence dont les totaux de TVA sont remplacés (tous, et la vue de niveau document)."""
    model = _reference() if model is None else model
    model.all_tax_totals = list(totals)
    model.tax_totals = [total for total in totals if total.location.document_level]
    return model


def test_tax_breakdowns_are_designated_without_ambiguity():
    # Deux totaux de TVA de niveau document : le rang du total est donné.
    two = _taxed(_tax_total("40.00", _breakdown(), path=TAX_TOTAL + "[1]"),
                 _tax_total("99.00", _breakdown(None, "99.00"), path=TAX_TOTAL + "[2]"))
    assert _only(CHECKS["BR-45"](two)).message == (
        "La base imposable est absente de la ventilation de TVA n° 1 du total de TVA n° 2.")
    assert _only(CHECKS["BR-S-09"](two)).message == (
        "Le montant de TVA de la ventilation n° 1 du total de TVA n° 2 ne peut pas être vérifié : la base imposable "
        "est absente.")
    assert _only(CHECKS["BR-CO-17"](two)).message == (
        "Le montant de TVA de la ventilation n° 1 du total de TVA n° 2 ne peut pas être vérifié : la base imposable "
        "est absente.")
    # Total de TVA d'une ligne de facture : la ligne est nommée.
    of_line = _taxed(_tax_total("40.00", _breakdown()),
                     _tax_total("9.00", _breakdown(), _breakdown("10.00", "9.00"), document_level=False, invoice_line=3,
                                path="/ubl:Invoice/cac:InvoiceLine[3]/cac:TaxTotal"))
    error = _only(CHECKS["BR-CO-17"](of_line))
    assert error.message == (
        "Le montant de TVA de la ventilation n° 2 de la ligne de facture n° 3 (9.00 EUR) ne correspond pas à sa base "
        "imposable (10.00 EUR) multipliée par son taux (20 %), soit 2.00 EUR.")
    assert error.xml_tag == "/ubl:Invoice/cac:InvoiceLine[3]/cac:TaxTotal/cac:TaxSubtotal[2]/cbc:TaxAmount"
    # Total de TVA ni au niveau document ni dans une ligne.
    nested = _taxed(_tax_total("40.00", _breakdown()),
                    _tax_total("0.00", _breakdown(None, "0.00", "E", "0"), document_level=False,
                               path="/ubl:Invoice/cac:AllowanceCharge/cac:TaxTotal"))
    error = _only(CHECKS["BR-45"](nested))
    assert error.message == (
        "La base imposable est absente de la ventilation de TVA n° 1 d'un total de TVA placé hors de l'en-tête.")
    assert error.xml_tag == "/ubl:Invoice/cac:AllowanceCharge/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount"


def test_br_co_14_names_the_total_counts_its_breakdowns_and_shows_declared_amounts():
    absent = _taxed(_tax_total(None, _breakdown()))
    error = _only(CHECKS["BR-CO-14"](absent))
    assert error.message == "Le montant total de TVA ne peut pas être vérifié : il est absent."
    assert error.recommendation == "Complétez le récapitulatif de TVA de la facture, puis relancez la validation."
    assert error.expected_value is None
    second = _taxed(_tax_total("40.00", _breakdown(), path=TAX_TOTAL + "[1]"),
                    _tax_total(None, _breakdown(), path=TAX_TOTAL + "[2]"))
    assert _only(CHECKS["BR-CO-14"](second)).message == (
        "Le montant du total de TVA n° 2 ne peut pas être vérifié : il est absent.")
    # Trois ventilations ; montants tels que déclarés, chacun avec sa devise.
    three = _taxed(_tax_total("60.5", _breakdown(tax="20.00", currency="USD"), _breakdown(tax="20", currency="USD"),
                              _breakdown(tax="20.004", currency="USD"), currency="USD"))
    error = _only(CHECKS["BR-CO-14"](three))
    assert error.message == (
        "Le montant total de TVA indiqué (60.5 USD) ne correspond pas à la somme des montants de TVA de ses "
        "3 ventilations, soit 60.00 USD.")
    assert (error.recommendation, error.received_value, error.expected_value) == (ADVICE_TOTAL, "60.5", "60.00")
    # Devises déclarées différentes : la somme calculée n'en reçoit aucune.
    mixed = _taxed(_tax_total("40.00", _breakdown(tax="39.50", currency="USD")))
    assert _only(CHECKS["BR-CO-14"](mixed)).message == (
        "Le montant total de TVA indiqué (40.00 EUR) ne correspond pas au montant de TVA de sa ventilation, soit 39.50.")


def test_br_co_17_formulations_without_a_dedicated_fixture():
    # Catégorie hors du régime de la TVA : son taux n'est pas pris en compte.
    error = _only(CHECKS["BR-CO-17"](_taxed(_tax_total("40.00", _breakdown(scheme="GST")))))
    assert error.message == (
        "Le montant de TVA de la ventilation n° 1 (40.00 EUR) n'est pas nul, alors que cette ventilation n'est pas "
        "rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.")
    assert (error.recommendation, error.received_value, error.expected_value) == (ADVICE_SCHEME, "40.00", None)
    # Taux dont l'arrondi à l'entier est nul : il est cité tel que déclaré.
    assert _only(CHECKS["BR-CO-17"](_taxed(_tax_total("4.00", _breakdown("1000.00", "4.00", percent="0.4"))))).message == (
        "Le montant de TVA de la ventilation n° 1 (4.00 EUR) n'est pas nul, alors que son taux de TVA est de 0.4 %.")
    # Opérandes absents : la donnée vérifiée n'est pas nommée deux fois.
    error = _only(CHECKS["BR-CO-17"](_taxed(_tax_total("40.00", _breakdown(None, None)))))
    assert error.message == (
        "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : il est absent, de même que la base "
        "imposable.")
    assert (error.recommendation, error.received_value) == (ADVICE_COMPLETE, None)
    assert _only(CHECKS["BR-CO-17"](_taxed(_tax_total("40.00", _breakdown(tax=None))))).message == (
        "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : il est absent.")
    assert _only(CHECKS["BR-CO-17"](_taxed(_tax_total("0.00", _breakdown(tax=None, percent="0"))))).message == (
        "Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : il est absent.")
    # Montants et taux tels que déclarés ; devises différentes : le montant calculé n'en reçoit aucune.
    mixed = _taxed(_tax_total("50", _breakdown("200", "50", percent="20.0", currency="USD")))
    mixed.tax_totals[0].subtotals[0].taxable_amount = _amount("200", currency="EUR")
    error = _only(CHECKS["BR-CO-17"](mixed))
    assert error.message == (
        "Le montant de TVA de la ventilation n° 1 (50 USD) ne correspond pas à sa base imposable (200 EUR) multipliée "
        "par son taux (20.0 %), soit 40.00.")
    assert (error.recommendation, error.received_value, error.expected_value) == (ADVICE_AMOUNT, "50", "40.00")


def _rated_line(text, line_id, code="S", percent="20", currency="EUR"):
    return UblInvoiceLine(
        line_id=line_id, line_extension_amount=_amount(text, currency=currency), source_line=90,
        classified_tax_categories=[TaxCategory(category_id=code, percent_raw=percent, percent=Decimal(percent),
                                               tax_scheme_id="VAT")])


def _charge(indicator, text, percent="20", currency="EUR"):
    return UblAllowanceCharge(
        charge_indicator_raw=indicator, amount=_amount(text, currency=currency),
        tax_categories=[TaxCategory(category_id="S", percent_raw=percent, percent=Decimal(percent), tax_scheme_id="VAT")],
        location=XmlLocation(path="/ubl:Invoice/cac:AllowanceCharge", line=60, document_level=True))


def test_br_s_08_says_what_was_added_up():
    # Lignes, charges et remises soumises au taux de la ventilation : chaque somme est donnée.
    model = _taxed(_tax_total("0.00", _breakdown("170.00", "0.00")))
    model.lines = [_rated_line("200.00", "1"), _rated_line("-30.00", "2"), _rated_line("80.00", "3", percent="10")]
    model.all_allowance_charges = [_charge("true", "15.00"), _charge("false", "10.00"), _charge("true", "7.00", "10")]
    error = _only(CHECKS["BR-S-08"](model))
    assert error.message == (
        "La base imposable de la ventilation n° 1 (170.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
        "ce taux, soit 175.00 EUR (somme des lignes : 170.00 EUR, charges : 15.00 EUR, remises : 10.00 EUR).")
    assert (error.recommendation, error.received_value, error.expected_value) == (ADVICE_TAXABLE, "170.00", "175.00")
    # Seule une charge porte ce taux : la somme des lignes est nulle, et le message le montre.
    only_charge = _taxed(_tax_total("0.00", _breakdown("210.00", "0.00")))
    only_charge.lines = [_rated_line("200.00", "1", code="Z")]
    only_charge.all_allowance_charges = [_charge("true", "10.00")]
    assert _only(CHECKS["BR-S-08"](only_charge)).message == (
        "La base imposable de la ventilation n° 1 (210.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
        "ce taux, soit 10.00 EUR (somme des lignes : 0.00 EUR, charges : 10.00 EUR).")
    # Somme qui n'est pas exacte au centime : toutes ses décimales, aucun arrondi d'affichage.
    precise = _taxed(_tax_total("0.00", _breakdown("210", "0.00", percent="5.5")))
    precise.lines = [_rated_line("200.005", "1", percent="5.5")]
    precise.all_allowance_charges = []
    error = _only(CHECKS["BR-S-08"](precise))
    assert error.message == (
        "La base imposable de la ventilation n° 1 (210 EUR), au taux de 5.5 %, ne correspond pas au montant soumis à "
        "ce taux, soit 200.005 EUR (somme des lignes : 200.005 EUR).")
    assert error.expected_value == "200.005"
    # Devises déclarées différentes : les montants calculés n'en reçoivent aucune.
    mixed = _taxed(_tax_total("0.00", _breakdown("200.00", "0.00")))
    mixed.lines = [_rated_line("190.00", "1", currency="USD")]
    mixed.all_allowance_charges = []
    assert _only(CHECKS["BR-S-08"](mixed)).message == (
        "La base imposable de la ventilation n° 1 (200.00 EUR), au taux de 20 %, ne correspond pas au montant soumis à "
        "ce taux, soit 190.00 (somme des lignes : 190.00).")
    # Deux totaux de TVA de niveau document : le rang du total est donné ; base absente.
    two = _taxed(_tax_total("40.00", _breakdown(), path=TAX_TOTAL + "[1]"),
                 _tax_total("0.00", _breakdown(None, "0.00"), _breakdown("999.00", "0.00", percent="7"),
                            path=TAX_TOTAL + "[2]"))
    first, second = CHECKS["BR-S-08"](two)
    assert first.message == (
        "La base imposable de la ventilation n° 1 du total de TVA n° 2 ne peut pas être vérifiée : elle est absente.")
    assert first.recommendation == ADVICE_COMPLETE
    assert second.message == (
        "La ventilation n° 2 du total de TVA n° 2 porte sur la catégorie de TVA « taux normal » (code S) au taux de "
        "7 %, mais aucune ligne, remise ou charge de cette catégorie n'est soumise à ce taux.")
    assert second.recommendation == ADVICE_RATES
    for error in (first, second):
        assert_reads_like_plain_french_for_an_invoice(error.message)


def test_br_co_18_and_br_s_messages_do_not_depend_on_the_amounts():
    """BR-CO-18, BR-S-01 et BR-S-02 : une phrase par cas de l'assertion, sans valeur variable autre que le
    nom du document."""
    without = _taxed()
    error = _only(CHECKS["BR-CO-18"](without))
    assert (error.message, error.recommendation) == (NO_BREAKDOWN, ADVICE_NO_BREAKDOWN)
    assert _only(CHECKS["BR-S-01"](without)).message == STANDARD_WITHOUT_BREAKDOWN
    model = _reference()
    model.seller_tax_schemes = []
    error = _only(CHECKS["BR-S-02"](model))
    assert (error.message, error.recommendation) == (NO_SELLER_IDENTIFIER, ADVICE_IDENTIFIER)
    model.classified_tax_category_codes = [
        TaxCategoryOccurrence(code="S", scheme="GST", location=model.classified_tax_category_codes[0].location)]
    error = _only(CHECKS["BR-S-02"](model))
    assert error.message == (
        "Des articles relèvent de la catégorie de TVA « taux normal » (code S), mais aucun n'est rattaché au régime "
        "de la TVA.")
    assert error.recommendation == ADVICE_ITEM_SCHEME


# ============================================================
# Messages du moteur et mention de portée, pour une facture
# ============================================================

@pytest.mark.parametrize("fixture, code, message, recommendation", CREDIT_NOTE_ENGINE_MESSAGES,
                         ids=[m[0][3:-4] for m in CREDIT_NOTE_ENGINE_MESSAGES])
def test_engine_messages_are_the_same_for_an_invoice(tmp_path, fixture, code, message, recommendation):
    """Les messages du moteur (profil non reconnu, déclaration de version) ne
    dépendent pas du type de document : mêmes textes que pour l'avoir."""
    report = _run("inv_" + fixture[3:], tmp_path).report
    assert [e["code"] for e in report["erreurs"]] == [code]
    entry = report["erreurs"][0]
    assert entry["niveau"] != "REGLE METIER"                       # jamais présenté comme une violation métier
    assert (entry["message"], entry["recommandation"]) == (message, recommendation)
    assert report["compliance_status"] == "NOT_EVALUATED" and report["ruleset_used"] == []
    for text in (message, recommendation):
        assert "EN16931_CORE_UBL_INVOICE" not in text and "cbc:" not in text


def test_partial_scope_mentions_are_readable(tmp_path):
    for name in ("inv_en16931_valide.xml", "inv_r16_lot1_erreurs_multiples.xml",
                 "inv_en16931_erreurs_xsd_multiples.xml", "inv_en16931_ubl_2_0.xml"):
        scope = _run(name, tmp_path / name).report["portee_validation"]
        assert_reads_like_plain_french_for_an_invoice(scope["mention"], context=name)
        assert "EN 16931" in scope["mention"]
        for detail in scope["detail_non_evaluees"]:
            assert detail["explication"] and "_" not in detail["explication"]


def test_aife_messages_are_untouched(tmp_path):
    report = validate_invoice(str(PROJECT_ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_06_multiple_errors.xml"),
                              output_dir=str(tmp_path))
    assert [e["regle"] for e in report["erreurs"]] == ["BR-S-9", "G1.01", "G1.07"]
    assert report["erreurs"][1]["message"] == (
        "Le type de facture '999' n'est pas dans la liste officielle autorisée par l'AIFE.")
    assert "portee_validation" not in report


# ============================================================
# Lot 4 — règles communes, erreurs multiples et formulations sans fixture dédiée
# ============================================================

LINE_PATH = "/ubl:Invoice/cac:InvoiceLine"
NESTED_LINE_PATH = "/ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine"


def test_lot_4_common_rules_say_the_same_thing_as_for_the_credit_note():
    """BR-21, BR-22, BR-25 et BR-26 : la phrase de la facture est celle de l'avoir, où « ligne d'avoir » devient
    « ligne de facture » ; seule la recommandation de BR-22 nomme la quantité facturée au lieu de la quantité
    créditée. (BR-24 n'est pas livrée pour la facture : elle reste propre à l'avoir.)"""
    credit_note = {rule: (message, recommendation)
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES if rule in LOT4_COMMON_RULES}
    assert set(credit_note) == set(LOT4_COMMON_RULES) and "BR-24" not in CHECKS
    invoice = {(rule, message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES}
    for rule_id in ("BR-21", "BR-22", "BR-25", "BR-26"):
        message, recommendation = credit_note[rule_id]
        assert "ligne d'avoir n° 1" in message
        if rule_id == "BR-22":
            assert recommendation == "Indiquez la quantité créditée sur cette ligne, puis relancez la validation."
            recommendation = recommendation.replace("créditée", "facturée")
        assert (rule_id, message.replace("ligne d'avoir", "ligne de facture"), recommendation) in invoice, rule_id
        # Une seule recommandation par règle commune, quelle que soit la ligne désignée.
        assert {advice for rule, _message, advice in invoice if rule == rule_id} == {recommendation}


def test_lot_4_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot4_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-21", "La ligne de facture n° 1 n'a pas d'identifiant."),
        ("BR-22", "La quantité est absente de la ligne de facture n° 1."),
        ("BR-23", "L'unité de mesure de la quantité n'est pas indiquée sur la ligne de facture n° 1 : la quantité "
                  "elle-même est absente."),
        ("BR-25", "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1."),
        ("BR-26", "Le prix net unitaire de l'article est absent de la ligne de facture n° 1."),
        ("BR-CO-11", "Le total des remises indiqué (12.00 EUR) ne correspond pas au montant de la remise appliquée à "
                     "l'ensemble de la facture, soit 10.00 EUR."),
        ("BR-CO-12", "Le total des charges indiqué (17.00 EUR) ne correspond pas au montant de la charge appliquée à "
                     "l'ensemble de la facture, soit 15.00 EUR."),
    ]
    assert len({e["message"] for e in entries}) == 7 and len({e["recommandation"] for e in entries}) == 7
    for entry in entries:
        assert_reads_like_plain_french_for_an_invoice(entry["message"], context=entry["regle"])
        assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=entry["regle"])


def _complete_line(line_id, nested=False, **overrides):
    """Ligne de facture complète, de niveau document ou placée dans un autre élément ; `overrides` remplace un
    champ (None = élément absent)."""
    values = dict(
        line_id=line_id, invoiced_quantity=Quantity(raw_text="2", value=Decimal("2"), unit_code="C62", source_line=91),
        line_extension_amount=_amount("200.00"), item_name="Article exemple", price_amount=_amount("100.00"),
        source_line=90,
        location=XmlLocation(path=NESTED_LINE_PATH if nested else LINE_PATH, line=90, document_level=not nested))
    values.update(overrides)
    return UblInvoiceLine(**values)


def _with_invoice_lines(lines, nested=()):
    model = _reference()
    model.lines, model.nested_lines = list(lines), list(nested)
    return model


def _all(errors):
    for error in errors:
        assert_reads_like_plain_french_for_an_invoice(error.message)
        assert_reads_like_plain_french_for_an_invoice(error.recommendation)
    return [error.message for error in errors]


def test_invoice_lines_are_designated_without_ambiguity():
    # Ligne de niveau document : sa position, suivie de son identifiant lorsqu'il est lisible et en diffère.
    model = _with_invoice_lines([
        _complete_line("1", item_name=None), _complete_line("A-17", item_name=None),
        _complete_line(" 3 ", item_name=None), _complete_line("", item_name=None)])
    assert _all(CHECKS["BR-25"](model)) == [
        "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 1.",
        "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 2 (identifiant « A-17 »).",
        "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 3.",
        "Le nom de l'article n'est pas renseigné sur la ligne de facture n° 4."]
    # Ligne imbriquée seule : désignée par sa situation, avec son identifiant lorsqu'il est lisible — même s'il
    # ressemble à une position (elle n'a pas de position parmi les lignes de la facture).
    one = _with_invoice_lines([_complete_line("1")], [_complete_line("1", nested=True, invoiced_quantity=None)])
    assert _all(CHECKS["BR-22"](one)) == [
        "La quantité est absente de la ligne de facture placée à l'intérieur d'un autre élément (identifiant « 1 »)."]
    unnamed = _with_invoice_lines([_complete_line("1")], [_complete_line(None, nested=True)])
    assert _all(CHECKS["BR-21"](unnamed)) == [
        "La ligne de facture placée à l'intérieur d'un autre élément n'a pas d'identifiant."]
    # Plusieurs lignes imbriquées : chacune est précédée de son rang parmi elles.
    several = _with_invoice_lines([_complete_line("1")], [
        _complete_line("N1", nested=True, price_amount=None), _complete_line("", nested=True, price_amount=None),
        _complete_line("N3", nested=True, price_amount=None)])
    assert _all(CHECKS["BR-26"](several)) == [
        "Le prix net unitaire de l'article est absent de la 1re ligne de facture placée à l'intérieur d'un autre "
        "élément (identifiant « N1 »).",
        "Le prix net unitaire de l'article est absent de la 2e ligne de facture placée à l'intérieur d'un autre élément.",
        "Le prix net unitaire de l'article est absent de la 3e ligne de facture placée à l'intérieur d'un autre "
        "élément (identifiant « N3 »)."]
    # BR-23, ses deux formulations, sur une ligne imbriquée.
    units = _with_invoice_lines([_complete_line("1")], [
        _complete_line("N1", nested=True, invoiced_quantity=Quantity(raw_text="2", value=Decimal("2"), source_line=71)),
        _complete_line("N2", nested=True, invoiced_quantity=None)])
    first, second = CHECKS["BR-23"](units)
    assert _all([first, second]) == [
        "L'unité de mesure de la quantité n'est pas indiquée sur la 1re ligne de facture placée à l'intérieur d'un "
        "autre élément (identifiant « N1 »).",
        "L'unité de mesure de la quantité n'est pas indiquée sur la 2e ligne de facture placée à l'intérieur d'un "
        "autre élément (identifiant « N2 ») : la quantité elle-même est absente."]
    assert (first.recommendation, second.recommendation) == (ADVICE_UNIT, ADVICE_QUANTITY_AND_UNIT)
    assert (first.line, second.line) == (71, 90)


def _document_item(indicator, text, currency="EUR"):
    """Remise (indicateur faux) ou charge (indicateur vrai) appliquée à l'ensemble de la facture."""
    return AllowanceCharge(charge_indicator_raw=indicator, amount=_amount(text, currency=currency), source_line=60)


def test_br_co_11_and_br_co_12_say_what_was_added_up_and_show_declared_amounts():
    # Plusieurs charges : leur nombre est dit ; le total déclaré est cité tel quel, la somme au centime.
    model = _reference()
    model.monetary_total.charge_total_amount = _amount("20.5", currency="USD")
    model.allowance_charges = [_document_item("true", "10", "USD"), _document_item("true", "5.004", "USD"),
                               _document_item("1", "2.50", "USD")]
    error = _only(CHECKS["BR-CO-12"](model))
    assert error.message == (
        "Le total des charges indiqué (20.5 USD) ne correspond pas à la somme des montants des 3 charges appliquées "
        "à l'ensemble de la facture, soit 17.50 USD.")
    assert (error.recommendation, error.received_value, error.expected_value) == (ADVICE_CHARGES, "20.5", "17.50")
    # Devises déclarées différentes : chaque montant garde la sienne, la somme calculée n'en reçoit aucune.
    mixed = _reference()
    mixed.monetary_total.allowance_total_amount = _amount("12.00")
    mixed.allowance_charges = [_document_item("false", "10.00", "USD")]
    error = _only(CHECKS["BR-CO-11"](mixed))
    assert error.message == (
        "Le total des remises indiqué (12.00 EUR) ne correspond pas au montant de la remise appliquée à l'ensemble de "
        "la facture, soit 10.00.")
    assert error.recommendation == ADVICE_ALLOWANCES
    # Total absent : le message dit combien de remises ou de charges attendent leur total.
    allowances = _reference()
    allowances.allowance_charges = [_document_item("false", "6.00"), _document_item("0", "4.00")]
    error = _only(CHECKS["BR-CO-11"](allowances))
    assert error.message == (
        "Le total des remises ne peut pas être vérifié : il est absent, alors que 2 remises sont appliquées à "
        "l'ensemble de la facture.")
    assert (error.recommendation, error.expected_value) == (ADVICE_TOTALS, None)
    charges = _reference()
    charges.allowance_charges = [_document_item("true", "15.00"), _document_item("true", "1.00"),
                                 _document_item("false", "9.00")]
    charges.monetary_total.allowance_total_amount = _amount("9.00")
    error = _only(CHECKS["BR-CO-12"](charges))
    assert error.message == (
        "Le total des charges ne peut pas être vérifié : il est absent, alors que 2 charges sont appliquées à "
        "l'ensemble de la facture.")
    assert CHECKS["BR-CO-11"](charges) == []
    # Total déclaré sans élément : montant cité tel quel, signe compris ; la somme attendue est nulle.
    negative = _reference()
    negative.monetary_total.charge_total_amount = _amount("-0.01")
    error = _only(CHECKS["BR-CO-12"](negative))
    assert error.message == "Le total des charges indiqué (-0.01 EUR) " + NO_DOCUMENT_CHARGE
    assert (error.recommendation, error.expected_value) == (ADVICE_ADD_CHARGE, "0.00")
    without = _reference()
    without.monetary_total.allowance_total_amount = _amount("5")
    error = _only(CHECKS["BR-CO-11"](without))
    assert error.message == "Le total des remises indiqué (5 EUR) " + NO_DOCUMENT_ALLOWANCE
    assert (error.recommendation, error.expected_value) == (ADVICE_ADD_ALLOWANCE, "0.00")


# ============================================================
# Lot 5 — règle commune, erreurs multiples et formulations sans fixture dédiée
# ============================================================

def test_lot_5_common_rule_says_the_same_thing_as_for_the_credit_note():
    """BR-50 : la phrase de la facture est celle de l'avoir, mot pour mot (elle ne nomme pas le document ; le
    moyen de paiement est désigné par son rang)."""
    credit_note = {(message, recommendation)
                   for _fixture, rule, message, recommendation in CREDIT_NOTE_RULE_MESSAGES if rule == "BR-50"}
    assert credit_note == {(ACCOUNT_WITHOUT_IDENTIFIER, ADVICE_ACCOUNT)}
    invoice = {(message, recommendation) for _fixture, rule, message, recommendation in RULE_MESSAGES if rule == "BR-50"}
    assert credit_note <= invoice
    # Une seule recommandation, quel que soit le moyen de paiement désigné ; seul le rang change dans le message.
    assert {advice for _message, advice in invoice} == {ADVICE_ACCOUNT}
    assert {message for message, _advice in invoice} == {
        ACCOUNT_WITHOUT_IDENTIFIER, ACCOUNT_WITHOUT_IDENTIFIER.replace("n° 1", "n° 2")}


def test_lot_5_multiple_violations_give_one_readable_message_each(tmp_path):
    entries = _business(_run("inv_r16_lot5_erreurs_multiples.xml", tmp_path).report)
    assert [(e["regle"], e["message"]) for e in entries] == [
        ("BR-32", "La catégorie de TVA n'est pas indiquée pour la remise appliquée à l'ensemble de la facture "
                  "(10.00 EUR)."),
        ("BR-33", "Le motif de la remise appliquée à l'ensemble de la facture (10.00 EUR) n'est pas indiqué."),
        ("BR-37", "La catégorie de TVA n'est pas indiquée pour la charge appliquée à l'ensemble de la facture "
                  "(15.00 EUR)."),
        ("BR-38", "Le motif de la charge appliquée à l'ensemble de la facture (15.00 EUR) n'est pas indiqué."),
        ("BR-50", "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de "
                  "paiement n° 1)."),
    ]
    assert [e["recommandation"] for e in entries] == [
        "Indiquez le code de la catégorie de TVA de cette remise, puis relancez la validation.",
        "Indiquez le motif de cette remise, ou le code de ce motif, puis relancez la validation.",
        "Indiquez le code de la catégorie de TVA de cette charge, puis relancez la validation.",
        "Indiquez le motif de cette charge, ou le code de ce motif, puis relancez la validation.",
        "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), puis relancez la validation."]
    assert len({e["message"] for e in entries}) == 5 and len({e["recommandation"] for e in entries}) == 5
    for entry in entries:
        assert_reads_like_plain_french_for_an_invoice(entry["message"], context=entry["regle"])
        assert_reads_like_plain_french_for_an_invoice(entry["recommandation"], context=entry["regle"])


def _item(indicator, text, categories=(("S", "20", "VAT"),), reasons=("Motif exemple",), currency="EUR", position=None):
    """Remise (indicateur faux) ou charge (indicateur vrai) appliquée à l'ensemble de la facture, telle que lue :
    montant, catégories de TVA (code, taux, régime ; code None = élément absent) et motifs."""
    return UblAllowanceCharge(
        charge_indicator_raw=indicator, amount=None if text is None else _amount(text, currency=currency),
        tax_categories=[TaxCategory(category_id=code, percent_raw=percent, percent=Decimal(percent), tax_scheme_id=scheme)
                        for code, percent, scheme in categories],
        location=XmlLocation(path="/ubl:Invoice/cac:AllowanceCharge" + (f"[{position}]" if position else ""), line=60,
                             document_level=True),
        reasons=list(reasons))


def _with_items(*items):
    model = _reference()
    model.all_allowance_charges = list(items)
    return model


def test_document_level_allowances_and_charges_are_designated_without_ambiguity():
    # Une seule remise : aucun rang ; son montant est cité tel que déclaré, avec la devise qu'il déclare.
    single = _with_items(_item("false", "10", categories=(), currency="USD"))
    assert _only(CHECKS["BR-32"](single)).message == (
        "La catégorie de TVA n'est pas indiquée pour la remise appliquée à l'ensemble de la facture (10 USD).")
    # Remises et charges mêlées : chacune est désignée par son rang parmi les éléments de sa sorte, dans l'ordre
    # du document ; les indicateurs « 0 » et « 1 » désignent une remise et une charge ; le signe est conservé.
    mixed = _with_items(
        _item("false", "6.00", reasons=(), position=1), _item("true", "15.00", reasons=(), position=2),
        _item("0", "4.00", reasons=(), position=3), _item("1", "1.50", reasons=(), position=4),
        _item("false", "-2.00", reasons=(), position=5))
    assert _all(CHECKS["BR-33"](mixed)) == [
        "Le motif de la 1re remise appliquée à l'ensemble de la facture (6.00 EUR) n'est pas indiqué.",
        "Le motif de la 2e remise appliquée à l'ensemble de la facture (4.00 EUR) n'est pas indiqué.",
        "Le motif de la 3e remise appliquée à l'ensemble de la facture (-2.00 EUR) n'est pas indiqué."]
    assert _all(CHECKS["BR-38"](mixed)) == [
        "Le motif de la 1re charge appliquée à l'ensemble de la facture (15.00 EUR) n'est pas indiqué.",
        "Le motif de la 2e charge appliquée à l'ensemble de la facture (1.50 EUR) n'est pas indiqué."]
    # Deux remises de même montant : le rang les distingue ; la remise complète n'est pas signalée, mais elle compte
    # dans le rang.
    twins = _with_items(_item("false", "5.00", position=1), _item("false", "5.00", categories=(), position=2),
                        _item("false", "5.00", categories=(), position=3))
    assert _all(CHECKS["BR-32"](twins)) == [
        "La catégorie de TVA n'est pas indiquée pour la 2e remise appliquée à l'ensemble de la facture (5.00 EUR).",
        "La catégorie de TVA n'est pas indiquée pour la 3e remise appliquée à l'ensemble de la facture (5.00 EUR)."]
    # Une remise et une charge : chacune est seule de sa sorte, aucune n'a de rang.
    pair = _with_items(_item("false", "10.00", categories=(), position=1), _item("true", "15.00", categories=(), position=2))
    assert _only(CHECKS["BR-32"](pair)).message == ALLOWANCE_WITHOUT_CATEGORY
    assert _only(CHECKS["BR-37"](pair)).message == CHARGE_WITHOUT_CATEGORY
    # Montant sans devise déclarée : cité seul ; montant absent (impossible après le contrôle de structure) : la
    # désignation s'en passe, sans parenthèses vides.
    bare = _with_items(_item("true", "15.00", reasons=(), currency=None))
    assert _only(CHECKS["BR-38"](bare)).message == (
        "Le motif de la charge appliquée à l'ensemble de la facture (15.00) n'est pas indiqué.")
    without_amount = _with_items(_item("true", None, reasons=()))
    assert _only(CHECKS["BR-38"](without_amount)).message == (
        "Le motif de la charge appliquée à l'ensemble de la facture n'est pas indiqué.")


def test_br_32_and_br_37_have_one_formulation_per_case():
    cases = (
        ("BR-32", "false", "remise", "10.00", ADVICE_ALLOWANCE_CATEGORY, ADVICE_ALLOWANCE_SCHEME),
        ("BR-37", "true", "charge", "15.00", ADVICE_CHARGE_CATEGORY, ADVICE_CHARGE_SCHEME),
    )
    for rule_id, indicator, noun, amount, advice_category, advice_scheme in cases:
        designation = f"{noun} appliquée à l'ensemble de la facture ({amount} EUR)"
        # Catégorie de TVA non indiquée : aucune catégorie, ou catégorie rattachée au régime de la TVA sans code.
        for categories in ((), ((None, "20", "VAT"),), ((None, "20", "VAT"), ("S", "20", "GST"))):
            error = _only(CHECKS[rule_id](_with_items(_item(indicator, amount, categories=categories))))
            assert error.message == f"La catégorie de TVA n'est pas indiquée pour la {designation}."
            assert (error.recommendation, error.received_value) == (advice_category, None)
        # Catégorie hors du régime de la TVA : le régime déclaré est publié à part, jamais dans la phrase.
        error = _only(CHECKS[rule_id](_with_items(_item(indicator, amount, categories=(("S", "20", "GST"),)))))
        assert error.message == f"La catégorie de TVA de la {designation} n'est pas rattachée au régime de la TVA."
        assert (error.recommendation, error.received_value) == (advice_scheme, "GST")
        assert "GST" not in error.message and "GST" not in error.recommendation
    # BR-33 et BR-38 : une seule formulation, que le motif et son code soient absents l'un et l'autre.
    error = _only(CHECKS["BR-33"](_with_items(_item("false", "10.00", reasons=()))))
    assert (error.message, error.recommendation) == (ALLOWANCE_WITHOUT_REASON, ADVICE_ALLOWANCE_REASON)
    error = _only(CHECKS["BR-38"](_with_items(_item("true", "15.00", reasons=()))))
    assert (error.message, error.recommendation) == (CHARGE_WITHOUT_REASON, ADVICE_CHARGE_REASON)


def test_br_50_designates_the_payment_means_by_its_rank_in_the_document():
    def means(account_id, position):
        return PaymentMeans(
            code_raw="30", payee_account_present=True, payee_account_id=account_id, payee_account_line=73,
            source_line=70, location=XmlLocation(path=f"/ubl:Invoice/cac:PaymentMeans[{position}]", line=70,
                                                 document_level=True))

    model = _reference()
    model.payment_means = [means("FR76", 1), means(None, 2), means("  ", 3)]
    assert _all(CHECKS["BR-50"](model)) == [
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 2).",
        "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement (moyen de paiement n° 3)."]
    assert {error.recommendation for error in CHECKS["BR-50"](model)} == {ADVICE_ACCOUNT}
