/** Datos de prueba con la forma de las respuestas de la API. */

import type {
  Batch, BatchStatus, Company, ImportSummary, Issue, Profile, ProfileSummary, ProfileTemplate,
} from '../api/types'

export const company: Company = {
  id: 'c1', name: 'Empresa de demostración', timezone: 'Europe/Madrid', role: 'owner',
}

export const otherCompany: Company = {
  id: 'c2', name: 'Tienda del barrio', timezone: 'Europe/Madrid', role: 'reader',
}

export function profileSummary(id: string, name: string): ProfileSummary {
  return { id, name, updated_at: '2026-12-16T10:00:00+00:00' }
}

export function template(key: string, name: string): ProfileTemplate {
  return { key, definition: { name, columns: { transaction_date: 'Fecha' } } } as unknown as ProfileTemplate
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
    amount_by_line_type: { sale: '10500.5', return: '-320.25' },
    lines_without_customer: 7, lines_with_forced_sign: 0, product_refs_uppercased: 2,
    cancellations_without_prior_sale: 0, possible_duplicates: 5,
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
    failure_reason: null, created_by: 'u1', created_at: '2026-12-17T10:00:00+00:00',
    confirmed_at: null, discarded_at: null, reverted_at: null, purged_at: null,
    ...overrides,
  }
}

export function issue(row: number | null, message: string, level: Issue['level'] = 'error'): Issue {
  return { level, code: 'invalid_date', message, row, field: row === null ? null : 'transaction_date' }
}
