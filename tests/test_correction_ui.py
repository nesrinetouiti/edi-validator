"""X2 — contrat de présentation des corrections (préparé pour R32) : cinq actions,
contexte réellement résolu, bouton groupé seulement sans conflit, confirmation des
suppressions, capacité désactivée sans exécution cachée."""
from __future__ import annotations

from dataclasses import replace

from config.settings import Settings
from pipeline.correction_models import CorrectionType
from pipeline.xml_correction import UI_ACTIONS, _with_conflicts, correction_presentation
from tests.test_xml_corrections import (
    APPLY,
    BULK,
    EN_INV,
    derive,
    insert_empty_note,
    only,
    proposals_of,
    reverse_children,
    validate,
)


def test_five_actions_exact_labels():
    assert UI_ACTIONS == ("Voir extrait XML", "Appliquer cette correction", "Appliquer toutes les corrections sûres",
                          "Télécharger XML corrigé", "Ignorer les corrections")


def test_bulk_button_only_without_conflict(tmp_path):
    result = validate(derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal")), tmp_path)
    proposals = proposals_of(result)
    assert correction_presentation(result.report, BULK, proposals)["application_groupee_disponible"] is True
    assert correction_presentation(result.report, APPLY, proposals)["application_groupee_disponible"] is False
    twin = replace(proposals[0], correction_id=proposals[0].correction_id + "-b")
    conflicting = _with_conflicts((proposals[0], twin))
    assert correction_presentation(result.report, BULK, conflicting)["application_groupee_disponible"] is False


def test_destructive_proposal_requires_confirmation(tmp_path):
    result = validate(derive(tmp_path, EN_INV, "note.xml", insert_empty_note("cac:LegalMonetaryTotal")), tmp_path)
    remove = only(result, CorrectionType.REMOVE_TAG)
    (card,) = [c for c in correction_presentation(result.report, BULK, proposals_of(result))["propositions"]
               if c["id"] == remove.correction_id]
    assert card["destructive"] is True and card["confirmation_requise"] is True
    assert correction_presentation(result.report, BULK, proposals_of(result))["application_groupee_disponible"] is False


def test_apply_disabled_shows_proposals_without_application(tmp_path):
    result = validate(derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal")), tmp_path)
    view = correction_presentation(result.report, Settings(xml_correction_enabled=True), proposals_of(result))
    assert view["propositions"] and all(c["applicable"] is False for c in view["propositions"])
    assert view["telechargement_disponible"] is False


def test_master_off_presents_nothing(tmp_path):
    result = validate(derive(tmp_path, EN_INV, "rev.xml", reverse_children("cac:LegalMonetaryTotal")), tmp_path,
                      Settings())
    view = correction_presentation(result.report, Settings())
    assert view["propositions"] == [] and view["application_groupee_disponible"] is False
