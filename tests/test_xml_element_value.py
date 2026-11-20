# -*- coding: utf-8 -*-
"""Valeur d'un élément XML coupée par un commentaire ou une instruction de
traitement (anomalie transversale « montants coupés par un commentaire »).

Un élément écrit « 2<!-- c -->00.00 » vaut « 200.00 » : pour le modèle de
données XPath, la valeur d'un élément réunit tous ses nœuds texte ; un
commentaire ou une instruction de traitement n'en fait pas partie. Les
assertions EN 16931 lisent cette valeur (le fichier de validation CEN de
EN 16931 pour UBL, version 1.3.16, n'emploie jamais « text() »). Les parseurs
de l'avoir et de la facture UBL doivent donc lire la valeur entière.

Couvre : la lecture élémentaire (commentaire au début, au milieu, à la fin,
plusieurs commentaires, instruction de traitement, section CDATA, élément vide,
espaces, commentaire seul, valeur invalide, valeurs limites) ; chaque élément de
valeur des fixtures valides et riches des trois profils livrés, au niveau du
modèle puis du rapport ; les règles de calcul affectées ; le sens inverse (un
document fautif que la lecture partielle déclarait sans anomalie) ; l'arrêt par
le contrôle de structure pour une valeur vide ou invalide.

Les documents sont construits dans un dossier temporaire à partir des fixtures
existantes (aucune fixture ajoutée, aucun attendu existant modifié). Les
attendus sont écrits d'après les assertions officielles, jamais d'après le
résultat du moteur.
"""
from __future__ import annotations

import dataclasses
import re
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree

from parsers import ubl_creditnote_parser as cn_parser
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from pipeline.validator import validate_document

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = PROJECT_ROOT / "tests" / "fixtures"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"

EN_INVOICE = "EN16931_CORE_UBL_INVOICE"
EN_CREDIT_NOTE = "EN16931_CORE_UBL_CREDITNOTE"
PEPPOL_INVOICE = "PEPPOL_BIS_UBL_INVOICE"

VALID = {
    EN_INVOICE: FIXTURES / "invoice_en16931" / "inv_en16931_valide.xml",
    EN_CREDIT_NOTE: FIXTURES / "creditnote" / "cn_en16931_valide.xml",
    PEPPOL_INVOICE: FIXTURES / "invoice_peppol" / "pep_valide_processus_01.xml",
}
# Fixtures existantes, riches en éléments (remises, charges, périodes, deux
# devises, version déclarée) : lues ici au niveau du modèle seulement.
RICH = {
    EN_INVOICE: [
        FIXTURES / "invoice_en16931" / "inv_en16931_multi_taux_remises_devises.xml",
        FIXTURES / "invoice_en16931" / "inv_en16931_valide_ubl_2_1.xml",
    ],
    EN_CREDIT_NOTE: [
        FIXTURES / "creditnote" / "cn_en16931_multi_taux_remises_devises.xml",
        FIXTURES / "creditnote" / "cn_en16931_valide_ubl_2_1.xml",
    ],
    PEPPOL_INVOICE: [FIXTURES / "invoice_peppol" / "pep_donnees_multi_taux_remise_charge.xml"],
}
PARSERS = {EN_INVOICE: parse_ubl_invoice, EN_CREDIT_NOTE: parse_ubl_creditnote, PEPPOL_INVOICE: parse_ubl_invoice}

COMMENT = "<!-- c -->"
INSTRUCTION = "<?relecture x?>"


# ============================================================
# Outils
# ============================================================

def _holder(inner: str):
    """Élément porteur d'un cbc:Valeur dont le contenu est `inner`, lu avec le
    même analyseur que les parseurs (aucune entité résolue, aucun réseau)."""
    xml = '<r xmlns:cbc="%s"><cbc:Valeur currencyID="EUR" unitCode="C62">%s</cbc:Valeur></r>' % (CBC, inner)
    return etree.fromstring(xml.encode("utf-8"), etree.XMLParser(resolve_entities=False, no_network=True))


def _split(text: str, position: str, separator: str = COMMENT) -> str:
    """`text` coupé par `separator` au début, au milieu ou à la fin."""
    if position == "debut":
        return separator + text
    if position == "fin":
        return text + separator
    middle = max(1, len(text) // 2) if len(text) > 1 else 0
    return text[:middle] + separator + text[middle:]


_LEAF = re.compile(r"<(cbc:[A-Za-z]+)((?:\s[^<>]*)?)>([^<>]+)</\1>")


def _leaves(source: str) -> list:
    """Chaque élément de valeur du fichier (élément cbc sans enfant, contenu
    non vide) : (position dans le texte, nom, contenu)."""
    return [(match, match.group(1), match.group(3)) for match in _LEAF.finditer(source)
            if match.group(3).strip(" \t\r\n")]


def _with_leaf_split(source: str, match, position: str, separator: str = COMMENT) -> str:
    start, end = match.span(3)
    return source[:start] + _split(match.group(3), position, separator) + source[end:]


def _write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="")
    return path


def _replace_once(source: str, old: str, new: str) -> str:
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new)


def _replace_nth(source: str, old: str, new: str, occurrence: int, expected_count: int) -> str:
    """Remplace la `occurrence`-ième apparition (à partir de 1) de `old`."""
    assert source.count(old) == expected_count, (old, source.count(old))
    index = -1
    for _ in range(occurrence):
        index = source.index(old, index + 1)
    return source[:index] + new + source[index + len(old):]


def _strip_volatile(value):
    """Modèle sous forme de dictionnaire, sans le chemin du fichier lu ni les
    listes de nœuds texte « un par un » (lecture volontairement différente : un
    commentaire sépare deux nœuds texte ; elles ne sont pas touchées par le
    correctif et sont contrôlées par les tests du profil Peppol)."""
    if isinstance(value, dict):
        return {key: _strip_volatile(item) for key, item in value.items()
                if key != "raw_xml_path" and "text_nodes" not in key}
    if isinstance(value, (list, tuple)):
        return [_strip_volatile(item) for item in value]
    return value


def _model(profile: str, path: Path) -> dict:
    return _strip_volatile(dataclasses.asdict(PARSERS[profile](str(path))))


def _run(path: Path, tmp_path: Path):
    return validate_document(str(path), output_dir=str(tmp_path / "rapports"))


def _public(report: dict) -> dict:
    return {key: value for key, value in report.items() if key not in ("_filepath", "date_validation")}


def _violated(outcome) -> set:
    return {error["regle"] for error in outcome.report["erreurs"]}


# ============================================================
# 1. Lecture élémentaire
# ============================================================

VALUE_CASES = [
    # (cas, contenu de l'élément, valeur de l'élément)
    ("normal", "200.00", "200.00"),
    ("commentaire_au_debut", COMMENT + "200.00", "200.00"),
    ("commentaire_au_milieu", "2" + COMMENT + "00.00", "200.00"),
    ("commentaire_a_la_fin", "200.00" + COMMENT, "200.00"),
    ("deux_commentaires", "2" + COMMENT + "00<!-- d -->.00", "200.00"),
    ("instruction_de_traitement", "2" + INSTRUCTION + "00.00", "200.00"),
    ("instruction_au_debut", INSTRUCTION + "200.00", "200.00"),
    ("cdata_entier", "<![CDATA[200.00]]>", "200.00"),
    ("cdata_au_milieu", "2<![CDATA[00]]>.00", "200.00"),
    ("cdata_puis_commentaire", "<![CDATA[2]]>" + COMMENT + "00.00", "200.00"),
    ("espaces_de_bord_et_commentaire", " 2" + COMMENT + "00.00\n", " 200.00\n"),
    ("vide", "", ""),
    ("commentaire_seul", COMMENT, ""),
    ("espaces_seuls", " \n\t ", " \n\t "),
    ("commentaire_entre_espaces", " " + COMMENT + " ", "  "),
    ("espace_insecable", " 200.00", " 200.00"),
]


@pytest.mark.parametrize("inner, expected", [case[1:] for case in VALUE_CASES], ids=[case[0] for case in VALUE_CASES])
def test_element_value_is_the_whole_text_of_the_element(inner, expected):
    holder = _holder(inner)
    node = holder[0]
    stripped = expected.strip(" \t\r\n")
    assert cn_parser._element_value(node) == expected
    assert cn_parser._raw_text(holder, "cbc:Valeur") == expected
    # Seuls les espaces XML de bord sont retirés ; une espace insécable reste.
    assert cn_parser._text_or_empty(holder, "cbc:Valeur") == stripped
    assert cn_parser._text(holder, "cbc:Valeur") == (stripped or None)
    amount = cn_parser._amount(holder, "cbc:Valeur")
    quantity = cn_parser._quantity(holder, "cbc:Valeur")
    assert amount.raw_text == expected and quantity.raw_text == expected
    assert amount.currency_id == "EUR" and quantity.unit_code == "C62"
    if stripped.strip() == "200.00":
        assert amount.value == Decimal("200.00") and quantity.value == Decimal("200.00")
    else:
        assert amount.value is None and quantity.value is None


def test_absent_element_is_still_distinguished_from_an_empty_one():
    holder = _holder("")
    assert cn_parser._text(holder, "cbc:Absent") is None
    assert cn_parser._text_or_empty(holder, "cbc:Absent") is None
    assert cn_parser._raw_text(holder, "cbc:Absent") is None
    assert cn_parser._amount(holder, "cbc:Absent") is None
    assert cn_parser._quantity(holder, "cbc:Absent") is None
    # Présent et vide : chaîne vide (l'élément existe), jamais None.
    assert cn_parser._text_or_empty(holder, "cbc:Valeur") == ""
    assert cn_parser._raw_text(holder, "cbc:Valeur") == ""


@pytest.mark.parametrize("inner, expected", [
    ("-" + COMMENT + "200.00", Decimal("-200.00")),          # signe séparé des chiffres
    ("200" + COMMENT + ".00", Decimal("200.00")),            # avant le séparateur décimal
    ("200." + COMMENT + "00", Decimal("200.00")),            # après le séparateur décimal
    ("0" + COMMENT, Decimal("0")),                           # zéro, commentaire à la fin
    (COMMENT + "0.00", Decimal("0.00")),                     # zéro, commentaire au début
    ("0." + COMMENT + "01", Decimal("0.01")),                # plus petit montant au centime
    ("1234567890123456789" + COMMENT + "0.12", Decimal("12345678901234567890.12")),  # grand montant, exact
    ("19" + COMMENT + ".6", Decimal("19.6")),                # taux
], ids=["signe", "avant_point", "apres_point", "zero_fin", "zero_debut", "centime", "grand_montant", "taux"])
def test_limit_values_keep_every_digit(inner, expected):
    holder = _holder(inner)
    amount = cn_parser._amount(holder, "cbc:Valeur")
    assert amount.value == expected
    assert amount.raw_text == str(holder[0].xpath("string()"))
    assert cn_parser._decimal(cn_parser._text(holder, "cbc:Valeur")) == expected


@pytest.mark.parametrize("inner, whole", [
    ("2" + COMMENT + "abc", "2abc"),
    ("2" + COMMENT + "0,00", "20,00"),
    ("2" + COMMENT + " 00", "2 00"),
    ("200.00" + COMMENT + "EUR", "200.00EUR"),
], ids=["lettres", "virgule", "espace_interne", "devise_collee"])
def test_invalid_value_is_never_read_as_its_first_fragment(inner, whole):
    """Sens inverse au niveau de la lecture : le premier fragment (« 2 »,
    « 200.00 ») est un nombre, la valeur entière ne l'est pas. Le montant doit
    rester illisible (texte source conservé), jamais devenir le fragment."""
    amount = cn_parser._amount(_holder(inner), "cbc:Valeur")
    assert amount.raw_text == whole
    assert amount.value is None


# ============================================================
# 2. Chaque élément de valeur des fixtures : même modèle
# ============================================================

MODEL_CASES = [
    (profile, path) for profile in (EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE)
    for path in [VALID[profile]] + RICH[profile]
]


@pytest.mark.parametrize("profile, path", MODEL_CASES, ids=[case[1].stem for case in MODEL_CASES])
@pytest.mark.parametrize("position", ["debut", "milieu", "fin"])
@pytest.mark.parametrize("separator", [COMMENT, INSTRUCTION], ids=["commentaire", "instruction"])
def test_every_value_element_gives_the_same_model_when_split(profile, path, position, separator, tmp_path):
    """Pour chaque élément de valeur du document, un commentaire (ou une
    instruction de traitement) placé dans sa valeur ne change rien à ce que le
    parseur lit : le modèle est celui du document d'origine."""
    source = path.read_text(encoding="utf-8")
    reference = _model(profile, path)
    leaves = _leaves(source)
    assert len(leaves) >= 30, len(leaves)
    differing = []
    for index, (match, name, _content) in enumerate(leaves):
        variant = _write(tmp_path, "variante_%03d.xml" % index, _with_leaf_split(source, match, position, separator))
        if _model(profile, variant) != reference:
            differing.append("%s (%d)" % (name, index))
    assert differing == []


# Éléments que les fixtures ci-dessus ne portent pas : moyen de paiement (code,
# référence de paiement, compte), conditions de paiement, quantité de base du
# prix. Ajoutés au document valide, à l'emplacement que fixe le schéma.
PAYMENT_BLOCK = (
    "  <cac:PaymentMeans>\n"
    "    <cbc:PaymentMeansCode>30</cbc:PaymentMeansCode>\n"
    "    <cbc:PaymentID>REF-2026-0042</cbc:PaymentID>\n"
    "    <cac:PayeeFinancialAccount>\n"
    "      <cbc:ID>FR7630006000011234567890189</cbc:ID>\n"
    "    </cac:PayeeFinancialAccount>\n"
    "  </cac:PaymentMeans>\n"
    "  <cac:PaymentTerms>\n"
    "    <cbc:Note>Paiement a trente jours</cbc:Note>\n"
    "  </cac:PaymentTerms>\n"
)
PRICE = '<cbc:PriceAmount currencyID="EUR">100.00</cbc:PriceAmount>'
BASE_QUANTITY = '\n      <cbc:BaseQuantity unitCode="C62">1</cbc:BaseQuantity>'
ADDED_ELEMENTS = {"cbc:PaymentMeansCode", "cbc:PaymentID", "cbc:Note", "cbc:BaseQuantity"}


def _with_payment_and_price_base(source: str) -> str:
    source = _replace_once(source, "  <cac:TaxTotal>", PAYMENT_BLOCK + "  <cac:TaxTotal>")
    return _replace_once(source, PRICE, PRICE + BASE_QUANTITY)


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
def test_payment_and_price_base_elements_give_the_same_model_when_split(profile, tmp_path):
    source = _with_payment_and_price_base(VALID[profile].read_text(encoding="utf-8"))
    document = _write(tmp_path, "paiement.xml", source)
    # Le document construit est accepté : sa structure est valide, il est lu.
    accepted = _run(document, tmp_path)
    assert accepted.trace.selected_profile_id == profile
    assert accepted.report["code_statut"] == 250 and accepted.report["erreurs"] == []
    reference = _model(profile, document)
    leaves = _leaves(source)
    assert ADDED_ELEMENTS <= {name for _match, name, _content in leaves}
    differing = []
    for index, (match, name, _content) in enumerate(leaves):
        for position in ("debut", "milieu", "fin"):
            variant = _write(tmp_path, "variante_%03d_%s.xml" % (index, position),
                             _with_leaf_split(source, match, position))
            if _model(profile, variant) != reference:
                differing.append("%s (%d, %s)" % (name, index, position))
    assert differing == []
    model = PARSERS[profile](str(document))
    assert model.all_payment_ids == ["REF-2026-0042"] and model.all_payment_means_codes == ["30"]
    assert model.payment_means[0].payment_ids == ["REF-2026-0042"]
    assert model.payment_means[0].code_raw == "30"
    assert model.payment_means[0].payee_account_id == "FR7630006000011234567890189"
    assert model.lines[0].base_quantity.raw_text == "1"
    if profile != EN_CREDIT_NOTE:
        assert model.payment_terms_notes == ["Paiement a trente jours"]


# ============================================================
# 3. Rapport : aucune fausse violation, mêmes règles évaluées
# ============================================================

AMOUNT_SPLITS = [
    ("commentaire_au_debut", COMMENT + "200.00"),
    ("commentaire_au_milieu", "2" + COMMENT + "00.00"),
    ("commentaire_a_la_fin", "200.00" + COMMENT),
    ("deux_commentaires", "2" + COMMENT + "00<!-- d -->.00"),
    ("instruction_de_traitement", "2" + INSTRUCTION + "00.00"),
    ("cdata", "2<![CDATA[00]]>.00"),
]
TAXABLE = '<cbc:TaxableAmount currencyID="EUR">%s</cbc:TaxableAmount>'
# Règles qui lisent la base imposable (BT-116) de la ventilation, par profil.
TAXABLE_AMOUNT_RULES = {
    EN_INVOICE: {"BR-CO-17", "BR-S-08", "BR-S-09"},
    EN_CREDIT_NOTE: {"BR-S-09"},
    PEPPOL_INVOICE: {"BR-CO-17", "BR-S-08", "BR-S-09"},
}


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
def test_unsplit_reference_documents_are_accepted(profile, tmp_path):
    outcome = _run(VALID[profile], tmp_path)
    assert outcome.trace.selected_profile_id == profile
    assert outcome.report["code_statut"] == 250 and outcome.report["erreurs"] == []
    assert TAXABLE_AMOUNT_RULES[profile] <= set(outcome.trace.rule_scope.evaluated)


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
@pytest.mark.parametrize("inner", [case[1] for case in AMOUNT_SPLITS], ids=[case[0] for case in AMOUNT_SPLITS])
def test_split_taxable_amount_is_not_a_violation(profile, inner, tmp_path):
    """Base imposable « 200.00 » écrite en plusieurs fragments : le document
    reste correct. Avant le correctif : BR-CO-17, BR-S-08 et BR-S-09 (facture),
    BR-S-09 (avoir), calculées sur le premier fragment."""
    source = VALID[profile].read_text(encoding="utf-8")
    variant = _write(tmp_path, "base_coupee.xml", _replace_once(source, TAXABLE % "200.00", TAXABLE % inner))
    reference = _run(VALID[profile], tmp_path)
    outcome = _run(variant, tmp_path)
    assert outcome.trace.selected_profile_id == profile
    assert outcome.report["code_statut"] == 250
    assert outcome.report["erreurs"] == []
    assert not (TAXABLE_AMOUNT_RULES[profile] & set(outcome.trace.rule_scope.violated))
    assert TAXABLE_AMOUNT_RULES[profile] <= set(outcome.trace.rule_scope.evaluated)
    # Même portée que le document d'origine : aucune règle rendue non évaluable.
    assert outcome.trace.rule_scope == reference.trace.rule_scope
    assert _public(outcome.report) == _public(reference.report)


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
def test_split_amount_with_edge_spaces_gives_the_report_of_the_unsplit_amount(profile, tmp_path):
    """Base imposable écrite avec des espaces de bord : « ␠2<!-- c -->00.00␠ »
    donne exactement le rapport de « ␠200.00␠ ». Les espaces de bord sont
    admis par le schéma ; pour une facture Peppol, la règle UBL-DT-01 (deux
    décimales au plus, comptées sur la valeur telle qu'elle est écrite) les
    signale, avec ou sans commentaire : le commentaire n'ajoute ni ne retire
    aucune anomalie."""
    source = VALID[profile].read_text(encoding="utf-8")
    plain = _write(tmp_path, "espaces.xml", _replace_once(source, TAXABLE % "200.00", TAXABLE % " 200.00 "))
    split = _write(tmp_path, "espaces_coupe.xml", _replace_once(
        source, TAXABLE % "200.00", TAXABLE % (" 2" + COMMENT + "00.00 ")))
    reference = _run(plain, tmp_path)
    outcome = _run(split, tmp_path)
    assert _violated(reference) == ({"UBL-DT-01"} if profile == PEPPOL_INVOICE else set())
    assert _public(outcome.report) == _public(reference.report)
    assert outcome.trace.rule_scope == reference.trace.rule_scope
    assert not (TAXABLE_AMOUNT_RULES[profile] & _violated(outcome))


# Éléments du document valide que ce correctif ne concerne pas, par profil,
# avec l'assertion ou le contrat qui les lit autrement que par leur valeur
# entière. Liste fermée : tout autre élément de valeur doit donner le même
# rapport lorsqu'un commentaire coupe sa valeur.
NOT_VALUE_READ = {
    # Identification du profil : lue par la détection (profiles/detector.py,
    # non modifiée par ce correctif), sur le texte placé avant le commentaire.
    EN_INVOICE: {"cbc:CustomizationID"},
    EN_CREDIT_NOTE: {"cbc:CustomizationID"},
    PEPPOL_INVOICE: {
        "cbc:CustomizationID",       # détection ; PEPPOL-EN16931-R004 lit cbc:CustomizationID/text()
        "cbc:ProfileID",             # détection (marqueur de processus)
        # PEPPOL-EN16931-F001 : « string-length(text()) = 10 » lit les nœuds
        # texte un par un ; une date coupée rend la règle non évaluable (motif
        # TEXTE_FRAGMENTE), comportement livré avec le profil et inchangé.
        "cbc:IssueDate",
        "cbc:DueDate",
    },
}


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
def test_every_value_element_gives_the_same_report_when_split(profile, tmp_path):
    """Document valide de chaque profil : un commentaire placé au milieu de la
    valeur de n'importe quel élément lu par sa valeur laisse le rapport et la
    portée des règles identiques à ceux du document d'origine."""
    source = VALID[profile].read_text(encoding="utf-8")
    reference = _run(VALID[profile], tmp_path)
    assert reference.report["code_statut"] == 250
    differing = []
    checked = 0
    for index, (match, name, _content) in enumerate(_leaves(source)):
        if name in NOT_VALUE_READ[profile]:
            continue
        checked += 1
        variant = _write(tmp_path, "variante_%03d.xml" % index, _with_leaf_split(source, match, "milieu"))
        outcome = _run(variant, tmp_path)
        if (_public(outcome.report) != _public(reference.report)
                or outcome.trace.rule_scope != reference.trace.rule_scope):
            differing.append("%s (%d) : %s" % (name, index, sorted(_violated(outcome))))
    assert checked >= 30, checked
    assert differing == []


# ============================================================
# 4. Sens inverse : un document fautif n'est plus déclaré sans anomalie
# ============================================================

TAX_AMOUNT = '<cbc:TaxAmount currencyID="EUR">%s</cbc:TaxAmount>'
# Montant de TVA de la ventilation (BT-117) écrit « 40<!-- c -->0.00 » : il vaut
# 400.00. Base 200.00, taux 20 %, total de TVA du document 40.00.
#   BR-CO-14 : total de TVA (40.00) = somme des TVA des ventilations (400.00) : faux.
#   BR-CO-17 : TVA de la ventilation (400.00) = 200.00 × 20 ÷ 100 = 40.00 : faux.
#   BR-S-09  : 400 − 1 < 40.00 < 400 + 1 : faux.
# BR-CO-14 et BR-CO-17 ne sont livrées que pour la facture.
WRONG_TAX_AMOUNT_RULES = {
    EN_INVOICE: {"BR-CO-14", "BR-CO-17", "BR-S-09"},
    EN_CREDIT_NOTE: {"BR-S-09"},
    PEPPOL_INVOICE: {"BR-CO-14", "BR-CO-17", "BR-S-09"},
}


@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
def test_wrong_tax_amount_hidden_behind_a_comment_is_reported(profile, tmp_path):
    """Avant le correctif, le montant était lu « 40 » et le document, fautif,
    était déclaré sans anomalie (code 250)."""
    source = VALID[profile].read_text(encoding="utf-8")
    # Deuxième cbc:TaxAmount : celui de la ventilation (le premier est le total).
    variant = _write(tmp_path, "tva_fausse.xml", _replace_nth(
        source, TAX_AMOUNT % "40.00", TAX_AMOUNT % ("40" + COMMENT + "0.00"), occurrence=2, expected_count=2))
    outcome = _run(variant, tmp_path)
    assert outcome.trace.selected_profile_id == profile
    assert outcome.report["code_statut"] == 251
    assert WRONG_TAX_AMOUNT_RULES[profile] <= _violated(outcome)
    assert WRONG_TAX_AMOUNT_RULES[profile] <= set(outcome.trace.rule_scope.violated)


def test_wrong_tax_amount_written_in_one_piece_gives_the_same_violations(tmp_path):
    """Le même document fautif écrit sans commentaire (« 400.00 ») : mêmes
    règles violées. La coupure ne change donc rien au verdict."""
    for profile in (EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE):
        source = VALID[profile].read_text(encoding="utf-8")
        plain = _write(tmp_path, "tva_fausse_entiere.xml", _replace_nth(
            source, TAX_AMOUNT % "40.00", TAX_AMOUNT % "400.00", occurrence=2, expected_count=2))
        split = _write(tmp_path, "tva_fausse_coupee.xml", _replace_nth(
            source, TAX_AMOUNT % "40.00", TAX_AMOUNT % ("40" + COMMENT + "0.00"), occurrence=2, expected_count=2))
        assert _violated(_run(split, tmp_path)) == _violated(_run(plain, tmp_path))


def test_invalid_tax_category_code_hidden_behind_a_comment_is_reported_for_a_credit_note(tmp_path):
    """Code de catégorie de TVA de l'article écrit « S<!-- c -->S » : il vaut
    « SS », absent de la liste UNCL5305 (BR-CL-18, livrée pour l'avoir). Avant
    le correctif, le code était lu « S » et la règle ne signalait rien."""
    source = VALID[EN_CREDIT_NOTE].read_text(encoding="utf-8")
    block = "<cac:ClassifiedTaxCategory>\n        <cbc:ID>%s</cbc:ID>"
    variant = _write(tmp_path, "code_faux.xml", _replace_once(source, block % "S", block % ("S" + COMMENT + "S")))
    outcome = _run(variant, tmp_path)
    assert outcome.trace.selected_profile_id == EN_CREDIT_NOTE
    assert outcome.report["code_statut"] == 251
    assert "BR-CL-18" in _violated(outcome)


# ============================================================
# 5. Valeur vide ou invalide : arrêt par le contrôle de structure
# ============================================================

@pytest.mark.parametrize("profile", [EN_INVOICE, EN_CREDIT_NOTE, PEPPOL_INVOICE])
@pytest.mark.parametrize("inner", ["", COMMENT, "2" + COMMENT + "abc", "2" + COMMENT + "0,00"],
                         ids=["vide", "commentaire_seul", "lettres", "virgule"])
def test_empty_or_invalid_amount_is_stopped_by_the_structure_check(profile, inner, tmp_path):
    """Un montant vide, fait d'un seul commentaire, ou dont la valeur entière
    n'est pas un nombre est refusé par le schéma : aucune règle métier n'est
    exécutée (comportement inchangé par le correctif)."""
    source = VALID[profile].read_text(encoding="utf-8")
    variant = _write(tmp_path, "montant_invalide.xml", _replace_once(source, TAXABLE % "200.00", TAXABLE % inner))
    outcome = _run(variant, tmp_path)
    assert outcome.report["code_statut"] == 251
    assert outcome.report["erreurs"] and all(error["code"] == "IRR_SYNTAX" for error in outcome.report["erreurs"])
    assert outcome.trace.parser_used is None
    assert outcome.trace.ruleset_used == ()
    assert outcome.report["ruleset_used"] == []
