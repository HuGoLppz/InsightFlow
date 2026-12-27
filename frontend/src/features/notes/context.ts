/**
 * La empresa de la pantalla, para que cualquier gráfico de evolución enseñe sus notas (D104) sin
 * que cada pantalla se las pase. Sin ella (un gráfico suelto), no hay notas.
 */

import { createContext } from 'react'
import type { Company } from '../../api/types'

export const NotesCompany = createContext<Company | null>(null)
