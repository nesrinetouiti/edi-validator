import { useEffect, useSyncExternalStore } from 'react'

export type ThemePref = 'light' | 'dark' | 'system'
const KEY = 'edi-theme'

function read(): ThemePref {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' || v === 'system' ? v : 'system'
  } catch {
    return 'system'
  }
}

export function resolve(pref: ThemePref): 'light' | 'dark' {
  if (pref !== 'system') return pref
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function applyTheme(pref: ThemePref) {
  const root = document.documentElement
  root.classList.add('theme-switching')
  root.dataset.theme = resolve(pref)
  window.setTimeout(() => root.classList.remove('theme-switching'), 260)
}

/* Préférence partagée par tous les sélecteurs de thème de la page (barre latérale, menu mobile). */
let current: ThemePref | null = null
const listeners = new Set<() => void>()

function get(): ThemePref {
  if (current === null) current = read()
  return current
}

function set(pref: ThemePref) {
  current = pref
  try {
    localStorage.setItem(KEY, pref)
  } catch {
    /* stockage indisponible : la préférence reste valable pour l'onglet */
  }
  applyTheme(pref)
  listeners.forEach((l) => l())
}

function subscribe(l: () => void) {
  listeners.add(l)
  return () => listeners.delete(l)
}

/** Préférence Clair / Sombre / Système. Seule donnée conservée dans le navigateur (aucun secret, aucune facture). */
export function useTheme() {
  const pref = useSyncExternalStore(subscribe, get, get)
  useEffect(() => {
    if (pref !== 'system') return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const on = () => applyTheme('system')
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [pref])
  return [pref, set] as const
}
