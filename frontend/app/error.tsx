'use client';

import { useEffect } from 'react';
import { useI18n } from '../components/I18nProvider';

export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const { t } = useI18n();

  useEffect(() => {
    console.error('Frontend route rendering failed.', error);
  }, [error]);

  return (
    <main className="screen">
      <section className="catalog-layout">
        <p className="eyebrow">{t('errorTitle')}</p>
        <h1>{t('requestError')}</h1>
        <p className="lede">{error.message}</p>
        <button type="button" className="episode-play" onClick={reset}>
          {t('retry')}
        </button>
      </section>
    </main>
  );
}
