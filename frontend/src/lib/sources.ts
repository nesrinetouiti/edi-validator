/** Normes officielles citées par la page (liens publics). */
export interface Source {
  org: string
  name: string
  role: string
  version: string
  url: string
  host: string
}

/** Liens vérifiés le 23/11/2026 (réponse HTTP 200), sauf mention contraire. Aucun logo d'organisme : pas de caution implicite. */
export const SOURCES: Source[] = [
  {
    org: 'DGFiP / AIFE',
    name: 'Spécifications externes de la facturation électronique B2B',
    role: 'Référence française de la facturation électronique ; le profil AIFE BASE reprend le parcours historique Chorus Pro.',
    version: 'Spécifications externes 3.1 (31/10/2025)',
    url: 'https://www.impots.gouv.fr/specifications-externes-b2b',
    host: 'impots.gouv.fr',
  },
  {
    org: 'AIFE',
    name: 'Communauté Chorus Pro',
    role: 'Documentation de la plateforme publique Chorus Pro, contexte du profil AIFE BASE.',
    version: 'Site de documentation',
    url: 'https://communaute.chorus-pro.gouv.fr/',
    host: 'communaute.chorus-pro.gouv.fr',
  },
  {
    org: 'CEN/TC 434',
    name: 'EN 16931 — artefacts de validation officiels',
    role: 'Norme européenne de la facture électronique : modèle sémantique et règles métier (BR-…) pour UBL et CII.',
    version: 'validation-1.3.16',
    url: 'https://github.com/ConnectingEurope/eInvoicing-EN16931/releases/tag/validation-1.3.16',
    host: 'github.com/ConnectingEurope',
  },
  {
    org: 'Commission européenne',
    name: 'Obtenir une copie de la norme EN 16931',
    role: 'Accès officiel au texte de la norme, distribué par les organismes nationaux de normalisation.',
    version: 'EN 16931-1:2017 et amendements',
    url: 'https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108971/Obtaining+a+copy+of+the+European+standard+on+eInvoicing',
    host: 'ec.europa.eu',
  },
  {
    org: 'OpenPeppol',
    name: 'Peppol BIS Billing 3.0',
    role: 'Spécification d’échange du réseau Peppol, fondée sur EN 16931, avec ses règles propres (PEPPOL-EN16931-…).',
    version: 'Billing 3.0 (version 3.0.21 utilisée)',
    url: 'https://docs.peppol.eu/poacc/billing/3.0/',
    host: 'docs.peppol.eu',
  },
  {
    org: 'OASIS',
    name: 'Universal Business Language (UBL) 2.1',
    role: 'Syntaxe XML des factures et avoirs UBL : schémas XSD officiels.',
    version: 'UBL 2.1, standard OASIS du 4 novembre 2013',
    url: 'https://docs.oasis-open.org/ubl/os-UBL-2.1/',
    host: 'docs.oasis-open.org',
  },
  {
    org: 'UNECE / UN/CEFACT',
    name: 'Cross Industry Invoice (CII), schémas XML',
    role: 'Syntaxe CII ; le service utilise le sous-ensemble D16B distribué avec les artefacts EN 16931.',
    version: 'D16B (sous-ensemble SCRDM)',
    url: 'https://unece.org/trade/uncefact/xml-schemas',
    host: 'unece.org',
  },
]
