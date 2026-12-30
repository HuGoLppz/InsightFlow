import { describe, expect, it } from 'vitest'
import { ApiError, createApi } from './client'
import { fakeFetch, json } from '../test/fakeApi'

const BASE = 'http://api.test'

describe('createApi', () => {
  it('pide las rutas bajo la dirección base y devuelve el JSON', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [{ id: 'c1' }]) })
    const api = createApi({ baseUrl: BASE, fetch })

    await expect(api.listCompanies()).resolves.toEqual([{ id: 'c1' }])
    expect(fetch.calls[0].url.href).toBe('http://api.test/companies')
  })

  it('envía JSON en el cuerpo al crear', async () => {
    const fetch = fakeFetch({ 'POST /companies': () => json(201, { id: 'c2' }) })
    const api = createApi({ baseUrl: BASE, fetch })

    await api.createCompany({ name: 'Tienda', timezone: 'Europe/Madrid' })

    expect(fetch.calls[0].json).toEqual({ name: 'Tienda', timezone: 'Europe/Madrid' })
  })

  it('sube el archivo como formulario, con el perfil y el permiso para repetirlo', async () => {
    const fetch = fakeFetch({ 'POST /companies/c1/imports': () => json(202, { id: 'b1' }) })
    const api = createApi({ baseUrl: BASE, fetch })
    const file = new File(['a,b\n'], 'ventas.csv', { type: 'text/csv' })

    await api.uploadImport('c1', { file, profileId: 'p1', allowDuplicateFile: true })

    const form = fetch.calls[0].form!
    expect(form.get('file')).toBeInstanceOf(File)
    expect((form.get('file') as File).name).toBe('ventas.csv')
    expect(form.get('profile_id')).toBe('p1')
    expect(form.get('allow_duplicate_file')).toBe('true')
  })

  it('pasa el cursor y el nivel al pedir incidencias', async () => {
    const fetch = fakeFetch({
      'GET /companies/c1/imports/b1/issues': () => json(200, { total: 0, items: [], next_cursor: null }),
    })
    const api = createApi({ baseUrl: BASE, fetch })

    await api.listIssues('c1', 'b1', { level: 'error', cursor: 'abc', limit: 50 })

    const params = fetch.calls[0].url.searchParams
    expect(params.get('level')).toBe('error')
    expect(params.get('cursor')).toBe('abc')
    expect(params.get('limit')).toBe('50')
  })
})

describe('errores', () => {
  it('usa el mensaje de la API', async () => {
    const fetch = fakeFetch({ 'GET /companies/x': () => json(404, { detail: 'Empresa no encontrada' }) })
    const api = createApi({ baseUrl: BASE, fetch })

    const error = await api.getCompany('x').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 404, message: 'Empresa no encontrada' })
  })

  it('une los errores de validación, que la API ya da en español y como frases', async () => {
    const fetch = fakeFetch({
      'POST /companies': () => json(422, {
        detail: [
          { loc: ['body', 'timezone'], msg: 'Zona horaria desconocida: Marte.', type: 'value_error' },
          { loc: ['body', 'name'], msg: 'Nombre: no puede estar en blanco.', type: 'string_too_short' },
        ],
      }),
    })
    const api = createApi({ baseUrl: BASE, fetch })

    const error = await api.createCompany({ name: '', timezone: 'Marte' }).catch((e: unknown) => e)

    expect((error as ApiError).message).toBe(
      'Zona horaria desconocida: Marte. Nombre: no puede estar en blanco.')
  })

  it('conserva el resto del cuerpo del error, como la carga anterior de un archivo repetido', async () => {
    const fetch = fakeFetch({
      'POST /companies/c1/imports': () => json(409, { detail: 'Ya importado', previous_batch_id: 'b0' }),
    })
    const api = createApi({ baseUrl: BASE, fetch })
    const file = new File(['x'], 'v.csv')

    const error = await api.uploadImport('c1', { file, profileId: 'p1' }).catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 409, body: { previous_batch_id: 'b0' } })
  })

  it('explica que la API no responde si no hay conexión', async () => {
    const api = createApi({ baseUrl: BASE, fetch: () => Promise.reject(new TypeError('Failed to fetch')) })

    const error = await api.listCompanies().catch((e: unknown) => e)

    expect(error).toMatchObject({ status: 0 })
    expect((error as ApiError).message).toMatch(/No hemos podido conectar\. Comprueba tu conexión/)
  })

  it('explica un error del servidor sin mensaje, como el del proxy con la API apagada', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => new Response('', { status: 502 }) })
    const api = createApi({ baseUrl: BASE, fetch })

    const error = await api.listCompanies().catch((e: unknown) => e)

    expect((error as ApiError).message).toMatch(/InsightFlow no responde ahora mismo\..*\(Error 502\)/)
  })
})
