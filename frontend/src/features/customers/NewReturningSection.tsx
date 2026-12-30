/** Clientes nuevos y recurrentes, con sus ventas y su evolución (D37). */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useApi } from '../../api/context'
import type { Company, CurrencyNewReturning, CustomerGroup } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { formatAmount, formatDate, formatInteger, formatPercent } from '../../format'
import { options, t, tn } from '../../i18n'
import type { Scope } from '../geography/usePlace'
import { autoGranularity, type Granularity } from '../panel/period'

const NewReturningChart = lazy(() => import('./NewReturningChart').then((m) => ({ default: m.NewReturningChart })))

const GRANULARITIES = options<{ id: Granularity, label: string }, 'label'>([
  { id: 'day', label: 'Día' },
  { id: 'week', label: 'Semana' },
  { id: 'month', label: 'Mes' },
], 'label')

/** D37: clientes nuevos frente a recurrentes en el periodo, y su evolución. */
export function NewReturningSection({ company, period, data }: {
  company: Company, period: Scope, data: CurrencyNewReturning,
}) {
  const api = useApi()
  const id = `new-returning-${data.currency}`
  const [chosen, setChosen] = useState<Granularity | null>(null)
  const granularity = chosen ?? autoGranularity(period)
  const evolution = useQuery({
    queryKey: ['new-customers-evolution', company.id, data.currency, period, granularity],
    queryFn: () => api.getNewReturningEvolution(company.id, period, data.currency, granularity),
    placeholderData: keepPreviousData,
  })

  return (
    <section aria-labelledby={id} className="card stack-sm">
      <div className="chart-head">
        <div className="section-head">
          <h3 id={id}>{t('Clientes nuevos y recurrentes')}</h3>
          <p className="muted small">
            {period.country
              ? t('Nuevo: su primera compra en {currency} en este lugar es de este periodo. Recurrente: ya había comprado aquí antes.',
                  { currency: data.currency })
              : t('Nuevo: su primera compra en {currency} es de este periodo. Recurrente: ya había comprado antes.',
                  { currency: data.currency })}{' '}
            {t('Hay ventas confirmadas en {currency} desde el {date}.',
               { currency: data.currency, date: formatDate(data.history_from) })}
          </p>
        </div>
        <div className="segmented" role="group" aria-label={t('Agrupar por')}>
          {GRANULARITIES.map(({ id: g, label }) => (
            <button key={g} type="button" className="segmented-item" aria-pressed={granularity === g}
                    onClick={() => setChosen(g)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      {data.short_history && (
        <div className="notice notice-warn">
          {data.history_days === 0
            ? t('Los datos empiezan el {date}, dentro del periodo: no se ven compras anteriores, así que todos los clientes cuentan como nuevos.',
                { date: formatDate(data.history_from) })
            : tn('Antes del periodo solo hay {n} día de historia: muchos clientes recurrentes pueden contar como nuevos, porque no se ven sus compras anteriores.',
                 'Antes del periodo solo hay {n} días de historia: muchos clientes recurrentes pueden contar como nuevos, porque no se ven sus compras anteriores.',
                 { n: data.history_days })}
        </div>
      )}
      <div className="tenure-grid">
        <TenureGroup name={t('Nuevos')} group={data.new} currency={data.currency} />
        <TenureGroup name={t('Recurrentes')} group={data.returning} currency={data.currency} />
      </div>
      <ErrorMessage error={evolution.error} />
      {evolution.isPending && <Loading shape="chart" text={t('Cargando el gráfico…')} />}
      {evolution.data && (
        <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
          <NewReturningChart evolution={evolution.data} period={period} />
        </Suspense>
      )}
    </section>
  )
}

function TenureGroup({ name, group, currency }: { name: string, group: CustomerGroup, currency: string }) {
  return (
    <div role="group" aria-label={name} className="tenure">
      <span className="segment-name">{name}</span>
      <p className="segment-size">
        <strong className="num">{formatInteger(group.customers)}</strong>
        <span className="muted"> {t('clientes')}{group.share_pct !== null && ` · ${formatPercent(group.share_pct)}`}</span>
      </p>
      <p className="small">
        {t('{amount} de ventas netas', { amount: formatAmount(group.net_sales, currency) })}
        {group.net_sales_share_pct !== null && (
          <span className="muted"> · {t('{percent} del total', { percent: formatPercent(group.net_sales_share_pct) })}</span>
        )}
      </p>
    </div>
  )
}
