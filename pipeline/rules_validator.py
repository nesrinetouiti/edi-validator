# pipeline/rules_validator.py
# Étape 4 du pipeline — validation sémantique (niveau 2)
# VERSION FINALE — 19 règles métier

from dataclasses import dataclass, field
from typing import List

from models.invoice import Invoice
from rules.business_rules import (
    RuleError,
    # Partie 1 — présence obligatoire + calcul TVA
    check_br1, check_br2, check_br3, check_br5,
    check_br_s9,
    # Partie 2 — formats et valeurs
    check_g1_01, check_g1_05, check_g1_07,
    check_g1_09, check_g1_10, check_g1_14, check_g1_24,
    # Partie 3 — formats avancés + règles moyennes
    check_g1_36, check_g2_01, check_g2_31,
    check_g1_12, check_g1_15, check_g1_16, check_g6_25,
)


@dataclass
class RulesValidationResult:
    errors: List[RuleError] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def has_errors(self) -> bool:
        return not self.is_valid


def validate_rules(invoice: Invoice) -> RulesValidationResult:
    """
    Exécute les 19 règles métier sur un objet Invoice.
    Collecte toutes les violations sans s'arrêter à la première.
    """
    result = RulesValidationResult()

    rules = [
        # Partie 1
        check_br1, check_br2, check_br3, check_br5,
        check_br_s9,
        # Partie 2
        check_g1_01, check_g1_05, check_g1_07,
        check_g1_09, check_g1_10, check_g1_14, check_g1_24,
        # Partie 3
        check_g1_36, check_g2_01, check_g2_31,
        check_g1_12, check_g1_15, check_g1_16, check_g6_25,
    ]

    for rule_func in rules:
        try:
            errors = rule_func(invoice)
            result.errors.extend(errors)
        except Exception as e:
            result.errors.append(RuleError(
                rule_id="INTERNAL",
                message=f"Erreur interne dans {rule_func.__name__}: {str(e)}",
                recommendation="Contacter le support technique."
            ))

    return result