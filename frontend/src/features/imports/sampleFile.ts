/**
 * Un archivo de muestra con ventas inventadas, para ver qué forma tiene lo que se importa. Lleva
 * las cabeceras, los decimales y el separador del idioma, y todas se reconocen por su nombre.
 */

import { language } from '../../i18n'

const HEADERS = {
  es: ['Fecha', 'Pedido', 'Cliente', 'Código', 'Producto', 'Cantidad', 'Importe', 'Moneda'], // i18n: no
  en: ['Date', 'Order', 'Customer', 'SKU', 'Product', 'Quantity', 'Amount', 'Currency'], // i18n: no
  fr: ['Date', 'Commande', 'Client', 'Référence', 'Produit', 'Quantité', 'Montant', 'Devise'], // i18n: no
}
const PRODUCTS = {
  es: ['Camiseta azul', 'Taza', 'Libreta'], // i18n: no
  en: ['Blue T-shirt', 'Mug', 'Notebook'], // i18n: no
  fr: ['T-shirt bleu', 'Tasse', 'Carnet'], // i18n: no
}
// Día, pedido, cliente, producto, cantidad e importe. La última es una devolución, en negativo.
const SALES: [number, string, string, number, number, number][] = [
  [13, 'P-1001', 'C-01', 0, 2, 39.8], [13, 'P-1001', 'C-01', 1, 1, 8.5], [14, 'P-1002', 'C-02', 2, 3, 13.5],
  [16, 'P-1003', 'C-03', 0, 1, 19.9], [17, 'P-1004', 'C-01', 1, 4, 34], [18, 'P-1002', 'C-02', 2, -1, -4.5],
]
const CODES = ['A100', 'B200', 'C300']

export function sampleFile(): Blob {
  const spoken = language()
  const english = spoken === 'en'
  const rows = SALES.map(([day, order, customer, product, quantity, amount]) => [
    english ? `2025-01-${day}` : `${day}/01/2025`, order, customer, CODES[product], PRODUCTS[spoken][product],
    String(quantity), english ? amount.toFixed(2) : amount.toFixed(2).replace('.', ','), 'EUR',
  ])
  const text = [HEADERS[spoken], ...rows].map((row) => row.join(english ? ',' : ';')).join('\r\n')
  // La marca del principio hace que Excel lea bien las tildes.
  return new Blob([`\ufeff${text}\r\n`], { type: 'text/csv;charset=utf-8' })
}
