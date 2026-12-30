/** El filtro de «Ayuda»: sin distinguir mayúsculas ni tildes, en la pregunta y en la respuesta. */

import { describe, expect, it } from 'vitest'
import { filterHelp, type HelpGroup } from './helpSearch'

const groups: HelpGroup[] = [
  {
    title: 'Importar ventas',
    items: [
      { question: '¿Qué pasa si subo el mismo archivo dos veces?', answer: 'Te lo dice antes de importarlo.' },
      { question: '¿Cómo deshago una importación?', answer: 'Se revierte desde Cargas.' },
    ],
  },
  {
    title: 'Entender las cifras',
    items: [{ question: '¿Por qué no se suman monedas distintas?', answer: 'Cada cifra va por moneda.' }],
  },
]

const questions = (found: HelpGroup[]) => found.flatMap((group) => group.items.map((item) => item.question))

describe('filterHelp', () => {
  it('sin texto devuelve todos los grupos', () => {
    expect(filterHelp(groups, '   ')).toEqual(groups)
  })

  it('no distingue mayúsculas', () => {
    expect(questions(filterHelp(groups, 'ARCHIVO'))).toEqual(['¿Qué pasa si subo el mismo archivo dos veces?'])
  })

  it('no distingue tildes, ni en la búsqueda ni en el texto', () => {
    expect(questions(filterHelp(groups, 'como deshago'))).toEqual(['¿Cómo deshago una importación?'])
    expect(questions(filterHelp(groups, 'cómo deshago'))).toEqual(['¿Cómo deshago una importación?'])
    expect(questions(filterHelp(groups, 'por que'))).toEqual(['¿Por qué no se suman monedas distintas?'])
  })

  it('busca desde el principio de las palabras: «iva» no es «activa»', () => {
    const [group] = groups
    const more = [{ ...group, items: [{ question: '¿Cómo activo algo?', answer: 'Se activa.' }, { question: '¿Lleva IVA?', answer: 'No.' }] }]
    expect(questions(filterHelp(more, 'iva'))).toEqual(['¿Lleva IVA?'])
  })

  it('busca también en la respuesta', () => {
    expect(questions(filterHelp(groups, 'revierte'))).toEqual(['¿Cómo deshago una importación?'])
  })

  it('quita los grupos sin ninguna duda que coincida', () => {
    expect(filterHelp(groups, 'monedas').map((group) => group.title)).toEqual(['Entender las cifras'])
  })

  it('sin coincidencias devuelve una lista vacía', () => {
    expect(filterHelp(groups, 'zzzz')).toEqual([])
  })
})
