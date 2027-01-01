/**
 * Comprueba que todo lo que se ve pasa por `t` y está traducido al inglés y al francés (D119).
 *
 *     npm run i18n                              Todo, menos lo pendiente (src/i18n/pending/).
 *     npm run i18n -- src/features/alerts       Solo eso, esté pendiente o no.
 *     npm run i18n -- --pending                 Cuántos textos quedan en cada carpeta pendiente.
 *     npm run i18n -- --missing en [carpeta]    Los que faltan por traducir, en JSON para rellenar.
 *
 * También se pasa con los tests (src/i18n/check.test.ts). Un texto que no se traduce lleva
 * `// i18n: no` en su línea. Guía: docs/I18N.md.
 */

import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseSync } from 'vite'

const FRONTEND = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const DICTIONARIES = join(FRONTEND, 'src/i18n')
const LANGUAGES = ['en', 'fr']
const NOT_THIS = 'i18n: no'

/** Lo que ve quien no ha entrado se descarga aparte: sus textos, en estos (src/i18n/words/). */
export const PUBLIC_ZONES = ['common', 'landing', 'auth', 'help', 'invitations', 'report']

/** Lo que no se mira. */
const IGNORED = [/\.test\.tsx?$/, /\.d\.ts$/, /^src\/test\//, /^src\/i18n\/(en|fr|words|pending)\//,
  /^src\/features\/legal\/LegalText\.tsx$/]        // Los textos legales valen solo en español (D147).

const MARKS = new Set(['t', 'tn', 'tx', 'txn', 'labels', 'options'])
/** Lo que se traduce al llamarlo: no puede estar fuera de una función. */
const NOW = new Set(['t', 'tn', 'tx', 'txn'])

/** Atributos cuyo valor no se lee. Los demás, sí: `aria-label`, `title`, `what`… */
const UNSEEN_ATTRIBUTES = new Set(['className', 'id', 'type', 'autoComplete', 'href', 'to', 'src', 'role', 'key',
  'htmlFor', 'name', 'value', 'inputMode', 'd', 'viewBox', 'fill', 'stroke', 'style', 'rel', 'target', 'method',
  'accept', 'autoCapitalize', 'scope', 'path', 'aria-labelledby', 'aria-describedby', 'aria-live', 'transform',
  'dataKey', 'textAnchor', 'sizes', 'srcSet', 'loading', 'lang'])
/** Llamadas cuyos textos no se leen. */
const UNSEEN_CALLS = new Set(['querySelector', 'querySelectorAll', 'getElementById', 'getItem', 'setItem', 'removeItem',
  'addEventListener', 'removeEventListener', 'setAttribute', 'matchMedia', 'get', 'set', 'has', 'delete', 'append',
  'startsWith', 'endsWith', 'includes', 'split', 'replace', 'request', 'send', 'RegExp', 'URL', 'createElement'])

const BRAND = 'InsightFlow'
const SPANISH = /[áéíóúüñ¿¡«»ÁÉÍÓÚÑ…]/
const NAME = /^[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?: [\w(%){}áéíóúñ]+)*[.:]?$/
const WORDS = /^[a-záéíóúñ]+(?: [a-záéíóúñ{}]+)+$/
const LINKS = /(?:^| )(?:de|del|la|el|los|las|un|una|que|no|se|por|para|con|sin|en|al|es|ya|tu|hay|y|o)(?: |$)/

/** Si una cadena parece un texto para una persona, y no una clave o una clase. */
export function visible(text) {
  if (text.trim() === BRAND) return false
  if (!/\p{L}{2}/u.test(text)) return false
  return SPANISH.test(text) || NAME.test(text) || WORDS.test(text) || (text.includes(' ') && LINKS.test(text))
}

const short = (text, length = 90) => text.replace(/\s+/g, ' ').trim().slice(0, length)

// --- Un archivo --------------------------------------------------------------------------

/** Recorre un archivo: los textos marcados (`used`), los sueltos (`loose`) y las marcas mal puestas (`wrong`). */
export function readSource(name, code) {
  const { program, errors } = parseSync(name, code, { lang: name.endsWith('x') ? 'tsx' : 'ts' })
  if (errors.length > 0) throw new Error(`${name}: ${errors[0].message}`)
  const lines = code.split('\n')
  const starts = [0]
  for (const line of lines) starts.push(starts.at(-1) + line.length + 1)
  const lineOf = (offset) => starts.findLastIndex((start) => start <= offset)
  const at = (node) => `${name}:${lineOf(node.start) + 1}`
  const excepted = (node) => lines.slice(lineOf(node.start), lineOf(node.end) + 1).some((line) => line.includes(NOT_THIS))

  const used = new Map()       // Cada texto marcado, y dónde.
  const plurals = new Set()
  const loose = []
  const wrong = []

  const written = (node) => {
    if (node?.type === 'Literal' && typeof node.value === 'string') return node.value
    if (node?.type === 'TemplateLiteral') return node.quasis.map((part) => part.value.cooked).join('{}')
    if (node?.type === 'BinaryExpression' && node.operator === '+') {
      const left = written(node.left), right = written(node.right)
      return left === null && right === null ? null : `${left ?? '{}'}${right ?? '{}'}`
    }
    return null
  }

  /** Sin el tipo de delante o de detrás: `[…] as const`, `{…} satisfies X`. */
  const bare = (node) => (/^TS(As|Satisfies|NonNull)Expression$/.test(node?.type) ? bare(node.expression) : node)

  function mark(node, plural = false) {
    if (node?.type === 'Literal' && typeof node.value === 'string') {
      if (!used.has(node.value)) used.set(node.value, at(node))
      if (plural) plurals.add(node.value)
    } else {
      wrong.push(`${at(node)}: el texto no puede componerse ni venir de una variable: escríbelo entero, con {huecos}, y da los datos aparte`)
    }
  }

  function call(node, depth) {
    const name = node.callee.type === 'Identifier' ? node.callee.name
      : node.callee.type === 'MemberExpression' ? node.callee.property.name : ''
    if (node.callee.type === 'Identifier' && MARKS.has(name)) {
      if (NOW.has(name) && depth === 0) {
        wrong.push(`${at(node)}: se traduce al importar el módulo, cuando aún no se sabe el idioma: usa labels u options, o ponlo en una función`)
      }
      const [first, second, ...rest] = node.arguments
      if (name === 'labels') {
        const table = bare(first)
        if (table?.type !== 'ObjectExpression') wrong.push(`${at(node)}: labels lleva la tabla escrita ahí mismo`)
        for (const property of table?.properties ?? []) mark(property.value)
        return
      }
      if (name === 'options') {
        const fields = [second, ...rest].map(written)
        const list = bare(first)
        if (list?.type !== 'ArrayExpression') wrong.push(`${at(node)}: options lleva la lista escrita ahí mismo`)
        for (const option of list?.elements ?? []) {
          for (const property of option.properties ?? []) {
            if (fields.includes(property.key?.name)) mark(property.value)
            else visit(property.value, depth)
          }
        }
        return
      }
      const plural = name === 'tn' || name === 'txn'
      if (plural && written(first) === null) mark(first)
      mark(plural ? second : first, plural)
      for (const argument of plural ? rest : [second, ...rest]) visit(argument, depth)
      return
    }
    if (name === 'useMemo' && usesNow(node.arguments[0])
        && !(node.arguments[1]?.elements ?? []).some((item) => item?.name === 'language')) {
      wrong.push(`${at(node)}: un useMemo con textos necesita el idioma entre sus dependencias: const language = useLanguage()`)
    }
    visit(node.callee, depth)
    for (const argument of node.arguments) {
      if (UNSEEN_CALLS.has(name) && written(argument) !== null) continue
      visit(argument, depth)
    }
  }

  function usesNow(node) {
    let found = false
    walk(node, (inner) => {
      if (inner.type === 'CallExpression' && NOW.has(inner.callee.name)) found = true
    })
    return found
  }

  function text(node, value) {
    if (!excepted(node)) loose.push(`${at(node)}: sin traducir: «${short(value)}»`)
  }

  function visit(node, depth) {
    if (!node || typeof node !== 'object') return
    if (Array.isArray(node)) { for (const item of node) visit(item, depth); return }
    if (typeof node.type !== 'string') return
    switch (node.type) {
      case 'ImportDeclaration': case 'ExportAllDeclaration': case 'ImportExpression': case 'MetaProperty':
        return
      case 'ExportNamedDeclaration': visit(node.declaration, depth); return
      case 'JSXText':
        if (/\p{L}{2}/u.test(node.value) && node.value.trim() !== BRAND) text(node, node.value)
        return
      case 'JSXAttribute':
        if (!UNSEEN_ATTRIBUTES.has(node.name.name) && (node.name.name === 'data-label' || !String(node.name.name).startsWith('data-'))) {
          const value = written(node.value)
          if (value !== null && /^aria-(label|description|roledescription|valuetext)$|^(title|alt|placeholder|data-label)$/.test(node.name.name)) {
            if (/\p{L}{2}/u.test(value)) text(node.value, value)
          } else {
            visit(node.value, depth)
          }
        } else if (node.value?.type === 'JSXExpressionContainer') {
          marksOnly(node.value, depth)
        }
        return
      case 'CallExpression': call(node, depth); return
      case 'NewExpression':
        if (node.callee.name === 'RegExp' || node.callee.name === 'URL' || node.callee.object?.name === 'Intl') return
        visit(node.arguments, depth)
        return
      case 'Property':
        if (node.computed) visit(node.key, depth)
        visit(node.value, depth)
        return
      case 'MemberExpression':
        visit(node.object, depth)
        if (node.computed && written(node.property) === null) visit(node.property, depth)
        return
      case 'SwitchCase': visit(node.consequent, depth); return
      case 'BinaryExpression': {
        if (node.operator !== '+') {       // Una comparación: `kind === 'no data'`.
          for (const side of [node.left, node.right]) if (written(side) === null) visit(side, depth)
          return
        }
        const whole = written(node)
        if (whole !== null && visible(whole)) text(node, whole)
        walkHoles(node, depth)
        return
      }
      case 'Literal':
        if (typeof node.value === 'string' && visible(node.value)) text(node, node.value)
        return
      case 'TemplateLiteral':
        if (visible(written(node))) text(node, written(node))
        visit(node.expressions, depth)
        return
      case 'FunctionDeclaration': case 'FunctionExpression': case 'ArrowFunctionExpression':
        visit(node.params, depth + 1)
        visit(node.body, depth + 1)
        return
      case 'PropertyDefinition': visit(node.value, depth + 1); return
      case 'ExpressionStatement':
        if (node.directive) return
    }
    if (node.type.startsWith('TS') && !['TSAsExpression', 'TSSatisfiesExpression', 'TSNonNullExpression'].includes(node.type)) return
    for (const [key, value] of Object.entries(node)) {
      if (key !== 'type' && key !== 'typeAnnotation' && key !== 'typeArguments') visit(value, depth)
    }
  }

  /** Lo que no es texto dentro de una suma: `'…' + f('…')`. */
  function walkHoles(node, depth) {
    if (node.type === 'BinaryExpression' && node.operator === '+') {
      walkHoles(node.left, depth)
      walkHoles(node.right, depth)
    } else if (node.type === 'TemplateLiteral') visit(node.expressions, depth)
    else if (node.type !== 'Literal') visit(node, depth)
  }

  /** En un atributo que no se lee puede haber marcas (`value={t('…')}`): cuentan. */
  function marksOnly(node, depth) {
    const before = loose.length
    visit(node, depth)
    loose.length = before
  }

  visit(program.body, 0)
  return { used, plurals, loose, wrong }
}

function walk(node, look) {
  if (!node || typeof node !== 'object') return
  if (Array.isArray(node)) { for (const item of node) walk(item, look); return }
  if (typeof node.type === 'string') look(node)
  for (const value of Object.values(node)) if (value && typeof value === 'object') walk(value, look)
}

// --- Los diccionarios ----------------------------------------------------------------------

/** La zona de un archivo: su carpeta de pantallas, `landing` o, lo de todos, `common`. */
export function zoneOf(name) {
  const [, feature] = /^src\/features\/([^/]+)\//.exec(name) ?? []
  return feature ?? (name.startsWith('src/landing/') ? 'landing' : 'common')
}

const holes = (text) => [...text.matchAll(/\{(\w+)\}/g)].map((found) => found[1])
const tags = (text) => [...text.matchAll(/<(\/?\w+)>/g)].map((found) => found[1])
const same = (left, right) => [...new Set(left)].sort().join() === [...new Set(right)].sort().join()

/**
 * Lo que falta, lo que sobra y lo que no cuadra en los diccionarios de un idioma. `files`: cada
 * archivo y sus textos. `used`: cada texto, y los archivos donde se usa.
 */
export function wrongTranslations(language, files, used, plurals) {
  const found = []
  const seen = new Map()
  for (const [file, words] of Object.entries(files)) {
    for (const [text, said] of Object.entries(words)) {
      const where = `src/i18n/${language}/${file}: «${short(text, 70)}»`
      if (!used.has(text)) { found.push(`${where} ya no se usa en ningún sitio`); continue }
      const plural = plurals.has(text)
      if (plural !== (typeof said === 'object')) {
        found.push(`${where} ${plural ? 'cambia con la cantidad: {"one": …, "other": …}' : 'no cambia con la cantidad: es un solo texto'}`)
        continue
      }
      const forms = plural ? { one: said.one, other: said.other } : { other: said }
      for (const [form, value] of Object.entries(forms)) {
        if (typeof value !== 'string' || value.trim() === '') { found.push(`${where} está sin traducir`); continue }
        // El singular puede decir «un pedido», sin el número.
        const given = form === 'one' && !holes(value).includes('n') ? [...holes(value), 'n'] : holes(value)
        if (!same(given, form === 'one' ? [...holes(text), 'n'] : holes(text))) found.push(`${where} no tiene los mismos {huecos}`)
        if (tags(value).join() !== tags(text).join() && !same(tags(value), tags(text))) found.push(`${where} no tiene las mismas <marcas>`)
      }
      const before = seen.get(text)
      if (before && JSON.stringify(before.said) !== JSON.stringify(said)) {
        found.push(`${where} se traduce de otra manera en ${before.file}`)
      }
      seen.set(text, { file, said, open: (before?.open ?? false) || PUBLIC_ZONES.includes(file.replace('.json', '')) })
    }
  }
  for (const [text, places] of used) {
    const word = seen.get(text)
    if (!word) { found.push(`${places[0]}: falta en ${language}: «${short(text)}»`); continue }
    const open = places.find((place) => PUBLIC_ZONES.includes(zoneOf(place)))
    if (open && !word.open) {
      found.push(`${open}: «${short(text, 70)}» lo ve quien no ha entrado: en ${language}, ponlo en ${zoneOf(open)}.json`)
    }
  }
  return found
}

function dictionaries(language) {
  const folder = join(DICTIONARIES, language)
  if (!existsSync(folder)) return {}
  return Object.fromEntries(readdirSync(folder).filter((file) => file.endsWith('.json')).sort()
    .map((file) => [file, JSON.parse(readFileSync(join(folder, file), 'utf8'))]))
}

// --- Todo ----------------------------------------------------------------------------------

function sources() {
  return readdirSync(join(FRONTEND, 'src'), { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile() && /\.tsx?$/.test(entry.name))
    .map((entry) => relative(FRONTEND, join(entry.parentPath, entry.name)).replaceAll('\\', '/'))
    .filter((name) => !IGNORED.some((pattern) => pattern.test(name)))
    .sort()
}

/** Las carpetas y archivos que aún no se han convertido: un archivo por lote, una por línea. */
export function pending() {
  const folder = join(DICTIONARIES, 'pending')
  return readdirSync(folder).filter((file) => file.endsWith('.txt')).sort()
    .flatMap((file) => readFileSync(join(folder, file), 'utf8').split('\n'))
    .map((line) => line.trim()).filter((line) => line && !line.startsWith('#'))
}

const within = (name, places) => places.some((place) => {
  const clean = place.replaceAll('\\', '/').replace(/^\.\//, '').replace(/^frontend\//, '').replace(/\/$/, '')
  return name === clean || name.startsWith(`${clean}/`)
})

function readAll() {
  return sources().map((name) => ({ name, ...readSource(name, readFileSync(join(FRONTEND, name), 'utf8')) }))
}

export function problems(only = []) {
  const waiting = pending()
  const used = new Map()
  const plurals = new Set()
  const found = []
  for (const file of readAll()) {
    for (const [text, place] of file.used) used.set(text, [...(used.get(text) ?? []), place])
    for (const text of file.plurals) plurals.add(text)
    if (only.length > 0 ? within(file.name, only) : !within(file.name, waiting)) found.push(...file.loose, ...file.wrong)
  }
  for (const language of LANGUAGES) {
    const wrong = wrongTranslations(language, dictionaries(language), used, plurals)
    found.push(...(only.length === 0 ? wrong : wrong.filter((line) => within(line.split(':')[0], only))))
  }
  if (only.length === 0) {
    found.push(...waiting.filter((place) => !existsSync(join(FRONTEND, place)))
      .map((place) => `src/i18n/pending: ${place} no existe`))
  }
  return found
}

function missing(language, only) {
  const known = new Set(Object.values(dictionaries(language)).flatMap(Object.keys))
  const found = {}
  for (const file of readAll()) {
    if (only.length > 0 && !within(file.name, only)) continue
    for (const text of file.used.keys()) {
      if (!known.has(text)) found[text] = file.plurals.has(text) ? { one: '', other: '' } : ''
    }
  }
  return found
}

function main(args) {
  if (args[0] === '--missing') {
    console.log(JSON.stringify(missing(args[1], args.slice(2)), null, 2))
    return 0
  }
  if (args[0] === '--pending') {
    const files = readAll()
    let total = 0
    for (const place of pending()) {
      const left = files.filter(({ name }) => within(name, [place])).reduce((sum, { loose }) => sum + loose.length, 0)
      total += left
      console.log(`${String(left).padStart(5)}  ${place}`)
    }
    console.log(`${String(total).padStart(5)}  en total`)
    return 0
  }
  const found = problems(args)
  console.log(found.length > 0 ? found.join('\n') : 'Todo traducido.')
  return found.length > 0 ? 1 : 0
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) process.exit(main(process.argv.slice(2)))
