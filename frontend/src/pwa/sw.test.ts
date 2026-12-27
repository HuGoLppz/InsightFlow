/** El service worker (D117), ejecutado con cachés y red de mentira. */

import { beforeEach, describe, expect, it } from 'vitest'
import source from '../../public/sw.js?raw'
import { stampVersion } from './version'

const ORIGIN = 'https://tienda.test'

class FakeCache {
  entries = new Map<string, Response>()
  key(request: string | { url: string }) {
    return new URL(typeof request === 'string' ? request : request.url, ORIGIN).pathname
  }
  async addAll(paths: string[]) {
    for (const path of paths) this.entries.set(this.key(path), new Response(`de la red ${path}`))
  }
  async match(request: string | { url: string }) { return this.entries.get(this.key(request))?.clone() }
  async put(request: { url: string }, response: Response) { this.entries.set(this.key(request), response) }
}

class FakeCaches {
  all = new Map<string, FakeCache>()
  async open(name: string) {
    if (!this.all.has(name)) this.all.set(name, new FakeCache())
    return this.all.get(name)!
  }
  async keys() { return [...this.all.keys()] }
  async delete(name: string) { return this.all.delete(name) }
  paths() { return [...this.all.values()].flatMap((c) => [...c.entries.keys()]) }
}

type Listener = (event: unknown) => void

let caches: FakeCaches
let online: boolean
let asked: string[]

/** Instala y activa el service worker de una versión sobre las mismas cachés. */
async function release(version: string) {
  const listeners: Record<string, Listener> = {}
  const self = {
    location: new URL(ORIGIN), skipWaiting: async () => {}, clients: { claim: async () => {} },
    addEventListener: (type: string, listener: Listener) => { listeners[type] = listener },
  }
  const fetch = async (request: { url: string }) => {
    if (!online) throw new TypeError('sin red')
    const path = new URL(request.url, ORIGIN).pathname
    asked.push(path)
    return new Response(`de la red ${path} ${version}`, { headers: { 'Content-Type': 'text/javascript' } })
  }
  new Function('self', 'caches', 'fetch', stampVersion(source, version))(self, caches, fetch)
  for (const type of ['install', 'activate']) {
    let done: Promise<unknown> = Promise.resolve()
    listeners[type]({ waitUntil: (promise: Promise<unknown>) => { done = promise } })
    await done
  }
  /** Lo que contesta a una petición; undefined si la deja pasar a la red sin tocarla. */
  return async (path: string, mode = 'cors', method = 'GET') => {
    let answer: Promise<Response> | undefined
    listeners.fetch({
      request: { url: new URL(path, ORIGIN).href, mode, method },
      respondWith: (response: Promise<Response>) => { answer = response },
    })
    return answer && (await answer).text()
  }
}

beforeEach(() => { caches = new FakeCaches(); online = true; asked = [] })

describe('service worker', () => {
  it('no toca la API ni otros orígenes, ni lo que no sea leer', async () => {
    const ask = await release('1')

    expect(await ask('/api/companies/c1/indicators')).toBeUndefined()
    expect(await ask('https://otra.test/assets/x.js')).toBeUndefined()
    expect(await ask('/assets/x.js', 'cors', 'POST')).toBeUndefined()
  })

  it('las páginas van siempre a la red y no se guardan; sin red, «Sin conexión»', async () => {
    const ask = await release('1')

    expect(await ask('/empresas/c1/panel', 'navigate')).toContain('/empresas/c1/panel 1')
    expect(await ask('/api/companies/c1/export', 'navigate')).toContain('de la red')
    expect(caches.paths()).not.toContain('/empresas/c1/panel')
    expect(caches.paths().filter((p) => p.startsWith('/api'))).toEqual([])
    online = false
    expect(await ask('/empresas/c1/panel', 'navigate')).toContain('/offline.html')
  })

  it('guarda los archivos de la aplicación, que llevan su huella en el nombre', async () => {
    const ask = await release('1')

    await ask('/assets/index-abc.js')
    await ask('/assets/index-abc.js')

    expect(asked).toEqual(['/assets/index-abc.js'])
  })

  it('al publicar otra versión no queda nada de la anterior', async () => {
    await (await release('1'))('/assets/index-abc.js')

    await release('2')

    expect(await caches.keys()).toEqual(['insightflow-2'])
    expect(caches.paths()).not.toContain('/assets/index-abc.js')
  })
})
