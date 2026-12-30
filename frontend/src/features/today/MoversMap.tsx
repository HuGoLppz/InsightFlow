/**
 * Qué sube y qué baja en cada tienda (T58 y D131): el color de cada casilla dice cuánto cambia, y
 * la cifra, siempre con su signo, en qué sentido. Qué filas y tiendas salen, y el nivel de color,
 * lo decide la API. En un móvil se ve una tienda cada vez, con su importe.
 */

import { useId, useState } from 'react'
import { Link } from 'react-router'
import type { Company, CurrencyMovers, Movers, MoversCell } from '../../api/types'
import { Segmented } from '../../components/SegmentedField'
import { useScreen } from '../../components/useScreen'
import { formatAmount, formatDateRange, formatMoney, formatPercentChange } from '../../format'
import { options, t, tn } from '../../i18n'
import type { Compared } from '../filters/useComparison'
import { useScreenLink } from '../filters/kept'

const UNITS = options([{ id: 'percent' as const, label: 'En %' }, { id: 'money' as const, label: 'En dinero' }], 'label')
type Unit = (typeof UNITS)[number]['id']

const LEVELS = [-3, -2, -1, 0, 1, 2, 3]
const levelClass = (level: number | null) =>
  !level ? 'level-0' : level > 0 ? `level-warm-${level}` : `level-cool-${-level}`

const hadNone = ({ previous }: MoversCell) => previous !== null && Number(previous) === 0

/** La variación con signo; «Nuevo» si antes no se vendía, y sin otro periodo, las ventas. */
function shown(cell: MoversCell, currency: string, comparing: boolean, unit: Unit): string {
  if (!comparing) return formatMoney(cell.net_sales, currency)
  if (unit === 'money') return cell.change === null ? '—' : formatMoney(cell.change, currency, true)
  if (cell.change_pct !== null) return formatPercentChange(cell.change_pct)
  return hadNone(cell) && Number(cell.net_sales) > 0 ? t('Nuevo') : '—'
}

/** Los dos importes: al pasar por encima. En la tabla del móvil, el de ahora está a la vista. */
function amounts(cell: MoversCell, currency: string): string {
  const now = formatAmount(cell.net_sales, currency)
  return cell.previous === null ? now : t('{now}, frente a {before}', { now, before: formatAmount(cell.previous, currency) })
}

export function MoversMap({ company, block, movers, comparison }: {
  company: Company, block: CurrencyMovers, movers: Movers, comparison: Compared,
}) {
  const id = useId()
  const phone = useScreen() === 'phone'
  const link = useScreenLink(company)
  const [chosen, setChosen] = useState('')
  const [unit, setUnit] = useState<Unit>('percent')
  const { currency, stores, rows } = block
  // Sin fechas, no hay con qué comparar.
  const { date_from: otherFrom, date_to: otherTo } = movers.comparison ?? {}
  const comparing = Boolean(otherFrom && otherTo)
  const categories = block.rows_are === 'category'
  const byStore = stores.length > 0
  // 0 son todas las tiendas; las demás casillas van en el orden de `stores`.
  const one = Math.max(stores.findIndex(({ key }) => key === chosen) + 1, 0)
  const names = [t('Todas'), ...stores.map(({ name }) => name ?? t('Sin tienda'))]
  const rowName = (name: string | null) => name ?? (categories ? t('Sin categoría') : t('Sin producto'))

  const title = comparing
    ? byStore ? t('Qué sube y qué baja en cada tienda') : t('Qué sube y qué baja')
    : byStore ? t('Qué se vende en cada tienda') : t('Qué se vende')
  const against = !otherFrom || !otherTo ? '' : comparison === 'year' ? t('los mismos días de un año antes')
    : formatDateRange(otherFrom, otherTo)
  const sub = comparing
    ? categories ? t('Ventas de cada categoría, frente a {other}.', { other: against })
      : t('Ventas de cada producto, frente a {other}.', { other: against })
    : categories ? t('Ventas de cada categoría en el periodo.')
      : t('Ventas de cada producto en el periodo.')

  return (
    <section aria-labelledby={id} className="today-part">
      <div className="movers-head">
        <h3 id={id}>{title}</h3>
        {comparing && <Segmented label={t('Ver el cambio')} options={UNITS} value={unit} onChange={setUnit} />}
      </div>
      <p className="today-sub">{sub}</p>
      {phone && byStore && (
        <select className="select movers-pick" aria-label={t('Tienda')} value={chosen} onChange={(e) => setChosen(e.target.value)}>
          <option value="">{t('Todas las tiendas')}</option>
          {stores.map(({ key, name }) => <option key={key} value={key}>{name ?? t('Sin tienda')}</option>)}
        </select>
      )}
      <table className={`movers ${phone ? 'movers-one' : ''} ${byStore ? '' : 'movers-total'}`}>
        <caption className="visually-hidden">{t('{title}, en {currency}', { title, currency })}</caption>
        <thead>
          <tr>
            <th scope="col"><span className="visually-hidden">{categories ? t('Categoría') : t('Producto')}</span></th>
            {phone || !byStore
              ? (
                <>
                  <th scope="col" className="movers-amount">{t('Ventas')}</th>
                  {comparing && <th scope="col">{t('Cambio')}</th>}
                </>
              )
              : names.map((name, index) => (
                <th key={index} scope="col">
                  {index === 0 ? name
                    : <Link to={link('/productos', { ver: categories ? 'categorias' : 'productos', tienda: stores[index - 1].key })}>{name}</Link>}
                </th>
              ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row">
                <Link to={link('/productos', {
                  ver: categories ? 'categorias' : 'productos', [categories ? 'categoria' : 'producto']: row.key,
                  ...(row.name ? { nombre: row.name } : {}), moneda: currency,
                })}>
                  {rowName(row.name)}
                </Link>
              </th>
              {phone || !byStore
                ? (
                  <>
                    <td className="movers-amount">{formatMoney(row.cells[one].net_sales, currency)}</td>
                    {comparing && <Cell cell={row.cells[one]} currency={currency} comparing unit={unit} />}
                  </>
                )
                : row.cells.map((cell, index) => <Cell key={index} cell={cell} currency={currency} comparing={comparing} unit={unit} />)}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="movers-foot">
        {comparing && (
          <p className="movers-scale" aria-hidden="true">
            {t('Menos')} {LEVELS.map((level) => <i key={level} className={levelClass(level)} />)} {t('Más')}
          </p>
        )}
        {block.more_rows > 0 && (
          <Link to={link('/productos', { ver: categories ? 'categorias' : 'productos' })}>
            {categories ? tn('Ver {n} categoría más', 'Ver {n} categorías más', { n: block.more_rows })
              : t('Ver todos los productos')}
          </Link>
        )}
        {block.more_stores > 0 && (
          <Link to={link('/ventas/tiendas')}>{tn('Ver {n} tienda más', 'Ver {n} tiendas más', { n: block.more_stores })}</Link>
        )}
        <details className="kpi-definition">
          <summary>{t('¿Cómo se lee?')}</summary>
          <p>{movers.definitions.movers}</p>
          {comparing && <p>{movers.definitions.level}</p>}
        </details>
      </div>
    </section>
  )
}

function Cell({ cell, currency, comparing, unit }: { cell: MoversCell, currency: string, comparing: boolean, unit: Unit }) {
  return <td className={levelClass(cell.level)} title={amounts(cell, currency)}>{shown(cell, currency, comparing, unit)}</td>
}
