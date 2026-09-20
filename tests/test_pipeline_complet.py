# tests/test_pipeline_complet.py
# Tests d'intégration — pipeline complet bout en bout

import os
import pytest
from pipeline.validator import validate_invoice
from pipeline.report_generator import SOURCES_VALIDATION

DATA_VALID = "data/valid"
DATA_INVALID = "data/invalid"
OUTPUT_DIR = "reports/json/test"


# ============================================================
# CAS 1 : Facture UBL valide → statut 250
# ============================================================

def test_pipeline_facture_valide():
    """Pipeline complet sur facture valide → 250 sans erreur."""
    rapport = validate_invoice(
        os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
        output_dir=OUTPUT_DIR
    )
    assert rapport["code_statut"] == 250
    assert rapport["statut"] == "ACCEPTEE"
    assert rapport["nb_erreurs"] == 0
    assert rapport["format_detecte"] == "UBL 2.1"


# ============================================================
# CAS 2 : Erreur XSD → IRR_SYNTAX + arrêt pipeline
# ============================================================

def test_pipeline_erreur_xsd():
    """Pipeline complet sur facture XSD invalide → 251 + IRR_SYNTAX."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_xsd.xml"),
        output_dir=OUTPUT_DIR
    )
    assert rapport["code_statut"] == 251
    assert rapport["nb_erreurs"] >= 1
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "IRR_SYNTAX" in codes


def test_pipeline_erreur_xsd_pas_de_regle_metier():
    """Si XSD échoue, les règles métier ne doivent PAS être évaluées."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_xsd.xml"),
        output_dir=OUTPUT_DIR
    )
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "REJ_SEMAN" not in codes


# ============================================================
# CAS 3 : Erreur métier TVA → REJ_SEMAN BR-S-9
# ============================================================

def test_pipeline_erreur_tva():
    """Pipeline sur facture avec TVA incorrecte → 251 + REJ_SEMAN BR-S-9."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_tva.xml"),
        output_dir=OUTPUT_DIR
    )
    assert rapport["code_statut"] == 251
    regles = [e.get("regle") for e in rapport["erreurs"]]
    assert "BR-S-9" in regles


def test_pipeline_erreur_tva_contient_valeur_attendue():
    """L'erreur BR-S-9 doit contenir valeur_recue et valeur_attendue."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_tva.xml"),
        output_dir=OUTPUT_DIR
    )
    br_s9 = [e for e in rapport["erreurs"] if e.get("regle") == "BR-S-9"]
    assert len(br_s9) >= 1
    assert "valeur_recue" in br_s9[0]
    assert "valeur_attendue" in br_s9[0]


# ============================================================
# CAS 4 : Erreur métier date → REJ_SEMAN G1.07
# ============================================================

def test_pipeline_erreur_date():
    """Pipeline sur facture avec date future → 251 + REJ_SEMAN G1.07."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_date.xml"),
        output_dir=OUTPUT_DIR
    )
    assert rapport["code_statut"] == 251
    regles = [e.get("regle") for e in rapport["erreurs"]]
    assert "G1.07" in regles


# ============================================================
# CAS 5 : Fichier inexistant → IRR_EMPTY_FILE
# ============================================================

def test_pipeline_fichier_inexistant():
    """Un fichier inexistant doit retourner IRR_EMPTY_FILE."""
    rapport = validate_invoice(
        "fichier_qui_nexiste_pas.xml",
        output_dir=OUTPUT_DIR
    )
    assert rapport["code_statut"] == 251
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "IRR_EMPTY_FILE" in codes


# ============================================================
# CAS 6 : Structure du rapport
# ============================================================

def test_pipeline_rapport_contient_tous_les_champs():
    """Le rapport produit par le pipeline doit avoir tous les champs."""
    rapport = validate_invoice(
        os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
        output_dir=OUTPUT_DIR
    )
    for champ in [
        "facture_id", "date_validation", "format_detecte",
        "profil", "statut", "code_statut", "nb_erreurs",
        "erreurs", "score_anomalie", "sources_validation"
    ]:
        assert champ in rapport

def test_pipeline_rapport_fichier_json_sauvegarde():
    """Le pipeline doit sauvegarder le rapport JSON sur disque."""
    rapport = validate_invoice(
        os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
        output_dir=OUTPUT_DIR
    )
    assert "_filepath" in rapport
    assert os.path.exists(rapport["_filepath"])


# ============================================================
# CAS 7 : Entités DTD au niveau du pipeline complet
# ============================================================
# Preuve que le pipeline produit toujours un rapport 251 contrôlé, sans
# exception, et que le parser / les règles ne sont jamais appelés après un
# rejet DOCTYPE. Depuis R9, les mocks ciblent les points d'appel réels du
# moteur unique : le binding parser résolu (PARSER_BINDINGS["ubl_invoice"])
# et pipeline.validator.dispatch_rules (pipeline.validator n'importe plus
# parse_ubl ni validate_rules).

from unittest.mock import MagicMock, patch

from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_INVOICE


def test_pipeline_entite_externe_locale_rapport_controle(tmp_path):
    """Entité externe locale : rapport 251 contrôlé, parser et règles jamais exécutés."""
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
    chemin = tmp_path / "entite_externe_locale.xml"
    chemin.write_text(contenu, encoding="utf-8")

    mock_parse = MagicMock(name="ubl_invoice_binding")
    with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: mock_parse}), \
         patch("pipeline.validator.dispatch_rules") as mock_rules:
        rapport = validate_invoice(str(chemin), output_dir=OUTPUT_DIR)

    assert rapport["statut"] == "REJETEE"
    assert rapport["code_statut"] == 251
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "IRR_XML_MALFORMED" in codes
    mock_parse.assert_not_called()
    mock_rules.assert_not_called()


def test_pipeline_entite_externe_reseau_rapport_controle(tmp_path):
    """Entité externe réseau : rapport 251 contrôlé, parser et règles jamais exécutés."""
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
    chemin = tmp_path / "entite_externe_reseau.xml"
    chemin.write_text(contenu, encoding="utf-8")

    mock_parse = MagicMock(name="ubl_invoice_binding")
    with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: mock_parse}), \
         patch("pipeline.validator.dispatch_rules") as mock_rules:
        rapport = validate_invoice(str(chemin), output_dir=OUTPUT_DIR)

    assert rapport["statut"] == "REJETEE"
    assert rapport["code_statut"] == 251
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "IRR_XML_MALFORMED" in codes
    mock_parse.assert_not_called()
    mock_rules.assert_not_called()


# Non-régression « facture valide sans DTD » : déjà couverte par
# test_pipeline_facture_valide() en tête de ce fichier — data/valid/
# ubl_valide_complet.xml ne contient aucun DOCTYPE (vérifié), aucun
# nouveau test nécessaire pour éviter la duplication.


# ============================================================
# CAS 8 : Fidélité de sources_validation (candidat 4)
# ============================================================

def test_pipeline_sources_validation_erreur_xsd_uniquement():
    """
    Une erreur XSD pure ne doit déclarer QUE la source XSD dans
    sources_validation — ni règles métier ni norme sémantique, puisque
    le parser et les règles ne sont jamais exécutés.
    """
    mock_parse = MagicMock(name="ubl_invoice_binding")
    with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: mock_parse}), \
         patch("pipeline.validator.dispatch_rules") as mock_rules:
        rapport = validate_invoice(
            os.path.join(DATA_INVALID, "erreur_xsd.xml"),
            output_dir=OUTPUT_DIR
        )

    assert rapport["statut"] == "REJETEE"
    assert rapport["code_statut"] == 251
    sources = rapport["sources_validation"]
    assert sources == {"xsd": "F1BASE_UBL-invoice-2.1.xsd (specifications AIFE v3.1)"}
    assert "regles_metier" not in sources
    assert "norme_semantique" not in sources
    mock_parse.assert_not_called()
    mock_rules.assert_not_called()


def test_pipeline_sources_validation_facture_valide_completes():
    """Non-régression : facture valide → les 3 sources doivent rester présentes."""
    rapport = validate_invoice(
        os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
        output_dir=OUTPUT_DIR
    )
    sources = rapport["sources_validation"]
    assert "xsd" in sources
    assert "regles_metier" in sources
    assert "norme_semantique" in sources


def test_pipeline_sources_validation_erreur_metier_completes():
    """Non-régression : erreur métier après XSD valide → les 3 sources doivent rester présentes."""
    rapport = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_tva.xml"),
        output_dir=OUTPUT_DIR
    )
    sources = rapport["sources_validation"]
    assert "xsd" in sources
    assert "regles_metier" in sources
    assert "norme_semantique" in sources


def test_pipeline_sources_validation_echec_parser_apres_xsd_valide(tmp_path):
    """
    Cas complémentaire : le parser métier échoue après une validation XSD
    réussie. sources_validation doit déclarer UNIQUEMENT la source XSD
    (le XSD a réellement été exécuté avec succès ; les règles ne sont
    jamais appelées). Le signal utilisé est xsd_used, pas la simple présence
    d'un input_error.
    """
    mock_parse = MagicMock(name="ubl_invoice_binding", side_effect=RuntimeError("erreur test"))
    with patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: mock_parse}), \
         patch("pipeline.validator.dispatch_rules") as mock_rules:
        rapport = validate_invoice(
            os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
            output_dir=str(tmp_path)
        )

    mock_parse.assert_called_once()
    mock_rules.assert_not_called()

    assert rapport["statut"] == "REJETEE"
    assert rapport["code_statut"] == 251
    assert rapport["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert rapport["sources_validation"] == {"xsd": SOURCES_VALIDATION["xsd"]}
    assert "regles_metier" not in rapport["sources_validation"]
    assert "norme_semantique" not in rapport["sources_validation"]

    assert rapport["erreurs"][0]["code"] == "IRR_TYPE"
    # Le message d'erreur de parsing existant (pipeline/validator.py) n'a
    # pas été modifié par cette correction.
    assert "Erreur de parsing UBL" in rapport["erreurs"][0]["message"]
    assert "erreur test" in rapport["erreurs"][0]["message"]

    assert "_filepath" in rapport
    assert os.path.exists(rapport["_filepath"])