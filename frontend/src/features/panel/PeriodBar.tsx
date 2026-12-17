/**
 * El selector de periodo del panel y de la pantalla de clientes: los atajos de
 * D27, contados hasta el último día con ventas, y dos fechas para uno a medida.
 */

import type { FormEvent } from 'react'
import { formatDate } from '../../format'
import { PRESETS } from './period'
import type { PeriodState } from './usePeriod'

export function PeriodBar({ state }: { state: PeriodState }) {
  const { selection, draft, setDraft, coverage } = state
  const draftValid = Boolean(draft.from && draft.to) && draft.from <= draft.to

  function submit(event: FormEvent) {
    event.preventDefault()
    state.applyDraft()
  }

  return (
    <>
      <div className="period-bar">
        <div className="segmented" role="group" aria-label="Atajos de periodo">
          {PRESETS.map(({ id, label }) => (
            <button key={id} type="button" className="segmented-item"
                    aria-pressed={'preset' in selection && selection.preset === id}
                    onClick={() => state.choosePreset(id)}>
              {label}
            </button>
          ))}
        </div>
        <form className="period-form" onSubmit={submit}>
          <div className="field">
            <label htmlFor="period-from">Desde</label>
            <input id="period-from" type="date" className="input" value={draft.from}
                   onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="period-to">Hasta</label>
            <input id="period-to" type="date" className="input" value={draft.to}
                   onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-secondary" disabled={!draftValid}>Ver periodo</button>
        </form>
      </div>
      <p className="muted small">
        Hay ventas confirmadas del {formatDate(coverage.first)} al {formatDate(coverage.last)}.
        Los atajos cuentan hasta el último día con ventas.
      </p>
    </>
  )
}
