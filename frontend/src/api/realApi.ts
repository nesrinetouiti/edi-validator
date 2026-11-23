/**
 * Implémentation réelle d'EdiApi : appels au service FastAPI (routes de api/routes.py, base 4177c593).
 *
 * - Toutes les requêtes passent par `BASE` (par défaut `/api`, relayé vers le service par le serveur de
 *   développement : même origine, donc cookie de session et contrôle d'origine sans CORS).
 * - Mode public : le jeton CSRF reçu de `GET /session` reste en mémoire et accompagne chaque écriture.
 * - Les erreurs du service (ErrorResponse) deviennent des ApiError ; aucun calcul métier n'est fait ici.
 */
import {
  ApiError,
  type ApplyRequest,
  type ApplyResponse,
  type CanonicalReport,
  type Comparison,
  type CorrectionsState,
  type EdiApi,
  type Health,
  type InvoiceList,
  type ProfileId,
  type SessionState,
  type ValidationResponse,
} from './contracts'

const BASE = String(import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

let csrfToken: string | null = null

type Init = RequestInit & { write?: boolean }

async function send(path: string, init: Init = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.write && csrfToken) headers.set('X-CSRF-Token', csrfToken)
  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers, credentials: 'same-origin' })
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Le service de validation est injoignable. Vérifiez qu’il est démarré.', '')
  }
  if (res.ok) return res
  let body: { error_code?: string; message?: string; correlation_id?: string } = {}
  try {
    body = await res.json()
  } catch {
    /* réponse non JSON */
  }
  const retry = Number(res.headers.get('Retry-After')) || undefined
  throw new ApiError(
    res.status,
    body.error_code ?? `HTTP_${res.status}`,
    body.message ?? 'Le service a refusé la requête.',
    body.correlation_id ?? res.headers.get('X-Correlation-ID') ?? '',
    retry,
  )
}

async function json<T>(path: string, init: Init = {}): Promise<T> {
  const res = await send(path, { ...init, headers: { Accept: 'application/json', ...(init.headers ?? {}) } })
  return (await res.json()) as T
}

function jsonBody(body: unknown): Init {
  return { method: 'POST', write: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

function filenameOf(res: Response, fallback: string): string {
  const cd = res.headers.get('Content-Disposition') ?? ''
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd)
  return m ? decodeURIComponent(m[1]) : fallback
}

async function readSession(res: Response): Promise<SessionState> {
  const s = (await res.json()) as SessionState & { csrf_token?: string | null }
  csrfToken = s.csrf_token ?? null
  return { mode: s.mode, session_required: s.session_required, session: s.session }
}

const enc = encodeURIComponent

export const realApi: EdiApi = {
  async health() {
    try {
      return await json<Health>('/health')
    } catch (e) {
      // 503 : le corps reste un Health complet (base indisponible).
      if (e instanceof ApiError && e.status === 503) return { status: 'unavailable', version: '', database: 'unavailable', model: 'unavailable', checks: { corrections: { enabled: false, apply_enabled: false, bulk_enabled: false }, ocr: 'not_provided' } }
      throw e
    }
  },

  async session() {
    try {
      return await readSession(await send('/session'))
    } catch (e) {
      // Mode local : la route de session n'est pas exposée ; aucune session n'est nécessaire.
      if (e instanceof ApiError && e.status === 404) return { mode: 'local', session_required: false, session: null }
      throw e
    }
  },

  async startSession() {
    return readSession(await send('/session', { method: 'POST', write: true }))
  },

  async renewSession() {
    return readSession(await send('/session', { method: 'POST', write: true }))
  },

  async endSession() {
    await send('/session', { method: 'DELETE', write: true })
    csrfToken = null
  },

  async validate(file, target: ProfileId | null) {
    if (!(file instanceof Blob)) throw new ApiError(400, 'EMPTY_FILE', 'Aucun fichier à transmettre.', '')
    const form = new FormData()
    form.append('file', file as Blob, file.name)
    if (target) form.append('target_profile_id', target)
    return json<ValidationResponse>('/validate', { method: 'POST', write: true, body: form })
  },

  report(id) {
    return json<CanonicalReport>(`/reports/${enc(id)}`)
  },

  invoices({ page, size }) {
    return json<InvoiceList>(`/invoices?page=${page}&size=${size}`)
  },

  async compare(leftId, rightId) {
    const raw = await json<{ left_report_id: string; right_report_id: string; equal: boolean; differences: Comparison['differences']; summary: Record<string, unknown> }>(
      '/reports/compare',
      jsonBody({ left_report_id: leftId, right_report_id: rightId }),
    )
    // Le résumé est lu tel quel ; seules les clés connues de l'écran sont reprises sous leur nom d'affichage.
    const s = raw.summary as Record<string, unknown>
    const byCategory = (s.by_category ?? s.par_categorie ?? {}) as Comparison['summary']['by_category']
    return {
      ...raw,
      summary: {
        total: Number(s.total ?? s.total_differences ?? raw.differences.length),
        by_category: byCategory,
        excluded_volatile_paths: (s.excluded_volatile_paths ?? s.champs_volatils_exclus ?? []) as string[],
      },
    }
  },

  corrections(reportId) {
    return json<CorrectionsState>(`/reports/${enc(reportId)}/corrections`)
  },

  applyCorrections(reportId, body: ApplyRequest) {
    return json<ApplyResponse>(`/reports/${enc(reportId)}/corrections/apply`, jsonBody(body))
  },

  async download(kind, id) {
    const path = kind === 'json' ? `/reports/${enc(id)}/json` : kind === 'pdf' ? `/reports/${enc(id)}/pdf` : `/corrections/${enc(id)}/xml`
    const res = await send(path)
    const fallback = kind === 'xml' ? `${id}.corrige.xml` : `rapport_${id}.${kind}`
    return { filename: filenameOf(res, fallback), blob: await res.blob() }
  },
}
