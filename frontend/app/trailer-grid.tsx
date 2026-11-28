'use client';

import { useEffect, useState } from 'react';
import AuthGate from '../components/AuthGate';
import HlsPlayer from './player';
import { useI18n } from '../components/I18nProvider';
import { hasAuthTokens } from '../lib/api';
import { localePath } from '../lib/i18n';

export type Trailer = {
  id: number;
  title: string;
  description: string;
  video_url: string | null;
  hls_url: string | null;
  has_video: boolean;
  thumbnail: string | null;
  published_at: string;
  is_active: boolean;
};

export default function TrailerGrid({
  trailers,
  title,
  unavailable = false,
  initialSelectedId = null,
}: {
  trailers: Trailer[];
  title?: string;
  unavailable?: boolean;
  initialSelectedId?: string | null;
}) {
  const [selected, setSelected] = useState<Trailer | null>(null);
  const [authReturnTo, setAuthReturnTo] = useState<string | null>(null);
  const { locale, t } = useI18n();
  const authenticated = hasAuthTokens();

  function playTrailer(trailer: Trailer) {
    if (!authenticated) {
      setAuthReturnTo(`${localePath('/trailers', locale)}?play=${trailer.id}`);
      return;
    }
    setSelected(trailer);
  }

  useEffect(() => {
    if (!initialSelectedId) return;
    const requestedTrailer = trailers.find(
      (trailer) => String(trailer.id) === initialSelectedId,
    );
    if (!requestedTrailer) return;
    if (!authenticated) {
      setAuthReturnTo(`${localePath('/trailers', locale)}?play=${requestedTrailer.id}`);
      return;
    }
    setSelected(requestedTrailer);
  }, [authenticated, initialSelectedId, locale, trailers]);

  return (
    <section className="catalog" aria-labelledby="trailers-heading">
      <div className="catalog-heading">
        <h2 id="trailers-heading">{title ?? t('newsVideo')}</h2>
        <span>{trailers.length.toString().padStart(2, '0')} {t('videos')}</span>
      </div>
      {trailers.length === 0 ? (
        <p className="catalog-empty" role={unavailable ? 'alert' : undefined}>
          {unavailable ? t('backendUnavailable') : t('noTrailers')}
        </p>
      ) : (
        <div className="trailer-grid">
          {trailers.map((trailer) => (
            <article className="trailer-card" key={trailer.id}>
              <div className="trailer-art">
                {trailer.thumbnail ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={trailer.thumbnail} alt="" loading="lazy" />
                ) : (
                  <div className="trailer-art-fallback" aria-hidden="true">CW</div>
                )}
                <span className="trailer-index">{String(trailer.id).padStart(2, '0')}</span>
                {!authenticated && (
                  <span className="public-content-lock" aria-hidden="true">🔒</span>
                )}
                <button
                  className="trailer-play"
                  type="button"
                  onClick={() => playTrailer(trailer)}
                  disabled={!trailer.has_video}
                  aria-label={authenticated
                    ? `${t('play')} ${trailer.title}`
                    : `${trailer.title}. ${t('authRequired')}`}
                >
                  <span aria-hidden="true">▶</span>
                </button>
              </div>
              <div className="trailer-copy">
                <h3>{trailer.title}</h3>
                <p>{trailer.description || 'Bande-annonce Centlewood'}</p>
                <button className="trailer-action" type="button" onClick={() => playTrailer(trailer)} disabled={!trailer.has_video}>
                  {t('viewTrailer')} <span aria-hidden="true">↗</span>
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      {selected && <HlsPlayer trailer={selected} onClose={() => setSelected(null)} />}
      {authReturnTo && (
        <AuthGate returnTo={authReturnTo} onClose={() => setAuthReturnTo(null)} />
      )}
    </section>
  );
}
