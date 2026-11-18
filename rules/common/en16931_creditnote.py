# rules/common/en16931_creditnote.py
# R14 — règles EN 16931 pour l'avoir UBL (ruleset EN16931_CORE_CREDITNOTE).
#
# Source normative (documentaire, jamais exécutée au runtime) :
#   EN16931-UBL-validation-preprocessed.sch, artefacts de validation CEN
#   version 1.3.16 (queryBinding xslt2), SHA-256
#   268d4f7a2688676695e6c69cba6fba69a6802604fee12cb544a6b30ff09555a3.
# Chaque fonction réimplémente une assertion de ce fichier pour le contexte
# CreditNote, à partir du seul modèle models.credit_note.CreditNote (aucune
# lecture XML, aucun accès fichier ou réseau, aucune mutation du modèle).
#
# Lot 1 : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10.
# Lot 2 : BR-12, BR-13, BR-14 (totaux), BR-45, BR-47, BR-48 (ventilations de TVA).
# Lot 3 : BR-21, BR-22, BR-24, BR-25, BR-26 (lignes d'avoir).
# Lot 4 : BR-29 (période), BR-53 (devise de TVA), BR-50 (compte de paiement),
#         UBL-SR-44, UBL-SR-47 (compléments), BR-CL-16, BR-CL-18 (listes de codes).
# Lot 5 : BR-CO-13, BR-CO-15 (totaux), BR-S-09 (TVA au taux normal), BR-E-01 (exonération).
#
# Non implémentées ici (interceptées en amont, voir le registre des fixtures) :
#   BR-01 (détection du profil) ; BR-03, BR-15, BR-16, BR-31, BR-36, BR-41,
#   BR-46, BR-49, BR-55 (XSD).
#
# R16-a — règles communes à l'avoir et à la facture UBL. Les assertions du
# lot 1 visent les deux types de document (contexte « /ubl:Invoice |
# /cn:CreditNote », ou une partie présente dans les deux). Leurs fonctions
# reçoivent donc models.credit_note.CreditNote ou models.ubl_invoice.UblInvoice
# et tirent du type du modèle ce qui en dépend (voir _DocumentKind) ; pour un
# avoir, rien ne change. BR-11 (pays de l'acheteur) est écrite de la même
# façon, mais n'est livrée que pour la facture. La composition de la facture
# est dans rules/common/en16931_invoice.py ; celle de l'avoir (30 règles) reste
# ici.
#
# R16-a, lot 2 — BR-12, BR-13, BR-14 (totaux), BR-CO-13 et BR-CO-15 (calculs)
# deviennent communes de la même façon (contexte cac:LegalMonetaryTotal, ou
# « /ubl:Invoice | /cn:CreditNote »). BR-CO-16 (montant à payer) est écrite de
# la même façon, mais n'est livrée que pour la facture. BR-CO-10 (somme des
# lignes) n'accepte que la facture : elle lit toutes les lignes du document, y
# compris les lignes imbriquées, que seul le modèle de la facture porte.
#
# R16-a, lot 3 — BR-45, BR-47, BR-48 (ventilations de TVA) et BR-S-09 (TVA au
# taux normal) deviennent communes de la même façon. BR-CO-18, BR-CO-14,
# BR-CO-17, BR-S-01, BR-S-02 et BR-S-08 sont nouvelles et ne sont livrées que
# pour la facture (voir la section « R16-a, lot 3 »).
#
# R16-a, lot 4 — BR-21, BR-22, BR-25 et BR-26 (lignes) deviennent communes :
# pour un avoir, elles lisent comme avant ses lignes de niveau document ; pour
# une facture, toute cac:InvoiceLine du document, ligne imbriquée comprise.
# BR-24 (montant net de ligne) reste propre à l'avoir : le schéma de la facture
# impose cet élément dans toute cac:InvoiceLine, la règle y est interceptée
# par le XSD et n'est pas livrée pour la facture. BR-23 (unité de mesure de la
# quantité), BR-CO-11 et BR-CO-12 (totaux des remises et des charges) sont
# nouvelles et ne sont livrées que pour la facture (voir la section « R16-a,
# lot 4 »).
#
# R16-a, lot 5 — BR-50 (compte de paiement d'un virement) devient commune de la
# même façon : son contexte vise tout cac:PaymentMeans du document, que les deux
# modèles portent. BR-32, BR-33 (remises de niveau document), BR-37 et BR-38
# (charges de niveau document) sont nouvelles et ne sont livrées que pour la
# facture (voir la section « R16-a, lot 5 »). Les autres règles des lots 2 à 5
# de l'avoir n'acceptent que l'avoir.
#
# Conventions :
#   - « vide » a le sens de normalize-space(x) = '' : seuls les espaces XML
#     (#x20, #x9, #xD, #xA) sont ignorés ; un espace insécable est une valeur ;
#   - contexte d'une règle : chaque élément visé par le contexte de l'assertion
#     officielle, où qu'il soit dans le document, en tenant compte de la
#     priorité Schematron (un élément n'est traité que par la première règle
#     de son pattern dont le contexte lui correspond) ;
#   - chaque règle a un statut de portée pour le document traité : ÉVALUÉE,
#     NON APPLICABLE (son contexte ou sa prémisse est absent du document) ou
#     NON ÉVALUABLE (l'assertion officielle ne peut pas être évaluée sans
#     ambiguïté). Une règle non applicable ou non évaluable n'émet aucune
#     violation et n'est jamais comptée comme évaluée ;
#   - une précondition indéterminée (modèle non rempli par le parser) lève une
#     exception : défaillance technique traitée par le dispatcher, jamais une
#     violation métier ;
#   - les messages sont rédigés pour un lecteur non spécialiste ; l'identifiant
#     de la règle, le champ et l'emplacement XML sont publiés dans les champs
#     techniques de la violation, jamais dans la phrase.

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from typing import Callable, Iterator, List, Optional, Tuple

from messages.message_templates import (
    EN16931_INVOICE_REGISTRY,
    EN16931_REGISTRY,
    TemplateRegistry,
    en16931_template_id,
)
from models.credit_note import (
    CreditNote,
    CreditNoteLine,
    CreditNoteParty,
    CreditNoteTaxSubtotal,
    CreditNoteTaxTotal,
    DocumentPeriod,
    MonetaryAmount,
    PaymentMeans,
    TaxCategoryOccurrence,
)
from models.ubl_invoice import UblInvoice
from rules.business_rules import RuleError

RULESET_ID = "EN16931_CORE_CREDITNOTE"
SOURCE_REF = "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED"

# Statuts de portée d'une règle pour un document.
SCOPE_EVALUATED = "EVALUEE"
SCOPE_NOT_APPLICABLE = "NON_APPLICABLE"
SCOPE_NOT_EVALUABLE = "NON_EVALUABLE"

# Motifs (codes stables) accompagnant un statut autre que ÉVALUÉE.
MOTIF_CONTEXT_ABSENT = "CONTEXTE_ABSENT"
MOTIF_MULTIPLE_VALUES = "VALEURS_MULTIPLES"
MOTIF_AMBIGUOUS_TIMEZONE = "FUSEAU_HORAIRE_AMBIGU"
MOTIF_UNREADABLE_VALUE = "VALEUR_ILLISIBLE"

Scope = Tuple[str, Optional[str]]
_EVALUATED: Scope = (SCOPE_EVALUATED, None)
_NOT_APPLICABLE: Scope = (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)

# Espaces XML (définition de normalize-space) — jamais str.strip() sans argument.
XML_WHITESPACE = " \t\r\n"
_XML_WHITESPACE_RUN = re.compile("[ \t\r\n]+")

# Désignation du document dans les messages : fixée par le type du modèle reçu,
# jamais déduite d'un nom de fichier.
_DOCUMENT = "l'avoir"
_DE_DOCUMENT = "de l'avoir"

_XPATH_ROOT = "/cn:CreditNote"


# ============================================================
# Type de document (R16-a)
# ============================================================

@dataclass(frozen=True)
class _DocumentKind:
    """Ce qui, dans une règle commune, dépend du type de document. Le type est
    celui du modèle reçu : jamais un nom de fichier ni une valeur du document."""

    model_type: type
    registry: TemplateRegistry        # templates livrés pour ce type de document
    document: str                     # « l'avoir » / « la facture »
    de_document: str                  # « de l'avoir » / « de la facture »
    feminine: bool                    # accord des formulations qui en dépendent
    line_label: str                   # « ligne d'avoir » / « ligne de facture »
    xpath_root: str                   # racine XML du document
    line_element: str                 # élément de ligne
    # Attributs du modèle (aussi clés de `xml_lines` pour l'en-tête).
    id_attribute: str                 # numéro du document (BT-1)
    type_code_attribute: str          # code de type (BT-3)
    quantity_attribute: str           # quantité d'une ligne (BT-129)
    type_code_element: str
    quantity_element: str
    # Noms de champ publiés dans le rapport (`nom_champ`).
    id_field_name: str
    type_code_field_name: str
    quantity_field_name: str

    @property
    def xpath_seller(self) -> str:
        return self.xpath_root + "/cac:AccountingSupplierParty/cac:Party"

    @property
    def xpath_buyer(self) -> str:
        return self.xpath_root + "/cac:AccountingCustomerParty/cac:Party"

    @property
    def xpath_total(self) -> str:
        return self.xpath_root + "/cac:LegalMonetaryTotal"


_CREDIT_NOTE_KIND = _DocumentKind(
    model_type=CreditNote, registry=EN16931_REGISTRY,
    document=_DOCUMENT, de_document=_DE_DOCUMENT, feminine=False, line_label="ligne d'avoir",
    xpath_root=_XPATH_ROOT, line_element="cac:CreditNoteLine",
    id_attribute="credit_note_id", type_code_attribute="credit_note_type_code",
    quantity_attribute="credited_quantity",
    type_code_element="cbc:CreditNoteTypeCode", quantity_element="cbc:CreditedQuantity",
    id_field_name="Numéro de l'avoir", type_code_field_name="Code de type de l'avoir",
    quantity_field_name="Quantité créditée",
)
_INVOICE_KIND = _DocumentKind(
    model_type=UblInvoice, registry=EN16931_INVOICE_REGISTRY,
    document="la facture", de_document="de la facture", feminine=True, line_label="ligne de facture",
    xpath_root="/ubl:Invoice", line_element="cac:InvoiceLine",
    id_attribute="invoice_id", type_code_attribute="invoice_type_code",
    quantity_attribute="invoiced_quantity",
    type_code_element="cbc:InvoiceTypeCode", quantity_element="cbc:InvoicedQuantity",
    id_field_name="Numéro de la facture", type_code_field_name="Code de type de la facture",
    quantity_field_name="Quantité facturée",
)
_DOCUMENT_KINDS = (_CREDIT_NOTE_KIND, _INVOICE_KIND)


# ============================================================
# Outils communs
# ============================================================

def _require_credit_note(model: object) -> CreditNote:
    if not isinstance(model, CreditNote):
        raise TypeError("CREDIT_NOTE_MODEL_REQUIRED")
    return model


def _document_kind(model: object) -> _DocumentKind:
    """Type de document d'une règle commune : avoir ou facture UBL EN 16931.
    Tout autre modèle est refusé (dont la facture du service historique AIFE),
    avec le code d'erreur d'origine."""
    for kind in _DOCUMENT_KINDS:
        if isinstance(model, kind.model_type):
            return kind
    raise TypeError("CREDIT_NOTE_MODEL_REQUIRED")


def _blank(value: Optional[str]) -> bool:
    """Équivalent de normalize-space(x) = '' sur la valeur du modèle."""
    return value is None or value.strip(XML_WHITESPACE) == ""


def _normalize_space(value: Optional[str]) -> str:
    """Équivalent de normalize-space(x) : espaces XML de bord retirés, suites
    d'espaces XML internes réduites à un espace ; '' pour une valeur absente."""
    if value is None:
        return ""
    return _XML_WHITESPACE_RUN.sub(" ", value).strip(" ")


def _violation(
    rule_id: str, *, bt: str, field_name: str, xpath: str, line: Optional[int],
    variant: Optional[str] = None, values: Optional[dict] = None,
    received: Optional[str] = None, expected: Optional[str] = None,
    kind: _DocumentKind = _CREDIT_NOTE_KIND,
) -> RuleError:
    """Construit la violation et rend son message.

    Le texte (message, recommandation) vient du template de la règle ; il ne
    contient ni identifiant de règle ni chemin XML. Les données techniques sont
    portées par les champs de la violation : `rule_id`, `bt`, `field_name`,
    `xml_tag` (emplacement XML de la donnée) et `line`. `kind` : type du
    document (règles communes) ; par défaut l'avoir."""
    template_id = en16931_template_id(rule_id, variant)
    available = {"document": kind.document, "de_document": kind.de_document}
    if values:
        available.update(values)
    template = kind.registry.get_template(template_id)
    rendered = kind.registry.render(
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


def _header_line(credit_note: CreditNote, key: str) -> Optional[int]:
    return credit_note.xml_lines.get(key)


def _determined(value, code: str):
    """Liste du modèle renseignée par le parser ; None = précondition indisponible."""
    if value is None:
        raise ValueError(code)
    return value


# ============================================================
# Lot 1 — en-tête
# ============================================================

def check_cn_br_02(model: object) -> List[RuleError]:
    """BR-02 — normalize-space(cbc:ID) != '' : numéro du document (BT-1).
    L'élément est obligatoire dans le XSD ; seul un numéro vide ou composé
    d'espaces XML atteint cette règle."""
    kind = _document_kind(model)
    if not _blank(getattr(model, kind.id_attribute)):
        return []
    return [_violation(
        "BR-02", bt="BT-1", field_name=kind.id_field_name,
        xpath=kind.xpath_root + "/cbc:ID", line=_header_line(model, kind.id_attribute), kind=kind,
    )]


def check_cn_br_04(model: object) -> List[RuleError]:
    """BR-04 — normalize-space(cbc:InvoiceTypeCode) != '' or
    normalize-space(cbc:CreditNoteTypeCode) != '' : code de type (BT-3). Chaque
    type de document ne peut porter que son propre élément (XSD)."""
    kind = _document_kind(model)
    if not _blank(getattr(model, kind.type_code_attribute)):
        return []
    return [_violation(
        "BR-04", bt="BT-3", field_name=kind.type_code_field_name,
        xpath=kind.xpath_root + "/" + kind.type_code_element,
        line=_header_line(model, kind.type_code_attribute), kind=kind,
    )]


def check_cn_br_05(model: object) -> List[RuleError]:
    """BR-05 — normalize-space(cbc:DocumentCurrencyCode) != '' : devise (BT-5)."""
    kind = _document_kind(model)
    if not _blank(model.document_currency_code):
        return []
    return [_violation(
        "BR-05", bt="BT-5", field_name="Code de devise du document",
        xpath=kind.xpath_root + "/cbc:DocumentCurrencyCode",
        line=_header_line(model, "document_currency_code"),
        # La recommandation s'accorde avec le nom du document.
        variant="feminin" if kind.feminine else None, kind=kind,
    )]


# ============================================================
# Lot 1 — nom légal des parties (BR-06 / BR-07)
# ============================================================
# Assertion : normalize-space(.../cac:Party/cac:PartyLegalEntity/cbc:RegistrationName) != ''.
# Le XSD autorise plusieurs cac:PartyLegalEntity. En XPath 2.0 (queryBinding
# xslt2), normalize-space() n'accepte qu'une valeur :
#   - aucun RegistrationName dans la partie  → chaîne vide → violation ;
#   - exactement un                          → sa valeur est testée ;
#   - plusieurs                              → erreur de type XPTY0004 :
#     l'assertion officielle n'est pas évaluable. La règle est déclarée NON
#     ÉVALUABLE, sans choisir une occurrence et sans émettre de violation.
# (Vérifié avec un moteur XPath 2.0 sur les fixtures cn_r14_br06_deux_*.)

def _legal_names(party: Optional[CreditNoteParty]) -> List[str]:
    """Texte de chaque cac:PartyLegalEntity/cbc:RegistrationName de la partie."""
    if party is None:
        return []
    return _determined(party.registration_names, "REGISTRATION_NAMES_UNDETERMINED")


def _scope_legal_name(party: Optional[CreditNoteParty]) -> Scope:
    if len(_legal_names(party)) > 1:
        return (SCOPE_NOT_EVALUABLE, MOTIF_MULTIPLE_VALUES)
    return _EVALUATED


def _check_legal_name(rule_id: str, bt: str, label: str, base: str,
                      party: Optional[CreditNoteParty], kind: _DocumentKind) -> List[RuleError]:
    if _scope_legal_name(party)[0] != SCOPE_EVALUATED:
        return []
    names = _legal_names(party)
    if names and not _blank(names[0]):
        return []
    return [_violation(
        rule_id, bt=bt, field_name=label,
        xpath=base + "/cac:PartyLegalEntity/cbc:RegistrationName",
        line=party.source_line if party is not None else None, kind=kind,
    )]


def check_cn_br_06(model: object) -> List[RuleError]:
    """BR-06 — nom du vendeur (BT-27)."""
    kind = _document_kind(model)
    return _check_legal_name("BR-06", "BT-27", "Nom du vendeur", kind.xpath_seller, model.seller, kind)


def check_cn_br_07(model: object) -> List[RuleError]:
    """BR-07 — nom de l'acheteur (BT-44)."""
    kind = _document_kind(model)
    return _check_legal_name("BR-07", "BT-44", "Nom de l'acheteur", kind.xpath_buyer, model.buyer, kind)


# ============================================================
# Lot 1 — adresses (BR-08 / BR-09 / BR-10)
# ============================================================

def _address_presence(party: Optional[CreditNoteParty]) -> bool:
    """Présence de cac:PostalAddress. Partie absente : aucune adresse. Présence
    non déterminée par le parser : précondition indisponible (exception)."""
    if party is None:
        return False
    return _determined(party.postal_address_present, "POSTAL_ADDRESS_PRESENCE_UNDETERMINED")


def check_cn_br_08(model: object) -> List[RuleError]:
    """BR-08 — exists(cac:AccountingSupplierParty/cac:Party/cac:PostalAddress) :
    adresse postale du vendeur (BG-5). Une adresse présente sans code pays
    satisfait BR-08 (le code pays relève de BR-09)."""
    kind = _document_kind(model)
    seller = model.seller
    if _address_presence(seller):
        return []
    return [_violation(
        "BR-08", bt="BG-5", field_name="Adresse postale du vendeur",
        xpath=kind.xpath_seller + "/cac:PostalAddress",
        line=seller.source_line if seller is not None else None, kind=kind,
    )]


def _scope_br_09(document) -> Scope:
    if not _address_presence(document.seller):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_09(model: object) -> List[RuleError]:
    """BR-09 — contexte cac:AccountingSupplierParty/cac:Party/cac:PostalAddress :
    normalize-space(cac:Country/cbc:IdentificationCode) != '' (BT-40).
    Non applicable sans adresse du vendeur (absence signalée par BR-08)."""
    kind = _document_kind(model)
    if _scope_br_09(model)[0] != SCOPE_EVALUATED:
        return []
    seller = model.seller
    if not _blank(seller.country_code):
        return []
    return [_violation(
        "BR-09", bt="BT-40", field_name="Code pays du vendeur",
        xpath=kind.xpath_seller + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        line=seller.postal_address_line, kind=kind,
    )]


def check_cn_br_10(model: object) -> List[RuleError]:
    """BR-10 — exists(cac:AccountingCustomerParty/cac:Party/cac:PostalAddress) :
    adresse postale de l'acheteur (BG-8)."""
    kind = _document_kind(model)
    buyer = model.buyer
    if _address_presence(buyer):
        return []
    return [_violation(
        "BR-10", bt="BG-8", field_name="Adresse postale de l'acheteur",
        xpath=kind.xpath_buyer + "/cac:PostalAddress",
        line=buyer.source_line if buyer is not None else None, kind=kind,
    )]


def _scope_br_11(document) -> Scope:
    if not _address_presence(document.buyer):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_br_11(model: object) -> List[RuleError]:
    """BR-11 — contexte cac:AccountingCustomerParty/cac:Party/cac:PostalAddress :
    normalize-space(cac:Country/cbc:IdentificationCode) != '' (BT-55).
    Non applicable sans adresse de l'acheteur (absence signalée par BR-10).
    R16-a : livrée pour la facture seulement ; elle ne figure pas dans la
    composition de l'avoir et son texte n'existe que dans le registre de la
    facture."""
    kind = _document_kind(model)
    if _scope_br_11(model)[0] != SCOPE_EVALUATED:
        return []
    buyer = model.buyer
    if not _blank(buyer.country_code):
        return []
    return [_violation(
        "BR-11", bt="BT-55", field_name="Code pays de l'acheteur",
        xpath=kind.xpath_buyer + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        line=buyer.postal_address_line, kind=kind,
    )]


# ============================================================
# Lot 2 — totaux du document (BR-12 / BR-13 / BR-14)
# ============================================================
# Contexte officiel : cac:LegalMonetaryTotal ; assertion exists(cbc:X). Un
# montant présent mais vide ou illisible est rejeté par le XSD (type décimal) :
# seule l'absence de l'élément atteint ces règles.
# R16-a, lot 2 : règles communes à l'avoir et à la facture (dans les deux
# schémas, cac:LegalMonetaryTotal n'existe qu'au niveau du document).

def _scope_monetary_total(document) -> Scope:
    if document.monetary_total is None:
        return _NOT_APPLICABLE
    return _EVALUATED


def _check_total_presence(model: object, rule_id: str, bt: str, label: str, tag: str,
                          attribute: str) -> List[RuleError]:
    kind = _document_kind(model)
    if _scope_monetary_total(model)[0] != SCOPE_EVALUATED:
        return []
    total = model.monetary_total
    if getattr(total, attribute) is not None:
        return []
    return [_violation(rule_id, bt=bt, field_name=label, xpath=kind.xpath_total + "/" + tag,
                       line=total.source_line, kind=kind)]


def check_cn_br_12(model: object) -> List[RuleError]:
    """BR-12 — exists(cbc:LineExtensionAmount) : somme des montants nets de lignes (BT-106)."""
    return _check_total_presence(
        model, "BR-12", "BT-106", "Somme des montants nets de lignes", "cbc:LineExtensionAmount",
        "line_extension_amount")


def check_cn_br_13(model: object) -> List[RuleError]:
    """BR-13 — exists(cbc:TaxExclusiveAmount) : montant total hors TVA (BT-109)."""
    return _check_total_presence(
        model, "BR-13", "BT-109", "Montant total hors TVA", "cbc:TaxExclusiveAmount",
        "tax_exclusive_amount")


def check_cn_br_14(model: object) -> List[RuleError]:
    """BR-14 — exists(cbc:TaxInclusiveAmount) : montant total TTC (BT-112)."""
    return _check_total_presence(
        model, "BR-14", "BT-112", "Montant total TTC", "cbc:TaxInclusiveAmount",
        "tax_inclusive_amount")


# ============================================================
# Lot 2 — ventilations de TVA (BR-45 / BR-47 / BR-48)
# ============================================================
# Contexte officiel : cac:TaxTotal/cac:TaxSubtotal — chaque ventilation de
# CHAQUE cac:TaxTotal du document : totaux de niveau document (devise du
# document, devise de comptabilisation), mais aussi cac:TaxTotal porté par une
# ligne d'avoir ou par un élément imbriqué, que le XSD autorise. Une violation
# par ventilation fautive ; aucune occurrence n'est laissée de côté.
# R16-a, lot 3 : règles communes à l'avoir et à la facture (règle de contexte
# ligne 219 du fichier source, assertions lignes 220, 222 et 223). Le contexte
# ne dépend pas du type de document ; pour une facture, il vise de même le
# cac:TaxTotal d'une ligne de facture, d'une remise ou charge, ou d'un élément
# imbriqué (`all_tax_totals` du modèle : chaque cac:TaxTotal du document).
# Dans le pattern, aucune règle antérieure à la ligne 219 ne vise un élément
# cac:TaxSubtotal : chaque ventilation est bien traitée par cette règle.

def _all_tax_totals(document) -> List[CreditNoteTaxTotal]:
    return _determined(document.all_tax_totals, "TAX_TOTALS_UNDETERMINED")


def _breakdowns(document, totals: Optional[List[CreditNoteTaxTotal]] = None,
                ) -> Iterator[Tuple[str, str, CreditNoteTaxSubtotal]]:
    """(emplacement XML, désignation, ventilation) pour chaque cac:TaxSubtotal des
    totaux de TVA donnés (par défaut : tous ceux du document)."""
    kind = _document_kind(document)
    if totals is None:
        totals = _all_tax_totals(document)
    document_level = [t for t in totals if t.location is None or t.location.document_level]
    for tax_total in totals:
        location = tax_total.location
        if location is None or location.document_level:
            position = 1 + next(i for i, t in enumerate(document_level) if t is tax_total)
            base = location.path if location is not None else f"{kind.xpath_root}/cac:TaxTotal[{position}]"
            suffix = f" du total de TVA n° {position}" if len(document_level) > 1 else ""
        elif location.credit_note_line is not None:
            base, suffix = location.path, f" de la {kind.line_label} n° {location.credit_note_line}"
        else:
            base, suffix = location.path, " d'un total de TVA placé hors de l'en-tête"
        several = len(tax_total.subtotals) > 1
        for index, subtotal in enumerate(tax_total.subtotals, 1):
            xpath = f"{base}/cac:TaxSubtotal[{index}]" if several else f"{base}/cac:TaxSubtotal"
            yield xpath, f"n° {index}{suffix}", subtotal


def _scope_breakdowns(document) -> Scope:
    if not any(tax_total.subtotals for tax_total in _all_tax_totals(document)):
        return _NOT_APPLICABLE
    return _EVALUATED


def _is_vat_scheme(scheme_id: Optional[str]) -> bool:
    """cac:TaxScheme/normalize-space(upper-case(cbc:ID)) = 'VAT'."""
    return _normalize_space(scheme_id).upper() == "VAT"


def check_cn_br_45(model: object) -> List[RuleError]:
    """BR-45 — exists(cbc:TaxableAmount) : base imposable de chaque ventilation (BT-116).
    R16-a, lot 3 : règle commune à l'avoir et à la facture (assertion ligne 220)."""
    kind = _document_kind(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _breakdowns(model):
        if subtotal.taxable_amount is None:
            errors.append(_violation(
                "BR-45", bt="BT-116", field_name="Base imposable de la ventilation de TVA",
                xpath=xpath + "/cbc:TaxableAmount", line=subtotal.source_line,
                values={"occurrence": "ventilation de TVA " + label}, kind=kind,
            ))
    return errors


def check_cn_br_47(model: object) -> List[RuleError]:
    """BR-47 — exists(cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/cbc:ID) :
    code de catégorie de TVA de chaque ventilation (BT-118). Violée si
    l'élément cbc:ID est absent, ou si la catégorie n'est pas rattachée au
    régime « VAT ». Un cbc:ID présent mais vide satisfait l'existence (le
    contenu du code d'une ventilation relève de BR-CL-17, hors périmètre).
    R16-a, lot 3 : règle commune à l'avoir et à la facture (assertion ligne 222)."""
    kind = _document_kind(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _breakdowns(model):
        category = subtotal.category
        scheme_id = category.tax_scheme_id if category is not None else None
        if not _is_vat_scheme(scheme_id):
            variant, received = "regime", scheme_id
        elif category.category_id is None:
            variant, received = "absent", None
        else:
            continue
        errors.append(_violation(
            "BR-47", bt="BT-118", field_name="Code de catégorie de TVA de la ventilation",
            xpath=xpath + "/cac:TaxCategory/cbc:ID", line=subtotal.source_line,
            variant=variant, values={"occurrence": "ventilation de TVA " + label}, received=received, kind=kind,
        ))
    return errors


def check_cn_br_48(model: object) -> List[RuleError]:
    """BR-48 — exists(cac:TaxCategory[VAT]/cbc:Percent) or cac:TaxCategory[VAT]/normalize-space(cbc:ID)='O' :
    taux de TVA de chaque ventilation (BT-119), sauf catégorie O.
    R16-a, lot 3 : règle commune à l'avoir et à la facture (assertion ligne 223)."""
    kind = _document_kind(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _breakdowns(model):
        category = subtotal.category
        scheme_id = category.tax_scheme_id if category is not None else None
        if not _is_vat_scheme(scheme_id):
            variant, received = "regime", scheme_id
        elif category.percent_raw is not None or _normalize_space(category.category_id) == "O":
            continue
        else:
            variant, received = "absent", None
        errors.append(_violation(
            "BR-48", bt="BT-119", field_name="Taux de TVA de la ventilation",
            xpath=xpath + "/cac:TaxCategory/cbc:Percent", line=subtotal.source_line,
            variant=variant, values={"occurrence": "ventilation de TVA " + label}, received=received, kind=kind,
        ))
    return errors


# ============================================================
# Lot 3 — lignes d'avoir (BR-21 / BR-22 / BR-24 / BR-25 / BR-26)
# ============================================================
# Contexte officiel : cac:CreditNoteLine (chaque ligne d'avoir de niveau
# document ; une sous-ligne porte un autre nom et n'est pas visée). Une
# violation par ligne fautive et par règle.
#
# R16-a, lot 4 : BR-21, BR-22, BR-25 et BR-26 deviennent communes à l'avoir et
# à la facture ; BR-24 reste propre à l'avoir (voir plus bas). Fichier source
# EN16931-UBL-validation-preprocessed.sch, pattern UBL-model, règle de contexte
# « cac:InvoiceLine | cac:CreditNoteLine » (ligne 138) :
#   BR-21 (ligne 139)  normalize-space(cbc:ID) != ''
#   BR-22 (ligne 140)  exists(cbc:InvoicedQuantity) or exists(cbc:CreditedQuantity)
#   BR-23 (ligne 141)  exists(cbc:InvoicedQuantity/@unitCode) or exists(cbc:CreditedQuantity/@unitCode)
#   BR-24 (ligne 142)  exists(cbc:LineExtensionAmount)        [avoir seulement]
#   BR-25 (ligne 143)  normalize-space(cac:Item/cbc:Name) != ''
#   BR-26 (ligne 144)  exists(cac:Price/cbc:PriceAmount)
# Trois distinctions, comme au lot 3 :
#   1. profondeur — le contexte « cac:InvoiceLine » est relatif : il vise TOUTE
#      cac:InvoiceLine du document, y compris une ligne imbriquée (le schéma
#      UBL 2.1 en admet dans un cac:GoodsItem, par exemple
#      /ubl:Invoice/cac:Delivery/cac:Shipment/cac:GoodsItem/cac:InvoiceLine).
#      Pour une facture, les règles lisent donc `all_lines` et publient
#      l'emplacement réel de la ligne. Une cac:SubInvoiceLine est un autre
#      élément : elle n'est pas visée. Pour un avoir, rien ne change : les
#      règles lisent les lignes de niveau document de son modèle ;
#   2. ordre des règles du pattern — un nœud n'est traité que par la première
#      règle dont le contexte lui correspond. Relevé : les règles qui précèdent
#      la ligne 138 ont pour contexte cac:AdditionalDocumentReference (ligne
#      24), cbc:EndpointID de l'acheteur (27), cac:PostalAddress de l'acheteur
#      (30), cbc:PrimaryAccountNumberID (33), cac:Address d'un lieu de
#      livraison (36), les cac:AllowanceCharge enfants de la racine (39 et 48),
#      cac:LegalMonetaryTotal (57) et la racine (76). Aucune ne capte une
#      cac:InvoiceLine : chaque ligne est bien traitée par la règle 138 ;
#   3. existence et contenu — BR-21 et BR-25 comparent un contenu
#      (normalize-space(x) != '' : un élément absent, vide ou fait d'espaces
#      XML viole la règle) ; BR-22, BR-23, BR-24 et BR-26 testent une existence
#      (un élément présent, même vide, satisfait la règle ; un attribut
#      unitCode vide existe).
# Dans une facture, le schéma n'admet pas cbc:CreditedQuantity dans une
# cac:InvoiceLine (et réciproquement) : chaque type de document ne lit que sa
# propre quantité. Il impose cbc:ID, cbc:LineExtensionAmount et cac:Item dans
# toute cac:InvoiceLine, de niveau document ou imbriquée, et cbc:PriceAmount
# dans tout cac:Price : après le XSD, BR-21 n'est violée que par un identifiant
# vide, BR-26 que par l'absence de cac:Price.
# BR-24 ne peut donc jamais être violée par une facture : elle est interceptée
# par le XSD, comme BR-03, BR-15, BR-16, BR-31, BR-36, BR-46 et BR-49, et n'est
# pas livrée pour la facture (elle ne figure pas dans sa composition, et son
# texte n'est pas repris dans son registre). Sa fonction garde sa lecture
# d'origine et n'accepte que l'avoir, comme les autres règles propres à l'avoir.
# BR-23 est écrite de la même façon, pour les deux types de document, mais
# n'est livrée que pour la facture (son texte n'existe que dans le registre de
# la facture).

# Désignation d'une ligne de facture qui n'est pas de niveau document.
_NESTED_LINE = "placée à l'intérieur d'un autre élément"


def _line_label(position: int, line, kind: _DocumentKind = _CREDIT_NOTE_KIND) -> str:
    """« ligne d'avoir n° 2 », suivie de son identifiant lorsqu'il est lisible
    et différent de sa position. `kind` : type du document ; par défaut l'avoir."""
    identifier = _normalize_space(line.line_id)
    label = f"{kind.line_label} n° {position}"
    if identifier and identifier != str(position):
        label += f" (identifiant « {identifier} »)"
    return label


def _credit_note_lines(credit_note: CreditNote) -> Iterator[Tuple[str, str, CreditNoteLine]]:
    """(emplacement XML, désignation, ligne) pour chaque cac:CreditNoteLine, dans l'ordre du document."""
    several = len(credit_note.lines) > 1
    for position, line in enumerate(credit_note.lines, 1):
        xpath = f"{_XPATH_ROOT}/cac:CreditNoteLine[{position}]" if several else f"{_XPATH_ROOT}/cac:CreditNoteLine"
        yield xpath, _line_label(position, line), line


def _ordinal(position: int) -> str:
    """« 1re », « 2e », « 3e »… (accord au féminin : une ligne)."""
    return "1re" if position == 1 else f"{position}e"


def _invoice_lines(invoice: UblInvoice) -> List[Tuple[str, str, object]]:
    """(emplacement XML réel, désignation, ligne) pour chaque cac:InvoiceLine du
    document : les lignes de niveau document, puis les lignes imbriquées.

    Une ligne de niveau document est désignée comme une ligne d'avoir (« ligne
    de facture n° 2 », avec son identifiant s'il diffère de sa position). Une
    ligne imbriquée n'a pas de position parmi les lignes de la facture : elle
    est désignée par sa situation (« ligne de facture placée à l'intérieur d'un
    autre élément »), précédée de son rang lorsque le document en porte
    plusieurs (« 2e ligne de facture placée… »), et suivie de son identifiant
    lorsqu'il est lisible. L'emplacement publié est le chemin réel de la ligne
    (`location.path`) ; sans emplacement connu (modèle construit sans parser),
    il est reconstitué pour une ligne de niveau document, et laissé général
    pour une ligne imbriquée."""
    kind = _INVOICE_KIND
    base = f"{kind.xpath_root}/{kind.line_element}"
    entries: List[Tuple[str, str, object]] = []
    several = len(invoice.lines) > 1
    for position, line in enumerate(invoice.lines, 1):
        xpath = line.location.path if line.location is not None else (f"{base}[{position}]" if several else base)
        entries.append((xpath, _line_label(position, line, kind), line))
    nested = list(invoice.nested_lines)
    for position, line in enumerate(nested, 1):
        label = f"{kind.line_label} {_NESTED_LINE}"
        if len(nested) > 1:
            label = f"{_ordinal(position)} {label}"
        identifier = _normalize_space(line.line_id)
        if identifier:
            label += f" (identifiant « {identifier} »)"
        xpath = line.location.path if line.location is not None else f"{kind.xpath_root}//{kind.line_element}"
        entries.append((xpath, label, line))
    return entries


def _document_lines(document) -> List[Tuple[str, str, object]]:
    """Lignes visées par les règles de ligne : pour une facture, toute
    cac:InvoiceLine du document ; pour un avoir, ses lignes de niveau document
    (lecture d'origine, inchangée)."""
    if _document_kind(document) is _INVOICE_KIND:
        return _invoice_lines(document)
    return list(_credit_note_lines(document))


def _scope_lines(document) -> Scope:
    if not _document_lines(document):
        return _NOT_APPLICABLE
    return _EVALUATED


def _line_violation(rule_id: str, bt: str, field_name: str, tag: str, xpath: str, label: str,
                    line, kind: _DocumentKind = _CREDIT_NOTE_KIND, variant: Optional[str] = None,
                    source_line: Optional[int] = None) -> RuleError:
    """Violation d'une règle de ligne. `source_line` : ligne XML publiée, par
    défaut celle de la ligne du document."""
    return _violation(
        rule_id, bt=bt, field_name=field_name, xpath=xpath + "/" + tag,
        line=line.source_line if source_line is None else source_line,
        variant=variant, values={"ligne": label}, kind=kind,
    )


def check_cn_br_21(model: object) -> List[RuleError]:
    """BR-21 — normalize-space(cbc:ID) != '' : identifiant de chaque ligne (BT-126).
    R16-a, lot 4 : règle commune à l'avoir et à la facture (assertion ligne 139)."""
    kind = _document_kind(model)
    return [
        _line_violation("BR-21", "BT-126", "Identifiant de ligne", "cbc:ID", xpath, label, line, kind)
        for xpath, label, line in _document_lines(model) if _blank(line.line_id)
    ]


def check_cn_br_22(model: object) -> List[RuleError]:
    """BR-22 — exists(cbc:InvoicedQuantity) or exists(cbc:CreditedQuantity) :
    quantité de chaque ligne (BT-129), créditée pour un avoir, facturée pour
    une facture. Un élément présent, même vide, satisfait la règle.
    R16-a, lot 4 : règle commune à l'avoir et à la facture (assertion ligne
    140) ; la recommandation nomme la quantité du type de document (formulation
    propre à la facture)."""
    kind = _document_kind(model)
    return [
        _line_violation("BR-22", "BT-129", kind.quantity_field_name, kind.quantity_element, xpath, label, line, kind,
                        variant="facture" if kind is _INVOICE_KIND else None)
        for xpath, label, line in _document_lines(model) if getattr(line, kind.quantity_attribute) is None
    ]


def check_br_23(model: object) -> List[RuleError]:
    """BR-23 — exists(cbc:InvoicedQuantity/@unitCode) or
    exists(cbc:CreditedQuantity/@unitCode) : unité de mesure de la quantité de
    chaque ligne (BT-130). L'attribut doit exister ; un attribut vide existe.
    Quantité absente : l'attribut n'existe pas non plus, la règle est violée
    (comme BR-22) et le message dit que la quantité manque.
    R16-a, lot 4 : livrée pour la facture seulement (assertion ligne 141 du
    fichier source) ; elle ne figure pas dans la composition de l'avoir et son
    texte n'existe que dans le registre de la facture."""
    kind = _document_kind(model)
    field_name = "Unité de mesure de la " + kind.quantity_field_name[0].lower() + kind.quantity_field_name[1:]
    errors: List[RuleError] = []
    for xpath, label, line in _document_lines(model):
        quantity = getattr(line, kind.quantity_attribute)
        if quantity is not None and quantity.unit_code is not None:
            continue
        errors.append(_line_violation(
            "BR-23", "BT-130", field_name, kind.quantity_element + "/@unitCode", xpath, label, line, kind,
            variant="operande" if quantity is None else "absente",
            # Quantité présente : sa propre ligne XML ; sinon celle de la ligne du document.
            source_line=quantity.source_line if quantity is not None else None,
        ))
    return errors


def check_cn_br_24(model: object) -> List[RuleError]:
    """BR-24 — exists(cbc:LineExtensionAmount) : montant net de chaque ligne (BT-131).
    Règle de l'avoir seulement : pour une facture, le schéma impose cet élément
    dans toute cac:InvoiceLine (interception par le XSD) ; la règle n'est pas
    livrée pour la facture et refuse son modèle."""
    credit_note = _require_credit_note(model)
    return [
        _line_violation("BR-24", "BT-131", "Montant net de ligne", "cbc:LineExtensionAmount", xpath, label, line)
        for xpath, label, line in _credit_note_lines(credit_note) if line.line_extension_amount is None
    ]


def check_cn_br_25(model: object) -> List[RuleError]:
    """BR-25 — normalize-space(cac:Item/cbc:Name) != '' : nom de l'article (BT-153).
    R16-a, lot 4 : règle commune à l'avoir et à la facture (assertion ligne 143)."""
    kind = _document_kind(model)
    return [
        _line_violation("BR-25", "BT-153", "Nom de l'article", "cac:Item/cbc:Name", xpath, label, line, kind)
        for xpath, label, line in _document_lines(model) if _blank(line.item_name)
    ]


def check_cn_br_26(model: object) -> List[RuleError]:
    """BR-26 — exists(cac:Price/cbc:PriceAmount) : prix net unitaire (BT-146). Un
    cac:Price présent sans cbc:PriceAmount est rejeté par le XSD : seule
    l'absence de cac:Price atteint cette règle.
    R16-a, lot 4 : règle commune à l'avoir et à la facture (assertion ligne 144)."""
    kind = _document_kind(model)
    return [
        _line_violation("BR-26", "BT-146", "Prix net unitaire de l'article", "cac:Price/cbc:PriceAmount",
                        xpath, label, line, kind)
        for xpath, label, line in _document_lines(model) if line.price_amount is None
    ]


# ============================================================
# Lot 4 — période de facturation (BR-29)
# ============================================================
# Contexte officiel : cac:InvoicePeriod. Dans le même pattern, une règle
# antérieure prend en charge cac:CreditNoteLine/cac:InvoicePeriod (BR-30, non
# livrée) : par priorité Schematron, BR-29 ne s'applique donc PAS à la période
# portée directement par une ligne d'avoir. Elle vise chaque autre
# cac:InvoicePeriod du document (niveau document, le XSD en autorise
# plusieurs, et éléments imbriqués).
# Assertion : (exists(EndDate) and exists(StartDate) and xs:date(EndDate) >= xs:date(StartDate))
#             or not(exists(StartDate)) or not(exists(EndDate)).
# Les dates sont des xs:date valides (garanti par le XSD). La comparaison de
# deux xs:date dont une seule porte un fuseau horaire dépend du fuseau
# implicite du moteur : elle n'est pas évaluable sans ambiguïté — la règle est
# alors déclarée NON ÉVALUABLE et n'émet rien.

_XS_DATE = re.compile(r"(-?)(\d{4,})-(\d{2})-(\d{2})(Z|[+-]\d{2}:\d{2})?")


def _xs_date(text: Optional[str]) -> Optional[Tuple[Tuple[int, int, int], Optional[int]]]:
    """((année, mois, jour), décalage en minutes ou None) d'un xs:date ; None si illisible."""
    match = _XS_DATE.fullmatch(_normalize_space(text))
    if match is None:
        return None
    sign, year, month, day, zone = match.groups()
    date = (-int(year) if sign else int(year), int(month), int(day))
    if zone is None:
        return date, None
    if zone == "Z":
        return date, 0
    offset = int(zone[1:3]) * 60 + int(zone[4:6])
    return date, -offset if zone[0] == "-" else offset


def _billing_periods(credit_note: CreditNote) -> List[Tuple[str, str, DocumentPeriod]]:
    """(emplacement XML, désignation, période) pour chaque cac:InvoicePeriod visé
    par BR-29 : tous ceux du document sauf la période directe d'une ligne."""
    periods = [
        period for period in _determined(credit_note.all_periods, "PERIODS_UNDETERMINED")
        if not (period.location is not None and period.location.direct_child_of_line)
    ]
    document_level = [p for p in periods if p.location is None or p.location.document_level]
    entries = []
    for period in periods:
        location = period.location
        if location is None or location.document_level:
            position = 1 + next(i for i, p in enumerate(document_level) if p is period)
            label = f"n° {position} {_DE_DOCUMENT}" if len(document_level) > 1 else _DE_DOCUMENT
        else:
            label = f"d'un élément placé hors de l'en-tête {_DE_DOCUMENT}"
        xpath = location.path if location is not None else _XPATH_ROOT + "/cac:InvoicePeriod"
        entries.append((xpath, label, period))
    return entries


def _period_bounds(period: DocumentPeriod):
    """None si la période n'a pas ses deux dates ; sinon (début, fin) comparables,
    ou un motif de non-évaluation (chaîne)."""
    if period.start_date is None or period.end_date is None:
        return None
    start, end = _xs_date(period.start_date), _xs_date(period.end_date)
    if start is None or end is None:
        return MOTIF_UNREADABLE_VALUE
    (start_date, start_zone), (end_date, end_zone) = start, end
    if (start_zone is None) != (end_zone is None):
        return MOTIF_AMBIGUOUS_TIMEZONE
    if start_zone is None:
        return start_date, end_date
    try:
        instants = tuple(
            datetime.date(*date).toordinal() * 1440 - zone
            for date, zone in ((start_date, start_zone), (end_date, end_zone)))
    except ValueError:
        return MOTIF_UNREADABLE_VALUE
    return instants


def _scope_br_29(credit_note: CreditNote) -> Scope:
    periods = [period for _xpath, _label, period in _billing_periods(credit_note)]
    if not periods:
        return _NOT_APPLICABLE
    for period in periods:
        bounds = _period_bounds(period)
        if isinstance(bounds, str):
            return (SCOPE_NOT_EVALUABLE, bounds)
    return _EVALUATED


def check_cn_br_29(model: object) -> List[RuleError]:
    """BR-29 — la date de fin d'une période de facturation (BT-74) est postérieure
    ou égale à sa date de début (BT-73)."""
    credit_note = _require_credit_note(model)
    if _scope_br_29(credit_note)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for xpath, label, period in _billing_periods(credit_note):
        bounds = _period_bounds(period)
        if bounds is None:
            continue                                  # une seule date : assertion satisfaite
        start, end = bounds
        if end < start:
            errors.append(_violation(
                "BR-29", bt="BT-74", field_name="Date de fin de la période de facturation",
                xpath=xpath + "/cbc:EndDate", line=period.source_line,
                values={"periode": label, "start_date": _normalize_space(period.start_date),
                        "end_date": _normalize_space(period.end_date)},
                received=_normalize_space(period.end_date),
            ))
    return errors


# ============================================================
# Lot 4 — devise de TVA (BR-53)
# ============================================================
# every $taxcurrency in cbc:TaxCurrencyCode satisfies
#   exists(//cac:TaxTotal/cbc:TaxAmount[@currencyID=$taxcurrency]).
# La valeur de cbc:TaxCurrencyCode est comparée telle quelle (texte brut) à
# l'attribut currencyID du montant de CHAQUE cac:TaxTotal du document
# (« // » : où qu'il soit).

def _scope_br_53(credit_note: CreditNote) -> Scope:
    if credit_note.tax_currency_code is None:
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_53(model: object) -> List[RuleError]:
    """BR-53 — si une devise de TVA (BT-6) est indiquée, un montant total de TVA
    exprimé dans cette devise (BT-111) est présent."""
    credit_note = _require_credit_note(model)
    if _scope_br_53(credit_note)[0] != SCOPE_EVALUATED:
        return []
    currency = credit_note.tax_currency_code
    amounts = [total.tax_amount for total in _all_tax_totals(credit_note) if total.tax_amount is not None]
    if any(True for amount in amounts if amount.currency_id == currency):
        return []
    return [_violation(
        "BR-53", bt="BT-6", field_name="Devise de comptabilisation de la TVA",
        xpath=_XPATH_ROOT + "/cbc:TaxCurrencyCode", line=_header_line(credit_note, "tax_currency_code"),
        values={"tax_currency": currency}, received=currency,
    )]


# ============================================================
# Lot 4 — moyens de paiement (BR-50, UBL-SR-44, UBL-SR-47, BR-CL-16)
# ============================================================
# Chaque cac:PaymentMeans, cbc:PaymentID et cbc:PaymentMeansCode du document
# est lu, où qu'il soit. Les comparaisons de BR-50, UBL-SR-44 et UBL-SR-47
# portent sur les valeurs telles que déclarées (égalité de chaînes, sans
# normalisation), comme dans les assertions.
#
# R16-a, lot 5 : BR-50 devient commune à l'avoir et à la facture. Fichier
# source EN16931-UBL-validation-preprocessed.sch, pattern UBL-model, règle de
# contexte (ligne 189)
#   cac:PaymentMeans[cbc:PaymentMeansCode='30' or cbc:PaymentMeansCode='58']/cac:PayeeFinancialAccount
# assertion BR-50 (ligne 190) :
#   normalize-space(cbc:ID) != ''
# Trois distinctions, comme aux lots 3 et 4 :
#   1. profondeur — le contexte est relatif : il vise le compte à créditer de
#      TOUT cac:PaymentMeans du document, où qu'il soit (le schéma UBL 2.1 en
#      admet aussi à l'intérieur d'un cac:AllowanceCharge). Les deux modèles
#      portent `payment_means` : chaque cac:PaymentMeans du document, avec son
#      emplacement réel ;
#   2. ordre des règles du pattern — un nœud n'est traité que par la première
#      règle dont le contexte lui correspond. Relevé : les règles qui précèdent
#      la ligne 189 ont pour contexte cac:AdditionalDocumentReference (ligne
#      24), cbc:EndpointID de l'acheteur (27), cac:PostalAddress de l'acheteur
#      (30), cbc:PrimaryAccountNumberID d'un cac:CardAccount (33), cac:Address
#      d'un lieu de livraison (36), les cac:AllowanceCharge enfants de la racine
#      (39 et 48), cac:LegalMonetaryTotal (57), la racine (76), les lignes
#      (138), les cac:AllowanceCharge d'une ligne (150 et 158), cac:InvoicePeriod
#      (166 et 170), cac:AdditionalItemProperty (174), cbc:ItemClassificationCode
#      (177), cbc:ID d'un cac:StandardItemIdentification (180), cbc:Note de
#      niveau document (183) et cac:PayeeParty (186). Aucune ne capte un
#      cac:PayeeFinancialAccount : chaque compte à créditer d'un virement est
#      bien traité par la règle 189 ;
#   3. existence et contenu — « cbc:PaymentMeansCode='30' » compare la valeur
#      telle qu'écrite à une chaîne : « 30 » entouré d'espaces n'est pas « 30 »
#      (aucune normalisation), le moyen de paiement n'est alors pas visé ;
#      l'identifiant du compte est comparé par son contenu (normalize-space :
#      absent, vide ou fait d'espaces XML, il viole la règle ; un espace
#      insécable est une valeur).
# Le schéma impose un cbc:PaymentMeansCode et un seul par cac:PaymentMeans, et
# n'admet qu'un cac:PayeeFinancialAccount, dont le cbc:ID est facultatif : la
# violation est atteignable après le XSD. Pour un avoir, rien ne change (même
# lecture, même texte, mêmes emplacements) ; la facture reprend le gabarit de
# l'avoir, qui ne nomme pas le document.

_CREDIT_TRANSFER_CODES = ("30", "58")


def _payment_means(document) -> List[Tuple[str, str, PaymentMeans]]:
    """(emplacement XML, désignation, moyen de paiement) pour chaque cac:PaymentMeans."""
    kind = _document_kind(document)
    means_list = _determined(document.payment_means, "PAYMENT_MEANS_UNDETERMINED")
    entries = []
    for index, means in enumerate(means_list, 1):
        if means.location is not None:
            xpath = means.location.path
        else:
            base = f"{kind.xpath_root}/cac:PaymentMeans"
            xpath = f"{base}[{index}]" if len(means_list) > 1 else base
        entries.append((xpath, f"moyen de paiement n° {index}", means))
    return entries


def _transfer_accounts(document) -> List[Tuple[str, str, PaymentMeans]]:
    """Contexte de BR-50 : cac:PaymentMeans[code '30' ou '58']/cac:PayeeFinancialAccount."""
    return [
        entry for entry in _payment_means(document)
        if entry[2].code_raw in _CREDIT_TRANSFER_CODES and entry[2].payee_account_present
    ]


def _scope_br_50(document) -> Scope:
    if not _transfer_accounts(document):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_50(model: object) -> List[RuleError]:
    """BR-50 — normalize-space(cbc:ID) != '' pour le compte de paiement (BT-84)
    d'un virement (code 30 ou 58). Sans cac:PayeeFinancialAccount, la règle
    n'a pas de contexte (non applicable).
    R16-a, lot 5 : règle commune à l'avoir et à la facture (assertion ligne 190)."""
    kind = _document_kind(model)
    errors: List[RuleError] = []
    for xpath, label, means in _transfer_accounts(model):
        if _blank(means.payee_account_id):
            errors.append(_violation(
                "BR-50", bt="BT-84", field_name="Identifiant du compte de paiement",
                xpath=xpath + "/cac:PayeeFinancialAccount/cbc:ID",
                line=means.payee_account_line, values={"moyen": label}, kind=kind,
            ))
    return errors


def _distinct(values: List[str]) -> List[str]:
    return list(dict.fromkeys(values))


def _quoted(values: List[str]) -> str:
    return ", ".join(f"« {value} »" for value in values)


def _first_payment_line(credit_note: CreditNote) -> Optional[int]:
    means_list = _determined(credit_note.payment_means, "PAYMENT_MEANS_UNDETERMINED")
    return means_list[0].source_line if means_list else None


def check_cn_ubl_sr_44(model: object) -> List[RuleError]:
    """UBL-SR-44 — count(//cbc:PaymentID[not(preceding::cbc:PaymentID/. = .)]) <= 1 :
    au plus une référence de paiement distincte (BT-83) dans tout le document."""
    credit_note = _require_credit_note(model)
    distinct = _distinct(_determined(credit_note.all_payment_ids, "PAYMENT_IDS_UNDETERMINED"))
    if len(distinct) <= 1:
        return []
    return [_violation(
        "UBL-SR-44", bt="BT-83", field_name="Référence de paiement",
        xpath=_XPATH_ROOT + "/cac:PaymentMeans/cbc:PaymentID", line=_first_payment_line(credit_note),
        values={"values": _quoted(distinct)}, received=_quoted(distinct),
    )]


def check_cn_ubl_sr_47(model: object) -> List[RuleError]:
    """UBL-SR-47 — count(//cbc:PaymentMeansCode[not(preceding::cbc:PaymentMeansCode/. = .)]) <= 1 :
    tous les moyens de paiement portent le même code (BT-81)."""
    credit_note = _require_credit_note(model)
    distinct = _distinct(_determined(credit_note.all_payment_means_codes, "PAYMENT_MEANS_CODES_UNDETERMINED"))
    if len(distinct) <= 1:
        return []
    return [_violation(
        "UBL-SR-47", bt="BT-81", field_name="Code de moyen de paiement",
        xpath=_XPATH_ROOT + "/cac:PaymentMeans/cbc:PaymentMeansCode", line=_first_payment_line(credit_note),
        values={"values": _quoted(distinct)}, received=_quoted(distinct),
    )]


# ============================================================
# Lot 4 — listes de codes (BR-CL-16, BR-CL-18)
# ============================================================
# Valeurs recopiées à l'identique des assertions BR-CL-16 et BR-CL-18 des
# artefacts CEN 1.3.16 (EN16931-UBL-validation-preprocessed.sch, EUPL 1.2).
# L'édition UNTDID correspondante n'est pas établie par ces artefacts
# (réserve R-CL) : les règles vérifient l'appartenance à la liste de
# l'assertion 1.3.16, rien de plus.
# Test officiel : not(contains(normalize-space(.), ' '))
#                 and contains(' <liste> ', concat(' ', normalize-space(.), ' ')).

CODE_LIST_BR_CL_16_ID = "EN16931_1_3_16_BR_CL_16_UNCL4461"
CODE_LIST_BR_CL_18_ID = "EN16931_1_3_16_BR_CL_18_UNCL5305"

CODE_LIST_BR_CL_16: frozenset = frozenset(
    "1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 "
    "31 32 33 34 35 36 37 38 39 40 41 42 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 58 59 60 "
    "61 62 63 64 65 66 67 68 69 70 74 75 76 77 78 91 92 93 94 95 96 97 98 ZZZ".split(" ")
)
CODE_LIST_BR_CL_18: frozenset = frozenset("AE L M E S Z G O K B".split(" "))


def _in_code_list(raw: Optional[str], code_list: frozenset) -> bool:
    value = _normalize_space(raw)
    return " " not in value and value in code_list


def _scope_br_cl_16(credit_note: CreditNote) -> Scope:
    if not any(means.code_raw is not None for _x, _l, means in _payment_means(credit_note)):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_cl_16(model: object) -> List[RuleError]:
    """BR-CL-16 — contexte cac:PaymentMeans/cbc:PaymentMeansCode : code de la liste UNCL4461."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, means in _payment_means(credit_note):
        if means.code_raw is None or _in_code_list(means.code_raw, CODE_LIST_BR_CL_16):
            continue
        errors.append(_violation(
            "BR-CL-16", bt="BT-81", field_name="Code de moyen de paiement",
            xpath=xpath + "/cbc:PaymentMeansCode", line=means.source_line,
            values={"moyen": label, "code": _normalize_space(means.code_raw)}, received=means.code_raw,
        ))
    return errors


def _classified_categories(credit_note: CreditNote) -> List[Tuple[str, str, TaxCategoryOccurrence]]:
    """Contexte de BR-CL-18 : cac:ClassifiedTaxCategory/cbc:ID — chaque catégorie
    d'article du document qui porte un code (un article peut en déclarer plusieurs)."""
    occurrences = [
        occurrence for occurrence in _determined(
            credit_note.classified_tax_category_codes, "TAX_CATEGORY_CODES_UNDETERMINED")
        if occurrence.code is not None
    ]
    entries = []
    for occurrence in occurrences:
        location = occurrence.location
        if location is not None and location.credit_note_line is not None:
            label = f"de l'article de la ligne d'avoir n° {location.credit_note_line}"
        else:
            label = f"d'un article {_DE_DOCUMENT}"
        xpath = (location.path if location is not None
                 else _XPATH_ROOT + "/cac:CreditNoteLine/cac:Item/cac:ClassifiedTaxCategory") + "/cbc:ID"
        entries.append((xpath, label, occurrence))
    return entries


def _scope_br_cl_18(credit_note: CreditNote) -> Scope:
    if not _classified_categories(credit_note):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_cl_18(model: object) -> List[RuleError]:
    """BR-CL-18 — contexte cac:ClassifiedTaxCategory/cbc:ID : code de la liste UNCL5305."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, occurrence in _classified_categories(credit_note):
        if _in_code_list(occurrence.code, CODE_LIST_BR_CL_18):
            continue
        errors.append(_violation(
            "BR-CL-18", bt="BT-151", field_name="Code de catégorie de TVA de l'article",
            xpath=xpath, line=occurrence.location.line if occurrence.location is not None else None,
            values={"article": label, "code": _normalize_space(occurrence.code)}, received=occurrence.code,
        ))
    return errors


# ============================================================
# Lot 5 — calculs (BR-CO-13, BR-CO-15, BR-S-09) et cohérence (BR-E-01)
# ============================================================
# Arithmétique en Decimal exclusivement ; les montants sont pris tels que
# déclarés (aucune inversion de signe, aucune valeur absente remplacée par
# zéro hors des cas prévus par l'assertion). `round(x * 10 * 10) div 100` est
# l'arrondi XPath fn:round : au plus proche, les demis vers +infini (y compris
# pour un montant négatif d'avoir). Dans les assertions officielles, un
# opérande absent rend l'égalité fausse : la règle est alors violée, et le
# message dit quelle donnée manque.

_HALF = Decimal("0.5")


def _round2(value: Decimal) -> Decimal:
    """round(value * 10 * 10) div 100 (fn:round : demis arrondis vers +infini)."""
    return ((value * 100) + _HALF).to_integral_value(rounding=ROUND_FLOOR) / 100


def _decimal_of(amount: Optional[MonetaryAmount]) -> Optional[Decimal]:
    """Valeur décimale d'un montant du modèle ; None si l'élément est absent.
    Un montant présent mais illisible ne peut pas survenir après le XSD :
    c'est une défaillance technique, jamais une violation."""
    if amount is None:
        return None
    if amount.value is None:
        raise ValueError("AMOUNT_UNREADABLE")
    return amount.value


def _shown(amount: Optional[MonetaryAmount]) -> str:
    return _normalize_space(amount.raw_text) if amount is not None else ""


def _missing(items) -> str:
    """Phrase nommant les données absentes : « la base imposable est absente »,
    « X et Y sont absents ». `items` : (libellé, féminin, valeur). Le premier
    élément est la donnée vérifiée elle-même, déjà nommée en tête de la phrase
    (toujours un montant, masculin) : absente, elle est reprise par « il »."""
    others = [(label, feminine) for label, feminine, value in items[1:] if value is None]
    if items[0][2] is None:
        if not others:
            return "il est absent"
        labels = [label for label, _feminine in others]
        named = labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " et " + labels[-1]
        return f"il est absent, de même que {named}"
    absent = others
    if len(absent) == 1:
        label, feminine = absent[0]
        return f"{label} est absent{'e' if feminine else ''}"
    labels = [label for label, _feminine in absent]
    plural = "absentes" if all(feminine for _label, feminine in absent) else "absents"
    return ", ".join(labels[:-1]) + " et " + labels[-1] + f" sont {plural}"


def check_cn_br_co_13(model: object) -> List[RuleError]:
    """BR-CO-13 — contexte cac:LegalMonetaryTotal :
    BT-109 = round((BT-106 + BT-108 − BT-107) × 100) ÷ 100, les totaux de charges
    (BT-108) et de remises (BT-107) absents étant omis ; sans aucun des deux,
    BT-109 = BT-106 exactement. R16-a, lot 2 : règle commune à l'avoir et à la
    facture."""
    kind = _document_kind(model)
    if _scope_monetary_total(model)[0] != SCOPE_EVALUATED:
        return []
    total = model.monetary_total
    exclusive = _decimal_of(total.tax_exclusive_amount)
    lines = _decimal_of(total.line_extension_amount)
    charge_value = _decimal_of(total.charge_total_amount)
    allowance_value = _decimal_of(total.allowance_total_amount)
    if exclusive is None or lines is None:
        return [_violation(
            "BR-CO-13", bt="BT-109", field_name="Montant total hors TVA",
            xpath=kind.xpath_total + "/cbc:TaxExclusiveAmount", line=total.source_line, variant="operande",
            values={"missing": _missing((("le montant total hors TVA", False, exclusive),
                                         ("la somme des lignes", True, lines)))},
            received=_shown(total.tax_exclusive_amount) or None, kind=kind,
        )]
    if charge_value is None and allowance_value is None:
        expected = lines
        operands = f"la somme des lignes ({_shown(total.line_extension_amount)})"
    else:
        charges = charge_value if charge_value is not None else Decimal(0)
        allowances = allowance_value if allowance_value is not None else Decimal(0)
        expected = _round2(lines + charges - allowances)
        operands = (
            f"la somme des lignes ({_shown(total.line_extension_amount)}), diminuée des remises "
            f"({_shown(total.allowance_total_amount) or 'aucune'}) et augmentée des charges "
            f"({_shown(total.charge_total_amount) or 'aucune'})"
        )
    if exclusive == expected:
        return []
    return [_violation(
        "BR-CO-13", bt="BT-109", field_name="Montant total hors TVA",
        xpath=kind.xpath_total + "/cbc:TaxExclusiveAmount", line=total.source_line, variant="ecart",
        values={"observed": _shown(total.tax_exclusive_amount), "expected": f"{expected:.2f}", "operands": operands},
        received=_shown(total.tax_exclusive_amount), expected=f"{expected:.2f}", kind=kind,
    )]


def _scope_br_co_15(document) -> Scope:
    if document.document_currency_code is None:
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_co_15(model: object) -> List[RuleError]:
    """BR-CO-15 — every $Currency in cbc:DocumentCurrencyCode satisfies
    (exactement un montant total de TVA dans cette devise) and
    BT-112 = round((BT-109 + BT-110) × 100) ÷ 100. La devise est comparée telle
    quelle aux attributs currencyID des cac:TaxTotal de niveau document
    (chemin relatif à la racine dans l'assertion). R16-a, lot 2 : règle commune
    à l'avoir et à la facture."""
    kind = _document_kind(model)
    if _scope_br_co_15(model)[0] != SCOPE_EVALUATED:
        return []
    currency = model.document_currency_code
    total = model.monetary_total
    matching = [
        tax_total.tax_amount for tax_total in model.tax_totals
        if tax_total.tax_amount is not None and tax_total.tax_amount.currency_id == currency
    ]
    inclusive = _decimal_of(total.tax_inclusive_amount) if total is not None else None
    exclusive = _decimal_of(total.tax_exclusive_amount) if total is not None else None
    common = dict(
        bt="BT-112", field_name="Montant total TTC", xpath=kind.xpath_total + "/cbc:TaxInclusiveAmount",
        line=total.source_line if total is not None else None, kind=kind,
    )
    shown_inclusive = _shown(total.tax_inclusive_amount) if total is not None else ""
    if len(matching) != 1:
        count = ("aucun montant total de TVA n'est exprimé" if not matching
                 else f"{len(matching)} montants totaux de TVA sont exprimés")
        return [_violation("BR-CO-15", variant="tva", values={"count": count, "currency": _normalize_space(currency)},
                           received=shown_inclusive or None, **common)]
    if inclusive is None or exclusive is None:
        return [_violation(
            "BR-CO-15", variant="operande",
            values={"missing": _missing((("le montant total TTC", False, inclusive),
                                         ("le montant total hors TVA", False, exclusive)))},
            received=shown_inclusive or None, **common)]
    tax = _decimal_of(matching[0])
    expected = _round2(exclusive + tax)
    if inclusive == expected:
        return []
    return [_violation(
        "BR-CO-15", variant="ecart",
        values={"observed": shown_inclusive, "exclusive": _shown(total.tax_exclusive_amount),
                "tax": _shown(matching[0]), "expected": f"{expected:.2f}"},
        received=shown_inclusive, expected=f"{expected:.2f}", **common)]


# ------------------------------------------------------------
# R16-a, lot 2 — montant à payer (BR-CO-16), livrée pour la facture seulement
# ------------------------------------------------------------
# EN16931-UBL-validation-preprocessed.sch, règle de contexte
# cac:LegalMonetaryTotal (ligne 57), assertion BR-CO-16 (ligne 66) :
#   (exists(cbc:PrepaidAmount) and not(exists(cbc:PayableRoundingAmount))
#      and (xs:decimal(cbc:PayableAmount)
#           = (round((xs:decimal(cbc:TaxInclusiveAmount) - xs:decimal(cbc:PrepaidAmount)) * 10 * 10) div 100)))
#   or (not(exists(cbc:PrepaidAmount)) and not(exists(cbc:PayableRoundingAmount))
#      and xs:decimal(cbc:PayableAmount) = xs:decimal(cbc:TaxInclusiveAmount))
#   or (exists(cbc:PrepaidAmount) and exists(cbc:PayableRoundingAmount)
#      and ((round((xs:decimal(cbc:PayableAmount) - xs:decimal(cbc:PayableRoundingAmount)) * 10 * 10) div 100)
#           = (round((xs:decimal(cbc:TaxInclusiveAmount) - xs:decimal(cbc:PrepaidAmount)) * 10 * 10) div 100)))
#   or (not(exists(cbc:PrepaidAmount)) and exists(cbc:PayableRoundingAmount)
#      and ((round((xs:decimal(cbc:PayableAmount) - xs:decimal(cbc:PayableRoundingAmount)) * 10 * 10) div 100)
#           = xs:decimal(cbc:TaxInclusiveAmount)))
# Quatre branches, selon la présence du montant déjà payé (BT-113) et de
# l'arrondi (BT-114). Le total TTC n'est arrondi que lorsqu'un montant déjà
# payé en est déduit ; le montant à payer n'est arrondi que lorsqu'un arrondi
# en est retiré. Sans l'un ni l'autre, l'égalité est exacte.
# Un opérande absent rend l'égalité fausse (règle violée, comme BR-CO-13 et
# BR-CO-15). Un opérande présent mais illisible ne peut pas survenir après le
# XSD ; s'il survient, la règle est NON ÉVALUABLE : ni violation, ni succès.

_BR_CO_16_OPERANDS = ("payable_amount", "tax_inclusive_amount", "prepaid_amount", "payable_rounding_amount")


def _scope_br_co_16(document) -> Scope:
    total = document.monetary_total
    if total is None:
        return _NOT_APPLICABLE
    amounts = (getattr(total, name) for name in _BR_CO_16_OPERANDS)
    if any(amount is not None and amount.value is None for amount in amounts):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def _common_currency(*amounts: Optional[MonetaryAmount]) -> str:
    """Devise déclarée (currencyID) commune aux montants présents ; '' s'ils
    n'en déclarent pas tous une seule et même. Aucune devise n'est supposée."""
    currencies = {_normalize_space(amount.currency_id) for amount in amounts if amount is not None}
    return currencies.pop() if len(currencies) == 1 else ""


def _with_currency(text: str, currency: str) -> str:
    return f"{text} {currency}" if currency else text


def _shown_money(amount: Optional[MonetaryAmount]) -> str:
    """Montant tel que déclaré, suivi de sa devise déclarée."""
    return _with_currency(_shown(amount), _normalize_space(amount.currency_id)) if amount is not None else ""


def _plain(value: Decimal) -> str:
    """Valeur calculée : deux décimales lorsqu'elle est exacte au centime,
    sinon toutes ses décimales (aucun arrondi d'affichage ne masque un écart)."""
    return f"{value:.2f}" if value == _round2(value) else format(value, "f")


def check_br_co_16(model: object) -> List[RuleError]:
    """BR-CO-16 — contexte cac:LegalMonetaryTotal : montant à payer (BT-115) =
    montant total TTC (BT-112) − montant déjà payé (BT-113) + arrondi (BT-114),
    selon les quatre branches de l'assertion (ligne 66 du fichier source).
    R16-a, lot 2 : livrée pour la facture seulement ; elle ne figure pas dans la
    composition de l'avoir et son texte n'existe que dans le registre de la
    facture."""
    kind = _document_kind(model)
    if _scope_br_co_16(model)[0] != SCOPE_EVALUATED:
        return []
    total = model.monetary_total
    payable = _decimal_of(total.payable_amount)
    inclusive = _decimal_of(total.tax_inclusive_amount)
    prepaid = _decimal_of(total.prepaid_amount)
    rounding = _decimal_of(total.payable_rounding_amount)
    common = dict(
        bt="BT-115", field_name="Montant à payer", xpath=kind.xpath_total + "/cbc:PayableAmount",
        line=total.source_line, received=_shown(total.payable_amount) or None, kind=kind,
    )
    if payable is None or inclusive is None:
        return [_violation(
            "BR-CO-16", variant="operande",
            values={"missing": _missing((("le montant à payer", False, payable),
                                         ("le montant total TTC", False, inclusive)))},
            **common)]
    # Reste dû : total TTC, diminué du montant déjà payé puis arrondi s'il y en a un.
    due = inclusive if prepaid is None else _round2(inclusive - prepaid)
    # Montant comparé : montant à payer, diminué de l'arrondi puis arrondi s'il y en a un.
    compared = payable if rounding is None else _round2(payable - rounding)
    if compared == due:
        return []
    currency = _common_currency(total.payable_amount, total.tax_inclusive_amount, total.prepaid_amount,
                                total.payable_rounding_amount)
    values = {
        "observed": _shown_money(total.payable_amount),
        "inclusive": _shown_money(total.tax_inclusive_amount),
        "prepaid": _shown_money(total.prepaid_amount),
        "rounding": _shown_money(total.payable_rounding_amount),
        "computed": _with_currency(_plain(compared), currency),
        "expected": _with_currency(_plain(due), currency),
    }
    if rounding is None:
        variant, expected = ("egalite" if prepaid is None else "acompte"), due
    else:
        variant = "arrondi" if prepaid is None else "acompte_arrondi"
        # Montant à payer attendu : reste dû augmenté de l'arrondi. Il n'est
        # publié que s'il diffère du montant déclaré (toujours le cas lorsque
        # les montants sont exprimés au centime).
        expected = due + rounding if due + rounding != payable else None
    return [_violation(
        "BR-CO-16", variant=variant, values=values,
        expected=_plain(expected) if expected is not None else None, **common)]


# ------------------------------------------------------------
# R16-a, lot 2 — somme des lignes (BR-CO-10), livrée pour la facture seulement
# ------------------------------------------------------------
# EN16931-UBL-validation-preprocessed.sch, règle de contexte
# cac:LegalMonetaryTotal (ligne 57), assertion BR-CO-10 (ligne 62) :
#   (xs:decimal(cbc:LineExtensionAmount)
#    = xs:decimal(round(sum(//(cac:InvoiceLine|cac:CreditNoteLine)/xs:decimal(cbc:LineExtensionAmount))
#                       * 10 * 10) div 100))
# « // » : CHAQUE cac:InvoiceLine du document, où qu'elle soit. Le schéma UBL
# 2.1 en autorise à l'intérieur d'un cac:GoodsItem : la somme porte donc sur
# les lignes de niveau document ET sur les lignes imbriquées (`all_lines` du
# modèle de la facture ; aucune cac:CreditNoteLine ne peut figurer dans une
# facture). Seule la somme est arrondie au centime ; le total déclaré (BT-106)
# est comparé tel quel. Une ligne sans montant net (impossible après le XSD)
# n'apporte rien à la somme, comme dans l'assertion.
# Total déclaré absent : l'égalité est fausse (règle violée, comme BR-CO-13).
# Montant présent mais illisible (impossible après le XSD) : NON ÉVALUABLE.
# La règle lit `all_lines`, que seul le modèle de la facture porte : elle
# refuse tout autre modèle, avoir compris.

def _require_invoice(model: object) -> UblInvoice:
    """Modèle de la facture UBL EN 16931 ; tout autre modèle est refusé (le
    modèle du service historique avec le code d'origine, l'avoir avec un code
    propre)."""
    if _document_kind(model) is not _INVOICE_KIND:
        raise TypeError("UBL_INVOICE_MODEL_REQUIRED")
    return model


def _line_net_amounts(invoice: UblInvoice) -> List[MonetaryAmount]:
    """Montant net (BT-131) de chaque cac:InvoiceLine du document qui en porte un."""
    return [line.line_extension_amount for line in invoice.all_lines if line.line_extension_amount is not None]


def _scope_br_co_10(document) -> Scope:
    invoice = _require_invoice(document)
    total = invoice.monetary_total
    if total is None:
        return _NOT_APPLICABLE
    amounts = [total.line_extension_amount] + _line_net_amounts(invoice)
    if any(amount is not None and amount.value is None for amount in amounts):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def check_br_co_10(model: object) -> List[RuleError]:
    """BR-CO-10 — contexte cac:LegalMonetaryTotal : somme des montants nets des
    lignes (BT-106) = Σ montants nets de ligne (BT-131) de toutes les
    cac:InvoiceLine du document, arrondie au centime (assertion ligne 62 du
    fichier source). R16-a, lot 2 : livrée pour la facture seulement ; elle ne
    figure pas dans la composition de l'avoir et son texte n'existe que dans le
    registre de la facture."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    if _scope_br_co_10(invoice)[0] != SCOPE_EVALUATED:
        return []
    total = invoice.monetary_total
    declared = _decimal_of(total.line_extension_amount)
    common = dict(
        bt="BT-106", field_name="Somme des montants nets de lignes",
        xpath=kind.xpath_total + "/cbc:LineExtensionAmount", line=total.source_line,
        received=_shown(total.line_extension_amount) or None, kind=kind,
    )
    if declared is None:
        return [_violation(
            "BR-CO-10", variant="operande",
            values={"missing": _missing((("le total des lignes", False, declared),))}, **common)]
    amounts = _line_net_amounts(invoice)
    expected = _round2(sum((amount.value for amount in amounts), Decimal(0)))
    if declared == expected:
        return []
    count = len(amounts)
    nested = sum(1 for line in invoice.nested_lines if line.line_extension_amount is not None)
    plural = kind.line_label.replace("ligne", "lignes", 1)
    if count == 1:
        basis = f"au montant net de la {kind.line_label}"
        if nested:
            basis += ", placée à l'intérieur d'un autre élément"
    else:
        basis = f"à la somme des montants nets des {count} {plural}" if count else (
            f"à la somme des montants nets des {plural} (aucun montant de ligne)")
        if nested:
            basis += f", dont {nested} placée{'s' if nested > 1 else ''} à l'intérieur d'un autre élément"
    currency = _common_currency(total.line_extension_amount, *amounts)
    return [_violation(
        "BR-CO-10", variant="ecart",
        values={"observed": _shown_money(total.line_extension_amount), "basis": basis,
                "expected": _with_currency(f"{expected:.2f}", currency)},
        expected=f"{expected:.2f}", **common)]


def _standard_rated_breakdowns(document) -> List[Tuple[str, str, CreditNoteTaxSubtotal]]:
    """Contexte de BR-S-08 et de BR-S-09 (règle ligne 329 du fichier source) :
    /*/cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory[normalize-space(cbc:ID) = 'S']
    [régime VAT] — « /* » : les cac:TaxTotal de niveau document seulement
    (`tax_totals`), quel que soit leur nombre ; le cac:TaxTotal d'une ligne
    n'est pas visé. Dans le pattern, les règles antérieures de même forme
    visent une autre catégorie (AE, E, G, K, L, M, O) : aucune ne capte une
    catégorie S."""
    return [
        entry for entry in _breakdowns(document, document.tax_totals)
        if entry[2].category is not None
        and _normalize_space(entry[2].category.category_id) == "S"
        and _is_vat_scheme(entry[2].category.tax_scheme_id)
    ]


def _scope_br_s_09(document) -> Scope:
    if not _standard_rated_breakdowns(document):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_s_09(model: object) -> List[RuleError]:
    """BR-S-09 — pour chaque ventilation de catégorie S :
    |BT-117| − 1 < round(|BT-116| × (BT-119 ÷ 100) × 100) ÷ 100 < |BT-117| + 1.
    Les valeurs absolues neutralisent le signe des montants d'un avoir.
    R16-a, lot 3 : règle commune à l'avoir et à la facture (assertion ligne
    331 du fichier source ; les marges « − 1 » et « + 1 » sont celles de
    l'assertion)."""
    kind = _document_kind(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _standard_rated_breakdowns(model):
        tax = _decimal_of(subtotal.tax_amount)
        taxable = _decimal_of(subtotal.taxable_amount)
        rate = subtotal.category.percent
        if subtotal.category.percent_raw is not None and rate is None:
            raise ValueError("PERCENT_UNREADABLE")
        common = dict(
            bt="BT-117", field_name="Montant de TVA de la ventilation", xpath=xpath + "/cbc:TaxAmount",
            line=subtotal.source_line, received=_shown(subtotal.tax_amount) or None, kind=kind,
        )
        if tax is None or taxable is None or rate is None:
            errors.append(_violation(
                "BR-S-09", variant="operande",
                values={"ventilation": "ventilation " + label,
                        "missing": _missing((("le montant de TVA", False, tax), ("la base imposable", True, taxable),
                                             ("le taux de TVA", False, rate)))},
                **common))
            continue
        expected = _round2(abs(taxable) * (rate / Decimal(100)))
        if abs(tax) - 1 < expected and abs(tax) + 1 > expected:
            continue
        errors.append(_violation(
            "BR-S-09", variant="ecart",
            values={"ventilation": "ventilation " + label, "observed": _shown(subtotal.tax_amount),
                    "taxable": _shown(subtotal.taxable_amount),
                    "rate": _normalize_space(subtotal.category.percent_raw), "expected": f"{expected:.2f}"},
            expected=f"{expected:.2f}", **common))
    return errors


def _exempt_categories(credit_note: CreditNote) -> Tuple[bool, int]:
    """(une catégorie E / VAT existe quelque part dans le document, nombre de
    ventilations de niveau document de catégorie E / VAT)."""
    categories = _determined(credit_note.tax_category_codes, "TAX_CATEGORY_CODES_UNDETERMINED")
    classified = _determined(credit_note.classified_tax_category_codes, "TAX_CATEGORY_CODES_UNDETERMINED")

    def is_exempt(code: Optional[str], scheme: Optional[str]) -> bool:
        return code is not None and _normalize_space(code) == "E" and _is_vat_scheme(scheme)

    anywhere = any(is_exempt(o.code, o.scheme) for o in categories) or any(
        is_exempt(o.code, o.scheme) for o in classified)
    breakdowns = sum(
        1 for _xpath, _label, subtotal in _breakdowns(credit_note, credit_note.tax_totals)
        if subtotal.category is not None
        and is_exempt(subtotal.category.category_id, subtotal.category.tax_scheme_id)
    )
    return anywhere, breakdowns


def _scope_br_e_01(credit_note: CreditNote) -> Scope:
    if not _exempt_categories(credit_note)[0]:
        return _NOT_APPLICABLE
    return _EVALUATED


def check_cn_br_e_01(model: object) -> List[RuleError]:
    """BR-E-01 — si une catégorie « exonéré » (E, régime VAT) est déclarée où que
    ce soit dans le document (ventilation, remise, charge ou article), exactement
    une ventilation de TVA de niveau document porte la catégorie E."""
    credit_note = _require_credit_note(model)
    anywhere, breakdowns = _exempt_categories(credit_note)
    if not anywhere or breakdowns == 1:
        return []
    line = credit_note.tax_totals[0].source_line if credit_note.tax_totals else None
    return [_violation(
        "BR-E-01", bt="BT-118", field_name="Ventilation de TVA de catégorie E",
        xpath=_XPATH_ROOT + "/cac:TaxTotal/cac:TaxSubtotal", line=line,
        variant="aucune" if breakdowns == 0 else "plusieurs", values={"count": str(breakdowns)},
        received=str(breakdowns), expected="1",
    )]


# ============================================================
# R16-a, lot 3 — ventilations de TVA et TVA au taux normal : BR-CO-18,
# BR-CO-14, BR-CO-17, BR-S-01, BR-S-02 et BR-S-08, livrées pour la facture
# seulement
# ============================================================
# Fichier source : EN16931-UBL-validation-preprocessed.sch, pattern UBL-model.
# Trois distinctions sont faites pour chaque assertion :
#   1. profondeur — « // » lit partout dans le document ; un chemin relatif à
#      la racine (« cac:TaxTotal/… » dans la règle de contexte racine,
#      « /ubl:Invoice/cac:TaxTotal », « ../../../cac:InvoiceLine ») ne lit que
#      le niveau document ; le contexte « cac:TaxTotal/cac:TaxSubtotal » vise
#      toute ventilation du document, celle d'un cac:TaxTotal de ligne comprise ;
#   2. ordre des règles du pattern — un nœud n'est traité que par la première
#      règle dont le contexte lui correspond. Relevé pour les contextes du lot :
#      aucune règle antérieure ne vise la racine (ligne 76), un cac:TaxTotal
#      (ligne 216), un cac:TaxSubtotal (ligne 219), ni un cac:TaxCategory de
#      code S d'une ventilation de niveau document (ligne 329 ; les règles de
#      même forme qui précèdent visent les codes AE, E, G, K, L, M et O) ;
#   3. existence et contenu — exists(x) est vrai pour un élément vide ;
#      normalize-space(x) = 'S' compare un contenu.
# Opérande absent qui rend l'assertion fausse : règle violée, le message dit
# quelle donnée manque. Opérande présent mais illisible (impossible après le
# XSD) : règle NON ÉVALUABLE, ni violation ni succès.
# BR-CO-18, BR-CO-14 et BR-CO-17 sont écrites pour les deux types de document
# (comme BR-CO-16) ; BR-S-01, BR-S-02 et BR-S-08 lisent des données que seul
# le modèle de la facture porte et refusent tout autre modèle. Aucune ne
# figure dans la composition de l'avoir, et leurs textes n'existent que dans
# le registre de la facture.

def _round0(value: Decimal) -> Decimal:
    """fn:round(value) : entier le plus proche, demis arrondis vers +infini."""
    return (value + _HALF).to_integral_value(rounding=ROUND_FLOOR)


def _unreadable(*amounts: Optional[MonetaryAmount]) -> bool:
    """Un des montants est présent mais illisible (impossible après le XSD)."""
    return any(amount is not None and amount.value is None for amount in amounts)


def _unreadable_rate(category) -> bool:
    return category is not None and category.percent_raw is not None and category.percent is None


def _is_standard_rated(code: Optional[str]) -> bool:
    """normalize-space(cbc:ID) = 'S' (faux lorsque cbc:ID est absent ou vide)."""
    return _normalize_space(code) == "S"


def _first_tax_total_line(document) -> Optional[int]:
    return document.tax_totals[0].source_line if document.tax_totals else None


# ------------------------------------------------------------
# BR-CO-18 — au moins une ventilation de TVA
# ------------------------------------------------------------
# Règle de contexte « /ubl:Invoice | /cn:CreditNote » (ligne 76), assertion
# ligne 94 : exists(cac:TaxTotal/cac:TaxSubtotal).
# Chemin relatif à la racine : seules comptent les ventilations d'un
# cac:TaxTotal de niveau document (`tax_totals`). Une ventilation portée par
# le cac:TaxTotal d'une ligne ne satisfait pas la règle. Le contexte est la
# racine : la règle est toujours évaluée.

def check_br_co_18(model: object) -> List[RuleError]:
    """BR-CO-18 — le document porte au moins une ventilation de TVA (BG-23) dans
    un total de TVA de niveau document (assertion ligne 94 du fichier source).
    R16-a, lot 3 : livrée pour la facture seulement."""
    kind = _document_kind(model)
    if any(tax_total.subtotals for tax_total in model.tax_totals):
        return []
    return [_violation(
        "BR-CO-18", bt="BG-23", field_name="Ventilation de TVA",
        xpath=kind.xpath_root + "/cac:TaxTotal/cac:TaxSubtotal", line=_first_tax_total_line(model), kind=kind,
    )]


# ------------------------------------------------------------
# BR-CO-14 — montant total de TVA = somme des montants de TVA des ventilations
# ------------------------------------------------------------
# Règle de contexte « /ubl:Invoice/cac:TaxTotal | /cn:CreditNote/cac:TaxTotal »
# (ligne 216), assertion ligne 217 :
#   (xs:decimal(child::cbc:TaxAmount)
#    = round((sum(cac:TaxSubtotal/xs:decimal(cbc:TaxAmount)) * 10 * 10)) div 100)
#   or not(cac:TaxSubtotal)
# Contexte : CHAQUE cac:TaxTotal de niveau document (`tax_totals`) — celui de
# la devise du document comme celui de la devise de comptabilisation ; le
# cac:TaxTotal d'une ligne n'est pas visé. Un total sans ventilation satisfait
# l'assertion (« or not(cac:TaxSubtotal) ») : la règle ne porte que sur les
# totaux qui en ont. Seule la somme est arrondie au centime ; le montant
# déclaré est comparé tel quel. Une ventilation sans montant (impossible
# après le XSD) n'apporte rien à la somme, comme dans l'assertion.

def _summed_tax_totals(document) -> List[Tuple[str, str, CreditNoteTaxTotal]]:
    """(emplacement XML, désignation du montant, total) pour chaque cac:TaxTotal
    de niveau document qui porte au moins une ventilation."""
    kind = _document_kind(document)
    totals = list(document.tax_totals)
    entries = []
    for position, tax_total in enumerate(totals, 1):
        if not tax_total.subtotals:
            continue
        location = tax_total.location
        base = location.path if location is not None else f"{kind.xpath_root}/cac:TaxTotal[{position}]"
        label = f"Le montant du total de TVA n° {position}" if len(totals) > 1 else "Le montant total de TVA"
        entries.append((base, label, tax_total))
    return entries


def _scope_br_co_14(document) -> Scope:
    entries = _summed_tax_totals(document)
    if not entries:
        return _NOT_APPLICABLE
    for _xpath, _label, tax_total in entries:
        if _unreadable(tax_total.tax_amount, *(subtotal.tax_amount for subtotal in tax_total.subtotals)):
            return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def check_br_co_14(model: object) -> List[RuleError]:
    """BR-CO-14 — pour chaque total de TVA de niveau document qui porte des
    ventilations : montant total de TVA (BT-110) = Σ montants de TVA des
    ventilations (BT-117), la somme étant arrondie au centime (assertion ligne
    217 du fichier source). R16-a, lot 3 : livrée pour la facture seulement."""
    kind = _document_kind(model)
    if _scope_br_co_14(model)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for xpath, label, tax_total in _summed_tax_totals(model):
        declared = _decimal_of(tax_total.tax_amount)
        common = dict(
            bt="BT-110", field_name="Montant total de TVA", xpath=xpath + "/cbc:TaxAmount",
            line=tax_total.source_line, received=_shown(tax_total.tax_amount) or None, kind=kind,
        )
        if declared is None:
            errors.append(_violation("BR-CO-14", variant="operande", values={"total": label}, **common))
            continue
        amounts = [subtotal.tax_amount for subtotal in tax_total.subtotals if subtotal.tax_amount is not None]
        expected = _round2(sum((amount.value for amount in amounts), Decimal(0)))
        if declared == expected:
            continue
        count = len(tax_total.subtotals)
        basis = ("au montant de TVA de sa ventilation" if count == 1
                 else f"à la somme des montants de TVA de ses {count} ventilations")
        currency = _common_currency(tax_total.tax_amount, *amounts)
        errors.append(_violation(
            "BR-CO-14", variant="ecart",
            values={"total": label, "observed": _shown_money(tax_total.tax_amount), "basis": basis,
                    "expected": _with_currency(f"{expected:.2f}", currency)},
            expected=f"{expected:.2f}", **common))
    return errors


# ------------------------------------------------------------
# BR-CO-17 — montant de TVA d'une ventilation = base imposable × taux
# ------------------------------------------------------------
# Règle de contexte « cac:TaxTotal/cac:TaxSubtotal » (ligne 219), assertion
# ligne 224. En notant T le taux lu par
# cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/xs:decimal(cbc:Percent)
# (aucune valeur si le taux est absent ou si la catégorie n'est pas rattachée
# au régime VAT) :
#   (round(T) = 0 and (round(xs:decimal(cbc:TaxAmount)) = 0))
#   or (round(T) != 0
#       and ((abs(xs:decimal(cbc:TaxAmount)) - 1
#               < round(abs(xs:decimal(cbc:TaxableAmount)) * (T div 100) * 10 * 10) div 100)
#        and (abs(xs:decimal(cbc:TaxAmount)) + 1
#               > round(abs(xs:decimal(cbc:TaxableAmount)) * (T div 100) * 10 * 10) div 100)))
#   or (not(exists(T)) and (round(xs:decimal(cbc:TaxAmount)) = 0))
# Trois branches :
#   - taux dont l'arrondi à l'entier est nul (0, 0.4, -0.5…) : le montant de
#     TVA doit s'arrondir à zéro à l'entier ; la base imposable n'est pas lue ;
#   - autre taux : le montant de TVA, à moins d'une unité près (les « − 1 » et
#     « + 1 » sont ceux de l'assertion), doit correspondre à la base imposable
#     multipliée par le taux, ce produit étant arrondi au centime ;
#   - aucun taux lu : le montant de TVA doit s'arrondir à zéro à l'entier.
# round() est fn:round (demis vers +infini) : 0.49 et -0.50 s'arrondissent à
# zéro, 0.50 et -0.51 non.
# Contexte : toute ventilation de tout cac:TaxTotal du document
# (`all_tax_totals`) — niveau document, ligne de facture, remise ou charge,
# élément imbriqué. Un montant de TVA absent (impossible après le XSD) rend
# chaque branche fausse ; une base imposable absente rend fausse la branche
# qui la lit.

def _br_co_17_rate(subtotal: CreditNoteTaxSubtotal) -> Tuple[bool, Optional[Decimal]]:
    """(la catégorie est rattachée au régime VAT, taux lu par l'assertion ou None)."""
    category = subtotal.category
    vat = category is not None and _is_vat_scheme(category.tax_scheme_id)
    rate = category.percent if vat and category.percent_raw is not None else None
    return vat, rate


def _scope_br_co_17(document) -> Scope:
    subtotals = [subtotal for _xpath, _label, subtotal in _breakdowns(document)]
    if not subtotals:
        return _NOT_APPLICABLE
    for subtotal in subtotals:
        category = subtotal.category
        rate_read = category is not None and _is_vat_scheme(category.tax_scheme_id)
        if _unreadable(subtotal.tax_amount, subtotal.taxable_amount) or (rate_read and _unreadable_rate(category)):
            return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def check_br_co_17(model: object) -> List[RuleError]:
    """BR-CO-17 — pour chaque ventilation de TVA du document : montant de TVA
    (BT-117) = base imposable (BT-116) × taux (BT-119) ÷ 100, selon les trois
    branches de l'assertion (ligne 224 du fichier source). R16-a, lot 3 :
    livrée pour la facture seulement."""
    kind = _document_kind(model)
    if _scope_br_co_17(model)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for xpath, label, subtotal in _breakdowns(model):
        vat, rate = _br_co_17_rate(subtotal)
        tax = _decimal_of(subtotal.tax_amount)
        taxable = _decimal_of(subtotal.taxable_amount)
        values = {"ventilation": "ventilation " + label, "observed": _shown_money(subtotal.tax_amount)}
        expected = None
        if rate is None or _round0(rate) == 0:
            # Taux nul à l'entier, ou aucun taux lu : le montant de TVA doit s'arrondir à zéro.
            if tax is not None and _round0(tax) == 0:
                continue
            if tax is None:
                variant = "operande"
                values["missing"] = _missing((("le montant de TVA", False, tax),))
            elif rate is not None:
                variant = "taux_nul"
                values["rate"] = _normalize_space(subtotal.category.percent_raw)
            else:
                variant = "sans_taux" if vat else "regime"
        elif tax is None or taxable is None:
            variant = "operande"
            values["missing"] = _missing((("le montant de TVA", False, tax), ("la base imposable", True, taxable)))
        else:
            expected = _round2(abs(taxable) * (rate / Decimal(100)))
            if abs(tax) - 1 < expected and abs(tax) + 1 > expected:
                continue
            variant = "ecart"
            currency = _common_currency(subtotal.tax_amount, subtotal.taxable_amount)
            values.update(taxable=_shown_money(subtotal.taxable_amount),
                          rate=_normalize_space(subtotal.category.percent_raw),
                          expected=_with_currency(f"{expected:.2f}", currency))
        errors.append(_violation(
            "BR-CO-17", bt="BT-117", field_name="Montant de TVA de la ventilation", xpath=xpath + "/cbc:TaxAmount",
            line=subtotal.source_line, variant=variant, values=values,
            received=_shown(subtotal.tax_amount) or None,
            expected=f"{expected:.2f}" if expected is not None else None, kind=kind))
    return errors


# ------------------------------------------------------------
# BR-S-01 — catégorie « taux normal » (S) déclarée ⇔ ventilation de catégorie S
# ------------------------------------------------------------
# Règle de contexte racine (ligne 76), assertion ligne 127 :
#   ((count(//cac:AllowanceCharge/cac:TaxCategory[normalize-space(cbc:ID) = 'S'])
#     + count(//cac:ClassifiedTaxCategory[normalize-space(cbc:ID) = 'S'])) > 0
#    and count(cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory[normalize-space(cbc:ID) = 'S']) > 0)
#   or ((… même somme …) = 0
#    and count(cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory[normalize-space(cbc:ID) = 'S']) = 0)
# Les deux membres sont une équivalence : une catégorie S est déclarée par un
# article, une remise ou une charge si et seulement si une ventilation de
# niveau document porte la catégorie S. La règle est donc violée dans les deux
# sens (catégorie S déclarée sans ventilation S ; ventilation S sans rien qui
# la justifie).
# Profondeur : remises, charges et articles sont lus partout (« // » : niveau
# document, lignes, éléments imbriqués ; chaque cac:TaxCategory d'une remise
# ou charge) ; les ventilations ne le sont qu'au niveau document. Aucun des
# trois comptes ne teste le régime de taxe. Contenu comparé : un cbc:ID absent
# ou vide n'est pas « S ».

def _standard_rated_counts(invoice: UblInvoice) -> Tuple[int, int]:
    """(catégories S déclarées par une remise, une charge ou un article du
    document ; ventilations de niveau document de catégorie S)."""
    charges = _determined(invoice.all_allowance_charges, "ALLOWANCE_CHARGES_UNDETERMINED")
    classified = _determined(invoice.classified_tax_category_codes, "TAX_CATEGORY_CODES_UNDETERMINED")
    declared = sum(
        1 for charge in charges for category in charge.tax_categories if _is_standard_rated(category.category_id)
    ) + sum(1 for occurrence in classified if _is_standard_rated(occurrence.code))
    breakdowns = sum(
        1 for tax_total in invoice.tax_totals for subtotal in tax_total.subtotals
        if subtotal.category is not None and _is_standard_rated(subtotal.category.category_id)
    )
    return declared, breakdowns


def _scope_br_s_01(document) -> Scope:
    if _standard_rated_counts(_require_invoice(document)) == (0, 0):
        return _NOT_APPLICABLE
    return _EVALUATED


def check_br_s_01(model: object) -> List[RuleError]:
    """BR-S-01 — une catégorie « taux normal » (S) déclarée par un article, une
    remise ou une charge (BT-151, BT-95, BT-102) a une ventilation de TVA de
    catégorie S (BT-118) au niveau document, et réciproquement (assertion ligne
    127 du fichier source). R16-a, lot 3 : livrée pour la facture seulement."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    declared, breakdowns = _standard_rated_counts(invoice)
    if (declared > 0) == (breakdowns > 0):
        return []
    return [_violation(
        "BR-S-01", bt="BT-118", field_name="Ventilation de TVA de catégorie S",
        xpath=kind.xpath_root + "/cac:TaxTotal/cac:TaxSubtotal", line=_first_tax_total_line(invoice),
        variant="ventilation_absente" if declared else "sans_origine", kind=kind,
    )]


# ------------------------------------------------------------
# BR-S-02 — article au taux normal : identifiant fiscal du vendeur
# ------------------------------------------------------------
# Règle de contexte racine (ligne 76), assertion ligne 128 :
#   (exists(//cac:ClassifiedTaxCategory[normalize-space(cbc:ID) = 'S']
#                                      [cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT'])
#    and (exists(//cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID)
#         or exists(//cac:TaxRepresentativeParty
#                     /cac:PartyTaxScheme[cac:TaxScheme/(normalize-space(upper-case(cbc:ID)) = 'VAT')]
#                     /cbc:CompanyID)))
#   or not(exists(//cac:ClassifiedTaxCategory[normalize-space(cbc:ID) = 'S']))
# Tout est lu partout dans le document (« // »). Trois points :
#   - le second membre ne teste pas le régime de taxe : dès qu'un article est
#     de catégorie S, il faut qu'un article de catégorie S soit rattaché au
#     régime VAT, sinon l'assertion est fausse quels que soient les identifiants ;
#   - l'identifiant du vendeur est celui de N'IMPORTE LEQUEL de ses
#     cac:PartyTaxScheme (identifiant de TVA BT-31 ou identifiant fiscal BT-32,
#     aucun régime exigé) ; celui du représentant fiscal (BT-63) doit relever
#     du régime VAT ;
#   - exists(cbc:CompanyID) : l'existence de l'élément suffit, même vide.

def _standard_rated_items(invoice: UblInvoice) -> Tuple[bool, bool]:
    """(un article de catégorie S existe ; un article de catégorie S rattaché au
    régime VAT existe)."""
    classified = _determined(invoice.classified_tax_category_codes, "TAX_CATEGORY_CODES_UNDETERMINED")
    standard = [occurrence for occurrence in classified if _is_standard_rated(occurrence.code)]
    return bool(standard), any(_is_vat_scheme(occurrence.scheme) for occurrence in standard)


def _seller_tax_identifier_exists(invoice: UblInvoice) -> bool:
    """Un cbc:CompanyID existe dans un cac:PartyTaxScheme du vendeur, ou dans un
    cac:PartyTaxScheme de régime VAT du représentant fiscal."""
    seller = _determined(invoice.seller_tax_schemes, "PARTY_TAX_SCHEMES_UNDETERMINED")
    representative = _determined(invoice.tax_representative_tax_schemes, "PARTY_TAX_SCHEMES_UNDETERMINED")
    return any(scheme.company_id is not None for scheme in seller) or any(
        scheme.company_id is not None and _is_vat_scheme(scheme.tax_scheme_id) for scheme in representative)


def _scope_br_s_02(document) -> Scope:
    if not _standard_rated_items(_require_invoice(document))[0]:
        return _NOT_APPLICABLE
    return _EVALUATED


def check_br_s_02(model: object) -> List[RuleError]:
    """BR-S-02 — une facture dont un article est de catégorie « taux normal »
    (S) porte l'identifiant de TVA du vendeur (BT-31), son identifiant fiscal
    (BT-32) ou l'identifiant de TVA de son représentant fiscal (BT-63)
    (assertion ligne 128 du fichier source). R16-a, lot 3 : livrée pour la
    facture seulement."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    standard, standard_vat = _standard_rated_items(invoice)
    identifier = _seller_tax_identifier_exists(invoice)
    if not standard or (standard_vat and identifier):
        return []
    seller = invoice.seller
    return [_violation(
        "BR-S-02", bt="BT-31", field_name="Identifiant de TVA du vendeur",
        xpath=kind.xpath_seller + "/cac:PartyTaxScheme/cbc:CompanyID",
        line=seller.source_line if seller is not None else None,
        variant="identifiant" if standard_vat else "regime", kind=kind,
    )]


# ------------------------------------------------------------
# BR-S-08 — base imposable d'une ventilation au taux normal
# ------------------------------------------------------------
# Règle de contexte ligne 329 (voir _standard_rated_breakdowns : ventilations
# de niveau document de catégorie S et de régime VAT), assertion ligne 330. En
# notant, pour un taux $rate :
#   L(x) = x[cac:Item/cac:ClassifiedTaxCategory/normalize-space(cbc:ID) = 'S']
#           [cac:Item/cac:ClassifiedTaxCategory/xs:decimal(cbc:Percent) = $rate]
#   A    = cac:AllowanceCharge[cac:TaxCategory/normalize-space(cbc:ID) = 'S']
#           [cac:TaxCategory/xs:decimal(cbc:Percent) = $rate]
#   S(x) = sum(../../../L(x)/xs:decimal(cbc:LineExtensionAmount))
#          + sum(../../../A[cbc:ChargeIndicator = true()]/xs:decimal(cbc:Amount))
#          - sum(../../../A[cbc:ChargeIndicator = false()]/xs:decimal(cbc:Amount))
# l'assertion est :
#   every $rate in xs:decimal(cbc:Percent) satisfies (
#     ((exists(//L(cac:InvoiceLine)) or exists(//A))
#      and ((../xs:decimal(cbc:TaxableAmount - 1) < S(cac:InvoiceLine))
#       and (../xs:decimal(cbc:TaxableAmount + 1) > S(cac:InvoiceLine))))
#     or (exists(//L(cac:CreditNoteLine)) or exists(//A))
#     and ((../xs:decimal(cbc:TaxableAmount - 1) < S(cac:CreditNoteLine))
#      and (../xs:decimal(cbc:TaxableAmount + 1) > S(cac:CreditNoteLine))))
# « and » liant plus fort que « or », elle a deux branches : celle des lignes
# de facture, OU celle des lignes d'avoir. Vérifié sur le texte : la seconde
# n'est pas réservée à l'avoir. Le schéma n'admet aucune cac:CreditNoteLine
# dans une facture ; son terme d'existence « exists(//A) » et ses sommes de
# remises et de charges restent pourtant vrais pour une facture. Une facture
# satisfait donc AUSSI l'assertion lorsqu'une remise ou une charge de
# catégorie S à ce taux existe et que la base imposable correspond, à moins
# d'une unité près, aux seules charges diminuées des remises de niveau
# document — sans compter aucune ligne. Les deux branches sont évaluées ; la
# règle n'est violée que si aucune n'est vraie.
# Profondeur : les termes d'existence lisent partout (« // » : `all_lines`,
# `all_allowance_charges`) ; les sommes ne lisent que les enfants directs de
# la racine (« ../../../ » : `lines`, remises et charges de niveau document).
# Une ligne imbriquée peut donc justifier le taux sans entrer dans la somme.
# Prédicats : les deux prédicats d'une ligne (ou d'une remise ou charge) sont
# indépendants — une catégorie de code S, et une catégorie portant le taux —
# et ne testent pas le régime de taxe ; un article ou une remise peut porter
# plusieurs catégories (`classified_tax_categories`, `tax_categories`).
# cbc:ChargeIndicator = true() : comparaison à un booléen ; la valeur du
# document est convertie en xs:boolean (« true » et « 1 », « false » et « 0 »).
# Marges : « cbc:TaxableAmount - 1 » et « cbc:TaxableAmount + 1 » sont écrits
# sur la valeur non typée de l'élément. En XPath 2.0, un opérande non typé
# d'une opération arithmétique est converti en xs:double : la base imposable
# plus ou moins une unité est donc calculée en virgule flottante binaire, puis
# convertie en décimal (valeur exacte du nombre flottant) avant d'être
# comparée aux sommes, qui sont décimales. L'écart n'a d'effet que lorsque la
# base diffère des sommes d'exactement une unité : selon le sens de l'erreur
# de représentation binaire de la base, l'assertion est alors vraie ou fausse
# (par exemple, base 200.70 pour des lignes de 199.70 : vraie ; base 201.00
# pour des lignes de 200.00 : fausse). Ce calcul est reproduit tel quel ;
# aucune tolérance n'est ajoutée ni retirée.
# Un taux absent rend l'assertion vraie (« every » sur une suite vide) : la
# règle ne porte que sur les ventilations de catégorie S qui portent un taux.
# Une base imposable absente rend les deux branches fausses. Un indicateur de
# remise ou charge absent (impossible après le XSD) n'est égal ni à vrai ni à
# faux : l'élément n'entre dans aucune des deux sommes.

def _xs_boolean(raw: Optional[str]) -> Optional[bool]:
    """Valeur xs:boolean d'un texte (« true », « 1 », « false », « 0 ») ; None sinon."""
    text = _normalize_space(raw)
    if text in ("true", "1"):
        return True
    if text in ("false", "0"):
        return False
    return None


def _standard_rated_at(categories, rate: Decimal) -> bool:
    """Les deux prédicats de l'assertion, indépendants : une des catégories a le
    code S, et une des catégories porte le taux."""
    return any(_is_standard_rated(category.category_id) for category in categories) and any(
        category.percent is not None and category.percent == rate for category in categories)


def _line_categories(line) -> list:
    return _determined(line.classified_tax_categories, "LINE_TAX_CATEGORIES_UNDETERMINED")


def _untyped_plus(amount: MonetaryAmount, delta: int) -> Decimal:
    """xs:decimal(cbc:TaxableAmount ± 1) : opération sur une valeur non typée,
    donc en xs:double, convertie ensuite en décimal sans arrondi."""
    return Decimal(float(amount.value) + delta)


def _rated_standard_breakdowns(invoice: UblInvoice) -> List[Tuple[str, str, CreditNoteTaxSubtotal]]:
    """Ventilations de niveau document de catégorie S et de régime VAT qui
    portent un taux."""
    return [entry for entry in _standard_rated_breakdowns(invoice) if entry[2].category.percent_raw is not None]


def _document_level(location) -> bool:
    return location is None or location.document_level


def _scope_br_s_08(document) -> Scope:
    invoice = _require_invoice(document)
    entries = _rated_standard_breakdowns(invoice)
    if not entries:
        return _NOT_APPLICABLE
    charges = _determined(invoice.all_allowance_charges, "ALLOWANCE_CHARGES_UNDETERMINED")
    categories = [subtotal.category for _xpath, _label, subtotal in entries]
    categories += [category for line in invoice.all_lines for category in _line_categories(line)]
    categories += [category for charge in charges for category in charge.tax_categories]
    amounts = [subtotal.taxable_amount for _xpath, _label, subtotal in entries]
    amounts += [line.line_extension_amount for line in invoice.lines]
    document_charges = [charge for charge in charges if _document_level(charge.location)]
    amounts += [charge.amount for charge in document_charges]
    # Indicateur présent mais qui n'est pas un booléen (impossible après le XSD) : la comparaison
    # « cbc:ChargeIndicator = true() » de l'assertion ne peut pas être évaluée.
    indicators = [charge.charge_indicator_raw for charge in document_charges]
    if (any(_unreadable_rate(category) for category in categories) or _unreadable(*amounts)
            or any(raw is not None and _xs_boolean(raw) is None for raw in indicators)):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def _total(amounts: List[MonetaryAmount]) -> Decimal:
    return sum((amount.value for amount in amounts), Decimal(0))


def check_br_s_08(model: object) -> List[RuleError]:
    """BR-S-08 — pour chaque ventilation de niveau document de catégorie « taux
    normal » (S) : base imposable (BT-116) = Σ montants nets des lignes
    (BT-131) + Σ charges (BT-99) − Σ remises (BT-92) de niveau document, de
    catégorie S et au même taux, à moins d'une unité près, selon les deux
    branches de l'assertion (ligne 330 du fichier source). R16-a, lot 3 :
    livrée pour la facture seulement."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    if _scope_br_s_08(invoice)[0] != SCOPE_EVALUATED:
        return []
    charges = _determined(invoice.all_allowance_charges, "ALLOWANCE_CHARGES_UNDETERMINED")
    errors: List[RuleError] = []
    for xpath, label, subtotal in _rated_standard_breakdowns(invoice):
        rate = subtotal.category.percent
        values = {"ventilation": "ventilation " + label, "rate": _normalize_space(subtotal.category.percent_raw)}
        common = dict(
            bt="BT-116", field_name="Base imposable de la ventilation de TVA", xpath=xpath + "/cbc:TaxableAmount",
            line=subtotal.source_line, received=_shown(subtotal.taxable_amount) or None, kind=kind,
        )
        taxable = subtotal.taxable_amount
        if taxable is None:
            errors.append(_violation("BR-S-08", variant="operande",
                                     values={"ventilation": values["ventilation"]}, **common))
            continue
        # Existence : partout dans le document.
        line_exists = any(_standard_rated_at(_line_categories(line), rate) for line in invoice.all_lines)
        charge_exists = any(_standard_rated_at(charge.tax_categories, rate) for charge in charges)
        # Sommes : enfants directs de la racine seulement.
        line_amounts = [
            line.line_extension_amount for line in invoice.lines
            if line.line_extension_amount is not None and _standard_rated_at(_line_categories(line), rate)
        ]
        document_charges = [
            charge for charge in charges
            if _document_level(charge.location) and charge.amount is not None
            and _standard_rated_at(charge.tax_categories, rate)
        ]
        charge_amounts = [c.amount for c in document_charges if _xs_boolean(c.charge_indicator_raw) is True]
        allowance_amounts = [c.amount for c in document_charges if _xs_boolean(c.charge_indicator_raw) is False]
        adjustments = _total(charge_amounts) - _total(allowance_amounts)
        with_lines = _total(line_amounts) + adjustments
        lower, upper = _untyped_plus(taxable, -1), _untyped_plus(taxable, 1)
        # Branche des lignes de facture.
        if (line_exists or charge_exists) and lower < with_lines and upper > with_lines:
            continue
        # Branche des lignes d'avoir : aucune dans une facture, sa somme de lignes est nulle.
        if charge_exists and lower < adjustments and upper > adjustments:
            continue
        if not (line_exists or charge_exists):
            errors.append(_violation("BR-S-08", variant="sans_origine", values=values, **common))
            continue
        currency = _common_currency(taxable, *line_amounts, *charge_amounts, *allowance_amounts)
        detail = ["somme des lignes : " + _with_currency(_plain(_total(line_amounts)), currency)]
        if charge_amounts:
            detail.append("charges : " + _with_currency(_plain(_total(charge_amounts)), currency))
        if allowance_amounts:
            detail.append("remises : " + _with_currency(_plain(_total(allowance_amounts)), currency))
        values.update(observed=_shown_money(taxable), expected=_with_currency(_plain(with_lines), currency),
                      detail=", ".join(detail))
        errors.append(_violation("BR-S-08", variant="ecart", values=values, expected=_plain(with_lines), **common))
    return errors


# ============================================================
# R16-a, lot 4 — totaux des remises et des charges de niveau document :
# BR-CO-11 et BR-CO-12, livrées pour la facture seulement
# ============================================================
# Fichier source : EN16931-UBL-validation-preprocessed.sch, pattern UBL-model,
# règle de contexte cac:LegalMonetaryTotal (ligne 57).
# BR-CO-11 (ligne 63) :
#   xs:decimal(cbc:AllowanceTotalAmount)
#     = (round(sum(../cac:AllowanceCharge[cbc:ChargeIndicator=false()]/xs:decimal(cbc:Amount)) * 10 * 10) div 100)
#   or (not(cbc:AllowanceTotalAmount) and not(../cac:AllowanceCharge[cbc:ChargeIndicator=false()]))
# BR-CO-12 (ligne 64) :
#   xs:decimal(cbc:ChargeTotalAmount)
#     = (round(sum(../cac:AllowanceCharge[cbc:ChargeIndicator=true()]/xs:decimal(cbc:Amount)) * 10 * 10) div 100)
#   or (not(cbc:ChargeTotalAmount) and not(../cac:AllowanceCharge[cbc:ChargeIndicator=true()]))
# Même forme pour les deux règles : le total déclaré (BT-107 pour les remises,
# BT-108 pour les charges) est égal à la somme des montants (BT-92, BT-99) des
# remises — ou des charges — de niveau document ; ou bien il n'y a ni total ni
# remise (ou charge) de niveau document.
#   1. profondeur — « ../cac:AllowanceCharge » : les enfants directs du parent
#      du bloc des totaux, c'est-à-dire de la racine (`allowance_charges` du
#      modèle). Une remise ou une charge portée par une ligne, ou placée dans
#      un autre élément, n'entre ni dans la somme ni dans le test de présence ;
#   2. ordre des règles du pattern — les règles qui précèdent la ligne 57 ont
#      pour contexte cac:AdditionalDocumentReference (ligne 24), cbc:EndpointID
#      de l'acheteur (27), cac:PostalAddress de l'acheteur (30),
#      cbc:PrimaryAccountNumberID (33), cac:Address d'un lieu de livraison (36)
#      et les cac:AllowanceCharge enfants de la racine (39 et 48). Aucune ne
#      capte un cac:LegalMonetaryTotal : le bloc des totaux est bien traité par
#      la règle 57 ;
#   3. existence et contenu — « cbc:ChargeIndicator = false() » compare la
#      valeur du document à un booléen : elle est convertie en xs:boolean
#      (« false » et « 0 » valent faux, « true » et « 1 » valent vrai), comme
#      pour BR-S-08. « not(cbc:AllowanceTotalAmount) » teste l'absence de
#      l'élément.
# Seule la somme est arrondie au centime ; le total déclaré est comparé tel
# quel. Sans aucune remise (ou charge) de niveau document, la somme vaut zéro :
# un total déclaré nul satisfait donc la première branche, un total déclaré
# non nul viole la règle. Total absent alors qu'une remise (ou charge) de
# niveau document existe : les deux branches sont fausses — la règle est
# violée, et le message dit que le total manque. Une remise sans montant
# (impossible après le XSD) n'apporte rien à la somme, mais compte pour le
# test de présence, comme dans l'assertion.
# Montant présent mais illisible, ou indicateur qui n'est pas un booléen
# (impossibles après le XSD) : règle NON ÉVALUABLE, ni violation ni succès. Un
# indicateur absent (impossible après le XSD) n'est égal ni à vrai ni à faux :
# l'élément n'est ni une remise ni une charge.
# Les deux règles sont écrites pour les deux types de document (comme
# BR-CO-16) ; elles ne figurent pas dans la composition de l'avoir, et leurs
# textes n'existent que dans le registre de la facture.

@dataclass(frozen=True)
class _AllowanceTotalRule:
    """Ce qui distingue BR-CO-11 (remises) de BR-CO-12 (charges)."""

    rule_id: str
    charge: bool                      # valeur de cbc:ChargeIndicator des éléments additionnés
    attribute: str                    # total déclaré, dans le bloc des totaux du modèle
    tag: str
    bt: str
    field_name: str
    singular: str                     # « remise » / « charge »
    plural: str
    absent_variant: str               # formulation « total déclaré sans remise (ou charge) »


_BR_CO_11 = _AllowanceTotalRule(
    rule_id="BR-CO-11", charge=False, attribute="allowance_total_amount", tag="cbc:AllowanceTotalAmount",
    bt="BT-107", field_name="Total des remises de niveau document",
    singular="remise", plural="remises", absent_variant="sans_remise")
_BR_CO_12 = _AllowanceTotalRule(
    rule_id="BR-CO-12", charge=True, attribute="charge_total_amount", tag="cbc:ChargeTotalAmount",
    bt="BT-108", field_name="Total des charges de niveau document",
    singular="charge", plural="charges", absent_variant="sans_charge")


def _summed_allowance_charges(document, charge: bool) -> list:
    """../cac:AllowanceCharge[cbc:ChargeIndicator = false()] (remises) ou
    [… = true()] (charges) : remises ou charges de niveau document seulement."""
    return [item for item in document.allowance_charges if _xs_boolean(item.charge_indicator_raw) is charge]


def _scope_allowance_total(document, rule: _AllowanceTotalRule) -> Scope:
    total = document.monetary_total
    if total is None:
        return _NOT_APPLICABLE
    # Indicateur présent mais qui n'est pas un booléen : la comparaison de l'assertion ne peut pas être évaluée.
    if any(item.charge_indicator_raw is not None and _xs_boolean(item.charge_indicator_raw) is None
           for item in document.allowance_charges):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    amounts = [item.amount for item in _summed_allowance_charges(document, rule.charge)]
    if _unreadable(getattr(total, rule.attribute), *amounts):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    return _EVALUATED


def _scope_br_co_11(document) -> Scope:
    return _scope_allowance_total(document, _BR_CO_11)


def _scope_br_co_12(document) -> Scope:
    return _scope_allowance_total(document, _BR_CO_12)


def _check_allowance_total(model: object, rule: _AllowanceTotalRule) -> List[RuleError]:
    kind = _document_kind(model)
    if _scope_allowance_total(model, rule)[0] != SCOPE_EVALUATED:
        return []
    total = model.monetary_total
    declared_amount = getattr(total, rule.attribute)
    declared = _decimal_of(declared_amount)
    items = _summed_allowance_charges(model, rule.charge)
    common = dict(
        bt=rule.bt, field_name=rule.field_name, xpath=kind.xpath_total + "/" + rule.tag, line=total.source_line,
        received=_shown(declared_amount) or None, kind=kind,
    )
    scope = f"à l'ensemble {kind.de_document}"
    if declared is None:
        if not items:
            return []                                 # seconde branche : ni total, ni remise (ou charge)
        presence = (f"qu'une {rule.singular} est appliquée {scope}" if len(items) == 1
                    else f"que {len(items)} {rule.plural} sont appliquées {scope}")
        return [_violation(rule.rule_id, variant="operande", values={"presence": presence}, **common)]
    amounts = [item.amount for item in items if item.amount is not None]
    expected = _round2(_total(amounts))
    if declared == expected:
        return []
    currency = _common_currency(declared_amount, *amounts)
    values = {"observed": _shown_money(declared_amount)}
    if not items:
        return [_violation(rule.rule_id, variant=rule.absent_variant, values=values,
                           expected=f"{expected:.2f}", **common)]
    basis = (f"au montant de la {rule.singular} appliquée {scope}" if len(items) == 1
             else f"à la somme des montants des {len(items)} {rule.plural} appliquées {scope}")
    values.update(basis=basis, expected=_with_currency(f"{expected:.2f}", currency))
    return [_violation(rule.rule_id, variant="ecart", values=values, expected=f"{expected:.2f}", **common)]


def check_br_co_11(model: object) -> List[RuleError]:
    """BR-CO-11 — contexte cac:LegalMonetaryTotal : total des remises de niveau
    document (BT-107) = Σ montants des remises de niveau document (BT-92), la
    somme étant arrondie au centime ; ou ni total ni remise de niveau document
    (assertion ligne 63 du fichier source). R16-a, lot 4 : livrée pour la
    facture seulement."""
    return _check_allowance_total(model, _BR_CO_11)


def check_br_co_12(model: object) -> List[RuleError]:
    """BR-CO-12 — contexte cac:LegalMonetaryTotal : total des charges de niveau
    document (BT-108) = Σ montants des charges de niveau document (BT-99), la
    somme étant arrondie au centime ; ou ni total ni charge de niveau document
    (assertion ligne 64 du fichier source). R16-a, lot 4 : livrée pour la
    facture seulement."""
    return _check_allowance_total(model, _BR_CO_12)


# ============================================================
# R16-a, lot 5 — remises et charges de niveau document : BR-32, BR-33 (remises),
# BR-37 et BR-38 (charges), livrées pour la facture seulement
# ============================================================
# Fichier source : EN16931-UBL-validation-preprocessed.sch, pattern UBL-model.
# Règle de contexte des remises (ligne 39) :
#   /ubl:Invoice/cac:AllowanceCharge[cbc:ChargeIndicator = false()]
#   | /cn:CreditNote/cac:AllowanceCharge[cbc:ChargeIndicator = false()]
#   BR-32 (ligne 41)  exists(cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/cbc:ID)
#   BR-33 (ligne 42)  exists(cbc:AllowanceChargeReason) or exists(cbc:AllowanceChargeReasonCode)
# Règle de contexte des charges (ligne 48) :
#   /ubl:Invoice/cac:AllowanceCharge[cbc:ChargeIndicator = true()]
#   | /cn:CreditNote/cac:AllowanceCharge[cbc:ChargeIndicator = true()]
#   BR-37 (ligne 50)  exists(cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/cbc:ID)
#   BR-38 (ligne 51)  exists(cbc:AllowanceChargeReason) or exists(cbc:AllowanceChargeReasonCode)
# Même forme pour les remises et pour les charges : chaque remise (ou charge)
# de niveau document porte le code de sa catégorie de TVA (BT-95, BT-102), et
# son motif ou le code de ce motif (BT-97 ou BT-98, BT-104 ou BT-105).
#   1. profondeur — les deux contextes sont absolus : seuls les
#      cac:AllowanceCharge enfants directs de la racine sont visés. Une remise
#      ou une charge portée par une ligne, par un prix ou par un autre élément
#      ne l'est pas (celle d'une ligne relève des règles de contexte des lignes
#      150 et 158, hors lot). Les règles lisent `all_allowance_charges` — chaque
#      cac:AllowanceCharge du document, avec son emplacement réel, chacune de
#      ses cac:TaxCategory et son motif tel que déclaré — et n'en retiennent
#      que les éléments de niveau document ;
#   2. ordre des règles du pattern — un nœud n'est traité que par la première
#      règle dont le contexte lui correspond. Relevé : les règles qui précèdent
#      la ligne 39 ont pour contexte cac:AdditionalDocumentReference (ligne 24),
#      cbc:EndpointID de l'acheteur (27), cac:PostalAddress de l'acheteur (30),
#      cbc:PrimaryAccountNumberID d'un cac:CardAccount (33) et cac:Address d'un
#      lieu de livraison (36). Aucune ne capte un cac:AllowanceCharge : chaque
#      remise de niveau document est bien traitée par la règle 39. Une charge
#      n'est pas captée par la règle 39 (son indicateur n'est pas faux) : elle
#      est bien traitée par la règle 48 ;
#   3. existence et contenu — « cbc:ChargeIndicator = false() » compare la
#      valeur du document à un booléen : elle est convertie en xs:boolean
#      (« false » et « 0 » valent faux, « true » et « 1 » valent vrai), comme
#      pour BR-S-08, BR-CO-11 et BR-CO-12. BR-32 et BR-37 testent l'existence
#      du cbc:ID d'une catégorie rattachée au régime VAT : un cbc:ID présent
#      mais vide existe ; une catégorie d'un autre régime ne compte pas, même
#      avec un code ; le schéma admet plusieurs cac:TaxCategory, une seule
#      catégorie de régime VAT portant un cbc:ID suffit. BR-33 et BR-38 testent
#      l'existence du motif ou de son code : un élément présent, même vide,
#      satisfait la règle.
# Dans le même contexte, BR-31 et BR-36 (montant de la remise ou de la charge)
# sont interceptées par le XSD, qui impose cbc:Amount dans tout
# cac:AllowanceCharge ; elles ne sont pas livrées. Le schéma rend en revanche
# facultatifs cac:TaxCategory, son cbc:ID, cbc:AllowanceChargeReason et
# cbc:AllowanceChargeReasonCode : la violation des quatre règles du lot est
# atteignable par un document conforme au schéma. Les autres assertions de ces
# deux contextes (BR-CO-05, BR-CO-06, BR-CO-21, BR-CO-22, BR-DEC-…) sont hors
# lot.
# Indicateur qui n'est pas un booléen (impossible après le XSD) : la
# comparaison des deux contextes ne peut pas être évaluée — les quatre règles
# sont NON ÉVALUABLES, ni violation ni succès. Indicateur absent (impossible
# après le XSD) : il n'est égal ni à vrai ni à faux, l'élément n'est ni une
# remise ni une charge. Sans remise (ou sans charge) de niveau document, la
# règle n'a pas de contexte : NON APPLICABLE.
# Ces règles lisent des données que seul le modèle de la facture porte : elles
# refusent tout autre modèle, avoir compris (comme BR-S-01, BR-S-02 et
# BR-S-08). Aucune ne figure dans la composition de l'avoir, et leurs textes
# n'existent que dans le registre de la facture.

@dataclass(frozen=True)
class _DocumentLevelItems:
    """Ce qui distingue les remises (BR-32, BR-33) des charges (BR-37, BR-38)."""

    charge: bool                      # valeur de cbc:ChargeIndicator des éléments visés
    noun: str                         # « remise » / « charge » : désignation, nom de champ, valeur du gabarit
    category_rule_id: str             # code de catégorie de TVA
    category_bt: str
    reason_rule_id: str               # motif ou code de motif
    reason_bt: str


_DOCUMENT_ALLOWANCES = _DocumentLevelItems(
    charge=False, noun="remise", category_rule_id="BR-32", category_bt="BT-95",
    reason_rule_id="BR-33", reason_bt="BT-97")
_DOCUMENT_CHARGES = _DocumentLevelItems(
    charge=True, noun="charge", category_rule_id="BR-37", category_bt="BT-102",
    reason_rule_id="BR-38", reason_bt="BT-104")


def _root_allowance_charges(invoice: UblInvoice) -> list:
    """/ubl:Invoice/cac:AllowanceCharge : remises et charges enfants directs de
    la racine, dans l'ordre du document."""
    every = _determined(invoice.all_allowance_charges, "ALLOWANCE_CHARGES_UNDETERMINED")
    return [item for item in every if _document_level(item.location)]


def _document_level_items(invoice: UblInvoice, items: _DocumentLevelItems) -> List[Tuple[str, str, object]]:
    """(emplacement XML réel, désignation, élément) pour chaque remise — ou
    chaque charge — de niveau document.

    Désignation : « remise appliquée à l'ensemble de la facture », précédée de
    son rang parmi les remises de niveau document lorsqu'il y en a plusieurs
    (« 2e remise appliquée… »), et suivie de son montant tel que déclaré, avec
    sa devise (« (10.00 EUR) »). L'emplacement publié est le chemin réel de
    l'élément (`location.path`, dont l'indice porte sur tous les
    cac:AllowanceCharge de la racine, remises et charges confondues) ; sans
    emplacement connu (modèle construit sans parser), il est reconstitué
    d'après la position de l'élément."""
    kind = _INVOICE_KIND
    base = f"{kind.xpath_root}/cac:AllowanceCharge"
    every = _root_allowance_charges(invoice)
    selected = [(position, item) for position, item in enumerate(every, 1)
                if _xs_boolean(item.charge_indicator_raw) is items.charge]
    entries: List[Tuple[str, str, object]] = []
    for rank, (position, item) in enumerate(selected, 1):
        if item.location is not None:
            xpath = item.location.path
        else:
            xpath = f"{base}[{position}]" if len(every) > 1 else base
        label = f"{items.noun} appliquée à l'ensemble {kind.de_document}"
        if len(selected) > 1:
            label = f"{_ordinal(rank)} {label}"
        if _shown(item.amount):
            label += f" ({_shown_money(item.amount)})"
        entries.append((xpath, label, item))
    return entries


def _scope_document_level_items(document, items: _DocumentLevelItems) -> Scope:
    invoice = _require_invoice(document)
    every = _root_allowance_charges(invoice)
    # Indicateur présent mais qui n'est pas un booléen : la comparaison du contexte ne peut pas être évaluée.
    if any(item.charge_indicator_raw is not None and _xs_boolean(item.charge_indicator_raw) is None
           for item in every):
        return (SCOPE_NOT_EVALUABLE, MOTIF_UNREADABLE_VALUE)
    if not any(_xs_boolean(item.charge_indicator_raw) is items.charge for item in every):
        return _NOT_APPLICABLE
    return _EVALUATED


def _scope_document_allowances(document) -> Scope:
    return _scope_document_level_items(document, _DOCUMENT_ALLOWANCES)


def _scope_document_charges(document) -> Scope:
    return _scope_document_level_items(document, _DOCUMENT_CHARGES)


def _item_line(item) -> Optional[int]:
    return item.location.line if item.location is not None else None


def _check_item_vat_category(model: object, items: _DocumentLevelItems) -> List[RuleError]:
    """exists(cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/cbc:ID)
    pour chaque remise — ou chaque charge — de niveau document."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    if _scope_document_level_items(invoice, items)[0] != SCOPE_EVALUATED:
        return []
    errors: List[RuleError] = []
    for xpath, label, item in _document_level_items(invoice, items):
        categories = list(item.tax_categories)
        vat = [category for category in categories if _is_vat_scheme(category.tax_scheme_id)]
        if any(category.category_id is not None for category in vat):
            continue                                  # un cbc:ID existe (même vide) dans une catégorie de régime VAT
        if vat or not categories:
            # Aucune catégorie, ou catégorie de régime VAT sans code.
            variant, received = "absente", None
        else:
            # Des catégories, mais aucune n'est rattachée au régime VAT : leur code ne compte pas.
            schemes = _distinct([category.tax_scheme_id for category in categories if category.tax_scheme_id])
            variant, received = "regime", ", ".join(schemes) or None
        errors.append(_violation(
            items.category_rule_id, bt=items.category_bt,
            field_name=f"Code de catégorie de TVA de la {items.noun} de niveau document",
            xpath=xpath + "/cac:TaxCategory/cbc:ID", line=_item_line(item),
            variant=variant, values={items.noun: label}, received=received, kind=kind,
        ))
    return errors


def _check_item_reason(model: object, items: _DocumentLevelItems) -> List[RuleError]:
    """exists(cbc:AllowanceChargeReason) or exists(cbc:AllowanceChargeReasonCode)
    pour chaque remise — ou chaque charge — de niveau document."""
    invoice = _require_invoice(model)
    kind = _INVOICE_KIND
    if _scope_document_level_items(invoice, items)[0] != SCOPE_EVALUATED:
        return []
    return [
        _violation(
            items.reason_rule_id, bt=items.reason_bt, field_name=f"Motif de la {items.noun} de niveau document",
            xpath=xpath + "/cbc:AllowanceChargeReason", line=_item_line(item),
            values={items.noun: label}, kind=kind,
        )
        for xpath, label, item in _document_level_items(invoice, items)
        # Un élément présent, même vide, existe.
        if not item.reasons and item.reason_code is None
    ]


def check_br_32(model: object) -> List[RuleError]:
    """BR-32 — chaque remise de niveau document (BG-20) porte le code de sa
    catégorie de TVA (BT-95), dans une catégorie rattachée au régime VAT
    (assertion ligne 41 du fichier source). R16-a, lot 5 : livrée pour la
    facture seulement."""
    return _check_item_vat_category(model, _DOCUMENT_ALLOWANCES)


def check_br_33(model: object) -> List[RuleError]:
    """BR-33 — chaque remise de niveau document (BG-20) porte son motif (BT-97)
    ou le code de ce motif (BT-98) (assertion ligne 42 du fichier source).
    R16-a, lot 5 : livrée pour la facture seulement."""
    return _check_item_reason(model, _DOCUMENT_ALLOWANCES)


def check_br_37(model: object) -> List[RuleError]:
    """BR-37 — chaque charge de niveau document (BG-21) porte le code de sa
    catégorie de TVA (BT-102), dans une catégorie rattachée au régime VAT
    (assertion ligne 50 du fichier source). R16-a, lot 5 : livrée pour la
    facture seulement."""
    return _check_item_vat_category(model, _DOCUMENT_CHARGES)


def check_br_38(model: object) -> List[RuleError]:
    """BR-38 — chaque charge de niveau document (BG-21) porte son motif (BT-104)
    ou le code de ce motif (BT-105) (assertion ligne 51 du fichier source).
    R16-a, lot 5 : livrée pour la facture seulement."""
    return _check_item_reason(model, _DOCUMENT_CHARGES)


# ============================================================
# Composition — ordre d'exécution, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Les coverage_id proviennent de MATRICE_Q9_FINALE.csv ; plusieurs
# règles peuvent relever de la même couverture (aucun double comptage). Les
# compléments syntaxiques portent un identifiant SYN-, les règles de listes de
# codes n'ont pas de coverage_id.

IMPLEMENTATIONS = (
    ("EN16931-CN.BR-02", "BR-02", "COV-CN-02", check_cn_br_02),
    ("EN16931-CN.BR-04", "BR-04", "COV-CN-03", check_cn_br_04),
    ("EN16931-CN.BR-05", "BR-05", "COV-CN-04", check_cn_br_05),
    ("EN16931-CN.BR-06", "BR-06", "COV-CN-05", check_cn_br_06),
    ("EN16931-CN.BR-07", "BR-07", "COV-CN-06", check_cn_br_07),
    ("EN16931-CN.BR-08", "BR-08", "COV-CN-05", check_cn_br_08),
    ("EN16931-CN.BR-09", "BR-09", "COV-CN-05", check_cn_br_09),
    ("EN16931-CN.BR-10", "BR-10", "COV-CN-06", check_cn_br_10),
    # Lot 2
    ("EN16931-CN.BR-12", "BR-12", "COV-CN-07", check_cn_br_12),
    ("EN16931-CN.BR-13", "BR-13", "COV-CN-07", check_cn_br_13),
    ("EN16931-CN.BR-14", "BR-14", "COV-CN-07", check_cn_br_14),
    ("EN16931-CN.BR-45", "BR-45", "COV-CN-15", check_cn_br_45),
    ("EN16931-CN.BR-47", "BR-47", "COV-CN-15", check_cn_br_47),
    ("EN16931-CN.BR-48", "BR-48", "COV-CN-15", check_cn_br_48),
    # Lot 3
    ("EN16931-CN.BR-21", "BR-21", "COV-CN-16", check_cn_br_21),
    ("EN16931-CN.BR-22", "BR-22", "COV-CN-16", check_cn_br_22),
    ("EN16931-CN.BR-24", "BR-24", "COV-CN-16", check_cn_br_24),
    ("EN16931-CN.BR-25", "BR-25", "COV-CN-16", check_cn_br_25),
    ("EN16931-CN.BR-26", "BR-26", "COV-CN-16", check_cn_br_26),
    # Lot 4 — métier, compléments syntaxiques (SYN-) et listes de codes (sans coverage_id)
    ("EN16931-CN.BR-29", "BR-29", "COV-CN-24", check_cn_br_29),
    ("EN16931-CN.BR-53", "BR-53", "COV-CN-25", check_cn_br_53),
    ("EN16931-CN.BR-50", "BR-50", "COV-CN-23", check_cn_br_50),
    ("EN16931-CN.UBL-SR-44", "UBL-SR-44", "SYN-CN-02", check_cn_ubl_sr_44),
    ("EN16931-CN.UBL-SR-47", "UBL-SR-47", "SYN-CN-03", check_cn_ubl_sr_47),
    ("EN16931-CN.BR-CL-16", "BR-CL-16", None, check_cn_br_cl_16),
    ("EN16931-CN.BR-CL-18", "BR-CL-18", None, check_cn_br_cl_18),
    # Lot 5
    ("EN16931-CN.BR-CO-13", "BR-CO-13", "COV-CN-10", check_cn_br_co_13),
    ("EN16931-CN.BR-CO-15", "BR-CO-15", "COV-CN-12", check_cn_br_co_15),
    ("EN16931-CN.BR-S-09", "BR-S-09", "COV-CN-14", check_cn_br_s_09),
    ("EN16931-CN.BR-E-01", "BR-E-01", "COV-CN-22", check_cn_br_e_01),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Portée par implémentation : une règle absente de cette table est toujours
# évaluée lorsqu'elle est appelée (son contexte est la racine du document).
_SCOPES: dict[str, Callable[[CreditNote], Scope]] = {
    "EN16931-CN.BR-06": lambda credit_note: _scope_legal_name(credit_note.seller),
    "EN16931-CN.BR-07": lambda credit_note: _scope_legal_name(credit_note.buyer),
    "EN16931-CN.BR-09": _scope_br_09,
    "EN16931-CN.BR-12": _scope_monetary_total,
    "EN16931-CN.BR-13": _scope_monetary_total,
    "EN16931-CN.BR-14": _scope_monetary_total,
    "EN16931-CN.BR-45": _scope_breakdowns,
    "EN16931-CN.BR-47": _scope_breakdowns,
    "EN16931-CN.BR-48": _scope_breakdowns,
    "EN16931-CN.BR-21": _scope_lines,
    "EN16931-CN.BR-22": _scope_lines,
    "EN16931-CN.BR-24": _scope_lines,
    "EN16931-CN.BR-25": _scope_lines,
    "EN16931-CN.BR-26": _scope_lines,
    "EN16931-CN.BR-29": _scope_br_29,
    "EN16931-CN.BR-53": _scope_br_53,
    "EN16931-CN.BR-50": _scope_br_50,
    "EN16931-CN.BR-CL-16": _scope_br_cl_16,
    "EN16931-CN.BR-CL-18": _scope_br_cl_18,
    "EN16931-CN.BR-CO-13": _scope_monetary_total,
    "EN16931-CN.BR-CO-15": _scope_br_co_15,
    "EN16931-CN.BR-S-09": _scope_br_s_09,
    "EN16931-CN.BR-E-01": _scope_br_e_01,
}

# Listes de codes réellement exécutées par ce module (identifiant -> valeurs).
CODE_LISTS = {
    CODE_LIST_BR_CL_16_ID: CODE_LIST_BR_CL_16,
    CODE_LIST_BR_CL_18_ID: CODE_LIST_BR_CL_18,
}


# Portée des règles communes aux deux types de document, par identifiant
# officiel de règle (mêmes prédicats que ci-dessus). Utilisée par la
# composition de la facture ; une règle commune absente de cette table est
# toujours évaluée lorsqu'elle est appelée.
SHARED_SCOPES: dict[str, Callable[[object], Scope]] = {
    "BR-06": lambda document: _scope_legal_name(document.seller),
    "BR-07": lambda document: _scope_legal_name(document.buyer),
    "BR-09": _scope_br_09,
    "BR-11": _scope_br_11,
    # R16-a, lot 2
    "BR-12": _scope_monetary_total,
    "BR-13": _scope_monetary_total,
    "BR-14": _scope_monetary_total,
    "BR-CO-10": _scope_br_co_10,
    "BR-CO-13": _scope_monetary_total,
    "BR-CO-15": _scope_br_co_15,
    "BR-CO-16": _scope_br_co_16,
    # R16-a, lot 3 (BR-CO-18 : contexte racine, toujours évaluée)
    "BR-45": _scope_breakdowns,
    "BR-47": _scope_breakdowns,
    "BR-48": _scope_breakdowns,
    "BR-CO-14": _scope_br_co_14,
    "BR-CO-17": _scope_br_co_17,
    "BR-S-01": _scope_br_s_01,
    "BR-S-02": _scope_br_s_02,
    "BR-S-08": _scope_br_s_08,
    "BR-S-09": _scope_br_s_09,
    # R16-a, lot 4
    "BR-21": _scope_lines,
    "BR-22": _scope_lines,
    "BR-23": _scope_lines,
    "BR-25": _scope_lines,
    "BR-26": _scope_lines,
    "BR-CO-11": _scope_br_co_11,
    "BR-CO-12": _scope_br_co_12,
    # R16-a, lot 5
    "BR-32": _scope_document_allowances,
    "BR-33": _scope_document_allowances,
    "BR-37": _scope_document_charges,
    "BR-38": _scope_document_charges,
    "BR-50": _scope_br_50,
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de ce module pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    credit_note = _require_credit_note(model)
    scope = _SCOPES.get(implementation_id)
    return scope(credit_note) if scope is not None else _EVALUATED
