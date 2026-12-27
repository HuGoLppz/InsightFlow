/** La pantalla es larga: de aquí se salta a cada apartado de una moneda, como en «Clientes» (T51). */

export function ProductsIndex({ currency }: { currency: string }) {
  const sections = [
    { id: 'groups', label: 'Grupos A, B y C' },
    { id: 'evolution', label: 'Evolución' },
    { id: 'together-card', label: 'Se compran juntos' },
    { id: 'product-list', label: 'Lista' },
    { id: 'stopping', label: 'Se están parando' },
  ]
  return (
    <nav className="section-index" aria-label={`Apartados de productos en ${currency}`}>
      {sections.map(({ id, label }) => <a key={id} href={`#${id}-${currency}`}>{label}</a>)}
    </nav>
  )
}
