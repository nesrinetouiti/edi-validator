"""X1 — analyse XSD avancée, additive et désactivée par défaut.

Ce module ne valide rien : il exploite les erreurs `XsdError` déjà produites par
`pipeline/xsd_validator.py` (une seule exécution du XSD, une seule
classification) et le schéma réellement exécuté pour le profil actif. Il ajoute,
derrière les indicateurs de `config.settings.Settings`, des champs publics
optionnels aux entrées d'erreur du rapport : catégorie, zone métier, confiance,
chemins et détails consolidés, extrait XML indicatif, tri par priorité et
signalement de cascade. Avec l'indicateur principal désactivé, le rapport reste
octet pour octet celui du contrat V3 Core.

Règles de prudence : une balise attendue ou trouvée ambiguë reste `None` ; aucune
balise, aucune valeur métier ni aucun ordre non prouvé par le schéma exécuté
n'est produit ; aucun texte propre à la facture n'est utilisé pour un avoir.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

from config.settings import DEFAULT_SETTINGS, Settings

# Racine fixe du projet : les chemins de schémas résolus sont relatifs à elle (schema_resolver), jamais au
# répertoire courant du processus (mission sécurité 2026-11-22 : X1/X2 dégradés si le service était lancé ailleurs).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def project_path(path: str) -> Path:
    """Chemin de ressource normative : absolu tel quel, sinon relatif à la racine du projet."""
    candidate = Path(path)
    return candidate if candidate.is_absolute() else _PROJECT_ROOT / candidate


class XsdAdvancedCategory(str, Enum):
    """Vue typée des sept catégories V3.1 ; la valeur publique est la chaîne V3.1."""

    MISSING_REQUIRED_TAG = "XSD_MISSING_REQUIRED_TAG"
    WRONG_ORDER = "XSD_WRONG_ORDER"
    UNEXPECTED_TAG = "XSD_UNEXPECTED_TAG"
    INVALID_STRUCTURE = "XSD_INVALID_STRUCTURE"
    ROOT_STRUCTURE = "XSD_ROOT_STRUCTURE"
    ATTRIBUTE_ERROR = "XSD_ATTRIBUTE_ERROR"
    UNKNOWN = "XSD_UNKNOWN"


PUBLIC_CATEGORIES = tuple(c.value for c in XsdAdvancedCategory)
CONFIDENCE_VALUES = ("haute", "moyenne", "faible", "fallback")

# Table canonique et fermée des zones métier (Guide X1-D.4) : élément XML → zone.
ZONE_TABLE: Mapping[str, str] = {
    "Invoice": "Structure générale",
    "AccountingSupplierParty": "Bloc vendeur",
    "AccountingCustomerParty": "Bloc acheteur",
    "Party": "Partie",
    "PartyLegalEntity": "Identité légale",
    "PartyTaxScheme": "Informations fiscales",
    "PostalAddress": "Adresse postale",
    "TaxTotal": "TVA",
    "LegalMonetaryTotal": "Totaux de la facture",
    "InvoiceLine": "Ligne de facture",
    "AllowanceCharge": "Remise ou charge",
    "Delivery": "Livraison",
    "PaymentMeans": "Moyens de paiement",
    "PaymentTerms": "Conditions de paiement",
}
# Zones dont le libellé est propre à la facture : jamais publiées pour un avoir.
_INVOICE_ONLY_ZONES = frozenset({"Structure générale", "Totaux de la facture", "Ligne de facture"})

# Recommandations par bloc (Guide X1-D.7), indexées par l'élément du bloc principal.
_BLOCK_RECOMMENDATIONS: Mapping[str, str] = {
    "AccountingSupplierParty": (
        "Vérifier la structure des informations du vendeur : adresse, informations fiscales "
        "et identité légale."
    ),
    "AccountingCustomerParty": (
        "Vérifier la structure des informations de l’acheteur selon le profil actif."
    ),
    "LegalMonetaryTotal": (
        "Vérifier l’ordre et la présence de LineExtensionAmount, TaxExclusiveAmount, "
        "TaxInclusiveAmount et PayableAmount dans LegalMonetaryTotal."
    ),
    "TaxTotal": (
        "Vérifier la structure de TaxTotal et TaxSubtotal : base taxable, montant TVA, "
        "catégorie et taux."
    ),
    "InvoiceLine": (
        "Vérifier chaque InvoiceLine : identifiant, quantité, montant de ligne, article et prix."
    ),
    "PaymentMeans": (
        "Vérifier la structure des moyens et conditions de paiement selon le profil actif."
    ),
    "PaymentTerms": (
        "Vérifier la structure des moyens et conditions de paiement selon le profil actif."
    ),
    "AllowanceCharge": (
        "Vérifier indicateur, motif, montant, base et taux éventuel de chaque remise ou charge."
    ),
    "Delivery": "Vérifier lieu, date et destinataire des informations de livraison.",
}
_INVOICE_ONLY_BLOCKS = frozenset({"InvoiceLine"})
_MAIN_BLOCKS = tuple(_BLOCK_RECOMMENDATIONS)

SNIPPET_NOTE = "Extrait indicatif, à adapter selon les données réelles de la facture."
SNIPPET_PLACEHOLDER = "À compléter"

CASCADE_MESSAGE = (
    "La structure générale de la facture semble invalide. "
    "Plusieurs erreurs secondaires peuvent être causées par une section principale "
    "absente ou mal positionnée. "
    "Corriger d’abord l’erreur la plus haute dans la structure XML."
)
CASCADE_KEY = "cascade_xsd"
# Famille de causes structurelles « compatibles » pour la cascade (X1-D.6) :
# une erreur racine de structure et des erreurs d'ordre ou de présence de
# balises dans les sous-zones relèvent de la même cause normalisée.
_CASCADE_COMPATIBLE = frozenset({
    XsdAdvancedCategory.ROOT_STRUCTURE.value,
    XsdAdvancedCategory.WRONG_ORDER.value,
    XsdAdvancedCategory.MISSING_REQUIRED_TAG.value,
    XsdAdvancedCategory.UNEXPECTED_TAG.value,
})

# Champs additifs X1 d'une entrée d'erreur (Guide X1-D.5), dans l'ordre publié.
X1_ENTRY_FIELDS = (
    "categorie_xsd", "zone_metier", "confiance_recommandation",
    "chemins_concernes", "details", "extrait_xml",
)
DETAIL_KEYS = (
    "chemin", "ligne", "colonne", "message_detail", "balise_trouvee", "balise_attendue",
    "categorie_xsd", "zone_metier", "confiance_recommandation",
)

_SEGMENT = re.compile(r"^(?:(?P<prefix>[A-Za-z_][\w.-]*):)?(?P<local>[A-Za-z_][\w.-]*)(?:\[(?P<index>\d+)\])?$")
_TAG = re.compile(r"^[a-z]{2,5}:[A-Z]\w*$")


@dataclass(frozen=True)
class XsdErrorDetail:
    """Détail public d'une occurrence d'erreur XSD (neuf clés françaises exactes)."""

    chemin: str
    ligne: Optional[int]
    colonne: Optional[int]
    message_detail: str
    balise_trouvee: Optional[str]
    balise_attendue: Optional[str]
    categorie_xsd: str
    zone_metier: Optional[str]
    confiance_recommandation: str

    def __post_init__(self) -> None:
        if self.categorie_xsd not in PUBLIC_CATEGORIES:
            raise ValueError("XSD_CATEGORY_INVALID")
        if self.confiance_recommandation not in CONFIDENCE_VALUES:
            raise ValueError("XSD_CONFIDENCE_INVALID")

    def to_public_dict(self) -> dict:
        return {key: getattr(self, key) for key in DETAIL_KEYS}


@dataclass(frozen=True)
class X1Context:
    """Contexte réellement résolu du document (jamais déduit par ce module)."""

    profile_id: Optional[str]
    document_type: Optional[str]
    syntax: Optional[str]
    xsd_used: Optional[str]
    xsd_path: Optional[str] = None


# ---------------------------------------------------------------------------
# Chemins, zones et blocs
# ---------------------------------------------------------------------------

def path_segments(path: str) -> list[tuple[Optional[str], str, Optional[int]]]:
    """Segments `(préfixe, nom local, index)` d'un chemin XSD ; liste vide si illisible."""
    if not isinstance(path, str) or not path.startswith("/"):
        return []
    out = []
    for raw in path.strip("/").split("/"):
        m = _SEGMENT.match(raw)
        if m is None:
            return []
        index = m.group("index")
        out.append((m.group("prefix"), m.group("local"), int(index) if index else None))
    return out


def public_zone(path: str, context: X1Context) -> Optional[str]:
    """Zone métier publique du chemin (table fermée), ou None.

    Le segment le plus profond présent dans la table l'emporte ; la racine ne
    donne « Structure générale » que pour une facture UBL. Un avoir ne reçoit
    jamais un libellé propre à la facture ; le CII n'a pas de table de zones.
    """
    if context.syntax != "UBL":
        return None
    segments = path_segments(path)
    for depth in range(len(segments) - 1, -1, -1):
        local = segments[depth][1]
        if depth == 0 and local != "Invoice":
            return None
        zone = ZONE_TABLE.get(local)
        if zone is None:
            continue
        if context.document_type == "CreditNote" and zone in _INVOICE_ONLY_ZONES:
            return None
        return zone
    return None


def main_block(path: str) -> Optional[str]:
    """Élément du bloc principal (enfant direct de la racine) s'il est connu."""
    segments = path_segments(path)
    if len(segments) >= 2 and segments[1][1] in _MAIN_BLOCKS:
        return segments[1][1]
    return None


def block_recommendation(path: str, context: X1Context) -> Optional[str]:
    if context.syntax != "UBL":
        return None
    block = main_block(path)
    if block is None:
        return None
    if context.document_type == "CreditNote" and block in _INVOICE_ONLY_BLOCKS:
        return None
    return _BLOCK_RECOMMENDATIONS[block]


# ---------------------------------------------------------------------------
# Confiance et priorité
# ---------------------------------------------------------------------------

def public_confidence(error: Any, zone: Optional[str]) -> str:
    """Confiance publique : `fallback` pour XSD_UNKNOWN ; `haute` seulement avec des
    balises fiables et une zone connue, sinon dégradée en `moyenne`."""
    category = getattr(error, "categorie_xsd", None)
    if category not in PUBLIC_CATEGORIES or category == XsdAdvancedCategory.UNKNOWN.value:
        return "fallback"
    internal = getattr(error, "confiance_recommandation", None)
    if internal not in ("haute", "moyenne", "faible"):
        return "faible"
    if internal == "haute" and zone is None:
        return "moyenne"
    return internal


def priority_rank(entry: Mapping[str, Any]) -> int:
    """Rang de tri stable : racine, blocs principaux, sous-blocs, répétitions, fallback."""
    if entry.get("categorie_xsd") == XsdAdvancedCategory.UNKNOWN.value:
        return 4
    segments = path_segments(entry.get("chemin") or "")
    if not segments:
        return 4
    if any(index is not None for _p, _l, index in segments):
        return 3
    if len(segments) == 1:
        return 0
    if len(segments) == 2:
        return 1
    return 2


# ---------------------------------------------------------------------------
# Ordre du schéma réellement exécuté et extrait XML indicatif
# ---------------------------------------------------------------------------

def _prefixed(schema: Any, element: Any) -> Optional[str]:
    namespace = getattr(element, "target_namespace", None) or ""
    for prefix, uri in schema.namespaces.items():
        if uri == namespace and prefix:
            return f"{prefix}:{element.local_name}"
    return None


def _sequence_children(element: Any) -> Optional[list]:
    """Enfants d'un type complexe dont le contenu est une séquence simple d'éléments."""
    content = getattr(getattr(element, "type", None), "content", None)
    if content is None or getattr(content, "model", None) != "sequence":
        return None
    children = list(content)
    if not children or any(type(child).__name__ != "XsdElement" for child in children):
        return None
    return children


def schema_child_order(schema: Any, parent_path: str) -> Optional[list[str]]:
    """Ordre des enfants de l'élément `parent_path` selon le schéma exécuté, ou None
    si l'ordre n'est pas une séquence simple et non ambiguë."""
    segments = path_segments(parent_path)
    if not segments or schema is None:
        return None
    roots = [e for e in schema.elements.values() if e.local_name == segments[0][1]]
    if len(roots) != 1:
        return None
    element = roots[0]
    for _prefix, local, _index in segments[1:]:
        children = _sequence_children(element)
        if children is None:
            return None
        matches = [c for c in children if c.local_name == local]
        if len(matches) != 1:
            return None
        element = matches[0]
    children = _sequence_children(element)
    if children is None:
        return None
    names = [_prefixed(schema, c) for c in children]
    if any(n is None for n in names) or len(set(names)) != len(names):
        return None
    return names


def _required_attributes(schema: Any, parent_path: str, tag: str) -> Optional[list[str]]:
    segments = path_segments(parent_path)
    roots = [e for e in schema.elements.values() if e.local_name == segments[0][1]]
    element = roots[0]
    for _p, local, _i in segments[1:]:
        element = [c for c in _sequence_children(element) if c.local_name == local][0]
    local_tag = tag.split(":", 1)[1]
    target = [c for c in _sequence_children(element) if c.local_name == local_tag]
    if len(target) != 1:
        return None
    attributes = getattr(getattr(target[0], "type", None), "attributes", None)
    if attributes is None:
        return []
    return sorted(name for name, attr in attributes.items()
                  if name and getattr(attr, "use", None) == "required" and ":" not in str(name))


def build_snippet(error: Any, zone: Optional[str], context: X1Context, schema: Any) -> Optional[str]:
    """Extrait court et indicatif, produit seulement si tout est prouvé ; sinon None."""
    category = getattr(error, "categorie_xsd", None)
    expected = getattr(error, "expected_tag", None)
    if (
        context.syntax != "UBL" or context.document_type != "Invoice" or zone is None
        or category not in (XsdAdvancedCategory.MISSING_REQUIRED_TAG.value,
                            XsdAdvancedCategory.WRONG_ORDER.value)
        or not isinstance(expected, str) or not _TAG.match(expected)
    ):
        return None
    found = getattr(error, "found_tag", None)
    if category == XsdAdvancedCategory.WRONG_ORDER.value and (not isinstance(found, str) or not _TAG.match(found)):
        return None
    parent_path = getattr(error, "path", "") or ""
    try:
        order = schema_child_order(schema, parent_path)
        if order is None or expected not in order:
            return None
        if found is not None and category == XsdAdvancedCategory.WRONG_ORDER.value and found not in order:
            return None
        required = _required_attributes(schema, parent_path, expected)
    except Exception:
        return None
    if required is None:
        return None
    parent_segments = path_segments(parent_path)
    prefix, local, _index = parent_segments[-1]
    parent_tag = local if prefix is None else f"{prefix}:{local}"
    position = order.index(expected)
    before = order[:position]
    attributes = "".join(f' {name}="{SNIPPET_PLACEHOLDER}"' for name in required)
    lines = [f"<!-- {SNIPPET_NOTE} -->", f"<{parent_tag}>"]
    if before:
        lines.append(f"  <!-- éléments précédents selon le schéma : {', '.join(before)} -->")
    lines.append(f"  <{expected}{attributes}>{SNIPPET_PLACEHOLDER}</{expected}>")
    lines.append(f"</{parent_tag}>")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Assemblage des entrées publiques
# ---------------------------------------------------------------------------

def _detail(entry: Mapping[str, Any], error: Any, zone: Optional[str], confidence: str) -> XsdErrorDetail:
    found = getattr(error, "found_tag", None)
    expected = getattr(error, "expected_tag", None)
    return XsdErrorDetail(
        chemin=entry.get("chemin") or "",
        ligne=entry.get("ligne"),
        colonne=entry.get("colonne"),
        message_detail=getattr(error, "explication_xsd", None) or entry.get("message") or "",
        balise_trouvee=found if isinstance(found, str) and _TAG.match(found) else None,
        balise_attendue=expected if isinstance(expected, str) and _TAG.match(expected) else None,
        categorie_xsd=error.categorie_xsd,
        zone_metier=zone,
        confiance_recommandation=confidence,
    )


def _load_executed_schema(context: X1Context) -> Any:
    if not context.xsd_path or not os.path.isfile(project_path(context.xsd_path)):
        return None
    try:
        from pipeline.xsd_validator import _load_schema  # schéma déjà chargé et mis en cache
        return _load_schema(str(project_path(context.xsd_path)))
    except Exception:
        return None


def enrich_xsd_entries(
    pairs: Sequence[tuple[dict, Any]],
    context: X1Context,
    settings: Settings = DEFAULT_SETTINGS,
) -> tuple[list[dict], dict]:
    """Applique X1 aux couples (entrée legacy, XsdError) d'erreurs `IRR_SYNTAX`.

    Retourne les entrées publiques et les champs de rapport additionnels. Les
    entrées legacy ne sont jamais modifiées sur place ; avec l'indicateur
    principal désactivé elles sont rendues telles quelles.
    """
    entries = [dict(entry) for entry, _error in pairs]
    if not settings.xsd_advanced_enabled:
        return entries, {}
    schema = _load_executed_schema(context) if settings.xsd_xml_snippet_enabled else None

    enriched = []
    for (legacy, error), entry in zip(pairs, entries):
        category = getattr(error, "categorie_xsd", None)
        if legacy.get("code") != "IRR_SYNTAX" or category not in PUBLIC_CATEGORIES:
            enriched.append({"entry": entry, "error": None})
            continue
        zone = public_zone(legacy.get("chemin") or "", context)
        confidence = public_confidence(error, zone)
        entry["categorie_xsd"] = category
        entry["zone_metier"] = zone
        if settings.xsd_confidence_visible:
            entry["confiance_recommandation"] = confidence
        record = {
            "entry": entry, "error": error, "zone": zone, "confidence": confidence,
            "detail": _detail(legacy, error, zone, confidence),
        }
        if settings.xsd_xml_snippet_enabled:
            snippet = build_snippet(error, zone, context, schema)
            if snippet is not None:
                entry["extrait_xml"] = snippet
        enriched.append(record)

    if settings.xsd_consolidation_enabled:
        enriched = _consolidate(enriched, context, settings)
    else:
        for record in enriched:
            if record["error"] is not None and settings.xsd_details_enabled:
                record["entry"]["details"] = [record["detail"].to_public_dict()]

    extras: dict = {}
    if settings.xsd_cascade_enabled:
        cascade = detect_cascade([r for r in enriched if r["error"] is not None], context)
        if cascade is not None:
            extras[CASCADE_KEY] = cascade

    result = [record["entry"] for record in enriched]
    if settings.xsd_priority_enabled:
        result = sorted(result, key=lambda e: priority_rank(e) if e.get("code") == "IRR_SYNTAX" else 5)
    return result, extras


def consolidation_key(record: Mapping[str, Any], context: X1Context) -> Optional[tuple]:
    """Clé de groupement stricte (X1-D.5) ; None : l'erreur n'est jamais fusionnée."""
    error = record.get("error")
    zone = record.get("zone")
    if error is None or zone is None:
        return None
    cause = (
        error.categorie_xsd,
        getattr(error, "expected_tag", None),
        getattr(error, "found_tag", None),
    )
    return (context.profile_id, context.document_type, context.xsd_used, zone, cause)


def _consolidate(records: list[dict], context: X1Context, settings: Settings) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    order: list[Any] = []
    for record in records:
        key = consolidation_key(record, context)
        if key is None:
            order.append(record)
            continue
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(record)

    out = []
    for item in order:
        if isinstance(item, dict):
            if item["error"] is not None:
                item["entry"]["chemins_concernes"] = [item["entry"].get("chemin")]
                if settings.xsd_details_enabled:
                    item["entry"]["details"] = [item["detail"].to_public_dict()]
            out.append(item)
            continue
        members = groups[item]
        first = dict(members[0])
        entry = dict(members[0]["entry"])
        entry["occurrences"] = sum(int(m["entry"].get("occurrences") or 1) for m in members)
        entry["chemins_concernes"] = [m["entry"].get("chemin") for m in members]
        if len(members) > 1:
            recommendation = block_recommendation(entry.get("chemin") or "", context)
            if recommendation is not None:
                entry["recommandation"] = recommendation
        if settings.xsd_details_enabled:
            entry["details"] = [m["detail"].to_public_dict() for m in members]
        if any("extrait_xml" not in m["entry"] for m in members):
            entry.pop("extrait_xml", None)
        first["entry"] = entry
        first["members"] = members
        out.append(first)
    return out


def detect_cascade(records: Iterable[Mapping[str, Any]], context: X1Context) -> Optional[dict]:
    """Cascade signalée seulement si les trois conditions fermées sont réunies (X1-D.6) :
    erreur racine /Invoice, au moins deux erreurs de sous-zones, catégorie identique
    ou cause normalisée compatible. Les détails ne sont ni masqués ni fusionnés."""
    if context.syntax != "UBL" or context.document_type != "Invoice":
        return None
    records = list(records)
    root = [r for r in records if (r["entry"].get("chemin") or "") == "/Invoice"]
    if not root:
        return None
    root_category = root[0]["error"].categorie_xsd
    secondary = 0
    for r in records:
        path = r["entry"].get("chemin") or ""
        if path == "/Invoice" or len(path_segments(path)) < 2 or r.get("zone") is None:
            continue
        category = r["error"].categorie_xsd
        compatible = category == root_category or (
            category in _CASCADE_COMPATIBLE and root_category in _CASCADE_COMPATIBLE
        )
        if compatible:
            secondary += sum(int(m["entry"].get("occurrences") or 1) for m in r.get("members", [r]))
    if secondary < 2:
        return None
    return {"message": CASCADE_MESSAGE, "chemin_racine": "/Invoice", "erreurs_secondaires": secondary}


# ---------------------------------------------------------------------------
# Contrat de présentation (affichage compact et détails consultables)
# ---------------------------------------------------------------------------

def presentation_cards(report: Mapping[str, Any]) -> list[dict]:
    """Vue compacte des erreurs XSD pour une interface : une carte par entrée,
    détails consultables à part, confiance seulement si le rapport la publie.
    Données échappées par l'interface ; aucun calcul métier ici."""
    cards = []
    for entry in report.get("erreurs") or []:
        card = {
            "code": entry.get("code"),
            "titre": entry.get("zone_metier") or entry.get("niveau"),
            "message": entry.get("message"),
            "recommandation": entry.get("recommandation"),
            "occurrences": entry.get("occurrences", 1),
        }
        if "categorie_xsd" in entry:
            card["categorie"] = entry["categorie_xsd"]
        if "confiance_recommandation" in entry:
            card["confiance"] = entry["confiance_recommandation"]
        if "details" in entry:
            card["nb_details"] = len(entry["details"])
            card["details"] = entry["details"]
        if "extrait_xml" in entry:
            card["extrait_xml"] = entry["extrait_xml"]
        cards.append(card)
    if CASCADE_KEY in report:
        cards.insert(0, {"code": CASCADE_KEY, "titre": "Structure générale",
                         "message": report[CASCADE_KEY]["message"], "recommandation": None,
                         "occurrences": report[CASCADE_KEY]["erreurs_secondaires"]})
    return cards
