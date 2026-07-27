# pipeline/report_generator.py
# Étape 6 du pipeline — génération du rapport JSON final

import json
import os
from datetime import datetime
from typing import Optional
import re

from pipeline.input_handler import InputError
from pipeline.xsd_validator import XsdValidationResult
from pipeline.rules_validator import RulesValidationResult

STATUS_ACCEPTED       = 250
STATUS_REJECTED       = 251
STATUS_ACCEPTED_LABEL = "ACCEPTEE"
STATUS_REJECTED_LABEL = "REJETEE"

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
    all_errors = []

    # Erreur Input Handler
    if input_error is not None:
        all_errors.append({
            "niveau":         "CONTROLE ENTREE",
            "code":           input_error.code,
            "regle":          input_error.code,
            "ligne":          getattr(input_error, "line", None),
            "colonne":        getattr(input_error, "column", None),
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
                "message":        (
                    re.sub(
                        r"[ \t]*\r?\n(?:[ \t]*\r?\n)*[ \t]*",
                        " ",
                        err.message,
                    )
                    if err.code == "IRR_SYNTAX"
                    and isinstance(err.message, str)
                    else err.message
                ),
                "recommandation": (
                    "Transmettre un document UBL de type Invoice ou utiliser "
                    "une version du validateur compatible avec CreditNote."
                    if err.code == "UNSUPPORTED_DOCUMENT_TYPE"
                    else (
                        getattr(err, "recommendation", None)
                        or f"Corriger la structure XML selon le schéma "
                           f"{_xsd_name} (AIFE v3.1)."
                    )
                ),
            })

    # Erreurs métier — ligne maintenant lue depuis err.line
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
                "ligne":          getattr(err, "line", None),  # ← corrigé
                "colonne":        None,
                "message":        err.message,
                "recommandation": err.recommendation,
            }
            if err.expected_value is not None:
                error_entry["valeur_attendue"] = err.expected_value
            all_errors.append(error_entry)

    is_valid     = len(all_errors) == 0
    status_code  = STATUS_ACCEPTED if is_valid else STATUS_REJECTED
    status_label = STATUS_ACCEPTED_LABEL if is_valid else STATUS_REJECTED_LABEL

    anomaly_interpretation = None
    if anomaly_score is not None:
        anomaly_interpretation = (
            "Valeurs statistiquement normales — aucune anomalie détectée."
            if anomaly_score >= 0
            else "Valeurs statistiquement inhabituelles — vérification recommandée."
        )

    _document_type = (
        document_type
        or (xsd_result.document_type if xsd_result else None)
        or "INCONNU"
    )
    _xsd_used_final = (
        xsd_used
        or (xsd_result.xsd_used if xsd_result else None)
    )

    # --- Profil et sources : conditionnels selon l'étape d'arrêt du pipeline ---
    # Cas 1 : arrêt avant toute validation (input_error seul, aucun XSD ni règles)
    _has_only_input_error = (
        input_error is not None
        and xsd_result is None
        and rules_result is None
    )
    # Cas 2 : document détecté mais non supporté (CreditNote, Unknown)
    _has_unsupported = (
        xsd_result is not None
        and any(e.code == "UNSUPPORTED_DOCUMENT_TYPE" for e in xsd_result.errors)
    )
    # Cas 3 : XSD en échec (IRR_SYNTAX) — le pipeline s'arrête avant parse_ubl()
    # et validate_rules() ; seule la validation XSD a réellement été exécutée.
    _has_xsd_error_only = (
        xsd_result is not None
        and xsd_result.has_errors()
        and not _has_unsupported
        and rules_result is None
    )

    # Cas 4 : XSD réellement exécuté avec succès, mais le pipeline s'arrête
    # avant validate_rules() pour une autre raison que l'échec XSD lui-même
    # (ex. exception contrôlée du parser métier après XSD valide). Signal
    # fiable : xsd_used explicitement renseigné par l'appelant — jamais
    # déduit de la seule présence d'un input_error.
    _xsd_ran_without_rules = _has_only_input_error and bool(_xsd_used_final)

    if _has_only_input_error:
        _profil  = "INCONNU"
        _sources = (
            {"xsd": SOURCES_VALIDATION["xsd"]}
            if _xsd_ran_without_rules
            else {}
        )
    elif _has_unsupported:
        _profil  = "UNSUPPORTED"
        _sources = {}
    elif _has_xsd_error_only:
        # Profil inchangé (BASE) — seule la fidélité de sources_validation
        # est corrigée ici : ne déclarer que la source réellement appliquée.
        _profil  = "BASE"
        _sources = {"xsd": SOURCES_VALIDATION["xsd"]}
    else:
        _profil  = "BASE"
        _sources = SOURCES_VALIDATION

    report = {
        "facture_id":              invoice_id or "INCONNU",
        "date_validation":         datetime.now().isoformat(timespec="seconds"),
        "document_type":           _document_type,
        "format_detecte":          format_detected or "INCONNU",
        "xsd_used":                _xsd_used_final,
        "profil":                  _profil,
        "statut":                  status_label,
        "code_statut":             status_code,
        "nb_erreurs":              len(all_errors),
        "erreurs":                 all_errors,
        "score_anomalie":          anomaly_score,
        "interpretation_anomalie": anomaly_interpretation,
        "sources_validation":      _sources,
    }

    os.makedirs(output_dir, exist_ok=True)
    filename = _build_filename(invoice_id, status_code)
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    report["_filepath"] = filepath
    return report


def _build_filename(invoice_id: Optional[str], status_code: int) -> str:
    safe_id   = (invoice_id or "INCONNU").replace("/", "-").replace(" ", "_")
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return f"rapport_{safe_id}_{status_code}_{timestamp}.json"


def _get_input_recommendation(code: str) -> str:
    return {
        # --- Codes historiques — conservés pour rétrocompatibilité ---
        "IRR_VIDE":             "Vérifier que le fichier existe et n'est pas vide.",
        "IRR_TAILLE":           "Réduire la taille du fichier en dessous de 120 Mo.",
        "IRR_TYPE": (
            "Vérifier que le fichier est bien encodé en UTF-8 "
            "et que l'extension est .xml ou .pdf."
        ),
        # --- Nouveaux codes XML ---
        "IRR_EMPTY_FILE": (
            "Vérifier que l'export XML a été généré correctement, "
            "puis transmettre un fichier contenant une facture UBL valide."
        ),
        "IRR_XML_MALFORMED": (
            "Corriger le document XML conformément au message indiqué, "
            "puis vérifier sa syntaxe et supprimer toute construction XML "
            "signalée comme non autorisée."
        ),
        "IRR_XML_INVALID_CHAR": (
            "Vérifier la zone indiquée dans le message, "
            "supprimer les caractères non autorisés, "
            "puis exporter à nouveau le document en UTF-8."
        ),
        "IRR_NOT_XML": (
            "Transmettre un fichier XML bien formé contenant une facture UBL 2.1."
        ),
    }.get(code, "Corriger le fichier et soumettre à nouveau.")