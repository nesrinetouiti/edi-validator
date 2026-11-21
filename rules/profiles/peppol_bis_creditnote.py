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
#   l.286, l.289, l.292  …/cac:AllowanceCharge[…]                (non livrées à ce lot)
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

from typing import Callable, List, Optional

from messages.message_templates import PEPPOL_CREDITNOTE_REGISTRY, peppol_template_id
from models.credit_note import CreditNote
from models.ubl_invoice import (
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

__all__ = [
    "RULESET_ID", "SOURCE_REF", "SOURCE_REF_BY_IMPLEMENTATION",
    "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "INTERCEPTED_UPSTREAM", "MOTIF_FRAGMENTED_TEXT", "SCOPE_EVALUATED",
    "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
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
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_credit_note(model))
