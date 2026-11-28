import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import NewsFeed from './NewsFeed';

export default async function ActualitePage() {
  const locale = await getRequestLocale();
  const t = getDictionary(locale);

  return (
    <main className="screen">
      <section className="catalog-layout" aria-labelledby="news-title">
        <div className="intro">
          <p className="eyebrow">{t.welcome}</p>
          <h1 id="news-title">Actualité</h1>
          <p className="lede">Les dernières publications de la communauté Centlewood.</p>
        </div>
        <NewsFeed />
      </section>
    </main>
  );
}
