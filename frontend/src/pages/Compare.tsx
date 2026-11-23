import clsx from 'clsx'
import { ArrowLeftRight, Columns2 } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { CanonicalReport } from '@/api/contracts'
import { EmptyState, ErrorState } from '@/components/feedback/States'
import { ComplianceBadge, PriorityBadge } from '@/components/status/Status'
import { Badge, Button, Code, Skeleton } from '@/components/ui/core'
import { useDemo } from '@/demo/store'
import { dateTime, money, num } from '@/lib/format'
import { LEVELS, profileShort } from '@/lib/labels'
import { useComparison, useInvoices, useReport } from '@/lib/queries'

const CATS: Record<string, string> = { PROFILE: 'Profil', STATUS: 'Statut', ERROR: 'Erreurs et règles', AMOUNT: 'Montants', TAX: 'TVA', AI: 'Analyse', METADATA: 'Métadonnées' }

export default function Compare() {
  const [params, setParams] = useSearchParams()
  const a = params.get('gauche')
  const b = params.get('droite')
  const list = useInvoices(1, 200)
  const ra = useReport(a ?? undefined)
  const rb = useReport(b ?? undefined)
  const cmp = useComparison(a, b)
  const entries = useDemo((s) => s.entries)
  const items = list.data?.items ?? []
  const set = (k: 'gauche' | 'droite', v: string) => {
    const p = new URLSearchParams(params)
    if (v) p.set(k, v)
    else p.delete(k)
    setParams(p, { replace: true })
  }
  const label = (id: string) => {
    const i = items.find((x) => x.report_id === id)
    return i ? `${i.facture_id === 'INCONNU' ? 'Numéro non lu' : i.facture_id} · ${dateTime(i.date)}` : id
  }

  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-extrabold tracking-[-0.025em]">Comparer des documents</h2>
        <p className="mt-1 max-w-prose text-ink-2">Deux rapports enregistrés, côte à côte. La comparaison lit les rapports existants : rien n’est revalidé.</p>
      </header>

      <div className="panel grid items-end gap-3 p-4 md:grid-cols-[1fr_auto_1fr]">
        <Picker label="Document A" value={a} onChange={(v) => set('gauche', v)} items={items.map((i) => ({ id: i.report_id, label: label(i.report_id) }))} exclude={b} />
        <Button
          variant="ghost"
          className="justify-self-center"
          icon={<ArrowLeftRight className="size-4" aria-hidden />}
          disabled={!a || !b}
          onClick={() => {
            const p = new URLSearchParams()
            if (b) p.set('gauche', b)
            if (a) p.set('droite', a)
            setParams(p, { replace: true })
          }}
        >
          Inverser
        </Button>
        <Picker label="Document B" value={b} onChange={(v) => set('droite', v)} items={items.map((i) => ({ id: i.report_id, label: label(i.report_id) }))} exclude={a} />
      </div>

      {list.isError ? (
        <ErrorState error={list.error} />
      ) : !a || !b ? (
        <EmptyState title="Choisissez deux documents" icon={<Columns2 className="size-5" aria-hidden />} action={<Link to="/historique" className="link text-sm font-semibold">Sélectionner depuis l’historique</Link>}>
          Par exemple une version originale et sa version corrigée, ou deux factures d’un même fournisseur.
        </EmptyState>
      ) : ra.isLoading || rb.isLoading ? (
        <Skeleton className="h-96" />
      ) : ra.isError || rb.isError ? (
        <ErrorState error={ra.error ?? rb.error} />
      ) : (
        <Result a={ra.data!} b={rb.data!} summary={cmp.data?.summary} relation={entries.find((e) => e.summary.report_id === b)?.summary.parent_validation_id === entries.find((e) => e.summary.report_id === a)?.summary.validation_id} />
      )}
    </div>
  )
}

function Picker({ label, value, onChange, items, exclude }: { label: string; value: string | null; onChange: (v: string) => void; items: { id: string; label: string }[]; exclude: string | null }) {
  return (
    <label className="block min-w-0">
      <span className="mb-1 block text-xs font-bold text-ink-2">{label}</span>
      <select className="field" value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choisir un rapport…</option>
        {items
          .filter((i) => i.id !== exclude)
          .map((i) => (
            <option key={i.id} value={i.id}>
              {i.label}
            </option>
          ))}
      </select>
    </label>
  )
}

export function Result({ a, b, summary, relation }: { a: CanonicalReport; b: CanonicalReport; summary?: { total: number; by_category: Record<string, number> }; relation: boolean }) {
  const fa = a.analyse_ia?.features
  const fb = b.analyse_ia?.features
  const rulesA = new Set(a.erreurs.map((e) => e.regle))
  const rulesB = new Set(b.erreurs.map((e) => e.regle))
  const all = [...new Set([...rulesA, ...rulesB])]
  const docName = (r: CanonicalReport) => (r.facture_id && r.facture_id !== 'INCONNU' ? r.facture_id : 'Numéro non lu')
  return (
    <div className="space-y-6">
      {summary && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-semibold">{summary.total === 0 ? 'Rapports identiques' : `${summary.total} différences relevées par le service`}</span>
          {Object.entries(summary.by_category)
            .filter(([, n]) => n > 0)
            .map(([k, n]) => (
              <Badge key={k} size="sm">
                {CATS[k]} · {n}
              </Badge>
            ))}
          {relation && <Badge size="sm" tone="teal">B est la version corrigée de A</Badge>}
        </div>
      )}

      <Table head={[docName(a), docName(b)]}>
        <Group title="Identité et profil" />
        <Row label="Type" a={a.document_type === 'CreditNote' ? 'Avoir' : a.document_type === 'Invoice' ? 'Facture' : 'Inconnu'} b={b.document_type === 'CreditNote' ? 'Avoir' : b.document_type === 'Invoice' ? 'Facture' : 'Inconnu'} />
        <Row label="Profil appliqué" a={profileShort(a.profile_id)} b={profileShort(b.profile_id)} />
        <Row label="Format" a={a.format_detecte ?? '—'} b={b.format_detecte ?? '—'} />
        <Row label="Validé le" a={dateTime(a.date_validation)} b={dateTime(b.date_validation)} noDiff />

        <Group title="Résultat des contrôles" />
        <Row label="Conformité" a={<ComplianceBadge status={a.compliance_status} size="sm" />} b={<ComplianceBadge status={b.compliance_status} size="sm" />} diff={a.compliance_status !== b.compliance_status} />
        <Row label="Structure XSD" a={xsd(a)} b={xsd(b)} />
        <Row label="Niveau atteint" a={a.validation_level ? LEVELS[a.validation_level] : '—'} b={b.validation_level ? LEVELS[b.validation_level] : '—'} />
        <Row label="Règles évaluées" a={a.portee_validation ? String(a.portee_validation.regles_evaluees) : '—'} b={b.portee_validation ? String(b.portee_validation.regles_evaluees) : '—'} />
        <Row label="Problèmes relevés" a={String(a.nb_erreurs)} b={String(b.nb_erreurs)} />

        <Group title="Montants et TVA" note="Valeurs lues par l’analyse des anomalies : le rapport ne les transmet pas sans elle." />
        {fa || fb ? (
          <>
            <Row label="Total hors TVA" a={fa ? money(fa.total_ht) : 'Non disponible'} b={fb ? money(fb.total_ht) : 'Non disponible'} />
            <Row label="Total de TVA" a={fa ? money(fa.total_tva) : 'Non disponible'} b={fb ? money(fb.total_tva) : 'Non disponible'} />
            <Row label="Taux dominant" a={fa ? `${num(Number(fa.taux_tva))} %` : 'Non disponible'} b={fb ? `${num(Number(fb.taux_tva))} %` : 'Non disponible'} />
            <Row label="Lignes" a={fa ? String(fa.nb_lignes) : 'Non disponible'} b={fb ? String(fb.nb_lignes) : 'Non disponible'} />
          </>
        ) : (
          <tr>
            <td colSpan={3} className="px-4 py-3 text-sm text-muted">
              Non comparables : aucun des deux rapports ne contient de montants extraits.
            </td>
          </tr>
        )}

        <Group title="Règles et problèmes" />
        {all.length ? (
          all.map((rule) => <Row key={rule} label={<Code>{rule}</Code>} a={rulesA.has(rule) ? 'Relevé' : '—'} b={rulesB.has(rule) ? 'Relevé' : '—'} />)
        ) : (
          <tr>
            <td colSpan={3} className="px-4 py-3 text-sm text-muted">
              Aucun problème relevé dans les deux rapports.
            </td>
          </tr>
        )}

        <Group title="Analyse des anomalies" />
        <Row label="Priorité d’examen" a={a.analyse_ia ? <PriorityBadge report={a} severity={a.analyse_ia.severite_finale} size="sm" /> : 'Désactivée'} b={b.analyse_ia ? <PriorityBadge report={b} severity={b.analyse_ia.severite_finale} size="sm" /> : 'Désactivée'} diff={a.analyse_ia?.severite_finale !== b.analyse_ia?.severite_finale} />
        <Row label="Signal du modèle" a={signal(a)} b={signal(b)} />
      </Table>
    </div>
  )
}

const xsd = (r: CanonicalReport) => (r.xsd_status === 'PASSED' ? 'Conforme au schéma' : r.xsd_status === 'FAILED' ? 'En échec' : 'Non exécutée')
const signal = (r: CanonicalReport) => (!r.analyse_ia ? 'Désactivée' : !r.analyse_ia.disponible ? 'Indisponible' : r.analyse_ia.alerte ? 'Ressemble aux anomalies apprises' : 'Aucun signal')

function Table({ head, children }: { head: [string, string]; children: ReactNode }) {
  return (
    <div className="panel overflow-hidden">
      <table className="w-full table-fixed text-sm">
        <caption className="sr-only">Comparaison de deux rapports</caption>
        <colgroup>
          <col className="w-[34%] max-sm:w-[30%]" />
          <col />
          <col />
        </colgroup>
        <thead className="bg-surface-2">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold text-muted">Élément</th>
            {head.map((h, i) => (
              <th key={i} className="px-4 py-3 text-left">
                <span className="mr-2 inline-grid size-5 place-items-center rounded-full bg-night text-2xs font-bold text-night-ink">{i ? 'B' : 'A'}</span>
                <span className="font-bold">{h}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

function Group({ title, note }: { title: string; note?: string }) {
  return (
    <tr className="border-t border-line bg-surface-2/60">
      <th colSpan={3} className="px-4 pb-2 pt-4 text-left">
        <span className="text-sm font-bold">{title}</span>
        {note && <span className="ml-2 text-xs font-normal text-muted">{note}</span>}
      </th>
    </tr>
  )
}

function Row({ label, a, b, diff, noDiff }: { label: ReactNode; a: ReactNode; b: ReactNode; diff?: boolean; noDiff?: boolean }) {
  const different = noDiff ? false : (diff ?? (typeof a === 'string' && typeof b === 'string' ? a !== b : false))
  return (
    <tr className={clsx('border-t border-line align-top', different && 'bg-warn-soft/40')}>
      <td className="px-4 py-2.5 text-ink-2">
        <span className="[overflow-wrap:anywhere]">{label}</span>
        {different && <span className="ml-2 inline-block text-2xs font-bold uppercase tracking-wide text-warn-ink">différent</span>}
      </td>
      <td className="num px-4 py-2.5 font-semibold [overflow-wrap:anywhere]">{a}</td>
      <td className="num px-4 py-2.5 font-semibold [overflow-wrap:anywhere]">{b}</td>
    </tr>
  )
}
