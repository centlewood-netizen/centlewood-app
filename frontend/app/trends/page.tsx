import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import TrendsCatalog from './TrendsCatalog';

type PageSearchParams = Promise<Record<string, string | string[] | undefined>>;

function firstParam(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] ?? '' : value ?? '';
}

export default async function TrendsPage({
  searchParams,
}: {
  searchParams: PageSearchParams;
}) {
  const locale = await getRequestLocale();
  const dictionary = getDictionary(locale);
  const params = await searchParams;
  const requestedCategory = firstParam(params.category);
  const category = categories.includes(requestedCategory) ? requestedCategory : '';
  const search = firstParam(params.q);

  return (
    <main className="screen">
      <section className="catalog-layout">
        <div className="intro">
          <p className="eyebrow">{dictionary.discover}</p>
          <h1>{dictionary.trendsTitle}</h1>
          <p className="lede">{dictionary.trendsSubtitle}</p>
        </div>
        <TrendsCatalog initialSearch={search} initialCategory={category} />
      </section>
    </main>
  );
}

const categories = [
  'action',
  'comedie',
  'drame',
  'science_fiction',
  'horreur',
  'romance',
  'thriller',
];
