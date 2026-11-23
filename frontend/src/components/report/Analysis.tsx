import { Activity, Info, PowerOff, ShieldCheck } from 'lucide-react'
import type { CanonicalReport } from '@/api/contracts'
import { ComplianceBadge, PriorityBadge } from '@/components/status/Status'
import { Code } from '@/components/ui/core'
import { Disclosure, InfoTip } from '@/components/ui/overlays'
import { FEATURE_LABELS } from '@/demo/analysis'
import { AI_REASONS, priorityContext, SEVERITY } from '@/lib/labels'
import { num } from '@/lib/format'
import { ContributionChart, SignalGauge, ZScoreChart } from './AnalysisCharts'

export function AnalysisTab({ report }: { report: CanonicalReport }) {
  const ai = report.analyse_ia
  if (!ai)
    return (
      <StateCard icon={<PowerOff className="size-5" aria-hidden />} title="L’analyse des anomalies n’est pas activée sur ce service">
        Le résultat des contrôles reste complet : la conformité ne dépend jamais de cette analyse. Lorsqu’elle est activée, elle signale les documents qui ressemblent à des familles d’anomalies connues et explique pourquoi.
      </StateCard>
    )

  const sev = ai.severite_finale
  const shap = ai.explication_shap
  const z = ai.analyse_zscore
  const suspects = z?.suspect_features ?? []

  return (
    <div className="space-y-6">
      <p className="flex items-start gap-2.5 rounded-md border border-line bg-surface p-3.5 text-sm text-ink-2">
        <ShieldCheck className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden />
        <span>
          L’analyse des anomalies complète les contrôles. Elle ne détermine pas à elle seule la conformité du document, qui reste{' '}
          <span className="inline-block align-middle">
            <ComplianceBadge status={report.compliance_status} size="sm" />
          </span>
          .
        </span>
      </p>

      {!ai.disponible ? (
        <StateCard icon={<Info className="size-5" aria-hidden />} title="Analyse indisponible pour ce document">
          {AI_REASONS[ai.raison ?? ''] ?? 'Les caractéristiques nécessaires n’ont pas pu être calculées.'} La priorité d’examen repose alors sur les seuls contrôles :{' '}
          <span className="font-semibold">{SEVERITY[sev].label.toLowerCase()}</span>.
          <span className="mt-3 block">
            <Code>{ai.raison}</Code>
          </span>
        </StateCard>
      ) : (
        <>
          {/* Trois mesures distinctes, trois unités distinctes */}
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="panel p-5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-bold">Signal du modèle</p>
                <InfoTip label="À propos du signal du modèle">Classifieur Random Forest entraîné sur des données synthétiques de familles d’anomalies. Sa sortie est une probabilité d’anomalie comparée à un seuil de décision fixé lors de l’entraînement.</InfoTip>
              </div>
              <p className="mt-2 text-lg font-bold leading-snug">{ai.alerte ? 'Ressemble aux anomalies apprises' : 'Ne ressemble pas aux anomalies apprises'}</p>
              {shap ? (
                <div className="mt-4">
                  <p className="num mb-2 text-sm text-ink-2">
                    Probabilité d’anomalie <span className="font-bold text-ink">{shap.model_output.toLocaleString('fr-FR', { minimumFractionDigits: 3, maximumFractionDigits: 3 })}</span>
                  </p>
                  <SignalGauge output={shap.model_output} threshold={shap.probability_threshold} />
                </div>
              ) : (
                <p className="mt-3 text-xs text-muted">La probabilité détaillée accompagne l’explication des résultats, non disponible ici. Score brut transmis : <span className="num font-semibold">{num(ai.score, 3)}</span>.</p>
              )}
            </div>
            <div className="panel p-5">
              <p className="text-sm font-bold">Priorité d’examen</p>
              <div className="mt-2">
                <PriorityBadge severity={sev} size="lg" report={report} />
              </div>
              <p className="mt-3 text-sm text-ink-2">{priorityContext(report).text}</p>
            </div>
            <div className="panel p-5">
              <p className="text-sm font-bold">Écarts statistiques</p>
              <p className="num mt-2 text-lg font-bold">
                {suspects.length} caractéristique{suspects.length > 1 ? 's' : ''} sur {z?.items.length ?? 0}
              </p>
              <p className="mt-1 text-sm text-ink-2">{suspects.length ? `Hors de la plage habituelle : ${suspects.map((s) => { const l = FEATURE_LABELS[s] ?? s; return l.charAt(0).toLowerCase() + l.slice(1) }).join(', ')}.` : 'Toutes dans la plage habituelle du jeu de référence.'}</p>
            </div>
          </div>

          {z && (
            <section className="panel" aria-labelledby="z-t">
              <header className="border-b border-line px-5 py-4">
                <h3 id="z-t" className="text-md font-bold">
                  Écarts à la référence
                </h3>
                <p className="max-w-prose text-sm text-muted">Pour chaque caractéristique, l’écart entre la valeur du document et la moyenne du jeu de référence, en nombre d’écarts types (z-score). Au-delà de 2 : atypique ; au-delà de 3 : très atypique.</p>
              </header>
              <div className="p-5">
                <ZScoreChart items={z.items} />
              </div>
            </section>
          )}

          {shap ? (
            <section className="panel" aria-labelledby="shap-t">
              <header className="border-b border-line px-5 py-4">
                <h3 id="shap-t" className="text-md font-bold">
                  Explication des résultats
                </h3>
                <p className="max-w-prose text-sm text-muted">Comment chaque caractéristique a déplacé la sortie du modèle, en probabilité d’anomalie (contributions de Shapley). Elles décrivent le raisonnement du modèle, pas la cause métier d’un écart.</p>
              </header>
              <div className="p-5">
                <ContributionChart shap={shap} />
              </div>
            </section>
          ) : (
            <StateCard icon={<Activity className="size-5" aria-hidden />} title="Explication des résultats indisponible">
              Le signal du modèle et les écarts statistiques restent affichés ; seule la décomposition de la sortie du modèle par caractéristique n’est pas fournie par le service.
            </StateCard>
          )}

          <div className="panel-quiet p-5">
            <p className="text-sm font-bold">Limites utiles à la décision</p>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-ink-2 marker:text-muted">
              <li>{ai.avertissement}</li>
              {z && <li>{z.limits}</li>}
              {shap && <li>{shap.limits}</li>}
            </ul>
            <Disclosure className="mt-3" summary="Détails techniques de l’analyse">
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
                <dt className="text-muted">Modèle</dt>
                <dd>
                  <Code>{ai.modele_version}</Code> <Code>{ai.methode}</Code>
                </dd>
                {z && (
                  <>
                    <dt className="text-muted">Population de référence</dt>
                    <dd>
                      <Code>{z.reference_population}</Code>
                    </dd>
                  </>
                )}
                {shap && (
                  <>
                    <dt className="text-muted">Méthode d’explication</dt>
                    <dd>
                      <Code>{shap.method}</Code>
                    </dd>
                    <dt className="text-muted">Valeur de base · seuil</dt>
                    <dd className="num">
                      {num(shap.base_value, 4)} · {num(shap.probability_threshold, 4)}
                    </dd>
                  </>
                )}
                <dt className="text-muted">Raisons de la priorité</dt>
                <dd className="flex flex-wrap gap-1">
                  {ai.severite.reasons.map((r) => (
                    <Code key={r}>{r}</Code>
                  ))}
                </dd>
              </dl>
            </Disclosure>
          </div>
        </>
      )}
    </div>
  )
}

export function StateCard({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-4 rounded-lg border border-line bg-surface p-5">
      <span className="grid size-10 shrink-0 place-items-center rounded-full bg-surface-2 text-muted">{icon}</span>
      <div>
        <p className="font-bold">{title}</p>
        <div className="mt-1 max-w-prose text-sm text-ink-2">{children}</div>
      </div>
    </div>
  )
}
