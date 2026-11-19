# tests/test_parser_resolver.py
# Tests R7 — Parser Resolver (pipeline/parser_resolver.py) et preuve d'ordre
# XSD → parser sur le pipeline existant réel (pipeline/validator.py).

import ast
import inspect
import itertools
import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import pipeline.parser_resolver as parser_resolver
import pipeline.xsd_validator as xsd_validator
from parsers.cii_parser import parse_cii_invoice
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from parsers.ubl_parser import parse_ubl
from pipeline.parser_resolver import (
    PARSER_BINDINGS,
    PARSER_COMPATIBILITY,
    PARSER_ID_CII_INVOICE,
    PARSER_ID_UBL_CREDITNOTE,
    PARSER_ID_UBL_INVOICE,
    PARSER_ID_UBL_INVOICE_EN16931,
    PROFILE_PARSER_IDS,
    resolve_parser,
)
from pipeline.validator import validate_invoice
from rules.dispatcher import dispatch_rules
from profiles.models import (
    DocumentType,
    ParserResolution,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
    _to_serializable,
)
from rules.ruleset_registry import list_rulesets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_VALID = PROJECT_ROOT / "data" / "valid"
DATA_INVALID = PROJECT_ROOT / "data" / "invalid"


def _resolve(syntax=SyntaxType.UBL, version=SyntaxVersion.UBL_2_1, document_type=DocumentType.INVOICE):
    return resolve_parser(syntax=syntax, syntax_version=version, document_type=document_type)


def _assert_refused(result, reason):
    assert isinstance(result, ParserResolution)
    assert result.parser_id is None
    assert result.supported is False
    assert result.reason is reason


# ============================================================
# Tests nommés du guide (R7-G / R7-V4-CLOSURE G)
# ============================================================

def test_invoice_parser_resolution():
    result = _resolve()
    assert result == ParserResolution(parser_id=PARSER_ID_UBL_INVOICE, supported=True,
                                      reason=ResolutionReason.OK)
    assert PARSER_BINDINGS[PARSER_ID_UBL_INVOICE] is parse_ubl
    assert callable(PARSER_BINDINGS[PARSER_ID_UBL_INVOICE])


def test_creditnote_no_invoice_parser():
    # R13 : le parser CreditNote est livré (avant R13 : PARSER_NOT_AVAILABLE,
    # binding None). Un avoir obtient son propre parser, jamais le parser Invoice.
    result = _resolve(document_type=DocumentType.CREDIT_NOTE)
    assert result.supported is True and result.reason is ResolutionReason.OK
    assert result.parser_id == PARSER_ID_UBL_CREDITNOTE
    assert result.parser_id != PARSER_ID_UBL_INVOICE
    assert PARSER_COMPATIBILITY[(SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.CREDIT_NOTE)] == PARSER_ID_UBL_CREDITNOTE
    assert PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE] is parse_ubl_creditnote
    assert PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE] is not PARSER_BINDINGS[PARSER_ID_UBL_INVOICE]


def test_creditnote_without_binding_is_refused_and_never_falls_back_to_invoice(monkeypatch):
    # Le refus antérieur reste garanti dès que le binding CreditNote est absent :
    # aucun repli sur le parser Invoice.
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE, None)
    result = _resolve(document_type=DocumentType.CREDIT_NOTE)
    _assert_refused(result, ResolutionReason.PARSER_NOT_AVAILABLE)
    assert result.parser_id != PARSER_ID_UBL_INVOICE


def test_cii_no_ubl_parser():
    # R17 — attendu actualisé. Avant : aucun parser pour CII, quelle que soit la version (les trois versions
    # refusées PARSER_NOT_AVAILABLE) ; la table portait le tuple (CII, CII_D22B, INVOICE) -> `cii_invoice` et le
    # binding valait None. Après : le parser CII D16B est livré ; seul le tuple (CII, CII_D16B, INVOICE) est
    # couvert. Toujours vrai : un document CII n'obtient jamais un parser UBL ; D22B, une version UBL ou un
    # avoir n'obtiennent aucun parser — le parser D16B n'est jamais résolu pour une autre version.
    for version in (SyntaxVersion.CII_D22B, SyntaxVersion.CII_D16B, SyntaxVersion.UBL_2_1):
        for document_type in (DocumentType.INVOICE, DocumentType.CREDIT_NOTE):
            result = _resolve(syntax=SyntaxType.CII, version=version, document_type=document_type)
            assert result.parser_id not in (PARSER_ID_UBL_INVOICE, PARSER_ID_UBL_CREDITNOTE,
                                            PARSER_ID_UBL_INVOICE_EN16931)
            if version is SyntaxVersion.CII_D16B and document_type is DocumentType.INVOICE:
                assert result == ParserResolution(parser_id=PARSER_ID_CII_INVOICE, supported=True,
                                                  reason=ResolutionReason.OK)
                continue
            assert result.supported is False
            assert result.parser_id is None
            assert result.reason is ResolutionReason.PARSER_NOT_AVAILABLE
    assert PARSER_COMPATIBILITY[(SyntaxType.CII, SyntaxVersion.CII_D16B, DocumentType.INVOICE)] == PARSER_ID_CII_INVOICE
    assert (SyntaxType.CII, SyntaxVersion.CII_D22B, DocumentType.INVOICE) not in PARSER_COMPATIBILITY
    assert PARSER_BINDINGS[PARSER_ID_CII_INVOICE] is parse_cii_invoice
    # Un profil de facture UBL ne change jamais le parser d'un document CII, et inversement.
    for profile_id in ("EN16931_CORE_UBL_INVOICE", "PEPPOL_BIS_UBL_INVOICE", "AIFE_BASE_UBL_INVOICE", "CII_D16B_INVOICE"):
        assert resolve_parser(syntax=SyntaxType.CII, syntax_version=SyntaxVersion.CII_D16B,
                              document_type=DocumentType.INVOICE, profile_id=profile_id).parser_id == PARSER_ID_CII_INVOICE
    assert resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1,
                          document_type=DocumentType.INVOICE, profile_id="CII_D16B_INVOICE").parser_id == PARSER_ID_UBL_INVOICE


def test_unknown_parser_reason():
    # Version inconnue : jamais assimilée à UBL 2.1 ni à CII D22B.
    _assert_refused(_resolve(version=SyntaxVersion.UNKNOWN), ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    _assert_refused(_resolve(syntax=SyntaxType.CII, version=SyntaxVersion.UNKNOWN),
                    ResolutionReason.SYNTAX_VERSION_UNKNOWN)
    # Syntaxe inconnue : aucun parser.
    _assert_refused(_resolve(syntax=SyntaxType.UNKNOWN, version=SyntaxVersion.UNKNOWN),
                    ResolutionReason.PARSER_NOT_AVAILABLE)
    _assert_refused(_resolve(syntax=SyntaxType.UNKNOWN), ResolutionReason.PARSER_NOT_AVAILABLE)
    # Type documentaire inconnu : refus dédié.
    _assert_refused(_resolve(document_type=DocumentType.UNKNOWN), ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED)


def test_parser_not_called_when_xsd_failed(tmp_path):
    """Pipeline réel existant : le validateur XSD est atteint et échoue, le parser
    n'est jamais appelé. Le fichier passe check_file et la détection de format.

    Depuis R9, le parser est appelé via le binding résolu
    (pipeline.parser_resolver.PARSER_BINDINGS["ubl_invoice"]) et les règles via
    pipeline.validator.dispatch_rules : les espions ciblent ces points d'appel
    réels (pipeline.validator n'importe plus parse_ubl ni validate_rules)."""
    real_validate_xsd = xsd_validator.validate_xsd
    captured = {}

    def spy_validate_xsd(*args, **kwargs):
        result = real_validate_xsd(*args, **kwargs)
        captured["result"] = result
        return result

    parse_spy = MagicMock(name="ubl_invoice_binding")
    with patch("pipeline.validator.validate_xsd", side_effect=spy_validate_xsd) as xsd_spy, \
         patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: parse_spy}), \
         patch("pipeline.validator.dispatch_rules") as rules_spy:
        rapport = validate_invoice(str(DATA_INVALID / "erreur_xsd.xml"), output_dir=str(tmp_path))

    assert xsd_spy.call_count == 1
    assert captured["result"].has_errors()
    assert captured["result"].xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    parse_spy.assert_not_called()
    rules_spy.assert_not_called()
    assert rapport["statut"] == "REJETEE" and rapport["code_statut"] == 251
    assert rapport["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert any(err["code"] == "IRR_SYNTAX" for err in rapport["erreurs"])

    # Contrôle du câblage des espions : sur une facture valide, XSD réussit puis
    # le parser réel est appelé exactement une fois (espions enveloppants, sans
    # remplacer le comportement réel du pipeline).
    captured.clear()
    parse_spy = MagicMock(name="ubl_invoice_binding", wraps=parse_ubl)
    with patch("pipeline.validator.validate_xsd", side_effect=spy_validate_xsd) as xsd_spy, \
         patch.dict(PARSER_BINDINGS, {PARSER_ID_UBL_INVOICE: parse_spy}), \
         patch("pipeline.validator.dispatch_rules", wraps=dispatch_rules) as rules_spy:
        rapport_ok = validate_invoice(str(DATA_VALID / "ubl_valide_complet.xml"), output_dir=str(tmp_path))
    assert xsd_spy.call_count == 1
    assert not captured["result"].has_errors()
    parse_spy.assert_called_once()
    rules_spy.assert_called_once()
    assert rapport_ok["code_statut"] == 250


# ============================================================
# Table de compatibilité, versions, identifiants, bindings
# ============================================================

def test_compatibility_matrix_only_ubl_invoice_supported():
    supported = []
    for syntax, version, document_type in itertools.product(SyntaxType, SyntaxVersion, DocumentType):
        result = _resolve(syntax=syntax, version=version, document_type=document_type)
        assert (result.supported is True) == (result.parser_id is not None)
        assert (result.supported is True) == (result.reason is ResolutionReason.OK)
        if result.supported:
            supported.append((syntax, version, document_type, result.parser_id))
    # R13 : UBL 2.1 CreditNote est désormais lié à son propre parser ; aucun
    # autre tuple (CII, versions UNKNOWN) n'est supporté.
    # R17 — attendu actualisé (avant : les deux tuples UBL seulement) : (CII, CII_D16B, INVOICE) est lié au
    # parser CII D16B. Aucun autre tuple CII (D22B, UNKNOWN, avoir) n'est supporté.
    assert supported == [
        (SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.INVOICE, PARSER_ID_UBL_INVOICE),
        (SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.CREDIT_NOTE, PARSER_ID_UBL_CREDITNOTE),
        (SyntaxType.CII, SyntaxVersion.CII_D16B, DocumentType.INVOICE, PARSER_ID_CII_INVOICE),
    ]
    # Aucune version UNKNOWN dans la table de compatibilité.
    assert all(version is not SyntaxVersion.UNKNOWN for (_, version, _) in PARSER_COMPATIBILITY)


def test_parser_ids_unique_and_bound():
    ids = list(PARSER_COMPATIBILITY.values())
    assert all(isinstance(parser_id, str) and parser_id for parser_id in ids)
    assert set(ids) <= set(PARSER_BINDINGS)
    # R15 : quatre identifiants liés (avant R15 : 3) ; la table des tuples garde
    # ses trois identifiants, le quatrième est le parser propre au profil EN 16931.
    assert len(set(PARSER_BINDINGS)) == len(PARSER_BINDINGS) == 4
    assert len(set(ids)) == 3
    assert set(PARSER_BINDINGS) - set(ids) == {PARSER_ID_UBL_INVOICE_EN16931}
    # R15-b — attendu actualisé (avant : la seule entrée EN16931_CORE_UBL_INVOICE) : la facture Peppol BIS
    # est lue par le même parser que la facture EN 16931 ; aucun nouvel identifiant de parser.
    assert dict(PROFILE_PARSER_IDS) == {
        "EN16931_CORE_UBL_INVOICE": PARSER_ID_UBL_INVOICE_EN16931,
        "PEPPOL_BIS_UBL_INVOICE": PARSER_ID_UBL_INVOICE_EN16931,
    }
    assert PARSER_ID_UBL_INVOICE_EN16931 == "ubl_invoice_en16931"
    # Identifiants alignés sur les required_parser_ids déclarés par le registre R4.
    declared = {pid for ruleset in list_rulesets() for pid in ruleset.required_parser_ids}
    assert {PARSER_ID_UBL_INVOICE, PARSER_ID_UBL_CREDITNOTE, PARSER_ID_CII_INVOICE} <= declared
    # Bindings réellement disponibles : ubl_invoice, depuis R13 ubl_creditnote et,
    # depuis R15, ubl_invoice_en16931.
    # R17 — attendu actualisé (avant : « le parser CII reste absent », binding None, trois bindings
    # disponibles) : le parser CII D16B est lié ; quatre bindings disponibles, dans l'ordre de la table.
    assert [pid for pid, binding in PARSER_BINDINGS.items() if callable(binding)] == [
        PARSER_ID_UBL_INVOICE, PARSER_ID_UBL_CREDITNOTE, PARSER_ID_CII_INVOICE, PARSER_ID_UBL_INVOICE_EN16931,
    ]
    assert PARSER_BINDINGS[PARSER_ID_UBL_INVOICE_EN16931] is parse_ubl_invoice
    assert PARSER_BINDINGS[PARSER_ID_UBL_INVOICE_EN16931] is not PARSER_BINDINGS[PARSER_ID_UBL_INVOICE]
    assert PARSER_BINDINGS[PARSER_ID_CII_INVOICE] is parse_cii_invoice
    assert PARSER_BINDINGS[PARSER_ID_CII_INVOICE] not in (parse_ubl, parse_ubl_invoice, parse_ubl_creditnote)
    # R15 : sans profil, ou pour un profil absent de la table fermée, le parser
    # reste celui du tuple ; seul le profil EN 16931 Invoice obtient le sien.
    assert _resolve().parser_id == PARSER_ID_UBL_INVOICE
    assert resolve_parser(
        syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1, document_type=DocumentType.INVOICE,
        profile_id="AIFE_BASE_UBL_INVOICE",
    ) == ParserResolution(parser_id=PARSER_ID_UBL_INVOICE, supported=True, reason=ResolutionReason.OK)
    assert resolve_parser(
        syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1, document_type=DocumentType.INVOICE,
        profile_id="EN16931_CORE_UBL_INVOICE",
    ) == ParserResolution(parser_id=PARSER_ID_UBL_INVOICE_EN16931, supported=True, reason=ResolutionReason.OK)


def test_missing_or_non_callable_binding_is_refused(monkeypatch):
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, None)
    _assert_refused(_resolve(), ResolutionReason.PARSER_NOT_AVAILABLE)
    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, "parsers.ubl_parser.parse_ubl")
    _assert_refused(_resolve(), ResolutionReason.PARSER_NOT_AVAILABLE)
    monkeypatch.delitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE)
    _assert_refused(_resolve(), ResolutionReason.PARSER_NOT_AVAILABLE)
    monkeypatch.undo()
    assert _resolve().supported is True


def test_resolution_never_calls_parser(monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("le parser ne doit jamais être appelé par le resolver")

    monkeypatch.setitem(PARSER_BINDINGS, PARSER_ID_UBL_INVOICE, forbidden)
    result = _resolve()
    assert result.supported is True and result.parser_id == PARSER_ID_UBL_INVOICE
    assert calls == []


def test_three_fields_and_serialization_without_callable():
    # R17 : le tuple sans implémentation est (CII, CII_D22B) — attendu inchangé (refus), commentaire actualisé.
    refused_cii = _resolve(syntax=SyntaxType.CII, version=SyntaxVersion.CII_D22B)
    for result in (_resolve(), _resolve(document_type=DocumentType.CREDIT_NOTE), refused_cii):
        payload = _to_serializable(result)
        assert list(payload.keys()) == ["parser_id", "supported", "reason"]
        assert json.loads(json.dumps(payload)) == payload
        assert all(isinstance(value, (str, bool)) or value is None for value in payload.values())
        assert not any(callable(value) for value in payload.values())
    assert _to_serializable(_resolve()) == {"parser_id": "ubl_invoice", "supported": True, "reason": "OK"}
    # R13 : CreditNote résolu vers son parser ; la forme d'un refus est
    # toujours vérifiée sur un tuple sans implémentation (CII).
    assert _to_serializable(_resolve(document_type=DocumentType.CREDIT_NOTE)) == {
        "parser_id": "ubl_creditnote", "supported": True, "reason": "OK",
    }
    assert _to_serializable(refused_cii) == {
        "parser_id": None, "supported": False, "reason": "PARSER_NOT_AVAILABLE",
    }


def test_invalid_inputs_raise():
    with pytest.raises(ValueError) as syntax_error:
        resolve_parser(syntax="UBL", syntax_version=SyntaxVersion.UBL_2_1, document_type=DocumentType.INVOICE)  # type: ignore[arg-type]
    assert str(syntax_error.value) == "SYNTAX_TYPE_REQUIRED"
    with pytest.raises(ValueError) as version_error:
        resolve_parser(syntax=SyntaxType.UBL, syntax_version="UBL_2_1", document_type=DocumentType.INVOICE)  # type: ignore[arg-type]
    assert str(version_error.value) == "SYNTAX_VERSION_REQUIRED"
    with pytest.raises(ValueError) as type_error:
        resolve_parser(syntax=SyntaxType.UBL, syntax_version=SyntaxVersion.UBL_2_1, document_type="INVOICE")  # type: ignore[arg-type]
    assert str(type_error.value) == "DOCUMENT_TYPE_REQUIRED"
    with pytest.raises(TypeError):
        resolve_parser(SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.INVOICE)  # type: ignore[misc]


def test_resolver_has_no_document_access_and_static_bindings():
    parameters = inspect.signature(resolve_parser).parameters
    # R15 : paramètre optionnel profile_id (profil sélectionné par R6), toujours
    # keyword-only ; les trois premiers restent obligatoires. Aucun chemin ni
    # document n'est reçu.
    assert list(parameters) == ["syntax", "syntax_version", "document_type", "profile_id"]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in parameters.values())
    assert [name for name, p in parameters.items() if p.default is inspect.Parameter.empty] == [
        "syntax", "syntax_version", "document_type",
    ]
    assert parameters["profile_id"].default is None
    source = Path(parser_resolver.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    # R17 — attendu actualisé (avant : sans "parsers.cii_parser") : le parser CII D16B est importé
    # statiquement, comme les autres ; toujours aucun import dynamique.
    assert imported == {
        "__future__", "typing", "parsers.ubl_parser", "parsers.ubl_creditnote_parser",
        "parsers.ubl_invoice_parser", "parsers.cii_parser", "profiles.models",
    }
    forbidden_calls = {"open", "eval", "exec", "__import__", "import_module"}
    called = {node.func.id for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not (called & forbidden_calls)
    assert "importlib" not in source and "lxml" not in source and "xmlschema" not in source
    assert os.path.isfile(parser_resolver.__file__)
