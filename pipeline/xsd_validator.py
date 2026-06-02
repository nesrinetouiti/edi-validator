# pipeline/xsd_validator.py
# Validation syntaxique XSD — niveau 1
# Choisit le bon XSD selon le type de document
# Déduplique les erreurs XSD répétées

import os
import re
import xmlschema

# Import protégé — utilise le niveau public xmlschema (plus stable)
# Fallback duck-typing si la structure interne change dans une future version
try:
    from xmlschema import XMLSchemaChildrenValidationError as _ChildrenError
except ImportError:
    _ChildrenError = None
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


# Mapping namespace UBL → préfixe court pour reconstituer cac:/cbc:
_NS_PREFIXES = {
    "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2":
        "cbc",
    "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2":
        "cac",
    "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2":
        "ext",
}

# Mapping segment de path XPath → libellé métier
_BUSINESS_BLOCK_MAP = [
    # Ordre important : plus spécifique en premier
    (r"AccountingSupplierParty", "Bloc vendeur"),
    (r"AccountingCustomerParty", "Bloc acheteur"),
    (r"LegalMonetaryTotal",      "Totaux de la facture"),
    (r"TaxTotal",                "TVA"),
    (r"InvoiceLine",             "Ligne de facture"),
    (r"Delivery",                "Livraison"),
    (r"PaymentMeans",            "Moyens de paiement"),
    (r"PaymentTerms",            "Conditions de paiement"),
    (r"AllowanceCharge",         "Remises / charges"),
]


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


def _local_to_prefixed(tag_str: Optional[str]) -> Optional[str]:
    """
    Convertit un tag lxml brut '{namespace}LocalName' en 'cac:LocalName'.
    Utilise _NS_PREFIXES pour les namespaces UBL connus.
    Retourne None si tag_str est None ou vide.
    Retourne LocalName seul si le namespace n’est pas dans _NS_PREFIXES.
    """
    if not tag_str:
        return None
    m = re.match(r'^\{([^}]+)\}(.+)$', tag_str)
    if m:
        ns, local = m.group(1), m.group(2)
        prefix = _NS_PREFIXES.get(ns)
        if prefix:
            return f"{prefix}:{local}"
        return local   # namespace inconnu — LocalName seul, mieux que rien
    return tag_str     # pas de namespace (déjà préfixé ou nom simple)


def _get_business_block(path: str) -> Optional[str]:
    """
    Retourne le libellé métier correspondant au chemin XPath.
    Retourne None si aucun pattern n’est reconnu.
    """
    if not path:
        return None
    for pattern, label in _BUSINESS_BLOCK_MAP:
        if re.search(pattern, path):
            return label
    return None


def _get_block_recommendation(block: Optional[str]) -> Optional[str]:
    """
    Retourne une recommandation contextuelle selon le bloc métier.
    Utilisée uniquement dans les cas fallback (sans expected_tag ni found_tag)
    pour donner un conseil plus ciblé que la recommandation générique.
    Retourne None si le bloc n'est pas reconnu.
    """
    return {
        "Bloc vendeur":         "Vérifier l’ordre des informations du vendeur.",
        "Bloc acheteur":        "Vérifier l’ordre des informations de l’acheteur.",
        "Totaux de la facture": "Vérifier l’ordre des montants dans LegalMonetaryTotal.",
        "TVA":                  "Vérifier l’ordre des informations fiscales.",
        "Ligne de facture":     "Vérifier la structure de la ligne de facture.",
    }.get(block)


def _is_children_error(err) -> bool:
    """
    Détecte si une erreur xmlschema est une XMLSchemaChildrenValidationError.

    Double détection :
    1. isinstance si l'import a réussi (préféré — vérification exacte du type).
    2. Duck typing sur les attributs structurés si l'import a échoué.
       Un objet avec invalid_tag (str|None) et expected_tags (list) est
       considéré comme une erreur de type children.

    Cette approche résiste aux changements de structure interne de xmlschema.
    """
    if _ChildrenError is not None:
        return isinstance(err, _ChildrenError)
    # Fallback duck typing
    return (
        hasattr(err, "invalid_tag")
        and hasattr(err, "expected_tags")
        and isinstance(getattr(err, "expected_tags", None), list)
    )


def _format_sequence_error(err) -> Tuple[str, str]:
    """
    Formate une erreur XMLSchemaChildrenValidationError (violation xsd:sequence).

    Accède directement aux attributs Python typés de xmlschema :
      err.invalid_tag   → tag brut de la balise TROUVÉE (ou None si contenu incomplet)
      err.expected_tags → liste des balises ATTENDUES (déjà préfixées)

    Cas 5 — path == '/Invoice' : erreur sur les sections principales de la facture.
    Cas 1 — found + expected disponibles.
    Cas 2 — found seulement.
    Cas 3 — expected seulement.
    Cas 4 — fallback : ni found ni expected.

    Ne lit jamais str(err) pour les informations found/expected.
    Construit le message uniquement depuis les attributs structurés.
    """
    path = str(err.path) if err.path else ""

    # Extraction sécurisée des informations disponibles
    found_tag     = _local_to_prefixed(getattr(err, "invalid_tag", None))
    expected_list = getattr(err, "expected_tags", [])
    # Utiliser expected uniquement si une seule balise attendue (fiable)
    expected_tag  = expected_list[0] if len(expected_list) == 1 else None

    # --- Cas 5 / Cas 1-3 selon disponibilité des informations ---
    # path == '/Invoice' : deux sous-cas :
    #   - found ou expected disponibles → Cas 1/2/3 avec bloc 'Informations générales'
    #   - aucun found ni expected → Cas 5 générique (sections principales)
    if path == "/Invoice":
        if not found_tag and not expected_tag:
            # Cas 5 pur : pas d'info spécifique sur la balise
            return (
                "La structure générale de la facture ne respecte pas l’ordre attendu "
                "par le profil AIFE BASE. "
                "Une ou plusieurs sections principales de la facture sont absentes, "
                "mal placées ou dans un ordre incorrect.",
                "Vérifier l’ordre des sections principales de la facture : "
                "informations générales, parties, totaux, taxes et lignes de facture."
            )
        # Cas 1/2/3 à la racine : block = 'Informations générales'
        block = "Informations générales"
    else:
        block = _get_business_block(path)

    # Construire les parties contextuelles du message (optionnelles)
    block_part = f" Bloc concerné : {block}." if block else ""
    path_part  = f" Chemin : {path}."         if path  else ""

    # --- Cas 1 : balise trouvée ET balise attendue disponibles ---
    if found_tag and expected_tag:
        message = (
            f"La structure du document ne respecte pas l’ordre attendu "
            f"par le profil AIFE BASE. "
            f"Balise attendue : {expected_tag}. "
            f"Balise trouvée : {found_tag}."
            f"{block_part}"
            f"{path_part}"
        )
        recommendation = (
            f"Déplacer {found_tag} après {expected_tag}."
        )
        return message, recommendation

    # --- Cas 2 : balise trouvée seulement ---
    if found_tag and not expected_tag:
        message = (
            f"La balise {found_tag} n’est pas attendue à cet emplacement."
            f"{block_part}"
            f"{path_part}"
        )
        recommendation = (
            "Déplacer ou supprimer la balise indiquée selon la structure "
            "attendue par le profil AIFE BASE."
        )
        return message, recommendation

    # --- Cas 3 : balise attendue seulement (contenu incomplet) ---
    if not found_tag and expected_tag:
        message = (
            f"Une balise obligatoire est absente ou mal positionnée. "
            f"Balise attendue : {expected_tag}."
            f"{block_part}"
            f"{path_part}"
        )
        recommendation = (
            f"Ajouter ou repositionner {expected_tag} "
            f"à l’emplacement attendu dans la structure XML."
        )
        return message, recommendation

    # --- Cas 4 : fallback — ni found ni expected ---
    message = (
        f"La structure du document ne respecte pas l’ordre attendu "
        f"par le profil AIFE BASE."
        f"{block_part}"
        f"{path_part}"
    )
    # Recommandation contextuelle si bloc métier connu, générique sinon
    _block_rec = _get_block_recommendation(block)
    recommendation = (
        _block_rec if _block_rec else
        "Vérifier l’ordre des balises XML dans la section indiquée "
        "selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
    )
    return message, recommendation


def _format_other_error(err) -> Tuple[str, str]:
    """
    Formate les erreurs XSD non-séquence (minOccurs, element list, fallback).
    Conserve le comportement V2 validé pour ces cas.
    """
    raw  = str(err.message) if err.message else str(err)
    path = str(err.path) if err.path else ""

    # Masquer les chemins locaux Windows/temp — conserver ligne/colonne
    clean_raw = re.sub(r'\s*\(file:/[^\)]+\)', '', raw)
    clean_raw = re.sub(r'\s*\([A-Z]:\\[^\)]+\)', '', clean_raw).strip()

    # Extraire le dernier élément du chemin XPath pour nommer la balise fautive
    _path_last = path.rstrip("/").rsplit("/", 1)[-1] if "/" in path else path

    # --- Cas : balise obligatoire absente (minOccurs) ---
    if "is not valid" in raw and "minOccurs" in raw:
        tag_m      = re.search(r"['\"]([a-z]{2,5}:[A-Z]\w*)['\"]" , clean_raw)
        block      = _get_business_block(path)
        block_part = f" Bloc concerné : {block}." if block else ""
        path_part  = f" Chemin : {path}."         if path  else ""
        if tag_m:
            # Tag UBL fiable extrait → format Cas 3 (expected only)
            tag_name = tag_m.group(1)
            message = (
                f"Une balise obligatoire est absente ou mal positionnée. "
                f"Balise attendue : {tag_name}."
                f"{block_part}"
                f"{path_part}"
            )
            recommendation = (
                f"Ajouter ou repositionner {tag_name} "
                f"à l’emplacement attendu dans la structure XML."
            )
        else:
            # Pas de tag extractible → message générique
            message = (
                f"Une balise obligatoire est absente ou mal positionnée "
                f"dans le document. Chemin : {path}"
            )
            recommendation = (
                "Ajouter la balise obligatoire manquante à l’emplacement attendu "
                "dans la structure Invoice selon le schéma "
                "F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
            )
        return message, recommendation

    # --- Cas : balise non reconnue ou non autorisée à cet emplacement ---
    if "is not an element of the element list" in raw:
        # Extraire le nom de la balise fautive depuis le message brut (plus fiable
        # que _path_last qui pointe vers le PARENT dans le chemin XPath).
        block      = _get_business_block(path)
        block_part = f" Bloc concerné : {block}." if block else ""
        path_part  = f" Chemin : {path}."         if path  else ""
        tag_m = re.search(
            r"['\"]?([a-z]{2,5}:[A-Z]\w*)['\"]?\s+is not an element",
            clean_raw
        )
        if tag_m:
            found_tag = tag_m.group(1)
            message = (
                f"La balise {found_tag} n’est pas attendue à cet emplacement."
                f"{block_part}"
                f"{path_part}"
            )
        else:
            # Tag non extractible — message générique avec bloc si disponible
            message = (
                "La balise XML indiquée n’est pas attendue à cet emplacement."
                f"{block_part}"
                f"{path_part}"
            )
        recommendation = (
            "Déplacer ou supprimer la balise indiquée selon la structure "
            "attendue par le profil AIFE BASE."
        )
        return message, recommendation

    # --- Fallback propre : ne jamais afficher raw xmlschema ---
    fallback_msg = (
        f"La structure du document ne respecte pas l’ordre attendu "
        f"par le profil AIFE BASE. Chemin : {path}."
    )
    # Recommandation contextuelle si bloc métier reconnu, générique sinon
    _other_block     = _get_business_block(path)
    _other_block_rec = _get_block_recommendation(_other_block)
    fallback_rec = (
        _other_block_rec if _other_block_rec else
        "V\u00e9rifier l\u2019ordre des balises XML dans la section indiqu\u00e9e "
        "selon le sch\u00e9ma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
    )
    return fallback_msg, fallback_rec


def _format_error_message(err) -> Tuple[str, str]:
    """
    Point d'entrée unique pour la génération de messages d'erreur XSD.

    Route vers :
    - _format_sequence_error() si l'erreur est un XMLSchemaChildrenValidationError
      (violation d'ordre ou contenu incomplet dans une xsd:sequence).
      Accède aux attributs Python structurés : invalid_tag, expected_tags.
    - _format_other_error() pour tous les autres types d'erreur.

    Retourne (message, recommendation).
    N'expose jamais xsd:sequence dans les messages utilisateurs.
    Masque les chemins Windows/temp locaux.
    Conserve ligne/colonne quand disponibles (via sourceline).
    """
    if _is_children_error(err):
        return _format_sequence_error(err)
    return _format_other_error(err)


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
                "mais n’est pas pris en charge dans cette version du validateur. "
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
                "Le type de document transmis n’est pas reconnu. "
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