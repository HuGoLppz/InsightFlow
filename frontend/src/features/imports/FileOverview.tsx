/** Qué trae el archivo leído con un perfil: cuánto, de qué días y qué se quedaría fuera (D133). */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ImportOverview } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { formatInteger } from '../../format'
import { t, tn } from '../../i18n'
import { fileKey } from './describe'
import { ImportFigures } from './ImportFigures'

export function FileOverview({ company, file, profileId }: { company: Company, file: File, profileId: string }) {
  const api = useApi()
  const overview = useQuery({
    queryKey: ['overview', company.id, fileKey(file), profileId],
    queryFn: () => api.overviewImport(company.id, file, profileId),
    // Leerlo otra vez daría lo mismo, y es subirlo entero. Al cambiar el perfil, se borra.
    staleTime: Infinity,
  })
  if (overview.isPending) return <Loading shape="figures" text={t('Contando las ventas del archivo…')} />
  // Que falle el resumen no impide importar: la carga explica lo que haya pasado.
  if (overview.isError) return <ErrorMessage error={overview.error} />
  return <Overview data={overview.data} timeZone={company.timezone} />
}

function Overview({ data, timeZone }: { data: ImportOverview, timeZone: string }) {
  return (
    <div className="stack-sm" role="status">
      <ImportFigures netSales={data.net_sales} sales={data.sales} orders={data.orders}
                     first={data.first_transaction} last={data.last_transaction} timeZone={timeZone} />
      {data.sales === 0 && (
        <p className="notice">{t('Leído así, el archivo no trae ninguna venta. Comprueba qué es cada columna antes de importarlo.')}</p>
      )}
      {!data.complete && (
        <p className="muted">
          {t('Son las primeras {count} filas. El archivo trae más, y al importarlo se leen todas.', { count: formatInteger(data.rows_read) })}
        </p>
      )}
      {data.rows_with_errors > 0 && (
        <p className="muted">
          {tn('{n} fila tiene errores y se quedaría fuera. Al revisar la carga verás por qué.',
              '{n} filas tienen errores y se quedarían fuera. Al revisar la carga verás por qué.', { n: data.rows_with_errors })}
        </p>
      )}
    </div>
  )
}
