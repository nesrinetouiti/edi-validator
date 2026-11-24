import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import clsx from 'clsx'
import { Loader2 } from 'lucide-react'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'quiet'
type Size = 'sm' | 'md' | 'lg'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-primary text-primary-on hover:bg-primary-hover active:bg-primary-press shadow-1',
  secondary: 'bg-surface text-ink border border-line-strong hover:border-ink-2 hover:bg-surface-2 active:bg-surface-3',
  ghost: 'text-ink-2 hover:bg-surface-2 hover:text-ink active:bg-surface-3',
  danger: 'bg-err text-white hover:brightness-95 active:brightness-90 dark:text-ground',
  quiet: 'text-primary-ink dark:text-primary hover:bg-primary-soft active:brightness-95',
}
const SIZES: Record<Size, string> = {
  sm: 'h-8 px-3 text-sm gap-1.5 rounded-md',
  md: 'h-10 px-4 text-sm gap-2 rounded-md',
  lg: 'h-12 px-5 text-md gap-2.5 rounded-lg',
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
  loading?: boolean
  icon?: ReactNode
  iconRight?: ReactNode
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'secondary', size = 'md', loading, icon, iconRight, className, children, disabled, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type="button"
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={clsx(
        'inline-flex shrink-0 cursor-pointer select-none items-center justify-center whitespace-nowrap font-semibold transition-[background-color,border-color,color,box-shadow,filter] duration-1 ease-out',
        'disabled:cursor-not-allowed disabled:opacity-45 disabled:shadow-none',
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
      {iconRight}
    </button>
  )
})

export type Tone = 'ok' | 'err' | 'warn' | 'neutral' | 'prio' | 'primary' | 'plain'
const TONES: Record<Tone, string> = {
  ok: 'bg-ok-soft text-ok-ink border-ok-line',
  err: 'bg-err-soft text-err-ink border-err-line',
  warn: 'bg-warn-soft text-warn-ink border-warn-line',
  neutral: 'bg-neutral-soft text-neutral-ink border-neutral-line',
  prio: 'bg-prio-soft text-prio-ink border-prio-line',
  primary: 'bg-primary-soft text-primary-ink border-transparent',
  plain: 'bg-surface-2 text-ink-2 border-line',
}

export function Badge({ tone = 'plain', icon, children, className, size = 'md' }: { tone?: Tone; icon?: ReactNode; children: ReactNode; className?: string; size?: 'sm' | 'md' | 'lg' }) {
  return (
    <span
      className={clsx(
        'inline-flex max-w-full items-center gap-1.5 rounded-sm border font-semibold',
        size !== 'lg' && 'whitespace-nowrap',
        size === 'sm' && 'h-6 px-2 text-xs',
        size === 'md' && 'h-7 px-2.5 text-sm',
        size === 'lg' && 'min-h-9 px-3.5 py-1 text-base leading-snug',
        TONES[tone],
        className,
      )}
    >
      {icon}
      <span className={size === 'lg' ? undefined : 'truncate'}>{children}</span>
    </span>
  )
}

/** Code technique secondaire : règle, chemin, balise. Jamais l'information principale. */
export function Code({ children, className }: { children: ReactNode; className?: string }) {
  return <code className={clsx('rounded-xs bg-surface-2 px-1.5 py-0.5 font-mono text-xs text-ink-2 [overflow-wrap:anywhere]', className)}>{children}</code>
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded-xs border border-line-strong bg-surface px-1.5 font-mono text-2xs text-muted">{children}</kbd>
}

export function Section({ title, description, actions, children, className, id, headingLevel = 2 }: { title: ReactNode; description?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; id?: string; headingLevel?: 2 | 3 }) {
  const H = headingLevel === 2 ? 'h2' : 'h3'
  return (
    <section id={id} className={clsx('panel', className)} aria-labelledby={id ? `${id}-t` : undefined}>
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <H id={id ? `${id}-t` : undefined} className="text-md font-bold">
            {title}
          </H>
          {description && <p className="mt-0.5 max-w-prose text-sm text-muted">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </header>
      <div className="p-5">{children}</div>
    </section>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx('animate-pulse rounded-md bg-surface-3 motion-reduce:animate-none', className)} aria-hidden />
}

export function Meter({ value, max, tone = 'primary', label }: { value: number; max: number; tone?: 'primary' | 'ok' | 'err' | 'neutral'; label: string }) {
  const pct = max ? Math.min(100, (value / max) * 100) : 0
  const color = { primary: 'bg-primary', ok: 'bg-ok', err: 'bg-err', neutral: 'bg-neutral' }[tone]
  return (
    <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={value} className="h-1.5 w-full overflow-hidden rounded-full bg-surface-3">
      <div className={clsx('h-full rounded-full', color)} style={{ width: `${pct}%` }} />
    </div>
  )
}
