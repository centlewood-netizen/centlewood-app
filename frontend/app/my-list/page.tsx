'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { ApiError, getMyList, hasAuthTokens, removeMyListItem } from '../../lib/api';
import type { UserListItem } from '../../lib/catalog-types';
import { localePath } from '../../lib/i18n';

export default function MyListPage() {
  const { locale, t } = useI18n();
  const [items, setItems] = useState<UserListItem[]>([]);
  const [category, setCategory] = useState<'all' | 'film' | 'series' | 'trend' | 'trailer'>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [removingId, setRemovingId] = useState<number | null>(null);

  useEffect(() => {
    if (!hasAuthTokens()) {
      setError(t('profileAuthRequired'));
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    getMyList({ signal: controller.signal })
      .then(setItems)
      .catch((requestError: unknown) => {
        if (controller.signal.aborted) return;
        if (requestError instanceof ApiError && requestError.status === 401) {
          setError(t('profileAuthRequired'));
        } else {
          setError(requestError instanceof Error ? requestError.message : t('requestError'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [t]);

  async function removeItem(item: UserListItem) {
    setRemovingId(item.id);
    setError('');
    try {
      await removeMyListItem(item.id);
      setItems((current) => current.filter(({ id }) => id !== item.id));
    } catch (requestError: unknown) {
      setError(requestError instanceof Error ? requestError.message : t('requestError'));
    } finally {
      setRemovingId(null);
    }
  }

  const visibleItems = category === 'all'
    ? items
    : items.filter((item) => item.content_type === category);

  const categories: { value: 'all' | 'film' | 'series' | 'trend' | 'trailer'; label: string }[] = [
    { value: 'all', label: t('myListAll') },
    { value: 'film', label: t('filmsNav') },
    { value: 'series', label: t('seriesNav') },
    { value: 'trend', label: t('trendsNav') },
    { value: 'trailer', label: t('trailersNav') },
  ];

  return (
    <main className="screen">
      <section className="catalog-layout">
        <div className="intro">
          <p className="eyebrow">{t('profileSpace')}</p>
          <h1>{t('myListTitle')}</h1>
        </div>
        {loading ? (
          <p className="catalog-empty" role="status">{t('loading')}</p>
        ) : error ? (
          <div className="catalog-empty" role="alert">
            <p>{error}</p>
            <Link className="episode-play" href={localePath('/login', locale)}>{t('signIn')}</Link>
          </div>
        ) : items.length === 0 ? (
          <p className="catalog-empty">{t('myListEmpty')}</p>
        ) : (
          <>
            <div className="series-filters" role="tablist" aria-label={t('myListTitle')}>
              {categories.map((tab) => (
                <button
                  key={tab.value}
                  type="button"
                  role="tab"
                  aria-selected={category === tab.value}
                  className={`filter-chip${category === tab.value ? ' active' : ''}`}
                  onClick={() => setCategory(tab.value)}
                >
                  {tab.label}
                  <span className="my-list-count">
                    {tab.value === 'all'
                      ? items.length
                      : items.filter((item) => item.content_type === tab.value).length}
                  </span>
                </button>
              ))}
            </div>
            {visibleItems.length === 0 ? (
              <p className="catalog-empty">{t('myListCategoryEmpty')}</p>
            ) : (
              <div className="trailer-grid">
                {visibleItems.map((item) => {
                  const href = item.content_type === 'film' && item.slug
                    ? localePath(`/films/${item.slug}`, locale)
                    : item.content_type === 'trend' && item.slug
                      ? localePath(`/trends/${item.slug}`, locale)
                      : item.content_type === 'trailer'
                        ? localePath(`/trailers?play=${item.content_id}`, locale)
                        : localePath(`/series/${item.content_id}`, locale);
                  return (
                    <article className="trailer-card" key={item.id}>
                      <Link className="home-content-link" href={href}>
                        <div className="trailer-art">
                          {item.thumbnail ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img src={item.thumbnail} alt="" loading="lazy" />
                          ) : <div className="trailer-art-fallback" aria-hidden="true">CW</div>}
                        </div>
                        <div className="trailer-copy">
                          <h2>{item.title}</h2>
                          <p>{item.description}</p>
                        </div>
                      </Link>
                      <button
                        className="filter-chip"
                        type="button"
                        disabled={removingId === item.id}
                        onClick={() => removeItem(item)}
                      >
                        {removingId === item.id ? t('loading') : t('removeFromMyList')}
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
          </>
        )}
      </section>
    </main>
  );
}
