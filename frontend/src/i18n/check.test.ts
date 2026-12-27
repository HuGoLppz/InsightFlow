import { describe, expect, it } from 'vitest'
// @ts-expect-error: es un script de Node, sin tipos.
import { problems, readSource, wrongTranslations } from '../../scripts/i18n.mjs'

const read = (code: string) => readSource('src/features/x/X.tsx', code) as {
  used: Map<string, string>, plurals: Set<string>, loose: string[], wrong: string[],
}

describe('El comprobador de idiomas', () => {
  /** Si falla: `npm run i18n` lo dice línea a línea. Cómo se arregla, en docs/I18N.md. */
  it('todo lo que se ve está traducido, salvo lo pendiente', () => {
    expect(problems()).toEqual([])
  })

  it.each([
    ['un texto suelto', 'const X = () => <p>Ventas netas</p>'],
    ['un atributo que se lee', 'const X = () => <button aria-label="Cerrar" />'],
    ['una elección', "const X = ({ a }) => <p>{a ? 'No hay datos' : null}</p>"],
    ['una plantilla', 'const X = ({ n }) => <p>{`Hace ${n} días`}</p>'],
    ['un mensaje de error', "const f = () => { throw new Error('No se pudo guardar') }"],
    ['una tabla del módulo', "const NAMES = { sale: 'Ventas' }"],
  ])('señala %s', (_name, code) => {
    expect(read(code).loose).toHaveLength(1)
  })

  it.each([
    ['clases y direcciones', '<a className="btn btn-primary" href="/empresas/lista de todo">{t(\'Ir\')}</a>'],
    ['comparaciones', "{kind === 'no data' && null}"],
    ['la marca', '<span>InsightFlow</span>'],
    ['lo que se excluye', '<b>Excel de siempre</b> {/* i18n: no */}'],
  ])('no señala %s', (_name, code) => {
    expect(read(`const X = ({ kind }) => <div>${code}</div>`).loose).toEqual([])
  })

  it('mira dentro de una lista o una tabla con tipo', () => {
    const { used, wrong } = read(`const A = options([{ id: 'x', label: 'Pedidos' }] as const, 'label')
      const B = labels({ sale: 'Ventas' } satisfies Names)`)
    expect([...used.keys()]).toEqual(['Pedidos', 'Ventas'])
    expect(wrong).toEqual([])
    expect(read("const A = options(LIST, 'label')").wrong[0]).toContain('escrita ahí mismo')
  })

  it('encuentra las marcas que no funcionarían', () => {
    expect(read("const TITLE = t('Ventas')").wrong[0]).toContain('se traduce al importar el módulo')
    expect(read('const f = (x) => t(x)').wrong[0]).toContain('escríbelo entero')
    expect(read('const f = (x) => t(`Hace ${x} días`)').wrong[0]).toContain('escríbelo entero')
    expect(read("const F = () => useMemo(() => t('Ventas'), [])").wrong[0]).toContain('useMemo')
    expect(read("const F = () => useMemo(() => t('Ventas'), [language])").wrong).toEqual([])
  })

  it('lee las tablas y las listas marcadas', () => {
    const { used, loose } = read(`const A = labels({ sale: 'Ventas' })
      const B = options([{ id: 'x', label: 'Pedidos', noun: 'los pedidos', other: 'Sin marcar' }], 'label', 'noun')`)
    expect([...used.keys()]).toEqual(['Ventas', 'Pedidos', 'los pedidos'])
    expect(loose).toHaveLength(1)
  })

  it('compara los huecos y las marcas de cada traducción', () => {
    const used = new Map([['Hace {n} días', ['src/features/x/X.tsx:1']], ['Lee la <a>ayuda</a>', ['src/features/x/X.tsx:2']],
                          ['Entrar', ['src/features/auth/X.tsx:3']], ['Falta', ['src/features/x/X.tsx:4']]])
    const check = (words: object) => wrongTranslations('en', { 'x.json': words }, used, new Set(['Hace {n} días'])) as string[]
    const good = { 'Hace {n} días': { one: 'Yesterday', other: '{n} days ago' }, 'Lee la <a>ayuda</a>': 'Read the <a>help</a>' }

    expect(check(good)).toEqual([
      'src/features/auth/X.tsx:3: falta en en: «Entrar»', 'src/features/x/X.tsx:4: falta en en: «Falta»'])
    const wrong = check({ ...good, 'Hace {n} días': { one: '', other: '{days} days ago' }, 'Lee la <a>ayuda</a>': 'Read it',
                          Entrar: 'Sign in', Falta: 'Missing', Vieja: 'Old' })
    expect(wrong.map((line) => line.replace(/^.*» /, ''))).toEqual([
      'está sin traducir', 'no tiene los mismos {huecos}', 'no tiene las mismas <marcas>',
      'ya no se usa en ningún sitio', 'lo ve quien no ha entrado: en en, ponlo en auth.json'])
  })
})
