"""R24 — extraction des features (schéma v2) depuis le modèle commun parsé.

Entrées : un modèle produit par un parser canonique après le contrôle XSD
(`UblInvoice` pour une facture UBL, `CreditNote` pour un avoir UBL, `CiiInvoice`
pour une facture CII D16B) et sa provenance. Sortie : un `FeatureRecord` ou une
`FeatureExtractionError` typée ; rien n'est jamais imputé ni choisi au hasard.

Règles de lecture (Guide §6.4, §6.6 ; décision groupée du 21/11/2026) :
- `total_ht` : BT-109, total hors TVA du document, unique ; nul → refus ;
- `total_tva` : BT-110, le total de TVA exprimé dans la devise du document,
  unique (un total en devise de comptabilisation, BT-111, n'est pas lu) ;
- `taux_tva` : BT-119 de la ventilation de plus grande base taxable (valeur
  absolue, toutes les bases de même signe), égalité départagée par le taux le
  plus élevé ; base ou taux manquant, signes mêlés : refus ;
- `ratio_tva_ht` : `total_tva / total_ht`, calculé en `Decimal` ;
- `nb_lignes` : lignes réelles du document (jamais les ventilations, remises
  ou pièces jointes) ;
- `ecart_tva_ventilations_ht` (schéma v2) : (BT-110 − Σ BT-117) / BT-109, ventilations du
  même bloc que BT-110 ; chaque ventilation doit porter un BT-117 dans la devise du document
  (absent : refus, jamais zéro). Négation de BR-CO-14 lorsqu'il est non nul : reproduit une
  règle métier, sans lire le moteur de règles ;
- `nb_ventilations_tva` (schéma v2) : nombre de clés distinctes (BT-118, BT-119 tel qu'écrit,
  taux absent conservé comme absent).
Les montants d'avoir sont lus tels qu'écrits, sans inversion de signe.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Iterable, Mapping, Optional

from ml.models import FeatureExtractionError, FeatureRecord

REQUIRED_PROVENANCE = ("container_format", "syntax", "document_type", "source_document_sha256")


def _check_provenance(provenance: Mapping[str, Any]) -> None:
    if not isinstance(provenance, Mapping):
        raise FeatureExtractionError("PROVENANCE_INVALID")
    for key in REQUIRED_PROVENANCE:
        if not provenance.get(key):
            raise FeatureExtractionError("PROVENANCE_INCOMPLETE", key)


def _dominant_rate(breakdown: Iterable[tuple[Optional[Decimal], Optional[Decimal]]]) -> Decimal:
    """Taux de la ventilation de plus grande base (|base|), puis du taux le plus élevé."""
    items = list(breakdown)
    if not items:
        raise FeatureExtractionError("RATE_BREAKDOWN_ABSENT", "taux_tva")
    if any(base is None for base, _rate in items):
        raise FeatureExtractionError("RATE_BREAKDOWN_INCOMPLETE", "taux_tva")
    signs = {(base > 0) - (base < 0) for base, _rate in items if base != 0}
    if len(signs) > 1:
        raise FeatureExtractionError("RATE_BREAKDOWN_SIGNS_MIXED", "taux_tva")
    largest = max(abs(base) for base, _rate in items)
    candidates = [rate for base, rate in items if abs(base) == largest]
    if any(rate is None for rate in candidates):
        raise FeatureExtractionError("RATE_NOT_ESTABLISHED", "taux_tva")
    return max(candidates)


def _ubl_features(model: Any) -> tuple:
    occurrences = getattr(model, "document_currency_code_occurrences", None)
    if occurrences is not None and len(occurrences) > 1:
        raise FeatureExtractionError("CURRENCY_AMBIGUOUS")
    currency = getattr(model, "document_currency_code", None)
    if not currency:
        raise FeatureExtractionError("CURRENCY_NOT_ESTABLISHED")
    totals = getattr(model, "monetary_total", None)
    base = getattr(totals, "tax_exclusive_amount", None) if totals is not None else None
    if base is None or base.value is None:
        raise FeatureExtractionError("TOTAL_HT_ABSENT", "total_ht")
    if base.currency_id not in (None, currency):
        raise FeatureExtractionError("CURRENCY_MISMATCH", "total_ht")
    total_ht = base.value
    matching = [t for t in getattr(model, "tax_totals", []) or []
                if t.tax_amount is not None and t.tax_amount.currency_id == currency]
    if not matching:
        raise FeatureExtractionError("TOTAL_TVA_ABSENT", "total_tva")
    if len(matching) > 1:
        raise FeatureExtractionError("TOTAL_TVA_REPEATED", "total_tva")
    if matching[0].tax_amount.value is None:
        raise FeatureExtractionError("TOTAL_TVA_ABSENT", "total_tva")
    total_tva = matching[0].tax_amount.value
    breakdown, taxes, keys = [], [], set()
    for subtotal in matching[0].subtotals:
        taxable = subtotal.taxable_amount
        if taxable is not None and taxable.currency_id not in (None, currency):
            raise FeatureExtractionError("CURRENCY_MISMATCH", "taux_tva")
        rate = subtotal.category.percent if subtotal.category is not None else None
        breakdown.append((taxable.value if taxable is not None else None, rate))
        tax = subtotal.tax_amount
        if tax is None or tax.value is None:
            raise FeatureExtractionError("BREAKDOWN_TAX_ABSENT", "ecart_tva_ventilations_ht")
        if tax.currency_id not in (None, currency):
            raise FeatureExtractionError("CURRENCY_MISMATCH", "ecart_tva_ventilations_ht")
        taxes.append(tax.value)
        keys.add((subtotal.category.category_id if subtotal.category is not None else None, rate))
    rate = _dominant_rate(breakdown)
    return total_ht, total_tva, rate, len(model.lines), currency, sum(taxes, Decimal("0")), len(keys)


def _cii_occurrences(model: Any, local_name: str) -> list:
    return [amount for block in model.header_monetary_summations for amount in block.occurrences(local_name)]


def _cii_features(model: Any) -> tuple:
    currencies = [code.raw_text for code in model.invoice_currency_codes]
    if len(currencies) != 1 or not currencies[0]:
        raise FeatureExtractionError("CURRENCY_NOT_ESTABLISHED")
    currency = currencies[0]
    bases = _cii_occurrences(model, "TaxBasisTotalAmount")
    if not bases or bases[0].value is None:
        raise FeatureExtractionError("TOTAL_HT_ABSENT", "total_ht")
    if len(bases) > 1:
        raise FeatureExtractionError("TOTAL_HT_REPEATED", "total_ht")
    if bases[0].currency_id not in (None, currency):
        raise FeatureExtractionError("CURRENCY_MISMATCH", "total_ht")
    total_ht = bases[0].value
    matching = [a for a in _cii_occurrences(model, "TaxTotalAmount") if a.currency_id == currency]
    if not matching or matching[0].value is None:
        raise FeatureExtractionError("TOTAL_TVA_ABSENT", "total_tva")
    if len(matching) > 1:
        raise FeatureExtractionError("TOTAL_TVA_REPEATED", "total_tva")
    total_tva = matching[0].value
    breakdown, taxes, keys = [], [], set()
    for tax in model.header_trade_taxes:
        if len(tax.basis_amounts) > 1 or len(tax.rate_applicable_percents) > 1:
            raise FeatureExtractionError("RATE_BREAKDOWN_AMBIGUOUS", "taux_tva")
        basis = tax.basis_amounts[0] if tax.basis_amounts else None
        if basis is not None and basis.currency_id not in (None, currency):
            raise FeatureExtractionError("CURRENCY_MISMATCH", "taux_tva")
        rate = tax.rate_applicable_percents[0].value if tax.rate_applicable_percents else None
        breakdown.append((basis.value if basis is not None else None, rate))
        if len(tax.calculated_amounts) > 1 or len(tax.category_codes) > 1:
            raise FeatureExtractionError("RATE_BREAKDOWN_AMBIGUOUS", "ecart_tva_ventilations_ht")
        if not tax.calculated_amounts or tax.calculated_amounts[0].value is None:
            raise FeatureExtractionError("BREAKDOWN_TAX_ABSENT", "ecart_tva_ventilations_ht")
        if tax.calculated_amounts[0].currency_id not in (None, currency):
            raise FeatureExtractionError("CURRENCY_MISMATCH", "ecart_tva_ventilations_ht")
        taxes.append(tax.calculated_amounts[0].value)
        keys.add((tax.category_codes[0].raw_text if tax.category_codes else None, rate))
    rate = _dominant_rate(breakdown)
    return total_ht, total_tva, rate, len(model.line_items), currency, sum(taxes, Decimal("0")), len(keys)


def extract_features(model: Any, provenance: Mapping[str, Any]) -> FeatureRecord:
    """Extrait les features du schéma v2 ; lève `FeatureExtractionError` si une précondition manque."""
    _check_provenance(provenance)
    from models.cii_invoice import CiiInvoice
    from models.credit_note import CreditNote
    from models.ubl_invoice import UblInvoice

    if type(model) in (UblInvoice, CreditNote):
        expected = "CreditNote" if type(model) is CreditNote else "Invoice"
        if provenance["syntax"] != "UBL" or provenance["document_type"] != expected:
            raise FeatureExtractionError("PROVENANCE_MODEL_MISMATCH")
        total_ht, total_tva, rate, lines, currency, breakdown_tax, n_breakdowns = _ubl_features(model)
    elif type(model) is CiiInvoice:
        if provenance["syntax"] != "CII" or provenance["document_type"] != "Invoice":
            raise FeatureExtractionError("PROVENANCE_MODEL_MISMATCH")
        total_ht, total_tva, rate, lines, currency, breakdown_tax, n_breakdowns = _cii_features(model)
    else:
        raise FeatureExtractionError("MODEL_UNSUPPORTED")
    if total_ht == 0:
        raise FeatureExtractionError("TOTAL_HT_ZERO", "ratio_tva_ht")
    record = FeatureRecord(
        total_ht=total_ht, total_tva=total_tva, taux_tva=rate, ratio_tva_ht=total_tva / total_ht,
        nb_lignes=lines, ecart_tva_ventilations_ht=(total_tva - breakdown_tax) / total_ht,
        nb_ventilations_tva=n_breakdowns, container_format=str(provenance["container_format"]),
        syntax=str(provenance["syntax"]), document_type=str(provenance["document_type"]),
        profile_id=provenance.get("profile_id"),
        source_document_sha256=str(provenance["source_document_sha256"]), currency=currency,
        provenance={k: provenance[k] for k in sorted(provenance) if k not in REQUIRED_PROVENANCE},
    )
    record.to_vector()  # valeurs finies vérifiées dès l'extraction
    return record


# ---------------------------------------------------------------------------
# Point d'entrée derrière les gates du pipeline
# ---------------------------------------------------------------------------

V1_PROFILE_IDS = frozenset({
    "AIFE_BASE_UBL_INVOICE", "EN16931_CORE_UBL_INVOICE", "EN16931_CORE_UBL_CREDITNOTE",
    "PEPPOL_BIS_UBL_INVOICE", "PEPPOL_BIS_UBL_CREDITNOTE", "CII_D16B_INVOICE",
})
_PARSED_LEVELS = frozenset({"PARSED", "SEMANTIC_RULES", "FULL_PIPELINE"})


def check_feature_gates(report: Mapping[str, Any]) -> None:
    """L'extraction n'est tentée qu'après un contrôle XSD réussi et un document lu
    par son parser, pour un profil V1 réellement résolu : jamais pour contourner
    un rejet de structure ou un profil inconnu."""
    if report.get("xsd_status") != "PASSED":
        raise FeatureExtractionError("XSD_NOT_PASSED")
    if report.get("processing_status") != "COMPLETED":
        # Refus, profil non pris en charge pour sa version (HD-P02-04), panne : jamais
        # d'extraction pour un document dont le traitement n'est pas allé à son terme.
        raise FeatureExtractionError("PIPELINE_NOT_COMPLETED")
    if report.get("validation_level") not in _PARSED_LEVELS:
        raise FeatureExtractionError("DOCUMENT_NOT_PARSED")
    if report.get("profile_id") not in V1_PROFILE_IDS:
        raise FeatureExtractionError("PROFILE_NOT_SUPPORTED")


def parse_for_features(path: str, syntax: str, document_type: str) -> Any:
    """Modèle commun du document, lu par le parser canonique de sa syntaxe et de son
    type (facture UBL : modèle EN 16931, y compris pour une facture du service AIFE,
    dont le modèle historique ne conserve ni occurrences ni devises)."""
    from parsers.cii_parser import parse_cii_invoice
    from parsers.ubl_creditnote_parser import parse_ubl_creditnote
    from parsers.ubl_invoice_parser import parse_ubl_invoice

    if syntax == "UBL" and document_type == "Invoice":
        return parse_ubl_invoice(path)
    if syntax == "UBL" and document_type == "CreditNote":
        return parse_ubl_creditnote(path)
    if syntax == "CII" and document_type == "Invoice":
        return parse_cii_invoice(path)
    raise FeatureExtractionError("MODEL_UNSUPPORTED")


def extract_document_features(path: str, report: Mapping[str, Any]) -> FeatureRecord:
    """Extraction pour un document déjà validé par l'orchestrateur (rapport fourni)."""
    import hashlib

    check_feature_gates(report)
    syntax, document_type = report.get("syntax"), report.get("document_type")
    try:
        model = parse_for_features(path, syntax, document_type)
    except FeatureExtractionError:
        raise
    except Exception as exc:  # parser : panne contrôlée, déterministe intact
        raise FeatureExtractionError("MODEL_READ_FAILED") from exc
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    provenance = {
        "container_format": report.get("container_format") or "XML", "syntax": syntax,
        "document_type": document_type, "profile_id": report.get("profile_id"),
        "source_document_sha256": digest,
    }
    return extract_features(model, provenance)
