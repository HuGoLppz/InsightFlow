/**
 * El periodo de una pantalla. Va en la dirección (`periodo`, o `desde` y `hasta`) para que
 * aguante al recargar, al volver atrás y al cambiar de pantalla; si no dice nada, es el mes del
 * último día con ventas (D125).
 */

import { useContext, useState } from 'react'
import { useSearchParams } from 'react-router'
import { NotesCompany } from '../notes/context'
import { autoGranularity, periodFromAddress, presetPeriod, type Granularity, type Period, type Preset } from './period'

type Selection = { preset: Preset } | { custom: Period }
type Coverage = { first: string, last: string }

export type PeriodState = {
  coverage: Coverage
  /** El mes en que empieza el año de la empresa (D114). */
  yearStart: number
  selection: Selection
  period: Period
  choosePreset: (preset: Preset) => void
  chooseDates: (dates: Period) => void
}

const asSelection = (asked: Preset | Period): Selection => typeof asked === 'string' ? { preset: asked } : { custom: asked }

function periodState(coverage: Coverage, yearStart: number, selection: Selection,
                     choose: (selection: Selection) => void): PeriodState {
  return {
    coverage, yearStart, selection,
    period: 'preset' in selection ? presetPeriod(selection.preset, coverage, yearStart) : selection.custom,
    choosePreset: (preset) => choose({ preset }),
    chooseDates: (custom) => choose({ custom }),
  }
}

const useYearStart = () => useContext(NotesCompany)?.year_start_month ?? 1

export function usePeriod(coverage: Coverage): PeriodState {
  const [params, setParams] = useSearchParams()
  return periodState(coverage, useYearStart(), asSelection(periodFromAddress(params) ?? 'thisMonth'), (next) => {
    setParams((old) => {
      const result = new URLSearchParams(old)
      for (const name of ['periodo', 'desde', 'hasta']) result.delete(name)
      if ('custom' in next) {
        result.set('desde', next.custom.from)
        result.set('hasta', next.custom.to)
      } else if (next.preset !== 'thisMonth') result.set('periodo', next.preset)
      return result
    })
  })
}

/** Uno que no va en la dirección: el de la ficha de un cliente, que lleva ahí el de «Clientes» (D73). */
export function useOwnPeriod(coverage: Coverage, initial: Preset): PeriodState {
  const [selection, setSelection] = useState<Selection>({ preset: initial })
  return periodState(coverage, useYearStart(), selection, setSelection)
}

/** Cómo se agrupa la evolución: sola, según lo que dure el periodo (T30), hasta que se elige. Con otro periodo, vuelve a ir sola. */
export function useGranularity({ from, to }: Period): [Granularity, (granularity: Granularity) => void] {
  const [chosen, setChosen] = useState<Period & { granularity: Granularity } | null>(null)
  const granularity = chosen?.from === from && chosen.to === to ? chosen.granularity : autoGranularity({ from, to })
  return [granularity, (next) => setChosen({ from, to, granularity: next })]
}
