"""R22 — rapport PDF dérivé exclusivement du rapport JSON canonique.

`generate_pdf_report` lit un rapport déjà produit par l'orchestrateur et le met
en page avec ReportLab. Il ne valide pas le document, n'exécute aucune règle,
ne recalcule ni conformité, ni consolidation, ni correction : chaque valeur
affichée provient d'une clé du rapport, et une clé absente n'est pas inventée.
Les codes techniques restent affichés ; un libellé français les accompagne
sans en changer le sens. Le PDF n'a pas valeur de certification officielle et
le dit.

Présentation : fond blanc, titres bleu marine, texte gris foncé, fonds gris très
clair pour les en-têtes de tableaux et les extraits XML ; les états sont
toujours écrits en toutes lettres (lisibles en noir et blanc). En-tête et pied
de page sur chaque page, pagination « Page n / N », en-têtes de tableaux
répétés, titres jamais isolés en bas de page, extraits XML repliés sans
débordement.

Écriture atomique : fichier temporaire dans le dossier cible puis `os.replace`.
Sortie déterministe à données constantes (mode `invariant` de ReportLab).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PDF_TITLE = "Rapport de validation EDI"
BRAND = "EDI Validator"
NOT_OFFICIAL_NOTICE = (
    "Document généré automatiquement à partir du rapport de validation JSON. "
    "Il restitue les contrôles réellement exécutés et n'a pas valeur de certification officielle."
)
FOOTER_NOTICE = "Document non officiel — généré à partir du rapport de validation JSON"
ABSENT = "non renseigné"
REQUIRED_KEYS = ("facture_id", "date_validation", "statut", "code_statut", "erreurs")

# Palette sobre (texte toujours doublé d'un libellé ; aucune information portée par la seule couleur).
NAVY = colors.HexColor("#1F3864")
INK = colors.HexColor("#2B2B2B")
MUTED = colors.HexColor("#5A5A5A")
LIGHT = colors.HexColor("#F2F3F5")
RULE = colors.HexColor("#C8CCD2")
STATE_OK = colors.HexColor("#1E6B3A")
STATE_KO = colors.HexColor("#A32020")
STATE_NEUTRAL = colors.HexColor("#6B5300")

PAGE_MARGIN = 18 * mm
# Le cadre ReportLab ajoute 6 pt de marge intérieure : les marges du document en tiennent
# compte pour que le contenu s'aligne exactement sur l'en-tête et le pied (18 mm).
FRAME_PADDING = 6
# Place minimale restante pour poser un titre : en dessous, le titre passe à la page suivante
# (aucun titre orphelin) sans entraîner tout le tableau qui suit (les tableaux restent sécables).
HEADING_MIN_SPACE = 32 * mm
CONTENT_WIDTH = A4[0] - 2 * PAGE_MARGIN

STATUS_LABELS = {"ACCEPTEE": "Acceptée", "REJETEE": "Rejetée"}
COMPLIANCE_LABELS = {"COMPLIANT": "Conforme dans le périmètre évalué", "NON_COMPLIANT": "Non conforme",
                     "NOT_EVALUATED": "Non évaluée"}
PROCESSING_LABELS = {"COMPLETED": "Traitement terminé", "INPUT_REJECTED": "Fichier refusé à l'entrée",
                     "UNKNOWN_PROFILE": "Profil non reconnu", "UNSUPPORTED_PROFILE": "Profil non pris en charge",
                     "TECHNICAL_FAILURE": "Défaillance technique"}
XSD_LABELS = {"PASSED": "Réussi", "FAILED": "Échec", "NOT_RUN": "Non exécuté"}
LEVEL_LABELS = {"NOT_STARTED": "Aucun contrôle", "DETECTION_ONLY": "Détection seule",
                "XSD_ONLY": "Structure (XSD)", "PARSED": "Lecture du document",
                "SEMANTIC_RULES": "Règles métier", "FULL_PIPELINE": "Chaîne complète"}
CODE_LABELS = {
    "IRR_SYNTAX": "Erreur de structure (XSD)", "REJ_SEMAN": "Règle métier non respectée",
    "IRR_XML_MALFORMED": "XML mal formé ou non autorisé", "IRR_TYPE": "Format non pris en charge",
    "UNKNOWN_PROFILE": "Profil non reconnu", "UNSUPPORTED_PROFILE": "Profil non pris en charge",
    "UNSUPPORTED_DOCUMENT_TYPE": "Type de document non pris en charge",
    "TECHNICAL_FAILURE": "Défaillance technique",
}
SCOPE_STATUS_LABELS = {"NON_APPLICABLE": "Non applicable", "NON_EVALUABLE": "Non évaluable"}

# Polices TrueType du système utilisées si présentes (aucune police n'est
# redistribuée par le projet). À défaut : Helvetica / Courier (jeu Windows-1252).
_WIN_FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
_FONT_CANDIDATES = (
    (_WIN_FONTS / "arial.ttf", _WIN_FONTS / "arialbd.ttf", _WIN_FONTS / "consola.ttf"),
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
     Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
     Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")),
)


class PdfReportError(ValueError):
    """Erreur contrôlée de génération du PDF (`code` stable, aucune donnée du rapport)."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        self.code = code
        super().__init__(code if detail is None else f"{code} ({detail})")


def _register_fonts() -> tuple[str, str, str, bool]:
    """Police régulière, grasse, à chasse fixe et indicateur Unicode étendu."""
    for regular, bold, mono in _FONT_CANDIDATES:
        if regular.is_file() and bold.is_file() and mono.is_file():
            try:
                if "EdiSans" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("EdiSans", str(regular)))
                    pdfmetrics.registerFont(TTFont("EdiSans-Bold", str(bold)))
                    pdfmetrics.registerFont(TTFont("EdiMono", str(mono)))
                return "EdiSans", "EdiSans-Bold", "EdiMono", True
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold", "Courier", False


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


def _labelled(value: Any, labels: Mapping[str, str]) -> str:
    """« Libellé (CODE) » : le code reste visible, le libellé ne change pas son sens."""
    if value is None:
        return ABSENT
    label = labels.get(str(value))
    return f"{label} ({value})" if label else str(value)


class _NumberedCanvas(rl_canvas.Canvas):
    """Toile à deux passes : en-tête, pied de page et « Page n / N »."""

    fonts: tuple = ("Helvetica", "Helvetica-Bold", False)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._pages: list = []

    def showPage(self) -> None:  # noqa: N802 - API ReportLab
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int) -> None:
        regular, bold, unicode_font = self.fonts
        width, height = A4
        self.saveState()
        self.setFillColor(NAVY)
        self.setFont(bold, 9)
        self.drawString(PAGE_MARGIN, height - 12 * mm, BRAND)
        self.setFillColor(MUTED)
        self.setFont(regular, 8)
        self.drawRightString(width - PAGE_MARGIN, height - 12 * mm, PDF_TITLE)
        self.setStrokeColor(NAVY)
        self.setLineWidth(0.6)
        self.line(PAGE_MARGIN, height - 13.5 * mm, width - PAGE_MARGIN, height - 13.5 * mm)
        self.setStrokeColor(RULE)
        self.setLineWidth(0.4)
        self.line(PAGE_MARGIN, 13 * mm, width - PAGE_MARGIN, 13 * mm)
        self.setFillColor(MUTED)
        self.setFont(regular, 7.5)
        self.drawString(PAGE_MARGIN, 9 * mm, _encodable(FOOTER_NOTICE, unicode_font))
        self.drawRightString(width - PAGE_MARGIN, 9 * mm, f"Page {self._pageNumber} / {total}")
        self.restoreState()


class _Builder:
    def __init__(self, unicode_font: bool, regular: str, bold: str, mono: str) -> None:
        self.unicode_font = unicode_font
        self.body = ParagraphStyle("body", fontName=regular, fontSize=9, leading=12, textColor=INK,
                                   alignment=TA_LEFT, splitLongWords=1)
        self.small = ParagraphStyle("small", parent=self.body, fontSize=8, leading=10.5, textColor=MUTED)
        self.label = ParagraphStyle("label", parent=self.body, fontName=bold, fontSize=8.5, leading=11,
                                    textColor=INK)
        self.cell_head = ParagraphStyle("cell_head", parent=self.label, textColor=NAVY)
        self.title = ParagraphStyle("title", fontName=bold, fontSize=17, leading=21, textColor=NAVY,
                                    spaceAfter=2)
        self.subtitle = ParagraphStyle("subtitle", parent=self.body, fontSize=9.5, leading=13, textColor=MUTED)
        self.h2 = ParagraphStyle("h2", fontName=bold, fontSize=12, leading=15, textColor=NAVY,
                                 spaceBefore=10, spaceAfter=5)
        self.h3 = ParagraphStyle("h3", fontName=bold, fontSize=9.5, leading=12, textColor=NAVY,
                                 spaceBefore=6, spaceAfter=3)
        self.code = ParagraphStyle("code", fontName=mono, fontSize=7.6, leading=9.6, textColor=INK,
                                   splitLongWords=1)
        self.bold = bold
        self.story: list = []

    # Éléments de base ------------------------------------------------------
    def p(self, text: Any, style: Optional[ParagraphStyle] = None) -> Paragraph:
        return Paragraph(escape(_encodable(_text(text), self.unicode_font)), style or self.body)

    def path(self, text: Any, width: float) -> Paragraph:
        """Chemin XML replié aux séparateurs « / » quand il dépasse la colonne : aucun caractère
        ajouté ni retiré ; seul un segment plus large que la colonne est coupé par ReportLab."""
        if not isinstance(text, str) or "/" not in text:
            return self.p(text)
        value = _encodable(text, self.unicode_font)
        style = self.body
        segments = [s for s in re.split(r"(?=/)", value) if s]
        lines, current = [], ""
        for segment in segments:
            if current and stringWidth(current + segment, style.fontName, style.fontSize) > width:
                lines.append(current)
                current = segment
            else:
                current += segment
        lines.append(current)
        return Paragraph("<br/>".join(escape(line) for line in lines), style)

    def colored(self, text: str, color: colors.Color) -> Paragraph:
        style = ParagraphStyle("state", parent=self.body, fontName=self.bold, textColor=color)
        return Paragraph(escape(_encodable(text, self.unicode_font)), style)

    def heading(self, text: str) -> None:
        self.story.extend([CondPageBreak(HEADING_MIN_SPACE), Paragraph(escape(text), self.h2)])

    def subheading(self, text: str) -> None:
        self.story.extend([CondPageBreak(HEADING_MIN_SPACE), Paragraph(escape(text), self.h3)])

    def para(self, text: Any, style: Optional[ParagraphStyle] = None) -> None:
        self.story.append(self.p(text, style))

    def _style(self, header: bool = False, extra: Iterable = ()) -> TableStyle:
        commands = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
            ("BOX", (0, 0), (-1, -1), 0.4, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]
        if header:
            commands.append(("BACKGROUND", (0, 0), (-1, 0), LIGHT))
        commands.extend(extra)
        return TableStyle(commands)

    def key_values(self, rows: Iterable[tuple[str, Any]], label_width: float = 46 * mm) -> None:
        value_width = CONTENT_WIDTH - label_width - 10
        data = [[self.p(label, self.label),
                 value if isinstance(value, Paragraph)
                 else self.path(value, value_width) if label in PATH_LABELS else self.p(value)]
                for label, value in rows]
        if not data:
            return
        table = Table(data, colWidths=[label_width, CONTENT_WIDTH - label_width], hAlign="LEFT")
        table.setStyle(self._style(extra=[("BACKGROUND", (0, 0), (0, -1), LIGHT)]))
        self.story.append(table)
        self.story.append(Spacer(1, 2.5 * mm))

    def grid(self, header: list[str], rows: list[list[Any]], widths: list[float]) -> None:
        if not rows:
            return
        data = [[self.p(h, self.cell_head) for h in header]]
        data += [[cell if isinstance(cell, Paragraph) else self.p(cell) for cell in row] for row in rows]
        scale = CONTENT_WIDTH / sum(widths)
        table = Table(data, colWidths=[w * scale for w in widths], repeatRows=1, hAlign="LEFT")
        table.setStyle(self._style(header=True))
        self.story.append(table)
        self.story.append(Spacer(1, 2.5 * mm))

    def xml_block(self, text: str, caption: str = "Extrait XML indicatif") -> list:
        """Extrait monospace, indentation conservée, fond léger, lignes repliées dans la marge.
        Une ligne source par rangée : un long extrait se poursuit sur la page suivante au lieu
        d'être tronqué ou de provoquer une erreur de mise en page."""
        rows = []
        for raw in _encodable(text, self.unicode_font).splitlines() or [""]:
            stripped = raw.lstrip(" ")
            indent = "&nbsp;" * (len(raw) - len(stripped))
            markup = indent + escape(stripped).replace("  ", "&nbsp; ")
            rows.append([Paragraph(markup or "&nbsp;", self.code)])
        box = Table(rows, colWidths=[CONTENT_WIDTH], hAlign="LEFT")
        box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.4, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, 0), 6), ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
        ]))
        return [CondPageBreak(HEADING_MIN_SPACE), Paragraph(escape(caption), self.h3), box,
                Spacer(1, 2.5 * mm)]


# ---------------------------------------------------------------------------
# Contenu
# ---------------------------------------------------------------------------

def _state_color(report: Mapping[str, Any]) -> colors.Color:
    if report.get("compliance_status") == "COMPLIANT" or report.get("statut") == "ACCEPTEE":
        return STATE_OK
    if report.get("compliance_status") == "NOT_EVALUATED":
        return STATE_NEUTRAL
    return STATE_KO


def _rules_summary(report: Mapping[str, Any]) -> str:
    """Distingue « aucune règle évaluée » et « aucune violation détectée » à partir des seuls champs du rapport."""
    rulesets = report.get("ruleset_used") or []
    scope = report.get("portee_validation") if isinstance(report.get("portee_validation"), Mapping) else None
    if not rulesets:
        if report.get("xsd_status") == "FAILED":
            return ("Aucune règle métier évaluée : le contrôle de structure (XSD) a échoué, les règles métier "
                    "n'ont donc pas été exécutées.")
        if report.get("processing_status") not in (None, "COMPLETED"):
            return "Aucune règle métier évaluée : le traitement s'est arrêté avant les règles métier."
        return "Aucune règle métier évaluée."
    executed = ", ".join(str(r) for r in rulesets)
    if scope is not None:
        violated = scope.get("regles_en_violation")
        verdict = ("aucune violation détectée sur les règles évaluées" if violated == 0
                   else f"{violated} règle(s) en violation")
        return (f"{scope.get('regles_evaluees')} règle(s) évaluée(s) sur {scope.get('regles_appelees')} appelée(s) ; "
                f"{verdict}. Rulesets exécutés : {executed}.")
    return f"Rulesets exécutés : {executed}."


def _build_story(report: Mapping[str, Any], b: _Builder) -> None:
    b.story.append(Paragraph(escape(PDF_TITLE), b.title))
    b.para(f"Document {_text(report.get('facture_id'))} — contrôlé le {_text(report.get('date_validation'))}",
           b.subtitle)
    b.story.append(Spacer(1, 1.5 * mm))
    b.para(NOT_OFFICIAL_NOTICE, b.small)
    b.story.append(Spacer(1, 2 * mm))

    # Synthèse ---------------------------------------------------------------
    b.heading("Synthèse")
    state = _state_color(report)
    status = report.get("statut")
    verdict = f"{STATUS_LABELS.get(str(status), status)} ({status}) — code {report.get('code_statut')}"
    xsd_status = report.get("xsd_status")
    if xsd_status is None:
        structure = f"Schéma exécuté : {_text(report.get('xsd_used'))}"
    else:
        structure = f"{_labelled(xsd_status, XSD_LABELS)}"
        if report.get("xsd_used"):
            structure += f" — schéma {report.get('xsd_used')}"
    scope = report.get("portee_validation") if isinstance(report.get("portee_validation"), Mapping) else None
    b.key_values([
        ("Verdict", b.colored(verdict, state)),
        ("Conformité", _labelled(report.get("compliance_status"), COMPLIANCE_LABELS)
         if "compliance_status" in report else ABSENT),
        ("Contrôle de structure", structure),
        ("Règles métier", _rules_summary(report)),
        ("Erreurs signalées", report.get("nb_erreurs")),
        ("Niveau atteint", _labelled(report.get("validation_level"), LEVEL_LABELS)
         if "validation_level" in report else ABSENT),
        ("Portée", scope.get("mention") if scope else "non renseignée dans le rapport"),
    ])

    # Identification ---------------------------------------------------------
    b.heading("Identification du document")
    b.key_values([
        ("Identifiant", report.get("facture_id")),
        ("Date de validation", report.get("date_validation")),
        ("Type de document", report.get("document_type")),
        ("Format détecté", report.get("format_detecte")),
        ("Profil", report.get("profile_id")),
        ("Syntaxe et version", f"{_text(report.get('syntax'))} — {_text(report.get('syntax_version'))}"
         if "syntax" in report else ABSENT),
        ("Statut du profil", report.get("profile_status")),
        ("Conteneur", report.get("container_format")),
        ("Libellé de profil (historique)", report.get("profil")),
        ("Traitement", _labelled(report.get("processing_status"), PROCESSING_LABELS)
         if "processing_status" in report else ABSENT),
        ("Niveau maximal du profil", report.get("max_validation_level")),
    ])

    # Structure ----------------------------------------------------------------
    b.heading("Contrôle de structure (XSD)")
    b.key_values([
        ("Schéma exécuté", report.get("xsd_used") if report.get("xsd_used") else "aucun schéma exécuté"),
        ("Résultat", _labelled(xsd_status, XSD_LABELS) if xsd_status is not None else ABSENT),
        ("Sources de validation", report.get("sources_validation")),
    ])
    cascade = report.get("cascade_xsd")
    if isinstance(cascade, Mapping):
        b.subheading("Structure générale")
        b.para(cascade.get("message"))

    # Règles et portée -------------------------------------------------------
    b.heading("Règles métier et portée du contrôle")
    rows = [("Synthèse", _rules_summary(report)), ("Rulesets exécutés", report.get("ruleset_used", ABSENT))]
    if scope:
        rows += [(label, scope[key]) for key, label in (
            ("referentiel", "Référentiel"), ("couverture", "Couverture"), ("regles_appelees", "Règles appelées"),
            ("regles_evaluees", "Règles évaluées"), ("regles_non_evaluees", "Règles non évaluées"),
            ("regles_en_violation", "Règles en violation"), ("mention", "Portée")) if key in scope]
    b.key_values(rows)
    non_evaluated = scope.get("detail_non_evaluees") if scope else None
    b.subheading("Exigences non évaluées")
    if non_evaluated:
        b.grid(["Règle", "Statut", "Explication"],
               [[item.get("regle"), _labelled(item.get("statut"), SCOPE_STATUS_LABELS), item.get("explication")]
                for item in non_evaluated if isinstance(item, Mapping)], [31, 21, 48])
    else:
        b.para("Aucune règle non évaluée n'est déclarée dans le rapport." if scope else
               "Le rapport ne déclare pas de portée de validation.")

    # Erreurs ------------------------------------------------------------------
    errors = report.get("erreurs") or []
    if not errors:
        b.heading("Erreurs")
        b.para("Aucune erreur dans le rapport.")
    for index, entry in enumerate(errors, start=1):
        if not isinstance(entry, Mapping):
            raise PdfReportError("PDF_REPORT_INVALID", "erreur")
        # Le titre de section voyage avec la première carte : jamais de titre orphelin
        # (ReportLab n'applique pas keepWithNext devant un KeepTogether).
        lead = [Paragraph("Erreurs", b.h2)] if index == 1 else []
        _error_card(b, index, len(errors), entry, lead)

    # Correction assistée ----------------------------------------------------
    proposals = report.get("corrections_proposees")
    applied = report.get("corrections_appliquees")
    if proposals is not None or applied is not None or "xml_corrige_disponible" in report:
        b.heading("Correction assistée")
        b.key_values([(label, report[key]) for key, label in (
            ("xml_corrige_disponible", "XML corrigé disponible"), ("fichier_corrige", "Fichier corrigé"),
            ("correction_run_id", "Exécution de correction"), ("original_sha256", "Empreinte de l'original"),
            ("corrected_sha256", "Empreinte du candidat"), ("revalidation_report_ref", "Rapport de revalidation"),
        ) if key in report and report[key] is not None])
        b.subheading("Propositions (non appliquées)")
        if proposals:
            for proposal in proposals:
                b.key_values([(label, proposal[key]) for key, label in (
                    ("id", "Identifiant"), ("type", "Type"), ("confiance", "Confiance"), ("message", "Message"),
                    ("chemin", "Emplacement"), ("balise_trouvee", "Balise trouvée"),
                    ("balise_attendue", "Balise attendue"), ("destructive", "Suppression"),
                    ("auto_applicable", "Applicable automatiquement"),
                ) if key in proposal and proposal[key] is not None])
                if proposal.get("extrait_xml"):
                    block = b.xml_block(str(proposal["extrait_xml"]))
                    if proposal.get("note"):
                        block.insert(len(block) - 1, b.p(proposal["note"], b.small))
                    b.story.extend(block)
        else:
            b.para("Aucune proposition de correction.")
        b.subheading("Corrections réellement appliquées")
        if applied:
            for item in applied:
                b.key_values([(label, item[key]) for key, label in (
                    ("id", "Identifiant"), ("type", "Type"), ("confiance", "Confiance"),
                    ("date_correction", "Date"), ("balise_cible", "Balise cible"),
                    ("fichier_original", "Fichier original"), ("fichier_corrige", "Fichier corrigé"),
                    ("source_sha256", "Empreinte source"), ("output_sha256", "Empreinte du candidat"),
                    ("revalidation_report_ref", "Rapport de revalidation"),
                    ("revalidation_status", "Statut de revalidation"),
                ) if key in item and item[key] is not None])
        else:
            b.para("Aucune correction appliquée dans ce rapport.")

    # Analyse statistique ----------------------------------------------------
    b.heading("Analyse statistique (indicative)")
    ai = report.get("analyse_ia")
    if isinstance(ai, Mapping) and "severite" in ai:
        _ai_section(b, ai)
    elif isinstance(ai, Mapping):
        b.key_values([(str(k), v) for k, v in ai.items() if not isinstance(v, (list, Mapping))])
        for item in ai.get("features") or []:
            if isinstance(item, Mapping):
                b.key_values([(str(k), v) for k, v in item.items()])
    elif report.get("score_anomalie") is None and report.get("interpretation_anomalie") is None:
        b.para("Analyse statistique non exécutée pour ce rapport.")
    else:
        b.key_values([("Score d'anomalie", report.get("score_anomalie")),
                      ("Interprétation", report.get("interpretation_anomalie"))])
    b.para("Le signal statistique est indicatif et distinct de la preuve normative ; il ne modifie ni la "
           "conformité ni le code du rapport.", b.small)

    b.heading("Référence du rapport")
    b.key_values([("Empreinte SHA-256 du rapport JSON", report_reference(report))])


AI_LABELS = (("disponible", "Analyse disponible"), ("raison", "Motif d'indisponibilité"), ("methode", "Méthode"),
             ("modele_version", "Version du modèle"), ("score", "Score centré (τ − p_anomalie)"),
             ("alerte", "Alerte (score négatif)"), ("frontiere", "Score à la frontière (nul)"),
             ("severite_finale", "Sévérité de synthèse"), ("interpretation", "Interprétation"))


def _number(value: Any, digits: int = 4) -> str:
    return ABSENT if value is None else f"{value:.{digits}f}".replace(".", ",")


def _ai_section(b: "_Builder", ai: Mapping[str, Any]) -> None:
    """Section `analyse_ia` (R26–R28) restituée depuis le JSON : score, sévérité et raisons, explications z-score et
    SHAP. Aucune valeur n'est recalculée ; les champs absents restent « non renseigné »."""
    rows = [(label, ai.get(key)) for key, label in AI_LABELS if key in ai and (ai.get(key) is not None or key == "score")]
    severity = ai.get("severite") if isinstance(ai.get("severite"), Mapping) else {}
    if severity:
        rows.append(("Violations métier constatées", severity.get("has_business_violations")))
        rows.append(("Raisons de la sévérité", severity.get("reasons")))
        rows.append(("Statut déterministe (inchangé)", severity.get("compliance_status")))
    b.key_values(rows)
    zscore = ai.get("analyse_zscore") if isinstance(ai.get("analyse_zscore"), Mapping) else None
    b.subheading("Explication par z-score (distance aux documents de référence)")
    if zscore and zscore.get("items"):
        b.grid(["Caractéristique", "Valeur", "Moyenne de référence", "Écart type", "z", "Niveau"],
               [[i.get("feature"), _number(i.get("value")), _number(i.get("mean")), _number(i.get("std")),
                 _number(i.get("z_score"), 2), i.get("level")] for i in zscore["items"]], [36, 18, 22, 18, 10, 18])
        b.para(f"Référence : {_text(zscore.get('reference_population'))}. {_text(zscore.get('limits'))}", b.small)
    else:
        b.para(f"Explication z-score indisponible ({_text(ai.get('analyse_zscore_raison') or ai.get('raison'))}).")
    shap = ai.get("explication_shap") if isinstance(ai.get("explication_shap"), Mapping) else None
    b.subheading("Explication SHAP (contributions du modèle)")
    if shap and shap.get("available"):
        b.key_values([("Valeur de référence E[p_anomalie]", _number(shap.get("base_value"))),
                      ("Sortie du modèle p_anomalie", _number(shap.get("model_output"))),
                      ("Seuil de probabilité τ", _number(shap.get("probability_threshold"))),
                      ("Méthode", shap.get("method"))])
        b.grid(["Caractéristique", "Valeur", "Contribution φ (probabilité)", "Contribution au score (−φ)"],
               [[c.get("feature"), _number(c.get("value")), _number(c.get("contribution_probability")),
                 _number(c.get("contribution_score"))] for c in shap.get("contributions") or []], [38, 20, 26, 26])
        b.para(_text(shap.get("limits")), b.small)
    else:
        b.para(f"Explication SHAP indisponible ({_text((shap or {}).get('reason') or ai.get('raison'))}).")
    for key, label in (("avertissement", "Avertissement"), ("limites", "Limites")):
        if ai.get(key):
            b.para(f"{label} : {ai[key]}", b.small)


PATH_LABELS = frozenset({"Emplacement", "Chemins concernés"})


def _error_card(b: _Builder, index: int, total: int, entry: Mapping[str, Any], lead: list = ()) -> None:
    code = entry.get("code")
    title = f"Erreur {index} / {total} — {CODE_LABELS[code]} ({code})" if code in CODE_LABELS else \
        f"Erreur {index} / {total} — {_text(code)}"
    position = []
    if entry.get("ligne") is not None:
        position.append(f"Ligne {entry['ligne']}")
    if entry.get("colonne") is not None:
        position.append(f"Colonne {entry['colonne']}")
    rows: list[tuple[str, Any]] = []
    if entry.get("regle") and entry.get("regle") != code:
        rows.append(("Règle", entry["regle"]))
    rows.append(("Niveau", entry.get("niveau")))
    if entry.get("chemin"):
        rows.append(("Emplacement", entry["chemin"]))
    if position:
        rows.append(("Position", ", ".join(position)))
    for key, label in (("champ_bt", "Champ"), ("nom_champ", "Nom du champ"), ("balise_xml", "Balise XML"),
                       ("valeur_recue", "Valeur reçue"), ("valeur_attendue", "Valeur attendue")):
        if entry.get(key) is not None:
            rows.append((label, entry[key]))
    rows.append(("Message", entry.get("message")))
    if entry.get("recommandation"):
        rows.append(("Recommandation", entry["recommandation"]))
    for key, label in (("occurrences", "Occurrences"), ("categorie_xsd", "Catégorie XSD"),
                       ("zone_metier", "Zone métier"), ("confiance_recommandation", "Confiance"),
                       ("chemins_concernes", "Chemins concernés")):
        if key in entry and entry[key] is not None:
            rows.append((label, entry[key]))
    data = [[b.p(title, b.cell_head), ""]]
    value_width = CONTENT_WIDTH - 38 * mm - 10
    data += [[b.p(label, b.label), b.path(value, value_width) if label in PATH_LABELS else b.p(value)]
             for label, value in rows]
    card = Table(data, colWidths=[38 * mm, CONTENT_WIDTH - 38 * mm], repeatRows=1, hAlign="LEFT")
    card.setStyle(b._style(header=True, extra=[("SPAN", (0, 0), (-1, 0))]))
    block = [*lead, card, Spacer(1, 2 * mm)]
    details = entry.get("details") or []
    if details:
        detail_rows = []
        path_width = CONTENT_WIDTH * 27 / 100 - 10
        for d in details:
            where = [f"Ligne {d['ligne']}" if d.get("ligne") is not None else None,
                     f"Colonne {d['colonne']}" if d.get("colonne") is not None else None]
            tags = [f"trouvée : {d['balise_trouvee']}" if d.get("balise_trouvee") else None,
                    f"attendue : {d['balise_attendue']}" if d.get("balise_attendue") else None]
            detail_rows.append([b.path(d.get("chemin"), path_width), ", ".join(w for w in where if w) or "—",
                                d.get("message_detail"), "; ".join(t for t in tags if t) or "—"])
        b.story.append(KeepTogether(block))
        b.subheading(f"Détail des occurrences de l'erreur {index}")
        b.grid(["Chemin", "Position", "Détail", "Balises"], detail_rows, [27, 10, 37, 26])
    else:
        b.story.append(KeepTogether(block))
    if entry.get("extrait_xml"):
        b.story.extend(b.xml_block(str(entry["extrait_xml"])))


def generate_pdf_report(report: Mapping[str, Any], output_path: Path) -> Path:
    """Écrit le PDF du rapport `report` à `output_path` et retourne ce chemin."""
    _validate(report)
    output_path = Path(output_path)
    regular, bold, mono, unicode_font = _register_fonts()
    builder = _Builder(unicode_font, regular, bold, mono)
    _build_story(report, builder)

    class _Canvas(_NumberedCanvas):
        fonts = (regular, bold, unicode_font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pdf_", suffix=".tmp", dir=str(output_path.parent))
    os.close(fd)
    try:
        doc = SimpleDocTemplate(
            tmp_name, pagesize=A4, leftMargin=PAGE_MARGIN - FRAME_PADDING, rightMargin=PAGE_MARGIN - FRAME_PADDING, topMargin=20 * mm,
            bottomMargin=18 * mm, title=PDF_TITLE, author=BRAND, invariant=1,
        )
        doc.build(builder.story, canvasmaker=_Canvas)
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
