import clsx from 'clsx'
import { ArrowRight, CircleCheck, CircleDot, CirclePlus } from 'lucide-react'
import type { ReactNode } from 'react'
import type { CanonicalReport, ReportError } from '@/api/contracts'
import { ComplianceBadge } from '@/components/status/Status'
import { Badge } from '@/components/ui/core'
import { money, num } from '@/lib/format'
import { profileShort } from '@/lib/labels'

/**
 * Comparaison avant / après en langage courant. Chaque valeur recopie l'un des deux rapports du service ;
 * l'interface se contente de rapprocher les erreurs identiques (même référence, même emplacement).
 */

const key = (e: ReportError) => `${e.code}|${e.balise_xml ?? e.chemin ?? ''}|${e.message}`
const docName = (r: CanonicalReport) => (r.facture_id && r.facture_id !== 'INCONNU' ? r.facture_id : 'Numéro non lu')
const structure = (r: CanonicalReport) => (r.xsd_status === 'PASSED' ? 'Correcte' : r.xsd_status === 'FAILED' ? 'À corriger' : 'Non vérifiée')
const amounts = (r: CanonicalReport) => {
  const ai = r.analyse_ia
  if (!ai) return 'Non analysés'
  if (!ai.disponible) return 'Non analysés'
  return ai.alerte || ai.severite_finale === 'REVIEW' ? 'À faire vérifier' : 'Habituels'
}

type Status = 'fixed' | 'remaining' | 'new'
const STATUS: Record<Status, { label: string; icon: ReactNode; cls: string }> = {
  fixed: { label: 'Corrigée', icon: <CircleCheck className="size-4" aria-hidden />, cls: 'text-ok-ink' },
  remaining: { label: 'Restante', icon: <CircleDot className="size-4" aria-hidden />, cls: 'text-err-ink' },
  new: { label: 'Nouvelle', icon: <CirclePlus className="size-4" aria-hidden />, cls: 'text-warn-ink' },
}

export function Result({ a, b, relation }: { a: CanonicalReport; b: CanonicalReport; relation: boolean }) {
  const before = new Map(a.erreurs.map((e) => [key(e), e]))
  const after = new Map(b.erreurs.map((e) => [key(e), e]))
  const rows: { e: ReportError; s: Status }[] = [
    ...a.erreurs.filter((e) => !after.has(key(e))).map((e) => ({ e, s: 'fixed' as const })),
    ...b.erreurs.filter((e) => before.has(key(e))).map((e) => ({ e, s: 'remaining' as const })),
    ...b.erreurs.filter((e) => !before.has(key(e))).map((e) => ({ e, s: 'new' as const })),
  ]
  const count = (s: Status) => rows.filter((r) => r.s === s).length
  const fa = a.analyse_ia?.features
  const fb = b.analyse_ia?.features

  return (
    <div className="space-y-6">
      <div className="grid gap-4 rounded-lg border border-line bg-surface p-5 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] sm:items-center">
        <Side tag="Avant" r={a} />
        <ArrowRight className="mx-auto hidden size-5 text-muted sm:block" aria-hidden />
        <Side tag="Après" r={b} />
      </div>

      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Count n={count('fixed')} s="fixed" />
        <Count n={count('remaining')} s="remaining" />
        <Count n={count('new')} s="new" />
        {relation && (
          <Badge size="sm" tone="primary">
            Version corrigée de l’original
          </Badge>
        )}
      </div>

      <div className="panel overflow-hidden">
        <table className="w-full table-fixed text-sm">
          <caption className="sr-only">Comparaison du document avant et après correction</caption>
          <colgroup>
            <col className="w-[34%] max-sm:w-[30%]" />
            <col />
            <col />
          </colgroup>
          <thead className="bg-surface-2">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-semibold text-muted">Élément</th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-muted">Avant</th>
              <th className="px-4 py-3 text-left text-xs font-semibold text-muted">Après</th>
            </tr>
          </thead>
          <tbody>
            <Row label="Résultat" a={<ComplianceBadge status={a.compliance_status} size="sm" />} b={<ComplianceBadge status={b.compliance_status} size="sm" />} diff={a.compliance_status !== b.compliance_status} />
            <Row label="Erreurs" a={String(a.nb_erreurs)} b={String(b.nb_erreurs)} />
            <Row label="Structure du fichier" a={structure(a)} b={structure(b)} />
            <Row label="Format reconnu" a={profileShort(a.profile_id)} b={profileShort(b.profile_id)} />
            {(fa || fb) && (
              <>
                <Row label="Total hors TVA" a={fa ? money(fa.total_ht) : '—'} b={fb ? money(fb.total_ht) : '—'} />
                <Row label="Total de TVA" a={fa ? money(fa.total_tva) : '—'} b={fb ? money(fb.total_tva) : '—'} />
                <Row label="Taux de TVA principal" a={fa ? `${num(Number(fa.taux_tva))} %` : '—'} b={fb ? `${num(Number(fb.taux_tva))} %` : '—'} />
                <Row label="Nombre de lignes" a={fa ? String(fa.nb_lignes) : '—'} b={fb ? String(fb.nb_lignes) : '—'} />
              </>
            )}
            <Row label="Avis sur les montants" a={amounts(a)} b={amounts(b)} />
          </tbody>
        </table>
      </div>

      <section aria-labelledby="cmp-errors" className="panel overflow-hidden">
        <h4 id="cmp-errors" className="border-b border-line px-4 py-3 text-sm font-semibold">
          Les erreurs, une par une
        </h4>
        {rows.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted">Aucune erreur dans les deux versions.</p>
        ) : (
          <ul className="divide-y divide-line">
            {rows.map(({ e, s }, i) => (
              <li key={i} className="grid gap-x-4 gap-y-1 px-4 py-3 sm:grid-cols-[7rem_minmax(0,1fr)]">
                <span className={clsx('flex items-center gap-1.5 text-sm font-semibold', STATUS[s].cls)}>
                  {STATUS[s].icon}
                  {STATUS[s].label}
                </span>
                <span className={clsx('text-sm', s === 'fixed' ? 'text-ink-2 line-through decoration-line-strong' : 'text-ink')}>{e.message}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function Side({ tag, r }: { tag: string; r: CanonicalReport }) {
  return (
    <div className="min-w-0">
      <p className="text-xs font-medium text-muted">{tag}</p>
      <p className="mt-0.5 truncate font-mono text-sm font-medium">{docName(r)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <ComplianceBadge status={r.compliance_status} size="sm" />
        <span className="num text-sm text-ink-2">
          {r.nb_erreurs} erreur{r.nb_erreurs > 1 ? 's' : ''}
        </span>
      </div>
    </div>
  )
}

function Count({ n, s }: { n: number; s: Status }) {
  const label = { fixed: 'corrigée', remaining: 'restante', new: 'nouvelle' }[s]
  return (
    <span className={clsx('inline-flex items-center gap-1.5 rounded-sm border border-line bg-surface px-2 py-1 font-medium', STATUS[s].cls)}>
      {STATUS[s].icon}
      <span className="num">{n}</span> {label}
      {n > 1 ? 's' : ''}
    </span>
  )
}

function Row({ label, a, b, diff }: { label: ReactNode; a: ReactNode; b: ReactNode; diff?: boolean }) {
  const different = diff ?? (typeof a === 'string' && typeof b === 'string' ? a !== b : false)
  return (
    <tr className={clsx('border-t border-line align-top', different && 'bg-primary-soft/40')}>
      <td className="px-4 py-2.5 text-ink-2">
        <span className="[overflow-wrap:anywhere]">{label}</span>
        {different && <span className="ml-2 inline-block text-xs font-semibold text-primary-ink">modifié</span>}
      </td>
      <td className="num px-4 py-2.5 font-semibold [overflow-wrap:anywhere]">{a}</td>
      <td className="num px-4 py-2.5 font-semibold [overflow-wrap:anywhere]">{b}</td>
    </tr>
  )
}
