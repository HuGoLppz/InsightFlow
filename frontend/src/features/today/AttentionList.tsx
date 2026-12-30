/**
 * «Qué mirar esta semana» (D126): un asunto por tipo, en el orden de la API, con su cifra y la
 * pantalla que lo explica. Los tipos sin nada no salen. Delante va lo que falta para fiarse de
 * las cifras: cargas sin confirmar y días sin importar (D135).
 */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { AttentionItem, Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { formatDate } from '../../format'
import { t, tn } from '../../i18n'
import { canImport } from '../../permissions'
import { describe } from '../alerts/describe'
import { localDay } from '../batches/dates'
import { useScreenLink } from '../filters/kept'
import type { Place } from '../geography/usePlace'
import { daysIn } from '../panel/period'
import { useBatches } from '../panel/useBatches'

/** Quien importa cada semana no debería verlo; quien se ha saltado una, sí. */
const MISSING_DAYS = 8

export function AttentionList({ company, place, lastDay, otherPeriod }: {
  company: Company, place: Place, lastDay: string,
  /** Arriba se mira otro periodo: esto no cambia con él, y se dice. */
  otherPeriod: boolean,
}) {
  const api = useApi()
  const id = useId()
  const link = useScreenLink(company)
  const attention = useQuery({
    queryKey: ['attention', company.id, place],
    queryFn: () => api.getAttention(company.id, place),
  })
  const batches = useBatches(company)
  const { items, currency } = attention.data ?? {}
  const waiting = attention.isPending || batches.isPending

  /** Lo que falta para que las cifras estén al día. */
  function before() {
    const base = `/empresas/${company.id}/datos`
    const unconfirmed = (batches.data ?? []).filter(({ status }) => status === 'pending_review')
    // Entre los dos días, sin contar el último con ventas ni el de hoy.
    const missing = daysIn({ from: lastDay, to: localDay(new Date().toISOString(), company.timezone) }) - 2
    return [
      ...(unconfirmed.length > 0 ? [{
        key: 'unconfirmed',
        title: tn('Tienes {n} carga sin confirmar', 'Tienes {n} cargas sin confirmar', { n: unconfirmed.length }),
        text: t('Sus ventas todavía no cuentan en estas cifras.'),
        to: unconfirmed.length === 1 ? `${base}/cargas/${unconfirmed[0].id}` : `${base}/cargas`,
        action: tn('Revisarla', 'Revisarlas', { n: unconfirmed.length }),
      }] : []),
      // Pasado un mes ya lo dice el aviso de siempre (D111).
      ...(missing >= MISSING_DAYS && unconfirmed.length === 0 && canImport(company) && !company.is_example
        && !items?.some(({ alert }) => alert?.kind === 'no_data') ? [{
          key: 'missing',
          title: t('Faltan las ventas de los últimos {n} días', { n: missing }),
          text: t('Las cifras llegan hasta el {date}.', { date: formatDate(lastDay) }),
          to: `${base}/importar`, action: t('Importar un archivo'),
        }] : []),
    ]
  }
  const first = waiting ? [] : before()

  /** La dirección de una lista y, dentro de la pantalla, la parte de su moneda. */
  const part = (path: string, view: string, name: string) => `${link(path, { ver: view })}#${name}-${currency}`

  function matter({ kind, count, alert, coverage_days: days }: AttentionItem) {
    switch (kind) {
      case 'alert': return alert && describe(company, alert)
      case 'stock': return {
        title: tn('{n} producto está agotado o se acaba en menos de {days} días', '{n} productos están agotados o se acaban en menos de {days} días',
                  { n: count, days: days ?? 0 }),
        to: link('/productos/existencias'), action: t('Ver existencias'),
      }
      case 'lapsing': return {
        title: tn('{n} cliente se está perdiendo', '{n} clientes se están perdiendo', { n: count }),
        to: part('/clientes', 'recuperar', 'lapsing'), action: t('Ver a quién recuperar'),
      }
      case 'declining': return {
        title: tn('{n} cliente compra mucho menos que hace un año', '{n} clientes compran mucho menos que hace un año', { n: count }),
        to: part('/clientes', 'recuperar', 'declining'), action: t('Ver quiénes son'),
      }
      case 'stopping': return {
        title: tn('{n} producto se está parando', '{n} productos se están parando', { n: count }),
        to: part('/productos', 'parados', 'stopping'), action: t('Ver qué productos'),
      }
    }
  }

  return (
    <section aria-labelledby={id} className="today-part attention" aria-busy={waiting}>
      <h3 id={id}>{t('Qué mirar esta semana')}</h3>
      {otherPeriod && <p className="today-sub">{t('Con los datos hasta el {date}, sea cual sea el periodo elegido.', { date: formatDate(lastDay) })}</p>}
      <ErrorMessage error={attention.error} />
      {waiting && <Loading shape="rows" />}
      {!waiting && items?.length === 0 && first.length === 0 && (
        <p className="today-sub">
          {t('Nada urgente: no hay avisos, ni existencias que se acaben, ni clientes o productos que se estén perdiendo.')}
        </p>
      )}
      {!waiting && (items?.length || first.length) > 0 && (
        <ul>
          {first.map((one) => (
            <li key={one.key}>
              <p className="attention-title">{one.title}</p>
              <p className="today-sub">{one.text}</p>
              <p className="attention-links"><Link to={one.to}>{one.action}</Link></p>
            </li>
          ))}
          {items?.map((item) => {
            const found = matter(item)
            if (!found) return null
            return (
              <li key={item.kind}>
                <p className="attention-title">{found.title}</p>
                {'text' in found && <p className="today-sub">{found.text}</p>}
                <p className="attention-links">
                  <Link to={found.to}>{found.action}</Link>
                  {item.kind === 'alert' && item.count > 1 && (
                    <Link to={link('/avisos')}>{t('Ver los {n} avisos', { n: item.count })}</Link>
                  )}
                </p>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
