import clsx from 'clsx'
import { ArrowRight, BookOpen, History as HistoryIcon, Landmark, Maximize2, Pause, Play, House, Braces, ChartColumn, ClipboardCheck, ExternalLink, FilePlus2, FileText, Menu, Monitor, Moon, Sun, Upload, Wrench, type LucideIcon } from 'lucide-react'
import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import type { CanonicalReport } from '@/api/contracts'
import { Logo, LogoMark } from '@/components/brand/Logo'
import { ErrorState } from '@/components/feedback/States'
import { HistoryList } from '@/components/history/History'
import { Result } from '@/components/report/CompareResult'
import { PlainAnalysis } from '@/components/report/PlainAnalysis'
import { CorrectionsTab } from '@/components/report/Corrections'
import { UploadCorrected } from '@/components/report/UploadCorrected'
import { ErrorTable } from '@/components/report/Findings'
import { ReportViewer } from '@/components/report/ReportViewer'
import { MirrorView, XmlMirror, type MirrorSource } from '@/components/report/XmlMirror'
import { api } from '@/api/provider'
import { ApiError } from '@/api/contracts'
import { history, summaryOf, type HistoryEntry } from '@/lib/history'
import { ComplianceBadge, ControlTrace } from '@/components/status/Status'
import { Badge, Button, Skeleton } from '@/components/ui/core'
import { Segmented, Sheet } from '@/components/ui/overlays'
import { ValidationPanel } from '@/components/validation/ValidationPanel'
import { dateLong, dateTime } from '@/lib/format'
import { COMPLIANCE, PROFILES, profileInfo } from '@/lib/labels'
import { SOURCE_GROUPS, SOURCES, type SourceGroup } from '@/lib/sources'
import { useHealth, useReport } from '@/lib/queries'
import { useTheme } from '@/lib/theme'

const GROUPS: { label: string | null; items: { id: string; label: string; icon: LucideIcon }[] }[] = [
  { label: null, items: [{ id: 'accueil', label: 'Présentation', icon: House }] },
  {
    label: 'Conformité',
    items: [
      { id: 'valider', label: 'Valider un document', icon: Upload },
      { id: 'resultat', label: 'Résultat', icon: ClipboardCheck },
      { id: 'corrections', label: 'Correction assistée', icon: Wrench },
      { id: 'historique', label: 'Historique', icon: HistoryIcon },
    ],
  },
  { label: 'Analyse', items: [{ id: 'analyse', label: 'Analyse des montants', icon: ChartColumn }] },
  { label: 'Référence', items: [{ id: 'sources', label: 'Sources et référentiels', icon: BookOpen }] },
]
const SECTIONS = GROUPS.flatMap((g) => g.items)

const THEMES = [
  { value: 'light' as const, label: 'Clair', icon: <Sun className="size-3.5" aria-hidden /> },
  { value: 'dark' as const, label: 'Sombre', icon: <Moon className="size-3.5" aria-hidden /> },
  { value: 'system' as const, label: 'Système', icon: <Monitor className="size-3.5" aria-hidden /> },
]

function go(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

interface Visit {
  id: string
  fileName: string
  label: string
  relation: 'ORIGINAL' | 'CORRECTION'
}

/* ------------------------------------------------------------------ mise en page */

/** Section affichée : la dernière dont le titre est passé sous la barre supérieure. */
function useActiveSection() {
  const [active, setActive] = useState<string>(SECTIONS[0].id)
  useEffect(() => {
    const onScroll = () => {
      let current: string = SECTIONS[0].id
      for (const s of SECTIONS) {
        const el = document.getElementById(s.id)
        if (el && el.getBoundingClientRect().top < 120) current = s.id
      }
      if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) current = SECTIONS[SECTIONS.length - 1].id
      setActive(current)
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])
  return active
}

function useServiceStatus() {
  const health = useHealth()
  return health.data?.status ?? (health.isError ? 'unavailable' : null)
}

function ServiceStatus({ tone }: { tone: 'night' | 'light' }) {
  const status = useServiceStatus()
  if (!status) return null
  return (
    <span className={clsx('flex items-center gap-2 whitespace-nowrap text-xs', tone === 'night' ? 'text-night-muted' : 'text-muted')} aria-live="polite">
      <span className={clsx('size-2 rounded-full', status === 'ok' ? 'bg-ok' : status === 'degraded' ? 'bg-warn' : 'bg-err')} aria-hidden />
      {status === 'ok' ? 'Service disponible' : status === 'degraded' ? 'Service dégradé' : 'Service indisponible'}
    </span>
  )
}

function NavList({ active, tone, onNavigate }: { active: string; tone: 'night' | 'light'; onNavigate?: () => void }) {
  const night = tone === 'night'
  return (
    <nav aria-label="Sections" className="space-y-6">
      {GROUPS.map((g) => (
        <div key={g.label ?? 'top'}>
          {g.label && <p className={clsx('mb-1.5 px-3 text-xs font-medium', night ? 'text-night-muted' : 'text-muted')}>{g.label}</p>}
          <ul className="space-y-0.5">
            {g.items.map((s) => {
              const on = active === s.id
              const Icon = s.icon
              return (
                <li key={s.id}>
                  <a
                    href={`#${s.id}`}
                    onClick={(e) => {
                      e.preventDefault()
                      onNavigate?.()
                      go(s.id)
                    }}
                    aria-current={on ? 'location' : undefined}
                    className={clsx(
                      'flex h-9 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors duration-1',
                      night
                        ? on
                          ? 'bg-night-3 text-night-ink'
                          : 'text-night-muted hover:bg-night-2 hover:text-night-ink'
                        : on
                          ? 'bg-primary-soft text-primary-ink'
                          : 'text-ink-2 hover:bg-surface-2 hover:text-ink',
                    )}
                  >
                    <Icon className={clsx('size-4 shrink-0', night && on && 'text-night-accent')} aria-hidden />
                    {s.label}
                  </a>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}

function Sidebar({ active }: { active: string }) {
  const [theme, setTheme] = useTheme()
  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-night-line bg-night text-night-ink lg:flex">
      <div className="flex h-14 shrink-0 items-center border-b border-night-line px-5">
        <a href="#accueil" onClick={(e) => (e.preventDefault(), go('accueil'))} className="rounded-md" aria-label="EDI Validator, haut de page">
          <Logo tone="night" size={28} />
        </a>
      </div>
      <div className="flex-1 overflow-y-auto px-3 py-5">
        <NavList active={active} tone="night" />
      </div>
      <div className="space-y-3 border-t border-night-line px-5 py-4">
        <ServiceStatus tone="night" />
        <Segmented label="Thème de l’interface" value={theme} onChange={setTheme} options={THEMES} size="sm" tone="night" />
      </div>
    </aside>
  )
}

function TopBar({ active, document: doc }: { active: string; document: string | null }) {
  const [menu, setMenu] = useState(false)
  const [theme, setTheme] = useTheme()
  const section = SECTIONS.find((s) => s.id === active)
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface">
      <div className="flex h-14 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button type="button" onClick={() => setMenu(true)} className="-ml-1.5 grid size-9 cursor-pointer place-items-center rounded-md text-ink-2 hover:bg-surface-2 lg:hidden" aria-label="Ouvrir la navigation">
          <Menu className="size-5" aria-hidden />
        </button>
        <span className="lg:hidden">
          <LogoMark size={26} />
        </span>
        <p className="flex min-w-0 items-center gap-2 text-sm">
          <span className="hidden font-semibold text-ink sm:inline">Validation de factures</span>
          {section && (
            <>
              <span className="hidden text-line-strong sm:inline" aria-hidden>
                /
              </span>
              <span className="truncate text-ink-2">{section.label}</span>
            </>
          )}
          {doc && (
            <span className="hidden min-w-0 truncate font-mono text-xs text-muted xl:inline" title={doc}>
              · {doc}
            </span>
          )}
        </p>
        <div className="ml-auto flex items-center gap-3">
          <span className="hidden sm:block lg:hidden">
            <ServiceStatus tone="light" />
          </span>
          <Button size="sm" variant="primary" icon={<FilePlus2 className="size-4" aria-hidden />} onClick={() => go('valider')}>
            <span className="hidden sm:inline">Valider un document</span>
            <span className="sm:hidden">Valider</span>
          </Button>
        </div>
      </div>
      <Sheet open={menu} onOpenChange={setMenu} title="EDI Validator" description="Validation de factures électroniques">
        <div className="space-y-6">
          <NavList active={active} tone="light" onNavigate={() => setMenu(false)} />
          <div className="space-y-3 border-t border-line pt-5">
            <ServiceStatus tone="light" />
            <Segmented label="Thème de l’interface" value={theme} onChange={setTheme} options={THEMES} size="sm" />
          </div>
        </div>
      </Sheet>
    </header>
  )
}

function Section({ id, title, lead, children, aside }: { id: string; title: string; lead: ReactNode; children: ReactNode; aside?: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-t`} className="scroll-mt-20">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-prose">
          <h2 id={`${id}-t`} className="text-lg font-semibold">
            {title}
          </h2>
          <p className="mt-1 text-sm text-ink-2">{lead}</p>
        </div>
        {aside}
      </div>
      {children}
    </section>
  )
}

const STEPS = [
  { title: 'Déposez le fichier XML', text: 'Facture ou avoir, au format UBL 2.1 ou CII D16B.' },
  { title: 'Lisez le verdict', text: 'Conforme ou non, avec chaque erreur localisée et une recommandation.' },
  { title: 'Corrigez et comparez', text: 'Correction assistée ou nouvelle version déposée, puis comparaison avant / après.' },
]

function Intro() {
  return (
    <section id="accueil" aria-labelledby="accueil-t" className="scroll-mt-20">
      <div className="panel overflow-hidden">
        <div className="grid gap-8 p-6 sm:p-8 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] lg:gap-12">
          <div>
            <h1 id="accueil-t" className="max-w-[22ch] text-2xl font-semibold leading-tight tracking-[-0.02em]">
              Contrôlez vos factures électroniques avant de les envoyer
            </h1>
            <p className="mt-3 max-w-prose text-ink-2">
              EDI Validator vérifie la structure de vos factures et avoirs XML et la cohérence de leur contenu selon les normes européennes de facturation électronique. Vous savez tout de suite si le document peut partir, et sinon quoi corriger et où.
            </p>
            <div className="mt-6 flex flex-wrap gap-2">
              <Button variant="primary" icon={<FilePlus2 className="size-4" aria-hidden />} onClick={() => go('valider')}>
                Valider un document
              </Button>
              <Button icon={<BookOpen className="size-4" aria-hidden />} onClick={() => go('sources')}>
                Voir les référentiels
              </Button>
            </div>
          </div>
          <ol className="space-y-4 lg:border-l lg:border-line lg:pl-10">
            {STEPS.map((s, i) => (
              <li key={s.title} className="flex gap-3.5">
                <span className="num grid size-7 shrink-0 place-items-center rounded-md border border-line bg-surface-2 text-xs font-semibold text-ink-2">{i + 1}</span>
                <div>
                  <p className="text-sm font-semibold">{s.title}</p>
                  <p className="mt-0.5 text-sm text-ink-2">{s.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-line bg-surface-2 px-6 py-4 sm:px-8">
          <span className="text-xs font-medium text-muted">Formats pris en charge</span>
          <ul className="flex flex-wrap gap-1.5">
            {PROFILES.map((p) => (
              <li key={p.id}>
                <Badge size="sm">{p.short}</Badge>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}

function Waiting({ children }: { children: ReactNode }) {
  return (
    <div className="panel-quiet flex flex-wrap items-center justify-between gap-4 px-5 py-5">
      <p className="max-w-prose text-sm text-ink-2">{children}</p>
      <Button size="sm" icon={<FilePlus2 className="size-4" aria-hidden />} onClick={() => go('valider')}>
        Valider un document
      </Button>
    </div>
  )
}

/* ------------------------------------------------------------------ résultat */

/** Verdict en langage courant : ce que le document vaut, sans décrire le traitement effectué. */
function verdict(r: CanonicalReport) {
  const n = r.erreurs.length
  const xsd = r.erreurs.filter((e) => e.niveau === 'SYNTAXIQUE XSD').length
  const s = (k: number) => (k > 1 ? 's' : '')
  if (r.compliance_status === 'COMPLIANT') return { title: 'Aucune erreur détectée', sub: 'Le document est conforme : aucune correction n’est nécessaire.' }
  if (r.compliance_status === 'NON_COMPLIANT')
    return xsd
      ? { title: `${xsd} erreur${s(xsd)} de format`, sub: 'Le fichier ne respecte pas la structure attendue. Corrigez-le avant de l’envoyer.' }
      : { title: `${n} erreur${s(n)} à corriger`, sub: 'Certaines informations de la facture sont incohérentes ou manquantes.' }
  const first = r.erreurs[0]
  return first?.code === 'UNKNOWN_PROFILE'
    ? { title: 'Format de facture non reconnu', sub: 'Le document ne correspond à aucun des formats pris en charge. Vous pouvez en choisir un explicitement avant de relancer.' }
    : { title: 'Le document n’a pas pu être vérifié', sub: first?.message ?? 'Vérifiez le fichier, puis relancez la validation.' }
}

function nextStep(r: CanonicalReport): { text: string; target?: string } {
  if (r.xsd_status === 'FAILED' && r.corrections_proposees?.length) return { text: 'Une correction automatique est proposée : consultez-la avant de l’appliquer.', target: 'corrections' }
  if (r.compliance_status === 'NON_COMPLIANT') return { text: 'Corrigez les points listés ci-dessous dans votre logiciel de facturation, puis validez de nouveau le document.', target: 'detail' }
  if (r.compliance_status === 'NOT_EVALUATED') return { text: r.erreurs[0]?.recommandation ?? 'Vérifiez le document, puis relancez la validation.', target: r.erreurs.length ? 'detail' : undefined }
  if (r.analyse_ia?.disponible && (r.analyse_ia.alerte || r.analyse_ia.severite_finale === 'REVIEW')) return { text: 'Le document est conforme, mais certains montants sortent de l’ordinaire : faites-les vérifier avant l’envoi.', target: 'analyse' }
  return { text: 'Rien à corriger. Conservez le rapport avec le document.' }
}

function amountsOpinion(r: CanonicalReport) {
  const ai = r.analyse_ia
  if (!ai) return null
  if (!ai.disponible) return { tone: 'neutral' as const, text: 'Montants non analysés pour ce document.' }
  const unusual = !!ai.alerte || ai.severite_finale === 'REVIEW' || (ai.analyse_zscore?.suspect_features.length ?? 0) > 0
  return unusual ? { tone: 'prio' as const, text: 'Certains montants sortent de l’ordinaire.' } : { tone: 'ok' as const, text: 'Rien d’inhabituel dans les montants.' }
}

function Summary({ id, r, fileName }: { id: string; r: CanonicalReport; fileName: string | null }) {
  const [viewer, setViewer] = useState<'pdf' | 'json' | null>(null)
  const h = verdict(r)
  const next = nextStep(r)
  const p = profileInfo(r.profile_id)
  const tone = COMPLIANCE[r.compliance_status ?? 'NOT_EVALUATED'].tone
  const opinion = amountsOpinion(r)

  return (
    <article className="panel overflow-hidden" aria-labelledby="synth">
      <div className={clsx('h-1', tone === 'ok' ? 'bg-ok' : tone === 'err' ? 'bg-err' : 'hatch bg-neutral-soft')} aria-hidden />
      <div className="grid gap-6 p-5 sm:p-6 lg:grid-cols-[1.5fr_1fr]">
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
            <span>{r.document_type === 'CreditNote' ? 'Avoir' : r.document_type === 'Invoice' ? 'Facture' : 'Document'}</span>
            <span aria-hidden>·</span>
            <span className="num">{dateLong(r.date_validation)}</span>
          </p>
          <h3 id="synth" className="mt-1 text-xl font-semibold [overflow-wrap:anywhere]">
            {r.facture_id && r.facture_id !== 'INCONNU' ? r.facture_id : 'Numéro non lu'}
          </h3>
          {fileName && (
            <p className="mt-1 text-sm text-ink-2 [overflow-wrap:anywhere]">
              Fichier : <span className="font-mono">{fileName}</span>
            </p>
          )}
          <div className="mt-5">
            <ComplianceBadge status={r.compliance_status} size="lg" />
          </div>
          <p className="mt-3 text-md font-semibold leading-snug">{h.title}</p>
          <p className="mt-1 max-w-prose text-sm text-ink-2">{h.sub}</p>
          {p && (
            <p className="mt-5 text-sm">
              <span className="text-muted">Format reconnu : </span>
              <span className="font-semibold">{p.name}</span>
            </p>
          )}
        </div>
        <div className="flex flex-col gap-4">
          {opinion && (
            <div className={clsx('rounded-lg border p-4', opinion.tone === 'prio' ? 'border-prio-line bg-prio-soft' : opinion.tone === 'ok' ? 'border-ok-line bg-ok-soft' : 'border-line bg-surface-2')}>
              <p className="text-xs font-bold text-ink-2">Avis sur les montants</p>
              <p className="mt-1.5 text-sm font-semibold">{opinion.text}</p>
              <button type="button" onClick={() => go('analyse')} className="mt-2 inline-flex cursor-pointer items-center gap-1 text-sm font-semibold text-primary-ink hover:underline dark:text-primary">
                Voir le détail <ArrowRight className="size-3.5" aria-hidden />
              </button>
            </div>
          )}
          <div className="rounded-lg border border-line bg-surface-2 p-4">
            <p className="text-xs font-bold text-ink-2">Prochaine étape</p>
            <p className="mt-1.5 text-sm">{next.text}</p>
            {next.target && (
              <button type="button" onClick={() => go(next.target!)} className="mt-2 inline-flex cursor-pointer items-center gap-1 text-sm font-semibold text-primary-ink hover:underline dark:text-primary">
                Y aller <ArrowRight className="size-3.5" aria-hidden />
              </button>
            )}
          </div>
        </div>
      </div>
      <dl className="grid grid-cols-2 border-t border-line sm:grid-cols-3 lg:grid-cols-5">
        <KeyFigure label="Numéro de facture" value={r.facture_id && r.facture_id !== 'INCONNU' ? r.facture_id : '—'} mono />
        <KeyFigure label="Format" value={p?.syntax ?? r.syntax ?? '—'} />
        <KeyFigure label="Profil" value={p?.short ?? 'Non reconnu'} />
        <KeyFigure label="Erreurs" value={String(r.nb_erreurs)} tone={r.nb_erreurs ? 'err' : 'ok'} />
        <KeyFigure label="Code statut" value={`${r.code_statut}`} hint={r.statut === 'ACCEPTEE' ? 'Acceptée' : r.statut === 'REJETEE' ? 'Rejetée' : r.statut} tone={r.code_statut === 250 ? 'ok' : 'err'} />
      </dl>
      <div className="border-t border-line px-5 py-5 sm:px-6">
        <ControlTrace report={r} plain />
      </div>
      <div className="flex flex-wrap gap-2 border-t border-line bg-surface-2 px-5 py-4 sm:px-6">
        <Button variant="primary" icon={<FileText className="size-4" aria-hidden />} onClick={() => setViewer('pdf')}>
          Voir le rapport PDF
        </Button>
        <Button icon={<Braces className="size-4" aria-hidden />} onClick={() => setViewer('json')}>
          Voir le rapport JSON
        </Button>
        <Button variant="ghost" icon={<FilePlus2 className="size-4" aria-hidden />} onClick={() => go('valider')}>
          Valider un autre document
        </Button>
      </div>
      <ReportViewer kind={viewer ?? 'pdf'} reportId={id} open={viewer !== null} onOpenChange={(o) => !o && setViewer(null)} />
    </article>
  )
}

function KeyFigure({ label, value, hint, mono, tone }: { label: string; value: string; hint?: string | null; mono?: boolean; tone?: 'ok' | 'err' }) {
  return (
    <div className="min-w-0 border-b border-r border-line px-5 py-4 last:border-r-0 sm:px-6 lg:border-b-0">
      <dt className="text-xs font-semibold text-muted">{label}</dt>
      <dd className={clsx('mt-1 truncate text-md font-bold', mono && 'font-mono text-[15px]', tone === 'err' ? 'text-err-ink' : tone === 'ok' ? 'text-ok-ink' : 'text-ink')} title={value}>
        {value}
        {hint && <span className="ml-1.5 text-sm font-medium text-muted">{hint}</span>}
      </dd>
    </div>
  )
}

function ResultBlock({ id, fileName }: { id: string; fileName: string | null }) {
  const q = useReport(id)
  if (q.isLoading)
    return (
      <div className="space-y-4" aria-busy="true">
        <Skeleton className="h-64" />
      </div>
    )
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const r = q.data!
  return (
    <div className="space-y-8">
      <Summary id={id} r={r} fileName={fileName} />
      {r.erreurs.length > 0 && (
        <section id="detail" className="scroll-mt-20 space-y-3" aria-labelledby="detail-t">
          <h3 id="detail-t" className="text-md font-semibold">
            {r.erreurs.length > 1 ? `Les ${r.erreurs.length} points à corriger` : 'Le point à corriger'}
          </h3>
          <ErrorTable key={id} errors={r.erreurs} />
        </section>
      )}
    </div>
  )
}

/* ------------------------------------------------------------------ avant / après */

function BeforeAfter({ before, after, onOpen, sources }: { before: string; after: string; onOpen: (id: string) => void; sources: Record<string, MirrorSource> }) {
  const a = useReport(before)
  const b = useReport(after)
  const [mirror, setMirror] = useState(false)
  const original = sources[before]
  const corrected = sources[after]
  const runId = b.data?.correction_run_id ?? null
  const canMirror = !!original && (!!corrected || !!runId)

  async function load() {
    if (!original) throw new Error('Le fichier d’origine n’est plus disponible dans cette visite.')
    if (corrected) return { before: original, after: corrected }
    const { filename, blob } = await api.download('xml', runId!)
    return { before: original, after: { name: filename, text: await blob.text() } }
  }
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="max-w-prose">
          <h3 className="text-lg font-bold">Avant et après correction</h3>
          <p className="mt-1 text-sm text-ink-2">
            Le document original et son rapport restent inchangés. Le document corrigé est un nouveau fichier, revalidé entièrement : seul son propre rapport établit son résultat.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => onOpen(before)}>
            Afficher l’original
          </Button>
          <Button size="sm" onClick={() => onOpen(after)}>
            Afficher la version corrigée
          </Button>
        </div>
      </div>
      {canMirror && (
        <section aria-labelledby="miroir-t" className="space-y-2">
          <h4 id="miroir-t" className="text-sm font-semibold">
            La facture entière, avant et après : la partie corrigée est en vert
          </h4>
          <MirrorView
            key={`${before}|${after}`}
            load={load}
            height=""
            action={
              <Button size="sm" icon={<Maximize2 className="size-3.5" aria-hidden />} onClick={() => setMirror(true)}>
                Plein écran
              </Button>
            }
          />
        </section>
      )}
      {a.isError || b.isError ? (
        <ErrorState error={a.error ?? b.error} onRetry={() => (a.refetch(), b.refetch())} />
      ) : !a.data || !b.data ? (
        <Skeleton className="h-72" />
      ) : (
        <Result a={a.data} b={b.data} relation />
      )}
      <XmlMirror open={mirror} onOpenChange={setMirror} load={load} />
    </div>
  )
}

/* ------------------------------------------------------------------ sources */

function SourcesList() {
  const [group, setGroup] = useState<SourceGroup | 'all'>('all')
  const [paused, setPaused] = useState(false)
  const items = SOURCES.filter((s) => group === 'all' || s.group === group)
  const title = (id: SourceGroup) => SOURCE_GROUPS.find((g) => g.id === id)!.title
  // Assez de cartes pour couvrir la largeur, puis une copie identique : le défilement boucle sans saut.
  const lap = Array.from({ length: Math.max(1, Math.ceil(6 / items.length)) }, () => items).flat()
  const card = (s: (typeof SOURCES)[number], i: number, copy: boolean) => (
    <li key={`${copy ? 'c' : 'o'}${i}`} className="source-card panel flex w-[19rem] shrink-0 flex-col p-5 sm:w-[21rem]" aria-hidden={copy || undefined}>
      <div className="flex items-start gap-3">
        <span className="source-icon grid size-9 shrink-0 place-items-center rounded-md bg-primary-soft text-primary-ink" aria-hidden>
          <Landmark className="size-4" />
        </span>
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{s.org}</p>
          <p className="mt-0.5 font-semibold leading-snug">{s.name}</p>
        </div>
      </div>
      <p className="mt-3 flex-1 text-sm text-ink-2">{s.role}</p>
      <div className="mt-3 flex flex-wrap gap-1.5">
        <Badge size="sm">{title(s.group)}</Badge>
        {s.used.map((u) => (
          <Badge key={u} size="sm" tone="primary">
            {u}
          </Badge>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
        <span className="text-xs text-muted">{s.version}</span>
        <a href={s.url} target="_blank" rel="noreferrer noopener" tabIndex={copy ? -1 : undefined} className="link inline-flex items-center gap-1.5 text-sm font-semibold">
          {s.host} <ExternalLink className="size-3.5" aria-hidden />
          <span className="sr-only">(nouvel onglet)</span>
        </a>
      </div>
    </li>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Filtrer les sources" className="flex flex-wrap gap-1.5">
          {[{ id: 'all' as const, title: 'Toutes' }, ...SOURCE_GROUPS].map((g) => (
            <button
              key={g.id}
              type="button"
              aria-pressed={group === g.id}
              onClick={() => setGroup(g.id)}
              className={clsx(
                'h-8 cursor-pointer rounded-full border px-3 text-sm font-medium transition-colors duration-1',
                group === g.id ? 'border-primary bg-primary text-primary-on' : 'border-line bg-surface text-ink-2 hover:border-line-strong hover:text-ink',
              )}
            >
              {g.title}
            </button>
          ))}
        </div>
        <Button size="sm" variant="ghost" className="ml-auto" icon={paused ? <Play className="size-3.5" aria-hidden /> : <Pause className="size-3.5" aria-hidden />} onClick={() => setPaused(!paused)}>
          {paused ? 'Reprendre le défilement' : 'Mettre en pause'}
        </Button>
      </div>
      {group !== 'all' && <p className="text-sm text-muted">{SOURCE_GROUPS.find((g) => g.id === group)!.lead}</p>}
      <div className={clsx('marquee', paused && 'is-paused')} style={{ '--marquee-duration': `${lap.length * 7}s` } as CSSProperties}>
        <ul key={group} className="marquee-track flex w-max gap-4 py-2" aria-label="Sources officielles">
          {lap.map((s, i) => card(s, i, i >= items.length))}
          {lap.map((s, i) => card(s, i + lap.length, true))}
        </ul>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ page */

/** Lecture locale du fichier choisi (mémoire seulement), avec repli pour les navigateurs sans Blob.text(). */
function readText(file: File): Promise<string> {
  if (typeof file.text === 'function') return file.text()
  return new Promise((resolve, reject) => {
    const r = new FileReader()
    r.onload = () => resolve(String(r.result ?? ''))
    r.onerror = () => reject(r.error)
    r.readAsText(file)
  })
}

export default function Visitor() {
  const [visits, setVisits] = useState<Visit[]>([])
  const [current, setCurrent] = useState<string | null>(null)
  const [pair, setPair] = useState<{ before: string; after: string } | null>(null)
  // Copie des fichiers de la visite (mémoire seulement), pour la vue côte à côte.
  const [sources, setSources] = useState<Record<string, MirrorSource>>({})
  const report = useReport(current ?? undefined)
  const r = report.data
  const visit = visits.find((v) => v.id === current) ?? null

  useEffect(() => {
    document.title = 'EDI Validator · Validation de factures électroniques'
  }, [])

  function show(id: string, scrollTo = 'resultat') {
    setCurrent(id)
    setTimeout(() => go(scrollTo), 80)
  }

  function keep(id: string, file: File) {
    readText(file)
      .then((text) => {
        setSources((s) => ({ ...s, [id]: { name: file.name, text } }))
        const e = history.get(id)
        if (e) history.add({ ...e, text })
      })
      .catch(() => {
        /* lecture impossible : seule la vue côte à côte est indisponible */
      })
  }

  function validated(id: string, fileName: string, file: File) {
    history.add({ id, fileName, relation: 'ORIGINAL', parentId: null })
    keep(id, file)
    setVisits((v) => [{ id, fileName, label: fileName, relation: 'ORIGINAL' as const }, ...v.filter((x) => x.id !== id)])
    setPair(null)
    show(id)
  }

  function revalidated(after: string, fileName?: string, file?: File, scroll = true) {
    if (!current) return
    const parent = visits.find((v) => v.id === current)
    const name = fileName ?? (parent ? parent.fileName.replace(/\.xml$/i, '.corrige.xml') : 'document corrigé')
    history.add({ id: after, fileName: name, relation: 'CORRECTION', parentId: current })
    if (file) keep(after, file)
    setVisits((v) => [{ id: after, fileName: name, label: 'Version corrigée', relation: 'CORRECTION' as const }, ...v.filter((x) => x.id !== after)])
    setPair({ before: current, after })
    if (fileName && scroll) setTimeout(() => go('comparaison'), 120)
  }

  // Le résumé renvoyé par le service alimente l'historique ; un rapport introuvable y est signalé.
  useEffect(() => {
    if (current && r) history.update(current, { summary: summaryOf(r), gone: false })
  }, [current, r])
  useEffect(() => {
    if (current && report.error instanceof ApiError && report.error.status === 404) history.update(current, { gone: true })
  }, [current, report.error])

  /** Rouvre une validation précédente : rapport relu au service, texte XML repris de l'appareil s'il y a été gardé. */
  function reopen(e: HistoryEntry) {
    const all = [e, ...[e.parentId ? history.get(e.parentId) : undefined].filter((x): x is HistoryEntry => !!x)]
    const child = e.relation === 'ORIGINAL' ? history.list().find((x) => x.parentId === e.id && !x.gone) : undefined
    if (child) all.push(child)
    setSources((s) => ({ ...s, ...Object.fromEntries(all.filter((x) => x.text).map((x) => [x.id, { name: x.fileName, text: x.text! }])) }))
    setVisits((v) => [
      ...all.map((x) => ({ id: x.id, fileName: x.fileName, label: x.relation === 'CORRECTION' ? 'Version corrigée' : x.fileName, relation: x.relation })),
      ...v.filter((y) => !all.some((x) => x.id === y.id)),
    ])
    setPair(e.relation === 'CORRECTION' && e.parentId && all.some((x) => x.id === e.parentId) ? { before: e.parentId, after: e.id } : child ? { before: e.id, after: child.id } : null)
    show(e.id)
  }

  const parentOfCurrent = pair && current === pair.after ? pair.before : null
  const active = useActiveSection()

  return (
    <div className="min-h-dvh lg:pl-64">
      <a href="#valider" className="sr-only z-[70] rounded-md bg-primary px-4 py-2 font-semibold text-primary-on focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Aller au contenu
      </a>
      <Sidebar active={active} />
      <TopBar active={active} document={visit?.fileName ?? null} />

      <main className="mx-auto max-w-[72rem] space-y-12 px-4 pb-20 pt-8 sm:px-6 lg:px-8">
        <Intro />

        <Section
          id="valider"
          title="Valider une facture électronique"
          lead="Déposez votre facture ou votre avoir au format XML : nous vous disons s’il est correct et, sinon, quoi corriger."
        >
          <ValidationPanel onValidated={validated} />
        </Section>

        <Section
          id="resultat"
          title="Résultat"
          lead="Le verdict sur votre document, les points à corriger s’il y en a, et le rapport complet à consulter."
          aside={
            visits.length > 1 ? (
              <label className="flex items-center gap-2 text-sm">
                <span className="text-muted">Document affiché</span>
                <select className="field h-9 w-auto py-0" value={current ?? ''} onChange={(e) => setCurrent(e.target.value)}>
                  {visits.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.relation === 'CORRECTION' ? `${v.label} · ${v.fileName}` : v.fileName}
                    </option>
                  ))}
                </select>
              </label>
            ) : undefined
          }
        >
          {current ? <ResultBlock id={current} fileName={visit?.fileName ?? null} /> : <Waiting>Le résultat s’affichera ici dès qu’un document aura été validé.</Waiting>}
        </Section>

        <Section
          id="corrections"
          title="Correction assistée"
          lead="Le site prépare la correction de chaque erreur, avec sa solution XML, produit aussitôt la version corrigée et vous la montre en miroir de l’original. Votre fichier d’origine n’est jamais modifié."
        >
          <div className="space-y-8">
            {!current ? (
              <Waiting>Les corrections proposées pour votre document apparaîtront ici.</Waiting>
            ) : !r ? (
              <Skeleton className="h-40" />
            ) : (
              <CorrectionsTab
                key={current}
                reportId={current}
                report={r}
                parentId={parentOfCurrent}
                onOpenReport={(id) => show(id)}
                onRevalidated={(id) => revalidated(id)}
                source={sources[current]}
                onGenerated={(id, name, file) => revalidated(id, name, file, false)}
                generated={!!pair && pair.before === current}
              />
            )}
            {pair && (
              <div id="comparaison" className="panel scroll-mt-20 p-5 sm:p-6">
                <BeforeAfter before={pair.before} after={pair.after} onOpen={(id) => show(id)} sources={sources} />
              </div>
            )}
            {current && r && r.compliance_status !== 'COMPLIANT' && !r.corrections_appliquees?.length && (
              <UploadCorrected
                key={`${current}|${sources[current] ? 'file' : 'none'}`}
                profileId={r.profile_id}
                source={sources[current]}
                errors={r.erreurs}
                onValidated={(id, name, file) => revalidated(id, name, file)}
              />
            )}
          </div>
        </Section>

        <Section
          id="historique"
          title="Historique"
          lead="Les documents que vous avez validés depuis ce navigateur, sans compte ni connexion. Rouvrez-en un pour revoir son résultat et ses corrections."
        >
          <HistoryList current={current} onOpen={reopen} />
        </Section>

        <Section
          id="analyse"
          title="Analyse des montants"
          lead="Un avis complémentaire sur les montants : ressemblent-ils à ceux d’une facture habituelle ? Cet avis ne change jamais le résultat de la validation."
          aside={
            <Badge tone="prio" size="sm" icon={<ChartColumn className="size-3.5" aria-hidden />}>
              Analyse statistique, indépendante de la conformité
            </Badge>
          }
        >
          {!current ? <Waiting>L’analyse de votre document apparaîtra ici.</Waiting> : !r ? <Skeleton className="h-40" /> : <PlainAnalysis report={r} />}
        </Section>

        <Section id="sources" title="Sources et référentiels" lead="Les normes officielles de la facturation électronique sur lesquelles s’appuie le service.">
          <SourcesList />
        </Section>
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-[72rem] flex-col gap-2 px-4 py-5 text-xs text-muted sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <p>EDI Validator · contrôle de factures électroniques XML (UBL 2.1, CII D16B). Aucun compte, aucune reconnaissance de texte.</p>
          <p>
            {visits.length > 0 && <Badge size="sm">{visits.length} validation{visits.length > 1 ? 's' : ''} pendant cette visite</Badge>}
          </p>
        </div>
      </footer>
      <span className="sr-only" aria-live="polite">
        {r ? `Résultat affiché : ${r.facture_id ?? 'document'} validé le ${dateTime(r.date_validation)}` : ''}
      </span>
    </div>
  )
}
