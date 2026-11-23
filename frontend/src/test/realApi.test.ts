import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/contracts'
import { realApi } from '@/api/realApi'

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } })
}

afterEach(() => vi.unstubAllGlobals())

describe('client API réel', () => {
  it('transmet le fichier et la cible en multipart vers /api/validate', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, { result_type: 'EDI_REPORT', report_id: 'r1', correlation_id: 'c1', edi_report: {} }))
    vi.stubGlobal('fetch', fetchMock)
    const res = await realApi.validate(new File(['<x/>'], 'f.xml', { type: 'application/xml' }), 'CII_D16B_INVOICE')
    expect(res.report_id).toBe('r1')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/validate')
    expect(init.method).toBe('POST')
    const form = init.body as FormData
    expect((form.get('file') as File).name).toBe('f.xml')
    expect(form.get('target_profile_id')).toBe('CII_D16B_INVOICE')
  })

  it('sans cible, n’envoie aucun profil', async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, { result_type: 'EDI_REPORT', report_id: 'r1', correlation_id: 'c1', edi_report: {} }))
    vi.stubGlobal('fetch', fetchMock)
    await realApi.validate(new File(['<x/>'], 'f.xml'), null)
    expect((fetchMock.mock.calls[0][1].body as FormData).has('target_profile_id')).toBe(false)
  })

  it('convertit une ErrorResponse en ApiError sans perdre le code ni la corrélation', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respond(409, { error_code: 'CORRECTION_ALREADY_APPLIED', message: 'Déjà appliquée.', correlation_id: 'abc' })))
    const err = await realApi.applyCorrections('r1', { correction_ids: [], source_sha256: 'a'.repeat(64), confirm_destructive: false, apply_all_safe: true }).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(409)
    expect(err.error_code).toBe('CORRECTION_ALREADY_APPLIED')
    expect(err.correlation_id).toBe('abc')
  })

  it('signale un service injoignable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const err = await realApi.health().catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.error_code).toBe('NETWORK_ERROR')
  })

  it('en mode public, renvoie le jeton CSRF reçu de /session sur chaque écriture', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(respond(200, { mode: 'public', session_required: true, session: { created_at: '', idle_expires_at: '', absolute_expires_at: '' }, csrf_token: 'tok' }))
      .mockResolvedValueOnce(respond(200, { left_report_id: 'a', right_report_id: 'b', equal: true, differences: [], summary: { total: 0, by_category: {}, excluded_volatile_paths: [] } }))
    vi.stubGlobal('fetch', fetchMock)
    const s = await realApi.session()
    expect(s.mode).toBe('public')
    expect('csrf_token' in s).toBe(false)
    await realApi.compare('a', 'b')
    expect(new Headers(fetchMock.mock.calls[1][1].headers).get('X-CSRF-Token')).toBe('tok')
  })
})
