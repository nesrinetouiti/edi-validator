"""R25 — dataset représentatif : schéma, flux, partitions sans fuite, reproductibilité,
qualification indépendante, manifeste, représentativité (Guide R25-G).

Les contrôles portent sur le dataset livré (`ml/data/`) et, sans aucun `skip`, sur sa
reproduction réelle : le corpus synthétique est régénéré depuis le code et un échantillon
est repassé dans le pipeline canonique."""
from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

import ml.data_generator as g
from ml.models import FEATURE_NAMES

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "ml" / "data" / "dataset.csv"
MANIFEST = ROOT / "ml" / "data" / "dataset_manifest.json"
EXCLUSIONS = ROOT / "ml" / "data" / "non_extractibles.csv"
V1 = ("AIFE_BASE_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE",
      "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE", "CII_D16B_INVOICE")
SMALL = g.GenerationConfig(n_normal_per_profile=4, near_duplicate_rate=0.5, anomalies_per_kind_per_profile=1,
                           banal_violations_per_profile=1, out_of_domain_per_profile=1,
                           holdout_normal_per_profile=2, holdout_anomalies_per_kind=1, holdout_banal_per_profile=1,
                           shift_normal_per_profile=2, shift_anomalies_per_kind=1, shift_banal_per_profile=1,
                           cross_profile_creditnote_rate=0.5, allowance_share=0.5, include_project_corpus=False,
                           min_admissible=0)


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="module")
def rows():
    return _read(DATASET)


@pytest.fixture(scope="module")
def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory):
    """Corpus synthétique complet régénéré depuis le code (seed et configuration livrés)."""
    out = tmp_path_factory.mktemp("regenerated")
    return {d["path"].stem: d for d in g.generate_documents(g.SEED, out, g.DEFAULT_CONFIG)}


# --- Dataset livré --------------------------------------------------------------------------

def test_dataset_schema(rows):
    with DATASET.open(encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split(",")
    assert tuple(header) == g.DATASET_COLUMNS
    for row in rows:
        for name in FEATURE_NAMES[:4]:
            assert Decimal(row[name]).is_finite(), (row["doc_id"], name)
        assert int(row["nb_lignes"]) >= 0 and Decimal(row["total_ht"]) != 0
        assert row["label_anomalie"] in ("", "0", "1")
        assert row["split"] in ("train", "validation", "test")
        assert row["origin"] in ("SYNTHETIQUE_GENERE", "FIXTURE_PROJET", "MUTATION_CONTROLEE", "OFFICIEL")
        assert row["licence"]
    assert g.validate_dataset(rows) == []


def test_three_flows_present(rows):
    flows = Counter((r["syntax"], r["document_type"]) for r in rows)
    assert {("UBL", "Invoice"), ("UBL", "CreditNote"), ("CII", "Invoice")} <= set(flows)
    profiles = Counter(r["profile_id"] for r in rows)
    assert set(V1) <= set(profiles)
    assert not set(profiles) - set(V1)  # aucun profil reporté présenté comme couvert


def test_dataset_representation(rows):
    for profile in V1:
        own = [r for r in rows if r["profile_id"] == profile and r["origin"] == "SYNTHETIQUE_GENERE"]
        for split in ("train", "validation", "test"):
            labels = {r["label_anomalie"] for r in own if r["split"] == split}
            assert {"0", "1"} <= labels, (profile, split)
        kinds = {r["anomaly_kind"] for r in own if r["label_anomalie"] == "1"}
        expected = {k for k in g.ANOMALY_KINDS if g.LINE_LEVEL[profile] or k not in g.LINE_ANOMALY_KINDS}
        assert kinds == expected, profile
        traits = Counter(t for r in own for t in r["generation_traits"].split(";") if t)
        assert traits["MULTI_TAUX"] and traits["EXONERATION"] and traits["QUANTITE_DECIMALE"], profile
        assert traits["DEVISE_HORS_DOMAINE"], profile
        if g.LINE_LEVEL[profile]:
            assert traits["REMISE_DOCUMENT"] and traits["CHARGE_DOCUMENT"] and traits["LIGNES_NOMBREUSES"], profile
        assert any(r["generation_method"] == "VIOLATION_INJECTEE" and r["label_anomalie"] == "0" for r in own)
    origins = Counter(r["origin"] for r in rows)
    assert {"SYNTHETIQUE_GENERE", "FIXTURE_PROJET", "OFFICIEL"} <= set(origins)
    # Les mutations CEN du dépôt sont présentes mais non extractibles : registre, pas dataset.
    assert any(e["origin"] == "MUTATION_CONTROLEE" for e in _read(EXCLUSIONS))
    currencies = Counter(r["currency"] for r in rows)
    assert currencies["EUR"] and set(currencies) - {"EUR"}  # hors domaine conservé, visible


def test_aife_base_has_no_line_level(rows):
    aife = [r for r in rows if r["template_profile"] == "AIFE_BASE_UBL_INVOICE"
            and r["origin"] == "SYNTHETIQUE_GENERE"]
    assert aife and all(r["nb_lignes"] == "0" for r in aife)
    assert all("SANS_NIVEAU_LIGNE" in r["generation_traits"] for r in aife)
    assert not any(r["anomaly_kind"] == "LIGNES_TRES_NOMBREUSES" for r in aife)


def test_no_hash_across_splits(rows):
    by_family, by_vector = {}, {}
    for row in rows:
        by_family.setdefault(row["family_id"], set()).add(row["split"])
        by_vector.setdefault(tuple(row[n] for n in FEATURE_NAMES), set()).add(row["split"])
    assert all(len(s) == 1 for s in by_family.values())
    assert all(len(s) == 1 for s in by_vector.values())
    assert max(Counter(r["source_document_sha256"] for r in rows).values()) == 1
    # Chaque dérivé généré partage la famille de son document de base.
    family_of = {r["doc_id"]: r["family_id"] for r in rows}
    derived = [r for r in rows if r["generation_method"] in ("VARIANTE_PROCHE", "VARIANTE_AUTRE_PROFIL",
                                                              "ANOMALIE_INJECTEE", "VIOLATION_INJECTEE")]
    assert derived
    for row in derived:
        number = row["doc_id"].split("__", 1)[1].rsplit("-", 1)[0]
        base = f"{row['template_profile']}__{number}"
        if row["generation_method"] == "VARIANTE_AUTRE_PROFIL":
            base = f"EN16931_CORE_UBL_CREDITNOTE__{number}"
        assert family_of[base] == row["family_id"], row["doc_id"]


def test_peppol_creditnote_not_duplicated(rows):
    pcn = [r for r in rows if r["profile_id"] == "PEPPOL_BIS_UBL_CREDITNOTE"]
    assert len({r["source_document_sha256"] for r in pcn}) == len(pcn)
    assert len({r["doc_id"] for r in pcn}) == len(pcn)  # un avoir évalué par deux rulesets = une ligne
    variants = [r for r in pcn if r["generation_method"] == "VARIANTE_AUTRE_PROFIL"]
    assert variants


def test_labels_only_on_generated_documents(rows):
    for row in rows:
        assert (row["label_anomalie"] != "") == (row["origin"] == "SYNTHETIQUE_GENERE"), row["doc_id"]
        if row["label_anomalie"] == "1":
            assert row["generation_method"] == "ANOMALIE_INJECTEE" and row["anomaly_kind"]


def test_stats_manifest(rows, manifest):
    assert manifest["files"]["dataset.csv"] == hashlib.sha256(DATASET.read_bytes()).hexdigest()
    assert manifest["files"]["non_extractibles.csv"] == hashlib.sha256(EXCLUSIONS.read_bytes()).hexdigest()
    assert manifest["generator_sha256_lf"] == g.text_sha256(Path(g.__file__)), \
        "le générateur a changé : régénérer le dataset (python -m ml.data_generator)"
    from ml.models import feature_schema_sha256
    assert manifest["feature_schema_sha256"] == feature_schema_sha256()
    assert manifest["columns"] == list(g.DATASET_COLUMNS)
    assert manifest["counts"]["rows"] == len(rows)
    assert manifest["features"] == list(FEATURE_NAMES) and manifest["seed"] == g.SEED
    assert manifest["split"]["development_ratios_train_validation"] == [0.82, 0.18]
    assert manifest["previous_version"]["rows"] == 8851  # version 3, même documents, schéma v1
    assert manifest["previous_version"]["earlier"]["rows"] == 3026  # version historique conservée comme référence
    by_split = Counter(r["split"] for r in rows)
    assert manifest["counts"]["by_split"] == {k: by_split[k] for k in sorted(by_split)}
    assert manifest["qualification"]["feature_or_compliance_discrepancies"] == 0
    assert manifest["qualification"]["documents_generated"] == len(
        [r for r in rows if r["origin"] == "SYNTHETIQUE_GENERE"])
    assert "pas une vérité terrain réelle" in manifest["label_method"]
    assert manifest["sources"]["real_production_data"] == "aucune"


def test_non_extractible_documents_are_registered_not_imputed(rows):
    excluded = _read(EXCLUSIONS)
    reasons = Counter(e["reason"] for e in excluded)
    assert reasons["XSD_NOT_PASSED"] > 0 and reasons["TOTAL_HT_ZERO"] > 0
    assert not {e["doc_id"] for e in excluded} & {r["doc_id"] for r in rows}
    assert not [e for e in excluded if e["origin"] == "SYNTHETIQUE_GENERE"]  # tous qualifiés
    assert all(e["reason"] for e in excluded)


def test_labels_and_metadata_are_not_features():
    assert not set(FEATURE_NAMES) & (set(g.DATASET_COLUMNS) - set(FEATURE_NAMES))
    assert len(FEATURE_NAMES) == 7 and set(FEATURE_NAMES) <= set(g.DATASET_COLUMNS)
    # Aucune étiquette, aucun résultat de règle ni métadonnée de génération parmi les features (schéma v2).
    assert not set(FEATURE_NAMES) & {"label_anomalie", "anomaly_kind", "generation_traits", "injected_violation",
                                     "expected_compliance", "compliance_status", "code_statut", "nb_erreurs",
                                     "rules_violated", "profile_id", "currency", "origin", "template_id"}


# --- Reproduction réelle -----------------------------------------------------------------------

def test_generated_corpus_reproduces_the_delivered_dataset(rows, manifest, regenerated):
    listing = "".join(f"{stem}.xml:{hashlib.sha256(d['path'].read_bytes()).hexdigest()}\n"
                      for stem, d in regenerated.items())
    assert manifest["generated_xml"]["count"] == len(regenerated)
    assert manifest["generated_xml"]["sha256_of_listing"] == hashlib.sha256(listing.encode()).hexdigest()
    synthetic = [r for r in rows if r["origin"] == "SYNTHETIQUE_GENERE"]
    assert {r["doc_id"] for r in synthetic} == set(regenerated)
    for row in synthetic:
        path = regenerated[row["doc_id"]]["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["source_document_sha256"], row["doc_id"]


def test_stored_values_reproduce_through_the_pipeline(rows, regenerated, tmp_path):
    sample = []
    for profile in V1:
        for origin in ("SYNTHETIQUE_GENERE", "FIXTURE_PROJET", "OFFICIEL", "MUTATION_CONTROLEE"):
            candidates = [r for r in rows if r["profile_id"] == profile and r["origin"] == origin]
            sample += candidates[:: max(1, len(candidates) // 2)][:2]
    assert len(sample) >= 12
    for row in sample:
        if row["origin"] == "SYNTHETIQUE_GENERE":
            path, context = regenerated[row["doc_id"]]["path"], g._context(row["template_profile"])
        else:
            path = ROOT / row["doc_id"]
            context = g._context("AIFE_BASE_UBL_INVOICE") if row["doc_id"].startswith("data/") \
                and row["origin"] == "FIXTURE_PROJET" else None
        report, record, reason = g.evaluate_document(path, context, tmp_path)
        assert reason is None, (row["doc_id"], reason)
        assert report["compliance_status"] == row["compliance_status"], row["doc_id"]
        for name in FEATURE_NAMES:
            assert str(getattr(record, name)) == row[name], (row["doc_id"], name)


def test_seed_reproducible(tmp_path):
    a = g.plan_documents(42, SMALL)
    b = g.plan_documents(42, SMALL)
    assert [g.render(d["spec"]) for d in a] == [g.render(d["spec"]) for d in b]
    c = g.plan_documents(43, SMALL)
    assert [g.render(d["spec"]) for d in a] != [g.render(d["spec"]) for d in c]
    first = g.generate_documents(42, tmp_path / "a", SMALL)
    second = g.generate_documents(42, tmp_path / "b", SMALL)
    assert [d["path"].read_bytes() for d in first] == [d["path"].read_bytes() for d in second]
    split_rows = [{"family_id": f"f{i % 50}", "template_profile": "X", "profile_id": "X", "split": ""}
                  for i in range(200)]
    copy = [dict(r) for r in split_rows]
    g.assign_splits(split_rows, 42)
    g.assign_splits(copy, 42)
    assert [r["split"] for r in split_rows] == [r["split"] for r in copy]
    shares = Counter(r["split"] for r in split_rows)
    assert shares["train"] > shares["validation"] > 0 and shares["test"] == 0  # développement : train / validation
    held = [{"family_id": "h", "template_profile": "X", "profile_id": "X", "split": "",
             "evaluation_subset": "gabarits_inedits"}, {"family_id": "h", "template_profile": "X", "profile_id": "X",
                                                        "split": "", "evaluation_subset": ""}]
    g.assign_splits(held, 42)
    assert [r["split"] for r in held] == ["test", "test"]  # la famille entière suit le sous-ensemble réservé


# --- Référence indépendante et contrôles unitaires ---------------------------------------------

def test_expected_features_are_computed_without_the_extractor():
    spec = g.Spec("EN16931_CORE_UBL_INVOICE", "T-1", "2025-01-01", "EUR", [
        g.Line(Decimal("2"), Decimal("100.00"), Decimal("20")),
        g.Line(Decimal("1"), Decimal("200.00"), Decimal("10")),
        g.Line(Decimal("1"), Decimal("50.00"), Decimal("0"), "E"),
    ], allowances=[g.AllowanceCharge(False, Decimal("20.00"), "S", Decimal("20")),
                   g.AllowanceCharge(True, Decimal("10.00"), "S", Decimal("20"))])
    # 200 − 20 + 10 = 190 à 20 % ; 200 à 10 % ; 50 exonéré → base dominante 200 à 10 %.
    expected = g.expected_features(spec)
    assert expected["total_ht"] == Decimal("440.00")
    assert expected["total_tva"] == Decimal("38.00") + Decimal("20.00")
    assert expected["taux_tva"] == Decimal("10") and expected["nb_lignes"] == 3
    tie = g.Spec("CII_D16B_INVOICE", "T-2", "2025-01-01", "EUR", [
        g.Line(Decimal("1"), Decimal("100.00"), Decimal("5.5")), g.Line(Decimal("1"), Decimal("100.00"), Decimal("20"))])
    assert g.expected_features(tie)["taux_tva"] == Decimal("20")  # égalité : taux le plus élevé
    aife = g.Spec("AIFE_BASE_UBL_INVOICE", "T-3", "2025-01-01", "EUR", [g.Line(Decimal("3"), Decimal("10"), Decimal("20"))])
    assert g.expected_features(aife)["nb_lignes"] == 0


def test_expected_outcome_follows_the_declared_composition():
    covered = {p: g.covered_rules(p) for p in V1}
    assert "BR-CO-14" in covered["EN16931_CORE_UBL_INVOICE"] and "BR-CO-14" in covered["CII_D16B_INVOICE"]
    assert "BR-CO-14" not in covered["EN16931_CORE_UBL_CREDITNOTE"]
    assert {"G1.24", "G1.12", "BR-S-9"} <= covered["AIFE_BASE_UBL_INVOICE"]
    assert g._rule_name("EN16931-INV.BR-CO-14") == "BR-CO-14" and g._rule_name("G1.24") == "G1.24"
    assert g._rule_name("PEPPOL-INV.PEPPOL-EN16931-R007") == "PEPPOL-EN16931-R007"
    line = lambda rate: [g.Line(Decimal("1"), Decimal("100"), Decimal(rate))]
    spec = lambda profile, rate="20": g.Spec(profile, "X", "2025-01-01", "EUR", line(rate))
    assert g.expected_outcome(spec("EN16931_CORE_UBL_CREDITNOTE"), "ANOMALIE_INJECTEE", "TVA_INCOHERENTE") == \
        ("COMPLIANT", frozenset())
    assert g.expected_outcome(spec("EN16931_CORE_UBL_INVOICE"), "ANOMALIE_INJECTEE", "TVA_INCOHERENTE") == \
        ("NON_COMPLIANT", frozenset({"BR-CO-14"}))
    assert g.expected_outcome(spec("AIFE_BASE_UBL_INVOICE"), "VIOLATION_INJECTEE", g.BANAL_VIOLATION) == \
        ("NON_COMPLIANT", frozenset({"BR-S-9"}))
    assert g.expected_outcome(spec("AIFE_BASE_UBL_INVOICE", "7"), "ANOMALIE_INJECTEE", "TAUX_RARE_COHERENT")[0] \
        == "COMPLIANT"
    assert g.expected_outcome(spec("AIFE_BASE_UBL_INVOICE", "33"), "ANOMALIE_INJECTEE", "TAUX_RARE_COHERENT") == \
        ("NON_COMPLIANT", frozenset({"G1.24"}))


def test_banal_violation_exceeds_the_normative_tolerance():
    base = g.normal_spec(random.Random(5), "EN16931_CORE_UBL_INVOICE", 1)
    for seed in range(20):
        spec = g.banal_violation_spec(random.Random(seed), base)
        assert Decimal("2") <= spec.subtotal_offset <= Decimal("5")
        assert spec.total_tva_true == base.total_tva_true + spec.subtotal_offset  # total = Σ ventilations


def test_qualification_detects_a_discrepancy(tmp_path):
    docs = g.generate_documents(42, tmp_path / "x", SMALL)
    doc = next(d for d in docs if d["method"] == "NORMAL" and d["spec"].profile_id == "CII_D16B_INVOICE")
    report, record, reason = g.evaluate_document(doc["path"], None, tmp_path / "r")
    assert reason is None and g.qualify_generated(doc, report, record) == []
    from dataclasses import replace
    wrong = replace(record, total_ht=record.total_ht + 1, ratio_tva_ht=record.total_tva / (record.total_ht + 1))
    assert any("total_ht" in i for i in g.qualify_generated(doc, report, wrong))
    assert any("conformité" in i for i in g.qualify_generated(doc, dict(report, compliance_status="NON_COMPLIANT"),
                                                               record))


def _row(**values):
    base = {"doc_id": "d", "family_id": "f", "origin": "SYNTHETIQUE_GENERE", "label_anomalie": 0, "split": "train",
            "source_document_sha256": "s", "syntax": "UBL", "document_type": "Invoice", "total_ht": "10",
            "total_tva": "2", "taux_tva": "20", "ratio_tva_ht": "0.2", "nb_lignes": 1,
            "ecart_tva_ventilations_ht": "0", "nb_ventilations_tva": 1}
    return {**base, **values}


def test_validate_dataset_rejects_leakage_and_misplaced_labels():
    flows = [_row(doc_id="u", source_document_sha256="u", syntax="UBL", document_type="CreditNote", family_id="u",
                  total_ht="11"),
             _row(doc_id="c", source_document_sha256="c", syntax="CII", family_id="c", total_ht="12")]
    assert g.validate_dataset([_row()] + flows) == []
    shared = [_row(), _row(doc_id="d2", source_document_sha256="s2", split="test", total_ht="13")] + flows
    assert any("famille" in i for i in g.validate_dataset(shared))
    same_values = [_row(), _row(doc_id="d2", family_id="g", source_document_sha256="s2", split="test")] + flows
    assert any("mêmes valeurs" in i for i in g.validate_dataset(same_values))
    label = [_row(origin="OFFICIEL")] + flows
    assert any("étiquette" in i for i in g.validate_dataset(label))
    assert any("flux absent" in i for i in g.validate_dataset([_row()]))
    assert any("dupliqué" in i for i in g.validate_dataset([_row(), _row(family_id="f", total_ht="14")] + flows))


def test_merge_families_links_copies_values_and_document_numbers():
    rows = [_row(doc_id="a", family_id="F-a", source_document_sha256="1", total_ht="10"),
            _row(doc_id="b", family_id="F-b", source_document_sha256="2", total_ht="10"),   # mêmes valeurs
            _row(doc_id="c", family_id="P-c", source_document_sha256="3", total_ht="30"),
            _row(doc_id="d", family_id="P-d", source_document_sha256="4", total_ht="40"),   # même numéro que c
            _row(doc_id="e", family_id="P-e", source_document_sha256="5", total_ht="50")]
    g.merge_families(rows, {"c": "dossier|N1", "d": "dossier|N1", "e": "dossier|N2"})
    families = {r["doc_id"]: r["family_id"] for r in rows}
    assert families["a"] == families["b"] == "F-a"
    assert families["c"] == families["d"] == "P-c" and families["e"] == "P-e"


def test_corpus_origin_and_licences():
    cii = ROOT / "tests" / "manual_validation" / "CII_D16B_INVOICE" / "01_valides"
    assert g.corpus_origin(cii / "cii_cen_CII_example1.xml") == ("OFFICIEL", g.LICENCE_CEN)
    assert g.corpus_origin(cii.parent / "02_erreurs_simples" / "cii_mutation_x.xml") == \
        ("MUTATION_CONTROLEE", g.LICENCE_CEN)
    assert g.corpus_origin(ROOT / "data" / "real_cases" / "peppol" / "valid" / "base-example.xml") == \
        ("OFFICIEL", g.LICENCE_PEPPOL)
    assert g.corpus_origin(cii / "cii_valide_reference.xml") == ("FIXTURE_PROJET", g.LICENCE_PROJECT)


def test_allowances_and_foreign_currency_are_rendered(tmp_path):
    from lxml import etree
    spec = g.Spec("PEPPOL_BIS_UBL_INVOICE", "T-4", "2025-01-01", "USD",
                  [g.Line(Decimal("1"), Decimal("100.00"), Decimal("20"))],
                  allowances=[g.AllowanceCharge(False, Decimal("5.00"), "S", Decimal("20")),
                              g.AllowanceCharge(True, Decimal("7.00"), "S", Decimal("20"))])
    root = etree.fromstring(g.render(spec))
    assert root.findtext("cbc:TaxCurrencyCode", namespaces=g.NS) == "EUR"
    assert len(root.findall("cac:AllowanceCharge", g.NS)) == 2
    assert root.findtext("cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", namespaces=g.NS) == "102.00"
    eur = root.xpath("cac:TaxTotal/cbc:TaxAmount[@currencyID='EUR']", namespaces=g.NS)
    assert [e.text for e in eur] == [str((Decimal("20.40") * g.SYNTHETIC_FX_TO_EUR).quantize(g.CENT))]
    cii = etree.fromstring(g.render(g.Spec("CII_D16B_INVOICE", "T-5", "2025-01-01", "USD", spec.lines,
                                           allowances=spec.allowances)))
    path = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/"
    assert cii.findtext(path + "ram:TaxCurrencyCode", namespaces=g.NS) == "EUR"
    assert len(cii.findall(path + "ram:SpecifiedTradeAllowanceCharge", g.NS)) == 2
    aife = etree.fromstring(g.render(g.Spec("AIFE_BASE_UBL_INVOICE", "T-6", "2025-01-01", "USD", spec.lines)))
    assert aife.find("cbc:TaxCurrencyCode", g.NS) is None  # en commentaire dans le XSD AIFE BASE
    assert aife.xpath("cac:TaxTotal/cbc:TaxAmount[@currencyID='EUR']", namespaces=g.NS)


def test_aife_half_cent_ties_are_avoided_and_others_kept():
    docs = g.plan_documents(g.SEED, g.DEFAULT_CONFIG)
    assert not any(g.has_half_cent_tie(d["spec"]) for d in docs if d["spec"].profile_id == "AIFE_BASE_UBL_INVOICE")
    assert any(g.has_half_cent_tie(d["spec"]) for d in docs if d["spec"].profile_id != "AIFE_BASE_UBL_INVOICE")
    spec = g.Spec("AIFE_BASE_UBL_INVOICE", "T", "2025-01-01", "EUR",
                  [g.Line(Decimal("1"), Decimal("2751.55"), Decimal("10"))])
    assert g.has_half_cent_tie(spec)
    g.avoid_half_cent_ties(spec)
    assert not g.has_half_cent_tie(spec) and spec.lines[0].price == Decimal("2751.56")


def test_crispdm_notebook_was_executed_on_the_delivered_dataset(manifest):
    import nbformat  # dépendance du notebook, présente dans le venv du projet (pas de skip)
    path = ROOT / "ml" / "notebooks" / "edi_anomaly_detection_crispdm.ipynb"
    nb = nbformat.read(str(path), as_version=4)
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert [c.execution_count for c in code] == list(range(1, len(code) + 1))  # noyau propre, dans l'ordre
    outputs = [o for c in code for o in c.get("outputs", [])]
    assert not [o for o in outputs if o.get("output_type") == "error"]
    text = "".join(o.get("text", "") for o in outputs if o.get("output_type") == "stream")
    assert f"dataset     {manifest['dataset_version']} {manifest['files']['dataset.csv']}" in text
    assert "chaîne d'intégrité vérifiée" in text and "synthèse conforme aux résultats publiés" in text
    markdown = "\n".join(c.source for c in nb.cells if c.cell_type == "markdown")
    for heading in ("## 1. Compréhension métier", "## 2. Compréhension des données", "## 3. Préparation des données",
                    "## 4. Modélisation", "## 5. Évaluation", "## 6. Déploiement et suivi", "## Conclusion",
                    "## Bibliographie"):
        assert heading in markdown, heading
    for internal in ("R24", "R25", "R26", "R27", "R28", "R30", "WP09", "WP10", "workpack"):
        assert internal not in markdown, internal  # aucun identifiant de pilotage dans le récit
    assert "Commentaire à compléter" not in markdown
    assert sum("image/png" in o.get("data", {}) for o in outputs) >= 9


def test_aife_expectations_use_the_historical_service_composition():
    # Le générateur valide les factures AIFE par le service historique (`_context`) : sa
    # référence de conformité doit rester alignée sur la composition déclarée du profil.
    from profiles.registry import get_profile
    from rules.ruleset_registry import get_ruleset
    assert get_profile("AIFE_BASE_UBL_INVOICE").declared_rulesets == ("AIFE_BASE_INVOICE_V3_19",)
    assert g.covered_rules("AIFE_BASE_UBL_INVOICE") == frozenset(
        g._rule_name(i) for i in get_ruleset("AIFE_BASE_INVOICE_V3_19").implementation_ids)
    assert len(g.covered_rules("AIFE_BASE_UBL_INVOICE")) == 19


def test_at_least_5000_admissible_observations_and_reserved_templates(rows, manifest):
    admissible = [r for r in rows if r["currency"] == "EUR"]
    assert len(admissible) >= 5000 and manifest["counts"]["admissible_in_domain"] == len(admissible)
    assert len({tuple(r[n] for n in FEATURE_NAMES) for r in admissible}) == \
        manifest["counts"]["distinct_feature_vectors_in_domain"]
    for profile in V1:
        assert sum(1 for r in admissible if r["profile_id"] == profile) >= 800, profile
        pools = g.TEMPLATE_POOLS[profile]
        assert not set(pools["dev"]) & set(pools["holdout"]), profile
    held = [r for r in rows if r["evaluation_subset"]]
    assert {r["split"] for r in held} == {"test"} and {r["evaluation_subset"] for r in held} == set(g.HOLDOUT_SUBSETS)
    dev_templates = {r["template_id"] for r in rows if r["split"] != "test" and r["template_id"]}
    assert not dev_templates & {r["template_id"] for r in held}  # gabarits du test jamais vus en développement
    for profile in V1:
        assert {r["evaluation_subset"] for r in held if r["profile_id"] == profile} == set(g.HOLDOUT_SUBSETS)
