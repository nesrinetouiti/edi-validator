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


def _render(report, credit_note=None, auto_invoice=None):
    from streamlit.testing.v1 import AppTest

    report = dict(report)
    report["date_validation"] = "2026-01-01T00:00:00"
    report["_filepath"] = "reports/json/a10_tests/rapport_neutralise.json"
    app = AppTest.from_file(str(_PROTOTYPE), default_timeout=60)
    app.session_state["uploader_key"] = 0
    app.session_state["rapport"] = report
    if credit_note is not None:
        app.session_state["avoir"] = credit_note
    if auto_invoice is not None:
        app.session_state["detection_auto"] = auto_invoice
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
    # R17 — attendu actualisé. Avant : `"service_context" not in source and "ValidationTargetContext" not in
    # source` (le prototype ne transmettait aucune demande de profil au moteur). Après : une seule demande,
    # fermée, peut être transmise — la facture CII D16B, sur confirmation explicite de l'écran pour un fichier
    # CII (la version d'un document CII ne peut pas être lue dans le fichier). Aucune valeur libre, aucun
    # autre profil, toujours aucune liste de choix.
    assert source.count("service_context") == 1 and source.count("ValidationTargetContext(") == 1
    assert source.count("ValidationTargetContext(profile_id=CII_D16B_PROFILE_ID) if cii_d16b else None") == 1
    assert source.count('CII_D16B_PROFILE_ID = "CII_D16B_INVOICE"') == 1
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


def test_a10_prototype_peppol_credit_note_is_named_avoir_peppol_bis():
    """R19 : un avoir Peppol BIS reconnu est présenté « Avoir Peppol BIS » (présentation seulement ; un avoir
    passe toujours par le moteur multiprofil, routage inchangé). Structure contrôlée, règles non contrôlées
    (plafond PARSED) : contrôle non conclu, jamais « conforme » ; rien ne le nomme avoir EN 16931 ni facture."""
    path = _ROOT / "tests" / "fixtures" / "creditnote_peppol" / "cnp_valide_billing_01.xml"
    report = validate_document(str(path), output_dir=tempfile.mkdtemp()).report
    # R20, lot 1 — attendus actualisés (avant : niveau PARSED, « Structure contrôlée — règles métier non contrôlées »,
    # statut « NON ÉVALUÉ ») : les règles de la composition s'exécutent ; l'avoir valide est présenté comme l'avoir
    # EN 16931 valide (« AUCUNE ANOMALIE », mention de portée partielle), jamais « conforme ».
    assert report["profil"] == "PEPPOL_BIS_UBL_CREDITNOTE" and report["validation_level"] == "SEMANTIC_RULES"
    page = _visible(_render(report))
    line = "Profil appliqué : Avoir Peppol BIS — identifiant technique : PEPPOL_BIS_UBL_CREDITNOTE"
    assert f'<div class="kpi-val" title="{line}">Avoir Peppol BIS</div>' in page and f">{line}</div>" in page
    assert "Structure contrôlée — règles métier non contrôlées" not in page
    assert '<div class="status-value">AUCUNE ANOMALIE</div>' in page and "Avoir ID" in page
    assert "la conformité complète à Peppol BIS Billing 3.0 n'est pas établie" in page
    assert "Avoir EN 16931" not in page and "Facture Peppol BIS" not in page and "✓\xa0Conforme" not in page
    source = _PROTOTYPE.read_text(encoding="utf-8")
    assert '"PEPPOL_BIS_UBL_CREDITNOTE": "Avoir Peppol BIS",' in source
    # Routage : un avoir n'est jamais une facture d'un autre profil reconnu (parcours du moteur, inchangé).
    routed = _other_profile_routing()["is_invoice_of_another_recognised_profile"]
    assert routed(str(path)) is False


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


# ============================================================
# R16-a — facture EN 16931 : détection automatique sur option explicite
# ============================================================
# Les factures AIFE du projet portent le même identifiant de profil que les
# factures EN 16931 : la détection seule ne peut pas les départager. Une
# facture suit donc le service historique AIFE, sauf option explicite de
# l'écran ; l'option ne choisit aucun profil, le moteur l'identifie.

_INV = _ROOT / "tests" / "fixtures" / "invoice_en16931"
_INV_VALID = _INV / "inv_en16931_valide.xml"
_INV_PROFILE = "EN16931_CORE_UBL_INVOICE"


def _invoice_rows_with_violations():
    with (_INV / "CATALOGUE_FIXTURES_INVOICE_EN16931.csv").open(encoding="utf-8", newline="") as stream:
        return [row["fixture"] for row in csv.DictReader(stream) if row["regles_violees"]]


def test_a10_prototype_automatic_detection_is_one_explicit_option_unchecked_by_default():
    source = _PROTOTYPE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr in ("checkbox", "toggle")]
    # R17 — attendu actualisé (avant : une seule case à l'écran, `len(calls) == 1`). L'option générale reste
    # unique, inchangée et décochée par défaut ; une seconde case, de confirmation, n'est créée que pour un
    # fichier CII (sous `if is_cii_upload(...)`), décochée par défaut elle aussi.
    calls.sort(key=lambda call: call.lineno)
    assert [call.func.attr for call in calls] == ["checkbox", "checkbox"]
    assert [call.args[0].id for call in calls] == ["AUTO_DETECTION_LABEL", "CII_CONFIRMATION_LABEL"]
    for call in calls:
        assert "value" not in {keyword.arg for keyword in call.keywords} and len(call.args) == 1
    conditions = [n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Call)
                  and getattr(n.test.func, "id", None) == "is_cii_upload"]
    assert len(conditions) == 1
    guarded = [n for n in ast.walk(conditions[0]) if n in calls]
    assert guarded == [calls[1]]                                   # seule la confirmation CII est conditionnelle
    # Aucun choix de profil à l'écran : ni liste, ni bouton radio, ni cible imposée au moteur.
    assert "st.selectbox" not in source and "st.radio" not in source and "target" not in source
    constants = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "").startswith("AUTO_DETECTION_")}
    assert constants["AUTO_DETECTION_LABEL"] == "Identifier automatiquement le profil de la facture"
    assert constants["AUTO_DETECTION_HELP"] == (
        "Option décochée : la facture est contrôlée selon AIFE BASE (parcours historique). "
        "Option cochée : le profil est identifié à partir de la facture elle-même ; "
        "à utiliser pour une facture EN 16931. "
        "Un avoir est toujours contrôlé selon le profil qu'il déclare.")


def test_a10_prototype_invoice_route_is_aife_unless_automatic_detection_is_requested():
    run = _prototype_functions()["run_validation"]
    # Sans l'option : service historique AIFE, y compris pour une facture EN 16931.
    for path in (_INV_VALID, _INVOICE_VALID, _INVOICE_MULTI):
        default = run(str(path), tempfile.mkdtemp())
        assert _neutral(default) == _neutral(validate_invoice(str(path), output_dir=tempfile.mkdtemp())), path.name
        assert "portee_validation" not in default
    # Avec l'option : rapport du moteur multiprofil, profil identifié par le moteur.
    auto = run(str(_INV_VALID), tempfile.mkdtemp(), auto_detection=True)
    assert _neutral(auto) == _neutral(validate_document(str(_INV_VALID), output_dir=tempfile.mkdtemp()).report)
    assert auto["profile_id"] == _INV_PROFILE and auto["ruleset_used"] == ["EN16931_CORE_INVOICE"]
    written = json.loads(Path(auto["_filepath"]).read_text(encoding="utf-8"))
    assert written["erreurs"] == auto["erreurs"]
    # L'option n'impose aucun profil : un document sans identifiant reste non reconnu.
    unknown = run(str(_INV / "inv_marqueur_absent.xml"), tempfile.mkdtemp(), auto_detection=True)
    assert unknown["profile_id"] is None and unknown["compliance_status"] == "NOT_EVALUATED"
    assert unknown["ruleset_used"] == []
    # Un avoir suit le même parcours, option cochée ou non.
    credit_note = _CN / "cn_en16931_valide.xml"
    assert _neutral(run(str(credit_note), tempfile.mkdtemp(), auto_detection=True)) == _neutral(
        run(str(credit_note), tempfile.mkdtemp()))


def test_a10_prototype_automatic_detection_never_runs_the_aife_or_credit_note_rules(monkeypatch):
    run = _prototype_functions()["run_validation"]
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

    run(str(_INV_VALID), tempfile.mkdtemp(), auto_detection=True)
    called = {k for k, n in counts.items() if n}
    assert called and all(k.startswith("EN16931-INV.") for k in called)
    for key in counts:
        counts[key] = 0
    # Sans l'option, aucune règle EN 16931 n'est appelée, même pour une facture EN 16931.
    run(str(_INV_VALID), tempfile.mkdtemp())
    run(str(_INVOICE_VALID), tempfile.mkdtemp())
    called = {k for k, n in counts.items() if n}
    assert called and not any(k.startswith("EN16931-") for k in called)


def test_a10_prototype_labels_of_an_invoice_in_automatic_detection():
    labels = _prototype_functions()["result_labels"]
    report = validate_document(str(_INV_VALID), output_dir=tempfile.mkdtemp()).report
    assert labels(report, False, True) == {
        "document": "Facture", "ok_value": "AUCUNE ANOMALIE",
        "ok_center": "Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                     "la conformité complète à EN 16931 n'est pas établie",
        "ko_value": "REJETÉE", "ko_center": "Facture non conforme — corrections requises",
        "no_error_caption": report["portee_validation"]["mention"],
        "scope": report["portee_validation"],
    }
    refused = labels({"compliance_status": "NOT_EVALUATED", "document_type": "INCONNU"}, False, True)
    assert refused == {
        "document": "Facture", "ok_value": "ACCEPTÉE",
        "ok_center": "Facture acceptée — aucune non-conformité détectée",
        "ko_value": "NON ÉVALUÉ",
        "ko_center": "Contrôle non conclu — la conformité de la facture n'a pas été évaluée",
        "no_error_caption": "Facture acceptée : aucune non-conformité détectée selon les contrôles appliqués.",
        "scope": None,
    }
    # Un avoir reste un avoir ; sans l'option, les libellés historiques sont inchangés.
    assert labels({"document_type": "CreditNote"}, False, True)["document"] == "Avoir"
    assert labels({"document_type": "CreditNote"}, False, True) == labels({"document_type": "CreditNote"}, True)
    assert labels({"document_type": "Invoice", "code_statut": 251})["ko_value"] == "REJETÉE"
    assert "AIFE v3.1" in labels({"document_type": "Invoice"})["no_error_caption"]


def test_a10_prototype_rendering_of_a_valid_invoice_in_automatic_detection():
    report = validate_document(str(_INV_VALID), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report, auto_invoice=True))
    scope = report["portee_validation"]
    assert '<div class="status-value">AUCUNE ANOMALIE</div>' in page and "✓\u00a0Aucune anomalie — contrôle partiel" in page
    assert ("Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
            "la conformité complète à EN 16931 n'est pas établie") in page
    assert '<div class="status-value">ACCEPTÉE</div>' not in page and "✓\u00a0Conforme" not in page
    assert '<div class="kpi-label">Facture ID</div>' in page and "Avoir" not in page
    line = "Profil appliqué : Facture EN 16931 — identifiant technique : EN16931_CORE_UBL_INVOICE"
    assert f'<div class="kpi-val" title="{line}">Facture EN 16931</div>' in page and f">{line}</div>" in page
    assert "Portée du contrôle — couverture partielle" in page and _html.escape(scope["mention"]) in page
    assert f'Règles appelées : <b>{scope["regles_appelees"]}</b>' in page
    assert page.count(f"Règles métier EN 16931 ({scope['regles_appelees']}) &nbsp;&rarr;&nbsp;") == 1
    assert "Règles métier (19)" not in page and "selon les contrôles AIFE v3.1 appliqués." not in page
    assert report["statut"] == "ACCEPTEE" and report["code_statut"] == 250 and report["profil"] == _INV_PROFILE


@pytest.mark.parametrize("name", _invoice_rows_with_violations())
def test_a10_prototype_invoice_violation_cards_are_readable_for_every_delivered_rule(name):
    report = validate_document(str(_INV / name), output_dir=tempfile.mkdtemp()).report
    assert report["nb_erreurs"] >= 1 and report["profil"] == _INV_PROFILE
    page = _visible(_render(report, auto_invoice=True))
    assert "Facture non conforme — corrections requises" in page and '<div class="status-value">REJETÉE</div>' in page
    assert "Avoir" not in page and "/cn:CreditNote" not in page and "Règle métier non respectée" not in page
    titles = _re.findall(r'<div class="err-title">(?:<span[^>]*>[^<]*</span>)?([^<]*)</div>', page)
    assert len(titles) == report["nb_erreurs"]
    for entry, title in zip(report["erreurs"], titles):
        assert entry["niveau"] == "REGLE METIER"
        assert title == entry["nom_champ"] and title[0].isupper(), (name, title)
        assert _IDENTIFIER_IN_TITLE.search(title) is None, (name, title)
        assert f"<b>Référence technique :</b> REJ_SEMAN — {entry['regle']}</span>" in page
        assert f'<div class="desc-block">{_html.escape(entry["message"], quote=False)}</div>' in page
        assert f'<div class="action-block">{_html.escape(entry["recommandation"], quote=False)}</div>' in page
    assert "<b>Emplacement XML :</b> /ubl:Invoice" in page
    assert f'en violation : <b>{report["portee_validation"]["regles_en_violation"]}</b>' in page


@pytest.mark.parametrize("name, banner, profile, step", [
    ("inv_marqueur_absent.xml", "NON ÉVALUÉ", "Non reconnu", "Règles métier (non exécutées)"),
    ("inv_en16931_ubl_2_2.xml", "NON ÉVALUÉ", "Non pris en charge", "Règles métier (non exécutées)"),
    ("inv_en16931_ubl_2_0.xml", "NON ÉVALUÉ", "Non pris en charge", "Règles métier (non exécutées)"),
    ("inv_en16931_erreurs_xsd_multiples.xml", "REJETÉE", "Facture EN 16931", "Règles métier (non exécutées)"),
])
def test_a10_prototype_invoice_refusals_in_automatic_detection(name, banner, profile, step):
    report = validate_document(str(_INV / name), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report, auto_invoice=True))
    assert f'<div class="status-value">{banner}</div>' in page
    assert f">{profile}</div>" in page and ">INCONNU</div>" not in page and ">UNSUPPORTED</div>" not in page
    assert page.count(step + " &nbsp;&rarr;&nbsp;") == 1 and "Règles métier (19)" not in page
    assert "Avoir" not in page and "l'avoir" not in page
    if banner == "NON ÉVALUÉ":
        assert "Contrôle non conclu — la conformité de la facture n'a pas été évaluée" in page
        assert "Facture non conforme" not in page and '<div class="kpi-label">Nb messages</div>' in page
        assert "contrôle non conclu" in page and "✕\u00a0Non évalué" in page
    else:
        assert "Facture non conforme — corrections requises" in page and "Structure du document</div>" in page
    body = _re.sub(r"<[^>]*>", "", page.split('<div class="app-header">')[1])
    for artefact in ("Traceback", "None"):
        assert artefact not in body, (name, artefact)


def test_a10_prototype_incident_in_automatic_detection_is_contained_and_names_the_invoice():
    page = _render_state(None, detection_auto=True, incident=True)
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page
    assert "Contrôle interrompu — la conformité de la facture n'a pas été évaluée" in page
    assert "l'avoir" not in page and "Règles métier (19)" not in page
    for artefact in ("Traceback", "OSError", "Errno", ".py"):
        assert artefact not in page.split("status-banner ko")[1], artefact
    # Avoir : libellé inchangé.
    assert "la conformité de l'avoir n'a pas été évaluée" in _render_state(None, avoir=True, incident=True)


def test_a10_prototype_aife_rendering_ignores_the_option_when_it_is_not_set():
    for path in (_INVOICE_VALID, _INVOICE_MULTI):
        report = validate_invoice(str(path), output_dir=tempfile.mkdtemp())
        assert _render(report) == _render(report, auto_invoice=False)


# ============================================================
# R16-a — retouches de présentation relevées à l'essai réel
# ============================================================

def _input_refusal(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    return validate_document(str(path), output_dir=str(tmp_path)).report


@pytest.mark.parametrize("name, data, code, title", [
    ("illisible.xml", b"<?xml version='1.0'?><Invoice><a></Invoice>", "IRR_XML_MALFORMED", "Document XML illisible"),
    ("vide.xml", b"", "IRR_EMPTY_FILE", "Fichier vide"),
    ("texte.xml", b"bonjour", "IRR_NOT_XML", "Fichier qui n'est pas un document XML"),
])
def test_a10_prototype_input_refusals_of_an_invoice_in_automatic_detection_have_a_readable_title(
        tmp_path, name, data, code, title):
    report = _input_refusal(tmp_path, name, data)
    assert [entry["code"] for entry in report["erreurs"]] == [code]
    page = _visible(_render(report, auto_invoice=True))
    titles = _re.findall(r'<div class="err-title">(?:<span[^>]*>[^<]*</span>)?([^<]*)</div>', page)
    assert titles == [title]                                      # plus de code technique dans le titre
    assert f"<b>Référence technique :</b> {code}</span>" in page  # le code reste dans la référence technique
    assert f'<div class="desc-block">{_html.escape(report["erreurs"][0]["message"], quote=False)}</div>' in page
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page
    assert "Contrôle non conclu — la conformité de la facture n'a pas été évaluée" in page
    # Parcours historique (option non cochée) : rendu inchangé, titre historique.
    legacy = _visible(_render(report))
    assert title not in legacy and f"{code} — {code}" in legacy


def test_a10_prototype_engine_titles_cover_every_input_control_code():
    titles = _display_functions()["CREDIT_NOTE_ENGINE_TITLES"]
    source = (_ROOT / "pipeline" / "input_handler.py").read_text(encoding="utf-8")
    codes = set(_re.findall(r'"(IRR_[A-Z_]+)"', source))
    assert codes == {"IRR_EMPTY_FILE", "IRR_TYPE", "IRR_TAILLE", "IRR_NOT_XML", "IRR_XML_MALFORMED",
                     "IRR_XML_INVALID_CHAR"}
    for code in codes:
        assert titles[code] and "IRR_" not in titles[code] and titles[code][0].isupper(), code


def test_a10_prototype_automatic_detection_option_is_placed_before_the_buttons():
    source = _PROTOTYPE.read_text(encoding="utf-8")
    option, launch = source.index("detection_auto = st.checkbox("), source.index('st.button("Lancer la validation"')
    assert source.index("with col_name:") < option < source.index("with col_btn:") < launch


# ============================================================
# R15-b — facture Peppol BIS : confiée d'office au moteur multiprofil
# ============================================================
# Une facture reste sur le service AIFE sauf si la détection reconnaît, sans
# ambiguïté, un profil activé autre qu'AIFE. L'identification Peppol n'est
# portée par aucune facture AIFE du projet : la facture Peppol reconnue est
# confiée au moteur multiprofil sans case à cocher, et présentée comme une
# facture en détection automatique. Pour la facture EN 16931 (identification
# partagée avec les factures AIFE), rien ne change.

_PEP = _ROOT / "tests" / "fixtures" / "invoice_peppol"
_PEP_VALID = _PEP / "pep_valide_processus_01.xml"
_PEP_PROFILE = "PEPPOL_BIS_UBL_INVOICE"
_PEP_REAL = _ROOT / "data" / "real_cases" / "peppol"
_OTHER_PROFILE_NAMES = ("PROFILES_SHARING_THE_AIFE_MARKER", "ACTIVATED_PROFILE_STATUSES",
                        "is_invoice_of_another_recognised_profile")


def _other_profile_routing(**overrides):
    """Fonction de routage d'office du prototype et ses deux constantes,
    extraites telles quelles, liées aux mêmes objets du moteur que le prototype."""
    from profiles.models import ProfileStatus
    from profiles.registry import get_profile

    tree = ast.parse(_PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in _OTHER_PROFILE_NAMES)
             or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in _OTHER_PROFILE_NAMES)]
    assert len(nodes) == 3
    namespace = {"Path": Path, "DocumentType": DocumentType, "ProfileStatus": ProfileStatus,
                 "detect_document": detect_document, "get_profile": get_profile}
    namespace.update(overrides)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(_PROTOTYPE), "exec"), namespace)
    return namespace


def test_a10_prototype_recognises_a_peppol_invoice_and_leaves_every_other_document_on_its_route():
    namespace = _other_profile_routing()
    routed = namespace["is_invoice_of_another_recognised_profile"]
    # Liste fermée des profils dont l'identification est aussi portée par les factures AIFE.
    assert namespace["PROFILES_SHARING_THE_AIFE_MARKER"] == frozenset({_INV_PROFILE})
    # Facture Peppol reconnue : les quatre processus, un suffixe admis, les exemples officiels.
    for name in ("pep_valide_processus_01.xml", "pep_valide_processus_02_reponse.xml",
                 "pep_valide_processus_france_regulated.xml", "pep_valide_processus_france_non_regulated.xml",
                 "pep_marqueur_suffixe_extension.xml", "pep_marqueur_espaces_xml.xml", "pep_version_ubl_2_2.xml",
                 "pep_structure_une_erreur.xml"):
        assert routed(str(_PEP / name)) is True, name
    real = sorted((_PEP_REAL / "valid").glob("*.xml")) + sorted((_PEP_REAL / "edge").glob("*.xml"))
    assert len(real) == 8 and all(routed(str(path)) is True for path in real)
    # Factures AIFE du projet et facture EN 16931 (identification partagée) : parcours historique.
    for folder in ("valid", "invalid", "external"):
        for name in sorted(os.listdir(_ROOT / "data" / "a10_tests" / folder)):
            assert routed(str(_ROOT / "data" / "a10_tests" / folder / name)) is False, name
    assert routed(str(_INV_VALID)) is False and routed(str(_ROOT / "data" / "valid" / "ubl_valide_complet.xml")) is False
    assert detect_document(_INV_VALID).resolved_profile_id == _INV_PROFILE
    # Identification Peppol incomplète ou refusée : profil non reconnu, la facture reste sur le service AIFE.
    for name in ("pep_processus_absent.xml", "pep_processus_inconnu.xml", "pep_processus_duplique.xml",
                 "pep_marqueur_double_deux_points.xml", "pep_marqueur_conformant.xml",
                 "pep_marqueur_customization_duplique.xml", "pep_marqueur_en16931_strict_processus_peppol.xml"):
        assert routed(str(_PEP / name)) is False, name
    assert routed(str(_INV / "inv_marqueur_absent.xml")) is False
    # Un avoir n'est jamais une facture, même avec les marqueurs Peppol.
    assert routed(str(_CN / "cn_en16931_valide.xml")) is False and routed(str(_CN / "cn_marqueur_peppol.xml")) is False
    assert routed(str(_PEP_REAL / "unsupported" / "base-creditnote-correction.xml")) is False
    # Document illisible, vide ou absent : la détection échoue, le parcours historique n'est pas modifié.
    assert routed(str(_PEP / "pep_xml_illisible.xml")) is False
    assert routed(str(_ROOT / "data" / "invalid" / "ubl_invalid_00_empty.xml")) is False
    assert routed(str(_ROOT / "fichier_inexistant.xml")) is False


def test_a10_prototype_in_doubt_an_invoice_stays_on_the_aife_service():
    from profiles.models import ProfileStatus

    def failing(*_args, **_kwargs):
        raise RuntimeError("incident de détection")

    class _Planned:
        profile_status = ProfileStatus.PLANNED

    path = str(_PEP_VALID)
    assert _other_profile_routing()["is_invoice_of_another_recognised_profile"](path) is True
    # Incident de la détection ou du registre : False, jamais d'exception.
    for override in ({"detect_document": failing}, {"get_profile": failing}):
        assert _other_profile_routing(**override)["is_invoice_of_another_recognised_profile"](path) is False
    # Profil reconnu mais non activé : la facture reste sur le service AIFE.
    planned = _other_profile_routing(get_profile=lambda profile_id: _Planned())
    assert planned["is_invoice_of_another_recognised_profile"](path) is False
    assert planned["ACTIVATED_PROFILE_STATUSES"] == (ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED)


def test_a10_prototype_route_of_a_peppol_invoice_is_the_engine_never_the_aife_service(monkeypatch):
    source = _PROTOTYPE.read_text(encoding="utf-8")
    # Le script décide du parcours avec cette seule expression : l'option OU la reconnaissance d'un autre profil.
    assert source.count("bool(detection_auto) or is_invoice_of_another_recognised_profile(tmp_path)") == 1
    assert source.count("is_invoice_of_another_recognised_profile(") == 2      # définition et appel unique
    assert source.count("validate_invoice(") == 1 and source.count("validate_document(") == 1
    run = _prototype_functions()["run_validation"]
    routed = _other_profile_routing()["is_invoice_of_another_recognised_profile"]
    legacy_calls = []
    real_document = _validator.validate_document

    def spy(*args, **kwargs):
        legacy_calls.append(kwargs.get("service_context"))
        return real_document(*args, **kwargs)

    monkeypatch.setattr(_validator, "validate_document", spy)
    counts = {key: 0 for key in _dispatcher.IMPLEMENTATION_BINDINGS}
    bindings = {}
    for key, function in _dispatcher.IMPLEMENTATION_BINDINGS.items():
        def make(fn, k):
            def rule_spy(model):
                counts[k] += 1
                return fn(model)
            return rule_spy
        bindings[key] = make(function, key)
    monkeypatch.setattr(_dispatcher, "IMPLEMENTATION_BINDINGS", bindings)

    def route(path, option=False):
        """Ce que fait le script : option de l'écran OU profil reconnu autre qu'AIFE."""
        return run(str(path), tempfile.mkdtemp(), auto_detection=bool(option) or routed(str(path)))

    # Facture Peppol, option décochée : rapport du moteur multiprofil, jamais le service historique.
    # R16-b lot 1 — attendus actualisés (avant : niveau PARSED, NOT_EVALUATED, ruleset_used vide, aucune
    # règle appelée) : le moteur exécute la composition du profil — les règles de la facture EN 16931 puis
    # les règles Peppol ; toujours aucune règle AIFE, jamais le service historique.
    for path in (_PEP_VALID, _PEP_REAL / "valid" / "base-example.xml"):
        report = route(path)
        assert _neutral(report) == _neutral(validate_document(str(path), output_dir=tempfile.mkdtemp()).report)
        assert report["profile_id"] == _PEP_PROFILE and report["profil"] == _PEP_PROFILE
        assert report["xsd_used"] == "UBL-Invoice-2.1.xsd" and report["validation_level"] == "SEMANTIC_RULES"
        assert report["compliance_status"] == "COMPLIANT"
        assert report["ruleset_used"] == ["EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"]
        written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
        assert written["erreurs"] == report["erreurs"] == []
        assert _neutral(route(path, option=True)) == _neutral(report)          # option cochée : même parcours
    called = {k for k, n in counts.items() if n}
    assert legacy_calls == []                                                 # jamais le service AIFE
    assert called and all(k.startswith(("EN16931-INV.", "PEPPOL-INV.")) for k in called)   # aucune règle AIFE, aucune règle d'avoir
    assert len(called) == 38 + 40                                             # R16-b, lot 5 — attendu actualisé (avant : 38 + 31)
    # Facture AIFE et facture EN 16931, option décochée : service historique, à l'identique (aucune règle
    # EN 16931 ni Peppol n'est appelée pendant cette seconde partie).
    before = dict(counts)
    for path in (_INVOICE_VALID, _INVOICE_MULTI, _INV_VALID):
        assert _neutral(route(path)) == _neutral(validate_invoice(str(path), output_dir=tempfile.mkdtemp())), path.name
    assert legacy_calls and all(context is _validator.LEGACY_AIFE_BASE_INVOICE_SERVICE for context in legacy_calls)
    since = {k for k, n in counts.items() if n != before[k]}
    assert since and not any(k.startswith(("EN16931-", "PEPPOL-")) for k in since)


def test_a10_prototype_rendering_of_a_peppol_invoice_names_peppol_and_never_en16931():
    """R16-b lot 1 — attendus actualisés. Avant (aucune règle exécutée) : bandeau
    « NON ÉVALUÉ », « Contrôle non conclu… », « 1 message(s) — contrôle non
    conclu », vignette « Nb messages », étape « Règles métier (non exécutées) »,
    pas de bloc de portée, une carte de plafond. Désormais les règles
    s'exécutent : bandeau « AUCUNE ANOMALIE » (contrôle partiel), étape et
    portée nommant « Peppol BIS Billing 3.0 », aucune carte. Le profil reste
    nommé « Facture Peppol BIS » ; rien ne nomme EN 16931 à sa place. Le
    prototype lui-même n'est pas modifié : il affiche ce que le rapport publie."""
    report = validate_document(str(_PEP_VALID), output_dir=tempfile.mkdtemp()).report
    assert report["profil"] == _PEP_PROFILE and report["code_statut"] == 250 and report["erreurs"] == []
    page = _visible(_render(report, auto_invoice=True))
    scope = report["portee_validation"]
    # Bandeau : aucune anomalie dans le périmètre contrôlé — contrôle partiel, jamais « acceptée ».
    assert '<div class="status-value">AUCUNE ANOMALIE</div>' in page
    assert "✓\xa0Aucune anomalie — contrôle partiel" in page
    assert ("Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
            "la conformité complète à Peppol BIS Billing 3.0 n'est pas établie") in page
    assert "0 erreur détectée" in page and "contrôle non conclu" not in page and "NON ÉVALUÉ" not in page
    assert "Facture non conforme" not in page and "Facture acceptée" not in page
    assert '<div class="status-value">ACCEPTÉE</div>' not in page and "✓\xa0Conforme" not in page
    # Vignettes : libellés d'une facture, profil nommé « Facture Peppol BIS », identifiant consultable.
    assert '<div class="kpi-label">Facture ID</div>' in page and '<div class="kpi-label">Nb erreurs</div>' in page
    line = "Profil appliqué : Facture Peppol BIS — identifiant technique : PEPPOL_BIS_UBL_INVOICE"
    assert f'<div class="kpi-val" title="{line}">Facture Peppol BIS</div>' in page and f">{line}</div>" in page
    assert ">FA-2026-0042</div>" in page and ">UBL 2.1</div>" in page
    # Parcours et portée : les règles annoncées sont celles du rapport, sous le nom du référentiel Peppol.
    # R16-b, lot 3 — attendu actualisé (avant : étape « (55) », ici et dans les trois autres tests de ce bloc).
    # R16-b, lot 4 — attendu actualisé (avant : étape « (64) », ici et dans les trois autres tests de ce bloc).
    # R16-b, lot 5 — attendu actualisé (avant : étape « (69) », ici et dans les deux autres tests de ce bloc).
    assert page.count("Règles métier Peppol BIS Billing 3.0 (78) &nbsp;&rarr;&nbsp;") == 1
    assert "Règles métier (non exécutées)" not in page and "Règles métier (19)" not in page
    assert "Règles métier EN 16931" not in page and "selon les contrôles AIFE v3.1 appliqués." not in page
    assert "Portée du contrôle — couverture partielle" in page and _html.escape(scope["mention"]) in page
    assert scope["mention"].endswith("La conformité complète à Peppol BIS Billing 3.0 n'a pas été établie.")
    # R16-b, lot 2 — attendus actualisés (avant : étape « (48) », 48 règles appelées, 42 évaluées).
    # R16-b, lot 3 — attendu actualisé (avant : 55 règles appelées, 44 évaluées).
    # R16-b, lot 4 — attendu actualisé (avant : 64 règles appelées, 52 évaluées).
    # R16-b, lot 5 — attendu actualisé (avant : 69 règles appelées, 53 évaluées).
    assert "Règles appelées : <b>78</b>" in page and "évaluées : <b>60</b>" in page
    assert "en violation : <b>0</b>" in page
    # Rien ne nomme une autre norme à la place du profil : ni « Facture EN 16931 », ni « conformité à
    # EN 16931 », ni avoir. Hors l'en-tête et le pied de page (mentions statiques), la seule occurrence est
    # l'identifiant officiel d'une règle Peppol non évaluée, dans la liste de la portée.
    assert "Facture EN 16931" not in page and "Avoir" not in page and "l'avoir" not in page
    assert "EN 16931" not in page
    # R16-b, lot 2 — attendu actualisé (avant : la seule règle Peppol non évaluée était R005) : sans remise ni
    # charge ni quantité de base de prix, R040 à R043 et R130 sont, elles aussi, sans contexte.
    # R16-b, lot 3 — attendu actualisé (avant : la liste s'arrêtait à « EN16931-R130 ») : sans élément vide, R008 est sans
    # contexte, et figure à ce titre dans la liste de la portée.
    # R16-b, lot 4 — attendu actualisé (avant : la liste s'arrêtait à « EN16931-R008 ») : sans code de motif, sans code de
    # description de période et sans pièce jointe, CL002, CL003, CL006 et CL001 sont sans contexte, et figurent à ce
    # titre dans la liste de la portée.
    assert _re.findall(r"EN ?16931[^<\n]*", page) == [
        "EN16931 (CEN, 2017)", "EN16931-R005", "EN16931-R040", "EN16931-R041", "EN16931-R042", "EN16931-R043",
        "EN16931-R130", "EN16931-R008", "EN16931-CL002", "EN16931-CL003", "EN16931-CL006", "EN16931-CL001",
        "EN16931 (CEN, 2017)"]
    assert "<li><b>PEPPOL-EN16931-R005</b> : l&#x27;élément concerné par la règle est absent du document</li>" in page
    assert '<div class="desc-block">' not in page                             # aucune carte de message
    body = _re.sub(r"<[^>]*>", "", page.split('<div class="app-header">')[1])
    for artefact in ("Traceback", "None"):
        assert artefact not in body, artefact
    # Le libellé du profil vient de la table de présentation du prototype.
    source = _PROTOTYPE.read_text(encoding="utf-8")
    assert '"PEPPOL_BIS_UBL_INVOICE": "Facture Peppol BIS",' in source


# R16-b lot 1 — attendus actualisés pour deux lignes. « 2.0 » — avant : profil « Facture Peppol BIS » (arrêt au
# plafond PARSED) ; désormais : « Non pris en charge », comme pour la facture EN 16931 déclarée en version 2.0
# (les règles du profil sont refusées par la version déclarée). Suffixe d'extension — avant : « NON ÉVALUÉ »,
# « Contrôle non conclu… » ; désormais les règles s'exécutent : « AUCUNE ANOMALIE » (contrôle partiel), et la
# portée dit que les règles de l'extension ne sont pas contrôlées. Les deux autres lignes sont inchangées.
@pytest.mark.parametrize("name, banner, center, profile", [
    ("pep_structure_une_erreur.xml", "REJETÉE", "Facture non conforme — corrections requises", "Facture Peppol BIS"),
    ("pep_version_ubl_2_0.xml", "NON ÉVALUÉ", "Contrôle non conclu — la conformité de la facture n'a pas été évaluée",
     "Non pris en charge"),
    ("pep_version_ubl_2_2.xml", "NON ÉVALUÉ", "Contrôle non conclu — la conformité de la facture n'a pas été évaluée",
     "Non pris en charge"),
    ("pep_marqueur_suffixe_extension.xml", "AUCUNE ANOMALIE",
     "Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : la conformité complète à Peppol BIS "
     "Billing 3.0 n'est pas établie", "Facture Peppol BIS"),
])
def test_a10_prototype_peppol_screens_for_structure_version_and_extension(name, banner, center, profile):
    report = validate_document(str(_PEP / name), output_dir=tempfile.mkdtemp()).report
    page = _visible(_render(report, auto_invoice=True))
    assert f'<div class="status-value">{banner}</div>' in page and center in page
    assert f">{profile}</div>" in page and ">INCONNU</div>" not in page and ">UNSUPPORTED</div>" not in page
    assert "Facture Peppol BIS" in page and "Facture EN 16931" not in page and "Avoir" not in page
    assert "Règles métier (19)" not in page and "Règles métier EN 16931" not in page
    for entry in report["erreurs"]:
        assert "AIFE" not in entry["message"]
    if banner == "AUCUNE ANOMALIE":
        # Règles exécutées ; l'extension déclarée est signalée dans la portée, telle que le rapport la publie.
        assert page.count("Règles métier Peppol BIS Billing 3.0 (78) &nbsp;&rarr;&nbsp;") == 1   # lot 5 — avant : (69)
        assert "Règles métier (non exécutées)" not in page and report["erreurs"] == []
        mention = report["portee_validation"]["mention"]
        assert mention.endswith("Le document déclare une extension de la spécification Peppol "
                                "(« #conformant#urn:exemple:extension:1.0 ») : ses règles ne sont pas contrôlées.")
        assert "Portée du contrôle — couverture partielle" in page and _html.escape(mention) in page
        assert '<div class="kpi-label">Nb erreurs</div>' in page
        assert "✓\xa0Aucune anomalie — contrôle partiel" in page
        return
    assert page.count("Règles métier (non exécutées) &nbsp;&rarr;&nbsp;") == 1
    if banner == "REJETÉE":
        # Carte de structure : le message du moteur est affiché phrase par phrase.
        assert "Structure du document</div>" in page and '<div class="kpi-label">Nb erreurs</div>' in page
        assert "Une balise obligatoire est absente ou mal positionnée." in page
        assert "Balise attendue : cbc:PayableAmount." in page and "AIFE BASE" not in page
    else:
        assert '<div class="kpi-label">Nb messages</div>' in page and "✕\xa0Non évalué" in page
        (entry,) = report["erreurs"]
        assert f'<div class="desc-block">{_html.escape(entry["message"], quote=False)}</div>' in page


def test_a10_prototype_option_label_help_and_single_checkbox_are_unchanged_by_the_peppol_route():
    source = _PROTOTYPE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr in ("checkbox", "toggle", "selectbox", "radio")]
    # R17 — attendu actualisé (avant : `["checkbox"]`, « aucune nouvelle commande à l'écran ») : la route
    # Peppol n'a toujours ajouté aucune commande ; la seconde case est la confirmation CII de R17, affichée
    # seulement pour un fichier CII (voir les tests « R17 » en fin de fichier). Ni liste ni bouton radio.
    assert [call.func.attr for call in calls] == ["checkbox", "checkbox"]
    # Présentation d'un rapport AIFE : identique, que l'état « détection automatique » soit absent ou faux.
    report = validate_invoice(str(_INVOICE_VALID), output_dir=tempfile.mkdtemp())
    assert _render(report) == _render(report, auto_invoice=False)
    assert "Facture Peppol BIS" not in _render(report) and "Peppol" not in _visible(_render(report))


# ============================================================
# R16-b, lot 1 — facture Peppol BIS : cartes des règles et portée
# ============================================================
# Le prototype n'est pas modifié : il affiche ce que le rapport publie (nom du
# champ en titre de carte, message, recommandation, référentiel de la portée).

def _peppol_rows_with_violations():
    from tests.test_peppol_invoice_rules import FIXTURE_VIOLATIONS
    return sorted(name for name, rules in FIXTURE_VIOLATIONS.items() if rules)


def test_a10_prototype_peppol_violation_fixture_list_covers_the_delivered_rules():
    from tests.test_peppol_invoice_rules import FIXTURE_VIOLATIONS, LOT_RULE_IDS
    rows = _peppol_rows_with_violations()
    # R16-b, lot 2 — attendus actualisés (avant : 25 fixtures en violation, 10 règles ; étape « (48) » dans
    # les tests de ce bloc) : 25 fixtures du lot 2 portent une violation, sept règles s'ajoutent.
    # R16-b, lot 3 — attendu actualisé (avant : 25 + 25 fixtures en violation, 17 règles) : 32 fixtures du lot 3 portent une
    # violation, et trois fixtures des lots 1 et 2, jusque-là sans violation, en portent une (élément vide,
    # montants à trois décimales) ; neuf règles s'ajoutent.
    # R16-b, lot 4 — attendu actualisé (avant : 25 + 25 + 3 + 32 fixtures en violation, 26 règles) : 28 fixtures du lot 4
    # portent une violation ; cinq règles s'ajoutent.
    # R16-b, lot 5 — attendu actualisé (avant : 25 + 25 + 3 + 32 + 28 fixtures en violation, 31 règles) : 62 fixtures du lot 5
    # portent une violation, et trois fixtures des lots 3 et 4, jusque-là sans violation, en portent une (pays écrit
    # « de », code de type suivi d'une espace insécable) ; neuf règles s'ajoutent.
    assert len(rows) == 25 + 25 + 3 + 32 + 28 + 3 + 62 and len(LOT_RULE_IDS) == 40
    # PEPPOL-EN16931-R004 n'émet jamais de violation : elle n'a pas de carte (elle figure dans la portée).
    # R16-b, lot 3 — attendu actualisé (avant : le filtre ne retenait que les identifiants « PEPPOL-… ») : quatre règles
    # livrées au lot 3 portent l'identifiant « UBL-… » du noyau CEN que Peppol applique.
    assert {rule for name in rows for rule in FIXTURE_VIOLATIONS[name] if rule in LOT_RULE_IDS} == (
        set(LOT_RULE_IDS) - {"PEPPOL-EN16931-R004"})


@pytest.mark.parametrize("name", _peppol_rows_with_violations())
def test_a10_prototype_peppol_violation_cards_are_readable_for_every_delivered_rule(name):
    report = validate_document(str(_PEP / name), output_dir=tempfile.mkdtemp()).report
    assert report["nb_erreurs"] >= 1 and report["profil"] == _PEP_PROFILE
    page = _visible(_render(report, auto_invoice=True))
    assert "Facture non conforme — corrections requises" in page and '<div class="status-value">REJETÉE</div>' in page
    assert "Avoir" not in page and "/cn:CreditNote" not in page and "Règle métier non respectée" not in page
    assert "Facture EN 16931" not in page and "Règles métier EN 16931" not in page
    titles = _re.findall(r'<div class="err-title">(?:<span[^>]*>[^<]*</span>)?([^<]*)</div>', page)
    assert len(titles) == report["nb_erreurs"]
    for entry, title in zip(report["erreurs"], titles):
        assert entry["niveau"] == "REGLE METIER"
        assert title == entry["nom_champ"] and title[0].isupper(), (name, title)
        assert _IDENTIFIER_IN_TITLE.search(title) is None and "PEPPOL" not in title, (name, title)
        assert f"<b>Référence technique :</b> REJ_SEMAN — {entry['regle']}</span>" in page
        assert f'<div class="desc-block">{_html.escape(entry["message"], quote=False)}</div>' in page
        assert f'<div class="action-block">{_html.escape(entry["recommandation"], quote=False)}</div>' in page
    assert "<b>Emplacement XML :</b> /ubl:Invoice" in page
    scope = report["portee_validation"]
    assert page.count("Règles métier Peppol BIS Billing 3.0 (78) &nbsp;&rarr;&nbsp;") == 1   # lot 5 — avant : (69)
    assert "Portée du contrôle — couverture partielle" in page and _html.escape(scope["mention"]) in page
    assert "au regard de Peppol BIS Billing 3.0" in scope["mention"]
    assert f'en violation : <b>{scope["regles_en_violation"]}</b>' in page


def test_a10_prototype_peppol_scope_lists_a_rule_that_could_not_be_evaluated():
    report = validate_document(str(_PEP / "pep_r16_r005_commentaire_dans_code.xml"), output_dir=tempfile.mkdtemp()).report
    assert report["code_statut"] == 250 and report["erreurs"] == []
    page = _visible(_render(report, auto_invoice=True))
    assert '<div class="status-value">AUCUNE ANOMALIE</div>' in page
    assert ("<li><b>PEPPOL-EN16931-R005</b> : le texte de la donnée est coupé en plusieurs morceaux par un "
            "commentaire placé à l&#x27;intérieur : la règle officielle ne peut pas être évaluée</li>") in page
    # R16-b, lot 2 — attendu actualisé (avant : 42 évaluées, 6 non évaluées).
    # R16-b, lot 3 — attendu actualisé (avant : 44 évaluées, 11 non évaluées).
    # R16-b, lot 4 — attendu actualisé (avant : 52 évaluées, 12 non évaluées).
    # R16-b, lot 5 — attendu actualisé (avant : 53 évaluées, 16 non évaluées).
    assert "évaluées : <b>60</b>" in page and "non évaluées : <b>18</b>" in page


# ============================================================
# R17 — facture CII : confirmation explicite, pour un fichier CII seulement
# ============================================================
# Le moteur ne reconnaît jamais seul une facture CII D16B (la version du format
# ne peut pas être lue dans le fichier). Pour un fichier CII — et lui seul —
# l'écran propose une confirmation, décochée par défaut. Non confirmée : le
# document suit le parcours d'avant, à l'identique. Confirmée : le document est
# confié au moteur multiprofil avec la demande « facture CII D16B ». Routage et
# présentation seulement : le prototype ne contrôle rien lui-même.

_CII = _ROOT / "tests" / "fixtures" / "invoice_cii_d16b"
_CII_VALID = _CII / "synthetique" / "cii_valide_reference.xml"
# Avenant A4 du 20/11/2026 (clause C12) — phrases du rapport, textes exacts de l'avenant, écrits à la main.
_CII_VERSION_SENTENCE = (
    "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document.")
_CII_COMPATIBILITY_SENTENCE = (
    "Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format CII D16B ; il a "
    "été contrôlé selon ce format.")
_CII_PROFILE = "CII_D16B_INVOICE"
_CII_NAMES = ("CII_D16B_PROFILE_ID", "CII_CONFIRMATION_LABEL", "CII_CONFIRMATION_HELP", "is_cii_document",
              "is_cii_upload", "is_ubl_credit_note", "run_validation")


def _cii_functions(**overrides):
    """Fonctions et constantes du prototype pour la facture CII, extraites telles
    quelles, liées aux mêmes objets du moteur que le prototype."""
    import os as _os
    from profiles.models import SyntaxType
    from profiles.resolution_context import ValidationTargetContext

    tree = ast.parse(_PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in _CII_NAMES)
             or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in _CII_NAMES)]
    assert len(nodes) == len(_CII_NAMES)
    namespace = {"Path": Path, "DocumentType": DocumentType, "SyntaxType": SyntaxType, "os": _os,
                 "tempfile": tempfile, "detect_document": detect_document, "validate_document": validate_document,
                 "validate_invoice": validate_invoice, "ValidationTargetContext": ValidationTargetContext}
    namespace.update(overrides)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(_PROTOTYPE), "exec"), namespace)
    return namespace


def test_a10_prototype_cii_confirmation_texts_are_plain_french():
    namespace = _cii_functions()
    assert namespace["CII_D16B_PROFILE_ID"] == "CII_D16B_INVOICE"
    assert namespace["CII_CONFIRMATION_LABEL"] == "Contrôler ce document comme une facture CII D16B (EN 16931)"
    # Avenant A4 du 20/11/2026 — attendu actualisé (avant : « Ce fichier est une facture au format CII. La
    # version de ce format (D16B ou D22B) ne peut pas être lue dans le fichier : c'est à vous de l'indiquer.
    # Option décochée : le document n'est pas contrôlé. Option cochée : la structure du document est contrôlée
    # selon le format CII D16B, puis une partie de ses règles métier (contrôle partiel). »). La case n'est plus
    # nécessaire lorsque le moteur choisit le profil de validation par compatibilité structurelle ; elle reste
    # une demande explicite (détail des écarts de structure) ; la version du document n'est jamais établie.
    assert namespace["CII_CONFIRMATION_HELP"] == (
        "Ce fichier est une facture au format CII. La version de ce format utilisée par l'émetteur "
        "ne peut pas être établie à partir du fichier. "
        "Option décochée : si le document indique la norme EN 16931 et que sa structure est compatible "
        "avec le format CII D16B, il est contrôlé selon ce format ; sinon il n'est pas contrôlé. "
        "Option cochée : vous demandez son contrôle selon le format CII D16B, ce qui détaille les "
        "écarts de structure éventuels. Dans les deux cas, le contrôle des règles métier est partiel.")
    for text in (namespace["CII_CONFIRMATION_LABEL"], namespace["CII_CONFIRMATION_HELP"]):
        for jargon in ("CII_D16B", "profile", "XSD", "namespace", "PARSED", "ruleset", "cible"):
            assert jargon not in text, jargon
    # L'option générale et son aide sont inchangées (elles ne parlent pas de CII).
    source = _PROTOTYPE.read_text(encoding="utf-8")
    assert 'AUTO_DETECTION_LABEL = "Identifier automatiquement le profil de la facture"' in source
    assert "CII" not in source.split("AUTO_DETECTION_HELP = (")[1].split(")")[0]


def test_a10_prototype_confirmation_is_offered_for_cii_files_only():
    namespace = _cii_functions()
    is_cii, is_cii_upload = namespace["is_cii_document"], namespace["is_cii_upload"]
    cii_files = sorted((_CII / "officiel_cen").glob("*.xml")) + sorted((_CII / "mutations_referentiel").glob("*.xml")) + [
        _CII_VALID, _CII / "synthetique" / "cii_marqueur_absent.xml", _CII / "synthetique" / "cii_structure_ordre_incorrect.xml",
        _CII / "synthetique" / "cii_bordure_d22b_valide_aussi_d16b.xml", _ROOT / "tests" / "fixtures" / "valid_cii.xml"]
    assert len(cii_files) == 16 + 7 + 5
    for path in cii_files:
        assert is_cii(str(path)) is True and is_cii_upload(path.read_bytes()) is True, path.name
    others = [_INVOICE_VALID, _INVOICE_MULTI, _INV_VALID, _PEP_VALID, _CN / "cn_en16931_valide.xml",
              _ROOT / "tests" / "fixtures" / "unknown_format.xml",
              _CII / "synthetique" / "cii_racine_autre_espace_de_noms.xml",          # pas un document CII
              _CII / "synthetique" / "cii_entree_xml_illisible.xml",                 # illisible
              _CII / "synthetique" / "cii_entree_doctype_entite_externe.xml",        # refusé à l'entrée
              _ROOT / "data" / "invalid" / "ubl_invalid_00_empty.xml"]
    for path in others:
        assert is_cii(str(path)) is False and is_cii_upload(path.read_bytes()) is False, path.name
    for folder in ("valid", "invalid", "external"):
        for name in sorted(os.listdir(_ROOT / "data" / "a10_tests" / folder)):
            assert is_cii(str(_ROOT / "data" / "a10_tests" / folder / name)) is False, name
    assert is_cii(str(_ROOT / "fichier_inexistant.xml")) is False and is_cii_upload(b"") is False
    # Incident de la détection : False, jamais d'exception ; le fichier temporaire est toujours supprimé.
    def failing(*_args, **_kwargs):
        raise RuntimeError("incident de détection")
    broken = _cii_functions(detect_document=failing)
    assert broken["is_cii_document"](str(_CII_VALID)) is False and broken["is_cii_upload"](_CII_VALID.read_bytes()) is False
    created = []
    real_named = tempfile.NamedTemporaryFile

    class _Recorder:
        @staticmethod
        def NamedTemporaryFile(*args, **kwargs):
            handle = real_named(*args, **kwargs)
            created.append(handle.name)
            return handle
    assert _cii_functions(tempfile=_Recorder)["is_cii_upload"](_CII_VALID.read_bytes()) is True
    assert len(created) == 1 and created[0].endswith(".xml") and not os.path.exists(created[0])


def test_a10_prototype_cii_file_without_confirmation_keeps_its_previous_route(monkeypatch):
    contexts = []
    real_document = _validator.validate_document

    def spy(*args, **kwargs):
        contexts.append(kwargs.get("service_context"))
        return real_document(*args, **kwargs)

    # L'espion voit les deux points d'appel : le service historique (dans le moteur) et l'appel direct du
    # moteur multiprofil par la fonction de routage.
    monkeypatch.setattr(_validator, "validate_document", spy)
    run = _cii_functions(validate_document=spy)["run_validation"]
    for path in (_CII_VALID, _ROOT / "tests" / "fixtures" / "valid_cii.xml", _CII / "officiel_cen" / "CII_example5.xml"):
        # Option générale décochée : parcours historique, à l'identique.
        default = run(str(path), tempfile.mkdtemp())
        assert _neutral(default) == _neutral(validate_invoice(str(path), output_dir=tempfile.mkdtemp())), path.name
        assert [e["code"] for e in default["erreurs"]] == ["IRR_TYPE"] and default["format_detecte"] == "CII D22B"
        assert default["erreurs"][0]["message"] == (
            "Format 'CII D22B' détecté. Seul UBL 2.1 est supporté en Phase 1. CII D22B et Factur-X seront "
            "ajoutés en Phase 2.")
        # Document confié au moteur sans demande de profil (option générale cochée ; depuis l'avenant A4, c'est
        # aussi le parcours d'office d'un fichier CII à l'écran).
        # Avenant A4 du 20/11/2026 — attendus actualisés (avant : « Option générale cochée : le moteur ne
        # reconnaît pas le profil, rien n'est contrôlé », `auto["profile_id"] is None and auto["xsd_used"] is None
        # and auto["format_detecte"] == "CII D22B"` pour les trois fichiers) : le moteur choisit le profil de
        # validation, par compatibilité structurelle, pour les deux documents qui indiquent la spécification
        # EN 16931 et dont la structure est compatible avec le format CII D16B ; le troisième (structure non
        # compatible) n'est toujours pas contrôlé, et son message le dit.
        auto = run(str(path), tempfile.mkdtemp(), auto_detection=True)
        assert _neutral(auto) == _neutral(validate_document(str(path), output_dir=tempfile.mkdtemp()).report)
        if path.name == "valid_cii.xml":
            assert auto["profile_id"] is None and auto["xsd_used"] is None and auto["format_detecte"] == "CII D22B"
            assert [e["code"] for e in auto["erreurs"]] == ["UNKNOWN_PROFILE"]
            assert "sa structure n'est pas celle du format CII D16B" in auto["erreurs"][0]["message"]
            assert _CII_VERSION_SENTENCE in auto["erreurs"][0]["message"]
        else:
            assert auto["profile_id"] == "CII_D16B_INVOICE" and auto["format_detecte"] == "CII D16B"
            assert auto["xsd_used"] == "CrossIndustryInvoice_100pD16B.xsd" and auto["xsd_status"] == "PASSED"
            assert auto["portee_validation"]["mention"].startswith(_CII_COMPATIBILITY_SENTENCE)
            assert auto["portee_validation"]["mention"].endswith(_CII_VERSION_SENTENCE)
        explicit_false = run(str(path), tempfile.mkdtemp(), cii_d16b=False)             # même parcours
        assert _neutral(explicit_false) == _neutral(default)
    # Sans confirmation, aucune demande de profil n'est transmise au moteur, hors le service historique.
    # Par fichier : trois appels du service historique (routage par défaut, appel direct de comparaison,
    # routage avec la confirmation explicitement à faux) et un appel du moteur sans demande (option générale).
    assert len(contexts) == 3 * 4
    assert all(context is None or context is _validator.LEGACY_AIFE_BASE_INVOICE_SERVICE for context in contexts)
    assert sum(1 for context in contexts if context is None) == 3


def test_a10_prototype_confirmed_cii_file_goes_to_the_engine_with_the_single_closed_request(monkeypatch):
    from profiles.resolution_context import ValidationTargetContext

    contexts = []
    real_document = _validator.validate_document

    def spy(*args, **kwargs):
        contexts.append(kwargs.get("service_context"))
        return real_document(*args, **kwargs)

    run = _cii_functions(validate_document=spy)["run_validation"]
    counts = {key: 0 for key in _dispatcher.IMPLEMENTATION_BINDINGS}
    bindings = {}
    for key, function in _dispatcher.IMPLEMENTATION_BINDINGS.items():
        def make(fn, k):
            def rule_spy(model):
                counts[k] += 1
                return fn(model)
            return rule_spy
        bindings[key] = make(function, key)
    monkeypatch.setattr(_dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    request = ValidationTargetContext(profile_id=_CII_PROFILE)
    # R18, lot 1 — attendus actualisés (avant : les deux documents lus au niveau « PARSED », conformité
    # « NOT_EVALUATED », ruleset_used vide, aucune règle appelée) : un document lu exécute désormais les règles
    # de la facture CII (ruleset EN16931_CORE_CII_INVOICE) — sans violation pour ces deux documents. Les deux
    # refus (structure, spécification) sont inchangés.
    cii_ruleset = "EN16931_CORE_CII_INVOICE"
    expected = {
        _CII_VALID: ("COMPLETED", "SEMANTIC_RULES", "PASSED", "COMPLIANT", "CII D16B", [cii_ruleset]),
        _CII / "synthetique" / "cii_structure_ordre_incorrect.xml": (
            "COMPLETED", "XSD_ONLY", "FAILED", "NON_COMPLIANT", "CII D16B", []),
        _CII / "synthetique" / "cii_marqueur_autre_specification.xml": (
            "UNSUPPORTED_PROFILE", "DETECTION_ONLY", "NOT_RUN", "NOT_EVALUATED", "CII", []),
        _CII / "officiel_cen" / "CII_example5.xml": (
            "COMPLETED", "SEMANTIC_RULES", "PASSED", "COMPLIANT", "CII D16B", [cii_ruleset]),
    }
    for path, (processing, level, structure, compliance, label, rulesets) in expected.items():
        report = run(str(path), tempfile.mkdtemp(), cii_d16b=True)
        direct = validate_document(str(path), output_dir=tempfile.mkdtemp(), service_context=request).report
        assert _neutral(report) == _neutral(direct), path.name
        assert (report["processing_status"], report["validation_level"], report["xsd_status"],
                report["compliance_status"], report["format_detecte"]) == (processing, level, structure, compliance, label)
        assert report["profile_id"] == _CII_PROFILE and report["ruleset_used"] == rulesets
        written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
        assert written["erreurs"] == report["erreurs"]
    assert len(contexts) == len(expected) and all(context == request for context in contexts)   # la seule demande
    # Les seules règles appelées sont celles de la facture CII (aucune règle d'un autre profil) : chacune une
    # fois par appel du moteur, pour chacun des deux documents lus (deux appels par document : écran et direct).
    called = {key: count for key, count in counts.items() if count}
    assert set(called) == set(_dispatcher.IMPLEMENTATION_BINDINGS) & {
        "EN16931-CII.CII-SR-014", "EN16931-CII.CII-DT-097", "EN16931-CII.CII-DT-037",
        "EN16931-CII.BR-02", "EN16931-CII.BR-03", "EN16931-CII.BR-04", "EN16931-CII.BR-05",
        # R18, lot 2 — attendu actualisé (avant : les sept règles du lot 1, « len(called) == 7 ») : les neuf
        # gardes de cardinalité s'exécutent à leur suite.
        "EN16931-CII.CII-SR-477", "EN16931-CII.CII-SR-478", "EN16931-CII.CII-SR-479",
        "EN16931-CII.CII-SR-480", "EN16931-CII.CII-SR-481", "EN16931-CII.CII-SR-482",
        "EN16931-CII.CII-SR-483", "EN16931-CII.CII-SR-484", "EN16931-CII.CII-SR-485",
        # R18, lot 3 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-485, « len(called) == 16 ») : les neuf gardes
        # de cardinalité suivantes s'exécutent à leur suite.
        "EN16931-CII.CII-SR-486", "EN16931-CII.CII-SR-487", "EN16931-CII.CII-SR-488",
        "EN16931-CII.CII-SR-489", "EN16931-CII.CII-SR-490", "EN16931-CII.CII-SR-491",
        "EN16931-CII.CII-SR-492", "EN16931-CII.CII-SR-493", "EN16931-CII.CII-SR-494",
        # R18, lot 4 — attendu actualisé (avant : la liste s'arrêtait à CII-SR-494, « len(called) == 25 ») : les dix règles de
        # totaux s'exécutent à la suite des gardes.
        "EN16931-CII.BR-12", "EN16931-CII.BR-13", "EN16931-CII.BR-14", "EN16931-CII.BR-15",
        "EN16931-CII.BR-CO-10", "EN16931-CII.BR-CO-11", "EN16931-CII.BR-CO-12",
        "EN16931-CII.BR-CO-13", "EN16931-CII.BR-CO-14", "EN16931-CII.BR-CO-15",
        # R18, lot 5 — attendu actualisé (avant : la liste s'arrêtait à BR-CO-15, « len(called) == 35 ») : les dix règles du
        # lot 5 (montant à payer, TVA des ventilations, listes de codes) s'exécutent à la suite.
        "EN16931-CII.BR-CO-16", "EN16931-CII.BR-CO-17", "EN16931-CII.BR-S-09",
        "EN16931-CII.BR-CL-01", "EN16931-CII.BR-CL-03", "EN16931-CII.BR-CL-04", "EN16931-CII.BR-CL-14",
        "EN16931-CII.BR-CL-16", "EN16931-CII.BR-CL-17", "EN16931-CII.BR-CL-18",
        # R18, lot 6 — attendu actualisé (avant : la liste s'arrêtait à BR-CL-18, « len(called) == 45 ») : les dix règles du
        # lot 6 (parties de la facture, données des ventilations de TVA) s'exécutent à la suite.
        "EN16931-CII.BR-06", "EN16931-CII.BR-07", "EN16931-CII.BR-08", "EN16931-CII.BR-09",
        "EN16931-CII.BR-10", "EN16931-CII.BR-11",
        "EN16931-CII.BR-45", "EN16931-CII.BR-46", "EN16931-CII.BR-47", "EN16931-CII.BR-48",
        # R18, lot 7 — attendu actualisé (avant : la liste s'arrêtait à BR-48, « len(called) == 55 ») : les dix règles du
        # lot 7 (lignes de la facture, existence d'une ventilation de TVA, TVA au taux normal) s'exécutent à la suite.
        "EN16931-CII.BR-16", "EN16931-CII.BR-21", "EN16931-CII.BR-22", "EN16931-CII.BR-23",
        "EN16931-CII.BR-24", "EN16931-CII.BR-25", "EN16931-CII.BR-26", "EN16931-CII.BR-CO-18",
        "EN16931-CII.BR-S-01", "EN16931-CII.BR-S-02",
        # R18, lot 8 — attendu actualisé (avant : la liste s'arrêtait à BR-S-02, « len(called) == 65 ») : les neuf règles du lot 8
        # (remises et charges de niveau document, moyens de paiement, base au taux normal) s'exécutent à la suite.
        "EN16931-CII.BR-31", "EN16931-CII.BR-32", "EN16931-CII.BR-33", "EN16931-CII.BR-36",
        "EN16931-CII.BR-37", "EN16931-CII.BR-38", "EN16931-CII.BR-49", "EN16931-CII.BR-50",
        "EN16931-CII.BR-S-08"}
    assert len(called) == 74 and set(called.values()) == {4}
    # La confirmation ne force rien : sur un document qui n'est pas CII, le moteur refuse.
    refused = run(str(_INVOICE_VALID), tempfile.mkdtemp(), cii_d16b=True)
    assert refused["processing_status"] == "UNSUPPORTED_PROFILE" and refused["xsd_used"] is None
    assert refused["ruleset_used"] == [] and {key: count for key, count in counts.items() if count} == called
    assert refused["format_detecte"] == "UBL 2.1" and refused["profil"] == "UNSUPPORTED"


def test_a10_prototype_script_only_requests_cii_for_a_confirmed_cii_file():
    source = _PROTOTYPE.read_text(encoding="utf-8")
    # La confirmation n'est lue que pour un fichier CII, et ne vaut que pour le fichier CII réellement validé.
    assert source.count("if is_cii_upload(uploaded_file.getvalue()):") == 1
    assert source.count("st.session_state.cible_cii = bool(cii_confirme) and is_cii_document(tmp_path)") == 1
    assert source.count("cii_confirme = False") == 1
    assert source.index("cii_confirme = False") < source.index("if is_cii_upload(uploaded_file.getvalue()):")
    # Placée sous l'option générale, avant les boutons.
    option, confirmation = source.index("detection_auto = st.checkbox("), source.index("cii_confirme = st.checkbox(")
    assert option < confirmation < source.index("with col_btn:")
    # L'expression qui décide du parcours des autres factures est inchangée (voir le test de la route Peppol).
    assert source.count("bool(detection_auto) or is_invoice_of_another_recognised_profile(tmp_path)") == 1
    assert source.count("cii_d16b=True") == 2                 # écran -> progression -> moteur, une fois chacun
    assert "st.session_state.cible_cii = False" in source     # remise à zéro par « Réinitialiser »


_CII_PARTIAL_CENTER = ("Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                       "la conformité complète à EN 16931 (CII D16B) n'est pas établie")
# R18, lot 2 — attendu actualisé (avant : « … (CII D16B) (7) … ») : seize règles appelées.
# R18, lot 3 — attendu actualisé (avant : « … (CII D16B) (16) … ») : vingt-cinq règles appelées.
# R18, lot 4 — attendu actualisé (avant : « … (CII D16B) (25) … ») : trente-cinq règles appelées.
# R18, lot 5 — attendu actualisé (avant : « … (CII D16B) (35) … ») : quarante-cinq règles appelées.
# R18, lot 6 — attendu actualisé (avant : « … (CII D16B) (45) … ») : cinquante-cinq règles appelées.
# R18, lot 7 — attendu actualisé (avant : « … (CII D16B) (55) … ») : soixante-cinq règles appelées.
# R18, lot 8 — attendu actualisé (avant : « … (CII D16B) (65) … ») : soixante-quatorze règles appelées.
_CII_RULES_STEP = "Règles métier EN 16931 (CII D16B) (74) &nbsp;&rarr;&nbsp;"


@pytest.mark.parametrize("name, banner, center, profile, line", [
    # R18, lot 1 — attendus actualisés (avant, pour ces deux documents lus : bandeau « NON ÉVALUÉ », « Contrôle
    # non conclu — la conformité de la facture n'a pas été évaluée ») : les règles de la facture CII sont
    # exécutées ; sans violation, le bandeau dit « AUCUNE ANOMALIE » et nomme le contrôle partiel.
    ("synthetique/cii_valide_reference.xml", "AUCUNE ANOMALIE", _CII_PARTIAL_CENTER, "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("officiel_cen/CII_example5.xml", "AUCUNE ANOMALIE", _CII_PARTIAL_CENTER, "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 1 (ajouts) : sept violations ; une règle sans objet ; deux règles sur la même donnée.
    ("synthetique/cii_r18_lot1_multi_erreurs.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 4 — attendu actualisé (avant : bandeau « AUCUNE ANOMALIE », contrôle partiel) : sans ventilation de
    # TVA, le montant total de TVA n'égale pas une somme nulle (BR-CO-14) — la facture est rejetée. Le cas « une
    # règle sans objet, aucune anomalie » est repris par la fixture suivante (BR-CO-14 y est sans objet).
    ("synthetique/cii_r18_dt037_aucun_element_de_taxe.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 5 — attendu actualisé (avant : bandeau « AUCUNE ANOMALIE », contrôle partiel) : la ventilation de cette
    # fixture, au taux 20, porte un montant de TVA nul (BR-CO-17, BR-S-09) — la facture est rejetée. Le cas « des
    # règles sans objet, aucune anomalie » est repris par la fixture suivante (ventilation de catégorie O : BR-CO-17 et
    # BR-S-09 y sont sans objet) ; la facture de référence elle-même a désormais une règle sans objet (BR-CL-17).
    ("synthetique/cii_r18_brco15_ttc_egal_hors_tva.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_r18_brco17_categorie_o_captee.xml", "AUCUNE ANOMALIE", _CII_PARTIAL_CENTER,
     "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 5 (ajouts) : les dix règles du lot en violation ; deux règles non évaluables, aucune anomalie.
    ("synthetique/cii_r18_lot5_multi_erreurs.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_r18_brco17_deux_bases.xml", "AUCUNE ANOMALIE", _CII_PARTIAL_CENTER,
     "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 6 (ajouts) : les dix règles du lot en violation ; une ventilation incomplète mais captée (quatre règles
    # sans objet), aucune anomalie.
    ("synthetique/cii_r18_lot6_multi_erreurs.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_r18_br45_48_categorie_o_captee_incomplete.xml", "AUCUNE ANOMALIE", _CII_PARTIAL_CENTER,
     "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    # R18, lot 4 (ajouts) : sept violations de totaux ; une garde violée, dont le calcul devient non évaluable.
    ("synthetique/cii_r18_lot4_multi_erreurs.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_r18_sr482_total_ttc_trois_fois.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_r18_dt097_dates_partout.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_structure_erreurs_multiples.xml", "REJETÉE",
     "Facture non conforme — corrections requises", "Facture CII D16B",
     "Profil demandé et appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE"),
    ("synthetique/cii_marqueur_autre_specification.xml", "NON ÉVALUÉ",
     "Contrôle non conclu — la conformité de la facture n'a pas été évaluée", "Non appliqué",
     "Profil demandé : Facture CII D16B (identifiant technique : CII_D16B_INVOICE) — ce profil n'a pas été "
     "appliqué : voir le message ci-dessous."),
    ("officiel_cen/CII_business_example_02.xml", "NON ÉVALUÉ",
     "Contrôle non conclu — la conformité de la facture n'a pas été évaluée", "Non appliqué",
     "Profil demandé : Facture CII D16B (identifiant technique : CII_D16B_INVOICE) — ce profil n'a pas été "
     "appliqué : voir le message ci-dessous."),
])
def test_a10_prototype_rendering_of_a_confirmed_cii_invoice(name, banner, center, profile, line):
    from profiles.resolution_context import ValidationTargetContext

    report = validate_document(str(_CII / name), output_dir=tempfile.mkdtemp(),
                               service_context=ValidationTargetContext(profile_id=_CII_PROFILE)).report
    page = _visible(_render_state(dict(report), cible_cii=True))
    assert f'<div class="status-value">{banner}</div>' in page and center in page
    # Le profil est présenté comme demandé — jamais comme détecté ni comme indiqué par le document.
    assert f'<div class="kpi-val" title="{_html.escape(line, quote=True)}">{profile}</div>' in page
    assert f">{_html.escape(line)}</div>" in page
    assert "Profil indiqué par le document" not in page and "Profil appliqué :" not in page
    assert "Règles métier (19)" not in page
    assert "Avoir" not in page and "l'avoir" not in page and "AIFE BASE" not in page and "contrôles AIFE" not in page
    assert ">INCONNU</div>" not in page and ">UNSUPPORTED</div>" not in page
    body = page.split('<div class="app-header">')[1]
    assert "CII D22B" not in body and "D22B" not in _re.sub(r"<[^>]*>", "", body)
    # R18, lot 1 : la carte « Structure contrôlée — règles métier non contrôlées » n'apparaît plus pour un
    # document dont les règles sont exécutées (ni pour aucun autre document confirmé).
    assert "Structure contrôlée" not in page and "règles métier non contrôlées" not in page
    titles = _re.findall(r'<div class="err-title">(?:<span[^>]*>[^<]*</span>)?([^<]*)</div>', page)
    assert len(titles) == report["nb_erreurs"]
    if report["xsd_status"] == "PASSED":
        # R18, lot 1 — attendus actualisés (avant : étape « Règles métier (non exécutées) », une carte
        # « Structure contrôlée — règles métier non contrôlées », « Nb messages », badge « Non évalué ») :
        # l'étape des règles et le bandeau nomment le périmètre contrôlé ; les cartes sont celles des
        # violations, titrées du nom du champ ; la portée partielle est affichée.
        assert '<div class="kpi-val">CII D16B</div>' in page
        assert report["ruleset_used"] == ["EN16931_CORE_CII_INVOICE"]
        assert page.count(_CII_RULES_STEP) == 1 and "Règles métier (non exécutées)" not in page
        assert titles == [_html.escape(entry["nom_champ"], quote=False) for entry in report["erreurs"]]
        assert '<div class="kpi-label">Nb erreurs</div>' in page and "Non évalué" not in page
        assert "Portée du contrôle — couverture partielle" in page
        assert _html.escape(report["portee_validation"]["mention"]) in page
        if report["nb_erreurs"] == 0:
            assert "✓\u00a0Aucune anomalie — contrôle partiel" in page
            assert '<div class="status-value">ACCEPTÉE</div>' not in page and "✓\u00a0Conforme" not in page
        else:
            assert "✕\u00a0Non conforme" in page and "Aucune anomalie" not in page
    elif report["xsd_status"] == "FAILED":
        assert page.count("Règles métier (non exécutées) &nbsp;&rarr;&nbsp;") == 1
        assert '<div class="kpi-val">CII D16B</div>' in page
        assert titles == ["Structure du document"] * report["nb_erreurs"] and report["nb_erreurs"] == 4
        assert '<div class="kpi-label">Nb erreurs</div>' in page
    else:
        assert page.count("Règles métier (non exécutées) &nbsp;&rarr;&nbsp;") == 1
        assert '<div class="kpi-val">CII</div>' in page
        assert titles == ["Profil de facturation non reconnu"]
        assert _html.escape(report["erreurs"][0]["message"], quote=False) in page
    visible_text = _re.sub(r"\s+", " ", _html.unescape(_re.sub(r"<[^>]*>", " ", body)))
    for entry in report["erreurs"]:
        # Le message publié par le moteur est affiché en entier (une carte de structure le met en forme).
        assert _re.sub(r"\s+", " ", entry["message"]) in visible_text, entry["message"]
        assert _re.sub(r"\s+", " ", entry["recommandation"]) in visible_text
        if entry["niveau"] != "SYNTAXIQUE XSD":
            assert f'<div class="desc-block">{_html.escape(entry["message"], quote=False)}</div>' in page
    for artefact in ("Traceback", "None", "MAX_VALIDATION_LEVEL_REACHED —"):
        assert artefact not in _re.sub(r"<[^>]*>", "", body.split("Rapport JSON")[0]), (name, artefact)


def test_a10_prototype_cii_file_without_confirmation_is_rendered_as_before():
    path = _ROOT / "tests" / "fixtures" / "valid_cii.xml"
    report = validate_invoice(str(path), output_dir=tempfile.mkdtemp())
    assert _render(report) == _render_raw_state(report, cible_cii=False)
    page = _visible(_render(report))
    assert "Facture CII D16B" not in page and "Profil demandé" not in page
    # Factures AIFE : rendu identique, que l'état de la confirmation CII soit absent ou faux.
    for other in (_INVOICE_VALID, _INVOICE_MULTI):
        report = validate_invoice(str(other), output_dir=tempfile.mkdtemp())
        assert _render(report) == _render_raw_state(report, cible_cii=False)


def _render_raw_state(report, **state):
    """Même rendu que `_render` (rapport neutralisé), avec un état d'écran donné."""
    from streamlit.testing.v1 import AppTest

    report = dict(report)
    report["date_validation"] = "2026-01-01T00:00:00"
    report["_filepath"] = "reports/json/a10_tests/rapport_neutralise.json"
    app = AppTest.from_file(str(_PROTOTYPE), default_timeout=60)
    app.session_state["uploader_key"] = 0
    app.session_state["rapport"] = report
    for key, value in state.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    return "\n".join(m.value for m in app.markdown)


def test_a10_prototype_incident_on_a_confirmed_cii_invoice_is_contained_and_names_the_invoice():
    page = _render_state(None, cible_cii=True, incident=True)
    assert '<div class="status-value">NON ÉVALUÉ</div>' in page
    assert "Contrôle interrompu — la conformité de la facture n'a pas été évaluée" in page
    assert "l'avoir" not in page and "Règles métier (19)" not in page
    contained = _display_functions()["run_validation_contained"]

    def failing(_path, _folder):
        raise OSError("incident")
    assert contained("x", "y", True, failing) == (None, True)                 # confirmation CII : incident contenu
    source = _PROTOTYPE.read_text(encoding="utf-8")
    assert ("st.session_state.avoir or st.session_state.detection_auto or st.session_state.cible_cii, runner)"
            in source)


# ============================================================
# Avenant A4 du 20/11/2026 — un fichier CII est confié d'office au moteur ;
# la case reste une demande explicite
# ============================================================

def test_a10_prototype_cii_file_is_sent_to_the_engine_without_the_checkbox():
    """La case de confirmation n'est plus nécessaire : l'écran confie d'office tout fichier CII au moteur
    multiprofil, sans demande de profil ; c'est le moteur qui choisit le profil de validation par compatibilité
    structurelle, ou n'en choisit aucun. La case reste une demande explicite (cible), inchangée, pour le seul
    fichier CII réellement validé ; la route par défaut de la fonction de routage (service historique) et la
    présentation d'un avoir ne changent pas."""
    source = _PROTOTYPE.read_text(encoding="utf-8").replace("\r\n", "\n")
    expression = (
        "        st.session_state.detection_auto = (\n"
        "            bool(detection_auto) or is_invoice_of_another_recognised_profile(tmp_path)\n"
        "            or is_cii_document(tmp_path)\n"
        "        ) and not st.session_state.avoir\n")
    assert source.count(expression) == 1
    assert source.count("is_cii_document(tmp_path)") == 2                  # parcours d'office, demande explicite
    assert source.count("st.session_state.cible_cii = bool(cii_confirme) and is_cii_document(tmp_path)") == 1
    assert source.count("ValidationTargetContext(profile_id=CII_D16B_PROFILE_ID) if cii_d16b else None") == 1
    # La demande explicite garde la priorité sur le parcours d'office (détail des écarts de structure).
    assert source.index("if st.session_state.cible_cii:") < source.index("elif st.session_state.detection_auto:")
    assert "    return validate_invoice(tmp_path, output_dir=output_dir)\n" in source
    # Le parcours d'office est celui du moteur sans demande : même rapport que validate_document sans cible.
    run = _cii_functions()["run_validation"]
    for path in (_CII_VALID, _CII / "synthetique" / "cii_bordure_d22b_element_propre_a_d22b.xml"):
        office = run(str(path), tempfile.mkdtemp(), auto_detection=True)
        assert _neutral(office) == _neutral(validate_document(str(path), output_dir=tempfile.mkdtemp()).report)
        requested = run(str(path), tempfile.mkdtemp(), cii_d16b=True)
        assert requested["profile_id"] == "CII_D16B_INVOICE"                # demande explicite : cible
    assert office["profile_id"] is None and office["xsd_used"] is None      # structure non compatible
    assert requested["xsd_status"] == "FAILED" and requested["nb_erreurs"] >= 1   # écarts détaillés sur demande


def test_a10_prototype_cii_invoice_chosen_by_compatibility_is_shown_with_both_sentences():
    report = validate_document(str(_CII_VALID), output_dir=tempfile.mkdtemp()).report
    assert report["profile_id"] == "CII_D16B_INVOICE" and report["code_statut"] == 250
    page = _render(report, auto_invoice=True)
    assert _html.escape(report["portee_validation"]["mention"]) in page
    assert _html.escape(_CII_COMPATIBILITY_SENTENCE) in page and _html.escape(_CII_VERSION_SENTENCE) in page
    # Le profil est « appliqué », jamais « demandé » ni « indiqué par le document ».
    assert "Profil appliqué : Facture CII D16B — identifiant technique : CII_D16B_INVOICE" in page
    assert "Profil demandé" not in page and "Profil indiqué par le document" not in page


def test_a10_prototype_cii_compatibility_not_established_is_a_technical_incident_never_an_unknown_profile(
        monkeypatch):
    real = _validator.resolve_schema

    def unavailable(detection, profiles, inventory, *args, **kwargs):
        if kwargs.get("resolution_context") is not None:
            raise OSError("ressource illisible")
        return real(detection, profiles, inventory, *args, **kwargs)

    monkeypatch.setattr(_validator, "resolve_schema", unavailable)
    report = validate_document(str(_CII_VALID), output_dir=tempfile.mkdtemp()).report
    monkeypatch.undo()
    assert report["processing_status"] == "TECHNICAL_FAILURE" and report["profile_id"] is None
    page = _visible(_render(report, auto_invoice=True))
    assert "Contrôle interrompu</div>" in page
    assert "Profil : non déterminé — un incident technique a interrompu le contrôle avant le choix du profil" in page
    assert "non reconnu" not in page


def test_result_is_not_shown_for_another_selected_file():
    """Validation fonctionnelle du 22/11/2026 : après le choix d'un autre fichier, l'ancien résultat restait
    affiché sous le nom du nouveau fichier. Le résultat est désormais attaché au fichier validé (nom et empreinte du
    contenu) et effacé dès qu'un fichier différent est choisi, jusqu'à la nouvelle validation."""
    import hashlib
    from types import SimpleNamespace

    source = _PROTOTYPE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "uploaded_signature")
    namespace = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(_PROTOTYPE), "exec"), namespace)
    sign = namespace["uploaded_signature"]
    data = _INVOICE_VALID.read_bytes()
    first = SimpleNamespace(name="a.xml", getvalue=lambda: data)
    same = SimpleNamespace(name="a.xml", getvalue=lambda: data)
    other_content = SimpleNamespace(name="a.xml", getvalue=lambda: data + b" ")
    other_name = SimpleNamespace(name="b.xml", getvalue=lambda: data)
    assert sign(first) == sign(same) == ("a.xml", hashlib.sha256(data).hexdigest())
    assert sign(first) != sign(other_content) and sign(first) != sign(other_name)
    assert source.count("st.session_state.rapport_source = uploaded_signature(uploaded_file)") == 1
    assert "uploaded_signature(uploaded_file) != st.session_state.rapport_source" in source
    assert source.index("st.session_state.rapport_source = uploaded_signature(uploaded_file)") < \
        source.index("if st.session_state.rapport is not None:")  # garde évaluée avant l'affichage
