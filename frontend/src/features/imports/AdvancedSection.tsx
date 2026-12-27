/**
 * Las opciones avanzadas de un perfil (D64 y D70), plegadas: casi ningún archivo las necesita.
 * Con `references`, las referencias especiales solo se ven: sus reglas no las hizo el asistente.
 */

import { PREFIX_LABELS, PREFIX_STATUSES, SPECIAL_KINDS, SPECIAL_LABELS, type AdvancedOptions } from './advanced'
import { fieldLabel } from './fields'
import { t } from '../../i18n'

export function AdvancedSection({ columns, value, onChange, references }: {
  columns: Record<string, string>, value: AdvancedOptions, onChange: (value: AdvancedOptions) => void,
  references?: { description: string, refs: string }[],
}) {
  return (
    <details className="option-group advanced">
      <summary>{t('Opciones avanzadas: envíos, prefijos de pedido, países y duplicados')}</summary>
      <div className="stack">
        {references && <FixedReferences references={references} />}
        {!references && <fieldset className="option-group stack">
          <legend className="field-label">{t('Referencias que no son productos')}</legend>
          <p className="muted small">
            {t('Separadas por comas. Con un asterisco al final, todas las que empiezan así: «ENV*». Si el pedido está pendiente o anulado, cuenta como pendiente o anulado; si no, manda la referencia.')}
          </p>
          <div className="reading-grid">
            {SPECIAL_KINDS.map(([kind]) => (
              <div key={kind} className="field">
                <label htmlFor={`special-${kind}`}>{SPECIAL_LABELS[kind]}</label>
                <input id={`special-${kind}`} className="input" value={value.refs[kind]}
                       onChange={(e) => onChange({ ...value, refs: { ...value.refs, [kind]: e.target.value } })} />
              </div>
            ))}
          </div>
        </fieldset>}

        <fieldset className="option-group stack">
          <legend className="field-label">{t('Prefijos del número de pedido o ticket')}</legend>
          <p className="muted small">
            {t('Si el número empieza así, el pedido está en ese estado: «C» para «C1001». Si la línea trae estado en su columna, vale el de la columna.')}
          </p>
          <div className="reading-grid">
            {PREFIX_STATUSES.map((status) => (
              <div key={status} className="field">
                <label htmlFor={`prefix-${status}`}>{PREFIX_LABELS[status]}</label>
                <input id={`prefix-${status}`} className="input" value={value.prefixes[status]}
                       onChange={(e) => onChange({
                         ...value, prefixes: { ...value.prefixes, [status]: e.target.value },
                       })} />
              </div>
            ))}
          </div>
        </fieldset>

        {columns.country && (
          <div className="field">
            <label htmlFor="own-countries">{t('Países escritos de otra forma')}</label>
            <textarea id="own-countries" className="input" rows={3} value={value.countries}
                      placeholder={t('EIRE = IE\nSin especificar =')}
                      onChange={(e) => onChange({ ...value, countries: e.target.value })} />
            <span className="field-hint">
              {t('Uno por línea: el texto del archivo, «=» y el código de dos letras. Sin código, no es un país. Los nombres habituales en español e inglés ya se reconocen.')}
            </span>
          </div>
        )}

        <fieldset className="option-group stack">
          <legend className="field-label">{t('Avisar de un posible duplicado cuando coincidan…')}</legend>
          <p className="muted small">{t('Sin marcar ninguno, se avisa si coincide la fila entera.')}</p>
          <div className="check-grid">
            {Object.keys(columns).map((field) => (
              <label key={field} className="check">
                <input type="checkbox" checked={value.duplicate_key.includes(field)}
                       onChange={(e) => onChange({
                         ...value,
                         duplicate_key: e.target.checked
                           ? [...value.duplicate_key, field]
                           : value.duplicate_key.filter((f) => f !== field),
                       })} />
                <span>{fieldLabel(field)}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>
    </details>
  )
}

function FixedReferences({ references }: { references: { description: string, refs: string }[] }) {
  return (
    <section className="option-group stack" aria-labelledby="fixed-references">
      <h3 id="fixed-references" className="field-label">{t('Referencias que no son productos')}</h3>
      <p className="muted small">
        {t('Las reglas de este perfil no las hizo el asistente: aquí se ven, pero no se pueden cambiar. Para usar otras, crea un perfil nuevo.')}
      </p>
      {references.length === 0 && <p className="small">{t('Este perfil no aparta ninguna referencia.')}</p>}
      {references.length > 0 && (
        <ul className="small">
          {references.map((r) => <li key={`${r.description} ${r.refs}`}>{r.description}: {r.refs}</li>)}
        </ul>
      )}
    </section>
  )
}
