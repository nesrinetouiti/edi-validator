# models/cii_invoice.py
# Modèle interne d'une facture UN/CEFACT Cross Industry Invoice D16B (profil
# CII_D16B_INVOICE) — R17.
#
# Modèle propre à la syntaxe CII : il n'emprunte rien aux modèles UBL
# (models/invoice.py, models/ubl_invoice.py, models/credit_note.py) ni à
# Factur-X. Les chemins sont ceux du binding CEN de EN 16931 pour CII
# (validation 1.3.16), lus dans le schéma D16B (sous-ensemble SCRDM, variante
# non couplée).
#
# Le modèle conserve ce que le document déclare réellement :
#   - TOUTES les occurrences des éléments répétables, dans l'ordre du document
#     (le schéma D16B laisse presque tous les montants à 0..n) : jamais la
#     première seule ;
#   - pour chaque donnée, sa valeur textuelle telle qu'elle est écrite, son
#     emplacement XML réel et, pour un montant, sa devise (attribut currencyID
#     tel quel, None s'il est absent) ;
#   - les signes tels quels ; une valeur absente reste absente (liste vide).
# La seule valeur projetée est `invoice_id` (numéro de facture du rapport), et
# seulement sous sa précondition (voir CiiInvoice).
#
# Terme métier (`bt`) : terme EN 16931 que le binding CEN rattache à
# l'emplacement, tel que les assertions officielles le citent (relevé
# MAPPINGS_ET_DEPENDANCES du profil). « BT-92/BT-99 » : le terme dépend d'une
# autre donnée du même bloc (ici l'indicateur remise/charge) ; il n'est pas
# choisi à la lecture. None : aucun terme relevé pour cet emplacement.
#
# Ce module ne contient que des données : aucune règle métier (R18).

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional, Tuple


# ============================================================
# Occurrences élémentaires
# ============================================================

@dataclass(frozen=True)
class CiiLocation:
    """Emplacement réel d'un élément. `path` : chemin XML depuis la racine,
    avec indice lorsque plusieurs frères portent le même nom
    (« …/ram:IncludedSupplyChainTradeLineItem[2]/… »). `line` : ligne du
    fichier, None si elle n'est pas connue."""

    path: str
    line: Optional[int] = None


@dataclass(frozen=True)
class CiiText:
    """Un élément à contenu textuel (identifiant, code, texte, indicateur).

    `element` : nom de l'élément (« ram:ID ») ; `parent_element` : nom de
    l'élément qui le contient. `raw_text` : sa valeur textuelle entière, telle
    quelle ('' pour un élément présent et vide ; un commentaire placé dans
    l'élément n'en fait pas partie). `attributes` : ses attributs tels quels,
    (nom, valeur), dans l'ordre du document."""

    element: str
    raw_text: str = ""
    parent_element: Optional[str] = None
    attributes: Tuple[Tuple[str, str], ...] = ()
    bt: Optional[str] = None
    location: Optional[CiiLocation] = None

    def attribute(self, name: str) -> Optional[str]:
        """Valeur de l'attribut `name`, telle quelle ; None s'il est absent."""
        for key, value in self.attributes:
            if key == name:
                return value
        return None


@dataclass(frozen=True)
class CiiAmount:
    """Un montant (élément de type udt:AmountType), là où il se trouve.

    `raw_text` : valeur textuelle telle quelle. `value` : la même valeur en
    Decimal lorsque le texte est un décimal XSD (signe conservé, aucune
    précision ajoutée ni retirée) ; None sinon. `currency_id` : attribut
    currencyID tel quel ; None si l'attribut est absent (aucune devise n'est
    alors attribuée au montant)."""

    element: str
    raw_text: str = ""
    value: Optional[Decimal] = None
    currency_id: Optional[str] = None
    parent_element: Optional[str] = None
    bt: Optional[str] = None
    location: Optional[CiiLocation] = None


@dataclass(frozen=True)
class CiiNumeric:
    """Une quantité, un pourcentage ou un taux tel que déclaré. `value` :
    Decimal lorsque le texte est un décimal XSD, None sinon. `unit_code` :
    attribut unitCode tel quel (quantités) ; None s'il est absent.
    `bt_unit_code` : terme métier de l'unité lorsqu'il est relevé."""

    element: str
    raw_text: str = ""
    value: Optional[Decimal] = None
    unit_code: Optional[str] = None
    parent_element: Optional[str] = None
    bt: Optional[str] = None
    bt_unit_code: Optional[str] = None
    location: Optional[CiiLocation] = None


@dataclass(frozen=True)
class CiiDateTimeString:
    """Un udt:DateTimeString, où qu'il soit. `raw_text` : valeur textuelle telle
    quelle (aucune date n'est calculée) ; `format` : attribut format tel quel,
    None s'il est absent ; `parent_element` : élément de date qui le contient
    (« ram:IssueDateTime »)."""

    raw_text: str = ""
    format: Optional[str] = None
    parent_element: Optional[str] = None
    bt: Optional[str] = None
    location: Optional[CiiLocation] = None


# ============================================================
# Blocs
# ============================================================

@dataclass
class CiiDateTimeElement:
    """Un élément de date (type udt:DateTimeType du schéma : ram:IssueDateTime…),
    tel que déclaré — R18, lot 1. Le schéma n'y admet qu'un enfant, sous l'une
    de deux formes ; les deux listes portent CHAQUE occurrence trouvée :
    `date_time_strings` : udt:DateTimeString (texte et attribut format tels
    quels) ; `date_times` : udt:DateTime (texte tel quel, aucune date calculée)."""

    element: str
    date_time_strings: List[CiiDateTimeString] = field(default_factory=list)
    date_times: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiExchangedDocument:
    """Un rsm:ExchangedDocument enfant direct de la racine, tel que déclaré —
    R18, lot 1 (contexte de l'assertion CII-SR-014 ; emplacement de l'en-tête
    pour les données qui y manquent). Chaque liste porte CHAQUE enfant direct,
    dans l'ordre du document : `ids` (ram:ID, BT-1), `type_codes` (ram:TypeCode,
    BT-3), `issue_date_times` (ram:IssueDateTime, BT-2)."""

    ids: List[CiiText] = field(default_factory=list)
    type_codes: List[CiiText] = field(default_factory=list)
    issue_date_times: List[CiiDateTimeElement] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiSpecificationParameter:
    """Un ram:GuidelineSpecifiedDocumentContextParameter. `ids` : CHAQUE ram:ID
    enfant direct (BT-24)."""

    ids: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiTaxRegistration:
    """Un ram:SpecifiedTaxRegistration. `ids` : CHAQUE ram:ID enfant direct,
    avec son attribut schemeID (identifiant de TVA ou d'enregistrement fiscal
    selon le schéma d'identification)."""

    ids: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiPostalAddress:
    """Un ram:PostalTradeAddress. `country_ids` : CHAQUE ram:CountryID enfant
    direct."""

    country_ids: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiParty:
    """Une partie (ram:SellerTradeParty, ram:BuyerTradeParty,
    ram:SellerTaxRepresentativeTradeParty). `names` : CHAQUE ram:Name enfant
    direct ; `postal_addresses` : CHAQUE ram:PostalTradeAddress ;
    `tax_registrations` : CHAQUE ram:SpecifiedTaxRegistration."""

    element: str
    names: List[CiiText] = field(default_factory=list)
    postal_addresses: List[CiiPostalAddress] = field(default_factory=list)
    tax_registrations: List[CiiTaxRegistration] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiTradeTax:
    """Un élément de taxe (ram:ApplicableTradeTax, ram:CategoryTradeTax, et tout
    autre élément ram dont le nom se termine par « TradeTax »), là où il se
    trouve. Chaque liste porte CHAQUE occurrence de l'enfant direct, dans
    l'ordre du document."""

    element: str
    parent_element: Optional[str] = None
    calculated_amounts: List[CiiAmount] = field(default_factory=list)        # ram:CalculatedAmount
    type_codes: List[CiiText] = field(default_factory=list)                  # ram:TypeCode
    basis_amounts: List[CiiAmount] = field(default_factory=list)             # ram:BasisAmount
    category_codes: List[CiiText] = field(default_factory=list)              # ram:CategoryCode
    rate_applicable_percents: List[CiiNumeric] = field(default_factory=list)  # ram:RateApplicablePercent
    exemption_reasons: List[CiiText] = field(default_factory=list)           # ram:ExemptionReason
    exemption_reason_codes: List[CiiText] = field(default_factory=list)      # ram:ExemptionReasonCode
    location: Optional[CiiLocation] = None


@dataclass
class CiiChargeIndicator:
    """Un ram:ChargeIndicator. `indicators` : CHAQUE udt:Indicator enfant direct
    (texte tel quel : le schéma admet « true », « false », « 1 » et « 0 »)."""

    indicators: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiAllowanceCharge:
    """Une remise ou une charge (ram:SpecifiedTradeAllowanceCharge de niveau
    document ou de ligne, ram:AppliedTradeAllowanceCharge d'un prix), telle
    que déclarée. Le sens (remise ou charge) n'est pas décidé à la lecture :
    il est porté par `charge_indicators`."""

    element: str
    parent_element: Optional[str] = None
    charge_indicators: List[CiiChargeIndicator] = field(default_factory=list)  # ram:ChargeIndicator
    calculation_percents: List[CiiNumeric] = field(default_factory=list)       # ram:CalculationPercent
    basis_amounts: List[CiiAmount] = field(default_factory=list)               # ram:BasisAmount
    actual_amounts: List[CiiAmount] = field(default_factory=list)              # ram:ActualAmount
    reason_codes: List[CiiText] = field(default_factory=list)                  # ram:ReasonCode
    reasons: List[CiiText] = field(default_factory=list)                       # ram:Reason
    category_trade_taxes: List[CiiTradeTax] = field(default_factory=list)      # ram:CategoryTradeTax
    location: Optional[CiiLocation] = None


@dataclass
class CiiFinancialAccount:
    """Un ram:PayeePartyCreditorFinancialAccount. `iban_ids`, `proprietary_ids` :
    CHAQUE ram:IBANID et CHAQUE ram:ProprietaryID enfant direct."""

    iban_ids: List[CiiText] = field(default_factory=list)
    proprietary_ids: List[CiiText] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiPaymentMeans:
    """Un ram:SpecifiedTradeSettlementPaymentMeans, où qu'il soit. `type_codes` :
    CHAQUE ram:TypeCode enfant direct ; `payee_accounts` : CHAQUE
    ram:PayeePartyCreditorFinancialAccount enfant direct."""

    type_codes: List[CiiText] = field(default_factory=list)
    payee_accounts: List[CiiFinancialAccount] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiMonetarySummation:
    """Un bloc de totaux (ram:SpecifiedTradeSettlementHeaderMonetarySummation ou
    ram:SpecifiedTradeSettlementLineMonetarySummation).

    `amounts` : CHAQUE montant enfant direct du bloc, dans l'ordre du document,
    quel que soit son nom — aucun n'est écarté, aucun n'est choisi. Le schéma
    D16B admet chaque total 0..n : plusieurs occurrences d'un même total, dans
    un ordre ou dans l'autre, sont toutes conservées avec leur devise et leur
    emplacement. La sélection d'une valeur unique relève des règles (R18),
    après leurs contrôles de cardinalité."""

    element: str
    amounts: List[CiiAmount] = field(default_factory=list)
    location: Optional[CiiLocation] = None

    def occurrences(self, local_name: str) -> List[CiiAmount]:
        """Toutes les occurrences du total `local_name` (« GrandTotalAmount »),
        dans l'ordre du document ; [] s'il est absent."""
        wanted = "ram:" + local_name
        return [amount for amount in self.amounts if amount.element == wanted]


@dataclass
class CiiTradePrice:
    """Un prix (ram:NetPriceProductTradePrice, ram:GrossPriceProductTradePrice).
    `charge_amounts` : CHAQUE ram:ChargeAmount ; `basis_quantities` : CHAQUE
    ram:BasisQuantity ; `applied_allowance_charges` : CHAQUE
    ram:AppliedTradeAllowanceCharge."""

    element: str
    charge_amounts: List[CiiAmount] = field(default_factory=list)
    basis_quantities: List[CiiNumeric] = field(default_factory=list)
    applied_allowance_charges: List[CiiAllowanceCharge] = field(default_factory=list)
    location: Optional[CiiLocation] = None


@dataclass
class CiiLineItem:
    """Une ligne de facture (ram:IncludedSupplyChainTradeLineItem), où qu'elle
    soit. `position` : rang de la ligne parmi les lignes du document (1 pour
    la première). Chaque liste porte CHAQUE occurrence, dans l'ordre du
    document :

    `line_ids` : ram:AssociatedDocumentLineDocument/ram:LineID (BT-126) ;
    `product_names` : ram:SpecifiedTradeProduct/ram:Name (BT-153) ;
    `net_prices`, `gross_prices` : prix de ram:SpecifiedLineTradeAgreement
    (ram:ChargeAmount du prix net : BT-146) ;
    `billed_quantities` : ram:SpecifiedLineTradeDelivery/ram:BilledQuantity
    (BT-129, unité BT-130) ;
    `trade_taxes` : ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax ;
    `allowance_charges` : ram:SpecifiedLineTradeSettlement/
    ram:SpecifiedTradeAllowanceCharge ;
    `monetary_summations` : ram:SpecifiedLineTradeSettlement/
    ram:SpecifiedTradeSettlementLineMonetarySummation (ram:LineTotalAmount :
    BT-131)."""

    position: int = 0
    line_ids: List[CiiText] = field(default_factory=list)
    product_names: List[CiiText] = field(default_factory=list)
    net_prices: List[CiiTradePrice] = field(default_factory=list)
    gross_prices: List[CiiTradePrice] = field(default_factory=list)
    billed_quantities: List[CiiNumeric] = field(default_factory=list)
    trade_taxes: List[CiiTradeTax] = field(default_factory=list)
    allowance_charges: List[CiiAllowanceCharge] = field(default_factory=list)
    monetary_summations: List[CiiMonetarySummation] = field(default_factory=list)
    location: Optional[CiiLocation] = None

    @property
    def line_total_amounts(self) -> List[CiiAmount]:
        """CHAQUE ram:LineTotalAmount des blocs de totaux de la ligne (BT-131),
        dans l'ordre du document."""
        return [
            amount
            for summation in self.monetary_summations
            for amount in summation.occurrences("LineTotalAmount")
        ]


# ============================================================
# Document
# ============================================================

@dataclass
class CiiInvoice:
    """Facture CII D16B telle que le document la déclare.

    `invoice_id` — seule valeur projetée, pour l'identification du document dans
    le rapport : le numéro de facture (BT-1), espaces XML de bord retirés,
    UNIQUEMENT si le document porte exactement un rsm:ExchangedDocument/ram:ID
    non vide ; None sinon (aucun choix entre plusieurs occurrences). La valeur
    telle qu'elle est écrite reste dans `document_ids`.

    En-tête (enfants de la racine rsm:CrossIndustryInvoice) :
    `specification_parameters` : CHAQUE rsm:ExchangedDocumentContext/
    ram:GuidelineSpecifiedDocumentContextParameter (ses ram:ID : BT-24) ;
    `document_ids` : rsm:ExchangedDocument/ram:ID (BT-1) ;
    `type_codes` : rsm:ExchangedDocument/ram:TypeCode (BT-3) ;
    `issue_date_times` : rsm:ExchangedDocument/ram:IssueDateTime/
    udt:DateTimeString (BT-2).

    Parties (rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement) :
    `seller_parties`, `buyer_parties`, `seller_tax_representative_parties`.

    Règlement (rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement) :
    `invoice_currency_codes` : ram:InvoiceCurrencyCode (BT-5) ;
    `tax_currency_codes` : ram:TaxCurrencyCode ;
    `header_trade_taxes` : ram:ApplicableTradeTax (ventilation de la TVA, BG-23) ;
    `header_allowance_charges` : ram:SpecifiedTradeAllowanceCharge (BG-20, BG-21).

    Où qu'ils soient dans le document (contexte « // » des assertions) :
    `monetary_summations` : CHAQUE ram:SpecifiedTradeSettlementHeaderMonetarySummation ;
    `payment_means` : CHAQUE ram:SpecifiedTradeSettlementPaymentMeans (BG-16) ;
    `line_items` : CHAQUE ram:IncludedSupplyChainTradeLineItem (BG-25) ;
    `amounts` : CHAQUE montant (élément ram dont le nom se termine par
    « Amount ») ; `trade_taxes` : CHAQUE élément ram dont le nom se termine par
    « TradeTax » ; `date_time_strings` : CHAQUE udt:DateTimeString ;
    `country_ids` : CHAQUE ram:CountryID.

    R18, lot 1 (ajouts ; aucune donnée ci-dessus n'est lue autrement) :
    `root_location` : emplacement de la racine rsm:CrossIndustryInvoice ;
    `exchanged_document_blocks` : CHAQUE rsm:ExchangedDocument enfant direct de
    la racine, avec ses propres enfants et son emplacement ;
    `header_settlement_locations` : emplacement de CHAQUE
    rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement (chemin
    depuis la racine).

    R18, lot 2 (ajout ; aucune donnée ci-dessus n'est lue autrement) :
    `header_monetary_summations` : CHAQUE bloc de totaux placé au chemin
    rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/
    ram:SpecifiedTradeSettlementHeaderMonetarySummation depuis la racine
    (contexte, en chemin absolu, des gardes de cardinalité CII-SR-477 à 494) —
    `monetary_summations`, elle, porte ce bloc où qu'il soit.

    R18, lot 4 (ajouts ; aucune donnée ci-dessus n'est lue autrement) — données
    que les assertions de calcul lisent par un chemin ABSOLU depuis la racine,
    ou relativement au bloc de totaux :
    `root_settlement_allowance_charges` : CHAQUE
    rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/
    ram:SpecifiedTradeAllowanceCharge (BR-CO-11, BR-CO-12) ;
    `root_settlement_trade_taxes` : CHAQUE …/ram:ApplicableHeaderTradeSettlement/
    ram:ApplicableTradeTax au même chemin absolu (BR-CO-14) —
    `header_allowance_charges` et `header_trade_taxes`, elles, portent ces
    éléments pour tout ram:ApplicableHeaderTradeSettlement, où qu'il soit ;
    `monetary_summation_line_items` : pour chaque bloc de `monetary_summations`
    (même rang), les lignes de facture enfants directs de l'élément qui contient
    le règlement du bloc (« ../../ram:IncludedSupplyChainTradeLineItem » de
    BR-CO-10) — les mêmes objets que ceux de `line_items`."""

    invoice_id: Optional[str] = None

    exchanged_document_contexts: int = 0   # nombre de rsm:ExchangedDocumentContext
    exchanged_documents: int = 0           # nombre de rsm:ExchangedDocument
    trade_transactions: int = 0            # nombre de rsm:SupplyChainTradeTransaction

    specification_parameters: List[CiiSpecificationParameter] = field(default_factory=list)
    document_ids: List[CiiText] = field(default_factory=list)
    type_codes: List[CiiText] = field(default_factory=list)
    issue_date_times: List[CiiDateTimeString] = field(default_factory=list)

    seller_parties: List[CiiParty] = field(default_factory=list)
    buyer_parties: List[CiiParty] = field(default_factory=list)
    seller_tax_representative_parties: List[CiiParty] = field(default_factory=list)

    invoice_currency_codes: List[CiiText] = field(default_factory=list)
    tax_currency_codes: List[CiiText] = field(default_factory=list)
    header_trade_taxes: List[CiiTradeTax] = field(default_factory=list)
    header_allowance_charges: List[CiiAllowanceCharge] = field(default_factory=list)

    monetary_summations: List[CiiMonetarySummation] = field(default_factory=list)
    payment_means: List[CiiPaymentMeans] = field(default_factory=list)
    line_items: List[CiiLineItem] = field(default_factory=list)

    amounts: List[CiiAmount] = field(default_factory=list)
    trade_taxes: List[CiiTradeTax] = field(default_factory=list)
    date_time_strings: List[CiiDateTimeString] = field(default_factory=list)
    country_ids: List[CiiText] = field(default_factory=list)

    # R18, lot 1 — ajouts (emplacements et blocs d'en-tête).
    root_location: Optional[CiiLocation] = None
    exchanged_document_blocks: List[CiiExchangedDocument] = field(default_factory=list)
    header_settlement_locations: List[CiiLocation] = field(default_factory=list)

    # R18, lot 2 — ajout (blocs de totaux de l'en-tête, chemin absolu).
    header_monetary_summations: List[CiiMonetarySummation] = field(default_factory=list)

    # R18, lot 4 — ajouts (opérandes des calculs : chemins absolus, lignes du bloc de totaux).
    root_settlement_allowance_charges: List[CiiAllowanceCharge] = field(default_factory=list)
    root_settlement_trade_taxes: List[CiiTradeTax] = field(default_factory=list)
    monetary_summation_line_items: List[List[CiiLineItem]] = field(default_factory=list)

    # R18, lot 5 — ajouts (contextes relatifs des règles de listes de codes : tout nœud de
    # ce nom, où qu'il soit) : CHAQUE rsm:ExchangedDocument/ram:TypeCode et CHAQUE
    # ram:InvoiceCurrencyCode du document, dans l'ordre du document. `type_codes` et
    # `invoice_currency_codes`, elles, ne portent que ceux des chemins absolus.
    all_document_type_codes: List[CiiText] = field(default_factory=list)
    all_invoice_currency_codes: List[CiiText] = field(default_factory=list)

    # R18, lot 6 — ajout (emplacement de l'accord commercial de niveau document) : emplacement de
    # CHAQUE rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement depuis la racine
    # (chemin des parties lues par BR-06 à BR-11), dans l'ordre du document. Aucune donnée
    # ci-dessus n'est lue autrement.
    header_agreement_locations: List[CiiLocation] = field(default_factory=list)

    # R18, lot 7 — ajout (emplacement de la transaction) : emplacement de CHAQUE
    # rsm:SupplyChainTradeTransaction enfant direct de la racine, dans l'ordre du document (endroit où ajouter une
    # ligne de facture absente, BR-16). Aucune donnée ci-dessus n'est lue autrement.
    transaction_locations: List[CiiLocation] = field(default_factory=list)
