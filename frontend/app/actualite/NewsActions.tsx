'use client';

import { useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import { createNewsComment, listNewsComments, reactToNews } from '../../lib/api';
import type { NewsComment, NewsPost, NewsReactionResult } from '../../lib/catalog-types';

const reactions = ['👍', '❤️', '🔥', '😂', '😮', '😢', '😡'] as const;

export default function NewsActions({ post }: { post: NewsPost }) {
  const { locale } = useI18n();
  const [counts, setCounts] = useState(post.reaction_counts);
  const [likesCount, setLikesCount] = useState(post.likes_count);
  const [userReaction, setUserReaction] = useState(post.user_reaction);
  const [commentCount, setCommentCount] = useState(post.comments_count);
  const [reacting, setReacting] = useState(false);
  const [reactionError, setReactionError] = useState('');
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [comments, setComments] = useState<NewsComment[]>([]);
  const [commentsLoaded, setCommentsLoaded] = useState(false);
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [commentError, setCommentError] = useState('');
  const [commentDraft, setCommentDraft] = useState('');
  const [submittingComment, setSubmittingComment] = useState(false);

  async function toggleReaction(emoji: string) {
    if (reacting) return;
    setReacting(true);
    setReactionError('');
    const previousCounts = counts;
    const previousLikesCount = likesCount;
    const previousReaction = userReaction;
    const nextReaction = userReaction === emoji ? null : emoji;
    const optimisticCounts = { ...counts };
    if (previousReaction) {
      optimisticCounts[previousReaction] = Math.max(0, (optimisticCounts[previousReaction] ?? 0) - 1);
    }
    if (nextReaction) {
      optimisticCounts[nextReaction] = (optimisticCounts[nextReaction] ?? 0) + 1;
    }
    setCounts(optimisticCounts);
    setLikesCount(Math.max(0, likesCount + (nextReaction ? 1 : 0) - (previousReaction ? 1 : 0)));
    setUserReaction(nextReaction);

    try {
      const result = await reactToNews(post.id, emoji);
      setCounts(result.reaction_counts);
      setLikesCount(result.likes_count);
      setUserReaction(result.emoji);
    } catch (error: unknown) {
      setCounts(previousCounts);
      setLikesCount(previousLikesCount);
      setUserReaction(previousReaction);
      setReactionError(error instanceof Error ? error.message : 'La réaction n’a pas pu être enregistrée.');
    } finally {
      setReacting(false);
    }
  }

  async function toggleComments() {
    const willOpen = !commentsOpen;
    setCommentsOpen(willOpen);
    setCommentError('');
    if (!willOpen || commentsLoaded || commentsLoading) return;

    setCommentsLoading(true);
    try {
      const result = await listNewsComments(post.id);
      setComments(result.results);
      setCommentsLoaded(true);
    } catch (error: unknown) {
      setCommentError(error instanceof Error ? error.message : 'Les commentaires ne sont pas disponibles.');
    } finally {
      setCommentsLoading(false);
    }
  }

  async function submitComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = commentDraft.trim();
    if (!content || submittingComment) return;

    setSubmittingComment(true);
    setCommentError('');
    try {
      const comment = await createNewsComment(post.id, content);
      setComments((current) => [...current, comment]);
      setCommentsLoaded(true);
      setCommentCount((current) => current + 1);
      setCommentDraft('');
    } catch (error: unknown) {
      setCommentError(error instanceof Error ? error.message : 'Le commentaire n’a pas pu être publié.');
    } finally {
      setSubmittingComment(false);
    }
  }

  return (
    <div className="news-actions">
      <div className="news-reactions" aria-label="Réactions">
        {reactions.map((emoji) => (
          <button
            className={`news-reaction${userReaction === emoji ? ' active' : ''}`}
            type="button"
            key={emoji}
            aria-label={`Réagir avec ${emoji} (${counts[emoji] ?? 0})`}
            aria-pressed={userReaction === emoji}
            disabled={reacting}
            onClick={() => void toggleReaction(emoji)}
          >
            <span aria-hidden="true">{emoji}</span>
            <span>{counts[emoji] ?? 0}</span>
          </button>
        ))}
        <span className="news-reaction-total" aria-live="polite">
          {likesCount} réaction{likesCount === 1 ? '' : 's'}
        </span>
      </div>
      {reactionError && <p className="news-action-error" role="alert">{reactionError}</p>}

      <button
        className="news-comments-toggle"
        type="button"
        aria-expanded={commentsOpen}
        onClick={() => void toggleComments()}
      >
        {commentsOpen ? 'Masquer les commentaires' : `Commentaires (${commentCount})`}
      </button>

      {commentsOpen && (
        <section className="news-comments" aria-label="Commentaires">
          {commentsLoading ? (
            <p className="news-comments-empty" role="status">Chargement des commentaires…</p>
          ) : comments.length === 0 && !commentError ? (
            <p className="news-comments-empty">Aucun commentaire pour le moment.</p>
          ) : (
            <ul className="news-comment-list">
              {comments.map((comment) => (
                <li className="news-comment" key={comment.id}>
                  <strong>{comment.author}</strong>
                  <p>{comment.content}</p>
                  <time dateTime={comment.created_at}>
                    {new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' })
                      .format(new Date(comment.created_at))}
                  </time>
                </li>
              ))}
            </ul>
          )}
          {commentError && <p className="news-action-error" role="alert">{commentError}</p>}
          <form className="news-comment-form" onSubmit={submitComment}>
            <label className="sr-only" htmlFor={`news-comment-${post.id}`}>Ajouter un commentaire</label>
            <textarea
              id={`news-comment-${post.id}`}
              value={commentDraft}
              onChange={(event) => setCommentDraft(event.target.value)}
              placeholder="Écrire un commentaire…"
              maxLength={2000}
              rows={3}
              required
            />
            <button type="submit" className="episode-play" disabled={!commentDraft.trim() || submittingComment}>
              {submittingComment ? 'Publication…' : 'Commenter'}
            </button>
          </form>
        </section>
      )}
    </div>
  );
}
