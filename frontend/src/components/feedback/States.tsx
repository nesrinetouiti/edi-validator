import { AlertTriangle, CloudOff, Inbox } from 'lucide-react'
import type { ReactNode } from 'react'
import { ApiError } from '@/api/contracts'
import { Button } from '@/components/ui/core'

export function EmptyState({ title, children, action, icon }: { title: string; children: ReactNode; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-lg border border-dashed border-line-strong bg-surface px-6 py-12 text-center">
      <div className="mb-4 grid size-11 place-items-center rounded-full bg-surface-2 text-muted">{icon ?? <Inbox className="size-5" aria-hidden />}</div>
      <h3 className="text-md font-bold">{title}</h3>
      <div className="mt-1.5 max-w-md text-sm text-ink-2">{children}</div>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

/** Erreur technique contrôlée : on dit ce qui s'est passé, ce qu'on peut faire, et la référence à transmettre. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const api = error instanceof ApiError ? error : null
  const network = !api
  return (
    <div role="alert" className="flex gap-4 rounded-lg border border-err-line bg-err-soft p-5">
      <div className="text-err">{network ? <CloudOff className="size-5" aria-hidden /> : <AlertTriangle className="size-5" aria-hidden />}</div>
      <div className="min-w-0 flex-1">
        <p className="font-bold text-err-ink">{network ? 'Le service ne répond pas' : api!.message}</p>
        <p className="mt-1 text-sm text-err-ink">
          {network
            ? 'Vérifiez votre connexion, puis réessayez. Aucune donnée n’a été perdue.'
            : api!.retryAfter
              ? `Vous pourrez réessayer dans environ ${api!.retryAfter} secondes.`
              : 'Aucune donnée n’a été modifiée.'}
        </p>
        {api && (
          <p className="mt-2 font-mono text-2xs text-err-ink/80">
            {api.error_code} · référence {api.correlation_id}
          </p>
        )}
        {onRetry && (
          <Button size="sm" className="mt-3" onClick={onRetry}>
            Réessayer
          </Button>
        )}
      </div>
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
