/**
 * Formatos de España para mostrar cifras y fechas (decisión 7 de la Etapa 4).
 *
 * Solo dan forma: los valores llegan calculados del backend. Los importes llegan
 * como texto exacto y se formatean sin pasar por un número de coma flotante (D7).
 */

const LOCALE = 'es-ES'

// En español, Intl no agrupa los números de cuatro cifras (1234); se fuerza
// para escribir siempre 1.234.
const integerFormat = new Intl.NumberFormat(LOCALE, { useGrouping: 'always' })

export function formatInteger(value: number): string {
  return integerFormat.format(value)
}

/** Un importe con dos decimales y, si se conoce, el código de su moneda (EUR, GBP). */
export function formatAmount(value: string, currency?: string): string {
  const format = new Intl.NumberFormat(LOCALE, {
    useGrouping: 'always',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    ...(currency ? { style: 'currency', currency, currencyDisplay: 'code' } : {}),
  })
  // Intl acepta el número como texto y lo redondea sin perder precisión.
  return format.format(value as Intl.StringNumericLiteral)
}

/** Fecha y hora en la zona horaria de la empresa: 01/12/2010, 09:26. */
export function formatDateTime(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
    timeZone,
  }).format(new Date(iso))
}

const oneDecimal = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1 })

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${oneDecimal.format(bytes / 1024)} KB`
  return `${oneDecimal.format(bytes / (1024 * 1024))} MB`
}
