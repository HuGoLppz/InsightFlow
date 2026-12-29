/**
 * Con lo que empieza la ficha de un cliente (D132): cada cuánto compra, cuánto hace de la última
 * vez y si eso es normal en él. Mira toda su historia: el lugar cuenta, el periodo no. Los días y
 * el estado son de la API.
 */

import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company, CustomerRhythm } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { formatDate } from '../../format'
import { t, tn } from '../../i18n'
import { placeOf, type Scope } from '../geography/usePlace'
import { every } from './every'

export function RhythmSection({ company, customer, currency, period, children }: {
  company: Company, customer: string, currency: string, period: Scope,
  /** Lo demás que se sabe de la persona: su grupo. */
  children?: ReactNode,
}) {
  const api = useApi()
  const place = placeOf(period)
  const rhythm = useQuery({
    queryKey: ['customer-rhythm', company.id, customer, currency, place],
    queryFn: () => api.getCustomerRhythm(company.id, place, currency, customer),
  })
  const data = rhythm.data
  return (
    <section className="rhythm" aria-label={t('Cada cuánto compra')} aria-busy={rhythm.isFetching}>
      <ErrorMessage error={rhythm.error} />
      {rhythm.isPending && <Loading shape="rows" />}
      {data && (data.state && data.last_purchase && data.first_purchase && data.days_without !== null
        ? <Known data={data} days={data.days_without} first={data.first_purchase} last={data.last_purchase} />
        : <p>{t('No ha comprado nada en {currency} con estos filtros.', { currency })}</p>)}
      {children}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function Known({ data, days, first, last }: { data: CustomerRhythm, days: number, first: string, last: string }) {
  const { usual_interval_days: usual, state } = data
  const since = days === 0 ? t('Compró el último día con ventas.')
    : tn('Lleva {n} día sin comprar.', 'Lleva {n} días sin comprar.', { n: days })
  return (
    <>
      <h2>
        <span>
          {state === 'first' && t('Ha comprado un solo día.')}
          {state === 'few' && t('Ha comprado dos días.')}
          {state !== 'first' && state !== 'few' && usual !== null && t('Compra {every}.', { every: every(usual) })}
        </span>{' '}
        <span>{since}</span>
      </h2>
      <p className="rhythm-verdict">
        {state === 'usual' && t('Es normal en este cliente.')}
        {state === 'late' && t('Es más del doble de lo habitual en este cliente: se está perdiendo.')}
        {state === 'gone' && t('Hace un año o más que no compra: se ha perdido.')}
        {(state === 'first' || state === 'few') && t('Aún no se puede saber si es normal: hacen falta compras en más días.')}
      </p>
      {usual !== null && state !== 'few' && <Track days={days} usual={Number(usual)} />}
      <p className="muted">
        {t('Primera compra, el {first}; la última, el {last}.', { first: formatDate(first), last: formatDate(last) })}{' '}
        {tn('Ha comprado {n} día en total.', 'Ha comprado {n} días distintos en total.', { n: data.purchase_days })}
      </p>
    </>
  )
}

/** Lo que lleva sin comprar, frente a lo que suele tardar. Repite el texto: es solo un dibujo. */
function Track({ days, usual }: { days: number, usual: number }) {
  const end = Math.max(days, usual * 2)
  if (end <= 0) return null
  return (
    <div className="rhythm-track" aria-hidden="true">
      <span className="rhythm-days" style={{ width: `${days / end * 100}%` }} />
      <span className="rhythm-usual" style={{ left: `${usual / end * 100}%` }}><span>{t('Lo habitual')}</span></span>
    </div>
  )
}
