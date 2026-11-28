import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import SeriesCatalog from './SeriesCatalog';

type PageSearchParams = Promise<Record<string, string | string[] | undefined>>;

function firstParam(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] ?? '' : value ?? '';
}

export default async function SeriesPage({
  searchParams,
}: {
  searchParams: PageSearchParams;
}) {
  const locale = await getRequestLocale();
  const t = getDictionary(locale);
  const params = await searchParams;
  const requestedCategory = firstParam(params.category) || firstParam(params.categorie);
  const category = ['tendance', 'nouveau'].includes(requestedCategory)
    ? requestedCategory
    : '';
  const search = firstParam(params.q);

  return (
    <main className="screen">
      <section className="catalog-layout" aria-labelledby="page-title">
        <div className="intro">
          <p className="eyebrow">{t.catalog}</p>
          <h1 id="page-title">{t.seriesTitle}</h1>
          <p className="lede">{t.seriesSubtitle}</p>
        </div>
        <SeriesCatalog
          initialFilters={{
            genre: firstParam(params.genre),
            seriesType: firstParam(params.type_serie),
            category,
            search,
          }}
        />
      </section>
    </main>
  );
}
