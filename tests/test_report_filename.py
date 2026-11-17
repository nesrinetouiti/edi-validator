# -*- coding: utf-8 -*-
"""R14 — nom du fichier de rapport.

Le rapport JSON est enregistré sous un nom construit à partir de l'identifiant
du document. Cet identifiant vient du XML : il ne doit jamais pouvoir faire
échouer l'écriture, tronquer le nom, ni placer le fichier hors du dossier de
sortie. Le rapport garde l'identifiant d'origine ; seul le nom du fichier est
assaini. Un identifiant ordinaire donne exactement le nom historique.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime as real_datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from pipeline import report_generator
from pipeline.report_generator import _build_filename, generate_report
from pipeline.validator import validate_document, validate_invoice

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INVOICE = PROJECT_ROOT / "data" / "a10_tests" / "valid" / "ubl_valid_01_standard.xml"
CREDIT_NOTE = PROJECT_ROOT / "tests" / "fixtures" / "creditnote" / "cn_en16931_valide.xml"
TIMESTAMP = r"\d{8}T\d{6}"
FORBIDDEN_IN_A_NAME = set('<>:"/\\|?*') | {chr(code) for code in range(32)} | {chr(127)}

# Identifiants qui mettaient l'enregistrement en défaut (ou le déviaient).
DANGEROUS_IDS = [
    "AV-<strong>Exemple</strong>",              # chevrons : écriture impossible sous Windows
    "AV:2026?1",                                # deux-points : nom tronqué (flux de données NTFS)
    'AV "2026" | 01 * x',                       # guillemets, barre, astérisque
    "x\\..\\..\\sonde",                         # séparateurs et « .. » : sortie du dossier
    "../../sonde",
    "..",
    ".",
    "CON",                                      # nom de périphérique réservé
    "NUL.txt",
    "AV-2026-0042. ",                           # point et espace finals
    "AV\t2026\n0042",                           # caractères de contrôle
    "A" * 400,                                  # identifiant très long
]


def _document(source: Path, identifier: str, tmp_path: Path) -> Path:
    """Copie du document dont le premier cbc:ID (numéro du document) est remplacé."""
    text = source.read_text(encoding="utf-8")
    match = re.search(r"<cbc:ID>[^<]*</cbc:ID>", text)
    assert match is not None
    path = tmp_path / "entree.xml"
    path.write_text(text[:match.start()] + f"<cbc:ID>{escape(identifier)}</cbc:ID>" + text[match.end():],
                    encoding="utf-8", newline="\n")
    return path


def _files_under(root: Path):
    return sorted(p for p in root.rglob("*") if p.is_file() and p.name != "entree.xml")


# ============================================================
# Nom historique conservé pour un identifiant ordinaire
# ============================================================

@pytest.mark.parametrize("identifier, expected", [
    ("FAC-2026-0042", "FAC-2026-0042"),
    ("AV-2026-0042", "AV-2026-0042"),
    ("FA/2026/01", "FA-2026-01"),               # règle historique : « / » devient « - »
    ("FA 2026 01", "FA_2026_01"),               # règle historique : espace devient « _ »
    ("Réf_é+1", "Réf_é+1"),
    (None, "INCONNU"),
    ("", "INCONNU"),
])
def test_ordinary_identifier_keeps_the_historical_name(identifier, expected):
    assert re.fullmatch(rf"rapport_{re.escape(expected)}_250_{TIMESTAMP}\.json", _build_filename(identifier, 250))
    assert re.fullmatch(rf"rapport_{re.escape(expected)}_251_{TIMESTAMP}\.json", _build_filename(identifier, 251))


# ============================================================
# Le nom est toujours un nom de fichier sûr
# ============================================================

@pytest.mark.parametrize("identifier", DANGEROUS_IDS + ["a\x00b", "a\x1fb", "a\x7fb", "COM1", "LPT9", "aux", "  "])
def test_the_name_is_always_a_safe_single_component(identifier):
    name = _build_filename(identifier, 251)
    assert name.startswith("rapport_") and re.search(rf"_251_{TIMESTAMP}\.json$", name)
    assert not set(name) & FORBIDDEN_IN_A_NAME, name
    assert os.path.basename(name) == name and name not in (".", "..")
    assert len(name) <= 200
    assert not name.endswith((".", " "))
    # Déterministe : le même identifiant donne le même nom (à l'horodatage près).
    assert re.sub(TIMESTAMP, "T", name) == re.sub(TIMESTAMP, "T", _build_filename(identifier, 251))


def test_long_identifiers_stay_distinct():
    first, second = _build_filename("A" * 400 + "1", 250), _build_filename("A" * 400 + "2", 250)
    assert re.sub(TIMESTAMP, "T", first) != re.sub(TIMESTAMP, "T", second)
    assert len(first) <= 200 and len(second) <= 200


# ============================================================
# Parcours réel : avoir EN 16931 et facture AIFE
# ============================================================

@pytest.mark.parametrize("identifier", DANGEROUS_IDS)
def test_credit_note_report_is_written_inside_the_output_folder(tmp_path, identifier):
    out = tmp_path / "a" / "b" / "rapports"
    out.mkdir(parents=True)
    report = validate_document(str(_document(CREDIT_NOTE, identifier, tmp_path)), output_dir=str(out)).report
    written = _files_under(tmp_path)
    assert len(written) == 1 and written[0].parent == out            # un seul fichier, dans le dossier de sortie
    assert Path(report["_filepath"]).resolve() == written[0].resolve()
    on_disk = json.loads(written[0].read_text(encoding="utf-8"))
    # L'identifiant du document est conservé tel que le moteur l'a lu.
    assert on_disk["facture_id"] == report["facture_id"] and on_disk["facture_id"] != "INCONNU"
    for mark in ("<", ">", ":", "?", '"', "|", "*", "\\", "/"):
        if mark in identifier:
            assert mark in on_disk["facture_id"], mark
    # L'avoir reste valide : son numéro n'est soumis à aucune règle de forme livrée.
    assert (on_disk["statut"], on_disk["code_statut"], on_disk["compliance_status"]) == ("ACCEPTEE", 250, "COMPLIANT")
    assert on_disk["erreurs"] == [] and "_filepath" not in on_disk


@pytest.mark.parametrize("identifier", DANGEROUS_IDS)
def test_aife_invoice_report_is_written_inside_the_output_folder(tmp_path, identifier):
    out = tmp_path / "a" / "b" / "rapports"
    out.mkdir(parents=True)
    report = validate_invoice(str(_document(INVOICE, identifier, tmp_path)), output_dir=str(out))
    written = _files_under(tmp_path)
    assert len(written) == 1 and written[0].parent == out
    assert Path(report["_filepath"]).resolve() == written[0].resolve()
    on_disk = json.loads(written[0].read_text(encoding="utf-8"))
    assert on_disk == {k: v for k, v in report.items() if k != "_filepath"}
    assert on_disk["facture_id"] == report["facture_id"]
    # Le parcours AIFE juge l'identifiant avec ses propres règles, inchangées.
    assert on_disk["code_statut"] in (250, 251) and on_disk["profil"] == "BASE"
    for entry in on_disk["erreurs"]:
        assert entry["code"] == "REJ_SEMAN" and "Traceback" not in entry["message"]


def test_safe_identifiers_give_the_same_reports_as_before(tmp_path):
    invoice = validate_invoice(str(INVOICE), output_dir=str(tmp_path / "f"))
    assert re.fullmatch(rf"rapport_{re.escape(invoice['facture_id'])}_250_{TIMESTAMP}\.json",
                        Path(invoice["_filepath"]).name)
    credit_note = validate_document(str(CREDIT_NOTE), output_dir=str(tmp_path / "a")).report
    assert re.fullmatch(rf"rapport_AV-2026-0042_250_{TIMESTAMP}\.json", Path(credit_note["_filepath"]).name)


# ============================================================
# Collisions : un rapport existant n'est jamais écrasé
# ============================================================

class _FrozenDatetime(real_datetime):
    @classmethod
    def now(cls, tz=None):
        return real_datetime(2026, 1, 2, 3, 4, 5)


def test_a_report_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(report_generator, "datetime", _FrozenDatetime)
    reports = [generate_report("AV-1", "UBL 2.1", output_dir=str(tmp_path)) for _ in range(3)]
    names = [Path(r["_filepath"]).name for r in reports]
    # Choix déterministe : le premier garde le nom historique, les suivants reçoivent un rang.
    assert names == ["rapport_AV-1_250_20260102T030405.json", "rapport_AV-1_250_20260102T030405_2.json",
                     "rapport_AV-1_250_20260102T030405_3.json"]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(names)
    first = tmp_path / names[0]
    marker = first.read_text(encoding="utf-8")
    first.write_text(marker + "\n", encoding="utf-8")                # contenu repérable
    generate_report("AV-1", "UBL 2.1", output_dir=str(tmp_path))
    assert first.read_text(encoding="utf-8") == marker + "\n"         # intact
    assert len(list(tmp_path.iterdir())) == 4


def test_identifiers_with_the_same_safe_name_do_not_collide(tmp_path, monkeypatch):
    monkeypatch.setattr(report_generator, "datetime", _FrozenDatetime)
    first = generate_report("A/B", "UBL 2.1", output_dir=str(tmp_path))
    second = generate_report("A-B", "UBL 2.1", output_dir=str(tmp_path))
    assert first["_filepath"] != second["_filepath"]
    assert json.loads(Path(first["_filepath"]).read_text(encoding="utf-8"))["facture_id"] == "A/B"
    assert json.loads(Path(second["_filepath"]).read_text(encoding="utf-8"))["facture_id"] == "A-B"
