/**
 * Formatos para mostrar cifras y fechas: los de España (decisión 7 de la Etapa 4), y los del
 * Reino Unido y Francia en inglés y en francés (D119). Los decimales son los mismos en los tres.
 *
 * Solo dan forma: los valores llegan calculados del backend. Los importes llegan
 * como texto exacto y se formatean sin pasar por un número de coma flotante (D7).
 */

import { language, locale, perLanguage, t, tn } from './i18n'

// En español, Intl no agrupa los números de cuatro cifras (1234); se fuerza
// para escribir siempre 1.234.
const integerFormat = perLanguage((which) => new Intl.NumberFormat(which, { useGrouping: 'always' }))

export function formatInteger(value: number): string {
  return minus(integerFormat().format(value))
}

/** El signo menos de verdad, igual de ancho que el más: Intl pone un guion. */
const minus = (figure: string) => figure.replace('-', '−')

/** Un importe con dos decimales y, si se conoce, el símbolo de su moneda: «135,90 €» (D135). */
export function formatAmount(value: string, currency?: string): string {
  const format = new Intl.NumberFormat(locale(), {
    useGrouping: 'always',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    ...(currency ? { style: 'currency', currency } : {}),
  })
  // Intl acepta el número como texto y lo redondea sin perder precisión.
  return minus(format.format(value as Intl.StringNumericLiteral))
}

/** Solo el símbolo: «€». Para una cifra que ya va escrita sin él. */
export function currencySign(currency: string): string {
  return new Intl.NumberFormat(locale(), { style: 'currency', currency }).formatToParts(0)
    .find(({ type }) => type === 'currency')?.value ?? currency
}

/**
 * Un importe para un titular o un resumen: «248.962 €», sin céntimos y con el símbolo de su
 * moneda. En las tablas, `formatAmount`. Con `signed`, el signo también si es positivo.
 */
export function formatMoney(value: string, currency: string, signed = false): string {
  return minus(new Intl.NumberFormat(locale(), {
    useGrouping: 'always', style: 'currency', currency, maximumFractionDigits: 0,
    signDisplay: signed ? 'exceptZero' : 'negative',
  }).format(value as Intl.StringNumericLiteral))
}

// Una cantidad: sin decimales si no los tiene (5.318.951), con hasta dos si los tiene (12,5).
const quantityFormat = perLanguage((which) => new Intl.NumberFormat(which, {
  useGrouping: 'always', maximumFractionDigits: 2,
}))

export function formatQuantity(value: string | number): string {
  return minus(quantityFormat().format(value as Intl.StringNumericLiteral))
}

// D26: la variación llega sin redondear y se redondea aquí, a un decimal y con signo.
// Una que se redondea a cero se muestra sin signo.
const changeFormat = perLanguage((which) => new Intl.NumberFormat(which, {
  useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero',
}))

/** El signo va pegado en inglés, y con un espacio que no se parte en español y en francés. */
const withPercentSign = (figure: string) => `${minus(figure)}${language() === 'en' ? '' : '\u00a0'}%`

export function formatPercentChange(value: string | number): string {
  return withPercentSign(changeFormat().format(value as Intl.StringNumericLiteral))
}

const wholeChangeFormat = perLanguage((which) => new Intl.NumberFormat(which, {
  useGrouping: 'always', maximumFractionDigits: 0, signDisplay: 'exceptZero',
}))

/** Sin decimales, donde lo que importa es el color y no la cifra exacta: «+12 %». */
export function formatWholePercentChange(value: number): string {
  return withPercentSign(wholeChangeFormat().format(value))
}

/** Una fecha sin hora (2011-12-09), tal cual, sin pasar por ninguna zona horaria. 09/12/2011, en
 * los tres idiomas. */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split('-')
  return `${day}/${month}/${year}`
}

/** «10/11/2011 – 09/12/2011», con espacios que no dejan partirlo entre dos líneas. */
export function formatDateRange(from: string, to: string): string {
  return `${formatDate(from)}\u00a0–\u00a0${formatDate(to)}`
}

/**
 * Un periodo en palabras, para títulos y botones: «1–20 de diciembre». El año solo se dice si no
 * es el de ahora, o si son dos.
 */
export function formatPeriod({ from, to }: { from: string, to: string }): string {
  const [start, end] = [from, to].map((day) => new Date(`${day}T00:00:00Z`))
  const thisYear = String(new Date().getFullYear())
  const format = new Intl.DateTimeFormat(locale(), {
    day: 'numeric', month: from.slice(0, 7) === to.slice(0, 7) ? 'long' : 'short', timeZone: 'UTC',
    ...(from.startsWith(thisYear) && to.startsWith(thisYear) ? {} : { year: 'numeric' }),
  })
  return format.formatRange(start, end)
}

/** «quedan 12 días», «queda 1 día». */
export function daysLeft(days: number): string {
  return tn('queda {n} día', 'quedan {n} días', { n: days })
}

/** Fecha y hora en la zona horaria de la empresa: 01/12/2010, 09:26. */
export function formatDateTime(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat(locale(), {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
    timeZone,
  }).format(new Date(iso))
}

const oneDecimal = perLanguage((which) => new Intl.NumberFormat(which, { maximumFractionDigits: 1 }))

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return t('{size} B', { size: bytes })
  if (bytes < 1024 * 1024) return t('{size} KB', { size: oneDecimal().format(bytes / 1024) })
  return t('{size} MB', { size: oneDecimal().format(bytes / (1024 * 1024)) })
}

// Un porcentaje ya calculado en el backend, siempre con un decimal: 85,0 %.
const percentFormat = perLanguage((which) => new Intl.NumberFormat(which, {
  useGrouping: 'always', minimumFractionDigits: 1, maximumFractionDigits: 1,
}))

export function formatPercent(value: string | number): string {
  return withPercentSign(percentFormat().format(value as Intl.StringNumericLiteral))
}

/** Una medida de 0 a 1 (silueta, estabilidad) con tres decimales: 0,334. */
export function formatScore(value: number): string {
  return minus(value.toLocaleString(locale(), { minimumFractionDigits: 3, maximumFractionDigits: 3 }))
}

/**
 * Un mensaje de la API como frase: con la primera letra en mayúscula. Muchos
 * mensajes del backend empiezan en minúscula porque también se usan detrás de
 * dos puntos (entrada 47). Solo cambia esa letra.
 */
export function asSentence(text: string): string {
  return text.charAt(0).toLocaleUpperCase('es-ES') + text.slice(1)
}

const regionNames = perLanguage((which) => new Intl.DisplayNames([which], { type: 'region' }))
const collator = perLanguage((which) => new Intl.Collator(which))

/** Para ordenar textos como se ordenan en el idioma que se está viendo. */
export function compareText(a: string, b: string): number {
  return collator().compare(a, b)
}

/** El nombre de un código ISO. `of` falla con algo que ni lo parece, como «?pais=xx1». */
function regionName(code: string): string {
  try {
    return regionNames().of(code) ?? code
  } catch {
    return code
  }
}

/**
 * El nombre de un país de la API (D36): en el idioma que se está viendo si tiene código ISO; si no,
 * el texto tal como venía en el archivo; sin ninguno de los dos, «Sin país».
 */
export function formatCountry(country: { country_code: string | null, country_label: string | null }): string {
  if (country.country_code) return regionName(country.country_code)
  return country.country_label ?? t('Sin país')
}


/** El país de una clave de la API (D36): «FR», «label:<texto>» o «none». */
export function countryFromKey(key: string): { country_code: string | null, country_label: string | null } {
  if (key === 'none') return { country_code: null, country_label: null }
  if (key.startsWith('label:')) return { country_code: null, country_label: key.slice('label:'.length) }
  return { country_code: key, country_label: null }
}
