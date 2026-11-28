const CACHE_PREFIX = 'centlewood-';
const CACHE_NAME = `${CACHE_PREFIX}shell-v2`;
const PRECACHE_URLS = [
  '/offline.html',
  '/manifest.webmanifest',
  '/images/centlewood.png',
  '/images/pwa-icon.svg',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
          .map((key) => caches.delete(key)),
      ))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (
    request.method !== 'GET'
    || url.origin !== self.location.origin
    || url.pathname.startsWith('/api/')
    || url.pathname.startsWith('/media/')
    || request.destination === 'video'
    || /\.(m3u8|ts|m4s|mp4)(?:$|\?)/i.test(url.pathname + url.search)
  ) {
    return;
  }

  if (
    url.pathname.startsWith('/_next/static/')
    && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
  ) {
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const cachedOfflinePage = await caches.match('/offline.html');
        return cachedOfflinePage || Response.error();
      }),
    );
    return;
  }

  if (
    url.pathname.startsWith('/_next/static/')
    || url.pathname.startsWith('/images/')
    || url.pathname.startsWith('/css/')
    || url.pathname.startsWith('/js/')
    || url.pathname === '/manifest.webmanifest'
  ) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;

        return fetch(request).then((response) => {
          if (response.ok) {
            const responseToCache = response.clone();
            event.waitUntil(
              caches.open(CACHE_NAME).then((cache) => cache.put(request, responseToCache)),
            );
          }
          return response;
        });
      }),
    );
  }
});
