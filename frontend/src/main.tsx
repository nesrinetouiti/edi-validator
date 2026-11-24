import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TooltipProvider } from '@radix-ui/react-tooltip'
import { Toaster } from 'sonner'
import App from './App'
import { applyTheme, type ThemePref } from './lib/theme'
import './index.css'

let pref: ThemePref = 'system'
try {
  const v = localStorage.getItem('edi-theme')
  if (v === 'light' || v === 'dark' || v === 'system') pref = v
} catch {
  /* préférence indisponible */
}
applyTheme(pref)


const queryClient = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, staleTime: 0 } } })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <App />
        <Toaster position="bottom-right" closeButton toastOptions={{ className: '!bg-surface !text-ink !border-line !font-sans' }} />
      </TooltipProvider>
    </QueryClientProvider>
  </StrictMode>,
)
