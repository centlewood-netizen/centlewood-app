'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useI18n } from '../../components/I18nProvider';
import { clearAuthTokens } from '../../lib/api';
import { localePath } from '../../lib/i18n';

export default function LogoutConfirmPage() {
  const { locale, t } = useI18n();
  const router = useRouter();

  function signOut() {
    clearAuthTokens();
    router.push(localePath('/', locale));
  }

  return (
    <main className="screen">
      <section className="catalog-layout profile-page">
        <div className="intro">
          <p className="eyebrow">{t('profileSpace')}</p>
          <h1>{t('logoutTitle')}</h1>
          <p className="lede">{t('logoutDescription')}</p>
        </div>
        <div className="profile-actions">
          <button type="button" className="episode-play" onClick={signOut}>
            {t('logoutConfirm')}
          </button>
          <Link className="filter-chip" href={localePath('/profile', locale)}>
            {t('cancel')}
          </Link>
        </div>
      </section>
    </main>
  );
}
