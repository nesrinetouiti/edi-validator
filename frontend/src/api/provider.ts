import type { EdiApi } from './contracts'
import { demoApi } from '@/demo/demoApi'

/**
 * Point d'accès unique aux données. Prototype : uniquement la démonstration, aucun appel réseau.
 * L'intégration R32 fournira une implémentation réelle d'EdiApi (voir docs/API_MAPPING.md) et la sélectionnera ici.
 */
export const api: EdiApi = demoApi
