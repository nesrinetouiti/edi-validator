import { fileURLToPath } from 'node:url'

const HERE = fileURLToPath(new URL('.', import.meta.url)).split('\\').join('/')

/** @type {import('tailwindcss').Config} */
// Couleur de jeton compatible avec les modificateurs d'opacité (bg-ok-soft/50) grâce à color-mix.
const v = (name) => ({ opacityValue }) =>
  opacityValue === undefined || opacityValue === '1' ? `var(--${name})` : `color-mix(in srgb, var(--${name}) calc(${opacityValue} * 100%), transparent)`
const tone = (n) => ({ DEFAULT: v(n), soft: v(`${n}-soft`), ink: v(`${n}-ink`), line: v(`${n}-line`) })

export default {
  darkMode: ['selector', '[data-theme="dark"]'],
  // Chemins ancrés sur ce dossier : le serveur peut être lancé depuis un autre répertoire courant.
  content: [`${HERE}index.html`, `${HERE}src/**/*.{ts,tsx}`],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'Consolas', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
        xs: ['0.75rem', { lineHeight: '1.1rem' }],
        sm: ['0.8125rem', { lineHeight: '1.25rem' }],
        base: ['0.9375rem', { lineHeight: '1.5rem' }],
        md: ['1rem', { lineHeight: '1.55rem' }],
        lg: ['1.125rem', { lineHeight: '1.6rem' }],
        xl: ['1.375rem', { lineHeight: '1.8rem' }],
        '2xl': ['1.75rem', { lineHeight: '2.15rem' }],
        '3xl': ['2.25rem', { lineHeight: '2.6rem' }],
      },
      colors: {
        ground: v('ground'),
        surface: { DEFAULT: v('surface'), 2: v('surface-2'), 3: v('surface-3') },
        line: { DEFAULT: v('line'), strong: v('line-strong') },
        ink: { DEFAULT: v('ink'), 2: v('ink-2') },
        muted: v('muted'),
        night: { DEFAULT: v('night'), 2: v('night-2'), 3: v('night-3'), line: v('night-line'), ink: v('night-ink'), muted: v('night-muted'), accent: v('night-accent'), 'accent-hover': v('night-accent-hover'), 'on-accent': v('night-on-accent') },
        field: v('field-line'),
        primary: { DEFAULT: v('primary'), hover: v('primary-hover'), press: v('primary-press'), soft: v('primary-soft'), ink: v('primary-ink'), on: v('on-primary') },
        ok: tone('ok'),
        warn: tone('warn'),
        err: tone('err'),
        neutral: tone('neutral'),
        prio: tone('prio'),
        chart: { grid: v('chart-grid'), axis: v('chart-axis'), pos: v('chart-pos'), neg: v('chart-neg'), neutral: v('chart-neutral') },
      },
      // Inter n'est chargée qu'en 400–700 : « extrabold » reste au gras réel.
      fontWeight: { extrabold: '700' },
      borderRadius: { xs: 'var(--radius-xs)', sm: 'var(--radius-sm)', md: 'var(--radius-md)', lg: 'var(--radius-lg)', xl: 'var(--radius-xl)' },
      boxShadow: { 1: 'var(--shadow-1)', pop: 'var(--shadow-pop)' },
      transitionTimingFunction: { out: 'var(--ease-out)', 'in-out': 'var(--ease-in-out)' },
      transitionDuration: { 1: 'var(--dur-1)', 2: 'var(--dur-2)', 3: 'var(--dur-3)' },
      maxWidth: { page: '76rem', prose: '42rem' },
    },
  },
  plugins: [],
}
