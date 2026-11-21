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

__all__ = [
    "RULESET_ID", "SOURCE_REF", "SOURCE_REF_BY_IMPLEMENTATION",
    "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "INTERCEPTED_UPSTREAM", "MOTIF_FRAGMENTED_TEXT", "SCOPE_EVALUATED",
    "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
    # Lot 2
    "MOTIF_DIVISION_PRECISION",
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
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_credit_note(model))
