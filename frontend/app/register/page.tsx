'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest, storeAuthTokens, type AuthTokens } from '../../lib/api';
import { localePath } from '../../lib/i18n';

export default function RegisterPage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [form, setForm] = useState({
    username: '',
    email: '',
    password: '',
    password_confirm: '',
    accept_terms: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const prefilledEmail = window.sessionStorage.getItem('registration-email');
    if (prefilledEmail) {
      setForm((current) => ({ ...current, email: prefilledEmail }));
      window.sessionStorage.removeItem('registration-email');
    }
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const tokens = await apiRequest<AuthTokens>('auth/register/', {
        method: 'POST',
        body: JSON.stringify(form),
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
      setError(
        requestError instanceof Error
          ? requestError.message
          : t('registrationFailed'),
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="screen">
      <section className="catalog-layout profile-page">
        <div className="intro">
          <p className="eyebrow">{t('welcome')}</p>
          <h1>{t('registerTitle')}</h1>
          <p className="lede">{t('registerSubtitle')}</p>
        </div>
        <form className="profile-form" onSubmit={submit}>
          <label>
            {t('usernameLabel')}
            <input
              autoComplete="username"
              maxLength={150}
              required
              value={form.username}
              onChange={(event) => setForm({ ...form, username: event.target.value })}
            />
          </label>
          <label>
            {t('emailLabel')}
            <input
              type="email"
              autoComplete="email"
              maxLength={254}
              required
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
            />
          </label>
          <label>
            {t('password')}
            <input
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
            />
          </label>
          <label>
            {t('passwordConfirm')}
            <input
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={form.password_confirm}
              onChange={(event) => setForm({ ...form, password_confirm: event.target.value })}
            />
          </label>
          <label className="profile-check">
            <input
              type="checkbox"
              required
              checked={form.accept_terms}
              onChange={(event) => setForm({ ...form, accept_terms: event.target.checked })}
            />
            {t('termsAccept')}
          </label>
          <button className="episode-play" type="submit" disabled={submitting}>
            {submitting ? t('loading') : t('registerSubmit')}
          </button>
          {error && <p className="profile-feedback" role="alert">{error}</p>}
          <p><Link href={localePath('/login', locale)}>{t('signIn')}</Link></p>
        </form>
      </section>
    </main>
  );
}
