# -*- coding: utf-8 -*-
"""P04, clôture — zone de validation manuelle de l'avoir Peppol BIS.

Les fichiers de tests/manual_validation/PEPPOL_BIS_UBL_CREDITNOTE/ sont des
copies identiques d'une sélection du corpus automatisé
tests/fixtures/creditnote_peppol/ (fixtures synthétiques du projet ; rien n'est
copié de la release Peppol). Ce test garantit que la zone manuelle ne dérive
pas : copies identiques à leur source, empreintes exactes, résultats attendus du
catalogue égaux à ceux du moteur, bandeau attendu égal à celui que le prototype
calcule, chaque règle Peppol livrée rattachée à un fichier, chaque règle
interceptée à son fichier frontière.

Un avoir UBL est confié d'office au moteur multiprofil par le prototype : aucune
case n'est à cocher. Les fichiers que l'écran ne reconnaît pas comme un avoir
(document illisible ou refusé, racine d'un autre type ou d'un espace de noms
inconnu) ne suivent ce parcours que case de détection automatique cochée ; le
catalogue le dit fichier par fichier, et ce test le confronte aux fonctions de
routage et de validation du prototype, extraites telles quelles.

Aucun contrôle ne dépend des fins de ligne du checkout : une copie est
comparée aux octets de sa source, et l'empreinte est calculée après
normalisation LF.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import re
from pathlib import Path

import pytest

from pipeline.validator import validate_document, validate_invoice
from profiles.detector import detect_document
from profiles.models import DocumentType, ProfileStatus, SyntaxType
from profiles.registry import get_profile
from profiles.resolution_context import ValidationTargetContext
from rules.common import en16931_creditnote as cn_rules
from rules.profiles import peppol_bis_creditnote as pep_cn_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_ID = "PEPPOL_BIS_UBL_CREDITNOTE"
MANUAL = PROJECT_ROOT / "tests" / "manual_validation" / PROFILE_ID
CORPUS = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_peppol"
PROTOTYPE = PROJECT_ROOT / "a10_prototype.py"
FOLDERS = ("01_valides", "02_erreurs_simples", "03_multi_erreurs", "04_xml_xsd", "05_profils_versions",
           "06_cas_limites")
COLUMNS = ["fichier", "profil", "objectif", "provenance", "regles_en_violation_attendues",
           "resultat_affiche_attendu", "statuts_attendus", "messages_visibles_attendus",
           "recommandations_visibles_attendues", "regles_non_evaluees_attendues", "testable_dans_streamlit",
           "sha256_lf", "source_canonique"]
SEPARATOR = " || "
P = "PEPPOL-EN16931-"
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in pep_cn_rules.IMPLEMENTATIONS)
EN16931_CREDIT_NOTE_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in cn_rules.IMPLEMENTATIONS)
# Seule règle livrée qui n'émet jamais de violation (garde : voir rules/profiles/peppol_bis_creditnote.py) -> les
# fichiers de la zone où elle est publiée non évaluable, et celui où l'identifiant refusé exclut le document du profil.
GUARD_RULE = P + "R004"
GUARD_NOT_EVALUABLE = ("06_cas_limites/cnp_r20_r004_commentaire_au_milieu.xml",
                       "06_cas_limites/cnp_r20_r004_commentaire_puis_deux_points.xml")
GUARD_REFUSED = "05_profils_versions/cnp_marqueur_double_deux_points.xml"
# Règle Peppol livrée -> fichier de 02_erreurs_simples/ (écrit à la main).
RULE_FILES = {
    P + "R007": "cnp_r20_r007_texte_apres_commentaire.xml",
    P + "R003": "cnp_r20_r003_reference_absente.xml",
    P + "R010": "cnp_r20_r010_acheteur_sans_adresse.xml",
    P + "R020": "cnp_r20_r020_vendeur_sans_adresse.xml",
    P + "R051": "cnp_r20_r051_devise_total_differente.xml",
    P + "R053": "cnp_r20_r053_deux_totaux_ventiles.xml",
    P + "R054": "cnp_r20_r054_second_total_sans_devise.xml",
    P + "R055": "cnp_r20_r055_signes_opposes.xml",
    P + "R005": "cnp_r20_r005_devise_identique.xml",
    P + "R040": "cnp_r20_r040_document_montant_errone.xml",
    P + "R041": "cnp_r20_r041_pourcentage_sans_base.xml",
    P + "R042": "cnp_r20_r042_base_sans_pourcentage.xml",
    P + "R043": "cnp_r20_r043_indicateur_zero.xml",
    P + "R120": "cnp_r20_r120_montant_net_errone.xml",
    P + "R121": "cnp_r20_r121_quantite_de_base_nulle.xml",
    P + "R130": "cnp_r20_r130_unite_differente.xml",
    P + "F001": "cnp_r20_f001_fuseau_horaire.xml",
    P + "R008": "cnp_r20_r008_note_vide.xml",
    P + "R002": "cnp_r20_r002_deux_notes.xml",
    P + "R100": "cnp_r20_r100_deux_references.xml",
    P + "R101": "cnp_r20_r101_code_different.xml",
    P + "R080": "cnp_r20_r080_deux_references_de_projet.xml",
    P + "CL002": "cnp_r20_cl002_code_hors_liste.xml",
    P + "CL003": "cnp_r20_cl003_code_hors_liste.xml",
    P + "CL006": "cnp_r20_cl006_code_hors_liste.xml",
    P + "CL001": "cnp_r20_cl001_type_hors_liste.xml",
}
# Fichiers de RULE_FILES qui déclenchent une seconde règle (règles distinctes, dans l'ordre du rapport) : la même
# donnée est lue par deux règles. Les raisons sont dans le LISEZ-MOI de la zone.
DEPENDENT_VIOLATIONS = {
    "cnp_r20_r053_deux_totaux_ventiles.xml": ["BR-CO-15", P + "R053"],
    "cnp_r20_r005_devise_identique.xml": [P + "R054", P + "R005"],
}
# Règles EN 16931 de l'avoir exécutées sur un avoir Peppol : tous les cas du corpus Peppol de l'avoir (le détail des
# 30 règles est dans la zone de l'avoir EN 16931) — fichier -> règles distinctes, dans l'ordre du rapport.
EN16931_CHOICE = {
    "cnp_r20_r130_sans_quantite_creditee.xml": ["BR-22"],
    "cnp_r20_r120_quantite_absente.xml": ["BR-22", P + "R120"],
    "cnp_r20_r120_prix_absent.xml": ["BR-26", P + "R120"],
    "cnp_r20_r120_montant_net_absent.xml": ["BR-24", P + "R120"],
    "cnp_r20_r051_devise_document_absente.xml": ["BR-05", P + "R051"],
    "cnp_r20_r010_acheteur_sans_partie.xml": ["BR-07", "BR-10", P + "R008"],
    "cnp_r20_r055_total_dans_autre_devise.xml": ["BR-53", P + "R055"],
    "cnp_r20_r053_aucun_total_ventile.xml": ["BR-CO-15", P + "R053"],
}
# Règle interceptée -> fichier frontière de la zone manuelle ; BR-16 et BR-46 ont les leurs dans la zone de l'avoir
# EN 16931 (dit dans le LISEZ-MOI).
INTERCEPTED = {
    P + "R001": "05_profils_versions/cnp_processus_absent.xml",
    "BR-01": "05_profils_versions/cnp_marqueur_customization_absent.xml",
    "BR-03": "04_xml_xsd/cnp_structure_plusieurs_erreurs.xml",
    "BR-15": "04_xml_xsd/cnp_structure_une_erreur.xml",
}
INTERCEPTED_BY_RECOGNITION = (P + "R001", "BR-01")
INTERCEPTED_ELSEWHERE = ("BR-16", "BR-46")
# Règles retenues sans livraison (réserve A3) : aucune implémentation, aucun fichier.
WITHHELD = (P + "CL007", P + "CL008", P + "P0101")
# Fichiers que l'écran ne reconnaît pas comme un avoir : le catalogue décrit l'affichage case cochée.
NOT_A_CREDIT_NOTE_FOR_THE_SCREEN = (
    "04_xml_xsd/cnp_entree_xml_illisible.xml",
    "04_xml_xsd/cnp_entree_doctype_entite_externe.xml",
    "05_profils_versions/cnp_self_billing_racine.xml",
    "05_profils_versions/cnp_racine_namespace_faux.xml",
)
# Fichiers du corpus volontairement non copiés (même cas et même formulation qu'un fichier retenu).
NOT_COPIED = ("cnp_r20_r051_base_imposable_devise_differente.xml", "cnp_r20_r054_deux_totaux_sans_devise.xml",
              "cnp_r20_f001_date_de_livraison.xml")
PEPPOL_BANNER = ("AUCUNE ANOMALIE — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                 "la conformité complète à Peppol BIS Billing 3.0 n'est pas établie »")
EN16931_BANNER = ("AUCUNE ANOMALIE — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                  "la conformité complète à EN 16931 n'est pas établie »")
NOT_EVALUATED_BANNER = "NON ÉVALUÉ — « Contrôle non conclu — la conformité de l'avoir n'a pas été évaluée »"
NOT_EVALUATED_INVOICE_BANNER = "NON ÉVALUÉ — « Contrôle non conclu — la conformité de la facture n'a pas été évaluée »"
REJECTED_BANNER = "REJETÉE — « Avoir non conforme — corrections requises »"
FRAGMENTED = ("le texte de la donnée est coupé en plusieurs morceaux par un commentaire placé à l'intérieur : la "
              "règle officielle ne peut pas être évaluée")
DIVISION = ("le résultat du contrôle dépend du nombre de décimales conservées pour une division qui ne tombe pas "
            "juste : la règle officielle ne peut pas être évaluée sans ambiguïté")
ABSENT = "l'élément concerné par la règle est absent du document"
# Recommandation générale d'un profil non reconnu : elle cite les deux types de document (dit dans le LISEZ-MOI).
BOTH_DOCUMENT_TYPES = "(facture ou avoir)"
_INVOICE_WORD = re.compile(r"\bfactures?\b|\bfactur(?:é|ée|és|ées)\b", re.IGNORECASE)
_TECHNICAL_TRACE = ("Traceback", "Exception", "{", "}", ":\\", "/Users/", "None")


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
    tests/test_a10_prototype.py) : libellés du résultat, reconnaissance d'un avoir UBL, d'un fichier CII et d'une
    facture d'un autre profil reconnu, fonction de validation, libellé de la case de détection automatique."""
    functions = ("result_labels", "is_ubl_credit_note", "run_validation", "is_invoice_of_another_recognised_profile",
                 "is_cii_document")
    names = ("AUTO_DETECTION_LABEL", "CII_D16B_PROFILE_ID", "PROFILES_SHARING_THE_AIFE_MARKER",
             "ACTIVATED_PROFILE_STATUSES")
    tree = ast.parse(PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in functions)
             or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names)]
    assert len(nodes) == 9
    namespace = {"Path": Path, "DocumentType": DocumentType, "ProfileStatus": ProfileStatus,
                 "SyntaxType": SyntaxType, "detect_document": detect_document, "get_profile": get_profile,
                 "validate_document": validate_document, "validate_invoice": validate_invoice,
                 "ValidationTargetContext": ValidationTargetContext}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(PROTOTYPE), "exec"), namespace)
    return namespace


PROTOTYPE_OBJECTS = _prototype()
RESULT_LABELS = PROTOTYPE_OBJECTS["result_labels"]
IS_CREDIT_NOTE = PROTOTYPE_OBJECTS["is_ubl_credit_note"]
RUN_VALIDATION = PROTOTYPE_OBJECTS["run_validation"]
ROUTED_AS_ANOTHER_PROFILE = PROTOTYPE_OBJECTS["is_invoice_of_another_recognised_profile"]
IS_CII_DOCUMENT = PROTOTYPE_OBJECTS["is_cii_document"]
AUTO_LABEL = PROTOTYPE_OBJECTS["AUTO_DETECTION_LABEL"]
TESTABLE_DIRECTLY = "oui"
TESTABLE_WITH_AUTO_DETECTION = f"oui, case « {AUTO_LABEL} » cochée"


def _report(row, folder):
    """Rapport du prototype dans le mode d'essai de la ligne : sans case, un avoir UBL est confié au moteur
    multiprofil ; case de détection automatique cochée, tout document l'est."""
    path = str(MANUAL / row["fichier"])
    if row["testable_dans_streamlit"] == TESTABLE_WITH_AUTO_DETECTION:
        return RUN_VALIDATION(path, str(folder), auto_detection=True)
    return RUN_VALIDATION(path, str(folder))


def _banner(row, report):
    """Bandeau du prototype : avoir reconnu par l'écran (libellés de l'avoir), sinon document confié au moteur
    par la case de détection automatique (libellés de la facture)."""
    credit_note = IS_CREDIT_NOTE(str(MANUAL / row["fichier"]))
    labels = RESULT_LABELS(report, credit_note, not credit_note)
    side = "ok" if report["code_statut"] == 250 else "ko"
    return f"{labels[side + '_value']} — « {labels[side + '_center']} »"


def _distinct(row):
    return list(dict.fromkeys(row["regles_en_violation_attendues"].split()))


def _readme():
    return (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")


def test_layout_and_catalogue_describe_exactly_the_files_present():
    assert sorted(p.name for p in MANUAL.iterdir()) == sorted(FOLDERS + ("CATALOGUE.csv", "README_TEST_MANUEL.md"))
    on_disk = sorted(f"{folder}/{p.name}" for folder in FOLDERS for p in (MANUAL / folder).iterdir())
    listed = [row["fichier"] for row in CATALOGUE]
    assert sorted(listed) == on_disk and len(listed) == len(set(listed)) == 163
    names = [Path(name).name for name in listed]
    assert len(names) == len(set(names))                          # un fichier n'est copié qu'une fois
    assert all(name.startswith("cnp_") and name.endswith(".xml") for name in names)
    sources = [row["source_canonique"] for row in CATALOGUE]
    assert len(sources) == len(set(sources))
    for row in CATALOGUE:
        assert row["profil"] == PROFILE_ID and row["objectif"].endswith(".") and row["provenance"]
        assert SEPARATOR not in row["objectif"]
        assert row["provenance"].startswith("Fixture synthétique du projet (aucune donnée réelle), dérivée de ")
        assert row["provenance"].endswith(" ; copie identique du corpus automatisé")
        assert row["testable_dans_streamlit"] in (TESTABLE_DIRECTLY, TESTABLE_WITH_AUTO_DETECTION)


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_copy_is_identical_to_its_canonical_source(row):
    copy, source = MANUAL / row["fichier"], PROJECT_ROOT / row["source_canonique"]
    assert source.parent == CORPUS and source.name == copy.name
    assert copy.read_bytes() == source.read_bytes()               # copie identique à l'octet
    assert _lf_sha256(copy) == row["sha256_lf"]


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
    # Bandeau attendu : celui que le prototype calcule pour ce rapport, dans le mode d'essai de la ligne.
    banner = row["resultat_affiche_attendu"]
    assert banner == _banner(row, report)
    # … et il est cohérent avec les statuts du rapport.
    if report["code_statut"] == 250:
        assert banner in (PEPPOL_BANNER, EN16931_BANNER)
        assert (banner == PEPPOL_BANNER) is (report["profile_id"] == PROFILE_ID)
        assert report["portee_validation"] is not None and not report["erreurs"]
    elif report["compliance_status"] == "NOT_EVALUATED":
        assert banner == (NOT_EVALUATED_BANNER if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
                          else NOT_EVALUATED_INVOICE_BANNER)
    else:
        assert banner == REJECTED_BANNER and report["compliance_status"] == "NON_COMPLIANT"
    # Une règle interceptée ou retenue sans livraison n'est nommée dans aucun rapport de la zone.
    whole = SEPARATOR.join(row[column] for column in COLUMNS[4:10]).split()
    for rule in tuple(INTERCEPTED) + INTERCEPTED_ELSEWHERE + WITHHELD:
        assert rule not in whole, rule


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_the_way_to_test_the_file_in_streamlit_is_the_route_of_the_prototype(row):
    """Sans case à cocher, le prototype confie au moteur multiprofil tout document que la détection reconnaît
    comme un avoir UBL : pour ces fichiers, le catalogue dit « oui ». Les autres suivent le service historique tant
    que la case de détection automatique n'est pas cochée : le catalogue dit de la cocher."""
    path = str(MANUAL / row["fichier"])
    recognised = IS_CREDIT_NOTE(path)
    assert recognised is (row["fichier"] not in NOT_A_CREDIT_NOTE_FOR_THE_SCREEN)
    assert row["testable_dans_streamlit"] == (TESTABLE_DIRECTLY if recognised else TESTABLE_WITH_AUTO_DETECTION)
    # Ni une facture d'un autre profil, ni un fichier CII : seule la reconnaissance de l'avoir décide.
    assert ROUTED_AS_ANOTHER_PROFILE(path) is False and IS_CII_DOCUMENT(path) is False


def test_a_file_the_screen_does_not_recognise_as_a_credit_note_follows_the_legacy_service_without_the_option(
        tmp_path):
    automatic = [row["fichier"] for row in CATALOGUE if row["testable_dans_streamlit"] == TESTABLE_WITH_AUTO_DETECTION]
    assert sorted(automatic) == sorted(NOT_A_CREDIT_NOTE_FOR_THE_SCREEN)
    for name in automatic:
        legacy = validate_invoice(str(MANUAL / name), output_dir=str(tmp_path / Path(name).stem))
        assert legacy.get("portee_validation") is None and legacy["profil"] == "INCONNU"
        labels = RESULT_LABELS(legacy, False, False)
        assert labels["ko_center"] == "Facture non conforme — corrections requises"
        assert BY_NAME[name]["resultat_affiche_attendu"] == NOT_EVALUATED_INVOICE_BANNER
    # Un avoir reconnu, lui, est confié d'office au moteur : même rapport sans case que par le moteur lui-même.
    valid = "01_valides/cnp_valide_billing_01.xml"
    assert IS_CREDIT_NOTE(str(MANUAL / valid)) and BY_NAME[valid]["resultat_affiche_attendu"] == PEPPOL_BANNER
    routed = RUN_VALIDATION(str(MANUAL / valid), str(tmp_path / "ecran"))
    engine = validate_document(str(MANUAL / valid), output_dir=str(tmp_path / "moteur")).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in routed.items() if k not in drop} == {k: v for k, v in engine.items() if k not in drop}


def test_folders_hold_what_their_name_says():
    by_folder = {folder: [row for row in CATALOGUE if row["fichier"].startswith(folder + "/")] for folder in FOLDERS}
    assert [len(by_folder[folder]) for folder in FOLDERS] == [13, 34, 5, 4, 28, 79]
    for row in by_folder["01_valides"]:
        assert row["regles_en_violation_attendues"] == "" and row["messages_visibles_attendus"] == ""
        assert row["resultat_affiche_attendu"] == PEPPOL_BANNER and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    for row in by_folder["02_erreurs_simples"]:
        assert row["regles_en_violation_attendues"] and "niveau=SEMANTIC_RULES" in row["statuts_attendus"]
        assert row["resultat_affiche_attendu"] == REJECTED_BANNER and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    for row in by_folder["03_multi_erreurs"]:
        assert len(_distinct(row)) >= 3 and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
        assert row["resultat_affiche_attendu"] == REJECTED_BANNER
    for row in by_folder["04_xml_xsd"]:
        assert row["regles_en_violation_attendues"] == "" and "structure=PASSED" not in row["statuts_attendus"]
        assert row["messages_visibles_attendus"] and "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
    structure = [Path(row["fichier"]).name for row in by_folder["04_xml_xsd"] if "structure=FAILED" in row["statuts_attendus"]]
    assert structure == ["cnp_structure_une_erreur.xml", "cnp_structure_plusieurs_erreurs.xml"]
    rejected_at_input = [row for row in by_folder["04_xml_xsd"] if "traitement=INPUT_REJECTED" in row["statuts_attendus"]]
    assert len(rejected_at_input) == 2 and all(
        row["testable_dans_streamlit"] == TESTABLE_WITH_AUTO_DETECTION for row in rejected_at_input)
    # Profils et versions : non reconnu, processus hors capacité locale ou version refusée (non évalué), sauf trois
    # fichiers reconnus et contrôlés — une extension déclarée, des espaces XML autour des identifiants, et l'avoir
    # EN 16931 sans marqueur Peppol.
    controlled = {Path(row["fichier"]).name: row["resultat_affiche_attendu"] for row in by_folder["05_profils_versions"]
                  if "conformite=NOT_EVALUATED" not in row["statuts_attendus"]}
    assert controlled == {"cnp_marqueur_suffixe_extension.xml": PEPPOL_BANNER,
                          "cnp_marqueur_espaces_xml.xml": PEPPOL_BANNER,
                          "cnp_en16931_strict_processus_billing_01.xml": EN16931_BANNER}
    for row in by_folder["05_profils_versions"]:
        assert row["regles_en_violation_attendues"] == ""
        if Path(row["fichier"]).name not in controlled:
            assert row["resultat_affiche_attendu"] in (NOT_EVALUATED_BANNER, NOT_EVALUATED_INVOICE_BANNER)
    # Processus Billing 01 seul : les trois autres processus officiels sont hors de la capacité locale.
    outside = [row for row in by_folder["05_profils_versions"] if "ce processus est hors de sa capacité"
               in row["messages_visibles_attendus"]]
    assert sorted(Path(row["fichier"]).name for row in outside) == [
        "cnp_processus_02_reponse.xml", "cnp_processus_france_non_regulated.xml", "cnp_processus_france_regulated.xml"]
    assert all("ne signifie pas que le document est invalide au regard de Peppol" in row["messages_visibles_attendus"]
               for row in outside)
    # Cas limites : tous atteignent les règles ; des cas admis, des cas refusés, des règles non évaluables.
    limits = by_folder["06_cas_limites"]
    assert all("niveau=SEMANTIC_RULES" in row["statuts_attendus"] and row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
               for row in limits)
    assert sum(1 for row in limits if row["resultat_affiche_attendu"] == PEPPOL_BANNER) == 24
    assert sum(1 for row in limits if row["regles_en_violation_attendues"]) == 55
    assert sum(1 for row in limits if FRAGMENTED in row["regles_non_evaluees_attendues"]) == 6
    assert sum(1 for row in limits if DIVISION in row["regles_non_evaluees_attendues"]) == 1
    # Aucun fichier du corpus Peppol de l'avoir n'illustre une donnée déclarée plusieurs fois (dit dans le LISEZ-MOI).
    assert not any("plusieurs valeurs sont déclarées" in row["regles_non_evaluees_attendues"] for row in CATALOGUE)
    # Toute autre raison de non-évaluation publiée dans la zone : l'élément concerné est absent du document.
    for row in CATALOGUE:
        for entry in filter(None, row["regles_non_evaluees_attendues"].split(SEPARATOR)):
            assert entry.split(" : ", 1)[1] in (ABSENT, FRAGMENTED, DIVISION), (row["fichier"], entry)


def test_every_delivered_peppol_rule_has_its_file_and_every_intercepted_rule_its_frontier():
    assert len(DELIVERED_RULES) == 27 and len(EN16931_CREDIT_NOTE_RULES) == 30
    assert tuple(pep_cn_rules.INTERCEPTED_UPSTREAM) == (P + "R001",)
    assert tuple(pep_cn_rules.WITHHELD_CODE_LIST_RULES) == WITHHELD
    assert set(RULE_FILES) == set(DELIVERED_RULES) - {GUARD_RULE} and len(set(RULE_FILES.values())) == 26
    assert not (set(DELIVERED_RULES) | set(EN16931_CREDIT_NOTE_RULES)) & (
        set(INTERCEPTED) | set(INTERCEPTED_ELSEWHERE) | set(WITHHELD))
    simple = {Path(row["fichier"]).name: row for row in CATALOGUE if row["fichier"].startswith("02_erreurs_simples/")}
    assert set(simple) == set(RULE_FILES.values()) | set(EN16931_CHOICE) and len(simple) == 26 + 8
    readme = _readme()
    # Un fichier par règle Peppol livrée : la règle y est signalée, seule sauf deux dépendances connues.
    for rule, name in RULE_FILES.items():
        assert rule in _distinct(simple[name]), rule
        assert [line for line in readme.splitlines() if line.startswith(f"| {rule} | `")] == [
            f"| {rule} | `{name}` |"], rule
    several = {name: _distinct(simple[name]) for name in RULE_FILES.values() if len(_distinct(simple[name])) > 1}
    assert several == DEPENDENT_VIOLATIONS
    for name in DEPENDENT_VIOLATIONS:
        assert f"- `{name}` : " in readme
    # Règles EN 16931 de l'avoir exécutées sur un avoir Peppol, avant les règles Peppol.
    for name, rules in EN16931_CHOICE.items():
        assert _distinct(simple[name]) == rules and rules[0] in EN16931_CREDIT_NOTE_RULES
        assert f"- `{name}` : " in readme
    covered = {rule for row in CATALOGUE for rule in _distinct(row)}
    assert covered >= set(DELIVERED_RULES) - {GUARD_RULE}
    assert covered & set(EN16931_CREDIT_NOTE_RULES) == {"BR-05", "BR-07", "BR-10", "BR-22", "BR-24", "BR-26", "BR-53",
                                                         "BR-CO-15"}
    # La règle de garde n'émet jamais de violation : aucune ligne du catalogue ne la porte en violation ; elle est
    # publiée non évaluable dans deux cas limites, et son refus exclut le document du profil.
    assert not any(GUARD_RULE in row["regles_en_violation_attendues"].split() for row in CATALOGUE)
    for name in GUARD_NOT_EVALUABLE:
        assert f"{GUARD_RULE} : {FRAGMENTED}" in BY_NAME[name]["regles_non_evaluees_attendues"].split(SEPARATOR)
        assert BY_NAME[name]["resultat_affiche_attendu"] == PEPPOL_BANNER
    assert "traitement=UNKNOWN_PROFILE" in BY_NAME[GUARD_REFUSED]["statuts_attendus"]
    assert not [line for line in readme.splitlines() if line.startswith(f"| {GUARD_RULE} |")]
    assert f"`{GUARD_NOT_EVALUABLE[0]}`" in readme and f"`{GUARD_REFUSED}`" in readme
    # Règles interceptées : jamais émises comme règles métier, jamais nommées, jamais comptées.
    for rule, name in INTERCEPTED.items():
        row = BY_NAME[name]
        assert row["regles_en_violation_attendues"] == "" and row["regles_non_evaluees_attendues"] == ""
        for column in ("messages_visibles_attendus", "recommandations_visibles_attendues"):
            assert rule not in row[column], (rule, column)
        assert "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
        assert row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
        if rule in INTERCEPTED_BY_RECOGNITION:
            assert f"| {rule} | `{name}` | Reconnaissance du profil |" in readme
            assert "traitement=UNKNOWN_PROFILE" in row["statuts_attendus"]
            assert "niveau=DETECTION_ONLY" in row["statuts_attendus"] and "structure=NOT_RUN" in row["statuts_attendus"]
        else:
            assert f"| {rule} | `{name}` | Contrôle de structure |" in readme
            assert "niveau=XSD_ONLY" in row["statuts_attendus"] and "structure=FAILED" in row["statuts_attendus"]
    for rule in INTERCEPTED_ELSEWHERE:
        assert rule in readme
    # Règles retenues sans livraison : nommées avec leur motif dans le LISEZ-MOI, sans aucun fichier.
    for rule in WITHHELD:
        (line,) = [line for line in readme.splitlines() if line.startswith(f"| {rule} |")]
        assert line.endswith("| Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |")
        assert not any(rule.rsplit("-", 1)[-1].lower() in Path(row["fichier"]).name for row in CATALOGUE), rule
    assert pep_cn_rules.WITHHELD_CODE_LIST_MOTIF == (
        "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE")


def test_texts_of_a_recognised_credit_note_never_speak_of_an_invoice_and_carry_no_technical_trace():
    """Avoir reconnu par l'écran : ni le bandeau, ni les messages, ni les recommandations ne parlent de facture — à la
    seule exception de la recommandation générale d'un profil non reconnu, qui cite les deux types de document.
    Aucun texte de la zone ne porte de trace technique."""
    for row in CATALOGUE:
        texts = (row["resultat_affiche_attendu"], row["messages_visibles_attendus"],
                 row["recommandations_visibles_attendues"])
        for text in texts:
            for trace in _TECHNICAL_TRACE:
                assert trace not in text, (row["fichier"], trace)
        if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY:
            for text in texts:
                assert _INVOICE_WORD.search(text.replace(BOTH_DOCUMENT_TYPES, "")) is None, (row["fichier"], text)
        else:
            assert row["resultat_affiche_attendu"] == NOT_EVALUATED_INVOICE_BANNER


def test_readme_states_the_counts_of_the_zone_the_way_to_test_and_the_reserves():
    readme = _readme()
    automated = len(list(CORPUS.glob("*.xml")))
    assert f"({automated} fichiers, non déplacés, non renommés)" in readme
    assert f"Les {len(CATALOGUE)} fichiers" in readme
    for folder in FOLDERS:
        count = sum(1 for row in CATALOGUE if row["fichier"].startswith(folder + "/"))
        assert f"| `{folder}/` | {count} |" in readme
    flat = " ".join(readme.split())                               # retours à la ligne du texte neutralisés
    assert "**Aucune case n'est à cocher pour un avoir Peppol**" in flat
    assert f"La case « {AUTO_LABEL} » ne sert donc pas ici, sauf pour les quatre fichiers" in flat
    assert f"« {TESTABLE_WITH_AUTO_DETECTION} »" in flat
    direct = sum(1 for row in CATALOGUE if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY)
    assert direct == len(CATALOGUE) - len(NOT_A_CREDIT_NOTE_FOR_THE_SCREEN) and f"Pour les {direct} autres fichiers" in flat
    for name in NOT_A_CREDIT_NOTE_FOR_THE_SCREEN + NOT_COPIED:
        assert f"`{name}`" in flat
    # Décompte de l'avoir de référence et répartition de la liste du profil, tels que le rapport les publie.
    nominal = BY_NAME["01_valides/cnp_valide_billing_01.xml"]["regles_non_evaluees_attendues"].split(SEPARATOR)
    assert len(nominal) == 16 and all(entry.endswith(ABSENT) for entry in nominal)
    assert "57 règles appelées, 41 évaluées, 16 non évaluées, 0 en violation" in flat
    assert ("la liste du profil compte 62 règles. 53 sont exécutées (26 règles EN 16931 de l'avoir et 27 règles "
            "Peppol)") in flat
    assert "contrôle partiel : la conformité complète à Peppol BIS Billing 3.0 n'est pas établie" in flat
    assert f"Règles métier Peppol BIS Billing 3.0 ({len(DELIVERED_RULES) + len(EN16931_CREDIT_NOTE_RULES)})" in flat
    # Réserves nommées : A3, R-CL, R004 et R001 pour la racine seule, processus Billing 01 seul.
    for reserve in ("Réserve A3", "Réserve R-CL", "PEPPOL-EN16931-R004 et R001", "pour la racine du fichier seule",
                    "Processus Billing 01 seul", "Jamais le mot « facture » pour un avoir reconnu"):
        assert reserve in flat, reserve
    # Rien n'est copié de la release Peppol ; l'exemple d'OpenPeppol reste où il est.
    assert "`data/real_cases/peppol/unsupported/`" in readme
    real = {p.name for p in (PROJECT_ROOT / "data" / "real_cases" / "peppol").rglob("*.xml")}
    assert real and not real & {Path(row["fichier"]).name for row in CATALOGUE}


def test_the_automated_corpus_is_not_moved(tmp_path):
    names = sorted(p.name for p in CORPUS.glob("*.xml"))
    assert len(names) == 166
    copied = {Path(row["source_canonique"]).name for row in CATALOGUE}
    assert copied <= set(names) and set(names) - copied == set(NOT_COPIED)
    assert all(row["source_canonique"] == f"tests/fixtures/creditnote_peppol/{Path(row['fichier']).name}"
               for row in CATALOGUE)
    # Un fichier de la zone manuelle donne le même rapport que sa source.
    row = CATALOGUE[0]
    assert row["fichier"] == "01_valides/cnp_valide_billing_01.xml"
    manual = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path / "manuel")).report
    source = validate_document(str(PROJECT_ROOT / row["source_canonique"]), output_dir=str(tmp_path / "source")).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in manual.items() if k not in drop} == {k: v for k, v in source.items() if k not in drop}
