import { describe, expect, it } from 'vitest'
import {
  asSentence, countryFromKey, formatAmount, formatBytes, formatCountry, formatDate, formatDateTime, formatInteger, formatMoney, formatPercent, formatPercentChange, formatPrice, formatQuantity, formatScore,
} from './format'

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

describe('formatPercentChange', () => {
  it('redondea a un decimal y siempre lleva signo (D26)', () => {
    expect(plain(formatPercentChange('12.34'))).toBe('+12,3 %')
    expect(plain(formatPercentChange('-4'))).toBe('-4,0 %')
    expect(plain(formatPercentChange('33.33333333333333333333333333'))).toBe('+33,3 %')
    expect(plain(formatPercentChange('1250'))).toBe('+1.250,0 %')
  })

  it('una variación que se redondea a cero no lleva signo', () => {
    expect(plain(formatPercentChange('0'))).toBe('0,0 %')
    expect(plain(formatPercentChange('-0.04'))).toBe('0,0 %')
  })
})

describe('formatQuantity', () => {
  it('muestra decimales solo si los hay', () => {
    expect(formatQuantity('5318951')).toBe('5.318.951')
    expect(formatQuantity('5318951.0000')).toBe('5.318.951')
    expect(formatQuantity('12.5')).toBe('12,5')
    expect(formatQuantity(19776)).toBe('19.776')
  })
})

describe('formatDate', () => {
  it('una fecha sin hora, tal cual: dd/mm/aaaa', () => {
    expect(formatDate('2011-12-09')).toBe('09/12/2011')
  })
})

describe('formatBytes', () => {
  it('usa KB o MB con un decimal y coma', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(1536)).toBe('1,5 KB')
    expect(formatBytes(23_715_344)).toBe('22,6 MB')
  })
})

describe('porcentajes y medidas de 0 a 1', () => {
  it('un porcentaje lleva siempre un decimal', () => {
    expect(formatPercent('85.0')).toBe('85,0\u00a0%')
    expect(formatPercent('100')).toBe('100,0\u00a0%')
    expect(formatPercent('6.65')).toBe('6,7\u00a0%')
  })

  it('una silueta lleva tres decimales', () => {
    expect(formatScore(0.334)).toBe('0,334')
    expect(formatScore(0.3)).toBe('0,300')
    expect(formatScore(-0.05)).toBe('-0,050')
  })
})

describe('formatMoney y formatPrice', () => {
  it('en un titular, con su símbolo y sin céntimos; el signo positivo, solo si se pide', () => {
    expect(formatMoney('248962.07', 'EUR')).toBe('248.962\u00a0€')
    expect(formatMoney('-1914.51', 'EUR')).toBe('-1915\u00a0€'.replace('1915', '1.915'))
    expect(formatMoney('31286', 'EUR', true)).toBe('+31.286\u00a0€')
    expect(formatMoney('0', 'EUR', true)).toBe('0\u00a0€')
  })

  it('un importe pequeño, con céntimos y su símbolo', () => {
    expect(formatPrice('135.9', 'EUR')).toBe('135,90\u00a0€')
  })
})

describe('asSentence', () => {
  it('empieza con mayúscula sin tocar el resto (entrada 47)', () => {
    expect(asSentence('carga no encontrada')).toBe('Carga no encontrada')
    expect(asSentence('«Narnia» no reconocido')).toBe('«Narnia» no reconocido')
    expect(asSentence('el país ES')).toBe('El país ES')
    expect(asSentence('')).toBe('')
  })
})

describe('formatCountry', () => {
  it('nombra en español los países con código ISO y deja el texto original de los demás (D36)', () => {
    expect(formatCountry({ country_code: 'IE', country_label: null })).toBe('Irlanda')
    expect(formatCountry({ country_code: 'GB', country_label: null })).toBe('Reino Unido')
    expect(formatCountry({ country_code: null, country_label: 'Channel Islands' })).toBe('Channel Islands')
    expect(formatCountry({ country_code: null, country_label: null })).toBe('Sin país')
  })

  it('un código imposible, como uno escrito a mano en la dirección, se deja tal cual', () => {
    expect(formatCountry(countryFromKey('xx1'))).toBe('xx1')
    expect(formatCountry(countryFromKey('!!'))).toBe('!!')
  })
})

describe('countryFromKey', () => {
  it('reconstruye el país de su clave de la API (D36)', () => {
    expect(formatCountry(countryFromKey('FR'))).toBe('Francia')
    expect(formatCountry(countryFromKey('label:European Community'))).toBe('European Community')
    expect(formatCountry(countryFromKey('none'))).toBe('Sin país')
  })
})
