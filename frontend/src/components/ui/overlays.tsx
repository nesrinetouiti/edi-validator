import * as RDialog from '@radix-ui/react-dialog'
import * as RTabs from '@radix-ui/react-tabs'
import * as RTooltip from '@radix-ui/react-tooltip'
import clsx from 'clsx'
import { ChevronDown, Info, X } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

/* ---------------------------------------------------------------- Onglets */

export function Tabs({ value, onValueChange, items, children, label }: { value: string; onValueChange: (v: string) => void; items: { value: string; label: string; count?: number; hint?: string }[]; children: ReactNode; label: string }) {
  const list = useRef<HTMLDivElement>(null)
  const first = useRef(true)
  const [more, setMore] = useState(false)
  const measure = () => {
    const el = list.current
    if (el) setMore(el.scrollLeft + el.clientWidth < el.scrollWidth - 4)
  }
  useEffect(() => {
    measure()
    if (first.current) {
      first.current = false
      return
    }
    const el = list.current?.querySelector<HTMLElement>('[data-state=active]')
    const box = list.current
    if (el && box && typeof box.scrollTo === 'function') box.scrollTo({ left: el.offsetLeft - box.clientWidth / 2 + el.clientWidth / 2, behavior: 'smooth' })
  }, [value])
  return (
    <RTabs.Root value={value} onValueChange={onValueChange}>
      <div className="relative">
      <RTabs.List ref={list} onScroll={measure} aria-label={label} className="-mx-1 flex gap-1 overflow-x-auto border-b border-line px-1 [scrollbar-width:none]">
        {items.map((t) => (
          <RTabs.Trigger
            key={t.value}
            value={t.value}
            className={clsx(
              'group relative -mb-px flex h-11 shrink-0 cursor-pointer items-center gap-2 whitespace-nowrap rounded-t-md px-3 text-sm font-semibold text-muted transition-colors duration-1',
              'hover:text-ink data-[state=active]:text-ink',
              'after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:rounded-full after:bg-transparent data-[state=active]:after:bg-primary',
            )}
          >
            {t.label}
            {t.count !== undefined && (
              <span className="num rounded-full bg-surface-2 px-1.5 text-2xs font-bold text-ink-2 group-data-[state=active]:bg-primary-soft group-data-[state=active]:text-primary-ink">{t.count}</span>
            )}
            {t.hint && <span className="text-2xs font-medium text-muted">{t.hint}</span>}
          </RTabs.Trigger>
        ))}
      </RTabs.List>
      {more && <span aria-hidden className="pointer-events-none absolute inset-y-0 right-0 w-10 bg-gradient-to-l from-[var(--ground)] to-transparent" />}
      </div>
      {children}
    </RTabs.Root>
  )
}
export const TabPanel = ({ value, children }: { value: string; children: ReactNode }) => (
  <RTabs.Content value={value} className="enter pt-6 focus-visible:outline-none">
    {children}
  </RTabs.Content>
)

/* ---------------------------------------------------------------- Fenêtres */

export function Dialog({ open, onOpenChange, title, description, children, footer, wide, xl }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: ReactNode; children?: ReactNode; footer?: ReactNode; wide?: boolean; xl?: boolean }) {
  return (
    <RDialog.Root open={open} onOpenChange={onOpenChange}>
      <RDialog.Portal>
        <RDialog.Overlay className="fixed inset-0 z-50 bg-[var(--overlay)] data-[state=open]:animate-[enter_180ms_ease-out] motion-reduce:!animate-none" />
        <RDialog.Content
          className={clsx(
            'fixed left-1/2 top-1/2 z-50 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-line bg-surface shadow-pop focus-visible:outline-none',
            xl ? 'max-w-5xl' : wide ? 'max-w-2xl' : 'max-w-lg',
          )}
        >
          <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-5">
            <div>
              <RDialog.Title className="text-lg font-bold text-ink">{title}</RDialog.Title>
              {description && <RDialog.Description className="mt-1 text-sm text-muted">{description}</RDialog.Description>}
            </div>
            <RDialog.Close className="-m-1 grid size-9 shrink-0 cursor-pointer place-items-center rounded-md text-muted hover:bg-surface-2 hover:text-ink" aria-label="Fermer">
              <X className="size-4" />
            </RDialog.Close>
          </div>
          {children && <div className="px-6 py-5">{children}</div>}
          {footer && <div className="flex flex-wrap justify-end gap-2 border-t border-line bg-surface-2 px-6 py-4">{footer}</div>}
        </RDialog.Content>
      </RDialog.Portal>
    </RDialog.Root>
  )
}

/** Panneau latéral (simulation de démonstration). */
export function Sheet({ open, onOpenChange, title, description, children }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <RDialog.Root open={open} onOpenChange={onOpenChange}>
      <RDialog.Portal>
        <RDialog.Overlay className="fixed inset-0 z-50 bg-[var(--overlay)]" />
        <RDialog.Content className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-line bg-surface shadow-pop focus-visible:outline-none data-[state=open]:animate-[sheet_260ms_cubic-bezier(0.16,1,0.3,1)] motion-reduce:!animate-none">
          <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-5">
            <div>
              <RDialog.Title className="text-lg font-bold text-ink">{title}</RDialog.Title>
              {description && <RDialog.Description className="mt-1 text-sm text-muted">{description}</RDialog.Description>}
            </div>
            <RDialog.Close className="-m-1 grid size-9 shrink-0 cursor-pointer place-items-center rounded-md text-muted hover:bg-surface-2 hover:text-ink" aria-label="Fermer le panneau">
              <X className="size-4" />
            </RDialog.Close>
          </div>
          <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
        </RDialog.Content>
      </RDialog.Portal>
    </RDialog.Root>
  )
}

/* ---------------------------------------------------------------- Infobulles */

export function Tip({ content, children, side = 'top' }: { content: ReactNode; children: ReactNode; side?: 'top' | 'bottom' | 'left' | 'right' }) {
  return (
    <RTooltip.Root delayDuration={250}>
      <RTooltip.Trigger asChild>{children}</RTooltip.Trigger>
      <RTooltip.Portal>
        <RTooltip.Content side={side} sideOffset={6} collisionPadding={12} className="z-[60] max-w-xs rounded-md bg-night px-3 py-2 text-xs leading-relaxed text-night-ink shadow-pop">
          {content}
          <RTooltip.Arrow className="fill-[var(--night)]" />
        </RTooltip.Content>
      </RTooltip.Portal>
    </RTooltip.Root>
  )
}

export function InfoTip({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Tip content={children}>
      <button type="button" className="inline-grid size-6 cursor-help place-items-center rounded-full text-muted hover:bg-surface-2 hover:text-ink" aria-label={label}>
        <Info className="size-3.5" aria-hidden />
      </button>
    </Tip>
  )
}

/** Marque une donnée absente du contrat de l'API, affichée seulement pour la démonstration. */
export function OffContract({ children }: { children: ReactNode }) {
  return (
    <Tip content={children}>
      <button type="button" className="inline-flex h-5 cursor-help items-center rounded-xs border border-dashed border-warn-line px-1.5 text-2xs font-bold uppercase tracking-wide text-warn-ink" aria-label="Donnée hors contrat de l'API : explication">
        hors contrat
      </button>
    </Tip>
  )
}

/* ---------------------------------------------------------------- Divulgation */

export function Disclosure({ summary, children, defaultOpen = false, className }: { summary: ReactNode; children: ReactNode; defaultOpen?: boolean; className?: string }) {
  const [open, setOpen] = useState(defaultOpen)
  const id = useId()
  return (
    <div className={className}>
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)} className="group inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-md text-sm font-semibold text-ink-2 hover:text-ink">
        <ChevronDown className={clsx('size-4 transition-transform duration-2 ease-out', open ? 'rotate-0' : '-rotate-90')} aria-hidden />
        {summary}
      </button>
      <div id={id} hidden={!open} className="enter pt-2">
        {children}
      </div>
    </div>
  )
}

/* ---------------------------------------------------------------- Choix */

export function Segmented<T extends string>({ value, onChange, options, label, size = 'md', tone = 'default' }: { value: T; onChange: (v: T) => void; options: { value: T; label: string; icon?: ReactNode }[]; label: string; size?: 'sm' | 'md'; tone?: 'default' | 'night' }) {
  const night = tone === 'night'
  return (
    <div role="radiogroup" aria-label={label} className={clsx('inline-flex rounded-md border p-0.5', night ? 'border-night-line bg-night-2' : 'border-line bg-surface-2')}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          tabIndex={value === o.value ? 0 : -1}
          onClick={() => onChange(o.value)}
          onKeyDown={(e) => {
            const i = options.findIndex((x) => x.value === value)
            const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
            if (!step) return
            e.preventDefault()
            const next = options[(i + step + options.length) % options.length]
            onChange(next.value)
            ;(e.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role=radio]')[options.indexOf(next)])?.focus()
          }}
          className={clsx(
            'inline-flex cursor-pointer items-center gap-1.5 rounded-[5px] px-2.5 font-semibold transition-colors duration-1',
            size === 'sm' ? 'h-7 text-xs' : 'h-8 text-sm',
            value === o.value ? (night ? 'bg-night-3 text-night-ink' : 'bg-surface text-ink shadow-1') : night ? 'text-night-muted hover:text-night-ink' : 'text-muted hover:text-ink',
          )}
        >
          {o.icon}
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Switch({ checked, onChange, label, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; description?: string; disabled?: boolean }) {
  const id = useId()
  return (
    <div className={clsx('flex items-start justify-between gap-4 py-2.5', disabled && 'opacity-50')}>
      <div>
        <label htmlFor={id} className="text-sm font-semibold text-ink">
          {label}
        </label>
        {description && <p className="text-xs text-muted">{description}</p>}
      </div>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={clsx('relative mt-0.5 h-6 w-10 shrink-0 cursor-pointer rounded-full transition-colors duration-2 disabled:cursor-not-allowed', checked ? 'bg-primary' : 'bg-line-strong')}
      >
        <span className={clsx('absolute top-0.5 size-5 rounded-full bg-white shadow-1 transition-transform duration-2 ease-out', checked ? 'translate-x-[18px]' : 'translate-x-0.5')} />
      </button>
    </div>
  )
}
