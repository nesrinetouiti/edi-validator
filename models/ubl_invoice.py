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
class UblPartyTaxScheme:
    """Un cac:PartyTaxScheme tel que déclaré (R16-a, lot 3 — BR-S-02) :
    enregistrement fiscal d'une partie.

    `company_id` : texte brut de cbc:CompanyID ; None si l'élément est absent,
    '' s'il est présent et vide (pour une assertion exists(...), un élément vide
    existe). `tax_scheme_id` : cac:TaxScheme/cbc:ID, espaces XML de bord
    retirés ; None s'il est absent ou vide."""

    company_id: Optional[str] = None
    tax_scheme_id: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblAllowanceCharge:
    """Un cac:AllowanceCharge du document, où qu'il soit (R16-a, lot 3 —
    BR-S-01, BR-S-08) : remise ou charge de niveau document, de ligne, ou
    placée dans un autre élément.

    `charge_indicator_raw` : texte de cbc:ChargeIndicator, espaces XML de bord
    retirés (le schéma admet « true », « false », « 1 » et « 0 ») ; None s'il
    est absent ou vide. `tax_categories` : CHAQUE cac:TaxCategory de l'élément
    (le schéma en autorise plusieurs), dans l'ordre du document.

    R16-a, lot 5 (BR-33, BR-38) — motif de la remise ou de la charge, tel que
    déclaré, pour une assertion exists(...) : un élément vide existe.
    `reasons` : texte brut de CHAQUE cbc:AllowanceChargeReason (le schéma en
    autorise plusieurs), '' pour un élément présent et vide ; [] s'il n'y en a
    aucun. `reason_code` : texte brut de cbc:AllowanceChargeReasonCode ; None
    si l'élément est absent, '' s'il est présent et vide."""

    charge_indicator_raw: Optional[str] = None
    amount: Optional[MonetaryAmount] = None                     # cbc:Amount (BT-92 / BT-99 au niveau document)
    tax_categories: List[TaxCategory] = field(default_factory=list)
    location: Optional[XmlLocation] = None
    reasons: List[str] = field(default_factory=list)            # BT-97 / BT-104 au niveau document
    reason_code: Optional[str] = None                           # BT-98 / BT-105 au niveau document


@dataclass
class UblAmountOccurrence:
    """Un montant du document, là où il se trouve (R16-b, lot 1 — règles Peppol
    PEPPOL-EN16931-R051 et R055).

    `element` : nom de l'élément (« cbc:PayableAmount ») ; `parent` : nom de
    l'élément qui le contient (« cac:LegalMonetaryTotal »).
    `parent_has_tax_subtotal` : pour un montant dont le parent est un
    cac:TaxTotal, True si ce total porte au moins une cac:TaxSubtotal, False
    sinon ; None pour tout autre parent. `raw_text` : valeur textuelle de
    l'élément, telle quelle. `currency_id` : attribut currencyID tel quel ;
    None si l'attribut est absent."""

    element: str
    parent: Optional[str] = None
    parent_has_tax_subtotal: Optional[bool] = None
    raw_text: str = ""
    currency_id: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblTaxTotalOccurrence:
    """Un cac:TaxTotal enfant direct d'un élément de document (R16-b, lot 1 —
    PEPPOL-EN16931-R053, R054, R055). `has_subtotals` : le total porte au moins
    une cac:TaxSubtotal. `tax_amounts` : CHAQUE cbc:TaxAmount enfant direct du
    total (le schéma en impose exactement un)."""

    has_subtotals: bool = False
    tax_amounts: List[UblAmountOccurrence] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class UblDocumentContext:
    """Un élément de document — Invoice ou CreditNote des espaces de noms UBL —
    présent dans le fichier (R16-b, lot 1) : la racine, et tout élément de ce
    nom placé plus bas (le schéma n'en admet qu'à l'intérieur d'une extension).
    C'est le contexte des assertions Peppol « ubl-creditnote:CreditNote |
    ubl-invoice:Invoice », qui lisent ses enfants directs.

    Chaque liste porte la valeur textuelle de CHAQUE occurrence de l'élément,
    telle quelle ('' pour un élément présent et vide) ; [] si l'élément est
    absent.

    `profile_ids` (PEPPOL-EN16931-R007) : valeur textuelle entière de chaque
    cbc:ProfileID enfant direct (tous ses nœuds texte réunis ; un commentaire
    placé dans l'élément n'en fait pas partie).
    `customization_id_text_nodes` (PEPPOL-EN16931-R004) : pour chaque
    cbc:CustomizationID enfant direct, la liste de ses nœuds texte, un par un
    (un commentaire placé dans l'élément en sépare deux ; [] pour un élément
    vide).
    `note_locations` (R16-b, lot 3 — PEPPOL-EN16931-R002) : emplacement de
    CHAQUE cbc:Note enfant direct, dans l'ordre du document (un élément vide
    existe et compte)."""

    is_root: bool = False
    profile_ids: List[str] = field(default_factory=list)                # cbc:ProfileID
    customization_id_text_nodes: List[List[str]] = field(default_factory=list)   # cbc:CustomizationID/text()
    buyer_references: List[str] = field(default_factory=list)          # cbc:BuyerReference
    order_reference_ids: List[str] = field(default_factory=list)       # cac:OrderReference/cbc:ID
    document_currency_codes: List[str] = field(default_factory=list)   # cbc:DocumentCurrencyCode
    tax_currency_codes: List[str] = field(default_factory=list)        # cbc:TaxCurrencyCode
    tax_totals: List[UblTaxTotalOccurrence] = field(default_factory=list)   # cac:TaxTotal
    location: Optional[XmlLocation] = None
    note_locations: List[XmlLocation] = field(default_factory=list)    # cbc:Note


@dataclass
class UblPartyOccurrence:
    """Un cac:Party placé dans un cac:AccountingSupplierParty ou un
    cac:AccountingCustomerParty, où qu'il soit dans le document (R16-b, lot 1 —
    PEPPOL-EN16931-R010, R020). `endpoint_ids` : valeur textuelle de CHAQUE
    cbc:EndpointID enfant direct ('' pour un élément présent et vide) ; [] si
    l'élément est absent."""

    endpoint_ids: List[str] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class UblTaxCurrencyCodeOccurrence:
    """Un cbc:TaxCurrencyCode, où qu'il soit dans le document (R16-b, lot 1 —
    PEPPOL-EN16931-R005). `text_nodes` : ses nœuds texte enfants, dans l'ordre
    (un commentaire placé dans l'élément en sépare deux ; [] pour un élément
    vide). `sibling_document_currency_text_nodes` : les nœuds texte de CHAQUE
    cbc:DocumentCurrencyCode porté par le même élément parent ([] s'il n'y en a
    aucun ou s'il est vide). `sibling_document_currency_count` : nombre de ces
    éléments cbc:DocumentCurrencyCode (None = non déterminé)."""

    text_nodes: List[str] = field(default_factory=list)
    sibling_document_currency_text_nodes: List[str] = field(default_factory=list)
    sibling_document_currency_count: Optional[int] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblQuantityOccurrence:
    """Une quantité telle que déclarée, là où elle se trouve (R16-b, lot 2 —
    PEPPOL-EN16931-R120, R121, R130) : cbc:InvoicedQuantity, cbc:CreditedQuantity
    ou cbc:BaseQuantity. `raw_text` : valeur textuelle de l'élément, telle
    quelle (tous ses nœuds texte réunis). `unit_code` : attribut unitCode tel
    quel ; None si l'attribut est absent."""

    raw_text: str = ""
    unit_code: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblAllowanceChargeValues:
    """Un cac:AllowanceCharge avec la valeur textuelle de chacun de ses enfants
    lus par les règles Peppol (R16-b, lot 2 — PEPPOL-EN16931-R040, R041, R042,
    R043, R120). Chaque liste porte CHAQUE occurrence de l'élément enfant, dans
    l'ordre du document ; [] si l'élément est absent.

    `charge_indicators` : valeur textuelle entière de chaque
    cbc:ChargeIndicator. `charge_indicator_text_nodes` : pour chaque
    cbc:ChargeIndicator, la liste de ses nœuds texte, un par un (un commentaire
    placé dans l'élément en sépare deux ; [] pour un élément vide).
    `multiplier_factors` : valeur textuelle de chaque
    cbc:MultiplierFactorNumeric. `amounts`, `base_amounts` : chaque cbc:Amount,
    chaque cbc:BaseAmount (texte, devise, emplacement).

    Situation de l'élément : `document_is_root` — l'élément de document
    (Invoice ou CreditNote) dont il relève est la racine du fichier ; None si
    l'élément ne relève d'aucun élément de document. `line_location` :
    emplacement de la ligne (cac:InvoiceLine, cac:CreditNoteLine) dont il est
    un enfant direct ; None pour une remise ou une charge de niveau document.
    `line_element` : nom de cette ligne (« cac:InvoiceLine »), None sinon."""

    charge_indicators: List[str] = field(default_factory=list)
    charge_indicator_text_nodes: List[List[str]] = field(default_factory=list)
    multiplier_factors: List[str] = field(default_factory=list)
    amounts: List[UblAmountOccurrence] = field(default_factory=list)
    base_amounts: List[UblAmountOccurrence] = field(default_factory=list)
    document_is_root: Optional[bool] = None
    line_location: Optional[XmlLocation] = None
    line_element: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblLineContext:
    """Une ligne — cac:InvoiceLine ou cac:CreditNoteLine — où qu'elle soit dans
    le fichier (R16-b, lot 2 — PEPPOL-EN16931-R120, R121) : ligne de niveau
    document, ligne imbriquée, ligne placée dans une extension. Chaque liste
    porte CHAQUE occurrence de l'élément enfant, telle que déclarée.

    `element` : « cac:InvoiceLine » ou « cac:CreditNoteLine ». `line_ids` :
    valeur textuelle de chaque cbc:ID. `price_amounts`, `base_quantities` :
    chaque cac:Price/cbc:PriceAmount et chaque cac:Price/cbc:BaseQuantity.
    `allowance_charges` : chaque cac:AllowanceCharge enfant direct de la
    ligne.

    R16-b, lot 3 (PEPPOL-EN16931-R100, R101, UBL-SR-48) :
    `document_references` : chaque cac:DocumentReference enfant direct de la
    ligne ; `classified_tax_category_locations` : emplacement de chaque
    cac:Item/cac:ClassifiedTaxCategory de la ligne ; `item_locations` :
    emplacement de chaque cac:Item enfant direct (le schéma en impose un)."""

    element: str = "cac:InvoiceLine"
    line_ids: List[str] = field(default_factory=list)
    line_extension_amounts: List[UblAmountOccurrence] = field(default_factory=list)   # cbc:LineExtensionAmount
    invoiced_quantities: List[UblQuantityOccurrence] = field(default_factory=list)    # cbc:InvoicedQuantity
    price_amounts: List[UblAmountOccurrence] = field(default_factory=list)
    base_quantities: List[UblQuantityOccurrence] = field(default_factory=list)
    allowance_charges: List[UblAllowanceChargeValues] = field(default_factory=list)
    location: Optional[XmlLocation] = None
    document_references: List["UblLineDocumentReference"] = field(default_factory=list)
    classified_tax_category_locations: List[XmlLocation] = field(default_factory=list)
    item_locations: List[XmlLocation] = field(default_factory=list)


@dataclass
class UblPriceBaseQuantity:
    """Un cac:Price/cbc:BaseQuantity qui porte un attribut unitCode, où qu'il
    soit dans le fichier (R16-b, lot 2 — PEPPOL-EN16931-R130), avec ce que
    l'assertion lit dans l'élément qui porte le cac:Price (« ../.. »).

    `unit_code` : attribut unitCode de la quantité de base, tel quel.
    `holder_element` : nom de l'élément qui porte le cac:Price
    (« cac:InvoiceLine », « cac:SubInvoiceLine »…) ; `holder_location` : son
    emplacement ; `holder_ids` : valeur textuelle de chacun de ses cbc:ID.
    `invoiced_quantities` : chaque cbc:InvoicedQuantity de cet élément ;
    `credited_quantity_count` : nombre de ses cbc:CreditedQuantity."""

    raw_text: str = ""
    unit_code: str = ""
    holder_element: Optional[str] = None
    holder_location: Optional[XmlLocation] = None
    holder_ids: List[str] = field(default_factory=list)
    invoiced_quantities: List[UblQuantityOccurrence] = field(default_factory=list)
    credited_quantity_count: int = 0
    location: Optional[XmlLocation] = None


@dataclass
class UblLineDocumentReference:
    """Un cac:DocumentReference enfant direct d'une ligne (R16-b, lot 3 —
    PEPPOL-EN16931-R100, R101). `type_codes` : valeur textuelle entière de
    CHAQUE cbc:DocumentTypeCode enfant direct, telle quelle (le schéma en admet
    au plus un) ; [] si l'élément est absent."""

    type_codes: List[str] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class UblDateOccurrence:
    """Un élément de date visé par l'assertion PEPPOL-EN16931-F001, où qu'il
    soit dans le fichier (R16-b, lot 3) : cbc:IssueDate, cbc:DueDate,
    cbc:TaxPointDate, cbc:StartDate, cbc:EndDate ou cbc:ActualDeliveryDate.

    `element` : nom de l'élément (« cbc:IssueDate ») ; `parent` : nom de
    l'élément qui le contient (« ubl:Invoice », « cac:InvoicePeriod ») ;
    `grandparent` : nom de l'élément qui contient ce dernier (None s'il n'y en a
    pas). `text_nodes` : ses nœuds texte enfants, un par un, dans l'ordre (un
    commentaire placé dans l'élément en sépare deux ; [] pour un élément vide).
    `raw_text` : sa valeur textuelle entière, telle quelle."""

    element: str
    parent: Optional[str] = None
    grandparent: Optional[str] = None
    text_nodes: List[str] = field(default_factory=list)
    raw_text: str = ""
    location: Optional[XmlLocation] = None


@dataclass
class UblEmptyElement:
    """Un élément sans enfant élément et sans contenu, où qu'il soit dans le
    fichier et quel que soit son espace de noms (R16-b, lot 3 —
    PEPPOL-EN16931-R008) : sa valeur textuelle est vide ou ne contient que des
    espaces XML. Ses attributs n'entrent pas en compte.

    `element` : nom de l'élément, avec le préfixe du projet pour les espaces de
    noms UBL connus (« cbc:Note ») ; `local_name` : son nom sans préfixe
    (« Note ») ; `parent`, `grandparent` : noms de l'élément qui le contient et
    de celui qui contient ce dernier (None s'il n'y en a pas) ; `parent_local_name` :
    nom sans préfixe de l'élément qui le contient. `has_attributes` : l'élément
    porte au moins un attribut. `raw_text` : sa valeur textuelle, telle quelle
    ('' ou des espaces XML)."""

    element: str
    local_name: str = ""
    parent: Optional[str] = None
    parent_local_name: Optional[str] = None
    grandparent: Optional[str] = None
    has_attributes: bool = False
    raw_text: str = ""
    location: Optional[XmlLocation] = None


@dataclass
class UblPartyTaxSchemeValues:
    """Un cac:PartyTaxScheme d'une partie de la RACINE du fichier, avec la
    valeur textuelle de ce que lisent les assertions UBL-SR-12 et UBL-SR-18
    (R16-b, lot 3). `company_ids` : valeur textuelle entière de CHAQUE
    cbc:CompanyID enfant direct ('' pour un élément présent et vide ; [] s'il
    n'y en a aucun). `tax_scheme_ids` : pour CHAQUE cac:TaxScheme enfant direct,
    la valeur textuelle entière de chacun de ses cbc:ID, telle quelle (le schéma
    impose un cac:TaxScheme et y admet au plus un cbc:ID)."""

    company_ids: List[str] = field(default_factory=list)
    tax_scheme_ids: List[List[str]] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class UblReasonCodeOccurrence:
    """Un cbc:AllowanceChargeReasonCode enfant direct d'un cac:AllowanceCharge,
    où que soit cette remise ou cette charge dans le fichier (R16-b, lot 4 —
    PEPPOL-EN16931-CL002, CL003) : niveau document, ligne, prix, ou tout autre
    élément.

    `text_nodes` : ses nœuds texte enfants, un par un, dans l'ordre (un
    commentaire placé dans l'élément en sépare deux ; [] pour un élément vide).
    `raw_text` : sa valeur textuelle entière, telle quelle.
    `charge_indicators` : valeur textuelle entière de CHAQUE cbc:ChargeIndicator
    du cac:AllowanceCharge qui le porte, telle quelle, sans normalisation (le
    schéma en impose un). `amounts` : chaque cbc:Amount de ce
    cac:AllowanceCharge. `allowance_charge_location` : emplacement de ce
    cac:AllowanceCharge. `holder_element` : nom de l'élément qui porte le
    cac:AllowanceCharge (« ubl:Invoice », « cac:InvoiceLine », « cac:Price »…) ;
    `holder_location` : son emplacement ; `holder_parent_element`,
    `holder_parent_location` : nom et emplacement de l'élément qui porte ce
    dernier (None s'il n'y en a pas)."""

    text_nodes: List[str] = field(default_factory=list)
    raw_text: str = ""
    charge_indicators: List[str] = field(default_factory=list)
    amounts: List[UblAmountOccurrence] = field(default_factory=list)
    allowance_charge_location: Optional[XmlLocation] = None
    holder_element: Optional[str] = None
    holder_location: Optional[XmlLocation] = None
    holder_parent_element: Optional[str] = None
    holder_parent_location: Optional[XmlLocation] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblPeriodDescriptionCode:
    """Un cbc:DescriptionCode enfant direct d'un cac:InvoicePeriod, où que soit
    cette période dans le fichier (R16-b, lot 4 — PEPPOL-EN16931-CL006).

    `text_nodes` : ses nœuds texte enfants, un par un, dans l'ordre ([] pour un
    élément vide). `raw_text` : sa valeur textuelle entière, telle quelle.
    `holder_element` : nom de l'élément qui porte le cac:InvoicePeriod
    (« ubl:Invoice », « cac:InvoiceLine »…) ; `holder_location` : son
    emplacement (None s'il n'y en a pas)."""

    text_nodes: List[str] = field(default_factory=list)
    raw_text: str = ""
    holder_element: Optional[str] = None
    holder_location: Optional[XmlLocation] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblInvoiceTypeCodeOccurrence:
    """Un cbc:InvoiceTypeCode, où qu'il soit dans le fichier (R16-b, lot 4 —
    PEPPOL-EN16931-P0112). `raw_text` : sa valeur textuelle entière, telle
    quelle (tous ses nœuds texte réunis ; un commentaire placé dans l'élément
    n'en fait pas partie). `parent` : nom de l'élément qui le contient."""

    raw_text: str = ""
    parent: Optional[str] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblEmbeddedDocumentOccurrence:
    """Un cbc:EmbeddedDocumentBinaryObject qui porte un attribut mimeCode, où
    qu'il soit dans le fichier (R16-b, lot 4 — PEPPOL-EN16931-CL001).

    `mime_code` : attribut mimeCode tel quel (aucune normalisation).
    `holder_element` : nom de l'élément qui porte le cac:Attachment — ou tout
    autre parent — de l'élément (« cac:AdditionalDocumentReference »…) ;
    `holder_parent_element` : nom de l'élément qui porte ce dernier ;
    `holder_ids` : valeur textuelle de chaque cbc:ID de `holder_element` (la
    référence du document joint) ; `holder_location` : son emplacement."""

    mime_code: str = ""
    holder_element: Optional[str] = None
    holder_parent_element: Optional[str] = None
    holder_ids: List[str] = field(default_factory=list)
    holder_location: Optional[XmlLocation] = None
    location: Optional[XmlLocation] = None


@dataclass
class UblCodeOccurrence:
    """Un code visé par une règle de liste de codes du noyau CEN, où qu'il soit
    dans le fichier (R16-b, lot 5 — BR-CL-04, BR-CL-14, BR-CL-16, BR-CL-17,
    BR-CL-18, BR-CL-22, BR-CL-23) : un élément de code, ou un attribut de code
    porté par un élément.

    `element` : nom de l'élément (« cbc:IdentificationCode »,
    « cbc:InvoicedQuantity »). `value` : ce que lit l'assertion, tel quel, sans
    aucune normalisation — la valeur textuelle entière de l'élément (tous ses
    nœuds texte réunis ; un commentaire placé dans l'élément n'en fait pas
    partie ; '' pour un élément vide) ou, pour un code porté par un attribut
    (unitCode), la valeur de cet attribut. `ancestors` : noms des éléments qui
    le contiennent, du parent jusqu'à la racine du fichier
    (« cac:Country », « cac:PostalAddress », « cac:Party »…)."""

    element: str = ""
    value: str = ""
    ancestors: List[str] = field(default_factory=list)
    location: Optional[XmlLocation] = None


@dataclass
class UblInvoiceLine:
    """Ligne de facture (BG-25) : cac:InvoiceLine, jamais cac:CreditNoteLine.

    `location` (R16-a, lot 2) : emplacement réel de l'élément dans le document
    (chemin XML, ligne, niveau document ou non) ; None si le modèle n'a pas été
    rempli par le parser.

    `classified_tax_categories` (R16-a, lot 3 — BR-S-08) : CHAQUE
    cac:Item/cac:ClassifiedTaxCategory de la ligne, dans l'ordre du document
    (le schéma en autorise plusieurs ; `tax_category` reste la première) ;
    None si le modèle n'a pas été rempli par le parser."""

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
    classified_tax_categories: Optional[List[TaxCategory]] = None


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

    # --- R16-a, lot 3 — données lues par BR-S-01, BR-S-02 et BR-S-08, où
    # qu'elles soient dans le document. None = non déterminé (modèle non rempli
    # par le parser), [] = aucune occurrence.
    #   all_allowance_charges : chaque cac:AllowanceCharge du document
    #     (« //cac:AllowanceCharge ») ; `allowance_charges` reste la liste des
    #     remises et charges de niveau document ;
    #   seller_tax_schemes : chaque
    #     cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme du document
    #     (BT-31, BT-32), élément cbc:CompanyID vide compris ;
    #   tax_representative_tax_schemes : chaque
    #     cac:TaxRepresentativeParty/cac:PartyTaxScheme du document (BT-63).
    all_allowance_charges: Optional[List[UblAllowanceCharge]] = None
    seller_tax_schemes: Optional[List[UblPartyTaxScheme]] = None
    tax_representative_tax_schemes: Optional[List[UblPartyTaxScheme]] = None

    # --- R16-b, lot 1 — données lues par les règles Peppol (ruleset
    # PEPPOL_BIS_INVOICE), où qu'elles soient dans le document. Ajout : aucune
    # donnée existante n'est modifiée ni relue autrement. None = non déterminé
    # (modèle non rempli par le parser), [] = aucune occurrence.
    #   document_contexts : chaque élément Invoice ou CreditNote du fichier, la
    #     racine en premier (R007, R004, R003, R053, R054, R055) ;
    #   supplier_parties / customer_parties : chaque
    #     cac:AccountingSupplierParty/cac:Party et
    #     cac:AccountingCustomerParty/cac:Party (R020, R010) ;
    #   tax_currency_code_occurrences : chaque cbc:TaxCurrencyCode (R005) ;
    #   amount_occurrences : chaque élément de montant visé par le contexte de
    #     R051 (quatorze noms), plus tout cbc:TaxAmount, dans l'ordre du
    #     document.
    document_contexts: Optional[List[UblDocumentContext]] = None
    supplier_parties: Optional[List[UblPartyOccurrence]] = None
    customer_parties: Optional[List[UblPartyOccurrence]] = None
    tax_currency_code_occurrences: Optional[List[UblTaxCurrencyCodeOccurrence]] = None
    amount_occurrences: Optional[List[UblAmountOccurrence]] = None

    # --- R16-b, lot 2 — données lues par les règles Peppol des remises, des
    # charges et des lignes. Ajout : aucune donnée existante n'est modifiée ni
    # relue autrement. None = non déterminé (modèle non rempli par le parser),
    # [] = aucune occurrence.
    #   allowance_charge_contexts : chaque cac:AllowanceCharge enfant direct
    #     d'un élément de document (Invoice, CreditNote) ou d'une ligne elle-même
    #     enfant direct de cet élément (cac:InvoiceLine d'un Invoice,
    #     cac:CreditNoteLine d'un CreditNote), dans l'ordre du document (R040,
    #     R041, R042, R043) ;
    #   line_contexts : chaque cac:InvoiceLine et chaque cac:CreditNoteLine, où
    #     qu'elle soit (R120, R121) ;
    #   price_base_quantities : chaque cac:Price/cbc:BaseQuantity qui porte un
    #     attribut unitCode, où qu'il soit (R130).
    allowance_charge_contexts: Optional[List[UblAllowanceChargeValues]] = None
    line_contexts: Optional[List[UblLineContext]] = None
    price_base_quantities: Optional[List[UblPriceBaseQuantity]] = None

    # --- R16-b, lot 3 — données lues par les compléments syntaxiques du profil
    # Peppol. Ajout : aucune donnée existante n'est modifiée ni relue autrement.
    # None = non déterminé (modèle non rempli par le parser), [] = aucune
    # occurrence.
    #   date_occurrences : chaque élément de date visé par PEPPOL-EN16931-F001
    #     (six noms), où qu'il soit, dans l'ordre du document ;
    #   empty_elements : chaque élément sans enfant élément et sans contenu, où
    #     qu'il soit et quel que soit son espace de noms (PEPPOL-EN16931-R008) ;
    #   supplier_country_codes / customer_country_codes : valeur textuelle
    #     entière de chaque cbc:IdentificationCode du pays de l'adresse postale
    #     du vendeur, de l'acheteur, lus depuis la RACINE du fichier (variables
    #     globales de PEPPOL-EN16931-R002) ;
    #   amount_named_elements : chaque élément du contexte de UBL-DT-01 — tout
    #     élément dont le nom se termine par « Amount », sauf « PriceAmount » et
    #     sauf ceux qu'un cac:Price porteur d'un cac:AllowanceCharge contient —,
    #     où qu'il soit et quel que soit son espace de noms ;
    #   root_supplier_tax_schemes / root_customer_tax_schemes : chaque
    #     cac:PartyTaxScheme de cac:AccountingSupplierParty/cac:Party et de
    #     cac:AccountingCustomerParty/cac:Party enfants directs de la RACINE
    #     (UBL-SR-12, UBL-SR-18).
    # S'y ajoutent, dans les contextes existants : les notes de chaque élément
    # de document (`UblDocumentContext.note_locations`, R002), les références de
    # document et les catégories de TVA de chaque ligne
    # (`UblLineContext.document_references`, R100 et R101 ;
    # `UblLineContext.classified_tax_category_locations`, UBL-SR-48).
    date_occurrences: Optional[List[UblDateOccurrence]] = None
    empty_elements: Optional[List[UblEmptyElement]] = None
    supplier_country_codes: Optional[List[str]] = None
    customer_country_codes: Optional[List[str]] = None
    amount_named_elements: Optional[List[UblAmountOccurrence]] = None
    root_supplier_tax_schemes: Optional[List[UblPartyTaxSchemeValues]] = None
    root_customer_tax_schemes: Optional[List[UblPartyTaxSchemeValues]] = None

    # --- R16-b, lot 4 — données lues par les règles de listes de codes du
    # profil Peppol. Ajout : aucune donnée existante n'est modifiée ni relue
    # autrement. None = non déterminé (modèle non rempli par le parser), [] =
    # aucune occurrence. Chaque liste suit l'ordre du document.
    #   allowance_charge_reason_codes : chaque
    #     cac:AllowanceCharge/cbc:AllowanceChargeReasonCode, où que soit la
    #     remise ou la charge (PEPPOL-EN16931-CL002, CL003) ;
    #   period_description_codes : chaque cac:InvoicePeriod/cbc:DescriptionCode,
    #     où que soit la période (PEPPOL-EN16931-CL006) ;
    #   invoice_type_code_occurrences : chaque cbc:InvoiceTypeCode, où qu'il
    #     soit (PEPPOL-EN16931-P0112) ;
    #   embedded_documents : chaque cbc:EmbeddedDocumentBinaryObject qui porte
    #     un attribut mimeCode, où qu'il soit (PEPPOL-EN16931-CL001).
    allowance_charge_reason_codes: Optional[List[UblReasonCodeOccurrence]] = None
    period_description_codes: Optional[List[UblPeriodDescriptionCode]] = None
    invoice_type_code_occurrences: Optional[List[UblInvoiceTypeCodeOccurrence]] = None
    embedded_documents: Optional[List[UblEmbeddedDocumentOccurrence]] = None

    # --- R16-b, lot 5 — données lues par les règles de listes de codes du noyau
    # CEN que Peppol applique (BR-CL-…). Ajout : aucune donnée existante n'est
    # modifiée ni relue autrement. None = non déterminé (modèle non rempli par
    # le parser), [] = aucune occurrence. Chaque liste suit l'ordre du document
    # et porte la valeur telle quelle, à la profondeur exacte du contexte de
    # l'assertion.
    #   document_currency_code_occurrences : chaque cbc:DocumentCurrencyCode, où
    #     qu'il soit (BR-CL-04) ;
    #   country_code_occurrences : chaque cac:Country/cbc:IdentificationCode
    #     (BR-CL-14) ;
    #   payment_means_code_occurrences : chaque
    #     cac:PaymentMeans/cbc:PaymentMeansCode (BR-CL-16) ;
    #   tax_category_id_occurrences : chaque cac:TaxCategory/cbc:ID (BR-CL-17) ;
    #   classified_tax_category_id_occurrences : chaque
    #     cac:ClassifiedTaxCategory/cbc:ID (BR-CL-18) ;
    #   tax_exemption_reason_code_occurrences : chaque
    #     cbc:TaxExemptionReasonCode, où qu'il soit (BR-CL-22) ;
    #   unit_code_occurrences : chaque cbc:InvoicedQuantity, cbc:BaseQuantity
    #     ou cbc:CreditedQuantity qui porte un attribut unitCode, où qu'il soit
    #     — `value` est la valeur de l'attribut (BR-CL-23).
    # BR-CL-01 lit `invoice_type_code_occurrences` (lot 4) et BR-CL-03
    # `amount_occurrences` (lot 1) : mêmes éléments, mêmes valeurs.
    document_currency_code_occurrences: Optional[List[UblCodeOccurrence]] = None
    country_code_occurrences: Optional[List[UblCodeOccurrence]] = None
    payment_means_code_occurrences: Optional[List[UblCodeOccurrence]] = None
    tax_category_id_occurrences: Optional[List[UblCodeOccurrence]] = None
    classified_tax_category_id_occurrences: Optional[List[UblCodeOccurrence]] = None
    tax_exemption_reason_code_occurrences: Optional[List[UblCodeOccurrence]] = None
    unit_code_occurrences: Optional[List[UblCodeOccurrence]] = None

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
