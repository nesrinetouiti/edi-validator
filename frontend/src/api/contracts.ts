/**
 * Contrats de données de l'API EDI Validator (FastAPI, R30 + durcissement sécurité, base 4177c593).
 * Relevés sur `api/schemas.py` et sur des rapports réels produits par le service (tests/manual_validation).
 * Les champs marqués « hors contrat » n'existent pas dans l'API : ils ne servent qu'au prototype et sont
 * signalés à l'écran. Aucun calcul de conformité n'est fait côté interface.
 */

export type ProfileId =
  | 'AIFE_BASE_UBL_INVOICE'
  | 'EN16931_CORE_UBL_INVOICE'
  | 'EN16931_CORE_UBL_CREDITNOTE'
  | 'PEPPOL_BIS_UBL_INVOICE'
  | 'PEPPOL_BIS_UBL_CREDITNOTE'
  | 'CII_D16B_INVOICE'

export type ComplianceStatus = 'COMPLIANT' | 'NON_COMPLIANT' | 'NOT_EVALUATED'
export type ProcessingStatus = 'COMPLETED' | 'INPUT_REJECTED' | 'UNKNOWN_PROFILE' | 'UNSUPPORTED_PROFILE' | 'TECHNICAL_FAILURE'
export type ValidationLevel = 'NOT_STARTED' | 'DETECTION_ONLY' | 'XSD_ONLY' | 'PARSED' | 'SEMANTIC_RULES' | 'FULL_PIPELINE'
export type XsdStatus = 'NOT_RUN' | 'PASSED' | 'FAILED'
export type ProfileStatus = 'PLANNED' | 'PARTIALLY_SUPPORTED' | 'SUPPORTED'
export type Severity = 'HIGH' | 'MEDIUM' | 'REVIEW' | 'LOW'
export type Confidence = 'haute' | 'moyenne' | 'faible'

export interface XsdDetail {
  chemin: string | null
  ligne: number | null
  colonne: number | null
  message_detail: string
  balise_trouvee: string | null
  balise_attendue: string | null
  categorie_xsd: string
  zone_metier: string | null
  confiance_recommandation?: Confidence
}

/** Élément de `erreurs` : erreur XSD (enrichie par la validation avancée), règle métier ou contrôle d'entrée. */
export interface ReportError {
  niveau: 'SYNTAXIQUE XSD' | 'REGLE METIER' | 'CONTROLE ENTREE' | string
  code: string
  regle: string
  message: string
  recommandation: string
  ligne: number | null
  colonne: number | null
  // règle métier
  champ_bt?: string | null
  nom_champ?: string | null
  balise_xml?: string | null
  valeur_recue?: string | null
  // XSD
  chemin?: string | null
  occurrences?: number
  // validation XSD avancée (présents seulement si la capacité est active)
  categorie_xsd?: string
  zone_metier?: string | null
  confiance_recommandation?: Confidence
  extrait_xml?: string | null
  chemins_concernes?: string[]
  details?: XsdDetail[]
}

export interface NotEvaluatedRule {
  regle: string
  statut: 'NON_APPLICABLE' | string
  motif: string
  explication: string
}

export interface ValidationScope {
  couverture: 'PARTIELLE' | string
  referentiel: string
  mention: string
  regles_appelees: number
  regles_applicables: number
  regles_evaluees: number
  regles_non_evaluees: number
  regles_en_violation: number
  violations: number
  detail_non_evaluees: NotEvaluatedRule[]
}

export type CorrectionType = 'MOVE_TAG' | 'ADD_TAG' | 'REMOVE_TAG' | 'REORDER_BLOCK' | 'ROOT_STRUCTURE_HINT' | 'FALLBACK_MANUAL_REVIEW'

export interface CorrectionProposal {
  id: string
  type: CorrectionType
  profile_id: ProfileId
  document_type: string
  syntax: string
  xsd_used: string | null
  ruleset_used: string[]
  confiance: Confidence
  message: string
  chemin: string
  balise_trouvee: string | null
  balise_attendue: string | null
  extrait_xml: string | null
  note: string | null
  destructive: boolean
  auto_applicable: boolean
}

export interface AppliedCorrection {
  id: string
  type: CorrectionType
  confiance: Confidence
  date_correction: string
  balise_cible: string
  from: string
  to: string
  source_sha256: string
  output_sha256: string
  revalidation_status: 'REVALIDATED' | 'REVALIDATION_FAILED'
}

export interface ZScoreItem {
  feature: string
  value: number
  mean: number
  std: number
  z_score: number | null
  level: 'NORMAL' | 'ATYPIQUE' | 'TRES_ATYPIQUE' | 'NON_VARIANT'
  interpretation: string
  differs_from_constant: boolean | null
}

export interface ShapContribution {
  feature: string
  value: number
  contribution_probability: number
  contribution_score: number
}

export interface AiAnalysis {
  disponible: boolean
  raison: string | null
  methode: string | null
  modele_version: string | null
  score: number | null
  alerte: boolean | null
  frontiere: boolean | null
  interpretation: string | null
  features: Record<string, string | number> | null
  analyse_zscore: {
    status: string
    reference_population: string
    items: ZScoreItem[]
    suspect_features: string[]
    limits: string
  } | null
  analyse_zscore_raison: string | null
  explication_shap: {
    available: boolean
    reason: string | null
    method: string
    output: string
    base_value: number
    model_output: number
    probability_threshold: number
    contributions: ShapContribution[]
    limits: string
  } | null
  severite_finale: Severity
  severite: {
    final_severity: Severity
    ai_available: boolean
    has_business_violations: boolean
    reasons: string[]
    compliance_status: ComplianceStatus
    status: string
  }
  avertissement: string
  limites: string | null
}

/** Rapport canonique (CanonicalReportResponse). */
export interface CanonicalReport {
  facture_id: string | null
  date_validation: string
  document_type: string | null
  format_detecte: string | null
  xsd_used: string | null
  profil: string | null
  statut: 'ACCEPTEE' | 'REJETEE' | string
  code_statut: 250 | 251 | number
  nb_erreurs: number
  erreurs: ReportError[]
  sources_validation: Record<string, string>
  container_format: string | null
  syntax: string | null
  syntax_version: string | null
  profile_id: ProfileId | null
  profile_status: ProfileStatus | null
  max_validation_level: ValidationLevel | null
  validation_level: ValidationLevel | null
  xsd_status: XsdStatus | null
  ruleset_used: string[]
  processing_status: ProcessingStatus | null
  compliance_status: ComplianceStatus | null
  portee_validation?: ValidationScope | null
  corrections_proposees?: CorrectionProposal[] | null
  corrections_appliquees?: AppliedCorrection[] | null
  xml_corrige_disponible?: boolean | null
  correction_run_id?: string | null
  original_sha256?: string | null
  corrected_sha256?: string | null
  analyse_ia?: AiAnalysis | null
}

export interface ValidationResponse {
  result_type: 'EDI_REPORT'
  report_id: string
  correlation_id: string
  edi_report: CanonicalReport
}

export interface InvoiceSummary {
  report_id: string
  validation_id: string
  facture_id: string | null
  date: string
  profile_id: ProfileId | null
  document_type: string | null
  processing_status: ProcessingStatus | null
  compliance_status: ComplianceStatus | null
  statut: string | null
  code_statut: number | null
  relation: 'ORIGINAL' | 'CORRECTION' | string
  parent_validation_id: string | null
}

export interface InvoiceList {
  items: InvoiceSummary[]
  page: number
  size: number
  total: number
  pages: number
}

export interface Difference {
  path: string
  left_value: unknown
  right_value: unknown
  category: 'PROFILE' | 'STATUS' | 'ERROR' | 'AMOUNT' | 'TAX' | 'AI' | 'METADATA'
}

export interface Comparison {
  left_report_id: string
  right_report_id: string
  equal: boolean
  differences: Difference[]
  summary: { total: number; by_category: Record<Difference['category'], number>; excluded_volatile_paths: string[] }
}

export interface Health {
  status: 'ok' | 'degraded' | 'unavailable'
  version: string
  database: string
  model: string
  checks: {
    ai?: { model: string; reason: string | null; model_version: string; method: string; feature_stats: string; shap: string }
    corrections: { enabled: boolean; apply_enabled: boolean; bulk_enabled: boolean }
    ocr: 'not_provided'
  }
}

export interface CorrectionsState {
  report_id: string
  source_sha256: string | null
  capability: { enabled: boolean; apply_enabled: boolean; bulk_enabled: boolean }
  corrections_proposees: CorrectionProposal[]
  /** Corrections déjà appliquées à ce document source (le service ne renvoie pas l'identifiant du rapport revalidé). */
  runs: { run_id: string; status?: string; revalidation_status?: string; report_id?: string; created_at?: string }[]
}

export interface ApplyRequest {
  correction_ids: string[]
  source_sha256: string
  confirm_destructive: boolean
  apply_all_safe: boolean
}

export interface ApplyResponse {
  run_id: string
  revalidation_status: 'REVALIDATED' | 'REVALIDATION_FAILED'
  report_id: string
  fichier_corrige: string
  corrected_sha256: string
  corrections_appliquees: AppliedCorrection[]
}

export interface SessionInfo {
  created_at: string
  idle_expires_at: string
  absolute_expires_at: string
}

export interface SessionState {
  mode: 'local' | 'public'
  session_required: boolean
  session: SessionInfo | null
}

/** Erreur contrôlée de l'API (ErrorResponse) : jamais de trace interne ni de chemin privé. */
export class ApiError extends Error {
  readonly status: number
  readonly error_code: string
  readonly correlation_id: string
  readonly retryAfter?: number
  constructor(status: number, error_code: string, message: string, correlation_id: string, retryAfter?: number) {
    super(message)
    this.status = status
    this.error_code = error_code
    this.correlation_id = correlation_id
    this.retryAfter = retryAfter
  }
}

/**
 * Interface unique d'accès aux données. Le prototype n'en fournit qu'une implémentation de démonstration
 * (src/demo/demoApi.ts) ; l'intégration future en ajoutera une, branchée sur l'API réelle, sans toucher aux écrans.
 */
export interface EdiApi {
  health(): Promise<Health>
  session(): Promise<SessionState>
  startSession(): Promise<SessionState>
  renewSession(): Promise<SessionState>
  endSession(): Promise<void>
  /** Le fichier réel est transmis au service ; la démonstration n'en lit que le nom et la taille. */
  validate(file: File | { name: string; size: number }, target: ProfileId | null, scenario?: string): Promise<ValidationResponse>
  report(id: string): Promise<CanonicalReport>
  invoices(params: { page: number; size: number }): Promise<InvoiceList>
  compare(leftId: string, rightId: string): Promise<Comparison>
  corrections(reportId: string): Promise<CorrectionsState>
  applyCorrections(reportId: string, body: ApplyRequest): Promise<ApplyResponse>
  download(kind: 'json' | 'pdf' | 'xml', id: string): Promise<{ filename: string; blob: Blob }>
}
