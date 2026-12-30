/**
 * Pantalla «Productos» (InsightFlow.md §7.2, D34 y D35), con el filtro por país
 * y región de §7.3. Se mira por modelos (D124), por productos, por categorías (D55) o por los que se
 * están parando (D83): `?ver=`. Sin decir nada, por modelos si los datos los traen (D132).
 *
 * Lo elegido va en la dirección (`?producto=`, `?modelo=` o `?categoria=`): en el ordenador se ve al
 * lado de la lista, y en el móvil y la tableta es su propia página. Todas las cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { useScreen } from '../../components/useScreen'
import { useComparison } from '../filters/useComparison'
import { usePlace, type Scope } from '../geography/usePlace'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { useGranularity, usePeriod } from '../panel/usePeriod'
import { SavedViews } from '../saved/SavedViews'
import { CategoriesView, CategoryPage } from './CategoriesView'
import { ModelPanel } from './ModelPanel'
import { ModelsView } from './ModelsView'
import { usePicked, type Picked, type ProductsViewId } from './picked'
import { ProductPanel } from './ProductPanel'
import { ProductsView } from './ProductsView'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import '../batches/Batches.css'
import './Products.css'
import { t, options } from '../../i18n'

const VIEWS = options<{ id: ProductsViewId, label: string }, 'label'>([
  { id: 'modelos', label: 'Modelos' }, { id: 'productos', label: 'Productos' },
  { id: 'categorias', label: 'Categorías' }, { id: 'parados', label: 'Se paran' }], 'label')

export function ProductsPage({ company }: { company: Company }) {
  const { picked, list } = usePicked()
  const alone = useScreen() === 'desktop' ? null : picked
  return (
    <AnalysisPage company={company} title={alone ? alone.name ?? alone.key.replace(/^label:/, '') : t('Productos')}
                  back={alone && <Link to={list} className="back-link">← {t('Productos')}</Link>}
                  part={alone ? `${alone.kind}:${alone.key}` : undefined}
                  description={alone ? undefined
                    : t('Ventas confirmadas de {name} por modelo, por producto o por categoría.', { name: company.name })}>
      {(coverage) => <ProductsBody company={company} alone={alone} {...coverage} />}
    </AnalysisPage>
  )
}

function ProductsBody({ company, alone, first, last }: {
  company: Company, alone: Picked | null, first: string, last: string,
}) {
  const api = useApi()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [place, setPlace] = usePlace()
  const { view: viewAddress, viewOf } = usePicked()
  const periodState = usePeriod({ first, last })
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const comparison = useComparison(periodState)
  const compare = comparison.query
  const period: Scope = { ...periodState.period, ...place }
  const asked = VIEWS.find(({ id }) => id === params.get('ver'))?.id ?? viewOf
  const models = useQuery({
    queryKey: ['models', company.id, period, compare],
    queryFn: () => api.listModels(company.id, period, compare),
    enabled: !alone && (asked === undefined || asked === 'modelos'),
    placeholderData: keepPreviousData,
  })
  const anyModel = models.data?.by_currency.some((block) => block.models.some((m) => m.model !== null))
  const view = asked ?? (models.isPending ? undefined : anyModel ? 'modelos' : 'productos')
  const props = { company, period, compare, granularity, onGranularity: chooseGranularity }

  return (
    <div className="stack panel">
      <FilterBar company={company} state={periodState} comparison={comparison} place={[place, setPlace]}
                 wholeHistory={!alone && view === 'parados'}
                 saved={<SavedViews company={company} screen="products" period={periodState} />}
                 view={!alone && (
                   <SegmentedField label={t('Ver por')} options={VIEWS} value={view ?? 'modelos'}
                                   onChange={(id) => void navigate(viewAddress(id))} />
                 )} />
      {alone && <PickedPage key={alone.key} {...props} picked={alone} />}
      {!alone && (
        <>
          {(view === undefined || view === 'modelos') && <ErrorMessage error={models.error} />}
          {(view === undefined || (view === 'modelos' && models.isPending)) && <Loading shape="rows" text={t('Cargando modelos…')} />}
          {view === 'modelos' && models.data && <ModelsView {...props} models={models.data} busy={models.isFetching} />}
          {view === 'categorias' && <CategoriesView {...props} />}
          {view === 'productos' && <ProductsView {...props} />}
          {view === 'parados' && <ProductsView {...props} stopping />}
        </>
      )}
    </div>
  )
}

function PickedPage({ picked, ...props }: { picked: Picked } & Parameters<typeof CategoriesView>[0]) {
  const { kind, key, name, currency } = picked
  if (kind === 'categoria') return <CategoryPage {...props} picked={picked} />
  if (kind === 'modelo') {
    return <ModelPanel {...props} alone currency={currency} model={key} name={name ?? key.replace(/^label:/, '')} />
  }
  return <ProductPanel {...props} alone currency={currency} code={key} name={name} />
}
