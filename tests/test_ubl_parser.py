# tests/test_ubl_parser.py
# Tests unitaires du parser UBL

import os
import pytest
from parsers.ubl_parser import parse_ubl
from models.invoice import Invoice

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def get_fixture(filename):
    return os.path.join(FIXTURES_DIR, filename)


def test_parse_ubl_retourne_invoice():
    """Le parser doit retourner un objet Invoice."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert isinstance(result, Invoice)


def test_parse_ubl_invoice_id():
    """BT-1 : le numéro de facture doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.invoice_id == "FAC-2024-001"


def test_parse_ubl_issue_date():
    """BT-2 : la date d'émission doit être extraite."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.issue_date == "2024-01-15"


def test_parse_ubl_currency():
    """BT-5 : le code devise doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.currency_code == "EUR"


def test_parse_ubl_invoice_type():
    """BT-3 : le type de facture doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.invoice_type_code == "380"


def test_parse_ubl_customization_id():
    """BT-24 : l'identifiant de spécification doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.customization_id == "urn:cen.eu:en16931:2017"


def test_parse_ubl_seller_siren():
    """BT-30 : le SIREN du vendeur doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.seller is not None
    assert result.seller.siren == "123456789"


def test_parse_ubl_buyer_siren():
    """BT-47 : le SIREN de l'acheteur doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.buyer is not None
    assert result.buyer.siren == "987654321"


def test_parse_ubl_total_tva():
    """BT-110 : le montant total TVA doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.total_tva == 200.0


def test_parse_ubl_total_ht():
    """BT-109 : le montant total HT doit être extrait."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.total_ht == 1000.0


def test_parse_ubl_tax_subtotals():
    """Les ventilations TVA doivent être extraites pour BR-S-9."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert len(result.tax_subtotals) == 1
    ts = result.tax_subtotals[0]
    assert ts.taxable_amount == 1000.0
    assert ts.tax_amount == 200.0
    assert ts.tax_rate == 20.0
    assert ts.tax_category == "S"


def test_parse_ubl_format_detected():
    """Le format détecté doit être 'UBL 2.1'."""
    result = parse_ubl(get_fixture("valid_ubl.xml"))
    assert result.format_detected == "UBL 2.1"