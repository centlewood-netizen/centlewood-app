'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { listTrends } from '../../lib/api';
import type { Trend } from '../../lib/catalog-types';
import { localePath } from '../../lib/i18n';

export default function TrendsCatalog() {
  const { locale, t } = useI18n();
  const [trends, setTrends] = useState<Trend[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    listTrends('page_size=100', { signal: controller.signal })
      .then((response) => setTrends(response.results))
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) {
          setError(requestError instanceof Error ? requestError.message : t('requestError'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [t]);

  if (loading) return <p className="catalog-empty" role="status">{t('loading')}</p>;
  if (error) return <p className="catalog-empty" role="alert">{error}</p>;
  if (trends.length === 0) return <p className="catalog-empty">{t('noTrends')}</p>;

  return (
    <div className="trailer-grid">
      {trends.map((trend) => (
        <article className="trailer-card" key={trend.id}>
          <Link className="home-content-link" href={localePath(`/trends/${trend.slug}`, locale)}>
            <div className="trailer-art">
              {trend.thumbnail ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={trend.thumbnail} alt="" loading="lazy" />
              ) : <div className="trailer-art-fallback" aria-hidden="true">CW</div>}
              <span className="trailer-index">{trend.episode_count} {t('episodes')}</span>
            </div>
            <div className="trailer-copy">
              <h2>{trend.title}</h2>
              <p>{trend.description}</p>
              <span className="film-meta">{trend.category} · ♥ {trend.likes}</span>
            </div>
          </Link>
        </article>
      ))}
    </div>
  );
}
