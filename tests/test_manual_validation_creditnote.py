# -*- coding: utf-8 -*-
"""R14-FINAL — zone de validation manuelle de l'avoir EN 16931.

Les fichiers de tests/manual_validation/EN16931_CORE_UBL_CREDITNOTE/ sont des
copies identiques d'une sélection du corpus automatisé. Ce test garantit que
la zone manuelle ne dérive pas : copies identiques à leur source, empreintes
exactes, résultats attendus du catalogue égaux à ceux du moteur, chaque règle
livrée et chaque règle interceptée rattachée à un fichier.
"""
from __future__ import annotations

import csv
import hashlib
import tempfile
from pathlib import Path

import pytest

from pipeline.validator import validate_document
from rules.common import en16931_creditnote as cn_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_ID = "EN16931_CORE_UBL_CREDITNOTE"
MANUAL = PROJECT_ROOT / "tests" / "manual_validation" / PROFILE_ID
AUTOMATED = PROJECT_ROOT / "tests" / "fixtures" / "creditnote"
FOLDERS = ("01_valides", "02_erreurs_simples", "03_multi_erreurs", "04_xml_xsd", "05_profils_versions",
           "06_cas_limites")
COLUMNS = ["fichier", "profil", "objectif", "provenance", "regles_en_violation_attendues",
           "resultat_affiche_attendu", "statuts_attendus", "messages_visibles_attendus",
           "recommandations_visibles_attendues", "regles_non_evaluees_attendues", "testable_dans_streamlit",
           "sha256_lf", "source_canonique"]
SEPARATOR = " || "
DELIVERED_RULES = tuple(rule_id for _impl, rule_id, _cov, _function in cn_rules.IMPLEMENTATIONS)
# Règle interceptée → fichier frontière de la zone manuelle.
INTERCEPTED = {
    "BR-01": "05_profils_versions/cn_marqueur_absent.xml",
    "BR-03": "04_xml_xsd/cn_frontiere_br03_date_emission_absente.xml",
    "BR-15": "04_xml_xsd/cn_frontiere_br15_montant_a_payer_absent.xml",
    "BR-16": "04_xml_xsd/cn_frontiere_br16_aucune_ligne.xml",
    "BR-31": "04_xml_xsd/cn_frontiere_br31_remise_document_sans_montant.xml",
    "BR-36": "04_xml_xsd/cn_frontiere_br36_charge_document_sans_montant.xml",
    "BR-41": "04_xml_xsd/cn_frontiere_br41_remise_ligne_sans_montant.xml",
    "BR-46": "04_xml_xsd/cn_frontiere_br46_ventilation_sans_montant_tva.xml",
    "BR-49": "04_xml_xsd/cn_frontiere_br49_moyen_paiement_sans_code.xml",
    "BR-55": "04_xml_xsd/cn_frontiere_br55_reference_facture_sans_identifiant.xml",
}


def _catalogue():
    with (MANUAL / "CATALOGUE.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == COLUMNS
        return list(reader)


CATALOGUE = _catalogue()


def _lf_sha256(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_layout_and_catalogue_describe_exactly_the_files_present():
    assert sorted(p.name for p in MANUAL.iterdir()) == sorted(FOLDERS + ("CATALOGUE.csv", "README_TEST_MANUEL.md"))
    on_disk = sorted(f"{folder}/{p.name}" for folder in FOLDERS for p in (MANUAL / folder).iterdir())
    listed = [row["fichier"] for row in CATALOGUE]
    assert sorted(listed) == on_disk and len(listed) == len(set(listed)) == 82
    names = [Path(name).name for name in listed]
    assert len(names) == len(set(names))                          # un fichier n'est copié qu'une fois
    for row in CATALOGUE:
        assert row["profil"] == PROFILE_ID and row["objectif"].endswith(".") and row["provenance"]
        assert row["testable_dans_streamlit"] == "oui"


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
    # Bandeau attendu, cohérent avec les statuts du rapport.
    banner = row["resultat_affiche_attendu"]
    if report["code_statut"] == 250:
        assert banner.startswith("AUCUNE ANOMALIE") and scope and not report["erreurs"]
    elif report["compliance_status"] == "NOT_EVALUATED" and report["processing_status"] != "INPUT_REJECTED":
        assert banner.startswith("NON ÉVALUÉ")
    else:
        assert banner.startswith("REJETÉE")


def test_folders_hold_what_their_name_says():
    by_folder = {folder: [row for row in CATALOGUE if row["fichier"].startswith(folder + "/")] for folder in FOLDERS}
    assert [len(by_folder[folder]) for folder in FOLDERS] == [5, 30, 6, 12, 9, 20]
    for row in by_folder["01_valides"]:
        assert row["regles_en_violation_attendues"] == "" and row["messages_visibles_attendus"] == ""
        assert row["resultat_affiche_attendu"].startswith("AUCUNE ANOMALIE")
    for row in by_folder["03_multi_erreurs"]:
        assert len(row["regles_en_violation_attendues"].split()) >= 3
    for row in by_folder["04_xml_xsd"]:
        assert row["regles_en_violation_attendues"] == "" and "structure=PASSED" not in row["statuts_attendus"]
    for row in by_folder["05_profils_versions"]:
        assert "conformite=NOT_EVALUATED" in row["statuts_attendus"]
        assert row["resultat_affiche_attendu"].startswith("NON ÉVALUÉ")


def test_every_delivered_rule_has_a_simple_fixture_and_every_intercepted_rule_its_frontier():
    assert len(DELIVERED_RULES) == 30 and len(INTERCEPTED) == 10
    assert not set(DELIVERED_RULES) & set(INTERCEPTED)
    simple = [row for row in CATALOGUE if row["fichier"].startswith("02_erreurs_simples/")]
    first_rules = [row["regles_en_violation_attendues"].split()[0] for row in simple]
    covered = {rule for row in simple for rule in row["regles_en_violation_attendues"].split()}
    assert covered == set(DELIVERED_RULES)
    assert len(set(first_rules)) >= 28                             # un fichier par règle, à deux dépendances près
    readme = (MANUAL / "README_TEST_MANUEL.md").read_text(encoding="utf-8")
    by_name = {row["fichier"]: row for row in CATALOGUE}
    for rule in DELIVERED_RULES:
        line = [l for l in readme.splitlines() if l.startswith(f"| {rule} | `")]
        assert len(line) == 1, rule
        name = "02_erreurs_simples/" + line[0].split("`")[1]
        assert rule in by_name[name]["regles_en_violation_attendues"].split(), rule
    for rule, name in INTERCEPTED.items():
        row = by_name[name]
        assert row["regles_en_violation_attendues"] == ""          # jamais émise comme règle métier
        assert rule not in row["messages_visibles_attendus"]
        assert f"| {rule} | `{name}` |" in readme
        assert "niveau=SEMANTIC_RULES" not in row["statuts_attendus"]


def test_the_automated_corpus_is_not_moved(tmp_path):
    names = sorted(p.name for p in AUTOMATED.glob("cn_*.xml"))
    assert len(names) == 91
    assert {Path(row["source_canonique"]).name for row in CATALOGUE} <= set(names)
    # Un fichier de la zone manuelle donne le même rapport que sa source.
    row = CATALOGUE[0]
    manual = validate_document(str(MANUAL / row["fichier"]), output_dir=tempfile.mkdtemp()).report
    source = validate_document(str(PROJECT_ROOT / row["source_canonique"]), output_dir=tempfile.mkdtemp()).report
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in manual.items() if k not in drop} == {k: v for k, v in source.items() if k not in drop}
