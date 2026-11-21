"""Ensemble de confirmation v2 : évaluation finale du protocole v4, générée et figée avant toute sélection.

Indépendance déclarée par rapport au développement (et à la confirmation v1, déjà consultée) :

* **documents et familles** : tous nouveaux ; chaque document est sa propre famille (aucune variante,
  aucune paire document / anomalie dérivée d'une même base) ;
* **gabarits** : uniquement les gabarits réservés (`TEMPLATE_POOLS[...]["holdout"]`), jamais utilisés en
  développement ; ils ont servi au test du dataset et à la confirmation v1, sans qu'aucune décision ne
  dépende d'un résultat par gabarit. Les gabarits du dépôt écartés par la sonde du 21/11/2026 ne
  produisent pas des documents conformes aux features attendues et ne sont pas utilisables ;
* **mécanisme de génération des documents normaux** : lois propres à ce module, différentes de celles du
  développement — générateur pseudo-aléatoire distinct (`numpy` PCG64), nombre de lignes binomial
  négatif (surdispersé) au lieu de Poisson, prix unitaires log-logistiques (queue plus lourde) au lieu
  de log-normaux, quantités géométriques ou log-uniformes, multi-taux par groupes de taux tirés sans
  remise et parts de Dirichlet au lieu d'un tirage indépendant par ligne, exonération, remises et
  charges selon d'autres lois. Seuls les ordres de grandeur métier sont communs (médiane d'un prix
  unitaire, nombre moyen de lignes, tables de taux de chaque région) ;
* **anomalies** : mêmes définitions que les étiquettes du dataset (elles définissent la classe
  « anomalie ») — facteurs d'amplitude, listes de taux rares, nombre de lignes et facteurs de TVA
  identiques —, appliquées à ces bases indépendantes ; aucune anomalie n'est rendue plus facile.

Le rendu XML, le pipeline réel et la qualification indépendante (features et conformité attendues
calculées depuis la spécification) sont ceux du dataset : ils font partie du système évalué.

Commande : `python -m ml.confirmation_generator` (depuis la racine).
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import sys
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Optional

import numpy as np

from ml import data_generator as g
from ml.data_generator import CENT, AllowanceCharge, Line, Spec, q2

VERSION = "edi-confirmation-v2"
SEED = 20261123
OUT_DIR = g.DATA_DIR / "confirmation_v2"
FIRST_INDEX = 60000
N_NORMAL_PER_PROFILE = 350
PER_KIND_PER_PROFILE = 10
N_BANAL_PER_PROFILE = 10
LAWS = {
    "lines": "1 + binomiale négative (r = 2, p = 0,4 ; moyenne 3), plafonnée à 30",
    "unit_price": "log-logistique (médiane 80, forme 1,8), bornée à [0,5 ; 2 000 000]",
    "quantity": "60 % entier 1 + géométrique (p = 0,15) plafonné à 50 ; 40 % décimal log-uniforme [0,25 ; 60]",
    "rate_groups": "1, 2 ou 3 groupes de taux (0,72 / 0,22 / 0,06), taux tirés sans remise selon les poids "
                   "du profil, lignes réparties par parts de Dirichlet(1)",
    "exemption": "5 % des documents : 1 à 3 lignes exonérées (catégorie E, taux 0)",
    "allowances": "12 % des documents à niveau ligne : remise de 1 à 15 % d'une ventilation au taux normal, "
                  "charge log-uniforme de 5 à 300, ou les deux",
    "anomalies": "définitions du dataset : montants × U(300, 3000) ; taux rare de la région ; 120 à 220 lignes "
                 "au prix réduit d'un facteur 0,15 ; TVA totale × U(0,2 ; 0,45) ou U(1,8 ; 3,0) ; combinée",
    "banal_violations": "TVA d'une ventilation décalée de 2 à 5 unités (étiquette 0, comme dans le dataset)",
}


def _price(rng: np.random.Generator, scale: float = 1.0) -> Decimal:
    u = float(rng.uniform(1e-9, 1 - 1e-9))
    value = 80.0 * (u / (1 - u)) ** (1 / 1.8) * scale
    return max(CENT, q2(Decimal(str(min(max(value, 0.5), 2_000_000.0)))))


def _quantity(rng: np.random.Generator) -> Decimal:
    if rng.random() < 0.6:
        return Decimal(int(min(rng.geometric(0.15), 50)))  # 1 + nombre d'échecs
    return max(CENT, q2(Decimal(str(float(np.exp(rng.uniform(np.log(0.25), np.log(60))))))))


def _rates(rng: np.random.Generator, profile_id: str, k: int) -> list:
    table = g.PROFILE_RATES[profile_id]
    values = [v for v, _w in table]
    weights = np.array([w for _v, w in table], dtype=float)
    chosen = rng.choice(len(values), size=min(k, len(values)), replace=False, p=weights / weights.sum())
    return [values[i] for i in chosen]


def normal_spec(rng: np.random.Generator, profile_id: str, index: int, template: str) -> Spec:
    n_lines = int(min(1 + rng.negative_binomial(2, 0.4), 30))
    k = int(rng.choice([1, 2, 3], p=[0.72, 0.22, 0.06]))
    rates = _rates(rng, profile_id, min(k, n_lines))
    shares = rng.dirichlet(np.ones(len(rates)))
    groups = list(range(len(rates))) + list(rng.choice(len(rates), size=n_lines - len(rates), p=shares))
    lines = [Line(_quantity(rng), _price(rng), rates[group], "S") for group in groups]
    if rng.random() < 0.05:
        lines += [Line(_quantity(rng), _price(rng), Decimal("0"), "E") for _ in range(int(rng.integers(1, 4)))]
    month, day = int(rng.integers(1, 13)), int(rng.integers(1, 29))
    spec = Spec(profile_id, f"CF2-{g.TEMPLATES[profile_id][3]}-{index:05d}", f"2025-{month:02d}-{day:02d}",
                g.DOMAIN_CURRENCY, lines, template=template, subset="confirmation")
    if g.LINE_LEVEL[profile_id] and rng.random() < 0.12:
        standard_rates = sorted({l.rate for l in lines if l.category == "S"})
        rate = standard_rates[int(rng.integers(len(standard_rates)))]
        base = sum((l.amount for l in lines if l.category == "S" and l.rate == rate), Decimal("0"))
        shape = ("REMISE", "CHARGE", "LES_DEUX")[int(rng.integers(3))]
        items = []
        if shape in ("REMISE", "LES_DEUX"):
            items.append(AllowanceCharge(False, max(CENT, q2(base * Decimal(str(float(rng.uniform(0.01, 0.15)))))),
                                         "S", rate))
        if shape in ("CHARGE", "LES_DEUX"):
            items.append(AllowanceCharge(True, q2(Decimal(str(float(np.exp(rng.uniform(np.log(5), np.log(300))))))),
                                         "S", rate))
        spec.allowances = items
    return spec


def anomaly_spec(rng: np.random.Generator, base: Spec, kind: str) -> Spec:
    """Opérateurs des définitions d'anomalies du dataset, appliqués à une base indépendante."""
    from copy import deepcopy
    from dataclasses import replace

    spec = deepcopy(base)
    spec.number = base.number + "-A"
    if kind in ("MONTANTS_EXTREMES_COHERENTS", "COMBINEE_EXTREME_ET_TVA"):
        factor = Decimal(str(round(float(rng.uniform(300, 3000)), 0)))
        spec.lines = [Line(l.quantity, q2(l.price * factor), l.rate, l.category) for l in spec.lines]
        spec.allowances = [replace(a, amount=q2(a.amount * factor)) for a in spec.allowances]
    if kind == "TAUX_RARE_COHERENT":
        rare = g.RARE_RATES[g.PROFILE_REGION[spec.profile_id]]
        rate = rare[int(rng.integers(len(rare)))]
        spec.lines = [Line(l.quantity, l.price, rate if l.category == "S" else l.rate, l.category) for l in spec.lines]
        spec.allowances = [replace(a, rate=rate) for a in spec.allowances]
    if kind == "LIGNES_TRES_NOMBREUSES":
        rate = next(l.rate for l in spec.lines if l.category == "S")
        spec.lines = [Line(_quantity(rng), _price(rng, 0.15), rate, "S") for _ in range(int(rng.integers(120, 221)))]
        spec.allowances = []
    if kind in ("TVA_INCOHERENTE", "COMBINEE_EXTREME_ET_TVA"):
        low, high = float(rng.uniform(0.2, 0.45)), float(rng.uniform(1.8, 3.0))
        spec.tax_factor = Decimal(str(round(low if rng.random() < 0.5 else high, 3)))
    spec.meta = {"anomaly_kind": kind}
    return spec


def _development_vectors() -> set:
    rows = g.load_dataset_rows(g.DATA_DIR / "dataset.csv")
    return {_vector(r) for r in rows if r["split"] in ("train", "validation")}


def plan(seed: int = SEED, n_normal: int = N_NORMAL_PER_PROFILE, per_kind: int = PER_KIND_PER_PROFILE,
         n_banal: int = N_BANAL_PER_PROFILE, dev_vectors: Optional[set] = None) -> list[dict]:
    """Règle de rejet déclarée avant toute mesure : un document dont le vecteur attendu existe déjà en
    développement (coïncidence d'arrondi au centime) est remplacé par un nouveau tirage ; le nombre de rejets
    est consigné."""
    rng = np.random.Generator(np.random.PCG64(seed))
    dev_vectors = _development_vectors() if dev_vectors is None else dev_vectors
    docs, rejected = [], 0
    for profile_id in g.TEMPLATES:
        templates = g.TEMPLATE_POOLS[profile_id]["holdout"]
        index = FIRST_INDEX

        def draw(make):
            nonlocal index, rejected
            while True:
                base = normal_spec(rng, profile_id, index, templates[int(rng.integers(len(templates)))])
                index += 1
                spec = make(base)
                if profile_id == "AIFE_BASE_UBL_INVOICE":
                    g.avoid_half_cent_ties(spec)
                if _vector(g.expected_features(spec)) not in dev_vectors:
                    return spec
                rejected += 1

        for _ in range(n_normal):
            spec = draw(lambda base: base)
            docs.append(g._doc(spec, f"F-{spec.number}", "NORMAL", 0))
        kinds = [k for k in g.ANOMALY_KINDS if g.LINE_LEVEL[profile_id] or k not in g.LINE_ANOMALY_KINDS]
        for kind in kinds:
            for _ in range(per_kind):
                spec = draw(lambda base: anomaly_spec(rng, base, kind))
                docs.append(g._doc(spec, f"F-{spec.number}", "ANOMALIE_INJECTEE", 1, kind,
                                   "BR-CO-14" if "TVA" in kind else ""))
        for _ in range(n_banal):
            spec = draw(lambda base: g.banal_violation_spec(random.Random(int(rng.integers(2 ** 31))), base))
            docs.append(g._doc(spec, f"F-{spec.number}", "VIOLATION_INJECTEE", 0, g.BANAL_VIOLATION,
                               "BR-CO-17;BR-S-09"))
    for doc in docs:
        doc["rejected_before"] = rejected
    return docs


def _vector(row) -> tuple:
    return tuple(str(row[n]) for n in ("total_ht", "total_tva", "taux_tva", "ratio_tva_ht", "nb_lignes"))


def build(seed: int = SEED, out_dir: Path = OUT_DIR, report_dir: Optional[Path] = None, **sizes) -> dict:
    report_dir = Path(report_dir or tempfile.mkdtemp(prefix="edi_confirmation_v2_"))
    docs = plan(seed, **sizes)
    xml_dir = out_dir / "generated_xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    for child in xml_dir.glob("*.xml"):
        child.unlink()
    for doc in docs:
        spec = doc["spec"]
        doc["path"] = xml_dir / f"{spec.profile_id}__{spec.number}.xml"
        if doc["path"].exists():
            raise ValueError(f"DOCUMENT_ID_COLLISION: {doc['path'].name}")
        doc["path"].write_bytes(g.render(spec))
    rows, exclusions, qualification = [], [], []
    for doc in docs:
        spec = doc["spec"]
        report, record, reason = g.evaluate_document(doc["path"], g._context(spec.profile_id), report_dir)
        if record is None:
            exclusions.append({"doc_id": doc["path"].stem, "origin": "SYNTHETIQUE_GENERE",
                               "generation_method": doc["method"], "profile_id": spec.profile_id, "reason": reason,
                               "processing_status": report.get("processing_status"),
                               "xsd_status": report.get("xsd_status")})
            qualification.append(f"{doc['path'].stem}: document généré non extractible ({reason})")
            continue
        qualification += g.qualify_generated(doc, report, record)
        status, _rules = g.expected_outcome(spec, doc["method"], doc["kind"])
        row = g._row(doc["path"].stem, doc["family_id"], "SYNTHETIQUE_GENERE", doc["method"], spec.profile_id, report,
                     record, label=doc["label"], kind=doc["kind"], traits=spec.traits(), violation=doc["violation"],
                     expected=status, template=spec.template, subset="confirmation")
        row["split"] = "confirmation"
        rows.append(row)
    if qualification:
        raise ValueError(f"CONFIRMATION_INVALID ({len(qualification)}): " + " | ".join(qualification[:8]))
    dataset = g.load_dataset_rows(g.DATA_DIR / "dataset.csv")
    previous = g.load_dataset_rows(g.CONFIRMATION_DIR / "confirmation.csv")
    others = dataset + previous
    shared_sha = {r["source_document_sha256"] for r in rows} & {r["source_document_sha256"] for r in others}
    shared_families = {r["family_id"] for r in rows} & {r["family_id"] for r in others}
    dev_vectors = {_vector(r) for r in dataset if r["split"] in ("train", "validation")}
    shared_vectors = [r["doc_id"] for r in rows if _vector(r) in dev_vectors]
    dev_templates = {r["template_id"] for r in dataset if r["split"] in ("train", "validation") and r["template_id"]}
    if shared_sha or shared_families or shared_vectors or {r["template_id"] for r in rows} & dev_templates:
        raise ValueError("CONFIRMATION_NOT_INDEPENDENT")
    g._write_csv(out_dir / "confirmation.csv", rows, g.DATASET_COLUMNS)
    g._write_csv(out_dir / "non_extractibles.csv", exclusions, g.EXCLUSION_COLUMNS)
    listing = "".join(f"{d['path'].name}:{g.file_sha256(d['path'])}\n" for d in docs)
    manifest = {
        "version": VERSION, "generator_sha256_lf": g.text_sha256(Path(__file__)),
        "rendering_and_qualification_sha256_lf": g.text_sha256(Path(g.__file__)), "seed": seed,
        "command": "python -m ml.confirmation_generator",
        "purpose": ("évaluation finale du protocole v4, générée et figée avant la sélection ; lue une seule fois, "
                    "après figement du modèle, des transformations et du seuil"),
        "independence": {
            "documents_shared_with_dataset_or_confirmation_v1": 0, "families_shared_with_dataset_or_confirmation_v1": 0,
            "feature_vectors_shared_with_development": 0, "templates_shared_with_development": 0,
            "families": "un document par famille ; aucune variante ni paire base / anomalie",
            "templates": "gabarits réservés, jamais vus en développement (déjà utilisés par des évaluations consultées)",
            "generation_mechanism": "lois des documents normaux propres à ce module (voir laws) ; définitions des "
                                    "anomalies communes au dataset",
        },
        "laws": LAWS,
        "files": {"confirmation.csv": g.file_sha256(out_dir / "confirmation.csv"),
                  "non_extractibles.csv": g.file_sha256(out_dir / "non_extractibles.csv")},
        "generated_xml": {"count": len(docs), "sha256_of_listing": hashlib.sha256(listing.encode()).hexdigest()},
        "counts": {"rows": len(rows), "excluded": len(exclusions),
                   "by_profile": g._counts(rows, "profile_id"), "by_label": g._counts(rows, "label_anomalie"),
                   "by_kind": g._counts(rows, "anomaly_kind"), "families": len({r["family_id"] for r in rows})},
        "qualification": {"documents_generated": len(docs), "feature_or_compliance_discrepancies": 0,
                          "rejected_identical_to_development": docs[-1]["rejected_before"] if docs else 0},
    }
    (out_dir / "confirmation_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                        encoding="utf-8", newline="\n")
    shutil.rmtree(report_dir, ignore_errors=True)
    return manifest


def main(argv: list[str]) -> int:
    manifest = build()
    print(json.dumps(manifest["counts"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
