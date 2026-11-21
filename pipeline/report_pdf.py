"""R22 — rapport PDF dérivé exclusivement du rapport JSON canonique.

`generate_pdf_report` lit un rapport déjà produit par l'orchestrateur et le met
en page avec ReportLab. Il ne valide pas le document, n'exécute aucune règle,
ne recalcule ni conformité, ni consolidation, ni correction : chaque valeur
affichée provient d'une clé du rapport, et une clé absente n'est pas inventée.
Le PDF n'a pas valeur de certification officielle et le dit.

Écriture atomique : fichier temporaire dans le dossier cible puis `os.replace`.
Sortie déterministe à données constantes (mode `invariant` de ReportLab).
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

PDF_TITLE = "Rapport de validation EDI"
NOT_OFFICIAL_NOTICE = (
    "Document généré automatiquement à partir du rapport de validation JSON. "
    "Il restitue les contrôles réellement exécutés et n'a pas valeur de certification officielle."
)
ABSENT = "non renseigné"
REQUIRED_KEYS = ("facture_id", "date_validation", "statut", "code_statut", "erreurs")

# Polices TrueType du système utilisées si présentes (aucune police n'est
# redistribuée par le projet). À défaut : Helvetica, limitée au jeu Windows-1252.
_FONT_CANDIDATES = (
    ("EdiSans", "EdiSans-Bold", Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
     Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arialbd.ttf"),
    ("EdiSans", "EdiSans-Bold", Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
     Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
)


class PdfReportError(ValueError):
    """Erreur contrôlée de génération du PDF (`code` stable, aucune donnée du rapport)."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        self.code = code
        super().__init__(code if detail is None else f"{code} ({detail})")


def _register_fonts() -> tuple[str, str, bool]:
    """Police régulière, police grasse, et indicateur Unicode étendu."""
    for regular, bold, regular_path, bold_path in _FONT_CANDIDATES:
        if regular_path.is_file() and bold_path.is_file():
            try:
                if regular not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(regular, str(regular_path)))
                    pdfmetrics.registerFont(TTFont(bold, str(bold_path)))
                return regular, bold, True
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold", False


def _encodable(text: str, unicode_font: bool) -> str:
    if unicode_font:
        return text
    return text.encode("cp1252", errors="replace").decode("cp1252")


def report_reference(report: Mapping[str, Any]) -> str:
    """Empreinte SHA-256 du rapport canonique (hors `_filepath`, propre à la mémoire)."""
    public = {k: v for k, v in report.items() if k != "_filepath"}
    canonical = json.dumps(public, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate(report: Any) -> None:
    if not isinstance(report, Mapping):
        raise PdfReportError("PDF_REPORT_INVALID", "dictionnaire attendu")
    missing = [k for k in REQUIRED_KEYS if k not in report]
    if missing:
        raise PdfReportError("PDF_REPORT_INCOMPLETE", missing[0])
    if not isinstance(report["erreurs"], list):
        raise PdfReportError("PDF_REPORT_INVALID", "erreurs")


def _text(value: Any) -> str:
    if value is None:
        return ABSENT
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, (list, tuple)):
        return ", ".join(_text(v) for v in value) if value else "aucun"
    if isinstance(value, Mapping):
        return "; ".join(f"{k} : {_text(v)}" for k, v in value.items()) if value else "aucun"
    return str(value)


class _Builder:
    def __init__(self, unicode_font: bool, regular: str, bold: str) -> None:
        base = getSampleStyleSheet()
        self.unicode_font = unicode_font
        self.body = ParagraphStyle("body", parent=base["BodyText"], fontName=regular, fontSize=9,
                                   leading=11.5, alignment=TA_LEFT, splitLongWords=1)
        self.small = ParagraphStyle("small", parent=self.body, fontSize=8, leading=10)
        self.title = ParagraphStyle("title", parent=base["Title"], fontName=bold, fontSize=16, leading=20)
        self.h2 = ParagraphStyle("h2", parent=base["Heading2"], fontName=bold, fontSize=12, leading=15,
                                 spaceBefore=8, spaceAfter=4)
        self.code = ParagraphStyle("code", parent=self.small, fontName="Courier", fontSize=7.5, leading=9)
        self.bold = bold
        self.story: list = []

    def p(self, text: Any, style: Optional[ParagraphStyle] = None) -> Paragraph:
        return Paragraph(escape(_encodable(_text(text), self.unicode_font)), style or self.body)

    def heading(self, text: str) -> None:
        self.story.append(Paragraph(escape(text), self.h2))

    def para(self, text: Any, style: Optional[ParagraphStyle] = None) -> None:
        self.story.append(self.p(text, style))

    def table(self, rows: Iterable[tuple[str, Any]]) -> None:
        data = [[self.p(label, self.small), self.p(value)] for label, value in rows]
        if not data:
            return
        table = Table(data, colWidths=[48 * mm, 122 * mm], hAlign="LEFT")
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
        ]))
        self.story.append(table)
        self.story.append(Spacer(1, 3 * mm))

    def preformatted(self, text: str) -> None:
        # Repli des lignes longues : la largeur utile (180 mm) tient environ 110 caractères
        # Courier 7,5 pt ; aucune ligne ne déborde de la marge.
        self.story.append(Preformatted(_encodable(text, self.unicode_font), self.code,
                                       maxLineLength=105, newLineChars="    "))


def _optional_rows(entry: Mapping[str, Any], keys: Iterable[tuple[str, str]]) -> list[tuple[str, Any]]:
    return [(label, entry[key]) for key, label in keys if key in entry and entry[key] is not None]


_ERROR_KEYS = (
    ("code", "Code"), ("regle", "Règle"), ("niveau", "Niveau"), ("chemin", "Chemin"),
    ("ligne", "Ligne"), ("colonne", "Colonne"), ("occurrences", "Occurrences"),
    ("message", "Message"), ("recommandation", "Recommandation"),
    ("categorie_xsd", "Catégorie XSD"), ("zone_metier", "Zone métier"),
    ("confiance_recommandation", "Confiance"), ("chemins_concernes", "Chemins concernés"),
)
_DETAIL_KEYS = (
    ("chemin", "Chemin"), ("ligne", "Ligne"), ("colonne", "Colonne"), ("message_detail", "Détail"),
    ("balise_trouvee", "Balise trouvée"), ("balise_attendue", "Balise attendue"),
)
_PROPOSAL_KEYS = (
    ("id", "Identifiant"), ("type", "Type"), ("confiance", "Confiance"), ("message", "Message"),
    ("chemin", "Chemin"), ("balise_trouvee", "Balise trouvée"), ("balise_attendue", "Balise attendue"),
    ("destructive", "Destructive"), ("auto_applicable", "Applicable automatiquement"),
)
_APPLIED_KEYS = (
    ("id", "Identifiant"), ("type", "Type"), ("confiance", "Confiance"), ("date_correction", "Date"),
    ("balise_cible", "Balise cible"), ("fichier_original", "Fichier original"),
    ("fichier_corrige", "Fichier corrigé"), ("source_sha256", "Empreinte source"),
    ("output_sha256", "Empreinte du candidat"), ("revalidation_report_ref", "Rapport de revalidation"),
    ("revalidation_status", "Statut de revalidation"),
)


def _build_story(report: Mapping[str, Any], b: _Builder) -> None:
    b.story.append(Paragraph(escape(PDF_TITLE), b.title))
    b.para(NOT_OFFICIAL_NOTICE, b.small)
    b.story.append(Spacer(1, 3 * mm))

    b.heading("Identification du document")
    b.table([
        ("Identifiant", report.get("facture_id")),
        ("Date de validation", report.get("date_validation")),
        ("Type de document", report.get("document_type")),
        ("Format détecté", report.get("format_detecte")),
        *_optional_rows(report, (("profile_id", "Profil"), ("syntax", "Syntaxe"),
                                 ("syntax_version", "Version de syntaxe"),
                                 ("profile_status", "Statut du profil"),
                                 ("container_format", "Conteneur"))),
        ("Libellé de profil (historique)", report.get("profil")),
    ])

    b.heading("Résultat")
    b.table([
        ("Statut", report.get("statut")),
        ("Code", report.get("code_statut")),
        *_optional_rows(report, (("compliance_status", "Conformité"),
                                 ("processing_status", "Traitement"),
                                 ("validation_level", "Niveau atteint"),
                                 ("max_validation_level", "Niveau maximal du profil"))),
        ("Nombre d'erreurs", report.get("nb_erreurs")),
    ])

    b.heading("Preuve XSD")
    b.table([
        ("Schéma exécuté", report.get("xsd_used")),
        *_optional_rows(report, (("xsd_status", "Résultat XSD"),)),
        ("Sources de validation", report.get("sources_validation")),
    ])

    b.heading("Règles métier évaluées")
    rows = [("Rulesets exécutés", report.get("ruleset_used", ABSENT))]
    scope = report.get("portee_validation")
    if isinstance(scope, Mapping):
        rows += _optional_rows(scope, (("referentiel", "Référentiel"), ("couverture", "Couverture"),
                                       ("regles_appelees", "Règles appelées"),
                                       ("regles_evaluees", "Règles évaluées"),
                                       ("regles_non_evaluees", "Règles non évaluées"),
                                       ("regles_en_violation", "Règles en violation"),
                                       ("mention", "Portée")))
    b.table(rows)

    cascade = report.get("cascade_xsd")
    if isinstance(cascade, Mapping):
        b.heading("Structure générale")
        b.para(cascade.get("message"))

    b.heading("Erreurs")
    errors = report.get("erreurs") or []
    if not errors:
        b.para("Aucune erreur dans le rapport.")
    for index, entry in enumerate(errors, start=1):
        if not isinstance(entry, Mapping):
            raise PdfReportError("PDF_REPORT_INVALID", "erreur")
        b.para(f"Erreur {index}", b.small)
        b.table(_optional_rows(entry, _ERROR_KEYS))
        for detail in entry.get("details") or []:
            b.table(_optional_rows(detail, _DETAIL_KEYS))
        if entry.get("extrait_xml"):
            b.preformatted(str(entry["extrait_xml"]))

    non_evaluated = scope.get("detail_non_evaluees") if isinstance(scope, Mapping) else None
    b.heading("Exigences non évaluées")
    if non_evaluated:
        b.table([(item.get("regle"), f"{item.get('statut')} — {item.get('explication')}")
                 for item in non_evaluated if isinstance(item, Mapping)])
    else:
        b.para("Aucune règle non évaluée n'est déclarée dans le rapport."
               if isinstance(scope, Mapping) else
               "Le rapport ne déclare pas de portée de validation.")

    proposals = report.get("corrections_proposees")
    applied = report.get("corrections_appliquees")
    if proposals is not None or applied is not None or "xml_corrige_disponible" in report:
        b.heading("Correction assistée")
        b.table(_optional_rows(report, (("xml_corrige_disponible", "XML corrigé disponible"),
                                        ("fichier_corrige", "Fichier corrigé"),
                                        ("correction_run_id", "Exécution de correction"),
                                        ("original_sha256", "Empreinte de l'original"),
                                        ("corrected_sha256", "Empreinte du candidat"),
                                        ("revalidation_report_ref", "Rapport de revalidation"))))
        for proposal in proposals or []:
            b.table(_optional_rows(proposal, _PROPOSAL_KEYS))
            if proposal.get("extrait_xml"):
                b.preformatted(str(proposal["extrait_xml"]))
                if proposal.get("note"):
                    b.para(proposal["note"], b.small)
        for item in applied or []:
            b.table(_optional_rows(item, _APPLIED_KEYS))

    b.heading("Analyse statistique (indicative)")
    ai = report.get("analyse_ia")
    if isinstance(ai, Mapping):
        b.table([(str(k), v) for k, v in ai.items() if not isinstance(v, (list, Mapping))])
        for item in ai.get("features") or []:
            if isinstance(item, Mapping):
                b.table([(str(k), v) for k, v in item.items()])
    else:
        b.table([("Score d'anomalie", report.get("score_anomalie")),
                 ("Interprétation", report.get("interpretation_anomalie"))])
    b.para("Le signal statistique est indicatif ; il ne modifie ni la conformité ni le code du rapport.",
           b.small)

    b.heading("Référence du rapport")
    b.table([("Empreinte SHA-256 du rapport JSON", report_reference(report))])


def generate_pdf_report(report: Mapping[str, Any], output_path: Path) -> Path:
    """Écrit le PDF du rapport `report` à `output_path` et retourne ce chemin."""
    _validate(report)
    output_path = Path(output_path)
    regular, bold, unicode_font = _register_fonts()
    builder = _Builder(unicode_font, regular, bold)
    _build_story(report, builder)

    def _footer(canvas, doc) -> None:  # numéro de page, sans donnée métier
        canvas.saveState()
        canvas.setFont(regular, 7.5)
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
        canvas.drawString(15 * mm, 10 * mm, _encodable(PDF_TITLE + " — document non officiel", unicode_font))
        canvas.restoreState()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pdf_", suffix=".tmp", dir=str(output_path.parent))
    os.close(fd)
    try:
        doc = SimpleDocTemplate(
            tmp_name, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
            bottomMargin=18 * mm, title=PDF_TITLE, author="EDI Validator", invariant=1,
        )
        doc.build(builder.story, onFirstPage=_footer, onLaterPages=_footer)
        os.replace(tmp_name, output_path)
    except PdfReportError:
        _remove_quietly(tmp_name)
        raise
    except Exception as exc:
        _remove_quietly(tmp_name)
        raise PdfReportError("PDF_GENERATION_FAILED", type(exc).__name__) from exc
    return output_path


def _remove_quietly(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
