import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import TrailersCatalog from './TrailersCatalog';

export default async function TrailersPage({
  searchParams,
}: {
  searchParams: Promise<{ play?: string | string[] }>;
}) {
  const locale = await getRequestLocale();
  const t = getDictionary(locale);
  const { play } = await searchParams;
  const playId = typeof play === 'string' && /^\d+$/.test(play) ? play : null;

  return (
    <main className="screen">
      <section className="catalog-layout" aria-labelledby="trailers-title">
        <div className="intro">
          <p className="eyebrow">{t.discover}</p>
          <h1 id="trailers-title">{t.trailersTitle}</h1>
          <p className="lede">{t.trailersSubtitle}</p>
        </div>
        <TrailersCatalog playId={playId} />
      </section>
    </main>
  );
}
