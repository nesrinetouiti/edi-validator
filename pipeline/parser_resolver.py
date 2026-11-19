# pipeline/parser_resolver.py
# Parser Resolver (R7) : sélection du parser métier compatible avec le tuple
# syntaxe / version de syntaxe / type documentaire.
#
# resolve_parser(*, syntax, syntax_version, document_type, profile_id=None) -> ParserResolution
#
# Le resolver ne lit aucun document, n'ouvre aucun fichier et n'appelle jamais
# le parser : il indique seulement quel identifiant stable de parser est
# disponible et compatible. L'appel réel du parser appartient à l'orchestration,
# uniquement après un succès XSD (guide R7 D.1 étape 4, R9).
#
# `ParserResolution.supported=True` certifie un mapping vers un parser
# réellement présent et callable ; ce n'est pas `ProfileStatus.SUPPORTED` et
# cela ne promeut aucun profil.

from __future__ import annotations

from typing import Callable, Mapping

from parsers.cii_parser import parse_cii_invoice
from parsers.ubl_creditnote_parser import parse_ubl_creditnote
from parsers.ubl_invoice_parser import parse_ubl_invoice
from parsers.ubl_parser import parse_ubl
from profiles.models import (
    DocumentType,
    ParserResolution,
    ResolutionReason,
    SyntaxType,
    SyntaxVersion,
)

# Identifiants stables de parser (guide R7-V4-CLOSURE D ; alignés sur les
# `required_parser_ids` du registre des rulesets R4).
PARSER_ID_UBL_INVOICE = "ubl_invoice"
PARSER_ID_UBL_CREDITNOTE = "ubl_creditnote"
PARSER_ID_CII_INVOICE = "cii_invoice"
# R15 : facture UBL des profils EN 16931 (modèle UblInvoice, distinct du modèle
# du service historique AIFE BASE).
PARSER_ID_UBL_INVOICE_EN16931 = "ubl_invoice_en16931"

# Table de compatibilité explicite : un tuple non listé n'a aucun parser.
# Aucune version UNKNOWN n'y figure : l'inconnu n'est jamais assimilé à UBL 2.1
# ni à une version CII. Aucun fallback pratique (jamais Invoice pour CreditNote,
# jamais UBL pour CII).
# R17 : le parser CII lit le schéma D16B ; le tuple couvert est donc
# (CII, CII_D16B, INVOICE). Avant R17 : (CII, CII_D22B, INVOICE), sans
# implémentation. La version D22B n'a plus aucun parser : le parser D16B n'est
# jamais résolu pour une autre version.
PARSER_COMPATIBILITY: Mapping[tuple[SyntaxType, SyntaxVersion, DocumentType], str] = {
    (SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.INVOICE): PARSER_ID_UBL_INVOICE,
    (SyntaxType.UBL, SyntaxVersion.UBL_2_1, DocumentType.CREDIT_NOTE): PARSER_ID_UBL_CREDITNOTE,
    (SyntaxType.CII, SyntaxVersion.CII_D16B, DocumentType.INVOICE): PARSER_ID_CII_INVOICE,
}

# Binding interne explicite : identifiant stable -> callable réellement existant
# dans le dépôt, ou None tant qu'aucune implémentation n'existe. Aucun import
# dynamique, aucun nom de module construit depuis une entrée, aucun stub actif.
# Parsers disponibles : UBL Invoice historique (`parsers/ubl_parser.py::parse_ubl`)
# et, depuis R13, UBL CreditNote
# (`parsers/ubl_creditnote_parser.py::parse_ubl_creditnote`, modèle CreditNote
# distinct, jamais un Invoice déguisé).
# R17 : facture CII D16B (`parsers/cii_parser.py::parse_cii_invoice`, modèle
# CiiInvoice propre à la syntaxe CII ; avant R17 : aucune implémentation).
PARSER_BINDINGS: dict[str, Callable[[str], object] | None] = {
    PARSER_ID_UBL_INVOICE: parse_ubl,
    PARSER_ID_UBL_CREDITNOTE: parse_ubl_creditnote,
    PARSER_ID_CII_INVOICE: parse_cii_invoice,
    PARSER_ID_UBL_INVOICE_EN16931: parse_ubl_invoice,
}

# R15 : parser propre à un profil. Deux profils du même tuple syntaxe / version
# / type n'ont pas forcément le même modèle : le service historique AIFE BASE
# garde `ubl_invoice` (parse_ubl, modèle Invoice, inchangés) ; la facture
# EN 16931 est lue par `ubl_invoice_en16931`. Table fermée : un profil absent
# de cette table garde le parser de son tuple ; le tuple doit d'abord être
# couvert (aucun parser n'est créé pour un tuple inconnu).
# R15-b : la facture Peppol BIS est lue par le même parser et le même modèle
# (UblInvoice) que la facture EN 16931 ; jamais par le parser AIFE.
PROFILE_PARSER_IDS: Mapping[str, str] = {
    "EN16931_CORE_UBL_INVOICE": PARSER_ID_UBL_INVOICE_EN16931,
    "PEPPOL_BIS_UBL_INVOICE": PARSER_ID_UBL_INVOICE_EN16931,
}


def _refused(reason: ResolutionReason) -> ParserResolution:
    return ParserResolution(parser_id=None, supported=False, reason=reason)


def resolve_parser(
    *,
    syntax: SyntaxType,
    syntax_version: SyntaxVersion,
    document_type: DocumentType,
    profile_id: str | None = None,
) -> ParserResolution:
    """Résout le parser compatible sans l'appeler.

    `profile_id` (optionnel, keyword-only, R15) : profil sélectionné par R6.
    Sans lui, ou pour un profil absent de PROFILE_PARSER_IDS, le comportement
    est strictement celui du tuple syntaxe / version / type.

    Refus canoniques déterministes :
      - type documentaire UNKNOWN -> DOCUMENT_TYPE_UNSUPPORTED ;
      - version UNKNOWN -> SYNTAX_VERSION_UNKNOWN (aucune assimilation) ;
      - syntaxe UNKNOWN, tuple non couvert, identifiant sans implémentation ou
        binding non callable -> PARSER_NOT_AVAILABLE.
    Un identifiant n'est retourné que si son binding est présent et callable ;
    tout refus porte parser_id=None.
    """
    if not isinstance(syntax, SyntaxType):
        raise ValueError("SYNTAX_TYPE_REQUIRED")
    if not isinstance(syntax_version, SyntaxVersion):
        raise ValueError("SYNTAX_VERSION_REQUIRED")
    if not isinstance(document_type, DocumentType):
        raise ValueError("DOCUMENT_TYPE_REQUIRED")

    if document_type is DocumentType.UNKNOWN:
        return _refused(ResolutionReason.DOCUMENT_TYPE_UNSUPPORTED)
    if syntax is SyntaxType.UNKNOWN:
        return _refused(ResolutionReason.PARSER_NOT_AVAILABLE)
    if syntax_version is SyntaxVersion.UNKNOWN:
        return _refused(ResolutionReason.SYNTAX_VERSION_UNKNOWN)

    parser_id = PARSER_COMPATIBILITY.get((syntax, syntax_version, document_type))
    if parser_id is None:
        return _refused(ResolutionReason.PARSER_NOT_AVAILABLE)
    if profile_id is not None:
        if not isinstance(profile_id, str):
            raise ValueError("PROFILE_ID_INVALID")
        # La substitution ne vaut que pour le tuple « facture UBL » : un profil de
        # facture ne change jamais le parser d'un autre type de document.
        if parser_id == PARSER_ID_UBL_INVOICE:
            parser_id = PROFILE_PARSER_IDS.get(profile_id, parser_id)

    binding = PARSER_BINDINGS.get(parser_id)
    if binding is None or not callable(binding):
        return _refused(ResolutionReason.PARSER_NOT_AVAILABLE)

    return ParserResolution(parser_id=parser_id, supported=True, reason=ResolutionReason.OK)
