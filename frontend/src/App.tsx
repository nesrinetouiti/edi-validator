import { Route, Routes, useLocation, Link } from 'react-router-dom'
import { Shell } from '@/components/layout/Shell'
import Dashboard from '@/pages/Dashboard'
import NewValidation from '@/pages/NewValidation'
import Report from '@/pages/Report'
import History from '@/pages/History'
import Compare from '@/pages/Compare'
import Sources from '@/pages/Sources'
import DesignSystem from '@/pages/DesignSystem'
import { EmptyState } from '@/components/feedback/States'
import { useEffect } from 'react'
import { isDemo } from '@/api/provider'
import Visitor from '@/pages/Visitor'

const TITLES: [RegExp, string, string][] = [
  [/^\/$/, 'Tableau de bord', 'Tableau de bord'],
  [/^\/valider/, 'Nouvelle validation', 'Valider'],
  [/^\/rapports\//, 'Résultat de validation', 'Résultat'],
  [/^\/historique/, 'Historique', 'Historique'],
  [/^\/comparer/, 'Comparer des documents', 'Comparer'],
  [/^\/sources/, 'Sources et référentiels', 'Sources'],
  [/^\/design-system/, 'Système de conception', 'Conception'],
]

/** Service réel : une seule page pour le visiteur. La démonstration (VITE_USE_DEMO=true) garde le prototype multipage. */
export default function App() {
  return isDemo ? <DemoApp /> : <Visitor />
}

function DemoApp() {
  const { pathname } = useLocation()
  const match = TITLES.find(([r]) => r.test(pathname))
  const title = match?.[1] ?? 'Page introuvable'
  const short = match?.[2] ?? 'Introuvable'
  useEffect(() => {
    document.title = `${title} · EDI Validator`
    window.scrollTo(0, 0)
  }, [title, pathname])
  return (
    <Shell title={title} short={short}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/valider" element={<NewValidation />} />
        <Route path="/rapports/:id" element={<Report />} />
        <Route path="/historique" element={<History />} />
        <Route path="/comparer" element={<Compare />} />
        <Route path="/sources" element={<Sources />} />
        <Route path="/design-system" element={<DesignSystem />} />
        <Route
          path="*"
          element={
            <EmptyState title="Cette page n’existe pas" action={<Link to="/" className="link text-sm font-semibold">Revenir au tableau de bord</Link>}>
              L’adresse demandée ne correspond à aucune page de l’application.
            </EmptyState>
          }
        />
      </Routes>
    </Shell>
  )
}
