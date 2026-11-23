import clsx from 'clsx'
import { BookOpenText, Columns2, FileUp, History, LayoutDashboard, Menu, Monitor, Moon, Sun, FlaskConical } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Logo, LogoMark } from '@/components/brand/Logo'
import { Segmented, Sheet } from '@/components/ui/overlays'
import { useTheme, type ThemePref } from '@/lib/theme'
import { SessionChip, SessionGate } from './Session'
import { DemoPanel } from './DemoPanel'
import { useDemo } from '@/demo/store'

export const NAV = [
  { to: '/', label: 'Tableau de bord', short: 'Accueil', icon: LayoutDashboard },
  { to: '/valider', label: 'Nouvelle validation', short: 'Valider', icon: FileUp },
  { to: '/historique', label: 'Historique', short: 'Historique', icon: History },
  { to: '/comparer', label: 'Comparer des documents', short: 'Comparer', icon: Columns2 },
  { to: '/sources', label: 'Sources et référentiels', short: 'Sources', icon: BookOpenText },
]

const THEMES: { value: ThemePref; label: string; icon: ReactNode }[] = [
  { value: 'light', label: 'Clair', icon: <Sun className="size-3.5" aria-hidden /> },
  { value: 'dark', label: 'Sombre', icon: <Moon className="size-3.5" aria-hidden /> },
  { value: 'system', label: 'Système', icon: <Monitor className="size-3.5" aria-hidden /> },
]

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Navigation principale" className="flex flex-col gap-0.5">
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          onClick={onNavigate}
          className={({ isActive }) =>
            clsx(
              'group relative flex h-10 items-center gap-3 rounded-md px-3 text-sm font-semibold transition-colors duration-1',
              isActive ? 'bg-night-3 text-night-ink' : 'text-night-muted hover:bg-night-2 hover:text-night-ink',
            )
          }
        >
          {({ isActive }) => (
            <>
              <span aria-hidden className={clsx('absolute left-0 top-2 h-6 w-[3px] rounded-r-full transition-colors', isActive ? 'bg-night-accent' : 'bg-transparent')} />
              <Icon className="size-[18px] shrink-0" strokeWidth={1.8} aria-hidden />
              {label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

function DemoBadge({ onOpen }: { onOpen: () => void }) {
  return (
    <button type="button" onClick={onOpen} className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border border-dashed border-warn-line bg-warn-soft px-2.5 text-xs font-bold text-warn-ink transition-colors hover:brightness-[0.97]">
      <FlaskConical className="size-3.5" aria-hidden />
      <span className="hidden sm:inline">Prototype · </span>Démo
    </button>
  )
}

export function Shell({ title, short, children }: { title: string; short: string; children: ReactNode }) {
  const [theme, setTheme] = useTheme()
  const [menu, setMenu] = useState(false)
  const [demoOpen, setDemoOpen] = useState(false)
  const mode = useDemo((s) => s.mode)
  const phase = useDemo((s) => s.session.phase)
  const loc = useLocation()
  const gated = mode === 'public' && phase !== 'active' && !['/sources', '/design-system'].includes(loc.pathname)

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15.5rem_1fr]">
      <a href="#contenu" className="sr-only z-[70] rounded-md bg-teal px-4 py-2 font-semibold text-teal-on focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Aller au contenu
      </a>

      {/* Navigation latérale (ordinateur) */}
      <div className="hidden border-r border-night-line bg-night lg:block">
      <aside className="sticky top-0 flex h-dvh flex-col px-3 pb-4 pt-5">
        <Link to="/" className="mb-7 flex items-center rounded-md px-2 py-1" aria-label="EDI Validator, tableau de bord">
          <Logo tone="night" />
        </Link>
        <SideNav />
        <div className="mt-auto space-y-3">
          <Link to="/valider" className="flex h-10 items-center justify-center gap-2 rounded-md bg-night-accent text-sm font-bold text-night-on-accent transition-colors hover:bg-night-accent-hover">
            <FileUp className="size-4" aria-hidden />
            Valider un document
          </Link>
          <div className="rounded-lg border border-night-line px-3 py-3 text-xs leading-relaxed text-night-muted">
            <p className="font-semibold text-night-ink">{mode === 'public' ? 'Session anonyme' : 'Mode local'}</p>
            {mode === 'public' ? (
              <p>Vos validations ne sont visibles que dans ce navigateur, pendant la session. Aucun compte n’est créé.</p>
            ) : (
              <p>Service sur ce poste, sans session. Fichiers jusqu’à 120 Mio.</p>
            )}
          </div>
        </div>
      </aside>
      </div>

      <div className="flex min-w-0 flex-col">
        {/* Barre supérieure */}
        <header className="sticky top-0 z-40 border-b border-line bg-[color-mix(in_srgb,var(--ground)_88%,transparent)] backdrop-blur-[6px]">
          <div className="mx-auto flex h-16 max-w-page items-center gap-3 px-4 sm:px-6 lg:px-8">
            <Link to="/" className="lg:hidden" aria-label="EDI Validator, tableau de bord">
              <LogoMark size={30} />
            </Link>
            <h1 className="min-w-0 flex-1 truncate text-lg font-bold">
              <span className="sm:hidden">{short}</span>
              <span className="hidden sm:inline">{title}</span>
            </h1>
            <DemoBadge onOpen={() => setDemoOpen(true)} />
            <div className="hidden sm:block">
              <SessionChip />
            </div>
            <div className="hidden xl:block">
              <Segmented label="Thème de l’interface" value={theme} onChange={setTheme} options={THEMES} size="sm" />
            </div>
            <button type="button" onClick={() => setMenu(true)} className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-line-strong px-3 text-sm font-semibold text-ink-2 hover:bg-surface-2 xl:hidden">
              <Menu className="size-4" aria-hidden />
              <span className="hidden sm:inline">Menu</span>
              <span className="sr-only sm:hidden">Menu</span>
            </button>
          </div>
        </header>

        <main id="contenu" className="mx-auto w-full max-w-page flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8">
          {gated ? <SessionGate /> : children}
        </main>

        <footer className="border-t border-line">
          <div className="mx-auto flex max-w-page flex-col gap-3 px-4 py-6 pb-24 text-xs text-muted sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8 lg:pb-6">
            <p>
              Référentiels : AIFE · EN 16931 · Peppol BIS Billing 3.0 · OASIS UBL 2.1 · UN/CEFACT CII D16B —{' '}
              <Link to="/sources" className="link">
                sources et portée des contrôles
              </Link>
            </p>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="inline-flex items-center gap-1.5 font-semibold text-warn-ink">
                <FlaskConical className="size-3.5" aria-hidden /> Prototype : données de démonstration, aucun appel au service
              </span>
              <Link to="/design-system" className="link">
                Système de conception
              </Link>
            </p>
          </div>
        </footer>
      </div>

      {/* Navigation basse (mobile et tablette) */}
      <nav aria-label="Navigation principale" className="fixed inset-x-0 bottom-0 z-40 border-t border-night-line bg-night pb-[env(safe-area-inset-bottom)] lg:hidden">
        <ul className="mx-auto grid max-w-xl grid-cols-5">
          {NAV.map(({ to, short, icon: Icon }) => (
            <li key={to}>
              <NavLink to={to} end={to === '/'} className={({ isActive }) => clsx('flex h-16 flex-col items-center justify-center gap-1 text-[0.6875rem] font-semibold', isActive ? 'text-night-ink' : 'text-night-muted')}>
                {({ isActive }) => (
                  <>
                    <span className={clsx('grid h-7 w-12 place-items-center rounded-full transition-colors', isActive && 'bg-night-3')}>
                      <Icon className={clsx('size-[18px]', isActive && 'text-night-accent')} strokeWidth={1.8} aria-hidden />
                    </span>
                    {short}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <Sheet open={menu} onOpenChange={setMenu} title="Menu" description="Navigation, thème et session.">
        <div className="space-y-6">
          <div className="rounded-lg bg-night p-2">
            <SideNav onNavigate={() => setMenu(false)} />
          </div>
          <div className="sm:hidden">
            <p className="label-caps mb-2">Session</p>
            <SessionChip />
          </div>
          <div>
            <p className="label-caps mb-2">Thème</p>
            <Segmented label="Thème de l’interface" value={theme} onChange={setTheme} options={THEMES} />
          </div>
          <button type="button" onClick={() => { setMenu(false); setDemoOpen(true) }} className="link text-sm font-semibold">
            Ouvrir le panneau de simulation
          </button>
        </div>
      </Sheet>

      <DemoPanel open={demoOpen} onOpenChange={setDemoOpen} />
    </div>
  )
}
