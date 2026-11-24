import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TooltipProvider } from '@radix-ui/react-tooltip'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CanonicalReport, Health } from '@/api/contracts'
import App from '@/App'

/**
 * Page visiteur contre un service simulé (fetch remplacé) : seules les réponses du contrat sont fournies,
 * l'interface n'embarque aucune donnée.
 */

const HEALTH: Health = {
  status: 'ok',
  version: 'test',
  database: 'ok',
  model: 'unavailable',
  checks: { corrections: { enabled: false, apply_enabled: false, bulk_enabled: false }, ocr: 'not_provided' },
}

function report(over: Partial<CanonicalReport> = {}): CanonicalReport {
  return {
    facture_id: 'FA-TEST-1',
    date_validation: '2026-11-24T10:00:00Z',
    document_type: 'Invoice',
    format_detecte: 'UBL',
    xsd_used: 'UBL-Invoice-2.1.xsd',
    profil: null,
    statut: 'REJETEE',
    code_statut: 251,
    nb_erreurs: 1,
    erreurs: [{ niveau: 'REGLE METIER', code: 'BR-CO-15', regle: 'BR-CO-15', message: 'Le total TTC ne correspond pas.', recommandation: 'Recalculez le total TTC.', ligne: null, colonne: null }],
    sources_validation: {},
    container_format: 'XML',
    syntax: 'UBL',
    syntax_version: 'UBL_2_1',
    profile_id: 'PEPPOL_BIS_UBL_INVOICE',
    profile_status: 'PARTIALLY_SUPPORTED',
    max_validation_level: 'SEMANTIC_RULES',
    validation_level: 'SEMANTIC_RULES',
    xsd_status: 'PASSED',
    ruleset_used: ['PEPPOL_RULES'],
    processing_status: 'COMPLETED',
    compliance_status: 'NON_COMPLIANT',
    portee_validation: null,
    analyse_ia: null,
    ...over,
  } as CanonicalReport
}

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

function serve(ids: string[], rep: CanonicalReport = report()) {
  let n = 0
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/health') return json(HEALTH)
    if (url === '/api/session') return json({ detail: 'Not Found' }, 404)
    if (url === '/api/validate' && init?.method === 'POST') {
      const id = ids[Math.min(n++, ids.length - 1)]
      return json({ result_type: 'EDI_REPORT', report_id: id, correlation_id: 'c', edi_report: rep })
    }
    if (/^\/api\/reports\/[^/]+\/json$/.test(url)) return json(rep)
    if (/^\/api\/reports\/[^/]+$/.test(url)) return json(rep)
    return json({ error_code: 'NOT_FOUND', message: 'inconnu', correlation_id: 'c' }, 404)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function mount() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <TooltipProvider>
        <App />
      </TooltipProvider>
    </QueryClientProvider>,
  )
}

function pick(container: HTMLElement, name = 'facture.xml', type = 'application/xml') {
  const input = container.querySelector('input[type=file]') as HTMLInputElement
  fireEvent.change(input, { target: { files: [new File(['<Invoice/>'], name, { type })] } })
}

afterEach(() => vi.unstubAllGlobals())

describe('page visiteur, service réel simulé', () => {
  it('affiche le verdict, les chiffres clés et les étapes, sans décompte de règles', async () => {
    serve(['r1'])
    const { container } = mount()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    expect(await screen.findByText('1 erreur à corriger')).toBeInTheDocument()
    const result = document.getElementById('resultat')!
    expect(within(result).getByText('Le total TTC ne correspond pas.')).toBeInTheDocument()
    expect(within(result).getByText('UBL 2.1')).toBeInTheDocument()
    expect(within(result).getByText('251')).toBeInTheDocument()
    expect(within(result).getByText('Structure XSD')).toBeInTheDocument()
    expect(result.textContent).not.toMatch(/règles exécutées|règles évaluées|Contrôle partiel/)
  })

  it('refuse un PDF sans appeler le service', async () => {
    const fetchMock = serve(['r1'])
    const { container } = mount()
    pick(container, 'facture.pdf', 'application/pdf')
    expect(await screen.findByRole('alert')).toHaveTextContent(/PDF/)
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/validate')).toBe(false)
  })

  it('n’ajoute pas deux fois le même rapport à la liste des documents', async () => {
    serve(['r1', 'r1', 'r2'])
    const { container } = mount()
    for (let i = 0; i < 2; i++) {
      pick(container)
      fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
      await screen.findByText('1 erreur à corriger')
      await waitFor(() => expect(screen.getByRole('button', { name: /Lancer la validation/ })).toBeEnabled())
    }
    expect(document.querySelector('#resultat select')).toBeNull()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    await waitFor(() => expect(document.querySelectorAll('#resultat select option')).toHaveLength(2))
  })

  it('filtre les erreurs avec la recherche', async () => {
    const two = report({
      nb_erreurs: 2,
      erreurs: [
        { niveau: 'REGLE METIER', code: 'BR-CO-15', regle: 'BR-CO-15', message: 'Le total TTC ne correspond pas.', recommandation: 'Recalculez le total TTC.', ligne: null, colonne: null },
        { niveau: 'REGLE METIER', code: 'BR-02', regle: 'BR-02', message: 'Le numéro de facture est absent.', recommandation: 'Renseignez le numéro.', ligne: null, colonne: null },
      ],
    })
    serve(['r1'], two)
    const { container } = mount()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    const search = await screen.findByLabelText('Rechercher dans les erreurs')
    expect(screen.getByText('2 au total')).toBeInTheDocument()
    fireEvent.change(search, { target: { value: 'numero' } })
    expect(screen.getByText('1 sur 2')).toBeInTheDocument()
    const table = document.getElementById('detail')!
    expect(within(table).queryByText('Le total TTC ne correspond pas.')).toBeNull()
    expect(within(table).getByText('Le numéro de facture est absent.')).toBeInTheDocument()
  })

  it('choisit le profil dans une liste et l’envoie au service', async () => {
    const fetchMock = serve(['r1'])
    const { container } = mount()
    expect(screen.getByRole('radio', { name: /Détection automatique/ })).toBeChecked()
    fireEvent.click(screen.getByRole('radio', { name: /Peppol BIS Billing — Avoir UBL/ }))
    expect(screen.getByRole('radio', { name: /Peppol BIS Billing — Avoir UBL/ })).toBeChecked()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    await screen.findByText('1 erreur à corriger')
    const call = fetchMock.mock.calls.find(([u]) => u === '/api/validate')!
    expect((call[1]!.body as FormData).get('target_profile_id')).toBe('PEPPOL_BIS_UBL_CREDITNOTE')
  })

  it('compare l’original et la version corrigée déposée', async () => {
    const fixed = report({ facture_id: 'FA-TEST-1', statut: 'ACCEPTEE', code_statut: 250, nb_erreurs: 0, erreurs: [], compliance_status: 'COMPLIANT' })
    let n = 0
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url === '/api/health') return json(HEALTH)
        if (url === '/api/session') return json({ detail: 'Not Found' }, 404)
        if (url === '/api/validate' && init?.method === 'POST') {
          n++
          return json({ result_type: 'EDI_REPORT', report_id: n === 1 ? 'r1' : 'r2', correlation_id: 'c', edi_report: n === 1 ? report() : fixed })
        }
        if (url === '/api/reports/r1') return json(report())
        if (url === '/api/reports/r2') return json(fixed)
        return json({ error_code: 'NOT_FOUND', message: 'inconnu', correlation_id: 'c' }, 404)
      }),
    )
    const { container } = mount()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    await screen.findByText('1 erreur à corriger')
    const upload = await screen.findByTestId('corrected-input')
    fireEvent.change(upload, { target: { files: [new File(['<Invoice/>'], 'corrigee.xml', { type: 'application/xml' })] } })
    const cmp = await screen.findByText('Avant et après correction')
    const panel = cmp.closest('#comparaison') as HTMLElement
    await waitFor(() => expect(within(panel).getByText('Corrigée')).toBeInTheDocument())
    expect(within(panel).getByText('Le total TTC ne correspond pas.')).toBeInTheDocument()
  })

  it('affiche les deux fichiers côte à côte avec la modification surlignée', async () => {
    const fixed = report({ statut: 'ACCEPTEE', code_statut: 250, nb_erreurs: 0, erreurs: [], compliance_status: 'COMPLIANT' })
    let n = 0
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, init?: RequestInit) => {
        if (url === '/api/health') return json(HEALTH)
        if (url === '/api/session') return json({ detail: 'Not Found' }, 404)
        if (url === '/api/validate' && init?.method === 'POST') {
          n++
          return json({ result_type: 'EDI_REPORT', report_id: n === 1 ? 'r1' : 'r2', correlation_id: 'c', edi_report: n === 1 ? report() : fixed })
        }
        if (url === '/api/reports/r1') return json(report())
        if (url === '/api/reports/r2') return json(fixed)
        return json({ error_code: 'NOT_FOUND', message: 'inconnu', correlation_id: 'c' }, 404)
      }),
    )
    const { container } = mount()
    const input = container.querySelector('input[type=file]') as HTMLInputElement
    fireEvent.change(input, { target: { files: [new File(['<a>\n<b>340.00</b>\n</a>'], 'avant.xml', { type: 'application/xml' })] } })
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    await screen.findByText('1 erreur à corriger')
    expect(screen.getByText('La correction à apporter')).toBeInTheDocument()
    fireEvent.change(await screen.findByTestId('corrected-input'), { target: { files: [new File(['<a>\n<b>240.00</b>\n</a>'], 'apres.xml', { type: 'application/xml' })] } })
    const button = await screen.findByRole('button', { name: /côte à côte/ })
    await waitFor(() => expect(button).toBeEnabled())
    fireEvent.click(button)
    const dialog = await screen.findByRole('dialog')
    await waitFor(() => expect(dialog.querySelectorAll('mark')).toHaveLength(2))
    expect([...dialog.querySelectorAll('mark')].map((m) => m.textContent)).toEqual(['3', '2'])
    expect(within(dialog).getByText('apres.xml')).toBeInTheDocument()
  })

  it('affiche le rapport JSON coloré dans une fenêtre', async () => {
    serve(['r1'])
    const { container } = mount()
    pick(container)
    fireEvent.click(screen.getByRole('button', { name: /Lancer la validation/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Voir le rapport JSON/ }))
    const dialog = await screen.findByRole('dialog')
    await waitFor(() => expect(dialog.querySelector('.json-key')).not.toBeNull())
    expect(dialog.querySelector('.json-key')!.textContent).toBe('"facture_id"')
    expect(dialog.querySelector('.json-string')).not.toBeNull()
    expect(dialog.querySelector('.json-number')).not.toBeNull()
    expect(dialog.querySelector('.json-null')).not.toBeNull()
  })
})
