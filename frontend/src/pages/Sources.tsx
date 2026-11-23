import { ExternalLink } from 'lucide-react'
import { Badge } from '@/components/ui/core'
import { PROFILES } from '@/lib/labels'

interface Source {
  org: string
  name: string
  role: string
  version: string
  url: string
  host: string
  executed: string
  documentary: string
  checked: string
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
    executed: 'Schéma UBL 2.1 et 19 règles historiques du parcours AIFE BASE, réimplémentées et testées.',
    documentary: 'Annexes et règles de gestion consultées pour la qualification ; elles ne sont pas toutes contrôlées.',
    checked: 'Lien vérifié',
  },
  {
    org: 'AIFE',
    name: 'Communauté Chorus Pro',
    role: 'Documentation de la plateforme publique Chorus Pro, contexte du profil AIFE BASE.',
    version: 'Site de documentation',
    url: 'https://communaute.chorus-pro.gouv.fr/',
    host: 'communaute.chorus-pro.gouv.fr',
    executed: 'Aucun contrôle direct : source de contexte.',
    documentary: 'Contexte d’usage uniquement.',
    checked: 'Lien vérifié',
  },
  {
    org: 'CEN/TC 434',
    name: 'EN 16931 — artefacts de validation officiels',
    role: 'Norme européenne de la facture électronique : modèle sémantique et règles métier (BR-…) pour UBL et CII.',
    version: 'validation-1.3.16',
    url: 'https://github.com/ConnectingEurope/eInvoicing-EN16931/releases/tag/validation-1.3.16',
    host: 'github.com/ConnectingEurope',
    executed: 'Sélection de règles réimplémentées en Python et testées, par profil (voir le rapport de chaque document).',
    documentary: 'Schematron consulté comme source ; il n’est jamais exécuté par le service.',
    checked: 'Lien vérifié',
  },
  {
    org: 'Commission européenne',
    name: 'Obtenir une copie de la norme EN 16931',
    role: 'Accès officiel au texte de la norme, distribué par les organismes nationaux de normalisation.',
    version: 'EN 16931-1:2017 et amendements',
    url: 'https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108971/Obtaining+a+copy+of+the+European+standard+on+eInvoicing',
    host: 'ec.europa.eu',
    executed: 'Aucun contrôle direct.',
    documentary: 'Texte de référence des règles qualifiées.',
    checked: 'Lien vérifié',
  },
  {
    org: 'OpenPeppol',
    name: 'Peppol BIS Billing 3.0',
    role: 'Spécification d’échange du réseau Peppol, fondée sur EN 16931, avec ses règles propres (PEPPOL-EN16931-…).',
    version: 'Billing 3.0 (version 3.0.21 utilisée)',
    url: 'https://docs.peppol.eu/poacc/billing/3.0/',
    host: 'docs.peppol.eu',
    executed: 'Règles EN 16931 et Peppol sélectionnées, pour factures et avoirs Peppol.',
    documentary: 'Listes de codes et Schematron consultés comme sources.',
    checked: 'Lien vérifié',
  },
  {
    org: 'OASIS',
    name: 'Universal Business Language (UBL) 2.1',
    role: 'Syntaxe XML des factures et avoirs UBL : schémas XSD officiels.',
    version: 'UBL 2.1, standard OASIS du 4 novembre 2013',
    url: 'https://docs.oasis-open.org/ubl/os-UBL-2.1/',
    host: 'docs.oasis-open.org',
    executed: 'Validation XSD complète : UBL-Invoice-2.1.xsd et UBL-CreditNote-2.1.xsd, copies locales.',
    documentary: 'Documentation de la syntaxe.',
    checked: 'Lien vérifié',
  },
  {
    org: 'UNECE / UN/CEFACT',
    name: 'Cross Industry Invoice (CII), schémas XML',
    role: 'Syntaxe CII ; le service utilise le sous-ensemble D16B distribué avec les artefacts EN 16931.',
    version: 'D16B (sous-ensemble SCRDM)',
    url: 'https://unece.org/trade/uncefact/xml-schemas',
    host: 'unece.org',
    executed: 'Validation XSD avec CrossIndustryInvoice_100pD16B.xsd, copie locale.',
    documentary: 'Page officielle des schémas.',
    checked: 'Lien officiel ; vérification automatique refusée par le site (403)',
  },
]

export default function Sources() {
  return (
    <div className="space-y-8">
      <header className="max-w-prose">
        <h2 className="text-2xl font-extrabold tracking-[-0.025em]">Sources et référentiels</h2>
        <p className="mt-2 text-ink-2">
          Les organismes et documents de référence utilisés par EDI Validator. Pour chacun, distinguez ce qui est réellement contrôlé de ce qui n’est qu’une source consultée : un lien ne signifie pas que le référentiel est couvert en totalité.
        </p>
      </header>

      <ul className="grid gap-4 lg:grid-cols-2">
        {SOURCES.map((s) => (
          <li key={s.url} className="panel flex flex-col p-5">
            <p className="text-xs font-bold text-muted">{s.org}</p>
            <h3 className="mt-1 text-md font-bold leading-snug">{s.name}</h3>
            <p className="mt-1.5 text-sm text-ink-2">{s.role}</p>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div>
                <dt className="text-xs font-semibold text-muted">Version applicable</dt>
                <dd>{s.version}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold text-ok-ink">Contrôlé par le service</dt>
                <dd>{s.executed}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold text-muted">Source documentaire</dt>
                <dd className="text-ink-2">{s.documentary}</dd>
              </div>
            </dl>
            <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-4">
              <a href={s.url} target="_blank" rel="noreferrer noopener" className="link inline-flex items-center gap-1.5 text-sm font-semibold">
                {s.host} <ExternalLink className="size-3.5" aria-hidden />
                <span className="sr-only">(nouvel onglet)</span>
              </a>
              <span className="text-xs text-muted">{s.checked}</span>
            </div>
          </li>
        ))}
      </ul>

      <section className="panel" aria-labelledby="prof-t">
        <header className="border-b border-line px-5 py-4">
          <h3 id="prof-t" className="text-md font-bold">
            Les six profils contrôlés
          </h3>
          <p className="text-sm text-muted">Tous partiellement pris en charge : le rapport de chaque document indique les règles réellement évaluées.</p>
        </header>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[40rem] text-sm">
            <thead className="bg-surface-2 text-left text-xs text-muted">
              <tr>
                <th className="px-5 py-2.5 font-semibold">Profil</th>
                <th className="px-3 py-2.5 font-semibold">Document</th>
                <th className="px-3 py-2.5 font-semibold">Syntaxe</th>
                <th className="px-3 py-2.5 font-semibold">Référentiel</th>
                <th className="px-5 py-2.5 font-semibold">Identification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {PROFILES.map((p) => (
                <tr key={p.id}>
                  <td className="px-5 py-3 font-semibold">{p.name}</td>
                  <td className="px-3 py-3">
                    <Badge size="sm">{p.docType}</Badge>
                  </td>
                  <td className="px-3 py-3 text-ink-2">{p.syntax}</td>
                  <td className="px-3 py-3 text-ink-2">{p.referentiel}</td>
                  <td className={p.explicitOnly ? 'px-5 py-3 font-semibold text-warn-ink' : 'px-5 py-3 text-ink-2'}>{p.explicitOnly ? 'Choix explicite obligatoire' : p.autoDetect}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-5 py-3 text-xs text-muted">Hors périmètre V1 : Factur-X, AIFE FULL, OCR et documents scannés. Aucune mention de ce site ne vaut certification par un organisme.</p>
      </section>
    </div>
  )
}
