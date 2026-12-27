/** Nombres de los valores que devuelve la API. Solo para mostrarlos. */

import type { BatchStatus, IssueLevel, Role } from './api/types'
import { labels } from './i18n'

export const ROLE_LABELS: Record<Role, string> = labels({
  owner: 'Propietario',
  admin: 'Administrador',
  analyst: 'Analista',
  reader: 'Lector',
})

export const BATCH_STATUS_LABELS: Record<BatchStatus, string> = labels({
  queued: 'En cola',
  processing: 'Procesando',
  pending_review: 'Pendiente de revisar',
  confirmed: 'Confirmada',
  discarded: 'Descartada',
  failed: 'Fallida',
  reverted: 'Revertida',
})

export const LEVEL_LABELS: Record<IssueLevel, string> = labels({
  error: 'Error',
  warning: 'Advertencia',
  info: 'Información',
})

/** Tipos de línea del modelo canónico (IMPORT_FORMAT.md §1.2). */
const LINE_TYPE_LABELS: Record<string, string> = labels({
  sale: 'Ventas',
  cancellation: 'Anulaciones',
  return: 'Devoluciones',
  discount: 'Descuentos',
  shipping: 'Envíos',
  fee: 'Comisiones',
  financial_adjustment: 'Ajustes@@tipo de línea',
  inventory_movement: 'Movimientos de inventario',
  other: 'Otras',
})

export function lineTypeLabel(lineType: string): string {
  return LINE_TYPE_LABELS[lineType] ?? lineType
}
