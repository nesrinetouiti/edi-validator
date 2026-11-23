/**
 * Scénarios de démonstration. Chaque scénario reproduit la forme exacte d'un rapport réel du service, relevée
 * sur les échantillons de tests/manual_validation (messages, recommandations, chemins, portée de validation).
 * Numéros de facture, dates et montants sont synthétiques.
 */
import type { CanonicalReport, CorrectionProposal, ProfileId, ReportError, ValidationScope } from '@/api/contracts'
import { aiAvailable, aiUnavailable } from './analysis'

export interface Capabilities {
  xsdAdvanced: boolean
  corrections: boolean
  correctionsApply: boolean
  correctionsBulk: boolean
  ai: boolean
  aiExplanations: boolean
}

export interface ScenarioMeta {
  key: string
  file: string
  label: string
  hint: string
  target: ProfileId | null
}

export const SCENARIOS: ScenarioMeta[] = [
  { key: 'peppol-conforme-revue', file: 'facture_peppol_montants_eleves.xml', label: 'Facture Peppol conforme, montants atypiques', hint: 'Conforme sur le périmètre contrôlé ; analyse : à examiner', target: null },
  { key: 'en16931-non-conforme', file: 'facture_en16931_ventilation_tva.xml', label: 'Facture EN 16931 avec ventilation de TVA incomplète', hint: '4 violations de règles métier', target: null },
  { key: 'structure-ordre', file: 'facture_en16931_ordre_totaux.xml', label: 'Facture EN 16931, totaux dans le désordre', hint: 'Structure XSD en échec ; une correction sûre proposée', target: null },
  { key: 'structure-multiple', file: 'facture_en16931_structure_multiple.xml', label: 'Facture EN 16931, trois problèmes de structure', hint: 'Correction sûre, suppression à confirmer, ajout manuel', target: null },
  { key: 'cii-conforme', file: 'facture_cii_d16b_reference.xml', label: 'Facture CII D16B conforme', hint: 'Sélection CII par compatibilité de structure', target: null },
  { key: 'aife-conforme', file: 'facture_chorus_pro_base.xml', label: 'Facture AIFE BASE (Chorus Pro)', hint: 'Profil à choisir explicitement', target: 'AIFE_BASE_UBL_INVOICE' },
  { key: 'peppol-avoir-priorite', file: 'avoir_peppol_type_hors_liste.xml', label: 'Avoir Peppol, code de type hors liste', hint: 'Non conforme ; analyse : priorité haute', target: null },
  { key: 'avoir-en16931-conforme', file: 'avoir_en16931_multi_taux.xml', label: 'Avoir EN 16931 multi-taux conforme', hint: 'Conforme sur le périmètre contrôlé', target: null },
  { key: 'profil-inconnu', file: 'facture_marqueur_inconnu.xml', label: 'Profil de facturation non reconnu', hint: 'Non évalué : ni structure ni règles vérifiées', target: null },
  { key: 'ubl-2-0', file: 'facture_ubl_2_0.xml', label: 'Facture déclarant UBL 2.0', hint: 'Structure correcte, règles métier non évaluées', target: null },
]

export const scenarioMeta = (key: string) => SCENARIOS.find((s) => s.key === key) ?? SCENARIOS[0]

const PROFILE_INFO: Record<ProfileId, { docType: string; xsd: string; format: string; syntax: string; version: string; rulesets: string[]; referentiel: string; level: CanonicalReport['max_validation_level'] }> = {
  AIFE_BASE_UBL_INVOICE: { docType: 'Invoice', xsd: 'UBL-Invoice-2.1.xsd', format: 'UBL 2.1', syntax: 'UBL', version: 'UBL_2_1', rulesets: ['AIFE_BASE_INVOICE_V3_19'], referentiel: 'AIFE BASE', level: 'FULL_PIPELINE' },
  EN16931_CORE_UBL_INVOICE: { docType: 'Invoice', xsd: 'UBL-Invoice-2.1.xsd', format: 'UBL 2.1', syntax: 'UBL', version: 'UBL_2_1', rulesets: ['EN16931_CORE_INVOICE'], referentiel: 'EN 16931', level: 'SEMANTIC_RULES' },
  EN16931_CORE_UBL_CREDITNOTE: { docType: 'CreditNote', xsd: 'UBL-CreditNote-2.1.xsd', format: 'UBL 2.1', syntax: 'UBL', version: 'UBL_2_1', rulesets: ['EN16931_CORE_CREDITNOTE'], referentiel: 'EN 16931', level: 'SEMANTIC_RULES' },
  PEPPOL_BIS_UBL_INVOICE: { docType: 'Invoice', xsd: 'UBL-Invoice-2.1.xsd', format: 'UBL 2.1', syntax: 'UBL', version: 'UBL_2_1', rulesets: ['EN16931_CORE_INVOICE', 'PEPPOL_BIS_INVOICE'], referentiel: 'Peppol BIS Billing 3.0', level: 'SEMANTIC_RULES' },
  PEPPOL_BIS_UBL_CREDITNOTE: { docType: 'CreditNote', xsd: 'UBL-CreditNote-2.1.xsd', format: 'UBL 2.1', syntax: 'UBL', version: 'UBL_2_1', rulesets: ['EN16931_CORE_CREDITNOTE', 'PEPPOL_BIS_CREDITNOTE'], referentiel: 'Peppol BIS Billing 3.0', level: 'SEMANTIC_RULES' },
  CII_D16B_INVOICE: { docType: 'Invoice', xsd: 'CrossIndustryInvoice_100pD16B.xsd', format: 'CII D16B', syntax: 'CII', version: 'CII_D16B', rulesets: ['EN16931_CORE_CII_INVOICE'], referentiel: 'EN 16931 (CII D16B)', level: 'SEMANTIC_RULES' },
}

function base(profile: ProfileId, factureId: string, date: string): CanonicalReport {
  const p = PROFILE_INFO[profile]
  return {
    facture_id: factureId,
    date_validation: date,
    document_type: p.docType,
    format_detecte: p.format,
    xsd_used: p.xsd,
    profil: profile,
    statut: 'ACCEPTEE',
    code_statut: 250,
    nb_erreurs: 0,
    erreurs: [],
    sources_validation: { xsd: p.xsd, regles_metier: `Rulesets exécutés : ${p.rulesets.join(', ')}` },
    container_format: 'XML',
    syntax: p.syntax,
    syntax_version: p.version,
    profile_id: profile,
    profile_status: 'PARTIALLY_SUPPORTED',
    max_validation_level: p.level,
    validation_level: p.level,
    xsd_status: 'PASSED',
    ruleset_used: p.rulesets,
    processing_status: 'COMPLETED',
    compliance_status: 'COMPLIANT',
    corrections_proposees: [],
    corrections_appliquees: [],
    xml_corrige_disponible: false,
  }
}

function scope(referentiel: string, called: number, evaluated: number, violations: number, notEvaluated: string[], mentionOverride?: string): ValidationScope {
  const mention =
    mentionOverride ??
    (violations
      ? `${violations} violation(s) détectée(s) sur les ${evaluated} règle(s) évaluée(s) du périmètre actuellement pris en charge. Ce périmètre est partiel : l'absence d'autre anomalie au regard de ${referentiel} n'est pas établie.`
      : `Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (${evaluated} règle(s) évaluée(s)). La conformité complète à ${referentiel} n'a pas été établie.`)
  return {
    couverture: 'PARTIELLE',
    referentiel,
    mention,
    regles_appelees: called,
    regles_applicables: evaluated,
    regles_evaluees: evaluated,
    regles_non_evaluees: called - evaluated,
    regles_en_violation: violations,
    violations,
    detail_non_evaluees: notEvaluated.map((regle) => ({ regle, statut: 'NON_APPLICABLE', motif: 'CONTEXTE_ABSENT', explication: "l'élément concerné par la règle est absent du document" })),
  }
}

const reject = (r: CanonicalReport, errors: ReportError[]) => {
  r.statut = 'REJETEE'
  r.code_statut = 251
  r.erreurs = errors
  r.nb_erreurs = errors.length
  return r
}

/** Retire les enrichissements de la validation XSD avancée lorsque la capacité est désactivée. */
function plainXsd(e: ReportError): ReportError {
  const rest: ReportError = { ...e }
  for (const k of ['categorie_xsd', 'zone_metier', 'confiance_recommandation', 'extrait_xml', 'chemins_concernes', 'details'] as const) delete rest[k]
  return rest
}

const SNIPPET_NOTE = 'Extrait indicatif, à adapter selon les données réelles de la facture.'

function xsdError(o: { chemin: string; message: string; recommandation: string; categorie: string; zone: string; confiance: 'haute' | 'moyenne' | 'faible'; extrait: string; trouvee: string | null; attendue: string | null; ligne?: number | null }): ReportError {
  return {
    niveau: 'SYNTAXIQUE XSD',
    code: 'IRR_SYNTAX',
    regle: 'IRR_SYNTAX',
    chemin: o.chemin,
    ligne: o.ligne ?? null,
    colonne: null,
    occurrences: 1,
    message: o.message,
    recommandation: o.recommandation,
    categorie_xsd: o.categorie,
    zone_metier: o.zone,
    confiance_recommandation: o.confiance,
    extrait_xml: `<!-- ${SNIPPET_NOTE} -->\n${o.extrait}`,
    chemins_concernes: [o.chemin],
    details: [{ chemin: o.chemin, ligne: o.ligne ?? null, colonne: null, message_detail: o.message, balise_trouvee: o.trouvee, balise_attendue: o.attendue, categorie_xsd: o.categorie, zone_metier: o.zone, confiance_recommandation: o.confiance }],
  }
}

const ORDER_ERROR = xsdError({
  chemin: '/Invoice/cac:LegalMonetaryTotal',
  ligne: 74,
  message: "Une balise n'est pas à sa place dans la structure. Balise trouvée : cbc:TaxExclusiveAmount. Balise attendue à cet endroit : cbc:LineExtensionAmount. Bloc concerné : Totaux de la facture. Chemin : /Invoice/cac:LegalMonetaryTotal.",
  recommandation: 'Replacer cbc:LineExtensionAmount avant cbc:TaxExclusiveAmount, dans l’ordre imposé par le schéma.',
  categorie: 'XSD_WRONG_ORDER',
  zone: 'Totaux de la facture',
  confiance: 'haute',
  trouvee: 'cbc:TaxExclusiveAmount',
  attendue: 'cbc:LineExtensionAmount',
  extrait: '<cac:LegalMonetaryTotal>\n  <cbc:LineExtensionAmount currencyID="EUR">1240.00</cbc:LineExtensionAmount>\n  <cbc:TaxExclusiveAmount currencyID="EUR">1240.00</cbc:TaxExclusiveAmount>\n  <cbc:TaxInclusiveAmount currencyID="EUR">1488.00</cbc:TaxInclusiveAmount>\n  <cbc:PayableAmount currencyID="EUR">1488.00</cbc:PayableAmount>\n</cac:LegalMonetaryTotal>',
})

const MISSING_ERROR = xsdError({
  chemin: '/Invoice/cac:LegalMonetaryTotal',
  ligne: 74,
  message: 'Une balise obligatoire est absente ou mal positionnée. Balise attendue : cbc:PayableAmount. Bloc concerné : Totaux de la facture. Chemin : /Invoice/cac:LegalMonetaryTotal.',
  recommandation: 'Ajouter ou repositionner cbc:PayableAmount à l’emplacement attendu dans la structure XML.',
  categorie: 'XSD_MISSING_REQUIRED_TAG',
  zone: 'Totaux de la facture',
  confiance: 'haute',
  trouvee: null,
  attendue: 'cbc:PayableAmount',
  extrait: '<cac:LegalMonetaryTotal>\n  <!-- éléments précédents selon le schéma : cbc:LineExtensionAmount, cbc:TaxExclusiveAmount, cbc:TaxInclusiveAmount, cbc:AllowanceTotalAmount, cbc:ChargeTotalAmount, cbc:PrepaidAmount, cbc:PayableRoundingAmount -->\n  <cbc:PayableAmount currencyID="À compléter">À compléter</cbc:PayableAmount>\n</cac:LegalMonetaryTotal>',
})

const UNEXPECTED_ERROR = xsdError({
  chemin: '/Invoice/cac:AccountingSupplierParty/cac:Party',
  ligne: 31,
  message: "Une balise inattendue est présente. Balise trouvée : cbc:Commentaire. Bloc concerné : Vendeur. Chemin : /Invoice/cac:AccountingSupplierParty/cac:Party.",
  recommandation: 'Supprimer cbc:Commentaire, qui n’est pas prévue par le schéma à cet emplacement, ou la remplacer par la balise prévue.',
  categorie: 'XSD_UNEXPECTED_TAG',
  zone: 'Vendeur',
  confiance: 'moyenne',
  trouvee: 'cbc:Commentaire',
  attendue: null,
  extrait: '<cac:Party>\n  <cac:PartyName>\n    <cbc:Name>Atelier Delorme SARL</cbc:Name>\n  </cac:PartyName>\n  <!-- cbc:Commentaire retirée : non prévue par le schéma -->\n</cac:Party>',
})

function proposal(o: Partial<CorrectionProposal> & Pick<CorrectionProposal, 'id' | 'type' | 'confiance' | 'message' | 'chemin' | 'destructive' | 'auto_applicable'>): CorrectionProposal {
  return {
    profile_id: 'EN16931_CORE_UBL_INVOICE',
    document_type: 'Invoice',
    syntax: 'UBL',
    xsd_used: 'UBL-Invoice-2.1.xsd',
    ruleset_used: [],
    balise_trouvee: null,
    balise_attendue: null,
    extrait_xml: null,
    note: SNIPPET_NOTE,
    ...o,
  }
}

const P_MOVE = proposal({
  id: 'corr-071397a2c033a897',
  type: 'MOVE_TAG',
  confiance: 'haute',
  message: "Dans cac:LegalMonetaryTotal, cbc:LineExtensionAmount doit précéder cbc:TaxExclusiveAmount : l'ordre des éléments peut être rétabli sans modifier aucune valeur.",
  chemin: '/Invoice/cac:LegalMonetaryTotal',
  balise_trouvee: 'cbc:TaxExclusiveAmount, cbc:LineExtensionAmount, cbc:TaxInclusiveAmount, cbc:PayableAmount',
  balise_attendue: 'cbc:LineExtensionAmount, cbc:TaxExclusiveAmount, cbc:TaxInclusiveAmount, cbc:PayableAmount',
  extrait_xml: ORDER_ERROR.extrait_xml ?? null,
  destructive: false,
  auto_applicable: true,
})
const P_REMOVE = proposal({
  id: 'corr-4d1e9b77c02a5f13',
  type: 'REMOVE_TAG',
  confiance: 'moyenne',
  message: "La balise cbc:Commentaire n'est pas prévue par le schéma dans cac:Party : elle peut être supprimée, ce qui retire son contenu du document.",
  chemin: '/Invoice/cac:AccountingSupplierParty/cac:Party',
  balise_trouvee: 'cbc:Commentaire',
  extrait_xml: UNEXPECTED_ERROR.extrait_xml ?? null,
  destructive: true,
  auto_applicable: true,
})
const P_ADD = proposal({
  id: 'corr-b2b4c2c0887a70ef',
  type: 'ADD_TAG',
  confiance: 'moyenne',
  message: 'La balise obligatoire cbc:PayableAmount est absente de cac:LegalMonetaryTotal : elle doit être ajoutée avec une valeur réelle, qui ne peut pas être déduite automatiquement.',
  chemin: '/Invoice/cac:LegalMonetaryTotal/cbc:PayableAmount',
  balise_attendue: 'cbc:PayableAmount',
  extrait_xml: MISSING_ERROR.extrait_xml ?? null,
  destructive: false,
  auto_applicable: false,
})

export interface BuildOptions {
  factureId: string
  date: string
  caps: Capabilities
}

export function buildReport(key: string, o: BuildOptions): CanonicalReport {
  const { caps } = o
  let r: CanonicalReport
  switch (key) {
    case 'peppol-conforme-revue': {
      r = base('PEPPOL_BIS_UBL_INVOICE', o.factureId, o.date)
      r.portee_validation = scope('Peppol BIS Billing 3.0', 78, 60, 0, ['BR-32', 'BR-33', 'BR-37', 'BR-38', 'BR-50', 'PEPPOL-EN16931-R005', 'PEPPOL-EN16931-R040', 'PEPPOL-EN16931-R041', 'PEPPOL-EN16931-R042', 'PEPPOL-EN16931-R043', 'PEPPOL-EN16931-R130', 'PEPPOL-EN16931-R008', 'PEPPOL-EN16931-CL002', 'PEPPOL-EN16931-CL003', 'PEPPOL-EN16931-CL006', 'PEPPOL-EN16931-CL001', 'BR-CL-16', 'BR-CL-22'])
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 5088529.39, total_tva: 1017705.88, taux_tva: 20, nb_ventilations_tva: 1, nb_lignes: 4 },
          1.0,
          { total_tva: 0.4927, total_ht: 0.4601, ecart_tva_ventilations_ht: -0.0065, ratio_tva_ht: -0.0039, taux_tva: -0.0037, nb_lignes: -0.0034, nb_ventilations_tva: 0.0014 },
          { violations: false, compliance: 'COMPLIANT', profile: 'PEPPOL_BIS_UBL_INVOICE', docType: 'Invoice' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'en16931-non-conforme': {
      r = reject(base('EN16931_CORE_UBL_INVOICE', o.factureId, o.date), [
        { niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'BR-45', champ_bt: 'BT-116', nom_champ: 'Base imposable de la ventilation de TVA', balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount', valeur_recue: null, ligne: 68, colonne: null, message: 'La base imposable est absente de la ventilation de TVA n° 1.', recommandation: 'Ajoutez la base imposable de cette ventilation de TVA, puis relancez la validation.' },
        { niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'BR-CO-17', champ_bt: 'BT-117', nom_champ: 'Montant de TVA de la ventilation', balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount', valeur_recue: '40.00', ligne: 68, colonne: null, message: 'Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente.', recommandation: 'Complétez cette ventilation de TVA, puis relancez la validation.' },
        { niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'BR-S-08', champ_bt: 'BT-116', nom_champ: 'Base imposable de la ventilation de TVA', balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxableAmount', valeur_recue: null, ligne: 68, colonne: null, message: 'La base imposable de la ventilation n° 1 ne peut pas être vérifiée : elle est absente.', recommandation: 'Complétez cette ventilation de TVA, puis relancez la validation.' },
        { niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'BR-S-09', champ_bt: 'BT-117', nom_champ: 'Montant de TVA de la ventilation', balise_xml: '/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal/cbc:TaxAmount', valeur_recue: '40.00', ligne: 68, colonne: null, message: 'Le montant de TVA de la ventilation n° 1 ne peut pas être vérifié : la base imposable est absente.', recommandation: 'Complétez cette ventilation de TVA, puis relancez la validation.' },
      ])
      r.compliance_status = 'NON_COMPLIANT'
      r.portee_validation = scope('EN 16931', 38, 33, 4, ['BR-32', 'BR-33', 'BR-37', 'BR-38', 'BR-50'])
      if (caps.ai) r.analyse_ia = aiUnavailable('FEATURES_UNAVAILABLE:RATE_BREAKDOWN_INCOMPLETE', { violations: true, compliance: 'NON_COMPLIANT' })
      break
    }
    case 'structure-ordre':
    case 'structure-multiple': {
      const multiple = key === 'structure-multiple'
      const errs = multiple ? [UNEXPECTED_ERROR, ORDER_ERROR, MISSING_ERROR] : [ORDER_ERROR]
      r = reject(base('EN16931_CORE_UBL_INVOICE', o.factureId, o.date), caps.xsdAdvanced ? errs : errs.map(plainXsd))
      r.compliance_status = 'NON_COMPLIANT'
      r.validation_level = 'XSD_ONLY'
      r.xsd_status = 'FAILED'
      r.ruleset_used = []
      r.sources_validation = { xsd: 'UBL-Invoice-2.1.xsd' }
      r.portee_validation = scope('EN 16931', 0, 0, 0, [], "Le contrôle de structure (XSD) a échoué : aucune règle métier n'a été évaluée. La conformité à EN 16931 n'a pas été établie.")
      r.original_sha256 = multiple ? '5c1d7a0e93b24f61aa0d8f2c7e6b4a19d3f05c8e2b71a6409e8d5c3f1b2a7e60' : '92d0744f05a2cbb917f99e7720a3dec2ed58dbed6e111ded63d69c49c673add9'
      if (caps.corrections) r.corrections_proposees = multiple ? [P_REMOVE, P_MOVE, P_ADD] : [P_MOVE]
      if (caps.ai) r.analyse_ia = aiUnavailable('FEATURES_UNAVAILABLE:XSD_NOT_PASSED', { violations: false, compliance: 'NON_COMPLIANT' })
      break
    }
    case 'structure-ordre-corrige': {
      r = base('EN16931_CORE_UBL_INVOICE', o.factureId, o.date)
      r.portee_validation = scope('EN 16931', 38, 37, 0, ['BR-50'])
      r.corrections_appliquees = [
        { id: P_MOVE.id, type: 'MOVE_TAG', confiance: 'haute', date_correction: o.date, balise_cible: '/Invoice/cac:LegalMonetaryTotal', from: P_MOVE.balise_trouvee ?? '', to: P_MOVE.balise_attendue ?? '', source_sha256: '92d0744f05a2cbb917f99e7720a3dec2ed58dbed6e111ded63d69c49c673add9', output_sha256: '2a8b176445bf4eb88387688276195a81309217209b60fb3557b0c11e80f8268f', revalidation_status: 'REVALIDATED' },
      ]
      r.xml_corrige_disponible = true
      r.correction_run_id = 'run-9fa96af06b2d40f79b77'
      r.original_sha256 = '92d0744f05a2cbb917f99e7720a3dec2ed58dbed6e111ded63d69c49c673add9'
      r.corrected_sha256 = '2a8b176445bf4eb88387688276195a81309217209b60fb3557b0c11e80f8268f'
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 1240, total_tva: 248, taux_tva: 20, nb_ventilations_tva: 1, nb_lignes: 3 },
          0.021,
          { total_ht: 0.31, total_tva: 0.29, ratio_tva_ht: 0.14, taux_tva: 0.1, nb_lignes: 0.09, nb_ventilations_tva: 0.05, ecart_tva_ventilations_ht: 0.02 },
          { violations: false, compliance: 'COMPLIANT', profile: 'EN16931_CORE_UBL_INVOICE', docType: 'Invoice' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'cii-conforme': {
      r = base('CII_D16B_INVOICE', o.factureId, o.date)
      r.portee_validation = scope('EN 16931 (CII D16B)', 74, 74, 0, [], "Ce document se réclame de la norme EN 16931 et sa structure est compatible avec le format CII D16B ; il a été contrôlé selon ce format. Contrôles réalisés avec succès sur le périmètre actuellement pris en charge (74 règle(s) évaluée(s)). La conformité complète à EN 16931 (CII D16B) n'a pas été établie. La version du format CII utilisée par l'émetteur ne peut pas être établie à partir du document.")
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 6420, total_tva: 1094.4, taux_tva: 20, nb_ventilations_tva: 2, nb_lignes: 5 },
          0.034,
          { total_ht: 0.22, total_tva: 0.24, ratio_tva_ht: 0.19, taux_tva: 0.08, nb_lignes: 0.12, nb_ventilations_tva: 0.11, ecart_tva_ventilations_ht: 0.04 },
          { violations: false, compliance: 'COMPLIANT', profile: 'CII_D16B_INVOICE', docType: 'Invoice' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'aife-conforme': {
      r = base('AIFE_BASE_UBL_INVOICE', o.factureId, o.date)
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 3150, total_tva: 630, taux_tva: 20, nb_ventilations_tva: 1, nb_lignes: 0 },
          0.087,
          { nb_lignes: 0.46, total_ht: -0.12, total_tva: -0.1, ratio_tva_ht: -0.06, taux_tva: -0.04, nb_ventilations_tva: -0.03, ecart_tva_ventilations_ht: -0.02 },
          { violations: false, compliance: 'COMPLIANT', profile: 'AIFE_BASE_UBL_INVOICE', docType: 'Invoice' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'peppol-avoir-priorite': {
      r = reject(base('PEPPOL_BIS_UBL_CREDITNOTE', o.factureId, o.date), [
        { niveau: 'REGLE METIER', code: 'REJ_SEMAN', regle: 'PEPPOL-EN16931-CL001', champ_bt: 'BT-3', nom_champ: "Code de type de l'avoir", balise_xml: '/ubl:CreditNote/cbc:CreditNoteTypeCode', valeur_recue: '384', ligne: 9, colonne: null, message: "Le code de type de l'avoir (384) ne fait pas partie de la liste autorisée par Peppol BIS Billing pour un avoir.", recommandation: "Indiquez un code de type d'avoir autorisé (par exemple 381), puis relancez la validation." },
      ])
      r.compliance_status = 'NON_COMPLIANT'
      r.portee_validation = scope('Peppol BIS Billing 3.0', 57, 47, 1, ['BR-32', 'BR-33', 'BR-37', 'BR-38', 'BR-50', 'PEPPOL-EN16931-R040', 'PEPPOL-EN16931-R041', 'PEPPOL-EN16931-R042', 'PEPPOL-EN16931-R043', 'BR-CL-16'])
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 48210, total_tva: 2410.5, taux_tva: 5, nb_ventilations_tva: 1, nb_lignes: 14 },
          0.712,
          { nb_lignes: 0.31, taux_tva: 0.27, total_ht: 0.21, ratio_tva_ht: 0.13, total_tva: 0.05, nb_ventilations_tva: 0.02, ecart_tva_ventilations_ht: 0.01 },
          { violations: true, compliance: 'NON_COMPLIANT', profile: 'PEPPOL_BIS_UBL_CREDITNOTE', docType: 'CreditNote' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'avoir-en16931-conforme': {
      r = base('EN16931_CORE_UBL_CREDITNOTE', o.factureId, o.date)
      r.portee_validation = scope('EN 16931', 30, 28, 0, ['BR-32', 'BR-33'])
      if (caps.ai)
        r.analyse_ia = aiAvailable(
          { total_ht: 880, total_tva: 142.6, taux_tva: 20, nb_ventilations_tva: 2, nb_lignes: 3 },
          0.046,
          { total_ht: 0.21, total_tva: 0.18, ratio_tva_ht: 0.25, taux_tva: 0.06, nb_lignes: 0.1, nb_ventilations_tva: 0.16, ecart_tva_ventilations_ht: 0.04 },
          { violations: false, compliance: 'COMPLIANT', profile: 'EN16931_CORE_UBL_CREDITNOTE', docType: 'CreditNote' },
          { shap: caps.aiExplanations },
        )
      break
    }
    case 'profil-inconnu': {
      r = reject(base('PEPPOL_BIS_UBL_INVOICE', 'INCONNU', o.date), [
        { niveau: 'CONTROLE ENTREE', code: 'UNKNOWN_PROFILE', regle: 'UNKNOWN_PROFILE', ligne: null, colonne: null, message: "Le profil de facturation de ce document n'a pas pu être reconnu. Le document n'a donc pas été contrôlé : ni sa structure ni ses règles métier n'ont été vérifiées.", recommandation: 'Vérifiez que le document indique le profil de facturation attendu et que ce profil correspond au type de document transmis (facture ou avoir), puis relancez la validation.' },
      ])
      Object.assign(r, { document_type: 'INCONNU', xsd_used: null, profil: 'INCONNU', sources_validation: {}, syntax_version: 'UNKNOWN', profile_id: null, profile_status: null, max_validation_level: null, validation_level: 'DETECTION_ONLY', xsd_status: 'NOT_RUN', ruleset_used: [], processing_status: 'UNKNOWN_PROFILE', compliance_status: 'NOT_EVALUATED' })
      if (caps.ai) r.analyse_ia = aiUnavailable('FEATURES_UNAVAILABLE:XSD_NOT_PASSED', { violations: false, compliance: 'NOT_EVALUATED' })
      break
    }
    case 'ubl-2-0': {
      r = reject(base('EN16931_CORE_UBL_INVOICE', o.factureId, o.date), [
        { niveau: 'CONTROLE ENTREE', code: 'RULESET_INCOMPATIBLE', regle: 'RULESET_INCOMPATIBLE', ligne: null, colonne: null, message: "La structure du document est correcte, mais ses règles métier n'ont pas été contrôlées : le document indique la version UBL 2.0, alors que ces contrôles portent sur la version 2.1. Sa conformité n'a donc pas été évaluée.", recommandation: 'Pour obtenir le contrôle des règles métier, vérifiez le profil et la version indiqués dans le document (la version 2.1 est attendue, ou aucune mention de version), puis relancez la validation.' },
      ])
      Object.assign(r, { profil: 'UNSUPPORTED', validation_level: 'PARSED', ruleset_used: [], processing_status: 'UNSUPPORTED_PROFILE', compliance_status: 'NOT_EVALUATED', sources_validation: { xsd: 'UBL-Invoice-2.1.xsd' } })
      r.portee_validation = scope('EN 16931', 0, 0, 0, [], "Aucune règle métier n'a été évaluée pour ce document. La conformité à EN 16931 n'a pas été établie.")
      if (caps.ai) r.analyse_ia = aiUnavailable('FEATURES_UNAVAILABLE:PIPELINE_NOT_COMPLETED', { violations: false, compliance: 'NOT_EVALUATED' })
      break
    }
    default:
      return buildReport('peppol-conforme-revue', o)
  }
  return r
}

/** Rapport de revalidation après application de corrections (le serveur revalide intégralement le candidat). */
export function revalidatedReport(sourceKey: string, applied: string[], o: BuildOptions, parent: CanonicalReport): CanonicalReport {
  if (sourceKey === 'structure-ordre' && applied.includes(P_MOVE.id)) return buildReport('structure-ordre-corrige', o)
  // structure multiple : les erreurs non corrigées subsistent ; l'ajout manuel ne peut jamais être appliqué
  const remaining: ReportError[] = []
  if (!applied.includes(P_REMOVE.id)) remaining.push(UNEXPECTED_ERROR)
  if (!applied.includes(P_MOVE.id)) remaining.push(ORDER_ERROR)
  remaining.push(MISSING_ERROR)
  const r = buildReport('structure-multiple', o)
  r.erreurs = o.caps.xsdAdvanced ? remaining : remaining.map(plainXsd)
  r.nb_erreurs = remaining.length
  r.corrections_proposees = o.caps.corrections ? [P_ADD, ...(remaining.includes(UNEXPECTED_ERROR) ? [P_REMOVE] : []), ...(remaining.includes(ORDER_ERROR) ? [P_MOVE] : [])] : []
  r.original_sha256 = parent.original_sha256
  r.corrected_sha256 = 'e37a01c95b2d6f48a1c0e9d7b3f25a86c4d1e0b9a7f36c2d58e1b04a9c7d3f12'
  r.xml_corrige_disponible = true
  r.corrections_appliquees = applied.map((id) => {
    const p = [P_MOVE, P_REMOVE].find((x) => x.id === id)!
    return { id, type: p.type, confiance: p.confiance, date_correction: o.date, balise_cible: p.chemin, from: p.balise_trouvee ?? '', to: p.type === 'REMOVE_TAG' ? '(supprimée)' : (p.balise_attendue ?? ''), source_sha256: parent.original_sha256 ?? '', output_sha256: r.corrected_sha256 ?? '', revalidation_status: 'REVALIDATED' }
  })
  return r
}

export const PROPOSALS = { P_MOVE, P_REMOVE, P_ADD }
