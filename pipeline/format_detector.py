# pipeline/format_detector.py
# Étape 2 du pipeline — détection automatique du format du fichier

import os
from lxml import etree


# --- Namespaces de référence ---
# Ces namespaces permettent d'identifier le format sans ambiguïté.

UBL_INVOICE_NAMESPACE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
UBL_CREDITNOTE_NAMESPACE = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"
CII_NAMESPACE = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"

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
    Détecte le format d'un fichier XML en lisant son élément racine.
    """
    parser = etree.XMLParser(
        resolve_entities=False,
        no_network=True
    )

    try:
        tree = etree.parse(filepath, parser)
    except etree.XMLSyntaxError as e:
        raise FormatDetectionError(
            f"Impossible de lire le XML pour détecter le format : {str(e)}"
        )

    root = tree.getroot()

    # L'élément racine en lxml a la forme '{namespace}LocalName'
    # On extrait les deux parties séparément.
    tag = root.tag  # exemple : '{urn:oasis:...Invoice-2}Invoice'

    if tag == f"{{{UBL_INVOICE_NAMESPACE}}}Invoice":
        return FORMAT_UBL

    if tag == f"{{{UBL_CREDITNOTE_NAMESPACE}}}CreditNote":
        return FORMAT_UBL

    if tag == f"{{{CII_NAMESPACE}}}CrossIndustryInvoice":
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

    # Chercher factur-x.xml dans les pièces jointes
    for i in range(doc.embfile_count()):
        info = doc.embfile_info(i)
        filename = info.get("filename", "").lower()
        if filename == FACTURX_EMBEDDED_FILENAME:
            doc.close()
            return FORMAT_FACTURX

    doc.close()
    return FORMAT_PDF_OCR