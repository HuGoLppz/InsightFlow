/**
 * Pantalla «Horarios» (IMPROVEMENTS.md, mejora 18; D81): qué días y a qué horas se vende, para
 * decidir a qué hora abrir y cuántos turnos poner.
 *
 * Por moneda (D24). Las medias, los totales y las mejores y peores franjas llegan de la API;
 * aquí solo se decide la intensidad del fondo de cada celda.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState, type CSSProperties } from 'react'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyTimes, TimesSlot } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatDateRange, formatInteger, formatPercent, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { NoSales } from '../panel/PanelPage'
import { periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { perLanguage, t, tn, options } from '../../i18n'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Schedule.css'

const dayName = (weekday: number) => [
  t('Lunes'), t('Martes'), t('Miércoles'), t('Jueves'), t('Viernes'), t('Sábado'), t('Domingo'),
][weekday]
const shortDay = (weekday: number) => [t('Lu'), t('Ma'), t('Mi'), t('Ju'), t('Vi'), t('Sá'), t('Do')][weekday]

/** Los días (0 = lunes) desde el primero de la semana de la empresa (D114). */
const daysFrom = (first: number) => [0, 1, 2, 3, 4, 5, 6].map((index) => (first + index) % 7)

const METRICS = options([{ id: 'net_sales' as const, label: 'Ventas netas' }, { id: 'orders' as const, label: 'Pedidos' }], 'label')
type Metric = (typeof METRICS)[number]['id']

// Lo más intenso del fondo, como en la tabla de retención: con más acento se perdería contraste.
const MAX_TINT = 50

// En una celda caben pocas letras: «1,5k». La cifra entera está en la tabla de todas las cifras.
const short = perLanguage((which) => new Intl.NumberFormat(which, { maximumFractionDigits: 1 }))
function cellText(value: number): string {
  const size = Math.abs(value)
  if (size >= 1_000_000) return `${short().format(value / 1_000_000)}M`
  if (size >= 1000) return `${short().format(value / 1000)}k`
  return short().format(size >= 10 ? Math.round(value) : value)
}

const clock = (hour: number) => `${hour}:00`

export function SchedulePage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>{t('Horarios')}</h1>
        <p className="muted">{t('Qué días y a qué horas vende más {name}, y cuándo casi nada.', { name: company.name })}</p>
      </header>
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <ScheduleBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function ScheduleBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [place, setPlace] = usePlace()
  const [chosen, setChosen] = useState<Metric>('net_sales')
  const [params] = useSearchParams()
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? 'last12m')
  const period: Scope = { ...periodState.period, ...place }
  const times = useQuery({
    queryKey: ['sales-times', company.id, period],
    queryFn: () => api.getSalesTimes(company.id, period),
    placeholderData: keepPreviousData,
  })
  const data = times.data
  const blocks = data?.by_currency ?? []

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="schedule" period={periodState} />} view={(
        <SegmentedField label={t('Ver')} options={METRICS} value={chosen} onChange={setChosen} />
      )}>
        <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
      </FilterBar>
      <ErrorMessage error={times.error} />
      {times.isPending && <p className="muted">{t('Cargando…')}</p>}
      {data && (
        <div className="stack" aria-busy={times.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(data.date_from, data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
            {' '}· {t('Horas de {timezone}', { timezone: data.timezone })}
          </p>
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => <CurrencyBlock key={block.currency} block={block} chosen={chosen} weekStart={company.week_start} />)}
          <Definitions definitions={data.definitions} />
        </div>
      )}
    </div>
  )
}

function CurrencyBlock({ block, chosen, weekStart }: { block: CurrencyTimes, chosen: Metric, weekStart: number }) {
  const { currency } = block
  const id = `schedule-${currency}`
  // Sin número de pedido en alguna venta no se cuentan pedidos: quedan las ventas.
  const metric: Metric = block.orders === null ? 'net_sales' : chosen
  const ranking = block.highlights[metric]
  const slotText = (value: string) => metric === 'orders'
    ? t('{value} pedidos de media', { value: formatQuantity(value) })
    : t('{value} de media', { value: formatAmount(value, currency) })

  return (
    <section aria-labelledby={id} className="currency-block stack-sm">
      <h2 id={id}>{t('Ventas en {currency}', { currency })}</h2>
      {!block.has_hours && (
        <div className="notice">
          {t('Los archivos de estas ventas solo traen la fecha, sin la hora. Por eso se ven los días de la semana, pero no las horas.')}
        </div>
      )}
      {block.has_hours && block.timed_share_pct !== null && Number(block.timed_share_pct) < 100 && (
        <div className="notice notice-warn">
          {t('Las horas salen del {percent} de las ventas netas, las que traen la hora. El resto solo cuenta en los días de la semana.',
             { percent: formatPercent(block.timed_share_pct) })}
        </div>
      )}
      {block.orders === null && chosen === 'orders' && (
        <div className="notice">{t('No se pueden contar los pedidos: hay ventas sin número de documento.')}</div>
      )}
      {ranking && ranking.best.length > 0 && (
        <div className="schedule-highlights">
          <Slots title={t('Cuándo se vende más')} slots={ranking.best} text={slotText} />
          {ranking.worst.length > 0 && <Slots title={t('Cuándo se vende menos')} slots={ranking.worst} text={slotText} />}
        </div>
      )}
      {block.has_hours && <HeatTable block={block} metric={metric} weekStart={weekStart} />}
      <WeekdayTable block={block} weekStart={weekStart} />
      {block.has_hours && <AllSlots block={block} weekStart={weekStart} />}
    </section>
  )
}

function Slots({ title, slots, text }: { title: string, slots: TimesSlot[], text: (value: string) => string }) {
  return (
    <div className="card schedule-slots">
      <h3>{title}</h3>
      <ol aria-label={title}>
        {slots.map((s) => (
          <li key={`${s.weekday}-${s.hour}`}>
            <span>{s.hour === null ? dayName(s.weekday)
              : t('{day}, de {from} a {to}', { day: dayName(s.weekday), from: clock(s.hour), to: clock(s.hour + 1) })}</span>
            <strong>{text(s.value)}</strong>
          </li>
        ))}
      </ol>
    </div>
  )
}

function HeatTable({ block, metric, weekStart }: { block: CurrencyTimes, metric: Metric, weekStart: number }) {
  const average = metric === 'orders' ? 'avg_orders' : 'avg_net_sales'
  const values = new Map(block.cells.map((c) => [`${c.weekday}-${c.hour}`, c[average]]))
  const highest = Math.max(0, ...block.cells.map((c) => Number(c[average] ?? 0)))
  return (
    <>
      <table className="table schedule-heat">
        <caption>
          {metric === 'orders'
            ? t('Pedidos de media por día y hora, en {currency}', { currency: block.currency })
            : t('Ventas netas de media por día y hora, en {currency}', { currency: block.currency })}
        </caption>
        <thead>
          <tr>
            <th scope="col">{t('Hora@@del día')}</th>
            {daysFrom(weekStart).map((weekday) => (
              <th key={weekday} scope="col" className="num">
                <abbr title={dayName(weekday)} aria-label={dayName(weekday)}>{shortDay(weekday)}</abbr>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {block.hours.map((hour) => (
            <tr key={hour}>
              <th scope="row" className="nowrap">{hour} h</th>
              {daysFrom(weekStart).map((weekday) => {
                const value = values.get(`${weekday}-${hour}`)
                const number = Number(value ?? 0)
                return (
                  <td key={weekday} className="num schedule-cell"
                      style={{ '--tint': `${highest > 0 ? Math.max(number, 0) / highest * MAX_TINT : 0}%` } as CSSProperties}>
                    {value == null ? '—' : cellText(number)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        {t('Cuanto más azul, más se vende. «k» son miles. — Sin cifra: el periodo no tiene ningún día así.')}
      </p>
    </>
  )
}

const amount = (value: string | null) => value === null ? '—' : formatAmount(value)
const count = (value: string | number | null) => value === null ? '—' : formatQuantity(value)

function WeekdayTable({ block, weekStart }: { block: CurrencyTimes, weekStart: number }) {
  return (
    <div className="table-wrap">
      <table className="table table-records">
        <caption>{t('Ventas y pedidos por día de la semana, en {currency}', { currency: block.currency })}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Día')}</th>
            <th scope="col" className="num">{t('Días del periodo')}</th>
            <th scope="col" className="num">{t('Ventas netas de media')}</th>
            <th scope="col" className="num">{t('Ventas netas en total')}</th>
            <th scope="col" className="num">{t('Pedidos de media')}</th>
            <th scope="col" className="num">{t('Pedidos en total')}</th>
          </tr>
        </thead>
        <tbody>
          {daysFrom(weekStart).flatMap((weekday) => block.days.filter((d) => d.weekday === weekday)).map((d) => (
            <tr key={d.weekday}>
              <th scope="row" className="cell-title">{dayName(d.weekday)}</th>
              <td className="num" data-label={t('Días:')}>{formatInteger(d.days)}</td>
              <td className="num" data-label={t('Media:')}>{amount(d.avg_net_sales)}</td>
              <td className="num" data-label={t('Total:')}>{amount(d.net_sales)}</td>
              <td className="num" data-label={t('Pedidos de media:')}>{count(d.avg_orders)}</td>
              <td className="num" data-label={t('Pedidos:')}>{count(d.orders)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Las cifras enteras de cada franja, para quien no distingue los colores o las quiere exactas. */
function AllSlots({ block, weekStart }: { block: CurrencyTimes, weekStart: number }) {
  const [open, setOpen] = useState(false)
  return (
    <details className="kpi-definition" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{t('Ver todas las cifras por hora')}</summary>
      {open && (
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Cada franja con alguna venta, en {currency}', { currency: block.currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Día y hora')}</th>
                <th scope="col" className="num">{t('Ventas netas de media')}</th>
                <th scope="col" className="num">{t('Ventas netas en total')}</th>
                <th scope="col" className="num">{t('Pedidos de media')}</th>
                <th scope="col" className="num">{t('Pedidos en total')}</th>
              </tr>
            </thead>
            <tbody>
              {daysFrom(weekStart).flatMap((weekday) => block.cells.filter((c) => c.weekday === weekday
                && (c.orders || Number(c.net_sales) !== 0))).map((c) => (
                <tr key={`${c.weekday}-${c.hour}`}>
                  <th scope="row" className="cell-title">{dayName(c.weekday)}, {clock(c.hour)}</th>
                  <td className="num" data-label={t('Media:')}>{amount(c.avg_net_sales)}</td>
                  <td className="num" data-label={t('Total:')}>{amount(c.net_sales)}</td>
                  <td className="num" data-label={t('Pedidos de media:')}>{count(c.avg_orders)}</td>
                  <td className="num" data-label={t('Pedidos:')}>{count(c.orders)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  )
}
