# messages/message_templates.py
# R12 — Moteur de templates de messages (pilote).
#
# Contrat : guide canonique §9.2 (types MessageTemplate / RenderedMessage,
# TemplateRegistry.register / render, TemplateRegistrationError /
# TemplateRenderError) et WP04 §9 D (décisions d'implémentation 1–7).
#
# - API canonique unique : TemplateRegistry.render(template_id, values).
#   Aucune seconde API de rendu (render_message est historique/supplantée).
# - Motifs = données de développement contrôlées : placeholders nommés simples
#   uniquement ([A-Za-z_][A-Za-z0-9_]*), accolades échappées permises ; champs
#   positionnels/vides, accès attribut/index, conversions !r/!s/!a et formats
#   imbriqués refusés à l'enregistrement. Aucun eval, aucun moteur externe.
# - Rendu texte brut Unicode, sans échappement HTML : l'échappement reste la
#   responsabilité du support d'affichage existant.
# - Les valeurs numériques et dates restent typées jusqu'à format_map : les
#   formats scalaires (.2f, g, dates) s'appliquent aux objets, jamais à leur
#   conversion en chaîne. Seuls les scalaires admis dont les points d'entrée de
#   formatage sont ceux du type de base sont acceptés (valeurs et defaults) :
#   une sous-classe substituant __format__/__str__ (ou les méthodes de date
#   appelées dynamiquement) est refusée avant tout appel.
# - Fallback contrôlé = TemplateRenderError (jamais un message vide, jamais un
#   KeyError brut). Une erreur de rendu est une défaillance technique traitée
#   par la frontière existante de l'orchestration (dispatcher R9).
# - Initialisation sans I/O ni réseau ; aucune mutation du modèle métier.
#
# Trois templates pilotes (IDs internes legacy.BR-S-9 / legacy.G1.01 /
# legacy.G1.07) reproduisent exactement les textes historiques de
# rules/business_rules.py ; les rule_id publics restent inchangés.

from __future__ import annotations

import re
from collections.abc import Iterable as _IterableABC
from collections.abc import Mapping as _MappingABC
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from string import Formatter
from types import MappingProxyType
from typing import Mapping, Union

__all__ = [
    "TemplateScalar",
    "MESSAGE_TYPES",
    "MessageTemplate",
    "RenderedMessage",
    "TemplateRegistrationError",
    "TemplateRenderError",
    "TemplateRegistry",
    "LEGACY_BR_S9_TEMPLATE_ID",
    "LEGACY_G1_01_TEMPLATE_ID",
    "LEGACY_G1_07_TEMPLATE_ID",
    "PILOT_TEMPLATES",
    "build_pilot_registry",
    "PILOT_REGISTRY",
    "en16931_template_id",
    "EN16931_CREDITNOTE_TEMPLATES",
    "build_en16931_registry",
    "EN16931_REGISTRY",
]


# ============================================================
# Types et exceptions — guide §9.2
# ============================================================

TemplateScalar = Union[str, int, float, Decimal, date, datetime]

MESSAGE_TYPES: frozenset[str] = frozenset({"BUSINESS", "XSD", "TECHNICAL", "OCR"})

# Scalaires admis et points d'entrée de formatage qui doivent rester ceux du type
# de base. bool est une sous-classe de int : refusé explicitement comme scalaire
# numérique du pilote ; bytes et tout objet doté d'un __format__ arbitraire sont
# refusés. Une sous-classe d'un scalaire admis n'est acceptée que si elle ne
# substitue aucun des hooks ci-dessous (__format__, __str__ appelé par un format
# vide, et pour les dates les méthodes que CPython appelle dynamiquement lors du
# formatage) ; une sous-classe qui ne redéfinit que d'autres méthodes (par
# exemple une horloge figée redéfinissant today()) reste admise. Le refus a lieu
# avant tout appel de ces méthodes. L'ordre place datetime avant date.
_DATE_FORMAT_HOOKS = ("__format__", "__str__", "isoformat", "strftime", "timetuple")
_SCALAR_FORMAT_HOOKS: tuple[tuple[type, tuple[str, ...]], ...] = (
    (datetime, _DATE_FORMAT_HOOKS),
    (date, _DATE_FORMAT_HOOKS),
    (Decimal, ("__format__", "__str__")),
    (float, ("__format__", "__str__")),
    (int, ("__format__", "__str__")),
    (str, ("__format__", "__str__")),
)

# Nom de placeholder simple ; contrôlé par fullmatch (un nom suivi d'un saut de
# ligne ou d'un autre caractère n'est jamais accepté).
_PLACEHOLDER_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class TemplateRegistrationError(ValueError):
    """Refus contrôlé à l'enregistrement d'un template (code stable en message)."""


class TemplateRenderError(ValueError):
    """Refus contrôlé au rendu (code stable en message ; cause chaînée si format)."""


@dataclass(frozen=True)
class MessageTemplate:
    template_id: str
    message_type: str  # BUSINESS | XSD | TECHNICAL | OCR
    required_placeholders: frozenset[str]
    optional_placeholders: frozenset[str]
    optional_defaults: Mapping[str, TemplateScalar]
    message_pattern: str
    recommendation_pattern: str | None


@dataclass(frozen=True)
class RenderedMessage:
    template_id: str
    message: str
    recommendation: str | None
    used_placeholders: tuple[str, ...]


# ============================================================
# Contrôles internes (aucune donnée métier inventée)
# ============================================================

def _is_scalar(value: object) -> bool:
    """Vrai si la valeur est un scalaire admis dont les points d'entrée de
    formatage sont exactement ceux du type de base (aucun hook substitué par une
    sous-classe). Aucune méthode de la valeur n'est appelée ici."""
    if isinstance(value, bool):
        return False
    value_type = type(value)
    for base, hooks in _SCALAR_FORMAT_HOOKS:
        if isinstance(value, base):
            return all(getattr(value_type, hook) is getattr(base, hook) for hook in hooks)
    return False


def _validated_names(names: object, where: str) -> frozenset[str]:
    if isinstance(names, (str, bytes)) or not isinstance(names, _IterableABC):
        raise TemplateRegistrationError("INVALID_PLACEHOLDER_SET:" + where)
    validated: set[str] = set()
    for name in names:
        if not isinstance(name, str) or _PLACEHOLDER_NAME_RE.fullmatch(name) is None:
            raise TemplateRegistrationError("INVALID_PLACEHOLDER_NAME:" + where)
        validated.add(name)
    return frozenset(validated)


def _pattern_fields(pattern: str, where: str) -> frozenset[str]:
    """Analyse un motif avec string.Formatter et n'admet que des champs nommés
    simples. Toute syntaxe non contrôlée est refusée à l'enregistrement."""
    try:
        parsed = list(Formatter().parse(pattern))
    except ValueError as exc:
        raise TemplateRegistrationError("INVALID_PATTERN_SYNTAX:" + where) from exc
    fields: set[str] = set()
    for _literal, field_name, format_spec, conversion in parsed:
        if field_name is None:
            continue  # texte littéral, y compris accolades échappées {{ }}
        if conversion is not None:
            raise TemplateRegistrationError("CONVERSION_NOT_ALLOWED:" + where)
        if _PLACEHOLDER_NAME_RE.fullmatch(field_name) is None:
            # couvre les champs positionnels/vides, les attributs (a.b), les index
            # (a[0]) et tout nom non entièrement conforme (par exemple "a\n")
            raise TemplateRegistrationError("INVALID_PLACEHOLDER_NAME:" + where)
        if format_spec and ("{" in format_spec or "}" in format_spec):
            raise TemplateRegistrationError("NESTED_FORMAT_NOT_ALLOWED:" + where)
        fields.add(field_name)
    return frozenset(fields)


# ============================================================
# Registry — API canonique unique
# ============================================================

class TemplateRegistry:
    """Registre de templates. register() valide intégralement avant d'insérer
    (aucune modification partielle en cas de refus) ; render() produit un
    RenderedMessage typé ou lève TemplateRenderError."""

    def __init__(self) -> None:
        self._templates: dict[str, MessageTemplate] = {}

    def template_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._templates))

    def get_template(self, template_id: str) -> MessageTemplate:
        try:
            return self._templates[template_id]
        except (KeyError, TypeError) as exc:
            raise TemplateRenderError("UNKNOWN_TEMPLATE_ID") from exc

    def __contains__(self, template_id: object) -> bool:
        return isinstance(template_id, str) and template_id in self._templates

    def register(self, template: MessageTemplate) -> None:
        if not isinstance(template, MessageTemplate):
            raise TemplateRegistrationError("INVALID_TEMPLATE_TYPE")
        template_id = template.template_id
        if not isinstance(template_id, str) or not template_id:
            raise TemplateRegistrationError("EMPTY_TEMPLATE_ID")
        if template_id in self._templates:
            raise TemplateRegistrationError("DUPLICATE_TEMPLATE_ID")
        if not isinstance(template.message_type, str) or template.message_type not in MESSAGE_TYPES:
            raise TemplateRegistrationError("INVALID_MESSAGE_TYPE")
        if not isinstance(template.message_pattern, str) or not template.message_pattern:
            raise TemplateRegistrationError("EMPTY_MESSAGE_PATTERN")
        recommendation_pattern = template.recommendation_pattern
        if recommendation_pattern is not None and not isinstance(recommendation_pattern, str):
            raise TemplateRegistrationError("INVALID_RECOMMENDATION_PATTERN")

        required = _validated_names(template.required_placeholders, "required")
        optional = _validated_names(template.optional_placeholders, "optional")
        if required & optional:
            raise TemplateRegistrationError(
                "OVERLAPPING_PLACEHOLDERS:" + ",".join(sorted(required & optional))
            )

        fields = _pattern_fields(template.message_pattern, "message")
        if recommendation_pattern is not None:
            fields = fields | _pattern_fields(recommendation_pattern, "recommendation")
        allowed = required | optional
        if not fields <= allowed:
            raise TemplateRegistrationError(
                "UNDECLARED_PLACEHOLDER:" + ",".join(sorted(fields - allowed))
            )

        defaults = template.optional_defaults
        if isinstance(defaults, (str, bytes)) or not isinstance(defaults, _MappingABC):
            raise TemplateRegistrationError("INVALID_DEFAULTS_MAPPING")
        default_keys: set[str] = set()
        for key, value in defaults.items():
            if not isinstance(key, str) or key not in optional:
                raise TemplateRegistrationError("DEFAULT_FOR_NON_OPTIONAL_PLACEHOLDER")
            if not _is_scalar(value):
                raise TemplateRegistrationError("INVALID_DEFAULT_VALUE:" + key)
            default_keys.add(key)
        missing_defaults = (fields & optional) - default_keys
        if missing_defaults:
            raise TemplateRegistrationError(
                "OPTIONAL_PLACEHOLDER_WITHOUT_DEFAULT:" + ",".join(sorted(missing_defaults))
            )

        # Copie défensive et immuable des defaults : une mutation ultérieure du
        # mapping fourni par l'appelant n'atteint jamais le template enregistré.
        frozen_defaults: Mapping[str, TemplateScalar] = MappingProxyType(dict(defaults))
        self._templates[template_id] = replace(
            template,
            required_placeholders=required,
            optional_placeholders=optional,
            optional_defaults=frozen_defaults,
        )

    def render(self, template_id: str, values: Mapping[str, TemplateScalar]) -> RenderedMessage:
        if not isinstance(template_id, str):
            raise TemplateRenderError("INVALID_TEMPLATE_ID")
        template = self._templates.get(template_id)
        if template is None:
            raise TemplateRenderError("UNKNOWN_TEMPLATE_ID")
        if isinstance(values, (str, bytes)) or not isinstance(values, _MappingABC):
            raise TemplateRenderError("INVALID_VALUES_MAPPING")

        keys: set[str] = set()
        for key in values.keys():
            if not isinstance(key, str):
                raise TemplateRenderError("INVALID_PLACEHOLDER_KEY")
            keys.add(key)
        missing = template.required_placeholders - keys
        if missing:
            raise TemplateRenderError("MISSING_REQUIRED_PLACEHOLDER:" + ",".join(sorted(missing)))
        unknown = keys - (template.required_placeholders | template.optional_placeholders)
        if unknown:
            raise TemplateRenderError("UNKNOWN_PLACEHOLDER:" + ",".join(sorted(unknown)))
        for key in sorted(keys):
            if not _is_scalar(values[key]):
                raise TemplateRenderError("INVALID_PLACEHOLDER_VALUE:" + key)

        # Les valeurs restent typées : .2f, :g et les formats de date s'appliquent
        # aux nombres/dates eux-mêmes, jamais à une conversion str préalable.
        merged: dict[str, TemplateScalar] = dict(template.optional_defaults)
        merged.update(values)
        try:
            message = template.message_pattern.format_map(merged)
            recommendation = (
                template.recommendation_pattern.format_map(merged)
                if template.recommendation_pattern is not None
                else None
            )
        except (KeyError, IndexError, AttributeError, TypeError, ValueError, OverflowError) as exc:
            raise TemplateRenderError("TEMPLATE_FORMAT_ERROR") from exc
        return RenderedMessage(
            template_id=template.template_id,
            message=message,
            recommendation=recommendation,
            used_placeholders=tuple(sorted(values)),
        )


# ============================================================
# Templates pilotes — textes historiques exacts (rules/business_rules.py)
# ============================================================

LEGACY_BR_S9_TEMPLATE_ID = "legacy.BR-S-9"
LEGACY_G1_01_TEMPLATE_ID = "legacy.G1.01"
LEGACY_G1_07_TEMPLATE_ID = "legacy.G1.07"

_NO_DEFAULTS: Mapping[str, TemplateScalar] = MappingProxyType({})

PILOT_TEMPLATES: tuple[MessageTemplate, ...] = (
    # BR-S-9 — valeurs déjà calculées par la règle : numéro de ventilation (int),
    # tva / expected / base / taux (float) ; formats .2f et :g historiques.
    MessageTemplate(
        template_id=LEGACY_BR_S9_TEMPLATE_ID,
        message_type="BUSINESS",
        required_placeholders=frozenset({"ventilation", "tva", "expected", "base", "taux"}),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=(
            "Montant de TVA (BT-117) incorrect dans la ventilation {ventilation} (BG-23). "
            "Valeur déclarée : {tva:.2f} €. "
            "Valeur calculée : {expected:.2f} €. "
            "Base taxable (BT-116) : {base:.2f} €. "
            "Taux de TVA (BT-119) : {taux:g} %."
        ),
        recommendation_pattern=(
            "Corriger le montant de TVA en appliquant la formule : "
            "BT-117 = BT-116 × BT-119 / 100. "
            "Calcul détaillé : {base:.2f} × {taux:g} / 100 = {expected:.2f} €."
        ),
    ),
    # G1.01 — code de type de facture reçu (str) ; recommandation statique avec
    # apostrophe typographique et puces historiques.
    MessageTemplate(
        template_id=LEGACY_G1_01_TEMPLATE_ID,
        message_type="BUSINESS",
        required_placeholders=frozenset({"invoice_type_code"}),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=(
            "Le type de facture '{invoice_type_code}' "
            "n'est pas dans la liste officielle autorisée par l'AIFE."
        ),
        recommendation_pattern=(
            "Utiliser un code de document autorisé par l’AIFE v3.1 (règle G1.01). "
            "Codes courants : "
            "• 380 (facture commerciale) "
            "• 381 (avoir) "
            "• 384 (facture rectificative) "
            "• 386 (acompte) "
            "La liste complète est disponible dans les spécifications AIFE v3.1."
        ),
    ),
    # G1.07 — date d'émission reçue (str ISO) et date de validation (date typée,
    # rendue par str(date) = ISO, comme l'historique today.isoformat()).
    MessageTemplate(
        template_id=LEGACY_G1_07_TEMPLATE_ID,
        message_type="BUSINESS",
        required_placeholders=frozenset({"issue_date", "validation_date"}),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=(
            "La date d'émission (BT-2) '{issue_date}' est postérieure "
            "à la date de validation ({validation_date}). "
            "Une facture ne peut pas avoir une date future."
        ),
        recommendation_pattern=(
            "Corriger la date d'émission (BT-2) au format YYYY-MM-DD "
            "avec une valeur antérieure ou égale à la date du jour."
        ),
    ),
)


def build_pilot_registry() -> TemplateRegistry:
    """Construit un registre contenant exactement les trois templates pilotes
    (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in PILOT_TEMPLATES:
        registry.register(template)
    return registry


PILOT_REGISTRY: TemplateRegistry = build_pilot_registry()


# ============================================================
# Templates EN 16931 — avoir UBL, R14 (ajout ; pilotes inchangés)
# ============================================================
# Textes spécifiés par le référentiel V1.2.5
# (02_PROFILS/EN16931_CORE_UBL_CREDITNOTE/SPEC_TEMPLATES_MESSAGES.csv), un
# template par règle, identifiant « en16931.<rule_id> ». Registre distinct du
# registre pilote : PILOT_REGISTRY contient toujours exactement trois templates.
# Lorsque l'assertion officielle porte sur l'existence d'un élément
# (exists(...)), le texte dit « absent » et non « absent ou vide ».
# `occurrence` (facultatif) précise l'élément répété concerné (ventilation de
# TVA, ligne d'avoir) ; il est vide pour une règle d'en-tête.

_EN16931_PRESENCE_REQUIRED = frozenset({"rule_id", "document_label", "xpath"})
_EN16931_OCCURRENCE_DEFAULT: Mapping[str, TemplateScalar] = MappingProxyType({"occurrence": ""})

_EN16931_RECOMMENDATION = (
    "Renseigner {subject} à l'emplacement {{xpath}} avec la valeur attendue par "
    "votre système de facturation ; ne pas inventer de valeur."
)

# (rule_id, objet de la règle, zone du document, formulation du défaut)
_EN16931_PRESENCE_RULES: tuple[tuple[str, str, str, str], ...] = (
    # Lot 1 — en-tête et parties
    ("BR-02", "le numéro de document (BT-1)", "en-tête", "absent ou vide"),
    ("BR-04", "le code de type de document (BT-3)", "en-tête", "absent ou vide"),
    ("BR-05", "le code de devise du document (BT-5)", "en-tête", "absent ou vide"),
    ("BR-06", "le nom du vendeur (BT-27)", "AccountingSupplierParty", "absent ou vide"),
    ("BR-07", "le nom de l'acheteur (BT-44)", "AccountingCustomerParty", "absent ou vide"),
    ("BR-08", "l'adresse postale du vendeur (BG-5)", "AccountingSupplierParty", "absent"),
    ("BR-09", "le code pays de l'adresse du vendeur (BT-40)", "PostalAddress/Country", "absent ou vide"),
    ("BR-10", "l'adresse postale de l'acheteur (BG-8)", "AccountingCustomerParty", "absent"),
    # Lot 2 — totaux et ventilation de TVA
    ("BR-12", "la somme des montants nets de lignes (BT-106)", "LegalMonetaryTotal/LineExtensionAmount", "absent"),
    ("BR-13", "le montant total hors TVA (BT-109)", "LegalMonetaryTotal/TaxExclusiveAmount", "absent"),
    ("BR-14", "le montant total TTC (BT-112)", "LegalMonetaryTotal/TaxInclusiveAmount", "absent"),
    ("BR-45", "la base imposable de la ventilation TVA (BT-116)", "TaxTotal/TaxSubtotal/TaxableAmount", "absent"),
)


def en16931_template_id(rule_id: str) -> str:
    """Identifiant de template d'une règle EN 16931 (« en16931.BR-02 »)."""
    return "en16931." + rule_id


def _en16931_template(rule_id: str, required: frozenset, message: str, recommendation: str,
                      optional: Mapping[str, TemplateScalar] = _EN16931_OCCURRENCE_DEFAULT) -> MessageTemplate:
    return MessageTemplate(
        template_id=en16931_template_id(rule_id),
        message_type="BUSINESS",
        required_placeholders=required,
        optional_placeholders=frozenset(optional),
        optional_defaults=optional,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )


_EN16931_SPECIFIC_TEMPLATES: tuple[MessageTemplate, ...] = (
    # Lot 2 — BR-47 / BR-48 : la cause (élément absent, ou catégorie non
    # rattachée au régime « VAT ») est fournie par la règle.
    _en16931_template(
        "BR-47", frozenset({"rule_id", "document_label", "xpath", "occurrence", "cause"}),
        "[{rule_id}] le code de catégorie TVA de la ventilation (BT-118) est obligatoire : "
        "{cause} dans {document_label} ({occurrence}).",
        "Renseigner le code de catégorie de TVA (TaxCategory/ID) et le régime « VAT » "
        "(TaxCategory/TaxScheme/ID) de la ventilation à l'emplacement {xpath} ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-48", frozenset({"rule_id", "document_label", "xpath", "occurrence", "cause"}),
        "[{rule_id}] le taux de TVA de la ventilation (BT-119) est obligatoire, sauf pour la "
        "catégorie O (hors champ) : {cause} dans {document_label} ({occurrence}).",
        "Renseigner le taux de TVA (TaxCategory/Percent) de la ventilation à l'emplacement {xpath} ; "
        "pour la catégorie O (hors champ de la TVA) le taux est omis ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
)

# Lot 3 — lignes d'avoir : (rule_id, donnée exigée, formulation du défaut).
# `line_label` désigne la ligne par sa position et son identifiant lorsqu'il
# est lisible (« Ligne d'avoir n° 2 (identifiant « 2 ») »).
_EN16931_LINE_RULES: tuple[tuple[str, str, str], ...] = (
    ("BR-21", "l'identifiant de ligne (BT-126)", "manque ou est vide"),
    ("BR-22", "la quantité créditée (BT-129)", "manque"),
    ("BR-24", "le montant net de ligne (BT-131)", "manque"),
    ("BR-25", "le nom de l'article (BT-153)", "manque ou est vide"),
    ("BR-26", "le prix net unitaire de l'article (BT-146)", "manque"),
)

_EN16931_SPECIFIC_TEMPLATES += tuple(
    _en16931_template(
        rule_id, frozenset({"rule_id", "document_label", "xpath", "line_label"}),
        "[{rule_id}] {line_label} : " + subject + " est obligatoire et " + defect + " dans {document_label}.",
        "Compléter " + subject + " sur cette ligne à l'emplacement {xpath} et vérifier que chaque ligne "
        "du document porte cette donnée ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    )
    for rule_id, subject, defect in _EN16931_LINE_RULES
)

# Lot 4 — période, devise de TVA, paiement, compléments et listes de codes.
_EN16931_SPECIFIC_TEMPLATES += (
    _en16931_template(
        "BR-29", frozenset({"rule_id", "document_label", "xpath", "period_label", "start_date", "end_date"}),
        "[{rule_id}] La période de facturation {period_label} est incohérente dans {document_label} : "
        "la date de fin {end_date} (BT-74) est antérieure à la date de début {start_date} (BT-73).",
        "Corriger les dates de la période de facturation à l'emplacement {xpath} : la date de fin doit être "
        "postérieure ou égale à la date de début ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-53", frozenset({"rule_id", "document_label", "xpath", "tax_currency"}),
        "[{rule_id}] Une devise de TVA « {tax_currency} » (BT-6) est indiquée dans {document_label}, mais aucun "
        "montant total de TVA exprimé dans cette devise (BT-111) n'est présent.",
        "Ajouter un montant total de TVA (cac:TaxTotal/cbc:TaxAmount) exprimé dans la devise « {tax_currency} », "
        "ou retirer cbc:TaxCurrencyCode ({xpath}) s'il n'est pas requis ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-50", frozenset({"rule_id", "document_label", "xpath", "occurrence", "code"}),
        "[{rule_id}] Un virement est indiqué ({occurrence}, code {code}) avec un compte de paiement sans "
        "identifiant (BT-84) dans {document_label}.",
        "Renseigner l'identifiant du compte à créditer (IBAN ou numéro de compte, BT-84) à l'emplacement {xpath}, "
        "ou retirer le compte de paiement s'il ne s'applique pas ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "UBL-SR-44", frozenset({"rule_id", "document_label", "xpath", "values"}),
        "[{rule_id}] Plusieurs références de paiement différentes ({values}) sont déclarées dans "
        "{document_label} : une seule référence de paiement (cbc:PaymentID, BT-83) est admise.",
        "Unifier la référence de paiement sur tous les moyens de paiement ({xpath}) ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "UBL-SR-47", frozenset({"rule_id", "document_label", "xpath", "values"}),
        "[{rule_id}] Les codes de moyen de paiement diffèrent ({values}) dans {document_label} : tous les "
        "moyens de paiement doivent porter le même code (cbc:PaymentMeansCode, BT-81).",
        "Harmoniser le code de moyen de paiement sur tous les moyens de paiement ({xpath}) ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-CL-16", frozenset({"rule_id", "document_label", "xpath", "occurrence", "code"}),
        "[{rule_id}] Le code de moyen de paiement « {code} » ({occurrence}) n'appartient pas à la liste de "
        "codes admise (UNCL4461) dans {document_label}.",
        "Utiliser un code de la liste UNCL4461 (par exemple 30 pour un virement, 58 pour un virement SEPA) "
        "à l'emplacement {xpath} ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-CL-18", frozenset({"rule_id", "document_label", "xpath", "line_label", "code"}),
        "[{rule_id}] {line_label} : le code de catégorie de TVA de l'article « {code} » n'appartient pas à la "
        "liste de codes admise (UNCL5305 : AE, L, M, E, S, Z, G, O, K, B) dans {document_label}.",
        "Utiliser un code de catégorie de TVA de cette liste à l'emplacement {xpath} ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
)

# Lot 5 — calculs et cohérence. `detail` est construit par la règle à partir
# des montants tels que déclarés et de la valeur recalculée.
_EN16931_SPECIFIC_TEMPLATES += (
    _en16931_template(
        "BR-CO-13", frozenset({"rule_id", "document_label", "xpath", "detail"}),
        "[{rule_id}] Le montant total hors TVA (BT-109) de {document_label} est incohérent : {detail}.",
        "Vérifier la somme des lignes (BT-106), le total des remises (BT-107) et le total des charges (BT-108), "
        "puis corriger le montant total hors TVA (BT-109) ou l'opérande erroné à l'emplacement {xpath} ; "
        "ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-CO-15", frozenset({"rule_id", "document_label", "xpath", "detail"}),
        "[{rule_id}] Le montant total TTC (BT-112) de {document_label} est incohérent : {detail}.",
        "Vérifier le montant total hors TVA (BT-109) et le montant total de TVA dans la devise du document "
        "(BT-110), puis corriger le montant total TTC (BT-112) ou l'opérande erroné à l'emplacement {xpath} ; "
        "ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-S-09", frozenset({"rule_id", "document_label", "xpath", "occurrence", "detail"}),
        "[{rule_id}] Ventilation de TVA au taux normal (catégorie S, {occurrence}) de {document_label} : {detail}.",
        "Recalculer le montant de TVA de la ventilation (base imposable × taux ÷ 100) et corriger le montant "
        "de TVA (BT-117) ou ses opérandes à l'emplacement {xpath} ; ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
    _en16931_template(
        "BR-E-01", frozenset({"rule_id", "document_label", "xpath", "detail"}),
        "[{rule_id}] {detail} dans {document_label}.",
        "Ajouter une seule ventilation de TVA de catégorie E (base imposable, montant de TVA 0, motif "
        "d'exonération) à l'emplacement {xpath}, ou corriger les catégories de TVA déclarées ; "
        "ne pas inventer de valeur.",
        optional=_NO_DEFAULTS,
    ),
)

EN16931_CREDITNOTE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    _en16931_template(
        rule_id, _EN16931_PRESENCE_REQUIRED,
        "[{rule_id}] " + subject + " est obligatoire : l'élément est " + defect
        + " dans {document_label} (" + zone + "{occurrence}).",
        _EN16931_RECOMMENDATION.format(subject=subject),
    )
    for rule_id, subject, zone, defect in _EN16931_PRESENCE_RULES
) + _EN16931_SPECIFIC_TEMPLATES


def build_en16931_registry() -> TemplateRegistry:
    """Registre des templates EN 16931 livrés (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in EN16931_CREDITNOTE_TEMPLATES:
        registry.register(template)
    return registry


EN16931_REGISTRY: TemplateRegistry = build_en16931_registry()
