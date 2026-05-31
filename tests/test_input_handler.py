# tests/test_input_handler.py
# Tests unitaires de l'Input Handler

import os
import pytest
from pipeline.input_handler import check_file, InputError


# --- Chemin vers les fixtures de test ---
FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def get_fixture(filename):
    """Retourne le chemin complet vers un fichier de test."""
    return os.path.join(FIXTURES_DIR, filename)


# ============================================================
# TESTS : fichier valide
# ============================================================

def test_fichier_valide():
    """Un fichier XML valide doit passer sans erreur."""
    chemin = get_fixture("valid_ubl.xml")
    resultat = check_file(chemin)
    assert resultat == os.path.abspath(chemin)


# ============================================================
# TESTS : IRR_EMPTY_FILE
# ============================================================

def test_fichier_inexistant():
    """Un fichier qui n'existe pas doit lever IRR_EMPTY_FILE."""
    with pytest.raises(InputError) as exc_info:
        check_file("fichier_qui_nexiste_pas.xml")
    assert exc_info.value.code == "IRR_EMPTY_FILE"


def test_fichier_vide():
    """Un fichier vide doit lever IRR_EMPTY_FILE."""
    chemin = get_fixture("empty.xml")
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_EMPTY_FILE"


# ============================================================
# TESTS : IRR_TYPE
# ============================================================

def test_extension_invalide():
    """Une extension .txt doit lever IRR_TYPE."""
    chemin = get_fixture("wrong_extension.txt")
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_TYPE"


# ============================================================
# TESTS : IRR_NOT_XML
# ============================================================

def test_not_xml_content():
    """Un fichier .xml contenant du texte brut (non XML) doit lever IRR_NOT_XML."""
    chemin = get_fixture("not_xml_content.xml")
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_NOT_XML"


# ============================================================
# TESTS : IRR_XML_MALFORMED
# ============================================================

def test_xml_malformed_syntax():
    """Un XML avec balise non fermée doit lever IRR_XML_MALFORMED."""
    chemin = get_fixture("malformed_syntax.xml")
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


# ============================================================
# TESTS : IRR_XML_INVALID_CHAR
# ============================================================

def test_xml_invalid_char():
    """Un XML avec caractère interdit (null byte) doit lever IRR_XML_INVALID_CHAR."""
    chemin = get_fixture("forbidden_char.xml")
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_INVALID_CHAR"


# ============================================================
# TESTS : IRR_TAILLE
# ============================================================

def test_fichier_trop_grand(tmp_path):
    """Un fichier dépassant 120 Mo doit lever IRR_TAILLE."""
    gros_fichier = tmp_path / "gros.xml"
    # Créer un fichier de 121 Mo
    with open(gros_fichier, "wb") as f:
        f.write(b"x" * (121 * 1024 * 1024))
    with pytest.raises(InputError) as exc_info:
        check_file(str(gros_fichier))
    assert exc_info.value.code == "IRR_TAILLE"