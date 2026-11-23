/** Tables d'affichage : libellés lisibles pour les valeurs du contrat. Aucune règle de calcul. */
import type { CanonicalReport, ComplianceStatus, CorrectionType, ProfileId, Severity, ValidationLevel } from '@/api/contracts'

export interface ProfileInfo {
  id: ProfileId
  name: string
  short: string
  docType: 'Facture' | 'Avoir'
  syntax: string
  referentiel: string
  coverage: string
  autoDetect: string
  explicitOnly?: boolean
}

/** Les six profils V1. Tous sont « partiellement pris en charge » par le service (profile_status). */
export const PROFILES: ProfileInfo[] = [
  { id: 'EN16931_CORE_UBL_INVOICE', name: 'EN 16931 — Facture UBL', short: 'EN 16931 · Facture', docType: 'Facture', syntax: 'UBL 2.1', referentiel: 'EN 16931 (CEN/TC 434)', coverage: '38 règles appelées sur l’exemple de référence', autoDetect: 'Reconnu par son identifiant de spécification' },
  { id: 'EN16931_CORE_UBL_CREDITNOTE', name: 'EN 16931 — Avoir UBL', short: 'EN 16931 · Avoir', docType: 'Avoir', syntax: 'UBL 2.1', referentiel: 'EN 16931 (CEN/TC 434)', coverage: '30 règles appelées sur l’exemple de référence', autoDetect: 'Reconnu par son identifiant de spécification' },
  { id: 'PEPPOL_BIS_UBL_INVOICE', name: 'Peppol BIS Billing — Facture UBL', short: 'Peppol · Facture', docType: 'Facture', syntax: 'UBL 2.1', referentiel: 'Peppol BIS Billing 3.0', coverage: '78 règles appelées sur l’exemple de référence (EN 16931 et Peppol)', autoDetect: 'Reconnu par ses marqueurs Peppol' },
  { id: 'PEPPOL_BIS_UBL_CREDITNOTE', name: 'Peppol BIS Billing — Avoir UBL', short: 'Peppol · Avoir', docType: 'Avoir', syntax: 'UBL 2.1', referentiel: 'Peppol BIS Billing 3.0', coverage: '57 règles appelées sur l’exemple de référence (EN 16931 et Peppol)', autoDetect: 'Reconnu par ses marqueurs Peppol' },
  { id: 'CII_D16B_INVOICE', name: 'EN 16931 — Facture CII D16B', short: 'CII D16B · Facture', docType: 'Facture', syntax: 'UN/CEFACT CII D16B', referentiel: 'EN 16931 (CII D16B)', coverage: '74 règles et gardes appelées sur l’exemple de référence', autoDetect: 'Choisi par compatibilité de structure, version non établie' },
  { id: 'AIFE_BASE_UBL_INVOICE', name: 'AIFE BASE — Facture UBL (Chorus Pro)', short: 'AIFE BASE · Facture', docType: 'Facture', syntax: 'UBL 2.1', referentiel: 'AIFE, parcours historique', coverage: '19 règles historiques, parcours complet', autoDetect: 'Jamais reconnu automatiquement', explicitOnly: true },
]

export const profileInfo = (id: string | null | undefined) => PROFILES.find((p) => p.id === id)
export const profileName = (id: string | null | undefined) => profileInfo(id)?.name ?? 'Profil non reconnu'
export const profileShort = (id: string | null | undefined) => profileInfo(id)?.short ?? 'Non reconnu'

export const COMPLIANCE: Record<ComplianceStatus, { label: string; long: string; tone: 'ok' | 'err' | 'neutral' }> = {
  COMPLIANT: { label: 'Conforme', long: 'Conforme sur le périmètre contrôlé', tone: 'ok' },
  NON_COMPLIANT: { label: 'Non conforme', long: 'Non conforme', tone: 'err' },
  NOT_EVALUATED: { label: 'Non évalué', long: 'Conformité non évaluée', tone: 'neutral' },
}

export const SEVERITY: Record<Severity, { label: string; bars: number }> = {
  HIGH: { label: 'Priorité haute', bars: 4 },
  MEDIUM: { label: 'Priorité moyenne', bars: 3 },
  REVIEW: { label: 'À examiner', bars: 2 },
  LOW: { label: 'Priorité basse', bars: 1 },
}

/**
 * Explication de la priorité d'examen fondée sur ce qui a réellement été contrôlé et mesuré : jamais « aucune
 * violation » quand la structure a échoué ou que les règles n'ont pas été évaluées, jamais « aucun signal » quand
 * l'analyse n'a pas pu être menée.
 */
export function priorityContext(r: CanonicalReport): { text: string; qualifier: string | null } {
  const ai = r.analyse_ia
  if (!ai) return { text: 'Analyse non activée sur ce service.', qualifier: null }
  const xsdFailed = r.xsd_status === 'FAILED'
  const notEvaluated = r.compliance_status === 'NOT_EVALUATED'
  const violations = ai.severite.has_business_violations
  const control = violations
    ? 'Violations de règles métier constatées.'
    : xsdFailed
      ? 'Erreurs de structure constatées ; aucune règle métier n’a été évaluée.'
      : notEvaluated
        ? 'Contrôles non menés : aucune règle métier n’a été évaluée.'
        : 'Aucune violation sur les règles exécutées.'
  const signal = !ai.disponible
    ? 'Signal statistique non mesuré pour ce document.'
    : ai.alerte
      ? 'Le modèle signale une ressemblance avec des anomalies apprises.'
      : 'Aucun signal statistique particulier.'
  const advice = ai.severite_finale === 'REVIEW' ? ' Une vérification humaine est recommandée.' : ai.severite_finale === 'HIGH' ? ' À traiter en premier.' : ''
  return { text: `${control} ${signal}${advice}`, qualifier: notEvaluated ? 'contrôles non menés' : xsdFailed ? 'structure en échec' : null }
}

export const LEVELS: Record<ValidationLevel, string> = {
  NOT_STARTED: 'Non démarré',
  DETECTION_ONLY: 'Identification seulement',
  XSD_ONLY: 'Structure (XSD) seulement',
  PARSED: 'Structure et lecture du document',
  SEMANTIC_RULES: 'Structure et règles métier',
  FULL_PIPELINE: 'Parcours complet',
}

export const CORRECTION_TYPES: Record<CorrectionType, string> = {
  MOVE_TAG: 'Rétablir l’ordre des balises',
  REORDER_BLOCK: 'Réordonner un bloc',
  ADD_TAG: 'Ajouter une balise',
  REMOVE_TAG: 'Supprimer une balise',
  ROOT_STRUCTURE_HINT: 'Structure racine à revoir',
  FALLBACK_MANUAL_REVIEW: 'Revue manuelle',
}

export const XSD_CATEGORIES: Record<string, string> = {
  XSD_MISSING_REQUIRED_TAG: 'Balise obligatoire absente',
  XSD_WRONG_ORDER: 'Ordre des balises',
  XSD_UNEXPECTED_TAG: 'Balise inattendue',
  XSD_INVALID_STRUCTURE: 'Structure invalide',
  XSD_ROOT_STRUCTURE: 'Élément racine',
  XSD_ATTRIBUTE_ERROR: 'Attribut',
  XSD_INVALID_VALUE: 'Valeur non conforme au type',
  XSD_UNKNOWN: 'Autre écart de structure',
}

export const AI_REASONS: Record<string, string> = {
  'FEATURES_UNAVAILABLE:XSD_NOT_PASSED': 'La structure du document n’est pas valide : les caractéristiques nécessaires à l’analyse n’ont pas pu être extraites.',
  'FEATURES_UNAVAILABLE:RATE_BREAKDOWN_INCOMPLETE': 'La ventilation de TVA est incomplète : les caractéristiques nécessaires à l’analyse ne peuvent pas être calculées de façon fiable.',
  'FEATURES_UNAVAILABLE:PIPELINE_NOT_COMPLETED': 'Les contrôles du document n’ont pas été menés jusqu’au bout : l’analyse n’a pas été lancée.',
}
