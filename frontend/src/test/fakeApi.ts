/**
 * Un `fetch` de mentira para los tests: responde según «MÉTODO /ruta» y guarda
 * cada llamada para comprobar qué se envió. Una ruta sin respuesta hace fallar
 * el test con un mensaje claro, en vez de quedarse esperando.
 */

export type Call = {
  method: string
  url: URL
  json?: unknown
  form?: FormData
}

type Handler = (call: Call) => Response | Promise<Response>

export type FakeFetch = typeof fetch & { calls: Call[] }

export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function fakeFetch(routes: Record<string, Handler>): FakeFetch {
  const calls: Call[] = []
  const fake = async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input))
    const method = (init.method ?? 'GET').toUpperCase()
    const call: Call = { method, url }
    if (init.body instanceof FormData) call.form = init.body
    else if (typeof init.body === 'string') call.json = JSON.parse(init.body)
    calls.push(call)

    const handler = routes[`${method} ${url.pathname}`]
    if (!handler) throw new Error(`fakeFetch: sin respuesta para ${method} ${url.pathname}`)
    return handler(call)
  }
  return Object.assign(fake, { calls }) as FakeFetch
}

/** Las llamadas con ese método y ruta. */
export function callsTo(fetch: FakeFetch, route: string): Call[] {
  return fetch.calls.filter((c) => `${c.method} ${c.url.pathname}` === route)
}

/** Una respuesta que no llega hasta `arrive()`: la red lenta. */
export function later() {
  let arrive = () => {}
  const arrived = new Promise<void>((resolve) => { arrive = resolve })
  return {
    wait: async (answer: () => Response) => { await arrived; return answer() },
    arrive: () => arrive(),
  }
}
