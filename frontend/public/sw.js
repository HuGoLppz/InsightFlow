// Service worker de InsightFlow (D117), escrito a mano.
// Solo guarda archivos de la propia aplicación y la página «Sin conexión». Nunca respuestas
// de /api ni páginas: las cifras no se quedan en el teléfono. La versión la escribe el build.

const CACHE = 'insightflow-__VERSION__'
const OFFLINE = '/offline.html'
const PRECACHE = [OFFLINE, '/icons/icon-192.png']

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE))
    .then(() => self.skipWaiting()))
})

self.addEventListener('activate', (event) => {
  // Lo de las versiones anteriores se borra entero.
  event.waitUntil(caches.keys()
    .then((names) => Promise.all(names.filter((name) => name !== CACHE)
      .map((name) => caches.delete(name))))
    .then(() => self.clients.claim()))
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  // Las páginas, siempre de la red y sin guardarlas.
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(() => fromCache(OFFLINE)))
    return
  }
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return
  // Lo compilado lleva su huella en el nombre: si está guardado, es el mismo.
  if (url.pathname.startsWith('/assets/')) event.respondWith(asset(request))
  else if (PRECACHE.includes(url.pathname)) {
    event.respondWith(fetch(request).catch(() => fromCache(url.pathname)))
  }
})

function fromCache(request) {
  return caches.open(CACHE).then((cache) => cache.match(request))
}

async function asset(request) {
  const cache = await caches.open(CACHE)
  const saved = await cache.match(request)
  if (saved) return saved
  const response = await fetch(request)
  // Un servidor que contesta con la portada a un archivo que ya no existe no se guarda.
  const type = response.headers.get('Content-Type') ?? ''
  if (response.ok && !type.startsWith('text/html')) await cache.put(request, response.clone())
  return response
}
