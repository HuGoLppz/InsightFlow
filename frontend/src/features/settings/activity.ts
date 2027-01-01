/** Cómo se lee cada apunte del registro de actividad (D116). */

import type { ActivityEntry, Role } from '../../api/types'
import { ROLE_LABELS } from '../../labels'
import { noteDates } from '../notes/noteDates'
import { labels, options, t } from '../../i18n'

export const KINDS = options([
  { id: 'import', label: 'Cargas' },
  { id: 'profile', label: 'Perfiles de importación' },
  { id: 'member', label: 'Personas' },
  { id: 'company', label: 'Empresa y objetivos' },
  { id: 'api_key', label: 'Claves de subida' },
  { id: 'connection', label: 'Tiendas conectadas' },
  { id: 'assistant_key', label: 'Claves de asistente' },
  { id: 'report', label: 'Informe por correo' },
  { id: 'alert', label: 'Avisos por correo' },
  { id: 'download', label: 'Descargas programadas' },
  { id: 'view', label: 'Vistas e informes compartidos' },
  { id: 'note', label: 'Notas' },
  { id: 'stock', label: 'Existencias' },
  { id: 'customer', label: 'Datos de clientes borrados' },
  { id: 'merge', label: 'Clientes y productos repetidos' },
], 'label')

const LABELS: Record<string, string> = labels({
  'company.created': 'Creó la empresa',
  'company.updated': 'Cambió los ajustes',
  'company.deletion_requested': 'Pidió borrar la empresa',
  'company.deletion_cancelled': 'Canceló el borrado de la empresa',
  'company.targets_updated': 'Cambió los objetivos de ventas',
  'company.benchmark_joined': 'Activó la comparación con otras tiendas',
  'company.benchmark_left': 'Dejó la comparación con otras tiendas',
  'member.invited': 'Invitó a una persona',
  'member.invitation_revoked': 'Anuló una invitación',
  'member.joined': 'Entró en la empresa',
  'member.role_changed': 'Cambió el rol de una persona',
  'member.removed': 'Quitó a una persona',
  'member.left': 'Salió de la empresa',
  'member.account_deleted': 'Borró su cuenta',
  'profile.created': 'Creó un perfil de importación',
  'profile.updated': 'Cambió un perfil de importación',
  'profile.deleted': 'Borró un perfil de importación',
  'profile.archived': 'Archivó un perfil de importación',
  'profile.restored': 'Recuperó un perfil de importación',
  'profile.auto_confirm_on': 'Activó que sus cargas se confirmen solas',
  'profile.auto_confirm_off': 'Quitó que sus cargas se confirmen solas',
  'import.uploaded': 'Subió un archivo',
  'import.confirmed': 'Confirmó una carga',
  'import.auto_confirmed': 'Subió una carga que se confirmó sola',
  'import.discarded': 'Descartó una carga',
  'import.reverted': 'Revirtió una carga',
  'api_key.created': 'Creó una clave de subida',
  'api_key.revoked': 'Revocó una clave de subida',
  'assistant_key.created': 'Creó una clave de asistente',
  'assistant_key.revoked': 'Revocó una clave de asistente',
  'report.subscribed': 'Se apuntó al informe por correo',
  'report.unsubscribed': 'Dejó de recibir el informe por correo',
  'download.scheduled': 'Programó el envío de un informe por correo',
  'download.cancelled': 'Dejó de recibir un informe por correo',
  'view.shared': 'Compartió una vista',
  'view.unshared': 'Dejó de compartir una vista',
  'view.changed': 'Cambió una vista compartida',
  'view.deleted': 'Borró una vista compartida',
  'stock.uploaded': 'Subió las existencias',
  'stock.deleted': 'Borró una foto de existencias',
  'note.created': 'Escribió una nota en los gráficos',
  'note.changed': 'Cambió una nota de los gráficos',
  'note.deleted': 'Borró una nota de los gráficos',
  'stock.lead_time': 'Cambió cuánto tarda un proveedor',
  'connection.created': 'Conectó una tienda',
  'connection.removed': 'Desconectó una tienda',
  'connection.refetched': 'Pidió traer otra vez todos los pedidos de una tienda',
  'alert.subscribed': 'Pidió los avisos por correo',
  'alert.unsubscribed': 'Dejó de recibir los avisos por correo',
  'customer.erased': 'Borró los datos de un cliente',
  'merge.created': 'Unió dos códigos',
  'merge.undone': 'Separó dos códigos',
})

const SETTINGS: Record<string, string> = labels({
  name: 'El nombre',
  timezone: 'La zona horaria',
  week_start: 'El día en que empieza la semana',
  year_start_month: 'El mes en que empieza el año',
  analysts_can_import: 'Si los analistas pueden importar',
})

// El código de un cliente no se apunta: puede ser un dato personal (D118).
const MERGED: Record<string, string> = labels({ customer: 'De un cliente', product: 'De un producto' })

const FREQUENCIES: Record<string, string> = labels({ weekly: 'Cada semana', monthly: 'Cada mes' })

// Un informe a medida es una vista con la pantalla «report»: la API lo dice en el detalle.
const REPORT_LABELS: Record<string, string> = labels({
  'view.shared': 'Compartió un informe',
  'view.unshared': 'Dejó de compartir un informe',
  'view.changed': 'Cambió un informe compartido',
  'view.deleted': 'Borró un informe compartido',
})

export function actionLabel(entry: ActivityEntry): string {
  if (entry.detail === 'report' && entry.action in REPORT_LABELS) return REPORT_LABELS[entry.action]
  return LABELS[entry.action] ?? entry.action
}

/** Sobre qué: el nombre y, traducido, lo que haya de más. */
export function about(entry: ActivityEntry): string {
  return [entry.target, detailOf(entry)].filter(Boolean).join(' · ')
}

function detailOf({ action, detail }: ActivityEntry): string {
  if (!detail || action.startsWith('view.')) return ''
  if (action === 'company.updated') return detail.split(',').map((field) => SETTINGS[field] ?? field).join(', ')
  if (action.startsWith('member.')) return ROLE_LABELS[detail as Role] ?? detail
  if (action.startsWith('note.')) {
    const [date_from, date_to] = detail.split('/')
    return noteDates({ date_from, date_to })
  }
  if (action.startsWith('stock.')) return noteDates({ date_from: detail, date_to: detail })
  if (action.startsWith('merge.')) return MERGED[detail] ?? detail
  if (action === 'report.subscribed' || action === 'download.scheduled') return FREQUENCIES[detail] ?? detail
  if (action === 'assistant_key.created') return t('Incluye a los clientes')
  if (action === 'import.uploaded') return t('Con la clave «{key}»', { key: detail })
  return detail
}
