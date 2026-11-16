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
# Non implémentées ici (frontières de validation documentées) :
#   - BR-01 (BT-24) : le marqueur exact cbc:CustomizationID conditionne la
#     reconnaissance du profil ; un document sans ce marqueur n'atteint jamais
#     les règles métier ;
#   - BR-03 (BT-2) : l'absence ou la vacuité de cbc:IssueDate est déjà rejetée
#     par le XSD (élément obligatoire de type date).
#
# Conventions :
#   - « vide » a le sens de normalize-space(x) = '' : seuls les espaces XML
#     (#x20, #x9, #xD, #xA) sont ignorés ; un espace insécable est une valeur ;
#   - chaque règle a un statut de portée pour le document traité : ÉVALUÉE,
#     NON APPLICABLE (son contexte est absent du document) ou NON ÉVALUABLE
#     (l'assertion officielle ne peut pas être évaluée sans ambiguïté). Une
#     règle non applicable ou non évaluable n'émet aucune violation et n'est
#     jamais comptée comme évaluée ;
#   - une précondition indéterminée (modèle non rempli par le parser) lève une
#     exception : défaillance technique traitée par le dispatcher, jamais une
#     violation métier.

from __future__ import annotations

import re
from typing import Callable, Iterator, List, Optional, Tuple

from messages.message_templates import EN16931_REGISTRY, en16931_template_id
from models.credit_note import CreditNote, CreditNoteLine, CreditNoteParty, CreditNoteTaxSubtotal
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

Scope = Tuple[str, Optional[str]]
_EVALUATED: Scope = (SCOPE_EVALUATED, None)

# Espaces XML (définition de normalize-space) — jamais str.strip() sans argument.
XML_WHITESPACE = " \t\r\n"
_XML_WHITESPACE_RUN = re.compile("[ \t\r\n]+")

# Libellé du document dans les messages : fixé par le type du modèle reçu,
# jamais déduit d'un nom de fichier.
_DOCUMENT_LABEL = "l'avoir"

_XPATH_ROOT = "/cn:CreditNote"
_XPATH_SELLER = _XPATH_ROOT + "/cac:AccountingSupplierParty/cac:Party"
_XPATH_BUYER = _XPATH_ROOT + "/cac:AccountingCustomerParty/cac:Party"


def _require_credit_note(model: object) -> CreditNote:
    if not isinstance(model, CreditNote):
        raise TypeError("CREDIT_NOTE_MODEL_REQUIRED")
    return model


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
    rule_id: str, *, bt: str, field_name: str, xml_tag: str, xpath: str, line: Optional[int],
    values: Optional[dict] = None, received: Optional[str] = None, expected: Optional[str] = None,
) -> RuleError:
    """Construit la violation et rend son message. `values` : valeurs propres
    au template de la règle (occurrence, cause, opérandes…)."""
    placeholders = {"rule_id": rule_id, "document_label": _DOCUMENT_LABEL, "xpath": xpath}
    if values:
        placeholders.update(values)
    rendered = EN16931_REGISTRY.render(en16931_template_id(rule_id), placeholders)
    return RuleError(
        code="REJ_SEMAN",
        rule_id=rule_id,
        bt=bt,
        field_name=field_name,
        xml_tag=xml_tag,
        received_value=received,
        expected_value=expected,
        message=rendered.message,
        recommendation=rendered.recommendation or "",
        line=line,
    )


def _header_line(credit_note: CreditNote, key: str) -> Optional[int]:
    return credit_note.xml_lines.get(key)


def _address_presence(party: Optional[CreditNoteParty]) -> bool:
    """Présence de cac:PostalAddress. Partie absente : aucune adresse. Présence
    non déterminée par le parser : précondition indisponible (exception)."""
    if party is None:
        return False
    if party.postal_address_present is None:
        raise ValueError("POSTAL_ADDRESS_PRESENCE_UNDETERMINED")
    return party.postal_address_present


def _legal_names(party: Optional[CreditNoteParty]) -> List[str]:
    """Texte de chaque cac:PartyLegalEntity/cbc:RegistrationName de la partie."""
    if party is None:
        return []
    if party.registration_names is None:
        raise ValueError("REGISTRATION_NAMES_UNDETERMINED")
    return party.registration_names


# ============================================================
# En-tête
# ============================================================

def check_cn_br_02(model: object) -> List[RuleError]:
    """BR-02 — normalize-space(cbc:ID) != '' : numéro du document (BT-1).
    L'élément est obligatoire dans le XSD ; seul un numéro vide ou composé
    d'espaces XML atteint cette règle."""
    credit_note = _require_credit_note(model)
    if not _blank(credit_note.credit_note_id):
        return []
    return [_violation(
        "BR-02", bt="BT-1", field_name="Numéro de l'avoir", xml_tag="cbc:ID",
        xpath=_XPATH_ROOT + "/cbc:ID", line=_header_line(credit_note, "credit_note_id"),
    )]


def check_cn_br_04(model: object) -> List[RuleError]:
    """BR-04 — normalize-space(cbc:CreditNoteTypeCode) != '' : code de type (BT-3)."""
    credit_note = _require_credit_note(model)
    if not _blank(credit_note.credit_note_type_code):
        return []
    return [_violation(
        "BR-04", bt="BT-3", field_name="Code de type de l'avoir", xml_tag="cbc:CreditNoteTypeCode",
        xpath=_XPATH_ROOT + "/cbc:CreditNoteTypeCode",
        line=_header_line(credit_note, "credit_note_type_code"),
    )]


def check_cn_br_05(model: object) -> List[RuleError]:
    """BR-05 — normalize-space(cbc:DocumentCurrencyCode) != '' : devise (BT-5)."""
    credit_note = _require_credit_note(model)
    if not _blank(credit_note.document_currency_code):
        return []
    return [_violation(
        "BR-05", bt="BT-5", field_name="Code de devise du document", xml_tag="cbc:DocumentCurrencyCode",
        xpath=_XPATH_ROOT + "/cbc:DocumentCurrencyCode",
        line=_header_line(credit_note, "document_currency_code"),
    )]


# ============================================================
# Nom légal des parties (BR-06 / BR-07)
# ============================================================
# Assertion : normalize-space(.../cac:Party/cac:PartyLegalEntity/cbc:RegistrationName) != ''.
# Le XSD autorise plusieurs cac:PartyLegalEntity. En XPath 2.0 (queryBinding
# xslt2), normalize-space() n'accepte qu'une valeur :
#   - aucun RegistrationName dans la partie  → chaîne vide → violation ;
#   - exactement un                          → sa valeur est testée ;
#   - plusieurs                              → l'assertion officielle n'est pas
#     évaluable (erreur de type) : la règle est déclarée NON ÉVALUABLE, sans
#     choisir arbitrairement une occurrence et sans émettre de violation.

def _scope_legal_name(party: Optional[CreditNoteParty]) -> Scope:
    if len(_legal_names(party)) > 1:
        return (SCOPE_NOT_EVALUABLE, MOTIF_MULTIPLE_VALUES)
    return _EVALUATED


def _check_legal_name(rule_id: str, bt: str, label: str, base: str,
                      party: Optional[CreditNoteParty]) -> List[RuleError]:
    if _scope_legal_name(party)[0] != SCOPE_EVALUATED:
        return []
    names = _legal_names(party)
    if names and not _blank(names[0]):
        return []
    return [_violation(
        rule_id, bt=bt, field_name=label, xml_tag="cbc:RegistrationName",
        xpath=base + "/cac:PartyLegalEntity/cbc:RegistrationName",
        line=party.source_line if party is not None else None,
    )]


def check_cn_br_06(model: object) -> List[RuleError]:
    """BR-06 — nom du vendeur (BT-27)."""
    credit_note = _require_credit_note(model)
    return _check_legal_name("BR-06", "BT-27", "Nom du vendeur", _XPATH_SELLER, credit_note.seller)


def check_cn_br_07(model: object) -> List[RuleError]:
    """BR-07 — nom de l'acheteur (BT-44)."""
    credit_note = _require_credit_note(model)
    return _check_legal_name("BR-07", "BT-44", "Nom de l'acheteur", _XPATH_BUYER, credit_note.buyer)


# ============================================================
# Adresses (BR-08 / BR-09 / BR-10)
# ============================================================

def check_cn_br_08(model: object) -> List[RuleError]:
    """BR-08 — exists(cac:AccountingSupplierParty/cac:Party/cac:PostalAddress) :
    adresse postale du vendeur (BG-5). Une adresse présente sans code pays
    satisfait BR-08 (le code pays relève de BR-09)."""
    credit_note = _require_credit_note(model)
    seller = credit_note.seller
    if _address_presence(seller):
        return []
    return [_violation(
        "BR-08", bt="BG-5", field_name="Adresse postale du vendeur", xml_tag="cac:PostalAddress",
        xpath=_XPATH_SELLER + "/cac:PostalAddress",
        line=seller.source_line if seller is not None else None,
    )]


def _scope_br_09(credit_note: CreditNote) -> Scope:
    if not _address_presence(credit_note.seller):
        return (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
    return _EVALUATED


def check_cn_br_09(model: object) -> List[RuleError]:
    """BR-09 — contexte cac:AccountingSupplierParty/cac:Party/cac:PostalAddress :
    normalize-space(cac:Country/cbc:IdentificationCode) != '' (BT-40).
    Non applicable sans adresse du vendeur (absence signalée par BR-08)."""
    credit_note = _require_credit_note(model)
    if _scope_br_09(credit_note)[0] != SCOPE_EVALUATED:
        return []
    seller = credit_note.seller
    if not _blank(seller.country_code):
        return []
    return [_violation(
        "BR-09", bt="BT-40", field_name="Code pays du vendeur", xml_tag="cbc:IdentificationCode",
        xpath=_XPATH_SELLER + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        line=seller.postal_address_line,
    )]


def check_cn_br_10(model: object) -> List[RuleError]:
    """BR-10 — exists(cac:AccountingCustomerParty/cac:Party/cac:PostalAddress) :
    adresse postale de l'acheteur (BG-8)."""
    credit_note = _require_credit_note(model)
    buyer = credit_note.buyer
    if _address_presence(buyer):
        return []
    return [_violation(
        "BR-10", bt="BG-8", field_name="Adresse postale de l'acheteur", xml_tag="cac:PostalAddress",
        xpath=_XPATH_BUYER + "/cac:PostalAddress",
        line=buyer.source_line if buyer is not None else None,
    )]


# ============================================================
# Lot 2 — totaux du document (BR-12 / BR-13 / BR-14)
# ============================================================
# Contexte officiel : cac:LegalMonetaryTotal ; assertion exists(cbc:X). Un
# montant présent mais vide ou illisible est rejeté par le XSD (type décimal) :
# seule l'absence de l'élément atteint ces règles.

_XPATH_TOTAL = _XPATH_ROOT + "/cac:LegalMonetaryTotal"


def _scope_monetary_total(credit_note: CreditNote) -> Scope:
    if credit_note.monetary_total is None:
        return (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
    return _EVALUATED


def _check_total_presence(model: object, rule_id: str, bt: str, label: str, tag: str,
                          attribute: str) -> List[RuleError]:
    credit_note = _require_credit_note(model)
    if _scope_monetary_total(credit_note)[0] != SCOPE_EVALUATED:
        return []
    total = credit_note.monetary_total
    if getattr(total, attribute) is not None:
        return []
    return [_violation(
        rule_id, bt=bt, field_name=label, xml_tag=tag, xpath=_XPATH_TOTAL + "/" + tag,
        line=total.source_line,
    )]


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
# chaque cac:TaxTotal de niveau document (devise du document et, le cas
# échéant, devise de comptabilisation). Une violation par ventilation fautive.
# Limite déclarée : un cac:TaxTotal porté par une ligne d'avoir (non prévu par
# EN 16931) n'est pas lu par le modèle et n'est donc pas contrôlé ici.

def _subtotals(credit_note: CreditNote) -> Iterator[Tuple[str, str, CreditNoteTaxSubtotal]]:
    """(xpath, libellé d'occurrence, ventilation) pour chaque cac:TaxSubtotal."""
    several_totals = len(credit_note.tax_totals) > 1
    for total_index, tax_total in enumerate(credit_note.tax_totals, 1):
        for index, subtotal in enumerate(tax_total.subtotals, 1):
            xpath = f"{_XPATH_ROOT}/cac:TaxTotal[{total_index}]/cac:TaxSubtotal[{index}]"
            label = f"ventilation n° {index}"
            if several_totals:
                label += f" du total de TVA n° {total_index}"
            yield xpath, label, subtotal


def _scope_subtotals(credit_note: CreditNote) -> Scope:
    if not any(tax_total.subtotals for tax_total in credit_note.tax_totals):
        return (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
    return _EVALUATED


def _is_vat_scheme(scheme_id: Optional[str]) -> bool:
    """cac:TaxScheme/normalize-space(upper-case(cbc:ID)) = 'VAT'."""
    return _normalize_space(scheme_id).upper() == "VAT"


def _scheme_cause(scheme_id: Optional[str]) -> str:
    if scheme_id is None:
        return "la catégorie n'est rattachée à aucun régime de taxe (TaxScheme/ID absent, « VAT » attendu)"
    return (f"la catégorie n'est pas rattachée au régime de TVA (TaxScheme/ID = « {scheme_id} », "
            "« VAT » attendu)")


def check_cn_br_45(model: object) -> List[RuleError]:
    """BR-45 — exists(cbc:TaxableAmount) : base imposable de chaque ventilation (BT-116)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _subtotals(credit_note):
        if subtotal.taxable_amount is None:
            errors.append(_violation(
                "BR-45", bt="BT-116", field_name="Base imposable de la ventilation de TVA",
                xml_tag="cbc:TaxableAmount", xpath=xpath + "/cbc:TaxableAmount",
                line=subtotal.source_line, values={"occurrence": " — " + label},
            ))
    return errors


def check_cn_br_47(model: object) -> List[RuleError]:
    """BR-47 — exists(cac:TaxCategory[cac:TaxScheme/normalize-space(upper-case(cbc:ID))='VAT']/cbc:ID) :
    code de catégorie de TVA de chaque ventilation (BT-118). Violée si
    l'élément cbc:ID est absent, ou si la catégorie n'est pas rattachée au
    régime « VAT ». Un cbc:ID présent mais vide satisfait l'existence (son
    contenu relève de la liste de codes, BR-CL-18)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _subtotals(credit_note):
        category = subtotal.category
        scheme_id = category.tax_scheme_id if category is not None else None
        if not _is_vat_scheme(scheme_id):
            cause, received = _scheme_cause(scheme_id), scheme_id
        elif category.category_id is None:
            cause, received = "l'élément TaxCategory/ID est absent", None
        else:
            continue
        errors.append(_violation(
            "BR-47", bt="BT-118", field_name="Code de catégorie de TVA de la ventilation",
            xml_tag="cbc:ID", xpath=xpath + "/cac:TaxCategory/cbc:ID",
            line=subtotal.source_line, values={"occurrence": label, "cause": cause}, received=received,
        ))
    return errors


def check_cn_br_48(model: object) -> List[RuleError]:
    """BR-48 — exists(cac:TaxCategory[VAT]/cbc:Percent) or cac:TaxCategory[VAT]/normalize-space(cbc:ID)='O' :
    taux de TVA de chaque ventilation (BT-119), sauf catégorie O."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, subtotal in _subtotals(credit_note):
        category = subtotal.category
        scheme_id = category.tax_scheme_id if category is not None else None
        if not _is_vat_scheme(scheme_id):
            cause, received = _scheme_cause(scheme_id), scheme_id
        elif category.percent_raw is not None or _normalize_space(category.category_id) == "O":
            continue
        else:
            code = _normalize_space(category.category_id)
            cause = ("l'élément TaxCategory/Percent est absent"
                     + (f" (catégorie « {code} »)" if code else ""))
            received = None
        errors.append(_violation(
            "BR-48", bt="BT-119", field_name="Taux de TVA de la ventilation",
            xml_tag="cbc:Percent", xpath=xpath + "/cac:TaxCategory/cbc:Percent",
            line=subtotal.source_line, values={"occurrence": label, "cause": cause}, received=received,
        ))
    return errors


# ============================================================
# Lot 3 — lignes d'avoir (BR-21 / BR-22 / BR-24 / BR-25 / BR-26)
# ============================================================
# Contexte officiel : cac:CreditNoteLine (chaque ligne d'avoir de niveau
# document). Une violation par ligne fautive et par règle, avec la position
# de la ligne, son identifiant lorsqu'il est lisible et sa ligne XML.

def _credit_note_lines(credit_note: CreditNote) -> Iterator[Tuple[str, str, CreditNoteLine]]:
    """(xpath, libellé, ligne) pour chaque cac:CreditNoteLine, dans l'ordre du document."""
    for position, line in enumerate(credit_note.lines, 1):
        label = f"Ligne d'avoir n° {position}"
        if _blank(line.line_id):
            label += " (sans identifiant)"
        else:
            label += f" (identifiant « {_normalize_space(line.line_id)} »)"
        yield f"{_XPATH_ROOT}/cac:CreditNoteLine[{position}]", label, line


def _scope_lines(credit_note: CreditNote) -> Scope:
    if not credit_note.lines:
        return (SCOPE_NOT_APPLICABLE, MOTIF_CONTEXT_ABSENT)
    return _EVALUATED


def _line_violation(rule_id: str, bt: str, field_name: str, tag: str, xpath: str, label: str,
                    line: CreditNoteLine) -> RuleError:
    return _violation(
        rule_id, bt=bt, field_name=field_name, xml_tag=tag.rsplit("/", 1)[-1], xpath=xpath + "/" + tag,
        line=line.source_line, values={"line_label": label},
    )


def check_cn_br_21(model: object) -> List[RuleError]:
    """BR-21 — normalize-space(cbc:ID) != '' : identifiant de chaque ligne (BT-126)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, line in _credit_note_lines(credit_note):
        if _blank(line.line_id):
            errors.append(_line_violation(
                "BR-21", "BT-126", "Identifiant de ligne", "cbc:ID", xpath, label, line))
    return errors


def check_cn_br_22(model: object) -> List[RuleError]:
    """BR-22 — exists(cbc:CreditedQuantity) : quantité créditée de chaque ligne (BT-129)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, line in _credit_note_lines(credit_note):
        if line.credited_quantity is None:
            errors.append(_line_violation(
                "BR-22", "BT-129", "Quantité créditée", "cbc:CreditedQuantity", xpath, label, line))
    return errors


def check_cn_br_24(model: object) -> List[RuleError]:
    """BR-24 — exists(cbc:LineExtensionAmount) : montant net de chaque ligne (BT-131)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, line in _credit_note_lines(credit_note):
        if line.line_extension_amount is None:
            errors.append(_line_violation(
                "BR-24", "BT-131", "Montant net de ligne", "cbc:LineExtensionAmount", xpath, label, line))
    return errors


def check_cn_br_25(model: object) -> List[RuleError]:
    """BR-25 — normalize-space(cac:Item/cbc:Name) != '' : nom de l'article (BT-153)."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, line in _credit_note_lines(credit_note):
        if _blank(line.item_name):
            errors.append(_line_violation(
                "BR-25", "BT-153", "Nom de l'article", "cac:Item/cbc:Name", xpath, label, line))
    return errors


def check_cn_br_26(model: object) -> List[RuleError]:
    """BR-26 — exists(cac:Price/cbc:PriceAmount) : prix net unitaire (BT-146). Un
    cac:Price présent sans cbc:PriceAmount est rejeté par le XSD : seule
    l'absence de cac:Price atteint cette règle."""
    credit_note = _require_credit_note(model)
    errors: List[RuleError] = []
    for xpath, label, line in _credit_note_lines(credit_note):
        if line.price_amount is None:
            errors.append(_line_violation(
                "BR-26", "BT-146", "Prix net unitaire de l'article", "cac:Price/cbc:PriceAmount",
                xpath, label, line))
    return errors


# ============================================================
# Composition — ordre d'exécution, traçabilité et portée
# ============================================================
# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Les coverage_id proviennent de MATRICE_Q9_FINALE.csv ; plusieurs
# règles peuvent relever de la même couverture (aucun double comptage).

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
    "EN16931-CN.BR-45": _scope_subtotals,
    "EN16931-CN.BR-47": _scope_subtotals,
    "EN16931-CN.BR-48": _scope_subtotals,
    "EN16931-CN.BR-21": _scope_lines,
    "EN16931-CN.BR-22": _scope_lines,
    "EN16931-CN.BR-24": _scope_lines,
    "EN16931-CN.BR-25": _scope_lines,
    "EN16931-CN.BR-26": _scope_lines,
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
