/**
 * Los filtros de una pantalla de análisis, en una sola fila que se queda arriba al bajar: el
 * periodo, con qué se compara y «+ Filtro», con lo que está filtrado a la vista y con su botón
 * para quitarlo. En un móvil, la comparación va con el periodo y lo filtrado, dentro de «Filtros».
 */

import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import type { Company } from '../../api/types'
import { Choices } from '../../components/ControlBar'
import { CloseIcon, FilterIcon } from '../../components/icons'
import { Popover } from '../../components/Popover'
import { useScreen } from '../../components/useScreen'
import { formatDate, formatPeriod } from '../../format'
import { options, t } from '../../i18n'
import { useIdlePlace } from '../filters/kept'
import type { Compared, ComparisonState } from '../filters/useComparison'
import { PlaceFilter } from '../geography/PlaceFilter'
import { placeFrom, type Place } from '../geography/usePlace'
import { usePlaceParts } from '../geography/usePlaceParts'
import { CompareDates } from './CompareDates'
import { companyYear, PRESETS, yearLabel, type Period } from './period'
import type { PeriodState } from './usePeriod'
import './FilterBar.css'

type PlaceState = [Place, (place: Place) => void]

type Props = {
  company: Company
  state: PeriodState
  /** Sin ella, la pantalla no compara; sin `place`, no filtra por lugar. */
  comparison?: ComparisonState
  place?: PlaceState
  /** Lo que se ve no depende del periodo («A recuperar»): en su lugar se dice hasta cuándo llega. */
  wholeHistory?: boolean
  /** Lo que cambia la pantalla entera («Ver por»): va debajo de la barra, siempre a la vista. */
  view?: ReactNode
  /** Abrir lo guardado y guardar lo elegido (D103). */
  saved?: ReactNode
}

export function FilterBar({ company, state, comparison, place, wholeHistory = false, view, saved }: Props) {
  const phone = useScreen() === 'phone'
  return (
    <>
      <section className="filter-bar" aria-label={t('Filtros')}>
        {wholeHistory
          ? <span className="filter-whole">{t('Toda la historia, hasta el {date}', { date: formatDate(state.coverage.last) })}</span>
          : <PeriodMenu state={state} comparison={phone ? comparison : undefined} />}
        {!wholeHistory && !phone && comparison && <CompareMenu state={comparison} usualNote={usualNote(comparison)} />}
        {place && <PlaceMenu company={company} period={state.period} place={place} phone={phone} />}
        <span className="filter-end">
          {saved}
          {!phone && (
            <Link to={`/empresas/${company.id}/datos/cargas`} className="filter-data">
              {t('Datos hasta el {date}', { date: formatDate(state.coverage.last) })}
            </Link>
          )}
        </span>
      </section>
      {!place && <IdlePlace company={company} period={state.period} />}
      {view && <div className="view-row">{view}</div>}
    </>
  )
}

/** El filtro de lugar que esta pantalla no admite: las cifras no son las de esa tienda, y se dice (D135). */
function IdlePlace({ company, period }: { company: Company, period: Period }) {
  const parts = usePlaceParts(company, period, placeFrom(new URLSearchParams(useIdlePlace())))
  if (parts.length === 0) return null
  return (
    <p className="muted small">
      {t('Aquí no se aplica tu filtro ({list}): se ven todas las ventas. Al volver a otra pantalla sigue puesto.',
         { list: parts.map(({ text }) => text).join(' · ') })}
    </p>
  )
}

const results = () => t('Ver resultados')

function PeriodMenu({ state, comparison }: { state: PeriodState, comparison: ComparisonState | undefined }) {
  const { selection, period } = state
  return (
    <Popover title={t('Periodo')} doneLabel={results()} className="filter-button filter-period"
             label={<span><span className="visually-hidden">{t('Periodo:')} </span>{formatPeriod(period)}</span>}>
      {(close) => (
        <div className="stack-sm">
          <Choices label={t('Atajos de periodo')} value={'preset' in selection ? selection.preset : null}
                   options={PRESETS.map(({ id, last, label }) => ({ id, label: last ? `${t('Últimos')} ${label}` : label }))}
                   onChoose={(id) => { state.choosePreset(id); close() }} />
          {/* Con `key`, al elegir un atajo las fechas pasan a ser las suyas. */}
          <DateForm key={`${period.from}|${period.to}`} value={period}
                    onApply={(dates) => { state.chooseDates(dates); close() }} />
          <Hint state={state} />
          {comparison && (
            <>
              <h3>{t('Comparar con')}</h3>
              <CompareChoices state={comparison} close={close} />
              {usualNote(comparison)}
            </>
          )}
        </div>
      )}
    </Popover>
  )
}

const COMPARISONS = options<{ id: Compared, label: string }, 'label'>([
  { id: 'year', label: 'Mismo periodo del año anterior' },
  { id: 'previous', label: 'Periodo anterior' },
  { id: 'custom', label: 'Otras fechas' },
  { id: 'none', label: 'Nada' },
], 'label')

function comparedText({ comparison, other }: ComparisonState): string {
  if (comparison === 'year') return t('Frente al año anterior')
  if (comparison === 'previous') return t('Frente al periodo anterior')
  return other ? t('Frente a {period}', { period: formatPeriod(other) }) : t('Sin comparar')
}

/** Si la comparación de siempre no es la del año anterior, por qué. */
function usualNote({ usual, comparison }: ComparisonState): ReactNode {
  if (!usual || comparison === 'year' || comparison === 'none') return null
  return (
    <p className="muted small">
      {comparison === 'custom'
        ? t('No hay ventas de hace un año: se compara con los mismos días del mes anterior.')
        : t('No hay ventas de hace un año: se compara con el periodo anterior.')}
    </p>
  )
}

function CompareMenu({ state, usualNote }: { state: ComparisonState, usualNote: ReactNode }) {
  return (
    <Popover title={t('Comparar con')} label={<span>{comparedText(state)}</span>}>
      {(close) => <div className="stack-sm"><CompareChoices state={state} close={close} />{usualNote}</div>}
    </Popover>
  )
}

function CompareChoices({ state, close }: { state: ComparisonState, close: () => void }) {
  const { comparison, other, choose } = state
  return (
    <>
      <Choices label={t('Comparar con')} options={COMPARISONS} value={comparison}
               // «Otras fechas» sigue abierto, para escribirlas.
               onChoose={(id) => { choose(id); if (id !== 'custom') close() }} />
      {other && <CompareDates key={`${other.from}|${other.to}`} value={other}
                              onApply={(dates) => { choose('custom', dates); close() }} />}
    </>
  )
}

export function PlaceMenu({ company, period, place: [place, choose], phone }: {
  company: Company, period: Period, place: PlaceState, phone: boolean,
}) {
  const parts = usePlaceParts(company, period, place)
  const chips = parts.length > 0 && (
    <ul className="filter-chips" aria-label={t('Filtros puestos')}>
      {parts.map(({ id, text, without }) => (
        <li key={id}>
          <button type="button" className="filter-chip" aria-label={t('Quitar el filtro «{name}»', { name: text })}
                  onClick={() => choose(without)}>
            <span>{text}</span><CloseIcon />
          </button>
        </li>
      ))}
    </ul>
  )
  return (
    <>
      <Popover title={t('Filtrar')} doneLabel={results()}
               label={<><FilterIcon /><span>{phone
                 ? parts.length > 0 ? t('Filtros ({n})', { n: parts.length }) : t('Filtros') : t('Añadir filtro')}</span></>}>
        <div className="stack-sm filter-fields">
          {phone && chips}
          <PlaceFilter company={company} period={period} value={place} onChange={choose} />
        </div>
      </Popover>
      {!phone && chips}
    </>
  )
}

function DateForm({ value, onApply }: { value: Period, onApply: (dates: Period) => void }) {
  const [draft, setDraft] = useState(value)
  const valid = Boolean(draft.from && draft.to) && draft.from <= draft.to

  function submit(event: FormEvent) {
    event.preventDefault()
    onApply(draft)
  }

  return (
    <form className="period-form" onSubmit={submit}>
      <div className="field">
        <label htmlFor="period-from">{t('Desde')}</label>
        <input id="period-from" type="date" className="input" value={draft.from}
               onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="period-to">{t('Hasta')}</label>
        <input id="period-to" type="date" className="input" value={draft.to}
               onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
      </div>
      <button type="submit" className="btn btn-secondary" disabled={!valid}>{t('Ver periodo')}</button>
      {draft.from && draft.to && !valid && (
        <p role="alert" className="field-hint period-wrong">{t('La fecha final es anterior a la inicial.')}</p>
      )}
    </form>
  )
}

function Hint({ state: { coverage, selection, period, yearStart } }: { state: PeriodState }) {
  // Un año que no empieza en enero no se sabe cuál es solo con «Este año» (D114).
  const ownYear = yearStart !== 1 && 'preset' in selection && selection.preset === 'thisYear'
  return (
    <p className="muted small">
      {ownYear && <>{t('Año {year}: del {from} al {to}.', {
        year: yearLabel(companyYear(period.from, yearStart), yearStart),
        from: formatDate(period.from), to: formatDate(period.to),
      })}{' '}</>}
      {t('Hay ventas confirmadas del {from} al {to}. Los atajos cuentan hasta el último día con ventas.',
         { from: formatDate(coverage.first), to: formatDate(coverage.last) })}
    </p>
  )
}
