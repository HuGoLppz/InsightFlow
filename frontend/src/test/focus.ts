/** Volver a la ventana del navegador, que hace refrescar lo que ya no es reciente. */

import { focusManager } from '@tanstack/react-query'
import { act } from '@testing-library/react'

export function refocusWindow() {
  act(() => {
    focusManager.setFocused(false)
    focusManager.setFocused(true)
  })
  focusManager.setFocused(undefined)
}

/** Deja que lleguen a la pantalla las respuestas que ya se han recibido. */
export const settled = () => act(() => new Promise<void>((resolve) => { setTimeout(resolve, 20) }))
