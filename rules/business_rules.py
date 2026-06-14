# rules/business_rules.py
# Les 19 règles métier — source : Annexe 7 AIFE v3.1 + EN16931

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import date
import re

from models.invoice import Invoice


# ============================================================
# Structure d'une erreur métier
# ============================================================

@dataclass
class RuleError:
    """
    Représente une violation d'une règle métier.
    Contient tous les champs du rapport JSON final.
    line : numéro de ligne XML si disponible via lxml sourceline.
    """
    code:           str            = "REJ_SEMAN"
    rule_id:        str            = ""
    bt:             str            = ""
    field_name:     str            = ""
    xml_tag:        str            = ""
    received_value: Optional[str]  = None
    expected_value: Optional[str]  = None
    message:        str            = ""
    recommendation: str            = ""
    line:           Optional[int]  = None   # numéro de ligne XML source


# ============================================================
# Listes de référence officielles (Annexe 7 AIFE)
# ============================================================

ALLOWED_INVOICE_TYPES = {
    "380", "381", "384", "386", "389",
    "393", "471", "472", "473", "500",
    "501", "502", "503", "261", "396"
}

ALLOWED_TAX_RATES = {
    0, 2.1, 5.5, 7, 8.5, 10, 13,
    19.6, 20, 20.6, 1.05, 0.9, 1.75, 9.2, 9.6
}

ALLOWED_TAX_CATEGORIES = {"S", "E", "AE", "K", "G", "O", "Z"}


# ============================================================
# Helper — lit la ligne XML depuis invoice.xml_lines
# ============================================================

def _line(invoice: Invoice, key: str) -> Optional[int]:
    """Retourne le numéro de ligne XML pour un champ donné, ou None."""
    return invoice.xml_lines.get(key)


# ============================================================
# RÈGLES DE PRÉSENCE OBLIGATOIRE (BR-1, BR-2, BR-3, BR-5)
# ============================================================

def check_br1(invoice: Invoice) -> List[RuleError]:
    """BR-1 — BT-24 (CustomizationID) doit être présent."""
    errors = []
    if not invoice.customization_id:
        errors.append(RuleError(
            rule_id="BR-1",
            bt="BT-24",
            field_name="Identifiant de spécification",
            xml_tag="cbc:CustomizationID",
            received_value=None,
            message="Le champ BT-24 (CustomizationID) est obligatoire et absent.",
            recommendation=(
                "Ajouter la balise cbc:CustomizationID avec la valeur "
                "'urn:cen.eu:en16931:2017'."
            ),
            line=_line(invoice, "customization_id"),
        ))
    return errors


def check_br2(invoice: Invoice) -> List[RuleError]:
    """BR-2 — BT-1 (numéro de facture) doit être présent."""
    errors = []
    if not invoice.invoice_id:
        errors.append(RuleError(
            rule_id="BR-2",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=None,
            message="Le champ BT-1 (numéro de facture) est obligatoire et absent.",
            recommendation=(
                "Ajouter la balise cbc:ID avec un identifiant unique "
                "de 35 caractères maximum."
            ),
            line=_line(invoice, "invoice_id"),
        ))
    return errors


def check_br3(invoice: Invoice) -> List[RuleError]:
    """BR-3 — BT-2 (date d'émission) doit être présente."""
    errors = []
    if not invoice.issue_date:
        errors.append(RuleError(
            rule_id="BR-3",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value=None,
            message="Le champ BT-2 (date d'émission) est obligatoire et absent.",
            recommendation="Ajouter la balise cbc:IssueDate au format YYYY-MM-DD.",
            line=_line(invoice, "issue_date"),
        ))
    return errors


def check_br5(invoice: Invoice) -> List[RuleError]:
    """BR-5 — BT-5 (code devise) doit être présent."""
    errors = []
    if not invoice.currency_code:
        errors.append(RuleError(
            rule_id="BR-5",
            bt="BT-5",
            field_name="Code devise",
            xml_tag="cbc:DocumentCurrencyCode",
            received_value=None,
            message="Le champ BT-5 (code devise) est obligatoire et absent.",
            recommendation=(
                "Ajouter la balise cbc:DocumentCurrencyCode "
                "avec un code ISO 4217 valide (ex: EUR)."
            ),
            line=_line(invoice, "currency_code"),
        ))
    return errors


# ============================================================
# RÈGLE DE CALCUL TVA (BR-S-9)
# ============================================================

def check_br_s9(invoice: Invoice) -> List[RuleError]:
    """
    BR-S-9 — |BT-117 - (BT-116 × BT-119 / 100)| ≤ 0,01
    """
    errors = []
    line_tva = _line(invoice, "total_tva")

    for i, ts in enumerate(invoice.tax_subtotals):
        if ts.taxable_amount is None or ts.tax_amount is None \
                or ts.tax_rate is None:
            continue
        try:
            base = float(ts.taxable_amount)
            tva  = float(ts.tax_amount)
            taux = float(ts.tax_rate)
        except (TypeError, ValueError):
            continue

        expected   = round(base * taux / 100, 2)
        difference = abs(tva - expected)

        if difference > 0.01:
            errors.append(RuleError(
                rule_id="BR-S-9",
                bt="BT-117",
                field_name="Montant de TVA (ventilation)",
                xml_tag="cbc:TaxAmount (TaxSubtotal)",
                received_value=str(tva),
                expected_value=str(expected),
                message=(
                    f"Montant de TVA (BT-117) incorrect dans la ventilation {i+1} (BG-23). "
                    f"Valeur déclarée : {tva:.2f} €. "
                    f"Valeur calculée : {expected:.2f} €. "
                    f"Base taxable (BT-116) : {base:.2f} €. "
                    f"Taux de TVA (BT-119) : {taux:g} %."
                ),
                recommendation=(
                    "Corriger le montant de TVA en appliquant la formule : "
                    "BT-117 = BT-116 × BT-119 / 100. "
                    f"Calcul détaillé : {base:.2f} × {taux:g} / 100 = {expected:.2f} €."
                ),
                line=line_tva,
            ))
    return errors


# ============================================================
# G1.01 — Type de facture autorisé
# ============================================================

def check_g1_01(invoice: Invoice) -> List[RuleError]:
    """G1.01 — BT-3 doit appartenir à la liste AIFE."""
    errors = []
    if invoice.invoice_type_code is None:
        return errors
    if invoice.invoice_type_code not in ALLOWED_INVOICE_TYPES:
        errors.append(RuleError(
            rule_id="G1.01",
            bt="BT-3",
            field_name="Type de facture",
            xml_tag="cbc:InvoiceTypeCode",
            received_value=invoice.invoice_type_code,
            message=(
                f"Le type de facture '{invoice.invoice_type_code}' "
                f"n'est pas dans la liste officielle autorisée par l'AIFE."
            ),
            recommendation=(
                "Utiliser un code de document autorisé par l\u2019AIFE v3.1 (règle G1.01). "
                "Codes courants : "
                "\u2022 380 (facture commerciale) "
                "\u2022 381 (avoir) "
                "\u2022 384 (facture rectificative) "
                "\u2022 386 (acompte) "
                "La liste complète est disponible dans les spécifications AIFE v3.1."
            ),
            line=_line(invoice, "invoice_type_code"),
        ))
    return errors


# ============================================================
# G1.05 — Format du numéro de facture
# ============================================================

def check_g1_05(invoice: Invoice) -> List[RuleError]:
    """G1.05 — BT-1 : max 35 caractères, pas d'espaces multiples."""
    errors = []
    if invoice.invoice_id is None:
        return errors

    val  = invoice.invoice_id
    line = _line(invoice, "invoice_id")

    if len(val) > 35:
        errors.append(RuleError(
            rule_id="G1.05", bt="BT-1",
            field_name="Numéro de facture", xml_tag="cbc:ID",
            received_value=val,
            message=(
                f"Le numéro de facture dépasse 35 caractères "
                f"({len(val)} caractères reçus)."
            ),
            recommendation="Réduire le numéro de facture à 35 caractères maximum.",
            line=line,
        ))

    if val.strip() == "":
        errors.append(RuleError(
            rule_id="G1.05", bt="BT-1",
            field_name="Numéro de facture", xml_tag="cbc:ID",
            received_value=repr(val),
            message="Le numéro de facture ne peut pas être composé uniquement d'espaces.",
            recommendation="Fournir un identifiant de facture non vide.",
            line=line,
        ))
        return errors

    if val != val.strip():
        errors.append(RuleError(
            rule_id="G1.05", bt="BT-1",
            field_name="Numéro de facture", xml_tag="cbc:ID",
            received_value=repr(val),
            message="Le numéro de facture ne peut pas commencer ou finir par un espace.",
            recommendation="Supprimer les espaces en début et fin du numéro.",
            line=line,
        ))

    if "  " in val:
        errors.append(RuleError(
            rule_id="G1.05", bt="BT-1",
            field_name="Numéro de facture", xml_tag="cbc:ID",
            received_value=val,
            message="Le numéro de facture ne peut pas contenir deux espaces consécutifs.",
            recommendation="Remplacer les doubles espaces par un seul espace.",
            line=line,
        ))

    if not re.compile(r'^[a-zA-Z0-9 \-\+\_\/]+$').match(val):
        errors.append(RuleError(
            rule_id="G1.05", bt="BT-1",
            field_name="Numéro de facture", xml_tag="cbc:ID",
            received_value=val,
            message=(
                "Le numéro de facture contient des caractères non autorisés. "
                "Seuls les caractères alphanumériques et -, +, _, /, espace sont acceptés."
            ),
            recommendation="Supprimer les caractères spéciaux non autorisés.",
            line=line,
        ))

    return errors


# ============================================================
# G1.07 — Date d'émission antérieure ou égale à aujourd'hui
# ============================================================

def check_g1_07(invoice: Invoice) -> List[RuleError]:
    """G1.07 — BT-2 doit être ≤ date du jour."""
    errors = []
    if invoice.issue_date is None:
        return errors
    try:
        issue = date.fromisoformat(invoice.issue_date)
    except ValueError:
        return errors

    today = date.today()
    if issue > today:
        errors.append(RuleError(
            rule_id="G1.07", bt="BT-2",
            field_name="Date d'émission", xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            message=(
                f"La date d'émission (BT-2) '{invoice.issue_date}' est postérieure "
                f"à la date de validation ({today.isoformat()}). "
                f"Une facture ne peut pas avoir une date future."
            ),
            recommendation=(
                "Corriger la date d'émission (BT-2) au format YYYY-MM-DD "
                "avec une valeur antérieure ou égale à la date du jour."
            ),
            line=_line(invoice, "issue_date"),
        ))
    return errors


# ============================================================
# G1.09 — Format de date YYYY-MM-DD
# ============================================================

def check_g1_09(invoice: Invoice) -> List[RuleError]:
    """G1.09 — BT-2 doit être au format YYYY-MM-DD."""
    errors = []
    if invoice.issue_date is None:
        return errors

    if not re.compile(r'^\d{4}-\d{2}-\d{2}$').match(invoice.issue_date):
        errors.append(RuleError(
            rule_id="G1.09", bt="BT-2",
            field_name="Date d'émission", xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            expected_value="YYYY-MM-DD",
            message=(
                f"Format de date invalide : '{invoice.issue_date}'. "
                f"En UBL, le format obligatoire est YYYY-MM-DD."
            ),
            recommendation=(
                "Corriger la date au format YYYY-MM-DD. "
                "Exemple : 2024-01-15. Le format CII (20240115) est invalide en UBL."
            ),
            line=_line(invoice, "issue_date"),
        ))
    return errors


# ============================================================
# G1.10 — Code devise conforme ISO 4217
# ============================================================

ISO_4217_COMMON = {
    "EUR", "USD", "GBP", "CHF", "JPY", "CAD", "AUD", "CNY",
    "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN",
    "HRK", "TRY", "RUB", "BRL", "MXN", "INR", "KRW", "SGD",
    "HKD", "NZD", "ZAR", "AED", "SAR", "MYR", "THB", "IDR",
    "MAD", "TND", "DZD", "EGP", "NGN", "KES", "GHS",
}


def check_g1_10(invoice: Invoice) -> List[RuleError]:
    """G1.10 — BT-5 doit être un code ISO 4217 valide."""
    errors = []
    if invoice.currency_code is None:
        return errors

    val  = invoice.currency_code.strip()
    line = _line(invoice, "currency_code")

    if not re.compile(r'^[A-Z]{3}$').match(val):
        # Cas spécifique : EURO ou EUROS au lieu de EUR
        if val.upper() in {"EURO", "EUROS"}:
            _msg_devise = (
                f"Le code devise '{val}' n'est pas valide. "
                f"Le code ISO 4217 correct pour l'euro est 'EUR'."
            )
        else:
            _msg_devise = (
                f"Le code devise '{val}' n'est pas au format ISO 4217. "
                f"Un code devise doit être composé de 3 lettres majuscules."
            )
        errors.append(RuleError(
            rule_id="G1.10", bt="BT-5",
            field_name="Code devise", xml_tag="cbc:DocumentCurrencyCode",
            received_value=val,
            message=_msg_devise,
            recommendation=(
                "Utiliser un code devise ISO 4217 composé de 3 lettres majuscules. "
                "Exemples : EUR (euro), USD (dollar américain)."
            ),
            line=line,
        ))
        return errors

    if val not in ISO_4217_COMMON:
        errors.append(RuleError(
            rule_id="G1.10", bt="BT-5",
            field_name="Code devise", xml_tag="cbc:DocumentCurrencyCode",
            received_value=val,
            message=f"Le code devise '{val}' n'est pas reconnu dans le référentiel ISO 4217.",
            recommendation=(
                "Vérifier le code devise utilisé. "
                "Pour l'euro : EUR. Pour le dollar : USD."
            ),
            line=line,
        ))
    return errors


# ============================================================
# G1.14 — Format des montants
# ============================================================

def check_g1_14(invoice: Invoice) -> List[RuleError]:
    """G1.14 — Montants avec max 2 décimales, point comme séparateur."""
    errors = []

    fields_to_check = [
        (invoice.total_ht,  "BT-109", "Montant total HT",
         "cbc:TaxExclusiveAmount", "total_ht"),
        (invoice.total_tva, "BT-110", "Montant total TVA",
         "cbc:TaxAmount", "total_tva"),
    ]

    for value, bt, field_name, xml_tag, line_key in fields_to_check:
        if value is None:
            continue
        line = _line(invoice, line_key)

        if isinstance(value, str):
            if "," in value:
                errors.append(RuleError(
                    rule_id="G1.14", bt=bt,
                    field_name=field_name, xml_tag=xml_tag,
                    received_value=value,
                    message=(
                        f"Le montant '{value}' utilise une virgule comme séparateur "
                        f"décimal. Le séparateur obligatoire est le point."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{value.replace(',', '.')}'"
                    ),
                    line=line,
                ))
            continue

        str_val = str(value)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 2:
                errors.append(RuleError(
                    rule_id="G1.14", bt=bt,
                    field_name=field_name, xml_tag=xml_tag,
                    received_value=str_val,
                    message=(
                        f"Le montant '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 2 décimales."
                    ),
                    recommendation=(
                        "Corriger la valeur en limitant à 2 décimales maximum, "
                        "en utilisant le point comme séparateur décimal, "
                        "conformément au profil AIFE BASE."
                    ),
                    line=line,
                ))

    return errors


# ============================================================
# G1.24 — Taux de TVA autorisé en France
# ============================================================

def check_g1_24(invoice: Invoice) -> List[RuleError]:
    """G1.24 — BT-119 doit figurer dans la liste AIFE."""
    errors = []
    line_tva = _line(invoice, "total_tva")

    for i, ts in enumerate(invoice.tax_subtotals):
        if ts.tax_rate is None:
            continue
        try:
            taux = float(ts.tax_rate)
        except (TypeError, ValueError):
            continue

        is_allowed = any(
            abs(taux - allowed) < 0.0001
            for allowed in ALLOWED_TAX_RATES
        )

        if not is_allowed:
            errors.append(RuleError(
                rule_id="G1.24", bt="BT-119",
                field_name="Taux de TVA", xml_tag="cbc:Percent",
                received_value=str(taux),
                message=(
                    f"Le taux de TVA '{taux:g}' n'est pas autorisé par le barème "
                    f"fiscal applicable au profil AIFE BASE."
                ),
                recommendation=(
                    "Utiliser un taux autorisé par l'AIFE v3.1, Annexe 7, règle G1.24. "
                    "Taux courants : 0 %, 2.1 %, 5.5 %, 10 %, 20 %. "
                    "La liste complète est disponible dans les spécifications AIFE v3.1."
                ),
                line=line_tva,
            ))

    return errors


# ============================================================
# G1.36 — Année de date entre 2000 et 2099
# ============================================================

def check_g1_36(invoice: Invoice) -> List[RuleError]:
    """G1.36 — Année dans BT-2 entre 2000 et 2099."""
    errors = []
    if invoice.issue_date is None:
        return errors

    parts = invoice.issue_date.split("-")
    if not parts:
        return errors
    try:
        year = int(parts[0])
    except ValueError:
        return errors

    if year < 2000 or year > 2099:
        errors.append(RuleError(
            rule_id="G1.36", bt="BT-2",
            field_name="Date d'émission", xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            message=(
                f"L'année '{year}' est hors de la plage autorisée. "
                f"L'année doit être comprise entre 2000 et 2099."
            ),
            recommendation=(
                "Corriger l'année dans la date d'émission. "
                "Exemple valide : 2024-01-15."
            ),
            line=_line(invoice, "issue_date"),
        ))
    return errors


# ============================================================
# G2.01 — Code pays ISO 3166 alpha-2
# ============================================================

# Correspondances alpha-3 → alpha-2 pour les erreurs fréquentes (ex: FRA → FR)
_ALPHA3_TO_ALPHA2 = {
    "FRA": "FR", "DEU": "DE", "ESP": "ES", "ITA": "IT",
    "GBR": "GB", "BEL": "BE", "CHE": "CH", "LUX": "LU",
    "NLD": "NL", "PRT": "PT", "USA": "US", "CAN": "CA",
}

ISO_3166_ALPHA2 = {
    "AD", "AE", "AF", "AG", "AI", "AL", "AM", "AO", "AR", "AT",
    "AU", "AW", "AZ", "BA", "BB", "BD", "BE", "BF", "BG", "BH",
    "BI", "BJ", "BL", "BM", "BN", "BO", "BR", "BS", "BT", "BW",
    "BY", "BZ", "CA", "CD", "CF", "CG", "CH", "CI", "CK", "CL",
    "CM", "CN", "CO", "CR", "CU", "CV", "CW", "CY", "CZ", "DE",
    "DJ", "DK", "DM", "DO", "DZ", "EC", "EE", "EG", "ER", "ES",
    "ET", "FI", "FJ", "FM", "FR", "GA", "GB", "GD", "GE", "GH",
    "GM", "GN", "GQ", "GR", "GT", "GW", "GY", "HN", "HR", "HT",
    "HU", "ID", "IE", "IL", "IN", "IQ", "IR", "IS", "IT", "JM",
    "JO", "JP", "KE", "KG", "KH", "KI", "KM", "KN", "KP", "KR",
    "KW", "KZ", "LA", "LB", "LC", "LI", "LK", "LR", "LS", "LT",
    "LU", "LV", "LY", "MA", "MC", "MD", "ME", "MG", "MH", "MK",
    "ML", "MM", "MN", "MR", "MT", "MU", "MV", "MW", "MX", "MY",
    "MZ", "NA", "NE", "NG", "NI", "NL", "NO", "NP", "NR", "NZ",
    "OM", "PA", "PE", "PG", "PH", "PK", "PL", "PT", "PW", "PY",
    "QA", "RO", "RS", "RU", "RW", "SA", "SB", "SC", "SD", "SE",
    "SG", "SI", "SK", "SL", "SM", "SN", "SO", "SR", "SS", "ST",
    "SV", "SX", "SY", "SZ", "TD", "TG", "TH", "TJ", "TL", "TM",
    "TN", "TO", "TR", "TT", "TV", "TZ", "UA", "UG", "US", "UY",
    "UZ", "VA", "VC", "VE", "VN", "VU", "WS", "YE", "ZA", "ZM", "ZW",
}


def check_g2_01(invoice: Invoice) -> List[RuleError]:
    """G2.01 — Codes pays BT-40 et BT-55 en ISO 3166 alpha-2."""
    errors = []

    parties = []
    if invoice.seller and invoice.seller.country_code is not None:
        parties.append((
            invoice.seller.country_code, "BT-40",
            "Code pays vendeur", "seller_country"
        ))
    if invoice.buyer and invoice.buyer.country_code is not None:
        parties.append((
            invoice.buyer.country_code, "BT-55",
            "Code pays acheteur", "buyer_country"
        ))

    for country_code, bt, field_name, line_key in parties:
        val  = country_code.strip()
        line = _line(invoice, line_key)

        if not re.compile(r'^[A-Z]{2}$').match(val):
            # Cas spécifique : code alpha-3 au lieu d'alpha-2 (ex: FRA au lieu de FR)
            _correction = _ALPHA3_TO_ALPHA2.get(val.upper())
            if _correction:
                _msg_pays = (
                    f"Le code pays '{val}' n'est pas valide. "
                    f"Le format ISO 3166 alpha-2 requiert 2 lettres majuscules."
                )
                _rec_pays = (
                    f"Pour '{val}', utiliser le code ISO 3166 alpha-2 : '{_correction}'."
                )
            else:
                _msg_pays = (
                    f"Le code pays '{val}' n'est pas au format ISO 3166 alpha-2. "
                    f"Un code pays doit être composé de 2 lettres majuscules."
                )
                _rec_pays = (
                    "Utiliser le code ISO 3166 alpha-2 correspondant. "
                    "Exemples : FR (France), DE (Allemagne), ES (Espagne)."
                )
            errors.append(RuleError(
                rule_id="G2.01", bt=bt,
                field_name=field_name,
                xml_tag="cbc:IdentificationCode",
                received_value=val,
                message=_msg_pays,
                recommendation=_rec_pays,
                line=line,
            ))
            continue

        if val not in ISO_3166_ALPHA2:
            errors.append(RuleError(
                rule_id="G2.01", bt=bt,
                field_name=field_name,
                xml_tag="cbc:IdentificationCode",
                received_value=val,
                message=(
                    f"Le code pays '{val}' n'est pas reconnu "
                    f"dans le référentiel ISO 3166 alpha-2."
                ),
                recommendation=(
                    "Vérifier le code pays. "
                    "France : FR, Allemagne : DE, Espagne : ES."
                ),
                line=line,
            ))

    return errors


# ============================================================
# G2.31 — Catégorie de TVA valide
# ============================================================

def check_g2_31(invoice: Invoice) -> List[RuleError]:
    """G2.31 — BT-118 doit être dans {S, E, AE, K, G, O, Z}."""
    errors = []
    line_tva = _line(invoice, "total_tva")

    for i, ts in enumerate(invoice.tax_subtotals):
        if ts.tax_category is None:
            continue
        val = ts.tax_category.strip()
        if val not in ALLOWED_TAX_CATEGORIES:
            errors.append(RuleError(
                rule_id="G2.31", bt="BT-118",
                field_name="Catégorie de TVA",
                xml_tag="cbc:ID (TaxCategory)",
                received_value=val,
                message=f"La catégorie de TVA '{val}' n'est pas autorisée en France.",
                recommendation=(
                    "Utiliser une catégorie autorisée : "
                    "S (taux standard), E (exonéré), AE (autoliquidation), "
                    "K (intracommunautaire), G (export), O (hors champ), Z (taux zéro)."
                ),
                line=line_tva,
            ))

    return errors


# ============================================================
# G1.12 — Devise hors EUR → BT-111 obligatoire
# ============================================================

def check_g1_12(invoice: Invoice) -> List[RuleError]:
    """G1.12 — Si devise != EUR, BT-111 est obligatoire."""
    errors = []
    if not invoice.is_foreign_currency():
        return errors

    if invoice.total_tva_eur is None:
        errors.append(RuleError(
            rule_id="G1.12", bt="BT-111",
            field_name="Montant total TVA en EUR",
            xml_tag="cbc:TaxAmount[@currencyID='EUR']",
            received_value=None,
            message=(
                f"La devise de la facture est '{invoice.currency_code}' "
                f"(différente de EUR). "
                f"Le champ BT-111 (montant TVA exprimé en EUR) est obligatoire."
            ),
            recommendation=(
                "Ajouter le montant total de TVA exprimé en euros (BT-111) "
                "dans la balise TaxAmount avec l'attribut currencyID='EUR'."
            ),
            line=_line(invoice, "total_tva"),
        ))
    return errors


# ============================================================
# G1.15 — Format des quantités
# ============================================================

def check_g1_15(invoice: Invoice) -> List[RuleError]:
    """G1.15 — Quantités avec max 4 décimales, point comme séparateur."""
    errors = []

    for i, line_obj in enumerate(invoice.invoice_lines):
        if line_obj.quantity is None:
            continue

        if isinstance(line_obj.quantity, str):
            if "," in line_obj.quantity:
                errors.append(RuleError(
                    rule_id="G1.15", bt="BT-129",
                    field_name=f"Quantité (ligne {i+1})",
                    xml_tag="cbc:InvoicedQuantity",
                    received_value=line_obj.quantity,
                    message=(
                        f"La quantité '{line_obj.quantity}' utilise une virgule "
                        f"comme séparateur décimal."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{line_obj.quantity.replace(',', '.')}'"
                    ),
                ))
            continue

        str_val = str(line_obj.quantity)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 4:
                errors.append(RuleError(
                    rule_id="G1.15", bt="BT-129",
                    field_name=f"Quantité (ligne {i+1})",
                    xml_tag="cbc:InvoicedQuantity",
                    received_value=str_val,
                    message=(
                        f"La quantité '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 4 décimales."
                    ),
                    recommendation=(
                        "Corriger la valeur en limitant à 4 décimales maximum, "
                        "en utilisant le point comme séparateur décimal, "
                        "conformément au profil AIFE BASE."
                    ),
                ))

    return errors


# ============================================================
# G1.16 — Format des prix unitaires
# ============================================================

def check_g1_16(invoice: Invoice) -> List[RuleError]:
    """G1.16 — Prix unitaires avec max 6 décimales, non négatifs."""
    errors = []

    for i, line_obj in enumerate(invoice.invoice_lines):
        if line_obj.unit_price is None:
            continue

        if isinstance(line_obj.unit_price, str):
            if "," in line_obj.unit_price:
                errors.append(RuleError(
                    rule_id="G1.16", bt="BT-146",
                    field_name=f"Prix unitaire (ligne {i+1})",
                    xml_tag="cbc:PriceAmount",
                    received_value=line_obj.unit_price,
                    message=(
                        f"Le prix '{line_obj.unit_price}' utilise une virgule "
                        f"comme séparateur décimal."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{line_obj.unit_price.replace(',', '.')}'"
                    ),
                ))
            continue

        if line_obj.unit_price < 0:
            errors.append(RuleError(
                rule_id="G1.16", bt="BT-146",
                field_name=f"Prix unitaire (ligne {i+1})",
                xml_tag="cbc:PriceAmount",
                received_value=str(line_obj.unit_price),
                message=(
                    f"Le prix unitaire '{line_obj.unit_price}' est négatif. "
                    f"Les prix unitaires ne peuvent pas être négatifs."
                ),
                recommendation=(
                    "Utiliser un prix unitaire positif ou nul. "
                    "Pour un avoir, utiliser un document de type 381."
                ),
            ))

        str_val = str(line_obj.unit_price)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 6:
                errors.append(RuleError(
                    rule_id="G1.16", bt="BT-146",
                    field_name=f"Prix unitaire (ligne {i+1})",
                    xml_tag="cbc:PriceAmount",
                    received_value=str_val,
                    message=(
                        f"Le prix unitaire '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 6 décimales."
                    ),
                    recommendation=(
                        "Corriger la valeur en limitant à 6 décimales maximum, "
                        "en utilisant le point comme séparateur décimal, "
                        "conformément au profil AIFE BASE."
                    ),
                ))

    return errors


# ============================================================
# G6.25 — Date de fin de période > date de début
# ============================================================

def check_g6_25(invoice: Invoice) -> List[RuleError]:
    """G6.25 — Date de fin de période > date de début."""
    errors = []
    if invoice.invoice_period is None:
        return errors

    start = invoice.invoice_period.start_date
    end   = invoice.invoice_period.end_date

    if start is None or end is None:
        return errors

    try:
        start_date = date.fromisoformat(start)
        end_date   = date.fromisoformat(end)
    except ValueError:
        return errors

    if end_date <= start_date:
        errors.append(RuleError(
            rule_id="G6.25", bt="BT-74",
            field_name="Date de fin de période", xml_tag="cbc:EndDate",
            received_value=end,
            message=(
                f"La date de fin '{end}' est antérieure ou égale "
                f"à la date de début '{start}'. "
                f"La date de fin doit être strictement postérieure."
            ),
            recommendation=(
                "Corriger la date de fin de période pour qu'elle soit "
                "strictement postérieure à la date de début."
            ),
            line=_line(invoice, "period_end_date"),
        ))

    return errors