/**
 * Paso 1: el archivo. La API lo lee sin guardarlo (T36) y dice qué columnas tiene
 * y qué perfiles de la empresa encajan con él.
 */

import { useMutation } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, Inspection } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { t } from '../../i18n'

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

  return (
    <div className="card stack">
      <h2>{t('Archivo de ventas')}</h2>
      <div className="field">
        <label htmlFor="import-file">{t('Archivo CSV o Excel')}</label>
        <input id="import-file" type="file" accept=".csv,.xlsx" className="input file-input"
               disabled={inspect.isPending}
               // Al elegir el mismo archivo, ya corregido, el navegador no avisaría del cambio.
               onClick={(e) => { e.currentTarget.value = '' }}
               onChange={(e) => {
                 const file = e.target.files?.[0]
                 if (file) inspect.mutate(file)
               }} />
        <span className="field-hint">
          {t('Se lee para ver sus columnas; no se guarda hasta que lo importas con un perfil.')}
        </span>
      </div>
      {inspect.isPending && <p className="muted">{t('Leyendo el archivo…')}</p>}
      <ErrorMessage error={inspect.error} />
    </div>
  )
}
