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

# Liste fermée des règles livrées, dans l'ordre d'exécution (écrite à la main).
LOT1_RULE_IDS = (SR014, DT097, DT037, BR02, BR03, BR04, BR05)
LOT2_RULE_IDS = (SR477, SR478, SR479, SR480, SR481, SR482, SR483, SR484, SR485)
# R18, lot 2 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS, sept règles) : les neuf gardes suivent.
LOT3_RULE_IDS = (SR486, SR487, SR488, SR489, SR490, SR491, SR492, SR493, SR494)
GUARD_IDS = LOT2_RULE_IDS + LOT3_RULE_IDS                           # les dix-huit gardes, ordre du fichier source
# R18, lot 3 — attendu actualisé (avant : LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS, seize règles) : les neuf gardes du lot 3 suivent.
LOT_RULE_IDS = LOT1_RULE_IDS + LOT2_RULE_IDS + LOT3_RULE_IDS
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
    "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494")
LOT_SIZE = 25                                                       # R18, lot 3 — avant : 16 (lot 2 — avant : 7 règles appelées)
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

CHECKS = {rule_id: function for _impl, rule_id, _cov, function in cii.IMPLEMENTATIONS}
IMPLEMENTATION_OF = {rule_id: implementation_id for implementation_id, rule_id, _c, _f in cii.IMPLEMENTATIONS}

EVALUATED = (cii.SCOPE_EVALUATED, None)
NOT_APPLICABLE = (cii.SCOPE_NOT_APPLICABLE, cn_rules.MOTIF_CONTEXT_ABSENT)
MULTIPLE_VALUES = (cii.SCOPE_NOT_EVALUABLE, cn_rules.MOTIF_MULTIPLE_VALUES)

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
}
# Occurrences multiples d'une donnée du lot : refusées par la structure D16B, avant toute règle.
STOPPED_BY_STRUCTURE = (
    "cii_r18_br02_numero_en_double.xml", "cii_r18_br03_deux_dates_emission.xml",
    "cii_r18_br05_devise_en_double.xml", "cii_structure_type_en_double.xml",
    # Lot 2 (ajout) : un montant vide n'est pas un décimal — refusé par la structure avant toute garde.
    "cii_r18_gardes_montant_vide.xml",
    # Lot 3 (ajout) : même cas sur le montant à payer.
    "cii_r18_gardes_montant_a_payer_vide.xml",
)

MOTIF_TEXT = "l'élément concerné par la règle est absent du document"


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
    assert len(set(LOT_IMPLEMENTATION_IDS)) == len(LOT_IMPLEMENTATION_IDS) == LOT_SIZE == 25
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
    guards = tuple(rule for rule in LOT_RULE_IDS if LOT_COVERAGE[rule] is None)
    # R18, lot 3 — attendu actualisé (avant : guards == LOT2_RULE_IDS, 9 gardes) : dix-huit, celles des lots 2 et 3.
    assert guards == GUARD_IDS == cii.GUARD_RULE_IDS and len(guards) == 18      # gardes : comptées à part
    assert coverages == {"COV-CII-02", "COV-CII-03", "COV-CII-04"}
    assert complements == {"SYN-CII-03", "SYN-CII-04", "SYN-CII-05"}
    # Registre : le ruleset commun CII porte la composition, activé, pour le modèle du parser CII.
    ruleset = get_ruleset(RULESET)
    assert ruleset.implementation_ids == LOT_IMPLEMENTATION_IDS and ruleset.enabled is True
    assert ruleset.required_model_types == ("CiiInvoice",) and ruleset.required_parser_ids == ("cii_invoice",)
    assert ruleset.normative_source_refs == (cii.SOURCE_REF,) and ruleset.code_list_refs == ()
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
    assert set(report_generator.PARTIAL_SCOPE_PROFILES) == {
        "EN16931_CORE_UBL_CREDITNOTE", "EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", PROFILE_ID}


def _flat(text):
    """Texte sans blancs ni marques de commentaire : compare un test recopié sur plusieurs lignes."""
    return re.sub(r"[#\s]", "", text)


def test_official_tests_are_copied_in_the_module_and_match_the_source_when_present():
    source_code = (PROJECT_ROOT / "rules" / "common" / "en16931_cii_invoice.py").read_text(encoding="utf-8")
    flat = _flat(source_code)
    for rule_id, (assert_line, context_line, context, test) in OFFICIAL_ASSERTIONS.items():
        assert _flat(test) in flat, rule_id                                   # test officiel recopié dans le module
        assert f"ligne {assert_line}" in source_code, rule_id                 # avec le numéro de ligne de l'assertion
        assert f"ligne {context_line}" in source_code or f"l.{context_line}" in source_code, rule_id
    # R18, lot 2 — attendu actualisé (avant : dix assertions) : dix-neuf, les neuf gardes comprises.
    # R18, lot 3 — attendu actualisé (avant : dix-neuf assertions) : vingt-huit, les neuf gardes du lot 3 comprises.
    assert set(OFFICIAL_ASSERTIONS) == set(LOT_RULE_IDS) | set(INTERCEPTED) and len(OFFICIAL_ASSERTIONS) == 28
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
    assert trace.rule_scope.called == LOT_RULE_IDS and trace.rule_scope.evaluated == LOT_RULE_IDS
    assert trace.rule_scope.not_applicable == () and trace.rule_scope.not_evaluable == ()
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
        "mention": ("Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (25 règle(s) "
                    "évaluée(s)). La conformité complète à EN 16931 (CII D16B) n'a pas été établie."),
        "regles_appelees": 25, "regles_applicables": 25, "regles_evaluees": 25, "regles_non_evaluees": 0,
        "regles_en_violation": 0, "violations": 0, "detail_non_evaluees": [],
    }
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


@pytest.mark.parametrize("fixture", sorted(FIXTURE_VIOLATIONS))
def test_fixture_violations_and_scope_through_the_real_pipeline(tmp_path, fixture):
    violations, not_applicable = FIXTURE_VIOLATIONS[fixture]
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
    assert trace.rule_scope.evaluated == tuple(r for r in LOT_RULE_IDS if r not in not_applicable)
    assert trace.rule_scope.not_applicable == tuple((r, "CONTEXTE_ABSENT") for r in not_applicable)
    assert trace.rule_scope.not_evaluable == ()
    assert not set(violations) & set(not_applicable)
    scope = report["portee_validation"]
    assert scope["referentiel"] == REFERENTIAL and scope["couverture"] == "PARTIELLE"
    # R18, lot 2 — attendu actualisé (avant : 7 règles appelées) : LOT_SIZE = 16.
    assert scope["regles_appelees"] == LOT_SIZE and scope["regles_evaluees"] == LOT_SIZE - len(not_applicable)
    assert scope["regles_applicables"] == LOT_SIZE - len(not_applicable)
    assert scope["regles_non_evaluees"] == len(not_applicable)
    assert scope["violations"] == len(violations) and scope["regles_en_violation"] == len(set(violations))
    assert scope["detail_non_evaluees"] == [
        {"regle": r, "statut": "NON_APPLICABLE", "motif": "CONTEXTE_ABSENT", "explication": MOTIF_TEXT}
        for r in not_applicable]
    assert "conformité complète" not in scope["mention"] or "n'a pas été établie" in scope["mention"]
    assert _written(report) == {key: value for key, value in report.items() if key != "_filepath"}


def test_fixture_table_covers_every_lot_fixture():
    on_disk = sorted(path.name for path in SYN.glob("cii_r18_*.xml"))
    listed = sorted(name for name in list(FIXTURE_VIOLATIONS) + list(STOPPED_BY_STRUCTURE) if name.startswith("cii_r18_"))
    # R18, lot 2 — attendu actualisé (avant : 31 fixtures « cii_r18_ ») : 45, les 14 fixtures du lot 2 comprises.
    # R18, lot 3 — attendu actualisé (avant : 45 fixtures « cii_r18_ ») : 59, les 14 fixtures du lot 3 comprises.
    assert on_disk == listed and len(on_disk) == 59
    # Chaque règle livrée a au moins une fixture qui la viole seule, et la fixture multi-erreurs les viole toutes.
    for rule_id in LOT_RULE_IDS:
        assert any(set(v) == {rule_id} for v, _na in FIXTURE_VIOLATIONS.values()) or rule_id == SR014, rule_id
    # R18, lot 2 — attendu actualisé (avant : « == set(LOT_RULE_IDS) », qui ne comptait que le lot 1) : une fixture
    # multi-erreurs par lot.
    assert set(FIXTURE_VIOLATIONS["cii_r18_lot1_multi_erreurs.xml"][0]) == set(LOT1_RULE_IDS)
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_multi_erreurs.xml"][0] == list(LOT2_RULE_IDS)
    # Lot 3 (ajout) : une fixture multi-erreurs pour le lot, une pour les dix-huit gardes.
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_lot3_multi_erreurs.xml"][0] == list(LOT3_RULE_IDS)
    assert FIXTURE_VIOLATIONS["cii_r18_gardes_dix_huit_erreurs.xml"][0] == list(GUARD_IDS)


@pytest.mark.parametrize("name", OFFICIAL_READ)
def test_official_cen_examples_pass_the_lot_without_any_violation(tmp_path, name):
    """Les exemples officiels CEN qui atteignent les règles (spécification exacte, valides au schéma D16B)
    passent les vingt-cinq règles (sept du lot 1, dix-huit gardes des lots 2 et 3) sans aucune violation."""
    report = _run(OFFICIAL / name, tmp_path, service_context=TARGET).report
    assert report["xsd_status"] == "PASSED" and report["ruleset_used"] == [RULESET]
    assert report["erreurs"] == [] and report["compliance_status"] == "COMPLIANT" and report["code_statut"] == 250
    scope = report["portee_validation"]
    # R18, lot 2 — attendu actualisé (avant : 7 règles appelées, 7 évaluées) : 16 et 16 — chaque exemple officiel lu porte un bloc de totaux.
    # R18, lot 3 — attendu actualisé (avant : 16 règles appelées, 16 évaluées) : 25 et 25.
    assert scope["regles_appelees"] == 25 and scope["regles_evaluees"] == 25 and scope["violations"] == 0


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
    assert report["portee_validation"]["mention"] == (
        "Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. La conformité à "
        "EN 16931 (CII D16B) n'a pas été établie.")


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
    assert reached == len(FIXTURE_VIOLATIONS) + len(OFFICIAL_READ) == 78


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
        assert report["ruleset_used"] == ([RULESET] if context is TARGET else [])
    assert spies.rules_called() == set(LOT_IMPLEMENTATION_IDS)                 # les règles CII, et elles seules
    assert all(spies.rules[key] == 1 for key in LOT_IMPLEMENTATION_IDS)        # sous la seule cible D16B
    assert spies.parsers == {"ubl_invoice": 0, "ubl_creditnote": 0, "cii_invoice": 1, "ubl_invoice_en16931": 0}
    assert spies.steps["dispatch_rules"] == 1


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
        assert cii.evaluation_scope(implementation_id, invoice) == EVALUATED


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
    assert trace.rule_scope.evaluated == tuple(r for r in LOT_RULE_IDS if r != BR02)
    assert trace.rule_scope.not_evaluable == ((BR02, "VALEURS_MULTIPLES"),)
    scope = report["portee_validation"]
    # R18, lot 2 — attendu actualisé (avant : 7 appelées, 6 évaluées, 7 applicables, « (6 règle(s) évaluée(s)) ») : 16, 15, 16.
    # R18, lot 3 — attendu actualisé (avant : 16 appelées, 15 évaluées, 16 applicables, « (15 règle(s) évaluée(s)) ») : 25, 24, 25.
    assert scope["regles_appelees"] == 25 and scope["regles_evaluees"] == 24 and scope["regles_non_evaluees"] == 1
    assert scope["regles_applicables"] == 25 and scope["violations"] == 0
    assert scope["detail_non_evaluees"] == [{
        "regle": BR02, "statut": "NON_EVALUABLE", "motif": "VALEURS_MULTIPLES",
        "explication": "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté"}]
    assert "(24 règle(s) évaluée(s))" in scope["mention"]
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
        assert len(summary.evaluated) == LOT_SIZE - 1 and summary.violation_count == 0   # R18, lot 2 — avant : 6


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
    assert cii.IMPLEMENTATION_IDS[7:] == tuple("EN16931-CII." + rule for rule in GUARD_IDS)   # lot 3 — avant : LOT2_RULE_IDS
    assert get_ruleset(RULESET).implementation_ids[7:] == cii.IMPLEMENTATION_IDS[7:]
    for implementation_id, rule_id, coverage, function in cii.IMPLEMENTATIONS[7:]:
        assert coverage is None and rule_id in GUARDS                        # ni couverture métier, ni complément
        assert dispatcher.IMPLEMENTATION_BINDINGS[implementation_id] is function
        assert function.__name__ == "check_cii_sr_" + rule_id[-3:]
    assert len({function for function in GUARD_FUNCTIONS.values()}) == 18    # lot 3 — avant : 9 ; dix-huit fonctions distinctes
    # Compteurs cumulés du profil après le lot 3 : 3 couvertures métier, 3 compléments, 18 gardes, 0 liste de codes,
    # 25 règles exécutées, 3 interceptées.
    identifiers = [coverage for _i, _r, coverage, _f in cii.IMPLEMENTATIONS]
    assert len({c for c in identifiers if c and c.startswith("COV-CII-")}) == 3
    assert len({c for c in identifiers if c and c.startswith("SYN-CII-")}) == 3
    # R18, lot 3 — attendu actualisé (avant : 9 gardes, 16 règles exécutées) : 18 et 25.
    assert identifiers.count(None) == 18 and len(cii.IMPLEMENTATIONS) == 25 and len(cii.INTERCEPTED_UPSTREAM) == 3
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
    assert _rules(result.report) == list(LOT1_RULE_IDS) + [SR480, SR482]
    assert result.trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert result.report["portee_validation"]["regles_en_violation"] == 9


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
    assert cii.IMPLEMENTATION_IDS[16:] == tuple("EN16931-CII." + rule for rule in LOT3_RULE_IDS)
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
    assert len(cii.IMPLEMENTATIONS) == len(set(cii.IMPLEMENTATION_IDS)) == 25
    assert len({function for _i, _r, _c, function in cii.IMPLEMENTATIONS}) == 25          # fonctions distinctes
    assert len(cii.INTERCEPTED_UPSTREAM) == 3
    assert sorted({c for c in identifiers if c and c.startswith("COV-CII-")}) == [
        "COV-CII-02", "COV-CII-03", "COV-CII-04"]
    assert sorted({c for c in identifiers if c and c.startswith("SYN-CII-")}) == [
        "SYN-CII-03", "SYN-CII-04", "SYN-CII-05"]
    assert identifiers.count(None) == len(cii.GUARD_RULE_IDS) == 18
    assert [rule for _i, rule, coverage, _f in cii.IMPLEMENTATIONS if coverage is None] == list(GUARD_IDS)
    # Aucune règle de liste de codes : le ruleset n'en référence aucune ; hors gardes, sept règles (lot 1).
    assert get_ruleset(RULESET).code_list_refs == ()
    assert len(identifiers) - identifiers.count(None) == 7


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
    assert _rules(result.report) == list(LOT1_RULE_IDS) + [SR482, SR487, SR493]
    assert result.trace.rule_result.executed_implementation_ids == LOT_IMPLEMENTATION_IDS
    assert result.report["portee_validation"]["regles_appelees"] == 25
    assert result.report["portee_validation"]["regles_en_violation"] == 10
