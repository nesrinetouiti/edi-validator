# tests/test_report_generator.py
# Tests unitaires du générateur de rapport JSON

import os
import json
import pytest
from pipeline.report_generator import generate_report
from pipeline.input_handler import InputError
from pipeline.xsd_validator import XsdValidationResult, XsdError
from pipeline.rules_validator import RulesValidationResult
from rules.business_rules import RuleError


# Dossier temporaire pour les rapports de test
TEST_OUTPUT_DIR = "reports/json/test"


# ============================================================
# TEST : facture valide → statut 250
# ============================================================

def test_rapport_facture_valide():
    """Une facture sans erreur doit produire un rapport 250."""
    result = generate_report(
        invoice_id="FAC-2024-001",
        format_detected="UBL 2.1",
        xsd_result=XsdValidationResult(is_valid=True),
        rules_result=RulesValidationResult(),
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["code_statut"] == 250
    assert result["statut"] == "ACCEPTEE"
    assert result["nb_erreurs"] == 0
    assert result["erreurs"] == []


# ============================================================
# TEST : erreur XSD → statut 251
# ============================================================

def test_rapport_erreur_xsd():
    """Une erreur XSD doit produire un rapport 251 avec IRR_SYNTAX."""
    xsd_result = XsdValidationResult(
        is_valid=False,
        errors=[XsdError(
            code="IRR_SYNTAX",
            message="Élément obligatoire absent : cbc:DocumentCurrencyCode",
            path="/Invoice/cbc:DocumentCurrencyCode"
        )]
    )
    result = generate_report(
        invoice_id="FAC-ERR-XSD",
        format_detected="UBL 2.1",
        xsd_result=xsd_result,
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["code_statut"] == 251
    assert result["nb_erreurs"] == 1
    assert result["erreurs"][0]["code"] == "IRR_SYNTAX"


# ============================================================
# TEST : erreur métier → statut 251 avec REJ_SEMAN
# ============================================================

def test_rapport_erreur_metier():
    """Une erreur métier doit produire un rapport 251 avec REJ_SEMAN."""
    rules_result = RulesValidationResult(errors=[
        RuleError(
            rule_id="G1.07",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value="2099-01-15",
            message="Date dans le futur.",
            recommendation="Corriger la date."
        )
    ])
    result = generate_report(
        invoice_id="FAC-ERR-DATE",
        format_detected="UBL 2.1",
        rules_result=rules_result,
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["code_statut"] == 251
    assert result["nb_erreurs"] == 1
    assert result["erreurs"][0]["code"] == "REJ_SEMAN"
    assert result["erreurs"][0]["regle"] == "G1.07"


# ============================================================
# TEST : BR-S-9 → valeur_attendue présente dans le rapport
# ============================================================

def test_rapport_br_s9_contient_valeur_attendue():
    """BR-S-9 doit inclure valeur_attendue dans le rapport."""
    rules_result = RulesValidationResult(errors=[
        RuleError(
            rule_id="BR-S-9",
            bt="BT-117",
            received_value="205.0",
            expected_value="200.0",
            message="TVA incohérente.",
            recommendation="Recalculer."
        )
    ])
    result = generate_report(
        invoice_id="FAC-ERR-TVA",
        format_detected="UBL 2.1",
        rules_result=rules_result,
        output_dir=TEST_OUTPUT_DIR
    )
    erreur = result["erreurs"][0]
    assert "valeur_attendue" in erreur
    assert erreur["valeur_attendue"] == "200.0"
    assert erreur["valeur_recue"] == "205.0"


# ============================================================
# TEST : score anomalie
# ============================================================

def test_rapport_score_anomalie_normal():
    """Un score positif doit être interprété comme normal."""
    result = generate_report(
        invoice_id="FAC-001",
        format_detected="UBL 2.1",
        anomaly_score=0.42,
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["score_anomalie"] == 0.42
    assert "normales" in result["interpretation_anomalie"]


def test_rapport_score_anomalie_suspect():
    """Un score négatif doit être interprété comme suspect."""
    result = generate_report(
        invoice_id="FAC-001",
        format_detected="UBL 2.1",
        anomaly_score=-0.31,
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["score_anomalie"] == -0.31
    assert "inhabituelles" in result["interpretation_anomalie"]


def test_rapport_sans_score_anomalie():
    """Sans score, le champ doit être None (Isolation Forest pas encore actif)."""
    result = generate_report(
        invoice_id="FAC-001",
        format_detected="UBL 2.1",
        output_dir=TEST_OUTPUT_DIR
    )
    assert result["score_anomalie"] is None
    assert result["interpretation_anomalie"] is None


# ============================================================
# TEST : structure du rapport
# ============================================================

def test_rapport_contient_champs_obligatoires():
    """Le rapport doit contenir tous les champs définis dans le cahier des charges."""
    result = generate_report(
        invoice_id="FAC-2024-001",
        format_detected="UBL 2.1",
        output_dir=TEST_OUTPUT_DIR
    )
    champs_obligatoires = [
        "facture_id", "date_validation", "format_detecte",
        "profil", "statut", "code_statut", "nb_erreurs",
        "erreurs", "score_anomalie", "interpretation_anomalie",
        "sources_validation"
    ]
    for champ in champs_obligatoires:
        assert champ in result, f"Champ manquant dans le rapport : {champ}"


def test_rapport_sources_validation_presentes():
    """Le champ sources_validation doit contenir les 3 sources officielles."""
    result = generate_report(
        invoice_id="FAC-001",
        format_detected="UBL 2.1",
        output_dir=TEST_OUTPUT_DIR
    )
    sources = result["sources_validation"]
    assert "xsd" in sources
    assert "regles_metier" in sources
    assert "norme_semantique" in sources


# ============================================================
# TEST : sauvegarde fichier JSON
# ============================================================

def test_rapport_fichier_json_cree():
    """Le rapport doit être sauvegardé dans un fichier JSON."""
    result = generate_report(
        invoice_id="FAC-TEST-SAVE",
        format_detected="UBL 2.1",
        output_dir=TEST_OUTPUT_DIR
    )
    assert "_filepath" in result
    assert os.path.exists(result["_filepath"])


def test_rapport_fichier_json_lisible():
    """Le fichier JSON créé doit être lisible et valide."""
    result = generate_report(
        invoice_id="FAC-TEST-READ",
        format_detected="UBL 2.1",
        output_dir=TEST_OUTPUT_DIR
    )
    with open(result["_filepath"], "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["facture_id"] == "FAC-TEST-READ"