import type { MetadataRoute } from 'next';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Centlewood Streaming',
    short_name: 'Centlewood',
    description: 'Films et séries Centlewood',
    start_url: '/',
    display: 'standalone',
    background_color: '#101816',
    theme_color: '#14231f',
    icons: [{ src: '/images/pwa-icon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'maskable' }],
  };
}
