# tests/test_resource_inventory.py
# Tests de l'inventaire de ressources (R4) : ResourceDescriptor / ResourceInventory
# du registre canonique §9.2, chargement CSV et rejets contrôlés.

import csv
from pathlib import Path

import pytest

from profiles.registry import (
    ResourceDescriptor,
    ResourceInventory,
    compute_sha256,
    load_resource_inventory,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INVOICE_XSD = "schemas/F1BASE_UBL-invoice-2.1.xsd"
CREDITNOTE_XSD = "schemas/F1BASE_UBL-CreditNote-2.1.xsd"


def test_load_resource_inventory_from_default_csv():
    inventory = load_resource_inventory()
    # R13 (C1) : la fermeture OASIS UBL 2.1 CreditNote est inventoriée — le
    # schéma principal (activé) et ses 13 imports (hachés, jamais sélectionnables).
    # Avant R13 : seules les deux lignes AIFE.
    oasis_imports = {rid for rid in inventory.resources if rid.startswith("OASIS_UBL_2_1_IMPORT_")}
    cii_closure = {rid for rid in inventory.resources if rid.startswith("CEN_CII_D16B_")}
    assert set(inventory.resources) == {
        "AIFE_BASE_INVOICE_SCHEMA",
        "AIFE_BASE_CREDITNOTE_SCHEMA",
        "EN16931_UBL_CREDITNOTE_SCHEMA",
        # R15 : schéma principal OASIS UBL 2.1 Invoice du profil EN16931 Invoice
        # (activé ; même fermeture d'imports, aucune ligne d'import ajoutée).
        "EN16931_UBL_INVOICE_SCHEMA",
        # R15-b — attendu actualisé (avant : ligne absente) : ligne propre au
        # profil PEPPOL_BIS_UBL_INVOICE, pointant sur le même fichier que la
        # facture EN 16931 (aucun schéma ajouté ni modifié).
        "PEPPOL_BIS_INVOICE_SCHEMA",
        # R17 — attendu actualisé (avant : aucune ligne CII) : schéma principal CII D16B (activé) et ses trois
        # imports (hachés, jamais sélectionnables). Correction après revue (première écriture de R17 : 1 + 53
        # lignes, tout le dossier distribué) : les cinquante fichiers que la variante non couplée n'importe pas
        # sont sortis de l'inventaire runtime — chaque ligne est hachée à chaque chargement, pour tous les
        # profils. Ils restent copiés ; leurs empreintes sont tenues par le manifeste du dossier
        # (schemas/cii_d16b_scrdm_uncoupled/MANIFEST_SHA256.csv, vérifié dans tests/test_cii_invoice_d16b.py).
        "CII_D16B_INVOICE_SCHEMA",
        # R19 — attendu actualisé (avant : ligne absente) : ligne propre au profil PEPPOL_BIS_UBL_CREDITNOTE,
        # pointant sur le même fichier que l'avoir EN 16931 (aucun schéma ajouté ni modifié).
        "PEPPOL_BIS_CREDITNOTE_SCHEMA",
    } | oasis_imports | cii_closure
    assert len(oasis_imports) == 13
    assert len(cii_closure) == 3
    # R19 — attendu actualisé (avant : 22) : une ligne de plus, celle de l'avoir Peppol BIS.
    assert len(inventory.resources) == 23          # 18 lignes d'avant R17 + 4 lignes CII + 1 ligne R19
    peppol_cn = inventory.resources["PEPPOL_BIS_CREDITNOTE_SCHEMA"]
    assert peppol_cn.enabled is True and peppol_cn.logical_ref == "PEPPOL_BIS_CREDITNOTE_SCHEMA"
    assert peppol_cn.relative_path == inventory.resources["EN16931_UBL_CREDITNOTE_SCHEMA"].relative_path
    assert peppol_cn.sha256 == inventory.resources["EN16931_UBL_CREDITNOTE_SCHEMA"].sha256
    assert peppol_cn.validate(PROJECT_ROOT).is_file()
    cii_main = inventory.resources["CII_D16B_INVOICE_SCHEMA"]
    assert cii_main.enabled is True and cii_main.logical_ref == "CII_D16B_INVOICE_SCHEMA"
    assert cii_main.relative_path == (
        "schemas/cii_d16b_scrdm_uncoupled/uncefact/data/standard/CrossIndustryInvoice_100pD16B.xsd")
    assert cii_main.sha256 == "b9798aafcba039d0630f0015ffae5092a1758bf924d19d97b6bf0bf9d95f22a0"
    assert cii_main.validate(PROJECT_ROOT).is_file()
    for rid in cii_closure:
        descriptor = inventory.resources[rid]
        assert descriptor.enabled is False
        assert descriptor.relative_path.startswith("schemas/cii_d16b_scrdm_uncoupled/uncefact/data/standard/")
        assert descriptor.logical_ref == "CII_D16B_INVOICE_SCHEMA_IMPORT_CLOSURE"
        assert descriptor.validate(PROJECT_ROOT).is_file()
    assert not any("DISTRIBUTED_SET" in d.logical_ref for d in inventory.resources.values())
    peppol_main = inventory.resources["PEPPOL_BIS_INVOICE_SCHEMA"]
    assert peppol_main.enabled is True and peppol_main.logical_ref == "PEPPOL_BIS_INVOICE_SCHEMA"
    assert peppol_main.relative_path == inventory.resources["EN16931_UBL_INVOICE_SCHEMA"].relative_path
    assert peppol_main.sha256 == inventory.resources["EN16931_UBL_INVOICE_SCHEMA"].sha256
    assert peppol_main.validate(PROJECT_ROOT).is_file()
    assert inventory.resources["AIFE_BASE_INVOICE_SCHEMA"].enabled is True
    assert inventory.resources["AIFE_BASE_CREDITNOTE_SCHEMA"].enabled is False
    main = inventory.resources["EN16931_UBL_CREDITNOTE_SCHEMA"]
    assert main.enabled is True
    assert main.relative_path == "schemas/oasis_ubl_2_1/maindoc/UBL-CreditNote-2.1.xsd"
    assert main.sha256 == "a54651b1225052f811bf2ba01346f13f2454e7cc3e0be290c91dd680dc7b7b1a"
    invoice_main = inventory.resources["EN16931_UBL_INVOICE_SCHEMA"]
    assert invoice_main.enabled is True
    assert invoice_main.relative_path == "schemas/oasis_ubl_2_1/maindoc/UBL-Invoice-2.1.xsd"
    assert invoice_main.sha256 == "40fae8cb436f3a9506d7acce65ba162caef3b0bed4d5cbc0992b2153ded4edf4"
    assert invoice_main.validate(PROJECT_ROOT).is_file()
    for rid in oasis_imports:
        descriptor = inventory.resources[rid]
        assert descriptor.enabled is False
        assert descriptor.relative_path.startswith("schemas/oasis_ubl_2_1/common/")
        assert descriptor.validate(PROJECT_ROOT).is_file()
    # Aucun fichier de la fermeture OASIS ne vit dans schemas/common (XSD AIFE protégés).
    assert not any(d.relative_path.startswith("schemas/common/") for d in inventory.resources.values())


def test_resource_hash_is_verified():
    real_hash = compute_sha256(PROJECT_ROOT / INVOICE_XSD)
    descriptor = ResourceDescriptor(
        resource_id="R1",
        logical_ref="R1",
        relative_path=INVOICE_XSD,
        sha256=real_hash,
        version="2.1",
        source_ref=None,
        enabled=True,
    )
    validated_path = descriptor.validate(PROJECT_ROOT)
    assert validated_path.is_file()


def test_resource_hash_mismatch_is_rejected():
    descriptor = ResourceDescriptor(
        resource_id="R1",
        logical_ref="R1",
        relative_path=INVOICE_XSD,
        sha256="0" * 64,
        version="2.1",
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_HASH_MISMATCH"):
        descriptor.validate(PROJECT_ROOT)


def test_resource_hash_invalid_format_is_rejected():
    descriptor = ResourceDescriptor(
        resource_id="R1",
        logical_ref="R1",
        relative_path=INVOICE_XSD,
        sha256="not-a-hash",
        version="2.1",
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_HASH_INVALID"):
        descriptor.validate(PROJECT_ROOT)


def test_resource_path_outside_project_is_rejected():
    descriptor = ResourceDescriptor(
        resource_id="R1",
        logical_ref="R1",
        relative_path="../outside.xsd",
        sha256="0" * 64,
        version=None,
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(ValueError, match="RESOURCE_PATH_OUTSIDE_PROJECT"):
        descriptor.validate(PROJECT_ROOT)


def test_resource_missing_file_is_rejected():
    descriptor = ResourceDescriptor(
        resource_id="R1",
        logical_ref="R1",
        relative_path="schemas/does_not_exist.xsd",
        sha256="0" * 64,
        version=None,
        source_ref=None,
        enabled=True,
    )
    with pytest.raises(FileNotFoundError, match="RESOURCE_FILE_MISSING"):
        descriptor.validate(PROJECT_ROOT)


def test_get_enabled_raises_for_disabled_resource():
    inventory = load_resource_inventory()
    with pytest.raises(ValueError, match="RESOURCE_NOT_ENABLED"):
        inventory.get_enabled("AIFE_BASE_CREDITNOTE_SCHEMA")


def test_get_enabled_raises_for_unknown_resource():
    inventory = ResourceInventory(resources={})
    with pytest.raises(KeyError, match="RESOURCE_NOT_DECLARED"):
        inventory.get_enabled("NOT_A_REAL_RESOURCE")


def test_get_enabled_returns_active_resource():
    inventory = load_resource_inventory()
    resource = inventory.get_enabled("AIFE_BASE_INVOICE_SCHEMA")
    assert resource.relative_path == INVOICE_XSD


def test_resources_inventory_csv_has_no_absolute_path():
    csv_path = PROJECT_ROOT / "resources" / "resources_inventory.csv"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            path = row["relative_path"]
            assert not Path(path).is_absolute()
            assert not Path(path).drive


def test_load_resource_inventory_rejects_absolute_path(tmp_path):
    real_hash = compute_sha256(PROJECT_ROOT / INVOICE_XSD)
    bad_csv = tmp_path / "bad_inventory.csv"
    bad_csv.write_text(
        "resource_id,logical_ref,relative_path,sha256,version,source_ref,enabled\n"
        f"R1,R1,C:/Windows/absolute.xsd,{real_hash},2.1,,true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="RESOURCE_PATH_ABSOLUTE_REJECTED"):
        load_resource_inventory(bad_csv)


def test_load_resource_inventory_rejects_duplicate_resource_id(tmp_path):
    real_hash = compute_sha256(PROJECT_ROOT / INVOICE_XSD)
    bad_csv = tmp_path / "dup_inventory.csv"
    row = f"R1,R1,{INVOICE_XSD},{real_hash},2.1,,true\n"
    bad_csv.write_text(
        "resource_id,logical_ref,relative_path,sha256,version,source_ref,enabled\n" + row + row,
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="RESOURCE_ID_DUPLICATE"):
        load_resource_inventory(bad_csv)
