# rules/common/en16931_creditnote.py
# R14, lot 1 — règles EN 16931 pour l'avoir UBL (ruleset EN16931_CORE_CREDITNOTE).
#
# Source normative (documentaire, jamais exécutée au runtime) :
#   EN16931-UBL-validation-preprocessed.sch, artefacts de validation CEN
#   version 1.3.16, SHA-256
#   268d4f7a2688676695e6c69cba6fba69a6802604fee12cb544a6b30ff09555a3.
# Chaque fonction réimplémente une assertion de ce fichier pour le contexte
# CreditNote, à partir du seul modèle models.credit_note.CreditNote (aucune
# lecture XML, aucun accès fichier ou réseau, aucune mutation du modèle).
#
# Lot 1 : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10.
# Hors lot, non implémentées ici (frontières de validation documentées) :
#   - BR-01 (BT-24) : le marqueur exact cbc:CustomizationID conditionne la
#     reconnaissance du profil ; un document sans ce marqueur n'atteint jamais
#     les règles métier ;
#   - BR-03 (BT-2) : l'absence ou la vacuité de cbc:IssueDate est déjà rejetée
#     par le XSD (élément obligatoire de type date).
#
# Convention : une valeur du modèle à None signifie « élément absent ou vide »
# (le parser retire les espaces de bord et ne fabrique jamais de valeur). Une
# précondition indéterminée lève une exception : c'est une défaillance
# technique traitée par le dispatcher, jamais une violation métier.

from __future__ import annotations

from typing import List, Optional

from messages.message_templates import EN16931_REGISTRY, en16931_template_id
from models.credit_note import CreditNote, CreditNoteParty
from rules.business_rules import RuleError

RULESET_ID = "EN16931_CORE_CREDITNOTE"
SOURCE_REF = "SRC_EN16931_UBL_1.3.16_SCH_PREPROCESSED"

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
    return value is None or value.strip() == ""


def _violation(
    rule_id: str, *, bt: str, field_name: str, xml_tag: str, xpath: str, line: Optional[int],
) -> RuleError:
    rendered = EN16931_REGISTRY.render(en16931_template_id(rule_id), {
        "rule_id": rule_id,
        "document_label": _DOCUMENT_LABEL,
        "xpath": xpath,
    })
    return RuleError(
        code="REJ_SEMAN",
        rule_id=rule_id,
        bt=bt,
        field_name=field_name,
        xml_tag=xml_tag,
        received_value=None,
        expected_value=None,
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


# ============================================================
# En-tête
# ============================================================

def check_cn_br_02(model: object) -> List[RuleError]:
    """BR-02 — normalize-space(cbc:ID) != '' : numéro du document (BT-1).
    L'élément est obligatoire dans le XSD ; seul un numéro vide ou composé
    d'espaces atteint cette règle."""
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
# Vendeur (BG-4 / BG-5)
# ============================================================

def check_cn_br_06(model: object) -> List[RuleError]:
    """BR-06 — nom du vendeur (BT-27) :
    cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName."""
    credit_note = _require_credit_note(model)
    seller = credit_note.seller
    if seller is not None and not _blank(seller.registration_name):
        return []
    return [_violation(
        "BR-06", bt="BT-27", field_name="Nom du vendeur", xml_tag="cbc:RegistrationName",
        xpath=_XPATH_SELLER + "/cac:PartyLegalEntity/cbc:RegistrationName",
        line=seller.source_line if seller is not None else None,
    )]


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


def check_cn_br_09(model: object) -> List[RuleError]:
    """BR-09 — contexte cac:AccountingSupplierParty/cac:Party/cac:PostalAddress :
    normalize-space(cac:Country/cbc:IdentificationCode) != '' (BT-40).
    Non applicable sans adresse du vendeur (absence signalée par BR-08)."""
    credit_note = _require_credit_note(model)
    seller = credit_note.seller
    if not _address_presence(seller):
        return []
    if not _blank(seller.country_code):
        return []
    return [_violation(
        "BR-09", bt="BT-40", field_name="Code pays du vendeur", xml_tag="cbc:IdentificationCode",
        xpath=_XPATH_SELLER + "/cac:PostalAddress/cac:Country/cbc:IdentificationCode",
        line=seller.postal_address_line,
    )]


# ============================================================
# Acheteur (BG-7 / BG-8)
# ============================================================

def check_cn_br_07(model: object) -> List[RuleError]:
    """BR-07 — nom de l'acheteur (BT-44) :
    cac:AccountingCustomerParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName."""
    credit_note = _require_credit_note(model)
    buyer = credit_note.buyer
    if buyer is not None and not _blank(buyer.registration_name):
        return []
    return [_violation(
        "BR-07", bt="BT-44", field_name="Nom de l'acheteur", xml_tag="cbc:RegistrationName",
        xpath=_XPATH_BUYER + "/cac:PartyLegalEntity/cbc:RegistrationName",
        line=buyer.source_line if buyer is not None else None,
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
# Composition du lot — ordre d'exécution et traçabilité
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
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
