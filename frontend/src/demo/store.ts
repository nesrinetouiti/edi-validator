/**
 * État de la simulation (mémoire seulement, rien n'est écrit dans le navigateur) : mode du service, session,
 * capacités configurées côté serveur, incidents simulés et historique de démonstration.
 * Il disparaît avec l'onglet. Seule la préférence de thème est conservée (localStorage, voir theme.ts).
 */
import { useSyncExternalStore } from 'react'
import type { CanonicalReport, InvoiceSummary } from '@/api/contracts'
import { buildReport, scenarioMeta, type Capabilities } from './scenarios'

export type Mode = 'local' | 'public'
export type SessionPhase = 'active' | 'expired' | 'ended'
export type Fault = 'none' | 'busy' | 'rate' | 'quota' | 'network' | 'too-large'

export interface Entry {
  summary: InvoiceSummary
  report: CanonicalReport
  scenario: string
  fileName: string
  fileSize: number
  /** Rapport issu d'une revalidation simulée : conservé tel quel quand les capacités changent. */
  frozen?: boolean
}

export interface DemoState {
  mode: Mode
  session: { phase: SessionPhase; createdAt: string; lastActivity: string }
  caps: Capabilities
  fault: Fault
  entries: Entry[]
  dismissed: Record<string, true>
}

/** Horloge figée de la démonstration : les durées et les dates restent cohérentes d'une capture à l'autre. */
export const DEMO_NOW = '2026-11-23T10:12:00'

export const FULL_CAPS: Capabilities = { xsdAdvanced: true, corrections: true, correctionsApply: true, correctionsBulk: true, ai: true, aiExplanations: true }

const SEED: [string, string, string, string?][] = [
  ['2026-11-17T09:12:00', 'cii-conforme', 'FAC-2026-0391'],
  ['2026-11-17T14:40:00', 'en16931-non-conforme', 'FAC-2026-0394'],
  ['2026-11-18T10:05:00', 'avoir-en16931-conforme', 'AV-2026-0057'],
  ['2026-11-18T16:22:00', 'peppol-conforme-revue', 'FAC-2026-0402'],
  ['2026-11-19T11:31:00', 'profil-inconnu', 'INCONNU'],
  ['2026-11-19T15:03:00', 'aife-conforme', 'FAC-2026-0405'],
  ['2026-11-20T09:48:00', 'structure-ordre', 'FAC-2026-0411'],
  ['2026-11-20T09:51:00', 'structure-ordre-corrige', 'FAC-2026-0411', 'CORRECTION'],
  ['2026-11-21T13:17:00', 'peppol-avoir-priorite', 'AV-2026-0061'],
  ['2026-11-21T17:02:00', 'ubl-2-0', 'FAC-2026-0417'],
  ['2026-11-22T10:26:00', 'en16931-non-conforme', 'FAC-2026-0420'],
  ['2026-11-22T14:55:00', 'cii-conforme', 'FAC-2026-0423'],
  ['2026-11-23T08:41:00', 'structure-multiple', 'FAC-2026-0428'],
  ['2026-11-23T09:30:00', 'peppol-conforme-revue', 'FAC-2026-0431'],
]

let counter = 0
export function newId(prefix = ''): string {
  counter += 1
  const hex = (counter * 2654435761 + 0x5f3a).toString(16).padStart(8, '0').slice(-8)
  return `${prefix}${hex}-${(4096 + counter).toString(16)}-4d2a-9c1e-${(counter * 7919).toString(16).padStart(12, '0').slice(-12)}`
}

export function makeEntry(scenario: string, factureId: string, date: string, caps: Capabilities, relation = 'ORIGINAL', parent: string | null = null, fileName?: string): Entry {
  const report = buildReport(scenario, { factureId, date, caps })
  const id = newId()
  const meta = scenarioMeta(scenario.replace('-corrige', ''))
  return {
    scenario,
    fileName: fileName ?? (relation === 'CORRECTION' ? meta.file.replace('.xml', '.corrige.xml') : meta.file),
    fileSize: 8000 + ((counter * 1337) % 21000),
    report,
    summary: {
      report_id: id,
      validation_id: newId('v'),
      facture_id: report.facture_id,
      date: date + 'Z',
      profile_id: report.profile_id,
      document_type: report.document_type,
      processing_status: report.processing_status,
      compliance_status: report.compliance_status,
      statut: report.statut,
      code_statut: report.code_statut,
      relation,
      parent_validation_id: parent,
    },
  }
}

function seedEntries(caps: Capabilities): Entry[] {
  const out: Entry[] = []
  for (const [date, scenario, facture, relation] of SEED) {
    const parent = relation === 'CORRECTION' ? out[out.length - 1].summary.validation_id : null
    out.push(makeEntry(scenario, facture, date, caps, relation ?? 'ORIGINAL', parent))
  }
  return out.reverse()
}

let state: DemoState = {
  mode: 'public',
  session: { phase: 'active', createdAt: '2026-11-23T08:30:00', lastActivity: DEMO_NOW },
  caps: FULL_CAPS,
  fault: 'none',
  entries: seedEntries(FULL_CAPS),
  dismissed: {},
}

const listeners = new Set<() => void>()
export const demo = {
  get: () => state,
  set(patch: Partial<DemoState> | ((s: DemoState) => Partial<DemoState>)) {
    state = { ...state, ...(typeof patch === 'function' ? patch(state) : patch) }
    listeners.forEach((l) => l())
  },
  subscribe(l: () => void) {
    listeners.add(l)
    return () => listeners.delete(l)
  },
  /** Les capacités changent la forme des rapports : on reconstruit les rapports de démonstration. */
  setCaps(caps: Capabilities) {
    demo.set((s) => ({
      caps,
      entries: s.entries.map((e) => ({ ...e, report: { ...rebuild(e, caps) } })),
    }))
  },
  resetHistory(empty: boolean) {
    demo.set((s) => ({ entries: empty ? [] : seedEntries(s.caps), dismissed: {} }))
  },
}

function rebuild(e: Entry, caps: Capabilities): CanonicalReport {
  if (e.frozen) return e.report
  return buildReport(e.scenario, { factureId: e.report.facture_id ?? 'INCONNU', date: e.report.date_validation, caps })
}

export function useDemo<T>(select: (s: DemoState) => T): T {
  return useSyncExternalStore(demo.subscribe, () => select(state))
}
