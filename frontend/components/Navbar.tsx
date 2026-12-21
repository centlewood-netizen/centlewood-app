'use client';

import Image from 'next/image';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { apiRequest, hasAuthTokens } from '../lib/api';
import { localePath, type Locale } from '../lib/i18n';
import { useI18n } from './I18nProvider';
import LocaleSwitcher from './LocaleSwitcher';

const navigation = [
  { href: '/', label: 'homeNav' },
  { href: '/films', label: 'filmsNav' },
  { href: '/series', label: 'seriesNav' },
  { href: '/trends', label: 'trendsNav' },
  { href: '/trailers', label: 'trailersNav' },
  { href: '/actualite', label: 'newsNav' },
  { href: '/my-list', label: 'myListTitle' },
] as const;

export default function Navbar({ locale }: { locale: Locale }) {
  const { t } = useI18n();
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isSuperuser, setIsSuperuser] = useState(false);
  const [canPublish, setCanPublish] = useState(false);
  const pathname = usePathname().replace(/^\/(fr|en|sw|rn)(?=\/|$)/, '') || '/';
  const isLanding = pathname === '/';
  const router = useRouter();
  const landingRegisterHref = `${localePath('/register', locale)}?next=${encodeURIComponent(
    localePath('/films/inkuba', locale),
  )}`;

  useEffect(() => {
    const authenticated = hasAuthTokens();
    setIsAuthenticated(authenticated);
    setIsSuperuser(false);
    setCanPublish(false);

    if (!authenticated) return;

    const controller = new AbortController();
    void apiRequest<{
      is_superuser: boolean;
      is_staff: boolean;
      account_type: 'owner' | 'member';
    }>('auth/profile/', { signal: controller.signal })
      .then(({ is_superuser, is_staff, account_type }) => {
        if (!controller.signal.aborted) {
          setIsSuperuser(is_superuser);
          setCanPublish(is_staff && !is_superuser && account_type === 'owner');
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setIsSuperuser(false);
          setCanPublish(false);
        }
      });

    return () => controller.abort();
  }, [pathname]);

  function signOut() {
    router.push(localePath('/logout-confirm', locale));
  }

  return (
    <header className={`site-navbar${isLanding ? ' site-navbar-landing' : ''}`}>
      <div className="site-navbar-inner">
        <Link className="site-navbar-brand" href={localePath('/', locale)} aria-label="Centlewood">
          <Image
            className="site-navbar-logo"
            src="/images/centlewood.png"
            alt=""
            width={48}
            height={48}
          />
          <span>CENTLEWOOD</span>
        </Link>
        {isAuthenticated && !['/login', '/register', '/signup', '/logout-confirm'].includes(pathname) && (
          <nav className="site-navbar-links" aria-label="Navigation principale">
            {navigation.map((item) => {
              const href = localePath(item.href, locale);
              const active = pathname === item.href || (item.href !== '/' && pathname.startsWith(`${item.href}/`));
              return (
                <Link className={active ? 'active' : undefined} href={href} key={item.href}>
                  {t(item.label)}
                </Link>
              );
            })}
          </nav>
        )}
        <div className="site-navbar-actions">
          {isLanding && <LocaleSwitcher className="navbar-locale" />}
          <Link className="site-navbar-subscriptions" href={localePath('/subscriptions', locale)}>
            Abonnements
          </Link>
          {isAuthenticated && canPublish && (
            <Link className="site-navbar-login" href={localePath('/publication', locale)}>
              {t('publishContent')}
            </Link>
          )}
          {isAuthenticated && isSuperuser && !isLanding && (
            <Link className="site-navbar-login site-navbar-admin" href={localePath('/admin', locale)}>
              {t('admin')}
            </Link>
          )}
          {isAuthenticated ? (
            <>
              <Link href={localePath('/profile', locale)}>{t('profile')}</Link>
              <button type="button" onClick={signOut}>{t('logout')}</button>
            </>
          ) : isLanding ? (
            <>
              <Link className="site-navbar-register" href={landingRegisterHref}>
                {t('signUp')}
              </Link>
              <Link className="site-navbar-login" href={localePath('/login', locale)}>
                {t('signInLanding')}
              </Link>
            </>
          ) : (
            <>
              <Link className="site-navbar-login" href={localePath('/register', locale)}>
                {t('signUp')}
              </Link>
              <Link className="site-navbar-login" href={localePath('/login', locale)}>
                {t('signIn')}
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
