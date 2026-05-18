# rules/business_rules.py
# Les 19 règles métier — source : Annexe 7 AIFE v3.1 + EN16931
# Chaque règle est une fonction indépendante.
# Elle reçoit un objet Invoice et retourne une liste d'erreurs (vide si OK).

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
    """
    code: str = "REJ_SEMAN"
    rule_id: str = ""
    bt: str = ""
    field_name: str = ""
    xml_tag: str = ""
    received_value: Optional[str] = None
    expected_value: Optional[str] = None
    message: str = ""
    recommendation: str = ""


# ============================================================
# Listes de référence officielles (Annexe 7 AIFE)
# ============================================================

# G1.01 — types de factures autorisés
ALLOWED_INVOICE_TYPES = {
    "380", "381", "384", "386", "389",
    "393", "471", "472", "473", "500",
    "501", "502", "503", "261", "396"
}

# G1.24 — taux de TVA autorisés en France (métropole + DOM)
ALLOWED_TAX_RATES = {
    0, 2.1, 5.5, 7, 8.5, 10, 13,
    19.6, 20, 20.6, 1.05, 0.9, 1.75, 9.2, 9.6
}

# G2.31 — catégories de TVA autorisées
ALLOWED_TAX_CATEGORIES = {"S", "E", "AE", "K", "G", "O", "Z"}


# ============================================================
# RÈGLES DE PRÉSENCE OBLIGATOIRE (BR-1, BR-2, BR-3, BR-5)
# Source : EN16931
# ============================================================

def check_br1(invoice: Invoice) -> List[RuleError]:
    """
    BR-1 — BT-24 (CustomizationID) doit être présent.
    Identifie la norme appliquée (EN16931).
    """
    errors = []
    if not invoice.customization_id:
        errors.append(RuleError(
            rule_id="BR-1",
            bt="BT-24",
            field_name="Identifiant de spécification",
            xml_tag="cbc:CustomizationID",
            received_value=None,
            message="Le champ BT-24 (CustomizationID) est obligatoire et absent.",
            recommendation="Ajouter la balise cbc:CustomizationID avec la valeur "
                           "'urn:cen.eu:en16931:2017'."
        ))
    return errors


def check_br2(invoice: Invoice) -> List[RuleError]:
    """
    BR-2 — BT-1 (numéro de facture) doit être présent.
    """
    errors = []
    if not invoice.invoice_id:
        errors.append(RuleError(
            rule_id="BR-2",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=None,
            message="Le champ BT-1 (numéro de facture) est obligatoire et absent.",
            recommendation="Ajouter la balise cbc:ID avec un identifiant unique "
                           "de 35 caractères maximum."
        ))
    return errors


def check_br3(invoice: Invoice) -> List[RuleError]:
    """
    BR-3 — BT-2 (date d'émission) doit être présente.
    """
    errors = []
    if not invoice.issue_date:
        errors.append(RuleError(
            rule_id="BR-3",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value=None,
            message="Le champ BT-2 (date d'émission) est obligatoire et absent.",
            recommendation="Ajouter la balise cbc:IssueDate au format YYYY-MM-DD."
        ))
    return errors


def check_br5(invoice: Invoice) -> List[RuleError]:
    """
    BR-5 — BT-5 (code devise) doit être présent.
    """
    errors = []
    if not invoice.currency_code:
        errors.append(RuleError(
            rule_id="BR-5",
            bt="BT-5",
            field_name="Code devise",
            xml_tag="cbc:DocumentCurrencyCode",
            received_value=None,
            message="Le champ BT-5 (code devise) est obligatoire et absent.",
            recommendation="Ajouter la balise cbc:DocumentCurrencyCode "
                           "avec un code ISO 4217 valide (ex: EUR)."
        ))
    return errors


# ============================================================
# RÈGLE DE CALCUL TVA (BR-S-9)
# Source : EN16931 + Extension AIFE EXTCTCFR-BR-S-9
# Formule exacte Annexe 7 :
# |BT-117 - (BT-116 × BT-119 / 100)| ≤ 0,01
# ============================================================

def check_br_s9(invoice: Invoice) -> List[RuleError]:
    """
    BR-S-9 — Le montant de TVA (BT-117) dans chaque ventilation doit
    être égal à la base d'imposition (BT-116) × taux (BT-119) / 100,
    avec une tolérance d'arrondi de 0,01 €.
    """
    errors = []

    for i, ts in enumerate(invoice.tax_subtotals):
        # Ignorer les ventilations incomplètes
        if ts.taxable_amount is None or ts.tax_amount is None \
                or ts.tax_rate is None:
            continue

        # Vérifier que les valeurs sont bien des nombres
        try:
            base = float(ts.taxable_amount)
            tva = float(ts.tax_amount)
            taux = float(ts.tax_rate)
        except (TypeError, ValueError):
            continue

        expected = round(base * taux / 100, 2)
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
                    f"TVA incohérente dans la ventilation {i+1}. "
                    f"Base = {base}, taux = {taux}% "
                    f"→ attendu = {expected}, reçu = {tva}."
                ),
                recommendation=(
                    f"Recalculer le montant de TVA : "
                    f"{base} × {taux} / 100 = {expected} €."
                )
            ))

    return errors
# ============================================================
# G1.01 — Type de facture autorisé
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_01(invoice: Invoice) -> List[RuleError]:
    """
    G1.01 — Le type de facture (BT-3) doit appartenir
    à la liste officielle des types autorisés par l'AIFE.
    Liste complète extraite de l'Annexe 7 réelle.
    """
    errors = []
    if invoice.invoice_type_code is None:
        return errors  # BR-3 gère l'absence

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
                "Utiliser un code autorisé : 380 (facture), 381 (avoir), "
                "384 (rectificative), 386 (acompte), 389 (auto-facturée)."
            )
        ))
    return errors


# ============================================================
# G1.05 — Format du numéro de facture
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_05(invoice: Invoice) -> List[RuleError]:
    """
    G1.05 — Le numéro de facture (BT-1) :
    - max 35 caractères alphanumériques
    - caractères spéciaux autorisés : espace, -, +, _, /
    - ne peut pas commencer ou finir par un espace
    - ne peut pas contenir deux espaces consécutifs
    - ne peut pas être composé uniquement d'espaces
    """
    errors = []
    if invoice.invoice_id is None:
        return errors  # BR-2 gère l'absence

    val = invoice.invoice_id

    # Longueur maximale
    if len(val) > 35:
        errors.append(RuleError(
            rule_id="G1.05",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=val,
            message=(
                f"Le numéro de facture dépasse 35 caractères "
                f"({len(val)} caractères reçus)."
            ),
            recommendation="Réduire le numéro de facture à 35 caractères maximum."
        ))

    # Uniquement des espaces
    if val.strip() == "":
        errors.append(RuleError(
            rule_id="G1.05",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=repr(val),
            message="Le numéro de facture ne peut pas être composé uniquement d'espaces.",
            recommendation="Fournir un identifiant de facture non vide."
        ))
        return errors  # inutile de continuer

    # Commence ou finit par un espace
    if val != val.strip():
        errors.append(RuleError(
            rule_id="G1.05",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=repr(val),
            message="Le numéro de facture ne peut pas commencer ou finir par un espace.",
            recommendation="Supprimer les espaces en début et fin du numéro."
        ))

    # Espaces consécutifs
    if "  " in val:
        errors.append(RuleError(
            rule_id="G1.05",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=val,
            message="Le numéro de facture ne peut pas contenir deux espaces consécutifs.",
            recommendation="Remplacer les doubles espaces par un seul espace."
        ))

    # Caractères non autorisés
    allowed_pattern = re.compile(r'^[a-zA-Z0-9 \-\+\_\/]+$')
    if not allowed_pattern.match(val):
        errors.append(RuleError(
            rule_id="G1.05",
            bt="BT-1",
            field_name="Numéro de facture",
            xml_tag="cbc:ID",
            received_value=val,
            message=(
                "Le numéro de facture contient des caractères non autorisés. "
                "Seuls les caractères alphanumériques et -, +, _, /, espace sont acceptés."
            ),
            recommendation="Supprimer les caractères spéciaux non autorisés."
        ))

    return errors


# ============================================================
# G1.07 — Date d'émission antérieure ou égale à aujourd'hui
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_07(invoice: Invoice) -> List[RuleError]:
    """
    G1.07 — La date d'émission (BT-2) doit être antérieure
    ou égale à la date de contrôle (aujourd'hui).
    """
    errors = []
    if invoice.issue_date is None:
        return errors  # BR-3 gère l'absence

    try:
        issue = date.fromisoformat(invoice.issue_date)
    except ValueError:
        return errors  # G1.09 gère le mauvais format

    today = date.today()
    if issue > today:
        errors.append(RuleError(
            rule_id="G1.07",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            message=(
                f"La date d'émission '{invoice.issue_date}' est postérieure "
                f"à la date de contrôle ({today.isoformat()})."
            ),
            recommendation=(
                "Corriger la date au format YYYY-MM-DD, "
                "antérieure ou égale à la date du jour."
            )
        ))
    return errors


# ============================================================
# G1.09 — Format de date YYYY-MM-DD en UBL
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_09(invoice: Invoice) -> List[RuleError]:
    """
    G1.09 — En UBL, toutes les dates doivent être au format
    YYYY-MM-DD (ISO 8601). Le format CII YYYYMMDD est invalide en UBL.
    On vérifie ici uniquement la date d'émission (BT-2).
    """
    errors = []
    if invoice.issue_date is None:
        return errors  # BR-3 gère l'absence

    # Pattern strict YYYY-MM-DD
    pattern = re.compile(r'^\d{4}-\d{2}-\d{2}$')
    if not pattern.match(invoice.issue_date):
        errors.append(RuleError(
            rule_id="G1.09",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            expected_value="YYYY-MM-DD",
            message=(
                f"Format de date invalide : '{invoice.issue_date}'. "
                f"En UBL, le format obligatoire est YYYY-MM-DD."
            ),
            recommendation=(
                "Corriger la date au format YYYY-MM-DD. "
                "Exemple : 2024-01-15. Le format CII (20240115) est invalide en UBL."
            )
        ))
    return errors


# ============================================================
# G1.10 — Code devise conforme ISO 4217
# Source : Annexe 7 AIFE
# ============================================================

# Liste des codes ISO 4217 les plus courants
# (liste complète trop longue — on vérifie la forme et les plus fréquents)
ISO_4217_COMMON = {
    "EUR", "USD", "GBP", "CHF", "JPY", "CAD", "AUD", "CNY",
    "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN",
    "HRK", "TRY", "RUB", "BRL", "MXN", "INR", "KRW", "SGD",
    "HKD", "NZD", "ZAR", "AED", "SAR", "MYR", "THB", "IDR",
    "MAD", "TND", "DZD", "EGP", "NGN", "KES", "GHS",
}


def check_g1_10(invoice: Invoice) -> List[RuleError]:
    """
    G1.10 — Le code devise (BT-5) doit être conforme au référentiel ISO 4217.
    Les valeurs comme 'EURO', '€', 'euro' sont invalides.
    Seul 'EUR' est correct pour l'euro.
    """
    errors = []
    if invoice.currency_code is None:
        return errors  # BR-5 gère l'absence

    val = invoice.currency_code.strip()

    # Un code ISO 4217 est exactement 3 lettres majuscules
    pattern = re.compile(r'^[A-Z]{3}$')
    if not pattern.match(val):
        errors.append(RuleError(
            rule_id="G1.10",
            bt="BT-5",
            field_name="Code devise",
            xml_tag="cbc:DocumentCurrencyCode",
            received_value=val,
            message=(
                f"Le code devise '{val}' n'est pas au format ISO 4217. "
                f"Un code devise doit être composé de 3 lettres majuscules."
            ),
            recommendation=(
                "Utiliser un code ISO 4217 valide. "
                "Exemple : EUR pour l'euro, USD pour le dollar américain."
            )
        ))
        return errors

    # Vérifier dans la liste des codes connus
    if val not in ISO_4217_COMMON:
        errors.append(RuleError(
            rule_id="G1.10",
            bt="BT-5",
            field_name="Code devise",
            xml_tag="cbc:DocumentCurrencyCode",
            received_value=val,
            message=(
                f"Le code devise '{val}' n'est pas reconnu dans le référentiel ISO 4217."
            ),
            recommendation=(
                "Vérifier le code devise utilisé. "
                "Pour l'euro : EUR. Pour le dollar : USD."
            )
        ))
    return errors


# ============================================================
# G1.14 — Format des montants
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_14(invoice: Invoice) -> List[RuleError]:
    """
    G1.14 — Les montants doivent :
    - utiliser le point comme séparateur décimal
    - avoir maximum 2 décimales
    - ne pas dépasser 19 chiffres au total
    On vérifie BT-109 (total HT) et BT-110 (total TVA).
    """
    errors = []

    fields_to_check = [
        (invoice.total_ht,  "BT-109", "Montant total HT",  "cbc:TaxExclusiveAmount"),
        (invoice.total_tva, "BT-110", "Montant total TVA", "cbc:TaxAmount"),
    ]

    for value, bt, field_name, xml_tag in fields_to_check:
        if value is None:
            continue

        # Si la valeur est une chaîne (erreur de conversion dans le parser)
        if isinstance(value, str):
            # Détecter virgule comme séparateur décimal
            if "," in value:
                errors.append(RuleError(
                    rule_id="G1.14",
                    bt=bt,
                    field_name=field_name,
                    xml_tag=xml_tag,
                    received_value=value,
                    message=(
                        f"Le montant '{value}' utilise une virgule comme séparateur "
                        f"décimal. Le séparateur obligatoire est le point."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{value.replace(',', '.')}'"
                    )
                ))
            continue

        # Vérifier le nombre de décimales
        str_val = str(value)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 2:
                errors.append(RuleError(
                    rule_id="G1.14",
                    bt=bt,
                    field_name=field_name,
                    xml_tag=xml_tag,
                    received_value=str_val,
                    message=(
                        f"Le montant '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 2 décimales."
                    ),
                    recommendation="Arrondir le montant à 2 décimales maximum."
                ))

    return errors


# ============================================================
# G1.24 — Taux de TVA autorisé en France
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_24(invoice: Invoice) -> List[RuleError]:
    """
    G1.24 — Le taux de TVA (BT-119) doit figurer dans la liste
    officielle des taux autorisés en France (métropole + DOM).
    Liste exacte extraite de l'Annexe 7 réelle.
    """
    errors = []

    for i, ts in enumerate(invoice.tax_subtotals):
        if ts.tax_rate is None:
            continue

        try:
            taux = float(ts.tax_rate)
        except (TypeError, ValueError):
            continue

        # Comparer avec tolérance flottante
        # (20 et 20.0 et 20.00 sont équivalents selon l'Annexe 7)
        is_allowed = any(
            abs(taux - allowed) < 0.0001
            for allowed in ALLOWED_TAX_RATES
        )

        if not is_allowed:
            errors.append(RuleError(
                rule_id="G1.24",
                bt="BT-119",
                field_name="Taux de TVA",
                xml_tag="cbc:Percent",
                received_value=str(taux),
                message=(
                    f"Le taux de TVA '{taux}' n'existe pas dans le barème "
                    f"fiscal français."
                ),
                recommendation=(
                    "Utiliser un taux autorisé : 0, 2.1, 5.5, 7, 8.5, 10, "
                    "13, 19.6, 20, 20.6 (et taux DOM : 1.05, 0.9, 1.75, 9.2, 9.6)."
                )
            ))

    return errors
# ============================================================
# G1.36 — Année de date entre 2000 et 2099
# Source : Annexe 7 AIFE
# ============================================================

def check_g1_36(invoice: Invoice) -> List[RuleError]:
    """
    G1.36 — Dans une date, l'année ne peut pas être
    inférieure à 2000 ni supérieure à 2099.
    Protège contre les bugs de troncature d'année sur 2 chiffres.
    On vérifie la date d'émission (BT-2).
    """
    errors = []
    if invoice.issue_date is None:
        return errors

    # Extraire l'année — fonctionne même si le format est invalide
    parts = invoice.issue_date.split("-")
    if not parts:
        return errors

    try:
        year = int(parts[0])
    except ValueError:
        return errors

    if year < 2000 or year > 2099:
        errors.append(RuleError(
            rule_id="G1.36",
            bt="BT-2",
            field_name="Date d'émission",
            xml_tag="cbc:IssueDate",
            received_value=invoice.issue_date,
            message=(
                f"L'année '{year}' est hors de la plage autorisée. "
                f"L'année doit être comprise entre 2000 et 2099."
            ),
            recommendation=(
                "Corriger l'année dans la date d'émission. "
                "Exemple valide : 2024-01-15."
            )
        ))
    return errors


# ============================================================
# G2.01 — Code pays ISO 3166 alpha-2
# Source : Annexe 7 AIFE
# ============================================================

# Codes pays ISO 3166 alpha-2 reconnus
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
    """
    G2.01 — Les codes pays (BT-40 vendeur, BT-55 acheteur)
    doivent être au format ISO 3166 alpha-2 (2 lettres majuscules).
    Les valeurs comme 'FRA', 'France', 'fr' sont invalides.
    """
    errors = []

    parties = []
    if invoice.seller and invoice.seller.country_code is not None:
        parties.append((invoice.seller.country_code, "BT-40", "Code pays vendeur"))
    if invoice.buyer and invoice.buyer.country_code is not None:
        parties.append((invoice.buyer.country_code, "BT-55", "Code pays acheteur"))

    for country_code, bt, field_name in parties:
        val = country_code.strip()

        # Doit être exactement 2 lettres majuscules
        pattern = re.compile(r'^[A-Z]{2}$')
        if not pattern.match(val):
            errors.append(RuleError(
                rule_id="G2.01",
                bt=bt,
                field_name=field_name,
                xml_tag="cbc:IdentificationCode",
                received_value=val,
                message=(
                    f"Le code pays '{val}' n'est pas au format ISO 3166 alpha-2. "
                    f"Un code pays doit être composé de 2 lettres majuscules."
                ),
                recommendation=(
                    "Utiliser le code ISO 3166 alpha-2. "
                    "Exemple : FR pour la France, DE pour l'Allemagne."
                )
            ))
            continue

        if val not in ISO_3166_ALPHA2:
            errors.append(RuleError(
                rule_id="G2.01",
                bt=bt,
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
                )
            ))

    return errors


# ============================================================
# G2.31 — Catégorie de TVA valide
# Source : Annexe 7 AIFE
# ============================================================

def check_g2_31(invoice: Invoice) -> List[RuleError]:
    """
    G2.31 — Le code de catégorie de TVA (BT-118) doit appartenir
    à l'ensemble autorisé en France :
    S, E, AE, K, G, O, Z
    Les codes L et M (îles Canaries, Ceuta) ne sont pas acceptés.
    """
    errors = []

    for i, ts in enumerate(invoice.tax_subtotals):
        if ts.tax_category is None:
            continue

        val = ts.tax_category.strip()

        if val not in ALLOWED_TAX_CATEGORIES:
            errors.append(RuleError(
                rule_id="G2.31",
                bt="BT-118",
                field_name="Catégorie de TVA",
                xml_tag="cbc:ID (TaxCategory)",
                received_value=val,
                message=(
                    f"La catégorie de TVA '{val}' n'est pas autorisée en France."
                ),
                recommendation=(
                    "Utiliser une catégorie autorisée : "
                    "S (taux standard), E (exonéré), AE (autoliquidation), "
                    "K (intracommunautaire), G (export), O (hors champ), Z (taux zéro)."
                )
            ))

    return errors


# ============================================================
# G1.12 — Devise hors EUR → BT-111 obligatoire
# Source : Annexe 7 AIFE — priorité MOYENNE
# ============================================================

def check_g1_12(invoice: Invoice) -> List[RuleError]:
    """
    G1.12 — Si BT-5 (code devise) est différent de EUR,
    alors BT-111 (montant total TVA en EUR) devient obligatoire.
    """
    errors = []

    if not invoice.is_foreign_currency():
        return errors  # devise EUR → règle non applicable

    if invoice.total_tva_eur is None:
        errors.append(RuleError(
            rule_id="G1.12",
            bt="BT-111",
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
            )
        ))
    return errors


# ============================================================
# G1.15 — Format des quantités
# Source : Annexe 7 AIFE — priorité MOYENNE
# ============================================================

def check_g1_15(invoice: Invoice) -> List[RuleError]:
    """
    G1.15 — Les quantités (dans les lignes de facture) doivent :
    - utiliser le point comme séparateur décimal
    - avoir maximum 4 décimales
    """
    errors = []

    for i, line in enumerate(invoice.invoice_lines):
        if line.quantity is None:
            continue

        if isinstance(line.quantity, str):
            if "," in line.quantity:
                errors.append(RuleError(
                    rule_id="G1.15",
                    bt="BT-129",
                    field_name=f"Quantité (ligne {i+1})",
                    xml_tag="cbc:InvoicedQuantity",
                    received_value=line.quantity,
                    message=(
                        f"La quantité '{line.quantity}' utilise une virgule "
                        f"comme séparateur décimal."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{line.quantity.replace(',', '.')}'"
                    )
                ))
            continue

        str_val = str(line.quantity)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 4:
                errors.append(RuleError(
                    rule_id="G1.15",
                    bt="BT-129",
                    field_name=f"Quantité (ligne {i+1})",
                    xml_tag="cbc:InvoicedQuantity",
                    received_value=str_val,
                    message=(
                        f"La quantité '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 4 décimales."
                    ),
                    recommendation="Arrondir la quantité à 4 décimales maximum."
                ))

    return errors


# ============================================================
# G1.16 — Format des prix unitaires
# Source : Annexe 7 AIFE — priorité MOYENNE
# ============================================================

def check_g1_16(invoice: Invoice) -> List[RuleError]:
    """
    G1.16 — Les prix unitaires (dans les lignes de facture) doivent :
    - utiliser le point comme séparateur décimal
    - avoir maximum 6 décimales
    - ne pas être négatifs
    """
    errors = []

    for i, line in enumerate(invoice.invoice_lines):
        if line.unit_price is None:
            continue

        if isinstance(line.unit_price, str):
            if "," in line.unit_price:
                errors.append(RuleError(
                    rule_id="G1.16",
                    bt="BT-146",
                    field_name=f"Prix unitaire (ligne {i+1})",
                    xml_tag="cbc:PriceAmount",
                    received_value=line.unit_price,
                    message=(
                        f"Le prix '{line.unit_price}' utilise une virgule "
                        f"comme séparateur décimal."
                    ),
                    recommendation=(
                        f"Remplacer la virgule par un point : "
                        f"'{line.unit_price.replace(',', '.')}'"
                    )
                ))
            continue

        # Prix négatif interdit
        if line.unit_price < 0:
            errors.append(RuleError(
                rule_id="G1.16",
                bt="BT-146",
                field_name=f"Prix unitaire (ligne {i+1})",
                xml_tag="cbc:PriceAmount",
                received_value=str(line.unit_price),
                message=(
                    f"Le prix unitaire '{line.unit_price}' est négatif. "
                    f"Les prix unitaires ne peuvent pas être négatifs."
                ),
                recommendation=(
                    "Utiliser un prix unitaire positif. "
                    "Pour les avoirs, utiliser un type de document 381."
                )
            ))

        # Trop de décimales
        str_val = str(line.unit_price)
        if "." in str_val:
            decimals = len(str_val.split(".")[1])
            if decimals > 6:
                errors.append(RuleError(
                    rule_id="G1.16",
                    bt="BT-146",
                    field_name=f"Prix unitaire (ligne {i+1})",
                    xml_tag="cbc:PriceAmount",
                    received_value=str_val,
                    message=(
                        f"Le prix unitaire '{str_val}' a {decimals} décimales. "
                        f"Maximum autorisé : 6 décimales."
                    ),
                    recommendation="Arrondir le prix unitaire à 6 décimales maximum."
                ))

    return errors


# ============================================================
# G6.25 — Date de fin de période > date de début
# Source : Annexe 7 AIFE — priorité MOYENNE
# ============================================================

def check_g6_25(invoice: Invoice) -> List[RuleError]:
    """
    G6.25 — La date de fin d'une période de facturation
    ne peut pas être antérieure ou égale à la date de début.
    Date fin doit être STRICTEMENT supérieure à date début.
    """
    errors = []

    if invoice.invoice_period is None:
        return errors

    start = invoice.invoice_period.start_date
    end = invoice.invoice_period.end_date

    if start is None or end is None:
        return errors

    try:
        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end)
    except ValueError:
        return errors  # G1.09 gère les mauvais formats

    if end_date <= start_date:
        errors.append(RuleError(
            rule_id="G6.25",
            bt="BT-74",
            field_name="Date de fin de période",
            xml_tag="cbc:EndDate",
            received_value=end,
            message=(
                f"La date de fin '{end}' est antérieure ou égale "
                f"à la date de début '{start}'. "
                f"La date de fin doit être strictement postérieure."
            ),
            recommendation=(
                "Corriger la date de fin de période pour qu'elle soit "
                "strictement postérieure à la date de début."
            )
        ))

    return errors