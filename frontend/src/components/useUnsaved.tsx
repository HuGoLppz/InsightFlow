/**
 * Lo escrito y sin guardar no se pierde por un clic (D135): al ir a otra página por un enlace se
 * pregunta antes, y al cerrar la pestaña o recargar lo pregunta el navegador. «Atrás» no se puede
 * parar con este enrutador.
 */

import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { t } from '../i18n'
import { ConfirmDialog } from './ConfirmDialog'

/** `dirty`: hay algo sin guardar. Devuelve la ventana y cómo preguntar antes de otra cosa que lo borraría. */
export function useUnsaved(dirty: boolean): { dialog: ReactNode, guard: (go: () => void) => void } {
  const navigate = useNavigate()
  const [leaving, setLeaving] = useState<(() => void) | null>(null)

  useEffect(() => {
    if (!dirty) return
    const onUnload = (event: BeforeUnloadEvent) => event.preventDefault()
    const onClick = (event: MouseEvent) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
      const link = (event.target as Element).closest?.('a[href]')
      if (!(link instanceof HTMLAnchorElement) || link.target || link.hasAttribute('download')) return
      if (link.origin !== window.location.origin || link.pathname === window.location.pathname) return
      event.preventDefault()
      event.stopPropagation()
      setLeaving(() => () => navigate(`${link.pathname}${link.search}${link.hash}`))
    }
    window.addEventListener('beforeunload', onUnload)
    // Antes que React Router, que escucha en la raíz.
    document.addEventListener('click', onClick, true)
    return () => {
      window.removeEventListener('beforeunload', onUnload)
      document.removeEventListener('click', onClick, true)
    }
  }, [dirty, navigate])

  return {
    guard: (go) => (dirty ? setLeaving(() => go) : go()),
    dialog: leaving && (
      <ConfirmDialog title={t('¿Salir sin guardar?')} confirmLabel={t('Salir sin guardar')} busy={false} error={null}
                     onConfirm={() => { setLeaving(null); leaving() }} onCancel={() => setLeaving(null)}>
        <p>{t('Lo que has escrito en esta página se perderá.')}</p>
      </ConfirmDialog>
    ),
  }
}
