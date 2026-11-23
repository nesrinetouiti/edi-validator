import clsx from 'clsx'
import { Check, FileCode2, FileX2, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { useId, useRef, useState, type DragEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import { ApiError, type ProfileId } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Button } from '@/components/ui/core'
import { useCaps } from '@/lib/caps'
import { bytes } from '@/lib/format'
import { PROFILES } from '@/lib/labels'

/** Factures d'exemple synthétiques du projet (tests/manual_validation), servies par l'interface. */
const SAMPLES = [
  { file: 'facture-peppol-conforme.xml', title: 'Facture Peppol conforme', hint: 'Plusieurs taux de TVA, remise et frais' },
  { file: 'facture-peppol-remise-incoherente.xml', title: 'Remise incohérente', hint: 'Une règle métier Peppol en échec' },
  { file: 'facture-structure-a-corriger.xml', title: 'Structure à corriger', hint: 'Ordre des totaux inversé, correction proposée' },
  { file: 'facture-cii-montants-atypiques.xml', title: 'Facture CII atypique', hint: 'Conforme, montants très élevés' },
  { file: 'avoir-erreurs-multiples.xml', title: 'Avoir avec plusieurs erreurs', hint: 'Incohérences de calcul EN 16931' },
]

const LIMIT_MB = 120

export function ValidationPanel({ onValidated }: { onValidated: (reportId: string, fileName: string) => void }) {
  const qc = useQueryClient()
  const caps = useCaps()
  const [file, setFile] = useState<{ file: File; sample: boolean } | null>(null)
  const [target, setTarget] = useState<ProfileId | 'auto'>('auto')
  const [refused, setRefused] = useState<string | null>(null)
  const [drag, setDrag] = useState(false)
  const [running, setRunning] = useState(false)
  const [loadingSample, setLoadingSample] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  const input = useRef<HTMLInputElement>(null)
  const hint = useId()

  function accept(f: File | undefined, sample = false) {
    setError(null)
    if (!f) return
    const lower = f.name.toLowerCase()
    if (!lower.endsWith('.xml')) {
      setRefused(lower.endsWith('.pdf') ? 'Les fichiers PDF ne sont pas acceptés en entrée : le service valide uniquement des documents XML. Le rapport PDF est fourni après la validation.' : 'Seuls les fichiers XML (.xml) sont acceptés. Images, archives et documents scannés ne sont pas pris en charge.')
      return
    }
    if (f.size === 0) {
      setRefused('Ce fichier est vide.')
      return
    }
    if (f.size > LIMIT_MB * 1024 * 1024) {
      setRefused(`Ce fichier dépasse la taille maximale de ${LIMIT_MB} Mio acceptée par le service.`)
      return
    }
    setRefused(null)
    setFile({ file: f, sample })
  }

  async function pickSample(name: string) {
    setLoadingSample(name)
    try {
      const res = await fetch(`${import.meta.env.BASE_URL}samples/${name}`)
      if (!res.ok) throw new ApiError(res.status, 'SAMPLE_UNAVAILABLE', 'Ce fichier d’exemple est indisponible.', '')
      accept(new File([await res.blob()], name, { type: 'application/xml' }), true)
      setTarget('auto')
    } catch (e) {
      setError(e)
    } finally {
      setLoadingSample(null)
    }
  }

  async function run() {
    if (!file) return
    setError(null)
    setRunning(true)
    try {
      const res = await api.validate(file.file, target === 'auto' ? null : target)
      qc.invalidateQueries()
      onValidated(res.report_id, file.file.name)
    } catch (e) {
      setError(e)
    } finally {
      setRunning(false)
    }
  }

  const advanced = [
    { name: 'Correction assistée', on: caps.corrections },
    { name: 'Analyse des anomalies', on: caps.ai },
    { name: 'Explication du signal', on: caps.ai && caps.aiExplanations },
  ]

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_19rem]">
      <div className="space-y-6">
        <div>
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
                'flex flex-col items-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors duration-2',
                drag ? 'border-teal bg-teal-soft' : 'border-line-strong bg-surface hover:border-ink-2',
              )}
            >
              <span className="grid size-12 place-items-center rounded-xl bg-surface-2 text-ink-2" aria-hidden>
                <UploadCloud className="size-6" />
              </span>
              <p className="mt-4 text-md font-bold">Déposez une facture ou un avoir XML</p>
              <p id={hint} className="mt-1 text-sm text-muted">
                UBL 2.1 ou CII D16B · {LIMIT_MB} Mio au plus · PDF, images et archives refusés
              </p>
              <Button variant="primary" className="mt-5" icon={<UploadCloud className="size-4" aria-hidden />} onClick={() => input.current?.click()} aria-describedby={hint}>
                Choisir un fichier
              </Button>
            </div>
          ) : (
            <div className="panel flex flex-wrap items-center gap-4 p-4">
              <span className="grid size-11 place-items-center rounded-lg bg-teal-soft text-teal-ink">
                <FileCode2 className="size-5" aria-hidden />
              </span>
              <div className="min-w-0 flex-1 basis-40">
                <p className="truncate font-mono text-sm font-medium">{file.file.name}</p>
                <p className="num text-xs text-muted">
                  XML · {bytes(file.file.size)}
                  {file.sample && ' · exemple synthétique du projet'}
                </p>
              </div>
              <div className="flex w-full justify-end gap-1 sm:w-auto">
                <Button size="sm" variant="ghost" icon={<RefreshCw className="size-3.5" aria-hidden />} disabled={running} onClick={() => input.current?.click()}>
                  Remplacer
                </Button>
                <Button size="sm" variant="ghost" icon={<Trash2 className="size-3.5" aria-hidden />} disabled={running} onClick={() => setFile(null)}>
                  Retirer
                </Button>
              </div>
            </div>
          )}
          <input
            ref={input}
            type="file"
            accept=".xml,application/xml,text/xml"
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            onChange={(e) => {
              accept(e.target.files?.[0])
              e.target.value = ''
            }}
          />
          {refused && (
            <div role="alert" className="mt-3 flex gap-3 rounded-lg border border-err-line bg-err-soft p-4 text-sm text-err-ink">
              <FileX2 className="mt-0.5 size-4 shrink-0" aria-hidden />
              <p>{refused}</p>
            </div>
          )}
        </div>

        <div>
          <h3 className="text-sm font-bold">Pas de fichier sous la main ?</h3>
          <p className="mt-0.5 text-sm text-ink-2">Essayez une facture d’exemple : ce sont des documents synthétiques, sans donnée réelle.</p>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {SAMPLES.map((s) => {
              const active = file?.sample && file.file.name === s.file
              return (
                <li key={s.file}>
                  <button
                    type="button"
                    disabled={running || loadingSample !== null}
                    onClick={() => pickSample(s.file)}
                    aria-pressed={active}
                    className={clsx(
                      'flex h-full w-full cursor-pointer items-start gap-3 rounded-lg border bg-surface px-3.5 py-3 text-left transition-colors duration-1 disabled:cursor-wait',
                      active ? 'border-teal shadow-[0_0_0_1px_var(--teal)]' : 'border-line hover:border-line-strong hover:bg-surface-2',
                    )}
                  >
                    <FileCode2 className={clsx('mt-0.5 size-4 shrink-0', active ? 'text-teal' : 'text-muted')} aria-hidden />
                    <span className="min-w-0">
                      <span className="block text-sm font-semibold">{s.title}</span>
                      <span className="block text-xs text-muted">{loadingSample === s.file ? 'Chargement…' : s.hint}</span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </div>

        <div>
          <h3 id="profil-title" className="text-sm font-bold">
            Profil de contrôle
          </h3>
          <p className="mt-0.5 max-w-prose text-sm text-ink-2">
            Sans choix, le service identifie le profil grâce aux marqueurs du document et n’applique jamais de profil par défaut. Une facture AIFE (Chorus Pro) doit être désignée explicitement.
          </p>
          <label className="mt-3 block max-w-md">
            <span className="sr-only">Profil de contrôle</span>
            <select aria-labelledby="profil-title" className="field" value={target} disabled={running} onChange={(e) => setTarget(e.target.value as ProfileId | 'auto')}>
              <option value="auto">Détection automatique (recommandé)</option>
              {PROFILES.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {p.docType}
                </option>
              ))}
            </select>
          </label>
        </div>

        {error !== null && <ErrorState error={error} onRetry={file ? run : undefined} />}
      </div>

      <aside className="lg:sticky lg:top-24 lg:self-start">
        <div className="panel p-5">
          <p className="text-md font-bold">Avant de lancer</p>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-muted">Document</dt>
              <dd className="truncate font-mono text-[13px] font-medium">{file?.file.name ?? 'Aucun fichier choisi'}</dd>
            </div>
            <div>
              <dt className="text-muted">Profil</dt>
              <dd className="font-semibold">{target === 'auto' ? 'Détection automatique' : PROFILES.find((p) => p.id === target)?.name}</dd>
            </div>
            <div>
              <dt className="text-muted">Toujours contrôlés</dt>
              <dd className="font-semibold">Structure XSD et règles métier du profil</dd>
            </div>
            <div>
              <dt className="text-muted">Sur ce service</dt>
              <dd>
                <ul className="mt-1 space-y-1">
                  {advanced.map((a) => (
                    <li key={a.name} className="flex items-center gap-2">
                      <span className={clsx('grid size-4 place-items-center rounded-full', a.on ? 'bg-ok text-white dark:text-ground' : 'border border-dashed border-neutral')} aria-hidden>
                        {a.on && <Check className="size-2.5" strokeWidth={3.5} />}
                      </span>
                      <span className={a.on ? '' : 'text-muted'}>
                        {a.name}
                        <span className="sr-only">{a.on ? ' : activée' : ' : désactivée'}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              </dd>
            </div>
          </dl>
          <Button variant="primary" size="lg" className="mt-5 w-full" disabled={!file} loading={running} onClick={run}>
            {running ? 'Contrôle en cours…' : 'Lancer la validation'}
          </Button>
          {running ? (
            <p className="mt-2 text-xs text-muted" aria-live="polite">
              Le service contrôle le document en une seule fois ; le détail des étapes s’affiche avec le résultat.
            </p>
          ) : (
            !file && <p className="mt-2 text-center text-xs text-muted">Choisissez d’abord un fichier XML.</p>
          )}
        </div>
        <p className="mt-3 px-1 text-xs text-muted">
          Le fichier est transmis tel quel au service ; il n’est ni lu ni conservé par le navigateur.
        </p>
      </aside>
    </div>
  )
}
