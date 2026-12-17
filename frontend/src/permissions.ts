/**
 * Qué permite cada rol, solo para no enseñar botones que la API rechazaría (T29).
 *
 * Repite `ROLE_PERMISSIONS` de backend/app/services/access.py (D19). La API sigue
 * decidiendo: si esta tabla se desfasa, la API responde con su error de permisos.
 */

import type { Role } from './api/types'

const CAN_IMPORT: Record<Role, boolean> = {
  owner: true,
  admin: true,
  analyst: false,
  reader: false,
}

/** Importar, confirmar, descartar y revertir cargas, y crear perfiles. */
export function canImport(role: Role): boolean {
  return CAN_IMPORT[role]
}
