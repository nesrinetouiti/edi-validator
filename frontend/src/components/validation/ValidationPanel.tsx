import clsx from 'clsx'
import { Check, FileCode2, FileX2, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { useId, useRef, useState, type DragEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import type { ProfileId } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Button } from '@/components/ui/core'
import { useCaps } from '@/lib/caps'
import { bytes } from '@/lib/format'
import { PROFILES } from '@/lib/labels'

const LIMIT_MB = 120

/** Premier caractère utile (après marque d'ordre des octets et espaces) : un document XML commence par « < ». */
async function looksLikeXml(f: File) {
  try {
    const head = await new Promise<string>((resolve, reject) => {
      const r = new FileReader()
      r.onload = () => resolve(String(r.result ?? ''))
      r.onerror = () => reject(r.error)
      r.readAsText(f.slice(0, 1024))
    })
    return head.replace(/^\uFEFF/, '').trimStart().startsWith('<')
  } catch {
    return true // lecture impossible : le service fera le contrôle
  }
}

export function ValidationPanel({ onValidated }: { onValidated: (reportId: string, fileName: string, file: File) => void }) {
  const qc = useQueryClient()
  const caps = useCaps()
  const [file, setFile] = useState<{ file: File } | null>(null)
  const [target, setTarget] = useState<ProfileId | 'auto'>('auto')
  const [refused, setRefused] = useState<string | null>(null)
  const [drag, setDrag] = useState(false)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const input = useRef<HTMLInputElement>(null)
  const hint = useId()

  async function accept(f: File | undefined) {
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
    if (!(await looksLikeXml(f))) {
      setRefused('Ce fichier porte l’extension .xml mais ne contient pas de XML : seuls les documents XML sont acceptés.')
      return
    }
    setRefused(null)
    setFile({ file: f })
  }

  async function run() {
    if (!file) return
    setError(null)
    setRunning(true)
    try {
      const res = await api.validate(file.file, target === 'auto' ? null : target)
      qc.invalidateQueries()
      onValidated(res.report_id, file.file.name, file.file)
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
                drag ? 'border-primary bg-primary-soft' : 'border-line-strong bg-surface hover:border-ink-2',
              )}
            >
              <span className="grid size-12 place-items-center rounded-xl bg-surface-2 text-ink-2" aria-hidden>
                <UploadCloud className="size-6" />
              </span>
              <p className="mt-4 text-md font-bold">Déposez une facture ou un avoir XML</p>
              <p id={hint} className="mt-1 text-sm text-muted">
                Fichiers .xml uniquement · UBL 2.1 ou CII D16B · {LIMIT_MB} Mio au plus
              </p>
              <Button variant="primary" className="mt-5" icon={<UploadCloud className="size-4" aria-hidden />} onClick={() => input.current?.click()} aria-describedby={hint}>
                Choisir un fichier
              </Button>
            </div>
          ) : (
            <div className="panel flex flex-wrap items-center gap-4 p-4">
              <span className="grid size-11 place-items-center rounded-lg bg-primary-soft text-primary-ink">
                <FileCode2 className="size-5" aria-hidden />
              </span>
              <div className="min-w-0 flex-1 basis-40">
                <p className="truncate font-mono text-sm font-medium">{file.file.name}</p>
                <p className="num text-xs text-muted">
                  XML · {bytes(file.file.size)}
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
            accept=".xml"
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

        <fieldset disabled={running}>
          <legend id="profil-title" className="text-sm font-bold">
            Profil de contrôle
          </legend>
          <p className="mt-0.5 max-w-prose text-sm text-ink-2">
            Sans choix, le service identifie le profil grâce aux marqueurs du document et n’applique jamais de profil par défaut. Une facture AIFE (Chorus Pro) doit être désignée explicitement.
          </p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {[{ id: 'auto' as const, name: 'Détection automatique', sub: 'Recommandé : le service reconnaît le format' }, ...PROFILES.map((p) => ({ id: p.id, name: p.name, sub: `${p.docType} · ${p.syntax}` }))].map((o) => {
              const on = target === o.id
              return (
                <label
                  key={o.id}
                  className={clsx(
                    'flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors duration-1 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--focus)]',
                    on ? 'border-primary bg-primary-soft' : 'border-line bg-surface hover:border-line-strong hover:bg-surface-2',
                    o.id === 'auto' && 'sm:col-span-2',
                  )}
                >
                  <input type="radio" name="profil" value={o.id} checked={on} onChange={() => setTarget(o.id)} className="sr-only" />
                  <span className={clsx('mt-0.5 grid size-4 shrink-0 place-items-center rounded-sm border', on ? 'border-primary bg-primary text-primary-on' : 'border-field bg-surface')} aria-hidden>
                    {on && <Check className="size-3" strokeWidth={3.5} />}
                  </span>
                  <span className="min-w-0">
                    <span className={clsx('block text-sm font-semibold leading-snug', on ? 'text-primary-ink' : 'text-ink')}>{o.name}</span>
                    <span className="mt-0.5 block text-xs text-muted">{o.sub}</span>
                  </span>
                </label>
              )
            })}
          </div>
        </fieldset>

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
              <dt className="text-muted">Vérifié</dt>
              <dd className="font-semibold">Format du fichier et cohérence des informations</dd>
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
          Le fichier est transmis tel quel au service. Le navigateur en garde une copie le temps de la visite, pour la comparaison avant / après ; rien n’est enregistré sur votre poste.
        </p>
      </aside>
    </div>
  )
}
