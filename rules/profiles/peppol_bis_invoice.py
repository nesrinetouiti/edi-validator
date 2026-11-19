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
# Lot 3 (neuf compléments syntaxiques, à la suite) :
#   PEPPOL-EN16931-F001 (dates écrites AAAA-MM-JJ),
#   PEPPOL-EN16931-R008 (aucun élément vide),
#   PEPPOL-EN16931-R002 (une seule note de niveau document),
#   PEPPOL-EN16931-R100, R101 (référence de document d'une ligne),
#   UBL-DT-01 (deux décimales au plus pour un montant),
#   UBL-SR-12, UBL-SR-18 (un seul identifiant de TVA du vendeur, de l'acheteur),
#   UBL-SR-48 (une catégorie de TVA, et une seule, par ligne).
# Les quatre règles « UBL-… » viennent du noyau CEN que Peppol applique : leur
# source est le fichier de validation CEN (voir la section du lot 3).
# Lot 4 (cinq règles de listes de codes, à la suite) :
#   PEPPOL-EN16931-CL002, CL003 (code de motif d'une remise, d'une charge),
#   PEPPOL-EN16931-CL006 (code de la date d'exigibilité de la TVA),
#   PEPPOL-EN16931-P0112 (codes de type de facture 326 et 384),
#   PEPPOL-EN16931-CL001 (type de fichier d'une pièce jointe).
# Aucune liste de codes n'est recopiée depuis le fichier Peppol : les quatre
# listes exécutées sont celles, identiques, des assertions CEN BR-CL-19,
# BR-CL-20, BR-CL-06 et BR-CL-24 (voir la section du lot 4). Trois autres règles
# de listes de codes sont retenues sans livraison (WITHHELD_CODE_LIST_RULES).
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
# Les patterns placés avant (l.239 : éléments vides, lot 3 ; l.257 : avoir) et
# après (règles nationales, listes de codes) sont d'autres patterns : ils
# n'ôtent aucun nœud à celui-ci.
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
    UblDateOccurrence,
    UblDocumentContext,
    UblEmbeddedDocumentOccurrence,
    UblEmptyElement,
    UblInvoice,
    UblInvoiceTypeCodeOccurrence,
    UblLineContext,
    UblPartyOccurrence,
    UblPartyTaxSchemeValues,
    UblPeriodDescriptionCode,
    UblPriceBaseQuantity,
    UblReasonCodeOccurrence,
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
# Lot 3 — référence de la source CEN (artefacts de validation EN 16931, version
# 1.3.16) des quatre règles « UBL-… » : celle que déclarent déjà les règles
# EN 16931 du projet, lue et jamais recopiée.
from rules.common.en16931_creditnote import SOURCE_REF as CEN_SOURCE_REF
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
    "RULESET_ID", "SOURCE_REF", "CEN_SOURCE_REF", "SOURCE_REF_BY_IMPLEMENTATION",
    "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "INTERCEPTED_UPSTREAM", "MOTIF_FRAGMENTED_TEXT", "MOTIF_DIVISION_PRECISION", "SCOPE_EVALUATED",
    "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
    # Lot 4 — listes de codes
    "CODE_LISTS", "CODE_LIST_BR_CL_19_ID", "CODE_LIST_BR_CL_20_ID", "CODE_LIST_BR_CL_06_ID", "CODE_LIST_BR_CL_24_ID",
    "CODE_LIST_BR_CL_19", "CODE_LIST_BR_CL_20", "CODE_LIST_BR_CL_06", "CODE_LIST_BR_CL_24",
    "WITHHELD_CODE_LIST_RULES", "WITHHELD_CODE_LIST_MOTIF",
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
    (le pattern des éléments vides est une autre règle : PEPPOL-EN16931-R008,
    livrée au lot 3, qui le signale de son côté)."""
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
# LOT 3 — compléments syntaxiques
# ============================================================
# Neuf compléments syntaxiques (comptés à part des couvertures métier), dans
# l'ordre d'exécution :
#   PEPPOL-EN16931-F001, R008, R002, R100, R101   (PEPPOL-EN16931-UBL.sch, 3.0.21)
#   UBL-DT-01, UBL-SR-12, UBL-SR-18, UBL-SR-48    (noyau CEN que Peppol applique)
#
# Seconde source normative (documentaire, jamais exécutée) — les quatre règles
# « UBL-… » : EN16931-UBL-validation-preprocessed.sch, artefacts de validation
# CEN version 1.3.16 (licence EUPL 1.2), pattern « UBL-syntax » (lignes 358 à
# 1147), SHA-256
# 268d4f7a2688676695e6c69cba6fba69a6802604fee12cb544a6b30ff09555a3. La release
# Peppol 3.0.21 livre ce fichier, aux mêmes octets, sous le nom
# CEN-EN16931-UBL.sch. Ces quatre règles ne figurent pas dans la composition
# EN16931_CORE_INVOICE et n'y entrent pas : elles sont livrées ici, pour le seul
# profil Peppol, avec leur source CEN en provenance (CEN_SOURCE_REF).
#
# Ordre des règles dans chaque pattern (un nœud n'est traité que par la première
# règle dont le contexte lui correspond) :
#   - PEPPOL-EN16931-R008 est la seule règle de son pattern (lignes 239 à 243) ;
#   - R002 (ligne 267) est une assertion de la règle de la ligne 264, première
#     règle de son pattern ; R100 et R101 (lignes 357 et 358) sont des assertions
#     de la règle des lignes (ligne 318), qu'aucune règle placée avant elle ne
#     prive d'une ligne (voir la section du lot 2) ;
#   - F001 (ligne 851, contexte ligne 850) appartient au pattern des listes de
#     codes (lignes 804 à 882). Règles placées avant elle dans ce pattern :
#     l.813 cbc:EmbeddedDocumentBinaryObject[@mimeCode], l.818 et l.823
#     …/cbc:AllowanceChargeReasonCode, l.828 cac:InvoicePeriod/cbc:DescriptionCode,
#     l.833 éléments de montant, l.838 cbc:InvoiceTypeCode, l.845
#     cbc:CreditNoteTypeCode : aucune ne désigne un élément de date. La règle de
#     la ligne 311 (…/cac:InvoicePeriod/cbc:StartDate) est dans un autre pattern ;
#   - pattern « UBL-syntax » du fichier CEN, dans l'ordre : l.359
#     //cac:PostalAddress | //cac:Address, l.362
#     cac:AccountingSupplierParty/cac:Party, l.365 cac:AdditionalDocumentReference,
#     l.369 éléments de montant (UBL-DT-01), l.372 //*[ends-with(name(),
#     'BinaryObject')], l.376 cac:Delivery, l.379 et l.382 cac:AllowanceCharge[…],
#     l.385 cac:PartyTaxScheme, l.388 /ubl:Invoice | /cn:CreditNote (UBL-SR-12,
#     UBL-SR-18), l.1117 cac:InvoiceLine | cac:CreditNoteLine (UBL-SR-48). Aucune
#     règle placée avant la ligne 369 ne désigne un élément dont le nom se
#     termine par « Amount » ; aucune règle placée avant la ligne 388 ne désigne
#     la racine, ni avant la ligne 1117 une ligne.
#
# Ce que le schéma OASIS UBL 2.1 ne garantit pas (vérifié par des documents
# conformes au schéma — fixtures du lot) : valeur ajoutée de chaque règle.
#   F001      xs:date admet un fuseau horaire (« 2026-01-15Z », « +01:00 »), une
#             année négative ou de plus de quatre chiffres et des espaces de
#             bord : la valeur n'a alors pas dix caractères. Une date impossible
#             (30 février), une heure ou un autre format sont refusés par le
#             schéma, avant la règle ;
#   R008      un élément de texte, d'identifiant ou de code, et un agrégat dont
#             tous les enfants sont facultatifs, peuvent être vides (un montant,
#             une quantité ou une date vides sont refusés par le schéma) ;
#   R002      cbc:Note est répétable à la racine ;
#   R100      cac:DocumentReference est répétable dans une ligne ;
#   R101      cbc:DocumentTypeCode est facultatif et sa valeur est libre ;
#   UBL-DT-01 xs:decimal admet un nombre quelconque de décimales, et des espaces
#             après la valeur ;
#   UBL-SR-12 / UBL-SR-18  cac:PartyTaxScheme est répétable dans une partie ;
#   UBL-SR-48 cac:ClassifiedTaxCategory est facultatif et répétable dans
#             l'article d'une ligne.
# Aucune des neuf règles n'est interceptée par le schéma.

def _in_nested_document(invoice: UblInvoice, location) -> bool:
    """L'élément est-il placé dans un élément Invoice ou CreditNote autre que la
    racine du fichier (document placé dans une extension) ?"""
    if location is None:
        return False
    return any(
        not context.is_root and context.location is not None
        and location.path.startswith(context.location.path + "/")
        for context in _document_contexts(invoice))


def _enclosing_line_label(labels: Dict[str, str], location) -> Optional[str]:
    """Désignation de la ligne qui contient l'élément (la plus proche) ; None
    s'il n'est dans aucune ligne."""
    if location is None:
        return None
    best: Optional[str] = None
    for path in labels:
        if location.path.startswith(path + "/") and (best is None or len(path) > len(best)):
            best = path
    return labels[best] if best is not None else None


def _local(name: Optional[str]) -> str:
    """Nom sans préfixe (« cbc:IssueDate » -> « IssueDate »)."""
    return (name or "").rsplit(":", 1)[-1]


def _enumeration(items: List[str]) -> str:
    """« A », « A et B », « A, B et C »."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " et " + items[-1]


_DOCUMENT_ELEMENT_NAMES = ("ubl:Invoice", "cn:CreditNote")
_NESTED_DOCUMENT = "d'un document placé à l'intérieur de la facture"
_IN_NESTED_DOCUMENT = "dans un document placé à l'intérieur de la facture"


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
# calendrier, espaces de bord ignorés par la conversion. Pour une valeur admise
# par le schéma, ce second membre est toujours vrai ; l'assertion se ramène
# alors à « un seul nœud texte de dix caractères », c'est-à-dire AAAA-MM-JJ sans
# fuseau horaire, sans signe et sans espace.

_XS_DATE = re.compile(r"-?([0-9]{4,})-([0-9]{2})-([0-9]{2})(?:Z|[+-]([0-9]{2}):([0-9]{2}))?")
_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _castable_as_xs_date(raw: Optional[str]) -> bool:
    """« valeur castable as xs:date » : espaces XML de bord ignorés ; année d'au
    moins quatre chiffres (sans zéro de tête au-delà, jamais 0000), mois, jour
    existant dans ce mois, fuseau horaire facultatif (« Z » ou ±hh:mm, 14:00 au
    plus)."""
    matched = _XS_DATE.fullmatch((raw or "").strip(" \t\r\n"))
    if matched is None:
        return False
    year_text, month, day = matched.group(1), int(matched.group(2)), int(matched.group(3))
    year = int(year_text)
    if year == 0 or (len(year_text) > 4 and year_text[0] == "0") or not 1 <= month <= 12:
        return False
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    if not 1 <= day <= _DAYS_IN_MONTH[month - 1] + (1 if month == 2 and leap else 0):
        return False
    if matched.group(4) is not None:
        hours, minutes = int(matched.group(4)), int(matched.group(5))
        if hours > 14 or minutes > 59 or (hours == 14 and minutes != 0):
            return False
    return True


def _date_occurrences(invoice: UblInvoice) -> List[UblDateOccurrence]:
    return _determined(invoice.date_occurrences, "DATE_OCCURRENCES_UNDETERMINED")


def _scope_f001(invoice: UblInvoice) -> Scope:
    occurrences = _date_occurrences(invoice)
    if not occurrences:
        return _NOT_APPLICABLE
    if any(len(occurrence.text_nodes) > 1 for occurrence in occurrences):
        return _FRAGMENTED_TEXT
    return _EVALUATED


# (élément, parent) -> (nom de la date, terme métier) pour une date portée par
# un élément de document, une période de facturation, une livraison ou une
# référence à une facture antérieure. La période d'une ligne a ses propres
# termes (BT-134, BT-135).
_DATE_NAMES: Dict[Tuple[str, str], Tuple[str, str]] = {
    ("cbc:IssueDate", "document"): ("date d'émission", "BT-2"),
    ("cbc:DueDate", "document"): ("date d'échéance", "BT-9"),
    ("cbc:TaxPointDate", "document"): ("date d'exigibilité de la TVA", "BT-7"),
    ("cbc:StartDate", "cac:InvoicePeriod"): ("date de début de la période de facturation", "BT-73"),
    ("cbc:EndDate", "cac:InvoicePeriod"): ("date de fin de la période de facturation", "BT-74"),
    ("cbc:ActualDeliveryDate", "cac:Delivery"): ("date de livraison", "BT-72"),
    ("cbc:IssueDate", "cac:InvoiceDocumentReference"): ("date d'émission de la facture antérieure", "BT-26"),
}
_LINE_PERIOD_TERMS = {"cbc:StartDate": "BT-134", "cbc:EndDate": "BT-135"}


def _date_designation(invoice: UblInvoice, occurrence: UblDateOccurrence,
                      labels: Dict[str, str]) -> Tuple[str, str, str]:
    """(désignation en tête de phrase, nom du champ, terme métier) d'une date."""
    element, parent, grandparent = occurrence.element, occurrence.parent, occurrence.grandparent
    nested = f" {_NESTED_DOCUMENT}" if _in_nested_document(invoice, occurrence.location) else ""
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


def check_peppol_f001(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-F001 (ligne 851), contexte ligne 850 (chaque élément de
    date visé, où qu'il soit) : la date est écrite en dix caractères,
    AAAA-MM-JJ (texte de l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_f001(invoice)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for occurrence in _date_occurrences(invoice):
        text = occurrence.text_nodes[0] if occurrence.text_nodes else ""
        if len(text) == 10 and _castable_as_xs_date(occurrence.raw_text):
            continue
        designation, field_name, term = _date_designation(invoice, occurrence, labels)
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
            xpath=_path(occurrence.location, "/ubl:Invoice//" + occurrence.element),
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
# Recouvrement avec les règles EN 16931 : un élément vide que l'une d'elles
# exige non vide (devise, numéro, identifiant de ligne…) donne deux messages —
# celui de la règle EN 16931 dit que la donnée n'est pas renseignée, celui-ci
# dit que l'élément est présent mais vide. Ce sont deux assertions officielles
# distinctes, toutes deux fausses.

def _empty_elements(invoice: UblInvoice) -> List[UblEmptyElement]:
    return _determined(invoice.empty_elements, "EMPTY_ELEMENTS_UNDETERMINED")


def _scope_r008(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _empty_elements(invoice) else _NOT_APPLICABLE


# Libellés métier des éléments que le projet sait nommer :
# (élément, parent, grand-parent ou None) -> (désignation, accord, terme métier,
# nom du champ). « {doc} » : « de la facture » ou sa variante pour un document
# placé dans la facture ; « {ligne} » : « de la ligne de facture n° 2 » lorsque
# l'élément est dans une ligne. Accord : m, f, mp (masculin pluriel), fp.
_EMPTY_LABELS: Dict[Tuple[str, str, Optional[str]], Tuple[str, str, str, str]] = {
    ("cbc:ID", "ubl:Invoice", None): ("le numéro {doc}", "m", "BT-1", "Numéro de la facture"),
    ("cbc:InvoiceTypeCode", "ubl:Invoice", None): ("le code de type {doc}", "m", "BT-3", "Code de type de la facture"),
    ("cbc:DocumentCurrencyCode", "ubl:Invoice", None): ("la devise {doc}", "f", "BT-5", "Devise de la facture"),
    ("cbc:TaxCurrencyCode", "ubl:Invoice", None): (
        "la devise de comptabilisation de la TVA", "f", "BT-6", "Devise de comptabilisation de la TVA"),
    ("cbc:BuyerReference", "ubl:Invoice", None): (
        "la référence de l'acheteur", "f", "BT-10", "Référence de l'acheteur"),
    ("cbc:AccountingCost", "ubl:Invoice", None): (
        "la référence comptable de l'acheteur", "f", "BT-19", "Référence comptable de l'acheteur"),
    ("cbc:Note", "ubl:Invoice", None): ("une note {doc}", "f", "BT-22", "Note de la facture"),
    ("cbc:ID", "cac:OrderReference", None): (
        "la référence du bon de commande", "f", "BT-13", "Référence du bon de commande"),
    ("cac:AccountingSupplierParty", "ubl:Invoice", None): (
        "le bloc d'informations sur le vendeur", "m", "BG-4", "Informations sur le vendeur"),
    ("cac:Party", "cac:AccountingSupplierParty", None): (
        "le bloc d'informations sur le vendeur", "m", "BG-4", "Informations sur le vendeur"),
    ("cac:AccountingCustomerParty", "ubl:Invoice", None): (
        "le bloc d'informations sur l'acheteur", "m", "BG-7", "Informations sur l'acheteur"),
    ("cac:Party", "cac:AccountingCustomerParty", None): (
        "le bloc d'informations sur l'acheteur", "m", "BG-7", "Informations sur l'acheteur"),
    ("cbc:EndpointID", "cac:Party", "cac:AccountingSupplierParty"): (
        "l'adresse électronique du vendeur", "f", "BT-34", "Adresse électronique du vendeur"),
    ("cbc:EndpointID", "cac:Party", "cac:AccountingCustomerParty"): (
        "l'adresse électronique de l'acheteur", "f", "BT-49", "Adresse électronique de l'acheteur"),
    ("cac:Delivery", "ubl:Invoice", None): (
        "le bloc d'informations de livraison", "m", "BG-13", "Informations de livraison"),
    ("cac:InvoicePeriod", "ubl:Invoice", None): ("la période de facturation", "f", "BG-14", "Période de facturation"),
    ("cac:PaymentTerms", "ubl:Invoice", None): (
        "le bloc des conditions de paiement", "m", "BT-20", "Conditions de paiement"),
    ("cbc:Note", "cac:PaymentTerms", None): ("les conditions de paiement", "fp", "BT-20", "Conditions de paiement"),
    ("cbc:PaymentID", "cac:PaymentMeans", None): (
        "la référence de paiement", "f", "BT-83", "Référence de paiement"),
    ("cbc:ID", "cac:InvoiceLine", None): ("l'identifiant{ligne}", "m", "BT-126", "Identifiant de ligne"),
    ("cbc:Note", "cac:InvoiceLine", None): ("la note{ligne}", "f", "BT-127", "Note de la ligne"),
    ("cbc:Name", "cac:Item", None): ("le nom de l'article{ligne}", "m", "BT-153", "Nom de l'article"),
    ("cbc:Description", "cac:Item", None): (
        "la description de l'article{ligne}", "f", "BT-154", "Description de l'article"),
}
_EMPTY_STATE = {"m": "est présent mais vide", "f": "est présente mais vide",
                "mp": "sont présents mais vides", "fp": "sont présentes mais vides"}
_ONLY_SPACES = "que des espaces ou des retours à la ligne"


def _empty_designation(invoice: UblInvoice, element: UblEmptyElement,
                       labels: Dict[str, str]) -> Tuple[str, str, str, str]:
    """(désignation en tête de phrase, accord, terme métier, nom du champ) d'un
    élément vide : son libellé métier lorsque le projet en a un, sinon le nom de
    sa balise, entre guillemets, et l'élément qui la contient."""
    nested = _in_nested_document(invoice, element.location)
    line = _enclosing_line_label(labels, element.location)
    entry = (_EMPTY_LABELS.get((element.element, element.parent or "", element.grandparent))
             or _EMPTY_LABELS.get((element.element, element.parent or "", None)))
    if entry is not None:
        noun, agreement, term, field_name = entry
        designation = noun.format(doc=_NESTED_DOCUMENT if nested else _ROOT_WORDING.de_document,
                                  ligne=f" de la {line}" if line else "")
        # Document placé dans la facture : dit par le libellé lui-même (« {doc} »), ou par la désignation de
        # la ligne (« ligne de facture placée à l'intérieur d'un autre élément ») ; sinon, ajouté ici.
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


def check_peppol_r008(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R008 (ligne 241), contexte ligne 240 (tout élément sans
    enfant élément et sans contenu) :
        false()
    Une violation par élément vide, attributs ignorés (portée et lecture :
    commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for element in _empty_elements(invoice):
        designation, agreement, term, field_name = _empty_designation(invoice, element, labels)
        if element.raw_text:
            constat = ("ne contiennent " if agreement.endswith("p") else "ne contient ") + _ONLY_SPACES
        else:
            constat = _EMPTY_STATE[agreement]
        errors.append(_violation(
            "PEPPOL-EN16931-R008", bt=term, field_name=field_name,
            xpath=_path(element.location, "/ubl:Invoice//" + element.element), line=_line(element.location),
            values={"element": designation, "constat": constat},
        ))
    return errors


# ------------------------------------------------------------
# Notes du document — PEPPOL-EN16931-R002
# ------------------------------------------------------------
# Assertion (ligne 267), contexte ligne 264 (chaque élément Invoice ou
# CreditNote du fichier) :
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

def _country_codes(invoice: UblInvoice) -> Tuple[List[str], List[str]]:
    return (_determined(invoice.supplier_country_codes, "SUPPLIER_COUNTRY_CODES_UNDETERMINED"),
            _determined(invoice.customer_country_codes, "CUSTOMER_COUNTRY_CODES_UNDETERMINED"))


def _is_germany(codes: List[str]) -> bool:
    return (_normalize_space(codes[0]) if codes else "").upper() == "DE"


def _scope_r002(invoice: UblInvoice) -> Scope:
    contexts = _document_contexts(invoice)
    supplier, customer = _country_codes(invoice)
    if not contexts:
        return _NOT_APPLICABLE
    several_notes = any(len(context.note_locations) > 1 for context in contexts)
    if several_notes and (len(supplier) > 1 or len(customer) > 1):
        return _MULTIPLE_VALUES
    return _EVALUATED


def _shown_country(codes: List[str]) -> str:
    return (_normalize_space(codes[0]) if codes else "") or "non indiqué"


def check_peppol_r002(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R002 (ligne 267), contexte ligne 264 : au plus une note
    par élément de document, sauf si le vendeur et l'acheteur sont tous deux
    établis en Allemagne (texte de l'assertion et variables : commentaire
    ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_r002(invoice)[0] != SCOPE_EVALUATED:
        return []
    supplier, customer = _country_codes(invoice)
    if _is_germany(supplier) and _is_germany(customer):
        return []
    countries = f"pays du vendeur : {_shown_country(supplier)}, pays de l'acheteur : {_shown_country(customer)}"
    errors: List[RuleError] = []
    for context in _document_contexts(invoice):
        count = len(context.note_locations)
        if count <= 1:
            continue
        second = context.note_locations[1]
        errors.append(_violation(
            "PEPPOL-EN16931-R002", bt="BT-22", field_name="Note de la facture",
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
# Aucune conversion : les deux règles sont toujours évaluables.

def _scope_lot3_lines(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _line_contexts(invoice) else _NOT_APPLICABLE


def _line_base_path(line: UblLineContext) -> str:
    return _path(line.location, "/ubl:Invoice//" + line.element)


def check_peppol_r100(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R100 (ligne 357), contexte ligne 318 :
        (count(cac:DocumentReference) <= 1)
    Au plus une référence de document par ligne."""
    invoice = _require_invoice(model)
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for line in _line_contexts(invoice):
        count = len(line.document_references)
        if count <= 1:
            continue
        second = line.document_references[1].location
        errors.append(_violation(
            "PEPPOL-EN16931-R100", bt="BT-128", field_name="Référence de document de la ligne",
            xpath=_path(second, _line_base_path(line) + "/cac:DocumentReference"),
            line=_line(second) if second is not None else _line(line.location),
            values={"ligne": _line_label(labels, line.location, line.element), "count": count},
            received=str(count), expected="1",
        ))
    return errors


def check_peppol_r101(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-R101 (ligne 358), contexte ligne 318 :
        (not(cac:DocumentReference) or (cac:DocumentReference/cbc:DocumentTypeCode='130'))
    Une référence de document portée par une ligne désigne l'objet facturé :
    code de type « 130 », au caractère près (lecture : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for line in _line_contexts(invoice):
        references = line.document_references
        codes = [code for reference in references for code in reference.type_codes]
        if not references or "130" in codes:
            continue
        label = _line_label(labels, line.location, line.element)
        shown = list(dict.fromkeys(f"« {_normalize_space(code)} »" for code in codes if _normalize_space(code)))
        if "« 130 »" in shown:
            # Même code aux espaces près : la comparaison officielle porte sur le texte exact.
            variant, values = "ecriture", {"ligne": label}
        else:
            variant = None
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
        if variant:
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
# Décimales des montants — UBL-DT-01 (source CEN, ligne 370)
# ------------------------------------------------------------
# Règle de contexte (ligne 369 du fichier CEN) :
#   //*[ends-with(name(), 'Amount') and not(ends-with(name(),'PriceAmount'))
#       and not(ancestor::cac:Price/cac:AllowanceCharge)]
# Tout élément du fichier dont le nom se termine par « Amount » — pas seulement
# les treize noms de la règle Peppol des devises —, sauf ceux dont le nom se
# termine par « PriceAmount » (le prix unitaire) et sauf ceux qu'un cac:Price
# porteur d'un cac:AllowanceCharge contient (remise sur le prix : montant et
# prix brut). Le parser relève ces éléments (`amount_named_elements`).
# Assertion (ligne 370) :
#   string-length(substring-after(.,'.'))<=2
# Appliquée à la valeur textuelle entière de l'élément, TELLE QU'ÉCRITE : au
# plus deux caractères après le premier point. Un montant sans point, ou
# terminé par un point, satisfait l'assertion. Des espaces ou un retour à la
# ligne placés après la valeur comptent comme des caractères : « 240.00 » suivi
# d'une espace viole la règle (le schéma admet ces espaces). Un commentaire
# placé dans l'élément ne fait pas partie de la valeur. Aucune conversion : la
# règle est toujours évaluable.

def _amount_named_elements(invoice: UblInvoice) -> List[UblAmountOccurrence]:
    return _determined(invoice.amount_named_elements, "AMOUNT_NAMED_ELEMENTS_UNDETERMINED")


def _scope_dt_01(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _amount_named_elements(invoice) else _NOT_APPLICABLE


def _after_point(value: str) -> str:
    """substring-after(valeur, '.') : ce qui suit le premier point ; '' sans point."""
    return value.split(".", 1)[1] if "." in value else ""


# Terme métier d'un montant : (élément, parent ou None) -> terme.
_AMOUNT_TERMS: Dict[Tuple[str, Optional[str]], str] = {
    ("cbc:TaxAmount", "cac:TaxSubtotal"): "BT-117",
    ("cbc:TaxableAmount", None): "BT-116",
    ("cbc:LineExtensionAmount", "cac:LegalMonetaryTotal"): "BT-106",
    ("cbc:LineExtensionAmount", None): "BT-131",
    ("cbc:TaxExclusiveAmount", None): "BT-109",
    ("cbc:TaxInclusiveAmount", None): "BT-112",
    ("cbc:AllowanceTotalAmount", None): "BT-107",
    ("cbc:ChargeTotalAmount", None): "BT-108",
    ("cbc:PrepaidAmount", None): "BT-113",
    ("cbc:PayableRoundingAmount", None): "BT-114",
    ("cbc:PayableAmount", None): "BT-115",
}


# Montant et montant de base d'une remise ou d'une charge : termes de la remise
# et de la charge, au niveau du document puis de la ligne (l'indicateur n'est
# pas lu ici : les deux termes sont publiés).
_ALLOWANCE_CHARGE_AMOUNT_TERMS = {
    "cbc:Amount": ("BT-92/BT-99", "BT-136/BT-141"),
    "cbc:BaseAmount": ("BT-93/BT-100", "BT-137/BT-142"),
}


def _amount_term(amount: UblAmountOccurrence) -> str:
    """Terme métier du montant lorsqu'il est connu ; '' sinon."""
    if amount.element == "cbc:TaxAmount" and amount.parent == "cac:TaxTotal":
        return "BT-110" if amount.parent_has_tax_subtotal else "BT-111"
    if amount.parent == "cac:AllowanceCharge" and amount.element in _ALLOWANCE_CHARGE_AMOUNT_TERMS:
        path = amount.location.path if amount.location is not None else ""
        in_line = "/cac:InvoiceLine" in path or "/cac:CreditNoteLine" in path
        return _ALLOWANCE_CHARGE_AMOUNT_TERMS[amount.element][1 if in_line else 0]
    return _AMOUNT_TERMS.get((amount.element, amount.parent)) or _AMOUNT_TERMS.get((amount.element, None), "")


def _named_amount_label(amount: UblAmountOccurrence) -> Tuple[str, str, bool]:
    """(désignation en tête de phrase, nom du champ, féminin) : celle des
    montants connus du projet ; pour tout autre élément de montant, le nom de
    sa balise, entre guillemets."""
    if (amount.element, amount.parent) in _AMOUNT_LABELS or (amount.element, None) in _AMOUNT_LABELS:
        return _amount_label(amount)
    return f"Le montant « {_local(amount.element)} »", "Montant", False


def check_ubl_dt_01(model: object) -> List[RuleError]:
    """UBL-DT-01 (fichier CEN, ligne 370), contexte ligne 369 (tout élément de
    montant visé, où qu'il soit) :
        string-length(substring-after(.,'.'))<=2
    Au plus deux caractères après le point, dans la valeur telle qu'écrite
    (contexte et lecture : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for amount in _amount_named_elements(invoice):
        after = _after_point(amount.raw_text)
        if len(after) <= 2:
            continue
        designation, field_name, feminine = _named_amount_label(amount)
        decimals = after.rstrip()
        values = {"montant": designation, "observed": _money(amount)}
        if len(decimals) <= 2:
            # Deux décimales au plus, suivies d'espaces (espace insécable
            # comprise) : ce sont eux que l'assertion compte.
            variant = "espaces"
            values["constat"] = "est suivie" if feminine else "est suivi"
        else:
            variant = None
            values["count"] = len(decimals)
        errors.append(_violation(
            "UBL-DT-01", bt=_amount_term(amount), field_name=field_name,
            xpath=_path(amount.location, "/ubl:Invoice//" + amount.element), line=_line(amount.location),
            # Valeur reçue : telle qu'écrite lorsque ce sont les espaces qui suivent le montant qui comptent.
            variant=variant, values=values,
            received=amount.raw_text if variant else _shown_value(amount.raw_text),
        ))
    return errors


# ------------------------------------------------------------
# Identifiants de TVA des parties — UBL-SR-12, UBL-SR-18 (source CEN)
# ------------------------------------------------------------
# Assertions de la règle de contexte « /ubl:Invoice | /cn:CreditNote » (ligne
# 388 du fichier CEN) — la RACINE du fichier seulement (chemin absolu) :
#   UBL-SR-12 (ligne 1097)
#     (count(cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme
#            [cac:TaxScheme/upper-case(cbc:ID)='VAT']/cbc:CompanyID) <= 1)
#   UBL-SR-18 (ligne 1103)
#     (count(cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme
#            [cac:TaxScheme/upper-case(cbc:ID)='VAT']/cbc:CompanyID) <= 1)
# Dénombrement des cbc:CompanyID (un élément vide compte) portés par les
# cac:PartyTaxScheme de la partie dont le régime de taxe vaut « VAT » :
# comparaison générale, sur la valeur textuelle entière de cac:TaxScheme/cbc:ID
# mise en majuscules, SANS normalisation des espaces (« vat » convient, « VAT »
# précédé d'une espace ne convient pas ; sans cbc:ID, upper-case(()) vaut '').
# NON ÉVALUABLE (impossible après le schéma) : un cac:TaxScheme porte plusieurs
# cbc:ID — upper-case reçoit une séquence de plus d'un élément, erreur de type.

def _vat_company_ids(schemes: List[UblPartyTaxSchemeValues]) -> List[Tuple[str, UblPartyTaxSchemeValues]]:
    """(valeur, enregistrement fiscal) pour chaque cbc:CompanyID d'un
    cac:PartyTaxScheme dont le régime de taxe vaut « VAT »."""
    found: List[Tuple[str, UblPartyTaxSchemeValues]] = []
    for scheme in schemes:
        if any(len(identifiers) > 1 for identifiers in scheme.tax_scheme_ids):
            raise _NotEvaluable(MOTIF_MULTIPLE_VALUES)
        if any((identifiers[0] if identifiers else "").upper() == "VAT" for identifiers in scheme.tax_scheme_ids):
            found.extend((company_id, scheme) for company_id in scheme.company_ids)
    return found


def _supplier_tax_schemes(invoice: UblInvoice) -> List[UblPartyTaxSchemeValues]:
    return _determined(invoice.root_supplier_tax_schemes, "ROOT_SUPPLIER_TAX_SCHEMES_UNDETERMINED")


def _customer_tax_schemes(invoice: UblInvoice) -> List[UblPartyTaxSchemeValues]:
    return _determined(invoice.root_customer_tax_schemes, "ROOT_CUSTOMER_TAX_SCHEMES_UNDETERMINED")


def _scope_vat_identifiers(schemes: List[UblPartyTaxSchemeValues]) -> Scope:
    try:
        _vat_company_ids(schemes)
    except _NotEvaluable as obstacle:
        return (SCOPE_NOT_EVALUABLE, obstacle.motif)
    return _EVALUATED


def _scope_sr_12(invoice: UblInvoice) -> Scope:
    return _scope_vat_identifiers(_supplier_tax_schemes(invoice))


def _scope_sr_18(invoice: UblInvoice) -> Scope:
    return _scope_vat_identifiers(_customer_tax_schemes(invoice))


def _check_vat_identifiers(rule_id: str, bt: str, field_name: str, default_path: str,
                           schemes: List[UblPartyTaxSchemeValues]) -> List[RuleError]:
    if _scope_vat_identifiers(schemes)[0] != SCOPE_EVALUATED:
        return []
    identifiers = _vat_company_ids(schemes)
    if len(identifiers) <= 1:
        return []
    shown = [f"« {_normalize_space(value)} »" if _normalize_space(value) else "un identifiant sans valeur"
             for value, _scheme in identifiers]
    second = identifiers[1][1].location
    return [_violation(
        rule_id, bt=bt, field_name=field_name,
        xpath=_path(second, default_path) + "/cbc:CompanyID", line=_line(second),
        values={"count": len(identifiers), "identifiants": _enumeration(shown)},
        received=str(len(identifiers)), expected="1",
    )]


def check_ubl_sr_12(model: object) -> List[RuleError]:
    """UBL-SR-12 (fichier CEN, ligne 1097), contexte ligne 388 (racine) : au
    plus un identifiant de TVA du vendeur (BT-31) — texte de l'assertion et
    lecture : commentaire ci-dessus."""
    invoice = _require_invoice(model)
    return _check_vat_identifiers(
        "UBL-SR-12", "BT-31", "Identifiant de TVA du vendeur",
        "/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme", _supplier_tax_schemes(invoice))


def check_ubl_sr_18(model: object) -> List[RuleError]:
    """UBL-SR-18 (fichier CEN, ligne 1103), contexte ligne 388 (racine) : au
    plus un identifiant de TVA de l'acheteur (BT-48)."""
    invoice = _require_invoice(model)
    return _check_vat_identifiers(
        "UBL-SR-18", "BT-48", "Identifiant de TVA de l'acheteur",
        "/ubl:Invoice/cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme", _customer_tax_schemes(invoice))


# ------------------------------------------------------------
# Catégorie de TVA de l'article d'une ligne — UBL-SR-48 (source CEN)
# ------------------------------------------------------------
# Assertion (ligne 1122 du fichier CEN) de la règle de contexte
# « cac:InvoiceLine | cac:CreditNoteLine » (ligne 1117 : toute ligne du
# fichier) :
#   count(cac:Item/cac:ClassifiedTaxCategory) = 1
# Dénombrement exact : l'article de la ligne porte une catégorie de TVA, et une
# seule. Toujours évaluable.
# Recouvrement avec les règles EN 16931 livrées : aucune ne signale une ligne
# sans catégorie ou à deux catégories. Lorsque la ligne privée de catégorie
# était la seule de sa catégorie, BR-S-01 et BR-S-08 signalent en outre la
# ventilation de TVA restée sans origine : ce sont des conséquences, dites
# autrement ; cette règle est la seule à nommer la ligne en cause.

def check_ubl_sr_48(model: object) -> List[RuleError]:
    """UBL-SR-48 (fichier CEN, ligne 1122), contexte ligne 1117 :
        count(cac:Item/cac:ClassifiedTaxCategory) = 1
    L'article de chaque ligne porte exactement une catégorie de TVA."""
    invoice = _require_invoice(model)
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for line in _line_contexts(invoice):
        categories = line.classified_tax_category_locations
        count = len(categories)
        if count == 1:
            continue
        # Emplacement publié : la catégorie en surnombre ; sans catégorie, l'article qui devrait la porter.
        second = categories[1] if count > 1 else None
        item = line.item_locations[0] if line.item_locations else line.location
        errors.append(_violation(
            "UBL-SR-48", bt="BT-151", field_name="Catégorie de TVA de l'article",
            xpath=_path(second, _line_base_path(line) + "/cac:Item/cac:ClassifiedTaxCategory"),
            line=_line(second) if second is not None else _line(item),
            variant="aucune" if count == 0 else "plusieurs",
            values={"ligne": _line_label(labels, line.location, line.element), "count": count},
            received=str(count), expected="1",
        ))
    return errors


# ============================================================
# LOT 4 — listes de codes
# ============================================================
# Cinq règles, dans l'ordre d'exécution :
#   PEPPOL-EN16931-CL002 (code de motif d'une remise),
#   PEPPOL-EN16931-CL003 (code de motif d'une charge),
#   PEPPOL-EN16931-CL006 (code de la date d'exigibilité de la TVA),
#   PEPPOL-EN16931-P0112 (codes de type de facture 326 et 384),
#   PEPPOL-EN16931-CL001 (type de fichier d'une pièce jointe).
#
# Licence et provenance des listes. La licence de redistribution des artefacts
# Peppol n'est établie par aucune pièce du projet : AUCUNE liste de codes n'est
# recopiée depuis PEPPOL-EN16931-UBL.sch. Les quatre règles de liste livrées
# lisent leur liste dans une variable de ce fichier ($UNCL5189, ligne 809 ;
# $UNCL7161, ligne 810 ; $UNCL2005, ligne 808 ; $MIMECODE, ligne 807) dont le
# contenu est, code pour code, le même ensemble que la liste d'une assertion des
# artefacts de validation CEN EN 16931, version 1.3.16 (licence EUPL 1.2,
# jointe au dépôt) : c'est la liste CEN qui est recopiée ci-dessous, depuis
# EN16931-UBL-validation-preprocessed.sch (pattern « Codesmodel », lignes 1148
# à 1217 ; SHA-256
# 268d4f7a2688676695e6c69cba6fba69a6802604fee12cb544a6b30ff09555a3), avec sa
# ligne. L'égalité des ensembles est prouvée par les tests (empreinte de chaque
# ensemble, relecture du fichier CEN et, sur un poste qui détient le fichier
# Peppol, relecture de la variable).
#   variable Peppol   assertion CEN (ligne de l'assertion ; ligne de sa règle de contexte)
#   $UNCL5189         BR-CL-19 (l.1193 ; l.1192)
#   $UNCL7161         BR-CL-20 (l.1196 ; l.1195)
#   $UNCL2005         BR-CL-06 (l.1162 ; l.1161)
#   $MIMECODE         BR-CL-24 (l.1209 ; l.1208)
# Test des trois premières assertions CEN (même forme pour les trois) :
#   ((not(contains(normalize-space(.), ' '))
#     and contains(' <liste> ', concat(' ', normalize-space(.), ' '))))
# Test de BR-CL-24 : six égalités « @mimeCode = '<valeur>' » réunies par « or ».
# L'édition des listes UNTDID correspondantes n'est pas établie par ces
# artefacts (réserve R-CL du référentiel) : les règles vérifient l'appartenance
# à la liste de l'assertion 1.3.16, rien de plus.
#
# Règles de listes de codes retenues SANS livraison (WITHHELD_CODE_LIST_RULES) :
# leur liste n'existe que dans l'artefact Peppol — aucune assertion CEN ne porte
# le même ensemble de codes. Elles ne sont ni écrites, ni liées, ni exécutées,
# ni comptées ; leurs codes ne figurent nulle part dans le dépôt. Une décision
# de la responsable est attendue.
#
# Les règles CEN BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24 elles-mêmes ne sont
# PAS livrées (ni ici, ni dans EN16931_CORE_INVOICE) : seules leurs listes sont
# reprises. Leurs tests diffèrent de ceux de Peppol (valeur textuelle entière,
# code contenant un espace refusé, indicateur comparé comme un booléen) ; ce
# sont les assertions Peppol qui sont réimplémentées ici, à la lettre.
#
# Pattern des listes de codes (lignes 804 à 882 du fichier source). Règles de
# ce pattern, dans l'ordre (un nœud n'est traité que par la PREMIÈRE règle dont
# le contexte lui correspond) :
#   l.813  cbc:EmbeddedDocumentBinaryObject[@mimeCode]                                  (CL001)
#   l.818  cac:AllowanceCharge[cbc:ChargeIndicator = 'false']/cbc:AllowanceChargeReasonCode   (CL002)
#   l.823  cac:AllowanceCharge[cbc:ChargeIndicator = 'true']/cbc:AllowanceChargeReasonCode    (CL003)
#   l.828  cac:InvoicePeriod/cbc:DescriptionCode                                        (CL006)
#   l.833  éléments de montant                                                          (CL007, non livrée)
#   l.838  cbc:InvoiceTypeCode                                                          (P0100, non livrée ; P0112)
#   l.845  cbc:CreditNoteTypeCode                                                       (avoir)
#   l.850  éléments de date                                                             (F001, lot 3)
#   l.853  cbc:EndpointID[@schemeID]                                                    (CL008, non livrée)
#   l.858 à l.879  cac:TaxCategory[…]                                                   (non livrées)
# Seuls les contextes des lignes 818 et 823 peuvent désigner le même nœud : le
# code de motif d'un cac:AllowanceCharge qui porterait à la fois un indicateur
# « false » et un indicateur « true » (deux cbc:ChargeIndicator, refusé par le
# schéma) est capté par la règle 818 et n'atteint pas la règle 823. Aucun autre
# contexte du lot ne perd de nœud.
#
# Les cinq contextes sont des chemins relatifs : l'élément est visé où qu'il
# soit dans le fichier ; lorsqu'un chemin a deux niveaux, le parent est imposé
# (le code de motif est un enfant direct d'un cac:AllowanceCharge, le code de
# description un enfant direct d'un cac:InvoicePeriod), jamais le grand-parent.
# Dans une facture conforme au schéma UBL 2.1, un cac:AllowanceCharge peut
# figurer à la racine, dans une ligne, dans un prix, dans des conditions de
# livraison (cac:DeliveryTerms), dans une ligne de référence de facturation… ;
# un cac:InvoicePeriod à la racine et dans une ligne ; un
# cbc:EmbeddedDocumentBinaryObject dans le cac:Attachment de toute référence de
# document ; un cbc:InvoiceTypeCode à la racine seulement — et chacun, comme
# tout élément UBL, à l'intérieur d'une extension.
#
# Ce que le schéma garantit, et ce qu'il laisse passer (vérifié sur
# schemas/oasis_ubl_2_1/ et par des documents conformes au schéma — fixtures du
# lot) :
#   - cbc:AllowanceChargeReasonCode, cbc:DescriptionCode et cbc:InvoiceTypeCode
#     sont des codes de texte libre : toute valeur est admise, vide comprise ;
#     l'attribut mimeCode est obligatoire et de texte libre. Le schéma ne
#     contraint aucune de ces valeurs : aucune des cinq règles n'est interceptée
#     par le schéma ;
#   - un cac:AllowanceCharge porte exactement un cbc:ChargeIndicator
#     (xs:boolean : « true », « false », « 1 », « 0 », espaces de bord admis) et
#     au plus un code de motif ; un cac:InvoicePeriod peut porter plusieurs
#     cbc:DescriptionCode — chacun est un contexte ;
#   - un commentaire placé dans un code passe le schéma, qui lit la valeur
#     entière.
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
# Recouvrements :
#   - un code vide est aussi signalé par PEPPOL-EN16931-R008 (élément présent
#     mais vide) : celle-ci constate l'élément vide, la règle de liste dit que
#     le code attendu appartient à une liste — deux assertions distinctes,
#     toutes deux fausses, deux phrases différentes ;
#   - BR-33 et BR-38 (règles EN 16931 livrées : motif ou code de motif d'une
#     remise, d'une charge de niveau document) sont des tests d'existence : un
#     code hors liste les satisfait ; aucune phrase ne se répète ;
#   - aucune règle EN 16931 livrée ou prévue pour ce profil ne contrôle ces
#     quatre listes (BR-CL-19, BR-CL-20, BR-CL-06 et BR-CL-24 ne figurent pas
#     parmi les règles retenues) : aucun double message.

# Identifiants des listes (même forme que ceux de l'avoir : artefact, version,
# assertion CEN, liste) — déclarés dans `code_list_refs` du ruleset.
CODE_LIST_BR_CL_19_ID = "EN16931_1_3_16_BR_CL_19_UNCL5189"
CODE_LIST_BR_CL_20_ID = "EN16931_1_3_16_BR_CL_20_UNCL7161"
CODE_LIST_BR_CL_06_ID = "EN16931_1_3_16_BR_CL_06_UNCL2005"
CODE_LIST_BR_CL_24_ID = "EN16931_1_3_16_BR_CL_24_MIME"

# Valeurs recopiées à l'identique des assertions BR-CL-19, BR-CL-20, BR-CL-06 et
# BR-CL-24 des artefacts CEN 1.3.16 (EN16931-UBL-validation-preprocessed.sch,
# EUPL 1.2), dans l'ordre de l'assertion.
# BR-CL-19 (ligne 1193, contexte ligne 1192) — motifs de remise, 19 codes.
CODE_LIST_BR_CL_19: frozenset = frozenset(
    "41 42 60 62 63 64 65 66 67 68 70 71 88 95 100 102 103 104 105".split(" ")
)
# BR-CL-20 (ligne 1196, contexte ligne 1195) — motifs de charge, 178 codes.
CODE_LIST_BR_CL_20: frozenset = frozenset(
    "AA AAA AAC AAD AAE AAF AAH AAI AAS AAT AAV AAY AAZ ABA ABB ABC ABD ABF ABK ABL ABN ABR ABS ABT "
    "ABU ACF ACG ACH ACI ACJ ACK ACL ACM ACS ADC ADE ADJ ADK ADL ADM ADN ADO ADP ADQ ADR ADT ADW ADY "
    "ADZ AEA AEB AEC AED AEF AEH AEI AEJ AEK AEL AEM AEN AEO AEP AES AET AEU AEV AEW AEX AEY AEZ AJ "
    "AU CA CAB CAD CAE CAF CAI CAJ CAK CAL CAM CAN CAO CAP CAQ CAR CAS CAT CAU CAV CAW CAX CAY CAZ CD "
    "CG CS CT DAB DAD DAC DAF DAG DAH DAI DAJ DAK DAL DAM DAN DAO DAP DAQ DL EG EP ER FAA FAB FAC FC "
    "FH FI GAA HAA HD HH IAA IAB ID IF IR IS KO L1 LA LAA LAB LF MAE MI ML NAA OA PA PAA PC PL PRV "
    "RAB RAC RAD RAF RE RF RH RV SA SAA SAD SAE SAI SG SH SM SU TAB TAC TT TV V1 V2 WH XAA YY ZZZ".split(" ")
)
# BR-CL-06 (ligne 1162, contexte ligne 1161) — date d'exigibilité de la TVA, 3 codes.
CODE_LIST_BR_CL_06: frozenset = frozenset(
    "3 35 432".split(" ")
)
# BR-CL-24 (ligne 1209, contexte ligne 1208) — types de fichier d'une pièce jointe, 6 valeurs.
CODE_LIST_BR_CL_24: frozenset = frozenset((
    "application/pdf",
    "image/png",
    "image/jpeg",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.oasis.opendocument.spreadsheet",
))

# Listes de codes réellement exécutées par ce module (identifiant -> valeurs),
# dans l'ordre des règles qui les lisent.
CODE_LISTS = {
    CODE_LIST_BR_CL_19_ID: CODE_LIST_BR_CL_19,
    CODE_LIST_BR_CL_20_ID: CODE_LIST_BR_CL_20,
    CODE_LIST_BR_CL_06_ID: CODE_LIST_BR_CL_06,
    CODE_LIST_BR_CL_24_ID: CODE_LIST_BR_CL_24,
}

# Règles officielles de listes de codes retenues sans livraison (liste fermée),
# et leur motif : la liste de chacune n'existe que dans l'artefact Peppol, dont
# la licence de redistribution n'est pas établie. Elles restent NOT_IMPLEMENTED.
WITHHELD_CODE_LIST_RULES: tuple[str, ...] = (
    "PEPPOL-EN16931-CL007", "PEPPOL-EN16931-CL008", "PEPPOL-EN16931-P0100",
)
WITHHELD_CODE_LIST_MOTIF = "LISTE_PROPRE_A_L_ARTEFACT_PEPPOL_LICENCE_DE_REDISTRIBUTION_NON_ETABLIE"


def _first_text_node(text_nodes: List[str]) -> str:
    """normalize-space(text()) pour zéro ou un nœud texte : '' sans nœud."""
    return _normalize_space(text_nodes[0]) if text_nodes else ""


def _scope_listed_codes(occurrences) -> Scope:
    """Portée d'une règle « normalize-space(text()) = $code » : NON APPLICABLE
    sans élément de son contexte ; NON ÉVALUABLE dès qu'un élément du contexte
    porte plusieurs nœuds texte."""
    if not occurrences:
        return _NOT_APPLICABLE
    if any(len(occurrence.text_nodes) > 1 for occurrence in occurrences):
        return _FRAGMENTED_TEXT
    return _EVALUATED


_CASE_GAP = "majuscules et minuscules sont distinguées"
_SPACING_GAP = "une espace insécable ou un autre caractère d'espacement l'accompagne"
_ATTRIBUTE_SPACING_GAP = "un caractère d'espacement l'accompagne"
_NO_VALUE = "sans valeur"


def _near_code(value: str, code_list: frozenset) -> Optional[Tuple[str, bool]]:
    """Code de la liste dont `value`, qui n'y figure pas, ne diffère que par
    l'écriture : (code, True) lorsqu'il n'en diffère que par des caractères
    d'espacement placés autour de lui, (code, False) lorsqu'il n'en diffère que
    par les majuscules et les minuscules ; None dans tous les autres cas. Sert
    au seul choix de la phrase : la décision de la règle n'en dépend pas."""
    core = value.strip()
    if core != value:
        return (core, True) if core in code_list else None
    matches = sorted(code for code in code_list if code.upper() == value.upper())
    return (matches[0], False) if len(matches) == 1 else None


def _code_variant(value: str, code_list: frozenset,
                  spacing_gap: str = _SPACING_GAP) -> Tuple[Optional[str], dict, Optional[str]]:
    """(variante du gabarit, valeurs de la phrase, valeur reçue publiée) pour
    un code qui ne figure pas dans la liste : variante « ecriture » lorsqu'il ne
    diffère d'un code de la liste que par l'écriture, None sinon. `code` est le
    code tel que la phrase le cite, entre guillemets — sans le caractère
    d'espacement qui l'accompagne, que la phrase signale — ou « sans valeur »
    pour un code vide ; la valeur reçue publiée est ce même code (None pour un
    code vide)."""
    if not value.strip():
        return None, {"code": _NO_VALUE}, None
    near = _near_code(value, code_list)
    if near is None:
        return None, {"code": f"« {value} »"}, value
    code, spacing = near
    shown = value.strip() if spacing else value
    return "ecriture", {"code": f"« {shown} »", "proche": code,
                        "ecart": spacing_gap if spacing else _CASE_GAP}, shown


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
#     visé par aucune des deux (PEPPOL-EN16931-R043 signale l'indicateur) ;
#   - un commentaire placé dans l'indicateur ne change pas sa valeur entière :
#     « fal<!-- -->se » désigne une remise.

def _reason_codes(invoice: UblInvoice) -> List[UblReasonCodeOccurrence]:
    return _determined(invoice.allowance_charge_reason_codes, "ALLOWANCE_CHARGE_REASON_CODES_UNDETERMINED")


def _allowance_reason_codes(invoice: UblInvoice) -> List[UblReasonCodeOccurrence]:
    """Contexte de la règle de la ligne 818 : [cbc:ChargeIndicator = 'false']."""
    return [occurrence for occurrence in _reason_codes(invoice) if "false" in occurrence.charge_indicators]


def _charge_reason_codes(invoice: UblInvoice) -> List[UblReasonCodeOccurrence]:
    """Contexte de la règle de la ligne 823 : [cbc:ChargeIndicator = 'true'],
    moins les codes déjà captés par la règle de la ligne 818."""
    return [occurrence for occurrence in _reason_codes(invoice)
            if "true" in occurrence.charge_indicators and "false" not in occurrence.charge_indicators]


def _scope_cl002(invoice: UblInvoice) -> Scope:
    return _scope_listed_codes(_allowance_reason_codes(invoice))


def _scope_cl003(invoice: UblInvoice) -> Scope:
    return _scope_listed_codes(_charge_reason_codes(invoice))


def _reason_code_holder(invoice: UblInvoice, occurrence: UblReasonCodeOccurrence, noun: str,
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
        # Même forme que la désignation du lot 2 (sans rang : la liste des
        # remises et des charges de niveau document n'a pas été remplie).
        wording = (_NESTED_ITEM_DOCUMENT if _in_nested_document(invoice, occurrence.location)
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


def _check_reason_codes(rule_id: str, invoice: UblInvoice, occurrences: List[UblReasonCodeOccurrence],
                        code_list: frozenset, noun: str, terms: Dict[str, str]) -> List[RuleError]:
    if _scope_listed_codes(occurrences)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(invoice)
    items = invoice.allowance_charge_contexts or []
    designated = {
        item.location.path: designation.label
        for item, designation in zip(items, _item_designations(invoice, items)) if item.location is not None}
    errors: List[RuleError] = []
    for occurrence in occurrences:
        value = _first_text_node(occurrence.text_nodes)
        if value in code_list:
            continue
        element, level = _reason_code_holder(invoice, occurrence, noun, labels, designated)
        variant, values, received = _code_variant(value, code_list)
        values.update({"element": element, "cette": "cette " + noun})
        errors.append(_violation(
            rule_id, bt=terms.get(level, ""), field_name=f"Code de motif de la {noun}",
            xpath=_path(occurrence.location, "/ubl:Invoice//cac:AllowanceCharge/cbc:AllowanceChargeReasonCode"),
            line=_line(occurrence.location), variant=variant, values=values, received=received,
        ))
    return errors


def check_peppol_cl002(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL002 (lignes 819 à 821), contexte ligne 818 (code de
    motif de chaque remise, où qu'elle soit) :
        some $code in $UNCL5189 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des motifs de remise — liste CEN de
    l'assertion BR-CL-19, égale à $UNCL5189 (lecture : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    return _check_reason_codes(
        "PEPPOL-EN16931-CL002", invoice, _allowance_reason_codes(invoice), CODE_LIST_BR_CL_19, "remise",
        {"document": "BT-98", "ligne": "BT-140"})


def check_peppol_cl003(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL003 (lignes 824 à 826), contexte ligne 823 (code de
    motif de chaque charge, où qu'elle soit, que la règle 818 n'a pas capté) :
        some $code in $UNCL7161 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des motifs de charge — liste CEN de
    l'assertion BR-CL-20, égale à $UNCL7161."""
    invoice = _require_invoice(model)
    return _check_reason_codes(
        "PEPPOL-EN16931-CL003", invoice, _charge_reason_codes(invoice), CODE_LIST_BR_CL_20, "charge",
        {"document": "BT-105", "ligne": "BT-145"})


# ------------------------------------------------------------
# Code de la date d'exigibilité de la TVA — PEPPOL-EN16931-CL006
# ------------------------------------------------------------
# Règle de contexte (ligne 828), où que soit la période :
#   cac:InvoicePeriod/cbc:DescriptionCode
# Assertion (lignes 829 à 831) :
#   some $code in $UNCL2005 satisfies normalize-space(text()) = $code
# Chaque cbc:DescriptionCode enfant direct d'un cac:InvoicePeriod est un
# contexte : celui de la période de facturation de niveau document (BT-8, code
# de la date d'exigibilité de la TVA), celui de la période d'une ligne, et tout
# autre. Le schéma en admet plusieurs par période.

def _period_description_codes(invoice: UblInvoice) -> List[UblPeriodDescriptionCode]:
    return _determined(invoice.period_description_codes, "PERIOD_DESCRIPTION_CODES_UNDETERMINED")


def _scope_cl006(invoice: UblInvoice) -> Scope:
    return _scope_listed_codes(_period_description_codes(invoice))


def _period_place(invoice: UblInvoice, occurrence: UblPeriodDescriptionCode, labels: Dict[str, str]) -> Tuple[str, str]:
    """(situation de la période qui porte le code, terme métier du code)."""
    holder = occurrence.holder_location
    if occurrence.holder_element in _DOCUMENT_ELEMENT_NAMES:
        if _in_nested_document(invoice, occurrence.location):
            return f"dans la période de facturation {_NESTED_DOCUMENT}", ""
        return "dans la période de facturation", "BT-8"
    if holder is not None and holder.path in labels:
        return f"dans la période de facturation de la {labels[holder.path]}", ""
    if occurrence.holder_element:
        return f"dans une période de facturation placée dans « {_local(occurrence.holder_element)} »", ""
    return "dans une période de facturation", ""


def check_peppol_cl006(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL006 (lignes 829 à 831), contexte ligne 828 (chaque code
    de description d'une période de facturation, où qu'elle soit) :
        some $code in $UNCL2005 satisfies normalize-space(text()) = $code
    Le code appartient à la liste des codes de date d'exigibilité de la TVA —
    liste CEN de l'assertion BR-CL-06, égale à $UNCL2005."""
    invoice = _require_invoice(model)
    occurrences = _period_description_codes(invoice)
    if _scope_listed_codes(occurrences)[0] != SCOPE_EVALUATED:
        return []
    labels = _line_labels(invoice)
    errors: List[RuleError] = []
    for occurrence in occurrences:
        value = _first_text_node(occurrence.text_nodes)
        if value in CODE_LIST_BR_CL_06:
            continue
        place, term = _period_place(invoice, occurrence, labels)
        variant, values, received = _code_variant(value, CODE_LIST_BR_CL_06)
        values["lieu"] = place
        # Titre de la carte : le terme métier n'existe que pour la période de
        # facturation de niveau document (BT-8).
        field_name = ("Code de la date d'exigibilité de la TVA" if term
                      else "Code de description de la période de facturation")
        errors.append(_violation(
            "PEPPOL-EN16931-CL006", bt=term, field_name=field_name,
            xpath=_path(occurrence.location, "/ubl:Invoice//cac:InvoicePeriod/cbc:DescriptionCode"),
            line=_line(occurrence.location), variant=variant, values=values, received=received,
        ))
    return errors


# ------------------------------------------------------------
# Codes de type de facture 326 et 384 — PEPPOL-EN16931-P0112
# ------------------------------------------------------------
# Règle de contexte (ligne 838), où que soit l'élément :
#   cbc:InvoiceTypeCode
# Assertion (ligne 842) :
#   not(normalize-space(.) = '326' or normalize-space(.) = '384')
#   or ($supplierCountryIsDE and $customerCountryIsDE)
# avec les variables globales des lignes 50 et 51, déjà reproduites pour
# PEPPOL-EN16931-R002 (lot 3) : le pays de l'adresse postale du vendeur et celui
# de l'acheteur, lus à la RACINE du fichier, espaces XML normalisés, casse
# indifférente, valent « DE ».
# « normalize-space(.) » lit la valeur textuelle ENTIÈRE du code (un commentaire
# placé à l'intérieur n'en fait pas partie), espaces XML normalisés : « 326 »
# entouré d'espaces est visé ; « 326 » suivi d'une espace insécable ne l'est
# pas. Tout autre code satisfait l'assertion sans que les variables soient
# consultées. Cette assertion ne lit aucune liste : les deux codes sont écrits
# dans son test. L'autre assertion de la même règle de contexte
# (PEPPOL-EN16931-P0100, ligne 839) n'est pas livrée.
# NON ÉVALUABLE (impossible après le schéma, qui n'admet qu'un code de pays par
# adresse) : un code vaut 326 ou 384 et l'une des deux variables reçoit
# plusieurs codes de pays — normalize-space échoue sur une erreur de type.
# Recouvrement : BR-CL-01 (noyau CEN, non livrée à ce lot) admet 326 et 384
# dans sa liste ; elle ne dit rien du pays des parties.

_GERMAN_ONLY_TYPE_CODES = ("326", "384")


def _invoice_type_codes(invoice: UblInvoice) -> List[UblInvoiceTypeCodeOccurrence]:
    return _determined(invoice.invoice_type_code_occurrences, "INVOICE_TYPE_CODE_OCCURRENCES_UNDETERMINED")


def _german_only_type_codes(invoice: UblInvoice) -> List[UblInvoiceTypeCodeOccurrence]:
    return [occurrence for occurrence in _invoice_type_codes(invoice)
            if _normalize_space(occurrence.raw_text) in _GERMAN_ONLY_TYPE_CODES]


def _scope_p0112(invoice: UblInvoice) -> Scope:
    occurrences = _invoice_type_codes(invoice)
    supplier, customer = _country_codes(invoice)
    if not occurrences:
        return _NOT_APPLICABLE
    if _german_only_type_codes(invoice) and (len(supplier) > 1 or len(customer) > 1):
        return _MULTIPLE_VALUES
    return _EVALUATED


def check_peppol_p0112(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-P0112 (ligne 842), contexte ligne 838 (chaque code de type
    de facture, où qu'il soit) : les codes 326 et 384 ne sont admis que si le
    vendeur et l'acheteur sont tous deux établis en Allemagne (texte de
    l'assertion et variables : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_p0112(invoice)[0] != SCOPE_EVALUATED:
        return []
    supplier, customer = _country_codes(invoice)
    if _is_germany(supplier) and _is_germany(customer):
        return []
    countries = f"pays du vendeur : {_shown_country(supplier)}, pays de l'acheteur : {_shown_country(customer)}"
    errors: List[RuleError] = []
    for occurrence in _german_only_type_codes(invoice):
        # Terme métier : celui du code de type de la facture elle-même (racine).
        term = ""
        if occurrence.parent not in _DOCUMENT_ELEMENT_NAMES:
            holder = f"placé dans « {_local(occurrence.parent)} »" if occurrence.parent else "du document"
        elif _in_nested_document(invoice, occurrence.location):
            holder = _NESTED_DOCUMENT
        else:
            holder, term = _ROOT_WORDING.de_document, "BT-3"
        code = _normalize_space(occurrence.raw_text)
        errors.append(_violation(
            "PEPPOL-EN16931-P0112", bt=term, field_name="Code de type de la facture",
            xpath=_path(occurrence.location, "/ubl:Invoice/cbc:InvoiceTypeCode"), line=_line(occurrence.location),
            values={"code": f"« {code} »", "porteur": holder, "pays": countries}, received=code,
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

def _embedded_documents(invoice: UblInvoice) -> List[UblEmbeddedDocumentOccurrence]:
    return _determined(invoice.embedded_documents, "EMBEDDED_DOCUMENTS_UNDETERMINED")


def _scope_cl001(invoice: UblInvoice) -> Scope:
    return _EVALUATED if _embedded_documents(invoice) else _NOT_APPLICABLE


def _attachment_designation(invoice: UblInvoice, occurrence: UblEmbeddedDocumentOccurrence) -> Tuple[str, str]:
    """(désignation de la pièce jointe, terme métier)."""
    if (occurrence.holder_element == "cac:AdditionalDocumentReference"
            and occurrence.holder_parent_element in _DOCUMENT_ELEMENT_NAMES):
        identifiers = [_normalize_space(value) for value in occurrence.holder_ids if _normalize_space(value)]
        piece = (f"pièce jointe du document justificatif « {identifiers[0]} »" if identifiers
                 else "pièce jointe d'un document justificatif")
        if _in_nested_document(invoice, occurrence.location):
            return f"{piece} ({_IN_NESTED_DOCUMENT})", ""
        return piece, "BT-125"
    if occurrence.holder_element:
        return f"pièce jointe placée dans « {_local(occurrence.holder_element)} »", ""
    return "pièce jointe", ""


def check_peppol_cl001(model: object) -> List[RuleError]:
    """PEPPOL-EN16931-CL001 (lignes 814 à 816), contexte ligne 813 (chaque
    pièce jointe qui déclare un type de fichier, où qu'elle soit) :
        some $code in $MIMECODE satisfies @mimeCode = $code
    Le type de fichier déclaré appartient à la liste des types admis — liste
    CEN de l'assertion BR-CL-24, égale à $MIMECODE."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for occurrence in _embedded_documents(invoice):
        value = occurrence.mime_code
        if value in CODE_LIST_BR_CL_24:
            continue
        piece, term = _attachment_designation(invoice, occurrence)
        variant, values, received = _code_variant(value, CODE_LIST_BR_CL_24, _ATTRIBUTE_SPACING_GAP)
        values["piece"] = piece
        errors.append(_violation(
            "PEPPOL-EN16931-CL001", bt=term, field_name="Type de fichier de la pièce jointe",
            xpath=_path(occurrence.location, "/ubl:Invoice//cbc:EmbeddedDocumentBinaryObject") + "/@mimeCode",
            line=_line(occurrence.location), variant=variant, values=values, received=received,
        ))
    return errors


# ============================================================
# Composition, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Plusieurs règles peuvent relever de la même couverture (aucun
# double comptage). Une règle de liste de codes n'a pas de coverage_id (None) :
# elle n'est comptée ni comme couverture métier, ni comme complément syntaxique.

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
    # Lot 3 — compléments syntaxiques (identifiants « SYN-… » du référentiel :
    # comptés à part des couvertures métier).
    ("PEPPOL-INV.PEPPOL-EN16931-F001", "PEPPOL-EN16931-F001", "SYN-PEP-01", check_peppol_f001),
    ("PEPPOL-INV.PEPPOL-EN16931-R008", "PEPPOL-EN16931-R008", "SYN-PEP-02", check_peppol_r008),
    ("PEPPOL-INV.PEPPOL-EN16931-R002", "PEPPOL-EN16931-R002", "SYN-PEP-03", check_peppol_r002),
    ("PEPPOL-INV.PEPPOL-EN16931-R100", "PEPPOL-EN16931-R100", "SYN-PEP-04", check_peppol_r100),
    ("PEPPOL-INV.PEPPOL-EN16931-R101", "PEPPOL-EN16931-R101", "SYN-PEP-05", check_peppol_r101),
    ("PEPPOL-INV.UBL-DT-01", "UBL-DT-01", "SYN-PEP-CORE-01", check_ubl_dt_01),
    ("PEPPOL-INV.UBL-SR-12", "UBL-SR-12", "SYN-PEP-CORE-02", check_ubl_sr_12),
    ("PEPPOL-INV.UBL-SR-18", "UBL-SR-18", "SYN-PEP-CORE-03", check_ubl_sr_18),
    ("PEPPOL-INV.UBL-SR-48", "UBL-SR-48", "SYN-PEP-CORE-04", check_ubl_sr_48),
    # Lot 4 — listes de codes (sans coverage_id : comptées à part des
    # couvertures métier et des compléments syntaxiques).
    ("PEPPOL-INV.PEPPOL-EN16931-CL002", "PEPPOL-EN16931-CL002", None, check_peppol_cl002),
    ("PEPPOL-INV.PEPPOL-EN16931-CL003", "PEPPOL-EN16931-CL003", None, check_peppol_cl003),
    ("PEPPOL-INV.PEPPOL-EN16931-CL006", "PEPPOL-EN16931-CL006", None, check_peppol_cl006),
    ("PEPPOL-INV.PEPPOL-EN16931-P0112", "PEPPOL-EN16931-P0112", None, check_peppol_p0112),
    ("PEPPOL-INV.PEPPOL-EN16931-CL001", "PEPPOL-EN16931-CL001", None, check_peppol_cl001),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Provenance par implémentation : le fichier de validation Peppol, sauf pour les
# quatre règles du noyau CEN (identifiant officiel « UBL-… »), dont la source est
# le fichier de validation CEN. Les règles de listes de codes du lot 4 sont des
# assertions du fichier Peppol ; la provenance CEN de leurs LISTES est portée
# par les identifiants de CODE_LISTS.
SOURCE_REF_BY_IMPLEMENTATION = {
    entry[0]: CEN_SOURCE_REF if entry[1].startswith("UBL-") else SOURCE_REF for entry in IMPLEMENTATIONS
}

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
    # Lot 3
    "PEPPOL-INV.PEPPOL-EN16931-F001": _scope_f001,
    "PEPPOL-INV.PEPPOL-EN16931-R008": _scope_r008,
    "PEPPOL-INV.PEPPOL-EN16931-R002": _scope_r002,
    "PEPPOL-INV.PEPPOL-EN16931-R100": _scope_lot3_lines,
    "PEPPOL-INV.PEPPOL-EN16931-R101": _scope_lot3_lines,
    "PEPPOL-INV.UBL-DT-01": _scope_dt_01,
    "PEPPOL-INV.UBL-SR-12": _scope_sr_12,
    "PEPPOL-INV.UBL-SR-18": _scope_sr_18,
    "PEPPOL-INV.UBL-SR-48": _scope_lot3_lines,
    # Lot 4
    "PEPPOL-INV.PEPPOL-EN16931-CL002": _scope_cl002,
    "PEPPOL-INV.PEPPOL-EN16931-CL003": _scope_cl003,
    "PEPPOL-INV.PEPPOL-EN16931-CL006": _scope_cl006,
    "PEPPOL-INV.PEPPOL-EN16931-P0112": _scope_p0112,
    "PEPPOL-INV.PEPPOL-EN16931-CL001": _scope_cl001,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_invoice(model))
