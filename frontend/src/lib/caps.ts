import { useHealth } from './queries'

export interface Capabilities {
  xsdAdvanced: boolean
  corrections: boolean
  correctionsApply: boolean
  correctionsBulk: boolean
  ai: boolean
  aiExplanations: boolean
}

/**
 * Fonctions avancées réellement actives sur le service, lues dans `GET /health` (configuration du serveur).
 * La validation XSD avancée n'est pas publiée par /health : chaque erreur n'affiche que les champs qu'elle contient.
 */
export function useCaps(): Capabilities & { known: boolean } {
  const health = useHealth()
  const h = health.data
  const c = h?.checks.corrections
  const ai = h?.checks.ai
  return {
    known: !!h,
    xsdAdvanced: true,
    corrections: !!c?.enabled,
    correctionsApply: !!c?.apply_enabled,
    correctionsBulk: !!c?.bulk_enabled,
    ai: h?.model === 'ok',
    aiExplanations: ai?.shap === 'ok',
  }
}
