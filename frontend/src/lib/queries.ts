import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '@/api/provider'
import { useDemo } from '@/demo/store'

/** Clé de cache liée à l'état de la simulation : un changement de réglage relit les données. */
function useStamp() {
  const entries = useDemo((s) => s.entries)
  const caps = useDemo((s) => s.caps)
  const mode = useDemo((s) => s.mode)
  const phase = useDemo((s) => s.session.phase)
  const fault = useDemo((s) => s.fault)
  return [entries.length, caps, mode, phase, fault]
}

export const useHealth = () => {
  const stamp = useStamp()
  return useQuery({ queryKey: ['health', stamp], queryFn: () => api.health(), placeholderData: keepPreviousData })
}
export const useInvoices = (page: number, size: number) => {
  const stamp = useStamp()
  return useQuery({ queryKey: ['invoices', page, size, stamp], queryFn: () => api.invoices({ page, size }), retry: false, placeholderData: keepPreviousData })
}
export const useReport = (id: string | undefined) => {
  const stamp = useStamp()
  return useQuery({ queryKey: ['report', id, stamp], queryFn: () => api.report(id!), enabled: !!id, retry: false, placeholderData: (prev, q) => (q?.queryKey[1] === id ? prev : undefined) })
}
export const useCorrections = (id: string | undefined, enabled: boolean) => {
  const stamp = useStamp()
  return useQuery({ queryKey: ['corrections', id, stamp], queryFn: () => api.corrections(id!), enabled: !!id && enabled, retry: false, placeholderData: (prev, q) => (q?.queryKey[1] === id ? prev : undefined) })
}
export const useComparison = (a: string | null, b: string | null) => {
  const stamp = useStamp()
  return useQuery({ queryKey: ['compare', a, b, stamp], queryFn: () => api.compare(a!, b!), enabled: !!a && !!b && a !== b, retry: false })
}

export async function saveDownload(kind: 'json' | 'pdf' | 'xml', id: string) {
  const { filename, blob } = await api.download(kind, id)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  return filename
}
