import { notFound } from 'next/navigation';
import TrendDetailClient from '../../TrendDetailClient';

export default async function TrendWatchPage({
  params,
}: {
  params: Promise<{ slug: string; episodeId: string }>;
}) {
  const { slug, episodeId } = await params;
  if (!/^\d+$/.test(episodeId)) notFound();
  return (
    <main className="screen">
      <TrendDetailClient slug={slug} episodeId={episodeId} playerRoute />
    </main>
  );
}
