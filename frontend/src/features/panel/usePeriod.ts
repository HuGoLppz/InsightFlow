/** El periodo elegido en el panel o en la pantalla de clientes (D27). */

import { useContext, useState } from 'react'
import { NotesCompany } from '../notes/context'
import { presetPeriod, type Period, type Preset } from './period'

type Selection = { preset: Preset } | { custom: Period }
type Coverage = { first: string, last: string }

export type PeriodState = {
  coverage: Coverage
  /** El mes en que empieza el año de la empresa (D114). */
  yearStart: number
  selection: Selection
  period: Period
  draft: Period
  setDraft: (draft: Period) => void
  choosePreset: (preset: Preset) => void
  applyDraft: () => void
}

/** El periodo elegido, que empieza en un atajo o en unas fechas; `onChange` se avisa cada vez que el usuario lo cambia. */
export function usePeriod(coverage: Coverage, initial: Preset | Period, onChange?: () => void): PeriodState {
  const yearStart = useContext(NotesCompany)?.year_start_month ?? 1
  const [selection, setSelection] = useState<Selection>(
    typeof initial === 'string' ? { preset: initial } : { custom: initial })
  const period = 'preset' in selection ? presetPeriod(selection.preset, coverage, yearStart) : selection.custom
  const [draft, setDraft] = useState<Period>(period)
  return {
    coverage, yearStart, selection, period, draft, setDraft,
    choosePreset(preset) {
      setSelection({ preset })
      setDraft(presetPeriod(preset, coverage, yearStart))
      onChange?.()
    },
    applyDraft() {
      setSelection({ custom: draft })
      onChange?.()
    },
  }
}
