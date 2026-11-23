import { useId, useMemo, useState } from 'react'
import type { InvoiceSummary } from '@/api/contracts'
import { Segmented } from '@/components/ui/overlays'

const SERIES = [
  { key: 'COMPLIANT', label: 'Conformes', fill: 'var(--ok)' },
  { key: 'NON_COMPLIANT', label: 'Non conformes', fill: 'var(--err)' },
  { key: 'NOT_EVALUATED', label: 'Non évaluées', fill: 'var(--neutral)' },
] as const

/** Validations par jour, empilées par statut de conformité (champs `date` et `compliance_status` de GET /invoices). */
export function ActivityChart({ items, days }: { items: InvoiceSummary[]; days: string[] }) {
  const [view, setView] = useState<'chart' | 'table'>(() => (typeof window !== 'undefined' && window.innerWidth < 640 ? 'table' : 'chart'))
  const [hover, setHover] = useState<number | null>(null)
  const pid = useId().replace(/:/g, '')
  const data = useMemo(
    () =>
      days.map((d) => {
        const day = items.filter((i) => i.date.slice(0, 10) === d)
        return { day: d, total: day.length, COMPLIANT: day.filter((i) => i.compliance_status === 'COMPLIANT').length, NON_COMPLIANT: day.filter((i) => i.compliance_status === 'NON_COMPLIANT').length, NOT_EVALUATED: day.filter((i) => i.compliance_status === 'NOT_EVALUATED' || !i.compliance_status).length }
      }),
    [items, days],
  )
  const max = Math.max(4, ...data.map((d) => d.total))
  const W = 560
  const H = 200
  const pad = { l: 28, r: 8, t: 12, b: 28 }
  const bw = (W - pad.l - pad.r) / data.length
  const y = (v: number) => pad.t + (H - pad.t - pad.b) * (1 - v / max)
  const ticks = [0, Math.ceil(max / 2), max]
  const dayLabel = (d: string) => new Date(d + 'T12:00:00').toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric' })

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2" aria-label="Légende">
          {SERIES.map((s) => (
            <li key={s.key} className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-[3px]" style={{ background: s.fill }} aria-hidden />
              {s.label}
            </li>
          ))}
        </ul>
        <Segmented label="Présentation de l’activité" size="sm" value={view} onChange={setView} options={[{ value: 'chart', label: 'Graphique' }, { value: 'table', label: 'Tableau' }]} />
      </div>
      {view === 'chart' ? (
        <div className="relative">
          <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Validations par jour sur 7 jours : ${data.map((d) => `${dayLabel(d.day)} ${d.total}`).join(', ')}`}>
            <defs>
              <pattern id={`h${pid}`} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <rect width="6" height="6" fill="var(--neutral)" />
                <line x1="0" y1="0" x2="0" y2="6" stroke="var(--surface)" strokeWidth="2" opacity="0.5" />
              </pattern>
            </defs>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="var(--chart-grid)" strokeWidth="1" />
                <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="fill-[var(--muted)] text-[11px] num">
                  {t}
                </text>
              </g>
            ))}
            {data.map((d, i) => {
              let acc = 0
              const x = pad.l + i * bw + bw * 0.22
              const w = bw * 0.56
              const segs = SERIES.filter((s) => d[s.key] > 0)
              return (
                <g key={d.day} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                  <rect x={pad.l + i * bw} y={pad.t} width={bw} height={H - pad.t - pad.b} fill={hover === i ? 'var(--surface-2)' : 'transparent'} />
                  {segs.map((s, j) => {
                    const v = d[s.key]
                    const top = y(acc + v)
                    const h = y(acc) - top - (j < segs.length - 1 ? 2 : 0)
                    acc += v
                    const last = j === segs.length - 1
                    return <path key={s.key} d={roundTop(x, top, w, Math.max(h, 1), last ? 4 : 0)} fill={s.key === 'NOT_EVALUATED' ? `url(#h${pid})` : s.fill} />
                  })}
                  <text x={pad.l + i * bw + bw / 2} y={H - 8} textAnchor="middle" className="fill-[var(--muted)] text-[11px]">
                    {dayLabel(d.day)}
                  </text>
                  {d.total > 0 && (
                    <text x={pad.l + i * bw + bw / 2} y={y(d.total) - 6} textAnchor="middle" className="num fill-[var(--ink-2)] text-[11px] font-semibold">
                      {d.total}
                    </text>
                  )}
                </g>
              )
            })}
          </svg>
          {hover !== null && (
            <div className="pointer-events-none absolute top-2 z-10 rounded-md border border-line bg-surface px-3 py-2 text-xs shadow-pop" style={{ left: `clamp(0px, calc(${((pad.l + hover * bw + bw) / W) * 100}% + 4px), calc(100% - 11rem))` }}>
              <p className="mb-1 font-bold capitalize">{dayLabel(data[hover].day)}</p>
              {SERIES.map((s) => (
                <p key={s.key} className="flex justify-between gap-6 text-ink-2">
                  <span>{s.label}</span>
                  <span className="num font-semibold text-ink">{data[hover][s.key]}</span>
                </p>
              ))}
            </div>
          )}
        </div>
      ) : (
        <table className="w-full text-sm">
          <caption className="sr-only">Validations par jour et par statut</caption>
          <thead>
            <tr className="border-b border-line text-left text-xs text-muted">
              <th className="py-2 font-semibold">Jour</th>
              {SERIES.map((s) => (
                <th key={s.key} className="py-2 text-right font-semibold">
                  {s.label}
                </th>
              ))}
              <th className="py-2 text-right font-semibold">Total</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.day} className="border-b border-line last:border-0">
                <td className="py-1.5 capitalize">{dayLabel(d.day)}</td>
                {SERIES.map((s) => (
                  <td key={s.key} className="py-1.5 text-right">
                    {d[s.key]}
                  </td>
                ))}
                <td className="py-1.5 text-right font-semibold">{d.total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

function roundTop(x: number, y: number, w: number, h: number, r: number) {
  const rr = Math.min(r, h, w / 2)
  return `M${x},${y + h}V${y + rr}Q${x},${y} ${x + rr},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h}Z`
}
