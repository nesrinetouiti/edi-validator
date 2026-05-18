# pipeline/input_handler.py
# Étape 1 du pipeline — vérification préliminaire du fichier entrant

import os
from lxml import etree


# Constantes AIFE
MAX_FILE_SIZE_BYTES = 120 * 1024 * 1024   # 120 Mo
ALLOWED_EXTENSIONS = {".xml", ".pdf"}


class InputError(Exception):
    """
    Exception levée quand le fichier ne passe pas les vérifications.
    Contient le code d'erreur officiel AIFE et un message explicatif.
    """
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


def check_file(filepath: str) -> str:
    """
    Vérifie qu'un fichier est valide avant tout traitement.

    Contrôles effectués (dans l'ordre) :
      1. Le fichier existe
      2. Le fichier n'est pas vide           → IRR_VIDE
      3. L'extension est .xml ou .pdf        → IRR_TYPE
      4. La taille ne dépasse pas 120 Mo     → IRR_TAILLE
      5. L'encodage est UTF-8 (XML seulement)→ IRR_TYPE
      6. Protection XXE activée              → sécurité BNF-2

    Paramètres :
      filepath : chemin complet vers le fichier à vérifier

    Retourne :
      Le chemin absolu du fichier si tout est valide.

    Lève :
      InputError avec le code AIFE correspondant si une vérification échoue.
    """

    # --- Contrôle 1 : le fichier existe ---
    if not os.path.exists(filepath):
        raise InputError(
            code="IRR_VIDE",
            message=f"Le fichier n'existe pas : {filepath}"
        )

    # --- Contrôle 2 : le fichier n'est pas vide ---
    if os.path.getsize(filepath) == 0:
        raise InputError(
            code="IRR_VIDE",
            message="Le fichier est vide (taille = 0 octet)."
        )

    # --- Contrôle 3 : extension autorisée ---
    _, extension = os.path.splitext(filepath)
    extension = extension.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise InputError(
            code="IRR_TYPE",
            message=(
                f"Extension '{extension}' non acceptée. "
                f"Extensions autorisées : {', '.join(ALLOWED_EXTENSIONS)}"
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

    # --- Contrôle 6 : protection XXE (BNF-2) ---
    # Le parser sécurisé sera utilisé partout dans le pipeline.
    # On le teste ici pour s'assurer que le fichier XML est bien formé.
    if extension == ".xml":
        parser = etree.XMLParser(
            resolve_entities=False,   # désactive les entités externes
            no_network=True           # interdit les connexions réseau
        )
        try:
            etree.parse(filepath, parser)
        except etree.XMLSyntaxError as e:
            raise InputError(
                code="IRR_TYPE",
                message=f"Le fichier XML est mal formé : {str(e)}"
            )

    return os.path.abspath(filepath)