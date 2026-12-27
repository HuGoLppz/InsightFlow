/** El botón del buscador en móvil y tablet: lo abre en una ventana (D87). */

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import type { Company } from '../../api/types'
import { Sheet } from '../../components/Sheet'
import { SearchBox } from './SearchBox'
import { useSearchShortcut } from './useSearchShortcut'
import { t } from '../../i18n'

export function SearchButton({ company, className, children }: {
  company: Company, className: string, children: ReactNode,
}) {
  const input = useRef<HTMLInputElement>(null)
  const { key } = useLocation()
  // La ventana es de la página en la que se abrió: al ir a otra, queda cerrada.
  const [openAt, setOpenAt] = useState<string | null>(null)
  const open = openAt === key
  const setOpen = (value: boolean) => setOpenAt(value ? key : null)
  // Después de que la ventana se haya abierto: antes, el foco iría a «Cerrar».
  useEffect(() => { if (open) input.current?.focus() }, [open])
  useSearchShortcut(() => { setOpen(true); input.current?.focus() })

  return (
    <>
      <button type="button" className={className} aria-haspopup="dialog" aria-expanded={open}
              aria-label={t('Buscar')} onClick={() => setOpen(true)}>
        {children}
      </button>
      {open && (
        <Sheet title={t('Buscar')} onClose={() => setOpen(false)}>
          <SearchBox company={company} inputRef={input} onNavigate={() => setOpen(false)} />
        </Sheet>
      )}
    </>
  )
}
