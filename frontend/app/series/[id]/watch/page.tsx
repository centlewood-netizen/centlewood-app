import { notFound } from 'next/navigation';
import { ApiError, getSeriesDetail } from '../../../../lib/api';
import { getRequestLocale } from '../../../../lib/i18n-server';
import SeriesWatchClient from '../SeriesWatchClient';

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function firstParam(value: string | string[] | undefined): string | null {
  const first = Array.isArray(value) ? value[0] : value;
  return first && /^\d+$/.test(first) ? first : null;
}

export default async function SeriesPlayerPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();

  const [locale, query] = await Promise.all([getRequestLocale(), searchParams]);
  try {
    const series = await getSeriesDetail(id, { cache: 'no-store' });
    return (
      <main className="screen">
        <SeriesWatchClient
          series={series}
          locale={locale}
          playerRoute
          initialEpisodeId={firstParam(query.episode_id)}
        />
      </main>
    );
  } catch (error: unknown) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}
