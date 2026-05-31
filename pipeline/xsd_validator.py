# pipeline/xsd_validator.py
# Validation syntaxique XSD — niveau 1
# Choisit le bon XSD selon le type de document
# Déduplique les erreurs XSD répétées

import os
import re
import xmlschema
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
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
    Champs ajoutés : column, occurrences, recommendation.
    """
    code:           str           = "IRR_SYNTAX"
    message:        str           = ""
    path:           str           = ""
    line:           Optional[int] = None
    column:         Optional[int] = None
    occurrences:    int           = 1
    recommendation: Optional[str] = None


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


def _detect_document_type(filepath: str) -> Tuple[str, Optional[str]]:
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


def _format_error_message(err) -> Tuple[str, str]:
    """
    Retourne (message, recommendation) pour une erreur XSD.

    Distingue 3 cas :
      - Cas 1 : violation d'ordre xsd:sequence
      - Cas 2 : balise obligatoire absente (minOccurs)
      - Cas 3 : balise non autorisée à cet emplacement

    Masque les chemins Windows/temp locaux.
    Préserve ligne et colonne si disponibles dans le message brut.
    N'expose jamais xsd:sequence dans les messages utilisateurs.
    """
    raw  = str(err.message) if err.message else str(err)
    path = str(err.path) if err.path else ""

    # Masquer les chemins locaux Windows/temp — conserver ligne/colonne
    clean_raw = re.sub(r'\s*\(file:/[^\)]+\)', '', raw)
    clean_raw = re.sub(r'\s*\([A-Z]:\\[^\)]+\)', '', clean_raw).strip()

    # Extraire le dernier élément du chemin XML pour référence de balise
    _path_last = path.rstrip("/").rsplit("/", 1)[-1] if "/" in path else path

    # --- Cas 1 : violation d'ordre xsd:sequence ---
    if "xsd:sequence" in raw or "model='sequence'" in raw:
        # Tentative d'extraction des noms de balises trouvée / attendue
        # depuis le message brut xmlschema (best-effort, fallback propre)
        found_m = re.search(
            r"[Tt]ag\s+['\"{]?(?:\{[^}]+\})?(\w[\w:-]*)['\"}]",
            raw
        )
        expected_m = re.search(
            r"[Ee]xpected[:\s]+['\"{]?(?:\{[^}]+\})?(\w[\w:-]*)['\"}]",
            raw
        )

        if (found_m and expected_m
                and found_m.group(1) != expected_m.group(1)):
            found_tag    = found_m.group(1)
            expected_tag = expected_m.group(1)
            message = (
                f"La balise '{found_tag}' apparaît avant '{expected_tag}' "
                f"alors que le profil AIFE BASE attend l'ordre inverse. "
                f"Chemin : {path}"
            )
            recommendation = (
                f"Déplacer la balise '{found_tag}' après '{expected_tag}' "
                f"dans la section indiquée."
            )
        else:
            # Fallback : message générique sans terme technique xsd:sequence
            message = (
                f"La structure du document ne respecte pas l'ordre attendu "
                f"par le profil AIFE BASE. "
                f"Chemin : {path}"
            )
            recommendation = (
                "Vérifier l'ordre des balises XML dans la section indiquée "
                "selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
            )
        return message, recommendation

    # --- Cas 2 : balise obligatoire absente (minOccurs) ---
    if "is not valid" in raw and "minOccurs" in raw:
        # Tenter d'extraire le nom de balise UBL depuis le message brut xmlschema.
        # Règle stricte : n'accepter que les noms avec un préfixe de namespace UBL
        # explicite (cbc:, cac:, ext:, ubl:...) suivi d'un nom en PascalCase.
        # Cela exclut "Invoice", "minOccurs", des chiffres ou toute valeur ambiguë.
        # Le path indique l'emplacement de l'erreur, pas la balise manquante —
        # on ne l'utilise donc pas pour nommer la balise.
        tag_m = re.search(
            r"['\"]([a-z]{2,5}:[A-Z]\w*)['\"]",
            clean_raw
        )
        if tag_m:
            tag_name = tag_m.group(1)
            message = (
                f"La balise obligatoire '{tag_name}' est absente "
                f"ou mal positionnée dans le document. "
                f"Chemin : {path}"
            )
        else:
            message = (
                f"Une balise obligatoire est absente ou mal positionnée "
                f"dans le document. Chemin : {path}"
            )
        recommendation = (
            "Ajouter la balise obligatoire manquante à l'emplacement attendu "
            "dans la structure Invoice selon le schéma "
            "F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
        )
        return message, recommendation

    # --- Cas 3 : balise non reconnue ou non autorisée ---
    if "is not an element of the element list" in raw:
        if _path_last:
            message = (
                f"La balise '{_path_last}' n'est pas autorisée à cet "
                f"emplacement dans le profil AIFE BASE. "
                f"Chemin : {path}"
            )
        else:
            message = (
                "La balise XML indiquée n'est pas autorisée à cet emplacement "
                "dans le profil AIFE BASE."
            )
        recommendation = (
            "Vérifier la structure XML dans la section indiquée "
            "et supprimer ou déplacer la balise non autorisée."
        )
        return message, recommendation

    # --- Fallback : message brut nettoyé ---
    recommendation = (
        "Corriger la structure XML selon le schéma "
        "F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
    )
    return clean_raw, recommendation


def _deduplicate_errors(raw_errors: list) -> List[XsdError]:
    """
    Déduplique les erreurs XSD par (path + message_court).
    Incrémente occurrences pour les doublons.
    La logique de déduplication est inchangée.
    """
    seen: dict = {}

    for err in raw_errors:
        path                   = str(err.path) if err.path else ""
        message, recommendation = _format_error_message(err)
        key                    = f"IRR_SYNTAX|{path}|{message[:80]}"
        line                   = err.sourceline if hasattr(err, "sourceline") else None

        if key in seen:
            seen[key].occurrences += 1
        else:
            seen[key] = XsdError(
                code           = "IRR_SYNTAX",
                message        = message,
                path           = path,
                line           = line,
                column         = None,
                occurrences    = 1,
                recommendation = recommendation,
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
    - Ajoute line, column, occurrences, recommendation dans chaque erreur.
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
                "Le type de document 'CreditNote' (avoir) est détecté "
                "mais n'est pas pris en charge dans cette version du validateur. "
                "Seuls les documents de type 'Invoice' (factures) sont supportés."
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
                "Le type de document transmis n'est pas reconnu. "
                "Seuls les documents UBL 2.1 de type Invoice "
                "sont pris en charge."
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