import clsx from 'clsx'
import { ArrowLeft, ArrowRight, Braces, Check, Copy, FileDown, FilePlus2, ListChecks } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import type { CanonicalReport } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { AnalysisTab } from '@/components/report/Analysis'
import { CorrectionsTab } from '@/components/report/Corrections'
import { ScopePanel, StructureAndRules } from '@/components/report/Findings'
import { ComplianceBadge, ControlTrace, PriorityBadge } from '@/components/status/Status'
import { Badge, Button, Code, Skeleton } from '@/components/ui/core'
import { Disclosure, TabPanel, Tabs } from '@/components/ui/overlays'
import { useDemo } from '@/demo/store'
import { dateLong } from '@/lib/format'
import { COMPLIANCE, LEVELS, priorityContext, profileInfo } from '@/lib/labels'
import { saveDownload, useReport } from '@/lib/queries'

export function headline(r: CanonicalReport) {
  const rules = r.erreurs.filter((e) => e.niveau === 'REGLE METIER').length
  const xsd = r.erreurs.filter((e) => e.niveau === 'SYNTAXIQUE XSD').length
  const s = r.portee_validation
  if (r.compliance_status === 'COMPLIANT')
    return { title: s ? `Aucune violation sur les ${s.regles_evaluees} règles exécutées` : 'Aucune violation sur les règles exécutées', sub: s ? `Contrôle partiel de ${s.referentiel} : seules les règles implémentées ont été vérifiées.` : 'Parcours historique complet : 19 règles AIFE et structure XSD.' }
  if (r.compliance_status === 'NON_COMPLIANT')
    return xsd
      ? { title: `${xsd} écart${xsd > 1 ? 's' : ''} de structure XSD`, sub: 'La structure doit être corrigée avant que les règles métier puissent être contrôlées.' }
      : { title: `${rules} violation${rules > 1 ? 's' : ''} de règles métier`, sub: s ? `Sur ${s.regles_evaluees} règles évaluées de ${s.referentiel}.` : 'Sur les règles exécutées.' }
  const first = r.erreurs[0]
  return { title: first?.code === 'UNKNOWN_PROFILE' ? 'Profil de facturation non reconnu' : 'Règles métier non contrôlées', sub: first?.message ?? 'Les contrôles n’ont pas pu être menés.' }
}

export function nextAction(r: CanonicalReport): { text: string; tab?: string } {
  const sev = r.analyse_ia?.severite_finale
  if (r.xsd_status === 'FAILED' && r.corrections_proposees?.length) return { text: 'Des corrections de structure sont proposées : examinez-les avant de les appliquer.', tab: 'corrections' }
  if (r.compliance_status === 'NON_COMPLIANT') return { text: 'Corrigez les points relevés dans votre logiciel de facturation, puis validez de nouveau le document.', tab: 'findings' }
  if (r.compliance_status === 'NOT_EVALUATED') return { text: r.erreurs[0]?.recommandation ?? 'Vérifiez le document, puis relancez la validation.', tab: 'findings' }
  if (sev === 'REVIEW') return { text: 'Le document est conforme sur le périmètre contrôlé, mais ses montants sont atypiques : faites-le vérifier par une personne avant envoi.', tab: 'analysis' }
  return { text: 'Rien à corriger sur les contrôles exécutés. Conservez le rapport avec le document.' }
}

export default function Report() {
  const { id } = useParams()
  const loc = useLocation()
  const nav = useNavigate()
  const q = useReport(id)
  const entry = useDemo((s) => s.entries.find((e) => e.summary.report_id === id))
  const parent = useDemo((s) => s.entries.find((e) => e.summary.validation_id === entry?.summary.parent_validation_id))
  const fresh = (loc.state as { fresh?: boolean } | null)?.fresh
  const [tab, setTab] = useState('overview')
  const [busy, setBusy] = useState<string | null>(null)
  useEffect(() => setTab('overview'), [id])

  if (q.isLoading)
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64" />
        <Skeleton className="h-40" />
      </div>
    )
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const r = q.data!
  const h = headline(r)
  const next = nextAction(r)
  const p = profileInfo(r.profile_id)
  const problems = r.erreurs.length
  const tone = COMPLIANCE[r.compliance_status ?? 'NOT_EVALUATED'].tone

  const download = async (kind: 'json' | 'pdf') => {
    setBusy(kind)
    const f = await saveDownload(kind, id!)
    setBusy(null)
    toast.success(`Téléchargement : ${f}`, { description: kind === 'pdf' ? 'Le prototype fournit un fichier de démonstration à la place du PDF réel.' : 'Rapport identique à la réponse du service.' })
  }

  return (
    <div className="space-y-6">
      <Link to="/historique" className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-2 hover:text-ink">
        <ArrowLeft className="size-4" aria-hidden /> Historique
      </Link>

      {/* Synthèse */}
      <section className="panel overflow-hidden" aria-labelledby="synth">
        <div className={clsx('h-1', tone === 'ok' ? 'bg-ok' : tone === 'err' ? 'bg-err' : 'hatch bg-neutral-soft')} aria-hidden />
        <div className="grid gap-6 p-5 sm:p-6 lg:grid-cols-[1.5fr_1fr]">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
              <span>{r.document_type === 'CreditNote' ? 'Avoir' : r.document_type === 'Invoice' ? 'Facture' : 'Document'}</span>
              <span aria-hidden>·</span>
              <span className="num">{dateLong(r.date_validation)}</span>
              {entry?.summary.relation === 'CORRECTION' && <Badge size="sm" tone="teal">Version corrigée</Badge>}
            </div>
            <h2 id="synth" className="mt-1 text-2xl font-extrabold tracking-[-0.025em]">
              {r.facture_id && r.facture_id !== 'INCONNU' ? r.facture_id : 'Numéro non lu'}
            </h2>
            {fresh && entry && (
              <p className="mt-1 text-sm text-ink-2">
                Fichier transmis : <span className="font-mono">{entry.fileName}</span>
              </p>
            )}

            <div className="mt-5 flex flex-wrap items-center gap-3">
              <ComplianceBadge status={r.compliance_status} long size="lg" />
            </div>
            <p className="mt-3 text-lg font-bold leading-snug">{h.title}</p>
            <p className="mt-1 max-w-prose text-sm text-ink-2">{h.sub}</p>

            <dl className="mt-5 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-muted">Profil appliqué</dt>
                <dd className="font-semibold">{p ? p.name : 'Aucun : profil non reconnu'}</dd>
              </div>
              <div>
                <dt className="text-muted">Niveau atteint</dt>
                <dd className="font-semibold">
                  {r.validation_level ? LEVELS[r.validation_level] : '—'}
                  {r.max_validation_level && r.validation_level !== r.max_validation_level && <span className="font-normal text-muted"> (maximum : {LEVELS[r.max_validation_level].toLowerCase()})</span>}
                </dd>
              </div>
              {r.profile_id === 'CII_D16B_INVOICE' && (
                <div className="sm:col-span-2">
                  <dt className="text-muted">Sélection du profil</dt>
                  <dd className="text-ink-2">Choisi par compatibilité de structure : la version CII utilisée par l’émetteur n’est pas établie.</dd>
                </div>
              )}
            </dl>
          </div>

          <div className="flex flex-col gap-4">
            <div className="rounded-lg border border-prio-line bg-prio-soft/50 p-4">
              <p className="text-xs font-bold text-prio-ink">Priorité d’examen · analyse des anomalies</p>
              {r.analyse_ia ? (
                <>
                  <div className="mt-2">
                    <PriorityBadge severity={r.analyse_ia.severite_finale} report={r} />
                  </div>
                  <p className="mt-2 text-sm text-ink-2">{priorityContext(r).text}</p>
                  <p className="mt-2 text-xs text-muted">Ne modifie pas le statut de conformité.</p>
                </>
              ) : (
                <p className="mt-2 text-sm text-ink-2">Analyse non activée sur ce service.</p>
              )}
            </div>
            <div className="rounded-lg border border-line bg-surface-2 p-4">
              <p className="text-xs font-bold text-ink-2">Prochaine action</p>
              <p className="mt-1.5 text-sm">{next.text}</p>
              {next.tab && (
                <button type="button" onClick={() => { setTab(next.tab!); document.getElementById('details')?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }} className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-teal-ink hover:underline dark:text-teal">
                  Y aller <ArrowRight className="size-3.5" aria-hidden />
                </button>
              )}
            </div>
          </div>
        </div>
        <div className="border-t border-line px-5 py-5 sm:px-6">
          <ControlTrace report={r} />
        </div>
        <div className="flex flex-wrap gap-2 border-t border-line bg-surface-2 px-5 py-4 sm:px-6">
          <Button variant="primary" icon={<FileDown className="size-4" aria-hidden />} loading={busy === 'pdf'} onClick={() => download('pdf')}>
            Télécharger le rapport PDF
          </Button>
          <Button icon={<Braces className="size-4" aria-hidden />} loading={busy === 'json'} onClick={() => download('json')}>
            Télécharger les résultats JSON
          </Button>
          {problems > 0 && (
            <Button icon={<ListChecks className="size-4" aria-hidden />} onClick={() => { setTab('findings'); document.getElementById('details')?.scrollIntoView({ behavior: 'smooth' }) }}>
              Voir les points à corriger
            </Button>
          )}
          <Button variant="ghost" icon={<FilePlus2 className="size-4" aria-hidden />} onClick={() => nav('/valider')}>
            Valider un autre document
          </Button>
        </div>
      </section>

      {/* Détails */}
      <div id="details" className="scroll-mt-24">
        <Tabs
          label="Détails du résultat"
          value={tab}
          onValueChange={setTab}
          items={[
            { value: 'overview', label: 'Vue d’ensemble' },
            { value: 'findings', label: 'Structure et règles métier', count: problems },
            { value: 'analysis', label: 'Analyse des anomalies' },
            { value: 'corrections', label: 'Correction assistée', count: r.corrections_appliquees?.length ? undefined : r.corrections_proposees?.length || undefined },
            { value: 'document', label: 'Détails du document' },
          ]}
        >
          <TabPanel value="overview">
            <Overview r={r} onGo={setTab} />
          </TabPanel>
          <TabPanel value="findings">
            <StructureAndRules report={r} />
          </TabPanel>
          <TabPanel value="analysis">
            <AnalysisTab report={r} />
          </TabPanel>
          <TabPanel value="corrections">
            <CorrectionsTab reportId={id!} report={r} parentId={parent?.summary.report_id ?? null} />
          </TabPanel>
          <TabPanel value="document">
            <DocumentDetails r={r} />
          </TabPanel>
        </Tabs>
      </div>
    </div>
  )
}

export function Overview({ r, onGo }: { r: CanonicalReport; onGo: (t: string) => void }) {
  const top = r.erreurs.slice(0, 3)
  return (
    <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
      <section className="space-y-3" aria-labelledby="ov-p">
        <h3 id="ov-p" className="text-md font-bold">
          {r.erreurs.length ? 'Points relevés' : 'Points relevés : aucun'}
        </h3>
        {top.length ? (
          <ul className="panel divide-y divide-line">
            {top.map((e, i) => (
              <li key={i} className="flex gap-3 p-4">
                <span className={clsx('num mt-0.5 grid size-6 shrink-0 place-items-center rounded-full text-2xs font-bold', e.niveau === 'CONTROLE ENTREE' ? 'bg-neutral-soft text-neutral-ink' : 'bg-err-soft text-err-ink')}>{i + 1}</span>
                <div className="min-w-0">
                  <p className="text-sm font-semibold leading-snug">{e.message}</p>
                  <p className="mt-1 text-xs text-muted">
                    {e.nom_champ ?? e.zone_metier ?? (e.niveau === 'CONTROLE ENTREE' ? 'Contrôle d’entrée' : 'Structure')} · <Code>{e.regle}</Code>
                  </p>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="panel flex items-center gap-3 p-4 text-sm text-ink-2">
            <Check className="size-4 text-ok" aria-hidden /> Aucune erreur sur les contrôles exécutés.
          </div>
        )}
        {r.erreurs.length > 3 && (
          <button type="button" onClick={() => onGo('findings')} className="text-sm font-semibold text-teal-ink hover:underline dark:text-teal">
            Voir les {r.erreurs.length} points
          </button>
        )}
      </section>
      <section className="space-y-3" aria-labelledby="ov-s">
        <h3 id="ov-s" className="text-md font-bold">
          Ce qui a été contrôlé
        </h3>
        {r.portee_validation ? (
          <ScopePanel report={r} />
        ) : (
          <div className="panel-quiet p-5 text-sm text-ink-2">
            {r.profile_id === 'AIFE_BASE_UBL_INVOICE' ? 'Parcours historique AIFE BASE : structure XSD et 19 règles métier, sans détail de portée dans le rapport.' : 'Aucune règle métier n’a été exécutée pour ce document.'}
          </div>
        )}
      </section>
    </div>
  )
}

export function DocumentDetails({ r }: { r: CanonicalReport }) {
  const [copied, setCopied] = useState(false)
  const rows: [string, React.ReactNode][] = [
    ['Numéro du document', r.facture_id ?? '—'],
    ['Type de document', r.document_type ?? '—'],
    ['Format détecté', r.format_detecte ?? '—'],
    ['Syntaxe et version', `${r.syntax ?? '—'} · ${r.syntax_version ?? '—'}`],
    ['Profil appliqué', r.profile_id ? <Code>{r.profile_id}</Code> : 'Aucun'],
    ['Prise en charge du profil', r.profile_status === 'PARTIALLY_SUPPORTED' ? 'Partielle' : (r.profile_status ?? '—')],
    ['Schéma XSD exécuté', r.xsd_used ? <Code>{r.xsd_used}</Code> : 'Aucun'],
    ['Jeux de règles exécutés', r.ruleset_used.length ? <span className="flex flex-wrap gap-1">{r.ruleset_used.map((x) => <Code key={x}>{x}</Code>)}</span> : 'Aucun'],
    ['État du traitement', <Code>{r.processing_status}</Code>],
    ['Statut et code', `${r.statut} · ${r.code_statut}`],
    ['Validé le', dateLong(r.date_validation)],
  ]
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_1fr]">
      <dl className="panel divide-y divide-line">
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[minmax(9rem,40%)_1fr] gap-4 px-5 py-3 text-sm">
            <dt className="text-muted">{k}</dt>
            <dd className="min-w-0 font-semibold [overflow-wrap:anywhere]">{v}</dd>
          </div>
        ))}
      </dl>
      <div>
        <div className="flex items-center justify-between">
          <h3 className="text-md font-bold">Rapport JSON</h3>
          <Button
            size="sm"
            variant="ghost"
            icon={copied ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
            onClick={() => {
              navigator.clipboard?.writeText(JSON.stringify(r, null, 2))
              setCopied(true)
              setTimeout(() => setCopied(false), 1500)
            }}
          >
            {copied ? 'Copié' : 'Copier'}
          </Button>
        </div>
        <p className="text-xs text-muted">Affiché tel que reçu du service.</p>
        <Disclosure className="mt-2" summary="Afficher le JSON complet">
          <pre className="xml-block max-h-[32rem]" tabIndex={0}>
            {JSON.stringify(r, null, 2)}
          </pre>
        </Disclosure>
      </div>
    </div>
  )
}
