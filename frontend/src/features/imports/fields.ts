/**
 * Los campos internos que un perfil puede leer del archivo (MAPPABLE_FIELDS en
 * backend/app/services/imports/canonical.py), con su nombre para el usuario.
 */

export type FieldGroup = { title: string, fields: [field: string, label: string][] }

export const FIELD_GROUPS: FieldGroup[] = [
  {
    title: 'Fecha e importe',
    fields: [
      ['transaction_date', 'Fecha'],
      ['transaction_time', 'Hora'],
      ['amount', 'Importe de la línea'],
      ['quantity', 'Cantidad'],
      ['unit_price', 'Precio unitario'],
      ['discount_amount', 'Descuento'],
      ['tax_amount', 'Importe del impuesto'],
      ['tax_rate', 'Tipo de impuesto (%)'],
      ['currency', 'Moneda'],
      ['cost_amount', 'Coste'],
    ],
  },
  {
    title: 'Pedido, cliente y producto',
    fields: [
      ['document_id', 'Pedido o ticket'],
      ['external_line_id', 'Identificador de línea'],
      ['customer_ref', 'Cliente'],
      ['customer_email', 'Correo del cliente'],
      ['product_ref', 'Referencia del producto'],
      ['product_name', 'Nombre del producto'],
      ['product_category', 'Categoría del producto'],
      ['supplier', 'Proveedor'],
      ['brand', 'Marca'],
      ['country', 'País'],
      ['region', 'Región o provincia'],
      ['status', 'Estado'],
    ],
  },
  {
    title: 'Tienda, canal, vendedor y pago',
    fields: [
      ['store', 'Tienda'],
      ['channel', 'Canal de venta'],
      ['seller', 'Vendedor'],
      ['payment_method', 'Forma de pago'],
    ],
  },
  {
    title: 'Importes del pedido entero y anulación',
    fields: [
      ['order_discount', 'Descuento del pedido'],
      ['order_shipping', 'Envío del pedido'],
      ['order_refund', 'Reembolso del pedido'],
      ['cancelled_at', 'Anulado el'],
    ],
  },
]

export const FIELDS = FIELD_GROUPS.flatMap((group) => group.fields.map(([field]) => field))

/** Codificaciones que se ofrecen; si el perfil usa otra, se añade a la lista. */
export const ENCODINGS: [value: string, label: string][] = [
  ['utf-8', 'UTF-8'],
  ['cp1252', 'Windows-1252'],
  ['latin-1', 'ISO-8859-1 (Latin-1)'],
]

export const DELIMITERS: [value: string, label: string][] = [
  [',', 'Coma (,)'],
  [';', 'Punto y coma (;)'],
  ['\t', 'Tabulador'],
  ['|', 'Barra vertical (|)'],
]

// Los campos del perfil y el tipo de línea, que también tiene incidencias propias.
const FIELD_LABELS: Record<string, string> = {
  ...Object.fromEntries(FIELD_GROUPS.flatMap((group) => group.fields)),
  line_type: 'Tipo de línea',
}

/** El nombre en pantalla del campo de una incidencia; si no se conoce, el que da la API. */
export function fieldLabel(field: string): string {
  return FIELD_LABELS[field] ?? field
}
