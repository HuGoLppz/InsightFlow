import { afterEach, describe, expect, it, vi } from 'vitest'
import offline from '../../public/offline.html?raw'
import { LANGUAGE_KEY } from '../i18n'

const manifests = import.meta.glob<string>('../../public/*.webmanifest', { query: '?raw', import: 'default', eager: true })

/** `offline.html` no puede descargar nada: lleva sus textos dentro (D119). */
function open() {
  const page = new DOMParser().parseFromString(offline, 'text/html')
  const script = page.querySelector('script')!.textContent!
  new Function('document', 'localStorage', 'navigator', script)(page, localStorage, navigator)
  return page
}

afterEach(() => vi.restoreAllMocks())

describe('«Sin conexión»', () => {
  it.each([
    ['es', 'Sin conexión', 'Volver a intentarlo'],
    ['en', 'No connection', 'Try again'],
    ['fr', 'Pas de connexion', 'Réessayer'],
  ])('en el idioma elegido: %s', (language, title, again) => {
    localStorage.setItem(LANGUAGE_KEY, language)
    const page = open()
    expect([page.documentElement.lang, page.querySelector('h1')!.textContent, page.querySelector('a')!.textContent])
      .toEqual([language, title, again])
    expect(page.title).toBe(`${title} · InsightFlow`)
  })

  it('si no se ha elegido, en el del navegador', () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['de', 'fr-BE'])
    expect(open().documentElement.lang).toBe('fr')
  })

  it.each(['en', 'fr'])('el manifiesto en %s solo cambia los textos', (language) => {
    const read = (name: string) => JSON.parse(manifests[`../../public/${name}`])
    const { lang, description, ...rest } = read(`manifest.${language}.webmanifest`)
    const { lang: _lang, description: spanish, ...original } = read('manifest.webmanifest')
    expect(rest).toEqual(original)
    expect(lang).toBe(language)
    expect(description).not.toBe(spanish)
  })
})
