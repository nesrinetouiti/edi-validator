import clsx from 'clsx'
import { ChevronDown, Lightbulb, MapPin, Search, X } from 'lucide-react'
import { useId, useMemo, useState } from 'react'
import type { ReportError } from '@/api/contracts'
import { Badge, Code } from '@/components/ui/core'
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

type Kind = 'format' | 'contenu' | 'entree'

function kindOf(e: ReportError): Kind {
  if (e.niveau === 'SYNTAXIQUE XSD') return 'format'
  if (e.niveau === 'CONTROLE ENTREE') return 'entree'
  return 'contenu'
}

const KIND_LABEL: Record<Kind, string> = { format: 'Format', contenu: 'Contenu', entree: 'Lecture du fichier' }

function TypeBadge({ e }: { e: ReportError }) {
  const k = kindOf(e)
  if (k === 'entree') return <Badge tone="neutral" size="sm">Lecture du fichier</Badge>
  if (k === 'format') return <Badge tone="err" size="sm">{e.categorie_xsd ? XSD_CATEGORIES[e.categorie_xsd] ?? 'Format' : 'Format'}</Badge>
  return <Badge tone="err" size="sm">Contenu</Badge>
}

function where(e: ReportError) {
  return e.balise_xml ?? e.chemin ?? null
}

/** Le détail d'une erreur : emplacement, valeurs, recommandation du service, extrait XML et références techniques. */
export function ErrorDetail({ e }: { e: ReportError }) {
  const [xml, setXml] = useState(false)
  const loc = where(e)
  const detail = e.details?.[0]
  return (
    <div className="space-y-4">
      {(loc || e.ligne) && (
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-2">
          <MapPin className="size-3.5 shrink-0 text-muted" aria-hidden />
          <span className="text-muted">Emplacement</span>
          {loc && <Code>{loc}</Code>}
          {e.ligne && <span className="num text-xs text-muted">ligne {e.ligne}</span>}
          {e.occurrences && e.occurrences > 1 && <span className="text-xs text-muted">{e.occurrences} occurrences</span>}
        </p>
      )}

      {(detail?.balise_attendue || detail?.balise_trouvee || e.niveau === 'REGLE METIER') && (
        <dl className="grid gap-x-8 gap-y-2 text-sm sm:grid-cols-3">
          {detail?.balise_trouvee && (
            <div>
              <dt className="text-xs text-muted">Trouvé</dt>
              <dd className="mt-0.5">
                <Code>{detail.balise_trouvee}</Code>
              </dd>
            </div>
          )}
          {detail?.balise_attendue && (
            <div>
              <dt className="text-xs text-muted">Attendu</dt>
              <dd className="mt-0.5">
                <Code>{detail.balise_attendue}</Code>
              </dd>
            </div>
          )}
          {e.niveau === 'REGLE METIER' && (
            <div>
              <dt className="text-xs text-muted">Valeur lue</dt>
              <dd className="num mt-0.5 font-semibold">{e.valeur_recue ?? <span className="font-normal text-muted">absente</span>}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="flex gap-3 rounded-md border border-primary-soft bg-primary-soft p-3.5 text-sm text-primary-ink">
        <Lightbulb className="mt-0.5 size-4 shrink-0" aria-hidden />
        <p>
          <span className="font-semibold">Recommandation. </span>
          {e.recommandation}
          {e.confiance_recommandation && <span className="ml-1 text-xs opacity-80">({CONF[e.confiance_recommandation]})</span>}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        {e.extrait_xml && (
          <button type="button" aria-expanded={xml} onClick={() => setXml(!xml)} className="cursor-pointer text-sm font-semibold text-primary-ink hover:underline dark:text-primary">
            {xml ? 'Masquer l’extrait XML' : 'Voir l’extrait XML'}
          </button>
        )}
        <Disclosure summary="Références techniques">
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
            <dt className="text-muted">Référence</dt>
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
          </dl>
        </Disclosure>
      </div>
      {xml && e.extrait_xml && <XmlSnippet xml={e.extrait_xml} />}
    </div>
  )
}

function norm(s: string) {
  return s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

/**
 * Tableau des points à corriger : recherche plein texte, filtre par nature, et détail dépliable par ligne.
 * Le contenu provient intégralement du rapport ; aucun regroupement ni calcul n'est ajouté.
 */
export function ErrorTable({ errors }: { errors: ReportError[] }) {
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState<Kind | 'all'>('all')
  const [open, setOpen] = useState<Set<number>>(() => new Set(errors.length === 1 ? [0] : []))
  const searchId = useId()

  const counts = useMemo(() => {
    const c: Record<Kind, number> = { format: 0, contenu: 0, entree: 0 }
    errors.forEach((e) => c[kindOf(e)]++)
    return c
  }, [errors])
  const kinds = (Object.keys(counts) as Kind[]).filter((k) => counts[k] > 0)

  const rows = useMemo(() => {
    const q = norm(query.trim())
    return errors
      .map((e, i) => ({ e, i }))
      .filter(({ e }) => kind === 'all' || kindOf(e) === kind)
      .filter(({ e }) => !q || norm([e.message, e.recommandation, e.code, e.zone_metier, e.nom_champ, e.champ_bt, where(e)].filter(Boolean).join(' ')).includes(q))
  }, [errors, query, kind])

  function toggle(i: number) {
    setOpen((s) => {
      const n = new Set(s)
      if (n.has(i)) n.delete(i)
      else n.add(i)
      return n
    })
  }

  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <label htmlFor={searchId} className="relative min-w-0 flex-1 basis-56">
          <span className="sr-only">Rechercher dans les erreurs</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
          <input id={searchId} type="text" enterKeyHint="search" autoComplete="off" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Rechercher : message, champ, emplacement…" className="field h-9 pl-9 pr-8 text-sm" />
          {query && (
            <button type="button" onClick={() => setQuery('')} className="absolute right-1.5 top-1/2 grid size-6 -translate-y-1/2 cursor-pointer place-items-center rounded text-muted hover:text-ink" aria-label="Effacer la recherche">
              <X className="size-3.5" aria-hidden />
            </button>
          )}
        </label>
        {kinds.length > 1 && (
          <div role="group" aria-label="Filtrer par nature" className="flex flex-wrap gap-1">
            {(['all', ...kinds] as const).map((k) => (
              <button
                key={k}
                type="button"
                aria-pressed={kind === k}
                onClick={() => setKind(k)}
                className={clsx(
                  'h-8 cursor-pointer rounded-md border px-2.5 text-xs font-semibold transition-colors duration-1',
                  kind === k ? 'border-primary bg-primary-soft text-primary-ink' : 'border-line text-ink-2 hover:bg-surface-2',
                )}
              >
                {k === 'all' ? 'Toutes' : KIND_LABEL[k]} <span className="num font-medium opacity-75">{k === 'all' ? errors.length : counts[k]}</span>
              </button>
            ))}
          </div>
        )}
        <p className="num ml-auto text-xs text-muted" aria-live="polite">
          {rows.length === errors.length ? `${errors.length} au total` : `${rows.length} sur ${errors.length}`}
        </p>
      </div>

      <div className="hidden grid-cols-[3rem_12rem_minmax(0,1fr)_2.5rem] border-b border-line bg-surface-2 px-4 py-2 text-xs font-semibold text-muted md:grid" aria-hidden>
        <span>N°</span>
        <span>Nature</span>
        <span>Erreur</span>
        <span />
      </div>

      {rows.length === 0 ? (
        <p className="px-4 py-8 text-center text-sm text-muted">Aucune erreur ne correspond à cette recherche.</p>
      ) : (
        <ul className="divide-y divide-line">
          {rows.map(({ e, i }) => {
            const expanded = open.has(i)
            const loc = where(e)
            return (
              <li key={i}>
                <button
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={`err-d-${i}`}
                  onClick={() => toggle(i)}
                  className={clsx('grid w-full cursor-pointer grid-cols-[2.25rem_minmax(0,1fr)_1.75rem] items-start gap-x-3 gap-y-1.5 px-4 py-3.5 text-left transition-colors duration-1 hover:bg-surface-2 md:grid-cols-[3rem_12rem_minmax(0,1fr)_2.5rem] md:gap-x-0', expanded && 'bg-surface-2')}
                >
                  <span className="num pt-0.5 text-sm font-semibold text-muted">{i + 1}</span>
                  <span className="col-start-2 row-start-2 md:col-start-auto md:row-start-auto md:pr-3">
                    <TypeBadge e={e} />
                  </span>
                  <span className="col-start-2 row-start-1 min-w-0 md:col-start-auto md:row-start-auto">
                    <span className="block font-semibold leading-snug text-ink">{e.message}</span>
                    {(e.zone_metier || e.nom_champ || loc) && (
                      <span className="mt-1 block truncate text-xs text-muted">
                        {[e.zone_metier, e.nom_champ].filter(Boolean).join(' · ')}
                        {(e.zone_metier || e.nom_champ) && loc && ' · '}
                        {loc && <span className="font-mono">{loc}</span>}
                      </span>
                    )}
                  </span>
                  <ChevronDown className={clsx('col-start-3 row-start-1 mt-0.5 size-4 justify-self-end text-muted transition-transform duration-2 md:col-start-auto md:row-start-auto', expanded && 'rotate-180')} aria-hidden />
                </button>
                {expanded && (
                  <div id={`err-d-${i}`} className="border-t border-line bg-surface px-4 py-4 md:pl-[4rem] md:pr-[3.5rem] lg:pl-[16rem]">
                    <ErrorDetail e={e} />
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
