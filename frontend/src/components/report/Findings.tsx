import clsx from 'clsx'
import { CircleCheck, CircleDashed, CircleX, Lightbulb, MapPin } from 'lucide-react'
import { useState } from 'react'
import type { CanonicalReport, ReportError } from '@/api/contracts'
import { Badge, Code, Meter } from '@/components/ui/core'
import { Disclosure } from '@/components/ui/overlays'
import { XSD_CATEGORIES } from '@/lib/labels'

export function XmlSnippet({ xml, note }: { xml: string; note?: string | null }) {
  const lines = xml.split('\n')
  return (
    <figure className="mt-2">
      <pre className="xml-block" tabIndex={0} aria-label="Extrait XML">
        {lines.map((l, i) => (
          <span key={i} className={clsx('block', l.trim().startsWith('<!--') && 'text-muted')}>
            {l}
          </span>
        ))}
      </pre>
      {note && <figcaption className="mt-1.5 text-xs text-muted">{note}</figcaption>}
    </figure>
  )
}

const CONF: Record<string, string> = { haute: 'Confiance haute', moyenne: 'Confiance moyenne', faible: 'Confiance faible' }

/** Une erreur : ce qui pose problème, où, pourquoi, et la recommandation fournie par le service. */
export function ErrorCard({ e, index }: { e: ReportError; index: number }) {
  const [xml, setXml] = useState(false)
  const xsd = e.niveau === 'SYNTAXIQUE XSD'
  const where = e.balise_xml ?? e.chemin ?? null
  const detail = e.details?.[0]
  return (
    <article className="panel overflow-hidden" aria-labelledby={`err-${index}`}>
      <div className="flex gap-4 p-5">
        <span className={clsx('num mt-0.5 grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold', e.niveau === 'CONTROLE ENTREE' ? 'bg-neutral-soft text-neutral-ink' : 'bg-err-soft text-err-ink')}>{index + 1}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            {xsd && e.categorie_xsd && <Badge tone="err" size="sm">{XSD_CATEGORIES[e.categorie_xsd] ?? 'Écart de structure'}</Badge>}
            {xsd && !e.categorie_xsd && <Badge tone="err" size="sm">Erreur de structure</Badge>}
            {e.niveau === 'REGLE METIER' && <Badge tone="err" size="sm">Règle métier</Badge>}
            {e.niveau === 'CONTROLE ENTREE' && <Badge tone="neutral" size="sm">Contrôle d’entrée</Badge>}
            {e.zone_metier && <span className="text-xs font-semibold text-ink-2">{e.zone_metier}</span>}
            {e.nom_champ && <span className="text-xs font-semibold text-ink-2">{e.nom_champ}</span>}
          </div>
          <h4 id={`err-${index}`} className="mt-2 text-md font-bold leading-snug">
            {e.message}
          </h4>

          {(where || e.ligne) && (
            <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-2">
              <MapPin className="size-3.5 shrink-0 text-muted" aria-hidden />
              <span className="sr-only">Emplacement :</span>
              {where && <Code>{where}</Code>}
              {e.ligne && <span className="num text-xs text-muted">ligne {e.ligne}</span>}
              {e.occurrences && e.occurrences > 1 && <span className="text-xs text-muted">{e.occurrences} occurrences</span>}
            </p>
          )}

          {(detail?.balise_attendue || detail?.balise_trouvee || e.valeur_recue !== undefined) && (
            <dl className="mt-3 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
              {detail?.balise_trouvee && (
                <div>
                  <dt className="text-xs text-muted">Trouvé</dt>
                  <dd>
                    <Code>{detail.balise_trouvee}</Code>
                  </dd>
                </div>
              )}
              {detail?.balise_attendue && (
                <div>
                  <dt className="text-xs text-muted">Attendu</dt>
                  <dd>
                    <Code>{detail.balise_attendue}</Code>
                  </dd>
                </div>
              )}
              {e.niveau === 'REGLE METIER' && (
                <div>
                  <dt className="text-xs text-muted">Valeur lue</dt>
                  <dd className="num font-semibold">{e.valeur_recue ?? <span className="font-normal text-muted">absente</span>}</dd>
                </div>
              )}
            </dl>
          )}

          <div className="mt-4 flex gap-3 rounded-md bg-teal-soft p-3.5 text-sm text-teal-ink">
            <Lightbulb className="mt-0.5 size-4 shrink-0" aria-hidden />
            <p>
              <span className="font-bold">Recommandation. </span>
              {e.recommandation}
              {e.confiance_recommandation && <span className="ml-1 text-xs opacity-80">({CONF[e.confiance_recommandation]})</span>}
            </p>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
            {e.extrait_xml && (
              <button type="button" aria-expanded={xml} onClick={() => setXml(!xml)} className="text-sm font-semibold text-teal-ink hover:underline dark:text-teal">
                {xml ? 'Masquer l’extrait XML' : 'Voir extrait XML'}
              </button>
            )}
            <Disclosure summary="Détails techniques">
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
                <dt className="text-muted">Règle</dt>
                <dd>
                  <Code>{e.regle}</Code>
                </dd>
                <dt className="text-muted">Code</dt>
                <dd>
                  <Code>{e.code}</Code>
                </dd>
                {e.champ_bt && (
                  <>
                    <dt className="text-muted">Champ</dt>
                    <dd>
                      <Code>{e.champ_bt}</Code>
                    </dd>
                  </>
                )}
                {e.categorie_xsd && (
                  <>
                    <dt className="text-muted">Catégorie</dt>
                    <dd>
                      <Code>{e.categorie_xsd}</Code>
                    </dd>
                  </>
                )}
              </dl>
            </Disclosure>
          </div>
          {xml && e.extrait_xml && <XmlSnippet xml={e.extrait_xml} />}
        </div>
      </div>
    </article>
  )
}

export function StructureAndRules({ report }: { report: CanonicalReport }) {
  const xsdErrors = report.erreurs.filter((e) => e.niveau === 'SYNTAXIQUE XSD')
  const rules = report.erreurs.filter((e) => e.niveau === 'REGLE METIER')
  const input = report.erreurs.filter((e) => e.niveau === 'CONTROLE ENTREE')
  const scope = report.portee_validation
  const advanced = xsdErrors.some((e) => e.categorie_xsd)
  let n = 0
  return (
    <div className="space-y-8">
      {input.length > 0 && (
        <section aria-labelledby="in-t" className="space-y-3">
          <GroupTitle id="in-t" icon={<CircleDashed className="size-4 text-neutral" aria-hidden />} title="Contrôle d’entrée" sub="Le document n’a pas pu être contrôlé jusqu’au bout." />
          {input.map((e) => (
            <ErrorCard key={n} e={e} index={n++} />
          ))}
        </section>
      )}

      <section aria-labelledby="xsd-t" className="space-y-3">
        <GroupTitle
          id="xsd-t"
          icon={report.xsd_status === 'PASSED' ? <CircleCheck className="size-4 text-ok" aria-hidden /> : report.xsd_status === 'FAILED' ? <CircleX className="size-4 text-err" aria-hidden /> : <CircleDashed className="size-4 text-neutral" aria-hidden />}
          title="Structure XSD"
          sub={
            report.xsd_status === 'PASSED'
              ? `Conforme au schéma ${report.xsd_used}.`
              : report.xsd_status === 'FAILED'
                ? `${xsdErrors.length} écart${xsdErrors.length > 1 ? 's' : ''} au schéma ${report.xsd_used} : les règles métier n’ont pas été exécutées.`
                : 'Non exécutée : le document n’a pas atteint cette étape.'
          }
        />
        {report.xsd_status === 'FAILED' && !advanced && (
          <p className="rounded-md bg-surface-2 p-3 text-sm text-ink-2">La validation XSD avancée n’est pas activée sur ce service : les erreurs sont présentées sans catégorie ni extrait XML.</p>
        )}
        {xsdErrors.map((e) => (
          <ErrorCard key={n} e={e} index={n++} />
        ))}
      </section>

      <section aria-labelledby="rules-t" className="space-y-3">
        <GroupTitle
          id="rules-t"
          icon={report.ruleset_used.length ? rules.length ? <CircleX className="size-4 text-err" aria-hidden /> : <CircleCheck className="size-4 text-ok" aria-hidden /> : <CircleDashed className="size-4 text-neutral" aria-hidden />}
          title="Règles métier"
          sub={report.ruleset_used.length ? (rules.length ? `${rules.length} violation${rules.length > 1 ? 's' : ''} constatée${rules.length > 1 ? 's' : ''}.` : 'Aucune violation sur les règles exécutées.') : 'Non exécutées pour ce document.'}
        />
        {rules.map((e) => (
          <ErrorCard key={n} e={e} index={n++} />
        ))}
        {scope && <ScopePanel report={report} />}
      </section>
    </div>
  )
}

function GroupTitle({ id, icon, title, sub }: { id: string; icon: React.ReactNode; title: string; sub: string }) {
  return (
    <div className="flex items-start gap-2.5">
      <span className="mt-1">{icon}</span>
      <div>
        <h3 id={id} className="text-md font-bold">
          {title}
        </h3>
        <p className="text-sm text-ink-2">{sub}</p>
      </div>
    </div>
  )
}

/** Portée réelle : ce qui a été évalué, ce qui ne s'applique pas, et la mention exacte du service. */
export function ScopePanel({ report }: { report: CanonicalReport }) {
  const s = report.portee_validation!
  return (
    <div className="panel-quiet p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-bold">Portée du contrôle · {s.referentiel}</p>
        <Badge size="sm" tone="neutral">
          Couverture partielle
        </Badge>
      </div>
      <p className="mt-2 max-w-prose text-sm text-ink-2">{s.mention}</p>
      {s.regles_appelees > 0 && (
        <>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <Figure label="Règles évaluées" value={s.regles_evaluees} of={s.regles_appelees} tone="teal" />
            <Figure label="En violation" value={s.regles_en_violation} of={s.regles_evaluees} tone={s.regles_en_violation ? 'err' : 'neutral'} />
            <Figure label="Non applicables à ce document" value={s.regles_non_evaluees} of={s.regles_appelees} tone="neutral" />
          </div>
          {s.detail_non_evaluees.length > 0 && (
            <Disclosure className="mt-4" summary={`Voir les ${s.detail_non_evaluees.length} règles non applicables`}>
              <ul className="flex flex-wrap gap-1.5">
                {s.detail_non_evaluees.map((d) => (
                  <li key={d.regle}>
                    <Code>{d.regle}</Code>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs text-muted">Motif commun : {s.detail_non_evaluees[0].explication}.</p>
            </Disclosure>
          )}
        </>
      )}
    </div>
  )
}

function Figure({ label, value, of, tone }: { label: string; value: number; of: number; tone: 'teal' | 'err' | 'neutral' }) {
  return (
    <div>
      <p className="text-xs text-muted">{label}</p>
      <p className="num mb-1.5 text-lg font-bold">
        {value} <span className="text-sm font-medium text-muted">/ {of}</span>
      </p>
      <Meter value={value} max={of} tone={tone} label={`${label} : ${value} sur ${of}`} />
    </div>
  )
}
