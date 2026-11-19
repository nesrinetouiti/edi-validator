# rules/common/en16931_cii_invoice.py
# R18 — règles EN 16931 de la facture UN/CEFACT CII D16B (ruleset
# EN16931_CORE_CII_INVOICE, profil CII_D16B_INVOICE).
#
# Source normative (documentaire, jamais exécutée au runtime) :
#   EN16931-CII-validation-preprocessed.sch, artefacts de validation CEN
#   version 1.3.16 (queryBinding xslt2, licence EUPL 1.2), SHA-256
#   54e0dc6d06cd7f17d268bb9696ff56f58d386ee28961c9bbef0a56718c400c89.
# C'est le binding CEN natif de EN 16931 pour la syntaxe CII D16B. Chaque
# fonction réimplémente une assertion de ce fichier à partir du seul modèle
# models.cii_invoice.CiiInvoice (aucune lecture XML, aucun accès fichier ou
# réseau, aucune mutation du modèle). Aucun moteur Schematron, aucun XSLT.
# Rien n'est transposé depuis UBL, D22B ou Factur-X : une règle UBL de même
# identifiant n'a pas la même assertion ; chaque `test` est relu ici.
#
# Emplacement et ruleset. Les 77 règles de la liste fermée du profil viennent
# toutes de ce seul fichier CEN (patterns « EN16931-CII-Model », « EN16931-CII-
# Syntax » et « EN16931-Codes ») : elles forment le ruleset commun
# EN16931_CORE_CII_INVOICE, premier des deux rulesets déclarés par le profil.
# Les compléments syntaxiques (« CII-SR-… », « CII-DT-… ») et, aux lots
# suivants, les gardes de cardinalité CII-SR-477..494 y entrent aussi : l'ordre
# imposé (préconditions, puis gardes AVANT tout calcul monétaire) ne peut être
# tenu que dans un même ruleset — le profil exécute ses rulesets dans l'ordre
# qu'il déclare, et le second (CII_D16B_INVOICE) s'exécuterait après les
# calculs. Ce second ruleset et CII_BASIC_STRUCTURE restent vides et désactivés.
# Identifiants d'implémentation propres à ce module : « EN16931-CII.<règle> ».
#
# Lot 1 — préconditions (sept règles livrées, dans l'ordre d'exécution) :
#   CII-SR-014 (code de type de document : une occurrence, et une seule),
#   CII-DT-097 (date déclarée au format « 102 » : forme AAAAMMJJ),
#   CII-DT-037 (régime de taxe d'un élément de taxe : « VAT »),
#   BR-02 (numéro de facture), BR-03 (date d'émission),
#   BR-04 (code de type de facture), BR-05 (devise de la facture).
# Les compléments syntaxiques précèdent les règles métier : ce sont leurs
# préconditions (cardinalité du code de type avant son contenu, forme de la
# date avant sa présence, régime de taxe avant toute règle de TVA des lots
# suivants).
#
# Règles du lot interceptées en amont — non livrées, jamais exécutées, jamais
# comptées comme évaluées (INTERCEPTED_UPSTREAM) :
#   BR-01 (ligne 82), CII-SR-009 (ligne 355) et CII-SR-010 (ligne 356) portent
#   sur la déclaration de spécification. La politique de sélection du profil
#   (profiles/resolution_context.py, evaluate_cii_specification_policy) ne
#   confirme la cible que si les rsm:ExchangedDocumentContext enfants de la
#   racine portent, à eux tous, exactement un
#   ram:GuidelineSpecifiedDocumentContextParameter, que celui-ci porte
#   exactement un ram:ID, et que la valeur textuelle entière de cet identifiant
#   est exactement « urn:cen.eu:en16931:2017 ». Le schéma D16B impose en outre
#   exactement un rsm:ExchangedDocumentContext (CrossIndustryInvoiceType).
#   Pour un document qui atteint les règles :
#     - BR-01, normalize-space(rsm:ExchangedDocumentContext/
#       ram:GuidelineSpecifiedDocumentContextParameter/ram:ID) != '' : un seul
#       nœud, de valeur non vide — toujours vraie ;
#     - CII-SR-009, count(ram:GuidelineSpecifiedDocumentContextParameter) = 1,
#       contexte /rsm:CrossIndustryInvoice/rsm:ExchangedDocumentContext : un
#       seul contexte, un seul paramètre — toujours vraie ;
#     - CII-SR-010, count(ram:GuidelineSpecifiedDocumentContextParameter/ram:ID)
#       = 1, même contexte : un seul identifiant — toujours vraie.
#   Aucune partie de ces trois assertions ne reste violable après la sélection.
#
# Structure du fichier source — trois patterns ; dans un pattern, un nœud n'est
# traité que par la première règle dont le contexte lui correspond.
#   Pattern « EN16931-CII-Model » (lignes 24 à 343) : BR-02 à BR-05 sont des
#   assertions de la règle de contexte « /rsm:CrossIndustryInvoice » (ligne 81).
#   Les huit règles qui la précèdent (lignes 25 à 59) visent des éléments ram:
#   placés plus bas : aucune ne peut désigner la racine.
#   Pattern « EN16931-CII-Syntax » (lignes 344 à 990) :
#     l.360 /rsm:CrossIndustryInvoice/rsm:ExchangedDocument       (CII-SR-014)
#     l.925 //ram:*[ends-with(name(), 'TradeTax')]                (CII-DT-037)
#     l.987 //udt:DateTimeString[@format = '102']                 (CII-DT-097)
#   Les règles placées avant visent d'autres éléments : la seule règle de la
#   ligne 345 et celle de la ligne 348 avant la ligne 360 ; avant la ligne 925,
#   des chemins absolus vers d'autres éléments (lignes 348 à 855, 867, 886,
#   891) et des contextes « // » sur des noms différents (paramètres de
#   contexte, noms terminés par « ID », ram:TypeCode — l'élément TypeCode
#   lui-même, pas l'élément de taxe qui le contient —, noms terminés par
#   « ReferencedDocument », « Amount », « Quantity », remises et charges) ;
#   avant la ligne 987, aucune règle ne vise un élément de l'espace de noms
#   udt. Aucune des trois règles n'est privée d'un nœud.
#
# Cardinalités du schéma D16B (schemas/cii_d16b_scrdm_uncoupled/, variante non
# couplée : les types de code y sont des xsd:token sans énumération) :
#   rsm:ExchangedDocument 1..1 ; ram:ID 1..1 (udt:IDType, xsd:token : peut être
#   vide) ; ram:TypeCode 0..1 (peut être vide) ; ram:IssueDateTime 1..1, de
#   type udt:DateTimeType — un choix entre udt:DateTimeString (xsd:string,
#   attribut format facultatif et libre) et udt:DateTime ;
#   ram:ApplicableHeaderTradeSettlement 1..1 ; ram:InvoiceCurrencyCode 0..1
#   (peut être vide) ; ram:TypeCode d'un élément de taxe 0..1, libre.
# Aucune des sept règles livrées n'est donc interceptée par le schéma : chacune
# garde au moins un cas violable par un document de structure correcte (détail
# dans le commentaire de chaque règle).
#
# Conventions (celles des règles EN 16931 du projet) :
#   - seuls les espaces XML (#x20, #x9, #xD, #xA) sont des espaces ;
#   - un opérande absent qui rend l'assertion fausse est une violation, dont le
#     message dit ce qui manque ; une assertion que XPath 2.0 ne peut pas
#     évaluer (plusieurs nœuds là où la fonction n'en admet qu'un : erreur de
#     type) rend la règle NON ÉVALUABLE ; un contexte absent la rend NON
#     APPLICABLE. Une règle non évaluée n'émet aucune violation et n'est jamais
#     comptée comme satisfaite ;
#   - jamais la première occurrence : une donnée portée plusieurs fois est lue
#     comme l'assertion la lit (séquence entière) ;
#   - l'identifiant de la règle, le champ et l'emplacement XML sont publiés dans
#     les champs techniques de la violation, jamais dans la phrase.

from __future__ import annotations

import re
from typing import Callable, List, Optional, Tuple

from messages.message_templates import CII_INVOICE_REGISTRY, cii_template_id
from models.cii_invoice import (
    CiiDateTimeString,
    CiiInvoice,
    CiiLineItem,
    CiiLocation,
    CiiText,
    CiiTradeTax,
)
from rules.business_rules import RuleError
# Statuts et motifs de portée du projet, et utilitaires des règles EN 16931 déjà
# livrées, importés tels quels (aucune copie, aucune modification) :
#   _blank : normalize-space(x) = '' ; _normalize_space : normalize-space(x).
from rules.common.en16931_creditnote import (
    MOTIF_CONTEXT_ABSENT,
    MOTIF_MULTIPLE_VALUES,
    SCOPE_EVALUATED,
    SCOPE_NOT_APPLICABLE,
    SCOPE_NOT_EVALUABLE,
    Scope,
    _blank,
    _normalize_space,
)

__all__ = [
    "RULESET_ID", "SOURCE_REF", "SOURCE_FILE", "SOURCE_SHA256", "IMPLEMENTATIONS", "IMPLEMENTATION_IDS",
    "RULE_ID_BY_IMPLEMENTATION", "SOURCE_REF_BY_IMPLEMENTATION", "INTERCEPTED_UPSTREAM",
    "SCOPE_EVALUATED", "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
]

RULESET_ID = "EN16931_CORE_CII_INVOICE"
SOURCE_REF = "SRC_EN16931_CII_1.3.16_SCH_PREPROCESSED_D16B"
SOURCE_FILE = "EN16931-CII-validation-preprocessed.sch"
SOURCE_SHA256 = "54e0dc6d06cd7f17d268bb9696ff56f58d386ee28961c9bbef0a56718c400c89"

# Règles officielles de la liste fermée dont le défaut est arrêté avant ce
# ruleset (liste fermée) : (règle, couverture ou complément du référentiel,
# étape qui l'arrête, motif). Ni livrées, ni exécutées, ni comptées évaluées.
INTERCEPTED_BY_SELECTION = "SELECTION_DU_PROFIL"
INTERCEPTED_UPSTREAM: tuple[tuple[str, str, str, str], ...] = (
    ("BR-01", "COV-CII-01", INTERCEPTED_BY_SELECTION,
     "la sélection exige un identifiant de spécification unique, de valeur exacte : il n'est jamais vide"),
    ("CII-SR-009", "SYN-CII-01", INTERCEPTED_BY_SELECTION,
     "la sélection exige exactement un paramètre de spécification ; le schéma, un seul contexte de document"),
    ("CII-SR-010", "SYN-CII-02", INTERCEPTED_BY_SELECTION,
     "la sélection exige exactement un identifiant de spécification"),
)

_EVALUATED: Scope = (SCOPE_EVALUATED, None)
_NOT_APPLICABLE: Scope = (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
_MULTIPLE_VALUES: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_MULTIPLE_VALUES)

_ROOT = "/rsm:CrossIndustryInvoice"
_DOCUMENT = _ROOT + "/rsm:ExchangedDocument"
_SETTLEMENT = _ROOT + "/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
_DELIVERY_EVENT = (
    "rsm:CrossIndustryInvoice", "rsm:SupplyChainTradeTransaction", "ram:ApplicableHeaderTradeDelivery",
    "ram:ActualDeliverySupplyChainEvent", "ram:OccurrenceDateTime",
)


# ============================================================
# Outils communs
# ============================================================

def _require_invoice(model: object) -> CiiInvoice:
    """Modèle de la facture CII lue par parsers/cii_parser.py ; tout autre
    modèle est refusé (facture ou avoir UBL, facture du service historique)."""
    if not isinstance(model, CiiInvoice):
        raise TypeError("CII_INVOICE_MODEL_REQUIRED")
    return model


def _violation(
    rule_id: str, *, bt: str, field_name: str, xpath: str, line: Optional[int],
    variant: Optional[str] = None, values: Optional[dict] = None,
    received: Optional[str] = None, expected: Optional[str] = None,
) -> RuleError:
    """Construit la violation et rend son message (template du registre de la
    facture CII). Le texte ne contient ni identifiant de règle ni chemin XML :
    ils sont portés par `rule_id`, `bt`, `field_name`, `xml_tag` et `line`."""
    template_id = cii_template_id(rule_id, variant)
    available = {"document": "la facture", "de_document": "de la facture"}
    if values:
        available.update(values)
    template = CII_INVOICE_REGISTRY.get_template(template_id)
    rendered = CII_INVOICE_REGISTRY.render(
        template_id, {name: available[name] for name in template.required_placeholders})
    return RuleError(
        code="REJ_SEMAN",
        rule_id=rule_id,
        bt=bt,
        field_name=field_name,
        xml_tag=xpath,
        received_value=received,
        expected_value=expected,
        message=rendered.message,
        recommendation=rendered.recommendation or "",
        line=line,
    )


def _path(location: Optional[CiiLocation], default: str) -> str:
    return location.path if location is not None else default


def _line(*locations: Optional[CiiLocation]) -> Optional[int]:
    """Ligne du premier emplacement connu (la donnée, sinon ce qui la contient)."""
    for location in locations:
        if location is not None and location.line is not None:
            return location.line
    return None


_INDEX = re.compile(r"\[[0-9]+\]$")


def _segments(location: Optional[CiiLocation]) -> Tuple[str, ...]:
    """Noms des éléments du chemin réel, de la racine à l'élément, sans indice
    (« …/ram:IncludedSupplyChainTradeLineItem[2]/… » -> « ram:Included… »)."""
    if location is None:
        return ()
    return tuple(_INDEX.sub("", part) for part in location.path.split("/") if part)


def _local(name: Optional[str]) -> str:
    """Nom sans préfixe (« ram:DueDateDateTime » -> « DueDateDateTime »)."""
    return (name or "").rsplit(":", 1)[-1]


def _shown(value: str) -> str:
    """Valeur citée dans une phrase : espaces XML normalisés."""
    return _normalize_space(value)


def _line_label(line: CiiLineItem) -> str:
    """« ligne de facture n° 2 » (rang de la ligne dans le document), suivie de
    son identifiant lorsqu'elle en porte un seul, lisible et différent de son
    rang — même désignation que pour la facture UBL."""
    label = f"ligne de facture n° {line.position}"
    identifiers = [_normalize_space(identifier.raw_text) for identifier in line.line_ids]
    if len(identifiers) == 1 and identifiers[0] and identifiers[0] != str(line.position):
        label += f" (identifiant « {identifiers[0]} »)"
    return label


def _enclosing_line(invoice: CiiInvoice, location: Optional[CiiLocation]) -> Optional[CiiLineItem]:
    """Ligne de facture qui contient l'élément ; None s'il n'est dans aucune."""
    if location is None:
        return None
    for line in invoice.line_items:
        if line.location is not None and location.path.startswith(line.location.path + "/"):
            return line
    return None


def _rank(items: list, location: Optional[CiiLocation], *, inside: bool = False) -> Optional[int]:
    """Rang (1 pour le premier) de l'élément de `items` placé à `location` —
    ou, avec `inside`, de celui qui contient `location` ; None s'il n'y est pas."""
    if location is None:
        return None
    for position, item in enumerate(items, 1):
        if item.location is None:
            continue
        if item.location.path == location.path or (inside and location.path.startswith(item.location.path + "/")):
            return position
    return None


def _single_node_scope(nodes: list) -> Scope:
    """Portée d'une assertion « normalize-space(chemin) != '' » dont le contexte
    est la racine : normalize-space n'admet qu'un nœud au plus (XPath 2.0) ; avec
    plusieurs nœuds l'assertion échoue sur une erreur de type — NON ÉVALUABLE."""
    return _MULTIPLE_VALUES if len(nodes) > 1 else _EVALUATED


# ============================================================
# Compléments syntaxiques — pattern « EN16931-CII-Syntax »
# ============================================================

# ------------------------------------------------------------
# CII-SR-014 — code de type de document : une occurrence, et une seule
# ------------------------------------------------------------
# Règle de contexte (ligne 360) : /rsm:CrossIndustryInvoice/rsm:ExchangedDocument
# Assertion (ligne 362) :
#   count(ram:TypeCode) = 1
# Chemin absolu : chaque rsm:ExchangedDocument enfant de la racine (le schéma en
# impose exactement un). Test d'existence et de nombre : les ram:TypeCode
# enfants directs sont comptés, vides ou non.
# Schéma D16B : ram:TypeCode y est 0..1. Plusieurs occurrences sont arrêtées par
# le contrôle de structure ; l'absence ne l'est pas : c'est le seul cas qu'un
# document de structure correcte peut encore présenter. Les deux cas sont
# écrits ; le second ne se rencontre qu'avec un modèle construit sans le schéma.
# Même défaut, deux règles : lorsque le code manque, BR-04 dit que le type de
# document n'est pas renseigné ; celle-ci dit combien de fois le code figure.

def _scope_cii_sr_014(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.exchanged_document_blocks else _NOT_APPLICABLE


def check_cii_sr_014(model: object) -> List[RuleError]:
    """CII-SR-014 (ligne 362), contexte ligne 360 : count(ram:TypeCode) = 1 dans
    chaque rsm:ExchangedDocument (commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for document in invoice.exchanged_document_blocks:
        count = len(document.type_codes)
        if count == 1:
            continue
        base = _path(document.location, _DOCUMENT)
        errors.append(_violation(
            "CII-SR-014", bt="BT-3", field_name="Code de type de la facture",
            xpath=base + "/ram:TypeCode", line=_line(document.location),
            variant="aucun" if count == 0 else "plusieurs", values={"count": count},
            received=str(count), expected="1",
        ))
    return errors


# ------------------------------------------------------------
# CII-DT-097 — date déclarée au format « 102 » : forme AAAAMMJJ
# ------------------------------------------------------------
# Règle de contexte (ligne 987) : //udt:DateTimeString[@format = '102']
# Assertion (ligne 988) :
#   matches(.,'^\s*(\d{4})(1[0-2]|0[1-9]){1}(3[01]|[12][0-9]|0[1-9]){1}\s*$')
# Contexte « // » : chaque udt:DateTimeString du document, où qu'il soit, dont
# l'attribut format vaut exactement « 102 » (comparaison au caractère près : un
# format « 102 » suivi d'une espace n'est pas visé ; un élément sans attribut
# format non plus). Seul l'espace de noms udt est visé : la date d'une facture
# antérieure (qdt:DateTimeString) et les udt:DateString ne le sont pas.
# « . » : la valeur textuelle entière de l'élément (un commentaire placé à
# l'intérieur ne la coupe pas). Expression régulière XPath 2.0 (syntaxe XML
# Schema), sans option : « ^ » et « $ » sont le début et la fin de la valeur ;
# « \s » ne désigne que les quatre espaces XML ; « \d » désigne tout chiffre
# décimal Unicode (catégorie Nd) — comme « \d » d'une expression Python sur du
# texte. Sont donc admis : quatre chiffres, puis un mois de 01 à 12 et un jour
# de 01 à 31, avec des espaces XML de bord. L'assertion ne vérifie pas que le
# jour existe dans le mois (« 20260231 » la satisfait) : rien n'est ajouté.
# Schéma D16B : udt:DateTimeString est un xsd:string, son attribut format un
# xsd:string facultatif — le schéma laisse passer toute valeur.
# Même date, deux règles : une date d'émission vide viole aussi BR-03, qui dit
# que la date n'est pas renseignée ; celle-ci dit que la forme n'y est pas.

_FORMAT_102 = re.compile(r"[ \t\n\r]*(\d{4})(1[0-2]|0[1-9]){1}(3[01]|[12][0-9]|0[1-9]){1}[ \t\n\r]*")
_PERIOD_DATES = {"ram:StartDateTime": "date de début", "ram:EndDateTime": "date de fin"}
_HEADER_PERIOD_TERMS = {"ram:StartDateTime": "BT-73", "ram:EndDateTime": "BT-74"}
_LINE_PERIOD_TERMS = {"ram:StartDateTime": "BT-134", "ram:EndDateTime": "BT-135"}


def _format_102_dates(invoice: CiiInvoice) -> List[CiiDateTimeString]:
    return [date for date in invoice.date_time_strings if date.format == "102"]


def _scope_cii_dt_097(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if _format_102_dates(invoice) else _NOT_APPLICABLE


def _date_designation(invoice: CiiInvoice, date: CiiDateTimeString) -> Tuple[str, str, str]:
    """(désignation en tête de phrase, nom du champ, terme métier) d'une date.

    Les termes métier sont ceux que les assertions du fichier source rattachent
    à l'emplacement : BT-2 (BR-03), BT-72 (BR-IC-11), BT-73 et BT-74 (BR-29),
    BT-134 et BT-135 (BR-30). La date d'échéance des conditions de paiement est
    nommée d'après les éléments du schéma (ram:SpecifiedTradePaymentTerms/
    ram:DueDateDateTime) ; le fichier source ne lui rattache aucun terme : aucun
    n'est publié. Toute autre date est désignée par le nom de son élément."""
    parents = _segments(date.location)[:-1]
    if parents == ("rsm:CrossIndustryInvoice", "rsm:ExchangedDocument", "ram:IssueDateTime"):
        return "La date d'émission de la facture", "Date d'émission de la facture", "BT-2"
    if parents == _DELIVERY_EVENT:
        return "La date de livraison", "Date de livraison", "BT-72"
    if len(parents) >= 3 and parents[-2] == "ram:BillingSpecifiedPeriod" and parents[-1] in _PERIOD_DATES:
        noun = _PERIOD_DATES[parents[-1]] + " de la période de facturation"
        if parents[-3] == "ram:ApplicableHeaderTradeSettlement":
            return f"La {noun}", noun[:1].upper() + noun[1:], _HEADER_PERIOD_TERMS[parents[-1]]
        if parents[-3] == "ram:SpecifiedLineTradeSettlement":
            line = _enclosing_line(invoice, date.location)
            place = _line_label(line) if line is not None else "ligne de facture"
            return (f"La {noun} de la {place}", noun[:1].upper() + noun[1:] + " de la ligne",
                    _LINE_PERIOD_TERMS[parents[-1]])
    if parents[-2:] == ("ram:SpecifiedTradePaymentTerms", "ram:DueDateDateTime"):
        return "La date d'échéance indiquée dans les conditions de paiement", "Date d'échéance", ""
    parent = parents[-1] if parents else date.parent_element
    place = f" placée dans « {_local(parents[-2])} »" if len(parents) >= 2 else ""
    return f"La date « {_local(parent)} »{place}", "Date", ""


def check_cii_dt_097(model: object) -> List[RuleError]:
    """CII-DT-097 (ligne 988), contexte ligne 987 (chaque udt:DateTimeString
    dont le format déclaré est « 102 », où qu'il soit) : la valeur a la forme
    AAAAMMJJ (texte de l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for date in _format_102_dates(invoice):
        if _FORMAT_102.fullmatch(date.raw_text):
            continue
        designation, field_name, term = _date_designation(invoice, date)
        shown = _shown(date.raw_text)
        # Une date correcte accompagnée d'un caractère d'espacement qui n'est pas
        # un espace XML (espace insécable…) : la phrase le dit, plutôt que de
        # citer une valeur qui paraît correcte.
        core = date.raw_text.strip()
        if not shown:
            variant, values = "vide", {"date": designation}
        elif core != date.raw_text and _FORMAT_102.fullmatch(core):
            variant, values = "espacement", {"date": designation, "observed": core}
        else:
            variant, values = None, {"date": designation, "lecture": f"valeur lue : « {shown} »"}
        errors.append(_violation(
            "CII-DT-097", bt=term, field_name=field_name,
            xpath=_path(date.location, "//udt:DateTimeString"), line=_line(date.location),
            variant=variant, values=values,
            received=(core if variant == "espacement" else shown) or None, expected="AAAAMMJJ",
        ))
    return errors


# ------------------------------------------------------------
# CII-DT-037 — régime de taxe d'un élément de taxe : « VAT »
# ------------------------------------------------------------
# Règle de contexte (ligne 925) : //ram:*[ends-with(name(), 'TradeTax')]
# Assertion (ligne 926) :
#   not(ram:TypeCode) or (ram:TypeCode = 'VAT')
# Contexte « // » : chaque élément de l'espace de noms ram dont le nom se
# termine par « TradeTax », où qu'il soit — ram:ApplicableTradeTax (ventilation
# de TVA de la facture, TVA d'une ligne), ram:CategoryTradeTax (catégorie de TVA
# d'une remise ou d'une charge) et les autres éléments de ce nom que le schéma
# admet (ram:AppliedTradeTax, ram:IncludedTradeTax,
# ram:SubtotalCalculatedTradeTax). « name() » est le nom écrit dans le document,
# préfixe compris ; le préfixe précède le nom : la terminaison est celle du nom.
# Assertion : test d'existence (un élément de taxe sans ram:TypeCode la
# satisfait), puis comparaison générale « = » de la valeur textuelle de chaque
# ram:TypeCode enfant direct à « VAT », au caractère près — ni retrait
# d'espaces, ni changement de casse : « vat » et « VAT » entouré d'espaces la
# violent (d'autres assertions du fichier, elles, lisent upper-case de ce
# code). Avec plusieurs ram:TypeCode, il suffirait que l'un vaille « VAT ».
# Schéma D16B : ram:TypeCode y est 0..1, de type xsd:token sans énumération
# (variante non couplée) ; le contrôle de structure réduit les espaces avant de
# valider, l'assertion lit le texte tel qu'il est écrit. Le schéma laisse passer
# toute valeur.

def _scope_cii_dt_037(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.trade_taxes else _NOT_APPLICABLE


def _allowance_charge_holder(invoice: CiiInvoice, tax: CiiTradeTax) -> Optional[str]:
    """Désignation de la remise ou de la charge qui porte la catégorie de TVA :
    son rang parmi les remises et charges de la facture, ou de sa ligne. Le
    sens (remise ou charge) n'est pas décidé ici."""
    grandparent = _segments(tax.location)[-3:-2]
    if grandparent == ("ram:ApplicableHeaderTradeSettlement",):
        rank = _rank(invoice.header_allowance_charges, tax.location, inside=True)
        if rank is not None:
            return f"la remise ou charge n° {rank} appliquée à l'ensemble de la facture"
    elif grandparent == ("ram:SpecifiedLineTradeSettlement",):
        line = _enclosing_line(invoice, tax.location)
        rank = _rank(line.allowance_charges, tax.location, inside=True) if line is not None else None
        if rank is not None:
            return f"la remise ou charge n° {rank} de la {_line_label(line)}"
    return None


def _trade_tax_designation(invoice: CiiInvoice, tax: CiiTradeTax) -> str:
    """Désignation, dans la phrase, de l'élément de taxe qui porte le code."""
    if tax.element == "ram:ApplicableTradeTax" and tax.parent_element == "ram:ApplicableHeaderTradeSettlement":
        rank = _rank(invoice.header_trade_taxes, tax.location)
        if rank is not None:
            return f"la ventilation de TVA n° {rank}"
    elif tax.element == "ram:ApplicableTradeTax" and tax.parent_element == "ram:SpecifiedLineTradeSettlement":
        line = _enclosing_line(invoice, tax.location)
        rank = _rank(line.trade_taxes, tax.location) if line is not None else None
        if rank is not None:
            if len(line.trade_taxes) > 1:
                return f"l'indication de TVA n° {rank} de la {_line_label(line)}"
            return f"la TVA de la {_line_label(line)}"
    elif tax.element == "ram:CategoryTradeTax" and tax.parent_element == "ram:SpecifiedTradeAllowanceCharge":
        holder = _allowance_charge_holder(invoice, tax)
        if holder is not None:
            return f"la catégorie de TVA de {holder}"
    same_name = [other for other in invoice.trade_taxes if other.element == tax.element]
    rank = _rank(same_name, tax.location)
    suffix = f" n° {rank}" if rank is not None and len(same_name) > 1 else ""
    return f"l'élément de taxe « {_local(tax.element)} »{suffix}"


def _quoted(values: List[str]) -> str:
    """« a » ; « a » et « b » ; « a », « b » et « c »."""
    quoted = [f"« {value} »" for value in values]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " et " + quoted[-1]


def _vat_writing_gap(value: str) -> Optional[str]:
    """Ce qui sépare `value` de « VAT » lorsqu'elle n'en diffère que par son
    écriture (casse, caractères d'espacement) ; None sinon."""
    core = value.strip()
    if core.upper() != "VAT":
        return None
    gaps = []
    if core != "VAT":
        gaps.append("les majuscules et les minuscules sont distinguées")
    if core != value:
        gaps.append("le code est accompagné d'espaces ou d'un autre caractère d'espacement")
    return " et ".join(gaps)


def check_cii_dt_037(model: object) -> List[RuleError]:
    """CII-DT-037 (ligne 926), contexte ligne 925 (chaque élément ram dont le
    nom se termine par « TradeTax », où qu'il soit) : il ne porte aucun
    ram:TypeCode, ou l'un de ses ram:TypeCode vaut exactement « VAT » (texte de
    l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for tax in invoice.trade_taxes:
        codes: List[CiiText] = tax.type_codes
        if not codes or any(code.raw_text == "VAT" for code in codes):
            continue
        holder = _trade_tax_designation(invoice, tax)
        texts = [code.raw_text for code in codes]
        gap = _vat_writing_gap(texts[0]) if len(texts) == 1 else None
        if len(texts) == 1 and _blank(texts[0]):
            variant, values = "vide", {"porteur": holder}
        elif gap:
            variant, values = "ecriture", {"porteur": holder, "observed": _quoted([texts[0].strip()]), "ecart": gap}
        else:
            variant, values = None, {"porteur": holder, "observed": _quoted([_shown(text) for text in texts])}
        base = _path(tax.location, "//" + tax.element)
        errors.append(_violation(
            "CII-DT-037", bt="", field_name="Régime de taxe",
            xpath=_path(codes[0].location, base + "/ram:TypeCode") if len(codes) == 1 else base + "/ram:TypeCode",
            line=_line(codes[0].location, tax.location), variant=variant, values=values,
            # Valeur telle qu'elle est écrite (espaces compris) : c'est elle que l'assertion compare.
            received=" ; ".join(texts) or None, expected="VAT",
        ))
    return errors


# ============================================================
# Règles métier — pattern « EN16931-CII-Model », contexte « /rsm:CrossIndustryInvoice »
# ============================================================
# Règle de contexte (ligne 81) : la racine du document. Les chemins des
# assertions partent de la racine et lisent CHAQUE élément qu'ils désignent.
# Elles ont toutes la forme
#   normalize-space(<chemin>) != ''
# normalize-space lit la valeur textuelle entière d'UN élément au plus :
#   - aucun élément : normalize-space(()) vaut '' — l'assertion est fausse ;
#   - un élément : sa valeur, espaces XML normalisés ; un élément vide, ou qui ne
#     contient que des espaces XML ou un commentaire, donne '' — fausse ; une
#     espace insécable est du contenu — vraie ;
#   - plusieurs éléments : erreur de type XPath 2.0, l'assertion ne peut pas être
#     évaluée — NON ÉVALUABLE. Le schéma D16B n'admet qu'une occurrence de
#     chacun des éléments lus ici : ce cas ne se rencontre qu'avec un modèle
#     construit sans le schéma.

def _header_block_location(invoice: CiiInvoice) -> Optional[CiiLocation]:
    blocks = invoice.exchanged_document_blocks
    return blocks[0].location if len(blocks) == 1 else None


# BR-02 (ligne 83) :
#   normalize-space(rsm:ExchangedDocument/ram:ID) != ''
# Numéro de facture (BT-1). Schéma D16B : ram:ID est obligatoire dans
# rsm:ExchangedDocument (son absence est arrêtée par le contrôle de structure),
# mais son type (xsd:token) admet une valeur vide : un numéro vide, ou composé
# d'espaces XML, atteint cette règle.

def _scope_br_02(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(invoice.document_ids)


def check_br_02(model: object) -> List[RuleError]:
    """BR-02 (ligne 83), contexte ligne 81 : le numéro de facture (BT-1) n'est
    pas vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_02(invoice)[0] != SCOPE_EVALUATED:
        return []
    nodes = invoice.document_ids
    if nodes and not _blank(nodes[0].raw_text):
        return []
    location = nodes[0].location if nodes else None
    return [_violation(
        "BR-02", bt="BT-1", field_name="Numéro de la facture",
        xpath=_path(location, _DOCUMENT + "/ram:ID"),
        line=_line(location, _header_block_location(invoice), invoice.root_location),
    )]


# BR-03 (ligne 84) :
#   normalize-space(rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString[@format='102']) != ''
# Date d'émission (BT-2). Seul un udt:DateTimeString dont l'attribut format vaut
# exactement « 102 » est lu. Schéma D16B : ram:IssueDateTime est obligatoire (son
# absence est arrêtée par le contrôle de structure) et ne porte qu'un enfant, au
# choix udt:DateTimeString ou udt:DateTime ; l'attribut format est facultatif et
# libre. Un document de structure correcte viole donc la règle lorsque la date
# est écrite avec udt:DateTime, lorsque udt:DateTimeString déclare un autre
# format ou n'en déclare aucun, ou lorsque la date au format « 102 » est vide.
# La forme de la valeur (AAAAMMJJ) relève de CII-DT-097.

def _issue_dates(invoice: CiiInvoice) -> List[CiiDateTimeString]:
    return [date for date in invoice.issue_date_times if date.format == "102"]


def _scope_br_03(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(_issue_dates(invoice))


def check_br_03(model: object) -> List[RuleError]:
    """BR-03 (ligne 84), contexte ligne 81 : la date d'émission (BT-2), déclarée
    au format « 102 », n'est pas vide (texte de l'assertion et portée :
    commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_03(invoice)[0] != SCOPE_EVALUATED:
        return []
    nodes = _issue_dates(invoice)
    if nodes and not _blank(nodes[0].raw_text):
        return []
    header = _header_block_location(invoice)
    elements = [element for block in invoice.exchanged_document_blocks for element in block.issue_date_times]
    holder = elements[0].location if len(elements) == 1 else None
    default_path = _DOCUMENT + "/ram:IssueDateTime/udt:DateTimeString"
    variant, values, received = None, None, None
    location = nodes[0].location if nodes else None
    if not nodes:
        # Ce que le document porte à la place : une date déclarée autrement, ou
        # écrite sous l'autre forme admise par le schéma. Cité seulement s'il n'y
        # en a qu'une (aucun choix entre plusieurs).
        others = [date for date in invoice.issue_date_times if date.format != "102"]
        date_times = [date_time for element in elements for date_time in element.date_times]
        if len(others) == 1 and not date_times:
            other = others[0]
            shown = _shown(other.raw_text)
            if other.format is None:
                finding = "est déclarée sans code de format"
            elif _blank(other.format):
                finding = "est déclarée avec un code de format vide"
            elif _normalize_space(other.format) == "102":
                finding = "est déclarée avec un code de format « 102 » accompagné d'espaces"
            else:
                finding = f"est déclarée avec le code de format « {_shown(other.format)} »"
            variant = "format"
            values = {"lecture": f"valeur lue : « {shown} »" if shown else "aucune valeur lue", "constat": finding}
            location, received = other.location, shown or None
        elif len(date_times) == 1 and not others:
            shown = _shown(date_times[0].raw_text)
            variant, values = "forme", {"lecture": f" (valeur lue : « {shown} »)" if shown else ""}
            location, received = date_times[0].location, shown or None
            default_path = _DOCUMENT + "/ram:IssueDateTime/udt:DateTime"
        elif others or date_times:
            variant, values = "forme", {"lecture": ""}
    return [_violation(
        "BR-03", bt="BT-2", field_name="Date d'émission de la facture",
        xpath=_path(location, default_path), line=_line(location, holder, header, invoice.root_location),
        variant=variant, values=values, received=received, expected="AAAAMMJJ (format 102)",
    )]


# BR-04 (ligne 85) :
#   normalize-space(rsm:ExchangedDocument/ram:TypeCode) != ''
# Code de type de facture (BT-3). Schéma D16B : ram:TypeCode y est 0..1 et son
# type admet une valeur vide : le code absent comme le code vide atteignent
# cette règle. (Le code absent viole aussi CII-SR-014.)

def _scope_br_04(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(invoice.type_codes)


def check_br_04(model: object) -> List[RuleError]:
    """BR-04 (ligne 85), contexte ligne 81 : le code de type de facture (BT-3)
    n'est pas vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_04(invoice)[0] != SCOPE_EVALUATED:
        return []
    nodes = invoice.type_codes
    if nodes and not _blank(nodes[0].raw_text):
        return []
    location = nodes[0].location if nodes else None
    return [_violation(
        "BR-04", bt="BT-3", field_name="Code de type de la facture",
        xpath=_path(location, _DOCUMENT + "/ram:TypeCode"),
        line=_line(location, _header_block_location(invoice), invoice.root_location),
    )]


# BR-05 (ligne 86) :
#   normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode) != ''
# Devise de la facture (BT-5). Schéma D16B : ram:InvoiceCurrencyCode y est 0..1
# et son type admet une valeur vide : le code absent comme le code vide
# atteignent cette règle.

def _scope_br_05(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(invoice.invoice_currency_codes)


def check_br_05(model: object) -> List[RuleError]:
    """BR-05 (ligne 86), contexte ligne 81 : le code de devise de la facture
    (BT-5) n'est pas vide (texte de l'assertion et portée : commentaires
    ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_05(invoice)[0] != SCOPE_EVALUATED:
        return []
    nodes = invoice.invoice_currency_codes
    if nodes and not _blank(nodes[0].raw_text):
        return []
    location = nodes[0].location if nodes else None
    settlements = invoice.header_settlement_locations
    return [_violation(
        "BR-05", bt="BT-5", field_name="Code de devise du document",
        xpath=_path(location, _SETTLEMENT + "/ram:InvoiceCurrencyCode"),
        line=_line(location, settlements[0] if len(settlements) == 1 else None, invoice.root_location),
        variant="feminin",
    )]


# ============================================================
# Composition, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, identifiant du référentiel V1.2.5,
# fonction). L'identifiant est une couverture métier (« COV-CII-… », plusieurs
# règles peuvent relever de la même : aucun double comptage) ou un complément
# syntaxique (« SYN-CII-… », compté à part). Aux lots suivants, une règle de
# liste de codes ou une garde de cardinalité n'en aura pas (None).

IMPLEMENTATIONS = (
    # Lot 1 — compléments syntaxiques (préconditions), puis règles métier.
    ("EN16931-CII.CII-SR-014", "CII-SR-014", "SYN-CII-03", check_cii_sr_014),
    ("EN16931-CII.CII-DT-097", "CII-DT-097", "SYN-CII-04", check_cii_dt_097),
    ("EN16931-CII.CII-DT-037", "CII-DT-037", "SYN-CII-05", check_cii_dt_037),
    ("EN16931-CII.BR-02", "BR-02", "COV-CII-02", check_br_02),
    ("EN16931-CII.BR-03", "BR-03", "COV-CII-02", check_br_03),
    ("EN16931-CII.BR-04", "BR-04", "COV-CII-03", check_br_04),
    ("EN16931-CII.BR-05", "BR-05", "COV-CII-04", check_br_05),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Provenance par implémentation : toutes les règles viennent du même fichier.
SOURCE_REF_BY_IMPLEMENTATION = {entry[0]: SOURCE_REF for entry in IMPLEMENTATIONS}

# Portée par implémentation : mêmes prédicats que ceux des règles elles-mêmes.
_SCOPES: dict[str, Callable[[CiiInvoice], Scope]] = {
    "EN16931-CII.CII-SR-014": _scope_cii_sr_014,
    "EN16931-CII.CII-DT-097": _scope_cii_dt_097,
    "EN16931-CII.CII-DT-037": _scope_cii_dt_037,
    "EN16931-CII.BR-02": _scope_br_02,
    "EN16931-CII.BR-03": _scope_br_03,
    "EN16931-CII.BR-04": _scope_br_04,
    "EN16931-CII.BR-05": _scope_br_05,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_invoice(model))
