import clsx from 'clsx'
import { ChevronLeft, ChevronRight, Columns2, CornerDownRight, Search, X } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { EmptyState, ErrorState } from '@/components/feedback/States'
import { ComplianceBadge, ControlTrace, PriorityBadge } from '@/components/status/Status'
import { Button, Skeleton } from '@/components/ui/core'
import { OffContract } from '@/components/ui/overlays'
import { useDemo } from '@/demo/store'
import { dateTime } from '@/lib/format'
import { PROFILES, profileShort } from '@/lib/labels'
import { saveDownload, useInvoices } from '@/lib/queries'

const SIZE = 8

export default function History() {
  const nav = useNavigate()
  const q = useInvoices(1, 200)
  const entries = useDemo((s) => s.entries)
  const [search, setSearch] = useState('')
  const [profile, setProfile] = useState('')
  const [docType, setDocType] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [picked, setPicked] = useState<string[]>([])

  const rows = useMemo(() => {
    const items = q.data?.items ?? []
    return items.filter(
      (i) =>
        (!profile || i.profile_id === profile) &&
        (!docType || i.document_type === docType) &&
        (!status || i.compliance_status === status) &&
        (!search || (i.facture_id ?? '').toLowerCase().includes(search.toLowerCase())),
    )
  }, [q.data, profile, docType, status, search])
  const pages = Math.max(1, Math.ceil(rows.length / SIZE))
  const shown = rows.slice((page - 1) * SIZE, page * SIZE)
  const report = (id: string) => entries.find((e) => e.summary.report_id === id)?.report
  const filtered = !!(search || profile || docType || status)
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length === 2 ? [p[1], id] : [...p, id]))
  const reset = () => {
    setSearch('')
    setProfile('')
    setDocType('')
    setStatus('')
    setPage(1)
  }
  const dl = async (kind: 'json' | 'pdf', id: string) => {
    const f = await saveDownload(kind, id)
    toast.success(`Téléchargement : ${f}`, { description: 'Fichier de démonstration.' })
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-extrabold tracking-[-0.025em]">Historique</h2>
          <p className="mt-1 max-w-prose text-ink-2">Les validations de cette session, visibles uniquement depuis ce navigateur. Sélectionnez-en deux pour les comparer.</p>
        </div>
        <Button variant="primary" icon={<Columns2 className="size-4" aria-hidden />} disabled={picked.length !== 2} onClick={() => nav(`/comparer?gauche=${picked[0]}&droite=${picked[1]}`)}>
          Comparer la sélection ({picked.length}/2)
        </Button>
      </header>

      {/* Filtres */}
      <div className="panel flex flex-wrap items-end gap-3 p-4">
        <label className="min-w-[14rem] flex-1">
          <span className="mb-1 flex items-center gap-2 text-xs font-semibold text-ink-2">
            Numéro de document <OffContract>GET /invoices ne propose pas de recherche textuelle : ce filtre ne porte que sur les éléments déjà chargés. Profil, type et conformité sont des filtres du service.</OffContract>
          </span>
          <span className="relative block">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input className="field pl-9" value={search} placeholder="Ex. FAC-2026-0420" onChange={(e) => { setSearch(e.target.value); setPage(1) }} />
          </span>
        </label>
        <Select label="Profil" value={profile} onChange={(v) => { setProfile(v); setPage(1) }} options={[['', 'Tous les profils'], ...PROFILES.map((p) => [p.id, p.short] as [string, string])]} />
        <Select label="Type" value={docType} onChange={(v) => { setDocType(v); setPage(1) }} options={[['', 'Tous'], ['Invoice', 'Factures'], ['CreditNote', 'Avoirs']]} />
        <Select label="Conformité" value={status} onChange={(v) => { setStatus(v); setPage(1) }} options={[['', 'Tous les statuts'], ['COMPLIANT', 'Conformes'], ['NON_COMPLIANT', 'Non conformes'], ['NOT_EVALUATED', 'Non évaluées']]} />
        {filtered && (
          <Button variant="ghost" icon={<X className="size-4" aria-hidden />} onClick={reset}>
            Effacer
          </Button>
        )}
      </div>

      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : q.isLoading ? (
        <Skeleton className="h-96" />
      ) : !q.data?.total ? (
        <EmptyState title="Aucune validation dans cette session" action={<Button variant="primary" onClick={() => nav('/valider')}>Valider un document</Button>}>
          L’historique se remplit à chaque validation. Il n’est pas partagé entre appareils et prend fin avec la session.
        </EmptyState>
      ) : !rows.length ? (
        <EmptyState title="Aucun résultat pour ces filtres" icon={<Search className="size-5" aria-hidden />} action={<Button onClick={reset}>Effacer les filtres</Button>}>
          Essayez un autre numéro ou élargissez les critères.
        </EmptyState>
      ) : (
        <>
          {/* Tableau (ordinateur) */}
          <div className="panel hidden overflow-hidden lg:block">
            <table className="w-full text-sm">
              <caption className="sr-only">Validations de la session</caption>
              <thead className="bg-surface-2 text-left text-xs text-muted">
                <tr>
                  <th className="w-12 px-4 py-3 font-semibold">
                    <span className="sr-only">Sélection pour comparaison</span>
                  </th>
                  <th className="px-2 py-3 font-semibold">Document</th>
                  <th className="px-2 py-3 font-semibold">Profil</th>
                  <th className="px-2 py-3 font-semibold">Contrôles</th>
                  <th className="px-2 py-3 font-semibold">Conformité</th>
                  <th className="px-2 py-3 font-semibold">
                    <span className="inline-flex items-center gap-1.5">
                      Priorité <OffContract>Non renvoyée par GET /invoices : lue dans chaque rapport de démonstration.</OffContract>
                    </span>
                  </th>
                  <th className="px-4 py-3 text-right font-semibold">Rapports</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shown.map((i) => {
                  const r = report(i.report_id)
                  const sel = picked.includes(i.report_id)
                  return (
                    <tr key={i.report_id} className={clsx('transition-colors', sel ? 'bg-teal-soft/50' : 'hover:bg-surface-2')}>
                      <td className="px-4 py-3">
                        <input type="checkbox" className="size-4 cursor-pointer accent-[var(--teal)]" checked={sel} onChange={() => toggle(i.report_id)} aria-label={`Sélectionner ${i.facture_id ?? 'ce document'} pour comparaison`} />
                      </td>
                      <td className="px-2 py-3">
                        <Link to={`/rapports/${i.report_id}`} className="whitespace-nowrap font-bold hover:underline">
                          {i.facture_id === 'INCONNU' ? 'Numéro non lu' : i.facture_id}
                        </Link>
                        <p className="num text-xs text-muted">
                          {dateTime(i.date)} · {i.document_type === 'CreditNote' ? 'Avoir' : i.document_type === 'Invoice' ? 'Facture' : 'Type inconnu'}
                        </p>
                        {i.relation === 'CORRECTION' && (
                          <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-semibold text-teal-ink dark:text-teal">
                            <CornerDownRight className="size-3" aria-hidden /> Version corrigée
                          </p>
                        )}
                      </td>
                      <td className="px-2 py-3 text-ink-2">{profileShort(i.profile_id)}</td>
                      <td className="px-2 py-3">{r && <ControlTrace report={r} compact />}</td>
                      <td className="px-2 py-3">
                        <ComplianceBadge status={i.compliance_status} size="sm" />
                      </td>
                      <td className="px-2 py-3">{r?.analyse_ia ? <PriorityBadge report={r} severity={r.analyse_ia.severite_finale} size="sm" /> : <span className="text-xs text-muted">—</span>}</td>
                      <td className="px-4 py-3 text-right">
                        <span className="inline-flex gap-1">
                          <Button size="sm" variant="ghost" onClick={() => dl('pdf', i.report_id)} aria-label={`Télécharger le rapport PDF de ${i.facture_id}`}>
                            PDF
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => dl('json', i.report_id)} aria-label={`Télécharger le JSON de ${i.facture_id}`}>
                            JSON
                          </Button>
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Cartes (mobile) */}
          <ul className="grid gap-2 md:grid-cols-2 lg:hidden">
            {shown.map((i) => {
              const r = report(i.report_id)
              const sel = picked.includes(i.report_id)
              return (
                <li key={i.report_id} className={clsx('panel p-4', sel && 'border-teal')}>
                  <div className="flex items-start gap-3">
                    <input type="checkbox" className="mt-1 size-5 cursor-pointer accent-[var(--teal)]" checked={sel} onChange={() => toggle(i.report_id)} aria-label={`Sélectionner ${i.facture_id ?? 'ce document'} pour comparaison`} />
                    <div className="min-w-0 flex-1">
                      <Link to={`/rapports/${i.report_id}`} className="font-bold">
                        {i.facture_id === 'INCONNU' ? 'Numéro non lu' : i.facture_id}
                      </Link>
                      <p className="num text-xs text-muted">
                        {dateTime(i.date)} · {profileShort(i.profile_id)}
                        {i.relation === 'CORRECTION' && ' · version corrigée'}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <ComplianceBadge status={i.compliance_status} size="sm" />
                        {r?.analyse_ia && <PriorityBadge report={r} severity={r.analyse_ia.severite_finale} size="sm" />}
                      </div>
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>

          <nav aria-label="Pagination" className="flex items-center justify-between gap-3">
            <p className="num text-sm text-muted">
              {(page - 1) * SIZE + 1}–{Math.min(page * SIZE, rows.length)} sur {rows.length}
            </p>
            <div className="flex gap-2">
              <Button size="sm" icon={<ChevronLeft className="size-4" aria-hidden />} disabled={page === 1} onClick={() => setPage(page - 1)}>
                Précédent
              </Button>
              <Button size="sm" iconRight={<ChevronRight className="size-4" aria-hidden />} disabled={page === pages} onClick={() => setPage(page + 1)}>
                Suivant
              </Button>
            </div>
          </nav>
        </>
      )}
    </div>
  )
}

function Select({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][] }) {
  return (
    <label className="w-full sm:w-auto">
      <span className="mb-1 block text-xs font-semibold text-ink-2">{label}</span>
      <select className="field min-w-[11rem] pr-8" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
    </label>
  )
}
