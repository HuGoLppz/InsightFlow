/**
 * Un botón que abre un panel con controles: junto al botón en un ordenador y una tablet, y como
 * panel desde abajo en un móvil. No bloquea la página; se cierra con Escape, tocando fuera o al
 * salir de él con el teclado.
 */

import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { t } from '../i18n'
import { ChevronDownIcon } from './icons'
import { Sheet } from './Sheet'
import { useScreen } from './useScreen'

type Props = {
  label: ReactNode
  /** El nombre del panel, y del botón si `label` no basta. */
  title: string
  className?: string
  /** El botón que cierra el panel del móvil. */
  doneLabel?: string
  children: ReactNode | ((close: () => void) => ReactNode)
}

export function Popover({ label, title, className = 'filter-button', doneLabel, children }: Props) {
  const phone = useScreen() === 'phone'
  const [open, setOpen] = useState(false)
  const wrap = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const id = useId()
  const floating = open && !phone

  useEffect(() => {
    if (!floating) return
    const trigger = button.current
    panel.current?.querySelector<HTMLElement>('button, input, select, a')?.focus()
    const outside = (target: EventTarget | null) => target instanceof Node && !wrap.current?.contains(target)
    const onPointer = (event: PointerEvent) => { if (outside(event.target)) setOpen(false) }
    const onFocus = (event: FocusEvent) => { if (outside(event.target)) setOpen(false) }
    document.addEventListener('pointerdown', onPointer)
    document.addEventListener('focusin', onFocus)
    return () => {
      document.removeEventListener('pointerdown', onPointer)
      document.removeEventListener('focusin', onFocus)
      // El panel ya no está. Si el foco se ha quedado sin sitio, vuelve al botón.
      if (document.activeElement === document.body) trigger?.focus()
    }
  }, [floating])

  const close = () => setOpen(false)

  // En el móvil no se cierra al elegir: se ven los cambios al pulsar «Ver resultados».
  const content = typeof children === 'function' ? children(phone ? () => {} : close) : children
  return (
    <div className="popover" ref={wrap}
         onKeyDown={(e) => {
           // Una ventana abierta desde el panel (cambiar la contraseña) se cierra sola.
           if (floating && e.key === 'Escape' && !(e.target as Element).closest('dialog')) { e.stopPropagation(); close() }
         }}>
      <button ref={button} type="button" className={className} aria-haspopup="dialog" aria-expanded={open}
              aria-controls={floating ? id : undefined} onClick={() => setOpen(!open)}>
        {label}<ChevronDownIcon />
      </button>
      {floating && <div ref={panel} id={id} role="dialog" aria-label={title} className="popover-panel">{content}</div>}
      {open && phone && (
        <Sheet title={title} onClose={() => setOpen(false)}>
          {content}
          <button type="button" className="btn btn-primary sheet-done" onClick={() => setOpen(false)}>{doneLabel ?? t('Hecho')}</button>
        </Sheet>
      )}
    </div>
  )
}
