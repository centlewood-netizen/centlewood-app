export type ApiPage<T> = {
  results: T[];
  count?: number;
};

export type Film = {
  id: number;
  slug: string;
  title: string;
  description: string;
  synopsis: string;
  category: string;
  director: string;
  cast: string;
  released_at: string;
  rating: number;
  is_trending: boolean;
  is_new: boolean;
  video_url: string | null;
  hls_url: string | null;
  has_video: boolean;
  thumbnail: string | null;
  published_at: string;
  is_active: boolean;
};

export type FilmPart = {
  id: number;
  order: number;
  title: string;
  description: string;
  video_url: string | null;
  has_video: boolean;
};

export type FilmDetail = Film & {
  parts: FilmPart[];
};

export type ContinueWatchingItem = {
  id: number;
  content_type: 'film' | 'episode';
  content_id: number;
  title: string;
  description: string;
  poster: string | null;
  source_url: string | null;
  hls_url: string | null;
  film_slug: string | null;
  series_id: number | null;
  position_seconds: number;
  duration_seconds: number;
  progress_percent: number;
  date_mise_a_jour: string;
};

export type UserListItem = {
  id: number;
  content_type: 'film' | 'series' | 'trend' | 'trailer' | 'unknown';
  content_id: number;
  title: string;
  description: string;
  thumbnail: string | null;
  slug: string | null;
};

export type Series = {
  id: number;
  title: string;
  description: string;
  genres: { name: string; label: string; icon: string }[];
  type_serie: 'serie' | 'mini_serie' | 'anime';
  thumbnail: string | null;
  is_trending: boolean;
  is_active: boolean;
};

export type SeriesEpisode = {
  id: number;
  season_number: number;
  number: number;
  title: string;
  description: string;
  video_url: string | null;
  hls_url: string | null;
  has_video: boolean;
  duree: number;
  added_at: string;
};

export type SeriesSeason = {
  id: number;
  number: number;
  titre: string;
  description: string;
  release_date: string | null;
  episodes: SeriesEpisode[];
};

export type SeriesDetail = Series & {
  banner_url: string | null;
  seasons: SeriesSeason[];
  similar_series: Series[];
};

export type TrendEpisode = {
  id: number;
  season_number: number;
  number: number;
  title: string;
  description: string;
  video_url: string | null;
  thumbnail: string | null;
  has_video: boolean;
  duration_seconds: number;
  vues: number;
  likes: number;
  user_liked: boolean;
};

export type TrendSeason = {
  id: number;
  number: number;
  title: string;
  description: string;
  episodes: TrendEpisode[];
};

export type Trend = {
  id: number;
  slug: string;
  title: string;
  description: string;
  synopsis: string;
  category: string;
  type: string;
  thumbnail: string | null;
  banner_url: string | null;
  trailer_url: string | null;
  vues: number;
  likes: number;
  episode_count: number;
  user_liked: boolean;
};

export type TrendDetail = Trend & {
  seasons: TrendSeason[];
};

export type PlaybackIdentity = {
  session_id: string;
  token: string;
};

export type PlaybackHeartbeat = PlaybackIdentity & {
  sequence: number;
  content_type: 'film' | 'series';
  content_id: number;
  position_seconds: number;
  duration_seconds: number;
  delta_seconds: number;
  ended: boolean;
};

export type Trailer = {
  id: number;
  title: string;
  description: string;
  video_url: string | null;
  hls_url: string | null;
  has_video: boolean;
  thumbnail: string | null;
  published_at: string;
  is_active: boolean;
};

export type NewsPost = {
  id: number;
  title: string;
  content: string;
  image_url: string | null;
  created_at: string;
  comments_count: number;
  recent_comments: NewsComment[];
  likes_count: number;
  reaction_counts: Record<string, number>;
  user_reaction: string | null;
  user_reactions: string[];
};

export type NewsComment = {
  id: number;
  content: string;
  author: string;
  author_profile_picture_url: string | null;
  created_at: string;
  parent_id: number | null;
  replies: NewsComment[];
  likes_count: number;
  user_liked: boolean;
};

export type NewsReactionResult = {
  liked: boolean;
  emoji: string | null;
  likes_count: number;
  reaction_counts: Record<string, number>;
  user_reactions: string[];
};
