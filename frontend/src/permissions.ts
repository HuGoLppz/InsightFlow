/**
 * Qué puede hacer el usuario en una empresa, solo para no enseñar botones que la API
 * rechazaría (T29).
 *
 * Lo dice la propia API con cada empresa (`company.permissions`): sale del rol y de
 * los ajustes de la empresa, como que los analistas importen (D47, D48). Así esta
 * tabla no se repite aquí. La API sigue decidiendo en cada petición.
 */

import type { Company } from './api/types'

export type Permission = Company['permissions'][number]

function has(company: Company, permission: Permission): boolean {
  return company.permissions.includes(permission)
}

/** Si acabó su periodo de prueba (D94): lo que falta no es por el rol. */
export function trialEnded(company: Company): boolean {
  return company.trial?.days_left === 0
}

/** Descargar las tablas en Excel o CSV: todos menos los lectores (D72). */
export function canExport(company: Company): boolean {
  return has(company, 'export')
}

/** Ver quién hizo qué: propietario y administradores (D116). */
export function canViewActivity(company: Company): boolean {
  return has(company, 'view_activity')
}

/** Unir clientes o productos repetidos: propietario y administradores (D118). */
export function canMergeCodes(company: Company): boolean {
  return has(company, 'merge_codes')
}

/** Escribir notas en los gráficos: propietario, administradores y analistas (D104). */
export function canWriteNotes(company: Company): boolean {
  return has(company, 'write_notes')
}

/** Descargar los correos de los clientes: propietario y administradores (D107). */
export function canExportContacts(company: Company): boolean {
  return has(company, 'export_contacts')
}

/** Importar archivos, y confirmar o descartar cargas. */
export function canImport(company: Company): boolean {
  return has(company, 'import')
}

/** Revertir una carga confirmada (D48). */
export function canRevert(company: Company): boolean {
  return has(company, 'revert')
}

/** Crear y corregir perfiles de importación (D48). */
export function canManageProfiles(company: Company): boolean {
  return has(company, 'manage_profiles')
}

/** Cambiar el nombre y la zona horaria de la empresa (D19, D53). */
export function canManageCompany(company: Company): boolean {
  return has(company, 'manage_company')
}

/** Las claves para preguntar desde un asistente de IA: solo el propietario (D109). */
export function canManageAssistants(company: Company): boolean {
  return has(company, 'manage_assistants')
}

/** Llevarse todos los datos en un ZIP (D96). */
export function canDownloadData(company: Company): boolean {
  return has(company, 'download_all')
}

/** Borrar la empresa entera (D61). */
export function canDeleteCompany(company: Company): boolean {
  return has(company, 'delete_company')
}

/** Ver los miembros, invitar, cambiar roles, quitar a alguien (D45) y el ajuste de D49. */
export function canManageMembers(company: Company): boolean {
  return has(company, 'manage_members')
}
