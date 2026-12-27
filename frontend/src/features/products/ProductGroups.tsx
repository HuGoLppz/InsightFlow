/**
 * Los productos que sostienen el negocio (IMPROVEMENTS.md, mejora 29; D82): cuántos hacen
 * el 80 % de las ventas, cuántos el 15 % siguiente y cuántos el resto. Las cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ProductGroup } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatInteger, formatPercent } from '../../format'
import type { Scope } from '../geography/usePlace'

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
      <h3 id={id}>Productos que sostienen el negocio</h3>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">Repartiendo los productos…</p>}
      {data && data.groups.length === 0 && (
        <div className="notice">Ningún producto tiene ventas netas positivas en el periodo: no hay reparto.</div>
      )}
      {data && data.groups.length > 0 && (
        <ul className="group-list">
          {data.groups.map((g) => <GroupLine key={g.group} group={g} />)}
        </ul>
      )}
      {data && data.excluded_products > 0 && (
        <p className="muted small">
          {formatInteger(data.excluded_products)}{' '}
          {data.excluded_products === 1 ? 'producto' : 'productos'} con ventas netas de 0 o negativas
          ({formatAmount(data.excluded_net_sales, currency)}) no entran en el reparto.
        </p>
      )}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function GroupLine({ group: g }: { group: ProductGroup }) {
  const one = g.products === 1
  return (
    <li>
      <strong className="group-name">Grupo {g.group.toUpperCase()}</strong>
      <span>
        {formatInteger(g.products)} {one ? 'producto' : 'productos'}, el {formatPercent(g.products_pct)} de
        tu catálogo, {one ? 'hace' : 'hacen'} el {formatPercent(g.share_pct)}{g.group === 'a' && ' de tus ventas'}.
      </span>
    </li>
  )
}
