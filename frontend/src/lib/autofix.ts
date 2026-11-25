import type { ReportError } from '@/api/contracts'

/**
 * Correction de contenu préparée dans le navigateur, uniquement à partir de ce que le service a établi :
 * la balise, la valeur lue (`valeur_recue`) et la valeur attendue (`valeur_attendue`) d'une règle métier.
 * Seules les valeurs numériques sont remplacées, et seulement quand l'élément est retrouvé sans ambiguïté.
 * Le fichier obtenu est un candidat : il est renvoyé au service, dont la revalidation complète fait foi.
 */

export interface Fix {
  /** Numéro de ligne (1…n) dans le fichier d'origine. */
  line: number
  before: string
  after: string
  tag: string
  from: string
  to: string
}

export type FixPlan = { fix: Fix } | { reason: 'structure' | 'no-value' | 'not-found' | 'conflict' } | { reason: 'consequence'; of: number }

const NUMBER = /^[+-]?\d+(?:\.\d+)?$/

/** Nom local de l'élément visé : `cbc:TaxAmount (TaxSubtotal)` → TaxAmount ; `/rsm:…/ram:GrandTotalAmount` → GrandTotalAmount. */
export function localName(tag: string | null | undefined): string | null {
  if (!tag) return null
  const last = tag.replace(/\(.*?\)/g, ' ').trim().split(/[\s/]+/).filter(Boolean).pop()
  if (!last) return null
  const name = last.replace(/\[.*?\]/g, '').replace(/^@/, '').split(':').pop() ?? ''
  return /^[A-Za-z_][\w.-]*$/.test(name) ? name : null
}

function format(expected: string, original: string) {
  const decimals = original.includes('.') ? original.split('.')[1].length : 0
  const fixed = Number(expected).toFixed(decimals)
  return Number(fixed) === Number(expected) ? fixed : expected
}

export function escape(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

export function planFix(lines: string[], e: ReportError): FixPlan {
  if (e.niveau !== 'REGLE METIER') return { reason: 'structure' }
  const expected = e.valeur_attendue?.trim()
  const received = e.valeur_recue?.trim()
  if (!expected || !NUMBER.test(expected)) return { reason: 'no-value' }
  if (!received || !NUMBER.test(received)) return { reason: 'no-value' }
  const name = localName(e.balise_xml)
  if (!name) return { reason: 'not-found' }
  const element = new RegExp(`(<(?:[\\w.-]+:)?${escape(name)}(?:\\s[^>]*)?>)\\s*([+-]?\\d+(?:\\.\\d+)?)\\s*(</)`, 'g')

  const hits: { line: number; value: string; index: number; open: string }[] = []
  lines.forEach((text, i) => {
    for (const m of text.matchAll(element)) if (Number(m[2]) === Number(received)) hits.push({ line: i, value: m[2], index: m.index!, open: m[1] })
  })
  // Ligne indiquée par le service d'abord ; sinon une occurrence unique dans tout le fichier.
  const onLine = e.ligne ? hits.filter((h) => h.line === e.ligne! - 1) : []
  const near = e.ligne ? hits.filter((h) => Math.abs(h.line - (e.ligne! - 1)) <= 3) : []
  // Plusieurs occurrences de la même valeur : le chemin donné par le service (balise parente) départage.
  const inParent = (() => {
    const path = e.balise_xml ? segmentsOf(e.balise_xml) : []
    if (!e.ligne || path.length < 2) return []
    const parent = path[path.length - 2].split(':').pop()!
    const start = findParent(lines, e.ligne, parent)
    if (start === null) return []
    const end = blockEnd(lines, start, parent)
    return hits.filter((h) => h.line > start && h.line <= end)
  })()
  const hit =
    onLine.length === 1 ? onLine[0] : onLine.length === 0 && hits.length === 1 ? hits[0] : onLine.length === 0 && near.length === 1 ? near[0] : inParent.length === 1 ? inParent[0] : null
  if (!hit) return { reason: 'not-found' }

  const before = lines[hit.line]
  const start = hit.index + hit.open.length
  const valueAt = before.indexOf(hit.value, start)
  const to = format(expected, hit.value)
  const after = before.slice(0, valueAt) + to + before.slice(valueAt + hit.value.length)
  return { fix: { line: hit.line + 1, before, after, tag: name, from: hit.value, to } }
}

/**
 * Deux règles peuvent se contredire : l'une veut porter A de 40 à 45, l'autre B de 45 à 40 (le total et sa ventilation).
 * La correction appuyée par le plus d'erreurs est retenue ; l'autre erreur en est la conséquence et disparaît avec elle.
 * À égalité, aucune des deux n'est appliquée : le choix revient au visiteur.
 */
export function resolvePlans(plans: FixPlan[]): FixPlan[] {
  const out = [...plans]
  const at = (i: number) => {
    const p = out[i]
    return 'fix' in p ? p.fix : null
  }
  const site = (f: Fix) => `${f.line}|${f.from}|${f.to}`
  const votes = new Map<string, number>()
  plans.forEach((p) => 'fix' in p && votes.set(site(p.fix), (votes.get(site(p.fix)) ?? 0) + 1))
  for (let i = 0; i < out.length; i++) {
    const a = at(i)
    if (!a) continue
    for (let j = 0; j < out.length; j++) {
      const b = at(j)
      if (b && b.line === a.line && b.after !== a.after) {
        out[i] = { reason: 'conflict' }
        out[j] = { reason: 'conflict' }
        break
      }
      if (!b || b.line === a.line || Number(a.from) !== Number(b.to) || Number(a.to) !== Number(b.from)) continue
      const va = votes.get(site(a)) ?? 0
      const vb = votes.get(site(b)) ?? 0
      if (va === vb) {
        out.forEach((p, k) => 'fix' in p && (site(p.fix) === site(a) || site(p.fix) === site(b)) && (out[k] = { reason: 'conflict' }))
      } else {
        const [keep, drop] = va > vb ? [a, b] : [b, a]
        const owner = out.findIndex((p) => 'fix' in p && site(p.fix) === site(keep))
        out.forEach((p, k) => 'fix' in p && site(p.fix) === site(drop) && (out[k] = { reason: 'consequence', of: owner }))
      }
    }
  }
  return out
}

export function splitLines(text: string) {
  return text.split(/\r?\n/)
}

/** Applique les corrections retenues (une seule par ligne ; deux corrections contradictoires sont écartées). */
export function applyFixes(text: string, fixes: Fix[]) {
  const eol = text.includes('\r\n') ? '\r\n' : '\n'
  const lines = splitLines(text)
  const byLine = new Map<number, Fix>()
  for (const f of fixes) {
    const other = byLine.get(f.line)
    if (other && other.after !== f.after) byLine.delete(f.line)
    else byLine.set(f.line, f)
  }
  for (const f of byLine.values()) if (lines[f.line - 1] === f.before) lines[f.line - 1] = f.after
  return { text: lines.join(eol), applied: byLine.size }
}

export function correctedName(name: string) {
  return /\.xml$/i.test(name) ? name.replace(/\.xml$/i, '.corrige.xml') : `${name}.corrige.xml`
}

/** Partie modifiée d'une ligne : ce qui reste après le début et la fin communs aux deux versions. */
export function changedSpan(a: string, b: string): [number, number] {
  let p = 0
  while (p < a.length && p < b.length && a[p] === b[p]) p++
  let q = 0
  while (q < a.length - p && q < b.length - p && a[a.length - 1 - q] === b[b.length - 1 - q]) q++
  return [p, q]
}

/* ------------------------------------------------------------------ suggestions de l'éditeur */

export const open = (name: string) => new RegExp(`<(?:[\\w.-]+:)?${escape(name)}(?=[\\s>/])`)
export const segmentsOf = (path: string) => path.split('/').filter(Boolean).map((s) => s.replace(/\[.*?\]/g, ''))

/** Fin du bloc qui s'ouvre à la ligne `start` (indices 0…n-1), en comptant les balises de même nom. */
export function blockEnd(lines: string[], start: number, name: string) {
  const o = new RegExp(`<(?:[\\w.-]+:)?${escape(name)}(?=[\\s>])(?![^>]*/>)`, 'g')
  const c = new RegExp(`</(?:[\\w.-]+:)?${escape(name)}\\s*>`, 'g')
  let depth = 0
  for (let i = start; i < lines.length; i++) {
    depth += (lines[i].match(o) ?? []).length - (lines[i].match(c) ?? []).length
    if (depth <= 0) return i
  }
  return lines.length - 1
}

export const indentOf = (l: string) => l.match(/^\s*/)![0]

/** Bloc parent du chemin désigné, retrouvé à partir de la ligne que le service indique (indices 0…n-1). */
export function findParent(lines: string[], ligne: number, parent: string): number | null {
  const at = ligne - 1
  const anchor = lines[at]?.match(/<(?:([\w.-]+):)?([\w.-]+)(?=[\s>])/)
  if (!anchor) return null
  if (anchor[2] === parent) return at
  const end = blockEnd(lines, at, anchor[2])
  const hits: number[] = []
  for (let i = at; i <= end; i++) if (open(parent).test(lines[i])) hits.push(i)
  return hits.length === 1 ? hits[0] : null
}
