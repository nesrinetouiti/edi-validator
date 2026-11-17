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


# ============================================================
# R14 — banc d'essai multiprofil : routage des avoirs UBL et affichage
# ============================================================
# Le prototype reste un banc d'essai : il choisit le point d'entrée du moteur
# unique et affiche le rapport canonique. Ces tests protègent les deux
# parcours : factures AIFE (inchangé) et avoirs EN 16931.

import ast
import html as _html
import json
import tempfile
from pathlib import Path

from pipeline import validator as _validator
from pipeline.validator import validate_document
from profiles.detector import detect_document
from profiles.models import DocumentType
from rules import dispatcher as _dispatcher

_ROOT = Path(__file__).resolve().parent.parent
_PROTOTYPE = _ROOT / "a10_prototype.py"
_CN = _ROOT / "tests" / "fixtures" / "creditnote"
_INVOICE_VALID = _ROOT / "data" / "a10_tests" / "valid" / "ubl_valid_01_standard.xml"
_INVOICE_MULTI = _ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_06_multiple_errors.xml"
_ROUTING_FUNCTIONS = ("is_ubl_credit_note", "run_validation", "result_labels")


def _prototype_functions():
    """Charge les fonctions de routage du prototype sans exécuter le script
    Streamlit : leur code source est extrait tel quel et lié aux mêmes objets
    du moteur que ceux importés par le prototype."""
    tree = ast.parse(_PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in _ROUTING_FUNCTIONS]
    assert [n.name for n in nodes] == list(_ROUTING_FUNCTIONS)
    namespace = {
        "Path": Path, "DocumentType": DocumentType, "detect_document": detect_document,
        "validate_document": validate_document, "validate_invoice": validate_invoice,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(_PROTOTYPE), "exec"), namespace)
    return namespace


def _neutral(report):
    return {k: v for k, v in report.items() if k not in ("date_validation", "_filepath")}


def _render(report, credit_note=None):
    from streamlit.testing.v1 import AppTest

    report = dict(report)
    report["date_validation"] = "2026-01-01T00:00:00"
    report["_filepath"] = "reports/json/a10_tests/rapport_neutralise.json"
    app = AppTest.from_file(str(_PROTOTYPE), default_timeout=60)
    app.session_state["uploader_key"] = 0
    app.session_state["rapport"] = report
    if credit_note is not None:
        app.session_state["avoir"] = credit_note
    app.run()
    assert not app.exception
    return "\n".join(m.value for m in app.markdown)


def test_a10_prototype_contains_no_business_rule_and_a_single_engine():
    source = _PROTOTYPE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
    # Aucun module de règles, de parser ou de schéma : seul le moteur unique.
    assert not any(m.startswith(("rules", "parsers", "models", "messages")) for m in imported)
    assert {"pipeline.validator", "profiles.detector", "profiles.models"} <= imported
    assert source.count("validate_invoice(") == 1 and source.count("validate_document(") == 1
    assert "service_context" not in source and "ValidationTargetContext" not in source
    assert "st.selectbox" not in source and "st.radio" not in source


def test_a10_prototype_routes_credit_notes_only_to_the_multiprofile_engine():
    functions = _prototype_functions()
    is_credit_note = functions["is_ubl_credit_note"]
    assert is_credit_note(str(_CN / "cn_en16931_valide.xml")) is True
    assert is_credit_note(str(_CN / "cn_marqueur_absent.xml")) is True          # avoir non reconnu : reste un avoir
    assert is_credit_note(str(_INVOICE_VALID)) is False
    assert is_credit_note(str(_INVOICE_MULTI)) is False
    assert is_credit_note(str(_CN / "cn_xml_malforme.xml")) is False            # illisible : parcours historique
    assert is_credit_note(str(_ROOT / "fichier_inexistant.xml")) is False
    for name in sorted(os.listdir(_ROOT / "data" / "a10_tests" / "valid")):
        assert is_credit_note(str(_ROOT / "data" / "a10_tests" / "valid" / name)) is False, name


def test_a10_prototype_invoice_path_is_the_unchanged_legacy_service(monkeypatch):
    functions = _prototype_functions()
    calls = []
    real_document = _validator.validate_document

    def spy(*args, **kwargs):
        calls.append(kwargs.get("service_context"))
        return real_document(*args, **kwargs)

    monkeypatch.setattr(_validator, "validate_document", spy)
    for path in (_INVOICE_VALID, _INVOICE_MULTI, _ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_07_malformed_xml.xml"):
        direct = validate_invoice(str(path), output_dir=tempfile.mkdtemp())
        routed = functions["run_validation"](str(path), tempfile.mkdtemp())
        assert _neutral(routed) == _neutral(direct), path.name
        assert "portee_validation" not in routed
    # Toujours le service historique AIFE (jamais la détection automatique).
    assert calls and all(context is _validator.LEGACY_AIFE_BASE_INVOICE_SERVICE for context in calls)


@pytest.mark.parametrize("name", [
    "cn_en16931_valide.xml", "cn_r14_br09_pays_vendeur_absent.xml", "cn_r14_erreurs_metier_multiples.xml",
    "cn_en16931_erreurs_xsd_multiples.xml", "cn_en16931_ubl_2_0.xml", "cn_marqueur_absent.xml",
    "cn_r14_br06_deux_noms_legaux.xml",
])
def test_a10_prototype_credit_note_report_is_the_engine_report(name):
    functions = _prototype_functions()
    direct = validate_document(str(_CN / name), output_dir=tempfile.mkdtemp()).report
    routed = functions["run_validation"](str(_CN / name), tempfile.mkdtemp())
    assert _neutral(routed) == _neutral(direct)
    written = json.loads(Path(routed["_filepath"]).read_text(encoding="utf-8"))
    assert written["erreurs"] == routed["erreurs"]


def test_a10_prototype_no_cross_execution_between_invoice_and_credit_note(monkeypatch):
    functions = _prototype_functions()
    counts = {key: 0 for key in _dispatcher.IMPLEMENTATION_BINDINGS}
    bindings = {}
    for key, function in _dispatcher.IMPLEMENTATION_BINDINGS.items():
        def make(fn, k):
            def spy(model):
                counts[k] += 1
                return fn(model)
            return spy
        bindings[key] = make(function, key)
    monkeypatch.setattr(_dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

    functions["run_validation"](str(_INVOICE_VALID), tempfile.mkdtemp())
    called = {k for k, n in counts.items() if n}
    assert called and not any(k.startswith("EN16931-CN.") for k in called)
    for key in counts:
        counts[key] = 0
    functions["run_validation"](str(_CN / "cn_en16931_valide.xml"), tempfile.mkdtemp())
    called = {k for k, n in counts.items() if n}
    assert called and all(k.startswith("EN16931-CN.") for k in called)


def test_a10_prototype_labels_for_invoices_are_the_historical_ones():
    labels = _prototype_functions()["result_labels"]
    for report in ({"document_type": "Invoice", "code_statut": 250}, {"code_statut": 251}, {"document_type": "INCONNU"}):
        assert labels(report) == {
            "document": "Facture", "ok_value": "ACCEPTÉE",
            "ok_center": "Facture acceptée — aucune non-conformité détectée",
            "ko_value": "REJETÉE", "ko_center": "Facture non conforme — corrections requises",
            "no_error_caption": "Facture acceptée : aucune non-conformité détectée selon les "
                                "contrôles AIFE v3.1 appliqués.",
            "scope": None,
        }


def test_a10_prototype_rendering_of_an_aife_invoice_is_unchanged():
    page = _render(validate_invoice(str(_INVOICE_VALID), output_dir=tempfile.mkdtemp()))
    assert "Facture acceptée — aucune non-conformité détectée" in page
    assert '<div class="status-value">ACCEPTÉE</div>' in page and "Facture ID" in page
    assert "selon les contrôles AIFE v3.1 appliqués." in page
    assert "Portée du contrôle" not in page and "Avoir" not in page
    rejected = _render(validate_invoice(str(_INVOICE_MULTI), output_dir=tempfile.mkdtemp()))
    assert "Facture non conforme — corrections requises" in rejected
    assert '<div class="status-value">REJETÉE</div>' in rejected and "Portée du contrôle" not in rejected


def test_a10_prototype_rendering_of_a_valid_credit_note_shows_the_partial_scope():
    report = validate_document(str(_CN / "cn_en16931_valide.xml"), output_dir=tempfile.mkdtemp()).report
    page = _render(report)
    scope = report["portee_validation"]
    # R14-FINAL : le résultat positif d'un contrôle partiel ne se lit pas comme une
    # conformité complète (le rapport JSON garde ACCEPTEE / 250).
    assert ("Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
            "la conformité complète à EN 16931 n'est pas établie") in page
    assert '<div class="status-value">AUCUNE ANOMALIE</div>' in page
    assert '<div class="status-value">ACCEPTÉE</div>' not in page and "✓ Conforme" not in page
    assert "✓ Aucune anomalie — contrôle partiel" in page
    assert report["statut"] == "ACCEPTEE" and report["code_statut"] == 250
    assert "Facture acceptée" not in page and "Avoir ID" in page
    assert "Portée du contrôle — couverture partielle" in page
    assert _html.escape(scope["mention"]) in page
    assert f'Règles appelées : <b>{scope["regles_appelees"]}</b>' in page
    assert f'évaluées : <b>{scope["regles_evaluees"]}</b>' in page
    assert "selon les contrôles AIFE v3.1 appliqués." not in page


def test_a10_prototype_rendering_of_credit_note_violations_and_non_evaluation():
    multi = validate_document(str(_CN / "cn_r14_erreurs_metier_multiples.xml"), output_dir=tempfile.mkdtemp()).report
    page = _render(multi)
    assert "Avoir non conforme — corrections requises" in page and '<div class="status-value">REJETÉE</div>' in page
    for entry in multi["erreurs"]:
        assert entry["regle"] in page
    assert f'en violation : <b>{multi["portee_validation"]["regles_en_violation"]}</b>' in page
    assert "Ce périmètre est partiel" in page

    v20 = validate_document(str(_CN / "cn_en16931_ubl_2_0.xml"), output_dir=tempfile.mkdtemp()).report
    page = _render(v20)
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page
    assert "la conformité de l'avoir n'a pas été évaluée" in page
    assert "Avoir non conforme" not in page and "Facture" not in page.split("status-banner")[1].split("kpi-row")[0]

    unknown = validate_document(str(_CN / "cn_marqueur_absent.xml"), output_dir=tempfile.mkdtemp()).report
    # Refus précoce : le rapport ne publie pas le type du document ; le
    # routage (avoir reconnu à l'envoi) fixe les libellés.
    assert unknown["document_type"] == "INCONNU"
    page = _render(unknown, credit_note=True)
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page and "Portée du contrôle" not in page
    assert "Avoir ID" in page and "Facture non conforme" not in page
    labels = _prototype_functions()["result_labels"]
    assert labels(unknown, True)["ko_value"] == "NON ÉVALUÉ" and labels(unknown)["ko_value"] == "REJETÉE"


# ============================================================
# R14-FINAL — présentation des avoirs : libellés français, codes consultables
# ============================================================

def _visible(page):
    """Texte affiché : sans le lien de téléchargement (rapport JSON encodé)."""
    import re
    return re.sub(r'href="data:application/json;base64,[^"]*"', "", page)


def test_a10_prototype_credit_note_profile_is_named_and_fully_consultable():
    report = validate_document(str(_CN / "cn_en16931_valide.xml"), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report))
    line = "Profil appliqué : Avoir EN 16931 — identifiant technique : EN16931_CORE_UBL_CREDITNOTE"
    assert f'<div class="kpi-val" title="{line}">Avoir EN 16931</div>' in page     # vignette lisible, infobulle complète
    assert f">{line}</div>" in page                                                # et ligne affichée sous les vignettes
    assert report["profil"] == "EN16931_CORE_UBL_CREDITNOTE"                       # rapport inchangé


def test_a10_prototype_credit_note_refusals_show_french_labels_not_codes():
    refused = validate_document(str(_CN / "cn_en16931_ubl_2_2.xml"), output_dir=tempfile.mkdtemp()).report
    assert refused["profil"] == "UNSUPPORTED" and refused["facture_id"] == "INCONNU"
    page = _visible(_render(refused, credit_note=True))
    assert ">Non pris en charge</div>" in page and ">UNSUPPORTED</div>" not in page
    assert ">Non déterminé</div>" in page and ">INCONNU</div>" not in page
    assert "Profil indiqué par le document : Avoir EN 16931 (identifiant technique : EN16931_CORE_UBL_CREDITNOTE)" in page
    assert "Profil ou version non pris en charge" in page                          # titre du message
    assert "UNSUPPORTED_PROFILE — UNSUPPORTED_PROFILE" not in page
    assert "<b>Référence technique :</b> UNSUPPORTED_PROFILE</span>" in page       # code consultable
    assert "1 message(s) — contrôle non conclu" in page and "erreur(s) détectée(s)" not in page
    assert '<div class="kpi-label">Nb messages</div>' in page and "✕ Non évalué" in page
    assert "✕ Non conforme" not in page

    unknown = validate_document(str(_CN / "cn_marqueur_absent.xml"), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(unknown, credit_note=True))
    assert ">Non reconnu</div>" in page and ">INCONNU</div>" not in page
    assert "Profil de facturation non reconnu" in page
    assert "Profil : non reconnu — aucun profil pris en charge n&#x27;a été identifié dans le document." in page


def test_a10_prototype_credit_note_error_cards_keep_codes_in_technical_details():
    report = validate_document(str(_CN / "cn_r14_br09_pays_vendeur_absent.xml"), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report))
    assert "Règle BR-09</div>" in page and "REJ_SEMAN — BR-09</div>" not in page
    assert "<b>Référence technique :</b> REJ_SEMAN — BR-09</span>" in page
    assert "<b>Emplacement XML :</b> /cn:CreditNote/cac:AccountingSupplierParty" in page
    assert "<div class=\"desc-block\">Le pays du vendeur n'est pas renseigné dans son adresse.</div>" in page
    assert ("<div class=\"action-block\">Renseignez le code du pays dans l'adresse du vendeur, "
            "puis relancez la validation.</div>") in page
    assert "Avoir non conforme — corrections requises" in page and "✕ Non conforme" in page
    assert '<div class="kpi-label">Nb erreurs</div>' in page

    xsd = validate_document(str(_CN / "cn_frontiere_br15_montant_a_payer_absent.xml"), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(xsd))
    assert "Structure du document</div>" in page and "<b>Référence technique :</b> IRR_SYNTAX</span>" in page


def test_a10_prototype_credit_note_technical_failure_is_shown_in_plain_french():
    report = validate_document(str(_CN / "cn_en16931_valide.xml"), output_dir=tempfile.mkdtemp()).report
    failure = dict(report, statut="REJETEE", code_statut=251, nb_erreurs=1, compliance_status="NOT_EVALUATED",
                   erreurs=[{"niveau": "CONTROLE ENTREE", "code": "TECHNICAL_FAILURE", "regle": "TECHNICAL_FAILURE",
                             "message": "Défaillance technique lors de l'étape 'parser' : ValueError. "
                                        "La validation n'a pas pu être conclue.",
                             "recommandation": "Aucune correction du document n'est demandée."}])
    failure.pop("portee_validation", None)
    page = _visible(_render(failure, credit_note=True))
    assert "Contrôle interrompu</div>" in page
    assert ('<div class="desc-block">Le contrôle de ce document a été interrompu par un incident technique. '
            "Sa conformité n'a pas été évaluée.</div>") in page
    assert "<b>Détail technique :</b> Défaillance technique lors de l&#x27;étape &#x27;parser&#x27;" in page
    assert '<div class="desc-block">Défaillance technique' not in page


def test_a10_prototype_invoice_rendering_never_uses_the_credit_note_presentation():
    for path in (_INVOICE_VALID, _INVOICE_MULTI, _ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_07_malformed_xml.xml"):
        page = _visible(_render(validate_invoice(str(path), output_dir=tempfile.mkdtemp())))
        assert "Référence technique" not in page and "Emplacement XML" not in page and "Nb messages" not in page
        assert "identifiant technique" not in page and '<div class="kpi-val" title=' not in page
        assert '<div class="kpi-label">Nb erreurs</div>' in page
    # Limite déclarée : un XML illisible n'est ni une facture ni un avoir reconnu ;
    # il suit le parcours historique et garde son libellé historique.
    assert "Facture non conforme — corrections requises" in page
