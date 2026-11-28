import ContinueWatching from '../ContinueWatching';
import { getDictionary } from '../../lib/i18n';
import { getRequestLocale } from '../../lib/i18n-server';

export default async function ContinueWatchingPage() {
  const dictionary = getDictionary(await getRequestLocale());
  return (
    <main className="screen">
      <section className="catalog-layout">
        <div className="intro">
          <p className="eyebrow">{dictionary.profileSpace}</p>
          <h1>{dictionary.continueWatchingTitle}</h1>
        </div>
        <ContinueWatching />
      </section>
    </main>
  );
}
