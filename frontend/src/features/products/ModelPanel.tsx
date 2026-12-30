/** La ficha de un modelo: su evolución, cada talla y color con sus existencias, y con qué se compra (D124, D132). */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useId, useState } from 'react'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company, ModelDetail } from '../../api/types'
import { Loading } from '../../components/Loading'
import { currencySign, formatAmount, formatDate, formatQuantity } from '../../format'
import { t } from '../../i18n'
import { Definitions } from '../geography/CountriesPage'
import { ShareCell } from '../geography/ShareCell'
import { largest } from '../geography/shares'
import type { Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import type { Granularity } from '../panel/period'
import { salesFigure } from './figures'
import { Figures, PickedPanel } from './PickedLayout'
import { TogetherCard } from './TogetherCard'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const SHOWN = 20

export function ModelPanel({ company, period, compare, currency, model, name, granularity, onGranularity, alone }: {
  company: Company, period: Scope, compare: CompareQuery, currency: string, model: string, name: string,
  granularity: Granularity, onGranularity: (g: Granularity) => void, alone?: boolean,
}) {
  const api = useApi()
  const detail = useQuery({
    queryKey: ['model', company.id, currency, model, period, granularity, compare],
    queryFn: () => api.getModel(company.id, period, currency, model, granularity, compare),
    placeholderData: keepPreviousData,
  })
  // Mientras llega el elegido, lo que hay es del anterior.
  const shown = detail.data?.key === model ? detail.data : undefined

  return (
    <PickedPanel name={name} alone={alone} busy={detail.isFetching}>
      {!shown && detail.isPending && <Loading shape="figures" />}
      {shown && (
        <Figures figures={[
          salesFigure(shown.net_sales, currency, shown.compared),
          { label: t('Unidades'), value: shown.units === null ? '—' : formatQuantity(shown.units) },
          ...(shown.stock_date === null ? [] : [{
            label: t('Existencias'), value: shown.stock === null ? '—' : formatQuantity(shown.stock),
            note: shown.stock === null
              ? t('Sus códigos no están en la foto de existencias del {date}.', { date: formatDate(shown.stock_date) })
              : t('Unidades el {date}, el día de la última foto.', { date: formatDate(shown.stock_date) }),
          }]),
        ]} />
      )}
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart
          currency={currency} series={shown} period={period}
          granularity={shown?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={onGranularity}
          definition={undefined} loading={detail.isFetching} error={detail.error} />
      </Suspense>
      {shown && <Variants key={shown.key} detail={shown} />}
      <TogetherCard company={company} period={period} currency={currency} kind="modelo" id={model} name={name} />
    </PickedPanel>
  )
}

function Variants({ detail }: { detail: ModelDetail }) {
  const { currency, variants } = detail
  const id = useId()
  const [shown, setShown] = useState(SHOWN)
  const withSize = variants.some((v) => v.size !== null)
  const withColor = variants.some((v) => v.color !== null)
  const withStock = detail.stock_date !== null
  const withMargin = variants.some((v) => v.margin)
  const most = largest(variants)

  return (
    <section aria-labelledby={id} className="card stack-sm">
      <h4 id={id}>{t('Tallas y colores')}</h4>
      {!withSize && !withColor && (
        <p>{t('Sus ventas no traen talla ni color. Indica sus columnas en el perfil al importar.')}</p>
      )}
      {(withSize || withColor) && (
        <>
          <div className="table-wrap">
            <table className="table table-records only-main">
              <caption className="visually-hidden">{t('Tallas y colores de {name}, de más a menos ventas netas', { name: detail.model })}</caption>
              <thead>
                <tr>
                  {withSize && <th scope="col">{t('Talla')}</th>}
                  {withColor && <th scope="col">{t('Color')}</th>}
                  <th scope="col" className="num">{t('Unidades')}</th>
                  <th scope="col" className="num">{t('Ventas netas')}</th>
                  <th scope="col">{t('Peso')}</th>
                  {withStock && <th scope="col" className="num">{t('Existencias')}</th>}
                  {withMargin && <MarginHeaders />}
                </tr>
              </thead>
              <tbody>
                {variants.slice(0, shown).map((v) => (
                  <tr key={`${v.size_key}|${v.color_key}`}>
                    {withSize && <td className="cell-title">{v.size ?? t('Sin talla')}</td>}
                    {withColor && (
                      <td className={withSize ? undefined : 'cell-title'} data-label={withSize ? t('Color') : undefined}>
                        {v.color ?? t('Sin color')}
                      </td>
                    )}
                    <td className="num" data-label={t('Unidades')}>{v.units === null ? '—' : formatQuantity(v.units)}</td>
                    <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(v.net_sales)}</td>
                    <td data-label={t('Peso')}><ShareCell share={v.share_pct} most={most} /></td>
                    {withStock && (
                      <td className="num" data-label={t('Existencias')}>{v.stock === null ? '—' : formatQuantity(v.stock)}</td>
                    )}
                    {withMargin && <MarginCells margin={v.margin} currency={currency} />}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {variants.length > shown && (
            <div>
              <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
                {t('Ver más tallas y colores')}
              </button>
            </div>
          )}
          {withStock && variants.some((v) => v.stock === null) && (
            <p className="muted small">
              {t('— Sin existencias conocidas: su código no está en la foto, o es el mismo para varias tallas o colores.')}
            </p>
          )}
          <Definitions definitions={detail.definitions} />
        </>
      )}
    </section>
  )
}
