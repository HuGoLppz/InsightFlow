/**
 * Los idiomas de la aplicación (D119): español, inglés y francés. Guía y glosario: docs/I18N.md.
 *
 * El texto español es la clave: `t('Ventas netas')` da el texto en el idioma de ahora. Los
 * diccionarios están en `en/` y `fr/`, un archivo por carpeta de pantallas, y solo se descargan
 * si hacen falta. Lo que no tenga traducción sale en español; el comprobador
 * (scripts/i18n.mjs) no deja que falte ninguna.
 *
 * - `t(texto, datos)`: `t('Hace {days} días', { days })`.
 * - `tn(uno, varios, { n })`: cambia con una cantidad: `tn('{n} pedido', '{n} pedidos', { n })`.
 * - `tx` y `txn`: con negritas, enlaces u otros elementos dentro, sin trocear la frase:
 *   `tx('Lee la <a>ayuda</a>.', { a: (text) => <Link to="/ayuda">{text}</Link> })`.
 * - `labels({…})` y `options([…], …)`: las tablas de textos de un módulo.
 *
 * Al importar un módulo aún no se sabe el idioma: `t` se llama siempre al dibujar, nunca fuera
 * de una función. Dentro de un `useMemo`, el idioma (`useLanguage()`) va entre sus dependencias.
 */

import { createElement, Fragment, useSyncExternalStore, type ReactNode } from 'react'

export type Language = 'es' | 'en' | 'fr'

/** Cada uno, con su nombre en su propio idioma. */
export const LANGUAGES: readonly { id: Language, name: string }[] = [
  { id: 'es', name: 'Español' }, // i18n: no
  { id: 'en', name: 'English' }, // i18n: no
  { id: 'fr', name: 'Français' }, // i18n: no
]

type Words = Record<string, string | { one: string, other: string }>

/** Lo que se descarga junto: lo que ve quien no ha entrado (`public`) y la aplicación (`app`). */
export type Group = 'public' | 'app'

const FILES: Record<Exclude<Language, 'es'>, Record<Group, () => Promise<{ default: Words }>>> = {
  en: { public: () => import('./words/en-public'), app: () => import('./words/en-app') },
  fr: { public: () => import('./words/fr-public'), app: () => import('./words/fr-app') },
}

/** Lo que recuerda este navegador. También lo lee `offline.html`. */
export const LANGUAGE_KEY = 'insightflow.language'

let current: Language = 'es'
let words: Words = {}
const loaded: Record<Language, Words> = { es: {}, en: {}, fr: {} }
const loading = new Map<string, Promise<void>>()
const wanted = new Set<Group>(['public'])
const listeners = new Set<() => void>()

// --- El idioma de ahora ----------------------------------------------------------------

export const language = (): Language => current

/** El de los formatos (`Intl`). En inglés, el británico: escribe el día antes que el mes. */
export const locale = (): string => ({ es: 'es-ES', en: 'en-GB', fr: 'fr-FR' })[current]

/** El idioma de ahora. Quien lo usa se vuelve a dibujar al cambiarlo: basta con `Root`. */
export function useLanguage(): Language {
  return useSyncExternalStore(onLanguageChange, language)
}

export function onLanguageChange(listener: () => void): () => void {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

export function isLanguage(value: unknown): value is Language {
  return LANGUAGES.some(({ id }) => id === value)
}

/** El que se eligió en este navegador; si no, el primero de los suyos que tenemos; si no, español. */
export function preferredLanguage(): Language {
  const chosen = remembered()
  if (chosen) return chosen
  return navigator.languages.map((tag) => tag.toLowerCase().split('-')[0]).find(isLanguage) ?? 'es'
}

function remembered(): Language | null {
  try {
    const saved = localStorage.getItem(LANGUAGE_KEY)
    return isLanguage(saved) ? saved : null
  } catch {
    return null    // Un navegador que no deja guardar nada.
  }
}

function load(which: Language, group: Group): Promise<void> {
  if (which === 'es') return Promise.resolve()
  const name = `${which}-${group}`
  const already = loading.get(name)
  if (already) return already
  const promise = FILES[which][group]().then((file) => { Object.assign(loaded[which], file.default) })
  loading.set(name, promise)
  promise.catch(() => loading.delete(name))    // Otra vez se vuelve a intentar.
  return promise
}

/** Trae los textos de un grupo en el idioma de ahora. Si no se puede, esos salen en español. */
export async function needWords(group: Group): Promise<void> {
  wanted.add(group)
  let which: Language
  do {
    which = current
    await load(which, group).catch(() => {})
  } while (which !== current)    // Ha cambiado mientras llegaban.
}

let last = 0

/**
 * Cambia el idioma cuando sus textos ya han llegado, y lo recuerda en este navegador. Si no se
 * pueden descargar, falla y todo sigue como estaba.
 */
export async function setLanguage(next: Language): Promise<void> {
  const turn = ++last
  let size: number
  do {
    size = wanted.size
    await Promise.all([...wanted].map((group) => load(next, group)))
  } while (wanted.size !== size)    // Mientras, se ha abierto otra parte de la aplicación.
  if (turn !== last) return    // Mientras llegaban, se ha elegido otro.
  try {
    localStorage.setItem(LANGUAGE_KEY, next)
  } catch { /* Se queda para esta visita. */ }
  apply(next)
}

function apply(next: Language): void {
  current = next
  words = loaded[next]
  for (const listener of [...listeners]) listener()
}

/** Al abrir: el idioma preferido, sin apuntarlo. Si no llegan sus textos, español. */
export async function startLanguage(): Promise<void> {
  const next = preferredLanguage()
  try {
    await load(next, 'public')
    apply(next)
  } catch {
    apply('es')
  }
}

// --- Los textos ------------------------------------------------------------------------

/** Los nombres de los huecos de un texto: `{nombre}`. */
type Holes<S extends string> = S extends `${string}{${infer Name}}${infer Rest}` ? Name | Holes<Rest> : never
/** Los nombres de sus marcas: `<a>…</a>`. */
type Tags<S extends string> = S extends `${string}</${infer Name}>${infer Rest}` ? Name | Tags<Rest> : never

type Value = string | number
type Rich<S extends string> =
  Record<Holes<S>, ReactNode> & Record<Tags<S>, (text: ReactNode) => ReactNode>
type Given<S extends string, V> = [Holes<S> | Tags<S>] extends [never] ? [] : [vars: V]

const HOLE = /\{(\w+)\}/g
const CONTEXT = '@@'

// «Orden@@de una lista»: el mismo texto español con dos sentidos. Lo de detrás no se enseña.
const spanish = (text: string) => text.split(CONTEXT, 1)[0]

function find(text: string): string {
  const said = Object.hasOwn(words, text) ? words[text] : undefined
  return typeof said === 'string' ? said : spanish(text)
}

function findPlural(one: string, other: string, n: number): string {
  const said = Object.hasOwn(words, other) ? words[other] : undefined
  if (typeof said !== 'object') return spanish(n === 1 ? one : other)
  return pluralRules().select(n) === 'one' ? said.one : said.other
}

function fill(text: string, vars: Record<string, Value>): string {
  return text.replace(HOLE, (hole, name: string) => (Object.hasOwn(vars, name) ? String(vars[name]) : hole))
}

export function t<S extends string>(text: S, ...[vars]: Given<S, Record<Holes<S>, Value>>): string {
  return fill(find(text), vars ?? {})
}

/** Con una cantidad. En el texto, `{n}` es esa cantidad con sus miles separados. */
export function tn<One extends string, Other extends string>(
  one: One, other: Other,
  vars: { n: number } & Record<Exclude<Holes<One> | Holes<Other>, 'n'>, Value>,
): string {
  return fill(findPlural(one, other, vars.n), { ...vars, n: count().format(vars.n) })
}

/** Como `t`, pero los huecos pueden ser elementos, y las marcas, funciones que los envuelven. */
export function tx<S extends string>(text: S, vars: Rich<S>): ReactNode {
  return build(find(text), vars)
}

export function txn<One extends string, Other extends string>(
  one: One, other: Other, vars: { n: number } & Omit<Rich<One | Other>, 'n'>,
): ReactNode {
  return build(findPlural(one, other, vars.n), { ...vars, n: count().format(vars.n) })
}

function build(text: string, vars: object): ReactNode {
  const given = vars as Record<string, ReactNode | ((text: ReactNode) => ReactNode)>
  const open: { tag: string, parts: ReactNode[] }[] = [{ tag: '', parts: [] }]
  for (const piece of text.split(/(\{\w+\}|<\/?\w+>)/)) {
    const [, slash, name] = /^(?:\{|<(\/?))(\w+)[}>]$/.exec(piece) ?? []
    const top = open[open.length - 1]
    if (name === undefined) {
      if (piece) top.parts.push(piece)
    } else if (piece.startsWith('{')) {
      top.parts.push(given[name] as ReactNode)
    } else if (!slash) {
      open.push({ tag: name, parts: [] })
    } else if (open.length > 1 && top.tag === name) {
      open.pop()
      const wrap = given[name] as (text: ReactNode) => ReactNode
      open[open.length - 1].parts.push(wrap(joined(top.parts)))
    }
  }
  return joined(open[0].parts)
}

const joined = (parts: ReactNode[]): ReactNode => createElement(Fragment, null, ...parts)

/** Una tabla de textos del módulo: cada uno sale en el idioma que haya al leerlo. */
export function labels<T extends Record<string, string>>(texts: T): { readonly [Name in keyof T]: string } {
  return lazily({ ...texts }, Object.keys(texts)) as { readonly [Name in keyof T]: string }
}

/** Una lista de opciones del módulo: se traducen los campos que se nombran. */
export function options<T extends object, Field extends keyof T & string>(
  list: readonly T[], ...fields: [Field, ...Field[]]
): T[] {
  return list.map((option) => lazily({ ...option }, fields) as T)
}

function lazily(target: object, fields: readonly string[]): object {
  for (const field of fields) {
    const text = (target as Record<string, unknown>)[field]
    if (typeof text === 'string') Object.defineProperty(target, field, { get: () => find(text), enumerable: true })
  }
  return target
}

// --- Los formatos ----------------------------------------------------------------------

/** Un formato de `Intl` por idioma, creado la primera vez: `perLanguage((locale) => new …)`. */
export function perLanguage<T>(create: (locale: string) => T): () => T {
  const made = new Map<string, T>()
  return () => {
    const which = locale()
    let format = made.get(which)
    if (format === undefined) made.set(which, format = create(which))
    return format
  }
}

const pluralRules = perLanguage((which) => new Intl.PluralRules(which))
const count = perLanguage((which) => new Intl.NumberFormat(which, { useGrouping: 'always' }))
