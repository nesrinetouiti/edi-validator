import { ArrowRight, FileUp, History } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ActivityChart } from '@/components/charts/ActivityChart'
import { EmptyState, ErrorState } from '@/components/feedback/States'
import { ComplianceBadge, ControlTrace, PriorityBadge, SignalBars } from '@/components/status/Status'
import { Button, Skeleton } from '@/components/ui/core'
import { OffContract } from '@/components/ui/overlays'
import type { Severity } from '@/api/contracts'
import { DEMO_NOW, useDemo } from '@/demo/store'
import { dateTime } from '@/lib/format'
import { profileShort, SEVERITY } from '@/lib/labels'
import { useInvoices } from '@/lib/queries'

const DAYS = Array.from({ length: 7 }, (_, i) => {
  const d = new Date(DEMO_NOW)
  d.setDate(d.getDate() - (6 - i))
  return d.toISOString().slice(0, 10)
})

export default function Dashboard() {
  const nav = useNavigate()
  const q = useInvoices(1, 200)
  const entries = useDemo((s) => s.entries)
  const items = q.data?.items ?? []
  const total = q.data?.total ?? 0
  const count = (c: string) => items.filter((i) => i.compliance_status === c).length
  const parts = [
    { key: 'COMPLIANT', label: 'Conformes sur le périmètre contrôlé', n: count('COMPLIANT'), cls: 'bg-ok' },
    { key: 'NON_COMPLIANT', label: 'Non conformes', n: count('NON_COMPLIANT'), cls: 'bg-err' },
    { key: 'NOT_EVALUATED', label: 'Non évaluées', n: count('NOT_EVALUATED'), cls: 'bg-neutral hatch' },
  ] as const
  const severities: Severity[] = ['HIGH', 'MEDIUM', 'REVIEW', 'LOW']
  const withAi = entries.filter((e) => e.report.analyse_ia)
  const unmeasured = withAi.filter((e) => !e.report.analyse_ia?.disponible).length
  const latest = entries[0]

  return (
    <div className="space-y-8">
      {/* Introduction et démonstration du mécanisme : la piste de contrôle du dernier document */}
      <section className="grid gap-6 lg:grid-cols-[1.05fr_1fr] lg:items-stretch" aria-labelledby="intro-t">
        <div className="flex flex-col justify-center py-2">
          <h2 id="intro-t" className="max-w-[18ch] text-3xl font-extrabold leading-[1.08] tracking-[-0.03em]">
            Vos factures électroniques, vérifiées et expliquées.
          </h2>
          <p className="mt-4 max-w-[52ch] text-md text-ink-2">
            Contrôlez la structure de vos factures et avoirs XML, repérez chaque écart à son emplacement et suivez une recommandation précise pour le corriger.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button variant="primary" size="lg" icon={<FileUp className="size-5" aria-hidden />} onClick={() => nav('/valider')}>
              Valider un document
            </Button>
            <Link to="/historique" className="inline-flex h-12 items-center gap-2 rounded-lg px-3 text-sm font-semibold text-ink-2 hover:bg-surface-2 hover:text-ink">
              <History className="size-4" aria-hidden />
              Consulter l’historique
            </Link>
          </div>
        </div>

        <div className="panel relative overflow-hidden">
          <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-3.5">
            <p className="text-sm font-bold">Dernier contrôle</p>
            {latest && <span className="num text-xs text-muted">{dateTime(latest.summary.date)}</span>}
          </div>
          {latest ? (
            <div className="p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate font-mono text-sm text-ink-2">{latest.fileName}</p>
                  <p className="mt-1 text-lg font-bold">{latest.report.facture_id === 'INCONNU' ? 'Numéro non lu' : latest.report.facture_id}</p>
                  <p className="text-sm text-muted">{profileShort(latest.report.profile_id)}</p>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <ComplianceBadge status={latest.report.compliance_status} />
                  {latest.report.analyse_ia && <PriorityBadge report={latest.report} severity={latest.report.analyse_ia.severite_finale} size="sm" />}
                </div>
              </div>
              <ControlTrace report={latest.report} className="mt-6 !grid-cols-3" />
              <Link to={`/rapports/${latest.summary.report_id}`} className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-teal-ink hover:underline dark:text-teal">
                Ouvrir le résultat <ArrowRight className="size-4" aria-hidden />
              </Link>
            </div>
          ) : (
            <p className="p-5 text-sm text-muted">Aucune validation pour le moment.</p>
          )}
        </div>
      </section>

      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : q.isLoading ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <Skeleton className="h-56 lg:col-span-2" />
          <Skeleton className="h-56" />
        </div>
      ) : total === 0 ? (
        <EmptyState title="Votre historique est vide" action={<Button variant="primary" onClick={() => nav('/valider')}>Valider un premier document</Button>}>
          Les validations de cette session apparaîtront ici, avec leur statut et leur priorité d’examen.
        </EmptyState>
      ) : (
        <>
          {/* Synthèse : une seule mesure, la conformité déterministe, en partition exacte */}
          <section className="panel p-5 sm:p-6" aria-labelledby="synth-t">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 id="synth-t" className="text-md font-bold">
                  Résultats des contrôles
                </h2>
                <p className="text-sm text-muted">Statut de conformité déterministe, établi par les contrôles exécutés.</p>
              </div>
              <p className="num text-right">
                <span className="text-3xl font-extrabold tracking-[-0.03em]">{total}</span>
                <span className="ml-2 text-sm text-muted">validations</span>
              </p>
            </div>
            <div className="mt-5 flex h-3 gap-[2px] overflow-hidden rounded-full" role="img" aria-label={parts.map((p) => `${p.label} : ${p.n}`).join(', ')}>
              {parts.map((p) => p.n > 0 && <div key={p.key} className={p.cls} style={{ flexGrow: p.n }} />)}
            </div>
            <dl className="mt-5 grid gap-4 sm:grid-cols-3">
              {parts.map((p) => (
                <div key={p.key} className="flex items-start gap-3 border-t border-line pt-3 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0 first:sm:border-l-0 first:sm:pl-0">
                  <span className={`mt-1.5 size-2.5 shrink-0 rounded-[3px] ${p.cls}`} aria-hidden />
                  <div>
                    <dt className="text-sm text-ink-2">{p.label}</dt>
                    <dd className="num text-2xl font-bold">
                      {p.n}
                      <span className="ml-1.5 text-sm font-medium text-muted">{Math.round((p.n / total) * 100)} %</span>
                    </dd>
                  </div>
                </div>
              ))}
            </dl>
          </section>

          <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
            <section className="panel p-5 sm:p-6" aria-labelledby="act-t">
              <h2 id="act-t" className="text-md font-bold">
                Activité des 7 derniers jours
              </h2>
              <p className="mb-4 text-sm text-muted">Nombre de validations par jour.</p>
              <ActivityChart items={items} days={DAYS} />
            </section>

            {/* Priorité d'examen : dimension séparée, teinte propre */}
            <section className="panel p-5 sm:p-6" aria-labelledby="prio-t">
              <div className="flex items-center justify-between gap-2">
                <h2 id="prio-t" className="text-md font-bold">
                  Priorités d’examen
                </h2>
                <OffContract>La liste de l’historique (GET /invoices) ne renvoie pas la priorité : ce décompte lit chaque rapport de démonstration. L’intégration devra soit lire les rapports, soit obtenir ce champ du service.</OffContract>
              </div>
              <p className="text-sm text-muted">Distincte de la conformité. {withAi.length} rapports ont une priorité ; le signal du modèle n’a pas pu être mesuré pour {unmeasured} d’entre eux (priorité fondée sur les seuls contrôles).</p>
              <ul className="mt-4 divide-y divide-line">
                {severities.map((s) => {
                  const n = withAi.filter((e) => e.report.analyse_ia?.severite_finale === s).length
                  return (
                    <li key={s} className="flex items-center gap-3 py-2.5">
                      <span className="grid size-8 place-items-center rounded-md bg-prio-soft text-prio">
                        <SignalBars level={SEVERITY[s].bars} className="size-4" />
                      </span>
                      <span className="flex-1 text-sm font-semibold">{SEVERITY[s].label}</span>
                      <span className="num text-lg font-bold">{n}</span>
                    </li>
                  )
                })}
              </ul>
              <p className="mt-3 rounded-md bg-surface-2 p-3 text-xs text-ink-2">« À examiner » signale un document conforme qui ressemble à des anomalies connues : il appelle une vérification humaine, pas un rejet.</p>
            </section>
          </div>

          <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
            <section className="panel" aria-labelledby="recent-t">
              <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-4">
                <h2 id="recent-t" className="text-md font-bold">
                  Validations récentes
                </h2>
                <Link to="/historique" className="text-sm font-semibold text-teal-ink hover:underline dark:text-teal">
                  Tout l’historique
                </Link>
              </div>
              <ul className="divide-y divide-line">
                {entries.slice(0, 5).map((e) => (
                  <li key={e.summary.report_id}>
                    <Link to={`/rapports/${e.summary.report_id}`} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 px-5 py-3.5 transition-colors hover:bg-surface-2 sm:grid-cols-[minmax(0,1fr)_6rem_9rem]">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold">{e.report.facture_id === 'INCONNU' ? 'Numéro non lu' : e.report.facture_id}</p>
                        <p className="truncate text-xs text-muted">
                          {profileShort(e.report.profile_id)} · <span className="num">{dateTime(e.summary.date)}</span>
                          {e.summary.relation === 'CORRECTION' && ' · version corrigée'}
                        </p>
                      </div>
                      <ControlTrace report={e.report} compact className="hidden justify-self-start sm:inline-flex" />
                      <span className="justify-self-end">
                        <ComplianceBadge status={e.report.compliance_status} size="sm" />
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>

            <section className="panel-quiet p-5 sm:p-6" aria-labelledby="help-t">
              <h2 id="help-t" className="text-md font-bold">
                Lire un résultat
              </h2>
              <dl className="mt-3 space-y-4 text-sm">
                <div>
                  <dt className="font-bold">Le statut de conformité</dt>
                  <dd className="text-ink-2">Il résulte des contrôles exécutés : structure XSD, puis règles métier du profil. « Non évalué » signifie que ces contrôles n’ont pas pu être menés.</dd>
                </div>
                <div>
                  <dt className="font-bold">La couverture</dt>
                  <dd className="text-ink-2">Chaque profil est partiellement pris en charge : un document conforme l’est sur les règles réellement exécutées, pas sur la totalité de la norme.</dd>
                </div>
                <div>
                  <dt className="font-bold">La priorité d’examen</dt>
                  <dd className="text-ink-2">Elle combine les violations constatées et le signal de l’analyse des anomalies. Elle aide à trier ; elle ne change jamais le statut.</dd>
                </div>
              </dl>
            </section>
          </div>
        </>
      )}
    </div>
  )
}
