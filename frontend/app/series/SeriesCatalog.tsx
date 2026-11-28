'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { getApiErrorMessage, listSeries } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import { useI18n } from '../../components/I18nProvider';

type Genre = {
  name: string;
  label: string;
  icon: string;
};

type SeriesItem = {
  id: number;
  title: string;
  description: string;
  genres: Genre[];
  thumbnail: string | null;
  is_active: boolean;
};

type SeriesResponse = {
  results: SeriesItem[];
};

const genres = [
  { value: '', label: 'all' },
  { value: 'Action', label: 'action' },
  { value: 'Comedy', label: 'comedy' },
  { value: 'Drama', label: 'drama' },
  { value: 'Science fiction', label: 'scienceFiction' },
  { value: 'Horreur', label: 'horror' },
  { value: 'Romance', label: 'romance' },
  { value: 'Thriller', label: 'thriller' },
] as const;

const seriesTypes = [
  { value: '', label: 'allTypes' },
  { value: 'serie', label: 'series' },
  { value: 'mini_serie', label: 'miniSeries' },
  { value: 'anime', label: 'anime' },
] as const;

const genreTranslationKeys: Record<string, (typeof genres)[number]['label']> = {
  Action: 'action',
  Comedy: 'comedy',
  Drama: 'drama',
  'Science fiction': 'scienceFiction',
  Horreur: 'horror',
  Romance: 'romance',
  Thriller: 'thriller',
};

export default function SeriesCatalog({
  initialFilters,
}: {
  initialFilters: {
    genre: string;
    seriesType: string;
    category: string;
    search: string;
  };
}) {
  const { locale, t } = useI18n();
  const [genre, setGenre] = useState(initialFilters.genre);
  const [seriesType, setSeriesType] = useState(initialFilters.seriesType);
  const [category, setCategory] = useState(initialFilters.category);
  const [search, setSearch] = useState(initialFilters.search);
  const [submittedSearch, setSubmittedSearch] = useState(initialFilters.search);
  const [series, setSeries] = useState<SeriesItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const query = useMemo(() => {
    const params = new URLSearchParams({ page_size: '100' });
    if (genre) params.set('genre', genre);
    if (seriesType) params.set('type_serie', seriesType);
    if (category) params.set('category', category);
    if (submittedSearch) params.set('q', submittedSearch);
    return params.toString();
  }, [genre, seriesType, category, submittedSearch]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoadError('');

    listSeries(query, { signal: controller.signal })
      .then((response) => setSeries(response.results))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setLoadError(getApiErrorMessage(error, t('searchError'), t('networkError')));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [query, t]);

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmittedSearch(search.trim());
  }

  return (
    <section className="catalog" aria-label={t('availableSeries')}>
      <form className="catalog-search" onSubmit={submitSearch}>
        <label className="sr-only" htmlFor="series-search">{t('search')}</label>
        <input
          id="series-search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={t('searchPlaceholder')}
          maxLength={100}
        />
        <button className="episode-play" type="submit">{t('search')}</button>
      </form>
      <div className="series-filters" aria-label={t('filterByGenre')}>
        {genres.map((item) => (
          <button
            type="button"
            className={`filter-chip${genre === item.value ? ' active' : ''}`}
            aria-pressed={genre === item.value}
            key={item.value || 'all'}
            onClick={() => setGenre(item.value)}
          >
            {t(item.label)}
          </button>
        ))}
        <button
          type="button"
          className={`filter-chip${category === 'tendance' ? ' active' : ''}`}
          aria-pressed={category === 'tendance'}
          onClick={() => setCategory(category === 'tendance' ? '' : 'tendance')}
        >
          {t('trending')}
        </button>
        <button
          type="button"
          className={`filter-chip${category === 'nouveau' ? ' active' : ''}`}
          aria-pressed={category === 'nouveau'}
          onClick={() => setCategory(category === 'nouveau' ? '' : 'nouveau')}
        >
          {t('newReleases')}
        </button>
        <label className="type-filter">
          <span>{t('filterByType')}</span>
          <select value={seriesType} onChange={(event) => setSeriesType(event.target.value)}>
            {seriesTypes.map((item) => (
              <option value={item.value} key={item.value}>{t(item.label)}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="catalog-heading">
        <h2>{t('availableSeries')}</h2>
        <span>{series.length.toString().padStart(2, '0')} {t('seriesCount')}</span>
      </div>
      {loading ? (
        <p className="catalog-empty" role="status">{t('loading')}</p>
      ) : loadError ? (
        <p className="catalog-empty" role="alert">{loadError}</p>
      ) : series.length === 0 ? (
        <p className="catalog-empty">{t('noSeries')}</p>
      ) : (
        <div className="trailer-grid">
          {series.map((item) => (
            <article className="trailer-card" key={item.id}>
              <div className="trailer-art">
                {item.thumbnail ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={item.thumbnail} alt="" loading="lazy" />
                ) : (
                  <div className="trailer-art-fallback" aria-hidden="true">CW</div>
                )}
                {item.is_active && <span className="trailer-index">{t('available')}</span>}
              </div>
              <div className="trailer-copy">
                <h3>
                  <Link className="series-link" href={localePath(`/series/${item.id}`, locale)}>
                    {item.title}
                  </Link>
                </h3>
                <p>{item.description}</p>
                {item.genres.length > 0 && (
                  <p aria-label={t('genreList')}>
                    {item.genres
                      .map((itemGenre) => {
                        const translationKey = genreTranslationKeys[itemGenre.name];
                        return translationKey ? t(translationKey) : itemGenre.label;
                      })
                      .join(' · ')}
                  </p>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
