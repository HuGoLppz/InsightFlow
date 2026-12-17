/** Nombres en español de los valores que devuelve la API. Solo para mostrarlos. */

import type { BatchStatus, IssueLevel, Role } from './api/types'

export const ROLE_LABELS: Record<Role, string> = {
  owner: 'Propietario',
  admin: 'Administrador',
  analyst: 'Analista',
  reader: 'Lector',
}

export const BATCH_STATUS_LABELS: Record<BatchStatus, string> = {
  queued: 'En cola',
  processing: 'Procesando',
  pending_review: 'Pendiente de revisar',
  confirmed: 'Confirmada',
  discarded: 'Descartada',
  failed: 'Fallida',
  reverted: 'Revertida',
}

export const LEVEL_LABELS: Record<IssueLevel, string> = {
  error: 'Error',
  warning: 'Advertencia',
  info: 'Información',
}

/** Tipos de línea del modelo canónico (IMPORT_FORMAT.md §1.2). */
const LINE_TYPE_LABELS: Record<string, string> = {
  sale: 'Ventas',
  cancellation: 'Anulaciones',
  return: 'Devoluciones',
  discount: 'Descuentos',
  shipping: 'Envíos',
  fee: 'Comisiones',
  financial_adjustment: 'Ajustes',
  inventory_movement: 'Movimientos de inventario',
  other: 'Otras',
}

export function lineTypeLabel(lineType: string): string {
  return LINE_TYPE_LABELS[lineType] ?? lineType
}
