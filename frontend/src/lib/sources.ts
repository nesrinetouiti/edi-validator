/** Normes officielles citées par la page (liens publics). */
export interface Source {
  org: string
  name: string
  role: string
  version: string
  url: string
  host: string
  group: SourceGroup
  /** Formats du service qui s'appuient sur cette source. */
  used: string[]
}

export type SourceGroup = 'europe' | 'france' | 'peppol' | 'syntax'

export const SOURCE_GROUPS: { id: SourceGroup; title: string; lead: string }[] = [
  { id: 'europe', title: 'Norme européenne', lead: 'Le socle commun : ce qu’une facture doit contenir et les règles de calcul.' },
  { id: 'france', title: 'France', lead: 'Le cadre français de la facturation électronique et de Chorus Pro.' },
  { id: 'peppol', title: 'Réseau Peppol', lead: 'Les règles d’échange entre entreprises sur le réseau Peppol.' },
  { id: 'syntax', title: 'Formats XML', lead: 'La forme des fichiers : balises, ordre et structure.' },
]

/** Liens vérifiés le 23/11/2026 (réponse HTTP 200), sauf mention contraire. Aucun logo d'organisme : pas de caution implicite. */
export const SOURCES: Source[] = [
  {
    org: 'DGFiP / AIFE',
    name: 'Spécifications externes de la facturation électronique B2B',
    role: 'Référence française de la facturation électronique ; le profil AIFE BASE reprend le parcours historique Chorus Pro.',
    version: 'Spécifications externes 3.1 (31/10/2025)',
    url: 'https://www.impots.gouv.fr/specifications-externes-b2b',
    host: 'impots.gouv.fr',
    group: 'france',
    used: ['AIFE BASE'],
  },
  {
    org: 'AIFE',
    name: 'Communauté Chorus Pro',
    role: 'Documentation de la plateforme publique Chorus Pro, contexte du profil AIFE BASE.',
    version: 'Site de documentation',
    url: 'https://communaute.chorus-pro.gouv.fr/',
    host: 'communaute.chorus-pro.gouv.fr',
    group: 'france',
    used: ['AIFE BASE'],
  },
  {
    org: 'CEN/TC 434',
    name: 'EN 16931 — artefacts de validation officiels',
    role: 'Le modèle de la facture électronique européenne et ses règles de calcul et de cohérence, pour les formats UBL et CII.',
    version: 'validation-1.3.16',
    url: 'https://github.com/ConnectingEurope/eInvoicing-EN16931/releases/tag/validation-1.3.16',
    host: 'github.com/ConnectingEurope',
    group: 'europe',
    used: ['EN 16931 (UBL)', 'CII D16B'],
  },
  {
    org: 'Commission européenne',
    name: 'Obtenir une copie de la norme EN 16931',
    role: 'Accès officiel au texte de la norme, distribué par les organismes nationaux de normalisation.',
    version: 'EN 16931-1:2017 et amendements',
    url: 'https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108971/Obtaining+a+copy+of+the+European+standard+on+eInvoicing',
    host: 'ec.europa.eu',
    group: 'europe',
    used: ['EN 16931 (UBL)', 'CII D16B'],
  },
  {
    org: 'OpenPeppol',
    name: 'Peppol BIS Billing 3.0',
    role: 'Les règles d’échange du réseau Peppol, qui s’ajoutent à celles de la norme européenne.',
    version: 'Billing 3.0 (version 3.0.21 utilisée)',
    url: 'https://docs.peppol.eu/poacc/billing/3.0/',
    host: 'docs.peppol.eu',
    group: 'peppol',
    used: ['Peppol BIS'],
  },
  {
    org: 'OASIS',
    name: 'Universal Business Language (UBL) 2.1',
    role: 'Syntaxe XML des factures et avoirs UBL : schémas XSD officiels.',
    version: 'UBL 2.1, standard OASIS du 4 novembre 2013',
    url: 'https://docs.oasis-open.org/ubl/os-UBL-2.1/',
    host: 'docs.oasis-open.org',
    group: 'syntax',
    used: ['Factures et avoirs UBL'],
  },
  {
    org: 'UNECE / UN/CEFACT',
    name: 'Cross Industry Invoice (CII), schémas XML',
    role: 'Syntaxe CII ; le service utilise le sous-ensemble D16B distribué avec les artefacts EN 16931.',
    version: 'D16B (sous-ensemble SCRDM)',
    url: 'https://unece.org/trade/uncefact/xml-schemas',
    host: 'unece.org',
    group: 'syntax',
    used: ['CII D16B'],
  },
]
