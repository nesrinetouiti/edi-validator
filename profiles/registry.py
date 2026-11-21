# profiles/registry.py
# Registry canonique des profils (R4) : source runtime unique, sans double YAML manuel.
#
# Contient également ResourceDescriptor / ResourceInventory / CodeListDescriptor
# (contrats canoniques du guide §9.2) : profiles/models.py (R3, fermé) n'est pas
# modifié par R4 et ces types n'existaient nulle part ailleurs dans le dépôt.
#
# Aucune détection, aucune activation de règle : uniquement déclaration honnête
# des profils, de leurs métadonnées et de l'inventaire de ressources locales.

from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from profiles.models import (
    CompositeMarkerExpression,
    ContainerFormat,
    DocumentType,
    MarkerCombinationPolicy,
    MarkerMatchMode,
    MarkerType,
    ProfileDefinition,
    ProfileMarkerDefinition,
    ProfileStatus,
    RulesetDefinition,
    SyntaxType,
    SyntaxVersion,
    ValidationLevel,
)
from profiles.resolution_context import EXPLICIT_TARGET_REQUIRED_PROFILE_IDS
from rules.ruleset_registry import list_rulesets

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ============================================================
# Contrats de ressources — guide §9.2 (définition canonique unique)
# ============================================================

def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class ResourceDescriptor:
    resource_id: str
    logical_ref: str
    relative_path: str
    sha256: str
    version: str | None
    source_ref: str | None
    enabled: bool

    def validate(self, project_root: Path) -> Path:
        # Un chemin lexicalement absolu est rejeté avant résolution : le
        # confinement seul ne suffit pas s'il désigne un fichier réellement
        # situé sous project_root (correctif R4 n°4 §4).
        _reject_unsafe_relative_path(self.relative_path)
        root = project_root.resolve()
        path = (root / self.relative_path).resolve()
        if path != root and root not in path.parents:
            raise ValueError("RESOURCE_PATH_OUTSIDE_PROJECT")
        if not path.is_file():
            raise FileNotFoundError("RESOURCE_FILE_MISSING")
        expected = self.sha256.strip().lower()
        if not expected:
            raise ValueError("RESOURCE_HASH_MISSING")
        if len(expected) != 64:
            raise ValueError("RESOURCE_HASH_INVALID")
        try:
            int(expected, 16)
        except ValueError as exc:
            raise ValueError("RESOURCE_HASH_INVALID") from exc
        actual = compute_sha256(path)
        if actual != expected:
            raise ValueError("RESOURCE_HASH_MISMATCH")
        return path


@dataclass(frozen=True)
class CodeListDescriptor:
    code_list_id: str
    source_id: str
    version: str
    relative_path: str
    sha256: str
    value_type: str
    normalization: str
    applicable_profiles: tuple[str, ...]
    applicable_rulesets: tuple[str, ...]
    applicable_fields: tuple[str, ...]
    enabled: bool

    def validate(self, project_root: Path) -> Path:
        """Même contrôle physique que ResourceDescriptor.validate() (confinement,
        présence, hash) : enabled=True seul ne prouve pas qu'un fichier existe."""
        # Code lexical commun avec ResourceDescriptor.validate() (correctif R4
        # n°4 §4) : un chemin lexicalement absolu est rejeté avant résolution.
        _reject_unsafe_relative_path(self.relative_path)
        root = project_root.resolve()
        path = (root / self.relative_path).resolve()
        if path != root and root not in path.parents:
            raise ValueError("CODE_LIST_PATH_OUTSIDE_PROJECT")
        if not path.is_file():
            raise FileNotFoundError("CODE_LIST_FILE_MISSING")
        expected = self.sha256.strip().lower()
        if not expected:
            raise ValueError("CODE_LIST_HASH_MISSING")
        if len(expected) != 64:
            raise ValueError("CODE_LIST_HASH_INVALID")
        try:
            int(expected, 16)
        except ValueError as exc:
            raise ValueError("CODE_LIST_HASH_INVALID") from exc
        actual = compute_sha256(path)
        if actual != expected:
            raise ValueError("CODE_LIST_HASH_MISMATCH")
        return path


@dataclass(frozen=True)
class ResourceInventory:
    resources: Mapping[str, ResourceDescriptor]
    code_lists: Mapping[str, CodeListDescriptor] = field(default_factory=dict)

    def get_enabled(self, resource_id: str) -> ResourceDescriptor:
        item = self.resources.get(resource_id)
        if item is None:
            raise KeyError("RESOURCE_NOT_DECLARED")
        if not item.enabled:
            raise ValueError("RESOURCE_NOT_ENABLED")
        return item


# Formes lexicales rejetées indépendamment de l'OS hôte (guide correctif R4 §6.D) :
# POSIX absolu ("/x"), lecteur Windows ("C:..."), chemin UNC ("\\\\host\\share", "//host/share").
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_UNC_RE = re.compile(r"^(\\\\|//)")


def _reject_unsafe_relative_path(relative_path: str) -> None:
    if not relative_path:
        raise ValueError("RESOURCE_PATH_ABSOLUTE_REJECTED")
    normalized = relative_path.replace("\\", "/")
    if normalized.startswith("/"):
        raise ValueError("RESOURCE_PATH_ABSOLUTE_REJECTED")
    if _WINDOWS_DRIVE_RE.match(relative_path):
        raise ValueError("RESOURCE_PATH_ABSOLUTE_REJECTED")
    if _UNC_RE.match(relative_path):
        raise ValueError("RESOURCE_PATH_ABSOLUTE_REJECTED")
    # Filet de sécurité dépendant de l'hôte, en plus des formes lexicales ci-dessus.
    candidate = Path(relative_path)
    if candidate.is_absolute() or candidate.drive:
        raise ValueError("RESOURCE_PATH_ABSOLUTE_REJECTED")


def load_resource_inventory(csv_path: Path | None = None) -> ResourceInventory:
    """Charge l'inventaire runtime depuis resources/resources_inventory.csv.

    Chaque ligne déclarée est validée (confinement projet, présence physique,
    hash bien formé et exact) quel que soit son statut d'activation : la
    présence disque n'est jamais confondue avec l'activation, mais une entrée
    invalide n'est jamais tolérée silencieusement.
    """
    path = csv_path or (_PROJECT_ROOT / "resources" / "resources_inventory.csv")
    resources: dict[str, ResourceDescriptor] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            resource_id = (row.get("resource_id") or "").strip()
            if not resource_id:
                raise ValueError("RESOURCE_ID_REQUIRED")
            if resource_id in resources:
                raise ValueError("RESOURCE_ID_DUPLICATE")

            relative_path = (row.get("relative_path") or "").strip()
            _reject_unsafe_relative_path(relative_path)

            enabled_raw = (row.get("enabled") or "").strip().lower()
            if enabled_raw not in ("true", "false"):
                raise ValueError("RESOURCE_ENABLED_INVALID")

            descriptor = ResourceDescriptor(
                resource_id=resource_id,
                logical_ref=(row.get("logical_ref") or "").strip(),
                relative_path=relative_path,
                sha256=(row.get("sha256") or "").strip(),
                version=(row.get("version") or "").strip() or None,
                source_ref=(row.get("source_ref") or "").strip() or None,
                enabled=enabled_raw == "true",
            )
            descriptor.validate(_PROJECT_ROOT)
            resources[resource_id] = descriptor
    return ResourceInventory(resources=resources)


# ============================================================
# Registre des 14 ProfileDefinition — guide §9.9 / WP01 §7.7
# ============================================================
# 12 profils métier/syntaxiques + 2 fallbacks UBL génériques.
# La majorité des sources externes cataloguées restent COLLECTED_UNQUALIFIED :
# aucune valeur de CustomizationID/ProfileID officielle n'est inventée pour un
# profil dont la source n'a pas été examinée et confirmée localement. Deux
# qualifications ciblées sont documentées par `normative_source_refs` avec un
# effet opérationnel réel sur le registre : (1) les deux XSD AIFE BASE du projet
# sont byte-identiques à ceux du paquet officiel AIFE V3.1 (DGFiP) ; (2) l'artefact
# UN/CEFACT CII D22B (UNECE, package hashé) confirme la version
# `xsd:schema/@version="100.D22B"` retenue pour `CII_D22B_INVOICE.syntax_version`.
#
# Une troisième recherche (Peppol BIS Billing 3.0.21, `PEPPOL-EN16931-UBL.sch`,
# règles PEPPOL-EN16931-R001/R007) a identifié 4 valeurs exactes de `cbc:ProfileID`
# acceptées par la variable Schematron officielle `profile` — cette connaissance
# partielle est conservée en documentation (`PEPPOL_PROFILEID_SOURCE_REF`,
# `normative_source_refs`) mais N'EST PAS déclarée comme marqueur de détection
# opérant : R001/R007 seuls ne constituent pas la combinaison suffisante exigée
# par le Schematron (celle-ci exige aussi CustomizationID, règle R004, condition
# `starts-with(...) and not(contains(...,'::'))`, non représentable dans le
# contrat `ProfileMarkerDefinition` actuel sans simplification à perte ou
# invention d'une regex — les deux interdites). Correctif R4 n°2 : présenter
# `ProfileID` seul comme une combinaison suffisante serait une fausse déclaration
# de détection qualifiée ; les deux profils Peppol restent donc PLANNED avec des
# ensembles de marqueurs vides. Voir le rapport correctif n°2 pour le détail.
# Toute autre valeur de marqueur reste non déclarée faute de qualification
# suffisante. La résolution/détection runtime reste hors R4 (R5).
#
# Note du 18/11/2026 (R15-b) — le paragraphe ci-dessus reste l'historique du
# correctif R4 n°2. La décision BT-24 de la responsable retient, pour
# `PEPPOL_BIS_UBL_INVOICE`, la règle officielle elle-même (« PREFIX + format ») :
# R004 pour `cbc:CustomizationID` ET l'un des quatre identifiants de processus de
# la variable officielle `$profile` (R001/R007) pour `cbc:ProfileID`. L'expression
# déclarée plus bas (bloc « R15-b ») n'est ni une simplification ni une regex
# inventée : c'est la traduction exacte des deux assertions officielles sur la
# valeur brute lue par le détecteur, démontrée en commentaire et prouvée par
# test (tests/test_ubl_invoice_peppol.py, comparaison systématique avec
# l'assertion officielle appliquée mot pour mot). `PEPPOL_BIS_UBL_CREDITNOTE`
# n'est pas concerné : il reste PLANNED, sans marqueur.
# (Historique R15-b. Depuis R19, l'avoir Peppol BIS déclare la même condition
# R004 et le seul processus Billing 01 : voir le bloc « R19 ».)
#
# Note du 19/11/2026 (R17) — le point (2) ci-dessus (artefact UN/CEFACT CII D22B)
# reste l'historique de R4. La référence V1.2.5 retient `CII_D16B_INVOICE` comme
# sixième profil V1 : il remplace `CII_D22B_INVOICE` dans ce registre (D22B est
# archivé, jamais activé comme profil supplémentaire). Voir le bloc « R17 ».

_NO_MARKERS: dict = {
    "marker_combination_policy": MarkerCombinationPolicy.ALL_REQUIRED,
    "required_marker_ids": (),
    "optional_marker_ids": (),
    "forbidden_marker_ids": (),
    "detection_markers": (),
    "forbidden_markers": (),
    "normative_source_refs": (),
    "composite_marker_expression": None,
}

# Sources qualifiées correctif R4 (hash/artefact/règle Schematron examinés localement) :
AIFE_BASE_INVOICE_XSD_SOURCE_REF = (
    "AIFE_FE_V3.1_DGFIP_F1_BASE_UBL_2.1/F1BASE_UBL-invoice-2.1.xsd"
    "_sha256_match_project_schema"
)
AIFE_BASE_CREDITNOTE_XSD_SOURCE_REF = (
    "AIFE_FE_V3.1_DGFIP_F1_BASE_UBL_2.1/F1BASE_UBL-CreditNote-2.1.xsd"
    "_sha256_match_project_schema"
)
# R17 (19/11/2026) — UN/CEFACT Cross Industry Invoice D16B, sous-ensemble SCRDM
# distribué par CEN/TC 434 (validation EN 16931 1.3.16), variante NON couplée.
# XSD : dossier distribué entier (54 fichiers) copié à l'octet sous
# schemas/cii_d16b_scrdm_uncoupled/, licence EUPL 1.2 jointe. Inventaire
# runtime (resources/resources_inventory.csv) : le schéma principal (activé) et
# ses trois imports — les seuls fichiers réellement chargés, hachés à chaque
# chargement de l'inventaire. Les 50 autres fichiers du dossier (listes de codes
# que la variante non couplée n'importe pas) sont seulement copiés : leurs
# empreintes sont tenues par schemas/cii_d16b_scrdm_uncoupled/MANIFEST_SHA256.csv
# (54 lignes), que seuls les tests lisent. Le schéma principal déclare
# `xsd:schema/@version="100.D16B"`. Cette référence remplace celle de
# l'artefact UNECE D22B (R4), archivée avec le profil D22B.
#
# Sélection : le namespace CII « :100 » est commun à D16B et D22B et la
# structure seule ne prouve pas la version. Le profil ne déclare donc AUCUN
# marqueur de détection : la détection d'un document CII ne le reconnaît jamais
# (jamais de D16B par défaut, jamais de version déduite du namespace). Il n'est
# appliqué que sur cible explicite, après contrôle de la déclaration de
# spécification du document (profiles/resolution_context.py, politique
# « cible explicite obligatoire » ; pipeline/validator.py).
CII_D16B_XSD_SOURCE_REF = (
    "CEN_TC434_EN16931_VALIDATION_1.3.16/cii/schema/D16B SCRDM (Subset)/uncoupled clm/CII/"
    "uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd"
    "_sha256_b9798aafcba039d0630f0015ffae5092a1758bf924d19d97b6bf0bf9d95f22a0"
    "_xsd_schema_version_100.D16B"
)
PEPPOL_PROFILEID_SOURCE_REF = (
    "PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL.sch_R001_R007_profile_variable"
    "_PARTIAL_ProfileID_only_NOT_a_sufficient_combination_R004_CustomizationID_missing"
)

# Valeurs exactes de cbc:ProfileID identifiées dans la variable Schematron officielle
# "profile" (PEPPOL-EN16931-UBL.sch, règles R001/R007) — connaissance conservée en
# documentation uniquement (voir rapport correctif n°2). NON déclarées comme
# ProfileMarkerDefinition : ProfileID seul n'est pas la combinaison suffisante
# exigée par le Schematron (CustomizationID/R004 manquant, non représentable).
# urn:fdc:peppol.eu:2017:poacc:billing:01:1.0
# urn:peppol:france:billing:regulated
# urn:peppol:france:billing:non-regulated
# urn:peppol:bis:billing_with_response
# (Historique R4. Depuis R15-b, ces quatre valeurs sont déclarées pour
# PEPPOL_BIS_UBL_INVOICE, avec la condition R004 : voir le bloc « R15-b ».)

# R13 (HD-P02-08, INC-7) — EN16931 Core UBL CreditNote. XSD : fermeture OASIS
# UBL 2.1 CreditNote (14 fichiers) copiée sous schemas/oasis_ubl_2_1/, octets
# identiques au paquet officiel (inventaire). Marqueur : cbc:CustomizationID
# enfant direct de la racine, valeur exacte, sensible à la casse, sans
# normalisation (déclaration du validateur CEN 1.3.16 et exemples officiels) ;
# valeur contractuelle du profil strict de cette V1, pas une preuve universelle
# EN 16931 (HD-P02-04 g). La racine CreditNote est exigée par la compatibilité
# de type documentaire ; cbc:ProfileID n'est pas discriminant.
EN16931_UBL_CREDITNOTE_XSD_SOURCE_REF = (
    "OASIS_UBL_2.1_os-UBL-2.1/xsd/maindoc/UBL-CreditNote-2.1.xsd"
    "_sha256_match_official_package"
)
EN16931_UBL_CREDITNOTE_MARKER_SOURCE_REF = (
    "CEN_TC434_EN16931_VALIDATION_1.3.16_buildconfig-ubl.xml_and_official_examples"
    "_CustomizationID_urn:cen.eu:en16931:2017_EXACT"
)
EN16931_UBL_CREDITNOTE_CUSTOMIZATION_MARKER_ID = "MK_EN16931_UBL_CN_CUSTOMIZATIONID_EXACT"
_EN16931_UBL_CREDITNOTE_CUSTOMIZATION_MARKER = ProfileMarkerDefinition(
    marker_id=EN16931_UBL_CREDITNOTE_CUSTOMIZATION_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value="urn:cen.eu:en16931:2017",
    match_mode=MarkerMatchMode.EXACT,
    source_id="CEN_TC434_EN16931_VALIDATION_UBL",
    source_version="1.3.16",
)

# R15 — EN16931 Core UBL Invoice. XSD : schéma principal OASIS UBL 2.1 Invoice
# copié sous schemas/oasis_ubl_2_1/maindoc/ (octets identiques au paquet
# officiel, inventaire), même fermeture d'imports que le schéma CreditNote.
# Marqueur : même valeur exacte de cbc:CustomizationID que l'avoir (contrat
# MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT du catalogue P01), enfant direct de
# la racine, sensible à la casse, sans normalisation ; la racine Invoice
# discrimine le type de document ; cbc:ProfileID n'est pas discriminant. Une
# valeur préfixée (Peppol « #compliant# », etc.) n'appartient pas à ce profil.
EN16931_UBL_INVOICE_XSD_SOURCE_REF = (
    "OASIS_UBL_2.1_os-UBL-2.1/xsd/maindoc/UBL-Invoice-2.1.xsd"
    "_sha256_match_official_package"
)
EN16931_UBL_INVOICE_MARKER_SOURCE_REF = (
    "CEN_TC434_EN16931_VALIDATION_1.3.16_buildconfig-ubl.xml_and_official_examples"
    "_CustomizationID_urn:cen.eu:en16931:2017_EXACT"
)
EN16931_UBL_INVOICE_CUSTOMIZATION_MARKER_ID = "MK_EN16931_UBL_INV_CUSTOMIZATIONID_EXACT"
_EN16931_UBL_INVOICE_CUSTOMIZATION_MARKER = ProfileMarkerDefinition(
    marker_id=EN16931_UBL_INVOICE_CUSTOMIZATION_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value="urn:cen.eu:en16931:2017",
    match_mode=MarkerMatchMode.EXACT,
    source_id="CEN_TC434_EN16931_VALIDATION_UBL",
    source_version="1.3.16",
)

# R15-b (18/11/2026) — Peppol BIS Billing 3.0.21, facture UBL 2.1.
# Source : PEPPOL-EN16931-UBL.sch, release 3.0.21 (SHA-256 62e5b67892f12755352d
# 78b06f63229a02cc2eccc748677c56efbc8dbcb336e3), lue, jamais exécutée ni copiée.
# XSD : le même schéma OASIS UBL 2.1 Invoice que la facture EN 16931 (même
# fichier, même empreinte ; ligne d'inventaire propre au profil).
#
# Reconnaissance (décision BT-24 : « PREFIX + format »), sur les enfants directs
# de la racine Invoice — les deux conditions officielles sont exigées :
#
#   R004 (ligne 269 du .sch), cbc:CustomizationID :
#     starts-with(normalize-space(cbc:CustomizationID/text()), P)
#     and not(contains(normalize-space(cbc:CustomizationID/text()), '::'))
#   avec P = 'urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0'
#
#   R001/R007 (variable $profile, ligne 18 du .sch), cbc:ProfileID :
#     normalize-space(/*/cbc:ProfileID) est l'un des quatre identifiants de
#     processus ci-dessous.
#
# Traduction sur la valeur brute lue par le détecteur (aucune normalisation en
# amont ; MarkerMatchMode.REGEX est évalué par `fullmatch`) :
#   - normalize-space ne retire et ne réduit que les quatre espaces XML (espace,
#     tabulation, retour chariot, saut de ligne) ; P n'en contient aucun. Donc
#     « la valeur normalisée commence par P » équivaut à « la valeur privée de
#     ses espaces XML de tête commence par P » : `[ \t\r\n]*` puis P échappé ;
#   - normalize-space ne sépare ni ne rapproche deux caractères qui ne sont pas
#     des espaces XML : « la valeur normalisée contient '::' » équivaut à « la
#     valeur brute contient '::' ». Ni les espaces de tête ni P ne contiennent
#     '::', et P se termine par « 0 » : il suffit que la suite n'en contienne
#     pas, `(?:(?!::)[\s\S])*` ([\s\S] : tout caractère, saut de ligne compris) ;
#   - P et les quatre identifiants de processus ne contiennent aucun espace XML :
#     « normalize-space(valeur) = identifiant » équivaut à « la valeur, privée de
#     ses espaces XML de bord, est l'identifiant ».
# Un suffixe après P (extension « #conformant#… ») est donc admis, comme par
# R004 ; la valeur observée est conservée telle quelle par la détection. Un
# espace insécable n'est pas un espace XML : il n'est jamais retiré.
PEPPOL_BIS_INVOICE_XSD_SOURCE_REF = (
    "OASIS_UBL_2.1_os-UBL-2.1/xsd/maindoc/UBL-Invoice-2.1.xsd"
    "_sha256_match_official_package"
)
PEPPOL_BIS_INVOICE_MARKERS_SOURCE_REF = (
    "PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL.sch"
    "_sha256_62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3"
    "_R004_CustomizationID_starts-with_and_no_double_colon"
    "_AND_R001_R007_profile_variable_ProfileID"
)
PEPPOL_BIS_SOURCE_ID = "OPENPEPPOL_BIS_BILLING_PEPPOL-EN16931-UBL.sch"
PEPPOL_BIS_SOURCE_VERSION = "3.0.21"
PEPPOL_BIS_CUSTOMIZATION_PREFIX = (
    "urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0"
)
# Valeurs de la variable officielle $profile, dans l'ordre du .sch.
PEPPOL_BIS_PROCESS_IDS: tuple[str, ...] = (
    "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0",
    "urn:peppol:france:billing:regulated",
    "urn:peppol:france:billing:non-regulated",
    "urn:peppol:bis:billing_with_response",
)
_XML_SPACES = r"[ \t\r\n]*"
PEPPOL_BIS_CUSTOMIZATION_REGEX = (
    _XML_SPACES + re.escape(PEPPOL_BIS_CUSTOMIZATION_PREFIX) + r"(?:(?!::)[\s\S])*"
)
# Marqueur interdit : complément exact de l'expression R004 ci-dessus — toute
# valeur PRÉSENTE de cbc:CustomizationID qui ne correspond pas entièrement à
# l'expression R004 (`(?!(?:R004)\Z)` : aucune correspondance de R004 jusqu'à
# la fin de la valeur ; `[\s\S]*` : la valeur entière). R004 est une assertion
# fatale : un document dont l'identifiant de spécification est présent et ne la
# satisfait pas n'est positivement pas une facture Peppol BIS. Il est exclu du
# profil et aucune preuve partielle n'est conservée, même si son cbc:ProfileID
# est un identifiant de processus Peppol (contrat de détection, vecteurs V03,
# V04, V05, V15 : UNKNOWN_PROFILE). Rien n'est inventé : c'est la négation de
# la même assertion officielle. Un cbc:CustomizationID absent n'est pas une
# valeur : le marqueur interdit ne s'applique pas (preuve partielle possible) ;
# un cbc:CustomizationID en double n'est pas évaluable (preuve insuffisante).
PEPPOL_BIS_CUSTOMIZATION_NOT_R004_REGEX = (
    r"(?!(?:" + PEPPOL_BIS_CUSTOMIZATION_REGEX + r")\Z)[\s\S]*"
)
PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER_ID = "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_R004"
PEPPOL_BIS_INVOICE_NOT_R004_MARKER_ID = "MK_PEPPOL_BIS_UBL_INV_CUSTOMIZATIONID_NOT_R004"
PEPPOL_BIS_INVOICE_PROFILE_MARKER_IDS: tuple[str, ...] = (
    "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_01",
    "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_REGULATED",
    "MK_PEPPOL_BIS_UBL_INV_PROFILEID_FRANCE_NON_REGULATED",
    "MK_PEPPOL_BIS_UBL_INV_PROFILEID_BILLING_WITH_RESPONSE",
)
_PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER = ProfileMarkerDefinition(
    marker_id=PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value=PEPPOL_BIS_CUSTOMIZATION_REGEX,
    match_mode=MarkerMatchMode.REGEX,
    source_id=PEPPOL_BIS_SOURCE_ID,
    source_version=PEPPOL_BIS_SOURCE_VERSION,
)
_PEPPOL_BIS_INVOICE_NOT_R004_MARKER = ProfileMarkerDefinition(
    marker_id=PEPPOL_BIS_INVOICE_NOT_R004_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value=PEPPOL_BIS_CUSTOMIZATION_NOT_R004_REGEX,
    match_mode=MarkerMatchMode.REGEX,
    source_id=PEPPOL_BIS_SOURCE_ID,
    source_version=PEPPOL_BIS_SOURCE_VERSION,
)
_PEPPOL_BIS_INVOICE_PROFILE_MARKERS: tuple[ProfileMarkerDefinition, ...] = tuple(
    ProfileMarkerDefinition(
        marker_id=marker_id,
        marker_type=MarkerType.PROFILE_ID,
        value=_XML_SPACES + re.escape(process_id) + _XML_SPACES,
        match_mode=MarkerMatchMode.REGEX,
        source_id=PEPPOL_BIS_SOURCE_ID,
        source_version=PEPPOL_BIS_SOURCE_VERSION,
    )
    for marker_id, process_id in zip(PEPPOL_BIS_INVOICE_PROFILE_MARKER_IDS, PEPPOL_BIS_PROCESS_IDS)
)

# R19 (21/11/2026) — Peppol BIS Billing 3.0.21, avoir UBL 2.1 (acte P04).
# Même source que la facture (bloc « R15-b » ci-dessus), lue et jamais exécutée
# ni copiée. Reconnaissance sur les enfants directs de la racine CreditNote :
#   - cbc:CustomizationID : exactement la même expression R004 (« PREFIX +
#     format », décision BT-24), sous un identifiant de marqueur propre à
#     l'avoir ; son complément exact (marqueur interdit) exclut positivement du
#     profil tout document dont l'identifiant de spécification est présent et ne
#     satisfait pas R004 (Self-Billing, valeur EN 16931 stricte, « aunz »…) ;
#   - cbc:ProfileID : support local limité au processus de facturation
#     Billing 01, premier identifiant de la variable officielle $profile
#     (contrat WP07 R19-D.3/D.4 ; avenant d'exécution R15–R20 §3.6). Les trois
#     autres identifiants de $profile ne sont PAS des marqueurs de ce profil :
#     un avoir qui en porte un est hors de la capacité locale, ce qui ne le rend
#     pas invalide au regard de Peppol (diagnostic du moteur,
#     pipeline/validator.py). Aucune extension de cette liste sans preuves et
#     tests (R19-D.4).
# XSD : le même schéma OASIS UBL 2.1 CreditNote que l'avoir EN 16931 (même
# fichier, même empreinte ; ligne d'inventaire propre au profil). Parser et
# modèle : ceux de l'avoir de R13, inchangés. Le code de type d'avoir (BT-3)
# n'intervient pas dans la reconnaissance ; la liste P0101 de l'artefact
# Peppol (réserve A3) n'est ni copiée ni contrôlée.
PEPPOL_BIS_CREDITNOTE_XSD_SOURCE_REF = (
    "OASIS_UBL_2.1_os-UBL-2.1/xsd/maindoc/UBL-CreditNote-2.1.xsd"
    "_sha256_match_official_package"
)
PEPPOL_BIS_CREDITNOTE_MARKERS_SOURCE_REF = (
    "PEPPOL_BIS_BILLING_3.0.21_PEPPOL-EN16931-UBL.sch"
    "_sha256_62e5b67892f12755352d78b06f63229a02cc2eccc748677c56efbc8dbcb336e3"
    "_R004_CustomizationID_starts-with_and_no_double_colon"
    "_AND_profile_variable_ProfileID_BILLING_01_ONLY_local_support"
)
PEPPOL_BIS_CREDITNOTE_PROCESS_IDS: tuple[str, ...] = PEPPOL_BIS_PROCESS_IDS[:1]
PEPPOL_BIS_CREDITNOTE_PROCESS_IDS_OUTSIDE_LOCAL_SUPPORT: tuple[str, ...] = PEPPOL_BIS_PROCESS_IDS[1:]
PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID = "MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_R004"
PEPPOL_BIS_CREDITNOTE_NOT_R004_MARKER_ID = "MK_PEPPOL_BIS_UBL_CN_CUSTOMIZATIONID_NOT_R004"
PEPPOL_BIS_CREDITNOTE_PROFILE_MARKER_IDS: tuple[str, ...] = ("MK_PEPPOL_BIS_UBL_CN_PROFILEID_BILLING_01",)
_PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER = ProfileMarkerDefinition(
    marker_id=PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value=PEPPOL_BIS_CUSTOMIZATION_REGEX,
    match_mode=MarkerMatchMode.REGEX,
    source_id=PEPPOL_BIS_SOURCE_ID,
    source_version=PEPPOL_BIS_SOURCE_VERSION,
)
_PEPPOL_BIS_CREDITNOTE_NOT_R004_MARKER = ProfileMarkerDefinition(
    marker_id=PEPPOL_BIS_CREDITNOTE_NOT_R004_MARKER_ID,
    marker_type=MarkerType.CUSTOMIZATION_ID,
    value=PEPPOL_BIS_CUSTOMIZATION_NOT_R004_REGEX,
    match_mode=MarkerMatchMode.REGEX,
    source_id=PEPPOL_BIS_SOURCE_ID,
    source_version=PEPPOL_BIS_SOURCE_VERSION,
)
_PEPPOL_BIS_CREDITNOTE_PROFILE_MARKERS: tuple[ProfileMarkerDefinition, ...] = tuple(
    ProfileMarkerDefinition(
        marker_id=marker_id,
        marker_type=MarkerType.PROFILE_ID,
        value=_XML_SPACES + re.escape(process_id) + _XML_SPACES,
        match_mode=MarkerMatchMode.REGEX,
        source_id=PEPPOL_BIS_SOURCE_ID,
        source_version=PEPPOL_BIS_SOURCE_VERSION,
    )
    for marker_id, process_id in zip(PEPPOL_BIS_CREDITNOTE_PROFILE_MARKER_IDS, PEPPOL_BIS_CREDITNOTE_PROCESS_IDS)
)


def _profile(**overrides: object) -> ProfileDefinition:
    values: dict = dict(_NO_MARKERS)
    values.update(overrides)
    return ProfileDefinition(**values)  # type: ignore[arg-type]


_PROFILES: tuple[ProfileDefinition, ...] = (
    _profile(
        profile_id="AIFE_BASE_UBL_INVOICE",
        label="AIFE BASE — Facture UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="AIFE_BASE_INVOICE_SCHEMA",
        declared_rulesets=("AIFE_BASE_INVOICE_V3_19",),
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.FULL_PIPELINE,
        normative_source_refs=(AIFE_BASE_INVOICE_XSD_SOURCE_REF,),
    ),
    _profile(
        profile_id="AIFE_BASE_UBL_CREDITNOTE",
        label="AIFE BASE — Avoir UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="AIFE_BASE_CREDITNOTE_SCHEMA",
        declared_rulesets=("EN16931_CORE_CREDITNOTE", "AIFE_BASE_CREDITNOTE"),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.FULL_PIPELINE,
        normative_source_refs=(AIFE_BASE_CREDITNOTE_XSD_SOURCE_REF,),
    ),
    _profile(
        profile_id="AIFE_FULL_UBL_INVOICE",
        label="AIFE FULL — Facture UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="AIFE_FULL_INVOICE_SCHEMA",
        declared_rulesets=("EN16931_CORE_INVOICE", "AIFE_FULL_INVOICE"),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.FULL_PIPELINE,
    ),
    _profile(
        profile_id="AIFE_FULL_UBL_CREDITNOTE",
        label="AIFE FULL — Avoir UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="AIFE_FULL_CREDITNOTE_SCHEMA",
        declared_rulesets=("EN16931_CORE_CREDITNOTE", "AIFE_FULL_CREDITNOTE"),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.FULL_PIPELINE,
    ),
    _profile(
        profile_id="EN16931_CORE_UBL_INVOICE",
        label="EN16931 Core — Facture UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="EN16931_UBL_INVOICE_SCHEMA",
        declared_rulesets=("EN16931_CORE_INVOICE",),
        # R15 : support technique livré jusqu'au parsing (détection par
        # marqueur exact, schéma OASIS UBL 2.1 Invoice, lecture du document).
        # R16-a, lot 1 : le ruleset EN16931_CORE_INVOICE exécute un premier
        # lot de règles ; plafond SEMANTIC_RULES. Support partiel : jamais
        # SUPPORTED, la conformité publiée ne porte que sur les règles
        # réellement exécutées.
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.SEMANTIC_RULES,
        required_marker_ids=(EN16931_UBL_INVOICE_CUSTOMIZATION_MARKER_ID,),
        detection_markers=(_EN16931_UBL_INVOICE_CUSTOMIZATION_MARKER,),
        normative_source_refs=(
            EN16931_UBL_INVOICE_XSD_SOURCE_REF,
            EN16931_UBL_INVOICE_MARKER_SOURCE_REF,
        ),
    ),
    _profile(
        profile_id="EN16931_CORE_UBL_CREDITNOTE",
        label="EN16931 Core — Avoir UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="EN16931_UBL_CREDITNOTE_SCHEMA",
        declared_rulesets=("EN16931_CORE_CREDITNOTE",),
        # R13 : support technique livré jusqu'au parsing. R14, lot 1 : le
        # ruleset EN16931_CORE_CREDITNOTE exécute un premier lot de règles ;
        # plafond SEMANTIC_RULES. Support partiel : jamais SUPPORTED, la
        # conformité publiée ne porte que sur les règles réellement exécutées.
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.SEMANTIC_RULES,
        required_marker_ids=(EN16931_UBL_CREDITNOTE_CUSTOMIZATION_MARKER_ID,),
        detection_markers=(_EN16931_UBL_CREDITNOTE_CUSTOMIZATION_MARKER,),
        normative_source_refs=(
            EN16931_UBL_CREDITNOTE_XSD_SOURCE_REF,
            EN16931_UBL_CREDITNOTE_MARKER_SOURCE_REF,
        ),
    ),
    _profile(
        profile_id="PEPPOL_BIS_UBL_INVOICE",
        label="Peppol BIS Billing — Facture UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="PEPPOL_BIS_INVOICE_SCHEMA",
        declared_rulesets=("EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"),
        # R15-b : support technique livré jusqu'au parsing (reconnaissance par
        # les deux marqueurs officiels, schéma OASIS UBL 2.1 Invoice, lecture du
        # document). Aucune règle métier n'est exécutée à cette étape, y compris
        # celles de EN16931_CORE_INVOICE : plafond PARSED, conformité non
        # évaluée. Support partiel : jamais SUPPORTED.
        # R16-b, lot 1 : la composition déclarée s'exécute — les règles de
        # EN16931_CORE_INVOICE, puis un premier lot de règles de
        # PEPPOL_BIS_INVOICE ; plafond SEMANTIC_RULES. Support partiel : la
        # conformité publiée ne porte que sur les règles réellement exécutées.
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.SEMANTIC_RULES,
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
        # Le marqueur CustomizationID est aussi déclaré « requis » : une cible
        # explicite ne complète jamais un profil que la détection n'a pas reconnu.
        required_marker_ids=(PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER_ID,),
        detection_markers=(
            _PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER,
        ) + _PEPPOL_BIS_INVOICE_PROFILE_MARKERS,
        # R004 fatale : un identifiant de spécification présent qui ne la
        # satisfait pas exclut positivement le document de ce profil.
        forbidden_marker_ids=(PEPPOL_BIS_INVOICE_NOT_R004_MARKER_ID,),
        forbidden_markers=(_PEPPOL_BIS_INVOICE_NOT_R004_MARKER,),
        composite_marker_expression=CompositeMarkerExpression(
            all_of=(PEPPOL_BIS_INVOICE_CUSTOMIZATION_MARKER_ID,),
            any_of=PEPPOL_BIS_INVOICE_PROFILE_MARKER_IDS,
            source_ref=PEPPOL_BIS_INVOICE_MARKERS_SOURCE_REF,
            source_version=PEPPOL_BIS_SOURCE_VERSION,
        ),
        normative_source_refs=(
            PEPPOL_PROFILEID_SOURCE_REF,
            PEPPOL_BIS_INVOICE_XSD_SOURCE_REF,
            PEPPOL_BIS_INVOICE_MARKERS_SOURCE_REF,
        ),
    ),
    _profile(
        profile_id="PEPPOL_BIS_UBL_CREDITNOTE",
        label="Peppol BIS Billing — Avoir UBL",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="PEPPOL_BIS_CREDITNOTE_SCHEMA",
        declared_rulesets=("EN16931_CORE_CREDITNOTE", "PEPPOL_BIS_CREDITNOTE"),
        # R19 : support technique livré jusqu'au parsing (reconnaissance par les
        # deux marqueurs officiels, processus Billing 01 seul ; schéma OASIS
        # UBL 2.1 CreditNote ; lecture par le parser de l'avoir de R13). Aucune
        # règle métier n'est exécutée à cette étape, y compris celles de
        # EN16931_CORE_CREDITNOTE : plafond PARSED, conformité non évaluée.
        # Support partiel : jamais SUPPORTED. Avant R19 : PLANNED, plafond
        # FULL_PIPELINE, aucun marqueur, schéma non inventorié.
        # R20, lot 1 : la composition déclarée s'exécute — les règles de
        # EN16931_CORE_CREDITNOTE (celles de l'avoir EN 16931, une seule fois),
        # puis un premier lot de règles de PEPPOL_BIS_CREDITNOTE ; plafond
        # SEMANTIC_RULES. Support partiel : la conformité publiée ne porte que
        # sur les règles réellement exécutées.
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.SEMANTIC_RULES,
        marker_combination_policy=MarkerCombinationPolicy.COMPOSITE,
        # Le marqueur CustomizationID est aussi déclaré « requis » : une cible
        # explicite ne complète jamais un avoir que la détection n'a pas reconnu.
        required_marker_ids=(PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID,),
        detection_markers=(
            _PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER,
        ) + _PEPPOL_BIS_CREDITNOTE_PROFILE_MARKERS,
        # R004 fatale : un identifiant de spécification présent qui ne la
        # satisfait pas exclut positivement le document de ce profil.
        forbidden_marker_ids=(PEPPOL_BIS_CREDITNOTE_NOT_R004_MARKER_ID,),
        forbidden_markers=(_PEPPOL_BIS_CREDITNOTE_NOT_R004_MARKER,),
        composite_marker_expression=CompositeMarkerExpression(
            all_of=(PEPPOL_BIS_CREDITNOTE_CUSTOMIZATION_MARKER_ID,),
            any_of=PEPPOL_BIS_CREDITNOTE_PROFILE_MARKER_IDS,
            source_ref=PEPPOL_BIS_CREDITNOTE_MARKERS_SOURCE_REF,
            source_version=PEPPOL_BIS_SOURCE_VERSION,
        ),
        normative_source_refs=(
            PEPPOL_PROFILEID_SOURCE_REF,
            PEPPOL_BIS_CREDITNOTE_XSD_SOURCE_REF,
            PEPPOL_BIS_CREDITNOTE_MARKERS_SOURCE_REF,
        ),
    ),
    _profile(
        profile_id="OASIS_UBL_INVOICE",
        label="OASIS/UBL générique — Facture",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="OASIS_UBL_INVOICE_SCHEMA",
        declared_rulesets=("UBL_BASIC_STRUCTURE",),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.XSD_ONLY,
    ),
    _profile(
        profile_id="OASIS_UBL_CREDITNOTE",
        label="OASIS/UBL générique — Avoir",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="OASIS_UBL_CREDITNOTE_SCHEMA",
        declared_rulesets=("UBL_BASIC_STRUCTURE",),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.XSD_ONLY,
    ),
    _profile(
        # R17 : remplace en place `CII_D22B_INVOICE` (archivé). Avant R17 :
        # profil D22B, PLANNED, plafond FULL_PIPELINE, sans schéma inventorié.
        profile_id="CII_D16B_INVOICE",
        label="UN/CEFACT CII D16B — Facture",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.CII_D16B,
        document_type=DocumentType.INVOICE,
        schema_ref="CII_D16B_INVOICE_SCHEMA",
        declared_rulesets=("EN16931_CORE_CII_INVOICE", "CII_D16B_INVOICE"),
        # R17 : support technique livré jusqu'au parsing (cible explicite
        # obligatoire, schéma D16B non couplé, lecture du document). Aucune
        # règle métier n'est exécutée à cette étape : plafond PARSED,
        # conformité non évaluée. Support partiel : jamais SUPPORTED. Aucun
        # marqueur de détection (voir le bloc « R17 » plus haut).
        # R18, lot 1 : le ruleset EN16931_CORE_CII_INVOICE exécute un premier
        # lot de règles ; plafond SEMANTIC_RULES (avant : PARSED). Support
        # partiel : la conformité publiée ne porte que sur les règles réellement
        # exécutées. Le second ruleset déclaré reste vide et désactivé.
        profile_status=ProfileStatus.PARTIALLY_SUPPORTED,
        max_validation_level=ValidationLevel.SEMANTIC_RULES,
        normative_source_refs=(CII_D16B_XSD_SOURCE_REF,),
    ),
    _profile(
        profile_id="FACTURX_CII",
        label="Factur-X — Facture CII embarquée",
        container_format=ContainerFormat.FACTURX_PDF_A3,
        syntax=SyntaxType.CII,
        syntax_version=SyntaxVersion.UNKNOWN,
        document_type=DocumentType.INVOICE,
        schema_ref="FACTURX_CII_SCHEMA",
        declared_rulesets=("EN16931_CORE_CII_INVOICE", "FACTURX_CII"),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.FULL_PIPELINE,
    ),
    _profile(
        profile_id="UBL_GENERIC_INVOICE",
        label="Fallback UBL générique — Facture",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.INVOICE,
        schema_ref="UBL_GENERIC_INVOICE_SCHEMA",
        declared_rulesets=(),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.XSD_ONLY,
    ),
    _profile(
        profile_id="UBL_GENERIC_CREDITNOTE",
        label="Fallback UBL générique — Avoir",
        container_format=ContainerFormat.XML,
        syntax=SyntaxType.UBL,
        syntax_version=SyntaxVersion.UBL_2_1,
        document_type=DocumentType.CREDIT_NOTE,
        schema_ref="UBL_GENERIC_CREDITNOTE_SCHEMA",
        declared_rulesets=(),
        profile_status=ProfileStatus.PLANNED,
        max_validation_level=ValidationLevel.XSD_ONLY,
    ),
)

_PROFILES_BY_ID: dict[str, ProfileDefinition] = {p.profile_id: p for p in _PROFILES}

# Outcomes techniques non enregistrables (guide §9.9) : jamais des profile_id.
UNKNOWN_OUTCOME_CODES: tuple[str, ...] = (
    "UNKNOWN_UBL_PROFILE",
    "UNKNOWN_CII_PROFILE",
    "UNKNOWN_PROFILE",
)


def get_profile(profile_id: str) -> ProfileDefinition:
    profile = _PROFILES_BY_ID.get(profile_id)
    if profile is None:
        raise KeyError("PROFILE_NOT_REGISTERED")
    return profile


def list_profiles() -> tuple[ProfileDefinition, ...]:
    return _PROFILES


# ============================================================
# Contrôles de compatibilité réutilisables — correctif R4 §3.A/§3.B
# ============================================================
# Combinaisons conteneur/syntaxe et syntaxe/version autorisées par les contrats
# déjà déclarés (guide §1.3/§2.2) : aucune restriction concurrente inventée ici,
# seulement l'exclusion des combinaisons structurellement impossibles.
#
# Correctif R4 n°2 §5 : la table est exhaustive sur tous les `ContainerFormat`
# existants. Une clé absente ne doit jamais valoir autorisation implicite.
# Correctif R4 n°3 §3.A : `PDF_WITH_EMBEDDED_CII` est structurellement
# compatible avec CII (PDF contenant un XML CII embarqué), jamais avec UBL ;
# ceci dépend de la nature structurelle du conteneur, pas de l'usage réel par
# un profil canonique du registry (aucun ne l'utilise encore). `IMAGE`,
# `PDF_GENERIC` et `UNKNOWN` restent des états/conteneurs de détection sans
# syntaxe autorisée (ensemble vide explicite, pas une absence de clé).
_ALLOWED_CONTAINER_SYNTAXES: dict[ContainerFormat, frozenset[SyntaxType]] = {
    ContainerFormat.XML: frozenset({SyntaxType.UBL, SyntaxType.CII}),
    ContainerFormat.FACTURX_PDF_A3: frozenset({SyntaxType.CII}),
    ContainerFormat.PDF_WITH_EMBEDDED_CII: frozenset({SyntaxType.CII}),
    ContainerFormat.PDF_GENERIC: frozenset(),
    ContainerFormat.IMAGE: frozenset(),
    ContainerFormat.UNKNOWN: frozenset(),
}
_ALLOWED_SYNTAX_VERSIONS: dict[SyntaxType, frozenset[SyntaxVersion]] = {
    SyntaxType.UBL: frozenset({SyntaxVersion.UBL_2_1}),
    SyntaxType.CII: frozenset(
        {SyntaxVersion.CII_D16B, SyntaxVersion.CII_D22B, SyntaxVersion.UNKNOWN}
    ),
}


def check_container_syntax_compatible(profile: ProfileDefinition) -> None:
    """Rejette une combinaison conteneur/syntaxe non explicitement autorisée.
    Une clé absente de la table ne vaut jamais autorisation (correctif R4 n°2)."""
    allowed = _ALLOWED_CONTAINER_SYNTAXES.get(profile.container_format, frozenset())
    if profile.syntax not in allowed:
        raise ValueError("PROFILE_CONTAINER_SYNTAX_INCOMPATIBLE")


def check_syntax_version_compatible(profile: ProfileDefinition) -> None:
    """Rejette une version de syntaxe qui n'appartient pas à sa famille syntaxique."""
    allowed = _ALLOWED_SYNTAX_VERSIONS.get(profile.syntax)
    if allowed is not None and profile.syntax_version not in allowed:
        raise ValueError("PROFILE_SYNTAX_VERSION_INCOMPATIBLE")


def check_ruleset_compatible_with_profile(
    profile: ProfileDefinition, ruleset: RulesetDefinition
) -> None:
    """Rejette un ruleset déclaré dont la syntaxe, le type documentaire ou la liste
    `compatible_profile_ids` n'autorise pas explicitement ce profil (guide §9.10)."""
    if profile.syntax not in ruleset.syntaxes:
        raise ValueError("DECLARED_RULESET_SYNTAX_INCOMPATIBLE")
    if profile.document_type not in ruleset.document_types:
        raise ValueError("DECLARED_RULESET_DOCUMENT_TYPE_INCOMPATIBLE")
    if profile.profile_id not in ruleset.compatible_profile_ids:
        raise ValueError("DECLARED_RULESET_PROFILE_NOT_COMPATIBLE")


# ============================================================
# Gate SUPPORTED — refus conservateur par défaut, faute de mécanisme autorisé
# prouvant la livraison (correctif R4 n°4 §3, sur la base des correctifs n°2/3)
# ============================================================
# check_supported_profile_requirements() vérifie d'abord tout ce qui est
# représenté et exploitable dans les contrats R4 actuels :
#
#   - Schéma actif : ResourceDescriptor déclaré, activé, ET physiquement
#     présent/hashé correctement (ResourceDescriptor.validate()) — enabled=True
#     seul ne prouve jamais qu'un fichier existe réellement.
#   - Tous les rulesets déclarés (pas un seul) existent dans le registre et
#     sont compatibles avec le profil (ordre du profil conservé).
#   - Pour SEMANTIC_RULES/FULL_PIPELINE : chaque ruleset déclaré est activé et
#     porte au moins un identifiant d'implémentation.
#   - Dès PARSED : chaque ruleset *déclaré* porte des métadonnées parser/modèle
#     non vides. Un profil PARSED sans aucun ruleset déclaré n'est PAS rejeté
#     pour ce seul motif (correctif R4 n°3 §3.B) : le registre ne peut pas
#     exiger un ruleset métier simplement pour vérifier des métadonnées qui
#     n'existent que sur un ruleset.
#   - Code lists référencées par un ruleset déclaré : activées ET physiquement
#     présentes/hashées correctement (CodeListDescriptor.validate()).
#
# `parser_id`, `model_type` et `implementation_ids` restent des déclarations,
# jamais des preuves d'exécution runtime. Le registry ne certifie ni samples,
# ni résultats de tests, ni fidélité du rapport, ni approbation d'activation.
#
# Décision du correctif n°4 : dans cette fondation, AUCUNE candidature
# SUPPORTED n'est acceptée sur la seule réussite des contrôles statiques
# ci-dessus. Une fois ceux-ci passés (aucune erreur spécifique applicable), la
# candidature est refusée avec le code stable
# `SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE` : aucun mécanisme autorisé
# dans ce périmètre n'établit la disponibilité runtime réelle du parser/modèle,
# l'existence de samples, un résultat de test réellement exécuté pour ce
# profil, la fidélité du rapport de validation ou une approbation
# d'activation (gate de livraison CONF-06/DEC-04, guide §2.9.2, distincte de
# ce registry). Cette restriction bloque volontairement toute promotion
# SUPPORTED tant qu'aucune livraison expressément autorisée n'apporte ces
# preuves ; sa levée future n'est ni décrite ni implémentée ici.

# Niveaux cibles qui exigent que TOUS les rulesets déclarés soient réellement
# activés et implémentés (pas un seul parmi plusieurs).
_LEVELS_REQUIRING_EXECUTABLE_RULESET = (
    ValidationLevel.SEMANTIC_RULES,
    ValidationLevel.FULL_PIPELINE,
)
# Niveaux cibles qui exigent au moins une preuve déclarative de parser/modèle
# sur chaque ruleset *déclaré* (dès PARSED). Ne rend pas obligatoire la
# déclaration d'un ruleset au seul motif d'atteindre ce niveau (§3.B).
_LEVELS_REQUIRING_PARSER_MODEL_PROOF = (
    ValidationLevel.PARSED,
    ValidationLevel.SEMANTIC_RULES,
    ValidationLevel.FULL_PIPELINE,
)


def check_supported_profile_requirements(
    profile: ProfileDefinition,
    inventory: ResourceInventory,
    ruleset_lookup: Mapping[str, RulesetDefinition],
    *,
    project_root: Path | None = None,
) -> None:
    """N'accepte jamais une candidature SUPPORTED (correctif R4 n°4 §3) : les
    contrôles statiques ci-dessus doivent d'abord réussir (sinon l'erreur
    spécifique correspondante est levée), puis la candidature est refusée par
    construction avec `SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE`, faute
    de mécanisme autorisé prouvant la disponibilité runtime du parser/modèle,
    les samples ou les résultats de tests (gate CONF-06/DEC-04, hors périmètre
    de ce module)."""
    if profile.profile_status is not ProfileStatus.SUPPORTED:
        return

    root = project_root if project_root is not None else _PROJECT_ROOT

    if not profile.schema_ref:
        raise ValueError("SUPPORTED_PROFILE_MISSING_ACTIVE_SCHEMA")
    resource = inventory.resources.get(profile.schema_ref)
    if resource is None or not resource.enabled:
        raise ValueError("SUPPORTED_PROFILE_MISSING_ACTIVE_SCHEMA")
    resource.validate(root)

    needs_ruleset_execution = profile.max_validation_level in _LEVELS_REQUIRING_EXECUTABLE_RULESET
    needs_parser_model_proof = profile.max_validation_level in _LEVELS_REQUIRING_PARSER_MODEL_PROOF

    if needs_ruleset_execution and not profile.declared_rulesets:
        raise ValueError("SUPPORTED_PROFILE_MISSING_RULESETS")

    for ruleset_id in profile.declared_rulesets:
        ruleset = ruleset_lookup.get(ruleset_id)
        if ruleset is None:
            raise ValueError("SUPPORTED_PROFILE_RULESET_UNKNOWN")

        if needs_ruleset_execution:
            if not ruleset.enabled:
                raise ValueError("SUPPORTED_PROFILE_RULESET_NOT_ENABLED")
            if not ruleset.implementation_ids:
                raise ValueError("SUPPORTED_PROFILE_RULESET_IMPLEMENTATION_MISSING")

        if needs_parser_model_proof:
            if not ruleset.required_parser_ids:
                raise ValueError("SUPPORTED_PROFILE_PARSER_NOT_DECLARED")
            if not ruleset.required_model_types:
                raise ValueError("SUPPORTED_PROFILE_MODEL_TYPE_NOT_DECLARED")

        for code_list_id in ruleset.code_list_refs:
            code_list = inventory.code_lists.get(code_list_id)
            if code_list is None or not code_list.enabled:
                raise ValueError("SUPPORTED_PROFILE_CODE_LIST_MISSING")
            code_list.validate(root)

    # Tous les contrôles statiques applicables ont réussi : refus conservateur
    # final, faute de preuve de livraison exploitable (voir décision ci-dessus).
    raise ValueError("SUPPORTED_PROFILE_DELIVERY_EVIDENCE_UNAVAILABLE")


def _validate_profile_set(profiles: tuple[ProfileDefinition, ...]) -> None:
    """Logique de validation par profil, partagée par `validate_registry()` et
    par les tests qui doivent exercer le même chemin de code avec une fixture
    invalide injectée (correctif R4 n°2 §5), sans dupliquer la logique."""
    seen_ids: set[str] = set()
    seen_schema_refs: dict[str, str] = {}
    ruleset_lookup = {r.ruleset_id: r for r in list_rulesets()}
    inventory = load_resource_inventory()

    for profile in profiles:
        if profile.profile_id in seen_ids:
            raise ValueError("PROFILE_ID_DUPLICATE")
        seen_ids.add(profile.profile_id)

        if profile.profile_id in UNKNOWN_OUTCOME_CODES:
            raise ValueError("OUTCOME_CODE_MUST_NOT_BE_REGISTERED")

        if not profile.schema_ref:
            raise ValueError("SCHEMA_REF_REQUIRED")
        existing_owner = seen_schema_refs.get(profile.schema_ref)
        if existing_owner is not None and existing_owner != profile.profile_id:
            raise ValueError("SCHEMA_REF_NOT_UNIQUE")
        seen_schema_refs[profile.schema_ref] = profile.profile_id

        if profile.document_type is DocumentType.UNKNOWN:
            raise ValueError("PROFILE_DOCUMENT_TYPE_MUST_BE_KNOWN")
        if profile.syntax is SyntaxType.UNKNOWN:
            raise ValueError("PROFILE_SYNTAX_MUST_BE_KNOWN")

        check_container_syntax_compatible(profile)
        check_syntax_version_compatible(profile)

        for ruleset_id in profile.declared_rulesets:
            ruleset = ruleset_lookup.get(ruleset_id)
            if ruleset is None:
                raise ValueError("DECLARED_RULESET_UNKNOWN")
            check_ruleset_compatible_with_profile(profile, ruleset)

        # PLANNED sans source qualifiée : ensembles de marqueurs forcés vides
        # (miroir de profiles.models.ProfileDefinition.__post_init__). PLANNED
        # avec normative_source_refs non vide : des marqueurs sourcés et
        # cohérents avec le contrat R3 restent autorisés (correctif R4 §3.C).
        if profile.profile_status is ProfileStatus.PLANNED and not profile.normative_source_refs:
            if (
                profile.detection_markers
                or profile.forbidden_markers
                or profile.required_marker_ids
                or profile.optional_marker_ids
                or profile.forbidden_marker_ids
                or profile.composite_marker_expression is not None
            ):
                raise ValueError("PLANNED_PROFILE_WITHOUT_SOURCE_MUST_HAVE_EMPTY_MARKERS")

        # R17 : un profil « à cible explicite obligatoire » ne déclare aucun
        # marqueur — la détection ne doit jamais pouvoir le reconnaître seule
        # (jamais de version CII déduite du document).
        if profile.profile_id in EXPLICIT_TARGET_REQUIRED_PROFILE_IDS and (
            profile.detection_markers
            or profile.forbidden_markers
            or profile.required_marker_ids
            or profile.optional_marker_ids
            or profile.forbidden_marker_ids
            or profile.composite_marker_expression is not None
        ):
            raise ValueError("EXPLICIT_TARGET_PROFILE_MUST_NOT_DECLARE_MARKERS")

        check_supported_profile_requirements(profile, inventory, ruleset_lookup)


def validate_registry() -> None:
    """Vérifie unicité/cohérence des profils déclarés. Lève ValueError au premier défaut."""
    if len(_PROFILES) != 14:
        raise ValueError("REGISTRY_PROFILE_COUNT_INVALID")
    _validate_profile_set(_PROFILES)
