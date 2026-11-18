# rules/common/en16931_invoice.py
# R16-a — composition des règles EN 16931 de la facture UBL (ruleset
# EN16931_CORE_INVOICE).
#
# Source normative (documentaire, jamais exécutée au runtime) : la même que
# pour l'avoir, EN16931-UBL-validation-preprocessed.sch, artefacts de validation
# CEN version 1.3.16. Les assertions livrées ici visent les deux types de
# document (contexte « /ubl:Invoice | /cn:CreditNote », ou une partie présente
# dans les deux).
#
# Ce module ne contient aucune règle : les fonctions sont celles du module
# commun rules/common/en16931_creditnote.py, qui tirent du type du modèle reçu
# (models.ubl_invoice.UblInvoice) ce qui dépend du type de document. Il fixe la
# composition de la FACTURE — liste fermée, ordre d'exécution, traçabilité et
# portée — avec ses propres identifiants d'implémentation « EN16931-INV.<règle> ».
#
# Lot 1 : BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10, BR-11.
# Lot 2 : BR-12, BR-13, BR-14 (totaux), BR-CO-10, BR-CO-13, BR-CO-15, BR-CO-16 (calculs).
# Lot 3 : BR-45, BR-47, BR-48, BR-CO-18 (ventilations de TVA), BR-CO-14, BR-CO-17
#         (calculs de TVA), BR-S-01, BR-S-02, BR-S-08, BR-S-09 (TVA au taux normal).
# Lot 4 : BR-21, BR-22, BR-23, BR-25, BR-26 (lignes de facture), BR-CO-11, BR-CO-12
#         (totaux des remises et des charges de niveau document). BR-24 (montant
#         net de ligne) n'est pas livrée pour la facture : le schéma impose cet
#         élément dans toute cac:InvoiceLine, la règle est interceptée par le XSD.
# Lot 5 : BR-32, BR-33 (remises de niveau document), BR-37, BR-38 (charges de
#         niveau document), BR-50 (compte de paiement d'un virement). BR-31 et
#         BR-36 (montant de la remise, de la charge) ne sont pas livrées : le
#         schéma impose cet élément dans tout cac:AllowanceCharge, ces règles
#         sont interceptées par le XSD.
#
# Une règle livrée pour l'avoir n'entre dans cette composition que si elle
# figure dans la liste fermée de la facture : aucune autre règle de l'avoir ne
# s'exécute sur une facture.

from __future__ import annotations

from typing import Callable

from models.ubl_invoice import UblInvoice
from rules.common import en16931_creditnote as common
from rules.common.en16931_creditnote import (
    SCOPE_EVALUATED,
    SCOPE_NOT_APPLICABLE,
    SCOPE_NOT_EVALUABLE,
    SOURCE_REF,
    Scope,
)

__all__ = [
    "RULESET_ID", "SOURCE_REF", "IMPLEMENTATIONS", "IMPLEMENTATION_IDS", "RULE_ID_BY_IMPLEMENTATION",
    "SCOPE_EVALUATED", "SCOPE_NOT_APPLICABLE", "SCOPE_NOT_EVALUABLE", "evaluation_scope",
]

RULESET_ID = "EN16931_CORE_INVOICE"

# implementation_id -> (rule_id officiel, coverage_id du référentiel V1.2.5,
# fonction). Les coverage_id proviennent de la liste fermée de la facture
# (LISTE_FERMEE_LOT_R16.csv) ; plusieurs règles peuvent relever de la même
# couverture (aucun double comptage).

IMPLEMENTATIONS = (
    ("EN16931-INV.BR-02", "BR-02", "COV-INV-02", common.check_cn_br_02),
    ("EN16931-INV.BR-04", "BR-04", "COV-INV-03", common.check_cn_br_04),
    ("EN16931-INV.BR-05", "BR-05", "COV-INV-04", common.check_cn_br_05),
    ("EN16931-INV.BR-06", "BR-06", "COV-INV-05", common.check_cn_br_06),
    ("EN16931-INV.BR-07", "BR-07", "COV-INV-06", common.check_cn_br_07),
    ("EN16931-INV.BR-08", "BR-08", "COV-INV-05", common.check_cn_br_08),
    ("EN16931-INV.BR-09", "BR-09", "COV-INV-05", common.check_cn_br_09),
    ("EN16931-INV.BR-10", "BR-10", "COV-INV-06", common.check_cn_br_10),
    ("EN16931-INV.BR-11", "BR-11", "COV-INV-06", common.check_br_11),
    # Lot 2
    ("EN16931-INV.BR-12", "BR-12", "COV-INV-07", common.check_cn_br_12),
    ("EN16931-INV.BR-13", "BR-13", "COV-INV-07", common.check_cn_br_13),
    ("EN16931-INV.BR-14", "BR-14", "COV-INV-07", common.check_cn_br_14),
    ("EN16931-INV.BR-CO-10", "BR-CO-10", "COV-INV-08", common.check_br_co_10),
    ("EN16931-INV.BR-CO-13", "BR-CO-13", "COV-INV-10", common.check_cn_br_co_13),
    ("EN16931-INV.BR-CO-15", "BR-CO-15", "COV-INV-12", common.check_cn_br_co_15),
    ("EN16931-INV.BR-CO-16", "BR-CO-16", "COV-INV-13", common.check_br_co_16),
    # Lot 3
    ("EN16931-INV.BR-45", "BR-45", "COV-INV-15", common.check_cn_br_45),
    ("EN16931-INV.BR-47", "BR-47", "COV-INV-15", common.check_cn_br_47),
    ("EN16931-INV.BR-48", "BR-48", "COV-INV-15", common.check_cn_br_48),
    ("EN16931-INV.BR-CO-18", "BR-CO-18", "COV-INV-15", common.check_br_co_18),
    ("EN16931-INV.BR-CO-14", "BR-CO-14", "COV-INV-11", common.check_br_co_14),
    ("EN16931-INV.BR-CO-17", "BR-CO-17", "COV-INV-14", common.check_br_co_17),
    ("EN16931-INV.BR-S-01", "BR-S-01", "COV-INV-17", common.check_br_s_01),
    ("EN16931-INV.BR-S-02", "BR-S-02", "COV-INV-17", common.check_br_s_02),
    ("EN16931-INV.BR-S-08", "BR-S-08", "COV-INV-17", common.check_br_s_08),
    ("EN16931-INV.BR-S-09", "BR-S-09", "COV-INV-14", common.check_cn_br_s_09),
    # Lot 4
    ("EN16931-INV.BR-21", "BR-21", "COV-INV-16", common.check_cn_br_21),
    ("EN16931-INV.BR-22", "BR-22", "COV-INV-16", common.check_cn_br_22),
    ("EN16931-INV.BR-23", "BR-23", "COV-INV-16", common.check_br_23),
    ("EN16931-INV.BR-25", "BR-25", "COV-INV-16", common.check_cn_br_25),
    ("EN16931-INV.BR-26", "BR-26", "COV-INV-16", common.check_cn_br_26),
    ("EN16931-INV.BR-CO-11", "BR-CO-11", "COV-INV-09", common.check_br_co_11),
    ("EN16931-INV.BR-CO-12", "BR-CO-12", "COV-INV-09", common.check_br_co_12),
    # Lot 5
    ("EN16931-INV.BR-32", "BR-32", "COV-INV-18", common.check_br_32),
    ("EN16931-INV.BR-33", "BR-33", "COV-INV-18", common.check_br_33),
    ("EN16931-INV.BR-37", "BR-37", "COV-INV-19", common.check_br_37),
    ("EN16931-INV.BR-38", "BR-38", "COV-INV-19", common.check_br_38),
    ("EN16931-INV.BR-50", "BR-50", "COV-INV-20", common.check_cn_br_50),
)

IMPLEMENTATION_IDS: tuple[str, ...] = tuple(entry[0] for entry in IMPLEMENTATIONS)
RULE_ID_BY_IMPLEMENTATION = {entry[0]: entry[1] for entry in IMPLEMENTATIONS}

# Portée par implémentation : mêmes prédicats que ceux des règles elles-mêmes
# (table du module commun). Une règle absente de cette table est toujours
# évaluée lorsqu'elle est appelée (son contexte est la racine du document).
_SCOPES: dict[str, Callable[[object], Scope]] = {
    implementation_id: common.SHARED_SCOPES[rule_id]
    for implementation_id, rule_id, _coverage_id, _function in IMPLEMENTATIONS
    if rule_id in common.SHARED_SCOPES
}


def evaluation_scope(implementation_id: str, model: object) -> Scope:
    """Statut de portée d'une implémentation de la facture pour un document :
    (EVALUEE, None), (NON_APPLICABLE, motif) ou (NON_EVALUABLE, motif). Même
    prédicat que celui utilisé par la règle elle-même."""
    if implementation_id not in RULE_ID_BY_IMPLEMENTATION:
        raise KeyError("IMPLEMENTATION_NOT_IN_MODULE")
    if not isinstance(model, UblInvoice):
        raise TypeError("UBL_INVOICE_MODEL_REQUIRED")
    scope = _SCOPES.get(implementation_id)
    return scope(model) if scope is not None else (SCOPE_EVALUATED, None)
