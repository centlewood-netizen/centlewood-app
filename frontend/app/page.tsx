'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import AuthGate from '../components/AuthGate';
import { useI18n } from '../components/I18nProvider';
import { apiRequest, hasAuthTokens, listFilms, listSeries, listTrailers } from '../lib/api';
import ContinueWatching from './ContinueWatching';
import type { Film, Series, Trailer } from '../lib/catalog-types';
import { localePath } from '../lib/i18n';
import TrailerGrid from './trailer-grid';

export default function HomePage() {
  const { locale, t } = useI18n();
  const router = useRouter();
  const [films, setFilms] = useState<Film[]>([]);
  const [series, setSeries] = useState<Series[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [username, setUsername] = useState('Centlewood');
  const [email, setEmail] = useState('');
  const [authenticated, setAuthenticated] = useState(false);
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    const hasSession = hasAuthTokens();
    setAuthenticated(hasSession);
    const controller = new AbortController();
    Promise.allSettled([
      listFilms('page_size=100', { signal: controller.signal }),
      listSeries('page_size=100', { signal: controller.signal }),
      listTrailers('page_size=100', { signal: controller.signal }),
    ]).then(([filmResult, seriesResult, trailerResult]) => {
      if (controller.signal.aborted) return;

      if (filmResult.status === 'fulfilled') {
        setFilms(filmResult.value.results);
      }
      if (seriesResult.status === 'fulfilled') {
        setSeries(seriesResult.value.results);
      }
      if (trailerResult.status === 'fulfilled') {
        setTrailers(trailerResult.value.results);
      }
      setUnavailable(
        filmResult.status === 'rejected'
          || seriesResult.status === 'rejected'
          || trailerResult.status === 'rejected',
      );
      setLoading(false);
    });

    if (hasSession) {
      void apiRequest<{ username: string }>('auth/profile/', { signal: controller.signal })
        .then(({ username: profileUsername }) => {
          if (!controller.signal.aborted) setUsername(profileUsername || 'Centlewood');
        })
        .catch(() => {
          if (!controller.signal.aborted) setUsername('Centlewood');
        });
    }

    return () => controller.abort();
  }, []);

  function startRegistration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    window.sessionStorage.setItem('registration-email', email.trim());
    router.push(localePath('/register', locale));
  }

  const trendingFilms = films.filter((film) => film.is_trending).slice(0, 8);
  const newFilms = films.filter((film) => film.is_new).slice(0, 8);
  const trendingSeries = series.filter((item) => item.is_trending).slice(0, 8);
  const backdropItems = [...films, ...series, ...trailers]
    .filter((item) => item.thumbnail)
    .slice(0, 18);

  return (
    <main className="screen">
      <section
        className={`landing-hero${authenticated ? ' landing-hero-authenticated' : ' landing-hero-public'}`}
        aria-labelledby="landing-title"
      >
        <div className="landing-backdrop" aria-hidden="true">
          {backdropItems.map((item, index) => (
            <div className="landing-backdrop-card" key={`${item.title}-${index}`}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={item.thumbnail ?? ''} alt="" loading={index < 6 ? 'eager' : 'lazy'} />
            </div>
          ))}
        </div>
        <div className={`landing-panel${authenticated ? ' landing-panel-authenticated' : ' landing-panel-public'}`}>
          {authenticated ? (
            <>
              <p className="eyebrow">{t('welcome')}</p>
              <h1 id="landing-title">{t('homeTitle').replace('{username}', username)}</h1>
              <p className="lede">{t('homePitch')}</p>
              <div className="landing-actions">
                <Link className="landing-primary" href={localePath('/films', locale)}>
                  <span aria-hidden="true">▶</span>{t('exploreFilms')}
                </Link>
                <Link className="landing-secondary" href={localePath('/trends', locale)}>
                  <span aria-hidden="true">🔍</span>{t('homeDiscover')}
                </Link>
              </div>
            </>
          ) : (
            <>
              <h1 id="landing-title">{t('homeTitlePublic')}</h1>
              <p className="landing-price">{t('homePrice')}</p>
              <p className="lede">{t('homeSignupPrompt')}</p>
              <form className="landing-signup-form" onSubmit={startRegistration}>
                <input
                  type="email"
                  placeholder={t('emailPlaceholder')}
                  aria-label={t('emailPlaceholder')}
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
                <button className="landing-primary" type="submit">
                  {t('getStarted')} <span aria-hidden="true">›</span>
                </button>
              </form>
            </>
          )}
        </div>
      </section>

      <div className={`catalog-layout home-catalog${authenticated ? '' : ' public-catalog-preview'}`}>
        {authenticated && <ContinueWatching />}
        {unavailable && (
          <p className="catalog-empty" role="status">{t('backendUnavailable')}</p>
        )}
        {loading ? (
          <p className="catalog-empty" role="status">{t('loading')}</p>
        ) : authenticated ? (
          <>
            <HomeCollection
              title={t('trendingFilms')}
              emptyText={t('noTrendingFilms')}
              items={trendingFilms}
              locale={locale}
              film
              authenticated
            />
            <HomeCollection
              title={t('newReleases')}
              emptyText={t('noNewFilms')}
              items={newFilms}
              locale={locale}
              film
              authenticated
            />
            <HomeCollection
              title={t('trendingSeries')}
              emptyText={t('noTrendingSeries')}
              items={trendingSeries}
              locale={locale}
              authenticated
            />
            {trailers.length > 0 && <TrailerGrid trailers={trailers} title={t('trailersTitle')} />}
          </>
        ) : (
          <>
            <HomeCollection
              title={t('filmsAvailable')}
              emptyText={t('noFilms')}
              items={films.slice(0, 8)}
              locale={locale}
              film
              authenticated={false}
              onRequireAuth={(returnTo) => setAuthReturnTo(returnTo)}
            />
            <HomeCollection
              title={t('trendingSeries')}
              emptyText={t('noTrendingSeries')}
              items={trendingSeries}
              locale={locale}
              authenticated={false}
              onRequireAuth={(returnTo) => setAuthReturnTo(returnTo)}
            />
            {trailers.length > 0 && <TrailerGrid trailers={trailers} title={t('trailersTitle')} />}
          </>
        )}
      </div>
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </main>
  );
}

function HomeCollection({
  title,
  emptyText,
  items,
  locale,
  film = false,
  authenticated = true,
  onRequireAuth,
}: {
  title: string;
  emptyText: string;
  items: Array<Film | Series>;
  locale: Parameters<typeof localePath>[1];
  film?: boolean;
  authenticated?: boolean;
  onRequireAuth?: (returnTo: string) => void;
}) {
  const { t } = useI18n();

  return (
    <section className="home-collection" aria-label={title}>
      <div className="catalog-heading">
        <h2>{title}</h2>
        <span>{items.length.toString().padStart(2, '0')}</span>
      </div>
      {items.length === 0 ? (
        <p className="catalog-empty">{emptyText}</p>
      ) : (
        <div className="trailer-grid">
          {items.map((item) => {
            const href = film && 'slug' in item
              ? localePath(`/films/${item.slug}`, locale)
              : localePath(`/series/${item.id}`, locale);
            const cardContent = (
              <>
                <div className="trailer-art">
                  {item.thumbnail ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={item.thumbnail} alt="" loading="lazy" />
                  ) : (
                    <div className="trailer-art-fallback" aria-hidden="true">CW</div>
                  )}
                  {item.is_trending && <span className="trailer-index">{t('trending')}</span>}
                  {!authenticated && <span className="public-content-lock" aria-hidden="true">🔒</span>}
                </div>
                <div className="trailer-copy">
                  <h3>{item.title}</h3>
                  <p>{item.description}</p>
                  <span className="trailer-action">{t('watch')} <span aria-hidden="true">↗</span></span>
                </div>
              </>
            );

            return (
              <article className="trailer-card" key={`${film ? 'film' : 'series'}-${item.id}`}>
                {authenticated ? (
                  <Link className="home-content-link" href={href}>{cardContent}</Link>
                ) : (
                  <button
                    className="home-content-link public-content-link"
                    type="button"
                    aria-label={`${item.title}. ${t('authRequired')}`}
                    onClick={() => onRequireAuth?.(href)}
                  >
                    {cardContent}
                  </button>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
