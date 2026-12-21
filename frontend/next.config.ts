import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
  output: 'standalone',
  poweredByHeader: false,
  reactStrictMode: true,
  skipTrailingSlashRedirect: true,
  experimental: {
    proxyClientMaxBodySize: '500mb',
  },
  allowedDevOrigins: (
    process.env.NEXT_ALLOWED_DEV_ORIGINS || '192.168.1.144,192.168.88.20'
  )
    .split(',')
    .map((origin) => origin.trim())
    .filter(Boolean),
  async rewrites() {
    const backendUrl = process.env.BACKEND_API_INTERNAL_URL || 'http://127.0.0.1:8000';
    return [
      { source: '/media/:path*', destination: `${backendUrl}/media/:path*` },
      { source: '/static/:path*', destination: `${backendUrl}/static/:path*` },
    ];
  },
};

export default nextConfig;
