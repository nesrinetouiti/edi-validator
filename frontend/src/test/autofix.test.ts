import { describe, expect, it } from 'vitest'
import type { ReportError } from '@/api/contracts'
import { applyFixes, localName, planFix, resolvePlans, splitLines } from '@/lib/autofix'

const rule = (over: Partial<ReportError>): ReportError => ({ niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'BR-S-9', message: 'm', recommandation: 'r', ligne: null, colonne: null, ...over })

describe('correction préparée à partir du rapport', () => {
  it('lit le nom local de la balise visée', () => {
    expect(localName('cbc:TaxAmount (TaxSubtotal)')).toBe('TaxAmount')
    expect(localName('/rsm:CrossIndustryInvoice/ram:GrandTotalAmount[1]')).toBe('GrandTotalAmount')
    expect(localName(null)).toBeNull()
  })

  it('remplace la valeur sur la ligne indiquée, en gardant les décimales', () => {
    const text = '<a>\r\n  <cbc:TaxAmount currencyID="EUR">340.00</cbc:TaxAmount>\r\n</a>'
    const plan = planFix(splitLines(text), rule({ ligne: 2, balise_xml: 'cbc:TaxAmount', valeur_recue: '340.0', valeur_attendue: '240.0' }))
    expect('fix' in plan && plan.fix.to).toBe('240.00')
    const out = applyFixes(text, 'fix' in plan ? [plan.fix] : [])
    expect(out.text).toBe('<a>\r\n  <cbc:TaxAmount currencyID="EUR">240.00</cbc:TaxAmount>\r\n</a>')
  })

  it('garde la correction la plus appuyée quand deux règles se contredisent (total et ventilation)', () => {
    const text = '<cac:TaxTotal>\n  <cbc:TaxAmount>40.00</cbc:TaxAmount>\n  <cac:TaxSubtotal>\n    <cbc:TaxAmount>45.00</cbc:TaxAmount>\n  </cac:TaxSubtotal>\n</cac:TaxTotal>'
    const lines = splitLines(text)
    const errors = [
      rule({ regle: 'BR-CO-14', ligne: 1, balise_xml: '/ubl:Invoice/cac:TaxTotal/cbc:TaxAmount', valeur_recue: '40.00', valeur_attendue: '45.00' }),
      rule({ regle: 'BR-CO-17', ligne: 3, balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount', valeur_recue: '45.00', valeur_attendue: '40.00' }),
      rule({ regle: 'BR-S-09', ligne: 3, balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount', valeur_recue: '45.00', valeur_attendue: '40.00' }),
    ]
    const plans = resolvePlans(errors.map((e) => planFix(lines, e)))
    expect(plans[0]).toEqual({ reason: 'consequence', of: 1 })
    const fixes = plans.flatMap((p) => ('fix' in p ? [p.fix] : []))
    expect(applyFixes(text, fixes).text).toBe(text.replace('45.00', '40.00'))
  })

  it('ne devine rien : valeur non numérique, structure ou occurrence ambiguë', () => {
    const lines = splitLines('<a>\n<cbc:TaxAmount>340.00</cbc:TaxAmount>\n<cbc:TaxAmount>340.00</cbc:TaxAmount>\n</a>')
    expect(planFix(lines, rule({ balise_xml: 'cbc:TaxAmount', valeur_recue: '340.00', valeur_attendue: '240.00' }))).toEqual({ reason: 'not-found' })
    expect(planFix(lines, rule({ balise_xml: 'cbc:IssueDate', valeur_recue: '2026', valeur_attendue: 'YYYY-MM-DD' }))).toEqual({ reason: 'no-value' })
    expect(planFix(lines, { ...rule({}), niveau: 'SYNTAXIQUE XSD' })).toEqual({ reason: 'structure' })
  })
})
