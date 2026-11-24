import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '@/api/provider'

export const useHealth = () => {
  return useQuery({ queryKey: ['health'], queryFn: () => api.health(), placeholderData: keepPreviousData })
}
export const useInvoices = (page: number, size: number) => {
  return useQuery({ queryKey: ['invoices', page, size], queryFn: () => api.invoices({ page, size }), retry: false, placeholderData: keepPreviousData })
}
export const useReport = (id: string | undefined) => {
  return useQuery({ queryKey: ['report', id], queryFn: () => api.report(id!), enabled: !!id, retry: false, placeholderData: (prev, q) => (q?.queryKey[1] === id ? prev : undefined) })
}
export const useCorrections = (id: string | undefined, enabled: boolean) => {
  return useQuery({ queryKey: ['corrections', id], queryFn: () => api.corrections(id!), enabled: !!id && enabled, retry: false, placeholderData: (prev, q) => (q?.queryKey[1] === id ? prev : undefined) })
}
export const useComparison = (a: string | null, b: string | null) => {
  return useQuery({ queryKey: ['compare', a, b], queryFn: () => api.compare(a!, b!), enabled: !!a && !!b && a !== b, retry: false })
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
