/**
 * El mapa de la portada: qué sube y qué baja en cada tienda, mes a mes, como un mapa del tiempo
 * (T58, D136). Es la tabla de «Hoy» con doce meses de la marca inventada de la demostración. Las
 * cifras y los colores los calcula la aplicación: ver demo/presentacion.spec.ts.
 */

import { useEffect, useId, useState } from 'react'
import { formatWholePercentChange } from '../../format'
import { perLanguage, t } from '../../i18n'
import { map, mapNames, storeNames } from '../content'
import data from '../mapData.json'
import './SalesMap.css'

type Cell = [change: number | 'new' | null, level: number]
type Month = { month: string, level: number, cells: Cell[][] }

const MONTHS = data.months as Month[]
const LAST = MONTHS.length - 1
const START = Math.max(MONTHS.findIndex(({ month }) => month.endsWith(`-${map.startMonth}`)), 0)
/** Lo que se queda cada mes al ver el año seguido. */
const STEP_MS = 1100

const longMonth = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', timeZone: 'UTC' }))
const shortMonth = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'short', timeZone: 'UTC' }))
const dateOf = (month: string) => new Date(`${month}-01T00:00:00Z`)
const before = (month: string) => {
  const date = dateOf(month)
  date.setUTCMonth(date.getUTCMonth() - 1)
  return date
}
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

const nameOf = (id: string) => mapNames[id] ?? storeNames[id] ?? id

function shown([change]: Cell): string {
  if (change === null) return '—'
  return change === 'new' ? t('Nuevo') : formatWholePercentChange(change)
}

export function SalesMap() {
  const titleId = useId()
  const [index, setIndex] = useState(START)
  const [playing, setPlaying] = useState(false)
  const { month, cells } = MONTHS[index]

  useEffect(() => {
    if (!playing) return
    const timer = setTimeout(() => {
      if (index === LAST) setPlaying(false)
      else setIndex(index + 1)
    }, STEP_MS)
    return () => clearTimeout(timer)
  }, [playing, index])

  function play() {
    if (!playing) setIndex(0)
    setPlaying(!playing)
  }

  const now = longMonth().format(dateOf(month))
  const title = t('{month}, frente a {before}', { month: now, before: longMonth().format(before(month)) })

  return (
    <div className="sales-map" role="group" aria-labelledby={titleId}>
      <div className="sales-map-head">
        <p className="sales-map-title" id={titleId}>{capital(title)}</p>
        <button type="button" className="btn lp-btn-line" onClick={play}>
          <svg width={14} height={14} viewBox="0 0 14 14" fill="currentColor" aria-hidden="true">
            {playing ? <path d="M2 2h10v10H2z" /> : <path d="M3 1.2v11.6L12.4 7z" />}
          </svg>
          {playing ? map.stop : map.play}
        </button>
      </div>

      <table>
        <caption className="visually-hidden">
          {t('Cambio de las ventas de cada categoría en cada tienda: {title}', { title })}
        </caption>
        <thead>
          <tr>
            <th scope="col"><span className="visually-hidden">{t('Categoría')}</span></th>
            <th scope="col">{map.all}</th>
            {data.stores.map((store) => <th key={store} scope="col">{nameOf(store)}</th>)}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, y) => (
            <tr key={row}>
              <th scope="row">{nameOf(row)}</th>
              {cells[y].map((cell, x) => (
                <td key={x} data-level={cell[1]} style={{ animationDelay: `${120 + (x + y) * 45}ms` }}>{shown(cell)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      <fieldset className="sales-map-year">
        <legend className="visually-hidden">{map.pick}</legend>
        {MONTHS.map((each, i) => (
          <label key={each.month} data-level={each.level}>
            <input type="radio" name="mes-del-mapa" value={each.month} checked={i === index}
                   aria-label={longMonth().format(dateOf(each.month))}
                   onChange={() => { setPlaying(false); setIndex(i) }} />
            <span aria-hidden="true">{shortMonth().format(dateOf(each.month)).replace('.', '')}</span>
          </label>
        ))}
      </fieldset>

      <div className="sales-map-foot">
        <p className="sales-map-scale" aria-hidden="true">
          {map.less} {[-3, -2, -1, 0, 1, 2, 3].map((level) => <i key={level} data-level={level} />)} {map.more}
        </p>
        <p>{map.sample}</p>
      </div>
    </div>
  )
}
