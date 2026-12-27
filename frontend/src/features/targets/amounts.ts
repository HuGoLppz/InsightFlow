/**
 * Un importe escrito a la española («12.000,50») como lo espera la API («12000.50»). Vacío,
 * null: sin objetivo. Lo que no se entiende o no es mayor que 0, undefined.
 */
export function parseAmount(written: string): string | null | undefined {
  const text = written.replace(/\s/g, '')
  if (text === '') return null
  let amount: string
  if (/^(\d{1,3}(\.\d{3})+|\d+)(,\d{1,2})?$/.test(text)) amount = text.replace(/\./g, '').replace(',', '.')
  else if (/^\d+\.\d{1,2}$/.test(text)) amount = text
  else return undefined
  return /[1-9]/.test(amount) ? amount : undefined
}

/** El de la API («500.00») como se escribe aquí («500», «70,50»). */
export function writtenAmount(amount: string): string {
  return amount.replace(/\.00$/, '').replace('.', ',')
}
