# tests/test_message_templates.py
# Tests R12 — moteur de templates de messages (pilote BR-S-9 / G1.01 / G1.07).
#
# Contrat : guide R12 A–L et R12-V4-CLOSURE (tests nommés
# test_required_placeholder_missing, test_unknown_placeholder, test_unicode_cp1252,
# test_fallback_controlled, test_pilot_matches_baseline) ; WP04 §9 D–G.
#
# BASELINE DES PILOTES : les attentes littérales ci-dessous ont été capturées
# AVANT toute migration, sur les vraies fonctions historiques des octets R11
# (commit 8b6f208e6304c6ac03e084a3ccfbf30d18ec5d13, rules/business_rules.py
# SHA-256 d9a84cb10c2bd0d13414a1feeb0d2e2b2690e8de745d857cfdeb424b29711133),
# par un script hors dépôt ; capture brute r12_pilot_baseline_capture.json
# SHA-256 e62c29604477bbba83a9083ce228eb1027b8d3670285f3427fcdaa63e0d37c56
# (2026-10-13T02:03:46+01:00). Aucune attente n'est régénérée depuis le renderer.

import ast
import datetime as _datetime
import hashlib
import inspect
import json
import re
import textwrap
from dataclasses import FrozenInstanceError, asdict, fields
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType

import pytest

import messages
from messages import message_templates as mt
from messages.message_templates import (
    LEGACY_BR_S9_TEMPLATE_ID,
    LEGACY_G1_01_TEMPLATE_ID,
    LEGACY_G1_07_TEMPLATE_ID,
    MESSAGE_TYPES,
    PILOT_REGISTRY,
    PILOT_TEMPLATES,
    MessageTemplate,
    RenderedMessage,
    TemplateRegistrationError,
    TemplateRegistry,
    TemplateRenderError,
    build_pilot_registry,
)
from models.invoice import Invoice, TaxSubtotal
from pipeline.validator import validate_invoice
from profiles.models import ResolutionReason, RulesetResolution
from rules import business_rules, dispatcher
from rules.business_rules import RuleError, check_br_s9, check_g1_01, check_g1_07
from rules.dispatcher import IMPLEMENTATION_BINDINGS, DispatchError, dispatch_rules

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ORACLE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "report_v3_baseline.json"
ORACLE_SHA256 = "e959b6a723d5eb4195d5b61034d6cab0ef5246dfc08dba10f8e79b1dbaa958b2"
LEGACY_KEYS = [
    "facture_id", "date_validation", "document_type", "format_detecte", "xsd_used", "profil",
    "statut", "code_statut", "nb_erreurs", "erreurs", "score_anomalie",
    "interpretation_anomalie", "sources_validation",
]
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")


# ============================================================
# Outils
# ============================================================

def _frozen_date(year, month, day):
    class _FrozenDate(_datetime.date):
        @classmethod
        def today(cls):
            return cls(year, month, day)
    return _FrozenDate


def _template(**overrides):
    base = dict(
        template_id="t.test",
        message_type="BUSINESS",
        required_placeholders=frozenset({"a"}),
        optional_placeholders=frozenset(),
        optional_defaults={},
        message_pattern="A={a}",
        recommendation_pattern=None,
    )
    base.update(overrides)
    return MessageTemplate(**base)


def _registry_with(*templates):
    registry = TemplateRegistry()
    for template in templates:
        registry.register(template)
    return registry


def _names_used(function):
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    return names


# ============================================================
# register — refus typés, registry jamais partiellement modifié
# ============================================================

def test_register_duplicate_id_refused_and_registry_unchanged():
    registry = _registry_with(_template())
    with pytest.raises(TemplateRegistrationError, match="DUPLICATE_TEMPLATE_ID"):
        registry.register(_template(message_pattern="autre {a}"))
    assert registry.template_ids() == ("t.test",)
    assert registry.render("t.test", {"a": 1}).message == "A=1"


@pytest.mark.parametrize("template_id", ["", None, 12])
def test_register_empty_or_invalid_id_refused(template_id):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="EMPTY_TEMPLATE_ID"):
        registry.register(_template(template_id=template_id))
    assert registry.template_ids() == ()


def test_register_refuses_non_template_objects():
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_TEMPLATE_TYPE"):
        registry.register({"template_id": "x"})
    assert registry.template_ids() == ()


@pytest.mark.parametrize("message_type", ["HTML", "business", "", None, 3])
def test_register_invalid_message_type(message_type):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_MESSAGE_TYPE"):
        registry.register(_template(message_type=message_type))
    assert registry.template_ids() == ()
    assert MESSAGE_TYPES == frozenset({"BUSINESS", "XSD", "TECHNICAL", "OCR"})


@pytest.mark.parametrize("message_type", sorted(MESSAGE_TYPES))
def test_register_accepts_every_declared_message_type(message_type):
    registry = _registry_with(_template(message_type=message_type))
    assert registry.get_template("t.test").message_type == message_type


@pytest.mark.parametrize("pattern", ["", None, 5])
def test_register_empty_message_pattern(pattern):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="EMPTY_MESSAGE_PATTERN"):
        registry.register(_template(message_pattern=pattern))
    assert registry.template_ids() == ()


def test_register_invalid_recommendation_pattern_type():
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_RECOMMENDATION_PATTERN"):
        registry.register(_template(recommendation_pattern=42))
    assert registry.template_ids() == ()


def test_register_overlapping_placeholder_sets():
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="OVERLAPPING_PLACEHOLDERS:a"):
        registry.register(_template(
            required_placeholders=frozenset({"a"}),
            optional_placeholders=frozenset({"a"}),
            optional_defaults={"a": 1},
        ))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("where", ["message", "recommendation"])
def test_register_undeclared_placeholder(where):
    registry = TemplateRegistry()
    kwargs = {"message_pattern": "{a} {b}"} if where == "message" else {"recommendation_pattern": "{b}"}
    with pytest.raises(TemplateRegistrationError, match="UNDECLARED_PLACEHOLDER:b"):
        registry.register(_template(**kwargs))
    assert registry.template_ids() == ()


def test_register_optional_used_without_default():
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="OPTIONAL_PLACEHOLDER_WITHOUT_DEFAULT:opt"):
        registry.register(_template(
            optional_placeholders=frozenset({"opt"}),
            message_pattern="{a} {opt}",
        ))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("defaults", [{"a": 1}, {"zz": 1}, {3: 1}])
def test_register_default_for_non_optional_name(defaults):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="DEFAULT_FOR_NON_OPTIONAL_PLACEHOLDER"):
        registry.register(_template(optional_defaults=defaults))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("value", [True, b"x", None, object(), [1], {"k": 1}])
def test_register_invalid_default_value(value):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_DEFAULT_VALUE:opt"):
        registry.register(_template(
            optional_placeholders=frozenset({"opt"}),
            optional_defaults={"opt": value},
            message_pattern="{a} {opt}",
        ))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("defaults", ["abc", b"abc", 7, None, [("opt", 1)]])
def test_register_invalid_defaults_mapping(defaults):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_DEFAULTS_MAPPING"):
        registry.register(_template(
            optional_placeholders=frozenset({"opt"}),
            optional_defaults=defaults,
            message_pattern="{a} {opt}",
        ))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("pattern, code", [
    ("{a", "INVALID_PATTERN_SYNTAX:message"),
    ("a}", "INVALID_PATTERN_SYNTAX:message"),
    ("{a:{w}}", "NESTED_FORMAT_NOT_ALLOWED:message"),
    ("{}", "INVALID_PLACEHOLDER_NAME:message"),
    ("{0}", "INVALID_PLACEHOLDER_NAME:message"),
    ("{a.b}", "INVALID_PLACEHOLDER_NAME:message"),
    ("{a[0]}", "INVALID_PLACEHOLDER_NAME:message"),
    ("{a!r}", "CONVERSION_NOT_ALLOWED:message"),
    ("{a!s}", "CONVERSION_NOT_ALLOWED:message"),
    ("{a!a}", "CONVERSION_NOT_ALLOWED:message"),
    ("{a.__class__}", "INVALID_PLACEHOLDER_NAME:message"),
])
def test_register_refuses_uncontrolled_pattern_syntax(pattern, code):
    registry = _registry_with(_template(template_id="kept"))
    with pytest.raises(TemplateRegistrationError, match=re.escape(code)):
        registry.register(_template(message_pattern=pattern))
    assert registry.template_ids() == ("kept",)


def test_register_refuses_uncontrolled_syntax_in_recommendation():
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_PATTERN_SYNTAX:recommendation"):
        registry.register(_template(recommendation_pattern="{a"))
    with pytest.raises(TemplateRegistrationError, match="CONVERSION_NOT_ALLOWED:recommendation"):
        registry.register(_template(recommendation_pattern="{a!r}"))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("names", [frozenset({"1a"}), frozenset({"a-b"}), frozenset({""}),
                                   frozenset({" a"}), frozenset({"a b"}), frozenset({1}),
                                   "a", b"a", 3])
def test_register_invalid_placeholder_names(names):
    registry = TemplateRegistry()
    with pytest.raises(TemplateRegistrationError, match="INVALID_PLACEHOLDER_(NAME|SET):required"):
        registry.register(_template(required_placeholders=names, message_pattern="x"))
    assert registry.template_ids() == ()


@pytest.mark.parametrize("name", ["a\n", "\na", "a\r", "a\r\n", "a\t", "a\x0b", "a\x0c", "a "],
                         ids=["a-LF", "LF-a", "a-CR", "a-CRLF", "a-TAB", "a-VT", "a-FF", "a-SP"])
def test_register_refuses_placeholder_names_not_fully_matching(name):
    registry = _registry_with(_template(template_id="kept"))
    with pytest.raises(TemplateRegistrationError, match="^INVALID_PLACEHOLDER_NAME:required$"):
        registry.register(_template(required_placeholders=frozenset({name}), message_pattern="x"))
    with pytest.raises(TemplateRegistrationError, match="^INVALID_PLACEHOLDER_NAME:optional$"):
        registry.register(_template(optional_placeholders=frozenset({name}), message_pattern="{a}"))
    with pytest.raises(TemplateRegistrationError, match="^INVALID_PLACEHOLDER_NAME:message$"):
        registry.register(_template(message_pattern="{" + name + "}"))
    with pytest.raises(TemplateRegistrationError, match="^INVALID_PLACEHOLDER_NAME:recommendation$"):
        registry.register(_template(recommendation_pattern="{" + name + "}"))
    assert registry.template_ids() == ("kept",)  # aucune modification partielle du registry


def test_register_copies_defaults_defensively():
    defaults = {"opt": "initial"}
    registry = _registry_with(_template(
        optional_placeholders=frozenset({"opt"}),
        optional_defaults=defaults,
        message_pattern="{a}/{opt}",
    ))
    defaults["opt"] = "mutated"
    defaults["a"] = "mutated"
    assert registry.render("t.test", {"a": 1}).message == "1/initial"
    stored = registry.get_template("t.test").optional_defaults
    assert isinstance(stored, MappingProxyType)
    with pytest.raises(TypeError):
        stored["opt"] = "x"


def test_registered_template_is_frozen_and_normalized():
    registry = _registry_with(_template(required_placeholders={"a"}, optional_placeholders=["o"],
                                        optional_defaults={"o": 1}, message_pattern="{a}{o}"))
    stored = registry.get_template("t.test")
    assert isinstance(stored.required_placeholders, frozenset)
    assert isinstance(stored.optional_placeholders, frozenset)
    with pytest.raises(FrozenInstanceError):
        stored.message_pattern = "x"
    assert "t.test" in registry and "absent" not in registry and 3 not in registry


# ============================================================
# render — erreurs contrôlées, résultat typé, used_placeholders exact
# ============================================================

def test_render_unknown_template_id():
    registry = _registry_with(_template())
    with pytest.raises(TemplateRenderError, match="^UNKNOWN_TEMPLATE_ID$"):
        registry.render("absent", {"a": 1})
    with pytest.raises(TemplateRenderError, match="^INVALID_TEMPLATE_ID$"):
        registry.render(None, {"a": 1})
    with pytest.raises(TemplateRenderError, match="^UNKNOWN_TEMPLATE_ID$"):
        registry.get_template("absent")


def test_required_placeholder_missing():
    registry = _registry_with(_template(required_placeholders=frozenset({"b", "a"}),
                                        message_pattern="{a}{b}"))
    with pytest.raises(TemplateRenderError) as info:
        registry.render("t.test", {})
    assert str(info.value) == "MISSING_REQUIRED_PLACEHOLDER:a,b"
    assert not isinstance(info.value, KeyError)
    with pytest.raises(TemplateRenderError, match="^MISSING_REQUIRED_PLACEHOLDER:b$"):
        registry.render("t.test", {"a": 1})


def test_unknown_placeholder():
    registry = _registry_with(_template(optional_placeholders=frozenset({"opt"}),
                                        optional_defaults={"opt": 0}))
    with pytest.raises(TemplateRenderError) as info:
        registry.render("t.test", {"a": 1, "zz": 2, "aa": 3})
    assert str(info.value) == "UNKNOWN_PLACEHOLDER:aa,zz"
    # une clé optionnelle déclarée n'est pas inconnue
    assert registry.render("t.test", {"a": 1, "opt": 2}).message == "A=1"


def test_render_optional_with_default_and_used_placeholders_exact():
    registry = _registry_with(_template(
        optional_placeholders=frozenset({"opt", "unused"}),
        optional_defaults={"opt": "dflt"},
        message_pattern="{a}/{opt}",
    ))
    rendered = registry.render("t.test", {"a": 1})
    assert rendered == RenderedMessage("t.test", "1/dflt", None, ("a",))
    rendered = registry.render("t.test", {"opt": "given", "a": 2})
    assert rendered.message == "2/given" and rendered.used_placeholders == ("a", "opt")
    # clé optionnelle fournie mais inutilisée dans le motif : présente, triée (§9.2)
    rendered = registry.render("t.test", {"unused": 9, "a": 3})
    assert rendered.message == "3/dflt" and rendered.used_placeholders == ("a", "unused")


def test_render_incompatible_type_or_format_is_controlled():
    registry = _registry_with(_template(message_pattern="{a:.2f}"))
    with pytest.raises(TemplateRenderError) as info:
        registry.render("t.test", {"a": "texte"})
    assert str(info.value) == "TEMPLATE_FORMAT_ERROR"
    assert isinstance(info.value.__cause__, ValueError)
    registry = _registry_with(_template(template_id="d", message_pattern="{a:d}"))
    with pytest.raises(TemplateRenderError, match="^TEMPLATE_FORMAT_ERROR$"):
        registry.render("d", {"a": 1.5})


@pytest.mark.parametrize("values", [["a"], "a", b"a", None, 1, ("a", 1)])
def test_render_invalid_values_mapping(values):
    registry = _registry_with(_template())
    with pytest.raises(TemplateRenderError, match="^INVALID_VALUES_MAPPING$"):
        registry.render("t.test", values)


def test_render_invalid_placeholder_key_type():
    registry = _registry_with(_template())
    with pytest.raises(TemplateRenderError, match="^INVALID_PLACEHOLDER_KEY$"):
        registry.render("t.test", {1: "x", "a": 1})


@pytest.mark.parametrize("value", [True, False, b"bytes", None, object(), [1], {"k": 1}, 1j])
def test_render_refuses_non_scalar_values(value):
    class _Arbitrary:
        def __format__(self, spec):
            return "formaté"
    registry = _registry_with(_template())
    for bad in (value, _Arbitrary()):
        with pytest.raises(TemplateRenderError, match="^INVALID_PLACEHOLDER_VALUE:a$"):
            registry.render("t.test", {"a": bad})


class _HookRecorder:
    """Compteur partagé : prouve qu'un hook substitué n'est jamais appelé."""
    calls = 0


def _subclass_overriding(base, hook):
    def _hook(self, *args, **kwargs):
        _HookRecorder.calls += 1
        return "ARBITRAIRE"
    return type("Sub" + base.__name__.capitalize(), (base,), {hook: _hook})


_SUBCLASS_CASES = [
    (str, ("x",)), (int, (7,)), (float, (1.5,)), (Decimal, ("1.5",)),
    (_datetime.date, (2026, 9, 19)), (_datetime.datetime, (2026, 9, 19, 1, 2, 3)),
]


@pytest.mark.parametrize("hook", ["__format__", "__str__"])
@pytest.mark.parametrize("base, args", _SUBCLASS_CASES, ids=[c[0].__name__ for c in _SUBCLASS_CASES])
def test_render_refuses_scalar_subclass_overriding_format_hooks(base, args, hook):
    _HookRecorder.calls = 0
    value = _subclass_overriding(base, hook)(*args)
    registry = _registry_with(_template(message_pattern="{a}"),
                              _template(template_id="spec", message_pattern="{a:.2f}"))
    with pytest.raises(TemplateRenderError, match="^INVALID_PLACEHOLDER_VALUE:a$"):
        registry.render("t.test", {"a": value})
    with pytest.raises(TemplateRenderError, match="^INVALID_PLACEHOLDER_VALUE:a$"):
        registry.render("spec", {"a": value})
    assert _HookRecorder.calls == 0  # refus avant tout appel du hook substitué


@pytest.mark.parametrize("hook", ["isoformat", "strftime", "timetuple"])
@pytest.mark.parametrize("base", [_datetime.date, _datetime.datetime], ids=["date", "datetime"])
def test_render_refuses_date_subclass_overriding_dynamic_hooks(base, hook):
    _HookRecorder.calls = 0
    value = _subclass_overriding(base, hook)(2026, 9, 19)
    registry = _registry_with(_template(message_pattern="{a}|{a:%Y-%m-%d}"))
    with pytest.raises(TemplateRenderError, match="^INVALID_PLACEHOLDER_VALUE:a$"):
        registry.render("t.test", {"a": value})
    assert _HookRecorder.calls == 0


@pytest.mark.parametrize("hook", ["__format__", "__str__"])
def test_register_refuses_default_scalar_subclass_overriding_format_hooks(hook):
    _HookRecorder.calls = 0
    registry = _registry_with(_template(template_id="kept"))
    for base, args in _SUBCLASS_CASES:
        value = _subclass_overriding(base, hook)(*args)
        with pytest.raises(TemplateRegistrationError, match="^INVALID_DEFAULT_VALUE:opt$"):
            registry.register(_template(
                optional_placeholders=frozenset({"opt"}),
                optional_defaults={"opt": value},
                message_pattern="{a} {opt}",
            ))
    assert registry.template_ids() == ("kept",)
    assert _HookRecorder.calls == 0


def test_scalar_subclass_without_hook_override_is_accepted():
    class PlainStr(str):
        pass

    class PlainInt(int):
        pass

    frozen_today = _frozen_date(2026, 9, 19).today()  # sous-classe ne redéfinissant que today()
    registry = _registry_with(_template(
        required_placeholders=frozenset({"a", "b", "d"}),
        optional_placeholders=frozenset({"o"}),
        optional_defaults={"o": PlainInt(2)},
        message_pattern="{a}|{b:.2f}|{d}|{d:%d/%m/%Y}|{o}",
    ))
    rendered = registry.render("t.test", {"a": PlainStr("x"), "b": PlainInt(3), "d": frozen_today})
    assert rendered.message == "x|3.00|2026-09-19|19/09/2026|2"


def test_render_is_deterministic_and_typed():
    registry = _registry_with(_template(recommendation_pattern="R={a}"))
    first = registry.render("t.test", {"a": Decimal("1.5")})
    second = registry.render("t.test", {"a": Decimal("1.5")})
    assert first == second
    assert isinstance(first, RenderedMessage)
    assert first.message == "A=1.5" and first.recommendation == "R=1.5"
    with pytest.raises(FrozenInstanceError):
        first.message = "x"
    assert _registry_with(_template()).render("t.test", {"a": 0}).recommendation is None


def test_exceptions_are_typed_value_errors_not_key_errors():
    assert issubclass(TemplateRegistrationError, ValueError)
    assert issubclass(TemplateRenderError, ValueError)
    assert not issubclass(TemplateRenderError, KeyError)
    assert not issubclass(TemplateRegistrationError, KeyError)


# ============================================================
# formats — scalaires typés, accolades littérales
# ============================================================

def test_formats_decimal_float_int_2f_and_g():
    registry = _registry_with(_template(
        required_placeholders=frozenset({"x", "y"}),
        message_pattern="{x:.2f}|{y:g}",
    ))
    assert registry.render("t.test", {"x": Decimal("12.5"), "y": Decimal("2.1")}).message == "12.50|2.1"
    assert registry.render("t.test", {"x": 200.0, "y": 20.0}).message == "200.00|20"
    assert registry.render("t.test", {"x": 3, "y": 7}).message == "3.00|7"
    assert registry.render("t.test", {"x": 1234567.891, "y": 5.5}).message == "1234567.89|5.5"
    assert registry.render("t.test", {"x": -100.0, "y": 0.0}).message == "-100.00|0"


def test_formats_dates_keep_their_type():
    registry = _registry_with(_template(
        required_placeholders=frozenset({"d", "dt"}),
        message_pattern="{d}|{d:%d/%m/%Y}|{dt}",
    ))
    rendered = registry.render("t.test", {
        "d": _datetime.date(2026, 9, 19),
        "dt": _datetime.datetime(2026, 9, 19, 10, 30, 0),
    })
    assert rendered.message == "2026-09-19|19/09/2026|2026-09-19 10:30:00"
    frozen = _frozen_date(1, 12, 31).today()
    assert registry.render("t.test", {"d": frozen, "dt": frozen}).message == "0001-12-31|31/12/0001|0001-12-31"


def test_values_are_not_preformatted_to_strings():
    registry = _registry_with(_template(message_pattern="{a:.2f}"))
    assert registry.render("t.test", {"a": 3}).message == "3.00"
    with pytest.raises(TemplateRenderError, match="^TEMPLATE_FORMAT_ERROR$"):
        registry.render("t.test", {"a": "3"})


def test_literal_braces_are_allowed():
    registry = _registry_with(_template(message_pattern="{{x}}={a} {{", recommendation_pattern="}}{a}{{"))
    rendered = registry.render("t.test", {"a": 1})
    assert rendered.message == "{x}=1 {" and rendered.recommendation == "}1{"


# ============================================================
# Unicode — texte brut, entrées CP1252 décodées, aucun échappement HTML
# ============================================================

def test_unicode_cp1252():
    decoded = b"d\xe9clar\xe9e : 205.00 \x80 \x95 l\x92AIFE \xd7".decode("cp1252")
    assert decoded == "déclarée : 205.00 € • l’AIFE ×"
    registry = _registry_with(_template(
        required_placeholders=frozenset({"a", "b"}),
        message_pattern="{a} / {b}",
        recommendation_pattern="• {b} •",
    ))
    rendered = registry.render("t.test", {"a": decoded, "b": "<tag> & 'quote' \"dq\""})
    assert rendered.message == "déclarée : 205.00 € • l’AIFE × / <tag> & 'quote' \"dq\""
    assert rendered.recommendation == "• <tag> & 'quote' \"dq\" •"
    assert "&lt;" not in rendered.message and "&amp;" not in rendered.message and "&#" not in rendered.message
    assert json.loads(json.dumps(rendered.message, ensure_ascii=False)) == rendered.message


# ============================================================
# fallback contrôlé — jamais de message vide ni de KeyError brut
# ============================================================

def test_fallback_controlled(monkeypatch):
    registry = _registry_with(_template(message_pattern="{a:.2f}"))
    with pytest.raises(TemplateRenderError, match="^MISSING_REQUIRED_PLACEHOLDER:a$"):
        registry.render("t.test", {})
    with pytest.raises(TemplateRenderError) as info:
        registry.render("t.test", {"a": "x"})
    assert str(info.value) == "TEMPLATE_FORMAT_ERROR" and info.value.__cause__ is not None
    with pytest.raises(TemplateRenderError, match="^UNKNOWN_TEMPLATE_ID$"):
        registry.render("nope", {"a": 1.0})
    # une défaillance du renderer remonte depuis la règle pilote : aucun message
    # vide ni violation métier de substitution n'est produit.
    class _Boom:
        def render(self, *args, **kwargs):
            raise TemplateRenderError("INJECTED")
    monkeypatch.setattr(business_rules, "PILOT_REGISTRY", _Boom())
    with pytest.raises(TemplateRenderError, match="^INJECTED$"):
        check_g1_01(Invoice(invoice_type_code="999"))
    with pytest.raises(TemplateRenderError, match="^INJECTED$"):
        check_br_s9(Invoice(tax_subtotals=[TaxSubtotal(1000.0, 205.0, 20.0, "S")]))
    monkeypatch.setattr(business_rules, "date", _frozen_date(2026, 9, 19))
    with pytest.raises(TemplateRenderError, match="^INJECTED$"):
        check_g1_07(Invoice(issue_date="2026-09-20"))


# ============================================================
# Pilotes — attentes littérales capturées avant migration (baseline R11)
# ============================================================

_BR_S9_REC_1000_20 = (
    "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
    "Calcul détaillé : 1000.00 × 20 / 100 = 200.00 €."
)
_G1_01_RECOMMENDATION = (
    "Utiliser un code de document autorisé par l’AIFE v3.1 (règle G1.01). Codes courants : "
    "• 380 (facture commerciale) • 381 (avoir) • 384 (facture rectificative) "
    "• 386 (acompte) La liste complète est disponible dans les spécifications AIFE v3.1."
)
_G1_07_RECOMMENDATION = (
    "Corriger la date d'émission (BT-2) au format YYYY-MM-DD avec une valeur antérieure "
    "ou égale à la date du jour."
)


def _br_s9_error(received, expected, message, recommendation, line):
    return {
        "code": "REJ_SEMAN", "rule_id": "BR-S-9", "bt": "BT-117",
        "field_name": "Montant de TVA (ventilation)", "xml_tag": "cbc:TaxAmount (TaxSubtotal)",
        "received_value": received, "expected_value": expected,
        "message": message, "recommendation": recommendation, "line": line,
    }


def _g1_01_error(received, message, line):
    return {
        "code": "REJ_SEMAN", "rule_id": "G1.01", "bt": "BT-3",
        "field_name": "Type de facture", "xml_tag": "cbc:InvoiceTypeCode",
        "received_value": received, "expected_value": None,
        "message": message, "recommendation": _G1_01_RECOMMENDATION, "line": line,
    }


def _g1_07_error(received, message, line):
    return {
        "code": "REJ_SEMAN", "rule_id": "G1.07", "bt": "BT-2",
        "field_name": "Date d'émission", "xml_tag": "cbc:IssueDate",
        "received_value": received, "expected_value": None,
        "message": message, "recommendation": _G1_07_RECOMMENDATION, "line": line,
    }


# (rule, label, input, xml_lines, frozen_today, expected_errors)
PILOT_BASELINE = [
    ("BR-S-9", "pass_exact", [(1000.0, 200.0, 20.0, "S")], {}, None, []),
    ("BR-S-9", "fail_simple", [(1000.0, 205.0, 20.0, "S")], {"total_tva": 42}, None, [
        _br_s9_error("205.0", "200.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 205.00 €. "
                     "Valeur calculée : 200.00 €. Base taxable (BT-116) : 1000.00 €. Taux de TVA (BT-119) : 20 %.",
                     _BR_S9_REC_1000_20, 42),
    ]),
    ("BR-S-9", "missing_tax_amount_ignored", [(1000.0, None, 20.0, "S")], {}, None, []),
    ("BR-S-9", "missing_rate_ignored", [(1000.0, 200.0, None, "S")], {}, None, []),
    ("BR-S-9", "non_numeric_ignored", [("abc", 200.0, 20.0, "S")], {}, None, []),
    ("BR-S-9", "string_numeric_converted", [("1000", "250", "20", "S")], {}, None, [
        _br_s9_error("250.0", "200.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 250.00 €. "
                     "Valeur calculée : 200.00 €. Base taxable (BT-116) : 1000.00 €. Taux de TVA (BT-119) : 20 %.",
                     _BR_S9_REC_1000_20, None),
    ]),
    ("BR-S-9", "multiple_subtotals_order",
     [(1000.0, 200.0, 20.0, "S"), (500.0, 60.0, 10.0, "S"), (100.0, 5.6, 5.5, "S")], {"total_tva": 99}, None, [
        _br_s9_error("60.0", "50.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 2 (BG-23). Valeur déclarée : 60.00 €. "
                     "Valeur calculée : 50.00 €. Base taxable (BT-116) : 500.00 €. Taux de TVA (BT-119) : 10 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : 500.00 × 10 / 100 = 50.00 €.", 99),
        _br_s9_error("5.6", "5.5",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 3 (BG-23). Valeur déclarée : 5.60 €. "
                     "Valeur calculée : 5.50 €. Base taxable (BT-116) : 100.00 €. Taux de TVA (BT-119) : 5.5 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : 100.00 × 5.5 / 100 = 5.50 €.", 99),
    ]),
    ("BR-S-9", "threshold_plus_0_01_float", [(1000.0, 200.01, 20.0, "S")], {}, None, []),
    ("BR-S-9", "threshold_minus_0_01_float", [(1000.0, 199.99, 20.0, "S")], {}, None, []),
    ("BR-S-9", "threshold_0_005_tolerated", [(1000.0, 200.005, 20.0, "S")], {}, None, []),
    ("BR-S-9", "threshold_0_02", [(1000.0, 200.02, 20.0, "S")], {}, None, [
        _br_s9_error("200.02", "200.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 200.02 €. "
                     "Valeur calculée : 200.00 €. Base taxable (BT-116) : 1000.00 €. Taux de TVA (BT-119) : 20 %.",
                     _BR_S9_REC_1000_20, None),
    ]),
    ("BR-S-9", "rate_2_1_and_big_base", [(1234567.891, 1.0, 2.1, "S")], {}, None, [
        _br_s9_error("1.0", "25925.93",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 1.00 €. "
                     "Valeur calculée : 25925.93 €. Base taxable (BT-116) : 1234567.89 €. Taux de TVA (BT-119) : 2.1 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : 1234567.89 × 2.1 / 100 = 25925.93 €.", None),
    ]),
    ("BR-S-9", "rate_zero", [(100.0, 3.0, 0.0, "E")], {}, None, [
        _br_s9_error("3.0", "0.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 3.00 €. "
                     "Valeur calculée : 0.00 €. Base taxable (BT-116) : 100.00 €. Taux de TVA (BT-119) : 0 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : 100.00 × 0 / 100 = 0.00 €.", None),
    ]),
    ("BR-S-9", "int_inputs", [(100, 30, 20, "S")], {}, None, [
        _br_s9_error("30.0", "20.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : 30.00 €. "
                     "Valeur calculée : 20.00 €. Base taxable (BT-116) : 100.00 €. Taux de TVA (BT-119) : 20 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : 100.00 × 20 / 100 = 20.00 €.", None),
    ]),
    ("BR-S-9", "negative_amounts", [(-100.0, -10.0, 20.0, "S")], {}, None, [
        _br_s9_error("-10.0", "-20.0",
                     "Montant de TVA (BT-117) incorrect dans la ventilation 1 (BG-23). Valeur déclarée : -10.00 €. "
                     "Valeur calculée : -20.00 €. Base taxable (BT-116) : -100.00 €. Taux de TVA (BT-119) : 20 %.",
                     "Corriger le montant de TVA en appliquant la formule : BT-117 = BT-116 × BT-119 / 100. "
                     "Calcul détaillé : -100.00 × 20 / 100 = -20.00 €.", None),
    ]),
    ("BR-S-9", "empty_list", [], {}, None, []),
    ("G1.01", "allowed_380", "380", {}, None, []),
    ("G1.01", "allowed_381", "381", {}, None, []),
    ("G1.01", "refused_999", "999", {"invoice_type_code": 7}, None, [
        _g1_01_error("999", "Le type de facture '999' n'est pas dans la liste officielle autorisée par l'AIFE.", 7),
    ]),
    ("G1.01", "none_ignored", None, {}, None, []),
    ("G1.01", "leading_space", " 380", {}, None, [
        _g1_01_error(" 380", "Le type de facture ' 380' n'est pas dans la liste officielle autorisée par l'AIFE.", None),
    ]),
    ("G1.01", "trailing_space", "380 ", {}, None, [
        _g1_01_error("380 ", "Le type de facture '380 ' n'est pas dans la liste officielle autorisée par l'AIFE.", None),
    ]),
    ("G1.01", "empty_string", "", {}, None, [
        _g1_01_error("", "Le type de facture '' n'est pas dans la liste officielle autorisée par l'AIFE.", None),
    ]),
    ("G1.01", "lowercase_text", "facture", {}, None, [
        _g1_01_error("facture", "Le type de facture 'facture' n'est pas dans la liste officielle autorisée par l'AIFE.", None),
    ]),
    ("G1.01", "unicode_text", "€<>&'", {}, None, [
        _g1_01_error("€<>&'", "Le type de facture '€<>&'' n'est pas dans la liste officielle autorisée par l'AIFE.", None),
    ]),
    ("G1.07", "yesterday_ok", "2026-09-18", {}, (2026, 9, 19), []),
    ("G1.07", "today_ok", "2026-09-19", {}, (2026, 9, 19), []),
    ("G1.07", "tomorrow_rejected", "2026-09-20", {"issue_date": 15}, (2026, 9, 19), [
        _g1_07_error("2026-09-20",
                     "La date d'émission (BT-2) '2026-09-20' est postérieure à la date de validation (2026-09-19). "
                     "Une facture ne peut pas avoir une date future.", 15),
    ]),
    ("G1.07", "far_future_rejected", "2099-01-15", {}, (2026, 9, 19), [
        _g1_07_error("2099-01-15",
                     "La date d'émission (BT-2) '2099-01-15' est postérieure à la date de validation (2026-09-19). "
                     "Une facture ne peut pas avoir une date future.", None),
    ]),
    ("G1.07", "none_ignored", None, {}, (2026, 9, 19), []),
    ("G1.07", "invalid_month_ignored", "2026-13-45", {}, (2026, 9, 19), []),
    ("G1.07", "invalid_format_ignored", "15/01/2024", {}, (2026, 9, 19), []),
    ("G1.07", "tomorrow_other_clock", "2026-10-13", {}, (2026, 10, 12), [
        _g1_07_error("2026-10-13",
                     "La date d'émission (BT-2) '2026-10-13' est postérieure à la date de validation (2026-10-12). "
                     "Une facture ne peut pas avoir une date future.", None),
    ]),
    ("G1.07", "year_1_edge", "0002-01-01", {}, (1, 12, 31), [
        _g1_07_error("0002-01-01",
                     "La date d'émission (BT-2) '0002-01-01' est postérieure à la date de validation (0001-12-31). "
                     "Une facture ne peut pas avoir une date future.", None),
    ]),
]

_PILOT_FUNCTIONS = {"BR-S-9": check_br_s9, "G1.01": check_g1_01, "G1.07": check_g1_07}


def _build_invoice(rule, value, xml_lines):
    if rule == "BR-S-9":
        return Invoice(tax_subtotals=[TaxSubtotal(*entry) for entry in value], xml_lines=dict(xml_lines))
    if rule == "G1.01":
        return Invoice(invoice_type_code=value, xml_lines=dict(xml_lines))
    return Invoice(issue_date=value, xml_lines=dict(xml_lines))


@pytest.mark.parametrize("rule, label, value, xml_lines, frozen_today, expected",
                         PILOT_BASELINE, ids=[f"{c[0]}:{c[1]}" for c in PILOT_BASELINE])
def test_pilot_matches_baseline(monkeypatch, rule, label, value, xml_lines, frozen_today, expected):
    if frozen_today is not None:
        monkeypatch.setattr(business_rules, "date", _frozen_date(*frozen_today))
    invoice = _build_invoice(rule, value, xml_lines)
    before = asdict(invoice)
    produced = _PILOT_FUNCTIONS[rule](invoice)
    assert [asdict(error) for error in produced] == expected, label
    assert all(isinstance(error, RuleError) for error in produced)
    assert asdict(invoice) == before  # modèle non muté


def test_pilot_baseline_covers_the_three_pilots_with_pass_and_fail_cases():
    for rule in ("BR-S-9", "G1.01", "G1.07"):
        cases = [c for c in PILOT_BASELINE if c[0] == rule]
        assert any(c[5] for c in cases) and any(not c[5] for c in cases), rule
    assert len(PILOT_BASELINE) == 34


def test_production_code_does_not_freeze_the_clock():
    assert business_rules.date is _datetime.date
    assert "date.today()" in inspect.getsource(check_g1_07)
    assert "date.fromisoformat(" in inspect.getsource(check_g1_07)


# ============================================================
# E2E — pipeline réel et JSON écrit, comparés à l'oracle V3 (36 cas, immuable)
# ============================================================

E2E_CASE_IDS = (
    "valid_ubl_valide_complet",      # document accepté
    "rules_erreur_metier_tva",       # rejet TVA (BR-S-9)
    "rules_a10_03_type_invalide",    # rejet type (G1.01)
    "rules_erreur_metier_date",      # rejet date (G1.07)
    "rules_a10_06_multiple_errors",  # les trois pilotes, ordre des erreurs
)


def _oracle():
    raw = ORACLE_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ORACLE_SHA256, "oracle V3 modifié : interdit"
    return json.loads(raw.decode("utf-8"))


def test_e2e_pilot_reports_match_v3_oracle(monkeypatch, tmp_path):
    monkeypatch.setattr(business_rules, "date", _frozen_date(2026, 9, 19))
    oracle = _oracle()
    seen_rules = set()
    for case_id in E2E_CASE_IDS:
        case = next(c for c in oracle["cases"] if c["case_id"] == case_id)
        path = PROJECT_ROOT / case["input_path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == case["input_sha256"], case_id
        report = validate_invoice(str(path), output_dir=str(tmp_path))
        legacy = {key: report[key] for key in LEGACY_KEYS}
        assert ISO_RE.match(legacy["date_validation"])
        legacy["date_validation"] = "<DATE_VALIDATION_NORMALIZED>"
        assert legacy == case["report"], case_id
        for key in LEGACY_KEYS:
            if key != "date_validation":
                assert type(report[key]) is type(case["report"][key]), (case_id, key)
        written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
        public = {k: v for k, v in report.items() if k != "_filepath"}
        assert written == public and list(written.keys()) == list(public.keys()), case_id
        for entry in report["erreurs"]:
            seen_rules.add(entry["regle"])
            assert entry["message"] and entry["recommandation"]
            assert "&lt;" not in entry["message"] and "&amp;" not in entry["message"]
    assert {"BR-S-9", "G1.01", "G1.07"} <= seen_rules


def test_e2e_accepted_document_executes_the_nineteen_rules(monkeypatch, tmp_path):
    monkeypatch.setattr(business_rules, "date", _frozen_date(2026, 9, 19))
    report = validate_invoice(str(PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"),
                              output_dir=str(tmp_path))
    assert report["code_statut"] == 250 and report["erreurs"] == []
    assert report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
    assert report["compliance_status"] == "COMPLIANT"


# ============================================================
# Isolation — 16 autres fonctions, constantes, dispatcher, frontière technique
# ============================================================

PILOT_FUNCTION_NAMES = ("check_br_s9", "check_g1_01", "check_g1_07")
OTHER_FUNCTION_NAMES = (
    "check_br1", "check_br2", "check_br3", "check_br5",
    "check_g1_05", "check_g1_09", "check_g1_10", "check_g1_14", "check_g1_24",
    "check_g1_36", "check_g2_01", "check_g2_31",
    "check_g1_12", "check_g1_15", "check_g1_16", "check_g6_25",
)
CANONICAL_IMPLEMENTATION_IDS = (
    "BR-1", "BR-2", "BR-3", "BR-5", "BR-S-9",
    "G1.01", "G1.05", "G1.07", "G1.09", "G1.10", "G1.14", "G1.24",
    "G1.36", "G2.01", "G2.31", "G1.12", "G1.15", "G1.16", "G6.25",
)
IMPLEMENTATION_FUNCTIONS = {
    "BR-1": "check_br1", "BR-2": "check_br2", "BR-3": "check_br3", "BR-5": "check_br5",
    "BR-S-9": "check_br_s9", "G1.01": "check_g1_01", "G1.05": "check_g1_05", "G1.07": "check_g1_07",
    "G1.09": "check_g1_09", "G1.10": "check_g1_10", "G1.14": "check_g1_14", "G1.24": "check_g1_24",
    "G1.36": "check_g1_36", "G2.01": "check_g2_01", "G2.31": "check_g2_31", "G1.12": "check_g1_12",
    "G1.15": "check_g1_15", "G1.16": "check_g1_16", "G6.25": "check_g6_25",
}


def test_sixteen_other_rules_do_not_use_the_renderer():
    assert len(OTHER_FUNCTION_NAMES) == 16
    for name in OTHER_FUNCTION_NAMES:
        names = _names_used(getattr(business_rules, name))
        assert "PILOT_REGISTRY" not in names and "render" not in names, name
        assert "RuleError" in names, name


def test_pilots_use_the_single_registry_api():
    for name in PILOT_FUNCTION_NAMES:
        function = getattr(business_rules, name)
        names = _names_used(function)
        assert "PILOT_REGISTRY" in names and "render" in names, name
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        assert not any(isinstance(node, ast.JoinedStr) for node in ast.walk(tree)), name
    assert not hasattr(mt, "render_message") and not hasattr(messages, "render_message")


def test_constants_and_rule_error_unchanged():
    assert business_rules.ALLOWED_INVOICE_TYPES == {
        "261", "380", "381", "384", "386", "389", "393", "396", "471", "472", "473",
        "500", "501", "502", "503",
    }
    assert business_rules.ALLOWED_TAX_RATES == {
        0, 0.9, 1.05, 1.75, 2.1, 5.5, 7, 8.5, 9.2, 9.6, 10, 13, 19.6, 20, 20.6,
    }
    assert business_rules.ALLOWED_TAX_CATEGORIES == {"AE", "E", "G", "K", "O", "S", "Z"}
    assert [f.name for f in fields(RuleError)] == [
        "code", "rule_id", "bt", "field_name", "xml_tag", "received_value", "expected_value",
        "message", "recommendation", "line",
    ]
    assert RuleError().code == "REJ_SEMAN" and RuleError().recommendation == "" and RuleError().line is None


def test_dispatcher_bindings_unchanged():
    # R14 : les 19 liaisons historiques restent les premières, dans le même
    # ordre et vers les mêmes fonctions ; les liaisons ajoutées sont exactement
    # celles du lot CreditNote puis, depuis R16-a, celles de la facture
    # EN 16931 (aucune autre).
    # R16-b — attendu actualisé (avant : les liaisons s'arrêtaient à celles de
    # la facture EN 16931) : s'y ajoutent, à la suite, les dix liaisons des
    # règles Peppol de la facture (aucune autre).
    # R16-b, lot 2 — attendu actualisé (avant : dix liaisons Peppol, 19 + 30 + 38 + 10 en tout) : les sept
    # liaisons des règles du lot 2 suivent celles du lot 1.
    from rules.common.en16931_creditnote import IMPLEMENTATION_IDS as creditnote_ids
    from rules.common.en16931_invoice import IMPLEMENTATION_IDS as invoice_ids
    from rules.profiles.peppol_bis_invoice import IMPLEMENTATION_IDS as peppol_ids
    # R18, lot 1 — attendu actualisé (avant : … == creditnote_ids + invoice_ids + peppol_ids) : les sept liaisons
    # des règles de la facture CII D16B suivent, et elles seules.
    from rules.common.en16931_cii_invoice import IMPLEMENTATION_IDS as cii_ids
    assert tuple(IMPLEMENTATION_BINDINGS)[:19] == CANONICAL_IMPLEMENTATION_IDS
    # R20, lot 1 — attendu actualisé (avant : … == creditnote_ids + invoice_ids + peppol_ids + cii_ids) : les dix liaisons
    # des règles Peppol de l'avoir suivent, et elles seules.
    from rules.profiles.peppol_bis_creditnote import IMPLEMENTATION_IDS as peppol_cn_ids
    assert tuple(IMPLEMENTATION_BINDINGS)[19:] == creditnote_ids + invoice_ids + peppol_ids + cii_ids + peppol_cn_ids
    # R16-b, lot 3 — attendu actualisé (avant : 17 liaisons Peppol, 19 + 30 + 38 + 17 en tout) : les neuf liaisons des
    # compléments syntaxiques du lot 3 suivent celles du lot 2.
    # R16-b, lot 4 — attendu actualisé (avant : 26 liaisons Peppol, 19 + 30 + 38 + 26 en tout) : les cinq liaisons des
    # règles de listes de codes du lot 4 suivent celles du lot 3.
    # R16-b, lot 5 — attendu actualisé (avant : 31 liaisons Peppol, 19 + 30 + 38 + 31 en tout) : les neuf liaisons des
    # règles de listes de codes du noyau CEN du lot 5 suivent celles du lot 4.
    # R18, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 liaisons en tout) : sept liaisons de la facture CII.
    # R18, lot 2 — attendu actualisé (avant : sept liaisons de la facture CII, 19 + 30 + 38 + 40 + 7 en tout) : les neuf
    # liaisons des gardes de cardinalité suivent celles du lot 1.
    # R18, lot 3 — attendu actualisé (avant : seize liaisons de la facture CII, 19 + 30 + 38 + 40 + 16 en tout) : vingt-cinq, les
    # neuf liaisons des gardes du lot 3 à la suite.
    # R18, lot 4 — attendu actualisé (avant : vingt-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 25 en tout) : trente-cinq,
    # les dix liaisons des règles de totaux du lot 4 à la suite.
    # R18, lot 5 — attendu actualisé (avant : trente-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 35 en tout) : quarante-cinq,
    # les dix liaisons des règles du lot 5 à la suite.
    # R18, lot 6 — attendu actualisé (avant : quarante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 45 en tout) :
    # cinquante-cinq, les dix liaisons des règles du lot 6 à la suite.
    # R18, lot 7 — attendu actualisé (avant : cinquante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 55 en tout) :
    # soixante-cinq, les dix liaisons des règles du lot 7 à la suite.
    # R18, lot 8 — attendu actualisé (avant : soixante-cinq liaisons de la facture CII, 19 + 30 + 38 + 40 + 65 en tout) :
    # soixante-quatorze, les neuf liaisons des règles du lot 8 à la suite.
    # R20, lot 1 — attendu actualisé (avant : 19 + 30 + 38 + 40 + 74 en tout) : dix liaisons des règles Peppol de l'avoir.
    # R20, lot 2 — attendu actualisé (avant : dix liaisons des règles Peppol de l'avoir, 19 + 30 + 38 + 40 + 74 + 10 en
    # tout) : dix-sept, les sept liaisons du lot 2 à la suite.
    # R20, lot 3 — attendu actualisé (avant : dix-sept liaisons des règles Peppol de l'avoir, 19 + 30 + 38 + 40 + 74
    # + 17 en tout) : vingt-sept, les dix liaisons du lot 3 à la suite.
    assert len(peppol_ids) == 40 and len(cii_ids) == 74 and len(peppol_cn_ids) == 27
    assert len(IMPLEMENTATION_BINDINGS) == 19 + 30 + 38 + 40 + 74 + 27
    for implementation_id, function_name in IMPLEMENTATION_FUNCTIONS.items():
        assert IMPLEMENTATION_BINDINGS[implementation_id] is getattr(business_rules, function_name)
    # R14 lot 4 : les trois listes historiques restent les premières, inchangées ;
    # les listes ajoutées sont exactement celles des règles CreditNote BR-CL-16 / BR-CL-18.
    assert dispatcher.available_code_list_ids()[:3] == (
        "ALLOWED_INVOICE_TYPES", "ALLOWED_TAX_RATES", "ALLOWED_TAX_CATEGORIES",
    )
    # R16-b, lot 4 — attendu actualisé (avant : les deux seules listes de l'avoir) : s'y ajoutent, à la suite, les quatre
    # listes des assertions CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24, lues par les règles Peppol de listes de codes
    # de la facture.
    # R16-b, lot 5 — attendu actualisé (avant : la liste s'arrêtait à « …BR_CL_24_MIME ») : s'y ajoutent, à la suite, les
    # sept listes nouvelles des règles du lot 5 ; les listes de BR-CL-16 et de BR-CL-18, que la facture Peppol lit aussi,
    # sont celles de l'avoir — exposées une seule fois, à leur place d'origine.
    # R18, lot 5 — attendu actualisé (avant : « [3:] », ces treize listes fermaient la liste exposée) : « [3:16] » — les
    # sept listes de codes de la facture CII D16B (autre ruleset, constantes propres) les suivent.
    assert dispatcher.available_code_list_ids()[3:16] == (
        "EN16931_1_3_16_BR_CL_16_UNCL4461", "EN16931_1_3_16_BR_CL_18_UNCL5305",
        "EN16931_1_3_16_BR_CL_19_UNCL5189", "EN16931_1_3_16_BR_CL_20_UNCL7161",
        "EN16931_1_3_16_BR_CL_06_UNCL2005", "EN16931_1_3_16_BR_CL_24_MIME",
        "EN16931_1_3_16_BR_CL_01_UNCL1001_INVOICE", "EN16931_1_3_16_BR_CL_03_ISO4217",
        "EN16931_1_3_16_BR_CL_04_ISO4217", "EN16931_1_3_16_BR_CL_14_ISO3166",
        "EN16931_1_3_16_BR_CL_17_UNCL5305", "EN16931_1_3_16_BR_CL_22_VATEX",
        "EN16931_1_3_16_BR_CL_23_UNECE_REC20_REC21",
    )
    assert dispatcher.available_code_list_ids()[16:] == (
        "EN16931_CII_1_3_16_BR_CL_01_UNCL1001", "EN16931_CII_1_3_16_BR_CL_03_ISO4217",
        "EN16931_CII_1_3_16_BR_CL_04_ISO4217", "EN16931_CII_1_3_16_BR_CL_14_ISO3166",
        "EN16931_CII_1_3_16_BR_CL_16_UNCL4461", "EN16931_CII_1_3_16_BR_CL_17_UNCL5305",
        "EN16931_CII_1_3_16_BR_CL_18_UNCL5305",
    )


def test_pilot_registry_contains_exactly_three_business_templates():
    assert PILOT_REGISTRY.template_ids() == (LEGACY_BR_S9_TEMPLATE_ID, LEGACY_G1_01_TEMPLATE_ID,
                                             LEGACY_G1_07_TEMPLATE_ID)
    assert (LEGACY_BR_S9_TEMPLATE_ID, LEGACY_G1_01_TEMPLATE_ID, LEGACY_G1_07_TEMPLATE_ID) == (
        "legacy.BR-S-9", "legacy.G1.01", "legacy.G1.07")
    assert tuple(t.template_id for t in PILOT_TEMPLATES) == PILOT_REGISTRY.template_ids()
    for template in PILOT_TEMPLATES:
        assert template.message_type == "BUSINESS"
        assert template.optional_placeholders == frozenset() and dict(template.optional_defaults) == {}
    fresh = build_pilot_registry()
    assert fresh is not PILOT_REGISTRY and fresh.template_ids() == PILOT_REGISTRY.template_ids()
    assert messages.TemplateRegistry is TemplateRegistry and messages.PILOT_REGISTRY is PILOT_REGISTRY


def test_renderer_failure_stays_technical_in_dispatcher(monkeypatch):
    class _Boom:
        def render(self, *args, **kwargs):
            raise TemplateRenderError("INJECTED")
    monkeypatch.setattr(business_rules, "PILOT_REGISTRY", _Boom())
    invoice = Invoice(invoice_type_code="999")
    resolution = RulesetResolution(
        declared_rulesets=("AIFE_BASE_INVOICE_V3_19",),
        executable_rulesets=("AIFE_BASE_INVOICE_V3_19",),
        supported=True, reason=ResolutionReason.OK,
    )
    with pytest.raises(DispatchError) as info:
        dispatch_rules(invoice, resolution)
    assert info.value.code == "RULE_IMPLEMENTATION_FAILED"
    assert info.value.implementation_id == "G1.01"
    assert isinstance(info.value.__cause__, TemplateRenderError)
    assert info.value.partial.executed_rulesets == ()


def test_renderer_failure_stays_technical_in_engine(monkeypatch, tmp_path):
    class _Boom:
        def render(self, *args, **kwargs):
            raise TemplateRenderError("INJECTED")
    monkeypatch.setattr(business_rules, "PILOT_REGISTRY", _Boom())
    report = validate_invoice(
        str(PROJECT_ROOT / "data" / "a10_tests" / "invalid" / "ubl_invalid_03_type_invalide.xml"),
        output_dir=str(tmp_path),
    )
    assert report["processing_status"] == "TECHNICAL_FAILURE"
    assert report["compliance_status"] == "NOT_EVALUATED"
    assert report["ruleset_used"] == [] and report["code_statut"] == 251
    assert all(entry["message"] for entry in report["erreurs"])
    assert not any(entry.get("regle") == "G1.01" for entry in report["erreurs"])
