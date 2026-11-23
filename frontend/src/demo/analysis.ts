/**
 * Construction des sections `analyse_ia` de démonstration.
 * Les statistiques de référence (moyenne, écart type), les seuils (2 et 3 écarts types), le seuil de probabilité
 * du modèle et la valeur de base SHAP reprennent ceux d'un rapport réel du service (modèle edi-random-forest-v6).
 * Les valeurs des documents et les contributions SHAP des documents synthétiques sont inventées pour la
 * démonstration ; elles respectent l'additivité (somme des contributions = sortie − valeur de base).
 */
import type { AiAnalysis, ComplianceStatus, Severity, ShapContribution, ZScoreItem } from '@/api/contracts'

export const FEATURE_LABELS: Record<string, string> = {
  total_ht: 'Total hors TVA',
  total_tva: 'Total de TVA',
  ratio_tva_ht: 'Rapport TVA / hors TVA',
  taux_tva: 'Taux de TVA dominant',
  nb_ventilations_tva: 'Nombre de ventilations de TVA',
  nb_lignes: 'Nombre de lignes',
  ecart_tva_ventilations_ht: 'Écart entre la TVA et ses ventilations',
}

const REF: Record<string, { mean: number; std: number }> = {
  total_tva: { mean: 1346.17099918897, std: 1417.7291408709516 },
  total_ht: { mean: 7968.322989456609, std: 7871.53944292371 },
  ratio_tva_ht: { mean: 0.1699300790895828, std: 0.054880774633694646 },
  taux_tva: { mean: 17.11513381995134, std: 5.7792362344960155 },
  nb_ventilations_tva: { mean: 1.3474452554744525, std: 0.7404183581852005 },
  nb_lignes: { mean: 3.365774533657745, std: 2.18177135957612 },
  ecart_tva_ventilations_ht: { mean: 0, std: 0 },
}
const ORDER = ['total_tva', 'total_ht', 'ratio_tva_ht', 'taux_tva', 'nb_ventilations_tva', 'nb_lignes', 'ecart_tva_ventilations_ht']

export const BASE_VALUE = 0.06340702802640379
export const THRESHOLD = 0.5016739766081871
const MODEL = 'edi-random-forest-v6'

const NOTICE =
  "Signal statistique indicatif d'un classifieur des familles d'anomalies étudiées (données synthétiques) : il ne modifie ni la conformité, ni le code du rapport, ni les erreurs constatées, et ne corrige rien."
const ZLIMITS =
  "Indicateurs statistiques calculés sur le jeu de référence (données synthétiques) ; taux dominant pour une facture multi-taux, domaine EUR seulement, montants d'avoir lus tels qu'écrits, nombre de lignes toujours nul pour AIFE BASE (sans niveau ligne). Un écart non nul entre la TVA totale et la somme des ventilations ne prouve pas à lui seul une violation de BR-CO-14 : la règle relève du contrôle déterministe."
const SHAPLIMITS =
  "Contributions SHAP interventionnelles du modèle livré par rapport à un fond de 300 documents synthétiques du développement : elles décrivent comment le modèle a produit sa sortie, pas la cause métier d'une anomalie ; montants, rapport TVA / hors TVA et taux sont dépendants."

const fr = (n: number) => n.toFixed(2).replace('.', ',').replace('-', '−')

function zItem(feature: string, value: number): ZScoreItem {
  const { mean, std } = REF[feature]
  const label = FEATURE_LABELS[feature]
  if (std === 0) {
    return {
      feature,
      value,
      mean,
      std,
      z_score: null,
      level: 'NON_VARIANT',
      differs_from_constant: value !== mean,
      interpretation: `${label} : valeur égale à la valeur constante du jeu de référence ; écart type de référence nul, z-score non défini.`,
    }
  }
  const z = (value - mean) / std
  const m = Math.abs(z)
  const level = m > 3 ? 'TRES_ATYPIQUE' : m > 2 ? 'ATYPIQUE' : 'NORMAL'
  const dir = z > 0 ? 'supérieure' : 'inférieure'
  const interpretation =
    level === 'NORMAL'
      ? `${label} : dans la plage habituelle du jeu de référence (z = ${fr(z)}).`
      : `${label} : valeur ${level === 'TRES_ATYPIQUE' ? 'nettement ' : ''}${dir} à celles du jeu de référence (z = ${fr(z)}). Écart statistique indicatif à vérifier dans son contexte commercial ; ce n'est ni une erreur constatée ni une obligation fiscale.`
  return { feature, value, mean, std, z_score: z, level, differs_from_constant: null, interpretation }
}

export interface DocFeatures {
  total_ht: number
  total_tva: number
  taux_tva: number
  nb_ventilations_tva: number
  nb_lignes: number
  ecart_tva_ventilations_ht?: number
}

/** Répartit `output − base` sur les caractéristiques selon des poids relatifs (signe compris). */
function contributions(f: DocFeatures, output: number, weights: Record<string, number>): ShapContribution[] {
  const total = output - BASE_VALUE
  const sum = Object.values(weights).reduce((a, b) => a + b, 0)
  const values: Record<string, number> = { ...f, ratio_tva_ht: f.total_tva / f.total_ht, ecart_tva_ventilations_ht: f.ecart_tva_ventilations_ht ?? 0 }
  return ORDER.map((feature) => {
    const p = (total * (weights[feature] ?? 0)) / sum
    return { feature, value: values[feature], contribution_probability: p, contribution_score: -p }
  }).sort((a, b) => Math.abs(b.contribution_probability) - Math.abs(a.contribution_probability))
}

function severity(alert: boolean | null, violations: boolean, compliance: ComplianceStatus): Severity {
  if (violations) return alert ? 'HIGH' : 'MEDIUM'
  if (compliance === 'NOT_EVALUATED') return 'LOW'
  return alert ? 'REVIEW' : 'LOW'
}

export function aiAvailable(
  f: DocFeatures,
  output: number,
  weights: Record<string, number>,
  ctx: { violations: boolean; compliance: ComplianceStatus; profile: string; docType: string },
  options: { shap?: boolean } = {},
): AiAnalysis {
  const alert = output >= THRESHOLD
  const ratio = f.total_tva / f.total_ht
  const items = ORDER.map((k) => zItem(k, k === 'ratio_tva_ht' ? ratio : ((f as unknown as Record<string, number>)[k] ?? 0)))
  const suspects = items.filter((i) => i.level === 'ATYPIQUE' || i.level === 'TRES_ATYPIQUE').map((i) => i.feature)
  const contribs = contributions(f, output, weights)
  const sev = severity(alert, ctx.violations, ctx.compliance)
  const reasons = [
    ctx.violations ? 'VIOLATIONS_METIER_CONSTATEES' : 'AUCUNE_VIOLATION_DANS_LES_REGLES_EXECUTEES',
    alert ? 'SIGNAL_STATISTIQUE_FAMILLE_ANOMALIE' : 'SIGNAL_STATISTIQUE_NORMAL',
    ...(suspects.length ? [`FEATURES_ATYPIQUES:${suspects.join(',')}`] : []),
    `CONTRIBUTIONS_PRINCIPALES:${contribs.slice(0, 2).map((c) => c.feature).join(',')}`,
  ]
  return {
    disponible: true,
    raison: null,
    methode: 'random_forest',
    modele_version: MODEL,
    score: THRESHOLD - output,
    alerte: alert,
    frontiere: false,
    interpretation: alert
      ? "Le document ressemble aux familles d'anomalies apprises : vérification recommandée."
      : "Le document ne ressemble pas aux familles d'anomalies apprises.",
    features: {
      profile_id: ctx.profile,
      document_type: ctx.docType,
      currency: 'EUR',
      total_ht: f.total_ht.toFixed(2),
      total_tva: f.total_tva.toFixed(2),
      taux_tva: String(f.taux_tva),
      ratio_tva_ht: String(ratio),
      nb_lignes: f.nb_lignes,
      nb_ventilations_tva: f.nb_ventilations_tva,
      ecart_tva_ventilations_ht: String(f.ecart_tva_ventilations_ht ?? 0),
    },
    analyse_zscore: { status: 'indicatif', reference_population: 'etiquette_0', items, suspect_features: suspects, limits: ZLIMITS },
    analyse_zscore_raison: null,
    explication_shap:
      options.shap === false
        ? null
        : {
            available: true,
            reason: null,
            method: 'shapley_interventionnel_exact',
            output: 'p_anomalie',
            base_value: BASE_VALUE,
            model_output: output,
            probability_threshold: THRESHOLD,
            contributions: contribs,
            limits: SHAPLIMITS,
          },
    severite_finale: sev,
    severite: {
      final_severity: sev,
      ai_available: true,
      has_business_violations: ctx.violations,
      reasons,
      compliance_status: ctx.compliance,
      status: 'priorité de revue indicative ; ne modifie pas la conformité',
    },
    avertissement: NOTICE,
    limites: ZLIMITS,
  }
}

export function aiUnavailable(reason: string, ctx: { violations: boolean; compliance: ComplianceStatus }): AiAnalysis {
  const sev = severity(null, ctx.violations, ctx.compliance)
  return {
    disponible: false,
    raison: reason,
    methode: null,
    modele_version: MODEL,
    score: null,
    alerte: null,
    frontiere: null,
    interpretation: null,
    features: null,
    analyse_zscore: null,
    analyse_zscore_raison: reason,
    explication_shap: null,
    severite_finale: sev,
    severite: {
      final_severity: sev,
      ai_available: false,
      has_business_violations: ctx.violations,
      reasons: [
        ctx.violations ? 'VIOLATIONS_METIER_CONSTATEES' : ctx.compliance === 'NOT_EVALUATED' ? 'REGLES_NON_EVALUEES' : 'AUCUNE_VIOLATION_DANS_LES_REGLES_EXECUTEES',
        `IA_INDISPONIBLE:${reason}`,
      ],
      compliance_status: ctx.compliance,
      status: 'priorité de revue indicative ; ne modifie pas la conformité',
    },
    avertissement: NOTICE,
    limites: null,
  }
}
