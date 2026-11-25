import { useSyncExternalStore } from 'react'
import type { CanonicalReport, ComplianceStatus } from '@/api/contracts'

/**
 * Historique des validations faites depuis ce navigateur, sans compte : gardé sur l'appareil seulement (localStorage).
 * Le service reste la seule autorité : on n'y range que l'identifiant du rapport, le nom du fichier, le résumé renvoyé
 * par le service et, s'il est raisonnable, le texte XML déposé (pour rouvrir l'éditeur sans redéposer le fichier).
 */

export interface HistorySummary {
  facture_id: string | null
  document_type: string | null
  profile_id: string | null
  compliance_status: ComplianceStatus | null
  nb_erreurs: number
  date: string
}

export interface HistoryEntry {
  id: string
  fileName: string
  relation: 'ORIGINAL' | 'CORRECTION'
  parentId: string | null
  at: string
  summary?: HistorySummary
  text?: string
  /** Le service ne trouve plus ce rapport (session terminée, données purgées). */
  gone?: boolean
}

const KEY = 'edi.history.v1'
const MAX = 30
const MAX_TEXT = 300_000

let cache: HistoryEntry[] | null = null
const listeners = new Set<() => void>()

function read(): HistoryEntry[] {
  if (cache) return cache
  try {
    const raw = localStorage.getItem(KEY)
    const parsed = raw ? (JSON.parse(raw) as unknown) : []
    cache = Array.isArray(parsed) ? (parsed as HistoryEntry[]).filter((e) => e && typeof e.id === 'string' && typeof e.fileName === 'string') : []
  } catch {
    cache = []
  }
  return cache
}

function write(next: HistoryEntry[]) {
  cache = next.slice(0, MAX)
  try {
    localStorage.setItem(KEY, JSON.stringify(cache))
  } catch {
    // Quota atteint : on garde la liste sans les textes XML.
    try {
      localStorage.setItem(KEY, JSON.stringify(cache.map((e) => ({ ...e, text: undefined }))))
    } catch {
      /* stockage indisponible : l'historique ne vit que pendant la visite */
    }
  }
  listeners.forEach((l) => l())
}

function subscribe(l: () => void) {
  listeners.add(l)
  const onStorage = (e: StorageEvent) => {
    if (e.key !== KEY) return
    cache = null
    l()
  }
  window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(l)
    window.removeEventListener('storage', onStorage)
  }
}

export const useHistory = () => useSyncExternalStore(subscribe, read, () => [])

export const summaryOf = (r: CanonicalReport): HistorySummary => ({
  facture_id: r.facture_id ?? null,
  document_type: r.document_type ?? null,
  profile_id: r.profile_id ?? null,
  compliance_status: r.compliance_status ?? null,
  nb_erreurs: r.erreurs.length,
  date: r.date_validation,
})

export const history = {
  add(e: Omit<HistoryEntry, 'at'> & { at?: string }) {
    const old = read().find((x) => x.id === e.id)
    const text = e.text && e.text.length <= MAX_TEXT ? e.text : old?.text
    write([{ ...old, ...e, text, at: e.at ?? old?.at ?? new Date().toISOString() }, ...read().filter((x) => x.id !== e.id)])
  },
  update(id: string, patch: Partial<HistoryEntry>) {
    if (!read().some((x) => x.id === id)) return
    write(read().map((x) => (x.id === id ? { ...x, ...patch } : x)))
  },
  remove(id: string) {
    write(read().filter((x) => x.id !== id))
  },
  clear() {
    write([])
  },
  get: (id: string) => read().find((x) => x.id === id),
  list: () => read(),
}
