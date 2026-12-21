'use client';

import { useState, type FormEvent } from 'react';
import { useI18n } from '../../components/I18nProvider';
import {
  createNewsComment,
  likeNewsComment,
  listNewsComments,
  reactToNews,
} from '../../lib/api';
import type { NewsComment, NewsPost, NewsReactionResult } from '../../lib/catalog-types';

const reactions = ['👍', '❤️', '🔥', '😂', '😮', '😢', '😡'] as const;
const commentPreviewLimit = 3;
type CommentSort = 'relevant' | 'recent' | 'all';

function sortNewsComments(comments: NewsComment[], byRelevance: boolean) {
  return [...comments].sort((left, right) => {
    if (byRelevance && left.likes_count !== right.likes_count) {
      return right.likes_count - left.likes_count;
    }

    return Date.parse(right.created_at) - Date.parse(left.created_at) || right.id - left.id;
  });
}

function CommentAuthor({ comment }: { comment: NewsComment }) {
  const initial = comment.author.trim().charAt(0).toUpperCase() || '?';

  return (
    <div className="news-comment-author">
      {comment.author_profile_picture_url ? (
        <img
          className="news-comment-avatar"
          src={comment.author_profile_picture_url}
          alt=""
          aria-hidden="true"
          loading="lazy"
        />
      ) : (
        <span className="news-comment-avatar news-comment-avatar-fallback" aria-hidden="true">
          {initial}
        </span>
      )}
      <strong>{comment.author}</strong>
    </div>
  );
}

export default function NewsActions({ post }: { post: NewsPost }) {
  const { locale } = useI18n();
  const [counts, setCounts] = useState(post.reaction_counts);
  const [likesCount, setLikesCount] = useState(post.likes_count);
  const [userReactions, setUserReactions] = useState(post.user_reactions);
  const [commentCount, setCommentCount] = useState(post.comments_count);
  const [reacting, setReacting] = useState(false);
  const [reactionError, setReactionError] = useState('');
  const [comments, setComments] = useState(post.recent_comments);
  const [allCommentsLoaded, setAllCommentsLoaded] = useState(false);
  const [showAllComments, setShowAllComments] = useState(false);
  const [commentSort, setCommentSort] = useState<CommentSort>('recent');
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [commentError, setCommentError] = useState('');
  const [commentDraft, setCommentDraft] = useState('');
  const [replyTarget, setReplyTarget] = useState<number | null>(null);
  const [replyDraft, setReplyDraft] = useState('');
  const [submittingComment, setSubmittingComment] = useState(false);
  const [likingCommentIds, setLikingCommentIds] = useState<number[]>([]);

  async function loadAllComments() {
    const result = await listNewsComments(post.id);
    setComments(result.results);
    setAllCommentsLoaded(true);
  }

  async function addReaction(emoji: string) {
    if (reacting) return;
    setReacting(true);
    setReactionError('');

    try {
      const result = await reactToNews(post.id, emoji);
      setCounts(result.reaction_counts);
      setLikesCount(result.likes_count);
      setUserReactions(result.user_reactions);
    } catch (error: unknown) {
      setReactionError(error instanceof Error ? error.message : 'La réaction n’a pas pu être enregistrée.');
    } finally {
      setReacting(false);
    }
  }

  async function toggleAllComments() {
    if (showAllComments) {
      setShowAllComments(false);
      return;
    }

    if (allCommentsLoaded) {
      setShowAllComments(true);
      return;
    }

    setCommentError('');
    if (commentsLoading) return;

    setCommentsLoading(true);
    try {
      await loadAllComments();
      setShowAllComments(true);
    } catch (error: unknown) {
      setCommentError(error instanceof Error ? error.message : 'Les commentaires ne sont pas disponibles.');
    } finally {
      setCommentsLoading(false);
    }
  }

  async function changeCommentSort(sort: CommentSort) {
    if (sort === 'recent') {
      setCommentSort(sort);
      setShowAllComments(false);
      return;
    }

    if (allCommentsLoaded) {
      setCommentSort(sort);
      setShowAllComments(sort === 'all');
      return;
    }

    setCommentError('');
    setCommentsLoading(true);
    try {
      await loadAllComments();
      setCommentSort(sort);
      setShowAllComments(sort === 'all');
    } catch (error: unknown) {
      setCommentError(error instanceof Error ? error.message : 'Les commentaires ne sont pas disponibles.');
    } finally {
      setCommentsLoading(false);
    }
  }

  async function submitComment(event: FormEvent<HTMLFormElement>, parentId?: number) {
    event.preventDefault();
    const isReply = parentId !== undefined;
    const content = (isReply ? replyDraft : commentDraft).trim();
    if (!content || submittingComment) return;

    setSubmittingComment(true);
    setCommentError('');
    try {
      const comment = await createNewsComment(post.id, content, parentId);
      if (isReply) {
        setComments((current) => current.map((item) => (
          item.id === parentId
            ? { ...item, replies: [comment, ...item.replies] }
            : item
        )));
        setReplyDraft('');
        setReplyTarget(null);
      } else {
        setComments((current) => [comment, ...current]);
        setCommentDraft('');
      }
      setCommentCount((current) => current + 1);
    } catch (error: unknown) {
      setCommentError(error instanceof Error ? error.message : 'Le commentaire n’a pas pu être publié.');
    } finally {
      setSubmittingComment(false);
    }
  }

  function updateComment(commentId: number, update: (comment: NewsComment) => NewsComment) {
    setComments((current) => current.map((comment) => {
      if (comment.id === commentId) return update(comment);
      return {
        ...comment,
        replies: comment.replies.map((reply) => (
          reply.id === commentId ? update(reply) : reply
        )),
      };
    }));
  }

  async function toggleCommentLike(comment: NewsComment) {
    if (likingCommentIds.includes(comment.id)) return;

    const liked = !comment.user_liked;
    const likesCount = Math.max(0, comment.likes_count + (liked ? 1 : -1));
    setLikingCommentIds((current) => [...current, comment.id]);
    setCommentError('');
    updateComment(comment.id, (current) => ({
      ...current,
      user_liked: liked,
      likes_count: likesCount,
    }));

    try {
      const result = await likeNewsComment(comment.id);
      updateComment(comment.id, (current) => ({
        ...current,
        user_liked: result.liked,
        likes_count: result.likes_count,
      }));
    } catch (error: unknown) {
      updateComment(comment.id, (current) => ({
        ...current,
        user_liked: comment.user_liked,
        likes_count: comment.likes_count,
      }));
      setCommentError(error instanceof Error ? error.message : 'La mention J’aime n’a pas pu être enregistrée.');
    } finally {
      setLikingCommentIds((current) => current.filter((id) => id !== comment.id));
    }
  }

  const sortedComments = sortNewsComments(comments, commentSort === 'relevant');
  const visibleComments = showAllComments
    ? sortedComments
    : sortedComments.slice(0, commentPreviewLimit);
  const visibleCommentCount = visibleComments.reduce(
    (count, comment) => count + 1 + comment.replies.length,
    0,
  );
  const hasMoreComments = commentCount > visibleCommentCount;

  return (
    <div className="news-actions">
      <div className="news-reactions" aria-label="Réactions">
        {reactions.map((emoji) => (
          <button
            className={`news-reaction${userReactions.includes(emoji) ? ' active' : ''}`}
            type="button"
            key={emoji}
            aria-label={`Réagir avec ${emoji} (${counts[emoji] ?? 0})`}
            aria-pressed={userReactions.includes(emoji)}
            disabled={reacting}
            onClick={() => void addReaction(emoji)}
          >
            <span aria-hidden="true">{emoji}</span>
            <span>{counts[emoji] ?? 0}</span>
          </button>
        ))}
        <span
          className="news-reaction-total"
          aria-label={`${likesCount} réactions au total`}
          aria-live="polite"
        >
          <span aria-hidden="true">💯</span>
          <span>{likesCount}</span>
        </span>
      </div>
      {reactionError && <p className="news-action-error" role="alert">{reactionError}</p>}

      <details className="news-comments-disclosure">
      <summary className="news-comments-toggle">
        Commentaires ({commentCount})
      </summary>
      <section
        className="news-comments"
        aria-label={`Commentaires (${commentCount})`}
      >
        {commentCount > 0 && (
          <div className="news-comments-toolbar">
            <label htmlFor={`news-comments-sort-${post.id}`}>Afficher les commentaires</label>
            <select
              id={`news-comments-sort-${post.id}`}
              value={commentSort}
              disabled={commentsLoading}
              onChange={(event) => {
                const value = event.currentTarget.value;
                if (value === 'relevant' || value === 'recent' || value === 'all') {
                  void changeCommentSort(value);
                }
              }}
            >
              <option value="relevant">Plus pertinents</option>
              <option value="recent">Plus récents</option>
              <option value="all">Tous les commentaires</option>
            </select>
          </div>
        )}
        {visibleComments.length === 0 ? (
          <p className="news-comments-empty">Aucun commentaire pour le moment.</p>
        ) : (
          <div
            className="news-comment-scroll"
            role="region"
            aria-label="Liste des commentaires"
            tabIndex={0}
          >
            <ul className="news-comment-list">
              {visibleComments.map((comment) => (
                <li className="news-comment" key={comment.id}>
                  <CommentAuthor comment={comment} />
                  <p>{comment.content}</p>
                  <time dateTime={comment.created_at}>
                    {new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' })
                      .format(new Date(comment.created_at))}
                  </time>
                  <button
                    type="button"
                    className={`news-comment-like-button${comment.user_liked ? ' active' : ''}`}
                    aria-pressed={comment.user_liked}
                    aria-label={`J’aime (${comment.likes_count})`}
                    disabled={likingCommentIds.includes(comment.id)}
                    onClick={() => void toggleCommentLike(comment)}
                  >
                    <span aria-hidden="true">♥</span> J’aime · {comment.likes_count}
                  </button>
                  <button
                    type="button"
                    className="news-comment-reply-button"
                    aria-expanded={replyTarget === comment.id}
                    onClick={() => {
                      setReplyTarget(replyTarget === comment.id ? null : comment.id);
                      setReplyDraft('');
                      setCommentError('');
                    }}
                  >
                    {replyTarget === comment.id ? 'Annuler' : 'Répondre'}
                  </button>
                  {replyTarget === comment.id && (
                    <form
                      className="news-comment-form news-comment-reply-form"
                      onSubmit={(event) => void submitComment(event, comment.id)}
                    >
                      <label className="sr-only" htmlFor={`news-reply-${comment.id}`}>
                        Répondre à {comment.author}
                      </label>
                      <textarea
                        id={`news-reply-${comment.id}`}
                        value={replyDraft}
                        onChange={(event) => setReplyDraft(event.target.value)}
                        placeholder={`Répondre à ${comment.author}…`}
                        maxLength={2000}
                        rows={2}
                        required
                      />
                      <button
                        type="submit"
                        className="episode-play"
                        disabled={!replyDraft.trim() || submittingComment}
                      >
                        {submittingComment ? 'Publication…' : 'Répondre'}
                      </button>
                    </form>
                  )}
                  {comment.replies.length > 0 && (
                    <ul className="news-comment-replies" aria-label="Réponses">
                      {sortNewsComments(comment.replies, commentSort === 'relevant').map((reply) => (
                        <li className="news-comment-reply" key={reply.id}>
                          <CommentAuthor comment={reply} />
                          <p>{reply.content}</p>
                          <time dateTime={reply.created_at}>
                            {new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' })
                              .format(new Date(reply.created_at))}
                          </time>
                          <button
                            type="button"
                            className={`news-comment-like-button${reply.user_liked ? ' active' : ''}`}
                            aria-pressed={reply.user_liked}
                            aria-label={`J’aime (${reply.likes_count})`}
                            disabled={likingCommentIds.includes(reply.id)}
                            onClick={() => void toggleCommentLike(reply)}
                          >
                            <span aria-hidden="true">♥</span> J’aime · {reply.likes_count}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
        {commentsLoading && <p className="news-comments-empty" role="status">Chargement des commentaires…</p>}
        {hasMoreComments && (
          <button
            type="button"
            className="news-comments-toggle"
            onClick={() => void toggleAllComments()}
            disabled={commentsLoading}
          >
            {commentsLoading ? 'Chargement…' : `Voir tous les commentaires (${commentCount})`}
          </button>
        )}
        {showAllComments && (
          <button
            type="button"
            className="news-comments-toggle"
            onClick={() => {
              setShowAllComments(false);
              if (commentSort === 'all') setCommentSort('recent');
            }}
          >
            Réduire les commentaires
          </button>
        )}
        {commentError && <p className="news-action-error" role="alert">{commentError}</p>}
      </section>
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
      </details>
    </div>
  );
}
