import { Check, Copy, Download, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '@/api/provider'
import { ErrorState } from '@/components/feedback/States'
import { Button, Skeleton } from '@/components/ui/core'
import { Dialog } from '@/components/ui/overlays'

type Kind = 'pdf' | 'json'

interface Loaded {
  filename: string
  url: string
  text?: string
}

/** Affiche le rapport PDF ou JSON fourni par le service dans une fenêtre, avec téléchargement à la demande. */
export function ReportViewer({ kind, reportId, open, onOpenChange }: { kind: Kind; reportId: string; open: boolean; onOpenChange: (o: boolean) => void }) {
  const [data, setData] = useState<Loaded | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [attempt, setAttempt] = useState(0)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!open) return
    let cancelled = false
    let url: string | null = null
    setData(null)
    setError(null)
    api
      .download(kind, reportId)
      .then(async ({ filename, blob }) => {
        const typed = new Blob([blob], { type: kind === 'pdf' ? 'application/pdf' : 'application/json' })
        url = URL.createObjectURL(typed)
        let text: string | undefined
        if (kind === 'json') {
          const raw = await blob.text()
          try {
            text = JSON.stringify(JSON.parse(raw), null, 2)
          } catch {
            text = raw
          }
        }
        if (cancelled) URL.revokeObjectURL(url)
        else setData({ filename, url, text })
      })
      .catch((e) => !cancelled && setError(e))
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [open, kind, reportId, attempt])

  function save() {
    if (!data) return
    const a = document.createElement('a')
    a.href = data.url
    a.download = data.filename
    a.click()
  }

  const title = kind === 'pdf' ? 'Rapport PDF' : 'Rapport JSON'
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      xl
      title={title}
      description={kind === 'pdf' ? 'Le rapport lisible de la validation, prêt à être conservé ou transmis.' : 'Les données complètes du résultat, pour un logiciel ou un service informatique.'}
      footer={
        <>
          {kind === 'json' && (
            <Button
              variant="ghost"
              disabled={!data?.text}
              icon={copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
              onClick={() => {
                navigator.clipboard?.writeText(data?.text ?? '')
                setCopied(true)
                setTimeout(() => setCopied(false), 1500)
              }}
            >
              {copied ? 'Copié' : 'Copier'}
            </Button>
          )}
          {kind === 'pdf' && data && (
            <Button variant="ghost" icon={<ExternalLink className="size-4" aria-hidden />} onClick={() => window.open(data.url, '_blank', 'noopener')}>
              Ouvrir dans un onglet
            </Button>
          )}
          <Button variant="primary" disabled={!data} icon={<Download className="size-4" aria-hidden />} onClick={save}>
            Télécharger
          </Button>
        </>
      }
    >
      {error !== null ? (
        <ErrorState error={error} onRetry={() => setAttempt((n) => n + 1)} />
      ) : !data ? (
        <Skeleton className="h-[60dvh]" />
      ) : kind === 'pdf' ? (
        <iframe title={title} src={data.url} className="h-[70dvh] w-full rounded-md border border-line bg-surface-2" />
      ) : (
        <pre className="xml-block max-h-[65dvh] overflow-auto" tabIndex={0} aria-label="Contenu du rapport JSON">
          <JsonTokens text={data.text ?? ''} />
        </pre>
      )}
    </Dialog>
  )
}

/** Coloration du JSON : cl\u00e9s, cha\u00eenes, nombres, bool\u00e9ens et null ont chacun leur couleur. Le texte reste celui re\u00e7u. */
const TOKEN = /("(?:\\.|[^"\\])*")(\s*:)?|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false)\b|\b(null)\b/g

function JsonTokens({ text }: { text: string }) {
  const out: React.ReactNode[] = []
  let last = 0
  let i = 0
  for (const m of text.matchAll(TOKEN)) {
    const at = m.index ?? 0
    if (at > last) out.push(text.slice(last, at))
    if (m[1] && m[2]) {
      out.push(<span key={i++} className="json-key">{m[1]}</span>, m[2])
    } else if (m[1]) {
      out.push(<span key={i++} className="json-string">{m[1]}</span>)
    } else if (m[3]) {
      out.push(<span key={i++} className="json-number">{m[3]}</span>)
    } else if (m[4]) {
      out.push(<span key={i++} className="json-bool">{m[4]}</span>)
    } else {
      out.push(<span key={i++} className="json-null">{m[5]}</span>)
    }
    last = at + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return <>{out}</>
}
