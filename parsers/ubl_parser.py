# parsers/ubl_parser.py
# Parser UBL 2.1 — extrait les Business Terms et remplit le modèle Invoice

from lxml import etree
from models.invoice import Invoice, Party, TaxSubtotal, InvoiceLine, InvoicePeriod


# --- Namespaces UBL ---
NS = {
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
}


def _get_text(element, xpath: str) -> str | None:
    """
    Extrait le texte d'un élément via XPath.
    Retourne None si l'élément est absent ou vide.
    """
    result = element.xpath(xpath, namespaces=NS)
    if result:
        text = result[0].strip() if isinstance(result[0], str) else result[0].text
        if text:
            return text.strip()
    return None


def _get_float(element, xpath: str) -> float | None:
    """
    Extrait une valeur numérique via XPath.
    Retourne None si absent, vide ou non convertible en float.
    """
    text = _get_text(element, xpath)
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return text  # valeur brute pour que G1.14 puisse la détecter


def _sourceline(element, xpath: str, ns: dict) -> int | None:
    """
    Retourne le numéro de ligne XML (lxml sourceline) d'un élément.
    Retourne None si l'élément est absent.
    """
    result = element.xpath(xpath, namespaces=ns)
    if result and hasattr(result[0], "sourceline"):
        return result[0].sourceline
    return None


def parse_ubl(filepath: str) -> Invoice:
    """
    Parse un fichier XML UBL 2.1 et retourne un objet Invoice rempli.

    Paramètres :
      filepath : chemin vers le fichier XML UBL (déjà validé par check_file)

    Retourne :
      Un objet Invoice avec tous les champs extraits.
      Les champs absents dans le XML restent à None.
      invoice.xml_lines contient les numéros de ligne lxml pour chaque BT.

    Lève :
      Exception si le fichier ne peut pas être parsé.
    """

    # --- Chargement sécurisé (protection XXE) ---
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True
    )
    tree = etree.parse(filepath, parser)
    root = tree.getroot()

    # --- Création de l'objet Invoice ---
    invoice = Invoice(
        format_detected="UBL 2.1",
        raw_xml_path=filepath
    )

    # ============================================================
    # BLOC 1 : En-tête de la facture
    # ============================================================

    # BT-1 : Numéro de facture
    invoice.invoice_id = _get_text(root, ".//cbc:ID")
    invoice.xml_lines["invoice_id"] = _sourceline(root, ".//cbc:ID", NS)

    # BT-2 : Date d'émission
    invoice.issue_date = _get_text(root, "cbc:IssueDate")
    invoice.xml_lines["issue_date"] = _sourceline(root, "cbc:IssueDate", NS)

    # BT-3 : Type de document
    invoice.invoice_type_code = _get_text(root, "cbc:InvoiceTypeCode")
    invoice.xml_lines["invoice_type_code"] = _sourceline(
        root, "cbc:InvoiceTypeCode", NS
    )

    # BT-5 : Code devise
    invoice.currency_code = _get_text(root, "cbc:DocumentCurrencyCode")
    invoice.xml_lines["currency_code"] = _sourceline(
        root, "cbc:DocumentCurrencyCode", NS
    )

    # BT-24 : Identifiant de spécification
    invoice.customization_id = _get_text(root, "cbc:CustomizationID")
    invoice.xml_lines["customization_id"] = _sourceline(
        root, "cbc:CustomizationID", NS
    )

    # ============================================================
    # BLOC 2 : Vendeur (BG-4)
    # ============================================================

    supplier = root.xpath(
        ".//cac:AccountingSupplierParty/cac:Party", namespaces=NS
    )
    if supplier:
        s = supplier[0]
        invoice.seller = Party(
            name=_get_text(s, ".//cbc:RegistrationName"),
            siren=_get_text(s, ".//cbc:CompanyID"),
            country_code=(
                _get_text(s, ".//cac:PostalAddress/cbc:CountrySubentityCode")
                or _get_text(s, ".//cac:Country/cbc:IdentificationCode")
            ),
        )
        invoice.xml_lines["seller_country"] = _sourceline(
            s, ".//cac:Country/cbc:IdentificationCode", NS
        ) or _sourceline(
            s, ".//cac:PostalAddress/cbc:CountrySubentityCode", NS
        )

    # ============================================================
    # BLOC 3 : Acheteur (BG-7)
    # ============================================================

    customer = root.xpath(
        ".//cac:AccountingCustomerParty/cac:Party", namespaces=NS
    )
    if customer:
        c = customer[0]
        invoice.buyer = Party(
            name=_get_text(c, ".//cbc:RegistrationName"),
            siren=_get_text(c, ".//cbc:CompanyID"),
            country_code=(
                _get_text(c, ".//cac:PostalAddress/cbc:CountrySubentityCode")
                or _get_text(c, ".//cac:Country/cbc:IdentificationCode")
            ),
        )
        invoice.xml_lines["buyer_country"] = _sourceline(
            c, ".//cac:Country/cbc:IdentificationCode", NS
        ) or _sourceline(
            c, ".//cac:PostalAddress/cbc:CountrySubentityCode", NS
        )

    # ============================================================
    # BLOC 4 : TVA totale et ventilations
    # ============================================================

    invoice.total_tva = _get_float(root, "cac:TaxTotal/cbc:TaxAmount")
    invoice.xml_lines["total_tva"] = _sourceline(
        root, "cac:TaxTotal/cbc:TaxAmount", NS
    )

    invoice.total_tva_eur = _get_float(
        root, "cac:TaxTotal/cbc:TaxAmount[@currencyID='EUR']"
    )

    # Ventilations TVA (TaxSubtotal) — utilisées par BR-S-9
    for subtotal in root.xpath(".//cac:TaxSubtotal", namespaces=NS):
        ts = TaxSubtotal(
            taxable_amount=_get_float(subtotal, "cbc:TaxableAmount"),
            tax_amount=_get_float(subtotal, "cbc:TaxAmount"),
            tax_rate=_get_float(subtotal, ".//cbc:Percent"),
            tax_category=_get_text(subtotal, ".//cac:TaxCategory/cbc:ID"),
        )
        invoice.tax_subtotals.append(ts)

    # ============================================================
    # BLOC 5 : Totaux monétaires (LegalMonetaryTotal)
    # ============================================================

    invoice.total_ht = _get_float(
        root, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount"
    )
    invoice.xml_lines["total_ht"] = _sourceline(
        root, "cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", NS
    )

    invoice.total_ttc = _get_float(
        root, "cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount"
    )

    # ============================================================
    # BLOC 6 : Lignes de facture
    # ============================================================

    for line in root.xpath(".//cac:InvoiceLine", namespaces=NS):
        il = InvoiceLine(
            line_id=_get_text(line, "cbc:ID"),
            quantity=_get_float(line, "cbc:InvoicedQuantity"),
            unit_price=_get_float(line, ".//cac:Price/cbc:PriceAmount"),
            line_amount=_get_float(line, "cbc:LineExtensionAmount"),
        )
        invoice.invoice_lines.append(il)

    # ============================================================
    # BLOC 7 : Période de facturation (pour G6.25)
    # ============================================================

    period = root.xpath(".//cac:InvoicePeriod", namespaces=NS)
    if period:
        p = period[0]
        invoice.invoice_period = InvoicePeriod(
            start_date=_get_text(p, "cbc:StartDate"),
            end_date=_get_text(p, "cbc:EndDate"),
        )
        invoice.xml_lines["period_end_date"] = _sourceline(
            p, "cbc:EndDate", NS
        )

    return invoice