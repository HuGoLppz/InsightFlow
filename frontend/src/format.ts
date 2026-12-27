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

// Una cantidad: sin decimales si no los tiene (5.318.951), con hasta dos si los tiene (12,5).
const quantityFormat = new Intl.NumberFormat(LOCALE, { useGrouping: 'always', maximumFractionDigits: 2 })

export function formatQuantity(value: string | number): string {
  return quantityFormat.format(value as Intl.StringNumericLiteral)
}

// D26: la variación llega sin redondear y se redondea aquí, a un decimal y con signo.
// Una que se redondea a cero se muestra sin signo.
const changeFormat = new Intl.NumberFormat(LOCALE, {
  useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero',
})

export function formatPercentChange(value: string | number): string {
  return `${changeFormat.format(value as Intl.StringNumericLiteral)}\u00a0%`
}

/** Una fecha sin hora (2011-12-09), tal cual, sin pasar por ninguna zona horaria. */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split('-')
  return `${day}/${month}/${year}`
}

/** «10/11/2011 – 09/12/2011», con espacios que no dejan partirlo entre dos líneas. */
export function formatDateRange(from: string, to: string): string {
  return `${formatDate(from)}\u00a0–\u00a0${formatDate(to)}`
}

/** «quedan 12 días», «queda 1 día». */
export function daysLeft(days: number): string {
  return days === 1 ? 'queda 1 día' : `quedan ${days} días`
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

// Un porcentaje ya calculado en el backend, siempre con un decimal: 85,0 %.
const percentFormat = new Intl.NumberFormat(LOCALE, {
  useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1,
})

export function formatPercent(value: string | number): string {
  return `${percentFormat.format(value as Intl.StringNumericLiteral)}\u00a0%`
}

/** Una medida de 0 a 1 (silueta, estabilidad) con tres decimales: 0,334. */
export function formatScore(value: number): string {
  return value.toLocaleString(LOCALE, { minimumFractionDigits: 3, maximumFractionDigits: 3 })
}

/**
 * Un mensaje de la API como frase: con la primera letra en mayúscula. Muchos
 * mensajes del backend empiezan en minúscula porque también se usan detrás de
 * dos puntos (entrada 47). Solo cambia esa letra.
 */
export function asSentence(text: string): string {
  return text.charAt(0).toLocaleUpperCase('es-ES') + text.slice(1)
}

const regionNames = new Intl.DisplayNames([LOCALE], { type: 'region' })

/** El nombre de un código ISO. `of` falla con algo que ni lo parece, como «?pais=xx1». */
function regionName(code: string): string {
  try {
    return regionNames.of(code) ?? code
  } catch {
    return code
  }
}

/**
 * El nombre de un país de la API (D36): en español si tiene código ISO; si no,
 * el texto tal como venía en el archivo; sin ninguno de los dos, «Sin país».
 */
export function formatCountry(country: { country_code: string | null, country_label: string | null }): string {
  if (country.country_code) return regionName(country.country_code)
  return country.country_label ?? 'Sin país'
}


/** El país de una clave de la API (D36): «FR», «label:<texto>» o «none». */
export function countryFromKey(key: string): { country_code: string | null, country_label: string | null } {
  if (key === 'none') return { country_code: null, country_label: null }
  if (key.startsWith('label:')) return { country_code: null, country_label: key.slice('label:'.length) }
  return { country_code: key, country_label: null }
}
