/**
 * Para una parte de una pantalla a la que se llega con un enlace («#lapsing-EUR»): cuando ya
 * tiene lo suyo, se baja hasta ella, porque al abrir la página aún no estaba. Si lo de encima
 * termina de cargar después y la empuja, se vuelve a ella, hasta que la persona toca algo.
 */

import { useEffect, useRef, type RefObject } from 'react'
import { useLocation } from 'react-router'

const TOUCHED = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
/** Lo que tarda como mucho en cargar lo de encima; después, la página ya no se mueve sola. */
const SETTLED_MS = 10_000

export function useArrival<T extends HTMLElement>(anchor: string, ready: boolean): RefObject<T | null> {
  const { hash, key } = useLocation()
  const ref = useRef<T>(null)
  const here = ready && hash === `#${encodeURIComponent(anchor)}`
  useEffect(() => {
    if (!here) return
    const arrive = () => ref.current?.scrollIntoView?.({ block: 'start' })
    arrive()
    const grown = new ResizeObserver(arrive)
    grown.observe(document.body)
    const stop = () => {
      grown.disconnect()
      clearTimeout(settled)
      TOUCHED.forEach((event) => window.removeEventListener(event, stop))
    }
    const settled = setTimeout(stop, SETTLED_MS)
    TOUCHED.forEach((event) => window.addEventListener(event, stop, { passive: true }))
    return stop
  }, [here, key])
  return ref
}
