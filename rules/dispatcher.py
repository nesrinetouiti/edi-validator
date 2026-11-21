# rules/dispatcher.py
# Dispatcher (R9) : exécution des seuls rulesets résolus comme exécutables.
#
# dispatch_rules(model, resolution) -> RuleValidationResult
#
# Le dispatcher n'exécute que les identifiants de `resolution.executable_rulesets`
# d'une RulesetResolution supportée et cohérente (R8). Il lit les définitions dans
# le registry canonique R4 (rules/ruleset_registry.py), résout chaque
# `implementation_id` dans un binding statique fermé vers les fonctions
# historiques de rules/business_rules.py (corps et noms inchangés), déduplique
# de façon stable les ruleset_id puis les implementation_id sur l'ensemble d'un
# appel, conserve chaque RuleError tel que retourné (ordre, message,
# recommandation, données) et trace les rulesets/implémentations effectivement
# achevés, même sans violation.
#
# Il ne fait jamais : parsing, validation XSD, lecture de fichier, réseau,
# Schematron, import dynamique, mutation du modèle, ni substitution d'un bundle
# par défaut. Un refus (résolution non supportée, tuple vide) n'appelle aucune
# fonction métier. Une exception levée par une règle n'est pas convertie en
# violation métier : elle remonte comme DispatchError, cause conservée, avec le
# résultat partiel limité aux rulesets entièrement achevés (conservation
# atomique par ruleset). Une incohérence de configuration détectée avant toute
# exécution lève ValueError (code stable) sans qu'aucune règle ne soit appelée.

from __future__ import annotations

from dataclasses import dataclass, fields
from types import MappingProxyType
from typing import Any, Callable, Collection, List, Mapping, Sequence

from profiles.models import ResolutionReason, RulesetDefinition, RulesetResolution
from rules import business_rules
from rules.business_rules import (
    RuleError,
    check_br1, check_br2, check_br3, check_br5,
    check_br_s9,
    check_g1_01, check_g1_05, check_g1_07,
    check_g1_09, check_g1_10, check_g1_14, check_g1_24,
    check_g1_36, check_g2_01, check_g2_31,
    check_g1_12, check_g1_15, check_g1_16, check_g6_25,
)
from rules.common import en16931_cii_invoice, en16931_creditnote, en16931_invoice
from rules.profiles import peppol_bis_creditnote, peppol_bis_invoice
from rules.ruleset_registry import list_rulesets


# ============================================================
# Résultat typé — guide §9.2 (définition unique, absente ailleurs du dépôt)
# ============================================================

@dataclass(frozen=True)
class RuleValidationResult:
    """Résultat d'exécution du dispatcher.

    - errors : chaque RuleError retourné par les implémentations exécutées, dans
      l'ordre d'exécution, sans doublon dû à une implémentation partagée ;
    - executed_rulesets : rulesets entièrement achevés, ordre de résolution ;
    - executed_implementation_ids : implémentations physiquement appelées et
      achevées, chacune une seule fois par appel du dispatcher.
    """

    errors: tuple[RuleError, ...]
    executed_rulesets: tuple[str, ...]
    executed_implementation_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        for field in fields(self):
            if not isinstance(getattr(self, field.name), tuple):
                raise ValueError("TUPLE_FIELD_REQUIRED")


EMPTY_RESULT = RuleValidationResult(errors=(), executed_rulesets=(), executed_implementation_ids=())


class DispatchError(RuntimeError):
    """Défaillance technique pendant l'exécution d'une implémentation.

    `code` : code stable ; `ruleset_id` / `implementation_id` : point d'échec ;
    `partial` : résultat des seuls rulesets entièrement achevés avant l'échec
    (conservation atomique par ruleset) ; la cause originale est chaînée
    (`__cause__`) et n'est jamais reformulée en violation métier.
    """

    def __init__(
        self,
        code: str,
        *,
        ruleset_id: str,
        implementation_id: str,
        partial: RuleValidationResult,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.ruleset_id = ruleset_id
        self.implementation_id = implementation_id
        self.partial = partial


# ============================================================
# Bindings fermés — implementation_id -> fonction historique (ordre canonique)
# ============================================================
# Même ordre que pipeline/rules_validator.py::validate_rules et que
# rules/ruleset_registry.py::_AIFE_BASE_INVOICE_V3_19_RULE_IDS. Les corps des
# fonctions ne sont ni copiés ni modifiés : seules leurs références sont liées.

RuleImplementation = Callable[[Any], List[RuleError]]

IMPLEMENTATION_BINDINGS: Mapping[str, RuleImplementation] = MappingProxyType({
    # Partie 1 — présence obligatoire + calcul TVA
    "BR-1": check_br1,
    "BR-2": check_br2,
    "BR-3": check_br3,
    "BR-5": check_br5,
    "BR-S-9": check_br_s9,
    # Partie 2 — formats et valeurs
    "G1.01": check_g1_01,
    "G1.05": check_g1_05,
    "G1.07": check_g1_07,
    "G1.09": check_g1_09,
    "G1.10": check_g1_10,
    "G1.14": check_g1_14,
    "G1.24": check_g1_24,
    # Partie 3 — formats avancés + règles moyennes
    "G1.36": check_g1_36,
    "G2.01": check_g2_01,
    "G2.31": check_g2_31,
    "G1.12": check_g1_12,
    "G1.15": check_g1_15,
    "G1.16": check_g1_16,
    "G6.25": check_g6_25,
    # R14, lot 1 — EN16931_CORE_CREDITNOTE (rules/common/en16931_creditnote.py).
    # Identifiants distincts des 19 identifiants historiques ci-dessus : aucune
    # fonction historique n'est liée à un avoir, aucune fonction d'avoir à une
    # facture (le ruleset exige en outre le modèle CreditNote).
    **{
        implementation_id: implementation
        for implementation_id, _rule_id, _coverage_id, implementation
        in en16931_creditnote.IMPLEMENTATIONS
    },
    # R16-a — EN16931_CORE_INVOICE (composition : rules/common/
    # en16931_invoice.py). Identifiants propres à la facture EN 16931. Les
    # règles livrées sont écrites pour l'avoir et la facture : fonctions du
    # module commun, qui tirent du type du modèle reçu ce qui en dépend (le
    # ruleset exige en outre le modèle UblInvoice ; le modèle du service
    # historique AIFE reste refusé). BR-11, BR-CO-10 et BR-CO-16, puis (lot 3)
    # BR-CO-18, BR-CO-14, BR-CO-17, BR-S-01, BR-S-02 et BR-S-08, puis (lot 4)
    # BR-23, BR-CO-11 et BR-CO-12, puis (lot 5) BR-32, BR-33, BR-37 et BR-38 ne
    # sont liées qu'à la facture.
    **{
        implementation_id: implementation
        for implementation_id, _rule_id, _coverage_id, implementation
        in en16931_invoice.IMPLEMENTATIONS
    },
    # R16-b, lots 1 à 5 — PEPPOL_BIS_INVOICE (rules/profiles/peppol_bis_invoice.py).
    # Identifiants propres aux règles Peppol de la facture (dix au lot 1, sept
    # au lot 2 — remises, charges et lignes —, neuf compléments syntaxiques au
    # lot 3, cinq règles de listes de codes au lot 4, neuf règles de listes de
    # codes du noyau CEN au lot 5, à la suite). Pour une facture
    # Peppol, les 38 implémentations de EN16931_CORE_INVOICE ci-dessus
    # s'exécutent d'abord, une seule fois (mêmes fonctions, mêmes
    # identifiants) ; celles-ci s'y ajoutent. Le ruleset exige le modèle
    # UblInvoice et n'est compatible qu'avec le profil PEPPOL_BIS_UBL_INVOICE.
    **{
        implementation_id: implementation
        for implementation_id, _rule_id, _coverage_id, implementation
        in peppol_bis_invoice.IMPLEMENTATIONS
    },
    # R18, lot 1 — EN16931_CORE_CII_INVOICE (rules/common/en16931_cii_invoice.py).
    # Identifiants propres à la facture CII D16B (« EN16931-CII.… »), distincts
    # de tous les autres. Ces fonctions n'acceptent que le modèle CiiInvoice (le
    # ruleset l'exige aussi) : aucune ne s'exécute sur un document UBL, et
    # aucune règle UBL, AIFE ou Peppol ne s'exécute sur une facture CII.
    **{
        implementation_id: implementation
        for implementation_id, _rule_id, _coverage_id, implementation
        in en16931_cii_invoice.IMPLEMENTATIONS
    },
    # R20, lot 1 — PEPPOL_BIS_CREDITNOTE (rules/profiles/peppol_bis_creditnote.py).
    # Identifiants propres aux règles Peppol de l'avoir (« PEPPOL-CN.… »), distincts
    # de ceux des règles Peppol de la facture (mêmes assertions officielles,
    # fonctions propres au modèle de l'avoir). Pour un avoir Peppol, les 30
    # implémentations de EN16931_CORE_CREDITNOTE ci-dessus s'exécutent d'abord,
    # une seule fois (mêmes fonctions, mêmes identifiants que pour l'avoir
    # EN 16931) ; celles-ci s'y ajoutent. Le ruleset exige le modèle CreditNote et
    # n'est compatible qu'avec le profil PEPPOL_BIS_UBL_CREDITNOTE.
    **{
        implementation_id: implementation
        for implementation_id, _rule_id, _coverage_id, implementation
        in peppol_bis_creditnote.IMPLEMENTATIONS
    },
})

# Code lists réellement disponibles pour le bundle historique : ce sont les
# constantes de rules/business_rules.py effectivement importées et exécutées
# par G1.01 (ALLOWED_INVOICE_TYPES), G1.24 (ALLOWED_TAX_RATES) et G2.31
# (ALLOWED_TAX_CATEGORIES). Mapping fermé id -> objet réel ; aucune ressource
# CSV, aucun descripteur physique, aucune liste normative nouvellement qualifiée.
AVAILABLE_CODE_LISTS: Mapping[str, Collection] = MappingProxyType({
    "ALLOWED_INVOICE_TYPES": business_rules.ALLOWED_INVOICE_TYPES,
    "ALLOWED_TAX_RATES": business_rules.ALLOWED_TAX_RATES,
    "ALLOWED_TAX_CATEGORIES": business_rules.ALLOWED_TAX_CATEGORIES,
    # R14 lot 4 — listes des assertions BR-CL-16 / BR-CL-18 (artefacts CEN
    # 1.3.16), réellement exécutées par rules/common/en16931_creditnote.py.
    **en16931_creditnote.CODE_LISTS,
    # R16-b lot 4 — listes des assertions BR-CL-19, BR-CL-20, BR-CL-06 et
    # BR-CL-24 (artefacts CEN 1.3.16), réellement exécutées par
    # rules/profiles/peppol_bis_invoice.py (règles Peppol de listes de codes de
    # la facture). Aucune liste ne vient de l'artefact Peppol.
    # R16-b lot 5 — s'y ajoutent les listes des assertions CEN BR-CL-01, 03, 04,
    # 14, 17, 22 et 23. Les listes de BR-CL-16 et de BR-CL-18, que le même
    # module lit pour la facture Peppol, sont celles de l'avoir : mêmes
    # identifiants, mêmes objets — elles ne sont exposées qu'une fois, à leur
    # place d'origine (aucun identifiant en double).
    **peppol_bis_invoice.CODE_LISTS,
    # R18, lot 5 — listes des assertions BR-CL-01, 03, 04, 14, 16, 17 et 18 du
    # fichier de validation CEN pour CII (artefacts 1.3.16), réellement exécutées
    # par rules/common/en16931_cii_invoice.py. Identifiants propres à la facture
    # CII (« EN16931_CII_… ») : aucune liste n'est partagée avec les profils UBL.
    **en16931_cii_invoice.CODE_LISTS,
})


def available_code_list_ids() -> tuple[str, ...]:
    """Identifiants des code lists dont l'objet réel est lié ci-dessus."""
    return tuple(AVAILABLE_CODE_LISTS)


# Sentinel privé : distingue une clé absente d'une valeur présente invalide.
_MISSING = object()


def _real_registry() -> dict[str, RulesetDefinition]:
    return {ruleset.ruleset_id: ruleset for ruleset in list_rulesets()}


def _validate_rule_errors(produced: Any) -> list[RuleError]:
    """Une implémentation doit retourner une séquence (non chaîne) de RuleError."""
    if isinstance(produced, (str, bytes)) or not isinstance(produced, Sequence):
        raise TypeError("RULE_RESULT_INVALID")
    validated: list[RuleError] = []
    for item in produced:
        if not isinstance(item, RuleError):
            raise TypeError("RULE_RESULT_INVALID")
        validated.append(item)
    return validated


# ============================================================
# Plan d'exécution — validé intégralement avant tout appel métier
# ============================================================

def _build_plan(
    model: Any,
    resolution: RulesetResolution,
    registry: Mapping[str, RulesetDefinition],
    bindings: Mapping[str, RuleImplementation],
) -> list[tuple[str, tuple[str, ...]]]:
    declared = set(resolution.declared_rulesets)
    model_type = type(model).__name__
    seen_rulesets: set[str] = set()
    seen_implementations: set[str] = set()
    plan: list[tuple[str, tuple[str, ...]]] = []

    for ruleset_id in resolution.executable_rulesets:
        if not isinstance(ruleset_id, str) or not ruleset_id:
            raise ValueError("EXECUTABLE_RULESET_ID_INVALID")
        if ruleset_id in seen_rulesets:
            continue  # déduplication stable des ruleset_id (première occurrence)
        seen_rulesets.add(ruleset_id)
        if ruleset_id not in declared:
            raise ValueError("EXECUTABLE_RULESET_NOT_DECLARED")

        definition = registry.get(ruleset_id, _MISSING)
        if definition is _MISSING:
            raise ValueError("RULESET_DEFINITION_MISSING")
        if not isinstance(definition, RulesetDefinition) or definition.ruleset_id != ruleset_id:
            raise ValueError("RULESET_DEFINITION_INVALID")
        if not definition.enabled or not definition.implementation_ids:
            raise ValueError("RULESET_NOT_EXECUTABLE")
        if definition.required_model_types and model_type not in definition.required_model_types:
            raise ValueError("MODEL_TYPE_INCOMPATIBLE")

        implementations: list[str] = []
        for implementation_id in definition.implementation_ids:
            if not isinstance(implementation_id, str) or not implementation_id:
                raise ValueError("IMPLEMENTATION_ID_INVALID")
            binding = bindings.get(implementation_id)
            if binding is None or not callable(binding):
                raise ValueError("IMPLEMENTATION_NOT_BOUND")
            if implementation_id in seen_implementations:
                # Implémentation partagée : sa contribution (erreurs, exécution)
                # provient du premier ruleset qui l'a exécutée dans cet appel ;
                # aucune seconde exécution physique, aucun double comptage.
                continue
            seen_implementations.add(implementation_id)
            implementations.append(implementation_id)
        plan.append((ruleset_id, tuple(implementations)))
    return plan


# ============================================================
# Dispatch
# ============================================================

def _check_resolution_consistency(resolution: RulesetResolution) -> bool:
    """Frontière d'exécution : les invariants R8 (`supported=True` <=>
    `executable_rulesets` non vide <=> `reason=OK`) sont revérifiés avant tout
    appel métier. Retourne True si le dispatch doit se poursuivre, False pour un
    refus cohérent ; lève ValueError pour toute résolution structurellement
    incohérente (construite directement, jamais issue de resolve_rulesets)."""
    if not isinstance(resolution.supported, bool):
        raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
    if resolution.reason is not None and not isinstance(resolution.reason, ResolutionReason):
        raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
    has_executable = bool(resolution.executable_rulesets)
    if resolution.supported != has_executable:
        raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
    if resolution.supported:
        if resolution.reason is not ResolutionReason.OK:
            raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
        return True
    if resolution.reason is None or resolution.reason is ResolutionReason.OK:
        raise ValueError("RULESET_RESOLUTION_INCONSISTENT")
    return False


def _dispatch_rules(
    model: Any,
    resolution: RulesetResolution,
    *,
    ruleset_registry: Mapping[str, RulesetDefinition],
    implementation_bindings: Mapping[str, RuleImplementation],
) -> RuleValidationResult:
    """Moteur interne du dispatcher. Les mappings sont explicites afin que les
    tests puissent injecter des rulesets/bindings synthétiques ; le chemin de
    production (`dispatch_rules`) fournit toujours le registry R4 réel et les
    bindings fermés. Aucun second dispatcher, aucun import dynamique."""
    if not isinstance(resolution, RulesetResolution):
        raise ValueError("RULESET_RESOLUTION_REQUIRED")
    if isinstance(ruleset_registry, (str, bytes)) or not isinstance(ruleset_registry, Mapping):
        raise ValueError("RULESET_REGISTRY_MAPPING_REQUIRED")
    if (
        isinstance(implementation_bindings, (str, bytes))
        or not isinstance(implementation_bindings, Mapping)
    ):
        raise ValueError("IMPLEMENTATION_BINDINGS_MAPPING_REQUIRED")

    # Refus contrôlé (résolution cohérente non supportée) : aucune fonction
    # métier, aucun bundle par défaut. Toute incohérence structurelle est
    # rejetée ici, avant le plan.
    if not _check_resolution_consistency(resolution):
        return EMPTY_RESULT

    registry = ruleset_registry
    bindings = implementation_bindings

    plan = _build_plan(model, resolution, registry, bindings)

    errors: list[RuleError] = []
    executed_rulesets: list[str] = []
    executed_implementations: list[str] = []
    # Point de conservation atomique : état après le dernier ruleset achevé.
    committed_errors = 0
    committed_implementations = 0

    def _partial() -> RuleValidationResult:
        return RuleValidationResult(
            errors=tuple(errors[:committed_errors]),
            executed_rulesets=tuple(executed_rulesets),
            executed_implementation_ids=tuple(executed_implementations[:committed_implementations]),
        )

    for ruleset_id, implementations in plan:
        for implementation_id in implementations:
            try:
                produced = bindings[implementation_id](model)
            except Exception as exc:
                raise DispatchError(
                    "RULE_IMPLEMENTATION_FAILED",
                    ruleset_id=ruleset_id,
                    implementation_id=implementation_id,
                    partial=_partial(),
                ) from exc
            try:
                validated = _validate_rule_errors(produced)
            except TypeError as exc:
                raise DispatchError(
                    "RULE_RESULT_INVALID",
                    ruleset_id=ruleset_id,
                    implementation_id=implementation_id,
                    partial=_partial(),
                ) from exc
            errors.extend(validated)
            executed_implementations.append(implementation_id)
        executed_rulesets.append(ruleset_id)
        committed_errors = len(errors)
        committed_implementations = len(executed_implementations)

    return RuleValidationResult(
        errors=tuple(errors),
        executed_rulesets=tuple(executed_rulesets),
        executed_implementation_ids=tuple(executed_implementations),
    )


# ============================================================
# Portée d'évaluation (R14) — règles appelées / évaluées / non évaluées
# ============================================================

@dataclass(frozen=True)
class RuleScopeSummary:
    """Portée réelle des règles exécutées pour un document, par identifiant
    officiel de règle. `called` : règles appelées ; `evaluated` : règles dont
    la condition a réellement été évaluée ; `not_applicable` : règles dont le
    contexte est absent du document ; `not_evaluable` : (règle, motif) lorsque
    l'assertion officielle ne peut pas être évaluée sans ambiguïté ;
    `violated` : règles ayant émis au moins une violation."""

    called: tuple[str, ...]
    evaluated: tuple[str, ...]
    not_applicable: tuple[tuple[str, str], ...]
    not_evaluable: tuple[tuple[str, str], ...]
    violated: tuple[str, ...]
    violation_count: int


# Compositions dont les implémentations déclarent un statut de portée (liste
# fermée). Chacune expose RULE_ID_BY_IMPLEMENTATION et evaluation_scope ; les
# statuts sont ceux du module commun. R16-b : les règles Peppol de la facture
# s'ajoutent à celles de la facture EN 16931 (identifiants d'implémentation et
# identifiants officiels tous distincts). R16-b, lot 5 : BR-CL-16 et BR-CL-18,
# règles du noyau CEN, sont livrées pour la facture Peppol comme pour l'avoir —
# identifiants d'implémentation distincts (« PEPPOL-INV.… », « EN16931-CN.… ») ;
# un même document n'exécute jamais les deux, et le résumé est établi par
# identifiant d'implémentation. R18, lot 1 : la facture CII D16B s'y ajoute
# (identifiants d'implémentation « EN16931-CII.… » ; ses règles « BR-… » portent
# le même identifiant officiel que celles d'un document UBL, qu'un même document
# n'exécute jamais).
# R20, lot 1 : les règles Peppol de l'avoir s'y ajoutent, à la suite
# (identifiants d'implémentation « PEPPOL-CN.… » ; leurs identifiants officiels
# sont ceux des règles Peppol de la facture, qu'un même document n'exécute
# jamais).
_SCOPED_COMPOSITIONS = (
    en16931_creditnote, en16931_invoice, peppol_bis_invoice, en16931_cii_invoice, peppol_bis_creditnote)


def summarize_rule_scope(model: Any, result: RuleValidationResult) -> RuleScopeSummary | None:
    """Résume la portée des implémentations exécutées qui déclarent un statut
    de portée (compositions de _SCOPED_COMPOSITIONS : avoir et facture
    EN 16931, règles Peppol de la facture). Retourne None si aucune implémentation exécutée n'en déclare
    (bundle historique AIFE : aucun résumé, rapport inchangé). Ne réexécute
    aucune règle : seuls les prédicats de portée, déjà utilisés par les règles
    elles-mêmes, sont consultés."""
    if not isinstance(result, RuleValidationResult):
        raise ValueError("RULE_VALIDATION_RESULT_REQUIRED")
    compositions = {
        implementation_id: composition
        for composition in _SCOPED_COMPOSITIONS
        for implementation_id in composition.RULE_ID_BY_IMPLEMENTATION
    }
    rule_ids = {
        implementation_id: composition.RULE_ID_BY_IMPLEMENTATION[implementation_id]
        for implementation_id, composition in compositions.items()
    }
    scoped = [i for i in result.executed_implementation_ids if i in rule_ids]
    if not scoped:
        return None
    evaluated: list[str] = []
    not_applicable: list[tuple[str, str]] = []
    not_evaluable: list[tuple[str, str]] = []
    for implementation_id in scoped:
        status, motif = compositions[implementation_id].evaluation_scope(implementation_id, model)
        rule_id = rule_ids[implementation_id]
        if status == en16931_creditnote.SCOPE_EVALUATED:
            evaluated.append(rule_id)
        elif status == en16931_creditnote.SCOPE_NOT_APPLICABLE:
            not_applicable.append((rule_id, motif or ""))
        elif status == en16931_creditnote.SCOPE_NOT_EVALUABLE:
            not_evaluable.append((rule_id, motif or ""))
        else:
            raise ValueError("RULE_SCOPE_STATUS_INVALID")
    called = tuple(rule_ids[i] for i in scoped)
    scoped_rule_ids = set(called)
    violations = [e.rule_id for e in result.errors if e.rule_id in scoped_rule_ids]
    if set(violations) - set(evaluated):
        # Une règle non évaluée ne peut pas avoir émis de violation.
        raise ValueError("RULE_SCOPE_INCONSISTENT")
    return RuleScopeSummary(
        called=called,
        evaluated=tuple(evaluated),
        not_applicable=tuple(not_applicable),
        not_evaluable=tuple(not_evaluable),
        violated=tuple(dict.fromkeys(violations)),
        violation_count=len(violations),
    )


def dispatch_rules(model: Any, resolution: RulesetResolution) -> RuleValidationResult:
    """Contrat public R9 (guide R9 D.1) : exécute une fois chaque implémentation
    des rulesets exécutables résolus, avec le registry canonique R4 et les
    bindings fermés de ce module. Seul point d'appel du chemin de production."""
    return _dispatch_rules(
        model,
        resolution,
        ruleset_registry=_real_registry(),
        implementation_bindings=IMPLEMENTATION_BINDINGS,
    )
