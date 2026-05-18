# tests/test_xsd_validator.py
# Tests unitaires de la validation XSD

import os
import pytest
from pipeline.xsd_validator import validate_xsd, XsdValidationResult

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def get_fixture(filename):
    return os.path.join(FIXTURES_DIR, filename)


def test_facture_valide_passe_xsd():
    """Une facture UBL valide doit passer le XSD sans erreur."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert isinstance(result, XsdValidationResult)
    assert result.is_valid is True
    assert len(result.errors) == 0


def test_facture_invalide_echoue_xsd():
    """Une facture avec structure incorrecte doit échouer au XSD."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.is_valid is False
    assert len(result.errors) > 0


def test_erreur_xsd_a_code_irr_syntax():
    """Chaque erreur XSD doit avoir le code officiel IRR_SYNTAX."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    for error in result.errors:
        assert error.code == "IRR_SYNTAX"


def test_erreur_xsd_a_message_non_vide():
    """Chaque erreur XSD doit avoir un message explicatif."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    for error in result.errors:
        assert error.message != ""


def test_has_errors_vrai_si_invalide():
    """has_errors() doit retourner True si la facture est invalide."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors() is True


def test_has_errors_faux_si_valide():
    """has_errors() doit retourner False si la facture est valide."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert result.has_errors() is False