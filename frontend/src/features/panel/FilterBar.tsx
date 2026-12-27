/**
 * Los filtros de una pantalla de análisis, en una sola barra: el periodo (los atajos de D27,
 * contados hasta el último día con ventas, y dos fechas para uno a medida) y los propios de
 * la pantalla.
 *
 * En un móvil, los atajos y `view` («Ver por») quedan a la vista y el resto se pliega (T51):
 * si no, los filtros ocupan la primera pantalla entera y las cifras empiezan en la segunda.
 */

import type { FormEvent, ReactNode } from 'react'
import { ChevronDownIcon, FilterIcon } from '../../components/icons'
import { useScreen } from '../../components/useScreen'
import { formatDate } from '../../format'
import { companyYear, PRESETS, yearLabel } from './period'
import type { PeriodState } from './usePeriod'
import './FilterBar.css'
import { t } from '../../i18n'

type Props = {
  state: PeriodState
  /** Lo que cambia la pantalla entera y no se pliega nunca. */
  view?: ReactNode
  /** Los demás filtros: el lugar, con qué se compara, el orden… */
  children?: ReactNode
  /** Guardar lo elegido y abrir lo guardado (D103); a la vista también en un móvil. */
  saved?: ReactNode
}

export function FilterBar({ state, view, children, saved }: Props) {
  const screen = useScreen()
  const phone = screen === 'phone'
  // En un ordenador, las fechas caben al lado de los atajos; donde no, va «Ver por».
  const datesFirst = screen === 'desktop'
  return (
    <section className="card filter-bar" aria-label={t('Filtros')}>
      <div className="filter-row">
        <Presets state={state} />
        {datesFirst ? <DateForm state={state} /> : view}
      </div>
      {phone
        ? (
          <details className="filter-more">
            <summary><FilterIcon />{t('Fechas y más filtros')}<ChevronDownIcon /></summary>
            <div className="filter-more-body">
              <DateForm state={state} />
              {children}
              <Hint state={state} />
            </div>
          </details>
        )
        : (
          <>
            {!datesFirst && <DateForm state={state} />}
            {((datesFirst && view) || children) && (
              <div className="filter-row">{datesFirst && view}{children}</div>
            )}
            <Hint state={state} />
          </>
        )}
      {saved}
    </section>
  )
}

function Presets({ state }: { state: PeriodState }) {
  const { selection } = state
  return (
    <div className="segmented period-presets" role="group" aria-label={t('Atajos de periodo')}>
      {PRESETS.map((preset) => (
        <button key={preset.id} type="button" className="segmented-item"
                aria-pressed={'preset' in selection && selection.preset === preset.id}
                onClick={() => state.choosePreset(preset.id)}>
          {preset.last && <><span className="preset-last">{t('Últimos')}</span>{' '}</>}{preset.label}
        </button>
      ))}
    </div>
  )
}

function DateForm({ state }: { state: PeriodState }) {
  const { draft, setDraft } = state
  const draftValid = Boolean(draft.from && draft.to) && draft.from <= draft.to

  function submit(event: FormEvent) {
    event.preventDefault()
    state.applyDraft()
  }

  return (
    <form className="period-form" onSubmit={submit}>
      <div className="field">
        <label htmlFor="period-from">{t('Desde')}</label>
        <input id="period-from" type="date" className="input" value={draft.from}
               onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="period-to">{t('Hasta')}</label>
        <input id="period-to" type="date" className="input" value={draft.to}
               onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
      </div>
      <button type="submit" className="btn btn-secondary" disabled={!draftValid}>{t('Ver periodo')}</button>
    </form>
  )
}

function Hint({ state: { coverage, selection, period, yearStart } }: { state: PeriodState }) {
  // Un año que no empieza en enero no se sabe cuál es solo con «Este año» (D114).
  const ownYear = yearStart !== 1 && 'preset' in selection && selection.preset === 'thisYear'
  return (
    <p className="muted filter-hint">
      {ownYear && <>{t('Año {year}: del {from} al {to}.', {
        year: yearLabel(companyYear(period.from, yearStart), yearStart),
        from: formatDate(period.from), to: formatDate(period.to),
      })}{' '}</>}
      {t('Hay ventas confirmadas del {from} al {to}. Los atajos cuentan hasta el último día con ventas.',
         { from: formatDate(coverage.first), to: formatDate(coverage.last) })}
    </p>
  )
}
