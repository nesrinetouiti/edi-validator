import type { EdiApi } from './contracts'
import { realApi } from './realApi'

/** Point d'accès unique aux données : le service FastAPI (voir realApi.ts et docs/API_MAPPING.md). */
export const api: EdiApi = realApi
