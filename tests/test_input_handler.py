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


# ============================================================
# TESTS : rejet des déclarations DOCTYPE (durcissement DTD/entités)
# ============================================================
# Le fichier valide sans DOCTYPE est déjà couvert par test_fichier_valide()
# ci-dessus (fixtures/valid_ubl.xml ne contient aucun DOCTYPE).

def _ecrire_xml_temporaire(tmp_path, nom_fichier, contenu):
    """Écrit un fichier XML temporaire (jamais commité) pour les tests DOCTYPE/entités."""
    chemin = tmp_path / nom_fichier
    chemin.write_text(contenu, encoding="utf-8")
    return str(chemin)


def test_doctype_dtd_interne_sans_entite_rejete(tmp_path):
    """Un DOCTYPE interne sans entité doit être rejeté (IRR_XML_MALFORMED)."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ELEMENT Invoice ANY>\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_dtd_interne.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"
    assert "DOCTYPE" in exc_info.value.message


def test_doctype_entite_interne_rejete(tmp_path):
    """Un DOCTYPE avec une entité interne doit être rejeté (IRR_XML_MALFORMED)."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY societe "Societe ABC">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&societe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_entite_interne.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


def test_doctype_entite_externe_locale_rejete(tmp_path):
    """Un DOCTYPE avec une entité externe locale (SYSTEM file://) doit être rejeté."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY xxe SYSTEM "file:///etc/passwd">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&xxe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_entite_externe_locale.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


def test_doctype_entite_externe_reseau_rejete(tmp_path):
    """Un DOCTYPE avec une entité externe réseau (SYSTEM http://) doit être rejeté."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY xxe SYSTEM "http://169.254.169.254/latest/meta-data/">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&xxe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_entite_externe_reseau.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


def test_doctype_entite_externe_relative_rejete(tmp_path):
    """Un DOCTYPE avec une entité vers un fichier local relatif doit être rejeté."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY xxe SYSTEM "schemas/F1BASE_UBL-invoice-2.1.xsd">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&xxe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_entite_externe_relative.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


def test_doctype_sous_ensemble_externe_rejete(tmp_path):
    """Un DOCTYPE avec sous-ensemble externe complet (SYSTEM sur le DOCTYPE) doit être rejeté."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice SYSTEM "http://example.invalid/invoice.dtd">\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>urn:cen.eu:en16931:2017</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "doctype_sous_ensemble_externe.xml", contenu)
    with pytest.raises(InputError) as exc_info:
        check_file(chemin)
    assert exc_info.value.code == "IRR_XML_MALFORMED"


def test_doctype_faux_positif_texte_non_rejete(tmp_path):
    """
    Le mot "DOCTYPE" mentionné dans du texte échappé ne doit PAS déclencher
    le rejet — la détection doit reposer sur le DOCTYPE réel du document
    (docinfo.doctype), pas sur une recherche textuelle naïve.
    """
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:Note>Exemple non dangereux : &lt;!DOCTYPE test&gt; mentionne en texte</cbc:Note>\n'
        ' <cbc:CustomizationID>urn:cen.eu:en16931:2017</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = _ecrire_xml_temporaire(tmp_path, "faux_positif_doctype_texte.xml", contenu)
    # Ne doit lever aucune InputError liée au DOCTYPE (peut échouer plus tard
    # en XSD, mais check_file() lui-même doit laisser passer ce fichier).
    resultat = check_file(chemin)
    assert resultat == os.path.abspath(chemin)