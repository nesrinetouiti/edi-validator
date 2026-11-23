import { useQueryClient } from '@tanstack/react-query'
import { FlaskConical } from 'lucide-react'
import { Button } from '@/components/ui/core'
import { Segmented, Sheet, Switch } from '@/components/ui/overlays'
import { demo, useDemo, type Fault } from '@/demo/store'

const FAULTS: { value: Fault; label: string; help: string }[] = [
  { value: 'none', label: 'Aucun', help: 'Le service répond normalement.' },
  { value: 'busy', label: 'Service occupé', help: '503 SERVICE_BUSY : file d’attente pleine, nouvel essai conseillé.' },
  { value: 'rate', label: 'Limite de débit', help: '429 RATE_LIMITED : trop de demandes en peu de temps.' },
  { value: 'quota', label: 'Quota de session', help: '429 SESSION_QUOTA_EXCEEDED : 200 validations conservées.' },
  { value: 'too-large', label: 'Fichier trop lourd', help: '413 FILE_TOO_LARGE : refus avant lecture.' },
  { value: 'network', label: 'Réseau coupé', help: 'Le service est injoignable.' },
]

/**
 * Panneau de simulation : reproduit les configurations et incidents réels du service pour inspecter chaque état
 * de l'interface. Il n'existe que dans le prototype.
 */
export function DemoPanel({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const s = useDemo((x) => x)
  const qc = useQueryClient()
  const refresh = () => qc.invalidateQueries()
  const caps = s.caps
  const setCap = (k: keyof typeof caps, v: boolean) => {
    const next = { ...caps, [k]: v }
    // Mêmes dépendances que la configuration du service : un sous-réglage exige son réglage principal.
    if (!next.corrections) next.correctionsApply = false
    if (!next.correctionsApply) next.correctionsBulk = false
    if (!next.ai) next.aiExplanations = false
    demo.setCaps(next)
    refresh()
  }
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Simulation de démonstration" description="Ces réglages n’existent que dans le prototype. Dans le produit, ils relèvent de la configuration du service.">
      <div className="space-y-7">
        <div className="flex gap-3 rounded-md border border-dashed border-warn-line bg-warn-soft p-3 text-sm text-warn-ink">
          <FlaskConical className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p>Toutes les données affichées sont synthétiques. Aucune facture n’est envoyée ni conservée.</p>
        </div>

        <fieldset>
          <legend className="label-caps mb-2">Mode du service</legend>
          <Segmented
            label="Mode du service"
            value={s.mode}
            onChange={(m) => {
              demo.set({ mode: m })
              refresh()
            }}
            options={[
              { value: 'public', label: 'Public, sessions anonymes' },
              { value: 'local', label: 'Local' },
            ]}
          />
        </fieldset>

        <fieldset disabled={s.mode === 'local'} className="disabled:opacity-50">
          <legend className="label-caps mb-2">Session</legend>
          <Segmented
            label="État de la session"
            value={s.session.phase}
            onChange={(phase) => {
              demo.set((st) => ({ session: { ...st.session, phase } }))
              refresh()
            }}
            options={[
              { value: 'active', label: 'Active' },
              { value: 'expired', label: 'Expirée' },
              { value: 'ended', label: 'Terminée' },
            ]}
          />
        </fieldset>

        <fieldset>
          <legend className="label-caps mb-1">Capacités configurées sur le service</legend>
          <div className="divide-y divide-line">
            <Switch label="Validation XSD avancée" description="Catégories, emplacements, extraits XML des erreurs de structure." checked={caps.xsdAdvanced} onChange={(v) => setCap('xsdAdvanced', v)} />
            <Switch label="Correction assistée" description="Propositions de correction de structure." checked={caps.corrections} onChange={(v) => setCap('corrections', v)} />
            <Switch label="Application des corrections" description="Génère un XML corrigé séparé, revalidé." checked={caps.correctionsApply} disabled={!caps.corrections} onChange={(v) => setCap('correctionsApply', v)} />
            <Switch label="Application groupée des corrections sûres" checked={caps.correctionsBulk} disabled={!caps.correctionsApply} onChange={(v) => setCap('correctionsBulk', v)} />
            <Switch label="Analyse des anomalies" description="Signal du modèle et écarts statistiques." checked={caps.ai} onChange={(v) => setCap('ai', v)} />
            <Switch label="Explication des résultats disponible" description="Le service la fournit quand l’artefact d’explication est chargé ; à désactiver pour voir l’état indisponible." checked={caps.aiExplanations} disabled={!caps.ai} onChange={(v) => setCap('aiExplanations', v)} />
          </div>
        </fieldset>

        <fieldset>
          <legend className="label-caps mb-2">Incident simulé</legend>
          <div className="grid gap-1.5">
            {FAULTS.map((f) => (
              <label key={f.value} className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-1.5 hover:bg-surface-2">
                <input
                  type="radio"
                  name="fault"
                  className="mt-1 accent-[var(--teal)]"
                  checked={s.fault === f.value}
                  onChange={() => {
                    demo.set({ fault: f.value })
                    refresh()
                  }}
                />
                <span>
                  <span className="block text-sm font-semibold">{f.label}</span>
                  <span className="block text-xs text-muted">{f.help}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend className="label-caps mb-2">Historique</legend>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => { demo.resetHistory(false); refresh() }}>
              Recharger les 14 validations d’exemple
            </Button>
            <Button size="sm" variant="ghost" onClick={() => { demo.resetHistory(true); refresh() }}>
              Vider l’historique
            </Button>
          </div>
        </fieldset>
      </div>
    </Sheet>
  )
}
