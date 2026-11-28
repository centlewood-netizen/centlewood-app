import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';
import FilmCatalog from './FilmCatalog';

export default async function FilmsPage() {
  const locale = await getRequestLocale();
  const t = getDictionary(locale);

  return (
    <main className="screen">
      <section className="catalog-layout" aria-labelledby="page-title">
        <div className="intro">
          <p className="eyebrow">{t.catalog}</p>
          <h1 id="page-title">{t.filmCatalogue}</h1>
          <p className="lede">{t.filmSubtitle}</p>
        </div>
        <FilmCatalog />
      </section>
    </main>
  );
}
