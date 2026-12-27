import { formatDate, formatDateRange } from '../../format'

export function noteDates(note: { date_from: string, date_to: string }): string {
  return note.date_from === note.date_to ? formatDate(note.date_from) : formatDateRange(note.date_from, note.date_to)
}
