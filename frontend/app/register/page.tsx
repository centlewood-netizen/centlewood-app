'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { apiRequest, storeAuthTokens, type AuthTokens } from '../../lib/api';
import { getCountryOptions } from '../../lib/countries';
import { localePath } from '../../lib/i18n';

export default function RegisterPage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    country_of_origin: '',
    date_of_birth: '',
    password: '',
    password_confirm: '',
    accept_terms: false,
  });
  const [step, setStep] = useState<1 | 2>(1);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showPasswordConfirm, setShowPasswordConfirm] = useState(false);
  const emailInputRef = useRef<HTMLInputElement>(null);
  const countries = useMemo(() => getCountryOptions(locale), [locale]);

  useEffect(() => {
    const prefilledEmail = window.sessionStorage.getItem('registration-email');
    if (prefilledEmail) {
      setFormData((current) => ({ ...current, email: prefilledEmail }));
      window.sessionStorage.removeItem('registration-email');
    }
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');

    if (step === 1) {
      if (!formData.email.trim()) {
        setError(t('registrationEmailRequired'));
        return;
      }
      if (!emailInputRef.current?.checkValidity()) {
        setError(t('registrationEmailInvalid'));
        return;
      }
      if (!formData.password || !formData.password_confirm) {
        setError(t('registrationPasswordRequired'));
        return;
      }
      if (formData.password.length < 8) {
        setError(t('registrationPasswordMinimum'));
        return;
      }
      if (formData.password !== formData.password_confirm) {
        setError(t('registrationPasswordMismatch'));
        return;
      }
      setStep(2);
      return;
    }

    if (!formData.username.trim()) {
      setError(t('registrationUsernameRequired'));
      return;
    }
    if (!formData.email.trim()) {
      setStep(1);
      setError(t('registrationEmailRequired'));
      return;
    }
    if (!formData.password || !formData.password_confirm) {
      setStep(1);
      setError(t('registrationPasswordRequired'));
      return;
    }
    if (formData.password !== formData.password_confirm) {
      setStep(1);
      setError(t('registrationPasswordMismatch'));
      return;
    }
    if (!formData.accept_terms) {
      setError(t('registrationTermsRequired'));
      return;
    }

    setSubmitting(true);
    try {
      const tokens = await apiRequest<AuthTokens>('auth/register/', {
        method: 'POST',
        body: JSON.stringify({
          ...formData,
          username: formData.username.trim(),
          email: formData.email.trim(),
          date_of_birth: formData.date_of_birth || null,
        }),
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

  async function continueWithGoogle() {
    if (!formData.accept_terms) {
      setError(t('acceptTermsForGoogle'));
      setStep(2);
      return;
    }

    setSubmitting(true);
    setError('');
    try {
      const requestedNext = new URLSearchParams(window.location.search).get('next');
      const fallback = localePath('/profile', locale);
      let returnTo = fallback;
      if (requestedNext) {
        const destination = new URL(requestedNext, window.location.origin);
        const localePrefix = `/${locale}/`;
        if (
          destination.origin === window.location.origin
          && destination.pathname.startsWith(localePrefix)
        ) {
          returnTo = `${destination.pathname}${destination.search}${destination.hash}`;
        }
      }

      const { csrf_token: csrfToken } = await apiRequest<{ csrf_token: string }>(
        'auth/google/start/',
      );
      const result = await apiRequest<{ url: string }>('auth/google/start/', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken },
        body: JSON.stringify({
          accept_terms: true,
          locale,
          return_to: returnTo,
        }),
      });
      if (!result.url.startsWith(`/${locale}/accounts/google/login/`)) {
        throw new Error(t('googleAuthUnavailable'));
      }
      window.location.assign(result.url);
    } catch (requestError: unknown) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : t('googleAuthUnavailable'),
      );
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
        <div className="signup-progress">
          <span className="signup-progress-label">
            {step === 1 ? t('registrationStepOne') : t('registrationStepTwo')}
          </span>
          <div
            className="signup-progress-track"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={step === 1 ? 50 : 100}
            aria-label={step === 1 ? t('registrationStepOne') : t('registrationStepTwo')}
          >
            <span
              className="signup-progress-fill"
              style={{ width: step === 1 ? '50%' : '100%' }}
            />
          </div>
        </div>
        <form className="profile-form signup-form" noValidate onSubmit={submit}>
          {step === 1 ? (
            <>
              <h2>{t('registrationCredentials')}</h2>
              <label>
                {t('emailLabel')}
                <input
                  ref={emailInputRef}
                  type="email"
                  autoComplete="email"
                  maxLength={254}
                  required
                  value={formData.email}
                  onChange={(event) => {
                    setFormData({ ...formData, email: event.target.value });
                    setError('');
                  }}
                />
              </label>
              <label>
                {t('password')}
                <span className="pin-input-row">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    minLength={8}
                    required
                    value={formData.password}
                    onChange={(event) => {
                      setFormData({ ...formData, password: event.target.value });
                      setError('');
                    }}
                  />
                  <button
                    className="filter-chip"
                    type="button"
                    aria-label={showPassword ? t('hidePassword') : t('showPassword')}
                    aria-pressed={showPassword}
                    onClick={() => setShowPassword((visible) => !visible)}
                  >
                    {showPassword ? t('hidePassword') : t('showPassword')}
                  </button>
                </span>
              </label>
              <label>
                {t('passwordConfirm')}
                <span className="pin-input-row">
                  <input
                    type={showPasswordConfirm ? 'text' : 'password'}
                    autoComplete="new-password"
                    minLength={8}
                    required
                    value={formData.password_confirm}
                    onChange={(event) => {
                      setFormData({ ...formData, password_confirm: event.target.value });
                      setError('');
                    }}
                  />
                  <button
                    className="filter-chip"
                    type="button"
                    aria-label={showPasswordConfirm ? t('hidePassword') : t('showPassword')}
                    aria-pressed={showPasswordConfirm}
                    onClick={() => setShowPasswordConfirm((visible) => !visible)}
                  >
                    {showPasswordConfirm ? t('hidePassword') : t('showPassword')}
                  </button>
                </span>
              </label>
              <button
                className="episode-play signup-primary"
                type="submit"
                disabled={submitting}
              >
                {t('registrationContinue')}
              </button>
              <div className="auth-divider"><span>{t('or')}</span></div>
              <button
                className="google-signin-button signup-google-button"
                type="button"
                disabled={submitting}
                onClick={() => void continueWithGoogle()}
              >
                <span className="google-signin-mark" aria-hidden="true">G</span>
                {t('continueWithGoogle')}
              </button>
            </>
          ) : (
            <>
              <h2>{t('profileDetails')}</h2>
              <label>
                {t('usernameLabel')}
                <input
                  autoComplete="username"
                  maxLength={150}
                  required
                  value={formData.username}
                  onChange={(event) => {
                    setFormData({ ...formData, username: event.target.value });
                    setError('');
                  }}
                />
              </label>
              <label>
                {t('countryOfOrigin')}
                <select
                  autoComplete="country"
                  value={formData.country_of_origin}
                  onChange={(event) => setFormData({
                    ...formData,
                    country_of_origin: event.target.value,
                  })}
                >
                  <option value="">{t('countrySelect')}</option>
                  {countries.map((country) => (
                    <option key={country.code} value={country.code}>{country.name}</option>
                  ))}
                </select>
              </label>
              <label>
                {t('dateOfBirth')}
                <input
                  type="date"
                  autoComplete="bday"
                  max={new Date().toISOString().slice(0, 10)}
                  value={formData.date_of_birth}
                  onChange={(event) => setFormData({
                    ...formData,
                    date_of_birth: event.target.value,
                  })}
                />
              </label>
              <label className="profile-check">
                <input
                  type="checkbox"
                  required
                  checked={formData.accept_terms}
                  onChange={(event) => {
                    setFormData({ ...formData, accept_terms: event.target.checked });
                    setError('');
                  }}
                />
                {t('termsAccept')}
              </label>
              <div className="signup-step-actions">
                <button
                  className="signup-back-button"
                  type="button"
                  disabled={submitting}
                  onClick={() => {
                    setStep(1);
                    setError('');
                  }}
                >
                  {t('registrationBack')}
                </button>
                <button
                  className="episode-play signup-primary"
                  type="submit"
                  disabled={submitting}
                >
                  {submitting ? t('loading') : t('registerSubmit')}
                </button>
              </div>
            </>
          )}
          {error && <p className="profile-feedback" role="alert">{error}</p>}
          <p><Link href={localePath('/login', locale)}>{t('signIn')}</Link></p>
        </form>
      </section>
    </main>
  );
}
