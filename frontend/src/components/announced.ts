/** Lleva el foco al título de la pantalla cuando se llega desde otra. */

import { createContext } from 'react'

/**
 * Anota que se enseña la pantalla de una dirección, y dice si es otra que la anterior.
 * Lo pone quien tiene las pantallas dentro; sin ello no se mueve el foco.
 */
export const Announce = createContext<(pathname: string) => boolean>(() => false)
