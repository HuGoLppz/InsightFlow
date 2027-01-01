
import { labels, options } from '../../i18n'/**
 * Los campos internos que un perfil puede leer del archivo (MAPPABLE_FIELDS en
 * backend/app/services/imports/canonical.py), con su nombre para el usuario.
 */

// El nombre de cada campo del perfil, y el del tipo de línea, que también tiene incidencias propias.
const NAMES: Record<string, string> = labels({
  transaction_date: 'Fecha',
  transaction_time: 'Hora',
  amount: 'Importe de la línea',
  quantity: 'Cantidad',
  unit_price: 'Precio unitario',
  discount_amount: 'Descuento',
  tax_amount: 'Importe del impuesto',
  tax_rate: 'Tipo de impuesto (%)',
  currency: 'Moneda',
  cost_amount: 'Coste',
  document_id: 'Pedido o ticket',
  external_line_id: 'Identificador de línea',
  customer_ref: 'Cliente',
  customer_email: 'Correo del cliente',
  customer_name: 'Nombre del cliente',
  product_ref: 'Referencia del producto',
  product_name: 'Nombre del producto',
  product_category: 'Categoría del producto',
  supplier: 'Proveedor',
  brand: 'Marca',
  country: 'País',
  region: 'Región o provincia',
  status: 'Estado',
  store: 'Tienda',
  channel: 'Canal de venta',
  seller: 'Vendedor',
  payment_method: 'Forma de pago',
  discount_reason: 'Cupón o promoción',
  product_model: 'Modelo',
  product_size: 'Talla',
  product_color: 'Color',
  order_discount: 'Descuento del pedido',
  order_shipping: 'Envío del pedido',
  order_refund: 'Reembolso del pedido',
  cancelled_at: 'Anulado el',
  line_type: 'Tipo de línea',
})

export type FieldGroup = { title: string, fields: string[] }

export const FIELD_GROUPS: FieldGroup[] = options([
  {
    title: 'Fecha e importe',
    fields: ['transaction_date', 'transaction_time', 'amount', 'quantity', 'unit_price', 'discount_amount', 'discount_reason', 'tax_amount', 'tax_rate', 'currency', 'cost_amount'],
  },
  {
    title: 'Pedido, cliente y producto',
    fields: ['document_id', 'external_line_id', 'customer_ref', 'customer_email', 'customer_name', 'product_ref', 'product_name', 'product_category', 'product_model', 'product_size', 'product_color', 'supplier', 'brand', 'country', 'region', 'status'],
  },
  {
    title: 'Tienda, canal, vendedor y pago',
    fields: ['store', 'channel', 'seller', 'payment_method'],
  },
  {
    title: 'Importes del pedido entero y anulación',
    fields: ['order_discount', 'order_shipping', 'order_refund', 'cancelled_at'],
  },
], 'title')

export const FIELDS = FIELD_GROUPS.flatMap((group) => group.fields)

/** Codificaciones que se ofrecen; si el perfil usa otra, se añade a la lista. */
export const ENCODINGS: [value: string, label: string][] = [
  ['utf-8', 'UTF-8'],
  ['cp1252', 'Windows-1252'],
  ['latin-1', 'ISO-8859-1 (Latin-1)'],
]

export const DELIMITERS: Record<string, string> = labels({
  ',': 'Coma (,)',
  ';': 'Punto y coma (;)',
  '\t': 'Tabulador',
  '|': 'Barra vertical (|)',
})

/** El nombre en pantalla del campo de una incidencia; si no se conoce, el que da la API. */
export function fieldLabel(field: string): string {
  return NAMES[field] ?? field
}
