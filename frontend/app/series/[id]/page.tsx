import { notFound } from 'next/navigation';
import { ApiError, getSeriesDetail } from '../../../lib/api';
import { getRequestLocale } from '../../../lib/i18n-server';
import SeriesWatchClient from './SeriesWatchClient';

export default async function SeriesDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();

  const locale = await getRequestLocale();
  try {
    const series = await getSeriesDetail(id, { cache: 'no-store' });
    return (
      <main className="screen">
        <SeriesWatchClient series={series} locale={locale} />
      </main>
    );
  } catch (error: unknown) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}
