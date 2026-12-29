/**
 * «Qué mirar esta semana» (D126): un asunto por tipo, en el orden de la API, con su cifra y la
 * pantalla que lo explica. Los tipos sin nada no salen.
 */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { AttentionItem, Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { t, tn } from '../../i18n'
import { describe } from '../alerts/describe'
import { useScreenLink } from '../filters/kept'
import type { Place } from '../geography/usePlace'

export function AttentionList({ company, place }: { company: Company, place: Place }) {
  const api = useApi()
  const id = useId()
  const link = useScreenLink(company)
  const attention = useQuery({
    queryKey: ['attention', company.id, place],
    queryFn: () => api.getAttention(company.id, place),
  })
  const { items, currency } = attention.data ?? {}

  /** La dirección de una lista y, dentro de la pantalla, la parte de su moneda. */
  const part = (path: string, view: string, name: string) => `${link(path, { ver: view })}#${name}-${currency}`

  function matter({ kind, count, alert, coverage_days: days }: AttentionItem) {
    switch (kind) {
      case 'alert': return alert && describe(company, alert)
      case 'stock': return {
        title: tn('{n} producto se acaba en menos de {days} días', '{n} productos se acaban en menos de {days} días',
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
    <section aria-labelledby={id} className="today-part attention" aria-busy={attention.isPending}>
      <h3 id={id}>{t('Qué mirar esta semana')}</h3>
      <ErrorMessage error={attention.error} />
      {attention.isPending && <Loading shape="rows" />}
      {items?.length === 0 && (
        <p className="today-sub">
          {t('Nada urgente: no hay avisos, ni existencias que se acaben, ni clientes o productos que se estén perdiendo.')}
        </p>
      )}
      {items && items.length > 0 && (
        <ul>
          {items.map((item) => {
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
