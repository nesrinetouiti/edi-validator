# -*- coding: utf-8 -*-
"""Service historique AIFE BASE et facture d'un autre profil reconnu (contrat R9).

Contrat (docs/multiprofile/R9_SAFE_MULTIPROFILE_ORCHESTRATION.md, §3) : « a
profile positively resolved by detection must be the target itself » ; tout
autre cas est « a controlled refusal produced by the schema resolver », sans
validation XSD, sans parser, sans règle, et la cible demandée « is never
downgraded to an automatic choice of another profile ».

Une facture que la détection réelle reconnaît comme une facture Peppol BIS
n'est donc ni contrôlée par le service AIFE BASE (ni schéma AIFE, ni règle
AIFE), ni confiée d'office au profil Peppol (aucun repli) : le service répond
par un refus contrôlé, avec un message qui dit ce que le document est et
comment le faire contrôler.

Les attendus sont écrits à la main d'après ce contrat ; ils ne sont jamais
régénérés à partir du résultat du moteur. La détection n'est pas modifiée.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import validator
from pipeline.parser_resolver import PARSER_BINDINGS
from pipeline.validator import LEGACY_AIFE_BASE_INVOICE_SERVICE, validate_document, validate_invoice
from profiles.detector import detect_document
from profiles.models import DetectionReason, ResolutionReason
from profiles.registry import list_profiles
from profiles.resolution_context import ValidationTargetContext
from rules import dispatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PEPPOL_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_peppol"
EN_FIX = PROJECT_ROOT / "tests" / "fixtures" / "invoice_en16931"
REAL = PROJECT_ROOT / "data" / "real_cases" / "peppol"
AIFE_INVOICE = PROJECT_ROOT / "data" / "valid" / "ubl_valide_complet.xml"
PEPPOL_LIKE_NOT_RECOGNISED = PROJECT_ROOT / "data" / "a10_tests" / "external" / "peppol_ubl_example_01.xml"

AIFE = "AIFE_BASE_UBL_INVOICE"
PEPPOL = "PEPPOL_BIS_UBL_INVOICE"
EN16931 = "EN16931_CORE_UBL_INVOICE"

# Factures que la détection réelle reconnaît comme Peppol BIS : les deux entrées
# de l'oracle V3 concernées, les autres exemples officiels du projet, et les
# quatre processus de la liste fermée.
RECOGNISED = [
    REAL / "valid" / "base-example.xml",
    REAL / "edge" / "base-negative-inv-correction.xml",
    REAL / "valid" / "Allowance-example.xml",
    REAL / "valid" / "vat-category-E.xml",
    PEPPOL_FIX / "pep_valide_processus_01.xml",
    PEPPOL_FIX / "pep_valide_processus_france_regulated.xml",
    PEPPOL_FIX / "pep_valide_processus_france_non_regulated.xml",
    PEPPOL_FIX / "pep_valide_processus_02_reponse.xml",
]

# Texte publié, écrit à la main : ni identifiant de profil, ni nom de balise.
REFUSAL_MESSAGE = (
    "Ce document est reconnu comme une facture Peppol BIS Billing 3.0. Le contrôle AIFE BASE qui a été demandé "
    "ne s'applique pas à une facture d'un autre profil et n'est jamais imposé à un document qui en indique un "
    "autre. Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées. "
    "Pour le faire contrôler selon le profil qu'il indique, soumettez-le à la validation avec identification "
    "automatique du profil."
)
REFUSAL_RECOMMENDATION = (
    "Vérifiez que le profil et la version indiqués dans le document sont pris en charge et correspondent au "
    "profil demandé, puis relancez la validation."
)


class _Spies:
    """Compte ce qui est réellement exécuté : schémas, parseurs, règles."""

    def __init__(self, monkeypatch):
        self.parsers = {key: 0 for key in PARSER_BINDINGS}
        self.rules = {key: 0 for key in dispatcher.IMPLEMENTATION_BINDINGS}
        self.xsd_paths = []
        self.selected_xsd = []
        bindings = dict(PARSER_BINDINGS)
        for key, function in PARSER_BINDINGS.items():
            if function is not None:
                bindings[key] = self._count(self.parsers, key, function)
        monkeypatch.setattr(validator, "PARSER_BINDINGS", bindings)
        monkeypatch.setattr(dispatcher, "IMPLEMENTATION_BINDINGS", {
            key: self._count(self.rules, key, function)
            for key, function in dispatcher.IMPLEMENTATION_BINDINGS.items()})
        real_xsd = validator.validate_xsd
        real_selected = validator._validate_selected_xsd

        def xsd_spy(accepted, **kwargs):
            self.xsd_paths.append(kwargs.get("xsd_path"))
            return real_xsd(accepted, **kwargs)

        def selected_spy(accepted, xsd_file, *args, **kwargs):
            self.selected_xsd.append(Path(xsd_file).name)
            return real_selected(accepted, xsd_file, *args, **kwargs)

        monkeypatch.setattr(validator, "validate_xsd", xsd_spy)
        monkeypatch.setattr(validator, "_validate_selected_xsd", selected_spy)

    @staticmethod
    def _count(counter, key, function):
        def spy(*args, **kwargs):
            counter[key] += 1
            return function(*args, **kwargs)
        return spy

    def rules_called(self):
        return {key for key, count in self.rules.items() if count}

    def nothing_was_executed(self):
        return (self.xsd_paths == [] and self.selected_xsd == [] and sum(self.parsers.values()) == 0
                and self.rules_called() == set())


def _legacy(path, tmp_path):
    return validate_document(str(path), output_dir=str(tmp_path), service_context=LEGACY_AIFE_BASE_INVOICE_SERVICE)


def _codes(report):
    return [error["code"] for error in report["erreurs"]]


# ============================================================
# Liste fermée
# ============================================================

def test_only_the_en16931_core_profile_is_neutral_for_the_legacy_service():
    """Le marqueur du noyau EN 16931 est porté par les factures AIFE elles-mêmes :
    ce profil seul n'est pas soumis à la détection du service historique. La
    facture Peppol BIS n'y figure plus (fin de la mesure conservatoire)."""
    assert validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS == frozenset({EN16931})
    assert isinstance(validator.LEGACY_SERVICE_NEUTRAL_PROFILE_IDS, frozenset)
    kept = validator._detection_profiles(LEGACY_AIFE_BASE_INVOICE_SERVICE, None)
    all_ids = [profile.profile_id for profile in list_profiles()]
    assert [profile.profile_id for profile in kept] == [i for i in all_ids if i != EN16931]
    assert PEPPOL in {profile.profile_id for profile in kept}
    # Portée : le seul service historique. Sans cible, ou pour toute autre cible, tous les profils.
    assert validator._detection_profiles(None, None) is None
    for other in (PEPPOL, EN16931, "EN16931_CORE_UBL_CREDITNOTE"):
        assert validator._detection_profiles(ValidationTargetContext(profile_id=other), None) is None


# ============================================================
# Refus contrôlé
# ============================================================

@pytest.mark.parametrize("path", RECOGNISED, ids=[path.name for path in RECOGNISED])
def test_legacy_service_refuses_a_recognised_peppol_invoice(monkeypatch, tmp_path, path):
    assert detect_document(path).resolved_profile_id == PEPPOL          # détection réelle, non modifiée
    spies = _Spies(monkeypatch)
    result = _legacy(path, tmp_path)
    trace, report = result.trace, result.report

    # Détecté ≠ demandé ≠ sélectionné.
    assert trace.detected_profile_id == PEPPOL and trace.detection.resolved_profile_id == PEPPOL
    assert trace.detection.reason is None and trace.detection.matched_markers != ()
    assert trace.requested_target == AIFE
    assert trace.selected_profile_id is None
    assert trace.profile_source == validator.PROFILE_SOURCE_LEGACY_SERVICE_CONTEXT
    assert trace.profile.profile_id == AIFE                              # la cible reste la cible demandée
    assert trace.resolution_input is trace.detection                     # aucune détection secondaire
    assert trace.schema_resolution.supported is False and trace.schema_resolution.xsd_path is None
    assert trace.schema_resolution.reason is ResolutionReason.UNSUPPORTED_PROFILE

    # Rien n'est exécuté : ni schéma AIFE, ni schéma Peppol, ni parseur, ni règle. Aucun repli.
    assert spies.nothing_was_executed()
    assert trace.xsd_used is None and trace.parser_used is None and trace.ruleset_used == ()

    # Rapport.
    assert (report["statut"], report["code_statut"], report["nb_erreurs"]) == ("REJETEE", 251, 1)
    assert report["processing_status"] == "UNSUPPORTED_PROFILE"
    assert report["compliance_status"] == "NOT_EVALUATED"                # jamais une non-conformité du document
    assert report["validation_level"] == "DETECTION_ONLY"
    assert report["xsd_status"] == "NOT_RUN" and report["xsd_used"] is None
    assert report["ruleset_used"] == [] and report["sources_validation"] == {}
    assert report["profil"] == "UNSUPPORTED" and report["format_detecte"] == "UBL 2.1"
    (error,) = report["erreurs"]
    assert error["code"] == "UNSUPPORTED_PROFILE" and error["regle"] == "UNSUPPORTED_PROFILE"
    assert error["message"] == REFUSAL_MESSAGE
    assert error["recommandation"] == REFUSAL_RECOMMENDATION
    # Le JSON écrit est le rapport retourné.
    written = json.loads(Path(report["_filepath"]).read_text(encoding="utf-8"))
    assert written == {key: value for key, value in report.items() if key != "_filepath"}


def test_refusal_message_names_no_identifier_and_no_xml_element():
    for forbidden in (PEPPOL, AIFE, "cbc:", "cac:", "CustomizationID", "ProfileID", "UNSUPPORTED", "R9", "BR-"):
        assert forbidden not in REFUSAL_MESSAGE
    assert REFUSAL_MESSAGE.startswith("Ce document est reconnu comme une facture Peppol BIS Billing 3.0.")
    assert "n'a donc pas été contrôlé" in REFUSAL_MESSAGE and "identification automatique du profil" in REFUSAL_MESSAGE


def test_facade_returns_the_same_refusal(tmp_path):
    path = REAL / "valid" / "base-example.xml"
    engine = _legacy(path, tmp_path / "moteur").report
    facade = validate_invoice(str(path), output_dir=str(tmp_path / "facade"))
    drop = ("date_validation", "_filepath")
    assert {k: v for k, v in facade.items() if k not in drop} == {k: v for k, v in engine.items() if k not in drop}
    assert _codes(facade) == ["UNSUPPORTED_PROFILE"] and facade["erreurs"][0]["message"] == REFUSAL_MESSAGE


# ============================================================
# Ce qui ne change pas
# ============================================================

def test_automatic_detection_of_the_same_invoices_is_unchanged(monkeypatch, tmp_path):
    """Sans cible, la facture Peppol est contrôlée selon son profil, comme avant."""
    for index, path in enumerate(RECOGNISED[:2]):
        spies = _Spies(monkeypatch)
        result = validate_document(str(path), output_dir=str(tmp_path / str(index)))
        assert result.trace.selected_profile_id == PEPPOL and result.trace.requested_target is None
        assert result.report["ruleset_used"] == ["EN16931_CORE_INVOICE", "PEPPOL_BIS_INVOICE"]
        assert result.report["code_statut"] == 250
        assert not any(key.startswith(("AIFE", "G")) for key in spies.rules_called() if "INV." not in key)
        monkeypatch.undo()


def test_legacy_service_is_unchanged_for_a_peppol_like_invoice_that_detection_does_not_recognise(monkeypatch, tmp_path):
    """Entrée « legacy_service_peppol_a10_external_01 » de l'oracle V3 : son
    identification n'est pas celle de Peppol BIS Billing 3.0 ; la détection
    ne reconnaît aucun profil, et le service historique la contrôle comme en V3."""
    assert detect_document(PEPPOL_LIKE_NOT_RECOGNISED).resolved_profile_id is None
    spies = _Spies(monkeypatch)
    result = _legacy(PEPPOL_LIKE_NOT_RECOGNISED, tmp_path)
    assert result.trace.detected_profile_id is None
    assert result.trace.detection.reason is DetectionReason.UNKNOWN_PROFILE
    assert result.trace.selected_profile_id == AIFE
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd" and result.report["profil"] == "BASE"
    assert result.report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
    assert [error["regle"] for error in result.report["erreurs"]] == ["G1.24"]
    assert len(spies.xsd_paths) == 1


@pytest.mark.parametrize("name", [
    "pep_marqueur_customization_absent.xml", "pep_marqueur_prefixe_tronque.xml", "pep_processus_absent.xml",
    "pep_processus_inconnu.xml", "pep_marqueur_customization_duplique.xml",
])
def test_legacy_service_is_unchanged_when_the_peppol_identification_is_incomplete(monkeypatch, tmp_path, name):
    """Identification Peppol absente, tronquée, incomplète ou en double : la
    détection ne reconnaît pas le profil ; le service historique n'est pas en
    conflit avec un profil reconnu et répond comme avant (schéma AIFE exécuté)."""
    path = PEPPOL_FIX / name
    assert detect_document(path).resolved_profile_id != PEPPOL
    spies = _Spies(monkeypatch)
    result = _legacy(path, tmp_path)
    assert result.trace.detected_profile_id is None
    assert result.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd" and result.report["profil"] == "BASE"
    assert _codes(result.report) != ["UNSUPPORTED_PROFILE"] and len(spies.xsd_paths) == 1


def test_legacy_service_is_unchanged_for_aife_and_en16931_core_invoices(monkeypatch, tmp_path):
    """Une facture AIFE porte le marqueur du noyau EN 16931 : ce n'est pas un
    autre profil métier, le service historique la contrôle (liste fermée)."""
    spies = _Spies(monkeypatch)
    aife = _legacy(AIFE_INVOICE, tmp_path / "aife")
    assert detect_document(AIFE_INVOICE).resolved_profile_id == EN16931       # détection automatique
    assert aife.trace.detected_profile_id is None                             # service historique : non soumis
    assert aife.report["code_statut"] == 250 and aife.report["ruleset_used"] == ["AIFE_BASE_INVOICE_V3_19"]
    assert aife.report["profil"] == "BASE" and len(spies.xsd_paths) == 1
    core = _legacy(EN_FIX / "inv_en16931_valide.xml", tmp_path / "noyau")
    assert core.trace.detected_profile_id is None and core.report["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"
    assert _codes(core.report) != ["UNSUPPORTED_PROFILE"]


def test_explicit_peppol_target_is_unchanged(tmp_path):
    path = REAL / "valid" / "base-example.xml"
    result = validate_document(str(path), output_dir=str(tmp_path),
                               service_context=ValidationTargetContext(profile_id=PEPPOL))
    assert result.trace.selected_profile_id == PEPPOL and result.report["code_statut"] == 250
    assert result.trace.profile_source == validator.PROFILE_SOURCE_EXPLICIT_TARGET
