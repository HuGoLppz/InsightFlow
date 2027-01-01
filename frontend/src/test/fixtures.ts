/** Datos de prueba con la forma de las respuestas de la API. */

import { json, type Call } from './fakeApi'
import type {
  Batch, BatchStatus, Company, ImportOverview, ImportSummary, Inspection, Issue, Profile, ProfileFit, ProfileSummary,
  ProfileTemplate,
} from '../api/types'

/** Lo que puede hacer cada rol, como lo devuelve la API (D19, D45, D48). */
export const OWNER_PERMISSIONS: Company['permissions'] =
  ['delete_company', 'download_all', 'export', 'export_contacts', 'import', 'manage_assistants', 'manage_company', 'manage_members', 'manage_profiles', 'merge_codes', 'revert', 'view', 'view_activity', 'write_notes']

export const company: Company = {
  id: 'c1', name: 'Empresa de demostración', timezone: 'Europe/Madrid', week_start: 0, year_start_month: 1, role: 'owner',
  analysts_can_import: false, permissions: OWNER_PERMISSIONS, trial: null, is_example: false,
}

/** Un analista de una empresa que deja importar a sus analistas (D47, D48). */
export const importingAnalyst: Company = {
  ...company, role: 'analyst', analysts_can_import: true, permissions: ['export', 'import', 'view'],
}

export const otherCompany: Company = {
  id: 'c2', name: 'Tienda del barrio', timezone: 'Europe/Madrid', week_start: 0, year_start_month: 1, role: 'reader',
  analysts_can_import: false, permissions: ['view'], trial: null, is_example: false,
}

export function profileSummary(id: string, name: string): ProfileSummary {
  return { id, name, updated_at: '2026-12-16T10:00:00+00:00', archived_at: null, auto_confirm: false, in_use: false }
}

export function template(key: string, name: string): ProfileTemplate {
  return { key, guide: null, definition: { name, columns: { transaction_date: 'Fecha' } } } as unknown as ProfileTemplate
}

/** Un archivo CSV de dos columnas y una fila, leído sin perfiles que comprobar. */
export function inspection(overrides: Partial<Inspection> = {}): Inspection {
  return {
    format: 'csv', sheets: [],
    reading: { encoding: 'utf-8', csv_delimiter: ',', skip_rows: 0, sheet_name: null },
    columns: ['Fecha', 'Importe'], sample_rows: [['2025-01-01', '10']],
    distinct_values: { Fecha: ['2025-01-01'], Importe: ['10'] },
    rows_scanned: 1, scan_complete: true, profiles: [],
    suggestions: { transaction_date: 'Fecha', amount: 'Importe' },
    templates: [],
    column_formats: {
      Fecha: { numeric: false, decimal: null, ambiguous: false, dates: [''] },
      Importe: { numeric: true, decimal: null, ambiguous: false, dates: [] },
    },
    ...overrides,
  }
}

/** Lo que trae un archivo leído con un perfil. */
export function overview(overrides: Partial<ImportOverview> = {}): ImportOverview {
  return {
    rows_read: 761, rows_with_errors: 0, warnings: 0, sales: 747, orders: 405, net_sales: { EUR: '42991.28' },
    first_transaction: '2025-01-13T09:00:00+00:00', last_transaction: '2025-01-18T18:00:00+00:00', complete: true,
    ...overrides,
  }
}

/** Una plantilla comparada con el archivo. */
export function templateFit(key: string, missing: string[] = []): Inspection['templates'][number] {
  return {
    key, fits: missing.length === 0, missing_columns: missing, definition: template(key, key).definition,
    questions: { currency: false, tax_rate: false, decimal_separator: false, date_formats: [], statuses: [] },
  } as unknown as Inspection['templates'][number]
}

/** Si un perfil encaja con el archivo: encaja si no le falta nada ni tiene problema. */
export function fit(id: string, name: string, missing: string[] = [], problem: string | null = null): ProfileFit {
  return { id, name, fits: missing.length === 0 && problem === null, missing_columns: missing, problem }
}

export function profile(id: string, name: string): Profile {
  return {
    ...profileSummary(id, name), created_at: '2026-12-16T10:00:00+00:00',
    definition: { name, columns: {} },
  } as unknown as Profile
}

export function summary(overrides: Partial<ImportSummary> = {}): ImportSummary {
  return {
    file_name: 'ventas.csv', file_sha256: 'abc',
    rows_read: 1234, rows_imported: 1200, rows_with_errors: 30, rows_with_warnings: 15,
    rows_discarded: 4, rows_empty: 3, rows_duplicate_line_id: 1,
    line_type_counts: { sale: 1150, return: 50 },
    amount_by_currency: { EUR: { sale: '10500.5', return: '-320.25' } },
    lines_without_customer: 7, lines_without_cost: null, lines_with_forced_sign: 0, product_refs_uppercased: 2,
    cancellations_without_prior_sale: 0, possible_duplicates: 5, lines_already_imported: 0,
    currencies: ['EUR'],
    first_transaction: '2010-12-01T08:26:00+00:00', last_transaction: '2011-12-09T12:50:00+00:00',
    ...overrides,
  }
}

export function batch(status: BatchStatus, overrides: Partial<Batch> = {}): Batch {
  const processed = !['queued', 'processing'].includes(status)
  return {
    id: 'b1', status, source_filename: 'ventas.csv', source_size_bytes: 2048,
    profile_id: 'p1', summary: processed && status !== 'failed' ? summary() : null,
    failure_reason: null, created_by: 'u1', uploaded_with_key: null, auto_confirmed: false, review_reason: null,
    created_at: '2026-12-17T10:00:00+00:00',
    confirmed_at: null, discarded_at: null, reverted_at: null, purged_at: null,
    net_sales: processed && status !== 'failed' ? { GBP: '1500.50' } : {},
    ...overrides,
  }
}

export function issue(row: number | null, message: string, level: Issue['level'] = 'error'): Issue {
  return { level, code: 'invalid_date', message, row, field: row === null ? null : 'transaction_date' }
}

/** Países y regiones para el filtro por lugar (D67): España tiene regiones; Francia, no. */
const place = (extra: Record<string, unknown>) =>
  ({ country_label: null, net_sales: '10.00', share_pct: '50.0', orders: 1, customers: 1, ...extra })

function placesFor(call: Call, name: 'countries' | 'regions', items: unknown[]) {
  const p = call.url.searchParams
  return json(200, { timezone: 'Europe/Madrid', date_from: p.get('date_from'), date_to: p.get('date_to'),
                     definitions: {}, by_currency: [{ currency: 'GBP', net_sales: '20.00', [name]: items }] })
}

export const countriesFor = (call: Call) => placesFor(call, 'countries', [
  place({ key: 'ES', country_code: 'ES' }), place({ key: 'FR', country_code: 'FR' })])

export const regionsFor = (call: Call) => placesFor(call, 'regions', [
  place({ country_key: 'ES', country_code: 'ES', key: 'label:madrid', region: 'Madrid' }),
  place({ country_key: 'ES', country_code: 'ES', key: 'none', region: null }),
  place({ country_key: 'FR', country_code: 'FR', key: 'none', region: null })])
