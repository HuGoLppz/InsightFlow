/**
 * Un panel que se abre sobre la página: desde abajo en un móvil, junto a la barra en una
 * tablet (T51). Se cierra con su botón, con Escape o tocando fuera.
 */

import { useId, type ReactNode } from 'react'
import { CloseIcon } from './icons'
import { useModal } from './useModal'
import { t } from '../i18n'

export function Sheet({ title, children, onClose }: { title: string, children: ReactNode, onClose: () => void }) {
  const ref = useModal()
  const titleId = useId()
  return (
    <dialog ref={ref} className="sheet" aria-labelledby={titleId}
            onCancel={(e) => { if (e.target === e.currentTarget) { e.preventDefault(); onClose() } }}
            // El fondo pertenece al propio `<dialog>`; lo de dentro está en `sheet-inner`.
            onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="sheet-inner">
        <div className="sheet-head">
          <h2 id={titleId}>{title}</h2>
          <button type="button" className="icon-button" aria-label={t('Cerrar')} onClick={onClose}><CloseIcon /></button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
