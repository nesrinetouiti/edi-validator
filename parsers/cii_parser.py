# parsers/cii_parser.py
# Parser UN/CEFACT Cross Industry Invoice D16B (profil CII_D16B_INVOICE) — R17 :
# remplit le modèle models.cii_invoice.CiiInvoice.
#
# Appelé uniquement après une validation XSD réussie contre le schéma D16B
# (sous-ensemble SCRDM distribué par CEN/TC 434, variante non couplée). Parser
# propre à la syntaxe CII : il n'emprunte rien aux parsers UBL ni à Factur-X.
# Les chemins sont ceux du binding CEN de EN 16931 pour CII (assertions de la
# validation 1.3.16, relevé MAPPINGS_ET_DEPENDANCES du profil).
#
# Lecture sécurisée : aucune entité résolue, aucun accès réseau, aucune DTD
# chargée, tout DOCTYPE refusé. Le parser lit ; il ne valide ni ne corrige :
#   - toutes les occurrences des éléments répétables sont conservées, dans
#     l'ordre du document — jamais la première seule ;
#   - chaque valeur garde son texte source ; un montant garde sa devise
#     (attribut currencyID tel quel) et son emplacement ; aucun signe n'est
#     inversé, aucune valeur n'est normalisée ;
#   - aucune règle métier n'est évaluée (R18), aucun contrôle de cardinalité
#     n'est fait ici (gardes CII-SR-477..494 : R18).

import re
from decimal import Decimal
from typing import List, Optional

from lxml import etree

from models.cii_invoice import (
    CiiAllowanceCharge,
    CiiAmount,
    CiiChargeIndicator,
    CiiDateTimeElement,
    CiiDateTimeString,
    CiiExchangedDocument,
    CiiFinancialAccount,
    CiiInvoice,
    CiiLineItem,
    CiiLocation,
    CiiMonetarySummation,
    CiiNumeric,
    CiiParty,
    CiiPaymentMeans,
    CiiPostalAddress,
    CiiSpecificationParameter,
    CiiTaxRegistration,
    CiiText,
    CiiTradePrice,
    CiiTradeTax,
)

NS_RSM = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
NS_RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
NS_QDT = "urn:un:unece:uncefact:data:standard:QualifiedDataType:100"
NS_UDT = "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"
NS = {"rsm": NS_RSM, "ram": NS_RAM, "qdt": NS_QDT, "udt": NS_UDT}
_PREFIXES = {uri: prefix for prefix, uri in NS.items()}
_CII_ROOT = "{%s}CrossIndustryInvoice" % NS_RSM

_HEADER_SUMMATION = "SpecifiedTradeSettlementHeaderMonetarySummation"
_LINE_SUMMATION = "SpecifiedTradeSettlementLineMonetarySummation"
_AGREEMENT = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement"
_SETTLEMENT = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"

# Forme lexicale d'un décimal XSD (xsd:decimal : ni exposant, ni NaN, ni infini),
# après retrait des espaces XML de bord (facette whiteSpace=collapse du type).
_XSD_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_XML_SPACES = " \t\r\n"

# Termes métier EN 16931 cités par les assertions officielles du binding CEN
# pour les totaux de niveau document (BR-12 à BR-15, BR-CO-11, BR-CO-12,
# BR-CO-14, BR-CO-16). ram:TaxTotalAmount : le terme (BT-110 ou BT-111) dépend
# de la devise du montant ; il n'est pas choisi à la lecture.
_HEADER_SUMMATION_BT = {
    "LineTotalAmount": "BT-106",
    "AllowanceTotalAmount": "BT-107",
    "ChargeTotalAmount": "BT-108",
    "TaxBasisTotalAmount": "BT-109",
    "TaxTotalAmount": "BT-110/BT-111",
    "GrandTotalAmount": "BT-112",
    "TotalPrepaidAmount": "BT-113",
    "RoundingAmount": "BT-114",
    "DuePayableAmount": "BT-115",
}
_LINE_SUMMATION_BT = {"LineTotalAmount": "BT-131"}                      # BR-24
# Éléments de taxe : terme métier selon l'emplacement (BR-45 à BR-48 pour la
# ventilation de niveau document ; BR-S-01, BR-S-08 pour la ligne ; BR-32,
# BR-37 pour les remises et charges de niveau document).
_HEADER_TAX_BT = {
    "CalculatedAmount": "BT-117", "BasisAmount": "BT-116",
    "CategoryCode": "BT-118", "RateApplicablePercent": "BT-119",
}
_LINE_TAX_BT = {"CategoryCode": "BT-151", "RateApplicablePercent": "BT-152"}
_HEADER_ALLOWANCE_CHARGE_TAX_BT = {
    "CategoryCode": "BT-95/BT-102", "RateApplicablePercent": "BT-96/BT-103",
}
# Remise ou charge de niveau document (BR-31, BR-33, BR-36, BR-38) : le terme
# dépend de l'indicateur du même bloc.
_HEADER_ALLOWANCE_CHARGE_BT = {
    "ActualAmount": "BT-92/BT-99", "Reason": "BT-97/BT-104", "ReasonCode": "BT-98/BT-105",
}


class CiiParsingError(Exception):
    """Le document transmis au parser n'est pas une facture CII lisible."""


# ============================================================
# Lecture élémentaire
# ============================================================

def _secure_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False,
        dtd_validation=False, recover=False,
    )


def _name(node) -> str:
    """Nom de l'élément avec le préfixe du projet pour les espaces de noms CII."""
    qname = etree.QName(node)
    prefix = _PREFIXES.get(qname.namespace)
    return f"{prefix}:{qname.localname}" if prefix else qname.localname


def _parent_name(node) -> Optional[str]:
    parent = node.getparent()
    return _name(parent) if parent is not None else None


def _xml_path(node) -> str:
    """Chemin XML réel de l'élément, avec indice lorsque plusieurs frères
    portent le même nom."""
    parts = []
    while node is not None:
        parent = node.getparent()
        name = _name(node)
        if parent is not None:
            same = [child for child in parent if child.tag == node.tag]
            if len(same) > 1:
                name += "[%d]" % (1 + next(i for i, child in enumerate(same) if child is node))
        parts.append(name)
        node = parent
    return "/" + "/".join(reversed(parts))


def _location(node) -> CiiLocation:
    line = node.sourceline
    return CiiLocation(path=_xml_path(node), line=line if isinstance(line, int) and line > 0 else None)


def _string_value(node) -> str:
    """Valeur textuelle entière de l'élément, telle quelle (modèle de données
    XPath : tous ses nœuds texte réunis ; un commentaire n'en fait pas partie)."""
    return str(node.xpath("string()"))


def _decimal(text: str) -> Optional[Decimal]:
    """Decimal du texte s'il a la forme lexicale d'un décimal XSD ; None sinon.
    Seuls les espaces XML de bord sont retirés : le signe et les décimales
    écrites sont conservés."""
    candidate = text.strip(_XML_SPACES)
    return Decimal(candidate) if _XSD_DECIMAL.fullmatch(candidate) else None


def _children(node, local_name: str, namespace: str = NS_RAM) -> list:
    """CHAQUE enfant direct `local_name` de l'élément, dans l'ordre du document."""
    return node.findall("{%s}%s" % (namespace, local_name))


def _attributes(node) -> tuple:
    result = []
    for key, value in node.attrib.items():
        qname = etree.QName(key)
        prefix = _PREFIXES.get(qname.namespace) if qname.namespace else None
        result.append((f"{prefix}:{qname.localname}" if prefix else (key if qname.namespace else qname.localname), value))
    return tuple(result)


def _text(node, bt: Optional[str] = None) -> CiiText:
    return CiiText(
        element=_name(node), raw_text=_string_value(node), parent_element=_parent_name(node),
        attributes=_attributes(node), bt=bt, location=_location(node),
    )


def _texts(node, local_name: str, bt: Optional[str] = None, namespace: str = NS_RAM) -> List[CiiText]:
    return [_text(child, bt) for child in _children(node, local_name, namespace)]


def _amount(node, bt: Optional[str] = None) -> CiiAmount:
    raw = _string_value(node)
    return CiiAmount(
        element=_name(node), raw_text=raw, value=_decimal(raw),
        currency_id=node.get("currencyID"), parent_element=_parent_name(node),
        bt=bt, location=_location(node),
    )


def _amounts(node, local_name: str, bt: Optional[str] = None) -> List[CiiAmount]:
    return [_amount(child, bt) for child in _children(node, local_name)]


def _numeric(node, bt: Optional[str] = None, bt_unit_code: Optional[str] = None) -> CiiNumeric:
    raw = _string_value(node)
    return CiiNumeric(
        element=_name(node), raw_text=raw, value=_decimal(raw), unit_code=node.get("unitCode"),
        parent_element=_parent_name(node), bt=bt, bt_unit_code=bt_unit_code, location=_location(node),
    )


def _numerics(node, local_name: str, bt: Optional[str] = None,
              bt_unit_code: Optional[str] = None) -> List[CiiNumeric]:
    return [_numeric(child, bt, bt_unit_code) for child in _children(node, local_name)]


def _date_time_string(node, bt: Optional[str] = None) -> CiiDateTimeString:
    return CiiDateTimeString(
        raw_text=_string_value(node), format=node.get("format"),
        parent_element=_parent_name(node), bt=bt, location=_location(node),
    )


# ============================================================
# Blocs
# ============================================================

def _trade_tax(node, bt: Optional[dict] = None) -> CiiTradeTax:
    bt = bt or {}
    return CiiTradeTax(
        element=_name(node),
        parent_element=_parent_name(node),
        calculated_amounts=_amounts(node, "CalculatedAmount", bt.get("CalculatedAmount")),
        type_codes=_texts(node, "TypeCode"),
        basis_amounts=_amounts(node, "BasisAmount", bt.get("BasisAmount")),
        category_codes=_texts(node, "CategoryCode", bt.get("CategoryCode")),
        rate_applicable_percents=_numerics(node, "RateApplicablePercent", bt.get("RateApplicablePercent")),
        exemption_reasons=_texts(node, "ExemptionReason"),
        exemption_reason_codes=_texts(node, "ExemptionReasonCode"),
        location=_location(node),
    )


def _allowance_charge(node, bt: Optional[dict] = None, tax_bt: Optional[dict] = None) -> CiiAllowanceCharge:
    bt = bt or {}
    return CiiAllowanceCharge(
        element=_name(node),
        parent_element=_parent_name(node),
        charge_indicators=[
            CiiChargeIndicator(indicators=_texts(indicator, "Indicator", namespace=NS_UDT),
                               location=_location(indicator))
            for indicator in _children(node, "ChargeIndicator")
        ],
        calculation_percents=_numerics(node, "CalculationPercent"),
        basis_amounts=_amounts(node, "BasisAmount"),
        actual_amounts=_amounts(node, "ActualAmount", bt.get("ActualAmount")),
        reason_codes=_texts(node, "ReasonCode", bt.get("ReasonCode")),
        reasons=_texts(node, "Reason", bt.get("Reason")),
        category_trade_taxes=[_trade_tax(tax, tax_bt) for tax in _children(node, "CategoryTradeTax")],
        location=_location(node),
    )


def _party(node, name_bt: Optional[str], country_bt: Optional[str],
           registration_bt: Optional[str]) -> CiiParty:
    return CiiParty(
        element=_name(node),
        names=_texts(node, "Name", name_bt),
        postal_addresses=[
            CiiPostalAddress(country_ids=_texts(address, "CountryID", country_bt), location=_location(address))
            for address in _children(node, "PostalTradeAddress")
        ],
        tax_registrations=[
            CiiTaxRegistration(ids=_texts(registration, "ID", registration_bt), location=_location(registration))
            for registration in _children(node, "SpecifiedTaxRegistration")
        ],
        location=_location(node),
    )


def _monetary_summation(node, bt: dict) -> CiiMonetarySummation:
    """CHAQUE montant enfant direct du bloc, dans l'ordre du document."""
    return CiiMonetarySummation(
        element=_name(node),
        amounts=[
            _amount(child, bt.get(etree.QName(child).localname))
            for child in node
            if isinstance(child.tag, str) and _is_amount(child)
        ],
        location=_location(node),
    )


def _is_amount(node) -> bool:
    """Montant du schéma D16B : élément ram dont le nom se termine par
    « Amount » (dans ce schéma, ce sont exactement les éléments de type
    udt:AmountType — vérifié par test sur la copie du schéma)."""
    qname = etree.QName(node)
    return qname.namespace == NS_RAM and qname.localname.endswith("Amount")


def _payment_means(node) -> CiiPaymentMeans:
    return CiiPaymentMeans(
        type_codes=_texts(node, "TypeCode", "BT-81"),                       # BR-49
        payee_accounts=[
            CiiFinancialAccount(
                iban_ids=_texts(account, "IBANID", "BT-84"),               # BR-50
                proprietary_ids=_texts(account, "ProprietaryID", "BT-84"),
                location=_location(account),
            )
            for account in _children(node, "PayeePartyCreditorFinancialAccount")
        ],
        location=_location(node),
    )


def _trade_price(node, charge_amount_bt: Optional[str] = None) -> CiiTradePrice:
    return CiiTradePrice(
        element=_name(node),
        charge_amounts=_amounts(node, "ChargeAmount", charge_amount_bt),
        basis_quantities=_numerics(node, "BasisQuantity"),
        applied_allowance_charges=[
            _allowance_charge(item) for item in _children(node, "AppliedTradeAllowanceCharge")
        ],
        location=_location(node),
    )


def _line_item(node, position: int) -> CiiLineItem:
    line = CiiLineItem(position=position, location=_location(node))
    for document in _children(node, "AssociatedDocumentLineDocument"):
        line.line_ids.extend(_texts(document, "LineID", "BT-126"))          # BR-21
    for product in _children(node, "SpecifiedTradeProduct"):
        line.product_names.extend(_texts(product, "Name", "BT-153"))        # BR-25
    for agreement in _children(node, "SpecifiedLineTradeAgreement"):
        line.net_prices.extend(
            _trade_price(price, "BT-146") for price in _children(agreement, "NetPriceProductTradePrice")  # BR-26
        )
        line.gross_prices.extend(
            _trade_price(price) for price in _children(agreement, "GrossPriceProductTradePrice")
        )
    for delivery in _children(node, "SpecifiedLineTradeDelivery"):
        line.billed_quantities.extend(_numerics(delivery, "BilledQuantity", "BT-129", "BT-130"))  # BR-22, BR-23
    for settlement in _children(node, "SpecifiedLineTradeSettlement"):
        line.trade_taxes.extend(_trade_tax(tax, _LINE_TAX_BT) for tax in _children(settlement, "ApplicableTradeTax"))
        line.allowance_charges.extend(
            _allowance_charge(item) for item in _children(settlement, "SpecifiedTradeAllowanceCharge")
        )
        line.monetary_summations.extend(
            _monetary_summation(summation, _LINE_SUMMATION_BT)
            for summation in _children(settlement, _LINE_SUMMATION)
        )
    return line


# ============================================================
# Document
# ============================================================

def _everywhere(root, local_name: str, namespace: str = NS_RAM) -> list:
    """CHAQUE élément `local_name` du document, où qu'il soit, dans l'ordre du
    document (contexte « // » des assertions officielles)."""
    return list(root.iter("{%s}%s" % (namespace, local_name)))


def _invoice_id(document_ids: List[CiiText]) -> Optional[str]:
    """Numéro de facture du rapport : uniquement si le document en porte
    exactement un, non vide. Aucun choix entre plusieurs occurrences."""
    if len(document_ids) != 1:
        return None
    return document_ids[0].raw_text.strip(_XML_SPACES) or None


def parse_cii_invoice(filepath: str) -> CiiInvoice:
    """Lit une facture CII D16B déjà validée contre son schéma.

    Lève CiiParsingError si le fichier n'est pas un XML lisible, porte un
    DOCTYPE ou n'a pas la racine rsm:CrossIndustryInvoice."""
    try:
        tree = etree.parse(filepath, _secure_parser())
    except (etree.XMLSyntaxError, OSError) as exc:
        raise CiiParsingError("Document CII illisible.") from exc
    if tree.docinfo.doctype:
        raise CiiParsingError("Document CII refusé : déclaration DOCTYPE interdite.")
    root = tree.getroot()
    if root.tag != _CII_ROOT:
        raise CiiParsingError("La racine du document n'est pas rsm:CrossIndustryInvoice.")

    invoice = CiiInvoice()

    # ---- Contexte et en-tête (enfants directs de la racine) -------------------
    contexts = _children(root, "ExchangedDocumentContext", NS_RSM)
    documents = _children(root, "ExchangedDocument", NS_RSM)
    invoice.exchanged_document_contexts = len(contexts)
    invoice.exchanged_documents = len(documents)
    invoice.trade_transactions = len(_children(root, "SupplyChainTradeTransaction", NS_RSM))
    # R18, lot 7 (ajout) : emplacement de chaque transaction enfant direct de la racine (BR-16).
    invoice.transaction_locations = [
        _location(transaction) for transaction in _children(root, "SupplyChainTradeTransaction", NS_RSM)]
    for context in contexts:
        invoice.specification_parameters.extend(
            CiiSpecificationParameter(ids=_texts(parameter, "ID", "BT-24"), location=_location(parameter))  # BR-01
            for parameter in _children(context, "GuidelineSpecifiedDocumentContextParameter")
        )
    for document in documents:
        invoice.document_ids.extend(_texts(document, "ID", "BT-1"))                    # BR-02
        invoice.type_codes.extend(_texts(document, "TypeCode", "BT-3"))                # BR-04
        for issue in _children(document, "IssueDateTime"):
            invoice.issue_date_times.extend(
                _date_time_string(value, "BT-2") for value in _children(issue, "DateTimeString", NS_UDT)  # BR-03
            )
    invoice.invoice_id = _invoice_id(invoice.document_ids)
    # R18, lot 1 — ajouts : emplacement de la racine, et chaque rsm:ExchangedDocument
    # avec ses propres enfants (les listes ci-dessus restent lues comme avant).
    invoice.root_location = _location(root)
    invoice.exchanged_document_blocks = [
        CiiExchangedDocument(
            ids=_texts(document, "ID", "BT-1"),
            type_codes=_texts(document, "TypeCode", "BT-3"),
            issue_date_times=[
                CiiDateTimeElement(
                    element=_name(issue),
                    date_time_strings=[
                        _date_time_string(value, "BT-2") for value in _children(issue, "DateTimeString", NS_UDT)
                    ],
                    date_times=_texts(issue, "DateTime", namespace=NS_UDT),
                    location=_location(issue),
                )
                for issue in _children(document, "IssueDateTime")
            ],
            location=_location(document),
        )
        for document in documents
    ]

    # ---- Parties (accord commercial de niveau document) -----------------------
    for agreement in root.xpath(_AGREEMENT, namespaces=NS):
        invoice.seller_parties.extend(
            _party(party, "BT-27", "BT-40", "BT-31/BT-32")                             # BR-06, BR-09, BR-S-02
            for party in _children(agreement, "SellerTradeParty")
        )
        invoice.buyer_parties.extend(
            _party(party, "BT-44", "BT-55", None)                                      # BR-07, BR-11
            for party in _children(agreement, "BuyerTradeParty")
        )
        invoice.seller_tax_representative_parties.extend(
            _party(party, None, None, "BT-63")                                         # BR-S-02
            for party in _children(agreement, "SellerTaxRepresentativeTradeParty")
        )
        invoice.header_agreement_locations.append(_location(agreement))              # R18, lot 6 (ajout)

    # ---- Règlement de niveau document -----------------------------------------
    for settlement in root.xpath(_SETTLEMENT, namespaces=NS):
        invoice.invoice_currency_codes.extend(_texts(settlement, "InvoiceCurrencyCode", "BT-5"))  # BR-05
        invoice.tax_currency_codes.extend(_texts(settlement, "TaxCurrencyCode"))
        invoice.header_settlement_locations.append(_location(settlement))        # R18, lot 1 (ajout)
        # R18, lot 2 (ajout) : blocs de totaux de ce règlement — contexte, en chemin
        # absolu, des gardes de cardinalité (tous les montants, dans l'ordre du document).
        invoice.header_monetary_summations.extend(
            _monetary_summation(summation, _HEADER_SUMMATION_BT)
            for summation in _children(settlement, _HEADER_SUMMATION)
        )
        # R18, lot 4 (ajouts) : remises, charges et ventilations de TVA de ce règlement —
        # opérandes, en chemin absolu, des calculs BR-CO-11, BR-CO-12 et BR-CO-14.
        invoice.root_settlement_allowance_charges.extend(
            _allowance_charge(item, _HEADER_ALLOWANCE_CHARGE_BT, _HEADER_ALLOWANCE_CHARGE_TAX_BT)
            for item in _children(settlement, "SpecifiedTradeAllowanceCharge")
        )
        invoice.root_settlement_trade_taxes.extend(
            _trade_tax(tax, _HEADER_TAX_BT) for tax in _children(settlement, "ApplicableTradeTax")
        )
    # Contexte officiel « //ram:ApplicableHeaderTradeSettlement/… » : tout
    # élément de ce nom, où qu'il soit.
    for settlement in _everywhere(root, "ApplicableHeaderTradeSettlement"):
        invoice.header_trade_taxes.extend(
            _trade_tax(tax, _HEADER_TAX_BT) for tax in _children(settlement, "ApplicableTradeTax")
        )
        invoice.header_allowance_charges.extend(
            _allowance_charge(item, _HEADER_ALLOWANCE_CHARGE_BT, _HEADER_ALLOWANCE_CHARGE_TAX_BT)
            for item in _children(settlement, "SpecifiedTradeAllowanceCharge")
        )

    # ---- Où qu'ils soient dans le document ------------------------------------
    invoice.monetary_summations = [
        _monetary_summation(node, _HEADER_SUMMATION_BT) for node in _everywhere(root, _HEADER_SUMMATION)
    ]
    invoice.payment_means = [
        _payment_means(node) for node in _everywhere(root, "SpecifiedTradeSettlementPaymentMeans")
    ]
    invoice.line_items = [
        _line_item(node, position)
        for position, node in enumerate(_everywhere(root, "IncludedSupplyChainTradeLineItem"), start=1)
    ]
    # R18, lot 4 (ajout) : pour chaque bloc de totaux (même rang que `monetary_summations`),
    # les lignes de facture enfants directs de l'élément qui contient son règlement
    # (« ../../ram:IncludedSupplyChainTradeLineItem » de BR-CO-10) — les objets de `line_items`.
    line_nodes = _everywhere(root, "IncludedSupplyChainTradeLineItem")
    for node in _everywhere(root, _HEADER_SUMMATION):
        parent = node.getparent()
        holder = parent.getparent() if parent is not None else None
        siblings = _children(holder, "IncludedSupplyChainTradeLineItem") if holder is not None else []
        invoice.monetary_summation_line_items.append([
            line for line_node, line in zip(line_nodes, invoice.line_items)
            if any(line_node is sibling for sibling in siblings)
        ])
    for node in root.iter():
        if not isinstance(node.tag, str):
            continue
        qname = etree.QName(node)
        if qname.namespace == NS_RAM and qname.localname.endswith("Amount"):
            invoice.amounts.append(_amount(node))
        elif qname.namespace == NS_RAM and qname.localname.endswith("TradeTax"):
            invoice.trade_taxes.append(_trade_tax(node))
        elif qname.namespace == NS_RAM and qname.localname == "CountryID":
            invoice.country_ids.append(_text(node))
        elif qname.namespace == NS_UDT and qname.localname == "DateTimeString":
            invoice.date_time_strings.append(_date_time_string(node))
        # R18, lot 5 (ajouts) : contextes relatifs des règles de listes de codes BR-CL-01 et
        # BR-CL-04 — tout rsm:ExchangedDocument/ram:TypeCode, tout ram:InvoiceCurrencyCode.
        elif qname.namespace == NS_RSM and qname.localname == "ExchangedDocument":
            invoice.all_document_type_codes.extend(_texts(node, "TypeCode", "BT-3"))
        elif qname.namespace == NS_RAM and qname.localname == "InvoiceCurrencyCode":
            invoice.all_invoice_currency_codes.append(_text(node, "BT-5"))
    return invoice
