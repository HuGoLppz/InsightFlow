/**
 * La cabecera de una pantalla: su título, que también es el de la pestaña del navegador, y una
 * frase. Al llegar desde otra pantalla el título recibe el foco, para que un lector de pantalla
 * la anuncie y el teclado empiece por ahí; al abrir la aplicación, no.
 */

import { useContext, useEffect, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import { t } from '../i18n'
import { Announce } from './announced'

type Props = {
  title: string
  /** Lo que se ve en lugar de `title`, si no es solo texto. */
  heading?: ReactNode
  /** Encima del título: el enlace para volver. */
  back?: ReactNode
  /** Lo que distingue esta página de otra con la misma ruta: la ficha de un producto. */
  part?: string
  className?: string
  children?: ReactNode
}

export function PageHeader({ title, heading, back, part = '', className = '', children }: Props) {
  const { pathname } = useLocation()
  const announce = useContext(Announce)
  const ref = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    document.title = `${title} · InsightFlow`
    return () => { document.title = t('InsightFlow: análisis de ventas y clientes') }
  }, [title])

  useEffect(() => {
    if (announce(pathname + part)) ref.current?.focus({ preventScroll: true })
  }, [announce, pathname, part])

  return (
    <header className={`page-header ${className}`.trim()}>
      {back}
      <h1 ref={ref} tabIndex={-1}>{heading ?? title}</h1>
      {children}
    </header>
  )
}
