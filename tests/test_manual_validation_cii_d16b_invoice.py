# -*- coding: utf-8 -*-
"""P03, clôture — zone de validation manuelle de la facture CII D16B.

Les fichiers de tests/manual_validation/CII_D16B_INVOICE/ sont des copies
identiques d'une sélection du corpus automatisé tests/fixtures/invoice_cii_d16b/
(fixtures synthétiques, exemples officiels CEN et mutations du référentiel, ces
deux dernières familles sous licence EUPL 1.2, dont la copie est jointe). Ce test
garantit que la zone manuelle ne dérive pas : copies identiques à leur source,
empreintes exactes, résultats attendus du catalogue égaux à ceux du moteur,
bandeau attendu égal à celui que le prototype calcule, chaque règle exécutée
rattachée à un fichier, chaque règle arrêtée par la sélection du profil à son
fichier frontière.

Avenant A4 du 20/11/2026 : un fichier CII est confié d'office au moteur
multiprofil par le prototype, sans case ; le moteur choisit le profil de
validation par compatibilité structurelle, ou n'en choisit aucun. Le catalogue
dit, fichier par fichier, s'il se teste sans case, case de cible explicite
cochée, ou — pour un fichier que l'écran ne reconnaît pas comme CII — case de
détection automatique cochée ; le rapport attendu est celui que produit la
fonction de validation du prototype, extraite telle quelle, dans ce mode.

Aucun contrôle ne dépend des fins de ligne du checkout : une copie est
comparée aux octets de sa source, et l'empreinte est calculée après
normalisation LF.
"""
from __future__ import annotations

import ast
import csv
import hashlib
from pathlib import Path

import pytest

from pipeline.validator import validate_document, validate_invoice
from profiles.detector import detect_document
from profiles.models import DocumentType, ProfileStatus, SyntaxType
from profiles.registry import get_profile
from profiles.resolution_context import ValidationTargetContext
from rules.common import en16931_cii_invoice as cii_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_ID = "CII_D16B_INVOICE"
MANUAL = PROJECT_ROOT / "tests" / "manual_validation" / PROFILE_ID
CORPUS = PROJECT_ROOT / "tests" / "fixtures" / "invoice_cii_d16b"
PROTOTYPE = PROJECT_ROOT / "a10_prototype.py"
FOLDERS = ("01_valides", "02_erreurs_simples", "03_multi_erreurs", "04_xml_xsd", "05_profils_versions",
           "06_cas_limites")
COLUMNS = ["fichier", "profil", "objectif", "provenance", "regles_en_violation_attendues",
           "resultat_affiche_attendu", "statuts_attendus", "messages_visibles_attendus",
           "recommandations_visibles_attendues", "regles_non_evaluees_attendues", "testable_dans_streamlit",
           "sha256_lf", "source_canonique"]
SEPARATOR = " || "
# Dossier du corpus -> préfixe ajouté au nom de la copie (les fixtures synthétiques portent déjà « cii_ »).
SOURCE_PREFIXES = {"synthetique": "", "officiel_cen": "cii_cen_", "mutations_referentiel": "cii_mutation_"}
LICENSED_SOURCES = ("officiel_cen", "mutations_referentiel")
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in cii_rules.IMPLEMENTATIONS)
# Règle exécutée -> fichier de 02_erreurs_simples/ (écrit à la main).
RULE_FILES = {
    "CII-SR-014": "cii_r18_br04_type_absent.xml",
    "CII-DT-097": "cii_r18_dt097_date_avec_tirets.xml",
    "CII-DT-037": "cii_r18_dt037_regime_minuscules.xml",
    "BR-02": "cii_r18_br02_numero_vide.xml",
    "BR-03": "cii_r18_br03_date_autre_format.xml",
    "BR-04": "cii_r18_br04_type_vide.xml",
    "BR-05": "cii_r18_br05_devise_absente.xml",
    "CII-SR-477": "cii_r18_sr477_total_lignes_en_double.xml",
    "CII-SR-478": "cii_r18_sr478_total_charges_en_double.xml",
    "CII-SR-479": "cii_r18_sr479_total_remises_en_double.xml",
    "CII-SR-480": "cii_r18_sr480_total_hors_tva_deux_devises.xml",
    "CII-SR-481": "cii_r18_sr481_arrondi_en_double.xml",
    "CII-SR-482": "cii_r18_sr482_total_ttc_trois_fois.xml",
    "CII-SR-483": "cii_r18_sr483_montant_information_en_double.xml",
    "CII-SR-484": "cii_r18_sr484_montant_paye_en_double.xml",
    "CII-SR-485": "cii_r18_sr485_total_remise_en_double.xml",
    "CII-SR-486": "cii_r18_sr486_montant_en_double.xml",
    "CII-SR-487": "cii_r18_sr487_montant_a_payer_en_double.xml",
    "CII-SR-488": "cii_r18_sr488_montant_en_double.xml",
    "CII-SR-489": "cii_r18_sr489_montant_meme_devise.xml",
    "CII-SR-490": "cii_r18_sr490_montant_en_double.xml",
    "CII-SR-491": "cii_r18_sr491_montant_trois_fois.xml",
    "CII-SR-492": "cii_r18_sr492_montant_en_double.xml",
    "CII-SR-493": "cii_r18_sr493_montant_en_double.xml",
    "CII-SR-494": "cii_r18_sr494_montant_en_double.xml",
    "BR-12": "cii_r18_br12_total_lignes_absent.xml",
    "BR-13": "cii_r18_br13_total_hors_tva_absent.xml",
    "BR-14": "cii_r18_br14_total_ttc_absent.xml",
    "BR-15": "cii_r18_br15_montant_a_payer_absent.xml",
    "BR-CO-10": "cii_r18_brs08_base_suit_les_lignes.xml",
    "BR-CO-11": "cii_r18_brs08_remise_s_total_des_remises_faux.xml",
    "BR-CO-12": "cii_r18_brs08_charge_s_total_des_charges_faux.xml",
    "BR-CO-13": "cii_r18_brco13_ecart_remises_et_charges.xml",
    "BR-CO-14": "cii_r18_brco14_ecart.xml",
    "BR-CO-15": "cii_r18_brco15_ecart.xml",
    "BR-CO-16": "cii_r18_brco16_ecart.xml",
    "BR-CO-17": "cii_r18_brco17_taux_nul_montant_non_nul.xml",
    "BR-S-09": "cii_r18_brs09_arrondi_et_borne.xml",
    "BR-CL-01": "cii_r18_brcl01_type_hors_liste.xml",
    "BR-CL-03": "cii_r18_brcl03_devise_tva_hors_liste.xml",
    "BR-CL-04": "cii_r18_brcl04_devise_hors_liste_sans_total_de_tva.xml",
    "BR-CL-14": "cii_r18_brcl14_pays_hors_liste.xml",
    "BR-CL-16": "cii_r18_brcl16_moyens_hors_liste.xml",
    "BR-CL-17": "cii_r18_br32_code_vide.xml",
    "BR-CL-18": "cii_r18_brcl18_categories_hors_liste.xml",
    "BR-06": "cii_r18_br06_nom_vendeur_absent.xml",
    "BR-07": "cii_r18_br07_nom_acheteur_absent.xml",
    "BR-08": "cii_r18_br08_adresse_vendeur_absente.xml",
    "BR-09": "cii_r18_br09_pays_vendeur_absent.xml",
    "BR-10": "cii_r18_br10_adresse_acheteur_absente.xml",
    "BR-11": "cii_r18_br11_pays_acheteur_absent.xml",
    "BR-45": "cii_r18_br45_base_absente.xml",
    "BR-46": "cii_r18_br46_montant_absent_deux_bases.xml",
    "BR-47": "cii_r18_brs01_ventilation_s_et_ventilation_sans_categorie.xml",
    "BR-48": "cii_r18_br48_taux_absent_categorie_o_espace.xml",
    "BR-16": "cii_r18_brs08_aucune_ligne_base_nulle.xml",
    "BR-21": "cii_r18_br21_identifiant_absent.xml",
    "BR-22": "cii_r18_br22_quantite_absente.xml",
    "BR-23": "cii_r18_br23_unite_absente.xml",
    "BR-24": "cii_r18_br24_montant_net_absent.xml",
    "BR-25": "cii_r18_br25_nom_absent.xml",
    "BR-26": "cii_r18_br26_prix_net_absent.xml",
    "BR-CO-18": "cii_r18_brco18_aucune_ventilation.xml",
    "BR-S-01": "cii_r18_brs01_ligne_s_sans_ventilation_s.xml",
    "BR-S-02": "cii_r18_brs02_aucun_identifiant.xml",
    "BR-31": "cii_r18_br31_montant_absent.xml",
    "BR-32": "cii_r18_br32_categorie_absente.xml",
    "BR-33": "cii_r18_br33_motif_absent.xml",
    "BR-36": "cii_r18_br36_montant_absent.xml",
    "BR-37": "cii_r18_br37_categorie_absente.xml",
    "BR-38": "cii_r18_br38_motif_absent.xml",
    "BR-49": "cii_r18_br49_code_absent.xml",
    "BR-50": "cii_r18_br50_compte_sans_identifiant.xml",
    "BR-S-08": "cii_r18_brs08_ecart.xml",
}
# Fichiers de RULE_FILES qui déclenchent d'autres règles (règles distinctes, dans l'ordre du rapport) : la même
# donnée est lue par plusieurs règles. Les raisons sont dans le LISEZ-MOI de la zone.
DEPENDENT_VIOLATIONS = {
    "cii_r18_br04_type_absent.xml": ["CII-SR-014", "BR-04"],
    "cii_r18_br04_type_vide.xml": ["BR-04", "BR-CL-01"],
    "cii_r18_br12_total_lignes_absent.xml": ["BR-12", "BR-CO-10", "BR-CO-13"],
    "cii_r18_br13_total_hors_tva_absent.xml": ["BR-13", "BR-CO-13", "BR-CO-15"],
    "cii_r18_br14_total_ttc_absent.xml": ["BR-14", "BR-CO-15", "BR-CO-16"],
    "cii_r18_br15_montant_a_payer_absent.xml": ["BR-15", "BR-CO-16"],
    "cii_r18_br08_adresse_vendeur_absente.xml": ["BR-08", "BR-09"],
    "cii_r18_br10_adresse_acheteur_absente.xml": ["BR-10", "BR-11"],
    "cii_r18_br22_quantite_absente.xml": ["BR-22", "BR-23"],
    "cii_r18_br24_montant_net_absent.xml": ["BR-24", "BR-S-08"],
}
# Règle de la liste fermée arrêtée par la sélection du profil -> fichier frontière de la zone manuelle.
INTERCEPTED = {
    "BR-01": "05_profils_versions/cii_marqueur_absent.xml",
    "CII-SR-009": "05_profils_versions/cii_marqueur_parametre_en_double.xml",
    "CII-SR-010": "05_profils_versions/cii_marqueur_identifiant_en_double.xml",
}
# Fichiers de 05_profils_versions/ contrôlés jusqu'aux règles (tous les autres : rien n'est contrôlé).
CONTROLLED_PROFILE_FILES = ("cii_marqueur_commentaire_interne.xml", "cii_marqueur_processus_et_specification.xml",
                            "cii_bordure_d22b_valide_aussi_d16b.xml")
# Avenant A4 du 20/11/2026, clause C12 — phrases exactes de l'avenant, écrites à la main.
VERSION_SENTENCE = "La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document."
COMPATIBILITY_SENTENCE = ("Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format "
                          "CII D16B ; il a été contrôlé selon ce format.")
REFERENTIAL = "EN 16931 (CII D16B)"
CII_BANNER = ("AUCUNE ANOMALIE — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
              f"la conformité complète à {REFERENTIAL} n'est pas établie »")
NOT_EVALUATED_BANNER = "NON ÉVALUÉ — « Contrôle non conclu — la conformité de la facture n'a pas été évaluée »"
REJECTED_BANNER = "REJETÉE — « Facture non conforme — corrections requises »"
MULTIPLE = "plusieurs valeurs sont déclarées : la règle officielle ne peut pas être évaluée sans ambiguïté"
ABSENT = "l'élément concerné par la règle est absent du document"
TARGET = ValidationTargetContext(profile_id=PROFILE_ID)


def _catalogue():
    with (MANUAL / "CATALOGUE.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == COLUMNS
        return list(reader)


CATALOGUE = _catalogue()
BY_NAME = {row["fichier"]: row for row in CATALOGUE}


def _lf_sha256(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _prototype():
    """Objets du prototype extraits tels quels — le script Streamlit n'est pas exécuté (même procédé que
    tests/test_a10_prototype.py) : libellés du résultat, reconnaissance d'un fichier CII, routage d'office d'une
    facture d'un autre profil reconnu, fonction de validation, libellés des deux cases de l'écran."""
    functions = ("result_labels", "is_invoice_of_another_recognised_profile", "is_cii_document",
                 "is_ubl_credit_note", "run_validation")
    names = ("PROFILES_SHARING_THE_AIFE_MARKER", "ACTIVATED_PROFILE_STATUSES", "AUTO_DETECTION_LABEL",
             "CII_D16B_PROFILE_ID", "CII_CONFIRMATION_LABEL")
    tree = ast.parse(PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in functions)
             or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names)]
    assert len(nodes) == 10
    namespace = {"Path": Path, "DocumentType": DocumentType, "ProfileStatus": ProfileStatus,
                 "SyntaxType": SyntaxType, "detect_document": detect_document, "get_profile": get_profile,
                 "validate_document": validate_document, "validate_invoice": validate_invoice,
                 "ValidationTargetContext": ValidationTargetContext}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(PROTOTYPE), "exec"), namespace)
    return namespace


PROTOTYPE_OBJECTS = _prototype()
RESULT_LABELS = PROTOTYPE_OBJECTS["result_labels"]
IS_CII_DOCUMENT = PROTOTYPE_OBJECTS["is_cii_document"]
ROUTED_AS_ANOTHER_PROFILE = PROTOTYPE_OBJECTS["is_invoice_of_another_recognised_profile"]
IS_CREDIT_NOTE = PROTOTYPE_OBJECTS["is_ubl_credit_note"]
RUN_VALIDATION = PROTOTYPE_OBJECTS["run_validation"]
TARGET_LABEL = PROTOTYPE_OBJECTS["CII_CONFIRMATION_LABEL"]
AUTO_LABEL = PROTOTYPE_OBJECTS["AUTO_DETECTION_LABEL"]
TESTABLE_DIRECTLY = "oui"
TESTABLE_WITH_THE_TARGET = f"oui, case « {TARGET_LABEL} » cochée"
TESTABLE_WITH_AUTO_DETECTION = f"oui, case « {AUTO_LABEL} » cochée"


def _report(row, folder):
    """Rapport du prototype dans le mode d'essai de la ligne : sans case, un fichier CII est confié au moteur
    multiprofil sans cible (comme avec la case de détection automatique) ; case de cible cochée, avec la cible
    explicite CII_D16B_INVOICE."""
    path = str(MANUAL / row["fichier"])
    if row["testable_dans_streamlit"] == TESTABLE_WITH_THE_TARGET:
        return RUN_VALIDATION(path, str(folder), cii_d16b=True)
    return RUN_VALIDATION(path, str(folder), auto_detection=True)


def _banner(report):
    """Bandeau du prototype pour une facture confiée au moteur multiprofil."""
    labels = RESULT_LABELS(report, False, True)
    side = "ok" if report["code_statut"] == 250 else "ko"
    return f"{labels[side + '_value']} — « {labels[side + '_center']} »"


def _distinct(row):
    return list(dict.fromkeys(row["regles_en_violation_attendues"].split()))


def _readme():
    return (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")


def test_layout_and_catalogue_describe_exactly_the_files_present():
    assert sorted(p.name for p in MANUAL.iterdir()) == sorted(
        FOLDERS + ("CATALOGUE.csv", "README_TEST_MANUEL.md", "LICENSE.txt", ".gitattributes"))
    on_disk = sorted(f"{folder}/{p.name}" for folder in FOLDERS for p in (MANUAL / folder).iterdir())
    listed = [row["fichier"] for row in CATALOGUE]
    assert sorted(listed) == on_disk and len(listed) == len(set(listed)) == 180
    names = [Path(name).name for name in listed]
    assert len(names) == len(set(names))                          # un fichier n'est copié qu'une fois
    assert all(name.startswith("cii_") and name.endswith(".xml") for name in names)
    sources = [row["source_canonique"] for row in CATALOGUE]
    assert len(sources) == len(set(sources))
    for row in CATALOGUE:
        assert row["profil"] == PROFILE_ID and row["objectif"].endswith(".") and row["provenance"]
        assert SEPARATOR not in row["objectif"]
        assert row["testable_dans_streamlit"] in (
            TESTABLE_DIRECTLY, TESTABLE_WITH_THE_TARGET, TESTABLE_WITH_AUTO_DETECTION)


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_copy_is_identical_to_its_canonical_source(row):
    copy, source = MANUAL / row["fichier"], PROJECT_ROOT / row["source_canonique"]
    assert source.parent.parent == CORPUS and source.parent.name in SOURCE_PREFIXES
    assert copy.name == SOURCE_PREFIXES[source.parent.name] + source.name
    assert copy.read_bytes() == source.read_bytes()               # copie identique à l'octet
    assert _lf_sha256(copy) == row["sha256_lf"]
    if source.parent.name in LICENSED_SOURCES:
        assert "EUPL 1.2" in row["provenance"] and "LICENSE.txt joint" in row["provenance"]


def test_licence_of_the_official_examples_is_joined_and_bytes_are_protected():
    assert any(Path(row["source_canonique"]).parent.name in LICENSED_SOURCES for row in CATALOGUE)
    assert (MANUAL / "LICENSE.txt").read_bytes() == (CORPUS / "LICENSE.txt").read_bytes()
    lines = (MANUAL / ".gitattributes").read_text(encoding="ascii").splitlines()
    rules = [line for line in lines if line and not line.startswith("#")]
    assert rules[:2] == ["*.xml -text", "LICENSE.txt -text -whitespace"]          # licence : fins de ligne CRLF
    # Le contrôle des espaces de fin de ligne n'est désactivé que pour les copies dont une ligne se termine par
    # une espace : la fixture du numéro fait d'espaces (comme dans le corpus) et sept exemples officiels CEN.
    trailing = sorted(row["fichier"] for row in CATALOGUE if any(
        line.rstrip(b"\r") != line.rstrip(b"\r").rstrip(b" \t")
        for line in (MANUAL / row["fichier"]).read_bytes().split(b"\n")))
    assert sorted(rules[2:]) == [f"{name} -text -whitespace" for name in trailing] and len(trailing) == 8
    assert "06_cas_limites/cii_r18_br02_numero_espaces.xml" in trailing
    assert all("/cii_cen_" in name for name in trailing if not name.endswith("cii_r18_br02_numero_espaces.xml"))


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_expected_results_are_those_of_the_engine(row, tmp_path):
    report = _report(row, tmp_path)
    business = [e for e in report["erreurs"] if e["niveau"] == "REGLE METIER"]
    assert " ".join(e["regle"] for e in business) == row["regles_en_violation_attendues"]
    assert SEPARATOR.join(e["message"] for e in report["erreurs"]) == row["messages_visibles_attendus"]
    assert SEPARATOR.join(e.get("recommandation") or "" for e in report["erreurs"]) == (
        row["recommandations_visibles_attendues"])
    assert row["statuts_attendus"] == (
        f"statut={report['statut']} ; code={report['code_statut']} ; conformite={report['compliance_status']} ; "
        f"traitement={report['processing_status']} ; niveau={report['validation_level']} ; "
        f"structure={report['xsd_status']}")
    scope = report.get("portee_validation") or {}
    assert SEPARATOR.join(f"{d['regle']} : {d['explication'] or d['motif']}"
                          for d in scope.get("detail_non_evaluees", [])) == row["regles_non_evaluees_attendues"]
    # Bandeau attendu : celui que le prototype calcule pour ce rapport, facture confiée au moteur multiprofil.
    banner = row["resultat_affiche_attendu"]
    assert banner == _banner(report)
    # … et il est cohérent avec les statuts du rapport.
    if report["code_statut"] == 250:
        assert banner == CII_BANNER and report["profile_id"] == PROFILE_ID
        assert report["portee_validation"] is not None and not report["erreurs"]
    elif report["compliance_status"] == "NOT_EVALUATED":
        assert banner == NOT_EVALUATED_BANNER
    else:
        assert banner == REJECTED_BANNER and report["compliance_status"] == "NON_COMPLIANT"
    # Une règle arrêtée par la sélection du profil n'est nommée dans aucun rapport de la zone.
    whole = SEPARATOR.join(row[column] for column in COLUMNS[4:10])
    for rule in INTERCEPTED:
        assert rule not in whole.split(), rule


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_phrases_of_amendment_a4_are_those_of_the_mode(row, tmp_path):
    """Avenant A4, clause C12 : la phrase « version non établie » accompagne tout document CII contrôlé ou refusé,
    avec ou sans cible — dans la mention de portée, ou, sans profil choisi, dans le message ; la phrase du choix par
    compatibilité structurelle ouvre la mention quand le profil a été choisi sans cible, jamais sous la cible
    explicite. Un fichier que l'écran ne reconnaît pas comme CII ne porte ni l'une ni l'autre."""
    report = _report(row, tmp_path)
    scope = report.get("portee_validation")
    messages = " ".join(e["message"] for e in report["erreurs"])
    mode = row["testable_dans_streamlit"]
    assert COMPATIBILITY_SENTENCE not in messages
    if scope is not None:
        mention = scope["mention"]
        assert mode != TESTABLE_WITH_AUTO_DETECTION
        assert mention.endswith(VERSION_SENTENCE) and mention.count(VERSION_SENTENCE) == 1
        assert mention.startswith(COMPATIBILITY_SENTENCE) is (mode == TESTABLE_DIRECTLY)
        assert VERSION_SENTENCE not in messages
        assert REFERENTIAL in mention and ("n'a pas été établie" in mention or "n'est pas établie" in mention)
    elif mode == TESTABLE_DIRECTLY:
        # Sans cible et sans profil choisi : la phrase figure, une fois, dans le message publié.
        assert report["processing_status"] == "UNKNOWN_PROFILE" and messages.count(VERSION_SENTENCE) == 1
    else:
        # Sous la cible explicite, le rapport porte toujours une mention de portée ; hors CII, aucune phrase.
        assert mode == TESTABLE_WITH_AUTO_DETECTION and VERSION_SENTENCE not in messages


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_the_way_to_test_the_file_in_streamlit_is_the_route_of_the_prototype(row):
    """Sans case, le prototype confie au moteur multiprofil tout fichier qu'il reconnaît comme CII (avenant A4) :
    pour ces fichiers, le catalogue dit « oui » ou demande la case de cible explicite, proposée pour un fichier CII
    seulement. Un fichier que l'écran ne reconnaît pas comme CII suit le service historique sans case : le catalogue
    demande la case de détection automatique."""
    path = str(MANUAL / row["fichier"])
    mode = row["testable_dans_streamlit"]
    assert IS_CREDIT_NOTE(path) is False and ROUTED_AS_ANOTHER_PROFILE(path) is False
    assert IS_CII_DOCUMENT(path) is (mode != TESTABLE_WITH_AUTO_DETECTION)
    # La détection n'identifie jamais de profil CII : le choix vient de la compatibilité ou de la cible.
    if not row["fichier"].endswith(("cii_entree_xml_illisible.xml", "cii_entree_doctype_entite_externe.xml")):
        assert detect_document(Path(path)).resolved_profile_id is None


def test_a_file_the_screen_does_not_recognise_as_cii_follows_the_legacy_service_without_the_option(tmp_path):
    automatic = [row["fichier"] for row in CATALOGUE if row["testable_dans_streamlit"] == TESTABLE_WITH_AUTO_DETECTION]
    assert automatic == ["04_xml_xsd/cii_entree_xml_illisible.xml", "04_xml_xsd/cii_entree_doctype_entite_externe.xml",
                         "05_profils_versions/cii_racine_autre_espace_de_noms.xml"]
    legacy = validate_invoice(str(MANUAL / automatic[2]), output_dir=str(tmp_path))
    assert legacy.get("portee_validation") is None and legacy["profil"] != PROFILE_ID
    # Un fichier CII, lui, est confié d'office au moteur : même rapport sans case que sous la détection automatique.
    valid = "01_valides/cii_valide_reference.xml"
    assert IS_CII_DOCUMENT(str(MANUAL / valid)) and BY_NAME[valid]["resultat_affiche_attendu"] == CII_BANNER


def test_folders_hold_what_their_name_says():
    by_folder = {folder: [row for row in CATALOGUE if row["fichier"].startswith(folder + "/")] for folder in FOLDERS}
    assert [len(by_folder[folder]) for folder in FOLDERS] == [16, 74, 11, 13, 21, 45]
    for row in by_folder["01_valides"]:
        assert row["regles_en_violation_attendues"] == "" and row["messages_visibles_attendus"] == ""
        assert row["resultat_affiche_attendu"] == CII_BANNER and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    # Onze exemples officiels CEN contrôlés sans case, grâce au choix par compatibilité structurelle.
    assert sum(1 for row in by_folder["01_valides"] if "/cii_cen_" in row["fichier"]) == 11
    for row in by_folder["02_erreurs_simples"]:
        assert row["regles_en_violation_attendues"] and "niveau=SEMANTIC_RULES" in row["statuts_attendus"]
        assert row["resultat_affiche_attendu"] == REJECTED_BANNER and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    for row in by_folder["03_multi_erreurs"]:
        assert len(_distinct(row)) >= 3 and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    for row in by_folder["04_xml_xsd"]:
        assert row["regles_en_violation_attendues"] == "" and "structure=PASSED" not in row["statuts_attendus"]
        assert row["messages_visibles_attendus"] and "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
    structure = [row for row in by_folder["04_xml_xsd"] if "structure=FAILED" in row["statuts_attendus"]]
    assert len(structure) == 8 and all(row["testable_dans_streamlit"] == TESTABLE_WITH_THE_TARGET for row in structure)
    not_compatible = [row for row in by_folder["04_xml_xsd"] if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY]
    assert len(not_compatible) == 3 and all(
        "sa structure n'est pas celle du format CII D16B" in row["messages_visibles_attendus"] for row in not_compatible)
    # Profils et versions : rien n'est contrôlé, sauf trois fichiers contrôlés jusqu'aux règles.
    controlled = {Path(row["fichier"]).name: row["resultat_affiche_attendu"] for row in by_folder["05_profils_versions"]
                  if "conformite=NOT_EVALUATED" not in row["statuts_attendus"]}
    assert controlled == {name: CII_BANNER for name in CONTROLLED_PROFILE_FILES}
    for row in by_folder["05_profils_versions"]:
        assert row["regles_en_violation_attendues"] == ""
        if Path(row["fichier"]).name not in controlled:
            assert row["resultat_affiche_attendu"] == NOT_EVALUATED_BANNER
            assert "structure=NOT_RUN" in row["statuts_attendus"]
    # Cas limites : tous atteignent les règles ; des cas admis, des cas refusés, des règles non évaluables ou sans objet.
    limits = by_folder["06_cas_limites"]
    assert all("niveau=SEMANTIC_RULES" in row["statuts_attendus"] and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
               for row in limits)
    assert sum(1 for row in limits if row["resultat_affiche_attendu"] == CII_BANNER) == 28
    assert sum(1 for row in limits if row["regles_en_violation_attendues"]) == 17
    assert sum(1 for row in limits if MULTIPLE in row["regles_non_evaluees_attendues"]) == 4


def test_every_executed_rule_has_its_file_and_every_intercepted_rule_its_frontier():
    assert len(DELIVERED_RULES) == 74 and len(set(DELIVERED_RULES)) == 74
    assert tuple(entry[0] for entry in cii_rules.INTERCEPTED_UPSTREAM) == tuple(INTERCEPTED)
    assert set(RULE_FILES) == set(DELIVERED_RULES) and len(set(RULE_FILES.values())) == 74
    assert not set(DELIVERED_RULES) & set(INTERCEPTED)
    simple = {Path(row["fichier"]).name: row for row in CATALOGUE if row["fichier"].startswith("02_erreurs_simples/")}
    assert set(simple) == set(RULE_FILES.values())
    readme = _readme()
    # Un fichier par règle exécutée : la règle y est signalée, seule sauf dix dépendances connues.
    for rule, name in RULE_FILES.items():
        assert rule in _distinct(simple[name]), rule
        assert [line for line in readme.splitlines() if line.startswith(f"| {rule} | `")] == [
            f"| {rule} | `{name}` |"], rule
    several = {name: _distinct(simple[name]) for name in RULE_FILES.values() if len(_distinct(simple[name])) > 1}
    assert several == DEPENDENT_VIOLATIONS
    for name in DEPENDENT_VIOLATIONS:
        assert f"- `{name}` : " in readme
    # Chaque règle exécutée est signalée seule dans au moins un fichier de la zone, sauf les dix règles des
    # dépendances : le corpus n'a aucun fichier où elles le sont — pour BR-24, le seul fichier où elle l'est n'a pas
    # de textes écrits à la main dans les tests du profil (dit dans le LISEZ-MOI).
    alone = {_distinct(row)[0] for row in CATALOGUE if len(_distinct(row)) == 1}
    never_alone = set(DELIVERED_RULES) - alone
    assert never_alone == {"CII-SR-014", "BR-04", "BR-08", "BR-10", "BR-12", "BR-13", "BR-14", "BR-15", "BR-22",
                           "BR-24"}
    # Règles arrêtées par la sélection du profil : jamais émises, jamais nommées, jamais comptées.
    for rule, name in INTERCEPTED.items():
        row = BY_NAME[name]
        assert row["regles_en_violation_attendues"] == "" and row["regles_non_evaluees_attendues"] == ""
        for column in ("messages_visibles_attendus", "recommandations_visibles_attendues"):
            assert rule not in row[column], (rule, column)
        assert "niveau=DETECTION_ONLY" in row["statuts_attendus"] and "structure=NOT_RUN" in row["statuts_attendus"]
        assert f"| {rule} | `{name}` | Sélection du profil |" in readme
        assert row["testable_dans_streamlit"] in (TESTABLE_DIRECTLY, TESTABLE_WITH_THE_TARGET)


def test_readme_states_the_counts_of_the_zone_and_the_ways_to_test():
    readme = _readme()
    automated = sum(len(list((CORPUS / folder).glob("*.xml"))) for folder in SOURCE_PREFIXES)
    assert f"({automated} fichiers, non déplacés, non renommés)" in readme
    assert f"Les {len(CATALOGUE)} fichiers" in readme
    for folder in FOLDERS:
        count = sum(1 for row in CATALOGUE if row["fichier"].startswith(folder + "/"))
        assert f"| `{folder}/` | {count} |" in readme
    flat = " ".join(readme.split())                               # retours à la ligne du texte neutralisés
    assert "**Aucune case n'est à cocher pour une facture CII**" in flat
    for label in (TESTABLE_WITH_THE_TARGET, TESTABLE_WITH_AUTO_DETECTION):
        count = sum(1 for row in CATALOGUE if row["testable_dans_streamlit"] == label)
        assert f"« {label} »" in flat and f"{count} fichiers" in flat
    direct = sum(1 for row in CATALOGUE if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY)
    assert f"Pour les {direct} autres fichiers" in flat
    # Phrases de l'avenant A4 et mention de contrôle partiel, mot pour mot.
    assert f"« {COMPATIBILITY_SENTENCE} »" in flat and f"« {VERSION_SENTENCE} »" in flat
    assert f"contrôle partiel : la conformité complète à {REFERENTIAL} n'est pas établie" in flat
    # Décompte de la facture de référence, tel que le rapport le publie.
    nominal = BY_NAME["01_valides/cii_valide_reference.xml"]["regles_non_evaluees_attendues"].split(SEPARATOR)
    assert len(nominal) == 7 and "74 règles appelées, 67 évaluées, 7 non évaluées, 0 en violation" in flat
    assert all(entry.endswith(ABSENT) for entry in nominal)
    # Réserves nommées.
    for reserve in ("R-CL", "version non établie", "Factur-X"):
        assert reserve in flat, reserve


def test_the_automated_corpus_is_not_moved(tmp_path):
    counts = {folder: len(list((CORPUS / folder).glob("*.xml"))) for folder in SOURCE_PREFIXES}
    assert counts == {"synthetique": 339, "officiel_cen": 16, "mutations_referentiel": 7}
    assert all((PROJECT_ROOT / row["source_canonique"]).is_file() for row in CATALOGUE)
    # Un fichier de la zone manuelle donne le même rapport que sa source.
    row = CATALOGUE[0]
    assert row["fichier"] == "01_valides/cii_valide_reference.xml"
    manual = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path / "manuel")).report
    source = validate_document(str(PROJECT_ROOT / row["source_canonique"]), output_dir=str(tmp_path / "source")).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in manual.items() if k not in drop} == {k: v for k, v in source.items() if k not in drop}
    # Sous la cible explicite, le même document donne le même résultat, sans la phrase du choix par compatibilité.
    targeted = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path / "cible"),
                                 service_context=TARGET).report
    assert targeted["erreurs"] == manual["erreurs"] == [] and targeted["compliance_status"] == "COMPLIANT"
    assert targeted["portee_validation"]["mention"] == manual["portee_validation"]["mention"].replace(
        COMPATIBILITY_SENTENCE + " ", "")
