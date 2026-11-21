"""R21 — clôture déterministe V1 : matrice des 14 profils et des 3 outcomes.

Ces tests rejouent les routes réelles de l'orchestrateur unique sur les documents
du projet : six cibles V1, huit profils reportés, trois outcomes inconnus, routes
croisées, pannes techniques et invariants du rapport sur tout le corpus manuel.

Les attendus sont écrits à la main dans ce fichier (tables relues une à une) ou
proviennent des catalogues manuels déjà qualifiés ; aucun n'est produit en
exécutant le code qu'il vérifie. Le succès de ces tests n'est pas une preuve de
conformité exhaustive EN 16931 ou Peppol : il prouve le routage, les niveaux
réellement atteints et la fidélité des rapports.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import rules.dispatcher as dispatcher
from pipeline.parser_resolver import (
    PARSER_BINDINGS,
    PARSER_ID_CII_INVOICE,
    PARSER_ID_UBL_CREDITNOTE,
    PARSER_ID_UBL_INVOICE,
    PARSER_ID_UBL_INVOICE_EN16931,
)
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document
from profiles.registry import list_profiles
from profiles.resolution_context import ValidationTargetContext
from rules.ruleset_registry import get_ruleset

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "tests" / "manual_validation"
FIXTURES = ROOT / "tests" / "fixtures"

AIFE = "AIFE_BASE_UBL_INVOICE"
EN_INV = "EN16931_CORE_UBL_INVOICE"
EN_CN = "EN16931_CORE_UBL_CREDITNOTE"
PEP_INV = "PEPPOL_BIS_UBL_INVOICE"
PEP_CN = "PEPPOL_BIS_UBL_CREDITNOTE"
CII = "CII_D16B_INVOICE"
V1_TARGETS = (AIFE, EN_INV, EN_CN, PEP_INV, PEP_CN, CII)
DEFERRED = (
    "AIFE_BASE_UBL_CREDITNOTE", "AIFE_FULL_UBL_INVOICE", "AIFE_FULL_UBL_CREDITNOTE",
    "OASIS_UBL_INVOICE", "OASIS_UBL_CREDITNOTE", "FACTURX_CII",
    "UBL_GENERIC_INVOICE", "UBL_GENERIC_CREDITNOTE",
)
OUTCOMES = ("UNKNOWN_UBL_PROFILE", "UNKNOWN_CII_PROFILE", "UNKNOWN_PROFILE")

REFERENCE_DOCS = {
    AIFE: ROOT / "data" / "valid" / "ubl_valide_complet.xml",
    EN_INV: MANUAL / EN_INV / "01_valides" / "inv_en16931_valide.xml",
    EN_CN: MANUAL / EN_CN / "01_valides" / "cn_en16931_valide.xml",
    PEP_INV: MANUAL / PEP_INV / "01_valides" / "pep_valide_processus_01.xml",
    PEP_CN: MANUAL / PEP_CN / "01_valides" / "cnp_valide_billing_01.xml",
    CII: MANUAL / CII / "01_valides" / "cii_valide_reference.xml",
}

# Les 19 règles historiques AIFE dans l'ordre runtime (guide §9.1).
AIFE_19 = (
    "BR-1", "BR-2", "BR-3", "BR-5", "BR-S-9", "G1.01", "G1.05", "G1.07", "G1.09", "G1.10",
    "G1.14", "G1.24", "G1.36", "G2.01", "G2.31", "G1.12", "G1.15", "G1.16", "G6.25",
)

# Registre : (syntaxe, type, rulesets déclarés, statut, niveau maximal déclaré).
REGISTRY_TABLE = {
    AIFE: ("UBL", "INVOICE", ("AIFE_BASE_INVOICE_V3_19",), "PARTIALLY_SUPPORTED", "FULL_PIPELINE"),
    EN_INV: ("UBL", "INVOICE", ("EN16931_CORE_INVOICE",), "PARTIALLY_SUPPORTED", "SEMANTIC_RULES"),
    EN_CN: ("UBL", "CREDIT_NOTE", ("EN16931_CORE_CREDITNOTE",), "PARTIALLY_SUPPORTED", "SEMANTIC_RULES"),
    PEP_INV: ("UBL", "INVOICE", ("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"), "PARTIALLY_SUPPORTED", "SEMANTIC_RULES"),
    PEP_CN: ("UBL", "CREDIT_NOTE", ("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"), "PARTIALLY_SUPPORTED", "SEMANTIC_RULES"),
    CII: ("CII", "INVOICE", ("EN16931_CORE_CII_INVOICE", "CII_D16B_INVOICE"), "PARTIALLY_SUPPORTED", "SEMANTIC_RULES"),
}

# Rulesets réellement exécutés et nombre d'implémentations appelées par document.
# CII_D16B_INVOICE est déclaré mais vide et désactivé (R18, lot 1) : jamais exécuté.
EXECUTED = {
    AIFE: (("AIFE_BASE_INVOICE_V3_19",), 19),
    EN_INV: (("EN16931_CORE_INVOICE",), 38),
    EN_CN: (("EN16931_CORE_CREDITNOTE",), 30),
    PEP_INV: (("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"), 38 + 40),
    PEP_CN: (("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"), 30 + 27),
    CII: (("EN16931_CORE_CII_INVOICE",), 74),
}

# Rapport attendu pour le document de référence valide de chaque cible :
# (document_type, syntax, syntax_version, xsd_used, validation_level).
REFERENCE_EXPECTED = {
    AIFE: ("Invoice", "UBL", "UBL_2_1", "F1BASE_UBL-invoice-2.1.xsd", "FULL_PIPELINE"),
    EN_INV: ("Invoice", "UBL", "UBL_2_1", "UBL-Invoice-2.1.xsd", "SEMANTIC_RULES"),
    EN_CN: ("CreditNote", "UBL", "UBL_2_1", "UBL-CreditNote-2.1.xsd", "SEMANTIC_RULES"),
    PEP_INV: ("Invoice", "UBL", "UBL_2_1", "UBL-Invoice-2.1.xsd", "SEMANTIC_RULES"),
    PEP_CN: ("CreditNote", "UBL", "UBL_2_1", "UBL-CreditNote-2.1.xsd", "SEMANTIC_RULES"),
    CII: ("Invoice", "CII", "CII_D16B", "CrossIndustryInvoice_100pD16B.xsd", "SEMANTIC_RULES"),
}

LEGACY_KEYS = frozenset({
    "_filepath", "code_statut", "compliance_status", "container_format", "date_validation",
    "document_type", "erreurs", "facture_id", "format_detecte", "interpretation_anomalie",
    "max_validation_level", "nb_erreurs", "processing_status", "profil", "profile_id",
    "profile_status", "ruleset_used", "score_anomalie", "sources_validation", "statut", "syntax",
    "syntax_version", "validation_level", "xsd_status", "xsd_used",
})
MULTIPROFILE_KEYS = LEGACY_KEYS | {"portee_validation"}

AUTO = "AUTO"
LEGACY = "LEGACY_AIFE_SERVICE"


def _context(name):
    if name == AUTO:
        return None
    if name == LEGACY:
        return LEGACY_AIFE_BASE_INVOICE_SERVICE
    return ValidationTargetContext(profile_id=name)


def _run(path, tmp_path, context=AUTO):
    return validate_document(str(path), output_dir=str(tmp_path), service_context=_context(context))


def _codes(report):
    return [e["code"] for e in report["erreurs"]]


# ---------------------------------------------------------------------------
# 1. Registre : 14 profils, 6 cibles, 8 reportés, 3 outcomes jamais enregistrés
# ---------------------------------------------------------------------------

def test_registry_matrix_fourteen_profiles_three_outcomes():
    profiles = {p.profile_id: p for p in list_profiles()}
    assert set(profiles) == set(V1_TARGETS) | set(DEFERRED)
    assert len(profiles) == 14
    for outcome in OUTCOMES + ("CII_D22B_INVOICE",):
        assert outcome not in profiles
    for profile_id, (syntax, doc_type, rulesets, status, max_level) in REGISTRY_TABLE.items():
        p = profiles[profile_id]
        assert (p.syntax.value, p.document_type.value, p.declared_rulesets,
                p.profile_status.value, p.max_validation_level.value) == (syntax, doc_type, rulesets, status, max_level)
    for profile_id in DEFERRED:
        assert profiles[profile_id].profile_status.value == "PLANNED"
    assert all(p.profile_status.value != "SUPPORTED" for p in profiles.values())


def test_declared_compositions_match_registered_rulesets():
    assert get_ruleset("AIFE_BASE_INVOICE_V3_19").implementation_ids == AIFE_19
    for profile_id, (rulesets, count) in EXECUTED.items():
        ids = [i for r in rulesets for i in get_ruleset(r).implementation_ids]
        assert len(ids) == count and len(set(ids)) == count
        assert all(get_ruleset(r).enabled for r in rulesets)
    disabled = get_ruleset("CII_D16B_INVOICE")
    assert disabled.enabled is False and disabled.implementation_ids == ()
    # Un profil reporté peut déclarer un socle EN 16931 partagé avec une cible V1,
    # mais aucun de ses rulesets propres ne contient d'implémentation.
    shared = {"EN16931_CORE_INVOICE", "EN16931_CORE_CREDITNOTE", "EN16931_CORE_CII_INVOICE"}
    for p in list_profiles():
        if p.profile_id in DEFERRED:
            own = [r for r in p.declared_rulesets if r not in shared]
            assert all(get_ruleset(r).implementation_ids == () for r in own), p.profile_id


# ---------------------------------------------------------------------------
# 2. Six routes positives de bout en bout
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("profile_id", V1_TARGETS)
def test_e2e_deterministic_flows(profile_id, tmp_path):
    context = LEGACY if profile_id == AIFE else profile_id
    result = _run(REFERENCE_DOCS[profile_id], tmp_path, context)
    report, trace = result.report, result.trace
    doc_type, syntax, version, xsd, level = REFERENCE_EXPECTED[profile_id]
    rulesets, count = EXECUTED[profile_id]
    assert report["profile_id"] == profile_id
    assert (report["document_type"], report["syntax"], report["syntax_version"]) == (doc_type, syntax, version)
    assert report["xsd_used"] == xsd and report["xsd_status"] == "PASSED"
    assert tuple(report["ruleset_used"]) == rulesets == trace.ruleset_used
    executed_ids = trace.rule_result.executed_implementation_ids
    assert executed_ids == tuple(i for r in rulesets for i in get_ruleset(r).implementation_ids)
    assert len(executed_ids) == count == len(set(executed_ids))
    assert report["validation_level"] == level
    assert (report["processing_status"], report["compliance_status"]) == ("COMPLETED", "COMPLIANT")
    assert (report["statut"], report["code_statut"], report["nb_erreurs"]) == ("ACCEPTEE", 250, 0)
    assert set(report) == (LEGACY_KEYS if profile_id == AIFE else MULTIPROFILE_KEYS)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}
    if profile_id != AIFE:
        scope = report["portee_validation"]
        assert scope["couverture"] == "PARTIELLE"
        assert scope["regles_appelees"] == count
        assert scope["regles_appelees"] == scope["regles_evaluees"] + scope["regles_non_evaluees"]
        assert scope["regles_en_violation"] == 0 and scope["violations"] == 0
        assert "n'a pas été établie" in scope["mention"]


def test_aife_legacy_service_keeps_its_nineteen_rules(tmp_path):
    result = _run(REFERENCE_DOCS[AIFE], tmp_path, LEGACY)
    assert result.trace.rule_result.executed_implementation_ids == AIFE_19
    assert result.report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
    assert "portee_validation" not in result.report


# ---------------------------------------------------------------------------
# 3. Routes croisées : sept contextes × six documents de référence
# ---------------------------------------------------------------------------

_EXEC = "EXEC"            # rulesets du profil exécutés, document conforme
_XSD_FAIL = "XSD_FAIL"    # XSD exécuté et en échec, aucune règle
_REFUSED = "REFUSED"      # refus contrôlé : ni XSD ni règle

# Matrice relue cellule par cellule. Le document AIFE porte les mêmes marqueurs
# que EN 16931 CORE (identification impossible par marqueurs) : la détection le
# reconnaît EN16931 et le XSD UBL 2.1 générique le refuse, sans règle exécutée.
# Le service historique AIFE accepte un document EN16931 (même marqueurs) et le
# contrôle avec le XSD AIFE, qui le refuse ; il refuse un avoir (type
# documentaire), un document Peppol (autre profil reconnu) et un CII (format).
CROSS = {
    # document: {contexte: (profile_id du rapport, résultat, processing_status)}
    AIFE: {AUTO: (EN_INV, _XSD_FAIL, "COMPLETED"), LEGACY: (AIFE, _EXEC, "COMPLETED"),
           EN_INV: (EN_INV, _XSD_FAIL, "COMPLETED"), EN_CN: (EN_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
           PEP_INV: (PEP_INV, _REFUSED, "UNSUPPORTED_PROFILE"), PEP_CN: (PEP_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
           CII: (CII, _REFUSED, "UNSUPPORTED_PROFILE")},
    EN_INV: {AUTO: (EN_INV, _EXEC, "COMPLETED"), LEGACY: (AIFE, _XSD_FAIL, "COMPLETED"),
             EN_INV: (EN_INV, _EXEC, "COMPLETED"), EN_CN: (EN_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
             PEP_INV: (PEP_INV, _REFUSED, "UNSUPPORTED_PROFILE"), PEP_CN: (PEP_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
             CII: (CII, _REFUSED, "UNSUPPORTED_PROFILE")},
    EN_CN: {AUTO: (EN_CN, _EXEC, "COMPLETED"), LEGACY: (None, _REFUSED, "UNKNOWN_PROFILE"),
            EN_INV: (EN_INV, _REFUSED, "UNSUPPORTED_PROFILE"), EN_CN: (EN_CN, _EXEC, "COMPLETED"),
            PEP_INV: (PEP_INV, _REFUSED, "UNSUPPORTED_PROFILE"), PEP_CN: (PEP_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
            CII: (CII, _REFUSED, "UNSUPPORTED_PROFILE")},
    PEP_INV: {AUTO: (PEP_INV, _EXEC, "COMPLETED"), LEGACY: (AIFE, _REFUSED, "UNSUPPORTED_PROFILE"),
              EN_INV: (EN_INV, _REFUSED, "UNSUPPORTED_PROFILE"), EN_CN: (EN_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
              PEP_INV: (PEP_INV, _EXEC, "COMPLETED"), PEP_CN: (PEP_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
              CII: (CII, _REFUSED, "UNSUPPORTED_PROFILE")},
    PEP_CN: {AUTO: (PEP_CN, _EXEC, "COMPLETED"), LEGACY: (None, _REFUSED, "UNKNOWN_PROFILE"),
             EN_INV: (EN_INV, _REFUSED, "UNSUPPORTED_PROFILE"), EN_CN: (EN_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
             PEP_INV: (PEP_INV, _REFUSED, "UNSUPPORTED_PROFILE"), PEP_CN: (PEP_CN, _EXEC, "COMPLETED"),
             CII: (CII, _REFUSED, "UNSUPPORTED_PROFILE")},
    CII: {AUTO: (CII, _EXEC, "COMPLETED"), LEGACY: (None, _REFUSED, "UNKNOWN_PROFILE"),
          EN_INV: (EN_INV, _REFUSED, "UNSUPPORTED_PROFILE"), EN_CN: (EN_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
          PEP_INV: (PEP_INV, _REFUSED, "UNSUPPORTED_PROFILE"), PEP_CN: (PEP_CN, _REFUSED, "UNSUPPORTED_PROFILE"),
          CII: (CII, _EXEC, "COMPLETED")},
}
_CONTEXTS = (AUTO, LEGACY, EN_INV, EN_CN, PEP_INV, PEP_CN, CII)


@pytest.mark.parametrize("document", V1_TARGETS)
def test_cross_syntax_routing(document, tmp_path):
    for context in _CONTEXTS:
        report = _run(REFERENCE_DOCS[document], tmp_path, context).report
        profile_id, outcome, processing = CROSS[document][context]
        where = f"{document} / {context}"
        assert report["profile_id"] == profile_id, where
        assert report["processing_status"] == processing, where
        if outcome == _EXEC:
            assert tuple(report["ruleset_used"]) == EXECUTED[profile_id][0], where
            assert report["compliance_status"] == "COMPLIANT", where
        elif outcome == _XSD_FAIL:
            assert report["ruleset_used"] == [] and report["xsd_status"] == "FAILED", where
            assert report["validation_level"] == "XSD_ONLY", where
            assert set(_codes(report)) == {"IRR_SYNTAX"}, where
        else:
            assert report["ruleset_used"] == [] and report["xsd_used"] is None, where
            assert report["xsd_status"] == "NOT_RUN", where
            assert report["compliance_status"] == "NOT_EVALUATED", where
            assert report["validation_level"] in ("DETECTION_ONLY", "NOT_STARTED"), where
        if report["ruleset_used"]:
            # Aucune règle d'une autre syntaxe ou d'un autre type documentaire.
            definition = next(p for p in list_profiles() if p.profile_id == report["profile_id"])
            for ruleset in report["ruleset_used"]:
                rs = get_ruleset(ruleset)
                assert definition.syntax in rs.syntaxes and definition.document_type in rs.document_types, where


# ---------------------------------------------------------------------------
# 4. Huit profils reportés et trois outcomes
# ---------------------------------------------------------------------------

_DEFERRED_INPUT = {
    "AIFE_BASE_UBL_CREDITNOTE": REFERENCE_DOCS[EN_CN], "AIFE_FULL_UBL_INVOICE": REFERENCE_DOCS[EN_INV],
    "AIFE_FULL_UBL_CREDITNOTE": REFERENCE_DOCS[EN_CN], "OASIS_UBL_INVOICE": REFERENCE_DOCS[EN_INV],
    "OASIS_UBL_CREDITNOTE": REFERENCE_DOCS[EN_CN], "FACTURX_CII": REFERENCE_DOCS[CII],
    "UBL_GENERIC_INVOICE": REFERENCE_DOCS[EN_INV], "UBL_GENERIC_CREDITNOTE": REFERENCE_DOCS[EN_CN],
}


@pytest.mark.parametrize("profile_id", DEFERRED)
def test_deferred_profiles_are_never_activated(profile_id, tmp_path):
    result = _run(_DEFERRED_INPUT[profile_id], tmp_path, profile_id)
    report, trace = result.report, result.trace
    assert report["ruleset_used"] == [] and report["xsd_used"] is None
    assert report["xsd_status"] == "NOT_RUN" and report["compliance_status"] == "NOT_EVALUATED"
    assert (report["statut"], report["code_statut"]) == ("REJETEE", 251)
    assert trace.rule_result is None and trace.parser_used is None
    assert report["validation_level"] in ("DETECTION_ONLY", "NOT_STARTED")
    message = report["erreurs"][0]["message"]
    # Le contrôle AIFE BASE n'est nommé que pour le service historique AIFE BASE.
    assert "AIFE BASE" not in message
    if profile_id != "FACTURX_CII":
        assert report["processing_status"] == "UNSUPPORTED_PROFILE"
        assert f"'{profile_id}'" in message


def test_legacy_aife_refusal_still_names_the_aife_control(tmp_path):
    report = _run(REFERENCE_DOCS[PEP_INV], tmp_path, LEGACY).report
    assert report["processing_status"] == "UNSUPPORTED_PROFILE"
    assert "Le contrôle AIFE BASE qui a été demandé" in report["erreurs"][0]["message"]


_OUTCOME_INPUT = {
    "UNKNOWN_UBL_PROFILE": (FIXTURES / "invoice_ubl_sans_profil.xml", "UBL", "DETECTION_ONLY"),
    "UNKNOWN_UBL_PROFILE_CREDITNOTE": (FIXTURES / "creditnote_ubl_sans_profil.xml", "UBL", "DETECTION_ONLY"),
    "UNKNOWN_CII_PROFILE": (FIXTURES / "valid_cii.xml", "CII", "DETECTION_ONLY"),
    "UNKNOWN_PROFILE": (FIXTURES / "unknown_format.xml", "UNKNOWN", "NOT_STARTED"),
}


@pytest.mark.parametrize("case", sorted(_OUTCOME_INPUT))
def test_unknown_outcomes_reach_detection_only_at_most(case, tmp_path):
    path, syntax, level = _OUTCOME_INPUT[case]
    result = _run(path, tmp_path)
    report = result.report
    assert report["profile_id"] is None and report["syntax"] == syntax
    assert report["validation_level"] == level
    assert report["processing_status"] == "UNKNOWN_PROFILE"
    assert report["xsd_used"] is None and report["ruleset_used"] == []
    assert report["compliance_status"] == "NOT_EVALUATED" and report["code_statut"] == 251
    assert _codes(report) == ["UNKNOWN_PROFILE"]
    assert result.trace.detection.resolved_profile_id is None


# ---------------------------------------------------------------------------
# 5. DTD/XXE et pannes techniques sur chaque famille
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("profile_id", V1_TARGETS)
def test_doctype_is_rejected_before_any_validation(profile_id, tmp_path):
    raw = REFERENCE_DOCS[profile_id].read_text(encoding="utf-8")
    head, sep, body = raw.partition("?>")
    assert sep, "déclaration XML attendue dans le document de référence"
    root = "CrossIndustryInvoice" if profile_id == CII else ("CreditNote" if "CreditNote" in profile_id else "Invoice")
    hostile = tmp_path / "doctype.xml"
    hostile.write_text(
        head + sep + f'\n<!DOCTYPE {root} [<!ENTITY xxe SYSTEM "file:///c:/windows/win.ini">]>' + body,
        encoding="utf-8",
    )
    context = LEGACY if profile_id == AIFE else profile_id
    result = _run(hostile, tmp_path, context)
    report = result.report
    assert report["processing_status"] == "INPUT_REJECTED"
    assert report["xsd_used"] is None and report["ruleset_used"] == []
    assert report["validation_level"] == "NOT_STARTED"
    assert "DOCTYPE" in report["erreurs"][0]["message"]
    assert "win.ini" not in json.dumps(report, ensure_ascii=False)


_PARSER_OF = {
    AIFE: PARSER_ID_UBL_INVOICE, EN_INV: PARSER_ID_UBL_INVOICE_EN16931, PEP_INV: PARSER_ID_UBL_INVOICE_EN16931,
    EN_CN: PARSER_ID_UBL_CREDITNOTE, PEP_CN: PARSER_ID_UBL_CREDITNOTE, CII: PARSER_ID_CII_INVOICE,
}


@pytest.mark.parametrize("profile_id", V1_TARGETS)
def test_parser_failure_after_xsd_is_a_technical_failure(profile_id, monkeypatch, tmp_path):
    def broken(_path):
        raise RuntimeError("détail interne C:/chemin/prive")
    monkeypatch.setitem(PARSER_BINDINGS, _PARSER_OF[profile_id], broken)
    context = LEGACY if profile_id == AIFE else profile_id
    result = _run(REFERENCE_DOCS[profile_id], tmp_path, context)
    report, trace = result.report, result.trace
    assert report["xsd_status"] == "PASSED" and report["xsd_used"] == REFERENCE_EXPECTED[profile_id][3]
    assert report["processing_status"] == "TECHNICAL_FAILURE"
    assert report["validation_level"] == "XSD_ONLY" and report["compliance_status"] == "NOT_EVALUATED"
    assert report["ruleset_used"] == [] and trace.rule_result is None
    assert report["code_statut"] == 251
    if profile_id == AIFE:
        # Contrat legacy protégé (test_technical_failure_parser_exception) : le
        # service AIFE reproduit le texte de l'exception du parser, code IRR_TYPE.
        assert _codes(report) == ["IRR_TYPE"]
        assert report["erreurs"][0]["message"].startswith("Erreur de parsing UBL : ")
    else:
        assert _codes(report) == ["TECHNICAL_FAILURE"]
        assert "chemin/prive" not in json.dumps(report, ensure_ascii=False)


@pytest.mark.parametrize("profile_id", V1_TARGETS)
def test_rule_failure_keeps_a_faithful_partial_trace(profile_id, monkeypatch, tmp_path):
    rulesets, _count = EXECUTED[profile_id]
    target_id = get_ruleset(rulesets[-1]).implementation_ids[0]
    calls = []

    def failing(*_args, **_kwargs):
        calls.append(target_id)
        raise RuntimeError("panne C:/chemin/prive")
    bindings = dict(dispatcher.IMPLEMENTATION_BINDINGS)
    bindings[target_id] = failing
    monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", bindings)
    context = LEGACY if profile_id == AIFE else profile_id
    result = _run(REFERENCE_DOCS[profile_id], tmp_path, context)
    report, trace = result.report, result.trace
    assert calls == [target_id]
    assert report["processing_status"] == "TECHNICAL_FAILURE"
    assert report["compliance_status"] == "NOT_EVALUATED" and report["code_statut"] == 251
    assert _codes(report) == ["TECHNICAL_FAILURE"]
    assert trace.technical_failure.implementation_id == target_id
    assert trace.technical_failure.ruleset_id == rulesets[-1]
    # Trace partielle fidèle : seuls les rulesets achevés avant la panne restent
    # déclarés exécutés ; celui de la panne et les suivants n'y figurent pas.
    assert report["ruleset_used"] == list(rulesets[:-1]) and trace.ruleset_used == rulesets[:-1]
    assert "chemin/prive" not in json.dumps(report, ensure_ascii=False)
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}


# ---------------------------------------------------------------------------
# 6. Invariants du rapport sur tout le corpus manuel (UBL puis CII)
# ---------------------------------------------------------------------------

_PROFILES = {p.profile_id: p for p in list_profiles()}
_REFUSALS = {"UNKNOWN_PROFILE", "UNSUPPORTED_PROFILE", "INPUT_REJECTED"}


def _check_invariants(path, context, result):
    report, trace = result.report, result.trace
    where = f"{path.relative_to(ROOT).as_posix()} / {context}"
    codes = _codes(report)
    assert report["processing_status"] != "TECHNICAL_FAILURE", where
    if report["xsd_used"] is not None:
        assert "/" not in report["xsd_used"] and "\\" not in report["xsd_used"], where
        assert report["xsd_used"].endswith(".xsd"), where
    if report["processing_status"] in _REFUSALS:
        assert report["ruleset_used"] == [] and trace.rule_result is None, where
        assert report["compliance_status"] == "NOT_EVALUATED", where
        assert report["code_statut"] == 251, where
        if report["xsd_used"] is None:
            assert report["validation_level"] in ("NOT_STARTED", "DETECTION_ONLY"), where
        else:
            # Refus après la structure (HD-P02-04 : avoir UBL 2.0 contrôlé par le
            # XSD 2.1 sans faux échec, ruleset non exécuté) : niveau réellement atteint.
            assert report["xsd_status"] == "PASSED", where
            assert report["validation_level"] in ("XSD_ONLY", "PARSED"), where
    if report["xsd_status"] == "FAILED":
        assert report["ruleset_used"] == [] and trace.rule_result is None, where
        assert report["validation_level"] == "XSD_ONLY", where
        assert set(codes) == {"IRR_SYNTAX"}, where
    if report["compliance_status"] == "COMPLIANT":
        assert (report["statut"], report["code_statut"], report["nb_erreurs"]) == ("ACCEPTEE", 250, 0), where
        assert report["ruleset_used"] and report["xsd_status"] == "PASSED", where
        assert report["validation_level"] in ("SEMANTIC_RULES", "FULL_PIPELINE"), where
    if report["compliance_status"] == "NON_COMPLIANT":
        assert report["code_statut"] == 251 and codes, where
    if report["ruleset_used"]:
        profile = _PROFILES[report["profile_id"]]
        assert report["profile_id"] in V1_TARGETS, where
        declared = list(profile.declared_rulesets)
        assert [r for r in declared if r in report["ruleset_used"]] == report["ruleset_used"], where
        executed_ids = trace.rule_result.executed_implementation_ids
        assert executed_ids == tuple(i for r in report["ruleset_used"]
                                     for i in get_ruleset(r).implementation_ids), where
        assert len(executed_ids) == len(set(executed_ids)), where
        if report["profile_id"] != AIFE:
            scope = report["portee_validation"]
            assert scope["couverture"] == "PARTIELLE", where
            assert scope["regles_appelees"] == len(executed_ids), where
            assert scope["regles_appelees"] == scope["regles_evaluees"] + scope["regles_non_evaluees"], where
            assert len(scope["detail_non_evaluees"]) == scope["regles_non_evaluees"], where
            assert {d["statut"] for d in scope["detail_non_evaluees"]} <= {"NON_APPLICABLE", "NON_EVALUABLE"}, where
            assert scope["regles_en_violation"] <= scope["regles_evaluees"], where
            if report["compliance_status"] == "COMPLIANT":
                assert scope["regles_en_violation"] == 0, where
                assert "n'a pas été établie" in scope["mention"], where
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {k: v for k, v in report.items() if k != "_filepath"}, where


def _corpus(syntax):
    files = []
    for folder in sorted(MANUAL.iterdir()):
        if not folder.is_dir():
            continue
        is_cii = folder.name == CII
        if (syntax == "CII") == is_cii:
            files.extend((folder.name, f) for f in sorted(folder.glob("0*/*.xml")))
    return files


def test_e2e_ubl_xml(tmp_path):
    corpus = _corpus("UBL")
    assert len(corpus) > 400
    for profile_id, path in corpus:
        for context in (AUTO, profile_id):
            _check_invariants(path, context, _run(path, tmp_path, context))
    aife = sorted((ROOT / "data").rglob("*.xml"))
    assert aife
    for path in aife:
        _check_invariants(path, LEGACY, _run(path, tmp_path, LEGACY))


def test_e2e_cii_xml(tmp_path):
    corpus = _corpus("CII")
    assert len(corpus) > 150
    for profile_id, path in corpus:
        for context in (AUTO, profile_id):
            _check_invariants(path, context, _run(path, tmp_path, context))
