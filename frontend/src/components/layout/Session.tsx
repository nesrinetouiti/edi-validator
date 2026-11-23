import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Clock3, HardDrive, KeyRound, LogOut, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { api } from '@/api/provider'
import { Button } from '@/components/ui/core'
import { Dialog } from '@/components/ui/overlays'
import { useDemo } from '@/demo/store'
import { time } from '@/lib/format'

function useSession() {
  const phase = useDemo((s) => s.session)
  const mode = useDemo((s) => s.mode)
  return useQuery({ queryKey: ['session', mode, phase], queryFn: () => api.session() })
}

/** Information de session fondée sur le contrat réel (GET /session). Aucun compte, aucun avatar. */
export function SessionChip() {
  const { data } = useSession()
  const [open, setOpen] = useState(false)
  const qc = useQueryClient()
  const [busy, setBusy] = useState<'renew' | 'end' | null>(null)
  if (!data) return null
  const local = data.mode === 'local'
  const active = !!data.session
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex h-8 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-2.5 text-xs font-semibold text-ink-2 transition-colors hover:border-ink-2"
      >
        {local ? <HardDrive className="size-3.5" aria-hidden /> : <KeyRound className="size-3.5" aria-hidden />}
        <span className="hidden md:inline">{local ? 'Mode local' : active ? 'Session anonyme' : 'Aucune session active'}</span>
        {!local && <span className={active ? 'size-1.5 rounded-full bg-ok' : 'size-1.5 rounded-full bg-neutral'} aria-hidden />}
        <span className="sr-only md:hidden">{local ? 'Mode local' : active ? 'Session anonyme active' : 'Aucune session active'}</span>
      </button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title={local ? 'Mode local' : 'Votre session anonyme'}
        description={local ? 'Le service fonctionne sur ce poste, sans session.' : 'Aucun compte : la session relie ce navigateur à ses propres validations.'}
        footer={
          local ? (
            <Button onClick={() => setOpen(false)}>Fermer</Button>
          ) : active ? (
            <>
              <Button
                variant="ghost"
                icon={<LogOut className="size-4" aria-hidden />}
                loading={busy === 'end'}
                onClick={async () => {
                  setBusy('end')
                  await api.endSession()
                  setBusy(null)
                  setOpen(false)
                  qc.invalidateQueries()
                }}
              >
                Terminer la session
              </Button>
              <Button
                variant="primary"
                icon={<RefreshCw className="size-4" aria-hidden />}
                loading={busy === 'renew'}
                onClick={async () => {
                  setBusy('renew')
                  await api.renewSession()
                  setBusy(null)
                  qc.invalidateQueries({ queryKey: ['session'] })
                }}
              >
                Renouveler la session
              </Button>
            </>
          ) : (
            <Button onClick={() => setOpen(false)}>Fermer</Button>
          )
        }
      >
        {local ? (
          <ul className="space-y-2 text-sm text-ink-2">
            <li>Historique : toutes les validations enregistrées sur ce poste.</li>
            <li>Taille maximale d’un fichier : 120 Mio.</li>
            <li>À n’utiliser que sur le poste lui-même : ce mode n’est pas prévu pour être exposé sur un réseau.</li>
          </ul>
        ) : active && data.session ? (
          <div className="space-y-4 text-sm">
            <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
              <dt className="text-muted">Ouverte à</dt>
              <dd className="num font-semibold">{time(data.session.created_at)}</dd>
              <dt className="text-muted">Expire si inactive</dt>
              <dd className="num font-semibold">à {time(data.session.idle_expires_at)} (30 min sans activité)</dd>
              <dt className="text-muted">Fin au plus tard</dt>
              <dd className="num font-semibold">à {time(data.session.absolute_expires_at)} (8 h après l’ouverture)</dd>
            </dl>
            <div className="flex gap-3 rounded-md bg-surface-2 p-3 text-ink-2">
              <Clock3 className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
              <p>
                À l’expiration, l’accès à l’historique de cette session cesse aussitôt : une nouvelle session repart d’un historique vide. Jusqu’à 200 validations par
                session, fichiers de 10 Mio au plus.
              </p>
            </div>
            <p className="text-xs text-muted">Renouveler remplace le jeton de session sans perdre l’historique. Terminer révoque la session immédiatement.</p>
          </div>
        ) : (
          <p className="text-sm text-ink-2">La session n’est plus active. Ouvrez-en une nouvelle depuis la page principale.</p>
        )}
      </Dialog>
    </>
  )
}

/** Écran affiché quand le serveur refuse l'accès faute de session (401 SESSION_REQUIRED). */
export function SessionGate() {
  const phase = useDemo((s) => s.session.phase)
  const qc = useQueryClient()
  const [busy, setBusy] = useState(false)
  return (
    <div className="mx-auto max-w-xl py-10">
      <div className="panel p-8 text-center">
        <div className="mx-auto mb-5 grid size-12 place-items-center rounded-full bg-neutral-soft text-neutral">
          <Clock3 className="size-6" aria-hidden />
        </div>
        <h2 className="text-xl font-bold">{phase === 'expired' ? 'Votre session a expiré' : 'Session terminée'}</h2>
        <p className="mx-auto mt-2 max-w-prose text-ink-2">
          {phase === 'expired'
            ? 'Après 30 minutes sans activité, ou 8 heures au total, l’accès aux validations de la session prend fin.'
            : 'Vous avez mis fin à la session : ses validations ne sont plus accessibles depuis ce navigateur.'}{' '}
          Une nouvelle session démarre avec un historique vide.
        </p>
        <Button
          variant="primary"
          size="lg"
          className="mt-6"
          loading={busy}
          onClick={async () => {
            setBusy(true)
            await api.startSession()
            setBusy(false)
            qc.invalidateQueries()
          }}
        >
          Ouvrir une nouvelle session
        </Button>
        <p className="mt-4 text-xs text-muted">Aucun compte n’est créé. Le service supprime ensuite les données de l’ancienne session, après un délai d’au moins une heure.</p>
      </div>
    </div>
  )
}
