import clsx from 'clsx'
import { ArrowRight, Check, Download, EyeOff, FileLock2, Hand, Loader2, Wrench } from 'lucide-react'
import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/api/provider'
import { ApiError, type ApplyResponse, type CanonicalReport, type CorrectionProposal } from '@/api/contracts'
import { ErrorState, StateCard } from '@/components/feedback/States'
import { ComplianceBadge } from '@/components/status/Status'
import { Badge, Button, Code } from '@/components/ui/core'
import { Dialog } from '@/components/ui/overlays'
import { useCaps } from '@/lib/caps'
import { CORRECTION_TYPES } from '@/lib/labels'
import { saveDownload, useCorrections } from '@/lib/queries'
import { XmlSnippet } from './Findings'

type Phase = { kind: 'idle' } | { kind: 'applying'; step: 'candidate' | 'revalidation'; ids: string[] } | { kind: 'done'; res: ApplyResponse; report: CanonicalReport } | { kind: 'error'; error: unknown }

/** `onOpenReport` (page unique) remplace les liens vers une autre page ; `onRevalidated` reçoit l'identifiant du rapport du document corrigé. */
export function CorrectionsTab({ reportId, report, parentId, onOpenReport, onRevalidated }: { reportId: string; report: CanonicalReport; parentId: string | null; onOpenReport?: (id: string) => void; onRevalidated?: (newReportId: string) => void }) {
  const caps = useCaps()
  const [dismissed, setDismissed] = useState(false)
  const q = useCorrections(reportId, caps.corrections)
  const qc = useQueryClient()
  const [phase, setPhase] = useState<Phase>({ kind: 'idle' })
  const [confirm, setConfirm] = useState<CorrectionProposal | null>(null)
  const [confirmed, setConfirmed] = useState(false)

  if (report.corrections_appliquees?.length) return <AppliedView report={report} parentId={parentId} onOpenReport={onOpenReport} />
  if (!caps.corrections)
    return report.erreurs.length ? (
      <SuggestedFixes report={report} />
    ) : (
      <StateCard icon={<Wrench className="size-5" aria-hidden />} title="Rien à corriger">
        Ce document ne présente aucune erreur.
      </StateCard>
    )
  if (q.isLoading) return <p className="text-sm text-muted">Chargement des propositions…</p>
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const data = q.data!
  const proposals = data.corrections_proposees
  const doneRun = data.runs.find((x) => (x.status ?? x.revalidation_status) === 'REVALIDATED') ?? null
  const existing = doneRun && phase.kind !== 'done' ? <ExistingRun runId={doneRun.run_id} onRevalidated={onRevalidated} /> : null
  if (!proposals.length)
    return (
      existing ??
      (report.erreurs.length ? (
        <SuggestedFixes report={report} />
      ) : (
        <StateCard icon={<Check className="size-5" aria-hidden />} title="Rien à corriger">
          Ce document ne présente aucune erreur.
        </StateCard>
      ))
    )

  // Une version corrigée existe déjà : les propositions restent consultables, sans nouvelle application.
  const cap = doneRun ? { ...data.capability, apply_enabled: false, bulk_enabled: false } : data.capability
  const safe = proposals.filter((p) => p.auto_applicable && !p.destructive)

  async function apply(ids: string[], opts: { all?: boolean; destructive?: boolean }) {
    setPhase({ kind: 'applying', step: 'candidate', ids })
    try {
      const res = await api.applyCorrections(reportId, { correction_ids: opts.all ? [] : ids, source_sha256: data.source_sha256 ?? '', confirm_destructive: !!opts.destructive, apply_all_safe: !!opts.all })
      const report = await api.report(res.report_id)
      setPhase({ kind: 'done', res, report })
      if (res.revalidation_status === 'REVALIDATED') onRevalidated?.(res.report_id)
      qc.invalidateQueries({ queryKey: ['invoices'] })
    } catch (e) {
      setPhase({ kind: 'error', error: e })
      if (e instanceof ApiError && e.error_code === 'CORRECTION_ALREADY_APPLIED') q.refetch()
    }
  }

  if (dismissed)
    return (
      <StateCard icon={<EyeOff className="size-5" aria-hidden />} title="Corrections ignorées">
        Le document original reste la référence ; rien n’a été modifié. <button type="button" className="link font-semibold" onClick={() => setDismissed(false)}>Afficher de nouveau les propositions</button>
      </StateCard>
    )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-4 rounded-lg border border-line bg-surface p-4">
        <span className="grid size-10 place-items-center rounded-lg bg-surface-2 text-ink-2">
          <FileLock2 className="size-5" aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-bold">Le document original est préservé</p>
          <p className="text-sm text-ink-2">
            Une correction crée un nouveau fichier, distinct de l’original, puis le vérifie de nouveau entièrement.
          </p>
        </div>
      </div>

      {existing}
      {phase.kind === 'applying' && (
        <div className="panel p-5" aria-live="polite">
          <p className="flex items-center gap-2 font-bold">
            <Loader2 className="size-4 animate-spin text-primary" aria-hidden /> Création du document corrigé, puis revalidation complète…
          </p>
          <div className="indeterminate mt-3 h-1 rounded-full bg-surface-3" />
          <p className="mt-2 text-xs text-muted">Le document corrigé n’est pas considéré comme valide avant la fin de sa revalidation.</p>
        </div>
      )}
      {phase.kind === 'error' && (
        <>
          <ErrorState error={phase.error} onRetry={() => setPhase({ kind: 'idle' })} />
          {phase.error instanceof ApiError && phase.error.error_code === 'SOURCE_CHANGED' && <p className="text-sm text-ink-2">Relancez la validation du document actuel pour obtenir des propositions à jour.</p>}
        </>
      )}
      {phase.kind === 'done' && <DoneCard res={phase.res} report={phase.report} onBack={() => setPhase({ kind: 'idle' })} onOpenReport={onOpenReport} />}

      {phase.kind !== 'done' && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-ink-2">
              <span className="num font-bold text-ink">{proposals.length}</span> proposition{proposals.length > 1 ? 's' : ''} · <span className="num font-bold text-ink">{safe.length}</span> correction{safe.length > 1 ? 's' : ''} sûre{safe.length > 1 ? 's' : ''}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" icon={<EyeOff className="size-4" aria-hidden />} onClick={() => setDismissed(true)}>
                Ignorer les corrections
              </Button>
              <Button variant="primary" disabled={!cap.apply_enabled || !cap.bulk_enabled || safe.length === 0 || phase.kind === 'applying'} onClick={() => apply(safe.map((p) => p.id), { all: true })}>
                Appliquer toutes les corrections sûres{safe.length ? ` (${safe.length})` : ''}
              </Button>
            </div>
          </div>
          {(!cap.apply_enabled || !cap.bulk_enabled) && (
            <p className="rounded-md bg-surface-2 p-3 text-sm text-ink-2">
              {doneRun ? 'Ces propositions ont déjà été appliquées à ce fichier : consultez la version corrigée ci-dessus.' : !cap.apply_enabled ? 'L’application des corrections n’est pas activée sur ce service : les propositions sont à reporter vous-même dans votre logiciel.' : 'L’application groupée n’est pas activée sur ce service : appliquez les corrections une par une.'}
            </p>
          )}
          <p className="text-xs text-muted">Une correction sûre réorganise la structure sans modifier ni supprimer aucune valeur. Les suppressions demandent toujours une confirmation et ne font jamais partie de l’application groupée.</p>

          <ol className="space-y-3">
            {proposals.map((p, i) => (
              <ProposalCard key={p.id} p={p} index={i} applyEnabled={cap.apply_enabled} busy={phase.kind === 'applying'} onApply={() => (p.destructive ? (setConfirmed(false), setConfirm(p)) : apply([p.id], {}))} />
            ))}
          </ol>
        </>
      )}

      <Dialog
        open={!!confirm}
        onOpenChange={(o) => !o && setConfirm(null)}
        title="Confirmer la suppression"
        description="Cette correction retire une balise et son contenu du document corrigé. L’original n’est pas modifié."
        footer={
          <>
            <Button onClick={() => setConfirm(null)}>Annuler</Button>
            <Button
              variant="danger"
              disabled={!confirmed}
              onClick={() => {
                const p = confirm!
                setConfirm(null)
                apply([p.id], { destructive: true })
              }}
            >
              Supprimer et revalider
            </Button>
          </>
        }
      >
        {confirm && (
          <div className="space-y-4 text-sm">
            <p>
              Balise supprimée : <Code>{confirm.balise_trouvee}</Code> dans <Code>{confirm.chemin}</Code>
            </p>
            <label className="flex cursor-pointer items-start gap-3 rounded-md border border-line p-3">
              <input type="checkbox" className="mt-0.5 size-4 accent-[var(--err)]" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
              <span>Je confirme que le contenu de cette balise peut être retiré du document corrigé.</span>
            </label>
          </div>
        )}
      </Dialog>
    </div>
  )
}

function ProposalCard({ p, index, applyEnabled, busy, onApply }: { p: CorrectionProposal; index: number; applyEnabled: boolean; busy: boolean; onApply: () => void }) {
  const [xml, setXml] = useState(false)
  const manual = !p.auto_applicable
  const order = p.type === 'MOVE_TAG' || p.type === 'REORDER_BLOCK'
  return (
    <li className={clsx('panel overflow-hidden', manual && 'bg-surface-2')}>
      <div className="p-5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="num text-xs font-bold text-muted">Proposition {index + 1}</span>
          <span className="text-sm font-bold">{CORRECTION_TYPES[p.type]}</span>
          {manual ? (
            <Badge size="sm" tone="neutral" icon={<Hand className="size-3" aria-hidden />}>
              Correction manuelle
            </Badge>
          ) : p.destructive ? (
            <Badge size="sm" tone="warn">
              Suppression : confirmation requise
            </Badge>
          ) : (
            <Badge size="sm" tone="ok" icon={<Check className="size-3" aria-hidden />}>
              Correction sûre
            </Badge>
          )}
          <span className="text-xs text-muted">Confiance {p.confiance}</span>
        </div>
        <p className="mt-2 max-w-prose text-md leading-snug">{p.message}</p>
        <p className="mt-2 text-sm text-ink-2">
          <span className="text-muted">Emplacement : </span>
          <Code>{p.chemin}</Code>
        </p>

        {order && p.balise_trouvee && p.balise_attendue && (
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <OrderList title="Ordre actuel" items={p.balise_trouvee.split(', ')} tone="err" />
            <OrderList title="Ordre après correction" items={p.balise_attendue.split(', ')} tone="ok" />
          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-3">
          {p.extrait_xml && (
            <Button size="sm" variant="secondary" aria-expanded={xml} onClick={() => setXml(!xml)}>
              {xml ? 'Masquer l’extrait XML' : 'Voir extrait XML'}
            </Button>
          )}
          {manual ? (
            <p className="text-sm text-ink-2">À corriger dans votre logiciel : déposez ensuite la version corrigée ci-dessous pour la comparer à l’original.</p>
          ) : (
            <Button size="sm" variant={p.destructive ? 'secondary' : 'primary'} disabled={!applyEnabled || busy} onClick={onApply}>
              Appliquer cette correction
            </Button>
          )}
        </div>
        {xml && p.extrait_xml && <XmlSnippet xml={p.extrait_xml} note={p.note} />}
      </div>
    </li>
  )
}

function OrderList({ title, items, tone }: { title: string; items: string[]; tone: 'ok' | 'err' }) {
  return (
    <div className="rounded-md border border-line bg-surface p-3">
      <p className={clsx('mb-2 text-xs font-bold', tone === 'ok' ? 'text-ok-ink' : 'text-err-ink')}>{title}</p>
      <ol className="space-y-1">
        {items.map((t, i) => (
          <li key={t} className="flex items-center gap-2 font-mono text-xs">
            <span className="num w-4 text-right text-muted">{i + 1}</span>
            {t}
          </li>
        ))}
      </ol>
    </div>
  )
}

function DoneCard({ res, report, onBack, onOpenReport }: { res: ApplyResponse; report: CanonicalReport; onBack: () => void; onOpenReport?: (id: string) => void }) {
  const remaining = report.nb_erreurs
  return (
    <div className="panel overflow-hidden" aria-live="polite">
      <div className="border-b border-line bg-ok-soft px-5 py-4">
        <p className="flex items-center gap-2 font-bold text-ok-ink">
          <Check className="size-4" aria-hidden /> Document corrigé créé et revalidé
        </p>
      </div>
      <div className="grid gap-5 p-5 md:grid-cols-[1fr_auto] md:items-center">
        <div>
          <p className="text-sm text-muted">Résultat de la nouvelle validation</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-3">
            <ComplianceBadge status={report.compliance_status} long size="lg" />
            <span className="text-sm text-ink-2">{remaining ? `${remaining} problème${remaining > 1 ? 's' : ''} restant${remaining > 1 ? 's' : ''}` : 'Aucun problème restant sur les contrôles exécutés'}</span>
          </div>
          <p className="mt-3 text-xs text-muted">
            {res.corrections_appliquees.length} correction{res.corrections_appliquees.length > 1 ? 's' : ''} appliquée{res.corrections_appliquees.length > 1 ? 's' : ''}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" onClick={onBack}>
            Revenir aux propositions
          </Button>
          <Button
            icon={<Download className="size-4" aria-hidden />}
            onClick={async () => {
              const f = await saveDownload('xml', res.run_id)
              toast.success(`Téléchargement : ${f}`)
            }}
          >
            Télécharger XML corrigé
          </Button>
          {onOpenReport && (
            <Button variant="primary" iconRight={<ArrowRight className="size-4" aria-hidden />} onClick={() => onOpenReport(res.report_id)}>
              Voir le nouveau rapport
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}

function AppliedView({ report, parentId, onOpenReport }: { report: CanonicalReport; parentId: string | null; onOpenReport?: (id: string) => void }) {
  return (
    <div className="space-y-4">
      <div className="panel p-5">
        <p className="font-bold">Ce document est une version corrigée</p>
        <p className="mt-1 text-sm text-ink-2">Il a été produit par la correction assistée à partir de l’original, puis revalidé intégralement. L’original reste disponible et inchangé.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            icon={<Download className="size-4" aria-hidden />}
            onClick={async () => {
              const f = await saveDownload('xml', report.correction_run_id ?? 'run')
              toast.success(`Téléchargement : ${f}`)
            }}
          >
            Télécharger XML corrigé
          </Button>
          {parentId && onOpenReport && (
            <Button onClick={() => onOpenReport(parentId)}>Voir le rapport de l’original</Button>
          )}
        </div>
      </div>
      <ul className="space-y-2">
        {report.corrections_appliquees!.map((a) => (
          <li key={a.id} className="panel p-4 text-sm">
            <p className="font-bold">{CORRECTION_TYPES[a.type]}</p>
            <p className="mt-1 text-ink-2">
              Dans <Code>{a.balise_cible}</Code>
            </p>
            <div className="mt-3 grid gap-2 md:grid-cols-2">
              <div>
                <p className="text-xs text-muted">Avant</p>
                <p className="font-mono text-xs">{a.from}</p>
              </div>
              <div>
                <p className="text-xs text-muted">Après</p>
                <p className="font-mono text-xs">{a.to}</p>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Une correction a déjà été appliquée à ce même document source : on retrouve son rapport revalidé par le numéro d'exécution. */
function ExistingRun({ runId, onRevalidated }: { runId: string; onRevalidated?: (id: string) => void }) {
  const [busy, setBusy] = useState(false)
  const [missing, setMissing] = useState(false)
  async function open() {
    setBusy(true)
    setMissing(false)
    try {
      const id = await findCorrectedReport(runId)
      if (id) onRevalidated?.(id)
      else setMissing(true)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="panel flex flex-wrap items-center gap-4 p-4">
      <span className="grid size-10 place-items-center rounded-lg bg-ok-soft text-ok-ink">
        <Check className="size-5" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-bold">Une version corrigée de ce document existe déjà</p>
        <p className="text-sm text-ink-2">{missing ? 'Son rapport n’est plus disponible dans l’historique de ce service.' : 'La même correction n’est jamais appliquée deux fois au même fichier.'}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          icon={<Download className="size-4" aria-hidden />}
          onClick={async () => {
            const f = await saveDownload('xml', runId)
            toast.success(`Téléchargé : ${f}`)
          }}
        >
          Télécharger XML corrigé
        </Button>
        {onRevalidated && (
          <Button variant="primary" loading={busy} onClick={open}>
            Voir l’avant / après
          </Button>
        )}
      </div>
    </div>
  )
}

async function findCorrectedReport(runId: string): Promise<string | null> {
  for (let page = 1; page <= 5; page++) {
    const list = await api.invoices({ page, size: 100 })
    for (const item of list.items.filter((i) => i.relation !== 'ORIGINAL')) {
      const r = await api.report(item.report_id)
      if (r.correction_run_id === runId) return item.report_id
    }
    if (page >= list.pages) break
  }
  return null
}

/**
 * Corrections à apporter quand le service ne propose pas de correction automatique : pour chaque erreur, ce qui ne va
 * pas, où, la valeur lue et la recommandation du service. Rien n'est déduit par l'interface.
 */
function SuggestedFixes({ report }: { report: CanonicalReport }) {
  const n = report.erreurs.length
  return (
    <section className="panel overflow-hidden" aria-labelledby="fixes-t">
      <header className="flex flex-wrap items-start gap-3 border-b border-line px-5 py-4">
        <span className="grid size-9 shrink-0 place-items-center rounded-md bg-primary-soft text-primary-ink">
          <Wrench className="size-4" aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <h3 id="fixes-t" className="text-md font-semibold">
            {n > 1 ? `Les ${n} corrections à apporter` : 'La correction à apporter'}
          </h3>
          <p className="text-sm text-ink-2">
            {report.xsd_status === 'FAILED'
              ? n > 1
                ? 'Ces erreurs de structure ne peuvent pas être corrigées automatiquement : appliquez ces corrections dans votre logiciel.'
                : 'Cette erreur de structure ne peut pas être corrigée automatiquement : appliquez cette correction dans votre logiciel.'
              : n > 1
                ? 'Ces erreurs portent sur le contenu de la facture : seul votre logiciel de facturation peut fixer la bonne valeur.'
                : 'Cette erreur porte sur le contenu de la facture : seul votre logiciel de facturation peut fixer la bonne valeur.'}{' '}
            Déposez ensuite la version corrigée ci-dessous pour la comparer à l’original.
          </p>
        </div>
      </header>
      <ol className="divide-y divide-line">
        {report.erreurs.map((e, i) => (
          <li key={i} className="grid gap-x-4 gap-y-2 px-5 py-4 sm:grid-cols-[2rem_minmax(0,1fr)]">
            <span className="num grid size-7 place-items-center rounded-md border border-line bg-surface-2 text-xs font-semibold text-ink-2">{i + 1}</span>
            <div className="min-w-0 space-y-2">
              <p className="font-semibold leading-snug">{e.message}</p>
              {(e.balise_xml || e.chemin || e.valeur_recue !== undefined) && (
                <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-2">
                  {(e.balise_xml || e.chemin) && (
                    <span>
                      <span className="text-muted">Emplacement : </span>
                      <Code>{e.balise_xml ?? e.chemin}</Code>
                    </span>
                  )}
                  {e.niveau === 'REGLE METIER' && (
                    <span>
                      <span className="text-muted">Valeur actuelle : </span>
                      <span className="num font-semibold text-ink">{e.valeur_recue ?? 'absente'}</span>
                    </span>
                  )}
                </p>
              )}
              <p className="flex gap-2 rounded-md bg-ok-soft px-3 py-2 text-sm text-ok-ink">
                <ArrowRight className="mt-0.5 size-4 shrink-0" aria-hidden />
                <span>
                  <span className="font-semibold">Correction : </span>
                  {e.recommandation}
                </span>
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}
