import { FileDown, Search } from 'lucide-react'
import { useState } from 'react'
import { LogoMark, Wordmark } from '@/components/brand/Logo'
import { ComplianceBadge, PriorityBadge } from '@/components/status/Status'
import { Badge, Button, Code } from '@/components/ui/core'
import { OffContract, Segmented, Switch } from '@/components/ui/overlays'

const COLORS: [string, string][] = [
  ['night', 'Bleu nuit · navigation'],
  ['ground', 'Fond'],
  ['surface', 'Surface'],
  ['surface-2', 'Surface secondaire'],
  ['line', 'Filet'],
  ['ink', 'Texte'],
  ['muted', 'Texte secondaire'],
  ['teal', 'Action principale'],
  ['ok', 'Conforme'],
  ['err', 'Non conforme'],
  ['neutral', 'Non évalué'],
  ['warn', 'Avertissement'],
  ['prio', 'Priorité d’examen'],
  ['chart-pos', 'Graphique : au-dessus'],
  ['chart-neg', 'Graphique : au-dessous'],
]

export default function DesignSystem() {
  const [seg, setSeg] = useState<'a' | 'b'>('a')
  const [sw, setSw] = useState(true)
  return (
    <div className="space-y-10">
      <header className="max-w-prose">
        <h2 className="text-2xl font-extrabold tracking-[-0.025em]">Système de conception</h2>
        <p className="mt-2 text-ink-2">Référence de travail du prototype : identité, jetons et états des composants. Basculez le thème pour vérifier chaque élément dans les deux modes.</p>
      </header>

      <section className="space-y-4" aria-labelledby="logo-t">
        <h3 id="logo-t" className="text-lg font-bold">
          Identité
        </h3>
        <div className="grid gap-4 md:grid-cols-3">
          <div className="panel flex flex-col items-center gap-4 p-6">
            <div className="flex items-center gap-3">
              <LogoMark size={44} />
              <Wordmark className="!text-xl" />
            </div>
            <p className="text-xs text-muted">Logo horizontal · marque contenue</p>
          </div>
          <div className="flex flex-col items-center gap-4 rounded-lg bg-night p-6">
            <div className="flex items-center gap-3">
              <LogoMark size={44} variant="reversed" />
              <Wordmark tone="night" className="!text-xl" />
            </div>
            <p className="text-xs text-night-muted">Version inversée, sur bleu nuit</p>
          </div>
          <div className="panel flex items-center justify-center gap-5 p-6 text-ink">
            <LogoMark size={44} variant="glyph" />
            <LogoMark size={44} variant="mono" />
            <span className="flex items-end gap-2">
              <LogoMark size={16} />
              <LogoMark size={24} />
              <LogoMark size={32} />
            </span>
          </div>
        </div>
        <div className="panel-quiet grid gap-4 p-5 text-sm md:grid-cols-2">
          <div>
            <p className="font-bold">Piste retenue : le « E » validé</p>
            <p className="mt-1 text-ink-2">Trois rails forment un E : les données structurées d’une facture. Le rail inférieur se prolonge en coche : la vérification. Lisible à 16 px, monochrome sans perte, aucune forme de sceau ou de label officiel.</p>
          </div>
          <div className="flex items-start gap-4">
            <img src="/brand/piste-a-feuillet.svg" alt="" width={44} height={44} className="rounded-md bg-surface p-1" />
            <div>
              <p className="font-bold">Piste écartée : le feuillet coché</p>
              <p className="mt-1 text-ink-2">Feuille à coin plié et coche. Juste, mais générique et proche des icônes de document : elle ne se distingue plus à petite taille.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="space-y-4" aria-labelledby="col-t">
        <h3 id="col-t" className="text-lg font-bold">
          Couleurs
        </h3>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {COLORS.map(([k, label]) => (
            <li key={k} className="panel overflow-hidden">
              <div className="h-14 border-b border-line" style={{ background: `var(--${k})` }} />
              <div className="p-3">
                <p className="text-sm font-semibold">{label}</p>
                <p className="font-mono text-2xs text-muted">--{k}</p>
              </div>
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">Toutes les paires texte/fond utilisées passent 4,5:1 dans les deux thèmes (contrôle calculé sur les jetons). Les contours de champs atteignent 3:1.</p>
      </section>

      <section className="space-y-4" aria-labelledby="type-t">
        <h3 id="type-t" className="text-lg font-bold">
          Typographie
        </h3>
        <div className="panel space-y-3 p-6">
          <p className="text-3xl font-extrabold tracking-[-0.03em]">Titre principal · 36 px</p>
          <p className="text-2xl font-extrabold tracking-[-0.025em]">Titre de page · 28 px</p>
          <p className="text-lg font-bold">Titre de section · 18 px</p>
          <p className="text-base">Texte courant · 15 px, interligne 1,6. Manrope, une famille pour toute l’interface.</p>
          <p className="text-sm text-muted">Texte secondaire · 13 px</p>
          <p className="num text-xl font-bold">1 017 705,88 € · 5 088 529,39 € · 0,502</p>
          <p>
            <Code>/Invoice/cac:LegalMonetaryTotal</Code> <span className="text-sm text-muted">JetBrains Mono, réservée au code, aux chemins et aux identifiants.</span>
          </p>
        </div>
      </section>

      <section className="space-y-4" aria-labelledby="cmp-t">
        <h3 id="cmp-t" className="text-lg font-bold">
          Composants et états
        </h3>
        <div className="panel space-y-6 p-6">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary" icon={<FileDown className="size-4" aria-hidden />}>
              Principal
            </Button>
            <Button>Secondaire</Button>
            <Button variant="ghost">Discret</Button>
            <Button variant="quiet">Lien d’action</Button>
            <Button variant="danger">Suppression</Button>
            <Button variant="primary" loading>
              Chargement
            </Button>
            <Button variant="primary" disabled>
              Désactivé
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ComplianceBadge status="COMPLIANT" />
            <ComplianceBadge status="NON_COMPLIANT" />
            <ComplianceBadge status="NOT_EVALUATED" />
            <PriorityBadge severity="HIGH" />
            <PriorityBadge severity="MEDIUM" />
            <PriorityBadge severity="REVIEW" />
            <PriorityBadge severity="LOW" />
            <Badge tone="warn">Confirmation requise</Badge>
            <OffContract>Exemple de marqueur de donnée absente du contrat de l’API.</OffContract>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            <label className="block">
              <span className="mb-1 block text-xs font-semibold text-ink-2">Champ</span>
              <span className="relative block">
                <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
                <input className="field pl-9" placeholder="Rechercher" />
              </span>
            </label>
            <div>
              <span className="mb-1 block text-xs font-semibold text-ink-2">Choix segmenté</span>
              <Segmented label="Exemple" value={seg} onChange={setSeg} options={[{ value: 'a', label: 'Graphique' }, { value: 'b', label: 'Tableau' }]} />
            </div>
            <Switch label="Interrupteur" description="Réglage de démonstration" checked={sw} onChange={setSw} />
          </div>
          <p className="text-xs text-muted">Survol : variation de fond en 120 ms. Focus clavier : contour teal de 2 px décalé de 2 px. Mouvements réduits : transitions coupées.</p>
        </div>
      </section>
    </div>
  )
}
