'use client';

import { useRouter } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import {
  apiRequest,
  getApiErrorMessage,
  storeAuthTokens,
  type AuthTokens,
} from '../../lib/api';
import { localePath } from '../../lib/i18n';

export default function LoginPage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const tokens = await apiRequest<AuthTokens>('auth/token/', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      storeAuthTokens(tokens);
      const returnTo = new URLSearchParams(window.location.search).get('next');
      const destination = returnTo ? new URL(returnTo, window.location.origin) : null;
      router.push(
        destination?.origin === window.location.origin
          ? `${destination.pathname}${destination.search}${destination.hash}`
          : localePath('/profile', locale),
      );
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, t('loginFailed'), t('networkError')));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="screen">
      <section className="catalog-layout profile-page">
        <div className="intro">
          <p className="eyebrow">{t('welcome')}</p>
          <h1>{t('loginTitle')}</h1>
          <p className="lede">{t('loginSubtitle')}</p>
        </div>
        <form className="profile-form" onSubmit={submit}>
          <label>
            {t('usernameOrEmail')}
            <input
              autoComplete="username"
              required
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </label>
          <div className="login-password-field">
            <div className="login-password-heading">
              <label htmlFor="login-password">{t('password')}</label>
              <a href={localePath('/accounts/password/reset/', locale)}>
                {t('forgotPassword')}
              </a>
            </div>
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <p className="profile-form-help">Les sous-comptes se connectent avec le Gmail du titulaire et le mot de passe défini pour leur profil.</p>
          <button className="episode-play" type="submit" disabled={submitting}>
            {submitting ? t('loading') : t('loginSubmit')}
          </button>
          {error && <p className="profile-feedback" role="alert">{error}</p>}
        </form>
      </section>
    </main>
  );
}
