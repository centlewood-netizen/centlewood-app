'use client';

import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { getApiErrorMessage, listTrailers } from '../../lib/api';
import type { ApiPage, Trailer } from '../../lib/catalog-types';
import TrailerGrid from '../trailer-grid';

export default function TrailersCatalog({ playId }: { playId: string | null }) {
  const { t } = useI18n();
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    listTrailers('page_size=100', { signal: controller.signal })
      .then((response: ApiPage<Trailer>) => setTrailers(response.results))
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) {
          setError(getApiErrorMessage(requestError, t('requestError'), t('networkError')));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [t]);

  if (loading) return <p className="catalog-empty" role="status">{t('loading')}</p>;
  if (error) return <p className="catalog-empty" role="alert">{error}</p>;
  return <TrailerGrid trailers={trailers} initialSelectedId={playId} />;
}
