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
try:
    from xmlschema.validators import (
        XsdAttribute as _XsdAttribute,
        XsdAttributeGroup as _XsdAttributeGroup,
        XsdSimpleType as _XsdSimpleType,
    )
except ImportError:  # pragma: no cover - raffinement X1 indisponible
    class _XsdAttribute:  # type: ignore[no-redef]
        pass

    class _XsdAttributeGroup:  # type: ignore[no-redef]
        pass

    class _XsdSimpleType:  # type: ignore[no-redef]
        pass
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from lxml import etree
from xml.etree.ElementTree import ParseError as _StdlibParseError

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
    # ── V3.1 : classification interne (invisible JSON/UI) ──
    categorie_xsd:            Optional[str] = None
    expected_tag:             Optional[str] = None
    found_tag:                Optional[str] = None
    zone_metier:              Optional[str] = None
    confiance_recommandation: Optional[str] = None
    priorite_xsd:             Optional[int] = None
    # ── X1 : explication interne prudente (attribut nommé, type attendu) ──
    explication_xsd:          Optional[str] = None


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
    # Compatibilité xmlschema 2.x (expected_tags) et 3.x (expected → .name)
    expected_list = getattr(err, "expected_tags", None)
    if expected_list is None:
        # xmlschema ≥ 3.0 : expected_tags absent, info dans err.expected (XsdElement[])
        _raw_expected = getattr(err, "expected", None) or []
        expected_list = [
            _local_to_prefixed(getattr(e, "name", None))
            for e in _raw_expected
            if getattr(e, "name", None) is not None
        ]
        expected_list = [t for t in expected_list if t]
        # Fallback sur err.particle si expected est vide
        if not expected_list:
            _p      = getattr(err, "particle", None)
            _p_name = _local_to_prefixed(getattr(_p, "name", None)) if _p else None
            if _p_name:
                expected_list = [_p_name]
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
            f"par le profil AIFE BASE.\n"
            f"\nBalise attendue : {expected_tag}.  \n"
            f"Balise trouvée : {found_tag}."
            f"\n\n{block_part}"
            f"  \n{path_part}"
        )
        recommendation = (
            f"Ajouter ou repositionner {expected_tag} "
            f"à l'emplacement attendu avant {found_tag}."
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
        "Vérifier la structure de la section concernée "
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
        "Vérifier la structure de la section concernée "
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


# Regex compilée une seule fois — accepte "Tag" ou "Tag[n]"
_SEG_RE = re.compile(r'^([^\[\]]+)(?:\[(\d+)\])?$')


def _parse_path_segment(seg: str):
    """
    Parse un segment XPath en (localname, xpath_index) ou None.

    xpath_index est 1-based (XPath). None = segment sans indice.
    Rejette [0], les indices négatifs et les formats inconnus.
    Un préfixe éventuel (cac:, cbc:) est traité comme partie du localname
    brut — la correspondance échouera proprement sans jamais deviner.
    """
    m = _SEG_RE.match(seg)
    if not m:
        return None
    localname = m.group(1)
    if not localname:
        return None
    idx_str = m.group(2)
    if idx_str is None:
        return (localname, None)
    idx = int(idx_str)
    if idx < 1:          # [0] invalide en XPath 1-based
        return None
    return (localname, idx)


def _navigate_segment(current, localname: str, xpath_index):
    """
    Sélectionne l'enfant (localname, xpath_index) dans l'arbre lxml.

    Sécurité namespace : si plusieurs enfants partagent le même localname
    mais avec des namespaces distincts → ambigu → None.
    Segment simple (None) : exactement 1 candidat requis.
    Segment indexé (int, 1-based) : occurrence [xpath_index - 1].
    """
    candidates = [
        c for c in current
        if isinstance(c.tag, str)
        and etree.QName(c.tag).localname == localname
    ]
    if not candidates:
        return None
    ns_set = {etree.QName(c.tag).namespace for c in candidates}
    if len(ns_set) > 1:
        return None                          # Ambiguité namespace
    if xpath_index is None:
        if len(candidates) != 1:
            return None                      # Segment non indexé ambigu
        return candidates[0]
    else:
        if xpath_index - 1 >= len(candidates):
            return None                      # Occurrence hors limites
        return candidates[xpath_index - 1]


def _get_line_from_lxml(lxml_root, err) -> Optional[int]:
    """
    Résout la ligne XML de la balise fautive pour une
    XMLSchemaChildrenValidationError, via un arbre lxml.

    Ordre de priorité :
      1. err.sourceline natif (prioritaire et indépendant de lxml).
      2. Fallback lxml via err.path + err.index + err.invalid_tag.
    Ne lève jamais d'exception. Retourne None en cas d'ambiguïté.
    """
    # 1. Priorité sourceline native — indépendant de la disponibilité lxml
    native_sl = getattr(err, "sourceline", None)
    if (isinstance(native_sl, int)
            and not isinstance(native_sl, bool)
            and native_sl > 0):
        return native_sl
    # 2. Vérifications lxml
    if lxml_root is None or not _is_children_error(err):
        return None
    # 3. Attributs requis
    invalid_tag = getattr(err, "invalid_tag", None)
    index_raw   = getattr(err, "index", None)
    if invalid_tag is None or index_raw is None:
        return None
    # 4. Validation err.index (0-based Python)
    if not isinstance(index_raw, int) or isinstance(index_raw, bool):
        return None
    index = index_raw
    if index < 0:
        return None
    # 5. Parse et validation du chemin
    path  = str(err.path) if err.path else ""
    segs  = [s for s in path.split("/") if s]
    if not segs:
        return None
    parsed = []
    for seg in segs:
        p = _parse_path_segment(seg)
        if p is None:
            return None                      # Segment malformé
        parsed.append(p)
    # 6. Navigation défensive
    try:
        current = lxml_root
        if not isinstance(current.tag, str):
            return None
        root_local, root_idx = parsed[0]
        if etree.QName(current.tag).localname != root_local:
            return None
        if root_idx is not None:
            return None                      # Racine indexée non supportée
        for localname, xpath_idx in parsed[1:]:
            current = _navigate_segment(current, localname, xpath_idx)
            if current is None:
                return None
        # 7. Enfants éléments filtrés (exclut commentaires/PI)
        children_elem = [c for c in current if isinstance(c.tag, str)]
        if index >= len(children_elem):
            return None
        candidate = children_elem[index]
        # 8. Vérification tag stricte
        if candidate.tag != invalid_tag:
            return None
        # 8b. invalid_child : contrôle de cohérence optionnel (stdlib, pas lxml)
        ic = getattr(err, "invalid_child", None)
        if ic is not None:
            ic_tag = getattr(ic, "tag", None)
            if ic_tag is not None and ic_tag != candidate.tag:
                return None
        # 9. Sourceline valide
        sl = getattr(candidate, "sourceline", None)
        return sl if (isinstance(sl, int)
                      and not isinstance(sl, bool)
                      and sl > 0) else None
    except Exception:
        return None


# ── Catégories internes V3.1 (invisibles côté JSON/UI) ──
_XSD_WRONG_ORDER          = "XSD_WRONG_ORDER"
_XSD_MISSING_REQUIRED_TAG = "XSD_MISSING_REQUIRED_TAG"
_XSD_UNEXPECTED_TAG       = "XSD_UNEXPECTED_TAG"
_XSD_INVALID_STRUCTURE    = "XSD_INVALID_STRUCTURE"
_XSD_ROOT_STRUCTURE       = "XSD_ROOT_STRUCTURE"
_XSD_ATTRIBUTE_ERROR      = "XSD_ATTRIBUTE_ERROR"
_XSD_UNKNOWN              = "XSD_UNKNOWN"


def _classify_xsd_error(err, path, found_tag=None, expected_tag=None) -> str:
    """
    Classification interne prudente d'une erreur XSD.
    N'utilise QUE des informations déjà disponibles :
      - le type d'erreur (children vs autre) via _is_children_error
      - found_tag / expected_tag déjà extraits par l'appelant (ou None)
      - le path
    Aucun parsing de message, aucune regex, aucune lecture de
    err.reason / err.validator / err.namespaces.
    Retourne toujours une catégorie ; jamais d'exception.
    """
    is_children = _is_children_error(err)

    # Racine en priorité : structure générale de la facture
    if is_children and path == "/Invoice":
        return _XSD_ROOT_STRUCTURE
    # Erreur children avec found + expected → violation d'ordre
    if is_children and found_tag and expected_tag:
        return _XSD_WRONG_ORDER
    # found seul → balise inattendue à cet emplacement
    if is_children and found_tag and not expected_tag:
        return _XSD_UNEXPECTED_TAG
    # expected seul → balise obligatoire manquante
    if is_children and expected_tag and not found_tag:
        return _XSD_MISSING_REQUIRED_TAG
    # Children sans aucune info exploitable → structure invalide
    if is_children:
        return _XSD_INVALID_STRUCTURE

    return _XSD_UNKNOWN


def _refine_xsd_category(err, category: str) -> str:
    """X1-D.3 — précise une catégorie `XSD_UNKNOWN` lorsque le validateur
    xmlschema réellement utilisé (3.4.3, prouvé par tests) le permet :
      - validateur d'attribut ou de groupe d'attributs → `XSD_ATTRIBUTE_ERROR` ;
      - validateur de type simple (valeur mal formée) → `XSD_INVALID_STRUCTURE`.
    Toute autre situation reste inchangée. Ne lève jamais d'exception."""
    if category != _XSD_UNKNOWN or _is_children_error(err):
        return category
    try:
        validator = getattr(err, "validator", None)
        if isinstance(validator, (_XsdAttribute, _XsdAttributeGroup)):
            return _XSD_ATTRIBUTE_ERROR
        if isinstance(validator, _XsdSimpleType):
            return _XSD_INVALID_STRUCTURE
    except Exception:
        pass
    return category


_MISSING_ATTRIBUTE = re.compile(r"^missing required attribute '([A-Za-z_][\w.-]*)'$")
_FORBIDDEN_ATTRIBUTE = re.compile(r"^'([A-Za-z_][\w.-]*)' attribute not allowed for element$")
_XSD_NAMESPACE = "http://www.w3.org/2001/XMLSchema"


def _explain_xsd_error(err, category: str) -> Optional[str]:
    """X1 — explication courte d'une erreur d'attribut ou de valeur, uniquement si
    le motif xmlschema 3.4.3 est reconnu sans ambiguïté ; sinon None. N'inclut
    jamais la valeur du document."""
    try:
        reason = str(getattr(err, "reason", "") or "")
        if category == _XSD_ATTRIBUTE_ERROR:
            m = _MISSING_ATTRIBUTE.match(reason)
            if m:
                return f"Attribut obligatoire absent : {m.group(1)}."
            m = _FORBIDDEN_ATTRIBUTE.match(reason)
            if m:
                return f"Attribut non autorisé à cet emplacement : {m.group(1)}."
            return None
        if category == _XSD_INVALID_STRUCTURE and not _is_children_error(err):
            validator = getattr(err, "validator", None)
            name = getattr(validator, "name", None)
            builtin = isinstance(name, str) and name.startswith("{" + _XSD_NAMESPACE + "}")
            if isinstance(validator, _XsdSimpleType) and builtin:
                return (f"Valeur non conforme au type xs:{name.split('}', 1)[1]} "
                        f"attendu par le schéma.")
    except Exception:
        return None
    return None


def _extract_xsd_tags(err) -> Tuple[Optional[str], Optional[str]]:
    """
    Extraction interne prudente de found_tag et expected_tag.

    Erreurs children :
      - found_tag    depuis err.invalid_tag (via _local_to_prefixed)
      - expected_tag depuis err.expected_tags / err.expected / err.particle
                     tous normalises via _local_to_prefixed
                     uniquement si une seule balise attendue fiable
    Autres erreurs (fallback texte contextuel) :
      - found_tag    si "is not an element of the element list" dans le texte
      - expected_tag si "minOccurs" + "is not valid" dans le texte
      - sinon : None
    Ne lit pas err.validator ni err.namespaces.
    Ne leve jamais d'exception. Ne modifie aucun message visible.
    Retourne (found_tag, expected_tag).
    """
    found_tag    = None
    expected_tag = None

    try:
        if _is_children_error(err):
            # ── found_tag : err.invalid_tag ──
            raw_found = getattr(err, "invalid_tag", None)
            if raw_found:
                found_tag = _local_to_prefixed(raw_found)

            # ── expected_tag : err.expected_tags / err.expected / err.particle ──
            # Tous normalises via _local_to_prefixed
            expected_list = getattr(err, "expected_tags", None)
            if expected_list is not None:
                expected_list = [_local_to_prefixed(t) for t in expected_list if t]
                expected_list = [t for t in expected_list if t]
            else:
                _raw = getattr(err, "expected", None) or []
                expected_list = [
                    _local_to_prefixed(getattr(e, "name", None))
                    for e in _raw
                    if getattr(e, "name", None) is not None
                ]
                expected_list = [t for t in expected_list if t]
                if not expected_list:
                    _p      = getattr(err, "particle", None)
                    _p_name = (
                        _local_to_prefixed(getattr(_p, "name", None)) if _p else None
                    )
                    if _p_name:
                        expected_list = [_p_name]
            # Retenu uniquement si une seule balise attendue fiable
            if expected_list and len(expected_list) == 1:
                expected_tag = expected_list[0]

        else:
            # ── Fallback texte contextuel — collecte inter-sources ──
            _all_found    = []
            _all_expected = []
            for src_attr in ("message", "reason"):
                src = getattr(err, src_attr, None)
                if not src:
                    continue
                src_str = str(src)
                # Cas found_tag : balise non attendue a cet emplacement
                if "is not an element of the element list" in src_str:
                    cands = re.findall(
                        r"['\"]?([a-z]{2,5}:[A-Z]\w*)['\"]?\s+is not an element",
                        src_str,
                    )
                    if not cands:
                        cands = [
                            _local_to_prefixed(f"{{{ns_m.group(1)}}}{ns_m.group(2)}")
                            if ns_m.group(1) in _NS_PREFIXES else None
                            for ns_m in re.finditer(
                                r"['\"]?\{([^}]+)\}([A-Z]\w*)['\"]?\s+is not an element",
                                src_str,
                            )
                        ]
                    _all_found.extend(c for c in cands if c)
                # Cas expected_tag : balise obligatoire absente (minOccurs)
                elif "minOccurs" in src_str and "is not valid" in src_str:
                    cands = re.findall(
                        r"['\"]([a-z]{2,5}:[A-Z]\w*)['\"]", src_str
                    )
                    if not cands:
                        cands = [
                            _local_to_prefixed(f"{{{ns_m.group(1)}}}{ns_m.group(2)}")
                            if ns_m.group(1) in _NS_PREFIXES else None
                            for ns_m in re.finditer(
                                r'\{([^}]+)\}([A-Z]\w*)', src_str
                            )
                        ]
                    _all_expected.extend(c for c in cands if c)
            # Unicite inter-sources : ambigu = None
            _u_found    = list(dict.fromkeys(_all_found))
            _u_expected = list(dict.fromkeys(_all_expected))
            if len(_u_found) == 1:
                found_tag = _u_found[0]
            if len(_u_expected) == 1:
                expected_tag = _u_expected[0]
    except Exception:
        pass

    return found_tag, expected_tag


# ── Mapping interne V3.3-B (non expose dans JSON/UI) ──
_XSD_ZONE_DETAIL_MAP = [
    # Sous-zones specifiques (plus precis d'abord)
    (r"PartyLegalEntity",        "Identité légale"),
    (r"PartyTaxScheme",          "Informations fiscales"),
    (r"PostalAddress",           "Adresse postale"),
    # Blocs principaux
    (r"AccountingSupplierParty", "Bloc vendeur"),
    (r"AccountingCustomerParty", "Bloc acheteur"),
    (r"TaxTotal",                "TVA"),
    (r"LegalMonetaryTotal",      "Totaux de la facture"),
    (r"InvoiceLine",             "Ligne de facture"),
    (r"AllowanceCharge",         "Remises / charges"),
    (r"Delivery",                "Livraison"),
    (r"PaymentMeans",            "Moyens de paiement"),
    (r"PaymentTerms",            "Conditions de paiement"),
]


def _get_xsd_zone_metier(path, found_tag=None, expected_tag=None) -> Optional[str]:
    """
    Retourne la zone metier interne V3.3-B.
    Usage interne uniquement — non expose dans le JSON ou l'UI.

    Priorite :
      1. path == "/Invoice" → "Informations generales"
      2. _XSD_ZONE_DETAIL_MAP (sous-zones les plus specifiques d'abord)
      3. _get_business_block(path)
      4. Fallback sur found_tag puis expected_tag
    Ne leve jamais d'exception.
    """
    try:
        if not path:
            return None
        # Cas racine : structure generale de la facture
        if path == "/Invoice":
            return "Informations générales"
        # Sous-zones detaillees (plus specifiques d'abord)
        for pattern, zone in _XSD_ZONE_DETAIL_MAP:
            if re.search(pattern, path):
                return zone
        # Zone principale via _get_business_block
        block = _get_business_block(path)
        if block:
            return block
        # Fallback sur les balises
        for tag in (found_tag, expected_tag):
            if not tag:
                continue
            for pattern, zone in _XSD_ZONE_DETAIL_MAP:
                if re.search(pattern, tag):
                    return zone
            tag_block = _get_business_block(f"/{tag}")
            if tag_block:
                return tag_block
        return None
    except Exception:
        return None


# ── Recommandation fallback V3.4-A (non exposee dans JSON/UI) ──
_XSD_FALLBACK_REC = (
    "Vérifier l’ordre des balises XML dans la section indiquée "
    "selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
)


def _enhance_xsd_recommendation_v34a(recommendation, zone, cat):
    """
    Ameliore prudemment la recommandation XSD fallback generique V2/V2.1.
    Ne modifie rien sauf si recommendation == _XSD_FALLBACK_REC exactement,
    zone est non vide, et cat == _XSD_INVALID_STRUCTURE.
    Retourne toujours une chaine. Ne leve jamais d'exception.
    """
    try:
        if recommendation != _XSD_FALLBACK_REC:
            return recommendation
        if not zone:
            return recommendation
        if cat != _XSD_INVALID_STRUCTURE:
            return recommendation
        return (
            f"Vérifier l’ordre des balises XML dans la zone"
            f" {zone} selon la structure attendue du profil AIFE BASE."
        )
    except Exception:
        return recommendation


def _get_xsd_confidence_and_priority(cat):
    """
    Retourne (confiance_recommandation, priorite_xsd) selon la categorie XSD.
    Champs internes uniquement — non exposes dans le JSON ni l'UI.
    Fallback : ("faible", 5) si categorie inconnue ou None.
    """
    return {
        _XSD_WRONG_ORDER:          ("haute",   1),
        _XSD_MISSING_REQUIRED_TAG: ("haute",   1),
        _XSD_UNEXPECTED_TAG:       ("moyenne", 2),
        _XSD_ROOT_STRUCTURE:       ("moyenne", 2),
        _XSD_INVALID_STRUCTURE:    ("moyenne", 3),
        _XSD_ATTRIBUTE_ERROR:      ("moyenne", 3),
        _XSD_UNKNOWN:              ("faible",  5),
    }.get(cat, ("faible", 5))


# ── Cas generiques autorises V3.5-A1 ──
_V35A1_REC_UNEXPECTED = (
    "Déplacer ou supprimer la balise indiquée selon la structure "
    "attendue par le profil AIFE BASE."
)
_V35A1_REC_MISSING = (
    "Ajouter la balise obligatoire manquante à l’emplacement attendu "
    "dans la structure Invoice selon le schéma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
)
_V35A1_ZONE_PREFIX = "Vérifier l’ordre des balises XML dans la zone "
_V35A1_ZONE_SUFFIX = "selon la structure attendue du profil AIFE BASE."


# ── Recommandations V3.7 : messages par zone métier ──
_V37_ZONE_MESSAGES = {
    "Informations générales": (
        "Vérifier la structure des informations générales de la facture"
        " : les éléments d’identification, de date et de référence"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
    "Bloc vendeur": (
        "Vérifier la structure du bloc vendeur"
        " : les informations d’identification, d’adresse"
        " et de statut fiscal du vendeur doivent respecter"
        " l’ordre attendu par le profil AIFE BASE."
    ),
    "Bloc acheteur": (
        "Vérifier la structure du bloc acheteur"
        " : les informations d’identification, d’adresse"
        " et de statut fiscal de l’acheteur doivent respecter"
        " l’ordre attendu par le profil AIFE BASE."
    ),
    "Informations fiscales": (
        "Vérifier la structure des informations fiscales"
        " : les montants, catégories et taux de TVA"
        " doivent être placés selon l’ordre attendu"
        " par le profil AIFE BASE."
    ),
    "TVA": (
        "Vérifier la structure des informations fiscales"
        " : les montants, catégories et taux de TVA"
        " doivent être placés selon l’ordre attendu"
        " par le profil AIFE BASE."
    ),
    "Totaux de la facture": (
        "Vérifier la structure des totaux de la facture"
        " : les montants de totalisation doivent être"
        " présents et placés selon l’ordre attendu"
        " par le profil AIFE BASE."
    ),
    "Ligne de facture": (
        "Vérifier la structure de la ligne de facture"
        " : les informations de quantité, prix, taxe"
        " et article doivent respecter l’ordre attendu"
        " par le profil AIFE BASE."
    ),
    "Conditions de paiement": (
        "Vérifier la structure des conditions de paiement"
        " : les échéances et conditions financières"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
    "Remises / charges": (
        "Vérifier la structure des remises et charges"
        " : les montants, motifs et indicateurs"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
    "Livraison": (
        "Vérifier la structure des informations de livraison"
        " : les éléments de lieu, date et destinataire"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
    "Identité légale": (
        "Vérifier la structure de l’identité légale"
        " : les informations de raison sociale et d’immatriculation"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
    "Adresse postale": (
        "Vérifier la structure de l’adresse postale"
        " : les éléments d’adresse, code postal et pays"
        " doivent respecter l’ordre attendu par le profil AIFE BASE."
    ),
}


def _enhance_xsd_recommendation_v35a(recommendation, zone, cat):
    """
    Ameliore certaines recommandations XSD generiques visibles (V3.5-A1).
    Retourne la recommandation inchangee si elle est deja precise
    (contient cbc:/cac:/ext: ou commence par "Ajouter ou repositionner"),
    ou si les conditions ne sont pas reunies.
    Ne leve jamais d'exception.
    """
    try:
        if not recommendation:
            return recommendation
        # Garde anti-regression : recommandation deja precise
        if any(p in recommendation for p in ("cbc:", "cac:", "ext:")):
            return recommendation
        if recommendation.startswith("Ajouter ou repositionner"):
            return recommendation
        # Verification du perimetre autorise
        is_generic = (
            recommendation == _V35A1_REC_UNEXPECTED
            or recommendation == _V35A1_REC_MISSING
            or recommendation == _XSD_FALLBACK_REC
            or (
                recommendation.startswith(_V35A1_ZONE_PREFIX)
                and recommendation.endswith(_V35A1_ZONE_SUFFIX)
            )
        )
        if not is_generic:
            return recommendation
        if not zone:
            return recommendation
        # Formulations V3.5-A1
        if cat == _XSD_UNEXPECTED_TAG:
            return (
                f"Vérifier la structure de la zone {zone}"
                f" : la balise indiquée semble non autorisée ou mal placée"
                f" à cet emplacement selon le profil AIFE BASE."
            )
        if cat == _XSD_MISSING_REQUIRED_TAG:
            return (
                f"Vérifier la structure de la zone {zone}"
                f" : une balise obligatoire semble absente ou mal positionnée"
                f" selon le profil AIFE BASE."
            )
        if cat == _XSD_INVALID_STRUCTURE:
            _v37_msg = _V37_ZONE_MESSAGES.get(zone)
            if _v37_msg:
                return _v37_msg
            return (
                f"Vérifier la structure de la zone {zone}"
                f" selon l’ordre attendu par le profil AIFE BASE."
            )
        return recommendation
    except Exception:
        return recommendation


def _deduplicate_errors(
    raw_errors: list,
    lxml_root=None,
) -> List[XsdError]:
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
        line = (
            _get_line_from_lxml(lxml_root, err)
            if _is_children_error(err)
            else getattr(err, "sourceline", None)
        )

        if key in seen:
            seen[key].occurrences += 1
        else:
            # ── V3.2 : extraction interne found_tag / expected_tag ──
            found_tag, expected_tag = _extract_xsd_tags(err)
            _cat = _classify_xsd_error(err, path, found_tag, expected_tag)
            _zone = _get_xsd_zone_metier(path, found_tag, expected_tag)
            recommendation = _enhance_xsd_recommendation_v34a(
                recommendation, _zone, _cat
            )
            recommendation = _enhance_xsd_recommendation_v35a(
                recommendation, _zone, _cat
            )
            # X1 : raffinement de la catégorie V3.1 (attribut, valeur), une
            # seule classification ; les recommandations historiques ci-dessus
            # restent calculées sur la catégorie V3.1 de base (rétrocompatibilité).
            _cat = _refine_xsd_category(err, _cat)
            _explication = _explain_xsd_error(err, _cat)
            _confiance, _priorite = _get_xsd_confidence_and_priority(_cat)
            seen[key] = XsdError(
                code           = "IRR_SYNTAX",
                message        = message,
                path           = path,
                line           = line,
                column         = None,
                occurrences    = 1,
                recommendation = recommendation,
                expected_tag   = expected_tag,
                found_tag      = found_tag,
                categorie_xsd  = _cat,
                zone_metier    = _zone,
                confiance_recommandation = _confiance,
                priorite_xsd             = _priorite,
                explication_xsd          = _explication,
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

    try:
        raw_errors = list(schema.iter_errors(filepath))
    except _StdlibParseError:
        # Filet défensif — cas résiduel non couvert par le rejet DOCTYPE de
        # l’Input Handler (ex. appel direct à validate_xsd() hors pipeline).
        # Ne capture que ce type précis d’exception ; toute autre exception
        # continue de remonter normalement.
        result.errors.append(XsdError(
            code    = "IRR_SYNTAX",
            message = (
                "La structure du document n’a pas pu être validée : "
                "le document contient une construction non prise en charge "
                "par le moteur de validation."
            ),
            path    = "",
        ))
        return result

    if not raw_errors:
        result.is_valid = True
        return result

    # Parse lxml auxiliaire — une seule fois, uniquement si des erreurs existent
    _parser_aux = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        _lxml_root = etree.parse(filepath, _parser_aux).getroot()
    except Exception:
        _lxml_root = None

    result.errors = _deduplicate_errors(raw_errors, _lxml_root)
    return result