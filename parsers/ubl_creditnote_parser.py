# parsers/ubl_creditnote_parser.py
# Parser UBL 2.1 CreditNote (R13) : remplit le modèle models.credit_note.CreditNote.
#
# Appelé uniquement après une validation XSD réussie contre le schéma OASIS
# UBL 2.1 CreditNote. Lecture sécurisée (aucune entité résolue, aucun accès
# réseau). Le parser lit ; il ne valide ni ne corrige :
#   - les éléments d'en-tête sont lus comme enfants directs de la racine ;
#   - toutes les occurrences des éléments répétables sont conservées ;
#   - un montant illisible garde son texte source (value=None), une valeur
#     absente reste None, aucun signe n'est inversé ;
#   - aucune règle métier n'est évaluée (R14).

from decimal import Decimal, InvalidOperation
from typing import Optional

from lxml import etree

from models.credit_note import (
    AllowanceCharge,
    BillingReference,
    CreditNote,
    CreditNoteLine,
    CreditNoteParty,
    CreditNoteTaxSubtotal,
    CreditNoteTaxTotal,
    DocumentPeriod,
    MonetaryAmount,
    MonetaryTotal,
    PaymentMeans,
    Quantity,
    TaxCategory,
    TaxCategoryOccurrence,
    XmlLocation,
)
# R20, lot 1 : classes de données de la facture UBL, réutilisées pour les
# données lues par les règles Peppol de l'avoir (mêmes éléments UBL).
from models.ubl_invoice import (
    UblAmountOccurrence,
    UblDocumentContext,
    UblPartyOccurrence,
    UblTaxCurrencyCodeOccurrence,
    UblTaxTotalOccurrence,
)
# R20, lot 2 : remises, charges et lignes lues par les règles Peppol de l'avoir.
from models.credit_note import CreditNoteLineContext, CreditNotePriceBaseQuantity
from models.ubl_invoice import UblAllowanceChargeValues, UblQuantityOccurrence
# R20, lot 3 : dates, éléments vides, références de document, codes de motif,
# codes de période et pièces jointes lus par les règles Peppol de l'avoir.
from models.credit_note import CreditNoteAdditionalReferences
from models.ubl_invoice import (
    UblDateOccurrence,
    UblEmbeddedDocumentOccurrence,
    UblEmptyElement,
    UblLineDocumentReference,
    UblPeriodDescriptionCode,
    UblReasonCodeOccurrence,
)

NS_CREDITNOTE = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
NS = {
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
}
_CREDITNOTE_ROOT = f"{{{NS_CREDITNOTE}}}CreditNote"
# Espaces au sens XML / XPath normalize-space() : #x20, #x9, #xD, #xA. Les
# espaces Unicode non XML (U+00A0, etc.) sont des caracteres de la valeur.
XML_WHITESPACE = " \t\r\n"


class CreditNoteParsingError(Exception):
    """Le document transmis au parser n'est pas un CreditNote UBL."""


# ============================================================
# Lecture élémentaire
# ============================================================

def _first(element, xpath: str):
    found = element.xpath(xpath, namespaces=NS)
    return found[0] if found else None


def _element_value(node) -> str:
    """Valeur de l'élément au sens du modèle de données XPath (string()) : tous
    ses nœuds texte réunis, dans l'ordre du document. Un commentaire ou une
    instruction de traitement placé dans l'élément n'en fait pas partie et ne
    coupe pas la valeur : « 2<!-- c -->00.00 » vaut « 200.00 ». C'est la valeur
    que lisent les assertions EN 16931 (aucune n'emploie text()). `node.text`,
    pour lxml, n'est que le texte placé avant le premier nœud enfant."""
    return str(node.xpath("string()"))


def _text(element, xpath: str) -> Optional[str]:
    """Texte de la première occurrence, espaces XML de bord retirés ; None si
    l'élément est absent ou vide. Seuls les espaces XML sont retirés (même
    notion que normalize-space) : un espace insécable reste une valeur."""
    node = _first(element, xpath)
    if node is None:
        return None
    value = _element_value(node).strip(XML_WHITESPACE)
    return value or None


def _text_or_empty(element, xpath: str) -> Optional[str]:
    """Comme _text, mais distingue l'élément absent (None) de l'élément
    présent et vide ('') : nécessaire aux assertions exists(...)."""
    node = _first(element, xpath)
    if node is None:
        return None
    return _element_value(node).strip(XML_WHITESPACE)


def _raw_text(element, xpath: str) -> Optional[str]:
    """Texte brut de la première occurrence, sans aucune normalisation
    (chaîne vide pour un élément vide) ; None si l'élément est absent."""
    node = _first(element, xpath)
    if node is None:
        return None
    return _element_value(node)


def _line(node) -> Optional[int]:
    return getattr(node, "sourceline", None) if node is not None else None


# ============================================================
# Emplacement des éléments répétables (R14-FINAL)
# ============================================================

_PREFIXES = {NS_CREDITNOTE: "cn", NS["cac"]: "cac", NS["cbc"]: "cbc"}
_LINE_TAG = "{%s}CreditNoteLine" % NS["cac"]


def _qualified_name(node) -> str:
    name = etree.QName(node)
    prefix = _PREFIXES.get(name.namespace)
    return f"{prefix}:{name.localname}" if prefix else name.localname


def _xml_path(node) -> str:
    """Chemin XML réel de l'élément, avec indice lorsque plusieurs frères
    portent le même nom."""
    parts = []
    while node is not None:
        parent = node.getparent()
        name = _qualified_name(node)
        if parent is not None:
            same = [child for child in parent if child.tag == node.tag]
            if len(same) > 1:
                name += "[%d]" % (1 + next(i for i, child in enumerate(same) if child is node))
        parts.append(name)
        node = parent
    return "/" + "/".join(reversed(parts))


def _location(node, root) -> XmlLocation:
    parent = node.getparent()
    top = node
    while top is not None and top.getparent() is not root:
        top = top.getparent()
    line_position = None
    if top is not None and top is not node and top.tag == _LINE_TAG:
        lines = [child for child in root if child.tag == _LINE_TAG]
        line_position = 1 + next(i for i, child in enumerate(lines) if child is top)
    return XmlLocation(
        path=_xml_path(node),
        line=_line(node),
        document_level=parent is root,
        credit_note_line=line_position,
        direct_child_of_line=parent is not None and parent.tag == _LINE_TAG,
    )


def _decimal(text: Optional[str]) -> Optional[Decimal]:
    if text is None:
        return None
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() else None


def _amount(element, xpath: str) -> Optional[MonetaryAmount]:
    node = _first(element, xpath)
    if node is None:
        return None
    raw = _element_value(node)
    return MonetaryAmount(
        raw_text=raw,
        value=_decimal(raw),
        currency_id=node.get("currencyID"),
        source_line=_line(node),
    )


def _quantity(element, xpath: str) -> Optional[Quantity]:
    node = _first(element, xpath)
    if node is None:
        return None
    raw = _element_value(node)
    return Quantity(
        raw_text=raw,
        value=_decimal(raw),
        unit_code=node.get("unitCode"),
        source_line=_line(node),
    )


# ============================================================
# Blocs
# ============================================================

def _tax_category(node) -> Optional[TaxCategory]:
    if node is None:
        return None
    percent_raw = _text(node, "cbc:Percent")
    return TaxCategory(
        # R14 lot 2 : None = cbc:ID absent ; '' = présent mais vide (BR-47 teste
        # l'existence de l'élément).
        category_id=_text_or_empty(node, "cbc:ID"),
        percent_raw=percent_raw,
        percent=_decimal(percent_raw),
        exemption_reason_code=_text(node, "cbc:TaxExemptionReasonCode"),
        exemption_reason=_text(node, "cbc:TaxExemptionReason"),
        tax_scheme_id=_text(node, "cac:TaxScheme/cbc:ID"),
    )


def _party(node) -> Optional[CreditNoteParty]:
    if node is None:
        return None
    endpoint = _first(node, "cbc:EndpointID")
    # R14 : la présence de l'adresse est conservée indépendamment du code pays
    # (adresse absente ≠ adresse présente sans pays).
    postal_address = _first(node, "cac:PostalAddress")
    return CreditNoteParty(
        name=_text(node, "cac:PartyName/cbc:Name"),
        registration_name=_text(node, "cac:PartyLegalEntity/cbc:RegistrationName"),
        registration_names=[
            _element_value(value)
            for value in node.xpath("cac:PartyLegalEntity/cbc:RegistrationName", namespaces=NS)
        ],
        company_id=_text(node, "cac:PartyLegalEntity/cbc:CompanyID"),
        vat_identifiers=[
            _element_value(value).strip()
            for value in node.xpath("cac:PartyTaxScheme/cbc:CompanyID", namespaces=NS)
            if _element_value(value).strip()
        ],
        endpoint_id=(
            _element_value(endpoint).strip() if endpoint is not None and _element_value(endpoint) else None
        ),
        endpoint_scheme_id=(endpoint.get("schemeID") if endpoint is not None else None),
        country_code=_text(node, "cac:PostalAddress/cac:Country/cbc:IdentificationCode"),
        source_line=_line(node),
        postal_address_present=postal_address is not None,
        postal_address_line=_line(postal_address),
    )


def _payment_means(node, root=None) -> PaymentMeans:
    account = _first(node, "cac:PayeeFinancialAccount")
    return PaymentMeans(
        code_raw=_raw_text(node, "cbc:PaymentMeansCode"),
        payment_ids=[_element_value(value) for value in node.xpath("cbc:PaymentID", namespaces=NS)],
        payee_account_present=account is not None,
        payee_account_id=_raw_text(account, "cbc:ID") if account is not None else None,
        payee_account_line=_line(account),
        source_line=_line(node),
        location=_location(node, root) if root is not None else None,
    )


def _period(node, root=None) -> Optional[DocumentPeriod]:
    if node is None:
        return None
    return DocumentPeriod(
        start_date=_text(node, "cbc:StartDate"),
        end_date=_text(node, "cbc:EndDate"),
        source_line=_line(node),
        location=_location(node, root) if root is not None else None,
    )


def _allowance_charge(node) -> AllowanceCharge:
    indicator = _text(node, "cbc:ChargeIndicator")
    percentage_raw = _text(node, "cbc:MultiplierFactorNumeric")
    return AllowanceCharge(
        charge_indicator_raw=indicator,
        is_charge={"true": True, "false": False}.get(indicator) if indicator is not None else None,
        amount=_amount(node, "cbc:Amount"),
        base_amount=_amount(node, "cbc:BaseAmount"),
        percentage_raw=percentage_raw,
        percentage=_decimal(percentage_raw),
        reason=_text(node, "cbc:AllowanceChargeReason"),
        reason_code=_text(node, "cbc:AllowanceChargeReasonCode"),
        category=_tax_category(_first(node, "cac:TaxCategory")),
        source_line=_line(node),
    )


def _tax_total(node, root=None) -> CreditNoteTaxTotal:
    return CreditNoteTaxTotal(
        tax_amount=_amount(node, "cbc:TaxAmount"),
        subtotals=[
            CreditNoteTaxSubtotal(
                taxable_amount=_amount(subtotal, "cbc:TaxableAmount"),
                tax_amount=_amount(subtotal, "cbc:TaxAmount"),
                category=_tax_category(_first(subtotal, "cac:TaxCategory")),
                source_line=_line(subtotal),
            )
            for subtotal in node.xpath("cac:TaxSubtotal", namespaces=NS)
        ],
        source_line=_line(node),
        location=_location(node, root) if root is not None else None,
    )


def _category_occurrence(node, root) -> TaxCategoryOccurrence:
    return TaxCategoryOccurrence(
        code=_text_or_empty(node, "cbc:ID"),
        scheme=_text(node, "cac:TaxScheme/cbc:ID"),
        location=_location(node, root),
    )


def _monetary_total(node) -> Optional[MonetaryTotal]:
    if node is None:
        return None
    return MonetaryTotal(
        line_extension_amount=_amount(node, "cbc:LineExtensionAmount"),
        tax_exclusive_amount=_amount(node, "cbc:TaxExclusiveAmount"),
        tax_inclusive_amount=_amount(node, "cbc:TaxInclusiveAmount"),
        allowance_total_amount=_amount(node, "cbc:AllowanceTotalAmount"),
        charge_total_amount=_amount(node, "cbc:ChargeTotalAmount"),
        prepaid_amount=_amount(node, "cbc:PrepaidAmount"),
        payable_rounding_amount=_amount(node, "cbc:PayableRoundingAmount"),
        payable_amount=_amount(node, "cbc:PayableAmount"),
        source_line=_line(node),
    )


def _credit_note_line(node) -> CreditNoteLine:
    return CreditNoteLine(
        line_id=_text(node, "cbc:ID"),
        credited_quantity=_quantity(node, "cbc:CreditedQuantity"),
        line_extension_amount=_amount(node, "cbc:LineExtensionAmount"),
        item_name=_text(node, "cac:Item/cbc:Name"),
        price_amount=_amount(node, "cac:Price/cbc:PriceAmount"),
        base_quantity=_quantity(node, "cac:Price/cbc:BaseQuantity"),
        tax_category=_tax_category(_first(node, "cac:Item/cac:ClassifiedTaxCategory")),
        allowance_charges=[
            _allowance_charge(item) for item in node.xpath("cac:AllowanceCharge", namespaces=NS)
        ],
        period=_period(_first(node, "cac:InvoicePeriod")),
        source_line=_line(node),
    )


# ============================================================
# R20, lot 1 — données lues par les règles Peppol de l'avoir (ajout)
# ============================================================
# Lecture seulement, là où l'assertion officielle vise l'élément : aucune de
# ces fonctions ne modifie ce que le parser lisait déjà (les champs remplis
# plus haut, et les règles EN 16931 de l'avoir qui les lisent, sont
# inchangés). Les valeurs sont celles du modèle de données XPath : la valeur
# textuelle d'un élément réunit tous ses nœuds texte (un commentaire placé
# dans l'élément n'en fait pas partie), et « text() » désigne ses nœuds texte
# enfants, un par un. Mêmes classes de données et même lecture que la facture
# Peppol (parsers/ubl_invoice_parser.py, R16-b lot 1), avec l'emplacement
# propre à l'avoir (position de la ligne d'avoir qui contient l'élément).

_NS_INVOICE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
# Éléments de document du contexte « ubl-creditnote:CreditNote | ubl-invoice:Invoice ».
_DOCUMENT_ELEMENTS = (_CREDITNOTE_ROOT, "{%s}Invoice" % _NS_INVOICE)
_TAX_TOTAL_TAG = "{%s}TaxTotal" % NS["cac"]
_TAX_SUBTOTAL_TAG = "{%s}TaxSubtotal" % NS["cac"]
# Noms d'éléments du contexte de l'assertion PEPPOL-EN16931-R051 (les deux
# formes de cbc:TaxAmount qu'il distingue sont départagées par leur parent).
_AMOUNT_ELEMENT_NAMES = (
    "Amount", "BaseAmount", "PriceAmount", "TaxAmount", "TaxableAmount", "LineExtensionAmount",
    "TaxExclusiveAmount", "TaxInclusiveAmount", "AllowanceTotalAmount", "ChargeTotalAmount",
    "PrepaidAmount", "PayableRoundingAmount", "PayableAmount",
)
_AMOUNT_TAGS = tuple("{%s}%s" % (NS["cbc"], name) for name in _AMOUNT_ELEMENT_NAMES)
# Noms des éléments relevés (élément, parent) : préfixes de l'avoir, et « ubl »
# pour un élément Invoice placé dans une extension. Les chemins XML publiés
# (_xml_path) gardent leurs préfixes historiques.
_OCCURRENCE_PREFIXES = dict(_PREFIXES)
_OCCURRENCE_PREFIXES[_NS_INVOICE] = "ubl"


def _occurrence_name(node) -> str:
    name = etree.QName(node)
    prefix = _OCCURRENCE_PREFIXES.get(name.namespace)
    return f"{prefix}:{name.localname}" if prefix else name.localname


def _text_nodes(nodes) -> list:
    """Nœuds texte enfants des éléments reçus, dans l'ordre du document."""
    return [str(text) for node in nodes for text in node.xpath("text()")]


def _amount_occurrence(node, root) -> UblAmountOccurrence:
    parent = node.getparent()
    in_tax_total = parent is not None and parent.tag == _TAX_TOTAL_TAG
    return UblAmountOccurrence(
        element=_occurrence_name(node),
        parent=_occurrence_name(parent) if parent is not None else None,
        parent_has_tax_subtotal=(parent.find(_TAX_SUBTOTAL_TAG) is not None) if in_tax_total else None,
        raw_text=_element_value(node),
        currency_id=node.get("currencyID"),
        location=_location(node, root),
    )


def _document_context(node, root) -> UblDocumentContext:
    """Lit un élément de document (la racine, ou un CreditNote / Invoice placé
    plus bas) : ses enfants directs visés par les assertions Peppol."""
    def values(xpath):
        return [_element_value(child) for child in node.xpath(xpath, namespaces=NS)]

    return UblDocumentContext(
        is_root=node is root,
        profile_ids=values("cbc:ProfileID"),
        customization_id_text_nodes=[
            _text_nodes([child]) for child in node.xpath("cbc:CustomizationID", namespaces=NS)
        ],
        buyer_references=values("cbc:BuyerReference"),
        order_reference_ids=values("cac:OrderReference/cbc:ID"),
        document_currency_codes=values("cbc:DocumentCurrencyCode"),
        tax_currency_codes=values("cbc:TaxCurrencyCode"),
        tax_totals=[
            UblTaxTotalOccurrence(
                has_subtotals=total.find(_TAX_SUBTOTAL_TAG) is not None,
                tax_amounts=[
                    _amount_occurrence(amount, root) for amount in total.xpath("cbc:TaxAmount", namespaces=NS)
                ],
                location=_location(total, root),
            )
            for total in node.xpath("cac:TaxTotal", namespaces=NS)
        ],
        location=_location(node, root),
        note_locations=[_location(note, root) for note in node.xpath("cbc:Note", namespaces=NS)],
    )


def _party_occurrence(node, root) -> UblPartyOccurrence:
    return UblPartyOccurrence(
        endpoint_ids=[_element_value(endpoint) for endpoint in node.xpath("cbc:EndpointID", namespaces=NS)],
        location=_location(node, root),
    )


def _tax_currency_code_occurrence(node, root) -> UblTaxCurrencyCodeOccurrence:
    siblings = node.xpath("../cbc:DocumentCurrencyCode", namespaces=NS)
    return UblTaxCurrencyCodeOccurrence(
        text_nodes=_text_nodes([node]),
        sibling_document_currency_text_nodes=_text_nodes(siblings),
        sibling_document_currency_count=len(siblings),
        location=_location(node, root),
    )


# ============================================================
# R20, lot 2 — remises, charges et lignes lues par les règles Peppol (ajout)
# ============================================================
# Même principe que le lot 1 : lecture seulement, là où l'assertion officielle
# vise l'élément ; valeurs du modèle de données XPath (valeur textuelle entière
# d'un élément, nœuds texte un par un). Même lecture que la facture Peppol
# (parsers/ubl_invoice_parser.py, R16-b lot 2), avec la quantité de l'avoir
# (cbc:CreditedQuantity). Aucune de ces fonctions ne modifie ce que le parser
# lisait déjà.

_ALLOWANCE_CHARGE_TAG = "{%s}AllowanceCharge" % NS["cac"]
_INVOICE_LINE_TAG = "{%s}InvoiceLine" % NS["cac"]
# Contexte de la règle des lignes : cac:InvoiceLine | cac:CreditNoteLine.
_PEPPOL_LINE_TAGS = (_INVOICE_LINE_TAG, _LINE_TAG)
# Ligne de niveau document de chaque élément de document : contextes
# « ubl-creditnote:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge » et
# « ubl-invoice:Invoice/cac:InvoiceLine/cac:AllowanceCharge ».
_DOCUMENT_LINE_TAG = {_CREDITNOTE_ROOT: _LINE_TAG, "{%s}Invoice" % _NS_INVOICE: _INVOICE_LINE_TAG}


def _quantity_occurrence(node, root) -> UblQuantityOccurrence:
    return UblQuantityOccurrence(
        raw_text=_element_value(node), unit_code=node.get("unitCode"), location=_location(node, root))


def _allowance_charge_values(node, root, document=None, line=None) -> UblAllowanceChargeValues:
    """Lit un cac:AllowanceCharge : valeur textuelle de chacun de ses enfants
    visés par les assertions. `document` : élément de document dont il relève ;
    `line` : ligne dont il est un enfant direct."""
    indicators = node.xpath("cbc:ChargeIndicator", namespaces=NS)
    return UblAllowanceChargeValues(
        charge_indicators=[_element_value(indicator) for indicator in indicators],
        charge_indicator_text_nodes=[_text_nodes([indicator]) for indicator in indicators],
        multiplier_factors=[
            _element_value(factor) for factor in node.xpath("cbc:MultiplierFactorNumeric", namespaces=NS)],
        amounts=[_amount_occurrence(amount, root) for amount in node.xpath("cbc:Amount", namespaces=NS)],
        base_amounts=[_amount_occurrence(amount, root) for amount in node.xpath("cbc:BaseAmount", namespaces=NS)],
        document_is_root=(document is root) if document is not None else None,
        line_location=_location(line, root) if line is not None else None,
        line_element=_occurrence_name(line) if line is not None else None,
        location=_location(node, root),
    )


def _allowance_charge_contexts(root) -> list:
    """Chaque cac:AllowanceCharge visé par les contextes des assertions
    PEPPOL-EN16931-R040 à R043, dans l'ordre du document : enfant direct d'un
    élément de document, ou enfant direct d'une ligne elle-même enfant direct
    de cet élément (cac:CreditNoteLine pour un CreditNote, cac:InvoiceLine pour
    un Invoice). Une remise ou une charge de prix, de sous-ligne, ou d'une ligne
    placée ailleurs, n'y figure pas."""
    contexts = []
    for node in root.iter(_ALLOWANCE_CHARGE_TAG):
        parent = node.getparent()
        if parent is None:
            continue
        if parent.tag in _DOCUMENT_ELEMENTS:
            contexts.append(_allowance_charge_values(node, root, document=parent))
            continue
        document = parent.getparent()
        if document is not None and _DOCUMENT_LINE_TAG.get(document.tag) == parent.tag:
            contexts.append(_allowance_charge_values(node, root, document=document, line=parent))
    return contexts


def _line_context(node, root) -> CreditNoteLineContext:
    """Lit une ligne (cac:CreditNoteLine ou cac:InvoiceLine), où qu'elle soit :
    ce que lisent les variables de la règle de contexte des lignes."""
    return CreditNoteLineContext(
        element=_occurrence_name(node),
        line_ids=[_element_value(identifier) for identifier in node.xpath("cbc:ID", namespaces=NS)],
        line_extension_amounts=[
            _amount_occurrence(amount, root) for amount in node.xpath("cbc:LineExtensionAmount", namespaces=NS)],
        credited_quantities=[
            _quantity_occurrence(quantity, root) for quantity in node.xpath("cbc:CreditedQuantity", namespaces=NS)],
        price_amounts=[
            _amount_occurrence(amount, root) for amount in node.xpath("cac:Price/cbc:PriceAmount", namespaces=NS)],
        base_quantities=[
            _quantity_occurrence(quantity, root)
            for quantity in node.xpath("cac:Price/cbc:BaseQuantity", namespaces=NS)],
        allowance_charges=[
            _allowance_charge_values(item, root, line=node)
            for item in node.xpath("cac:AllowanceCharge", namespaces=NS)],
        location=_location(node, root),
    )


def _price_base_quantity(node, root) -> CreditNotePriceBaseQuantity:
    """Lit un cac:Price/cbc:BaseQuantity[@unitCode] et, dans l'élément qui porte
    le cac:Price (« ../.. »), les quantités auxquelles l'assertion le compare."""
    holder = node.getparent().getparent()
    return CreditNotePriceBaseQuantity(
        raw_text=_element_value(node),
        unit_code=node.get("unitCode"),
        holder_element=_occurrence_name(holder) if holder is not None else None,
        holder_location=_location(holder, root) if holder is not None else None,
        holder_ids=(
            [_element_value(identifier) for identifier in holder.xpath("cbc:ID", namespaces=NS)]
            if holder is not None else []),
        credited_quantities=(
            [_quantity_occurrence(quantity, root) for quantity in holder.xpath("cbc:CreditedQuantity", namespaces=NS)]
            if holder is not None else []),
        invoiced_quantity_count=(
            len(holder.xpath("cbc:InvoicedQuantity", namespaces=NS)) if holder is not None else 0),
        location=_location(node, root),
    )


# ============================================================
# R20, lot 3 — données lues par les compléments syntaxiques et les listes de codes (ajout)
# ============================================================
# Même principe que les lots 1 et 2 : lecture seulement, là où l'assertion
# officielle vise l'élément ; valeurs du modèle de données XPath (valeur
# textuelle entière d'un élément, nœuds texte un par un, attribut tel quel).
# Même lecture que la facture Peppol (parsers/ubl_invoice_parser.py, R16-b lots
# 3 et 4), avec les noms et l'emplacement propres à l'avoir. Aucune de ces
# fonctions ne modifie ce que le parser lisait déjà.
#
# Profondeur des contextes (chemins relatifs : l'élément est visé où qu'il soit,
# mais lorsqu'un chemin a deux niveaux, son PARENT est imposé) :
#   éléments de date (PEPPOL-EN16931-F001)                 : aucun parent imposé ;
#   //*[not(*) and not(normalize-space())] (R008)           : tout élément du fichier ;
#   cbc:Note d'un élément de document (R002)                 : déjà lu (lot 1) ;
#   cac:DocumentReference d'une ligne (R100, R101)           : enfant direct de la ligne ;
#   cac:AdditionalDocumentReference d'un CreditNote (R080)   : enfant direct de l'élément CreditNote ;
#   cac:AllowanceCharge[…]/cbc:AllowanceChargeReasonCode     : enfant direct d'un cac:AllowanceCharge ;
#   cac:InvoicePeriod/cbc:DescriptionCode                    : enfant direct d'un cac:InvoicePeriod ;
#   cbc:EmbeddedDocumentBinaryObject[@mimeCode]              : aucun parent imposé ; l'attribut doit exister.
# Pays des parties (variables de R002) : depuis la racine du fichier (« /*/… »).

_DATE_ELEMENT_NAMES = ("IssueDate", "DueDate", "TaxPointDate", "StartDate", "EndDate", "ActualDeliveryDate")
_DATE_TAGS = tuple("{%s}%s" % (NS["cbc"], name) for name in _DATE_ELEMENT_NAMES)
_REASON_CODE_TAG = "{%s}AllowanceChargeReasonCode" % NS["cbc"]
_INVOICE_PERIOD_TAG = "{%s}InvoicePeriod" % NS["cac"]
_DESCRIPTION_CODE_TAG = "{%s}DescriptionCode" % NS["cbc"]
_EMBEDDED_DOCUMENT_TAG = "{%s}EmbeddedDocumentBinaryObject" % NS["cbc"]


def _is_element(node) -> bool:
    """Un élément (ni commentaire, ni instruction de traitement)."""
    return isinstance(node.tag, str)


def _element_parent(node):
    """Élément parent ; None pour la racine du fichier."""
    parent = node.getparent()
    return parent if parent is not None and _is_element(parent) else None


def _parent_names(node) -> tuple:
    """(nom de l'élément parent, nom de l'élément grand-parent) ; None s'il n'y en a pas."""
    parent = node.getparent()
    grandparent = parent.getparent() if parent is not None else None
    return (_occurrence_name(parent) if parent is not None else None,
            _occurrence_name(grandparent) if grandparent is not None else None)


def _date_occurrence(node, root) -> UblDateOccurrence:
    parent, grandparent = _parent_names(node)
    return UblDateOccurrence(
        element=_occurrence_name(node), parent=parent, grandparent=grandparent,
        text_nodes=_text_nodes([node]), raw_text=_element_value(node), location=_location(node, root))


def _empty_elements(root) -> list:
    """Chaque élément du fichier visé par le contexte de PEPPOL-EN16931-R008,
    « //*[not(*) and not(normalize-space())] », dans l'ordre du document : aucun
    enfant élément, et une valeur textuelle vide ou faite des seuls espaces XML
    (un commentaire n'est ni un enfant élément ni du texte ; une espace
    insécable n'est pas un espace XML). Tout espace de noms, attributs ignorés."""
    found = []
    for node in root.iter():
        if not _is_element(node) or any(_is_element(child) for child in node):
            continue
        value = _element_value(node)
        if value.strip(XML_WHITESPACE):
            continue
        parent = node.getparent()
        parent_name, grandparent_name = _parent_names(node)
        found.append(UblEmptyElement(
            element=_occurrence_name(node),
            local_name=etree.QName(node).localname,
            parent=parent_name,
            parent_local_name=etree.QName(parent).localname if parent is not None else None,
            grandparent=grandparent_name,
            has_attributes=bool(node.attrib),
            raw_text=value,
            location=_location(node, root),
        ))
    return found


def _document_references(node, root, xpath: str) -> list:
    """Chaque référence de document enfant direct de `node` (chemin `xpath`),
    avec la valeur textuelle de chacun de ses cbc:DocumentTypeCode."""
    return [
        UblLineDocumentReference(
            type_codes=[_element_value(code) for code in reference.xpath("cbc:DocumentTypeCode", namespaces=NS)],
            location=_location(reference, root),
        )
        for reference in node.xpath(xpath, namespaces=NS)]


def _additional_reference_context(node, root) -> CreditNoteAdditionalReferences:
    """Un élément CreditNote (contexte de PEPPOL-EN16931-R080) et ses
    cac:AdditionalDocumentReference enfants directs."""
    return CreditNoteAdditionalReferences(
        is_root=node is root,
        references=_document_references(node, root, "cac:AdditionalDocumentReference"),
        location=_location(node, root),
    )


def _reason_code_occurrences(root) -> list:
    """Chaque cbc:AllowanceChargeReasonCode enfant direct d'un
    cac:AllowanceCharge, dans l'ordre du document, avec ce que les règles de
    contexte lisent dans ce cac:AllowanceCharge : la valeur textuelle entière
    de chacun de ses cbc:ChargeIndicator."""
    found = []
    for node in root.iter(_REASON_CODE_TAG):
        item = _element_parent(node)
        if item is None or item.tag != _ALLOWANCE_CHARGE_TAG:
            continue
        holder = _element_parent(item)
        holder_parent = _element_parent(holder) if holder is not None else None
        found.append(UblReasonCodeOccurrence(
            text_nodes=_text_nodes([node]),
            raw_text=_element_value(node),
            charge_indicators=[
                _element_value(indicator) for indicator in item.xpath("cbc:ChargeIndicator", namespaces=NS)],
            amounts=[_amount_occurrence(amount, root) for amount in item.xpath("cbc:Amount", namespaces=NS)],
            allowance_charge_location=_location(item, root),
            holder_element=_occurrence_name(holder) if holder is not None else None,
            holder_location=_location(holder, root) if holder is not None else None,
            holder_parent_element=_occurrence_name(holder_parent) if holder_parent is not None else None,
            holder_parent_location=_location(holder_parent, root) if holder_parent is not None else None,
            location=_location(node, root),
        ))
    return found


def _period_description_codes(root) -> list:
    """Chaque cbc:DescriptionCode enfant direct d'un cac:InvoicePeriod, dans
    l'ordre du document."""
    found = []
    for node in root.iter(_DESCRIPTION_CODE_TAG):
        period = _element_parent(node)
        if period is None or period.tag != _INVOICE_PERIOD_TAG:
            continue
        holder = _element_parent(period)
        found.append(UblPeriodDescriptionCode(
            text_nodes=_text_nodes([node]),
            raw_text=_element_value(node),
            holder_element=_occurrence_name(holder) if holder is not None else None,
            holder_location=_location(holder, root) if holder is not None else None,
            location=_location(node, root),
        ))
    return found


def _embedded_documents(root) -> list:
    """Chaque cbc:EmbeddedDocumentBinaryObject qui porte un attribut mimeCode,
    dans l'ordre du document. L'élément qui le porte d'ordinaire est un
    cac:Attachment, lui-même porté par une référence de document : c'est cette
    référence (« ../.. ») qui est relevée, avec ses cbc:ID."""
    found = []
    for node in root.iter(_EMBEDDED_DOCUMENT_TAG):
        mime_code = node.get("mimeCode")
        if mime_code is None:
            continue
        attachment = _element_parent(node)
        holder = _element_parent(attachment) if attachment is not None else None
        holder_parent = _element_parent(holder) if holder is not None else None
        found.append(UblEmbeddedDocumentOccurrence(
            mime_code=mime_code,
            holder_element=_occurrence_name(holder) if holder is not None else None,
            holder_parent_element=_occurrence_name(holder_parent) if holder_parent is not None else None,
            holder_ids=(
                [_element_value(identifier) for identifier in holder.xpath("cbc:ID", namespaces=NS)]
                if holder is not None else []),
            holder_location=_location(holder, root) if holder is not None else None,
            location=_location(node, root),
        ))
    return found


# ============================================================
# Point d'entrée
# ============================================================

def parse_ubl_creditnote(filepath: str) -> CreditNote:
    """Lit un avoir UBL 2.1 déjà validé par le XSD et retourne un CreditNote.

    Lève CreditNoteParsingError si la racine n'est pas un CreditNote UBL
    (le parser n'accepte jamais une facture), et propage les erreurs de
    lecture XML : ce sont des défaillances techniques, pas des violations
    métier.
    """
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    root = etree.parse(filepath, parser).getroot()
    if root.tag != _CREDITNOTE_ROOT:
        raise CreditNoteParsingError("ROOT_IS_NOT_UBL_CREDITNOTE")

    credit_note = CreditNote(raw_xml_path=filepath)

    # --- En-tête : enfants directs de la racine uniquement ---
    header_fields = (
        ("credit_note_id", "cbc:ID"),
        ("issue_date", "cbc:IssueDate"),
        ("credit_note_type_code", "cbc:CreditNoteTypeCode"),
        ("profile_id", "cbc:ProfileID"),
        ("buyer_reference", "cbc:BuyerReference"),
    )
    for name, xpath in header_fields:
        setattr(credit_note, name, _text(root, xpath))
        credit_note.xml_lines[name] = _line(_first(root, xpath))

    # BT-5 : texte brut (None = absent), comparé tel quel par BR-CO-15.
    credit_note.document_currency_code = _raw_text(root, "cbc:DocumentCurrencyCode")
    credit_note.xml_lines["document_currency_code"] = _line(_first(root, "cbc:DocumentCurrencyCode"))

    # BT-6 : texte brut (None = absent, '' = vide), comparé tel quel par BR-53.
    credit_note.tax_currency_code = _raw_text(root, "cbc:TaxCurrencyCode")
    credit_note.xml_lines["tax_currency_code"] = _line(_first(root, "cbc:TaxCurrencyCode"))

    # BT-24 : texte brut, sans normalisation (marqueur du profil).
    credit_note.customization_id = _raw_text(root, "cbc:CustomizationID")
    credit_note.xml_lines["customization_id"] = _line(_first(root, "cbc:CustomizationID"))

    credit_note.declared_ubl_version_texts = [
        _element_value(node) for node in root.xpath("cbc:UBLVersionID", namespaces=NS)
    ]
    credit_note.notes = [
        _element_value(node).strip() for node in root.xpath("cbc:Note", namespaces=NS)
        if _element_value(node).strip()
    ]

    # --- Parties ---
    credit_note.seller = _party(_first(root, "cac:AccountingSupplierParty/cac:Party"))
    credit_note.buyer = _party(_first(root, "cac:AccountingCustomerParty/cac:Party"))

    # --- Références et période ---
    credit_note.billing_references = [
        BillingReference(
            invoice_id=_text(node, "cac:InvoiceDocumentReference/cbc:ID"),
            issue_date=_text(node, "cac:InvoiceDocumentReference/cbc:IssueDate"),
            source_line=_line(node),
        )
        for node in root.xpath("cac:BillingReference", namespaces=NS)
    ]
    credit_note.order_reference_id = _text(root, "cac:OrderReference/cbc:ID")
    # Chaque cac:InvoicePeriod du document, où qu'il soit (R14-FINAL). `period`
    # reste la première période de niveau document (même objet).
    credit_note.all_periods = [
        _period(node, root) for node in root.xpath(".//cac:InvoicePeriod", namespaces=NS)
    ]
    document_periods = [p for p in credit_note.all_periods if p.location.document_level]
    credit_note.period = document_periods[0] if document_periods else None

    # --- Moyens de paiement de niveau document (R14 lot 4) ---
    # Chaque cac:PaymentMeans, cbc:PaymentID et cbc:PaymentMeansCode du document
    # (les assertions les visent où qu'ils soient).
    credit_note.payment_means = [
        _payment_means(node, root) for node in root.xpath(".//cac:PaymentMeans", namespaces=NS)
    ]
    credit_note.all_payment_ids = [
        _element_value(node) for node in root.xpath(".//cbc:PaymentID", namespaces=NS)
    ]
    credit_note.all_payment_means_codes = [
        _element_value(node) for node in root.xpath(".//cbc:PaymentMeansCode", namespaces=NS)
    ]

    # --- Taxes, remises/charges et totaux de niveau document ---
    # Chaque cac:TaxTotal du document, où qu'il soit (R14-FINAL) : aucune
    # occurrence n'est laissée de côté. `tax_totals` en est la vue de niveau
    # document (mêmes objets).
    credit_note.all_tax_totals = [
        _tax_total(node, root) for node in root.xpath(".//cac:TaxTotal", namespaces=NS)
    ]
    credit_note.tax_totals = [t for t in credit_note.all_tax_totals if t.location.document_level]
    credit_note.allowance_charges = [
        _allowance_charge(node) for node in root.xpath("cac:AllowanceCharge", namespaces=NS)
    ]
    credit_note.monetary_total = _monetary_total(_first(root, "cac:LegalMonetaryTotal"))

    # --- Catégories de TVA où que ce soit dans le document (R14 lot 5, BR-E-01) ---
    credit_note.tax_category_codes = [
        _category_occurrence(node, root) for node in root.xpath(".//cac:TaxCategory", namespaces=NS)
    ]
    credit_note.classified_tax_category_codes = [
        _category_occurrence(node, root) for node in root.xpath(".//cac:ClassifiedTaxCategory", namespaces=NS)
    ]

    # --- Lignes d'avoir ---
    credit_note.lines = [
        _credit_note_line(node) for node in root.xpath("cac:CreditNoteLine", namespaces=NS)
    ]

    # --- R20, lot 1 : données lues par les règles Peppol de l'avoir (ajout) ---
    # Mêmes contextes que les assertions : chaque élément visé, où qu'il soit
    # dans le document (les contextes Peppol sont des chemins relatifs). Rien de
    # ce qui précède n'est modifié.
    credit_note.document_contexts = [
        _document_context(node, root) for node in root.iter(*_DOCUMENT_ELEMENTS)
    ]
    credit_note.supplier_parties = [
        _party_occurrence(node, root)
        for node in root.xpath(".//cac:AccountingSupplierParty/cac:Party", namespaces=NS)
    ]
    credit_note.customer_parties = [
        _party_occurrence(node, root)
        for node in root.xpath(".//cac:AccountingCustomerParty/cac:Party", namespaces=NS)
    ]
    credit_note.tax_currency_code_occurrences = [
        _tax_currency_code_occurrence(node, root)
        for node in root.xpath(".//cbc:TaxCurrencyCode", namespaces=NS)
    ]
    credit_note.amount_occurrences = [
        _amount_occurrence(node, root) for node in root.iter(*_AMOUNT_TAGS)
    ]

    # --- R20, lot 2 : remises, charges et lignes lues par les règles Peppol (ajout) ---
    # Contextes des assertions : remises et charges d'un élément de document ou
    # d'une de ses lignes de niveau document (chemins à deux niveaux) ; toute
    # ligne et toute quantité de base de prix, où qu'elles soient (chemins
    # relatifs). Rien de ce qui précède n'est modifié.
    credit_note.allowance_charge_contexts = _allowance_charge_contexts(root)
    credit_note.line_contexts = [
        _line_context(node, root) for node in root.iter(*_PEPPOL_LINE_TAGS)
    ]
    credit_note.price_base_quantities = [
        _price_base_quantity(node, root)
        for node in root.xpath(".//cac:Price/cbc:BaseQuantity[@unitCode]", namespaces=NS)
    ]

    # --- R20, lot 3 : données lues par les compléments syntaxiques et les listes de codes (ajout) ---
    # Dates, éléments vides, codes de motif, codes de période et pièces jointes :
    # où qu'ils soient (contextes relatifs ou « //* »), à la profondeur exacte que
    # fixe chaque contexte. Pays des parties : depuis la racine du fichier
    # (« /*/… »). Références de document : de chaque ligne déjà relevée (même
    # ordre du document), de chaque élément CreditNote. Rien de ce qui précède
    # n'est modifié (les lignes reçoivent seulement leur champ ajouté).
    credit_note.date_occurrences = [_date_occurrence(node, root) for node in root.iter(*_DATE_TAGS)]
    credit_note.empty_elements = _empty_elements(root)
    country = "cac:%s/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode"
    credit_note.supplier_country_codes = [
        _element_value(node) for node in root.xpath(country % "AccountingSupplierParty", namespaces=NS)]
    credit_note.customer_country_codes = [
        _element_value(node) for node in root.xpath(country % "AccountingCustomerParty", namespaces=NS)]
    line_nodes = list(root.iter(*_PEPPOL_LINE_TAGS))
    if len(line_nodes) != len(credit_note.line_contexts):
        raise ValueError("LINE_CONTEXTS_MISMATCH")          # défaillance technique, jamais une violation
    for node, line in zip(line_nodes, credit_note.line_contexts):
        line.document_references = _document_references(node, root, "cac:DocumentReference")
    credit_note.additional_reference_contexts = [
        _additional_reference_context(node, root) for node in root.iter(_CREDITNOTE_ROOT)
    ]
    credit_note.allowance_charge_reason_codes = _reason_code_occurrences(root)
    credit_note.period_description_codes = _period_description_codes(root)
    credit_note.embedded_documents = _embedded_documents(root)
    return credit_note
