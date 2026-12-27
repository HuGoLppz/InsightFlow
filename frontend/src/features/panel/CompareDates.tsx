/** Las dos fechas de «Otras fechas» (D86). */

import { useState, type FormEvent } from 'react'
import type { Period } from './period'
import { t } from '../../i18n'

export function CompareDates({ value, onApply }: { value: Period, onApply: (dates: Period) => void }) {
  const [draft, setDraft] = useState(value)
  const valid = Boolean(draft.from && draft.to) && draft.from <= draft.to

  function submit(event: FormEvent) {
    event.preventDefault()
    onApply(draft)
  }

  return (
    <form className="period-form compare-form" onSubmit={submit}>
      <div className="field">
        <label htmlFor="compare-from">{t('Comparar desde')}</label>
        <input id="compare-from" type="date" className="input" value={draft.from}
               onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="compare-to">{t('Comparar hasta')}</label>
        <input id="compare-to" type="date" className="input" value={draft.to}
               onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
      </div>
      <button type="submit" className="btn btn-secondary" disabled={!valid}>{t('Comparar')}</button>
    </form>
  )
}
