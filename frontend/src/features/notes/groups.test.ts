import { describe, expect, it } from 'vitest'
import type { ChartNote } from '../../api/types'
import { noteGroups } from './groups'

const note = (id: string, date_from: string, date_to: string): ChartNote =>
  ({ id, date_from, date_to, text: id, author_name: null, can_edit: false })

describe('notas agrupadas', () => {
  const weeks = ['2026-03-02', '2026-03-09', '2026-03-16', '2026-03-23']

  it('junta las que caen en las mismas columnas y deja aparte las demás', () => {
    const groups = noteGroups([note('a', '2026-03-03', '2026-03-10'), note('b', '2026-03-12', '2026-03-12'),
                               note('c', '2026-03-24', '2026-03-24')], weeks, 'week')

    expect(groups.map((g) => [g.number, g.first, g.last, g.notes.map((n) => n.id)])).toEqual([
      [1, '2026-03-02', '2026-03-09', ['a', 'b']],
      [2, '2026-03-23', '2026-03-23', ['c']],
    ])
  })

  it('deja fuera las que no tocan ninguna columna', () => {
    expect(noteGroups([note('a', '2026-01-01', '2026-01-31')], weeks, 'week')).toEqual([])
  })
})
