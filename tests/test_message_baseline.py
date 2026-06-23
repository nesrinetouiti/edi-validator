# tests/test_message_baseline.py
# Baseline messages V3 Core — contrat de style avant Multiprofils
#
# COUVERTURE :
# Ce fichier n'ajoute que des tests genuinement nouveaux.
# Tests déjà couverts par d'autres fichiers (pas dupliqués ici) :
#   - XSD → pas de REJ_SEMAN  : test_pipeline_complet.py::test_pipeline_erreur_xsd_pas_de_regle_metier
#                                test_a10_prototype.py::test_a10_invalid_05_xsd_balise_manquante
#   - valid → nb_erreurs == 0  : test_pipeline_complet.py::test_pipeline_facture_valide
#   - BR-S-9 clés présentes   : test_pipeline_complet.py::test_pipeline_erreur_tva_contient_valeur_attendue
#   - G1.01 règle déclenchée  : test_a10_prototype.py::test_a10_invalid_03_type_invalide

import os
import pytest
from pipeline.validator import validate_invoice

DATA_VALID   = "data/valid"
DATA_INVALID = "data/invalid"
DATA_A10_INV = "data/a10_tests/invalid"
OUTPUT_DIR   = "reports/json/baseline"

# Fichiers qui produisent des erreurs XSD
XSD_ERROR_FILES = [
    os.path.join(DATA_INVALID,  "erreur_xsd.xml"),
    os.path.join(DATA_A10_INV,  "ubl_invalid_05_xsd_balise_manquante.xml"),
]

# Chaînes interdites dans tout message ou recommandation visible
FORBIDDEN_STRINGS = [
    "xsd:sequence",
    "XMLSchemaChildrenValidationError",
    "C:\\",
    "file:/",
    "\\Temp",
    "/tmp/",
]


def _collect_xsd_errors(filepath):
    """Lance le pipeline sur un fichier et retourne les erreurs IRR_SYNTAX."""
    r = validate_invoice(filepath, output_dir=OUTPUT_DIR)
    return [e for e in r.get("erreurs", []) if e.get("code") == "IRR_SYNTAX"]


# ============================================================
# T1/T2/T3 — Aucun message XSD ne contient de chaîne interdite
# Couvre : xsd:sequence, XMLSchemaChildrenValidationError, chemins locaux
# ============================================================

@pytest.mark.parametrize("filepath", XSD_ERROR_FILES)
def test_xsd_messages_sans_chaines_interdites(filepath):
    """Aucune erreur XSD ne doit exposer de terme technique ou de chemin local."""
    errors = _collect_xsd_errors(filepath)
    assert errors, f"Aucune erreur IRR_SYNTAX produite pour {filepath}"
    for err in errors:
        visible = " ".join([
            err.get("message", ""),
            err.get("recommandation", ""),
        ])
        for forbidden in FORBIDDEN_STRINGS:
            assert forbidden not in visible, (
                f"[{filepath}] Chaîne interdite '{forbidden}' "
                f"trouvée dans le message/recommandation XSD : {visible[:200]}"
            )


# ============================================================
# T9 — Recommandation XSD non vide et non technique
# ============================================================

@pytest.mark.parametrize("filepath", XSD_ERROR_FILES)
def test_xsd_recommandation_non_vide(filepath):
    """Une erreur XSD visible doit avoir une recommandation non vide."""
    errors = _collect_xsd_errors(filepath)
    assert errors, f"Aucune erreur IRR_SYNTAX produite pour {filepath}"
    for err in errors:
        rec = err.get("recommandation", "")
        assert rec, (
            f"[{filepath}] Recommandation XSD vide pour l'erreur : "
            f"{err.get('message', '')[:120]}"
        )
        # Ne doit pas commencer par un terme technique
        assert not rec.startswith("XMLSchema"), (
            f"[{filepath}] Recommandation commence par un terme technique : {rec[:80]}"
        )


# ============================================================
# T5 (extension) — Facture valide : erreurs == [] en plus de nb_erreurs == 0
# Complète test_pipeline_complet.py::test_pipeline_facture_valide
# qui vérifie nb_erreurs==0 mais pas erreurs==[]
# ============================================================

def test_valide_erreurs_liste_vide():
    """Facture valide → erreurs doit être une liste vide ([], pas None)."""
    r = validate_invoice(
        os.path.join(DATA_VALID, "ubl_valide_complet.xml"),
        output_dir=OUTPUT_DIR
    )
    assert r["code_statut"] == 250
    assert r["nb_erreurs"] == 0
    assert r["erreurs"] == [], (
        f"Attendu erreurs=[], obtenu : {r['erreurs']}"
    )


# ============================================================
# T6 (extension) — Erreur sémantique : IRR_SYNTAX absent
# Complète test_pipeline_complet.py::test_pipeline_erreur_tva
# qui vérifie que REJ_SEMAN est présent, mais pas que IRR_SYNTAX est absent
# ============================================================

def test_erreur_semantique_ne_produit_pas_irr_syntax():
    """Une facture syntaxiquement valide mais sémantiquement invalide
    ne doit produire que REJ_SEMAN, pas IRR_SYNTAX."""
    r = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_tva.xml"),
        output_dir=OUTPUT_DIR
    )
    codes = [e.get("code") for e in r["erreurs"]]
    assert r["code_statut"] == 251, (
        f"code_statut attendu 251 (rejet métier), obtenu : {r['code_statut']}"
    )
    assert "REJ_SEMAN" in codes, f"REJ_SEMAN attendu, codes obtenus : {codes}"
    assert "IRR_SYNTAX" not in codes, (
        f"IRR_SYNTAX ne doit pas apparaître pour une erreur sémantique. "
        f"Codes obtenus : {codes}"
    )


# ============================================================
# T7 (extension) — BR-S-9 : le texte du message contient BT-116/117/119
# Complète test_pipeline_complet.py::test_pipeline_erreur_tva_contient_valeur_attendue
# qui vérifie la présence des clés JSON, pas le contenu du champ message
# ============================================================

def test_br_s9_message_contient_references_bt():
    """Le message BR-S-9 doit mentionner BT-116, BT-117, BT-119
    ainsi que la valeur déclarée et la valeur calculée."""
    r = validate_invoice(
        os.path.join(DATA_INVALID, "erreur_metier_tva.xml"),
        output_dir=OUTPUT_DIR
    )
    br_s9 = [e for e in r["erreurs"] if e.get("regle") == "BR-S-9"]
    assert br_s9, "Aucune erreur BR-S-9 trouvée"

    msg = br_s9[0].get("message", "")
    for ref in ("BT-116", "BT-117", "BT-119"):
        assert ref in msg, (
            f"Le message BR-S-9 devrait mentionner {ref}. "
            f"Message obtenu : {msg}"
        )
    # Valeurs reçue et attendue dans le texte du message
    valeur_recue   = br_s9[0].get("valeur_recue")
    valeur_attendue = br_s9[0].get("valeur_attendue")
    assert valeur_recue   and valeur_recue   in msg, "Valeur reçue absente du texte du message BR-S-9"
    assert valeur_attendue and valeur_attendue in msg, "Valeur attendue absente du texte du message BR-S-9"


# ============================================================
# T8 (extension) — G1.01 : la recommandation mentionne AIFE v3.1
# et renvoie vers la liste complète
# Complète test_a10_prototype.py::test_a10_invalid_03_type_invalide
# qui vérifie que la règle se déclenche, pas le contenu de la recommandation
# ============================================================

def test_g101_recommandation_mentionne_aife_et_liste_complete():
    """La recommandation G1.01 doit mentionner 'AIFE v3.1' et l'idée
    que la liste complète est dans les spécifications."""
    r = validate_invoice(
        os.path.join(DATA_A10_INV, "ubl_invalid_03_type_invalide.xml"),
        output_dir=OUTPUT_DIR
    )
    g101 = [e for e in r["erreurs"] if e.get("regle") == "G1.01"]
    assert g101, "Aucune erreur G1.01 trouvée"

    rec = g101[0].get("recommandation", "")
    assert "AIFE" in rec and "v3.1" in rec, (
        f"La recommandation G1.01 devrait mentionner 'AIFE v3.1'. "
        f"Recommandation obtenue : {rec}"
    )
    assert "liste" in rec.lower() and "compl" in rec.lower(), (
        f"La recommandation G1.01 devrait renvoyer vers la liste complète. "
        f"Recommandation obtenue : {rec}"
    )
