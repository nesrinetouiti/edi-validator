# models/credit_note.py
# Modèle interne d'un avoir UBL 2.1 (CreditNote) — R13.
#
# Modèle distinct de models/invoice.py : un avoir n'est jamais représenté comme
# une facture déguisée. Il conserve ce que le document déclare réellement :
#   - toutes les occurrences des éléments répétables (TaxTotal, TaxSubtotal,
#     AllowanceCharge, BillingReference, CreditNoteLine, notes) dans l'ordre du
#     document ;
#   - pour chaque montant : le texte source, la valeur Decimal lorsqu'elle est
#     lisible, la devise déclarée (currencyID) et la ligne XML ;
#   - les signes tels qu'ils figurent dans le document (aucune inversion).
# Une valeur absente reste None : elle n'est jamais remplacée par zéro.
#
# Ce module ne contient que des données : aucune règle métier, aucune
# validation, aucun calcul de cohérence (R14).

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    # R20, lot 1 : classes de données de la facture UBL (models/ubl_invoice.py),
    # réutilisées pour les données lues par les règles Peppol de l'avoir (mêmes
    # éléments UBL). Import pour l'annotation seulement : models/ubl_invoice.py
    # importe ce module, aucun import circulaire à l'exécution.
    from models.ubl_invoice import (
        UblAmountOccurrence,
        UblDocumentContext,
        UblPartyOccurrence,
        UblTaxCurrencyCodeOccurrence,
    )

if TYPE_CHECKING:
    # R20, lot 2 : classes de données de la facture UBL réutilisées pour les
    # remises, charges et quantités lues par les règles Peppol de l'avoir (même
    # lecture, mêmes éléments UBL). Import pour l'annotation seulement.
    from models.ubl_invoice import UblAllowanceChargeValues, UblQuantityOccurrence

if TYPE_CHECKING:
    # R20, lot 3 : classes de données de la facture UBL réutilisées pour les
    # dates, éléments vides, références de document, codes de motif, codes de
    # période et pièces jointes lus par les règles Peppol de l'avoir (même
    # lecture, mêmes éléments UBL). Import pour l'annotation seulement.
    from models.ubl_invoice import (
        UblDateOccurrence,
        UblEmbeddedDocumentOccurrence,
        UblEmptyElement,
        UblLineDocumentReference,
        UblPeriodDescriptionCode,
        UblReasonCodeOccurrence,
    )


@dataclass
class XmlLocation:
    """Emplacement réel d'un élément répétable dans le document (R14-FINAL).
    Sert à contrôler chaque occurrence là où l'assertion officielle la vise, et
    à la désigner sans ambiguïté."""

    path: str                                   # chemin XML réel (préfixes cn / cac / cbc, indices)
    line: Optional[int] = None
    document_level: bool = False                # enfant direct de la racine
    credit_note_line: Optional[int] = None      # position de la ligne d'avoir de niveau document qui le contient
    direct_child_of_line: bool = False          # enfant direct d'une cac:CreditNoteLine


@dataclass
class TaxCategoryOccurrence:
    """Une catégorie de TVA déclarée dans le document (cac:TaxCategory ou
    cac:ClassifiedTaxCategory) : code (None si cbc:ID absent, '' si vide),
    régime de taxe (cac:TaxScheme/cbc:ID) et emplacement."""

    code: Optional[str] = None
    scheme: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class MonetaryAmount:
    """Montant tel que déclaré. `value` vaut None si le texte n'est pas un
    nombre décimal lisible ; `raw_text` conserve toujours le texte source."""

    raw_text: str
    value: Optional[Decimal] = None
    currency_id: Optional[str] = None
    source_line: Optional[int] = None


@dataclass
class Quantity:
    """Quantité telle que déclarée (BT-129 CreditedQuantity, BT-149 BaseQuantity)."""

    raw_text: str
    value: Optional[Decimal] = None
    unit_code: Optional[str] = None
    source_line: Optional[int] = None


@dataclass
class CreditNoteParty:
    """Vendeur (BG-4) ou acheteur (BG-7)."""

    name: Optional[str] = None                 # cac:PartyName/cbc:Name
    registration_name: Optional[str] = None    # BT-27 / BT-44
    # R14 : texte brut de CHAQUE cac:PartyLegalEntity/cbc:RegistrationName, dans
    # l'ordre du document (une partie peut porter plusieurs entites legales).
    # None = non determine (modele non rempli par le parser), jamais « aucun ».
    registration_names: Optional[List[str]] = None
    company_id: Optional[str] = None           # BT-30 / BT-47 (PartyLegalEntity/CompanyID)
    vat_identifiers: List[str] = field(default_factory=list)   # PartyTaxScheme/CompanyID (toutes occurrences)
    endpoint_id: Optional[str] = None          # BT-34 / BT-49
    endpoint_scheme_id: Optional[str] = None
    country_code: Optional[str] = None         # BT-40 / BT-55
    source_line: Optional[int] = None
    # R14 — présence de cac:PostalAddress (BG-5 / BG-8), distincte de son
    # contenu : True si l'élément existe (même sans code pays), False s'il est
    # absent, None si le modèle n'a pas été rempli par le parser (présence non
    # déterminée — jamais interprétée comme une absence).
    postal_address_present: Optional[bool] = None
    postal_address_line: Optional[int] = None  # ligne XML de cac:PostalAddress


@dataclass
class BillingReference:
    """Référence à une facture antérieure (BG-3)."""

    invoice_id: Optional[str] = None           # BT-25
    issue_date: Optional[str] = None           # BT-26
    source_line: Optional[int] = None


@dataclass
class DocumentPeriod:
    """Période de facturation (BG-14)."""

    start_date: Optional[str] = None
    end_date: Optional[str] = None
    source_line: Optional[int] = None
    location: Optional[XmlLocation] = None


@dataclass
class PaymentMeans:
    """Un cac:PaymentMeans de niveau document (BG-16) — R14 lot 4. Les valeurs
    sont conservées telles que déclarées (texte brut, sans normalisation)."""

    code_raw: Optional[str] = None                 # BT-81 cbc:PaymentMeansCode ('' si vide)
    payment_ids: List[str] = field(default_factory=list)   # BT-83 cbc:PaymentID (toutes occurrences)
    payee_account_present: bool = False            # cac:PayeeFinancialAccount (BG-17) présent
    payee_account_id: Optional[str] = None         # BT-84 : None = cbc:ID absent, '' = vide
    payee_account_line: Optional[int] = None
    source_line: Optional[int] = None
    location: Optional[XmlLocation] = None


@dataclass
class TaxCategory:
    category_id: Optional[str] = None          # BT-118 / BT-151 / BT-95 / BT-102
    percent_raw: Optional[str] = None
    percent: Optional[Decimal] = None          # BT-119 / BT-152 / BT-96 / BT-103
    exemption_reason_code: Optional[str] = None
    exemption_reason: Optional[str] = None
    tax_scheme_id: Optional[str] = None


@dataclass
class CreditNoteTaxSubtotal:
    """Ventilation de TVA (BG-23)."""

    taxable_amount: Optional[MonetaryAmount] = None   # BT-116
    tax_amount: Optional[MonetaryAmount] = None       # BT-117
    category: Optional[TaxCategory] = None
    source_line: Optional[int] = None


@dataclass
class CreditNoteTaxTotal:
    """Un bloc cac:TaxTotal de niveau document. Un avoir peut en porter
    plusieurs (devise du document et devise de comptabilisation) : chacun est
    conservé avec la devise déclarée de son montant, sans choix arbitraire."""

    tax_amount: Optional[MonetaryAmount] = None       # BT-110 / BT-111 selon currencyID
    subtotals: List[CreditNoteTaxSubtotal] = field(default_factory=list)
    source_line: Optional[int] = None
    location: Optional[XmlLocation] = None


@dataclass
class AllowanceCharge:
    """Remise (BG-20 / BG-27) ou charge (BG-21 / BG-28). `charge_indicator_raw`
    est le texte source de cbc:ChargeIndicator ; `is_charge` vaut None si ce
    texte n'est ni « true » ni « false »."""

    charge_indicator_raw: Optional[str] = None
    is_charge: Optional[bool] = None
    amount: Optional[MonetaryAmount] = None
    base_amount: Optional[MonetaryAmount] = None
    percentage_raw: Optional[str] = None
    percentage: Optional[Decimal] = None
    reason: Optional[str] = None
    reason_code: Optional[str] = None
    category: Optional[TaxCategory] = None
    source_line: Optional[int] = None


@dataclass
class MonetaryTotal:
    """cac:LegalMonetaryTotal (BG-22). Chaque montant absent reste None."""

    line_extension_amount: Optional[MonetaryAmount] = None      # BT-106
    tax_exclusive_amount: Optional[MonetaryAmount] = None       # BT-109
    tax_inclusive_amount: Optional[MonetaryAmount] = None       # BT-112
    allowance_total_amount: Optional[MonetaryAmount] = None     # BT-107
    charge_total_amount: Optional[MonetaryAmount] = None        # BT-108
    prepaid_amount: Optional[MonetaryAmount] = None             # BT-113
    payable_rounding_amount: Optional[MonetaryAmount] = None    # BT-114
    payable_amount: Optional[MonetaryAmount] = None             # BT-115
    source_line: Optional[int] = None


@dataclass
class CreditNoteLine:
    """Ligne d'avoir (BG-25) : cac:CreditNoteLine, jamais cac:InvoiceLine."""

    line_id: Optional[str] = None                               # BT-126
    credited_quantity: Optional[Quantity] = None                # BT-129 / BT-130
    line_extension_amount: Optional[MonetaryAmount] = None      # BT-131
    item_name: Optional[str] = None                             # BT-153
    price_amount: Optional[MonetaryAmount] = None               # BT-146
    base_quantity: Optional[Quantity] = None                    # BT-149 / BT-150
    tax_category: Optional[TaxCategory] = None                  # BG-30
    allowance_charges: List[AllowanceCharge] = field(default_factory=list)
    period: Optional[DocumentPeriod] = None                     # BG-26
    source_line: Optional[int] = None


@dataclass
class CreditNoteLineContext:
    """R20, lot 2 (ajout) — une ligne, cac:CreditNoteLine ou cac:InvoiceLine, où
    qu'elle soit dans l'avoir (ligne de niveau document, ligne d'un document placé
    dans une extension), telle que la lisent les variables de la règle de contexte
    des lignes Peppol (PEPPOL-EN16931-R120, R121). Chaque liste porte CHAQUE
    occurrence de l'élément enfant, telle que déclarée ; [] s'il est absent.

    `element` : « cac:CreditNoteLine » ou « cac:InvoiceLine ». `line_ids` : valeur
    textuelle de chaque cbc:ID. `credited_quantities` : chaque cbc:CreditedQuantity
    (la racine étant un avoir, c'est la quantité que lit l'assertion, même pour une
    cac:InvoiceLine). `price_amounts`, `base_quantities` : chaque
    cac:Price/cbc:PriceAmount et chaque cac:Price/cbc:BaseQuantity.
    `allowance_charges` : chaque cac:AllowanceCharge enfant direct de la ligne."""

    element: str = "cac:CreditNoteLine"
    line_ids: List[str] = field(default_factory=list)
    line_extension_amounts: List["UblAmountOccurrence"] = field(default_factory=list)
    credited_quantities: List["UblQuantityOccurrence"] = field(default_factory=list)
    price_amounts: List["UblAmountOccurrence"] = field(default_factory=list)
    base_quantities: List["UblQuantityOccurrence"] = field(default_factory=list)
    allowance_charges: List["UblAllowanceChargeValues"] = field(default_factory=list)
    location: Optional[XmlLocation] = None
    # R20, lot 3 (ajout) — chaque cac:DocumentReference enfant direct de la ligne,
    # avec la valeur textuelle de chacun de ses cbc:DocumentTypeCode
    # (PEPPOL-EN16931-R100, R101). None = non déterminé (modèle non rempli par le
    # parser), jamais « aucune ».
    document_references: Optional[List["UblLineDocumentReference"]] = None


@dataclass
class CreditNoteAdditionalReferences:
    """R20, lot 3 (ajout) — un élément CreditNote, où qu'il soit dans l'avoir (la
    racine, ou un élément CreditNote placé dans une extension), tel que le lit
    l'assertion PEPPOL-EN16931-R080 : chacun de ses cac:AdditionalDocumentReference
    enfants directs, avec la valeur textuelle de chacun de ses cbc:DocumentTypeCode
    (`type_codes`) et son emplacement. Un élément Invoice n'est pas visé."""

    is_root: bool = False
    references: List["UblLineDocumentReference"] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class CreditNotePriceBaseQuantity:
    """R20, lot 2 (ajout) — un cac:Price/cbc:BaseQuantity qui porte un attribut
    unitCode, où qu'il soit dans l'avoir (PEPPOL-EN16931-R130), avec ce que
    l'assertion lit dans l'élément qui porte le cac:Price (« ../.. »).

    `unit_code` : attribut unitCode de la quantité de base, tel quel.
    `holder_element` : nom de l'élément qui porte le cac:Price
    (« cac:CreditNoteLine », « cac:SubCreditNoteLine »…) ; `holder_location` :
    son emplacement ; `holder_ids` : valeur textuelle de chacun de ses cbc:ID.
    `credited_quantities` : chaque cbc:CreditedQuantity de cet élément ;
    `invoiced_quantity_count` : nombre de ses cbc:InvoicedQuantity."""

    raw_text: str = ""
    unit_code: str = ""
    holder_element: Optional[str] = None
    holder_location: Optional[XmlLocation] = None
    holder_ids: List[str] = field(default_factory=list)
    credited_quantities: List["UblQuantityOccurrence"] = field(default_factory=list)
    invoiced_quantity_count: int = 0
    location: Optional[XmlLocation] = None


@dataclass
class CreditNote:
    """Avoir UBL 2.1 tel que lu après une validation XSD réussie."""

    # --- Identification (enfants directs de la racine) ---
    credit_note_id: Optional[str] = None            # BT-1
    issue_date: Optional[str] = None                # BT-2
    credit_note_type_code: Optional[str] = None     # BT-3
    # BT-5 : texte brut de cbc:DocumentCurrencyCode (None = absent) — BR-CO-15
    # compare cette valeur telle quelle aux attributs currencyID.
    document_currency_code: Optional[str] = None
    # BT-6 : texte brut de cbc:TaxCurrencyCode (None = absent, '' = vide) —
    # l'assertion BR-53 compare cette valeur telle quelle aux attributs currencyID.
    tax_currency_code: Optional[str] = None
    customization_id: Optional[str] = None          # BT-24 (texte brut, sans normalisation)
    profile_id: Optional[str] = None                # BT-23
    buyer_reference: Optional[str] = None           # BT-10
    notes: List[str] = field(default_factory=list)  # BT-22
    # Texte brut de chaque cbc:UBLVersionID déclaré (aucune conversion en
    # version « observée » : une déclaration n'est pas une preuve de version).
    declared_ubl_version_texts: List[str] = field(default_factory=list)

    # --- Parties ---
    seller: Optional[CreditNoteParty] = None        # BG-4
    buyer: Optional[CreditNoteParty] = None         # BG-7

    # --- Références et période ---
    billing_references: List[BillingReference] = field(default_factory=list)   # BG-3
    order_reference_id: Optional[str] = None        # BT-13
    period: Optional[DocumentPeriod] = None         # BG-14

    # --- Catégories de TVA déclarées où que ce soit dans le document (R14 lot 5,
    # BR-E-01 : //cac:TaxCategory et //cac:ClassifiedTaxCategory). Une entrée par
    # élément : (cbc:ID ou None s'il est absent, cac:TaxScheme/cbc:ID ou None).
    # None = non déterminé (modèle non rempli par le parser).
    tax_category_codes: Optional[List[TaxCategoryOccurrence]] = None
    classified_tax_category_codes: Optional[List[TaxCategoryOccurrence]] = None

    # --- Occurrences répétables lues où qu'elles soient dans le document
    # (R14-FINAL). None = non déterminé (modèle non rempli par le parser).
    #   all_tax_totals : chaque cac:TaxTotal (document, lignes, éléments imbriqués) ;
    #   all_periods    : chaque cac:InvoicePeriod ;
    #   all_payment_ids / all_payment_means_codes : texte brut de chaque
    #   cbc:PaymentID / cbc:PaymentMeansCode du document.
    all_tax_totals: Optional[List[CreditNoteTaxTotal]] = None
    all_periods: Optional[List[DocumentPeriod]] = None
    all_payment_ids: Optional[List[str]] = None
    all_payment_means_codes: Optional[List[str]] = None

    # --- Moyens de paiement (R14 lot 4) : chaque cac:PaymentMeans du document.
    # None = non déterminé (modèle non rempli par le parser), [] = aucun.
    payment_means: Optional[List[PaymentMeans]] = None

    # --- Taxes, remises/charges et totaux ---
    tax_totals: List[CreditNoteTaxTotal] = field(default_factory=list)
    allowance_charges: List[AllowanceCharge] = field(default_factory=list)
    monetary_total: Optional[MonetaryTotal] = None

    # --- Lignes ---
    lines: List[CreditNoteLine] = field(default_factory=list)

    # --- R20, lot 1 : données lues par les règles Peppol de l'avoir (ajout) ---
    # Mêmes classes et même lecture que la facture Peppol (models/ubl_invoice.py,
    # R16-b lot 1) : chaque occurrence visée par un contexte officiel, où qu'elle
    # soit dans le document (les contextes Peppol sont des chemins relatifs), avec
    # son emplacement réel. Aucun champ ci-dessus n'est modifié. None = non
    # déterminé (modèle non rempli par le parser), jamais « aucun ».
    #   document_contexts : chaque élément CreditNote ou Invoice (la racine, et
    #     tout élément de ce nom placé plus bas, dans une extension) ;
    #   supplier_parties / customer_parties : chaque cac:Party d'un
    #     cac:AccountingSupplierParty / cac:AccountingCustomerParty ;
    #   tax_currency_code_occurrences : chaque cbc:TaxCurrencyCode ;
    #   amount_occurrences : chaque élément de montant du contexte de
    #     PEPPOL-EN16931-R051, dans l'ordre du document.
    document_contexts: Optional[List["UblDocumentContext"]] = None
    supplier_parties: Optional[List["UblPartyOccurrence"]] = None
    customer_parties: Optional[List["UblPartyOccurrence"]] = None
    tax_currency_code_occurrences: Optional[List["UblTaxCurrencyCodeOccurrence"]] = None
    amount_occurrences: Optional[List["UblAmountOccurrence"]] = None

    # --- R20, lot 2 : remises, charges et lignes lues par les règles Peppol de
    # l'avoir (ajout ; aucun champ ci-dessus n'est modifié). None = non
    # déterminé (modèle non rempli par le parser), jamais « aucun ».
    #   allowance_charge_contexts : chaque cac:AllowanceCharge enfant direct d'un
    #     élément de document (CreditNote, Invoice), ou d'une de ses lignes de
    #     niveau document (contextes de PEPPOL-EN16931-R040 à R043) ;
    #   line_contexts : chaque cac:CreditNoteLine et chaque cac:InvoiceLine, où
    #     qu'elle soit (R120, R121) ;
    #   price_base_quantities : chaque cac:Price/cbc:BaseQuantity qui porte un
    #     attribut unitCode, où qu'il soit (R130).
    allowance_charge_contexts: Optional[List["UblAllowanceChargeValues"]] = None
    line_contexts: Optional[List[CreditNoteLineContext]] = None
    price_base_quantities: Optional[List[CreditNotePriceBaseQuantity]] = None

    # --- R20, lot 3 : données lues par les compléments syntaxiques et les listes
    # de codes Peppol de l'avoir (ajout ; aucun champ ci-dessus n'est modifié).
    # Mêmes classes et même lecture que la facture Peppol (models/ubl_invoice.py,
    # R16-b lots 3 et 4). None = non déterminé (modèle non rempli par le parser),
    # jamais « aucun ».
    #   date_occurrences : chaque élément de date du contexte de
    #     PEPPOL-EN16931-F001, où qu'il soit, dans l'ordre du document ;
    #   empty_elements : chaque élément sans enfant élément et sans contenu
    #     (contexte de PEPPOL-EN16931-R008), tout espace de noms ;
    #   supplier_country_codes / customer_country_codes : valeur textuelle de
    #     chaque code de pays de l'adresse postale du vendeur / de l'acheteur de la
    #     racine (variables de PEPPOL-EN16931-R002) ;
    #   additional_reference_contexts : chaque élément CreditNote et ses références
    #     de document additionnelles (PEPPOL-EN16931-R080) ;
    #   allowance_charge_reason_codes : chaque code de motif enfant direct d'un
    #     cac:AllowanceCharge (PEPPOL-EN16931-CL002, CL003) ;
    #   period_description_codes : chaque code de description enfant direct d'un
    #     cac:InvoicePeriod (PEPPOL-EN16931-CL006) ;
    #   embedded_documents : chaque pièce jointe qui porte un attribut mimeCode
    #     (PEPPOL-EN16931-CL001).
    # Les références de document d'une ligne (R100, R101) sont portées par
    # chaque ligne (CreditNoteLineContext.document_references).
    date_occurrences: Optional[List["UblDateOccurrence"]] = None
    empty_elements: Optional[List["UblEmptyElement"]] = None
    supplier_country_codes: Optional[List[str]] = None
    customer_country_codes: Optional[List[str]] = None
    additional_reference_contexts: Optional[List[CreditNoteAdditionalReferences]] = None
    allowance_charge_reason_codes: Optional[List["UblReasonCodeOccurrence"]] = None
    period_description_codes: Optional[List["UblPeriodDescriptionCode"]] = None
    embedded_documents: Optional[List["UblEmbeddedDocumentOccurrence"]] = None

    # --- Métadonnées de traitement ---
    syntax: str = "UBL"
    document_type: str = "CreditNote"
    raw_xml_path: Optional[str] = None
    # Numéros de ligne XML des éléments d'en-tête (clé = nom du champ).
    xml_lines: Dict[str, Optional[int]] = field(default_factory=dict)

    @property
    def document_id(self) -> Optional[str]:
        """Identifiant du document pour le rapport (numéro de l'avoir)."""
        return self.credit_note_id

    def get_nb_lines(self) -> int:
        return len(self.lines)
