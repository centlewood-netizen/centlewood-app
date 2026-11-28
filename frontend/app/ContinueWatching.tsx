'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import HlsPlayer from '../components/HlsPlayer';
import { useI18n } from '../components/I18nProvider';
import { ApiError, getContinueWatching, hasAuthTokens } from '../lib/api';
import type { ContinueWatchingItem } from '../lib/catalog-types';
import { localePath } from '../lib/i18n';
import styles from './ContinueWatching.module.css';

export default function ContinueWatching() {
  const { locale, t } = useI18n();
  const [items, setItems] = useState<ContinueWatchingItem[]>([]);
  const [selected, setSelected] = useState<ContinueWatchingItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [signInRequired, setSignInRequired] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!hasAuthTokens()) {
      setLoading(false);
      setSignInRequired(true);
      return;
    }

    const controller = new AbortController();
    getContinueWatching({ signal: controller.signal })
      .then(setItems)
      .catch((requestError: unknown) => {
        if (controller.signal.aborted) return;
        if (requestError instanceof ApiError && requestError.status === 401) {
          setSignInRequired(true);
          return;
        }
        setError(requestError instanceof Error ? requestError.message : t('requestError'));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [t]);

  if (signInRequired || (!loading && !error && items.length === 0)) return null;

  return (
    <>
      <section className={styles.section} aria-labelledby="continue-watching-title">
        <div className="catalog-heading">
          <h2 id="continue-watching-title">{t('continueWatchingTitle')}</h2>
          <span>{items.length.toString().padStart(2, '0')}</span>
        </div>
        {loading ? (
          <p className="catalog-empty" role="status">{t('loading')}</p>
        ) : error ? (
          <p className="catalog-empty" role="alert">{error}</p>
        ) : (
          <div className={styles.grid}>
            {items.map((item) => {
              const detailsPath = item.content_type === 'film' && item.film_slug
                ? localePath(`/films/${item.film_slug}`, locale)
                : item.series_id
                  ? localePath(`/series/${item.series_id}`, locale)
                  : null;

              return (
                <article className={styles.card} key={item.id}>
                  <div className={styles.art}>
                    {item.poster ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={item.poster} alt="" loading="lazy" />
                    ) : (
                      <div className={styles.fallback} aria-hidden="true">CW</div>
                    )}
                  </div>
                  <div className={styles.copy}>
                    <h3>{item.title}</h3>
                    <p>{item.description}</p>
                    <div
                      className={styles.progressTrack}
                      role="progressbar"
                      aria-label={`Progression de ${item.title}`}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={item.progress_percent}
                    >
                      <span style={{ width: `${item.progress_percent}%` }} />
                    </div>
                    <div className={styles.meta}>
                      <span>{item.progress_percent}%</span>
                      <span>
                        {Math.floor(item.position_seconds / 60)} min
                        {item.duration_seconds > 0
                          ? ` / ${Math.floor(item.duration_seconds / 60)} min`
                          : ''}
                      </span>
                    </div>
                    {item.source_url ? (
                      <button
                        className="episode-play"
                        type="button"
                        onClick={() => setSelected(item)}
                      >
                        {t('resumeWatching')}
                      </button>
                    ) : detailsPath ? (
                      <Link className="episode-play" href={detailsPath}>{t('viewContent')}</Link>
                    ) : (
                      <p className={styles.unavailable}>{t('videoUnavailable')}</p>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
      {selected?.source_url && (
        <HlsPlayer
          source={selected.hls_url || selected.source_url}
          title={selected.title}
          poster={selected.poster}
          initialPositionSeconds={selected.position_seconds}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  );
}
