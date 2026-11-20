# parsers/ubl_invoice_parser.py
# Parser UBL 2.1 Invoice des profils EN 16931 (R15) : remplit le modèle
# models.ubl_invoice.UblInvoice.
#
# Distinct de parsers/ubl_parser.py (service historique AIFE BASE, protégé et
# inchangé). Appelé uniquement après une validation XSD réussie contre le
# schéma OASIS UBL 2.1 Invoice. Lecture sécurisée (aucune entité résolue, aucun
# accès réseau). Le parser lit ; il ne valide ni ne corrige :
#   - les éléments d'en-tête sont lus comme enfants directs de la racine ;
#   - toutes les occurrences des éléments répétables sont conservées ;
#   - un montant illisible garde son texte source, une valeur absente reste
#     None, aucun signe n'est inversé ;
#   - aucune règle métier n'est évaluée (R16).
#
# Les blocs UBL communs à la facture et à l'avoir sont lus par les fonctions de
# lecture du parser de l'avoir (mêmes éléments cac/cbc). Seul ce qui dépend du
# type de document est défini ici : racine, ligne de facture, emplacements.

from typing import Optional

from lxml import etree

from models.credit_note import (
    BillingReference,
    CreditNoteTaxSubtotal,
    CreditNoteTaxTotal,
    DocumentPeriod,
    PaymentMeans,
    TaxCategoryOccurrence,
    XmlLocation,
)
from models.ubl_invoice import (
    UblAllowanceCharge,
    UblAllowanceChargeValues,
    UblAmountOccurrence,
    UblCodeOccurrence,
    UblDateOccurrence,
    UblDocumentContext,
    UblEmbeddedDocumentOccurrence,
    UblEmptyElement,
    UblInvoice,
    UblInvoiceLine,
    UblInvoiceTypeCodeOccurrence,
    UblLineContext,
    UblLineDocumentReference,
    UblPartyOccurrence,
    UblPartyTaxScheme,
    UblPartyTaxSchemeValues,
    UblPeriodDescriptionCode,
    UblPriceBaseQuantity,
    UblQuantityOccurrence,
    UblReasonCodeOccurrence,
    UblTaxCurrencyCodeOccurrence,
    UblTaxTotalOccurrence,
)
from parsers.ubl_creditnote_parser import (
    NS,
    NS_CREDITNOTE,
    _allowance_charge,
    _amount,
    _element_value,
    _first,
    _line,
    _monetary_total,
    _party,
    _quantity,
    _raw_text,
    _tax_category,
    _text,
    _text_or_empty,
)

NS_INVOICE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
_INVOICE_ROOT = f"{{{NS_INVOICE}}}Invoice"
_PREFIXES = {NS_INVOICE: "ubl", NS["cac"]: "cac", NS["cbc"]: "cbc"}
_LINE_TAG = "{%s}InvoiceLine" % NS["cac"]


class InvoiceParsingError(Exception):
    """Le document transmis au parser n'est pas un Invoice UBL."""


# ============================================================
# Emplacement des éléments répétables
# ============================================================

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


# ============================================================
# Blocs situés dans le document
# ============================================================

def _payment_means(node, root) -> PaymentMeans:
    account = _first(node, "cac:PayeeFinancialAccount")
    return PaymentMeans(
        code_raw=_raw_text(node, "cbc:PaymentMeansCode"),
        payment_ids=[_element_value(value) for value in node.xpath("cbc:PaymentID", namespaces=NS)],
        payee_account_present=account is not None,
        payee_account_id=_raw_text(account, "cbc:ID") if account is not None else None,
        payee_account_line=_line(account),
        source_line=_line(node),
        location=_location(node, root),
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


def _tax_total(node, root) -> CreditNoteTaxTotal:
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
        location=_location(node, root),
    )


def _category_occurrence(node, root) -> TaxCategoryOccurrence:
    return TaxCategoryOccurrence(
        code=_text_or_empty(node, "cbc:ID"),
        scheme=_text(node, "cac:TaxScheme/cbc:ID"),
        location=_location(node, root),
    )


def _allowance_charge_occurrence(node, root) -> UblAllowanceCharge:
    """Lit un cac:AllowanceCharge là où il se trouve (R16-a, lot 3) : indicateur,
    montant, chaque cac:TaxCategory et emplacement réel. R16-a, lot 5 : texte
    brut de chaque cbc:AllowanceChargeReason et de cbc:AllowanceChargeReasonCode
    ('' pour un élément présent et vide, qui existe)."""
    return UblAllowanceCharge(
        charge_indicator_raw=_text(node, "cbc:ChargeIndicator"),
        amount=_amount(node, "cbc:Amount"),
        tax_categories=[
            _tax_category(category) for category in node.xpath("cac:TaxCategory", namespaces=NS)
        ],
        location=_location(node, root),
        reasons=[_element_value(reason) for reason in node.xpath("cbc:AllowanceChargeReason", namespaces=NS)],
        reason_code=_raw_text(node, "cbc:AllowanceChargeReasonCode"),
    )


def _party_tax_scheme(node, root) -> UblPartyTaxScheme:
    """Lit un cac:PartyTaxScheme (R16-a, lot 3). cbc:CompanyID : texte brut, ''
    pour un élément présent et vide, None s'il est absent."""
    return UblPartyTaxScheme(
        company_id=_raw_text(node, "cbc:CompanyID"),
        tax_scheme_id=_text(node, "cac:TaxScheme/cbc:ID"),
        location=_location(node, root),
    )


def _invoice_line(node, root) -> UblInvoiceLine:
    """Lit une cac:InvoiceLine, de niveau document ou imbriquée : même lecture,
    avec l'emplacement réel de l'élément."""
    return UblInvoiceLine(
        line_id=_text(node, "cbc:ID"),
        invoiced_quantity=_quantity(node, "cbc:InvoicedQuantity"),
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
        location=_location(node, root),
        # R16-a, lot 3 : chaque catégorie de TVA de l'article (la première est
        # aussi `tax_category`).
        classified_tax_categories=[
            _tax_category(category)
            for category in node.xpath("cac:Item/cac:ClassifiedTaxCategory", namespaces=NS)
        ],
    )


# ============================================================
# R16-b, lot 1 — données lues par les règles Peppol (ajout)
# ============================================================
# Lecture seulement, là où l'assertion officielle vise l'élément : aucune de
# ces fonctions ne modifie ce que le parser lisait déjà. Les valeurs sont celles
# du modèle de données XPath : la valeur textuelle d'un élément réunit tous ses
# nœuds texte (un commentaire placé dans l'élément n'en fait pas partie), et
# « text() » désigne ses nœuds texte enfants, un par un.

_CREDITNOTE_ELEMENT = "{%s}CreditNote" % NS_CREDITNOTE
_DOCUMENT_ELEMENTS = (_INVOICE_ROOT, _CREDITNOTE_ELEMENT)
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
_OCCURRENCE_PREFIXES = dict(_PREFIXES)
_OCCURRENCE_PREFIXES[NS_CREDITNOTE] = "cn"


def _occurrence_name(node) -> str:
    name = etree.QName(node)
    prefix = _OCCURRENCE_PREFIXES.get(name.namespace)
    return f"{prefix}:{name.localname}" if prefix else name.localname


def _string_value(node) -> str:
    """Valeur textuelle de l'élément (XPath string()), telle quelle."""
    return str(node.xpath("string()"))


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
        raw_text=_string_value(node),
        currency_id=node.get("currencyID"),
        location=_location(node, root),
    )


def _document_context(node, root) -> UblDocumentContext:
    """Lit un élément de document (la racine, ou un Invoice / CreditNote placé
    plus bas) : ses enfants directs visés par les assertions Peppol."""
    def values(xpath):
        return [_string_value(child) for child in node.xpath(xpath, namespaces=NS)]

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
        # R16-b, lot 3 : chaque cbc:Note enfant direct (PEPPOL-EN16931-R002).
        note_locations=[_location(note, root) for note in node.xpath("cbc:Note", namespaces=NS)],
    )


def _party_occurrence(node, root) -> UblPartyOccurrence:
    return UblPartyOccurrence(
        endpoint_ids=[_string_value(endpoint) for endpoint in node.xpath("cbc:EndpointID", namespaces=NS)],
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
# R16-b, lot 2 — remises, charges et lignes lues par les règles Peppol (ajout)
# ============================================================
# Même principe que le lot 1 : lecture seulement, là où l'assertion officielle
# vise l'élément ; valeurs du modèle de données XPath (valeur textuelle entière
# d'un élément, nœuds texte un par un). Aucune de ces fonctions ne modifie ce
# que le parser lisait déjà.

_ALLOWANCE_CHARGE_TAG = "{%s}AllowanceCharge" % NS["cac"]
_CREDIT_NOTE_LINE_TAG = "{%s}CreditNoteLine" % NS["cac"]
_PRICE_LINE_TAGS = (_LINE_TAG, _CREDIT_NOTE_LINE_TAG)
# Ligne de niveau document de chaque élément de document : contextes
# « ubl-invoice:Invoice/cac:InvoiceLine/cac:AllowanceCharge » et
# « ubl-creditnote:CreditNote/cac:CreditNoteLine/cac:AllowanceCharge ».
_DOCUMENT_LINE_TAG = {_INVOICE_ROOT: _LINE_TAG, _CREDITNOTE_ELEMENT: _CREDIT_NOTE_LINE_TAG}


def _quantity_occurrence(node, root) -> UblQuantityOccurrence:
    return UblQuantityOccurrence(
        raw_text=_string_value(node), unit_code=node.get("unitCode"), location=_location(node, root))


def _allowance_charge_values(node, root, document=None, line=None) -> UblAllowanceChargeValues:
    """Lit un cac:AllowanceCharge : valeur textuelle de chacun de ses enfants
    visés par les assertions. `document` : élément de document dont il relève ;
    `line` : ligne dont il est un enfant direct."""
    indicators = node.xpath("cbc:ChargeIndicator", namespaces=NS)
    return UblAllowanceChargeValues(
        charge_indicators=[_string_value(indicator) for indicator in indicators],
        charge_indicator_text_nodes=[_text_nodes([indicator]) for indicator in indicators],
        multiplier_factors=[
            _string_value(factor) for factor in node.xpath("cbc:MultiplierFactorNumeric", namespaces=NS)],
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
    de cet élément (cac:InvoiceLine pour un Invoice, cac:CreditNoteLine pour un
    CreditNote). Une remise ou une charge de prix, ou d'une ligne placée
    ailleurs, n'y figure pas."""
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


def _line_context(node, root) -> UblLineContext:
    """Lit une ligne (cac:InvoiceLine ou cac:CreditNoteLine), où qu'elle soit :
    ce que lisent les variables de la règle de contexte des lignes."""
    return UblLineContext(
        element=_occurrence_name(node),
        line_ids=[_string_value(identifier) for identifier in node.xpath("cbc:ID", namespaces=NS)],
        line_extension_amounts=[
            _amount_occurrence(amount, root) for amount in node.xpath("cbc:LineExtensionAmount", namespaces=NS)],
        invoiced_quantities=[
            _quantity_occurrence(quantity, root) for quantity in node.xpath("cbc:InvoicedQuantity", namespaces=NS)],
        price_amounts=[
            _amount_occurrence(amount, root) for amount in node.xpath("cac:Price/cbc:PriceAmount", namespaces=NS)],
        base_quantities=[
            _quantity_occurrence(quantity, root)
            for quantity in node.xpath("cac:Price/cbc:BaseQuantity", namespaces=NS)],
        allowance_charges=[
            _allowance_charge_values(item, root, line=node)
            for item in node.xpath("cac:AllowanceCharge", namespaces=NS)],
        location=_location(node, root),
        # R16-b, lot 3 : références de document et catégories de TVA de la ligne
        # (PEPPOL-EN16931-R100, R101 ; UBL-SR-48).
        document_references=[
            UblLineDocumentReference(
                type_codes=[
                    _string_value(code) for code in reference.xpath("cbc:DocumentTypeCode", namespaces=NS)],
                location=_location(reference, root),
            )
            for reference in node.xpath("cac:DocumentReference", namespaces=NS)],
        classified_tax_category_locations=[
            _location(category, root)
            for category in node.xpath("cac:Item/cac:ClassifiedTaxCategory", namespaces=NS)],
        item_locations=[_location(item, root) for item in node.xpath("cac:Item", namespaces=NS)],
    )


def _price_base_quantity(node, root) -> UblPriceBaseQuantity:
    """Lit un cac:Price/cbc:BaseQuantity[@unitCode] et, dans l'élément qui porte
    le cac:Price (« ../.. »), les quantités auxquelles l'assertion le compare."""
    holder = node.getparent().getparent()
    return UblPriceBaseQuantity(
        raw_text=_string_value(node),
        unit_code=node.get("unitCode"),
        holder_element=_occurrence_name(holder) if holder is not None else None,
        holder_location=_location(holder, root) if holder is not None else None,
        holder_ids=(
            [_string_value(identifier) for identifier in holder.xpath("cbc:ID", namespaces=NS)]
            if holder is not None else []),
        invoiced_quantities=(
            [_quantity_occurrence(quantity, root) for quantity in holder.xpath("cbc:InvoicedQuantity", namespaces=NS)]
            if holder is not None else []),
        credited_quantity_count=(
            len(holder.xpath("cbc:CreditedQuantity", namespaces=NS)) if holder is not None else 0),
        location=_location(node, root),
    )


# ============================================================
# R16-b, lot 3 — données lues par les compléments syntaxiques (ajout)
# ============================================================
# Même principe que les lots 1 et 2 : lecture seulement, là où l'assertion
# officielle vise l'élément ; valeurs du modèle de données XPath. Aucune de ces
# fonctions ne modifie ce que le parser lisait déjà.

# Contexte de l'assertion PEPPOL-EN16931-F001 : six noms d'éléments de date.
_DATE_ELEMENT_NAMES = ("IssueDate", "DueDate", "TaxPointDate", "StartDate", "EndDate", "ActualDeliveryDate")
_DATE_TAGS = tuple("{%s}%s" % (NS["cbc"], name) for name in _DATE_ELEMENT_NAMES)
_PRICE_TAG = "{%s}Price" % NS["cac"]
_XML_SPACES = " \t\r\n"


def _is_element(node) -> bool:
    """Un élément (ni commentaire, ni instruction de traitement)."""
    return isinstance(node.tag, str)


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
        text_nodes=_text_nodes([node]), raw_text=_string_value(node), location=_location(node, root))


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
        value = _string_value(node)
        if value.strip(_XML_SPACES):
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


def _lexical_name(node) -> str:
    """Nom de l'élément tel qu'il est écrit dans le fichier (fonction XPath
    name()) : préfixe du document, deux-points, nom local."""
    local = etree.QName(node).localname
    return f"{node.prefix}:{local}" if node.prefix else local


def _amount_named_elements(root) -> list:
    """Chaque élément visé par le contexte de UBL-DT-01, dans l'ordre du
    document :
      //*[ends-with(name(), 'Amount') and not(ends-with(name(),'PriceAmount'))
          and not(ancestor::cac:Price/cac:AllowanceCharge)]
    Le nom est celui du fichier ; « ancestor::cac:Price/cac:AllowanceCharge »
    désigne les cac:AllowanceCharge enfants d'un cac:Price ancêtre : l'élément
    est écarté dès qu'un de ses ancêtres cac:Price en porte un."""
    found = []
    for node in root.iter():
        if not _is_element(node):
            continue
        name = _lexical_name(node)
        if not name.endswith("Amount") or name.endswith("PriceAmount"):
            continue
        if any(ancestor.tag == _PRICE_TAG and ancestor.find(_ALLOWANCE_CHARGE_TAG) is not None
               for ancestor in node.iterancestors()):
            continue
        found.append(_amount_occurrence(node, root))
    return found


def _party_tax_scheme_values(node, root) -> UblPartyTaxSchemeValues:
    return UblPartyTaxSchemeValues(
        company_ids=[_string_value(company) for company in node.xpath("cbc:CompanyID", namespaces=NS)],
        tax_scheme_ids=[
            [_string_value(identifier) for identifier in scheme.xpath("cbc:ID", namespaces=NS)]
            for scheme in node.xpath("cac:TaxScheme", namespaces=NS)],
        location=_location(node, root),
    )


# ============================================================
# R16-b, lot 4 — données lues par les règles de listes de codes (ajout)
# ============================================================
# Même principe que les lots 1 à 3 : lecture seulement, là où l'assertion
# officielle vise l'élément ; valeurs du modèle de données XPath (valeur
# textuelle entière d'un élément, nœuds texte un par un, attribut tel quel).
# Aucune de ces fonctions ne modifie ce que le parser lisait déjà.
#
# Profondeur des contextes (chemins relatifs : l'élément est visé où qu'il
# soit, mais son PARENT est imposé par le chemin) :
#   cac:AllowanceCharge[…]/cbc:AllowanceChargeReasonCode : le code est un enfant
#     direct d'un cac:AllowanceCharge ;
#   cac:InvoicePeriod/cbc:DescriptionCode : le code est un enfant direct d'un
#     cac:InvoicePeriod ;
#   cbc:InvoiceTypeCode : aucun parent imposé ;
#   cbc:EmbeddedDocumentBinaryObject[@mimeCode] : aucun parent imposé ;
#     l'attribut mimeCode doit exister.

_REASON_CODE_TAG = "{%s}AllowanceChargeReasonCode" % NS["cbc"]
_INVOICE_PERIOD_TAG = "{%s}InvoicePeriod" % NS["cac"]
_DESCRIPTION_CODE_TAG = "{%s}DescriptionCode" % NS["cbc"]
_INVOICE_TYPE_CODE_TAG = "{%s}InvoiceTypeCode" % NS["cbc"]
_EMBEDDED_DOCUMENT_TAG = "{%s}EmbeddedDocumentBinaryObject" % NS["cbc"]


def _element_parent(node):
    """Élément parent ; None pour la racine du fichier."""
    parent = node.getparent()
    return parent if parent is not None and _is_element(parent) else None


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
            raw_text=_string_value(node),
            charge_indicators=[
                _string_value(indicator) for indicator in item.xpath("cbc:ChargeIndicator", namespaces=NS)],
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
            raw_text=_string_value(node),
            holder_element=_occurrence_name(holder) if holder is not None else None,
            holder_location=_location(holder, root) if holder is not None else None,
            location=_location(node, root),
        ))
    return found


def _invoice_type_code_occurrence(node, root) -> UblInvoiceTypeCodeOccurrence:
    parent = _element_parent(node)
    return UblInvoiceTypeCodeOccurrence(
        raw_text=_string_value(node),
        parent=_occurrence_name(parent) if parent is not None else None,
        location=_location(node, root),
    )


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
                [_string_value(identifier) for identifier in holder.xpath("cbc:ID", namespaces=NS)]
                if holder is not None else []),
            holder_location=_location(holder, root) if holder is not None else None,
            location=_location(node, root),
        ))
    return found


# ============================================================
# R16-b, lot 5 — codes lus par les règles de listes de codes du noyau CEN (ajout)
# ============================================================
# Même principe que les lots 1 à 4 : lecture seulement, là où l'assertion
# officielle vise l'élément ; valeurs du modèle de données XPath (valeur
# textuelle entière d'un élément, attribut tel quel). Aucune de ces fonctions ne
# modifie ce que le parser lisait déjà.
#
# Profondeur des contextes du pattern « Codesmodel » du fichier de validation
# CEN (chemins relatifs : l'élément est visé où qu'il soit ; lorsqu'un chemin a
# deux niveaux, le PARENT est imposé, jamais le grand-parent) :
#   cbc:DocumentCurrencyCode                 : aucun parent imposé ;
#   cac:Country/cbc:IdentificationCode       : enfant direct d'un cac:Country
#     (le code d'un cac:OriginCountry relève d'une autre règle) ;
#   cac:PaymentMeans/cbc:PaymentMeansCode    : enfant direct d'un cac:PaymentMeans ;
#   cac:TaxCategory/cbc:ID                   : enfant direct d'un cac:TaxCategory ;
#   cac:ClassifiedTaxCategory/cbc:ID         : enfant direct d'un
#     cac:ClassifiedTaxCategory ;
#   cbc:TaxExemptionReasonCode               : aucun parent imposé ;
#   cbc:InvoicedQuantity[@unitCode] | cbc:BaseQuantity[@unitCode]
#     | cbc:CreditedQuantity[@unitCode]      : aucun parent imposé ; l'attribut
#     unitCode doit exister.

_CBC = "{%s}" % NS["cbc"]
_CAC = "{%s}" % NS["cac"]
_UNIT_CODE_TAGS = (_CBC + "InvoicedQuantity", _CBC + "BaseQuantity", _CBC + "CreditedQuantity")


def _ancestor_names(node) -> list:
    """Noms des éléments qui contiennent `node`, du parent à la racine."""
    return [_occurrence_name(ancestor) for ancestor in node.iterancestors()]


def _code_occurrence(node, root, value=None) -> UblCodeOccurrence:
    """`value` : valeur de l'attribut lu par l'assertion ; None lorsque
    l'assertion lit la valeur textuelle de l'élément."""
    return UblCodeOccurrence(
        element=_occurrence_name(node),
        value=_string_value(node) if value is None else value,
        ancestors=_ancestor_names(node),
        location=_location(node, root),
    )


def _code_occurrences(root, name: str, parent_name=None) -> list:
    """Chaque élément cbc:`name` du fichier, dans l'ordre du document ; avec
    `parent_name`, seulement ceux qui sont enfants directs d'un
    cac:`parent_name`."""
    found = []
    for node in root.iter(_CBC + name):
        if parent_name is not None:
            parent = _element_parent(node)
            if parent is None or parent.tag != _CAC + parent_name:
                continue
        found.append(_code_occurrence(node, root))
    return found


def _unit_code_occurrences(root) -> list:
    """Chaque quantité des trois noms visés qui porte un attribut unitCode, dans
    l'ordre du document ; `value` est la valeur de l'attribut, telle quelle."""
    return [_code_occurrence(node, root, node.get("unitCode"))
            for node in root.iter(*_UNIT_CODE_TAGS) if node.get("unitCode") is not None]


# ============================================================
# Point d'entrée
# ============================================================

def parse_ubl_invoice(filepath: str) -> UblInvoice:
    """Lit une facture UBL 2.1 déjà validée par le XSD et retourne un UblInvoice.

    Lève InvoiceParsingError si la racine n'est pas un Invoice UBL (le parser
    n'accepte jamais un avoir), et propage les erreurs de lecture XML : ce sont
    des défaillances techniques, pas des violations métier.
    """
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    root = etree.parse(filepath, parser).getroot()
    if root.tag != _INVOICE_ROOT:
        raise InvoiceParsingError("ROOT_IS_NOT_UBL_INVOICE")

    invoice = UblInvoice(raw_xml_path=filepath)

    # --- En-tête : enfants directs de la racine uniquement ---
    header_fields = (
        ("invoice_id", "cbc:ID"),
        ("issue_date", "cbc:IssueDate"),
        ("due_date", "cbc:DueDate"),
        ("invoice_type_code", "cbc:InvoiceTypeCode"),
        ("profile_id", "cbc:ProfileID"),
        ("buyer_reference", "cbc:BuyerReference"),
    )
    for name, xpath in header_fields:
        setattr(invoice, name, _text(root, xpath))
        invoice.xml_lines[name] = _line(_first(root, xpath))

    # BT-5, BT-6, BT-24 : texte brut, sans normalisation.
    for name, xpath in (
        ("document_currency_code", "cbc:DocumentCurrencyCode"),
        ("tax_currency_code", "cbc:TaxCurrencyCode"),
        ("customization_id", "cbc:CustomizationID"),
    ):
        setattr(invoice, name, _raw_text(root, xpath))
        invoice.xml_lines[name] = _line(_first(root, xpath))

    invoice.declared_ubl_version_texts = [
        _element_value(node) for node in root.xpath("cbc:UBLVersionID", namespaces=NS)
    ]
    invoice.notes = [
        _element_value(node).strip() for node in root.xpath("cbc:Note", namespaces=NS)
        if _element_value(node).strip()
    ]
    invoice.payment_terms_notes = [
        _element_value(node).strip() for node in root.xpath("cac:PaymentTerms/cbc:Note", namespaces=NS)
        if _element_value(node).strip()
    ]

    # --- Parties ---
    invoice.seller = _party(_first(root, "cac:AccountingSupplierParty/cac:Party"))
    invoice.buyer = _party(_first(root, "cac:AccountingCustomerParty/cac:Party"))

    # --- Références et périodes ---
    invoice.billing_references = [
        BillingReference(
            invoice_id=_text(node, "cac:InvoiceDocumentReference/cbc:ID"),
            issue_date=_text(node, "cac:InvoiceDocumentReference/cbc:IssueDate"),
            source_line=_line(node),
        )
        for node in root.xpath("cac:BillingReference", namespaces=NS)
    ]
    invoice.order_reference_id = _text(root, "cac:OrderReference/cbc:ID")
    # Chaque cac:InvoicePeriod du document, où qu'il soit ; `period` est la
    # première période de niveau document (même objet).
    invoice.all_periods = [
        _period(node, root) for node in root.xpath(".//cac:InvoicePeriod", namespaces=NS)
    ]
    document_periods = [p for p in invoice.all_periods if p.location.document_level]
    invoice.period = document_periods[0] if document_periods else None

    # --- Moyens de paiement : chaque occurrence du document ---
    invoice.payment_means = [
        _payment_means(node, root) for node in root.xpath(".//cac:PaymentMeans", namespaces=NS)
    ]
    invoice.all_payment_ids = [
        _element_value(node) for node in root.xpath(".//cbc:PaymentID", namespaces=NS)
    ]
    invoice.all_payment_means_codes = [
        _element_value(node) for node in root.xpath(".//cbc:PaymentMeansCode", namespaces=NS)
    ]

    # --- Taxes, remises/charges et totaux ---
    # Chaque cac:TaxTotal du document ; `tax_totals` en est la vue de niveau
    # document (mêmes objets).
    invoice.all_tax_totals = [
        _tax_total(node, root) for node in root.xpath(".//cac:TaxTotal", namespaces=NS)
    ]
    invoice.tax_totals = [t for t in invoice.all_tax_totals if t.location.document_level]
    invoice.allowance_charges = [
        _allowance_charge(node) for node in root.xpath("cac:AllowanceCharge", namespaces=NS)
    ]
    invoice.monetary_total = _monetary_total(_first(root, "cac:LegalMonetaryTotal"))

    # --- Catégories de TVA où que ce soit dans le document ---
    invoice.tax_category_codes = [
        _category_occurrence(node, root) for node in root.xpath(".//cac:TaxCategory", namespaces=NS)
    ]
    invoice.classified_tax_category_codes = [
        _category_occurrence(node, root) for node in root.xpath(".//cac:ClassifiedTaxCategory", namespaces=NS)
    ]

    # --- Lignes de facture ---
    # `lines` : enfants directs de la racine. `nested_lines` : chaque autre
    # cac:InvoiceLine du document (le schéma en autorise dans un cac:GoodsItem),
    # dans l'ordre du document, avec son chemin réel.
    invoice.lines = [
        _invoice_line(node, root) for node in root.xpath("cac:InvoiceLine", namespaces=NS)
    ]
    invoice.nested_lines = [
        _invoice_line(node, root) for node in root.xpath(".//cac:InvoiceLine", namespaces=NS)
        if node.getparent() is not root
    ]

    # --- R16-a, lot 3 : données lues par BR-S-01, BR-S-02 et BR-S-08 ---
    # Mêmes axes que les assertions (« // » : où que ce soit dans le document).
    # R16-a, lot 5 : chaque remise ou charge porte aussi son motif et son code de
    # motif (BR-33, BR-38), et son emplacement dit si elle est de niveau document
    # (BR-32, BR-33, BR-37, BR-38).
    invoice.all_allowance_charges = [
        _allowance_charge_occurrence(node, root)
        for node in root.xpath(".//cac:AllowanceCharge", namespaces=NS)
    ]
    invoice.seller_tax_schemes = [
        _party_tax_scheme(node, root)
        for node in root.xpath(".//cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme", namespaces=NS)
    ]
    invoice.tax_representative_tax_schemes = [
        _party_tax_scheme(node, root)
        for node in root.xpath(".//cac:TaxRepresentativeParty/cac:PartyTaxScheme", namespaces=NS)
    ]

    # --- R16-b, lot 1 : données lues par les règles Peppol (ajout) ---
    # Mêmes contextes que les assertions : chaque élément visé, où qu'il soit
    # dans le document (les contextes Peppol sont des chemins relatifs).
    invoice.document_contexts = [
        _document_context(node, root) for node in root.iter(*_DOCUMENT_ELEMENTS)
    ]
    invoice.supplier_parties = [
        _party_occurrence(node, root)
        for node in root.xpath(".//cac:AccountingSupplierParty/cac:Party", namespaces=NS)
    ]
    invoice.customer_parties = [
        _party_occurrence(node, root)
        for node in root.xpath(".//cac:AccountingCustomerParty/cac:Party", namespaces=NS)
    ]
    invoice.tax_currency_code_occurrences = [
        _tax_currency_code_occurrence(node, root)
        for node in root.xpath(".//cbc:TaxCurrencyCode", namespaces=NS)
    ]
    invoice.amount_occurrences = [
        _amount_occurrence(node, root) for node in root.iter(*_AMOUNT_TAGS)
    ]

    # --- R16-b, lot 2 : remises, charges et lignes lues par les règles Peppol (ajout) ---
    # Contextes des assertions : remises et charges d'un élément de document ou
    # d'une de ses lignes de niveau document (chemins à deux niveaux) ; toute
    # ligne et toute quantité de base de prix, où qu'elles soient (chemins
    # relatifs).
    invoice.allowance_charge_contexts = _allowance_charge_contexts(root)
    invoice.line_contexts = [
        _line_context(node, root) for node in root.iter(*_PRICE_LINE_TAGS)
    ]
    invoice.price_base_quantities = [
        _price_base_quantity(node, root)
        for node in root.xpath(".//cac:Price/cbc:BaseQuantity[@unitCode]", namespaces=NS)
    ]

    # --- R16-b, lot 3 : données lues par les compléments syntaxiques (ajout) ---
    # Dates, éléments vides et éléments de montant : où qu'ils soient (contextes
    # relatifs ou « //* »). Pays et enregistrements fiscaux des parties : depuis
    # la racine du fichier (« /*/… », contexte « /ubl:Invoice »).
    invoice.date_occurrences = [_date_occurrence(node, root) for node in root.iter(*_DATE_TAGS)]
    invoice.empty_elements = _empty_elements(root)
    invoice.amount_named_elements = _amount_named_elements(root)
    country = "cac:%s/cac:Party/cac:PostalAddress/cac:Country/cbc:IdentificationCode"
    invoice.supplier_country_codes = [
        _string_value(node) for node in root.xpath(country % "AccountingSupplierParty", namespaces=NS)]
    invoice.customer_country_codes = [
        _string_value(node) for node in root.xpath(country % "AccountingCustomerParty", namespaces=NS)]
    tax_scheme = "cac:%s/cac:Party/cac:PartyTaxScheme"
    invoice.root_supplier_tax_schemes = [
        _party_tax_scheme_values(node, root)
        for node in root.xpath(tax_scheme % "AccountingSupplierParty", namespaces=NS)]
    invoice.root_customer_tax_schemes = [
        _party_tax_scheme_values(node, root)
        for node in root.xpath(tax_scheme % "AccountingCustomerParty", namespaces=NS)]

    # --- R16-b, lot 4 : données lues par les règles de listes de codes (ajout) ---
    # Codes de motif des remises et des charges, codes de description des
    # périodes de facturation, codes de type de facture et types de fichier des
    # pièces jointes : où qu'ils soient (contextes relatifs), à la profondeur
    # exacte que fixe chaque contexte.
    invoice.allowance_charge_reason_codes = _reason_code_occurrences(root)
    invoice.period_description_codes = _period_description_codes(root)
    invoice.invoice_type_code_occurrences = [
        _invoice_type_code_occurrence(node, root) for node in root.iter(_INVOICE_TYPE_CODE_TAG)]
    invoice.embedded_documents = _embedded_documents(root)

    # --- R16-b, lot 5 : codes lus par les règles de listes de codes du noyau CEN (ajout) ---
    # Codes de devise du document, de pays, de moyen de paiement, de catégorie
    # de TVA, de motif d'exonération et d'unité de mesure : où qu'ils soient
    # (contextes relatifs), à la profondeur exacte que fixe chaque contexte.
    invoice.document_currency_code_occurrences = _code_occurrences(root, "DocumentCurrencyCode")
    invoice.country_code_occurrences = _code_occurrences(root, "IdentificationCode", "Country")
    invoice.payment_means_code_occurrences = _code_occurrences(root, "PaymentMeansCode", "PaymentMeans")
    invoice.tax_category_id_occurrences = _code_occurrences(root, "ID", "TaxCategory")
    invoice.classified_tax_category_id_occurrences = _code_occurrences(root, "ID", "ClassifiedTaxCategory")
    invoice.tax_exemption_reason_code_occurrences = _code_occurrences(root, "TaxExemptionReasonCode")
    invoice.unit_code_occurrences = _unit_code_occurrences(root)
    return invoice
