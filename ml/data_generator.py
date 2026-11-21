"""R25 — dataset représentatif des six profils V1 : génération, qualification, partitions.

Chaque observation est un document XML soumis au pipeline canonique (détection, XSD,
parser, règles), puis à l'extracteur R24 : aucune feature n'est synthétisée directement.

Origines, jamais confondues (colonne `origin`) :

- `SYNTHETIQUE_GENERE` : documents produits par ce générateur à partir d'un modèle du
  projet par profil, selon des hypothèses de génération déclarées ci-dessous (ce ne sont
  pas des fréquences observées en production) ;
- `FIXTURE_PROJET` : fixtures fonctionnelles fictives du dépôt ;
- `MUTATION_CONTROLEE` : mutations du référentiel dérivées d'un exemple officiel CEN ;
- `OFFICIEL` : exemples publiés (CEN EN 16931, Peppol BIS) déjà présents dans le dépôt.

Aucune donnée réelle de production n'est disponible : aucune ligne n'a cette origine.

Étiquette `label_anomalie` (méthode de référence explicite) : 1 si le générateur a injecté
une atypicité statistique, 0 s'il n'en a injecté aucune (y compris une violation normative
ordinaire), vide pour le corpus du dépôt (non étiqueté). Elle n'est ni la conformité ni un
score de modèle, et n'est pas une vérité terrain réelle.

Qualification indépendante : pour chaque document généré, les cinq features attendues sont
calculées depuis la spécification de génération (sans l'extracteur) et comparées aux
valeurs extraites ; la conformité attendue (table `expected_outcome`) est comparée au
rapport réel. Tout écart invalide le dataset.

Familles (`family_id`) : un document, ses dérivés (variante proche, anomalie ou violation
injectée, même avoir rendu dans un autre profil), ses copies exactes, les documents de mêmes
valeurs financières et, pour le corpus du dépôt, ceux du même dossier et du même numéro de
document partagent une famille ; les partitions sont faites par famille.

Commande de reproduction : `python -m ml.data_generator` (depuis la racine du dépôt).
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import shutil
import sys
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Iterable, Optional

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "ml" / "data"
GENERATED_DIR = DATA_DIR / "generated_xml"
GENERATOR_VERSION = "edi-dataset-generator-v2"
DATASET_VERSION = "edi-dataset-v2"
SEED = 42
SPLIT_RATIOS = (0.70, 0.15, 0.15)
DOMAIN_CURRENCY = "EUR"

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
RSM = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
UDT = "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"
NS = {"cbc": CBC, "cac": CAC, "ram": RAM, "rsm": RSM, "udt": UDT}
MANUAL = ROOT / "tests" / "manual_validation"

# Modèles par profil : (fichier, famille XML, contexte de validation, code court).
TEMPLATES = {
    "AIFE_BASE_UBL_INVOICE": (ROOT / "data" / "valid" / "ubl_valide_complet.xml", "AIFE", "LEGACY", "AIF"),
    "EN16931_CORE_UBL_INVOICE": (MANUAL / "EN16931_CORE_UBL_INVOICE" / "01_valides" / "inv_en16931_valide.xml",
                                 "UBL_INVOICE", None, "ENI"),
    "PEPPOL_BIS_UBL_INVOICE": (MANUAL / "PEPPOL_BIS_UBL_INVOICE" / "01_valides" / "pep_valide_processus_01.xml",
                               "UBL_INVOICE", None, "PPI"),
    "EN16931_CORE_UBL_CREDITNOTE": (MANUAL / "EN16931_CORE_UBL_CREDITNOTE" / "01_valides" / "cn_en16931_valide.xml",
                                    "UBL_CREDITNOTE", None, "ENC"),
    "PEPPOL_BIS_UBL_CREDITNOTE": (MANUAL / "PEPPOL_BIS_UBL_CREDITNOTE" / "01_valides" / "cnp_valide_billing_01.xml",
                                  "UBL_CREDITNOTE", None, "PPC"),
    "CII_D16B_INVOICE": (MANUAL / "CII_D16B_INVOICE" / "01_valides" / "cii_valide_reference.xml", "CII", None, "CII"),
}
# AIFE BASE (F1 BASE) n'a pas de niveau ligne : `cac:InvoiceLine` est en commentaire dans son
# XSD. `nb_lignes` y vaut structurellement 0 et les anomalies portant sur les lignes, ainsi que
# les remises et charges de document, n'y sont pas générées.
LINE_LEVEL = {profile: kind != "AIFE" for profile, (_t, kind, _c, _s) in TEMPLATES.items()}


@dataclass(frozen=True)
class GenerationConfig:
    """Hypothèses de génération déclarées (non observées). Les tests utilisent une
    configuration réduite ; le dataset livré utilise les valeurs par défaut."""

    n_normal_per_profile: int = 320
    near_duplicate_rate: float = 0.10
    anomalies_per_kind_per_profile: int = 8
    banal_violations_per_profile: int = 20
    out_of_domain_per_profile: int = 6
    cross_profile_creditnote_rate: float = 0.05
    allowance_share: float = 0.15
    multi_rate_share: float = 0.25
    exempt_share: float = 0.04
    include_project_corpus: bool = True


DEFAULT_CONFIG = GenerationConfig()
RATES_FR = [(Decimal("20"), 0.70), (Decimal("10"), 0.15), (Decimal("5.5"), 0.10), (Decimal("2.1"), 0.05)]
RATES_EU = [(Decimal("20"), 0.30), (Decimal("21"), 0.20), (Decimal("19"), 0.20), (Decimal("25"), 0.15),
            (Decimal("10"), 0.15)]
PROFILE_RATES = {"AIFE_BASE_UBL_INVOICE": RATES_FR, "EN16931_CORE_UBL_INVOICE": RATES_FR,
                 "EN16931_CORE_UBL_CREDITNOTE": RATES_FR, "CII_D16B_INVOICE": RATES_FR,
                 "PEPPOL_BIS_UBL_INVOICE": RATES_EU, "PEPPOL_BIS_UBL_CREDITNOTE": RATES_EU}
RARE_RATES = [Decimal("3"), Decimal("7"), Decimal("13"), Decimal("33")]
ANOMALY_KINDS = ("MONTANTS_EXTREMES_COHERENTS", "TAUX_RARE_COHERENT", "LIGNES_TRES_NOMBREUSES",
                 "TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA")
LINE_ANOMALY_KINDS = frozenset({"LIGNES_TRES_NOMBREUSES"})
BANAL_VIOLATION = "VIOLATION_TVA_VENTILATION_ECART"
CENT = Decimal("0.01")
# Taux de conversion fictif déclaré pour BT-111 (TVA en devise de comptabilisation EUR) des
# documents hors domaine : hypothèse de génération, pas un cours observé.
SYNTHETIC_FX_TO_EUR = Decimal("0.92")

DATASET_COLUMNS = (
    "doc_id", "family_id", "origin", "generation_method", "template_profile", "profile_id", "syntax",
    "document_type", "currency", "source_document_sha256", "total_ht", "total_tva", "taux_tva",
    "ratio_tva_ht", "nb_lignes", "label_anomalie", "anomaly_kind", "generation_traits", "injected_violation",
    "expected_compliance", "compliance_status", "code_statut", "nb_erreurs", "rules_violated", "licence", "split",
)
EXCLUSION_COLUMNS = ("doc_id", "origin", "generation_method", "profile_id", "reason", "processing_status",
                     "xsd_status")
LICENCE_PROJECT = "PROJET (données fictives)"
LICENCE_CEN = "EUPL-1.2 (LICENSE.txt joint au dossier)"
LICENCE_PEPPOL = ("NON_ETABLIE_LOCALEMENT (exemple Peppol déjà présent dans le dépôt ; seules des valeurs "
                  "dérivées sont stockées)")


def q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class Line:
    quantity: Decimal
    price: Decimal
    rate: Decimal
    category: str = "S"

    @property
    def amount(self) -> Decimal:
        return q2(self.quantity * self.price)


@dataclass
class AllowanceCharge:
    is_charge: bool
    amount: Decimal
    category: str
    rate: Decimal

    @property
    def reason(self) -> str:
        return "Frais de transport (exemple synthétique)" if self.is_charge else "Remise commerciale (exemple synthétique)"


@dataclass
class Spec:
    profile_id: str
    number: str
    issue_date: str
    currency: str
    lines: list
    allowances: list = field(default_factory=list)
    tax_factor: Decimal = Decimal("1")       # total de TVA incohérent avec la ventilation si ≠ 1
    subtotal_offset: Decimal = Decimal("0")  # TVA d'une ventilation décalée (violation ordinaire)
    meta: dict = field(default_factory=dict)

    @property
    def lines_total(self) -> Decimal:
        return sum((line.amount for line in self.lines), Decimal("0"))

    @property
    def allowance_total(self) -> Decimal:
        return sum((a.amount for a in self.allowances if not a.is_charge), Decimal("0"))

    @property
    def charge_total(self) -> Decimal:
        return sum((a.amount for a in self.allowances if a.is_charge), Decimal("0"))

    @property
    def total_ht(self) -> Decimal:
        return self.lines_total - self.allowance_total + self.charge_total

    def breakdown(self) -> list:
        """(catégorie, taux, base, TVA) par ventilation, remises et charges comprises."""
        groups: dict = {}
        for line in self.lines:
            key = (line.category, line.rate)
            groups[key] = groups.get(key, Decimal("0")) + line.amount
        for item in self.allowances:
            key = (item.category, item.rate)
            groups[key] = groups.get(key, Decimal("0")) + (item.amount if item.is_charge else -item.amount)
        result = [[cat, rate, base, q2(base * rate / 100)] for (cat, rate), base in sorted(groups.items())]
        if self.subtotal_offset:
            target = next(r for r in result if r[0] == "S")
            target[3] += self.subtotal_offset
        return [tuple(r) for r in result]

    @property
    def total_tva_true(self) -> Decimal:
        return sum((tax for *_rest, tax in self.breakdown()), Decimal("0"))

    @property
    def total_tva_written(self) -> Decimal:
        return q2(self.total_tva_true * self.tax_factor)

    def traits(self) -> str:
        traits = []
        if not LINE_LEVEL[self.profile_id]:
            traits.append("SANS_NIVEAU_LIGNE")
        if len({(l.category, l.rate) for l in self.lines}) > 1:
            traits.append("MULTI_TAUX")
        if any(l.category == "E" for l in self.lines):
            traits.append("EXONERATION")
        if any(not a.is_charge for a in self.allowances):
            traits.append("REMISE_DOCUMENT")
        if any(a.is_charge for a in self.allowances):
            traits.append("CHARGE_DOCUMENT")
        if any(l.quantity != l.quantity.to_integral_value() for l in self.lines):
            traits.append("QUANTITE_DECIMALE")
        if LINE_LEVEL[self.profile_id] and len(self.lines) > 50:
            traits.append("LIGNES_NOMBREUSES")
        if self.currency != DOMAIN_CURRENCY:
            traits.append("DEVISE_HORS_DOMAINE")
        return ";".join(traits)


def expected_features(spec: Spec) -> dict:
    """Features attendues calculées depuis la spécification, sans l'extracteur R24 :
    BT-109 = total hors TVA, BT-110 = total de TVA écrit, BT-119 = taux de la ventilation de
    plus grande base (valeur absolue), égalité départagée par le taux le plus élevé."""
    groups = [(abs(base), rate) for _cat, rate, base, _tax in spec.breakdown()]
    largest = max(base for base, _rate in groups)
    rate = max(r for base, r in groups if base == largest)
    total_ht, total_tva = spec.total_ht, spec.total_tva_written
    return {"total_ht": total_ht, "total_tva": total_tva, "taux_tva": rate, "ratio_tva_ht": total_tva / total_ht,
            "nb_lignes": len(spec.lines) if LINE_LEVEL[spec.profile_id] else 0}


# Conformité attendue (référence indépendante du modèle statistique et de l'extracteur) :
# elle se déduit de la violation injectée et des règles que la composition DÉCLARÉE du profil
# exécute (registres des profils et des rulesets). Une violation qu'aucune règle exécutée ne
# couvre laisse le document conforme sur le périmètre évalué : c'est attendu, et c'est l'une
# des quatre situations règles / IA que l'étude doit mesurer.
_TVA_RULES = frozenset({"BR-CO-14"})
_BANAL_RULES = frozenset({"BR-CO-17", "BR-S-09", "BR-S-9"})


def covered_rules(profile_id: str) -> frozenset:
    """Identifiants normatifs des règles exécutées par la composition déclarée du profil."""
    from profiles.registry import get_profile
    from rules.ruleset_registry import get_ruleset

    rulesets = get_profile(profile_id).declared_rulesets
    if profile_id == "AIFE_BASE_UBL_INVOICE":
        rulesets = ("AIFE_BASE_INVOICE_V3_19",)  # service historique utilisé par le générateur
    return frozenset(_rule_name(i) for r in rulesets for i in get_ruleset(r).implementation_ids)


def _rule_name(implementation_id: str) -> str:
    """« EN16931-INV.BR-CO-14 » → « BR-CO-14 » ; « G1.24 » (AIFE) reste « G1.24 »."""
    prefix, _sep, rest = implementation_id.partition(".")
    return rest if rest and "-" in prefix and prefix.isupper() else implementation_id


def expected_outcome(spec: Spec, method: str, kind: str) -> tuple[str, frozenset]:
    """(statut attendu, règles dont au moins une est attendue parmi les erreurs)."""
    covered = covered_rules(spec.profile_id)
    expected: frozenset = frozenset()
    if method == "VIOLATION_INJECTEE":
        expected = _BANAL_RULES & covered
    elif kind in ("TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA"):
        expected = _TVA_RULES & covered
    elif kind == "TAUX_RARE_COHERENT" and "G1.24" in covered:
        from rules.business_rules import ALLOWED_TAX_RATES  # barème AIFE v3.1, annexe 7 (G1.24)

        rates = {l.rate for l in spec.lines if l.category == "S"}
        if any(all(abs(float(rate) - allowed) >= 0.0001 for allowed in ALLOWED_TAX_RATES) for rate in rates):
            expected = frozenset({"G1.24"})
    return ("NON_COMPLIANT" if expected else "COMPLIANT"), expected


# ---------------------------------------------------------------------------
# Tirages
# ---------------------------------------------------------------------------

def _weighted(rng: random.Random, table) -> Decimal:
    values, weights = zip(*table)
    return rng.choices(values, weights=weights, k=1)[0]


def _poisson(rng: random.Random, lam: float) -> int:
    k, p, threshold = 0, 1.0, pow(2.718281828459045, -lam)
    while True:
        p *= rng.random()
        if p <= threshold:
            return k
        k += 1


def _line(rng: random.Random, rate: Decimal, *, price_scale: float = 1.0) -> Line:
    if rng.random() < 0.7:
        quantity = Decimal(rng.randint(1, 20))
    else:
        quantity = q2(Decimal(str(rng.uniform(0.5, 50))))
    price = q2(Decimal(str(min(max(rng.lognormvariate(4.38, 1.0) * price_scale, 1.0), 5_000_000.0))))
    return Line(quantity, price, rate)


def _number(profile_id: str, index: int) -> str:
    return f"GEN-{TEMPLATES[profile_id][3]}-{index:05d}"


def normal_spec(rng: random.Random, profile_id: str, index: int, currency: str = DOMAIN_CURRENCY,
                config: GenerationConfig = DEFAULT_CONFIG) -> Spec:
    table = PROFILE_RATES[profile_id]
    n_lines = min(1 + _poisson(rng, 3.0), 25)
    multi = rng.random() < config.multi_rate_share
    base_rate = _weighted(rng, table)
    lines = [_line(rng, _weighted(rng, table) if multi else base_rate) for _ in range(n_lines)]
    if rng.random() < config.exempt_share:
        lines.append(Line(Decimal(rng.randint(1, 5)), q2(Decimal(str(rng.uniform(10, 400)))), Decimal("0"), "E"))
    month, day = rng.randint(1, 12), rng.randint(1, 28)
    spec = Spec(profile_id, _number(profile_id, index), f"2025-{month:02d}-{day:02d}", currency, lines)
    if LINE_LEVEL[profile_id] and rng.random() < config.allowance_share:
        spec.allowances = _allowances(rng, spec)
    return spec


def _allowances(rng: random.Random, spec: Spec) -> list:
    """Une remise (2–12 % de la base de sa ventilation), une charge (5–150) ou les deux,
    portées par une ventilation au taux normal : la base reste positive."""
    standard = [l for l in spec.lines if l.category == "S"]
    target = rng.choice(standard)
    base = sum((l.amount for l in standard if l.rate == target.rate), Decimal("0"))
    shape = rng.choice(("REMISE", "CHARGE", "LES_DEUX"))
    items = []
    if shape in ("REMISE", "LES_DEUX"):
        items.append(AllowanceCharge(False, max(CENT, q2(base * Decimal(str(rng.uniform(0.02, 0.12))))),
                                     "S", target.rate))
    if shape in ("CHARGE", "LES_DEUX"):
        items.append(AllowanceCharge(True, q2(Decimal(str(rng.uniform(5, 150)))), "S", target.rate))
    return items


def anomaly_spec(rng: random.Random, base: Spec, kind: str) -> Spec:
    spec = deepcopy(base)
    spec.number = base.number + "-A"
    if kind in ("MONTANTS_EXTREMES_COHERENTS", "COMBINEE_EXTREME_ET_TVA"):
        factor = Decimal(str(round(rng.uniform(300, 3000), 0)))
        spec.lines = [Line(l.quantity, q2(l.price * factor), l.rate, l.category) for l in spec.lines]
        spec.allowances = [replace(a, amount=q2(a.amount * factor)) for a in spec.allowances]
    if kind == "TAUX_RARE_COHERENT":
        rate = rng.choice(RARE_RATES)
        spec.lines = [Line(l.quantity, l.price, rate if l.category == "S" else l.rate, l.category) for l in spec.lines]
        spec.allowances = [replace(a, rate=rate) for a in spec.allowances]
    if kind == "LIGNES_TRES_NOMBREUSES":
        rate = next(l.rate for l in spec.lines if l.category == "S")
        spec.lines = [_line(rng, rate, price_scale=0.15) for _ in range(rng.randint(120, 220))]
        spec.allowances = []
    if kind in ("TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA"):
        spec.tax_factor = Decimal(str(round(rng.choice([rng.uniform(0.25, 0.55), rng.uniform(1.7, 2.6)]), 3)))
    spec.meta = {"anomaly_kind": kind}
    return spec


def banal_violation_spec(rng: random.Random, base: Spec) -> Spec:
    """TVA d'une ventilation au taux normal décalée de 2 à 5 unités monétaires, au-delà de la
    tolérance normative de ±1 de BR-CO-17 / BR-S-09 (un centime serait conforme), le total de
    TVA restant égal à la somme des ventilations : violation ordinaire, statistiquement banale
    pour la plupart des montants."""
    spec = deepcopy(base)
    spec.number = base.number + "-V"
    spec.subtotal_offset = Decimal(rng.randint(2, 5))
    spec.meta = {"anomaly_kind": BANAL_VIOLATION}
    return spec


def near_duplicate_spec(rng: random.Random, base: Spec) -> Spec:
    spec = deepcopy(base)
    spec.number = base.number + "-B"
    spec.issue_date = base.issue_date[:8] + f"{rng.randint(1, 28):02d}"
    spec.meta = {"variant_of": base.number}
    return spec


def cross_profile_spec(base: Spec, profile_id: str) -> Spec:
    """Le même avoir rendu dans un autre profil (EN 16931 → Peppol) : même famille."""
    spec = deepcopy(base)
    spec.profile_id = profile_id
    spec.number = base.number + "-P"
    spec.meta = {"variant_of": base.number}
    return spec


# ---------------------------------------------------------------------------
# Rendu XML (à partir des modèles du projet)
# ---------------------------------------------------------------------------

def _el(tag: str, text: Optional[str] = None, **attrs) -> etree._Element:
    prefix, local = tag.split(":")
    node = etree.Element(f"{{{NS[prefix]}}}{local}", **attrs)
    if text is not None:
        node.text = text
    return node


def _sub(parent, tag: str, text: Optional[str] = None, **attrs) -> etree._Element:
    node = _el(tag, text, **attrs)
    parent.append(node)
    return node


def _fmt(value: Decimal) -> str:
    return format(value, "f")


def _tax_category(parent, tag: str, category: str, rate: Decimal, with_reason: bool) -> None:
    cat = _sub(parent, tag)
    _sub(cat, "cbc:ID", category)
    _sub(cat, "cbc:Percent", _fmt(rate))
    if with_reason and category == "E":
        _sub(cat, "cbc:TaxExemptionReason", "Exonération de TVA (exemple synthétique)")
    scheme = _sub(cat, "cac:TaxScheme")
    _sub(scheme, "cbc:ID", "VAT")


def _replace(old_nodes, new_nodes) -> None:
    anchor = old_nodes[0]
    parent = anchor.getparent()
    index = parent.index(anchor)
    tail = anchor.tail
    for node in old_nodes:
        parent.remove(node)
    for offset, node in enumerate(new_nodes):
        node.tail = tail
        parent.insert(index + offset, node)


def _insert_before(anchor, new_nodes) -> None:
    parent = anchor.getparent()
    index = parent.index(anchor)
    for offset, node in enumerate(new_nodes):
        node.tail = anchor.tail
        parent.insert(index + offset, node)


def render_ubl(spec: Spec, template: Path, kind: str) -> etree._ElementTree:
    tree = etree.parse(str(template))
    root = tree.getroot()
    root.find("cbc:ID", NS).text = spec.number
    root.find("cbc:IssueDate", NS).text = spec.issue_date
    currency_node = root.find("cbc:DocumentCurrencyCode", NS)
    currency_node.text = spec.currency
    cur = spec.currency
    foreign = cur != DOMAIN_CURRENCY
    if foreign and kind != "AIFE":  # BT-6 après BT-5 ; en commentaire dans le XSD AIFE BASE
        tax_currency = _el("cbc:TaxCurrencyCode", DOMAIN_CURRENCY)
        tax_currency.tail = currency_node.tail
        currency_node.addnext(tax_currency)
    charges = []
    for item in spec.allowances:
        node = _el("cac:AllowanceCharge")
        _sub(node, "cbc:ChargeIndicator", "true" if item.is_charge else "false")
        _sub(node, "cbc:AllowanceChargeReason", item.reason)
        _sub(node, "cbc:Amount", _fmt(item.amount), currencyID=cur)
        _tax_category(node, "cac:TaxCategory", item.category, item.rate, False)
        charges.append(node)
    tax_total = _el("cac:TaxTotal")
    _sub(tax_total, "cbc:TaxAmount", _fmt(spec.total_tva_written), currencyID=cur)
    for category, rate, base, tax in spec.breakdown():
        sub = _sub(tax_total, "cac:TaxSubtotal")
        _sub(sub, "cbc:TaxableAmount", _fmt(base), currencyID=cur)
        _sub(sub, "cbc:TaxAmount", _fmt(tax), currencyID=cur)
        _tax_category(sub, "cac:TaxCategory", category, rate, True)
    lmt = _el("cac:LegalMonetaryTotal")
    ht, tva = spec.total_ht, spec.total_tva_written
    ttc = ht + tva
    lines = []
    if kind == "AIFE":
        _sub(lmt, "cbc:TaxExclusiveAmount", _fmt(ht), currencyID=cur)
    else:
        _sub(lmt, "cbc:LineExtensionAmount", _fmt(spec.lines_total), currencyID=cur)
        _sub(lmt, "cbc:TaxExclusiveAmount", _fmt(ht), currencyID=cur)
        _sub(lmt, "cbc:TaxInclusiveAmount", _fmt(ttc), currencyID=cur)
        if any(not a.is_charge for a in spec.allowances):
            _sub(lmt, "cbc:AllowanceTotalAmount", _fmt(spec.allowance_total), currencyID=cur)
        if any(a.is_charge for a in spec.allowances):
            _sub(lmt, "cbc:ChargeTotalAmount", _fmt(spec.charge_total), currencyID=cur)
        _sub(lmt, "cbc:PayableAmount", _fmt(ttc), currencyID=cur)
        line_tag, qty_tag = (("cac:CreditNoteLine", "cbc:CreditedQuantity") if kind == "UBL_CREDITNOTE"
                             else ("cac:InvoiceLine", "cbc:InvoicedQuantity"))
        for i, line in enumerate(spec.lines, start=1):
            node = _el(line_tag)
            _sub(node, "cbc:ID", str(i))
            _sub(node, qty_tag, _fmt(line.quantity), unitCode="C62")
            _sub(node, "cbc:LineExtensionAmount", _fmt(line.amount), currencyID=cur)
            item = _sub(node, "cac:Item")
            _sub(item, "cbc:Name", f"Article synthétique {i}")
            _tax_category(item, "cac:ClassifiedTaxCategory", line.category, line.rate, False)
            price = _sub(node, "cac:Price")
            _sub(price, "cbc:PriceAmount", _fmt(line.price), currencyID=cur)
            lines.append(node)
    old_tax = root.findall("cac:TaxTotal", NS)
    if charges:
        _insert_before(old_tax[0], charges)
    new_tax = [tax_total]
    if foreign:  # BT-111 : total de TVA dans la devise de comptabilisation, sans ventilation
        accounting = _el("cac:TaxTotal")
        _sub(accounting, "cbc:TaxAmount", _fmt(q2(spec.total_tva_written * SYNTHETIC_FX_TO_EUR)),
             currencyID=DOMAIN_CURRENCY)
        new_tax.append(accounting)
    _replace(old_tax, new_tax)
    _replace(root.findall("cac:LegalMonetaryTotal", NS), [lmt])
    old_lines = root.findall("cac:CreditNoteLine" if kind == "UBL_CREDITNOTE" else "cac:InvoiceLine", NS)
    if old_lines:
        _replace(old_lines, lines)
    etree.indent(tree, space="  ")
    return tree


def render_cii(spec: Spec, template: Path) -> etree._ElementTree:
    tree = etree.parse(str(template))
    root = tree.getroot()
    root.find("rsm:ExchangedDocument/ram:ID", NS).text = spec.number
    root.find("rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString", NS).text = spec.issue_date.replace("-", "")
    transaction = root.find("rsm:SupplyChainTradeTransaction", NS)
    old_lines = transaction.findall("ram:IncludedSupplyChainTradeLineItem", NS)
    new_lines = []
    for i, line in enumerate(spec.lines, start=1):
        item = _el("ram:IncludedSupplyChainTradeLineItem")
        _sub(_sub(item, "ram:AssociatedDocumentLineDocument"), "ram:LineID", str(i))
        _sub(_sub(item, "ram:SpecifiedTradeProduct"), "ram:Name", f"Article synthétique {i}")
        agreement = _sub(item, "ram:SpecifiedLineTradeAgreement")
        _sub(_sub(agreement, "ram:NetPriceProductTradePrice"), "ram:ChargeAmount", _fmt(line.price))
        _sub(_sub(item, "ram:SpecifiedLineTradeDelivery"), "ram:BilledQuantity", _fmt(line.quantity), unitCode="C62")
        settlement = _sub(item, "ram:SpecifiedLineTradeSettlement")
        tax = _sub(settlement, "ram:ApplicableTradeTax")
        _sub(tax, "ram:TypeCode", "VAT")
        _sub(tax, "ram:CategoryCode", line.category)
        _sub(tax, "ram:RateApplicablePercent", _fmt(line.rate))
        _sub(_sub(settlement, "ram:SpecifiedTradeSettlementLineMonetarySummation"), "ram:LineTotalAmount",
             _fmt(line.amount))
        new_lines.append(item)
    _replace(old_lines, new_lines)
    header = transaction.find("ram:ApplicableHeaderTradeSettlement", NS)
    invoice_currency = header.find("ram:InvoiceCurrencyCode", NS)
    invoice_currency.text = spec.currency
    foreign = spec.currency != DOMAIN_CURRENCY
    if foreign:
        _insert_before(invoice_currency, [_el("ram:TaxCurrencyCode", DOMAIN_CURRENCY)])
    taxes = []
    for category, rate, base, amount in spec.breakdown():
        tax = _el("ram:ApplicableTradeTax")
        _sub(tax, "ram:CalculatedAmount", _fmt(amount))
        _sub(tax, "ram:TypeCode", "VAT")
        if category == "E":
            _sub(tax, "ram:ExemptionReason", "Exonération de TVA (exemple synthétique)")
        _sub(tax, "ram:BasisAmount", _fmt(base))
        _sub(tax, "ram:CategoryCode", category)
        _sub(tax, "ram:RateApplicablePercent", _fmt(rate))
        taxes.append(tax)
    _replace(header.findall("ram:ApplicableTradeTax", NS), taxes)
    summation = header.find("ram:SpecifiedTradeSettlementHeaderMonetarySummation", NS)
    if spec.allowances:
        charges = []
        for item in spec.allowances:
            node = _el("ram:SpecifiedTradeAllowanceCharge")
            _sub(_sub(node, "ram:ChargeIndicator"), "udt:Indicator", "true" if item.is_charge else "false")
            _sub(node, "ram:ActualAmount", _fmt(item.amount))
            _sub(node, "ram:Reason", item.reason)
            category = _sub(node, "ram:CategoryTradeTax")
            _sub(category, "ram:TypeCode", "VAT")
            _sub(category, "ram:CategoryCode", item.category)
            _sub(category, "ram:RateApplicablePercent", _fmt(item.rate))
            charges.append(node)
        terms = header.find("ram:SpecifiedTradePaymentTerms", NS)
        _insert_before(terms if terms is not None else summation, charges)
    ht, tva = spec.total_ht, spec.total_tva_written
    ttc = ht + tva
    line_total = summation.find("ram:LineTotalAmount", NS)
    line_total.text = _fmt(spec.lines_total)
    totals = []
    if any(a.is_charge for a in spec.allowances):
        totals.append(_el("ram:ChargeTotalAmount", _fmt(spec.charge_total)))
    if any(not a.is_charge for a in spec.allowances):
        totals.append(_el("ram:AllowanceTotalAmount", _fmt(spec.allowance_total)))
    for offset, node in enumerate(totals, start=1):
        node.tail = line_total.tail
        summation.insert(summation.index(line_total) + offset, node)
    summation.find("ram:TaxBasisTotalAmount", NS).text = _fmt(ht)
    total = summation.find("ram:TaxTotalAmount", NS)
    total.text = _fmt(tva)
    total.set("currencyID", spec.currency)
    if foreign:
        accounting = _el("ram:TaxTotalAmount", _fmt(q2(tva * SYNTHETIC_FX_TO_EUR)), currencyID=DOMAIN_CURRENCY)
        accounting.tail = total.tail
        total.addnext(accounting)
    summation.find("ram:GrandTotalAmount", NS).text = _fmt(ttc)
    summation.find("ram:DuePayableAmount", NS).text = _fmt(ttc)
    etree.indent(tree, space="  ")
    return tree


def render(spec: Spec) -> bytes:
    template, kind, _context, _short = TEMPLATES[spec.profile_id]
    tree = render_cii(spec, template) if kind == "CII" else render_ubl(spec, template, kind)
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8")


# ---------------------------------------------------------------------------
# Génération des documents
# ---------------------------------------------------------------------------

def _doc(spec: Spec, family: str, method: str, label: int, kind: str = "", violation: str = "") -> dict:
    return {"spec": spec, "family_id": family, "method": method, "label": label, "kind": kind,
            "violation": violation}


def has_half_cent_tie(spec: Spec) -> bool:
    """Vrai si une TVA de ventilation (base × taux ÷ 100) tombe exactement sur un demi-centime."""
    return any((base * rate) % 1 == Decimal("0.5") for _cat, rate, base, _tax in spec.breakdown())


def avoid_half_cent_ties(spec: Spec) -> None:
    """Contournement déclaré d'une limite connue du service AIFE historique (protégé, non
    modifié) : sa règle BR-S-9 arrondit en virgule flottante, si bien qu'une TVA exactement sur
    un demi-centime (ex. 2 751,55 × 10 % = 275,155) y est arrondie vers le bas alors que
    l'arrondi au centime le plus proche donne 275,16. Pour qu'un document AIFE « normal » le
    reste, le prix d'une ligne de la ventilation concernée est relevé d'un centime jusqu'à
    disparition de l'égalité (déterministe, sans tirage aléatoire)."""
    for _ in range(20):
        ties = [(cat, rate) for cat, rate, base, _tax in spec.breakdown() if (base * rate) % 1 == Decimal("0.5")]
        if not ties:
            return
        category, rate = ties[0]
        line = next(l for l in spec.lines if (l.category, l.rate) == (category, rate))
        line.price += CENT
    raise ValueError(f"HALF_CENT_TIE_UNRESOLVED: {spec.number}")


def plan_documents(seed: int = SEED, config: GenerationConfig = DEFAULT_CONFIG) -> list[dict]:
    """Descripteurs des documents synthétiques, dans un ordre déterministe (sans écriture)."""
    rng = random.Random(seed)
    docs = []
    for profile_id in TEMPLATES:
        bases = [normal_spec(rng, profile_id, i, config=config) for i in range(config.n_normal_per_profile)]
        for base in bases:
            family = f"F-{base.number}"
            docs.append(_doc(base, family, "NORMAL", 0))
            if rng.random() < config.near_duplicate_rate:
                docs.append(_doc(near_duplicate_spec(rng, base), family, "VARIANTE_PROCHE", 0))
            if profile_id == "EN16931_CORE_UBL_CREDITNOTE" and rng.random() < config.cross_profile_creditnote_rate:
                docs.append(_doc(cross_profile_spec(base, "PEPPOL_BIS_UBL_CREDITNOTE"), family,
                                 "VARIANTE_AUTRE_PROFIL", 0))
        pool = list(bases)
        rng.shuffle(pool)
        cursor = 0
        kinds = [k for k in ANOMALY_KINDS if LINE_LEVEL[profile_id] or k not in LINE_ANOMALY_KINDS]
        for kind in kinds:
            for _ in range(config.anomalies_per_kind_per_profile):
                base = pool[cursor % len(pool)]
                cursor += 1
                violation = "BR-CO-14" if "TVA" in kind else ""
                spec = anomaly_spec(rng, base, kind)
                spec.number = f"{base.number}-A{cursor:03d}"  # unique même si une base sert deux fois
                docs.append(_doc(spec, f"F-{base.number}", "ANOMALIE_INJECTEE", 1, kind, violation))
        for _ in range(config.banal_violations_per_profile):
            base = pool[cursor % len(pool)]
            cursor += 1
            spec = banal_violation_spec(rng, base)
            spec.number = f"{base.number}-V{cursor:03d}"
            docs.append(_doc(spec, f"F-{base.number}", "VIOLATION_INJECTEE", 0, BANAL_VIOLATION,
                             "BR-CO-17;BR-S-09"))
        for i in range(config.out_of_domain_per_profile):
            spec = normal_spec(rng, profile_id, 90000 + i, currency="USD", config=config)
            docs.append(_doc(spec, f"F-{spec.number}", "HORS_DOMAINE_DEVISE", 0))
    for doc in docs:
        if doc["spec"].profile_id == "AIFE_BASE_UBL_INVOICE":
            avoid_half_cent_ties(doc["spec"])
    return docs


def generate_documents(seed: int = SEED, out_dir: Path = GENERATED_DIR,
                       config: GenerationConfig = DEFAULT_CONFIG) -> list[dict]:
    """Écrit les documents synthétiques dans `out_dir` (vidé de ses .xml) et rend leurs descripteurs."""
    docs = plan_documents(seed, config)
    out_dir.mkdir(parents=True, exist_ok=True)
    for child in out_dir.glob("*.xml"):
        child.unlink()
    for doc in docs:
        spec = doc["spec"]
        path = out_dir / f"{spec.profile_id}__{spec.number}.xml"
        if path.exists():
            raise ValueError(f"DOCUMENT_ID_COLLISION: {path.name}")
        path.write_bytes(render(spec))
        doc["path"] = path
    return docs


# ---------------------------------------------------------------------------
# Corpus du dépôt
# ---------------------------------------------------------------------------

def corpus_origin(path: Path) -> tuple[str, str]:
    """(origine, licence) d'un document du dépôt, d'après son emplacement et son nom."""
    rel = path.relative_to(ROOT).as_posix()
    if rel.startswith("data/real_cases/peppol/"):
        return "OFFICIEL", LICENCE_PEPPOL
    if rel.startswith("tests/manual_validation/CII_D16B_INVOICE/"):
        if path.name.startswith("cii_cen_"):
            return "OFFICIEL", LICENCE_CEN
        if path.name.startswith("cii_mutation_"):
            return "MUTATION_CONTROLEE", LICENCE_CEN
    return "FIXTURE_PROJET", LICENCE_PROJECT


def project_corpus() -> list[tuple[Path, Optional[str]]]:
    """(chemin, dossier de profil) des documents XML du dépôt retenus comme corpus."""
    found = []
    for folder in sorted(p for p in MANUAL.iterdir() if p.is_dir()):
        for path in sorted(folder.glob("0*/*.xml")):
            found.append((path, folder.name))
    for path in sorted((ROOT / "data").rglob("*.xml")):
        found.append((path, None))
    return found


# ---------------------------------------------------------------------------
# Évaluation par le pipeline canonique
# ---------------------------------------------------------------------------

def _context(profile_id: Optional[str]):
    from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE
    return LEGACY_AIFE_BASE_INVOICE_SERVICE if profile_id and TEMPLATES[profile_id][2] == "LEGACY" else None


def evaluate_document(path: Path, context, report_dir: Path) -> tuple[dict, Any, Optional[str]]:
    """Rapport déterministe, features (ou None) et motif d'exclusion (ou None)."""
    from ml.feature_extractor import extract_document_features
    from ml.models import FeatureExtractionError
    from pipeline.validator import validate_document

    report = validate_document(str(path), output_dir=str(report_dir), service_context=context).report
    try:
        return report, extract_document_features(str(path), report), None
    except FeatureExtractionError as exc:
        return report, None, exc.reason


def _rules(report: dict) -> list[str]:
    return sorted({str(e.get("regle") or e.get("code")) for e in report.get("erreurs") or []})


def _row(doc_id, family_id, origin, method, template_profile, report, record, *, label=None, kind="", traits="",
         violation="", expected="", licence=LICENCE_PROJECT) -> dict:
    return {
        "doc_id": doc_id, "family_id": family_id, "origin": origin, "generation_method": method,
        "template_profile": template_profile or "", "profile_id": record.profile_id, "syntax": record.syntax,
        "document_type": record.document_type, "currency": record.currency,
        "source_document_sha256": record.source_document_sha256,
        "total_ht": str(record.total_ht), "total_tva": str(record.total_tva), "taux_tva": str(record.taux_tva),
        "ratio_tva_ht": str(record.ratio_tva_ht), "nb_lignes": record.nb_lignes,
        "label_anomalie": "" if label is None else int(label), "anomaly_kind": kind, "generation_traits": traits,
        "injected_violation": violation, "expected_compliance": expected,
        "compliance_status": report.get("compliance_status"), "code_statut": report.get("code_statut"),
        "nb_erreurs": report.get("nb_erreurs"), "rules_violated": ";".join(_rules(report)), "licence": licence,
        "split": "",
    }


def qualify_generated(doc: dict, report: dict, record) -> list[str]:
    """Écarts entre l'attendu indépendant (spécification, table de conformité) et le réel."""
    spec = doc["spec"]
    issues = []
    for name, value in expected_features(spec).items():
        observed = getattr(record, name)
        if observed != value:
            issues.append(f"{doc['path'].stem}: {name} attendu {value} observé {observed}")
    if record.profile_id != spec.profile_id:
        issues.append(f"{doc['path'].stem}: profil attendu {spec.profile_id} observé {record.profile_id}")
    status, rules = expected_outcome(spec, doc["method"], doc["kind"])
    if report.get("compliance_status") != status:
        issues.append(f"{doc['path'].stem}: conformité attendue {status} observée {report.get('compliance_status')} "
                      f"{_rules(report)}")
    if rules and not rules & set(_rules(report)):
        issues.append(f"{doc['path'].stem}: règle attendue parmi {sorted(rules)}, observées {_rules(report)}")
    return issues


# ---------------------------------------------------------------------------
# Familles, partitions et contrôles
# ---------------------------------------------------------------------------

def merge_families(rows: list[dict], corpus_keys: dict) -> None:
    """Union des familles reliées par une copie exacte, des valeurs financières identiques ou,
    pour le corpus du dépôt, un même dossier et un même numéro de document. Le nom retenu est
    le plus petit nom de famille du groupe (déterministe)."""
    parent: dict = {}

    def find(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for row in rows:
        family = "fam:" + row["family_id"]
        find(family)
        union(family, "sha:" + row["source_document_sha256"])
        union(family, "val:" + "|".join(str(row[n]) for n in ("total_ht", "total_tva", "taux_tva", "nb_lignes")))
        key = corpus_keys.get(row["doc_id"])
        if key:
            union(family, "num:" + key)
    names: dict = {}
    for row in rows:
        root = find("fam:" + row["family_id"])
        names.setdefault(root, set()).add(row["family_id"])
    for row in rows:
        row["family_id"] = min(names[find("fam:" + row["family_id"])])


def assign_splits(rows: list[dict], seed: int = SEED, ratios=SPLIT_RATIOS) -> None:
    """Partition 70/15/15 par famille, stratifiée par profil du modèle (ou détecté) ; une
    famille n'est jamais partagée entre deux partitions."""
    rng = random.Random(seed)
    strata: dict = {}
    for row in rows:
        stratum = row["template_profile"] or row["profile_id"]
        strata.setdefault(stratum, set()).add(row["family_id"])
    family_split: dict = {}
    for stratum in sorted(strata):
        families = sorted(f for f in strata[stratum] if f not in family_split)
        rng.shuffle(families)
        n = len(families)
        n_train, n_val = round(n * ratios[0]), round(n * ratios[1])
        for i, fam in enumerate(families):
            family_split[fam] = "train" if i < n_train else ("validation" if i < n_train + n_val else "test")
    for row in rows:
        row["split"] = family_split[row["family_id"]]


def validate_dataset(rows: Iterable[dict], qualification_issues: Iterable[str] = ()) -> list[str]:
    from ml.models import FEATURE_NAMES

    rows = list(rows)
    issues = list(qualification_issues)
    families: dict = {}
    vectors: dict = {}
    for row in rows:
        families.setdefault(row["family_id"], set()).add(row["split"])
        vectors.setdefault(tuple(str(row[n]) for n in FEATURE_NAMES), set()).add(row["split"])
        for name in FEATURE_NAMES[:4]:
            if not Decimal(str(row[name])).is_finite():
                issues.append(f"{row['doc_id']}: {name} non fini")
        if Decimal(str(row["total_ht"])) == 0:
            issues.append(f"{row['doc_id']}: total_ht nul")
        if row["split"] not in ("train", "validation", "test"):
            issues.append(f"{row['doc_id']}: partition absente")
        if (row["label_anomalie"] != "") != (row["origin"] == "SYNTHETIQUE_GENERE"):
            issues.append(f"{row['doc_id']}: étiquette hors des documents générés")
    issues += [f"famille {f} partagée entre {sorted(s)}" for f, s in families.items() if len(s) > 1]
    issues += [f"mêmes valeurs dans plusieurs partitions {v}" for v, s in vectors.items() if len(s) > 1]
    shas = Counter(r["source_document_sha256"] for r in rows)
    issues += [f"document dupliqué {sha[:12]}" for sha, n in shas.items() if n > 1]
    flows = {(r["syntax"], r["document_type"]) for r in rows}
    for flow in (("UBL", "Invoice"), ("UBL", "CreditNote"), ("CII", "Invoice")):
        if flow not in flows:
            issues.append(f"flux absent : {flow}")
    return issues


# ---------------------------------------------------------------------------
# Construction complète
# ---------------------------------------------------------------------------

def build_dataset(seed: int = SEED, out_dir: Path = DATA_DIR, report_dir: Optional[Path] = None,
                  config: GenerationConfig = DEFAULT_CONFIG) -> dict:
    """Génère, valide, extrait, qualifie, partitionne et écrit le dataset et son manifeste."""
    import tempfile

    report_dir = Path(report_dir or tempfile.mkdtemp(prefix="edi_dataset_"))
    docs = generate_documents(seed, out_dir / "generated_xml", config)
    rows, exclusions, qualification, corpus_keys = [], [], [], {}
    expectation_counts: Counter = Counter()
    seen_sha: set = set()
    for doc in docs:
        spec = doc["spec"]
        report, record, reason = evaluate_document(doc["path"], _context(spec.profile_id), report_dir)
        doc_id = doc["path"].stem
        if record is None:
            exclusions.append({"doc_id": doc_id, "origin": "SYNTHETIQUE_GENERE", "generation_method": doc["method"],
                               "profile_id": spec.profile_id, "reason": reason,
                               "processing_status": report.get("processing_status"),
                               "xsd_status": report.get("xsd_status")})
            qualification.append(f"{doc_id}: document généré non extractible ({reason})")
            continue
        found = qualify_generated(doc, report, record)
        qualification += found
        status, _rules_expected = expected_outcome(spec, doc["method"], doc["kind"])
        expectation_counts[(doc["method"], status, "ECART" if found else "CONFORME")] += 1
        rows.append(_row(doc_id, doc["family_id"], "SYNTHETIQUE_GENERE", doc["method"], spec.profile_id, report,
                         record, label=doc["label"], kind=doc["kind"], traits=spec.traits(),
                         violation=doc["violation"], expected=status))
        seen_sha.add(record.source_document_sha256)
    corpus_total = 0
    if config.include_project_corpus:
        for path, folder_profile in project_corpus():
            corpus_total += 1
            origin, licence = corpus_origin(path)
            context = _context("AIFE_BASE_UBL_INVOICE") if folder_profile is None and origin == "FIXTURE_PROJET" else None
            report, record, reason = evaluate_document(path, context, report_dir)
            doc_id = path.relative_to(ROOT).as_posix()
            if record is None:
                exclusions.append({"doc_id": doc_id, "origin": origin, "generation_method": "CORPUS_DEPOT",
                                   "profile_id": report.get("profile_id") or "", "reason": reason,
                                   "processing_status": report.get("processing_status"),
                                   "xsd_status": report.get("xsd_status")})
                continue
            if record.source_document_sha256 in seen_sha:
                exclusions.append({"doc_id": doc_id, "origin": origin, "generation_method": "CORPUS_DEPOT",
                                   "profile_id": record.profile_id or "", "reason": "COPIE_EXACTE_DEJA_RETENUE",
                                   "processing_status": report.get("processing_status"),
                                   "xsd_status": report.get("xsd_status")})
                continue
            seen_sha.add(record.source_document_sha256)
            corpus_keys[doc_id] = f"{path.parent.as_posix()}|{report.get('facture_id')}"
            rows.append(_row(doc_id, "P-" + record.source_document_sha256[:12], origin, "CORPUS_DEPOT",
                             folder_profile, report, record, licence=licence))
    merge_families(rows, corpus_keys)
    assign_splits(rows, seed)
    issues = validate_dataset(rows, qualification)
    if issues:
        raise ValueError(f"DATASET_INVALID ({len(issues)}): " + " | ".join(issues[:8]))
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(out_dir / "dataset.csv", rows, DATASET_COLUMNS)
    _write_csv(out_dir / "non_extractibles.csv", exclusions, EXCLUSION_COLUMNS)
    manifest = build_manifest(rows, exclusions, docs, seed, out_dir, config, expectation_counts, corpus_total)
    (out_dir / "dataset_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    shutil.rmtree(report_dir, ignore_errors=True)
    return manifest


def _write_csv(path: Path, rows: list[dict], columns) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in columns})


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_sha256(path: Path) -> str:
    """Empreinte d'un fichier texte, fins de ligne normalisées (stable avec core.autocrlf)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _counts(rows, *keys) -> dict:
    counter = Counter(tuple(str(r[k]) for k in keys) for r in rows)
    return {" | ".join(k): v for k, v in sorted(counter.items())}


def build_manifest(rows, exclusions, docs, seed, out_dir, config, expectation_counts, corpus_total) -> dict:
    from ml.models import FEATURE_NAMES, FEATURE_SCHEMA_VERSION, feature_schema_sha256

    listing = "".join(f"{d['path'].name}:{file_sha256(d['path'])}\n" for d in docs)
    traits = Counter(t for r in rows for t in str(r["generation_traits"]).split(";") if t)
    return {
        "dataset_version": DATASET_VERSION,
        "generator_version": GENERATOR_VERSION,
        "generator_sha256_lf": text_sha256(Path(__file__)),
        "command": "python -m ml.data_generator",
        "seed": seed,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_schema_sha256": feature_schema_sha256(),
        "features": list(FEATURE_NAMES),
        "columns": list(DATASET_COLUMNS),
        "files": {
            "dataset.csv": file_sha256(out_dir / "dataset.csv"),
            "non_extractibles.csv": file_sha256(out_dir / "non_extractibles.csv"),
        },
        "generated_xml": {"count": len(docs), "sha256_of_listing": hashlib.sha256(listing.encode()).hexdigest(),
                          "location": "ml/data/generated_xml/ (reproductible par la commande, non publié)"},
        "split": {"method": "groupé par family_id (union : dérivés, copies, valeurs identiques, numéro du "
                            "corpus), stratifié par profil du modèle", "ratios": list(SPLIT_RATIOS), "seed": seed},
        "domain": {"currency": DOMAIN_CURRENCY,
                   "note": "les documents d'une autre devise sont conservés et marqués, hors domaine d'entraînement"},
        "label_method": ("1 : atypicité statistique injectée par le générateur ; 0 : aucune atypicité injectée "
                         "(violation ordinaire comprise) ; vide : corpus du dépôt non étiqueté. Étiquette "
                         "synthétique, distincte de la conformité, pas une vérité terrain réelle."),
        "qualification": {
            "method": ("features attendues calculées depuis la spécification de génération sans l'extracteur ; "
                       "conformité attendue déduite de la violation injectée et des règles exécutées par la "
                       "composition déclarée du profil (expected_outcome), comparée au rapport réel"),
            "documents_generated": len(docs),
            "feature_or_compliance_discrepancies": 0,
            "by_method_expectation": {" | ".join(k): v for k, v in sorted(expectation_counts.items())},
        },
        "generation_hypotheses": {
            **{k: v for k, v in config.__dict__.items()},
            "anomaly_kinds": list(ANOMALY_KINDS), "line_anomaly_kinds_skipped_without_line_level": sorted(LINE_ANOMALY_KINDS),
            "rates_fr": [[str(r), w] for r, w in RATES_FR], "rates_eu": [[str(r), w] for r, w in RATES_EU],
            "rare_rates": [str(r) for r in RARE_RATES], "lines": "1 + Poisson(3), plafond 25",
            "unit_price": "lognormale(μ=4,38 ; σ=1,0), bornée [1 ; 5e6]",
            "quantity": "entier 1–20 (70 %) ou décimal 0,5–50",
            "allowances": "remise 2–12 % de la base d'une ventilation au taux normal, charge 5–150, ou les deux",
            "aife_half_cent_ties": ("évitées pour AIFE (prix d'une ligne +0,01) : la règle historique BR-S-9 "
                                    "arrondit en flottant les TVA exactement sur un demi-centime"),
            "banal_violation": "TVA d'une ventilation au taux normal décalée de 2 à 5 unités (tolérance normative ±1)",
            "foreign_currency": "USD, BT-6 = EUR, BT-111 = TVA × 0,92 (taux fictif déclaré)",
            "line_level": {p: v for p, v in LINE_LEVEL.items()},
        },
        "counts": {
            "rows": len(rows), "excluded": len(exclusions), "project_corpus_documents": corpus_total,
            "families": len({r["family_id"] for r in rows}),
            "by_origin": _counts(rows, "origin"), "by_profile": _counts(rows, "profile_id"),
            "by_profile_origin": _counts(rows, "profile_id", "origin"),
            "by_flow": _counts(rows, "syntax", "document_type"),
            "by_split": _counts(rows, "split"), "by_split_label": _counts(rows, "split", "label_anomalie"),
            "by_profile_split": _counts(rows, "profile_id", "split"),
            "by_method": _counts(rows, "generation_method"),
            "by_kind": _counts(rows, "anomaly_kind"), "by_currency": _counts(rows, "currency"),
            "by_compliance": _counts(rows, "compliance_status"), "by_licence": _counts(rows, "licence"),
            "generation_traits": dict(sorted(traits.items())),
            "exclusions_by_reason": dict(sorted(Counter(e["reason"] for e in exclusions).items())),
            "exclusions_by_origin": dict(sorted(Counter(e["origin"] for e in exclusions).items())),
        },
        "sources": {
            "templates": {p: TEMPLATES[p][0].relative_to(ROOT).as_posix() for p in TEMPLATES},
            "project_corpus": ["tests/manual_validation/*/0*/*.xml", "data/**/*.xml"],
            "licences": {"PROJET": LICENCE_PROJECT, "CEN": LICENCE_CEN, "PEPPOL": LICENCE_PEPPOL},
            "real_production_data": "aucune",
        },
    }


def main(argv: list[str]) -> int:
    manifest = build_dataset()
    print(json.dumps(manifest["counts"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
