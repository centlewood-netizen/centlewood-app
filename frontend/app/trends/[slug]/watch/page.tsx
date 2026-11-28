import TrendDetailClient from '../TrendDetailClient';

export default async function TrendWatchFirstPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  return (
    <main className="screen">
      <TrendDetailClient slug={slug} playerRoute />
    </main>
  );
}
