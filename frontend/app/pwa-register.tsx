'use client';

import { useEffect } from 'react';

export default function PwaRegister() {
  useEffect(() => {
    if (!('serviceWorker' in navigator)) return;

    async function manageServiceWorker() {
      if (process.env.NODE_ENV === 'development') {
        const workerUrl = new URL('/sw.js', window.location.origin).href;
        const registrations = await navigator.serviceWorker.getRegistrations();
        await Promise.all(
          registrations
            .filter((registration) =>
              [registration.active, registration.installing, registration.waiting]
                .some((worker) => worker?.scriptURL === workerUrl),
            )
            .map((registration) => registration.unregister()),
        );

        const cacheNames = await window.caches.keys();
        await Promise.all(
          cacheNames
            .filter((name) => name.startsWith('centlewood-'))
            .map((name) => window.caches.delete(name)),
        );
        return;
      }

      await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    }

    void manageServiceWorker().catch((error: unknown) => {
      console.error('Échec de la gestion du service worker Centlewood.', error);
    });
  }, []);

  return null;
}
