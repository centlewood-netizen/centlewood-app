'use client';

import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import AuthGate from '../../../components/AuthGate';
import HlsPlayer, { type PlayerEvent } from '../../../components/HlsPlayer';
import { useI18n } from '../../../components/I18nProvider';
import {
  ApiError,
  createFilmPlaybackIdentity,
  getFilmBySlug,
  getFilmListStatus,
  hasAuthTokens,
  sendPlaybackHeartbeat,
  toggleFilmInList,
} from '../../../lib/api';
import type { FilmDetail, FilmPart, PlaybackIdentity } from '../../../lib/catalog-types';
import { localePath } from '../../../lib/i18n';

export default function FilmDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { locale, t } = useI18n();
  const pathname = usePathname();
  const [film, setFilm] = useState<FilmDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [watching, setWatching] = useState(false);
  const [selectedPart, setSelectedPart] = useState<FilmPart | null>(null);
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const [inList, setInList] = useState(false);
  const [listSaving, setListSaving] = useState(false);
  const [playbackError, setPlaybackError] = useState('');
  const playbackIdentity = useRef<PlaybackIdentity | null>(null);
  const playbackSequence = useRef(0);
  const lastHeartbeatAt = useRef(0);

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

  function watchFilm(part: FilmPart | null = null) {
    if (!hasAuthTokens()) {
      setAuthReturnTo(pathname);
      return;
    }
    setSelectedPart(part);
    setWatching(true);
  }

  useEffect(() => {
    playbackIdentity.current = null;
    playbackSequence.current = 0;
    lastHeartbeatAt.current = 0;
    setPlaybackError('');
    if (!watching || selectedPart || !film || !hasAuthTokens()) return;

    let active = true;
    createFilmPlaybackIdentity(film.slug)
      .then((identity) => {
        if (active) playbackIdentity.current = identity;
      })
      .catch((error: unknown) => {
        if (active) {
          setPlaybackError(error instanceof Error ? error.message : t('playbackTrackingError'));
        }
      });

    return () => {
      active = false;
      playbackIdentity.current = null;
    };
  }, [film, selectedPart, t, watching]);

  const reportPlayback = useCallback((event: PlayerEvent) => {
    if (!film || selectedPart) return;
    const identity = playbackIdentity.current;
    if (!identity) return;

    const now = Date.now();
    const elapsed = lastHeartbeatAt.current
      ? Math.min(45, Math.max(0, Math.floor((now - lastHeartbeatAt.current) / 1000)))
      : 0;
    lastHeartbeatAt.current = now;
    const delta = event.paused && event.type !== 'pause' && !event.ended
      ? 0
      : elapsed;

    sendPlaybackHeartbeat({
      ...identity,
      sequence: playbackSequence.current++,
      content_type: 'film',
      content_id: film.id,
      position_seconds: Math.floor(event.currentTime),
      duration_seconds: Math.floor(event.duration),
      delta_seconds: delta,
      ended: event.ended,
    }).catch((error: unknown) => {
      setPlaybackError(error instanceof Error ? error.message : t('playbackTrackingError'));
    });
  }, [film, selectedPart, t]);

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
                  <button className="episode-play" type="button" onClick={() => watchFilm()}>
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
            {film.parts.length > 0 && (
              <section className="film-information" aria-labelledby="film-parts-title">
                <h2 id="film-parts-title">{t('filmParts')}</h2>
                <div className="episode-list">
                  {film.parts.map((part) => (
                    <article className="episode-row" key={part.id}>
                      <div>
                        <p className="eyebrow">{t('filmPart')} {part.order}</p>
                        <h3>{part.title || `${t('filmPart')} ${part.order}`}</h3>
                        {part.description && <p>{part.description}</p>}
                      </div>
                      <button
                        className="episode-play"
                        type="button"
                        disabled={!part.has_video}
                        onClick={() => watchFilm(part)}
                      >
                        {t('watch')}
                      </button>
                    </article>
                  ))}
                </div>
              </section>
            )}
          </article>
        ) : (
          <p className="catalog-empty" role="alert">{t('backendUnavailable')}</p>
        )}
      </section>

      {watching && film && (
        <HlsPlayer
          source={selectedPart ? selectedPart.video_url || '' : film.hls_url || film.video_url || ''}
          title={selectedPart
            ? selectedPart.title || `${t('filmPart')} ${selectedPart.order}`
            : film.title}
          poster={film.thumbnail}
          onClose={() => {
            setWatching(false);
            setSelectedPart(null);
          }}
          onPlaybackEvent={selectedPart ? undefined : reportPlayback}
        />
      )}
      {playbackError && watching && (
        <p className="status" role="alert">{playbackError}</p>
      )}
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </main>
  );
}
