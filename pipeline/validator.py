# pipeline/validator.py
# Orchestrateur du pipeline complet de validation
# Coordonne les 6 étapes dans l'ordre correct

from typing import Optional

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
      1. Input Handler  — vérification préliminaire du fichier
      2. Format Detector — détection UBL / CII / Factur-X
      3. Parser         — extraction des Business Terms
      4. Validation XSD — niveau 1 syntaxique (arrêt si erreur)
      5. Règles métier  — niveau 2 sémantique (collecte exhaustive)
      6. Rapport JSON   — génération du rapport final

    Paramètres :
      filepath   : chemin vers le fichier à valider
      output_dir : dossier de sortie pour le rapport JSON

    Retourne :
      Le rapport JSON sous forme de dictionnaire Python.
      Le fichier rapport est aussi sauvegardé dans output_dir.
    """

    invoice_id = None
    format_detected = None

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
        format_detected = detect_format(filepath)
    except FormatDetectionError as e:
        from pipeline.input_handler import InputError as IE
        err = IE(code="IRR_TYPE", message=str(e.message))
        return generate_report(
            invoice_id=None,
            format_detected=None,
            input_error=err,
            output_dir=output_dir
        )

    # ============================================================
    # ÉTAPE 3 — Parsing
    # ============================================================
    invoice = None
    if format_detected == FORMAT_UBL:
        try:
            invoice = parse_ubl(filepath)
            invoice_id = invoice.invoice_id
        except Exception as e:
            from pipeline.input_handler import InputError as IE
            err = IE(
                code="IRR_TYPE",
                message=f"Erreur de parsing UBL : {str(e)}"
            )
            return generate_report(
                invoice_id=None,
                format_detected=format_detected,
                input_error=err,
                output_dir=output_dir
            )
    else:
        # CII et Factur-X seront ajoutés en Phase B
        from pipeline.input_handler import InputError as IE
        err = IE(
            code="IRR_TYPE",
            message=(
                f"Format '{format_detected}' détecté. "
                f"Seul UBL 2.1 est supporté en Phase 1. "
                f"CII D22B et Factur-X seront ajoutés en Phase 2."
            )
        )
        return generate_report(
            invoice_id=None,
            format_detected=format_detected,
            input_error=err,
            output_dir=output_dir
        )

    # ============================================================
    # ÉTAPE 4 — Validation XSD
    # ============================================================
    xsd_result = validate_xsd(filepath)

    if xsd_result.has_errors():
        # ARRÊT DU PIPELINE — données structurellement invalides
        return generate_report(
            invoice_id=invoice_id,
            format_detected=format_detected,
            xsd_result=xsd_result,
            output_dir=output_dir
        )

    # ============================================================
    # ÉTAPE 5 — Validation métier (19 règles)
    # ============================================================
    rules_result = validate_rules(invoice)

    # ============================================================
    # ÉTAPE 6 — Rapport JSON
    # anomaly_score=None jusqu'à l'implémentation de B1
    # ============================================================
    return generate_report(
        invoice_id=invoice_id,
        format_detected=format_detected,
        xsd_result=xsd_result,
        rules_result=rules_result,
        anomaly_score=None,
        output_dir=output_dir
    )