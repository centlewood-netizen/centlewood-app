'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { getApiErrorMessage, listTrends } from '../../lib/api';
import type { Trend } from '../../lib/catalog-types';
import { localePath } from '../../lib/i18n';

const categories = [
  { value: '', label: 'all' },
  { value: 'action', label: 'action' },
  { value: 'comedie', label: 'comedy' },
  { value: 'drame', label: 'drama' },
  { value: 'science_fiction', label: 'scienceFiction' },
  { value: 'horreur', label: 'horror' },
  { value: 'romance', label: 'romance' },
  { value: 'thriller', label: 'thriller' },
] as const;

export default function TrendsCatalog({
  initialSearch,
  initialCategory,
}: {
  initialSearch: string;
  initialCategory: string;
}) {
  const { locale, t } = useI18n();
  const [trends, setTrends] = useState<Trend[]>([]);
  const [search, setSearch] = useState(initialSearch);
  const [submittedSearch, setSubmittedSearch] = useState(initialSearch);
  const [category, setCategory] = useState(initialCategory);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const query = useMemo(() => {
    const params = new URLSearchParams({ page_size: '100' });
    if (submittedSearch) params.set('q', submittedSearch);
    if (category) params.set('category', category);
    return params.toString();
  }, [category, submittedSearch]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    listTrends(query, { signal: controller.signal })
      .then((response) => setTrends(response.results))
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) {
          setError(getApiErrorMessage(requestError, t('searchError'), t('networkError')));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [query, t]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextSearch = search.trim();
    setSubmittedSearch(nextSearch);
    updateSearchParams(nextSearch, category);
  }

  function updateSearchParams(nextSearch: string, nextCategory: string) {
    const params = new URLSearchParams(window.location.search);
    if (nextSearch) params.set('q', nextSearch);
    else params.delete('q');
    if (nextCategory) params.set('category', nextCategory);
    else params.delete('category');
    const queryString = params.toString();
    window.history.replaceState(
      null,
      '',
      queryString ? `${window.location.pathname}?${queryString}` : window.location.pathname,
    );
  }

  function selectCategory(nextCategory: string) {
    setCategory(nextCategory);
    updateSearchParams(submittedSearch, nextCategory);
  }

  return (
    <section className="catalog" aria-label={t('availableTrends')}>
      <form className="catalog-search" onSubmit={submitSearch}>
        <label className="sr-only" htmlFor="trends-search">{t('search')}</label>
        <input
          id="trends-search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={t('trendsSearchPlaceholder')}
          maxLength={100}
        />
        <button className="episode-play" type="submit">{t('search')}</button>
      </form>
      <div className="series-filters" aria-label={t('filterByGenre')}>
        {categories.map((item) => (
          <button
            type="button"
            className={`filter-chip${category === item.value ? ' active' : ''}`}
            aria-pressed={category === item.value}
            key={item.value || 'all'}
            onClick={() => selectCategory(item.value)}
          >
            {t(item.label)}
          </button>
        ))}
      </div>
      <div className="catalog-heading">
        <h2>{t('availableTrends')}</h2>
        <span>{trends.length.toString().padStart(2, '0')} {t('trendsCount')}</span>
      </div>
      {loading ? (
        <p className="catalog-empty" role="status">{t('loading')}</p>
      ) : error ? (
        <p className="catalog-empty" role="alert">{error}</p>
      ) : trends.length === 0 ? (
        <p className="catalog-empty">{t(submittedSearch || category ? 'noTrendResults' : 'noTrends')}</p>
      ) : (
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
      )}
    </section>
  );
}
