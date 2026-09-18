# pipeline/format_detector.py
# Étape 2 du pipeline — détection automatique du format du fichier
#
# Façade legacy (R5) : les valeurs et la forme historiques de detect_format()
# sont conservées ; le chemin XML délègue à la détection prudente typée de
# profiles/detector.py (detect_document) et convertit uniquement les faits
# syntaxiques établis (UBL/CII/inconnu). Le libellé legacy FORMAT_CII reste
# historique et ne prouve jamais SyntaxVersion.CII_D22B. La branche PDF
# historique (PyMuPDF/fitz, heuristique transitoire « factur-x.xml ») est
# préservée telle quelle : elle ne prouve ni CII embarqué exploitable, ni
# PDF/A-3, ni le profil FACTURX_CII.

import os
from pathlib import Path

from pipeline.input_handler import InputError
from profiles.detector import (
    CII_NAMESPACE,
    UBL_CREDITNOTE_NAMESPACE,
    UBL_INVOICE_NAMESPACE,
    detect_document,
)
from profiles.models import SyntaxType


# --- Namespaces de référence ---
# Ces namespaces permettent d'identifier le format sans ambiguïté.
# Définis canoniquement dans profiles/detector.py et réexportés ici pour
# compatibilité (UBL_INVOICE_NAMESPACE, UBL_CREDITNOTE_NAMESPACE, CII_NAMESPACE).

# Nom obligatoire du fichier XML embarqué dans un Factur-X
FACTURX_EMBEDDED_FILENAME = "factur-x.xml"


# --- Constantes de format ---
FORMAT_UBL = "UBL 2.1"
FORMAT_CII = "CII D22B"
FORMAT_FACTURX = "Factur-X"
FORMAT_PDF_OCR = "PDF_OCR"
FORMAT_UNKNOWN = "UNKNOWN"


class FormatDetectionError(Exception):
    """
    Exception levée quand le format ne peut pas être détecté.
    """
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def detect_format(filepath: str) -> str:
    """
    Détecte automatiquement le format d'un fichier de facture.

    Logique de détection :
      - Si extension .xml → inspecter l'élément racine et les namespaces
          * Racine 'Invoice' + namespace UBL     → FORMAT_UBL
          * Racine 'CreditNote' + namespace UBL  → FORMAT_UBL
          * Racine 'CrossIndustryInvoice' + CII  → FORMAT_CII
          * Autre                                → FORMAT_UNKNOWN
      - Si extension .pdf → inspecter les pièces jointes
          * Contient factur-x.xml embarqué       → FORMAT_FACTURX
          * Pas de XML embarqué                  → FORMAT_PDF_OCR

    Paramètres :
      filepath : chemin vers le fichier (déjà validé par check_file)

    Retourne :
      Une constante de format : FORMAT_UBL, FORMAT_CII,
      FORMAT_FACTURX, FORMAT_PDF_OCR ou FORMAT_UNKNOWN.

    Lève :
      FormatDetectionError si le fichier ne peut pas être lu.
    """
    _, extension = os.path.splitext(filepath)
    extension = extension.lower()

    if extension == ".xml":
        return _detect_xml_format(filepath)
    elif extension == ".pdf":
        return _detect_pdf_format(filepath)
    else:
        raise FormatDetectionError(
            f"Extension '{extension}' non supportée pour la détection de format."
        )


def _detect_xml_format(filepath: str) -> str:
    """
    Détecte le format d'un fichier XML via la détection prudente typée
    (profiles/detector.py) : lecture sécurisée minimale (resolve_entities=False,
    no_network=True, DOCTYPE rejeté) puis conversion legacy des seuls faits
    syntaxiques établis. Aucun resolved_profile_id n'est exigé : un UBL au
    profil inconnu reste FORMAT_UBL.
    """
    try:
        detection = detect_document(Path(filepath))
    except InputError as e:
        # Contrat d'erreur de la façade préservé à sa frontière, cause conservée.
        raise FormatDetectionError(
            f"Impossible de lire le XML pour détecter le format : {e.message}"
        ) from e

    if detection.syntax is SyntaxType.UBL:
        return FORMAT_UBL

    if detection.syntax is SyntaxType.CII:
        return FORMAT_CII

    # Cas où le namespace n'est pas reconnu
    return FORMAT_UNKNOWN


def _detect_pdf_format(filepath: str) -> str:
    """
    Détecte si un PDF est un Factur-X (contient factur-x.xml embarqué)
    ou un PDF non structuré (pour OCR).

    Utilise PyMuPDF (fitz) pour accéder aux pièces jointes du PDF.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise FormatDetectionError(
            "PyMuPDF n'est pas installé. "
            "Installez-le avec : pip install PyMuPDF"
        )

    try:
        doc = fitz.open(filepath)
    except Exception as e:
        raise FormatDetectionError(
            f"Impossible d'ouvrir le PDF : {str(e)}"
        )

    # Chercher factur-x.xml dans les pièces jointes.
    # Heuristique historique transitoire : le seul nom de la pièce jointe ne
    # prouve ni un CII embarqué exploitable, ni PDF/A-3, ni le profil FACTURX_CII.
    try:
        for i in range(doc.embfile_count()):
            info = doc.embfile_info(i)
            filename = info.get("filename", "").lower()
            if filename == FACTURX_EMBEDDED_FILENAME:
                return FORMAT_FACTURX
    finally:
        doc.close()

    return FORMAT_PDF_OCR
