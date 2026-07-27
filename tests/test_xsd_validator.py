# tests/test_xsd_validator.py
# Tests unitaires de la validation XSD
# Version finale — sans doublons

import os
import pytest
from pipeline.xsd_validator import (
    validate_xsd,
    XsdValidationResult,
    _detect_document_type,
)

from pipeline.xsd_validator import (
    _enhance_xsd_recommendation_v35a,
    _XSD_UNEXPECTED_TAG,
    _XSD_MISSING_REQUIRED_TAG,
    _XSD_INVALID_STRUCTURE,
    _XSD_UNKNOWN,
    _extract_xsd_tags,
)

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def get_fixture(filename):
    return os.path.join(FIXTURES_DIR, filename)


# ============================================================
# TESTS ORIGINAUX — inchangés, doivent rester verts
# ============================================================

def test_facture_valide_passe_xsd():
    """Une facture UBL valide doit passer le XSD sans erreur."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert isinstance(result, XsdValidationResult)
    assert result.is_valid is True
    assert len(result.errors) == 0


def test_facture_invalide_echoue_xsd():
    """Une facture avec structure incorrecte doit échouer au XSD."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.is_valid is False
    assert len(result.errors) > 0


def test_erreur_xsd_a_code_irr_syntax():
    """Chaque erreur XSD doit avoir le code officiel IRR_SYNTAX."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    for error in result.errors:
        assert error.code == "IRR_SYNTAX"


def test_erreur_xsd_a_message_non_vide():
    """Chaque erreur XSD doit avoir un message explicatif."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    for error in result.errors:
        assert error.message != ""


def test_has_errors_vrai_si_invalide():
    """has_errors() doit retourner True si la facture est invalide."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors() is True


def test_has_errors_faux_si_valide():
    """has_errors() doit retourner False si la facture est valide."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert result.has_errors() is False


# ============================================================
# NOUVEAUX TESTS — détection du type de document
# ============================================================

def test_invoice_detecte_type_correct():
    """Une Invoice UBL doit être détectée comme 'Invoice'."""
    doc_type, xsd_path = _detect_document_type(get_fixture("valid_ubl.xml"))
    assert doc_type == "Invoice"
    assert xsd_path is not None
    assert "invoice" in xsd_path.lower()


def test_cii_detecte_type_inconnu():
    """Un fichier CII doit être détecté comme 'Unknown'."""
    doc_type, xsd_path = _detect_document_type(get_fixture("valid_cii.xml"))
    assert doc_type == "Unknown"
    assert xsd_path is None


def test_creditnote_detecte_type_correct():
    """Un CreditNote doit être détecté comme 'CreditNote'."""
    doc_type, xsd_path = _detect_document_type(
        get_fixture("creditnote_ubl.xml")
    )
    assert doc_type == "CreditNote"


def test_creditnote_retourne_unsupported_document_type():
    """
    Un CreditNote sans XSD disponible doit retourner
    UNSUPPORTED_DOCUMENT_TYPE et non IRR_SYNTAX.
    """
    result = validate_xsd(get_fixture("creditnote_ubl.xml"))
    assert result.is_valid is False
    assert result.document_type == "CreditNote"
    assert result.xsd_used is None
    codes = [e.code for e in result.errors]
    assert "UNSUPPORTED_DOCUMENT_TYPE" in codes
    assert "IRR_SYNTAX" not in codes


def test_creditnote_message_explicatif():
    """L'erreur UNSUPPORTED_DOCUMENT_TYPE doit avoir un message clair."""
    result = validate_xsd(get_fixture("creditnote_ubl.xml"))
    assert result.has_errors()
    err = result.errors[0]
    assert "CreditNote" in err.message
    assert err.message != ""


# ============================================================
# NOUVEAUX TESTS — champs xsd_used et document_type
# ============================================================

def test_invoice_valide_xsd_used_renseigne():
    """Une Invoice valide doit avoir xsd_used renseigné."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert result.xsd_used is not None
    assert result.xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    assert result.document_type == "Invoice"


def test_invoice_valide_document_type_renseigne():
    """Une Invoice valide doit avoir document_type = 'Invoice'."""
    result = validate_xsd(get_fixture("valid_ubl.xml"))
    assert result.document_type == "Invoice"


def test_invoice_invalide_xsd_used_renseigne():
    """Une Invoice invalide doit quand même avoir xsd_used renseigné."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.xsd_used is not None
    assert result.xsd_used == "F1BASE_UBL-invoice-2.1.xsd"
    assert result.has_errors()


# ============================================================
# NOUVEAUX TESTS — déduplication des erreurs
# ============================================================

def test_erreurs_xsd_dedupliquees():
    """
    Les erreurs XSD répétées doivent être dédupliquées.
    Pas deux entrées avec exactement le même code + path + message.
    """
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors()
    seen = set()
    for err in result.errors:
        key = f"{err.code}|{err.path}|{err.message[:80]}"
        assert key not in seen, f"Erreur dupliquée : {key}"
        seen.add(key)


def test_erreurs_xsd_ont_champ_occurrences():
    """Chaque erreur XSD doit avoir le champ occurrences >= 1."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors()
    for err in result.errors:
        assert hasattr(err, "occurrences")
        assert isinstance(err.occurrences, int)
        assert err.occurrences >= 1


def test_erreurs_xsd_ont_champ_ligne():
    """Chaque erreur XSD doit avoir le champ line (int ou None)."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors()
    for err in result.errors:
        assert hasattr(err, "line")
        assert err.line is None or isinstance(err.line, int)


def test_erreurs_xsd_ont_champ_colonne():
    """Chaque erreur XSD doit avoir le champ column (int ou None)."""
    result = validate_xsd(get_fixture("invalid_syntax.xml"))
    assert result.has_errors()
    for err in result.errors:
        assert hasattr(err, "column")
        assert err.column is None or isinstance(err.column, int)


# ============================================================
# NOUVEAUX TESTS — pipeline complet
# ============================================================

def test_pipeline_creditnote_retourne_unsupported():
    """
    Via le pipeline complet, un CreditNote doit retourner
    UNSUPPORTED_DOCUMENT_TYPE et non IRR_TYPE ni IRR_SYNTAX.
    """
    from pipeline.validator import validate_invoice
    rapport = validate_invoice(
        get_fixture("creditnote_ubl.xml"),
        output_dir="reports/json/test"
    )
    assert rapport["code_statut"] == 251
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "UNSUPPORTED_DOCUMENT_TYPE" in codes
    assert "IRR_SYNTAX" not in codes
    assert "IRR_TYPE"   not in codes


def test_pipeline_invoice_valide_passe():
    """Via le pipeline complet, une Invoice valide doit retourner 250."""
    from pipeline.validator import validate_invoice
    rapport = validate_invoice(
        get_fixture("valid_ubl.xml"),
        output_dir="reports/json/test"
    )
    assert rapport["code_statut"] == 250
    assert rapport["document_type"] == "Invoice"
    assert rapport["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"


def test_pipeline_invoice_invalide_xsd_retourne_irr_syntax():
    """
    Via le pipeline complet, une Invoice XSD invalide
    doit retourner IRR_SYNTAX avec xsd_used renseigné.
    """
    from pipeline.validator import validate_invoice
    rapport = validate_invoice(
        get_fixture("invalid_syntax.xml"),
        output_dir="reports/json/test"
    )
    assert rapport["code_statut"] == 251
    codes = [e["code"] for e in rapport["erreurs"]]
    assert "IRR_SYNTAX" in codes
    assert rapport["xsd_used"] == "F1BASE_UBL-invoice-2.1.xsd"


class TestEnhanceXsdRecommendationV35A1:
    """Tests pour _enhance_xsd_recommendation_v35a (V3.5-A1)."""

    def test_precise_cbc_unchanged(self):
        rec = "Ajouter cbc:IssueDate \u00e0 l\u2019emplacement attendu."
        assert _enhance_xsd_recommendation_v35a(
            rec, "Informations g\u00e9n\u00e9rales", _XSD_MISSING_REQUIRED_TAG
        ) == rec

    def test_precise_cac_unchanged(self):
        rec = "V\u00e9rifier la position de cac:AccountingSupplierParty dans la facture."
        assert _enhance_xsd_recommendation_v35a(
            rec, "Bloc vendeur", _XSD_UNEXPECTED_TAG
        ) == rec

    def test_precise_ext_unchanged(self):
        rec = "V\u00e9rifier la position de ext:UBLExtensions dans la facture."
        assert _enhance_xsd_recommendation_v35a(
            rec, "Informations g\u00e9n\u00e9rales", _XSD_UNEXPECTED_TAG
        ) == rec

    def test_ajouter_ou_repositionner_unchanged(self):
        rec = "Ajouter ou repositionner cbc:ID \u00e0 l\u2019emplacement attendu dans la structure XML."
        assert _enhance_xsd_recommendation_v35a(
            rec, "Informations g\u00e9n\u00e9rales", _XSD_MISSING_REQUIRED_TAG
        ) == rec

    def test_unexpected_tag_with_zone_enriched(self):
        rec = (
            "D\u00e9placer ou supprimer la balise indiqu\u00e9e selon la structure "
            "attendue par le profil AIFE BASE."
        )
        expected = (
            "V\u00e9rifier la structure de la zone Bloc vendeur"
            " : la balise indiqu\u00e9e semble non autoris\u00e9e ou mal plac\u00e9e"
            " \u00e0 cet emplacement selon le profil AIFE BASE."
        )
        assert _enhance_xsd_recommendation_v35a(
            rec, "Bloc vendeur", _XSD_UNEXPECTED_TAG
        ) == expected

    def test_missing_required_tag_with_zone_enriched(self):
        rec = (
            "Ajouter la balise obligatoire manquante \u00e0 l\u2019emplacement attendu "
            "dans la structure Invoice selon le sch\u00e9ma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
        )
        expected = (
            "V\u00e9rifier la structure de la zone Informations fiscales"
            " : une balise obligatoire semble absente ou mal positionn\u00e9e"
            " selon le profil AIFE BASE."
        )
        assert _enhance_xsd_recommendation_v35a(
            rec, "Informations fiscales", _XSD_MISSING_REQUIRED_TAG
        ) == expected

    def test_invalid_structure_v34a_dynamic_enriched(self):
        rec = (
            "V\u00e9rifier l\u2019ordre des balises XML dans la zone Moyens de paiement"
            " selon la structure attendue du profil AIFE BASE."
        )
        expected = (
            "V\u00e9rifier la structure de la zone Moyens de paiement"
            " selon l\u2019ordre attendu par le profil AIFE BASE."
        )
        assert _enhance_xsd_recommendation_v35a(
            rec, "Moyens de paiement", _XSD_INVALID_STRUCTURE
        ) == expected

    def test_xsd_unknown_unchanged(self):
        rec = (
            "V\u00e9rifier l\u2019ordre des balises XML dans la section indiqu\u00e9e"
            " selon le sch\u00e9ma F1BASE_UBL-invoice-2.1.xsd (AIFE v3.1)."
        )
        assert _enhance_xsd_recommendation_v35a(
            rec, "Bloc vendeur", _XSD_UNKNOWN
        ) == rec

    def test_zone_none_unchanged(self):
        rec = (
            "D\u00e9placer ou supprimer la balise indiqu\u00e9e selon la structure "
            "attendue par le profil AIFE BASE."
        )
        assert _enhance_xsd_recommendation_v35a(
            rec, None, _XSD_UNEXPECTED_TAG
        ) == rec

    def test_non_whitelist_rec_unchanged(self):
        rec = "Contr\u00f4ler manuellement la structure XML du document."
        assert _enhance_xsd_recommendation_v35a(
            rec, "Bloc vendeur", _XSD_UNEXPECTED_TAG
        ) == rec


# ─── Classe fake locale pour V3.6 ────────────────────────────────────
class _FakeXsdError:
    def __init__(self, message=None, reason=None):
        self.message = message
        self.reason  = reason


_NS_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
_NS_CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
_NS_EXT = "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"


class TestExtractXsdTagsV36:
    """Tests unitaires pour _extract_xsd_tags (V3.6)."""

    def test_expected_double_quote(self):
        err = _FakeXsdError(message='Attribute minOccurs "cbc:ID" is not valid')
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected == "cbc:ID"

    def test_expected_single_quote(self):
        err = _FakeXsdError(message="Attribute minOccurs 'cbc:ID' is not valid")
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected == "cbc:ID"

    def test_found_double_quote(self):
        err = _FakeXsdError(
            message='"cac:PartyLegalEntity" is not an element of the element list'
        )
        found, expected = _extract_xsd_tags(err)
        assert found    == "cac:PartyLegalEntity"
        assert expected is None

    def test_found_single_quote(self):
        err = _FakeXsdError(
            message="'cac:PartyLegalEntity' is not an element of the element list"
        )
        found, expected = _extract_xsd_tags(err)
        assert found    == "cac:PartyLegalEntity"
        assert expected is None

    def test_namespace_cbc(self):
        err = _FakeXsdError(
            message=f"Attribute minOccurs {{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}}ID is not valid"
        )
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected == "cbc:ID"

    def test_namespace_cac(self):
        err = _FakeXsdError(
            message=(
                f"{{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}}PartyLegalEntity"
                " is not an element of the element list"
            )
        )
        found, expected = _extract_xsd_tags(err)
        assert found    == "cac:PartyLegalEntity"
        assert expected is None

    def test_namespace_ext(self):
        err = _FakeXsdError(
            message=(
                f"{{urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2}}UBLExtensions"
                " is not an element of the element list"
            )
        )
        found, expected = _extract_xsd_tags(err)
        assert found    == "ext:UBLExtensions"
        assert expected is None

    def test_ambiguous_expected(self):
        err = _FakeXsdError(
            message='Attribute minOccurs "cbc:ID" "cbc:Name" is not valid'
        )
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None

    def test_ambiguous_found(self):
        err = _FakeXsdError(
            message=(
                '"cac:Tag1" is not an element of the element list, '
                '"cac:Tag2" is not an element of the element list'
            )
        )
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None

    def test_no_reliable_value(self):
        err = _FakeXsdError(message="Some unrelated XML error without known context")
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None

    def test_from_reason_only(self):
        err = _FakeXsdError(
            message=None,
            reason='Attribute minOccurs "cbc:ID" is not valid',
        )
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected == "cbc:ID"

    def test_cross_source_ambiguity(self):
        err = _FakeXsdError(
            message='Attribute minOccurs "cbc:ID" is not valid',
            reason='Attribute minOccurs "cbc:Name" is not valid',
        )
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None

    def test_unknown_namespace_expected(self):
        err = _FakeXsdError(message=f"Attribute minOccurs {{urn:example:unknown:namespace}}Foo is not valid")
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None

    def test_unknown_namespace_found(self):
        err = _FakeXsdError(message=f"{{urn:example:unknown:namespace}}Foo is not an element of the element list")
        found, expected = _extract_xsd_tags(err)
        assert found    is None
        assert expected is None


class TestEnhanceXsdRecommendationV37:
    """Tests V3.7 : recommandations XSD professionnelles par zone m\u00e9tier."""

    def test_bloc_vendeur_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Bloc vendeur selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure du bloc vendeur"
            " : les informations d\u2019identification, d\u2019adresse"
            " et de statut fiscal du vendeur doivent respecter"
            " l\u2019ordre attendu par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "Bloc vendeur", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_bloc_acheteur_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Bloc acheteur selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure du bloc acheteur"
            " : les informations d\u2019identification, d\u2019adresse"
            " et de statut fiscal de l\u2019acheteur doivent respecter"
            " l\u2019ordre attendu par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "Bloc acheteur", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_informations_fiscales_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Informations fiscales selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure des informations fiscales"
            " : les montants, cat\u00e9gories et taux de TVA"
            " doivent \u00eatre plac\u00e9s selon l\u2019ordre attendu"
            " par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "Informations fiscales", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_tva_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone TVA selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure des informations fiscales"
            " : les montants, cat\u00e9gories et taux de TVA"
            " doivent \u00eatre plac\u00e9s selon l\u2019ordre attendu"
            " par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "TVA", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_totaux_facture_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Totaux de la facture selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure des totaux de la facture"
            " : les montants de totalisation doivent \u00eatre"
            " pr\u00e9sents et plac\u00e9s selon l\u2019ordre attendu"
            " par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "Totaux de la facture", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_ligne_facture_invalid_structure(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Ligne de facture selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure de la ligne de facture"
            " : les informations de quantit\u00e9, prix, taxe"
            " et article doivent respecter l\u2019ordre attendu"
            " par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(rec, "Ligne de facture", _XSD_INVALID_STRUCTURE)
        assert result == expected
        assert "xsd:sequence" not in result

    def test_zone_non_prevue_uses_fallback(self):
        rec = "V\u00e9rifier l\u2019ordre des balises XML dans la zone Zone de r\u00e9f\u00e9rence inconnue selon la structure attendue du profil AIFE BASE."
        expected = (
            "V\u00e9rifier la structure de la zone Zone de r\u00e9f\u00e9rence inconnue"
            " selon l\u2019ordre attendu par le profil AIFE BASE."
        )
        result = _enhance_xsd_recommendation_v35a(
            rec, "Zone de r\u00e9f\u00e9rence inconnue", _XSD_INVALID_STRUCTURE
        )
        assert result == expected
        assert "xsd:sequence" not in result


# ============================================================
# TESTS : filet défensif — entité DTD non gérée par xmlschema
# ============================================================
# validate_xsd() est appelée ici DIRECTEMENT (hors du pipeline complet et
# donc hors du rejet DOCTYPE de l'Input Handler), pour prouver que le filet
# défensif protège aussi un appel indépendant de cette fonction.

def test_validate_xsd_filet_defensif_convertit_exception_en_irr_syntax(tmp_path):
    """
    Un ParseError levé par schema.iter_errors() (entité externe non résolue)
    doit être converti en résultat IRR_SYNTAX contrôlé, jamais en exception
    remontant hors de validate_xsd().
    """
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
    chemin = tmp_path / "filet_defensif_entite_externe.xml"
    chemin.write_text(contenu, encoding="utf-8")

    result = validate_xsd(str(chemin))

    assert result.is_valid is False
    assert result.has_errors() is True
    codes = [e.code for e in result.errors]
    assert "IRR_SYNTAX" in codes