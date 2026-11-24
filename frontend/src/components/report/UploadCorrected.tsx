import { FileCheck2, UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api } from '@/api/provider'
import type { ProfileId } from '@/api/contracts'
import { ErrorState } from '@/components/feedback/States'
import { Button } from '@/components/ui/core'

const LIMIT_MB = 120

/**
 * Correction faite par le visiteur dans son logiciel : il dépose la nouvelle version, le service la valide entièrement
 * (même profil que l'original quand il a été identifié), puis la page compare les deux rapports.
 */
export function UploadCorrected({ profileId, onValidated }: { profileId: ProfileId | null; onValidated: (reportId: string, fileName: string, file: File) => void }) {
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const [running, setRunning] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)

  async function send(f: File | undefined) {
    setError(null)
    setRefused(null)
    if (!f) return
    if (!f.name.toLowerCase().endsWith('.xml')) return setRefused('Déposez la version corrigée au format XML (.xml).')
    if (f.size === 0) return setRefused('Ce fichier est vide.')
    if (f.size > LIMIT_MB * 1024 * 1024) return setRefused(`Ce fichier dépasse la taille maximale de ${LIMIT_MB} Mio.`)
    setRunning(true)
    try {
      const res = await api.validate(f, profileId)
      qc.invalidateQueries()
      onValidated(res.report_id, f.name, f)
    } catch (e) {
      setError(e)
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="panel p-5">
      <div className="flex flex-wrap items-center gap-4">
        <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary-soft text-primary-ink">
          <FileCheck2 className="size-5" aria-hidden />
        </span>
        <div className="min-w-0 flex-1 basis-64">
          <p className="text-sm font-semibold">Vous avez corrigé le document dans votre logiciel ?</p>
          <p className="text-sm text-ink-2">Déposez la nouvelle version : elle est validée entièrement, puis comparée à l’original point par point.</p>
        </div>
        <Button variant="primary" loading={running} icon={<UploadCloud className="size-4" aria-hidden />} onClick={() => input.current?.click()}>
          {running ? 'Validation en cours…' : 'Déposer la version corrigée'}
        </Button>
        <input
          ref={input}
          type="file"
          accept=".xml,application/xml,text/xml"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          data-testid="corrected-input"
          onChange={(e) => {
            send(e.target.files?.[0])
            e.target.value = ''
          }}
        />
      </div>
      {refused && (
        <p role="alert" className="mt-3 rounded-md border border-err-line bg-err-soft p-3 text-sm text-err-ink">
          {refused}
        </p>
      )}
      {error !== null && (
        <div className="mt-3">
          <ErrorState error={error} />
        </div>
      )}
    </div>
  )
}
