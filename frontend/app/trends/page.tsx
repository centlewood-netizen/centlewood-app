import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import TrendsCatalog from './TrendsCatalog';

export default async function TrendsPage() {
  const dictionary = getDictionary(await getRequestLocale());
  return (
    <main className="screen">
      <section className="catalog-layout">
        <div className="intro">
          <p className="eyebrow">{dictionary.discover}</p>
          <h1>{dictionary.trendsTitle}</h1>
          <p className="lede">{dictionary.trendsSubtitle}</p>
        </div>
        <TrendsCatalog />
      </section>
    </main>
  );
}
