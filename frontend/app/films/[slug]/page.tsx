'use client';

import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import AuthGate from '../../../components/AuthGate';
import HlsPlayer from '../../../components/HlsPlayer';
import { useI18n } from '../../../components/I18nProvider';
import {
  ApiError,
  getFilmBySlug,
  getFilmListStatus,
  hasAuthTokens,
  toggleFilmInList,
} from '../../../lib/api';
import type { Film } from '../../../lib/catalog-types';
import { localePath } from '../../../lib/i18n';

export default function FilmDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { locale, t } = useI18n();
  const pathname = usePathname();
  const [film, setFilm] = useState<Film | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [watching, setWatching] = useState(false);
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const [inList, setInList] = useState(false);
  const [listSaving, setListSaving] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setNotFound(false);

    getFilmBySlug(slug, { signal: controller.signal })
      .then(setFilm)
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 404) {
          setNotFound(true);
          return;
        }
        setFilm(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [slug]);

  function watchFilm() {
    if (!hasAuthTokens()) {
      setAuthReturnTo(pathname);
      return;
    }
    setWatching(true);
  }

  useEffect(() => {
    if (!film || !hasAuthTokens()) return;
    const controller = new AbortController();
    getFilmListStatus(film.slug, { signal: controller.signal })
      .then(({ in_list }) => {
        if (!controller.signal.aborted) setInList(in_list);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [film]);

  async function toggleList() {
    if (!hasAuthTokens()) {
      setAuthReturnTo(pathname);
      return;
    }
    if (!film) return;
    setListSaving(true);
    try {
      const result = await toggleFilmInList(film.slug);
      setInList(result.in_list);
    } finally {
      setListSaving(false);
    }
  }

  return (
    <main className="screen">
      <section className="catalog-layout">
        {loading ? (
          <p className="catalog-empty" role="status">{t('loading')}</p>
        ) : notFound ? (
          <p className="catalog-empty" role="alert">{t('notFound')}</p>
        ) : film ? (
          <article
            className="film-detail"
            style={film.thumbnail
              ? { backgroundImage: `linear-gradient(90deg, #101816 8%, #101816ee 55%, #10181699), url("${film.thumbnail}")` }
              : undefined}
          >
            <Link className="watch-back" href={localePath('/films', locale)}>
              {t('backToFilms')}
            </Link>
            <div className="film-detail-hero">
              {film.thumbnail && (
                // eslint-disable-next-line @next/next/no-img-element
                <img className="series-poster" src={film.thumbnail} alt={`${t('posterAlt')} ${film.title}`} />
              )}
              <div className="film-detail-copy">
                <p className="eyebrow">{film.category || t('filmLabel')}</p>
                <h1>{film.title}</h1>
                <p className="film-meta">
                  {film.released_at ? new Date(`${film.released_at}T00:00:00`).toLocaleDateString(locale) : ''}
                  {film.rating ? ` · ⭐ ${film.rating}` : ''}
                </p>
                <p className="lede">{film.description}</p>
                {film.has_video && (
                  <button className="episode-play" type="button" onClick={watchFilm}>
                    {t('watch')}
                  </button>
                )}
                <button
                  className="filter-chip"
                  type="button"
                  disabled={listSaving}
                  onClick={toggleList}
                >
                  {inList ? t('removeFromMyList') : t('addToMyList')}
                </button>
              </div>
            </div>
            <section className="film-information">
              <h2>{t('filmInformation')}</h2>
              <dl className="profile-details">
                <div className="profile-detail">
                  <dt>{t('synopsis')}</dt>
                  <dd>{film.synopsis || film.description || t('notProvided')}</dd>
                </div>
                <div className="profile-detail">
                  <dt>{t('director')}</dt>
                  <dd>{film.director || t('notProvided')}</dd>
                </div>
                <div className="profile-detail">
                  <dt>{t('cast')}</dt>
                  <dd>{film.cast || t('notProvided')}</dd>
                </div>
              </dl>
            </section>
          </article>
        ) : (
          <p className="catalog-empty" role="alert">{t('backendUnavailable')}</p>
        )}
      </section>

      {watching && film && (
        <HlsPlayer
          source={film.hls_url || film.video_url || ''}
          title={film.title}
          poster={film.thumbnail}
          onClose={() => setWatching(false)}
        />
      )}
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </main>
  );
}
