import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  compareText, daysLeft, formatAmount, formatBytes, formatCountry, formatDate, formatDateTime, formatInteger,
  formatPercent, formatPercentChange, formatQuantity, formatScore,
} from '../format'
import { ROLE_LABELS } from '../labels'
import { fakeFetch, json } from '../test/fakeApi'
import { renderWithApi } from '../test/render'
import { AuthGate } from '../features/auth/AuthGate'
import { SessionMenu } from '../features/auth/SessionMenu'
import { followLanguage } from './document'
import {
  labels, LANGUAGE_KEY, needWords, options, preferredLanguage, setLanguage, startLanguage, t, tn, tx, useLanguage,
  type Language,
} from './index'

const spaces = (text: string) => text.replace(/[\u00a0\u202f]/g, ' ')

afterEach(async () => {
  vi.restoreAllMocks()
  await setLanguage('es')
})

describe('El idioma', () => {
  it.each([
    [['fr-CA', 'en'], null, 'fr'],
    [['de-DE', 'en-US'], null, 'en'],
    [['de-DE'], null, 'es'],
    [['en-US'], 'fr', 'fr'],
    [['en-US'], 'klingon', 'en'],
  ])('con un navegador en %j y %j elegido, es %s', (browser, chosen, expected) => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(browser)
    if (chosen) localStorage.setItem(LANGUAGE_KEY, chosen)
    expect(preferredLanguage()).toBe(expected)
  })

  it('al abrir se pone el preferido, sin darlo por elegido, y en <html>', async () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['fr'])
    document.head.innerHTML = '<meta name="description"><link rel="manifest" href="/manifest.webmanifest">'
    const stop = followLanguage()
    await startLanguage()

    expect(t('Contraseña')).toBe('Mot de passe')
    expect(localStorage.getItem(LANGUAGE_KEY)).toBeNull()
    expect(document.documentElement.lang).toBe('fr')
    expect(document.title).toContain('analyse des ventes')
    expect(document.querySelector('link')?.getAttribute('href')).toBe('/manifest.fr.webmanifest')
    await setLanguage('es')
    expect(document.documentElement.lang).toBe('es')
    expect(document.querySelector('link')?.getAttribute('href')).toBe('/manifest.webmanifest')
    stop()
  })

  it('si se eligen dos seguidos, vale el último', async () => {
    await Promise.all([setLanguage('en'), setLanguage('fr')])
    expect(t('Entrar')).toBe('Se connecter')
  })

  it('al cambiarlo se vuelve a dibujar sin perder lo escrito', async () => {
    function Page() {
      useLanguage()
      return <label>{t('Contraseña')}<input /></label>
    }
    render(<Page />)
    await userEvent.type(screen.getByLabelText('Contraseña'), 'abc')
    await setLanguage('en')
    expect(await screen.findByLabelText('Password')).toHaveValue('abc')
  })
})

describe('Los textos', () => {
  it('en español son la propia clave, sin lo que distingue dos sentidos', () => {
    expect(t('Escribe «{name}» para confirmar', { name: 'Sol {x}' })).toBe('Escribe «Sol {x}» para confirmar')
    expect(t('Ajustes@@tipo de línea')).toBe('Ajustes')
    expect(tn('queda {n} día', 'quedan {n} días', { n: 1 })).toBe('queda 1 día')
    expect(tn('queda {n} día', 'quedan {n} días', { n: 0 })).toBe('quedan 0 días')
  })

  it('lo que no tiene traducción sale en español', async () => {
    await setLanguage('en')
    expect(t('Un texto que nadie ha traducido')).toBe('Un texto que nadie ha traducido')
    expect(t('constructor')).toBe('constructor')
  })

  it.each<[Language, number, string]>([
    ['en', 0, '0 days left'], ['en', 1, '1 day left'], ['en', 1200, '1,200 days left'],
    ['fr', 0, 'il reste 0 jour'], ['fr', 1, 'il reste 1 jour'], ['fr', 2, 'il reste 2 jours'],
  ])('el plural de cada idioma: %s, %d', async (language, n, expected) => {
    await setLanguage(language)
    expect(daysLeft(n)).toBe(expected)
  })

  it('las frases con enlaces y negritas no se trocean', async () => {
    const sentence = () => tx('¿No tienes cuenta? <a>Crea la tuya</a>', { a: (text) => <a href="/x">{text}</a> })
    const { container, rerender } = render(<p>{sentence()}</p>)
    expect(container.innerHTML).toBe('<p>¿No tienes cuenta? <a href="/x">Crea la tuya</a></p>')
    await setLanguage('en')
    rerender(<p>{sentence()}</p>)
    expect(container.innerHTML).toBe('<p>No account? <a href="/x">Create yours</a></p>')
  })

  it('las tablas del módulo siguen al idioma', async () => {
    const names = labels({ a: 'Contraseña' })
    const [option] = options([{ id: 'a', label: 'Contraseña' }], 'label')
    await setLanguage('en')
    expect([names.a, option.id, option.label, ROLE_LABELS.reader]).toEqual(['Password', 'a', 'Password', 'Viewer'])
    expect(Object.entries(names)).toEqual([['a', 'Password']])
  })
})

describe('Los formatos', () => {
  const all = () => [
    formatInteger(1234), formatAmount('1234.5', 'EUR'), formatAmount('-1234.505'), formatQuantity('5318951.25'),
    formatPercent('85'), formatPercentChange('1234.56'), formatPercentChange('0.01'), formatScore(0.3344),
    formatDate('2011-12-09'), formatDateTime('2010-12-01T08:26:00Z', 'Europe/Madrid'), formatBytes(1536),
    formatCountry({ country_code: 'DE', country_label: null }),
  ].map(spaces)

  it.each<[Language, string[]]>([
    ['es', ['1.234', '1.234,50 EUR', '-1.234,51', '5.318.951,25', '85,0 %', '+1.234,6 %', '0,0 %', '0,334',
            '09/12/2011', '01/12/2010, 09:26', '1,5 KB', 'Alemania']],
    ['en', ['1,234', 'EUR 1,234.50', '-1,234.51', '5,318,951.25', '85.0%', '+1,234.6%', '0.0%', '0.334',
            '09/12/2011', '01/12/2010, 09:26', '1.5 KB', 'Germany']],
    ['fr', ['1 234', '1 234,50 EUR', '-1 234,51', '5 318 951,25', '85,0 %', '+1 234,6 %', '0,0 %', '0,334',
            '09/12/2011', '01/12/2010 09:26', '1,5 Ko', 'Allemagne']],
  ])('los de %s, con los mismos decimales', async (language, expected) => {
    await setLanguage(language)
    expect(all()).toEqual(expected)
  })

  it('ordena los textos como en cada idioma', async () => {
    expect(['ñu', 'nube', 'oca'].sort(compareText)).toEqual(['nube', 'ñu', 'oca'])
    await setLanguage('fr')
    expect(['zoo', 'été', 'eau'].sort(compareText)).toEqual(['eau', 'été', 'zoo'])
  })
})

describe('La cuenta y el navegador', () => {
  const ana = {
    id: 'u1', email: 'ana@tienda.example', display_name: 'Ana', shared: false, two_factor_available: false,
    two_factor_enabled: false, recovery_codes_left: 0, trial: null,
  }

  function open(language: Language | null, overrides = {}) {
    let user = { ...ana, language, ...overrides }
    const fetch = fakeFetch({
      'GET /auth/me': () => json(200, user),
      'GET /auth/signup': () => json(200, { open: false }),
      'POST /auth/login': () => json(200, user),
      'PUT /auth/language': ({ json: body }) => {
        user = { ...user, language: (body as { language: Language }).language }
        return new Response(null, { status: 204 })
      },
    })
    function Page() {
      useLanguage()
      return <AuthGate><SessionMenu /></AuthGate>
    }
    renderWithApi(<Page />, fetch)
    return { saved: () => fetch.calls.filter((call) => call.method === 'PUT').map((call) => call.json) }
  }

  it('manda el idioma de la cuenta', async () => {
    const { saved } = open('fr')
    expect(await screen.findByRole('button', { name: 'Se déconnecter' })).toBeVisible()
    expect(saved()).toEqual([])
  })

  it('una cuenta sin idioma se queda con el que se está viendo', async () => {
    const { saved } = open(null)
    await screen.findByRole('button', { name: 'Cerrar sesión' })
    await vi.waitFor(() => expect(saved()).toEqual([{ language: 'es' }]))
  })

  it('la cuenta compartida no guarda ninguno, y cada visitante puede cambiarlo', async () => {
    const { saved } = open(null, { shared: true })
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Idioma' }), 'English')
    expect(await screen.findByText('Shared account: view only.')).toBeVisible()
    expect(saved()).toEqual([])
  })

  it('en el menú, el elegido se guarda en la cuenta y en el navegador', async () => {
    const { saved } = open('es')
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Idioma' }), 'English')
    expect(await screen.findByRole('button', { name: 'Sign out' })).toBeVisible()
    expect(saved()).toEqual([{ language: 'en' }])
    expect(localStorage.getItem(LANGUAGE_KEY)).toBe('en')
  })

  it('si no se puede guardar, se dice y no cambia nada', async () => {
    const fetch = fakeFetch({
      'GET /auth/me': () => json(200, { ...ana, language: 'es' }),
      'PUT /auth/language': () => json(500, null),
    })
    renderWithApi(<AuthGate><SessionMenu /></AuthGate>, fetch)
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Idioma' }), 'English')
    expect(await screen.findByRole('alert')).toHaveTextContent('No se ha podido cambiar el idioma.')
    expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toBeVisible()
  })

  it('lo elegido antes de entrar se guarda en la cuenta', async () => {
    let user: object | null = null
    const fetch = fakeFetch({
      'GET /auth/me': () => (user ? json(200, user) : json(401, { detail: 'x' })),
      'GET /auth/signup': () => json(200, { open: false }),
      'POST /auth/login': () => json(200, user = { ...ana, language: 'es' }),
      'PUT /auth/language': () => new Response(null, { status: 204 }),
    })
    function Page() {
      useLanguage()
      return <AuthGate><SessionMenu /></AuthGate>
    }
    renderWithApi(<Page />, fetch)
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Idioma' }), 'Français')
    await userEvent.type(await screen.findByLabelText('E-mail'), 'ana@tienda.example')
    await userEvent.type(screen.getByLabelText('Mot de passe'), 'una-clave-larga')
    await userEvent.click(screen.getByRole('button', { name: 'Se connecter' }))

    expect(await screen.findByRole('button', { name: 'Se déconnecter' })).toBeVisible()
    const saved = fetch.calls.filter((call) => call.method === 'PUT').map((call) => call.json)
    expect(saved).toEqual([{ language: 'fr' }])
  })

  it('los textos de la aplicación llegan con ella', async () => {
    await setLanguage('en')
    expect(t('Avisos')).toBe('Avisos')
    await needWords('app')
    expect(t('Avisos')).toBe('Alerts')
  })
})
