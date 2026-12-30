import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { Link, MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { useUnsaved } from './useUnsaved'

function Form({ onOther = () => {} }: { onOther?: () => void }) {
  const [text, setText] = useState('')
  const { dialog, guard } = useUnsaved(text !== '')
  return (
    <>
      {dialog}
      <input aria-label="Nombre" value={text} onChange={(e) => setText(e.target.value)} />
      <Link to="/otra?x=1">Otra página</Link>
      <button type="button" onClick={() => guard(onOther)}>Cambiar de año</button>
    </>
  )
}

const show = (onOther?: () => void) => render(
  <MemoryRouter initialEntries={['/form']}>
    <Routes>
      <Route path="/form" element={<Form onOther={onOther} />} />
      <Route path="/otra" element={<p>La otra</p>} />
    </Routes>
  </MemoryRouter>)

describe('lo escrito y sin guardar (D135)', () => {
  it('sin nada escrito, un enlace va sin preguntar', async () => {
    show()
    await userEvent.click(screen.getByRole('link', { name: 'Otra página' }))
    expect(screen.getByText('La otra')).toBeInTheDocument()
  })

  it('con algo escrito pregunta: quedarse no pierde nada, y salir va a donde se iba', async () => {
    show()
    await userEvent.type(screen.getByLabelText('Nombre'), 'Enero')
    await userEvent.click(screen.getByRole('link', { name: 'Otra página' }))
    expect(screen.getByRole('dialog', { name: '¿Salir sin guardar?' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByLabelText('Nombre')).toHaveValue('Enero')

    await userEvent.click(screen.getByRole('link', { name: 'Otra página' }))
    await userEvent.click(screen.getByRole('button', { name: 'Salir sin guardar' }))
    expect(screen.getByText('La otra')).toBeInTheDocument()
  })

  it('también antes de cambiar algo que lo borraría', async () => {
    const other = vi.fn()
    show(other)
    await userEvent.type(screen.getByLabelText('Nombre'), 'Enero')
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar de año' }))
    expect(other).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Salir sin guardar' }))
    expect(other).toHaveBeenCalledOnce()
  })
})
