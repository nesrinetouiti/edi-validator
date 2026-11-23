import { isDemo } from '@/api/provider'
import type { Capabilities } from '@/demo/scenarios'
import { useDemo } from '@/demo/store'
import { useHealth } from './queries'

/**
 * Fonctions avancées réellement actives sur le service. Avec l'API réelle, elles sont lues dans `GET /health`
 * (configuration du serveur) ; en démonstration, dans les réglages simulés. La validation XSD avancée n'est pas
 * publiée par /health : elle est considérée active et chaque erreur n'affiche que les champs qu'elle contient.
 */
export function useCaps(): Capabilities & { known: boolean } {
  const demoCaps = useDemo((s) => s.caps)
  const health = useHealth()
  if (isDemo) return { ...demoCaps, known: true }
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
