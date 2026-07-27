# tests/test_a10_prototype.py
# A10 — Test prototype sur factures réalistes
# Lance le pipeline complet sur 8 factures et vérifie les résultats

import os
import pytest
from pipeline.validator import validate_invoice

OUTPUT_DIR = "reports/json/a10_tests"
VALID_DIR = "data/a10_tests/valid"
INVALID_DIR = "data/a10_tests/invalid"


# ============================================================
# FACTURES VALIDES — attendu : statut 250
# ============================================================

def test_a10_valid_01_standard():
    """Facture standard → 250."""
    r = validate_invoice(
        os.path.join(VALID_DIR, "ubl_valid_01_standard.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 250, f"Erreurs : {r['erreurs']}"


def test_a10_valid_02_avoir():
    """Avoir type 381 → 250."""
    r = validate_invoice(
        os.path.join(VALID_DIR, "ubl_valid_02_avoir.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 250, f"Erreurs : {r['erreurs']}"


def test_a10_valid_03_devise_usd():
    """Devise USD avec BT-111 → 250."""
    r = validate_invoice(
        os.path.join(VALID_DIR, "ubl_valid_03_devise_usd.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 250, f"Erreurs : {r['erreurs']}"


# ============================================================
# FACTURES INVALIDES — attendu : statut 251 + règle précise
# ============================================================

def test_a10_invalid_01_tva_incorrecte():
    """TVA incorrecte → 251 + BR-S-9."""
    r = validate_invoice(
        os.path.join(INVALID_DIR, "ubl_invalid_01_tva_incorrecte.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 251
    regles = [e.get("regle") for e in r["erreurs"]]
    assert "BR-S-9" in regles, f"Règles détectées : {regles}"


def test_a10_invalid_02_date_future():
    """Date future → 251 + G1.07."""
    r = validate_invoice(
        os.path.join(INVALID_DIR, "ubl_invalid_02_date_future.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 251
    regles = [e.get("regle") for e in r["erreurs"]]
    assert "G1.07" in regles, f"Règles détectées : {regles}"


def test_a10_invalid_03_type_invalide():
    """Type 999 → 251 + G1.01."""
    r = validate_invoice(
        os.path.join(INVALID_DIR, "ubl_invalid_03_type_invalide.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 251
    regles = [e.get("regle") for e in r["erreurs"]]
    assert "G1.01" in regles, f"Règles détectées : {regles}"


def test_a10_invalid_04_taux_tva_invalide():
    """Taux 15% inexistant → 251 + G1.24."""
    r = validate_invoice(
        os.path.join(INVALID_DIR, "ubl_invalid_04_taux_tva_invalide.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 251
    regles = [e.get("regle") for e in r["erreurs"]]
    assert "G1.24" in regles, f"Règles détectées : {regles}"


def test_a10_invalid_05_xsd_balise_manquante():
    """Balise XSD manquante → 251 + IRR_SYNTAX + pas de REJ_SEMAN."""
    r = validate_invoice(
        os.path.join(INVALID_DIR, "ubl_invalid_05_xsd_balise_manquante.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 251
    codes = [e.get("code") for e in r["erreurs"]]
    assert "IRR_SYNTAX" in codes
    assert "REJ_SEMAN" not in codes, "Le pipeline ne doit pas évaluer les règles si XSD échoue"


# ============================================================
# VÉRIFICATION RAPPORTS JSON GÉNÉRÉS
# ============================================================

def test_a10_rapports_json_crees():
    """Tous les rapports JSON doivent être créés dans a10_tests/."""
    fichiers = os.listdir(OUTPUT_DIR)
    json_files = [f for f in fichiers if f.endswith(".json")]
    assert len(json_files) >= 8, (
        f"Seulement {len(json_files)} rapports trouvés. "
        f"Attendu : 8 minimum."
    )


# ============================================================
# TEST STATIQUE : ordre du pipeline affiché (candidat 3)
# ============================================================
# Ce test ne teste PAS l'interface Streamlit elle-même (aucun navigateur,
# aucun rendu, aucune dépendance supplémentaire) : il lit uniquement le
# texte source du bandeau d'en-tête pour garantir sa cohérence avec le
# pipeline réel (pipeline.validator.validate_invoice).

def test_a10_prototype_ordre_pipeline_affiche_coherent():
    """Le texte affiché doit montrer Validation XSD avant Parser UBL, jamais l'inverse."""
    chemin_source = os.path.join(os.path.dirname(__file__), "..", "a10_prototype.py")
    with open(chemin_source, "r", encoding="utf-8") as f:
        contenu = f.read()

    pos_parser = contenu.find("Parser UBL")
    pos_xsd = contenu.find("Validation XSD")
    assert pos_parser != -1 and pos_xsd != -1, "Les libellés attendus sont introuvables."
    assert pos_xsd < pos_parser, (
        "L’ordre affiché doit montrer Validation XSD avant Parser UBL, "
        "conformément au pipeline réel."
    )