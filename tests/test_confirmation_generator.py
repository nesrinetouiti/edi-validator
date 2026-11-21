"""Second générateur (confirmation v2) : déterminisme, indépendance déclarée, définitions des anomalies
inchangées, règle de rejet des vecteurs déjà vus en développement."""
from __future__ import annotations

from decimal import Decimal

from ml import confirmation_generator as cg
from ml import data_generator as g


def _plan(**kw):
    return cg.plan(n_normal=4, per_kind=2, n_banal=1, dev_vectors=kw.pop("dev_vectors", set()), **kw)


def test_plan_is_deterministic_and_uses_only_reserved_templates():
    a, b = _plan(), _plan()
    assert [(d["spec"].number, d["kind"], g.expected_features(d["spec"])) for d in a] == \
        [(d["spec"].number, d["kind"], g.expected_features(d["spec"])) for d in b]
    for doc in a:
        assert doc["spec"].template in g.TEMPLATE_POOLS[doc["spec"].profile_id]["holdout"]
        assert doc["spec"].number.startswith("CF2-") and doc["spec"].subset == "confirmation"
    assert len({d["family_id"] for d in a}) == len(a)  # un document par famille, aucune paire dérivée
    assert len({(d["spec"].profile_id, d["spec"].number) for d in a}) == len(a)


def test_anomaly_definitions_match_the_dataset_labels():
    docs = cg.plan(n_normal=1, per_kind=12, n_banal=2, dev_vectors=set())
    for doc in docs:
        spec, kind = doc["spec"], doc["kind"]
        assert doc["label"] == (1 if doc["method"] == "ANOMALIE_INJECTEE" else 0)
        if kind in ("TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA"):
            assert Decimal("0.2") <= spec.tax_factor <= Decimal("0.45") or Decimal("1.8") <= spec.tax_factor <= Decimal("3.0")
        else:
            assert spec.tax_factor == 1
        if kind == "TAUX_RARE_COHERENT":
            rare = set(g.RARE_RATES[g.PROFILE_REGION[spec.profile_id]])
            assert {l.rate for l in spec.lines if l.category == "S"} <= rare
        if kind == "LIGNES_TRES_NOMBREUSES":
            assert 120 <= len(spec.lines) <= 220 and g.LINE_LEVEL[spec.profile_id]
        if kind == g.BANAL_VIOLATION:
            assert 2 <= spec.subtotal_offset <= 5 and doc["label"] == 0
    kinds_aife = {d["kind"] for d in docs if d["spec"].profile_id == "AIFE_BASE_UBL_INVOICE"}
    assert "LIGNES_TRES_NOMBREUSES" not in kinds_aife  # pas de niveau ligne pour AIFE BASE


def test_normal_documents_follow_their_own_laws():
    docs = cg.plan(n_normal=120, per_kind=0, n_banal=0, dev_vectors=set())
    lines = [len(d["spec"].lines) for d in docs]
    assert min(lines) >= 1 and max(lines) <= 33  # 30 lignes taxées + 3 exonérées au plus
    assert all(l.price >= g.CENT and l.quantity > 0 for d in docs for l in d["spec"].lines)
    groups = [len({(l.category, l.rate) for l in d["spec"].lines if l.category == "S"}) for d in docs]
    assert set(groups) <= {1, 2, 3} and 1 in groups and 2 in groups
    assert all(a.amount > 0 for d in docs for a in d["spec"].allowances)


def test_documents_identical_to_development_are_redrawn():
    first = _plan()[0]
    redrawn = _plan(dev_vectors={cg._vector(g.expected_features(first["spec"]))})
    assert redrawn[0]["rejected_before"] >= 1
    assert cg._vector(g.expected_features(redrawn[0]["spec"])) != cg._vector(g.expected_features(first["spec"]))
