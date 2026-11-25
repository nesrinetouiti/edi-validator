import type { ReportError } from '@/api/contracts'
import { blockEnd, escape, findParent, indentOf, open, planFix, resolvePlans, splitLines } from './autofix'

/**
 * Suggestions de correction de l'éditeur, pour chaque erreur du rapport.
 *
 * Principe : la correction reste celle du service. L'interface n'applique qu'une modification déterminée par ce que le
 * service a établi (valeur attendue, chemin, ligne) ou par une donnée déjà présente dans le fichier (devise des
 * montants, catégorie de TVA de la ventilation, somme des lignes), ou une écriture normalisée (espaces, casse,
 * décimales, format de date). Une valeur que seul l'émetteur connaît (nom, code absent d'une liste…) n'est jamais
 * inventée : la balise est préparée vide, curseur placé pour la saisie. Le fichier obtenu est toujours revalidé par
 * le service, dont le rapport fait foi.
 */

/** Modification d'une ligne du fichier d'origine (numéros 1…n), ajout d'une ligne après l'une d'elles, ou retrait. */
export type Edit =
  | { kind: 'replace'; line: number; before: string; after: string }
  | { kind: 'insert'; after: number; text: string; caret?: number }
  | { kind: 'delete'; line: number; before: string }

export interface Plan {
  edits: Edit[]
  /** Précision affichée sous la solution : d'où vient la valeur, ce qui reste à vérifier ou à saisir. */
  note?: string
  /** Libellé du bouton quand plusieurs solutions sont proposées pour la même erreur. */
  label?: string
  /** La solution prépare une valeur que le visiteur doit encore saisir. */
  input?: boolean
}

type Draft = {
  key: string
  /** Ligne (1…n) du fichier d'origine sous laquelle la suggestion s'affiche : celle que le service signale. */
  anchor: number
  /** Rang de la solution parmi les choix proposés pour la même erreur (0 = première). */
  choice?: number
} & Plan

export type Suggestion = Draft & { errors: ReportError[] }

/* ------------------------------------------------------------------ outils */

const NUM = /^[+-]?\d+(?:\.\d+)?$/
const decimals = (v: string) => (v.includes('.') ? v.split('.')[1].length : 0)
const localOf = (seg: string) => seg.replace(/\[.*?\]/g, '').replace(/^@/, '').split(':').pop()!
const qname = (seg: string) => seg.replace(/\[.*?\]/g, '')
const PEPPOL_CUSTOMIZATION = 'urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0'
const PEPPOL_PROCESS = 'urn:fdc:peppol.eu:2017:poacc:billing:01:1.0'
const EN16931 = 'urn:cen.eu:en16931:2017'

/** Ordre des balises enfants dans les blocs les plus fréquents (schémas UBL 2.1 et CII D16B). */
const ORDER: Record<string, string[]> = {
  Invoice: ['UBLExtensions', 'UBLVersionID', 'CustomizationID', 'ProfileID', 'ProfileExecutionID', 'ID', 'CopyIndicator', 'UUID', 'IssueDate', 'IssueTime', 'DueDate', 'InvoiceTypeCode', 'Note', 'TaxPointDate', 'DocumentCurrencyCode', 'TaxCurrencyCode', 'PricingCurrencyCode', 'PaymentCurrencyCode', 'PaymentAlternativeCurrencyCode', 'AccountingCostCode', 'AccountingCost', 'LineCountNumeric', 'BuyerReference', 'InvoicePeriod', 'OrderReference', 'BillingReference', 'DespatchDocumentReference', 'ReceiptDocumentReference', 'StatementDocumentReference', 'OriginatorDocumentReference', 'ContractDocumentReference', 'AdditionalDocumentReference', 'ProjectReference', 'Signature', 'AccountingSupplierParty', 'AccountingCustomerParty', 'PayeeParty', 'BuyerCustomerParty', 'SellerSupplierParty', 'TaxRepresentativeParty', 'Delivery', 'DeliveryTerms', 'PaymentMeans', 'PaymentTerms', 'PrepaidPayment', 'AllowanceCharge', 'TaxExchangeRate', 'PricingExchangeRate', 'PaymentExchangeRate', 'PaymentAlternativeExchangeRate', 'TaxTotal', 'WithholdingTaxTotal', 'LegalMonetaryTotal', 'InvoiceLine'],
  CreditNote: ['UBLExtensions', 'UBLVersionID', 'CustomizationID', 'ProfileID', 'ProfileExecutionID', 'ID', 'CopyIndicator', 'UUID', 'IssueDate', 'IssueTime', 'TaxPointDate', 'CreditNoteTypeCode', 'Note', 'DocumentCurrencyCode', 'TaxCurrencyCode', 'PricingCurrencyCode', 'PaymentCurrencyCode', 'PaymentAlternativeCurrencyCode', 'AccountingCostCode', 'AccountingCost', 'LineCountNumeric', 'BuyerReference', 'InvoicePeriod', 'DiscrepancyResponse', 'OrderReference', 'BillingReference', 'DespatchDocumentReference', 'ReceiptDocumentReference', 'ContractDocumentReference', 'AdditionalDocumentReference', 'StatementDocumentReference', 'OriginatorDocumentReference', 'Signature', 'AccountingSupplierParty', 'AccountingCustomerParty', 'PayeeParty', 'BuyerCustomerParty', 'SellerSupplierParty', 'TaxRepresentativeParty', 'Delivery', 'DeliveryTerms', 'PaymentMeans', 'PaymentTerms', 'TaxExchangeRate', 'PricingExchangeRate', 'PaymentExchangeRate', 'PaymentAlternativeExchangeRate', 'AllowanceCharge', 'TaxTotal', 'LegalMonetaryTotal', 'CreditNoteLine'],
  Party: ['MarkCareIndicator', 'MarkAttentionIndicator', 'WebsiteURI', 'LogoReferenceID', 'EndpointID', 'IndustryClassificationCode', 'PartyIdentification', 'PartyName', 'Language', 'PostalAddress', 'PhysicalLocation', 'PartyTaxScheme', 'PartyLegalEntity', 'Contact'],
  PostalAddress: ['ID', 'AddressTypeCode', 'AddressFormatCode', 'Postbox', 'Floor', 'Room', 'StreetName', 'AdditionalStreetName', 'BlockName', 'BuildingName', 'BuildingNumber', 'InhouseMail', 'Department', 'MarkAttention', 'MarkCare', 'PlotIdentification', 'CitySubdivisionName', 'CityName', 'PostalZone', 'CountrySubentity', 'CountrySubentityCode', 'Region', 'District', 'TimezoneOffset', 'AddressLine', 'Country'],
  PartyLegalEntity: ['RegistrationName', 'CompanyID', 'RegistrationDate', 'RegistrationExpirationDate', 'CompanyLegalFormCode', 'CompanyLegalForm'],
  LegalMonetaryTotal: ['LineExtensionAmount', 'TaxExclusiveAmount', 'TaxInclusiveAmount', 'AllowanceTotalAmount', 'ChargeTotalAmount', 'PrepaidAmount', 'PayableRoundingAmount', 'PayableAmount', 'PayableAlternativeAmount'],
  InvoiceLine: ['ID', 'UUID', 'Note', 'InvoicedQuantity', 'LineExtensionAmount', 'TaxPointDate', 'AccountingCostCode', 'AccountingCost', 'PaymentPurposeCode', 'FreeOfChargeIndicator', 'InvoicePeriod', 'OrderLineReference', 'DespatchLineReference', 'ReceiptLineReference', 'BillingReference', 'DocumentReference', 'PricingReference', 'OriginatorParty', 'Delivery', 'PaymentTerms', 'AllowanceCharge', 'TaxTotal', 'WithholdingTaxTotal', 'Item', 'Price'],
  CreditNoteLine: ['ID', 'UUID', 'Note', 'CreditedQuantity', 'LineExtensionAmount', 'TaxPointDate', 'AccountingCostCode', 'AccountingCost', 'PaymentPurposeCode', 'FreeOfChargeIndicator', 'InvoicePeriod', 'OrderLineReference', 'DiscrepancyResponse', 'DespatchLineReference', 'ReceiptLineReference', 'BillingReference', 'DocumentReference', 'PricingReference', 'OriginatorParty', 'Delivery', 'PaymentTerms', 'TaxTotal', 'AllowanceCharge', 'Item', 'Price'],
  Item: ['Description', 'PackQuantity', 'PackSizeNumeric', 'CatalogueIndicator', 'Name', 'HazardousRiskIndicator', 'AdditionalInformation', 'Keyword', 'BrandName', 'ModelName', 'BuyersItemIdentification', 'SellersItemIdentification', 'ManufacturersItemIdentification', 'StandardItemIdentification', 'CatalogueItemIdentification', 'AdditionalItemIdentification', 'CatalogueDocumentReference', 'ItemSpecificationDocumentReference', 'OriginCountry', 'CommodityClassification', 'TransactionConditions', 'HazardousItem', 'ClassifiedTaxCategory', 'AdditionalItemProperty'],
  Price: ['PriceAmount', 'BaseQuantity', 'PriceChangeReason', 'PriceTypeCode', 'PriceType', 'OrderableUnitFactorRate', 'ValidityPeriod', 'PriceList', 'AllowanceCharge', 'PricingExchangeRate'],
  TaxCategory: ['ID', 'Name', 'Percent', 'BaseUnitMeasure', 'PerUnitAmount', 'TaxExemptionReasonCode', 'TaxExemptionReason', 'TierRange', 'TierRatePercent', 'TaxScheme'],
  SellerTradeParty: ['ID', 'GlobalID', 'Name', 'RoleCode', 'Description', 'SpecifiedLegalOrganization', 'DefinedTradeContact', 'PostalTradeAddress', 'URIUniversalCommunication', 'SpecifiedTaxRegistration'],
  BuyerTradeParty: ['ID', 'GlobalID', 'Name', 'RoleCode', 'Description', 'SpecifiedLegalOrganization', 'DefinedTradeContact', 'PostalTradeAddress', 'URIUniversalCommunication', 'SpecifiedTaxRegistration'],
  PostalTradeAddress: ['PostcodeCode', 'LineOne', 'LineTwo', 'LineThree', 'CityName', 'CountryID', 'CountrySubDivisionName'],
  SpecifiedTradeSettlementHeaderMonetarySummation: ['LineTotalAmount', 'ChargeTotalAmount', 'AllowanceTotalAmount', 'TaxBasisTotalAmount', 'TaxTotalAmount', 'RoundingAmount', 'GrandTotalAmount', 'TotalPrepaidAmount', 'DuePayableAmount'],
  ApplicableTradeTax: ['CalculatedAmount', 'TypeCode', 'ExemptionReason', 'BasisAmount', 'LineTotalBasisAmount', 'AllowanceChargeBasisAmount', 'CategoryCode', 'ExemptionReasonCode', 'TaxPointDate', 'DueDateTypeCode', 'RateApplicablePercent'],
  CategoryTradeTax: ['TypeCode', 'CategoryCode', 'RateApplicablePercent'],
  SpecifiedLineTradeDelivery: ['BilledQuantity'],
  AllowanceCharge: ['ID', 'ChargeIndicator', 'AllowanceChargeReasonCode', 'AllowanceChargeReason', 'MultiplierFactorNumeric', 'PrepaidIndicator', 'SequenceNumeric', 'Amount', 'BaseAmount', 'AccountingCostCode', 'AccountingCost', 'PerUnitAmount', 'TaxCategory', 'TaxTotal', 'PaymentMeans'],
  TaxTotal: ['TaxAmount', 'RoundingAmount', 'TaxEvidenceIndicator', 'TaxIncludedIndicator', 'TaxSubtotal'],
  TaxSubtotal: ['TaxableAmount', 'TaxAmount', 'CalculationSequenceNumeric', 'TransactionCurrencyTaxAmount', 'Percent', 'BaseUnitMeasure', 'PerUnitAmount', 'TierRange', 'TierRatePercent', 'TaxCategory'],
  PaymentMeans: ['ID', 'PaymentMeansCode', 'PaymentDueDate', 'PaymentChannelCode', 'InstructionID', 'InstructionNote', 'PaymentID', 'CardAccount', 'PayerFinancialAccount', 'PayeeFinancialAccount', 'CreditAccount', 'PaymentMandate', 'TradeFinancing'],
  ClassifiedTaxCategory: ['ID', 'Name', 'Percent', 'BaseUnitMeasure', 'PerUnitAmount', 'TaxExemptionReasonCode', 'TaxExemptionReason', 'TierRange', 'TierRatePercent', 'TaxScheme'],
  ApplicableHeaderTradeSettlement: ['CreditorReferenceID', 'PaymentReference', 'TaxCurrencyCode', 'InvoiceCurrencyCode', 'InvoiceIssuerReference', 'InvoicerTradeParty', 'InvoiceeTradeParty', 'PayeeTradeParty', 'TaxApplicableTradeCurrencyExchange', 'SpecifiedTradeSettlementPaymentMeans', 'ApplicableTradeTax', 'BillingSpecifiedPeriod', 'SpecifiedTradeAllowanceCharge', 'SpecifiedLogisticsServiceCharge', 'SpecifiedTradePaymentTerms', 'SpecifiedTradeSettlementHeaderMonetarySummation', 'InvoiceReferencedDocument', 'ReceivableSpecifiedTradeAccountingAccount', 'SpecifiedAdvancePayment'],
  ExchangedDocument: ['ID', 'Name', 'TypeCode', 'IssueDateTime', 'CopyIndicator', 'LanguageID', 'IncludedNote', 'EffectiveSpecifiedPeriod'],
  SpecifiedTradeSettlementLineMonetarySummation: ['LineTotalAmount'],
}

/** Fin de la balise ouvrante (qui peut s'étendre sur plusieurs lignes, comme la racine et ses espaces de noms). */
function headEnd(lines: string[], start: number) {
  for (let i = start; i < Math.min(lines.length, start + 30); i++) {
    const from = i === start ? lines[i].search(/<[A-Za-z_]/) : 0
    if (lines[i].indexOf('>', Math.max(0, from)) >= 0) return i
  }
  return start
}

const rootLine = (lines: string[]) => lines.findIndex((l) => /^\s*<[A-Za-z_][\w.:-]*[\s>]/.test(l) && !/^\s*<\?|^\s*<!/.test(l))

/** Monnaie du document : code déclaré, sinon unique devise portée par les montants. */
function documentCurrency(text: string, wrong?: string) {
  const declared = text.match(/<(?:[\w.-]+:)?(?:DocumentCurrencyCode|InvoiceCurrencyCode)>\s*([A-Z]{3})\s*</)?.[1]
  if (declared && declared !== wrong) return declared
  const all = new Set([...text.matchAll(/currencyID="([A-Z]{3})"/g)].map((m) => m[1]).filter((c) => c !== wrong))
  return all.size === 1 ? [...all][0] : null
}

/** Lignes (indices) des enfants directs `local` du bloc [start, end]. */
function directChildren(lines: string[], start: number, end: number, local: string) {
  const out: number[] = []
  const first = headEnd(lines, start) + 1
  for (let i = first; i < end; i++) {
    const m = lines[i].match(/^\s*<([\w.-]+:)?([\w.-]+)(?=[\s>/])/)
    if (!m) continue
    if (m[2] === local) out.push(i)
    // Saut du bloc enfant entier : seuls les enfants directs comptent.
    if (!/\/>\s*$/.test(lines[i])) {
      const close = blockEnd(lines, i, m[2])
      if (close > i) i = close
    }
  }
  return out
}

/** Bloc parent `local`, au plus près de la ligne indiquée par le service, sinon unique dans le fichier. */
function parentBlock(lines: string[], ligne: number | null, local: string): number | null {
  if (ligne) {
    const p = findParent(lines, ligne, local)
    if (p !== null) return p
    // La ligne peut se trouver dans le bloc parent : on remonte au bloc qui l'englobe.
    for (let i = ligne - 1; i >= 0 && i >= ligne - 400; i--) if (open(local).test(lines[i]) && blockEnd(lines, i, local) >= ligne - 1) return i
  }
  const hits = lines.map((l, i) => (open(local).test(l) ? i : -1)).filter((i) => i >= 0)
  return hits.length === 1 ? hits[0] : null
}

/** Valeur d'un élément sur une seule ligne, ou d'un attribut de son ouverture. */
type Spot = { line: number; start: number; end: number; value: string }

function spotsOn(text: string, line: number, local: string, attr: string | null): Spot[] {
  const out: Spot[] = []
  const re = new RegExp(`<(?:[\\w.-]+:)?${escape(local)}((?:\\s[^>]*?)?)(/?)>`, 'g')
  for (const m of text.matchAll(re)) {
    const tagEnd = m.index! + m[0].length
    if (attr) {
      const a = new RegExp(`\\s${escape(attr)}\\s*=\\s*"([^"]*)"`).exec(m[1])
      if (!a) continue
      const start = m.index! + 1 + text.slice(m.index! + 1).indexOf(a[0]) + a[0].indexOf('"') + 1
      out.push({ line, start, end: start + a[1].length, value: a[1] })
    } else {
      if (m[2]) continue
      const close = text.indexOf('</', tagEnd)
      if (close < 0) continue
      out.push({ line, start: tagEnd, end: close, value: text.slice(tagEnd, close) })
    }
  }
  return out
}

/** Retrouve la valeur visée par l'erreur : sur sa ligne, dans son bloc parent, à proximité, ou unique. */
function locate(lines: string[], e: ReportError, match: (v: string) => boolean): Spot | null {
  if (!e.balise_xml) return null
  const path = e.balise_xml.split('/').filter(Boolean)
  const last = path[path.length - 1]
  const attr = last.startsWith('@') ? last.slice(1) : null
  const elemSeg = attr ? path[path.length - 2] : last
  if (!elemSeg) return null
  const local = localOf(elemSeg)
  const all = lines.flatMap((t, i) => spotsOn(t, i, local, attr)).filter((s) => match(s.value))
  if (all.length === 1) return all[0]
  if (!all.length) return null
  if (e.ligne) {
    const on = all.filter((s) => s.line === e.ligne! - 1)
    if (on.length === 1) return on[0]
    const parentSeg = path[path.length - (attr ? 3 : 2)]
    if (parentSeg) {
      const p = parentBlock(lines, e.ligne, localOf(parentSeg))
      if (p !== null) {
        const end = blockEnd(lines, p, localOf(parentSeg))
        const inside = all.filter((s) => s.line > p && s.line <= end)
        if (inside.length === 1) return inside[0]
      }
    }
    const near = all.filter((s) => Math.abs(s.line - (e.ligne! - 1)) <= 3)
    if (near.length === 1) return near[0]
  }
  return null
}

/** Valeur portée par un attribut de l'élément visé (devise, unité…) quand le chemin désigne l'élément lui-même. */
function locateAttr(lines: string[], e: ReportError, recue: string): Spot | null {
  if (!e.balise_xml) return null
  const last = e.balise_xml.split('/').filter(Boolean).pop()!
  if (last.startsWith('@')) return null
  const local = localOf(last)
  const re = new RegExp(`<(?:[\\w.-]+:)?${escape(local)}\\s[^>]*?\\b([\\w.-]+)\\s*=\\s*"${escape(recue.trim())}"`)
  const hits: Spot[] = []
  lines.forEach((t, i) => {
    const m = re.exec(t)
    if (!m) return
    const start = t.indexOf(`"${recue.trim()}"`, m.index) + 1
    hits.push({ line: i, start, end: start + recue.trim().length, value: recue.trim() })
  })
  if (hits.length === 1) return hits[0]
  const on = e.ligne ? hits.filter((h) => h.line === e.ligne! - 1) : []
  return on.length === 1 ? on[0] : null
}

const replaceSpot = (lines: string[], s: Spot, value: string): Edit => ({ kind: 'replace', line: s.line + 1, before: lines[s.line], after: lines[s.line].slice(0, s.start) + value + lines[s.line].slice(s.end) })

/** Valeur vide pour XML : espaces, tabulations et retours, écrits tels quels ou en références de caractères. */
const blank = (v: string) => !v.replace(/&#(?:x0*(?:9|a|d|20)|0*(?:9|10|13|32));/gi, ' ').trim()

const same = (a: string, b: string) => a === b || a.trim() === b.trim() || (NUM.test(a.trim()) && NUM.test(b.trim()) && Number(a) === Number(b))

/* ------------------------------------------------------------------ valeurs */

/** Nouvelle valeur pour une valeur présente : établie par le service, ou écriture normalisée. */
function newValue(e: ReportError, value: string, text: string): { value: string; note?: string } | null {
  const msg = e.message
  const recue = value
  const attendue = e.valeur_attendue?.trim()
  const local = e.balise_xml ? localOf(e.balise_xml.split('/').filter(Boolean).pop()!) : ''
  if (attendue && !/AAAA|YYYY|au plus/.test(attendue) && !/\[\d+\]/.test(e.balise_xml ?? '') && attendue.length <= 120 && !same(attendue, recue)) {
    if (NUM.test(attendue) && NUM.test(recue.trim())) {
      const d = decimals(recue.trim())
      const fixed = Number(attendue).toFixed(d)
      return { value: Number(fixed) === Number(attendue) ? fixed : attendue }
    }
    if (!NUM.test(attendue) || !/^\d+$/.test(recue.trim())) return { value: attendue }
  }
  if (attendue?.startsWith('AAAAMMJJ')) {
    const m = recue.trim().match(/^(\d{4})-(\d{2})-(\d{2})/)
    if (m) return { value: `${m[1]}${m[2]}${m[3]}` }
  }
  if (recue !== recue.trim() && recue.trim()) return { value: recue.trim() }
  if (/majuscules et minuscules/.test(msg)) return { value: /mime/i.test(e.balise_xml ?? '') ? recue.toLowerCase() : recue.toUpperCase() }
  if (local === 'ChargeIndicator' && /^[01]$/.test(recue.trim())) return { value: recue.trim() === '1' ? 'true' : 'false' }
  if (/décimales/.test(msg) && NUM.test(recue.trim())) return { value: Number(recue).toFixed(2), note: 'Arrondi à deux décimales : à vérifier.' }
  if (local === 'BaseQuantity' && Number(recue) === 0) return { value: '1', note: 'Quantité de base par défaut (1) : à vérifier.' }
  if (/^BR-4[78]$/.test(e.regle) && recue.trim() && recue.trim() !== 'VAT') return { value: 'VAT' }
  // Un montant de TVA peut légitimement être dans la devise de comptabilisation de la TVA : pas de devise imposée.
  const taxCurrency = /<(?:[\w.-]+:)?TaxCurrencyCode>\s*[A-Z]{3}\s*</.test(text) && /TaxAmount|TaxTotal/.test(e.balise_xml ?? '')
  if (!taxCurrency && /CurrencyCode$|currencyID/.test(e.balise_xml ?? '') && /^[A-Z]{3}$/.test(recue.trim())) {
    const cur = documentCurrency(text, recue.trim())
    if (cur && cur !== recue.trim()) return { value: cur, note: `Devise du document (${cur}) : à vérifier.` }
  }
  if (local === 'ProfileID' && /processus/.test(msg)) return { value: PEPPOL_PROCESS, note: 'Processus de facturation Peppol standard : à vérifier.' }
  if (local === 'InvoiceTypeCode' && recue.trim() === '326') return { value: '380', note: 'Facture commerciale (380) : à vérifier.' }
  if (/ExemptionReasonCode$/.test(local) && /\s/.test(recue.trim())) return { value: recue.trim().replace(/\s+/g, '-'), note: 'Espace remplacé par un tiret, comme dans la liste VATEX : à vérifier.' }
  return null
}

/** Valeur à mettre dans une balise vide ou absente, quand le fichier ou le message la déterminent. */
function fillValue(e: ReportError, local: string, text: string, scope: string): { value: string; note: string } | null {
  if (/CurrencyCode$/.test(local)) {
    const all = new Set([...text.matchAll(/currencyID="([A-Z]{3})"/g)].map((m) => m[1]))
    if (all.size === 1) return { value: [...all][0], note: 'Devise portée par les montants du fichier : à vérifier.' }
  }
  if (local === 'ID' && /ligne (?:de facture|d['’]avoir) n° (\d+)/.test(e.message) && /Line\b|LineItem|Line\/cbc:ID$/.test(e.balise_xml ?? '')) {
    const n = e.message.match(/n° (\d+)/)![1]
    return { value: n, note: `Numéro de la ligne (${n}) : à vérifier.` }
  }
  if (local === 'CreditNoteTypeCode') return { value: '381', note: 'Avoir commercial (381) : à vérifier.' }
  if (local === 'InvoiceTypeCode') return { value: '380', note: 'Facture commerciale (380) : à vérifier.' }
  const amount = (name: string) => {
    const m = scope.match(new RegExp(`<(?:[\\w.-]+:)?${name}(?:\\s[^>]*)?>\\s*([+-]?\\d+(?:\\.\\d+)?)\\s*<`))
    return m ? Number(m[1]) : null
  }
  const money = (v: number) => (Math.round(v * 100) / 100).toFixed(2)
  if (local === 'PayableAmount' || local === 'DuePayableAmount') {
    const ttc = amount(local === 'PayableAmount' ? 'TaxInclusiveAmount' : 'GrandTotalAmount')
    if (ttc !== null) {
      const paid = amount(local === 'PayableAmount' ? 'PrepaidAmount' : 'TotalPrepaidAmount') ?? 0
      const round = amount(local === 'PayableAmount' ? 'PayableRoundingAmount' : 'RoundingAmount') ?? 0
      return { value: money(ttc - paid + round), note: 'Total TTC − montant déjà payé + arrondi, d’après les totaux du fichier : à vérifier.' }
    }
  }
  if (local === 'LineExtensionAmount' || local === 'LineTotalAmount') {
    const tag = local === 'LineExtensionAmount' ? 'LineExtensionAmount' : 'LineTotalAmount'
    const re = new RegExp(`<(?:[\\w.-]+:)?${tag}(?:\\s[^>]*)?>\\s*([+-]?\\d+(?:\\.\\d+)?)\\s*<`, 'g')
    const amounts = [...text.matchAll(re)].map((m) => m[1])
    if (amounts.length && /LegalMonetaryTotal|HeaderMonetarySummation/.test(e.balise_xml ?? '')) {
      const total = amounts.reduce((n, v) => n + Number(v), 0)
      return { value: money(total), note: `Somme des montants nets des ${amounts.length} ligne${amounts.length > 1 ? 's' : ''} du fichier (${amounts.join(' + ')}) : à vérifier.` }
    }
  }
  if (local === 'TaxInclusiveAmount' || local === 'GrandTotalAmount') {
    const ht = amount(local === 'TaxInclusiveAmount' ? 'TaxExclusiveAmount' : 'TaxBasisTotalAmount')
    const tva = amount(local === 'TaxInclusiveAmount' ? 'TaxAmount' : 'TaxTotalAmount') ?? (local === 'TaxInclusiveAmount' ? Number(text.match(/<(?:[\w.-]+:)?TaxTotal>\s*<(?:[\w.-]+:)?TaxAmount[^>]*>\s*([\d.]+)/)?.[1] ?? NaN) : null)
    if (ht !== null && tva !== null && !Number.isNaN(tva)) return { value: money(ht + tva), note: 'Total hors TVA + total de TVA, d’après le fichier : à vérifier.' }
  }
  if (local === 'TaxBasisTotalAmount' || local === 'TaxExclusiveAmount') {
    const lines = amount(local === 'TaxExclusiveAmount' ? 'LineExtensionAmount' : 'LineTotalAmount')
    if (lines !== null) {
      const allow = amount('AllowanceTotalAmount') ?? 0
      const charge = amount('ChargeTotalAmount') ?? 0
      return { value: money(lines - allow + charge), note: 'Total des lignes − remises + charges, d’après le fichier : à vérifier.' }
    }
  }
  return null
}

/* ------------------------------------------------------------------ ajouts */

/** Point d'insertion d'un enfant `local` dans le bloc [start, end] : avant le premier frère qui doit le suivre. */
function insertionPoint(lines: string[], start: number, end: number, parentLocal: string, local: string): number {
  const order = ORDER[parentLocal]
  const head = headEnd(lines, start)
  if (!order || !order.includes(local)) return local === 'ID' ? head : end - 1
  const after = new Set(order.slice(order.indexOf(local) + 1))
  for (let i = head + 1; i < end; i++) {
    const m = lines[i].match(/^\s*<([\w.-]+:)?([\w.-]+)(?=[\s>/])/)
    if (!m) continue
    if (after.has(m[2])) return i - 1
    if (!/\/>\s*$/.test(lines[i])) {
      const close = blockEnd(lines, i, m[2])
      if (close > i) i = close
    }
  }
  return end - 1
}

function childIndent(lines: string[], start: number, end: number) {
  const head = lines[start]
  const next = lines.slice(headEnd(lines, start) + 1, end + 1).find((l) => l.trim() && !l.trim().startsWith('<!--'))
  return next && indentOf(next).length > indentOf(head).length ? indentOf(next) : `${indentOf(head)}  `
}

/** Agrégat (bloc composé) plutôt que valeur simple : préfixe cac en UBL, nom d'élément composé en CII. */
const isAggregate = (seg: string) =>
  seg.startsWith('cac:') || (!seg.startsWith('cbc:') && !/(ID|Code|Amount|Name|Percent|Quantity|Indicator|Numeric|DateTimeString|DateTime|Date|Text|Reason|Description|LineOne|LineTwo|LineThree|Content|Value|Measure|Rate)$/.test(localOf(seg)))

const CONTAINER_CHILDREN: Record<string, string[]> = {
  PostalAddress: ['cac:Country', 'cbc:IdentificationCode'],
  PostalTradeAddress: ['ram:CountryID'],
  Country: ['cbc:IdentificationCode'],
  SpecifiedLineTradeDelivery: ['ram:BilledQuantity'],
}

/** Balise absente : préparée à sa place, avec les blocs intermédiaires manquants ; valeur déduite ou à saisir. */
function planAbsent(lines: string[], e: ReportError, path: string[], text: string): Plan | null {
  if (path.length < 2) return null
  const segs = path.map(qname)
  const leafLocal = localOf(segs[segs.length - 1])
  if (segs[segs.length - 1].startsWith('@')) return null
  // Ancêtre présent le plus proche.
  let k = segs.length - 2
  let start: number | null = null
  for (; k >= 0; k--) {
    start = k === 0 ? rootLine(lines) : parentBlock(lines, e.ligne, localOf(segs[k]))
    if (start !== null && start >= 0) break
  }
  if (start === null || start < 0 || k < 0) return null
  const parentLocal = localOf(segs[k])
  const end = blockEnd(lines, start, parentLocal)
  const missing = segs.slice(k + 1)
  if (directChildren(lines, start, end, localOf(missing[0])).length) return null
  const prefixes = missing.map((s) => (s.includes(':') ? s.split(':')[0] : null))
  if (prefixes.some((p) => p && !text.includes(`<${p}:`))) return null

  const at = insertionPoint(lines, start, end, parentLocal, localOf(missing[0]))
  const indent = childIndent(lines, start, end)
  // Un bloc (agrégat) sans contenu connu serait lui-même invalide : son contenu reste à saisir dans votre logiciel.
  if (isAggregate(segs[segs.length - 1]) && !CONTAINER_CHILDREN[leafLocal]) return null
  const chain = [...missing, ...(CONTAINER_CHILDREN[leafLocal] ?? [])]
  const finalLocal = localOf(chain[chain.length - 1])
  const scope = lines.slice(start, end + 1).join('\n')
  const filled = fillValue(e, finalLocal, text, scope)
  let attr = ''
  if (/Amount$/.test(finalLocal)) {
    const cur = documentCurrency(text)
    if (cur) attr = ` currencyID="${cur}"`
  }
  const out: { text: string; caret?: number }[] = []
  chain.forEach((seg, i) => {
    const pad = indent + '  '.repeat(i)
    if (i < chain.length - 1) out.push({ text: `${pad}<${seg}>` })
    else {
      const openTag = `${pad}<${seg}${attr}>`
      const value = filled?.value ?? ''
      out.push({ text: `${openTag}${value}</${seg}>`, caret: openTag.length + value.length })
    }
  })
  for (let i = chain.length - 2; i >= 0; i--) out.push({ text: `${indent + '  '.repeat(i)}</${chain[i]}>` })
  // Insertions successives après la même ligne d'origine : l'ordre est conservé à l'application.
  const edits: Edit[] = out.map((o) => ({ kind: 'insert', after: at + 1, text: o.text, ...(o.caret !== undefined ? { caret: o.caret } : {}) }))
  const where = `Ajouté dans <${segs[k]}>, après la ligne ${at + 1}.`
  return filled ? { edits, note: `${where} ${filled.note}` } : { edits, note: `${where} Saisissez la valeur entre les deux balises.`, input: true }
}

/** Élément en trop : la n-ième occurrence (indiquée par le chemin, ou la seconde) est retirée. */
function planDuplicate(lines: string[], e: ReportError): Plan | null {
  if (!e.balise_xml) return null
  const path = e.balise_xml.split('/').filter(Boolean)
  let idx = path.findIndex((s) => /\[\d+\]/.test(s))
  let n = idx >= 0 ? Number(path[idx].match(/\[(\d+)\]/)![1]) : 0
  if (idx < 0) {
    const m = e.message.match(/figure (\d+) fois|comporte (\d+) |indique (\d+) |déclare (\d+) /)
    if (!m) return null
    idx = path.length - 1
    n = 2
  }
  if (n < 2 || idx < 1) return null
  const local = localOf(path[idx])
  const parentLocal = localOf(path[idx - 1])
  const start = idx - 1 === 0 ? rootLine(lines) : parentBlock(lines, e.ligne, parentLocal)
  if (start === null || start < 0) return null
  const end = blockEnd(lines, start, parentLocal)
  const kids = directChildren(lines, start, end, local)
  if (kids.length < n) return null
  const first = kids[n - 1]
  const last = /\/>\s*$/.test(lines[first]) ? first : blockEnd(lines, first, local)
  const edits: Edit[] = []
  for (let i = first; i <= last; i++) edits.push({ kind: 'delete', line: i + 1, before: lines[i] })
  return { edits, note: `Retire la ${n === 2 ? 'deuxième' : `${n}e`} occurrence de <${qname(path[idx])}> : vérifiez que c’est bien celle à supprimer.` }
}

/** Élément à retirer entièrement (devise de TVA inutile, code de motif vide…). */
function planRemove(lines: string[], e: ReportError, why: string): Plan | null {
  const spot = locate(lines, e, () => true)
  if (!spot) return null
  return { edits: [{ kind: 'delete', line: spot.line + 1, before: lines[spot.line] }], note: why }
}

/** Erreur de structure (XSD) : balise attendue absente, ajoutée dans le bloc indiqué. */
function planXsd(lines: string[], e: ReportError, text: string): Plan | null {
  const expected = e.details?.[0]?.balise_attendue ?? e.message.match(/Balise attendue : ([\w.-]+:[\w.-]+)/)?.[1]
  if (!expected || !e.chemin || /,/.test(expected)) return null
  const segs = e.chemin.split('/').filter(Boolean).map(qname)
  const parentLocal = localOf(segs[segs.length - 1])
  const hits = lines.map((l, i) => (open(parentLocal).test(l) ? i : -1)).filter((i) => i >= 0)
  const start = segs.length === 1 ? rootLine(lines) : hits.length === 1 ? hits[0] : e.details?.[0]?.ligne ? parentBlock(lines, e.details[0].ligne, parentLocal) : null
  if (start === null || start < 0) return null
  const end = blockEnd(lines, start, parentLocal)
  const local = localOf(expected)
  if (isAggregate(expected) && !CONTAINER_CHILDREN[local]) return null
  if (directChildren(lines, start, end, local).length) return null
  const found = e.details?.[0]?.balise_trouvee
  let at = insertionPoint(lines, start, end, parentLocal, local)
  if (found && !ORDER[parentLocal]?.includes(local)) {
    const f = directChildren(lines, start, end, localOf(found))[0]
    if (f !== undefined) at = f - 1
  }
  const indent = childIndent(lines, start, end)
  const filled = fillValue({ ...e, balise_xml: `${e.chemin}/${expected}` }, local, text, lines.slice(start, end + 1).join('\n'))
  const cur = /Amount$/.test(local) ? documentCurrency(text) : null
  const openTag = `${indent}<${expected}${cur ? ` currencyID="${cur}"` : ''}>`
  const value = filled?.value ?? ''
  return {
    edits: [{ kind: 'insert', after: at + 1, text: `${openTag}${value}</${expected}>`, caret: openTag.length + value.length }],
    note: filled ? `Ajoutée dans <${segs[segs.length - 1]}>. ${filled.note}` : `Ajoutée dans <${segs[segs.length - 1]}>. Saisissez la valeur entre les deux balises.`,
    input: !filled,
  }
}

/** Format non reconnu : on propose de déclarer l'un des formats pris en charge (choix du visiteur). */
function planProfile(lines: string[], e: ReportError, text: string): Plan[] {
  if (!/^(UNKNOWN_PROFILE|PROFILE_MARKERS_INSUFFICIENT|UNKNOWN_UBL_PROFILE|UNKNOWN_CII_PROFILE)$/.test(e.regle)) return []
  const root = rootLine(lines)
  if (root < 0) return []
  const rootLocal = lines[root].match(/<(?:[\w.-]+:)?([\w.-]+)/)![1]
  const end = blockEnd(lines, root, rootLocal)
  if (rootLocal === 'CrossIndustryInvoice') {
    const ids = lines.map((l, i) => (/GuidelineSpecifiedDocumentContextParameter/.test(l) ? i : -1)).filter((i) => i >= 0)
    const edits: Edit[] = []
    if (ids.length) {
      const blockStart = ids[0]
      const blockStop = blockEnd(lines, blockStart, 'GuidelineSpecifiedDocumentContextParameter')
      const s = lines.slice(blockStart, blockStop + 1).flatMap((t, j) => spotsOn(t, blockStart + j, 'ID', null))[0]
      if (!s || s.value === EN16931) return []
      edits.push(replaceSpot(lines, s, EN16931))
    } else {
      const ctx = lines.findIndex((l) => /<(?:[\w.-]+:)?ExchangedDocumentContext[\s>]/.test(l))
      if (ctx < 0) return []
      const p = lines[ctx].match(/<([\w.-]+):ExchangedDocumentContext/)?.[1] ?? 'ram'
      const indent = childIndent(lines, ctx, blockEnd(lines, ctx, 'ExchangedDocumentContext'))
      edits.push({ kind: 'insert', after: headEnd(lines, ctx) + 1, text: `${indent}<${p}:GuidelineSpecifiedDocumentContextParameter><${p}:ID>${EN16931}</${p}:ID></${p}:GuidelineSpecifiedDocumentContextParameter>` })
    }
    return [{ edits, label: 'Déclarer EN 16931 (CII)', note: 'Change le format déclaré du document : à faire seulement s’il suit bien la norme EN 16931.' }]
  }
  if (rootLocal !== 'Invoice' && rootLocal !== 'CreditNote') return []
  const p = text.includes('<cbc:') ? 'cbc' : null
  if (!p) return []
  const indent = childIndent(lines, root, end)
  const marker = (local: string) => directChildren(lines, root, end, local)
  const set = (local: string, value: string, edits: Edit[]) => {
    const found = marker(local)
    if (found.length) {
      const s = spotsOn(lines[found[0]], found[0], local, null)[0]
      if (s && s.value !== value) edits.push(replaceSpot(lines, s, value))
      else if (!s) edits.push({ kind: 'replace', line: found[0] + 1, before: lines[found[0]], after: `${indent}<${p}:${local}>${value}</${p}:${local}>` })
      found.slice(1).forEach((i) => edits.push({ kind: 'delete', line: i + 1, before: lines[i] }))
    } else {
      edits.push({ kind: 'insert', after: insertionPoint(lines, root, end, rootLocal, local) + 1, text: `${indent}<${p}:${local}>${value}</${p}:${local}>` })
    }
  }
  const core: Edit[] = []
  set('CustomizationID', EN16931, core)
  const peppol: Edit[] = []
  set('CustomizationID', PEPPOL_CUSTOMIZATION, peppol)
  set('ProfileID', PEPPOL_PROCESS, peppol)
  const why = 'Change le format déclaré du document : à faire seulement s’il suit bien ce format.'
  return [
    ...(core.length ? [{ edits: core, label: 'Déclarer EN 16931', note: why }] : []),
    ...(peppol.length ? [{ edits: peppol, label: 'Déclarer Peppol BIS Billing 3.0', note: why }] : []),
  ]
}

/** Version UBL refusée (espaces, 2.0, 2.2) : version 2.1 prise en charge. */
function planVersion(lines: string[], e: ReportError): Plan | null {
  if (!/^(SYNTAX_VERSION_UNKNOWN|RULESET_INCOMPATIBLE|UNSUPPORTED_PROFILE)$/.test(e.regle) || !/version UBL/i.test(e.message)) return null
  const i = lines.findIndex((l) => /<(?:[\w.-]+:)?UBLVersionID[\s>]/.test(l))
  if (i < 0) return null
  const s = spotsOn(lines[i], i, 'UBLVersionID', null)[0]
  if (!s || s.value === '2.1') return null
  return { edits: [replaceSpot(lines, s, '2.1')], note: 'Version UBL 2.1, prise en charge par le service : à vérifier.' }
}

/** Caractère interdit en XML : retiré de la ligne indiquée. */
function planForbiddenChar(lines: string[], e: ReportError): Plan | null {
  if (e.regle !== 'IRR_XML_INVALID_CHAR') return null
  const at = (e.message.match(/ligne (\d+)/)?.[1] ?? e.ligne) as string | number | null
  const i = Number(at) - 1
  if (!(i >= 0 && i < lines.length)) return null
  // eslint-disable-next-line no-control-regex
  const after = lines[i].replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g, '')
  return after === lines[i] ? null : { edits: [{ kind: 'replace', line: i + 1, before: lines[i], after }], note: 'Caractère de contrôle invisible retiré.' }
}

/**
 * Ventilation de TVA sans article de la même catégorie (BR-S-01, BR-S-08…) : chaque article UBL sans catégorie reçoit
 * celle de l'unique ventilation du fichier (code, taux, régime), recopiée telle quelle. Proposition à vérifier.
 */
function planTaxCategory(lines: string[], e: ReportError): Plan | null {
  if (!/^BR-[A-Z]+-0?(1|8)$/.test(e.regle)) return null
  const text = lines.join('\n')
  const subtotals = [...text.matchAll(/<(?:[\w.-]+:)?TaxSubtotal[\s>][\s\S]*?<\/(?:[\w.-]+:)?TaxSubtotal>/g)]
  if (subtotals.length !== 1) return null
  const cat = subtotals[0][0].match(/<(?:[\w.-]+:)?TaxCategory[\s>][\s\S]*?<\/(?:[\w.-]+:)?TaxCategory>/)?.[0]
  const id = cat?.match(/<(?:[\w.-]+:)?ID(?:\s[^>]*)?>([^<]+)</)?.[1]
  const percent = cat?.match(/<(?:[\w.-]+:)?Percent>([^<]+)</)?.[1]
  const scheme = cat?.match(/<(?:[\w.-]+:)?TaxScheme>\s*<(?:[\w.-]+:)?ID>([^<]+)</)?.[1]
  if (!id || !scheme || !text.includes('<cac:') || !text.includes('<cbc:')) return null
  const snippet = `<cac:ClassifiedTaxCategory><cbc:ID>${id}</cbc:ID>${percent ? `<cbc:Percent>${percent}</cbc:Percent>` : ''}<cac:TaxScheme><cbc:ID>${scheme}</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory>`
  const edits: Edit[] = []
  for (let i = 0; i < lines.length; i++) {
    if (!/<cac:Item[\s>]/.test(lines[i])) continue
    const end = blockEnd(lines, i, 'Item')
    if (lines.slice(i, end + 1).some((l) => /ClassifiedTaxCategory/.test(l))) continue
    if (end === i) {
      const at = lines[i].lastIndexOf('</cac:Item>')
      if (at < 0) return null
      edits.push({ kind: 'replace', line: i + 1, before: lines[i], after: lines[i].slice(0, at) + snippet + lines[i].slice(at) })
    } else {
      edits.push({ kind: 'insert', after: end, text: `${indentOf(lines[end])}  ${snippet}` })
    }
    i = end
  }
  if (!edits.length) return null
  return { edits, note: `Reprend la catégorie de TVA de la ventilation du fichier (${id}${percent ? `, ${percent} %` : ''}) pour ${edits.length > 1 ? `les ${edits.length} articles` : 'l’article'} sans catégorie : à vérifier.` }
}

/** Toutes les solutions envisageables pour une erreur, de la plus sûre à la moins sûre. */
export function plansFor(lines: string[], e: ReportError): Plan[] {
  const text = lines.join('\n')
  const profile = planProfile(lines, e, text)
  if (profile.length) return profile
  const single =
    planVersion(lines, e) ??
    planForbiddenChar(lines, e) ??
    (e.niveau === 'SYNTAXIQUE XSD' ? planXsd(lines, e, text) : null) ??
    (() => {
      if (!e.balise_xml) return null
      // Valeur présente : corrigée (valeur attendue, écriture normalisée).
      const recue = e.valeur_recue
      if (recue !== null && recue !== undefined && !/«/.test(recue)) {
        const spot = locate(lines, e, (v) => same(v, recue)) ?? locateAttr(lines, e, recue)
        if (spot) {
          const nv = newValue(e, spot.value, text)
          if (nv && nv.value !== spot.value) return { edits: [replaceSpot(lines, spot, nv.value)], note: nv.note }
        }
      }
      return null
    })() ??
    planDuplicate(lines, e) ??
    (/^PEPPOL-EN16931-R005$|^BR-53$/.test(e.regle) ? planRemove(lines, e, 'Retire la devise de comptabilisation de la TVA, inutile ici : à vérifier.') : null) ??
    (e.regle === 'PEPPOL-EN16931-R008' ? planRemove(lines, e, 'Retire le code de motif vide (le motif en texte reste) : à vérifier.') : null) ??
    planTaxCategory(lines, e) ??
    (() => {
      if (!e.balise_xml || e.niveau !== 'REGLE METIER') return null
      const path = e.balise_xml.split('/').filter(Boolean)
      const last = path[path.length - 1]
      if (last.startsWith('@')) return null
      const local = localOf(last)
      // Balise présente mais vide (ou blanche) : valeur déduite, sinon préparée pour la saisie.
      const spot = locate(lines, e, blank)
      if (spot) {
        const filled = fillValue(e, local, text, text)
        if (filled) return { edits: [replaceSpot(lines, spot, filled.value)], note: filled.note }
        const edit = replaceSpot(lines, spot, '')
        return { edits: [edit], note: 'Saisissez la valeur entre les deux balises.', input: true }
      }
      // Balise absente de son bloc : ajoutée à sa place (planAbsent vérifie qu'elle n'y figure pas déjà).
      return planAbsent(lines, e, path, text)
    })()
  return single ? [single] : []
}

/**
 * Suggestions de l'éditeur. Chacune s'affiche sous la ligne signalée par le service (ou la racine du document pour une
 * erreur sans ligne) : aucune erreur n'est oubliée. Les erreurs qui découlent d'une autre, ou qui portent sur la même
 * ligne qu'une correction applicable, lui sont rattachées. Sans modification sûre, la suggestion garde la
 * recommandation du service, sans bouton.
 */
export function buildSuggestions(text: string, errors: ReportError[]): Suggestion[] {
  const lines = splitLines(text)
  const root = Math.max(0, rootLine(lines)) + 1
  const valid = (n: number | null) => (n && n >= 1 && n <= lines.length ? n : null)
  const amounts = resolvePlans(errors.map((e) => planFix(lines, e)))
  const keys: (string | null)[] = []
  const map = new Map<string, Suggestion>()
  const add = (s: Draft, e: ReportError) => {
    const found = map.get(s.key)
    if (found) found.errors.push(e)
    else map.set(s.key, { ...s, errors: [e] })
    return s.key
  }
  const editLine = (ed: Edit) => (ed.kind === 'insert' ? ed.after : ed.line)
  errors.forEach((e, i) => {
    const p = amounts[i]
    if ('fix' in p) {
      const edit: Edit = { kind: 'replace', line: p.fix.line, before: p.fix.before, after: p.fix.after }
      keys[i] = add({ key: JSON.stringify([edit]), anchor: valid(e.ligne) ?? p.fix.line, edits: [edit] }, e)
      return
    }
    if (p.reason === 'consequence') return void (keys[i] = null)
    const plans = p.reason === 'conflict' ? [] : plansFor(lines, e)
    const anchor = valid(e.ligne) ?? (plans[0]?.edits[0] ? Math.max(1, editLine(plans[0].edits[0])) : root)
    if (!plans.length) return void (keys[i] = add({ key: `a${anchor}|${e.regle}|${e.recommandation}`, anchor, edits: [] }, e))
    plans.forEach((plan, c) => {
      const k = add({ key: JSON.stringify(plan.edits), anchor, ...plan, ...(plans.length > 1 ? { choice: c } : {}) }, e)
      if (c === 0) keys[i] = k
    })
  })
  amounts.forEach((p, i) => {
    if (!('fix' in p) && p.reason === 'consequence') {
      const owner = keys[p.of]
      if (owner) map.get(owner)!.errors.push(errors[i])
    }
  })
  // Un conseil sans modification, sur la même ligne qu'une correction applicable, est rattaché à celle-ci.
  const all = [...map.values()]
  for (const s of all.filter((x) => !x.edits.length)) {
    const dependent = s.errors.every((e) => /ne peut pas être vérifié|ne peuvent pas être vérifiés/.test(e.message))
    const owner = dependent ? all.find((x) => x.edits.length && x.anchor === s.anchor && !x.choice) : undefined
    if (owner) {
      owner.errors.push(...s.errors)
      map.delete(s.key)
    }
  }
  return [...map.values()].sort((a, b) => a.anchor - b.anchor || (a.choice ?? 0) - (b.choice ?? 0))
}

/**
 * Applique une solution à des lignes identifiées (identifiant = numéro d'origine) : remplacements et retraits vérifiés
 * contre le texte attendu, ajouts dans l'ordre après leur ligne d'origine. `null` si le fichier a changé entre-temps.
 */
export function applyPlan<L extends { id: number; text: string }>(lines: L[], edits: Edit[], newId: () => number, make: (id: number, text: string) => L) {
  const textOf = (id: number) => lines.find((l) => l.id === id)?.text
  if (edits.some((ed) => ed.kind !== 'insert' && textOf(ed.line) !== ed.before)) return null
  let next = [...lines]
  let caret: { id: number; pos: number } | null = null
  const lastInserted = new Map<number, number>()
  for (const ed of edits) {
    if (ed.kind === 'replace') {
      next = next.map((l) => (l.id === ed.line ? make(l.id, ed.after) : l))
      caret ??= { id: ed.line, pos: ed.after.length }
    } else if (ed.kind === 'delete') {
      next = next.filter((l) => l.id !== ed.line)
    } else {
      const anchor = lastInserted.get(ed.after) ?? ed.after
      const i = next.findIndex((l) => l.id === anchor)
      if (i < 0) continue
      const id = newId()
      next = [...next.slice(0, i + 1), make(id, ed.text), ...next.slice(i + 1)]
      lastInserted.set(ed.after, id)
      if (ed.caret !== undefined && (!caret || caret.pos === undefined)) caret = { id, pos: ed.caret }
    }
  }
  return { lines: next, caret }
}
