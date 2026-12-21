/** El selector «Ver por»: la misma pantalla por productos o categorías, por países o regiones. */
export function ViewSwitch<Id extends string>({ views, value, onChange }: {
  views: readonly { id: Id, label: string }[], value: Id, onChange: (id: Id) => void,
}) {
  return (
    <div className="field">
      <span className="field-label" id="view-label">Ver por</span>
      <div className="segmented" role="group" aria-labelledby="view-label">
        {views.map(({ id, label }) => (
          <button key={id} type="button" className="segmented-item" aria-pressed={value === id}
                  onClick={() => onChange(id)}>
            {label}
          </button>
        ))}
      </div>
    </div>
  )
}
