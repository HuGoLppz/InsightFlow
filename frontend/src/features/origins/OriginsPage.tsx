/**
 * Pantalla «Tiendas, marcas y pagos»: ventas por tienda, canal, vendedor, proveedor o marca
 * (`?ver=`, D80 y D105) y la evolución de uno. Se ve como «Países»: cada moneda en su bloque (D24) y todas
 * las cifras de la API. Solo salen las pestañas de los datos que tiene la empresa.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Dimension } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { useComparison } from '../filters/useComparison'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { useGranularity, usePeriod } from '../panel/usePeriod'
import { useChosen, withoutChosen } from '../sales/chosen'
import { screenLinks } from '../sales/links'
import { SalesView, type SalesKind } from '../sales/SalesView'
import { SavedViews } from '../saved/SavedViews'
import { DIMENSIONS, originName, type DimensionInfo } from './dimensions'
import { useOriginValues } from './useOriginValues'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import { t } from '../../i18n'

export function OriginsPage({ company }: { company: Company }) {
  const values = useOriginValues(company)
  const { alone, list } = useChosen()
  // Solo se puede ver por lo que traen las ventas de la empresa.
  const found = values.data?.dimensions.map((d) => d.dimension) ?? []
  const available = DIMENSIONS.filter((d) => found.includes(d.id))
  return (
    <AnalysisPage company={company} title={alone ? alone.name : t('Tiendas, marcas y pagos')} waiting={values.isPending}
                  back={alone && <Link to={list} className="back-link">← {t('Tiendas, marcas y pagos')}</Link>}
                  part={alone?.key}
                  description={alone ? undefined
                    : t('Ventas confirmadas de {name} por tienda, vendedor, marca y otros datos de tu archivo, y la evolución de cada uno.',
                        { name: company.name })}
                  before={<ErrorMessage error={values.error} />}>
      {(coverage) => (available.length > 0
        ? <OriginsBody company={company} {...coverage} available={available} /> : values.data && <NoOrigins />)}
    </AnalysisPage>
  )
}

function NoOrigins() {
  return (
    <div className="card empty-state">
      <h2>{t('Tus ventas no traen tienda, vendedor, marca ni otros datos para compararlas')}</h2>
      <p className="muted">
        {t('Si tu archivo los tiene, indica sus columnas al importarlo, en el perfil. Para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
      </p>
    </div>
  )
}

function OriginsBody({ company, first, last, available }: {
  company: Company, first: string, last: string, available: DimensionInfo[],
}) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const { alone } = useChosen()
  const info = available.find((d) => d.param === params.get('ver')) ?? available[0]
  const periodState = usePeriod({ first, last })
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const { period } = periodState
  const comparison = useComparison(periodState)
  const compare = comparison.query
  const origins = useQuery({
    queryKey: ['origins', company.id, info.id, period.from, period.to, compare],
    queryFn: () => api.listOrigins(company.id, period, info.id, compare),
    placeholderData: keepPreviousData,
  })
  // Al cambiar de pestaña, `data` es un momento la de la anterior: no va bajo este nombre.
  const data = origins.data?.dimension === info.id ? origins.data : undefined
  const kind: SalesKind = {
    id: info.id,
    title: info.salesBy,
    caption: info.caption,
    what: info.listIn,
    total: (rows) => t('de ventas netas en {count}.', { count: info.count(rows.filter(({ key }) => key !== 'none').length) }),
    column: { label: info.label, noun: info.with },
    more: t('Ver más'),
    filter: (key) => ({ [info.param]: key }),
    links: screenLinks(),
    // La evolución es la del panel, limitada a este valor.
    evolution: (key, currency, by) => api.getEvolution(company.id, { ...period, [info.id]: key }, by)
      .then(({ granularity: used, series }) => (
        { key, granularity: used, points: series.find((one) => one.currency === currency)?.points })),
    exports: (currency) => (
      <ExportButtons company={company} table="origins" what={info.listIn(currency)} scope={period} currency={currency}
                     query={{ dimension: info.id as Dimension, ...compare }} />
    ),
  }

  return (
    <div className="stack panel">
      <FilterBar company={company} state={periodState} comparison={comparison}
                 saved={<SavedViews company={company} screen="origins" period={periodState} />}
                 view={!alone && available.length > 1 && (
        <SegmentedField label={t('Ver por')} options={available.map((d) => ({ id: d.param, label: d.plural }))}
                        value={info.param} onChange={(id) => setParams((old) => {
                          const next = withoutChosen(old)
                          next.set('ver', id)
                          return next
                        })} />
      )} />
      <ErrorMessage error={origins.error} />
      {!data && origins.isFetching && <Loading shape="rows" />}
      {data && (
        <SalesView key={info.id} company={company} period={period} compare={compare} kind={kind} granularity={granularity}
                   onGranularity={chooseGranularity} data={data} busy={origins.isFetching}
                   blocks={data.by_currency.map((block) => ({
                     ...block, rows: block.origins.map((o) => ({
                       ...o, name: originName(info, o.key, o.name), average: o.average_order_value })),
                   }))} />
      )}
    </div>
  )
}
