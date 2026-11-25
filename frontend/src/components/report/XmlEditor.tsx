import clsx from 'clsx'
import { CircleX, Lightbulb, Wand2 } from 'lucide-react'
import { forwardRef, memo, useEffect, useImperativeHandle, useLayoutEffect, useRef, type ClipboardEvent, type KeyboardEvent } from 'react'
import type { Suggestion } from '@/lib/suggestions'

/**
 * Éditeur XML ligne à ligne, à la manière d'un éditeur de code : chaque erreur signalée par le service s'affiche sous sa
 * ligne, avec la correction proposée en vert et, quand elle est exacte, un bouton « Appliquer ». Les lignes gardent un
 * identifiant stable (numéro d'origine) pour que les suggestions restent à leur place après une insertion.
 */

export interface Line {
  id: number
  text: string
}

export interface XmlEditorHandle {
  /** Sans `pos`, sélectionne toute la ligne ; avec `pos`, place le curseur (après le rendu suivant si besoin). */
  focusLine: (id: number, pos?: number) => void
}

const LH = 'leading-6'

export const XmlEditor = forwardRef<XmlEditorHandle, { lines: Line[]; onChange: (lines: Line[]) => void; suggestions: Suggestion[]; applied: Set<string>; onApply: (s: Suggestion) => void; errorIds: Set<number>; label: string }>(function XmlEditor(
  { lines, onChange, suggestions, applied, onApply, errorIds, label },
  ref,
) {
  const inputs = useRef(new Map<number, HTMLInputElement>())
  const pending = useRef<{ id: number; pos: number } | null>(null)
  const nextId = useRef(Math.max(0, ...lines.map((l) => l.id)) + 1)
  const scroller = useRef<HTMLDivElement>(null)

  const focus = (id: number, pos: number) => {
    const el = inputs.current.get(id)
    if (!el) return
    el.focus()
    el.setSelectionRange(pos, pos)
  }
  useLayoutEffect(() => {
    if (!pending.current) return
    const { id, pos } = pending.current
    pending.current = null
    focus(id, pos)
  })
  useImperativeHandle(ref, () => ({
    focusLine(id, pos) {
      const el = inputs.current.get(id)
      if (!el) {
        if (pos !== undefined) pending.current = { id, pos }
        return
      }
      if (pos !== undefined) {
        el.scrollIntoView({ block: 'center' })
        return focus(id, pos)
      }
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      el.focus({ preventScroll: true })
      el.setSelectionRange(0, el.value.length)
    },
  }))
  useEffect(() => {
    nextId.current = Math.max(nextId.current, ...lines.map((l) => l.id + 1))
  }, [lines])

  const byAnchor = new Map<number, Suggestion[]>()
  for (const s of suggestions) if (!applied.has(s.key)) byAnchor.set(s.anchor, [...(byAnchor.get(s.anchor) ?? []), s])

  const position = new Map(lines.map((l, i) => [l.id, i]))
  const textOf = (id: number) => lines[position.get(id) ?? -1]?.text
  const numberOf = (id: number) => (position.get(id) ?? -1) + 1

  function set(i: number, text: string) {
    onChange(lines.map((l, k) => (k === i ? { ...l, text } : l)))
  }

  function key(e: KeyboardEvent<HTMLInputElement>, i: number) {
    const el = e.currentTarget
    const start = el.selectionStart ?? 0
    const end = el.selectionEnd ?? start
    const line = lines[i]
    if (e.key === 'Enter') {
      e.preventDefault()
      const indent = line.text.match(/^\s*/)![0]
      const fresh = { id: nextId.current++, text: indent + line.text.slice(end) }
      onChange([...lines.slice(0, i), { ...line, text: line.text.slice(0, start) }, fresh, ...lines.slice(i + 1)])
      pending.current = { id: fresh.id, pos: indent.length }
    } else if (e.key === 'Backspace' && start === 0 && end === 0 && i > 0) {
      e.preventDefault()
      const prev = lines[i - 1]
      onChange([...lines.slice(0, i - 1), { ...prev, text: prev.text + line.text }, ...lines.slice(i + 1)])
      pending.current = { id: prev.id, pos: prev.text.length }
    } else if (e.key === 'Delete' && start === line.text.length && end === start && i < lines.length - 1) {
      e.preventDefault()
      const next = lines[i + 1]
      onChange([...lines.slice(0, i), { ...line, text: line.text + next.text }, ...lines.slice(i + 2)])
      pending.current = { id: line.id, pos: start }
    } else if ((e.key === 'ArrowUp' && i > 0) || (e.key === 'ArrowDown' && i < lines.length - 1)) {
      e.preventDefault()
      const target = lines[e.key === 'ArrowUp' ? i - 1 : i + 1]
      focus(target.id, Math.min(start, target.text.length))
    }
  }

  function paste(e: ClipboardEvent<HTMLInputElement>, i: number) {
    const text = e.clipboardData.getData('text')
    if (!/\r?\n/.test(text)) return
    e.preventDefault()
    const el = e.currentTarget
    const start = el.selectionStart ?? 0
    const end = el.selectionEnd ?? start
    const line = lines[i]
    const parts = (line.text.slice(0, start) + text + line.text.slice(end)).split(/\r?\n/)
    const tail = line.text.length - end
    const created = parts.slice(1).map((t) => ({ id: nextId.current++, text: t }))
    onChange([...lines.slice(0, i), { ...line, text: parts[0] }, ...created, ...lines.slice(i + 1)])
    const last = created[created.length - 1]
    pending.current = { id: last.id, pos: last.text.length - tail }
  }

  return (
    <div ref={scroller} className="max-h-[32rem] overflow-auto rounded-md border border-line bg-surface font-mono text-xs focus-within:border-primary" role="group" aria-label={label} data-testid="xml-editor">
      {lines.map((l, i) => (
        <div key={l.id}>
          <Row
            n={i + 1}
            text={l.text}
            error={errorIds.has(l.id)}
            register={(el) => (el ? inputs.current.set(l.id, el) : inputs.current.delete(l.id))}
            onText={(t) => set(i, t)}
            onKey={(e) => key(e, i)}
            onPaste={(e) => paste(e, i)}
          />
          {byAnchor.get(l.id)?.map((s) => <Hint key={s.key} s={s} textOf={textOf} numberOf={numberOf} onApply={() => onApply(s)} />)}
        </div>
      ))}
    </div>
  )
})

const Row = memo(function Row({ n, text, error, register, onText, onKey, onPaste }: { n: number; text: string; error: boolean; register: (el: HTMLInputElement | null) => void; onText: (t: string) => void; onKey: (e: KeyboardEvent<HTMLInputElement>) => void; onPaste: (e: ClipboardEvent<HTMLInputElement>) => void }) {
  return (
    <div className={clsx('flex', error && 'bg-err-soft/60')}>
      <span className={clsx('num w-12 shrink-0 select-none border-r border-line pr-2 text-right', LH, error ? 'bg-err-soft font-semibold text-err-ink' : 'bg-surface-2 text-muted')} aria-hidden>
        {n}
      </span>
      <input
        ref={register}
        value={text}
        onChange={(e) => onText(e.target.value)}
        onKeyDown={onKey}
        onPaste={onPaste}
        spellCheck={false}
        aria-label={`Ligne ${n}`}
        className={clsx('min-w-0 flex-1 bg-transparent px-3 text-ink outline-none focus:bg-primary-soft/40', LH)}
      />
    </div>
  )
})

/** Bloc sous la ligne fautive : les erreurs, la correction proposée en vert et, si elle est exacte, « Appliquer ». */
function Hint({ s, textOf, numberOf, onApply }: { s: Suggestion; textOf: (id: number) => string | undefined; numberOf: (id: number) => number; onApply: () => void }) {
  if (s.edits.some((ed) => ed.kind !== 'insert' && textOf(ed.line) !== ed.before)) return null
  // Autre solution proposée pour les mêmes erreurs : seules la solution et son bouton sont affichés.
  const alt = (s.choice ?? 0) > 0
  return (
    <div className={clsx('ml-12 border-ok-line bg-ok-soft/70 px-3 py-2 font-sans', alt ? 'border-b' : 'border-y')} role="note">
      {!alt && (
        <>
          <ul className="space-y-0.5">
            {s.errors.map((e, k) => (
              <li key={k} className="flex gap-1.5 text-xs text-err-ink">
                <CircleX className="mt-px size-3.5 shrink-0" aria-hidden />
                <span>{e.message}</span>
              </li>
            ))}
          </ul>
          <p className="mt-1.5 flex gap-1.5 text-xs text-ok-ink">
            <Lightbulb className="mt-px size-3.5 shrink-0" aria-hidden />
            <span>
              <span className="font-semibold">Correction proposée : </span>
              {s.errors[0].recommandation}
            </span>
          </p>
        </>
      )}
      {s.edits.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-end gap-2">
          <div className="min-w-0 max-w-full space-y-0.5 overflow-x-auto">
            {s.edits.map((ed, k) => (
              <div key={k} className="font-mono text-xs">
                <span className="mr-2 font-sans text-[11px] text-muted">{ed.kind === 'insert' ? `après la ligne ${numberOf(ed.after)}` : `ligne ${numberOf(ed.line)}`}</span>
                {ed.kind !== 'insert' && <code className="mb-0.5 block w-fit whitespace-pre rounded-sm bg-err-soft px-2 text-err-ink ring-1 ring-err-line">− {ed.before.trim()}</code>}
                {ed.kind !== 'delete' && <code className="block w-fit whitespace-pre rounded-sm bg-surface px-2 text-ok-ink ring-1 ring-ok-line">+ {(ed.kind === 'replace' ? ed.after : ed.text).trim()}</code>}
              </div>
            ))}
          </div>
          <button
            type="button"
            onClick={onApply}
            className="inline-flex h-6 shrink-0 cursor-pointer items-center gap-1 rounded-sm bg-ok px-2 text-xs font-semibold text-white transition-colors duration-1 hover:brightness-110 dark:text-ground"
          >
            <Wand2 className="size-3" aria-hidden /> {s.label ? `Appliquer : ${s.label}` : 'Appliquer'}
          </button>
        </div>
      )}
      {s.note && <p className="mt-1 text-xs text-ok-ink/80">{s.note}</p>}
    </div>
  )
}
