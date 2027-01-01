/**
 * Paso 1: el archivo. La API lo lee sin guardarlo (T36) y dice qué columnas tiene
 * y qué perfiles de la empresa encajan con él.
 */

import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState, type DragEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, Inspection } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ImportIcon } from '../../components/icons'
import { saveFile } from '../../components/saveFile'
import { t } from '../../i18n'
import { refusal } from './refusal'
import { sampleFile } from './sampleFile'

type Props = {
  company: Company
  /** Para leerlo sin tener que elegirlo otra vez. */
  initial?: File
  onInspected: (file: File, inspection: Inspection) => void
  /** Más de uno: se importan seguidos (D139). */
  onSeveral: (files: File[]) => void
}

export function FileStep({ company, initial, onInspected, onSeveral }: Props) {
  const api = useApi()
  const inspect = useMutation({
    mutationFn: (file: File) => api.inspectImport(company.id, file),
    onSuccess: (inspection, file) => onInspected(file, inspection),
  })
  const [over, setOver] = useState(false)
  // Lo que se ve sin leerlo: no se sube un archivo que no se va a poder importar.
  const [refused, setRefused] = useState<Error | null>(null)

  function choose(files: File[]) {
    if (files.length === 0 || inspect.isPending) return
    if (files.length > 1) return onSeveral(files)
    const [file] = files
    inspect.reset()
    const wrong = refusal(file)
    setRefused(wrong === null ? null : new Error(wrong))
    if (wrong === null) inspect.mutate(file)
  }

  const read = useRef(false)
  useEffect(() => {
    if (!initial || read.current) return
    read.current = true
    inspect.mutate(initial)
  }, [initial, inspect])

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
          <input id="import-file" type="file" multiple accept=".csv,.xlsx" className="visually-hidden"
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
