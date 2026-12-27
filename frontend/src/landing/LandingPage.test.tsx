/** La página de presentación (T53): sus botones, sus enlaces y lo que se puede tocar. */

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { analysis, extras, fields, sampleFiles } from './content'
import { LandingPage } from './LandingPage'

const images = import.meta.glob('./images/*.webp')

const show = (contactEmail: string | null) =>
  render(<MemoryRouter><LandingPage contactEmail={contactEmail} /></MemoryRouter>)

describe('el botón principal', () => {
  it('con un correo de contacto, abre un correo ya empezado y lo enseña al final', () => {
    show('hola@insightflow.example')

    const links = screen.getAllByRole('link', { name: 'Pedir una demo' })
    expect(links).toHaveLength(3)   // cabecera, principio y final
    for (const link of links) {
      const url = new URL(link.getAttribute('href')!)
      expect(url.protocol + url.pathname).toBe('mailto:hola@insightflow.example')
      expect(url.searchParams.get('subject')).toBe('Demo de InsightFlow')
      expect(url.searchParams.get('body')).toContain('Mi negocio:')
    }
    expect(screen.getByText('hola@insightflow.example')).toBeInTheDocument()
  })

  it('sin correo, lleva a entrar y no ofrece una demo', () => {
    show(null)

    expect(screen.queryByRole('link', { name: 'Pedir una demo' })).not.toBeInTheDocument()
    for (const link of screen.getAllByRole('link', { name: 'Entrar' })) {
      expect(link).toHaveAttribute('href', '/entrar')
    }
    expect(screen.getByRole('heading', { name: '¿Ya tienes cuenta?' })).toBeInTheDocument()
  })
})

it('cada enlace a un apartado lleva a uno que existe', () => {
  const { container } = show(null)
  const anchors = [...container.querySelectorAll<HTMLAnchorElement>('a[href^="#"]')]
  expect(anchors.length).toBeGreaterThan(4)
  for (const anchor of anchors) {
    expect(container.querySelector(anchor.getAttribute('href')!), anchor.textContent!).not.toBeNull()
  }
})

describe('de las columnas del archivo a los campos', () => {
  it('al cambiar de archivo cambian las columnas y los campos siguen igual', async () => {
    show(null)
    const from = () => within(screen.getByRole('list', { name: 'Columnas del archivo' })).getAllByRole('listitem')
    const to = () => screen.getByRole('list', { name: 'En InsightFlow' }).textContent
    const before = to()
    expect(from()[4]).toHaveTextContent('PVP pasa a Importe')

    await userEvent.click(screen.getByRole('button', { name: 'Facturas' }))

    expect(screen.getByRole('button', { name: 'Facturas' })).toHaveAttribute('aria-pressed', 'true')
    expect(from()[0]).toHaveTextContent('InvoiceNo pasa a Pedido y Estado')
    expect(to()).toBe(before)
  })

  it.each(sampleFiles)('«$label» llega a todos los campos', ({ columns }) => {
    expect(new Set(columns.flatMap(({ to }) => to))).toEqual(new Set(fields.map(({ id }) => id)))
  })
})

it('cuenta lo demás que hace, con el enlace en el menú', () => {
  show(null)
  const section = screen.getByRole('region', { name: extras.title })
  expect(within(section).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual([
    'Informes a medida', 'Por qué cambian las ventas', 'La segunda compra', 'Existencias',
    'Avisos', 'Impuestos', 'Pregunta a tu asistente de IA', 'En tu idioma y en el móvil',
  ])
  for (const link of screen.getAllByRole('link', { name: 'Más' })) {
    expect(link).toHaveAttribute('href', '#mas')
  }
})

describe('las preguntas', () => {
  it('siempre hay una abierta, con la pantalla que la contesta', async () => {
    show(null)
    const [first, second] = analysis.questions
    expect(screen.getByRole('button', { name: first.question })).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('img', { name: first.alt })).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: second.question }))

    expect(screen.getByRole('button', { name: first.question })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('img', { name: first.alt })).not.toBeInTheDocument()
    expect(screen.getByRole('img', { name: second.alt })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: second.question }))
    expect(screen.getByRole('button', { name: second.question })).toHaveAttribute('aria-expanded', 'true')
  })
})

it.each(['panel', ...analysis.questions.map(({ shot }) => shot)])(
  'la imagen «%s» está en sus cuatro versiones', (name) => {
    for (const size of ['wide', 'phone']) {
      for (const scheme of ['light', 'dark']) {
        expect(images).toHaveProperty([`./images/${name}-${size}-${scheme}.webp`])
      }
    }
  })

it('cita la fuente de los datos de las pantallas (CC BY 4.0)', () => {
  show(null)
  expect(screen.getByRole('link', { name: /Online Retail/ })).toHaveAttribute('href', 'https://doi.org/10.24432/C5BW33')
})
