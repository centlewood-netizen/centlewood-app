'use client';

import { useEffect, useState } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { listNews } from '../../lib/api';
import type { NewsPost } from '../../lib/catalog-types';
import NewsActions from './NewsActions';

export default function NewsFeed() {
  const { locale, t } = useI18n();
  const [posts, setPosts] = useState<NewsPost[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    listNews('page_size=50', { signal: controller.signal })
      .then((response) => setPosts(response.results))
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) {
          setError(requestError instanceof Error ? requestError.message : t('requestError'));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [t]);

  if (loading) {
    return <p className="catalog-empty" role="status">{t('loading')}</p>;
  }
  if (error) {
    return <p className="catalog-empty" role="alert">{error}</p>;
  }
  if (posts.length === 0) {
    return <p className="catalog-empty">Aucune actualité pour le moment.</p>;
  }

  return (
    <div className="news-feed">
      {posts.map((post) => (
        <article className="news-card" key={post.id}>
          <header className="news-card-heading">
            <span className="news-avatar" aria-hidden="true">C</span>
            <div>
              <h2>{post.title || 'Publication Centlewood'}</h2>
              <time dateTime={post.created_at}>
                {new Intl.DateTimeFormat(locale, {
                  dateStyle: 'medium',
                  timeStyle: 'short',
                }).format(new Date(post.created_at))}
              </time>
            </div>
          </header>
          {post.image_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="news-image" src={post.image_url} alt="" loading="lazy" />
          )}
          <p className="news-content">{post.content}</p>
          <NewsActions post={post} />
        </article>
      ))}
    </div>
  );
}
