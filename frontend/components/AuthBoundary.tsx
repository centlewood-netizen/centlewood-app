'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState, type ReactNode } from 'react';
import { useI18n } from './I18nProvider';
import { hasAuthTokens } from '../lib/api';
import { localePath } from '../lib/i18n';

const publicPaths = new Set([
  '/',
  '/login',
  '/register',
  '/signup',
  '/logout-confirm',
]);

export default function AuthBoundary({ children }: { children: ReactNode }) {
  const pathname = usePathname() || '/';
  const router = useRouter();
  const { locale, t } = useI18n();
  const [checkedPath, setCheckedPath] = useState<string | null>(null);
  const [authenticated, setAuthenticated] = useState(false);
  const pathWithoutLocale = pathname.replace(/^\/(fr|en|sw|rn)(?=\/|$)/, '') || '/';
  const isPublicRoute = publicPaths.has(pathWithoutLocale)
    || pathWithoutLocale.startsWith('/pages/');

  useEffect(() => {
    if (isPublicRoute) {
      setCheckedPath(pathname);
      return;
    }

    const hasSession = hasAuthTokens();
    setAuthenticated(hasSession);
    setCheckedPath(pathname);
    if (!hasSession) {
      const returnTo = `${pathname}${window.location.search}${window.location.hash}`;
      router.replace(`${localePath('/login', locale)}?next=${encodeURIComponent(returnTo)}`);
    }
  }, [isPublicRoute, locale, pathname, router]);

  if (!isPublicRoute && (checkedPath !== pathname || !authenticated)) {
    return (
      <main className="screen">
        <p className="catalog-empty" role="status">{t('loading')}</p>
      </main>
    );
  }

  return children;
}
