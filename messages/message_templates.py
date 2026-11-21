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
    "EN16931_INVOICE_TEMPLATES",
    "build_en16931_invoice_registry",
    "EN16931_INVOICE_REGISTRY",
    "peppol_template_id",
    "PEPPOL_INVOICE_TEMPLATES",
    "build_peppol_invoice_registry",
    "PEPPOL_INVOICE_REGISTRY",
    "PEPPOL_CREDITNOTE_TEMPLATES",
    "build_peppol_creditnote_registry",
    "PEPPOL_CREDITNOTE_REGISTRY",
    "cii_template_id",
    "CII_INVOICE_TEMPLATES",
    "build_cii_invoice_registry",
    "CII_INVOICE_REGISTRY",
    "CII_TOTAL_GUARD_TEMPLATE_ID",
    "CII_CODE_LIST_TEMPLATE_ID", "CII_CODE_LIST_EMPTY_TEMPLATE_ID", "CII_CODE_LIST_WRITING_TEMPLATE_ID",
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
# Registre distinct du registre pilote : PILOT_REGISTRY contient toujours
# exactement trois templates.
#
# Rédaction (R14-FINAL) : le message dit ce qui ne va pas, la recommandation
# dit quoi corriger, en français courant, pour un lecteur qui ne connaît ni
# XML ni la norme. Aucun identifiant de règle, aucun code de champ ni chemin
# XML dans ces textes : ils sont publiés à part dans le rapport (règle, champ,
# emplacement XML, ligne). Les valeurs citées sont celles du document, telles
# que déclarées ; aucune valeur à saisir n'est inventée.
#
# Un template par formulation : « en16931.<règle> » ou
# « en16931.<règle>.<variante> ». `document` vaut « l'avoir », `de_document`
# « de l'avoir » (le type du document vient du modèle, jamais du nom de fichier).

_RELANCER = "puis relancez la validation."

# (règle, variante ou None, message, recommandation)
_EN16931_TEXTS: tuple[tuple[str, str | None, str, str], ...] = (
    # ---- Lot 1 — en-tête et parties
    ("BR-02", None,
     "Le numéro {de_document} n'est pas renseigné.",
     "Indiquez le numéro {de_document}, " + _RELANCER),
    ("BR-04", None,
     "Le type de document {de_document} n'est pas renseigné.",
     "Indiquez le code du type de document, " + _RELANCER),
    ("BR-05", None,
     "La devise {de_document} n'est pas renseignée.",
     "Indiquez le code de la devise dans laquelle {document} est établi, " + _RELANCER),
    ("BR-06", None,
     "Le nom du vendeur n'est pas renseigné.",
     "Indiquez le nom du vendeur (sa raison sociale), " + _RELANCER),
    ("BR-07", None,
     "Le nom de l'acheteur n'est pas renseigné.",
     "Indiquez le nom de l'acheteur (sa raison sociale), " + _RELANCER),
    ("BR-08", None,
     "L'adresse postale du vendeur est absente.",
     "Ajoutez l'adresse postale du vendeur, " + _RELANCER),
    ("BR-09", None,
     "Le pays du vendeur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse du vendeur, " + _RELANCER),
    ("BR-10", None,
     "L'adresse postale de l'acheteur est absente.",
     "Ajoutez l'adresse postale de l'acheteur, " + _RELANCER),
    # ---- Lot 2 — totaux et ventilations de TVA
    ("BR-12", None,
     "Le total des lignes {de_document} (somme des montants nets) est absent.",
     "Ajoutez la somme des montants nets des lignes dans les totaux {de_document}, " + _RELANCER),
    ("BR-13", None,
     "Le montant total hors TVA {de_document} est absent.",
     "Ajoutez le montant total hors TVA dans les totaux {de_document}, " + _RELANCER),
    ("BR-14", None,
     "Le montant total TTC {de_document} est absent.",
     "Ajoutez le montant total TTC (TVA comprise) dans les totaux {de_document}, " + _RELANCER),
    ("BR-45", None,
     "La base imposable est absente de la {occurrence}.",
     "Ajoutez la base imposable de cette ventilation de TVA, " + _RELANCER),
    ("BR-47", "absent",
     "La catégorie de TVA n'est pas indiquée dans la {occurrence}.",
     "Indiquez le code de la catégorie de TVA de cette ventilation, " + _RELANCER),
    ("BR-47", "regime",
     "La {occurrence} n'est pas rattachée au régime de la TVA.",
     "Indiquez « VAT » comme régime de taxe de cette ventilation, " + _RELANCER),
    ("BR-48", "absent",
     "Le taux de TVA est absent de la {occurrence}.",
     "Indiquez le taux de TVA de cette ventilation, " + _RELANCER
     + " Seule la catégorie « hors champ de la TVA » (code O) dispense de taux."),
    ("BR-48", "regime",
     "La {occurrence} n'est pas rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.",
     "Indiquez « VAT » comme régime de taxe de cette ventilation, " + _RELANCER),
    # ---- Lot 3 — lignes
    ("BR-21", None,
     "La {ligne} n'a pas d'identifiant.",
     "Attribuez un identifiant à cette ligne, " + _RELANCER),
    ("BR-22", None,
     "La quantité est absente de la {ligne}.",
     "Indiquez la quantité créditée sur cette ligne, " + _RELANCER),
    ("BR-24", None,
     "Le montant net est absent de la {ligne}.",
     "Indiquez le montant net de cette ligne, " + _RELANCER),
    ("BR-25", None,
     "Le nom de l'article n'est pas renseigné sur la {ligne}.",
     "Indiquez le nom de l'article de cette ligne, " + _RELANCER),
    ("BR-26", None,
     "Le prix net unitaire de l'article est absent de la {ligne}.",
     "Indiquez le prix net unitaire de l'article de cette ligne, " + _RELANCER),
    # ---- Lot 4 — période, devise de TVA, paiement, listes de codes
    ("BR-29", None,
     "La période de facturation {periode} se termine le {end_date}, avant son début le {start_date}.",
     "Corrigez les dates de la période de facturation : la date de fin ne peut pas précéder "
     "la date de début. Relancez ensuite la validation."),
    ("BR-53", None,
     "Une devise de comptabilisation de la TVA ({tax_currency}) est indiquée, mais aucun montant total "
     "de TVA n'est exprimé dans cette devise.",
     "Ajoutez le montant total de TVA exprimé dans cette devise, ou retirez la devise de comptabilisation "
     "de la TVA si elle n'est pas nécessaire, " + _RELANCER),
    ("BR-50", None,
     "Le compte bancaire à créditer n'a pas d'identifiant pour le paiement par virement ({moyen}).",
     "Indiquez l'identifiant du compte à créditer (IBAN ou numéro de compte), " + _RELANCER),
    ("UBL-SR-44", None,
     "Plusieurs références de paiement différentes sont indiquées ({values}) ; une seule est admise.",
     "Conservez une seule référence de paiement pour l'ensemble des moyens de paiement, " + _RELANCER),
    ("UBL-SR-47", None,
     "Les moyens de paiement portent des codes différents ({values}) ; ils doivent tous porter le même code.",
     "Harmonisez le code des moyens de paiement, " + _RELANCER),
    ("BR-CL-16", None,
     "Le code du moyen de paiement « {code} » ({moyen}) n'appartient pas à la liste des codes admis.",
     "Remplacez-le par un code de la liste des moyens de paiement admise (liste UNCL4461), " + _RELANCER),
    ("BR-CL-18", None,
     "Le code de catégorie de TVA « {code} » {article} n'appartient pas à la liste des codes admis.",
     "Remplacez-le par l'un des codes admis (AE, L, M, E, S, Z, G, O, K ou B), " + _RELANCER),
    # ---- Lot 5 — calculs et cohérence
    ("BR-CO-13", "ecart",
     "Le montant total hors TVA indiqué ({observed}) ne correspond pas au montant calculé ({expected}) "
     "à partir de {operands}.",
     "Vérifiez la somme des lignes, le total des remises et le total des charges, puis corrigez le montant "
     "total hors TVA ou la donnée erronée. Relancez ensuite la validation."),
    ("BR-CO-13", "operande",
     "Le montant total hors TVA ne peut pas être vérifié : {missing}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    ("BR-CO-15", "ecart",
     "Le montant total TTC indiqué ({observed}) ne correspond pas au total hors TVA ({exclusive}) "
     "augmenté de la TVA ({tax}), soit {expected}.",
     "Vérifiez le montant total hors TVA et le montant total de TVA, puis corrigez le montant total TTC "
     "ou la donnée erronée. Relancez ensuite la validation."),
    ("BR-CO-15", "operande",
     "Le montant total TTC ne peut pas être vérifié : {missing}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    ("BR-CO-15", "tva",
     "Le montant total TTC ne peut pas être vérifié : {count} dans la devise {de_document} ({currency}), "
     "alors qu'un seul est attendu.",
     "Faites figurer un seul montant total de TVA dans la devise {de_document}, " + _RELANCER),
    ("BR-S-09", "ecart",
     "Le montant de TVA de la {ventilation} ({observed}) ne correspond pas à sa base imposable ({taxable}) "
     "multipliée par son taux ({rate} %), soit {expected}.",
     "Recalculez le montant de TVA de cette ventilation (base imposable × taux), puis corrigez le montant "
     "ou la donnée erronée. Relancez ensuite la validation."),
    ("BR-S-09", "operande",
     "Le montant de TVA de la {ventilation} ne peut pas être vérifié : {missing}.",
     "Complétez cette ventilation de TVA, " + _RELANCER),
    ("BR-E-01", "aucune",
     "Des articles, remises ou charges sont exonérés de TVA, mais {document} ne contient aucune "
     "ventilation de TVA pour l'exonération.",
     "Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « exonéré » (code E), " + _RELANCER),
    ("BR-E-01", "plusieurs",
     "Le récapitulatif de TVA {de_document} contient {count} ventilations pour l'exonération, "
     "alors qu'une seule est attendue.",
     "Regroupez l'exonération dans une seule ventilation de TVA de catégorie « exonéré » (code E), " + _RELANCER),
)


def en16931_template_id(rule_id: str, variant: str | None = None) -> str:
    """Identifiant de template d'une règle EN 16931 : « en16931.BR-02 » ou,
    lorsqu'une règle a plusieurs formulations, « en16931.BR-47.absent »."""
    return "en16931." + rule_id + ("." + variant if variant else "")


def _placeholders(*patterns: str) -> frozenset[str]:
    return frozenset(
        name for pattern in patterns for _text, name, _spec, _conv in Formatter().parse(pattern) if name
    )


EN16931_CREDITNOTE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    MessageTemplate(
        template_id=en16931_template_id(rule_id, variant),
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for rule_id, variant, message, recommendation in _EN16931_TEXTS
)


def build_en16931_registry() -> TemplateRegistry:
    """Registre des templates EN 16931 livrés (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in EN16931_CREDITNOTE_TEMPLATES:
        registry.register(template)
    return registry


EN16931_REGISTRY: TemplateRegistry = build_en16931_registry()


# ============================================================
# Templates EN 16931 — facture UBL, R16-a (ajout ; templates de l'avoir inchangés)
# ============================================================
# Registre de la facture, distinct de celui de l'avoir (EN16931_REGISTRY, non
# modifié) : il ne contient que les formulations des règles livrées pour la
# facture. Mêmes principes de rédaction que pour l'avoir. `document` vaut
# « la facture », `de_document` « de la facture ».
#
# Les règles communes aux deux types de document reprennent le template de
# l'avoir (même définition, même texte). Une formulation propre à la facture
# n'est ajoutée que lorsqu'il le faut :
#   - BR-05, variante « feminin » : même phrase que pour l'avoir, accordée avec
#     « la facture » (« … dans laquelle la facture est établie ») ;
#   - BR-11 : règle livrée pour la facture seulement ;
#   - BR-CO-10 (lot 2) : règle livrée pour la facture seulement ; le message
#     dit sur combien de lignes porte la somme, et combien sont imbriquées ;
#   - BR-CO-16 (lot 2) : règle livrée pour la facture seulement. Une
#     formulation par branche de l'assertion (ni montant déjà payé ni arrondi,
#     montant déjà payé seul, arrondi seul, les deux) ; chaque montant cité est
#     suivi de la devise qu'il déclare ;
#   - BR-CO-18, BR-CO-14, BR-CO-17, BR-S-01, BR-S-02 et BR-S-08 (lot 3) :
#     règles livrées pour la facture seulement. Une formulation par cas de
#     l'assertion ; les montants cités sont suivis de la devise qu'ils
#     déclarent. Pour les règles à marge (BR-CO-17, BR-S-08), le message dit
#     simplement que le montant ne correspond pas : la marge n'est pas un
#     résultat attendu. BR-45, BR-47, BR-48 et BR-S-09 (lot 3) reprennent les
#     templates de l'avoir ;
#   - lot 4 : BR-21, BR-25 et BR-26 reprennent les templates de l'avoir (aucun
#     ne nomme le document ; la ligne est désignée par la règle). BR-24 n'est
#     pas livrée pour la facture (interceptée par le XSD) : son template n'est
#     pas repris.
#     BR-22, variante « facture » : même phrase que pour l'avoir, la
#     recommandation nommant la quantité facturée. BR-23, BR-CO-11 et BR-CO-12 :
#     règles livrées pour la facture seulement, une formulation par cas de
#     l'assertion (donnée absente, total sans remise ou charge, écart) ; une
#     remise ou une charge « de niveau document » y est dite « appliquée à
#     l'ensemble de la facture » ;
#   - lot 5 : BR-50 reprend le template de l'avoir (il ne nomme pas le
#     document ; le moyen de paiement est désigné par la règle). BR-32 et BR-33
#     (remises), BR-37 et BR-38 (charges) : règles livrées pour la facture
#     seulement. La remise ou la charge est désignée par la règle (« remise
#     appliquée à l'ensemble de la facture (10.00 EUR) », précédée de son rang
#     lorsqu'il y en a plusieurs). BR-32 et BR-37 ont deux formulations :
#     catégorie de TVA non indiquée, ou catégorie qui n'est pas rattachée au
#     régime de la TVA.

# Templates de l'avoir repris tels quels (liste fermée, complétée à chaque lot).
_EN16931_INVOICE_SHARED_TEMPLATE_IDS: tuple[str, ...] = (
    "en16931.BR-02", "en16931.BR-04", "en16931.BR-06", "en16931.BR-07",
    "en16931.BR-08", "en16931.BR-09", "en16931.BR-10",
    # Lot 2 — totaux et calculs
    "en16931.BR-12", "en16931.BR-13", "en16931.BR-14",
    "en16931.BR-CO-13.ecart", "en16931.BR-CO-13.operande",
    "en16931.BR-CO-15.ecart", "en16931.BR-CO-15.operande", "en16931.BR-CO-15.tva",
    # Lot 3 — ventilations de TVA et TVA au taux normal
    "en16931.BR-45", "en16931.BR-47.absent", "en16931.BR-47.regime",
    "en16931.BR-48.absent", "en16931.BR-48.regime",
    "en16931.BR-S-09.ecart", "en16931.BR-S-09.operande",
    # Lot 4 — lignes
    "en16931.BR-21", "en16931.BR-25", "en16931.BR-26",
    # Lot 5 — compte de paiement d'un virement
    "en16931.BR-50",
)

# (règle, variante ou None, message, recommandation)
_EN16931_INVOICE_TEXTS: tuple[tuple[str, str | None, str, str], ...] = (
    # ---- Lot 1 — en-tête et parties
    ("BR-05", "feminin",
     "La devise {de_document} n'est pas renseignée.",
     "Indiquez le code de la devise dans laquelle {document} est établie, " + _RELANCER),
    ("BR-11", None,
     "Le pays de l'acheteur n'est pas renseigné dans son adresse.",
     "Renseignez le code du pays dans l'adresse de l'acheteur, " + _RELANCER),
    # ---- Lot 2 — somme des lignes
    ("BR-CO-10", "ecart",
     "Le total des lignes indiqué ({observed}) ne correspond pas {basis}, soit {expected}.",
     "Vérifiez le montant net de chaque ligne et le total des lignes, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ("BR-CO-10", "operande",
     "Le total des lignes ne peut pas être vérifié : {missing}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    # ---- Lot 2 — montant à payer
    ("BR-CO-16", "egalite",
     "Le montant à payer indiqué ({observed}) ne correspond pas au montant total TTC ({inclusive}), "
     "alors qu'aucun montant déjà payé ni arrondi n'est indiqué.",
     "Vérifiez le montant total TTC et le montant à payer, puis corrigez la donnée erronée. Si un règlement "
     "a déjà été reçu, indiquez le montant déjà payé. Relancez ensuite la validation."),
    ("BR-CO-16", "acompte",
     "Le montant à payer indiqué ({observed}) ne correspond pas au total TTC ({inclusive}) diminué du "
     "montant déjà payé ({prepaid}), soit {expected}.",
     "Vérifiez le montant total TTC et le montant déjà payé, puis corrigez le montant à payer ou la donnée "
     "erronée. Relancez ensuite la validation."),
    ("BR-CO-16", "arrondi",
     "Le montant à payer indiqué ({observed}), une fois l'arrondi ({rounding}) retiré, s'établit à {computed} "
     "et ne correspond pas au montant total TTC ({inclusive}).",
     "Vérifiez le montant total TTC et l'arrondi, puis corrigez le montant à payer ou la donnée erronée. "
     "Relancez ensuite la validation."),
    ("BR-CO-16", "acompte_arrondi",
     "Le montant à payer indiqué ({observed}), une fois l'arrondi ({rounding}) retiré, s'établit à {computed} "
     "et ne correspond pas au total TTC ({inclusive}) diminué du montant déjà payé ({prepaid}), soit {expected}.",
     "Vérifiez le montant total TTC, le montant déjà payé et l'arrondi, puis corrigez le montant à payer ou "
     "la donnée erronée. Relancez ensuite la validation."),
    ("BR-CO-16", "operande",
     "Le montant à payer ne peut pas être vérifié : {missing}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    # ---- Lot 3 — ventilations de TVA
    ("BR-CO-18", None,
     "Aucune ventilation de TVA ne figure dans {document}.",
     "Ajoutez au récapitulatif de TVA {de_document} au moins une ventilation (base imposable, montant de TVA, "
     "catégorie et taux), " + _RELANCER),
    ("BR-CO-14", "ecart",
     "{total} indiqué ({observed}) ne correspond pas {basis}, soit {expected}.",
     "Vérifiez le montant de TVA de chaque ventilation et le montant total de TVA, puis corrigez la donnée "
     "erronée. Relancez ensuite la validation."),
    ("BR-CO-14", "operande",
     "{total} ne peut pas être vérifié : il est absent.",
     "Complétez le récapitulatif de TVA {de_document}, " + _RELANCER),
    ("BR-CO-17", "ecart",
     "Le montant de TVA de la {ventilation} ({observed}) ne correspond pas à sa base imposable ({taxable}) "
     "multipliée par son taux ({rate} %), soit {expected}.",
     "Vérifiez la base imposable, le taux et le montant de TVA de cette ventilation, puis corrigez la donnée "
     "erronée. Relancez ensuite la validation."),
    ("BR-CO-17", "taux_nul",
     "Le montant de TVA de la {ventilation} ({observed}) n'est pas nul, alors que son taux de TVA est de {rate} %.",
     "Vérifiez le taux et le montant de TVA de cette ventilation, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ("BR-CO-17", "sans_taux",
     "Le montant de TVA de la {ventilation} ({observed}) n'est pas nul, alors qu'aucun taux de TVA n'est indiqué "
     "pour cette ventilation.",
     "Indiquez le taux de TVA de cette ventilation ou corrigez son montant de TVA, " + _RELANCER),
    ("BR-CO-17", "regime",
     "Le montant de TVA de la {ventilation} ({observed}) n'est pas nul, alors que cette ventilation n'est pas "
     "rattachée au régime de la TVA ; son taux ne peut pas être pris en compte.",
     "Indiquez « VAT » comme régime de taxe de cette ventilation, " + _RELANCER),
    ("BR-CO-17", "operande",
     "Le montant de TVA de la {ventilation} ne peut pas être vérifié : {missing}.",
     "Complétez cette ventilation de TVA, " + _RELANCER),
    # ---- Lot 3 — TVA au taux normal (catégorie S)
    ("BR-S-01", "ventilation_absente",
     "Des articles, remises ou charges relèvent de la catégorie de TVA « taux normal » (code S), mais le "
     "récapitulatif de TVA {de_document} ne contient aucune ventilation pour cette catégorie.",
     "Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), " + _RELANCER),
    ("BR-S-01", "sans_origine",
     "Le récapitulatif de TVA {de_document} contient une ventilation pour la catégorie « taux normal » (code S), "
     "mais aucun article, aucune remise ni aucune charge ne relève de cette catégorie.",
     "Vérifiez la catégorie de TVA des articles, des remises et des charges, ainsi que les ventilations du "
     "récapitulatif de TVA, puis corrigez la donnée erronée. Relancez ensuite la validation."),
    ("BR-S-02", "identifiant",
     "Des articles relèvent de la catégorie de TVA « taux normal » (code S), mais ni l'identifiant de TVA du "
     "vendeur, ni son identifiant fiscal, ni l'identifiant de TVA de son représentant fiscal n'est indiqué.",
     "Indiquez l'identifiant de TVA du vendeur, son identifiant fiscal ou l'identifiant de TVA de son "
     "représentant fiscal, " + _RELANCER),
    ("BR-S-02", "regime",
     "Des articles relèvent de la catégorie de TVA « taux normal » (code S), mais aucun n'est rattaché au régime "
     "de la TVA.",
     "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de ces articles, " + _RELANCER),
    ("BR-S-08", "ecart",
     "La base imposable de la {ventilation} ({observed}), au taux de {rate} %, ne correspond pas au montant "
     "soumis à ce taux, soit {expected} ({detail}).",
     "Vérifiez le montant net des lignes, les remises et les charges soumis à ce taux, puis corrigez la base "
     "imposable de cette ventilation ou la donnée erronée. Relancez ensuite la validation."),
    ("BR-S-08", "sans_origine",
     "La {ventilation} porte sur la catégorie de TVA « taux normal » (code S) au taux de {rate} %, mais aucune "
     "ligne, remise ou charge de cette catégorie n'est soumise à ce taux.",
     "Vérifiez le taux de TVA des lignes, des remises et des charges, ainsi que celui de cette ventilation, "
     "puis corrigez la donnée erronée. Relancez ensuite la validation."),
    ("BR-S-08", "operande",
     "La base imposable de la {ventilation} ne peut pas être vérifiée : elle est absente.",
     "Complétez cette ventilation de TVA, " + _RELANCER),
    # ---- Lot 4 — lignes de facture
    ("BR-22", "facture",
     "La quantité est absente de la {ligne}.",
     "Indiquez la quantité facturée sur cette ligne, " + _RELANCER),
    ("BR-23", "absente",
     "L'unité de mesure de la quantité n'est pas indiquée sur la {ligne}.",
     "Indiquez le code de l'unité de mesure de la quantité facturée sur cette ligne, " + _RELANCER),
    ("BR-23", "operande",
     "L'unité de mesure de la quantité n'est pas indiquée sur la {ligne} : la quantité elle-même est absente.",
     "Indiquez la quantité facturée sur cette ligne, avec le code de son unité de mesure, " + _RELANCER),
    # ---- Lot 4 — totaux des remises et des charges appliquées à l'ensemble de la facture
    ("BR-CO-11", "ecart",
     "Le total des remises indiqué ({observed}) ne correspond pas {basis}, soit {expected}.",
     "Vérifiez le montant de chaque remise appliquée à l'ensemble {de_document} et le total des remises, puis "
     "corrigez la donnée erronée. Relancez ensuite la validation."),
    ("BR-CO-11", "sans_remise",
     "Le total des remises indiqué ({observed}) n'est pas nul, alors qu'aucune remise n'est appliquée à "
     "l'ensemble {de_document}.",
     "Ajoutez la remise appliquée à l'ensemble {de_document} ou corrigez le total des remises, " + _RELANCER),
    ("BR-CO-11", "operande",
     "Le total des remises ne peut pas être vérifié : il est absent, alors {presence}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    ("BR-CO-12", "ecart",
     "Le total des charges indiqué ({observed}) ne correspond pas {basis}, soit {expected}.",
     "Vérifiez le montant de chaque charge appliquée à l'ensemble {de_document} et le total des charges, puis "
     "corrigez la donnée erronée. Relancez ensuite la validation."),
    ("BR-CO-12", "sans_charge",
     "Le total des charges indiqué ({observed}) n'est pas nul, alors qu'aucune charge n'est appliquée à "
     "l'ensemble {de_document}.",
     "Ajoutez la charge appliquée à l'ensemble {de_document} ou corrigez le total des charges, " + _RELANCER),
    ("BR-CO-12", "operande",
     "Le total des charges ne peut pas être vérifié : il est absent, alors {presence}.",
     "Complétez les totaux {de_document}, " + _RELANCER),
    # ---- Lot 5 — remises et charges appliquées à l'ensemble de la facture
    ("BR-32", "absente",
     "La catégorie de TVA n'est pas indiquée pour la {remise}.",
     "Indiquez le code de la catégorie de TVA de cette remise, " + _RELANCER),
    ("BR-32", "regime",
     "La catégorie de TVA de la {remise} n'est pas rattachée au régime de la TVA.",
     "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette remise, " + _RELANCER),
    ("BR-33", None,
     "Le motif de la {remise} n'est pas indiqué.",
     "Indiquez le motif de cette remise, ou le code de ce motif, " + _RELANCER),
    ("BR-37", "absente",
     "La catégorie de TVA n'est pas indiquée pour la {charge}.",
     "Indiquez le code de la catégorie de TVA de cette charge, " + _RELANCER),
    ("BR-37", "regime",
     "La catégorie de TVA de la {charge} n'est pas rattachée au régime de la TVA.",
     "Indiquez « VAT » comme régime de taxe de la catégorie de TVA de cette charge, " + _RELANCER),
    ("BR-38", None,
     "Le motif de la {charge} n'est pas indiqué.",
     "Indiquez le motif de cette charge, ou le code de ce motif, " + _RELANCER),
)

EN16931_INVOICE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    EN16931_REGISTRY.get_template(template_id) for template_id in _EN16931_INVOICE_SHARED_TEMPLATE_IDS
) + tuple(
    MessageTemplate(
        template_id=en16931_template_id(rule_id, variant),
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for rule_id, variant, message, recommendation in _EN16931_INVOICE_TEXTS
)


def build_en16931_invoice_registry() -> TemplateRegistry:
    """Registre des templates EN 16931 livrés pour la facture (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in EN16931_INVOICE_TEMPLATES:
        registry.register(template)
    return registry


EN16931_INVOICE_REGISTRY: TemplateRegistry = build_en16931_invoice_registry()


# ============================================================
# Templates Peppol BIS Billing 3.0 — facture UBL, R16-b (ajout ; registres existants inchangés)
# ============================================================
# Registre des règles Peppol livrées pour la facture (ruleset
# PEPPOL_BIS_INVOICE), distinct des registres EN 16931 : ni le registre pilote,
# ni celui de l'avoir, ni celui de la facture EN 16931 ne changent. Mêmes
# principes de rédaction : le message dit ce qui ne va pas, la recommandation
# dit quoi corriger, sans identifiant de règle ni chemin XML ; les valeurs
# citées sont celles du document.
#
# Un template par formulation : « peppol.<règle officielle> » ou
# « peppol.<règle officielle>.<variante> ». `sujet` désigne le document en tête
# de phrase (« La facture »), `document` et `de_document` dans la phrase
# (« la facture », « de la facture »).
#
# Lot 1 :
#   - PEPPOL-EN16931-R007 : identifiant de processus dont la valeur entière
#     n'est pas un identifiant approuvé ; la valeur lue est citée, et la
#     recommandation cite l'identifiant du processus de facturation courant,
#     fourni par la règle depuis le registre des profils (jamais écrit ici).
#     PEPPOL-EN16931-R004 n'a pas de gabarit : elle n'émet jamais de violation
#     (elle peut seulement être non évaluable) ;
#   - PEPPOL-EN16931-R003 : référence de l'acheteur ou du bon de commande ;
#   - PEPPOL-EN16931-R010, R020 : adresse électronique de l'acheteur, du vendeur ;
#   - PEPPOL-EN16931-R051 : devise de chaque montant. Trois formulations : devise
#     différente (ou non indiquée sur le montant), devise de la facture non
#     indiquée, codes identiques aux espaces près (la comparaison officielle
#     porte sur le texte exact) ;
#   - PEPPOL-EN16931-R053 : un seul total de TVA détaillé par ventilations
#     (aucun, ou plusieurs) ;
#   - PEPPOL-EN16931-R054 : total de TVA sans ventilation, attendu si et
#     seulement si une devise de comptabilisation est indiquée (absent,
#     plusieurs, présent sans devise de comptabilisation) ;
#   - PEPPOL-EN16931-R055 : même signe pour les deux montants totaux de TVA
#     (signes opposés, ou montant introuvable dans l'une des deux devises) ;
#   - PEPPOL-EN16931-R005 : devise de comptabilisation différente de la devise
#     de la facture (identiques, ou toutes deux sans valeur).
#
# Lot 2 — remises, charges et lignes. La remise, la charge ou la ligne est
# désignée par la règle (`element`, `ligne`) comme dans les règles EN 16931 de
# la facture ; `cette` reprend son nom dans la recommandation (« cette
# remise »). Les montants cités sont suivis de la devise qu'ils déclarent. La
# marge de calcul des assertions n'est pas présentée comme un résultat
# attendu : la phrase dit le calcul, ses valeurs et son résultat.
#   - PEPPOL-EN16931-R040 : montant d'une remise ou d'une charge comparé au
#     pourcentage appliqué à son montant de base ;
#   - PEPPOL-EN16931-R041, R042 : pourcentage sans montant de base, montant de
#     base sans pourcentage ;
#   - PEPPOL-EN16931-R043 : indicateur de remise ou de charge écrit autrement
#     que par les deux valeurs admises (`constat` : la valeur écrite, ou
#     l'indicateur non renseigné) ;
#   - PEPPOL-EN16931-R120 : montant net de ligne comparé à la quantité
#     multipliée par le prix unitaire, plus les charges, moins les remises. La
#     variante « indicateur » a le même message ; sa recommandation signale
#     qu'une remise ou une charge de la ligne n'entre pas dans le calcul ;
#   - PEPPOL-EN16931-R121 : quantité de base du prix nulle ou négative ;
#   - PEPPOL-EN16931-R130 : unité de la quantité de base du prix différente de
#     celle de la quantité facturée (unités différentes ou absentes ; mêmes
#     codes écrits différemment).
#
# Lot 3 — compléments syntaxiques. Un complément reste un message lisible par
# un non-informaticien : la donnée est désignée par son libellé métier (`date`,
# `element`, `montant`, `ligne`) ; le nom d'une balise n'apparaît, entre
# guillemets et sans préfixe, que pour un élément que le projet ne sait pas
# nommer. Les identifiants « UBL-… » sont ceux du noyau CEN appliqué par Peppol.
#   - PEPPOL-EN16931-F001 : date qui n'est pas écrite AAAA-MM-JJ (`lecture` : la
#     valeur lue) ; variante « espaces » pour une date correcte entourée
#     d'espaces ou de retours à la ligne ;
#   - PEPPOL-EN16931-R008 : élément présent mais vide (`constat` accordé avec la
#     désignation ; « ne contient que des espaces… » lorsque c'est le cas) ;
#   - PEPPOL-EN16931-R002 : plusieurs notes de niveau document (`pays` : les
#     pays du vendeur et de l'acheteur, dont dépend l'exception de la règle) ;
#   - PEPPOL-EN16931-R100, R101 : références de document d'une ligne (plusieurs
#     références ; code de type absent ou différent de celui de l'objet
#     facturé ; variante « ecriture » pour ce code entouré d'espaces) ;
#   - UBL-DT-01 : montant écrit avec plus de deux décimales ; variante
#     « espaces » lorsque ce sont des espaces placés après la valeur qui sont
#     comptés ;
#   - UBL-SR-12, UBL-SR-18 : plusieurs identifiants de TVA du vendeur, de
#     l'acheteur (`identifiants` : les valeurs déclarées) ;
#   - UBL-SR-48 : article d'une ligne sans catégorie de TVA, ou avec plusieurs.
#
# Lot 4 — listes de codes. Le message cite le code lu (`code` : le code entre
# guillemets, ou « sans valeur » pour un code vide) et nomme la liste à laquelle
# il doit appartenir ; la recommandation renvoie à cette liste, sans proposer un
# code au hasard. Une liste longue (motifs de remise, de charge) est nommée, non
# énumérée ; les deux listes courtes sont données en entier, parce que le
# lecteur peut alors corriger sans chercher ailleurs : les trois codes de date
# d'exigibilité de la TVA avec leur sens (liste de l'assertion CEN BR-CL-06 ;
# sens : EN 16931-1, BT-8) et les six formats de pièce jointe en clair (liste de
# l'assertion CEN BR-CL-24). Deux formulations par règle de liste : code
# hors liste ; variante « ecriture » lorsque le code ne diffère d'un code de la
# liste que par son écriture (`proche` : ce code de la liste ; `ecart` : ce qui
# diffère — majuscules et minuscules, ou caractère d'espacement non ignoré).
#   - PEPPOL-EN16931-CL002, CL003 : code de motif d'une remise, d'une charge
#     (`element` : la remise ou la charge, désignée comme au lot 2 ; `cette`) ;
#   - PEPPOL-EN16931-CL006 : code de la date d'exigibilité de la TVA (`lieu` :
#     la période de facturation qui le porte) ;
#   - PEPPOL-EN16931-P0112 : code de type de facture réservé aux factures entre
#     un vendeur et un acheteur allemands (`porteur` : le document ; `pays`) ;
#   - PEPPOL-EN16931-CL001 : type de fichier d'une pièce jointe (`piece`).
#
# Lot 5 — listes de codes du noyau CEN (identifiants « BR-CL-… »). Mêmes
# principes qu'au lot 4 : le message cite le code lu (`code`), dit de quelle
# donnée il s'agit (`porteur`, `montant`, `moyen`) et nomme la liste en clair ;
# les listes longues sont nommées, jamais énumérées (types de facture, devises,
# pays, moyens de paiement, motifs d'exonération, unités de mesure). La liste
# des dix catégories de TVA est donnée en entier, avec le sens de chaque code —
# sens établi par les assertions CEN de chaque catégorie (BR-S-01, BR-Z-01,
# BR-E-01, BR-AE-01, BR-IC-01, BR-G-01, BR-O-01, BR-AF-01, BR-AG-01, BR-B-01).
# Deux formulations par règle : code hors liste ; variante « ecriture ».
#   - BR-CL-01 : code de type de facture (`porteur` : le document) ;
#   - BR-CL-03 : devise d'un montant (`montant` : le montant, désigné comme
#     dans PEPPOL-EN16931-R051 ; `valeur` : sa valeur) ;
#   - BR-CL-04 : devise du document (`porteur`) ;
#   - BR-CL-14 : code de pays (`porteur` : l'adresse) ;
#   - BR-CL-16 : code de moyen de paiement (`moyen`) ;
#   - BR-CL-17, BR-CL-18 : code de catégorie de TVA (`porteur` : la ventilation,
#     la remise ou la charge ; l'article d'une ligne) ;
#   - BR-CL-22 : code de motif d'exonération de TVA (`porteur`) ;
#   - BR-CL-23 : unité de mesure d'une quantité (`porteur` : la quantité).

# (règle, variante ou None, message, recommandation)
_PEPPOL_INVOICE_TEXTS: tuple[tuple[str, str | None, str, str], ...] = (
    ("PEPPOL-EN16931-R007", None,
     "L'identifiant du processus de facturation{observed} n'est pas l'un des identifiants de processus admis par "
     "Peppol.",
     "Indiquez l'identifiant de processus convenu avec l'acheteur, sans autre texte dans ce champ (pour la "
     "facturation Peppol courante : « {standard} »), " + _RELANCER),
    ("PEPPOL-EN16931-R003", None,
     "{sujet} n'indique ni la référence de l'acheteur ni la référence du bon de commande.",
     "Indiquez la référence communiquée par l'acheteur ou, à défaut, la référence de son bon de commande, "
     + _RELANCER),
    ("PEPPOL-EN16931-R010", None,
     "L'adresse électronique de l'acheteur n'est pas indiquée.",
     "Indiquez l'adresse électronique de l'acheteur, c'est-à-dire l'identifiant sous lequel il reçoit ses "
     "factures électroniques, " + _RELANCER),
    ("PEPPOL-EN16931-R020", None,
     "L'adresse électronique du vendeur n'est pas indiquée.",
     "Indiquez l'adresse électronique du vendeur, c'est-à-dire l'identifiant sous lequel il échange ses "
     "documents électroniques, " + _RELANCER),
    ("PEPPOL-EN16931-R051", None,
     "{montant} ({observed}) {constat}, alors que la devise {de_document} est {expected}.",
     "Exprimez ce montant dans la devise {de_document}, ou corrigez le code de cette devise s'il est erroné, "
     + _RELANCER),
    ("PEPPOL-EN16931-R051", "devise_absente",
     "{montant} ({observed}) {constat}, mais la devise {de_document} n'est pas indiquée : les deux devises ne "
     "peuvent pas être comparées.",
     "Indiquez le code de la devise dans laquelle {document} est établie, " + _RELANCER),
    ("PEPPOL-EN16931-R051", "ecriture",
     "{montant} ({observed}) {constat}, mais ce code de devise et celui {de_document} ne sont pas "
     "écrits exactement de la même façon : l'un des deux comporte des espaces ou des retours à la ligne.",
     "Écrivez les codes de devise sans espace ni retour à la ligne, " + _RELANCER),
    ("PEPPOL-EN16931-R053", "aucun",
     "{sujet} ne contient aucun total de TVA détaillé par ventilations, alors qu'il en faut exactement un.",
     "Ajoutez le total de TVA {de_document} avec ses ventilations (base imposable, montant de TVA, catégorie "
     "et taux), " + _RELANCER),
    ("PEPPOL-EN16931-R053", "plusieurs",
     "{sujet} contient {count} totaux de TVA détaillés par ventilations, alors qu'il n'en faut qu'un seul.",
     "Regroupez toutes les ventilations de TVA dans un seul total de TVA, " + _RELANCER),
    ("PEPPOL-EN16931-R054", "absent",
     "Une devise de comptabilisation de la TVA est indiquée{currency}, mais le total de TVA exprimé dans cette "
     "devise, qui se présente sans ventilation, est absent {de_document}.",
     "Ajoutez un total de TVA sans ventilation, exprimé dans la devise de comptabilisation, ou retirez cette "
     "devise si la TVA n'est pas comptabilisée dans une autre devise, " + _RELANCER),
    ("PEPPOL-EN16931-R054", "plusieurs",
     "Une devise de comptabilisation de la TVA est indiquée{currency}, mais {document} contient {count} totaux "
     "de TVA sans ventilation, alors qu'il n'en faut qu'un seul.",
     "Conservez un seul total de TVA sans ventilation, celui qui est exprimé dans la devise de "
     "comptabilisation, " + _RELANCER),
    ("PEPPOL-EN16931-R054", "sans_devise",
     "{sujet} contient {totaux} sans ventilation, alors qu'aucune devise de comptabilisation de la TVA n'est "
     "indiquée.",
     "Si la TVA est comptabilisée dans une autre devise, indiquez cette devise ; sinon, retirez tout total de "
     "TVA sans ventilation ou complétez-le avec ses ventilations. Relancez ensuite la validation."),
    ("PEPPOL-EN16931-R055", "signe",
     "Le montant total de TVA ({document_amount}) et le montant total de TVA dans la devise de comptabilisation "
     "({tax_amount}) sont de signes opposés.",
     "Vérifiez le signe de ces deux montants, puis corrigez celui qui est erroné. Relancez ensuite la "
     "validation."),
    ("PEPPOL-EN16931-R055", "operande",
     "Le signe du montant total de TVA dans la devise de comptabilisation ne peut pas être vérifié : {missing}.",
     "Vérifiez la devise indiquée pour chaque total de TVA, ainsi que la devise {de_document} et la devise de "
     "comptabilisation, puis corrigez la donnée erronée. Relancez ensuite la validation."),
    ("PEPPOL-EN16931-R005", None,
     "La devise de comptabilisation de la TVA ({currency}) est identique à la devise {de_document}.",
     "Indiquez une devise de comptabilisation différente de la devise {de_document} ou, si la TVA est "
     "comptabilisée dans cette même devise, retirez la devise de comptabilisation, " + _RELANCER),
    ("PEPPOL-EN16931-R005", "vide",
     "La devise de comptabilisation de la TVA est déclarée sans valeur, et la devise {de_document} n'est pas "
     "renseignée non plus : elles ne sont pas différentes l'une de l'autre.",
     "Renseignez le code de la devise {de_document}, puis indiquez une devise de comptabilisation différente "
     "ou retirez-la si la TVA est comptabilisée dans la devise {de_document}. Relancez ensuite la validation."),
    # ---- Lot 2 — remises et charges
    ("PEPPOL-EN16931-R040", None,
     "Le montant de la {element} ne correspond pas à {percent} % de son montant de base ({base}), soit {expected}.",
     "Vérifiez le montant, le montant de base et le pourcentage de {cette}, puis corrigez la donnée erronée. "
     "Relancez ensuite la validation."),
    ("PEPPOL-EN16931-R041", None,
     "La {element} indique un pourcentage ({percent} %) sans le montant de base auquel il s'applique.",
     "Indiquez le montant de base de {cette}, ou retirez son pourcentage, " + _RELANCER),
    ("PEPPOL-EN16931-R042", None,
     "La {element} indique un montant de base ({base}) sans le pourcentage qui s'y applique.",
     "Indiquez le pourcentage de {cette}, ou retirez son montant de base, " + _RELANCER),
    ("PEPPOL-EN16931-R043", None,
     "L'indicateur qui distingue une remise d'une charge {constat} pour la {element}, alors que seules les "
     "valeurs « true » et « false » sont admises.",
     "Écrivez « true » s'il s'agit d'une charge ou « false » s'il s'agit d'une remise, " + _RELANCER),
    # ---- Lot 2 — lignes
    ("PEPPOL-EN16931-R120", None,
     "Le montant net ({observed}) de la {ligne} ne correspond pas à la quantité ({quantite}) multipliée par le prix "
     "unitaire ({prix}){ajustements}, soit {expected}.",
     "Vérifiez la quantité, le prix unitaire, les remises et les charges de cette ligne, puis corrigez son montant "
     "net ou la donnée erronée. Relancez ensuite la validation."),
    ("PEPPOL-EN16931-R120", "indicateur",
     "Le montant net ({observed}) de la {ligne} ne correspond pas à la quantité ({quantite}) multipliée par le prix "
     "unitaire ({prix}){ajustements}, soit {expected}.",
     "Écrivez « true » ou « false » dans l'indicateur de chaque remise ou charge de cette ligne : toute autre "
     "valeur l'exclut de ce calcul. Vérifiez aussi la quantité, le prix unitaire et le montant net de la ligne. "
     "Relancez ensuite la validation."),
    ("PEPPOL-EN16931-R121", None,
     "La quantité de base du prix unitaire ({observed}) de la {ligne} est {constat} : elle doit être supérieure à "
     "zéro.",
     "Indiquez la quantité à laquelle se rapporte le prix unitaire de cette ligne, ou retirez la quantité de base "
     "si le prix vaut pour une seule unité, " + _RELANCER),
    ("PEPPOL-EN16931-R130", None,
     "{lieu}, la quantité de base du prix unitaire {base_unit}, alors {compared}.",
     "Exprimez la quantité facturée et la quantité de base du prix unitaire dans la même unité de mesure, "
     + _RELANCER),
    ("PEPPOL-EN16931-R130", "ecriture",
     "{lieu}, l'unité de la quantité de base du prix unitaire et celle de la quantité facturée (« {unit} ») ne sont "
     "pas écrites exactement de la même façon : l'une des deux comporte des espaces.",
     "Écrivez les codes d'unité de mesure sans espace, " + _RELANCER),
    # ---- Lot 3 — compléments syntaxiques
    ("PEPPOL-EN16931-F001", None,
     "{date} n'est pas au format AAAA-MM-JJ ({lecture}).",
     "Écrivez cette date sous la forme AAAA-MM-JJ (année, mois, jour), sans heure ni fuseau horaire, " + _RELANCER),
    ("PEPPOL-EN16931-F001", "espaces",
     "{date} (« {observed} ») est entourée d'espaces ou de retours à la ligne, alors qu'elle doit être écrite "
     "sous la forme AAAA-MM-JJ, sans aucun autre caractère.",
     "Écrivez cette date sans espace ni retour à la ligne, " + _RELANCER),
    ("PEPPOL-EN16931-R008", None,
     "{element} {constat}.",
     "Renseignez cet élément ou retirez-le du document, " + _RELANCER),
    ("PEPPOL-EN16931-R002", None,
     "{sujet} comporte {count} notes, alors qu'une seule est admise, sauf lorsque le vendeur et l'acheteur sont tous "
     "deux établis en Allemagne ({pays}).",
     "Regroupez ces notes en une seule, " + _RELANCER),
    ("PEPPOL-EN16931-R100", None,
     "La {ligne} comporte {count} références de document, alors qu'une seule est admise.",
     "Conservez une seule référence de document sur cette ligne, celle de l'objet facturé, " + _RELANCER),
    ("PEPPOL-EN16931-R101", None,
     "{reference} de la {ligne} {constat}, alors que seul le code 130, qui désigne l'objet facturé, est admis sur "
     "une ligne.",
     "Indiquez le code 130 pour la référence qui désigne l'objet facturé, et retirez de la ligne toute autre "
     "référence de document, " + _RELANCER),
    ("PEPPOL-EN16931-R101", "ecriture",
     "Le code de type de la référence de document de la {ligne} n'est pas écrit exactement « 130 » : il comporte "
     "des espaces ou des retours à la ligne.",
     "Écrivez ce code sans espace ni retour à la ligne, " + _RELANCER),
    ("UBL-DT-01", None,
     "{montant} ({observed}) comporte {count} décimales, alors que deux au plus sont admises.",
     "Écrivez ce montant avec deux décimales au plus, " + _RELANCER),
    ("UBL-DT-01", "espaces",
     "{montant} ({observed}) {constat} d'espaces ou de retours à la ligne, qui sont comptés comme des décimales : "
     "deux caractères au plus sont admis après le point.",
     "Écrivez ce montant sans espace ni retour à la ligne après ses décimales, " + _RELANCER),
    ("UBL-SR-12", None,
     "Le vendeur déclare {count} identifiants de TVA ({identifiants}), alors qu'un seul est admis.",
     "Conservez un seul identifiant de TVA pour le vendeur, " + _RELANCER),
    ("UBL-SR-18", None,
     "L'acheteur déclare {count} identifiants de TVA ({identifiants}), alors qu'un seul est admis.",
     "Conservez un seul identifiant de TVA pour l'acheteur, " + _RELANCER),
    ("UBL-SR-48", "aucune",
     "L'article de la {ligne} n'indique aucune catégorie de TVA, alors qu'il en faut exactement une.",
     "Indiquez la catégorie de TVA de l'article de cette ligne, " + _RELANCER),
    ("UBL-SR-48", "plusieurs",
     "L'article de la {ligne} indique {count} catégories de TVA, alors qu'il n'en faut qu'une seule.",
     "Conservez une seule catégorie de TVA pour l'article de cette ligne, " + _RELANCER),
    # ---- Lot 4 — listes de codes
    ("PEPPOL-EN16931-CL002", None,
     "Le code de motif {code} de la {element} ne figure pas dans la liste des codes de motif de remise admis "
     "(UNCL 5189).",
     "Indiquez un code de la liste UNCL 5189 des motifs de remise ou, si aucun ne convient, retirez ce code et "
     "indiquez le motif de {cette} en toutes lettres, " + _RELANCER),
    ("PEPPOL-EN16931-CL002", "ecriture",
     "Le code de motif {code} de la {element} n'est pas écrit comme dans la liste UNCL 5189 des motifs de remise : "
     "{ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("PEPPOL-EN16931-CL003", None,
     "Le code de motif {code} de la {element} ne figure pas dans la liste des codes de motif de charge admis "
     "(UNCL 7161).",
     "Indiquez un code de la liste UNCL 7161 des motifs de charge ou, si aucun ne convient, retirez ce code et "
     "indiquez le motif de {cette} en toutes lettres, " + _RELANCER),
    ("PEPPOL-EN16931-CL003", "ecriture",
     "Le code de motif {code} de la {element} n'est pas écrit comme dans la liste UNCL 7161 des motifs de charge : "
     "{ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("PEPPOL-EN16931-CL006", None,
     "Le code {code} indiqué {lieu} ne figure pas dans la liste des codes admis pour la date d'exigibilité de la TVA "
     "(UNCL 2005).",
     "Indiquez l'un des trois codes admis : 3 (date d'émission de la facture), 35 (date de livraison effective) ou "
     "432 (date de paiement), ou retirez ce code s'il n'a pas lieu d'être, " + _RELANCER),
    ("PEPPOL-EN16931-CL006", "ecriture",
     "Le code {code} indiqué {lieu} n'est pas écrit comme dans la liste UNCL 2005 des codes de date d'exigibilité de "
     "la TVA : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("PEPPOL-EN16931-P0112", None,
     "Le code de type {code} {porteur} est réservé aux factures dont le vendeur et l'acheteur sont tous deux établis "
     "en Allemagne ({pays}).",
     "Indiquez le code de type qui correspond à ce document, ou corrigez le pays de l'adresse du vendeur ou de "
     "l'acheteur s'il est erroné, " + _RELANCER),
    ("PEPPOL-EN16931-CL001", None,
     "Le type de fichier {code} de la {piece} ne figure pas dans la liste des types de fichier (types MIME) admis "
     "pour une pièce jointe.",
     "Indiquez l'un des six types de fichier admis (PDF, PNG, JPEG, CSV, classeur .xlsx ou .ods), en joignant le "
     "document dans ce format, ou retirez la pièce jointe, " + _RELANCER),
    ("PEPPOL-EN16931-CL001", "ecriture",
     "Le type de fichier {code} de la {piece} n'est pas écrit comme dans la liste des types de fichier admis : "
     "{ecart}.",
     "Écrivez ce type de fichier exactement comme dans la liste : « {proche} », " + _RELANCER),
    # ---- Lot 5 — listes de codes du noyau CEN
    ("BR-CL-01", None,
     "Le code de type {code} {porteur} ne figure pas dans la liste des codes de type de facture admis (UNCL 1001).",
     "Indiquez le code de la liste UNCL 1001 qui correspond à la nature de ce document, " + _RELANCER),
    ("BR-CL-01", "ecriture",
     "Le code de type {code} {porteur} n'est pas écrit comme dans la liste UNCL 1001 des codes de type de facture : "
     "{ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-03", None,
     "Le code de devise {code} indiqué pour {montant} ({valeur}) ne figure pas dans la liste des codes de devise "
     "admis (ISO 4217).",
     "Indiquez pour ce montant le code à trois lettres de sa devise, tel qu'il figure dans la liste ISO 4217, "
     + _RELANCER),
    ("BR-CL-03", "ecriture",
     "Le code de devise {code} indiqué pour {montant} ({valeur}) n'est pas écrit comme dans la liste ISO 4217 des "
     "codes de devise : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-04", None,
     "Le code de devise {code} {porteur} ne figure pas dans la liste des codes de devise admis (ISO 4217).",
     "Indiquez le code à trois lettres de cette devise, tel qu'il figure dans la liste ISO 4217, " + _RELANCER),
    ("BR-CL-04", "ecriture",
     "Le code de devise {code} {porteur} n'est pas écrit comme dans la liste ISO 4217 des codes de devise : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-14", None,
     "Le code de pays {code} {porteur} ne figure pas dans la liste des codes de pays admis (ISO 3166-1).",
     "Indiquez le code à deux caractères de ce pays, tel qu'il figure dans la liste ISO 3166-1, " + _RELANCER),
    ("BR-CL-14", "ecriture",
     "Le code de pays {code} {porteur} n'est pas écrit comme dans la liste ISO 3166-1 des codes de pays : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-16", None,
     "Le code {code} du {moyen} ne figure pas dans la liste des codes de moyen de paiement admis (UNCL 4461).",
     "Indiquez le code de la liste UNCL 4461 qui correspond au moyen de paiement utilisé, " + _RELANCER),
    ("BR-CL-16", "ecriture",
     "Le code {code} du {moyen} n'est pas écrit comme dans la liste UNCL 4461 des codes de moyen de paiement : "
     "{ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-17", None,
     "Le code de catégorie de TVA {code} {porteur} ne figure pas dans la liste des codes de catégorie de TVA admis "
     "(UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), "
     "K (livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou "
     "B (paiement scindé), " + _RELANCER),
    ("BR-CL-17", "ecriture",
     "Le code de catégorie de TVA {code} {porteur} n'est pas écrit comme dans la liste UNCL 5305 des codes de "
     "catégorie de TVA : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-18", None,
     "Le code de catégorie de TVA {code} {porteur} ne figure pas dans la liste des codes de catégorie de TVA admis "
     "(UNCL 5305).",
     "Indiquez l'un des dix codes admis : S (taux normal), Z (taux zéro), E (exonéré), AE (autoliquidation), "
     "K (livraison intracommunautaire), G (exportation hors UE), O (non soumis à la TVA), L (IGIC), M (IPSI) ou "
     "B (paiement scindé), " + _RELANCER),
    ("BR-CL-18", "ecriture",
     "Le code de catégorie de TVA {code} {porteur} n'est pas écrit comme dans la liste UNCL 5305 des codes de "
     "catégorie de TVA : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-22", None,
     "Le code de motif d'exonération de TVA {code} {porteur} ne figure pas dans la liste des codes de motif "
     "d'exonération admis (VATEX).",
     "Indiquez un code de la liste VATEX des motifs d'exonération de TVA ou, si aucun ne convient, retirez ce code "
     "et indiquez le motif d'exonération en toutes lettres, " + _RELANCER),
    ("BR-CL-22", "ecriture",
     "Le code de motif d'exonération de TVA {code} {porteur} n'est pas écrit comme dans la liste VATEX des codes de "
     "motif d'exonération : {ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
    ("BR-CL-23", None,
     "L'unité de mesure {code} {porteur} ne figure pas dans la liste des codes d'unité de mesure admis (UN/ECE, "
     "Recommandations 20 et 21).",
     "Indiquez le code de cette unité de mesure tel qu'il figure dans les Recommandations 20 et 21 de l'UN/ECE, "
     + _RELANCER),
    ("BR-CL-23", "ecriture",
     "L'unité de mesure {code} {porteur} n'est pas écrite comme dans la liste UN/ECE des codes d'unité de mesure : "
     "{ecart}.",
     "Écrivez ce code exactement comme dans la liste : « {proche} », " + _RELANCER),
)


def peppol_template_id(rule_id: str, variant: str | None = None) -> str:
    """Identifiant de template d'une règle Peppol : « peppol.PEPPOL-EN16931-R003 »
    ou, lorsqu'une règle a plusieurs formulations,
    « peppol.PEPPOL-EN16931-R053.aucun »."""
    return "peppol." + rule_id + ("." + variant if variant else "")


PEPPOL_INVOICE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    MessageTemplate(
        template_id=peppol_template_id(rule_id, variant),
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for rule_id, variant, message, recommendation in _PEPPOL_INVOICE_TEXTS
)


def build_peppol_invoice_registry() -> TemplateRegistry:
    """Registre des templates Peppol livrés pour la facture (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in PEPPOL_INVOICE_TEMPLATES:
        registry.register(template)
    return registry


PEPPOL_INVOICE_REGISTRY: TemplateRegistry = build_peppol_invoice_registry()


# ============================================================
# Templates Peppol BIS Billing 3.0 — avoir UBL, R20 (ajout ; registres existants inchangés)
# ============================================================
# Registre des règles Peppol livrées pour l'avoir (ruleset
# PEPPOL_BIS_CREDITNOTE, rules/profiles/peppol_bis_creditnote.py), distinct des
# autres registres, qui ne changent pas. Les assertions Peppol de l'avoir sont
# celles de la facture : lorsque la phrase de la facture convient telle quelle
# à un avoir — elle désigne le document par `sujet`, `document` et
# `de_document` (« L'avoir », « l'avoir », « de l'avoir ») et ne parle jamais de
# « facture » —, son template est repris tel quel (même définition, même
# texte). Une formulation propre à l'avoir n'est ajoutée que lorsqu'il le faut.
#
# Lot 1 :
#   - repris tels quels : PEPPOL-EN16931-R007 (la recommandation cite
#     l'identifiant du processus de facturation courant, qui est aussi celui
#     d'un avoir Billing 01), R003, R020, R051 (devise différente, écriture),
#     R053, R054, R055 et R005 (toutes leurs formulations) ;
#   - PEPPOL-EN16931-R010, variante « avoir » : même message ; la recommandation
#     de la facture parle des « factures électroniques » que l'acheteur reçoit,
#     celle de l'avoir de ses « documents électroniques » ;
#   - PEPPOL-EN16931-R051, variante « devise_absente_avoir » : même message que
#     la variante « devise_absente » de la facture ; sa recommandation accorde
#     « établi » avec « l'avoir » (celle de la facture dit « établie »).
#   PEPPOL-EN16931-R004 n'a pas de gabarit : elle n'émet jamais de violation.
#
# Lot 2 (remises, charges et lignes) :
#   - repris tels quels : PEPPOL-EN16931-R040, R041, R042, R043 (la remise ou la
#     charge est désignée par la règle : « remise appliquée à l'ensemble de
#     l'avoir », « … à la ligne d'avoir n° 1 »), R120 (ses deux formulations :
#     la quantité citée est la quantité créditée, le texte ne dit pas
#     « facturée ») et R121 ;
#   - PEPPOL-EN16931-R130, variantes « avoir » et « ecriture_avoir » : la règle
#     compare l'unité de la quantité de base à celle de la quantité CRÉDITÉE (la
#     racine est un avoir) ; les formulations de la facture parlent de la
#     quantité facturée (recommandation de la première, message de la seconde).
#     Le message de la variante « avoir » est celui de la facture, mot pour mot
#     (la comparaison est dite par la règle, `compared`).
#
# Lot 3 (compléments syntaxiques et listes de codes) :
#   - repris tels quels : PEPPOL-EN16931-F001 (ses deux formulations), R008 (la
#     règle désigne l'élément : « la note de l'avoir », « le numéro de
#     l'avoir »…), R002 (le document est désigné par `sujet`), R101 variante
#     « ecriture », CL002, CL003 et CL001 (leurs deux formulations : la remise,
#     la charge ou la pièce jointe sont désignées par la règle) et CL006 variante
#     « ecriture » ;
#   - PEPPOL-EN16931-R100 et R101, variantes « avoir » : même message pour R100,
#     message de R101 et recommandations qui disent « l'objet de la ligne » (code
#     130, BT-128) — celles de la facture parlent de « l'objet facturé » ;
#   - PEPPOL-EN16931-R080 (propre à l'avoir : au plus une référence de projet,
#     c'est-à-dire une référence de document additionnelle de code 50) ;
#   - PEPPOL-EN16931-CL006, variante « avoir » : même message ; la
#     recommandation de la facture décrit le code 3 comme la date d'émission « de
#     la facture », celle de l'avoir comme la date d'émission « du document ».

# Templates Peppol de la facture repris tels quels (liste fermée).
_PEPPOL_CREDITNOTE_SHARED_TEMPLATE_IDS: tuple[str, ...] = (
    "peppol.PEPPOL-EN16931-R007",
    "peppol.PEPPOL-EN16931-R003",
    "peppol.PEPPOL-EN16931-R020",
    "peppol.PEPPOL-EN16931-R051", "peppol.PEPPOL-EN16931-R051.ecriture",
    "peppol.PEPPOL-EN16931-R053.aucun", "peppol.PEPPOL-EN16931-R053.plusieurs",
    "peppol.PEPPOL-EN16931-R054.absent", "peppol.PEPPOL-EN16931-R054.plusieurs",
    "peppol.PEPPOL-EN16931-R054.sans_devise",
    "peppol.PEPPOL-EN16931-R055.signe", "peppol.PEPPOL-EN16931-R055.operande",
    "peppol.PEPPOL-EN16931-R005", "peppol.PEPPOL-EN16931-R005.vide",
    # Lot 2
    "peppol.PEPPOL-EN16931-R040", "peppol.PEPPOL-EN16931-R041", "peppol.PEPPOL-EN16931-R042",
    "peppol.PEPPOL-EN16931-R043",
    "peppol.PEPPOL-EN16931-R120", "peppol.PEPPOL-EN16931-R120.indicateur",
    "peppol.PEPPOL-EN16931-R121",
    # Lot 3
    "peppol.PEPPOL-EN16931-F001", "peppol.PEPPOL-EN16931-F001.espaces",
    "peppol.PEPPOL-EN16931-R008",
    "peppol.PEPPOL-EN16931-R002",
    "peppol.PEPPOL-EN16931-R101.ecriture",
    "peppol.PEPPOL-EN16931-CL002", "peppol.PEPPOL-EN16931-CL002.ecriture",
    "peppol.PEPPOL-EN16931-CL003", "peppol.PEPPOL-EN16931-CL003.ecriture",
    "peppol.PEPPOL-EN16931-CL006.ecriture",
    "peppol.PEPPOL-EN16931-CL001", "peppol.PEPPOL-EN16931-CL001.ecriture",
)

# (règle, variante, message, recommandation) — formulations propres à l'avoir.
_PEPPOL_CREDITNOTE_TEXTS: tuple[tuple[str, str | None, str, str], ...] = (
    ("PEPPOL-EN16931-R010", "avoir",
     "L'adresse électronique de l'acheteur n'est pas indiquée.",
     "Indiquez l'adresse électronique de l'acheteur, c'est-à-dire l'identifiant sous lequel il reçoit ses "
     "documents électroniques, " + _RELANCER),
    ("PEPPOL-EN16931-R051", "devise_absente_avoir",
     "{montant} ({observed}) {constat}, mais la devise {de_document} n'est pas indiquée : les deux devises ne "
     "peuvent pas être comparées.",
     "Indiquez le code de la devise dans laquelle {document} est établi, " + _RELANCER),
    # ---- Lot 2 — unité de la quantité de base du prix, comparée à la quantité créditée
    ("PEPPOL-EN16931-R130", "avoir",
     "{lieu}, la quantité de base du prix unitaire {base_unit}, alors {compared}.",
     "Exprimez la quantité créditée et la quantité de base du prix unitaire dans la même unité de mesure, "
     + _RELANCER),
    ("PEPPOL-EN16931-R130", "ecriture_avoir",
     "{lieu}, l'unité de la quantité de base du prix unitaire et celle de la quantité créditée (« {unit} ») ne sont "
     "pas écrites exactement de la même façon : l'une des deux comporte des espaces.",
     "Écrivez les codes d'unité de mesure sans espace, " + _RELANCER),
    # ---- Lot 3 — références de document d'une ligne : l'objet de la ligne (la facture dit « objet facturé »)
    ("PEPPOL-EN16931-R100", "avoir",
     "La {ligne} comporte {count} références de document, alors qu'une seule est admise.",
     "Conservez une seule référence de document sur cette ligne, celle qui identifie l'objet de la ligne, "
     + _RELANCER),
    ("PEPPOL-EN16931-R101", "avoir",
     "{reference} de la {ligne} {constat}, alors que seul le code 130, qui identifie l'objet de la ligne, est admis "
     "sur une ligne.",
     "Indiquez le code 130 pour la référence qui identifie l'objet de la ligne, et retirez de la ligne toute autre "
     "référence de document, " + _RELANCER),
    # ---- Lot 3 — référence de projet (règle propre à l'avoir)
    ("PEPPOL-EN16931-R080", None,
     "{sujet} comporte {count} références de projet (références de document de code 50), alors qu'une seule est "
     "admise.",
     "Conservez une seule référence de projet pour {document}, " + _RELANCER),
    # ---- Lot 3 — code de la date d'exigibilité de la TVA : sens du code 3 dit sans parler de « facture »
    ("PEPPOL-EN16931-CL006", "avoir",
     "Le code {code} indiqué {lieu} ne figure pas dans la liste des codes admis pour la date d'exigibilité de la TVA "
     "(UNCL 2005).",
     "Indiquez l'un des trois codes admis : 3 (date d'émission du document), 35 (date de livraison effective) ou "
     "432 (date de paiement), ou retirez ce code s'il n'a pas lieu d'être, " + _RELANCER),
)

PEPPOL_CREDITNOTE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    PEPPOL_INVOICE_REGISTRY.get_template(template_id) for template_id in _PEPPOL_CREDITNOTE_SHARED_TEMPLATE_IDS
) + tuple(
    MessageTemplate(
        template_id=peppol_template_id(rule_id, variant),
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for rule_id, variant, message, recommendation in _PEPPOL_CREDITNOTE_TEXTS
)


def build_peppol_creditnote_registry() -> TemplateRegistry:
    """Registre des templates Peppol livrés pour l'avoir (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in PEPPOL_CREDITNOTE_TEMPLATES:
        registry.register(template)
    return registry


PEPPOL_CREDITNOTE_REGISTRY: TemplateRegistry = build_peppol_creditnote_registry()


# ============================================================
# Templates EN 16931 — facture CII D16B, R18 (ajout ; registres existants inchangés)
# ============================================================
# Registre des règles livrées pour la facture CII D16B (ruleset
# EN16931_CORE_CII_INVOICE), distinct des registres de la facture et de l'avoir
# UBL et du registre Peppol, qui ne changent pas. Mêmes principes de rédaction :
# le message dit ce qui ne va pas, la recommandation dit quoi corriger, sans
# identifiant de règle, sans nom de balise ni chemin XML ; les valeurs citées
# sont celles du document. `document` vaut « la facture », `de_document`
# « de la facture ».
#
# Identifiants : « en16931.<règle> » pour une règle EN 16931 (« BR-… »),
# « cii.<règle> » pour une règle propre à la syntaxe CII (« CII-SR-… »,
# « CII-DT-… »), suivis de « .<variante> » lorsqu'une règle a plusieurs
# formulations (identifiants du référentiel V1.2.5, SPEC_TEMPLATES_MESSAGES).
#
# Lot 1 — préconditions :
#   - BR-02, BR-04, BR-05 : mêmes phrases que pour la facture UBL (le numéro,
#     le type de document, la devise ne sont pas renseignés) — templates repris
#     tels quels, même définition, même texte ;
#   - BR-03 (date d'émission) : règle livrée pour la facture CII seulement (pour
#     l'avoir et la facture UBL, elle est interceptée par le schéma). Trois
#     formulations : date non renseignée ; date déclarée avec un autre code de
#     format, ou sans code (`lecture` : la valeur lue ; `constat`) ; date
#     indiquée sous une autre forme que la date écrite AAAAMMJJ (`lecture`) ;
#   - CII-SR-014 : le code de type de document doit figurer une fois, et une
#     seule, dans l'en-tête (aucun ; plusieurs, avec leur nombre). Lorsque le
#     code manque, BR-04 dit que le type de document n'est pas renseigné, et
#     cette règle-ci dit combien de fois le code figure : deux constats
#     différents ;
#   - CII-DT-097 : date déclarée avec le code de format « 102 » qui n'a pas la
#     forme AAAAMMJJ (`date` : la date, désignée par la règle ; `lecture` : la
#     valeur lue) ; variante « vide » ; variante « espacement » pour une date
#     correcte accompagnée d'un caractère d'espacement que la forme n'admet pas ;
#   - CII-DT-037 : régime de taxe autre que « VAT » (`porteur` : l'élément de
#     taxe, désigné par la règle ; `observed` : la valeur lue, entre guillemets) ;
#     variante « ecriture » lorsque la valeur ne diffère de « VAT » que par son
#     écriture (`ecart`) ; variante « vide ».
#
# Lots 2 et 3 — gardes de cardinalité du bloc de totaux (CII-SR-477 à CII-SR-485,
# puis CII-SR-486 à CII-SR-494 : aucun gabarit ajouté au lot 3) : un seul
# gabarit, commun aux dix-huit (CII_TOTAL_GUARD_TEMPLATE_ID) — la phrase ne
# diffère que par le montant, désigné par la règle (`montant` : son libellé
# métier, ou le nom de son élément lorsque la source ne lui en donne pas). Elle
# dit combien de fois le montant figure (`count`) et cite chaque valeur lue,
# suivie de la devise qu'elle déclare, dans l'ordre du document (`valeurs`).
#
# Lot 4 — totaux de la facture, présence et calculs (BR-12 à BR-15, BR-CO-10 à
# BR-CO-15) :
#   - BR-12, BR-13, BR-14, BR-CO-13 et BR-CO-15 : templates de l'avoir et de la
#     facture UBL repris tels quels (total absent ; écart, avec le total indiqué,
#     le total calculé et ses opérandes ; opérande absent ; nombre de montants
#     totaux de TVA dans la devise de la facture) ;
#   - BR-CO-10, BR-CO-11, BR-CO-12 et BR-CO-14 : templates de la facture UBL
#     repris tels quels (écart ; total absent ; total non nul sans remise ou sans
#     charge). La formulation « BR-CO-14, opérande » de la facture UBL (total de
#     TVA absent) n'est pas reprise : dans une facture CII la règle ne porte que
#     sur un total de TVA présent ;
#   - BR-15 (montant à payer absent) : règle livrée pour la facture CII seulement
#     (pour l'avoir et la facture UBL, elle est interceptée par le schéma) ;
#     même forme que BR-12 à BR-14 ;
#   - BR-CO-15, variante « ecriture », propre à la facture CII : le code de
#     devise de la facture et celui du montant total de TVA désignent la même
#     devise mais ne sont pas écrits de la même façon (`currency`), alors que
#     la règle les compare au caractère près.
#
# Lot 5 — montant à payer, TVA des ventilations, listes de codes :
#   - BR-CO-16, BR-CO-17 : templates de la facture UBL repris tels quels (une
#     formulation par branche de l'assertion) ; BR-S-09 : templates de l'avoir
#     repris tels quels ;
#   - BR-CL-01, 03, 04, 14, 16, 17, 18 : trois gabarits propres à la facture CII,
#     communs aux sept règles (code hors liste ; code vide ; code qui ne diffère
#     d'un code de la liste que par son écriture). La liste est nommée par son
#     usage ; elle n'est pas énumérée, aucun code n'est suggéré et aucune édition
#     de liste n'est affirmée. Les textes « BR-CL-… » du registre Peppol ne sont
#     pas repris.
#
# Lot 6 — parties de la facture, données des ventilations de TVA (BR-06 à BR-11,
# BR-45 à BR-48) :
#   - BR-06 à BR-10 (templates de l'avoir) et BR-11 (template de la facture UBL) :
#     repris tels quels — nom, adresse postale ou code de pays du vendeur ou de
#     l'acheteur non renseigné ;
#   - BR-45, BR-47 (« absent », « regime ») et BR-48 (« regime ») : templates de
#     l'avoir repris tels quels ; la ventilation (`occurrence`) est désignée par
#     la règle — son rang s'il y en a plusieurs, puis sa catégorie et son taux
#     tels qu'ils sont écrits ;
#   - BR-46 (montant de TVA absent) : règle livrée pour la facture CII seulement
#     (pour la facture et l'avoir UBL, le schéma impose ce montant) ; même forme
#     que BR-45 ;
#   - BR-48, variante « sans_taux », propre à la facture CII : même message que
#     la formulation « absent » de l'avoir, dont la recommandation se termine
#     par une phrase placée après « puis relancez la validation. » ; ici, la
#     même indication précède la fin de la recommandation.
#
# Lot 7 — lignes de la facture, TVA au taux normal (BR-16, BR-21 à BR-26,
# BR-CO-18, BR-S-01, BR-S-02) :
#   - BR-21, BR-24, BR-25, BR-26 (templates de l'avoir), BR-22 « facture »,
#     BR-23 « absente » et « operande », BR-CO-18 (templates de la facture UBL) :
#     repris tels quels — la ligne (`ligne`) est désignée par la règle, comme
#     pour la facture UBL ;
#   - BR-16 (aucune ligne) : règle livrée pour la facture CII seulement (pour la
#     facture et l'avoir UBL, le schéma impose une ligne) ;
#   - BR-S-01, variantes « origine » et « origines », propres à la facture CII :
#     l'assertion CII ne contrôle qu'un sens (catégorie « S » déclarée sans
#     ventilation « S ») ; l'élément qui déclare la catégorie est cité
#     (`origine`, désigné par la règle) ;
#   - BR-S-02, variantes « absent » et « schema », propres à la facture CII : le
#     régime de la TVA fait partie du contexte de l'assertion CII ; les lignes
#     concernées sont citées (`concernees`, avec le verbe accordé) et, lorsqu'un
#     identifiant fiscal figure sans code de schéma admis, les codes lus
#     (`lecture`). Les codes de schéma attendus, « VA » et « FC », sont ceux du
#     test officiel.
#
# Lot 8 — remises et charges de niveau document, moyens de paiement, base au
# taux normal (BR-31 à BR-33, BR-36 à BR-38, BR-49, BR-50, BR-S-08) :
#   - BR-32 et BR-37 (« absente », « regime »), BR-33, BR-38, BR-S-08 (« ecart »,
#     « sans_origine », « operande ») : templates de la facture UBL repris tels
#     quels ; BR-50 : template de l'avoir repris tel quel. La remise ou la charge
#     (`remise`, `charge`) est désignée par la règle, comme pour la facture UBL ;
#     le moyen de paiement (`moyen`) l'est avec son code ;
#   - BR-31 et BR-36 (montant absent) : règles livrées pour la facture CII
#     seulement (pour la facture UBL, le schéma impose ce montant) ;
#   - BR-49 (code du moyen de paiement absent) : règle livrée pour la facture CII
#     seulement ; le moyen de paiement est désigné par son rang s'il y en a
#     plusieurs (comme pour BR-CL-16, qui contrôle le contenu du code).

# Templates repris tels quels d'un registre UBL : (registre d'origine, identifiant).
_CII_INVOICE_SHARED_TEMPLATES: tuple[tuple[TemplateRegistry, str], ...] = (
    (EN16931_REGISTRY, "en16931.BR-02"),
    (EN16931_REGISTRY, "en16931.BR-04"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-05.feminin"),
    # Lot 4 — totaux de la facture : présence, puis calculs.
    (EN16931_REGISTRY, "en16931.BR-12"),
    (EN16931_REGISTRY, "en16931.BR-13"),
    (EN16931_REGISTRY, "en16931.BR-14"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-10.ecart"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-10.operande"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-11.ecart"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-11.sans_remise"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-11.operande"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-12.ecart"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-12.sans_charge"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-12.operande"),
    (EN16931_REGISTRY, "en16931.BR-CO-13.ecart"),
    (EN16931_REGISTRY, "en16931.BR-CO-13.operande"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-14.ecart"),
    (EN16931_REGISTRY, "en16931.BR-CO-15.ecart"),
    (EN16931_REGISTRY, "en16931.BR-CO-15.operande"),
    (EN16931_REGISTRY, "en16931.BR-CO-15.tva"),
    # Lot 5 — montant à payer, TVA des ventilations.
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-16.egalite"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-16.acompte"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-16.arrondi"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-16.acompte_arrondi"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-16.operande"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-17.ecart"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-17.taux_nul"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-17.sans_taux"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-17.regime"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-17.operande"),
    (EN16931_REGISTRY, "en16931.BR-S-09.ecart"),
    (EN16931_REGISTRY, "en16931.BR-S-09.operande"),
    # Lot 6 — parties de la facture, puis données des ventilations de TVA.
    (EN16931_REGISTRY, "en16931.BR-06"),
    (EN16931_REGISTRY, "en16931.BR-07"),
    (EN16931_REGISTRY, "en16931.BR-08"),
    (EN16931_REGISTRY, "en16931.BR-09"),
    (EN16931_REGISTRY, "en16931.BR-10"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-11"),
    (EN16931_REGISTRY, "en16931.BR-45"),
    (EN16931_REGISTRY, "en16931.BR-47.absent"),
    (EN16931_REGISTRY, "en16931.BR-47.regime"),
    (EN16931_REGISTRY, "en16931.BR-48.regime"),
    # Lot 7 — données de chaque ligne de facture, puis existence d'une ventilation de TVA.
    (EN16931_REGISTRY, "en16931.BR-21"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-22.facture"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-23.absente"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-23.operande"),
    (EN16931_REGISTRY, "en16931.BR-24"),
    (EN16931_REGISTRY, "en16931.BR-25"),
    (EN16931_REGISTRY, "en16931.BR-26"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-CO-18"),
    # Lot 8 — remises et charges de niveau document, compte d'un virement, base au taux normal.
    (EN16931_INVOICE_REGISTRY, "en16931.BR-32.absente"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-32.regime"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-33"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-37.absente"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-37.regime"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-38"),
    (EN16931_REGISTRY, "en16931.BR-50"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-S-08.ecart"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-S-08.sans_origine"),
    (EN16931_INVOICE_REGISTRY, "en16931.BR-S-08.operande"),
)

_CII_DATE_FORM = "Écrivez la date d'émission sous la forme AAAAMMJJ (année, mois, jour) et déclarez-la avec le code " \
                 "de format « 102 », " + _RELANCER

# (règle, variante ou None, message, recommandation)
_CII_INVOICE_TEXTS: tuple[tuple[str, str | None, str, str], ...] = (
    # ---- Lot 1 — date d'émission
    ("BR-03", None,
     "La date d'émission {de_document} n'est pas renseignée.",
     "Indiquez la date d'émission {de_document} sous la forme AAAAMMJJ (année, mois, jour), " + _RELANCER),
    ("BR-03", "format",
     "La date d'émission {de_document} ({lecture}) {constat}, alors qu'elle doit être déclarée avec le code de "
     "format « 102 » : elle n'est pas reconnue comme date d'émission.",
     _CII_DATE_FORM),
    ("BR-03", "forme",
     "La date d'émission {de_document}{lecture} n'est pas indiquée sous la forme attendue : une date écrite "
     "AAAAMMJJ, déclarée avec le code de format « 102 ».",
     _CII_DATE_FORM),
    # ---- Lot 1 — compléments syntaxiques
    ("CII-SR-014", "aucun",
     "L'en-tête {de_document} doit comporter un code de type de document, et un seul ; il n'en comporte aucun.",
     "Ajoutez le code de type de document dans l'en-tête {de_document}, une seule fois, " + _RELANCER),
    ("CII-SR-014", "plusieurs",
     "L'en-tête {de_document} doit comporter un code de type de document, et un seul ; il en comporte {count}.",
     "Conservez un seul code de type de document dans l'en-tête {de_document}, " + _RELANCER),
    ("CII-DT-097", None,
     "{date} ({lecture}) n'a pas la forme AAAAMMJJ attendue pour une date déclarée avec le code de format « 102 » : "
     "quatre chiffres pour l'année, puis le mois (01 à 12) et le jour (01 à 31), sans séparateur.",
     "Écrivez cette date sous la forme AAAAMMJJ, sans séparateur ni autre caractère, " + _RELANCER),
    ("CII-DT-097", "vide",
     "{date} est déclarée avec le code de format « 102 », mais aucune valeur n'est indiquée.",
     "Indiquez cette date sous la forme AAAAMMJJ (année, mois, jour), " + _RELANCER),
    ("CII-DT-097", "espacement",
     "{date} (« {observed} ») est accompagnée d'une espace insécable ou d'un autre caractère d'espacement que la "
     "forme AAAAMMJJ n'admet pas.",
     "Écrivez cette date avec ses huit chiffres seulement, " + _RELANCER),
    ("CII-DT-037", None,
     "Le régime de taxe indiqué pour {porteur} est {observed}, alors que seul le code « VAT » (TVA) est admis.",
     "Indiquez « VAT » comme régime de taxe, " + _RELANCER),
    ("CII-DT-037", "ecriture",
     "Le régime de taxe indiqué pour {porteur} ({observed}) n'est pas écrit exactement « VAT » : {ecart}.",
     "Écrivez ce code exactement ainsi : « VAT », en majuscules, sans espace ni retour à la ligne, " + _RELANCER),
    ("CII-DT-037", "vide",
     "Le régime de taxe indiqué pour {porteur} est vide, alors que seul le code « VAT » (TVA) est admis.",
     "Indiquez « VAT » comme régime de taxe, " + _RELANCER),
    # ---- Lot 4 — totaux de la facture (formulations propres à la facture CII)
    ("BR-15", None,
     "Le montant à payer {de_document} est absent.",
     "Ajoutez le montant à payer dans les totaux {de_document}, " + _RELANCER),
    ("BR-CO-15", "ecriture",
     "Le montant total TTC ne peut pas être vérifié : le code de devise {de_document} et celui du montant total de "
     "TVA désignent la même devise ({currency}) mais ne sont pas écrits de la même façon, alors qu'ils doivent "
     "être identiques au caractère près.",
     "Écrivez ces deux codes de devise exactement de la même façon, sans espace ni retour à la ligne, " + _RELANCER),
    # ---- Lot 6 — ventilations de TVA (formulations propres à la facture CII)
    ("BR-46", None,
     "Le montant de TVA est absent de la {occurrence}.",
     "Ajoutez le montant de TVA de cette ventilation de TVA, " + _RELANCER),
    ("BR-48", "sans_taux",
     "Le taux de TVA est absent de la {occurrence}.",
     "Indiquez le taux de TVA de cette ventilation (seule une ventilation de catégorie O, « hors champ de la "
     "TVA », en est dispensée), " + _RELANCER),
    # ---- Lot 7 — lignes de la facture, TVA au taux normal (formulations propres à la facture CII)
    ("BR-16", None,
     "Aucune ligne ne figure dans {document}.",
     "Ajoutez au moins une ligne {de_document} décrivant un article ou une prestation facturés, avec sa quantité, "
     "son prix net et son montant net, " + _RELANCER),
    ("BR-S-01", "origine",
     "{origine} relève de la catégorie de TVA « taux normal » (code S), mais le récapitulatif de TVA {de_document} "
     "ne contient aucune ventilation pour cette catégorie.",
     "Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), ou corrigez la "
     "catégorie de TVA indiquée si elle est erronée, " + _RELANCER),
    ("BR-S-01", "origines",
     "{origine} relèvent de la catégorie de TVA « taux normal » (code S), mais le récapitulatif de TVA "
     "{de_document} ne contient aucune ventilation pour cette catégorie.",
     "Ajoutez au récapitulatif de TVA une ventilation pour la catégorie « taux normal » (code S), ou corrigez les "
     "catégories de TVA indiquées si elles sont erronées, " + _RELANCER),
    ("BR-S-02", "absent",
     "{concernees} de la catégorie de TVA « taux normal » (code S), mais ni l'identifiant de TVA du vendeur, ni son "
     "identifiant fiscal, ni l'identifiant de TVA de son représentant fiscal n'est indiqué.",
     "Indiquez l'identifiant de TVA ou l'identifiant fiscal du vendeur, déclaré avec le code de schéma « VA » ou "
     "« FC », ou l'identifiant de TVA de son représentant fiscal, déclaré avec le code « VA », " + _RELANCER),
    ("BR-S-02", "schema",
     "{concernees} de la catégorie de TVA « taux normal » (code S), mais aucun identifiant fiscal indiqué pour le "
     "vendeur ou pour son représentant fiscal n'est déclaré avec un code de schéma admis : « VA » ou « FC » pour "
     "le vendeur, « VA » pour son représentant fiscal ({lecture}).",
     "Déclarez l'identifiant de TVA ou l'identifiant fiscal du vendeur avec le code de schéma « VA » ou « FC », "
     "ou l'identifiant de TVA de son représentant fiscal avec le code « VA », " + _RELANCER),
    # ---- Lot 8 — remises et charges de niveau document, moyens de paiement (formulations propres à la facture CII)
    ("BR-31", None,
     "Le montant de la {remise} n'est pas indiqué.",
     "Indiquez le montant de cette remise, " + _RELANCER),
    ("BR-36", None,
     "Le montant de la {charge} n'est pas indiqué.",
     "Indiquez le montant de cette charge, " + _RELANCER),
    ("BR-49", None,
     "Le code du {moyen} n'est pas indiqué.",
     "Indiquez le code de ce moyen de paiement, choisi dans la liste des codes de moyen de paiement, " + _RELANCER),
)


# Lot 2 — gabarits communs à plusieurs règles : (identifiant, message, recommandation).
CII_TOTAL_GUARD_TEMPLATE_ID = "cii.garde.total_unique"
CII_CODE_LIST_TEMPLATE_ID = "cii.liste.hors_liste"
CII_CODE_LIST_EMPTY_TEMPLATE_ID = "cii.liste.vide"
CII_CODE_LIST_WRITING_TEMPLATE_ID = "cii.liste.ecriture"
_CII_INVOICE_COMMON_TEXTS: tuple[tuple[str, str, str], ...] = (
    (CII_TOTAL_GUARD_TEMPLATE_ID,
     "{montant} figure {count} fois dans les totaux {de_document} ({valeurs}), alors qu'il ne peut y figurer "
     "qu'une fois.",
     "Conservez une seule fois ce montant dans les totaux {de_document}, " + _RELANCER),
    # Lot 5 — listes de codes : trois gabarits communs aux sept règles (BR-CL-01, 03, 04, 14,
    # 16, 17, 18). `intitule` : « Le code de pays »… ; `porteur` : où le code a été lu ;
    # `liste` : la liste, nommée par son usage (« codes de pays »). La liste n'est pas
    # énumérée et aucun code n'est suggéré.
    (CII_CODE_LIST_TEMPLATE_ID,
     "{intitule} « {code} » {porteur} ne figure pas dans la liste des {liste} admis.",
     "Remplacez-le par un code de la liste des {liste}, " + _RELANCER),
    (CII_CODE_LIST_EMPTY_TEMPLATE_ID,
     "{intitule} {porteur} est vide, alors qu'un code de la liste des {liste} est attendu.",
     "Indiquez un code de la liste des {liste}, " + _RELANCER),
    (CII_CODE_LIST_WRITING_TEMPLATE_ID,
     "{intitule} « {code} » {porteur} n'est pas écrit comme dans la liste des {liste} : {ecart}.",
     "Écrivez ce code exactement comme dans la liste des {liste}, " + _RELANCER),
)


def cii_template_id(rule_id: str, variant: str | None = None) -> str:
    """Identifiant de template d'une règle de la facture CII : « en16931.BR-03 »
    pour une règle EN 16931, « cii.CII-SR-014.aucun » pour une règle propre à la
    syntaxe CII ; la variante suit lorsqu'une règle a plusieurs formulations."""
    prefix = "cii." if rule_id.startswith("CII-") else "en16931."
    return prefix + rule_id + ("." + variant if variant else "")


CII_INVOICE_TEMPLATES: tuple[MessageTemplate, ...] = tuple(
    registry.get_template(template_id) for registry, template_id in _CII_INVOICE_SHARED_TEMPLATES
) + tuple(
    MessageTemplate(
        template_id=cii_template_id(rule_id, variant),
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for rule_id, variant, message, recommendation in _CII_INVOICE_TEXTS
) + tuple(
    # Lot 2 — gabarit commun aux gardes de cardinalité du bloc de totaux.
    MessageTemplate(
        template_id=template_id,
        message_type="BUSINESS",
        required_placeholders=_placeholders(message, recommendation),
        optional_placeholders=frozenset(),
        optional_defaults=_NO_DEFAULTS,
        message_pattern=message,
        recommendation_pattern=recommendation,
    )
    for template_id, message, recommendation in _CII_INVOICE_COMMON_TEXTS
)


def build_cii_invoice_registry() -> TemplateRegistry:
    """Registre des templates livrés pour la facture CII D16B (sans I/O, sans réseau)."""
    registry = TemplateRegistry()
    for template in CII_INVOICE_TEMPLATES:
        registry.register(template)
    return registry


CII_INVOICE_REGISTRY: TemplateRegistry = build_cii_invoice_registry()
