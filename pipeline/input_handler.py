# pipeline/input_handler.py
# Étape 1 du pipeline — vérification préliminaire du fichier entrant

import os
import re
from lxml import etree
from typing import Optional


# Constantes AIFE
MAX_FILE_SIZE_BYTES = 120 * 1024 * 1024   # 120 Mo
ALLOWED_EXTENSIONS = {".xml", ".pdf"}


class InputError(Exception):
    """
    Exception levée quand le fichier ne passe pas les vérifications.
    Contient le code d'erreur officiel AIFE et un message explicatif.
    """
    def __init__(self, code: str, message: str,
                 line: Optional[int] = None, column: Optional[int] = None):
        self.code = code
        self.message = message
        self.line = line
        self.column = column
        super().__init__(f"[{code}] {message}")


def check_file(filepath: str) -> str:
    """
    Vérifie qu'un fichier est valide avant tout traitement.

    Contrôles effectués (dans l'ordre) :
      1. Le fichier existe
      2. Le fichier n'est pas vide           → IRR_EMPTY_FILE
      3. L'extension est .xml ou .pdf        → IRR_TYPE
      4. La taille ne dépasse pas 120 Mo     → IRR_TAILLE
      5. L'encodage est UTF-8 (XML seulement)→ IRR_TYPE
      6. Protection XXE + validation syntaxe → IRR_NOT_XML
                                               IRR_XML_MALFORMED
                                               IRR_XML_INVALID_CHAR

    Paramètres :
      filepath : chemin complet vers le fichier à vérifier

    Retourne :
      Le chemin absolu du fichier si tout est valide.

    Lève :
      InputError avec le code correspondant si une vérification échoue.
    """

    # --- Contrôle 1 : le fichier existe ---
    if not os.path.exists(filepath):
        raise InputError(
            code="IRR_EMPTY_FILE",
            message=(
                "Le fichier transmis est introuvable. "
                "Aucune validation n'a pu être réalisée."
            )
        )

    # --- Contrôle 2 : le fichier n'est pas vide ---
    if os.path.getsize(filepath) == 0:
        raise InputError(
            code="IRR_EMPTY_FILE",
            message=(
                "Le document transmis ne contient aucune donnée exploitable. "
                "Aucune validation n'a pu être réalisée."
            )
        )

    # --- Contrôle 3 : extension autorisée ---
    _, extension = os.path.splitext(filepath)
    extension = extension.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise InputError(
            code="IRR_TYPE",
            message=(
                f"Extension '{extension}' non acceptée. "
                f"Extensions autorisées : {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )
        )

    # --- Contrôle 4 : taille maximale ---
    file_size = os.path.getsize(filepath)
    if file_size > MAX_FILE_SIZE_BYTES:
        size_mo = file_size / (1024 * 1024)
        raise InputError(
            code="IRR_TAILLE",
            message=(
                f"Fichier trop volumineux : {size_mo:.2f} Mo. "
                f"Limite autorisée : 120 Mo."
            )
        )

    # --- Contrôle 5 : encodage UTF-8 (XML uniquement) ---
    if extension == ".xml":
        try:
            with open(filepath, "rb") as f:
                raw = f.read(4)

            # Détecter BOM UTF-16 ou UTF-32 (non acceptés)
            if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
                raise InputError(
                    code="IRR_TYPE",
                    message="Encodage UTF-16 détecté. Le fichier doit être encodé en UTF-8."
                )
            if raw[:4] in (b'\x00\x00\xfe\xff', b'\xff\xfe\x00\x00'):
                raise InputError(
                    code="IRR_TYPE",
                    message="Encodage UTF-32 détecté. Le fichier doit être encodé en UTF-8."
                )

            # Vérifier que le fichier se lit bien en UTF-8
            with open(filepath, "r", encoding="utf-8") as f:
                f.read()

        except UnicodeDecodeError:
            raise InputError(
                code="IRR_TYPE",
                message="Le fichier n'est pas encodé en UTF-8."
            )

    # --- Contrôle 6 : protection XXE (BNF-2) + validation syntaxe XML ---
    # Le parser sécurisé sera utilisé partout dans le pipeline.
    # On teste ici que le fichier XML est lisible avant tout traitement.
    if extension == ".xml":
        parser = etree.XMLParser(
            resolve_entities=False,   # désactive les entités externes
            no_network=True           # interdit les connexions réseau
        )
        try:
            _parsed_tree = etree.parse(filepath, parser)
        except etree.XMLSyntaxError as e:
            _code   = _classify_xml_error(e, filepath)
            _line   = (e.lineno or None) if _code in ("IRR_XML_MALFORMED", "IRR_XML_INVALID_CHAR") else None
            _column = (e.offset + 1) if (e.offset is not None and _code in ("IRR_XML_MALFORMED", "IRR_XML_INVALID_CHAR")) else None
            raise InputError(
                code=_code,
                message=_build_xml_error_message(e),
                line=_line,
                column=_column,
            )

        # --- Contrôle 7 : rejet des déclarations DOCTYPE (durcissement DTD/entités) ---
        # Détection fiable via docinfo.doctype du document déjà parsé ci-dessus par
        # le parser sécurisé (resolve_entities=False, no_network=True) — pas de
        # recherche textuelle naïve, donc aucun faux positif possible sur un
        # commentaire ou un contenu textuel mentionnant "<!DOCTYPE".
        if _parsed_tree.docinfo.doctype:
            raise InputError(
                code="IRR_XML_MALFORMED",
                message=(
                    "Le document XML contient une déclaration DOCTYPE, "
                    "qui n’est pas autorisée pour des raisons de sécurité."
                )
            )

    return os.path.abspath(filepath)


# ------------------------------------------------------------------ #
#  Helpers privés — classification et messages d'erreurs XML
# ------------------------------------------------------------------ #

def _classify_xml_error(e: etree.XMLSyntaxError, filepath: str) -> str:
    """
    Détermine le code d'erreur selon la nature de l'exception lxml.

    Stratégie en 3 étapes :
    1. IRR_XML_INVALID_CHAR — indicateurs spécifiques dans le message lxml
                              (caractère interdit, null byte).
    2. IRR_NOT_XML          — lecture du début du fichier en bytes :
                              si le contenu utile (hors BOM + espaces) ne
                              commence pas par '<', ce n'est pas du XML.
    3. IRR_XML_MALFORMED    — le fichier commence par '<' mais lxml a levé
                              une erreur : XML reconnu mais syntaxiquement invalide.

    IRR_NOT_XML n'est jamais un fallback basé sur str(e) — il est déterminé
    par le contenu réel du fichier, indépendamment du format du message lxml.
    """
    raw = str(e)

    # Cas 1 : caractère XML interdit ou null byte (indicateurs lxml spécifiques)
    if "out of allowed range" in raw or "invalid Char value" in raw or "Char 0x" in raw:
        return "IRR_XML_INVALID_CHAR"

    # Cas 2 : lire les premiers octets du fichier pour déterminer s'il est XML
    # Un document XML valide commence toujours par '<' (après BOM et espaces éventuels).
    try:
        with open(filepath, "rb") as f:
            beginning = f.read(512)
        # Supprimer le BOM UTF-8 (\xef\xbb\xbf) si présent
        if beginning.startswith(b'\xef\xbb\xbf'):
            beginning = beginning[3:]
        # Ignorer les espaces, tabulations et sauts de ligne en début
        beginning = beginning.lstrip()
        if beginning and not beginning.startswith(b'<'):
            return "IRR_NOT_XML"
    except OSError:
        pass  # lecture impossible — laisser passer au cas 3

    # Cas 3 : le fichier commence par '<' mais lxml a échoué → XML mal formé
    return "IRR_XML_MALFORMED"


def _build_xml_error_message(e: etree.XMLSyntaxError) -> str:
    """
    Construit un message utilisateur lisible depuis une XMLSyntaxError lxml.

    - Masque les chemins Windows/temp locaux.
    - Conserve ligne et colonne si disponibles (utiles pour la correction).
    - Distingue les 3 cas : caractère interdit, non XML, XML mal formé.
    """
    raw = str(e)

    # Masquer les chemins locaux Windows/temp
    # Conserver ligne et colonne — ils sont utiles pour la correction
    cleaned = re.sub(r'\s*\(file:/[^\)]+\)', '', raw)
    cleaned = re.sub(r'\s*\([A-Z]:\\[^\)]+\)', '', cleaned).strip()

    # Extraire ligne et colonne pour les inclure dans le message
    line_m = re.search(r'line (\d+)', raw)
    col_m  = re.search(r'column (\d+)', raw)
    location = ""
    if line_m:
        location = f" à la ligne {line_m.group(1)}"
        if col_m:
            location += f", colonne {col_m.group(1)}"

    # Caractère XML interdit ou null byte
    if "out of allowed range" in raw or "invalid Char value" in raw or "Char 0x" in raw:
        return f"Le document XML contient un caractère interdit{location}."

    # Contenu non XML (texte brut, JSON, PDF sans extension, etc.)
    if "Start tag expected" in raw or "<' not found" in raw:
        return "Le fichier transmis ne contient pas un document XML valide."

    # XML mal formé (balise non fermée, attribut invalide, etc.)
    return f"Le document XML est mal formé{location}."