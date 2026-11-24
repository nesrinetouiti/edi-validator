import clsx from 'clsx'

/**
 * Marque EDI Validator : un « E » de trois rails (les données structurées) dont le rail inférieur se prolonge en
 * coche de validation. Variantes : contenue (pastille bleu nuit), glyphe seul, monochrome.
 */
export function LogoMark({ variant = 'contained', size = 32, className, title }: { variant?: 'contained' | 'glyph' | 'mono' | 'reversed'; size?: number; className?: string; title?: string }) {
  const rails = variant === 'reversed' || variant === 'contained' ? 'var(--brand-ivory)' : variant === 'mono' ? 'currentColor' : 'var(--ink)'
  const check = variant === 'mono' ? 'currentColor' : variant === 'contained' || variant === 'reversed' ? 'var(--brand-teal)' : 'var(--primary)'
  return (
    <svg viewBox="0 0 32 32" width={size} height={size} className={clsx('shrink-0', className)} role={title ? 'img' : undefined} aria-hidden={title ? undefined : true} aria-label={title}>
      {variant === 'contained' && (
        <>
          <rect width="32" height="32" rx="8" fill="var(--brand-night)" />
          <rect x=".5" y=".5" width="31" height="31" rx="7.5" fill="none" stroke="var(--brand-edge)" />
        </>
      )}
      <g fill="none" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.6">
        <path d="M22.5 8.5h-12v15H14M10.5 16H18.5" stroke={rails} />
        <path d="m14 23.5 3 3 7.5-8.5" stroke={check} />
      </g>
    </svg>
  )
}

export function Wordmark({ className, tone = 'ink' }: { className?: string; tone?: 'ink' | 'night' }) {
  return (
    <span className={clsx('font-sans text-md leading-none tracking-[-0.02em]', tone === 'night' ? 'text-night-ink' : 'text-ink', className)}>
      <span className="font-extrabold">EDI</span> <span className="font-semibold">Validator</span>
    </span>
  )
}

export function Logo({ tone = 'ink', size = 30 }: { tone?: 'ink' | 'night'; size?: number }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark size={size} variant="contained" />
      <Wordmark tone={tone} />
    </span>
  )
}
