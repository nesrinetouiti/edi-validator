# models/invoice.py
# Modèle interne commun — représente une facture électronique
# indépendamment du format source (UBL, CII, Factur-X)

from dataclasses import dataclass, field
from typing import Optional, List, Dict


@dataclass
class TaxSubtotal:
    """
    Représente une ventilation de TVA (un taux + une base + un montant).
    Correspond au bloc TaxSubtotal en UBL / ApplicableTradeTax en CII.
    Utilisé par la règle BR-S-9.
    """
    taxable_amount: Optional[float] = None   # BT-116 : base d'imposition
    tax_amount:     Optional[float] = None   # BT-117 : montant TVA calculé
    tax_rate:       Optional[float] = None   # BT-119 : taux TVA en %
    tax_category:   Optional[str]   = None   # BT-118 : catégorie (S, E, AE...)


@dataclass
class InvoiceLine:
    """
    Représente une ligne de facture.
    Correspond à InvoiceLine en UBL / IncludedSupplyChainTradeLineItem en CII.
    """
    line_id:     Optional[str]   = None
    quantity:    Optional[float] = None      # G1.15 : format quantité
    unit_price:  Optional[float] = None      # G1.16 : format prix
    line_amount: Optional[float] = None      # montant ligne HT


@dataclass
class Party:
    """
    Représente une partie (vendeur ou acheteur).
    """
    name:         Optional[str] = None
    siren:        Optional[str] = None       # BT-30 / BT-47 : SIREN 9 chiffres
    country_code: Optional[str] = None       # BT-40 / BT-55 : code pays ISO 3166


@dataclass
class InvoicePeriod:
    """
    Représente une période de facturation.
    Utilisé par la règle G6.25.
    """
    start_date: Optional[str] = None         # date début période
    end_date:   Optional[str] = None         # date fin période


@dataclass
class Invoice:
    """
    Modèle interne central.
    Toutes les données extraites d'une facture (UBL, CII ou Factur-X)
    sont stockées ici avant la validation.
    """

    # --- Identification ---
    invoice_id:         Optional[str] = None  # BT-1  : numéro de facture
    issue_date:         Optional[str] = None  # BT-2  : date d'émission (YYYY-MM-DD)
    invoice_type_code:  Optional[str] = None  # BT-3  : type de facture (380, 381...)
    currency_code:      Optional[str] = None  # BT-5  : code devise (EUR, USD...)
    customization_id:   Optional[str] = None  # BT-24 : identifiant de spécification

    # --- Parties ---
    seller: Optional[Party] = None            # BG-4  : vendeur
    buyer:  Optional[Party] = None            # BG-7  : acheteur

    # --- Montants ---
    total_ht:      Optional[float] = None     # BT-109 : montant total HT
    total_tva:     Optional[float] = None     # BT-110 : montant total TVA
    total_ttc:     Optional[float] = None     # BT-112 : montant total TTC
    total_tva_eur: Optional[float] = None     # BT-111 : TVA en EUR si devise != EUR

    # --- TVA détaillée ---
    tax_subtotals: List[TaxSubtotal] = field(default_factory=list)

    # --- Lignes de facture ---
    invoice_lines: List[InvoiceLine] = field(default_factory=list)

    # --- Période de facturation ---
    invoice_period: Optional[InvoicePeriod] = None

    # --- Métadonnées de traitement ---
    format_detected: Optional[str] = None     # "UBL 2.1", "CII D22B", "Factur-X"
    raw_xml_path:    Optional[str] = None     # chemin du fichier source

    # --- Numéros de ligne XML (lxml sourceline) ---
    # Clés : nom du champ BT, Valeur : numéro de ligne dans le fichier XML source
    # Exemple : {"invoice_id": 12, "issue_date": 15, "currency_code": 16}
    # Utilisé pour enrichir les erreurs métier avec la ligne XML concernée.
    xml_lines: Dict[str, Optional[int]] = field(default_factory=dict)

    def get_nb_lines(self) -> int:
        """Retourne le nombre de lignes — utilisé par Isolation Forest."""
        return len(self.invoice_lines)

    def is_foreign_currency(self) -> bool:
        """Retourne True si la devise est différente de EUR — utilisé par G1.12."""
        if self.currency_code is None:
            return False
        return self.currency_code.strip().upper() != "EUR"