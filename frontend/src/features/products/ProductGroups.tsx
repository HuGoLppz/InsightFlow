/**
 * Los productos que sostienen el negocio (IMPROVEMENTS.md, mejora 29; D82): cuántos hacen
 * el 80 % de las ventas, cuántos el 15 % siguiente y cuántos el resto. Las cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ProductGroup } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatPercent } from '../../format'
import type { Scope } from '../geography/usePlace'
import { t, tn } from '../../i18n'

export function ProductGroups({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `groups-${currency}`
  const query = useQuery({
    queryKey: ['product-groups', company.id, currency, period],
    queryFn: () => api.getProductGroups(company.id, period, currency),
    placeholderData: keepPreviousData,
  })
  const data = query.data

  return (
    <section aria-labelledby={id} className="card stack-sm" aria-busy={query.isFetching}>
      <h3 id={id}>{t('Productos que sostienen el negocio')}</h3>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">{t('Repartiendo los productos…')}</p>}
      {data && data.groups.length === 0 && (
        <div className="notice">{t('Ningún producto tiene ventas netas positivas en el periodo: no hay reparto.')}</div>
      )}
      {data && data.groups.length > 0 && (
        <ul className="group-list">
          {data.groups.map((g) => <GroupLine key={g.group} group={g} />)}
        </ul>
      )}
      {data && data.excluded_products > 0 && (
        <p className="muted small">
          {tn('{n} producto con ventas netas de 0 o negativas ({amount}) no entran en el reparto.',
              '{n} productos con ventas netas de 0 o negativas ({amount}) no entran en el reparto.',
              { n: data.excluded_products, amount: formatAmount(data.excluded_net_sales, currency) })}
        </p>
      )}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function GroupLine({ group: g }: { group: ProductGroup }) {
  const figures = { n: g.products, catalog: formatPercent(g.products_pct), share: formatPercent(g.share_pct) }
  return (
    <li>
      <strong className="group-name">{t('Grupo {group}', { group: g.group.toUpperCase() })}</strong>
      <span>
        {g.group === 'a'
          ? tn('{n} producto, el {catalog} de tu catálogo, hace el {share} de tus ventas.',
               '{n} productos, el {catalog} de tu catálogo, hacen el {share} de tus ventas.', figures)
          : tn('{n} producto, el {catalog} de tu catálogo, hace el {share}.',
               '{n} productos, el {catalog} de tu catálogo, hacen el {share}.', figures)}
      </span>
    </li>
  )
}
