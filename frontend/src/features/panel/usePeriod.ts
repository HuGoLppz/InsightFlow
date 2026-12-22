/** El periodo elegido en el panel o en la pantalla de clientes (D27). */

import { useState } from 'react'
import { presetPeriod, type Period, type Preset } from './period'

type Selection = { preset: Preset } | { custom: Period }
type Coverage = { first: string, last: string }

export type PeriodState = {
  coverage: Coverage
  selection: Selection
  period: Period
  draft: Period
  setDraft: (draft: Period) => void
  choosePreset: (preset: Preset) => void
  applyDraft: () => void
}

/** El periodo elegido, que empieza en un atajo o en unas fechas; `onChange` se avisa cada vez que el usuario lo cambia. */
export function usePeriod(coverage: Coverage, initial: Preset | Period, onChange?: () => void): PeriodState {
  const [selection, setSelection] = useState<Selection>(
    typeof initial === 'string' ? { preset: initial } : { custom: initial })
  const period = 'preset' in selection ? presetPeriod(selection.preset, coverage) : selection.custom
  const [draft, setDraft] = useState<Period>(period)
  return {
    coverage, selection, period, draft, setDraft,
    choosePreset(preset) {
      setSelection({ preset })
      setDraft(presetPeriod(preset, coverage))
      onChange?.()
    },
    applyDraft() {
      setSelection({ custom: draft })
      onChange?.()
    },
  }
}
