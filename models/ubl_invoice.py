# models/ubl_invoice.py
# Modèle interne d'une facture UBL 2.1 (Invoice) des profils EN 16931 — R15.
#
# Modèle distinct de models/invoice.py (service historique AIFE BASE, protégé)
# et de models/credit_note.py (avoir) : une facture EN 16931 n'est représentée
# ni par le modèle AIFE, ni par un avoir déguisé. Les blocs communs aux deux
# types de document UBL (montants, parties, taxes, remises et charges, moyens
# de paiement, périodes, emplacements) sont les classes de données déjà
# définies pour l'avoir : mêmes éléments UBL, même lecture.
#
# Comme pour l'avoir, le modèle conserve ce que le document déclare réellement :
# toutes les occurrences des éléments répétables, le texte source de chaque
# montant, les signes tels quels ; une valeur absente reste None.
#
# Ce module ne contient que des données : aucune règle métier (R16).

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from models.credit_note import (
    AllowanceCharge,
    BillingReference,
    CreditNoteParty,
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


@dataclass
class UblInvoiceLine:
    """Ligne de facture (BG-25) : cac:InvoiceLine, jamais cac:CreditNoteLine.

    `location` (R16-a, lot 2) : emplacement réel de l'élément dans le document
    (chemin XML, ligne, niveau document ou non) ; None si le modèle n'a pas été
    rempli par le parser."""

    line_id: Optional[str] = None                               # BT-126
    invoiced_quantity: Optional[Quantity] = None                # BT-129 / BT-130
    line_extension_amount: Optional[MonetaryAmount] = None      # BT-131
    item_name: Optional[str] = None                             # BT-153
    price_amount: Optional[MonetaryAmount] = None               # BT-146
    base_quantity: Optional[Quantity] = None                    # BT-149 / BT-150
    tax_category: Optional[TaxCategory] = None                  # BG-30
    allowance_charges: List[AllowanceCharge] = field(default_factory=list)
    period: Optional[DocumentPeriod] = None                     # BG-26
    source_line: Optional[int] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblInvoice:
    """Facture UBL 2.1 telle que lue après une validation XSD réussie.

    Dans les emplacements (`XmlLocation`), le champ `credit_note_line` porte la
    position de la ligne de facture de niveau document qui contient l'élément,
    et `direct_child_of_line` vaut pour une cac:InvoiceLine."""

    # --- Identification (enfants directs de la racine) ---
    invoice_id: Optional[str] = None                # BT-1
    issue_date: Optional[str] = None                # BT-2
    due_date: Optional[str] = None                  # BT-9
    invoice_type_code: Optional[str] = None         # BT-3
    # BT-5 et BT-6 : texte brut (None = absent), comparé tel quel aux attributs
    # currencyID par les assertions.
    document_currency_code: Optional[str] = None
    tax_currency_code: Optional[str] = None
    customization_id: Optional[str] = None          # BT-24 (texte brut, sans normalisation)
    profile_id: Optional[str] = None                # BT-23
    buyer_reference: Optional[str] = None           # BT-10
    notes: List[str] = field(default_factory=list)  # BT-22
    # Texte brut de chaque cbc:UBLVersionID déclaré (une déclaration n'est pas
    # une preuve de version).
    declared_ubl_version_texts: List[str] = field(default_factory=list)

    # --- Parties ---
    seller: Optional[CreditNoteParty] = None        # BG-4
    buyer: Optional[CreditNoteParty] = None         # BG-7

    # --- Références et période ---
    billing_references: List[BillingReference] = field(default_factory=list)   # BG-3
    order_reference_id: Optional[str] = None        # BT-13
    period: Optional[DocumentPeriod] = None         # BG-14 (première période de niveau document)
    payment_terms_notes: List[str] = field(default_factory=list)               # BT-20

    # --- Catégories de TVA déclarées où que ce soit dans le document.
    # None = non déterminé (modèle non rempli par le parser).
    tax_category_codes: Optional[List[TaxCategoryOccurrence]] = None
    classified_tax_category_codes: Optional[List[TaxCategoryOccurrence]] = None

    # --- Occurrences répétables lues où qu'elles soient dans le document.
    # None = non déterminé (modèle non rempli par le parser).
    all_tax_totals: Optional[List[CreditNoteTaxTotal]] = None
    all_periods: Optional[List[DocumentPeriod]] = None
    all_payment_ids: Optional[List[str]] = None
    all_payment_means_codes: Optional[List[str]] = None

    # --- Moyens de paiement : chaque cac:PaymentMeans du document.
    payment_means: Optional[List[PaymentMeans]] = None

    # --- Taxes, remises/charges et totaux ---
    tax_totals: List[CreditNoteTaxTotal] = field(default_factory=list)
    allowance_charges: List[AllowanceCharge] = field(default_factory=list)
    monetary_total: Optional[MonetaryTotal] = None

    # --- Lignes ---
    # `lines` : les cac:InvoiceLine de niveau document (enfants directs de la
    # racine), dans l'ordre du document.
    lines: List[UblInvoiceLine] = field(default_factory=list)
    # R16-a, lot 2 — `nested_lines` : les cac:InvoiceLine qui ne sont PAS enfants
    # directs de la racine, dans l'ordre du document. Le schéma UBL 2.1 en
    # autorise à l'intérieur d'un cac:GoodsItem (par exemple sous
    # cac:Delivery/cac:Shipment), y compris à l'intérieur d'une autre ligne.
    # Une cac:SubInvoiceLine porte un autre nom : elle n'y figure pas.
    nested_lines: List[UblInvoiceLine] = field(default_factory=list)

    # --- Métadonnées de traitement ---
    syntax: str = "UBL"
    document_type: str = "Invoice"
    raw_xml_path: Optional[str] = None
    # Numéros de ligne XML des éléments d'en-tête (clé = nom du champ).
    xml_lines: Dict[str, Optional[int]] = field(default_factory=dict)

    @property
    def document_id(self) -> Optional[str]:
        """Identifiant du document pour le rapport (numéro de la facture)."""
        return self.invoice_id

    @property
    def all_lines(self) -> List[UblInvoiceLine]:
        """Toutes les cac:InvoiceLine du document (« //cac:InvoiceLine ») : les
        lignes de niveau document, puis les lignes imbriquées — chaque groupe
        dans l'ordre du document. Ce n'est pas l'ordre du document entre les
        deux groupes ; les règles qui lisent cette liste n'en dépendent pas."""
        return list(self.lines) + list(self.nested_lines)

    def get_nb_lines(self) -> int:
        return len(self.lines)
