'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import AuthGate from '../../../components/AuthGate';
import HlsPlayer from '../../../components/HlsPlayer';
import { useI18n } from '../../../components/I18nProvider';
import {
  ApiError,
  getTrend,
  getTrendListStatus,
  hasAuthTokens,
  recordTrendEpisodeView,
  toggleTrendEpisodeLike,
  toggleTrendInList,
  toggleTrendLike,
} from '../../../lib/api';
import type { TrendDetail, TrendEpisode } from '../../../lib/catalog-types';
import { localePath } from '../../../lib/i18n';

export default function TrendDetailClient({
  slug,
  episodeId = null,
  playerRoute = false,
}: {
  slug: string;
  episodeId?: string | null;
  playerRoute?: boolean;
}) {
  const { locale, t } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const [trend, setTrend] = useState<TrendDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedEpisode, setSelectedEpisode] = useState<TrendEpisode | null>(null);
  const [liked, setLiked] = useState(false);
  const [likes, setLikes] = useState(0);
  const [actionError, setActionError] = useState('');
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const [authenticated, setAuthenticated] = useState(false);
  const [authChecked, setAuthChecked] = useState(false);
  const viewedEpisodes = useRef(new Set<number>());
  const [inList, setInList] = useState(false);
  const [listSaving, setListSaving] = useState(false);

  useEffect(() => {
    const hasSession = hasAuthTokens();
    setAuthenticated(hasSession);
    setAuthChecked(true);
    if (playerRoute && !hasSession) {
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    getTrend(slug, { signal: controller.signal })
      .then((data) => {
        setTrend(data);
        setLikes(data.likes);
        setLiked(data.user_liked);
      })
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) {
          setError(requestError instanceof ApiError && requestError.status === 404
            ? t('notFound')
            : requestError instanceof Error ? requestError.message : t('requestError'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [playerRoute, slug, t]);

  useEffect(() => {
    if (!authenticated) return;
    const controller = new AbortController();
    getTrendListStatus(slug, { signal: controller.signal })
      .then(({ in_list }) => {
        if (!controller.signal.aborted) setInList(in_list);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [authenticated, slug]);

  const episodes = useMemo(
    () => trend?.seasons.flatMap((season) => season.episodes) ?? [],
    [trend],
  );

  useEffect(() => {
    if (!playerRoute || !authenticated || episodes.length === 0) return;
    setSelectedEpisode(
      episodes.find((episode) => String(episode.id) === episodeId) || episodes[0],
    );
  }, [authenticated, episodeId, episodes, playerRoute]);

  useEffect(() => {
    if (!playerRoute || !authenticated || !selectedEpisode || viewedEpisodes.current.has(selectedEpisode.id)) return;
    viewedEpisodes.current.add(selectedEpisode.id);
    recordTrendEpisodeView(selectedEpisode.id).catch((requestError: unknown) => {
      setActionError(requestError instanceof Error ? requestError.message : t('requestError'));
    });
  }, [authenticated, playerRoute, selectedEpisode, t]);

  async function toggleLike(episode?: TrendEpisode) {
    if (!hasAuthTokens()) {
      setAuthReturnTo(pathname);
      return;
    }
    setActionError('');
    try {
      const result = episode
        ? await toggleTrendEpisodeLike(episode.id)
        : await toggleTrendLike(slug);
      if (episode) {
        setTrend((current) => current && ({
          ...current,
          seasons: current.seasons.map((season) => ({
            ...season,
            episodes: season.episodes.map((item) => item.id === episode.id
              ? { ...item, likes: result.likes, user_liked: result.liked }
              : item),
          })),
        }));
      } else {
        setLiked(result.liked);
        setLikes(result.likes);
      }
    } catch (requestError: unknown) {
      setActionError(requestError instanceof ApiError && requestError.status === 401
        ? t('loginToLikeTrend')
        : requestError instanceof Error ? requestError.message : t('requestError'));
    }
  }

  async function toggleList() {
    if (!hasAuthTokens()) {
      setAuthReturnTo(pathname);
      return;
    }
    setListSaving(true);
    try {
      const result = await toggleTrendInList(slug);
      setInList(result.in_list);
    } finally {
      setListSaving(false);
    }
  }

  const closePlayer = useCallback(() => {
    if (playerRoute) router.push(localePath(`/trends/${slug}`, locale));
    else setSelectedEpisode(null);
  }, [locale, playerRoute, router, slug]);

  if (playerRoute && !authChecked) {
    return <p className="catalog-empty" role="status">{t('loading')}</p>;
  }
  if (playerRoute && !authenticated) {
    const watchPath = episodeId
      ? `/trends/${slug}/watch/${episodeId}`
      : `/trends/${slug}/watch`;
    return <AuthGate returnTo={localePath(watchPath, locale)} />;
  }
  if (loading) return <p className="catalog-empty" role="status">{t('loading')}</p>;
  if (error || !trend) return <p className="catalog-empty" role="alert">{error || t('backendUnavailable')}</p>;

  return (
    <section className="catalog-layout">
      <div className="series-hero">
        {trend.thumbnail && (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="series-poster" src={trend.thumbnail} alt={`${t('posterAlt')} ${trend.title}`} />
        )}
        <div className="series-intro">
          <p className="eyebrow">{trend.type} · {trend.category}</p>
          <h1>{trend.title}</h1>
          <p className="lede">{trend.synopsis || trend.description}</p>
          <div className="series-actions">
            {episodes[0]?.has_video && (
              <Link className="episode-play" href={localePath(`/trends/${slug}/watch/${episodes[0].id}`, locale)}>
                {t('watchSeries')}
              </Link>
            )}
            <button type="button" className="filter-chip" onClick={() => toggleLike()}>
              {liked ? t('unlikeTrend') : t('likeTrend')} · {likes}
            </button>
            <button type="button" className="filter-chip" disabled={listSaving} onClick={toggleList}>
              {inList ? t('removeFromMyList') : t('addToMyList')}
            </button>
            <Link className="filter-chip" href={localePath('/trends', locale)}>{t('backToTrends')}</Link>
          </div>
          {actionError && <p className="news-action-error" role="alert">{actionError}</p>}
        </div>
      </div>

      <section aria-labelledby="trend-episodes-title">
        <h2 id="trend-episodes-title">{t('trendEpisodes')}</h2>
        {episodes.length === 0 ? (
          <p className="catalog-empty">{t('noTrendEpisodes')}</p>
        ) : (
          <div className="episode-list">
            {episodes.map((episode) => (
              <article className="episode-row" key={episode.id}>
                <div>
                  <p className="eyebrow">{t('season')} {episode.season_number} · {t('episode')} {episode.number}</p>
                  <h3>{episode.title || `${t('episode')} ${episode.number}`}</h3>
                  <p>{episode.description}</p>
                </div>
                <div className="series-actions">
                  {episode.has_video ? (
                    <Link className="episode-play" href={localePath(`/trends/${slug}/watch/${episode.id}`, locale)}>
                      {t('play')}
                    </Link>
                  ) : (
                    <button className="episode-play" type="button" disabled>{t('videoUnavailable')}</button>
                  )}
                  <button
                    type="button"
                    className="filter-chip"
                    aria-pressed={episode.user_liked}
                    onClick={() => toggleLike(episode)}
                  >
                    {episode.user_liked ? '♥' : '♡'} {episode.likes}
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      {selectedEpisode?.video_url && (
        <HlsPlayer
          source={selectedEpisode.video_url}
          title={selectedEpisode.title || `${t('episode')} ${selectedEpisode.number}`}
          poster={selectedEpisode.thumbnail || trend.thumbnail}
          onClose={closePlayer}
        />
      )}
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </section>
  );
}
