import { onlineManager } from '@tanstack/react-query'
import { act, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { OfflineNotice } from './OfflineNotice'

afterEach(() => act(() => onlineManager.setOnline(true)))

it('dice que no hay conexión, y se quita al volver (D135)', () => {
  render(<OfflineNotice />)
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
  act(() => onlineManager.setOnline(false))
  expect(screen.getByRole('status')).toHaveTextContent('Sin conexión a internet.')
  act(() => onlineManager.setOnline(true))
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
})
