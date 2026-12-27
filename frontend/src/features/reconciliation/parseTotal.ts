/**
 * El importe escrito a la española («1.234,56») como texto para la API («1234.56»), sin pasar
 * por coma flotante. También vale «1234.56». null si no se entiende.
 */
export function parseTotal(written: string): string | null {
  let text = written.replace(/[\s€]/g, '')
  if (text.includes(',')) text = text.replace(/\./g, '').replace(',', '.')
  // Un punto seguido de tres cifras separa los miles: 1.234 son mil doscientos treinta y cuatro.
  else if (/^-?\d{1,3}(\.\d{3})+$/.test(text)) text = text.replace(/\./g, '')
  return /^-?\d{1,14}(\.\d{1,4})?$/.test(text) ? text : null
}
