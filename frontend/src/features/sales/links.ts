import { options, t } from '../../i18n'

const LINKS = options([
  { label: 'Hoy', path: '', of: (name: string) => t('Panel de {name}', { name }) },
  { label: 'Productos', path: '/productos', of: (name: string) => t('Productos de {name}', { name }) },
  { label: 'Clientes', path: '/clientes', of: (name: string) => t('Clientes de {name}', { name }) },
], 'label')

/** Las pantallas que se pueden ver limitadas a una tienda, un país… */
export const screenLinks = () => [...LINKS]
