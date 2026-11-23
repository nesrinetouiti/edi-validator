/**
 * Implémentation de démonstration de l'interface EdiApi. Aucun appel réseau : chaque méthode simule la réponse
 * du service réel (mêmes formes, mêmes codes d'erreur) à partir de l'état de src/demo/store.ts.
 * Les délais sont courts et ne représentent pas une mesure du service.
 */
import {
  ApiError,
  type ApplyRequest,
  type ApplyResponse,
  type CanonicalReport,
  type Comparison,
  type CorrectionsState,
  type Difference,
  type EdiApi,
  type Health,
  type ProfileId,
  type SessionState,
} from '@/api/contracts'
import { DEMO_NOW, demo, makeEntry, newId, type Entry } from './store'
import { PROPOSALS, revalidatedReport, scenarioMeta } from './scenarios'

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
const corr = () => newId('c').slice(0, 13)

function guard(write = false) {
  const s = demo.get()
  if (s.mode === 'public' && s.session.phase !== 'active')
    throw new ApiError(401, 'SESSION_REQUIRED', 'Une session est nécessaire pour accéder à cette ressource.', corr())
  if (s.fault === 'network') throw new TypeError('Failed to fetch')
  if (write && s.fault === 'busy')
    throw new ApiError(503, 'SERVICE_BUSY', 'Le service traite déjà le maximum de demandes. Réessayez dans quelques secondes.', corr(), 5)
  if (write && s.fault === 'rate')
    throw new ApiError(429, 'RATE_LIMITED', 'Trop de demandes en peu de temps. Réessayez dans un moment.', corr(), 60)
}

function entry(id: string): Entry {
  const e = demo.get().entries.find((x) => x.summary.report_id === id)
  if (!e) throw new ApiError(404, 'REPORT_NOT_FOUND', 'Aucun rapport ne correspond à cet identifiant.', corr())
  return e
}

function flatten(prefix: string, v: unknown, out: Map<string, unknown>) {
  if (v && typeof v === 'object' && !Array.isArray(v)) {
    for (const [k, x] of Object.entries(v)) flatten(prefix ? `${prefix}.${k}` : k, x, out)
  } else if (Array.isArray(v)) {
    if (!v.length) out.set(prefix, [])
    v.forEach((x, i) => flatten(`${prefix}[${i}]`, x, out))
  } else out.set(prefix, v)
}

function category(path: string): Difference['category'] {
  if (path.startsWith('analyse_ia')) return 'AI'
  if (/^(profile|profil|syntax|document_type|format)/.test(path)) return 'PROFILE'
  if (/^(statut|code_statut|compliance_status|processing_status|validation_level|xsd_status)/.test(path)) return 'STATUS'
  if (/^(erreurs|nb_erreurs|portee_validation)/.test(path)) return 'ERROR'
  return 'METADATA'
}

export const demoApi: EdiApi = {
  async health(): Promise<Health> {
    await wait(120)
    const { caps } = demo.get()
    return {
      status: 'ok',
      version: '1.0.0',
      database: 'ok',
      model: caps.ai ? 'ok' : 'disabled',
      checks: {
        ...(caps.ai ? { ai: { model: 'ok', reason: null, model_version: 'edi-random-forest-v6', method: 'random_forest', feature_stats: 'ok', shap: caps.aiExplanations ? 'ok' : 'disabled' } } : {}),
        corrections: { enabled: caps.corrections, apply_enabled: caps.correctionsApply, bulk_enabled: caps.correctionsBulk },
        ocr: 'not_provided',
      },
    }
  },

  async session(): Promise<SessionState> {
    const s = demo.get()
    if (s.mode === 'local') return { mode: 'local', session_required: false, session: null }
    if (s.session.phase !== 'active') return { mode: 'public', session_required: true, session: null }
    const created = new Date(s.session.createdAt)
    const last = new Date(s.session.lastActivity)
    return {
      mode: 'public',
      session_required: true,
      session: {
        created_at: created.toISOString(),
        idle_expires_at: new Date(last.getTime() + 30 * 60e3).toISOString(),
        absolute_expires_at: new Date(created.getTime() + 8 * 3600e3).toISOString(),
      },
    }
  },

  async startSession() {
    await wait(250)
    demo.set({ session: { phase: 'active', createdAt: DEMO_NOW, lastActivity: DEMO_NOW }, entries: [], dismissed: {} })
    return demoApi.session()
  },

  async renewSession() {
    await wait(200)
    demo.set((s) => ({ session: { ...s.session, lastActivity: DEMO_NOW } }))
    return demoApi.session()
  },

  async endSession() {
    await wait(200)
    demo.set((s) => ({ session: { ...s.session, phase: 'ended' } }))
  },

  async validate(file, target: ProfileId | null, scenario = 'peppol-conforme-revue') {
    guard(true)
    const s = demo.get()
    if (s.fault === 'quota')
      throw new ApiError(429, 'SESSION_QUOTA_EXCEEDED', 'Le nombre maximal de validations conservées pour cette session est atteint.', corr())
    const limit = s.mode === 'public' ? 10 * 1024 * 1024 : 120 * 1024 * 1024
    if (s.fault === 'too-large' || file.size > limit)
      throw new ApiError(413, 'FILE_TOO_LARGE', 'Le fichier dépasse la taille maximale acceptée.', corr())
    await wait(400)
    let key = scenario
    // AIFE n'est jamais reconnu sans cible explicite : sans choix, le document est contrôlé comme EN 16931 et échoue.
    if (scenario === 'aife-conforme' && target !== 'AIFE_BASE_UBL_INVOICE') key = 'structure-ordre'
    const meta = scenarioMeta(scenario)
    const number = `FAC-2026-${String(432 + s.entries.length).padStart(4, '0')}`
    const e = makeEntry(key, key === 'profil-inconnu' ? 'INCONNU' : number, DEMO_NOW, s.caps, 'ORIGINAL', null, file.name || meta.file)
    e.fileSize = file.size
    demo.set((st) => ({ entries: [e, ...st.entries], session: { ...st.session, lastActivity: DEMO_NOW } }))
    return { result_type: 'EDI_REPORT', report_id: e.summary.report_id, correlation_id: corr(), edi_report: e.report }
  },

  async report(id) {
    guard()
    await wait(150)
    return entry(id).report
  },

  async invoices({ page, size }) {
    guard()
    await wait(180)
    const items = demo.get().entries.map((e) => e.summary)
    const total = items.length
    return { items: items.slice((page - 1) * size, page * size), page, size, total, pages: Math.max(1, Math.ceil(total / size)) }
  },

  async compare(leftId, rightId) {
    guard()
    await wait(200)
    const [a, b] = [entry(leftId).report, entry(rightId).report]
    const fa = new Map<string, unknown>()
    const fb = new Map<string, unknown>()
    flatten('', a, fa)
    flatten('', b, fb)
    const keys = [...new Set([...fa.keys(), ...fb.keys()])].filter((k) => k !== 'date_validation')
    const differences = keys
      .filter((k) => JSON.stringify(fa.get(k)) !== JSON.stringify(fb.get(k)))
      .map((path) => ({ path, left_value: fa.get(path) ?? null, right_value: fb.get(path) ?? null, category: category(path) }))
    const by = { PROFILE: 0, STATUS: 0, ERROR: 0, AMOUNT: 0, TAX: 0, AI: 0, METADATA: 0 }
    differences.forEach((d) => (by[d.category] += 1))
    const result: Comparison = { left_report_id: leftId, right_report_id: rightId, equal: differences.length === 0, differences, summary: { total: differences.length, by_category: by, excluded_volatile_paths: ['date_validation', '_filepath'] } }
    return result
  },

  async corrections(reportId): Promise<CorrectionsState> {
    guard()
    await wait(150)
    const e = entry(reportId)
    const { caps } = demo.get()
    if (!caps.corrections) throw new ApiError(403, 'CORRECTION_DISABLED', "La correction assistée n'est pas activée.", corr())
    const runs = demo
      .get()
      .entries.filter((x) => x.summary.parent_validation_id === e.summary.validation_id)
      .map((x) => ({ run_id: x.report.correction_run_id ?? 'run', revalidation_status: 'REVALIDATED', report_id: x.summary.report_id }))
    return {
      report_id: reportId,
      source_sha256: e.report.original_sha256 ?? null,
      capability: { enabled: caps.corrections, apply_enabled: caps.correctionsApply, bulk_enabled: caps.correctionsBulk },
      corrections_proposees: e.report.corrections_proposees ?? [],
      runs,
    }
  },

  async applyCorrections(reportId, body: ApplyRequest): Promise<ApplyResponse> {
    guard(true)
    const s = demo.get()
    const e = entry(reportId)
    if (!s.caps.correctionsApply) throw new ApiError(403, 'CORRECTION_APPLY_DISABLED', "L'application des corrections n'est pas activée.", corr())
    if (body.apply_all_safe && !s.caps.correctionsBulk) throw new ApiError(403, 'CORRECTION_BULK_DISABLED', "L'application groupée n'est pas activée.", corr())
    if (body.source_sha256 !== e.report.original_sha256) throw new ApiError(409, 'SOURCE_CHANGED', 'Le document source ne correspond plus aux propositions.', corr())
    const proposals = e.report.corrections_proposees ?? []
    const ids = body.apply_all_safe ? proposals.filter((p) => p.auto_applicable && !p.destructive).map((p) => p.id) : body.correction_ids
    const chosen = proposals.filter((p) => ids.includes(p.id))
    if (!chosen.length) throw new ApiError(409, 'NO_PROPOSAL', 'Aucune proposition de correction applicable.', corr())
    if (chosen.some((p) => !p.auto_applicable))
      throw new ApiError(409, 'MANUAL_REVIEW_REQUIRED', 'Cette proposition demande une correction manuelle : elle ne peut pas être appliquée automatiquement.', corr())
    if (chosen.some((p) => p.destructive) && !body.confirm_destructive)
      throw new ApiError(422, 'DESTRUCTIVE_CONFIRMATION_REQUIRED', 'Une suppression exige une confirmation explicite.', corr())
    const children = s.entries.filter((x) => x.summary.parent_validation_id === e.summary.validation_id)
    if (children.some((c) => (c.report.corrections_appliquees ?? []).some((a) => ids.includes(a.id))))
      throw new ApiError(409, 'CORRECTION_ALREADY_APPLIED', 'Cette correction a déjà été appliquée à ce document.', corr())
    await wait(900)
    const scenario = e.scenario
    const report: CanonicalReport = revalidatedReport(scenario, ids, { factureId: e.report.facture_id ?? 'INCONNU', date: DEMO_NOW, caps: s.caps }, e.report)
    const runId = `run-${newId().replace(/-/g, '').slice(0, 20)}`
    report.correction_run_id = runId
    const child = makeEntry(scenario === 'structure-ordre' && ids.includes(PROPOSALS.P_MOVE.id) ? 'structure-ordre-corrige' : scenario, e.report.facture_id ?? 'INCONNU', DEMO_NOW, s.caps, 'CORRECTION', e.summary.validation_id, e.fileName.replace('.xml', '.corrige.xml'))
    child.report = report
    child.frozen = true
    child.summary = { ...child.summary, compliance_status: report.compliance_status, statut: report.statut, code_statut: report.code_statut, processing_status: report.processing_status }
    demo.set((st) => ({ entries: [child, ...st.entries] }))
    return {
      run_id: runId,
      revalidation_status: 'REVALIDATED',
      report_id: child.summary.report_id,
      fichier_corrige: `${runId}.corrige.xml`,
      corrected_sha256: report.corrected_sha256 ?? '',
      corrections_appliquees: report.corrections_appliquees ?? [],
    }
  },

  async download(kind, id) {
    guard()
    await wait(150)
    if (kind === 'json') {
      const r = entry(id).report
      return { filename: `rapport_${id}.json`, blob: new Blob([JSON.stringify(r, null, 2)], { type: 'application/json' }) }
    }
    if (kind === 'xml') {
      const text = `<?xml version="1.0" encoding="UTF-8"?>\n<!-- Prototype EDI Validator : fichier de démonstration, ce n'est pas une facture. -->\n<Demonstration run="${id}"/>\n`
      return { filename: `${id}.corrige.xml`, blob: new Blob([text], { type: 'application/xml' }) }
    }
    const text = 'Prototype EDI Validator : le rapport PDF réel est produit par le service (R22). Fichier de démonstration.\n'
    return { filename: `rapport_${id}.txt`, blob: new Blob([text], { type: 'text/plain' }) }
  },
}
