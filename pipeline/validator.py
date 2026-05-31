# pipeline/validator.py
# Orchestrateur du pipeline complet de validation
# Correction : XSD validé AVANT parse_ubl pour gérer CreditNote proprement

from typing import Optional
from lxml import etree

from pipeline.input_handler import check_file, InputError
from pipeline.format_detector import detect_format, FormatDetectionError, FORMAT_UBL
from parsers.ubl_parser import parse_ubl
from pipeline.xsd_validator import validate_xsd
from pipeline.rules_validator import validate_rules
from pipeline.report_generator import generate_report


def validate_invoice(filepath: str, output_dir: str = "reports/json") -> dict:
    """
    Pipeline complet de validation d'une facture électronique.

    Étapes :
      1. Input Handler   — vérification préliminaire du fichier
      2. Format Detector — détection UBL / CII / Factur-X
      3. Validation XSD  — niveau 1 syntaxique (AVANT le parsing)
                           détecte CreditNote → UNSUPPORTED_DOCUMENT_TYPE
                           arrête le pipeline si erreur
      4. Parser UBL      — extraction des Business Terms
                           uniquement si XSD valide ET document_type == Invoice
      5. Règles métier   — niveau 2 sémantique (collecte exhaustive)
      6. Rapport JSON    — génération du rapport final
    """

    invoice_id    = None
    format_det    = None
    document_type = None
    xsd_used      = None

    # ============================================================
    # ÉTAPE 1 — Input Handler
    # ============================================================
    try:
        filepath = check_file(filepath)
    except InputError as e:
        return generate_report(
            invoice_id=None,
            format_detected=None,
            input_error=e,
            output_dir=output_dir
        )

    # ============================================================
    # ÉTAPE 2 — Détection du format
    # ============================================================
    try:
        format_det = detect_format(filepath)
    except FormatDetectionError as e:
        err = InputError(code="IRR_TYPE", message=str(e.message))
        return generate_report(
            invoice_id=None,
            format_detected=None,
            input_error=err,
            output_dir=output_dir
        )

    # Format non supporté (CII, Factur-X, etc.)
    if format_det != FORMAT_UBL:
        err = InputError(
            code="IRR_TYPE",
            message=(
                f"Format '{format_det}' détecté. "
                "Seul UBL 2.1 est supporté en Phase 1. "
                "CII D22B et Factur-X seront ajoutés en Phase 2."
            )
        )
        return generate_report(
            invoice_id=None,
            format_detected=format_det,
            input_error=err,
            output_dir=output_dir
        )

    # ============================================================
    # ÉTAPE 3 — Validation XSD AVANT le parsing
    # Raison : CreditNote doit retourner UNSUPPORTED_DOCUMENT_TYPE
    # et non IRR_TYPE depuis le parser UBL.
    # ============================================================
    xsd_result    = validate_xsd(filepath)
    document_type = xsd_result.document_type
    xsd_used      = xsd_result.xsd_used

    if xsd_result.has_errors():
        # Arrêt du pipeline — CreditNote, Unknown, ou Invoice mal formée
        # Tentative d'extraction légère de cbc:ID pour enrichir le rapport.
        # Ne lance pas parse_ubl(), ne lance pas validate_rules().
        invoice_id = _extract_id_light(filepath)
        return generate_report(
            invoice_id=invoice_id,
            format_detected=format_det,
            input_error=None,
            xsd_result=xsd_result,
            output_dir=output_dir,
            document_type=document_type,
            xsd_used=xsd_used,
        )

    # ============================================================
    # ÉTAPE 4 — Parsing UBL
    # Uniquement si XSD valide ET document_type == "Invoice"
    # Un CreditNote valide XSD (si XSD dispo) ne serait pas parsé ici
    # ============================================================
    if document_type != "Invoice":
        err = InputError(
            code="IRR_TYPE",
            message=(
                f"Type de document '{document_type}' non supporté "
                "pour la validation métier. "
                "Seul le type Invoice est pris en charge."
            )
        )
        return generate_report(
            invoice_id=None,
            format_detected=format_det,
            input_error=err,
            output_dir=output_dir,
            document_type=document_type,
            xsd_used=xsd_used,
        )

    try:
        invoice    = parse_ubl(filepath)
        invoice_id = invoice.invoice_id
    except Exception as e:
        err = InputError(
            code="IRR_TYPE",
            message=f"Erreur de parsing UBL : {str(e)}"
        )
        return generate_report(
            invoice_id=None,
            format_detected=format_det,
            input_error=err,
            output_dir=output_dir,
            document_type=document_type,
            xsd_used=xsd_used,
        )

    # ============================================================
    # ÉTAPE 5 — Validation métier (19 règles)
    # ============================================================
    rules_result = validate_rules(invoice)

    # ============================================================
    # ÉTAPE 6 — Rapport JSON final
    # ============================================================
    return generate_report(
        invoice_id=invoice_id,
        format_detected=format_det,
        input_error=None,
        xsd_result=xsd_result,
        rules_result=rules_result,
        anomaly_score=None,
        output_dir=output_dir,
        document_type=document_type,
        xsd_used=xsd_used,
    )

# ------------------------------------------------------------------ #
#  Helper privé — extraction légère de cbc:ID
# ------------------------------------------------------------------ #

def _extract_id_light(filepath: str) -> Optional[str]:
    """
    Extraction légère du numéro de facture (cbc:ID) depuis un fichier XML.

    Utilisée uniquement après un échec XSD pour enrichir le rapport JSON
    avec l'identifiant du document, même quand la validation a échoué.

    Conditions strictes — cette fonction :
      - ne lance PAS parse_ubl()
      - ne lance PAS validate_rules()
      - ne considère PAS le document comme valide
      - extrait UNIQUEMENT cbc:ID (premier enfant direct de la racine)
      - retourne None silencieusement si toute erreur survient

    Cas où elle retourne None (attendu et correct) :
      - XML mal formé (lxml ne peut pas parser)
      - cbc:ID absent du document
      - toute autre exception
    """
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        tree   = etree.parse(filepath, parser)
        root   = tree.getroot()
        NS_CBC = (
            "urn:oasis:names:specification:ubl:"
            "schema:xsd:CommonBasicComponents-2"
        )
        # Chercher cbc:ID enfant direct de la racine en priorité
        # (c'est l'identifiant de la facture, pas un ID imbriqué)
        el = root.find(f"{{{NS_CBC}}}ID")
        if el is None:
            # Fallback : premier cbc:ID dans le document
            el = root.find(f".//{{{NS_CBC}}}ID")
        if el is not None and el.text and el.text.strip():
            return el.text.strip()
    except Exception:
        pass
    return None