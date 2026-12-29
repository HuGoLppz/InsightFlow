/**
 * Ventas por región, dentro de su país, y la evolución de una (InsightFlow.md §7.3, D56).
 * Es la otra vista de «Países», y como ella va por moneda y no calcula nada.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { Loading } from '../../components/Loading'
import { formatCountry } from '../../format'
import type { Granularity, Period } from '../panel/period'
import { screenLinks } from '../sales/links'
import { SalesView, type SalesKind } from '../sales/SalesView'
import { t, tn } from '../../i18n'

/** Dos países pueden tener una región con el mismo nombre: la clave lleva las dos. */
const keyOf = (country: string, region: string) => JSON.stringify([country, region])

function partsOf(key: string): { country: string, region: string } {
  try {
    const [country, region] = JSON.parse(key) as string[]
    return { country, region }
  } catch {
    // Una dirección mal escrita: la API dirá que no hay ventas de ese lugar.
    return { country: 'none', region: key }
  }
}

export function RegionsView({ company, period, compare, granularity, onGranularity }: {
  company: Company, period: Period, compare: CompareQuery, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const regions = useQuery({
    queryKey: ['regions', company.id, period.from, period.to, compare],
    queryFn: () => api.listRegions(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const anyRegion = regions.data?.by_currency.some((block) => block.regions.some((r) => r.region !== null))
  const kind: SalesKind = {
    id: 'regions',
    title: (currency) => t('Ventas por región en {currency}', { currency }),
    caption: (currency, order) => t('Regiones con ventas en {currency}, {order}', { currency, order }),
    what: (currency) => t('regiones en {currency}', { currency }),
    total: (rows) => tn('de ventas netas en {n} región.', 'de ventas netas en {n} regiones.', { n: rows.length }),
    column: { label: t('Región'), noun: t('región') },
    group: { label: t('País'), noun: t('país') },
    more: t('Ver más regiones'),
    filter: (key) => {
      const { country, region } = partsOf(key)
      return { pais: country, region }
    },
    links: screenLinks(),
    evolution: (key, currency, by) => api.getRegionEvolution(company.id, period, currency, partsOf(key), by)
      .then(({ country, region, granularity: used, points }) => ({ key: keyOf(country, region), granularity: used, points })),
    exports: (currency) => (
      <ExportButtons company={company} table="regions" what={t('regiones en {currency}', { currency })}
                     scope={period} currency={currency} query={compare} />
    ),
  }
  if (regions.isPending) return <Loading shape="rows" text={t('Cargando regiones…')} />
  return (
    <>
      <ErrorMessage error={regions.error} />
      {regions.data && (
        <SalesView company={company} period={period} compare={compare} kind={kind} granularity={granularity}
                   onGranularity={onGranularity} data={regions.data} busy={regions.isFetching}
                   missing={!anyRegion && (
                     <div className="notice">
                       {t('Las ventas de este periodo no traen región. Si el archivo de origen la tiene, indica su columna en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
                     </div>
                   )}
                   blocks={regions.data.by_currency.map((block) => ({
                     ...block, rows: block.regions.map((r) => {
                       const name = r.region ?? t('Sin región')
                       const country = formatCountry(r)
                       return { ...r, key: keyOf(r.country_key, r.key), name, fullName: `${name} (${country})`, group: country }
                     }),
                   }))} />
      )}
    </>
  )
}
