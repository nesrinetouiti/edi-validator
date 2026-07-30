# tests/test_main_cli.py
# Tests de bout en bout de la CLI (main.py) via un vrai sous-processus.
# Utilise sys.executable pour rester indépendant de la commande système
# "python3" (portable sur toute plateforme, y compris Windows).

import os
import re
import sys
import subprocess

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_PY = os.path.join(PROJECT_ROOT, "main.py")


def _run_cli(*args, timeout=30):
    """Exécute main.py dans un sous-processus réel et retourne le résultat complet."""
    return subprocess.run(
        [sys.executable, MAIN_PY, *args],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _assert_no_raw_traceback(result):
    """Le contrat CLI n'autorise aucun traceback Python brut affiché à l'utilisateur."""
    assert "Traceback (most recent call last)" not in result.stdout
    assert "Traceback (most recent call last)" not in result.stderr


def _extract_report_path(stdout):
    """Extrait le chemin du rapport JSON depuis la sortie standard de la CLI."""
    m = re.search(r"Rapport JSON sauvegardé\s*:\s*(.+)", stdout)
    return m.group(1).strip() if m else None


# ============================================================
# CAS 1 : Lancement sans argument
# ============================================================

def test_cli_sans_argument():
    """Sans argument, la CLI doit afficher l'usage et sortir avec un code non nul."""
    result = _run_cli()
    assert result.returncode == 1
    assert "Usage" in result.stdout
    _assert_no_raw_traceback(result)


# ============================================================
# CAS 2 : Fichier valide
# ============================================================

def test_cli_fichier_valide():
    """Une facture valide doit afficher le statut ACCEPTEE et générer réellement le rapport."""
    result = _run_cli("data/valid/ubl_valide_complet.xml")
    assert result.returncode == 0
    assert "ACCEPTEE" in result.stdout
    assert "code 250" in result.stdout
    _assert_no_raw_traceback(result)

    chemin_rapport = _extract_report_path(result.stdout)
    assert chemin_rapport is not None, "Chemin du rapport absent de la sortie CLI."
    assert os.path.exists(chemin_rapport), "Le rapport JSON annoncé n'a pas été réellement créé."


# ============================================================
# CAS 3 : Fichier introuvable
# ============================================================

def test_cli_fichier_introuvable():
    """Un fichier introuvable doit produire un rapport REJETEE contrôlé, jamais un crash."""
    result = _run_cli("fichier_qui_nexiste_vraiment_pas.xml")
    assert result.returncode == 0
    assert "REJETEE" in result.stdout
    assert "IRR_EMPTY_FILE" in result.stdout
    _assert_no_raw_traceback(result)


# ============================================================
# CAS 4 : XML malformé
# ============================================================

def test_cli_xml_malforme(tmp_path):
    """Un XML mal formé doit produire un rapport REJETEE contrôlé, jamais un crash."""
    chemin = tmp_path / "malforme.xml"
    chemin.write_text('<Invoice><cbc:ID>FAC-1</cbc:ID>', encoding="utf-8")  # balise non fermée
    result = _run_cli(str(chemin))
    assert result.returncode == 0
    assert "REJETEE" in result.stdout
    _assert_no_raw_traceback(result)


# ============================================================
# CAS 5 : Erreur XSD
# ============================================================

def test_cli_erreur_xsd():
    """Une erreur XSD doit produire un rapport REJETEE contrôlé avec IRR_SYNTAX, rapport généré."""
    result = _run_cli("data/invalid/erreur_xsd.xml")
    assert result.returncode == 0
    assert "REJETEE" in result.stdout
    assert "IRR_SYNTAX" in result.stdout
    _assert_no_raw_traceback(result)

    chemin_rapport = _extract_report_path(result.stdout)
    assert chemin_rapport is not None
    assert os.path.exists(chemin_rapport)


# ============================================================
# CAS 6 : Document contenant un DOCTYPE
# ============================================================
# Preuve en conditions réelles (sous-processus complet) que la correction
# n°1 est effective : plus aucun traceback brut sur ce type de document.

def test_cli_document_avec_doctype(tmp_path):
    """Un document contenant un DOCTYPE doit être rejeté proprement (IRR_XML_MALFORMED)."""
    contenu = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE Invoice [\n'
        '  <!ENTITY xxe SYSTEM "file:///etc/passwd">\n'
        ']>\n'
        '<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"\n'
        ' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">\n'
        ' <cbc:CustomizationID>&xxe;</cbc:CustomizationID>\n'
        '</Invoice>\n'
    )
    chemin = tmp_path / "avec_doctype.xml"
    chemin.write_text(contenu, encoding="utf-8")

    result = _run_cli(str(chemin))
    assert result.returncode == 0
    assert "REJETEE" in result.stdout
    assert "IRR_XML_MALFORMED" in result.stdout
    assert "DOCTYPE" in result.stdout
    _assert_no_raw_traceback(result)


# ============================================================
# CAS 7 : Portabilité Windows — sortie CLI encodable en CP1252
# ============================================================
# Reproduit le défaut latent découvert sous Windows (UnicodeEncodeError
# sur le caractère → dans main.py) de façon portable, y compris sur un
# système Linux dont l'encodage par défaut est UTF-8 : on force
# explicitement PYTHONIOENCODING=cp1252 dans l'environnement du
# sous-processus, indépendamment de la plateforme hôte.

def test_cli_sortie_encodable_cp1252_fichier_introuvable():
    """
    La sortie de la CLI doit rester intégralement encodable en CP1252
    (aucun caractère hors de ce jeu, comme l'ancien → désormais remplacé
    par ->), même lorsque l'interpréteur est forcé sur cet encodage.
    """
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "cp1252"

    result = subprocess.run(
        [sys.executable, MAIN_PY, "fichier_qui_nexiste_vraiment_pas.xml"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="cp1252",
        errors="strict",
        env=env,
        timeout=30,
    )

    assert result.returncode == 0
    assert "REJETEE" in result.stdout
    assert "IRR_EMPTY_FILE" in result.stdout
    assert "->" in result.stdout
    assert "UnicodeEncodeError" not in result.stderr
    assert "Traceback" not in result.stderr
    assert "Traceback" not in result.stdout
