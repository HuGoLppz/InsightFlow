/** La ficha de un producto: sus cifras, su evolución, sus existencias y con qué se compra. */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { Link } from 'react-router'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { formatPercent, formatQuantity } from '../../format'
import { t, tx } from '../../i18n'
import type { Scope } from '../geography/usePlace'
import { MergedCodes } from '../merges/MergedCodes'
import type { Granularity } from '../panel/period'
import { ProductStockCard } from '../stock/ProductStockCard'
import { usePicked } from './picked'
import { salesFigure } from './figures'
import { Figures, PickedPanel } from './PickedLayout'
import { TogetherCard } from './TogetherCard'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

export function ProductPanel({ company, period, compare, currency, code, name, group, granularity, onGranularity, alone }: {
  company: Company, period: Scope, compare: CompareQuery, currency: string, code: string, name: string | null,
  group?: string | null, granularity: Granularity, onGranularity: (g: Granularity) => void, alone?: boolean,
}) {
  const api = useApi()
  const { to } = usePicked()
  const evolution = useQuery({
    queryKey: ['product-evolution', company.id, currency, code, period, granularity, compare],
    queryFn: () => api.getProductEvolution(company.id, period, currency, code, granularity, compare),
    placeholderData: keepPreviousData,
  })
  // Mientras llega la del producto elegido, `data` es la del anterior: no puede ir bajo su nombre.
  // Con el código de uno unido a otro (D118), en un enlace guardado, llega la del principal.
  const shown = evolution.data?.product_ref === code || !evolution.isPlaceholderData ? evolution.data : undefined
  const title = name ?? shown?.product_name ?? code

  return (
    <PickedPanel name={title} alone={alone} busy={evolution.isFetching}
                 code={group ? `${code} · ${t('Grupo {group}', { group: group.toUpperCase() })}` : code}>
      {!shown && evolution.isPending && <Loading shape="figures" />}
      {shown && (
        <Figures figures={[
          salesFigure(shown.net_sales, currency, shown.compared),
          { label: t('Unidades'), value: shown.units === null ? '—' : formatQuantity(shown.units) },
          { label: t('Peso en los productos'), value: shown.share_pct === null ? '—' : formatPercent(shown.share_pct) },
        ]} />
      )}
      {shown?.model_key && (
        <p>
          {tx('Es del modelo <a>{model}</a>: ahí están todas sus tallas y colores.', {
            model: shown.model ?? '',
            a: (text) => <Link to={to('modelo', shown.model_key!, shown.model, currency)}>{text}</Link>,
          })}
        </p>
      )}
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart
          currency={currency} series={shown} period={period}
          granularity={shown?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={onGranularity}
          definition={undefined} loading={evolution.isFetching} error={evolution.error} />
      </Suspense>
      <ProductStockCard company={company} product={code} />
      <TogetherCard company={company} period={period} currency={currency} kind="producto" id={code} name={title} />
      <MergedCodes company={company} kind="product" code={code} />
    </PickedPanel>
  )
}
