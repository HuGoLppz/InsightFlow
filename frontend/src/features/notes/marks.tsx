/** Las notas dibujadas en un gráfico de Recharts y en su globo (D104). */

import { ReferenceArea, ReferenceLine } from 'recharts'
import type { NoteGroup } from './groups'
import './Notes.css'

/** `bands`: en columnas, una franja; en líneas, donde cada periodo es un punto, sus bordes. */
export function noteMarks(groups: NoteGroup[], bands = true) {
  return groups.map((group) => {
    const label = { value: group.number, position: 'insideTop' as const }
    return bands || group.first !== group.last
      ? <ReferenceArea key={`note-${group.number}`} x1={group.first} x2={group.last} className="note-mark" label={label} />
      : <ReferenceLine key={`note-${group.number}`} x={group.first} className="note-mark-line" label={label} />
  })
}
