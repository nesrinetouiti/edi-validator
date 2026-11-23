const nf2 = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const nf0 = new Intl.NumberFormat('fr-FR')

export const money = (v: number | string | null | undefined, currency = 'EUR') =>
  v === null || v === undefined || v === '' ? '—' : `${nf2.format(Number(v))} ${currency === 'EUR' ? '€' : currency}`
export const num = (v: number | null | undefined, digits = 2) =>
  v === null || v === undefined ? '—' : new Intl.NumberFormat('fr-FR', { maximumFractionDigits: digits }).format(v)
export const int = (v: number) => nf0.format(v)
export const signed = (v: number, digits = 2) => (v > 0 ? '+' : v < 0 ? '−' : '') + num(Math.abs(v), digits)

export function dateTime(iso: string) {
  const d = new Date(iso.endsWith('Z') ? iso.slice(0, -1) : iso)
  return d.toLocaleString('fr-FR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }).replace(',', ' ·')
}
export function dateLong(iso: string) {
  const d = new Date(iso.endsWith('Z') ? iso.slice(0, -1) : iso)
  return d.toLocaleString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
export function time(iso: string) {
  return new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}
export const shortHash = (h?: string | null) => (h ? `${h.slice(0, 8)}…${h.slice(-4)}` : '—')
export const bytes = (n: number) => (n < 1024 ? `${n} o` : n < 1024 * 1024 ? `${num(n / 1024, 1)} Kio` : `${num(n / 1024 / 1024, 1)} Mio`)
