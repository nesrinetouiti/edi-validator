import clsx from 'clsx'
import { Check, FileCode2, FileX2, FlaskConical, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { useEffect, useId, useRef, useState, type DragEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import type { ProfileId } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Badge, Button } from '@/components/ui/core'
import { SCENARIOS, scenarioMeta } from '@/demo/scenarios'
import { useDemo } from '@/demo/store'
import { bytes } from '@/lib/format'
import { PROFILES } from '@/lib/labels'
import { useHealth } from '@/lib/queries'

interface Picked {
  name: string
  size: number
  sample: boolean
}

const STEPS = ['Vérification du fichier', 'Identification du document', 'Contrôle de structure (XSD)', 'Contrôles métier', 'Analyse des anomalies', 'Préparation du rapport']

export default function NewValidation() {
  const nav = useNavigate()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const mode = useDemo((s) => s.mode)
  const caps = useDemo((s) => s.caps)
  const health = useHealth()
  const [file, setFile] = useState<Picked | null>(null)
  const [scenario, setScenario] = useState<string>(SCENARIOS[0].key)
  const [target, setTarget] = useState<ProfileId | 'auto'>('auto')
  const [refused, setRefused] = useState<string | null>(null)
  const [drag, setDrag] = useState(false)
  const [running, setRunning] = useState<number | null>(null)
  const [error, setError] = useState<unknown>(null)
  const input = useRef<HTMLInputElement>(null)
  const limitMb = mode === 'public' ? 10 : 120
  const steps = caps.ai ? STEPS : STEPS.filter((s) => s !== 'Analyse des anomalies')
  const fileHint = useId()

  useEffect(() => {
    const s = params.get('exemple')
    if (s) pickSample(s)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function pickSample(key: string) {
    const m = scenarioMeta(key)
    setScenario(m.key)
    setFile({ name: m.file, size: 6200 + m.file.length * 211, sample: true })
    setTarget(m.target ?? 'auto')
    setRefused(null)
    setError(null)
  }

  function accept(f: File | undefined) {
    setError(null)
    if (!f) return
    const lower = f.name.toLowerCase()
    if (!lower.endsWith('.xml')) {
      setRefused(lower.endsWith('.pdf') ? 'Les fichiers PDF ne sont pas acceptés en entrée : le service valide uniquement des documents XML. Le rapport PDF, lui, est disponible après la validation.' : 'Seuls les fichiers XML (.xml) sont acceptés. Images, archives et fichiers scannés ne sont pas pris en charge.')
      return
    }
    if (f.size > limitMb * 1024 * 1024) {
      setRefused(`Ce fichier dépasse la taille maximale de ${limitMb} Mio acceptée par le service.`)
      return
    }
    setRefused(null)
    setFile({ name: f.name, size: f.size, sample: false })
  }

  async function run() {
    if (!file) return
    setError(null)
    for (let i = 0; i < steps.length; i++) {
      setRunning(i)
      await new Promise((r) => setTimeout(r, i === 2 || i === 3 ? 520 : 300))
    }
    try {
      const res = await api.validate({ name: file.name, size: file.size }, target === 'auto' ? null : target, scenario)
      qc.invalidateQueries()
      nav(`/rapports/${res.report_id}`, { state: { fresh: true, sample: file.sample } })
    } catch (e) {
      setError(e)
      setRunning(null)
    }
  }

  const corrections = health.data?.checks.corrections
  const capList = [
    { name: 'Validation XSD avancée', on: caps.xsdAdvanced, text: 'Classe chaque erreur de structure, situe la zone de la facture concernée et propose un extrait XML indicatif.' },
    { name: 'Correction assistée', on: !!corrections?.enabled, text: corrections?.apply_enabled ? 'Propose des corrections de structure ; vous décidez de les appliquer, puis le document corrigé est revalidé.' : 'Propose des corrections de structure à reporter vous-même ; l’application automatique n’est pas activée.' },
    { name: 'Analyse des anomalies', on: caps.ai, text: 'Compare le document à des familles d’anomalies apprises et signale une priorité d’examen, sans modifier la conformité.' },
    { name: 'Explication des résultats', on: caps.ai && caps.aiExplanations, text: 'Montre quelles caractéristiques ont pesé dans le signal du modèle.' },
  ]

  if (running !== null)
    return (
      <div className="mx-auto max-w-2xl">
        <div className="panel p-6 sm:p-8" aria-live="polite">
          <p className="font-mono text-sm text-ink-2">{file?.name}</p>
          <h2 className="mt-1 text-xl font-bold">Validation en cours</h2>
          <p className="mt-1 text-sm text-muted">{steps[running]}…</p>
          <div className="indeterminate mt-5 h-1 rounded-full bg-surface-3" role="progressbar" aria-label="Validation en cours" aria-valuetext={steps[running]} />
          <ol className="mt-6 space-y-3">
            {steps.map((s, i) => (
              <li key={s} className="flex items-center gap-3 text-sm">
                <span className={clsx('grid size-6 place-items-center rounded-full border-2 transition-colors duration-2', i < running ? 'border-ok bg-ok text-white dark:text-ground' : i === running ? 'border-teal text-teal' : 'border-line-strong text-transparent')}>
                  {i < running ? <Check className="size-3.5" strokeWidth={3} aria-hidden /> : i === running ? <span className="size-2 animate-pulse rounded-full bg-teal motion-reduce:animate-none" /> : null}
                </span>
                <span className={i <= running ? 'font-semibold text-ink' : 'text-muted'}>{s}</span>
              </li>
            ))}
          </ol>
          <p className="mt-6 flex gap-2 rounded-md border border-dashed border-warn-line bg-warn-soft p-3 text-xs text-warn-ink">
            <FlaskConical className="size-4 shrink-0" aria-hidden />
            Étapes simulées pour la démonstration. Le service renvoie le résultat en une seule réponse : l’intégration affichera l’étape en cours sans pourcentage inventé. En mode public, une file d’attente peut prolonger l’attente jusqu’à 30 secondes.
          </p>
        </div>
      </div>
    )

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]">
      <div className="space-y-8">
        <header>
          <h2 className="text-2xl font-extrabold tracking-[-0.025em]">Valider un document</h2>
          <p className="mt-1 max-w-prose text-ink-2">Déposez une facture ou un avoir XML. Le résultat indique ce qui a été contrôlé, chaque écart trouvé et comment le corriger.</p>
        </header>

        {/* 1. Document */}
        <section aria-labelledby="s1" className="space-y-3">
          <h3 id="s1" className="flex items-center gap-2.5 text-md font-bold">
            <StepNum n={1} done={!!file} /> Document
          </h3>
          {!file ? (
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDrag(true)
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e: DragEvent) => {
                e.preventDefault()
                setDrag(false)
                accept(e.dataTransfer.files[0])
              }}
              className={clsx(
                'relative flex flex-col items-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors duration-2',
                drag ? 'border-teal bg-teal-soft' : 'border-line-strong bg-surface hover:border-ink-2',
              )}
            >
              <DropArt active={drag} />
              <p className="mt-4 text-md font-bold">Déposez votre fichier XML ici</p>
              <p id={fileHint} className="mt-1 text-sm text-muted">
                Facture ou avoir UBL 2.1, ou facture CII D16B · {limitMb} Mio au plus{mode === 'public' ? ' (mode public)' : ''}
              </p>
              <Button variant="primary" className="mt-5" icon={<UploadCloud className="size-4" aria-hidden />} onClick={() => input.current?.click()} aria-describedby={fileHint}>
                Choisir un fichier
              </Button>
              <input ref={input} type="file" accept=".xml,application/xml,text/xml" className="sr-only" tabIndex={-1} aria-hidden onChange={(e) => accept(e.target.files?.[0])} />
            </div>
          ) : (
            <div className="panel flex flex-wrap items-center gap-4 p-4">
              <span className="grid size-11 place-items-center rounded-lg bg-teal-soft text-teal-ink">
                <FileCode2 className="size-5" aria-hidden />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate font-mono text-sm font-medium">{file.name}</p>
                <p className="num text-xs text-muted">
                  XML · {bytes(file.size)} {file.sample && '· fichier d’exemple de la démonstration'}
                </p>
              </div>
              <div className="flex gap-1">
                <Button size="sm" variant="ghost" icon={<RefreshCw className="size-3.5" aria-hidden />} onClick={() => (file.sample ? setFile(null) : input.current?.click())}>
                  Remplacer
                </Button>
                <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" aria-hidden />} onClick={() => setFile(null)}>
                  Retirer
                </Button>
              </div>
              <input ref={input} type="file" accept=".xml,application/xml,text/xml" className="sr-only" tabIndex={-1} aria-hidden onChange={(e) => accept(e.target.files?.[0])} />
            </div>
          )}
          {refused && (
            <div role="alert" className="flex gap-3 rounded-lg border border-err-line bg-err-soft p-4 text-sm text-err-ink">
              <FileX2 className="mt-0.5 size-4 shrink-0" aria-hidden />
              <p>{refused}</p>
            </div>
          )}
          <p className="text-xs text-muted">Non pris en charge : PDF, images, documents scannés (pas de reconnaissance de texte), archives, Factur-X.</p>

          {/* Simulation : choix du résultat de démonstration */}
          <div className="rounded-lg border border-dashed border-warn-line bg-surface p-4">
            <p className="flex items-center gap-2 text-sm font-bold text-warn-ink">
              <FlaskConical className="size-4" aria-hidden /> {file && !file.sample ? 'Résultat à simuler pour votre fichier' : 'Fichiers d’exemple de la démonstration'}
            </p>
            {file && !file.sample ? (
              <>
                <p className="mt-1 text-xs text-muted">Le prototype n’analyse pas votre fichier et ne le conserve pas : choisissez le résultat de démonstration à afficher.</p>
                <select aria-label="Résultat de démonstration" className="field mt-3" value={scenario} onChange={(e) => setScenario(e.target.value)}>
                  {SCENARIOS.map((s) => (
                    <option key={s.key} value={s.key}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </>
            ) : (
              <ul className="mt-3 grid gap-1.5 sm:grid-cols-2">
                {SCENARIOS.map((s) => (
                  <li key={s.key}>
                    <button type="button" onClick={() => pickSample(s.key)} className={clsx('w-full cursor-pointer rounded-md border px-3 py-2 text-left transition-colors', file?.sample && scenario === s.key ? 'border-teal bg-teal-soft' : 'border-line hover:border-line-strong hover:bg-surface-2')}>
                      <span className="block text-sm font-semibold">{s.label}</span>
                      <span className="block text-xs text-muted">{s.hint}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        {/* 2. Profil */}
        <section aria-labelledby="s2" className="space-y-3">
          <h3 id="s2" className="flex items-center gap-2.5 text-md font-bold">
            <StepNum n={2} done /> Profil de contrôle
          </h3>
          <p className="max-w-prose text-sm text-ink-2">Sans choix, le service identifie le profil à partir des marqueurs du document, sans jamais appliquer un profil par défaut. Un document AIFE (Chorus Pro) doit être désigné explicitement.</p>
          <div role="radiogroup" aria-labelledby="s2" className="grid gap-2">
            <ProfileOption checked={target === 'auto'} onSelect={() => setTarget('auto')} title="Détection automatique" badge={<Badge tone="teal" size="sm">Recommandé</Badge>} lines={['Pour les profils EN 16931, Peppol et CII. Si le profil n’est pas reconnu, le document est déclaré « non évalué ».']} />
            <div className="grid gap-2 md:grid-cols-2">
              {PROFILES.map((p) => (
                <ProfileOption
                  key={p.id}
                  checked={target === p.id}
                  onSelect={() => setTarget(p.id)}
                  title={p.name}
                  badge={<Badge size="sm">{p.docType}</Badge>}
                  lines={[`${p.syntax} · ${p.coverage}`, p.explicitOnly ? 'À choisir explicitement : jamais reconnu automatiquement' : p.autoDetect]}
                  warn={p.explicitOnly}
                />
              ))}
            </div>
          </div>
          <p className="text-xs text-muted">Les six profils sont partiellement pris en charge : seules les règles implémentées sont contrôlées, et le rapport indique lesquelles.</p>
        </section>

        {/* 3. Contrôles inclus */}
        <section aria-labelledby="s3" className="space-y-3">
          <h3 id="s3" className="flex items-center gap-2.5 text-md font-bold">
            <StepNum n={3} done /> Contrôles inclus
          </h3>
          <p className="max-w-prose text-sm text-ink-2">La structure XSD et les règles métier du profil sont toujours contrôlées. Les fonctions avancées ci-dessous sont réglées par la configuration du service, pas document par document.</p>
          <ul className="panel divide-y divide-line">
            {capList.map((c) => (
              <li key={c.name} className="flex items-start gap-4 px-4 py-3.5">
                <span className={clsx('mt-0.5 grid size-5 shrink-0 place-items-center rounded-full', c.on ? 'bg-ok text-white dark:text-ground' : 'border border-dashed border-neutral text-neutral')} aria-hidden>
                  {c.on ? <Check className="size-3" strokeWidth={3} /> : <span className="h-px w-2 bg-current" />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-bold">
                    {c.name} <span className={clsx('ml-1.5 text-xs font-semibold', c.on ? 'text-ok-ink' : 'text-muted')}>{c.on ? 'activée sur ce service' : 'désactivée sur ce service'}</span>
                  </p>
                  <p className="text-sm text-ink-2">{c.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        {error !== null && <ErrorState error={error} onRetry={run} />}
      </div>

      {/* Récapitulatif */}
      <aside className="lg:sticky lg:top-24 lg:self-start">
        <div className="panel p-5">
          <p className="text-md font-bold">Récapitulatif</p>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-muted">Document</dt>
              <dd className="truncate font-mono text-[13px] font-medium">{file?.name ?? 'Aucun fichier choisi'}</dd>
            </div>
            <div>
              <dt className="text-muted">Profil</dt>
              <dd className="font-semibold">{target === 'auto' ? 'Détection automatique' : PROFILES.find((p) => p.id === target)?.name}</dd>
            </div>
            <div>
              <dt className="text-muted">Fonctions avancées</dt>
              <dd className="font-semibold">{capList.filter((c) => c.on).length} sur 4 activées</dd>
            </div>
          </dl>
          <Button variant="primary" size="lg" className="mt-5 w-full" disabled={!file} onClick={run}>
            Lancer la validation
          </Button>
          {!file && <p className="mt-2 text-center text-xs text-muted">Choisissez d’abord un fichier XML.</p>}
        </div>
      </aside>
    </div>
  )
}

function StepNum({ n, done }: { n: number; done?: boolean }) {
  return <span className={clsx('num grid size-6 place-items-center rounded-full text-xs font-bold', done ? 'bg-night text-night-ink' : 'border-2 border-line-strong text-muted')}>{n}</span>
}

function ProfileOption({ checked, onSelect, title, badge, lines, warn }: { checked: boolean; onSelect: () => void; title: string; badge?: React.ReactNode; lines: string[]; warn?: boolean }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={checked}
      onClick={onSelect}
      className={clsx('flex w-full cursor-pointer items-start gap-3 rounded-lg border bg-surface p-3.5 text-left transition-[border-color,box-shadow] duration-1', checked ? 'border-teal shadow-[0_0_0_1px_var(--teal)]' : 'border-line hover:border-line-strong')}
    >
      <span className={clsx('mt-0.5 grid size-[18px] shrink-0 place-items-center rounded-full border-2', checked ? 'border-teal' : 'border-field')} aria-hidden>
        {checked && <span className="size-2 rounded-full bg-teal" />}
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold">{title}</span>
          {badge}
        </span>
        {lines.map((l, i) => (
          <span key={l} className={clsx('mt-0.5 block text-xs', i === 1 && warn ? 'font-semibold text-warn-ink' : 'text-muted')}>
            {l}
          </span>
        ))}
      </span>
    </button>
  )
}

/** Illustration de la zone de dépôt : trois rails de données convergeant vers le document, dans la grammaire du logo. */
function DropArt({ active }: { active: boolean }) {
  return (
    <svg viewBox="0 0 120 64" className="h-16 w-[120px]" aria-hidden>
      <g fill="none" strokeLinecap="round" strokeWidth="2.4" className={clsx('transition-colors duration-2', active ? 'text-teal' : 'text-line-strong')} stroke="currentColor">
        <path d="M8 16h26c8 0 10 6 14 12" strokeDasharray="3 5" />
        <path d="M8 32h40" strokeDasharray="3 5" />
        <path d="M8 48h26c8 0 10-6 14-12" strokeDasharray="3 5" />
      </g>
      <rect x="54" y="8" width="40" height="48" rx="6" fill="var(--surface)" stroke={active ? 'var(--teal)' : 'var(--line-strong)'} strokeWidth="2" />
      <g fill="none" stroke="var(--ink-2)" strokeLinecap="round" strokeWidth="2.4">
        <path d="M74 20h-9v20h3M65 30h7" />
        <path d="m68 40 3 3 7-8" stroke="var(--teal)" />
      </g>
    </svg>
  )
}
