# rules/profiles/peppol_bis_invoice.py
# R16-b — règles Peppol BIS Billing 3.0 de la facture UBL (ruleset
# PEPPOL_BIS_INVOICE).
#
# Source normative (documentaire, jamais exécutée au runtime) :
#   PEPPOL-EN16931-UBL.sch, Peppol BIS Billing 3.0, release 3.0.21 (mai 2026,
#   queryBinding xslt2), SHA-256
#   62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3.
# Chaque fonction réimplémente une assertion de ce fichier à partir du seul
# modèle models.ubl_invoice.UblInvoice (aucune lecture XML, aucun accès fichier
# ou réseau, aucune mutation du modèle). Aucun moteur Schematron, aucun XSLT.
#
# Ce ruleset est le second de la composition du profil PEPPOL_BIS_UBL_INVOICE,
# après EN16931_CORE_INVOICE (38 règles EN 16931, inchangées, exécutées une
# seule fois). Il ne s'exécute pour aucun autre profil.
#
# Lot 1 (dix règles, dans l'ordre d'exécution) :
#   PEPPOL-EN16931-R007 (identifiant de processus approuvé),
#   PEPPOL-EN16931-R004 (identifiant de spécification),
#   PEPPOL-EN16931-R003 (référence de l'acheteur ou du bon de commande),
#   PEPPOL-EN16931-R010, R020 (adresse électronique de l'acheteur, du vendeur),
#   PEPPOL-EN16931-R051 (devise des montants),
#   PEPPOL-EN16931-R053, R054, R055 (totaux de TVA),
#   PEPPOL-EN16931-R005 (devise de comptabilisation de la TVA).
# Lot 2 (sept règles, à la suite) :
#   PEPPOL-EN16931-R040 (montant d'une remise ou d'une charge = base × pourcentage ÷ 100),
#   PEPPOL-EN16931-R041 (pourcentage sans montant de base),
#   PEPPOL-EN16931-R042 (montant de base sans pourcentage),
#   PEPPOL-EN16931-R043 (indicateur de remise ou de charge : « true » ou « false »),
#   PEPPOL-EN16931-R120 (montant net de ligne),
#   PEPPOL-EN16931-R121 (quantité de base du prix supérieure à zéro),
#   PEPPOL-EN16931-R130 (unité de la quantité de base du prix).
# Les contextes, l'ordre des règles du pattern et les points de fidélité de ce
# lot sont décrits en tête de sa section, plus bas.
#
# Reconnaissance du profil et règles R001, R007, R004. Le profil n'est reconnu
# que si le document porte un cbc:CustomizationID conforme à R004 et un
# cbc:ProfileID approuvé (marqueurs de profiles/registry.py, bloc « R15-b »).
# La reconnaissance lit le texte de l'élément jusqu'au premier commentaire (ou
# à la première instruction de traitement) qu'il contient ; les assertions
# officielles lisent sa valeur textuelle entière (R007) ou chacun de ses nœuds
# texte (R004). Un document reconnu peut donc encore violer R007, ou rendre
# R004 non évaluable : ces deux règles sont livrées ici, en tête du lot.
# PEPPOL-EN16931-R001 (cbc:ProfileID existe) reste interceptée en amont (voir
# INTERCEPTED_UPSTREAM) : un document reconnu a toujours un cbc:ProfileID ;
# elle n'est ni livrée, ni comptée comme évaluée.
# Limite : R007, R004 et R001 sont contrôlées pour la racine du fichier, qui
# est le document reconnu. Un élément Invoice ou CreditNote placé dans une
# extension (autre contexte de la même règle officielle, voir plus bas) n'est
# pas contrôlé par R004 ni par R001.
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
#   l.286, l.289, l.292  …/cac:AllowanceCharge[…]                (lot 2 : R041, R042, R040 et R043)
#   l.301  cac:PaymentMeans[…]                                   (non livrée)
#   l.307  cbc:Amount | cbc:BaseAmount | … | cbc:PayableAmount   (R051)
# Aucun de ces contextes ne peut désigner le même nœud qu'un contexte placé
# avant lui (éléments de noms différents ; un cac:Party n'a qu'un parent) :
# aucune des dix règles n'est privée d'un nœud par une règle qui la précède.
# (Les trois contextes des remises et des charges, eux, se recouvrent : voir la
# section du lot 2.)
# Les patterns placés avant (l.239 : éléments vides ; l.257 : avoir) et après
# (règles nationales, listes de codes) sont d'autres patterns : ils n'ôtent
# aucun nœud à celui-ci.
#
# Les contextes sont des chemins relatifs : ils désignent chaque élément de ce
# nom, où qu'il soit dans le document. Dans une facture conforme au schéma UBL
# 2.1, cbc:TaxCurrencyCode, cac:AccountingSupplierParty et
# cac:AccountingCustomerParty ne figurent qu'à la racine ; ils peuvent aussi
# figurer, comme un élément Invoice ou CreditNote, à l'intérieur d'une extension
# (ext:ExtensionContent admet tout élément d'un autre espace de noms). Le
# modèle porte chaque occurrence, avec son emplacement réel.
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

import math
import re
from dataclasses import dataclass
from decimal import (
    ROUND_CEILING,
    ROUND_FLOOR,
    Context,
    Decimal,
    DivisionByZero,
    Inexact,
    InvalidOperation,
    Overflow,
    localcontext,
)
from fractions import Fraction
from typing import Callable, Dict, List, Optional, Tuple

from messages.message_templates import PEPPOL_INVOICE_REGISTRY, peppol_template_id
from models.ubl_invoice import (
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblDocumentContext,
    UblInvoice,
    UblLineContext,
    UblPartyOccurrence,
    UblPriceBaseQuantity,
    UblTaxCurrencyCodeOccurrence,
)
# Valeurs officielles déjà déclarées pour la reconnaissance du profil (préfixe
# de l'assertion R004, identifiants de processus de la variable $profile) :
# lues dans le registre, jamais recopiées ici.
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
# Lot 2 — utilitaires des règles EN 16931 de la facture, importés tels quels
# (aucune copie, aucune modification) pour désigner une ligne ou une remise
# comme elles le font et arrondir comme elles :
#   _invoice_lines : désignation de chaque cac:InvoiceLine (« ligne de facture
#     n° 2 », « ligne de facture placée à l'intérieur d'un autre élément ») ;
#   _ordinal : « 1re », « 2e »… ; _xs_boolean : valeur xs:boolean d'un texte ;
#   _round2 : round(x * 10 * 10) div 100 (fn:round, demis vers +infini).
from rules.common.en16931_creditnote import _invoice_lines as _en16931_invoice_lines
from rules.common.en16931_creditnote import _ordinal, _round2, _xs_boolean

__all__ = [
    "RULESET_ID", "SOURCE_REF", "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "INTERCEPTED_UPSTREAM", "MOTIF_FRAGMENTED_TEXT", "MOTIF_DIVISION_PRECISION", "SCOPE_EVALUATED",
    "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
]

RULESET_ID = "PEPPOL_BIS_INVOICE"
SOURCE_REF = "SRC_PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL_SCH"

# Règle officielle dont le défaut est arrêté avant ce ruleset, par la
# reconnaissance du profil (liste fermée). Elle n'est ni livrée, ni exécutée,
# ni comptée comme évaluée.
INTERCEPTED_UPSTREAM: tuple[str, ...] = ("PEPPOL-EN16931-R001",)

# Motif propre à ce module : le texte d'un élément est coupé en plusieurs nœuds
# texte (un commentaire est placé à l'intérieur), et l'assertion officielle,
# qui attend un seul nœud, échoue sur une erreur de type. Libellé publié :
# pipeline/report_generator.py.
MOTIF_FRAGMENTED_TEXT = "TEXTE_FRAGMENTE"

# Motif propre à ce module (lot 2, PEPPOL-EN16931-R120) : le résultat de
# l'assertion dépend du nombre de décimales que le processeur conserve pour une
# division dont le quotient n'a pas d'écriture décimale finie (précision
# « définie par l'implémentation » en XPath 2.0). Libellé publié :
# pipeline/report_generator.py.
MOTIF_DIVISION_PRECISION = "PRECISION_DE_DIVISION"

_EVALUATED: Scope = (SCOPE_EVALUATED, None)
_NOT_APPLICABLE: Scope = (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
_MULTIPLE_VALUES: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_MULTIPLE_VALUES)
_FRAGMENTED_TEXT: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_FRAGMENTED_TEXT)
_UNREADABLE_VALUE: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)

_XML_WHITESPACE_RUN = re.compile("[ \t\r\n]+")


# ============================================================
# Outils communs
# ============================================================

def _require_invoice(model: object) -> UblInvoice:
    """Modèle de la facture UBL lue par le parser des profils EN 16931 ; tout
    autre modèle est refusé (facture du service historique AIFE, avoir)."""
    if not isinstance(model, UblInvoice):
        raise TypeError("UBL_INVOICE_MODEL_REQUIRED")
    return model


def _determined(value, code: str):
    """Liste du modèle renseignée par le parser ; None = précondition indisponible."""
    if value is None:
        raise ValueError(code)
    return value


def _normalize_space(value: Optional[str]) -> str:
    """Équivalent de normalize-space(x) : espaces XML de bord retirés, suites
    d'espaces XML internes réduites à un espace ; '' pour une valeur absente."""
    if value is None:
        return ""
    return _XML_WHITESPACE_RUN.sub(" ", value).strip(" ")


def _capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


@dataclass(frozen=True)
class _Wording:
    """Désignation, dans les phrases, de l'élément de document concerné."""

    sujet: str          # en tête de phrase
    document: str       # dans la phrase
    de_document: str


# La racine est la facture. Un élément Invoice ou CreditNote placé plus bas
# (dans une extension) est un autre contexte des mêmes assertions : il est
# désigné par sa situation, jamais confondu avec la facture.
_ROOT_WORDING = _Wording("La facture", "la facture", "de la facture")
_NESTED_WORDING = _Wording("Un document placé à l'intérieur de la facture", "ce document", "de ce document")


def _violation(
    rule_id: str, *, bt: str, field_name: str, xpath: str, line: Optional[int],
    variant: Optional[str] = None, values: Optional[dict] = None,
    received: Optional[str] = None, expected: Optional[str] = None,
    wording: _Wording = _ROOT_WORDING,
) -> RuleError:
    """Construit la violation et rend son message (template du registre Peppol).
    Le texte ne contient ni identifiant de règle ni chemin XML : ils sont portés
    par `rule_id`, `bt`, `field_name`, `xml_tag` et `line`."""
    template_id = peppol_template_id(rule_id, variant)
    available = {"sujet": wording.sujet, "document": wording.document, "de_document": wording.de_document}
    if values:
        available.update(values)
    template = PEPPOL_INVOICE_REGISTRY.get_template(template_id)
    rendered = PEPPOL_INVOICE_REGISTRY.render(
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
# Chaque élément Invoice ou CreditNote du fichier : la racine, et tout élément
# de ce nom placé plus bas. Les chemins des assertions sont relatifs à cet
# élément : ils lisent ses enfants directs.

def _document_contexts(invoice: UblInvoice) -> List[UblDocumentContext]:
    return _determined(invoice.document_contexts, "DOCUMENT_CONTEXTS_UNDETERMINED")


def _context_wording(context: UblDocumentContext) -> _Wording:
    return _ROOT_WORDING if context.is_root else _NESTED_WORDING


def _context_path(context: UblDocumentContext) -> str:
    return _path(context.location, "/ubl:Invoice")


def _scope_document_contexts(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _document_contexts(invoice) else _NOT_APPLICABLE


# ------------------------------------------------------------
# Identifiants du document reconnu — PEPPOL-EN16931-R007 et R004
# ------------------------------------------------------------
# Ces deux règles lisent la racine du fichier : c'est le document que la
# reconnaissance du profil a identifié.

def _root_context(invoice: UblInvoice) -> Optional[UblDocumentContext]:
    return next((context for context in _document_contexts(invoice) if context.is_root), None)


# PEPPOL-EN16931-R007 (ligne 266), contexte ligne 264 :
#   $profile != 'Unknown'
# avec la variable globale $profile (lignes 18 à 29), qui vaut 'Unknown' sauf si
#   normalize-space(/*/cbc:ProfileID)
# est l'un des quatre identifiants de processus approuvés (ceux du registre :
# PEPPOL_BIS_PROCESS_IDS). « /*/cbc:ProfileID » désigne les cbc:ProfileID
# enfants de la racine du fichier ; normalize-space en lit la valeur textuelle
# ENTIÈRE — tous les nœuds texte réunis, un commentaire placé dans l'élément
# n'en fait pas partie. La reconnaissance du profil, elle, s'arrête au premier
# commentaire : un identifiant approuvé suivi d'un commentaire puis d'un autre
# texte est reconnu, mais sa valeur entière n'est pas un identifiant approuvé —
# la règle est violée.
# Le schéma n'admet qu'un cbc:ProfileID à la racine, et la reconnaissance
# refuse un document qui en porte plusieurs ; s'il y en avait plusieurs,
# normalize-space recevrait plusieurs éléments (erreur de type) : NON ÉVALUABLE.
# La variable est globale : le défaut est celui de la racine, signalé une fois.

def _scope_r007(invoice: UblInvoice) -> Scope:
    root = _root_context(invoice)
    if root is None:
        return _NOT_APPLICABLE
    if len(root.profile_ids) > 1:
        return _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_r007(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R007 (ligne 266) : la valeur textuelle entière de
    cbc:ProfileID, espaces XML normalisés, est un identifiant de processus
    approuvé (texte de l'assertion et de sa variable : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r007(invoice)[0] != SCOPE_EVALUATED:
        return []
    root = _root_context(invoice)
    value = _normalize_space(root.profile_ids[0]) if root.profile_ids else ""
    if value in PEPPOL_BIS_PROCESS_IDS:
        return []
    return [_violation(
        "PEPPOL-EN16931-R007", bt="BT-23", field_name="Identifiant du processus de facturation",
        xpath=_context_path(root) + "/cbc:ProfileID",
        line=invoice.xml_lines.get("profile_id") or _line(root.location),
        values={"observed": f" (« {value} »)" if value else "", "standard": PEPPOL_BIS_PROCESS_IDS[0]},
        received=value or None,
    )]


# PEPPOL-EN16931-R004 (ligne 269), contexte ligne 264 :
#   starts-with(normalize-space(cbc:CustomizationID/text()), '<préfixe>')
#   and not(contains(normalize-space(cbc:CustomizationID/text()), '::'))
# (<préfixe> : PEPPOL_BIS_CUSTOMIZATION_PREFIX, lu dans le registre.)
# « cbc:CustomizationID/text() » est la séquence des nœuds texte de l'élément.
# Avec un seul nœud texte, l'assertion s'évalue — et elle est alors toujours
# vraie pour un document reconnu : ce nœud est le texte que la reconnaissance du
# profil a lu et accepté avec la même condition. Avec plusieurs nœuds texte (un
# commentaire placé à l'intérieur de l'élément), normalize-space reçoit une
# séquence de plus d'un élément : erreur de type XPath, l'assertion ne peut pas
# être évaluée — la règle est NON ÉVALUABLE, jamais satisfaite ni violée.
# Cette règle n'émet donc jamais de violation ; elle empêche qu'un document dont
# l'identifiant de spécification n'est pas évaluable soit présenté sans aucune
# réserve. Elle n'a pas de gabarit de message. Si l'assertion était fausse sur
# un document reconnu (ce qui contredirait la reconnaissance), la règle lève une
# exception : défaillance technique, jamais un succès silencieux.

def _scope_r004(invoice: UblInvoice) -> Scope:
    root = _root_context(invoice)
    if root is None:
        return _NOT_APPLICABLE
    if len(root.customization_id_text_nodes) > 1:
        return _MULTIPLE_VALUES
    if any(len(nodes) > 1 for nodes in root.customization_id_text_nodes):
        return _FRAGMENTED_TEXT
    return _EVALUATED


def check_peppol_r004(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R004 (ligne 269) : l'identifiant de spécification commence
    par le préfixe officiel et ne contient pas « :: » (texte de l'assertion et
    portée : commentaire ci-dessus). Aucune violation n'est jamais émise."""
    invoice = _require_invoice(model)
    if _scope_r004(invoice)[0] != SCOPE_EVALUATED:
        return []
    root = _root_context(invoice)
    nodes = [node for element in root.customization_id_text_nodes for node in element]
    value = _normalize_space(nodes[0]) if nodes else ""
    if value.startswith(PEPPOL_BIS_CUSTOMIZATION_PREFIX) and "::" not in value:
        return []
    raise ValueError("SPECIFICATION_IDENTIFIER_NOT_RECOGNISED")


def check_peppol_r003(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R003 (ligne 268), contexte ligne 264 :
        cbc:BuyerReference or cac:OrderReference/cbc:ID
    Tests d'existence : la référence de l'acheteur (BT-10) ou l'identifiant de
    la référence de commande (BT-13) existe. Un élément présent et vide existe
    (le pattern des éléments vides est une autre règle, non livrée)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for context in _document_contexts(invoice):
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

def _customer_parties(invoice: UblInvoice) -> List[UblPartyOccurrence]:
    return _determined(invoice.customer_parties, "CUSTOMER_PARTIES_UNDETERMINED")


def _supplier_parties(invoice: UblInvoice) -> List[UblPartyOccurrence]:
    return _determined(invoice.supplier_parties, "SUPPLIER_PARTIES_UNDETERMINED")


def _scope_customer_parties(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _customer_parties(invoice) else _NOT_APPLICABLE


def _scope_supplier_parties(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _supplier_parties(invoice) else _NOT_APPLICABLE


def _check_endpoint(rule_id: str, bt: str, field_name: str, default_path: str,
                    parties: List[UblPartyOccurrence]) -> List[RuleError]:
    """Assertion « cbc:EndpointID » : l'élément existe dans le cac:Party (test
    d'existence ; un élément présent et vide existe)."""
    return [
        _violation(rule_id, bt=bt, field_name=field_name,
                   xpath=_path(party.location, default_path) + "/cbc:EndpointID", line=_line(party.location))
        for party in parties if not party.endpoint_ids
    ]


def check_peppol_r010(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R010 (ligne 279), contexte ligne 278
    (cac:AccountingCustomerParty/cac:Party, où qu'il soit) :
        cbc:EndpointID
    Adresse électronique de l'acheteur (BT-49). Le schéma n'impose pas
    cac:Party dans cac:AccountingCustomerParty : sans cac:Party, la règle est
    NON APPLICABLE."""
    invoice = _require_invoice(model)
    return _check_endpoint(
        "PEPPOL-EN16931-R010", "BT-49", "Adresse électronique de l'acheteur",
        "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party", _customer_parties(invoice))


def check_peppol_r020(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R020 (ligne 283), contexte ligne 282
    (cac:AccountingSupplierParty/cac:Party, où qu'il soit) :
        cbc:EndpointID
    Adresse électronique du vendeur (BT-34). Sans cac:Party, la règle est NON
    APPLICABLE."""
    invoice = _require_invoice(model)
    return _check_endpoint(
        "PEPPOL-EN16931-R020", "BT-34", "Adresse électronique du vendeur",
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party", _supplier_parties(invoice))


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
# montant total de TVA dans la devise de comptabilisation (BT-111).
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

_R051_ELEMENTS = frozenset({
    "cbc:Amount", "cbc:BaseAmount", "cbc:PriceAmount", "cbc:TaxableAmount", "cbc:LineExtensionAmount",
    "cbc:TaxExclusiveAmount", "cbc:TaxInclusiveAmount", "cbc:AllowanceTotalAmount", "cbc:ChargeTotalAmount",
    "cbc:PrepaidAmount", "cbc:PayableRoundingAmount", "cbc:PayableAmount",
})

# Désignation d'un montant : (élément, parent ou None) -> (article, nom, féminin).
_AMOUNT_LABELS: dict[tuple[str, Optional[str]], tuple[str, str, bool]] = {
    ("cbc:Amount", "cac:AllowanceCharge"): ("le ", "montant de la remise ou de la charge", False),
    ("cbc:Amount", None): ("le ", "montant", False),
    ("cbc:BaseAmount", "cac:AllowanceCharge"): ("le ", "montant de base de la remise ou de la charge", False),
    ("cbc:BaseAmount", None): ("le ", "montant de base", False),
    ("cbc:PriceAmount", None): ("le ", "prix unitaire", False),
    ("cbc:TaxAmount", "cac:TaxSubtotal"): ("le ", "montant de TVA d'une ventilation", False),
    ("cbc:TaxAmount", None): ("le ", "montant total de TVA", False),
    ("cbc:TaxableAmount", None): ("la ", "base imposable d'une ventilation de TVA", True),
    ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal"): ("le ", "total des lignes", False),
    ("cbc:LineExtensionAmount", None): ("le ", "montant net", False),
    ("cbc:TaxExclusiveAmount", None): ("le ", "montant total hors TVA", False),
    ("cbc:TaxInclusiveAmount", None): ("le ", "montant total TTC", False),
    ("cbc:AllowanceTotalAmount", None): ("le ", "total des remises", False),
    ("cbc:ChargeTotalAmount", None): ("le ", "total des charges", False),
    ("cbc:PrepaidAmount", None): ("le ", "montant déjà payé", False),
    ("cbc:PayableRoundingAmount", None): ("l'", "arrondi du montant à payer", False),
    ("cbc:PayableAmount", None): ("le ", "montant à payer", False),
}


def _amount_label(amount: UblAmountOccurrence) -> tuple[str, str, bool]:
    """(désignation en tête de phrase, nom du champ, féminin). Dans la phrase,
    un montant placé dans une ligne de facture de niveau document est suivi de
    la position de cette ligne."""
    article, noun, feminine = (
        _AMOUNT_LABELS.get((amount.element, amount.parent)) or _AMOUNT_LABELS[(amount.element, None)])
    position = amount.location.credit_note_line if amount.location is not None else None
    suffix = f" de la ligne de facture n° {position}" if position is not None else ""
    return _capitalized(article + noun + suffix), _capitalized(noun), feminine


def _in_r051_context(amount: UblAmountOccurrence) -> bool:
    """L'élément est-il visé par le contexte de la ligne 307 ?"""
    if amount.element == "cbc:TaxAmount":
        return amount.parent == "cac:TaxSubtotal" or (
            amount.parent == "cac:TaxTotal" and amount.parent_has_tax_subtotal is True)
    return amount.element in _R051_ELEMENTS


def _r051_amounts(invoice: UblInvoice) -> List[UblAmountOccurrence]:
    amounts = _determined(invoice.amount_occurrences, "AMOUNT_OCCURRENCES_UNDETERMINED")
    return [amount for amount in amounts if _in_r051_context(amount)]


def _root_document_currency_codes(invoice: UblInvoice) -> List[str]:
    """$documentCurrencyCode : valeur textuelle de chaque cbc:DocumentCurrencyCode
    enfant de la racine du fichier, telle quelle."""
    return [code for context in _document_contexts(invoice) if context.is_root
            for code in context.document_currency_codes]


def _scope_r051(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _r051_amounts(invoice) else _NOT_APPLICABLE


def _shown_value(raw: Optional[str]) -> str:
    return _normalize_space(raw) or "sans valeur"


def check_peppol_r051(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R051 (ligne 308), contexte ligne 307 (chaque montant visé,
    où qu'il soit) :
        @currencyID = $documentCurrencyCode
    Une violation par montant dont l'attribut currencyID n'est pas, caractère
    pour caractère, la valeur d'un cbc:DocumentCurrencyCode de la racine."""
    invoice = _require_invoice(model)
    expected_codes = _root_document_currency_codes(invoice)
    shown_codes = [_normalize_space(code) for code in expected_codes if _normalize_space(code)]
    errors: List[RuleError] = []
    for amount in _r051_amounts(invoice):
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
            variant = "devise_absente"
        elif found and found in shown_codes:
            # Mêmes codes aux espaces XML près : la comparaison officielle porte
            # sur le texte exact, sans normalize-space.
            variant = "ecriture"
        else:
            variant = None
            values["expected"] = " ou ".join(shown_codes)
        errors.append(_violation(
            "PEPPOL-EN16931-R051", bt="BT-5", field_name=field_name,
            xpath=_path(amount.location, "/ubl:Invoice//" + amount.element), line=_line(amount.location),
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


def check_peppol_r053(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R053 (ligne 270), contexte ligne 264 :
        count(cac:TaxTotal[cac:TaxSubtotal]) = 1
    Dénombrement exact des cac:TaxTotal enfants directs qui portent au moins
    une cac:TaxSubtotal."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for context in _document_contexts(invoice):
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


def _shown_currency(codes: List[str]) -> str:
    """« (USD) » précédé d'une espace lorsque la devise a une valeur ; '' sinon."""
    shown = next((_normalize_space(code) for code in codes if _normalize_space(code)), "")
    return f" ({shown})" if shown else ""


def check_peppol_r054(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R054 (ligne 271), contexte ligne 264 :
        count(cac:TaxTotal[not(cac:TaxSubtotal)]) = (if (cbc:TaxCurrencyCode) then 1 else 0)
    Dénombrement exact des cac:TaxTotal enfants directs sans cac:TaxSubtotal :
    un seul si cbc:TaxCurrencyCode existe (un élément vide existe), aucun
    sinon."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for context in _document_contexts(invoice):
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
# montant nul satisfait les deux comparaisons.
# NON ÉVALUABLE : normalize-space(...) reçoit plusieurs éléments (plusieurs
# cbc:TaxCurrencyCode ou cbc:DocumentCurrencyCode : erreur de type), ou un
# montant comparé n'est pas convertible en nombre (erreur de conversion). Ni
# l'un ni l'autre ne peut survenir à la racine d'une facture conforme au schéma.

_XS_DOUBLE = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
_XS_DOUBLE_SPECIAL = {"INF": float("inf"), "-INF": float("-inf"), "NaN": float("nan")}


def _xs_double(raw: Optional[str]) -> Optional[float]:
    """Conversion d'une valeur non typée en xs:double ; None si elle n'est pas
    convertible (l'assertion officielle échoue alors sur une erreur)."""
    text = (raw or "").strip(" \t\r\n")
    if text in _XS_DOUBLE_SPECIAL:
        return _XS_DOUBLE_SPECIAL[text]
    if not _XS_DOUBLE.fullmatch(text):
        return None
    return float(text)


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


def _scope_r055(invoice: UblInvoice) -> Scope:
    contexts = _document_contexts(invoice)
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


def _shown_amounts(amounts: List[UblAmountOccurrence]) -> str:
    return " et ".join(
        f"{_shown_value(amount.raw_text)} {_normalize_space(amount.currency_id)}".rstrip(" ") for amount in amounts)


def _currency_phrase(label: str, codes: List[str]) -> str:
    """« la devise de comptabilisation (USD) », ou ce qui empêche de la citer."""
    if not codes:
        return f"{label}, qui n'est pas indiquée"
    shown = _normalize_space(codes[0])
    return f"{label} ({shown})" if shown else f"{label}, déclarée sans valeur"


def check_peppol_r055(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R055 (ligne 272), contexte ligne 264 : le montant total de
    TVA et le montant total de TVA dans la devise de comptabilisation ont le
    même signe (texte de l'assertion et sémantique : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r055(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for context in _document_contexts(invoice):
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

def _tax_currency_codes(invoice: UblInvoice) -> List[UblTaxCurrencyCodeOccurrence]:
    return _determined(invoice.tax_currency_code_occurrences, "TAX_CURRENCY_CODES_UNDETERMINED")


def _scope_r005(invoice: UblInvoice) -> Scope:
    occurrences = _tax_currency_codes(invoice)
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


def check_peppol_r005(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R005 (ligne 275), contexte ligne 274 (chaque
    cbc:TaxCurrencyCode, où qu'il soit) : la devise de comptabilisation de la
    TVA (BT-6) est différente de la devise du document (BT-5)."""
    invoice = _require_invoice(model)
    if _scope_r005(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for occurrence in _tax_currency_codes(invoice):
        tax_code = _normalize_space(occurrence.text_nodes[0] if occurrence.text_nodes else None)
        document_code = _normalize_space(
            occurrence.sibling_document_currency_text_nodes[0]
            if occurrence.sibling_document_currency_text_nodes else None)
        if tax_code != document_code:
            continue
        at_root = occurrence.location is None or occurrence.location.document_level
        errors.append(_violation(
            "PEPPOL-EN16931-R005", bt="BT-6", field_name="Devise de comptabilisation de la TVA",
            xpath=_path(occurrence.location, "/ubl:Invoice/cbc:TaxCurrencyCode"), line=_line(occurrence.location),
            variant=None if tax_code else "vide", values={"currency": tax_code},
            received=tax_code or None, wording=_ROOT_WORDING if at_root else _NESTED_WORDING,
        ))
    return errors


# ============================================================
# LOT 2 — remises, charges et lignes
# ============================================================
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
#   - Les trois contextes des lignes 286, 289 et 292 désignent les mêmes
#     éléments (voir ci-dessous) : un cac:AllowanceCharge qui porte un
#     pourcentage sans montant de base est capté par la règle 286 (R041
#     échoue : son test est false()) et n'atteint PAS la règle 292 — R040 et
#     R043 ne sont pas évaluées pour lui. De même, un montant de base sans
#     pourcentage est capté par la règle 289 (R042). Seuls les éléments qui
#     portent les deux, ou aucun des deux, atteignent la règle 292.
#   - Aucune règle placée avant la ligne 318 ne capte une ligne, ni avant la
#     ligne 366 un cbc:BaseQuantity (le contexte des montants, ligne 307, ne
#     nomme que des éléments de montant) : ces deux contextes ne perdent aucun
#     nœud.
#
# Contextes des remises et des charges (lignes 286, 289, 292), prédicats mis à
# part :
#   ubl-invoice:Invoice/cac:AllowanceCharge
#   | ubl-invoice:Invoice/cac:InvoiceLine/cac:AllowanceCharge
#   | ubl-creditnote:CreditNote/cac:AllowanceCharge
#   | ubl-creditnote:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge
# Chemins à deux niveaux : la remise ou la charge enfant direct d'un élément de
# document, et celle d'une ligne elle-même enfant direct de cet élément. Ni
# celle d'un prix (cac:Price/cac:AllowanceCharge), ni celle d'une ligne placée
# ailleurs (ligne imbriquée dans un cac:GoodsItem, ligne placée directement
# dans une extension) ne sont visées. Ces chemins ne commencent pas par « / » :
# lus à la lettre, ils désignent TOUT élément Invoice ou CreditNote, où qu'il
# soit — la racine, et un élément de ce nom placé dans une extension, traité
# comme au lot 1 (même liste d'éléments de document, mêmes désignations).
# Les contextes des lignes (ligne 318) et de la quantité de base (ligne 366)
# sont relatifs : toute cac:InvoiceLine ou cac:CreditNoteLine du fichier, tout
# cac:Price/cbc:BaseQuantity qui porte un attribut unitCode.
#
# Ce que le schéma garantit (vérifié sur schemas/oasis_ubl_2_1/, y compris à
# l'intérieur d'une extension, dont le contenu est validé lorsqu'il est
# déclaré) :
#   - cbc:Amount, cbc:BaseAmount, cbc:LineExtensionAmount, cbc:PriceAmount,
#     cbc:MultiplierFactorNumeric et les quantités sont des xs:decimal : toute
#     valeur admise est convertible par xs:decimal(…) ; cbc:ChargeIndicator est
#     un xs:boolean : « true », « false », « 1 » et « 0 » seulement ;
#   - un cac:AllowanceCharge porte exactement un cbc:ChargeIndicator et un
#     cbc:Amount, au plus un cbc:MultiplierFactorNumeric et un cbc:BaseAmount ;
#     une ligne porte exactement un cbc:LineExtensionAmount, au plus une
#     quantité et un cac:Price ; un cac:Price porte exactement un
#     cbc:PriceAmount et au plus un cbc:BaseQuantity.
# Une valeur que xs:decimal(…) refuserait, ou plusieurs éléments là où
# l'assertion en attend un, ne peuvent donc pas survenir après le schéma ; s'ils
# survenaient, l'assertion échouerait sur une erreur : la règle est NON
# ÉVALUABLE, jamais violée ni satisfaite. Reste atteignable : un commentaire
# placé dans un cbc:ChargeIndicator (R043, ci-dessous).
#
# Arithmétique : valeurs décimales exactes (aucun flottant), fractions pour les
# comparaisons.

def _allowance_charge_contexts(invoice: UblInvoice) -> List[UblAllowanceChargeValues]:
    return _determined(invoice.allowance_charge_contexts, "ALLOWANCE_CHARGE_CONTEXTS_UNDETERMINED")


def _line_contexts(invoice: UblInvoice) -> List[UblLineContext]:
    return _determined(invoice.line_contexts, "LINE_CONTEXTS_UNDETERMINED")


def _price_base_quantities(invoice: UblInvoice) -> List[UblPriceBaseQuantity]:
    return _determined(invoice.price_base_quantities, "PRICE_BASE_QUANTITIES_UNDETERMINED")


class _NotEvaluable(Exception):
    """L'assertion officielle échouerait sur une erreur : `motif` dit pourquoi."""

    def __init__(self, motif: str) -> None:
        super().__init__(motif)
        self.motif = motif


_XS_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def _xs_decimal(raw: Optional[str]) -> Optional[Decimal]:
    """xs:decimal(valeur non typée) : espaces XML de bord ignorés, signe
    facultatif, chiffres et point décimal seulement (ni exposant, ni INF) ;
    None si la valeur n'est pas convertible."""
    text = (raw or "").strip(" \t\r\n")
    if not _XS_DECIMAL.fullmatch(text):
        return None
    return Decimal(text)


def _decimal_operand(texts: List[str], default: Optional[Decimal]) -> Optional[Decimal]:
    """« if (X) then xs:decimal(X) else <défaut> » : `default` si l'élément est
    absent ; erreur de l'assertion s'il y en a plusieurs (xs:decimal reçoit une
    séquence de plus d'un élément) ou si sa valeur n'est pas convertible."""
    if not texts:
        return default
    if len(texts) > 1:
        raise _NotEvaluable(MOTIF_MULTIPLE_VALUES)
    value = _xs_decimal(texts[0])
    if value is None:
        raise _NotEvaluable(MOTIF_UNREADABLE_VALUE)
    return value


def _raw_texts(occurrences) -> List[str]:
    return [occurrence.raw_text for occurrence in occurrences]


# Fonction u:slack (lignes 62 à 67 du fichier source) :
#   <function name="u:slack" as="xs:boolean">
#     <param name="exp" as="xs:decimal" />
#     <param name="val" as="xs:decimal" />
#     <param name="slack" as="xs:decimal" />
#     <sequence select="xs:decimal($exp + $slack) >= $val and xs:decimal($exp - $slack) <= $val" />
# Vraie lorsque $val est compris entre $exp − $slack et $exp + $slack, bornes
# INCLUSES. Les trois paramètres sont des xs:decimal : un élément passé en
# argument est converti (même erreur que xs:decimal(…) s'il ne peut pas
# l'être). Les deux assertions qui l'appellent passent 0.02 pour $slack.
_SLACK = Fraction(2, 100)


def _slack(exp: Fraction, val: Fraction) -> bool:
    return exp + _SLACK >= val and exp - _SLACK <= val


# Contexte d'arithmétique décimale exacte pour les sommes arrondies : aucune
# opération n'y est arrondie en silence (une opération inexacte lèverait une
# exception — défaillance technique, jamais un résultat faux).
_EXACT = Context(prec=100_000, traps=[Inexact, InvalidOperation, DivisionByZero, Overflow])


def _rounded_sum(values: List[Decimal]) -> Decimal:
    """round(sum(…) * 10 * 10) div 100 : somme exacte, puis arrondi au centime
    de fn:round (au plus proche, demis vers +infini) — utilitaire des règles
    EN 16931 du projet."""
    with localcontext(_EXACT):
        return _round2(sum(values, Decimal(0)))


# ------------------------------------------------------------
# Affichage des valeurs
# ------------------------------------------------------------

def _money(amount: UblAmountOccurrence) -> str:
    """Montant tel que déclaré, suivi de la devise qu'il déclare."""
    return f"{_shown_value(amount.raw_text)} {_normalize_space(amount.currency_id)}".rstrip(" ")


def _with_currency(text: str, currency: str) -> str:
    return f"{text} {currency}" if currency else text


def _shared_currency(amounts: List[UblAmountOccurrence]) -> str:
    """Devise déclarée commune aux montants reçus ; '' s'ils n'en déclarent pas
    tous une seule et même. Aucune devise n'est supposée."""
    currencies = {_normalize_space(amount.currency_id) for amount in amounts}
    return currencies.pop() if len(currencies) == 1 else ""


def _computed(value: Fraction) -> str:
    """Résultat calculé, tel qu'il est : deux décimales lorsqu'il est exact au
    centime, toutes ses décimales sinon (aucun arrondi d'affichage ne masque un
    écart) ; lorsqu'il n'a pas d'écriture décimale finie, sa valeur arrondie au
    centime, précédée de « environ »."""
    denominator = value.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    approximate = denominator != 1
    if approximate:
        value = Fraction(math.floor(value * 100 + Fraction(1, 2)), 100)
    digits = 2
    while (value * 10 ** digits).denominator != 1:
        digits += 1
    scaled = (value * 10 ** digits).numerator
    text = str(abs(scaled)).rjust(digits + 1, "0")
    text = ("-" if scaled < 0 else "") + text[:-digits] + "." + text[-digits:]
    return "environ " + text if approximate else text


# ------------------------------------------------------------
# Désignation des lignes, des remises et des charges
# ------------------------------------------------------------
# Une ligne de facture est désignée comme dans les règles EN 16931 de la
# facture (même fonction) : « ligne de facture n° 2 », avec son identifiant
# s'il diffère de sa position ; « ligne de facture placée à l'intérieur d'un
# autre élément » pour une ligne qui n'est pas de niveau document. Une
# cac:CreditNoteLine — qui ne peut figurer dans une facture qu'à l'intérieur
# d'une extension — est désignée par sa situation.

_NESTED_CREDIT_NOTE_LINE = "ligne d'avoir placée à l'intérieur de la facture"
_NESTED_ITEM_DOCUMENT = "d'un document placé à l'intérieur de la facture"
_NESTED_INVOICE_LINE = "ligne de facture placée à l'intérieur d'un autre élément"


def _line_labels(invoice: UblInvoice) -> Dict[str, str]:
    """Emplacement XML réel d'une ligne -> sa désignation."""
    labels = {xpath: label for xpath, label, _line in _en16931_invoice_lines(invoice)}
    others = [line for line in (invoice.line_contexts or [])
              if line.location is not None and line.location.path not in labels]
    for position, line in enumerate(others, 1):
        label = _NESTED_CREDIT_NOTE_LINE if line.element == "cac:CreditNoteLine" else _NESTED_INVOICE_LINE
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
    return _NESTED_CREDIT_NOTE_LINE if element == "cac:CreditNoteLine" else _NESTED_INVOICE_LINE


# Termes métier EN 16931 d'une remise ou d'une charge :
# (de ligne ?, charge ?) -> (montant, montant de base, pourcentage, groupe).
_ITEM_TERMS: Dict[Tuple[bool, bool], Tuple[str, str, str, str]] = {
    (False, False): ("BT-92", "BT-93", "BT-94", "BG-20"),
    (False, True): ("BT-99", "BT-100", "BT-101", "BG-21"),
    (True, False): ("BT-136", "BT-137", "BT-138", "BG-27"),
    (True, True): ("BT-141", "BT-142", "BT-143", "BG-28"),
}
_TERM_AMOUNT, _TERM_BASE, _TERM_PERCENT, _TERM_GROUP = range(4)


@dataclass(frozen=True)
class _ItemDesignation:
    """Désignation d'une remise ou d'une charge dans les phrases et dans les
    champs techniques."""

    label: str                # « remise appliquée à l'ensemble de la facture (10.00 EUR) »
    noun: str                 # « remise », « charge », « remise ou charge »
    charge: Optional[bool]    # None : l'indicateur ne dit ni l'un ni l'autre
    line_level: bool

    @property
    def cette(self) -> str:
        return "cette " + self.noun

    @property
    def de_la(self) -> str:
        return "de la " + self.noun.replace(" ou ", " ou de la ")

    def term(self, index: int) -> str:
        """Terme métier : celui de la remise ou celui de la charge ; les deux
        lorsque l'indicateur ne permet pas de trancher."""
        kinds = (False, True) if self.charge is None else (self.charge,)
        return "/".join(_ITEM_TERMS[(self.line_level, kind)][index] for kind in kinds)


def _item_kind(item: UblAllowanceChargeValues) -> Optional[bool]:
    """Charge (True), remise (False) ou indéterminé (None), d'après la valeur
    xs:boolean de l'indicateur — comme les règles EN 16931 : « 1 » désigne une
    charge, « 0 » une remise, même si Peppol n'admet pas ces écritures."""
    if len(item.charge_indicators) != 1:
        return None
    return _xs_boolean(item.charge_indicators[0])


def _item_parent(item: UblAllowanceChargeValues):
    if item.location is not None:
        return item.location.path.rsplit("/", 1)[0]
    return (item.document_is_root, item.line_location.path if item.line_location is not None else None)


def _item_designations(invoice: UblInvoice, items: List[UblAllowanceChargeValues]) -> List[_ItemDesignation]:
    """Désignation de chaque remise ou charge reçue, dans l'ordre.

    Niveau document : « remise appliquée à l'ensemble de la facture (10.00
    EUR) » — la désignation des règles EN 16931 de la facture. Ligne : « remise
    de 5.00 EUR appliquée à la ligne de facture n° 2 ». Lorsque le même élément
    porte plusieurs remises (ou plusieurs charges), chacune est précédée de son
    rang (« 2e remise… »)."""
    labels = _line_labels(invoice)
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
    return _path(item.location, "/ubl:Invoice//cac:AllowanceCharge")


# ------------------------------------------------------------
# Remises et charges — PEPPOL-EN16931-R041, R042, R040, R043
# ------------------------------------------------------------

def _percentage_without_base(item: UblAllowanceChargeValues) -> bool:
    """Prédicat de la règle de la ligne 286 : [cbc:MultiplierFactorNumeric and not(cbc:BaseAmount)]."""
    return bool(item.multiplier_factors) and not item.base_amounts


def _base_without_percentage(item: UblAllowanceChargeValues) -> bool:
    """Prédicat de la règle de la ligne 289 : [not(cbc:MultiplierFactorNumeric) and cbc:BaseAmount]."""
    return not item.multiplier_factors and bool(item.base_amounts)


def _reaches_general_rule(item: UblAllowanceChargeValues) -> bool:
    """L'élément n'est capté ni par la règle 286 ni par la règle 289 : il est
    traité par la règle 292 (R040, R043)."""
    return not _percentage_without_base(item) and not _base_without_percentage(item)


def _designated(invoice: UblInvoice, selected: Callable[[UblAllowanceChargeValues], bool]):
    """(élément, désignation) pour chaque remise ou charge retenue ; le rang
    d'une remise se compte parmi TOUTES celles du même élément parent."""
    items = _allowance_charge_contexts(invoice)
    return [(item, designation) for item, designation in zip(items, _item_designations(invoice, items))
            if selected(item)]


def _scope_r041(invoice: UblInvoice) -> Scope:
    return _EVALUATED if any(map(_percentage_without_base, _allowance_charge_contexts(invoice))) else _NOT_APPLICABLE


def _scope_r042(invoice: UblInvoice) -> Scope:
    return _EVALUATED if any(map(_base_without_percentage, _allowance_charge_contexts(invoice))) else _NOT_APPLICABLE


def _percent(item: UblAllowanceChargeValues) -> str:
    return " et ".join(_shown_value(factor) for factor in item.multiplier_factors)


def check_peppol_r041(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R041 (ligne 287), contexte ligne 286 (remise ou charge qui
    porte un pourcentage sans montant de base) :
        false()
    L'assertion échoue pour chaque élément du contexte : une violation par
    remise ou charge qui indique un pourcentage sans montant de base. Sans
    aucun élément de ce contexte, la règle est NON APPLICABLE."""
    invoice = _require_invoice(model)
    return [
        _violation(
            "PEPPOL-EN16931-R041", bt=designation.term(_TERM_BASE),
            field_name=f"Montant de base {designation.de_la}",
            xpath=_item_path(item) + "/cbc:BaseAmount", line=_line(item.location),
            values={"element": designation.label, "cette": designation.cette, "percent": _percent(item)},
        )
        for item, designation in _designated(invoice, _percentage_without_base)
    ]


def check_peppol_r042(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R042 (ligne 290), contexte ligne 289 (remise ou charge qui
    porte un montant de base sans pourcentage, et que la règle 286 n'a pas
    captée) :
        false()
    Une violation par remise ou charge qui indique un montant de base sans
    pourcentage. Sans aucun élément de ce contexte, la règle est NON
    APPLICABLE."""
    invoice = _require_invoice(model)
    return [
        _violation(
            "PEPPOL-EN16931-R042", bt=designation.term(_TERM_PERCENT),
            field_name=f"Pourcentage {designation.de_la}",
            xpath=_item_path(item) + "/cbc:MultiplierFactorNumeric", line=_line(item.location),
            values={"element": designation.label, "cette": designation.cette,
                    "base": " et ".join(_money(amount) for amount in item.base_amounts)},
        )
        for item, designation in _designated(invoice, _base_without_percentage)
    ]


# PEPPOL-EN16931-R040 (lignes 293 à 297), contexte ligne 292 :
#   not(cbc:MultiplierFactorNumeric and cbc:BaseAmount)
#   or u:slack(if (cbc:Amount) then cbc:Amount else 0,
#              (xs:decimal(cbc:BaseAmount) * xs:decimal(cbc:MultiplierFactorNumeric)) div 100, 0.02)
# Le contexte ne reçoit que les éléments que les règles 286 et 289 n'ont pas
# captés : ils portent un pourcentage ET un montant de base, ou aucun des deux.
# Sans pourcentage ni montant de base, le premier membre est vrai : l'assertion
# est satisfaite (le second membre n'est alors pas évalué — évalué, il
# échouerait sur une séquence vide ; les processeurs s'arrêtent au premier
# membre, et les exemples officiels, valides, comptent sur ce comportement).
# Avec les deux : le montant (0 s'il est absent) est comparé à « montant de
# base × pourcentage ÷ 100 », à 0.02 près, bornes incluses. La division par
# 100 est exacte.
# NON ÉVALUABLE (impossible après le schéma) : plusieurs cbc:Amount,
# cbc:BaseAmount ou cbc:MultiplierFactorNumeric, ou une valeur que xs:decimal
# refuse.

def _r040_operands(item: UblAllowanceChargeValues) -> Optional[Tuple[Fraction, Fraction]]:
    """(montant, montant attendu) ; None lorsque l'élément ne porte pas à la
    fois un pourcentage et un montant de base (assertion satisfaite)."""
    if not (item.multiplier_factors and item.base_amounts):
        return None
    amount = _decimal_operand(_raw_texts(item.amounts), Decimal(0))
    base = _decimal_operand(_raw_texts(item.base_amounts), None)
    factor = _decimal_operand(list(item.multiplier_factors), None)
    return Fraction(amount), Fraction(base) * Fraction(factor) / 100


def _scope_r040(invoice: UblInvoice) -> Scope:
    items = [item for item in _allowance_charge_contexts(invoice) if _reaches_general_rule(item)]
    if not items:
        return _NOT_APPLICABLE
    try:
        for item in items:
            _r040_operands(item)
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def check_peppol_r040(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R040 (lignes 293 à 297), contexte ligne 292 : le montant
    d'une remise ou d'une charge qui porte un pourcentage et un montant de base
    est égal à ce montant de base multiplié par le pourcentage et divisé par
    100, à 0.02 près (texte de l'assertion : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r040(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for item, designation in _designated(invoice, _reaches_general_rule):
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
# « 0 » (xs:boolean) : ce sont les deux valeurs fautives qu'un document conforme
# au schéma peut porter ; « TRUE », « yes » ou un élément vide sont refusés par
# le schéma. Un indicateur absent (refusé par le schéma) donne '' : violation.
# « cbc:ChargeIndicator/text() » désigne les nœuds texte un par un : un
# commentaire placé dans l'élément en sépare deux, normalize-space échoue sur
# une erreur de type — la règle est NON ÉVALUABLE (ce cas passe le schéma, qui
# lit la valeur entière) ; de même avec plusieurs cbc:ChargeIndicator (refusé
# par le schéma).
# Comme R040, la règle ne reçoit que les éléments que les règles 286 et 289
# n'ont pas captés.

def _scope_r043(invoice: UblInvoice) -> Scope:
    items = [item for item in _allowance_charge_contexts(invoice) if _reaches_general_rule(item)]
    if not items:
        return _NOT_APPLICABLE
    for item in items:
        if sum(len(nodes) for nodes in item.charge_indicator_text_nodes) > 1:
            return _FRAGMENTED_TEXT if len(item.charge_indicator_text_nodes) == 1 else _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_r043(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R043 (ligne 298), contexte ligne 292 : l'indicateur de
    remise ou de charge est écrit « true » ou « false » (texte de l'assertion
    et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r043(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for item, designation in _designated(invoice, _reaches_general_rule):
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
#     que des factures, la quantité est donc TOUJOURS cbc:InvoicedQuantity, y
#     compris pour une cac:CreditNoteLine placée dans une extension (qui ne peut
#     pas en porter : sa quantité vaut alors 1) ;
#   - valeurs par défaut : montant net absent → 0, quantité absente → 1, prix
#     absent → 0, quantité de base absente OU NULLE → 1 ;
#   - remises et charges : celles de la ligne (enfants directs), retenues par
#     comparaison de CHAÎNES sur la valeur entière de l'indicateur — « false »
#     pour une remise, « true » pour une charge. « 0 » et « 1 », que les règles
#     EN 16931 reconnaissent, ne le sont pas ici : une remise ou une charge
#     ainsi écrite n'entre dans aucune des deux sommes ;
#   - chaque somme est arrondie au centime (fn:round : demis vers +infini) ;
#     ni le montant net, ni la quantité, ni le prix ne sont arrondis.
#
# PEPPOL-EN16931-R120 (ligne 355) :
#   u:slack($lineExtensionAmount,
#           ($quantity * ($priceAmount div $baseQuantity)) + $chargesTotal - $allowancesTotal, 0.02)
# Le montant net est comparé, à 0.02 près (bornes incluses), à « quantité ×
# (prix ÷ quantité de base) + charges − remises ».
# Division : en XPath 2.0, le nombre de décimales d'un quotient xs:decimal qui
# n'a pas d'écriture décimale finie est « défini par l'implémentation » (dix-huit
# chiffres au moins). Le résultat de l'assertion ne dépend de ce choix que si le
# montant net se trouve à la limite exacte de la marge. La règle calcule donc
# le quotient exact et ses deux encadrements à dix-huit chiffres : si les trois
# donnent la même réponse, c'est celle de l'assertion ; sinon la réponse dépend
# du processeur — la règle est NON ÉVALUABLE, jamais satisfaite ni violée.
# NON ÉVALUABLE aussi (impossible après le schéma) : plusieurs éléments là où
# une variable en attend un, ou une valeur que xs:decimal refuse.

@dataclass(frozen=True)
class _LineOperands:
    """Valeurs des six variables de la règle de contexte des lignes."""

    net: Decimal
    quantity: Decimal
    price: Decimal
    base: Decimal                  # quantité de base retenue pour la division
    base_is_zero: bool             # une quantité de base nulle est déclarée (remplacée par 1)
    allowances: Decimal            # somme arrondie des remises de la ligne
    charges: Decimal               # somme arrondie des charges de la ligne
    allowance_items: Tuple[UblAllowanceChargeValues, ...]
    charge_items: Tuple[UblAllowanceChargeValues, ...]
    ignored: int                   # remises ou charges dont l'indicateur n'est ni « true » ni « false »


def _line_operands(line: UblLineContext) -> _LineOperands:
    net = _decimal_operand(_raw_texts(line.line_extension_amounts), Decimal(0))
    quantity = _decimal_operand(_raw_texts(line.invoiced_quantities), Decimal(1))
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


_EIGHTEEN_DIGITS_DOWN = Context(prec=18, rounding=ROUND_FLOOR)
_EIGHTEEN_DIGITS_UP = Context(prec=18, rounding=ROUND_CEILING)
_EIGHTEEN_DECIMALS = Decimal(1).scaleb(-18)


def _quotients(price: Decimal, base: Decimal) -> List[Fraction]:
    """Valeurs que « $priceAmount div $baseQuantity » peut prendre selon le
    processeur : le quotient exact, et ses encadrements à dix-huit chiffres
    significatifs et à dix-huit décimales (par défaut et par excès). Une seule
    valeur lorsque le quotient s'écrit exactement avec ces chiffres."""
    exact = Fraction(price) / Fraction(base)
    values = {exact}
    for context in (_EIGHTEEN_DIGITS_DOWN, _EIGHTEEN_DIGITS_UP):
        values.add(Fraction(context.divide(price, base)))
    scaled = exact / Fraction(_EIGHTEEN_DECIMALS)
    values.add(math.floor(scaled) * Fraction(_EIGHTEEN_DECIMALS))
    values.add(math.ceil(scaled) * Fraction(_EIGHTEEN_DECIMALS))
    return sorted(values)


def _expected_net(operands: _LineOperands, quotient: Fraction) -> Fraction:
    return Fraction(operands.quantity) * quotient + Fraction(operands.charges) - Fraction(operands.allowances)


def _r120_satisfied(operands: _LineOperands) -> bool:
    """Réponse de l'assertion ; erreur si elle dépend de la précision de la
    division (voir ci-dessus)."""
    answers = {_slack(Fraction(operands.net), _expected_net(operands, quotient))
               for quotient in _quotients(operands.price, operands.base)}
    if len(answers) > 1:
        raise _NotEvaluable(MOTIF_DIVISION_PRECISION)
    return answers.pop()


def _scope_r120(invoice: UblInvoice) -> Scope:
    lines = _line_contexts(invoice)
    if not lines:
        return _NOT_APPLICABLE
    try:
        for line in lines:
            _r120_satisfied(_line_operands(line))
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def _r120_values(line: UblLineContext, operands: _LineOperands, label: str) -> dict:
    """Valeurs du gabarit : ce que le document déclare, et le résultat calculé."""
    net = line.line_extension_amounts[0] if line.line_extension_amounts else None
    quantity = line.invoiced_quantities[0] if line.invoiced_quantities else None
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


def check_peppol_r120(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R120 (ligne 355), contexte ligne 318 (toute ligne du
    fichier) : le montant net de la ligne est égal à « quantité × (prix ÷
    quantité de base) + charges − remises », à 0.02 près (texte de l'assertion,
    variables et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r120(invoice)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for line in _line_contexts(invoice):
        operands = _line_operands(line)
        if _r120_satisfied(operands):
            continue
        net = line.line_extension_amounts[0] if line.line_extension_amounts else None
        base_path = _path(line.location, "/ubl:Invoice//" + line.element)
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
# admet, violent la règle.
# NON ÉVALUABLE (impossible après le schéma) : plusieurs cbc:BaseQuantity, ou
# une valeur que xs:decimal refuse. La règle ne lit aucune des variables de
# R120 : elle reste évaluable lorsque R120 ne l'est pas.

def _scope_r121(invoice: UblInvoice) -> Scope:
    lines = _line_contexts(invoice)
    if not lines:
        return _NOT_APPLICABLE
    try:
        for line in lines:
            _decimal_operand(_raw_texts(line.base_quantities), None)
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def check_peppol_r121(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R121 (ligne 356), contexte ligne 318 : la quantité de base
    du prix, lorsqu'elle est indiquée, est supérieure à zéro (texte de
    l'assertion : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r121(invoice)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for line in _line_contexts(invoice):
        value = _decimal_operand(_raw_texts(line.base_quantities), None)
        if value is None or value > 0:
            continue
        quantity = line.base_quantities[0]
        errors.append(_violation(
            "PEPPOL-EN16931-R121", bt="BT-149", field_name="Quantité de base du prix unitaire",
            xpath=_path(quantity.location, _path(line.location, "/ubl:Invoice//" + line.element)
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
# « ../.. » est l'élément qui porte le cac:Price (la ligne, le plus souvent).
# S'il ne porte aucune quantité, l'assertion est satisfaite. Sinon, l'unité de
# la quantité de base est comparée, caractère pour caractère, à celle de la
# quantité FACTURÉE (la racine du fichier est une facture) : comparaison
# générale avec une séquence éventuellement vide — fausse lorsque la quantité
# facturée ne porte pas d'attribut unitCode, et fausse lorsque l'élément ne
# porte qu'une quantité créditée (cas d'une cac:CreditNoteLine placée dans une
# extension). Aucune conversion : la règle est toujours évaluable.

def _scope_r130(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _price_base_quantities(invoice) else _NOT_APPLICABLE


def _unit_phrase(unit: Optional[str]) -> str:
    shown = _normalize_space(unit)
    return f"est exprimée dans l'unité « {shown} »" if shown else "indique une unité de mesure sans valeur"


def _holder_place(occurrence: UblPriceBaseQuantity, labels: Dict[str, str]) -> str:
    """Élément qui porte le prix, en tête de phrase."""
    location = occurrence.holder_location
    if location is not None and location.path in labels:
        return "Sur la " + labels[location.path]
    if occurrence.holder_element in ("cac:InvoiceLine", "cac:CreditNoteLine"):
        return "Sur la " + _line_label(labels, location, occurrence.holder_element)
    if occurrence.holder_element == "cac:SubInvoiceLine":
        identifier = _normalize_space(occurrence.holder_ids[0]) if occurrence.holder_ids else ""
        return "Dans une sous-ligne de facture" + (f" (identifiant « {identifier} »)" if identifier else "")
    return "Dans un élément placé à l'intérieur de la facture"


def check_peppol_r130(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R130 (ligne 373), contexte ligne 366 : l'unité de la
    quantité de base du prix est celle de la quantité facturée (texte de
    l'assertion et variables : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for occurrence in _price_base_quantities(invoice):
        quantities = occurrence.invoiced_quantities
        if not quantities and not occurrence.credited_quantity_count:
            continue                                  # not($hasQuantity)
        units = [quantity.unit_code for quantity in quantities if quantity.unit_code is not None]
        if occurrence.unit_code in units:
            continue
        base_unit = _normalize_space(occurrence.unit_code)
        values = {"lieu": _holder_place(occurrence, labels)}
        same_code = [unit for unit in units if base_unit and _normalize_space(unit) == base_unit]
        if same_code:
            # Mêmes codes aux espaces près : la comparaison officielle porte sur le texte exact.
            variant = "ecriture"
            values["unit"] = base_unit
        else:
            variant = None
            if not quantities:
                compared = "qu'aucune quantité facturée n'y est indiquée"
            elif not units:
                compared = "que la quantité facturée n'indique aucune unité de mesure"
            else:
                compared = "que la quantité facturée " + _unit_phrase(units[0])
            values.update(base_unit=_unit_phrase(occurrence.unit_code), compared=compared)
        errors.append(_violation(
            "PEPPOL-EN16931-R130", bt="BT-150", field_name="Unité de mesure de la quantité de base du prix unitaire",
            xpath=_path(occurrence.location, "/ubl:Invoice//cac:Price/cbc:BaseQuantity") + "/@unitCode",
            line=_line(occurrence.location), variant=variant, values=values,
            received=occurrence.unit_code, expected=units[0] if units else None,
        ))
    return errors


# ============================================================
# Composition, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Plusieurs règles peuvent relever de la même couverture (aucun
# double comptage).

IMPLEMENTATIONS = (
    ("PEPPOL-INV.PEPPOL-EN16931-R007", "PEPPOL-EN16931-R007", "COV-PEP-13", check_peppol_r007),
    ("PEPPOL-INV.PEPPOL-EN16931-R004", "PEPPOL-EN16931-R004", "COV-PEP-14", check_peppol_r004),
    ("PEPPOL-INV.PEPPOL-EN16931-R003", "PEPPOL-EN16931-R003", "COV-PEP-15", check_peppol_r003),
    ("PEPPOL-INV.PEPPOL-EN16931-R010", "PEPPOL-EN16931-R010", "COV-PEP-16", check_peppol_r010),
    ("PEPPOL-INV.PEPPOL-EN16931-R020", "PEPPOL-EN16931-R020", "COV-PEP-16", check_peppol_r020),
    ("PEPPOL-INV.PEPPOL-EN16931-R051", "PEPPOL-EN16931-R051", "COV-PEP-18", check_peppol_r051),
    ("PEPPOL-INV.PEPPOL-EN16931-R053", "PEPPOL-EN16931-R053", "COV-PEP-17", check_peppol_r053),
    ("PEPPOL-INV.PEPPOL-EN16931-R054", "PEPPOL-EN16931-R054", "COV-PEP-17", check_peppol_r054),
    ("PEPPOL-INV.PEPPOL-EN16931-R055", "PEPPOL-EN16931-R055", "COV-PEP-17", check_peppol_r055),
    ("PEPPOL-INV.PEPPOL-EN16931-R005", "PEPPOL-EN16931-R005", "COV-PEP-17", check_peppol_r005),
    # Lot 2
    ("PEPPOL-INV.PEPPOL-EN16931-R040", "PEPPOL-EN16931-R040", "COV-PEP-19", check_peppol_r040),
    ("PEPPOL-INV.PEPPOL-EN16931-R041", "PEPPOL-EN16931-R041", "COV-PEP-19", check_peppol_r041),
    ("PEPPOL-INV.PEPPOL-EN16931-R042", "PEPPOL-EN16931-R042", "COV-PEP-19", check_peppol_r042),
    ("PEPPOL-INV.PEPPOL-EN16931-R043", "PEPPOL-EN16931-R043", "COV-PEP-19", check_peppol_r043),
    ("PEPPOL-INV.PEPPOL-EN16931-R120", "PEPPOL-EN16931-R120", "COV-PEP-20", check_peppol_r120),
    ("PEPPOL-INV.PEPPOL-EN16931-R121", "PEPPOL-EN16931-R121", "COV-PEP-20", check_peppol_r121),
    ("PEPPOL-INV.PEPPOL-EN16931-R130", "PEPPOL-EN16931-R130", "COV-PEP-20", check_peppol_r130),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Portée par implémentation : mêmes prédicats que ceux des règles elles-mêmes.
_SCOPES: dict[str, Callable[[UblInvoice], Scope]] = {
    "PEPPOL-INV.PEPPOL-EN16931-R007": _scope_r007,
    "PEPPOL-INV.PEPPOL-EN16931-R004": _scope_r004,
    "PEPPOL-INV.PEPPOL-EN16931-R003": _scope_document_contexts,
    "PEPPOL-INV.PEPPOL-EN16931-R010": _scope_customer_parties,
    "PEPPOL-INV.PEPPOL-EN16931-R020": _scope_supplier_parties,
    "PEPPOL-INV.PEPPOL-EN16931-R051": _scope_r051,
    "PEPPOL-INV.PEPPOL-EN16931-R053": _scope_document_contexts,
    "PEPPOL-INV.PEPPOL-EN16931-R054": _scope_document_contexts,
    "PEPPOL-INV.PEPPOL-EN16931-R055": _scope_r055,
    "PEPPOL-INV.PEPPOL-EN16931-R005": _scope_r005,
    # Lot 2
    "PEPPOL-INV.PEPPOL-EN16931-R040": _scope_r040,
    "PEPPOL-INV.PEPPOL-EN16931-R041": _scope_r041,
    "PEPPOL-INV.PEPPOL-EN16931-R042": _scope_r042,
    "PEPPOL-INV.PEPPOL-EN16931-R043": _scope_r043,
    "PEPPOL-INV.PEPPOL-EN16931-R120": _scope_r120,
    "PEPPOL-INV.PEPPOL-EN16931-R121": _scope_r121,
    "PEPPOL-INV.PEPPOL-EN16931-R130": _scope_r130,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_invoice(model))
