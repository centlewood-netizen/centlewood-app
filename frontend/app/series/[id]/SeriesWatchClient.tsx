'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import AuthGate from '../../../components/AuthGate';
import HlsPlayer, { type PlayerEvent } from '../../../components/HlsPlayer';
import { useI18n } from '../../../components/I18nProvider';
import {
  ApiError,
  apiRequest,
  createSeriesPlaybackIdentity,
  getSeriesDetail,
  getSeriesListStatus,
  hasAuthTokens,
  sendPlaybackHeartbeat,
  toggleSeriesInList,
} from '../../../lib/api';
import { localePath, type Locale } from '../../../lib/i18n';
import type {
  PlaybackIdentity,
  SeriesDetail,
  SeriesEpisode,
} from '../../../lib/catalog-types';

type Comment = {
  id: number;
  content: string;
  author: string;
  created_at: string;
};

function formatDate(value: string | null, locale: Locale): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleDateString(locale, { timeZone: 'UTC' });
}

export default function SeriesWatchClient({
  series: initialSeries,
  locale,
  playerRoute = false,
  initialEpisodeId = null,
}: {
  series: SeriesDetail;
  locale: Locale;
  playerRoute?: boolean;
  initialEpisodeId?: string | null;
}) {
  const { t } = useI18n();
  const router = useRouter();
  const [series, setSeries] = useState(initialSeries);
  const episodes = useMemo(
    () => series.seasons.flatMap((season) => season.episodes),
    [series.seasons],
  );
  const [selectedEpisode, setSelectedEpisode] = useState<SeriesEpisode | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [commentText, setCommentText] = useState('');
  const [commentError, setCommentError] = useState('');
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [inList, setInList] = useState(false);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState('');
  const [playbackError, setPlaybackError] = useState('');
  const [mediaLoadError, setMediaLoadError] = useState('');
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const [authenticated, setAuthenticated] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);
  const playbackIdentity = useRef<PlaybackIdentity | null>(null);
  const playbackSequence = useRef(0);
  const lastHeartbeatAt = useRef(0);
  const nextEpisodeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    setAuthenticated(hasAuthTokens());
    setAuthChecked(true);
  }, []);

  useEffect(() => {
    setSeries(initialSeries);
    setMediaLoadError('');
    if (!authenticated) return;

    const controller = new AbortController();
    getSeriesDetail(initialSeries.id, { signal: controller.signal })
      .then(setSeries)
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setMediaLoadError(error instanceof Error ? error.message : t('requestError'));
        }
      });

    return () => controller.abort();
  }, [authenticated, initialSeries, t]);

  useEffect(() => {
    const controller = new AbortController();
    getSeriesListStatus(series.id, { signal: controller.signal })
      .then(({ in_list: saved }) => setInList(saved))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (!(error instanceof ApiError && error.status === 401)) {
          setListError(error instanceof Error ? error.message : t('listActionFailed'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setListLoading(false);
      });

    return () => controller.abort();
  }, [series.id, t]);

  useEffect(() => {
    if (!playerRoute || !authenticated) {
      setSelectedEpisode(null);
      return;
    }
    const episode = episodes.find((item) => String(item.id) === initialEpisodeId)
      || episodes[0]
      || null;
    setSelectedEpisode(episode);
  }, [authenticated, episodes, initialEpisodeId, playerRoute]);

  useEffect(() => {
    if (!selectedEpisode || !authenticated) {
      setComments([]);
      setCommentText('');
      setCommentError('');
      return;
    }

    const controller = new AbortController();
    setCommentsLoading(true);
    setCommentError('');
    apiRequest<Comment[]>(`series/episodes/${selectedEpisode.id}/comments/`, {
      signal: controller.signal,
    })
      .then(setComments)
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setCommentError(
          error instanceof Error ? error.message : t('loadCommentsError'),
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setCommentsLoading(false);
      });

    return () => controller.abort();
  }, [authenticated, selectedEpisode, t]);

  useEffect(() => {
    playbackIdentity.current = null;
    playbackSequence.current = 0;
    lastHeartbeatAt.current = 0;
    setPlaybackError('');
    if (!selectedEpisode || !authenticated) return;

    let active = true;
    createSeriesPlaybackIdentity(selectedEpisode.id)
      .then((identity) => {
        if (active) playbackIdentity.current = identity;
      })
      .catch((error: unknown) => {
        if (!active) return;
        setPlaybackError(
          error instanceof Error ? error.message : t('playbackTrackingError'),
        );
      });

    return () => {
      active = false;
      playbackIdentity.current = null;
    };
  }, [authenticated, selectedEpisode, t]);

  useEffect(() => () => {
    if (nextEpisodeTimer.current) clearTimeout(nextEpisodeTimer.current);
  }, []);

  async function submitComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedEpisode || !commentText.trim()) return;

    setSubmitting(true);
    setCommentError('');
    try {
      const comment = await apiRequest<Comment>(
        `series/episodes/${selectedEpisode.id}/comments/`,
        {
          method: 'POST',
          body: JSON.stringify({ content: commentText.trim() }),
        },
      );
      setComments((current) => [...current, comment]);
      setCommentText('');
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 401) {
        setCommentError(t('loginToComment'));
      } else {
        setCommentError(
          error instanceof Error ? error.message : t('postCommentError'),
        );
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function toggleList() {
    if (!hasAuthTokens()) {
      setAuthReturnTo(localePath(`/series/${series.id}`, locale));
      return;
    }

    setListLoading(true);
    setListError('');
    try {
      const result = await toggleSeriesInList(series.id);
      setInList(result.in_list);
    } catch (error: unknown) {
      setListError(
        error instanceof ApiError && error.status === 401
          ? t('loginToSave')
          : error instanceof Error
            ? error.message
            : t('listActionFailed'),
      );
    } finally {
      setListLoading(false);
    }
  }

  function watchEpisode(episode: SeriesEpisode) {
    const query = new URLSearchParams({ episode_id: String(episode.id) });
    const watchPath = localePath(
      `/series/${series.id}/watch?${query.toString()}`,
      locale,
    );
    if (!hasAuthTokens()) {
      setAuthReturnTo(watchPath);
      return;
    }
    router.push(watchPath);
  }

  function closePlayer() {
    if (playerRoute) {
      router.push(localePath(`/series/${series.id}`, locale));
    } else {
      setSelectedEpisode(null);
    }
  }

  const reportPlayback = useCallback((event: PlayerEvent) => {
    if (!selectedEpisode) return;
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
    const sequence = playbackSequence.current++;

    sendPlaybackHeartbeat({
      ...identity,
      sequence,
      content_type: 'series',
      content_id: selectedEpisode.id,
      position_seconds: Math.floor(event.currentTime),
      duration_seconds: Math.floor(event.duration),
      delta_seconds: delta,
      ended: event.ended,
    }).catch((error: unknown) => {
      setPlaybackError(
        error instanceof Error ? error.message : t('playbackTrackingError'),
      );
    });

    if (event.type === 'ended') {
      const episodeIndex = episodes.findIndex((episode) => episode.id === selectedEpisode.id);
      const nextEpisode = episodes[episodeIndex + 1];
      if (nextEpisode) {
        nextEpisodeTimer.current = setTimeout(() => watchEpisode(nextEpisode), 1800);
      }
    }
  }, [episodes, locale, router, selectedEpisode, series.id, t]);

  const firstEpisode = episodes[0];
  const seriesTypeLabel = series.type_serie === 'mini_serie'
    ? t('miniSeries')
    : series.type_serie === 'anime'
      ? t('anime')
      : t('series');

  if (playerRoute && !authChecked) {
    return <p className="catalog-empty" role="status">{t('loading')}</p>;
  }
  if (playerRoute && !authenticated) {
    const query = initialEpisodeId
      ? `?episode_id=${encodeURIComponent(initialEpisodeId)}`
      : '';
    return (
      <section className="catalog-layout">
        <AuthGate returnTo={localePath(`/series/${series.id}/watch${query}`, locale)} />
      </section>
    );
  }

  return (
    <section
      className="catalog-layout series-detail"
      aria-labelledby="series-title"
      style={series.banner_url ? {
        backgroundImage: `linear-gradient(90deg, #101816 8%, #101816dd 60%, #10181688), url("${series.banner_url}")`,
      } : undefined}
    >
      <div className="series-hero">
        {series.thumbnail && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            className="series-poster"
            src={series.thumbnail}
            alt={`${t('posterAlt')} ${series.title}`}
          />
        )}
        <div className="series-intro">
          <p className="eyebrow">{t('seriesDetails')} · {seriesTypeLabel}</p>
          <h1 id="series-title">{series.title}</h1>
          {series.genres.length > 0 && (
            <p className="series-genres">
              {series.genres.map((genre) => genre.label).join(' · ')}
            </p>
          )}
          <p className="lede">
            {series.description || t('synopsisUnavailable')}
          </p>
          <div className="series-actions">
            {firstEpisode?.has_video ? (
              <button
                type="button"
                className="episode-play"
                onClick={() => watchEpisode(firstEpisode)}
              >
                {t('watchSeries')}
              </button>
            ) : (
              <button type="button" className="episode-play" disabled>
                {t('noEpisodesYet')}
              </button>
            )}
            <button
              type="button"
              className="filter-chip"
              onClick={toggleList}
              disabled={listLoading}
              aria-pressed={inList}
            >
              {inList ? t('removeFromMyList') : t('addToMyList')}
            </button>
            <Link className="filter-chip" href={localePath('/series', locale)}>
              {t('backToSeries')}
            </Link>
          </div>
          {listError && <p className="news-action-error" role="alert">{listError}</p>}
        </div>
      </div>

      <div className="series-info-grid">
        <section className="series-details" aria-labelledby="series-information">
          <h2 id="series-information">{t('seriesInformation')}</h2>
          <p className="lede">{series.description || t('synopsisUnavailable')}</p>
          <h3>{t('seriesGenres')}</h3>
          <div className="detail-list">
            {series.genres.length > 0 ? series.genres.map((genre) => (
              <span className="detail-tag" key={genre.name}>{genre.label}</span>
            )) : <span className="detail-tag">{t('noGenres')}</span>}
          </div>
        </section>
        <section className="series-stats" aria-label={t('seriesStats')}>
          <p><strong>{series.seasons.length}</strong> {t('seasonsCount')}</p>
          <p><strong>{episodes.length}</strong> {t('episodes').toLowerCase()}</p>
        </section>
      </div>
      {mediaLoadError && <p className="catalog-empty" role="alert">{mediaLoadError}</p>}

      <section className="catalog" aria-label={t('episodes')}>
        <div className="catalog-heading">
          <h2>{t('seasonsAndEpisodes')}</h2>
        </div>
        {series.seasons.length === 0 ? (
          <p className="catalog-empty">{t('noSeasons')}</p>
        ) : (
          series.seasons.map((season) => (
            <section className="season-section" key={season.id}>
              <div className="catalog-heading">
                <h3>{season.titre || `${t('season')} ${season.number}`}</h3>
                <span>
                  {season.episodes.length.toString().padStart(2, '0')} {t('episodes')}
                  {formatDate(season.release_date, locale)
                    ? ` · ${formatDate(season.release_date, locale)}`
                    : ''}
                </span>
              </div>
              {season.description && <p className="lede">{season.description}</p>}
              {season.episodes.length === 0 ? (
                <p className="catalog-empty">{t('noEpisodesInSeason')}</p>
              ) : (
                <div className="episode-list">
                  {season.episodes.map((episode) => (
                    <article className="episode-row" key={episode.id}>
                      <div className="episode-copy">
                        <p className="eyebrow">
                          {t('episode')} {String(episode.number).padStart(2, '0')}
                          {episode.duree ? ` · ${episode.duree} ${t('minutes')}` : ''}
                          {formatDate(episode.added_at, locale)
                            ? ` · ${formatDate(episode.added_at, locale)}`
                            : ''}
                        </p>
                        <h3>{episode.title}</h3>
                        {episode.description && <p>{episode.description}</p>}
                      </div>
                      <button
                        type="button"
                        className="episode-play"
                        onClick={() => watchEpisode(episode)}
                        disabled={!episode.has_video}
                      >
                        {t('play')}
                      </button>
                    </article>
                  ))}
                </div>
              )}
            </section>
          ))
        )}
      </section>

      {series.similar_series.length > 0 && (
        <section className="catalog similar-series" aria-label={t('similarSeries')}>
          <div className="catalog-heading">
            <h2>{t('similarSeries')}</h2>
          </div>
          <div className="trailer-grid">
            {series.similar_series.map((item) => (
              <article className="trailer-card" key={item.id}>
                <Link
                  className="series-link"
                  href={localePath(`/series/${item.id}`, locale)}
                >
                  <div className="trailer-art">
                    {item.thumbnail ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={item.thumbnail} alt="" loading="lazy" />
                    ) : (
                      <div className="trailer-art-fallback" aria-hidden="true">CW</div>
                    )}
                  </div>
                  <div className="trailer-copy">
                    <h3>{item.title}</h3>
                    <p>{item.genres.map((genre) => genre.label).join(' · ')}</p>
                  </div>
                </Link>
              </article>
            ))}
          </div>
        </section>
      )}

      {playerRoute && selectedEpisode && (
        <div className="watch-overlay">
          <div className="watch-content">
            <button type="button" className="watch-back" onClick={closePlayer}>
              {t('backToEpisodes')}
            </button>
            {selectedEpisode.hls_url || selectedEpisode.video_url ? (
              <HlsPlayer
                source={selectedEpisode.hls_url || selectedEpisode.video_url || ''}
                title={selectedEpisode.title}
                poster={series.thumbnail}
                onClose={closePlayer}
                onPlaybackEvent={reportPlayback}
              />
            ) : (
              <p className="catalog-empty">{t('noVideo')}</p>
            )}
            {playbackError && <p className="status" role="alert">{playbackError}</p>}
            <section className="comments-panel" aria-labelledby="comments-title">
              <div className="catalog-heading">
                <h2 id="comments-title">{t('comments')}</h2>
                <span>{comments.length.toString().padStart(2, '0')} {t('reviews')}</span>
              </div>
              {commentsLoading ? (
                <p className="status" role="status">{t('loadingComments')}</p>
              ) : comments.length === 0 ? (
                <p className="catalog-empty">{t('noComments')}</p>
              ) : (
                <ul className="comment-list">
                  {comments.map((comment) => (
                    <li className="comment-item" key={comment.id}>
                      <strong>{comment.author}</strong>
                      <time dateTime={comment.created_at}>
                        {new Date(comment.created_at).toLocaleDateString(locale, {
                          timeZone: 'UTC',
                        })}
                      </time>
                      <p>{comment.content}</p>
                    </li>
                  ))}
                </ul>
              )}
              <form className="comment-form" onSubmit={submitComment}>
                <label htmlFor="episode-comment">{t('yourComment')}</label>
                <textarea
                  id="episode-comment"
                  value={commentText}
                  onChange={(event) => setCommentText(event.target.value)}
                  placeholder={t('addComment')}
                  maxLength={2000}
                  required
                  rows={3}
                />
                <button type="submit" className="episode-play" disabled={submitting}>
                  {submitting ? t('publishing') : t('publish')}
                </button>
                {commentError && <p className="status" role="alert">{commentError}</p>}
              </form>
            </section>
          </div>
        </div>
      )}
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </section>
  );
}
