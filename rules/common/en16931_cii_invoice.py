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
# Les compléments syntaxiques (« CII-SR-… », « CII-DT-… ») et les gardes de
# cardinalité CII-SR-477..494 (lot 2 et suivants) y entrent aussi : l'ordre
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
# Lot 2 — gardes de cardinalité (neuf règles livrées, à la suite, dans l'ordre
# du fichier source) : CII-SR-477 à CII-SR-485 — chacun des neuf montants de
# totaux visés figure au plus une fois dans le bloc de totaux de l'en-tête.
# Ce sont les préconditions des calculs monétaires des lots suivants (le schéma
# D16B admet chaque total 0..n) : elles s'exécutent après les préconditions du
# lot 1 et avant tout calcul. Une garde n'est ni une couverture métier ni un
# complément syntaxique : son identifiant de référentiel est None, elle est
# comptée à part (GUARD_RULE_IDS). Contexte, schéma et portée : section
# « Gardes de cardinalité », plus bas. Aucune n'est interceptée par le schéma.
#
# Lot 3 — gardes de cardinalité, suite (neuf règles livrées, à la suite des
# neuf du lot 2, dans l'ordre du fichier source) : CII-SR-486 à CII-SR-494 —
# même règle de contexte, même forme d'assertion, même mécanique (la table
# `_HEADER_TOTAL_GUARDS`) : les dix-huit montants gardés du bloc de totaux y
# figurent chacun au plus une fois. Les dix-huit gardes s'exécutent après les
# préconditions du lot 1 et avant tout calcul. Aucune n'est interceptée par le
# schéma. Seul ram:TaxTotalAmount n'a pas de garde.
#
# Lot 4 — totaux de la facture (dix règles métier livrées, à la suite des
# gardes) : présence des quatre totaux obligatoires (BR-12 à BR-15), puis
# calculs — total des lignes (BR-CO-10), total des remises (BR-CO-11), total
# des charges (BR-CO-12), montant total hors TVA (BR-CO-13), montant total de
# TVA (BR-CO-14), montant total TTC (BR-CO-15). Aucune n'est interceptée par le
# schéma. Un opérande gardé porté plusieurs fois rend la règle de calcul NON
# ÉVALUABLE : jamais la première occurrence. Texte des assertions, contextes,
# arithmétique et écarts déclarés : section « Totaux de la facture », plus bas.
#
# Lot 5 — dix règles livrées, à la suite : montant à payer (BR-CO-16), TVA des
# ventilations de niveau document (BR-CO-17, puis BR-S-09 pour la catégorie
# « S »), puis sept règles de listes de codes (BR-CL-01, 03, 04, 14, 16, 17,
# 18 — pattern « EN16931-Codes »). Aucune n'est interceptée par le schéma. Une
# règle de liste de codes n'est ni une couverture métier ni un complément : son
# identifiant de référentiel est None, elle est comptée à part
# (CODE_LIST_RULE_IDS). Les listes sont recopiées à l'identique du fichier
# source (CODE_LISTS). BR-CO-17 ne s'applique pas à une ventilation que capte
# une règle antérieure du pattern (catégories « L », « M », « O »).
#
# Lot 6 — dix règles métier livrées, à la suite : parties de la facture (BR-06
# à BR-11 : nom, adresse postale et code de pays du vendeur, puis de
# l'acheteur ; contexte : la racine), puis présence des données de chaque
# ventilation de TVA de niveau document (BR-45 à BR-48 : base imposable,
# montant de TVA, code de catégorie, taux ; contexte : celui de BR-CO-17, mêmes
# ventilations captées par une règle antérieure du pattern). Aucune n'est
# interceptée par le schéma. Texte des assertions, contextes et portée :
# sections « Parties de la facture » et « Ventilations de TVA de niveau
# document », plus bas.
#
# Lot 7 — dix règles métier livrées, à la suite : au moins une ligne de facture
# (BR-16), données de chaque ligne (BR-21 à BR-26 : identifiant, quantité
# facturée et son unité, montant net, nom de l'article, prix net), au moins une
# ventilation de TVA (BR-CO-18, contexte : chaque ligne), puis TVA au taux
# normal (BR-S-01 : ventilation de catégorie « S » ; BR-S-02 : identifiant fiscal
# du vendeur). Aucune n'est interceptée par le schéma. BR-CO-18 et BR-S-02
# publient une violation par document (choix de restitution déclaré). Texte des
# assertions, contextes, décomptes et portée : section « Lignes de la facture,
# TVA au taux normal », plus bas.
#
# Lot 8 — neuf règles métier livrées, à la suite (dernier lot de R18) : données de
# chaque remise de niveau document (BR-31 : montant ; BR-32 : code de catégorie
# de TVA ; BR-33 : motif ou code de motif), puis de chaque charge de niveau
# document (BR-36, BR-37, BR-38), code de chaque moyen de paiement (BR-49),
# identifiant du compte du bénéficiaire d'un virement (BR-50), puis base
# imposable d'une ventilation au taux normal (BR-S-08). Aucune n'est interceptée
# par le schéma. Le contexte des remises et des charges compare la CHAÎNE de
# l'indicateur (« false », « true ») : un indicateur écrit « 0 », « 1 » ou entouré
# d'espaces n'est le contexte d'aucune de ces six règles, alors que BR-CO-11/12
# (lot 4) le comptent. Texte des assertions, contextes et portée : section
# « Remises et charges de niveau document, moyens de paiement, base au taux
# normal », plus bas.
#
# Règles du lot 1 interceptées en amont — non livrées, jamais exécutées, jamais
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
# Aucune des sept règles du lot 1 n'est donc interceptée par le schéma : chacune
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
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable, List, Optional, Tuple

from messages.message_templates import (
    CII_CODE_LIST_EMPTY_TEMPLATE_ID,
    CII_CODE_LIST_TEMPLATE_ID,
    CII_CODE_LIST_WRITING_TEMPLATE_ID,
    CII_INVOICE_REGISTRY,
    CII_TOTAL_GUARD_TEMPLATE_ID,
    cii_template_id,
)
from models.cii_invoice import (
    CiiAllowanceCharge,
    CiiAmount,
    CiiDateTimeString,
    CiiFinancialAccount,  # lot 8
    CiiInvoice,
    CiiLineItem,
    CiiLocation,
    CiiMonetarySummation,
    CiiNumeric,           # lot 8
    CiiParty,            # lot 6
    CiiPaymentMeans,      # lot 8
    CiiPostalAddress,    # lot 6
    CiiText,
    CiiTradeTax,
)
from rules.business_rules import RuleError
# Statuts et motifs de portée du projet, et utilitaires des règles EN 16931 déjà
# livrées, importés tels quels (aucune copie, aucune modification) :
#   _blank : normalize-space(x) = '' ; _normalize_space : normalize-space(x).
# Lot 4 — calculs : _round2 (round(x * 10 * 10) div 100, fn:round) ; _xs_boolean
# (valeur xs:boolean d'un texte) ; _missing (phrase nommant les données
# absentes) ; _common_currency et _with_currency (devise déclarée, jamais
# supposée).
from rules.common.en16931_creditnote import (
    MOTIF_CONTEXT_ABSENT,
    MOTIF_MULTIPLE_VALUES,
    MOTIF_UNREADABLE_VALUE,
    SCOPE_EVALUATED,
    SCOPE_NOT_APPLICABLE,
    SCOPE_NOT_EVALUABLE,
    Scope,
    _blank,
    _common_currency,
    _missing,
    _normalize_space,
    _ordinal,        # lot 8 : « 1re », « 2e »… (désignation d'une remise ou d'une charge, comme pour la facture UBL)
    _plain,          # lot 5 : valeur calculée, deux décimales si elle est exacte au centime
    _round0,         # lot 5 : fn:round à l'entier (demis vers +infini)
    _round2,
    _with_currency,
    _xs_boolean,
)

__all__ = [
    "RULESET_ID", "SOURCE_REF", "SOURCE_FILE", "SOURCE_SHA256", "IMPLEMENTATIONS", "IMPLEMENTATION_IDS",
    "RULE_ID_BY_IMPLEMENTATION", "SOURCE_REF_BY_IMPLEMENTATION", "INTERCEPTED_UPSTREAM",
    "SCOPE_EVALUATED", "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
    # Lot 2 — gardes de cardinalité
    "GUARD_RULE_IDS", "GUARDED_HEADER_TOTALS", "header_total_guard_scope",
    # Lot 5 — listes de codes
    "CODE_LISTS", "CODE_LIST_RULE_IDS",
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
_UNREADABLE: Scope = (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)          # lot 4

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
    template: Optional[str] = None,
) -> RuleError:
    """Construit la violation et rend son message (template du registre de la
    facture CII). Le texte ne contient ni identifiant de règle ni chemin XML :
    ils sont portés par `rule_id`, `bt`, `field_name`, `xml_tag` et `line`.
    `template` : identifiant d'un gabarit commun à plusieurs règles (gardes de
    cardinalité) ; par défaut, le gabarit propre à la règle."""
    template_id = template or cii_template_id(rule_id, variant)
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
# Gardes de cardinalité — pattern « EN16931-CII-Syntax » (lots 2 et 3)
# ============================================================
# Règle de contexte (ligne 825) :
#   /rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation
# Assertions, une par montant (texte officiel) :
#   CII-SR-477 (ligne 836) : count(ram:LineTotalAmount) <= 1
#   CII-SR-478 (ligne 837) : count(ram:ChargeTotalAmount) <= 1
#   CII-SR-479 (ligne 838) : count(ram:AllowanceTotalAmount) <= 1
#   CII-SR-480 (ligne 839) : count(ram:TaxBasisTotalAmount) <= 1
#   CII-SR-481 (ligne 840) : count(ram:RoundingAmount) <= 1
#   CII-SR-482 (ligne 841) : count(ram:GrandTotalAmount) <= 1
#   CII-SR-483 (ligne 842) : count(ram:InformationAmount) <= 1
#   CII-SR-484 (ligne 843) : count(ram:TotalPrepaidAmount) <= 1
#   CII-SR-485 (ligne 844) : count(ram:TotalDiscountAmount) <= 1
# Lot 3 — mêmes règle de contexte et forme, assertions suivantes (texte officiel) :
#   CII-SR-486 (ligne 845) : count(ram:TotalAllowanceChargeAmount) <= 1
#   CII-SR-487 (ligne 846) : count(ram:DuePayableAmount) <= 1
#   CII-SR-488 (ligne 847) : count(ram:RetailValueExcludingTaxInformationAmount) <= 1
#   CII-SR-489 (ligne 848) : count(ram:TotalDepositFeeInformationAmount) <= 1
#   CII-SR-490 (ligne 849) : count(ram:ProductValueExcludingTobaccoTaxInformationAmount) <= 1
#   CII-SR-491 (ligne 850) : count(ram:TotalRetailValueInformationAmount) <= 1
#   CII-SR-492 (ligne 851) : count(ram:GrossLineTotalAmount) <= 1
#   CII-SR-493 (ligne 852) : count(ram:NetLineTotalAmount) <= 1
#   CII-SR-494 (ligne 853) : count(ram:NetIncludingTaxesLineTotalAmount) <= 1
# Contexte : chemin ABSOLU — chaque bloc de totaux enfant du règlement de niveau
# document, lui-même enfant de la transaction de la racine (un bloc de ce nom
# placé ailleurs n'est pas visé ; le modèle porte ces blocs dans
# `header_monetary_summations`). Aucune règle placée avant la ligne 825 dans le
# pattern (lignes 345 à 732 : moyens de paiement, chemins absolus vers d'autres
# éléments, remises et charges) ne désigne ce bloc : il n'est capté par aucune.
# Assertion : count() compte les éléments enfants directs de ce nom, vides ou
# non, quelle que soit leur devise : deux montants de même nom exprimés dans
# deux devises violent la garde, comme deux montants identiques.
# ram:TaxTotalAmount n'a pas de garde (EN 16931 l'admet dans deux devises) :
# aucune n'est créée. Les dix-huit autres montants du bloc ont chacun la leur :
# CII-SR-477 à 485 (lot 2), CII-SR-486 à 494 (lot 3, dont ram:DuePayableAmount).
# Schéma D16B : le bloc est 0..1 dans ram:ApplicableHeaderTradeSettlement
# (HeaderTradeSettlementType), et chacun de ses montants est 0..n
# (TradeSettlementHeaderMonetarySummationType : maxOccurs="unbounded" pour les
# dix-neuf montants du bloc) — aucune des dix-huit gardes n'est interceptée par
# le contrôle de structure. L'ordre des montants dans le bloc est celui de la
# séquence du schéma, qui est aussi l'ordre des gardes, ram:TaxTotalAmount mis
# à part (placé entre ram:TaxBasisTotalAmount et ram:RoundingAmount).
# Un montant vide, lui, est refusé par le schéma (udt:AmountType est un
# xsd:decimal) ; il serait compté de la même façon.
# Portée : sans bloc de totaux, la garde est NON APPLICABLE ; sinon elle est
# toujours évaluable (un dénombrement ne peut pas échouer).
# Termes métier : ceux que les assertions du fichier source rattachent à ces
# montants — BT-106 (BR-12, ligne 60), BT-107 (BR-DEC-10, ligne 71), BT-108
# (BR-DEC-11, ligne 72), BT-109 (BR-13, ligne 61), BT-112 (BR-14, ligne 62),
# BT-113 (BR-DEC-16, ligne 77), BT-114 (BR-DEC-17, ligne 78), BT-115 (BR-15,
# ligne 63 ; BR-DEC-18, ligne 79). Le fichier source n'en rattache aucun à
# ram:InformationAmount, à ram:TotalDiscountAmount ni aux huit montants du lot 3
# autres que ram:DuePayableAmount (EN 16931 ne les utilise pas : assertions
# « should not be present », lignes 826 à 835) : ils sont désignés par le nom
# de leur élément, aucun terme n'est publié, aucun libellé métier ne leur est
# prêté.

_SUMMATION = _SETTLEMENT + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"

# (garde, nom local du montant, désignation en tête de phrase, terme métier, nom du champ)
_HEADER_TOTAL_GUARDS: tuple[tuple[str, str, str, str, str], ...] = (
    ("CII-SR-477", "LineTotalAmount", "Le total des lignes (somme des montants nets)", "BT-106",
     "Somme des montants nets de lignes"),
    ("CII-SR-478", "ChargeTotalAmount", "Le total des charges", "BT-108", "Total des charges de niveau document"),
    ("CII-SR-479", "AllowanceTotalAmount", "Le total des remises", "BT-107", "Total des remises de niveau document"),
    ("CII-SR-480", "TaxBasisTotalAmount", "Le montant total hors TVA", "BT-109", "Montant total hors TVA"),
    ("CII-SR-481", "RoundingAmount", "Le montant d'arrondi", "BT-114", "Montant d'arrondi"),
    ("CII-SR-482", "GrandTotalAmount", "Le montant total TTC", "BT-112", "Montant total TTC"),
    ("CII-SR-483", "InformationAmount", "Le montant « InformationAmount »", "", "Montant"),
    ("CII-SR-484", "TotalPrepaidAmount", "Le montant déjà payé", "BT-113", "Montant déjà payé"),
    ("CII-SR-485", "TotalDiscountAmount", "Le montant « TotalDiscountAmount »", "", "Montant"),
    # Lot 3.
    ("CII-SR-486", "TotalAllowanceChargeAmount", "Le montant « TotalAllowanceChargeAmount »", "", "Montant"),
    ("CII-SR-487", "DuePayableAmount", "Le montant à payer", "BT-115", "Montant à payer"),
    ("CII-SR-488", "RetailValueExcludingTaxInformationAmount",
     "Le montant « RetailValueExcludingTaxInformationAmount »", "", "Montant"),
    ("CII-SR-489", "TotalDepositFeeInformationAmount", "Le montant « TotalDepositFeeInformationAmount »", "",
     "Montant"),
    ("CII-SR-490", "ProductValueExcludingTobaccoTaxInformationAmount",
     "Le montant « ProductValueExcludingTobaccoTaxInformationAmount »", "", "Montant"),
    ("CII-SR-491", "TotalRetailValueInformationAmount", "Le montant « TotalRetailValueInformationAmount »", "",
     "Montant"),
    ("CII-SR-492", "GrossLineTotalAmount", "Le montant « GrossLineTotalAmount »", "", "Montant"),
    ("CII-SR-493", "NetLineTotalAmount", "Le montant « NetLineTotalAmount »", "", "Montant"),
    ("CII-SR-494", "NetIncludingTaxesLineTotalAmount", "Le montant « NetIncludingTaxesLineTotalAmount »", "",
     "Montant"),
)
_GUARD_BY_RULE = {entry[0]: entry[1:] for entry in _HEADER_TOTAL_GUARDS}

# Gardes livrées (liste fermée, ordre du fichier source) et, pour chaque montant
# gardé du bloc de totaux, sa garde. Comptées à part des couvertures métier et
# des compléments syntaxiques.
GUARD_RULE_IDS: tuple[str, ...] = tuple(entry[0] for entry in _HEADER_TOTAL_GUARDS)
GUARDED_HEADER_TOTALS: dict[str, str] = {entry[1]: entry[0] for entry in _HEADER_TOTAL_GUARDS}


def header_total_guard_scope(summation: CiiMonetarySummation, local_name: str) -> Scope:
    """Portée, pour une règle de calcul, d'un montant gardé du bloc de totaux
    `summation` : (EVALUEE, None) si sa garde est satisfaite (le montant y
    figure au plus une fois), (NON_EVALUABLE, VALEURS_MULTIPLES) s'il y figure
    plusieurs fois — aucune occurrence n'est alors choisie. `local_name` : nom
    du montant sans préfixe (« GrandTotalAmount ») ; un montant sans garde
    livrée est refusé (KeyError) plutôt que tenu pour unique."""
    if local_name not in GUARDED_HEADER_TOTALS:
        raise KeyError("HEADER_TOTAL_WITHOUT_GUARD")
    return _MULTIPLE_VALUES if len(summation.occurrences(local_name)) > 1 else _EVALUATED


def _scope_header_total_guard(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.header_monetary_summations else _NOT_APPLICABLE


def _money(amount: CiiAmount) -> str:
    """Montant tel qu'il est écrit, suivi de la devise qu'il déclare (aucune
    devise n'est attribuée à un montant qui n'en déclare pas)."""
    shown = _shown(amount.raw_text) or "sans valeur"
    currency = _normalize_space(amount.currency_id)
    return f"{shown} {currency}" if currency else shown


def _enumeration(items: List[str]) -> str:
    """« a » ; « a et b » ; « a, b et c »."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " et " + items[-1]


def _check_header_total_guard(model: object, rule_id: str) -> List[RuleError]:
    """Garde `rule_id` : dans chaque bloc de totaux de l'en-tête, le montant
    qu'elle vise figure au plus une fois. Une violation par bloc en défaut ; elle
    dit combien de fois le montant figure et cite chaque valeur, avec sa devise,
    dans l'ordre du document."""
    invoice = _require_invoice(model)
    local_name, designation, term, field_name = _GUARD_BY_RULE[rule_id]
    errors: List[RuleError] = []
    for summation in invoice.header_monetary_summations:
        occurrences = summation.occurrences(local_name)
        if len(occurrences) <= 1:
            continue
        errors.append(_violation(
            rule_id, template=CII_TOTAL_GUARD_TEMPLATE_ID, bt=term, field_name=field_name,
            xpath=_path(summation.location, _SUMMATION) + "/ram:" + local_name,
            # Ligne de la deuxième occurrence : la première qui soit en trop.
            line=_line(occurrences[1].location, summation.location),
            values={"montant": designation, "count": len(occurrences),
                    "valeurs": _enumeration([_money(amount) for amount in occurrences])},
            received=str(len(occurrences)), expected="1 au plus",
        ))
    return errors


def check_cii_sr_477(model: object) -> List[RuleError]:
    """CII-SR-477 (ligne 836), contexte ligne 825 : count(ram:LineTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-477")


def check_cii_sr_478(model: object) -> List[RuleError]:
    """CII-SR-478 (ligne 837), contexte ligne 825 : count(ram:ChargeTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-478")


def check_cii_sr_479(model: object) -> List[RuleError]:
    """CII-SR-479 (ligne 838), contexte ligne 825 : count(ram:AllowanceTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-479")


def check_cii_sr_480(model: object) -> List[RuleError]:
    """CII-SR-480 (ligne 839), contexte ligne 825 : count(ram:TaxBasisTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-480")


def check_cii_sr_481(model: object) -> List[RuleError]:
    """CII-SR-481 (ligne 840), contexte ligne 825 : count(ram:RoundingAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-481")


def check_cii_sr_482(model: object) -> List[RuleError]:
    """CII-SR-482 (ligne 841), contexte ligne 825 : count(ram:GrandTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-482")


def check_cii_sr_483(model: object) -> List[RuleError]:
    """CII-SR-483 (ligne 842), contexte ligne 825 : count(ram:InformationAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-483")


def check_cii_sr_484(model: object) -> List[RuleError]:
    """CII-SR-484 (ligne 843), contexte ligne 825 : count(ram:TotalPrepaidAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-484")


def check_cii_sr_485(model: object) -> List[RuleError]:
    """CII-SR-485 (ligne 844), contexte ligne 825 : count(ram:TotalDiscountAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-485")


def check_cii_sr_486(model: object) -> List[RuleError]:
    """CII-SR-486 (ligne 845), contexte ligne 825 : count(ram:TotalAllowanceChargeAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-486")


def check_cii_sr_487(model: object) -> List[RuleError]:
    """CII-SR-487 (ligne 846), contexte ligne 825 : count(ram:DuePayableAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-487")


def check_cii_sr_488(model: object) -> List[RuleError]:
    """CII-SR-488 (ligne 847), contexte ligne 825 : count(ram:RetailValueExcludingTaxInformationAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-488")


def check_cii_sr_489(model: object) -> List[RuleError]:
    """CII-SR-489 (ligne 848), contexte ligne 825 : count(ram:TotalDepositFeeInformationAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-489")


def check_cii_sr_490(model: object) -> List[RuleError]:
    """CII-SR-490 (ligne 849), contexte ligne 825 : count(ram:ProductValueExcludingTobaccoTaxInformationAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-490")


def check_cii_sr_491(model: object) -> List[RuleError]:
    """CII-SR-491 (ligne 850), contexte ligne 825 : count(ram:TotalRetailValueInformationAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-491")


def check_cii_sr_492(model: object) -> List[RuleError]:
    """CII-SR-492 (ligne 851), contexte ligne 825 : count(ram:GrossLineTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-492")


def check_cii_sr_493(model: object) -> List[RuleError]:
    """CII-SR-493 (ligne 852), contexte ligne 825 : count(ram:NetLineTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-493")


def check_cii_sr_494(model: object) -> List[RuleError]:
    """CII-SR-494 (ligne 853), contexte ligne 825 : count(ram:NetIncludingTaxesLineTotalAmount) <= 1."""
    return _check_header_total_guard(model, "CII-SR-494")


# ============================================================
# Totaux de la facture — présence et calculs (lot 4), pattern « EN16931-CII-Model »
# ============================================================
# Trois règles de contexte :
#   ligne 59 : //ram:SpecifiedTradeSettlementHeaderMonetarySummation
#     (BR-12 à BR-15, BR-CO-10 à BR-CO-13) — CHAQUE bloc de totaux, OÙ QU'IL SOIT
#     (`monetary_summations`). Les gardes de cardinalité, elles, visent le bloc
#     placé au chemin absolu (`header_monetary_summations`) ;
#   ligne 168 : //ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxTotalAmount
#     [@currencyID=/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode]
#     (BR-CO-14) — chaque total de TVA exprimé dans la devise de la facture ;
#   ligne 81 : /rsm:CrossIndustryInvoice (BR-CO-15) — la racine.
# Première règle du pattern dont le contexte désigne le nœud : les règles
# placées avant la ligne 59 (lignes 25 à 50) visent une classification
# d'article, un document joint, une carte de paiement, un compte de paiement,
# la livraison (chemin absolu) et l'indicateur d'une remise ou d'une charge ;
# celles placées entre les lignes 59 et 168 ne désignent jamais un
# ram:TaxTotalAmount. Aucune ne capte un bloc de totaux ni un total de TVA.
#
# Schéma D16B : ram:SpecifiedTradeSettlementHeaderMonetarySummation n'est admis
# que dans ram:ApplicableHeaderTradeSettlement (0..1), lui-même admis seulement
# dans rsm:SupplyChainTradeTransaction (1..1), enfant de la racine (1..1) ; les
# lignes (ram:IncludedSupplyChainTradeLineItem) ne sont admises que dans cette
# transaction. Pour un document de structure correcte, « où qu'il soit » et le
# chemin absolu désignent donc le même bloc, au plus un ; un bloc placé ailleurs
# ne se rencontre qu'avec un modèle construit sans le schéma. Chaque montant du
# bloc est 0..n : aucun des quatre totaux obligatoires n'est imposé par le
# schéma, et aucune de ces dix règles n'est interceptée.
# udt:AmountType est un xsd:decimal : signe « + » ou « - », espaces XML de bord
# admis ; un montant vide ou non numérique est arrêté par le contrôle de
# structure. S'il survenait (modèle construit sans le schéma), la conversion de
# l'assertion échouerait : la règle est NON ÉVALUABLE (VALEUR_ILLISIBLE).
#
# Arithmétique : décimaux exacts (Decimal), jamais de flottant. round() est
# fn:round — au plus proche, les demis vers +infini, y compris pour un négatif
# (-0.005 donne -0.00) ; « * 10 * 10 … div 100 », « * 100 … div 100 » et
# « * xs:decimal(100) div xs:decimal(100) » arrondissent au centime (_round2).
# Seule la valeur recalculée est arrondie : le total déclaré est comparé tel
# quel (200.0 et 200.00 sont égaux ; 200.001 n'égale aucune valeur arrondie).
# sum() d'une séquence vide vaut 0 ; xs:decimal() d'une séquence vide est la
# séquence vide : la comparaison est fausse, la règle est violée et le message
# dit quelle donnée manque.
# ÉCART DÉCLARÉ (arithmétique) — À la lettre de XPath 2.0, sur un document lu
# sans schéma, sum() de valeurs non typées et la comparaison générale d'un
# élément à un nombre se font en xs:double : c'est le cas de la somme de
# BR-CO-10 et des deux membres de BR-CO-11, BR-CO-12 et BR-CO-14 (BR-CO-13 et
# BR-CO-15 convertissent chaque opérande par xs:decimal : aucun écart). Les
# règles ci-dessous calculent en décimaux exacts (convention des règles EN 16931
# du projet). Les deux calculs ne peuvent différer que lorsque la somme tombe à
# la demi-unité du centime — ce qui suppose un opérande à plus de deux
# décimales — ou pour des montants hors de la précision d'un xs:double (plus de
# quinze chiffres significatifs).
#
# Gardes avant calculs (contrat de R18) : un opérande GARDÉ (CII-SR-477 à 494)
# porté plusieurs fois dans le bloc rend la règle de calcul NON ÉVALUABLE
# (VALEURS_MULTIPLES) — aucune occurrence n'est choisie, pas même la première.
# Le moyen est celui des lots 2 et 3 (header_total_guard_scope). ÉCART DÉCLARÉ
# par rapport à la lettre, règle par règle : commentaire de chaque règle. Les
# règles de présence ne lisent aucune valeur : un montant porté plusieurs fois
# est présent (c'est la garde qui signale la répétition).

_TOTALS_BLOCK = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation"
_TOTALS_BLOCK_ABSOLUTE = _SETTLEMENT + "/ram:SpecifiedTradeSettlementHeaderMonetarySummation"


def _block_path(summation: CiiMonetarySummation) -> str:
    return _path(summation.location, _TOTALS_BLOCK)


def _repeated(summation: CiiMonetarySummation, *local_names: str) -> bool:
    """Un des montants gardés nommés figure plusieurs fois dans le bloc (moyen
    livré aux lots 2 et 3 : la garde du montant n'est pas satisfaite)."""
    return any(header_total_guard_scope(summation, name) == _MULTIPLE_VALUES for name in local_names)


def _only(summation: CiiMonetarySummation, local_name: str) -> Optional[CiiAmount]:
    """Le montant `local_name` du bloc, None s'il est absent. N'est appelé
    qu'après le contrôle de portée : le montant y figure une fois au plus."""
    occurrences = summation.occurrences(local_name)
    if len(occurrences) > 1:
        raise ValueError("GUARDED_TOTAL_REPEATED")
    return occurrences[0] if occurrences else None


def _unreadable(amounts) -> bool:
    """Un des montants est présent mais n'est pas un décimal (impossible après
    le contrôle de structure)."""
    return any(amount.value is None for amount in amounts)


def _total(amounts) -> Decimal:
    """sum() de l'assertion : 0 pour une séquence vide."""
    return sum((amount.value for amount in amounts), Decimal(0))


def _cents(value: Decimal) -> str:
    return f"{value:.2f}"


def _amount_place(amount: Optional[CiiAmount], summation: CiiMonetarySummation, local_name: str) -> dict:
    """Emplacement publié d'un total : le montant lui-même s'il est présent,
    sinon le bloc de totaux où il manque."""
    location = amount.location if amount is not None else None
    return dict(
        xpath=_path(location, _block_path(summation) + "/ram:" + local_name),
        line=_line(location, summation.location),
        received=(_shown(amount.raw_text) or None) if amount is not None else None,
    )


# ------------------------------------------------------------
# BR-12 à BR-15 — présence des quatre totaux obligatoires
# ------------------------------------------------------------
# Règle de contexte ligne 59. Assertions (texte officiel) :
#   BR-12 (ligne 60) : (ram:LineTotalAmount)
#   BR-13 (ligne 61) : (ram:TaxBasisTotalAmount)
#   BR-14 (ligne 62) : (ram:GrandTotalAmount)
#   BR-15 (ligne 63) : (ram:DuePayableAmount)
# Test d'existence d'un enfant direct du bloc : le montant est présent dès qu'il
# figure au moins une fois, quelle que soit sa valeur (un montant nul est
# présent ; porté plusieurs fois, il est présent — aucun écart avec la lettre).
# Contexte : CHAQUE bloc de totaux, où qu'il soit ; sans bloc de totaux, les
# quatre règles sont NON APPLICABLES — l'assertion n'est jamais évaluée : c'est
# BR-CO-15, dont le contexte est la racine, qui constate alors l'absence du
# montant total TTC. Termes métier cités par les assertions : BT-106, BT-109,
# BT-112, BT-115.

# (règle, nom local du montant, terme métier, nom du champ)
_TOTAL_PRESENCE: tuple[tuple[str, str, str, str], ...] = (
    ("BR-12", "LineTotalAmount", "BT-106", "Somme des montants nets de lignes"),
    ("BR-13", "TaxBasisTotalAmount", "BT-109", "Montant total hors TVA"),
    ("BR-14", "GrandTotalAmount", "BT-112", "Montant total TTC"),
    ("BR-15", "DuePayableAmount", "BT-115", "Montant à payer"),
)
_PRESENCE_BY_RULE = {entry[0]: entry[1:] for entry in _TOTAL_PRESENCE}


def _scope_totals_block(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.monetary_summations else _NOT_APPLICABLE


def _check_total_presence(model: object, rule_id: str) -> List[RuleError]:
    """Règle de présence `rule_id` : dans chaque bloc de totaux, le montant
    qu'elle vise figure au moins une fois. Une violation par bloc où il manque."""
    invoice = _require_invoice(model)
    local_name, term, field_name = _PRESENCE_BY_RULE[rule_id]
    errors: List[RuleError] = []
    for summation in invoice.monetary_summations:
        if summation.occurrences(local_name):
            continue
        errors.append(_violation(
            rule_id, bt=term, field_name=field_name,
            xpath=_block_path(summation) + "/ram:" + local_name, line=_line(summation.location),
        ))
    return errors


def check_br_12(model: object) -> List[RuleError]:
    """BR-12 (ligne 60), contexte ligne 59 : (ram:LineTotalAmount) — la somme des
    montants nets des lignes (BT-106) figure dans le bloc de totaux."""
    return _check_total_presence(model, "BR-12")


def check_br_13(model: object) -> List[RuleError]:
    """BR-13 (ligne 61), contexte ligne 59 : (ram:TaxBasisTotalAmount) — le
    montant total hors TVA (BT-109) figure dans le bloc de totaux."""
    return _check_total_presence(model, "BR-13")


def check_br_14(model: object) -> List[RuleError]:
    """BR-14 (ligne 62), contexte ligne 59 : (ram:GrandTotalAmount) — le montant
    total TTC (BT-112) figure dans le bloc de totaux."""
    return _check_total_presence(model, "BR-14")


def check_br_15(model: object) -> List[RuleError]:
    """BR-15 (ligne 63), contexte ligne 59 : (ram:DuePayableAmount) — le montant
    à payer (BT-115) figure dans le bloc de totaux."""
    return _check_total_presence(model, "BR-15")


# ------------------------------------------------------------
# BR-CO-10 — total des lignes = somme des montants nets de ligne
# ------------------------------------------------------------
# Règle de contexte ligne 59, assertion ligne 65 :
#   xs:decimal(ram:LineTotalAmount) = round(xs:decimal(sum(../../ram:IncludedSupplyChainTradeLineItem
#     /ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount))
#     * xs:decimal(100)) div xs:decimal(100)
# Total déclaré (BT-106) : « xs:decimal(ram:LineTotalAmount) » n'admet qu'un
# nœud. Absent, la comparaison est fausse : règle violée. Porté plusieurs
# fois, c'est une erreur de type — NON ÉVALUABLE : ici la lettre et le contrat
# des gardes concordent (aucun écart).
# Somme (BT-131) : « ../../ram:IncludedSupplyChainTradeLineItem » — les lignes
# enfants directs de l'élément qui contient le règlement du bloc, c'est-à-dire
# les lignes de la transaction (`monetary_summation_line_items`). CHAQUE
# ram:LineTotalAmount de CHAQUE bloc de totaux de ces lignes est additionné :
# le schéma admet une ligne sans montant net (elle n'apporte rien à la somme)
# comme une ligne qui en porte plusieurs (tous sont additionnés : aucun n'est
# choisi). Sans aucune ligne, la somme vaut zéro. Seule la somme est arrondie.

def _summation_lines(invoice: CiiInvoice, index: int) -> List[CiiLineItem]:
    """Lignes de la transaction du bloc de totaux de rang `index`."""
    groups = invoice.monetary_summation_line_items
    if len(groups) != len(invoice.monetary_summations):
        raise ValueError("SUMMATION_LINE_ITEMS_MISALIGNED")
    return groups[index]


def _line_net_amounts(lines: List[CiiLineItem]) -> List[CiiAmount]:
    return [amount for line in lines for amount in line.line_total_amounts]


def _scope_br_co_10(invoice: CiiInvoice) -> Scope:
    blocks = invoice.monetary_summations
    if not blocks:
        return _NOT_APPLICABLE
    if any(_repeated(block, "LineTotalAmount") for block in blocks):
        return _MULTIPLE_VALUES
    for index, block in enumerate(blocks):
        if _unreadable(block.occurrences("LineTotalAmount") + _line_net_amounts(_summation_lines(invoice, index))):
            return _UNREADABLE
    return _EVALUATED


def _line_basis(lines: List[CiiLineItem]) -> str:
    """Ce à quoi le total des lignes est comparé : nombre de lignes et de
    montants nets réellement additionnés."""
    counts = [len(line.line_total_amounts) for line in lines]
    total = sum(counts)
    if total == 0:
        return "à la somme des montants nets des lignes de facture (aucun montant de ligne)"
    if all(count == 1 for count in counts):
        if len(lines) == 1:
            return "au montant net de la ligne de facture"
        return f"à la somme des montants nets des {len(lines)} lignes de facture"
    holder = "la ligne de facture" if len(lines) == 1 else f"les {len(lines)} lignes de facture"
    if total == 1:
        return f"au seul montant net porté par {holder}"
    return f"à la somme des {total} montants nets portés par {holder}"


def check_br_co_10(model: object) -> List[RuleError]:
    """BR-CO-10 (ligne 65), contexte ligne 59 : total des lignes (BT-106) = Σ des
    montants nets de ligne (BT-131) de la transaction, la somme étant arrondie
    au centime (texte de l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_10(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for index, block in enumerate(invoice.monetary_summations):
        declared = _only(block, "LineTotalAmount")
        common = dict(bt="BT-106", field_name="Somme des montants nets de lignes",
                      **_amount_place(declared, block, "LineTotalAmount"))
        if declared is None:
            errors.append(_violation(
                "BR-CO-10", variant="operande",
                values={"missing": _missing((("le total des lignes", False, None),))}, **common))
            continue
        lines = _summation_lines(invoice, index)
        amounts = _line_net_amounts(lines)
        expected = _round2(_total(amounts))
        if declared.value == expected:
            continue
        currency = _common_currency(declared, *amounts)
        errors.append(_violation(
            "BR-CO-10", variant="ecart",
            values={"observed": _money(declared), "basis": _line_basis(lines),
                    "expected": _with_currency(_cents(expected), currency)},
            expected=_cents(expected), **common))
    return errors


# ------------------------------------------------------------
# BR-CO-11 et BR-CO-12 — total des remises, total des charges
# ------------------------------------------------------------
# Règle de contexte ligne 59.
# BR-CO-11 (ligne 66) :
#   (not(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement
#        /ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=false()])and not (ram:AllowanceTotalAmount))
#   or ram:AllowanceTotalAmount = (round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction
#        /ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=false()]
#        /ram:ActualAmount[1])* 10 * 10 ) div 100)
# BR-CO-12 (ligne 67) :
#   (not(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement
#        /ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=true()])and not (ram:ChargeTotalAmount))
#   or ram:ChargeTotalAmount = (round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction
#        /ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=true()]
#        /ram:ActualAmount[1])* 10 * 10 ) div 100)
# Même forme : ni remise (ou charge) de niveau document ni total ; ou bien le
# total déclaré (BT-107, BT-108) égale la somme arrondie des montants (BT-92,
# BT-99) des remises (ou charges) de niveau document.
#   1. Remises et charges sommées : chemin ABSOLU — celles du règlement de la
#      transaction de la racine (`root_settlement_allowance_charges`). Une
#      remise ou une charge de LIGNE (ram:SpecifiedLineTradeSettlement) ou d'un
#      prix n'entre ni dans la somme ni dans le test de présence.
#   2. Sens : « ram:ChargeIndicator/udt:Indicator = false() » (ou true()) —
#      comparaison générale de la valeur du document à un booléen ; elle est
#      convertie en xs:boolean (« false » et « 0 » valent faux, « true » et « 1 »
#      vrai, espaces XML de bord retirés). Schéma D16B : ram:ChargeIndicator est
#      0..1 et porte, au choix, udt:Indicator (xsd:boolean) ou
#      udt:IndicatorString : un bloc sans indicateur, ou dont l'indicateur est
#      écrit avec udt:IndicatorString, n'est égal ni à vrai ni à faux — il n'est
#      ni une remise ni une charge et n'entre dans aucune des deux règles. Une
#      valeur qui n'est pas un booléen (impossible après le contrôle de
#      structure) rend la comparaison impossible : NON ÉVALUABLE.
#   3. Montant : « ram:ActualAmount[1] » — le PREMIER montant de chaque remise
#      (ou charge). Le schéma en admet plusieurs par bloc (0..n) : c'est
#      l'assertion elle-même qui désigne le premier ; la règle la suit (ce
#      montant n'a pas de garde), et le message le dit. Un bloc sans montant
#      n'apporte rien à la somme mais compte pour le test de présence.
#   4. Total déclaré : absent alors qu'une remise (ou charge) existe — les deux
#      branches sont fausses, la règle est violée ; présent sans remise (ou
#      charge) — la somme vaut zéro : un total nul satisfait la règle, un total
#      non nul la viole.
# ÉCART DÉCLARÉ — « ram:AllowanceTotalAmount = … » est une comparaison générale :
# à la lettre, avec plusieurs totaux, il suffirait que L'UN d'eux égale la
# somme. Ce montant est gardé (CII-SR-479 ; CII-SR-478 pour les charges) : porté
# plusieurs fois, la règle est NON ÉVALUABLE (VALEURS_MULTIPLES).

@dataclass(frozen=True)
class _AllowanceTotalRule:
    """Ce qui distingue BR-CO-11 (remises) de BR-CO-12 (charges)."""

    rule_id: str
    charge: bool                      # valeur de l'indicateur des blocs additionnés
    local_name: str                   # total déclaré, dans le bloc de totaux
    bt: str
    field_name: str
    singular: str                     # « remise » / « charge »
    plural: str
    absent_variant: str               # formulation « total déclaré sans remise (ou charge) »


_BR_CO_11 = _AllowanceTotalRule(
    rule_id="BR-CO-11", charge=False, local_name="AllowanceTotalAmount", bt="BT-107",
    field_name="Total des remises de niveau document", singular="remise", plural="remises",
    absent_variant="sans_remise")
_BR_CO_12 = _AllowanceTotalRule(
    rule_id="BR-CO-12", charge=True, local_name="ChargeTotalAmount", bt="BT-108",
    field_name="Total des charges de niveau document", singular="charge", plural="charges",
    absent_variant="sans_charge")


def _indicator_texts(item: CiiAllowanceCharge) -> List[str]:
    """Valeur de CHAQUE ram:ChargeIndicator/udt:Indicator du bloc."""
    return [indicator.raw_text for holder in item.charge_indicators for indicator in holder.indicators]


def _summed_allowance_charges(invoice: CiiInvoice, charge: bool) -> List[CiiAllowanceCharge]:
    """…/ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator = false()]
    (remises) ou [… = true()] (charges), au chemin absolu du règlement."""
    return [item for item in invoice.root_settlement_allowance_charges
            if any(_xs_boolean(text) is charge for text in _indicator_texts(item))]


def _first_actual_amounts(items: List[CiiAllowanceCharge]) -> List[CiiAmount]:
    """ram:ActualAmount[1] de chaque bloc qui en porte."""
    return [item.actual_amounts[0] for item in items if item.actual_amounts]


def _scope_allowance_total(invoice: CiiInvoice, rule: _AllowanceTotalRule) -> Scope:
    blocks = invoice.monetary_summations
    if not blocks:
        return _NOT_APPLICABLE
    if any(_repeated(block, rule.local_name) for block in blocks):
        return _MULTIPLE_VALUES
    if any(_xs_boolean(text) is None
           for item in invoice.root_settlement_allowance_charges for text in _indicator_texts(item)):
        return _UNREADABLE
    declared = [amount for block in blocks for amount in block.occurrences(rule.local_name)]
    if _unreadable(declared + _first_actual_amounts(_summed_allowance_charges(invoice, rule.charge))):
        return _UNREADABLE
    return _EVALUATED


def _scope_br_co_11(invoice: CiiInvoice) -> Scope:
    return _scope_allowance_total(invoice, _BR_CO_11)


def _scope_br_co_12(invoice: CiiInvoice) -> Scope:
    return _scope_allowance_total(invoice, _BR_CO_12)


def _check_allowance_total(model: object, rule: _AllowanceTotalRule) -> List[RuleError]:
    invoice = _require_invoice(model)
    if _scope_allowance_total(invoice, rule)[0] != SCOPE_EVALUATED:
        return []
    items = _summed_allowance_charges(invoice, rule.charge)
    amounts = _first_actual_amounts(items)
    expected = _round2(_total(amounts))
    scope = "à l'ensemble de la facture"
    errors: List[RuleError] = []
    for block in invoice.monetary_summations:
        declared = _only(block, rule.local_name)
        common = dict(bt=rule.bt, field_name=rule.field_name, **_amount_place(declared, block, rule.local_name))
        if declared is None:
            if not items:
                continue                              # première branche : ni remise (ou charge), ni total
            presence = (f"qu'une {rule.singular} est appliquée {scope}" if len(items) == 1
                        else f"que {len(items)} {rule.plural} sont appliquées {scope}")
            errors.append(_violation(rule.rule_id, variant="operande", values={"presence": presence}, **common))
            continue
        if declared.value == expected:
            continue
        values = {"observed": _money(declared)}
        if not items:
            errors.append(_violation(rule.rule_id, variant=rule.absent_variant, values=values,
                                     expected=_cents(expected), **common))
            continue
        basis = (f"au montant de la {rule.singular} appliquée {scope}" if len(items) == 1
                 else f"à la somme des montants des {len(items)} {rule.plural} appliquées {scope}")
        if any(len(item.actual_amounts) > 1 for item in items):
            # L'assertion ne lit que le premier montant de chaque bloc : le dire.
            basis += f" (premier montant indiqué pour chaque {rule.singular})"
        currency = _common_currency(declared, *amounts)
        values.update(basis=basis, expected=_with_currency(_cents(expected), currency))
        errors.append(_violation(rule.rule_id, variant="ecart", values=values, expected=_cents(expected), **common))
    return errors


def check_br_co_11(model: object) -> List[RuleError]:
    """BR-CO-11 (ligne 66), contexte ligne 59 : total des remises (BT-107) = Σ
    des montants des remises de niveau document (BT-92), la somme étant arrondie
    au centime ; ou ni total ni remise (texte de l'assertion et portée :
    commentaire ci-dessus)."""
    return _check_allowance_total(model, _BR_CO_11)


def check_br_co_12(model: object) -> List[RuleError]:
    """BR-CO-12 (ligne 67), contexte ligne 59 : total des charges (BT-108) = Σ
    des montants des charges de niveau document (BT-99), la somme étant arrondie
    au centime ; ou ni total ni charge (texte de l'assertion et portée :
    commentaire ci-dessus)."""
    return _check_allowance_total(model, _BR_CO_12)


# ------------------------------------------------------------
# BR-CO-13 — montant total hors TVA = lignes − remises + charges
# ------------------------------------------------------------
# Règle de contexte ligne 59, assertion ligne 68 :
#   (xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1])
#      - xs:decimal(ram:AllowanceTotalAmount[1]) + xs:decimal(ram:ChargeTotalAmount[1])) * 10 * 10) div 100)
#   or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1])
#      - xs:decimal(ram:AllowanceTotalAmount[1])) * 10 * 10) div 100) and not(ram:ChargeTotalAmount))
#   or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1])
#      + xs:decimal(ram:ChargeTotalAmount[1])) * 10 * 10) div 100) and not(ram:AllowanceTotalAmount))
#   or ((xs:decimal(ram:TaxBasisTotalAmount[1]) = round((xs:decimal(ram:LineTotalAmount[1])) * 10 * 10) div 100)
#      and not(ram:ChargeTotalAmount) and not(ram:AllowanceTotalAmount))
# Quatre branches, selon la présence du total des remises (BT-107) et du total
# des charges (BT-108) DANS LE BLOC — et non selon l'existence de remises ou de
# charges (cela relève de BR-CO-11 et BR-CO-12) :
#   remises et charges : BT-109 = round((BT-106 − BT-107 + BT-108) × 100) ÷ 100 ;
#   remises seules     : BT-109 = round((BT-106 − BT-107) × 100) ÷ 100 ;
#   charges seules     : BT-109 = round((BT-106 + BT-108) × 100) ÷ 100 ;
#   ni l'un ni l'autre : BT-109 = round(BT-106 × 100) ÷ 100.
# Une seule branche peut être vraie : un total absent rend vide la branche qui
# le lit (xs:decimal d'une séquence vide), un total présent rend fausse celle
# qui exige son absence. Montant total hors TVA ou total des lignes absent :
# les quatre branches sont fausses — règle violée, le message dit ce qui manque.
# Tous les opérandes sont convertis par xs:decimal : arithmétique décimale, à
# la lettre.
# ÉCART DÉCLARÉ — l'assertion lit « [1] », la première occurrence de chacun des
# quatre montants. Tous sont gardés (CII-SR-480, 477, 479, 478) : si l'un d'eux
# figure plusieurs fois dans le bloc, la règle est NON ÉVALUABLE
# (VALEURS_MULTIPLES) au lieu de retenir la première occurrence.

_BR_CO_13_OPERANDS = ("TaxBasisTotalAmount", "LineTotalAmount", "AllowanceTotalAmount", "ChargeTotalAmount")


def _scope_br_co_13(invoice: CiiInvoice) -> Scope:
    blocks = invoice.monetary_summations
    if not blocks:
        return _NOT_APPLICABLE
    if any(_repeated(block, *_BR_CO_13_OPERANDS) for block in blocks):
        return _MULTIPLE_VALUES
    if _unreadable([amount for block in blocks for name in _BR_CO_13_OPERANDS for amount in block.occurrences(name)]):
        return _UNREADABLE
    return _EVALUATED


def check_br_co_13(model: object) -> List[RuleError]:
    """BR-CO-13 (ligne 68), contexte ligne 59 : montant total hors TVA (BT-109) =
    total des lignes (BT-106) − total des remises (BT-107) + total des charges
    (BT-108), arrondi au centime, selon les quatre branches de l'assertion
    (texte et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_13(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for block in invoice.monetary_summations:
        exclusive, lines, allowances, charges = (_only(block, name) for name in _BR_CO_13_OPERANDS)
        common = dict(bt="BT-109", field_name="Montant total hors TVA",
                      **_amount_place(exclusive, block, "TaxBasisTotalAmount"))
        if exclusive is None or lines is None:
            errors.append(_violation(
                "BR-CO-13", variant="operande",
                values={"missing": _missing((("le montant total hors TVA", False, exclusive),
                                             ("la somme des lignes", True, lines)))}, **common))
            continue
        expected = lines.value
        operands = f"la somme des lignes ({_money(lines)})"
        if allowances is not None or charges is not None:
            if allowances is not None:
                expected -= allowances.value
            if charges is not None:
                expected += charges.value
            operands += (f", diminuée des remises ({_money(allowances) if allowances is not None else 'aucune'}) "
                         f"et augmentée des charges ({_money(charges) if charges is not None else 'aucune'})")
        expected = _round2(expected)
        if exclusive.value == expected:
            continue
        errors.append(_violation(
            "BR-CO-13", variant="ecart",
            values={"observed": _money(exclusive), "expected": _cents(expected), "operands": operands},
            expected=_cents(expected), **common))
    return errors


# ------------------------------------------------------------
# BR-CO-14 — montant total de TVA = somme des montants de TVA des ventilations
# ------------------------------------------------------------
# Règle de contexte ligne 168 :
#   //ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxTotalAmount[@currencyID=
#     /rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode]
# Assertion ligne 169 :
#   . = (round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement
#        /ram:ApplicableTradeTax/ram:CalculatedAmount)*10*10)div 100)
# Contexte : CHAQUE ram:TaxTotalAmount d'un bloc de totaux (où qu'il soit) dont
# l'attribut currencyID est égal au code de devise de la facture (BT-5, chemin
# absolu). Comparaison de chaînes, au caractère près : ni retrait d'espaces, ni
# changement de casse ; un total de TVA sans attribut currencyID n'est pas
# visé. Le total de TVA exprimé dans la devise de comptabilisation (BT-111)
# n'est donc pas contrôlé par cette règle. Sans code de devise de la facture, ou
# sans total de TVA dans cette devise : NON APPLICABLE.
# Ce montant n'a pas de garde (EN 16931 l'admet dans deux devises). Chaque total
# visé est le nœud de contexte de l'assertion : chacun est comparé pour
# lui-même à la somme — deux totaux de TVA dans la devise de la facture sont
# évalués tous les deux, aucun n'est choisi (à la lettre : aucun écart).
# Somme (BT-117) : CHAQUE ram:CalculatedAmount de CHAQUE ram:ApplicableTradeTax
# du règlement de la transaction de la racine (`root_settlement_trade_taxes`),
# quels que soient son code de régime et sa devise ; la TVA d'une ligne
# n'entre pas dans la somme. Sans ventilation, la somme vaut zéro.

def _currency_texts(invoice: CiiInvoice) -> List[str]:
    """Valeur, telle qu'elle est écrite, de chaque code de devise de la facture."""
    return [code.raw_text for code in invoice.invoice_currency_codes]


def _vat_totals_in_invoice_currency(invoice: CiiInvoice) -> List[Tuple[CiiMonetarySummation, CiiAmount]]:
    """Nœuds de contexte de BR-CO-14, dans l'ordre du document."""
    currencies = set(_currency_texts(invoice))
    return [(block, amount) for block in invoice.monetary_summations
            for amount in block.occurrences("TaxTotalAmount")
            if amount.currency_id is not None and amount.currency_id in currencies]


def _breakdown_tax_amounts(invoice: CiiInvoice) -> List[CiiAmount]:
    return [amount for tax in invoice.root_settlement_trade_taxes for amount in tax.calculated_amounts]


def _scope_br_co_14(invoice: CiiInvoice) -> Scope:
    totals = _vat_totals_in_invoice_currency(invoice)
    if not totals:
        return _NOT_APPLICABLE
    if _unreadable([amount for _block, amount in totals] + _breakdown_tax_amounts(invoice)):
        return _UNREADABLE
    return _EVALUATED


def _breakdown_basis(invoice: CiiInvoice) -> str:
    taxes = invoice.root_settlement_trade_taxes
    counts = [len(tax.calculated_amounts) for tax in taxes]
    total = sum(counts)
    if total == 0:
        return "à la somme des montants de TVA des ventilations de TVA (aucun montant de TVA)"
    if all(count == 1 for count in counts):
        if len(taxes) == 1:
            return "au montant de TVA de la ventilation de TVA"
        return f"à la somme des montants de TVA des {len(taxes)} ventilations de TVA"
    holder = "la ventilation de TVA" if len(taxes) == 1 else f"les {len(taxes)} ventilations de TVA"
    if total == 1:
        return f"au seul montant de TVA porté par {holder}"
    return f"à la somme des {total} montants de TVA portés par {holder}"


def check_br_co_14(model: object) -> List[RuleError]:
    """BR-CO-14 (ligne 169), contexte ligne 168 : chaque montant total de TVA
    exprimé dans la devise de la facture (BT-110) = Σ des montants de TVA des
    ventilations (BT-117), la somme étant arrondie au centime (texte de
    l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_14(invoice)[0] != SCOPE_EVALUATED:
        return []
    totals = _vat_totals_in_invoice_currency(invoice)
    amounts = _breakdown_tax_amounts(invoice)
    expected = _round2(_total(amounts))
    errors: List[RuleError] = []
    for position, (block, declared) in enumerate(totals, 1):
        if declared.value == expected:
            continue
        label = f"Le montant total de TVA n° {position}" if len(totals) > 1 else "Le montant total de TVA"
        currency = _common_currency(declared, *amounts)
        errors.append(_violation(
            "BR-CO-14", variant="ecart", bt="BT-110", field_name="Montant total de TVA",
            values={"total": label, "observed": _money(declared), "basis": _breakdown_basis(invoice),
                    "expected": _with_currency(_cents(expected), currency)},
            expected=_cents(expected), **_amount_place(declared, block, "TaxTotalAmount")))
    return errors


# ------------------------------------------------------------
# BR-CO-15 — montant total TTC = montant total hors TVA + montant total de TVA
# ------------------------------------------------------------
# Règle de contexte ligne 81 (la racine), assertion ligne 96 :
#   every $Currency in /rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode
#   satisfies ( (
#     count(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxTotalAmount[@currencyID = $Currency]) = 1
#     and
#     xs:decimal((/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount)[1])
#     =
#     round( (
#       xs:decimal((/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxBasisTotalAmount)[1])
#       +
#       xs:decimal((/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxTotalAmount[@currencyID = $Currency])[1])
#     ) * 100 ) div 100
#   ) or (
#     xs:decimal((/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount)[1])
#     =
#     xs:decimal((/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxBasisTotalAmount)[1])
#   ) )
# Pour CHAQUE code de devise de la facture (BT-5), l'une des deux branches :
#   - exactement UN montant total de TVA exprimé dans cette devise (attribut
#     currencyID égal au code, au caractère près, comme pour BR-CO-14), et
#     BT-112 = round((BT-109 + BT-110) × 100) ÷ 100 ;
#   - ou BT-112 = BT-109 (facture sans TVA à ajouter), quel que soit le nombre
#     de montants totaux de TVA.
# Tous les chemins sont ABSOLUS : le bloc de totaux du règlement de la
# transaction de la racine (`header_monetary_summations`). Sans code de devise,
# « every » ne porte sur rien : NON APPLICABLE (la devise absente est le défaut
# de BR-05 ; même convention que pour la facture UBL). Un code de devise vide
# est un code : aucun total de TVA ne lui correspond, la première branche est
# fausse. Sans bloc de totaux, ou sans montant total TTC ou hors TVA,
# xs:decimal d'une séquence vide rend les deux branches fausses : règle violée.
# Le total de TVA n'a pas de garde : c'est l'assertion qui exige qu'il soit
# unique dans la devise de la facture — deux totaux de TVA dans cette devise
# violent la règle (sauf si BT-112 = BT-109), ils ne la rendent pas non
# évaluable. Arithmétique décimale, à la lettre (xs:decimal partout).
# ÉCART DÉCLARÉ — « (…/ram:GrandTotalAmount)[1] » et « (…/ram:TaxBasisTotalAmount)[1] »
# désignent la première occurrence. Ces deux montants sont gardés (CII-SR-482,
# CII-SR-480) : si l'un d'eux figure plusieurs fois, la règle est NON ÉVALUABLE
# (VALEURS_MULTIPLES) au lieu de retenir la première occurrence.

_BR_CO_15_OPERANDS = ("GrandTotalAmount", "TaxBasisTotalAmount")


def _header_occurrences(invoice: CiiInvoice, local_name: str) -> List[CiiAmount]:
    """(…/ram:<local_name>) de l'assertion : chaque occurrence du montant dans
    les blocs de totaux du chemin absolu, dans l'ordre du document."""
    return [amount for block in invoice.header_monetary_summations for amount in block.occurrences(local_name)]


def _vat_totals_in(invoice: CiiInvoice, currency: str) -> List[CiiAmount]:
    """…/ram:TaxTotalAmount[@currencyID = $Currency] (chemin absolu)."""
    return [amount for amount in _header_occurrences(invoice, "TaxTotalAmount")
            if amount.currency_id is not None and amount.currency_id == currency]


def _scope_br_co_15(invoice: CiiInvoice) -> Scope:
    if not invoice.invoice_currency_codes:
        return _NOT_APPLICABLE
    blocks = invoice.header_monetary_summations
    for name in _BR_CO_15_OPERANDS:
        # Plusieurs occurrences dans un bloc (garde non satisfaite) ou, pour un
        # modèle construit sans le schéma, dans plusieurs blocs : jamais la première.
        if any(_repeated(block, name) for block in blocks) or len(_header_occurrences(invoice, name)) > 1:
            return _MULTIPLE_VALUES
    amounts = [amount for name in _BR_CO_15_OPERANDS for amount in _header_occurrences(invoice, name)]
    for currency in _currency_texts(invoice):
        amounts += _vat_totals_in(invoice, currency)
    if _unreadable(amounts):
        return _UNREADABLE
    return _EVALUATED


def check_br_co_15(model: object) -> List[RuleError]:
    """BR-CO-15 (ligne 96), contexte ligne 81 : pour chaque code de devise de la
    facture, montant total TTC (BT-112) = montant total hors TVA (BT-109) +
    l'unique montant total de TVA exprimé dans cette devise (BT-110), arrondi au
    centime ; ou montant total TTC = montant total hors TVA (texte de
    l'assertion et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_15(invoice)[0] != SCOPE_EVALUATED:
        return []
    grands = _header_occurrences(invoice, "GrandTotalAmount")
    exclusives = _header_occurrences(invoice, "TaxBasisTotalAmount")
    inclusive = grands[0] if grands else None
    exclusive = exclusives[0] if exclusives else None
    blocks = invoice.header_monetary_summations
    location = inclusive.location if inclusive is not None else None
    holder = blocks[0].location if len(blocks) == 1 else None
    settlements = invoice.header_settlement_locations
    common = dict(
        bt="BT-112", field_name="Montant total TTC",
        xpath=_path(location, _path(holder, _TOTALS_BLOCK_ABSOLUTE) + "/ram:GrandTotalAmount"),
        line=_line(location, holder, settlements[0] if len(settlements) == 1 else None, invoice.root_location),
        received=(_shown(inclusive.raw_text) or None) if inclusive is not None else None,
    )
    for currency in _currency_texts(invoice):
        if inclusive is not None and exclusive is not None and inclusive.value == exclusive.value:
            continue                                  # seconde branche : TTC = hors TVA
        matching = _vat_totals_in(invoice, currency)
        if inclusive is None or exclusive is None:
            return [_violation(
                "BR-CO-15", variant="operande",
                values={"missing": _missing((("le montant total TTC", False, inclusive),
                                             ("le montant total hors TVA", False, exclusive)))}, **common)]
        if len(matching) != 1:
            shown = _shown(currency)
            if not matching and shown and any(
                    _normalize_space(amount.currency_id) == shown
                    for amount in _header_occurrences(invoice, "TaxTotalAmount")):
                # Même devise, écrite autrement : la comparaison de l'assertion se fait au caractère près.
                return [_violation("BR-CO-15", variant="ecriture", values={"currency": shown}, **common)]
            count = ("aucun montant total de TVA n'est exprimé" if not matching
                     else f"{len(matching)} montants totaux de TVA sont exprimés")
            return [_violation("BR-CO-15", variant="tva",
                               values={"count": count, "currency": shown or "code de devise vide"}, **common)]
        expected = _round2(exclusive.value + matching[0].value)
        if inclusive.value == expected:
            continue
        return [_violation(
            "BR-CO-15", variant="ecart",
            values={"observed": _money(inclusive), "exclusive": _money(exclusive), "tax": _money(matching[0]),
                    "expected": _cents(expected)},
            expected=_cents(expected), **common)]
    return []


# ============================================================
# Montant à payer, TVA des ventilations (lot 5), pattern « EN16931-CII-Model »
# ============================================================
# Mêmes conventions qu'au lot 4 : décimaux exacts, fn:round (demis vers
# +infini), opérande absent = règle violée (le message dit ce qui manque),
# valeur illisible (impossible après le schéma) = NON ÉVALUABLE.

# ------------------------------------------------------------
# BR-CO-16 — montant à payer = total TTC − montant déjà payé + arrondi
# ------------------------------------------------------------
# Règle de contexte ligne 59 (chaque bloc de totaux, où qu'il soit), assertion ligne 69 :
#   (xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1])
#      - xs:decimal(ram:TotalPrepaidAmount[1]) + xs:decimal(ram:RoundingAmount[1]))
#   or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1])
#      + xs:decimal(ram:RoundingAmount[1])) and not(ram:TotalPrepaidAmount))
#   or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1])
#      - xs:decimal(ram:TotalPrepaidAmount[1])) and not(ram:RoundingAmount))
#   or ((xs:decimal(ram:DuePayableAmount[1]) = xs:decimal(ram:GrandTotalAmount[1]))
#      and not(ram:TotalPrepaidAmount) and not(ram:RoundingAmount))
# Quatre branches, selon la présence du montant déjà payé (BT-113) et du montant
# d'arrondi (BT-114) dans le bloc :
#   les deux        : BT-115 = BT-112 − BT-113 + BT-114 ;
#   arrondi seul    : BT-115 = BT-112 + BT-114 ;
#   déjà payé seul  : BT-115 = BT-112 − BT-113 ;
#   aucun des deux  : BT-115 = BT-112.
# Égalités EXACTES : aucune branche n'arrondit (contrairement à BR-CO-13) ;
# chaque opérande est converti par xs:decimal — arithmétique décimale, à la
# lettre. Montant à payer ou montant total TTC absent : les quatre branches sont
# fausses — règle violée, le message dit ce qui manque. Le schéma D16B laisse
# les quatre montants 0..n : la règle n'est pas interceptée.
# ÉCART DÉCLARÉ — l'assertion lit « [1] », la première occurrence de chacun des
# quatre montants. Tous sont gardés (CII-SR-487, 482, 484, 481) : si l'un d'eux
# figure plusieurs fois dans le bloc, la règle est NON ÉVALUABLE
# (VALEURS_MULTIPLES) au lieu de retenir la première occurrence.

_BR_CO_16_OPERANDS = ("DuePayableAmount", "GrandTotalAmount", "TotalPrepaidAmount", "RoundingAmount")


def _scope_br_co_16(invoice: CiiInvoice) -> Scope:
    blocks = invoice.monetary_summations
    if not blocks:
        return _NOT_APPLICABLE
    if any(_repeated(block, *_BR_CO_16_OPERANDS) for block in blocks):
        return _MULTIPLE_VALUES
    if _unreadable([amount for block in blocks for name in _BR_CO_16_OPERANDS for amount in block.occurrences(name)]):
        return _UNREADABLE
    return _EVALUATED


def check_br_co_16(model: object) -> List[RuleError]:
    """BR-CO-16 (ligne 69), contexte ligne 59 : montant à payer (BT-115) = montant
    total TTC (BT-112) − montant déjà payé (BT-113) + montant d'arrondi (BT-114),
    selon les quatre branches de l'assertion, sans arrondi (texte et portée :
    commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_16(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for block in invoice.monetary_summations:
        due, inclusive, prepaid, rounding = (_only(block, name) for name in _BR_CO_16_OPERANDS)
        common = dict(bt="BT-115", field_name="Montant à payer", **_amount_place(due, block, "DuePayableAmount"))
        if due is None or inclusive is None:
            errors.append(_violation(
                "BR-CO-16", variant="operande",
                values={"missing": _missing((("le montant à payer", False, due),
                                             ("le montant total TTC", False, inclusive)))}, **common))
            continue
        # Reste dû : total TTC diminué du montant déjà payé ; montant attendu : reste dû augmenté de l'arrondi.
        remaining = inclusive.value - (prepaid.value if prepaid is not None else Decimal(0))
        expected = remaining + (rounding.value if rounding is not None else Decimal(0))
        if due.value == expected:
            continue
        currency = _common_currency(due, inclusive, prepaid, rounding)
        values = {"observed": _money(due), "inclusive": _money(inclusive),
                  "expected": _with_currency(_plain(remaining), currency)}
        if prepaid is not None:
            values["prepaid"] = _money(prepaid)
        if rounding is None:
            variant = "egalite" if prepaid is None else "acompte"
        else:
            variant = "arrondi" if prepaid is None else "acompte_arrondi"
            values.update(rounding=_money(rounding),
                          computed=_with_currency(_plain(due.value - rounding.value), currency))
        errors.append(_violation("BR-CO-16", variant=variant, values=values, expected=_plain(expected), **common))
    return errors


# ------------------------------------------------------------
# Ventilations de TVA de niveau document : désignation
# ------------------------------------------------------------

def _breakdown_label(invoice: CiiInvoice, rank: int) -> str:
    """« ventilation de TVA », ou « ventilation de TVA n° 2 » s'il y en a plusieurs."""
    return "ventilation de TVA" if len(invoice.header_trade_taxes) == 1 else f"ventilation de TVA n° {rank}"


def _single(nodes: list):
    """L'unique élément de la liste, None si elle est vide. N'est appelé qu'après
    le contrôle de portée : la liste porte un élément au plus."""
    if len(nodes) > 1:
        raise ValueError("OPERAND_REPEATED")
    return nodes[0] if nodes else None


# ------------------------------------------------------------
# BR-S-09 — ventilation au taux normal : montant de TVA = base × taux
# ------------------------------------------------------------
# Règle de contexte ligne 299 :
#   //ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax/ram:CategoryCode[.='S']
# Assertion ligne 301 :
#   (abs(xs:decimal(../ram:CalculatedAmount)) - 1 < round(abs(xs:decimal(../ram:BasisAmount)) * ../ram:RateApplicablePercent) div 100 )
#   and (abs(xs:decimal(../ram:CalculatedAmount)) + 1 > round(abs(xs:decimal(../ram:BasisAmount)) * ../ram:RateApplicablePercent) div 100 )
# Contexte : le code de catégorie d'une ventilation de TVA de niveau document
# (où que soit le règlement : `header_trade_taxes`) dont la valeur est
# EXACTEMENT « S » — ni retrait d'espaces, ni changement de casse, et sans
# condition sur le régime de taxe. Première règle du pattern : les règles
# placées avant la ligne 299 dont le contexte est un ram:CategoryCode (lignes
# 174, 225, 242, 259) exigent la valeur « AE », « E », « G » ou « K » : aucune
# ne capte un code « S ».
# Assertion : en notant C le montant de TVA (BT-117), B la base imposable
# (BT-116) et T le taux (BT-119), tous lus dans la ventilation (« ../ ») :
#   |C| − 1 < round(|B| × T) ÷ 100 < |C| + 1
# round() arrondit à l'ENTIER le produit de la base par le taux exprimé en
# pourcentage, puis divise par 100 : la valeur attendue est donc la TVA au
# centime. Bornes STRICTES : un écart d'exactement 1 viole la règle. Les valeurs
# absolues neutralisent le signe.
# Opérande absent (montant, base ou taux) : la séquence vide rend les deux
# comparaisons fausses — règle violée. Opérande porté plusieurs fois (le schéma
# admet plusieurs ram:CalculatedAmount et plusieurs ram:BasisAmount ; un seul
# taux) : xs:decimal et l'arithmétique n'admettent qu'une valeur — erreur de
# type, NON ÉVALUABLE (à la lettre : aucun écart).
# ÉCART DÉCLARÉ (arithmétique) — « ../ram:RateApplicablePercent » n'est pas
# converti par xs:decimal : à la lettre, le taux, non typé, est lu en xs:double
# et le produit, son arrondi et les comparaisons se font en xs:double. La règle
# calcule en décimaux exacts (convention des règles EN 16931 du projet) ; les
# deux calculs ne peuvent différer que lorsque le produit tombe à la demi-unité
# avec des opérandes sans écriture binaire exacte.

def _standard_rated_nodes(invoice: CiiInvoice) -> List[Tuple[int, CiiTradeTax, CiiText]]:
    """Nœuds de contexte de BR-S-09 : (rang de la ventilation, ventilation, code)."""
    return [(rank, tax, code) for rank, tax in enumerate(invoice.header_trade_taxes, 1)
            for code in tax.category_codes if code.raw_text == "S"]


def _scope_br_s_09(invoice: CiiInvoice) -> Scope:
    nodes = _standard_rated_nodes(invoice)
    if not nodes:
        return _NOT_APPLICABLE
    for _rank, tax, _code in nodes:
        if len(tax.calculated_amounts) > 1 or len(tax.basis_amounts) > 1 or len(tax.rate_applicable_percents) > 1:
            return _MULTIPLE_VALUES
    for _rank, tax, _code in nodes:
        if _unreadable(tax.calculated_amounts + tax.basis_amounts + tax.rate_applicable_percents):
            return _UNREADABLE
    return _EVALUATED


def _tax_amount_place(tax: CiiTradeTax, amount: Optional[CiiAmount]) -> dict:
    """Emplacement publié du montant de TVA d'une ventilation (ou de la ventilation où il manque)."""
    location = amount.location if amount is not None else None
    return dict(
        bt="BT-117", field_name="Montant de TVA de la ventilation",
        xpath=_path(location, _path(tax.location, _SETTLEMENT + "/ram:ApplicableTradeTax") + "/ram:CalculatedAmount"),
        line=_line(location, tax.location),
        received=(_shown(amount.raw_text) or None) if amount is not None else None,
    )


def check_br_s_09(model: object) -> List[RuleError]:
    """BR-S-09 (ligne 301), contexte ligne 299 : pour chaque ventilation de TVA de
    niveau document de catégorie « S », montant de TVA (BT-117) = base imposable
    (BT-116) × taux (BT-119), à moins d'une unité près (texte de l'assertion et
    portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_s_09(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, tax, _code in _standard_rated_nodes(invoice):
        amount, basis, rate = _single(tax.calculated_amounts), _single(tax.basis_amounts), _single(tax.rate_applicable_percents)
        label = _breakdown_label(invoice, rank)
        common = _tax_amount_place(tax, amount)
        if amount is None or basis is None or rate is None:
            errors.append(_violation(
                "BR-S-09", variant="operande",
                values={"ventilation": label,
                        "missing": _missing((("le montant de TVA", False, amount), ("la base imposable", True, basis),
                                             ("le taux de TVA", False, rate)))}, **common))
            continue
        expected = _round0(abs(basis.value) * rate.value) / 100
        if abs(amount.value) - 1 < expected and abs(amount.value) + 1 > expected:
            continue
        errors.append(_violation(
            "BR-S-09", variant="ecart",
            values={"ventilation": label, "observed": _shown(amount.raw_text), "taxable": _shown(basis.raw_text),
                    "rate": _shown(rate.raw_text), "expected": _cents(expected)},
            expected=_cents(expected), **common))
    return errors


# ------------------------------------------------------------
# BR-CO-17 — montant de TVA d'une ventilation = base imposable × taux ÷ 100
# ------------------------------------------------------------
# Règle de contexte ligne 333 :
#   //ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax
# Assertion ligne 339 :
#   (round(.[normalize-space(upper-case(ram:TypeCode)) = 'VAT']/xs:decimal(ram:RateApplicablePercent)) = 0
#      and (round(xs:decimal(ram:CalculatedAmount)) = 0))
#   or (round(.[normalize-space(upper-case(ram:TypeCode)) = 'VAT']/xs:decimal(ram:RateApplicablePercent)) != 0
#      and ((abs(xs:decimal(ram:CalculatedAmount)) - 1 <= round(abs(xs:decimal(ram:BasisAmount))
#            * (.[normalize-space(upper-case(ram:TypeCode)) = 'VAT']/xs:decimal(ram:RateApplicablePercent) div 100) * 10 * 10) div 100 )
#       and (abs(xs:decimal(ram:CalculatedAmount)) + 1 >= round(abs(xs:decimal(ram:BasisAmount))
#            * (.[normalize-space(upper-case(ram:TypeCode)) = 'VAT']/xs:decimal(ram:RateApplicablePercent) div 100) * 10 * 10) div 100 )))
#   or (not(exists(.[normalize-space(upper-case(ram:TypeCode))='VAT']/xs:decimal(ram:RateApplicablePercent)))
#      and (round(xs:decimal(ram:CalculatedAmount)) = 0))
# PREMIÈRE RÈGLE DU PATTERN — avant la ligne 333, trois règles ont pour contexte
# la ventilation elle-même, filtrée par catégorie :
#   ligne 191 : //rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode = 'L'][upper-case(ram:TypeCode) = 'VAT']
#   ligne 208 : même chemin, [ram:CategoryCode = 'M'] ;
#   ligne 278 : même chemin, [ram:CategoryCode = 'O'].
# Une ventilation du règlement de la transaction dont le code de catégorie vaut
# exactement « L », « M » ou « O » et dont le régime, mis en majuscules, vaut
# exactement « VAT » est captée par l'une de ces règles : la règle de la ligne
# 333 ne s'y applique pas, et BR-CO-17 n'y est pas évaluée. Les règles des
# catégories S, Z, E, AE, G et K (lignes 174, 225, 242, 259, 299, 316) ont pour
# contexte le ram:CategoryCode, pas la ventilation : elles ne captent rien.
# Contexte : chaque autre ventilation de TVA de niveau document, où que soit le
# règlement (`header_trade_taxes`). Sans ventilation, ou si toutes sont captées :
# NON APPLICABLE.
# Assertion : T est le taux (BT-119) de la ventilation SI son régime de taxe,
# mis en majuscules et espaces normalisés, vaut « VAT » ; sinon aucun taux n'est
# lu. Trois branches :
#   round(T) = 0 (taux de −0.5 inclus à 0.5 exclu) : round(BT-117) = 0 ;
#   round(T) ≠ 0 : |BT-117| − 1 <= round(|BT-116| × (T ÷ 100) × 100) ÷ 100 <= |BT-117| + 1 ;
#   aucun taux lu (régime autre que la TVA, ou taux absent) : round(BT-117) = 0.
# Bornes LARGES (« <= », « >= ») : un écart d'exactement 1 satisfait la règle
# (BR-S-09, elle, l'exclut). Tous les opérandes sont convertis par xs:decimal :
# arithmétique décimale, à la lettre — aucun écart.
# Montant de TVA absent : les trois branches sont fausses. Base imposable
# absente : la deuxième branche, seule à la lire, est fausse.
# Opérande porté plusieurs fois (le schéma admet plusieurs ram:CalculatedAmount
# et plusieurs ram:BasisAmount ; un seul régime, un seul taux) : xs:decimal,
# upper-case et round n'admettent qu'une valeur — erreur de type, NON ÉVALUABLE.
# Recouvrement : CII-DT-037 (lot 1) signale déjà un régime de taxe autre que
# « VAT » ; ici, seule compte la conséquence sur le montant de TVA.

_CAPTURING_CATEGORIES = ("L", "M", "O")                 # lignes 191, 208, 278
_TRANSACTION_SETTLEMENT = ("rsm:SupplyChainTradeTransaction", "ram:ApplicableHeaderTradeSettlement")


def _captured_by_category_rule(tax: CiiTradeTax) -> bool:
    """La ventilation est le contexte d'une règle placée avant la ligne 333
    (lignes 191, 208, 278) : règlement enfant d'une transaction, code de
    catégorie « L », « M » ou « O », régime valant « VAT » une fois mis en
    majuscules. Sans emplacement connu, le règlement est tenu pour celui de la
    transaction (seul emplacement que le schéma admet)."""
    segments = _segments(tax.location)
    under_transaction = not segments or segments[-3:-1] == _TRANSACTION_SETTLEMENT
    return (under_transaction
            and len(tax.type_codes) == 1 and tax.type_codes[0].raw_text.upper() == "VAT"
            and any(code.raw_text in _CAPTURING_CATEGORIES for code in tax.category_codes))


def _br_co_17_nodes(invoice: CiiInvoice) -> List[Tuple[int, CiiTradeTax]]:
    """Nœuds de contexte de BR-CO-17 : (rang de la ventilation, ventilation)."""
    return [(rank, tax) for rank, tax in enumerate(invoice.header_trade_taxes, 1)
            if not _captured_by_category_rule(tax)]


def _vat_regime(tax: CiiTradeTax) -> bool:
    """normalize-space(upper-case(ram:TypeCode)) = 'VAT' (faux sans régime)."""
    return len(tax.type_codes) == 1 and _normalize_space(tax.type_codes[0].raw_text.upper()) == "VAT"


def _scope_br_co_17(invoice: CiiInvoice) -> Scope:
    nodes = _br_co_17_nodes(invoice)
    if not nodes:
        return _NOT_APPLICABLE
    for _rank, tax in nodes:
        if (len(tax.type_codes) > 1 or len(tax.calculated_amounts) > 1 or len(tax.basis_amounts) > 1
                or len(tax.rate_applicable_percents) > 1):
            return _MULTIPLE_VALUES
    for _rank, tax in nodes:
        rates = tax.rate_applicable_percents if _vat_regime(tax) else []
        if _unreadable(tax.calculated_amounts + tax.basis_amounts + rates):
            return _UNREADABLE
    return _EVALUATED


def check_br_co_17(model: object) -> List[RuleError]:
    """BR-CO-17 (ligne 339), contexte ligne 333 : pour chaque ventilation de TVA de
    niveau document que ne capte aucune règle antérieure, montant de TVA (BT-117)
    = base imposable (BT-116) × taux (BT-119) ÷ 100, selon les trois branches de
    l'assertion (texte et portée : commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_co_17(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, tax in _br_co_17_nodes(invoice):
        vat = _vat_regime(tax)
        amount, basis = _single(tax.calculated_amounts), _single(tax.basis_amounts)
        rate = _single(tax.rate_applicable_percents) if vat else None
        values = {"ventilation": _breakdown_label(invoice, rank),
                  "observed": _money(amount) if amount is not None else ""}
        expected = None
        if rate is None or _round0(rate.value) == 0:
            # Taux nul à l'entier, ou aucun taux lu : le montant de TVA doit s'arrondir à zéro.
            if amount is not None and _round0(amount.value) == 0:
                continue
            if amount is None:
                variant = "operande"
                values["missing"] = _missing((("le montant de TVA", False, amount),))
            elif rate is not None:
                variant = "taux_nul"
                values["rate"] = _shown(rate.raw_text)
            else:
                variant = "sans_taux" if vat else "regime"
        elif amount is None or basis is None:
            variant = "operande"
            values["missing"] = _missing((("le montant de TVA", False, amount), ("la base imposable", True, basis)))
        else:
            expected = _round2(abs(basis.value) * (rate.value / Decimal(100)))
            if abs(amount.value) - 1 <= expected and abs(amount.value) + 1 >= expected:
                continue
            variant = "ecart"
            currency = _common_currency(amount, basis)
            values.update(taxable=_money(basis), rate=_shown(rate.raw_text),
                          expected=_with_currency(_cents(expected), currency))
        errors.append(_violation(
            "BR-CO-17", variant=variant, values=values,
            expected=_cents(expected) if expected is not None else None, **_tax_amount_place(tax, amount)))
    return errors


# ============================================================
# Listes de codes (lot 5), pattern « EN16931-Codes »
# ============================================================
# Sept assertions de même forme (texte officiel ; <liste> : les valeurs, séparées
# par une espace, recopiées ci-dessous) :
#   ((not(contains(normalize-space(.), ' ')) and contains(' <liste> ', concat(' ', normalize-space(.), ' '))))
# BR-CL-03 lit l'attribut : normalize-space(@currencyID) aux deux endroits.
#   BR-CL-01 (ligne 993), contexte ligne 992  : rsm:ExchangedDocument/ram:TypeCode
#   BR-CL-03 (ligne 996), contexte ligne 995  : ram:TaxTotalAmount[@currencyID]
#   BR-CL-04 (ligne 999), contexte ligne 998  : ram:InvoiceCurrencyCode
#   BR-CL-14 (ligne 1023), contexte ligne 1022 : ram:CountryID
#   BR-CL-16 (ligne 1029), contexte ligne 1028 : ram:SpecifiedTradeSettlementPaymentMeans/ram:TypeCode
#   BR-CL-17 (ligne 1032), contexte ligne 1031 : ram:CategoryTradeTax/ram:CategoryCode
#   BR-CL-18 (ligne 1035), contexte ligne 1034 : ram:ApplicableTradeTax/ram:CategoryCode
# Contextes relatifs : TOUT nœud de ce nom (et de ce parent), où qu'il soit dans
# le document — le code de pays de chaque adresse, le code de catégorie de
# chaque élément de taxe de ce nom (ventilation de la facture, TVA d'une ligne,
# remise ou charge de la facture ou d'une ligne), le total de TVA d'un bloc de
# totaux d'en-tête comme de ligne. Première règle du pattern : les règles
# placées avant chacune (lignes 992 à 1034) visent d'autres nœuds — le code de
# type du document n'est pas celui d'un moyen de paiement (parents différents),
# ram:CountryID n'est pas un ram:ID, et aucune ne vise un code de catégorie ni
# un code de devise de la facture : aucun nœud n'est capté ailleurs.
# Sémantique : la valeur, espaces XML normalisés, ne contient aucune espace et
# figure dans la liste, au caractère près (casse distinguée). Une valeur vide
# donne « concat(' ', '', ' ') », deux espaces, que la liste ne contient pas :
# règle violée. Une espace insécable n'est pas un espace XML : elle reste dans
# la valeur, qui ne figure pas dans la liste. Un total de TVA sans attribut
# currencyID n'est pas visé par BR-CL-03.
# Schéma D16B (variante non couplée) : ces codes y sont des xsd:token sans
# énumération, l'attribut currencyID aussi — le contrôle de structure laisse
# passer toute valeur ; aucune des sept règles n'est interceptée.
# Une violation par nœud en défaut. Une règle de liste de codes n'a ni
# couverture métier ni complément (None) : elle est comptée à part
# (CODE_LIST_RULE_IDS).
#
# LISTES — valeurs recopiées à l'identique du test officiel, dans l'ordre du
# test, sans ajout ni retrait (fichier CEN 1.3.16, licence EUPL 1.2). Réserve
# maintenue : l'édition de chaque liste n'est établie que par ce qu'en recopie
# ce fichier. Aucune valeur ne vient d'une autre source ; aucune constante n'est
# partagée avec les listes des autres profils.

CODE_LIST_BR_CL_01_ID = "EN16931_CII_1_3_16_BR_CL_01_UNCL1001"
# BR-CL-01 (ligne 993, contexte ligne 992) — codes de type de facture, 62 valeurs.
CODE_LIST_BR_CL_01: tuple[str, ...] = tuple((
    "71 80 81 82 83 84 102 130 202 203 204 211 218 219 261 262 295 296 308 325 326 331 380 381 382 383 "
    "384 385 386 387 388 389 390 393 394 395 396 420 456 457 458 471 472 473 500 501 502 503 527 532 553 "
    "575 623 633 751 780 817 870 875 876 877 935"
).split(" "))
CODE_LIST_BR_CL_03_ID = "EN16931_CII_1_3_16_BR_CL_03_ISO4217"
# BR-CL-03 (ligne 996, contexte ligne 995) — codes de devise, 178 valeurs.
CODE_LIST_BR_CL_03: tuple[str, ...] = tuple((
    "AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD "
    "CDF CHE CHF CHW CLF CLP CNH CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP "
    "GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW "
    "KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN "
    "NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD "
    "SHP SLE SOS SRD SSP STD SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI UYU UYW "
    "UZS VES VED VND VUV WST XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XTS XUA XXX YER "
    "ZAR ZMW ZWG"
).split(" "))
CODE_LIST_BR_CL_04_ID = "EN16931_CII_1_3_16_BR_CL_04_ISO4217"
# BR-CL-04 (ligne 999, contexte ligne 998) — codes de devise, 178 valeurs.
CODE_LIST_BR_CL_04: tuple[str, ...] = tuple((
    "AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD "
    "CDF CHE CHF CHW CLF CLP CNH CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP "
    "GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW "
    "KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN "
    "NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD "
    "SHP SLE SOS SRD SSP STD SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI UYU UYW "
    "UZS VES VED VND VUV WST XAF XAG XAU XBA XBB XBC XBD XCD XCG XDR XOF XPD XPF XPT XSU XTS XUA XXX YER "
    "ZAR ZMW ZWG"
).split(" "))
CODE_LIST_BR_CL_14_ID = "EN16931_CII_1_3_16_BR_CL_14_ISO3166"
# BR-CL-14 (ligne 1023, contexte ligne 1022) — codes de pays, 251 valeurs.
CODE_LIST_BR_CL_14: tuple[str, ...] = tuple((
    "1A AD AE AF AG AI AL AM AN AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BL BJ BM BN BO BQ BR "
    "BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE "
    "EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN "
    "HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK "
    "LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF "
    "NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD "
    "SE SG SH SI SJ SK SL SM SN SO SR ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA "
    "UG UM US UY UZ VA VC VE VG VI VN VU WF WS XI YE YT ZA ZM ZW"
).split(" "))
CODE_LIST_BR_CL_16_ID = "EN16931_CII_1_3_16_BR_CL_16_UNCL4461"
# BR-CL-16 (ligne 1029, contexte ligne 1028) — codes de moyen de paiement, 84 valeurs.
CODE_LIST_BR_CL_16: tuple[str, ...] = tuple((
    "1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 "
    "37 38 39 40 41 42 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 58 59 60 61 62 63 64 65 66 67 68 69 "
    "70 74 75 76 77 78 91 92 93 94 95 96 97 98 ZZZ"
).split(" "))
CODE_LIST_BR_CL_17_ID = "EN16931_CII_1_3_16_BR_CL_17_UNCL5305"
# BR-CL-17 (ligne 1032, contexte ligne 1031) — codes de catégorie de TVA, 10 valeurs.
CODE_LIST_BR_CL_17: tuple[str, ...] = tuple((
    "AE L M E S Z G O K B"
).split(" "))
CODE_LIST_BR_CL_18_ID = "EN16931_CII_1_3_16_BR_CL_18_UNCL5305"
# BR-CL-18 (ligne 1035, contexte ligne 1034) — codes de catégorie de TVA, 10 valeurs.
CODE_LIST_BR_CL_18: tuple[str, ...] = tuple((
    "AE L M E S Z G O K B"
).split(" "))

CODE_LISTS = {
    CODE_LIST_BR_CL_01_ID: CODE_LIST_BR_CL_01,
    CODE_LIST_BR_CL_03_ID: CODE_LIST_BR_CL_03,
    CODE_LIST_BR_CL_04_ID: CODE_LIST_BR_CL_04,
    CODE_LIST_BR_CL_14_ID: CODE_LIST_BR_CL_14,
    CODE_LIST_BR_CL_16_ID: CODE_LIST_BR_CL_16,
    CODE_LIST_BR_CL_17_ID: CODE_LIST_BR_CL_17,
    CODE_LIST_BR_CL_18_ID: CODE_LIST_BR_CL_18,
}
CODE_LIST_RULE_IDS: tuple[str, ...] = ("BR-CL-01", "BR-CL-03", "BR-CL-04", "BR-CL-14", "BR-CL-16", "BR-CL-17",
                                       "BR-CL-18")


def _in_code_list(text: Optional[str], codes: tuple) -> bool:
    """not(contains(normalize-space(.), ' ')) and contains(' <liste> ', concat(' ', normalize-space(.), ' '))."""
    value = _normalize_space(text)
    return " " not in value and value in codes


def _writing_gap(value: str, codes: tuple) -> Optional[str]:
    """Ce qui sépare `value` (espaces XML normalisés) d'un code de la liste
    lorsqu'elle n'en diffère que par son écriture ; None sinon."""
    core = value.strip()
    gaps = []
    if core not in codes:
        if core.upper() not in codes:
            return None
        gaps.append("les majuscules et les minuscules sont distinguées")
    if core != value:
        gaps.append("le code est accompagné d'une espace insécable ou d'un autre caractère d'espacement")
    return " et ".join(gaps) if gaps else None


def _code_violation(rule_id: str, text: str, codes: tuple, *, bt: str, field_name: str, xpath: str,
                    line: Optional[int], intitule: str, liste: str, porteur: str) -> RuleError:
    """Violation d'une règle de liste de codes : valeur lue, où, liste nommée par
    son usage. La liste n'est pas énumérée et aucun code n'est suggéré."""
    value = _normalize_space(text)
    values = {"intitule": intitule, "liste": liste, "porteur": porteur}
    gap = _writing_gap(value, codes) if value else None
    if not value:
        template = CII_CODE_LIST_EMPTY_TEMPLATE_ID
    elif gap:
        template = CII_CODE_LIST_WRITING_TEMPLATE_ID
        values.update(code=value.strip(), ecart=gap)
    else:
        template = CII_CODE_LIST_TEMPLATE_ID
        values["code"] = value
    # Valeur lue : telle qu'elle est écrite ; aucune pour un code vide ou fait d'espaces (comme BR-02, BR-04, BR-05).
    return _violation(rule_id, template=template, bt=bt, field_name=field_name, xpath=xpath, line=line,
                      values=values, received=text if value else None)


# BR-CL-01 — code de type de document (BT-3).

def _scope_br_cl_01(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.all_document_type_codes else _NOT_APPLICABLE


def check_br_cl_01(model: object) -> List[RuleError]:
    """BR-CL-01 (ligne 993), contexte ligne 992 : chaque code de type de document
    figure dans la liste recopiée (commentaire ci-dessus)."""
    invoice = _require_invoice(model)
    return [
        _code_violation("BR-CL-01", code.raw_text, CODE_LIST_BR_CL_01, bt="BT-3",
                        field_name="Code de type de la facture",
                        xpath=_path(code.location, _DOCUMENT + "/ram:TypeCode"), line=_line(code.location),
                        intitule="Le code de type", liste="codes de type de facture", porteur="de la facture")
        for code in invoice.all_document_type_codes if not _in_code_list(code.raw_text, CODE_LIST_BR_CL_01)]


# BR-CL-03 — attribut de devise d'un total de TVA.

def _vat_totals_with_currency(invoice: CiiInvoice) -> List[CiiAmount]:
    """ram:TaxTotalAmount[@currencyID], où qu'il soit (bloc de totaux d'en-tête ou de ligne)."""
    return [amount for amount in invoice.amounts
            if amount.element == "ram:TaxTotalAmount" and amount.currency_id is not None]


def _scope_br_cl_03(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if _vat_totals_with_currency(invoice) else _NOT_APPLICABLE


def _vat_total_holder(invoice: CiiInvoice, amount: CiiAmount) -> str:
    shown = _shown(amount.raw_text)
    value = f" ({shown})" if shown else ""
    if amount.parent_element == "ram:SpecifiedTradeSettlementLineMonetarySummation":
        line = _enclosing_line(invoice, amount.location)
        place = _line_label(line) if line is not None else "ligne de facture"
        return f"indiqué pour le total de TVA de la {place}{value}"
    return f"indiqué pour le montant total de TVA{value}"


def check_br_cl_03(model: object) -> List[RuleError]:
    """BR-CL-03 (ligne 996), contexte ligne 995 : l'attribut de devise de chaque
    total de TVA qui en porte un figure dans la liste recopiée."""
    invoice = _require_invoice(model)
    return [
        _code_violation("BR-CL-03", amount.currency_id, CODE_LIST_BR_CL_03, bt="",
                        field_name="Code de devise du montant de TVA",
                        xpath=_path(amount.location, "//ram:TaxTotalAmount") + "/@currencyID",
                        line=_line(amount.location), intitule="Le code de devise", liste="codes de devise",
                        porteur=_vat_total_holder(invoice, amount))
        for amount in _vat_totals_with_currency(invoice) if not _in_code_list(amount.currency_id, CODE_LIST_BR_CL_03)]


# BR-CL-04 — code de devise de la facture (BT-5).

def _scope_br_cl_04(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.all_invoice_currency_codes else _NOT_APPLICABLE


def check_br_cl_04(model: object) -> List[RuleError]:
    """BR-CL-04 (ligne 999), contexte ligne 998 : chaque code de devise de la
    facture figure dans la liste recopiée."""
    invoice = _require_invoice(model)
    return [
        _code_violation("BR-CL-04", code.raw_text, CODE_LIST_BR_CL_04, bt="BT-5",
                        field_name="Code de devise du document",
                        xpath=_path(code.location, _SETTLEMENT + "/ram:InvoiceCurrencyCode"), line=_line(code.location),
                        intitule="Le code de devise", liste="codes de devise", porteur="de la facture")
        for code in invoice.all_invoice_currency_codes if not _in_code_list(code.raw_text, CODE_LIST_BR_CL_04)]


# BR-CL-14 — code de pays. Termes métier : ceux que les assertions du fichier
# source rattachent à l'adresse — BT-40 (BR-09, ligne 90), BT-55 (BR-11, ligne
# 92), BT-69 (BR-20, ligne 165), BT-80 (BR-57, ligne 39) — pour la partie placée
# dans l'accord ou la livraison de l'EN-TÊTE, comme dans ces assertions. Tout
# autre code de pays (autre partie, même partie à un autre niveau, autre
# élément) est désigné par le nom de l'élément qui le porte ; aucun terme n'est
# publié.

_ADDRESS_HOLDERS = {
    ("ram:ApplicableHeaderTradeAgreement", "ram:SellerTradeParty"): ("l'adresse du vendeur", "BT-40"),
    ("ram:ApplicableHeaderTradeAgreement", "ram:BuyerTradeParty"): ("l'adresse de l'acheteur", "BT-55"),
    ("ram:ApplicableHeaderTradeAgreement", "ram:SellerTaxRepresentativeTradeParty"): (
        "l'adresse du représentant fiscal du vendeur", "BT-69"),
    ("ram:ApplicableHeaderTradeDelivery", "ram:ShipToTradeParty"): ("l'adresse de livraison", "BT-80"),
}


def _country_holder(code: CiiText) -> Tuple[str, str]:
    """(désignation de ce qui porte le code de pays, terme métier ou '')."""
    parents = _segments(code.location)[:-1]
    if len(parents) >= 2 and parents[-1] == "ram:PostalTradeAddress":
        known = _ADDRESS_HOLDERS.get(tuple(parents[-3:-1]))
        if known is not None:
            return known
        return f"l'adresse de l'élément « {_local(parents[-2])} »", ""
    parent = parents[-1] if parents else code.parent_element
    return f"l'élément « {_local(parent)} »", ""


def _scope_br_cl_14(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.country_ids else _NOT_APPLICABLE


def check_br_cl_14(model: object) -> List[RuleError]:
    """BR-CL-14 (ligne 1023), contexte ligne 1022 : chaque code de pays, où qu'il
    soit, figure dans la liste recopiée."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for code in invoice.country_ids:
        if _in_code_list(code.raw_text, CODE_LIST_BR_CL_14):
            continue
        holder, term = _country_holder(code)
        errors.append(_code_violation(
            "BR-CL-14", code.raw_text, CODE_LIST_BR_CL_14, bt=term, field_name="Code de pays",
            xpath=_path(code.location, "//ram:CountryID"), line=_line(code.location),
            intitule="Le code de pays", liste="codes de pays", porteur="indiqué pour " + holder))
    return errors


# BR-CL-16 — code du moyen de paiement (BT-81 : BR-49, ligne 154).

def _payment_means_codes(invoice: CiiInvoice) -> List[Tuple[int, CiiText]]:
    return [(rank, code) for rank, means in enumerate(invoice.payment_means, 1) for code in means.type_codes]


def _scope_br_cl_16(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if _payment_means_codes(invoice) else _NOT_APPLICABLE


def check_br_cl_16(model: object) -> List[RuleError]:
    """BR-CL-16 (ligne 1029), contexte ligne 1028 : le code de chaque moyen de
    paiement figure dans la liste recopiée."""
    invoice = _require_invoice(model)
    several = len(invoice.payment_means) > 1
    return [
        _code_violation("BR-CL-16", code.raw_text, CODE_LIST_BR_CL_16, bt="BT-81",
                        field_name="Code du moyen de paiement",
                        xpath=_path(code.location, "//ram:SpecifiedTradeSettlementPaymentMeans/ram:TypeCode"),
                        line=_line(code.location), intitule="Le code", liste="codes de moyen de paiement",
                        porteur=f"du moyen de paiement n° {rank}" if several else "du moyen de paiement")
        for rank, code in _payment_means_codes(invoice) if not _in_code_list(code.raw_text, CODE_LIST_BR_CL_16)]


# BR-CL-17 et BR-CL-18 — code de catégorie de TVA d'un élément de taxe.
# BR-CL-17 : ram:CategoryTradeTax (remise ou charge) ; BR-CL-18 :
# ram:ApplicableTradeTax (ventilation de la facture, TVA d'une ligne). Termes
# métier : BT-118 pour la ventilation de niveau document (BR-S-09, ligne 301),
# BT-151 pour la ligne (BR-CO-04, ligne 119), BT-95 ou BT-102 pour
# une remise ou une charge de niveau document selon son indicateur (BR-32,
# ligne 43 ; BR-37, ligne 52) ; aucun pour les autres emplacements.

def _category_codes(invoice: CiiInvoice, element: str) -> List[Tuple[CiiTradeTax, CiiText]]:
    return [(tax, code) for tax in invoice.trade_taxes if tax.element == element for code in tax.category_codes]


def _scope_br_cl_17(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if _category_codes(invoice, "ram:CategoryTradeTax") else _NOT_APPLICABLE


def _scope_br_cl_18(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if _category_codes(invoice, "ram:ApplicableTradeTax") else _NOT_APPLICABLE


def _allowance_charge_term(invoice: CiiInvoice, tax: CiiTradeTax) -> str:
    """BT-95 (remise) ou BT-102 (charge) pour une remise ou charge du règlement de
    la transaction dont l'indicateur est un booléen unique ; '' sinon."""
    rank = _rank(invoice.root_settlement_allowance_charges, tax.location, inside=True)
    if rank is None:
        return ""
    values = {_xs_boolean(text) for text in _indicator_texts(invoice.root_settlement_allowance_charges[rank - 1])}
    if values == {False}:
        return "BT-95"
    if values == {True}:
        return "BT-102"
    return ""


def check_br_cl_17(model: object) -> List[RuleError]:
    """BR-CL-17 (ligne 1032), contexte ligne 1031 : le code de catégorie de TVA de
    chaque remise ou charge figure dans la liste recopiée."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for tax, code in _category_codes(invoice, "ram:CategoryTradeTax"):
        if _in_code_list(code.raw_text, CODE_LIST_BR_CL_17):
            continue
        holder = _allowance_charge_holder(invoice, tax) or f"l'élément de taxe « {_local(tax.element)} »"
        errors.append(_code_violation(
            "BR-CL-17", code.raw_text, CODE_LIST_BR_CL_17, bt=_allowance_charge_term(invoice, tax),
            field_name="Code de catégorie de TVA",
            xpath=_path(code.location, "//ram:CategoryTradeTax/ram:CategoryCode"), line=_line(code.location, tax.location),
            intitule="Le code de catégorie de TVA", liste="codes de catégorie de TVA", porteur="indiqué pour " + holder))
    return errors


def _applicable_tax_holder(invoice: CiiInvoice, tax: CiiTradeTax) -> Tuple[str, str]:
    """(désignation de l'élément de taxe qui porte le code, terme métier ou '')."""
    if tax.parent_element == "ram:ApplicableHeaderTradeSettlement":
        rank = _rank(invoice.header_trade_taxes, tax.location)
        if rank is not None:
            return "la " + _breakdown_label(invoice, rank), "BT-118"
    elif tax.parent_element == "ram:SpecifiedLineTradeSettlement":
        line = _enclosing_line(invoice, tax.location)
        rank = _rank(line.trade_taxes, tax.location) if line is not None else None
        if rank is not None:
            several = f" (indication de TVA n° {rank})" if len(line.trade_taxes) > 1 else ""
            return "la " + _line_label(line) + several, "BT-151"
    return f"l'élément de taxe « {_local(tax.element)} »", ""


def check_br_cl_18(model: object) -> List[RuleError]:
    """BR-CL-18 (ligne 1035), contexte ligne 1034 : le code de catégorie de TVA de
    chaque ventilation de la facture et de chaque ligne figure dans la liste
    recopiée."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for tax, code in _category_codes(invoice, "ram:ApplicableTradeTax"):
        if _in_code_list(code.raw_text, CODE_LIST_BR_CL_18):
            continue
        holder, term = _applicable_tax_holder(invoice, tax)
        errors.append(_code_violation(
            "BR-CL-18", code.raw_text, CODE_LIST_BR_CL_18, bt=term, field_name="Code de catégorie de TVA",
            xpath=_path(code.location, "//ram:ApplicableTradeTax/ram:CategoryCode"), line=_line(code.location, tax.location),
            intitule="Le code de catégorie de TVA", liste="codes de catégorie de TVA", porteur="indiqué pour " + holder))
    return errors


# ============================================================
# Parties de la facture (lot 6), pattern « EN16931-CII-Model », contexte « /rsm:CrossIndustryInvoice »
# ============================================================
# Règle de contexte (ligne 81) : la racine du document — même règle que BR-02 à
# BR-05 (lot 1) ; aucune des huit règles qui la précèdent dans le pattern
# (lignes 25 à 59) ne peut désigner la racine. Les chemins partent de la racine
# et lisent CHAQUE élément qu'ils désignent (toutes les transactions, tous les
# accords commerciaux, toutes les parties : `seller_parties`, `buyer_parties`).
# Assertions (texte officiel) :
#   BR-06 (ligne 87) :
#     normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:Name) != ''
#   BR-07 (ligne 88) :
#     normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty/ram:Name) != ''
#   BR-08 (ligne 89) :
#     rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:PostalTradeAddress
#   BR-09 (ligne 90) :
#     normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:PostalTradeAddress/ram:CountryID) != ''
#   BR-10 (ligne 91) :
#     rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty/ram:PostalTradeAddress
#   BR-11 (ligne 92) :
#     normalize-space(rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty/ram:PostalTradeAddress/ram:CountryID) != ''
# Deux formes :
#   - normalize-space(<chemin>) != '' (BR-06, BR-07, BR-09, BR-11) : même
#     sémantique que BR-02 à BR-05 — aucun élément : '' (fausse) ; un élément :
#     sa valeur, espaces XML normalisés (vide, espaces XML seuls ou commentaire
#     seul : fausse ; une espace insécable est du contenu : vraie) ; plusieurs
#     éléments : erreur de type XPath 2.0 — NON ÉVALUABLE, jamais la première ;
#   - <chemin> (BR-08, BR-10) : valeur booléenne d'une séquence de nœuds — test
#     d'EXISTENCE : une adresse présente, même vide, la satisfait ; plusieurs
#     adresses aussi. Aucune erreur de type possible : toujours évaluée.
# Partie absente : le chemin ne désigne rien — les trois assertions de la partie
# sont fausses (nom, adresse et code de pays manquent tous trois).
# Schéma D16B (copie du dépôt, variante non couplée) : rsm:SupplyChainTradeTransaction
# 1..1 ; ram:ApplicableHeaderTradeAgreement 1..1 ; ram:SellerTradeParty et
# ram:BuyerTradeParty 0..1 ; ram:Name 0..1 (udt:TextType, xsd:string : peut être
# vide) ; ram:PostalTradeAddress 0..1 ; ram:CountryID 0..1 (qdt:CountryIDType,
# xsd:token : peut être vide). Chaque assertion reste donc violable par un
# document de structure correcte (partie, nom, adresse ou code absents ; nom ou
# code vides) : aucune n'est interceptée. Plusieurs nœuds ne se rencontrent
# qu'avec un modèle construit sans le schéma (NON ÉVALUABLE).
# Recouvrement : BR-CL-14 (lot 5) contrôle le CONTENU d'un code de pays présent
# (liste des codes de pays) ; BR-09 et BR-11 ne disent que son absence — un code
# vide est signalé par les deux règles, en deux phrases différentes.

_AGREEMENT = _ROOT + "/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement"


def _agreement_location(invoice: CiiInvoice) -> Optional[CiiLocation]:
    """Emplacement de l'accord commercial de niveau document s'il n'y en a qu'un."""
    locations = invoice.header_agreement_locations
    return locations[0] if len(locations) == 1 else None


def _only_location(items: list) -> Optional[CiiLocation]:
    """Emplacement de l'unique élément de la liste ; None s'il y en a zéro ou plusieurs."""
    return items[0].location if len(items) == 1 else None


def _party_names(parties: List[CiiParty]) -> List[CiiText]:
    return [name for party in parties for name in party.names]


def _party_addresses(parties: List[CiiParty]) -> List[CiiPostalAddress]:
    return [address for party in parties for address in party.postal_addresses]


def _party_country_ids(parties: List[CiiParty]) -> List[CiiText]:
    return [code for address in _party_addresses(parties) for code in address.country_ids]


def _seller_parties(invoice: CiiInvoice) -> List[CiiParty]:
    return invoice.seller_parties


def _buyer_parties(invoice: CiiInvoice) -> List[CiiParty]:
    return invoice.buyer_parties


def _scope_seller_name(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(_party_names(invoice.seller_parties))


def _scope_buyer_name(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(_party_names(invoice.buyer_parties))


def _scope_party_address(invoice: CiiInvoice) -> Scope:
    """BR-08, BR-10 : test d'existence, contexte la racine — toujours évaluée."""
    return _EVALUATED


def _scope_seller_country(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(_party_country_ids(invoice.seller_parties))


def _scope_buyer_country(invoice: CiiInvoice) -> Scope:
    return _single_node_scope(_party_country_ids(invoice.buyer_parties))


def _check_party_name(model: object, rule_id: str, bt: str, field_name: str, role: str,
                      parties_of: Callable[[CiiInvoice], List[CiiParty]]) -> List[RuleError]:
    """BR-06, BR-07 : normalize-space(…/<partie>/ram:Name) != ''."""
    invoice = _require_invoice(model)
    parties = parties_of(invoice)
    names = _party_names(parties)
    if _single_node_scope(names)[0] != SCOPE_EVALUATED:
        return []
    if names and not _blank(names[0].raw_text):
        return []
    location = names[0].location if names else None
    party = _only_location(parties)
    return [_violation(
        rule_id, bt=bt, field_name=field_name,
        xpath=_path(location, _path(party, _AGREEMENT + "/" + role) + "/ram:Name"),
        line=_line(location, party, _agreement_location(invoice), invoice.root_location),
    )]


def _check_party_address(model: object, rule_id: str, bt: str, field_name: str, role: str,
                         parties_of: Callable[[CiiInvoice], List[CiiParty]]) -> List[RuleError]:
    """BR-08, BR-10 : …/<partie>/ram:PostalTradeAddress existe (même vide)."""
    invoice = _require_invoice(model)
    parties = parties_of(invoice)
    if _party_addresses(parties):
        return []
    party = _only_location(parties)
    return [_violation(
        rule_id, bt=bt, field_name=field_name,
        xpath=_path(party, _AGREEMENT + "/" + role) + "/ram:PostalTradeAddress",
        line=_line(party, _agreement_location(invoice), invoice.root_location),
    )]


def _check_party_country(model: object, rule_id: str, bt: str, field_name: str, role: str,
                         parties_of: Callable[[CiiInvoice], List[CiiParty]]) -> List[RuleError]:
    """BR-09, BR-11 : normalize-space(…/<partie>/ram:PostalTradeAddress/ram:CountryID) != ''."""
    invoice = _require_invoice(model)
    parties = parties_of(invoice)
    codes = _party_country_ids(parties)
    if _single_node_scope(codes)[0] != SCOPE_EVALUATED:
        return []
    if codes and not _blank(codes[0].raw_text):
        return []
    location = codes[0].location if codes else None
    address, party = _only_location(_party_addresses(parties)), _only_location(parties)
    default = _path(address, _path(party, _AGREEMENT + "/" + role) + "/ram:PostalTradeAddress") + "/ram:CountryID"
    return [_violation(
        rule_id, bt=bt, field_name=field_name, xpath=_path(location, default),
        line=_line(location, address, party, _agreement_location(invoice), invoice.root_location),
    )]


def check_br_06(model: object) -> List[RuleError]:
    """BR-06 (ligne 87), contexte ligne 81 : le nom du vendeur (BT-27) n'est pas
    vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_party_name(model, "BR-06", "BT-27", "Nom du vendeur", "ram:SellerTradeParty", _seller_parties)


def check_br_07(model: object) -> List[RuleError]:
    """BR-07 (ligne 88), contexte ligne 81 : le nom de l'acheteur (BT-44) n'est pas
    vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_party_name(model, "BR-07", "BT-44", "Nom de l'acheteur", "ram:BuyerTradeParty", _buyer_parties)


def check_br_08(model: object) -> List[RuleError]:
    """BR-08 (ligne 89), contexte ligne 81 : le vendeur a une adresse postale
    (BG-5), même vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_party_address(model, "BR-08", "BG-5", "Adresse postale du vendeur", "ram:SellerTradeParty",
                                _seller_parties)


def check_br_09(model: object) -> List[RuleError]:
    """BR-09 (ligne 90), contexte ligne 81 : le code de pays de l'adresse du
    vendeur (BT-40) n'est pas vide (texte de l'assertion et portée :
    commentaires ci-dessus)."""
    return _check_party_country(model, "BR-09", "BT-40", "Code pays du vendeur", "ram:SellerTradeParty",
                                _seller_parties)


def check_br_10(model: object) -> List[RuleError]:
    """BR-10 (ligne 91), contexte ligne 81 : l'acheteur a une adresse postale
    (BG-8), même vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_party_address(model, "BR-10", "BG-8", "Adresse postale de l'acheteur", "ram:BuyerTradeParty",
                                _buyer_parties)


def check_br_11(model: object) -> List[RuleError]:
    """BR-11 (ligne 92), contexte ligne 81 : le code de pays de l'adresse de
    l'acheteur (BT-55) n'est pas vide (texte de l'assertion et portée :
    commentaires ci-dessus)."""
    return _check_party_country(model, "BR-11", "BT-55", "Code pays de l'acheteur", "ram:BuyerTradeParty",
                                _buyer_parties)


# ============================================================
# Ventilations de TVA de niveau document (lot 6), pattern « EN16931-CII-Model »
# ============================================================
# Règle de contexte ligne 333 (celle de BR-CO-17, lot 5) :
#   //ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax
# Assertions (texte officiel) :
#   BR-45 (ligne 334) : (ram:BasisAmount)
#   BR-46 (ligne 335) : (ram:CalculatedAmount)
#   BR-47 (ligne 336) : (.[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)
#   BR-48 (ligne 337) : (.[upper-case(ram:TypeCode) = 'VAT']/ram:RateApplicablePercent) or (.[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode = 'O')
# PREMIÈRE RÈGLE DU PATTERN — mêmes nœuds de contexte que BR-CO-17, par la même
# mécanique (`_br_co_17_nodes`, `_captured_by_category_rule`, lot 5) : une
# ventilation du règlement de la transaction de catégorie exactement « L », « M »
# ou « O » dont le régime, mis en majuscules, vaut « VAT » est captée par la
# règle de la ligne 191, 208 ou 278 ; BR-45 à BR-48 ne s'y appliquent pas. Sans
# ventilation, ou si toutes sont captées : NON APPLICABLE.
# Sémantique :
#   - BR-45, BR-46 : tests d'EXISTENCE — au moins une base imposable (BT-116), au
#     moins un montant de TVA (BT-117) dans la ventilation ; plusieurs : vraie
#     (aucune erreur de type) ;
#   - « .[upper-case(ram:TypeCode) = 'VAT'] » (BR-47, BR-48) : la ventilation
#     elle-même si son régime de taxe, mis en majuscules SANS retrait d'espaces,
#     vaut exactement « VAT » (« vat » : oui ; « VAT » entouré d'espaces : non —
#     BR-CO-17, elle, normalise les espaces) ; sans régime, upper-case(()) vaut ''
#     — la ventilation n'est pas retenue. Plusieurs régimes : erreur de type —
#     NON ÉVALUABLE (le schéma n'en admet qu'un) ;
#   - BR-47 : la ventilation retenue porte un code de catégorie (BT-118),
#     présent même vide (son contenu relève de BR-CL-18, lot 5). Régime autre
#     que la TVA, ou absent : violée ;
#   - BR-48 : la ventilation retenue porte un taux (BT-119), ou son code de
#     catégorie vaut « O » (comparaison générale, au caractère près : il suffit
#     qu'un code vaille « O »). Régime autre que la TVA, ou absent : violée.
#     Une ventilation de catégorie « O » au régime « VAT » (en majuscules) du
#     règlement de la transaction est captée par la règle de la ligne 278 : dans
#     un document de structure correcte, la seconde branche n'est jamais celle
#     qui satisfait l'assertion (elle est écrite à la lettre, pour un modèle
#     construit sans le schéma).
# Schéma D16B : ram:ApplicableTradeTax 0..n dans le règlement, qui n'existe que
# dans la transaction ; ram:BasisAmount et ram:CalculatedAmount 0..n ;
# ram:TypeCode, ram:CategoryCode et ram:RateApplicablePercent 0..1
# (udt:PercentType : un décimal — un taux vide est arrêté par le contrôle de
# structure). Chaque assertion reste violable (base, montant, régime, catégorie
# ou taux absents ; régime autre que « VAT ») : aucune n'est interceptée.
# Recouvrements : CII-DT-037 (lot 1) dit qu'un régime n'est pas écrit « VAT » ;
# BR-CO-17 et BR-S-09 (lot 5) contrôlent le calcul ; BR-CL-18 (lot 5) le contenu
# du code de catégorie. Ici, seule compte la présence des données.

def _vat_regime_upper(tax: CiiTradeTax) -> bool:
    """upper-case(ram:TypeCode) = 'VAT' (faux sans régime ; n'est appelé qu'après
    le contrôle de portée : un régime au plus)."""
    return len(tax.type_codes) == 1 and tax.type_codes[0].raw_text.upper() == "VAT"


def _breakdown_designation(invoice: CiiInvoice, rank: int, tax: CiiTradeTax) -> str:
    """« ventilation de TVA n° 2 (catégorie « S », taux de 20 %) » : la ventilation,
    suivie de sa catégorie et de son taux, lorsque chacun figure une fois et
    n'est pas vide. Une catégorie entourée d'espaces XML est citée sans eux, et
    cela est dit (« catégorie « O » accompagnée d'espaces ») : BR-48 et la
    capture par une règle antérieure la comparent au caractère près."""
    details = []
    if len(tax.category_codes) == 1 and not _blank(tax.category_codes[0].raw_text):
        code = tax.category_codes[0].raw_text
        details.append(f"catégorie « {_shown(code)} »" + (" accompagnée d'espaces" if code != _shown(code) else ""))
    if len(tax.rate_applicable_percents) == 1 and not _blank(tax.rate_applicable_percents[0].raw_text):
        details.append(f"taux de {_shown(tax.rate_applicable_percents[0].raw_text)} %")
    label = _breakdown_label(invoice, rank)
    return label + (" (" + ", ".join(details) + ")" if details else "")


def _breakdown_place(tax: CiiTradeTax, element: str, nodes: list) -> dict:
    """Emplacement publié : la donnée si elle figure une fois, sinon l'endroit où
    l'ajouter dans la ventilation."""
    location = nodes[0].location if len(nodes) == 1 else None
    base = _path(tax.location, _SETTLEMENT + "/ram:ApplicableTradeTax")
    return dict(xpath=_path(location, base + "/" + element), line=_line(location, tax.location))


def _regime_read(tax: CiiTradeTax) -> Optional[str]:
    """Régime de taxe lu, tel qu'il est écrit (cité dans les champs techniques, comme
    pour CII-DT-037 : ses espaces éventuels comptent ici) ; None s'il est absent ou vide."""
    if len(tax.type_codes) != 1 or _blank(tax.type_codes[0].raw_text):
        return None
    return tax.type_codes[0].raw_text


def _scope_breakdown_presence(invoice: CiiInvoice) -> Scope:
    """BR-45, BR-46 : tests d'existence — évaluées dès qu'une ventilation est un nœud de contexte."""
    return _EVALUATED if _br_co_17_nodes(invoice) else _NOT_APPLICABLE


def _scope_breakdown_regime(invoice: CiiInvoice) -> Scope:
    """BR-47, BR-48 : upper-case n'admet qu'un régime par ventilation."""
    nodes = _br_co_17_nodes(invoice)
    if not nodes:
        return _NOT_APPLICABLE
    if any(len(tax.type_codes) > 1 for _rank, tax in nodes):
        return _MULTIPLE_VALUES
    return _EVALUATED


def check_br_45(model: object) -> List[RuleError]:
    """BR-45 (ligne 334), contexte ligne 333 : chaque ventilation de TVA de niveau
    document que ne capte aucune règle antérieure porte une base imposable
    (BT-116) (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_breakdown_presence(invoice)[0] != SCOPE_EVALUATED:
        return []
    return [_violation(
        "BR-45", bt="BT-116", field_name="Base imposable de la ventilation de TVA",
        values={"occurrence": _breakdown_designation(invoice, rank, tax)},
        **_breakdown_place(tax, "ram:BasisAmount", tax.basis_amounts))
        for rank, tax in _br_co_17_nodes(invoice) if not tax.basis_amounts]


def check_br_46(model: object) -> List[RuleError]:
    """BR-46 (ligne 335), contexte ligne 333 : chaque ventilation de TVA de niveau
    document que ne capte aucune règle antérieure porte un montant de TVA
    (BT-117) (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_breakdown_presence(invoice)[0] != SCOPE_EVALUATED:
        return []
    return [_violation(
        "BR-46", bt="BT-117", field_name="Montant de TVA de la ventilation",
        values={"occurrence": _breakdown_designation(invoice, rank, tax)},
        **_breakdown_place(tax, "ram:CalculatedAmount", tax.calculated_amounts))
        for rank, tax in _br_co_17_nodes(invoice) if not tax.calculated_amounts]


def check_br_47(model: object) -> List[RuleError]:
    """BR-47 (ligne 336), contexte ligne 333 : chaque ventilation de TVA de niveau
    document que ne capte aucune règle antérieure est rattachée au régime de la
    TVA et porte un code de catégorie (BT-118) (texte de l'assertion et portée :
    commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_breakdown_regime(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, tax in _br_co_17_nodes(invoice):
        if not _vat_regime_upper(tax):
            variant, received = "regime", _regime_read(tax)
        elif tax.category_codes:
            continue
        else:
            variant, received = "absent", None
        errors.append(_violation(
            "BR-47", bt="BT-118", field_name="Code de catégorie de TVA de la ventilation", variant=variant,
            values={"occurrence": _breakdown_designation(invoice, rank, tax)}, received=received,
            **_breakdown_place(tax, "ram:CategoryCode", tax.category_codes)))
    return errors


def check_br_48(model: object) -> List[RuleError]:
    """BR-48 (ligne 337), contexte ligne 333 : chaque ventilation de TVA de niveau
    document que ne capte aucune règle antérieure est rattachée au régime de la
    TVA et porte un taux (BT-119), sauf si sa catégorie est « O » (texte de
    l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_breakdown_regime(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, tax in _br_co_17_nodes(invoice):
        if not _vat_regime_upper(tax):
            variant, received = "regime", _regime_read(tax)
        elif tax.rate_applicable_percents or any(code.raw_text == "O" for code in tax.category_codes):
            continue
        else:
            variant, received = "sans_taux", None
        errors.append(_violation(
            "BR-48", bt="BT-119", field_name="Taux de TVA de la ventilation", variant=variant,
            values={"occurrence": _breakdown_designation(invoice, rank, tax)}, received=received,
            **_breakdown_place(tax, "ram:RateApplicablePercent", tax.rate_applicable_percents)))
    return errors


# ============================================================
# Lignes de la facture, TVA au taux normal (lot 7), pattern « EN16931-CII-Model »
# ============================================================
# Assertions (texte officiel), dans l'ordre du fichier source :
#   BR-16 (ligne 93), contexte « /rsm:CrossIndustryInvoice » (ligne 81) :
#     //ram:IncludedSupplyChainTradeLineItem
#   BR-S-01 (ligne 97), même contexte :
#     ((count(//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])
#       + count(//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])) >=2
#      or not (//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S']))
#     and ((count(//ram:CategoryTradeTax[ram:CategoryCode='S'])
#       + count(//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax[ram:CategoryCode='S'])) >=2
#      or not (//ram:CategoryTradeTax[ram:CategoryCode='S']))
#   Règle de contexte « //ram:IncludedSupplyChainTradeLineItem » (ligne 109) :
#     BR-21 (ligne 110) : normalize-space(ram:AssociatedDocumentLineDocument/ram:LineID) != ''
#     BR-22 (ligne 111) : (ram:SpecifiedLineTradeDelivery/ram:BilledQuantity)
#     BR-23 (ligne 112) : (ram:SpecifiedLineTradeDelivery/ram:BilledQuantity/@unitCode)
#     BR-24 (ligne 113) : (ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount)
#     BR-25 (ligne 114) : normalize-space(ram:SpecifiedTradeProduct/ram:Name) != ''
#     BR-26 (ligne 115) : (ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount)
#     BR-CO-18 (ligne 120) : //rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax
#   Règle de contexte (ligne 304) :
#     //rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem/ram:SpecifiedLineTradeSettlement
#       /ram:ApplicableTradeTax[ram:CategoryCode = 'S'][upper-case(ram:TypeCode) = 'VAT']
#     BR-S-02 (ligne 305) :
#       /rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty
#         /ram:SpecifiedTaxRegistration/ram:ID[@schemeID = ('VA', 'FC')]
#       or /rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement
#         /ram:SellerTaxRepresentativeTradeParty/ram:SpecifiedTaxRegistration/ram:ID[@schemeID = 'VA']
# PREMIÈRE RÈGLE DU PATTERN :
#   - la racine (BR-16, BR-S-01) : aucune des huit règles qui précèdent la ligne
#     81 ne peut la désigner (lot 1) ;
#   - la ligne de facture (ligne 109) : les règles des lignes 25 à 81 visent
#     d'autres éléments (classification d'article, document joint, carte de
#     paiement, compte du bénéficiaire, livraison de niveau document,
#     indicateur d'une remise ou charge de niveau document, bloc de totaux,
#     racine) : aucune ne capte une ram:IncludedSupplyChainTradeLineItem ;
#   - l'indication de TVA d'une ligne (ligne 304) : sept règles placées avant ont
#     le même chemin, filtré par une autre catégorie — lignes 187 (« AE »), 196
#     (« L »), 213 (« M »), 238 (« E »), 255 (« G »), 274 (« K ») et 295 (« O »),
#     chacune avec [upper-case(ram:TypeCode) = 'VAT']. Une indication de TVA de
#     catégorie « S » n'est captée par l'une d'elles que si elle porte AUSSI l'un
#     de ces codes (comparaison générale) : le schéma n'admet qu'un code de
#     catégorie, ce cas ne se rencontre qu'avec un modèle construit sans le
#     schéma. Les autres règles placées avant visent d'autres éléments.
# Sémantique :
#   - BR-16 : existence d'au moins une ligne de facture, où qu'elle soit ;
#   - BR-22, BR-23, BR-24, BR-26 : tests d'EXISTENCE dans chaque ligne — un
#     élément présent, même vide, les satisfait ; plusieurs aussi (aucune erreur
#     de type). BR-23 ne lit pas la valeur de l'attribut unitCode : présent, même
#     vide, il satisfait la règle ; sans quantité, il n'existe pas non plus ;
#   - BR-21, BR-25 : normalize-space(<chemin>) != '' — mêmes règles qu'au lot 1
#     (aucun élément ou contenu fait d'espaces XML : violée ; espace insécable :
#     du contenu ; valeur entière lue malgré un commentaire ; plusieurs éléments
#     dans une même ligne : erreur de type XPath 2.0, règle NON ÉVALUABLE pour le
#     document, jamais la première valeur) ;
#   - BR-CO-18 : l'existence d'une ventilation de TVA de niveau document, dont le
#     règlement est enfant d'une transaction (où qu'elle soit) ;
#   - BR-S-01 : À LA LETTRE, deux décomptes sans aucun filtre de régime de taxe :
#     L (indications de TVA de ligne de catégorie « S », où qu'elles soient), C
#     (catégories de TVA d'une remise ou d'une charge — de niveau document, de
#     ligne ou d'un prix — de catégorie « S ») et H (ventilations de niveau
#     document de catégorie « S »). La règle est violée si L + H < 2 alors que L
#     > 0, ou si C + H < 2 alors que C > 0 : c'est-à-dire si H = 0 et L = 1, ou si
#     H = 0 et C = 1. Deux indications de ligne de catégorie « S » sans
#     ventilation « S » satisfont donc l'assertion : la règle la suit, sans rien
#     y ajouter (fait déclaré) ;
#   - BR-S-02 : le test ne lit rien de la ligne. Il cherche, au chemin absolu,
#     un identifiant fiscal du vendeur déclaré avec le code de schéma « VA » ou
#     « FC », ou un identifiant du représentant fiscal déclaré avec « VA » ; un
#     identifiant présent, même vide, suffit. Le code de schéma est comparé au
#     caractère près (« vat » ou « VA » suivi d'une espace ne conviennent pas).
#     Le contexte retient l'indication de TVA de ligne dont un code de catégorie
#     vaut exactement « S » et dont le régime, mis en majuscules SANS retrait
#     d'espaces, vaut « VAT » ; sans régime, upper-case(()) vaut '' — elle n'est
#     pas retenue ; plusieurs régimes (impossible après le schéma) : erreur de
#     type, NON ÉVALUABLE. Seules les lignes enfants d'une transaction comptent.
# CHOIX DE RESTITUTION DÉCLARÉ (BR-CO-18, BR-S-02) — l'assertion est évaluée une
# fois par nœud de contexte (chaque ligne de facture, chaque indication de TVA
# retenue), mais son test ne dépend pas de ce nœud : il donne le même résultat
# pour tous. La règle publie UNE violation par document (la même phrase, répétée
# ligne par ligne, n'apporterait rien) ; BR-S-02 cite les lignes concernées. La
# portée, elle, ne change pas : NON APPLICABLE sans aucun nœud de contexte.
# Schéma D16B (copie du dépôt, variante non couplée) : ligne de facture 0..n,
# seulement dans la transaction ; ram:AssociatedDocumentLineDocument 1..1 et
# ram:LineID 0..1 (udt:IDType : xsd:token, peut être vide) ;
# ram:SpecifiedLineTradeDelivery 0..1, ram:BilledQuantity 0..1, attribut unitCode
# facultatif ; ram:SpecifiedLineTradeSettlement 1..1,
# ram:SpecifiedTradeSettlementLineMonetarySummation 0..1, ram:LineTotalAmount
# 0..n ; ram:SpecifiedTradeProduct 0..1 et ram:Name 0..n (udt:TextType) ;
# ram:SpecifiedLineTradeAgreement 0..1, ram:NetPriceProductTradePrice 0..1 (son
# ram:ChargeAmount est 1..n : un prix net sans montant est arrêté par le contrôle
# de structure, pas l'absence du prix net) ; ventilations de TVA 0..n ;
# ram:SpecifiedTaxRegistration 0..n, ram:ID 0..1, attribut schemeID facultatif.
# Chaque assertion reste donc violable par un document de structure correcte :
# AUCUNE n'est interceptée. Un nom d'article répété dans une même ligne est
# admis par le schéma : BR-25 peut être NON ÉVALUABLE sur un document lu.
# Recouvrements : BR-CO-10 (lot 4) additionne les montants nets de ligne ; BR-45
# à BR-48 (lot 6) contrôlent les données d'une ventilation, BR-CL-18 (lot 5) son
# code de catégorie. Ici, seules comptent la présence des données de chaque ligne,
# l'existence d'une ventilation et les deux conditions de la TVA au taux normal.

_LINE_ITEM = _ROOT + "/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem"
_STANDARD_RATE = "S"
_LINE_TAX_CAPTURING_CATEGORIES = ("AE", "L", "M", "E", "G", "K", "O")   # lignes 187, 196, 213, 238, 255, 274, 295
_SELLER_SCHEMES = ("VA", "FC")
_REPRESENTATIVE_SCHEMES = ("VA",)
_LISTED_LINES = 10            # au-delà, les lignes concernées sont comptées, la première est citée


def _line_path(line: CiiLineItem, relative: str) -> str:
    """Chemin publié d'une donnée de la ligne (celui de la ligne, suivi du chemin relatif de l'assertion)."""
    return _path(line.location, "//ram:IncludedSupplyChainTradeLineItem") + "/" + relative


def _line_text_violation(rule_id: str, line: CiiLineItem, nodes: List[CiiText], *, bt: str, field_name: str,
                         relative: str) -> RuleError:
    """Violation d'une règle « normalize-space(<chemin>) != '' » sur une ligne : l'élément s'il figure (vide),
    sinon l'endroit où l'ajouter."""
    location = nodes[0].location if nodes else None
    return _violation(rule_id, bt=bt, field_name=field_name,
                      xpath=_path(location, _line_path(line, relative)), line=_line(location, line.location),
                      values={"ligne": _line_label(line)})


def _line_absence_violation(rule_id: str, line: CiiLineItem, *, bt: str, field_name: str, relative: str,
                            variant: Optional[str] = None, location: Optional[CiiLocation] = None) -> RuleError:
    """Violation d'un test d'existence sur une ligne : emplacement de la donnée manquante, ligne XML de la ligne
    de facture (ou de `location`, l'élément présent qui la porte)."""
    return _violation(rule_id, bt=bt, field_name=field_name, xpath=_line_path(line, relative),
                      line=_line(location, line.location), variant=variant, values={"ligne": _line_label(line)})


def _scope_lines(invoice: CiiInvoice) -> Scope:
    """BR-22, BR-23, BR-24, BR-26, BR-CO-18 : évaluées dès qu'une ligne de facture existe."""
    return _EVALUATED if invoice.line_items else _NOT_APPLICABLE


def _scope_line_nodes(invoice: CiiInvoice, nodes_of: Callable[[CiiLineItem], list]) -> Scope:
    """BR-21, BR-25 : normalize-space n'admet qu'un nœud par ligne (erreur de type sinon)."""
    if not invoice.line_items:
        return _NOT_APPLICABLE
    if any(len(nodes_of(line)) > 1 for line in invoice.line_items):
        return _MULTIPLE_VALUES
    return _EVALUATED


def _line_ids_of(line: CiiLineItem) -> List[CiiText]:
    return line.line_ids


def _product_names_of(line: CiiLineItem) -> List[CiiText]:
    return line.product_names


def _scope_br_21(invoice: CiiInvoice) -> Scope:
    return _scope_line_nodes(invoice, _line_ids_of)


def _scope_br_25(invoice: CiiInvoice) -> Scope:
    return _scope_line_nodes(invoice, _product_names_of)


def _scope_root(invoice: CiiInvoice) -> Scope:
    """BR-16, BR-S-01 : contexte la racine, tests d'existence et de dénombrement — toujours évaluées."""
    return _EVALUATED


# ------------------------------------------------------------
# BR-16 — au moins une ligne de facture
# ------------------------------------------------------------

def check_br_16(model: object) -> List[RuleError]:
    """BR-16 (ligne 93), contexte ligne 81 : la facture comporte au moins une ligne
    (BG-25), où qu'elle soit (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if invoice.line_items:
        return []
    transactions = invoice.transaction_locations
    holder = transactions[0] if len(transactions) == 1 else None
    return [_violation(
        "BR-16", bt="BG-25", field_name="Lignes de la facture",
        xpath=_path(holder, _ROOT + "/rsm:SupplyChainTradeTransaction") + "/ram:IncludedSupplyChainTradeLineItem",
        line=_line(holder, invoice.root_location),
    )]


# ------------------------------------------------------------
# BR-21 à BR-26 — données de chaque ligne de facture
# ------------------------------------------------------------

def check_br_21(model: object) -> List[RuleError]:
    """BR-21 (ligne 110), contexte ligne 109 : chaque ligne de facture porte un
    identifiant (BT-126) non vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_21(invoice)[0] != SCOPE_EVALUATED:
        return []
    return [_line_text_violation("BR-21", line, line.line_ids, bt="BT-126", field_name="Identifiant de ligne",
                                 relative="ram:AssociatedDocumentLineDocument/ram:LineID")
            for line in invoice.line_items if not line.line_ids or _blank(line.line_ids[0].raw_text)]


def check_br_22(model: object) -> List[RuleError]:
    """BR-22 (ligne 111), contexte ligne 109 : chaque ligne de facture porte une
    quantité facturée (BT-129), présente même vide (texte et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    return [_line_absence_violation("BR-22", line, bt="BT-129", field_name="Quantité facturée",
                                    relative="ram:SpecifiedLineTradeDelivery/ram:BilledQuantity", variant="facture")
            for line in invoice.line_items if not line.billed_quantities]


def check_br_23(model: object) -> List[RuleError]:
    """BR-23 (ligne 112), contexte ligne 109 : la quantité facturée de chaque ligne
    porte l'attribut unitCode (BT-130), présent même vide ; sans quantité, l'attribut
    n'existe pas (texte et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    errors: List[RuleError] = []
    for line in invoice.line_items:
        quantities = line.billed_quantities
        if any(quantity.unit_code is not None for quantity in quantities):
            continue
        errors.append(_line_absence_violation(
            "BR-23", line, bt="BT-130", field_name="Unité de mesure de la quantité facturée",
            relative="ram:SpecifiedLineTradeDelivery/ram:BilledQuantity/@unitCode",
            variant="absente" if quantities else "operande",
            # Quantité présente (une seule) : sa propre ligne XML ; sinon celle de la ligne de facture.
            location=quantities[0].location if len(quantities) == 1 else None))
    return errors


def check_br_24(model: object) -> List[RuleError]:
    """BR-24 (ligne 113), contexte ligne 109 : chaque ligne de facture porte un
    montant net (BT-131) dans le bloc de totaux de son règlement (texte et portée :
    commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    return [_line_absence_violation(
        "BR-24", line, bt="BT-131", field_name="Montant net de ligne",
        relative="ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount")
        for line in invoice.line_items if not line.line_total_amounts]


def check_br_25(model: object) -> List[RuleError]:
    """BR-25 (ligne 114), contexte ligne 109 : chaque ligne de facture porte le nom
    de l'article (BT-153), non vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_25(invoice)[0] != SCOPE_EVALUATED:
        return []
    return [_line_text_violation("BR-25", line, line.product_names, bt="BT-153", field_name="Nom de l'article",
                                 relative="ram:SpecifiedTradeProduct/ram:Name")
            for line in invoice.line_items if not line.product_names or _blank(line.product_names[0].raw_text)]


def check_br_26(model: object) -> List[RuleError]:
    """BR-26 (ligne 115), contexte ligne 109 : chaque ligne de facture porte le prix
    net de l'article (BT-146) (texte et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    return [_line_absence_violation(
        "BR-26", line, bt="BT-146", field_name="Prix net unitaire de l'article",
        relative="ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount")
        for line in invoice.line_items if not any(price.charge_amounts for price in line.net_prices)]


# ------------------------------------------------------------
# BR-CO-18 — au moins une ventilation de TVA
# ------------------------------------------------------------

def _transaction_breakdowns(invoice: CiiInvoice) -> List[CiiTradeTax]:
    """//rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax : les
    ventilations dont le règlement est enfant d'une transaction (sans emplacement connu, le règlement est
    tenu pour celui de la transaction, seul emplacement que le schéma admet)."""
    return [tax for tax in invoice.header_trade_taxes
            if not _segments(tax.location) or _segments(tax.location)[-3:-1] == _TRANSACTION_SETTLEMENT]


def check_br_co_18(model: object) -> List[RuleError]:
    """BR-CO-18 (ligne 120), contexte ligne 109 : la facture porte au moins une
    ventilation de TVA (BG-23). Une seule violation par document (choix de
    restitution déclaré ci-dessus) ; sans ligne de facture, la règle est sans objet."""
    invoice = _require_invoice(model)
    if not invoice.line_items or _transaction_breakdowns(invoice):
        return []
    settlements = invoice.header_settlement_locations
    holder = settlements[0] if len(settlements) == 1 else None
    return [_violation(
        "BR-CO-18", bt="BG-23", field_name="Ventilation de TVA",
        xpath=_path(holder, _SETTLEMENT) + "/ram:ApplicableTradeTax",
        line=_line(holder, invoice.root_location),
    )]


# ------------------------------------------------------------
# BR-S-01 — catégorie « S » d'une ligne, d'une remise ou d'une charge : ventilation « S »
# ------------------------------------------------------------

def _standard_rated(taxes: List[CiiTradeTax]) -> List[CiiTradeTax]:
    """[ram:CategoryCode='S'] : comparaison générale, au caractère près (il suffit qu'un code vaille « S »)."""
    return [tax for tax in taxes if any(code.raw_text == _STANDARD_RATE for code in tax.category_codes)]


def _standard_rated_counts(invoice: CiiInvoice) -> Tuple[List[CiiTradeTax], List[CiiTradeTax], List[CiiTradeTax]]:
    """(L, C, H) de BR-S-01 : indications de TVA de ligne, catégories de remise ou de charge, ventilations de
    niveau document — chacune de catégorie « S », où qu'elle soit, sans filtre de régime."""
    line_taxes = [tax for tax in invoice.trade_taxes
                  if tax.element == "ram:ApplicableTradeTax" and tax.parent_element == "ram:SpecifiedLineTradeSettlement"]
    category_taxes = [tax for tax in invoice.trade_taxes if tax.element == "ram:CategoryTradeTax"]
    header_taxes = [tax for tax in invoice.trade_taxes
                    if tax.element == "ram:ApplicableTradeTax" and tax.parent_element == "ram:ApplicableHeaderTradeSettlement"]
    return _standard_rated(line_taxes), _standard_rated(category_taxes), _standard_rated(header_taxes)


def _standard_rated_origin(invoice: CiiInvoice, tax: CiiTradeTax) -> str:
    """Désignation de l'élément qui déclare la catégorie « S » : la ligne de facture, ou la remise ou charge
    (de niveau document, d'une ligne, d'un prix)."""
    line = _enclosing_line(invoice, tax.location)
    if tax.element == "ram:ApplicableTradeTax":
        return "la " + _line_label(line) if line is not None else "une ligne de facture"
    holder = _allowance_charge_holder(invoice, tax)
    if holder is not None:
        return holder
    return f"une remise ou charge du prix de la {_line_label(line)}" if line is not None else "une remise ou charge"


def _capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


def check_br_s_01(model: object) -> List[RuleError]:
    """BR-S-01 (ligne 97), contexte ligne 81 : à la lettre, (L + H >= 2 ou L = 0) et
    (C + H >= 2 ou C = 0) — une indication de ligne, ou une catégorie de remise ou de
    charge, de catégorie « S » appelle une ventilation de catégorie « S » (texte et
    décomptes : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    lines, categories, breakdowns = _standard_rated_counts(invoice)
    first = len(lines) + len(breakdowns) >= 2 or not lines
    second = len(categories) + len(breakdowns) >= 2 or not categories
    if first and second:
        return []
    # Assertion fausse : aucune ventilation « S » (H = 0), et l'un des décomptes vaut exactement 1.
    origins = ([] if first else lines) + ([] if second else categories)
    names = [_standard_rated_origin(invoice, tax) for tax in origins]
    settlements = invoice.header_settlement_locations
    holder = settlements[0] if len(settlements) == 1 else None
    return [_violation(
        "BR-S-01", bt="BT-118", field_name="Ventilation de TVA de catégorie S",
        xpath=_path(holder, _SETTLEMENT) + "/ram:ApplicableTradeTax",
        line=_line(holder, invoice.root_location), received=_STANDARD_RATE,
        variant="origine" if len(names) == 1 else "origines",
        values={"origine": _capitalized(" et ".join(names))},
    )]


# ------------------------------------------------------------
# BR-S-02 — ligne au taux normal : identifiant fiscal du vendeur
# ------------------------------------------------------------

def _line_under_transaction(line: CiiLineItem) -> bool:
    """//rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem : ligne enfant d'une transaction
    (sans emplacement connu, elle y est tenue : seul emplacement que le schéma admet)."""
    segments = _segments(line.location)
    return not segments or segments[-2:-1] == ("rsm:SupplyChainTradeTransaction",)


def _br_s_02_candidates(invoice: CiiInvoice) -> List[Tuple[CiiLineItem, CiiTradeTax]]:
    """Indications de TVA des lignes enfants d'une transaction dont un code de catégorie vaut « S »."""
    return [(line, tax) for line in invoice.line_items if _line_under_transaction(line)
            for tax in _standard_rated(line.trade_taxes)]


def _captured_line_tax(tax: CiiTradeTax) -> bool:
    """L'indication de TVA est le contexte d'une règle placée avant la ligne 304 (lignes 187 à 295) : régime
    « VAT » une fois mis en majuscules, et un code de catégorie « AE », « L », « M », « E », « G », « K » ou « O »."""
    return _vat_regime_upper(tax) and any(code.raw_text in _LINE_TAX_CAPTURING_CATEGORIES for code in tax.category_codes)


def _br_s_02_nodes(invoice: CiiInvoice) -> List[Tuple[CiiLineItem, CiiTradeTax]]:
    """Nœuds de contexte de BR-S-02 : (ligne, indication de TVA) — catégorie « S », régime « VAT » une fois mis
    en majuscules, non captée par une règle antérieure. N'est appelé qu'après le contrôle de portée."""
    return [(line, tax) for line, tax in _br_s_02_candidates(invoice)
            if _vat_regime_upper(tax) and not _captured_line_tax(tax)]


def _scope_br_s_02(invoice: CiiInvoice) -> Scope:
    candidates = _br_s_02_candidates(invoice)
    if any(len(tax.type_codes) > 1 for _line, tax in candidates):
        return _MULTIPLE_VALUES                      # upper-case n'admet qu'un régime : erreur de type
    return _EVALUATED if _br_s_02_nodes(invoice) else _NOT_APPLICABLE


def _registered_ids(parties: List[CiiParty]) -> List[CiiText]:
    return [identifier for party in parties for registration in party.tax_registrations
            for identifier in registration.ids]


def _concerned_lines(lines: List[CiiLineItem]) -> str:
    """« La ligne de facture n° 2 relève » ; « Les lignes de facture n° 1, 2 et 4 relèvent » ; au-delà de dix
    lignes, leur nombre et la première."""
    if len(lines) == 1:
        return f"La {_line_label(lines[0])} relève"
    if len(lines) <= _LISTED_LINES:
        ranks = [str(line.position) for line in lines]
        return f"Les lignes de facture n° {', '.join(ranks[:-1])} et {ranks[-1]} relèvent"
    return f"Les {len(lines)} lignes de facture concernées, dont la première est la n° {lines[0].position}, relèvent"


def _scheme_reading(seller_ids: List[CiiText], representative_ids: List[CiiText]) -> str:
    """Pour le vendeur, puis pour son représentant fiscal : codes de schéma lus, tels qu'ils sont écrits (sans
    doublon), puis le nombre d'identifiants qui n'en portent pas (attribut absent ou vide)."""
    parts = []
    for identifiers, holder in ((seller_ids, "le vendeur"), (representative_ids, "son représentant fiscal")):
        codes: List[str] = []
        without = 0
        for identifier in identifiers:
            scheme = identifier.attribute("schemeID")
            if scheme is None or _blank(scheme):
                without += 1
            elif scheme not in codes:
                codes.append(scheme)
        if codes:
            parts.append(("code lu" if len(codes) == 1 else "codes lus") + f" pour {holder} : " + _quoted(codes))
        if without:
            parts.append(("un identifiant" if without == 1 else f"{without} identifiants")
                         + f" sans code de schéma pour {holder}")
    return " ; ".join(parts)


def check_br_s_02(model: object) -> List[RuleError]:
    """BR-S-02 (ligne 305), contexte ligne 304 : une ligne de facture de catégorie
    « S » au régime de la TVA appelle un identifiant de TVA (« VA ») ou fiscal
    (« FC ») du vendeur, ou un identifiant de TVA (« VA ») de son représentant
    fiscal. Une seule violation par document, qui cite les lignes concernées (choix
    de restitution déclaré ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_s_02(invoice)[0] != SCOPE_EVALUATED:
        return []
    seller_ids = _registered_ids(invoice.seller_parties)
    representative_ids = _registered_ids(invoice.seller_tax_representative_parties)
    if (any(identifier.attribute("schemeID") in _SELLER_SCHEMES for identifier in seller_ids)
            or any(identifier.attribute("schemeID") in _REPRESENTATIVE_SCHEMES for identifier in representative_ids)):
        return []
    lines: List[CiiLineItem] = []
    for line, _tax in _br_s_02_nodes(invoice):
        if not any(line is other for other in lines):
            lines.append(line)
    identifiers = seller_ids + representative_ids
    values = {"concernees": _concerned_lines(lines)}
    if identifiers:
        variant = "schema"
        values["lecture"] = _scheme_reading(seller_ids, representative_ids)
    else:
        variant = "absent"
    # Valeur reçue : les codes de schéma lus, tels qu'ils sont écrits ; aucun s'il n'y en a pas.
    schemes = [identifier.attribute("schemeID") for identifier in identifiers]
    received = ", ".join(scheme for scheme in schemes if scheme is not None and not _blank(scheme)) or None
    seller = _only_location(invoice.seller_parties)
    return [_violation(
        "BR-S-02", bt="BT-31", field_name="Identifiant de TVA du vendeur",
        xpath=_path(seller, _AGREEMENT + "/ram:SellerTradeParty") + "/ram:SpecifiedTaxRegistration/ram:ID",
        line=_line(seller, _agreement_location(invoice), invoice.root_location),
        variant=variant, values=values, received=received,
    )]


# ============================================================
# Remises et charges de niveau document, moyens de paiement, base au taux normal
# (lot 8), pattern « EN16931-CII-Model »
# ============================================================
# Assertions (texte officiel), dans l'ordre d'exécution du lot :
#   Règle de contexte (ligne 41) :
#     //ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge/ram:ChargeIndicator[udt:Indicator='false']
#     BR-31 (ligne 42) : (../ram:ActualAmount)
#     BR-32 (ligne 43) : (../ram:CategoryTradeTax[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)
#     BR-33 (ligne 44) : (../ram:Reason) or (../ram:ReasonCode)
#   Règle de contexte (ligne 50) :
#     //ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge/ram:ChargeIndicator[udt:Indicator='true']
#     BR-36 (ligne 51) : (../ram:ActualAmount)
#     BR-37 (ligne 52) : (../ram:CategoryTradeTax[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode)
#     BR-38 (ligne 53) : (../ram:Reason) or (../ram:ReasonCode)
#   Règle de contexte (ligne 153) : //ram:SpecifiedTradeSettlementPaymentMeans
#     BR-49 (ligne 154) : (ram:TypeCode)
#   Règle de contexte (ligne 34) :
#     //ram:SpecifiedTradeSettlementPaymentMeans[ram:TypeCode='30' or ram:TypeCode='58']/ram:PayeePartyCreditorFinancialAccount
#     BR-50 (ligne 35) : normalize-space(ram:IBANID) != '' or normalize-space(ram:ProprietaryID) != ''
#   Règle de contexte (ligne 299, celle de BR-S-09, lot 5) :
#     //ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax/ram:CategoryCode[.='S']
#     BR-S-08 (ligne 300), en entier :
#       every $rate in ../ram:RateApplicablePercent/xs:decimal(.) satisfies (../ram:BasisAmount = (
#         round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem
#           /ram:SpecifiedLineTradeSettlement[ram:ApplicableTradeTax/ram:CategoryCode = 'S' and
#           ram:ApplicableTradeTax/xs:decimal(ram:RateApplicablePercent) =$rate]
#           /ram:SpecifiedTradeSettlementLineMonetarySummation/xs:decimal(ram:LineTotalAmount)) * 10 * 10) div 100
#       + round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement
#           /ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=true() and
#           ram:CategoryTradeTax/ram:CategoryCode='S' and ram:CategoryTradeTax/xs:decimal(ram:RateApplicablePercent)=$rate]
#           /xs:decimal(ram:ActualAmount[1])) * 10 * 10) div 100
#       - round(sum(/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement
#           /ram:SpecifiedTradeAllowanceCharge[ram:ChargeIndicator/udt:Indicator=false() and
#           ram:CategoryTradeTax/ram:CategoryCode='S' and ram:CategoryTradeTax/xs:decimal(ram:RateApplicablePercent)=$rate]
#           /xs:decimal(ram:ActualAmount[1])) * 10 * 10) div 100))
# PREMIÈRE RÈGLE DU PATTERN :
#   - l'indicateur d'une remise ou d'une charge (lignes 41 et 50) : les règles des
#     lignes 25 à 38 visent une classification d'article, un document joint, une
#     carte de paiement, le compte du bénéficiaire et la livraison de niveau
#     document ; aucune ne capte un ram:ChargeIndicator. La règle de la ligne 41
#     précède celle de la ligne 50 : un indicateur dont un udt:Indicator vaut
#     « false » n'est traité que par elle (le schéma n'admet qu'un udt:Indicator :
#     les deux contextes sont disjoints dans un document de structure correcte) ;
#   - le moyen de paiement (ligne 153) : seule la règle de la ligne 34 nomme un
#     moyen de paiement avant elle, et son contexte est le compte du bénéficiaire,
#     pas le moyen de paiement (la règle de la ligne 345 appartient à un autre
#     pattern) : chaque moyen de paiement est un nœud de contexte ;
#   - le compte du bénéficiaire (ligne 34) : les règles des lignes 25 à 31 visent
#     d'autres éléments ;
#   - le code de catégorie « S » d'une ventilation (ligne 299) : comme pour BR-S-09
#     (lot 5), aucune règle antérieure ne capte un code « S ».
# Sémantique :
#   - contexte des remises et des charges : « [udt:Indicator='false'] » (ou 'true')
#     compare la CHAÎNE du document, au caractère près — un indicateur écrit « 0 »,
#     « 1 » ou entouré d'espaces (valeurs que le schéma admet pour un booléen)
#     n'appartient à aucun des deux contextes, alors que BR-CO-11 et BR-CO-12 (lot 4,
#     « = false() », « = true() ») le comptent. Un bloc sans indicateur, ou dont
#     l'indicateur est écrit avec udt:IndicatorString, n'est pas un contexte non
#     plus. Contexte « // » : les remises et les charges de tout règlement d'en-tête
#     (`header_allowance_charges`) ; celles d'une ligne ou d'un prix n'en sont pas.
#     Une évaluation par indicateur retenu (le schéma n'en admet qu'un par bloc) ;
#   - BR-31, BR-36 : EXISTENCE d'un montant (BT-92, BT-99), quelle que soit sa
#     valeur ; plusieurs : vraie ;
#   - BR-32, BR-37 : une catégorie de TVA dont le régime, mis en majuscules SANS
#     retrait d'espaces, vaut « VAT » (« vat » : oui ; « VAT » entouré d'espaces :
#     non ; sans régime, upper-case(()) vaut '' : non), et qui porte un code de
#     catégorie (BT-95, BT-102), présent même vide (son contenu relève de BR-CL-17,
#     lot 5). Plusieurs régimes dans une catégorie (impossible après le schéma) :
#     erreur de type, NON ÉVALUABLE ;
#   - BR-33, BR-38 : existence d'un motif (BT-97, BT-104) ou d'un code de motif
#     (BT-98, BT-105), présents même vides ;
#   - BR-49 : existence d'un code de moyen de paiement (BT-81), présent même vide
#     (son contenu relève de BR-CL-16, lot 5). Sans moyen de paiement : NON
#     APPLICABLE ;
#   - BR-50 : contexte filtré par « ram:TypeCode='30' or ram:TypeCode='58' » —
#     comparaison de chaînes, au caractère près (« 30 » entouré d'espaces ne
#     convient pas), générale (il suffirait qu'un code convienne) ; une évaluation
#     par compte du bénéficiaire. Un moyen de paiement « 30 » ou « 58 » sans compte
#     du bénéficiaire n'est pas un contexte : l'assertion n'en dit rien, aucune
#     violation n'est inventée. normalize-space(…) : un identifiant fait d'espaces
#     XML est vide, une espace insécable est du contenu ; plusieurs IBAN, ou
#     plusieurs identifiants propres, dans un compte (impossible après le schéma) :
#     erreur de type, NON ÉVALUABLE ;
#   - BR-S-08 : pour chaque taux T de la ventilation (« every » : sans taux,
#     l'assertion est vraie — la règle est évaluée et satisfaite), la base
#     imposable (BT-116) doit égaler R(L) + R(C) − R(A), où R(x) = round(x × 100) ÷
#     100 (fn:round, demis vers +∞ : chaque somme est arrondie à part) et :
#       L = Σ des montants nets (BT-131) des lignes enfants de la transaction de la
#         racine dont le règlement porte une indication de TVA de code « S » ET une
#         indication de TVA de taux T — deux prédicats indépendants (comparaisons
#         générales) ; une ligne sans montant n'apporte rien ; un bloc de totaux de
#         ligne portant plusieurs montants nets est une erreur de type
#         (xs:decimal d'une suite) : NON ÉVALUABLE, à la lettre ;
#       C, A = Σ du PREMIER montant (ram:ActualAmount[1], désigné par le test
#         lui-même ; un bloc sans montant n'apporte rien) des charges (indicateur
#         « = true() », comparaison BOOLÉENNE : « 1 » et « true » comptent) et des
#         remises (« = false() ») du règlement de la transaction de la racine
#         (`root_settlement_allowance_charges`), dont une catégorie de TVA a le code
#         « S » et une catégorie a le taux T ; aucun filtre de régime de taxe.
#     Les taux sont comparés comme décimaux (20 et 20.00 sont égaux), les codes
#     au caractère près. Sommes vides : 0. Base absente : la comparaison est fausse
#     — règle violée (« operande »). Aucune ligne, remise ni charge à ce taux et
#     base non nulle : violée (« sans_origine ») ; base nulle : satisfaite.
# ÉCARTS DÉCLARÉS (BR-S-08) :
#   1. « ../ram:BasisAmount = (…) » est une comparaison générale : à la lettre, avec
#      plusieurs bases imposables dans la ventilation (le schéma l'admet : 0..n), il
#      suffirait que L'UNE d'elles égale le montant recalculé. Cardinalité ambiguë
#      (contrat de R18 : jamais une occurrence choisie, aucune évaluation par
#      défaut) : la règle est NON ÉVALUABLE (VALEURS_MULTIPLES) — comme BR-S-09 et
#      BR-CO-17 sur la même ventilation, qui le sont à la lettre ;
#   2. arithmétique : la base imposable, non typée, est comparée à la lettre en
#      xs:double (le membre droit, décimal, est promu) ; la règle compare en
#      décimaux exacts (convention des règles EN 16931 du projet) — les deux ne
#      diffèrent que pour des montants hors de la précision d'un xs:double.
# CHOIX DE RESTITUTION : une violation par ventilation en défaut et par taux (le
# schéma n'admet qu'un taux par ventilation) ; une violation par remise, par
# charge, par moyen de paiement ou par compte en défaut.
# Schéma D16B (copie du dépôt, variante non couplée) : ram:SpecifiedTradeAllowance-
# Charge 0..n dans le règlement d'en-tête ; ram:ChargeIndicator 0..1, de type
# udt:IndicatorType (choix entre udt:Indicator, xsd:boolean, et
# udt:IndicatorString) ; ram:ActualAmount 0..n ; ram:Reason et ram:ReasonCode
# 0..1 ; ram:CategoryTradeTax 0..n (ram:TypeCode, ram:CategoryCode,
# ram:RateApplicablePercent 0..1) ; ram:SpecifiedTradeSettlementPaymentMeans 0..n
# dans le seul règlement d'en-tête ; ram:TypeCode 0..1 ;
# ram:PayeePartyCreditorFinancialAccount 0..1 ; ram:IBANID et ram:ProprietaryID
# 0..1 (udt:IDType : xsd:token, peut être vide) ; ram:BasisAmount d'une ventilation
# 0..n. Chaque assertion reste donc violable par un document de structure
# correcte : AUCUNE n'est interceptée.
# Recouvrements : BR-CO-11 et BR-CO-12 (lot 4) contrôlent les totaux des remises et
# des charges, BR-CL-17 (lot 5) le contenu du code de catégorie, BR-CL-16 (lot 5) le
# contenu du code de moyen de paiement, BR-S-09 (lot 5) le montant de TVA de la
# ventilation « S », BR-S-01 (lot 7) l'existence de cette ventilation, CII-DT-037
# (lot 1) l'écriture du régime. Ici, seules comptent la présence des données de
# chaque remise, charge, moyen de paiement et compte, et la base imposable au taux
# normal.

_HEADER_ALLOWANCE_CHARGE = "//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge"
_CREDIT_TRANSFER_CODES = ("30", "58")                     # filtre du contexte de BR-50 (ligne 34)
_ROOT_LINE_ITEM = ("rsm:CrossIndustryInvoice", "rsm:SupplyChainTradeTransaction", "ram:IncludedSupplyChainTradeLineItem")


@dataclass(frozen=True)
class _DocumentLevelItems:
    """Ce qui distingue les remises (BR-31 à BR-33) des charges (BR-36 à BR-38)."""

    indicator: str                    # chaîne comparée par le contexte : « false » / « true »
    charge: bool                      # sens, pour la désignation (valeur xs:boolean de l'indicateur)
    noun: str                         # « remise » / « charge »
    amount_rule_id: str
    amount_bt: str
    category_rule_id: str
    category_bt: str
    reason_rule_id: str
    reason_bt: str


_DOCUMENT_ALLOWANCES = _DocumentLevelItems(
    indicator="false", charge=False, noun="remise", amount_rule_id="BR-31", amount_bt="BT-92",
    category_rule_id="BR-32", category_bt="BT-95", reason_rule_id="BR-33", reason_bt="BT-97")
_DOCUMENT_CHARGES = _DocumentLevelItems(
    indicator="true", charge=True, noun="charge", amount_rule_id="BR-36", amount_bt="BT-99",
    category_rule_id="BR-37", category_bt="BT-102", reason_rule_id="BR-38", reason_bt="BT-104")


def _in_indicator_context(item: CiiAllowanceCharge, items: _DocumentLevelItems) -> bool:
    """Le ram:ChargeIndicator du bloc est le contexte de la règle de la ligne 41
    (« false ») ou 50 (« true ») : un de ses udt:Indicator vaut exactement cette
    chaîne ; pour la ligne 50, il n'est pas déjà traité par la ligne 41."""
    for holder in item.charge_indicators:
        texts = [indicator.raw_text for indicator in holder.indicators]
        if items.indicator in texts and (items.charge is False or "false" not in texts):
            return True
    return False


def _document_level_nodes(invoice: CiiInvoice, items: _DocumentLevelItems) -> List[CiiAllowanceCharge]:
    """Remises (ou charges) de tout règlement d'en-tête dont l'indicateur est un nœud de contexte, dans l'ordre
    du document (le schéma n'admet qu'un indicateur par bloc : une évaluation par bloc)."""
    return [item for item in invoice.header_allowance_charges if _in_indicator_context(item, items)]


def _document_level_label(invoice: CiiInvoice, item: CiiAllowanceCharge, items: _DocumentLevelItems) -> str:
    """« remise appliquée à l'ensemble de la facture », précédée de son rang parmi les remises (ou les charges) de
    niveau document lorsqu'il y en a plusieurs (« 2e remise… » ; le sens est celui de l'indicateur, lu comme un
    booléen), et suivie de son montant, avec sa devise, lorsqu'elle en porte un seul — même désignation que pour
    la facture UBL."""
    same = [other for other in invoice.header_allowance_charges
            if any(_xs_boolean(text) is items.charge for text in _indicator_texts(other))]
    label = f"{items.noun} appliquée à l'ensemble de la facture"
    rank = next((position for position, other in enumerate(same, 1) if other is item), None)
    if len(same) > 1 and rank is not None:
        label = f"{_ordinal(rank)} {label}"
    if len(item.actual_amounts) == 1 and not _blank(item.actual_amounts[0].raw_text):
        label += f" ({_money(item.actual_amounts[0])})"
    return label


def _item_path(item: CiiAllowanceCharge, relative: str) -> str:
    return _path(item.location, _HEADER_ALLOWANCE_CHARGE) + "/" + relative


def _scope_document_level(invoice: CiiInvoice, items: _DocumentLevelItems) -> Scope:
    """BR-31, BR-33, BR-36, BR-38 : tests d'existence — évaluées dès qu'un indicateur est un nœud de contexte."""
    return _EVALUATED if _document_level_nodes(invoice, items) else _NOT_APPLICABLE


def _scope_document_level_category(invoice: CiiInvoice, items: _DocumentLevelItems) -> Scope:
    """BR-32, BR-37 : upper-case n'admet qu'un régime par catégorie de TVA (erreur de type sinon)."""
    nodes = _document_level_nodes(invoice, items)
    if not nodes:
        return _NOT_APPLICABLE
    if any(len(tax.type_codes) > 1 for item in nodes for tax in item.category_trade_taxes):
        return _MULTIPLE_VALUES
    return _EVALUATED


def _scope_br_31(invoice: CiiInvoice) -> Scope:
    return _scope_document_level(invoice, _DOCUMENT_ALLOWANCES)


def _scope_br_32(invoice: CiiInvoice) -> Scope:
    return _scope_document_level_category(invoice, _DOCUMENT_ALLOWANCES)


def _scope_br_36(invoice: CiiInvoice) -> Scope:
    return _scope_document_level(invoice, _DOCUMENT_CHARGES)


def _scope_br_37(invoice: CiiInvoice) -> Scope:
    return _scope_document_level_category(invoice, _DOCUMENT_CHARGES)


def _check_item_amount(model: object, items: _DocumentLevelItems) -> List[RuleError]:
    """(../ram:ActualAmount) pour chaque remise — ou chaque charge — de contexte."""
    invoice = _require_invoice(model)
    return [_violation(
        items.amount_rule_id, bt=items.amount_bt, field_name=f"Montant de la {items.noun} de niveau document",
        xpath=_item_path(item, "ram:ActualAmount"), line=_line(item.location),
        values={items.noun: _document_level_label(invoice, item, items)})
        for item in _document_level_nodes(invoice, items) if not item.actual_amounts]


def _check_item_category(model: object, items: _DocumentLevelItems) -> List[RuleError]:
    """(../ram:CategoryTradeTax[upper-case(ram:TypeCode) = 'VAT']/ram:CategoryCode) pour chaque remise — ou
    chaque charge — de contexte."""
    invoice = _require_invoice(model)
    if _scope_document_level_category(invoice, items)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for item in _document_level_nodes(invoice, items):
        taxes = item.category_trade_taxes
        vat = [tax for tax in taxes if _vat_regime_upper(tax)]
        if any(tax.category_codes for tax in vat):
            continue                       # un code de catégorie existe (même vide) dans une catégorie au régime VAT
        if vat or not taxes:
            # Aucune catégorie de TVA, ou catégorie au régime VAT sans code.
            variant, received = "absente", None
        else:
            # Des catégories, mais aucune n'est rattachée au régime VAT : leur code ne compte pas. Régimes lus tels
            # qu'ils sont écrits (leurs espaces comptent ici, comme pour BR-47 et CII-DT-037), sans doublon.
            regimes = list(dict.fromkeys(code.raw_text for tax in taxes for code in tax.type_codes
                                         if not _blank(code.raw_text)))
            variant, received = "regime", ", ".join(regimes) or None
        codes = [code for tax in taxes for code in tax.category_codes]
        location = codes[0].location if len(codes) == 1 else None
        errors.append(_violation(
            items.category_rule_id, bt=items.category_bt,
            field_name=f"Code de catégorie de TVA de la {items.noun} de niveau document",
            xpath=_path(location, _item_path(item, "ram:CategoryTradeTax/ram:CategoryCode")),
            line=_line(location, item.location), variant=variant,
            values={items.noun: _document_level_label(invoice, item, items)}, received=received))
    return errors


def _check_item_reason(model: object, items: _DocumentLevelItems) -> List[RuleError]:
    """(../ram:Reason) or (../ram:ReasonCode) pour chaque remise — ou chaque charge — de contexte."""
    invoice = _require_invoice(model)
    return [_violation(
        items.reason_rule_id, bt=items.reason_bt, field_name=f"Motif de la {items.noun} de niveau document",
        xpath=_item_path(item, "ram:Reason"), line=_line(item.location),
        values={items.noun: _document_level_label(invoice, item, items)})
        for item in _document_level_nodes(invoice, items) if not item.reasons and not item.reason_codes]


def check_br_31(model: object) -> List[RuleError]:
    """BR-31 (ligne 42), contexte ligne 41 : chaque remise de niveau document dont l'indicateur est écrit
    « false » porte un montant (BT-92) (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_item_amount(model, _DOCUMENT_ALLOWANCES)


def check_br_32(model: object) -> List[RuleError]:
    """BR-32 (ligne 43), contexte ligne 41 : chaque remise de niveau document dont l'indicateur est écrit
    « false » porte une catégorie de TVA rattachée au régime de la TVA, avec son code (BT-95) (texte de
    l'assertion et portée : commentaires ci-dessus)."""
    return _check_item_category(model, _DOCUMENT_ALLOWANCES)


def check_br_33(model: object) -> List[RuleError]:
    """BR-33 (ligne 44), contexte ligne 41 : chaque remise de niveau document dont l'indicateur est écrit
    « false » porte un motif (BT-97) ou un code de motif (BT-98) (texte de l'assertion et portée : commentaires
    ci-dessus)."""
    return _check_item_reason(model, _DOCUMENT_ALLOWANCES)


def check_br_36(model: object) -> List[RuleError]:
    """BR-36 (ligne 51), contexte ligne 50 : chaque charge de niveau document dont l'indicateur est écrit
    « true » porte un montant (BT-99) (texte de l'assertion et portée : commentaires ci-dessus)."""
    return _check_item_amount(model, _DOCUMENT_CHARGES)


def check_br_37(model: object) -> List[RuleError]:
    """BR-37 (ligne 52), contexte ligne 50 : chaque charge de niveau document dont l'indicateur est écrit
    « true » porte une catégorie de TVA rattachée au régime de la TVA, avec son code (BT-102) (texte de
    l'assertion et portée : commentaires ci-dessus)."""
    return _check_item_category(model, _DOCUMENT_CHARGES)


def check_br_38(model: object) -> List[RuleError]:
    """BR-38 (ligne 53), contexte ligne 50 : chaque charge de niveau document dont l'indicateur est écrit
    « true » porte un motif (BT-104) ou un code de motif (BT-105) (texte de l'assertion et portée :
    commentaires ci-dessus)."""
    return _check_item_reason(model, _DOCUMENT_CHARGES)


# ------------------------------------------------------------
# BR-49, BR-50 — moyens de paiement
# ------------------------------------------------------------

def _payment_means_label(invoice: CiiInvoice, rank: int) -> str:
    """« moyen de paiement », ou « moyen de paiement n° 2 » s'il y en a plusieurs (comme pour BR-CL-16)."""
    return "moyen de paiement" if len(invoice.payment_means) == 1 else f"moyen de paiement n° {rank}"


def _scope_br_49(invoice: CiiInvoice) -> Scope:
    return _EVALUATED if invoice.payment_means else _NOT_APPLICABLE


def check_br_49(model: object) -> List[RuleError]:
    """BR-49 (ligne 154), contexte ligne 153 : chaque moyen de paiement, où qu'il soit, porte un code de moyen
    de paiement (BT-81), présent même vide (texte de l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    return [_violation(
        "BR-49", bt="BT-81", field_name="Code du moyen de paiement",
        xpath=_path(means.location, "//ram:SpecifiedTradeSettlementPaymentMeans") + "/ram:TypeCode",
        line=_line(means.location), values={"moyen": _payment_means_label(invoice, rank)})
        for rank, means in enumerate(invoice.payment_means, 1) if not means.type_codes]


def _transfer_accounts(invoice: CiiInvoice) -> List[Tuple[int, CiiPaymentMeans, CiiFinancialAccount]]:
    """Nœuds de contexte de BR-50 : (rang du moyen de paiement, moyen de paiement, compte du bénéficiaire) —
    moyens de paiement dont un code vaut exactement « 30 » ou « 58 »."""
    return [(rank, means, account) for rank, means in enumerate(invoice.payment_means, 1)
            if any(code.raw_text in _CREDIT_TRANSFER_CODES for code in means.type_codes)
            for account in means.payee_accounts]


def _scope_br_50(invoice: CiiInvoice) -> Scope:
    nodes = _transfer_accounts(invoice)
    if not nodes:
        return _NOT_APPLICABLE
    if any(len(account.iban_ids) > 1 or len(account.proprietary_ids) > 1 for _r, _m, account in nodes):
        return _MULTIPLE_VALUES                      # normalize-space n'admet qu'un nœud : erreur de type
    return _EVALUATED


def _transfer_label(invoice: CiiInvoice, rank: int, means: CiiPaymentMeans) -> str:
    """« moyen de paiement de code « 30 » » ; « moyen de paiement n° 2, de code « 58 » » s'il y en a plusieurs."""
    codes = [code.raw_text for code in means.type_codes if code.raw_text in _CREDIT_TRANSFER_CODES]
    code = f"de code « {codes[0]} »"
    return f"moyen de paiement {code}" if len(invoice.payment_means) == 1 else f"moyen de paiement n° {rank}, {code}"


def check_br_50(model: object) -> List[RuleError]:
    """BR-50 (ligne 35), contexte ligne 34 : le compte du bénéficiaire d'un moyen de paiement de code « 30 » ou
    « 58 » porte un identifiant de compte (BT-84) non vide — son IBAN ou un identifiant propre (texte de
    l'assertion et portée : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_50(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, means, account in _transfer_accounts(invoice):
        iban, proprietary = _single(account.iban_ids), _single(account.proprietary_ids)
        if not _blank(iban.raw_text if iban else None) or not _blank(proprietary.raw_text if proprietary else None):
            continue
        location = iban.location if iban is not None else None
        errors.append(_violation(
            "BR-50", bt="BT-84", field_name="Identifiant du compte de paiement",
            xpath=_path(location, _path(account.location, "//ram:PayeePartyCreditorFinancialAccount") + "/ram:IBANID"),
            line=_line(location, account.location), values={"moyen": _transfer_label(invoice, rank, means)}))
    return errors


# ------------------------------------------------------------
# BR-S-08 — ventilation au taux normal : base imposable = lignes + charges − remises au même taux
# ------------------------------------------------------------

def _root_transaction_line(line: CiiLineItem) -> bool:
    """/rsm:CrossIndustryInvoice/rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem (sans
    emplacement connu, la ligne y est tenue : seul emplacement que le schéma admet)."""
    return line.location is None or _segments(line.location) == _ROOT_LINE_ITEM


def _rated(values: List[CiiNumeric], rate: Decimal) -> bool:
    """xs:decimal(ram:RateApplicablePercent) = $rate : comparaison générale de décimaux (20 et 20.00 sont égaux)."""
    return any(value.value is not None and value.value == rate for value in values)


def _standard_rated_at(taxes: List[CiiTradeTax], rate: Decimal) -> bool:
    """Les deux prédicats de l'assertion, indépendants : une catégorie a le code « S » (au caractère près), et
    une catégorie porte le taux `rate`. Aucun filtre de régime."""
    return (any(code.raw_text == _STANDARD_RATE for tax in taxes for code in tax.category_codes)
            and _rated([percent for tax in taxes for percent in tax.rate_applicable_percents], rate))


def _br_s_08_lines(invoice: CiiInvoice, rate: Decimal) -> List[CiiLineItem]:
    return [line for line in invoice.line_items
            if _root_transaction_line(line) and _standard_rated_at(line.trade_taxes, rate)]


def _br_s_08_items(invoice: CiiInvoice, rate: Decimal, charge: bool) -> List[CiiAllowanceCharge]:
    """Charges (`charge`) ou remises du règlement de la transaction de la racine, indicateur lu comme un booléen,
    de catégorie « S » au taux `rate`."""
    return [item for item in _summed_allowance_charges(invoice, charge)
            if _standard_rated_at(item.category_trade_taxes, rate)]


def _br_s_08_rates(tax: CiiTradeTax) -> List[Decimal]:
    """../ram:RateApplicablePercent/xs:decimal(.) — n'est appelé qu'après le contrôle de portée."""
    return [percent.value for percent in tax.rate_applicable_percents]


def _scope_br_s_08(invoice: CiiInvoice) -> Scope:
    nodes = _standard_rated_nodes(invoice)
    if not nodes:
        return _NOT_APPLICABLE
    rated = [tax for _rank, tax, _code in nodes if tax.rate_applicable_percents]
    # ÉCART DÉCLARÉ 1 : plusieurs bases imposables dans une ventilation qui porte un taux — non évaluable.
    if any(len(tax.basis_amounts) > 1 for tax in rated):
        return _MULTIPLE_VALUES
    if any(_unreadable(tax.rate_applicable_percents) for tax in rated):
        return _UNREADABLE                                # xs:decimal(.) d'un taux illisible : erreur
    lines = [line for line in invoice.line_items if _root_transaction_line(line)]
    items = invoice.root_settlement_allowance_charges
    percents = ([percent for line in lines for tax in line.trade_taxes for percent in tax.rate_applicable_percents]
                + [percent for item in items for tax in item.category_trade_taxes for percent in tax.rate_applicable_percents])
    if any(_xs_boolean(text) is None for item in items for text in _indicator_texts(item)) or _unreadable(percents):
        return _UNREADABLE                                # conversion du filtre impossible
    for tax in rated:
        for rate in _br_s_08_rates(tax):
            matched = _br_s_08_lines(invoice, rate)
            if any(len(summation.occurrences("LineTotalAmount")) > 1
                   for line in matched for summation in line.monetary_summations):
                return _MULTIPLE_VALUES                   # xs:decimal(ram:LineTotalAmount) d'une suite : erreur de type
            amounts = (tax.basis_amounts + _line_net_amounts(matched)
                       + _first_actual_amounts(_br_s_08_items(invoice, rate, True))
                       + _first_actual_amounts(_br_s_08_items(invoice, rate, False)))
            if _unreadable(amounts):
                return _UNREADABLE
    return _EVALUATED


def check_br_s_08(model: object) -> List[RuleError]:
    """BR-S-08 (ligne 300), contexte ligne 299 : pour chaque ventilation de TVA de niveau document de catégorie
    « S » et pour chacun de ses taux, base imposable (BT-116) = Σ arrondie des montants nets des lignes (BT-131) +
    Σ arrondie des charges (BT-99) − Σ arrondie des remises (BT-92) de niveau document, de catégorie « S » et de
    ce taux (texte de l'assertion, portée et écarts déclarés : commentaires ci-dessus)."""
    invoice = _require_invoice(model)
    if _scope_br_s_08(invoice)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for rank, tax, _code in _standard_rated_nodes(invoice):
        basis = _single(tax.basis_amounts) if tax.rate_applicable_percents else None
        for percent in tax.rate_applicable_percents:
            rate = percent.value
            label = _breakdown_label(invoice, rank)
            location = basis.location if basis is not None else None
            common = dict(
                bt="BT-116", field_name="Base imposable de la ventilation de TVA",
                xpath=_path(location, _path(tax.location, _SETTLEMENT + "/ram:ApplicableTradeTax") + "/ram:BasisAmount"),
                line=_line(location, tax.location),
                received=(_shown(basis.raw_text) or None) if basis is not None else None)
            if basis is None:
                errors.append(_violation("BR-S-08", variant="operande", values={"ventilation": label}, **common))
                continue
            lines = _br_s_08_lines(invoice, rate)
            charges, allowances = _br_s_08_items(invoice, rate, True), _br_s_08_items(invoice, rate, False)
            line_amounts = _line_net_amounts(lines)
            charge_amounts, allowance_amounts = _first_actual_amounts(charges), _first_actual_amounts(allowances)
            line_sum = _round2(_total(line_amounts))
            charge_sum, allowance_sum = _round2(_total(charge_amounts)), _round2(_total(allowance_amounts))
            expected = line_sum + charge_sum - allowance_sum
            if basis.value == expected:
                continue
            values = {"ventilation": label, "rate": _shown(percent.raw_text)}
            if not (lines or charges or allowances):
                errors.append(_violation("BR-S-08", variant="sans_origine", values=values,
                                         expected=_cents(expected), **common))
                continue
            currency = _common_currency(basis, *line_amounts, *charge_amounts, *allowance_amounts)
            detail = ["somme des lignes : " + _with_currency(_cents(line_sum), currency)]
            if charges:
                detail.append("charges : " + _with_currency(_cents(charge_sum), currency))
            if allowances:
                detail.append("remises : " + _with_currency(_cents(allowance_sum), currency))
            if any(len(item.actual_amounts) > 1 for item in charges + allowances):
                # L'assertion ne lit que le premier montant de chaque remise ou charge : le dire.
                detail.append("premier montant indiqué pour chaque remise ou charge")
            values.update(observed=_money(basis), expected=_with_currency(_cents(expected), currency),
                          detail=", ".join(detail))
            errors.append(_violation("BR-S-08", variant="ecart", values=values, expected=_cents(expected), **common))
    return errors


# ============================================================
# Composition, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, identifiant du référentiel V1.2.5,
# fonction). L'identifiant est une couverture métier (« COV-CII-… », plusieurs
# règles peuvent relever de la même : aucun double comptage) ou un complément
# syntaxique (« SYN-CII-… », compté à part). Une garde de cardinalité n'en a pas
# (None) : elle n'est comptée ni comme couverture métier, ni comme complément
# (GUARD_RULE_IDS) ; une règle de liste de codes n'en a pas non plus
# (CODE_LIST_RULE_IDS).

IMPLEMENTATIONS = (
    # Lot 1 — compléments syntaxiques (préconditions), puis règles métier.
    ("EN16931-CII.CII-SR-014", "CII-SR-014", "SYN-CII-03", check_cii_sr_014),
    ("EN16931-CII.CII-DT-097", "CII-DT-097", "SYN-CII-04", check_cii_dt_097),
    ("EN16931-CII.CII-DT-037", "CII-DT-037", "SYN-CII-05", check_cii_dt_037),
    ("EN16931-CII.BR-02", "BR-02", "COV-CII-02", check_br_02),
    ("EN16931-CII.BR-03", "BR-03", "COV-CII-02", check_br_03),
    ("EN16931-CII.BR-04", "BR-04", "COV-CII-03", check_br_04),
    ("EN16931-CII.BR-05", "BR-05", "COV-CII-04", check_br_05),
    # Lot 2 — gardes de cardinalité du bloc de totaux (avant tout calcul monétaire).
    ("EN16931-CII.CII-SR-477", "CII-SR-477", None, check_cii_sr_477),
    ("EN16931-CII.CII-SR-478", "CII-SR-478", None, check_cii_sr_478),
    ("EN16931-CII.CII-SR-479", "CII-SR-479", None, check_cii_sr_479),
    ("EN16931-CII.CII-SR-480", "CII-SR-480", None, check_cii_sr_480),
    ("EN16931-CII.CII-SR-481", "CII-SR-481", None, check_cii_sr_481),
    ("EN16931-CII.CII-SR-482", "CII-SR-482", None, check_cii_sr_482),
    ("EN16931-CII.CII-SR-483", "CII-SR-483", None, check_cii_sr_483),
    ("EN16931-CII.CII-SR-484", "CII-SR-484", None, check_cii_sr_484),
    ("EN16931-CII.CII-SR-485", "CII-SR-485", None, check_cii_sr_485),
    # Lot 3 — gardes de cardinalité, suite (même bloc, toujours avant tout calcul monétaire).
    ("EN16931-CII.CII-SR-486", "CII-SR-486", None, check_cii_sr_486),
    ("EN16931-CII.CII-SR-487", "CII-SR-487", None, check_cii_sr_487),
    ("EN16931-CII.CII-SR-488", "CII-SR-488", None, check_cii_sr_488),
    ("EN16931-CII.CII-SR-489", "CII-SR-489", None, check_cii_sr_489),
    ("EN16931-CII.CII-SR-490", "CII-SR-490", None, check_cii_sr_490),
    ("EN16931-CII.CII-SR-491", "CII-SR-491", None, check_cii_sr_491),
    ("EN16931-CII.CII-SR-492", "CII-SR-492", None, check_cii_sr_492),
    ("EN16931-CII.CII-SR-493", "CII-SR-493", None, check_cii_sr_493),
    ("EN16931-CII.CII-SR-494", "CII-SR-494", None, check_cii_sr_494),
    # Lot 4 — totaux de la facture, après les dix-huit gardes : présence des quatre
    # totaux obligatoires, puis calculs (lignes, remises, charges, hors TVA, TVA, TTC).
    ("EN16931-CII.BR-12", "BR-12", "COV-CII-07", check_br_12),
    ("EN16931-CII.BR-13", "BR-13", "COV-CII-07", check_br_13),
    ("EN16931-CII.BR-14", "BR-14", "COV-CII-07", check_br_14),
    ("EN16931-CII.BR-15", "BR-15", "COV-CII-07", check_br_15),
    ("EN16931-CII.BR-CO-10", "BR-CO-10", "COV-CII-08", check_br_co_10),
    ("EN16931-CII.BR-CO-11", "BR-CO-11", "COV-CII-09", check_br_co_11),
    ("EN16931-CII.BR-CO-12", "BR-CO-12", "COV-CII-09", check_br_co_12),
    ("EN16931-CII.BR-CO-13", "BR-CO-13", "COV-CII-10", check_br_co_13),
    ("EN16931-CII.BR-CO-14", "BR-CO-14", "COV-CII-11", check_br_co_14),
    ("EN16931-CII.BR-CO-15", "BR-CO-15", "COV-CII-12", check_br_co_15),
    # Lot 5 — montant à payer, TVA des ventilations, puis listes de codes (ni couverture
    # métier ni complément : None, comptées à part — CODE_LIST_RULE_IDS).
    ("EN16931-CII.BR-CO-16", "BR-CO-16", "COV-CII-13", check_br_co_16),
    ("EN16931-CII.BR-CO-17", "BR-CO-17", "COV-CII-14", check_br_co_17),
    ("EN16931-CII.BR-S-09", "BR-S-09", "COV-CII-14", check_br_s_09),
    ("EN16931-CII.BR-CL-01", "BR-CL-01", None, check_br_cl_01),
    ("EN16931-CII.BR-CL-03", "BR-CL-03", None, check_br_cl_03),
    ("EN16931-CII.BR-CL-04", "BR-CL-04", None, check_br_cl_04),
    ("EN16931-CII.BR-CL-14", "BR-CL-14", None, check_br_cl_14),
    ("EN16931-CII.BR-CL-16", "BR-CL-16", None, check_br_cl_16),
    ("EN16931-CII.BR-CL-17", "BR-CL-17", None, check_br_cl_17),
    ("EN16931-CII.BR-CL-18", "BR-CL-18", None, check_br_cl_18),
    # Lot 6 — parties de la facture (vendeur, acheteur), puis présence des données de chaque
    # ventilation de TVA de niveau document.
    ("EN16931-CII.BR-06", "BR-06", "COV-CII-05", check_br_06),
    ("EN16931-CII.BR-07", "BR-07", "COV-CII-06", check_br_07),
    ("EN16931-CII.BR-08", "BR-08", "COV-CII-05", check_br_08),
    ("EN16931-CII.BR-09", "BR-09", "COV-CII-05", check_br_09),
    ("EN16931-CII.BR-10", "BR-10", "COV-CII-06", check_br_10),
    ("EN16931-CII.BR-11", "BR-11", "COV-CII-06", check_br_11),
    ("EN16931-CII.BR-45", "BR-45", "COV-CII-15", check_br_45),
    ("EN16931-CII.BR-46", "BR-46", "COV-CII-15", check_br_46),
    ("EN16931-CII.BR-47", "BR-47", "COV-CII-15", check_br_47),
    ("EN16931-CII.BR-48", "BR-48", "COV-CII-15", check_br_48),
    # Lot 7 — lignes de la facture (présence d'une ligne, puis données de chaque ligne), existence d'une
    # ventilation de TVA, puis TVA au taux normal (ventilation « S », identifiant fiscal du vendeur).
    ("EN16931-CII.BR-16", "BR-16", "COV-CII-16", check_br_16),
    ("EN16931-CII.BR-21", "BR-21", "COV-CII-16", check_br_21),
    ("EN16931-CII.BR-22", "BR-22", "COV-CII-16", check_br_22),
    ("EN16931-CII.BR-23", "BR-23", "COV-CII-16", check_br_23),
    ("EN16931-CII.BR-24", "BR-24", "COV-CII-16", check_br_24),
    ("EN16931-CII.BR-25", "BR-25", "COV-CII-16", check_br_25),
    ("EN16931-CII.BR-26", "BR-26", "COV-CII-16", check_br_26),
    ("EN16931-CII.BR-CO-18", "BR-CO-18", "COV-CII-15", check_br_co_18),
    ("EN16931-CII.BR-S-01", "BR-S-01", "COV-CII-17", check_br_s_01),
    ("EN16931-CII.BR-S-02", "BR-S-02", "COV-CII-17", check_br_s_02),
    # Lot 8 — données de chaque remise, puis de chaque charge de niveau document, code de chaque moyen de paiement,
    # identifiant du compte d'un virement, puis base imposable au taux normal (qui lit les montants des remises et
    # des charges : elle les suit).
    ("EN16931-CII.BR-31", "BR-31", "COV-CII-18", check_br_31),
    ("EN16931-CII.BR-32", "BR-32", "COV-CII-18", check_br_32),
    ("EN16931-CII.BR-33", "BR-33", "COV-CII-18", check_br_33),
    ("EN16931-CII.BR-36", "BR-36", "COV-CII-19", check_br_36),
    ("EN16931-CII.BR-37", "BR-37", "COV-CII-19", check_br_37),
    ("EN16931-CII.BR-38", "BR-38", "COV-CII-19", check_br_38),
    ("EN16931-CII.BR-49", "BR-49", "COV-CII-20", check_br_49),
    ("EN16931-CII.BR-50", "BR-50", "COV-CII-20", check_br_50),
    ("EN16931-CII.BR-S-08", "BR-S-08", "COV-CII-17", check_br_s_08),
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
    # Lots 2 et 3 — gardes : même contexte pour les dix-huit (le bloc de totaux de l'en-tête).
    **{"EN16931-CII." + rule_id: _scope_header_total_guard for rule_id in GUARD_RULE_IDS},
    # Lot 4 — présence : même contexte pour les quatre (chaque bloc de totaux) ; calculs.
    **{"EN16931-CII." + entry[0]: _scope_totals_block for entry in _TOTAL_PRESENCE},
    "EN16931-CII.BR-CO-10": _scope_br_co_10,
    "EN16931-CII.BR-CO-11": _scope_br_co_11,
    "EN16931-CII.BR-CO-12": _scope_br_co_12,
    "EN16931-CII.BR-CO-13": _scope_br_co_13,
    "EN16931-CII.BR-CO-14": _scope_br_co_14,
    "EN16931-CII.BR-CO-15": _scope_br_co_15,
    # Lot 5.
    "EN16931-CII.BR-CO-16": _scope_br_co_16,
    "EN16931-CII.BR-CO-17": _scope_br_co_17,
    "EN16931-CII.BR-S-09": _scope_br_s_09,
    "EN16931-CII.BR-CL-01": _scope_br_cl_01,
    "EN16931-CII.BR-CL-03": _scope_br_cl_03,
    "EN16931-CII.BR-CL-04": _scope_br_cl_04,
    "EN16931-CII.BR-CL-14": _scope_br_cl_14,
    "EN16931-CII.BR-CL-16": _scope_br_cl_16,
    "EN16931-CII.BR-CL-17": _scope_br_cl_17,
    "EN16931-CII.BR-CL-18": _scope_br_cl_18,
    # Lot 6.
    "EN16931-CII.BR-06": _scope_seller_name,
    "EN16931-CII.BR-07": _scope_buyer_name,
    "EN16931-CII.BR-08": _scope_party_address,
    "EN16931-CII.BR-09": _scope_seller_country,
    "EN16931-CII.BR-10": _scope_party_address,
    "EN16931-CII.BR-11": _scope_buyer_country,
    "EN16931-CII.BR-45": _scope_breakdown_presence,
    "EN16931-CII.BR-46": _scope_breakdown_presence,
    "EN16931-CII.BR-47": _scope_breakdown_regime,
    "EN16931-CII.BR-48": _scope_breakdown_regime,
    # Lot 7.
    "EN16931-CII.BR-16": _scope_root,
    "EN16931-CII.BR-21": _scope_br_21,
    "EN16931-CII.BR-22": _scope_lines,
    "EN16931-CII.BR-23": _scope_lines,
    "EN16931-CII.BR-24": _scope_lines,
    "EN16931-CII.BR-25": _scope_br_25,
    "EN16931-CII.BR-26": _scope_lines,
    "EN16931-CII.BR-CO-18": _scope_lines,
    "EN16931-CII.BR-S-01": _scope_root,
    "EN16931-CII.BR-S-02": _scope_br_s_02,
    # Lot 8.
    "EN16931-CII.BR-31": _scope_br_31,
    "EN16931-CII.BR-32": _scope_br_32,
    "EN16931-CII.BR-33": _scope_br_31,
    "EN16931-CII.BR-36": _scope_br_36,
    "EN16931-CII.BR-37": _scope_br_37,
    "EN16931-CII.BR-38": _scope_br_36,
    "EN16931-CII.BR-49": _scope_br_49,
    "EN16931-CII.BR-50": _scope_br_50,
    "EN16931-CII.BR-S-08": _scope_br_s_08,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    return _SCOPES[implementation_id](_require_invoice(model))
