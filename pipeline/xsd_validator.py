# pipeline/xsd_validator.py
# Validation syntaxique XSD — niveau 1
# Choisit le bon XSD selon le type de document
# Déduplique les erreurs XSD répétées

import os
import xmlschema
from dataclasses import dataclass, field
from typing import List, Optional
from lxml import etree

# Chemins XSD disponibles
XSD_UBL_INVOICE_PATH    = os.path.join("schemas", "F1BASE_UBL-invoice-2.1.xsd")
XSD_UBL_CREDITNOTE_PATH = os.path.join(
    "schemas", "F1BASE_UBL-CreditNote-2.1.xsd"
)

# Namespaces racine reconnus
NS_UBL_INVOICE    = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
NS_UBL_CREDITNOTE = "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2"


@dataclass
class XsdError:
    """
    Représente une erreur de validation XSD.
    Champs ajoutés : column, occurrences.
    """
    code:        str           = "IRR_SYNTAX"
    message:     str           = ""
    path:        str           = ""
    line:        Optional[int] = None
    column:      Optional[int] = None
    occurrences: int           = 1


@dataclass
class XsdValidationResult:
    """
    Résultat complet de la validation XSD.
    Champs ajoutés : xsd_used, document_type.
    """
    is_valid:      bool            = False
    errors:        List[XsdError]  = field(default_factory=list)
    xsd_used:      Optional[str]   = None
    document_type: Optional[str]   = None

    def has_errors(self) -> bool:
        return not self.is_valid


# Cache schémas — chargement unique
_schema_cache: dict = {}


def _load_schema(xsd_path: str) -> xmlschema.XMLSchema:
    abs_path = os.path.abspath(xsd_path)
    if abs_path not in _schema_cache:
        _schema_cache[abs_path] = xmlschema.XMLSchema(abs_path)
    return _schema_cache[abs_path]


def _detect_document_type(filepath: str) -> tuple[str, Optional[str]]:
    """
    Lit l'élément racine et retourne (document_type, xsd_path_or_None).

    Phase 1 :
      ('Invoice',    'schemas/F1BASE_UBL-invoice-2.1.xsd')
      ('CreditNote', None)  — non supporté, UNSUPPORTED_DOCUMENT_TYPE
      ('Unknown',    None)  — non supporté, UNSUPPORTED_DOCUMENT_TYPE

    Phase 2 (à activer plus tard) :
      Remplacer "return 'CreditNote', None" par :
      if os.path.exists(XSD_UBL_CREDITNOTE_PATH):
          return 'CreditNote', XSD_UBL_CREDITNOTE_PATH
      return 'CreditNote', None
    """
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        tree = etree.parse(filepath, parser)
    except etree.XMLSyntaxError:
        return "Unknown", None

    root = tree.getroot()
    tag  = root.tag

    if tag == f"{{{NS_UBL_INVOICE}}}Invoice":
        return "Invoice", XSD_UBL_INVOICE_PATH

    if tag == f"{{{NS_UBL_CREDITNOTE}}}CreditNote":
        # Phase 1 — CreditNote détecté mais non supporté.
        # Le XSD existe peut-être dans schemas/ mais on ne l'utilise pas encore.
        # En Phase 2 : activer la logique commentée dans la docstring.
        return "CreditNote", None

    return "Unknown", None


def _format_error_message(err) -> str:
    raw = str(err.message) if err.message else str(err)

    if "xsd:sequence" in raw or "model='sequence'" in raw:
        return (
            f"Ordre des balises non conforme au schéma XSD. "
            f"Le schéma impose un ordre strict (xsd:sequence). "
            f"Chemin : {err.path}"
        )
    if "is not valid" in raw and "minOccurs" in raw:
        return f"Élément obligatoire absent ou mal positionné : {err.path}"
    if "is not an element of the element list" in raw:
        return f"Balise non reconnue ou mal placée : {err.path}"
    return raw


def _deduplicate_errors(raw_errors: list) -> List[XsdError]:
    """
    Déduplique les erreurs XSD par (path + message_court).
    Incrémente occurrences pour les doublons.
    """
    seen: dict = {}

    for err in raw_errors:
        path    = str(err.path) if err.path else ""
        message = _format_error_message(err)
        key     = f"IRR_SYNTAX|{path}|{message[:80]}"
        line    = err.sourceline if hasattr(err, "sourceline") else None

        if key in seen:
            seen[key].occurrences += 1
        else:
            seen[key] = XsdError(
                code        = "IRR_SYNTAX",
                message     = message,
                path        = path,
                line        = line,
                column      = None,
                occurrences = 1,
            )

    return list(seen.values())


def validate_xsd(
    filepath: str,
    xsd_path: str = None
) -> XsdValidationResult:
    """
    Valide un fichier XML contre le bon schéma XSD.

    Nouveautés :
    - Détecte le type de document (Invoice / CreditNote / Unknown).
    - Choisit le XSD approprié automatiquement.
    - Retourne UNSUPPORTED_DOCUMENT_TYPE pour CreditNote sans XSD.
    - Déduplique les erreurs répétées.
    - Ajoute line, column, occurrences dans chaque erreur.
    """
    result = XsdValidationResult()

    # Détecter type de document
    doc_type, detected_xsd = _detect_document_type(filepath)
    result.document_type = doc_type

    # CreditNote sans XSD disponible
    if doc_type == "CreditNote" and detected_xsd is None:
        result.is_valid = False
        result.xsd_used = None
        result.errors.append(XsdError(
            code        = "UNSUPPORTED_DOCUMENT_TYPE",
            message     = (
                "Le document CreditNote est détecté mais non encore "
                "supporté par ce prototype."
            ),
            path        = "/CreditNote",
            line        = None,
            column      = None,
            occurrences = 1,
        ))
        return result

    # Type inconnu
    if doc_type == "Unknown":
        result.is_valid = False
        result.xsd_used = None
        result.errors.append(XsdError(
            code        = "UNSUPPORTED_DOCUMENT_TYPE",
            message     = (
                "Type de document non reconnu. "
                "Ce prototype supporte uniquement les fichiers Invoice UBL 2.1."
            ),
            path        = "/",
            line        = None,
            column      = None,
            occurrences = 1,
        ))
        return result

    # Choisir le XSD
    xsd_to_use      = xsd_path if xsd_path else detected_xsd
    result.xsd_used = os.path.basename(xsd_to_use)

    try:
        schema = _load_schema(xsd_to_use)
    except Exception as e:
        result.errors.append(XsdError(
            code    = "IRR_SYNTAX",
            message = f"Impossible de charger le schéma XSD : {str(e)}",
            path    = "",
        ))
        return result

    raw_errors = list(schema.iter_errors(filepath))

    if not raw_errors:
        result.is_valid = True
        return result

    result.errors = _deduplicate_errors(raw_errors)
    return result