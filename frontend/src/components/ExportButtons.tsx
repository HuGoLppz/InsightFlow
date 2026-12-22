/**
 * Descargar una tabla entera en Excel o CSV (D72): todas las filas del filtro puesto, no
 * solo las que se ven. El archivo lo hace la API. Quien no puede exportar no ve nada.
 */

import { useMutation } from '@tanstack/react-query'
import { useApi } from '../api/context'
import type { ExportFormat, ExportQuery, ExportTable, Scope } from '../api/client'
import type { Company } from '../api/types'
import { canExport } from '../permissions'
import { ErrorMessage } from './ErrorMessage'
import './ExportButtons.css'

const FORMATS: { id: ExportFormat, label: string }[] = [
  { id: 'xlsx', label: 'Excel' },
  { id: 'csv', label: 'CSV' },
]

export function ExportButtons({ company, table, what, scope, currency, query }: {
  company: Company, table: ExportTable,
  /** Qué se exporta, para el lector de pantalla: «productos en EUR». */
  what: string,
  scope: Scope, currency: string, query?: ExportQuery,
}) {
  const api = useApi()
  const download = useMutation({
    mutationFn: (format: ExportFormat) => api.exportTable(company.id, table, scope, currency, format, query),
    onSuccess: ({ blob, filename }) => save(blob, filename),
  })
  if (!canExport(company)) return null

  return (
    <div className="export">
      <div className="export-buttons" role="group" aria-label={`Exportar ${what}`}>
        <span className="muted small" aria-hidden="true">{download.isPending ? 'Preparando…' : 'Exportar'}</span>
        {FORMATS.map(({ id, label }) => (
          <button key={id} type="button" className="btn btn-secondary btn-sm" disabled={download.isPending}
                  onClick={() => download.mutate(id)}>
            {label}
          </button>
        ))}
      </div>
      <ErrorMessage error={download.error} />
    </div>
  )
}

function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  // Al momento, algunos navegadores aún no han empezado a leerlo.
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
