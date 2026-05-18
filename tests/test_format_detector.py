# tests/test_format_detector.py
# Tests unitaires de la détection de format

import os
import pytest
from pipeline.format_detector import (
    detect_format,
    FormatDetectionError,
    FORMAT_UBL,
    FORMAT_CII,
    FORMAT_UNKNOWN,
)

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def get_fixture(filename):
    return os.path.join(FIXTURES_DIR, filename)


# ============================================================
# TESTS : format UBL
# ============================================================

def test_detect_ubl():
    """Une facture UBL doit être détectée comme FORMAT_UBL."""
    result = detect_format(get_fixture("valid_ubl.xml"))
    assert result == FORMAT_UBL


# ============================================================
# TESTS : format CII
# ============================================================

def test_detect_cii():
    """Une facture CII doit être détectée comme FORMAT_CII."""
    result = detect_format(get_fixture("valid_cii.xml"))
    assert result == FORMAT_CII


# ============================================================
# TESTS : format inconnu
# ============================================================

def test_detect_unknown():
    """Un XML sans namespace reconnu doit retourner FORMAT_UNKNOWN."""
    result = detect_format(get_fixture("unknown_format.xml"))
    assert result == FORMAT_UNKNOWN


# ============================================================
# TESTS : erreur
# ============================================================

def test_detect_malformed():
    """Un XML mal formé doit lever FormatDetectionError."""
    with pytest.raises(FormatDetectionError):
        detect_format(get_fixture("malformed.xml"))