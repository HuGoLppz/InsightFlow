/**
 * Pantalla «Clientes» (InsightFlow.md §7.5, D32), en tres vistas (D132): la lista, con los grupos
 * como filtro; a quién recuperar; y cómo se comportan. La vista y el grupo van en la dirección.
 *
 * Todas las cifras, los nombres de los grupos y los textos de las limitaciones llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useLocation, useSearchParams } from 'react-router'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company, CurrencyNewReturning, CurrencyRfm } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { formatDate } from '../../format'
import { options, t, tn } from '../../i18n'
import { useComparison } from '../filters/useComparison'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { usePeriod } from '../panel/usePeriod'
import { SavedViews } from '../saved/SavedViews'
import { Coverage, CoverageNotices } from './Coverage'
import { CustomerList } from './CustomerList'
import { CustomerSpendSection } from './CustomerSpendSection'
import { useScreenLink } from '../filters/kept'
import { DecliningSection } from './DecliningSection'
import { DistributionSection } from './DistributionSection'
import { DroppedProductsSection } from './DroppedProductsSection'
import { GroupsFilter } from './GroupsFilter'
import { HowGroups } from './HowGroups'
import { LapsingSection } from './LapsingSection'
import { NewReturningSection } from './NewReturningSection'
import { RetentionSection } from './RetentionSection'
import { SecondPurchaseSection } from './SecondPurchaseSection'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Customers.css'

type ViewId = 'lista' | 'recuperar' | 'comportamiento'

const VIEWS = options<{ id: ViewId, label: string }, 'label'>([
  { id: 'lista', label: 'Lista' }, { id: 'recuperar', label: 'A recuperar' },
  { id: 'comportamiento', label: 'Comportamiento' }], 'label')

/** Un enlace a un apartado (`#lapsing-EUR`) abre la vista en la que está. */
function viewOf(hash: string): ViewId {
  if (/^#(lapsing|declining|dropped)-/.test(hash)) return 'recuperar'
  if (/^#(new-returning|second|retention|spend|distribution)-/.test(hash)) return 'comportamiento'
  return 'lista'
}

export function CustomersPage({ company }: { company: Company }) {
  return (
    <AnalysisPage company={company} title={t('Clientes')}
                  description={t('Tus clientes identificados: quién compra, quién vuelve y quién se está perdiendo, con las ventas confirmadas de {name}.', { name: company.name })}>
      {(coverage) => <CustomersBody company={company} {...coverage} />}
    </AnalysisPage>
  )
}

function CustomersBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const { hash } = useLocation()
  const [params, setParams] = useSearchParams()
  const view = VIEWS.find(({ id }) => id === params.get('ver'))?.id ?? viewOf(hash)
  const periodState = usePeriod({ first, last })
  const [place, setPlace] = usePlace()
  const comparison = useComparison(periodState)
  const period: Scope = { ...periodState.period, ...place }
  const rfm = useQuery({
    queryKey: ['rfm', company.id, period],
    queryFn: () => api.getRfm(company.id, period),
    placeholderData: keepPreviousData,
  })
  // D37: nuevos y recurrentes, con el mismo periodo.
  const newReturning = useQuery({
    queryKey: ['new-customers', company.id, period],
    queryFn: () => api.getNewReturning(company.id, period),
    enabled: view === 'comportamiento',
    placeholderData: keepPreviousData,
  })
  const blocks = rfm.data?.by_currency ?? []

  function choose(next: ViewId) {
    setParams((old) => {
      const address = new URLSearchParams(old)
      if (next === 'lista') address.delete('ver')
      else address.set('ver', next)
      return address
    })
  }

  return (
    <div className="stack panel">
      {/* En «A recuperar» no hay nada que comparar: cada lista ya dice con qué. */}
      <FilterBar company={company} state={periodState} comparison={view === 'lista' ? comparison : undefined}
                 place={[place, setPlace]} wholeHistory={view === 'recuperar'}
                 saved={<SavedViews company={company} screen="customers" period={periodState} />}
                 view={<SegmentedField label={t('Ver')} options={VIEWS} value={view} onChange={choose} />} />
      <ErrorMessage error={rfm.error} />
      {view === 'comportamiento' && <ErrorMessage error={newReturning.error} />}
      {rfm.isPending && <Loading shape="table" text={t('Cargando clientes…')} />}
      {rfm.data && (
        <div className="stack customers" aria-busy={rfm.isFetching}>
          {view !== 'recuperar' && (
            <p className="period-summary">
              {view === 'lista' && <span className="muted">{t('Los días sin comprar se cuentan hasta el {date}.', { date: formatDate(rfm.data.date_to) })}</span>}
              <PlaceSummary company={company} period={period} place={place} alone={view !== 'lista'} />
            </p>
          )}
          {view === 'lista' && Object.values(place).some(Boolean) && (
            <div className="notice">
              {t('Todo se calcula solo con las compras que cumplen el filtro: un cliente que también compra fuera puede estar aquí en otro grupo.')}
            </div>
          )}
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una tiene sus propios grupos: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una tiene sus propios grupos: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => (
            <section key={block.currency} aria-labelledby={`customers-${block.currency}`} className="currency-block">
              <h2 id={`customers-${block.currency}`} className={blocks.length === 1 ? 'visually-hidden' : undefined}>{t('Clientes en {currency}', { currency: block.currency })}</h2>
              {view === 'lista' && <ListView company={company} period={period} compare={comparison.query} block={block} />}
              {view === 'recuperar' && <RecoverView company={company} period={period} currency={block.currency} />}
              {view === 'comportamiento' && (
                <BehaviourView company={company} period={period} block={block} loading={newReturning.isPending}
                               tenure={newReturning.data?.by_currency.find((b) => b.currency === block.currency)} />
              )}
            </section>
          ))}
        </div>
      )}
    </div>
  )
}

function ListView({ company, period, compare, block }: {
  company: Company, period: Scope, compare: CompareQuery, block: CurrencyRfm,
}) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const link = useScreenLink(company)
  const { currency } = block
  const segments = useQuery({
    queryKey: ['segments', company.id, currency, period],
    queryFn: () => api.getSegments(company.id, period, currency),
    enabled: block.available,
    placeholderData: keepPreviousData,
  })
  const groups = segments.data?.available ? segments.data.groups : []
  // Donde no hay grupos no se ven sus botones: el elegido antes no puede seguir filtrando.
  const chosen = groups.find((group) => String(group.number) === params.get('grupo'))
  // Hasta saber qué grupos hay, no se pide la lista de uno.
  const ready = block.available && !(segments.isPending && params.has('grupo'))

  function choose(group: number | null) {
    setParams((old) => {
      const address = new URLSearchParams(old)
      if (group === null) address.delete('grupo')
      else address.set('grupo', String(group))
      return address
    }, { replace: true })
  }

  return (
    <>
      <CoverageNotices block={block} />
      <ErrorMessage error={segments.error} />
      {block.available && segments.isPending && <Loading shape="groups" text={t('Calculando los grupos…')} />}
      {segments.data && <GroupsFilter data={segments.data} currency={currency} period={period} longer={link('/clientes', { periodo: 'last12m' })}
                                      chosen={chosen?.number ?? null} onChoose={choose} />}
      {ready && <CustomerList company={company} period={period} compare={compare} currency={currency} groups={groups} chosen={chosen} />}
      {/* Con los grupos ya puestos, para no moverse cuando llegan. */}
      {!(block.available && segments.isPending) && <Coverage block={block} />}
      {segments.data && <HowGroups block={block} segments={segments.data} />}
    </>
  )
}

/** Mira toda la historia hasta el último día con ventas: el lugar cuenta, el periodo no. */
function RecoverView({ company, period, currency }: { company: Company, period: Scope, currency: string }) {
  return (
    <>
      <SectionIndex currency={currency} sections={[
        { id: 'lapsing', label: t('Se están perdiendo') },
        { id: 'declining', label: t('Compran menos') },
        { id: 'dropped', label: t('Han dejado de pedir') },
      ]} />
      <LapsingSection company={company} period={period} currency={currency} />
      <DecliningSection company={company} period={period} currency={currency} />
      <DroppedProductsSection company={company} period={period} currency={currency} />
    </>
  )
}

function BehaviourView({ company, period, block, tenure, loading }: {
  company: Company, period: Scope, block: CurrencyRfm, tenure: CurrencyNewReturning | undefined, loading: boolean,
}) {
  const { currency } = block
  return (
    <>
      <SectionIndex currency={currency} sections={[
        ...(tenure || loading ? [{ id: 'new-returning', label: t('Nuevos y recurrentes') }] : []),
        { id: 'second', label: t('Segunda compra') },
        { id: 'retention', label: t('Cuántos vuelven') },
        { id: 'spend', label: t('Cuánto gastan') },
        ...(block.available ? [{ id: 'distribution', label: t('Distribución') }] : []),
      ]} />
      {tenure && <NewReturningSection company={company} period={period} data={tenure} />}
      {/* Lo demás espera a lo de encima: si no, bajaría de golpe al llegar. */}
      {!tenure && loading ? <Loading shape="page" text={t('Calculando…')} /> : (
        <>
          <SecondPurchaseSection company={company} period={period} currency={currency} />
          <RetentionSection company={company} period={period} currency={currency} />
          <CustomerSpendSection company={company} period={period} currency={currency} />
          {block.available && <DistributionSection company={company} period={period} currency={currency} />}
        </>
      )}
    </>
  )
}

/** De aquí se salta a cada apartado de la vista (T51). */
function SectionIndex({ currency, sections }: { currency: string, sections: { id: string, label: string }[] }) {
  return (
    <nav className="section-index" aria-label={t('Apartados de clientes en {currency}', { currency })}>
      {sections.map(({ id, label }) => <a key={id} href={`#${id}-${currency}`}>{label}</a>)}
    </nav>
  )
}
