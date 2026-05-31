# tests/test_pipeline_complet.py
# Tests d'intégration — pipeline complet bout en bout

import os
import pytest
from pipeline.validator import validate_invoice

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