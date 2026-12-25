/**
 * Un `<dialog>` que se abre al montarse y se cierra al quitarse de la página.
 *
 * Con `showModal`, el navegador bloquea el resto de la página y guarda el foco dentro.
 * Cerrarlo antes de quitarlo es lo que devuelve el foco a donde estaba.
 */

import { useLayoutEffect, useRef } from 'react'

export function useModal() {
  const ref = useRef<HTMLDialogElement>(null)

  useLayoutEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    // jsdom (los tests) no tiene showModal: se abre como ventana normal.
    if (typeof dialog.showModal !== 'function') {
      dialog.setAttribute('open', '')
      return
    }
    if (!dialog.open) dialog.showModal()
    return () => dialog.close()
  }, [])

  return ref
}
