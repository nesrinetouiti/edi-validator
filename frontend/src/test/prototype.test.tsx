import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TooltipProvider } from '@radix-ui/react-tooltip'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import App from '@/App'
import { demo } from '@/demo/store'
import { traceSteps } from '@/components/status/Status'
import { buildReport } from '@/demo/scenarios'
import { FULL_CAPS } from '@/demo/store'

/** Identifiants internes interdits dans l'interface (navigation, titres, onglets, boutons, textes). */
const FORBIDDEN = /\b(X1|X2|R26|R27|R28|RF7)\b/

function mount(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <TooltipProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  )
}

describe('terminologie visible', () => {
  it.each(['/', '/valider', '/historique', '/comparer', '/sources', '/design-system'])('aucun identifiant interne sur %s', async (path) => {
    const { unmount } = mount(path)
    await waitFor(() => expect(document.querySelector('main')?.textContent?.length).toBeGreaterThan(50))
    await act(() => new Promise((r) => setTimeout(r, 300)))
    expect(document.body.textContent).not.toMatch(FORBIDDEN)
    unmount()
  })

  it('aucun identifiant interne dans les onglets des rapports', async () => {
    const ids = demo.get().entries.map((e) => e.summary.report_id)
    for (const id of ids) {
      const { unmount } = mount(`/rapports/${id}`)
      await screen.findByRole('tablist', {}, { timeout: 3000 })
      for (const tab of screen.getAllByRole('tab')) {
        fireEvent.mouseDown(tab, { button: 0 })
        await act(() => new Promise((r) => setTimeout(r, 250)))
        expect(document.body.textContent).not.toMatch(FORBIDDEN)
      }
      unmount()
    }
  }, 60000)
})

describe('fidélité des statuts', () => {
  it('un document non évalué ne présente jamais d’étape « règles réussies »', () => {
    for (const key of ['profil-inconnu', 'ubl-2-0']) {
      const r = buildReport(key, { factureId: 'T', date: '2026-11-23T10:00:00', caps: FULL_CAPS })
      expect(r.compliance_status).toBe('NOT_EVALUATED')
      expect(traceSteps(r).find((s) => s.key === 'rules')?.state).toBe('stopped')
    }
  })
  it('un échec XSD arrête la piste avant les règles métier', () => {
    const r = buildReport('structure-ordre', { factureId: 'T', date: '2026-11-23T10:00:00', caps: FULL_CAPS })
    const steps = traceSteps(r)
    expect(steps.find((s) => s.key === 'xsd')?.state).toBe('failed')
    expect(steps.find((s) => s.key === 'rules')?.state).toBe('stopped')
  })
  it('la priorité d’examen ne modifie pas la conformité', () => {
    const r = buildReport('peppol-conforme-revue', { factureId: 'T', date: '2026-11-23T10:00:00', caps: FULL_CAPS })
    expect(r.compliance_status).toBe('COMPLIANT')
    expect(r.analyse_ia?.severite_finale).toBe('REVIEW')
  })
  it('les contributions d’explication respectent l’additivité', () => {
    for (const key of ['peppol-conforme-revue', 'cii-conforme', 'peppol-avoir-priorite']) {
      const shap = buildReport(key, { factureId: 'T', date: '2026-11-23T10:00:00', caps: FULL_CAPS }).analyse_ia!.explication_shap!
      const sum = shap.contributions.reduce((a, c) => a + c.contribution_probability, 0)
      expect(shap.base_value + sum).toBeCloseTo(shap.model_output, 9)
    }
  })
  it('les propositions manuelles ne sont jamais applicables et les suppressions sont signalées', () => {
    const r = buildReport('structure-multiple', { factureId: 'T', date: '2026-11-23T10:00:00', caps: FULL_CAPS })
    const props = r.corrections_proposees!
    expect(props.find((p) => p.type === 'ADD_TAG')?.auto_applicable).toBe(false)
    expect(props.find((p) => p.type === 'REMOVE_TAG')?.destructive).toBe(true)
  })
})
