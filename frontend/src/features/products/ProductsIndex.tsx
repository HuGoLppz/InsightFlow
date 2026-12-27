import { t } from '../../i18n'
/** La pantalla es larga: de aquí se salta a cada apartado de una moneda, como en «Clientes» (T51). */

export function ProductsIndex({ currency }: { currency: string }) {
  const sections = [
    { id: 'groups', label: t('Grupos A, B y C') },
    { id: 'evolution', label: t('Evolución') },
    { id: 'together-card', label: t('Se compran juntos') },
    { id: 'product-list', label: t('Lista') },
    { id: 'stopping', label: t('Se están parando') },
  ]
  return (
    <nav className="section-index" aria-label={t('Apartados de productos en {currency}', { currency })}>
      {sections.map(({ id, label }) => <a key={id} href={`#${id}-${currency}`}>{label}</a>)}
    </nav>
  )
}
