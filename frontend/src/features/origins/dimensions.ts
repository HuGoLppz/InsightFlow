import { options, t, tn } from '../../i18n'
/** Tienda, canal, vendedor (D80), proveedor, marca (D105) y forma de pago (D106): cómo se llama cada uno en la pantalla y en la dirección. */

export const DIMENSIONS = options([
  { id: 'store' as const, param: 'tienda' as const, label: 'Tienda', plural: 'Tiendas', all: 'Todas las tiendas',
    missing: 'Sin tienda', with: 'tienda',
    count: (n: number) => tn('{n} tienda', '{n} tiendas', { n }),
    salesBy: (currency: string) => t('Ventas por tienda en {currency}', { currency }),
    listIn: (currency: string) => t('tiendas en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por tienda en {currency}, {order}', { currency, order }) },
  { id: 'channel' as const, param: 'canal' as const, label: 'Canal', plural: 'Canales', all: 'Todos los canales',
    missing: 'Sin canal', with: 'canal',
    count: (n: number) => tn('{n} canal', '{n} canales', { n }),
    salesBy: (currency: string) => t('Ventas por canal en {currency}', { currency }),
    listIn: (currency: string) => t('canales en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por canal en {currency}, {order}', { currency, order }) },
  { id: 'seller' as const, param: 'vendedor' as const, label: 'Vendedor', plural: 'Vendedores', all: 'Todos los vendedores',
    missing: 'Sin vendedor', with: 'vendedor',
    count: (n: number) => tn('{n} vendedor', '{n} vendedores', { n }),
    salesBy: (currency: string) => t('Ventas por vendedor en {currency}', { currency }),
    listIn: (currency: string) => t('vendedores en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por vendedor en {currency}, {order}', { currency, order }) },
  { id: 'supplier' as const, param: 'proveedor' as const, label: 'Proveedor', plural: 'Proveedores', all: 'Todos los proveedores',
    missing: 'Sin proveedor', with: 'proveedor',
    count: (n: number) => tn('{n} proveedor', '{n} proveedores', { n }),
    salesBy: (currency: string) => t('Ventas por proveedor en {currency}', { currency }),
    listIn: (currency: string) => t('proveedores en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por proveedor en {currency}, {order}', { currency, order }) },
  { id: 'brand' as const, param: 'marca' as const, label: 'Marca', plural: 'Marcas', all: 'Todas las marcas',
    missing: 'Sin marca', with: 'marca',
    count: (n: number) => tn('{n} marca', '{n} marcas', { n }),
    salesBy: (currency: string) => t('Ventas por marca en {currency}', { currency }),
    listIn: (currency: string) => t('marcas en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por marca en {currency}, {order}', { currency, order }) },
  { id: 'payment_method' as const, param: 'pago' as const, label: 'Forma de pago', plural: 'Formas de pago',
    all: 'Todas las formas de pago', missing: 'Sin forma de pago', with: 'forma de pago',
    count: (n: number) => tn('{n} forma de pago', '{n} formas de pago', { n }),
    salesBy: (currency: string) => t('Ventas por forma de pago en {currency}', { currency }),
    listIn: (currency: string) => t('formas de pago en {currency}', { currency }),
    caption: (currency: string, order: string) => t('Ventas por forma de pago en {currency}, {order}', { currency, order }) },
], 'label', 'plural', 'all', 'missing', 'with')

export type DimensionInfo = (typeof DIMENSIONS)[number]

/** El nombre de una clave de la lista, o lo que dice la clave si ya no está en ella. */
export function originName(info: DimensionInfo, key: string, name: string | null | undefined): string {
  return name ?? (key === 'none' ? info.missing : key.replace(/^label:/, ''))
}
