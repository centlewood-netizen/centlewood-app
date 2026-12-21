import type { MessageKey } from './i18n';
import type {
  ApiPage,
  ContinueWatchingItem,
  Film,
  FilmDetail,
  NewsComment,
  NewsPost,
  NewsReactionResult,
  PlaybackHeartbeat,
  PlaybackIdentity,
  Series,
  SeriesDetail,
  Trailer,
  Trend,
  TrendDetail,
  UserListItem,
} from './catalog-types';

function withQuery(path: string, query: URLSearchParams | string): string {
  const search = typeof query === 'string' ? query : query.toString();
  return search ? `${path}?${search}` : path;
}

export function listFilms(query: URLSearchParams | string, init?: RequestInit) {
  return apiRequest<ApiPage<Film>>(withQuery('movies/', query), init);
}

export function getFilmBySlug(slug: string, init?: RequestInit) {
  return apiRequest<FilmDetail>(`movies/${encodeURIComponent(slug)}/`, init);
}

export function getContinueWatching(init?: RequestInit) {
  return apiRequest<ContinueWatchingItem[]>('profile/continue-watching/', init);
}

export function getMyList(init?: RequestInit) {
  return apiRequest<UserListItem[]>('profile/my-list/', init);
}

export function removeMyListItem(id: number) {
  return apiRequest<void>(`profile/my-list/${id}/`, { method: 'DELETE' });
}

export function getFilmListStatus(id: number | string, init?: RequestInit) {
  return apiRequest<{ in_list: boolean }>(
    `movies/${encodeURIComponent(String(id))}/my-list/`,
    init,
  );
}

export function toggleFilmInList(id: number | string) {
  return apiRequest<{ in_list: boolean }>(
    `movies/${encodeURIComponent(String(id))}/my-list/`,
    { method: 'POST' },
  );
}

export function getTrendListStatus(slug: string, init?: RequestInit) {
  return apiRequest<{ in_list: boolean }>(
    `trends/${encodeURIComponent(slug)}/my-list/`,
    init,
  );
}

export function toggleTrendInList(slug: string) {
  return apiRequest<{ in_list: boolean }>(
    `trends/${encodeURIComponent(slug)}/my-list/`,
    { method: 'POST' },
  );
}

export function listSeries(query: URLSearchParams | string, init?: RequestInit) {
  return apiRequest<ApiPage<Series>>(withQuery('series/', query), init);
}

export function getSeriesById<T>(id: number | string, init?: RequestInit) {
  return apiRequest<T>(`series/${encodeURIComponent(String(id))}/`, init);
}

export function getSeriesDetail(id: number | string, init?: RequestInit) {
  return getSeriesById<SeriesDetail>(id, init);
}

export function getSeriesListStatus(id: number | string, init?: RequestInit) {
  return apiRequest<{ in_list: boolean }>(
    `series/${encodeURIComponent(String(id))}/my-list/`,
    init,
  );
}

export function toggleSeriesInList(id: number | string) {
  return apiRequest<{ in_list: boolean }>(
    `series/${encodeURIComponent(String(id))}/my-list/`,
    { method: 'POST' },
  );
}

export function createSeriesPlaybackIdentity(episodeId: number | string) {
  return apiRequest<PlaybackIdentity>(
    `series/episodes/${encodeURIComponent(String(episodeId))}/playback-token/`,
    { method: 'POST', body: JSON.stringify({}) },
  );
}

export function createFilmPlaybackIdentity(slug: string) {
  return apiRequest<PlaybackIdentity>(
    `movies/${encodeURIComponent(slug)}/playback-token/`,
    { method: 'POST', body: JSON.stringify({}) },
  );
}

export function sendPlaybackHeartbeat(payload: PlaybackHeartbeat) {
  return apiRequest<{ ok: boolean; watched_seconds: number }>(
    'analytics/playback/heartbeat/',
    { method: 'POST', body: JSON.stringify(payload) },
  );
}

export function listTrailers(query: URLSearchParams | string, init?: RequestInit) {
  return apiRequest<ApiPage<Trailer>>(withQuery('trailers/', query), init);
}

export function listTrends(query: URLSearchParams | string, init?: RequestInit) {
  return apiRequest<ApiPage<Trend>>(withQuery('trends/', query), init);
}

export function getTrend(slug: string, init?: RequestInit) {
  return apiRequest<TrendDetail>(`trends/${encodeURIComponent(slug)}/`, init);
}

export function toggleTrendLike(slug: string) {
  return apiRequest<{ liked: boolean; likes: number }>(
    `trends/${encodeURIComponent(slug)}/like/`,
    { method: 'POST' },
  );
}

export function toggleTrendEpisodeLike(episodeId: number) {
  return apiRequest<{ liked: boolean; likes: number }>(
    `trends/episodes/${episodeId}/like/`,
    { method: 'POST' },
  );
}

export function recordTrendEpisodeView(episodeId: number) {
  return apiRequest<{ views: number }>(
    `trends/episodes/${episodeId}/views/`,
    { method: 'POST' },
  );
}

export function listNews(query: URLSearchParams | string, init?: RequestInit) {
  return apiRequest<ApiPage<NewsPost>>(withQuery('news/', query), init);
}

export function reactToNews(postId: number, emoji: string) {
  return apiRequest<NewsReactionResult>(`news/${postId}/react/`, {
    method: 'POST',
    body: JSON.stringify({ emoji }),
  });
}

export async function listNewsComments(postId: number, init?: RequestInit) {
  const pageSize = 100;
  const firstPage = await apiRequest<ApiPage<NewsComment>>(
    `news/${postId}/comments/?page_size=${pageSize}`,
    init,
  );
  const commentsById = new Map(firstPage.results.map((comment) => [comment.id, comment]));
  const pageCount = Math.ceil((firstPage.count ?? firstPage.results.length) / pageSize);

  for (let page = 2; page <= pageCount; page += 1) {
    const result = await apiRequest<ApiPage<NewsComment>>(
      `news/${postId}/comments/?page_size=${pageSize}&page=${page}`,
      init,
    );
    result.results.forEach((comment) => commentsById.set(comment.id, comment));
  }

  return { results: [...commentsById.values()], count: firstPage.count };
}

export function createNewsComment(postId: number, content: string, parentId?: number) {
  return apiRequest<NewsComment>(`news/${postId}/comment/`, {
    method: 'POST',
    body: JSON.stringify({ content, ...(parentId !== undefined ? { parent: parentId } : {}) }),
  });
}

export function likeNewsComment(commentId: number) {
  return apiRequest<{ liked: boolean; likes_count: number }>(
    `news/comments/${commentId}/like/`,
    { method: 'POST', body: JSON.stringify({}) },
  );
}

export type AuthTokens = {
  access: string;
  refresh: string;
};

type TokenRefreshResponse = {
  access: string;
  refresh?: string;
};

export class ApiError extends Error {
  readonly status: number;
  readonly payload: unknown;

  constructor(status: number, message: string, payload: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

export function getApiErrorMessage(
  error: unknown,
  fallbackMessage: string,
  networkMessage: string,
): string {
  if (error instanceof ApiError && error.status === 0) return networkMessage;
  return error instanceof Error ? error.message : fallbackMessage;
}

type ApiErrorDetail = {
  status: number;
  message: string;
  sessionExpired?: boolean;
  messageKey?: MessageKey;
};

const ACCESS_TOKEN_KEY = 'centlewood.access';
const REFRESH_TOKEN_KEY = 'centlewood.refresh';
let refreshInFlight: Promise<string | null> | null = null;

function getApiUrl(path: string): string {
  const cleanPath = path.replace(/^\/+/, '');

  if (typeof window === 'undefined') {
    const backendUrl = (
      process.env.BACKEND_API_INTERNAL_URL || 'http://127.0.0.1:8000'
    ).replace(/\/+$/, '');
    return new URL(cleanPath, `${backendUrl}/api/`).toString();
  }

  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || '/api/';
  const absoluteBase = new URL(apiBase, `${window.location.origin}/`);
  if (!absoluteBase.pathname.endsWith('/')) {
    absoluteBase.pathname += '/';
  }
  return new URL(cleanPath, absoluteBase).toString();
}

function getStoredAccessToken(): string | null {
  return typeof window === 'undefined'
    ? null
    : window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
}

function getStoredRefreshToken(): string | null {
  return typeof window === 'undefined'
    ? null
    : window.sessionStorage.getItem(REFRESH_TOKEN_KEY);
}

export function storeAuthTokens(tokens: AuthTokens): void {
  if (typeof window === 'undefined') {
    throw new Error('Les jetons ne peuvent être stockés que dans le navigateur.');
  }
  window.sessionStorage.setItem(ACCESS_TOKEN_KEY, tokens.access);
  window.sessionStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh);
}

export function clearAuthTokens(): void {
  if (typeof window !== 'undefined') {
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
    window.sessionStorage.removeItem(REFRESH_TOKEN_KEY);
  }
}

export function hasAuthTokens(): boolean {
  return Boolean(getStoredAccessToken());
}

async function refreshAccessToken(expiredAccessToken: string): Promise<string | null> {
  const currentAccessToken = getStoredAccessToken();
  if (currentAccessToken && currentAccessToken !== expiredAccessToken) {
    return currentAccessToken;
  }
  if (refreshInFlight) {
    return refreshInFlight;
  }

  const refresh = getStoredRefreshToken();
  if (!refresh) {
    clearAuthTokens();
    return null;
  }

  refreshInFlight = (async () => {
    const response = await fetch(getApiUrl('auth/token/refresh/'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ refresh }),
    });

    if (!response.ok) {
      clearAuthTokens();
      return null;
    }

    const tokens = (await response.json()) as TokenRefreshResponse;
    if (!tokens.access) {
      clearAuthTokens();
      throw new Error('La réponse de renouvellement JWT ne contient pas de jeton access.');
    }

    storeAuthTokens({
      access: tokens.access,
      refresh: tokens.refresh || refresh,
    });
    return tokens.access;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}

function errorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = payload.detail;
    if (typeof detail === 'string') return detail;
  }
  const collectMessages = (value: unknown, fieldPath = ''): string[] => {
    if (typeof value === 'string') {
      return [fieldPath ? `${fieldPath}: ${value}` : value];
    }
    if (Array.isArray(value)) {
      return value.flatMap((item) => collectMessages(item, fieldPath));
    }
    if (value && typeof value === 'object') {
      return Object.entries(value).flatMap(([field, nestedValue]) =>
        collectMessages(nestedValue, fieldPath ? `${fieldPath}.${field}` : field),
      );
    }
    return [];
  };
  const messages = collectMessages(payload);
  if (messages.length) {
    return messages.join(' ');
  }
  return `La requête API a échoué (HTTP ${status}).`;
}

function dispatchApiError(detail: ApiErrorDetail): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent<ApiErrorDetail>('centlewood:api-error', { detail }));
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const url = getApiUrl(path);
  const requestPath = new URL(url).pathname.replace(/\/+$/, '');
  const isAuthTokenRequest = /\/auth\/token(?:\/refresh)?$/.test(requestPath);
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const send = (accessToken: string | null) => {
    const requestHeaders = new Headers(headers);
    if (accessToken) {
      requestHeaders.set('Authorization', `Bearer ${accessToken}`);
    } else {
      requestHeaders.delete('Authorization');
    }
    return fetch(url, { ...init, headers: requestHeaders });
  };

  const initialAccessToken = isAuthTokenRequest ? null : getStoredAccessToken();
  let response: Response;
  try {
    response = await send(initialAccessToken);
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    dispatchApiError({ status: 0, message: '', messageKey: 'networkError' });
    throw new ApiError(0, 'Le service est temporairement indisponible.', error);
  }

  let sessionExpired = false;
  if (response.status === 401 && initialAccessToken) {
    try {
      const refreshedAccessToken = await refreshAccessToken(initialAccessToken);
      if (refreshedAccessToken) {
        response = await send(refreshedAccessToken);
        if (response.status === 401) {
          clearAuthTokens();
          sessionExpired = true;
        }
      } else {
        sessionExpired = true;
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error;
      dispatchApiError({ status: 0, message: '', messageKey: 'networkError' });
      throw new ApiError(0, 'Le service est temporairement indisponible.', error);
    }
  }

  const responseText = await response.text();
  let payload: unknown;
  if (responseText) {
    try {
      payload = JSON.parse(responseText);
    } catch {
      payload = responseText;
    }
  }

  if (!response.ok) {
    const message = errorMessage(payload, response.status);
    dispatchApiError({
      status: response.status,
      message,
      sessionExpired: sessionExpired || undefined,
      messageKey: response.status === 0 ? 'networkError' : undefined,
    });
    throw new ApiError(response.status, message, payload);
  }

  return payload as T;
}
