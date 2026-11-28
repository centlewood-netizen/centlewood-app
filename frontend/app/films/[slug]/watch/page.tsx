'use client';

import Link from 'next/link';
import { useParams, usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import AuthGate from '../../../../components/AuthGate';
import HlsPlayer from '../../../../components/HlsPlayer';
import { useI18n } from '../../../../components/I18nProvider';
import { ApiError, getFilmBySlug, hasAuthTokens } from '../../../../lib/api';
import type { Film } from '../../../../lib/catalog-types';
import { localePath } from '../../../../lib/i18n';

export default function FilmWatchPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const pathname = usePathname();
  const { locale, t } = useI18n();
  const [film, setFilm] = useState<Film | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [authRequired, setAuthRequired] = useState(false);

  useEffect(() => {
    if (!hasAuthTokens()) {
      setAuthRequired(true);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    getFilmBySlug(slug, { signal: controller.signal })
      .then(setFilm)
      .catch((requestError: unknown) => {
        if (controller.signal.aborted) return;
        if (requestError instanceof ApiError && requestError.status === 404) {
          setError(t('notFound'));
        } else {
          setError(requestError instanceof Error ? requestError.message : t('requestError'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [slug, t]);

  if (authRequired) {
    return (
      <main className="screen">
        <section className="catalog-layout">
          <AuthGate returnTo={pathname} />
        </section>
      </main>
    );
  }

  if (loading) {
    return <main className="screen"><p className="catalog-empty" role="status">{t('loading')}</p></main>;
  }
  if (error || !film) {
    return (
      <main className="screen">
        <section className="catalog-layout">
          <p className="catalog-empty" role="alert">{error || t('backendUnavailable')}</p>
          <Link className="filter-chip" href={localePath(`/films/${slug}`, locale)}>{t('backToFilms')}</Link>
        </section>
      </main>
    );
  }

  return (
    <main className="screen">
      <HlsPlayer
        source={film.hls_url || film.video_url || ''}
        title={film.title}
        poster={film.thumbnail}
        onClose={() => router.push(localePath(`/films/${slug}`, locale))}
      />
    </main>
  );
}
