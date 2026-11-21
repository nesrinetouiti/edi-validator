# rules/profiles/peppol_bis_creditnote.py
# R20 — règles Peppol BIS Billing 3.0 de l'avoir UBL (ruleset
# PEPPOL_BIS_CREDITNOTE).
#
# Source normative (documentaire, jamais exécutée au runtime) :
#   PEPPOL-EN16931-UBL.sch, Peppol BIS Billing 3.0, release 3.0.21 (mai 2026,
#   queryBinding xslt2), SHA-256
#   62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3
#   (référence : SOURCE_REF, celle des règles Peppol de la facture).
# Chaque fonction réimplémente une assertion de ce fichier à partir du seul
# modèle models.credit_note.CreditNote (aucune lecture XML, aucun accès fichier
# ou réseau, aucune mutation du modèle). Aucun moteur Schematron, aucun XSLT.
#
# Ce ruleset est le second de la composition du profil
# PEPPOL_BIS_UBL_CREDITNOTE, après EN16931_CORE_CREDITNOTE (règles EN 16931 de
# l'avoir livrées en R14, inchangées, exécutées une seule fois). Il ne
# s'exécute pour aucun autre profil.
#
# Les assertions Peppol de l'avoir sont celles de la facture : leurs contextes
# désignent indifféremment « ubl-creditnote:CreditNote | ubl-invoice:Invoice »,
# et les éléments lus (références, parties, devises, totaux de TVA, montants)
# sont les mêmes éléments UBL. Les fonctions de rules/profiles/peppol_bis_invoice.py
# exigent le modèle de la facture (UblInvoice) et ne sont ni appelées ni
# modifiées ici : ce module porte ses propres fonctions, sous des identifiants
# d'implémentation propres à l'avoir (« PEPPOL-CN.… »). Seules des primitives
# pures de ce module, sans lien avec le type de document, sont importées telles
# quelles (normalize-space, conversion xs:double, désignation d'un montant,
# formulations de devise), pour que la même assertion soit lue de la même façon
# pour la facture et pour l'avoir.
#
# Lot 1 (dix règles, dans l'ordre d'exécution) :
#   PEPPOL-EN16931-R007 (identifiant de processus approuvé),
#   PEPPOL-EN16931-R004 (identifiant de spécification),
#   PEPPOL-EN16931-R003 (référence de l'acheteur ou du bon de commande),
#   PEPPOL-EN16931-R010, R020 (adresse électronique de l'acheteur, du vendeur),
#   PEPPOL-EN16931-R051 (devise des montants),
#   PEPPOL-EN16931-R053, R054, R055 (totaux de TVA),
#   PEPPOL-EN16931-R005 (devise de comptabilisation de la TVA).
# Lot 2 (sept règles, dans l'ordre d'exécution, celui de la facture Peppol) :
#   PEPPOL-EN16931-R040 (montant d'une remise ou d'une charge = base × pourcentage ÷ 100),
#   PEPPOL-EN16931-R041 (pourcentage sans montant de base),
#   PEPPOL-EN16931-R042 (montant de base sans pourcentage),
#   PEPPOL-EN16931-R043 (indicateur de remise ou de charge : « true » ou « false »),
#   PEPPOL-EN16931-R120 (montant net de ligne d'avoir),
#   PEPPOL-EN16931-R121 (quantité de base du prix supérieure à zéro),
#   PEPPOL-EN16931-R130 (unité de la quantité de base du prix = celle de la quantité créditée).
# Lot 3 (dix règles, dans l'ordre d'exécution) :
#   compléments syntaxiques — PEPPOL-EN16931-F001 (dates écrites AAAA-MM-JJ),
#   R008 (aucun élément vide), R002 (une seule note de niveau document), R100,
#   R101 (référence de document d'une ligne), R080 (une seule référence de projet,
#   propre à l'avoir) ;
#   listes de codes (listes CEN) — PEPPOL-EN16931-CL002, CL003 (code de motif
#   d'une remise, d'une charge), CL006 (code de la date d'exigibilité de la TVA),
#   CL001 (type de fichier d'une pièce jointe).
#   Retenues sans livraison (réserve A3, liste propre à l'artefact Peppol) :
#   PEPPOL-EN16931-CL007, CL008, P0101.
#
# Reconnaissance du profil et règles R001, R007, R004. L'avoir n'est reconnu
# que s'il porte un cbc:CustomizationID conforme à R004 et le cbc:ProfileID du
# processus Billing 01 (marqueurs de profiles/registry.py, bloc « R19 »). La
# reconnaissance lit le texte de l'élément jusqu'au premier commentaire (ou à la
# première instruction de traitement) qu'il contient ; les assertions officielles
# lisent sa valeur textuelle entière (R007) ou chacun de ses nœuds texte (R004).
# Un avoir reconnu peut donc encore violer R007, ou rendre R004 non évaluable :
# ces deux règles sont livrées ici, en tête du lot.
# PEPPOL-EN16931-R001 (cbc:ProfileID existe) reste interceptée en amont (voir
# INTERCEPTED_UPSTREAM) : un avoir reconnu a toujours un cbc:ProfileID ; elle
# n'est ni livrée, ni comptée comme évaluée.
# Limite : R007, R004 et R001 sont contrôlées pour la racine du fichier, qui est
# le document reconnu. Un élément CreditNote ou Invoice placé dans une extension
# (autre contexte de la même règle officielle) n'est pas contrôlé par R004 ni
# par R001.
#
# Structure du fichier source — le fichier contient plusieurs patterns ; dans un
# pattern, un nœud n'est traité que par la première règle dont le contexte lui
# correspond. Les dix assertions livrées appartiennent toutes au même pattern
# (lignes 262 à 437). Règles de ce pattern, dans l'ordre, jusqu'à la dernière
# règle livrée :
#   l.264  ubl-creditnote:CreditNote | ubl-invoice:Invoice      (R007, R004, R003, R053, R054, R055)
#   l.274  cbc:TaxCurrencyCode                                   (R005)
#   l.278  cac:AccountingCustomerParty/cac:Party                 (R010)
#   l.282  cac:AccountingSupplierParty/cac:Party                 (R020)
#   l.286, l.289, l.292  …/cac:AllowanceCharge[…]                (lot 2 : R041, R042, R040, R043)
#   l.301  cac:PaymentMeans[…]                                   (non livrée)
#   l.307  cbc:Amount | cbc:BaseAmount | … | cbc:PayableAmount   (R051)
# Aucun de ces contextes ne peut désigner le même nœud qu'un contexte placé
# avant lui (éléments de noms différents ; un cac:Party n'a qu'un parent) :
# aucune des dix règles n'est privée d'un nœud par une règle qui la précède.
# Les patterns placés avant (l.239 : éléments vides ; l.257 : règle R080, propre
# à l'avoir, contexte « ubl-creditnote:CreditNote ») et après (règles
# nationales, listes de codes) sont d'autres patterns : ils n'ôtent aucun nœud
# à celui-ci. En particulier, la règle de la ligne 258 (R080, non livrée à ce
# lot) désigne aussi l'élément CreditNote, mais dans un autre pattern : elle ne
# prive pas la règle de la ligne 264 de ce nœud.
#
# Les contextes sont des chemins relatifs : ils désignent chaque élément de ce
# nom, où qu'il soit dans le document. Dans un avoir conforme au schéma UBL
# 2.1, cbc:TaxCurrencyCode, cac:AccountingSupplierParty et
# cac:AccountingCustomerParty ne figurent qu'à la racine ; ils peuvent aussi
# figurer, comme un élément CreditNote ou Invoice, à l'intérieur d'une extension
# (ext:ExtensionContent admet tout élément d'un autre espace de noms). Le
# modèle porte chaque occurrence, avec son emplacement réel (extension
# additive du parser de l'avoir, R20 lot 1).
#
# Signes : un avoir porte ses montants tels qu'ils sont écrits ; aucune règle
# de ce module n'inverse un signe. R055 compare les signes tels quels.
#
# Conventions (celles des règles EN 16931 du projet) :
#   - seuls les espaces XML (#x20, #x9, #xD, #xA) sont des espaces ;
#   - un opérande absent qui rend l'assertion fausse est une violation, dont le
#     message dit ce qui manque ; une valeur présente que l'assertion officielle
#     ne peut pas évaluer (erreur de type ou de conversion XPath) rend la règle
#     NON ÉVALUABLE ; un contexte absent la rend NON APPLICABLE. Une règle non
#     évaluée n'émet aucune violation et n'est jamais comptée comme satisfaite ;
#   - une liste du modèle non remplie par le parser lève une exception :
#     défaillance technique, jamais une violation métier ;
#   - l'identifiant de la règle, le champ et l'emplacement XML sont publiés dans
#     les champs techniques de la violation, jamais dans la phrase.

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Callable, Dict, List, Optional, Tuple

from messages.message_templates import PEPPOL_CREDITNOTE_REGISTRY, peppol_template_id
from models.credit_note import CreditNote, CreditNoteLineContext, CreditNotePriceBaseQuantity
from models.ubl_invoice import (
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblDocumentContext,
    UblPartyOccurrence,
    UblTaxCurrencyCodeOccurrence,
)
# Valeurs officielles déjà déclarées pour la reconnaissance des profils Peppol
# (préfixe de l'assertion R004, identifiants de processus de la variable
# $profile) : lues dans le registre, jamais recopiées ici.
from profiles.registry import PEPPOL_BIS_CUSTOMIZATION_PREFIX, PEPPOL_BIS_PROCESS_IDS
from rules.business_rules import RuleError
from rules.common.en16931_creditnote import (
    MOTIF_CONTEXT_ABSENT,
    MOTIF_MULTIPLE_VALUES,
    MOTIF_UNREADABLE_VALUE,
    SCOPE_EVALUATED,
    SCOPE_NOT_APPLICABLE,
    SCOPE_NOT_EVALUABLE,
    Scope,
)
# Primitives pures des règles Peppol de la facture, importées telles quelles
# (aucune copie, aucune modification) : la même assertion est lue de la même
# façon pour les deux types de document.
#   SOURCE_REF : référence du fichier de validation Peppol 3.0.21 ;
#   MOTIF_FRAGMENTED_TEXT : motif « texte coupé par un commentaire » ;
#   _normalize_space : normalize-space (espaces XML seulement) ;
#   _capitalized, _Wording : désignation du document dans les phrases ;
#   _AMOUNT_LABELS, _in_r051_context : nom de chaque montant, contexte de R051 ;
#   _shown_value, _shown_amounts, _shown_currency, _currency_phrase : valeurs et
#     devises citées dans les messages ;
#   _xs_double : conversion d'une valeur non typée en xs:double (R055).
from rules.profiles.peppol_bis_invoice import (
    MOTIF_FRAGMENTED_TEXT,
    SOURCE_REF,
    _AMOUNT_LABELS,
    _Wording,
    _capitalized,
    _currency_phrase,
    _in_r051_context,
    _normalize_space,
    _shown_amounts,
    _shown_currency,
    _shown_value,
    _xs_double,
)
# Lot 2 — désignation d'une ligne d'avoir et rang (« 1re », « 2e ») : utilitaires
# des règles EN 16931 de l'avoir, importés tels quels (aucune copie, aucune
# modification) ; les lignes de niveau document sont désignées comme ces règles
# les désignent (« ligne d'avoir n° 2 »).
from rules.common.en16931_creditnote import _credit_note_lines as _en16931_credit_note_lines
from rules.common.en16931_creditnote import _ordinal
# Lot 2 — primitives pures des règles Peppol de la facture, sans lien avec le
# type de document (importées telles quelles, aucune copie) :
#   MOTIF_DIVISION_PRECISION, _NotEvaluable : motif et signal « non évaluable » ;
#   _xs_decimal, _decimal_operand, _raw_texts : lecture xs:decimal d'une valeur ;
#   _slack : fonction u:slack (lignes 62 à 67 du fichier source) ;
#   _rounded_sum : round(sum(…) * 10 * 10) div 100 (fn:round, demis vers +infini) ;
#   _LineOperands, _expected_net, _r120_satisfied : variables de la règle des
#     lignes et réponse de l'assertion R120 (encadrements de la division) ;
#   _percentage_without_base, _base_without_percentage, _reaches_general_rule :
#     prédicats des règles des lignes 286, 289, 292 ; _r040_operands : opérandes
#     de R040 ; _item_kind, _item_parent, _ItemDesignation, _TERM_* : nature,
#     parent et termes métier d'une remise ou d'une charge ;
#   _money, _with_currency, _shared_currency, _computed, _percent, _unit_phrase :
#     montants, résultats et unités cités dans les messages.
from rules.profiles.peppol_bis_invoice import (
    MOTIF_DIVISION_PRECISION,
    _TERM_AMOUNT,
    _TERM_BASE,
    _TERM_GROUP,
    _TERM_PERCENT,
    _ItemDesignation,
    _LineOperands,
    _NotEvaluable,
    _base_without_percentage,
    _computed,
    _decimal_operand,
    _expected_net,
    _item_kind,
    _item_parent,
    _money,
    _percent,
    _percentage_without_base,
    _r040_operands,
    _r120_satisfied,
    _raw_texts,
    _reaches_general_rule,
    _rounded_sum,
    _shared_currency,
    _slack,
    _unit_phrase,
    _with_currency,
    _xs_decimal,
)
# Lot 3 — données lues par les compléments syntaxiques et les listes de codes
# (classes de la facture UBL, mêmes éléments ; classe propre à l'avoir pour R080).
from models.credit_note import CreditNoteAdditionalReferences
from models.ubl_invoice import (
    UblDateOccurrence,
    UblEmbeddedDocumentOccurrence,
    UblEmptyElement,
    UblLineDocumentReference,
    UblPeriodDescriptionCode,
    UblReasonCodeOccurrence,
)
# Lot 3 — primitives pures des règles Peppol de la facture, sans lien avec le
# type de document (importées telles quelles, aucune copie) :
#   _DOCUMENT_ELEMENT_NAMES : noms des éléments de document (« ubl:Invoice »,
#     « cn:CreditNote ») ;
#   _castable_as_xs_date : « valeur castable as xs:date » (F001) ;
#   _enclosing_line_label, _local, _enumeration : ligne qui contient un élément,
#     nom sans préfixe, énumération « A, B et C » ;
#   _EMPTY_STATE, _ONLY_SPACES : constats de R008 accordés ;
#   _is_germany, _shown_country : variables $supplierCountryIsDE et
#     $customerCountryIsDE de R002, pays cités dans le message ;
#   _first_text_node, _scope_listed_codes, _code_variant, _ATTRIBUTE_SPACING_GAP :
#     lecture « normalize-space(text()) = $code », portée et formulation
#     « écriture » des règles de listes de codes.
# Listes de codes : les objets de la facture Peppol (listes des assertions CEN
# BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24, artefacts CEN 1.3.16, EUPL 1.2),
# importés tels quels sous leurs identifiants — jamais une seconde copie.
from rules.profiles.peppol_bis_invoice import (
    CODE_LIST_BR_CL_06,
    CODE_LIST_BR_CL_06_ID,
    CODE_LIST_BR_CL_19,
    CODE_LIST_BR_CL_19_ID,
    CODE_LIST_BR_CL_20,
    CODE_LIST_BR_CL_20_ID,
    CODE_LIST_BR_CL_24,
    CODE_LIST_BR_CL_24_ID,
    _ATTRIBUTE_SPACING_GAP,
    _DOCUMENT_ELEMENT_NAMES,
    _EMPTY_STATE,
    _ONLY_SPACES,
    _castable_as_xs_date,
    _code_variant,
    _enclosing_line_label,
    _enumeration,
    _first_text_node,
    _is_germany,
    _local,
    _scope_listed_codes,
    _shown_country,
)

__all__ = [
    "RULESET_ID", "SOURCE_REF", "SOURCE_REF_BY_IMPLEMENTATION",
    "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "INTERCEPTED_UPSTREAM", "MOTIF_FRAGMENTED_TEXT", "SCOPE_EVALUATED",
    "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
    # Lot 2
    "MOTIF_DIVISION_PRECISION",
    # Lot 3
    "CODE_LISTS", "WITHHELD_CODE_LIST_RULES", "WITHHELD_CODE_LIST_MOTIF",
]

RULESET_ID = "PEPPOL_BIS_CREDITNOTE"

# Règle officielle dont le défaut est arrêté avant ce ruleset, par la
# reconnaissance du profil (liste fermée). Elle n'est ni livrée, ni exécutée,
# ni comptée comme évaluée.
INTERCEPTED_UPSTREAM: tuple[str, ...] = ("PEPPOL-EN16931-R001",)

_EVALUATED: Scope = (SCOPE_EVALUATED, None)
_NOT_APPLICABLE: Scope = (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
_MULTIPLE_VALUES: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_MULTIPLE_VALUES)
_FRAGMENTED_TEXT: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_FRAGMENTED_TEXT)
_UNREADABLE_VALUE: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)


# ============================================================
# Outils communs
# ============================================================

def _require_credit_note(model: object) -> CreditNote:
    """Modèle de l'avoir UBL lu par le parser de l'avoir ; tout autre modèle est
    refusé (facture UBL, facture du service historique AIFE, facture CII)."""
    if not isinstance(model, CreditNote):
        raise TypeError("UBL_CREDIT_NOTE_MODEL_REQUIRED")
    return model


def _determined(value, code: str):
    """Liste du modèle renseignée par le parser ; None = précondition indisponible."""
    if value is None:
        raise ValueError(code)
    return value


# La racine est l'avoir. Un élément CreditNote ou Invoice placé plus bas (dans
# une extension) est un autre contexte des mêmes assertions : il est désigné
# par sa situation, jamais confondu avec l'avoir.
_ROOT_WORDING = _Wording("L'avoir", "l'avoir", "de l'avoir")
_NESTED_WORDING = _Wording("Un document placé à l'intérieur de l'avoir", "ce document", "de ce document")


def _violation(
    rule_id: str, *, bt: str, field_name: str, xpath: str, line: Optional[int],
    variant: Optional[str] = None, values: Optional[dict] = None,
    received: Optional[str] = None, expected: Optional[str] = None,
    wording: _Wording = _ROOT_WORDING,
) -> RuleError:
    """Construit la violation et rend son message (template du registre Peppol
    de l'avoir). Le texte ne contient ni identifiant de règle ni chemin XML : ils
    sont portés par `rule_id`, `bt`, `field_name`, `xml_tag` et `line`."""
    template_id = peppol_template_id(rule_id, variant)
    available = {"sujet": wording.sujet, "document": wording.document, "de_document": wording.de_document}
    if values:
        available.update(values)
    template = PEPPOL_CREDITNOTE_REGISTRY.get_template(template_id)
    rendered = PEPPOL_CREDITNOTE_REGISTRY.render(
        template_id, {name: available[name] for name in template.required_placeholders})
    return RuleError(
        code="REJ_SEMAN",
        rule_id=rule_id,
        bt=bt,
        field_name=field_name,
        xml_tag=xpath,
        received_value=received,
        expected_value=expected,
        message=rendered.message,
        recommendation=rendered.recommendation or "",
        line=line,
    )


def _path(location, default: str) -> str:
    return location.path if location is not None else default


def _line(location) -> Optional[int]:
    return location.line if location is not None else None


# ============================================================
# Contexte « ubl-creditnote:CreditNote | ubl-invoice:Invoice » (ligne 264)
# ============================================================
# Chaque élément CreditNote ou Invoice du fichier : la racine, et tout élément
# de ce nom placé plus bas. Les chemins des assertions sont relatifs à cet
# élément : ils lisent ses enfants directs.

def _document_contexts(credit_note: CreditNote) -> List[UblDocumentContext]:
    return _determined(credit_note.document_contexts, "DOCUMENT_CONTEXTS_UNDETERMINED")


def _context_wording(context: UblDocumentContext) -> _Wording:
    return _ROOT_WORDING if context.is_root else _NESTED_WORDING


def _context_path(context: UblDocumentContext) -> str:
    return _path(context.location, "/cn:CreditNote")


def _scope_document_contexts(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _document_contexts(credit_note) else _NOT_APPLICABLE


# ------------------------------------------------------------
# Identifiants du document reconnu — PEPPOL-EN16931-R007 et R004
# ------------------------------------------------------------
# Ces deux règles lisent la racine du fichier : c'est le document que la
# reconnaissance du profil a identifié.

def _root_context(credit_note: CreditNote) -> Optional[UblDocumentContext]:
    return next((context for context in _document_contexts(credit_note) if context.is_root), None)


# PEPPOL-EN16931-R007 (ligne 266), contexte ligne 264 :
#   $profile != 'Unknown'
# avec la variable globale $profile (lignes 18 à 29), qui vaut 'Unknown' sauf si
#   normalize-space(/*/cbc:ProfileID)
# est l'un des quatre identifiants de processus approuvés (ceux du registre :
# PEPPOL_BIS_PROCESS_IDS — la règle officielle les admet tous, même si le
# support local de l'avoir se limite au processus Billing 01, qui est le seul à
# faire reconnaître le profil). « /*/cbc:ProfileID » désigne les cbc:ProfileID
# enfants de la racine du fichier ; normalize-space en lit la valeur textuelle
# ENTIÈRE — tous les nœuds texte réunis, un commentaire placé dans l'élément
# n'en fait pas partie. La reconnaissance du profil, elle, s'arrête au premier
# commentaire : un identifiant Billing 01 suivi d'un commentaire puis d'un autre
# texte est reconnu, mais sa valeur entière n'est pas un identifiant approuvé —
# la règle est violée.
# Le schéma n'admet qu'un cbc:ProfileID à la racine, et la reconnaissance
# refuse un document qui en porte plusieurs ; s'il y en avait plusieurs,
# normalize-space recevrait plusieurs éléments (erreur de type) : NON ÉVALUABLE.
# La variable est globale : le défaut est celui de la racine, signalé une fois.

def _scope_r007(credit_note: CreditNote) -> Scope:
    root = _root_context(credit_note)
    if root is None:
        return _NOT_APPLICABLE
    if len(root.profile_ids) > 1:
        return _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_cn_r007(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R007 (ligne 266) : la valeur textuelle entière de
    cbc:ProfileID, espaces XML normalisés, est un identifiant de processus
    approuvé (texte de l'assertion et de sa variable : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r007(credit_note)[0] != SCOPE_EVALUATED:
        return []
    root = _root_context(credit_note)
    value = _normalize_space(root.profile_ids[0]) if root.profile_ids else ""
    if value in PEPPOL_BIS_PROCESS_IDS:
        return []
    return [_violation(
        "PEPPOL-EN16931-R007", bt="BT-23", field_name="Identifiant du processus de facturation",
        xpath=_context_path(root) + "/cbc:ProfileID",
        line=credit_note.xml_lines.get("profile_id") or _line(root.location),
        values={"observed": f" (« {value} »)" if value else "", "standard": PEPPOL_BIS_PROCESS_IDS[0]},
        received=value or None,
    )]


# PEPPOL-EN16931-R004 (ligne 269), contexte ligne 264 :
#   starts-with(normalize-space(cbc:CustomizationID/text()), '<préfixe>')
#   and not(contains(normalize-space(cbc:CustomizationID/text()), '::'))
# (<préfixe> : PEPPOL_BIS_CUSTOMIZATION_PREFIX, lu dans le registre.)
# « cbc:CustomizationID/text() » est la séquence des nœuds texte de l'élément.
# Avec un seul nœud texte, l'assertion s'évalue — et elle est alors toujours
# vraie pour un avoir reconnu : ce nœud est le texte que la reconnaissance du
# profil a lu et accepté avec la même condition. Avec plusieurs nœuds texte (un
# commentaire placé à l'intérieur de l'élément), normalize-space reçoit une
# séquence de plus d'un élément : erreur de type XPath, l'assertion ne peut pas
# être évaluée — la règle est NON ÉVALUABLE, jamais satisfaite ni violée.
# Cette règle n'émet donc jamais de violation ; elle empêche qu'un avoir dont
# l'identifiant de spécification n'est pas évaluable soit présenté sans aucune
# réserve. Elle n'a pas de gabarit de message. Si l'assertion était fausse sur
# un avoir reconnu (ce qui contredirait la reconnaissance), la règle lève une
# exception : défaillance technique, jamais un succès silencieux.

def _scope_r004(credit_note: CreditNote) -> Scope:
    root = _root_context(credit_note)
    if root is None:
        return _NOT_APPLICABLE
    if len(root.customization_id_text_nodes) > 1:
        return _MULTIPLE_VALUES
    if any(len(nodes) > 1 for nodes in root.customization_id_text_nodes):
        return _FRAGMENTED_TEXT
    return _EVALUATED


def check_peppol_cn_r004(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R004 (ligne 269) : l'identifiant de spécification commence
    par le préfixe officiel et ne contient pas « :: » (texte de l'assertion et
    portée : commentaire ci-dessus). Aucune violation n'est jamais émise."""
    credit_note = _require_credit_note(model)
    if _scope_r004(credit_note)[0] != SCOPE_EVALUATED:
        return []
    root = _root_context(credit_note)
    nodes = [node for element in root.customization_id_text_nodes for node in element]
    value = _normalize_space(nodes[0]) if nodes else ""
    if value.startswith(PEPPOL_BIS_CUSTOMIZATION_PREFIX) and "::" not in value:
        return []
    raise ValueError("SPECIFICATION_IDENTIFIER_NOT_RECOGNISED")


def check_peppol_cn_r003(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R003 (ligne 268), contexte ligne 264 :
        cbc:BuyerReference or cac:OrderReference/cbc:ID
    Tests d'existence : la référence de l'acheteur (BT-10) ou l'identifiant de
    la référence de commande (BT-13) existe. Un élément présent et vide existe
    (le pattern des éléments vides est une autre règle, PEPPOL-EN16931-R008, non
    livrée à ce lot)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for context in _document_contexts(credit_note):
        if context.buyer_references or context.order_reference_ids:
            continue
        errors.append(_violation(
            "PEPPOL-EN16931-R003", bt="BT-10", field_name="Référence de l'acheteur ou du bon de commande",
            xpath=_context_path(context) + "/cbc:BuyerReference", line=_line(context.location),
            wording=_context_wording(context),
        ))
    return errors


# ============================================================
# Contextes « cac:AccountingCustomerParty/cac:Party » (ligne 278) et
# « cac:AccountingSupplierParty/cac:Party » (ligne 282)
# ============================================================

def _customer_parties(credit_note: CreditNote) -> List[UblPartyOccurrence]:
    return _determined(credit_note.customer_parties, "CUSTOMER_PARTIES_UNDETERMINED")


def _supplier_parties(credit_note: CreditNote) -> List[UblPartyOccurrence]:
    return _determined(credit_note.supplier_parties, "SUPPLIER_PARTIES_UNDETERMINED")


def _scope_customer_parties(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _customer_parties(credit_note) else _NOT_APPLICABLE


def _scope_supplier_parties(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _supplier_parties(credit_note) else _NOT_APPLICABLE


def _check_endpoint(rule_id: str, bt: str, field_name: str, default_path: str,
                    parties: List[UblPartyOccurrence], variant: Optional[str] = None) -> List[RuleError]:
    """Assertion « cbc:EndpointID » : l'élément existe dans le cac:Party (test
    d'existence ; un élément présent et vide existe)."""
    return [
        _violation(rule_id, bt=bt, field_name=field_name, variant=variant,
                   xpath=_path(party.location, default_path) + "/cbc:EndpointID", line=_line(party.location))
        for party in parties if not party.endpoint_ids
    ]


def check_peppol_cn_r010(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R010 (ligne 279), contexte ligne 278
    (cac:AccountingCustomerParty/cac:Party, où qu'il soit) :
        cbc:EndpointID
    Adresse électronique de l'acheteur (BT-49). Le schéma n'impose pas
    cac:Party dans cac:AccountingCustomerParty : sans cac:Party, la règle est
    NON APPLICABLE. Formulation propre à l'avoir (variante « avoir ») : la
    recommandation de la facture parle des factures que l'acheteur reçoit."""
    credit_note = _require_credit_note(model)
    return _check_endpoint(
        "PEPPOL-EN16931-R010", "BT-49", "Adresse électronique de l'acheteur",
        "/cn:CreditNote/cac:AccountingCustomerParty/cac:Party", _customer_parties(credit_note), variant="avoir")


def check_peppol_cn_r020(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R020 (ligne 283), contexte ligne 282
    (cac:AccountingSupplierParty/cac:Party, où qu'il soit) :
        cbc:EndpointID
    Adresse électronique du vendeur (BT-34). Sans cac:Party, la règle est NON
    APPLICABLE."""
    credit_note = _require_credit_note(model)
    return _check_endpoint(
        "PEPPOL-EN16931-R020", "BT-34", "Adresse électronique du vendeur",
        "/cn:CreditNote/cac:AccountingSupplierParty/cac:Party", _supplier_parties(credit_note))


# ============================================================
# Contexte des montants (ligne 307) — PEPPOL-EN16931-R051
# ============================================================
# Contexte (ligne 307), où que soit l'élément :
#   cbc:Amount | cbc:BaseAmount | cbc:PriceAmount
#   | cac:TaxTotal[cac:TaxSubtotal]/cbc:TaxAmount | cac:TaxSubtotal/cbc:TaxAmount
#   | cbc:TaxableAmount | cbc:LineExtensionAmount | cbc:TaxExclusiveAmount
#   | cbc:TaxInclusiveAmount | cbc:AllowanceTotalAmount | cbc:ChargeTotalAmount
#   | cbc:PrepaidAmount | cbc:PayableRoundingAmount | cbc:PayableAmount
# Le montant d'un cac:TaxTotal sans cac:TaxSubtotal n'est pas visé : c'est le
# montant total de TVA dans la devise de comptabilisation (BT-111). Dans un
# avoir, ces éléments figurent dans les totaux, les ventilations de TVA, les
# remises et charges (de l'avoir, d'une ligne d'avoir ou d'un prix) et les
# lignes d'avoir (montant net, prix) : chacun est visé, où qu'il soit.
# Assertion (ligne 308) :
#   @currencyID = $documentCurrencyCode
# avec la variable globale (ligne 53) :
#   <let name="documentCurrencyCode" value="/*/cbc:DocumentCurrencyCode" />
# La variable désigne les cbc:DocumentCurrencyCode enfants de la racine du
# fichier (jamais ceux d'un élément placé plus bas). Comparaison générale de
# deux valeurs non typées : l'attribut est comparé, caractère pour caractère, à
# la valeur textuelle de l'élément — sans normalize-space. Sans attribut, ou
# sans cbc:DocumentCurrencyCode, la comparaison est fausse : la règle est
# violée.

def _amount_label(amount: UblAmountOccurrence) -> tuple[str, str, bool]:
    """(désignation en tête de phrase, nom du champ, féminin). Dans la phrase,
    un montant placé dans une ligne d'avoir de niveau document est suivi de la
    position de cette ligne."""
    article, noun, feminine = (
        _AMOUNT_LABELS.get((amount.element, amount.parent)) or _AMOUNT_LABELS[(amount.element, None)])
    position = amount.location.credit_note_line if amount.location is not None else None
    suffix = f" de la ligne d'avoir n° {position}" if position is not None else ""
    return _capitalized(article + noun + suffix), _capitalized(noun), feminine


def _r051_amounts(credit_note: CreditNote) -> List[UblAmountOccurrence]:
    amounts = _determined(credit_note.amount_occurrences, "AMOUNT_OCCURRENCES_UNDETERMINED")
    return [amount for amount in amounts if _in_r051_context(amount)]


def _root_document_currency_codes(credit_note: CreditNote) -> List[str]:
    """$documentCurrencyCode : valeur textuelle de chaque cbc:DocumentCurrencyCode
    enfant de la racine du fichier, telle quelle."""
    return [code for context in _document_contexts(credit_note) if context.is_root
            for code in context.document_currency_codes]


def _scope_r051(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _r051_amounts(credit_note) else _NOT_APPLICABLE


def check_peppol_cn_r051(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R051 (ligne 308), contexte ligne 307 (chaque montant visé,
    où qu'il soit) :
        @currencyID = $documentCurrencyCode
    Une violation par montant dont l'attribut currencyID n'est pas, caractère
    pour caractère, la valeur d'un cbc:DocumentCurrencyCode de la racine."""
    credit_note = _require_credit_note(model)
    expected_codes = _root_document_currency_codes(credit_note)
    shown_codes = [_normalize_space(code) for code in expected_codes if _normalize_space(code)]
    errors: List[RuleError] = []
    for amount in _r051_amounts(credit_note):
        currency = amount.currency_id
        if currency is not None and currency in expected_codes:
            continue
        designation, field_name, feminine = _amount_label(amount)
        found = _normalize_space(currency)
        if currency is None:
            constat = "n'indique aucune devise"
        elif not found:
            constat = "indique une devise sans valeur"
        else:
            constat = f"est exprimé{'e' if feminine else ''} en {found}"
        values = {"montant": designation, "observed": _shown_value(amount.raw_text), "constat": constat}
        if not shown_codes:
            # Formulation propre à l'avoir (variante « devise_absente_avoir ») :
            # celle de la facture accorde « établie » avec « la facture ».
            variant = "devise_absente_avoir"
        elif found and found in shown_codes:
            # Mêmes codes aux espaces XML près : la comparaison officielle porte
            # sur le texte exact, sans normalize-space.
            variant = "ecriture"
        else:
            variant = None
            values["expected"] = " ou ".join(shown_codes)
        errors.append(_violation(
            "PEPPOL-EN16931-R051", bt="BT-5", field_name=field_name,
            xpath=_path(amount.location, "/cn:CreditNote//" + amount.element), line=_line(amount.location),
            variant=variant, values=values, received=currency,
            expected=shown_codes[0] if shown_codes else None,
        ))
    return errors


# ============================================================
# Totaux de TVA (contexte ligne 264) — PEPPOL-EN16931-R053, R054, R055
# ============================================================

def _first_tax_total_line(context: UblDocumentContext, with_subtotals: Optional[bool] = None) -> Optional[int]:
    for total in context.tax_totals:
        if with_subtotals is None or total.has_subtotals is with_subtotals:
            return _line(total.location)
    return _line(context.location)


def check_peppol_cn_r053(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R053 (ligne 270), contexte ligne 264 :
        count(cac:TaxTotal[cac:TaxSubtotal]) = 1
    Dénombrement exact des cac:TaxTotal enfants directs qui portent au moins
    une cac:TaxSubtotal."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for context in _document_contexts(credit_note):
        count = sum(1 for total in context.tax_totals if total.has_subtotals)
        if count == 1:
            continue
        errors.append(_violation(
            "PEPPOL-EN16931-R053", bt="BT-110", field_name="Total de TVA détaillé par ventilations",
            xpath=_context_path(context) + "/cac:TaxTotal", line=_first_tax_total_line(context, True),
            variant="aucun" if count == 0 else "plusieurs", values={"count": count},
            received=str(count), expected="1", wording=_context_wording(context),
        ))
    return errors


def check_peppol_cn_r054(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R054 (ligne 271), contexte ligne 264 :
        count(cac:TaxTotal[not(cac:TaxSubtotal)]) = (if (cbc:TaxCurrencyCode) then 1 else 0)
    Dénombrement exact des cac:TaxTotal enfants directs sans cac:TaxSubtotal :
    un seul si cbc:TaxCurrencyCode existe (un élément vide existe), aucun
    sinon."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for context in _document_contexts(credit_note):
        count = sum(1 for total in context.tax_totals if not total.has_subtotals)
        declared = bool(context.tax_currency_codes)
        expected = 1 if declared else 0
        if count == expected:
            continue
        if not declared:
            variant = "sans_devise"
            values = {"totaux": "un total de TVA" if count == 1 else f"{count} totaux de TVA"}
        elif count == 0:
            variant, values = "absent", {"currency": _shown_currency(context.tax_currency_codes)}
        else:
            variant = "plusieurs"
            values = {"currency": _shown_currency(context.tax_currency_codes), "count": count}
        errors.append(_violation(
            "PEPPOL-EN16931-R054", bt="BT-111", field_name="Total de TVA dans la devise de comptabilisation",
            xpath=_context_path(context) + "/cac:TaxTotal", line=_first_tax_total_line(context, False),
            variant=variant, values=values, received=str(count), expected=str(expected),
            wording=_context_wording(context),
        ))
    return errors


# PEPPOL-EN16931-R055 (ligne 272), contexte ligne 264 :
#   not(cbc:TaxCurrencyCode)
#   or (cac:TaxTotal/cbc:TaxAmount[@currencyID=normalize-space(../../cbc:TaxCurrencyCode)] <= 0
#       and cac:TaxTotal/cbc:TaxAmount[@currencyID=normalize-space(../../cbc:DocumentCurrencyCode)] <= 0)
#   or (cac:TaxTotal/cbc:TaxAmount[@currencyID=normalize-space(../../cbc:TaxCurrencyCode)] >= 0
#       and cac:TaxTotal/cbc:TaxAmount[@currencyID=normalize-space(../../cbc:DocumentCurrencyCode)] >= 0)
# Deux séquences de montants, prises parmi les cbc:TaxAmount des cac:TaxTotal
# enfants directs : ceux dont l'attribut currencyID (tel quel) est le code de la
# devise de comptabilisation (normalize-space), et ceux dont il est le code de
# la devise du document (normalize-space). « ../.. » ramène du montant à
# l'élément de document : les deux codes sont ceux de cet élément.
# Comparaisons générales (XPath 2.0) : « séquence <= 0 » est vraie dès qu'UN
# élément de la séquence la satisfait, et fausse pour une séquence vide ; chaque
# montant, non typé, est converti en xs:double. L'assertion est donc fausse —
# règle violée — lorsqu'une des deux séquences est vide (aucun montant total de
# TVA dans cette devise), ou lorsque les montants sont de signes opposés ; un
# montant nul satisfait les deux comparaisons. Les signes sont ceux qui sont
# écrits dans l'avoir : aucun n'est inversé.
# NON ÉVALUABLE : normalize-space(...) reçoit plusieurs éléments (plusieurs
# cbc:TaxCurrencyCode ou cbc:DocumentCurrencyCode : erreur de type), ou un
# montant comparé n'est pas convertible en nombre (erreur de conversion). Ni
# l'un ni l'autre ne peut survenir à la racine d'un avoir conforme au schéma.

def _r055_sequences(context: UblDocumentContext):
    """(devise de comptabilisation, devise du document, montants dans la
    première, montants dans la seconde) pour un élément de document qui porte un
    cbc:TaxCurrencyCode ; None s'il n'en porte pas (assertion satisfaite)."""
    if not context.tax_currency_codes:
        return None
    amounts = [amount for total in context.tax_totals for amount in total.tax_amounts]
    tax_code = _normalize_space(context.tax_currency_codes[0])
    document_code = _normalize_space(context.document_currency_codes[0]) if context.document_currency_codes else ""
    in_tax = [amount for amount in amounts if amount.currency_id is not None and amount.currency_id == tax_code]
    in_document = [amount for amount in amounts
                   if amount.currency_id is not None and amount.currency_id == document_code]
    return tax_code, document_code, in_tax, in_document


def _scope_r055(credit_note: CreditNote) -> Scope:
    contexts = _document_contexts(credit_note)
    if not contexts:
        return _NOT_APPLICABLE
    for context in contexts:
        if not context.tax_currency_codes:
            continue
        has_amounts = any(total.tax_amounts for total in context.tax_totals)
        if has_amounts and (len(context.tax_currency_codes) > 1 or len(context.document_currency_codes) > 1):
            return _MULTIPLE_VALUES
        _tax_code, _document_code, in_tax, in_document = _r055_sequences(context)
        if any(_xs_double(amount.raw_text) is None for amount in in_tax + in_document):
            return _UNREADABLE_VALUE
    return _EVALUATED


def check_peppol_cn_r055(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R055 (ligne 272), contexte ligne 264 : le montant total de
    TVA et le montant total de TVA dans la devise de comptabilisation ont le
    même signe (texte de l'assertion et sémantique : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r055(credit_note)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for context in _document_contexts(credit_note):
        sequences = _r055_sequences(context)
        if sequences is None:
            continue
        _tax_code, _document_code, in_tax, in_document = sequences
        tax_values = [_xs_double(amount.raw_text) for amount in in_tax]
        document_values = [_xs_double(amount.raw_text) for amount in in_document]
        both_negative_or_zero = any(v <= 0 for v in tax_values) and any(v <= 0 for v in document_values)
        both_positive_or_zero = any(v >= 0 for v in tax_values) and any(v >= 0 for v in document_values)
        if both_negative_or_zero or both_positive_or_zero:
            continue
        wording = _context_wording(context)
        first = in_tax[0] if in_tax else None
        common = dict(
            bt="BT-111", field_name="Montant total de TVA dans la devise de comptabilisation",
            xpath=_path(first.location if first is not None else None,
                        _context_path(context) + "/cac:TaxTotal/cbc:TaxAmount"),
            line=_line(first.location) if first is not None else _first_tax_total_line(context),
            wording=wording,
        )
        if in_tax and in_document:
            errors.append(_violation(
                "PEPPOL-EN16931-R055", variant="signe",
                values={"document_amount": _shown_amounts(in_document), "tax_amount": _shown_amounts(in_tax)},
                received=_shown_amounts(in_tax), **common))
            continue
        tax_phrase = _currency_phrase("la devise de comptabilisation", context.tax_currency_codes)
        document_phrase = _currency_phrase(f"la devise {wording.de_document}", context.document_currency_codes)
        if not in_tax and not in_document:
            # Virgule avant « ni » lorsque la première devise est suivie d'une incise.
            link = ", ni dans" if "," in document_phrase else " ni dans"
            missing = f"aucun montant total de TVA n'est exprimé dans {document_phrase}{link} {tax_phrase}"
        elif not in_tax:
            missing = f"aucun montant total de TVA n'est exprimé dans {tax_phrase}"
        else:
            missing = f"aucun montant total de TVA n'est exprimé dans {document_phrase}"
        errors.append(_violation(
            "PEPPOL-EN16931-R055", variant="operande", values={"missing": missing}, **common))
    return errors


# ============================================================
# Contexte « cbc:TaxCurrencyCode » (ligne 274) — PEPPOL-EN16931-R005
# ============================================================
# Assertion (ligne 275) :
#   not(normalize-space(text()) = normalize-space(../cbc:DocumentCurrencyCode/text()))
# Pour chaque cbc:TaxCurrencyCode, où qu'il soit : son texte, espaces XML
# normalisés, est différent de celui du cbc:DocumentCurrencyCode porté par le
# même parent. Un élément sans texte, ou un cbc:DocumentCurrencyCode absent,
# donne '' : deux valeurs vides sont égales, la règle est violée.
# NON ÉVALUABLE : « text() » désigne les nœuds texte un par un ; lorsqu'il en
# renvoie plusieurs, normalize-space échoue sur une erreur de type. Deux
# causes, deux motifs : un commentaire placé dans l'élément en sépare deux
# (texte fragmenté) ; le parent porte plusieurs cbc:DocumentCurrencyCode
# (valeurs multiples).

def _tax_currency_codes(credit_note: CreditNote) -> List[UblTaxCurrencyCodeOccurrence]:
    return _determined(credit_note.tax_currency_code_occurrences, "TAX_CURRENCY_CODES_UNDETERMINED")


def _scope_r005(credit_note: CreditNote) -> Scope:
    occurrences = _tax_currency_codes(credit_note)
    if not occurrences:
        return _NOT_APPLICABLE
    for occurrence in occurrences:
        if len(occurrence.text_nodes) > 1:
            return _FRAGMENTED_TEXT
        if len(occurrence.sibling_document_currency_text_nodes) > 1:
            # Un seul cbc:DocumentCurrencyCode dont le texte est coupé par un
            # commentaire, ou plusieurs éléments (nombre inconnu : plusieurs).
            single = occurrence.sibling_document_currency_count == 1
            return _FRAGMENTED_TEXT if single else _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_cn_r005(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R005 (ligne 275), contexte ligne 274 (chaque
    cbc:TaxCurrencyCode, où qu'il soit) : la devise de comptabilisation de la
    TVA (BT-6) est différente de la devise du document (BT-5)."""
    credit_note = _require_credit_note(model)
    if _scope_r005(credit_note)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for occurrence in _tax_currency_codes(credit_note):
        tax_code = _normalize_space(occurrence.text_nodes[0] if occurrence.text_nodes else None)
        document_code = _normalize_space(
            occurrence.sibling_document_currency_text_nodes[0]
            if occurrence.sibling_document_currency_text_nodes else None)
        if tax_code != document_code:
            continue
        at_root = occurrence.location is None or occurrence.location.document_level
        errors.append(_violation(
            "PEPPOL-EN16931-R005", bt="BT-6", field_name="Devise de comptabilisation de la TVA",
            xpath=_path(occurrence.location, "/cn:CreditNote/cbc:TaxCurrencyCode"), line=_line(occurrence.location),
            variant=None if tax_code else "vide", values={"currency": tax_code},
            received=tax_code or None, wording=_ROOT_WORDING if at_root else _NESTED_WORDING,
        ))
    return errors


# ============================================================
# LOT 2 — remises, charges et lignes
# ============================================================
# Sept règles, dans l'ordre d'exécution (celui de la facture Peppol, R16-b
# lot 2) : PEPPOL-EN16931-R040, R041, R042, R043 (remises et charges), R120,
# R121 (lignes), R130 (unité de la quantité de base du prix).
#
# Même pattern que le lot 1 (lignes 262 à 437 du fichier source). Règles de ce
# pattern qui portent les sept assertions du lot, avec celles qui les
# précèdent :
#   l.264, l.274, l.278, l.282   document, cbc:TaxCurrencyCode, parties (lot 1)
#   l.286  …/cac:AllowanceCharge[cbc:MultiplierFactorNumeric and not(cbc:BaseAmount)]   (R041)
#   l.289  …/cac:AllowanceCharge[not(cbc:MultiplierFactorNumeric) and cbc:BaseAmount]   (R042)
#   l.292  …/cac:AllowanceCharge                                                        (R040, R043)
#   l.301  cac:PaymentMeans[…]                                    (non livrée)
#   l.307  montants                                               (R051, lot 1)
#   l.311, l.314  …/cac:InvoicePeriod/cbc:StartDate, …/cbc:EndDate (non livrées)
#   l.318  cac:InvoiceLine | cac:CreditNoteLine                   (R120, R121 ; R100 et R101 : lot 3)
#   l.361  cac:Price/cac:AllowanceCharge                          (non livrée)
#   l.366  cac:Price/cbc:BaseQuantity[@unitCode]                  (R130)
# Dans un pattern, un nœud n'est traité que par la PREMIÈRE règle dont le
# contexte lui correspond.
#   - Les contextes des lignes 286, 289 et 292 désignent les mêmes éléments
#     (chemins ci-dessous), départagés par leurs prédicats : une remise ou une
#     charge qui porte un pourcentage sans montant de base est captée par la
#     règle 286 (R041 échoue : son test est false()) et n'atteint PAS la règle
#     292 — R040 et R043 ne sont pas évaluées pour elle. De même, un montant de
#     base sans pourcentage est capté par la règle 289 (R042). Seules les remises
#     et charges qui portent les deux, ou aucun des deux, atteignent la règle 292.
#   - Les règles placées avant la ligne 286 (document, devise de
#     comptabilisation, parties) désignent des éléments d'autres noms : aucune ne
#     capte un cac:AllowanceCharge.
#   - Aucune règle placée avant la ligne 318 ne capte une ligne, ni avant la
#     ligne 366 un cbc:BaseQuantity (le contexte des montants, ligne 307, ne
#     nomme que des éléments de montant ; celui de la ligne 361 désigne un
#     cac:AllowanceCharge) : ces deux contextes ne perdent aucun nœud.
#   - Les autres patterns (éléments vides l.239, R080 l.257, règles nationales,
#     listes de codes) n'ôtent aucun nœud à celui-ci.
#
# Contextes des remises et des charges (lignes 286, 289, 292), prédicats mis à
# part :
#   ubl-invoice:Invoice/cac:AllowanceCharge
#   | ubl-invoice:Invoice/cac:InvoiceLine/cac:AllowanceCharge
#   | ubl-creditnote:CreditNote/cac:AllowanceCharge
#   | ubl-creditnote:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge
# Chemins à deux niveaux : la remise ou la charge enfant direct d'un élément de
# document, et celle d'une ligne elle-même enfant direct de cet élément. Ni celle
# d'un prix (cac:Price/cac:AllowanceCharge), ni celle d'une sous-ligne
# (cac:SubCreditNoteLine), ni celle d'une ligne placée ailleurs ne sont visées.
# Ces chemins ne commencent pas par « / » : ils désignent tout élément
# CreditNote ou Invoice, où qu'il soit — la racine, et un élément de ce nom
# placé dans une extension, traité comme au lot 1.
# Les contextes des lignes (ligne 318) et de la quantité de base (ligne 366)
# sont relatifs : toute cac:CreditNoteLine ou cac:InvoiceLine du fichier (une
# cac:SubCreditNoteLine n'en est pas une), tout cac:Price/cbc:BaseQuantity qui
# porte un attribut unitCode.
#
# Ce que le schéma de l'avoir garantit (schemas/oasis_ubl_2_1/, y compris à
# l'intérieur d'une extension, dont le contenu est validé lorsqu'il est
# déclaré) :
#   - cbc:Amount, cbc:BaseAmount, cbc:LineExtensionAmount, cbc:PriceAmount,
#     cbc:MultiplierFactorNumeric et les quantités sont des xs:decimal : toute
#     valeur admise est convertible par xs:decimal(…) ; cbc:ChargeIndicator est
#     un xs:boolean : « true », « false », « 1 » et « 0 » seulement ;
#   - un cac:AllowanceCharge porte exactement un cbc:ChargeIndicator et un
#     cbc:Amount, au plus un cbc:MultiplierFactorNumeric et un cbc:BaseAmount ;
#     une ligne d'avoir porte AU PLUS un cbc:LineExtensionAmount et une
#     cbc:CreditedQuantity (les deux sont facultatifs dans le schéma de l'avoir,
#     contrairement à la facture), au plus un cac:Price ; un cac:Price porte
#     exactement un cbc:PriceAmount et au plus un cbc:BaseQuantity.
# Une valeur que xs:decimal(…) refuserait, ou plusieurs éléments là où
# l'assertion en attend un, ne peuvent donc pas survenir après le schéma ; s'ils
# survenaient, l'assertion échouerait sur une erreur : la règle est NON
# ÉVALUABLE, jamais violée ni satisfaite. Restent atteignables : un commentaire
# placé dans un cbc:ChargeIndicator (R043), une division qui ne tombe pas juste
# (R120), et l'absence du montant net, de la quantité ou du prix d'une ligne
# d'avoir (R120 compte alors 0, 1 ou 0, comme l'assertion).
#
# Signes : les montants, quantités et prix sont pris tels qu'ils sont écrits ;
# aucune règle n'inverse un signe (un avoir n'est pas une facture négative).
# Arithmétique : valeurs décimales exactes (aucun flottant), fractions pour les
# comparaisons. Primitives communes avec la facture Peppol (importées telles
# quelles, voir l'en-tête du module) : lecture xs:decimal, u:slack, sommes
# arrondies au centime, affichage des montants.

def _allowance_charge_contexts(credit_note: CreditNote) -> List[UblAllowanceChargeValues]:
    return _determined(credit_note.allowance_charge_contexts, "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED")


def _line_contexts(credit_note: CreditNote) -> List[CreditNoteLineContext]:
    return _determined(credit_note.line_contexts, "LINE_CONTEXTS_UNDETERMINED")


def _price_base_quantities(credit_note: CreditNote) -> List[CreditNotePriceBaseQuantity]:
    return _determined(credit_note.price_base_quantities, "PRICE_BASE_QUANTITIES_UNDETERMINED")


# ------------------------------------------------------------
# Désignation des lignes, des remises et des charges
# ------------------------------------------------------------
# Une ligne d'avoir de niveau document est désignée comme dans les règles
# EN 16931 de l'avoir (même fonction) : « ligne d'avoir n° 2 », avec son
# identifiant s'il diffère de sa position. Une autre ligne est désignée par sa
# situation : « ligne d'avoir placée à l'intérieur d'un autre élément » (une
# cac:CreditNoteLine d'un avoir placé dans une extension), « ligne d'un
# document placé à l'intérieur de l'avoir » (une cac:InvoiceLine, qui ne peut
# figurer dans un avoir qu'à l'intérieur d'une extension) ; précédée de son rang
# lorsque le document en porte plusieurs, suivie de son identifiant lorsqu'il
# est lisible.

_NESTED_CREDIT_NOTE_LINE = "ligne d'avoir placée à l'intérieur d'un autre élément"
_NESTED_INVOICE_LINE = "ligne d'un document placé à l'intérieur de l'avoir"
_NESTED_ITEM_DOCUMENT = "d'un document placé à l'intérieur de l'avoir"


def _line_labels(credit_note: CreditNote) -> Dict[str, str]:
    """Emplacement XML réel d'une ligne -> sa désignation."""
    labels = {xpath: label for xpath, label, _line in _en16931_credit_note_lines(credit_note)}
    others = [line for line in (credit_note.line_contexts or [])
              if line.location is not None and line.location.path not in labels]
    for position, line in enumerate(others, 1):
        label = _NESTED_INVOICE_LINE if line.element == "cac:InvoiceLine" else _NESTED_CREDIT_NOTE_LINE
        if len(others) > 1:
            label = f"{_ordinal(position)} {label}"
        identifier = _normalize_space(line.line_ids[0]) if line.line_ids else ""
        if identifier:
            label += f" (identifiant « {identifier} »)"
        labels[line.location.path] = label
    return labels


def _line_label(labels: Dict[str, str], location, element: Optional[str]) -> str:
    if location is not None and location.path in labels:
        return labels[location.path]
    return _NESTED_INVOICE_LINE if element == "cac:InvoiceLine" else _NESTED_CREDIT_NOTE_LINE


def _item_designations(credit_note: CreditNote, items: List[UblAllowanceChargeValues]) -> List[_ItemDesignation]:
    """Désignation de chaque remise ou charge reçue, dans l'ordre (même
    construction que pour la facture Peppol).

    Niveau document : « remise appliquée à l'ensemble de l'avoir (20.00 EUR) ».
    Ligne : « remise de 20.00 EUR appliquée à la ligne d'avoir n° 1 ». Lorsque le
    même élément porte plusieurs remises (ou plusieurs charges), chacune est
    précédée de son rang (« 2e remise… »)."""
    labels = _line_labels(credit_note)
    kinds = [_item_kind(item) for item in items]
    groups = [(_item_parent(item), kind) for item, kind in zip(items, kinds)]
    sizes: Dict[tuple, int] = {}
    for group in groups:
        sizes[group] = sizes.get(group, 0) + 1
    ranks: Dict[tuple, int] = {}
    designations: List[_ItemDesignation] = []
    for index, item in enumerate(items):
        kind, group = kinds[index], groups[index]
        noun = "remise ou charge" if kind is None else ("charge" if kind else "remise")
        ranks[group] = ranks.get(group, 0) + 1
        prefix = f"{_ordinal(ranks[group])} " if sizes[group] > 1 else ""
        money = _money(item.amounts[0]) if item.amounts and _normalize_space(item.amounts[0].raw_text) else ""
        line_level = item.line_location is not None
        if line_level:
            line = _line_label(labels, item.line_location, item.line_element)
            label = f"{prefix}{noun}" + (f" de {money}" if money else "") + f" appliquée à la {line}"
        else:
            wording = _NESTED_ITEM_DOCUMENT if item.document_is_root is False else _ROOT_WORDING.de_document
            label = f"{prefix}{noun} appliquée à l'ensemble {wording}" + (f" ({money})" if money else "")
        designations.append(_ItemDesignation(label=label, noun=noun, charge=kind, line_level=line_level))
    return designations


def _item_path(item: UblAllowanceChargeValues) -> str:
    return _path(item.location, "/cn:CreditNote//cac:AllowanceCharge")


def _designated(credit_note: CreditNote, selected: Callable[[UblAllowanceChargeValues], bool]):
    """(élément, désignation) pour chaque remise ou charge retenue ; le rang
    d'une remise se compte parmi TOUTES celles du même élément parent."""
    items = _allowance_charge_contexts(credit_note)
    return [(item, designation) for item, designation in zip(items, _item_designations(credit_note, items))
            if selected(item)]


# ------------------------------------------------------------
# Remises et charges — PEPPOL-EN16931-R041, R042, R040, R043
# ------------------------------------------------------------
# Prédicats des règles des lignes 286 et 289, et élément qui atteint la règle
# 292 : primitives de la facture Peppol (_percentage_without_base,
# _base_without_percentage, _reaches_general_rule), lues sur les mêmes données.

def _scope_r041(credit_note: CreditNote) -> Scope:
    items = _allowance_charge_contexts(credit_note)
    return _EVALUATED if any(map(_percentage_without_base, items)) else _NOT_APPLICABLE


def _scope_r042(credit_note: CreditNote) -> Scope:
    items = _allowance_charge_contexts(credit_note)
    return _EVALUATED if any(map(_base_without_percentage, items)) else _NOT_APPLICABLE


def check_peppol_cn_r041(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R041 (ligne 287), contexte ligne 286 (remise ou charge qui
    porte un pourcentage sans montant de base) :
        false()
    L'assertion échoue pour chaque élément du contexte : une violation par
    remise ou charge qui indique un pourcentage sans montant de base. Sans
    aucun élément de ce contexte, la règle est NON APPLICABLE."""
    credit_note = _require_credit_note(model)
    return [
        _violation(
            "PEPPOL-EN16931-R041", bt=designation.term(_TERM_BASE),
            field_name=f"Montant de base {designation.de_la}",
            xpath=_item_path(item) + "/cbc:BaseAmount", line=_line(item.location),
            values={"element": designation.label, "cette": designation.cette, "percent": _percent(item)},
        )
        for item, designation in _designated(credit_note, _percentage_without_base)
    ]


def check_peppol_cn_r042(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R042 (ligne 290), contexte ligne 289 (remise ou charge qui
    porte un montant de base sans pourcentage, et que la règle 286 n'a pas
    captée) :
        false()
    Une violation par remise ou charge qui indique un montant de base sans
    pourcentage. Sans aucun élément de ce contexte, la règle est NON
    APPLICABLE."""
    credit_note = _require_credit_note(model)
    return [
        _violation(
            "PEPPOL-EN16931-R042", bt=designation.term(_TERM_PERCENT),
            field_name=f"Pourcentage {designation.de_la}",
            xpath=_item_path(item) + "/cbc:MultiplierFactorNumeric", line=_line(item.location),
            values={"element": designation.label, "cette": designation.cette,
                    "base": " et ".join(_money(amount) for amount in item.base_amounts)},
        )
        for item, designation in _designated(credit_note, _base_without_percentage)
    ]


# PEPPOL-EN16931-R040 (lignes 293 à 297), contexte ligne 292 :
#   not(cbc:MultiplierFactorNumeric and cbc:BaseAmount)
#   or u:slack(if (cbc:Amount) then cbc:Amount else 0,
#              (xs:decimal(cbc:BaseAmount) * xs:decimal(cbc:MultiplierFactorNumeric)) div 100, 0.02)
# Le contexte ne reçoit que les éléments que les règles 286 et 289 n'ont pas
# captés : ils portent un pourcentage ET un montant de base, ou aucun des deux.
# Sans pourcentage ni montant de base, le premier membre est vrai : l'assertion
# est satisfaite. Avec les deux : le montant (0 s'il est absent) est comparé à
# « montant de base × pourcentage ÷ 100 », à 0.02 près, bornes incluses ;
# aucun arrondi (la division par 100 est exacte). Un montant négatif reste
# négatif : il n'est jamais comparé à la valeur absolue du calcul.
# NON ÉVALUABLE (impossible après le schéma) : plusieurs cbc:Amount,
# cbc:BaseAmount ou cbc:MultiplierFactorNumeric, ou une valeur que xs:decimal
# refuse. Lecture des opérandes : _r040_operands (primitive de la facture
# Peppol, mêmes données).

def _scope_r040(credit_note: CreditNote) -> Scope:
    items = [item for item in _allowance_charge_contexts(credit_note) if _reaches_general_rule(item)]
    if not items:
        return _NOT_APPLICABLE
    try:
        for item in items:
            _r040_operands(item)
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def check_peppol_cn_r040(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R040 (lignes 293 à 297), contexte ligne 292 : le montant
    d'une remise ou d'une charge qui porte un pourcentage et un montant de base
    est égal à ce montant de base multiplié par le pourcentage et divisé par
    100, à 0.02 près (texte de l'assertion : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r040(credit_note)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for item, designation in _designated(credit_note, _reaches_general_rule):
        operands = _r040_operands(item)
        if operands is None or _slack(*operands):
            continue
        _declared_value, expected = operands
        declared = item.amounts[0] if item.amounts else None
        currency = _shared_currency(list(item.amounts) + list(item.base_amounts))
        errors.append(_violation(
            "PEPPOL-EN16931-R040", bt=designation.term(_TERM_AMOUNT),
            field_name=f"Montant {designation.de_la}",
            xpath=_path(declared.location if declared is not None else None, _item_path(item) + "/cbc:Amount"),
            line=_line(declared.location) if declared is not None else _line(item.location),
            values={"element": designation.label, "cette": designation.cette, "percent": _percent(item),
                    "base": _money(item.base_amounts[0]), "expected": _with_currency(_computed(expected), currency)},
            received=_shown_value(declared.raw_text) if declared is not None else None,
            expected=_computed(expected),
        ))
    return errors


# PEPPOL-EN16931-R043 (ligne 298), contexte ligne 292 :
#   normalize-space(cbc:ChargeIndicator/text()) = 'true'
#   or normalize-space(cbc:ChargeIndicator/text()) = 'false'
# Comparaison de CHAÎNES : seules les écritures « true » et « false » (espaces
# XML de bord ignorés) satisfont l'assertion. Le schéma admet aussi « 1 » et
# « 0 » (xs:boolean) : ce sont les deux valeurs fautives qu'un avoir conforme au
# schéma peut porter. « cbc:ChargeIndicator/text() » désigne les nœuds texte un
# par un : un commentaire placé dans l'élément en sépare deux, normalize-space
# échoue sur une erreur de type — la règle est NON ÉVALUABLE (ce cas passe le
# schéma, qui lit la valeur entière) ; de même avec plusieurs
# cbc:ChargeIndicator (refusé par le schéma).
# Comme R040, la règle ne reçoit que les éléments que les règles 286 et 289
# n'ont pas captés : un indicateur « 1 » porté par une remise qui n'indique
# qu'un pourcentage n'est pas signalé par cette règle (R041 l'est).

def _scope_r043(credit_note: CreditNote) -> Scope:
    items = [item for item in _allowance_charge_contexts(credit_note) if _reaches_general_rule(item)]
    if not items:
        return _NOT_APPLICABLE
    for item in items:
        if sum(len(nodes) for nodes in item.charge_indicator_text_nodes) > 1:
            return _FRAGMENTED_TEXT if len(item.charge_indicator_text_nodes) == 1 else _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_cn_r043(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R043 (ligne 298), contexte ligne 292 : l'indicateur de
    remise ou de charge est écrit « true » ou « false » (texte de l'assertion
    et portée : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r043(credit_note)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for item, designation in _designated(credit_note, _reaches_general_rule):
        nodes = [node for element in item.charge_indicator_text_nodes for node in element]
        value = _normalize_space(nodes[0]) if nodes else ""
        if value in ("true", "false"):
            continue
        errors.append(_violation(
            "PEPPOL-EN16931-R043", bt=designation.term(_TERM_GROUP),
            field_name="Indicateur de remise ou de charge",
            xpath=_item_path(item) + "/cbc:ChargeIndicator", line=_line(item.location),
            values={"element": designation.label,
                    "constat": f"est écrit « {value} »" if value else "n'est pas renseigné"},
            received=value or None,
        ))
    return errors


# ------------------------------------------------------------
# Lignes — PEPPOL-EN16931-R120, R121
# ------------------------------------------------------------
# Règle de contexte (ligne 318) : cac:InvoiceLine | cac:CreditNoteLine — toute
# ligne du fichier. Variables de la règle (lignes 319 à 354) :
#   lineExtensionAmount  if (cbc:LineExtensionAmount) then xs:decimal(cbc:LineExtensionAmount) else 0
#   quantity             if (/ubl-invoice:Invoice) then
#                          (if (cbc:InvoicedQuantity) then xs:decimal(cbc:InvoicedQuantity) else 1)
#                        else (if (cbc:CreditedQuantity) then xs:decimal(cbc:CreditedQuantity) else 1)
#   priceAmount          if (cac:Price/cbc:PriceAmount) then xs:decimal(cac:Price/cbc:PriceAmount) else 0
#   baseQuantity         if (cac:Price/cbc:BaseQuantity and xs:decimal(cac:Price/cbc:BaseQuantity) != 0)
#                        then xs:decimal(cac:Price/cbc:BaseQuantity) else 1
#   allowancesTotal      if (cac:AllowanceCharge[normalize-space(cbc:ChargeIndicator) = 'false']) then
#                          round(sum(cac:AllowanceCharge[normalize-space(cbc:ChargeIndicator) = 'false']
#                                    /cbc:Amount/xs:decimal(.)) * 10 * 10) div 100
#                        else 0
#   chargesTotal         même expression avec 'true'
# Lecture :
#   - « /ubl-invoice:Invoice » teste la racine du fichier : ce module ne reçoit
#     que des avoirs, la quantité est donc TOUJOURS cbc:CreditedQuantity (BT-129),
#     y compris pour une cac:InvoiceLine placée dans une extension (qui n'en
#     porte normalement pas : sa quantité vaut alors 1, sa quantité facturée
#     n'est pas lue) ;
#   - valeurs par défaut : montant net absent → 0, quantité absente → 1, prix
#     absent → 0, quantité de base absente OU NULLE → 1 ;
#   - remises et charges : celles de la ligne (enfants directs), retenues par
#     comparaison de CHAÎNES sur la valeur entière de l'indicateur — « false »
#     pour une remise, « true » pour une charge. « 0 » et « 1 », que les règles
#     EN 16931 reconnaissent, ne le sont pas ici : une remise ou une charge
#     ainsi écrite n'entre dans aucune des deux sommes ;
#   - chaque somme est arrondie au centime (fn:round : demis vers +infini, donc
#     -0.245 donne -0.24) ; ni le montant net, ni la quantité, ni le prix ne sont
#     arrondis ;
#   - aucun signe n'est inversé : une quantité créditée négative, un prix ou un
#     montant net négatifs entrent tels quels dans le calcul.
#
# PEPPOL-EN16931-R120 (ligne 355) :
#   u:slack($lineExtensionAmount,
#           ($quantity * ($priceAmount div $baseQuantity)) + $chargesTotal - $allowancesTotal, 0.02)
# Le montant net est comparé, à 0.02 près (bornes incluses), à « quantité ×
# (prix ÷ quantité de base) + charges − remises ». Division : en XPath 2.0, le
# nombre de décimales d'un quotient xs:decimal qui n'a pas d'écriture décimale
# finie est « défini par l'implémentation » ; la règle calcule le quotient exact
# et ses encadrements à dix-huit chiffres (primitive _r120_satisfied de la
# facture Peppol) : si les réponses diffèrent, la règle est NON ÉVALUABLE
# (motif PRECISION_DE_DIVISION), jamais satisfaite ni violée.
# NON ÉVALUABLE aussi (impossible après le schéma) : plusieurs éléments là où
# une variable en attend un, ou une valeur que xs:decimal refuse.

def _line_operands(line: CreditNoteLineContext) -> _LineOperands:
    """Valeurs des six variables de la règle de contexte des lignes, pour une
    ligne d'un avoir (la quantité est la quantité créditée)."""
    net = _decimal_operand(_raw_texts(line.line_extension_amounts), Decimal(0))
    quantity = _decimal_operand(_raw_texts(line.credited_quantities), Decimal(1))
    price = _decimal_operand(_raw_texts(line.price_amounts), Decimal(0))
    declared_base = _decimal_operand(_raw_texts(line.base_quantities), None)
    base_is_zero = declared_base is not None and declared_base == 0
    kinds: List[str] = []
    for item in line.allowance_charges:
        if len(item.charge_indicators) > 1:
            # normalize-space(cbc:ChargeIndicator) reçoit plusieurs éléments.
            raise _NotEvaluable(MOTIF_MULTIPLE_VALUES)
        kinds.append(_normalize_space(item.charge_indicators[0]) if item.charge_indicators else "")

    def total(kind: str) -> Tuple[Decimal, Tuple[UblAllowanceChargeValues, ...]]:
        selected = tuple(item for item, value in zip(line.allowance_charges, kinds) if value == kind)
        values: List[Decimal] = []
        for item in selected:
            for amount in item.amounts:
                value = _xs_decimal(amount.raw_text)
                if value is None:
                    raise _NotEvaluable(MOTIF_UNREADABLE_VALUE)
                values.append(value)
        return (_rounded_sum(values) if selected else Decimal(0)), selected

    allowances, allowance_items = total("false")
    charges, charge_items = total("true")
    return _LineOperands(
        net=net, quantity=quantity, price=price,
        base=declared_base if declared_base is not None and not base_is_zero else Decimal(1),
        base_is_zero=base_is_zero, allowances=allowances, charges=charges,
        allowance_items=allowance_items, charge_items=charge_items,
        ignored=sum(1 for value in kinds if value not in ("true", "false")),
    )


def _scope_r120(credit_note: CreditNote) -> Scope:
    lines = _line_contexts(credit_note)
    if not lines:
        return _NOT_APPLICABLE
    try:
        for line in lines:
            _r120_satisfied(_line_operands(line))
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def _r120_values(line: CreditNoteLineContext, operands: _LineOperands, label: str) -> dict:
    """Valeurs du gabarit : ce que l'avoir déclare, et le résultat calculé."""
    net = line.line_extension_amounts[0] if line.line_extension_amounts else None
    quantity = line.credited_quantities[0] if line.credited_quantities else None
    price = line.price_amounts[0] if line.price_amounts else None
    base = line.base_quantities[0] if line.base_quantities else None
    summed = [amount for item in operands.allowance_items + operands.charge_items for amount in item.amounts]
    currency = _shared_currency([amount for amount in (net, price) if amount is not None] + summed)
    if price is None:
        price_text = "non indiqué, compté pour 0"
    elif base is None:
        price_text = _money(price)
    elif operands.base_is_zero:
        price_text = f"{_money(price)}, la quantité de base, nulle, étant comptée pour 1"
    else:
        price_text = f"{_money(price)} pour une quantité de base de {_shown_value(base.raw_text)}"
    adjustments = ""
    if operands.charge_items:
        noun = "la charge" if len(operands.charge_items) == 1 else "les charges"
        adjustments += f", plus {noun} ({_with_currency(_computed(Fraction(operands.charges)), currency)})"
    if operands.allowance_items:
        noun = "la remise" if len(operands.allowance_items) == 1 else "les remises"
        adjustments += f", moins {noun} ({_with_currency(_computed(Fraction(operands.allowances)), currency)})"
    expected = _expected_net(operands, Fraction(operands.price) / Fraction(operands.base))
    return {
        "ligne": label,
        "observed": _money(net) if net is not None else "non indiqué, compté pour 0",
        "quantite": _shown_value(quantity.raw_text) if quantity is not None else "non indiquée, comptée pour 1",
        "prix": price_text,
        "ajustements": adjustments,
        "expected": _with_currency(_computed(expected), currency),
    }


def check_peppol_cn_r120(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R120 (ligne 355), contexte ligne 318 (toute ligne du
    fichier) : le montant net de la ligne est égal à « quantité créditée × (prix
    ÷ quantité de base) + charges − remises », à 0.02 près (texte de
    l'assertion, variables et portée : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r120(credit_note)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for line in _line_contexts(credit_note):
        operands = _line_operands(line)
        if _r120_satisfied(operands):
            continue
        net = line.line_extension_amounts[0] if line.line_extension_amounts else None
        base_path = _path(line.location, "/cn:CreditNote//" + line.element)
        expected = _expected_net(operands, Fraction(operands.price) / Fraction(operands.base))
        errors.append(_violation(
            "PEPPOL-EN16931-R120", bt="BT-131", field_name="Montant net de ligne",
            xpath=_path(net.location if net is not None else None, base_path + "/cbc:LineExtensionAmount"),
            line=_line(net.location) if net is not None else _line(line.location),
            variant="indicateur" if operands.ignored else None,
            values=_r120_values(line, operands, _line_label(labels, line.location, line.element)),
            received=_shown_value(net.raw_text) if net is not None else None,
            expected=_computed(expected),
        ))
    return errors


# PEPPOL-EN16931-R121 (ligne 356), contexte ligne 318 (toute ligne du fichier) :
#   not(cac:Price/cbc:BaseQuantity) or xs:decimal(cac:Price/cbc:BaseQuantity) > 0
# Sans quantité de base, l'assertion est satisfaite. Avec : sa valeur est
# strictement supérieure à zéro. Zéro et les valeurs négatives, que le schéma
# admet, violent la règle (aucune valeur absolue n'est prise).
# NON ÉVALUABLE (impossible après le schéma) : plusieurs cbc:BaseQuantity, ou
# une valeur que xs:decimal refuse. La règle ne lit aucune des autres variables
# de R120 : elle reste évaluable lorsque R120 ne l'est pas.

def _scope_r121(credit_note: CreditNote) -> Scope:
    lines = _line_contexts(credit_note)
    if not lines:
        return _NOT_APPLICABLE
    try:
        for line in lines:
            _decimal_operand(_raw_texts(line.base_quantities), None)
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def check_peppol_cn_r121(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R121 (ligne 356), contexte ligne 318 : la quantité de base
    du prix, lorsqu'elle est indiquée, est supérieure à zéro (texte de
    l'assertion : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r121(credit_note)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for line in _line_contexts(credit_note):
        value = _decimal_operand(_raw_texts(line.base_quantities), None)
        if value is None or value > 0:
            continue
        quantity = line.base_quantities[0]
        errors.append(_violation(
            "PEPPOL-EN16931-R121", bt="BT-149", field_name="Quantité de base du prix unitaire",
            xpath=_path(quantity.location, _path(line.location, "/cn:CreditNote//" + line.element)
                        + "/cac:Price/cbc:BaseQuantity"),
            line=_line(quantity.location) if quantity.location is not None else _line(line.location),
            values={"ligne": _line_label(labels, line.location, line.element),
                    "observed": _shown_value(quantity.raw_text),
                    "constat": "nulle" if value == 0 else "négative"},
            received=_shown_value(quantity.raw_text),
        ))
    return errors


# ------------------------------------------------------------
# Quantité de base du prix — PEPPOL-EN16931-R130
# ------------------------------------------------------------
# Règle de contexte (ligne 366) : cac:Price/cbc:BaseQuantity[@unitCode] — toute
# quantité de base de prix qui porte un attribut unitCode, où qu'elle soit (un
# attribut vide existe). Variables (lignes 367 à 372) :
#   hasQuantity  ../../cbc:InvoicedQuantity or ../../cbc:CreditedQuantity
#   quantity     if (/ubl-invoice:Invoice) then ../../cbc:InvoicedQuantity else ../../cbc:CreditedQuantity
# Assertion (ligne 373) :
#   not($hasQuantity) or @unitCode = $quantity/@unitCode
# « ../.. » est l'élément qui porte le cac:Price (la ligne d'avoir, une
# sous-ligne d'avoir…). S'il ne porte aucune quantité, l'assertion est
# satisfaite. Sinon, l'unité de la quantité de base est comparée, caractère pour
# caractère, à celle de la quantité CRÉDITÉE (la racine du fichier est un avoir) :
# comparaison générale avec une séquence éventuellement vide — fausse lorsque la
# quantité créditée ne porte pas d'attribut unitCode, et fausse lorsque
# l'élément ne porte qu'une quantité facturée (cas d'une cac:InvoiceLine placée
# dans une extension). Une quantité de base sans attribut unitCode n'est pas
# dans le contexte. Aucune conversion : la règle est toujours évaluable.

def _scope_r130(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _price_base_quantities(credit_note) else _NOT_APPLICABLE


def _holder_place(occurrence: CreditNotePriceBaseQuantity, labels: Dict[str, str]) -> str:
    """Élément qui porte le prix, en tête de phrase."""
    location = occurrence.holder_location
    if location is not None and location.path in labels:
        return "Sur la " + labels[location.path]
    if occurrence.holder_element in ("cac:InvoiceLine", "cac:CreditNoteLine"):
        return "Sur la " + _line_label(labels, location, occurrence.holder_element)
    if occurrence.holder_element == "cac:SubCreditNoteLine":
        identifier = _normalize_space(occurrence.holder_ids[0]) if occurrence.holder_ids else ""
        return "Dans une sous-ligne d'avoir" + (f" (identifiant « {identifier} »)" if identifier else "")
    return "Dans un élément placé à l'intérieur de l'avoir"


def check_peppol_cn_r130(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R130 (ligne 373), contexte ligne 366 : l'unité de la
    quantité de base du prix est celle de la quantité créditée (texte de
    l'assertion et variables : commentaire ci-dessus). Formulations propres à
    l'avoir (variantes « avoir » et « ecriture_avoir ») : celles de la facture
    parlent de la quantité facturée."""
    credit_note = _require_credit_note(model)
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for occurrence in _price_base_quantities(credit_note):
        quantities = occurrence.credited_quantities
        if not quantities and not occurrence.invoiced_quantity_count:
            continue                                  # not($hasQuantity)
        units = [quantity.unit_code for quantity in quantities if quantity.unit_code is not None]
        if occurrence.unit_code in units:
            continue
        base_unit = _normalize_space(occurrence.unit_code)
        values = {"lieu": _holder_place(occurrence, labels)}
        same_code = [unit for unit in units if base_unit and _normalize_space(unit) == base_unit]
        if same_code:
            # Mêmes codes aux espaces près : la comparaison officielle porte sur le texte exact.
            variant = "ecriture_avoir"
            values["unit"] = base_unit
        else:
            variant = "avoir"
            if not quantities:
                compared = "qu'aucune quantité créditée n'y est indiquée"
            elif not units:
                compared = "que la quantité créditée n'indique aucune unité de mesure"
            else:
                compared = "que la quantité créditée " + _unit_phrase(units[0])
            values.update(base_unit=_unit_phrase(occurrence.unit_code), compared=compared)
        errors.append(_violation(
            "PEPPOL-EN16931-R130", bt="BT-150", field_name="Unité de mesure de la quantité de base du prix unitaire",
            xpath=_path(occurrence.location, "/cn:CreditNote//cac:Price/cbc:BaseQuantity") + "/@unitCode",
            line=_line(occurrence.location), variant=variant, values=values,
            received=occurrence.unit_code, expected=units[0] if units else None,
        ))
    return errors


# ============================================================
# LOT 3 — compléments syntaxiques et listes de codes
# ============================================================
# Dix règles, dans l'ordre d'exécution (celui de la facture Peppol, R16-b lots 3
# et 4, pour les règles qu'elle porte ; R080, propre à l'avoir, à la suite des
# compléments) :
#   compléments syntaxiques (comptés à part des couvertures métier) :
#     PEPPOL-EN16931-F001 (dates écrites AAAA-MM-JJ),
#     PEPPOL-EN16931-R008 (aucun élément vide),
#     PEPPOL-EN16931-R002 (une seule note de niveau document),
#     PEPPOL-EN16931-R100, R101 (référence de document d'une ligne),
#     PEPPOL-EN16931-R080 (une seule référence de projet de niveau document) ;
#   listes de codes (listes CEN, voir plus bas) :
#     PEPPOL-EN16931-CL002, CL003 (code de motif d'une remise, d'une charge),
#     PEPPOL-EN16931-CL006 (code de la date d'exigibilité de la TVA),
#     PEPPOL-EN16931-CL001 (type de fichier d'une pièce jointe).
# Neuf de ces assertions sont celles de la facture Peppol (mêmes contextes, qui
# désignent l'avoir comme la facture) ; R080 n'existe que pour l'avoir (contexte
# « ubl-creditnote:CreditNote »).
#
# Ordre des règles dans chaque pattern du fichier source (un nœud n'est traité
# que par la PREMIÈRE règle dont le contexte lui correspond) :
#   - PEPPOL-EN16931-R008 est la seule règle de son pattern (lignes 239 à 243) ;
#   - PEPPOL-EN16931-R080 est la seule règle de son pattern (lignes 257 à 261) :
#     son contexte désigne aussi l'élément CreditNote, comme la règle de la
#     ligne 264, mais dans un autre pattern — aucune des deux ne prive l'autre de
#     ce nœud ;
#   - R002 (ligne 267) est une assertion de la règle de la ligne 264, première
#     règle de son pattern ; R100 et R101 (lignes 357 et 358) sont des assertions
#     de la règle des lignes (ligne 318), qu'aucune règle placée avant elle ne
#     prive d'une ligne (voir la section du lot 2) ;
#   - F001 (ligne 851, contexte ligne 850) et les quatre listes appartiennent au
#     pattern des listes de codes (lignes 804 à 882). Règles de ce pattern, dans
#     l'ordre :
#       l.813  cbc:EmbeddedDocumentBinaryObject[@mimeCode]                                  (CL001)
#       l.818  cac:AllowanceCharge[cbc:ChargeIndicator = 'false']/cbc:AllowanceChargeReasonCode   (CL002)
#       l.823  cac:AllowanceCharge[cbc:ChargeIndicator = 'true']/cbc:AllowanceChargeReasonCode    (CL003)
#       l.828  cac:InvoicePeriod/cbc:DescriptionCode                                        (CL006)
#       l.833  éléments de montant                                       (CL007, réservée A3)
#       l.838  cbc:InvoiceTypeCode                                       (règles de la facture)
#       l.845  cbc:CreditNoteTypeCode                                    (P0101, réservée A3)
#       l.850  éléments de date                                                             (F001)
#       l.853  cbc:EndpointID[@schemeID]                                 (CL008, réservée A3)
#       l.858 à l.879  cac:TaxCategory[…]                                (non retenues)
#     Seuls les contextes des lignes 818 et 823 peuvent désigner le même nœud : le
#     code de motif d'un cac:AllowanceCharge qui porterait à la fois un
#     indicateur « false » et un indicateur « true » (deux cbc:ChargeIndicator,
#     refusé par le schéma) est capté par la règle 818 et n'atteint pas la règle
#     823. Aucune règle placée avant la ligne 850 ne désigne un élément de date ;
#     aucun autre contexte du lot ne perd de nœud. Les règles des lignes 311 et
#     314 (dates de la période d'une ligne, R110 et R111, non retenues) sont dans
#     un autre pattern : une date de période de ligne est aussi visée par F001.
#
# Ce que le schéma de l'avoir ne garantit pas (vérifié par des documents conformes
# au schéma — fixtures du lot) : valeur ajoutée de chaque complément.
#   F001  xs:date admet un fuseau horaire (« 2026-03-15Z », « +01:00 »), une
#         année négative ou de plus de quatre chiffres et des espaces de bord : la
#         valeur n'a alors pas dix caractères. Une date impossible, une heure ou
#         un autre format sont refusés par le schéma, avant la règle ;
#   R008  un élément de texte, d'identifiant ou de code, et un agrégat dont tous
#         les enfants sont facultatifs, peuvent être vides (un montant, une
#         quantité ou une date vides sont refusés par le schéma) ;
#   R002  cbc:Note est répétable à la racine de l'avoir ;
#   R100  cac:DocumentReference est répétable dans une ligne d'avoir ;
#   R101  cbc:DocumentTypeCode est facultatif et sa valeur est libre ;
#   R080  cac:AdditionalDocumentReference est répétable à la racine, et son code
#         de type est libre.
# Aucune des dix règles n'est interceptée par le schéma.

def _in_nested_document(credit_note: CreditNote, location) -> bool:
    """L'élément est-il placé dans un élément CreditNote ou Invoice autre que la
    racine du fichier (document placé dans une extension) ?"""
    if location is None:
        return False
    return any(
        not context.is_root and context.location is not None
        and location.path.startswith(context.location.path + "/")
        for context in _document_contexts(credit_note))


_NESTED_DOCUMENT = _NESTED_ITEM_DOCUMENT                # « d'un document placé à l'intérieur de l'avoir »
_IN_NESTED_DOCUMENT = "dans un document placé à l'intérieur de l'avoir"


# ------------------------------------------------------------
# Dates — PEPPOL-EN16931-F001
# ------------------------------------------------------------
# Règle de contexte (ligne 850), où que soit l'élément :
#   cbc:IssueDate | cbc:DueDate | cbc:TaxPointDate | cbc:StartDate | cbc:EndDate
#   | cbc:ActualDeliveryDate
# Assertion (ligne 851) :
#   string-length(text()) = 10 and (string(.) castable as xs:date)
# « text() » désigne les nœuds texte enfants de l'élément, un par un :
#   - un seul nœud texte : sa longueur, en caractères, est comparée à 10 — les
#     espaces de bord comptent ;
#   - aucun nœud texte (élément vide, refusé par le schéma) : string-length(())
#     vaut 0, l'assertion est fausse ;
#   - plusieurs nœuds texte (un commentaire placé dans l'élément en sépare
#     deux) : string-length reçoit une séquence de plus d'un élément — erreur de
#     type, la règle est NON ÉVALUABLE. Ce cas passe le schéma, qui lit la
#     valeur entière.
# « string(.) castable as xs:date » lit la valeur entière : une date du
# calendrier, espaces de bord ignorés par la conversion (primitive
# _castable_as_xs_date de la facture Peppol). Pour une valeur admise par le
# schéma, ce second membre est toujours vrai ; l'assertion se ramène alors à « un
# seul nœud texte de dix caractères », c'est-à-dire AAAA-MM-JJ sans fuseau
# horaire, sans signe et sans espace.
# Dans un avoir conforme au schéma, ces éléments figurent à la racine (date
# d'émission, date d'exigibilité de la TVA), dans la période de facturation de
# l'avoir et de ses lignes, dans une livraison, dans la référence à une facture
# antérieure et dans les références de document ; cbc:DueDate ne peut figurer
# que dans un élément Invoice placé dans une extension.

def _date_occurrences(credit_note: CreditNote) -> List[UblDateOccurrence]:
    return _determined(credit_note.date_occurrences, "DATE_OCCURRENCES_UNDETERMINED")


def _scope_f001(credit_note: CreditNote) -> Scope:
    occurrences = _date_occurrences(credit_note)
    if not occurrences:
        return _NOT_APPLICABLE
    if any(len(occurrence.text_nodes) > 1 for occurrence in occurrences):
        return _FRAGMENTED_TEXT
    return _EVALUATED


# (élément, parent) -> (nom de la date, terme métier) pour une date portée par un
# élément de document, une période de facturation, une livraison ou la référence
# à une facture antérieure (BG-3 : la facture que l'avoir corrige). La période
# d'une ligne a ses propres termes (BT-134, BT-135).
_DATE_NAMES: Dict[Tuple[str, str], Tuple[str, str]] = {
    ("cbc:IssueDate", "document"): ("date d'émission", "BT-2"),
    ("cbc:DueDate", "document"): ("date d'échéance", "BT-9"),
    ("cbc:TaxPointDate", "document"): ("date d'exigibilité de la TVA", "BT-7"),
    ("cbc:StartDate", "cac:InvoicePeriod"): ("date de début de la période de facturation", "BT-73"),
    ("cbc:EndDate", "cac:InvoicePeriod"): ("date de fin de la période de facturation", "BT-74"),
    ("cbc:ActualDeliveryDate", "cac:Delivery"): ("date de livraison", "BT-72"),
    ("cbc:IssueDate", "cac:InvoiceDocumentReference"): ("date d'émission du document antérieur référencé", "BT-26"),
}
_LINE_PERIOD_TERMS = {"cbc:StartDate": "BT-134", "cbc:EndDate": "BT-135"}


def _date_designation(credit_note: CreditNote, occurrence: UblDateOccurrence,
                      labels: Dict[str, str]) -> Tuple[str, str, str]:
    """(désignation en tête de phrase, nom du champ, terme métier) d'une date."""
    element, parent, grandparent = occurrence.element, occurrence.parent, occurrence.grandparent
    nested = f" {_NESTED_DOCUMENT}" if _in_nested_document(credit_note, occurrence.location) else ""
    if parent in _DOCUMENT_ELEMENT_NAMES and (element, "document") in _DATE_NAMES:
        noun, term = _DATE_NAMES[(element, "document")]
        return f"La {noun}{nested}", _capitalized(noun), term
    if parent == "cac:InvoicePeriod" and grandparent in ("cac:InvoiceLine", "cac:CreditNoteLine") \
            and element in _LINE_PERIOD_TERMS:
        noun, _term = _DATE_NAMES[(element, parent)]
        line_path = occurrence.location.path.rsplit("/", 2)[0] if occurrence.location is not None else None
        line = labels.get(line_path) or _line_label(labels, None, grandparent)
        return f"La {noun} de la {line}", _capitalized(noun) + " de la ligne", _LINE_PERIOD_TERMS[element]
    if (element, parent) in _DATE_NAMES and grandparent in _DOCUMENT_ELEMENT_NAMES + ("cac:BillingReference",):
        noun, term = _DATE_NAMES[(element, parent)]
        return f"La {noun}{nested}", _capitalized(noun), term
    place = f" placée dans « {_local(parent)} »" if parent else ""
    return f"La date « {_local(element)} »{place}", "Date", ""


def check_peppol_cn_f001(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-F001 (ligne 851), contexte ligne 850 (chaque élément de
    date visé, où qu'il soit) : la date est écrite en dix caractères,
    AAAA-MM-JJ (texte de l'assertion et portée : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_f001(credit_note)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for occurrence in _date_occurrences(credit_note):
        text = occurrence.text_nodes[0] if occurrence.text_nodes else ""
        if len(text) == 10 and _castable_as_xs_date(occurrence.raw_text):
            continue
        designation, field_name, term = _date_designation(credit_note, occurrence, labels)
        # Une date correcte entourée d'espaces (espace insécable comprise) : la
        # phrase le dit, plutôt que de citer une valeur qui paraît correcte.
        core = text.strip()
        shown = _normalize_space(text)
        if core != text and len(core) == 10 and _castable_as_xs_date(core):
            variant, values = "espaces", {"date": designation, "observed": core}
        else:
            variant = None
            values = {"date": designation,
                      "lecture": f"valeur lue : « {shown} »" if shown else "aucune valeur lue"}
        errors.append(_violation(
            "PEPPOL-EN16931-F001", bt=term, field_name=field_name,
            xpath=_path(occurrence.location, "/cn:CreditNote//" + occurrence.element),
            line=_line(occurrence.location), variant=variant, values=values,
            received=(core if variant else shown) or None, expected="AAAA-MM-JJ",
        ))
    return errors


# ------------------------------------------------------------
# Éléments vides — PEPPOL-EN16931-R008
# ------------------------------------------------------------
# Règle de contexte (ligne 240), seule règle de son pattern :
#   //*[not(*) and not(normalize-space())]
# Assertion (ligne 241) :
#   false()
# Tout élément du fichier, quel que soit son espace de noms, qui n'a aucun
# enfant élément et dont la valeur textuelle, espaces XML normalisés, est vide :
# élément vide, élément ne contenant que des espaces, des tabulations ou des
# retours à la ligne, élément ne contenant qu'un commentaire. Le test ne lit
# pas les attributs : un élément vide qui porte un attribut est visé. Une
# espace insécable n'est pas un espace XML : un élément qui n'en contient
# qu'une n'est pas visé.
# L'assertion échoue pour chaque élément du contexte : une violation par
# élément vide. Sans aucun élément vide, la règle est NON APPLICABLE (comme
# R041 et R042, dont l'assertion est aussi « false() »).
# Recouvrements : un élément vide qu'une règle EN 16931 de l'avoir exige non
# vide (devise, identifiant…) donne deux messages — celui de la règle EN 16931
# dit que la donnée n'est pas renseignée, celui-ci dit que l'élément est présent
# mais vide ; un code de motif vide est aussi hors de la liste de sa règle de
# liste de codes. Ce sont des assertions officielles distinctes, toutes fausses.

def _empty_elements(credit_note: CreditNote) -> List[UblEmptyElement]:
    return _determined(credit_note.empty_elements, "EMPTY_ELEMENTS_UNDETERMINED")


def _scope_r008(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _empty_elements(credit_note) else _NOT_APPLICABLE


# Libellés métier des éléments que le projet sait nommer :
# (élément, parent, grand-parent ou None) -> (désignation, accord, terme métier,
# nom du champ). « {doc} » : « de l'avoir » ou sa variante pour un document
# placé dans l'avoir ; « {ligne} » : « de la ligne d'avoir n° 2 » lorsque
# l'élément est dans une ligne. Accord : m, f, mp (masculin pluriel), fp.
# Mêmes libellés que pour la facture Peppol (R16-b, lots 3 et 5), dits de
# l'avoir ; les éléments de niveau document sont ceux d'un élément CreditNote
# (un élément Invoice placé dans une extension est désigné par le nom de ses
# balises).
_CN, _CN_LINE = "cn:CreditNote", "cac:CreditNoteLine"
_EMPTY_LABELS: Dict[Tuple[str, str, Optional[str]], Tuple[str, str, str, str]] = {
    ("cbc:ID", _CN, None): ("le numéro {doc}", "m", "BT-1", "Numéro de l'avoir"),
    ("cbc:CreditNoteTypeCode", _CN, None): ("le code de type {doc}", "m", "BT-3", "Code de type de l'avoir"),
    ("cbc:DocumentCurrencyCode", _CN, None): ("la devise {doc}", "f", "BT-5", "Devise de l'avoir"),
    ("cbc:TaxCurrencyCode", _CN, None): (
        "la devise de comptabilisation de la TVA", "f", "BT-6", "Devise de comptabilisation de la TVA"),
    ("cbc:BuyerReference", _CN, None): ("la référence de l'acheteur", "f", "BT-10", "Référence de l'acheteur"),
    ("cbc:AccountingCost", _CN, None): (
        "la référence comptable de l'acheteur", "f", "BT-19", "Référence comptable de l'acheteur"),
    ("cbc:Note", _CN, None): ("une note {doc}", "f", "BT-22", "Note de l'avoir"),
    ("cbc:ID", "cac:OrderReference", None): (
        "la référence du bon de commande", "f", "BT-13", "Référence du bon de commande"),
    ("cac:AccountingSupplierParty", _CN, None): (
        "le bloc d'informations sur le vendeur", "m", "BG-4", "Informations sur le vendeur"),
    ("cac:Party", "cac:AccountingSupplierParty", None): (
        "le bloc d'informations sur le vendeur", "m", "BG-4", "Informations sur le vendeur"),
    ("cac:AccountingCustomerParty", _CN, None): (
        "le bloc d'informations sur l'acheteur", "m", "BG-7", "Informations sur l'acheteur"),
    ("cac:Party", "cac:AccountingCustomerParty", None): (
        "le bloc d'informations sur l'acheteur", "m", "BG-7", "Informations sur l'acheteur"),
    ("cbc:EndpointID", "cac:Party", "cac:AccountingSupplierParty"): (
        "l'adresse électronique du vendeur", "f", "BT-34", "Adresse électronique du vendeur"),
    ("cbc:EndpointID", "cac:Party", "cac:AccountingCustomerParty"): (
        "l'adresse électronique de l'acheteur", "f", "BT-49", "Adresse électronique de l'acheteur"),
    ("cac:Delivery", _CN, None): ("le bloc d'informations de livraison", "m", "BG-13", "Informations de livraison"),
    ("cac:InvoicePeriod", _CN, None): ("la période de facturation", "f", "BG-14", "Période de facturation"),
    ("cac:PaymentTerms", _CN, None): ("le bloc des conditions de paiement", "m", "BT-20", "Conditions de paiement"),
    ("cbc:Note", "cac:PaymentTerms", None): ("les conditions de paiement", "fp", "BT-20", "Conditions de paiement"),
    ("cbc:PaymentID", "cac:PaymentMeans", None): ("la référence de paiement", "f", "BT-83", "Référence de paiement"),
    ("cbc:ID", _CN_LINE, None): ("l'identifiant{ligne}", "m", "BT-126", "Identifiant de ligne"),
    ("cbc:Note", _CN_LINE, None): ("la note{ligne}", "f", "BT-127", "Note de la ligne"),
    ("cbc:Name", "cac:Item", None): ("le nom de l'article{ligne}", "m", "BT-153", "Nom de l'article"),
    ("cbc:Description", "cac:Item", None): (
        "la description de l'article{ligne}", "f", "BT-154", "Description de l'article"),
    # Codes visés par les règles de listes de codes du lot (même choix que la
    # facture Peppol, R16-b lot 5) : le code de motif est celui « d'une remise ou
    # d'une charge », les deux termes métier sont publiés.
    ("cbc:AllowanceChargeReasonCode", "cac:AllowanceCharge", _CN): (
        "le code de motif d'une remise ou d'une charge appliquée à l'ensemble {doc}", "m", "BT-98/BT-105",
        "Code de motif d'une remise ou d'une charge"),
    ("cbc:AllowanceChargeReasonCode", "cac:AllowanceCharge", _CN_LINE): (
        "le code de motif d'une remise ou d'une charge{ligne}", "m", "BT-140/BT-145",
        "Code de motif d'une remise ou d'une charge"),
    ("cbc:PaymentMeansCode", "cac:PaymentMeans", None): (
        "le code de moyen de paiement", "m", "BT-81", "Code de moyen de paiement"),
    ("cbc:ID", "cac:TaxCategory", "cac:TaxSubtotal"): (
        "le code de catégorie de TVA d'une ventilation de TVA", "m", "BT-118",
        "Code de catégorie de TVA de la ventilation"),
    ("cbc:ID", "cac:ClassifiedTaxCategory", "cac:Item"): (
        "le code de catégorie de TVA de l'article{ligne}", "m", "BT-151", "Code de catégorie de TVA de l'article"),
    ("cbc:TaxExemptionReasonCode", "cac:TaxCategory", "cac:TaxSubtotal"): (
        "le code de motif d'exonération d'une ventilation de TVA", "m", "BT-121",
        "Code de motif d'exonération de TVA"),
}


def _empty_designation(credit_note: CreditNote, element: UblEmptyElement,
                       labels: Dict[str, str]) -> Tuple[str, str, str, str]:
    """(désignation en tête de phrase, accord, terme métier, nom du champ) d'un
    élément vide : son libellé métier lorsque le projet en a un, sinon le nom de
    sa balise, entre guillemets, et l'élément qui la contient."""
    nested = _in_nested_document(credit_note, element.location)
    line = _enclosing_line_label(labels, element.location)
    entry = (_EMPTY_LABELS.get((element.element, element.parent or "", element.grandparent))
             or _EMPTY_LABELS.get((element.element, element.parent or "", None)))
    if entry is not None:
        noun, agreement, term, field_name = entry
        designation = noun.format(doc=_NESTED_DOCUMENT if nested else _ROOT_WORDING.de_document,
                                  ligne=f" de la {line}" if line else "")
        # Document placé dans l'avoir : dit par le libellé lui-même (« {doc} »), ou par la désignation de la ligne
        # (« ligne d'avoir placée à l'intérieur d'un autre élément ») ; sinon, ajouté ici.
        if nested and "{doc}" not in noun and not (line and "{ligne}" in noun):
            designation += f" ({_IN_NESTED_DOCUMENT})"
        return _capitalized(designation), agreement, term, field_name
    designation = f"L'élément « {element.local_name or _local(element.element)} »"
    if element.parent in _DOCUMENT_ELEMENT_NAMES:
        designation += f" {_NESTED_DOCUMENT}" if nested else f" {_ROOT_WORDING.de_document}"
    elif element.parent:
        parent = element.parent_local_name or _local(element.parent)
        designation += f", placé dans « {parent} »" + (f" ({line})" if line else "") + ","
    return designation, "m", "", "Élément vide"


def check_peppol_cn_r008(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R008 (ligne 241), contexte ligne 240 (tout élément sans
    enfant élément et sans contenu) :
        false()
    Une violation par élément vide, attributs ignorés (portée et lecture :
    commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for element in _empty_elements(credit_note):
        designation, agreement, term, field_name = _empty_designation(credit_note, element, labels)
        if element.raw_text:
            constat = ("ne contiennent " if agreement.endswith("p") else "ne contient ") + _ONLY_SPACES
        else:
            constat = _EMPTY_STATE[agreement]
        errors.append(_violation(
            "PEPPOL-EN16931-R008", bt=term, field_name=field_name,
            xpath=_path(element.location, "/cn:CreditNote//" + element.element), line=_line(element.location),
            values={"element": designation, "constat": constat},
        ))
    return errors


# ------------------------------------------------------------
# Notes du document — PEPPOL-EN16931-R002
# ------------------------------------------------------------
# Assertion (ligne 267), contexte ligne 264 (chaque élément CreditNote ou
# Invoice du fichier) :
#   count(cbc:Note) <= 1 or ($supplierCountryIsDE and $customerCountryIsDE)
# avec les variables globales (lignes 50 et 51) :
#   supplierCountryIsDE  (upper-case(normalize-space(/*/cac:AccountingSupplierParty
#                         /cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode)) = 'DE')
#   customerCountryIsDE  (upper-case(normalize-space(/*/cac:AccountingCustomerParty
#                         /cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode)) = 'DE')
# Au plus une cbc:Note enfant direct de l'élément de document (un élément vide
# compte), sauf lorsque le pays de l'adresse postale du vendeur ET celui de
# l'acheteur — lus à la RACINE du fichier, espaces XML normalisés, casse
# indifférente — valent « DE ». Les règles nationales allemandes ne sont pas
# livrées ; cette exception fait partie de l'assertion et est reproduite.
# Sans code de pays, la variable vaut faux ('' n'est pas « DE »).
# NON ÉVALUABLE (impossible après le schéma, qui n'admet qu'un code de pays par
# adresse) : un élément de document porte plusieurs notes et l'une des deux
# variables reçoit plusieurs codes de pays — normalize-space échoue sur une
# erreur de type. Sans note en surnombre, les variables ne sont pas consultées.

def _country_codes(credit_note: CreditNote) -> Tuple[List[str], List[str]]:
    return (_determined(credit_note.supplier_country_codes, "SUPPLIER_COUNTRY_CODES_UNDETERMINED"),
            _determined(credit_note.customer_country_codes, "CUSTOMER_COUNTRY_CODES_UNDETERMINED"))


def _scope_r002(credit_note: CreditNote) -> Scope:
    contexts = _document_contexts(credit_note)
    supplier, customer = _country_codes(credit_note)
    if not contexts:
        return _NOT_APPLICABLE
    several_notes = any(len(context.note_locations) > 1 for context in contexts)
    if several_notes and (len(supplier) > 1 or len(customer) > 1):
        return _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_cn_r002(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R002 (ligne 267), contexte ligne 264 : au plus une note
    par élément de document, sauf si le vendeur et l'acheteur sont tous deux
    établis en Allemagne (texte de l'assertion et variables : commentaire
    ci-dessus)."""
    credit_note = _require_credit_note(model)
    if _scope_r002(credit_note)[0] != SCOPE_EVALUATED:
        return []
    supplier, customer = _country_codes(credit_note)
    if _is_germany(supplier) and _is_germany(customer):
        return []
    countries = f"pays du vendeur : {_shown_country(supplier)}, pays de l'acheteur : {_shown_country(customer)}"
    errors: List[RuleError] = []
    for context in _document_contexts(credit_note):
        count = len(context.note_locations)
        if count <= 1:
            continue
        second = context.note_locations[1]
        errors.append(_violation(
            "PEPPOL-EN16931-R002", bt="BT-22", field_name="Note de l'avoir",
            xpath=_path(second, _context_path(context) + "/cbc:Note"), line=_line(second),
            values={"count": count, "pays": countries}, received=str(count), expected="1",
            wording=_context_wording(context),
        ))
    return errors


# ------------------------------------------------------------
# Références de document d'une ligne — PEPPOL-EN16931-R100, R101
# ------------------------------------------------------------
# Assertions de la règle de contexte des lignes (ligne 318 : toute
# cac:InvoiceLine ou cac:CreditNoteLine du fichier) :
#   R100 (ligne 357)  (count(cac:DocumentReference) <= 1)
#   R101 (ligne 358)  (not(cac:DocumentReference) or (cac:DocumentReference/cbc:DocumentTypeCode='130'))
# R100 : au plus un cac:DocumentReference enfant direct de la ligne.
# R101 : sans cac:DocumentReference, l'assertion est satisfaite ; sinon,
# comparaison générale de chaînes — il suffit que la valeur textuelle d'UN
# cbc:DocumentTypeCode d'UNE des références de la ligne soit exactement « 130 »,
# sans normalisation : « 130 » précédé d'une espace ne convient pas, et une
# référence sans code de type ne convient pas davantage. Avec deux références
# dont une seule porte « 130 », R101 est satisfaite et R100 violée.
# Aucune conversion : les deux règles sont toujours évaluables. Le code 130
# désigne l'objet de la ligne (BT-128) ; le texte de l'avoir ne dit pas
# « objet facturé » (variantes « avoir »).

def _line_document_references(line: CreditNoteLineContext) -> List[UblLineDocumentReference]:
    return _determined(line.document_references, "LINE_DOCUMENT_REFERENCES_UNDETERMINED")


def _scope_lot3_lines(credit_note: CreditNote) -> Scope:
    lines = _line_contexts(credit_note)
    for line in lines:
        _line_document_references(line)
    return _EVALUATED if lines else _NOT_APPLICABLE


def _line_base_path(line: CreditNoteLineContext) -> str:
    return _path(line.location, "/cn:CreditNote//" + line.element)


def check_peppol_cn_r100(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R100 (ligne 357), contexte ligne 318 :
        (count(cac:DocumentReference) <= 1)
    Au plus une référence de document par ligne. Formulation propre à l'avoir
    (variante « avoir ») : la recommandation de la facture parle de l'objet
    facturé."""
    credit_note = _require_credit_note(model)
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for line in _line_contexts(credit_note):
        references = _line_document_references(line)
        count = len(references)
        if count <= 1:
            continue
        second = references[1].location
        errors.append(_violation(
            "PEPPOL-EN16931-R100", bt="BT-128", field_name="Référence de document de la ligne",
            xpath=_path(second, _line_base_path(line) + "/cac:DocumentReference"),
            line=_line(second) if second is not None else _line(line.location), variant="avoir",
            values={"ligne": _line_label(labels, line.location, line.element), "count": count},
            received=str(count), expected="1",
        ))
    return errors


def check_peppol_cn_r101(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R101 (ligne 358), contexte ligne 318 :
        (not(cac:DocumentReference) or (cac:DocumentReference/cbc:DocumentTypeCode='130'))
    Une référence de document portée par une ligne désigne l'objet de la
    ligne : code de type « 130 », au caractère près (lecture : commentaire
    ci-dessus). Formulation propre à l'avoir (variante « avoir ») ; la variante
    « ecriture » de la facture est reprise telle quelle."""
    credit_note = _require_credit_note(model)
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for line in _line_contexts(credit_note):
        references = _line_document_references(line)
        codes = [code for reference in references for code in reference.type_codes]
        if not references or "130" in codes:
            continue
        label = _line_label(labels, line.location, line.element)
        shown = list(dict.fromkeys(f"« {_normalize_space(code)} »" for code in codes if _normalize_space(code)))
        if "« 130 »" in shown:
            # Même code aux espaces près : la comparaison officielle porte sur le texte exact.
            variant, values = "ecriture", {"ligne": label}
        else:
            variant = "avoir"
            plural = len(references) > 1
            subject = f"Les {len(references)} références de document" if plural else "La référence de document"
            if shown:
                constat = ("indiquent " if plural else "indique ") + (
                    "le code de type " if len(shown) == 1 else "les codes de type ") + _enumeration(shown)
            elif codes:
                constat = ("indiquent" if plural else "indique") + " un code de type sans valeur"
            else:
                constat = ("n'indiquent" if plural else "n'indique") + " aucun code de type"
            values = {"reference": subject, "ligne": label, "constat": constat}
        # Valeur reçue : le code dont l'écriture est en cause, tel qu'écrit ; sinon le premier code de type.
        if variant == "ecriture":
            received = next(code for code in codes if _normalize_space(code) == "130")
        else:
            received = (_normalize_space(codes[0]) or None) if codes else None
        first = references[0].location
        errors.append(_violation(
            "PEPPOL-EN16931-R101", bt="BT-128", field_name="Type de la référence de document de la ligne",
            xpath=_path(first, _line_base_path(line) + "/cac:DocumentReference") + "/cbc:DocumentTypeCode",
            line=_line(first) if first is not None else _line(line.location),
            variant=variant, values=values,
            received=received, expected="130",
        ))
    return errors


# ------------------------------------------------------------
# Référence de projet — PEPPOL-EN16931-R080 (propre à l'avoir)
# ------------------------------------------------------------
# Règle de contexte (ligne 258), seule règle de son pattern :
#   ubl-creditnote:CreditNote
# Assertion (ligne 259) :
#   (count(cac:AdditionalDocumentReference[cbc:DocumentTypeCode='50']) <= 1)
# Chaque élément CreditNote du fichier (la racine, et tout élément CreditNote
# placé plus bas, dans une extension ; un élément Invoice n'est pas visé) : au
# plus un cac:AdditionalDocumentReference enfant direct dont un
# cbc:DocumentTypeCode vaut « 50 » — la référence de projet (BT-11), que l'avoir
# UBL porte sous cette forme. Le prédicat est une comparaison générale de
# chaînes, sans normalisation : « 50 » entouré d'espaces n'est pas compté. Aucune
# conversion : la règle est toujours évaluable dès qu'il existe un élément
# CreditNote (la racine en est un). Une violation par élément CreditNote.

def _additional_reference_contexts(credit_note: CreditNote) -> List[CreditNoteAdditionalReferences]:
    return _determined(credit_note.additional_reference_contexts, "ADDITIONAL_REFERENCE_CONTEXTS_UNDETERMINED")


def _scope_r080(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _additional_reference_contexts(credit_note) else _NOT_APPLICABLE


def check_peppol_cn_r080(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R080 (ligne 259), contexte ligne 258 (chaque élément
    CreditNote du fichier) : au plus une référence de projet, c'est-à-dire une
    référence de document additionnelle de code de type « 50 » (texte de
    l'assertion et lecture : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for context in _additional_reference_contexts(credit_note):
        projects = [reference for reference in context.references if "50" in reference.type_codes]
        if len(projects) <= 1:
            continue
        second = projects[1].location
        errors.append(_violation(
            "PEPPOL-EN16931-R080", bt="BT-11", field_name="Référence de projet",
            xpath=_path(second, _path(context.location, "/cn:CreditNote") + "/cac:AdditionalDocumentReference"),
            line=_line(second) if second is not None else _line(context.location),
            values={"count": len(projects)}, received=str(len(projects)), expected="1",
            wording=_ROOT_WORDING if context.is_root else _NESTED_WORDING,
        ))
    return errors


# ============================================================
# Listes de codes — PEPPOL-EN16931-CL002, CL003, CL006, CL001
# ============================================================
# Licence et provenance des listes : celles de la facture Peppol (R16-b, lot 4).
# La licence de redistribution des artefacts Peppol n'est établie par aucune
# pièce du projet : AUCUNE liste de codes n'est recopiée depuis
# PEPPOL-EN16931-UBL.sch, ni ici, ni dans la facture Peppol. Les quatre règles
# lisent leur liste dans une variable de ce fichier ($UNCL5189, ligne 809 ;
# $UNCL7161, ligne 810 ; $UNCL2005, ligne 808 ; $MIMECODE, ligne 807) dont le
# contenu est, code pour code, le même ensemble que la liste d'une assertion des
# artefacts de validation CEN EN 16931, version 1.3.16 (licence EUPL 1.2, jointe
# au dépôt) — BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24. Ces listes CEN sont déjà
# recopiées, avec leur ligne et leur empreinte, dans
# rules/profiles/peppol_bis_invoice.py : ce sont ces objets-là, importés tels
# quels, qui sont lus ici, sous les mêmes identifiants (CODE_LISTS) — jamais une
# seconde copie. L'édition des listes UNTDID correspondantes n'est pas établie
# par ces artefacts (réserve R-CL du référentiel) : les règles vérifient
# l'appartenance à la liste de l'assertion 1.3.16, rien de plus.
#
# Règles de listes de codes de la liste fermée du profil retenues SANS livraison
# (WITHHELD_CODE_LIST_RULES, réserve A3) : leur liste n'existe que dans
# l'artefact Peppol — aucune assertion CEN ne porte le même ensemble de codes.
# Elles ne sont ni écrites, ni liées, ni exécutées, ni comptées ; leurs codes ne
# figurent nulle part dans ce module. Une décision de la responsable est
# attendue.
#
# Lecture, à la lettre (CL002, CL003, CL006) :
#   some $code in $LISTE satisfies normalize-space(text()) = $code
# « text() » désigne les nœuds texte enfants du code, un par un :
#   - un seul nœud texte : ses espaces XML sont normalisés, puis il est comparé
#     à chaque code de la liste, caractère pour caractère (casse stricte ; une
#     espace insécable n'est pas un espace XML et n'est pas retirée) ;
#   - aucun nœud texte (élément vide) : normalize-space(()) vaut '', qui n'est
#     pas un code de la liste — l'assertion est fausse ;
#   - plusieurs nœuds texte (un commentaire placé dans le code en sépare deux) :
#     normalize-space reçoit une séquence de plus d'un élément — erreur de type,
#     la règle est NON ÉVALUABLE, jamais violée ni satisfaite.
# Primitives de la facture Peppol (importées telles quelles) : premier nœud
# texte, portée « normalize-space(text()) », choix de la formulation « écriture ».
#
# Profondeur. Les quatre contextes sont des chemins relatifs : l'élément est
# visé où qu'il soit ; lorsqu'un chemin a deux niveaux, le parent est imposé (le
# code de motif est un enfant direct d'un cac:AllowanceCharge, le code de
# description un enfant direct d'un cac:InvoicePeriod), jamais le grand-parent.
# Dans un avoir conforme au schéma UBL 2.1, un cac:AllowanceCharge peut figurer à
# la racine, dans une ligne d'avoir, dans un prix… ; un cac:InvoicePeriod à la
# racine et dans une ligne ; un cbc:EmbeddedDocumentBinaryObject dans le
# cac:Attachment de toute référence de document — et chacun, comme tout élément
# UBL, à l'intérieur d'une extension.
#
# Ce que le schéma garantit, et ce qu'il laisse passer : les codes de motif et de
# description sont de texte libre (vide compris) ; l'attribut mimeCode est
# obligatoire et de texte libre ; un cac:AllowanceCharge porte exactement un
# cbc:ChargeIndicator (xs:boolean : « true », « false », « 1 », « 0 », espaces
# de bord admis) et au plus un code de motif ; un cac:InvoicePeriod peut porter
# plusieurs cbc:DescriptionCode — chacun est un contexte ; un commentaire placé
# dans un code passe le schéma. Aucune des quatre règles n'est interceptée par le
# schéma.
#
# Recouvrements : un code vide est aussi signalé par PEPPOL-EN16931-R008
# (élément présent mais vide) ; aucune règle EN 16931 de l'avoir ne contrôle ces
# quatre listes (BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24 ne figurent pas parmi
# ses règles) : aucun double message.

# Listes de codes réellement exécutées par ce module (identifiant -> valeurs),
# dans l'ordre des règles qui les lisent : les objets de la facture Peppol.
CODE_LISTS = {
    CODE_LIST_BR_CL_19_ID: CODE_LIST_BR_CL_19,
    CODE_LIST_BR_CL_20_ID: CODE_LIST_BR_CL_20,
    CODE_LIST_BR_CL_06_ID: CODE_LIST_BR_CL_06,
    CODE_LIST_BR_CL_24_ID: CODE_LIST_BR_CL_24,
}

# Règles officielles de listes de codes de la liste fermée du profil retenues
# sans livraison (liste fermée), et leur motif. Elles restent NOT_IMPLEMENTED.
WITHHELD_CODE_LIST_RULES: tuple[str, ...] = (
    "PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0101",
)
WITHHELD_CODE_LIST_MOTIF = "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE"


# ------------------------------------------------------------
# Codes de motif des remises et des charges — PEPPOL-EN16931-CL002, CL003
# ------------------------------------------------------------
# Règles de contexte (lignes 818 et 823), où que soit la remise ou la charge :
#   cac:AllowanceCharge[cbc:ChargeIndicator = 'false']/cbc:AllowanceChargeReasonCode
#   cac:AllowanceCharge[cbc:ChargeIndicator = 'true']/cbc:AllowanceChargeReasonCode
# Assertions (lignes 819 à 821, 824 à 826) :
#   some $code in $UNCL5189 satisfies normalize-space(text()) = $code
#   some $code in $UNCL7161 satisfies normalize-space(text()) = $code
# Le prédicat compare la valeur textuelle ENTIÈRE de cbc:ChargeIndicator à une
# CHAÎNE, sans normalisation (comparaison générale : il suffit d'un
# cbc:ChargeIndicator de cette valeur) :
#   - « false » et « true » seulement ; un indicateur écrit « 0 » ou « 1 », ou
#     entouré d'espaces (toutes écritures admises par le schéma), ne désigne ni
#     une remise ni une charge pour ces deux règles : son code de motif n'est
#     visé par aucune des deux (PEPPOL-EN16931-R043 signale l'indicateur, pour
#     une remise ou une charge de l'avoir ou d'une ligne d'avoir) ;
#   - un commentaire placé dans l'indicateur ne change pas sa valeur entière :
#     « fal<!-- -->se » désigne une remise.

def _reason_codes(credit_note: CreditNote) -> List[UblReasonCodeOccurrence]:
    return _determined(credit_note.allowance_charge_reason_codes, "ALLOWANCE_CHARGE_REASON_CODES_UNDETERMINED")


def _allowance_reason_codes(credit_note: CreditNote) -> List[UblReasonCodeOccurrence]:
    """Contexte de la règle de la ligne 818 : [cbc:ChargeIndicator = 'false']."""
    return [occurrence for occurrence in _reason_codes(credit_note) if "false" in occurrence.charge_indicators]


def _charge_reason_codes(credit_note: CreditNote) -> List[UblReasonCodeOccurrence]:
    """Contexte de la règle de la ligne 823 : [cbc:ChargeIndicator = 'true'],
    moins les codes déjà captés par la règle de la ligne 818."""
    return [occurrence for occurrence in _reason_codes(credit_note)
            if "true" in occurrence.charge_indicators and "false" not in occurrence.charge_indicators]


def _scope_cl002(credit_note: CreditNote) -> Scope:
    return _scope_listed_codes(_allowance_reason_codes(credit_note))


def _scope_cl003(credit_note: CreditNote) -> Scope:
    return _scope_listed_codes(_charge_reason_codes(credit_note))


def _reason_code_holder(credit_note: CreditNote, occurrence: UblReasonCodeOccurrence, noun: str,
                        labels: Dict[str, str], designated: Dict[str, str]) -> Tuple[str, str]:
    """(désignation de la remise ou de la charge qui porte le code, terme métier
    du code : celui du niveau document, celui de la ligne, '' ailleurs).

    Une remise ou une charge de niveau document, ou d'une ligne de niveau
    document, est désignée comme dans les règles du lot 2 (même fonction) ;
    celle d'un prix, d'une ligne placée ailleurs ou d'un autre élément est
    désignée par sa situation."""
    item = occurrence.allowance_charge_location
    holder = occurrence.holder_location
    level = ("document" if occurrence.holder_element in _DOCUMENT_ELEMENT_NAMES
             else "ligne" if occurrence.holder_element in ("cac:InvoiceLine", "cac:CreditNoteLine") else "")
    if item is not None and item.path in designated:
        return designated[item.path], level
    amount = occurrence.amounts[0] if occurrence.amounts else None
    money = f" de {_money(amount)}" if amount is not None and _normalize_space(amount.raw_text) else ""
    if level == "document":
        # Même forme que la désignation du lot 2 (sans rang : l'élément ne figure
        # pas parmi les remises et charges de niveau document relevées).
        wording = (_NESTED_ITEM_DOCUMENT if _in_nested_document(credit_note, occurrence.location)
                   else _ROOT_WORDING.de_document)
        return f"{noun} appliquée à l'ensemble {wording}" + (f" ({_money(amount)})" if money else ""), level
    if occurrence.holder_element == "cac:Price":
        parent = occurrence.holder_parent_location
        line = labels.get(parent.path) if parent is not None else None
        return f"{noun}{money} appliquée au prix unitaire " + (f"de la {line}" if line else "d'un article"), ""
    if holder is not None and holder.path in labels:
        return f"{noun}{money} appliquée à la {labels[holder.path]}", level
    if occurrence.holder_element:
        return f"{noun}{money} placée dans « {_local(occurrence.holder_element)} »", ""
    return f"{noun}{money}", ""


def _check_reason_codes(rule_id: str, credit_note: CreditNote, occurrences: List[UblReasonCodeOccurrence],
                        code_list: frozenset, noun: str, terms: Dict[str, str]) -> List[RuleError]:
    if _scope_listed_codes(occurrences)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(credit_note)
    items = credit_note.allowance_charge_contexts or []
    designated = {
        item.location.path: designation.label
        for item, designation in zip(items, _item_designations(credit_note, items)) if item.location is not None}
    errors: List[RuleError] = []
    for occurrence in occurrences:
        value = _first_text_node(occurrence.text_nodes)
        if value in code_list:
            continue
        element, level = _reason_code_holder(credit_note, occurrence, noun, labels, designated)
        variant, values, received = _code_variant(value, code_list)
        values.update({"element": element, "cette": "cette " + noun})
        errors.append(_violation(
            rule_id, bt=terms.get(level, ""), field_name=f"Code de motif de la {noun}",
            xpath=_path(occurrence.location, "/cn:CreditNote//cac:AllowanceCharge/cbc:AllowanceChargeReasonCode"),
            line=_line(occurrence.location), variant=variant, values=values, received=received,
        ))
    return errors


def check_peppol_cn_cl002(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL002 (lignes 819 à 821), contexte ligne 818 (code de
    motif de chaque remise, où qu'elle soit) :
        some $code in $UNCL5189 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des motifs de remise — liste CEN de
    l'assertion BR-CL-19, égale à $UNCL5189 (lecture : commentaire ci-dessus)."""
    credit_note = _require_credit_note(model)
    return _check_reason_codes(
        "PEPPOL-EN16931-CL002", credit_note, _allowance_reason_codes(credit_note), CODE_LIST_BR_CL_19, "remise",
        {"document": "BT-98", "ligne": "BT-140"})


def check_peppol_cn_cl003(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL003 (lignes 824 à 826), contexte ligne 823 (code de
    motif de chaque charge, où qu'elle soit, que la règle 818 n'a pas capté) :
        some $code in $UNCL7161 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des motifs de charge — liste CEN de
    l'assertion BR-CL-20, égale à $UNCL7161."""
    credit_note = _require_credit_note(model)
    return _check_reason_codes(
        "PEPPOL-EN16931-CL003", credit_note, _charge_reason_codes(credit_note), CODE_LIST_BR_CL_20, "charge",
        {"document": "BT-105", "ligne": "BT-145"})


# ------------------------------------------------------------
# Code de la date d'exigibilité de la TVA — PEPPOL-EN16931-CL006
# ------------------------------------------------------------
# Règle de contexte (ligne 828), où que soit la période :
#   cac:InvoicePeriod/cbc:DescriptionCode
# Assertion (lignes 829 à 831) :
#   some $code in $UNCL2005 satisfies normalize-space(text()) = $code
# Chaque cbc:DescriptionCode enfant direct d'un cac:InvoicePeriod est un
# contexte : celui de la période de facturation de l'avoir (BT-8, code de la
# date d'exigibilité de la TVA), celui de la période d'une ligne d'avoir, et tout
# autre. Le schéma en admet plusieurs par période. Formulation propre à l'avoir
# (variante « avoir ») : la recommandation de la facture décrit le code 3 comme
# la date d'émission « de la facture ».

def _period_description_codes(credit_note: CreditNote) -> List[UblPeriodDescriptionCode]:
    return _determined(credit_note.period_description_codes, "PERIOD_DESCRIPTION_CODES_UNDETERMINED")


def _scope_cl006(credit_note: CreditNote) -> Scope:
    return _scope_listed_codes(_period_description_codes(credit_note))


def _period_place(credit_note: CreditNote, occurrence: UblPeriodDescriptionCode,
                  labels: Dict[str, str]) -> Tuple[str, str]:
    """(situation de la période qui porte le code, terme métier du code)."""
    holder = occurrence.holder_location
    if occurrence.holder_element in _DOCUMENT_ELEMENT_NAMES:
        if _in_nested_document(credit_note, occurrence.location):
            return f"dans la période de facturation {_NESTED_DOCUMENT}", ""
        return "dans la période de facturation", "BT-8"
    if holder is not None and holder.path in labels:
        return f"dans la période de facturation de la {labels[holder.path]}", ""
    if occurrence.holder_element:
        return f"dans une période de facturation placée dans « {_local(occurrence.holder_element)} »", ""
    return "dans une période de facturation", ""


def check_peppol_cn_cl006(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL006 (lignes 829 à 831), contexte ligne 828 (chaque code
    de description d'une période de facturation, où qu'elle soit) :
        some $code in $UNCL2005 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des codes de date d'exigibilité de la TVA —
    liste CEN de l'assertion BR-CL-06, égale à $UNCL2005."""
    credit_note = _require_credit_note(model)
    occurrences = _period_description_codes(credit_note)
    if _scope_listed_codes(occurrences)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(credit_note)
    errors: List[RuleError] = []
    for occurrence in occurrences:
        value = _first_text_node(occurrence.text_nodes)
        if value in CODE_LIST_BR_CL_06:
            continue
        place, term = _period_place(credit_note, occurrence, labels)
        variant, values, received = _code_variant(value, CODE_LIST_BR_CL_06)
        values["lieu"] = place
        # Titre de la carte : le terme métier n'existe que pour la période de
        # facturation de niveau document (BT-8).
        field_name = ("Code de la date d'exigibilité de la TVA" if term
                      else "Code de description de la période de facturation")
        errors.append(_violation(
            "PEPPOL-EN16931-CL006", bt=term, field_name=field_name,
            xpath=_path(occurrence.location, "/cn:CreditNote//cac:InvoicePeriod/cbc:DescriptionCode"),
            line=_line(occurrence.location), variant=variant or "avoir", values=values, received=received,
        ))
    return errors


# ------------------------------------------------------------
# Type de fichier d'une pièce jointe — PEPPOL-EN16931-CL001
# ------------------------------------------------------------
# Règle de contexte (ligne 813), première règle du pattern, où que soit
# l'élément :
#   cbc:EmbeddedDocumentBinaryObject[@mimeCode]
# Assertion (lignes 814 à 816) :
#   some $code in $MIMECODE satisfies @mimeCode = $code
# L'attribut est comparé TEL QUEL à chaque valeur de la liste : aucune
# normalisation, pas même celle des espaces XML ; casse stricte. Le schéma rend
# l'attribut obligatoire : tout cbc:EmbeddedDocumentBinaryObject conforme au
# schéma est dans le contexte. Toujours évaluable.
# La pièce jointe est d'ordinaire celle d'un document justificatif
# (cac:AdditionalDocumentReference/cac:Attachment, BT-125) ; le schéma admet un
# cac:Attachment dans toute référence de document.

def _embedded_documents(credit_note: CreditNote) -> List[UblEmbeddedDocumentOccurrence]:
    return _determined(credit_note.embedded_documents, "EMBEDDED_DOCUMENTS_UNDETERMINED")


def _scope_cl001(credit_note: CreditNote) -> Scope:
    return _EVALUATED if _embedded_documents(credit_note) else _NOT_APPLICABLE


def _attachment_designation(credit_note: CreditNote, occurrence: UblEmbeddedDocumentOccurrence) -> Tuple[str, str]:
    """(désignation de la pièce jointe, terme métier)."""
    if (occurrence.holder_element == "cac:AdditionalDocumentReference"
            and occurrence.holder_parent_element in _DOCUMENT_ELEMENT_NAMES):
        identifiers = [_normalize_space(value) for value in occurrence.holder_ids if _normalize_space(value)]
        piece = (f"pièce jointe du document justificatif « {identifiers[0]} »" if identifiers
                 else "pièce jointe d'un document justificatif")
        if _in_nested_document(credit_note, occurrence.location):
            return f"{piece} ({_IN_NESTED_DOCUMENT})", ""
        return piece, "BT-125"
    if occurrence.holder_element:
        return f"pièce jointe placée dans « {_local(occurrence.holder_element)} »", ""
    return "pièce jointe", ""


def check_peppol_cn_cl001(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL001 (lignes 814 à 816), contexte ligne 813 (chaque
    pièce jointe qui déclare un type de fichier, où qu'elle soit) :
        some $code in $MIMECODE satisfies @mimeCode = $code
    Le type de fichier déclaré appartient à la liste des types admis — liste
    CEN de l'assertion BR-CL-24, égale à $MIMECODE."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for occurrence in _embedded_documents(credit_note):
        value = occurrence.mime_code
        if value in CODE_LIST_BR_CL_24:
            continue
        piece, term = _attachment_designation(credit_note, occurrence)
        variant, values, received = _code_variant(value, CODE_LIST_BR_CL_24, _ATTRIBUTE_SPACING_GAP)
        values["piece"] = piece
        errors.append(_violation(
            "PEPPOL-EN16931-CL001", bt=term, field_name="Type de fichier de la pièce jointe",
            xpath=_path(occurrence.location, "/cn:CreditNote//cbc:EmbeddedDocumentBinaryObject") + "/@mimeCode",
            line=_line(occurrence.location), variant=variant, values=values, received=received,
        ))
    return errors


# ============================================================
# Composition, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Les coverage_id sont ceux de la liste fermée du profil
# (MATRICE_Q9_FINALE.csv, lignes PEPPOL_BIS_UBL_CREDITNOTE) ; plusieurs règles
# peuvent relever de la même couverture (aucun double comptage). Les règles
# EN 16931 de l'avoir que le profil réutilise ne figurent pas ici : elles
# s'exécutent dans EN16931_CORE_CREDITNOTE, une seule fois, sous leurs propres
# identifiants (« EN16931-CN.… »).

IMPLEMENTATIONS = (
    ("PEPPOL-CN.PEPPOL-EN16931-R007", "PEPPOL-EN16931-R007", "COV-PEP-13", check_peppol_cn_r007),
    ("PEPPOL-CN.PEPPOL-EN16931-R004", "PEPPOL-EN16931-R004", "COV-PEP-14", check_peppol_cn_r004),
    ("PEPPOL-CN.PEPPOL-EN16931-R003", "PEPPOL-EN16931-R003", "COV-PEP-15", check_peppol_cn_r003),
    ("PEPPOL-CN.PEPPOL-EN16931-R010", "PEPPOL-EN16931-R010", "COV-PEP-16", check_peppol_cn_r010),
    ("PEPPOL-CN.PEPPOL-EN16931-R020", "PEPPOL-EN16931-R020", "COV-PEP-16", check_peppol_cn_r020),
    ("PEPPOL-CN.PEPPOL-EN16931-R051", "PEPPOL-EN16931-R051", "COV-PEP-18", check_peppol_cn_r051),
    ("PEPPOL-CN.PEPPOL-EN16931-R053", "PEPPOL-EN16931-R053", "COV-PEP-17", check_peppol_cn_r053),
    ("PEPPOL-CN.PEPPOL-EN16931-R054", "PEPPOL-EN16931-R054", "COV-PEP-17", check_peppol_cn_r054),
    ("PEPPOL-CN.PEPPOL-EN16931-R055", "PEPPOL-EN16931-R055", "COV-PEP-17", check_peppol_cn_r055),
    ("PEPPOL-CN.PEPPOL-EN16931-R005", "PEPPOL-EN16931-R005", "COV-PEP-17", check_peppol_cn_r005),
    # Lot 2 — remises, charges et lignes
    ("PEPPOL-CN.PEPPOL-EN16931-R040", "PEPPOL-EN16931-R040", "COV-PEP-19", check_peppol_cn_r040),
    ("PEPPOL-CN.PEPPOL-EN16931-R041", "PEPPOL-EN16931-R041", "COV-PEP-19", check_peppol_cn_r041),
    ("PEPPOL-CN.PEPPOL-EN16931-R042", "PEPPOL-EN16931-R042", "COV-PEP-19", check_peppol_cn_r042),
    ("PEPPOL-CN.PEPPOL-EN16931-R043", "PEPPOL-EN16931-R043", "COV-PEP-19", check_peppol_cn_r043),
    ("PEPPOL-CN.PEPPOL-EN16931-R120", "PEPPOL-EN16931-R120", "COV-PEP-20", check_peppol_cn_r120),
    ("PEPPOL-CN.PEPPOL-EN16931-R121", "PEPPOL-EN16931-R121", "COV-PEP-20", check_peppol_cn_r121),
    ("PEPPOL-CN.PEPPOL-EN16931-R130", "PEPPOL-EN16931-R130", "COV-PEP-20", check_peppol_cn_r130),
    # Lot 3 — compléments syntaxiques (couvertures SYN-PEP-01 à 06 de la liste
    # fermée, comptées à part des couvertures métier), puis listes de codes
    # (aucune couverture, comme pour la facture Peppol).
    ("PEPPOL-CN.PEPPOL-EN16931-F001", "PEPPOL-EN16931-F001", "SYN-PEP-01", check_peppol_cn_f001),
    ("PEPPOL-CN.PEPPOL-EN16931-R008", "PEPPOL-EN16931-R008", "SYN-PEP-02", check_peppol_cn_r008),
    ("PEPPOL-CN.PEPPOL-EN16931-R002", "PEPPOL-EN16931-R002", "SYN-PEP-03", check_peppol_cn_r002),
    ("PEPPOL-CN.PEPPOL-EN16931-R100", "PEPPOL-EN16931-R100", "SYN-PEP-04", check_peppol_cn_r100),
    ("PEPPOL-CN.PEPPOL-EN16931-R101", "PEPPOL-EN16931-R101", "SYN-PEP-05", check_peppol_cn_r101),
    ("PEPPOL-CN.PEPPOL-EN16931-R080", "PEPPOL-EN16931-R080", "SYN-PEP-06", check_peppol_cn_r080),
    ("PEPPOL-CN.PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL002", None, check_peppol_cn_cl002),
    ("PEPPOL-CN.PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL003", None, check_peppol_cn_cl003),
    ("PEPPOL-CN.PEPPOL-EN16931-CL006", "PEPPOL-EN16931-CL006", None, check_peppol_cn_cl006),
    ("PEPPOL-CN.PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL001", None, check_peppol_cn_cl001),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Provenance par implémentation : le fichier de validation Peppol 3.0.21.
SOURCE_REF_BY_IMPLEMENTATION = {entry[0]: SOURCE_REF for entry in IMPLEMENTATIONS}

# Portée par implémentation : mêmes prédicats que ceux des règles elles-mêmes.
_SCOPES: dict[str, Callable[[CreditNote], Scope]] = {
    "PEPPOL-CN.PEPPOL-EN16931-R007": _scope_r007,
    "PEPPOL-CN.PEPPOL-EN16931-R004": _scope_r004,
    "PEPPOL-CN.PEPPOL-EN16931-R003": _scope_document_contexts,
    "PEPPOL-CN.PEPPOL-EN16931-R010": _scope_customer_parties,
    "PEPPOL-CN.PEPPOL-EN16931-R020": _scope_supplier_parties,
    "PEPPOL-CN.PEPPOL-EN16931-R051": _scope_r051,
    "PEPPOL-CN.PEPPOL-EN16931-R053": _scope_document_contexts,
    "PEPPOL-CN.PEPPOL-EN16931-R054": _scope_document_contexts,
    "PEPPOL-CN.PEPPOL-EN16931-R055": _scope_r055,
    "PEPPOL-CN.PEPPOL-EN16931-R005": _scope_r005,
    "PEPPOL-CN.PEPPOL-EN16931-R040": _scope_r040,
    "PEPPOL-CN.PEPPOL-EN16931-R041": _scope_r041,
    "PEPPOL-CN.PEPPOL-EN16931-R042": _scope_r042,
    "PEPPOL-CN.PEPPOL-EN16931-R043": _scope_r043,
    "PEPPOL-CN.PEPPOL-EN16931-R120": _scope_r120,
    "PEPPOL-CN.PEPPOL-EN16931-R121": _scope_r121,
    "PEPPOL-CN.PEPPOL-EN16931-R130": _scope_r130,
    # Lot 3
    "PEPPOL-CN.PEPPOL-EN16931-F001": _scope_f001,
    "PEPPOL-CN.PEPPOL-EN16931-R008": _scope_r008,
    "PEPPOL-CN.PEPPOL-EN16931-R002": _scope_r002,
    "PEPPOL-CN.PEPPOL-EN16931-R100": _scope_lot3_lines,
    "PEPPOL-CN.PEPPOL-EN16931-R101": _scope_lot3_lines,
    "PEPPOL-CN.PEPPOL-EN16931-R080": _scope_r080,
    "PEPPOL-CN.PEPPOL-EN16931-CL002": _scope_cl002,
    "PEPPOL-CN.PEPPOL-EN16931-CL003": _scope_cl003,
    "PEPPOL-CN.PEPPOL-EN16931-CL006": _scope_cl006,
    "PEPPOL-CN.PEPPOL-EN16931-CL001": _scope_cl001,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_credit_note(model))
