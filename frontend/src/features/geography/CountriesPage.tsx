/**
 * Pantalla «Países»: ventas por país, o por región (`?ver=regiones`, D56), y la
 * evolución de uno (InsightFlow.md §7.3, D36).
 *
 * Cada moneda va en su bloque, sin convertir ni sumar (D24). Las cifras y las
 * definiciones llegan de la API; aquí solo se elige el periodo y el país, y se da
 * formato. Cada país enlaza con sus productos («filtros por localización»).
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { formatCountry } from '../../format'
import { useComparison } from '../filters/useComparison'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { type Granularity, type Period } from '../panel/period'
import { useGranularity, usePeriod } from '../panel/usePeriod'
import { useChosen, withoutChosen } from '../sales/chosen'
import { screenLinks } from '../sales/links'
import { SalesView, type SalesKind } from '../sales/SalesView'
import { SavedViews } from '../saved/SavedViews'
import { RegionsView } from './RegionsView'
import '../panel/Panel.css'
import '../customers/Customers.css'
import './Analysis.css'
import { t, options, tn } from '../../i18n'

export function CountriesPage({ company }: { company: Company }) {
  const { alone, list } = useChosen()
  return (
    <AnalysisPage company={company} title={alone ? alone.name : t('Países')}
                  back={alone && <Link to={list} className="back-link">← {t('Países')}</Link>}
                  part={alone?.key}
                  description={alone ? undefined
                    : t('Ventas confirmadas de {name} por país o por región, y la evolución de cada uno.', { name: company.name })}>
      {(coverage) => <CountriesBody company={company} {...coverage} />}
    </AnalysisPage>
  )
}

const VIEWS = options([{ id: 'paises' as const, label: 'Países' }, { id: 'regiones' as const, label: 'Regiones' }], 'label')

function CountriesBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const [params, setParams] = useSearchParams()
  const { alone } = useChosen()
  const byRegion = params.get('ver') === 'regiones'
  const periodState = usePeriod({ first, last })
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const { period } = periodState
  const comparison = useComparison(periodState)
  const View = byRegion ? RegionsView : CountriesView

  return (
    <div className="stack panel">
      <FilterBar company={company} state={periodState} comparison={comparison}
                 saved={<SavedViews company={company} screen="countries" period={periodState} />} view={!alone && (
        <SegmentedField label={t('Ver por')} options={VIEWS} value={byRegion ? 'regiones' : 'paises'}
                        onChange={(id) => setParams((old) => {
                          const next = withoutChosen(old)
                          if (id === 'regiones') next.set('ver', id)
                          else next.delete('ver')
                          return next
                        })} />
      )} />
      <View company={company} period={period} compare={comparison.query} granularity={granularity}
            onGranularity={chooseGranularity} />
    </div>
  )
}

function CountriesView({ company, period, compare, granularity, onGranularity }: {
  company: Company, period: Period, compare: CompareQuery, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const countries = useQuery({
    queryKey: ['countries', company.id, period.from, period.to, compare],
    queryFn: () => api.listCountries(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const kind: SalesKind = {
    id: 'countries',
    title: (currency) => t('Ventas por país en {currency}', { currency }),
    caption: (currency, order) => t('Países con ventas en {currency}, {order}', { currency, order }),
    what: (currency) => t('países en {currency}', { currency }),
    total: (rows) => tn('de ventas netas en {n} país.', 'de ventas netas en {n} países.', { n: rows.length }),
    column: { label: t('País'), noun: t('país') },
    more: t('Ver más países'),
    filter: (key) => ({ pais: key }),
    links: screenLinks(),
    evolution: (key, currency, by) => api.getCountryEvolution(company.id, period, currency, key, by)
      .then(({ country, granularity: used, points }) => ({ key: country, granularity: used, points })),
    exports: (currency) => (
      <ExportButtons company={company} table="countries" what={t('países en {currency}', { currency })}
                     scope={period} currency={currency} query={compare} />
    ),
  }
  if (countries.isPending) return <Loading shape="rows" text={t('Cargando países…')} />
  return (
    <>
      <ErrorMessage error={countries.error} />
      {countries.data && (
        <SalesView company={company} period={period} compare={compare} kind={kind} granularity={granularity}
                   onGranularity={onGranularity} data={countries.data} busy={countries.isFetching}
                   blocks={countries.data.by_currency.map((block) => ({
                     ...block, rows: block.countries.map((c) => ({
                       ...c, name: formatCountry(c),
                       under: c.country_code === null && c.country_label !== null ? t('sin código ISO') : undefined,
                     })),
                   }))} />
      )}
    </>
  )
}

/** Las definiciones de la API, plegadas al final (§7.1: cada cifra dice cómo se calcula). */
/** `names`: cómo se llama cada cosa, cuando su texto no lo dice. */
export function Definitions({ definitions, names = {} }: { definitions: Record<string, string>, names?: Record<string, string> }) {
  return (
    <details className="card definitions">
      <summary>{t('¿Cómo se calcula?')}</summary>
      <ul>
        {Object.entries(definitions).map(([key, text]) => <li key={key}>{names[key] && <strong>{names[key]}: </strong>}{text}</li>)}
      </ul>
    </details>
  )
}
