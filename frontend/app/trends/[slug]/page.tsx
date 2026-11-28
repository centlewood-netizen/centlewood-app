import { notFound } from 'next/navigation';
import TrendDetailClient from './TrendDetailClient';

export default async function TrendPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  if (!slug) notFound();
  return <main className="screen"><TrendDetailClient slug={slug} /></main>;
}
