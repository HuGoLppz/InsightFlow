import { describe, expect, it } from 'vitest'
import { formatAmount, formatBytes, formatDateTime, formatInteger } from './format'

// Intl separa el número y la moneda con un espacio duro; aquí se compara con uno normal.
const plain = (text: string) => text.replace(/\u00a0/g, ' ')

describe('formatInteger', () => {
  it('agrupa los miles con punto, también con cuatro cifras', () => {
    expect(formatInteger(1234)).toBe('1.234')
    expect(formatInteger(541909)).toBe('541.909')
    expect(formatInteger(0)).toBe('0')
  })
})

describe('formatAmount', () => {
  it('muestra dos decimales con coma y la moneda', () => {
    expect(plain(formatAmount('9787012.66', 'GBP'))).toBe('9.787.012,66 GBP')
    expect(plain(formatAmount('-12.5', 'EUR'))).toBe('-12,50 EUR')
  })

  it('redondea solo al mostrar, sin pasar por un número de coma flotante', () => {
    // 0.1 + 0.2 en coma flotante no es 0.3; el importe llega como texto exacto (D7).
    expect(plain(formatAmount('1234.5650', 'EUR'))).toBe('1.234,57 EUR')
    expect(plain(formatAmount('90071992547409.99', 'EUR'))).toBe('90.071.992.547.409,99 EUR')
  })

  it('sin moneda, solo el número', () => {
    expect(formatAmount('1000')).toBe('1.000,00')
  })
})

describe('formatDateTime', () => {
  it('muestra día/mes/año y hora en la zona horaria de la empresa', () => {
    // 08:26 UTC son las 09:26 en Madrid en invierno.
    expect(formatDateTime('2010-12-01T08:26:00+00:00', 'Europe/Madrid')).toBe('01/12/2010, 09:26')
    expect(formatDateTime('2010-12-01T08:26:00+00:00', 'Europe/London')).toBe('01/12/2010, 08:26')
  })
})

describe('formatBytes', () => {
  it('usa KB o MB con un decimal y coma', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(1536)).toBe('1,5 KB')
    expect(formatBytes(23_715_344)).toBe('22,6 MB')
  })
})
