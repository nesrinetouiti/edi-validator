# -*- coding: utf-8 -*-
"""R16-a, clôture — zone de validation manuelle de la facture EN 16931.

Les fichiers de tests/manual_validation/EN16931_CORE_UBL_INVOICE/ sont des
copies identiques d'une sélection du corpus automatisé. Ce test garantit que
la zone manuelle ne dérive pas : copies identiques à leur source, empreintes
exactes, résultats attendus du catalogue égaux à ceux du moteur, bandeau
attendu égal à celui que le prototype calcule pour une facture en détection
automatique (case cochée), chaque règle livrée et chaque règle interceptée
rattachée à un fichier.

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

from pipeline.validator import validate_document
from rules.common import en16931_invoice as inv_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_ID = "EN16931_CORE_UBL_INVOICE"
MANUAL = PROJECT_ROOT / "tests" / "manual_validation" / PROFILE_ID
AUTOMATED = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
PROTOTYPE = PROJECT_ROOT / "a10_prototype.py"
FOLDERS = ("01_valides", "02_erreurs_simples", "03_multi_erreurs", "04_xml_xsd", "05_profils_versions",
           "06_cas_limites")
COLUMNS = ["fichier", "profil", "objectif", "provenance", "regles_en_violation_attendues",
           "resultat_affiche_attendu", "statuts_attendus", "messages_visibles_attendus",
           "recommandations_visibles_attendues", "regles_non_evaluees_attendues", "testable_dans_streamlit",
           "sha256_lf", "source_canonique"]
SEPARATOR = " || "
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in inv_rules.IMPLEMENTATIONS)
# Règle interceptée → fichier frontière de la zone manuelle.
INTERCEPTED = {
    "BR-01": "05_profils_versions/inv_marqueur_absent.xml",
    "BR-03": "04_xml_xsd/inv_frontiere_br03_date_emission_absente.xml",
    "BR-15": "04_xml_xsd/inv_frontiere_br15_montant_a_payer_absent.xml",
    "BR-16": "04_xml_xsd/inv_frontiere_br16_aucune_ligne.xml",
    "BR-24": "04_xml_xsd/inv_frontiere_br24_ligne_sans_montant_net.xml",
    "BR-31": "04_xml_xsd/inv_frontiere_br31_remise_document_sans_montant.xml",
    "BR-36": "04_xml_xsd/inv_frontiere_br36_charge_document_sans_montant.xml",
    "BR-46": "04_xml_xsd/inv_frontiere_br46_ventilation_sans_montant_tva.xml",
    "BR-49": "04_xml_xsd/inv_frontiere_br49_moyen_paiement_sans_code.xml",
}
# Fichiers de 02_erreurs_simples/ qui déclenchent plus d'une règle : la donnée absente est lue par plusieurs
# règles (un total absent fausse chaque calcul qui le lit ; sans quantité, l'unité de mesure n'existe pas).
DEPENDENT_VIOLATIONS = {
    "inv_r16_br12_somme_lignes_absente.xml": ["BR-12", "BR-CO-10", "BR-CO-13"],
    "inv_r16_br13_total_ht_absent.xml": ["BR-13", "BR-CO-13", "BR-CO-15"],
    "inv_r16_br14_total_ttc_absent.xml": ["BR-14", "BR-CO-15", "BR-CO-16"],
    "inv_r16_br22_quantite_absente.xml": ["BR-22", "BR-23"],
}


def _catalogue():
    with (MANUAL / "CATALOGUE.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == COLUMNS
        return list(reader)


CATALOGUE = _catalogue()


def _lf_sha256(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _prototype_result_labels():
    """Fonction `result_labels` du prototype, extraite telle quelle : le script
    Streamlit n'est pas exécuté (même procédé que tests/test_a10_prototype.py)."""
    tree = ast.parse(PROTOTYPE.read_text(encoding="utf-8"))
    (node,) = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "result_labels"]
    namespace = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(PROTOTYPE), "exec"), namespace)
    return namespace["result_labels"]


RESULT_LABELS = _prototype_result_labels()


def _banner(report):
    """Bandeau du prototype pour une facture contrôlée case cochée (détection automatique)."""
    labels = RESULT_LABELS(report, False, True)
    side = "ok" if report["code_statut"] == 250 else "ko"
    return f"{labels[side + '_value']} — « {labels[side + '_center']} »"


def test_layout_and_catalogue_describe_exactly_the_files_present():
    assert sorted(p.name for p in MANUAL.iterdir()) == sorted(FOLDERS + ("CATALOGUE.csv", "README_TEST_MANUEL.md"))
    on_disk = sorted(f"{folder}/{p.name}" for folder in FOLDERS for p in (MANUAL / folder).iterdir())
    listed = [row["fichier"] for row in CATALOGUE]
    assert sorted(listed) == on_disk and len(listed) == len(set(listed)) == 104
    names = [Path(name).name for name in listed]
    assert len(names) == len(set(names))                          # un fichier n'est copié qu'une fois
    for row in CATALOGUE:
        assert row["profil"] == PROFILE_ID and row["objectif"].endswith(".") and row["provenance"]
        assert row["testable_dans_streamlit"] == "oui"
        assert SEPARATOR not in row["objectif"]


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
    # Bandeau attendu : celui que le prototype calcule pour ce rapport, case cochée.
    banner = row["resultat_affiche_attendu"]
    assert banner == _banner(report)
    # … et il est cohérent avec les statuts du rapport.
    if report["code_statut"] == 250:
        assert banner.startswith("AUCUNE ANOMALIE — ") and "contrôle partiel" in banner
        assert report["portee_validation"] is not None and not report["erreurs"]
    elif report["compliance_status"] == "NOT_EVALUATED":
        assert banner == "NON ÉVALUÉ — « Contrôle non conclu — la conformité de la facture n'a pas été évaluée »"
    else:
        assert banner == "REJETÉE — « Facture non conforme — corrections requises »"
        assert report["compliance_status"] == "NON_COMPLIANT"


def test_folders_hold_what_their_name_says():
    by_folder = {folder: [row for row in CATALOGUE if row["fichier"].startswith(folder + "/")] for folder in FOLDERS}
    assert [len(by_folder[folder]) for folder in FOLDERS] == [6, 38, 6, 11, 10, 33]
    for row in by_folder["01_valides"]:
        assert row["regles_en_violation_attendues"] == "" and row["messages_visibles_attendus"] == ""
        assert row["resultat_affiche_attendu"].startswith("AUCUNE ANOMALIE")
    for row in by_folder["02_erreurs_simples"]:
        assert row["regles_en_violation_attendues"] and "niveau=SEMANTIC_RULES" in row["statuts_attendus"]
    for row in by_folder["03_multi_erreurs"]:
        assert len(set(row["regles_en_violation_attendues"].split())) >= 3
    for row in by_folder["04_xml_xsd"]:
        assert row["regles_en_violation_attendues"] == "" and "structure=PASSED" not in row["statuts_attendus"]
        assert row["messages_visibles_attendus"] and "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
    for row in by_folder["05_profils_versions"]:
        assert "conformite=NOT_EVALUATED" in row["statuts_attendus"]
        assert row["resultat_affiche_attendu"].startswith("NON ÉVALUÉ")
        assert row["regles_en_violation_attendues"] == ""
    # Cas limites : des cas admis (aucune anomalie), des cas en violation, et une règle non évaluable.
    limits = by_folder["06_cas_limites"]
    assert any(row["resultat_affiche_attendu"].startswith("AUCUNE ANOMALIE") for row in limits)
    assert any(row["regles_en_violation_attendues"] for row in limits)
    assert any("la règle officielle ne peut pas être évaluée" in row["regles_non_evaluees_attendues"] for row in limits)


def test_every_delivered_rule_has_a_simple_fixture_and_every_intercepted_rule_its_frontier():
    assert len(DELIVERED_RULES) == 38 and len(INTERCEPTED) == 9
    assert len({coverage for _impl, _rule, coverage, _function in inv_rules.IMPLEMENTATIONS}) == 19
    assert not set(DELIVERED_RULES) & set(INTERCEPTED)
    assert len(set(DELIVERED_RULES) | set(INTERCEPTED)) == 47         # liste fermée du profil
    simple = [row for row in CATALOGUE if row["fichier"].startswith("02_erreurs_simples/")]
    violations = {Path(row["fichier"]).name: row["regles_en_violation_attendues"].split() for row in simple}
    # Un fichier par règle livrée : la règle du fichier est la première signalée.
    first_rules = [rules[0] for rules in violations.values()]
    assert sorted(first_rules) == sorted(DELIVERED_RULES) and len(simple) == 38
    # Une seule règle par fichier, sauf les quatre dépendances connues, nommées dans le LISEZ-MOI.
    assert {name: rules for name, rules in violations.items() if len(rules) > 1} == DEPENDENT_VIOLATIONS
    readme = (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")
    by_name = {row["fichier"]: row for row in CATALOGUE}
    for rule in DELIVERED_RULES:
        line = [l for l in readme.splitlines() if l.startswith(f"| {rule} | `")]
        assert len(line) == 1, rule
        name = line[0].split("`")[1]
        assert violations[name][0] == rule, rule
    for name in DEPENDENT_VIOLATIONS:
        assert f"- `{name}` : " in readme
    for rule, name in INTERCEPTED.items():
        row = by_name[name]
        assert row["regles_en_violation_attendues"] == ""          # jamais émise comme règle métier
        assert rule not in row["messages_visibles_attendus"]
        assert rule not in row["recommandations_visibles_attendues"]
        assert rule not in row["regles_non_evaluees_attendues"]
        assert f"| {rule} | `{name}` |" in readme
        assert "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]
        if rule == "BR-01":
            assert "traitement=UNKNOWN_PROFILE" in row["statuts_attendus"]
            assert "structure=NOT_RUN" in row["statuts_attendus"]
        else:
            assert "niveau=XSD_ONLY" in row["statuts_attendus"] and "structure=FAILED" in row["statuts_attendus"]


def test_readme_states_the_counts_of_the_zone_and_the_option_to_tick():
    readme = (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")
    automated = len(list(AUTOMATED.glob("inv_*.xml")))
    assert f"({automated} fichiers, non déplacés, non renommés)" in readme
    assert f"Les {len(CATALOGUE)} fichiers" in readme
    for folder in FOLDERS:
        count = sum(1 for row in CATALOGUE if row["fichier"].startswith(folder + "/"))
        assert f"| `{folder}/` | {count} |" in readme
    # L'option à cocher est nommée comme dans le prototype.
    constants = {n.targets[0].id: ast.literal_eval(n.value)
                 for n in ast.parse(PROTOTYPE.read_text(encoding="utf-8")).body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "AUTO_DETECTION_LABEL"}
    assert f"« {constants['AUTO_DETECTION_LABEL']} »" in readme


def test_the_automated_corpus_is_not_moved(tmp_path):
    names = sorted(p.name for p in AUTOMATED.glob("inv_*.xml"))
    assert len(names) == 193
    assert {Path(row["source_canonique"]).name for row in CATALOGUE} <= set(names)
    # Un fichier de la zone manuelle donne le même rapport que sa source.
    row = CATALOGUE[0]
    manual = validate_document(str(MANUAL / row["fichier"]), output_dir=str(tmp_path / "manuel")).report
    source = validate_document(str(PROJECT_ROOT / row["source_canonique"]), output_dir=str(tmp_path / "source")).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in manual.items() if k not in drop} == {k: v for k, v in source.items() if k not in drop}
