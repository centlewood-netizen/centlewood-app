'use client';

import Link from 'next/link';
import { useI18n } from './I18nProvider';
import { localePath } from '../lib/i18n';

export default function AuthGate({
  returnTo,
  onClose,
}: {
  returnTo: string;
  onClose?: () => void;
}) {
  const { locale, t } = useI18n();
  const next = encodeURIComponent(returnTo);
  const loginHref = `${localePath('/login', locale)}?next=${next}`;
  const registerHref = `${localePath('/register', locale)}?next=${next}`;

  return (
    <div
      className={`auth-gate-backdrop${onClose ? ' is-modal' : ''}`}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose?.();
      }}
    >
      <section
        className="auth-gate-dialog"
        role={onClose ? 'dialog' : 'region'}
        aria-modal={onClose ? true : undefined}
        aria-labelledby="auth-gate-title"
      >
        <p className="eyebrow">{t('welcome')} · CENTLEWOOD</p>
        <h2 id="auth-gate-title">{t('authRequired')}</h2>
        <div className="auth-gate-actions">
          <Link className="landing-primary" href={registerHref}>{t('signUp')}</Link>
          <Link className="landing-secondary" href={loginHref}>{t('signIn')}</Link>
        </div>
        {onClose && (
          <button
            type="button"
            className="auth-gate-close"
            onClick={onClose}
            aria-label={t('close')}
          >
            {t('cancel')}
          </button>
        )}
      </section>
    </div>
  );
}
