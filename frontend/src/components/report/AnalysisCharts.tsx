import clsx from 'clsx'
import { useState } from 'react'
import type { AiAnalysis, ZScoreItem } from '@/api/contracts'
import { Segmented } from '@/components/ui/overlays'
import { FEATURE_LABELS } from '@/demo/analysis'
import { money, num, signed } from '@/lib/format'

const p3 = (v: number) => v.toLocaleString('fr-FR', { minimumFractionDigits: 3, maximumFractionDigits: 3 })

const LEVEL: Record<ZScoreItem['level'], string> = { NORMAL: 'Habituel', ATYPIQUE: 'Atypique', TRES_ATYPIQUE: 'Très atypique', NON_VARIANT: 'Non défini' }
const MONEY = new Set(['total_ht', 'total_tva'])
const fmtValue = (f: string, v: number) => (MONEY.has(f) ? money(v) : f === 'taux_tva' ? `${num(v, 2)} %` : f === 'ratio_tva_ht' ? num(v, 3) : f === 'ecart_tva_ventilations_ht' ? num(v, 4) : num(v, 0))

/**
 * Écarts à la référence : un z-score par caractéristique, en écarts types. Échelle bornée à ±6 pour garder les
 * petites valeurs lisibles ; une valeur au-delà est marquée « hors échelle » et sa valeur exacte reste affichée.
 */
export function ZScoreChart({ items }: { items: ZScoreItem[] }) {
  const suspect = items.findIndex((i) => i.level === 'ATYPIQUE' || i.level === 'TRES_ATYPIQUE')
  const [sel, setSel] = useState(suspect === -1 ? 0 : suspect)
  const [view, setView] = useState<'chart' | 'table'>('chart')
  const LIM = 6
  const pos = (z: number) => ((Math.max(-LIM, Math.min(LIM, z)) + LIM) / (2 * LIM)) * 100
  const current = items[sel]
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2" aria-label="Légende">
          <li className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-4 rounded-[3px] bg-chart-pos" aria-hidden /> Au-dessus de la référence
          </li>
          <li className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-4 rounded-[3px] bg-chart-neg" aria-hidden /> Au-dessous
          </li>
          <li className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-4 rounded-[3px] border border-dashed border-line-strong bg-surface-2" aria-hidden /> Zone habituelle (±2)
          </li>
        </ul>
        <Segmented label="Présentation des écarts" size="sm" value={view} onChange={setView} options={[{ value: 'chart', label: 'Graphique' }, { value: 'table', label: 'Tableau' }]} />
      </div>

      {view === 'chart' ? (
        <>
          {/* Axe */}
          <div className="grid grid-cols-[minmax(8rem,11rem)_1fr_5.5rem] items-end gap-3 pb-1 text-2xs text-muted max-sm:grid-cols-[1fr_4.5rem]">
            <span className="max-sm:hidden">Caractéristique</span>
            <div className="relative h-4 max-sm:col-span-2 max-sm:order-last">
              {[-6, -3, -2, 0, 2, 3, 6].map((t) => (
                <span key={t} className="num absolute -translate-x-1/2" style={{ left: `${pos(t)}%` }}>
                  {t > 0 ? `+${t}` : t === 0 ? '0' : `−${-t}`}
                </span>
              ))}
            </div>
            <span className="text-right max-sm:hidden">z</span>
          </div>
          <ul className="space-y-1" role="listbox" aria-label="Écarts par caractéristique ; choisissez-en une pour lire son détail">
            {items.map((it, i) => {
              const z = it.z_score
              const out = z !== null && Math.abs(z) > LIM
              const left = z === null ? 50 : Math.min(pos(0), pos(z))
              const width = z === null ? 0 : Math.max(0.6, Math.abs(pos(z) - pos(0)))
              return (
                <li
                  key={it.feature}
                  role="option"
                  aria-selected={sel === i}
                  tabIndex={0}
                  onClick={() => setSel(i)}
                  onKeyDown={(e) => {
                    if (e.key === 'ArrowDown') setSel(Math.min(items.length - 1, i + 1))
                    if (e.key === 'ArrowUp') setSel(Math.max(0, i - 1))
                  }}
                  className={clsx('grid cursor-pointer grid-cols-[minmax(8rem,11rem)_1fr_5.5rem] items-center gap-3 rounded-md px-1.5 py-1.5 transition-colors max-sm:grid-cols-[1fr_4.5rem]', sel === i ? 'bg-surface-2' : 'hover:bg-surface-2/60')}
                >
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold leading-tight">{FEATURE_LABELS[it.feature] ?? it.feature}</span>
                    <span className="num block truncate text-xs text-muted">{fmtValue(it.feature, it.value)}</span>
                  </span>
                  <div className="relative h-7 max-sm:order-last max-sm:col-span-2">
                    <div className="absolute inset-y-0 rounded-sm border-x border-dashed border-line-strong bg-surface-2" style={{ left: `${pos(-2)}%`, width: `${pos(2) - pos(-2)}%` }} />
                    {[-3, 3].map((t) => (
                      <div key={t} className="absolute inset-y-0 border-l border-dotted border-line-strong" style={{ left: `${pos(t)}%` }} />
                    ))}
                    <div className="absolute inset-y-0 w-px bg-chart-axis" style={{ left: `${pos(0)}%` }} />
                    {z === null ? (
                      <span className="absolute inset-y-0 left-1/2 ml-2 flex items-center text-2xs italic text-muted">écart type nul : z non défini</span>
                    ) : (
                      <div className={clsx('absolute top-1.5 h-4', z >= 0 ? 'rounded-r-[4px] bg-chart-pos' : 'rounded-l-[4px] bg-chart-neg')} style={{ left: `${left}%`, width: `${width}%` }} />
                    )}
                    {out && (
                      <span className="absolute right-0 top-1/2 -translate-y-1/2 translate-x-full pl-0.5 text-xs font-bold text-chart-pos" aria-hidden>
                        ›
                      </span>
                    )}
                  </div>
                  <span className="text-right">
                    <span className="num block text-sm font-bold">{z === null ? '—' : signed(z, 2)}</span>
                    <span className={clsx('block text-2xs font-semibold', it.level === 'TRES_ATYPIQUE' || it.level === 'ATYPIQUE' ? 'text-prio-ink' : 'text-muted')}>
                      {LEVEL[it.level]}
                      {out && ' · hors échelle'}
                    </span>
                  </span>
                </li>
              )
            })}
          </ul>
          {current && (
            <div className="mt-4 rounded-md border border-line bg-surface p-4" aria-live="polite">
              <p className="text-sm font-bold">{FEATURE_LABELS[current.feature] ?? current.feature}</p>
              <p className="mt-1 text-sm text-ink-2">{current.interpretation}</p>
              <dl className="num mt-3 grid grid-cols-3 gap-3 text-xs">
                <div>
                  <dt className="text-muted">Valeur du document</dt>
                  <dd className="font-semibold">{fmtValue(current.feature, current.value)}</dd>
                </div>
                <div>
                  <dt className="text-muted">Moyenne de référence</dt>
                  <dd className="font-semibold">{fmtValue(current.feature, current.mean)}</dd>
                </div>
                <div>
                  <dt className="text-muted">Écart type</dt>
                  <dd className="font-semibold">{current.std === 0 ? '0 (constant)' : fmtValue(current.feature, current.std)}</dd>
                </div>
              </dl>
            </div>
          )}
        </>
      ) : (
        <ZTable items={items} />
      )}
    </div>
  )
}

function ZTable({ items }: { items: ZScoreItem[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[34rem] text-sm">
        <caption className="sr-only">Écarts statistiques par caractéristique</caption>
        <thead>
          <tr className="border-b border-line text-left text-xs text-muted">
            <th className="py-2 font-semibold">Caractéristique</th>
            <th className="py-2 text-right font-semibold">Valeur</th>
            <th className="py-2 text-right font-semibold">Moyenne</th>
            <th className="py-2 text-right font-semibold">Écart type</th>
            <th className="py-2 text-right font-semibold">z</th>
            <th className="py-2 pl-4 font-semibold">Niveau</th>
          </tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.feature} className="border-b border-line last:border-0">
              <td className="py-2">{FEATURE_LABELS[i.feature] ?? i.feature}</td>
              <td className="py-2 text-right">{fmtValue(i.feature, i.value)}</td>
              <td className="py-2 text-right">{fmtValue(i.feature, i.mean)}</td>
              <td className="py-2 text-right">{fmtValue(i.feature, i.std)}</td>
              <td className="py-2 text-right font-semibold">{i.z_score === null ? '—' : signed(i.z_score, 2)}</td>
              <td className="py-2 pl-4">{LEVEL[i.level]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/**
 * Explication des résultats : contributions de Shapley, en cascade depuis la valeur de base jusqu'à la sortie du
 * modèle. Unité : probabilité d'anomalie (échelle 0 à 1), jamais confondue avec les écarts types du z-score.
 */
export function ContributionChart({ shap }: { shap: NonNullable<AiAnalysis['explication_shap']> }) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  const [hover, setHover] = useState<string | null>(null)
  const x = (p: number) => Math.max(0, Math.min(1, p)) * 100
  let acc = shap.base_value
  const rows = shap.contributions.map((c) => {
    const start = acc
    acc += c.contribution_probability
    return { ...c, start, end: acc }
  })
  const fmtP = p3
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-2" aria-label="Légende">
          <li className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-4 rounded-[3px] bg-chart-pos" aria-hidden /> Pousse vers « anomalie »
          </li>
          <li className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-4 rounded-[3px] bg-chart-neg" aria-hidden /> Pousse vers « normal »
          </li>
          <li className="inline-flex items-center gap-1.5">
            <span className="h-3 border-l-2 border-dashed border-prio" aria-hidden /> Seuil de décision
          </li>
        </ul>
        <Segmented label="Présentation des contributions" size="sm" value={view} onChange={setView} options={[{ value: 'chart', label: 'Graphique' }, { value: 'table', label: 'Tableau' }]} />
      </div>
      {view === 'chart' ? (
        <div className="relative">
          <div className="grid grid-cols-[minmax(8rem,11rem)_1fr_4.5rem] gap-3 pb-1 text-2xs text-muted max-sm:grid-cols-[1fr_4rem]">
            <span className="max-sm:hidden" />
            <div className="relative h-4 max-sm:col-span-2 max-sm:order-last">
              {[0, 0.25, 0.5, 0.75, 1].map((t) => (
                <span key={t} className="num absolute -translate-x-1/2" style={{ left: `${x(t)}%` }}>
                  {num(t, 2)}
                </span>
              ))}
            </div>
            <span />
          </div>
          <div className="relative">
            <div className="pointer-events-none absolute inset-y-0 grid w-full grid-cols-[minmax(8rem,11rem)_1fr_4.5rem] gap-3 max-sm:grid-cols-[1fr_4rem]" aria-hidden>
              <span className="max-sm:hidden" />
              <div className="relative max-sm:hidden">
                <div className="absolute inset-y-0 border-l-2 border-dashed border-prio" style={{ left: `${x(shap.probability_threshold)}%` }} />
              </div>
            </div>
            <ul className="space-y-1">
              <Row label="Valeur de base" sub="moyenne sur le fond de référence" value={fmtP(shap.base_value)}>
                <Marker at={x(shap.base_value)} />
              </Row>
              {rows.map((r) => {
                const lo = Math.min(r.start, r.end)
                const w = Math.max(0.4, x(Math.max(r.start, r.end)) - x(lo))
                const up = r.contribution_probability >= 0
                return (
                  <Row key={r.feature} label={FEATURE_LABELS[r.feature] ?? r.feature} sub={fmtValue(r.feature, r.value)} value={(up ? '+' : '−') + fmtP(Math.abs(r.contribution_probability))} active={hover === r.feature} onHover={(h) => setHover(h ? r.feature : null)}>
                    <div className={clsx('absolute top-1.5 h-4 rounded-[4px]', up ? 'bg-chart-pos' : 'bg-chart-neg')} style={{ left: `${x(lo)}%`, width: `${w}%` }} />
                  </Row>
                )
              })}
              <Row label="Sortie du modèle" sub="probabilité d’anomalie" value={fmtP(shap.model_output)} strong>
                <Marker at={x(shap.model_output)} strong />
              </Row>
            </ul>
          </div>
          <p className="mt-3 text-xs text-muted">
            Lecture : la cascade part de la valeur moyenne du modèle ({fmtP(shap.base_value)}) et additionne la contribution de chaque caractéristique jusqu’à la sortie ({fmtP(shap.model_output)}). Le seuil de décision est {fmtP(shap.probability_threshold)}.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[30rem] text-sm">
            <caption className="sr-only">Contributions des caractéristiques à la sortie du modèle</caption>
            <thead>
              <tr className="border-b border-line text-left text-xs text-muted">
                <th className="py-2 font-semibold">Caractéristique</th>
                <th className="py-2 text-right font-semibold">Valeur</th>
                <th className="py-2 text-right font-semibold">Contribution (probabilité)</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-line">
                <td className="py-2 text-muted">Valeur de base</td>
                <td />
                <td className="py-2 text-right">{fmtP(shap.base_value)}</td>
              </tr>
              {rows.map((r) => (
                <tr key={r.feature} className="border-b border-line">
                  <td className="py-2">{FEATURE_LABELS[r.feature] ?? r.feature}</td>
                  <td className="py-2 text-right">{fmtValue(r.feature, r.value)}</td>
                  <td className="py-2 text-right font-semibold">{(r.contribution_probability >= 0 ? '+' : '−') + fmtP(Math.abs(r.contribution_probability))}</td>
                </tr>
              ))}
              <tr>
                <td className="py-2 font-bold">Sortie du modèle</td>
                <td />
                <td className="py-2 text-right font-bold">{fmtP(shap.model_output)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function Row({ label, sub, value, children, strong, active, onHover }: { label: string; sub: string; value: string; children: React.ReactNode; strong?: boolean; active?: boolean; onHover?: (h: boolean) => void }) {
  return (
    <li onMouseEnter={() => onHover?.(true)} onMouseLeave={() => onHover?.(false)} className={clsx('grid grid-cols-[minmax(8rem,11rem)_1fr_4.5rem] items-center gap-3 rounded-md px-1.5 py-1 max-sm:grid-cols-[1fr_4rem]', active && 'bg-surface-2', strong && 'border-t border-line pt-2')}>
      <span className="min-w-0">
        <span className={clsx('block text-sm leading-tight', strong ? 'font-bold' : 'font-semibold')}>{label}</span>
        <span className="num block truncate text-xs text-muted">{sub}</span>
      </span>
      <div className="relative h-7 max-sm:order-last max-sm:col-span-2">
        <div className="absolute inset-x-0 top-1/2 h-px bg-chart-grid" />
        {children}
      </div>
      <span className={clsx('num text-right text-sm', strong ? 'font-extrabold' : 'font-bold')}>{value}</span>
    </li>
  )
}

function Marker({ at, strong }: { at: number; strong?: boolean }) {
  return <div className={clsx('absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface', strong ? 'size-4 bg-ink' : 'size-3 bg-chart-axis')} style={{ left: `${at}%` }} />
}

/** Sortie du modèle face au seuil : une seule échelle (0 à 1), un seul repère de décision. */
export function SignalGauge({ output, threshold }: { output: number; threshold: number }) {
  return (
    <div>
      <div className="relative h-2 rounded-full bg-surface-3">
        <div className="absolute inset-y-0 left-0 rounded-full bg-prio" style={{ width: `${output * 100}%` }} />
        <div className="absolute -inset-y-1.5 border-l-2 border-dashed border-ink" style={{ left: `${threshold * 100}%` }} aria-hidden />
      </div>
      <div className="num mt-1.5 flex justify-between text-2xs text-muted">
        <span>0</span>
        <span style={{ marginLeft: `${threshold * 100 - 50}%` }}>seuil {p3(threshold)}</span>
        <span>1</span>
      </div>
    </div>
  )
}
