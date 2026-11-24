import clsx from 'clsx'
import { CircleAlert, CircleCheck, Info, PowerOff } from 'lucide-react'
import type { CanonicalReport, ZScoreItem } from '@/api/contracts'
import { Disclosure } from '@/components/ui/overlays'
import { AI_REASONS } from '@/lib/labels'
import { money, num } from '@/lib/format'
import { ContributionChart, ZScoreChart } from './AnalysisCharts'

/**
 * Analyse des anomalies rédigée pour un visiteur non spécialiste. Tout ce qui est affiché recopie le rapport du
 * service (alerte du modèle, niveaux d'écart, contributions) : l'interface ne calcule ni score ni seuil.
 */

const PLAIN: Record<string, string> = {
  total_ht: 'Montant hors taxes',
  total_tva: 'Montant de TVA',
  ratio_tva_ht: 'Poids de la TVA dans le hors taxes',
  taux_tva: 'Taux de TVA principal',
  nb_ventilations_tva: 'Nombre de taux de TVA différents',
  nb_lignes: 'Nombre de lignes',
  ecart_tva_ventilations_ht: 'Écart sur le total de TVA',
}

const label = (f: string) => PLAIN[f] ?? f

function fmt(f: string, v: number, typical = false) {
  if (typical && (f === 'nb_lignes' || f === 'nb_ventilations_tva')) return `environ ${num(Math.round(v), 0)}`
  if (f === 'total_ht' || f === 'total_tva' || f === 'ecart_tva_ventilations_ht') return money(v)
  if (f === 'taux_tva') return `${num(v, v % 1 ? 1 : 0)} %`
  if (f === 'ratio_tva_ht') return `${num(v * 100, 1)} %`
  return num(v, v % 1 ? 1 : 0)
}

type Verdict = 'usual' | 'unusual' | 'very'

function verdictOf(it: ZScoreItem): Verdict {
  if (it.level === 'TRES_ATYPIQUE') return 'very'
  if (it.level === 'ATYPIQUE') return 'unusual'
  if (it.level === 'NON_VARIANT') return it.differs_from_constant ? 'unusual' : 'usual'
  return 'usual'
}

function sentence(it: ZScoreItem, v: Verdict) {
  if (v === 'usual') return 'Dans la normale.'
  const higher = it.z_score === null ? it.value > it.mean : it.z_score > 0
  const word = v === 'very' ? 'beaucoup' : 'nettement'
  return `${word.charAt(0).toUpperCase() + word.slice(1)} ${higher ? 'plus élevé' : 'plus bas'} que d’habitude.`
}

const CHIP: Record<Verdict, { text: string; cls: string }> = {
  usual: { text: 'Normal', cls: 'bg-ok-soft text-ok-ink' },
  unusual: { text: 'Inhabituel', cls: 'bg-prio-soft text-prio-ink' },
  very: { text: 'Très inhabituel', cls: 'bg-err-soft text-err-ink' },
}

/** Position du document sur une échelle simple : la zone claire est la plage habituelle. */
function Scale({ it, v }: { it: ZScoreItem; v: Verdict }) {
  const LIM = 4
  const z = it.z_score ?? (v === 'usual' ? 0 : it.value > it.mean ? LIM : -LIM)
  const pos = ((Math.max(-LIM, Math.min(LIM, z)) + LIM) / (2 * LIM)) * 100
  const band = (2 / LIM) * 50
  return (
    <div className="relative h-2 w-full rounded-full bg-surface-2" aria-hidden>
      <div className="absolute inset-y-0 rounded-full bg-ok-soft" style={{ left: `${50 - band}%`, width: `${band * 2}%` }} />
      <div
        className={clsx('absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface', v === 'usual' ? 'bg-ok' : v === 'very' ? 'bg-err' : 'bg-prio')}
        style={{ left: `${pos}%` }}
      />
    </div>
  )
}

export function PlainAnalysis({ report }: { report: CanonicalReport }) {
  const ai = report.analyse_ia
  if (!ai)
    return (
      <Note icon={<PowerOff className="size-5" aria-hidden />} title="Analyse non disponible sur ce service">
        Le résultat de la validation reste complet : cette analyse n’est qu’un avis complémentaire sur les montants.
      </Note>
    )
  if (!ai.disponible)
    return (
      <Note icon={<Info className="size-5" aria-hidden />} title="Les montants de ce document n’ont pas pu être analysés">
        {AI_REASONS[ai.raison ?? ''] ?? 'Certaines informations nécessaires sont absentes ou illisibles.'} Le résultat de la validation n’est pas concerné.
      </Note>
    )

  const items = ai.analyse_zscore?.items ?? []
  const rows = items.map((it) => ({ it, v: verdictOf(it) }))
  const flagged = rows.filter((r) => r.v !== 'usual')
  const attention = !!ai.alerte || ai.severite_finale === 'REVIEW' || flagged.length > 0
  const shap = ai.explication_shap
  const drivers = shap
    ? [...shap.contributions].filter((c) => Math.abs(c.contribution_probability) > 0).sort((a, b) => Math.abs(b.contribution_probability) - Math.abs(a.contribution_probability)).slice(0, 3)
    : []

  return (
    <div className="space-y-6">
      <div className={clsx('flex gap-4 rounded-xl border p-5 sm:p-6', attention ? 'border-prio-line bg-prio-soft' : 'border-ok-line bg-ok-soft')}>
        <span className={clsx('grid size-11 shrink-0 place-items-center rounded-full', attention ? 'bg-prio text-white dark:text-ground' : 'bg-ok text-white dark:text-ground')}>
          {attention ? <CircleAlert className="size-5" aria-hidden /> : <CircleCheck className="size-5" aria-hidden />}
        </span>
        <div className="min-w-0">
          <p className="text-lg font-bold leading-snug">{attention ? 'Des montants sortent de l’ordinaire' : 'Rien d’inhabituel dans les montants'}</p>
          <p className="mt-1 max-w-prose text-sm text-ink-2">
            {attention
              ? 'Ce n’est pas forcément une erreur, mais nous vous conseillons de faire vérifier ces montants par une personne avant d’envoyer le document.'
              : 'Les montants et la TVA de ce document ressemblent à ceux d’une facture habituelle. Aucune vérification particulière n’est conseillée.'}
          </p>
          <p className="mt-3 text-xs text-muted">Cet avis complète la validation sans la modifier.</p>
        </div>
      </div>

      {rows.length > 0 && (
        <section className="panel" aria-labelledby="pa-rows">
          <header className="border-b border-line px-5 py-4">
            <h3 id="pa-rows" className="text-md font-bold">
              Ce que nous avons regardé
            </h3>
            <p className="text-sm text-muted">Chaque valeur du document comparée à celle d’une facture habituelle. La zone verte correspond à la normale.</p>
          </header>
          <ul className="divide-y divide-line">
            {rows.map(({ it, v }) => (
              <li key={it.feature} className="grid gap-x-6 gap-y-2 px-5 py-4 sm:grid-cols-[minmax(0,1.3fr)_minmax(8rem,1fr)_auto] sm:items-center">
                <div className="min-w-0">
                  <p className="text-sm font-semibold">{label(it.feature)}</p>
                  <p className="num text-sm text-ink-2">
                    Ce document : <span className="font-semibold text-ink">{fmt(it.feature, it.value)}</span>
                    <span className="text-muted"> · en général : {fmt(it.feature, it.mean, true)}</span>
                  </p>
                </div>
                <div>
                  <Scale it={it} v={v} />
                  <p className="mt-1.5 text-xs text-muted">{sentence(it, v)}</p>
                </div>
                <span className={clsx('justify-self-start rounded-full px-2.5 py-1 text-xs font-semibold sm:justify-self-end', CHIP[v].cls)}>{CHIP[v].text}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {drivers.length > 0 && (
        <section className="panel p-5" aria-labelledby="pa-drivers">
          <h3 id="pa-drivers" className="text-md font-bold">
            Ce qui a le plus pesé dans cet avis
          </h3>
          <ol className="mt-3 space-y-2">
            {drivers.map((c, i) => (
              <li key={c.feature} className="flex items-baseline gap-3 text-sm">
                <span className="num grid size-6 shrink-0 place-items-center rounded-full bg-surface-2 text-xs font-bold text-ink-2">{i + 1}</span>
                <span>
                  <span className="font-semibold">{label(c.feature)}</span>
                  <span className="text-ink-2"> ({fmt(c.feature, c.value)}) : {c.contribution_probability > 0 ? 'a renforcé la vigilance.' : 'a plutôt rassuré.'}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {(ai.analyse_zscore || shap) && (
        <Disclosure summary="Voir le détail chiffré">
          <div className="space-y-6 pt-2">
            {shap?.available && shap.model_output !== null && <ScoreGauge p={shap.model_output} threshold={shap.probability_threshold} typical={shap.base_value} alert={!!ai.alerte} />}
            {ai.analyse_zscore && <ZScoreChart items={ai.analyse_zscore.items} />}
            {shap && <ContributionChart shap={shap} />}
          </div>
        </Disclosure>
      )}
    </div>
  )
}

/**
 * Indice d'anomalie en jauge : la probabilité « atypique » calculée par le modèle (p), le seuil d'alerte du service (τ)
 * et la valeur d'une facture typique (base). Tout provient de l'explication renvoyée par le service.
 */
function ScoreGauge({ p, threshold, typical, alert }: { p: number; threshold: number; typical: number; alert: boolean }) {
  const pct = (v: number) => Math.round(Math.max(0, Math.min(1, v)) * 100)
  const value = pct(p)
  const shown = p > 0 && value === 0 ? '< 1' : String(value)
  const tau = pct(threshold)
  const base = pct(typical)
  // Demi-cercle de 180° : 0 à gauche, 100 à droite.
  const R = 80
  const C = { x: 100, y: 96 }
  const at = (v: number, r = R) => {
    const a = Math.PI * (1 - v / 100)
    return { x: C.x + r * Math.cos(a), y: C.y - r * Math.sin(a) }
  }
  const arc = (from: number, to: number) => {
    const s = at(from)
    const e = at(to)
    return `M ${s.x.toFixed(2)} ${s.y.toFixed(2)} A ${R} ${R} 0 0 1 ${e.x.toFixed(2)} ${e.y.toFixed(2)}`
  }
  const tickIn = at(tau, R - 14)
  const tickOut = at(tau, R + 14)
  const above = p >= threshold
  return (
    <section className="rounded-lg border border-line bg-surface p-5" aria-labelledby="gauge-t">
      <h4 id="gauge-t" className="text-sm font-semibold">
        En bref : l’indice d’anomalie
      </h4>
      <div className="mt-3 grid items-center gap-6 sm:grid-cols-[14rem_minmax(0,1fr)]">
        <figure className="mx-auto w-56 sm:mx-0">
          <svg viewBox="0 0 200 116" className="w-full" role="img" aria-label={`Indice d’anomalie ${shown} sur 100 ; seuil d’alerte ${tau} sur 100`}>
            <path d={arc(0, 100)} fill="none" stroke="var(--surface-3)" strokeWidth="16" strokeLinecap="round" />
            {value > 0 && <path d={arc(0, value)} fill="none" stroke="var(--prio)" strokeWidth="16" strokeLinecap="round" />}
            <line x1={tickIn.x} y1={tickIn.y} x2={tickOut.x} y2={tickOut.y} stroke="var(--ink)" strokeWidth="2" />
            <text x={C.x} y={C.y - 14} textAnchor="middle" className="num" fill="var(--ink)" style={{ fontSize: 30, fontWeight: 700 }}>
              {shown}
            </text>
            <text x={C.x} y={C.y + 4} textAnchor="middle" fill="var(--muted)" style={{ fontSize: 11 }}>
              sur 100
            </text>
            <text x={20} y={112} textAnchor="middle" fill="var(--muted)" style={{ fontSize: 10 }}>
              0
            </text>
            <text x={180} y={112} textAnchor="middle" fill="var(--muted)" style={{ fontSize: 10 }}>
              100
            </text>
          </svg>
          <figcaption className="mt-1 flex items-center justify-center gap-2 text-xs text-muted">
            <span className="inline-block h-3 w-0.5 bg-ink" aria-hidden /> Seuil d’alerte : <span className="num font-semibold text-ink">{tau}</span>
          </figcaption>
        </figure>
        <div className="space-y-2 text-sm text-ink-2">
          <p className="text-md font-semibold text-ink">
            {alert || above ? `Indice de ${shown} sur 100 : au-dessus du seuil d’alerte.` : `Indice de ${shown} sur 100 : sous le seuil d’alerte.`}
          </p>
          <p>
            Plus l’indice est élevé, plus les montants de ce document s’éloignent de ceux des factures habituelles. Le service signale le document à partir de{' '}
            <span className="num font-semibold text-ink">{tau}</span> ; une facture typique se situe autour de <span className="num font-semibold text-ink">{base}</span>.
          </p>
          <p className="text-xs text-muted">Un indice élevé n’est pas une erreur : c’est une invitation à faire relire les montants. Il ne modifie jamais le résultat de la validation.</p>
        </div>
      </div>
    </section>
  )
}

function Note({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-4 rounded-lg border border-line bg-surface p-5">
      <span className="grid size-10 shrink-0 place-items-center rounded-full bg-surface-2 text-muted">{icon}</span>
      <div>
        <p className="font-bold">{title}</p>
        <p className="mt-1 max-w-prose text-sm text-ink-2">{children}</p>
      </div>
    </div>
  )
}
