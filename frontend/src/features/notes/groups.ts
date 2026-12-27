/** Qué notas caen en qué columnas de un gráfico; las que se tocan van juntas (D104). */

import type { ChartNote } from '../../api/types'
import { bucketEnd, type Granularity } from '../panel/period'

export type NoteGroup = {
  /** El número con el que sale en el gráfico y en la lista. */
  number: number
  /** La primera y la última columna que marca (su primer día). */
  first: string
  last: string
  notes: ChartNote[]
}

export function touches(note: ChartNote, start: string, granularity: Granularity): boolean {
  return note.date_from <= bucketEnd(start, granularity) && note.date_to >= start
}

/** `starts`: el primer día de cada columna, en orden. `notes`: ordenadas por su fecha inicial. */
export function noteGroups(notes: ChartNote[], starts: string[], granularity: Granularity): NoteGroup[] {
  const groups: { from: number, to: number, notes: ChartNote[] }[] = []
  for (const note of notes) {
    const inside = starts.map((start, i) => touches(note, start, granularity) ? i : -1).filter((i) => i >= 0)
    if (inside.length === 0) continue
    const from = inside[0], to = inside[inside.length - 1]
    const previous = groups.at(-1)
    if (previous && from <= previous.to) {
      previous.to = Math.max(previous.to, to)
      previous.notes.push(note)
    } else groups.push({ from, to, notes: [note] })
  }
  return groups.map((group, i) => ({
    number: i + 1, first: starts[group.from], last: starts[group.to], notes: group.notes,
  }))
}
