/**
 * Vistas guardadas (D103): guardar con un nombre la pantalla con sus filtros y volver a
 * abrirla. Un periodo relativo («últimos 30 días») se guarda como tal.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, SavedView, ViewScreen } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Sheet } from '../../components/Sheet'
import { trialEnded } from '../../permissions'
import { useIsShared } from '../auth/session'
import type { PeriodState } from '../panel/usePeriod'
import { SCREENS } from './screens'
import './SavedViews.css'
import { t } from '../../i18n'

type Props = { company: Company, screen: ViewScreen, period: PeriodState }

export function SavedViews({ company, screen, period }: Props) {
  const shared = useIsShared()
  const canSave = !shared && !trialEnded(company)
  const [open, setOpen] = useState<'save' | 'list' | null>(null)
  return (
    <div className="saved-views-buttons">
      {canSave && (
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOpen('save')}>
          {screen === 'report' ? t('Guardar como nuevo') : t('Guardar vista')}
        </button>
      )}
      <button type="button" className="btn btn-ghost btn-sm" onClick={() => setOpen('list')}>{t('Vistas guardadas')}</button>
      {open === 'save' && <SaveSheet company={company} screen={screen} period={period} onClose={() => setOpen(null)} />}
      {open === 'list' && <ListSheet company={company} canChange={canSave} onClose={() => setOpen(null)} />}
    </div>
  )
}

/** Los filtros que hay puestos, como irán en la dirección al abrir la vista. */
function filtersOf(screen: ViewScreen, period: PeriodState, address: URLSearchParams): Record<string, string> {
  const params: Record<string, string> = {}
  for (const name of SCREENS[screen].params) {
    const value = address.get(name)
    if (value) params[name] = value
  }
  const { selection } = period
  if ('preset' in selection) params.periodo = selection.preset
  else Object.assign(params, { desde: selection.custom.from, hasta: selection.custom.to })
  return params
}

const warning = () => t('La verán todas las personas de la empresa. Si sales de la empresa, se borra, también si está compartida.')

function ViewForm({ name: initialName, shared: initialShared, submitLabel, busy, error, onSubmit }: {
  name: string, shared: boolean, submitLabel: string, busy: boolean, error: Error | null,
  onSubmit: (data: { name: string, shared: boolean }) => void,
}) {
  const [name, setName] = useState(initialName)
  const [shared, setShared] = useState(initialShared)
  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit({ name, shared })
  }
  return (
    <form className="stack" onSubmit={submit}>
      <div className="field">
        <label htmlFor="saved-view-name">{t('Nombre')}</label>
        <input id="saved-view-name" className="input" value={name} required maxLength={60}
               placeholder={t('Francia, últimos 3 meses')} onChange={(e) => setName(e.target.value)} />
      </div>
      <label className="saved-views-check">
        <input type="checkbox" checked={shared} onChange={(e) => setShared(e.target.checked)} />
        {t('Compartir con la empresa')}
      </label>
      {shared && <p className="muted small">{warning()}</p>}
      <ErrorMessage error={error} />
      <div><button type="submit" className="btn btn-primary" disabled={!name.trim() || busy}>{submitLabel}</button></div>
    </form>
  )
}

function SaveSheet({ company, screen, period, onClose }: Props & { onClose: () => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [address] = useSearchParams()
  const save = useMutation({
    mutationFn: (data: { name: string, shared: boolean }) =>
      api.createSavedView(company.id, { ...data, screen, params: filtersOf(screen, period, address) }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['saved-views', company.id] }),
  })
  return (
    <Sheet title={t('Guardar vista')} onClose={onClose}>
      {save.isSuccess
        ? <p role="status" className="notice">{t('Vista «{name}» guardada. La encontrarás en «Vistas guardadas».', { name: save.data.name })}</p>
        : (
          <>
            <p className="muted small">
              {t('Se guarda «{screen}» con los filtros que tienes puestos. Un periodo como «Últimos 30 días» seguirá contando desde el último día con ventas.',
                { screen: SCREENS[screen].label })}
            </p>
            <ViewForm name="" shared={false} submitLabel={t('Guardar')} busy={save.isPending} error={save.error}
                      onSubmit={save.mutate} />
          </>
        )}
    </Sheet>
  )
}

function ListSheet({ company, canChange, onClose }: { company: Company, canChange: boolean, onClose: () => void }) {
  const api = useApi()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const queryKey = ['saved-views', company.id]
  const views = useQuery({ queryKey, queryFn: () => api.listSavedViews(company.id) })
  const [editing, setEditing] = useState<string | null>(null)
  const [removing, setRemoving] = useState<SavedView | null>(null)
  const change = useMutation({
    mutationFn: ({ id, ...data }: { id: string, name: string, shared: boolean }) =>
      api.updateSavedView(company.id, id, data),
    onSuccess: () => {
      setEditing(null)
      return queryClient.invalidateQueries({ queryKey })
    },
  })
  const remove = useMutation({
    mutationFn: (view: SavedView) => api.deleteSavedView(company.id, view.id),
    onSuccess: () => {
      setRemoving(null)
      return queryClient.invalidateQueries({ queryKey })
    },
  })

  function show(view: SavedView) {
    onClose()
    navigate(`/empresas/${company.id}${SCREENS[view.screen].path}?${new URLSearchParams(view.params)}`,
             { state: { view: Date.now() } })
  }

  return (
    <Sheet title={t('Vistas guardadas')} onClose={onClose}>
      {views.isPending && <p className="muted">{t('Cargando…')}</p>}
      <ErrorMessage error={views.error} />
      {views.data?.length === 0 && (
        <p className="muted">{t('Todavía no hay ninguna. Pon los filtros que quieras y pulsa «Guardar vista».')}</p>
      )}
      <ul className="saved-views-list">
        {views.data?.map((view) => (
          <li key={view.id} aria-label={view.name}>
            <button type="button" className="saved-views-open" onClick={() => show(view)}>
              <span>{view.name}</span>
              <span className="muted small">
                {SCREENS[view.screen].label}
                {view.mine ? view.shared && ` · ${t('Compartida')}` : ` · ${t('Compartida por {name}', { name: view.owner_name ?? '' })}`}
              </span>
            </button>
            {canChange && view.mine && (
              <button type="button" className="btn btn-ghost btn-sm" aria-label={t('Cambiar «{name}»', { name: view.name })}
                      aria-expanded={editing === view.id}
                      onClick={() => { change.reset(); setEditing(editing === view.id ? null : view.id) }}>
                {t('Cambiar')}
              </button>
            )}
            {canChange && view.can_delete && (
              <button type="button" className="btn btn-ghost btn-sm" aria-label={t('Borrar «{name}»', { name: view.name })}
                      onClick={() => { remove.reset(); setRemoving(view) }}>
                {t('Borrar')}
              </button>
            )}
            {editing === view.id && (
              <div className="saved-views-edit">
                <ViewForm name={view.name} shared={view.shared} submitLabel={t('Guardar cambios')}
                          busy={change.isPending} error={change.error}
                          onSubmit={(data) => change.mutate({ id: view.id, ...data })} />
              </div>
            )}
          </li>
        ))}
      </ul>
      {removing && (
        <ConfirmDialog title={t('¿Borrar la vista «{name}»?', { name: removing.name })} confirmLabel={t('Borrar la vista')}
                       busy={remove.isPending} error={remove.error}
                       onConfirm={() => remove.mutate(removing)} onCancel={() => setRemoving(null)}>
          <p>{t('No se puede deshacer. Las ventas no cambian.')}</p>
          {removing.shared && <p>{t('Está compartida: dejará de verla el resto de la empresa.')}</p>}
        </ConfirmDialog>
      )}
    </Sheet>
  )
}
