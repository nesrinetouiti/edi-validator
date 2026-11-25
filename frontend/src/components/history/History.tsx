import { useQueries } from '@tanstack/react-query'
import { CornerDownRight, FileText, FolderOpen, History as HistoryIcon, Trash2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError } from '@/api/contracts'
import { api } from '@/api/provider'
import { ComplianceBadge } from '@/components/status/Status'
import { Badge, Button } from '@/components/ui/core'
import { dateTime } from '@/lib/format'
import { history, summaryOf, useHistory, type HistoryEntry } from '@/lib/history'
import { profileShort } from '@/lib/labels'

/** Originaux suivis de leurs versions corrigées ; une correction dont l'original a disparu reste à sa place. */
function ordered(entries: HistoryEntry[]) {
  const ids = new Set(entries.map((e) => e.id))
  const children = new Map<string, HistoryEntry[]>()
  for (const e of entries) if (e.parentId && ids.has(e.parentId)) children.set(e.parentId, [...(children.get(e.parentId) ?? []), e])
  const out: { e: HistoryEntry; child: boolean }[] = []
  const walk = (e: HistoryEntry, child: boolean) => {
    out.push({ e, child })
    for (const c of children.get(e.id) ?? []) walk(c, true)
  }
  for (const e of entries) if (!e.parentId || !ids.has(e.parentId)) walk(e, false)
  return out
}

export function HistoryList({ current, onOpen }: { current: string | null; onOpen: (e: HistoryEntry) => void }) {
  const entries = useHistory()
  const [confirm, setConfirm] = useState(false)

  // Résumé absent (version corrigée produite sans être affichée) : on le demande au service.
  const missing = entries.filter((e) => !e.summary && !e.gone)
  const queries = useQueries({ queries: missing.map((e) => ({ queryKey: ['report', e.id], queryFn: () => api.report(e.id), retry: false, staleTime: 60_000 })) })
  const states = queries.map((q, i) => `${missing[i]?.id}:${q.status}`).join('|')
  useEffect(() => {
    queries.forEach((q, i) => {
      const e = missing[i]
      if (!e) return
      if (q.data) history.update(e.id, { summary: summaryOf(q.data), gone: false })
      else if (q.error instanceof ApiError && q.error.status === 404) history.update(e.id, { gone: true })
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [states])

  if (!entries.length)
    return (
      <div className="panel-quiet flex items-center gap-3 px-5 py-5 text-sm text-ink-2">
        <HistoryIcon className="size-4 shrink-0 text-muted" aria-hidden />
        Aucune validation pour l’instant. Chaque document que vous validez sera ajouté ici.
      </div>
    )

  return (
    <div className="panel overflow-hidden">
      <ul className="divide-y divide-line" aria-label="Validations précédentes">
        {ordered(entries).map(({ e, child }) => {
          const s = e.summary
          const on = e.id === current
          return (
            <li key={e.id} className={`flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-5 ${on ? 'bg-primary-soft/40' : ''} ${child ? 'sm:pl-10' : ''}`}>
              <div className="flex min-w-0 flex-1 basis-64 items-start gap-2.5">
                {child ? <CornerDownRight className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden /> : <FileText className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />}
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold" title={e.fileName}>
                    {e.fileName}
                  </p>
                  <p className="mt-0.5 flex flex-wrap gap-x-2 text-xs text-muted">
                    {child && <span>Version corrigée</span>}
                    {s?.facture_id && s.facture_id !== 'INCONNU' && <span className="num">{s.facture_id}</span>}
                    {s && <span>{profileShort(s.profile_id)}</span>}
                    <span>{dateTime(s?.date ?? e.at)}</span>
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {e.gone ? (
                  <Badge size="sm">Rapport plus disponible</Badge>
                ) : s ? (
                  <>
                    <ComplianceBadge status={s.compliance_status} size="sm" />
                    {s.nb_erreurs > 0 && (
                      <span className="num text-xs text-ink-2">
                        {s.nb_erreurs} erreur{s.nb_erreurs > 1 ? 's' : ''}
                      </span>
                    )}
                  </>
                ) : (
                  <span className="text-xs text-muted">Chargement…</span>
                )}
              </div>
              <div className="flex items-center gap-1">
                {!e.gone && (
                  <Button size="sm" variant={on ? 'primary' : undefined} icon={<FolderOpen className="size-4" aria-hidden />} onClick={() => onOpen(e)}>
                    {on ? 'Affiché' : 'Ouvrir'}
                    <span className="sr-only"> {e.fileName}</span>
                  </Button>
                )}
                <button
                  type="button"
                  onClick={() => history.remove(e.id)}
                  className="grid size-8 cursor-pointer place-items-center rounded-md text-muted transition-colors duration-1 hover:bg-surface-2 hover:text-ink"
                  aria-label={`Retirer ${e.fileName} de l’historique`}
                  title="Retirer de l’historique"
                >
                  <X className="size-4" aria-hidden />
                </button>
              </div>
            </li>
          )
        })}
      </ul>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-surface-2 px-4 py-3 text-xs text-muted sm:px-5">
        <p>Gardé sur cet appareil uniquement, sans compte ni connexion. Les 30 derniers documents au plus.</p>
        {confirm ? (
          <span className="flex items-center gap-2">
            <span className="text-ink-2">Effacer tout l’historique de cet appareil ?</span>
            <Button size="sm" variant="danger" onClick={() => (history.clear(), setConfirm(false))}>
              Effacer
            </Button>
            <Button size="sm" onClick={() => setConfirm(false)}>
              Annuler
            </Button>
          </span>
        ) : (
          <Button size="sm" icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setConfirm(true)}>
            Effacer l’historique
          </Button>
        )}
      </div>
    </div>
  )
}
