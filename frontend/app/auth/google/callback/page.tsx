'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useI18n } from '../../../../components/I18nProvider';
import {
  apiRequest,
  getApiErrorMessage,
  storeAuthTokens,
  type AuthTokens,
} from '../../../../lib/api';
import { localePath, type Locale } from '../../../../lib/i18n';

function getReturnPath(next: string | null, locale: Locale): string {
  const fallback = localePath('/profile', locale);
  if (!next) return fallback;

  try {
    const destination = new URL(next, window.location.origin);
    if (
      destination.origin === window.location.origin
      && destination.pathname.startsWith(`/${locale}/`)
    ) {
      return `${destination.pathname}${destination.search}${destination.hash}`;
    }
  } catch {
    return fallback;
  }
  return fallback;
}

export default function GoogleAuthCallbackPage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const returnPath = getReturnPath(
      new URLSearchParams(window.location.search).get('next'),
      locale,
    );

    apiRequest<AuthTokens>('auth/google/session/')
      .then((tokens) => {
        if (!active) return;
        storeAuthTokens(tokens);
        router.replace(returnPath);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(
            requestError,
            t('googleAuthUnavailable'),
            t('networkError'),
          ));
        }
      });

    return () => {
      active = false;
    };
  }, [locale, router, t]);

  return (
    <main className="screen">
      <section className="catalog-layout profile-page">
        <div className="intro">
          <p className="eyebrow">{t('welcome')}</p>
          <h1>{error ? t('loginFailed') : t('loading')}</h1>
          {error && <p className="profile-feedback" role="alert">{error}</p>}
          {error && <p><Link href={localePath('/register', locale)}>{t('registerTitle')}</Link></p>}
        </div>
      </section>
    </main>
  );
}
