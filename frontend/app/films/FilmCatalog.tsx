'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { getApiErrorMessage, listFilms } from '../../lib/api';
import type { Film } from '../../lib/catalog-types';
import { localePath } from '../../lib/i18n';

const categories = [
  { value: 'tous', label: 'all' },
  { value: 'tendance', label: 'trending' },
  { value: 'nouveau', label: 'newReleases' },
] as const;

export default function FilmCatalog() {
  const { locale, t } = useI18n();
  const [films, setFilms] = useState<Film[]>([]);
  const [category, setCategory] = useState<(typeof categories)[number]['value']>('tous');
  const [search, setSearch] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const query = useMemo(() => {
    const params = new URLSearchParams({ page_size: '100' });
    if (category !== 'tous') params.set('category', category);
    if (submittedSearch) params.set('q', submittedSearch);
    return params.toString();
  }, [category, submittedSearch]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoadError('');

    listFilms(query, { signal: controller.signal })
      .then((response) => setFilms(response.results))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setLoadError(getApiErrorMessage(error, t('searchError'), t('networkError')));
        }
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
    <section className="catalog" aria-label={t('filmsAvailable')}>
      <form className="catalog-search" onSubmit={submitSearch}>
        <label className="sr-only" htmlFor="film-search">{t('search')}</label>
        <input
          id="film-search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={t('searchPlaceholder')}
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
            key={item.value}
            onClick={() => setCategory(item.value)}
          >
            {t(item.label)}
          </button>
        ))}
      </div>

      <div className="catalog-heading">
        <h2>{t('filmsAvailable')}</h2>
        <span>{films.length.toString().padStart(2, '0')}</span>
      </div>
      {loading ? (
        <p className="catalog-empty" role="status">{t('loading')}</p>
      ) : loadError ? (
        <p className="catalog-empty" role="alert">{loadError}</p>
      ) : films.length === 0 ? (
        <p className="catalog-empty">{t('noFilms')}</p>
      ) : (
        <div className="trailer-grid">
          {films.map((film) => (
            <article className="trailer-card" key={film.id}>
              <Link className="home-content-link" href={localePath(`/films/${film.slug}`, locale)}>
                <div className="trailer-art">
                  {film.thumbnail ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={film.thumbnail} alt={`${t('posterAlt')} ${film.title}`} loading="lazy" />
                  ) : (
                    <div className="trailer-art-fallback" aria-hidden="true">CW</div>
                  )}
                  {film.is_trending && <span className="trailer-index">{t('trending')}</span>}
                </div>
                <div className="trailer-copy">
                  <h3>{film.title}</h3>
                  <p>{film.description}</p>
                  <span className="film-meta">{film.category} · ⭐ {film.rating || '—'}</span>
                  <span className="trailer-action">{t('watch')} <span aria-hidden="true">↗</span></span>
                </div>
              </Link>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
