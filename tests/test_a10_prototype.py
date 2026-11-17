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
    # R14 (avant publication) : le titre est le nom du champ, le code de la règle reste dans les détails.
    assert "Code pays du vendeur</div>" in page and "Règle BR-09" not in page
    assert "REJ_SEMAN — BR-09</div>" not in page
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


# ============================================================
# R14 (avant publication) — les données affichées restent du texte
# ============================================================
# Le prototype assemble du HTML : une valeur venue d'un document, d'un rapport
# ou d'un nom de fichier doit toujours être affichée comme du texte, jamais
# interprétée comme du balisage. Les chaînes d'essai sont inoffensives.

import csv
import re as _re

_MARKUP = "<strong>Exemple</strong> & \"guillemets\" 'apostrophe' é"
_AS_TEXT = "&lt;strong&gt;Exemple&lt;/strong&gt; &amp; \"guillemets\" 'apostrophe' é"
_AS_ATTRIBUTE = "&lt;strong&gt;Exemple&lt;/strong&gt; &amp; &quot;guillemets&quot; &#x27;apostrophe&#x27; é"
_DISPLAY_FUNCTIONS = ("display_text", "display_attribute", "display_inline", "selected_file_html",
                      "credit_note_error_title", "run_validation_contained")
_DISPLAY_CONSTANTS = ("_LINE_BREAKS", "_MARKDOWN_MARKS", "CREDIT_NOTE_ENGINE_TITLES", "CREDIT_NOTE_RULE_FALLBACK_TITLE")


def _display_functions():
    """Fonctions d'affichage du prototype, extraites sans exécuter le script."""
    tree = ast.parse(_PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in _DISPLAY_FUNCTIONS)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", None) in _DISPLAY_CONSTANTS for t in n.targets))]
    names = {n.name for n in nodes if isinstance(n, ast.FunctionDef)}
    assert names == set(_DISPLAY_FUNCTIONS), names
    namespace = {"html": _html, "re": _re}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(_PROTOTYPE), "exec"), namespace)
    return namespace


def _render_state(report, **state):
    """Rendu du prototype pour un rapport injecté tel quel (aucun champ remplacé)."""
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(_PROTOTYPE), default_timeout=60)
    app.session_state["uploader_key"] = 0
    app.session_state["rapport"] = report
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return _visible("\n".join(m.value for m in app.markdown))


def _report_with_markup_everywhere(credit_note):
    if credit_note:
        report = dict(validate_document(str(_CN / "cn_en16931_valide.xml"), output_dir=tempfile.mkdtemp()).report)
        report["profile_id"] = _MARKUP
        report["portee_validation"] = dict(
            report["portee_validation"], mention=_MARKUP, referentiel=_MARKUP, regles_non_evaluees=1,
            detail_non_evaluees=[{"regle": _MARKUP, "motif": _MARKUP, "explication": _MARKUP}])
    else:
        report = dict(validate_invoice(str(_INVOICE_VALID), output_dir=tempfile.mkdtemp()))
    business = {"niveau": "REGLE METIER", "code": _MARKUP, "regle": _MARKUP, "message": _MARKUP,
                "recommandation": _MARKUP, "champ_bt": _MARKUP, "nom_champ": _MARKUP, "balise_xml": _MARKUP,
                "valeur_recue": _MARKUP, "valeur_attendue": _MARKUP, "ligne": 3, "colonne": 4, "occurrences": 2}
    structure = dict(business, niveau="SYNTAXIQUE XSD", code="IRR_SYNTAX", regle="IRR_SYNTAX",
                     message=_MARKUP + ". Balise attendue : " + _MARKUP)
    engine = dict(business, niveau="CONTROLE ENTREE")
    report.update(statut="REJETEE", code_statut=251, nb_erreurs=3, facture_id=_MARKUP, format_detecte=_MARKUP,
                  profil=_MARKUP, erreurs=[business, structure, engine], date_validation="2026-01-01T00:00:00",
                  _filepath=_MARKUP)
    return report


def test_a10_prototype_document_data_is_displayed_as_text_not_as_markup():
    """Parcours réel : le code de catégorie du document ressemble à du balisage."""
    report = validate_document(str(_CN / "cn_r14_affichage_texte_balise.xml"), output_dir=tempfile.mkdtemp()).report
    (entry,) = report["erreurs"]
    # Le moteur publie la valeur du document telle quelle : c'est l'affichage qui la protège.
    assert entry["regle"] == "BR-CL-18" and entry["valeur_recue"] == _MARKUP and f"« {_MARKUP} »" in entry["message"]
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written["erreurs"] == [entry]
    page = _render_state(dict(report))
    assert "<strong>" not in page and "</strong>" not in page
    assert (f'<div class="desc-block">Le code de catégorie de TVA « {_AS_TEXT} » de l\'article de la ligne '
            "d'avoir n° 1 n'appartient pas à la liste des codes admis.</div>") in page
    assert f"Valeur reçue : <code>{_AS_TEXT}</code>" in page
    assert "&amp;amp;" not in page and "&amp;lt;" not in page          # jamais échappé deux fois


@pytest.mark.parametrize("credit_note", [False, True], ids=["facture", "avoir"])
def test_a10_prototype_every_dynamic_value_is_escaped_at_its_rendering_point(credit_note):
    report = _report_with_markup_everywhere(credit_note)
    page = _render_state(report, avoir=credit_note)
    assert "<strong>" not in page and "</strong>" not in page
    assert "&amp;amp;" not in page and "&amp;lt;" not in page and "&amp;quot;" not in page
    # Chaque point de rendu montre la valeur comme du texte.
    for fragment in (
        f'<div class="kpi-val">{_AS_TEXT}</div>',                      # identifiant du document, format
        f'<div class="desc-block">{_AS_TEXT}</div>',                   # message
        f'<div class="action-block">{_AS_TEXT}</div>',                 # recommandation
        f"Valeur reçue : <code>{_AS_TEXT}</code>", f"Valeur attendue : <code>{_AS_TEXT}</code>",
        f'<div class="save-block">{_AS_TEXT}</div>',                   # chemin du rapport
        f'<div class="desc-block">{_AS_TEXT}.<br><br>Balise attendue : {_AS_TEXT}</div>',   # retour à la ligne du programme conservé
    ):
        assert fragment in page, fragment
    if credit_note:
        assert f'title="Profil appliqué : {_AS_ATTRIBUTE} — identifiant technique : {_AS_ATTRIBUTE}"' in page
        assert f"<b>Emplacement XML :</b> {_AS_TEXT}</span>" in page
        assert f"<li><b>{_AS_ATTRIBUTE}</b> : {_AS_ATTRIBUTE}</li>" in page
        assert f"la conformité complète à {_AS_TEXT} n'est pas établie" not in page   # bandeau positif non affiché (rejet)
    else:
        assert f"<b>Balise XML :</b> {_AS_TEXT}</span>" in page
        assert f"<b>Champ :</b> {_AS_TEXT} — {_AS_TEXT}</span>" in page
        assert f'<div class="err-title"><span class="badge badge-metier">Règle métier</span>{_AS_TEXT} — {_AS_TEXT}</div>' in page
    # Aucun attribut HTML ne reçoit de guillemet venu des données.
    assert _re.search(r'title="[^"]*"guillemets"', page) is None
    # Le rapport injecté n'a pas été modifié par l'affichage.
    assert report["facture_id"] == _MARKUP and report["erreurs"][0]["message"] == _MARKUP


def test_a10_prototype_line_breaks_in_data_never_end_a_display_block():
    report = _report_with_markup_everywhere(True)
    spaced = "S\n\n**gras** [lien](exemple)\r\n\r\nfin"
    report["erreurs"] = [dict(report["erreurs"][0], message=spaced, valeur_recue=spaced, recommandation=spaced)]
    report["nb_erreurs"] = 1
    page = _render_state(report, avoir=True)
    assert "**gras** [lien](exemple)" in page
    assert "\n\n**gras**" not in page and "\r\n\r\nfin" not in page and "\n\nfin" not in page
    assert "Valeur reçue : <code>S **gras** [lien](exemple) fin</code>" in page
    assert '<div class="desc-block">S **gras** [lien](exemple) fin</div>' in page


def test_a10_prototype_selected_file_name_is_text_in_its_inline_context():
    line = _display_functions()["selected_file_html"]
    prefix = ("<span style='font-size:14px;color:#334155;font-weight:500;'>Fichier sélectionné : "
              "<b style='color:#0C1A2E;'>")
    for name in ("ubl_valid_01_standard.xml", "<strong>Exemple</strong> & *gras* _souligné_ [lien](exemple) `code`.xml",
                 "avoir \"guillemets\" 'apostrophe' é #1 ~x~ $y$ :z: !a.xml"):
        rendered = line(name)
        assert rendered.startswith(prefix) and rendered.endswith("</b></span>")
        inner = rendered[len(prefix):-len("</b></span>")]
        assert not set(inner) & set("<>*_[]()`\\!~$:|\"'"), inner         # ni balise ni marque de mise en forme
        assert _html.unescape(inner) == name                              # rien n'est perdu : même texte affiché


def test_a10_prototype_program_line_breaks_are_kept_for_invoices():
    report = validate_invoice(str(_ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_01_tva_incorrecte.xml"),
                              output_dir=tempfile.mkdtemp())
    assert any(e["regle"] == "BR-S-9" for e in report["erreurs"])
    page = _visible(_render(report))
    assert ".<br>Valeur déclarée" in page and "&lt;br&gt;" not in page


# ---- Titres des cartes d'un avoir : lisibles, codes dans les détails ----

_IDENTIFIER_IN_TITLE = _re.compile(r"\b(?:BR|UBL)-|\bB[TG]-\d|_|REJ|IRR")


def test_a10_prototype_credit_note_card_titles_are_readable_for_every_delivered_rule(tmp_path):
    title_of = _display_functions()["credit_note_error_title"]
    with (_CN / "CATALOGUE_FIXTURES_CREDITNOTE.csv").open(encoding="utf-8", newline="") as stream:
        fixtures = [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]
    titles = {}
    for name in fixtures:
        report = validate_document(str(_CN / name), output_dir=str(tmp_path)).report
        for entry in report["erreurs"]:
            if entry["niveau"] != "REGLE METIER":
                continue
            title, technical = title_of(entry)
            assert title == entry["nom_champ"] and title[0].isupper(), (name, title)
            assert _IDENTIFIER_IN_TITLE.search(title) is None, (name, title)
            assert technical == f"REJ_SEMAN — {entry['regle']}"            # le code reste consultable
            titles.setdefault(entry["regle"], set()).add(title)
    assert len(titles) == 30
    # Sans nom de champ publié : intitulé générique lisible, jamais un code.
    assert title_of({"niveau": "REGLE METIER", "code": "REJ_SEMAN", "regle": "BR-99"}) == (
        "Règle métier non respectée", "REJ_SEMAN — BR-99")
    assert title_of({"niveau": "SYNTAXIQUE XSD", "code": "IRR_SYNTAX", "regle": "IRR_SYNTAX"}) == (
        "Structure du document", "IRR_SYNTAX")
    assert title_of({"niveau": "CONTROLE ENTREE", "code": "TECHNICAL_FAILURE", "regle": "TECHNICAL_FAILURE"}) == (
        "Contrôle interrompu", "TECHNICAL_FAILURE")


def test_a10_prototype_credit_note_card_shows_field_name_as_title_and_codes_as_details():
    report = validate_document(str(_CN / "cn_r14_br09_pays_vendeur_absent.xml"), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report))
    assert ('<div class="err-title"><span class="badge badge-metier">Règle métier</span>'
            "Code pays du vendeur</div>") in page
    assert "Règle BR-09" not in page
    assert "<b>Référence technique :</b> REJ_SEMAN — BR-09</span>" in page
    assert "<b>Champ :</b> BT-40</span>" in page                           # le nom du champ est le titre
    assert "<b>Emplacement XML :</b> /cn:CreditNote/cac:AccountingSupplierParty" in page
    # Facture AIFE : titre et étiquettes historiques, à l'identique.
    invoice = _visible(_render(validate_invoice(str(_INVOICE_MULTI), output_dir=tempfile.mkdtemp())))
    assert "REJ_SEMAN — " in invoice and "Référence technique" not in invoice


# ---- Bandeau du parcours : 19 règles pour une facture AIFE seulement ----

def test_a10_prototype_pipeline_banner_never_announces_19_rules_for_a_credit_note():
    step = "Règles métier (19) &nbsp;&rarr;&nbsp;"
    for path in (_INVOICE_VALID, _INVOICE_MULTI, _ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_07_malformed_xml.xml"):
        page = _render(validate_invoice(str(path), output_dir=tempfile.mkdtemp()))
        assert page.count(step) == 1                                    # facture : bandeau historique
    for name, expected in (("cn_en16931_valide.xml", "Règles métier EN 16931 (30)"),
                           ("cn_r14_erreurs_metier_multiples.xml", "Règles métier EN 16931 (30)"),
                           ("cn_en16931_erreurs_xsd_multiples.xml", "Règles métier (non exécutées)"),
                           ("cn_en16931_ubl_2_0.xml", "Règles métier (non exécutées)"),
                           ("cn_en16931_ubl_2_2.xml", "Règles métier (non exécutées)"),
                           ("cn_marqueur_absent.xml", "Règles métier (non exécutées)")):
        report = validate_document(str(_CN / name), output_dir=tempfile.mkdtemp()).report
        page = _render(report, credit_note=True)
        assert "Règles métier (19)" not in page, name
        assert page.count(expected + " &nbsp;&rarr;&nbsp;") == 1, name
        assert (expected == "Règles métier EN 16931 (30)") == (report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE"])
        assert "Validation XSD &nbsp;&rarr;&nbsp;" in page and "Rapport JSON" in page


# ---- Incident technique : jamais de trace technique à l'écran pour un avoir ----

def test_a10_prototype_engine_incident_is_contained_for_credit_notes_only():
    contained = _display_functions()["run_validation_contained"]

    def failing(_path, _output_dir):
        raise OSError("incident simulé")

    assert contained("x.xml", "out", True, failing) == (None, True)
    with pytest.raises(OSError):                                        # facture : comportement historique
        contained("x.xml", "out", False, failing)
    assert contained("x.xml", "out", True, lambda p, o: {"code_statut": 250}) == ({"code_statut": 250}, False)
    assert contained("x.xml", "out", False, lambda p, o: {"code_statut": 251}) == ({"code_statut": 251}, False)


def test_a10_prototype_incident_screen_is_plain_french_without_technical_trace():
    page = _render_state(None, avoir=True, incident=True)
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page
    assert "Contrôle interrompu — la conformité de l'avoir n'a pas été évaluée" in page
    assert ("Le contrôle de ce document a été interrompu par un incident technique. "
            "Sa conformité n'a pas été évaluée. Aucun rapport n'a été enregistré.") in page
    assert "Relancez la validation" in page and "Règles métier (19)" not in page
    for artefact in ("Traceback", "OSError", "Errno", ".py", "Facture"):
        assert artefact not in page.split("status-banner ko")[1], artefact
    # Sans incident : écran d'accueil historique.
    home = _render_state(None)
    assert "Sélectionnez un fichier XML UBL pour lancer la validation." in home and "NON ÉVALUÉ" not in home


@pytest.mark.parametrize("name, banner", [
    ("cn_en16931_valide.xml", "AUCUNE ANOMALIE"),                       # sans violation
    ("cn_r14_br09_pays_vendeur_absent.xml", "REJETÉE"),                 # une violation
    ("cn_r14_erreurs_metier_multiples.xml", "REJETÉE"),                 # plusieurs violations
    ("cn_en16931_erreurs_xsd_multiples.xml", "REJETÉE"),                # structure
    ("cn_marqueur_absent.xml", "NON ÉVALUÉ"),                           # profil non reconnu
    ("cn_en16931_ubl_2_2.xml", "NON ÉVALUÉ"),                           # version refusée
    ("cn_r14_br06_deux_noms_legaux.xml", "AUCUNE ANOMALIE"),            # règle non évaluable
])
def test_a10_prototype_credit_note_screens_never_show_machine_artefacts(name, banner):
    report = validate_document(str(_CN / name), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report, credit_note=True))
    assert f'<div class="status-value">{banner}</div>' in page
    body = _re.sub(r"<[^>]*>", "", page.split('<div class="app-header">')[1])
    for artefact in ("Traceback", "None"):
        assert artefact not in body, (name, artefact)
    titles = _re.findall(r'<div class="err-title">(?:<span[^>]*>[^<]*</span>)?([^<]*)</div>', page)
    assert len(titles) == report["nb_erreurs"]
    for title in titles:
        assert _IDENTIFIER_IN_TITLE.search(title) is None, (name, title)
