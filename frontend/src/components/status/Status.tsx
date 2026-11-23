import clsx from 'clsx'
import { CircleCheck, CircleDashed, CircleX } from 'lucide-react'
import type { CanonicalReport, ComplianceStatus, Severity } from '@/api/contracts'
import { COMPLIANCE, priorityContext, SEVERITY } from '@/lib/labels'
import { Badge } from '@/components/ui/core'

const COMPLIANCE_ICON = { COMPLIANT: CircleCheck, NON_COMPLIANT: CircleX, NOT_EVALUATED: CircleDashed }

/** Statut déterministe : icône + libellé, jamais la couleur seule. « Non évalué » n'emprunte jamais le vert. */
export function ComplianceBadge({ status, long, size = 'md' }: { status: ComplianceStatus | null | undefined; long?: boolean; size?: 'sm' | 'md' | 'lg' }) {
  const s = status ?? 'NOT_EVALUATED'
  const Icon = COMPLIANCE_ICON[s]
  return (
    <Badge tone={COMPLIANCE[s].tone} size={size} icon={<Icon className={size === 'lg' ? 'size-[18px]' : 'size-3.5'} aria-hidden strokeWidth={2.2} />}>
      {long ? COMPLIANCE[s].long : COMPLIANCE[s].label}
    </Badge>
  )
}

/** Barres de signal : la priorité d'examen se lit par le nombre de barres, dans une teinte propre (prune). */
export function SignalBars({ level, className }: { level: number; className?: string }) {
  return (
    <svg viewBox="0 0 16 14" className={clsx('size-3.5 shrink-0', className)} aria-hidden>
      {[0, 1, 2, 3].map((i) => (
        <rect key={i} x={i * 4} y={10 - i * 3} width="2.6" height={4 + i * 3} rx="1" fill="currentColor" opacity={i < level ? 1 : 0.25} />
      ))}
    </svg>
  )
}

/** Priorité d'examen fournie par le service ; qualifiée quand les contrôles n'ont pas été menés jusqu'au bout. */
export function PriorityBadge({ severity, size = 'md', report }: { severity: Severity | null | undefined; size?: 'sm' | 'md' | 'lg'; report?: CanonicalReport }) {
  if (!severity) return <span className="text-sm text-muted">Aucune priorité calculée</span>
  const s = SEVERITY[severity]
  const q = report ? priorityContext(report).qualifier : null
  return (
    <Badge tone="prio" size={size} icon={<SignalBars level={s.bars} />}>
      {s.label}
      {q && <span className="font-medium"> · {q}</span>}
    </Badge>
  )
}

/* ---------------------------------------------------------------- Piste de contrôle (signature) */

export type StepState = 'passed' | 'failed' | 'stopped' | 'off' | 'signal' | 'unavailable'
export interface TraceStep {
  key: string
  label: string
  state: StepState
  note: string
}

/**
 * Traduit les champs du rapport en étapes affichées. Aucune décision de conformité n'est prise ici :
 * chaque état recopie un champ fourni par le serveur (processing_status, xsd_status, ruleset_used, erreurs,
 * analyse_ia).
 */
export function traceSteps(r: CanonicalReport): TraceStep[] {
  const inputRejected = r.processing_status === 'INPUT_REJECTED'
  const unknown = r.processing_status === 'UNKNOWN_PROFILE' || !r.profile_id
  const xsd = r.xsd_status
  const rulesRan = r.ruleset_used.length > 0
  const businessErrors = r.erreurs.filter((e) => e.niveau === 'REGLE METIER').length
  const incompatible = r.erreurs.some((e) => e.code === 'RULESET_INCOMPATIBLE')
  const ai = r.analyse_ia
  return [
    { key: 'file', label: 'Fichier', state: inputRejected ? 'failed' : 'passed', note: inputRejected ? 'Refusé à l’entrée' : 'XML reçu et lu sans risque' },
    { key: 'profile', label: 'Identification', state: inputRejected ? 'stopped' : unknown ? 'failed' : 'passed', note: unknown ? 'Profil non reconnu' : 'Profil et type reconnus' },
    {
      key: 'xsd',
      label: 'Structure XSD',
      state: xsd === 'PASSED' ? 'passed' : xsd === 'FAILED' ? 'failed' : 'stopped',
      note: xsd === 'PASSED' ? 'Conforme au schéma' : xsd === 'FAILED' ? `${r.nb_erreurs} écart${r.nb_erreurs > 1 ? 's' : ''} de structure` : 'Non exécutée',
    },
    {
      key: 'rules',
      label: 'Règles métier',
      state: rulesRan ? (businessErrors ? 'failed' : 'passed') : 'stopped',
      note: rulesRan
        ? businessErrors
          ? `${businessErrors} violation${businessErrors > 1 ? 's' : ''}`
          : `${r.portee_validation?.regles_evaluees ?? 'Toutes les'} règles sans violation`
        : incompatible
          ? 'Non évaluées : version incompatible'
          : 'Non exécutées',
    },
    {
      key: 'ai',
      label: 'Analyse des anomalies',
      state: !ai ? 'off' : ai.disponible ? 'signal' : 'unavailable',
      note: !ai ? 'Désactivée sur ce service' : ai.disponible ? (ai.alerte ? 'Signal : à examiner' : 'Aucun signal particulier') : 'Indisponible pour ce document',
    },
    { key: 'report', label: 'Rapport', state: 'passed', note: 'JSON et PDF disponibles' },
  ]
}

const NODE: Record<StepState, { ring: string; fill: string; sr: string }> = {
  passed: { ring: 'border-ok bg-ok', fill: 'text-white dark:text-ground', sr: 'réussi' },
  failed: { ring: 'border-err bg-err', fill: 'text-white dark:text-ground', sr: 'en échec' },
  stopped: { ring: 'border-dashed border-neutral bg-surface', fill: 'text-neutral', sr: 'non exécuté' },
  off: { ring: 'border-dotted border-line-strong bg-surface', fill: 'text-muted', sr: 'désactivé' },
  signal: { ring: 'border-prio bg-prio-soft', fill: 'text-prio', sr: 'signal disponible' },
  unavailable: { ring: 'border-dashed border-prio-line bg-surface', fill: 'text-prio', sr: 'indisponible' },
}

function NodeGlyph({ state }: { state: StepState }) {
  const cls = 'size-3'
  if (state === 'passed')
    return (
      <svg viewBox="0 0 12 12" className={cls} aria-hidden>
        <path d="m2.5 6.2 2.3 2.3 4.7-5" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  if (state === 'failed')
    return (
      <svg viewBox="0 0 12 12" className={cls} aria-hidden>
        <path d="m3.2 3.2 5.6 5.6m0-5.6-5.6 5.6" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
      </svg>
    )
  if (state === 'signal') return <SignalBars level={2} className="size-3" />
  return (
    <svg viewBox="0 0 12 12" className={cls} aria-hidden>
      <path d="M3.5 6h5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  )
}

/** La piste de contrôle : chaque étape réellement exécutée est reliée par un trait plein ; après un arrêt, le trait devient pointillé. */
const PLAIN_NOTE: Record<StepState, string> = { passed: 'Réalisée', failed: 'Échec', stopped: 'Non exécutée', off: 'Désactivée', signal: 'Réalisée', unavailable: 'Indisponible' }

export function ControlTrace({ report, compact, className, plain }: { report: CanonicalReport; compact?: boolean; className?: string; plain?: boolean }) {
  const steps = traceSteps(report).map((s) => (plain ? { ...s, note: PLAIN_NOTE[s.state] } : s))
  const firstStop = steps.findIndex((s) => s.state === 'stopped')
  const summary = steps.map((s) => `${s.label} : ${NODE[s.state].sr}`).join(', ')
  if (compact)
    return (
      <span className={clsx('inline-flex items-center', className)} role="img" aria-label={`Piste de contrôle — ${summary}`}>
        {steps.map((s, i) => (
          <span key={s.key} className="inline-flex items-center">
            {i > 0 && <span className={clsx('h-px w-2', firstStop !== -1 && i >= firstStop ? 'border-t border-dashed border-neutral-line' : 'bg-line-strong')} />}
            <span title={`${s.label} : ${s.note}`} className={clsx('size-2 rounded-full border', NODE[s.state].ring)} />
          </span>
        ))}
      </span>
    )
  return (
    <ol className={clsx('grid grid-cols-2 gap-y-5 sm:grid-cols-3 lg:grid-cols-6', className)} aria-label="Piste de contrôle">
      {steps.map((s, i) => {
        const dashed = firstStop !== -1 && i >= firstStop
        return (
          <li key={s.key} className="relative min-w-0 pr-3">
            <div className="flex items-center">
              <span className={clsx('relative z-10 grid size-6 shrink-0 place-items-center rounded-full border-2', NODE[s.state].ring, NODE[s.state].fill)}>
                <NodeGlyph state={s.state} />
              </span>
              {i < steps.length - 1 && <span aria-hidden className={clsx('ml-1.5 hidden h-0 flex-1 border-t-2 lg:block', dashed || steps[i + 1].state === 'stopped' ? 'border-dashed border-neutral-line' : 'border-line-strong')} />}
            </div>
            <p className="mt-2 text-sm font-bold text-ink">{s.label}</p>
            <p className="text-xs text-muted">
              <span className="sr-only">{NODE[s.state].sr} : </span>
              {s.note}
            </p>
          </li>
        )
      })}
    </ol>
  )
}
