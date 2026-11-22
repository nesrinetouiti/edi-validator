"""R27 — explications par z-score : calcul, frontières, écart type nul, tri, messages,
statistiques issues du train seul et absence d'effet sur la conformité."""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

from ml import feature_analyzer as fa
from ml import trainer
from ml.models import FEATURE_NAMES, FeatureRecord, feature_schema_sha256

ROOT = Path(__file__).resolve().parent.parent
SHIPPED_STATS = ROOT / "ml" / "artifacts" / "feature_stats.json"


def _stats(**overrides):
    features = {"total_ht": {"mean": 1000.0, "std": 100.0}, "total_tva": {"mean": 200.0, "std": 20.0},
                "taux_tva": {"mean": 20.0, "std": 0.0}, "ratio_tva_ht": {"mean": 0.2, "std": 0.05},
                "nb_lignes": {"mean": 4.0, "std": 2.0},
                # Schéma v2 : écart toujours nul dans une référence cohérente (sans variance), une ou deux ventilations.
                "ecart_tva_ventilations_ht": {"mean": 0.0, "std": 0.0}, "nb_ventilations_tva": {"mean": 1.0, "std": 0.5}}
    features.update(overrides)
    return {"features": features, "dataset_sha256": "d" * 64, "feature_schema_sha256": feature_schema_sha256(),
            "domain": {"currency": "EUR"}}


def _record(ht="1000", tva="200", rate="20", lines=4, currency="EUR"):
    ht_d, tva_d = Decimal(ht), Decimal(tva)
    return FeatureRecord(ht_d, tva_d, Decimal(rate), tva_d / ht_d, lines, Decimal("0"), 1, "XML", "UBL", "Invoice",
                         "EN16931_CORE_UBL_INVOICE", "a" * 64, currency)


def _item(result, name):
    return next(i for i in result.items if i.feature == name)


def test_zscore():
    result = fa.analyze_features(_record(ht="1250", tva="150", lines=1), _stats())
    assert _item(result, "total_ht").z_score == pytest.approx(2.5, abs=1e-9)
    assert _item(result, "total_tva").z_score == pytest.approx(-2.5, abs=1e-9)
    assert _item(result, "ratio_tva_ht").z_score == pytest.approx((0.12 - 0.2) / 0.05, abs=1e-9)
    assert _item(result, "nb_lignes").z_score == pytest.approx(-1.5, abs=1e-9)
    assert _item(result, "total_ht").level == "ATYPIQUE" and _item(result, "total_tva").level == "ATYPIQUE"


def test_threshold_boundaries():
    assert fa.level_for(2.0) == "NORMAL" and fa.level_for(-2.0) == "NORMAL"
    assert fa.level_for(2.0 + 5e-10) == "NORMAL"            # dans la tolérance
    assert fa.level_for(2.0 + 2e-9) == "ATYPIQUE" and fa.level_for(-2.0 - 2e-9) == "ATYPIQUE"
    assert fa.level_for(3.0) == "ATYPIQUE" and fa.level_for(3.0 + 5e-10) == "ATYPIQUE"
    assert fa.level_for(3.0 + 2e-9) == "TRES_ATYPIQUE" and fa.level_for(-3.5) == "TRES_ATYPIQUE"
    exact = fa.analyze_features(_record(ht="1200"), _stats())  # z = 2 exactement
    assert _item(exact, "total_ht").level == "NORMAL"


def test_zero_std():
    result = fa.analyze_features(_record(rate="5.5"), _stats())
    rate = _item(result, "taux_tva")
    assert rate.level == "NON_VARIANT" and rate.z_score is None  # aucun zéro inventé, aucune division
    assert [i.feature for i in result.items[-2:]] == ["taux_tva", "ecart_tva_ventilations_ht"]  # sans variance, en fin
    with pytest.raises(ValueError):
        fa.FeatureAnalysisItem("taux_tva", 1.0, 1.0, 0.0, 0.0, "NON_VARIANT", "x", False)


def test_sorting():
    result = fa.analyze_features(_record(ht="1400", tva="210", lines=11), _stats())
    zs = [abs(i.z_score) for i in result.items if i.z_score is not None]
    assert zs == sorted(zs, reverse=True)
    # z : total_ht (1400 − 1000) / 100 = 4 ; nb_lignes (11 − 4) / 2 = 3,5 ; ratio (0,15 − 0,2) / 0,05 = −1 ;
    # total_tva (210 − 200) / 20 = 0,5 ; nb_ventilations_tva (1 − 1) / 0,5 = 0 ; taux et écart sans variance
    # en dernier, dans l'ordre contractuel.
    assert [i.feature for i in result.items] == ["total_ht", "nb_lignes", "ratio_tva_ht", "total_tva",
                                                 "nb_ventilations_tva", "taux_tva", "ecart_tva_ventilations_ht"]
    assert result.suspect_features == tuple(i.feature for i in result.items if i.level in fa.SUSPECT_LEVELS)


def test_messages_are_deterministic_and_never_normative():
    result = fa.analyze_features(_record(ht="1400", tva="210", lines=11), _stats())
    again = fa.analyze_features(_record(ht="1400", tva="210", lines=11), _stats())
    assert result == again
    very = _item(result, "nb_lignes")
    assert very.level == "TRES_ATYPIQUE"
    assert very.interpretation.startswith("Nombre de lignes : valeur nettement supérieure")
    assert "z = 3,50" in very.interpretation
    assert "ni une erreur constatée ni une obligation fiscale" in very.interpretation
    low = _item(fa.analyze_features(_record(tva="100"), _stats()), "total_tva")  # z = (100 − 200) / 20 = −5
    assert low.level == "TRES_ATYPIQUE" and low.interpretation.startswith("Total de TVA : valeur nettement inférieure")
    assert "z = −5,00" in low.interpretation
    mild = _item(fa.analyze_features(_record(ht="1250"), _stats()), "total_ht")  # z = 2,5
    assert mild.level == "ATYPIQUE" and "valeur supérieure" in mild.interpretation and "nettement" not in mild.interpretation
    normal = fa.analyze_features(_record(), _stats())
    assert _item(normal, "total_ht").interpretation == "Total hors TVA : dans la plage habituelle du jeu de référence (z = 0,00)."
    for item in result.items + normal.items:
        text = item.interpretation.lower()
        assert "moyenne" not in text and "remplacer" not in text and "rejet" not in text
    public = result.to_public_dict()
    assert public["status"] == "indicatif" and public["limits"] == fa.LIMITS
    assert json.loads(json.dumps(public)) == public


def test_missing_feature_and_typed_errors():
    stats = _stats()
    del stats["features"]["nb_lignes"]
    with pytest.raises(fa.FeatureAnalysisError) as missing:
        fa.analyze_features(_record(), stats)
    assert missing.value.reason == "STATS_INCOMPLETE"
    with pytest.raises(fa.FeatureAnalysisError) as negative:
        fa.analyze_features(_record(), _stats(total_ht={"mean": 1.0, "std": -1.0}))
    assert negative.value.reason == "STATS_INCOMPLETE"
    with pytest.raises(fa.FeatureAnalysisError) as schema:
        fa.analyze_features(_record(), dict(_stats(), feature_schema_sha256="0" * 64))
    assert schema.value.reason == "FEATURE_SCHEMA_MISMATCH"
    with pytest.raises(fa.FeatureAnalysisError) as none:
        fa.analyze_features(None, _stats())
    assert none.value.reason == "FEATURES_UNAVAILABLE"
    with pytest.raises(fa.FeatureAnalysisError) as domain:
        fa.analyze_features(_record(currency="USD"), _stats())
    assert domain.value.reason == "OUT_OF_DOMAIN_CURRENCY"
    with pytest.raises(fa.FeatureAnalysisError) as unreadable:
        fa.load_stats(Path("absent.json"))
    assert unreadable.value.reason == "STATS_UNAVAILABLE"


def test_no_compliance_change():
    from pipeline.validator import validate_document
    import tempfile
    path = ROOT / "tests" / "manual_validation" / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml"
    out = tempfile.mkdtemp()
    report = validate_document(str(path), output_dir=out).report
    frozen = copy.deepcopy({k: v for k, v in report.items() if k != "_filepath"})
    from ml.feature_extractor import extract_document_features
    record = extract_document_features(str(path), report)
    result = fa.analyze_features(record, fa.load_stats(SHIPPED_STATS))
    assert {k: v for k, v in report.items() if k != "_filepath"} == frozen
    assert not {"compliance_status", "statut", "code_statut", "erreurs"} & set(result.to_public_dict())


def test_shipped_stats_come_from_the_train_reference_population_only():
    """Avant le 22/11/2026 : référence = population d'entraînement de l'Isolation Forest v5 (`tout_le_train`,
    anomalies comprises), égale au comparateur z-score de R26. Après l'adoption du Random Forest : référence nommée
    `zscore_reference` = `etiquette_0` (normaux du développement), distincte de la population d'entraînement du
    classifieur, empreintée au manifeste."""
    stats = fa.load_stats(SHIPPED_STATS)
    dataset = ROOT / "ml" / "data" / "dataset.csv"
    assert stats["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    rows = trainer.load_rows(dataset)
    manifest = json.loads((ROOT / "ml" / "artifacts" / "model_manifest.json").read_text(encoding="utf-8"))
    ref = manifest["zscore_reference"]
    assert stats["population"] == ref["population"] == fa.ZSCORE_REFERENCE == fa.model_population() == "etiquette_0"
    assert ref["distinct_from_training_population"] is True and manifest["training_population"]["positives"] > 0
    assert hashlib.sha256(SHIPPED_STATS.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == ref["stats_sha256"]
    reference = trainer.reference_population(rows, stats["population"])
    assert len(reference) == ref["rows"] and all(r["label_anomalie"] == "0" for r in reference)
    assert all(r["split"] in ("train", "validation") for r in reference)  # jamais le test ni une confirmation
    expected = fa.compute_reference_stats(reference, stats["dataset_sha256"], stats["population"])
    for name in FEATURE_NAMES:
        assert stats["features"][name]["mean"] == pytest.approx(expected["features"][name]["mean"], rel=1e-12)
        assert stats["features"][name]["std"] == pytest.approx(expected["features"][name]["std"], rel=1e-12)
        assert stats["features"][name]["n"] == len(reference)
    everything = fa.compute_reference_stats([r for r in rows if r["currency"] == "EUR"], "x")
    assert everything["features"]["total_ht"]["mean"] != stats["features"]["total_ht"]["mean"]  # pas de fuite
    with_anomalies = fa.compute_reference_stats(trainer.reference_population(rows, "tout_le_train"), "x", "tout_le_train")
    assert with_anomalies["features"]["total_ht"]["std"] > stats["features"]["total_ht"]["std"]  # dispersion élargie
    assert stats["features"]["ecart_tva_ventilations_ht"]["std"] == 0.0  # normaux cohérents : référence constante


def test_constant_reference_reports_a_different_value_without_inventing_a_z_score():
    gap = fa.analyze_features(_record(), _stats())
    same = _item(gap, "ecart_tva_ventilations_ht")
    assert same.level == "NON_VARIANT" and same.z_score is None and same.differs_from_constant is False
    assert "égale à la valeur constante" in same.interpretation
    from decimal import Decimal
    from ml.models import FeatureRecord
    rec = FeatureRecord(Decimal("1000"), Decimal("210"), Decimal("20"), Decimal("0.21"), 4, Decimal("0.01"), 1, "XML",
                        "UBL", "Invoice", "EN16931_CORE_UBL_INVOICE", "a" * 64, "EUR")
    result = fa.analyze_features(rec, _stats())
    item = _item(result, "ecart_tva_ventilations_ht")
    assert item.level == "NON_VARIANT" and item.z_score is None and item.differs_from_constant is True
    assert "différente de la valeur constante" in item.interpretation and "aucun écart" not in item.interpretation
    assert "ecart_tva_ventilations_ht" in result.to_public_dict()["features_differing_from_constant"]
    assert "ecart_tva_ventilations_ht" not in result.suspect_features  # aucun niveau en écarts types inventé
    with pytest.raises(ValueError):
        fa.FeatureAnalysisItem("taux_tva", 1.0, 1.0, 0.0, None, "NON_VARIANT", "x")  # comparaison à la constante requise
    assert "seulement lorsqu'il existe un seul total de TVA" in fa.LIMITS


def test_notebook_presents_the_explanations():
    import nbformat
    nb = nbformat.read(str(ROOT / "ml" / "notebooks" / "edi_anomaly_detection_crispdm.ipynb"), as_version=4)
    code = [c for c in nb.cells if c.cell_type == "code"]
    assert [c.execution_count for c in code] == list(range(1, len(code) + 1))
    text = "".join(o.get("text", "") for c in code for o in c.get("outputs", []) if o.get("output_type") == "stream")
    assert "ni une erreur constatée ni une obligation fiscale" in text
    assert not [o for c in code for o in c.get("outputs", []) if o.get("output_type") == "error"]
    markdown = "\n".join(c.source for c in nb.cells if c.cell_type == "markdown")
    assert "### Explications par caractéristique" in markdown and "Commentaire à compléter" not in markdown
    assert any("feature_analyzer.load_stats" in c.source and "len(reference)" in c.source for c in code)


def test_build_stats_reproduces_the_shipped_file(tmp_path):
    rebuilt = fa.build_stats(ROOT / "ml" / "data" / "dataset.csv", tmp_path / "stats.json")
    shipped = json.loads(SHIPPED_STATS.read_text(encoding="utf-8"))
    assert rebuilt == shipped
    assert (tmp_path / "stats.json").read_bytes() == SHIPPED_STATS.read_bytes().replace(b"\r\n", b"\n")


def test_stats_population_is_validated(tmp_path):
    with pytest.raises(fa.FeatureAnalysisError, match="POPULATION_UNKNOWN"):
        fa.compute_reference_stats([{n: 1 for n in FEATURE_NAMES}], "x", "inventee")
    bad = tmp_path / "manifest.json"
    bad.write_text(json.dumps({"reference_population": {"population": "inventee"}}), encoding="utf-8")
    with pytest.raises(fa.FeatureAnalysisError, match="POPULATION_UNKNOWN"):
        fa.model_population(bad)
    with pytest.raises(fa.FeatureAnalysisError, match="MODEL_MANIFEST_UNAVAILABLE"):
        fa.model_population(tmp_path / "absent.json")
    stats = fa.compute_reference_stats([{n: 1 for n in FEATURE_NAMES}, {n: 3 for n in FEATURE_NAMES}], "x",
                                       "tout_le_train")
    assert stats["population"] == "tout_le_train" and stats["features"]["total_ht"]["std"] == 1.0
