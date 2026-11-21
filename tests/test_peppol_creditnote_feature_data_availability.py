# -*- coding: utf-8 -*-
"""Avoir Peppol BIS Billing 3.0 — disponibilité des données nécessaires aux étapes ultérieures (R24/R25).

R19. Ce fichier ne livre AUCUN extracteur et n'entraîne aucun modèle : il prouve, à travers le pipeline
réel (détection automatique, profil PEPPOL_BIS_UBL_CREDITNOTE, contrôle de structure, parser de l'avoir
de R13), que le modèle remis par le parser conserve ce dont dépendront les cinq données contractuelles :

    total_ht      montant total hors TVA (BT-109)          cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount
    total_tva     montant total de TVA (BT-110)            cac:TaxTotal/cbc:TaxAmount dans la devise de l'avoir
    taux_tva      taux des ventilations de TVA (BT-119)    cac:TaxSubtotal/cac:TaxCategory/cbc:Percent
    ratio_tva_ht  total_tva / total_ht                     seulement si ses deux opérandes sont établis et HT non nul
    nb_lignes     lignes d'avoir réelles                   cac:CreditNoteLine (jamais cac:InvoiceLine)

Conventions de signes propres à l'avoir : un avoir UBL porte des montants écrits tels quels (positifs pour
le montant crédité, négatifs pour une ligne de régularisation) ; le modèle les conserve exactement, sans
aucune inversion automatique, et ce test n'en impose aucune (ni pour les totaux, ni pour les lignes).

Ce qui est vérifié : toutes les occurrences sont conservées, dans l'ordre du document, avec leur devise
déclarée, leur écriture et leur valeur décimale exacte ; aucune première occurrence, aucun taux unique,
aucune devise ne sont choisis ; une donnée absente est constatée comme telle (jamais remplacée par zéro) ;
un document arrêté avant le parser (structure invalide, profil non reconnu) ne remet aucun modèle.

La fonction `_inputs` est une lecture de contrôle propre à ce test (préconditions de chaque donnée) ; elle
n'est pas le futur extracteur. Attendus écrits à la main d'après le contenu des documents. Les documents
fabriqués le sont dans un dossier temporaire, à partir de la fixture de référence.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

import pipeline.validator as validator
from models.credit_note import CreditNote
from pipeline.parser_resolver import PARSER_BINDINGS, PARSER_ID_UBL_CREDITNOTE
from pipeline.validator import validate_document

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIX = PROJECT_ROOT / "tests" / "fixtures" / "creditnote_peppol"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol" / "unsupported" / "base-creditnote-correction.xml"
PROFILE_ID = "PEPPOL_BIS_UBL_CREDITNOTE"
NS = {
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}

ABSENT, REPEATED, NO_CURRENCY, ZERO_BASE = "ABSENT", "REPETE", "DEVISE_NON_ETABLIE", "HT_NUL"
D = Decimal


def _through_pipeline(monkeypatch, tmp_path, path):
    """Soumet `path` au pipeline réel (détection automatique) et rend (rapport, modèles remis par le parser)."""
    models = []
    real = PARSER_BINDINGS[PARSER_ID_UBL_CREDITNOTE]

    def spy(*args, **inner):
        model = real(*args, **inner)
        models.append(model)
        return model

    bindings = dict(PARSER_BINDINGS)
    bindings[PARSER_ID_UBL_CREDITNOTE] = spy
    monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
    report = validate_document(str(path), output_dir=str(tmp_path)).report
    return report, models


def _model(monkeypatch, tmp_path, path) -> CreditNote:
    report, models = _through_pipeline(monkeypatch, tmp_path, path)
    assert report["profile_id"] == PROFILE_ID and report["xsd_status"] == "PASSED", path.name
    # R20, lot 1 — attendu actualisé (avant : niveau PARSED, ruleset_used vide) : la composition déclarée du
    # profil s'exécute désormais ; la lecture du document (objet de ce fichier) est inchangée.
    assert report["validation_level"] == "SEMANTIC_RULES", path.name
    assert report["ruleset_used"] == ["EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"], path.name
    (model,) = models                                    # le parser est appelé une fois, et une seule
    assert type(model) is CreditNote
    return model


def _inputs(credit_note: CreditNote) -> dict:
    """Lecture de contrôle : chaque donnée vaut sa valeur lorsque ses préconditions sont satisfaites, sinon le
    motif qui l'empêche. Rien n'est choisi : une donnée portée plusieurs fois n'est pas lue."""
    totals = credit_note.monetary_total
    base = totals.tax_exclusive_amount if totals is not None else None
    total_ht = base.value if base is not None and base.value is not None else ABSENT
    currency = credit_note.document_currency_code
    if not currency:
        total_tva = rates = NO_CURRENCY
    else:
        matching = [t for t in credit_note.tax_totals
                    if t.tax_amount is not None and t.tax_amount.currency_id == currency]
        total_tva = matching[0].tax_amount.value if len(matching) == 1 else (ABSENT if not matching else REPEATED)
        rates = ([(s.category.category_id if s.category else None, s.category.percent if s.category else None)
                  for s in matching[0].subtotals] if len(matching) == 1 else total_tva)
    if not isinstance(total_ht, Decimal) or not isinstance(total_tva, Decimal):
        ratio = total_ht if not isinstance(total_ht, Decimal) else total_tva
    elif total_ht == 0:
        ratio = ZERO_BASE
    else:
        ratio = total_tva / total_ht
    return {"total_ht": total_ht, "total_tva": total_tva, "taux_tva": rates, "ratio_tva_ht": ratio,
            "nb_lignes": len(credit_note.lines)}


S20 = ("S", D("20"))
CASES = [
    # avoir Peppol valide simple
    (FIX / "cnp_valide_billing_01.xml", D("200.00"), D("40.00"), [S20], D("0.2"), 1),
    # plusieurs taux et une exonération ; total de TVA dans deux devises : celui de la devise de l'avoir
    (FIX / "cnp_donnees_multi_taux_remises_devises.xml", D("225.00"), D("35.00"),
     [S20, ("E", D("0"))], D("35.00") / D("225.00"), 3),
    # exemple d'origine OpenPeppol suivi dans le dépôt (octets protégés, lu seulement) : une ligne négative
    (REAL, D("1325"), D("331.25"), [("S", D("25.0"))], D("331.25") / D("1325"), 2),
]


@pytest.mark.parametrize("path, total_ht, total_tva, rates, ratio, lines", CASES, ids=[c[0].name for c in CASES])
def test_model_from_the_real_pipeline_keeps_the_data_of_the_five_features(
        monkeypatch, tmp_path, path, total_ht, total_tva, rates, ratio, lines):
    credit_note = _model(monkeypatch, tmp_path, path)
    assert _inputs(credit_note) == {
        "total_ht": total_ht, "total_tva": total_tva, "taux_tva": rates, "ratio_tva_ht": ratio, "nb_lignes": lines}
    # Lignes réelles : autant que d'éléments cac:CreditNoteLine du document, dans l'ordre, chacune avec sa ligne XML.
    nodes = etree.parse(str(path)).getroot().findall("cac:CreditNoteLine", NS)
    assert [line.source_line for line in credit_note.lines] == [node.sourceline for node in nodes]
    assert [line.line_id for line in credit_note.lines] == [node.findtext("cbc:ID", namespaces=NS) for node in nodes]


def test_signs_of_the_credit_note_are_kept_as_written_without_any_inversion(monkeypatch, tmp_path):
    """Une ligne de régularisation négative reste négative (quantité et montant) ; les totaux positifs restent
    positifs : aucune inversion automatique propre à l'avoir n'est appliquée par le modèle."""
    multi = _model(monkeypatch, tmp_path, FIX / "cnp_donnees_multi_taux_remises_devises.xml")
    assert [(l.credited_quantity.value, l.line_extension_amount.value) for l in multi.lines] == [
        (D("2"), D("200.00")), (D("1"), D("50.00")), (D("-1"), D("-30.00"))]
    assert multi.lines[2].credited_quantity.raw_text == "-1" and multi.lines[2].line_extension_amount.raw_text == "-30.00"
    assert multi.monetary_total.payable_amount.value == D("260.00")
    real = _model(monkeypatch, tmp_path, REAL)
    assert [(l.credited_quantity.value, l.credited_quantity.unit_code, l.line_extension_amount.value)
            for l in real.lines] == [(D("7"), "DAY", D("2800")), (D("-3"), "DAY", D("-1500"))]
    assert real.monetary_total.tax_exclusive_amount.value == D("1325")


def test_every_occurrence_keeps_its_currency_and_order(monkeypatch, tmp_path):
    """Deux totaux de TVA (devise de l'avoir et devise de comptabilisation) : tous deux conservés, dans l'ordre,
    avec leur devise ; la devise de comptabilisation de la TVA est lue, jamais supposée."""
    multi = _model(monkeypatch, tmp_path, FIX / "cnp_donnees_multi_taux_remises_devises.xml")
    assert [(t.tax_amount.value, t.tax_amount.currency_id) for t in multi.tax_totals] == [
        (D("35.00"), "EUR"), (D("38.50"), "USD")]
    assert multi.document_currency_code == "EUR" and multi.tax_currency_code == "USD"
    assert [s.taxable_amount.value for s in multi.tax_totals[0].subtotals] == [D("175.00"), D("50.00")]
    assert multi.tax_totals[1].subtotals == []


def _derived(tmp_path, name, edit):
    """Document fabriqué dans le dossier temporaire à partir de la fixture de référence."""
    tree = etree.parse(str(FIX / "cnp_valide_billing_01.xml"))
    edit(tree.getroot())
    path = tmp_path / name
    tree.write(str(path), xml_declaration=True, encoding="UTF-8")
    return path


def test_zero_base_absent_tax_and_extreme_amounts(monkeypatch, tmp_path):
    """Total hors TVA nul : établi (0.00) mais pas de ratio. Aucun total de TVA : absent, jamais zéro.
    Montant extrême : décimal exact."""
    def zero(root):
        root.find("cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", NS).text = "0.00"

    credit_note = _model(monkeypatch, tmp_path, _derived(tmp_path, "ht_nul.xml", zero))
    assert _inputs(credit_note) == {"total_ht": D("0.00"), "total_tva": D("40.00"), "taux_tva": [S20],
                                    "ratio_tva_ht": ZERO_BASE, "nb_lignes": 1}

    def no_tax_total(root):
        root.remove(root.find("cac:TaxTotal", NS))

    credit_note = _model(monkeypatch, tmp_path, _derived(tmp_path, "sans_total_tva.xml", no_tax_total))
    assert _inputs(credit_note) == {"total_ht": D("200.00"), "total_tva": ABSENT, "taux_tva": ABSENT,
                                    "ratio_tva_ht": ABSENT, "nb_lignes": 1}

    def extreme(root):
        root.find("cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount", NS).text = "123456789012345678.99"

    inputs = _inputs(_model(monkeypatch, tmp_path, _derived(tmp_path, "montant_extreme.xml", extreme)))
    assert inputs["total_ht"] == D("123456789012345678.99") and str(inputs["total_ht"]) == "123456789012345678.99"


@pytest.mark.parametrize("name", [
    "cnp_structure_une_erreur.xml", "cnp_entree_xml_illisible.xml", "cnp_processus_02_reponse.xml",
    "cnp_processus_absent.xml", "cnp_self_billing.xml"])
def test_a_document_stopped_before_the_parser_gives_no_model(monkeypatch, tmp_path, name):
    """Erreur de structure, entrée refusée ou profil non reconnu : le parser n'est pas appelé, aucune donnée."""
    report, models = _through_pipeline(monkeypatch, tmp_path, FIX / name)
    assert models == [] and report["ruleset_used"] == [] and report["compliance_status"] != "COMPLIANT"
