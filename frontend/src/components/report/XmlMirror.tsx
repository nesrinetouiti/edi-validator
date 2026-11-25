import clsx from 'clsx'
import { ChevronsUpDown } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ErrorState } from '@/components/feedback/States'
import { Segmented } from '@/components/ui/overlays'
import { Skeleton } from '@/components/ui/core'
import { Dialog } from '@/components/ui/overlays'
import { changedSpan } from '@/lib/autofix'

/**
 * Vue miroir avant / après : les deux fichiers XML côte à côte, lignes alignées, différences surlignées
 * (retiré en rouge à gauche, ajouté en vert à droite). La comparaison est faite dans le navigateur, sur les
 * deux fichiers de la visite ; elle n'interprète rien et ne remplace pas le rapport du service.
 */

type Op = { kind: 'same' | 'del' | 'add'; text: string }
type Row = { kind: 'same' | 'change' | 'del' | 'add'; left: { n: number; text: string } | null; right: { n: number; text: string } | null }

const MAX_LINES = 6000

function lines(s: string) {
  return s.replace(/\r\n?/g, '\n').replace(/\n$/, '').split('\n')
}

/** Plus longue sous-suite commune ligne à ligne (fichiers de facture : quelques milliers de lignes au plus). */
function diff(a: string[], b: string[]): Op[] {
  let start = 0
  while (start < a.length && start < b.length && a[start] === b[start]) start++
  let endA = a.length
  let endB = b.length
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA--
    endB--
  }
  const A = a.slice(start, endA)
  const B = b.slice(start, endB)
  const n = A.length
  const m = B.length
  const table = new Uint32Array((n + 1) * (m + 1))
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      table[i * (m + 1) + j] = A[i] === B[j] ? table[(i + 1) * (m + 1) + j + 1] + 1 : Math.max(table[(i + 1) * (m + 1) + j], table[i * (m + 1) + j + 1])
  const out: Op[] = a.slice(0, start).map((text) => ({ kind: 'same', text }))
  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (A[i] === B[j]) {
      out.push({ kind: 'same', text: A[i] })
      i++
      j++
    } else if (table[(i + 1) * (m + 1) + j] >= table[i * (m + 1) + j + 1]) out.push({ kind: 'del', text: A[i++] })
    else out.push({ kind: 'add', text: B[j++] })
  }
  while (i < n) out.push({ kind: 'del', text: A[i++] })
  while (j < m) out.push({ kind: 'add', text: B[j++] })
  a.slice(endA).forEach((text) => out.push({ kind: 'same', text }))
  return out
}

/** Aligne les opérations en lignes de miroir : un bloc retiré suivi d'un bloc ajouté devient une ligne modifiée. */
function rows(ops: Op[]): Row[] {
  const out: Row[] = []
  let l = 1
  let r = 1
  for (let k = 0; k < ops.length; ) {
    if (ops[k].kind === 'same') {
      out.push({ kind: 'same', left: { n: l++, text: ops[k].text }, right: { n: r++, text: ops[k].text } })
      k++
      continue
    }
    const dels: string[] = []
    const adds: string[] = []
    while (k < ops.length && ops[k].kind !== 'same') {
      if (ops[k].kind === 'del') dels.push(ops[k].text)
      else adds.push(ops[k].text)
      k++
    }
    for (let x = 0; x < Math.max(dels.length, adds.length); x++) {
      const d = x < dels.length ? { n: l++, text: dels[x] } : null
      const a = x < adds.length ? { n: r++, text: adds[x] } : null
      out.push({ kind: d && a ? 'change' : d ? 'del' : 'add', left: d, right: a })
    }
  }
  return out
}

const CONTEXT = 3

type Piece = { row: Row } | { gap: number; from: number }

function collapse(all: Row[], open: Set<number>): Piece[] {
  const near = new Array(all.length).fill(false)
  all.forEach((row, i) => {
    if (row.kind !== 'same') for (let k = Math.max(0, i - CONTEXT); k <= Math.min(all.length - 1, i + CONTEXT); k++) near[k] = true
  })
  const out: Piece[] = []
  for (let i = 0; i < all.length; ) {
    if (near[i] || open.has(i)) {
      out.push({ row: all[i++] })
      continue
    }
    const from = i
    while (i < all.length && !near[i]) i++
    out.push({ gap: i - from, from })
  }
  return out
}

export interface MirrorSource {
  name: string
  text: string
}

export type MirrorLoad = () => Promise<{ before: MirrorSource; after: MirrorSource }>

export function XmlMirror({ open, onOpenChange, load }: { open: boolean; onOpenChange: (o: boolean) => void; load: MirrorLoad }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} xl title="Avant / après, côte à côte" description="Le fichier d’origine à gauche, la version corrigée à droite. Les lignes retirées sont en rouge, les lignes ajoutées ou modifiées en vert.">
      {open && <MirrorView load={load} height="max-h-[60dvh]" />}
    </Dialog>
  )
}

/** Vue miroir intégrée à la page (ou à la fenêtre plein écran). Le chargement a lieu au montage. */
/** `data` (fichiers déjà en mémoire) remplace le chargement : la vue suit alors chaque modification. */
export function MirrorView({ load, data: given, height = 'max-h-[28rem]', action }: { load?: MirrorLoad; data?: { before: MirrorSource; after: MirrorSource }; height?: string; action?: ReactNode }) {
  const [loaded, setData] = useState<{ before: MirrorSource; after: MirrorSource } | null>(null)
  const data = given ?? loaded
  const [error, setError] = useState<unknown>(null)
  const [attempt, setAttempt] = useState(0)
  const [mode, setMode] = useState<'diff' | 'all'>('all')
  const [expanded, setExpanded] = useState<Set<number>>(new Set())

  useEffect(() => {
    if (!load) return
    let cancelled = false
    setData(null)
    setError(null)
    setExpanded(new Set())
    load()
      .then((d) => !cancelled && setData(d))
      .catch((e) => !cancelled && setError(e))
    return () => {
      cancelled = true
    }
    // `load` change à chaque rendu du parent : seul le montage (ou « Réessayer ») déclenche le chargement.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt])

  const box = useRef<HTMLDivElement>(null)
  const firstChange = useRef<number | null>(null)
  const result = useMemo(() => {
    if (!data) return null
    const a = lines(data.before.text)
    const b = lines(data.after.text)
    if (a.length > MAX_LINES || b.length > MAX_LINES) return { tooBig: true as const }
    const all = rows(diff(a, b))
    const changed = all.filter((r) => r.kind !== 'same')
    return { tooBig: false as const, all, removed: changed.filter((r) => r.left).length, added: changed.filter((r) => r.right).length, identical: changed.length === 0 }
  }, [data])

  // La première différence est amenée dans la zone visible (sans faire défiler la page), seulement quand elle change.
  useEffect(() => {
    const el = box.current?.querySelector<HTMLElement>('[data-change]')
    const top = el ? el.offsetTop : null
    if (!el || !box.current || top === null || top === firstChange.current) return
    firstChange.current = top
    box.current.scrollTop = Math.max(0, top - box.current.clientHeight / 3)
  })

  if (error !== null) return <ErrorState error={error} onRetry={() => setAttempt((n) => n + 1)} />
  if (!data || !result) return <Skeleton className="h-64" />
  if (result.tooBig) return <p className="rounded-md bg-surface-2 p-4 text-sm text-ink-2">Ces fichiers sont trop longs pour un affichage côte à côte ({MAX_LINES} lignes au plus). La comparaison des rapports reste disponible.</p>
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <p className="num text-sm text-ink-2" aria-live="polite">
          {result.identical ? (
            <span role="status" className="font-semibold text-warn-ink">Les deux fichiers sont identiques : aucune correction n’a été apportée.</span>
          ) : (
            <>
              <span className="font-semibold text-err-ink">{result.removed} ligne{result.removed > 1 ? 's' : ''} retirée{result.removed > 1 ? 's' : ''} ou modifiée{result.removed > 1 ? 's' : ''}</span>
              {' · '}
              <span className="font-semibold text-ok-ink">{result.added} ligne{result.added > 1 ? 's' : ''} ajoutée{result.added > 1 ? 's' : ''} ou modifiée{result.added > 1 ? 's' : ''}</span>
            </>
          )}
        </p>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          {action}
          <Segmented
            label="Lignes affichées"
            size="sm"
            value={mode}
            onChange={setMode}
            options={[
              { value: 'all', label: 'Facture entière' },
              { value: 'diff', label: 'Différences seules' },
            ]}
          />
        </div>
      </div>

      <div className="overflow-hidden rounded-md border border-line">
        <div className="grid grid-cols-2 border-b border-line bg-surface-2 text-xs font-semibold">
          <p className="truncate px-3 py-2 text-ink-2">
            Avant · <span className="font-mono font-medium">{data.before.name}</span>
          </p>
          <p className="truncate border-l border-line px-3 py-2 text-ink-2">
            Après · <span className="font-mono font-medium">{data.after.name}</span>
          </p>
        </div>
        <div ref={box} className={clsx(height, 'relative overflow-auto font-mono text-xs leading-5')} tabIndex={0} aria-label="Fichiers avant et après, ligne par ligne">
          {(mode === 'all' ? result.all.map((row) => ({ row }) as Piece) : collapse(result.all, expanded)).map((p, i) =>
            'gap' in p ? (
              <button
                key={`g${p.from}`}
                type="button"
                onClick={() =>
                  setExpanded((s) => {
                    const n = new Set(s)
                    for (let k = p.from; k < p.from + p.gap; k++) n.add(k)
                    return n
                  })
                }
                className="flex w-full cursor-pointer items-center justify-center gap-2 border-y border-line bg-surface-2 py-1 font-sans text-xs text-muted hover:text-ink"
              >
                <ChevronsUpDown className="size-3.5" aria-hidden /> {p.gap} ligne{p.gap > 1 ? 's' : ''} identique{p.gap > 1 ? 's' : ''}
              </button>
            ) : (
              <MirrorRow key={i} row={p.row} />
            ),
          )}
        </div>
      </div>
    </div>
  )
}

function MirrorRow({ row }: { row: Row }) {
  const marks = row.kind === 'change' && row.left && row.right ? changedSpan(row.left.text, row.right.text) : null
  return (
    <div className="grid grid-cols-2" data-change={row.kind !== 'same' || undefined}>
      <Cell side={row.left} tone={row.kind === 'same' ? null : row.left ? 'del' : 'empty'} marks={marks} />
      <Cell side={row.right} tone={row.kind === 'same' ? null : row.right ? 'add' : 'empty'} marks={marks} border />
    </div>
  )
}

function Cell({ side, tone, border, marks }: { side: { n: number; text: string } | null; tone: 'del' | 'add' | 'empty' | null; border?: boolean; marks?: [number, number] | null }) {
  const text = side?.text ?? ''
  const body =
    marks && text ? (
      <>
        {text.slice(0, marks[0])}
        <mark className={clsx('rounded-[2px] px-px font-semibold', tone === 'del' ? 'bg-err/20 text-err-ink' : 'bg-ok/20 text-ok-ink')}>{text.slice(marks[0], text.length - marks[1])}</mark>
        {text.slice(text.length - marks[1])}
      </>
    ) : (
      text
    )
  return (
    <div className={clsx('flex min-w-0', border && 'border-l border-line', tone === 'del' && 'bg-err-soft', tone === 'add' && 'bg-ok-soft', tone === 'empty' && 'hatch bg-surface-2')}>
      <span className={clsx('num w-11 shrink-0 select-none border-r border-line pr-2 text-right', tone === 'del' ? 'text-err-ink' : tone === 'add' ? 'text-ok-ink' : 'text-muted')}>{side?.n ?? ''}</span>
      <span className={clsx('w-4 shrink-0 select-none text-center', tone === 'del' ? 'text-err-ink' : 'text-ok-ink')} aria-hidden>
        {tone === 'del' ? '−' : tone === 'add' ? '+' : ''}
      </span>
      <span className={clsx('min-w-0 whitespace-pre-wrap pr-3 [overflow-wrap:anywhere]', tone === 'del' ? 'text-err-ink' : tone === 'add' ? 'text-ok-ink' : 'text-ink')}>
        {body}
        {tone && side && <span className="sr-only">{tone === 'del' ? ' (retirée)' : ' (ajoutée)'}</span>}
      </span>
    </div>
  )
}
