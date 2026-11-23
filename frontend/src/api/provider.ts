import type { EdiApi } from './contracts'
import { demoApi } from '@/demo/demoApi'
import { realApi } from './realApi'

/**
 * Point d'accès unique aux données. Par défaut : le service réel (FastAPI, voir realApi.ts et docs/API_MAPPING.md).
 * La démonstration (aucun appel réseau, données synthétiques) n'est active que si VITE_USE_DEMO=true.
 */
export const isDemo = String(import.meta.env.VITE_USE_DEMO ?? '').toLowerCase() === 'true'
export const api: EdiApi = isDemo ? demoApi : realApi
