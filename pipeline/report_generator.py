# pipeline/report_generator.py
# Étape 6 du pipeline — génération du rapport JSON final

import json
import os
from datetime import datetime
from typing import Optional

from pipeline.input_handler import InputError
from pipeline.xsd_validator import XsdValidationResult
from pipeline.rules_validator import RulesValidationResult

# Codes de statut officiels AIFE
STATUS_ACCEPTED       = 250
STATUS_REJECTED       = 251
STATUS_ACCEPTED_LABEL = "ACCEPTEE"
STATUS_REJECTED_LABEL = "REJETEE"

# Sources de validation officielles
SOURCES_VALIDATION = {
    "xsd":              "F1BASE_UBL-invoice-2.1.xsd (specifications AIFE v3.1)",
    "regles_metier":    "Annexe 7 — Regles de gestion V1.8 (AIFE v3.1)",
    "norme_semantique": "EN16931-1 (CEN, 2017)"
}


def generate_report(
    invoice_id:      Optional[str],
    format_detected: Optional[str],
    input_error:     Optional[InputError]            = None,
    xsd_result:      Optional[XsdValidationResult]  = None,
    rules_result:    Optional[RulesValidationResult] = None,
    anomaly_score:   Optional[float]                 = None,
    output_dir:      str                             = "reports/json",
    document_type:   Optional[str]                  = None,
    xsd_used:        Optional[str]                  = None,
) -> dict:
    """
    Génère le rapport JSON final du pipeline de validation.

    Signature identique à l'original pour les 7 premiers paramètres.
    Nouveaux paramètres optionnels ajoutés EN FIN : document_type, xsd_used.
    Rétrocompatible à 100% avec tous les anciens appels.

    Logique de statut :
      - Si input_error       → statut 251, une erreur IRR_xx
      - Si xsd échoue        → statut 251, erreurs IRR_SYNTAX
      - Si règles échouent   → statut 251, erreurs REJ_SEMAN
      - Si tout passe        → statut 250, aucune erreur
    """

    # --- Collecter toutes les erreurs ---
    all_errors = []

    # Erreur Input Handler
    if input_error is not None:
        all_errors.append({
            "niveau":         "CONTROLE ENTREE",
            "code":           input_error.code,
            "regle":          input_error.code,
            "ligne":          None,
            "colonne":        None,
            "message":        input_error.message,
            "recommandation": _get_input_recommendation(input_error.code),
        })

    # Erreurs XSD
    if xsd_result is not None and xsd_result.has_errors():
        _xsd_name = (
            xsd_used
            or (xsd_result.xsd_used if xsd_result.xsd_used else
                "F1BASE_UBL-invoice-2.1.xsd")
        )
        for err in xsd_result.errors:
            all_errors.append({
                "niveau": (
                    "DETECTION FORMAT"
                    if err.code == "UNSUPPORTED_DOCUMENT_TYPE"
                    else "SYNTAXIQUE XSD"
                ),
                "code":           err.code,
                "regle":          err.code,
                "chemin":         err.path,
                "ligne":          err.line,
                "colonne":        getattr(err, "column", None),
                "occurrences":    getattr(err, "occurrences", 1),
                "message":        err.message,
                "recommandation": (
                    "Ajouter le schéma XSD CreditNote ou limiter "
                    "les tests aux factures Invoice."
                    if err.code == "UNSUPPORTED_DOCUMENT_TYPE"
                    else (
                        f"Corriger la structure XML selon le schéma "
                        f"{_xsd_name} (AIFE v3.1)."
                    )
                ),
            })

    # Erreurs métier
    if rules_result is not None and rules_result.has_errors():
        for err in rules_result.errors:
            error_entry = {
                "niveau":         "REGLE METIER",
                "code":           err.code,
                "regle":          err.rule_id,
                "champ_bt":       err.bt,
                "nom_champ":      err.field_name,
                "balise_xml":     err.xml_tag,
                "valeur_recue":   err.received_value,
                "ligne":          None,
                "colonne":        None,
                "message":        err.message,
                "recommandation": err.recommendation,
            }
            # BR-S-9 : ajouter valeur_attendue
            if err.expected_value is not None:
                error_entry["valeur_attendue"] = err.expected_value
            all_errors.append(error_entry)

    # --- Déterminer le statut global ---
    is_valid     = len(all_errors) == 0
    status_code  = STATUS_ACCEPTED if is_valid else STATUS_REJECTED
    status_label = STATUS_ACCEPTED_LABEL if is_valid else STATUS_REJECTED_LABEL

    # --- Interprétation du score d'anomalie ---
    anomaly_interpretation = None
    if anomaly_score is not None:
        anomaly_interpretation = (
            "Valeurs statistiquement normales — aucune anomalie détectée."
            if anomaly_score >= 0
            else "Valeurs statistiquement inhabituelles — vérification recommandée."
        )

    # --- Résoudre document_type et xsd_used ---
    # Priorité : paramètre explicite > valeur dans xsd_result > défaut
    _document_type = (
        document_type
        or (xsd_result.document_type if xsd_result else None)
        or "INCONNU"
    )
    _xsd_used_final = (
        xsd_used
        or (xsd_result.xsd_used if xsd_result else None)
    )

    # --- Construire le rapport ---
    report = {
        "facture_id":              invoice_id or "INCONNU",
        "date_validation":         datetime.now().isoformat(timespec="seconds"),
        "document_type":           _document_type,
        "format_detecte":          format_detected or "INCONNU",
        "xsd_used":                _xsd_used_final,
        "profil":                  "BASE",
        "statut":                  status_label,
        "code_statut":             status_code,
        "nb_erreurs":              len(all_errors),
        "erreurs":                 all_errors,
        "score_anomalie":          anomaly_score,
        "interpretation_anomalie": anomaly_interpretation,
        "sources_validation":      SOURCES_VALIDATION,
    }

    # --- Sauvegarder le fichier JSON ---
    os.makedirs(output_dir, exist_ok=True)
    filename = _build_filename(invoice_id, status_code)
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    report["_filepath"] = filepath
    return report


def _build_filename(invoice_id: Optional[str], status_code: int) -> str:
    """Format : rapport_FAC-2024-001_250_20260509T143000.json"""
    safe_id   = (invoice_id or "INCONNU").replace("/", "-").replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return f"rapport_{safe_id}_{status_code}_{timestamp}.json"


def _get_input_recommendation(code: str) -> str:
    """Retourne une recommandation pour chaque code d'erreur Input Handler."""
    return {
        "IRR_VIDE":   "Vérifier que le fichier existe et n'est pas vide.",
        "IRR_TYPE":   (
            "Vérifier que le fichier est bien encodé en UTF-8 "
            "et que l'extension est .xml ou .pdf."
        ),
        "IRR_TAILLE": "Réduire la taille du fichier en dessous de 120 Mo.",
    }.get(code, "Corriger le fichier et soumettre à nouveau.")