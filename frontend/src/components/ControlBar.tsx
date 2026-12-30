/**
 * La fila de controles de una pantalla que no filtra por periodo de análisis (existencias,
 * impuestos, informe del mes), con el aspecto de la barra de filtros. Se queda arriba al bajar.
 */

import type { ReactNode } from 'react'
import { t } from '../i18n'
import { Popover } from './Popover'
import { useScreen } from './useScreen'
import '../features/panel/FilterBar.css'

export function ControlBar({ children, end }: { children: ReactNode, end?: ReactNode }) {
  return (
    <section className="filter-bar no-print" aria-label={t('Filtros')}>
      {children}
      {end && <span className="filter-end">{end}</span>}
    </section>
  )
}

type Option<Id extends string> = { id: Id, label: string }

/** Una lista de opciones de las que se elige una. */
export function Choices<Id extends string>({ label, options, value, onChoose }: {
  label: string, options: readonly Option<Id>[], value: Id | null, onChoose: (id: Id) => void,
}) {
  return (
    <div className="choices" role="group" aria-label={label}>
      {options.map((option) => (
        <button key={option.id} type="button" className="choice" aria-pressed={option.id === value}
                onClick={() => onChoose(option.id)}>
          {option.label}
        </button>
      ))}
    </div>
  )
}

/** Un botón con lo elegido, que abre las demás opciones. */
export function ChoiceMenu<Id extends string>({ title, options, groups = [], value, onChoose }: {
  title: string, options: readonly Option<Id>[], value: Id, onChoose: (id: Id) => void,
  /** Más opciones, cada grupo con su título. */
  groups?: readonly { label: string, options: readonly Option<Id>[] }[],
}) {
  const chosen = [...options, ...groups.flatMap((group) => group.options)].find(({ id }) => id === value)
  return (
    <Popover title={title} label={<span><span className="visually-hidden">{title}: </span>{chosen?.label ?? value}</span>}>
      {(close) => {
        const choose = (id: Id) => { onChoose(id); close() }
        return (
          <div className="stack-sm">
            <Choices label={title} options={options} value={value} onChoose={choose} />
            {groups.map((group) => (
              <div key={group.label}>
                <h3 className="choices-title">{group.label}</h3>
                <Choices label={group.label} options={group.options} value={value} onChoose={choose} />
              </div>
            ))}
          </div>
        )
      }}
    </Popover>
  )
}

/** En un móvil dice solo «Imprimir». */
export function PrintButton({ disabled }: { disabled: boolean }) {
  const phone = useScreen() === 'phone'
  return (
    <button type="button" className="btn btn-primary print-button" disabled={disabled}
            aria-label={t('Imprimir o guardar como PDF')} onClick={() => window.print()}>
      {phone ? t('Imprimir') : t('Imprimir o guardar como PDF')}
    </button>
  )
}
