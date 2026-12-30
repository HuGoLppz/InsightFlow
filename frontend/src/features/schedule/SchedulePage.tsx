/**
 * Pantalla «Horarios» (IMPROVEMENTS.md, mejora 18; D81): qué días y a qué horas se vende, para
 * decidir a qué hora abrir y cuántos turnos poner.
 *
 * Por moneda (D24). Las medias, los totales y las mejores y peores franjas llegan de la API;
 * aquí solo se decide la intensidad del fondo de cada celda.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState, type CSSProperties } from 'react'
import { useApi } from '../../api/context'
import type { Company, CurrencyTimes, TimesSlot } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatInteger, formatMoney, formatPercent, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { compactAmount } from '../panel/chartLabels'
import { usePeriod } from '../panel/usePeriod'
import { t, tn, options } from '../../i18n'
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

// En una celda no caben los céntimos, y a partir de 10.000 se abrevia como en los gráficos
// («12,5 mil»). La cifra entera está en la tabla de todas las cifras.
function cellText(value: number): string {
  const size = Math.abs(value)
  if (size >= 10_000) return compactAmount(value)
  return size >= 10 ? formatInteger(Math.round(value)) : formatQuantity(value.toFixed(1))
}

const clock = (hour: number) => `${hour}:00`

export function SchedulePage({ company }: { company: Company }) {
  return (
    <AnalysisPage company={company} title={t('Horarios')}
                  description={t('Qué días y a qué horas vende más {name}, y cuándo casi nada.', { name: company.name })}>
      {(coverage) => <ScheduleBody company={company} {...coverage} />}
    </AnalysisPage>
  )
}

function ScheduleBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [place, setPlace] = usePlace()
  const [chosen, setChosen] = useState<Metric>('net_sales')
  const periodState = usePeriod({ first, last })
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
      <FilterBar company={company} state={periodState} place={[place, setPlace]}
                 saved={<SavedViews company={company} screen="schedule" period={periodState} />} view={(
        <SegmentedField label={t('Ver')} options={METRICS} value={chosen} onChange={setChosen} />
      )} />
      <ErrorMessage error={times.error} />
      {times.isPending && <Loading shape="page" />}
      {data && (
        <div className="stack" aria-busy={times.isFetching}>
          <p className="period-summary">
            <span className="muted">{t('Horas de {timezone}', { timezone: data.timezone })}</span>
            <PlaceSummary company={company} period={period} place={place} />
          </p>
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => <CurrencyBlock key={block.currency} block={block} alone={blocks.length === 1} chosen={chosen} weekStart={company.week_start} />)}
          <Definitions definitions={data.definitions} />
        </div>
      )}
    </div>
  )
}

function CurrencyBlock({ block, alone, chosen, weekStart }: { block: CurrencyTimes, alone: boolean, chosen: Metric, weekStart: number }) {
  const { currency } = block
  const id = `schedule-${currency}`
  // Sin número de pedido en alguna venta no se cuentan pedidos: quedan las ventas.
  const metric: Metric = block.orders === null ? 'net_sales' : chosen
  const ranking = block.highlights[metric]
  const slotText = (value: string) => metric === 'orders'
    ? t('{value} pedidos de media', { value: formatQuantity(value) })
    : t('{value} de media', { value: formatMoney(value, currency) })
  const first = ranking?.best[0]
  // El mejor día y la mejor hora no tienen por qué coincidir: van en dos frases (D135).
  const average = (day: CurrencyTimes['days'][number]) => Number((metric === 'orders' ? day.avg_orders : day.avg_net_sales) ?? -Infinity)
  const best = block.has_hours ? block.days.reduce<CurrencyTimes['days'][number] | null>(
    (top, day) => (top === null || average(day) > average(top) ? day : top), null) : null
  const bestValue = best && (metric === 'orders' ? best.avg_orders : best.avg_net_sales)

  return (
    <section aria-labelledby={id} className="currency-block stack-sm">
      <h2 id={id} className={alone ? 'visually-hidden' : undefined}>{t('Ventas en {currency}', { currency })}</h2>
      {first && (
        <p className="schedule-answer">
          {best && bestValue && <>
            {metric === 'orders' ? t('El día con más pedidos:') : t('Tu mejor día:')}{' '}
            <strong>{dayName(best.weekday).toLocaleLowerCase()}</strong>, {slotText(String(bestValue))}.{' '}
          </>}
          {first.hour === null ? (metric === 'orders' ? t('El día con más pedidos:') : t('Tu mejor día:'))
            : metric === 'orders' ? t('La hora con más pedidos:') : t('Tu mejor hora:')}{' '}
          <strong>{slotName(first).toLocaleLowerCase()}</strong>, {slotText(first.value)}.
        </p>
      )}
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
      <div className={block.has_hours ? 'schedule-map' : undefined}>
        {block.has_hours && <HeatTable block={block} metric={metric} weekStart={weekStart} />}
        {ranking && ranking.best.length > 0 && (
          <div className="schedule-highlights">
            <Slots title={t('Cuándo se vende más')} slots={ranking.best} text={slotText} />
            {ranking.worst.length > 0 && (
              <Slots title={t('Cuándo se vende menos')} slots={ranking.worst} text={slotText}
                     note={block.has_hours && t('En tu horario habitual.')} />
            )}
          </div>
        )}
      </div>
      <WeekdayTable block={block} weekStart={weekStart} />
      {block.has_hours && <AllSlots block={block} weekStart={weekStart} />}
    </section>
  )
}

const slotName = (slot: TimesSlot) => slot.hour === null ? dayName(slot.weekday)
  : t('{day}, de {from} a {to}', { day: dayName(slot.weekday), from: clock(slot.hour), to: clock(slot.hour + 1) })

function Slots({ title, slots, text, note }: {
  title: string, slots: TimesSlot[], text: (value: string) => string, note?: string | false,
}) {
  return (
    <div className="schedule-slots">
      <h3>{title}</h3>
      {note && <p className="muted small">{note}</p>}
      <ol aria-label={title}>
        {slots.map((s) => (
          <li key={`${s.weekday}-${s.hour}`}>
            <span>{slotName(s)}</span>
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
    <div className="schedule-heat-part">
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
        <span className="schedule-scale" aria-hidden="true" />{' '}
        {t('Cuanto más color tiene una casilla, más se vende. Una raya: el periodo no tiene ningún día así.')}
      </p>
    </div>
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
    <details className="disclosure" onToggle={(e) => setOpen(e.currentTarget.open)}>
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
