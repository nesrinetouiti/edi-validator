# tests/test_rules_validator.py
# Tests des règles métier — Partie 1 : BR-1, BR-2, BR-3, BR-5, BR-S-9

import pytest
from models.invoice import Invoice, Party, TaxSubtotal
from pipeline.rules_validator import validate_rules


def make_valid_invoice():
    """Facture de base valide — point de départ pour tous les tests."""
    return Invoice(
        invoice_id="FAC-2024-001",
        issue_date="2024-01-15",
        invoice_type_code="380",
        currency_code="EUR",
        customization_id="urn:cen.eu:en16931:2017",
        seller=Party(siren="123456789", country_code="FR"),
        buyer=Party(siren="987654321", country_code="FR"),
        total_ht=1000.0,
        total_tva=200.0,
        tax_subtotals=[
            TaxSubtotal(
                taxable_amount=1000.0,
                tax_amount=200.0,
                tax_rate=20.0,
                tax_category="S"
            )
        ],
        format_detected="UBL 2.1"
    )


# ============================================================
# BR-1 : CustomizationID obligatoire
# ============================================================

def test_br1_passe_si_present():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-1" not in rule_ids


def test_br1_echoue_si_absent():
    invoice = make_valid_invoice()
    invoice.customization_id = None
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-1" in rule_ids


# ============================================================
# BR-2 : Numéro de facture obligatoire
# ============================================================

def test_br2_passe_si_present():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-2" not in rule_ids


def test_br2_echoue_si_absent():
    invoice = make_valid_invoice()
    invoice.invoice_id = None
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-2" in rule_ids


# ============================================================
# BR-3 : Date d'émission obligatoire
# ============================================================

def test_br3_passe_si_present():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-3" not in rule_ids


def test_br3_echoue_si_absent():
    invoice = make_valid_invoice()
    invoice.issue_date = None
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-3" in rule_ids


# ============================================================
# BR-5 : Code devise obligatoire
# ============================================================

def test_br5_passe_si_present():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-5" not in rule_ids


def test_br5_echoue_si_absent():
    invoice = make_valid_invoice()
    invoice.currency_code = None
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-5" in rule_ids


# ============================================================
# BR-S-9 : TVA = Base × Taux / 100, tolérance ±0,01
# ============================================================

def test_br_s9_passe_si_calcul_correct():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-S-9" not in rule_ids


def test_br_s9_echoue_si_tva_incorrecte():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_amount = 205.0  # attendu 200.0
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-S-9" in rule_ids


def test_br_s9_passe_avec_tolerance_arrondi():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_amount = 200.005  # dans la tolérance ±0,01
    result = validate_rules(invoice)
    rule_ids = [e.rule_id for e in result.errors]
    assert "BR-S-9" not in rule_ids


def test_br_s9_erreur_contient_valeurs_recue_et_attendue():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_amount = 205.0
    result = validate_rules(invoice)
    br_s9_errors = [e for e in result.errors if e.rule_id == "BR-S-9"]
    assert len(br_s9_errors) == 1
    assert br_s9_errors[0].received_value == "205.0"
    assert br_s9_errors[0].expected_value == "200.0"


# ============================================================
# Facture entièrement valide — aucune erreur
# ============================================================

def test_facture_valide_aucune_erreur():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert result.is_valid is True
    assert len(result.errors) == 0
# ============================================================
# G1.01 — Type de facture autorisé
# ============================================================

def test_g1_01_passe_si_type_valide():
    invoice = make_valid_invoice()
    invoice.invoice_type_code = "380"
    result = validate_rules(invoice)
    assert "G1.01" not in [e.rule_id for e in result.errors]


def test_g1_01_echoue_si_type_invalide():
    invoice = make_valid_invoice()
    invoice.invoice_type_code = "999"
    result = validate_rules(invoice)
    assert "G1.01" in [e.rule_id for e in result.errors]


# ============================================================
# G1.05 — Format du numéro de facture
# ============================================================

def test_g1_05_passe_si_numero_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.05" not in [e.rule_id for e in result.errors]


def test_g1_05_echoue_si_trop_long():
    invoice = make_valid_invoice()
    invoice.invoice_id = "A" * 36
    result = validate_rules(invoice)
    assert "G1.05" in [e.rule_id for e in result.errors]


def test_g1_05_echoue_si_espace_debut():
    invoice = make_valid_invoice()
    invoice.invoice_id = " FAC-001"
    result = validate_rules(invoice)
    assert "G1.05" in [e.rule_id for e in result.errors]


def test_g1_05_echoue_si_espaces_consecutifs():
    invoice = make_valid_invoice()
    invoice.invoice_id = "FAC  001"
    result = validate_rules(invoice)
    assert "G1.05" in [e.rule_id for e in result.errors]


# ============================================================
# G1.07 — Date antérieure ou égale à aujourd'hui
# ============================================================

def test_g1_07_passe_si_date_passee():
    invoice = make_valid_invoice()
    invoice.issue_date = "2024-01-15"
    result = validate_rules(invoice)
    assert "G1.07" not in [e.rule_id for e in result.errors]


def test_g1_07_echoue_si_date_future():
    invoice = make_valid_invoice()
    invoice.issue_date = "2099-01-15"
    result = validate_rules(invoice)
    assert "G1.07" in [e.rule_id for e in result.errors]


# ============================================================
# G1.09 — Format YYYY-MM-DD obligatoire en UBL
# ============================================================

def test_g1_09_passe_si_format_correct():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.09" not in [e.rule_id for e in result.errors]


def test_g1_09_echoue_si_format_cii():
    invoice = make_valid_invoice()
    invoice.issue_date = "20240115"
    result = validate_rules(invoice)
    assert "G1.09" in [e.rule_id for e in result.errors]


def test_g1_09_echoue_si_format_francais():
    invoice = make_valid_invoice()
    invoice.issue_date = "15/01/2024"
    result = validate_rules(invoice)
    assert "G1.09" in [e.rule_id for e in result.errors]


# ============================================================
# G1.10 — Code devise ISO 4217
# ============================================================

def test_g1_10_passe_si_eur():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.10" not in [e.rule_id for e in result.errors]


def test_g1_10_echoue_si_euro_mal_ecrit():
    invoice = make_valid_invoice()
    invoice.currency_code = "EURO"
    result = validate_rules(invoice)
    assert "G1.10" in [e.rule_id for e in result.errors]


def test_g1_10_echoue_si_symbole():
    invoice = make_valid_invoice()
    invoice.currency_code = "€"
    result = validate_rules(invoice)
    assert "G1.10" in [e.rule_id for e in result.errors]


# ============================================================
# G1.14 — Format des montants
# ============================================================

def test_g1_14_passe_si_montants_valides():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.14" not in [e.rule_id for e in result.errors]


def test_g1_14_echoue_si_virgule_decimale():
    invoice = make_valid_invoice()
    invoice.total_ht = "1000,00"
    result = validate_rules(invoice)
    assert "G1.14" in [e.rule_id for e in result.errors]


# ============================================================
# G1.24 — Taux de TVA autorisé
# ============================================================

def test_g1_24_passe_si_taux_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.24" not in [e.rule_id for e in result.errors]


def test_g1_24_echoue_si_taux_inexistant():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_rate = 15.0
    result = validate_rules(invoice)
    assert "G1.24" in [e.rule_id for e in result.errors]


def test_g1_24_passe_si_taux_dom():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_rate = 8.5
    result = validate_rules(invoice)
    assert "G1.24" not in [e.rule_id for e in result.errors]
# ============================================================
# G1.36 — Année entre 2000 et 2099
# ============================================================

def test_g1_36_passe_si_annee_valide():
    invoice = make_valid_invoice()
    invoice.issue_date = "2024-01-15"
    result = validate_rules(invoice)
    assert "G1.36" not in [e.rule_id for e in result.errors]


def test_g1_36_echoue_si_annee_trop_ancienne():
    invoice = make_valid_invoice()
    invoice.issue_date = "1999-12-31"
    result = validate_rules(invoice)
    assert "G1.36" in [e.rule_id for e in result.errors]


def test_g1_36_echoue_si_annee_trop_future():
    invoice = make_valid_invoice()
    invoice.issue_date = "2100-01-01"
    result = validate_rules(invoice)
    assert "G1.36" in [e.rule_id for e in result.errors]


# ============================================================
# G2.01 — Code pays ISO 3166 alpha-2
# ============================================================

def test_g2_01_passe_si_code_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G2.01" not in [e.rule_id for e in result.errors]


def test_g2_01_echoue_si_code_trois_lettres():
    invoice = make_valid_invoice()
    invoice.seller.country_code = "FRA"
    result = validate_rules(invoice)
    assert "G2.01" in [e.rule_id for e in result.errors]


def test_g2_01_echoue_si_code_minuscule():
    invoice = make_valid_invoice()
    invoice.buyer.country_code = "fr"
    result = validate_rules(invoice)
    assert "G2.01" in [e.rule_id for e in result.errors]


# ============================================================
# G2.31 — Catégorie de TVA valide
# ============================================================

def test_g2_31_passe_si_categorie_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G2.31" not in [e.rule_id for e in result.errors]


def test_g2_31_echoue_si_categorie_invalide():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_category = "L"
    result = validate_rules(invoice)
    assert "G2.31" in [e.rule_id for e in result.errors]


def test_g2_31_passe_avec_categorie_ae():
    invoice = make_valid_invoice()
    invoice.tax_subtotals[0].tax_category = "AE"
    result = validate_rules(invoice)
    assert "G2.31" not in [e.rule_id for e in result.errors]


# ============================================================
# G1.12 — Devise étrangère → BT-111 obligatoire
# ============================================================

def test_g1_12_non_applicable_si_eur():
    invoice = make_valid_invoice()
    invoice.currency_code = "EUR"
    invoice.total_tva_eur = None
    result = validate_rules(invoice)
    assert "G1.12" not in [e.rule_id for e in result.errors]


def test_g1_12_echoue_si_devise_etrangere_sans_bt111():
    invoice = make_valid_invoice()
    invoice.currency_code = "USD"
    invoice.total_tva_eur = None
    result = validate_rules(invoice)
    assert "G1.12" in [e.rule_id for e in result.errors]


def test_g1_12_passe_si_devise_etrangere_avec_bt111():
    invoice = make_valid_invoice()
    invoice.currency_code = "USD"
    invoice.total_tva_eur = 200.0
    result = validate_rules(invoice)
    assert "G1.12" not in [e.rule_id for e in result.errors]


# ============================================================
# G1.15 — Format des quantités
# ============================================================

def test_g1_15_passe_si_quantite_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.15" not in [e.rule_id for e in result.errors]


def test_g1_15_echoue_si_virgule():
    from models.invoice import InvoiceLine
    invoice = make_valid_invoice()
    invoice.invoice_lines = [InvoiceLine(line_id="1", quantity="10,5")]
    result = validate_rules(invoice)
    assert "G1.15" in [e.rule_id for e in result.errors]


# ============================================================
# G1.16 — Format des prix unitaires
# ============================================================

def test_g1_16_passe_si_prix_valide():
    invoice = make_valid_invoice()
    result = validate_rules(invoice)
    assert "G1.16" not in [e.rule_id for e in result.errors]


def test_g1_16_echoue_si_prix_negatif():
    from models.invoice import InvoiceLine
    invoice = make_valid_invoice()
    invoice.invoice_lines = [InvoiceLine(line_id="1", unit_price=-10.0)]
    result = validate_rules(invoice)
    assert "G1.16" in [e.rule_id for e in result.errors]


# ============================================================
# G6.25 — Date fin période > date début
# ============================================================

def test_g6_25_non_applicable_sans_periode():
    invoice = make_valid_invoice()
    invoice.invoice_period = None
    result = validate_rules(invoice)
    assert "G6.25" not in [e.rule_id for e in result.errors]


def test_g6_25_passe_si_fin_apres_debut():
    from models.invoice import InvoicePeriod
    invoice = make_valid_invoice()
    invoice.invoice_period = InvoicePeriod(
        start_date="2024-01-01",
        end_date="2024-01-31"
    )
    result = validate_rules(invoice)
    assert "G6.25" not in [e.rule_id for e in result.errors]


def test_g6_25_echoue_si_fin_avant_debut():
    from models.invoice import InvoicePeriod
    invoice = make_valid_invoice()
    invoice.invoice_period = InvoicePeriod(
        start_date="2024-02-01",
        end_date="2024-01-01"
    )
    result = validate_rules(invoice)
    assert "G6.25" in [e.rule_id for e in result.errors]


def test_g6_25_echoue_si_fin_egale_debut():
    from models.invoice import InvoicePeriod
    invoice = make_valid_invoice()
    invoice.invoice_period = InvoicePeriod(
        start_date="2024-01-15",
        end_date="2024-01-15"
    )
    result = validate_rules(invoice)
    assert "G6.25" in [e.rule_id for e in result.errors]