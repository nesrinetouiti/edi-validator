# -*- coding: utf-8 -*-
"""R16-b, clôture — zone de validation manuelle de la facture Peppol BIS.

Les fichiers de tests/manual_validation/PEPPOL_BIS_UBL_INVOICE/ sont des copies
identiques d'une sélection du corpus automatisé. Ce test garantit que la zone
manuelle ne dérive pas : copies identiques à leur source, empreintes exactes,
résultats attendus du catalogue égaux à ceux du moteur, bandeau attendu égal à
celui que le prototype calcule pour une facture confiée au moteur multiprofil,
chaque règle Peppol livrée et chaque règle interceptée rattachée à un fichier.

Une facture reconnue comme facture Peppol est confiée d'office au moteur
multiprofil par le prototype : aucune case n'est à cocher. Les fichiers que la
détection ne reconnaît pas comme facture Peppol ne suivent ce parcours que case
cochée ; le catalogue le dit fichier par fichier, et ce test le confronte à la
fonction de routage du prototype, extraite telle quelle.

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
from profiles.models import DocumentType, ProfileStatus
from profiles.registry import get_profile
from rules.common import en16931_invoice as inv_rules
from rules.profiles import peppol_bis_invoice as pep_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_ID = "PEPPOL_BIS_UBL_INVOICE"
MANUAL = PROJECT_ROOT / "tests" / "manual_validation" / PROFILE_ID
AUTOMATED = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
PROTOTYPE = PROJECT_ROOT / "a10_prototype.py"
FOLDERS = ("01_valides", "02_erreurs_simples", "03_multi_erreurs", "04_xml_xsd", "05_profils_versions",
           "06_cas_limites")
COLUMNS = ["fichier", "profil", "objectif", "provenance", "regles_en_violation_attendues",
           "resultat_affiche_attendu", "statuts_attendus", "messages_visibles_attendus",
           "recommandations_visibles_attendues", "regles_non_evaluees_attendues", "testable_dans_streamlit",
           "sha256_lf", "source_canonique"]
SEPARATOR = " || "
P = "PEPPOL-EN16931-"
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in pep_rules.IMPLEMENTATIONS)
# Seule règle livrée qui n'émet jamais de violation (garde : voir rules/profiles/peppol_bis_invoice.py) -> le
# fichier de la zone où elle est publiée non évaluable, et celui où l'identifiant refusé exclut le document du profil.
GUARD_RULE = P + "R004"
GUARD_NOT_EVALUABLE = "06_cas_limites/pep_r16_r004_commentaire_au_milieu.xml"
GUARD_REFUSED = "05_profils_versions/pep_marqueur_double_deux_points.xml"
# Règle Peppol livrée -> fichier de 02_erreurs_simples/ (écrit à la main).
RULE_FILES = {
    P + "R007": "pep_r16_r007_texte_apres_commentaire.xml",
    P + "R003": "pep_r16_r003_reference_absente.xml",
    P + "R010": "pep_r16_r010_acheteur_sans_adresse.xml",
    P + "R020": "pep_r16_r020_vendeur_sans_adresse.xml",
    P + "R051": "pep_r16_r051_devise_total_differente.xml",
    P + "R053": "pep_r16_r053_deux_totaux_ventiles.xml",
    P + "R054": "pep_r16_r054_second_total_sans_devise.xml",
    P + "R055": "pep_r16_r055_signes_opposes.xml",
    P + "R005": "pep_r16_r005_devise_identique.xml",
    P + "R040": "pep_r16_r040_montant_incoherent.xml",
    P + "R041": "pep_r16_r041_pourcentage_sans_base.xml",
    P + "R042": "pep_r16_r042_base_sans_pourcentage.xml",
    P + "R043": "pep_r16_r043_indicateur_1.xml",
    P + "R120": "pep_r16_r120_montant_net_incoherent.xml",
    P + "R121": "pep_r16_r121_quantite_de_base_nulle.xml",
    P + "R130": "pep_r16_r130_unite_differente.xml",
    P + "F001": "pep_r16_f001_date_fuseau_z.xml",
    P + "R008": "pep_r16_r008_note_vide.xml",
    P + "R002": "pep_r16_r002_deux_notes.xml",
    P + "R100": "pep_r16_r100_deux_references.xml",
    P + "R101": "pep_r16_r101_reference_autre_type.xml",
    "UBL-DT-01": "pep_r16_dt01_trois_decimales.xml",
    "UBL-SR-12": "pep_r16_sr12_deux_identifiants_tva_vendeur.xml",
    "UBL-SR-18": "pep_r16_sr18_deux_identifiants_tva_acheteur.xml",
    "UBL-SR-48": "pep_r16_sr48_ligne_sans_categorie.xml",
    P + "CL002": "pep_r16_cl002_code_hors_liste.xml",
    P + "CL003": "pep_r16_cl003_code_hors_liste.xml",
    P + "CL006": "pep_r16_cl006_code_hors_liste.xml",
    P + "P0112": "pep_r16_p0112_type_326_parties_francaises.xml",
    P + "CL001": "pep_r16_cl001_type_hors_liste.xml",
    "BR-CL-01": "pep_r16_brcl01_code_hors_liste.xml",
    "BR-CL-03": "pep_r16_brcl03_total_de_comptabilisation.xml",
    "BR-CL-04": "pep_r16_brcl04_devise_hors_liste_partout.xml",
    "BR-CL-14": "pep_r16_brcl14_code_hors_liste.xml",
    "BR-CL-16": "pep_r16_brcl16_code_hors_liste.xml",
    "BR-CL-17": "pep_r16_brcl17_remise_de_ligne.xml",
    "BR-CL-18": "pep_r16_brcl18_deux_lignes_une_fautive.xml",
    "BR-CL-22": "pep_r16_brcl22_code_hors_liste.xml",
    "BR-CL-23": "pep_r16_brcl23_code_hors_liste.xml",
}
# Fichiers de RULE_FILES qui déclenchent une seconde règle (règles distinctes, dans l'ordre du rapport) : la même
# donnée est lue par deux règles. Les raisons sont dans le LISEZ-MOI de la zone.
DEPENDENT_VIOLATIONS = {
    "pep_r16_r053_deux_totaux_ventiles.xml": ["BR-CO-15", P + "R053"],
    "pep_r16_r005_devise_identique.xml": [P + "R054", P + "R005"],
    "pep_r16_brcl04_devise_hors_liste_partout.xml": ["BR-CL-03", "BR-CL-04"],
    "pep_r16_brcl18_deux_lignes_une_fautive.xml": ["BR-S-08", "BR-CL-18"],
}
# Fichiers de 06_cas_limites/ où BR-CL-04 et BR-CL-18 sont signalées seules (élément placé dans une extension).
RULE_ALONE_IN_LIMITS = {
    "BR-CL-04": "06_cas_limites/pep_r16_brcl04_extension_code_hors_liste.xml",
    "BR-CL-18": "06_cas_limites/pep_r16_brcl18_ligne_dans_extension.xml",
}
# Petit choix de règles EN 16931 exécutées sur une facture Peppol (le détail des 38 est dans la zone de la
# facture EN 16931) : fichier -> règles distinctes, dans l'ordre du rapport.
EN16931_CHOICE = {
    "pep_r16_r120_prix_absent.xml": ["BR-26"],
    "pep_r16_r051_devise_document_absente.xml": ["BR-05", P + "R051"],
    "pep_r16_r120_quantite_absente.xml": ["BR-22", "BR-23", P + "R120"],
}
# Règle interceptée -> fichier frontière de la zone manuelle.
INTERCEPTED = {
    P + "R001": "05_profils_versions/pep_processus_absent.xml",
    "BR-01": "05_profils_versions/pep_marqueur_customization_absent.xml",
    "BR-03": "04_xml_xsd/pep_frontiere_br03_date_emission_absente.xml",
    "BR-15": "04_xml_xsd/pep_frontiere_br15_montant_a_payer_absent.xml",
}
INTERCEPTED_BY_RECOGNITION = (P + "R001", "BR-01")
# Règles retenues sans livraison : aucune implémentation, aucun fichier.
WITHHELD = (P + "CL007", P + "CL008", P + "P0100")
# Fichiers que la détection ne reconnaît pas comme facture Peppol : le catalogue décrit l'affichage case cochée.
NOT_ROUTED_WITHOUT_THE_OPTION = (
    "04_xml_xsd/pep_xml_illisible.xml",
    "05_profils_versions/pep_processus_absent.xml",
    "05_profils_versions/pep_marqueur_customization_absent.xml",
    "05_profils_versions/pep_marqueur_en16931_strict_processus_peppol.xml",
    "05_profils_versions/pep_marqueur_double_deux_points.xml",
    "05_profils_versions/pep_marqueur_casse_differente.xml",
    "05_profils_versions/pep_marqueur_conformant.xml",
    "05_profils_versions/pep_marqueur_customization_duplique.xml",
    "05_profils_versions/pep_processus_duplique.xml",
    "05_profils_versions/pep_processus_inconnu.xml",
)
PEPPOL_BANNER = ("AUCUNE ANOMALIE — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                 "la conformité complète à Peppol BIS Billing 3.0 n'est pas établie »")
EN16931_BANNER = ("AUCUNE ANOMALIE — « Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
                  "la conformité complète à EN 16931 n'est pas établie »")
NOT_EVALUATED_BANNER = "NON ÉVALUÉ — « Contrôle non conclu — la conformité de la facture n'a pas été évaluée »"
REJECTED_BANNER = "REJETÉE — « Facture non conforme — corrections requises »"
FRAGMENTED = ("le texte de la donnée est coupé en plusieurs morceaux par un commentaire placé à l'intérieur : la "
              "règle officielle ne peut pas être évaluée")
DIVISION = ("le résultat du contrôle dépend du nombre de décimales conservées pour une division qui ne tombe pas "
            "juste : la règle officielle ne peut pas être évaluée sans ambiguïté")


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
    tests/test_a10_prototype.py) : libellés du résultat, routage d'office d'une facture d'un autre profil
    reconnu, libellé de l'option de l'écran."""
    functions = ("result_labels", "is_invoice_of_another_recognised_profile")
    names = ("PROFILES_SHARING_THE_AIFE_MARKER", "ACTIVATED_PROFILE_STATUSES", "AUTO_DETECTION_LABEL")
    tree = ast.parse(PROTOTYPE.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body
             if (isinstance(n, ast.FunctionDef) and n.name in functions)
             or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in names)]
    assert len(nodes) == 5
    namespace = {"Path": Path, "DocumentType": DocumentType, "ProfileStatus": ProfileStatus,
                 "detect_document": detect_document, "get_profile": get_profile}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(PROTOTYPE), "exec"), namespace)
    return namespace


PROTOTYPE_OBJECTS = _prototype()
RESULT_LABELS = PROTOTYPE_OBJECTS["result_labels"]
ROUTED_WITHOUT_THE_OPTION = PROTOTYPE_OBJECTS["is_invoice_of_another_recognised_profile"]
OPTION_LABEL = PROTOTYPE_OBJECTS["AUTO_DETECTION_LABEL"]
TESTABLE_DIRECTLY = "oui"
TESTABLE_WITH_THE_OPTION = f"oui, case « {OPTION_LABEL} » cochée"


def _banner(report):
    """Bandeau du prototype pour une facture confiée au moteur multiprofil (détection automatique)."""
    labels = RESULT_LABELS(report, False, True)
    side = "ok" if report["code_statut"] == 250 else "ko"
    return f"{labels[side + '_value']} — « {labels[side + '_center']} »"


def _distinct(row):
    return list(dict.fromkeys(row["regles_en_violation_attendues"].split()))


def test_layout_and_catalogue_describe_exactly_the_files_present():
    assert sorted(p.name for p in MANUAL.iterdir()) == sorted(FOLDERS + ("CATALOGUE.csv", "README_TEST_MANUEL.md"))
    on_disk = sorted(f"{folder}/{p.name}" for folder in FOLDERS for p in (MANUAL / folder).iterdir())
    listed = [row["fichier"] for row in CATALOGUE]
    assert sorted(listed) == on_disk and len(listed) == len(set(listed)) == 115
    names = [Path(name).name for name in listed]
    assert len(names) == len(set(names))                          # un fichier n'est copié qu'une fois
    for row in CATALOGUE:
        assert row["profil"] == PROFILE_ID and row["objectif"].endswith(".") and row["provenance"]
        assert SEPARATOR not in row["objectif"]
        assert row["testable_dans_streamlit"] in (TESTABLE_DIRECTLY, TESTABLE_WITH_THE_OPTION)


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_copy_is_identical_to_its_canonical_source(row):
    copy, source = MANUAL / row["fichier"], PROJECT_ROOT / row["source_canonique"]
    assert source.parent == AUTOMATED and source.name == copy.name
    assert copy.read_bytes() == source.read_bytes()               # copie identique à l'octet
    assert _lf_sha256(copy) == row["sha256_lf"]


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_expected_results_are_those_of_the_engine(row, tmp_path):
    report = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path)).report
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
        assert banner in (PEPPOL_BANNER, EN16931_BANNER)
        assert (banner == PEPPOL_BANNER) is (report["profil"] == PROFILE_ID)
        assert report["portee_validation"] is not None and not report["erreurs"]
    elif report["compliance_status"] == "NOT_EVALUATED":
        assert banner == NOT_EVALUATED_BANNER
    else:
        assert banner == REJECTED_BANNER and report["compliance_status"] == "NON_COMPLIANT"
    # Une règle interceptée ou retenue sans livraison n'est nommée dans aucun rapport de la zone.
    whole = SEPARATOR.join(row[column] for column in COLUMNS[4:10])
    for rule in tuple(INTERCEPTED) + WITHHELD:
        assert rule not in whole, rule


@pytest.mark.parametrize("row", CATALOGUE, ids=[row["fichier"] for row in CATALOGUE])
def test_the_way_to_test_the_file_in_streamlit_is_the_route_of_the_prototype(row):
    """Sans case à cocher, le prototype confie au moteur multiprofil toute facture que la détection reconnaît
    comme facture Peppol : pour ces fichiers, le catalogue dit « oui ». Les autres restent sur le service
    historique tant que la case n'est pas cochée : le catalogue dit de la cocher."""
    routed = ROUTED_WITHOUT_THE_OPTION(str(MANUAL / row["fichier"]))
    assert routed is (row["fichier"] not in NOT_ROUTED_WITHOUT_THE_OPTION)
    assert row["testable_dans_streamlit"] == (TESTABLE_DIRECTLY if routed else TESTABLE_WITH_THE_OPTION)
    detection_profile = None if row["fichier"].endswith("pep_xml_illisible.xml") else detect_document(
        MANUAL / row["fichier"]).resolved_profile_id
    assert routed is (detection_profile == PROFILE_ID)


def test_a_peppol_invoice_needs_no_option_and_an_unrecognised_one_follows_the_legacy_service(tmp_path):
    assert len(NOT_ROUTED_WITHOUT_THE_OPTION) == 10 and set(NOT_ROUTED_WITHOUT_THE_OPTION) <= set(BY_NAME)
    # Facture Peppol reconnue : le rapport du catalogue est celui du moteur multiprofil, sans option.
    valid = "01_valides/pep_valide_processus_01.xml"
    assert ROUTED_WITHOUT_THE_OPTION(str(MANUAL / valid)) is True
    assert BY_NAME[valid]["resultat_affiche_attendu"] == PEPPOL_BANNER
    # Fichier non reconnu, case non cochée : service historique AIFE BASE — ce n'est pas l'attendu du catalogue.
    unrecognised = "05_profils_versions/pep_processus_absent.xml"
    legacy = validate_invoice(str(MANUAL / unrecognised), output_dir=str(tmp_path))
    assert legacy["profil"] == "BASE" and legacy["nb_erreurs"] == 12 and legacy.get("portee_validation") is None
    assert {entry["code"] for entry in legacy["erreurs"]} == {"IRR_SYNTAX"}
    assert "traitement=UNKNOWN_PROFILE" in BY_NAME[unrecognised]["statuts_attendus"]


def test_folders_hold_what_their_name_says():
    by_folder = {folder: [row for row in CATALOGUE if row["fichier"].startswith(folder + "/")] for folder in FOLDERS}
    assert [len(by_folder[folder]) for folder in FOLDERS] == [9, 42, 5, 5, 15, 39]
    for row in by_folder["01_valides"]:
        assert row["regles_en_violation_attendues"] == "" and row["messages_visibles_attendus"] == ""
        assert row["resultat_affiche_attendu"] == PEPPOL_BANNER and row["testable_dans_streamlit"] == "oui"
    # Un fichier valide par processus de facturation reconnu.
    assert sum(1 for row in by_folder["01_valides"] if "pep_valide_processus_" in row["fichier"]) == 4
    for row in by_folder["02_erreurs_simples"]:
        assert row["regles_en_violation_attendues"] and "niveau=SEMANTIC_RULES" in row["statuts_attendus"]
        assert row["resultat_affiche_attendu"] == REJECTED_BANNER and row["testable_dans_streamlit"] == "oui"
    for row in by_folder["03_multi_erreurs"]:
        assert len(_distinct(row)) >= 3 and row["testable_dans_streamlit"] == "oui"
    for row in by_folder["04_xml_xsd"]:
        assert row["regles_en_violation_attendues"] == "" and "structure=PASSED" not in row["statuts_attendus"]
        assert row["messages_visibles_attendus"] and "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
    # Profils et versions : non reconnu ou version refusée (non évalué), sauf trois fichiers reconnus et contrôlés —
    # une extension déclarée, des espaces XML autour des identifiants, et l'identifiant d'un autre profil.
    controlled = {Path(row["fichier"]).name: row["resultat_affiche_attendu"] for row in by_folder["05_profils_versions"]
                  if "conformite=NOT_EVALUATED" not in row["statuts_attendus"]}
    assert controlled == {"pep_marqueur_suffixe_extension.xml": PEPPOL_BANNER,
                          "pep_marqueur_espaces_xml.xml": PEPPOL_BANNER,
                          "pep_marqueur_en16931_strict_processus_peppol.xml": EN16931_BANNER}
    for row in by_folder["05_profils_versions"]:
        assert row["regles_en_violation_attendues"] == ""
        if Path(row["fichier"]).name not in controlled:
            assert row["resultat_affiche_attendu"] == NOT_EVALUATED_BANNER
    # Cas limites : tous atteignent les règles ; des cas admis, des cas refusés, des règles non évaluables.
    limits = by_folder["06_cas_limites"]
    assert all("niveau=SEMANTIC_RULES" in row["statuts_attendus"] and row["testable_dans_streamlit"] == "oui"
               for row in limits)
    assert sum(1 for row in limits if row["resultat_affiche_attendu"] == PEPPOL_BANNER) == 19
    assert sum(1 for row in limits if row["regles_en_violation_attendues"]) == 20
    assert sum(1 for row in limits if FRAGMENTED in row["regles_non_evaluees_attendues"]) == 4
    assert sum(1 for row in limits if DIVISION in row["regles_non_evaluees_attendues"]) == 1
    # Aucun fichier du corpus Peppol n'illustre une donnée déclarée plusieurs fois (dit dans le LISEZ-MOI).
    assert not any("plusieurs valeurs sont déclarées" in row["regles_non_evaluees_attendues"] for row in CATALOGUE)


def test_every_delivered_peppol_rule_has_its_file_and_every_intercepted_rule_its_frontier():
    assert len(DELIVERED_RULES) == 40 and len(INTERCEPTED) == 4 and len(WITHHELD) == 3
    assert tuple(pep_rules.WITHHELD_CODE_LIST_RULES) == WITHHELD
    assert set(RULE_FILES) == set(DELIVERED_RULES) - {GUARD_RULE} and len(RULE_FILES) == 39
    assert len(set(RULE_FILES.values())) == 39
    assert not (set(DELIVERED_RULES) | set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values())) & (
        set(INTERCEPTED) | set(WITHHELD))
    simple = {Path(row["fichier"]).name: row for row in CATALOGUE if row["fichier"].startswith("02_erreurs_simples/")}
    assert set(simple) == set(RULE_FILES.values()) | set(EN16931_CHOICE) and len(simple) == 39 + 3
    readme = (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")
    # Un fichier par règle Peppol livrée : la règle y est signalée, seule sauf quatre dépendances connues.
    for rule, name in RULE_FILES.items():
        assert rule in _distinct(simple[name]), rule
        assert [line for line in readme.splitlines() if line.startswith(f"| {rule} | `")] == [
            f"| {rule} | `{name}` |"], rule
    several = {name: _distinct(simple[name]) for name in RULE_FILES.values() if len(_distinct(simple[name])) > 1}
    assert several == DEPENDENT_VIOLATIONS
    for name in DEPENDENT_VIOLATIONS:
        assert f"- `{name}` : " in readme
    # BR-CL-04 et BR-CL-18 se voient seules dans un cas limite (élément placé dans une extension).
    for rule, name in RULE_ALONE_IN_LIMITS.items():
        assert _distinct(BY_NAME[name]) == [rule] and f"`{name}`" in readme
    # Petit choix de règles EN 16931 exécutées sur une facture Peppol, avant les règles Peppol.
    en_rule_ids = set(inv_rules.RULE_ID_BY_IMPLEMENTATION.values())
    for name, rules in EN16931_CHOICE.items():
        assert _distinct(simple[name]) == rules and rules[0] in en_rule_ids and f"- `{name}` : " in readme
    # La règle de garde n'émet jamais de violation : aucune ligne du catalogue ne la porte en violation ; elle
    # est publiée non évaluable dans un cas limite, et son refus exclut le document du profil.
    assert not any(GUARD_RULE in row["regles_en_violation_attendues"].split() for row in CATALOGUE)
    assert f"{GUARD_RULE} : {FRAGMENTED}" in BY_NAME[GUARD_NOT_EVALUABLE]["regles_non_evaluees_attendues"]
    assert "traitement=UNKNOWN_PROFILE" in BY_NAME[GUARD_REFUSED]["statuts_attendus"]
    assert not [line for line in readme.splitlines() if line.startswith(f"| {GUARD_RULE} |")]
    assert f"`{GUARD_NOT_EVALUABLE}`" in readme and f"`{GUARD_REFUSED}`" in readme
    # Règles interceptées : jamais émises comme règles métier, jamais nommées, jamais comptées.
    for rule, name in INTERCEPTED.items():
        row = BY_NAME[name]
        assert row["regles_en_violation_attendues"] == ""
        for column in ("messages_visibles_attendus", "recommandations_visibles_attendues",
                       "regles_non_evaluees_attendues"):
            assert rule not in row[column], (rule, column)
        assert row["regles_non_evaluees_attendues"] == ""
        assert "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
        if rule in INTERCEPTED_BY_RECOGNITION:
            assert f"| {rule} | `{name}` | Reconnaissance du profil |" in readme
            assert "traitement=UNKNOWN_PROFILE" in row["statuts_attendus"]
            assert "niveau=DETECTION_ONLY" in row["statuts_attendus"] and "structure=NOT_RUN" in row["statuts_attendus"]
            assert row["testable_dans_streamlit"] == TESTABLE_WITH_THE_OPTION
        else:
            assert f"| {rule} | `{name}` | Contrôle de structure |" in readme
            assert "niveau=XSD_ONLY" in row["statuts_attendus"] and "structure=FAILED" in row["statuts_attendus"]
            assert row["testable_dans_streamlit"] == TESTABLE_DIRECTLY
    # Règles retenues sans livraison : nommées avec leur motif dans le LISEZ-MOI, sans aucun fichier.
    for rule in WITHHELD:
        (line,) = [line for line in readme.splitlines() if line.startswith(f"| {rule} |")]
        assert line.endswith("| Liste propre à l'artefact Peppol, dont la licence de redistribution n'est pas établie |")
        assert not any(rule.rsplit("-", 1)[-1].lower() in Path(row["fichier"]).name for row in CATALOGUE), rule
    assert pep_rules.WITHHELD_CODE_LIST_MOTIF == "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE"


def test_readme_states_the_counts_of_the_zone_and_that_no_option_is_needed():
    readme = (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")
    automated = len(list(AUTOMATED.glob("pep_*.xml")))
    assert f"({automated} fichiers, non déplacés, non renommés)" in readme
    assert f"Les {len(CATALOGUE)} fichiers" in readme
    for folder in FOLDERS:
        count = sum(1 for row in CATALOGUE if row["fichier"].startswith(folder + "/"))
        assert f"| `{folder}/` | {count} |" in readme
    # Aucune case à cocher pour une facture Peppol ; l'option est nommée comme dans le prototype.
    flat = " ".join(readme.split())                               # retours à la ligne du texte neutralisés
    assert "**Aucune case n'est à cocher pour une facture Peppol**" in flat
    assert f"La case « {OPTION_LABEL} » ne sert donc pas ici, sauf pour les dix fichiers" in flat
    assert f"« {TESTABLE_WITH_THE_OPTION} »" in flat
    direct = sum(1 for row in CATALOGUE if row["testable_dans_streamlit"] == TESTABLE_DIRECTLY)
    assert direct == len(CATALOGUE) - len(NOT_ROUTED_WITHOUT_THE_OPTION) and f"Pour les {direct} autres fichiers" in flat
    # Décompte de la facture nominale et répartition de la liste du profil, tels que le rapport les publie.
    nominal = BY_NAME["01_valides/pep_valide_processus_01.xml"]["regles_non_evaluees_attendues"].split(SEPARATOR)
    assert len(nominal) == 18 and "78 règles appelées, 60 évaluées, 18 non évaluées, 0 en violation" in flat
    assert "la liste du profil compte 65 règles. 58 sont exécutées (18 règles EN 16931 et 40 règles Peppol)" in flat
    assert "contrôle partiel : la conformité complète à Peppol BIS Billing 3.0 n'est pas établie" in flat
    # Les exemples officiels ne sont pas copiés dans la zone ; le LISEZ-MOI dit où ils se trouvent.
    assert "`data/real_cases/peppol/`" in readme
    real = {p.name for p in (PROJECT_ROOT / "data" / "real_cases" / "peppol").rglob("*.xml")}
    assert real and not real & {Path(row["fichier"]).name for row in CATALOGUE}


def test_the_automated_corpus_is_not_moved(tmp_path):
    names = sorted(p.name for p in AUTOMATED.glob("pep_*.xml"))
    assert len(names) == 265
    assert {Path(row["source_canonique"]).name for row in CATALOGUE} <= set(names)
    assert all(row["source_canonique"] == f"tests/fixtures/invoice_peppol/{Path(row['fichier']).name}"
               for row in CATALOGUE)
    # Un fichier de la zone manuelle donne le même rapport que sa source.
    row = CATALOGUE[0]
    manual = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path / "manuel")).report
    source = validate_document(str(PROJECT_ROOT / row["source_canonique"]), output_dir=str(tmp_path / "source")).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in manual.items() if k not in drop} == {k: v for k, v in source.items() if k not in drop}
