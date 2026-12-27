/** Las notas de una columna, en su globo (D104): con el ratón o el dedo. */

import type { Granularity } from '../panel/period'
import { touches, type NoteGroup } from './groups'
import './Notes.css'
import { t } from '../../i18n'

const SHOWN = 3

export function TooltipNotes({ groups, start, granularity }: {
  groups: NoteGroup[], start: string, granularity: Granularity,
}) {
  const notes = groups.flatMap((group) => group.notes.filter((note) => touches(note, start, granularity)))
  return (
    <>
      {notes.slice(0, SHOWN).map((note) => <p key={note.id} className="chart-tooltip-note note-tooltip">{note.text}</p>)}
      {notes.length > SHOWN && <p className="chart-tooltip-note">{t('Y {count} más, en la lista de abajo.', { count: notes.length - SHOWN })}</p>}
    </>
  )
}
