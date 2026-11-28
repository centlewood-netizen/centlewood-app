import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import { getDictionary } from '../lib/i18n';
import { getRequestLocale } from '../lib/i18n-server';
import { I18nProvider } from '../components/I18nProvider';
import Navbar from '../components/Navbar';
import SiteFooter from '../components/SiteFooter';
import AuthBoundary from '../components/AuthBoundary';
import { ToastProvider } from '../components/ToastProvider';
import './styles.css';
import PwaRegister from './pwa-register';

export const metadata: Metadata = {
  title: 'CENTLEWOOD — Films et séries',
  description: 'Films, séries et bandes-annonces en streaming sur Centlewood.',
  manifest: '/manifest.webmanifest',
};

export const viewport: Viewport = {
  themeColor: '#14231f',
  width: 'device-width',
  initialScale: 1,
};

export default async function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  const locale = await getRequestLocale();
  return (
    <html lang={locale} translate="no">
      <body>
        <I18nProvider locale={locale} messages={getDictionary(locale)}>
          <ToastProvider>
            <PwaRegister />
            <AuthBoundary>
              <div id="top" className="app-shell">
                <Navbar locale={locale} />
                <div className="app-content">{children}</div>
                <SiteFooter />
              </div>
            </AuthBoundary>
          </ToastProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
