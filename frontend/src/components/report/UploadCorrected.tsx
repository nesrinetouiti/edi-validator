import clsx from 'clsx'
import { CheckCheck, FilePen, RotateCcw, UploadCloud } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import type { ProfileId } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Button } from '@/components/ui/core'
import { correctedName } from '@/lib/autofix'
import type { MirrorSource } from './XmlMirror'

const LIMIT_MB = 120
const LINE_HEIGHT = 20

/**
 * Correction faite par le visiteur. Le fichier de la visite s'ouvre directement dans un éditeur : il le modifie sur
 * place, sans le déposer de nouveau ; la version modifiée est validée entièrement par le service (même profil que
 * l'original quand il a été identifié), puis montrée en miroir de l'original. Déposer un autre fichier reste possible.
 */
export function UploadCorrected({ profileId, source, errorLines = [], onValidated }: { profileId: ProfileId | null; source?: MirrorSource; errorLines?: number[]; onValidated: (reportId: string, fileName: string, file: File) => void }) {
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const editor = useRef<HTMLTextAreaElement>(null)
  const gutter = useRef<HTMLDivElement>(null)
  const [text, setText] = useState(source?.text ?? '')
  const [running, setRunning] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  const changed = !!source && text !== source.text
  const count = useMemo(() => text.split('\n').length, [text])
  const marked = useMemo(() => new Set(errorLines), [errorLines])

  async function send(f: File | undefined) {
    setError(null)
    setRefused(null)
    if (!f) return
    if (!f.name.toLowerCase().endsWith('.xml')) return setRefused('Déposez la version corrigée au format XML (.xml).')
    if (f.size === 0) return setRefused('Ce fichier est vide.')
    if (f.size > LIMIT_MB * 1024 * 1024) return setRefused(`Ce fichier dépasse la taille maximale de ${LIMIT_MB} Mio.`)
    setRunning(true)
    try {
      const res = await api.validate(f, profileId)
      qc.invalidateQueries()
      onValidated(res.report_id, f.name, f)
    } catch (e) {
      setError(e)
    } finally {
      setRunning(false)
    }
  }

  function jump(line: number) {
    const el = editor.current
    if (!el) return
    const lines = text.split('\n')
    const start = lines.slice(0, line - 1).reduce((n, l) => n + l.length + 1, 0)
    el.focus()
    el.setSelectionRange(start, start + (lines[line - 1]?.length ?? 0))
    el.scrollTop = Math.max(0, (line - 4) * LINE_HEIGHT)
  }

  const upload = (
    <input
      ref={input}
      type="file"
      accept=".xml"
      className="sr-only"
      tabIndex={-1}
      aria-hidden
      data-testid="corrected-input"
      onChange={(e) => {
        send(e.target.files?.[0])
        e.target.value = ''
      }}
    />
  )
  const messages = (
    <>
      {refused && (
        <p role="alert" className="mt-3 rounded-md border border-err-line bg-err-soft p-3 text-sm text-err-ink">
          {refused}
        </p>
      )}
      {error !== null && (
        <div className="mt-3">
          <ErrorState error={error} />
        </div>
      )}
    </>
  )

  if (!source)
    return (
      <div className="rounded-lg border border-dashed border-line-strong p-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="min-w-0 flex-1 basis-64">
            <p className="text-sm font-semibold">Vous préférez corriger vous-même dans votre logiciel ?</p>
            <p className="text-sm text-ink-2">Déposez votre version : elle est validée entièrement, puis montrée en miroir de l’original.</p>
          </div>
          <Button variant="secondary" loading={running} icon={<UploadCloud className="size-4" aria-hidden />} onClick={() => input.current?.click()}>
            {running ? 'Validation en cours…' : 'Déposer ma version'}
          </Button>
          {upload}
        </div>
        {messages}
      </div>
    )

  return (
    <section className="panel overflow-hidden" aria-labelledby="edit-t">
      <header className="flex flex-wrap items-start gap-3 border-b border-line px-5 py-4">
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-primary-soft text-primary-ink">
          <FilePen className="size-4" aria-hidden />
        </span>
        <div className="min-w-0 flex-1 basis-64">
          <h3 id="edit-t" className="text-md font-semibold">
            Corriger vous-même, directement dans le fichier
          </h3>
          <p className="text-sm text-ink-2">Votre fichier est déjà ouvert ci-dessous : modifiez-le ici, sans le déposer de nouveau. La version modifiée est validée entièrement, puis montrée en miroir de l’original.</p>
        </div>
      </header>

      <div className="space-y-3 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-mono text-xs font-medium text-ink-2">{source.name}</p>
          {errorLines.length > 0 && (
            <>
              <span className="text-xs text-muted">· Erreur signalée :</span>
              {errorLines.map((l) => (
                <button key={l} type="button" onClick={() => jump(l)} className="num h-6 cursor-pointer rounded-sm border border-err-line bg-err-soft px-2 text-xs font-semibold text-err-ink hover:bg-err/20">
                  ligne {l}
                </button>
              ))}
            </>
          )}
        </div>

        <div className="flex overflow-hidden rounded-md border border-line focus-within:border-primary">
          <div ref={gutter} className="h-[26rem] shrink-0 select-none overflow-hidden border-r border-line bg-surface-2 py-2 text-right font-mono text-xs text-muted" aria-hidden>
            {Array.from({ length: count }, (_, i) => (
              <div key={i} className={clsx('num px-2', marked.has(i + 1) && 'bg-err-soft font-semibold text-err-ink')} style={{ height: LINE_HEIGHT, lineHeight: `${LINE_HEIGHT}px` }}>
                {i + 1}
              </div>
            ))}
          </div>
          <textarea
            ref={editor}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onScroll={(e) => {
              if (gutter.current) gutter.current.scrollTop = e.currentTarget.scrollTop
            }}
            spellCheck={false}
            wrap="off"
            aria-label={`Contenu XML de ${source.name}, modifiable`}
            data-testid="xml-editor"
            className="h-[26rem] min-w-0 flex-1 resize-none bg-surface px-3 py-2 font-mono text-xs text-ink outline-none"
            style={{ lineHeight: `${LINE_HEIGHT}px` }}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            loading={running}
            disabled={!changed}
            icon={<CheckCheck className="size-4" aria-hidden />}
            onClick={() => send(new File([text], correctedName(source.name), { type: 'application/xml' }))}
          >
            {running ? 'Validation en cours…' : 'Valider ma correction'}
          </Button>
          <Button variant="ghost" disabled={!changed || running} icon={<RotateCcw className="size-4" aria-hidden />} onClick={() => setText(source.text)}>
            Annuler mes modifications
          </Button>
          <span className="text-xs text-muted">{changed ? 'Modifications non encore validées.' : 'Aucune modification pour l’instant.'}</span>
          <button type="button" className="link ml-auto text-sm font-medium" onClick={() => input.current?.click()}>
            ou déposer un autre fichier
          </button>
          {upload}
        </div>
        {messages}
      </div>
    </section>
  )
}
