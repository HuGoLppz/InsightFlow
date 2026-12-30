/**
 * Lo que se ve mientras llega algo: su hueco, del tamaño que tendrá, para que la página no salte
 * al llegar. El texto es para los lectores de pantalla.
 */

import './Loading.css'
import { t } from '../i18n'

type Shape = 'page' | 'chart' | 'map' | 'table' | 'rows' | 'groups' | 'figures' | 'lines'

const PARTS: Record<Shape, string[]> = {
  page: ['bar', 'line', 'figures', 'block'],
  chart: ['block'],
  map: ['line', 'map'],
  table: Array<string>(12).fill('row'),
  groups: ['figures'],
  figures: ['figures'],
  rows: ['row', 'row', 'row', 'row', 'row', 'row'],
  lines: ['line', 'line'],
}

export function Loading({ shape = 'lines', text }: { shape?: Shape, text?: string }) {
  return (
    <div className={`loading loading-${shape}`} role="status">
      <span className="visually-hidden">{text ?? t('Cargando…')}</span>
      {PARTS[shape].map((part, index) => <span key={index} className={`loading-${part}`} aria-hidden="true" />)}
    </div>
  )
}
