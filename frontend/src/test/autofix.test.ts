import { describe, expect, it } from 'vitest'
import type { ReportError } from '@/api/contracts'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { applyFixes, localName, planFix, resolvePlans, splitLines } from '@/lib/autofix'
import { buildSuggestions } from '@/lib/suggestions'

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

describe('suggestions de l’éditeur (facture réelle, erreurs relevées par le service)', () => {
  // Les 7 erreurs réellement renvoyées par le service pour tests/fixtures/x1/ubl_valid_04_invoice_lines_ancienne_version_reconstituee.xml
  const text = readFileSync(resolve(__dirname, '../../../tests/fixtures/x1/ubl_valid_04_invoice_lines_ancienne_version_reconstituee.xml'), 'utf-8')
  const errors = [
    rule({ regle: 'BR-06', ligne: 31, balise_xml: '/ubl:Invoice/cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName' }),
    rule({ regle: 'BR-07', ligne: 57, balise_xml: '/ubl:Invoice/cac:AccountingCustomerParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName' }),
    rule({ regle: 'BR-12', ligne: 109, balise_xml: '/ubl:Invoice/cac:LegalMonetaryTotal/cbc:LineExtensionAmount' }),
    rule({ regle: 'BR-CO-10', ligne: 109, balise_xml: '/ubl:Invoice/cac:LegalMonetaryTotal/cbc:LineExtensionAmount' }),
    rule({ regle: 'BR-CO-13', ligne: 109, balise_xml: '/ubl:Invoice/cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount', valeur_recue: '950.00', message: 'Le montant total hors TVA ne peut pas être vérifié : la somme des lignes est absente.' }),
    rule({ regle: 'BR-S-01', ligne: 90, balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal' }),
    rule({ regle: 'BR-S-08', ligne: 92, balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount', valeur_recue: '950.00' }),
  ]
  const s = buildSuggestions(text, errors)
  const at = (anchor: number) => s.filter((x) => x.anchor === anchor)

  it('affiche chaque solution sous la ligne signalée, et chaque erreur a une modification applicable', () => {
    expect(s.map((x) => x.anchor)).toEqual([31, 57, 90, 109])
    expect(s.every((x) => x.edits.length > 0)).toBe(true)
    expect(s.flatMap((x) => x.errors.map((e) => e.regle)).sort()).toEqual(errors.map((e) => e.regle).sort())
  })

  it('prépare la balise vide sous sa parente, sans inventer la valeur', () => {
    const [seller] = at(31)
    expect(seller.edits).toEqual([{ kind: 'insert', after: 49, text: '        <cbc:RegistrationName></cbc:RegistrationName>', caret: 30 }])
  })

  it('calcule le total des lignes à partir du fichier et y rattache les erreurs de la même ligne', () => {
    const [total] = at(109)
    expect(total.edits).toEqual([{ kind: 'insert', after: 109, text: '    <cbc:LineExtensionAmount currencyID="EUR">450.00</cbc:LineExtensionAmount>', caret: 52 }])
    expect(total.errors.map((e) => e.regle)).toEqual(['BR-12', 'BR-CO-10', 'BR-CO-13'])
  })

  it('reprend la catégorie de TVA de la ventilation pour l’article qui n’en a pas', () => {
    const [vat] = at(90)
    expect(vat.errors.map((e) => e.regle)).toEqual(['BR-S-01', 'BR-S-08'])
    expect(vat.edits).toHaveLength(1)
    const edit = vat.edits[0]
    expect(edit.kind === 'replace' && edit.after.trim()).toBe(
      '<cac:Item><cbc:Name>Prestation A</cbc:Name><cac:ClassifiedTaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>20</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory></cac:Item>',
    )
  })
})
