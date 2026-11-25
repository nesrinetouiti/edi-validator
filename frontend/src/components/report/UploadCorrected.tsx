import { CheckCheck, FilePen, RotateCcw, UploadCloud } from 'lucide-react'
import { useDeferredValue, useMemo, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import type { ProfileId, ReportError } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Button } from '@/components/ui/core'
import { correctedName } from '@/lib/autofix'
import { applyPlan, buildSuggestions, type Suggestion } from '@/lib/suggestions'
import { XmlEditor, type Line, type XmlEditorHandle } from './XmlEditor'
import { MirrorView, type MirrorSource } from './XmlMirror'

const LIMIT_MB = 120

/**
 * Correction faite par le visiteur. Le fichier de la visite s'ouvre directement dans un éditeur : il le modifie sur
 * place, sans le déposer de nouveau ; la version modifiée est validée entièrement par le service (même profil que
 * l'original quand il a été identifié), puis montrée en miroir de l'original. Déposer un autre fichier reste possible.
 */
export function UploadCorrected({ profileId, source, errors = [], onValidated }: { profileId: ProfileId | null; source?: MirrorSource; errors?: ReportError[]; onValidated: (reportId: string, fileName: string, file: File) => void }) {
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const editor = useRef<XmlEditorHandle>(null)
  const eol = source?.text.includes('\r\n') ? '\r\n' : '\n'
  const initial = useMemo(() => (source ? source.text.split(/\r?\n/).map((text, i) => ({ id: i + 1, text })) : []), [source])
  const [lines, setLines] = useState<Line[]>(initial)
  const [applied, setApplied] = useState<Set<string>>(new Set())
  const [running, setRunning] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  const text = useMemo(() => lines.map((l) => l.text).join(eol), [lines, eol])
  const live = useDeferredValue(text)
  const changed = !!source && text !== source.text
  const suggestions = useMemo(() => (source ? buildSuggestions(source.text, errors) : []), [source, errors])
  const errorIds = useMemo(() => new Set(errors.map((e) => e.ligne).filter((l): l is number => typeof l === 'number' && l > 0)), [errors])
  const errorLines = [...errorIds].sort((a, b) => a - b)

  function apply(sg: Suggestion) {
    let maxId = Math.max(...lines.map((l) => l.id))
    const res = applyPlan(lines, sg.edits, () => ++maxId, (id, text) => ({ id, text }))
    if (!res) return
    // Une seule des solutions proposées pour la même erreur peut être appliquée.
    setApplied((x) => {
      const n = new Set(x).add(sg.key)
      if (sg.choice !== undefined) for (const o of suggestions) if (o.anchor === sg.anchor && o.choice !== undefined) n.add(o.key)
      return n
    })
    setLines(res.lines)
    if (res.caret) editor.current?.focusLine(res.caret.id, res.caret.pos)
  }

  function reset() {
    setLines(initial)
    setApplied(new Set())
  }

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
          <p className="text-sm text-ink-2">Votre fichier est déjà ouvert ci-dessous. Sous chaque ligne fautive, la correction proposée s’affiche en vert : « Appliquer » la reporte dans le fichier, sans le déposer de nouveau. La version modifiée est ensuite validée entièrement.</p>
        </div>
      </header>

      <div className="space-y-3 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-mono text-xs font-medium text-ink-2">{source.name}</p>
          {errorLines.length > 0 && (
            <>
              <span className="text-xs text-muted">· Erreur signalée :</span>
              {errorLines.map((l) => (
                <button key={l} type="button" onClick={() => editor.current?.focusLine(l)} className="num h-6 cursor-pointer rounded-sm border border-err-line bg-err-soft px-2 text-xs font-semibold text-err-ink hover:bg-err/20">
                  ligne {l}
                </button>
              ))}
            </>
          )}
        </div>

        <XmlEditor ref={editor} lines={lines} onChange={setLines} suggestions={suggestions} applied={applied} onApply={apply} errorIds={errorIds} label={`Contenu XML de ${source.name}, modifiable ligne par ligne`} />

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
          <Button variant="ghost" disabled={!changed || running} icon={<RotateCcw className="size-4" aria-hidden />} onClick={reset}>
            Annuler mes modifications
          </Button>
          <span className="text-xs text-muted">{changed ? 'Modifications non encore validées.' : 'Aucune modification pour l’instant.'}</span>
          <button type="button" className="link ml-auto text-sm font-medium" onClick={() => input.current?.click()}>
            ou déposer un autre fichier
          </button>
          {upload}
        </div>
        {messages}
        {changed && (
          <section aria-labelledby="live-t" className="space-y-2 pt-2">
            <h4 id="live-t" className="text-sm font-semibold">
              Avant / après, en direct : vos modifications sont en vert
            </h4>
            <MirrorView data={{ before: source, after: { name: correctedName(source.name), text: live } }} />
          </section>
        )}
      </div>
    </section>
  )
}
