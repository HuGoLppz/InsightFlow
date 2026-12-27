/** Tienda, canal, vendedor (D80), proveedor, marca (D105) y forma de pago (D106): cómo se llama cada uno en la pantalla y en la dirección. */

export const DIMENSIONS = [
  { id: 'store', param: 'tienda', label: 'Tienda', plural: 'Tiendas', all: 'Todas las tiendas',
    missing: 'Sin tienda', count: ['tienda', 'tiendas'], with: 'tienda' },
  { id: 'channel', param: 'canal', label: 'Canal', plural: 'Canales', all: 'Todos los canales',
    missing: 'Sin canal', count: ['canal', 'canales'], with: 'canal' },
  { id: 'seller', param: 'vendedor', label: 'Vendedor', plural: 'Vendedores', all: 'Todos los vendedores',
    missing: 'Sin vendedor', count: ['vendedor', 'vendedores'], with: 'vendedor' },
  { id: 'supplier', param: 'proveedor', label: 'Proveedor', plural: 'Proveedores', all: 'Todos los proveedores',
    missing: 'Sin proveedor', count: ['proveedor', 'proveedores'], with: 'proveedor' },
  { id: 'brand', param: 'marca', label: 'Marca', plural: 'Marcas', all: 'Todas las marcas',
    missing: 'Sin marca', count: ['marca', 'marcas'], with: 'marca' },
  { id: 'payment_method', param: 'pago', label: 'Forma de pago', plural: 'Formas de pago',
    all: 'Todas las formas de pago', missing: 'Sin forma de pago', count: ['forma de pago', 'formas de pago'],
    with: 'forma de pago' },
] as const

export type DimensionInfo = (typeof DIMENSIONS)[number]

/** El nombre de una clave de la lista, o lo que dice la clave si ya no está en ella. */
export function originName(info: DimensionInfo, key: string, name: string | null | undefined): string {
  return name ?? (key === 'none' ? info.missing : key.replace(/^label:/, ''))
}
