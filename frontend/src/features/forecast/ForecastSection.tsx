/**
 * Mejora 12 (D112): los 3 meses que siguen al último completo. Va aparte de las cifras reales,
 * con el rótulo «Estimación», y no se suma a nada. Las cifras las calcula el backend.
 */

import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useId } from 'react'
import { useApi } from '../../api/context'
import type { Company, CurrencyForecast, Forecast } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatPercent } from '../../format'
import type { Place } from '../geography/usePlace'
import { longLabel } from '../panel/chartLabels'
import './Forecast.css'
import { t, tn } from '../../i18n'

const ForecastChart = lazy(() => import('./ForecastChart').then((m) => ({ default: m.ForecastChart })))

export function ForecastSection({ company, place }: { company: Company, place: Place }) {
  const api = useApi()
  const forecast = useQuery({
    queryKey: ['forecast', company.id, place],
    queryFn: () => api.getForecast(company.id, place),
  })
  return (
    <>
      <ErrorMessage error={forecast.error} />
      {forecast.data?.by_currency.map((item) => (
        <ForecastCard key={item.currency} item={item} definitions={forecast.data.definitions} />
      ))}
    </>
  )
}

function missingText({ missing_months: missing, complete_months: complete }: CurrencyForecast): string {
  return tn('Falta {n} mes completo para poder estimar: hacen falta 24 y hay {complete}.',
            'Faltan {n} meses completos para poder estimar: hacen falta 24 y hay {complete}.',
            { n: missing ?? 0, complete: complete ?? 0 })
}

function ForecastCard({ item, definitions }: {
  item: CurrencyForecast, definitions: Forecast['definitions'],
}) {
  const titleId = useId()
  const { currency } = item
  return (
    <section className="card chart-card forecast-card" aria-labelledby={titleId}>
      <div>
        <p className="forecast-label">{t('Estimación')}</p>
        <h2 id={titleId}>{t('Estimación de los próximos 3 meses en {currency}', { currency })}</h2>
        <p className="muted small">{definitions.estimate}</p>
      </div>
      {item.months.length === 0 ? <p className="notice">{missingText(item)}</p> : (
        <>
          {item.notes.map((note) => <p key={note} className="notice">{note}</p>)}
          <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
            <ForecastChart item={item} />
          </Suspense>
          <p className="muted small chart-note">
            {t('La línea continua son ventas reales; la discontinua, la estimación, y la zona sombreada, su margen. No se suma a las ventas ni a los objetivos, y no depende del periodo elegido arriba.')}
          </p>
          <details className="kpi-definition">
            <summary>{t('¿Cuánto se puede fiar uno?')}</summary>
            <p>{definitions.interval}</p>
            {item.typical_error_pct && (
              <p>
                <strong>{t('Error habitual: {percent}.', { percent: formatPercent(item.typical_error_pct) })}</strong>{' '}
                {definitions.typical_error}
              </p>
            )}
          </details>
          <details className="chart-table">
            <summary>{t('Ver los datos en una tabla')}</summary>
            <div className="table-wrap">
              <table className="table table-records">
                <caption className="visually-hidden">
                  {t('Ventas reales y estimadas por mes, en {currency}', { currency })}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Mes')}</th>
                    <th scope="col">{t('Qué es')}</th>
                    <th scope="col" className="num">{t('Ventas netas')}</th>
                    <th scope="col" className="num">{t('Margen probable')}</th>
                  </tr>
                </thead>
                <tbody>
                  {item.history.map((point) => (
                    <tr key={point.month}>
                      <td data-label={t('Mes')}>{longLabel(point.month, 'month')}</td>
                      <td data-label={t('Qué es')}>{t('Real')}</td>
                      <td data-label={t('Ventas netas')} className="num">{formatAmount(point.net_sales, currency)}</td>
                      <td data-label={t('Margen probable')} className="num">—</td>
                    </tr>
                  ))}
                  {item.months.map((month) => (
                    <tr key={month.month}>
                      <td data-label={t('Mes')}>{longLabel(month.month, 'month')}</td>
                      <td data-label={t('Qué es')}>{t('Estimación')}</td>
                      <td data-label={t('Ventas netas')} className="num">{formatAmount(month.estimate, currency)}</td>
                      <td data-label={t('Margen probable')} className="num">
                        {formatAmount(month.low, currency)} – {formatAmount(month.high, currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  )
}
