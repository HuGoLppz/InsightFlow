/**
 * Paso 1: el archivo. La API lo lee sin guardarlo (T36) y dice qué columnas tiene
 * y qué perfiles de la empresa encajan con él.
 */

import { useMutation } from '@tanstack/react-query'
import { useState, type DragEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, Inspection } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ImportIcon } from '../../components/icons'
import { saveFile } from '../../components/saveFile'
import { formatBytes } from '../../format'
import { t } from '../../i18n'
import { sampleFile } from './sampleFile'

const MAX_BYTES = 50 * 1024 * 1024

type Props = {
  company: Company
  onInspected: (file: File, inspection: Inspection) => void
}

export function FileStep({ company, onInspected }: Props) {
  const api = useApi()
  const inspect = useMutation({
    mutationFn: (file: File) => api.inspectImport(company.id, file),
    onSuccess: (inspection, file) => onInspected(file, inspection),
  })
  const [over, setOver] = useState(false)
  // Lo que se ve sin leerlo: no se sube un archivo que no se va a poder importar.
  const [refused, setRefused] = useState<Error | null>(null)
  const [left, setLeft] = useState<string[]>([])

  function choose([file, ...others]: File[]) {
    if (!file || inspect.isPending) return
    inspect.reset()
    setLeft(others.map(({ name }) => name))
    const wrong = !/\.(csv|xlsx)$/i.test(file.name)
      ? t('«{file}» no es un CSV ni un Excel (.xlsx). Guárdalo o expórtalo en uno de esos formatos y vuelve a elegirlo.', { file: file.name })
      : file.size > MAX_BYTES
        ? t('«{file}» ocupa {size} y el máximo son 50 MB. Expórtalo por partes, por ejemplo por meses.', { file: file.name, size: formatBytes(file.size) })
        : null
    setRefused(wrong === null ? null : new Error(wrong))
    if (wrong === null) inspect.mutate(file)
  }

  function drop(event: DragEvent) {
    event.preventDefault()
    setOver(false)
    choose([...event.dataTransfer.files])
  }

  return (
    <div className="stack">
      <div className={over ? 'dropzone dropzone-over' : 'dropzone'} aria-busy={inspect.isPending}
           // Sin esto, el navegador abriría el archivo en vez de soltarlo aquí.
           onDragOver={(e) => { e.preventDefault(); setOver(true) }}
           onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false) }}
           onDrop={drop}>
        <ImportIcon />
        <span role="status" className="visually-hidden">{inspect.isPending && t('Leyendo el archivo…')}</span>
        <h2>{inspect.isPending ? t('Leyendo el archivo…') : t('Suelta aquí el archivo con tus ventas')}</h2>
        <p className="dropzone-pick">
          <input id="import-file" type="file" accept=".csv,.xlsx" className="visually-hidden"
                 aria-describedby="import-file-hint"
                 disabled={inspect.isPending}
                 // Al elegir el mismo archivo, ya corregido, el navegador no avisaría del cambio.
                 onClick={(e) => { e.currentTarget.value = '' }}
                 onChange={(e) => choose([...(e.target.files ?? [])])} />
          <label htmlFor="import-file" className="btn btn-primary">{t('Elegir un archivo CSV o Excel')}</label>
        </p>
        <p id="import-file-hint" className="muted">
          {t('Un .csv o un .xlsx de hasta 50 MB. No se guarda hasta que lo importas.')}
        </p>
      </div>
      {left.length > 0 && (
        <p className="notice" role="status">
          {t('Los archivos se importan de uno en uno. Quedan para después: {files}.', { files: left.join(', ') })}
        </p>
      )}
      <ErrorMessage error={refused ?? inspect.error} />
      <section className="import-needs" aria-labelledby="import-needs">
        <h2 id="import-needs" className="card-title">{t('Qué tiene que traer')}</h2>
        <ul>
          <li>{t('Una fila por venta, con su fecha y su importe. También vale la cantidad y el precio.')}</li>
          <li>{t('Si trae el pedido, el cliente y el producto, tendrás también sus análisis.')}</li>
          <li>{t('Las columnas pueden llamarse como quieras: después dirás qué es cada una.')}</li>
        </ul>
        <p>
          <button type="button" className="btn btn-secondary"
                  onClick={() => saveFile(sampleFile(), t('ventas-de-muestra.csv'))}>
            {t('Descargar un archivo de muestra')}
          </button>
        </p>
      </section>
    </div>
  )
}
