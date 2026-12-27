/**
 * La lista de notas de un gráfico, debajo de él, y escribirlas (D104). Se lee sin ratón: es
 * texto, con su fecha y el número de su marca en el gráfico.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { ChartNote, Company } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Sheet } from '../../components/Sheet'
import { canWriteNotes } from '../../permissions'
import { noteDates } from './noteDates'
import type { ChartNotesData } from './useChartNotes'
import './Notes.css'

const OPEN_UP_TO = 5

export function ChartNotes({ data }: { data: ChartNotesData }) {
  const { company, groups, period, failed } = data
  const [editing, setEditing] = useState<ChartNote | 'new' | null>(null)
  const [removing, setRemoving] = useState<ChartNote | null>(null)
  if (!company) return null
  const count = groups.reduce((sum, group) => sum + group.notes.length, 0)
  const canWrite = canWriteNotes(company)

  const list = (
    <ul className="note-list">
      {groups.flatMap((group) => group.notes.map((note) => (
        <li key={note.id}>
          <span className="badge" aria-label={`Marca ${group.number}`}>{group.number}</span>
          <span className="note-text">
            {note.text}
            <span className="muted small note-meta">
              {noteDates(note)}{note.author_name && ` · ${note.author_name}`}
            </span>
          </span>
          {canWrite && note.can_edit && (
            <>
              <button type="button" className="btn btn-ghost btn-sm" aria-label={`Cambiar la nota «${note.text}»`}
                      onClick={() => setEditing(note)}>Cambiar</button>
              <button type="button" className="btn btn-ghost btn-sm" aria-label={`Borrar la nota «${note.text}»`}
                      onClick={() => setRemoving(note)}>Borrar</button>
            </>
          )}
        </li>
      )))}
    </ul>
  )

  return (
    <div className="chart-notes">
      {failed && <p className="muted small">No se han podido cargar las notas.</p>}
      {count > 0 && (count > OPEN_UP_TO
        ? <details><summary>Ver las {count} notas de este periodo</summary>{list}</details>
        : list)}
      {canWrite && (
        <div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing('new')}>Añadir nota</button>
        </div>
      )}
      {editing && (
        <NoteSheet company={company} note={editing === 'new' ? null : editing} day={period.to}
                   onClose={() => setEditing(null)} />
      )}
      {removing && <RemoveNote company={company} note={removing} onClose={() => setRemoving(null)} />}
    </div>
  )
}

function useRefreshNotes(company: Company) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['notes', company.id] })
}

function NoteSheet({ company, note, day, onClose }: {
  company: Company, note: ChartNote | null, day: string, onClose: () => void,
}) {
  const api = useApi()
  const refresh = useRefreshNotes(company)
  const [from, setFrom] = useState(note?.date_from ?? day)
  const [to, setTo] = useState(note?.date_to ?? day)
  const [text, setText] = useState(note?.text ?? '')
  const save = useMutation({
    mutationFn: () => {
      const data = { date_from: from, date_to: to, text }
      return note ? api.updateNote(company.id, note.id, data) : api.createNote(company.id, data)
    },
    onSuccess: async () => {
      await refresh()
      onClose()
    },
  })
  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }
  return (
    <Sheet title={note ? 'Cambiar la nota' : 'Añadir nota'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <p className="muted small">La verán todas las personas de la empresa. No cambia ninguna cifra.</p>
        <div className="note-days">
          <div className="field">
            <label htmlFor="note-from">Desde el día</label>
            <input id="note-from" type="date" className="input" value={from} required
                   onChange={(e) => { setFrom(e.target.value); if (to < e.target.value) setTo(e.target.value) }} />
          </div>
          <div className="field">
            <label htmlFor="note-to">Hasta el día</label>
            <input id="note-to" type="date" className="input" value={to} required min={from}
                   onChange={(e) => setTo(e.target.value)} />
          </div>
        </div>
        <div className="field">
          <label htmlFor="note-text">Nota (hasta 150 caracteres)</label>
          <textarea id="note-text" className="input note-input" value={text} required maxLength={150} rows={3}
                    placeholder="Obras en la calle" onChange={(e) => setText(e.target.value)} />
        </div>
        <ErrorMessage error={save.error} />
        <div>
          <button type="submit" className="btn btn-primary"
                  disabled={!text.trim() || !from || to < from || save.isPending}>
            Guardar la nota
          </button>
        </div>
      </form>
    </Sheet>
  )
}

function RemoveNote({ company, note, onClose }: { company: Company, note: ChartNote, onClose: () => void }) {
  const api = useApi()
  const refresh = useRefreshNotes(company)
  const remove = useMutation({
    mutationFn: () => api.deleteNote(company.id, note.id),
    onSuccess: async () => {
      await refresh()
      onClose()
    },
  })
  return (
    <ConfirmDialog title="¿Borrar la nota?" confirmLabel="Borrar la nota" busy={remove.isPending}
                   error={remove.error} onConfirm={() => remove.mutate()} onCancel={onClose}>
      <p>«{note.text}», del {noteDates(note)}. No se puede deshacer.</p>
    </ConfirmDialog>
  )
}
